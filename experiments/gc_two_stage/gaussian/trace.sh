#!/bin/bash
set -eu
out=../../../results/gc_two_stage/gaussian
nsys profile -f true --sample=none --cpuctxsw=none --trace=cuda --export=sqlite -o /tmp/ga_trace "${TWO_BIN:-/tmp/gctwo}/kodak" gaussian time "${SAMPLES:-/tmp/edge_public}/kodak.bin" > /tmp/ga_trace.log
grep '^gaussian,' /tmp/ga_trace.log > "$out/nsys_times.csv"
test "$(wc -l < "$out/nsys_times.csv")" = 357
