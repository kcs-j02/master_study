#!/usr/bin/env bash
set -eu
root=$1
shift
for job in "$@";do
    exe="$root/${job:0:3}_methods"
    if [ -z "${PROFILE:-}" ];then
        "$exe" "$job" time "$root/debug.bin" 2>"$job.log" || { cat "$job.log"; exit 1; }
        grep ^proposed "${job}_plans.csv"
    else
        mkdir -p "$PROFILE"
        for name in ${METHODS:-off proposed grcuda cpa heft bounded}; do
            ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base "$exe" "$job" "$name" "$root/debug.bin" > "$PROFILE/${job}_$name.csv"
        done
    fi
done
