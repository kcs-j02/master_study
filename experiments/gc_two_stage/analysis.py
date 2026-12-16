"""Pair actual executions. Aggregation weights splits equally within an input family."""
import csv,statistics as st,os,sys
from pathlib import Path
from collections import defaultdict
import numpy as np
root=Path(os.getenv('TWO_OUT','../../results/gc_two_stage')).resolve()
extra='extra' in sys.argv
if extra: root=root/'extra'
def read(name):
    with (root/name).open() as f:return list(csv.DictReader(f))
def write(name,rows):
    with (root/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def save(r):return 100*(1-r)
def gm(v):return st.geometric_mean(v)
def main(partial=False):
    plan=read('plans.csv')
    jobs=list(dict.fromkeys(r['job'] for r in plan))
    assert len(jobs)==63 and len(plan)==(1764 if extra else 1106)
    src={(r['job'],r['method']+r['sm']):r['source'] for r in plan}
    assert len(src)==len(plan)
    times=defaultdict(dict); counters=defaultdict(dict)
    for f in root.glob('*_time.csv'):
        with f.open() as h:
            for j,m,i,t in csv.reader(h):
                assert int(i) not in times[j,m] and float(t)>0
                times[j,m][int(i)]=float(t)
    for f in root.glob('*_profile.csv'):
        with f.open() as h:
            for j,m,i,hits,miss,b in csv.reader(h):
                assert int(i) not in counters[j,m] and int(hits)*int(miss)>0
                counters[j,m][int(i)]=100*int(hits)/(int(hits)+int(miss)),int(b)/1e6
    checked={tuple(l.split(',')[1:]) for f in root.glob('*_time.log') for l in f.read_text().splitlines() if l.startswith('verified,')}
    assert set(times)==checked=={(j,m) for (j,k),m in src.items()}
    assert all(set(x)==set(range(51)) for x in times.values())
    assert all(set(x)==set(range(3)) for x in counters.values())
    if not partial:
        assert set(counters)=={(r['job'],r['source']) for r in plan if r['method'] in ('hlf','edge','hlf_shared','proposed') and not (extra and r['sm']=='56')}
    print(len(times),'executions,',len(counters),'profiled')
    results={};trials={}
    for r in plan:
        j=r['job'];q=j,r['source'];k=j,r['method']+r['sm']
        a=np.array([times[q][i] for i in range(51)])
        trials[k]=a
        l,b=map(st.median,zip(*counters[q].values())) if q in counters else ('','')
        results[k]=dict(job=j,method=k[1],source=q[1],ms=st.median(a),q1=np.quantile(a,.25),q3=np.quantile(a,.75),l2=l,MB=b)
    pairs={};rng=np.random.default_rng(9421)
    methods=['parent','hlf','scf','rank','aux_first','edge','hlf_shared','proposed']
    contrasts=[(k+'0',k+'56') for k in methods]+[(k+'56','proposed56') for k in methods[:-1]]
    contrasts+=[('serial0','proposed56'),('hlf0','proposed56'),('parent0','proposed56'),('hlf56','edge56'),('parent56','edge56'),('scf56','edge56'),('rank56','edge56')]
    contrasts+=[(k+'0',k+'48') for k in ['hlf','proposed']]+[(k+'48','proposed48') for k in ['hlf','aux_first','hlf_shared']]+[('proposed56','proposed48'),('hlf56','hlf48')]
    if extra:
        contrasts+= [('nimble0','nimble56'),('nimble56','proposed56'),('nimble56','edge56')]
        contrasts+= [(m+'0',m+'48') for m in ['parent','nimble','scf','rank','aux_first','edge','hlf_shared']]
        contrasts+= [(m+'48','proposed48') for m in ['parent','nimble','scf','rank','edge']]
        contrasts+= [('serial0','proposed48'),('hlf0','proposed48'),('parent0','proposed48')]
        contrasts+= [(m+'48','edge48') for m in ['hlf','parent','nimble','scf','rank']]
    for j in jobs:
        idx=rng.integers(0,51,size=(5000,51))
        boot={m:np.median(trials[j,m][idx],axis=1) for jj,m in results if jj==j and m==results[j,m]['source']}
        for x,y in contrasts:
            if (j,x) not in results or (j,y) not in results:continue
            a,b=results[j,x],results[j,y]
            same=a['source']==b['source']
            ratio=b['ms']/a['ms'];l=d=triple=''
            if a['l2']!='' and b['l2']!='':
                l=b['l2']-a['l2'];d=save(b['MB']/a['MB']);triple=int(l>0 and d>0 and ratio<1)
            lo,hi=np.quantile(save(boot[b['source']]/boot[a['source']]),[.025,.975])
            pairs[j,x,y]=dict(job=j,base=x,test=y,identical=int(same),base_ms=a['ms'],test_ms=b['ms'],saving=save(ratio),
                              lo=lo,hi=hi,faster_rounds=int(sum(trials[j,y]<trials[j,x])),base_l2=a['l2'],test_l2=b['l2'],
                              l2pt=l,base_MB=a['MB'],test_MB=b['MB'],read_saving=d,triple=triple)
    sparse=jobs[:7]
    assert sparse==['Google','BerkStan','atmosmodd','thermal2','tmt_sym','G3_circuit','parabolic_fem']
    groups={'S7':sparse,'Web':sparse[:2],'Matrix':sparse[2:],'GPT2':[j for j in jobs if j.startswith(('llm','opt'))],
            'CT2':[j for j in jobs if j[:3] in ['wh_','tm_','tl_']],'Bags':['bag512','bag8192'],'all63':jobs}
    for tag in ('wh','tm','tl'):groups[tag]=[j for j in jobs if j.startswith(tag+'_')]
    summary={}
    for label,js in groups.items():
        for x,y in contrasts:
            if any((j,x,y) not in pairs for j in js):continue
            rows=[pairs[j,x,y] for j in js]
            def geo(k):return gm(r[k] for r in rows)
            def avg(k):return st.mean(r[k] for r in rows)
            a,b=geo('base_ms'),geo('test_ms')
            prof=all(r['triple']!='' for r in rows)
            summary[label,x,y]=dict(subset=label,base=x,test=y,n=len(rows),base_ms=a,test_ms=b,saving=save(b/a),
                faster=sum(r['saving']>0 for r in rows),identical=sum(r['identical'] for r in rows),slower=sum(r['saving']<0 for r in rows),
                base_l2=avg('base_l2') if prof else '',test_l2=avg('test_l2') if prof else '',l2pt=avg('l2pt') if prof else '',
                read_saving=save(geo('test_MB')/geo('base_MB')) if prof else '',triple=sum(r['triple'] for r in rows) if prof else '')
    for j in sparse+['S7','pipeline','gaussian','GPT2','wh','tm','tl','CT2','bag512','bag8192','all63']:
        def fmt(v):return round(v,3) if v!='' else '-'
        p=pairs if j in jobs else summary
        r=p[j,'proposed0','proposed56']
        print(j,*[fmt(r[k]) for k in ['base_ms','test_ms','saving','l2pt','read_saving']],*[fmt(p[j,m+'56','proposed56']['saving']) for m in ['parent','hlf','hlf_shared','edge']])
    for x,y in contrasts:
        if '48' in y:print(x,y,round(summary['S7',x,y]['saving'],3))
    if not partial:
        write('results.csv',list(results.values()));write('pairs.csv',list(pairs.values()));write('aggregate.csv',list(summary.values()))
if __name__=='__main__':main('--partial' in sys.argv)
