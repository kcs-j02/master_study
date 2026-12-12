#!/usr/bin/env bash
set -euo pipefail

readonly script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly root_dir="$(cd -- "$script_dir/../.." && pwd)"
readonly runs="${RUNS:-33}"
readonly warmup_runs="${WARMUP_RUNS:-3}"
readonly proposed_binary="${PROPOSED_BINARY:-$root_dir/proposed_method/main}"
readonly comparison_set="${COMPARISON_SET:-standard}"

if [[ ! "$runs" =~ ^[1-9][0-9]*$ || ! "$warmup_runs" =~ ^[0-9]+$ ||
      "$warmup_runs" -ge "$runs" ]]; then
  echo "RUNS must be positive and 0 <= WARMUP_RUNS < RUNS" >&2
  exit 2
fi

case "$comparison_set" in
  standard)
    algorithms=(heft_gpu peft_gpu cpop_gpu proposed)
    default_output_dir="$root_dir/results/scheduler_comparison"
    ;;
  cpr)
    algorithms=(heft_gpu cpr_gpu proposed)
    default_output_dir="$root_dir/results/scheduler_comparison_cpr"
    ;;
  dag_structure)
    algorithms=(heft_gpu peft_gpu cpop_gpu dag_structure_gpu proposed)
    default_output_dir="$root_dir/results/scheduler_comparison_dag_structure"
    ;;
  unit_time)
    algorithms=(hlfnet_gpu scfnet_gpu dag_structure_gpu proposed)
    default_output_dir="$root_dir/results/scheduler_comparison_unit_time"
    ;;
  *) echo "COMPARISON_SET must be standard, cpr, dag_structure, or unit_time" >&2; exit 2 ;;
esac

readonly output_dir="${RESULTS_DIR:-$default_output_dir}"
readonly binary="$output_dir/scheduler_comparison"
mkdir -p "$output_dir/logs"
"$script_dir/build.sh" "$binary" >/dev/null

all_benchmarks=(vector_square black_scholes machine_learning hits image_processing deep_learning)
if (( $# == 0 )); then
  benchmarks=("${all_benchmarks[@]}")
else
  benchmarks=("$@")
  for benchmark in "${benchmarks[@]}"; do
    valid=false
    for known_benchmark in "${all_benchmarks[@]}"; do
      if [[ "$benchmark" == "$known_benchmark" ]]; then
        valid=true
        break
      fi
    done
    if [[ "$valid" != true ]]; then
      echo "unknown benchmark: $benchmark" >&2
      echo "available: ${all_benchmarks[*]}" >&2
      exit 2
    fi
  done
fi
raw="$output_dir/raw.csv"
printf 'algorithm,benchmark,run,block_position,validation_status,validation_checks,gpu_kernel_ms,scheduler_search_ms,selected_stream_count,selected_sm_counts\n' >"$raw"

for benchmark in "${benchmarks[@]}"; do
  stg="$root_dir/benchmarks/KESCO/BENCHMARK_$benchmark/$benchmark.stg"
  for ((run = 1; run <= runs; ++run)); do
    # Rotate the order in every block so no algorithm is systematically first
    # or last. Observations within a block are analyzed as paired data.
    start_index=$(((run - 1) % ${#algorithms[@]}))
    for ((position = 0; position < ${#algorithms[@]}; ++position)); do
      algorithm="${algorithms[$(((start_index + position) % ${#algorithms[@]}))]}"
      log="$output_dir/logs/${algorithm}_${benchmark}_$(printf '%02d' "$run").log"
      if [[ "$algorithm" == proposed ]]; then
        STG_DISABLE_STREAM_PLOT=1 "$proposed_binary" "$stg" >"$log" 2>&1
        stream_count="$(awk '$1 == "stream_count" && $2 == ":" {print $3; exit}' "$log")"
        sm_counts="$(awk '$1 == "selected" && $2 == "SM" {print $4; exit}' "$log")"
        search_ms="$(awk '
          $1 ~ /^stage_[234]_.*_seconds:/ {sum += $2 * 1000}
          END {printf "%.12g", sum}
        ' "$log")"
      else
        STG_SCHEDULER_ALGORITHM="$algorithm" STG_DISABLE_STREAM_PLOT=1 \
          "$binary" "$stg" >"$log" 2>&1
        stream_count="$(awk '$1 == "selected_stream_count:" {print $2}' "$log")"
        sm_counts="$(awk '$1 == "selected_sm_counts:" {print $2}' "$log")"
        search_ms="$(awk '$1 == "scheduler_search_ms:" {print $2}' "$log")"
      fi
      validation="$(awk '$1 == "validation_status:" {print $2}' "$log")"
      checks="$(awk '$1 == "validation_checks:" {print $2}' "$log")"
      gpu_ms="$(awk '$1 == "gpu_kernel_ms:" {print $2}' "$log")"
      if [[ -z "$validation" || -z "$checks" || -z "$gpu_ms" ||
            -z "$stream_count" || -z "$sm_counts" || -z "$search_ms" ]]; then
        echo "missing result field: $log" >&2
        exit 1
      fi
      if [[ "$validation" != PASS ]]; then
        echo "validation failed: $algorithm / $benchmark / $run" >&2
        exit 1
      fi
      printf '%s,%s,%d,%d,%s,%s,%s,%s,%s,"%s"\n' \
        "$algorithm" "$benchmark" "$run" "$position" "$validation" "$checks" \
        "$gpu_ms" "$search_ms" "$stream_count" "$sm_counts" >>"$raw"
      printf '%s %s %d/%d PASS\n' "$algorithm" "$benchmark" "$run" "$runs" >&2
    done
  done
done

python3 "$script_dir/analyze.py" "$raw" "$output_dir" \
  --warmup-runs "$warmup_runs" --comparison-set "$comparison_set" \
  --benchmarks "${benchmarks[@]}"
echo "scheduler comparison results: $output_dir"
