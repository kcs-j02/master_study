"""Paired differences in Image Processing times and non-overlapping stages."""

import argparse
import csv
from pathlib import Path
from statistics import mean

from analyze import paired_test, write_csv


def load_runs(path):
    runs = {}
    with path.open() as data:
        for row in csv.DictReader(data):
            key = row.get('layout', 'original'), row['scenario'], row['mode']
            group = runs.setdefault(key, {})
            pair = int(row['pair'])
            if pair in group:
                raise ValueError(f'duplicate {key} pair {pair}')
            end = [float(row[f'end_{task}_ms']) for task in range(11)]
            total = float(row['gpu_ms'])
            merge = max(end[7], end[8])
            if not (0 < end[1] <= end[4] <= merge <= end[9] <= end[10] == total):
                raise ValueError(f'inconsistent order for {key}, pair {pair}')
            group[pair] = {
                'total': total,
                'through_large_blur': end[1],
                'after_large_blur': total - end[1],
                'large_blur_to_sobel': end[4] - end[1],
                'sobel_to_merge_ready': merge - end[4],
                'merge_ready_to_end': total - merge,
            }
    pair_ids = sorted(next(iter(runs.values())))
    if len(pair_ids) < 2 or any(sorted(group) != pair_ids for group in runs.values()):
        raise ValueError('expected complete pairs')
    return runs, pair_ids


def compare(name, metric, a, b):
    delta, _, p, low, high = paired_test(a, b)
    return dict(comparison=name, metric=metric, pairs=len(a), a_ms=mean(a), b_ms=mean(b),
                a_minus_b_ms=delta, ci95_low_ms=low, ci95_high_ms=high, p_value=p)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    args = parser.parse_args()
    runs, pairs = load_runs(args.input)
    results = []
    savings = {}
    for layout, scenario in sorted({key[:2] for key in runs}):
        prefix = f'{layout}/{scenario}'
        for metric in runs[layout, scenario, 'shared'][pairs[0]]:
            off, on = ([runs[layout, scenario, mode][i][metric] for i in pairs]
                       for mode in ('shared', 'partitioned'))
            results.append(compare(f'{prefix}:shared-partitioned', metric, off, on))
            savings[layout, scenario, metric] = [x - y for x, y in zip(off, on)]
    for (layout, scenario, metric), values in savings.items():
        if layout == 'contiguous':
            results.append(compare(f'{scenario}:GC savings original-contiguous', metric,
                                   savings['original', scenario, metric], values))
        if scenario in ('large_first', 'separate') and (layout, 'original', metric) in savings:
            results.append(compare(f'{layout}:GC savings original-{scenario}', metric,
                                   savings[layout, 'original', metric], values))
    write_csv(args.input.with_stem(args.input.stem + '_summary'), results)
    for row in results:
        if row['metric'] in ('total', 'through_large_blur'):
            print(f"{row['comparison']} {row['metric']}: {row['a_ms']:.2f} - {row['b_ms']:.2f}"
                  f" = {row['a_minus_b_ms']:.2f} ms [{row['ci95_low_ms']:.2f}, {row['ci95_high_ms']:.2f}]")


if __name__ == '__main__':
    main()
