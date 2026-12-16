"""Raw measurements -> descriptive summaries (time delta = GC minus ordinary)."""
from pathlib import Path
import csv,numpy as np
out=Path('../../../results/gc_two_stage/gaussian')
def read(file):
    with file.open() as f:return list(csv.DictReader(f))
def write(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def timing(file,sm):
    with file.open() as f:
        r=[float(v)*1000 for job,plan,i,v in csv.reader(f) if plan=='edge'+str(sm)]
    return np.median(r)
def ci(vals,fn):
    draws=np.random.default_rng(0).choice(vals,(50000,len(vals)))
    return np.percentile(fn(draws,axis=1),[2.5,97.5])
blocks=[];stats=[]
for prefix in ('run','seed'):
    files=sorted(out.glob(prefix+'*.csv'))
    assert len(files)==12
    for file in files:
        a,b=[timing(file,x) for x in [0,56]]
        blocks.append(dict(block=file.stem,off_us=a,gc_us=b,delta_us=b-a,shorter_pct=100*(1-b/a)))
    d=np.array([r['delta_us'] for r in blocks[-12:]])
    lo,hi=ci(d,np.median)
    stats.append(dict(order=prefix,median_delta_us=np.median(d),lo=lo,hi=hi,faster=int(sum(d<0)),n=len(d)))
write('blocks.csv',blocks);write('replication.csv',stats)
summ=[]
for prefix in ('ncu','ops'):
    rows=[r for i in range(4) for r in read(out/f'{prefix}{i}.csv')]
    def measures(plan):
        v=np.array([list(map(int,list(r.values())[3:])) for r in rows if r['plan']==plan]).T
        assert v.shape[1]==12
        h,m,d,w,*etc=v
        a=dict(l2_pct=100*h/(h+m),hit=h,miss=m,read_MB=d/1e6,write_MB=w/1e6)
        if prefix=='ncu':
            t,b,c,e,i,q,x,l,wait,short,ns,math=etc
            assert np.all(b==74208)
            a.update(blocks=b,sm_active_equiv=114*c/e,instructions=i,long_pct=100*l/x,long_cycles=l,wait_pct=100*wait/x,short_pct=100*short/x)
        else:
            rh,rm,wh,wm,th,tm,twh,twm,x,el,l,c,q=etc
            a.update(read_hit_pct=100*rh/(rh+rm),read_miss=rm,write_miss=wm,tex_read_hit_pct=100*th/(th+tm),tex_read_miss=tm,long_pct=100*l/x,long_cycles=l,active_per_active_smsp=x/c,eligible_per_active_smsp=el/c,issue_pct=100*q/c)
        return a
    a,b=map(measures,['edge0','edge56'])
    for k in a:
        summ.append(dict(set=prefix,metric=k,off=a[k].mean(),gc=b[k].mean(),delta=(b[k]-a[k]).mean(),off_sd=np.std(a[k],ddof=1),gc_sd=np.std(b[k],ddof=1)))
write('counter_summary.csv',summ)
tails=[]
for prefix,widths in [('',[0,56]),('sweep_',[0,32,56,80,114])]:
    rows=read(out/(prefix+'last.csv'))
    for sm in widths:
        r=[x for x in rows if x['plan']==f'edge{sm}']
        assert len(r)==(101 if prefix else 51)
        item=dict(series=prefix or 'main',sm=sm,n=len(r),lane3=sum(x['lane']=='3' for x in r),untraced_median_us=timing(out/'width_times.csv',sm) if prefix else '')
        for k in ('span_us','filter_us','transpose_us','gap_and_start_us','events_us'):
            data=np.array([float(x[k]) for x in r])
            item[k]=data.mean()
            item[k+'_sd']=data.std(ddof=1)
        tails.append(item)
write('critical_stream.csv',tails)
stream=[]
for prefix in ('','sweep_'):
    rows=read(out/(prefix+'timeline.csv'))
    totals={}
    for r in rows:
        k=(int(r['plan'][4:]),int(r['stream']),int(r['trial']))
        t=totals.setdefault(k,[0,0,0])
        kind=int(r['task'])//24%2
        assert int(r['grid_blocks']) in ((8,12),(1536,))[kind]
        assert int(r['threads'])==(64,256)[kind]
        t[kind]+=(int(r['end_ns'])-int(r['start_ns']))/1000
        t[2]+=1
    for sm,s in sorted({k[:2] for k in totals}):
        v=np.array([v for k,v in totals.items() if k[:2]==(sm,s)])
        assert np.all(v[:,2]==(16 if s==4 else 20))
        stream.append(dict(series=prefix or 'main',sm=sm,lane=s,images=int(v[0,2]/4),filter_us=v[:,0].mean(),transpose_us=v[:,1].mean(),transpose_sd_us=v[:,1].std(ddof=1)))
write('streams.csv',stream)
per_task=[]
for prefix in ('','sweep_'):
    jobs={}
    for i in read(out/(prefix+'timeline.csv')):
        if i['stream']=='3' and i['plan'] in ('edge0','edge56'):
            key=int(i['task'])
            jobs.setdefault(key,{'edge0':[],'edge56':[]})[i['plan']].append((int(i['end_ns'])-int(i['start_ns']))/1000)
    for task,v in jobs.items():
        a,b=np.array(v['edge0']),np.array(v['edge56'])
        per_task.append(dict(series=prefix or 'main',task=task,image=task%24+1,stage=task//24,off_us=a.mean(),gc_us=b.mean(),delta_us=(b-a).mean(),sd_us=(b-a).std(ddof=1)))
write('stream3_tasks.csv',per_task)
# Width sensitivity on the same individual tasks, independent of which one finishes last.
groups={}
for i in read(out/'sweep_timeline.csv'):
    if i['stream']=='3':
        groups.setdefault((int(i['plan'][4:]),int(i['task'])),[]).append((int(i['end_ns'])-int(i['start_ns']))/1000)
write('width_tasks.csv',[dict(sm=sm,task=t,us=np.mean(x),sd=np.std(x,ddof=1)) for (sm,t),x in sorted(groups.items())])
