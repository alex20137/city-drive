// make_tiles <x.city> <city name> <out.tiles> [--box=x0,y0,x1,y1 in km] [--place=place.json ...] [--threads=4]
// Turns the packed map of a city into the ready picture tiles the game loads: ground with roads, kerbs, pavements and paint, walls, roofs,
// trees and the far skyline. Form of the file: core/include/citystream/Format.h. Build: see tools/build.sh.
// Map data (c) OpenStreetMap contributors, ODbL 1.0; the file made here is derived from it.
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <set>
#include <thread>
#include <unordered_map>
#include "ThirdParty/clipper/clipper.h"
#include "citystream/Format.h"
#include "city_in.h"
#include "earcut.h"
#include "houses.h"
#define CLOSEUP_PARTS
#include "closeup_place.h"
#include "roles.h"

using namespace citystream; using cityin::City; using cityin::P2; using Clipper2Lib::Path64; using Clipper2Lib::Paths64; using Clipper2Lib::Point64;
constexpr double kPi = 3.14159265358979323846; constexpr int64_t U = 200;   // units of the ground per metre: half centimetres
constexpr int64_t TILE = 256 * U; constexpr int TILECM = 25600;
struct V { double x, y; }; static V operator+(V a, V b) { return {a.x + b.x, a.y + b.y}; } static V operator-(V a, V b) { return {a.x - b.x, a.y - b.y}; } static V operator*(V a, double k) { return {a.x * k, a.y * k}; } static double len(V a) { return std::hypot(a.x, a.y); }
static V m(P2 p) { return {p.x / 100., p.y / 100.}; }
static uint32_t mix(uint64_t v) { v ^= v >> 33; v *= 0xff51afd7ed558ccdULL; v ^= v >> 33; v *= 0xc4ceb9fe1a85ec53ULL; return uint32_t(v ^ v >> 33); }

// ---------------------------------------------------------------- roads
enum StripKind : uint8_t { Car, Bus, BusCycle, Cycle, ParkAlong, ParkAngle, TramOnly, Hatched, Median, Shoulder };
enum Line : uint8_t { None, Dashed, Solid, DoubleSolid, SolidDashed, DashedSolid, Thick };
struct Strip { uint8_t kind, dir, arrow, line, who; double w; };
struct Way { const cityin::Road* r = nullptr; std::vector<V> p; std::vector<double> z; std::vector<uint32_t> node; std::vector<Strip> s; double w = 0, shift = 0, walkL = 0, walkR = 0; double cutA = 0, cutB = 0; int cls = 0; bool sett = false, bent = false; double length = 0;   // bent: somewhere above or below the ground
  bool flat(size_t k) const { return z[k - 1] == 0 && z[k] == 0; } };

static uint8_t arrowOf(const std::string& t) { uint8_t a = 0; const auto has = [&](const char* q) { return t.find(q) != std::string::npos; }; if (has("through")) a |= 2; if (has("slight_left")) a |= 8; else if (has("merge_to_left")) a |= 64; else if (has("reverse")) a |= 32; else if (has("left")) a |= 1; if (has("slight_right")) a |= 16; else if (has("merge_to_right")) a |= 128; else if (has("right")) a |= 4; return a; }
static std::vector<uint8_t> arrows(const std::string& t) { std::vector<uint8_t> v; if (t.empty()) return v; size_t a = 0; for (;;) { const size_t b = t.find('|', a); v.push_back(arrowOf(t.substr(a, b == std::string::npos ? b : b - a))); if (b == std::string::npos) break; a = b + 1; } return v; }

// Used where the map part has not said how a street is divided.
static void simpleStrips(const City& C, const cityin::Road& r, Way& w) {
  const bool one = r.flags & cityin::OneWay; const double lw = r.cls == 7 ? 3.6 : r.cls >= 2 ? 3.25 : 3.0; const uint8_t who = r.from & 3 ? 1 : 0;
  if (r.cls == 7) { w.s.push_back({Car, 2, 0, None, 1, lw}); return; }
  const auto park = [&](uint8_t k) { if (k == 2) w.s.push_back({ParkAlong, 2, 0, None, 0, 2.1}); if (k == 3 || k == 4) w.s.push_back({ParkAngle, 2, 0, None, 0, 4.6}); };
  const int F = std::max(1, int(r.lanes)), B = one ? 0 : std::max(1, int(r.lanesBack)); const auto fa = arrows(C.strings[r.turn]), ba = arrows(C.strings[r.turnBack]);
  const bool main = r.cls >= 2 && r.cls <= 6, paint = main && !(r.flags & cityin::NoPaint);
  park(r.parkL);
  if (one && r.flags & cityin::BusAgainst) w.s.push_back({BusCycle, 1, 0, Solid, 0, 3.2});
  for (int i = B; i-- > 0;) w.s.push_back({uint8_t(i >= B - r.busBack ? Bus : Car), 1, uint8_t(size_t(i) < ba.size() && int(ba.size()) == B ? ba[size_t(i)] : 0), uint8_t(!paint ? None : i ? (B - r.busBack == i ? Solid : Dashed) : B + F >= 4 ? DoubleSolid : Dashed), who, lw});
  // Seen the other way round, the lane next to the middle is the last of the opposite direction.
  for (int i = 0; i < F; ++i) w.s.push_back({uint8_t(i >= F - r.bus ? Bus : Car), 0, uint8_t(size_t(i) < fa.size() && int(fa.size()) == F ? fa[size_t(i)] : 0), uint8_t(!paint || i == F - 1 ? None : i + 1 == F - r.bus ? Solid : Dashed), who, lw});
  park(r.parkR);
}
static V along(const Way& w, double s, V* dir = nullptr) { for (size_t k = 1; k < w.p.size(); ++k) { const V d = w.p[k] - w.p[k - 1]; const double l = len(d); if (s <= l || k + 1 == w.p.size()) { if (dir) *dir = d * (1 / l); return w.p[k - 1] + d * (s / l); } s -= l; } return w.p.back(); }

struct Net {
  std::vector<Way> ways; std::vector<std::vector<std::pair<uint32_t, bool>>> ends;   // per point: ways that start (false) or end (true) there
  std::vector<std::vector<uint32_t>> through; std::vector<uint8_t> degree; std::vector<char> lights, dips;   // dips: a road goes down from this point
  std::vector<int32_t> way;   // road of the file -> way, or -1
  std::unordered_map<int64_t, std::vector<const cityin::Area*>> areas; std::unordered_map<int64_t, std::vector<std::pair<std::pair<V, double>, std::pair<V, double>>>> railsAt;
  std::unordered_map<int64_t, std::vector<uint32_t>> cell;                             // tile -> ways near it
};
static int64_t cellOf(int x, int y) { return int64_t(x) << 32 ^ uint32_t(y); }
static Net network(const City& C) {
  Net N; N.ends.resize(C.nodes.size()); N.through.resize(C.nodes.size()); N.degree.resize(C.nodes.size()); N.lights.resize(C.nodes.size()); N.dips.resize(C.nodes.size()); N.way.assign(C.roads.size(), -1);
  for (auto& k : C.marks) if (k.kind == 1) N.lights[k.node] = 1;
  for (auto& [k, v] : C.areas) for (auto& a : v) { int32_t x0 = INT32_MAX, y0 = x0, x1 = INT32_MIN, y1 = x1; for (auto& p : a.p) { x0 = std::min(x0, p.x); x1 = std::max(x1, p.x); y0 = std::min(y0, p.y); y1 = std::max(y1, p.y); } for (int x = int(std::floor(x0 / double(TILECM))); x <= int(std::floor(x1 / double(TILECM))); ++x) for (int y = int(std::floor(y0 / double(TILECM))); y <= int(std::floor(y1 / double(TILECM))); ++y) N.areas[cellOf(x, y)].push_back(&a); }
  for (auto& r : C.rails) for (size_t k = 1; k < r.n.size(); ++k) { const V a = m(C.nodes[r.n[k - 1]]), b = m(C.nodes[r.n[k]]); const auto z = [&](uint32_t n) { return C.z.empty() ? 0. : C.z[n] / 100.; }; for (int x = int(std::floor(std::min(a.x, b.x) / kTile)); x <= int(std::floor(std::max(a.x, b.x) / kTile)); ++x) for (int y = int(std::floor(std::min(a.y, b.y) / kTile)); y <= int(std::floor(std::max(a.y, b.y) / kTile)); ++y) N.railsAt[cellOf(x, y)].push_back({{a, z(r.n[k - 1])}, {b, z(r.n[k])}}); }
  static const double walk[] = {1.2, 1.7, 2.6, 3.2, 3.8, 2.5, 0, 0, 1.5};
  for (size_t i = 0; i < C.roads.size(); ++i) {
    const auto& r = C.roads[i]; if (r.cls > 8 || (r.cls > 6 && (r.flags & cityin::Tunnel || r.layer < 0))) continue; const auto own = C.course.find(uint32_t(i));
    Way w; w.r = &r; w.cls = r.cls; w.sett = r.surface == 1; for (size_t q = 0; q < r.n.size(); ++q) { const uint32_t n = r.n[q]; const V p = m(own == C.course.end() ? C.nodes[n] : own->second[q]); const double z = C.z.empty() ? 0 : C.z[n] / 100.; w.bent |= z != 0; if (!w.p.empty() && len(p - w.p.back()) < .05) { w.node.back() = n; w.z.back() = z; continue; } w.p.push_back(p); w.z.push_back(z); w.node.push_back(n); } if (w.p.size() < 2) continue;
    w.walkL = w.walkR = walk[r.cls];
    if (!C.cross.empty() && !C.cross[i].strips.empty()) { const auto& c = C.cross[i]; w.shift = c.shift / 100.; for (auto& s : c.strips) w.s.push_back({s.kind, s.dir, s.arrow, s.line, s.who, s.width * .05}); if (c.walkL != 255) w.walkL = c.walkL / 10.; if (c.walkR != 255) w.walkR = c.walkR / 10.; } else simpleStrips(C, r, w);
    for (auto& s : w.s) w.w += s.w; for (size_t k = 1; k < w.p.size(); ++k) w.length += len(w.p[k] - w.p[k - 1]);
    const uint32_t id = uint32_t(N.ways.size()); N.way[i] = int32_t(id); for (size_t k = 1; k < w.p.size(); ++k) if (w.z[k - 1] < 0 || w.z[k] < 0) N.dips[w.node[k - 1]] = N.dips[w.node[k]] = 1; N.ends[w.node.front()].push_back({id, false}); N.ends[w.node.back()].push_back({id, true}); for (size_t k = 1; k + 1 < w.node.size(); ++k) N.through[w.node[k]].push_back(id);
    std::set<int64_t> cs; for (size_t k = 1; k < w.p.size(); ++k) { const V a = w.p[k - 1], b = w.p[k]; const double g = 60; for (int x = int(std::floor((std::min(a.x, b.x) - g) / kTile)); x <= int(std::floor((std::max(a.x, b.x) + g) / kTile)); ++x) for (int y = int(std::floor((std::min(a.y, b.y) - g) / kTile)); y <= int(std::floor((std::max(a.y, b.y) + g) / kTile)); ++y) cs.insert(cellOf(x, y)); }
    for (int64_t c : cs) N.cell[c].push_back(id); N.ways.push_back(std::move(w));
  }
  // The pavement or parapet of a ramp or bridge must not lie on (or tear open) the street beside it: it ends where that street begins.
  for (uint32_t i = 0; i < N.ways.size(); ++i) if (N.ways[i].bent) for (int s : {-1, 1}) {
    Way& w = N.ways[i]; double& walk = s < 0 ? w.walkL : w.walkR; const double edge = w.w / 2 + s * w.shift; double room = walk;
    for (size_t k = 1; k < w.p.size() && room > .3; ++k) { if (w.flat(k)) continue; const V d = w.p[k] - w.p[k - 1]; const double l = len(d); const V u = d * (1 / l), out = V{u.y, -u.x} * double(s);
      for (double t = std::min(2., l / 2); t < l; t += 5) { const V p = w.p[k - 1] + u * t; const double z = w.z[k - 1] + (w.z[k] - w.z[k - 1]) * t / l; const auto c = N.cell.find(cellOf(int(std::floor(p.x / kTile)), int(std::floor(p.y / kTile)))); if (c == N.cell.end()) continue;
        for (uint32_t j : c->second) if (j != i) { const Way& o = N.ways[j]; for (size_t q = 1; q < o.p.size(); ++q) { const V a = o.p[q - 1], e = o.p[q] - a; const double L = len(e); if (std::abs(e.x * u.y - e.y * u.x) > .35 * L) continue; const V g = p - a; const double f = (g.x * e.x + g.y * e.y) / L; if (f < 0 || f > L) continue;
          const double zo = o.z[q - 1] + (o.z[q] - o.z[q - 1]) * f / L, dz = z < 0 ? zo - z : std::abs(zo - z); if (dz < 1.2 || (z >= 0 && dz > 4.5)) continue;   // the same height: they join; far above: it passes over
          const V foot = a + e * (f / L), away = foot - p; const double side = (e.x * u.x + e.y * u.y) > 0 ? 1. : -1., x = away.x * out.x + away.y * out.y; if (x <= 0) continue; const double half = o.w / 2 - s * side * o.shift; room = std::min(room, x - half - edge - .3); } } } }
    walk = std::max(.3, room);
  }
  for (size_t n = 0; n < N.degree.size(); ++n) N.degree[n] = uint8_t(std::min<size_t>(255, N.ends[n].size() + 2 * N.through[n].size()));
  // Where the paint of a street stops before a junction: once it is clear of the streets that cross it.
  for (uint32_t i = 0; i < N.ways.size(); ++i) for (bool end : {false, true}) {
    Way& w = N.ways[i]; const uint32_t n = end ? w.node.back() : w.node.front(); if (N.degree[n] < 3) continue; const V d = end ? w.p[w.p.size() - 2] - w.p.back() : w.p[1] - w.p[0]; const double h = std::atan2(d.y, d.x); double cut = 0;
    const auto other = [&](uint32_t j, V q) { const Way& o = N.ways[j]; if (o.cls == 7) return; if (o.cls <= 1 && w.cls >= 2 && !N.lights[n]) return; const double a = std::abs(std::remainder(std::atan2(q.y, q.x) - h, 2 * kPi)), s = std::sin(a); if (s < .35) return; cut = std::max(cut, std::min(28., (o.w / 2 + w.w / 2 * std::abs(std::cos(a))) / s + 1.2)); };
    for (auto [j, e] : N.ends[n]) if (j != i) { const Way& o = N.ways[j]; other(j, e ? o.p[o.p.size() - 2] - o.p.back() : o.p[1] - o.p[0]); }
    for (uint32_t j : N.through[n]) { const Way& o = N.ways[j]; for (size_t k = 1; k + 1 < o.node.size(); ++k) if (o.node[k] == n) { other(j, o.p[k + 1] - o.p[k]); other(j, o.p[k - 1] - o.p[k]); } }
    (end ? w.cutB : w.cutA) = std::min(cut, w.length * .48);
  }
  return N;
}

