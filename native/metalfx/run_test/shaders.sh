#!/bin/bash
# plugin shader -> Metal source, with the engine's own velocity functions; $1 = shader file, $2 = output folder
cd "$(dirname "$0")"; E="/Users/Shared/Epic Games/UE_5.9/Engine"; L="$E/Binaries/ThirdParty/ShaderConductor/Mac"; mkdir -p "$2"
[ -x ./hlsl2msl ] || clang++ -std=c++20 -O1 hlsl2msl.cpp -o hlsl2msl -I"$E/Source/ThirdParty/ShaderConductor/ShaderConductor/Include" "$L/libShaderConductor.dylib" -Wl,-rpath,"$L" || exit 1
C="$E/Shaders/Private/Common.ush"
{ echo '#define ENCODED_VELOCITY_TYPE float4'; echo '#define VELOCITY_ENCODE_GAMMA 1'; echo '#define VELOCITY_ENCODE_DEPTH 1'; echo '#define TEMPORAL_RESPONSIVENESS_MASK 0x1'; echo '#define VELOCITY_Z_LOW_MASK 0xFFFE'
  echo 'struct FView { float4x4 ClipToPrevClip; }; ConstantBuffer<FView> View;'
  awk '/^ENCODED_VELOCITY_TYPE EncodeVelocityToTexture\(float3 V, uint/{p=1} /^float3 DecodeVelocityFromTexture\(/{p=1} p{print} p&&/^}/{p=0}' "$C"
  awk '/^#define IsAndMakeFinite_Def/{p=1} p{print} /^IsAndMakeFinite_Def\(float4/{exit}' "$C"; } > "$2/shim.hlsl"
./hlsl2msl "$1" "$2/shim.hlsl" "$2" fake_velocity.hlsl
