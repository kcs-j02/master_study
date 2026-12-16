#!/usr/bin/env bash
set -eu
root=$1
shift
for job in "$@";do
  if [ -z "${PROFILE:-}" ]; then
    "$root/app" "$job" time "$root" 2>"$job.log" || { cat "$job.log";exit 1; }
    echo "$job $(head -1 "$job.log")"
  else
    mkdir -p "$PROFILE"
    for method in ${METHODS:-off proposed};do
      ncu --replay-mode app-range --clock-control none --cache-control none --metrics lts__t_sectors_lookup_hit.sum,lts__t_sectors_lookup_miss.sum,dram__bytes_read.sum --csv --page raw --print-units base "$root/app" "$job" "$method" "$root" > "$PROFILE/${job}_$method.csv"
    done
  fi
done
