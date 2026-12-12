#!/usr/bin/env bash
set -eu
root=$1
shift
for job in "$@"; do
    bin="$root/${job}_gpu"
    input="$root/kodak.bin"
    if [ "$job" = teapot ]; then bin="$root/box_gpu"; input="$root/teapot.bin"; fi
    if [[ "$job" == llm* ]]; then bin="$root/llm_gpu"; input="$root/debug.bin"; fi
    if [[ "$job" == opt* ]]; then bin="$root/opt_gpu"; input="$root/debug.bin"; fi
    if [ "${MODE:-time}" = time ]; then
        "$bin" "$job" time "$input" > "${SM_CONTROLS:+controls_}output_$job.log" 2>"${SM_CONTROLS:+controls_}check_$job.log" || { cat "${SM_CONTROLS:+controls_}check_$job.log"; exit 1; }
        head -1 "${SM_CONTROLS:+controls_}check_$job.log"
    else
        dest="${DEST:-counters}"
        mkdir -p "$dest"
        k=$(awk -F, '$9==1{print $2}' "config_$job.csv")
        for p in ${POLICIES:-shared$k joint$k}; do
            ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum --csv --page raw --print-units base "$bin" "$job" "$p" "$input" > "$dest/${job}_$p.csv"
        done
    fi
done
