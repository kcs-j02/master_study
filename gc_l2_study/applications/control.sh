#!/usr/bin/env bash
set -eu
echo job,trial,method,ms
for job in {wh,tm,tl,mt,mx,lm,qw}_{a,b,c,d,e,f,g,h};do
  "$1/app" "$job" control "$1"
done
