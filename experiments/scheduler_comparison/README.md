# GPU-adapted scheduler comparison

This experiment compares GPU-adapted HEFT, PEFT, and CPOP with the proposed
two-stage scheduler under a common execution contract:

- one H100 GPU and shared device memory, so inter-stream communication cost is
  set to zero;
- CUDA streams are the logical execution resources;
- every algorithm uses the same per-kernel SM/time model;
- one to five streams and every feasible 8-SM-granularity Green Context
  allocation are searched for the adapted baselines;
- all algorithms use the same kernels, inputs, CUDA events, validation, and GPU
  measurement boundary.

The adapted baselines intentionally receive a strong joint search over stream
placement and feasible SM allocation.  They must therefore be described as
GPU adaptations, not bit-for-bit implementations of the original distributed
processor algorithms.

Run 33 executions per algorithm and benchmark (first three are warm-up):

```bash
./experiments/scheduler_comparison/run.sh
```

The four algorithms are interleaved in blocks with a rotating execution order,
so no algorithm is systematically measured first or last. Results are written
to `results/scheduler_comparison/`. The analysis reports 95% confidence
intervals, paired t-tests against Proposed, and a single Holm correction across
the 18 benchmark/baseline hypotheses.

Pass benchmark names to run a selected subset; for example, use
`./experiments/scheduler_comparison/run.sh hits image_processing` to rerun only
the enlarged workloads. The analysis and Holm correction then cover only the
selected benchmarks.

## CPR-GPU comparison

[CPR-GPU](../../cpr_gpu/) adapts [Critical Path Reduction][cpr] to the fixed SM
budgets of Green Context streams. For each stream count from one to five, it starts from a
balanced allocation and uses the same insertion-based HEFT placement as
HEFT-GPU. It traces the current predicted critical paths through both DAG edges
and stream order. For each stream on those paths, it tries transferring eight
SMs from another stream and recomputes the placement after each transfer. It
keeps the transfer that reduces predicted makespan the most and stops when no
candidate transfer improves the current schedule. It selects the best result
across the stream counts. Its allocation unit is an entire stream, so several
tasks can be affected by one transfer.

```bash
COMPARISON_SET=cpr ./experiments/scheduler_comparison/run.sh
```

This rotates HEFT-GPU, CPR-GPU, and Proposed over the same six benchmarks and
writes `results/scheduler_comparison_cpr/`. The paired analysis applies Holm
correction across all 18 pairwise tests (three comparisons per benchmark).
`PROPOSED_BINARY` can select a fresh build of Proposed, and `RESULTS_DIR` can
select a different destination.

## DAG-structure task and SM allocation comparison

`dag_structure_gpu` does not use or estimate task processing times. It ranks
ready tasks by the number of tasks on their longest remaining DAG path, breaks
ties by successor count and task ID, and assigns each task to the stream with
the fewest previously assigned tasks. The stream count is the maximum DAG
level width capped at five. For SM allocation, it sums those structural path
lengths per assigned stream and repeatedly gives an 8-SM unit to the stream
with the greatest structural load per currently assigned SM (each stream starts
with 8 SM; the primary stream receives the 2-SM remainder). No execution-time
model or makespan search is used by this scheduler.

Run this algorithm across all six benchmarks alongside the time-model-based
schedulers and Proposed:

```bash
COMPARISON_SET=dag_structure ./experiments/scheduler_comparison/run.sh
```

The measured GPU time is used only for post-run evaluation; it is not fed back
into the DAG-structure scheduler. Results are written to
`results/scheduler_comparison_dag_structure/`. The
`comparisons_dag_structure_vs_existing.csv` report gives paired tests of the
new scheduler against HEFT-GPU, PEFT-GPU, CPOP-GPU, and the time-model Proposed
method, with Holm correction across the selected workloads.

## Unit-time multiprocessor baselines on GPU

