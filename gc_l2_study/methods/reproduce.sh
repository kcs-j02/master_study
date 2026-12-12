#!/usr/bin/env bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
echo "Results at $work"
python3 "$src/../additional_apps/llm.py" "$work"
g++ -O3 -std=c++17 "$src/test.cpp" -o "$work/test"
"$work/test"
bash "$src/build.sh" "$work"
source "$src/cases.sh"
cd "$work"
bash "$src/run.sh" "$work" "${base[@]}" "${extra[@]}"
bash "$src/profile.sh" "$work"
bash "$src/remaining.sh" "$work"
bash "$src/confirm.sh" "$work"
python3 "$src/report.py"
python3 "$src/figure.py"
