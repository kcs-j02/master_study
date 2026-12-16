"""Paired 114 vs 112 blocks per copy. Reuse the archived 7-arm sweep."""
import argparse
import csv
from pathlib import Path
import tempfile

import tail_sweep as sweep

sweep.sizes = (8,12,14,16,20,24,26,28,32)
sweep.out = sweep.out.parent/"block_compare"
sweep.out.mkdir(exist_ok=True)

def measure():
    with tempfile.TemporaryDirectory() as tmp:
        sweep.binary = Path(tmp)/"block_compare"
        sweep.build()
        for mib in sweep.sizes:
            sweep.measure(mib)

def save(name, rows):
    with (sweep.out / name).open('w') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def block_effect(rows):
    """Positive saving_pct means fewer blocks reduced the time, at fixed GC use."""
    import numpy as np
    rng = np.random.default_rng(117)
    for mib in sweep.sizes:
        root = sweep.out / str(mib)
        with (root/'timing.csv').open() as f:
            trials = {(r['config'],int(r['round'])):float(r['total_us']) for r in csv.DictReader(f)}
        stats = {r['config']:r for r in rows if r['mib']==mib}
        pairs = rng.integers(0,51,(5000,51))
        for name,old,new in [('plain','plain114','plain112'),('gc','split114','split112'),
                             ('gc_a_only','split114','split112_114')]:
            a,b = [np.array([trials[k,i] for i in range(51)]) for k in (old,new)]
            boot = 100*(1-np.median(b[pairs],axis=1)/np.median(a[pairs],axis=1))
            lo,hi = np.percentile(boot,[2.5,97.5])
            row = dict(mib=mib,comparison=name,old=old,new=new,
                       saved_us=np.median(a)-np.median(b),saving_pct=100*(1-np.median(b)/np.median(a)),
                       lo_pct=lo,hi_pct=hi,faster_rounds=int((b<a).sum()))
            for key,cfg in [('old',old),('new',new)]:
                for metric in ['total_us','l2_read_pct','dram_read_mib','a_us','b_us','end_a_minus_b_us',
                               'trace_a_last_start_us','trace_a_late_min','trace_a_late_max','trace_b_late_max']:
                    row[key+'_'+metric] = float(stats[cfg][metric])
            yield {k:round(v,6) if isinstance(v,float) else v for k,v in row.items()}

def summary():
    rows = [r for mib in sweep.sizes for r in sweep.summarize(mib)]
    save("summary.csv", rows)
    save("block_effect.csv",list(block_effect(rows)))
    save("gc_effect.csv",list(sweep.comparisons(rows)))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['measure','summary'])
    args = parser.parse_args()
    if args.action == 'measure':
        measure()
    else:
        summary()
