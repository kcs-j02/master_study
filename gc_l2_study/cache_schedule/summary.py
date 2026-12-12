from pathlib import Path
import csv,statistics as st
def read(f):
    with open(f) as src:return list(csv.DictReader(src))
def stats(job,p):
    data=[]
    for f in Path().glob(f'prof*/{job}_{p}.csv'):
        rows=list(csv.DictReader(x for x in f.read_text().splitlines() if x.startswith('"')))
        assert len(rows)==2 and rows[-1]['Kernel Name']=='range',f
        h,m,r=[int(rows[1][k+'.sum']) for k in ('lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read')]
        data.append((100*h/(h+m),r/1e6))
    return (len(data),*[round(st.median(c),4) for c in zip(*data)]) if data else (0,'','')
res=[]
for f in sorted(Path().glob('*_plans.csv')):
    job=f.stem[:-6]
    plans={r['method']:r for r in read(f)}
    log=Path(job+'.log').read_text().splitlines()
    raw=read(job+'_times.csv')
    t={p:{int(r['trial']):float(r['ms']) for r in raw if r['method']==p} for p in plans}
    assert len(raw)==707 and all(sorted(v)==list(range(101)) for v in t.values())
    assert plans['off']['lanes']==plans['cache']['lanes'] and plans['offeq']['lanes']==plans['equal']['lanes']
    med={p:st.median(v.values()) for p,v in t.items()}
    print(job,*[p+' '+str(round(med[p]*1000,1)) for p in ('serial','off','equal','prop','waves','cache')], 'gain',round((1-med['cache']/med['equal'])*100,1))
    for p,r in plans.items():
        assert p+' verified' in log
        sm=r['sm']
        if sm!='shared':
            a=list(map(int,sm.split('/')))
            assert sum(a)+int(r['idle'])==114 and len(a)<=5
            assert sum(x%8!=0 for x in a+[int(r['idle'])])==1
            assert set(map(int,r['lanes'].split('/')))==set(range(len(a)))
        q=sorted(t[p].values())
        res.append([job,*r.values(),q[25],q[50],q[75],round(100*(1-med['cache']/med[p]),4),sum(t['cache'][i]<t[p][i] for i in t[p]),*stats(job,p)])
with open('summary.csv','w') as f:
    out=csv.writer(f,lineterminator='\n')
    out.writerow(['job',*r.keys(),'q1','ms','q3','cache_saving_pct','cache_wins','profiles','L2_pct','read_MB'])
    out.writerows(res)
