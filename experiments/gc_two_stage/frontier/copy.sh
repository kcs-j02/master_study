#!/usr/bin/env bash
set -euo pipefail
out="$2"
mkdir -p "$out"
"$1" > "$out/copy.csv" 2>"$out/copy_device.log"
ncu --replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base --metrics lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum "$1" profile > "$out/copy_ncu.log" 2>"$out/copy_profile.log"
cat "$out/copy_device.log"
