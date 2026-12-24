#pragma clang diagnostic ignored "-Wmissing-prototypes"

#include <metal_stdlib>
#include <simd/simd.h>

using namespace metal;

// Identity function as workaround for bug in Metal compiler
template<typename T>
T spvIdentity(T x)
{
    return x;
}

struct type_Globals
{
    char _m0_pad[16];
    int2 OutputSize;
    char _m1_pad[4];
    float Sharpness;
};

kernel void SharpenCS(constant type_Globals& _Globals [[buffer(0)]], texture2d<float, access::write> OutColor [[texture(0)]], texture2d<float> UpscaledTexture [[texture(1)]], uint3 gl_GlobalInvocationID [[thread_position_in_grid]])
{
    do
    {
        if (any(gl_GlobalInvocationID.xy >= uint2(_Globals.OutputSize)))
        {
            break;
        }
        int2 _60 = int2(gl_GlobalInvocationID.xy);
        int2 _61 = _Globals.OutputSize - int2(1);
        float3 _70 = precise::max(UpscaledTexture.read(uint2(int3(clamp(_60, int2(0), _61), 0).xy), 0).xyz, float3(0.0));
        float3 _72 = _70 / (float3(1.0) + _70);
        float3 _82 = precise::max(UpscaledTexture.read(uint2(int3(clamp(_60 + int2(0, -1), int2(0), _61), 0).xy), 0).xyz, float3(0.0));
        float3 _84 = _82 / (float3(1.0) + _82);
        float3 _94 = precise::max(UpscaledTexture.read(uint2(int3(clamp(_60 + int2(0, 1), int2(0), _61), 0).xy), 0).xyz, float3(0.0));
        float3 _96 = _94 / (float3(1.0) + _94);
        float3 _106 = precise::max(UpscaledTexture.read(uint2(int3(clamp(_60 + int2(-1, 0), int2(0), _61), 0).xy), 0).xyz, float3(0.0));
        float3 _108 = _106 / (float3(1.0) + _106);
        float3 _118 = precise::max(UpscaledTexture.read(uint2(int3(clamp(_60 + int2(1, 0), int2(0), _61), 0).xy), 0).xyz, float3(0.0));
        float3 _120 = _118 / (float3(1.0) + _118);
        float3 _124 = precise::min(_72, precise::min(precise::min(_84, _96), precise::min(_108, _120)));
        float3 _128 = precise::max(_72, precise::max(precise::max(_84, _96), precise::max(_108, _120)));
        float3 _130 = (_128 - _124) * 0.100000001490116119384765625;
        float3 _144 = fast::clamp(_72 + ((_72 - ((((_84 + _96) + _108) + _120) * 0.25)) * _Globals.Sharpness), precise::max(_124 - _130, float3(0.0)), precise::min(_128 + _130, float3(0.99989998340606689453125)));
        OutColor.write(spvIdentity(float4(_144 / (float3(1.0) - _144), 1.0)), uint2(gl_GlobalInvocationID.xy));
        break;
    } while(false);
}

