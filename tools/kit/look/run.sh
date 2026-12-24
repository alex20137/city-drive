#!/bin/bash
# run.sh <job> ...: pictures one after the other within one hold of the lock; job "pictures" makes the pictures behind the glass
D=${KIT_WORK:?folder with out, tex and look}; H=$(cd "$(dirname "$0")/.." && pwd); B=/Applications/Blender.app/Contents/MacOS/Blender
for j in "$@"; do
  if [ $j = pictures ]; then $B -b -t 4 -P "$H"/kit_pictures.py -- $D/tex > $D/look/pictures.log 2>&1
  else $B -b -t 4 -P "$H"/kit_scene.py -- "$(cat $D/look/$j.json)" > $D/look/$j.log 2>&1; fi
  grep -hE "PICTURE|Error|line [0-9]|without a mesh" $D/look/$j.log | tail -6
done
