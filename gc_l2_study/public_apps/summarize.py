"""Validate trace metadata, derive hardware ratios, and separate order and GC effects."""
from pathlib import Path
import csv
from statistics import median

JOBS={'conv':48,'dct':72,'gaussian':96,'flow':7638}
POLICIES=['serial','height_shared','edge_shared','height_gc','edge_gc']

def read(name):
    with open(name) as f:
        return list(csv.DictReader(f))

def metrics(job,policy):
    if policy=='serial':return ['']*5
    path=Path('counters')/f'{job}_{policy}.csv'
    lines=path.read_text().splitlines()
    rows=list(csv.DictReader(line for line in lines if line.startswith('"')))
    if len(rows)!=2 or rows[1]['Kernel Name']!='range':
        raise ValueError(f'Not a complete range: {path}')
    hit,miss,dram=(int(rows[1][k+'.sum']) for k in [
        'lts__t_sectors_lookup_hit','lts__t_sectors_lookup_miss','dram__bytes_read'])
    assert hit>=0 and miss>=0 and hit+miss>0
    return [hit,miss,round(100*hit/(hit+miss),3),round(dram/1e6,4),
            sum('Connected to process' in line for line in lines)]

def check_plan(rows,policy,expected,meta):
    positions={}
    used=set()
    adjacent=edges=sync=0
    for r in rows:
        if r['policy']!=policy:continue
        v,s,t=map(int,(r['task'],r['stream'],r['slot']))
        assert 0<=s<(1 if policy=='serial' else 2)
        assert v not in positions and (s,t) not in used
        pred=set(map(int,r['parents'].split()))
        assert all(positions[u][1]<t for u in pred)
        crossed={u for u in pred if positions[u][0]!=s}
        assert set(map(int,r['wait_for'].split()))==crossed
        edges+=len(pred)
        sync+=len(crossed)
        adjacent+=sum(positions[u]==(s,t-1) for u in pred)
        positions[v]=(s,t)
        used.add((s,t))
    assert set(positions)==set(range(expected))
    assert meta==(adjacent,edges,sync,*((58,56) if policy.endswith('_gc') else (0,0)))
    return positions

def main():
    result=[]
    effects=[]
    for job,n in JOBS.items():
        times=read(f'time_{job}.csv')
        plans=read(f'plan_{job}.csv')
        assert len(times)==505 and len(plans)==5*n
        checks=Path(f'check_{job}.log').read_text().splitlines()
        by_policy={}
        schedules={}
        for policy in POLICIES:
            assert f'{job},{policy},all pixels match upstream' in checks
            data=[r for r in times if r['policy']==policy]
            assert all(r['job']==job for r in data)
            assert sorted(int(r['trial']) for r in data)==list(range(101))
            meta={tuple(int(r[k]) for k in ['adjacent','edges','sync','sm0','sm1']) for r in data}
            assert len(meta)==1
            values=meta.pop()
            schedules[policy]=check_plan(plans,policy,n,values)
            by_policy[policy]=[float(r['ms']) for r in sorted(data,key=lambda r:int(r['trial']))]
            t=sorted(by_policy[policy])
            assert t[0]>0
            result.append([job,policy,n,*values,t[25],t[50],t[75],*metrics(job,policy)])
        for strategy in ('edge','height'):
            assert schedules[strategy+'_shared']==schedules[strategy+'_gc']
        for a,b in [('height_gc','edge_gc'),('height_shared','edge_shared'),
                    ('edge_shared','edge_gc'),('height_shared','edge_gc'),('serial','edge_gc')]:
            x,y=by_policy[a],by_policy[b]
            savings=sorted(100*(1-j/i) for i,j in zip(x,y))
            effects.append([job,a,b,round(100*(1-median(y)/median(x)),3),
                sum(j<i for i,j in zip(x,y)),*[round(savings[i],3) for i in (25,50,75)]])
    for name,head,rows in [
        ('summary','job policy tasks adjacent edges sync sm0 sm1 q1_ms median_ms q3_ms l2_hits l2_misses l2_pct dram_read_MB passes',result),
        ('effects','job baseline variant reduction_pct faster_trials paired_q1_pct paired_q2_pct paired_q3_pct',effects)]:
        with open(name+'.csv','w') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(head.split())
            w.writerows(rows)
if __name__=='__main__':main()
