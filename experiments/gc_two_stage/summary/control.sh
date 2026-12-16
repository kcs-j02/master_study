#!/bin/bash
set -eu
out=../../../results/gc_two_stage/summary
if [ "${1:-}" = build ]; then
  sed '/    evaluate(job,mode,tasks,verify,reset);/c\#include "control.inc"' /tmp/gctwo/ct.cu > /tmp/gcsum_ct.cu
  nvcc -O3 -arch=sm_90 -std=c++17 -I. -I.. -I../../../gc_l2_study -I../../../gc_l2_study/applications -I/tmp/gcapps /tmp/gcsum_ct.cu -L/usr/local/cuda/lib64/stubs -lcuda -o /tmp/gcsum_ct
  exit
fi
for j in wh_g tl_g; do
  for seed in {9621..9632}; do
    ORDER_SEED=$seed /tmp/gcsum_ct "$j" time /tmp/gcapps > "$out/${j}_$seed.csv" 2> /tmp/gcsum_ct.log
    test "$(grep -c '^verified,' /tmp/gcsum_ct.log)" = 4
  done
done
