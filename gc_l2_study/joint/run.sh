#!/usr/bin/env bash
set -eu
root=$1
shift
for job in "$@"; do
    bin="$root/joint_kodak"
    input="$root/kodak.bin"
    if [ "$job" = flow ]; then
        bin="$root/joint_flow"
        input="$root/Samples/5_Domain_Specific/HSOpticalFlow/data"
    fi
    if [ "${MODE:-time}" = time ]; then
        "$bin" "$job" time "$input" > "output_$job.log" 2>"check_$job.log" || { cat "check_$job.log"; exit 1; }
        head -1 "check_$job.log"
    else
        dest="${DEST:-counters}"
        mkdir -p "$dest"
        k=$(awk -F, '$9==1{print $2}' "config_$job.csv")
        for p in ${POLICIES:-shared$k joint$k}; do
            ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base "$bin" "$job" "$p" "$input" > "$dest/${job}_$p.csv"
        done
    fi
done
