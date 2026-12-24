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
    int2 InputMin;
    int2 InputSize;
    int2 OutputSize;
    char _m3_pad[12];
    uint DebugView;
};

kernel void StretchCS(constant type_Globals& _Globals [[buffer(0)]], texture2d<float> SceneColorTexture [[texture(0)]], texture2d<float> SceneDepthTexture [[texture(1)]], texture2d<float> SceneVelocityTexture [[texture(2)]], texture2d<float, access::write> OutColor [[texture(3)]], sampler BilinearClamp [[sampler(0)]], uint3 gl_GlobalInvocationID [[thread_position_in_grid]])
{
    do
    {
        if (any(gl_GlobalInvocationID.xy >= uint2(_Globals.OutputSize)))
        {
            break;
        }
        uint2 _75 = uint2(SceneColorTexture.get_width(), SceneColorTexture.get_height());
        float2 _83 = float2(_Globals.InputMin);
        float2 _93 = fast::clamp(_83 + (((float2(gl_GlobalInvocationID.xy) + float2(0.5)) / float2(_Globals.OutputSize)) * float2(_Globals.InputSize)), _83 + float2(0.5), float2(_Globals.InputMin + _Globals.InputSize) - float2(0.5));
        float3 _99 = SceneColorTexture.sample(BilinearClamp, (_93 / float2(float(_75.x), float(_75.y))), level(0.0)).xyz;
        int3 _107 = int3(int2(_93), 0);
        float3 _159;
        if (_Globals.DebugView == 1u)
        {
            _159 = float3(sqrt(SceneDepthTexture.read(uint2(_107.xy), 0).x));
        }
        else
        {
            float3 _158;
            if (_Globals.DebugView == 2u)
            {
                int2 _124 = _107.xy;
                float2 _130 = ((SceneVelocityTexture.read(uint2(_124), 0).xy * 4.008016109466552734375) - float2(2.0039775371551513671875)).xy;
                _158 = float3(abs(((_130 * abs(_130)) * 0.5).xy) * 10.0, 0.0) * float(SceneVelocityTexture.read(uint2(_124), 0).x > 0.0);
            }
            else
            {
                float3 _157;
                if (_Globals.DebugView == 3u)
                {
                    _157 = float3(float(int(SceneVelocityTexture.read(uint2(_107.xy), 0).x > 0.0)));
                }
                else
                {
                    _157 = precise::min(select(_99, float3(0.0), as_type<uint3>(_99) >= uint3(2139095040u)), float3(64000.0));
                }
                _158 = _157;
            }
            _159 = _158;
        }
        OutColor.write(spvIdentity(float4(_159, 1.0)), uint2(gl_GlobalInvocationID.xy));
        break;
    } while(false);
}

