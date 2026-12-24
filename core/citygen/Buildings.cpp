#include "Buildings.h"
#ifdef __clang__
#pragma STDC FP_CONTRACT OFF   // the same result in every build: no joined multiply-add behind our back
#endif
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <numeric>
#include <string>
#include <unordered_map>
#include <unordered_set>

namespace citygen {
namespace {

// ---------------------------------------------------------------- chance: the Mersenne twister as Python seeds and reads it
uint32_t crc32(const char* s) {
  uint32_t c = ~0u;
  for (; *s; ++s) { c ^= uint8_t(*s); for (int k = 0; k < 8; ++k) c = c >> 1 ^ (0xEDB88320u & (0u - (c & 1))); }
  return ~c;
}
class Dice {
 public:
  Dice(int64_t id, const char* salt) { char t[64]; std::snprintf(t, sizeof t, "%lld/%s", static_cast<long long>(id), salt); start(crc32(t)); }
  Dice(int64_t id, int salt) { char t[64]; std::snprintf(t, sizeof t, "%lld/%d", static_cast<long long>(id), salt); start(crc32(t)); }
  double random() { const uint32_t a = next() >> 5, b = next() >> 6; return (a * 67108864.0 + b) / 9007199254740992.0; }
  double uniform(double a, double b) { return a + (b - a) * random(); }
  int below(int n) { int k = 0; while (n >> k) ++k; uint32_t r; do r = next() >> (32 - k); while (r >= uint32_t(n)); return int(r); }
 private:
  uint32_t m[624]; int at = 624;
  void start(uint32_t key) {
    m[0] = 19650218u;
    for (uint32_t i = 1; i < 624; ++i) m[i] = 1812433253u * (m[i - 1] ^ m[i - 1] >> 30) + i;
    int i = 1;
    for (int k = 624; k; --k) { m[i] = (m[i] ^ (m[i - 1] ^ m[i - 1] >> 30) * 1664525u) + key; if (++i >= 624) { m[0] = m[623]; i = 1; } }
    for (int k = 623; k; --k) { m[i] = (m[i] ^ (m[i - 1] ^ m[i - 1] >> 30) * 1566083941u) - uint32_t(i); if (++i >= 624) { m[0] = m[623]; i = 1; } }
    m[0] = 0x80000000u;
  }
  uint32_t next() {
    if (at >= 624) {
      for (int k = 0; k < 624; ++k) { const uint32_t y = (m[k] & 0x80000000u) | (m[(k + 1) % 624] & 0x7fffffffu); m[k] = m[(k + 397) % 624] ^ y >> 1 ^ (y & 1 ? 0x9908b0dfu : 0u); }
      at = 0;
    }
    uint32_t y = m[at++]; y ^= y >> 11; y ^= y << 7 & 0x9d2c5680u; y ^= y << 15 & 0xefc60000u; return y ^ y >> 18;
  }
};
// A quick, plain hash for everything the prototype left open.
uint32_t mix(uint64_t a, uint32_t b, uint32_t c = 0, uint32_t d = 0) {
  uint64_t h = a * 0x9E3779B97F4A7C15ull ^ (uint64_t(b) << 32 | c) * 0xC2B2AE3D27D4EB4Full ^ d * 0x165667B19E3779F9ull;
  h ^= h >> 31; h *= 0xBF58476D1CE4E5B9ull; h ^= h >> 29; h *= 0x94D049BB133111EBull; return uint32_t(h >> 32);
}
double unit(uint32_t h) { return h / 4294967296.0; }

double length(double x, double y) {                                  // right to the last bit, as Python's hypot() and dist(); std::hypot is not
  const double p = x * x, q = y * y, s = p + q; if (!(s > 0)) return 0;
  const double h = std::sqrt(s), hh = h * h, big = std::max(p, q), rest = (big - s) + std::min(p, q);
  return h + ((s - hh) - std::fma(h, h, -hh) + rest + std::fma(x, x, -p) + std::fma(y, y, -q)) / (2 * h);
}
double dist(V2 a, V2 b) { return length(a.x - b.x, a.y - b.y); }
int roundEven(double v) { return int(std::nearbyint(v)); }        // ties to even, as Python
double sum(const std::vector<double>& v) {                          // compensated, as Python's sum() since 3.12
  double s = 0, c = 0;
  for (double x : v) { const double t = s + x; c += std::fabs(s) >= std::fabs(x) ? (s - t) + x : (x - t) + s; s = t; }
  return s + c;
}
bool inside(const std::vector<V2>& p, double x, double y) {
  bool c = false; size_t j = p.size() - 1;
  for (size_t i = 0; i < p.size(); j = i++)
    if ((p[i].y > y) != (p[j].y > y) && x < (p[j].x - p[i].x) * (y - p[i].y) / (p[j].y - p[i].y) + p[i].x) c = !c;
  return c;
}
double turn(V2 p, V2 q, V2 r) { return (q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x); }
bool cross(V2 a, V2 b, V2 c, V2 d) { return turn(a, b, c) * turn(a, b, d) < 0 && turn(c, d, a) * turn(c, d, b) < 0; }

// ---------------------------------------------------------------- the style table
struct Choice { Part part; double weight; };
struct Rule {
  const char* name; double h, g, bay, m; Choice cell[2]; int cells; Part deep; double deepShare; Choice balc[2]; int balcs; double pb;
  Part top[2]; int tops; enum Kind : uint8_t { Flat, Hip, Tile, Shed } roof; double ac; bool quoin, garden, stair; uint32_t tint[6]; int tints; uint8_t body;
};
constexpr Part none = Part::Count;
using P = Part;
const Rule kRule[] = {
  // Mod Neo Ecl Pan Out New Glass Pub Lib L19 Con Rin Ind Tow
  {"mod", 3.1, 3.9, 3.0, .5, {{P::b_mod_win, .68}, {P::b_mod_ribbon, .32}}, 2, P::b_mod_loggia, .5, {{P::x_balc_solid, .55}, {P::x_balc_plain, .45}}, 2, .22, {P::x_cornice_plain, P::x_parapet}, 2, Rule::Flat, .16, false, false, false, {0xc4baa5, 0xb5ac9b, 0xd1c6ae, 0xa9a59b, 0xc6b195, 0xbcb8ad}, 6, 4},
  {"neo", 3.6, 3.6, 3.0, .6, {{P::b_neo_win, .8}, {P::b_neo_arch, .2}}, 2, none, 0, {{P::x_balc_iron, .5}, {P::x_balc_solid, .5}}, 2, .1, {P::x_eaves, none}, 1, Rule::Hip, .05, false, true, false, {0xd6c6a3, 0xd2b492, 0xc6c0b1, 0xdccfb1, 0xb8b2a5, 0xcbbca3}, 6, 2},
  {"ecl", 4.0, 4.2, 2.5, .7, {{P::b_ecl_win, 1}, {none, 0}}, 1, none, 0, {{P::x_balc_iron, 1}, {none, 0}}, 1, .18, {P::x_cornice_rich, none}, 1, Rule::Hip, .05, true, false, false, {0xd0bd94, 0xc3b08a, 0xd4c4ae, 0xb5ae9d, 0xcca985, 0xaeb0a5}, 6, 3},
  {"pan", 2.75, 3.6, 3.2, .15, {{P::b_pan_win, 1}, {none, 0}}, 1, P::b_pan_loggia, .42, {{none, 0}, {none, 0}}, 0, 0, {P::x_parapet, none}, 1, Rule::Flat, .2, false, false, true, {0xa8a59d, 0xb5ad9c, 0x9a9a96, 0xc2b79d, 0xb3a08c, 0x8f9a9e}, 6, 5},
  {"out", 2.9, 2.9, 3.0, .5, {{P::b_out_win, 1}, {none, 0}}, 1, none, 0, {{P::x_balc_plain, 1}, {none, 0}}, 1, .08, {P::x_eaves, none}, 1, Rule::Hip, .12, false, true, false, {0xd2c6ab, 0xcfae8a, 0xbcb7ab, 0xd8cfb9, 0xb8c0b2, 0xc9a58f}, 6, 1},
  {"new", 2.95, 3.4, 3.1, .4, {{P::x_new_win, 1}, {none, 0}}, 1, P::x_new_balc, .35, {{none, 0}, {none, 0}}, 0, 0, {P::x_parapet, none}, 1, Rule::Flat, .12, false, false, false, {0xddd6c8, 0xc9b89f, 0xe0dcd3, 0xb9a08c, 0xa9adb0, 0xd5c3a0}, 6, 10},
  {"glass", 3.7, 4.6, 3.0, .05, {{P::x_glass, 1}, {none, 0}}, 1, none, 0, {{none, 0}, {none, 0}}, 0, 0, {P::x_parapet, none}, 1, Rule::Flat, 0, false, false, false, {0x5f7078, 0x6f7a80, 0x54656f, 0x7d8486}, 4, 6},
  {"pub", 3.8, 4.0, 3.2, .6, {{P::x_public, 1}, {none, 0}}, 1, none, 0, {{none, 0}, {none, 0}}, 0, 0, {P::x_cornice_plain, P::x_parapet}, 2, Rule::Flat, .06, false, false, false, {0xc6b490, 0xb8b0a0, 0xc9bda6, 0xa99f8d}, 4, 7},
  {"lib", 3.9, 4.6, 2.5, .8, {{P::m_lib_win, .72}, {P::m_lib_balc, .28}}, 2, none, 0, {{P::x_balc_iron, 1}, {none, 0}}, 1, .26, {P::x_cornice_rich, none}, 1, Rule::Tile, .02, true, false, false, {0xc9ad7c, 0xc2a07a, 0xb99b80, 0xcfbd97, 0xa79a84}, 5, 12},
  {"l19", 3.6, 4.3, 2.4, .7, {{P::m_l19_win, 1}, {none, 0}}, 1, none, 0, {{P::x_balc_iron, 1}, {none, 0}}, 1, .13, {P::x_cornice_rich, none}, 1, Rule::Tile, .03, false, false, false, {0xd0ab6c, 0xcf9f68, 0xc98f66, 0xd3bd8f, 0xbfb098, 0xc7a27d}, 6, 11},
  {"con", 3.1, 4.0, 3.2, .4, {{P::m_con_win, 1}, {none, 0}}, 1, P::m_con_loggia, .38, {{none, 0}, {none, 0}}, 0, 0, {P::x_cornice_plain, P::x_parapet}, 2, Rule::Flat, .05, false, false, false, {0x8f6450, 0xa07c61, 0x9c9080, 0xc6baa5, 0xafa799, 0x7a5f52}, 6, 13},
  {"rin", 3.3, 3.6, 2.9, .5, {{P::m_rin_win, 1}, {none, 0}}, 1, none, 0, {{none, 0}, {none, 0}}, 0, 0, {P::x_eaves, none}, 1, Rule::Tile, .03, false, false, false, {0xd3a867, 0xc99a63, 0xcfb285, 0xbb8f68, 0xc7b59a}, 5, 14},
  {"ind", 4.5, 4.8, 4.2, .4, {{P::m_ind_win, 1}, {none, 0}}, 1, none, 0, {{none, 0}, {none, 0}}, 0, 0, {P::x_parapet, none}, 1, Rule::Shed, .02, false, false, false, {0xa58a72, 0xb5ab9a, 0x95624b, 0xa7a49c}, 4, 15},
  {"tow", 3.3, 5.0, 3.3, .05, {{P::x_glass, .6}, {P::x_tow_balc, .4}}, 2, none, 0, {{none, 0}, {none, 0}}, 0, 0, {P::x_parapet, none}, 1, Rule::Flat, 0, false, false, false, {0x8a949a, 0xa9adae, 0x6d7a82, 0xc5c3bd}, 4, 6},
};
const Rule* rule(Style s) { return s < Style::Mod || s >= Style::Count ? nullptr : &kRule[int(s) - int(Style::Mod)]; }

// The rule with this house's own measures: two houses of one kind never line up storey by storey.
const Rule* own(const Building& b, Rule& mine) { const Rule* s = rule(b.style); if (!s) return nullptr; mine = *s; mine.h *= b.fh; mine.g *= b.fg; mine.bay *= b.fb; return &mine; }

const PartInfo kInfo[] = {
  {"b_mod_win", 6, 900, 3.0, 3.1}, {"b_mod_ribbon", 3, 800, 3.0, 3.1}, {"b_mod_loggia", 3, 1400, 3.0, 3.1}, {"b_mod_round", 2, 1800, 3.0, 3.1},
  {"b_neo_win", 5, 2400, 2.6, 3.6}, {"b_neo_arch", 2, 4500, 3.4, 3.6}, {"b_neo_porch", 2, 6000, 3.4, 3.8}, {"b_ecl_win", 6, 3200, 2.4, 4.0}, {"b_ecl_corner", 2, 5000, 3.0, 4.0},
  {"b_pan_win", 7, 600, 3.2, 2.75}, {"b_pan_loggia", 7, 1300, 3.2, 2.75}, {"b_pan_stair", 2, 450, 2.8, 2.75}, {"b_out_win", 5, 600, 2.8, 2.9}, {"b_out_porch", 3, 1200, 3.0, 2.9},
  {"m_lib_win", 5, 3400, 2.4, 3.9}, {"m_lib_balc", 3, 3000, 2.4, 3.9}, {"m_l19_win", 8, 2000, 2.3, 3.7}, {"m_con_win", 7, 700, 3.0, 3.1}, {"m_con_loggia", 5, 1400, 3.4, 3.1},
  {"m_rin_win", 4, 1200, 2.6, 3.3}, {"m_rin_gal", 3, 2200, 3.0, 3.3}, {"m_ind_win", 4, 1000, 4.0, 4.5}, {"m_ind_gate", 3, 900, 4.5, 4.5}, {"x_glass", 5, 350, 3.0, 3.6}, {"x_tow_balc", 3, 1000, 3.6, 3.2},
  {"x_new_win", 5, 600, 3.0, 2.9}, {"x_new_balc", 3, 1100, 3.2, 2.9}, {"x_public", 4, 900, 3.2, 3.7}, {"x_shop", 10, 1800, 3.2, 4.0}, {"x_shop_shut", 3, 700, 3.2, 4.0}, {"x_shop_empty", 2, 900, 3.2, 4.0},
  {"x_ground_win", 6, 1300, 2.6, 4.0}, {"x_door", 8, 1800, 2.8, 4.0}, {"x_gate", 5, 3000, 3.4, 4.0}, {"x_garage", 4, 500, 3.0, 3.0}, {"x_pier", 1, 12, 1.0, 1.0}, {"x_blind", 1, 60, 1.0, 1.0}, {"x_quoin", 3, 500, .5, 3.8},
  {"x_balc_iron", 5, 4000, 2.4, 1.1}, {"x_balc_plain", 3, 900, 3.0, 1.1}, {"x_balc_solid", 3, 400, 3.0, 1.1}, {"x_bay_window", 3, 2600, 3.0, 3.8}, {"x_canopy", 4, 300, 3.2, .8}, {"x_sign", 8, 200, 3.0, .6},
  {"x_ac", 3, 600, .8, .6}, {"x_dish", 1, 400, .8, .8}, {"x_downpipe", 2, 160, .15, 3.2}, {"x_cables", 3, 400, 6.0, .4}, {"x_laundry", 6, 700, 1.6, 1.0},
  {"x_cornice_rich", 5, 1500, 2.4, .9}, {"x_cornice_plain", 3, 80, 3.0, .3}, {"x_parapet", 4, 60, 3.0, .9}, {"x_eaves", 4, 700, 3.0, .6}, {"x_dormer", 5, 1100, 1.6, 1.8}, {"x_skylight", 2, 80, .8, 1.2},
  {"x_chimney", 5, 500, .8, 1.6}, {"x_turret", 4, 5000, 4.0, 5.0}, {"x_vent", 3, 160, 1.4, 1.2}, {"x_hut", 3, 200, 4.0, 2.8}, {"x_aerial", 4, 500, .6, 3.0}, {"x_billboard", 2, 900, 9.0, 4.0},
  {"x_fence", 7, 900, 2.5, 1.7}, {"x_yard_wall", 3, 60, 2.5, 2.2}, {"x_shed", 5, 500, 3.2, 2.6}, {"x_foot", 3, 110, 3.0, .1}, {"x_gas", 2, 120, 3.0, 2.6},
#define BU(name, kinds, triangles, w, h) {#name, kinds, triangles, w, h},
#include "BucharestParts.inl"
#undef BU
  {"x_cu_gas", 3, 80, 0.7, 1.9},
  {"x_cu_power", 3, 100, 0.8, 3},
  {"x_cu_bells", 3, 50, 0.3, 0.6},
  {"x_cu_paper", 5, 100, 1.2, 0.9},
  {"x_cu_number", 8, 38, 0.3, 0.18},
  {"x_cu_wires", 4, 900, 5, 2.6},
  {"x_cu_pipe", 4, 170, 0.2, 3.2},
  {"x_cu_flue", 3, 100, 0.5, 0.5},
  {"x_cu_vent", 3, 18, 0.4, 0.4},
  {"x_cu_sill", 3, 94, 2.24, 0.1},
  {"x_cu_door", 3, 340, 1.3, 2.3},
  {"x_cu_lamp", 2, 120, 0.3, 0.4},
  {"x_cu_bracket", 3, 40, 0.5, 0.5},
};
static_assert(sizeof kInfo / sizeof *kInfo == size_t(Part::Count));

Part pick(const Choice* o, int n, Dice& r) {
  double w = 0; for (int i = 0; i < n; ++i) w += o[i].weight;
  double x = r.random() * w;
  for (int i = 0; i < n; ++i) { x -= o[i].weight; if (x <= 0) return o[i].part; }
  return o[n - 1].part;
}

// ---------------------------------------------------------------- which walls face what
int cell(double v, double c) { return int(std::floor(v / c)); }
uint64_t key(int x, int y) { return uint64_t(uint32_t(x)) << 32 | uint32_t(y); }
struct Ref { int b, i; };
struct Near { double d; V2 s; int road; };
constexpr double kWalls = 12, kRoads = 25;

template <class F> void alongCells(V2 a, V2 b, double c, F f) {      // every cell the stretch touches, finely sampled
  const int n = int(dist(a, b) / (c * .45)) + 1; uint64_t seen[64]; int k = 0;
  for (int i = 0; i <= n; ++i) {
    const double t = double(i) / n; const uint64_t q = key(cell(a.x + (b.x - a.x) * t, c), cell(a.y + (b.y - a.y) * t, c));
    bool old = false; for (int j = std::max(0, k - 64); j < k; ++j) if (seen[j & 63] == q) { old = true; break; }
    if (old) continue;
    seen[k++ & 63] = q; if (!f(q)) return;
  }
}
void smallestBox(Building& b) {
  double best = -1; const auto& p = b.p; const size_t n = p.size();
  for (size_t i = 0; i < n; ++i) {
    const V2 a = p[i], c = p[(i + 1) % n]; const double l = dist(a, c); if (l < .5) continue;
    const double ux = (c.x - a.x) / l, uy = (c.y - a.y) / l; double u0 = 1e18, u1 = -1e18, v0 = 1e18, v1 = -1e18;
    for (const V2 q : p) { const double u = q.x * ux + q.y * uy, v = -q.x * uy + q.y * ux; u0 = std::min(u0, u); u1 = std::max(u1, u); v0 = std::min(v0, v); v1 = std::max(v1, v); }
    const double w = u1 - u0, h = v1 - v0;
    if (best < 0 || w * h < best) { best = w * h; b.len = std::max(w, h); b.wid = std::min(w, h); }
  }
  if (best < 0) b.len = b.wid = 1;
}
void joinLines(Building& b) {
  b.f.clear();
  for (size_t i = 0; i < b.e.size(); ++i) {
    const Edge& e = b.e[i]; if (e.L < .3) continue;
    Line* q = b.f.empty() ? nullptr : &b.f.back();
    if (q && q->kind == e.kind && q->nb == e.nb && q->u.x * e.u.x + q->u.y * e.u.y > .985) { q->seg.push_back(int(i)); q->L += e.L; q->d = std::min(q->d, e.d); if (q->road < 0) q->road = e.road; }
    else { Line l; l.kind = e.kind; l.nb = e.nb; l.road = e.road; l.u = e.u; l.seg = {int(i)}; l.L = e.L; l.d = e.d; b.f.push_back(l); }
  }
}
// Usual storeys by size of the outline and distance from the centre, from all buildings with mapped storeys (dated/levels.cpp: 34,632 in Bucharest, 22,567 in Milan):
// lower sixth, middle, upper sixth. Rings: under 2.5 km, under 4.5 km, beyond.
struct Usual { uint8_t v[7][3]; };
constexpr double kSizes[] = {60, 120, 200, 330, 600, 1200};
const Usual kUsual[2][3] = {
  {{{{1, 1, 2}, {1, 2, 3}, {1, 2, 4}, {2, 3, 7}, {2, 5, 9}, {4, 8, 10}, {3, 8, 10}}}, {{{1, 1, 2}, {1, 2, 3}, {1, 2, 3}, {2, 3, 10}, {3, 7, 11}, {4, 9, 11}, {2, 6, 11}}}, {{{1, 2, 2}, {1, 2, 2}, {1, 2, 2}, {1, 2, 5}, {2, 5, 9}, {3, 5, 10}, {2, 5, 11}}}},
  {{{{1, 1, 2}, {1, 2, 4}, {1, 4, 5}, {3, 5, 7}, {4, 5, 7}, {3, 5, 7}, {2, 4, 7}}}, {{{1, 1, 2}, {1, 2, 3}, {1, 3, 5}, {2, 5, 7}, {4, 5, 8}, {3, 5, 8}, {2, 4, 9}}}, {{{1, 1, 2}, {1, 2, 2}, {1, 2, 4}, {1, 3, 6}, {2, 5, 8}, {2, 5, 8}, {1, 4, 8}}}}};
int guessLevels(const Town& t, const std::vector<int>& known, const Building& b, int self, bool asPrototype, bool& usual) {
  const double narrow = asPrototype ? .7 : .5;
  const auto small = [](const Building& q) { return q.use == Use::Small || q.area < 35; };
  std::vector<std::pair<int, double>> v;
  for (int k : known) {
    const Building& o = t.b[size_t(k)]; if (k == self || small(o) != small(b)) continue;
    const double d = dist(o.c, b.c); if (d > 320) continue;
    double w = std::exp(-d / 75) * std::exp(-std::fabs(std::log(std::max(o.area, 5.) / std::max(b.area, 5.))) / narrow) * std::exp(-std::fabs(o.party - b.party) / .35);
    if ((o.use == Use::Apartments) != (b.use == Use::Apartments)) w *= .45;
    if ((o.front > 0) != (b.front > 0)) w *= .5;
    for (const Edge& e : b.e) if (e.nb == k) { w *= 1.6; break; }
    v.push_back({o.levels, w});
  }
  std::vector<double> w; for (auto& q : v) w.push_back(q.second);
  if (asPrototype) { if (sum(w) < 1e-4) return 0; }
  else {                                                            // the usual figure has a small say; where nothing near is mapped it decides alone
    usual = sum(w) < .05; const Usual& u = kUsual[int(t.city)][b.ring < 2.5 ? 0 : b.ring < 4.5 ? 1 : 2]; int c = 0; while (c < 6 && b.area > kSizes[c]) ++c;
    for (const uint8_t x : u.v[c]) v.push_back({x, .05 / 3});
  }
  std::sort(v.begin(), v.end()); w.clear(); for (auto& q : v) w.push_back(q.second);
  double s = sum(w) / 2;
  for (auto& q : v) { s -= q.second; if (s <= 0) return q.first; }
  return 0;
}
}  // namespace

const PartInfo& info(Part p) { return kInfo[size_t(p)]; }
const char* name(Style s) { const Rule* r = rule(s); return r ? r->name : s == Style::Small ? "small" : "special"; }
uint8_t bodyStyle(Style s) { const Rule* r = rule(s); return r ? r->body : s == Style::Small ? 9 : 8; }
int levelsFromHeight(double m) { return std::max(1, roundEven((m - 1) / 3.4)); }

Use useOf(const char* t) {
  static const struct { const char* n; Use u; } k[] = {
    {"yes", Use::Yes}, {"apartments", Use::Apartments}, {"residential", Use::Residential}, {"office", Use::Office}, {"commercial", Use::Commercial}, {"hotel", Use::Hotel},
    {"industrial", Use::Industrial}, {"warehouse", Use::Industrial}, {"manufacture", Use::Industrial},
    {"school", Use::Public}, {"kindergarten", Use::Public}, {"university", Use::Public}, {"hospital", Use::Public}, {"clinic", Use::Public}, {"civic", Use::Public}, {"government", Use::Public}, {"college", Use::Public}, {"public", Use::Public},
    {"church", Use::Church}, {"cathedral", Use::Church}, {"chapel", Use::Church}, {"synagogue", Use::Church}, {"mosque", Use::Church}, {"temple", Use::Church},
    {"garage", Use::Small}, {"garages", Use::Small}, {"shed", Use::Small}, {"roof", Use::Small}, {"kiosk", Use::Small}, {"guardhouse", Use::Small}, {"service", Use::Small}, {"houseboat", Use::Small}, {"carport", Use::Small}, {"hut", Use::Small}, {"construction", Use::Small}};
  for (const auto& q : k) if (!std::strcmp(q.n, t)) return q.u;
  return Use::Other;
}

namespace {
// Bucharest, year not mapped: does it look like a building after 1990? Found on half of the 2,335 dated buildings, tested on the other half (dated/rule.py).
// Signs: drawn late into the map, stands free, deeper than a block of the 1960s to 1980s, not on a larger street.
bool afterNineteenNinety(const Building& b) {
  if (b.heritage || b.historic || b.lv < 3) return false;
  const int late = (b.id > 700000000) + (b.id > 300000000) + (b.party < .02) + (b.wid > 16) + (b.road <= 0);
  if (b.lv == 3) return b.ring >= 4.5 && late >= 4 && b.area > 140;
  const bool block = b.wid >= 9 && b.wid <= 15 && b.area > 330 && b.len / std::max(b.wid, 1.) > 1.5 && b.id < 300000000;
  return b.ring >= 4.5 ? !block && late >= 3 : late >= 5;
}
}
Style style(City city, const Building& b, Options how) {
  if (city == City::Bucharest && !how.asPrototype && b.year <= 0) {
    const Style s = style(city, b, {true}); if (s == Style::Special || s == Style::Small || s == Style::Pub || s == Style::Glass) return s;
    if (afterNineteenNinety(b)) return Style::New;
    if (b.lv >= 4 && b.ring >= 5.5 && (s == Style::Mod || s == Style::Ecl)) return b.area > 250 ? Style::Pan : Style::New;      // the town between the wars did not reach that far
    return s;
  }
  if (city == City::Milan && !how.asPrototype && b.year > 0 && b.year < 1890 && (b.use == Use::Yes || b.use == Use::Apartments || b.use == Use::Residential)) return b.lv >= 3 ? Style::L19 : Style::Rin;   // older than the Liberty years
  const int lv = b.lv; const double a = b.area, y = b.year, lw = b.len / std::max(b.wid, 1.), party = b.party, r = Dice(b.id, "style").random(); const Use t = b.use;
  const bool offices = t == Use::Office || t == Use::Commercial;
  if (t == Use::Church) return Style::Special;
  if (t == Use::Small || (a < 35 && lv <= 1)) return Style::Small;
  if (city == City::Bucharest) {
    if (y > 0) {
      if (y < 1922) return party > .12 || lv >= 3 ? Style::Ecl : Style::Neo;
      if (y < 1960) return lv >= 4 ? Style::Mod : Style::Neo;
      if (y < 1991) return t == Use::Apartments || t == Use::Residential || t == Use::Yes ? Style::Pan : Style::Glass;
      return (offices || t == Use::Hotel) && lv >= 5 ? Style::Glass : Style::New;
    }
    if (offices && lv >= 5 && !b.heritage) return Style::Glass;
    if (t == Use::Public) return Style::Pub;
    if (b.heritage || b.historic) return lv >= 5 ? Style::Mod : party > .12 || lv >= 3 ? Style::Ecl : Style::Neo;
    if (lv >= 12) return t == Use::Apartments ? Style::Pan : Style::Glass;
    if (lv >= 4) {
      if (party < .2 && a > 330 && (lw > 1.9 || lv >= 8) && (b.ring > 2.5 || b.road <= 0 || lw > 2.6)) return Style::Pan;
      if (lv >= 5) return party < .12 && a < 330 && r < .45 ? Style::New : Style::Mod;
      return r < .7 ? Style::Mod : Style::Ecl;
    }
    if (b.ring < 3.6) {
      if (lv >= 3 && r < .3) return Style::Mod;
      if (party > .22 && b.set < 6) return Style::Ecl;
      return a > 85 ? Style::Neo : Style::Out;
    }
    return Style::Out;
  }
  if (y > 0) { if (y < 1922) return Style::Lib; if (y < 1990) return Style::Con; return lv >= 9 ? Style::Tow : Style::New; }
  if (t == Use::Industrial) return Style::Ind;
  if (t == Use::Public) return Style::Pub;
  if (offices && lv >= 5) return Style::Glass;
  if (lv >= 12) return r < .7 ? Style::Con : Style::Tow;
  if (lv >= 7) return party < .45 || r < .75 ? Style::Con : Style::Lib;
  if (lv >= 4) {
    if (b.front < 3) return lw > 1.9 && lv <= 5 ? Style::Rin : lv >= 5 && r < .5 ? Style::Con : Style::Rin;
    if (party > .16) return b.road >= 1 && r < .38 ? Style::Lib : r < .82 ? Style::L19 : lv <= 4 ? Style::Rin : Style::Con;
    return r < .7 ? Style::Con : Style::L19;
  }
  if (b.front >= 3) return lv == 3 ? (r < .6 ? Style::L19 : Style::Rin) : a < 400 ? Style::Rin : Style::Ind;
  return a > 260 ? Style::Ind : lv >= 2 ? Style::Rin : Style::Small;
}

double height3(const Building&); double backFrom(const Building&); void pieces3(const Building&, std::vector<Piece>&); void boxes3(const Building&, std::vector<Box>&); void roof3(const Building&, Roof&); void body3(const Building&, Body&); void roundCorners(Building&); void family(Town&, Building&);   // Bucharest.inl
double height(City, const Building& b) {
  if (b.fam != Fam::None) return height3(b);
  Rule mine; const Rule* s = own(b, mine); if (s) return s->g + (b.lv - 1) * s->h + .6;
  return !b.levels ? (b.style == Style::Small ? 2.8 : 14) : b.levels * 3 + .3;
}

namespace { uint32_t makeOf(const Building& b) { return mix(uint64_t(b.id), 1 + 1000 * uint32_t(b.spin)); } }
void analyse(Town& t, Options how) {
  std::unordered_map<uint64_t, std::vector<Ref>> walls; std::unordered_map<uint64_t, std::vector<std::pair<V2, int>>> ways;
  for (size_t bi = 0; bi < t.b.size(); ++bi) {
    Building& b = t.b[bi]; const size_t n = b.p.size(); double a2 = 0; std::vector<double> sx, sy, per;
    for (size_t i = 0; i < n; ++i) { const V2 p = b.p[i], q = b.p[(i + 1) % n]; a2 += p.x * q.y - q.x * p.y; per.push_back(dist(p, q)); sx.push_back(p.x); sy.push_back(p.y); }
    b.area = a2 / 2; b.per = sum(per); b.c = {sum(sx) / double(n), sum(sy) / double(n)}; b.ring = dist(b.c, t.centre) / 1000; smallestBox(b);
    for (size_t i = 0; i < n; ++i) alongCells(b.p[i], b.p[(i + 1) % n], kWalls, [&](uint64_t k) { walls[k].push_back({int(bi), int(i)}); return true; });
  }
  for (size_t r = 0; r < t.roads.size(); ++r) {
    const auto& p = t.roads[r].p;
    for (size_t i = 0; i + 1 < p.size(); ++i) { const int n = std::max(1, int(dist(p[i], p[i + 1]) / 8)); for (int k = 0; k <= n; ++k) { const V2 s{p[i].x + (p[i + 1].x - p[i].x) * k / n, p[i].y + (p[i + 1].y - p[i].y) * k / n}; ways[key(cell(s.x, kRoads), cell(s.y, kRoads))].push_back({s, int(r)}); } }
  }
  std::vector<Near> cand; std::vector<int> seen; std::vector<Ref> done;
  for (size_t bi = 0; bi < t.b.size(); ++bi) {
    Building& b = t.b[bi]; const size_t n = b.p.size(); b.e.clear();
    for (size_t i = 0; i < n; ++i) {
      Edge e; e.a = b.p[i]; e.b = b.p[(i + 1) % n]; e.L = dist(e.a, e.b); if (e.L < .3) { b.e.push_back(e); continue; }
      e.u = {(e.b.x - e.a.x) / e.L, (e.b.y - e.a.y) / e.L}; e.n = {e.u.y, -e.u.x}; int hits = 0, first = -1;
      for (double f : {.2, .5, .8}) {
        const double x = e.a.x + (e.b.x - e.a.x) * f + e.n.x * .6, y = e.a.y + (e.b.y - e.a.y) * f + e.n.y * .6; seen.clear(); bool hit = false;
        for (int dx = -1; dx <= 1 && !hit; ++dx) for (int dy = -1; dy <= 1 && !hit; ++dy) {
          const auto q = walls.find(key(cell(x, kWalls) + dx, cell(y, kWalls) + dy)); if (q == walls.end()) continue;
          for (const Ref o : q->second) { if (o.b == int(bi) || std::find(seen.begin(), seen.end(), o.b) != seen.end()) continue; seen.push_back(o.b); if (inside(t.b[size_t(o.b)].p, x, y)) { if (!hits++) first = o.b; hit = true; break; } }
        }
      }
      if (hits >= 2) { e.kind = Side::Party; e.nb = first; b.e.push_back(e); continue; }
      const V2 m{(e.a.x + e.b.x) / 2 + e.n.x * .4, (e.a.y + e.b.y) / 2 + e.n.y * .4}; cand.clear();
      for (int dx = -4; dx <= 4; ++dx) for (int dy = -4; dy <= 4; ++dy) {
        const auto q = ways.find(key(cell(m.x, kRoads) + dx, cell(m.y, kRoads) + dy)); if (q == ways.end()) continue;
        for (const auto& [s, r] : q->second) { const double vx = s.x - m.x, vy = s.y - m.y; double d = length(vx, vy); if (d == 0) d = 1e-6; if (d < 100 && (vx * e.n.x + vy * e.n.y) / d > .12) cand.push_back({d, s, r}); }
      }
      std::stable_sort(cand.begin(), cand.end(), [](const Near& p, const Near& q) { return p.d < q.d; });
      const size_t step = std::max<size_t>(1, cand.size() / 10);
      for (size_t k = 0; k < cand.size(); k += k < 6 ? 1 : step) {      // the six nearest, then a sample: 0..5, 6, 6+step...
        const Near& c = cand[k]; bool blocked = false; done.clear();
        alongCells(m, c.s, kWalls, [&](uint64_t w) {
          const auto q = walls.find(w); if (q == walls.end()) return true;
          for (const Ref o : q->second) { const auto& p = t.b[size_t(o.b)].p; if (cross(m, c.s, p[size_t(o.i)], p[(size_t(o.i) + 1) % p.size()])) { blocked = true; return false; } }
          return true;
        });
        if (blocked) continue;
        e.kind = Side::Side; e.d = c.d; e.road = c.road; const double vx = c.s.x - m.x, vy = c.s.y - m.y;
        if ((vx * e.n.x + vy * e.n.y) / c.d > .55 && c.d < t.roads[size_t(c.road)].width / 2 + 26) e.kind = Side::Front;
        break;
      }
      b.e.push_back(e);
    }
    std::vector<double> pa, fr; b.road = -1; b.set = 99; bool any = false;
    for (const Edge& e : b.e) {
      if (e.kind == Side::Party) pa.push_back(e.L);
      if (e.kind == Side::Front) { fr.push_back(e.L); const Road& r = t.roads[size_t(e.road)]; b.road = std::max(b.road, r.cls); const double g = e.d - r.width / 2; b.set = any ? std::min(b.set, g) : g; any = true; }
    }
    b.party = sum(pa) / b.per; b.front = sum(fr); b.shops = 0;
  }
  // a shop belongs to the building it lies in, tried from the nearest middle outwards
  std::unordered_map<uint64_t, std::vector<int>> mids; for (size_t i = 0; i < t.b.size(); ++i) mids[key(cell(t.b[i].c.x, 60), cell(t.b[i].c.y, 60))].push_back(int(i));
  std::vector<std::pair<double, int>> near;
  for (const V2 s : t.shops) {
    near.clear();
    for (int dx = -1; dx <= 1; ++dx) for (int dy = -1; dy <= 1; ++dy) { const auto q = mids.find(key(cell(s.x, 60) + dx, cell(s.y, 60) + dy)); if (q == mids.end()) continue; for (int i : q->second) { const V2 c = t.b[size_t(i)].c; if (std::fabs(s.x - c.x) < 60 && std::fabs(s.y - c.y) < 60) near.push_back({std::fabs(s.x - c.x) + std::fabs(s.y - c.y), i}); } }
    std::sort(near.begin(), near.end()); for (const auto& q : near) if (inside(t.b[size_t(q.second)].p, s.x, s.y)) { ++t.b[size_t(q.second)].shops; break; }
  }
  std::vector<int> known; for (size_t i = 0; i < t.b.size(); ++i) if (t.b[i].levels) known.push_back(int(i));
  std::unordered_map<uint64_t, std::vector<int>> byPlace; for (int k : known) byPlace[key(cell(t.b[size_t(k)].c.x, 330), cell(t.b[size_t(k)].c.y, 330))].push_back(k);
  std::vector<int> some;
  for (size_t i = 0; i < t.b.size(); ++i) {
    Building& b = t.b[i]; b.lv = b.levels; b.whoLevels = b.fromHeight ? Who::Inferred : Who::Mapped;
    if (!b.lv) {
      some.clear(); for (int dx = -1; dx <= 1; ++dx) for (int dy = -1; dy <= 1; ++dy) { const auto q = byPlace.find(key(cell(b.c.x, 330) + dx, cell(b.c.y, 330) + dy)); if (q != byPlace.end()) some.insert(some.end(), q->second.begin(), q->second.end()); }
      std::sort(some.begin(), some.end()); bool usual = false; b.lv = guessLevels(t, some, b, int(i), how.asPrototype, usual); b.whoLevels = usual ? Who::Invented : Who::Inferred; if (!b.lv) { b.lv = 3; b.whoLevels = Who::Invented; }
    }
  }
  for (Building& b : t.b) { b.style = b.given == Style::Count ? style(t.city, b, how) : b.given;
    if (!how.asPrototype && b.style != Style::Pan) { const uint64_t id = uint64_t(b.id); b.fh = .95 + .1 * unit(mix(id, 50)); b.fg = .94 + .15 * unit(mix(id, 51)); b.fb = .92 + .17 * unit(mix(id, 52)); }   // panel blocks came from the factory, all alike
    Rule mine; const Rule* s = own(b, mine); b.top0 = s ? s->g + (b.lv - 1) * s->h + .6 : 3; b.whoStyle = b.given != Style::Count ? Who::Survey : b.year > 0 ? Who::Inferred : Who::Invented; joinLines(b); }
  if (t.city == City::Bucharest && !how.asPrototype) for (Building& b : t.b) { family(t, b); if (b.fam != Fam::None) b.top0 = backFrom(b); }
  for (size_t i = 0; i < t.b.size(); ++i) {
    Building& b = t.b[i]; for (Line& l : b.f) { l.nbTop = l.nb >= 0 ? t.b[size_t(l.nb)].top0 : -1; if (l.road >= 0) { l.cls = t.roads[size_t(l.road)].cls; l.gap = l.d - t.roads[size_t(l.road)].width / 2; } }
    if (b.fam != Fam::None) { roundCorners(b); continue; }
    const Rule* s = rule(b.style); if (!s) continue;
    b.tint = Dice(b.id, "tint").below(s->tints);                    // never the colour of a house it touches
    for (int turn = 0; turn < s->tints; ++turn) {
      bool same = false; for (const Line& l : b.f) if (l.nb >= 0 && size_t(l.nb) < i) { const Building& o = t.b[size_t(l.nb)]; same |= o.style == b.style && o.tint == b.tint; }
      if (!same) break;
      b.tint = (b.tint + 1) % s->tints;
    }
    if (!how.asPrototype) for (; b.spin < 6; ++b.spin) {            // nor its kind of windows, doors and shop fronts
      bool same = false; const uint32_t m = makeOf(b); for (const Line& l : b.f) if (l.nb >= 0 && size_t(l.nb) < i) { const Building& o = t.b[size_t(l.nb)]; const uint32_t q = makeOf(o); same |= o.style == b.style && m % 5 == q % 5; same |= o.style == b.style && m % 2 == q % 2 && m % 3 == q % 3; }
      if (!same) break;
    }
  }
}

namespace {
uint8_t kindOfRoof(const Rule& s, const Building& b) { return b.roofKind > 0 ? uint8_t(b.roofKind) : s.roof == Rule::Hip && mix(uint64_t(b.id), 30) % 100 < 55 ? 2 : 1; }       // Bucharest: more sheet metal than tiles
double pitchOf(uint8_t kind) { return kind == 2 ? .5 : .42; }
// ---------------------------------------------------------------- what the prototype left open: variant, colours, wear
uint32_t shade(uint32_t rgb, double light, double warm) {
  const auto f = [&](int k, double w) { const double v = double(rgb >> k & 255) * light * w; return uint32_t(std::min(255., std::max(0., v))); };
  return f(16, 1 + warm) << 16 | f(8, 1) << 8 | f(0, 1 - warm);
}
struct House {                                    // decided once per building
  uint64_t id; City city; Style style; int lv, n = 1; bool redone; uint32_t make; Look look;
};
uint8_t oneOf(uint32_t h, std::initializer_list<int> share) {      // index by shares out of 100
  int x = int(h % 100), i = 0; for (int s : share) { if (x < s) return uint8_t(i); x -= s; ++i; }
  return 0;
}
House decide(City city, const Building& b) {
  House h{}; h.id = uint64_t(b.id); h.city = city; h.style = b.style; h.lv = b.lv; h.make = makeOf(b);
  const Rule* s = rule(b.style); const double r = unit(mix(h.id, 2)), q = unit(mix(h.id, 3));
  double wear = b.style == Style::Pan ? .45 : b.style == Style::Mod || b.style == Style::Ecl ? .55 : b.style == Style::Neo || b.style == Style::Rin || b.style == Style::Ind ? .5 : b.style == Style::Out ? .4 : b.style == Style::L19 || b.style == Style::Lib ? .3 : b.style == Style::Con ? .25 : .1;
  wear += (r - .5) * .7 + (b.poor ? .25 : 0) + (b.risky ? .15 : 0) - (city == City::Milan ? .05 : 0);
  h.redone = b.style == Style::Pan ? q < .38 : q < .18;            // insulated and painted, or renovated, in recent years
  if (b.redoneSet >= 0) h.redone = b.redoneSet > 0;
  if (h.redone) wear = std::min(wear, .12 + .1 * r);
  if (b.wearSet >= 0) wear = b.wearSet / 255.;
  h.look.wear = uint8_t(255 * std::min(1., std::max(.03, wear)));
  h.look.wall = s ? shade(s->tint[b.tint % s->tints], .84 + .22 * unit(mix(h.id, 4)), .07 * (unit(mix(h.id, 5)) - .5)) : 0xb0aca0;
  if (h.redone && b.style == Style::Pan) { static const uint32_t fresh[] = {0xd9cfb4, 0xd8bf9a, 0xc9d0c2, 0xe0d8c6, 0xd6b79c, 0xc3c9cd}; h.look.wall = shade(fresh[mix(h.id, 6) % 6], .8 + .14 * unit(mix(h.id, 4)), .05 * (unit(mix(h.id, 5)) - .5)); }
  if (b.paint) h.look.wall = b.paint;
  const uint32_t m = mix(h.id, 7);
  switch (b.style) {
    case Style::Mod: h.look.surface = m % 3 ? 1 : 0; break;        // stone-like coarse render, or painted
    case Style::Pan: h.look.surface = h.redone ? 0 : m % 4 ? 2 : 4; break;
    case Style::Con: h.look.surface = b.tint % 6 == 0 || b.tint % 6 == 1 || b.tint % 6 == 5 ? 3 : m % 2 ? 4 : 0; break;
    case Style::Ecl: case Style::Neo: case Style::Rin: case Style::Out: h.look.surface = m % 2; break;
    case Style::Ind: h.look.surface = m % 2 ? 3 : 1; break;
    case Style::Glass: case Style::Tow: h.look.surface = 5; break;
    default: h.look.surface = 0;
  }
  const uint32_t k = mix(h.id, 8);
  switch (b.style) {
    case Style::L19: h.look.shutter = oneOf(k, {45, 25, 18, 0, 0, 12}); break;
    case Style::Rin: h.look.shutter = oneOf(k, {30, 45, 15, 0, 0, 10}); break;
    case Style::Lib: h.look.shutter = oneOf(k, {25, 50, 15, 0, 0, 10}); break;
    case Style::Con: h.look.shutter = oneOf(k, {8, 25, 15, 32, 20, 0}); break;
    default: h.look.shutter = oneOf(k, {0, 15, 15, 40, 30, 0});
  }
  const uint32_t t = mix(h.id, 9);
  switch (b.style) {
    case Style::Mod: h.look.trim = t % 4 == 0 ? 1 : 0; h.look.base = oneOf(t >> 4, {40, 20, 15, 25}); break;
    case Style::Ecl: case Style::Neo: h.look.trim = t % 3 ? 1 : 0; h.look.base = oneOf(t >> 4, {55, 35, 0, 10}); break;
    case Style::Pan: h.look.trim = h.redone ? 3 : 2; h.look.base = oneOf(t >> 4, {60, 0, 15, 25}); break;
    case Style::Con: h.look.trim = t % 3 ? 2 : 1; h.look.base = oneOf(t >> 4, {0, 10, 25, 30, 35}); break;
    case Style::L19: case Style::Lib: h.look.trim = t % 4 ? 1 : 0; h.look.base = oneOf(t >> 4, {35, 40, 0, 25}); break;
    case Style::New: case Style::Out: h.look.trim = t % 2 ? 3 : 0; h.look.base = oneOf(t >> 4, {60, 0, 10, 30}); break;
    default: h.look.trim = 2; h.look.base = oneOf(t >> 4, {40, 0, 30, 30});
  }
  return h;
}
uint8_t frameOf(const House& h, uint32_t c) {                      // window frames change flat by flat in Bucharest, house by house in Milan
  if (h.style == Style::Glass || h.style == Style::Tow) return 3;
  if (h.style == Style::New) return h.make % 2 ? 0 : 3;
  if (h.style == Style::Con) return oneOf(h.make / 7 % 3 ? h.make / 11 : c, {35, 0, 35, 5, 25, 0});
  if (h.city == City::Milan) return oneOf(h.make / 5 % 4 ? h.make / 13 : c, {15, 50, 33, 0, 2, 0});
  if (h.redone) return 0;
  return h.style == Style::Pan ? oneOf(c, {52, 14, 26, 2, 0, 6}) : oneOf(c, {34, 30, 30, 0, 0, 6});
}
uint8_t ajar(Part part, uint8_t v, uint32_t c) {                    // one window in fourteen stands open or tipped
  if ((c >> 20) % 100 >= 7) return v;
  switch (part) {
    case P::b_mod_win: return v == 0 ? 4 : v == 2 ? 5 : v;
    case P::b_pan_win: return v == 0 ? 5 : v == 4 ? 6 : v;
    case P::m_l19_win: return v == 0 ? 6 : v == 3 ? 7 : v;
    case P::m_con_win: return v == 0 ? 6 : v;
    case P::b_ecl_win: return v == 1 ? 5 : v;
    case P::b_neo_win: return v == 3 ? 4 : v;
    default: return v;
  }
}
uint8_t variantOf(const House& h, Part part, int col, int storey, uint32_t c) {
  const uint32_t m = h.make, column = mix(h.id, 20, uint32_t(col)); const auto pc = [](uint32_t v) { return int(v % 100); };
  switch (part) {
    case P::b_mod_win: return uint8_t((m % 5 < 3 ? 0 : 2) + (pc(c) < 34));
    case P::b_ecl_win: return uint8_t(m % 5);
    case P::b_neo_win: return uint8_t(m % 4);
    case P::x_foot: return uint8_t(c % 3);
    case P::x_gas: return 0;
    case P::b_mod_ribbon: return uint8_t(pc(c) < 30 ? 1 : pc(c) < 40 ? 2 : 0);
    case P::b_mod_loggia: return m / 5 % 3 == 0 ? (pc(c) < 25 ? 1 : 2) : (pc(c) < 38 ? 1 : 0);
    case P::b_pan_win: if (h.redone) return pc(c) < 30 ? 4 : 3; return pc(column) < 24 ? 2 : pc(c) < 45 ? 0 : pc(c) < 62 ? 1 : 0;
    case P::b_pan_loggia: if (h.redone) return pc(c) < 78 ? 2 : pc(c) < 92 ? 0 : 6;
      return m / 3 % 4 == 0 ? (pc(c) < 45 ? 1 : pc(c) < 80 ? 5 : 3) : uint8_t(pc(c) < 20 ? 0 : pc(c) < 46 ? 2 : pc(c) < 74 ? 3 : pc(c) < 88 ? 4 : 6);
    case P::b_pan_stair: return m % 2;
    case P::m_l19_win: return uint8_t((storey == 1 || (storey == 2 && m % 2) ? 3 : 0) + (pc(c) < 44 ? 0 : pc(c) < 66 ? 1 : 2));
    case P::m_con_win: if (pc(column) < 16) return 5; return uint8_t((m % 2 ? 3 : 0) + (m % 2 ? pc(c) < 42 : pc(c) < 40 ? 0 : pc(c) < 72 ? 1 : 2));
    case P::m_con_loggia: return m / 3 % 3 == 0 ? (pc(c) < 22 ? 3 : 0) : m / 3 % 3 == 1 ? (pc(c) < 30 ? 4 : 1) : 2;
    case P::x_shop: {
      const bool old = h.style == Style::L19 || h.style == Style::Lib || h.style == Style::Ecl || h.style == Style::Rin;
      if (old) return uint8_t(6 + m % 2);                          // openings cut in stone, all alike along one house
      return uint8_t((c >> 8) % 6 == 5 ? 8 + c % 2 : c % 6);
    }
    case P::x_ground_win: return h.style == Style::L19 || h.style == Style::Lib ? uint8_t(m % 2) : h.style == Style::Con ? 4 : h.style == Style::Pan ? 3 : h.style == Style::Rin ? 5 : 2;
    case P::x_door: return h.style == Style::Mod ? uint8_t(m % 2) : h.style == Style::Pan ? 2 : h.style == Style::L19 || h.style == Style::Lib ? uint8_t(3 + m % 2) : h.style == Style::Con ? uint8_t(5 + m % 2) : 7;
    case P::x_gate: return uint8_t(m % 2 + 2 * (c % 2));
    case P::m_rin_win: return uint8_t(c % 4);
    case P::x_sign: return uint8_t((c >> 4) % 8);
    case P::x_ac: case P::x_laundry: case P::x_skylight: case P::x_aerial: case P::x_dormer: case P::x_canopy: return uint8_t(c % uint32_t(info(part).variants));
    default: return uint8_t(m % uint32_t(std::max(1, info(part).variants)));       // one kind for the whole house
  }
}
double loggiaDepth(Part p) { return p == P::b_mod_loggia || p == P::b_pan_loggia || p == P::m_con_loggia ? 1.25 : 0; }

struct Spot { double x, y, yaw; };
Spot at(const Building& b, const Line& l, double u, double out = 0) {
  double q = u; const Edge* e = nullptr;
  for (size_t k = 0; k < l.seg.size(); ++k) { e = &b.e[size_t(l.seg[k])]; if (q <= e->L || k + 1 == l.seg.size()) break; q -= e->L; }
  return {e->a.x + e->u.x * q + e->n.x * out, e->a.y + e->u.y * q + e->n.y * out, std::atan2(e->u.y, e->u.x)};
}
struct Plan { double m, bw; int n; };                              // how a wall is divided into bays
Plan divide(const Rule& s, double L) { const double m = std::min(s.m, L * .2); const int n = std::max(1, roundEven((L - 2 * m) / s.bay)); return {m, (L - 2 * m) / n, n}; }
bool deepColumn(const Rule& s, const Building& b, const Line& l, int j) { return s.deep != none && (l.kind == Side::Front || b.style == Style::Pan) && Dice(b.id, j).random() < s.deepShare; }
bool gable(const Building& b, const Line& l) { return b.style == Style::Pan && l.L < 16 && l.kind == Side::Side && l.L < b.len * .7; }
int mainLine(const Building& b) {                                  // the widest front on the biggest street gets the door
  int best = -1; double most = -1;
  for (size_t i = 0; i < b.f.size(); ++i) if (b.f[i].kind == Side::Front) { const double v = b.f[i].L * (1 + b.f[i].cls); if (v > most) { most = v; best = int(i); } }
  return best;
}
}  // namespace

// ---------------------------------------------------------------- pieces
void pieces(City city, const Building& b, std::vector<Piece>& out, Options o) {
  if (b.fam != Fam::None || (city == City::Bucharest && !o.asPrototype && b.style == Style::Small && b.own)) { pieces3(b, out); return; }
  const bool plain = o.asPrototype; Rule mine; const Rule* s = own(b, mine); const House h = decide(city, b); const double H = height(city, b);
  uint32_t count = 0;
  const auto add = [&](Part k, int line, double x, double y, double z, double yaw, double su, double sz, int col, int storey) -> Piece& {
    Piece p; p.part = k; p.line = uint16_t(line); p.x = x; p.y = y; p.z = z; p.yaw = yaw; p.scaleU = su; p.scaleZ = sz; p.look = h.look;
    const uint32_t c = mix(h.id, 100 + uint32_t(line), uint32_t(col), uint32_t(storey) * 64 + uint32_t(k)), c2 = mix(h.id, c, ++count);
    p.variant = uint8_t(std::min(int(variantOf(h, k, col + line * 100, storey, c)), info(k).variants - 1)); if (!plain) p.variant = ajar(k, p.variant, c);
    p.look.frame = frameOf(h, c >> 7); p.look.room = uint8_t(c2 >> 8); p.look.seed = uint8_t(c2 >> 16);
    const bool shop = k == P::x_shop || k == P::x_sign || k == P::x_canopy; if (shop) { p.look.room = uint8_t(mix(h.id, 40, uint32_t(line), uint32_t(col))); p.look.frame = uint8_t(mix(h.id, 41, uint32_t(col)) % 6); }
    p.look.lit = uint8_t(shop ? 200 + c2 % 56 : (c2 >> 3) % 100 < 38 ? 60 + (c2 >> 10) % 150 : 0);
    out.push_back(p); return out.back();
  };
  if (!s) { if (b.style == Style::Small) for (const Line& l : b.f) if (l.kind == Side::Front || l.kind == Side::Side) { add(P::x_shed, 0, b.c.x, b.c.y, 0, 0, 1, 1, 0, 0); break; } return; }
  const int lv = b.lv, main = mainLine(b); Dice r(b.id, "pieces"), alt(b.id, "mix"); const double g = s->g, sh = s->h; const Part base = pick(s->cell, s->cells, alt);
  const bool milan = city == City::Milan, shops = (b.shopHabit >= 0 ? b.shopHabit > 0 : b.road >= 2 || b.shops > 0 || (b.road == 1 && alt.random() < (milan ? .75 : .45))) && b.style != Style::Neo && b.style != Style::Out && b.style != Style::Ind && b.style != Style::Pub && b.style != Style::Tow && lv >= 2 && (b.set < 12 || b.shops > 0);
  const Part second = s->cells > 1 && (s->cell[1].part == P::m_lib_balc || s->cell[1].part == P::x_tow_balc || s->cell[1].part == P::b_neo_arch) ? s->cell[1].part : none;
  std::vector<char> deep, balc;
  for (size_t li = 0; li < b.f.size(); ++li) {
    const Line& l = b.f[li]; const int i = int(li); const double L = l.L; if (l.kind == Side::Rear) continue;
    const auto put = [&](Part k, double u, double z, double wu, double hz, int col, int storey, double n = 0) -> Piece& {
      const PartInfo& f = info(k); Spot q = at(b, l, u, n);
      if (!plain && n == 0 && wu > .5 && l.seg.size() > 1) {        // where the wall bends a little inside a bay, span it from end to end so that no gap opens between bays
        const Spot p0 = at(b, l, std::max(0., u - wu / 2)), p1 = at(b, l, std::min(L, u + wu / 2));
        if (p0.yaw != p1.yaw) { const double c = dist({p0.x, p0.y}, {p1.x, p1.y}); if (c > wu * .9) { q = {(p0.x + p1.x) / 2, (p0.y + p1.y) / 2, std::atan2(p1.y - p0.y, p1.x - p0.x)}; wu = c; } }
      }
      if (!plain && n == 0 && wu > .5) wu += .012;                   // places are kept in centimetres: a hair of overlap, or the lit wall behind shines through the joints at night
      return add(k, i, q.x, q.y, z, q.yaw, wu / f.w, hz / f.h, col, storey);
    };
    if (l.kind == Side::Party) { if (l.nb >= 0 && H - l.nbTop > 1.2 && L > 1) put(P::x_blind, L / 2, std::max(0., l.nbTop - .5), L, H - l.nbTop + .5, 0, 0); continue; }
    if (L < 1.7) { put(P::x_pier, L / 2, 0, L, H, 0, 0); continue; }
    if (gable(b, l)) { Piece& q = put(P::x_blind, L / 2, 0, L, H, 0, 0); if (!plain && !h.redone) q.look.surface = 2; continue; }   // bare panels with their joints; insulated ones are smooth
    const Plan pl = divide(*s, L); const int n = pl.n; const double m = pl.m, bw = pl.bw; const bool f = l.kind == Side::Front;
    for (const double u : {m / 2, L - m / 2}) {
      if (s->quoin && f && m > .3) for (int z = 0; z < lv; ++z) put(P::x_quoin, u, z ? g + (z - 1) * sh : 0, m, z ? sh : g, u > L / 2, z);
      else put(P::x_pier, u, 0, m, H, u > L / 2, 0);
    }
    const int door = i == main ? (n < 9 ? n / 2 : n / 3) : -1; const bool many = n >= 9 && (b.style == Style::Pan || b.style == Style::Con || b.style == Style::New);
    const auto isDoor = [&](int k) { return door >= 0 && (k == door || (many && k % 9 == door % 9)); };
    deep.assign(size_t(n), 0); balc.assign(size_t(n), 0);
    for (int j = 0; j < n; ++j) { deep[size_t(j)] = deepColumn(*s, b, l, j); balc[size_t(j)] = s->pb > 0 && Dice(b.id, 1000 + j).random() < s->pb * 1.6; }
    const bool shop = f && shops;
    // Shops take one to three bays: one trade, one front, one long sign, one awning. Two neighbours never sell the same.
    struct Trade { Part part = P::x_ground_win; uint8_t room = 0, frame = 0, variant = 0; }; std::vector<Trade> trade(shop && !plain ? size_t(n) : 0);
    if (!trade.empty()) for (int k = 0, before = -1; k < n;) {
      if (isDoor(k)) { ++k; continue; }
      const uint32_t c = mix(h.id, 42, uint32_t(li), uint32_t(k)), c2 = mix(h.id, c); int wide = c % 100 < 30 ? 1 : c % 100 < 75 ? 2 : 3; if (bw > 4) wide = std::min(wide, 2);
      int e = k; while (e < n && e - k < wide && !isDoor(e)) ++e;
      int what = int((c >> 8) % 16); if (before >= 0 && what == before) what = (what + 5) % 16; before = what;
      Trade q; q.room = uint8_t(uint32_t(what) + 16 * ((c >> 16) % 16)); q.frame = uint8_t(c2 % 6); const uint32_t state = (c2 >> 8) % 100; q.part = state < 82 ? P::x_shop : state < 94 ? P::x_shop_shut : P::x_shop_empty; q.variant = variantOf(h, q.part, k, 0, c2);
      for (int j = k; j < e; ++j) trade[size_t(j)] = q;
      const auto dress = [&](Part part, double z, double tall) { const bool straight = l.seg.size() == 1; Piece& p = put(part, straight ? m + (k + e) * .5 * bw : m + ((k + e) / 2 + .5) * bw, z, straight ? (e - k) * bw - .16 : bw * .94, tall, k, 0); p.look.room = q.room; p.look.frame = q.frame; if (q.part != P::x_shop) p.look.lit = 0; };
      if (state < 90) dress(P::x_sign, g - .95, .55);   // under the brackets of the balconies
      if (state < 82 && (c2 >> 16) % 100 < (milan ? 34u : 18u)) dress(P::x_canopy, g - 1.42, .8);
      k = e;
    }
    for (int k = 0; k < n; ++k) {                                   // ground floor
      const double u = m + (k + .5) * bw; Part j;
      static const Choice kinds[] = {{P::x_shop, .8}, {P::x_shop_shut, .13}, {P::x_shop_empty, .07}};
      if (isDoor(k)) j = (b.style == Style::Lib || b.style == Style::L19 || b.style == Style::Rin) && n >= 5 ? P::x_gate : P::x_door;
      else if (shop) j = plain ? pick(kinds, 3, r) : trade[size_t(k)].part;
      else if (b.style == Style::Glass || b.style == Style::Tow) j = P::x_glass;
      else if (b.style == Style::Ind) j = (k * 7 + b.id) % 5 == 0 ? P::m_ind_gate : P::m_ind_win;
      else if (b.style == Style::Pub) j = P::x_public;
      else if (b.style == Style::Neo || b.style == Style::Out) j = base;
      else if (b.style == Style::Pan && !f) j = P::b_pan_win;
      else j = P::x_ground_win;
      Piece& q = put(j, u, 0, bw, g, k, 0); if (!trade.empty() && !isDoor(k)) { const Trade& t = trade[size_t(k)]; q.look.room = t.room; q.look.frame = t.frame; q.variant = uint8_t(std::min<int>(t.variant, info(j).variants - 1)); }
      if (plain && j == P::x_shop) { put(P::x_sign, u, g - .75, bw * .94, .6, k, 0); if (r.random() < (milan ? .22 : .12)) put(P::x_canopy, u, g - 1.3, bw * .95, .8, k, 0); }
    }
    for (int z = 1; z < lv; ++z) {
      const double z0 = g + (z - 1) * sh;
      for (int j = 0; j < n; ++j) {
        const double u = m + (j + .5) * bw; Part c = base; const bool bal = balc[size_t(j)];
        if (deep[size_t(j)]) c = s->deep; else if (isDoor(j) && s->stair) c = P::b_pan_stair; else if (second != none && (bal || (z == 1 && j == n / 2))) c = second;
        put(c, u, z0, bw, sh, j, z);
        if (s->balcs && bal && f && !(s->deep != none && c == s->deep)) { Dice q(b.id, "b"); put(pick(s->balc, s->balcs, q), u, z0, bw, info(P::x_balc_plain).h, j, z); }
        if (r.random() < s->ac) put(P::x_ac, u + bw * .32, z0 + .3, .8, .6, j, z);
        if ((c == P::b_pan_loggia || c == P::m_con_loggia || c == P::b_mod_loggia) && r.random() < .3) put(P::x_laundry, u, z0 + .9, 1.6, 1, j, z);
      }
    }
    for (int t = 0; t < s->tops; ++t) {
      const Part tp = s->top[t]; const double z0 = H - .6 + (tp == P::x_parapet && s->tops == 2 ? .3 : 0);
      for (int j = 0; j < n; ++j) put(tp, (j + .5) * L / n, z0, L / n, tp == P::x_parapet ? H + .9 - z0 : info(tp).h, j, t);
    }
    if (f && b.style != Style::Glass && b.style != Style::Tow) { put(P::x_downpipe, .12, 0, .15, H, 0, 0); if (L > 14) put(P::x_downpipe, L - .12, 0, .15, H, 1, 0); }
    if (f && !milan && (b.style == Style::Mod || b.style == Style::Ecl || b.style == Style::Pan) && r.random() < .45) put(P::x_cables, L / 2, g + .1, L * .8, .4, 0, 0);
    if (f && (s->roof == Rule::Hip || s->roof == Rule::Tile) && (b.style == Style::Ecl || b.style == Style::Lib || b.style == Style::L19 || b.style == Style::Neo) && Dice(b.id, "dorm").random() < .4)
      for (int j = 1; j < n; j += plain ? 3 : 2 + int(h.make / 17 % 2)) {
        if (plain) put(P::x_dormer, m + (j + .5) * bw, H + .3, 1.6, 1.8, j, 0);
        else if (b.wid > 7 && j + 1 < n) put(P::x_dormer, m + (j + .5) * bw, H + .28 + 1.2 * pitchOf(kindOfRoof(*s, b)) - .08, 1.3, 1.45, j, 0, -.9);   // in the slope, a step back from the gutter
      }
    if (!plain && (f || (l.kind == Side::Side && l.gap < 14))) for (int j = 0, e = std::max(1, int(std::ceil(L / 6))); j < e; ++j) put(P::x_foot, (j + .5) * L / e, .13, L / e, info(P::x_foot).h, j, 0);   // grit and leaves on the pavement along the wall
    if (!plain && !milan && f && !shop && l.seg.size() == 1 && L > 5 && (b.style == Style::Ecl || b.style == Style::Neo || b.style == Style::Out || b.style == Style::Mod) && mix(h.id, 53) % 100 < 45) {   // Bucharest: the gas pipe runs outside, above the ground-floor windows
      const double tall = (g - .3) / 2.45 * info(P::x_gas).h, to = L - .3; put(P::x_gas, .45, 0, 3, tall, 0, 0).variant = 1;
      for (int j = 0, e = std::max(1, int(std::ceil((to - .45) / 7))); j < e; ++j) put(P::x_gas, .45 + (j + .5) * (to - .45) / e, 0, (to - .45) / e, tall, j + 1, 0);
    }
    if ((s->garden && f && l.d > 8) || (!milan && (b.style == Style::Neo || b.style == Style::Out) && f)) {
      const double way = plain ? 0 : l.gap - 2.4;                    // the fence stands at the back of the pavement; without a front garden there is none
      if (plain || way > 1) for (int j = 0, e = std::max(1, roundEven(L / 2.5)); j < e; ++j) put(P::x_fence, (j + .5) * 2.5, 0, 2.5, 1.7, j, 0, std::min(way, 9.));
    }
  }
  bool seen = false; for (const Line& l : b.f) seen |= l.kind == Side::Front || l.kind == Side::Side;
  if (!seen) return;
  std::vector<Part> top; const double a = b.area; const auto times = [&](Part k, int n) { for (int i = 0; i < n; ++i) top.push_back(k); };
  if (s->roof == Rule::Flat && lv >= 4) { times(P::x_hut, std::max(1, roundEven(a / 450))); times(P::x_vent, roundEven(a / 110)); times(P::x_aerial, 1 + (r.random() < .5)); }
  else if (s->roof == Rule::Flat || s->roof == Rule::Shed) times(P::x_vent, roundEven(a / 150));
  else { times(P::x_chimney, std::max(1, roundEven(a / 90))); times(P::x_skylight, roundEven(a / 140)); if (!plain) times(P::x_aerial, 1 + (a > 220) + (a > 500)); }
  int k = 0;
  for (Part q : top) {
    const double x = b.c.x + r.uniform(-.3, .3) * b.wid, y = b.c.y + r.uniform(-.3, .3) * b.wid;
    if (plain) { add(q, 0, x, y, H, 0, 1, 1, k++, 0); continue; }
    if (!inside(b.p, x, y)) continue;                                // L-shaped houses: the middle may lie in the yard
    const double yaw = main >= 0 ? std::atan2(b.f[size_t(main)].u.y, b.f[size_t(main)].u.x) : 0;
    double z = H - .3; if (s->roof == Rule::Hip || s->roof == Rule::Tile) { double in = 1e9; for (const Edge& e : b.e) if (e.L > .3) { const double t = std::clamp((x - e.a.x) * e.u.x + (y - e.a.y) * e.u.y, 0., e.L); in = std::min(in, std::hypot(x - e.a.x - e.u.x * t, y - e.a.y - e.u.y * t)); } if (q == P::x_skylight) continue; z = H + std::min(in, 4.) * .45 - .3; }
    add(q, 0, x, y, z, yaw, 1, 1, k++, 0);
  }
  if (b.style == Style::Pan || b.style == Style::Con) {
    if (plain) for (int i = 0; i < lv / 3; ++i) add(P::x_dish, 0, b.c.x, b.c.y, H * .6, 0, 1, 1, i, 0);
    else for (size_t li = 0; li < b.f.size(); ++li) {               // dishes hang on the wall beside a window, not inside the house
      const Line& l = b.f[li]; if (l.kind != Side::Front || l.L < 5) continue; const Plan pl = divide(*s, l.L);
      for (int i = 0; i < lv / 3; ++i) { const uint32_t c = mix(h.id, 60, uint32_t(li), uint32_t(i)); const int j = int(c % uint32_t(pl.n)), z = 1 + int((c >> 8) % uint32_t(std::max(1, lv - 1))); const Spot q = at(b, l, pl.m + (j + .06) * pl.bw); add(P::x_dish, int(li), q.x, q.y, g + (z - 1) * sh + 1.2, q.yaw, 1, 1, j, z); }
    }
  }
  if (!milan && b.road >= 3 && lv >= 7 && r.random() < .35) add(P::x_billboard, 0, b.c.x, b.c.y, H, 0, 1, 1, 0, 0);
}

// ---------------------------------------------------------------- bodies for light rays
void boxes(City city, const Building& b, std::vector<Box>& out) {
  if (b.fam != Fam::None) { boxes3(b, out); return; }
  Rule mine; const Rule* s = own(b, mine); const double H = height(city, b); const uint32_t wall = decide(city, b).look.wall; constexpr double kThick = .25, kBehind = .3;
  for (const Line& l : b.f) {
    if (l.L < 1.2) continue;
    const double back = l.kind == Side::Party || l.kind == Side::Rear ? 0 : kBehind;
    const auto slab = [&](double u0, double u1, double set, double z0, double z1) {
      const Spot q = at(b, l, (u0 + u1) / 2, -set); Box x; x.x = q.x; x.y = q.y; x.z = z0; x.yaw = q.yaw; x.length = u1 - u0; x.depth = kThick; x.height = z1 - z0; x.wall = wall; out.push_back(x);
    };
    double u = 0;                                                    // curved walls: one box per edge, otherwise one for the line
    if (l.seg.size() > 1) { for (int k : l.seg) { const Edge& e = b.e[size_t(k)]; slab(u, u + e.L, back, 0, H); u += e.L; } continue; }
    if (!s || s->deep == none || (l.kind != Side::Front && l.kind != Side::Side) || l.L < 1.7 || gable(b, l)) { slab(0, l.L, back, 0, H); continue; }
    const Plan pl = divide(*s, l.L); int from = 0; bool was = deepColumn(*s, b, l, 0);
    for (int j = 1; j <= pl.n; ++j) {                                // neighbouring columns of one kind share a box
      const bool now = j < pl.n && deepColumn(*s, b, l, j); if (j < pl.n && now == was) continue;
      const double u0 = from ? pl.m + from * pl.bw : 0, u1 = j == pl.n ? l.L : pl.m + j * pl.bw;
      if (was) { slab(u0, u1, back + loggiaDepth(s->deep), s->g, H); slab(u0, u1, back, 0, s->g); } else slab(u0, u1, back, 0, H);
      from = j; was = now;
    }
  }
  if (b.area > .8 * b.len * b.wid && b.f.size()) {                   // roughly a rectangle: one box as the roof
    size_t k = 0; for (size_t i = 1; i < b.f.size(); ++i) if (b.f[i].L > b.f[k].L) k = i;
    const V2 u = b.f[k].u; double lo[2] = {1e18, 1e18}, hi[2] = {-1e18, -1e18};
    for (const V2 p : b.p) { const double q[2] = {p.x * u.x + p.y * u.y, -p.x * u.y + p.y * u.x}; for (int i = 0; i < 2; ++i) { lo[i] = std::min(lo[i], q[i]); hi[i] = std::max(hi[i], q[i]); } }
    const double mu = (lo[0] + hi[0]) / 2; Box x; x.roof = true; x.x = mu * u.x - lo[1] * u.y; x.y = mu * u.y + lo[1] * u.x; x.z = H - .5; x.yaw = std::atan2(u.y, u.x); x.length = hi[0] - lo[0]; x.depth = hi[1] - lo[1]; x.height = .2; x.wall = 0x6a6660; out.push_back(x);
  }
}

// ---------------------------------------------------------------- roofs
namespace {
void cap(const std::vector<V2>& p, double z, uint8_t kind, Roof& r) {     // a flat face over any simple outline, by cutting ears
  std::vector<uint32_t> idx; const uint32_t base = uint32_t(r.v.size() / 3);
  for (size_t i = 0; i < p.size(); ++i) { r.v.insert(r.v.end(), {p[i].x, p[i].y, z}); idx.push_back(uint32_t(i)); }
  const auto tri = [&](uint32_t a, uint32_t b, uint32_t c) { r.i.insert(r.i.end(), {base + a, base + b, base + c}); r.kind.push_back(kind); };
  int guard = 0;
  while (idx.size() > 3 && ++guard < 4000) {
    bool hit = false;
    for (size_t k = 0; k < idx.size() && !hit; ++k) {
      const uint32_t i = idx[(k + idx.size() - 1) % idx.size()], j = idx[k], l = idx[(k + 1) % idx.size()]; if (turn(p[i], p[j], p[l]) <= 1e-9) continue;
      bool free = true; for (uint32_t m : idx) if (m != i && m != j && m != l && turn(p[i], p[j], p[m]) >= 0 && turn(p[j], p[l], p[m]) >= 0 && turn(p[l], p[i], p[m]) >= 0) { free = false; break; }
      if (!free) continue;
      tri(i, j, l); idx.erase(idx.begin() + long(k)); hit = true;
    }
    if (!hit) idx.erase(idx.begin());
  }
  if (idx.size() == 3) tri(idx[0], idx[1], idx[2]);
}
std::vector<V2> moved(const std::vector<V2>& p, double in) {          // the outline moved inwards by `in` (outwards if negative)
  std::vector<V2> q; const size_t n = p.size();
  for (size_t i = 0; i < n; ++i) {
    const V2 a = p[(i + n - 1) % n], b = p[i], c = p[(i + 1) % n]; const double l0 = std::max(1e-6, dist(a, b)), l1 = std::max(1e-6, dist(b, c));
    const V2 n0{-(b.y - a.y) / l0, (b.x - a.x) / l0}, n1{-(c.y - b.y) / l1, (c.x - b.x) / l1}; const double k = in / std::max(.35, 1 + n0.x * n1.x + n0.y * n1.y);
    q.push_back({b.x + (n0.x + n1.x) * k, b.y + (n0.y + n1.y) * k});
  }
  return q;
}
bool sound(const std::vector<V2>& p, const std::vector<V2>& q) {      // no edge turned round or crossed another
  const size_t n = p.size();
  for (size_t i = 0; i < n; ++i) { const V2 a = p[i], b = p[(i + 1) % n], c = q[i], d = q[(i + 1) % n]; if ((b.x - a.x) * (d.x - c.x) + (b.y - a.y) * (d.y - c.y) <= 0) return false; }
  for (size_t i = 0; i < n; ++i) for (size_t j = i + 2; j < n; ++j) if (!(i == 0 && j == n - 1) && cross(q[i], q[(i + 1) % n], q[j], q[(j + 1) % n])) return false;
  return true;
}
}  // namespace
void roof(City city, const Building& b, Roof& r) {
  if (b.fam != Fam::None) { roof3(b, r); return; }
  const Rule* s = rule(b.style); const double H = height(city, b); std::vector<V2> p;
  for (const Edge& e : b.e) if (e.L > .15) p.push_back(e.a);
  if (p.size() < 3) return;
  const bool pitched = s && (s->roof == Rule::Hip || s->roof == Rule::Tile);
  if (!pitched) { cap(p, H - .3, 0, r); return; }
  const uint8_t kind = kindOfRoof(*s, b); const double pitch = pitchOf(kind); std::vector<V2> outer = moved(p, -.3), inner; if (!sound(p, outer)) outer = p;
  double in = std::min(b.wid * .47, 6.5); while (in > .4) { inner = moved(p, in); if (sound(p, inner)) break; in *= .75; }
  if (in <= .4) { cap(p, H + .3, kind, r); return; }
  const uint32_t base = uint32_t(r.v.size() / 3), n = uint32_t(p.size()); const double z0 = H + .28, z1 = z0 + (in + .3) * pitch;
  for (uint32_t i = 0; i < n; ++i) r.v.insert(r.v.end(), {outer[i].x, outer[i].y, z0, inner[i].x, inner[i].y, z1});
  for (uint32_t i = 0; i < n; ++i) { const uint32_t k = (i + 1) % n; r.i.insert(r.i.end(), {base + 2 * i, base + 2 * k, base + 2 * k + 1, base + 2 * i, base + 2 * k + 1, base + 2 * i + 1}); r.kind.insert(r.kind.end(), {kind, kind}); }
  cap(inner, z1, kind, r);
}

Body body(City city, const Building& b) {
  Body o; Rule mine; const Rule* s = own(b, mine); const House h = decide(city, b); o.levels = uint8_t(std::min(255, b.lv)); o.style = bodyStyle(b.style); o.tint = uint8_t(b.tint); o.wear = h.look.wear; o.wall = h.look.wall;
  if (s) { o.ground = float(s->g); o.storey = float(s->h); o.bay = float(s->bay); o.plinth = b.style == Style::L19 || b.style == Style::Lib || b.style == Style::Ecl ? 1.f : .6f; }
  if (b.fam != Fam::None) body3(b, o);
  o.whoLevels = b.whoLevels; o.whoStyle = b.whoStyle; return o;
}
#include "Bucharest.inl"
}  // namespace citygen
