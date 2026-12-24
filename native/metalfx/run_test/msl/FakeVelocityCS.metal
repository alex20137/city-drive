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

struct type_ConstantBuffer_FView
{
    float4x4 ClipToPrevClip;
};

struct type_Globals
{
    char _m0_pad[8];
    int2 InputSize;
};

constant float4 _47 = {};

kernel void FakeVelocityCS(constant type_ConstantBuffer_FView& View [[buffer(0)]], constant type_Globals& _Globals [[buffer(1)]], texture2d<float> SceneDepthTexture [[texture(0)]], texture2d<float> TrueMotion [[texture(1)]], texture2d<float, access::write> OutEncoded [[texture(2)]], uint3 gl_GlobalInvocationID [[thread_position_in_grid]])
{
    do
    {
        if (any(gl_GlobalInvocationID.xy >= uint2(_Globals.InputSize)))
        {
            break;
        }
        float2 _66 = float2(_Globals.InputSize);
        float2 _67 = (float2(gl_GlobalInvocationID.xy) + float2(0.5)) / _66;
        float _70 = (_67.x * 2.0) - 1.0;
        float _73 = 1.0 - (_67.y * 2.0);
        int2 _80 = int3(int(gl_GlobalInvocationID.x), int(gl_GlobalInvocationID.y), 0).xy;
        float4 _87 = View.ClipToPrevClip * float4(_70, _73, SceneDepthTexture.read(uint2(_80), 0).x, 1.0);
        float4 _89 = TrueMotion.read(uint2(_80), 0);
        float4 _121;
        if (all((abs(_89.xy - (float2(_70, _73) - (_87.xy / float2(_87.w)))) * _66) < float2(0.0199999995529651641845703125)))
        {
            _121 = float4(0.0);
        }
        else
        {
            float2 _107 = float3(_89.xy, 0.0).xy;
            float2 _117 = (((float2(int2(sign(_107))) * sqrt(abs(_107))) * 1.41421353816986083984375).xy * 0.2495000064373016357421875) + float2(0.49999237060546875);
            float4 _118 = float4(_117.x, _117.y, _47.z, _47.w);
            _118.z = 1.525902234789100475609302520752e-06;
            _118.w = 1.525902234789100475609302520752e-06;
            _121 = _118;
        }
        OutEncoded.write(spvIdentity(_121), uint2(gl_GlobalInvocationID.xy));
        break;
    } while(false);
}

