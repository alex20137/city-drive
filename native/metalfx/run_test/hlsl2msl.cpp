// Turns the plugin's real shader file into Metal source with the engine's own ShaderConductor. Common.ush is replaced by the needed lines, taken from the engine's file at build time.
#include <functional>
#include <cstdint>
#include "ShaderConductor/ShaderConductor.hpp"
#include <fstream>
#include <iostream>
#include <sstream>
using namespace ShaderConductor;
int main(int c, char** v) { // usf shim outdir
  auto rd = [](const char* p) { std::stringstream s; s << std::ifstream(p).rdbuf(); return s.str(); }; std::string s = rd(v[1]), shim = rd(v[2]), inc = "#include \"/Engine/Private/Common.ush\""; size_t at = s.find(inc); if (at == std::string::npos) return 2; s.replace(at, inc.size(), shim); s += rd(v[4]);
  int bad = 0; for (const char* e : {"PrepareCS", "SharpenCS", "StretchCS", "FakeVelocityCS"}) { Compiler::SourceDesc d{s.c_str(), "CityUpscale.usf", e, ShaderStage::ComputeShader, nullptr, 0, nullptr}; Compiler::Options o; o.shaderModel = {6, 2}; o.removeUnusedGlobals = false; const char* a[] = {"-HV", "2021"}; o.numDXCArgs = 2; o.DXCArgs = a;
    Compiler::TargetDesc t{}; t.language = ShadingLanguage::Msl_macOS; t.version = "30000"; auto r = Compiler::Compile(d, o, t); if (r.hasError) { std::cout << e << " FAILS: " << std::string((const char*)r.errorWarningMsg.Data(), r.errorWarningMsg.Size()) << "\n"; bad = 1; continue; } std::ofstream(std::string(v[3]) + "/" + e + ".metal") << std::string((const char*)r.target.Data(), r.target.Size()); }
  return bad; }
