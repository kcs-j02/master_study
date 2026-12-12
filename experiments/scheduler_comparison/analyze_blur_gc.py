"""Match CUDA/NVTX timestamps to Nsight Systems' device-wide GH100 samples."""

import argparse
import csv
from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import tempfile

from analyze import paired_test, write_csv
from profile_blur_gc import CONDITIONS
from profile_image_waits import collect_timeline, load_dependencies


METRICS = {
    'SMs Active [Throughput %]': 'sm_active_pct',
    'SM Issue Active [Throughput %]': 'sm_issue_active_pct',
    'SM Warps Stalled on L1 Operation [Throughput %]': 'long_scoreboard_pct',
    'SM Warps Stalled on MIO Operation [Throughput %]': 'short_scoreboard_pct',
    'SM Warps Active CS [Throughput %]': 'compute_warps_pct',
    'L1 Throughput [Throughput %]': 'l1_throughput_pct',
    'L1 Sector Hit Rate [Ratio %]': 'l1_sector_hit_pct',
    'L2 Sector Hit Rate [Ratio %]': 'l2_sector_hit_pct',
    'L2 Bandwidth [Throughput %]': 'l2_bandwidth_pct',
    'DRAM Read Bandwidth [Throughput %]': 'dram_read_pct',
    'DRAM Write Bandwidth [Throughput %]': 'dram_write_pct',
}


def read_window(db, start, stop):
    placeholders = ','.join('?' for _ in METRICS)
    values = db.execute(f"""
        SELECT metricName, COUNT(*), AVG(value)
        FROM GPU_METRICS JOIN TARGET_INFO_GPU_METRICS USING (metricId, typeId)
        WHERE timestamp >= ? AND timestamp < ? AND metricName IN ({placeholders})
        GROUP BY metricName
    """, (start, stop, *METRICS)).fetchall()
    counts = {count for _, count, _ in values}
    if len(values) != len(METRICS) or len(counts) != 1:
        raise ValueError('missing or unaligned GH100 counters')
    samples = counts.pop()
    if abs(samples - (stop - start) / 200000) > 2:
        raise ValueError(f'unexpected sample count {samples} at 5 kHz')
    return {'samples': samples, **{METRICS[name]: avg for name, _, avg in values}}


def analyze(database):
    tasks, totals = collect_timeline(database, load_dependencies())
    by_id = {task['task_id']: task for task in tasks}
    start_ms = max(by_id[i]['start_ms'] for i in (1, 2))
    stop_ms = min(by_id[i]['start_ms'] + by_id[i]['kernel_ms'] for i in (1, 2))
    if any(task['start_ms'] < stop_ms for task in tasks if task['task_id'] not in (1, 2)):
        raise ValueError('unexpected third task in initial blur overlap')
    row = {
        'first_task': tasks[0]['task_id'],
        'large_ms': by_id[1]['kernel_ms'],
        'unsharp_ms': by_id[2]['kernel_ms'],
        'overlap_ms': max(0, stop_ms - start_ms),
        'makespan_ms': totals['makespan_ms'],
    }
    # A fixed-length interval avoids upweighting slower runs, and a 1 ms
    # margin excludes counter samples straddling a kernel boundary.
    if stop_ms - start_ms < 26:
        return {**row, 'samples': 0, **dict.fromkeys(METRICS.values(), '')}
    with closing(sqlite3.connect(database)) as db:
        origin, = db.execute("""
            SELECT MIN(k.start) FROM CUPTI_ACTIVITY_KIND_KERNEL k
            JOIN StringIds s ON s.id = k.shortName WHERE s.value LIKE 'image_%'
        """).fetchone()
        start_ns = origin + round(start_ms * 1e6)
        values = read_window(db, start_ns + 1000000, start_ns + 25000000)
    return {**row, **values}


