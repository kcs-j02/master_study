"""Check independent placements, order, timings and Nsight range records."""
import csv,statistics as st, math,sys
from pathlib import Path
from collections import defaultdict
def read(path):
    with open(path) as f:return list(csv.DictReader(f))
def write(path,rows):
    with open(path,'w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def split(s):
    return tuple(int(i) for i in s.split('/'))
def stats(job,key):
    raw=[]
    for path in sorted(Path().glob(f'prof*/{job}_{key}.csv')):
        records=list(csv.DictReader(line for line in path.read_text().splitlines() if line.startswith('"')))
        if len(records)!=2 and '--partial' in sys.argv:continue
        assert len(records)==2 and records[1]['Kernel Name']=='range',path
        h,m,r=[int(records[1][k+'.sum']) for k in ('lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read')]
        assert min(h,m,r)>0
        raw.append((100*h/(h+m),r/1e6))
        counters.append(dict(job=job,method=key,run=path.parent.name,hits=h,misses=m,read_bytes=r))
    if not raw:return dict(ncu=0,l2='',read_MB='')
    a,b=zip(*raw)
    return dict(ncu=len(raw),l2=round(st.median(a),4),read_MB=round(st.median(b),5))
def validate(row, vocab=50257):
    lanes=split(row['lanes'])
    k=max(lanes)+1
    rows=split(row['rows'])
    assert len(rows)==len(lanes) and sum(rows)==256 and 1<=k<=5 and set(lanes)==set(range(k))
    # Reconstruct stream-local chains and the host order (Softmax, loss).
    groups=[[i for i,s in enumerate(lanes) if s==j] for j in range(k)]
    order=[i+phase*len(rows) for d in range(len(rows)) for phase in range(2)
           for i,s in enumerate(lanes) if d<len(groups[s]) and groups[s][d]==i]
    assert sorted(order)==list(range(2*len(rows)))
    if row['sm']=='shared':return tuple(order)
    sm=split(row['sm'])
    idle=int(row['idle'])
    assert len(sm)==k and sum(sm)+idle==114 and min(sm)>=8
    assert sum(v%8!=0 for v in (*sm,idle))==1
    b=int(row['active'])
    waves=[]
    for j,g in enumerate(groups):
        slots=sm[j]*b
        waves.append([min(slots,rows[i]-l) for i in g for l in range(0,rows[i],slots)])
    r=max(map(len,waves))
    demands=[sum(w[t] for w in waves if len(w)>t)*vocab*8 for t in range(r)]
    assert r==int(row['rounds']) and max(demands)==int(row['wave_peak'])
    assert sum(max(w) for w in waves)*vocab*8==int(row['peak_bytes'])
    C=52428800
    score=sum(max(1,d/C) for d in demands)+max(0,max(demands)/C-1)
    assert abs(score-float(row['score']))<0.0001
    return tuple(order)
def main():
    global counters
    counters=[];out=[];groups=defaultdict(list)
    for path in sorted(Path('.').glob('*_plans.csv')):
        job=path.stem[:-6]
        subset='extra' if job.split('_')[0] in ('llm144','llm208','llm301','llm302','llm401','llm402','llm501','llm502') else 'base'
        plans={row['method']:row for row in read(path)}
        log=Path(job+'.log').read_text().splitlines()
        times={p:{} for p in plans}
        for row in read(job+'_times.csv'):
            t=times[row['method']];idx=int(row['trial'])
            assert idx not in t and float(row['ms'])>0
            t[idx]=float(row['ms'])
        assert len(plans)==14 and all(sorted(t)==list(range(101)) for t in times.values())
        ref=plans['proposed']; T=times['proposed']
        for a,b in [('off','proposed'),('grcuda','equal')]:
            assert plans[a]['lanes']==plans[b]['lanes'] and validate(plans[a])==validate(plans[b])
        for p,r in plans.items():
            assert p+' verified' in log
            order=validate(r)
            same=all(r[k]==ref[k] for k in ('sm','lanes','idle'))
            vals=sorted(times[p].values())
            raw=st.median(T.values())/vals[50]
            # When the plans are identical, assign neither method a win.
            ratio=1.0 if same else raw
            item=dict(job=job,subset=subset,**r,order='/'.join(map(str,order)),
                      q1=vals[25],ms=vals[50],q3=vals[75],same_plan=int(same),
                      saving_pct=round(100*(1-ratio),4),wins='' if same else sum(T[t]<times[p][t] for t in T),
                      **stats(job,p))
            out.append(item)
            for g in ['all',subset]:groups[g,p].append((ratio,same))
    assert len(out)==18*14
    if '--partial' not in sys.argv:
        assert len(counters)==76
        assert all(r['ncu']>0 for r in out if r['method'] in ('off','proposed'))
    summary=[]
    for (subset,p),values in groups.items():
        ratios,same=zip(*values)
        summary.append(dict(subset=subset,method=p,cases=len(values),shorter=sum(t<1 for t in ratios),
                            same=sum(same),longer=sum(t>1 for t in ratios),
                            geometric_saving_pct=round(100*(1-st.geometric_mean(ratios)),3)))
    write('summary.csv',out);write('aggregate.csv',summary)
    if counters:write('profile.csv',counters)
    bykey={(r['job'],r['method']):r for r in out}
    rows=[]
    for job,p in bykey:
        if p!='off':continue
        a,b=[bykey[job,label] for label in ('off','proposed')]
        if not a['ncu'] or not b['ncu']:continue
        rows.append(dict(job=job,rows=a['rows'],sm=b['sm'],lanes=b['lanes'],off_ms=a['ms'],gc_ms=b['ms'],
            saving_pct=a['saving_pct'],off_l2=a['l2'],gc_l2=b['l2'],off_read_MB=a['read_MB'],gc_read_MB=b['read_MB'],
            all_three=int(b['l2']>a['l2'] and b['read_MB']<a['read_MB'] and b['ms']<a['ms'])))
    if rows:write('gc_effect.csv',rows)
if __name__=='__main__':main()
