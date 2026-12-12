#!/usr/bin/env bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
for i in 1 2 3; do
    m="off proposed cpa heft bounded lpt"
    if [ "$i" = 2 ];then m="lpt bounded heft cpa proposed off"; fi
    PROFILE="prof$i" METHODS="$m" bash "$src/run.sh" "$1" llm501_1024
    PROFILE="prof$i" METHODS="off proposed cpa heft" bash "$src/run.sh" "$1" llm3_1024
done
PROFILE=prof1 METHODS="off proposed" bash "$src/run.sh" "$1" llm301_1024 llm64_1024 llm5_1024 opt192_1024 opt255_512