// ---------------------------------------------------------------- polygons
static Paths64 op(Clipper2Lib::ClipType t, const Paths64& a, const Paths64& b) { Clipper2Lib::Clipper64 c; c.AddSubject(a); if (!b.empty()) c.AddClip(b); Paths64 r; c.Execute(t, Clipper2Lib::FillRule::NonZero, r); return r; }
static Paths64 unite(const Paths64& a) { return op(Clipper2Lib::ClipType::Union, a, {}); }
static Paths64 minus(const Paths64& a, const Paths64& b) { return b.empty() ? a : op(Clipper2Lib::ClipType::Difference, a, b); }
static Paths64 common(const Paths64& a, const Paths64& b) { return op(Clipper2Lib::ClipType::Intersection, a, b); }
static Paths64 grow(const Paths64& a, double metres, Clipper2Lib::JoinType j = Clipper2Lib::JoinType::Round) { if (a.empty()) return a; Clipper2Lib::ClipperOffset o(2.0, 4.0); o.SetRoundScaleFactors(1, 1, 2.6); o.AddPaths(a, j, Clipper2Lib::EndType::Polygon); return o.Execute(metres * U); }
static double areaOf(const Path64& p) { double a = 0; for (size_t i = 0, j = p.size() - 1; i < p.size(); j = i++) a += double(p[j].x) * double(p[i].y) - double(p[i].x) * double(p[j].y); return a / 2 / U / U; }
static Path64 rect(int64_t x0, int64_t y0, int64_t x1, int64_t y1) { return {Point64(x0, y0), Point64(x1, y0), Point64(x1, y1), Point64(x0, y1)}; }
static Point64 pt(V p) { return Point64(int64_t(std::llround(p.x * U)), int64_t(std::llround(p.y * U))); }
static Path64 forward(Path64 p) { if (areaOf(p) < 0) std::reverse(p.begin(), p.end()); return p; }

struct Out {   // one tile being filled
  std::vector<citystream::Vertex> v, pv; std::vector<uint32_t> bin[size_t(Ground::Count)], pbin[size_t(Paint::Count)]; std::vector<Wall> walls; std::vector<Building> buildings; std::vector<Tree> trees; std::vector<citystream::Sign> signs; int64_t cx = 0, cy = 0;
  std::unordered_map<uint64_t, uint32_t> seen;
  uint32_t corner(Point64 p, int z, uint8_t look, uint8_t turn) { const citystream::Vertex q{int16_t(p.x - cx), int16_t(p.y - cy), int16_t(z), look, turn}; uint64_t k; std::memcpy(&k, &q, 8); const auto [i, n] = seen.try_emplace(k, uint32_t(v.size())); if (n) v.push_back(q); return i->second; }
  static bool fits(double a) { return std::abs(a) <= 32767; }
};
static void collect(const Clipper2Lib::PolyPath64& node, const auto& each) { for (const auto* c : node) { std::vector<std::vector<ear::Pt>> rings(1); for (auto& p : c->Polygon()) rings[0].push_back({p.x, p.y}); for (const auto* h : *c) { rings.emplace_back(); for (auto& p : h->Polygon()) rings.back().push_back({p.x, p.y}); collect(*h, each); } each(rings); } }
static void fill(Out& o, const Paths64& region, Ground g, int z, uint8_t look) {
  if (region.empty()) return; Clipper2Lib::Clipper64 c; c.AddSubject(region); Clipper2Lib::PolyTree64 tree; Paths64 open; c.Execute(Clipper2Lib::ClipType::Union, Clipper2Lib::FillRule::NonZero, tree, open); ear::Cutter ears;
  collect(tree, [&](const std::vector<std::vector<ear::Pt>>& rings) { std::vector<ear::Pt> flat; for (auto& r : rings) flat.insert(flat.end(), r.begin(), r.end()); for (uint32_t i : ears.cut(rings)) o.bin[size_t(g)].push_back(o.corner(Point64(flat[i].x, flat[i].y), z, look, 255)); });
}

struct Quad { V a, b, c, d; };   // anticlockwise
static void ribbon(Paths64& to, const Way& w, double left, double right, const auto& near) {   // left and right of the drawn line, metres
  for (size_t k = 1; k < w.p.size(); ++k) { V a = w.p[k - 1], b = w.p[k]; if (!w.flat(k) || !near(a, b)) continue; const V d = (b - a) * (1 / len(b - a)), r{d.y, -d.x};
    if (k > 1 && w.flat(k - 1)) a = a - d * .15; if (k + 1 < w.p.size() && w.flat(k + 1)) b = b + d * .15;   // pieces overlap a little: at a point that is hardly a bend a slit stayed open, with a kerb across the lane
    to.push_back(forward({pt(a + r * right), pt(b + r * right), pt(b + r * -left), pt(a + r * -left)})); }
}
static void disc(Paths64& to, V c, double r) { Path64 p; const int n = std::clamp(int(r * 5), 10, 36); for (int i = 0; i < n; ++i) p.push_back(pt({c.x + r * std::cos(2 * kPi * i / n), c.y + r * std::sin(2 * kPi * i / n)})); to.push_back(forward(std::move(p))); }

struct Place { Paths64 outline; std::set<int64_t> gone; };


