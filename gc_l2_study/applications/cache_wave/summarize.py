"""Check the frozen schedule, trial labels and measurements before aggregation."""
import csv, math, statistics as st, sys
from collections import defaultdict
from pathlib import Path

tags=['wh','tm','tl','mt','mx','lm','qw']
variants=['off','old','binding','new']

def read(path):
    with open(path) as f:return list(csv.DictReader(f))

def save(name,rows):
    with open(name,'w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def vector(x):return list(map(int,x.split('/')))

def check(r):
    rows=vector(r['rows'])
    n=len(rows)
    assert sum(rows)==256 and 2<=n<=5 and min(rows)>0
    assert vector(r['order'])==list(range(2*n))
    j=int(r['shared'])
    perm=[j]+[i for i in range(n) if i!=j]
    assert vector(r['lanes'])==[perm.index(i) for i in range(n)]*2
    if r['policy']=='off':
        assert r['sm']=='shared' and j==0
        return
    sm=vector(r['sm'])
    assert len(sm)==n-1 and sum(sm)<=int(r['aligned'])
    assert all(x>0 and x%int(r['unit'])==0 for x in sm)
    if r['rule']=='wave':
        a,w=int(r['active']),int(r['waves'])
        assert rows[j]==min(rows)
        assert sm==[8*math.ceil(rows[i]/(8*a*w)) for i in perm[1:]]

def load_group(spec,group):
    prefix='raw/'+group
    expected={(r['job'],r['source']) for r in spec}
    ev,prof=defaultdict(dict),defaultdict(dict)
    with open(prefix+'_time.csv') as f:
        for j,m,phase,t,ms,us in csv.reader(f):
            key=j,m,phase
            assert int(t) not in ev[key]
            ev[key][int(t)]=1000*float(ms),float(us)
    with open(prefix+'_profile.csv') as f:
        for j,m,t,h,u,d in csv.reader(f):
            h,u,d=map(int,(h,u,d))
            assert min(h,u,d)>0 and int(t) not in prof[j,m]
            prof[j,m][int(t)]=100*h/(h+u),d/1e6
    assert set(prof)==expected
    assert set(ev)=={(j,m,p) for j,m in expected for p in ['warm','verified']}
    for j,m in expected:
        assert set(ev[j,m,'verified'])=={0} and set(ev[j,m,'warm'])==set(range(101))
        assert set(prof[j,m])==set(range(3))
    out=[]
    for r in spec:
        check(r)
        j,m=r['job'],r['source']
        timing=ev[j,m,'warm']
        vals=list(map(st.median,zip(*timing.values())))+list(map(st.median,zip(*prof[j,m].values())))
        assert all(math.isfinite(x) and x>0 for x in vals)
        out.append(dict(r,**dict(zip(['gpu_us','host_us','l2_pct','MB'],vals))))
    return out,prof

def compare(job,rows,base,test,prof):
    b,a=rows[job,base],rows[job,test]
    assert (b['source']==a['source'])==((b['sm'],b['lanes'])==(a['sm'],a['lanes']))
    dx=a['l2_pct']-b['l2_pct']
    gpu=a['gpu_us']/b['gpu_us']
    dram=a['MB']/b['MB']
    consistent=all(prof[job,a['source']][t][0]>prof[job,b['source']][t][0] and
                   prof[job,a['source']][t][1]<prof[job,b['source']][t][1] for t in range(3))
    return dict(job=job,base=base,test=test,rows=a['rows'],old_sm=b['sm'],new_sm=a['sm'],
                baseline_l2=b['l2_pct'],test_l2=a['l2_pct'],delta_pt=dx,
                baseline_MB=b['MB'],test_MB=a['MB'],dram_ratio=dram,
                baseline_us=b['gpu_us'],test_us=a['gpu_us'],gpu_ratio=gpu,saving_pct=100*(1-gpu),
                changed=int(a['source']!=b['source']),both=int(dx>0 and gpu<1),
                triple=int(dx>0 and gpu<1 and dram<1),consistent=int(consistent and gpu<1),
                margin=int(dx>=1 and gpu<=.99 and dram<=.99))

def aggregate(group,subset,base,test,part):
    def avg(k):return st.mean(r[k] for r in part)
    def count(k):return sum(r[k] for r in part)
    def saving(k):return 100*(1-st.geometric_mean(r[k] for r in part))
    return dict(group=group,subset=subset,base=base,test=test,n=len(part),changed=count('changed'),
                base_l2=avg('baseline_l2'),test_l2=avg('test_l2'),delta_pt=avg('delta_pt'),
                dram_saving_pct=saving('dram_ratio'),gpu_saving_pct=saving('gpu_ratio'),
                faster=sum(r['gpu_ratio']<1 for r in part),both=count('both'),triple=count('triple'),
                consistent=count('consistent'),margin=count('margin'))

def main(partial):
    plan=read('fixed.csv')
    assert len(plan)==448
    results=[]
    profiles={}
    for tag in tags:
        for splits in ['abcdefgh','ijklmnop']:
            group=tag+'_'+splits[0]
            if partial and not Path('raw/'+group+'_profile.csv').exists():continue
            spec=[r for r in plan if r['job'][:2]==tag and r['job'][3] in splits]
            assert len(spec)==32
            out,prof=load_group(spec,group)
            results.extend(out)
            profiles.update(prof)
    rows={(r['job'],r['policy']):r for r in results}
    assert len(rows)==len(results)
    pairs,summary=[],[]
    for base,test in [('old','new'),('off','new'),('old','binding'),('binding','new'),('off','old')]:
        data=[compare(j,rows,base,test,profiles) for j,m in rows if m=='new']
        pairs.extend(data)
        for group,splits in [('A-H','abcdefgh'),('I-P','ijklmnop'),('A-P','abcdefghijklmnop')]:
            for subset in tags+['CT2','all']:
                chosen={'CT2':tags[:3],'all':tags}.get(subset,[subset])
                part=[r for r in data if r['job'][:2] in chosen and r['job'][-1] in splits]
                if not partial:assert len(part)==len(splits)*len(chosen)
                if not part:continue
                s=aggregate(group,subset,base,test,part)
                summary.append(s)
                if subset in ('CT2','all') and test=='new' and (base=='old' or group=='A-P'):
                    print(group,subset,base,s['n'],*(round(s[k],2) for k in ['delta_pt','dram_saving_pct','gpu_saving_pct','faster','both','triple','consistent']))
    if not partial:
        save('results.csv',results)
        save('pairs.csv',pairs)
        save('aggregate.csv',summary)

if __name__=='__main__':main('--partial' in sys.argv)
