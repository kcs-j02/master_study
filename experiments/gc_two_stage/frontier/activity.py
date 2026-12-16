"""Validate app-range labels and summarize per-SM work in the NCC diagnostic."""
import csv
from pathlib import Path
from statistics import median
from collections import defaultdict
from sys import argv

out=Path(argv[1]) if len(argv)>1 else Path(__file__).resolve().parents[3]/'results/gc_two_stage/frontier'
log=(out/'ncc_activity.log').read_text().splitlines()
labels=[s.split(',') for s in log if s.startswith('pipeline,')]
raw=list(csv.DictReader(s for s in log if s.startswith('"')))[1:]
arms=['serial0']+['hlf'+str(w) for w in range(0,113,8)]
assert len(raw)==48 and labels==labels[:48]*(len(labels)//48)
assert {(a,int(i)) for _,a,i in labels}=={(a,i) for a in arms for i in range(3)}
groups=defaultdict(list)
for i,((job,arm,trial),r) in enumerate(zip(labels,raw)):
    assert r['Kernel Name']=='range' and int(r['ID'])==i
    groups[arm].append(dict(blocks=int(r['sm__ctas_launched.sum']),
        max_blocks_per_sm=int(r['sm__ctas_launched.max']),
        instructions=int(r['sm__inst_executed.sum']),
        max_active_cycles_per_sm=int(r['sm__cycles_active.max'])))
for col in ('blocks','instructions'):
    assert len({row[col] for rows in groups.values() for row in rows})==1
rows=[dict(source=a,**{k:median(r[k] for r in groups[a]) for k in groups[a][0]}) for a in arms]
with (out/'ncc_activity.csv').open('w') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
