"""Independently enumerate the SM vectors, then rank the frozen plan."""
import csv,sys,itertools,statistics as st,math,gzip
from pathlib import Path
from collections import defaultdict
def read(name):
    with open(name) as f:return list(csv.DictReader(f))
def write(name,rows):
    with open(name,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def raw(job,mode):
    p=Path(f'raw/{job}_{mode}.csv')
    if p.exists():return csv.reader(p.read_text().splitlines())
    with gzip.open(str(p)+'.gz','rt') as f:return list(csv.reader(f))
def fmt(sm):return '/'.join(map(str,sm))
def parse(s):return tuple(map(int,s.split('/')))
def splitset(k):
    # Positive aligned groups and zero/one remainder group. Unused SMs are
    # the whole remainder if it is not assigned to a running stream.
    for a in itertools.product(range(8,113,8),repeat=k):
        if sum(a)<=104:yield a
    for j in range(k):
        for a in itertools.product(range(8,113,8),repeat=k-1):
            if sum(a)<=104:yield (*a[:j],114-sum(a),*a[j:])
def predict(plan,sm):
    active=int(plan['active'])
    rows=parse(plan['rows']);lanes=parse(plan['lanes'])
    streams=[[] for _ in sm]
    for n,j in zip(rows,lanes):
        q=sm[j]*active
        streams[j].extend(min(q,n-t) for t in range(0,n,q))
    loads=[sum(a)*int(plan['vocab'])*8 for a in itertools.zip_longest(*streams,fillvalue=0)]
    C=52428800
    score=sum(max(1,d/C) for d in loads)+max(0,max(loads)/C-1)
    return len(loads),max(loads),score
def process(p):
    job=p['job']; pick=p['selected']
    k=len(parse(pick))
    pool={fmt(a) for a in splitset(k)}
    assert len(pool)==int(p['candidates']) and pick in pool
    times=defaultdict(dict); metrics=defaultdict(dict)
    for name,sm,t,x in raw(job,'time'):
        assert name==job and int(t) not in times[sm] and float(x)>0
        times[sm][int(t)]=float(x)
    for name,sm,r,passes,h,m,d in raw(job,'profile'):
        h,m,d=map(int,(h,m,d))
        assert name==job and int(r) not in metrics[sm] and min(h,m,d)>0
        metrics[sm][int(r)]=(100*h/(h+m),d/1e6)
    assert set(times)==set(metrics)==pool|{'off'}
    block={}
    for sm in sorted(times):
        t=times[sm]; c=metrics[sm]
        assert sorted(t)==list(range(101 if job.endswith('_b') else 21)) and sorted(c)==[0,1,2]
        a=sorted(t.values()); l2,mb=zip(*c.values())
        waves,peak,score=predict(p,parse(sm)) if sm!='off' else ('','','')
        block[sm]=dict(job=job,sm=sm,idle=114-sum(parse(sm)) if sm!='off' else '',selected=int(sm==pick),
            rounds=waves,peak_bytes=peak,score=score,l2_pct=st.median(l2),l2_min=min(l2),l2_max=max(l2),
            read_MB=st.median(mb),ms=st.median(a),q1=a[len(a)//4],q3=a[3*len(a)//4],trials=len(a))
    s=block[pick];off=block['off']
    assert abs(float(p['score'])-s['score'])<1e-6
    assert abs(min(block[x]['score'] for x in pool)-s['score'])<1e-6
    ranked=[block[x] for x in sorted(pool)]
    for col,desc,rank in [('ms',False,'time_rank'),('l2_pct',True,'l2_rank')]:
        order=sorted(ranked,key=lambda r:r[col],reverse=desc)
        last=None
        for i,r in enumerate(order,1):
            if last!=r[col]:index=i
            r[rank]=index;last=r[col]
        off[rank]=''
    fast=min(ranked,key=lambda r:(r['ms'],-r['l2_pct']))
    top=max(ranked,key=lambda r:(r['l2_pct'],-r['ms']))
    result=dict(job=job,rows=p['rows'],lanes=p['lanes'],candidates=len(pool),selected=pick,
        l2_rank=s['l2_rank'],time_rank=s['time_rank'],l2_gap=top['l2_pct']-s['l2_pct'],
        slowdown_pct=100*(s['ms']/fast['ms']-1),saving_pct=100*(1-s['ms']/off['ms']),
        within_1pct=sum(r['ms']<=1.01*fast['ms'] for r in ranked))
    for name,row in [('off',off),('chosen',s),('best_l2',top),('fastest',fast)]:
        for key in ('sm','l2_pct','read_MB','ms'):
            result[name+'_'+key]=row[key]
    print(job,len(pool),pick,'L2',s['l2_rank'],round(s['l2_pct'],2),'time',s['time_rank'],round(s['ms'],5),
        'highest',top['sm'],round(top['l2_pct'],2),round(top['ms'],4),'fast',fast['sm'],round(fast['l2_pct'],2),round(fast['ms'],5))
    return result,[off]+sorted(ranked,key=lambda r:r['time_rank'])
if __name__=='__main__':
    reports=[];allrows=[]
    for p in read('fixed.csv'):
        if p['job'][:2] not in ('wh','tm','tl') and not p['job'].endswith('_b'):continue
        if '--partial' in sys.argv and not Path('raw/'+p['job']+'_profile.csv').exists():continue
        r,rows=process(p)
        reports.append(r);allrows+=rows
    write('summary.csv',reports);write('allocations.csv',allrows)
