"""Analyze each kernel separately. Report the first GC size within 95% of peak."""
import csv
from pathlib import Path
import sys
from statistics import median

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / 'results/gc_two_stage/sm_scaling'
with (root/'time.csv').open() as f:
    times = list(csv.DictReader(f))
assert len(times) == 4 * 14 * 100
assert 'verified all outputs on all 14 GC partitions' in (root/'time.log').read_text()
def write(name, data):
    with (root/name).open('w', newline='') as f:
        out = csv.DictWriter(f,fieldnames=data[0])
        out.writeheader()
        out.writerows(data)
def first_at(t, pct):
    return min(sm for sm in t if 100*min(t.values())/t[sm] >= pct)
summary,curve = [],[]
for op in ['scale2','scale3','add','product']:
    t,rounds = {},[{} for _ in range(10)]
    for sm in range(8,113,8):
        values = {(int(r['round']),int(r['rep'])):float(r['two_pass_us']) for r in times if r['kernel']==op and int(r['sm'])==sm}
        for j in range(10):
            rounds[j][sm]=median(values[j,k] for k in range(10))
        t[sm]=median(values.values())
    best=min(t.values())
    for sm in t:
        curve.append(dict(kernel=op,sm=sm,median_us=round(t[sm],6),speed_pct=round(100*best/t[sm],5),speedup_vs_8=round(t[8]/t[sm],5)))
    cut=first_at(t,95)
    per_round=[first_at(ts,95) for ts in rounds]
    summary.append(dict(kernel=op,first_90=first_at(t,90),first_95=cut,first_99=first_at(t,99),best_sm=min(t,key=t.get),best_us=round(best,6),at_95_us=round(t[cut],6),first95_min_round=min(per_round),first95_max_round=max(per_round)))
    print(op, [round(100*best/v,1) for v in t.values()], per_round)
write('curve.csv',curve)
write('summary.csv',summary)
print((root/'summary.csv').read_text())
