// Deterministic maths for the simulation.
//
// The platform maths library gives slightly different last bits on every platform, which
// would make the same seed play out differently on two machines. sin, cos, tan and atan2 are
// therefore computed here with plain IEEE double arithmetic, so results are bit-identical
// wherever the compiler does not reorder or fuse floating point operations.
//
// sin, cos, tan, atan and atan2 are derived from FDLIBM, whose notice follows:
// ====================================================
// Copyright (C) 1993 by Sun Microsystems, Inc. All rights reserved.
//
// Developed at SunSoft, a Sun Microsystems, Inc. business.
// Permission to use, copy, modify, and distribute this
// software is freely granted, provided that this notice
// is preserved.
// ====================================================
#include "citydrive/DetMath.h"

#include <cstdint>
#include <cstring>

#if defined(CITYDRIVE_MATCH_NODE_ARM64)
// Test build only. On Apple silicon the JavaScript engine's own copy of these functions was compiled
// with fused multiply-add, which changes about 1 result in 200 by one unit in the last place. Doing
// the same here lets the parity test compare against the untouched prototype bit for bit.
_Pragma("clang fp contract(on)")
#else
CITYDRIVE_FP_STRICT
#endif

namespace citydrive {
namespace dm {
namespace {

inline uint64_t bits(double x) { uint64_t u; std::memcpy(&u, &x, 8); return u; }
inline double fromBits(uint64_t u) { double x; std::memcpy(&x, &u, 8); return x; }
inline int32_t hi(double x) { return static_cast<int32_t>(bits(x) >> 32); }
inline uint32_t lo(double x) { return static_cast<uint32_t>(bits(x)); }

double kSin(double x, double y, int iy) {
  constexpr double S1 = -1.66666666666666324348e-01, S2 = 8.33333333332248946124e-03, S3 = -1.98412698298579493134e-04,
                   S4 = 2.75573137070700676789e-06, S5 = -2.50507602534068634195e-08, S6 = 1.58969099521155010221e-10;
  if ((hi(x) & 0x7fffffff) < 0x3e400000) return x;
  const double z = x * x, v = z * x, r = S2 + z * (S3 + z * (S4 + z * (S5 + z * S6)));
  if (iy == 0) return x + v * (S1 + z * r);
  return x - ((z * (0.5 * y - v * r) - y) - v * S1);
}

double kCos(double x, double y) {
  constexpr double C1 = 4.16666666666666019037e-02, C2 = -1.38888888888741095749e-03, C3 = 2.48015872894767294178e-05,
                   C4 = -2.75573143513906633035e-07, C5 = 2.08757232129817482790e-09, C6 = -1.13596475577881948265e-11;
  const int32_t ix = hi(x) & 0x7fffffff;
  if (ix < 0x3e400000) return 1.0;
  const double z = x * x, r = z * (C1 + z * (C2 + z * (C3 + z * (C4 + z * (C5 + z * C6)))));
  if (ix < 0x3FD33333) return 1.0 - (0.5 * z - (z * r - x * y));
  const double qx = ix > 0x3fe90000 ? 0.28125 : fromBits(static_cast<uint64_t>(static_cast<uint32_t>(ix - 0x00200000)) << 32);
  const double iz = 0.5 * z - qx, a = 1.0 - qx;
  return a - (iz - (z * r - x * y));
}

double kTan(double x, double y, int iy) {
  static constexpr double T[] = {3.33333333333334091986e-01, 1.33333333333201242699e-01, 5.39682539762260521377e-02, 2.18694882948595424599e-02,
                                 8.86323982359930005737e-03, 3.59207910759131235356e-03, 1.45620945432529025516e-03, 5.88041240820264096874e-04,
                                 2.46463134818469906812e-04, 7.81794442939557092300e-05, 7.14072491382608190305e-05, -1.85586374855275456654e-05,
                                 2.59073051863633712884e-05};
  constexpr double pio4 = 7.85398163397448278999e-01, pio4lo = 3.06161699786838301793e-17;
  const int32_t hx = hi(x), ix = hx & 0x7fffffff;
  if (ix < 0x3e300000) return iy == 1 ? x : -1.0 / x;
  if (ix >= 0x3FE59428) {
    if (hx < 0) { x = -x; y = -y; }
    const double z0 = pio4 - x, w0 = pio4lo - y;
    x = z0 + w0; y = 0.0;
  }
  const double z = x * x;
  double w = z * z;
  double r = T[1] + w * (T[3] + w * (T[5] + w * (T[7] + w * (T[9] + w * T[11]))));
  double v = z * (T[2] + w * (T[4] + w * (T[6] + w * (T[8] + w * (T[10] + w * T[12])))));
  double s = z * x;
  r = y + z * (s * (r + v) + y);
  r += T[0] * s;
  w = x + r;
  if (ix >= 0x3FE59428) {
    v = static_cast<double>(iy);
    return static_cast<double>(1 - ((hx >> 30) & 2)) * (v - 2.0 * (x - (w * w / (w + v) - r)));
  }
  if (iy == 1) return w;
  const double z1 = fromBits(bits(w) & 0xffffffff00000000ull);
  v = r - (z1 - x);
  const double a = -1.0 / w, t = fromBits(bits(a) & 0xffffffff00000000ull);
  s = 1.0 + t * z1;
  return t + a * (s + t * v);
}

// Reduces x to y[0] + y[1] in [-pi/4, pi/4]. Accurate for |x| < about 1.6e6, far beyond any heading.
int remPio2(double x, double* y) {
  constexpr double invpio2 = 6.36619772367581382433e-01, pio2_1 = 1.57079632673412561417e+00, pio2_1t = 6.07710050650619224932e-11,
                   pio2_2 = 6.07710050630396597660e-11, pio2_2t = 2.02226624879595063154e-21, pio2_3 = 2.02226624871116645580e-21,
                   pio2_3t = 8.47842766036889956997e-32;
  const int32_t hx = hi(x), ix = hx & 0x7fffffff;
  if (ix <= 0x3fe921fb) { y[0] = x; y[1] = 0; return 0; }
  if (ix < 0x4002d97c) {
    if (hx > 0) {
      double z = x - pio2_1;
      if (ix != 0x3ff921fb) { y[0] = z - pio2_1t; y[1] = (z - y[0]) - pio2_1t; }
      else { z -= pio2_2; y[0] = z - pio2_2t; y[1] = (z - y[0]) - pio2_2t; }
      return 1;
    }
    double z = x + pio2_1;
    if (ix != 0x3ff921fb) { y[0] = z + pio2_1t; y[1] = (z - y[0]) + pio2_1t; }
    else { z += pio2_2; y[0] = z + pio2_2t; y[1] = (z - y[0]) + pio2_2t; }
    return -1;
  }
  double t = hx < 0 ? -x : x;
  if (!(t < 1.6e6)) { y[0] = 0; y[1] = 0; return 0; }
  const int n = static_cast<int>(t * invpio2 + 0.5);
  const double fn = static_cast<double>(n);
  double r = t - fn * pio2_1, w = fn * pio2_1t;
  const int j = ix >> 20;
  y[0] = r - w;
  int i = j - ((hi(y[0]) >> 20) & 0x7ff);
  if (i > 16) {
    t = r; w = fn * pio2_2; r = t - w; w = fn * pio2_2t - ((t - r) - w); y[0] = r - w;
    i = j - ((hi(y[0]) >> 20) & 0x7ff);
    if (i > 49) { t = r; w = fn * pio2_3; r = t - w; w = fn * pio2_3t - ((t - r) - w); y[0] = r - w; }
  }
  y[1] = (r - y[0]) - w;
  if (hx < 0) { y[0] = -y[0]; y[1] = -y[1]; return -n; }
  return n;
}

double atanImpl(double x) {
  static constexpr double hiT[] = {4.63647609000806093515e-01, 7.85398163397448278999e-01, 9.82793723247329054082e-01, 1.57079632679489655800e+00};
  static constexpr double loT[] = {2.26987774529616870924e-17, 3.06161699786838301793e-17, 1.39033110312309984516e-17, 6.12323399573676603587e-17};
  static constexpr double aT[] = {3.33333333333329318027e-01, -1.99999999998764832476e-01, 1.42857142725034663711e-01, -1.11111104054623557880e-01,
                                  9.09088713343650656196e-02, -7.69187620504482999495e-02, 6.66107313738753120669e-02, -5.83357013379057348645e-02,
                                  4.97687799461593236017e-02, -3.65315727442169155270e-02, 1.62858201153657823623e-02};
  const int32_t hx = hi(x), ix = hx & 0x7fffffff;
  if (ix >= 0x44100000) return hx > 0 ? hiT[3] + loT[3] : -hiT[3] - loT[3];
  int id = -1;
  if (ix < 0x3fdc0000) {
    if (ix < 0x3e200000) return x;
  } else {
    x = hx < 0 ? -x : x;
    if (ix < 0x3ff30000) {
      if (ix < 0x3fe60000) { id = 0; x = (2.0 * x - 1.0) / (2.0 + x); }
      else { id = 1; x = (x - 1.0) / (x + 1.0); }
    } else {
      if (ix < 0x40038000) { id = 2; x = (x - 1.5) / (1.0 + 1.5 * x); }
      else { id = 3; x = -1.0 / x; }
    }
  }
  const double z = x * x, w = z * z;
  const double s1 = z * (aT[0] + w * (aT[2] + w * (aT[4] + w * (aT[6] + w * (aT[8] + w * aT[10])))));
  const double s2 = w * (aT[1] + w * (aT[3] + w * (aT[5] + w * (aT[7] + w * aT[9]))));
  if (id < 0) return x - x * (s1 + s2);
  const double r = hiT[id] - ((x * (s1 + s2) - loT[id]) - x);
  return hx < 0 ? -r : r;
}

}  // namespace

double sin(double x) {
  double y[2];
  if ((hi(x) & 0x7fffffff) <= 0x3fe921fb) return kSin(x, 0.0, 0);
  switch (remPio2(x, y) & 3) {
    case 0: return kSin(y[0], y[1], 1);
    case 1: return kCos(y[0], y[1]);
    case 2: return -kSin(y[0], y[1], 1);
    default: return -kCos(y[0], y[1]);
  }
}

double cos(double x) {
  double y[2];
  if ((hi(x) & 0x7fffffff) <= 0x3fe921fb) return kCos(x, 0.0);
  switch (remPio2(x, y) & 3) {
    case 0: return kCos(y[0], y[1]);
    case 1: return -kSin(y[0], y[1], 1);
    case 2: return -kCos(y[0], y[1]);
    default: return kSin(y[0], y[1], 1);
  }
}

double tan(double x) {
  double y[2];
  if ((hi(x) & 0x7fffffff) <= 0x3fe921fb) return kTan(x, 0.0, 1);
  const int n = remPio2(x, y);
  return kTan(y[0], y[1], 1 - ((n & 1) << 1));
}

double atan2(double y, double x) {
  constexpr double tiny = 1.0e-300, pi_o_4 = 7.8539816339744827900E-01, pi_o_2 = 1.5707963267948965580E+00, pi = 3.1415926535897931160E+00,
                   pi_lo = 1.2246467991473531772E-16;
  if (x != x || y != y) return x + y;
  const int32_t hx = hi(x), hy = hi(y), ix = hx & 0x7fffffff, iy = hy & 0x7fffffff;
  const uint32_t lx = lo(x), ly = lo(y);
  if (x == 1.0) return atanImpl(y);
  const int m = ((hy >> 31) & 1) | ((hx >> 30) & 2);
  if ((static_cast<uint32_t>(iy) | ly) == 0) {
    switch (m) { case 0: case 1: return y; case 2: return pi + tiny; default: return -pi - tiny; }
  }
  if ((static_cast<uint32_t>(ix) | lx) == 0) return hy < 0 ? -pi_o_2 - tiny : pi_o_2 + tiny;
  if (ix == 0x7ff00000) {
    if (iy == 0x7ff00000) {
      switch (m) { case 0: return pi_o_4 + tiny; case 1: return -pi_o_4 - tiny; case 2: return 3.0 * pi_o_4 + tiny; default: return -3.0 * pi_o_4 - tiny; }
    }
    switch (m) { case 0: return 0.0; case 1: return -0.0; case 2: return pi + tiny; default: return -pi - tiny; }
  }
  if (iy == 0x7ff00000) return hy < 0 ? -pi_o_2 - tiny : pi_o_2 + tiny;
  const int k = (iy - ix) >> 20;
  double z;
  int mm = m;
  if (k > 60) { z = pi_o_2 + 0.5 * pi_lo; mm &= 1; }
  else if (hx < 0 && k < -60) z = 0.0;
  else { const double q = y / x; z = atanImpl(q < 0 ? -q : q); }
  switch (mm) {
    case 0: return z;
    case 1: return -z;
    case 2: return pi - (z - pi_lo);
    default: return (z - pi_lo) - pi;
  }
}

double pow4(double x) {
#if defined(CITYDRIVE_MATCH_NODE_ARM64)
  return std::pow(x, 4.0);
#else
  // x^2 = h + l exactly (Dekker split, no fused operations needed), then (h + l)^2 rounded once.
  const auto two = [](double a, double b, double& e) {
    constexpr double split = 134217729.0;
    const double p = a * b, ca = split * a, ah = ca - (ca - a), al = a - ah, cb = split * b, bh = cb - (cb - b), bl = b - bh;
    e = ((ah * bh - p) + ah * bl + al * bh) + al * bl;
    return p;
  };
  double l, e;
  const double h = two(x, x, l), p = two(h, h, e);
  return p + (e + 2.0 * h * l);
#endif
}

}  // namespace dm
}  // namespace citydrive
