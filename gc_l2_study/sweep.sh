#!/usr/bin/env bash
set -eu
bin=${1:-./ncc}
for size in 4096 8192 12288 16384 20480 24576 28672 32768 40960 49152 65536; do
    "$bin" "$size" time > "time_$size.csv"
done
