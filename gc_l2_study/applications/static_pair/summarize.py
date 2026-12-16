"""Paired analysis for the fixed DAGs. Run in static_pair."""
from pathlib import Path
from collections import defaultdict
import statistics as st,csv,math,sys,random
tags='wh tm tl mt mx lm qw'.split()
extra=['image','ml','flow']
methods=['base','gc','priority','both']
contrasts=[('base','gc'),('priority','both'),('base','both'),('gc','both'),('base','priority')]
def read(p):
    with open(p) as f:return list(csv.DictReader(f))
def save(p,data):
    with open(p,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader();w.writerows(data)
def drop(r):return 100*(1-r)
def aggregate(label,rows):
    def gm(k):return st.geometric_mean(x[k] for x in rows)
    def avg(k):return st.mean(x[k] for x in rows)
    return dict(subset=label,baseline=rows[0]['baseline'],test=rows[0]['test'],n=len(rows),
                base_ms=gm('base_ms'),test_ms=gm('test_ms'),speedup=1/gm('time_ratio'),saving=drop(gm('time_ratio')),
                base_l2=avg('base_l2'),test_l2=avg('test_l2'),l2_pt=avg('l2_pt'),
                base_MB=gm('base_MB'),test_MB=gm('test_MB'),read_saving=drop(gm('read_ratio')),
                faster=sum(x['time_ratio']<1 for x in rows),triple=sum(x['triple'] for x in rows))
def main(partial=False):
    plans=read('plans.csv')
    assert len(plans)==460
    time=defaultdict(dict);prof=defaultdict(dict)
    for f in sorted(Path('raw').glob('*_time.csv')):
        with f.open() as h:
            for j,m,i,v in csv.reader(h):
                assert int(i) not in time[j,m] and float(v)>0 and math.isfinite(float(v))
                time[j,m][int(i)]=float(v)
    for f in sorted(Path('raw').glob('*_profile.csv')):
        with f.open() as h:
            for j,m,i,hits,miss,b in csv.reader(h):
                assert int(i) not in prof[j,m] and min(int(hits),int(miss),int(b))>0
                prof[j,m][int(i)]=(100*int(hits)/(int(hits)+int(miss)),int(b)/1e6)
    if not partial:
        keys={(x['job'],x['source']) for x in plans}
        assert set(time)==set(prof)==keys and len(keys)==236
        logs={tuple(s.split(',')[:2]) for f in Path('raw').glob('*time.log') for s in f.read_text().splitlines() if s.endswith(',verified')}
        assert logs==keys
    results={};pairs=[];summary=[]
    for p in plans:
        j,m=p['job'],p['method'];k=j,p['source']
        if partial and k not in prof:continue
        n=31 if j=='flow' else 21 if j in extra else 101
        assert set(time[k])==set(range(n)) and set(prof[k])=={0,1,2}
        vals=sorted(time[k].values())
        l2,mb=map(st.median,zip(*prof[k].values()))
        results[j,m]=dict(job=j,method=m,source=k[1],k=p['k'],rank=p['rank'],regular=p['regular'],sm=p['sm'],
                         waits=p['waits'],rounds=n,ms=st.median(vals),q1_ms=vals[n//4],q3_ms=vals[3*n//4],l2=l2,MB=mb)
    rng=random.Random(426)
    for j in sorted({j for j,_ in results}):
        for a,b in contrasts:
            x,y=results[j,a],results[j,b]
            i,k=(j,x['source']),(j,y['source'])
            ratio=y['ms']/x['ms'];delta=y['l2']-x['l2'];read_ratio=y['MB']/x['MB']
            wins=sum(time[k][r]<time[i][r] for r in time[k])
            lo=hi=''
            if j in extra:
                # Resample paired rounds and recompute the ratio of medians.
                vals=[]
                for _ in range(5000):
                    z=rng.choices(range(x['rounds']),k=x['rounds'])
                    vals.append(drop(st.median(time[k][l] for l in z)/st.median(time[i][l] for l in z)))
                vals.sort();lo,hi=vals[125],vals[4874]
            pairs.append(dict(job=j,baseline=a,test=b,base_ms=x['ms'],test_ms=y['ms'],time_ratio=ratio,
                         saving=drop(ratio),base_l2=x['l2'],test_l2=y['l2'],l2_pt=delta,
                         base_MB=x['MB'],test_MB=y['MB'],read_ratio=read_ratio,read_saving=drop(read_ratio),
                         wins=wins,rounds=x['rounds'],triple=int(delta>0 and ratio<1 and read_ratio<1),lo=lo,hi=hi))
    for tag in tags+['CT2','outputs']+extra:
        for a,b in contrasts:
            group={'CT2':tags[:3],'outputs':tags}.get(tag,[tag])
            filtered=[r for r in pairs if r['baseline']==a and r['test']==b and r['job'].split('_')[0] in group]
            if not filtered or len(filtered)!=(1 if tag in extra else len(group)*16):continue
            r=aggregate(tag,filtered);summary.append(r)
            if (a,b)==('base','gc') or tag in extra:
                print(tag,a,b,*[round(r[key],4) for key in ('base_ms','test_ms','saving','l2_pt','read_saving','faster','triple')])
    if not partial:
        assert len(summary)==60 and len(pairs)==575
        save('results.csv',list(results.values()));save('pairs.csv',pairs);save('aggregate.csv',summary)
if __name__=='__main__':main('--partial' in sys.argv)
