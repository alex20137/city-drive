#!/bin/bash
# make_life.sh <work folder>: where cars stand on the pavements and people walk, Content/Data/<city>.life. After make_tiles.sh, and after every change of a map
# (a .life made for another map is refused by the game, and the pavements stay empty). About 25 seconds.
set -e
here="$(cd "$(dirname "$0")" && pwd)"; unreal="$here/../.."; work="${1:?work folder}"; data="$unreal/CityDrive/Content/Data"; core="$unreal/core"; mkdir -p "$work"
clang++ -std=c++20 -O2 -ffp-contract=off -Wall -I"$core/include" -I"$core" -I"$core/src" -I"$here" "$here/make_life.cpp" "$core/citygen/Buildings.cpp" "$core"/src/*.cpp -lz -o "$work/make_life"
"$work/make_life" "$data/bucuresti.city" "$data/bucuresti.tiles" "$work/bucuresti.life" "$unreal/import/furniture.json"
"$work/make_life" "$data/milano.city" "$data/milano.tiles" "$work/milano.life"
mv "$work/bucuresti.life" "$work/milano.life" "$data/"
