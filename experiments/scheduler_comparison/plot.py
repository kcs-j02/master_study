#!/usr/bin/env python3
"""Plot scheduler speedups relative to sequential execution."""

import argparse
import csv
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from analyze import student_t_quantile


ROOT = Path(__file__).resolve().parents[2]
SCHEDULER_RESULTS = ROOT / "results/scheduler_comparison_dag_structure/summary.csv"
SEQUENTIAL_RESULTS = (
    ROOT / "results/benchmark_evaluation/latest-all/sequential_method/results.csv"
)
LARGE_SCALE_SEQUENTIAL_RESULTS = (
    ROOT / "results/large_scale_evaluation/standard_methods/"
    "sequential_method/results.csv"
)
BENCHMARKS = (
    "vector_square",
    "black_scholes",
    "machine_learning",
    "hits",
    "image_processing",
    "deep_learning",
)
BENCHMARK_LABELS = (
    "Vector\nSquare",
    "Black-\nScholes",
    "Machine\nLearning",
    "HITS",
    "Image\nProcessing",
    "Deep\nLearning",
)
ALGORITHMS = (
    ("heft_gpu", "HEFT-GPU", "#647785", ""),
    ("peft_gpu", "PEFT-GPU", "#9aa7b0", "//"),
    ("cpop_gpu", "CPOP-GPU", "#087f8c", "\\\\"),
    ("dag_structure_gpu", "DAG + SM (new)", "#c65d21", ".."),
    ("proposed", "Proposed (time model)", "#5a6f9c", "xx"),
)
UNIT_TIME_ALGORITHMS = (
    ("hlfnet_gpu", "HLFNET-GPU", "#647785", "//"),
    ("scfnet_gpu", "SCFNET-GPU", "#087f8c", "\\\\"),
    *ALGORITHMS[-2:],
)
OVERVIEW_ALGORITHMS = (
    ("existing_method", "Existing", "#647785", "//"),
    ("existing_method_green_context", "Existing+GC", "#9aa7b0", "\\\\"),
    ALGORITHMS[-1],
    ALGORITHMS[-2],
)


