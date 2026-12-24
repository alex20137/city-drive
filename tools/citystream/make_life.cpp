// make_life <x.city> <x.tiles> <out.life> [furniture.json of the hand-made square]
// Works out where cars stand on and along the pavements of a whole city, where people walk and where they stand (core/include/citydrive/Life.h).
// All of it is invented by rule, the same on every run. A car never stands on a crossing, near a corner, a light, a give-way line or a stop, on
// rails, in the way into a yard, against a house, on anything that stands on the pavement, or so far out that a lane gets narrower than it needs.
// Run it after make_tiles.sh. About ten seconds for a city. Map data (c) OpenStreetMap contributors, ODbL 1.0; the file is derived from it.
#include <atomic>
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <thread>
#include <zlib.h>

#include "city_in.h"
#include "citydrive/CityFile.h"
#include "citydrive/Life.h"
#include "citygen/Buildings.h"
#include "roles.h"
#include "citystream/Stream.h"

using namespace citydrive;
namespace {
struct Round { double x, y, r; bool tall; };
struct Seg { double ax, ay, bx, by, half; };
struct World {
  const City& city; bool milan = false;
  CellGrid<Round> things, stops, posts; CellGrid<Seg> yards; CellGrid<Vec2> rails, shops, ways; std::vector<LifeFile::Spot> shopSpots, stopSpots; double x0 = 0, y0 = 0, x1 = 0, y1 = 0;
  explicit World(const City& c) : city(c) { for (auto& e : c.edges()) for (auto& p : e.pts) { x0 = dm::mn(x0, p.x); x1 = dm::mx(x1, p.x); y0 = dm::mn(y0, p.y); y1 = dm::mx(y1, p.y); }
    things.reset(4, x0, y0, x1, y1); stops.reset(32, x0, y0, x1, y1); posts.reset(16, x0, y0, x1, y1); yards.reset(16, x0, y0, x1, y1); rails.reset(8, x0, y0, x1, y1); shops.reset(16, x0, y0, x1, y1); ways.reset(6, x0, y0, x1, y1); }
  template <class T> static void put(CellGrid<T>& g, double x, double y, const T& t) { if (auto* c = g.find(g.index(x), g.index(y))) c->push_back(t); }
  template <class T, class F> static bool any(const CellGrid<T>& g, double x, double y, int n, F&& f) { for (int i = -n; i <= n; ++i) for (int j = -n; j <= n; ++j) if (const auto* c = g.find(g.index(x) + i, g.index(y) + j)) for (const T& t : *c) if (f(t)) return true; return false; }
  bool thingAt(double x, double y, double r) const { return any(things, x, y, 1, [&](const Round& t) { return dm::hypot(t.x - x, t.y - y) < t.r + r; }); }
  bool railAt(double x, double y, double r) const { return any(rails, x, y, 1, [&](const Vec2& t) { return dm::hypot(t.x - x, t.y - y) < r; }); }
  bool yardAt(double x, double y, double r) const { return any(yards, x, y, 1, [&](const Seg& s) { const double dx = s.bx - s.ax, dy = s.by - s.ay, l = dx * dx + dy * dy, t = l > 0 ? dm::clamp(((x - s.ax) * dx + (y - s.ay) * dy) / l, 0, 1) : 0; return dm::hypot(x - s.ax - dx * t, y - s.ay - dy * t) < s.half + r; }); }
};
uint32_t mix(uint64_t v) { v ^= v >> 33; v *= 0xff51afd7ed558ccdULL; v ^= v >> 33; v *= 0xc4ceb9fe1a85ec53ULL; return static_cast<uint32_t>(v ^ v >> 33); }
double chance(uint64_t a, uint64_t b, uint64_t c = 0) { return mix((a * 1000003u + b) * 1000003u + c) % 10007 / 10007.; }

// How much room a thing takes; 0: lies flat. The numbers are streetgen::Thing; a kind this table does not know gets a modest circle.
double sizeOf(uint8_t kind) {
  switch (kind) { case 0: case 1: return .35; case 2: return .2; case 3: case 4: case 5: return .16; case 6: case 7: return .35; case 8: return .95; case 9: case 10: case 11: return .55; case 12: return .85; case 13: return .7; case 14: return .8;
    case 15: return .3; case 16: case 17: return .8; case 18: return .5; case 19: case 20: case 21: case 22: case 23: case 24: case 25: case 26: case 27: case 28: return 0; case 29: return .45; case 30: return .6; case 31: return .15; case 32: return 1.7;
    case 33: return .8; case 34: return .3; case 35: return .22; case 36: case 37: case 38: return 1.0;
    // Plants and things of placesgen::Kind (places.h). What lies flat, grows in a joint or hangs on a wall is in nobody's way.
    case 80: case 81: case 82: case 83: case 84: case 92: case 95: case 96: case 106: case 110: case 111: case 112: case 113: case 114: case 116: return 0;
    case 85: case 86: return .8; case 87: case 88: case 90: return 1.1; case 89: case 94: return .65; case 91: case 97: case 104: case 105: return .95; case 93: return .3; case 98: case 99: return .18; case 100: case 101: return .5;
    case 102: case 103: return 1.25; case 107: return 1.7; case 108: case 109: return 1.6; case 115: return .8;
    case 200: case 201: case 202: case 203: case 204: case 205: return 0;   // motionthings::Spot: birds, leaves, steam
    default: return .4; }
}
bool unz(const uint8_t* a, std::size_t n, uint8_t* b, std::size_t m) { uLongf k = m; return uncompress(b, &k, a, n) == Z_OK && k == m; }
bool unz32(const uint8_t* a, uint32_t n, uint8_t* b, uint32_t m) { return unz(a, n, b, m); }

bool corner(const City& city, const Edge& e, bool end) {   // does the street meet another one here, or only its own next piece?
  const double h = end ? e.hd.back() : e.hd.front(); int others = 0;
  const auto& list = end ? e.next : e.prev; for (const Edge* q : list) if (dm::abs(dm::wrap((end ? q->hd.front() : q->hd.back()) - h)) > .45) return true; else ++others;
  for (const Edge* q : city.into(end ? e.to : e.from)) if (q != &e && dm::abs(dm::sin(dm::wrap(q->hd.back() - h))) > .4) return true;
  return others != 1;
}
struct Side { const Edge* e; int sd; };   // sd 1 right, -1 left (one-way streets only)
struct Made { std::vector<std::pair<int, LifeFile::Car>> cars; std::vector<LifeFile::Point> points; std::vector<uint8_t> room; std::vector<LifeFile::Strip> strips; };

// Is the ground from the kerb outwards the edge of the street, or an island with another carriageway behind it?
double depth(const World& W, const Edge& e, double s, int sd, double most) {   // metres of free ground from the kerb; -1: another road comes first
  for (double u = .2; u < most; u += .25) { const Pose p = e.at(s, sd * (e.width / 2 + u)); if (W.city.insideBuilding(p.x, p.y)) return u - .25; if (u > .6 && W.city.offRoad(p.x, p.y) < 0) return -1; }
  return most;
}

void park(const World& W, const Side& S, Made& out, CellGrid<Round>& own) {
  const Edge& e = *S.e; const Way& w = *e.way; const int sd = S.sd; if (!e.z.empty() || w.tunnel || w.bridge || w.ring || e.len < 14) return;
  if (e.dir > 0 ? (sd > 0 ? w.parkRight : w.parkLeft) : w.parkLeft) return;   // mapped bays: the simulation fills them itself
  const double half = e.width / 2, lane = sd > 0 ? e.laneOff(0) : e.laneOff(e.lanes - 1);
  const double in = e.tight ? 0 : dm::mx(0, half - sd * lane - 1.5);   // what a lane does not need: 0.9 m for half a car and 0.6 m beside it
  const double x = e.pts[0].x, y = e.pts[0].y, centre = dm::hypot(x - (W.milan ? -990 : 300), y - (W.milan ? 1380 : -1500)), far = dm::clamp((centre - 3500) / 5000, 0, 1);
  static constexpr double rate[2][4] = {{.78, .72, .56, .26}, {.86, .78, .42, .22}};
  const uint64_t street = mix(static_cast<uint64_t>(w.id) * 31 + static_cast<uint64_t>(sd + 1)); const double p0 = rate[W.milan][w.cls] * (1 - .45 * far) * (.75 + .5 * chance(street, 1));
  const double gapA = corner(W.city, e, false) ? 9 : 1.5, gapB = corner(W.city, e, true) ? 11 : 1.5;
  const bool nose = chance(street, 2) < (W.milan ? .06 : .2);   // nose to the wall where the pavement is deep
  for (double s = gapA + 2.4; s < e.len - gapB - 2.4;) {
    const uint64_t key = static_cast<uint64_t>(e.index) * 64 + static_cast<uint64_t>(sd + 1); const double r = chance(key, static_cast<uint64_t>(s * 10), 3), step = 4.9 + .9 * chance(key, static_cast<uint64_t>(s * 10), 4); const double here = s; s += step;
    if (r > p0 * (chance(street, static_cast<uint64_t>(here / 34), 5) < .14 ? .15 : 1)) continue;
    if (std::any_of(e.crossings.begin(), e.crossings.end(), [&](const auto& c) { return dm::abs(c.s - here) < 8.5; }) || std::any_of(e.signals.begin(), e.signals.end(), [&](const auto& g) { return here > g.s - 14 && here < g.s + 6; }) || std::any_of(e.yields.begin(), e.yields.end(), [&](const auto& g) { return here > g.s - 13 && here < g.s + 6; })) continue;
    const double deep = depth(W, e, here, sd, 7); if (deep < 0) continue;
    const auto fits = [&](double lat, double h, double len, double wide, double walk) {   // the whole body, and behind it room to walk
      const Pose m = e.at(here, sd * lat); const double c = dm::cos(h), n = dm::sin(h); const Pose o = e.at(here);
      for (int i = -2; i <= 2; ++i) for (int j = -1; j <= 1; ++j) {
        const double X = m.x + c * len / 4 * i - n * wide / 2 * j, Y = m.y + n * len / 4 * i + c * wide / 2 * j;
        if (W.city.insideBuilding(X, Y) || W.railAt(X, Y, 1.9) || W.yardAt(X, Y, .5) || W.thingAt(X, Y, .22) || World::any(W.ways, X, Y, 1, [&](const Vec2& t) { return dm::hypot(t.x - X, t.y - Y) < 1.5; })) return false;
        for (const Edge* q : W.city.edgesNear(X, Y)) { if (q->way == &w && (q == &e || dm::abs(dm::wrap(q->hd[0] - o.h + dm::kPi)) < .3)) continue; const Projection z = q->project(X, Y); if (z.d > q->width / 2 + .4) continue;
          const bool mate = dm::abs(dm::sin(dm::wrap(z.h - o.h))) < .15 && (z.s < .01 || z.s > q->len - .01 || q->way == &w); if (mate && z.d > q->width / 2 - in - .05) continue; return false; }
        if (own.find(own.index(X), own.index(Y)) && World::any(own, X, Y, 1, [&](const Round& t) { return dm::hypot(t.x - X, t.y - Y) < t.r + .15; })) return false;
      }
      const Pose back = e.at(here, sd * (lat + (dm::abs(dm::sin(h - o.h)) > .5 ? len : wide) / 2 + walk)); if (W.city.insideBuilding(back.x, back.y)) return false;
      if (World::any(W.stops, m.x, m.y, 1, [&](const Round& t) { return dm::hypot(t.x - m.x, t.y - m.y) < t.r; }) || World::any(W.posts, m.x, m.y, 1, [&](const Round& t) { return dm::hypot(t.x - m.x, t.y - m.y) < 2.9; })) return false;
      return true; };
    const Pose o = e.at(here); const double flow = sd > 0 || e.oneWay ? 0 : dm::kPi; double lat = 0, h = dm::wrap(o.h + flow + (chance(key, static_cast<uint64_t>(here * 10), 6) - .5) * .05); uint8_t how = 255; double len = 4.35, wide = 1.8;
    if (nose && deep > 6.2 && w.cls < 3) { const double a = dm::wrap(o.h - sd * dm::kPi / 2 + (chance(key, static_cast<uint64_t>(here * 10), 7) - .5) * .1); if (fits(half + 2.65, a, len, wide, .8)) { lat = half + 2.65; h = a; how = 2; s = here + 2.75; } }
    if (how == 255 && in >= 1.85 && fits(half - .95, h, len, wide, 0)) { lat = half - .95; how = 0; }
    // Bucharest's narrow streets: mostly on the pavement, a hand's breadth in the road, and never nearer to a driven line than 1.5 m (fits)
    if (how == 255 && in >= (W.milan || w.cls > 2 ? .5 : .2)) { const double k = dm::mn(in - .14, .95 + .15 * chance(street, 8)); if (deep > 1.8 - k + .55 && fits(half - k + .9, h, len, wide, .5)) { lat = half - k + .9; how = 1; } }
    if (how == 255 && deep > 2.85 && (!W.milan || chance(street, 9) < .22)) { const double l = half + 1.12 + .25 * chance(street, 10); if (fits(l, h, len, wide, .75)) { lat = l; how = 2; } }
    if (how == 255) continue;
    const Pose m = e.at(here, sd * lat); LifeFile::Car c{static_cast<int32_t>(dm::round(m.x * 100)), static_cast<int32_t>(dm::round(m.y * 100)), static_cast<int16_t>(dm::round(dm::wrap(h) * 10000)), how, static_cast<uint8_t>(sd > 0)};
    out.cars.push_back({e.index, c}); for (int i = -1; i <= 1; ++i) { const Round b{m.x + dm::cos(h) * 1.45 * i, m.y + dm::sin(h) * 1.45 * i, .92, false}; World::put(own, b.x, b.y, b); }
  }
}

void walk(const World& W, const Side& S, Made& out, const CellGrid<Round>& cars) {   // the free way along one pavement
  const Edge& e = *S.e; const Way& w = *e.way; if (!e.z.empty() || w.tunnel || w.bridge || w.ring || e.len < 8) return; const int sd = S.sd; const double half = e.width / 2, reach = w.cls >= 2 ? 4.2 : 3;
  const auto open = [&](double x, double y) { return W.city.offRoad(x, y) > .3 && !W.city.insideBuilding(x, y) && !W.railAt(x, y, 1.9) && !W.thingAt(x, y, .3) && !World::any(cars, x, y, 1, [&](const Round& t) { return dm::hypot(t.x - x, t.y - y) < t.r + .28; }); };
  std::vector<LifeFile::Point> line; std::vector<uint8_t> room; double was = -1;
  const auto finish = [&] { if (line.size() > 4) { double shops = 0; for (std::size_t i = 0; i < line.size(); i += 4) World::any(W.shops, line[i].x / 100., line[i].y / 100., 1, [&](const Vec2& t) { shops += dm::hypot(t.x - line[i].x / 100., t.y - line[i].y / 100.) < 8; return false; });
      const double x = line[0].x / 100., y = line[0].y / 100., centre = dm::hypot(x - (W.milan ? -990 : 300), y - (W.milan ? 1380 : -1500)), len = static_cast<double>(line.size()) * 2.5; static constexpr double base[4] = {1.4, 3.4, 7.0, 9.0};
      const double busy = (base[w.cls] * len / 100 + dm::mn(shops * .45, len / 100 * 10)) * dm::clamp(1.5 - centre / 6500, .45, 1.35);
      out.strips.push_back({static_cast<uint32_t>(out.points.size()), static_cast<uint16_t>(line.size()), static_cast<uint8_t>(dm::clamp(busy * 10, 0, 160)), static_cast<uint8_t>(w.cls), {-1, -1}}); out.points.insert(out.points.end(), line.begin(), line.end()); out.room.insert(out.room.end(), room.begin(), room.end()); }
    line.clear(); room.clear(); was = -1; };
  for (double s = 0; s <= e.len; s += 2.5) {
    double best = -1e9, mid = 0, wide = 0, from = -1; const Pose o = e.at(s);
    if (depth(W, e, s, sd, 9) < 0) { finish(); continue; }
    for (double u = .45; u < reach + .1; u += .15) { const Pose p{o.x + dm::sin(o.h) * sd * (half + u), o.y - dm::cos(o.h) * sd * (half + u), 0}; const bool ok = u < reach && open(p.x, p.y); if (ok && from < 0) from = u; if (!ok && from >= 0) { double a = from, b = u - .15; if (b - a > 2) { const double c = was < 0 ? (a + b) / 2 : dm::clamp(was, a + 1, b - 1); a = c - 1; b = c + 1; } const double v = dm::mn(b - a, 1.2) - (was < 0 ? 0 : dm::abs((a + b) / 2 - was) * .6) - .15 * a; if (v > best) { best = v; mid = (a + b) / 2; wide = (b - a) / 2; } from = -1; } }
    if (best < -1e8 || (was >= 0 && dm::abs(mid - was) > 2.2)) { finish(); continue; }
    was = mid; line.push_back({static_cast<int32_t>(dm::round((o.x + dm::sin(o.h) * sd * (half + mid)) * 100)), static_cast<int32_t>(dm::round((o.y - dm::cos(o.h) * sd * (half + mid)) * 100))}); room.push_back(static_cast<uint8_t>(dm::clamp(wide * 50, 0, 60)));
  }
  finish();
}
}  // namespace

