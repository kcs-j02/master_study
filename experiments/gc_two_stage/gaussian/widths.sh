#!/bin/bash
set -eu
out=../../../results/gc_two_stage/gaussian
pub=${SAMPLES:-/tmp/edge_public}
bin=${TWO_BIN:-/tmp/gctwo}
dct=$pub/Samples/2_Concepts_and_Techniques/dct8x8
if [ "${1:-}" = build ]; then
    sed -e 's/"bench.cuh"/"widths.cuh"/' -e 's/evaluate(job,/sweep(job,/' "$bin/kodak.cu" > /tmp/ga_widths.cu
    nvcc -O3 -std=c++17 -arch=sm_90 -I. -I.. -I"$pub/Common" -I"$dct" -I"$pub/Samples/2_Concepts_and_Techniques/convolutionSeparable" -I"$pub/Samples/5_Domain_Specific/recursiveGaussian" /tmp/ga_widths.cu "$dct/BmpUtil.cpp" "$dct/DCT8x8_Gold.cpp" -L/usr/local/cuda/lib64/stubs -lcuda -o /tmp/ga_widths
    exit
fi
/tmp/ga_widths gaussian time "$pub/kodak.bin" > "$out/width_times.csv"
nsys profile -f true --sample=none --cpuctxsw=none --trace=cuda --export=sqlite -o /tmp/ga_sweep /tmp/ga_widths gaussian time "$pub/kodak.bin" > /tmp/ga_sweep.log
grep '^gaussian,' /tmp/ga_sweep.log > "$out/sweep_times.csv"
test "$(wc -l < "$out/sweep_times.csv")" = 505
