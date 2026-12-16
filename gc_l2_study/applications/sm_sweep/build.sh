#!/usr/bin/env bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
cuda=${CUDA_HOME:-/usr/local/cuda}
python3 "$here/../extract.py" "$1"
nvcc -O3 -std=c++17 -arch=sm_90 -DSM_SWEEP -I"$1" -I"$cuda/extras/CUPTI/samples/common" -L"$cuda/lib64/stubs" -lcuda -lcupti "$here/../app.cu" -o "$1/sweep"
