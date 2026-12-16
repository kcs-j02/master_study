#!/bin/bash
set -eu
out=../../../../results/gc_two_stage/gaussian/transpose
nsys profile -f true --sample=none --cpuctxsw=none --trace=cuda --capture-range=cudaProfilerApi --capture-range-end=stop --export=sqlite -o /tmp/ga_isolated /tmp/ga_transpose gaussian trace "${SAMPLES:-/tmp/edge_public}/kodak.bin" > /tmp/ga_isolated.log
cat /tmp/ga_order.csv > "$out/order.csv"
wc -l "$out/order.csv"
/tmp/ga_transpose gaussian map "${SAMPLES:-/tmp/edge_public}/kodak.bin" > "$out/smids.csv"
