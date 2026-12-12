#!/usr/bin/env bash
set -eu
root=$1
src=$(cd "$(dirname "$0")" && pwd)
for job in llm opt; do
    opts=()
    if [ "$job" = opt ];then opts=(-DOPT);fi
    nvcc -O3 -arch=sm_90 -std=c++17 -I"$root" -L/usr/local/cuda/lib64/stubs -lcuda -DGC_METHODS -DCACHE_SCHEDULE "${opts[@]}" "$src/../additional_apps/llm.cu" -o "$root/${job}_methods"
done
