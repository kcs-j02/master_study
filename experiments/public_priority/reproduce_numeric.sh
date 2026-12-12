#!/usr/bin/env bash
set -euo pipefail
src="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd -- "$src/../.." && pwd)"
data="${1:?Specify a local data directory}"
out="${2:?Specify a new output directory}"
mkdir -p "$data"
mkdir "$out" "$out/general"
(
  cd "$data"
  for item in Schmid/thermal2 CEMW/tmt_sym AMD/G3_circuit Wissgott/parabolic_fem Bourchtein/atmosmodd Sandia/ASIC_680k; do
    name="${item##*/}.tar.gz"
    if [[ ! -f "$name" ]]; then
      curl -fsSL --retry 2 "https://sparse.tamu.edu/MM/$item.tar.gz" -o "$name.part"
      mv "$name.part" "$name"
    fi
  done
  if [[ ! -f div2k.zip ]]; then
    curl -fsSL --retry 2 https://data.vision.ee.ethz.ch/cvl/DIV2K/DIV2K_valid_HR.zip -o div2k.zip.part
    mv div2k.zip.part div2k.zip
  fi
  sha256sum -c "$src/NUMERIC_SHA256SUMS"
)
for binary in numeric residual; do
  "${NVCC:-nvcc}" -O3 -arch=sm_90 -std=c++20 -I"${TASKFLOW_INC:-/home/kobayashi/taskflow}" \
    -I"$repo" "$src/$binary.cu" -o "$data/$binary"
done
cp "$data/numeric" "$data/general"
python3 "$src/numeric_inputs.py" "$data" > "$out/inputs.csv"
python3 "$src/numeric_inputs.py" "$data" --general > "$out/general/inputs.csv"
for name in thermal2 tmt_sym G3_circuit parabolic_fem DIV2K atmosmodd ASIC_680k; do
  "$data/numeric" "$name" rank 48 3 0 "$data" "$data/$name-0.bin"
done
python3 "$src/numeric_check.py" "$data" > "$out/cpu_check.txt"
python3 "$src/numeric_check.py" "$data" --general > "$out/general/cpu_check.txt"
python3 "$src/collect.py" "$data" "$out" timing --numeric
for phase in timing profile; do
  python3 "$src/collect.py" "$data" "$out/general" "$phase" --general
done
python3 "$src/collect.py" "$data" "$out" profile --numeric
python3 "$src/residual.py" "$data" "$out"
python3 "$src/collect.py" "$data" "$out/general" trace --general
python3 "$src/collect.py" "$data" "$out" trace --numeric
python3 "$src/report.py" "$out" --numeric
python3 "$src/numeric_plot.py" "$out" "$out/numeric_priority.svg"
