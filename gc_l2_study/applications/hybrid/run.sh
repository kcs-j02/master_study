#!/usr/bin/env bash
set -euo pipefail
root=$1
mode=$2
shift 2
if [ "$mode" = plan ]; then
  args=()
  for job in {wh,tm,tl,mt,mx,lm,qw}_{a,b,c,d,e,f,g,h};do args+=("$job" hybrid-legacy-plan);done
  echo job,rows,lanes,main_available,workers,candidates >fixed.csv
  "$root/hybrid" "$root" "${args[@]}" >>fixed.csv
  sha256sum fixed.csv ../app.cu streams.cuh bench.cuh ../../methods/policy.hpp >fixed.sha256
  exit
fi
sha256sum -c fixed.sha256
mkdir -p raw
for job in "$@";do
  path=raw/${job}_$mode.csv
  if [ -e "$path" ] || [ -e "$path.gz" ]; then continue; fi
  echo "$(date +%T) $job $mode"
  if [ "$mode" = time ];then
    "$root/hybrid" "$job" hybrid-time "$root" > "$path.part"
  elif [ "$mode" = profile ];then
    python3 profile_ranges.py "$root" "$job" > "$path.part"
  else exit 1;fi
  mv "$path.part" "$path"
done
