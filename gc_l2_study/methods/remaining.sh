#!/usr/bin/env bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
PROFILE=prof1 METHODS="off proposed" bash "$src/run.sh" "$1" llm{128,144,160,192,208,224,255,302,401,402,502}_1024
