#!/usr/bin/env bash
set -eu
root=${1:?specify sample directory}
shift
mode=${MODE:-time}
dest=${DEST:-counters}
metrics=lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum
if [ "$mode" = replay ]; then metrics=lts__t_sector_hit_rate.pct,lts__t_sector_op_read_hit_rate.pct,dram__bytes_read.sum,dram__bytes_write.sum; fi
for job in "$@"; do
    cmd=("$root/kodak_gpu")
    input="$root/kodak.bin"
    if [ "$job" = flow ]; then cmd=("$root/flow_gpu"); input="$root/Samples/5_Domain_Specific/HSOpticalFlow/data"; fi
    if [ "$mode" = time ]; then
        "${cmd[@]}" "$job" time "$input" > "reference_$job.log" 2> "check_$job.log" || { cat "check_$job.log"; exit 1; }
        cat "check_$job.log"
    else
        mkdir -p "$dest"
        for p in height_shared edge_shared height_gc edge_gc; do
            ncu --replay-mode app-range --clock-control none --cache-control none --metrics "$metrics" --csv --page raw --print-units base "${cmd[@]}" "$job" "$p" "$input" > "$dest/${job}_$p.csv"
        done
    fi
done
