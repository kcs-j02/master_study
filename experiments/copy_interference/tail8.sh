#!/bin/bash
# Repeat the archived 16 MiB experiment, changing only the per-array size.
set -eu
cd "$(dirname "$0")/../.."
src=experiments/copy_interference
out=results/copy_interference/tail8
case "${1:-summary}" in
  build)
    mkdir -p "$out"
    sed 's/16\*Mi\/4/8*Mi\/4/g;s/PARALLEL,16,32/PARALLEL,8,32/g' "$src/tail.cu" > "$out/tail8.cu"
    nvcc -O3 -std=c++17 -arch=sm_90 -I"$src" "$out/tail8.cu" -lcuda -o /tmp/gc_tail8 ;;
  run)
    /tmp/gc_tail8 time > "$out/timing.csv" 2> "$out/device.log"
    /tmp/gc_tail8 trace > "$out/blocks.csv" 2> "$out/trace.log"
    ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base \
      --metrics lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum \
      /tmp/gc_tail8 profile > "$out/ncu.log" 2> "$out/profile.log" ;;
  summary)
    sed 's/16 MiB/8 MiB/;s|^root = .*|root = Path(__file__).resolve().parent|;s/\["mib"\] == "16"/["mib"] == "8"/' "$src/tail_summary.py" > "$out/tail8_summary.py"
    python3 "$out/tail8_summary.py" ;;
  *) exit 2 ;;
esac
