#!/usr/bin/env bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
root=$1
bash "$src/run.sh" "$root" opt{128,192,255}_{256,512,1024}
SM_CONTROLS=1 bash "$src/run.sh" "$root" llm{192,255}_1024 opt{192,255}_1024
MODE=profile bash "$src/run.sh" "$root" opt{192,255,128}_1024
SM_CONTROLS=1 MODE=profile DEST=counters4 POLICIES="whole one sm24 sm40 sm58 sm72 sm88 sm104" bash "$src/run.sh" "$root" llm192_1024
MODE=profile bash "$src/run.sh" "$root" opt{128,192,255}_{256,512}
SM_CONTROLS=1 bash "$src/run.sh" "$root" opt255_512
MODE=profile DEST=counters2 POLICIES="joint2 shared2" bash "$src/run.sh" "$root" opt255_512 opt192_1024
MODE=profile DEST=counters3 bash "$src/run.sh" "$root" opt255_512 opt192_1024
