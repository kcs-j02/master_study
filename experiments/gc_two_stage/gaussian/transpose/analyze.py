"""Extract repeatable measurements, and re-create summaries without NVIDIA tools."""
import sqlite3,sys,csv
from pathlib import Path
from collections import defaultdict
from statistics import mean,stdev
out=Path('../../../../results/gc_two_stage/gaussian/transpose')
def read(name):
    with (out/name).open() as f:return list(csv.DictReader(f))
def save(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
if 'extract' in sys.argv:
    con=sqlite3.connect('file:/tmp/ga_isolated.sqlite?mode=ro',uri=True)
    ks=list(con.execute('select start,end,gridX*gridY,blockX*blockY,greenContextId,streamId,s.value from CUPTI_ACTIVITY_KIND_KERNEL k join StringIds s on k.shortName=s.id order by k.correlationId'))
    order=list(csv.reader(open(out/'order.csv')))
    assert len(ks)==len(order)==201*28
    streams={};spans=[];last=0
    for (a,b,n,t,g,st,op),(_,rep,sm,grid) in zip(ks,order):
        assert a>last and b>a and op=='d_transpose' and n==int(grid) and t==256
        assert (g!=0)==(sm!='0') and streams.setdefault(st,sm)==sm
        last=b
        spans.append(dict(rep=rep,sm=sm,grid=n,ns=b-a))
    assert len(streams)==7
    save('isolated.csv',spans)
    for kind in ('dist','tcounter'):
        lines=Path('/tmp/ga_'+kind+'.log').read_text().splitlines()
        labels=[l for l in lines if l.startswith('case,')]
        items=list(csv.DictReader(l for l in lines if l.startswith('"')))[1:]
        assert len(items)==27 and labels and labels==labels[:27]*(len(labels)//27)
        log=[]
        for i,(r,l) in enumerate(zip(items,labels)):
            _,rep,sm,grid=l.split(',')
            assert int(r['ID'])==i and int(r['sm__ctas_launched.sum'])==128*int(grid)
            data={k:int(v) for k,v in r.items() if k.endswith('.sum') or k in ('sm__cycles_active.max','sm__ctas_launched.max')}
            log.append(dict(rep=rep,sm=sm,grid=grid,**data))
        save(kind+'.csv',log)
# Re-evaluate concurrency using original 5-stream traces.
batches=defaultdict(list)
for row in read('../sweep_timeline.csv'):
    batches[int(row['plan'][4:]),int(row['trial'])].append(tuple(int(row[k]) for k in ['task','stream','start_ns','end_ns']))
main=defaultdict(list)
for (sm,r),jobs in batches.items():
    assert len(jobs)==96
    t,s,a,b=next(j for j in jobs if j[0]==95)
    assert s==3 and b==max(e for _,_,_,e in jobs)
    overlap=sum(1 for _,l,x,y in jobs if l!=3 and x<b and y>a)
    main[sm].append((b-a,overlap))
real=[]
for sm,v in sorted(main.items()):
    assert len(v)==101
    real.append(dict(sm=sm,n=len(v),concurrent=sum(o>0 for t,o in v),ns=mean(t for t,o in v),sd_ns=stdev(t for t,o in v)))
save('application.csv',real)
times=defaultdict(list);hist=defaultdict(dict)
for i in read('isolated.csv'):times[int(i['sm']),int(i['grid'])].append(int(i['ns']))
for row in csv.reader(open(out/'smids.csv')):
    rep,sm,grid,sid,count=map(int,row)
    hist[sm,grid,rep][sid]=count
summary=[]
for (sm,n),values in sorted(times.items()):
    assert len(values)==201
    h=[hist[sm,n,i] for i in range(16)]
    assert all(sum(r.values())==n and len(r)==(sm or 114) for r in h)
    summary.append(dict(sm=sm,blocks=n,used_sms=len(h[0]),blocks_per_sm=n/len(h[0]),min_blocks=min(min(r.values()) for r in h),max_blocks=max(max(r.values()) for r in h),mean_ns=mean(values),sd_ns=stdev(values)))
save('scaling.csv',summary)
assert len(summary)==28
groups=defaultdict(list)
for row in read('tcounter.csv'):
    r={k.removesuffix('.sum'):int(v) for k,v in row.items()}
    sm,n=r['sm'],r['grid']
    c=r['sm__ctas_launched'];active=r['sm__cycles_active']
    assert c==128*n
    h,m=r['lts__t_sectors_op_read_lookup_hit'],r['lts__t_sectors_op_read_lookup_miss']
    groups[sm,n].append(dict(inst_per_block=r['smsp__inst_executed']/c,cta_cycles_per_block=r['sm__ctas_active']/c,
        concurrent_blocks_per_active_sm=r['sm__ctas_active']/active,
        sm_cycles_per_block=active/c,active_cycles_per_used_sm_launch=active/(sm or 114)/128,
        long_warp_cycles_per_block=r['smsp__warps_issue_stalled_long_scoreboard']/c,
        barrier_warp_cycles_per_block=r['smsp__warps_issue_stalled_barrier']/c,
        shared_ld_conflicts_per_block=r['l1tex__data_bank_conflicts_pipe_lsu_mem_shared_op_ld']/c,
        shared_st_conflicts_per_block=r['l1tex__data_bank_conflicts_pipe_lsu_mem_shared_op_st']/c,
        read_hit_pct=100*h/(h+m),dram_read_bytes_per_launch=r['dram__bytes_read']/128))
assert len(groups)==9 and all(len(g)==3 for g in groups.values())
save('counters.csv',[dict(sm=sm,grid=n,**{k:mean(v[k] for v in g) for k in g[0]}) for (sm,n),g in sorted(groups.items())])
