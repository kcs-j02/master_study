"""Summarize the independent timing and Nsight Compute runs for slide 11."""
from pathlib import Path
import csv
import re
import sys
import numpy as np


def write(path, rows):
    with path.open('w', newline='') as f:
        table = csv.DictWriter(f, fieldnames=list(rows[0]))
        table.writeheader()
        table.writerows(rows)


def analyze(root, size):
    src = root / f'{size}MiB'
    for name, n in [('time', 200), ('profile', 6)]:
        assert f'All outputs verified for both orders, {n} pairs.' in (src / f'{name}.log').read_text()
    with (src / 'time.csv').open() as stream:
        times = list(csv.DictReader(stream))
    assert len(times) == 400
    orders = ('ABC', 'ACB')
    pairs = np.zeros((200, 2))
    for j, row in enumerate(times):
        assert int(row['pair']) == j // 2 and int(row['slot']) == j % 2
        pairs[j // 2, orders.index(row['order'])] = float(row['total_us'])
    assert np.all(pairs > 0)
    assert sum(t['order'] == 'ABC' for t in times[::2]) == 100
    med = np.median(pairs, axis=0)
    # Resample whole pairs. Estimate the difference of medians, not the
    # median of within-pair differences.
    idx = np.random.default_rng(715).integers(0, len(pairs), (10000, len(pairs)))
    samples = np.median(pairs[idx], axis=1)
    lo, hi = np.percentile(samples[:, 0] - samples[:, 1], [2.5, 97.5])
    with (src / 'profile.csv').open() as f:
        rows = [r for r in csv.DictReader(x for x in f if x.startswith('"')) if r['ID']]
    assert len(rows) == 36
    metrics = []
    for j in range(0, len(rows), 3):
        group = rows[j:j+3]
        order = ''.join('ABC'[int(re.search(r'matrix<(\d)>', r['Kernel Name'])[1])] for r in group)
        assert order == orders[(j // 3 % 2) ^ (j // 6 % 2)]
        for op, r in zip(order, group):
            hits = int(r['lts__t_sectors_op_read_lookup_hit.sum'])
            misses = int(r['lts__t_sectors_op_read_lookup_miss.sum'])
            metrics.append(dict(pair=j//6, order=order, op=op, hits=hits, misses=misses,
                                l2_read_pct=100*hits/(hits+misses),
                                dram_read_MiB=int(r['dram__bytes_read.sum']) / 2**20))
    write(src / 'counters.csv', metrics)
    result = dict(input_MiB=size, pairs=len(pairs), ABC_us=med[0], ACB_us=med[1],
                  saved_us=med[0]-med[1], saved_pct=100*(1-med[1]/med[0]),
                  ci95_low_us=lo, ci95_high_us=hi, ACB_wins=int(sum(pairs[:,0]>pairs[:,1])))
    for order in orders:
        c = [m for m in metrics if m['order']==order and m['op']=='C']
        assert len(c) == 6
        for key in ('l2_read_pct','dram_read_MiB'):
            result[f'{order}_C_{key}'] = np.median([m[key] for m in c])
    return {k:round(float(v), 6) if isinstance(v, np.floating) else v for k,v in result.items()}


if __name__ == '__main__':
    root = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[3]/'results/gc_two_stage/reuse_order'
    write(root / 'summary.csv', [analyze(root, size) for size in (32,16)])
    print((root / 'summary.csv').read_text())
