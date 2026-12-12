#!/usr/bin/env bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
out=${1:-.}
mkdir -p "$out"
for n in 512 1024 2048 4096; do
    nvcc -O3 -arch=sm_90 -std=c++17 -DNCC_IMAGES="$n" "$src/study.cu" -L/usr/local/cuda/lib64/stubs -lcuda -o "$out/study_$n"
done
