#!/usr/bin/env bash
set -euo pipefail
src="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd -- "$src/../.." && pwd)"
data="${1:?Specify a local data directory}"
out="${2:?Specify a new output directory}"
mkdir "$out"
bash "$src/fetch.sh" "$data" --web
python3 "$src/web_inputs.py" "$data" > "$out/inputs.csv"
"${NVCC:-nvcc}" -O3 -arch=sm_90 -std=c++20 -I"${TASKFLOW_INC:-/home/kobayashi/taskflow}" \
  -I"$repo" -I"$data" "$src/driver.cu" -o "$data/web_driver"
for name in Google BerkStan Stanford NotreDame; do
  mkdir -p "$data/$name"
  "$data/web_driver" graph rank 48 3 0 "$data/$name" "$data/$name-0.bin"
done
python3 "$src/web_check.py" "$data" > "$out/cpu_check.txt"
for phase in timing profile trace; do
  python3 "$src/collect.py" "$data" "$out" "$phase" --web
done
python3 "$src/report.py" "$out" --web
python3 "$src/web_plot.py" "$out" "$out/web_priority.svg"
