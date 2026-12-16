"""Verify frozen DAG decisions and reduce paired measurements by condition."""
from collections import defaultdict
from pathlib import Path
import csv
import statistics as st
import sys
from cases import ct,others,groups

methods=['off','first','dag']
def read(name):
    with open(name) as f:return list(csv.DictReader(f))

def write(name,data):
    with open(name,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)

def check(p):
    v=lambda key:list(map(int,p[key].split('/')))
    t=v('order')
    n=len(t)//2
    assert 2<=n<=5 and t==list(range(2*n))
    shift=int(p['policy']=='dag')
    assert v('lanes')==[(i+shift)%n for i in t]
    assert int(p['shared'])==(n-1 if shift else 0)
    assert (int(p['total']),int(p['unit']))==(114,8)
    if p['policy']=='off':
        assert p['sm']=='shared'
    else:
        assert v('sm')=={2:[56],3:[40,40],4:[32,32,24],5:[24,24,24,24]}[n]

def load(group,plans,partial):
    path='raw/'+group[0]
    if partial and not Path(path+'_time.csv').exists():return []
    data=defaultdict(dict)
    counts={'warm':101,'verified':1}
    phases=['time']
    if not partial or Path(path+'_profile.csv').exists():
        phases.append('profile')
        counts['profile']=3
    if group[0][:2] in ct and (not partial or Path(path+'_life.csv').exists()):
        phases.append('life')
        counts.update(life1=21,life100=7)
    for phase in phases:
        with open(path+'_'+phase+'.csv') as f:
            for row in csv.reader(f):
                if phase=='profile':
                    j,m,t,h,u,b=row
                    h,u,b=map(int,(h,u,b))
                    assert min(h,u,b)>0
                    key=j,m,'profile'
                    x=(100*h/(h+u),b/1e6)
                else:
                    j,m,kind,t,ms,us=row
                    key=j,m,kind
                    x=float(ms)*1000 if kind=='warm' else float(us)
                    assert x>0 or kind=='verified'
                assert int(t) not in data[key]
                data[key][int(t)]=x
    assert set(data)=={(j,m,k) for j in group for m in methods for k in counts}
    out=[]
    for j in group:
        for m in methods:
            p=plans[j,m]
            check(p)
            for k,n in counts.items():assert set(data[j,m,k])==set(range(n))
            gpu=st.median(data[j,m,'warm'].values())
            l2,mb=('','')
            if 'profile' in counts:
                prof=list(data[j,m,'profile'].values())
                l2,mb=map(st.median,zip(*prof))
            life=[st.median(data[j,m,k].values()) if k in counts else '' for k in ['life1','life100']]
            out.append(dict(p,gpu_us=gpu,l2_pct=l2,dram_MB=mb,life1_us=life[0],life100_us=life[1]))
    return out

def aggregate(part,base,method,subset):
    by={(r['job'],r['policy']):r for r in part}
    jobs=[j for j,m in by if m==method]
    if not jobs:return
    a=[by[j,method] for j in jobs]
    b=[by[j,base] for j in jobs]
    def ratio(k):
        if any(x[k]=='' for x in a):return ''
        return 100*(1-st.geometric_mean(x[k]/y[k] for x,y in zip(a,b)))
    wins=sum(x['gpu_us']<y['gpu_us'] for x,y in zip(a,b))
    l2a=l2b=delta=both=triple=''
    if all(x['l2_pct']!='' for x in a):
        l2a,l2b=[st.mean(r['l2_pct'] for r in z) for z in (a,b)]
        delta=l2a-l2b
        pairs=[(x,y) for x,y in zip(a,b) if x['gpu_us']<y['gpu_us'] and x['l2_pct']>y['l2_pct']]
        both=len(pairs)
        triple=sum(x['dram_MB']<y['dram_MB'] for x,y in pairs)
    return dict(subset=subset,base=base,method=method,n=len(jobs),base_l2=l2b,l2=l2a,delta_pt=delta,
                dram_saving=ratio('dram_MB'),gpu_saving=ratio('gpu_us'),faster=wins,both=both,triple=triple,
                life1_saving=ratio('life1_us'),life100_saving=ratio('life100_us'))

def main(partial=False):
    plans={(r['job'],r['policy']):r for r in read('fixed.csv')}
    assert len(plans)==366
    out=[r for g in groups for r in load(g,plans,partial)]
    summaries=[]
    ct2=[r for r in out if r['job'][:2] in ct]
    parts={'CT2':ct2,'normal':[r for r in ct2 if not r['job'].endswith('r')],
           'reverse':[r for r in ct2 if r['job'].endswith('r')],
           'matched':[r for r in ct2 if r['job'][3] not in 'af'],
           'original7':[r for r in out if r['job'][-1] in 'abcdefgh'],
           'all':out}
    for tag in ct+others:parts[tag]=[r for r in out if r['job'][:2]==tag]
    for n in range(2,6):parts[f'CT2_{n}']=[r for r in ct2 if len(r['lanes'].split('/'))==2*n]
    for base,method in [('off','first'),('off','dag'),('dag','first')]:
        for name,part in parts.items():
            r=aggregate(part,base,method,name)
            if not r:continue
            summaries.append(r)
            if name in ('CT2','normal','reverse','original7','all'):
                print(name,base,method,r['n'],*[round(x,2) if isinstance(x,float) else x for x in list(r.values())[6:]])
    if not partial:
        write('results.csv',out)
        write('aggregate.csv',summaries)
        comparisons=[]
        for group in groups:
            for j in group:
                for test in methods[1:]:
                    comparisons.append(aggregate([r for r in out if r['job']==j],'off',test,j))
        write('pairs.csv',comparisons)
if __name__=='__main__':main('--partial' in sys.argv)
