#!/usr/bin/env bash
set -eu
bin=${1:-./ncc}
shift || true
dest=${DEST:-profiles}
mkdir -p "$dest"
for size in "$@"; do
    for mode in shared depth equal reverse serial; do
        ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sector_hit_rate.pct,lts__t_sector_op_read_hit_rate.pct,lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum --csv --page raw --print-units base "$bin" "$size" "$mode" > "$dest/${size}_$mode.csv"
    done
done
