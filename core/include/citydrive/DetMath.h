// Small deterministic maths layer and geometry helpers. See DetMath.cpp for why this exists.
#pragma once

#include <cmath>
#include <cstdint>

// Fused multiply-add and fast-math would change results from one build to the next.
// Put CITYDRIVE_FP_STRICT at file scope, after the includes, in every .cpp that does sim maths.
#if defined(__FAST_MATH__)
#error "citydrive must not be built with -ffast-math. In Unreal set FPSemantics = FPSemanticsMode.Precise."
#endif
#if defined(_MSC_VER) && !defined(__clang__)
#define CITYDRIVE_FP_STRICT __pragma(float_control(precise, on)) __pragma(fp_contract(off))
#elif defined(__clang__)
#define CITYDRIVE_FP_STRICT _Pragma("clang fp contract(off)")
#else
#define CITYDRIVE_FP_STRICT  // GCC: build with -ffp-contract=off
#endif

CITYDRIVE_FP_STRICT

namespace citydrive {
namespace dm {

constexpr double kPi = 3.14159265358979311600e+00;
constexpr double kTau = kPi * 2;

double sin(double x);
double cos(double x);
double tan(double x);
double atan2(double y, double x);

inline double abs(double x) { return std::fabs(x); }
inline double sqrt(double x) { return std::sqrt(x); }  // correctly rounded on every IEEE platform
inline double floor(double x) { return std::floor(x); }
inline double ceil(double x) { return std::ceil(x); }
inline double mn(double a, double b) { return b < a ? b : a; }  // not "min"/"max": some platform headers define those as macros
inline double mx(double a, double b) { return b > a ? b : a; }
inline double clamp(double v, double a, double b) { return v < a ? a : v > b ? b : v; }
inline double sign(double x) { return x > 0 ? 1.0 : x < 0 ? -1.0 : x; }
inline double sq(double x) { return x * x; }

// Rounds halves up, like the prototype.
inline double round(double x) {
  const double f = std::floor(x);
  return x - f >= 0.5 ? f + 1.0 : f;
}

// Scaled, compensated two-argument hypotenuse. Same algorithm, and so the same bits, as the
// JavaScript engine the prototype runs on.
inline double hypot(double x, double y) {
  const double a = std::fabs(x), b = std::fabs(y), m = a > b ? a : b;
  if (!(m > 0)) return m == 0 ? 0.0 : a + b;
  double sum = 0, comp = 0;
  { const double n = a / m, s = n * n - comp, p = sum + s; comp = (p - sum) - s; sum = p; }
  { const double n = b / m, s = n * n - comp, p = sum + s; comp = (p - sum) - s; sum = p; }
  return std::sqrt(sum) * m;
}

// x to the fourth power, rounded once from a double-double product.
double pow4(double x);

// Wraps an angle into [-pi, pi).
inline double wrap(double a) {
  a = a + kPi;
  if (a >= kTau) a = a < 2 * kTau ? a - kTau : std::fmod(a, kTau);
  else if (a <= -kTau) a = std::fmod(a, kTau);
  return (a < 0 ? a + kTau : a) - kPi;
}

}  // namespace dm

// 32-bit integer generator, one per simulation: the same seed always gives the same street.
class Rng {
 public:
  explicit Rng(uint32_t seed = 7) : s_(seed) {}
  double next() {
    s_ += 0x6D2B79F5u;
    uint32_t t = (s_ ^ (s_ >> 15)) * (1u | s_);
    t = (t + (t ^ (t >> 7)) * (61u | t)) ^ t;
    return static_cast<double>(t ^ (t >> 14)) / 4294967296.0;
  }
  uint32_t state() const { return s_; }

 private:
  uint32_t s_;
};

}  // namespace citydrive
