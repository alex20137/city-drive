#!/bin/bash
# After check.sh: compiles the two files and links them against the installed engine libraries, to find functions the engine does not export. Nothing is started.
D="$(cd "$(dirname "$0")" && pwd)"; ENGINE="/Users/Shared/Epic Games/UE_5.9/Engine"; cd "$ENGINE/Source"
for f in MacScaler CityUpscale; do grep -v -- "-fsyntax-only" "$D/check/$f.rsp" > "$D/check/$f.o.rsp"; nice -n 10 xcrun clang++ -c @"$D/check/$f.o.rsp" -o "$D/check/$f.o" || exit 1; done
B="$ENGINE/Binaries/Mac"
xcrun clang++ -dynamiclib -arch arm64 -mmacosx-version-min=14.0 -o "$D/check/libCityUpscale-check.dylib" "$D/check/MacScaler.o" "$D/check/CityUpscale.o" "$B"/libUnrealEditor-{Core,CoreUObject,Engine,RHI,RenderCore,Renderer,Projects}.dylib -framework Foundation -weak_framework Metal -weak_framework MetalFX && echo "links; every symbol found"
