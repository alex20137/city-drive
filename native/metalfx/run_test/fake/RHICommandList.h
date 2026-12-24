#pragma once
#include "RHI.h"
enum class EImmediateFlushType { DispatchToRHIThread };
struct FRHICommandListImmediate { std::function<void()> flush; void ImmediateFlush(EImmediateFlushType) { if (flush) flush(); } template <class F> void EnqueueLambda(const TCHAR*, F&& f) { f(*this); } };