// Bridges, ramps, underpasses and tunnels: a strip of road at its own height with its own edges. What the ground has to leave open for them is in `hole`.
struct Raised {
  Out& o; const Net& N; int tx, ty; Paths64 hole, over;
  struct P3 { V p; double z; };
  static V side(const Way& w, size_t k, double off) {   // `off` metres right of the drawn line at point k, bends cut to a mitre
    const V a = k ? w.p[k] - w.p[k - 1] : w.p[1] - w.p[0], b = k + 1 < w.p.size() ? w.p[k + 1] - w.p[k] : a; const V u = a * (1 / len(a)), v = b * (1 / len(b)); V n{u.y + v.y, -(u.x + v.x)}; const double l = len(n); if (l < .2) return w.p[k] + V{u.y, -u.x} * off;
    n = n * (1 / l); return w.p[k] + n * (off * std::min(1.6, 1 / std::max(.1, n.x * u.y - n.y * u.x)));
  }
  void face(Ground g, uint8_t look, uint8_t turn, P3 a, P3 b, P3 c, P3 d) {   // anticlockwise from the side it is seen from
    const auto put = [&](P3 q) { const Point64 i = pt(q.p); o.v.push_back({int16_t(i.x - o.cx), int16_t(i.y - o.cy), int16_t(std::lround(q.z * 100)), look, turn}); return uint32_t(o.v.size() - 1); };
    const uint32_t i[] = {put(a), put(b), put(c), put(d)}; for (int q : {0, 1, 2, 0, 2, 3}) o.bin[size_t(g)].push_back(i[q]);
  }
  static uint8_t turnOf(V n) { return uint8_t(int(std::lround(std::atan2(n.y, n.x) / (2 * kPi) * 250) % 250 + 250) % 250); }
  void wall(V a, V b, double za0, double za1, double zb0, double zb1, V n) {   // seen from the side n points to
    if ((b.x - a.x) * n.y - (b.y - a.y) * n.x > 0) { std::swap(a, b); std::swap(za0, zb0); std::swap(za1, zb1); } face(Ground::Kerb, 0, turnOf(n), {a, za0}, {b, zb0}, {b, zb1}, {a, za1});
  }
  bool joined(uint32_t id, V p, double z) const {   // another carriageway at the same height is here
    const auto it = N.cell.find(cellOf(tx, ty)); if (it == N.cell.end()) return false;
    for (uint32_t j : it->second) if (j != id) { const Way& w = N.ways[j]; for (size_t k = 1; k < w.p.size(); ++k) { const V a = w.p[k - 1], d = w.p[k] - a, q = p - a; const double l = len(d), s = (q.x * d.x + q.y * d.y) / l, x = (q.x * d.y - q.y * d.x) / l; if (s < -1 || s > l + 1 || x < -w.w / 2 + w.shift - .2 || x > w.w / 2 + w.shift + .2) continue; if (std::abs(w.z[k - 1] + (w.z[k] - w.z[k - 1]) * std::clamp(s / l, 0., 1.) - z) < 1.2) return true; } }
    return false;
  }
  static double roof(double z) { return std::min(z + 5, -.62); }   // of a tunnel: never above the street that crosses over it
  bool mouth(V p) const {   // a ramp begins here, level with the street: no kerb in between
    const auto it = N.cell.find(cellOf(tx, ty)); if (it == N.cell.end()) return false;
    for (uint32_t j : it->second) { const Way& w = N.ways[j]; if (!w.bent) continue; for (size_t k = 1; k < w.p.size(); ++k) { if (w.flat(k)) continue; const V a = w.p[k - 1], d = w.p[k] - a, q = p - a; const double l = len(d), s = (q.x * d.x + q.y * d.y) / l, x = (q.x * d.y - q.y * d.x) / l; if (s < -.1 || s > l + .1 || x < -w.w / 2 + w.shift || x > w.w / 2 + w.shift) continue; if (std::abs(w.z[k - 1] + (w.z[k] - w.z[k - 1]) * std::clamp(s / l, 0., 1.)) < .3) return true; } }
    return false;
  }
  bool mine(V p) const { return std::floor(p.x / kTile) == tx && std::floor(p.y / kTile) == ty; }
  void all(const auto& near) {
    const auto it = N.cell.find(cellOf(tx, ty)); if (it == N.cell.end()) return; bool down = false;
    for (uint32_t id : it->second) {
      const Way& w = N.ways[id]; if (!w.bent) continue; const double L = -w.w / 2 + w.shift, R = w.w / 2 + w.shift, WL = L - std::max(.3, w.walkL), WR = R + std::max(.3, w.walkR); const bool tunnel = w.r->flags & cityin::Tunnel;
      for (size_t k = 1; k < w.p.size(); ++k) {
        if (w.flat(k) || !near(w.p[k - 1], w.p[k])) continue; const int n = std::max(1, int(std::ceil(len(w.p[k] - w.p[k - 1]) / 4))); const auto at = [&](double off, double t) { const V a = side(w, k - 1, off), b = side(w, k, off); return a + (b - a) * t; }; const auto high = [&](double t) { return w.z[k - 1] + (w.z[k] - w.z[k - 1]) * t; };
        for (int q = 0; q < n; ++q) {
          const double t0 = double(q) / n, t1 = double(q + 1) / n, z0 = high(t0), z1 = high(t1), zm = (z0 + z1) / 2; const bool deck = zm > 0, tube = tunnel && zm < -4;
          if (!deck && !tube) { down = true; hole.push_back(forward({pt(at(WR, t0)), pt(at(WR, t1)), pt(at(WL, t1)), pt(at(WL, t0))})); }
          if (!mine(at(0, (t0 + t1) / 2))) continue;
          face(w.sett ? Ground::Setts : Ground::Asphalt, 0, 255, {at(R, t0), z0}, {at(R, t1), z1}, {at(L, t1), z1}, {at(L, t0), z0}); const V ahead = at(0, t1) - at(0, t0); const V right{ahead.y / len(ahead), -ahead.x / len(ahead)};
          if (deck && zm > 3) face(Ground::Kerb, 0, 254, {at(WL, t0), z0 - 1}, {at(WL, t1), z1 - 1}, {at(WR, t1), z1 - 1}, {at(WR, t0), z0 - 1});
          if (tube) face(Ground::Kerb, 0, 254, {at(WL, t0), roof(z0)}, {at(WL, t1), roof(z1)}, {at(WR, t1), roof(z1)}, {at(WR, t0), roof(z0)});
          for (int s : {-1, 1}) {
            const double in = s < 0 ? L : R, out = s < 0 ? WL : WR, rim = out + s * .25; const V to = right * double(s), i0 = at(in, t0), i1 = at(in, t1), e0 = at(out, t0), e1 = at(out, t1); bool open = false; for (V q : {(i0 + i1 + e0 + e1) * .25, e0, e1, (e0 + e1) * .5, (i0 + e0) * .5, (i1 + e1) * .5}) open = open || joined(id, q, zm);
            if (open) { face(Ground::Asphalt, 0, 255, {s > 0 ? e0 : i0, z0 - .01}, {s > 0 ? e1 : i1, z1 - .01}, {s > 0 ? i1 : e1, z1 - .01}, {s > 0 ? i0 : e0, z0 - .01}); continue; }
            wall(i0, i1, z0, z0 + .13, z1, z1 + .13, to * -1.); face(Ground::Paving, 0, 255, {s > 0 ? e0 : i0, z0 + .13}, {s > 0 ? e1 : i1, z1 + .13}, {s > 0 ? i1 : e1, z1 + .13}, {s > 0 ? i0 : e0, z0 + .13});
            if (deck) { const V r0 = at(rim, t0), r1 = at(rim, t1); const double b0 = zm > 3 ? z0 - 1 : 0, b1 = zm > 3 ? z1 - 1 : 0; wall(e0, e1, z0 + .13, z0 + 1, z1 + .13, z1 + 1, to * -1.); wall(r0, r1, b0, z0 + 1, b1, z1 + 1, to); face(Ground::Kerb, 0, 255, {s > 0 ? r0 : e0, z0 + 1}, {s > 0 ? r1 : e1, z1 + 1}, {s > 0 ? e1 : r1, z1 + 1}, {s > 0 ? e0 : r0, z0 + 1}); }
            else wall(e0, e1, z0 + .13, tube ? roof(z0) : .13, z1 + .13, tube ? roof(z1) : .13, to * -1.);
          }
        }
      }
      for (bool last : {false, true}) {   // the next road of an underpass may be wider or narrower: close the step between their walls, or the sky shows through it
        const size_t k = last ? w.p.size() - 1 : 0; const uint32_t node = w.node[k]; if (w.z[k] > -.5 || !mine(w.p[k]) || N.ends[node].size() != 2 || !N.through[node].empty()) continue;
        const bool tube = tunnel && w.z[k] < -4; for (int s : {-1, 1}) { const double out = s < 0 ? WL : WR; const V a = side(w, k, out), b = side(w, k, out + s * 1.6); const V to = (last ? w.p[k - 1] - w.p[k] : w.p[1] - w.p[0]); if (joined(id, (a + b) * .5, w.z[k])) continue; const V n = to * (1 / len(to)); for (double f : {1., -1.}) wall(a, b, w.z[k], tube ? roof(w.z[k]) : .13, w.z[k], tube ? roof(w.z[k]) : .13, n * f); }
      }
      for (size_t k = 0; k < w.p.size(); ++k) if (w.z[k] != 0 && mine(w.p[k])) { double r = 0; for (auto [j, e] : N.ends[w.node[k]]) if (j != id) r = std::max(r, std::min(w.w, N.ways[j].w) / 2); for (uint32_t j : N.through[w.node[k]]) if (j != id) r = std::max(r, std::min(w.w, N.ways[j].w) / 2); if (r < .2) continue; const V c = w.p[k]; for (int q = 0; q < 16; q += 2) { const auto on = [&](int i) { return P3{c + V{std::cos(i * kPi / 8), std::sin(i * kPi / 8)} * r, w.z[k] - .005}; }; face(Ground::Asphalt, 0, 255, {c, w.z[k] - .005}, on(q), on(q + 1), on(q + 2)); } }
    }
    if (!down) return; hole = unite(hole);
    for (uint32_t id : it->second) { const Way& w = N.ways[id]; bool stays = w.r->layer >= 0; for (uint32_t n : w.node) stays &= !N.dips[n]; if (stays) ribbon(over, w, w.w / 2 - w.shift + w.walkL, w.w / 2 + w.shift + w.walkR, near); }
    over = common(unite(over), hole); hole = minus(hole, over);
  }
};

// Street lamps. The map hardly ever has them, so they are invented: every 30 m or so behind the kerb, on both sides of wide streets, never on
// a carriageway or in a house. Without them the city would be black at night.
static bool within(const std::vector<P2>& p, double x, double y) { bool in = false; for (size_t i = 0, j = p.size() - 1; i < p.size(); j = i++) if ((p[i].y > y) != (p[j].y > y) && x < double(p[j].x - p[i].x) * (y - p[i].y) / double(p[j].y - p[i].y) + p[i].x) in = !in; return in; }
#include "signs.h"
static void lamps(Out& o, const City& C, const Net& N, int tx, int ty, const Place& place, const Paths64& cut, const auto& onRoad) {
  const auto it = N.cell.find(cellOf(tx, ty)); if (it == N.cell.end()) return; std::vector<V> have;
  const auto put = [&](V p, V to) {   // `to`: from the lamp towards the street
    if (std::floor(p.x / kTile) != tx || std::floor(p.y / kTile) != ty || std::abs(p.x - (tx + .5) * kTile) > kTile / 2 - .4 || std::abs(p.y - (ty + .5) * kTile) > kTile / 2 - .4) return false; for (V d : {V{0, 0}, V{.45, 0}, V{-.45, 0}, V{0, .45}, V{0, -.45}}) if (onRoad(p + d)) return false;
    for (auto& g : place.outline) if (Clipper2Lib::PointInPolygon(pt(p), g) != Clipper2Lib::PointInPolygonResult::IsOutside) return false; for (auto& g : cut) if (Clipper2Lib::PointInPolygon(pt(p), g) != Clipper2Lib::PointInPolygonResult::IsOutside) return false;   // not in the air over an underpass
    for (V q : have) if (len(q - p) < 14) return false; if (roadsigns::nearSign(o, tx, ty, p, 1.2)) return false;
    for (int dx = -1; dx < 2; ++dx) for (int dy = -1; dy < 2; ++dy) if (const auto t = C.tiles.find({tx + dx, ty + dy}); t != C.tiles.end()) for (auto& h : t->second.houses) if (within(h.p, p.x * 100, p.y * 100)) return false;
    have.push_back(p); const double yaw = std::atan2(-to.x, -to.y) / (2 * kPi);   // the arm of the model looks to +y of the engine, whose y runs south
    o.trees.push_back({int16_t(std::lround((p.x - (tx + .5) * kTile) * 100)), int16_t(std::lround((p.y - (ty + .5) * kTile) * 100)), 2, uint8_t(int(std::lround(yaw * 256)) & 255), 128, 2}); return true; };
  for (uint32_t id : it->second) {
    const Way& w = N.ways[id]; if (w.cls >= 7 || w.bent || w.r->flags & cityin::Tunnel) continue; const double use = w.length - w.cutA - w.cutB, step = w.cls >= 2 ? 30 : 36; int n = int(use / step); const uint32_t r = mix(uint64_t(w.r->id) * 7 + 3); if (!n) { if (use < 8 || r % 1000 > use / step * 1000) continue; n = 1; }
    for (int i = 0; i < n; ++i) { V d; const V c = along(w, w.cutA + use * (i + .5) / n, &d); const V side{d.y, -d.x}; const double R = w.w / 2 + w.shift + .75, L = w.w / 2 - w.shift + .75;
      const bool right = put(c + side * R, side * -1); if ((w.w >= 13 && !(w.r->flags & cityin::OneWay)) || !right) put(c - side * L, side); }
  }
}

