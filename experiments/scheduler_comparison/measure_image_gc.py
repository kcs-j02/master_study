#!/usr/bin/env python3
"""Compare the same Image Processing schedule with and without SM partitions."""

import argparse
import re
import sqlite3
import statistics
import sys
from pathlib import Path

from analyze import paired_test
from profile_image_waits import collect_timeline, load_dependencies, profile, write_csv


GC_MODES = ("shared", "partitioned")
METRICS = {
    "SMs Active [Throughput %]": "sm_active_pct",
    "SM Issue [Throughput %]": "sm_issue_pct",
    "DRAM Read Bandwidth [Throughput %]": "dram_read_pct",
    "DRAM Write Bandwidth [Throughput %]": "dram_write_pct",
}


def read_metrics(database, concurrent_windows):
    placeholders = ",".join("?" for _ in METRICS)
    with sqlite3.connect(database) as db:
        start, stop = db.execute("""
            SELECT MIN(k.start), MAX(k.end)
            FROM CUPTI_ACTIVITY_KIND_KERNEL k
            JOIN StringIds n ON n.id = k.shortName
            WHERE n.value LIKE 'image_%'
        """).fetchone()
        rows = db.execute(f"""
            SELECT info.metricName, m.timestamp, m.value
            FROM GPU_METRICS m
            JOIN TARGET_INFO_GPU_METRICS info
              ON info.typeId = m.typeId AND info.metricId = m.metricId
            WHERE info.metricName IN ({placeholders}) AND m.timestamp BETWEEN ? AND ?
            ORDER BY m.timestamp
        """, (*METRICS, start, stop)).fetchall()
    all_samples = {name: [] for name in METRICS.values()}
    overlap_samples = {name: [] for name in METRICS.values()}
    for name, timestamp, value in rows:
        metric = METRICS[name]
        all_samples[metric].append(float(value))
        relative_ts = (timestamp - start) / 1e6
        if any(left <= relative_ts < right for left, right in concurrent_windows):
            overlap_samples[metric].append(float(value))
    if not all(all_samples.values()):
        raise ValueError(f"{database}: required GPU metrics are missing")
    averages = {f"whole_{k}": statistics.mean(v) for k, v in all_samples.items()}
    averages.update({f"overlap_{k}": statistics.mean(v) if v else "" for k, v in overlap_samples.items()})
    return averages


def overlap_windows(tasks):
    events = []
    for task in tasks:
        events.append((task["start_ms"], 1))
        events.append((task["start_ms"] + task["kernel_ms"], -1))
    windows = []
    active = 0
    previous = 0.0
    for timestamp, change in sorted(events):
        if active >= 2 and timestamp > previous:
            windows.append((previous, timestamp))
        active += change
        previous = timestamp
    return windows


def read_result(output, mode):
    expected = "no" if mode == "shared" else "yes"
    if not re.search(rf"^partition_enabled: {expected}$", output, re.M):
        raise ValueError(f"{mode}: unexpected partition mode")
    time = re.search(r"^gpu_kernel_ms:\s+([\d.eE+-]+)$", output, re.M)
    allocation = re.search(r"^selected_sm_counts:\s+(\[[\d,]+\])$", output, re.M)
    if not time or not allocation:
        raise ValueError("missing GPU time or planned allocation")
    return float(time[1]), allocation[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--runs", type=int, default=33, help="unprofiled pairs including warm-ups")
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--traces", type=int, default=6, help="Nsight Systems pairs")
    args = parser.parse_args()
    if args.warmup < 0 or args.runs - args.warmup < 2 or args.traces < 1:
        parser.error("at least two measured timing pairs and one trace pair are required")

    binary = args.binary.resolve()
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    dependencies = load_dependencies()
    times = []
    counters = []
    task_rows = []
    allocations = set()
    for name, count in (("timing", args.runs), ("trace", args.traces)):
        for run in range(1, count + 1):
            order = GC_MODES if run % 2 else GC_MODES[::-1]
            print(f"{name}: pair {run}/{count}", flush=True, file=sys.stderr)
            for mode in order:
                base = out / f"{name}-{mode}-{run:02d}"
                is_trace = name == "trace"
                command = [
                    "nsys", "profile", "--trace=cuda,nvtx", "--sample=none", "--cpuctxsw=none",
                    "--gpu-metrics-devices=0", "--gpu-metrics-frequency=10000",
                    "--force-overwrite=true", "--export=sqlite", "-o", str(base),
                ] if is_trace else []
                output = profile(
                    command, "dag_structure_gpu", binary, base.with_suffix(".log"),
                    disable_gc=mode == "shared", tag_tasks=is_trace,
                )
                gpu_ms, allocation = read_result(output, mode)
                allocations.add(allocation)
                row = {"pair": run, "mode": mode}
                if is_trace:
                    database = base.with_suffix(".sqlite")
                    tasks, totals = collect_timeline(database, dependencies)
                    windows = overlap_windows(tasks)
                    counters.append({
                        **row, **totals, "concurrent_window_ms": sum(right - left for left, right in windows),
                        **read_metrics(database, windows),
                    })
                    task_rows.extend({**row, **task} for task in tasks)
                else:
                    times.append({**row, "included": run > args.warmup, "gpu_ms": gpu_ms})
    if len(allocations) != 1:
        raise ValueError("planned SM allocation changed between runs")
    write_csv(out / "timing.csv", times)
    write_csv(out / "trace_summary.csv", counters)
    write_csv(out / "trace_tasks.csv", task_rows)

    shared, partitioned = (
        [row["gpu_ms"] for row in times if row["mode"] == mode and row["included"]]
        for mode in GC_MODES
    )
    difference, _, p, low, high = paired_test(partitioned, shared)
    summary = {
        "pairs": len(shared),
        "shared_mean_ms": statistics.mean(shared),
        "partitioned_mean_ms": statistics.mean(partitioned),
        "delta_ms": difference,
        "delta_ci95_low_ms": low,
        "delta_ci95_high_ms": high,
        "p_value": p,
    }
    write_csv(out / "paired_summary.csv", [summary])
    print(summary)
    for mode in GC_MODES:
        rows = [row for row in counters if row["mode"] == mode]
        values = {
            key: round(statistics.mean(row[key] for row in rows), 3)
            for key in counters[0] if key not in {"pair", "mode"} and all(row[key] != "" for row in rows)
        }
        print(mode, values)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, sqlite3.Error) as error:
        sys.exit(str(error))
