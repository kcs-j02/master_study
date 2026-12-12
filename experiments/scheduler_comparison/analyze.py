#!/usr/bin/env python3
"""Summarize scheduler comparison and compute paired tests with Holm correction."""

import argparse
import csv
import math
import statistics
from pathlib import Path


COMPARISON_SETS = {
    "unit_time": ("hlfnet_gpu", "scfnet_gpu", "dag_structure_gpu", "proposed"),
    "standard": ("heft_gpu", "peft_gpu", "cpop_gpu", "proposed"),
    "cpr": ("heft_gpu", "cpr_gpu", "proposed"),
    "dag_structure": (
        "heft_gpu",
        "peft_gpu",
        "cpop_gpu",
        "dag_structure_gpu",
        "proposed",
    ),
}
BENCHMARKS = (
    "vector_square",
    "black_scholes",
    "machine_learning",
    "hits",
    "image_processing",
    "deep_learning",
)


def beta_continued_fraction(a, b, x):
    maximum_iterations = 300
    epsilon = 3.0e-14
    tiny = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    result = d
    for iteration in range(1, maximum_iterations + 1):
        m2 = 2 * iteration
        aa = iteration * (b - iteration) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        result *= d * c
        aa = -(a + iteration) * (qab + iteration) * x / (
            (a + m2) * (qap + m2)
        )
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        result *= delta
        if abs(delta - 1.0) < epsilon:
            return result
    raise RuntimeError("incomplete beta did not converge")


