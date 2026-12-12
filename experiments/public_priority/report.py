"""Rebuild the paired summaries and inspect dependencies in the CUDA traces."""
from contextlib import closing
from pathlib import Path
import csv
import sqlite3
import statistics
import subprocess
import sys
import tempfile

from collect import APPS, METHODS, CONTROLS, WEB_METHODS, METRICS, N
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scheduler_comparison'))
from analyze import paired_test, write_csv


def profile(stem, batch=4):
    with stem.with_suffix('.csv').open() as f:
        lines = list(csv.reader(f))
    h = next(i for i, r in enumerate(lines) if r and r[0] == 'ID')
    header = lines[h]
    units = dict(zip(header, lines[h+1]))
    assert units['dram__bytes_read.sum'] == 'byte' and units['lts__t_sector_hit_rate.pct'] == '%'
    ranges = [dict(zip(header,r)) for r in lines[h+2:] if len(r) == len(header)]
    assert [int(r['ID']) for r in ranges] == list(range(batch)), stem
    ids = [int(l.split(',')[1]) for l in stem.with_suffix('.log').read_text().splitlines()
           if l.startswith('verified_ms,')]
    assert ids and ids == list(range(batch)) * (len(ids)//batch), stem
    return [{label:float(r[key]) for key,label in METRICS.items()} for r in ranges]


def summarize(out, methods, apps=APPS, batch=4):
    rows, summary = [], []
    for app in apps:
        groups = {}
        for mode in methods:
            counters = []
            if mode != 'serial' or methods in (CONTROLS, WEB_METHODS):
                for base in range(0,N,batch):
                    counters.extend(profile(out/'profile'/f'{app}-{mode}-{base}',batch))
            groups[mode] = []
            for i in range(N):
                log = out/'timing'/f'{app}-{mode}-{i}.log'
                line, = [r for r in log.read_text().splitlines() if r.startswith('verified_ms,')]
                _, idx, *times = line.split(',')
                assert idx == '0' and len(times) == 30
                row = dict(app=app, policy=mode, pair=i, input_id=i if app in ('movie','image') else 0,
                           ms=statistics.mean(map(float,times)))
                if counters:
                    row.update(counters[i])
                groups[mode].append(row)
                rows.append(row)
        for i in range(N):
            assert len({g[i]['blocks'] for g in groups.values() if 'blocks' in g[i]}) == 1
        for mode in methods[1:]:
            for metric in ['ms', *METRICS.values()]:
                if metric not in groups[mode][0]:
                    continue
                a,b = ([r[metric] for r in groups[m]] for m in (mode,'rank'))
                diff,_,_,lo,hi = paired_test(b,a)
                summary.append(dict(app=app,baseline=mode,metric=metric,pairs=N,
                    baseline_mean=statistics.mean(a),rank_mean=statistics.mean(b),
                    rank_minus_baseline=diff,lower=lo,upper=hi,
                    relative_pct=100*diff/statistics.mean(a),
                    n_positive=sum(y>x for x,y in zip(a,b)),
                    n_negative=sum(y<x for x,y in zip(a,b))))
    write_csv(out/'paired_inputs.csv',rows)
    write_csv(out/'summary.csv',summary)
    for row in summary:
        if row['metric'] in ('ms','l2_pct','dram_bytes'):
            print(*list(row.values())[:3],*[round(v,5) for v in list(row.values())[4:]])


def timeline(out, methods, apps=APPS):
    records, means = [], []
    for app in apps:
        for mode in methods:
            if mode == 'serial':
                continue
            report = out/'trace'/f'{app}-{mode}-0.nsys-rep'
            with tempfile.TemporaryDirectory() as tmp:
                db = Path(tmp)/'timeline.sqlite'
                subprocess.run(['nsys','export','-t','sqlite','-o',db,report],capture_output=True,check=True)
                with closing(sqlite3.connect(db)) as conn:
                    data = conn.execute("""
                      SELECT s.value, k.start,k.end,k.contextId,k.streamId
                      FROM CUPTI_ACTIVITY_KIND_KERNEL k JOIN StringIds s ON k.shortName=s.id
                      JOIN CUPTI_ACTIVITY_KIND_RUNTIME r ON k.correlationId=r.correlationId
                      ORDER BY r.start
                    """).fetchall()
            assert len(data) == 34*4, report
            # Drop three warmups and one serial verification.
            group = []
            for i in range(30):
                j = (i+3)*4
                x,y,c,d = data[j:j+4]
                a,b = (y,x) if mode in ('id','submit') else (x,y)
                kernel = {'graph':'DeviceSegmentedReduceKernel','movie':'EmbeddingLookUpKernel',
                          'image':'convolutionRowsKernel'}['graph' if methods==WEB_METHODS else app]
                if app=='DIV2K':
                    kernel='transform_kernel'
                    assert b[0]==c[0]=='DeviceSegmentedReduceKernel'
                assert a[0] == kernel and d[0] == 'transform_kernel'
                assert a[3:] != b[3:] and a[2] <= c[1] and max(c[2],b[2]) <= d[1]
                assert (a[3:] == c[3:]) == (mode not in ('id','place'))
                assert c[3:] != d[3:]
                start = min(a[1],b[1])
                group.append(dict(app=app,policy=mode,trial=i+1,a_first=int(a[1]<b[1]),
                    a_start_ms=(a[1]-start)/1e6,b_start_ms=(b[1]-start)/1e6,
                    overlap_ms=max(0,min(a[2],b[2])-max(a[1],b[1]))/1e6,
                    bc_overlap_ms=max(0,min(c[2],b[2])-max(c[1],b[1]))/1e6,
                    a_end_ms=(a[2]-start)/1e6,b_end_ms=(b[2]-start)/1e6,
                    c_start_ms=(c[1]-start)/1e6,c_end_ms=(c[2]-start)/1e6,
                    c_wait_ms=(c[1]-a[2])/1e6,
                    d_start_ms=(d[1]-start)/1e6,total_ms=(d[2]-start)/1e6))
            records.extend(group)
            means.append(dict(app=app,policy=mode,**{k:statistics.mean(r[k] for r in group)
                        for k in group[0] if k.endswith('_ms') or k=='a_first'}))
    write_csv(out/'timeline.csv',records)
    write_csv(out/'trace_summary.csv',means)
    for r in means:
        print(r['app'],r['policy'],*[round(v,4) for v in list(r.values())[2:]])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--web',action='store_true')
    parser.add_argument('--numeric',action='store_true')
    args=parser.parse_args()
    root=args.root
    if args.numeric:
        from numeric_inputs import CASES, GENERAL
        summarize(root,WEB_METHODS,CASES,batch=N)
        timeline(root,WEB_METHODS,CASES)
        if (root/'general').exists():
            summarize(root/'general',WEB_METHODS,GENERAL,batch=N)
            timeline(root/'general',WEB_METHODS,GENERAL)
        sys.exit(0)
    if args.web:
        from web_inputs import WEB
        summarize(root,WEB_METHODS,WEB)
        timeline(root,WEB_METHODS,WEB)
        sys.exit(0)
    for folder,methods in [(root,METHODS),(root/'controls',CONTROLS)]:
        if folder.exists():
            summarize(folder,methods)
            timeline(folder,methods)
