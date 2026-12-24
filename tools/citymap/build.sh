#!/bin/bash
# build.sh <out folder>      builds the tools of this folder (only zlib, which is part of the system)
set -e
here="$(cd "$(dirname "$0")" && pwd)"; core="$here/../../core"; out="${1:?out folder}"; mkdir -p "$out"
for t in make_city dump_rules routes; do
  clang++ -std=c++20 -O2 -ffp-contract=off -Wall -Wextra -I"$here" -I"$core/include" "$here/$t.cpp" "$core"/src/*.cpp -lz -o "$out/$t" &
done
wait
for t in make_city dump_rules routes; do test -x "$out/$t"; done
