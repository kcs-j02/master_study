#!/usr/bin/env bash
set -euo pipefail
src="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd -- "$src/../.." && pwd)"
data="${1:?Specify a local data directory}"
out="${2:?Specify a new output directory}"
mkdir "$out"
bash "$src/fetch.sh" "$data"
python3 "$src/prepare.py" "$data" > "$out/inputs.jsonl"
"${NVCC:-nvcc}" -O3 -arch=sm_90 -std=c++20 -I"${TASKFLOW_INC:-/home/kobayashi/taskflow}" \
  -I"$repo" -I"$data" "$src/driver.cu" -o "$data/driver"
for app in movie graph image; do
  "$data/driver" "$app" rank 48 3 0 "$data" "$data/$app-0.bin"
done
python3 "$src/check.py" "$data" > "$out/cpu_check.txt"
for phase in timing profile trace; do
  python3 "$src/collect.py" "$data" "$out" "$phase"
done
for phase in timing profile trace; do
  python3 "$src/collect.py" "$data" "$out/controls" "$phase" --controls
done
python3 "$src/report.py" "$out"
python3 "$src/plot.py" "$out" "$out/public_priority_graph.svg"
