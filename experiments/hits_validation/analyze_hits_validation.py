#!/usr/bin/env python3
"""Summarize HITS CPU-reference and stress-validation logs."""

import argparse
import csv
import re
from pathlib import Path


METHODS = (
    "sequential_method",
    "existing_method",
    "existing_method_green_context",
    "proposed_method",
)


def parse_log(path: Path):
    text = path.read_text(encoding="utf-8")
    status = re.search(r"^validation_status:\s+(\S+)", text, re.MULTILINE)
    max_error = re.search(
        r"^validation_max_abs_error:\s+(\S+)", text, re.MULTILINE
    )
    gpu_ms = re.search(r"^gpu_kernel_ms:\s+(\S+)", text, re.MULTILINE)
    diagnostics = dict(
        re.findall(
            r"^validation_diagnostic:\s+([^=]+)=(\S+)",
            text,
            re.MULTILINE,
        )
    )
    if status is None or max_error is None:
        raise RuntimeError(f"validation fields missing from {path}")
    return {
        "status": status.group(1),
        "max_error": float(max_error.group(1)),
        "gpu_ms": float(gpu_ms.group(1)) if gpu_ms else None,
        "diagnostics": diagnostics,
    }


def write_csv(path: Path, rows):
    rows = list(rows)
    if not rows:
        raise RuntimeError(f"no rows for {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize_cpu(log_dir: Path, output_dir: Path):
    summary = []
    iterations = []
    for method in METHODS:
        parsed = parse_log(log_dir / f"{method}.log")
        if parsed["status"] != "PASS":
            raise RuntimeError(
                f"CPU-reference validation failed for {method}: {parsed['status']}"
            )
        diagnostics = parsed["diagnostics"]
        method_abs = 0.0
        method_rel = 0.0
        for iteration in range(1, 6):
            for vector in ("authority", "hub"):
                prefix = f"hits_iteration_{iteration}_{vector}"
                row = {
                    "method": method,
                    "iteration": iteration,
                    "vector": vector,
                    "invalid_count": int(diagnostics[f"{prefix}_invalid_count"]),
                    "sum": float(diagnostics[f"{prefix}_sum"]),
                    "cpu_max_abs_error": float(
                        diagnostics[f"{prefix}_cpu_max_abs_error"]
                    ),
                    "cpu_max_rel_error": float(
                        diagnostics[f"{prefix}_cpu_max_rel_error"]
                    ),
                }
                method_abs = max(method_abs, row["cpu_max_abs_error"])
                method_rel = max(method_rel, row["cpu_max_rel_error"])
                if row["invalid_count"] != 0:
                    raise RuntimeError(
                        f"invalid HITS values for {method}, iteration {iteration}, "
                        f"{vector}: {row['invalid_count']}"
                    )
                iterations.append(row)
        summary.append(
            {
                "method": method,
                "validation_status": parsed["status"],
                "max_cpu_abs_error": f"{method_abs:.12g}",
                "max_cpu_rel_error": f"{method_rel:.12g}",
                "final_authority_hub_max_abs_diff": diagnostics[
                    "hits_max_authority_hub_abs_diff"
                ],
            }
        )
    write_csv(output_dir / "cpu_reference_summary.csv", summary)
    write_csv(output_dir / "iteration_validation.csv", iterations)


def summarize_stress(raw_csv: Path, output_dir: Path, expected_runs: int | None):
    with raw_csv.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    summary = []
    for method in METHODS:
        selected = [row for row in rows if row["method"] == method]
        if expected_runs is not None and len(selected) != expected_runs:
            raise RuntimeError(
                f"expected {expected_runs} stress runs for {method}, "
                f"found {len(selected)}"
            )
        if not selected:
            raise RuntimeError(f"no stress runs for {method}")
        passed = sum(row["validation_status"] == "PASS" for row in selected)
        if passed != len(selected):
            raise RuntimeError(
                f"stress validation failed for {method}: "
                f"{passed}/{len(selected)} passed"
            )
        gpu_values = [float(row["gpu_kernel_ms"]) for row in selected]
        summary.append(
            {
                "method": method,
                "runs": len(selected),
                "pass": passed,
                "fail": len(selected) - passed,
                "max_validation_abs_error": f"{max(float(row['max_validation_abs_error']) for row in selected):.12g}",
                "mean_gpu_kernel_ms": f"{sum(gpu_values) / len(gpu_values):.6f}",
            }
        )
    write_csv(output_dir / "stress_summary.csv", summary)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu-log-dir", type=Path)
    parser.add_argument("--stress-raw", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-runs", type=int)
    args = parser.parse_args()
    if args.cpu_log_dir:
        summarize_cpu(args.cpu_log_dir, args.output_dir)
    if args.stress_raw:
        summarize_stress(args.stress_raw, args.output_dir, args.expected_runs)


if __name__ == "__main__":
    main()