#include "street_things.h"
#include "motion_things.h"
#include "places.h"
static bool onStreet(const Net& N, int tx, int ty, V p) {   // a tree of the map that would stand in a lane, because the street is drawn wider than it is
  const auto c = N.cell.find(cellOf(tx, ty)); if (c == N.cell.end()) return false;
  for (uint32_t id : c->second) { const Way& w = N.ways[id]; for (size_t k = 1; k < w.p.size(); ++k) { if (!w.flat(k)) continue; const V a = w.p[k - 1], d = w.p[k] - a, q = p - a; const double l = len(d), s = (q.x * d.x + q.y * d.y) / l, x = (q.x * d.y - q.y * d.x) / l; if (s > -.5 && s < l + .5 && x > w.shift - w.w / 2 - .35 && x < w.shift + w.w / 2 + .35) return true; } }
  return false;
}

// The direction most of the streets of a tile have, or lie square to: paving is laid along it.
static uint8_t grain(const Net& N, int tx, int ty) {
  double c = 0, s = 0; if (const auto it = N.cell.find(cellOf(tx, ty)); it != N.cell.end()) for (uint32_t id : it->second) { const Way& w = N.ways[id]; if (w.cls > 6 || w.walkL + w.walkR <= 0) continue; for (size_t k = 1; k < w.p.size(); ++k) { const V d = w.p[k] - w.p[k - 1], q = (w.p[k] + w.p[k - 1]) * .5; if (std::abs(q.x / kTile - tx - .5) > .7 || std::abs(q.y / kTile - ty - .5) > .7) continue; const double a = 4 * std::atan2(d.y, d.x); c += len(d) * std::cos(a); s += len(d) * std::sin(a); } }
  return uint8_t(int(std::lround(std::atan2(s, c) / (2 * kPi) * kGrain) % kGrain + kGrain) % kGrain);
}
static void ground(Out& o, const City& C, const Net& N, int tx, int ty, const Place& place) {
  const int64_t x0 = tx * TILE, y0 = ty * TILE, M = 45 * U; const Paths64 tile{rect(x0, y0, x0 + TILE, y0 + TILE)}, wide{rect(x0 - M, y0 - M, x0 + TILE + M, y0 + TILE + M)};
  const double bx0 = double(x0 - M) / U - 30, by0 = double(y0 - M) / U - 30, bx1 = double(x0 + TILE + M) / U + 30, by1 = double(y0 + TILE + M) / U + 30;
  const auto near = [&](V a, V b) { return std::max(a.x, b.x) > bx0 && std::min(a.x, b.x) < bx1 && std::max(a.y, b.y) > by0 && std::min(a.y, b.y) < by1; };
  Paths64 road, walk, setts; const auto it = N.cell.find(cellOf(tx, ty));
  if (it != N.cell.end()) for (uint32_t id : it->second) {
    const Way& w = N.ways[id]; const double L = w.w / 2 - w.shift, R = w.w / 2 + w.shift; ribbon(road, w, L, R, near); if (w.sett) ribbon(setts, w, L, R, near); if (w.walkL + w.walkR > 0) ribbon(walk, w, L + w.walkL, R + w.walkR, near);
    for (size_t k = 0; k < w.p.size(); ++k) { const V p = w.p[k]; if (w.z[k] != 0 || !near(p, p)) continue; const bool tip = !k || k + 1 == w.p.size(); double r = w.w / 2;
      if (tip) { r = 0; for (auto [j, e] : N.ends[w.node[k]]) if (j != id) r = std::max(r, std::min(w.w, N.ways[j].w) / 2); for (uint32_t j : N.through[w.node[k]]) r = std::max(r, std::min(w.w, N.ways[j].w) / 2); }
      else { const V a = w.p[k] - w.p[k - 1], b = w.p[k + 1] - w.p[k]; if (std::abs(a.x * b.y - a.y * b.x) < .02 * len(a) * len(b)) r = 0; }
      V d; along(w, 0, &d); if (r > .2) { V q = p; if (w.shift != 0) { const V t = k ? w.p[k] - w.p[k - 1] : w.p[1] - w.p[0]; const double l = len(t); q = p + V{t.y / l, -t.x / l} * w.shift; } disc(road, q, r); if (w.sett) disc(setts, q, r); if (w.walkL + w.walkR > 0) disc(walk, q, r + std::min(w.walkL, w.walkR)); } }
  }
  road = common(unite(road), wide);
  if (!road.empty()) {   // rounded street corners: close the shape, but keep only the small pieces this adds, or narrow islands would vanish
    const Paths64 added = minus(grow(grow(road, 4.5), -4.5), road); Paths64 keep = road; std::vector<Path64> pieces; for (auto& p : added) { const double a = areaOf(p); if (a > .05 && a < 16) keep.push_back(p); } road = unite(keep);
    Paths64 solid; for (auto& p : road) if (areaOf(p) > 0 || areaOf(p) < -2.5) solid.push_back(p); road = unite(solid);
  }
  Paths64 free = tile; if (!place.outline.empty()) free = minus(tile, place.outline);
  Raised high{o, N, tx, ty, {}, {}}; high.all(near); free = minus(free, high.hole);
  const auto in = [](const Paths64& r, V q) { bool k = false; const Point64 i = pt(q); for (auto& p : r) k ^= Clipper2Lib::PointInPolygon(i, p) == Clipper2Lib::PointInPolygonResult::IsInside; return k; };
  for (auto& p : common(high.over, tile)) for (size_t i = 0; i < p.size(); ++i) { const V a{double(p[i].x) / U, double(p[i].y) / U}, b{double(p[(i + 1) % p.size()].x) / U, double(p[(i + 1) % p.size()].y) / U}; const double l = len(b - a); if (l < .05) continue; const V n{(b.y - a.y) / l, (a.x - b.x) / l}, c = (a + b) * .5; if (!in(high.hole, c + n * .1)) continue;   // the ground goes on
    const double top = in(road, c - n * .1) ? 0 : .13; high.wall(a, b, -.6, top, -.6, top, n); }   // edge and underside of the street that crosses above
  { const size_t from = o.bin[size_t(Ground::Kerb)].size(); Out under; under.cx = o.cx; under.cy = o.cy; fill(under, common(high.over, tile), Ground::Kerb, -60, 0); auto& i = under.bin[size_t(Ground::Kerb)]; const uint32_t b = uint32_t(o.v.size()); for (auto v : under.v) { v.turn = 254; o.v.push_back(v); } for (size_t q = 0; q + 2 < i.size(); q += 3) for (size_t e : {q, q + 2, q + 1}) o.bin[size_t(Ground::Kerb)].push_back(b + i[e]); (void)from; }
  const Paths64 kerbed = grow(road, .15, Clipper2Lib::JoinType::Miter); walk = minus(common(unite(walk), wide), kerbed); Paths64 green;
  if (N.areas.empty()) for (int dx = -1; dx < 2; ++dx) for (int dy = -1; dy < 2; ++dy) { const auto t = C.tiles.find({tx + dx, ty + dy}); if (t != C.tiles.end()) for (auto& g : t->second.green) { Path64 p; for (auto& q : g) p.push_back(Point64(q.x * 2ll, q.y * 2ll)); green.push_back(forward(p)); } }
  green = minus(minus(common(unite(green), free), kerbed), walk); const Paths64 here = common(road, free), stone = setts.empty() ? Paths64{} : common(unite(setts), here);
  fill(o, minus(here, stone), Ground::Asphalt, 0, 0); fill(o, stone, Ground::Setts, 0, 0); fill(o, common(minus(kerbed, road), free), Ground::Kerb, 13, grain(N, tx, ty)); fill(o, common(walk, free), Ground::Paving, 13, grain(N, tx, ty)); fill(o, green, Ground::Plain, 13, 3);
  Paths64 rest = minus(minus(minus(free, kerbed), walk), green);
  if (const auto a = N.areas.find(cellOf(tx, ty)); a != N.areas.end()) {   // what lies on top comes first
    static const std::pair<int, int> kOrder[] = {{2, 10}, {5, 13}, {8, 14}, {4, -1}, {0, 4}, {6, 12}, {3, 15}, {7, 11}, {1, 3}};   // kind of the map, colour number; -1 paving
    for (auto [kind, look] : kOrder) { Paths64 shape; for (const cityin::Area* t : a->second) if (t->kind == kind) { const auto path = [](const std::vector<P2>& q) { Path64 p; for (auto& v : q) p.push_back(Point64(v.x * 2ll, v.y * 2ll)); return p; }; Paths64 one{forward(path(t->p))}, holes; for (auto& g : t->holes) holes.push_back(forward(path(g))); one = minus(common(unite(one), tile), holes); shape.insert(shape.end(), one.begin(), one.end()); }
      if (shape.empty()) continue; const Paths64 here2 = common(unite(shape), rest); if (here2.empty()) continue; rest = minus(rest, here2); if (look < 0) fill(o, here2, Ground::Paving, 13, grain(N, tx, ty)); else fill(o, here2, Ground::Plain, 13, uint8_t(look)); }
  }
  // the face of the kerb, along every edge of the carriageway that is not a cut
  const auto cut = [&](Point64 a, Point64 b) { return (a.x == b.x && (a.x == x0 || a.x == x0 + TILE)) || (a.y == b.y && (a.y == y0 || a.y == y0 + TILE)); };
  const bool torn = !place.outline.empty() || !high.hole.empty(); const auto inside = [&](V q) { bool in = false; const Point64 i = pt(q); for (auto& p : road) in ^= Clipper2Lib::PointInPolygon(i, p) == Clipper2Lib::PointInPolygonResult::IsInside; return in; };
  for (auto& p : here) for (size_t i = 0; i < p.size(); ++i) { const Point64 a = p[i], b = p[(i + 1) % p.size()]; if (cut(a, b)) continue; { const V u{double(a.x) / U, double(a.y) / U}, v{double(b.x) / U, double(b.y) / U}; const double l = len(v - u); if (l > .3 && high.mouth((u + v) * .5 + V{(v.y - u.y) / l, (u.x - v.x) / l} * .25)) continue; } if (torn) { const V u{double(a.x) / U, double(a.y) / U}, v{double(b.x) / U, double(b.y) / U}; const double l = len(v - u); if (l < .02 || inside((u + v) * .5 + V{(v.y - u.y) / l, (u.x - v.x) / l} * .04)) continue; } const double h = std::atan2(double(b.y - a.y), double(b.x - a.x)) + kPi / 2; const uint8_t t = uint8_t(int(std::lround(h / (2 * kPi) * 250) % 250 + 250) % 250);
    const uint32_t k[] = {o.corner(b, 0, 0, t), o.corner(a, 0, 0, t), o.corner(a, 13, 0, t), o.corner(b, 13, 0, t)}; for (int q : {0, 1, 2, 0, 2, 3}) o.bin[size_t(Ground::Kerb)].push_back(k[q]); }
  // tram rails, flush with whatever they lie in
  if (const auto r = N.railsAt.find(cellOf(tx, ty)); r != N.railsAt.end()) for (const auto& [a, b] : r->second) { const double l = len(b.first - a.first); if (l < .05) continue; const V d = (b.first - a.first) * (1 / l), side{d.y, -d.x}; const int n = std::max(1, int(std::ceil(l / 12)));
    for (int q = 0; q < n; ++q) { const V p = a.first + d * (l * q / n), e = a.first + d * (l * (q + 1) / n), mid = (p + e) * .5; if (!high.mine(mid)) continue; bool gone = false; for (auto& g : place.outline) gone |= Clipper2Lib::PointInPolygon(pt(mid), g) != Clipper2Lib::PointInPolygonResult::IsOutside; if (gone) continue; const double z0 = a.second + (b.second - a.second) * q / n, z1 = a.second + (b.second - a.second) * (q + 1) / n, up = z0 != 0 || z1 != 0 || inside(mid) ? .01 : .14;
      for (double s : {-.72, .72}) high.face(Ground::Plain, 9, 255, {p + side * (s + .035), z0 + up}, {e + side * (s + .035), z1 + up}, {e + side * (s - .035), z1 + up}, {p + side * (s - .035), z0 + up}); } }
  const Paths64 open = grow(unite(high.hole), .5); roadsigns::stand(o, C, N, tx, ty, place, open, inside); placesgen::land(o, C, N, tx, ty, place, rest, kerbed, walk); lamps(o, C, N, tx, ty, place, open, inside);
}

