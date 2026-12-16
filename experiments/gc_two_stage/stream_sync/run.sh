#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
out=${1:-"$src/../../../results/gc_two_stage/stream_sync"}
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -f "$work/measure"; rmdir "$work"' EXIT
nvcc -O3 -std=c++17 -arch=sm_90 "$src/measure.cu" -L/usr/local/cuda/lib64/stubs -lcuda -o "$work/measure"
"$work/measure" >"$out/time.csv" 2>"$out/time.log"
python3 "$src/analyze.py" "$out"
