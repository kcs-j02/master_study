#!/usr/bin/env bash
set -eu
bin=${1:-./study}
for job in ncc filter order pipeline; do
    "$bin" "$job" time > "time_$job.csv"
done
