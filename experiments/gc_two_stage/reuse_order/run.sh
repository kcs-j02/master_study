#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
out=${1:-"$src/../../../results/gc_two_stage/reuse_order"}
work=$(mktemp -d)
trap 'rm -f "$work/measure"; rmdir "$work"' EXIT
for size in 32 16; do
  dir="$out/${size}MiB"
  mkdir -p "$dir"
  nvcc -arch=sm_90 -O3 -std=c++17 -DINPUT_MIB=$size "$src/measure.cu" -L/usr/local/cuda/lib64/stubs -lcuda -o "$work/measure"
  "$work/measure" time >"$dir/time.csv" 2>"$dir/time.log"
  cat "$dir/time.log"
  ncu --profile-from-start off --replay-mode application --clock-control none --cache-control none --csv --page raw --print-units base \
    --metrics lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,gpu__time_duration.sum \
    "$work/measure" profile >"$dir/profile.csv" 2>"$dir/profile.log"
done
python3 "$src/analyze.py" "$out"
