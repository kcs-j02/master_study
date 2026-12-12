"""Summarize matched H100 runs. One observation per process."""
import csv
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scheduler_comparison'))
from analyze import paired_test, write_csv


def collect(path):
    with path.open() as f:
        rows = list(csv.reader(f))
    if 'profile-' in path.name:
        start = next(i for i, row in enumerate(rows) if row and row[0] == 'ID')
        record, = [dict(zip(rows[start], r)) for r in rows[start+2:] if len(r)==len(rows[start])]
        wide = path.name.startswith(('grid_', 'tuned_'))
        assert float(record['sm__ctas_launched.sum']) == (16384 if wide else 1024)
        assert float(record['smsp__inst_executed.sum']) == (78249984 if wide else 75669504)
        return dict(l2_pct=float(record['lts__t_sector_hit_rate.pct']),
                    l2_read_pct=float(record['lts__t_sector_op_read_hit_rate.pct']),
                    dram_read_gb=float(record['dram__bytes_read.sum']) / 1e9)
    values = [float(r[-1]) for r in rows if len(r)==11]
    assert len(values) == 30
    return dict(elapsed_ms=statistics.mean(values))


def main(folder):
    summary = []
    for case in ['main', 'grid', 'long', 'reduced', 'tuned',
                 'profile', 'grid_profile', 'reduced_profile', 'tuned_profile']:
        sm = 64 if case.startswith('tuned') else 32
        modes = [[collect(folder/f'{case}-{i}-{gc}.csv') for i in range(1,7)] for gc in [0,sm]]
        for metric in modes[0][0]:
            off, on = [[r[metric] for r in group] for group in modes]
            delta, _, p, low, high = paired_test(on, off)
            row = dict(case=case, metric=metric, pairs=len(off), gc_sm=sm, shared=statistics.mean(off),
                       gc=statistics.mean(on), delta=delta, low=low, high=high,
                       change_pct=100*delta/statistics.mean(off), p=p)
            print(case, metric, *(round(row[k], 5) for k in ['shared','gc','delta','low','high','change_pct']))
            summary.append(row)
    write_csv(folder / 'summary.csv', summary)


if __name__=='__main__':
    main(Path(sys.argv[1]))
