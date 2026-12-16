"""Map nonoverlapping batches to original launch order, then follow the last stream."""
import csv,sqlite3,sys
sweep="sweep" in sys.argv
prefix="sweep_" if sweep else ""
from pathlib import Path
out=Path('../../../results/gc_two_stage/gaussian')
con=sqlite3.connect('file:/tmp/ga_sweep.sqlite?mode=ro' if sweep else 'file:/tmp/ga_trace.sqlite?mode=ro',uri=True)
ks=list(con.execute('select k.correlationId,k.streamId,k.greenContextId,s.value,start,end,gridX*gridY,blockX*blockY from CUPTI_ACTIVITY_KIND_KERNEL k join StringIds s on k.shortName=s.id order by k.correlationId'))
times=list(csv.reader(open(out/('sweep_times.csv' if sweep else 'nsys_times.csv'))))
n,t=(5,101) if sweep else (7,51)
assert len(ks)==(1+n+n*(5+t))*96 and len(times)==n*t
plans=[r['steps'] for r in csv.DictReader(open(out.parent/'plans.csv')) if r['job']=='gaussian' and r['method']=='proposed']
assert len(set(plans))==1
plan=[tuple(map(int,x.split('.'))) for x in plans[0].strip('/').split('/')]
assert len(plan)==96 and all(v%24%5==s for v,s in plan)
with open(out/(prefix+'timeline.csv'),'w') as f,open(out/(prefix+'last.csv'),'w') as g:
    log=csv.writer(f); log.writerow('trial plan task stream gc_id grid_blocks threads start_ns end_ns'.split())
    summary=csv.writer(g);summary.writerow('trial plan events_us span_us lane filter_us transpose_us gap_and_start_us'.split())
    last=0
    for j,(_,method,trial,ms) in enumerate(times):
        batch=ks[len(ks)-96*(len(times)-j):][:96]
        t0=min(x[4] for x in batch)
        end=max(x[5] for x in batch)
        assert last<t0
        last=end
        if not sweep and method not in ('edge0','edge56'):continue
        lanes={};totals=[[0,0] for i in range(5)]
        for (task,s),(cor,st,gcid,op,a,b,n,k) in zip(plan,batch):
            assert (gcid!=0)==(s!=0 and method!='edge0')
            kind=(task//24)%2
            assert op==('d_recursiveGaussian_rgba','d_transpose')[kind]
            assert lanes.setdefault(st,s)==s
            if b==end:tail=s
            totals[s][kind]+=b-a
            log.writerow([trial,method,task,s,gcid,n,k,a-t0,b-t0])
        assert len(lanes)==5 and len(set(lanes.values()))==5
        span=end-t0
        x,y=totals[tail]
        summary.writerow([trial,method,float(ms)*1000,span/1000,tail,x/1000,y/1000,(span-x-y)/1000])
