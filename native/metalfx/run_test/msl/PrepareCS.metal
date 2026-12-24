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
    int2 InputMin;
    int2 InputSize;
    char _m2_pad[8];
    float PreExposure;
    char _m3_pad[4];
    uint ClosestDepth;
};

kernel void PrepareCS(constant type_ConstantBuffer_FView& View [[buffer(0)]], constant type_Globals& _Globals [[buffer(1)]], texture2d<float> SceneColorTexture [[texture(0)]], texture2d<float> SceneDepthTexture [[texture(1)]], texture2d<float> SceneVelocityTexture [[texture(2)]], texture2d<float> EyeAdaptationTex [[texture(3)]], texture2d<float, access::write> OutColor [[texture(4)]], texture2d<float, access::write> OutDepth [[texture(5)]], texture2d<float, access::write> OutMotion [[texture(6)]], texture2d<float, access::write> OutExposure [[texture(7)]], uint3 gl_GlobalInvocationID [[thread_position_in_grid]])
{
    do
    {
        if (any(gl_GlobalInvocationID.xy >= uint2(_Globals.InputSize)))
        {
            break;
        }
        int2 _90 = _Globals.InputMin + int2(gl_GlobalInvocationID.xy);
        int2 _94 = int3(_90, 0).xy;
        float4 _96 = SceneDepthTexture.read(uint2(_94), 0);
        float _97 = _96.x;
        float3 _100 = SceneColorTexture.read(uint2(_94), 0).xyz;
        OutColor.write(spvIdentity(float4(precise::min(select(_100, float3(0.0), as_type<uint3>(_100) >= uint3(2139095040u)), float3(64000.0)), 1.0)), uint2(gl_GlobalInvocationID.xy));
        OutDepth.write(spvIdentity(float4(_97)), uint2(gl_GlobalInvocationID.xy));
        float _149;
        int2 _150;
        if (_Globals.ClosestDepth != 0u)
        {
            float _117;
            int2 _120;
            int _122;
            _117 = _97;
            _120 = _90;
            _122 = -1;
            float _118;
            int2 _121;
            for (; _122 <= 1; _117 = _118, _120 = _121, _122++)
            {
                _118 = _117;
                _121 = _120;
                for (int _130 = -1; _130 <= 1; )
                {
                    int2 _135 = int2(_130, _122);
                    int2 _139 = clamp(_90 + _135, _Globals.InputMin, (_Globals.InputMin + _Globals.InputSize) - int2(1));
                    float4 _145 = SceneDepthTexture.read(uint2(int3(_139, 0).xy), 0);
                    float _146 = _145.x;
                    bool _147 = _146 > _118;
                    _118 = _147 ? _146 : _118;
                    _130++;
                    _121 = select(_121, _139, bool2(_147));
                    continue;
                }
            }
            _149 = _117;
            _150 = _120;
        }
        else
        {
            _149 = _97;
            _150 = _90;
        }
        float2 _154 = float2(_Globals.InputSize);
        float2 _155 = (float2(_150 - _Globals.InputMin) + float2(0.5)) / _154;
        float _158 = (_155.x * 2.0) - 1.0;
        float _161 = 1.0 - (_155.y * 2.0);
        float4 _168 = SceneVelocityTexture.read(uint2(int3(_150, 0).xy), 0);
        float2 _191;
        if (_168.x > 0.0)
        {
            float2 _177 = ((_168.xy * 4.008016109466552734375) - float2(2.0039775371551513671875)).xy;
            _191 = ((_177 * abs(_177)) * 0.5).xy;
        }
        else
        {
            float4 _185 = View.ClipToPrevClip * float4(_158, _161, _149, 1.0);
            _191 = float2(_158, _161) - (_185.xy / float2(_185.w));
        }
        OutMotion.write(spvIdentity(((float2(-0.5, 0.5) * _191) * _154).xyyy), uint2(gl_GlobalInvocationID.xy));
        if (all(gl_GlobalInvocationID.xy == uint2(0u)))
        {
            OutExposure.write(spvIdentity(float4(fast::clamp(EyeAdaptationTex.read(uint2(int2(0)), 0).x / precise::max(_Globals.PreExposure, 9.9999996826552253889678874634872e-21), 0.015625, 64.0))), uint2(uint2(0u)));
        }
        break;
    } while(false);
}

