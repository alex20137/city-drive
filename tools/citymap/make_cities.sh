#!/bin/bash
# make_cities.sh <work folder>      cleans the two squares, makes both city files from OpenStreetMap, checks them, and only then puts
# them where the game reads them: unreal/data/clean/<city>.json and unreal/CityDrive/Content/Data. About half a minute.
set -e
here="$(cd "$(dirname "$0")" && pwd)"; unreal="$here/../.."; work="${1:?work folder}"
bash "$here/build.sh" "$work"
python3 "$here/../clean_data.py" "$work/clean"
for c in bucuresti milano; do
  place=(); if [ $c = bucuresti ]; then place=("$unreal/data/places/piata_romana.json"); fi   # the hand-made ground keeps its own signs
  if [ $c = bucuresti ]; then place+=("$unreal/data/roads_fix.json"); fi   # single roads whose tags contradict the map itself, each with its reason
  "$work/make_city" "$unreal/../data/city/${c}_osm.json" $c "$work/$c.city" "$unreal/data/lanes/${c}_lanes.json" "$unreal/data/lanes/${c}_lanes_onelane.json" "$work/clean/$c.json" ${place[@]+"${place[@]}"}
  "$work/dump_rules" "$work/$c.city" > "$work/rules_$c.txt"
  python3 "$here/check_rules.py" "$work/rules_$c.txt" "$unreal/../data/city/${c}_osm.json"
  "$work/routes" "$work/$c.city" 20 4000 3 1 | tail -1
done
mkdir -p "$unreal/data/clean" "$unreal/CityDrive/Content/Data"
cp "$work"/clean/*.json "$unreal/data/clean/"
cp "$work/clean/bucuresti.json" "$work"/*.city "$unreal/CityDrive/Content/Data/"