// ---------------------------------------------------------------- paint
struct Painter {
  std::vector<std::vector<Quad>>* white; int tx, ty; Out* o; const Place* place; const Way* on = nullptr;   // the road painted on, for its height
  double high(V p) const { double z = 0, best = 1e9; if (on && on->bent) for (size_t k = 1; k < on->p.size(); ++k) { const V a = on->p[k - 1], d = on->p[k] - a, q = p - a; const double l = len(d), s = std::clamp((q.x * d.x + q.y * d.y) / l, 0., l), e = len(q - d * (s / l)); if (e < best) { best = e; z = on->z[k - 1] + (on->z[k] - on->z[k - 1]) * s / l; } } return z; }
  void quad(Paint g, V a, V b, V c, V d) {   // anticlockwise
    const V k = (a + c) * .5; if (std::floor(k.x / kTile) != tx || std::floor(k.y / kTile) != ty) return;
    if (!place->outline.empty()) for (auto& p : place->outline) if (Clipper2Lib::PointInPolygon(pt(k), p) != Clipper2Lib::PointInPolygonResult::IsOutside) return;
    const auto put = [&](V p, uint8_t look, uint8_t turn) { const Point64 q = pt(p); o->pv.push_back({int16_t(q.x - o->cx), int16_t(q.y - o->cy), int16_t(std::lround(high(p) * 100)), look, turn}); return uint32_t(o->pv.size() - 1); }; const uint32_t i[] = {put(a, 250, 0), put(b, 250, 250), put(c, 0, 250), put(d, 0, 0)}; for (int q : {0, 1, 2, 0, 2, 3}) o->pbin[size_t(g)].push_back(i[q]);
  }
  // A strip that lies flat on the road from s0 to s1 along the way and from `left` to `right` of the drawn line; number(s, right?) gives the two numbers of a corner.
  // It has a corner at every point of the way and at least every `step` metres.
  void strip(const Way& w, Paint g, double s0, double s1, double left, double right, double step, std::vector<double> stops, const auto& number) {
    if (s1 - s0 < .3) return; struct At { double s; size_t k; }; std::vector<double> on{0}; for (size_t k = 1; k < w.p.size(); ++k) on.push_back(on.back() + len(w.p[k] - w.p[k - 1]));
    std::vector<At> at{{s0, 0}, {s1, 0}}; for (double q : stops) if (q > s0 + .05 && q < s1 - .05) at.push_back({q, 0}); for (double q = std::ceil(s0 / step + .01) * step; q < s1 - .05; q += step) at.push_back({q, 0}); for (size_t k = 1; k + 1 < on.size(); ++k) if (on[k] > s0 + .05 && on[k] < s1 - .05) at.push_back({on[k], k});
    std::sort(at.begin(), at.end(), [](auto& a, auto& b) { return a.s < b.s; }); at.erase(std::unique(at.begin(), at.end(), [](auto& a, auto& b) { return b.s - a.s < .04 && !b.k; }), at.end());
    const auto spot = [&](const At& q, double off) { if (q.k) return Raised::side(w, q.k, off); V d; const V p = along(w, q.s, &d); return p + V{d.y, -d.x} * off; };
    for (size_t i = 1; i < at.size(); ++i) { const At &a = at[i - 1], &b = at[i]; const V p[] = {spot(a, right), spot(b, right), spot(b, left), spot(a, left)}; const V k = (p[0] + p[2]) * .5; if (std::floor(k.x / kTile) != tx || std::floor(k.y / kTile) != ty) continue;
      uint32_t n[4]; for (int c = 0; c < 4; ++c) { const bool late = c == 1 || c == 2; const auto [look, turn] = number(late ? b.s : a.s, c < 2, late); const Point64 q = pt(p[c]); n[c] = uint32_t(o->pv.size()); if (!Out::fits(double(q.x - o->cx)) || !Out::fits(double(q.y - o->cy))) return; o->pv.push_back({int16_t(q.x - o->cx), int16_t(q.y - o->cy), int16_t(std::lround(high(p[c]) * 100)), look, turn}); }
      for (int q : {0, 1, 2, 0, 2, 3}) o->pbin[size_t(g)].push_back(n[q]); }
  }
  // What wheels, weather and road works have left on a street (see Paint::Lane in Format.h). Nothing of it is on the map; it is drawn by lot from the number of the street.
  void worn(const Way& w, uint32_t id) {
    const double a = w.cutA, b = w.length - w.cutB, L = -w.w / 2 + w.shift, R = w.w / 2 + w.shift; if (b - a < 1.5 || w.w < 2) return; const auto lot = [&](uint32_t k) { return mix(uint64_t(w.r->id) * 977 + k) % 1000 / 1000.; }; const auto same = [&](uint32_t k) { return mix(uint64_t(w.r->name ? w.r->name : uint32_t(w.r->id)) * 641 + k) % 1000 / 1000.; };
    if (w.sett) { if (w.w < 25) strip(w, Paint::Setts, a, b, L, R, 3.2, {}, [&](double s, bool right, bool late) { const double r = std::fmod(s + .001, 3.2) - .001; return std::pair(uint8_t(std::lround(128 + (right ? 1 : -1) * w.w * 5)), uint8_t(std::lround((late && r < .01 ? 3.2 : std::max(0., r)) * 40))); }); return; }
    const double in = w.cutA > .5 ? 7 : 0, out = w.cutB > .5 ? 7 : 0, busy = w.cls >= 2 ? 15 : w.cls == 1 ? 9 : 5; const auto much = [&](double s) { double k = 1; if (in > 0) k = std::min(k, (s - a) / in); if (out > 0) k = std::min(k, (b - s) / out); return std::max(0., k); };
    constexpr double G = .6; double x = L; for (size_t i = 0; i < w.s.size(); ++i) { const Strip& s = w.s[i]; const double x0 = x, x1 = x += s.w; const bool wheels = s.kind <= BusCycle && s.w > 2.3; const int wide = !wheels ? 0 : s.w < 3.15 ? 1 : s.w < 3.5 ? 2 : 3;
      int kind = wide + (same(uint32_t(i) * 7 + 1) < (wheels ? .45 : .15) ? 4 : 0) + (i + 1 < w.s.size() && same(uint32_t(i) * 7 + 2) < .6 ? 8 : 0); if (kind == 15) kind = 11; const double strong = !wheels ? 15 : s.kind == Car ? busy : 15;
      const double l = i ? x0 : x0 + G, r = i + 1 < w.s.size() ? x1 : x1 - G; if (r - l < .1) continue; const auto code = [&](double q) { return uint8_t(std::lround(std::clamp((q - x0) / s.w, 0., 1.) * 250)); };
      strip(w, Paint::Lane, a, b, l, r, 24, {a + in, b - out}, [&](double q, bool right, bool) { return std::pair(code(right ? r : l), uint8_t(kind * 16 + int(std::lround(strong * much(q))))); }); }
    for (bool right : {false, true}) strip(w, Paint::Lane, a, b, right ? R - G : L, right ? R : L + G, 24, {a + in, b - out}, [&](double q, bool r, bool) { return std::pair(uint8_t(r == right ? 0 : std::lround(G * 250)), uint8_t(240 + int(std::lround(15 * much(q))))); });
    // Repairs: rectangles along the lane, now and then as long as a trench. As many as a bad street has; the game leaves some out.
    if (w.bent) return; double on = 0; uint32_t n = 100; for (size_t k = 1; k < w.p.size(); ++k) { const double l = len(w.p[k] - w.p[k - 1]), end = std::min(on + l, b - 1); double s = std::max(on, a + 1) + lot(++n) * 14; for (int guard = 0; guard < 60; ++guard) {
        int big = int(lot(++n) * 40), far = int(lot(++n) * 80); const int size = big % 5; while (far % 8 && kRepairLong[far % 8] > std::min(end - s - .3, size == 4 ? 14. : 24.)) --far; const double wide = kRepairWide[size], deep = kRepairLong[far % 8]; if (s + deep > end - .2) break; if (wide > w.w - .8) { s += 9; continue; }
        const double c = L + .4 + wide / 2 + lot(++n) * (w.w - .8 - wide); const V d = (w.p[k] - w.p[k - 1]) * (1 / l), r{d.y, -d.x}, p = w.p[k - 1] + d * (s - on) + r * c, e = p + d * deep, mid = (p + e) * .5; bool ours = std::floor(mid.x / kTile) == tx && std::floor(mid.y / kTile) == ty; for (auto& q : place->outline) ours &= Clipper2Lib::PointInPolygon(pt(mid), q) == Clipper2Lib::PointInPolygonResult::IsOutside;
        if (ours) { const V at[] = {p + r * (-wide / 2), p + r * (wide / 2), e + r * (wide / 2), e + r * (-wide / 2)}; uint32_t m[4]; for (int q = 0; q < 4; ++q) { const Point64 z = pt(at[q]); m[q] = uint32_t(o->pv.size()); o->pv.push_back({int16_t(z.x - o->cx), int16_t(z.y - o->cy), 0, uint8_t(big * 5 / 5 + (q == 1 || q == 2)), uint8_t(far + (q > 1))}); } for (int q : {0, 1, 2, 0, 2, 3}) o->pbin[size_t(Paint::Repair)].push_back(m[q]); }
        s += deep + 2 + lot(++n) * 26; } on += l; }
  }
  // From s to t along the way, `side` metres to the right of the drawn line, `wide` across.
  void bar(const Way& w, Paint g, double s, double t, double side, double wide) {
    double at = 0; for (size_t k = 1; k < w.p.size(); ++k) { const V d = w.p[k] - w.p[k - 1]; const double l = len(d), a = std::max(s, at) - at, b = std::min(t, at + l) - at; at += l; if (b - a < .02) continue; const V u = d * (1 / l), r{u.y, -u.x}; const V p = w.p[k - 1] + u * a + r * side, q = w.p[k - 1] + u * b + r * side; quad(g, p + r * (wide / 2), q + r * (wide / 2), q + r * (-wide / 2), p + r * (-wide / 2)); }
  }
  void lane(const Way& w, uint8_t kind, double side) {
    const double a = w.cutA, b = w.length - w.cutB; if (b - a < 2) return; const Paint g = (mix(uint64_t(w.r->id)) % 3 != 0) == (streetgen::town == 1) ? Paint::White : Paint::Old;
    const auto solid = [&](double x) { for (double s = a; s < b; s += 10) bar(w, g, s, std::min(b, s + 10), x, .12); }; const auto dashed = [&](double x, double on, double off, double wide) { const int n = std::max(1, int((b - a + off) / (on + off))); const double lead = (b - a - n * on - (n - 1) * off) / 2; for (int i = 0; i < n; ++i) bar(w, g, a + lead + i * (on + off), a + lead + i * (on + off) + on, x, wide); };
    if (kind == Dashed) dashed(side, 3, 4.5, .12); if (kind == Solid) solid(side); if (kind == Thick) dashed(side, 1.5, 1.5, .25); if (kind == DoubleSolid) { solid(side - .11); solid(side + .11); } if (kind == SolidDashed) { solid(side - .11); dashed(side + .11, 3, 4.5, .12); } if (kind == DashedSolid) { dashed(side - .11, 3, 4.5, .12); solid(side + .11); }
  }
  void arrow(V at, V d, uint8_t bits) {   // straight, left and right arrows of 4 m, put together from bars and tips
    const V r{d.y, -d.x}; const auto P = [&](double f, double s) { return at + d * f + r * s; }; const auto box = [&](double f0, double s0, double f1, double s1) { quad(Paint::White, P(f0, s1), P(f1, s1), P(f1, s0), P(f0, s0)); };
    const auto tip = [&](V p, V f) { const V q{f.y, -f.x}; const V a = p + q * .32, b = p + f * .9, c = p + q * -.32; quad(Paint::White, a, b, b, c); }; box(-2, -.075, bits & 2 ? 1.1 : .3, .075); if (bits & 2) tip(P(1.1, 0), d); if (bits & (1 | 8)) { box(.15, -.55, .30, 0); tip(P(.225, -.55), r * -1.); } if (bits & (4 | 16)) { box(.15, 0, .30, .55); tip(P(.225, .55), r); }
  }
  // The word BUS, 3 m long, or a bicycle, 2 m long, to be read by whoever drives towards d.
  void word(V at, V d, bool bus) {
    const V r{d.y, -d.x}; const auto box = [&](double f0, double s0, double f1, double s1) { const auto P = [&](double f, double q) { return at + d * f + r * q; }; quad(Paint::White, P(f0, s1), P(f1, s1), P(f1, s0), P(f0, s0)); };
    if (bus) {
      const double T = .12, B = .3, W = .56, L = 1.5; double x = -1.04;
      box(-L, x, L, x + T); for (double f : {-L, -B / 2, L - B}) box(f, x + T, f + B, x + W - T); box(-L + B, x + W - T, -B / 2, x + W); box(B / 2, x + W - T, L - B, x + W); x += .76;
      box(-L, x, L, x + T); box(-L, x + W - T, L, x + W); box(-L, x + T, -L + B, x + W - T); x += .76;
      for (double f : {-L, -B / 2, L - B}) box(f, x, f + B, x + W); box(B / 2, x, L - B, x + T); box(-L + B, x + W - T, -B / 2, x + W);
      return;
    }
    const auto line = [&](V a, V b) { const V u = b - a; const double l = len(u); const V q{u.y / l * .035, -u.x / l * .035}; const auto P = [&](V v) { return at + d * (v.y * 1.7) + r * v.x; }; quad(Paint::White, P(a + q), P(b + q), P(b + q * -1.), P(a + q * -1.)); };
    for (double c : {-.36, .36}) for (int i = 0; i < 10; ++i) { const double t = i * M_PI / 5, u = t + M_PI / 5; line({c + .22 * std::cos(t), .22 * std::sin(t)}, {c + .22 * std::cos(u), .22 * std::sin(u)}); }
    line({-.36, 0}, {-.14, .34}); line({-.14, .34}, {.24, .34}); line({.24, .34}, {0, 0}); line({0, 0}, {-.18, .42}); line({-.36, 0}, {0, 0}); line({.36, 0}, {.2, .48}); line({.2, .48}, {.34, .48}); line({-.28, .42}, {-.1, .42});
  }
};
static void paint(Out& o, const City& C, const Net& N, int tx, int ty, const Place& place) {
  Painter P{nullptr, tx, ty, &o, &place}; const auto it = N.cell.find(cellOf(tx, ty)); if (it == N.cell.end()) return;
  for (uint32_t id : it->second) {
    const Way& w = N.ways[id]; if (w.cls > 6) continue; P.on = &w; P.worn(w, id); double x = -w.w / 2 + w.shift;
    for (size_t i = 0; i < w.s.size(); ++i) { const Strip& s = w.s[i]; const double mid = x + s.w / 2; x += s.w; if (s.line && i + 1 < w.s.size()) P.lane(w, s.line, x);
      if (s.arrow && s.dir < 2 && w.length - w.cutA - w.cutB > 14) for (double back : {9., 34.}) { const double at = s.dir ? w.cutA + back : w.length - w.cutB - back; if (at < w.cutA + 4 || at > w.length - w.cutB - 4) continue; V d; const V p = along(w, at, &d); const V r{d.y, -d.x}; P.arrow(p + r * mid, s.dir ? d * -1. : d, s.arrow); }
      if (s.kind >= 1 && s.kind <= 3 && s.dir < 2 && w.length - w.cutA - w.cutB > (mix(uint64_t(w.r->id) * 31 + id) % 3 ? 30 : 13)) {   // bus and cycle lanes say so; where they run against the cars they also get an arrow. Streets are cut into short pieces, so only every third short one is written on
        bool cars = false; for (auto& q : w.s) cars |= q.kind == 0 && (q.dir == s.dir || q.dir == 2);
        const double free = w.length - w.cutA - w.cutB; for (double from = std::min(8., free / 2 - 2); from < free - 6; from += 90) { V d; const V p = along(w, s.dir ? w.length - w.cutB - from : w.cutA + from, &d); const V r{d.y, -d.x}, f = s.dir ? d * -1. : d; if (s.kind == 3 ? s.w > .9 : s.w > 2.3) P.word(p + r * mid, f, s.kind != 3); if (!cars) P.arrow(p + r * mid + f * 4.8, f, 2); }
      } }
  }
  std::vector<V> done;
  const auto zebra = [&](const Way& w, double at, double deep) { V d; const V p = along(w, at, &d); if (std::floor(p.x / kTile) < tx - 1 || std::floor(p.x / kTile) > tx + 1 || std::floor(p.y / kTile) < ty - 1 || std::floor(p.y / kTile) > ty + 1) return; const V r{d.y, -d.x}; const int n = std::max(2, int(w.w)); const double step = w.w / n; for (int i = 0; i < n; ++i) { const double s = -w.w / 2 + w.shift + (i + .5) * step; const V c = p + r * s; P.quad(mix(uint64_t(w.r->id) + 7) % 4 ? Paint::White : Paint::Old, c + r * .25 + d * (-deep / 2), c + r * .25 + d * (deep / 2), c + r * -.25 + d * (deep / 2), c + r * -.25 + d * (-deep / 2)); } };
  if (!C.items.empty()) { for (auto& t : C.items) { const V p = m(t.p); P.on = t.road < N.way.size() && N.way[t.road] >= 0 ? &N.ways[size_t(N.way[t.road])] : nullptr; if (std::floor(p.x / kTile) < tx - 1 || std::floor(p.x / kTile) > tx + 1 || std::floor(p.y / kTile) < ty - 1 || std::floor(p.y / kTile) > ty + 1) continue; const V d{std::cos(t.h), std::sin(t.h)}, r{d.y, -d.x}; const double W = t.width / 100.;
      if (t.kind == 3) { const int n = std::max(2, int(W)); for (int i = 0; i < n; ++i) { const V c = p + r * (-W / 2 + (i + .5) * W / n); P.quad(Paint::White, c + r * .25 + d * -1.75, c + r * .25 + d * 1.75, c + r * -.25 + d * 1.75, c + r * -.25 + d * -1.75); } }
      if (t.kind == 1) P.quad(Paint::White, p + r * (W / 2) + d * -.2, p + r * (W / 2) + d * .2, p + r * (-W / 2) + d * .2, p + r * (-W / 2) + d * -.2);
      if (t.kind == 2) { const int n = std::max(2, int(W / .9)); for (int i = 0; i < n; ++i) { const V c = p + r * (-W / 2 + (i + .5) * W / n); P.quad(Paint::White, c + r * .28 + d * -.25, c + d * .35, c + d * .35, c + r * -.28 + d * -.25); } } } return; }
  for (auto& k : C.marks) {   // until the map part places them: at the mapped point
    if (k.kind != 4 || k.detail & 2) continue; const V p = m(C.nodes[k.node]); if (p.x < tx * kTile - 30 || p.x > (tx + 1) * kTile + 30 || p.y < ty * kTile - 30 || p.y > (ty + 1) * kTile + 30) continue; const Way* best = nullptr; double at = 0; const auto take = [&](uint32_t j) { const Way& w = N.ways[j]; if (w.cls > 6 || (best && best->w >= w.w)) return; double s = 0; for (size_t i = 0; i < w.node.size(); ++i) { if (i) s += len(w.p[i] - w.p[i - 1]); if (w.node[i] == k.node) { best = &w; at = s; } } }; for (auto [j, e] : N.ends[k.node]) take(j); for (uint32_t j : N.through[k.node]) take(j);
    bool twice = false; for (V q : done) twice |= len(q - p) < 2.5; if (!best || twice) continue; done.push_back(p); zebra(*best, at, 3.5);
  }
}

