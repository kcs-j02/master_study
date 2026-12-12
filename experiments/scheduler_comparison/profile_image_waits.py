#!/usr/bin/env python3
"""Compare Image Processing's concurrent timeline and per-kernel warp stalls."""

import argparse
import csv
import os
from pathlib import Path
import re
import sqlite3
import statistics
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
STG = ROOT / "benchmarks/KESCO/BENCHMARK_image_processing/image_processing.stg"
METHODS = ("hlfnet_gpu", "scfnet_gpu", "dag_structure_gpu", "proposed")
TASK_NAMES = (
    "blur_small", "blur_large", "blur_unsharp", "sobel_small", "sobel_large",
    "maximum", "minimum", "extend", "unsharpen", "combine_1", "combine_2",
)
LABEL_PREFIX = "stg-image-task-"
COUNTERS = {
    "memory_dependency_pct": "smsp__warp_issue_stalled_long_scoreboard_per_warp_active.pct",
    "memory_queue_pct": "smsp__warp_issue_stalled_lg_throttle_per_warp_active.pct",
    "math_pipeline_pct": "smsp__warp_issue_stalled_math_pipe_throttle_per_warp_active.pct",
}
TIMING_FIELDS = (
    "start_ms", "kernel_ms", "submit_to_start_ms", "dag_wait_ms",
    "stream_wait_ms", "ready_to_start_ms",
)


def load_dependencies():
    lines = [line.split("#", 1)[0].split() for line in STG.read_text().splitlines()]
    task_count, *rows = [line for line in lines if line]
    dependencies = {int(task): tuple(map(int, preds)) for task, _, _, *preds in rows}
    if int(task_count[0]) != len(TASK_NAMES) or set(dependencies) != set(range(len(TASK_NAMES))):
        raise ValueError("Image Processing task IDs changed; update TASK_NAMES")
    return dependencies


def collect_timeline(database, dependencies):
    # Match GPU kernel → launch API → task range, even when launches run on
    # different host threads or the same CUDA kernel implements several tasks.
    query = """
        SELECT n.text, r.start, k.start, k.end, k.deviceId, k.contextId, k.streamId
        FROM NVTX_EVENTS n
        JOIN CUPTI_ACTIVITY_KIND_RUNTIME r
          ON r.globalTid = n.globalTid AND r.start BETWEEN n.start AND n.end
        JOIN CUPTI_ACTIVITY_KIND_KERNEL k ON k.correlationId = r.correlationId
        WHERE n.text LIKE 'stg-image-task-%'
        ORDER BY k.start
    """
    with sqlite3.connect(database) as connection:
        records = connection.execute(query).fetchall()
    if len(records) != len(dependencies):
        raise ValueError(f"{database}: expected {len(dependencies)} tagged kernels, got {len(records)}")
    intervals = {
        int(label.removeprefix(LABEL_PREFIX)): (start, end)
        for label, _, start, end, *_ in records
    }
    if intervals.keys() != dependencies.keys():
        raise ValueError(f"{database}: duplicate or missing task IDs")

    origin = min(start for start, _ in intervals.values())
    previous_end = {}
    tasks = []
    busy_ns = 0
    busy_until = origin
    for label, launch, start, end, device, context, stream in records:
        task = int(label.removeprefix(LABEL_PREFIX))
        stream_key = (device, context, stream)
        dag_ready = max((intervals[pred][1] for pred in dependencies[task]), default=launch)
        dag_ready = max(launch, dag_ready)
        stream_ready = max(dag_ready, previous_end.get(stream_key, launch))
        if not launch <= dag_ready <= stream_ready <= start <= end:
            raise ValueError(f"{database}: inconsistent timestamps for task {task}")
        tasks.append({
            "task_id": task, "task": TASK_NAMES[task], "context": context, "stream": stream,
            "start_ms": (start - origin) / 1e6, "kernel_ms": (end - start) / 1e6,
            "submit_to_start_ms": (start - launch) / 1e6,
            "dag_wait_ms": (dag_ready - launch) / 1e6,
            "stream_wait_ms": (stream_ready - dag_ready) / 1e6,
            "ready_to_start_ms": (start - stream_ready) / 1e6,
        })
        previous_end[stream_key] = end
        busy_ns += max(0, end - max(start, busy_until))
        busy_until = max(busy_until, end)

    makespan_ms = (busy_until - origin) / 1e6
    return tasks, {
        "makespan_ms": makespan_ms,
        "kernel_busy_ms": busy_ns / 1e6,
        "no_kernel_active_ms": makespan_ms - busy_ns / 1e6,
        "overlapped_kernel_ms": sum(task["kernel_ms"] for task in tasks) - busy_ns / 1e6,
    }


