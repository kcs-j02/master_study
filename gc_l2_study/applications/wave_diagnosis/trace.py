"""Convert the independent Nsight Systems run into per-task and per-stage observations."""
from analyze import *
import sqlite3
def extract(log,db):
    plans={(r['job'],r['method']):r for r in read('plans.csv')}
    labels=[tuple(s.split(',')[:2]) for s in Path(log).read_text().splitlines() if tuple(s.split(',')[:2]) in plans]
    con=sqlite3.connect('file:'+str(Path(db).resolve())+'?mode=ro',uri=True)
    kernels=list(con.execute('select k.start,k.end,k.correlationId,k.streamId,k.gridX,k.greenContextId,s.value from CUPTI_ACTIVITY_KIND_KERNEL k join StringIds s on k.shortName=s.id order by k.correlationId'))
    cursor=0;observations=[]
    for j,m in labels:
        p=plans[j,m];rows=vec(p['rows']);n=len(rows);lanes=vec(p['lanes'])
        for i in range(-10,21):
            batch=kernels[cursor:cursor+2*n];cursor+=2*n
            assert [x[4] for x in batch]==rows+[1]*n
            assert all(x[6]!='score' for x in batch[:n]) and all(x[6]=='score' for x in batch[n:])
            begin=min(x[0] for x in batch)
            for k,(a,b) in enumerate(zip(batch,batch[n:])):
                assert a[3]==b[3] and a[1]<=b[0] and a[5]==b[5]
                if i<0:continue
                observations.append(dict(job=j,source=m,trial=i,task=k,lane=lanes[k],rows=rows[k],stream=a[3],green=a[5],
                    kernel=a[6],start_ns=a[0]-begin,end_ns=a[1]-begin,score_start_ns=b[0]-begin,score_end_ns=b[1]-begin))
    assert cursor==len(kernels) and len(labels)==32
    save('raw/nsys.csv',observations)

def summarize_trace():
    series=defaultdict(lambda:defaultdict(list))
    for x in read('raw/nsys.csv'):
        series[x['job'],x['source']][int(x['trial'])].append(x)
    out=[]
    for (job,m),cases in series.items():
        assert set(cases)==set(range(21))
        for t in [-1]+list(range(len(cases[0]))):
            samples=[]
            for z in cases.values():
                if t==-1:
                    begin=0;end=max(int(r['end_ns']) for r in z);finish=max(int(r['score_end_ns']) for r in z)
                    length=sum(int(r['end_ns'])-int(r['start_ns']) for r in z)
                else:
                    r=z[t];assert int(r['task'])==t
                    begin=int(r['start_ns']);end=int(r['end_ns']);finish=int(r['score_end_ns']);length=end-begin
                samples.append([x/1000 for x in [begin,end,length,finish-end,finish]])
            out.append(dict(job=job,source=m,task=t,**dict(zip(['start_us','end_us','duration_sum_us','after_us','finish_us'],map(st.median,zip(*samples))))))
    save('trace.csv',out)
if __name__=='__main__':
    if len(sys.argv)>1:extract(*sys.argv[1:])
    summarize_trace()
