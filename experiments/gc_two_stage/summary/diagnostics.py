from pathlib import Path
from collections import defaultdict
import csv,sqlite3,statistics as st,sys
import numpy as np
out=Path('../../../results/gc_two_stage/summary')
def load(p):
    with open(out/p) as f:return list(csv.DictReader(f))
def save(p,rows):
    with open(out/p,'w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader();w.writerows(rows)
ct=['wh_g','tl_g']
short=ct+['opt255_512']
sparse=['thermal2','tmt_sym','G3_circuit','parabolic_fem']
if 'extract' in sys.argv:
    plans=load('../plans.csv')
    traces=[]
    for j in short+sparse:
        con=sqlite3.connect('file:/tmp/gcsum_'+j+'.sqlite?mode=ro',uri=True)
        ks=list(con.execute('select k.start,k.end,k.streamId,k.greenContextId,k.gridX,r.start,r.end,s.value from CUPTI_ACTIVITY_KIND_KERNEL k join StringIds s on k.shortName=s.id join CUPTI_ACTIVITY_KIND_RUNTIME r using(correlationId) order by k.correlationId'))
        rec=list(csv.reader(open(out/(j+'_trace.csv'))))
        assert len(ks)==(2 if j in short else 4)+4*(57*len(rec)//51),(j,len(ks),len(rec))
        prev=0
        for i,(_,plan,rep,ms) in enumerate(rec):
            batch=ks[len(ks)-4*(len(rec)-i):][:4]
            start=min(x[0] for x in batch)
            assert start>prev
            prev=max(x[1] for x in batch)
            if plan not in (('parent0','parent56') if j in short else ('hlf56','aux_first56')):continue
            z=next(r['steps'] for r in plans if r['job']==j and r['source']==plan)
            streams={}
            for (a,b,s,g,n,c,d,k),step in zip(batch,z.strip('/').split('/')):
                t,lane=map(int,step.split('.'))
                assert (g!=0)==(lane==1 and plan.endswith('56')) and streams.setdefault(s,lane)==lane
                if j in short:assert n==([255,1,1,1] if j==short[-1] else [224,32,1,1])[t]
                traces.append(dict(job=j,method=plan,rep=rep,task=t,stream=lane,gridX=n,kernel=k,begin_ns=a-start,end_ns=b-start,api_begin_ns=c-start,api_end_ns=d-start))
            assert len(streams)==2
    save('timeline.csv',traces)
groups=defaultdict(dict)
for r in load('timeline.csv'):
    groups[r['job'],r['method'],r['rep']][int(r['task'])]=[int(r[k])/1000 for k in ['begin_ns','end_ns','api_begin_ns','api_end_ns']]
rows=defaultdict(list)
for (j,m,rep),b in groups.items():
    assert len(b)==4
    last=max(b,key=lambda i:b[i][1])
    row=dict(span=b[last][1],last3=int(last==3))
    for i,(a,e,c,d) in sorted(b.items()):
        row.update({f't{i}_start':a,f't{i}_duration':e-a,f't{i}_end':e,f't{i}_api_start':c,f't{i}_api_end':d})
    row.update(t1_api_gap=b[1][2]-b[0][2],t3_tail=b[3][1]-b[1][1],t2_end_to_t3_end=b[3][1]-b[2][1])
    rows[j,m].append(row)
ag=[]
for (j,m),v in sorted(rows.items()):
    assert len(v)==51
    ag.append(dict(job=j,method=m,n=len(v),**{k:st.mean(r[k] for r in v) for k in v[0]}))
assert len(ag)==14
save('trace_summary_us.csv',ag)
for j in short+sparse:
    a,b=[next(r for r in ag if r['job']==j and r['method']==m) for m in (('parent0','parent56') if j in short else ('hlf56','aux_first56'))]
    print(j,'start1 dur1 span last3 api_gap' if j in short else 't1start dur1 t2end tail span')
    for x in [a,b]:print(*[round(x[k],3) for k in (['t1_start','t1_duration','span','last3','t1_api_gap'] if j in short else ['t1_start','t1_duration','t2_end','t2_end_to_t3_end','span'])])
rng=np.random.default_rng(5678)
control=[]
for j in ct:
    trials=[]
    for seed in range(9621,9633):
        block=defaultdict(list)
        for job,m,i,t in csv.reader(open(out/f'{j}_{seed}.csv')):
            assert job==j
            block[m].append(float(t)*1000)
        assert len(block)==4 and all(len(b)==151 for b in block.values())
        trials.append({m:st.median(v) for m,v in block.items()})
    for x,y in [('large0','large56'),('large56','small56'),('large0','small0'),('small0','small56')]:
        delta=[r[y]-r[x] for r in trials]
        lo,hi=np.quantile(np.median(rng.choice(delta,size=(50000,12)),axis=1),[.025,.975])
        control.append(dict(job=j,base=x,test=y,base_us=st.median(r[x] for r in trials),test_us=st.median(r[y] for r in trials),delta_us=st.median(delta),lo_us=lo,hi_us=hi,faster=sum(d<0 for d in delta)))
save('order_control.csv',control)
