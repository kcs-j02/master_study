#!/usr/bin/env bash
set -eu
bin=${1:-./study}
shift || true
dest=${DEST:-profiles}
mkdir -p "$dest"
for job in "$@"; do
    for mode in height_shared edge_shared height_gc edge_gc; do
        ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sector_hit_rate.pct,lts__t_sector_op_read_hit_rate.pct,dram__bytes_read.sum,dram__bytes_write.sum --csv --page raw --print-units base "$bin" "$job" "$mode" > "$dest/${job}_$mode.csv"
    done
done