HLFNET and SCFNET are list schedulers for unit-cost tasks described by
[Adam, Chandy, and Dickson (1974)](https://doi.org/10.1145/361604.361619).
HLFNET prioritizes the longest remaining path. SCFNET prioritizes the shortest
co-level, where co-level is the length of the longest path from a source to
the task. The GPU adaptations break priority ties by task ID and place each
ready task in the earliest feasible unit slot across streams, breaking
placement ties by stream ID. Slot order becomes CUDA stream order. CUDA
events enforce DAG edges on the GPU.

The new proposal's longest-path priority is the same priority measure as
HLFNET. Its tie-break on immediate successors follows the same principle
as CP/MISF, here with unit costs. The proposal places tasks by assigned
count. [Kwok and Ahmad, §6.2.1](https://doi.org/10.1145/344588.344618).

Both adaptations share the new proposal's DAG-width stream count and 8-SM
allocation rule. The resulting SM counts can differ because the rule uses
the mapped tasks to calculate each stream's structural load. The legacy
time-model proposal is included as a reference with its original configuration
selection. All methods run the same kernels and input on the same H100.
The runner rotates all four methods within each block and validates every
execution. The analysis excludes three warm-up blocks, then compares 30 paired
blocks per workload with Holm correction across all 18 new-proposal comparisons.

```bash
COMPARISON_SET=unit_time ./experiments/scheduler_comparison/run.sh
python3 experiments/scheduler_comparison/plot.py --comparison-set unit_time
```

The runner writes to `results/scheduler_comparison_unit_time/`. The speedup
chart uses the existing sequential measurements from separate batches with
the same input sizes.

## Profile Image Processing waits

Build both executables with the opt-in NVTX task labels before running the
profiler. The program runs on the benchmark GPU with Nsight Systems and
Nsight Compute installed. The default methods match the unit-time comparison.

```bash
profile_build=$(mktemp -d)
./experiments/scheduler_comparison/build.sh "$profile_build/scheduler_comparison"
"${NVCC:-/usr/local/cuda/bin/nvcc}" -O2 -std=c++20 proposed_method/main.cu \
  -I"${TASKFLOW_INC:-/home/kobayashi/taskflow}" -o "$profile_build/proposed"
python3 experiments/scheduler_comparison/profile_image_waits.py \
  --comparison-binary "$profile_build/scheduler_comparison" \
  --proposed-binary "$profile_build/proposed" \
  --runs 3 results/scheduler_comparison_image_profile
```

- `task_timeline.csv` contains GPU kernel start times and durations plus the
  interval from the start of the CUDA launch call to the actual kernel start.
  That interval is split into dependency delay, additional delay until the
  prior kernel on the same stream completes, and remaining ready-to-start delay.
  These are reconstructed from timestamps. The residual can include launch
  overhead or GPU queueing and does not identify a hardware resource.
- `run_summary.csv` contains the concurrent GPU makespan, kernel busy time,
  idle gaps, and overlap (sum of durations minus their union).
- `warp_stalls.csv` contains Nsight Compute's proportions of active warp
  cycles for L1TEX dependency, local/global memory instruction queue, and
  math-pipeline waits. Kernel replay measures each kernel in isolation.
  These percentages are separate from concurrent wall-clock milliseconds.
- `task_summary.csv` and the terminal combine per-task timing medians with
  the independently collected stall counters. Each Nsight Systems report can
  also be opened in the Nsight Systems UI to inspect the concurrent timeline.

Use `--skip-counters` for timeline-only profiling. The existing performance
runner can be used for comparisons without profiler overhead.

## Measure the effect of SM partitioning

Build the comparison binary as above, then run:

```bash
python3 experiments/scheduler_comparison/measure_image_gc.py \
  "$profile_build/scheduler_comparison" results/scheduler_comparison_image_gc
```

Both conditions use `dag_structure_gpu` with the same Image Processing input,
stream count, task placement, launch geometry, and dependencies. The shared
condition uses three normal CUDA streams. The partitioned condition applies
the proposed initial SM allocation, with early Green Context release disabled.
The executable applies the GC toggle after constructing the schedule.

The script alternates the order within each pair. It reports 30 unprofiled
pairs after three warm-up pairs in `paired_summary.csv`. In a separate six-pair
run, it records CUDA kernel intervals and device-wide Nsight Systems counters
at 10 kHz. `trace_summary.csv` contains whole-window and overlapping-kernel
averages for SM activity, SM instruction issue, and DRAM read/write throughput.
The overlapping window includes time when at least two task kernels are
running. `trace_tasks.csv` contains kernel durations and reconstructed
pre-launch waits. Device-wide counters measure utilization and throughput.
Task-level attribution of hardware contention requires additional data.

## Diagnose the Image Processing GC timing difference

The diagnostic driver uses the same DAG scheduler, Taskflow executor, GPU events,
and sample validation as the main comparison. Each process runs one case.
The runner alternates GC order, rotates scenarios, and validates every output.
Use a fresh output directory on the 114-SM H100.

```bash
out=$(mktemp -d)
src=experiments/scheduler_comparison
build_flags=(-O2 -std=c++20 -I"${TASKFLOW_INC:-/home/kobayashi/taskflow}" -I. "$src/diagnose_image_gc.cu")
nvcc "${build_flags[@]}" -o "$out/base"
nvcc "${build_flags[@]}" -DSTG_TRACE_BLUR_BLOCKS -o "$out/trace"
nvcc "${build_flags[@]}" -DSTG_BLUR_CONTIGUOUS -o "$out/contiguous"
conditions=(original unsharp_first large_first separate)
python3 "$src/run_image_diagnosis.py" "$out/base" "$out/timing.csv" --pairs 16 --scenarios "${conditions[@]}"
python3 "$src/run_image_diagnosis.py" "$out/trace" "$out/trace.csv" --pairs 10 --scenarios "${conditions[@]}"
python3 "$src/run_image_diagnosis.py" "$out/trace" "$out/block_times.csv" --pairs 10 --scenarios unsharp_first_hold_small large_first_hold_small
python3 "$src/run_image_diagnosis.py" "$out/base" "$out/layout.csv" --pairs 12 --scenarios original unsharp_first large_first --contiguous "$out/contiguous"
python3 "$src/run_image_diagnosis.py" "$out/base" "$out/replication.csv" --pairs 30 --scenarios original --contiguous "$out/contiguous"
for batch in timing trace block_times layout replication; do
  python3 "$src/analyze_image_diagnosis.py" "$out/$batch.csv"
done
```

Only CPU submission precedence changes in the two first-launch conditions.
The separate condition adds a GPU dependency from task 1 to 2. The hold-small
conditions add a GPU dependency from task 1 to 0. These dependencies can also
alter the overlap of later tasks. The four stage differences between completion
events sum to the total time difference. The summary reports paired t intervals
for the exploratory contrasts. Positive savings favour GC.

The trace build records the SM ID and device timestamps of each of 64 blocks
per blur. An overlap counts a distinct SM with overlapping block lifetimes
for the two specified tasks. Task 1 runs in a regular stream, so its planned
42 SMs are an accounting value. The probe observed 64 distinct SM IDs there.
The contiguous build exchanges the two thread indices within each square
blur tile. Neighbouring lanes then access neighbouring columns.

For the standalone task 1 memory counters, run each layout with the large blur
submitted first. Divide the global-load sector sum by the request sum.

```bash
for binary in base contiguous; do
  STG_PROFILE_IMAGE_TASKS=1 ncu --csv --page raw --nvtx --print-nvtx-rename kernel \
    --kernel-name-base function --kernel-name 'regex:^image_blur' --launch-count 1 \
    --replay-mode kernel --cache-control none --clock-control none \
    --metrics l1tex__t_sectors_pipe_lsu_mem_global_op_ld.sum,l1tex__t_requests_pipe_lsu_mem_global_op_ld.sum,smsp__warp_issue_stalled_long_scoreboard_per_warp_active.pct \
    --log-file "$out/${binary}_ncu.csv" "$out/$binary" \
    benchmarks/KESCO/BENCHMARK_image_processing/image_processing.stg large_first shared "$out/probe.csv"
done
```

## Measure GPU counters during concurrent blurs

Use the base and contiguous builds above. Each case runs the full pipeline in
a fresh process and saves a native Nsight Systems report. The analyzer uses
NVTX labels and CUDA correlation IDs to locate tasks 1 and 2. It checks their
overlap and aggregates the same 24 ms window, starting 1 ms after both kernels
are running. GPU counters are device-wide. The GH100 Compute Triage counter
for L1-operation stalls is a throughput percentage. Its denominator differs
from Nsight Compute's per-active-warp percentage.

```bash
python3 "$src/profile_blur_gc.py" "$out/base" "$out/contiguous" "$out/systems" --pairs 6
python3 "$src/analyze_blur_gc.py" "$out/systems"
```

To count bytes and stalled warp cycles, isolate tasks 1 and 2 with the same
input and stream allocation. Use [Nsight Compute application range replay](https://docs.nvidia.com/nsight-compute/ProfilingGuide/index.html#application-range-replay)
to profile both launches together. The range includes the tail after one blur
finishes. The driver submits both kernels from one host thread. This changes
launch timing relative to the Taskflow pipeline. Keep the GPU otherwise idle.

```bash
flags=(-O2 -std=c++20 -I"${TASKFLOW_INC:-/home/kobayashi/taskflow}" -I. "$src/profile_blur_pair.cu")
nvcc "${flags[@]}" -o "$out/pair"
nvcc "${flags[@]}" -DSTG_BLUR_CONTIGUOUS -o "$out/pair_contiguous"
python3 "$src/profile_blur_ranges.py" "$out/pair" "$out/pair_contiguous" "$out/ranges" --pairs 6
python3 "$src/analyze_blur_gc.py" "$out/systems" --reuse-profiles --ranges "$out/ranges"
```

The runner checks 128 blocks and overlapping event intervals in each replay.
`first=2` launches the unsharp-mask blur first and `first=1` launches the
large blur first. Both profilers write `paired.csv` with paired t intervals
for GC minus shared. The individual measurements are in `profiles.csv`
(Systems) and `ranges.csv` (Compute). A replay pass is not a new observation.
In each directory `contrasts.csv` measures the change in GC savings across
layouts, computed as (shared minus GC) for original access minus (shared
minus GC) for contiguous access within each pair. Pair IDs are local to
each profiler. Confidence intervals are exploratory and unadjusted.
Long scoreboard warp cycles count dependencies on L1TEX results across
warps. Many warps can wait concurrently, so these totals cannot be
converted to elapsed milliseconds. Results for slides 20 and 21 are in
`results/scheduler_comparison_blur_profiler` and its `ranges` subdirectory.

## Independent blurs with separate inputs

Tasks 2 (3x3) and 1 (5x5) have no predecessors and write distinct outputs.
In the original run both read the same input buffer. To test input sharing,
use the original build above with the following command.

```bash
python3 "$src/profile_blur_ranges.py" --independence "$out/pair" "$out/independence" --pairs 6
```

The driver submits task 2 first. In `separate` runs it copies the input pixels
to a second allocation for task 1 before profiling. The filters, outputs,
stream placement and arithmetic remain unchanged. In `serial` runs a CUDA
event makes task 1 wait for task 2 to complete on the GPU. Each replay checks
the event intervals for overlap in parallel runs and no overlap in serial
runs. The `shared` mode refers to SM sharing without GC, regardless of which
input buffers are used. `paired.csv` gives GC minus no GC within each condition.
`execution.csv` gives serial minus parallel duration and the change in this
saving with GC. Data for slide 22 are in
`results/scheduler_comparison_blur_profiler/independence`.

## Regenerate the evaluation figures

Regenerate the paired speedup figures after an evaluation:

```bash
python3 experiments/scheduler_comparison/plot.py
```

This writes `paper/scheduler_comparison_speedup.svg` for the explainer slides
and `paper/evidence_figures/scheduler_algorithm_comparison.png` for the paper.
Both use all six benchmarks, all five schedulers, and paired speedup ratios
against HEFT-GPU with 95% confidence intervals.

[cpr]: https://research.tudelft.nl/en/publications/cpr-mixed-task-and-data-parallel-scheduling-for-distributed-syste/