int main(int argc, char** argv) {
  if (argc < 4) { std::puts("make_life <x.city> <x.tiles> <out.life> [furniture.json]"); return 2; }
  City city; std::string error; { std::ifstream f(argv[1], std::ios::binary); std::string s((std::istreambuf_iterator<char>(f)), {}); file::CityFile q; if (!file::read(s, unz, q, true, error) || !city.load(q, error)) { std::puts(error.c_str()); return 1; } }
  cityin::City map; if (!cityin::load(argv[1], map, error)) { std::puts(error.c_str()); return 1; }
  citystream::CityFile tiles; if (!tiles.open(argv[2], unz32, error)) { std::puts(error.c_str()); return 1; }
  World W(city); W.milan = city.name() == "milano";
  for (auto& r : map.roads) if (r.cls >= 7 || r.flags & cityin::Private) for (std::size_t i = 1; i < r.n.size(); ++i) { const auto a = map.nodes[r.n[i - 1]], b = map.nodes[r.n[i]]; const Seg s{a.x / 100., a.y / 100., b.x / 100., b.y / 100., r.cls == 7 ? 1.8 : 1.2}; const double l = dm::hypot(s.bx - s.ax, s.by - s.ay); for (double t = 0; t <= l + 7; t += 8) { const double k = l > 0 ? dm::mn(1, t / l) : 0; World::put(W.yards, s.ax + (s.bx - s.ax) * k, s.ay + (s.by - s.ay) * k, s); } }
  for (auto& e : city.tramEdges()) for (double s = 0; s <= e.len; s += 1) { const Pose p = e.at(s); World::put(W.rails, p.x, p.y, Vec2{p.x, p.y}); }
  const auto stop = [&](double x, double y) { World::put(W.stops, x, y, Round{x, y, 15, false}); };
  for (auto& t : map.items) if (t.kind == 10) stop(t.p.x / 100., t.p.y / 100.);
  std::vector<std::pair<Vec2, bool>> shelters;
  const int lo = int(std::floor(W.x0 / 256)) - 2, hi = int(std::floor(W.x1 / 256)) + 2, lo2 = int(std::floor(W.y0 / 256)) - 2, hi2 = int(std::floor(W.y1 / 256)) + 2; std::size_t nThings = 0;
  for (int tx = lo; tx <= hi; ++tx) for (int ty = lo2; ty <= hi2; ++ty) {
    citystream::RawTile T; const double cx = (tx + .5) * 256, cy = (ty + .5) * 256;
    if (tiles.has(citystream::Part::Tile, {tx, ty}) && tiles.read({tx, ty}, T)) {
      for (auto& t : T.trees) { const double x = cx + t.x / 100., y = cy + t.y / 100., r = sizeOf(t.kind); if (t.kind == 31 || t.kind == 32) { stop(x, y); shelters.push_back({{x, y}, t.kind == 32}); } if ((t.kind >= 36 && t.kind <= 38) || t.kind == 85 || t.kind == 86 || t.kind == 93 || t.kind == 97) {   // a hedge or a fence is long and thin, not round
          const double a = t.turn * (2 * dm::kPi / 256), thin = t.kind == 85 || t.kind == 86 || t.kind == 36 ? .42 : .2; for (int k = -2; k <= 2; ++k) { const double hx = x + dm::cos(a) * k * .45, hy = y - dm::sin(a) * k * .45; World::put(W.things, hx, hy, Round{hx, hy, thin, false}); } ++nThings; continue; }
        if (r > 0) { World::put(W.things, x, y, Round{x, y, r, false}); ++nThings; } }
      for (auto& t : T.signs) if (!t.kind) { const Round p{cx + t.x / 100., cy + t.y / 100., .15, true}; World::put(W.things, p.x, p.y, p); World::put(W.posts, p.x, p.y, p); } }
    citystream::RawPieces P; if (tiles.has(citystream::Part::Pieces, {tx, ty}) && tiles.read({tx, ty}, P))
      for (auto& g : P.groups) if (roles::openShop(citygen::Part(g.part))) for (uint32_t i = 0; i < g.count; ++i) { const auto& q = P.pieces[g.first + i]; if (q.z > 120) continue; const double a = q.turn * 2 * dm::kPi / 65536, nx = dm::sin(a), ny = -dm::cos(a), x = cx + q.x / 100., y = cy + q.y / 100.; const uint32_t r = mix(uint64_t(uint32_t(int(x * 10))) * 65537u + uint32_t(int(y * 10)));
          World::put(W.shops, x + nx * 2, y + ny * 2, Vec2{x + nx * 2, y + ny * 2}); if (r % 100 > 46) continue; const double out = .85 + (r >> 8) % 60 / 100., side = ((r >> 16) % 200 - 100.) / 90; const double px = x + nx * out - ny * side, py = y + ny * out + nx * side;
          const double look = (r >> 5) % 3 == 0 ? dm::atan2(ny, nx) : dm::atan2(-ny, -nx); W.shopSpots.push_back({int32_t(px * 100), int32_t(py * 100), int16_t(dm::wrap(look + ((r >> 11) % 100 - 50) / 70.) * 10000), 0, uint8_t(60 + (r >> 20) % 110)}); }
  }
  if (argc > 4) {   // the furniture of the square made by hand
    std::ifstream f(argv[4]); const std::string s((std::istreambuf_iterator<char>(f)), {}); for (std::size_t at = s.find("\"items\""); (at = s.find("\"model\":", at)) != std::string::npos;) { char name[64] = {}; double x = 0, y = 0; at += 8; const std::size_t q = s.find("\"x\":", at), r = s.find("\"y\":", at); if (q == std::string::npos || r == std::string::npos) break; std::sscanf(s.c_str() + at, " \"%63[^\"]\"", name); x = std::atof(s.c_str() + q + 4); y = std::atof(s.c_str() + r + 4);
      const std::string n = name; const auto is = [&](const char* k) { return n.find(k) != std::string::npos; }; if (is("leaves") || is("manhole") || is("drain") || is("patch") || is("litter") || is("papers") || is("plate") || is("pigeon")) continue;
      const double rr = is("bollard") || is("slim") || is("post") ? .17 : is("metro_entrance") ? 4 : is("shelter") ? 1.8 : is("kiosk") ? 1.9 : is("lift") ? 1.6 : is("railing") || is("bench") ? 1.0 : is("dock") ? 2.5 : is("column") || is("container") || is("bell") || is("scooter") || is("bicycle") ? .85 : .45; for (double u = 0; u < 1; u += 1) World::put(W.things, x, y, Round{x, y, rr, false}); if (is("bus_stop") || is("shelter")) { stop(x, y); shelters.push_back({{x, y}, is("shelter")}); } }
  }
  std::printf("%s: %zu edges, %zu things, %zu shop spots, %zu stops\n", city.name().c_str(), city.edges().size(), nThings, W.shopSpots.size(), shelters.size());
  // The lines that are driven: the middle of every lane, and the way into it from every lane before.
  for (const Edge& e : city.edges()) if (!e.tram) {
    for (int l = 0; l < e.lanes; ++l) for (double s = 0; s <= e.len; s += 1) { const Pose p = e.at(s, e.laneOff(l)); World::put(W.ways, p.x, p.y, Vec2{p.x, p.y}); }
    for (const Edge* b : e.prev) if (!b->tram) for (int l = 0; l < b->lanes; ++l) if (City::laneFits(*b, l, e)) for (double s = 0; s <= dm::mn(18, e.len); s += 1) { const Pose p = e.at(s, City::glide(*b, l, e, City::laneMap(*b, l, e), s)); World::put(W.ways, p.x, p.y, Vec2{p.x, p.y}); }
  }
  std::vector<Side> sides; for (auto& e : city.edges()) if (!e.tram) { sides.push_back({&e, 1}); if (e.oneWay) sides.push_back({&e, -1}); }
  // First the cars, one after the other because each has to see those before it; then the ways along the pavements, many at once.
  LifeFile L; CellGrid<Round> own; own.reset(4, W.x0, W.y0, W.x1, W.y1); Made all; for (auto& s : sides) park(W, s, all, own);
  std::stable_sort(all.cars.begin(), all.cars.end(), [](auto& a, auto& b) { return a.first < b.first; }); L.carsOf.assign(city.edges().size() + 1, 0); for (auto& [i, c] : all.cars) { ++L.carsOf[std::size_t(i) + 1]; L.cars.push_back(c); } for (std::size_t i = 1; i < L.carsOf.size(); ++i) L.carsOf[i] += L.carsOf[i - 1];
  std::vector<Made> part(64); std::atomic<std::size_t> next{0}; std::vector<std::thread> crew; for (int t = 0; t < 4; ++t) crew.emplace_back([&] { for (std::size_t k; (k = next++) < part.size();) for (std::size_t i = sides.size() * k / part.size(); i < sides.size() * (k + 1) / part.size(); ++i) walk(W, sides[i], part[k], own); }); for (auto& t : crew) t.join();
  for (auto& m : part) { const uint32_t b = uint32_t(L.points.size()); for (auto s : m.strips) { s.first += b; L.strips.push_back(s); } L.points.insert(L.points.end(), m.points.begin(), m.points.end()); L.room.insert(L.room.end(), m.room.begin(), m.room.end()); }
  // round the corner: from one end to the nearest other end that can be reached without stepping on a road
  CellGrid<int> ends; ends.reset(12, W.x0, W.y0, W.x1, W.y1); const auto tip = [&](int k) { const auto& s = L.strips[std::size_t(k / 2)]; const auto& p = L.points[s.first + (k & 1 ? s.points - 1u : 0u)]; return Vec2{p.x / 100., p.y / 100.}; }; for (int k = 0; k < int(L.strips.size()) * 2; ++k) { const Vec2 p = tip(k); World::put(ends, p.x, p.y, k); }
  std::size_t linked = 0; for (int k = 0; k < int(L.strips.size()) * 2; ++k) { const Vec2 p = tip(k); double best = 12; int to = -1; World::any(ends, p.x, p.y, 1, [&](int q) { if (q / 2 == k / 2) return false; const Vec2 z = tip(q); const double d = dm::hypot(z.x - p.x, z.y - p.y); if (d >= best) return false; const int n = int(d / .4) + 1; for (int i = 0; i <= n; ++i) { const double x = p.x + (z.x - p.x) * i / n, y = p.y + (z.y - p.y) * i / n; if (city.offRoad(x, y) < .25 || city.insideBuilding(x, y) || W.railAt(x, y, 1.6)) return false; } best = d; to = q; return false; }); L.strips[std::size_t(k / 2)].link[k & 1] = to; linked += to >= 0; }
  const auto stand = [&](LifeFile::Spot s) { const double x = s.x / 100., y = s.y / 100.; if (city.offRoad(x, y) < .55 || city.insideBuilding(x, y) || W.thingAt(x, y, .25) || W.railAt(x, y, 1.9) || World::any(own, x, y, 1, [&](const Round& t) { return dm::hypot(t.x - x, t.y - y) < t.r + .25; })) return; for (const Edge* e : city.edgesNear(x, y)) for (auto& c : e->crossings) { const auto& q = city.crossings()[std::size_t(c.crossing)]; if (s.kind == 0 && dm::hypot(q.x - x, q.y - y) < q.width / 2 + 3.5) return; } L.spots.push_back(s); };
  for (auto& s : W.shopSpots) stand(s);
  for (std::size_t i = 0; i < shelters.size(); ++i) { const Vec2 p = shelters[i].first; const auto at = city.locate(p.x, p.y, 0); const Edge* near = nullptr; double d = 1e9; Projection z; for (const Edge* e : city.edgesNear(p.x, p.y)) if (const Projection q = e->project(p.x, p.y); q.d < d) { d = q.d; near = e; z = q; } (void)at; if (!near || d > near->width / 2 + 8) continue;
    const double out = z.lat > 0 ? 1 : -1, h = dm::wrap(z.h + out * dm::kPi / 2); const int n = shelters[i].second ? 5 : 3; for (int k = 0; k < n; ++k) { const double u = near->width / 2 + .75 + 1.9 * chance(i, uint64_t(k), 1), v = z.s + (chance(i, uint64_t(k), 2) - .5) * 9; const Pose q = near->at(dm::clamp(v, 0, near->len), out * u); stand({int32_t(q.x * 100), int32_t(q.y * 100), int16_t(dm::wrap(h + (chance(i, uint64_t(k), 3) - .5) * 1.6) * 10000), 1, uint8_t(150 + 80 * chance(i, uint64_t(k), 4))}); } }
  int how[3] = {}; for (auto& c : L.cars) ++how[c.how]; double busy = 0, km = 0; for (auto& s : L.strips) { busy += s.busy / 10.; km += s.points * .0025; }
  const std::string raw = L.pack(city); constexpr std::size_t head = 40; uLongf n = compressBound(uLong(raw.size() - head)); std::string z(n, 0); compress2(reinterpret_cast<Bytef*>(z.data()), &n, reinterpret_cast<const Bytef*>(raw.data()) + head, uLong(raw.size() - head), 6); z.resize(n);
  std::ofstream(argv[3], std::ios::binary) << raw.substr(0, head) << z;
  std::printf("  cars %zu (on the road %d, half on the pavement %d, on it %d); pavements %.0f km in %zu strips, %.0f%% of ends linked, %.0f people at noon; %zu places to stand; %.1f MB, %.1f MB in memory\n", L.cars.size(), how[0], how[1], how[2], km, L.strips.size(), 50. * double(linked) / double(L.strips.size()), busy, L.spots.size(), double(n) / 1e6, double(raw.size()) / 1e6);
  LifeFile back; if (!back.read(raw.substr(0, head) + z, unz, city, error)) { std::puts(error.c_str()); return 1; }
}