// ---------------------------------------------------------------- all together
struct SkyBin { std::vector<SkyVertex> v; std::vector<uint32_t> i; };
template <class T> static void put(std::string& to, const std::vector<T>& v) { to.append(reinterpret_cast<const char*>(v.data()), v.size() * sizeof(T)); while (to.size() & 7) to += '\0'; }

int main(int argc, char** argv) {
  if (argc < 4) { std::puts("make_tiles <x.city> <city name> <out.tiles> [--box=x0,y0,x1,y1 km] [--place=file] [--pieces] [--known=file] [--threads=4]"); return 2; }
  City C; std::string why; if (!cityin::load(argv[1], C, why)) { std::printf("%s: %s\n", argv[1], why.c_str()); return 1; }
  bool withPieces = false; std::string known; double box[4] = {-99, -99, 99, 99}; int threads = 4; Place place; for (int i = 4; i < argc; ++i) { const std::string a = argv[i]; if (a.starts_with("--box=")) std::sscanf(a.c_str() + 6, "%lf,%lf,%lf,%lf", box, box + 1, box + 2, box + 3); if (a == "--pieces") withPieces = true; if (a.starts_with("--facts=") && argv[2][0] != 'm') { if (!facts::book.load(a.substr(8))) std::printf("%s: missing or damaged, the houses keep the old rules\n", a.c_str() + 8); else std::printf("building facts: %u houses\n", facts::book.size()); } if (a.starts_with("--profiles=") && argv[2][0] != 'm') { if (!streets::book.load(a.substr(11))) std::printf("%s: missing or damaged, the streets keep the old rules\n", a.c_str() + 11); else std::printf("street profiles: %u stretches, %u houses\n", streets::book.stretches(), streets::book.houses()); } if (a.starts_with("--known=")) known = a.substr(8); if (a.starts_with("--uses=") && !placesgen::loadUses(a.substr(7))) std::printf("no %s: markets, kiosks and cafes are left out\n", a.c_str() + 7); if (a.starts_with("--threads=")) threads = std::atoi(a.c_str() + 10);
    if (a.starts_with("--place=")) { std::ifstream f(a.substr(8)); std::string s((std::istreambuf_iterator<char>(f)), {}); size_t q = s.find("\"outline\""), e = s.find("]]", q); Path64 p; for (size_t k = s.find("[[", q); k != std::string::npos && k < e; k = s.find('[', k + 1)) { double x, y; if (std::sscanf(s.c_str() + k + (s[k + 1] == '[' ? 2 : 1), "%lf,%lf", &x, &y) == 2) p.push_back(pt({x, y})); } if (p.size() > 2) place.outline.push_back(forward(p)); q = s.find("\"osm_ids\""); for (size_t k = s.find('[', q); k != std::string::npos && s[k] != ']'; ) { ++k; char* end; const long long v = std::strtoll(s.c_str() + k, &end, 10); if (end == s.c_str() + k) break; place.gone.insert(v); k = size_t(end - s.c_str()); while (s[k] == ' ' || s[k] == '\n') ++k; } std::printf("place: outline of %zu corners, %zu buildings replaced\n", p.size(), place.gone.size()); } }
  const int city = std::string(argv[2])[0] == 'm'; streetgen::town = city; const Net N = network(C); if (!roadsigns::load(argv[1], C, city == 1)) { std::puts("signs: damaged"); return 1; }
  houses::Town T(C, city); T.know(known); for (int i = 4; i < argc; ++i) if (std::string(argv[i]).starts_with("--fronts=")) T.plans(argv[i] + 9); for (auto& [k, t] : C.tiles) for (auto& h : t.houses) T.add(h); for (int i = 4; i < argc; ++i) if (std::string(argv[i]).starts_with("--shops=")) T.shops(argv[i] + 8); T.prepare(threads); placesgen::city = &T; for (const citygen::Building& b : T.town().b) for (size_t i = 0; i < b.f.size(); ++i) if (double o = 0; citygen::fence(b, i, o)) { const auto &e = b.e[size_t(b.f[i].seg.front())], &z = b.e[size_t(b.f[i].seg.back())]; roles::fences.add({e.a.x + e.n.x * o, e.a.y + e.n.y * o}, {z.b.x + z.n.x * o, z.b.y + z.n.y * o}); }
  std::set<std::pair<int, int>> keys; for (auto& [k, t] : C.tiles) if (!t.houses.empty() || !t.green.empty()) keys.insert({k.second, k.first}); for (auto& [c, w] : N.areas) keys.insert({int32_t(uint32_t(c)), int32_t((c ^ uint32_t(c)) >> 32)}); for (auto& [c, w] : N.cell) keys.insert({int32_t(uint32_t(c)), int32_t((c ^ uint32_t(c)) >> 32)});
  std::vector<std::pair<int, int>> list; for (auto [y, x] : keys) if ((x + 1) * .256 > box[0] && x * .256 < box[2] && (y + 1) * .256 > box[1] && y * .256 < box[3]) list.push_back({x, y});
  std::vector<std::string> packed(list.size()); std::vector<Entry> entry(list.size()); std::map<std::pair<int, int>, SkyBin> sky; std::mutex lock; std::atomic<size_t> next{0}, tris{0}, ptris{0}, walls{0}, lost{0}, raws{0}, placed{0}, passages{0}; std::vector<std::string> packed2(list.size()); std::vector<Entry> entry2(list.size()); std::vector<std::thread> crew;
  // Every wall and roof goes to the tile its middle is in, so work out first which houses touch which tile.
  // What the hand-made place brings itself: the houses it names, and whatever else has its middle on its ground.
  if (!place.outline.empty()) T.each([&](const houses::Known& h) { for (auto& p : place.outline) if (Clipper2Lib::PointInPolygon(pt({h.x, h.y}), p) == Clipper2Lib::PointInPolygonResult::IsInside) place.gone.insert(h.id); });
  T.assign(kTile);
  for (int t = 0; t < threads; ++t) crew.emplace_back([&] {
    for (size_t i; (i = next++) < list.size();) {
      const auto [tx, ty] = list[i]; Out o; o.cx = tx * TILE + TILE / 2; o.cy = ty * TILE + TILE / 2; ground(o, C, N, tx, ty, place); streetgen::things(o, C, N, tx, ty, place); placesgen::things(o, C, N, tx, ty, place); motiongen::things(o, C, N, tx, ty, place); paint(o, C, N, tx, ty, place); const double mx = (tx + .5) * kTile, my = (ty + .5) * kTile; SkyBin far; const int sx = int(std::floor(tx / 4.)), sy = int(std::floor(ty / 4.)); const double fx = (sx + .5) * kSkyCell, fy = (sy + .5) * kSkyCell;
      for (const houses::Front* f : T.fronts(tx, ty)) {
        if (place.gone.count(f->house->id)) continue; const houses::Known& h = *f->house; const double x = (f->ax - mx) * 100, y = (f->ay - my) * 100; if (!Out::fits(x) || !Out::fits(y)) { ++lost; continue; }
        // Where a street runs through the house, its front opens up to 4.2 m.
        double open0 = 1e9, open1 = -1e9; if (h.through) if (const auto c = N.cell.find(cellOf(tx, ty)); c != N.cell.end()) for (uint32_t id : c->second) { const Way& r = N.ways[id]; if (r.cls > 7) continue; const V fa{f->ax, f->ay}, fd{(f->bx - f->ax) / f->length, (f->by - f->ay) / f->length}; for (size_t k = 1; k < r.p.size(); ++k) { const V d = r.p[k] - r.p[k - 1], g = r.p[k - 1] - fa; const double l = len(d), det = fd.x * d.y - fd.y * d.x; if (std::abs(det) < .2 * l) continue; const double s = (g.x * d.y - g.y * d.x) / det, t = (g.x * fd.y - g.y * fd.x) / det; if (t < 0 || t > 1 || s < 0 || s > f->length) continue; const double half = (r.w / 2 + .4) / std::abs(det / l); open0 = std::min(open0, s - half); open1 = std::max(open1, s + half); } }
        open0 = std::max(open0, 0.); open1 = std::min(open1, f->length); const auto wall = [&](double s0, double s1, double base, double top, double in) { if (s0 < .01) s0 += f->cutA; if (s1 > f->length - .01) s1 -= f->cutB; if (s1 - s0 < .3 || top - base < .3) return; const double ux = (f->bx - f->ax) / f->length, uy = (f->by - f->ay) / f->length, x2 = x + (ux * s0 - uy * (in - .3)) * 100, y2 = y + (uy * s0 + ux * (in - .3)) * 100; if (!Out::fits(x2) || !Out::fits(y2)) { ++lost; return; } Wall w{};
        w.x = int16_t(std::lround(x2)); w.y = int16_t(std::lround(y2)); w.length = uint16_t(std::min(65535., (s1 - s0) * 100)); w.height = uint16_t(std::lround((top - base) * 100)); w.base = uint16_t(std::lround(base * 100)); w.turn = uint16_t(int64_t(std::llround(std::atan2(f->by - f->ay, f->bx - f->ax) / (2 * kPi) * 65536)) & 65535); w.bays = uint8_t(std::max(1, int(std::lround(f->bays * (s1 - s0) / f->length)))); w.storeys = h.levels; w.style = h.style; w.flags = f->blank ? Blank : 0; w.ground = uint8_t(std::lround(h.groundFloor * 10)); w.seed = h.seed; w.wear = h.wear; w.r = h.r; w.g = h.g; w.b = h.b; w.line = f->line; o.walls.push_back(w); };
        const auto part = [&](double s0, double s1, double base) { if (base > .1 || f->deep.empty()) { wall(s0, s1, base, f->top, f->in); return; }      // a gateway or an arcade: the wall above it, beside it, and one behind it
          double at = s0; for (const auto& d : f->deep) { const double q0 = std::max(s0, double(d.s0)), q1 = std::min(s1, double(d.s1)); if (q1 - q0 < .3) continue; if (q0 - at > .3) wall(at, q0, base, f->top, f->in); wall(q0, q1, base, d.top, d.in); wall(q0, q1, d.top, f->top, f->in); at = q1; } wall(at, s1, base, f->top, f->in); };
        if (open1 > open0 && f->base < 4.2) { ++passages; part(0, open0, f->base); part(open0, open1, 4.2); part(open1, f->length, f->base); } else part(0, f->length, f->base);
        if (h.inSkyline) { const double dx = (f->bx - f->ax) / f->length, dy = (f->by - f->ay) / f->length, nx = dy, ny = -dx, ins = .7; const double ax = f->ax - nx * ins - fx, ay = f->ay - ny * ins - fy, bx = f->bx - nx * ins - fx, by = f->by - ny * ins - fy; const uint8_t turn = uint8_t(int(std::lround(std::atan2(ny, nx) / (2 * kPi) * 250) % 250 + 250) % 250); const auto q = [&](double px, double py, double z, int u, int v) { far.v.push_back({int16_t(std::lround(px * 50)), int16_t(std::lround(py * 50)), uint16_t(std::lround(std::max(0., z) * 100)), turn, uint8_t(u), uint8_t(v), h.r, h.g, h.b}); }; const uint32_t b = uint32_t(far.v.size()); const int n = f->blank ? 0 : f->bays; q(ax, ay, f->base, 0, 0); q(bx, by, f->base, n, 0); q(bx, by, f->top - .5, n, h.levels); q(ax, ay, f->top - .5, 0, h.levels); for (int k : {0, 1, 2, 0, 2, 3}) far.i.push_back(b + uint32_t(k)); }
      }
      for (const houses::Known* h : T.roofs(tx, ty)) {
        if (place.gone.count(h->id)) continue; o.buildings.push_back({h->id, h->levels, h->style, h->whoLevels, h->whoStyle, uint16_t(std::lround(h->eaves * 100)), h->walls});
      }
      for (const auto& [h, k] : T.triangles(tx, ty)) {
        if (place.gone.count(h->id)) continue; bool ok = true; for (int q = 0; q < 3; ++q) ok &= Out::fits((h->roof[k + size_t(q)].x - mx) * U) && Out::fits((h->roof[k + size_t(q)].y - my) * U); if (!ok) { ++lost; continue; } const bool flat = h->roof[k].z == h->roof[k + 1].z && h->roof[k].z == h->roof[k + 2].z;
          for (size_t q = 0; q < 3; ++q) { const auto& p = h->roof[k + q]; if (flat) o.bin[size_t(Ground::Plain)].push_back(o.corner(pt({p.x, p.y}), int(std::lround(p.z * 100)), h->roofLook, 255)); else { const Point64 z = pt({p.x, p.y}); o.v.push_back({int16_t(z.x - o.cx), int16_t(z.y - o.cy), int16_t(std::lround(p.z * 100)), h->roofLook, 255}); o.bin[size_t(Ground::Plain)].push_back(uint32_t(o.v.size() - 1)); } }
          if (h->inSkyline) for (size_t q = 0; q < 3; ++q) { const auto& p = h->roof[k + q]; far.i.push_back(uint32_t(far.v.size())); far.v.push_back({int16_t(std::lround((p.x - fx) * 50)), int16_t(std::lround((p.y - fy) * 50)), uint16_t(std::lround(std::max(0., p.z - .5) * 100)), 255, 0, 0, h->roofR, h->roofG, h->roofB}); }
      }
      if (const auto c = C.tiles.find({tx, ty}); c != C.tiles.end()) for (auto& p : c->second.trees) { if (onStreet(N, tx, ty, {p.x / 100., p.y / 100.})) continue; const uint32_t r = mix(uint64_t(uint32_t(p.x)) << 32 ^ uint32_t(p.y)); o.trees.push_back({int16_t(p.x - tx * TILECM - TILECM / 2), int16_t(p.y - ty * TILECM - TILECM / 2), uint8_t(r % 2), uint8_t(r >> 8), uint8_t(r >> 16), 0}); }
      TileHead H{}; H.magic = kTileMagic; std::vector<uint32_t> idx, pidx; std::vector<Section> sec, psec; for (size_t g = 0; g < size_t(Ground::Count); ++g) if (!o.bin[g].empty()) { sec.push_back({uint32_t(g), uint32_t(idx.size()), uint32_t(o.bin[g].size()), 0}); idx.insert(idx.end(), o.bin[g].begin(), o.bin[g].end()); } for (size_t g = 0; g < size_t(Paint::Count); ++g) if (!o.pbin[g].empty()) { psec.push_back({uint32_t(g), uint32_t(pidx.size()), uint32_t(o.pbin[g].size()), 0}); pidx.insert(pidx.end(), o.pbin[g].begin(), o.pbin[g].end()); }
      H.vertices = uint32_t(o.v.size()); H.indices = uint32_t(idx.size()); H.sections = uint32_t(sec.size()); H.paintVertices = uint32_t(o.pv.size()); H.paintIndices = uint32_t(pidx.size()); H.paintSections = uint32_t(psec.size()); H.walls = uint32_t(o.walls.size()); H.buildings = uint32_t(o.buildings.size()); H.trees = uint32_t(o.trees.size()); H.signs = uint32_t(o.signs.size());
      std::string raw(reinterpret_cast<const char*>(&H), sizeof H); put(raw, o.v); put(raw, idx); put(raw, sec); put(raw, o.pv); put(raw, pidx); put(raw, psec); put(raw, o.walls); put(raw, o.buildings); put(raw, o.trees); put(raw, o.signs); uLongf n = compressBound(raw.size()); packed[i].resize(n); compress2(reinterpret_cast<Bytef*>(packed[i].data()), &n, reinterpret_cast<const Bytef*>(raw.data()), raw.size(), 6); packed[i].resize(n);
      entry[i] = {tx, ty, 0, uint32_t(n), uint32_t(raw.size()), checksum(reinterpret_cast<const uint8_t*>(packed[i].data()), n), uint32_t(Part::Tile)}; tris += idx.size() / 3; ptris += pidx.size() / 3; walls += o.walls.size(); raws += raw.size();
      if (withPieces) {   // sorted by mesh, so that the game can put a tile up mesh by mesh
        std::vector<citygen::Piece> all; std::vector<const houses::Known*> who; for (const houses::Known* h : T.roofs(tx, ty)) if (!h->large) who.push_back(h); for (const houses::Known* h : T.longOnes()) if (std::abs(h->x - mx) < h->reach + kTile / 2 && std::abs(h->y - my) < h->reach + kTile / 2) who.push_back(h);
        for (const houses::Known* h : who) if (!place.gone.count(h->id)) { const size_t from = all.size(); T.pieces(*h, all); if (city == 0) closeup::addPieces(all, from); if (h->large) all.erase(std::remove_if(all.begin() + long(from), all.end(), [&](const citygen::Piece& p) { return std::floor(p.x / kTile) != tx || std::floor(p.y / kTile) != ty; }), all.end());
          if (h->through) all.erase(std::remove_if(all.begin() + long(from), all.end(), [&](const citygen::Piece& p) { if (p.z > 4) return false; if (const auto c = N.cell.find(cellOf(tx, ty)); c != N.cell.end()) for (uint32_t id : c->second) { const Way& r = N.ways[id]; if (r.cls < 8) for (size_t k = 1; k < r.p.size(); ++k) { const V a = r.p[k - 1], d = r.p[k] - a, q = V{p.x, p.y} - a; const double t = std::clamp((q.x * d.x + q.y * d.y) / (d.x * d.x + d.y * d.y), 0., 1.); if (len(q - d * t) < r.w / 2 + 1) return true; } } return false; }), all.end()); } std::stable_sort(all.begin(), all.end(), [](const auto& a, const auto& b) { return std::pair(a.part, a.variant) < std::pair(b.part, b.variant); });
        std::vector<Group> gs; std::vector<Placed> ps; for (const auto& p : all) { const double x = (p.x - mx) * 100, y = (p.y - my) * 100; if (!Out::fits(x) || !Out::fits(y)) { ++lost; continue; } if (gs.empty() || gs.back().part != uint8_t(p.part) || gs.back().variant != p.variant) gs.push_back({uint8_t(p.part), p.variant, 0, uint32_t(ps.size()), 0}); ++gs.back().count; const auto pct = [](double s) { return uint16_t(std::clamp<long>(std::lround(s * 100), 1, 65535)); }; const auto& L = p.look; ps.push_back({int16_t(std::lround(x)), int16_t(std::lround(y)), uint16_t(std::lround(std::clamp(p.z, 0., 650.) * 100)), uint16_t(int64_t(std::llround(p.yaw / (2 * kPi) * 65536)) & 65535), pct(p.scaleU), pct(p.scaleZ), uint8_t(L.wall >> 16), uint8_t(L.wall >> 8), uint8_t(L.wall), L.wear, L.surface, uint8_t(L.frame + 8 * L.trim), uint8_t(L.shutter + 8 * L.base), L.room, L.lit, L.seed, p.line}); }
        if (!ps.empty()) { PiecesHead P{kPiecesMagic, uint32_t(gs.size()), uint32_t(ps.size()), 0}; std::string w(reinterpret_cast<const char*>(&P), sizeof P); put(w, gs); put(w, ps); uLongf m = compressBound(w.size()); std::string z(m, 0); compress2(reinterpret_cast<Bytef*>(z.data()), &m, reinterpret_cast<const Bytef*>(w.data()), w.size(), 6); z.resize(m); entry2[i] = {tx, ty, 0, uint32_t(m), uint32_t(w.size()), checksum(reinterpret_cast<const uint8_t*>(z.data()), m), uint32_t(Part::Pieces)}; packed2[i] = std::move(z); placed += ps.size(); }
      }
      if (!far.i.empty()) { const std::lock_guard<std::mutex> hold(lock); SkyBin& s = sky[{sy, sx}]; const uint32_t b = uint32_t(s.v.size()); s.v.insert(s.v.end(), far.v.begin(), far.v.end()); for (uint32_t k : far.i) s.i.push_back(b + k); }
    }
  }); for (auto& t : crew) t.join();
  size_t skyTris = 0; for (auto& [k, s] : sky) { SkyHead H{kSkyMagic, uint32_t(s.v.size()), uint32_t(s.i.size()), 0}; std::string raw(reinterpret_cast<const char*>(&H), sizeof H); put(raw, s.v); put(raw, s.i); uLongf n = compressBound(raw.size()); std::string z(n, 0); compress2(reinterpret_cast<Bytef*>(z.data()), &n, reinterpret_cast<const Bytef*>(raw.data()), raw.size(), 6); z.resize(n); entry.push_back({k.second, k.first, 0, uint32_t(n), uint32_t(raw.size()), checksum(reinterpret_cast<const uint8_t*>(z.data()), n), uint32_t(Part::Skyline)}); packed.push_back(std::move(z)); skyTris += s.i.size() / 3; }
  for (size_t i = 0; i < list.size(); ++i) if (entry2[i].raw) { entry.push_back(entry2[i]); packed.push_back(std::move(packed2[i])); }
  FileHead F{{'C', 'T', 'T', '1'}, kVersion, uint32_t(entry.size()), 0, {}}; std::strncpy(F.city, argv[2], 15); uint64_t at = sizeof F + entry.size() * sizeof(Entry); for (size_t i = 0; i < entry.size(); ++i) { entry[i].offset = at; at += packed[i].size(); }
  std::ofstream f(argv[3], std::ios::binary); f.write(reinterpret_cast<const char*>(&F), sizeof F); f.write(reinterpret_cast<const char*>(entry.data()), std::streamsize(entry.size() * sizeof(Entry))); for (auto& p : packed) f.write(p.data(), std::streamsize(p.size())); if (!f) { std::puts("cannot write"); return 1; }
  std::printf("%s: %zu tiles, %zu skyline cells, %.1f MB packed, %.1f MB raw; ground and roofs %zu triangles, paint %zu, walls %zu, skyline %zu triangles; %zu pieces too far from their tile\n", argv[2], list.size(), sky.size(), double(at) / 1e6, double(raws.load()) / 1e6, tris.load(), ptris.load(), walls.load(), skyTris, lost.load()); std::printf("facade pieces %zu, fronts opened for a street %zu\n", placed.load(), passages.load()); std::printf("%s\n", T.report().c_str()); roadsigns::report(); motiongen::report();
}