def load_overview_speedups():
    times = {}
    for path in (SEQUENTIAL_RESULTS, LARGE_SCALE_SEQUENTIAL_RESULTS):
        with (path.parent.parent / "all_results.csv").open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                if row["status"] == "ok" and row["benchmark"] in BENCHMARKS:
                    times[row["benchmark"], row["method"]] = float(row["mean_gpu_kernel_ms"])
    with (ROOT / "results/scheduler_comparison_unit_time/summary.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        for row in csv.DictReader(handle):
            if row["algorithm"] == "dag_structure_gpu":
                times[row["benchmark"], row["algorithm"]] = float(row["mean_gpu_kernel_ms"])
    method_names = {"proposed": "proposed_method"}
    return {
        (benchmark, algorithm): (
            times[benchmark, "sequential_method"]
            / times[benchmark, method_names.get(algorithm, algorithm)]
        )
        for benchmark in BENCHMARKS
        for algorithm, _, _, _ in OVERVIEW_ALGORITHMS
    }


def load_speedups(scheduler_results, algorithms):
    with scheduler_results.open(newline="", encoding="utf-8") as handle:
        scheduler_rows = list(csv.DictReader(handle))
    with SEQUENTIAL_RESULTS.open(newline="", encoding="utf-8") as handle:
        sequential_rows = list(csv.DictReader(handle))
    with LARGE_SCALE_SEQUENTIAL_RESULTS.open(
        newline="", encoding="utf-8"
    ) as handle:
        sequential_rows.extend(csv.DictReader(handle))

    scheduler = {
        (row["benchmark"], row["algorithm"]): (
            float(row["mean_gpu_kernel_ms"]),
            float(row["stddev_gpu_kernel_ms"]),
            int(row["n"]),
        )
        for row in scheduler_rows
    }
    sequential = {
        row["benchmark"]: (
            float(row["mean_gpu_kernel_ms"]),
            float(row["stddev_gpu_kernel_ms"]),
            int(row["runs"]) - int(row["warmup_runs"]),
        )
        for row in sequential_rows
        if row["method"] == "sequential_method"
    }
    means = {}
    intervals = {}
    for benchmark in BENCHMARKS:
        sequential_mean, sequential_std, sequential_n = sequential[benchmark]
        for algorithm, _, _, _ in algorithms:
            method_mean, method_std, method_n = scheduler[(benchmark, algorithm)]
            ratio = sequential_mean / method_mean
            sequential_term = (
                sequential_std**2 / sequential_n / method_mean**2
            )
            method_term = (
                sequential_mean**2
                * method_std**2
                / method_n
                / method_mean**4
            )
            variance = sequential_term + method_term
            standard_error = math.sqrt(variance)
            degrees_of_freedom = variance**2 / (
                sequential_term**2 / (sequential_n - 1)
                + method_term**2 / (method_n - 1)
            )
            critical = student_t_quantile(0.975, degrees_of_freedom)
            means[(benchmark, algorithm)] = ratio
            intervals[(benchmark, algorithm)] = critical * standard_error
    return means, intervals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--comparison-set", choices=("dag_structure", "unit_time", "overview"),
        default="dag_structure",
    )
    args = parser.parse_args()
    png_output = None
    if args.comparison_set == "overview":
        algorithms = OVERVIEW_ALGORITHMS
        means = load_overview_speedups()
        intervals = None
        svg_output = ROOT / "paper/overview_sequential_speedup.svg"
    elif args.comparison_set == "unit_time":
        algorithms = UNIT_TIME_ALGORITHMS
        scheduler_results = ROOT / "results/scheduler_comparison_unit_time/summary.csv"
        svg_output = ROOT / "paper/scheduler_unit_time_speedup.svg"
    else:
        algorithms = ALGORITHMS
        scheduler_results = SCHEDULER_RESULTS
        svg_output = ROOT / "paper/scheduler_comparison_speedup.svg"
        png_output = ROOT / "paper/evidence_figures/scheduler_algorithm_comparison.png"
    if args.comparison_set != "overview":
        means, intervals = load_speedups(scheduler_results, algorithms)
    x = np.arange(len(BENCHMARKS))
    width = 0.15
    fig, axis = plt.subplots(figsize=(13, 5.2))

    for index, (algorithm, label, color, hatch) in enumerate(algorithms):
        positions = x + (index - (len(algorithms) - 1) / 2) * width
        values = np.array([means[(benchmark, algorithm)] for benchmark in BENCHMARKS])
        axis.bar(
            positions,
            values,
            width,
            label=label,
            color=color,
            hatch=hatch,
            edgecolor="black",
            linewidth=0.35,
            zorder=2,
        )
        if intervals is not None:
            axis.errorbar(
                positions,
                values,
                yerr=[intervals[(benchmark, algorithm)] for benchmark in BENCHMARKS],
                fmt="none",
                ecolor="#263746",
                elinewidth=0.8,
                capsize=2,
                zorder=3,
            )

    axis.axhline(1.0, color="#555555", linestyle="--", linewidth=1.1, zorder=1)
    axis.set_ylabel("Speedup vs. Sequential (×)")
    axis.set_xlabel("Benchmark")
    axis.set_ylim(0, 2.15)
    axis.set_yticks(np.arange(0, 2.151, 0.25))
    axis.set_xticks(x, BENCHMARK_LABELS)
    axis.grid(axis="y", color="#D9D9D9", linewidth=0.7)
    axis.set_axisbelow(True)
    axis.legend(ncol=len(algorithms), loc="lower center", bbox_to_anchor=(0.5, 1.01), frameon=False)
    caption = "Speedup = Sequential mean time / scheduler mean time. >1.0× is faster."
    if intervals is not None:
        caption = (
            "Speedup = Sequential mean time / scheduler mean time; independent-batch "
            "ratio, delta-method 95% CI (30 measured runs after 3 warm-ups). >1.0× is faster."
        )
    fig.text(
        0.5,
        0.015,
        caption,
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.06, 1, 0.94))

    fig.savefig(svg_output)
    print(svg_output)
    if png_output is not None:
        fig.savefig(png_output, dpi=220)
        print(png_output)


if __name__ == "__main__":
    main()
