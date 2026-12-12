#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=${1:?Specify a new output directory}
mkdir "$out"
src=experiments/gc_l2
flags=(-O3 -arch=sm_90 -std=c++20 -I"${TASKFLOW_INC:-/home/kobayashi/taskflow}" -I. "$src/embedding.cu")
nvcc "${flags[@]}" -o "$out/bag"
nvcc "${flags[@]}" -DLONG_HISTORY -o "$out/long"
counters=lts__t_sector_hit_rate.pct,lts__t_sector_op_read_hit_rate.pct,dram__bytes_read.sum,dram__bytes_write.sum,smsp__inst_executed.sum,gpu__time_duration.sum,sm__ctas_launched.sum
for i in {1..6}; do
  modes=(0 32)
  if (( i%2 == 0 )); then modes=(32 0); fi
  for sm in "${modes[@]}"; do
    "$out/long" "$sm" 24 40 1024 1024 512 0 30 > "$out/long-$i-$sm.csv"
    for c in main grid reduced; do
      shape=(24 40 64 64 512 0)
      tag=profile
      case $c in
        grid) shape=(24 40 64 64 8192 0); tag=grid_profile ;;
        reduced) shape=(12 24 64 64 512 0); tag=reduced_profile ;;
      esac
      "$out/bag" "$sm" "${shape[@]}" 30 > "$out/$c-$i-$sm.csv"
      ncu --replay-mode app-range --csv --page raw --cache-control none --clock-control none \
        --metrics "$counters" --log-file "$out/$tag-$i-$sm.csv" "$out/bag" "$sm" "${shape[@]}" 0
    done
  done
  modes=(0 64)
  if (( i%2 == 0 )); then modes=(64 0); fi
  for sm in "${modes[@]}"; do
    "$out/bag" "$sm" 24 40 64 64 8192 0 30 > "$out/tuned-$i-$sm.csv"
    ncu --replay-mode app-range --csv --page raw --cache-control none --clock-control none \
      --metrics "$counters" --log-file "$out/tuned_profile-$i-$sm.csv" "$out/bag" "$sm" 24 40 64 64 8192 0 0
  done
done
for blocks in 512 8192; do
  modes=(0 32)
  if (( blocks == 8192 )); then modes+=(64); fi
  for sm in "${modes[@]}"; do
    nsys profile --trace=cuda --sample=none --cpuctxsw=none -o "$out/trace-$blocks-$sm" \
      "$out/bag" "$sm" 24 40 64 64 "$blocks" 0 30
  done
done
python3 "$src/timeline.py" "$out"
python3 "$src/summarize.py" "$out"