def read_report(path):
    pair, layout, scenario, mode = path.stem.split('-')
    with tempfile.TemporaryDirectory() as folder:
        db = Path(folder) / 'trace.sqlite'
        subprocess.run(['nsys', 'export', '-t', 'sqlite', '-o', db, path],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return dict(pair=int(pair), layout=layout, scenario=scenario, mode=mode, **analyze(db))


def summarize(rows):
    runs = {(r['layout'], r['scenario'], r['mode'], r['pair']): r for r in rows}
    pairs = sorted({r['pair'] for r in rows})
    if len(pairs) < 2 or len(runs) != len(pairs) * len(CONDITIONS) * 2:
        raise ValueError('need at least two complete sets of traces')
    for layout, scenario in CONDITIONS:
        for metric in ('large_ms', 'unsharp_ms', 'overlap_ms', 'makespan_ms', *METRICS.values()):
            values = [(runs[layout, scenario, 'partitioned', i][metric],
                       runs[layout, scenario, 'shared', i][metric]) for i in pairs]
            complete = [(on, off) for on, off in values if on != '' and off != '']
            if len(complete) < 2:
                raise ValueError(f'not enough paired windows in {layout}, {scenario}')
            gc, shared = zip(*complete)
            delta, _, p, low, high = paired_test(gc, shared)
            yield dict(layout=layout, scenario=scenario, metric=metric, pairs=len(gc),
                       shared=sum(shared)/len(shared), partitioned=sum(gc)/len(gc),
                       gc_minus_shared=delta, ci95_low=low, ci95_high=high, p_value=p)


def layout_contrasts(rows, order_key, metrics):
    """Compare GC savings between layouts within each matched run group."""
    groups = {(r[order_key], r['pair']) for r in rows}
    index = {(r[order_key], r['pair'], r['layout'], r['mode']): r for r in rows}
    if len(groups) * 4 != len(index) or len(index) != len(rows):
        raise ValueError('expected both modes in both layouts, once per pair and order')
    for order in sorted({key[0] for key in groups}):
        for metric in metrics:
            savings = []
            for _, pair in sorted(k for k in groups if k[0] == order):
                values = [index[order, pair, layout, mode][metric]
                          for layout in ('original', 'contiguous')
                          for mode in ('shared', 'partitioned')]
                if '' not in values:
                    a, b, c, d = map(float, values)
                    savings.append((a - b, c - d))
            if len(savings) < 2:
                raise ValueError(f'insufficient matched trials for {metric}')
            base, adjacent = zip(*savings)
            delta, _, p, low, high = paired_test(base, adjacent)
            yield dict(order=order, metric=metric, pairs=len(base),
                       original_saving=sum(base)/len(base), contiguous_saving=sum(adjacent)/len(base),
                       difference=delta, ci95_low=low, ci95_high=high, p_value=p)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--ranges', type=Path, help='also analyze Nsight Compute ranges.csv')
    parser.add_argument('--reuse-profiles', action='store_true', help='read existing profiles.csv')
    args = parser.parse_args()
    if args.reuse_profiles:
        with (args.folder / 'profiles.csv').open() as f:
            rows = list(csv.DictReader(f))
    else:
        rows = [read_report(path) for path in sorted(args.folder.glob('*.nsys-rep'))]
        summary = list(summarize(rows))
        write_csv(args.folder / 'profiles.csv', rows)
        write_csv(args.folder / 'paired.csv', summary)
    print(f"{len(rows)} reports, {sum(int(r['samples']) > 0 for r in rows)} complete windows")
    write_csv(args.folder / 'contrasts.csv', layout_contrasts(rows, 'scenario',
              ('large_ms', 'makespan_ms', 'l2_sector_hit_pct', 'dram_read_pct')))
    if args.ranges:
        with (args.ranges / 'ranges.csv').open() as f:
            ranges = list(csv.DictReader(f))
        write_csv(args.ranges / 'contrasts.csv', layout_contrasts(ranges, 'first',
                  ('range_ns', 'dram_read_bytes', 'long_scoreboard_warp_cycles', 'l2_hit_pct')))


if __name__ == '__main__':
    main()
