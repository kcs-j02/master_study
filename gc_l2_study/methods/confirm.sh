#!/usr/bin/env bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
for i in 2 3;do
    PROFILE="prof$i" METHODS="proposed off" bash "$src/run.sh" "$1" llm401_1024 opt255_512
done
for i in 1 2 3;do
    PROFILE="prof$i" METHODS="bounded" bash "$src/run.sh" "$1" llm401_1024 opt255_512
done
