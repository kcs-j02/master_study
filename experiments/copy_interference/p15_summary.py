"""Compute medians from the separate timing and per-block trace runs for P15."""
from pathlib import Path
from statistics import median
import csv
import sys

root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[2]/'results/copy_interference/p15'
def rows(name):
    with (root/name).open() as f:
        return list(csv.DictReader(f))
timing,blocks=rows('timing.csv'),rows('blocks.csv')
summary=[]
for mode in ('plain_serial','gc_serial','gc_parallel','plain_serial_112','gc_serial_112','gc_parallel_112'):
    runs=[r for r in timing if r['config']==mode]
    n=112 if mode.endswith('112') else 114
    assert len(runs)==51 and all(int(r['blocks_a'])==n and int(r['blocks_b'])==114 for r in runs)
    late,starts,ends,tail=[],[],[],[]
    for j in range(11):
        trace=[(int(r['start_ns']),int(r['stop_ns'])) for r in blocks if r['config']==mode and int(r['round'])==j]
        assert len(trace)==n
        start=min(a for a,b in trace)
        first_end=min(b for a,b in trace)
        last_end=max(b for a,b in trace)
        early_end=max(b for a,b in trace if a<first_end)
        late.append(sum(a>=first_end for a,b in trace))
        starts.append((max(a for a,b in trace)-start)/1000)
        ends.append((last_end-start)/1000)
        tail.append((last_end-early_end)/1000)
    summary.append(dict(config=mode,blocks_a=n,a_us=round(median(float(r['a_us']) for r in runs),3),
                        late_min=min(late),late_max=max(late),last_start_us=median(starts),
                        trace_us=median(ends),tail_only_us=median(tail)))
with (root/'summary.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=summary[0])
    w.writeheader()
    w.writerows(summary)
print((root/'summary.csv').read_text())
