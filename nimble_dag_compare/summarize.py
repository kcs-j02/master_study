"""Summarize timing after the experiment. No measurements go to the planner."""
import csv
import sys
from collections import defaultdict
from statistics import median

cases = ['short_first', 'long_first', 'balanced', 'heavy_short']
conditions = [('serial', 'shared')] + [
    (policy, split) for split in ['shared', 'equal', 'length']
    for policy in ['nimble', 'critical']]
groups = defaultdict(dict)
info = {}
with open(sys.argv[1] if len(sys.argv) > 1 else 'results.csv') as f:
    for row in csv.DictReader(f):
        key = row['case'], row['policy'], row['split']
        trial = int(row['trial'])
        meta = tuple(row[k] for k in ('sm_a', 'sm_b', 'sync', 'critical_sync'))
        if meta != info.setdefault(key, meta) or trial in groups[key]:
            raise ValueError(f'inconsistent metadata or duplicate trial for {key}')
        groups[key][trial] = float(row['ms'])
expected = {(case, *cond) for case in cases for cond in conditions}
if groups.keys() != expected or any(set(v) != set(range(101)) for v in groups.values()):
    raise ValueError('expected 101 trials for each of 28 configurations')
times = {k: median(v.values()) for k, v in groups.items()}
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['case','policy','split','sm_a','sm_b','sync','critical_sync',
              'q1_ms','median_ms','q3_ms','speedup_vs_serial','reduction_vs_nimble_pct'])
for case in cases:
    serial = times[case, 'serial', 'shared']
    for policy, split in conditions:
        k = case, policy, split
        t = times[k]
        values = sorted(groups[k].values())
        change = 100*(1-t/times[case, 'nimble', split])
        out.writerow([*k, *info[k], values[25], t, values[75], f'{serial/t:.4f}',
                      f'{change:.2f}' if policy == 'critical' else ''])
