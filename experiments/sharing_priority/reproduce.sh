#!/usr/bin/env bash
set -euo pipefail
src="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd -- "$src/../.." && pwd)"
web="${1:?Prepared Web data directory}"
num="${2:?Prepared numerical data directory}"
out="${3:?New output directory}"
mkdir "$out"
g++ -std=c++20 -Wall -Wextra "$src/test_sharing.cpp" -o "$out/test_sharing"
"$out/test_sharing"
"${NVCC:-nvcc}" -O3 -arch=sm_90 -std=c++20 -I"${TASKFLOW_INC:-/home/kobayashi/taskflow}" \
  -I"$repo" -I"$web" "$src/compare.cu" -o "$out/compare"
python3 "$src/collect.py" "$out/compare" "$web" "$num" "$out/raw"
python3 "$src/report.py" "$out"
python3 "$src/plot.py" "$out" "$out/sharing_priority.svg"
