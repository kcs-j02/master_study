#!/usr/bin/env bash
set -euo pipefail

readonly script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly root_dir="$(cd -- "$script_dir/../.." && pwd)"
readonly output="${1:-$script_dir/scheduler_comparison}"
readonly taskflow_include="${TASKFLOW_INC:-/home/kobayashi/taskflow}"
readonly nvcc="${NVCC:-/usr/local/cuda/bin/nvcc}"

"$nvcc" -O2 -std=c++20 "$script_dir/main.cu" \
  -I"$taskflow_include" -I"$root_dir" -o "$output"
echo "built: $output"
