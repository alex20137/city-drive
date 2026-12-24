// Stands in for a few engine names, so that the polygon library in the engine's folder (Clipper2, Boost licence) compiles on its own.
#pragma once
#include <climits>
#include <cstdint>
#include <limits>
using int64 = int64_t; using uint64 = uint64_t; using int32 = int32_t; using uint32 = uint32_t; using uint8 = uint8_t;
struct FMath {
  template <class A> static A Min(A a, A b) { return b < a ? b : a; }
  template <class A> static A Max(A a, A b) { return a < b ? b : a; }
};
#ifndef PI
#define PI (3.1415926535897932)
#endif
