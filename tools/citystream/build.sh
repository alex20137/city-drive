#!/bin/bash
# build.sh <folder for the results> [folder of citygen]: builds make_tiles and plan_view. The polygon library (Clipper2) is compiled from the engine's own folder.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$1; GEN=${2:-$HERE/../../core/citygen}; CLIP="${UE_ENGINE:-/Users/Shared/Epic Games/UE_5.9/Engine}/Plugins/Runtime/GeometryProcessing/Source/GeometryAlgorithms/Private"; CORE=$HERE/../../core; [ -d "$CORE" ] || CORE=$HERE/../core
mkdir -p "$OUT"; rm -f "$OUT/Buildings.o" "$OUT/make_tiles.o" "$OUT/CityStream.o"; F="-std=c++20 -O2"
for n in engine offset; do [ -f "$OUT/clipper_$n.o" ] || clang++ $F -w -I"$HERE/shim" -I"$CLIP" -c "$CLIP/ThirdParty/clipper/clipper.$n.cpp" -o "$OUT/clipper_$n.o"; done
clang++ $F -w -I"$GEN" -c "$GEN/Buildings.cpp" -o "$OUT/Buildings.o" &
clang++ $F -Wall -Wextra -Wno-deprecated-declarations -Wno-unused-parameter -isystem "$HERE/shim" -isystem "$CLIP" -I"$CORE/include" -I"$GEN" -c "$HERE/make_tiles.cpp" -o "$OUT/make_tiles.o" &
clang++ $F -Wall -Wextra -Wshadow -Wconversion -Werror -fno-exceptions -fno-rtti -I"$CORE/include" -c "$CORE/src/CityStream.cpp" -o "$OUT/CityStream.o" &
wait
clang++ "$OUT/make_tiles.o" "$OUT/Buildings.o" "$OUT/clipper_engine.o" "$OUT/clipper_offset.o" -lz -o "$OUT/make_tiles"
clang++ $F -w -I"$CORE/include" "$HERE/plan_view.cpp" "$OUT/CityStream.o" -lz -o "$OUT/plan_view"
