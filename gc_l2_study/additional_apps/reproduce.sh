#!/usr/bin/env bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
work=${1:-$(mktemp -d)}
mkdir -p "$work"
work=$(cd "$work" && pwd)
echo "Work directory $work"
python3 "$src/../public_apps/fetch.py" "$work"
python3 "$src/../public_apps/prepare.py" "$work"
python3 "$src/fetch.py" "$work"
python3 "$src/teapot.py" "$work"
python3 "$src/llm.py" "$work"
bash "$src/build.sh" "$work"
g++ -std=c++17 "$src/../joint/valid.cpp" -I/usr/local/cuda/include -L/usr/local/cuda/lib64/stubs -lcuda -o "$work/valid"
mkdir "$work/results"
cd "$work/results"
"$work/valid" > valid.csv
bash "$src/run.sh" "$work" box texture teapot llm{64,128,192,255}_{256,512,1024}
MODE=profile bash "$src/run.sh" "$work" box texture teapot llm{192,255,128,64}_{1024,512,256}
for d in counters2 counters3; do
    MODE=profile DEST=$d POLICIES="joint5 shared5" bash "$src/run.sh" "$work" box texture teapot
done
MODE=profile DEST=counters2 POLICIES="joint2 shared2" bash "$src/run.sh" "$work" llm{192,255,128}_{1024,512}
MODE=profile DEST=counters3 bash "$src/run.sh" "$work" llm{192,255,128}_{1024,512}
bash "$src/controls.sh" "$work"
python3 "$src/report.py"
python3 "$src/figure.py"
