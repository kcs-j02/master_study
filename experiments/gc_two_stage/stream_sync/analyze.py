import csv
from pathlib import Path
import sys
import numpy as np

root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[3]/'results/gc_two_stage/stream_sync'
with (root/'time.csv').open() as f:
    rows=list(csv.DictReader(f))
assert 'verified all outputs for both placements, 400 pairs' in (root/'time.log').read_text()
assert len(rows)==800
t=np.zeros((400,2))
for j,r in enumerate(rows):
    k=('separate','same').index(r['placement'])
    assert int(r['pair'])==j//2 and int(r['slot'])==j%2 and int(r['edge_waits'])==1-k
    t[j//2,k]=float(r['total_us'])
assert np.all(t>0) and sum(r['placement']=='same' for r in rows[::2])==200
med=np.median(t,axis=0)
sample=np.random.default_rng(610).integers(0,400,(10000,400))
m=np.median(t[sample],axis=1)
lo,hi=np.percentile(m[:,0]-m[:,1],[2.5,97.5])
with (root/'summary.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['pairs','separate_us','same_us','saving_us','saving_pct','ci95_low_us','ci95_high_us','same_wins'])
    w.writerow([400,*[round(x,6) for x in [*med,med[0]-med[1],100*(1-med[1]/med[0]),lo,hi]],sum(t[:,0]>t[:,1])])
print((root/'summary.csv').read_text())
