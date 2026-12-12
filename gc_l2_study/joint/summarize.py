"""Validate the paired schedules and summarize held-out GPU measurements."""
from pathlib import Path
from csv import DictReader,writer
from statistics import median
from collections import defaultdict

def read(name):
    with open(name) as f:return list(DictReader(f))

def rates(job,p):
    raw=[]
    for file in sorted(Path('.').glob(f'counters*/{job}_{p}.csv')):
        lines=file.read_text().splitlines()
        rows=list(DictReader(t for t in lines if t.startswith('"')))
        if len(rows)!=2 or rows[1]['Kernel Name']!='range':raise ValueError(file)
        a,b,d=[int(rows[1][key+'.sum']) for key in
               ('lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read')]
        assert min(a,b,d)>=0 and a+b>0
        raw.append((100*a/(a+b),d/1e6))
    if not raw:return [0,'','','','']
    hits,dram=zip(*raw)
    return [len(raw),*[round(v,4) for v in (median(hits),min(hits),max(hits),median(dram))]]

def check(job,configs,valid):
    schedule=defaultdict(list)
    verify=Path(f'check_{job}.log').read_text().splitlines()
    for r in read(f'plan_{job}.csv'):
        schedule[r['policy']].append((int(r['task']),int(r['stream']),int(r['step']),
            tuple(map(int,r['parents'].split())),tuple(map(int,r['wait_for'].split()))))
    assert set(configs)==set(schedule)
    assert sum(int(row['selected']) for row in configs.values())==1
    assert sum(int(row['best_multi']) for row in configs.values())==1
    n=len(schedule['one'])
    for p,steps in schedule.items():
        c=configs[p]
        w=int(c['width'])
        assert 1<=w<=5 and len(steps)==n
        assert f'{job} {p} verified' in verify
        if c['sm']!='shared':assert c['sm'] in valid
        owner={}
        last=[-1]*w
        adj=cross=0
        for v,s,t,pred,wait in steps:
            assert len(owner)==t and v not in owner and 0<=s<w
            assert tuple(u for u in pred if owner[u]!=s)==wait
            adj+=last[s] in pred
            cross+=len(wait)
            owner[v]=s
            last[s]=v
        assert sorted(owner)==list(range(n)) and set(owner.values())==set(range(w))
        assert (adj,cross)==(int(c['adjacent']),int(c['cross']))
        if p.startswith('joint'):
            assert steps==schedule['shared'+str(w)]
        if p=='same_equal':
            assert steps==schedule['joint'+str(w)]
    best=min(read(f'search_{job}.csv'),key=lambda c:float(c['score']))
    selected=next(x for x in configs.values() if x['selected']=='1')
    assert abs(float(best['score'])-float(selected['model_score']))<1e-6

def main():
    valid=read('valid.csv')
    for r in valid:
        asked=[int(x) for x in r['request'].split('/')]
        assert all(x>0 and x%8==0 for x in asked)
        assert sum(asked)+int(r['remainder'])==114
        assert r['status']=='CUDA_SUCCESS'
    assert len(valid)==193
    results=[]; effects=[]
    for path in sorted(Path('.').glob('config_*.csv')):
        job=path.stem[7:]
        cfg={r['policy']:r for r in read(path)}
        check(job,cfg,{r['sm'] for r in valid})
        times=defaultdict(dict)
        for r in read(f'time_{job}.csv'):
            p=r['policy'];t=int(r['trial'])
            assert r['job']==job and t not in times[p]
            times[p][t]=float(r['ms'])
        assert set(times)==set(cfg)
        for p,c in cfg.items():
            assert sorted(times[p])==list(range(101))
            vals=sorted(times[p].values())
            results.append([job,*c.values(),vals[25],vals[50],vals[75],*rates(job,p)])
        for p,c in cfg.items():
            if not p.startswith('joint'):continue
            q='shared'+c['width']
            a,b=[median(times[x].values()) for x in (q,p)]
            savings=sorted(100*(1-times[p][i]/times[q][i]) for i in range(101))
            effects.append([job,c['width'],c['sm'],c['selected'],a,b,round(100*(1-b/a),4),
                            sum(v>0 for v in savings),round(savings[25],3),round(savings[75],3)])
    with open('summary.csv','w') as f:
        w=writer(f,lineterminator='\n')
        w.writerow(['job',*next(iter(cfg.values())).keys(),'q1_ms','median_ms','q3_ms','n_profile',
                    'l2_pct','l2_min','l2_max','dram_read_MB'])
        w.writerows(results)
    with open('effects.csv','w') as f:
        w=writer(f,lineterminator='\n')
        w.writerow('job width sm selected shared_ms gc_ms reduction_pct faster_trials paired_q1_pct paired_q3_pct'.split())
        w.writerows(effects)
if __name__=='__main__':main()
