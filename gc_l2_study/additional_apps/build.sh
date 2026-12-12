#!/usr/bin/env bash
set -eu
root=$1
src=$(cd "$(dirname "$0")" && pwd)
inc="$root/Samples/2_Concepts_and_Techniques"
opts=(-O3 -arch=sm_90 -std=c++17 -I"$root/Common" -L/usr/local/cuda/lib64/stubs -lcuda)
nvcc "${opts[@]}" -I"$inc/boxFilter" -DBOX "$src/filter.cu" -o "$root/box_gpu"
nvcc "${opts[@]}" -I"$inc/convolutionTexture" "$src/filter.cu" -o "$root/texture_gpu"
nvcc "${opts[@]}" -I"$root" "$src/llm.cu" -o "$root/llm_gpu"
nvcc "${opts[@]}" -DOPT -I"$root" "$src/llm.cu" -o "$root/opt_gpu"
