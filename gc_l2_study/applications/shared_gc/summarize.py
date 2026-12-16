"""Verify plan identity, row rotations, raw trial coverage and paired effects."""
import csv
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path
from cases import groups,ct,others,sets,split

methods=('off','first','pool')
contrasts=[('off','pool'),('first','pool'),('off','first')]

def read(name):
    with open(name) as f:return list(csv.DictReader(f))

def save(name,rows):
    with open(name,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def check(plan):
    for g in groups:
        for job in g:
            rows=split(job)
            n=len(rows)
            assert sum(rows)==256 and min(rows)>0 and rows[int(job[-1])]==max(rows)
            for m in methods:
                p=plan[job,m]
                expected={'off':'shared','first':{2:'56',3:'40/40',4:'32/32/24',5:'24/24/24/24'}[n],'pool':'56'}
                assert p['sm']==expected[m] and p['source']==('first' if n==2 and m=='pool' else m)
                assert list(map(int,p['lanes'].split('/')))==list(range(n))*2
                assert list(map(int,p['order'].split('/')))==list(range(2*n))
                assert (p['total'],p['unit'],p['shared'])==('114','8','0')
    assert len(plan)==420 and len({(j,p['source']) for (j,m),p in plan.items()})==400

def load(group,plan,partial):
    prefix='raw/'+group[0]+'_'
    if partial and not Path(prefix+'time.csv').is_file():return []
    data=defaultdict(dict)
    trials={'verified':1,'warm':101}
    for mode in ['time','profile','life']:
        if mode=='life' and group[0][:2] not in ct:continue
        file=Path(prefix+mode+'.csv')
        if partial and not file.exists():continue
        if mode=='profile':trials['profile']=3
        if mode=='life':trials.update(life1=21,life100=7)
        with file.open() as f:
            for row in csv.reader(f):
                if mode=='profile':
                    j,m,t,h,u,b=row
                    h,u,b=map(int,[h,u,b])
                    assert min(h,u,b)>0
                    val=100*h/(h+u),b/1e6
                    phase='profile'
                else:
                    j,m,phase,t,ms,us=row
                    val=1000*float(ms) if phase=='warm' else float(us)
                    assert math.isfinite(val) and (val>0 or phase=='verified')
                key=j,m,phase
                assert int(t) not in data[key]
                data[key][int(t)]=val
    assert set(data)=={(j,plan[j,m]['source'],p) for j in group for m in methods for p in trials}
    out=[]
    for j in group:
        for m in methods:
            r=plan[j,m]
            src=r['source']
            for phase,n in trials.items():
                assert set(data[j,src,phase])==set(range(n))
            def median(phase):
                return st.median(data[j,src,phase].values()) if phase in trials else ''
            prof=data.get((j,src,'profile'),{})
            l2,mb=map(st.median,zip(*prof.values())) if prof else ('','')
            out.append(dict(r,rows='/'.join(map(str,split(j))),width=len(split(j)),gpu_us=median('warm'),
                            l2_pct=l2,dram_MB=mb,life1_us=median('life1'),life100_us=median('life100')))
    return out

def compare(results,js,base,method,label):
    a=[results[j,base] for j in js]
    b=[results[j,method] for j in js]
    pairs=list(zip(a,b))
    def ratio(k):
        if any(x[k]=='' for x in a):return ''
        return 100*(1-st.geometric_mean(y[k]/x[k] for x,y in pairs))
    faster=[(x,y) for x,y in pairs if y['gpu_us']<x['gpu_us']]
    same=sum(x['source']==y['source'] for x,y in pairs)
    l2a=l2b=delta=both=triple=margin=''
    if all(x['l2_pct']!='' for x in a):
        l2a,l2b=[st.mean(r['l2_pct'] for r in z) for z in [a,b]]
        delta=l2b-l2a
        dual=[(x,y) for x,y in faster if y['l2_pct']>x['l2_pct']]
        both=len(dual)
        triple=sum(y['dram_MB']<x['dram_MB'] for x,y in dual)
        margin=sum(y['l2_pct']>=x['l2_pct']+1 and y['dram_MB']<=x['dram_MB']*.99 and
                   y['gpu_us']<=x['gpu_us']*.99 for x,y in dual)
    return dict(subset=label,base=base,method=method,n=len(js),identical=same,base_l2=l2a,l2=l2b,
                delta_pt=delta,dram_saving=ratio('dram_MB'),gpu_saving=ratio('gpu_us'),faster=len(faster),
                both=both,triple=triple,margin=margin,life1_saving=ratio('life1_us'),life100_saving=ratio('life100_us'))

def main(partial):
    plan={(r['job'],r['policy']):r for r in read('fixed.csv')}
    check(plan)
    rows=[r for g in groups for r in load(g,plan,partial)]
    by={(r['job'],r['policy']):r for r in rows}
    alljobs=[j for j,m in by if m=='off']
    c=[j for j in alljobs if j[:2] in ct]
    sets_={'CT2':c,'CT2_changed':[j for j in c if len(split(j))>2],
           'CT2_45':[j for j in c if len(split(j))>=4],
           'CT2_first':[j for j in c if j[-1]=='0'],
           'CT2_aux':[j for j in c if j[-1]!='0'],
           'common7':[j for j in alljobs if j[3] in 'qrst'],'all':alljobs}
    for n in range(2,6):sets_[f'CT2_{n}']=[j for j in c if len(split(j))==n]
    for tag in ct+others:sets_[tag]=[j for j in alljobs if j[:2]==tag]
    for s in sets:sets_['CT2_'+s]=[j for j in c if j[3]==s]
    aggregate=[]
    for a,b in contrasts:
        for label,js in sets_.items():
            if not js:continue
            r=compare(by,js,a,b,label)
            aggregate.append(r)
            if label in ('CT2','CT2_changed','CT2_45','common7','all'):
                print(label,a,b,len(js),*[round(x,2) if isinstance(x,float) else x for x in list(r.values())[7:]])
    if not partial:
        save('results.csv',rows)
        save('aggregate.csv',aggregate)
        save('pairs.csv',[compare(by,[j],a,b,j) for j in alljobs for a,b in contrasts])

if __name__=='__main__':main('--partial' in sys.argv)