def collect_counters(path):
    with path.open(newline="", encoding="utf-8") as handle:
        rows = csv.reader(handle)
        columns = next((row for row in rows if row and row[0] == "ID"), None)
        if columns is None:
            raise ValueError(f"{path}: Nsight Compute returned no metrics")
        field_names = {name: columns.index(key) for name, key in COUNTERS.items()}
        kernel_column = columns.index("Kernel Name")
        counters = {}
        for row in rows:
            if len(row) != len(columns):
                continue
            label = row[kernel_column].partition("/")[0]
            match = re.fullmatch(r"stg-image-task-(\d+)", label)
            if match:
                task = int(match[1])
                if task in counters:
                    raise ValueError(f"{path}: duplicate counters for task {task}")
                counters[task] = {
                    name: float(row[index].replace(",", ""))
                    for name, index in field_names.items()
                }

    if set(counters) != set(range(len(TASK_NAMES))):
        raise ValueError(f"{path}: expected counters for all {len(TASK_NAMES)} NVTX-tagged tasks")
    return counters


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def profile(command, method, binary, log, *, disable_gc=False, tag_tasks=True):
    env = {
        **os.environ, "STG_DISABLE_STREAM_PLOT": "1",
        "STG_SCHEDULER_ALGORITHM": method,
    }
    for name, enabled in (
        ("STG_SCHEDULER_DISABLE_GC", disable_gc),
        ("STG_PROFILE_IMAGE_TASKS", tag_tasks),
    ):
        if enabled:
            env[name] = "1"
        else:
            env.pop(name, None)
    with log.open("w", encoding="utf-8") as handle:
        result = subprocess.run(
            [*command, str(binary), str(STG)], cwd=ROOT, env=env,
            stdout=handle, stderr=subprocess.STDOUT,
        )
    output = log.read_text()
    if result.returncode or not re.search(r"^validation_status:\s*PASS\s*$", output, re.M):
        raise ValueError(f"{method}: profiling or output validation failed; see {log}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--comparison-binary", required=True, type=Path)
    parser.add_argument("--proposed-binary", required=True, type=Path)
    parser.add_argument("--methods", nargs="+", choices=METHODS, default=METHODS)
    parser.add_argument("--runs", type=int, default=3, help="concurrent traces per method")
    parser.add_argument("--skip-counters", action="store_true")
    args = parser.parse_args()
    if args.runs < 1 or len(set(args.methods)) != len(args.methods):
        parser.error("use a positive run count and distinct methods")
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    dependencies = load_dependencies()
    binaries = {method: args.comparison_binary.resolve() for method in args.methods}
    if "proposed" in binaries:
        binaries["proposed"] = args.proposed_binary.resolve()
    for binary in set(binaries.values()):
        if not os.access(binary, os.X_OK):
            parser.error(f"missing executable: {binary}")

    trace_rows = []
    run_rows = []
    for run in range(1, args.runs + 1):
        order = (run - 1) % len(args.methods)
        for method in (*args.methods[order:], *args.methods[:order]):
            print(f"Tracing {method}, run {run}/{args.runs}", file=sys.stderr)
            base = out / f"{method}-{run:02d}"
            profile([
                "nsys", "profile", "--trace=cuda,nvtx", "--sample=none", "--cpuctxsw=none",
                "--force-overwrite=true", "--export=sqlite", "-o", str(base),
            ], method, binaries[method], base.with_suffix(".log"))
            tasks, timing = collect_timeline(base.with_suffix(".sqlite"), dependencies)
            trace_rows.extend({"method": method, "run": run, **task} for task in tasks)
            run_rows.append({"method": method, "run": run, **timing})
    write_csv(out / "task_timeline.csv", trace_rows)
    write_csv(out / "run_summary.csv", run_rows)

    counter_rows = []
    if not args.skip_counters:
        for method in args.methods:
            print(f"Collecting warp counters for {method}", file=sys.stderr)
            path = out / f"{method}-ncu.csv"
            profile([
                "ncu", "--csv", "--page", "raw", "--nvtx", "--print-nvtx-rename", "kernel",
                "--kernel-name-base", "function", "--kernel-name", "regex:^image_",
                "--replay-mode", "kernel", "--cache-control", "none", "--clock-control", "none",
                "--metrics", ",".join(COUNTERS.values()), "--log-file", str(path),
            ], method, binaries[method], out / f"{method}-ncu.log")
            counter_rows.extend(
                {"method": method, "task_id": task, **values}
                for task, values in collect_counters(path).items()
            )
        write_csv(out / "warp_stalls.csv", counter_rows)

    summary = []
    counters_by_task = {(row["method"], row["task_id"]): row for row in counter_rows}
    for method in args.methods:
        runtimes = [row["makespan_ms"] for row in run_rows if row["method"] == method]
        print(f"\n{method} — median makespan {statistics.median(runtimes):.2f} ms")
        columns = "ID  Task          GPU ms   DAG ms  Stream ms   Ready ms"
        if counter_rows:
            columns += "  Mem dep %  Mem queue %   Math %"
        print(columns)
        for task_id, task_name in enumerate(TASK_NAMES):
            samples = [row for row in trace_rows if row["method"] == method and row["task_id"] == task_id]
            medians = {field: statistics.median(row[field] for row in samples) for field in TIMING_FIELDS}
            stall_values = {
                field: counters_by_task[method, task_id][field] for field in COUNTERS
            } if counter_rows else {}
            summary.append({"method": method, "task_id": task_id, "task": task_name, **medians, **stall_values})
            fields = ("kernel_ms", "dag_wait_ms", "stream_wait_ms", "ready_to_start_ms")
            timing_text = " ".join(f"{medians[field]:9.2f}" for field in fields)
            stall_text = "".join(f"{value:12.2f}" for value in stall_values.values())
            print(f"{task_id:2d}  {task_name:13s} {timing_text}{stall_text}")
    write_csv(out / "task_summary.csv", summary)
    print(f"\nReports: {out}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, sqlite3.Error) as error:
        sys.exit(str(error))
