"""Validate the paired rerun and compare shared-half with every PDF reference."""
import csv,math,sys,statistics as st
from pathlib import Path
from collections import defaultdict
tags='wh tm tl mt mx lm qw'.split()
parts='abcdefgh'
methods='serial rr2 grcuda off equal prop cpa heft lpt bounded waves full peak proposed batch half'.split()
names=dict(zip(methods,['逐次','交互2本','GrCUDA','旧配置GCなし','均等','行数比例','CPA','HEFT','LPT','容量厳守','回数最小','全SM使用','ピーク評価','旧提案法','一括','共有・半分']))
def read(p):
    with open(p) as f:return list(csv.DictReader(f))
def save(p,rows):
    with open(p,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def check(spec):
    assert len(spec)==896
    old=read('../results.csv')
    assert len(old)==784
    for r in old:
        a=spec[r['job'],r['method']]
        assert all(a[k]==r[k] for k in ['rows','lanes','order','active','vocab','sm'])
    for t in tags:
        for s in parts:
            j=t+'_'+s
            seen={}
            for label in methods:
                p=spec[j,label]
                assert p['unit']=='8' and p['total']=='114'
                key=p['sm'],p['lanes'],p['order']
                assert seen.setdefault(key,p['source'])==p['source']
                assert key==tuple(spec[j,p['source']][k] for k in ('sm','lanes','order'))
                assert spec[j,p['source']]['source']==p['source']
            a,b=spec[j,'half'],spec[j,'grcuda']
            assert a['sm']=='pool56' and b['sm']=='shared'
            assert a['lanes']==b['lanes'] and a['order']==b['order']

def measure(tag,spec,partial):
    time=Path('raw')/(tag+'_time.csv')
    prof=Path('raw')/(tag+'_profile.csv')
    if partial and not time.exists():return [],[]
    series=defaultdict(dict);counters=defaultdict(dict)
    expected={(j,r['source']) for (j,m),r in spec.items() if j[:2]==tag}
    with time.open() as f:
        for j,m,t,v in csv.reader(f):
            t=int(t)
            assert t not in series[j,m]
            if t==-1:assert v=='verified'
            else:assert math.isfinite(float(v)) and float(v)>0
            series[j,m][t]=v if t==-1 else float(v)
    assert set(series)==expected and all(set(vals)==set(range(-1,101)) for vals in series.values())
    if prof.exists() or not partial:
        with prof.open() as f:
            for j,m,t,h,u,d in csv.reader(f):
                t,h,u,d=map(int,[t,h,u,d])
                assert t not in counters[j,m] and min(h,u,d)>0
                counters[j,m][t]=(100*h/(h+u),d/1e6)
        assert set(counters)==expected and all(set(v)=={0,1,2} for v in counters.values())
    out=[];comparisons=[]
    for s in parts:
        job=tag+'_'+s
        info={}
        for m in methods:
            plan=spec[job,m];src=plan['source']
            ms=sorted(series[job,src][i] for i in range(101))
            l2,mb=map(st.median,zip(*counters[job,src].values())) if counters else ('','')
            info[m]=dict(plan,q1_ms=ms[25],ms=ms[50],q3_ms=ms[75],l2_pct=l2,read_MB=mb)
            out.append(info[m])
        for base,test in [(m,'half') for m in methods[:-1]]+[('off','proposed')]:
            a,b=info[base],info[test]
            ratio=b['ms']/a['ms']
            wins=sum(series[job,b['source']][i]<series[job,a['source']][i] for i in range(101))
            delta=dram=hits=triple=margin=''
            if counters:
                delta=b['l2_pct']-a['l2_pct']
                dram=b['read_MB']/a['read_MB']
                hits=sum(x[0]>y[0] and x[1]<y[1] for x,y in
                         [(counters[job,b['source']][i],counters[job,a['source']][i]) for i in range(3)])
                triple=int(delta>0 and dram<1 and ratio<1)
                margin=int(delta>=1 and dram<=.99 and ratio<=.99)
            comparisons.append(dict(job=job,rows=a['rows'],base=base,test=test,base_ms=a['ms'],test_ms=b['ms'],
                ms_ratio=ratio,saving=100*(1-ratio),wins=wins,base_l2=a['l2_pct'],test_l2=b['l2_pct'],
                delta_pt=delta,base_MB=a['read_MB'],test_MB=b['read_MB'],dram_ratio=dram,
                paired_counter_improvements=hits,triple=triple,margin=margin))
    return out,comparisons

def aggregate(rows,label):
    def avg(k):return st.mean(r[k] for r in rows)
    def g(k):return st.geometric_mean(r[k] for r in rows)
    def saving(k):return 100*(1-g(k))
    counter=all(r['delta_pt']!='' for r in rows)
    x=dict(subset=label,base=rows[0]['base'],test=rows[0]['test'],n=len(rows),base_ms=g('base_ms'),
           test_ms=g('test_ms'),saving=saving('ms_ratio'),faster=sum(r['ms_ratio']<1 for r in rows))
    if counter:
        x.update(base_l2=avg('base_l2'),test_l2=avg('test_l2'),delta_pt=avg('delta_pt'),
                 base_MB=g('base_MB'),test_MB=g('test_MB'),dram_saving=saving('dram_ratio'),
                 both=sum(r['ms_ratio']<1 and r['delta_pt']>0 for r in rows),
                 triple=sum(r['triple'] for r in rows),margin=sum(r['margin'] for r in rows),
                 consistent=sum(r['ms_ratio']<1 and r['paired_counter_improvements']==3 for r in rows))
    return x

def main(partial):
    spec={(p['job'],p['method']):p for p in read('fixed.csv')}
    check(spec)
    results=[];pairs=[];summary=[]
    for tag in tags:
        a,b=measure(tag,spec,partial)
        results.extend(a);pairs.extend(b)
    for base,test in [(m,'half') for m in methods[:-1]]+[('off','proposed')]:
        for name in tags+['CT2','all']:
            group={'CT2':tags[:3],'all':tags}.get(name,[name])
            data=[r for r in pairs if r['base']==base and r['test']==test and r['job'][:2] in group]
            if not data or (partial and len(data)!=len(group)*8):continue
            r=aggregate(data,name)
            summary.append(r)
            if base=='grcuda' or name=='CT2' and base in ('proposed','batch','serial'):
                print(name,base,*[round(r[k],2) if k in r else '--' for k in ['delta_pt','dram_saving','saving','faster','both','triple','margin','consistent']])
    if not partial:
        assert len(results)==896 and len(pairs)==896 and len(summary)==144
        save('results.csv',results);save('pairs.csv',pairs);save('aggregate.csv',summary)
        by_width=[]
        for name in tags+['CT2','all']:
            group={'CT2':tags[:3],'all':tags}.get(name,[name])
            for multi in (False,True):
                data=[r for r in pairs if r['base']=='grcuda' and r['job'][:2] in group
                      and (r['rows'].count('/')>1)==multi]
                assert len(data)==4*len(group)
                by_width.append(dict(auxiliary='2-4' if multi else '1',**aggregate(data,name)))
        save('by_width.csv',by_width)
if __name__=='__main__':main('--partial' in sys.argv)
