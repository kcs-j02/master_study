#!/usr/bin/env bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=${1:?specify sample directory}
base="$root/Samples/2_Concepts_and_Techniques"
app="$root/Samples/5_Domain_Specific"
nvcc -O3 -arch=sm_90 -std=c++17 -I"$root/Common" -I"$base/dct8x8" -I"$base/convolutionSeparable" -I"$app/recursiveGaussian" "$here/kodak.cu" "$base/dct8x8/BmpUtil.cpp" "$base/dct8x8/DCT8x8_Gold.cpp" -L/usr/local/cuda/lib64/stubs -lcuda -o "$root/kodak_gpu"
nvcc -O3 -arch=sm_90 -std=c++17 -I"$root/Common" -I"$app/HSOpticalFlow" "$here/flow.cu" -L/usr/local/cuda/lib64/stubs -lcuda -o "$root/flow_gpu"
