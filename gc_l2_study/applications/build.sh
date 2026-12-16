#!/usr/bin/env bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
python3 "$src/extract.py" "$1"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$1" -L/usr/local/cuda/lib64/stubs -lcuda "$src/app.cu" -o "$1/app"
