#pragma once
#include "RHI.h"
namespace MTL { class CommandQueue; class Device; }
// Runs the callback at once by default; "gThread" sends it to another thread, as Unreal's submission thread does
struct IMetalDynamicRHI { MTL::CommandQueue* q; MTL::Device* d; std::function<void(std::function<void()>)> run; MTL::Device* RHIGetDevice() { return d; } template <class F> void RHIRunOnQueue(F&& f, bool) { auto k = std::make_shared<std::decay_t<F>>(std::move(f)); auto Q = q; if (run) run([k, Q] { (*k)(Q); }); else (*k)(Q); } };
inline IMetalDynamicRHI gRhi; inline IMetalDynamicRHI* GetIMetalDynamicRHI() { return &gRhi; } inline bool IsRHIMetal() { return true; }
