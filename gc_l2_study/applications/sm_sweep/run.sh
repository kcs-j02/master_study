#!/usr/bin/env bash
set -euo pipefail
root=$1
mode=$2
shift 2
if [ "$mode" = plan ];then
  echo job,rows,vocab,active,lanes,selected,idle,rounds,peak,score,candidates > fixed.csv
  args=()
  for job in {wh,tm,tl,mt,mx,lm,qw}_{a,b,c,d,e,f,g,h}; do
    args+=("$job" sweep-plan)
  done
  "$root/sweep" "$root" "${args[@]}" >> fixed.csv
  sha256sum fixed.csv ../app.cu sweep.cuh ../../methods/policy.hpp > fixed.sha256
  exit 0
fi
sha256sum -c fixed.sha256
mkdir -p raw
for job in "$@";do
  for stage in time profile;do
    if [[ "$mode" != both && "$mode" != "$stage" ]]; then continue;fi
    path=raw/${job}_$stage.csv
    if [ -f "$path" ] || [ -f "$path.gz" ];then continue;fi
    echo "$(date +%T) $job $stage"
    "$root/sweep" "$job" "sweep-$stage" "$root" > "$path.part"
    mv "$path.part" "$path"
  done
done
