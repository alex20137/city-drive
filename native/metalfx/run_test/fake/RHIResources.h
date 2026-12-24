#pragma once
#include "CoreMinimal.h"
inline std::atomic<int> gLiveTextures{0};
struct FRHITexture { void* native; std::atomic<int> n{0}; void (*drop)(void*); FRHITexture(void* t, void (*d)(void*)) : native(t), drop(d) { gLiveTextures++; } void AddRef() { n++; } void Release() { if (--n == 0) { drop(native); gLiveTextures--; delete this; } } void* GetNativeResource() { return native; } };
