#!/bin/bash
# Checks the plugin's C++ against the engine's headers, without Unreal. Reads the flags of the game's last build; writes only into ./check
D="$(cd "$(dirname "$0")" && pwd)"; mkdir -p "$D/check"; ENGINE="/Users/Shared/Epic Games/UE_5.9/Engine/Source"
RSP="${1:-$D/../../game/Intermediate/Build/Mac/arm64/UnrealEditor/Development/CityDrive/CityWeather.cpp.o.rsp}"
for f in MacScaler CityUpscale; do
 python3 -I - "$RSP" "$D" $f <<'P'
import sys,re
rsp,d,f=sys.argv[1:]; out=[]
for l in open(rsp).read().split("\n"):
    if re.match(r'"?/.*CityWeather\.cpp"$',l) or l.startswith(("-MD","-o ","-c")): continue
    if "CityDrive/Definitions.CityDrive.h" in l: continue
    if l.strip(): out.append(l)
e="/Users/Shared/Epic Games/UE_5.9/Engine/Source/"
out+=['-I"Runtime/Apple/MetalRHI/Public"','-isystem"ThirdParty/MetalCPP"','-DUE_PLUGIN_NAME=\\"CityUpscale\\"','-DUE_MODULE_NAME=\\"CityUpscale\\"','-Wunguarded-availability-new','-fsyntax-only']
out+=[f'"{d}/CityUpscale/Source/CityUpscale/Private/{f}.cpp"']
open(f"{d}/check/{f}.rsp","w").write("\n".join(out))
P
 (cd "$ENGINE" && nice -n 10 xcrun clang++ @"$D/check/$f.rsp") > "$D/check/$f.txt" 2>&1 && echo "$f: clean, $(grep -c 'warning:' "$D/check/$f.txt") warnings" || { echo "$f: $(grep -c 'error:' "$D/check/$f.txt") errors"; grep -E "error:" "$D/check/$f.txt" | head -20; }
done
