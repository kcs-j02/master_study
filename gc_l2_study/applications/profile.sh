#!/usr/bin/env bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
for s in c e b; do
  PROFILE=prof1 bash "$src/run.sh" "$1" {wh,tm,tl,mx,lm,mt,qw}_"$s"
done
