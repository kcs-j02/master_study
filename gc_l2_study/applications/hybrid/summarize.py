from pathlib import Path
from collections import defaultdict
import csv,statistics as st,sys,gzip
def read(name):
    with open(name) as f:return list(csv.DictReader(f))
def write(name,rows):
    with open(name,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def raw(job,mode):
    p=Path('raw')/f'{job}_{mode}.csv'
    if p.exists():return csv.reader(p.read_text().splitlines())
    with gzip.open(str(p)+'.gz','rt') as f:return list(csv.reader(f))
def process(p,partial):
    job=p['job'];fixed=p['workers']
    pool={str(x) for x in [*range(8,105,8),*range(10,115,8)]} if p['candidates']=='27' else {fixed}
    assert fixed in pool
    ts=defaultdict(dict);c=defaultdict(dict)
    for key,size,early,t,ms,main,worker,before,order,create,host,wall in raw(job,'time'):
        key2=size if early=='1' else 'defer'
        assert key==job and int(t) not in ts[key2]
        assert early=='1' or size==fixed
        assert sorted(map(int,order.split('/')))==list(range(1,1+len(fixed.split('/'))))
        assert float(ms)==max(float(main),float(worker)) and float(ms)>0
        assert abs(float(create)+float(host)-float(wall))<0.01
        ts[key2][int(t)]=[float(x) for x in (ms,main,worker,before,create,host,wall)]
    assert set(ts)==pool|{'off','defer'}
    if not partial or Path('raw/'+job+'_profile.csv').exists():
        for key,size,r,h,m,d in raw(job,'profile'):
            assert key==job and int(r) not in c[size]
            h,m,d=map(int,(h,m,d))
            assert min(h,m,d)>0
            c[size][int(r)]=(100*h/(h+m),d/1e6)
        assert set(c)==pool|{'off'} and all(sorted(a)==[0,1,2] for a in c.values())
    block={}
    for size,t in ts.items():
        assert sorted(t)==list(range(101))
        ms,main,worker,before,create,host,wall=zip(*t.values())
        counter=c.get(size)
        l2,mb=map(st.median,zip(*counter.values())) if counter else ('','')
        block[size]=dict(job=job,workers=fixed if size=='defer' else size,release='end' if size=='defer' else 'as_done',
            selected=int(size==fixed),l2_pct=l2,read_MB=mb,ms=st.median(ms),q1=sorted(ms)[25],q3=sorted(ms)[75],
            main_ms=st.median(main),workers_ms=st.median(worker),all_workers_first=sum(a>b for a,b in zip(main,worker)),
            released_before_main_done=sum(x>0 for x in before),create_us=st.median(create),run_release_us=st.median(host),
            total_us=st.median(wall))
    s=block[fixed];off=block['off'];end=block['defer']
    opts=[block[x] for x in sorted(pool)]
    for col,rev,rank in [('ms',False,'time_rank'),('l2_pct',True,'l2_rank'),('total_us',False,'wall_rank')]:
        for a in block.values():a[rank]=''
        if col=='l2_pct' and not c:continue
        for a in opts:a[rank]=1+sum((b[col]>a[col] if rev else b[col]<a[col]) for b in opts)
    fastest=min(opts,key=lambda x:x['ms']); top=max(opts,key=lambda x:x['l2_pct'])
    out=dict(job=job,rows=p['rows'],lanes=p['lanes'],candidates=len(pool),chosen=fixed,
        l2_rank=s['l2_rank'],time_rank=s['time_rank'],off_ms=off['ms'],chosen_ms=s['ms'],saving=100*(1-s['ms']/off['ms']),
        off_l2=off['l2_pct'],chosen_l2=s['l2_pct'],best_l2_sm=top['workers'] if c else '',best_l2=top['l2_pct'],fastest_sm=fastest['workers'],fastest_ms=fastest['ms'],off_total_us=off['total_us'],total_us=s['total_us'],
        delayed_ms=end['ms'],delayed_total_us=end['total_us'],workers_first=s['all_workers_first'],released_first=s['released_before_main_done'])
    print(job,fixed,'first',out['workers_first'],out['released_first'],'gpu',*[round(x['ms'],5) for x in [off,s,end]],'wall',*[round(x['total_us'],1) for x in [off,s,end]],'L2',out['l2_rank'],out['time_rank'])
    sorted_options=sorted(opts,key=lambda r:r['time_rank'])
    if len(pool)==1:
        for key in ('time_rank','l2_rank','wall_rank'):s[key]=''
        for key in ('time_rank','l2_rank','fastest_ms','fastest_sm','best_l2_sm','best_l2'):out[key]=''
    return out,[off,end]+sorted_options
if __name__=='__main__':
    reports=[];allrows=[]
    for p in read('fixed.csv'):
        if '--partial' in sys.argv and not Path('raw/'+p['job']+'_time.csv').exists():continue
        if p['job'][:2] not in ('wh','tm','tl') and not p['job'].endswith('_b'):continue
        r,rows=process(p,'--partial' in sys.argv)
        reports.append(r);allrows+=rows
    write('summary.csv',reports);write('allocations.csv',allrows)
