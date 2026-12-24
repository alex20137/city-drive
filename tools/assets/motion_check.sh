#!/bin/bash
# motion_check.sh <folder>: compiles the formulas of Content/Python/city_motion.py as plain C++ (clang's vector types) and tries them out, without Unreal.
set -e
here="$(cd "$(dirname "$0")" && pwd)"; out="${1:?folder}"; mkdir -p "$out"
python3 - "$here/../../CityDrive/Content/Python/city_motion.py" > "$out/formulas.h" <<'P'
import re, sys
s = open(sys.argv[1]).read(); scope = {}
for name in ("GUST", "WIND", "CLOTH", "WING", "WIRE", "CLOUD", "ROOM", "SIGN", "PUFF"):
    m = re.search(r'^%s = (?:(GUST) \+ )?"""(.*?)"""' % name, s, re.S | re.M); scope[name] = (scope["GUST"] if m.group(1) else "") + m.group(2)
F = dict(WIND=("float3", "float T, float4 Wind, float4 Eye, float3 At, float3 Pos, float3 Local, float Height, float Flex, float Flutter, float Reach"), CLOTH=("float3", "float T, float4 Wind, float4 Eye, float3 At, float3 Pos, float3 Across, float Amount, float Free, float Reach"),
         WING=("float3", "float T, float3 Local, float Rate, float Phase, float Amount"), WIRE=("float3", "float T, float4 Wind, float3 Pos, float4 Tram, float4 TramGoing, float Free"), CLOUD=("float", "float T, float4 Wind, float3 Pos, float4 Sun"),
         ROOM=("float", "float T, float Chance"), SIGN=("float", "float T, float Chance"), PUFF=("float", "float T, float2 Uv, float Seed, float Thick"))
for n, (r, a) in F.items(): print("static %s %s(%s) {%s}\n" % (r, n.lower(), a, re.sub(r"(?<![\w.])(\d+\.\d+)(?!\w)", r"\1f", scope[n]).replace("float2(", "F2(").replace("float3(", "F3(").replace("float4(", "F4(")))
P
sed -i '' -e 's/, F2 /, float2 /g' "$out/formulas.h"
clang++ -std=c++20 -O2 -Wall -Wno-unused-function -I"$out" "$here/motion_check.cpp" -o "$out/motion_check" && "$out/motion_check" "$out"
