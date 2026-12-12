"""Collect both independent blurs in one Nsight Compute application range."""

import argparse
import csv
from pathlib import Path
import subprocess

from analyze import paired_test, write_csv
from profile_image_waits import STG

COUNTERS = {
    'sm__ctas_launched.sum': 'blocks',
    'smsp__warps_active.sum': 'active_warp_cycles',
    'smsp__warps_issue_stalled_long_scoreboard.sum': 'long_scoreboard_warp_cycles',
    'smsp__warp_issue_stalled_long_scoreboard_per_warp_active.pct': 'long_scoreboard_pct',
    'dram__bytes_read.sum': 'dram_read_bytes',
    'dram__bytes_write.sum': 'dram_write_bytes',
    'lts__t_sector_hit_rate.pct': 'l2_hit_pct',
    'l1tex__t_sector_hit_rate.pct': 'l1_hit_pct',
    'gpu__time_duration.sum': 'range_ns',
    'smsp__inst_executed.sum': 'instructions',
}


def measure(binary, first, mode, path, inputs='common', execution='parallel'):
    command = [
        'ncu', '--replay-mode', 'app-range', '--csv',
        '--page', 'raw', '--cache-control', 'none', '--clock-control', 'none',
        '--metrics', ','.join(COUNTERS), '--log-file', path, binary, STG, str(first), mode,
    ]
    if inputs != 'common' or execution != 'parallel':
        command.extend([inputs, execution])
    proc = subprocess.run(command, capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(f'{proc.stderr} {proc.stdout} see {path}')
    with path.open() as file:
        rows = csv.reader(file)
        header = next((r for r in rows if r and r[0] == 'ID'), None)
        if not header:
            raise ValueError(f'no range in {path}')
        units = dict(zip(header, next(rows)))
        if units['gpu__time_duration.sum'] != 'ns' or units['dram__bytes_read.sum'] != 'byte':
            raise ValueError(f'check metric units in {path}')
        record, = [dict(zip(header, row)) for row in rows if len(row) == len(header)]
    result = {label: float(record[key]) for key, label in COUNTERS.items()}
    if result['blocks'] != 128:
        raise ValueError(f'expected two grids of 64 blocks in {path}')
    events = [line.split() for line in proc.stdout.splitlines() if line.startswith('blur ')]
    overlaps = []
    for i in range(0, len(events), 2):
        a, b = events[i:i+2]
        if {a[1], b[1]} != {'1', '2'}:
            raise ValueError(f'unexpected events in {path}')
        overlaps.append(min(float(a[3]), float(b[3])) - max(float(a[2]), float(b[2])))
    if not overlaps or any((value > 0) != (execution == 'parallel') for value in overlaps):
        raise ValueError(f'unexpected {execution} event intervals in {path}: {proc.stdout}')
    result.update(passes=len(overlaps), min_overlap_ms=max(0, min(overlaps)))
    return result


def execution_contrasts(results):
    """Paired runtime reductions from allowing overlap, in milliseconds."""
    ms = {(r['pair'], r['condition'], r['mode']): float(r['range_ns']) / 1e6 for r in results}
    pairs = sorted({r['pair'] for r in results})
    for inputs in ('common', 'separate'):
        savings = {}
        for mode in ('shared', 'partitioned'):
            savings[mode] = [ms[p, inputs + '_serial', mode] - ms[p, inputs + '_parallel', mode]
                             for p in pairs]
        for contrast in ('shared', 'partitioned', 'partitioned_minus_shared'):
            left = savings.get(contrast, savings['partitioned'])
            right = savings['shared'] if contrast == 'partitioned_minus_shared' else [0.] * len(pairs)
            delta, _, p_value, low, high = paired_test(left, right)
            yield dict(inputs=inputs, contrast=contrast, pairs=len(pairs), saving_ms=delta,
                       ci95_low_ms=low, ci95_high_ms=high, p_value=p_value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('contiguous', type=Path, nargs='?')
    parser.add_argument('out', type=Path)
    parser.add_argument('--pairs', type=int, default=6)
    parser.add_argument('--independence', action='store_true',
                        help='compare common/separate input buffers and parallel/serial execution')
    args = parser.parse_args()
    if args.pairs < 2:
        parser.error('expected at least two pairs')
    if not args.independence and not args.contiguous:
        parser.error('provide the contiguous build for the layout comparison')
    if args.independence and args.contiguous:
        parser.error('independence comparison needs only the original build and output directory')
    args.out.mkdir(parents=True, exist_ok=False)
    conditions = [('original', 2), ('original', 1), ('contiguous', 2), ('contiguous', 1)]
    key = 'condition' if args.independence else 'layout'
    if args.independence:
        conditions = [(f'{inputs}_{execution}', 2) for inputs in ('common', 'separate')
                      for execution in ('parallel', 'serial')]
    results = []
    for pair in range(1, args.pairs + 1):
        shift = (pair - 1) % len(conditions)
        for layout, first in conditions[shift:] + conditions[:shift]:
            modes = ('shared', 'partitioned') if pair % 2 else ('partitioned', 'shared')
            for mode in modes:
                path = args.out / f'{pair:02d}-{layout}-{first}-{mode}.csv'
                if args.independence:
                    values = measure(args.original.resolve(), first, mode, path, *layout.split('_'))
                else:
                    values = measure(getattr(args, layout).resolve(), first, mode, path)
                results.append({'pair': pair, key: layout, 'first': first, 'mode': mode, **values})
        print(f'Profiled pair {pair}/{args.pairs}', flush=True)
    write_csv(args.out / 'ranges.csv', results)
    summary = []
    for layout, first in conditions:
        group = [r for r in results if (r[key], r['first']) == (layout, first)]
        for metric in COUNTERS.values():
            on, off = ([r[metric] for r in group if r['mode'] == m] for m in ('partitioned', 'shared'))
            delta, _, p, low, high = paired_test(on, off)
            summary.append(dict(**{key: layout}, first=first, metric=metric, pairs=len(on),
                                shared=sum(off)/len(off), partitioned=sum(on)/len(on),
                                gc_minus_shared=delta, ci95_low=low, ci95_high=high, p_value=p))
    write_csv(args.out / 'paired.csv', summary)
    if args.independence:
        write_csv(args.out / 'execution.csv', execution_contrasts(results))


if __name__ == '__main__':
    main()