def regularized_beta(x, a, b):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    factor = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log1p(-x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return factor * beta_continued_fraction(a, b, x) / a
    return 1.0 - factor * beta_continued_fraction(b, a, 1.0 - x) / b


def student_t_cdf(value, degrees_of_freedom):
    if value == 0.0:
        return 0.5
    x = degrees_of_freedom / (degrees_of_freedom + value * value)
    tail = 0.5 * regularized_beta(x, degrees_of_freedom / 2.0, 0.5)
    return 1.0 - tail if value > 0.0 else tail


def student_t_quantile(probability, degrees_of_freedom):
    low, high = -20.0, 20.0
    for _ in range(100):
        middle = (low + high) / 2.0
        if student_t_cdf(middle, degrees_of_freedom) < probability:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


def paired_test(left, right):
    if len(left) != len(right):
        raise RuntimeError("paired samples have different lengths")
    paired_differences = [lhs - rhs for lhs, rhs in zip(left, right)]
    difference = statistics.mean(paired_differences)
    degrees = len(paired_differences) - 1
    standard_error = statistics.stdev(paired_differences) / math.sqrt(
        len(paired_differences)
    )
    if standard_error == 0.0:
        return difference, degrees, 0.0 if difference else 1.0, difference, difference
    statistic = difference / standard_error
    p_value = regularized_beta(
        degrees / (degrees + statistic * statistic), degrees / 2.0, 0.5
    )
    critical = student_t_quantile(0.975, degrees)
    return (
        difference,
        degrees,
        p_value,
        difference - critical * standard_error,
        difference + critical * standard_error,
    )


def write_csv(path, rows):
    rows = list(rows)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def apply_holm_correction(comparisons):
    ordered = sorted(comparisons, key=lambda row: row["p_value"])
    adjusted_previous = 0.0
    for rank, row in enumerate(ordered):
        p_value = row["p_value"]
        adjusted = max(adjusted_previous, min(1.0, (len(ordered) - rank) * p_value))
        row["holm_adjusted_p"] = f"{adjusted:.12g}"
        row["significant_0_05"] = "yes" if adjusted < 0.05 else "no"
        row["p_value"] = f"{p_value:.12g}"
        adjusted_previous = adjusted


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("raw_csv", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--warmup-runs", type=int, default=3)
    parser.add_argument("--comparison-set", choices=COMPARISON_SETS, default="standard")
    parser.add_argument(
        "--benchmarks", nargs="+", choices=BENCHMARKS, default=BENCHMARKS
    )
    args = parser.parse_args()
    algorithms = COMPARISON_SETS[args.comparison_set]
    with args.raw_csv.open(newline="", encoding="utf-8") as handle:
        raw = list(csv.DictReader(handle))

    samples = {}
    summary = []
    for benchmark in args.benchmarks:
        paired_run_ids = None
        for algorithm in algorithms:
            selected = [
                row
                for row in raw
                if row["benchmark"] == benchmark
                and row["algorithm"] == algorithm
            ]
            if not selected or any(row["validation_status"] != "PASS" for row in selected):
                raise RuntimeError(f"missing or failed runs: {algorithm}/{benchmark}")
            selected.sort(key=lambda row: int(row["run"]))
            measured_rows = [row for row in selected if int(row["run"]) > args.warmup_runs]
            run_ids = [int(row["run"]) for row in measured_rows]
            if len(set(run_ids)) != len(run_ids) or (
                paired_run_ids is not None and run_ids != paired_run_ids
            ):
                raise RuntimeError(f"nonmatching paired runs: {algorithm}/{benchmark}")
            paired_run_ids = run_ids
            measured = [float(row["gpu_kernel_ms"]) for row in measured_rows]
            if len(measured) < 2:
                raise RuntimeError(f"insufficient measured runs: {algorithm}/{benchmark}")
            samples[(benchmark, algorithm)] = measured
            mean = statistics.mean(measured)
            stddev = statistics.stdev(measured)
            critical = student_t_quantile(0.975, len(measured) - 1)
            summary.append(
                {
                    "benchmark": benchmark,
                    "algorithm": algorithm,
                    "n": len(measured),
                    "mean_gpu_kernel_ms": f"{mean:.9f}",
                    "stddev_gpu_kernel_ms": f"{stddev:.9f}",
                    "ci95_gpu_kernel_ms": f"{critical * stddev / math.sqrt(len(measured)):.9f}",
                    "selected_stream_count": selected[-1]["selected_stream_count"],
                    "selected_sm_counts": selected[-1]["selected_sm_counts"],
                    "mean_scheduler_search_ms": f"{statistics.mean(float(row['scheduler_search_ms']) for row in selected):.9f}",
                }
            )

    comparisons = []
    dag_structure_comparisons = []
    for benchmark in args.benchmarks:
        proposed = samples[(benchmark, "proposed")]
        proposed_mean = statistics.mean(proposed)
        for baseline in algorithms[:-1]:
            reference = samples[(benchmark, baseline)]
            reference_mean = statistics.mean(reference)
            difference, degrees, p_value, low, high = paired_test(proposed, reference)
            comparisons.append(
                {
                    "benchmark": benchmark,
                    "baseline": baseline,
                    "baseline_mean_ms": f"{reference_mean:.9f}",
                    "proposed_mean_ms": f"{proposed_mean:.9f}",
                    "proposed_minus_baseline_ms": f"{difference:.9f}",
                    "difference_ci95_low_ms": f"{low:.9f}",
                    "difference_ci95_high_ms": f"{high:.9f}",
                    "proposed_reduction_percent": f"{100.0 * (1.0 - proposed_mean / reference_mean):.6f}",
                    "paired_t_df": f"{degrees:.6f}",
                    "p_value": p_value,
                }
            )
        if args.comparison_set in {"dag_structure", "unit_time"}:
            graph_only = samples[(benchmark, "dag_structure_gpu")]
            graph_only_mean = statistics.mean(graph_only)
            for baseline in algorithms:
                if baseline == "dag_structure_gpu":
                    continue
                reference = samples[(benchmark, baseline)]
                reference_mean = statistics.mean(reference)
                difference, degrees, p_value, low, high = paired_test(
                    graph_only, reference
                )
                dag_structure_comparisons.append(
                    {
                        "benchmark": benchmark,
                        "algorithm": "dag_structure_gpu",
                        "comparator": baseline,
                        "algorithm_mean_ms": f"{graph_only_mean:.9f}",
                        "comparator_mean_ms": f"{reference_mean:.9f}",
                        "algorithm_minus_comparator_ms": f"{difference:.9f}",
                        "difference_ci95_low_ms": f"{low:.9f}",
                        "difference_ci95_high_ms": f"{high:.9f}",
                        "algorithm_reduction_percent": (
                            f"{100.0 * (1.0 - graph_only_mean / reference_mean):.6f}"
                        ),
                        "paired_t_df": f"{degrees:.6f}",
                        "p_value": p_value,
                    }
                )

    cpr_vs_heft = []
    if args.comparison_set == "cpr":
        for benchmark in args.benchmarks:
            cpr = samples[(benchmark, "cpr_gpu")]
            heft = samples[(benchmark, "heft_gpu")]
            difference, degrees, p_value, low, high = paired_test(cpr, heft)
            cpr_vs_heft.append({
                "benchmark": benchmark,
                "cpr_mean_ms": f"{statistics.mean(cpr):.9f}",
                "heft_mean_ms": f"{statistics.mean(heft):.9f}",
                "cpr_minus_heft_ms": f"{difference:.9f}",
                "difference_ci95_low_ms": f"{low:.9f}",
                "difference_ci95_high_ms": f"{high:.9f}",
                "paired_t_df": degrees,
                "p_value": p_value,
            })

    apply_holm_correction(comparisons + cpr_vs_heft)
    if dag_structure_comparisons:
        apply_holm_correction(dag_structure_comparisons)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "summary.csv", summary)
    write_csv(args.output_dir / "comparisons_vs_proposed.csv", comparisons)
    if dag_structure_comparisons:
        write_csv(
            args.output_dir / "comparisons_dag_structure_vs_existing.csv",
            dag_structure_comparisons,
        )
    if cpr_vs_heft:
        write_csv(args.output_dir / "comparisons_cpr_vs_heft.csv", cpr_vs_heft)


if __name__ == "__main__":
    main()
