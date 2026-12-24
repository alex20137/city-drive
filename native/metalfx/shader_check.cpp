// Compiles the three entry points of CityUpscale.usf with the engine's own HLSL compiler; Common.ush is replaced by the few things used from it.
#define __EMULATE_UUID 1
#include "dxc/dxcapi.h"
#include <dlfcn.h>
#include <fstream>
#include <iostream>
#include <sstream>
int main(int, char** v) {
  std::stringstream f; f << std::ifstream(v[2]).rdbuf(); std::string s = f.str(), inc = "#include \"/Engine/Private/Common.ush\""; size_t at = s.find(inc); if (at == std::string::npos) return 2;
  s.replace(at, inc.size(), "#define ENCODED_VELOCITY_TYPE float4\nstruct FView { float4x4 ClipToPrevClip; }; ConstantBuffer<FView> View;\nfloat3 DecodeVelocityFromTexture(float4 E) { return E.xyz; }\nfloat3 MakePositiveFinite(float3 X) { return select(asuint(X) < 0x7F800000u, X, 0.0); }");
  auto make = (DxcCreateInstanceProc)dlsym(dlopen(v[1], RTLD_NOW), "DxcCreateInstance"); if (!make) { std::cout << "no compiler\n"; return 1; }
  int bad = 0; for (const wchar_t* e : {L"PrepareCS", L"SharpenCS", L"StretchCS"}) { CComPtr<IDxcCompiler3> c; make(CLSID_DxcCompiler, __uuidof(IDxcCompiler3), (void**)&c); DxcBuffer b{s.data(), s.size(), DXC_CP_UTF8}; const wchar_t* a[] = {L"-E", e, L"-T", L"cs_6_6", L"-HV", L"2021", L"-WX"}; CComPtr<IDxcResult> r; c->Compile(&b, a, 7, nullptr, __uuidof(IDxcResult), (void**)&r); HRESULT h = 1; r->GetStatus(&h); CComPtr<IDxcBlobUtf8> m; r->GetOutput(DXC_OUT_ERRORS, __uuidof(IDxcBlobUtf8), (void**)&m, nullptr); std::wcout << e << (h == 0 ? L" compiles\n" : L" FAILS\n"); if (m && m->GetStringLength()) std::cout << m->GetStringPointer() << "\n"; bad |= h != 0; } return bad; }
