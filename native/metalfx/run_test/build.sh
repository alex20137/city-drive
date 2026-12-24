#!/bin/bash
# Test of the plugin's own scaler code and shaders without Unreal. Builds ./run_test and ./msl; $1 = plugin folder (default ../CityUpscale), $2 = suffix
cd "$(dirname "$0")"; P="${1:-../CityUpscale}"; X="$2"
bash shaders.sh "$P/Shaders/Private/CityUpscale.usf" "msl$X" || exit 1
I="-Ifake -I$P/Source/CityUpscale/Private -mmacosx-version-min=14.0 -std=c++20 -O2 -Wno-format-security"
nice -n 10 clang++ $I -x objective-c++ -c "$P/Source/CityUpscale/Private/MacScaler.cpp" -o scaler$X.o && nice -n 10 clang++ $I -mmacosx-version-min=27.0 -fobjc-arc -Wall -Wno-unused-function -c run_test.mm -o run$X.o && clang++ -mmacosx-version-min=27.0 scaler$X.o run$X.o -o run_test$X -framework Foundation -framework Metal -framework MetalFX -framework CoreGraphics -framework CoreText -framework ImageIO && echo built run_test$X
