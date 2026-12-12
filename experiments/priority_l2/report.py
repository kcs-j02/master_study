"""Join app-range reports to per-input GPU timings and CUDA timelines."""
from collections import defaultdict
from contextlib import closing
import csv
from pathlib import Path
import sqlite3
import statistics
import subprocess
import sys
import tempfile

from collect import APPS, POLICIES, METRICS, SEED, STEP, BATCH
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scheduler_comparison'))
from analyze import paired_test, write_csv


def read_profile(path):
    rows=list(csv.reader(path.open()))
    h=next(i for i,r in enumerate(rows) if r and r[0]=='ID')
    header=rows[h]
    units=dict(zip(header,rows[h+1]))
    assert units['dram__bytes_read.sum']=='byte' and units['lts__t_sector_hit_rate.pct']=='%'
    ranges=[dict(zip(header,r)) for r in rows[h+2:] if len(r)==len(header)]
    assert [int(r['ID']) for r in ranges]==list(range(BATCH)), path
    return [{label:float(r[key]) for key,label in METRICS.items()} for r in ranges]


def read_times(path,seed):
    line,=[r for r in path.read_text().splitlines() if r.startswith('verified_ms,')]
    _,s,*times=line.split(',')
    assert int(s)==seed and len(times)==30
    return statistics.mean(map(float,times))


def collect(out,profiles=True):
    rows=[]
    for app in APPS:
        for policy in POLICIES:
            for base in [0,BATCH]:
                stem=out/'profile'/f'{app}-{policy}-{base}'
                if profiles:
                    counter=read_profile(stem.with_suffix('.csv'))
                    ids=[int(l.split(',')[1]) for l in stem.with_suffix('.log').read_text().splitlines()
                         if l.startswith('verified_ms,')]
                    expected=[SEED+(base+j)*STEP for j in range(BATCH)]
                    assert ids and len(ids)%BATCH==0 and ids==expected*(len(ids)//BATCH)
                for j in range(BATCH):
                    i=j+base
                    seed=SEED+STEP*i
                    ms=read_times(out/'timing'/f'{app}-{policy}-{i}.log',seed)
                    rows.append(dict(app=app,policy=policy,seed=seed,ms=ms,
                                     **(counter[j] if profiles else {})))
    if profiles:
        counts=defaultdict(set)
        for r in rows:
            counts[r['app'],r['seed']].add((r['instructions'],r['blocks']))
        assert all(len(v)==1 for v in counts.values()), counts
    return rows


def summarize(rows,profiles=True):
    stats=[]
    for app in APPS:
        for baseline in ('id','submit','place'):
            for metric in (['ms','l2_pct','read_hit_pct','read_bytes','write_bytes'] if profiles else ['ms']):
                def samples(policy):
                    return {r['seed']:r[metric] for r in rows if r['policy']==policy and r['app']==app}
                a,b=samples(baseline),samples('rank')
                assert a.keys()==b.keys() and len(a)==2*BATCH
                before,after=([group[i] for i in sorted(a)] for group in (a,b))
                diff,_,p,lo,hi=paired_test(after,before)
                changes=[y-x for x,y in zip(before,after)]
                stats.append(dict(app=app,baseline=baseline,metric=metric,inputs=len(a),
                                  baseline_mean=statistics.mean(before),rank_mean=statistics.mean(after),
                                  rank_minus_baseline=diff,lower=lo,upper=hi,
                                  relative_pct=100*diff/statistics.mean(before),
                                  n_positive=sum(v>0 for v in changes),p=p))
    return stats


def timeline(out):
    records=[]
    for app in APPS:
        for policy in ('id','rank','submit'):
            report=out/'trace'/f'{app}-{policy}-0.nsys-rep'
            with tempfile.TemporaryDirectory() as d:
                db=Path(d)/'timeline.sqlite'
                subprocess.run(['nsys','export','-t','sqlite','-o',db,report],capture_output=True,check=True)
                with closing(sqlite3.connect(db)) as conn:
                    data=conn.execute("""
                      SELECT s.value, k.start,k.end,k.contextId,k.streamId
                      FROM CUPTI_ACTIVITY_KIND_KERNEL k JOIN StringIds s ON k.shortName=s.id
                      JOIN CUPTI_ACTIVITY_KIND_RUNTIME r ON k.correlationId=r.correlationId
                      ORDER BY r.start
                    """).fetchall()
            # Initialization, 3 warmups, 30 timed DAGs and one serial verification.
            data=data[-31*4:-4]
            assert len(data)==30*4
            for i in range(30):
                x,y,c,d=data[i*4:i*4+4]
                a,b=(x,y) if policy=='rank' else (y,x)
                assert a[0].split('<')[0] in ('bag_sum','weighted','grade','similarity'),a
                assert a[3:]!=b[3:] and a[2]<=c[1] and max(c[2],b[2])<=d[1]
                assert (a[3:]==c[3:])==(policy!='id')
                start=min(a[1],b[1])
                records.append(dict(app=app,policy=policy,trial=i+1,a_first=int(a[1]<b[1]),
                    a_start_ms=(a[1]-start)/1e6,b_start_ms=(b[1]-start)/1e6,
                    overlap_ms=max(0,min(a[2],b[2])-max(a[1],b[1]))/1e6,
                    a_end_ms=(a[2]-start)/1e6,b_end_ms=(b[2]-start)/1e6,
                    c_start_ms=(c[1]-start)/1e6,c_end_ms=(c[2]-start)/1e6,
                    c_wait_ms=(c[1]-a[2])/1e6,
                    d_start_ms=(d[1]-start)/1e6,total_ms=(d[2]-start)/1e6))
    write_csv(out/'timeline.csv',records)
    means=[]
    for app in APPS:
        for policy in ('id','rank','submit'):
            group=[r for r in records if r['app']==app and r['policy']==policy]
            means.append(dict(app=app,policy=policy,**{k:statistics.mean(r[k] for r in group)
                                for k in group[0] if k.endswith('_ms') or k=='a_first'}))
    write_csv(out/'trace_summary.csv',means)
    for r in means: print(r['app'],r['policy'],*[round(v,4) for v in list(r.values())[2:]])


if __name__=='__main__':
    out=Path(sys.argv[1])
    phase=sys.argv[2] if len(sys.argv)>2 else 'all'
    if phase in ('all','profile','timing'):
        profiles=phase!='timing'
        rows=collect(out,profiles)
        report=summarize(rows,profiles)
        if profiles:
            write_csv(out/'paired_inputs.csv',rows)
            write_csv(out/'summary.csv',report)
        for r in report:
            if r['metric'] in ('ms','l2_pct','read_bytes') and r['baseline']!='place':
                print(r['app'],r['baseline'],r['metric'],*[round(v,5) for v in list(r.values())[4:-1]])
    if phase in ('all','trace'): timeline(out)
