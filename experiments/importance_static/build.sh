#!/usr/bin/env bash
set -euo pipefail
src="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd -- "$src/../.." && pwd)"
out=${1:?Specify a build directory}
mkdir -p "$out"
for name in driver stg; do
  "${NVCC:-nvcc}" -O3 -arch=sm_90 -std=c++20 -I"${TASKFLOW_INC:-/home/kobayashi/taskflow}" -I"$root" "$src/$name.cu" -o "$out/$name"
done
