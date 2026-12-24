#!/bin/bash
# make_tiles.sh <work folder> [folder of citygen]
# The picture files of both cities, from the packed maps that unreal/tools/citymap/make_cities.sh has made: Content/Data/<city>.tiles.
# Run it again after every change of a map, of the building rules or of the hand-made square's edge. Under two minutes, four threads, 0.6 GB.
# What the engine needs besides (materials, ground of the square, the plain wall) is made once by Content/Python/make_city_materials.py and import_city_place.py.
set -e
here="$(cd "$(dirname "$0")" && pwd)"; unreal="$here/../.."; work="${1:?work folder}"; data="$unreal/CityDrive/Content/Data"
bash "$here/build.sh" "$work" $2
"$work/make_tiles" "$data/bucuresti.city" bucuresti "$work/bucuresti.tiles" --pieces --facts="$data/bucuresti.facts" --profiles="$data/bucuresti.streets" --fronts="$unreal/data/fronts/bucuresti.txt" --known="$unreal/data/houses_known.txt" --uses="$unreal/data/places/bucuresti.uses" --shops="$unreal/data/shops/bucuresti.txt" --place="$unreal/data/places/piata_romana.json"
"$work/make_tiles" "$data/milano.city" milano "$work/milano.tiles" --pieces --known="$unreal/data/houses_known.txt" --uses="$unreal/data/places/milano.uses" --shops="$unreal/data/shops/milano.txt"
core="$unreal/core"   # every sign against the rules of the core; the few known places are listed in $work/signs_<city>.txt
clang++ -std=c++20 -O2 -ffp-contract=off -I"$core/include" "$unreal/tools/citymap/check_signs.cpp" "$core"/src/{City,CityFile,CityStream,Country,DetMath,Json}.cpp -lz -o "$work/check_signs"
for c in bucuresti milano; do "$work/check_signs" "$data/$c.city" "$work/$c.tiles" "$work/signs_$c.txt" || true; done
mv "$work/bucuresti.tiles" "$work/milano.tiles" "$data/"
