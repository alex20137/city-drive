#!/bin/bash
# run.sh [folder for the results]: builds the building rules with every warning on and compares them with the prototype (tools/kit/prototype), piece by piece, for two areas.
set -e
H=$(cd "$(dirname "$0")" && pwd); O=${1:-$(mktemp -d)}; mkdir -p "$O"; F="-std=c++20 -O2 -fno-exceptions -fno-rtti -Wall -Wextra -Wshadow -Wconversion -Werror"
cd "$H/.."; clang++ $F Buildings.cpp tests/compare.cpp -o "$O/compare"; clang++ $F Buildings.cpp tests/street.cpp -o "$O/street"
for a in bucuresti milano; do for k in town golden; do gunzip -c "$H/areas/${a}_$k.txt.gz" > "$O/${a}_$k.txt"; done; echo "== $a"; "$O/compare" "$O/${a}_town.txt" "$O/${a}_golden.txt"; done
