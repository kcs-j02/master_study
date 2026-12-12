#!/usr/bin/env bash
set -euo pipefail

readonly script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly root_dir="$(cd -- "$script_dir/../.." && pwd)"
readonly output_dir="${OUTPUT_DIR:-$root_dir/results/hits_validation}"
readonly cpu_rows="${CPU_ROWS:-8192}"
readonly stress_runs="${STRESS_RUNS:-100}"
readonly stg="$root_dir/benchmarks/KESCO/BENCHMARK_hits/hits.stg"

methods=(
  sequential_method
  existing_method
  existing_method_green_context
  proposed_method
)

mkdir -p "$output_dir/cpu_reference_logs" "$output_dir/stress_logs"

for method in "${methods[@]}"; do
  log="$output_dir/cpu_reference_logs/$method.log"
  echo "CPU reference: $method" >&2
  (
    cd "$root_dir"
    STG_HITS_ROWS="$cpu_rows" \
    STG_HITS_CAPTURE_ITERATIONS=1 \
    STG_HITS_CPU_REFERENCE=1 \
    STG_VALIDATION_VERBOSE=1 \
    STG_DISABLE_STREAM_PLOT=1 \
      "$root_dir/$method/main" "$stg"
  ) >"$log" 2>&1
done

python3 "$script_dir/analyze_hits_validation.py" \
  --cpu-log-dir "$output_dir/cpu_reference_logs" \
  --output-dir "$output_dir"

raw="$output_dir/stress_raw.csv"
printf 'method,run,validation_status,max_validation_abs_error,gpu_kernel_ms\n' >"$raw"
for method in "${methods[@]}"; do
  for ((run = 1; run <= stress_runs; ++run)); do
    log="$output_dir/stress_logs/${method}_$(printf '%03d' "$run").log"
    (
      cd "$root_dir"
      STG_DISABLE_STREAM_PLOT=1 "$root_dir/$method/main" "$stg"
    ) >"$log" 2>&1
    status="$(awk '$1 == "validation_status:" {print $2}' "$log")"
    error="$(awk '$1 == "validation_max_abs_error:" {print $2}' "$log")"
    gpu_ms="$(awk '$1 == "gpu_kernel_ms:" {print $2}' "$log")"
    printf '%s,%d,%s,%s,%s\n' \
      "$method" "$run" "$status" "$error" "$gpu_ms" >>"$raw"
    printf '%s %d/%d: %s\n' "$method" "$run" "$stress_runs" "$status" >&2
  done
done

python3 "$script_dir/analyze_hits_validation.py" \
  --stress-raw "$raw" \
  --expected-runs "$stress_runs" \
  --output-dir "$output_dir"

echo "HITS validation results: $output_dir"
