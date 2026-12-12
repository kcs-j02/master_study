"""Validate schedules and summarize evaluation data. Never used for scheduling."""
import csv
from pathlib import Path
from statistics import median

sizes = (512, 1024, 2048, 4096)
jobs = ('ncc','filter','order','pipeline')
policies = ('serial','height_shared','edge_shared','height_gc','edge_gc')


def read(path):
    with Path(path).open() as f:
        return list(csv.DictReader(f))


def validate(folder, job):
    plan = folder / f'plan_{job}.csv'
    assert plan.read_bytes() == Path(plan.name).read_bytes(), 'schedule changed with image count'
    if job == 'order':
        assert plan.read_bytes() == (folder / 'plan_filter.csv').read_bytes()
    steps = read(plan)
    schedules = {}
    for p in policies:
        tasks = [x for x in steps if x['policy']==p]
        schedule = {}
        for x in tasks:
            v, s, t = map(int, (x['task'], x['stream'], x['slot']))
            assert v not in schedule and s in range(1 if p=='serial' else 2)
            assert (s,t) not in schedule.values()
            parents = set(map(int,x['parents'].split()))
            assert all(schedule[u][1]<t for u in parents)
            assert {u for u in parents if schedule[u][0]!=s} == set(map(int,x['wait_for'].split()))
            schedule[v]=(s,t)
        assert set(schedule)==set(range(dict(ncc=5,filter=24,order=24,pipeline=29)[job]))
        schedules[p]=schedule
    for policy in ('height','edge'):
        assert schedules[policy+'_shared']==schedules[policy+'_gc']
    if job=='ncc':
        assert schedules['edge_gc']==schedules['height_gc']


def profile(folder, job, policy):
    values=[]
    for path in sorted(folder.glob('profiles*/'+job+'_'+policy+'.csv')):
        with Path(path).open() as f:
            parsed=list(csv.DictReader(line for line in f if line.startswith('"')))
        if len(parsed)!=2 or parsed[1]['Kernel Name']!='range':
            raise ValueError(path)
        values.append([float(parsed[1][k]) for k in (
            'lts__t_sector_hit_rate.pct','lts__t_sector_op_read_hit_rate.pct',
            'dram__bytes_read.sum','dram__bytes_write.sum')])
    if not values:
        return [0,'','','','']
    l2,read_hit,rd,wr=map(median,zip(*values))
    return [len(values),l2,read_hit,round(rd/1e6,3),round(wr/1e6,3)]


def main():
    results=[]
    for n in sizes:
        folder = Path('.') if n==2048 else Path(f'images_{n}')
        for job in jobs:
            validate(folder,job)
            times=read(folder/f'time_{job}.csv')
            assert len(times)==101*len(policies)
            for p in policies:
                group=[r for r in times if r['policy']==p]
                assert sorted(int(r['trial']) for r in group)==list(range(101))
                assert all(r['job']==job for r in group)
                info={(r['adjacent'],r['edges'],r['sync'],r['sm0'],r['sm1']) for r in group}
                assert len(info)==1
                ms=sorted(float(r['ms']) for r in group)
                results.append([n,job,p,*info.pop(),ms[25],ms[50],ms[75],*profile(folder,job,p)])
    with open('summary.csv','w') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow('images job policy adjacent edges sync sm0 sm1 q1_ms median_ms q3_ms profiles l2_pct l2_read_pct dram_read_MB dram_write_MB'.split())
        out.writerows(results)


if __name__=='__main__':
    main()
