#!/usr/bin/env bash
set -euo pipefail
src="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd -- "$src/../.." && pwd)"
out=${1:?Specify a new output directory}
mkdir "$out"
"${NVCC:-nvcc}" -O3 -arch=sm_90 -std=c++20 -I"${TASKFLOW_INC:-/home/kobayashi/taskflow}" \
  -I"$root" "$src/driver.cu" -o "$out/priority_l2"
for phase in timing profile trace; do
  python3 "$src/collect.py" "$out/priority_l2" "$out" "$phase"
done
python3 "$src/report.py" "$out"
python3 "$src/plot.py" "$out" "$out/priority_l2_color.svg"
