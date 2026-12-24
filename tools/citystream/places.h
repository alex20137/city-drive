// Where nature and clutter belong: the ground between pavement and house, what grows on it and the things of use that stand about.
// Included by make_tiles.cpp after street_things.h. Three hooks: `placesgen::land` stands in for streetgen::land, `placesgen::things` runs after
// streetgen::things, `placesgen::houses` is set by main() once the houses are known.
//
// First the map: grass, park, garden, village_green, flowerbed, scrub, wood, hedge, tree_row, marketplace, kiosk, cafe with seats outside. Then what is
// usual there: gardens with a fence in front of Bucharest's blocks and interwar houses, planted strips on wide boulevards; in Milan planted medians and
// gardens outside the centre, and bare stone in the centre. Every thing says where it comes from (Tree::who & 3): 0 mapped, 1 inferred from the mapped
// house, street or land use, 2 invented. Nothing here is a sign, a marking or a limit. All chance comes from map numbers and places: the same on every run.
//
// Kept free, always: carriageways, crossings, doors and gates with their way to the pavement, the sight triangles of junctions (nothing over 0.6 m),
// the lines of sight to signs and signals. tools/citystream/check_places.cpp proves it on the finished files with its own geometry.
#pragma once

#include "roles.h"

namespace placesgen {
using streetgen::town; using streetgen::toSegment; using streetgen::dot;

enum Kind : uint8_t { GrassShort = 80, GrassLong, WeedsGutter, WeedsJoint, WeedsWall, HedgeA, HedgeB, Lilac, Forsythia, Rose, Spiraea, BedFlowers, IvyWall, IvyFence, PlanterTired, BalconyPlants, TreePit,
  GardenFence, BollardLeaning, PostLeaning, BinBags, Cardboard, SandHeap, Scaffold, Barrier, CafeTable, CafeUmbrella, MarketStand, NewsKiosk, FlowerKiosk, SlabA, SlabB, SlabC, SlabSunken, Rubbish, DeliveryScooter, Pigeons, End };

// Footprint radius and height in metres, as the checks use them. low: may stand in a sight triangle.
struct Size { double r, h; };
inline Size sizeOf(uint8_t k) {
  switch (k) {
    case GrassShort: return {.5, .15}; case GrassLong: return {.5, .5}; case WeedsGutter: return {.5, .14}; case WeedsJoint: return {.4, .08}; case WeedsWall: return {.5, .55};
    case HedgeA: return {1.05, 1.1}; case HedgeB: return {1.05, 1.28}; case Lilac: return {1.2, 3.}; case Forsythia: return {1.25, 2.}; case Rose: return {.65, 1.25}; case Spiraea: return {1.1, 1.45};
    case BedFlowers: return {1.05, .4}; case IvyWall: return {1., 2.6}; case IvyFence: return {1.05, 1.25}; case PlanterTired: return {.62, 1.1}; case BalconyPlants: return {.5, .5}; case TreePit: return {.65, .12};
    case GardenFence: return {1., 1.1}; case BollardLeaning: case PostLeaning: return {.18, 1.}; case BinBags: return {.55, .55}; case Cardboard: return {.5, .55}; case SandHeap: return {1.2, .58};
    case Scaffold: return {1.25, 2.}; case Barrier: return {1.05, 1.05}; case CafeTable: return {.95, .85}; case CafeUmbrella: return {1.45, 2.6}; case MarketStand: return {1.7, 2.5}; case NewsKiosk: return {1.5, 2.8}; case FlowerKiosk: return {1.6, 2.7};
    case SlabA: case SlabB: case SlabC: case SlabSunken: return {.6, .02}; case Rubbish: return {.4, .05}; case DeliveryScooter: return {.9, 1.2}; case Pigeons: return {.8, .2}; default: return {.5, 1.};
  }
}

inline const houses::Town* city = nullptr;   // set by main()
struct Use { char what; uint8_t who; std::vector<V> p; V c; double r; };
inline std::vector<Use> uses;                // --extras: M market, K kiosk, F florist, C cafe with seats outside; T goes to streetgen::oldTrees
inline bool loadUses(const std::string& file) {
  std::ifstream f(file); std::string line; if (!f) return false;
  while (std::getline(f, line)) { Use u{}; int who = 0, n = 0; if (line.empty()) continue; u.what = line[0]; const char* s = line.c_str() + 1; std::sscanf(s, "%d%n", &who, &n); s += n; u.who = uint8_t(who); int x, y; while (std::sscanf(s, "%d %d%n", &x, &y, &n) == 2) { u.p.push_back({x / 100., y / 100.}); s += n; } if (u.p.empty()) continue; for (V q : u.p) u.c = u.c + q * (1. / double(u.p.size())); for (V q : u.p) u.r = std::max(u.r, len(q - u.c)); if (u.what == 'T') { streetgen::oldTrees.insert(streetgen::oldTrees.end(), u.p.begin(), u.p.end()); continue; } uses.push_back(std::move(u)); }
  return true;
}

// ---------------------------------------------------------------- what a house has at street level
enum class Front : uint8_t { Door, Gate, Shop };
struct Opening { Front what; V p, out; double half, reach; uint32_t house; };   // reach: metres from the wall to the pavement or road; the way that stays free
struct Balcony { V p, out; double rail; uint32_t house; };
struct Side { V a, b, out; const citygen::Building* h; bool blank; };
enum Land : uint8_t { Yard, Road, Walk, Building, LawnMapped, Lawn, Garden, Strip, Worn, Path, Forecourt, Square, Rail, Hard, Water, Wood };
inline bool grassy(uint8_t s) { return s == LawnMapped || s == Lawn || s == Garden || s == Strip || s == Wood; }

struct Site {
  Paths64 kerbed;   // the carriageway with its kerb stones, exactly as drawn
  bool wet(V p) const { bool in = false; const Point64 i = pt(p); for (auto& q : kerbed) in ^= Clipper2Lib::PointInPolygon(i, q) == Clipper2Lib::PointInPolygonResult::IsInside; return in; }
  static constexpr int G = 512; static constexpr double S = .5;
  int tx = 1 << 30, ty = 0; std::vector<uint8_t> land, sight; std::vector<float> road, wall; std::vector<Opening> open; std::vector<Balcony> balcony; std::vector<Side> sides; std::vector<std::pair<V, V>> fences, hedges; // a fence panel: middle and way it looks
  static double chance(V p, uint32_t k) { return mix((uint64_t(uint32_t(int32_t(std::lround(p.x * 20)))) << 32 | uint32_t(int32_t(std::lround(p.y * 20)))) * 31 + k) % 10007 / 10007.; }
  static double lot(uint64_t id, uint32_t k) { return mix(id * 1000003u + k) % 10007 / 10007.; }
  int index(V p) const { const int x = int(std::floor((p.x - tx * kTile) / S)), y = int(std::floor((p.y - ty * kTile) / S)); return x < 0 || y < 0 || x >= G || y >= G ? -1 : y * G + x; }
  uint8_t at(V p) const { const int i = index(p); return i < 0 ? uint8_t(255) : land[size_t(i)]; }
  double toRoad(V p) const { const int i = index(p); return i < 0 ? 0 : double(road[size_t(i)]); }
  double toWall(V p) const { const int i = index(p); return i < 0 ? 0 : double(wall[size_t(i)]); }
  bool seen(V p, double r) const { for (V d : {V{0, 0}, V{r, 0}, V{-r, 0}, V{0, r}, V{0, -r}, V{r * .7, r * .7}, V{-r * .7, r * .7}, V{r * .7, -r * .7}, V{-r * .7, -r * .7}}) { const int i = index(p + d); if (i >= 0 && sight[size_t(i)]) return true; } return false; }
  // Smooth chance over the city, 0..1, for places that differ from the next: patches `size` metres wide.
  static double field(V p, double size, uint32_t k) { const double x = p.x / size, y = p.y / size, ix = std::floor(x), iy = std::floor(y); const auto h = [&](double a, double b) { return mix((uint64_t(uint32_t(int32_t(a))) << 32 | uint32_t(int32_t(b))) * 2654435761u + k) % 10007 / 10007.; }; double fx = x - ix, fy = y - iy; fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy); return (h(ix, iy) * (1 - fx) + h(ix + 1, iy) * fx) * (1 - fy) + (h(ix, iy + 1) * (1 - fx) + h(ix + 1, iy + 1) * fx) * fy; }

  void fillWith(const Paths64& shape, uint8_t what, const auto& onto) {   // every cell whose middle is inside
    std::vector<std::pair<double, int>> cuts; const double ox = tx * kTile, oy = ty * kTile; double y0 = 1e18, y1 = -1e18; for (auto& p : shape) for (auto& q : p) { y0 = std::min(y0, double(q.y) / U); y1 = std::max(y1, double(q.y) / U); }
    for (int y = std::max(0, int((y0 - oy) / S) - 1); y < std::min(G, int((y1 - oy) / S) + 2); ++y) { const double Y = oy + (y + .5) * S; cuts.clear();
      for (auto& p : shape) for (size_t i = 0, j = p.size() - 1; i < p.size(); j = i++) { const double ay = double(p[j].y) / U, by = double(p[i].y) / U; if ((ay > Y) == (by > Y)) continue; cuts.push_back({double(p[j].x) / U + (double(p[i].x) - double(p[j].x)) / U * (Y - ay) / (by - ay), by > ay ? 1 : -1}); }
      std::sort(cuts.begin(), cuts.end()); int w = 0; for (size_t i = 0; i + 1 < cuts.size(); ++i) { w += cuts[i].second; if (!w) continue; for (int x = std::max(0, int(std::ceil((cuts[i].first - ox) / S - .5))); x < G && ox + (x + .5) * S <= cuts[i + 1].first; ++x) { uint8_t& c = land[size_t(y * G + x)]; if (onto(c)) c = what; } } }
  }
};
inline thread_local Site site;

static Paths64 box(V a, V b, V out, double from, double to) { return {forward({pt(a + out * from), pt(b + out * from), pt(b + out * to), pt(a + out * to)})}; }
static void join(Paths64& to, Paths64 what) { to.insert(to.end(), what.begin(), what.end()); }

// The sight triangles of the junctions near this tile, drawn into site.sight. From the driver's eye 3 m before the edge of the street crossed, on the left
// and on the right half of the lane, to both kerbs of every other arm, 45 m along it (25 m for small streets). Short pieces of street are followed on.
static std::vector<V> follow(const Net& N, uint32_t id, bool fromEnd, double far) {
  std::vector<V> v; double gone = 0; for (int hop = 0; hop < 12; ++hop) {
    const Way& w = N.ways[id]; const size_t n = w.p.size(); for (size_t q = v.empty() ? 0 : 1; q < n; ++q) { const V p = w.p[fromEnd ? n - 1 - q : q]; if (!v.empty()) { const double l = len(p - v.back()); if (gone + l >= far) { if (l > .01) v.push_back(v.back() + (p - v.back()) * ((far - gone) / l)); return v; } gone += l; } v.push_back(p); }
    const uint32_t node = fromEnd ? w.node.front() : w.node.back(); const auto& e = N.ends[node]; if (e.size() != 2 || !N.through[node].empty()) return v; const auto next = e[0].first == id && e[0].second != fromEnd ? e[1] : e[0]; if (next.first == id) return v; id = next.first; fromEnd = next.second;
  } return v; }
struct Triangle { V a, b, c; };
static std::vector<Triangle> triangles(const Net& N, int tx, int ty) {
  std::vector<Triangle> all; const auto it = N.cell.find(cellOf(tx, ty)); if (it == N.cell.end()) return all; std::set<uint32_t> done; const V mid{(tx + .5) * kTile, (ty + .5) * kTile};
  for (uint32_t id : it->second) for (size_t q = 0; q < N.ways[id].node.size(); ++q) {
    const uint32_t node = N.ways[id].node[q]; if (N.degree[node] < 3 || !done.insert(node).second) continue; const V J = N.ways[id].p[q]; if (std::max(std::abs(J.x - mid.x), std::abs(J.y - mid.y)) > kTile / 2 + 50) continue;
    struct Arm { std::vector<V> p; double w, shift; int cls; }; std::vector<Arm> arms;
    const auto add = [&](uint32_t j, bool fromEnd, size_t k) { const Way& w = N.ways[j]; if (w.cls > 6 || w.r->flags & cityin::Tunnel) return; Arm a; a.w = w.w; a.shift = fromEnd ? -w.shift : w.shift; a.cls = w.cls; const double far = w.cls >= 2 ? 45 : 25;
      if (k == SIZE_MAX) a.p = follow(N, j, fromEnd, far); else { a.p.push_back(w.p[k]); double gone = 0; for (size_t z = k; fromEnd ? z > 0 : z + 1 < w.p.size();) { z = fromEnd ? z - 1 : z + 1; const V d = w.p[z] - a.p.back(); const double l = len(d); if (gone + l > far) { a.p.push_back(a.p.back() + d * ((far - gone) / l)); break; } gone += l; a.p.push_back(w.p[z]); } } if (a.p.size() > 1) arms.push_back(std::move(a)); };
    for (auto [j, e] : N.ends[node]) add(j, e, SIZE_MAX); for (uint32_t j : N.through[node]) for (size_t k = 1; k + 1 < N.ways[j].node.size(); ++k) if (N.ways[j].node[k] == node) { add(j, false, k); add(j, true, k); }
    if (arms.size() < 3) continue;
    for (size_t a = 0; a < arms.size(); ++a) {
      V d = arms[a].p[1] - arms[a].p[0]; d = d * (1 / std::max(.01, len(d))); double cut = 0; for (size_t b = 0; b < arms.size(); ++b) if (b != a) { V e = arms[b].p[1] - arms[b].p[0]; e = e * (1 / std::max(.01, len(e))); const double s = std::abs(d.x * e.y - d.y * e.x); if (s > .35) cut = std::max(cut, std::min(25., (arms[b].w / 2 + arms[a].w / 2 * std::abs(dot(d, e))) / s)); }
      double left = cut + 3; V eye = arms[a].p.back(), dir = d; for (size_t k = 1; k < arms[a].p.size(); ++k) { const V u = arms[a].p[k] - arms[a].p[k - 1]; const double l = len(u); if (l < .01) continue; dir = u * (1 / l); if (left <= l) { eye = arms[a].p[k - 1] + dir * left; break; } left -= l; }
      const V r{dir.y, -dir.x}; for (double off : {-arms[a].w / 4, arms[a].w / 4}) { const V E = eye + r * (arms[a].shift + off); for (size_t b = 0; b < arms.size(); ++b) if (b != a) { const auto& p = arms[b].p; V u = p.back() - p[p.size() - 2]; u = u * (1 / std::max(.01, len(u))); const V n{u.y, -u.x}; for (double e : {-arms[b].w / 2, arms[b].w / 2}) all.push_back({E, J, p.back() + n * (arms[b].shift + e)}); } }
    }
  }
  return all;
}

// What stands at the ways out of the houses round this tile, and how far they are from the pavement.
static void survey(const streetgen::Builder& B, const Net& N, int tx, int ty) {
  Site& s = site; s.open.clear(); s.balcony.clear(); s.sides.clear(); if (!city) return; std::vector<const houses::Known*> near; const V mid = B.mid();
  for (int x = tx - 1; x <= tx + 1; ++x) for (int y = ty - 1; y <= ty + 1; ++y) for (const houses::Known* k : city->roofs(x, y)) if (!k->large && std::max(std::abs(k->x - mid.x), std::abs(k->y - mid.y)) < kTile / 2 + k->reach + 18) near.push_back(k); for (const houses::Known* k : city->longOnes()) if (std::max(std::abs(k->x - mid.x), std::abs(k->y - mid.y)) < kTile / 2 + k->reach + 18) near.push_back(k);
  const auto close = [&](V p, double g) { return std::abs(p.x - mid.x) < kTile / 2 + g && std::abs(p.y - mid.y) < kTile / 2 + g; };
  struct Lane { V a, b; double half, walk; }; std::vector<Lane> lanes; if (const auto it = N.cell.find(cellOf(tx, ty)); it != N.cell.end()) for (uint32_t id : it->second) { const Way& w = N.ways[id]; if (w.cls > 7) continue; for (size_t k = 1; k < w.p.size(); ++k) { const V d = w.p[k] - w.p[k - 1]; const double l = len(d); if (l < .01) continue; const V off = V{d.y / l, -d.x / l} * w.shift; lanes.push_back({w.p[k - 1] + off, w.p[k] + off, w.w / 2, std::min(w.walkL, w.walkR)}); } }
  std::vector<citygen::Piece> pieces;
  for (const houses::Known* k : near) {
    const citygen::Building& b = city->building(*k); const uint32_t id = uint32_t(mix(uint64_t(b.id)));
    for (auto& l : b.f) for (int q : l.seg) { const auto& e = b.e[size_t(q)]; const V a{e.a.x, e.a.y}, z{e.b.x, e.b.y}; if (e.L > .8 && close((a + z) * .5, e.L / 2 + 8)) s.sides.push_back({a, z, {e.n.x, e.n.y}, &b, l.kind == citygen::Side::Party}); }
    pieces.clear(); city->pieces(*k, pieces); for (auto& p : pieces) {
      const V at{p.x, p.y}, u{std::cos(p.yaw), std::sin(p.yaw)}, out{u.y, -u.x};
      const bool door = roles::door(p.part), gate = roles::gate(p.part), shop = roles::shop(p.part);
      if (p.z < 2 && (door || gate || shop) && close(at, 18)) { double reach = 0; bool met = false; std::vector<const Lane*> by; for (auto& l : lanes) if (toSegment(at, l.a, l.b) < l.half + 20) by.push_back(&l); for (reach = .25; reach < 16 && !met; reach += .5) for (auto* l : by) if (toSegment(at + out * reach, l->a, l->b) < l->half + std::max(.4, l->walk - .3)) { met = true; break; } if (!met) reach = 3;
        s.open.push_back({gate ? Front::Gate : door ? Front::Door : Front::Shop, at, out, gate ? std::max(1.5, citygen::info(p.part).w * p.scaleU * .42) : door ? .95 : citygen::info(p.part).w * p.scaleU / 2, reach, id}); }
      if (p.z > 2.4 && p.z < 60 && close(at, 0)) { double d = 0, z = 0; if (roles::rail(p.part, p.variant, d, z)) s.balcony.push_back({at + out * d, out, p.z + z * p.scaleZ, id}); }
    }
  }
}

static void land(Out& o, const City& C, const Net& N, int tx, int ty, const Place& place, const Paths64& rest, const Paths64& kerbed, const Paths64& walk) {
  site.kerbed = kerbed;
  Site& s = site; s.tx = tx; s.ty = ty; constexpr int G = Site::G; s.land.assign(size_t(G * G), Yard); s.sight.assign(size_t(G * G), 0); s.road.assign(size_t(G * G), 99); s.wall.assign(size_t(G * G), 99); s.fences.clear(); s.hedges.clear();
  streetgen::Builder B(o, C, N, tx, ty, place); survey(B, N, tx, ty); const V org{tx * kTile, ty * kTile}, mid = B.mid(); const bool milan = town == 1; const double centre = B.fromCentre(mid);
  const auto cells = [&](V a, V b, double r, const auto& f) { for (int y = std::max(0, int((std::min(a.y, b.y) - r - org.y) * 2)); y <= std::min(G - 1, int((std::max(a.y, b.y) + r - org.y) * 2)); ++y) for (int x = std::max(0, int((std::min(a.x, b.x) - r - org.x) * 2)); x <= std::min(G - 1, int((std::max(a.x, b.x) + r - org.x) * 2)); ++x) f(size_t(y * G + x), org + V{(x + .5) / 2, (y + .5) / 2}); };
  for (auto& g : B.segs) if (g.cls < 8) cells(g.a, g.b, g.half + 25, [&](size_t i, V p) { s.road[i] = std::min(s.road[i], float(toSegment(p, g.a, g.b) - g.half)); });
  for (auto& b : B.houses) for (size_t i = 0, j = b.p->size() - 1; i < b.p->size(); j = i++) { const V a{(*b.p)[j].x / 100., (*b.p)[j].y / 100.}, e{(*b.p)[i].x / 100., (*b.p)[i].y / 100.}; cells(a, e, 6, [&](size_t k, V p) { s.wall[k] = std::min(s.wall[k], float(toSegment(p, a, e))); }); }
  for (auto& t : triangles(N, tx, ty)) { const auto side = [](V a, V b, V p) { return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x); }; const V lo{std::min({t.a.x, t.b.x, t.c.x}), std::min({t.a.y, t.b.y, t.c.y})}, hi{std::max({t.a.x, t.b.x, t.c.x}), std::max({t.a.y, t.b.y, t.c.y})}; cells(lo, hi, .5, [&](size_t i, V p) { const double u = side(t.a, t.b, p), v = side(t.b, t.c, p), w = side(t.c, t.a, p); if ((u >= 0 && v >= 0 && w >= 0) || (u <= 0 && v <= 0 && w <= 0) || std::min({toSegment(p, t.a, t.b), toSegment(p, t.b, t.c), toSegment(p, t.c, t.a)}) < .5) s.sight[i] = 1; }); }
  const auto any = [](uint8_t) { return true; }; const auto open = [](uint8_t c) { return c == Yard; };
  // the land use of the map, what lies on top first
  if (const auto a = N.areas.find(cellOf(tx, ty)); a != N.areas.end()) for (auto [kind, what] : {std::pair<int, uint8_t>{2, Water}, {5, Hard}, {8, Hard}, {4, Square}, {0, LawnMapped}, {6, LawnMapped}, {3, Wood}, {7, Rail}, {1, LawnMapped}}) for (const cityin::Area* t : a->second) if (t->kind == kind) { Paths64 shape; const auto ring = [&](const std::vector<P2>& q) { Path64 p; for (auto& v : q) p.push_back(Point64(v.x * 2ll, v.y * 2ll)); return forward(p); }; shape.push_back(ring(t->p)); for (auto& g : t->holes) { Path64 h = ring(g); std::reverse(h.begin(), h.end()); shape.push_back(h); } s.fillWith(shape, what, open); }

  const auto fixed = [&] { const Paths64 whole{rect(tx * TILE, ty * TILE, (tx + 1) * TILE, (ty + 1) * TILE)}; s.fillWith(common(walk, whole), Walk, any); s.fillWith(common(kerbed, whole), Road, any); for (auto& b : B.houses) { Path64 p; for (auto& q : *b.p) p.push_back(Point64(q.x * 2ll, q.y * 2ll)); s.fillWith({forward(p)}, Building, any); } }; fixed();

  // ---- what the land without a use on the map is
  const uint8_t slab = o.bin[size_t(Ground::Paving)].empty() ? uint8_t(0) : o.v[o.bin[size_t(Ground::Paving)].front()].look;   // the paving goes on as it lies beside the street
  Paths64 dense, loose; double share = 0;
  { struct Lot { V c; double area; const std::vector<P2>* p; }; std::vector<Lot> lots; for (auto& b : B.houses) { double a = 0; for (size_t i = 0, j = b.p->size() - 1; i < b.p->size(); j = i++) a += double((*b.p)[j].x) * (*b.p)[i].y - double((*b.p)[i].x) * (*b.p)[j].y; lots.push_back({{(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2}, std::abs(a) / 2e4, b.p}); }
    for (auto& l : lots) { const double reach = std::sqrt(l.area) + 30; if (std::max(std::abs(l.c.x - mid.x), std::abs(l.c.y - mid.y)) > kTile / 2 + reach) continue; double covered = 0; for (auto& q : lots) if (len(q.c - l.c) < 110) covered += q.area; share = covered / (3.14159 * 110 * 110);
      const double far = B.fromCentre(l.c); const bool green = milan ? far > 2200 && share < .34 : share < (far < 1500 ? .27 : .36); Path64 p; for (auto& q : *l.p) p.push_back(Point64(q.x * 2ll, q.y * 2ll)); (green ? loose : dense).push_back(forward(p)); } }
  const Paths64 built = unite([&] { Paths64 a = dense; join(a, loose); return a; }());
  // ways to the doors, the ground in front of shops
  Paths64 ways, courts; for (auto& q : s.open) { const V u{-q.out.y, q.out.x}; join(q.what == Front::Shop ? courts : ways, box(q.p - u * q.half, q.p + u * q.half, q.out, -.1, q.what == Front::Shop ? std::max(q.reach, 2.) + .2 : q.reach + .2)); }
  // Bucharest's boulevards in the middle of town have closed fronts: up to 28 m from the carriageway the ground is paved, whatever the share of land built on, and the narrow island between the two halves too.
  Paths64 boulevard; if (!milan) if (const auto it = N.cell.find(cellOf(tx, ty)); it != N.cell.end()) { const auto close = [&](V p, V q) { return std::max(p.x, q.x) > org.x - 40 && std::min(p.x, q.x) < org.x + kTile + 40 && std::max(p.y, q.y) > org.y - 40 && std::min(p.y, q.y) < org.y + kTile + 40; }; for (uint32_t id : it->second) { const Way& w = N.ways[id]; if (w.cls >= 3 && w.cls <= 6 && B.fromCentre(w.p[w.p.size() / 2]) < 2600) ribbon(boulevard, w, w.w / 2 - w.shift + 28, w.w / 2 + w.shift + 28, close); } boulevard = unite(boulevard); }
  Paths64 rails; if (const auto r = N.railsAt.find(cellOf(tx, ty)); r != N.railsAt.end()) for (const auto& [a, b] : r->second) { const double l = len(b.first - a.first); if (l < .05) continue; const V d = (b.first - a.first) * (1 / l), n{d.y, -d.x}; rails.push_back(forward({pt(a.first - d * .2 + n * 1.25), pt(b.first + d * .2 + n * 1.25), pt(b.first + d * .2 - n * 1.25), pt(a.first - d * .2 - n * 1.25)})); }
  // front gardens: Bucharest's blocks and interwar houses, Milan's flats outside the centre
  Paths64 gardens; struct Panel { V p, along, out; const citygen::Building* h; }; std::vector<Panel> panels;
  for (auto& e : s.sides) {
    using Y = citygen::Style; const auto& h = *e.h; const uint64_t id = uint64_t(h.id); const double far = B.fromCentre({h.c.x, h.c.y}), l = len(e.b - e.a); if (e.blank || l < 2.5) continue; const bool block = h.style == Y::Pan || h.style == Y::Con || h.style == Y::New || h.style == Y::Tow, villa = h.style == Y::Mod || h.style == Y::Neo || h.style == Y::Ecl || h.style == Y::Out || h.style == Y::Small || h.style == Y::Lib;
    const double likely = milan ? (far < 1800 ? .03 : far < 2600 ? .2 : block ? .55 : villa ? .5 : .1) : block ? .84 : villa ? .8 : .12; if (Site::lot(id, 71) > likely) continue; const V u = (e.b - e.a) * (1 / l); const double want = (block ? 2.6 : 2.2) + Site::lot(id, 72) * 2.6;
    for (double t = 1; t + 1 <= l + .3; t += 2) { const V p = e.a + u * std::min(t, l - 1); if (!B.mine(p) && len(p - mid) > 200) continue; double free = 0; const int i = s.index(p + e.out * .5); if (i < 0) continue;
      for (free = .6; free < 9; free += .5) { const V q = p + e.out * free; if (s.index(q) < 0) break; const uint8_t g = s.at(q); if (g == Walk || g == Road || g == Building) break; }
      if (free < 1.1) continue; const double deep = free < want + 1.8 ? free - .1 : want; join(gardens, box(p - u * 1.01, p + u * 1.01, e.out, .3, deep)); panels.push_back({p + e.out * (deep - .08), u, e.out, &h}); }
  }
  if (!rest.empty()) {
    ways = common(unite(ways), rest); courts = minus(common(unite(courts), rest), ways); rails = common(unite(rails), rest); const Paths64 closed = [&] { Paths64 a = ways; join(a, courts); join(a, rails); return unite(a); }();
    gardens = minus(minus(minus(common(unite(gardens), rest), closed), built), boulevard);
    Paths64 hard = grow(unite(dense), milan ? 9 : 5.5, Clipper2Lib::JoinType::Miter); join(hard, grow(unite(loose), .7, Clipper2Lib::JoinType::Miter)); join(hard, closed); join(hard, boulevard); join(hard, grow(walk, .05, Clipper2Lib::JoinType::Miter));
    join(hard, minus(grow(grow(kerbed, 2.1), -2.1), kerbed));   // a median under some four metres is stone, unless the map says it is green (that land is not in `rest`)
    Paths64 lawn; if (!milan || centre > 1900) { lawn = minus(minus(rest, unite(hard)), gardens); lawn = grow(grow(lawn, -.55, Clipper2Lib::JoinType::Miter), .5, Clipper2Lib::JoinType::Miter); lawn = common(lawn, rest); } { Paths64 keep; for (auto& p : lawn) if (areaOf(p) > 3 || areaOf(p) < -.4) keep.push_back(p); lawn = keep; }
    // here and there a yard for cars on the lawns of the estates
    Paths64 yards; const int64_t ox = tx * TILE, oy = ty * TILE; for (int k = 0; k < 7; ++k) { const uint32_t r = mix(uint64_t(uint32_t(tx)) * 3571u + uint32_t(ty) * 9973u + uint32_t(k) * 13); const int64_t x = ox + int64_t(r % 230) * U, y = oy + int64_t((r >> 9) % 230) * U; yards.push_back(rect(x, y, x + 22 * U, y + 11 * U)); } yards = common(unite(yards), lawn); { Paths64 keep; for (auto& p : yards) { double near = 99; for (auto& q : p) near = std::min(near, s.toRoad({double(q.x) / U, double(q.y) / U})); if (areaOf(p) > 60 && near > 7) keep.push_back(p); } yards = keep; } lawn = minus(lawn, yards);
    // Paths nobody planned: from a door slantwise to the pavement, and straight across from one kerb to the other.
    Paths64 worn; const auto trail = [&](V a, V b, double wide, uint32_t k) { const double l = len(b - a); if (l < 1.5) return; const V d = (b - a) * (1 / l), n{d.y, -d.x}; const int m = std::max(2, int(l / 2.5)); std::vector<V> L, R; for (int i = 0; i <= m; ++i) { const double t = double(i) / m, bow = std::sin(t * kPi) * (Site::lot(k, 3) - .5) * l * .16 + (Site::lot(k, uint32_t(10 + i)) - .5) * .25, w = wide * (.75 + .5 * Site::lot(k, uint32_t(40 + i))) / 2; const V p = a + d * (l * t) + n * bow; L.push_back(p - n * w); R.push_back(p + n * w); } Path64 q; for (V p : R) q.push_back(pt(p)); for (size_t i = L.size(); i--;) q.push_back(pt(L[i])); worn.push_back(forward(q)); };
    for (auto& q : s.open) if (q.what == Front::Door && q.reach > 4 && Site::chance(q.p, 5) < (milan ? .15 : .5)) { const V u{-q.out.y, q.out.x}; const double go = (Site::chance(q.p, 6) < .5 ? -1 : 1) * (3 + 7 * Site::chance(q.p, 7)); trail(q.p + q.out * 1.2, q.p + q.out * (q.reach + .3) + u * go, .55 + .4 * Site::chance(q.p, 8), mix(uint64_t(q.house) + 5)); }
    if (const auto it = N.cell.find(cellOf(tx, ty)); it != N.cell.end()) for (uint32_t id : it->second) { const Way& w = N.ways[id]; if (w.cls < 1 || w.cls > 6 || w.bent || w.length < 12) continue; const double step = milan ? 120 : 55; for (double t = 6 + step * Site::lot(uint64_t(w.r->id), 9); t < w.length - 6; t += step * (.5 + Site::lot(uint64_t(w.r->id), uint32_t(t)))) { V d; const V c = along(w, t, &d); if (len(c - mid) > 200) continue; const V r{d.y, -d.x}; for (int side : {-1, 1}) if (Site::lot(uint64_t(w.r->id), uint32_t(t) + 500u + uint32_t(side)) < .5) { const V a = c + r * (side * (w.w / 2 + .1) + w.shift); trail(a, a + r * (side * 15.) + d * ((Site::lot(uint64_t(w.r->id), uint32_t(t) + 900u) - .5) * 9), .5 + .35 * Site::lot(uint64_t(w.r->id), uint32_t(t) + 700u), uint32_t(id) * 64u + uint32_t(t)); } } }
    // trodden and dried spots, most of them along the pavements
    for (int k = 0; k < (milan ? 50 : 130); ++k) { const uint32_t r = mix(uint64_t(uint32_t(tx)) * 48611u + uint32_t(ty) * 22291u + uint32_t(k) * 7919u); const V c{org.x + r % 2560 / 10., org.y + (r >> 12) % 2560 / 10.}; const double d = s.toRoad(c); if (d > 14 || (d > 6 && r % 3)) continue; Path64 p; const double R = .5 + Site::lot(r, 1) * 1.3; for (int q = 0; q < 9; ++q) { const double a = 2 * kPi * q / 9, z = R * (.6 + .8 * Site::lot(r, uint32_t(q + 2))); p.push_back(pt(c + V{std::cos(a) * z * 1.5, std::sin(a) * z})); } worn.push_back(forward(p)); }
    const Paths64 allGreen = [&] { Paths64 a = lawn; join(a, gardens); return unite(a); }(); worn = common(unite(worn), lawn);
    // uneven green: broad patches of drier and fresher grass
    Paths64 dry, fresh; for (int k = 0; k < 26; ++k) { const uint32_t r = mix(uint64_t(uint32_t(tx)) * 7349u + uint32_t(ty) * 5381u + uint32_t(k) * 104729u); const V c{org.x + r % 2560 / 10., org.y + (r >> 12) % 2560 / 10.}; Path64 p; const double R = 3 + 9 * Site::lot(r, 1); for (int q = 0; q < 12; ++q) { const double a = 2 * kPi * q / 12, z = R * (.6 + .7 * Site::lot(r, uint32_t(q + 2))); p.push_back(pt(c + V{std::cos(a) * z, std::sin(a) * z * .7})); } (k % 2 ? dry : fresh).push_back(forward(p)); }
    const Paths64 bare = worn; Paths64 left = minus(allGreen, bare); const Paths64 a = common(unite(dry), left); left = minus(left, a); const Paths64 b = common(unite(fresh), left); left = minus(left, b);
    fill(o, a, Ground::Plain, 13, 5); fill(o, b, Ground::Plain, 13, 4); fill(o, left, Ground::Plain, 13, 3); fill(o, bare, Ground::Plain, 13, 13);
    fill(o, ways, Ground::Paving, 13, slab); fill(o, rails, Ground::Plain, 13, 6); fill(o, yards, Ground::Plain, 13, 14);
    // What is left is hard: in front of the houses and between them. Within 14 m of a street it is pavement like the rest, behind that yards in several shades.
    Paths64 stone = minus(minus(minus(minus(rest, allGreen), ways), rails), yards); Paths64 street; if (const auto it = N.cell.find(cellOf(tx, ty)); it != N.cell.end()) for (uint32_t id : it->second) { const Way& w = N.ways[id]; if (w.cls < 1 || w.cls > 6) continue; const auto close = [&](V p, V q) { return std::max(p.x, q.x) > org.x - 30 && std::min(p.x, q.x) < org.x + kTile + 30 && std::max(p.y, q.y) > org.y - 30 && std::min(p.y, q.y) < org.y + kTile + 30; }; ribbon(street, w, w.w / 2 - w.shift + 14, w.w / 2 + w.shift + 14, close); }
    const Paths64 front = common(stone, unite(street)); stone = minus(stone, front); fill(o, front, Ground::Paving, 13, slab);
    for (int i = 0; i < 40 && !stone.empty(); ++i) { const uint32_t r = mix(uint64_t(uint32_t(tx)) * 92821u + uint32_t(ty) * 68917u + uint32_t(i)); const int64_t x = ox + int64_t(r % 256) * U, y = oy + int64_t((r >> 8) % 256) * U; const Paths64 part = common(stone, Paths64{rect(x - 12 * U, y - 9 * U, x + 12 * U, y + 9 * U)}); if (part.empty()) continue; stone = minus(stone, part); static const uint8_t look[] = {0, 1, 14, 2, 7}; fill(o, part, Ground::Plain, 13, look[(r >> 16) % (milan ? 4 : 5)]); }
    fill(o, stone, Ground::Plain, 13, milan ? 0 : 1);
    for (auto& y : yards) { int64_t x0 = INT64_MAX, y0 = x0, x1 = INT64_MIN; for (auto& p : y) { x0 = std::min(x0, p.x); x1 = std::max(x1, p.x); y0 = std::min(y0, p.y); } for (double x = double(x0) / U + .5; x < double(x1) / U - .3; x += 2.5) { const V u{x, double(y0) / U + .4}, v{x, double(y0) / U + 5.0}; if (B.mine((u + v) * .5) && Clipper2Lib::PointInPolygon(pt(u), y) != Clipper2Lib::PointInPolygonResult::IsOutside && Clipper2Lib::PointInPolygon(pt(v), y) != Clipper2Lib::PointInPolygonResult::IsOutside) B.strip(8, u, v, .1, .136); } }
    s.fillWith(lawn, Lawn, any); s.fillWith(gardens, Garden, any); s.fillWith(worn, Worn, any); s.fillWith(ways, Path, any); s.fillWith(courts, Forecourt, any); s.fillWith(front, Forecourt, any); s.fillWith(rails, Rail, any); s.fillWith(yards, Hard, any);
  }
  fixed();

  // ---- planted strips along wide pavements of stone: grass between kerb and passers-by, with gaps to get out of a parked car
  Paths64 strips, bare; if (const auto it = N.cell.find(cellOf(tx, ty)); it != N.cell.end()) for (uint32_t id : it->second) {
    const Way& w = N.ways[id]; if (w.cls < 2 || w.cls > 5 || w.bent || w.length < 20 || w.r->flags & cityin::Tunnel) continue; const uint64_t habit = mix(uint64_t(w.r->name ? w.r->name : uint64_t(w.r->id)) * 2654435761u + 77);
    for (int side : {-1, 1}) { const double walkway = side < 0 ? w.walkL : w.walkR; if (walkway < 2.4) continue; const double far = B.fromCentre(w.p.front()); if (!milan && w.cls >= 3 && far < 2600) continue; if (Site::lot(habit, uint32_t(3 + side)) > (milan ? (far > 2500 ? .4 : 0.) : w.cls >= 3 ? .75 : .4)) continue;
      const double deep = 1.2 + Site::lot(habit, 8) * .9; double from = -1; const double endA = w.cutA + 9, endB = w.length - w.cutB - 9; const auto close = [&](double to) { if (from >= 0 && to - from > 3) { Path64 q; std::vector<V> back; for (double t = from; t < to + .01; t += std::min(4., std::max(.02, to - t))) { V d; const V c = along(w, t, &d), r = V{d.y, -d.x} * double(side), e = c + V{d.y, -d.x} * w.shift + r * (w.w / 2); q.push_back(pt(e + r * .4)); back.push_back(e + r * (.4 + deep)); if (t >= to) break; } for (size_t i = back.size(); i--;) q.push_back(pt(back[i])); strips.push_back(forward(q)); } from = -1; };
      double gap = 0; for (double t = endA; t < endB; t += 1) { V d; const V c = along(w, t, &d), r = V{d.y, -d.x} * double(side), e = c + V{d.y, -d.x} * w.shift + r * (w.w / 2); bool ok = B.offPlace(e); if (gap > 0) { gap -= 1; ok = false; }
        if (ok) { for (double x : {.5, 1.5, deep + .5, deep + 1.5, deep + 2.4}) { const uint8_t g = s.at(e + r * x); if (g != 255 && g != Walk && g != Forecourt && g != Square && g != Yard) ok = false; } }
        if (ok) for (auto& i : C.items) if (i.kind == 3 || i.kind == 10) { const V q{i.p.x / 100., i.p.y / 100.}; if (std::abs(q.x - e.x) < 25 && len(q - e) < (i.kind == 3 ? i.width / 200. + 4.5 : 17)) { ok = false; break; } }
        if (!ok) close(t); else if (from < 0) from = t; else if (t - from > 9 + 12 * Site::lot(habit + uint64_t(t / 7), 5)) { close(t); gap = 1 + int(Site::lot(habit + uint64_t(t), 6) * 3); } } close(endB); } }
  if (!strips.empty()) { Paths64 onto; join(onto, common(walk, Paths64{rect(tx * TILE, ty * TILE, (tx + 1) * TILE, (ty + 1) * TILE)})); join(onto, rest); strips = common(unite(strips), unite(onto)); for (int k = 0; k < 160; ++k) { const uint32_t r = mix(uint64_t(uint32_t(tx)) * 9176u + uint32_t(ty) * 1337u + uint32_t(k) * 911u); if (strips.empty()) break; const Path64& p = strips[r % strips.size()]; if (p.empty()) continue; const Point64 q = p[(r >> 8) % p.size()]; const V c{double(q.x) / U + (r >> 16) % 80 / 10. - 4, double(q.y) / U + (r >> 20) % 80 / 10. - 4}; Path64 z; for (int e = 0; e < 7; ++e) { const double a = 2 * kPi * e / 7, R = .4 + .7 * Site::lot(r, uint32_t(e)); z.push_back(pt(c + V{std::cos(a) * R, std::sin(a) * R})); } bare.push_back(forward(z)); }
    bare = common(unite(bare), strips); fill(o, minus(strips, bare), Ground::Plain, 14, 3); fill(o, bare, Ground::Plain, 14, 13); s.fillWith(strips, Strip, any); s.fillWith(bare, Worn, any); }
  // where the gardens end: a panel every 2 m
  const auto onBoulevard = [&](V q) { int in = 0; for (auto& g : boulevard) in += Clipper2Lib::PointInPolygon(pt(q), g) != Clipper2Lib::PointInPolygonResult::IsOutside ? (Clipper2Lib::Area(g) > 0 ? 1 : -1) : 0; return in > 0; };
  for (auto& p : panels) { if (roles::fences.near(p.p.x, p.p.y, 3.5) || onBoulevard(p.p)) continue; const double kind = Site::lot(uint64_t(p.h->id), 73); if (!B.mine(p.p)) continue; (kind < (milan ? .45 : .68) ? s.fences : s.hedges).push_back({p.p, p.along}); if (kind > .3 && kind < (milan ? .45 : .68) && Site::lot(uint64_t(p.h->id), 74) < .55) s.hedges.push_back({p.p - p.out * .45, p.along}); }
  // trees on the lawns, away from everything a driver has to see
  for (double x = 3; x < 256; x += 9) for (double y = 3; y < 256; y += 9) { const uint32_t r = mix(uint64_t(uint32_t(tx * 1024 + int(x))) * 2000003u + uint32_t(ty * 1024 + int(y))); const V q{org.x + x + (r >> 8) % 60 / 10., org.y + y + (r >> 16) % 60 / 10.}; const uint8_t g = s.at(q); if ((g != Lawn && g != Garden) || r % 100 > (milan ? 30u : 40u) || s.toWall(q) < 2.6 || s.toRoad(q) < 1.6) continue; bool near = false; for (V t : B.mappedTrees) near |= len(t - q) < 5; if (!near && !s.seen(q, .4) && !B.clear(q, 26) && !B.hidden(q, 2.4)) B.put((r >> 24) % 3 ? streetgen::Linden : streetgen::Plane, q, {1, 0}, 1.4, false, 2.4, 1.5, uint8_t((r >> 5) % 190)); }
}

// ---------------------------------------------------------------- what grows and stands
struct Planter : streetgen::Builder {
  Site& s = site; size_t mapped = 0;
  Planter(Out& out, const City& c, const Net& n, int x, int y, const Place& p) : Builder(out, c, n, x, y, p) {}
  static V facing(V out) { return {out.y, -out.x}; }   // the model's row runs along +x and it grows away from the wall, to the left of that
  void stand(uint8_t kind, V p, V face, uint8_t who, uint8_t size = 128, bool turned = true) {
    const double yaw = std::atan2(-face.y, face.x) / (2 * kPi), x = (p.x - (tx + .5) * kTile) * 100, y = (p.y - (ty + .5) * kTile) * 100; if (!Out::fits(x) || !Out::fits(y)) return;
    o.trees.push_back({int16_t(std::lround(x)), int16_t(std::lround(y)), kind, turned ? uint8_t(int(std::lround(yaw * 256)) & 255) : uint8_t(0), size, who});
  }
  bool atDoor(V p, double r) const { for (auto& q : s.open) { if (std::abs(q.p.x - p.x) > 20 || std::abs(q.p.y - p.y) > 20) continue; if (q.what == Front::Shop) { if (toSegment(p, q.p, q.p + q.out * 1.) < r + .9) return true; } else if (toSegment(p, q.p, q.p + q.out * q.reach) < r + q.half + .1) return true; } return false; }
  bool atCrossing(V p, double r) const { for (auto& [q, k] : crossings) if (len(p - q) < k + r) return true; return false; }
  std::vector<std::pair<V, double>> crossings;
  static bool stone(uint8_t c) { return c == Walk || c == Forecourt || c == Square || c == Yard; }
  // The one gate everything passes: true if a thing of this kind may stand here.
  bool may(uint8_t kind, V p, double road = .12, bool alone = true) const {
    const Size z = sizeOf(kind); if (!mine(p) || !offPlace(p) || s.toRoad(p) < z.r + road + .3) return false;   // .3: the cells are half a metre wide
    if (!clear(p, z.r + road) || atCrossing(p, z.r) || atDoor(p, z.r)) return false; if (alone && used(p, z.r)) return false;
    if (z.h > .6 && (s.seen(p, z.r) || hidden(p, z.r + .15))) return false; return true;
  }
  bool on(V p, double r, const auto& good) const { for (V d : {V{0, 0}, V{r, 0}, V{-r, 0}, V{0, r}, V{0, -r}, V{r * .7, r * .7}, V{-r * .7, r * .7}, V{r * .7, -r * .7}, V{-r * .7, -r * .7}}) if (!good(s.at(p + d))) return false; return true; }

  void run() {
    const bool B = town == 0; const V org{tx * kTile, ty * kTile}; using streetgen::Thing; const auto green = [](uint8_t c) { return grassy(c); };
    for (auto& t : C.items) if (t.kind == 3) { const V p{t.p.x / 100., t.p.y / 100.}; if (len(p - mid()) < 260) crossings.push_back({p, t.width / 200. + 2.2}); }
    // what stands already
    for (auto& t : o.trees) { const V p{(tx + .5) * kTile + t.x / 100., (ty + .5) * kTile + t.y / 100.}; const auto k = t.kind; if (k >= streetgen::LitterA && k <= streetgen::ManholePave) continue; take(p, k == streetgen::Shelter ? 1.8 : k == streetgen::Hedge || k == streetgen::Fence || k == streetgen::LowWall ? .7 : k == streetgen::Container || k == streetgen::Bench || k == streetgen::Column ? .85 : k <= streetgen::Plane ? .5 : .35); }
    const size_t before = o.trees.size();
    for (size_t i = 0; i < before; ++i) { auto t = o.trees[i]; const V p{(tx + .5) * kTile + t.x / 100., (ty + .5) * kTile + t.y / 100.}; const double c = Site::chance(p, 21);
      if ((t.kind == streetgen::Bollard || t.kind == streetgen::SlimPost) && c < (B ? .07 : .02)) o.trees[i].kind = t.kind == streetgen::Bollard ? BollardLeaning : PostLeaning;
      if ((t.kind == streetgen::BinB || t.kind == streetgen::BinM || t.kind == streetgen::Container) && c < (B ? .3 : .1)) { const double a = t.turn * (2 * kPi / 256); const V side{std::sin(a), std::cos(a)}; for (double f : {1., -1.}) { const V q = p + side * (f * (t.kind == streetgen::Container ? 1.5 : .85)); if (may(BinBags, q, .1) && on(q, .3, stone)) { stand(BinBags, q, {std::cos(c * 90), std::sin(c * 90)}, 2); take(q, .5); break; } } }
      if (t.kind <= streetgen::Plane) { const uint8_t g = s.at(p); if ((g == Walk || g == Forecourt || g == Square) && s.toRoad(p) > .5 && (B || c < .8) && may(TreePit, p, -.12, false) && on(p, .5, stone)) { const Way* w = nullptr; V d{1, 0}; double best = 9; for (auto& z : segs) if (z.cls < 7) { const double q = toSegment(p, z.a, z.b) - z.half; if (q < best) { best = q; d = (z.b - z.a) * (1 / len(z.b - z.a)); } } (void)w; stand(TreePit, p, d, 1); } }
      if (t.kind == streetgen::Fence && Site::field(p, 9, 31) > (B ? .66 : .74) && may(IvyFence, p, .1, false)) { const double a = t.turn * (2 * kPi / 256); stand(IvyFence, p, {std::cos(a), -std::sin(a)}, 2); } }
    gardens(B); strips(B); lawns(B, org); walls(B); kerbs(B); balconies(B); shops(B); works(B); markets();
    // Last look with the exact line of the kerb: no post, plant or thing stands on the carriageway. (The posts of street_things.h go by the width of the road alone.)
    o.trees.erase(std::remove_if(o.trees.begin(), o.trees.end(), [&](const auto& t) { const int k = t.kind; const bool post = k == streetgen::Bollard || k == streetgen::BallBollard || k == streetgen::SlimPost; if (!post && (k <= GrassShort || k > Pigeons || k == GrassLong || k == WeedsGutter || k == BalconyPlants)) return false;
      const V p{(tx + .5) * kTile + t.x / 100., (ty + .5) * kTile + t.y / 100.}; return s.toRoad(p) < 1 && s.wet(p); }), o.trees.end());
    // sorted, so that the file packs well
    std::stable_sort(o.trees.begin() + long(before), o.trees.end(), [](auto& a, auto& b) { return std::tuple(a.kind, a.y / 100, a.x) < std::tuple(b.kind, b.y / 100, b.x); });
  }

  void gardens(bool B) {
    for (auto& [p, d] : s.fences) if (may(GardenFence, p, .1) && !indoors(p, .3)) { stand(GardenFence, p, d, 1); take(p, .7); if (Site::field(p, 8, 31) > (B ? .6 : .7)) stand(IvyFence, p, d, 2); }
    for (auto& [p, d] : s.hedges) if (may(HedgeA, p, .1) && !indoors(p, .35)) { const uint8_t k = Site::field(p, 40, 32) < (B ? .4 : .75) ? HedgeA : HedgeB; if (Site::field(p, 5, 33) < .12) continue; stand(k, p, d, 1, uint8_t(110 + 36 * Site::chance(p, 34))); take(p, .7); }
    // bushes: one or two sorts to a house, in groups
    for (double x = .8; x < 256; x += 1.6) for (double y = .8; y < 256; y += 1.6) { V p{tx * kTile + x, ty * kTile + y}; p = p + V{(Site::chance(p, 41) - .5) * 1.3, (Site::chance(p, 42) - .5) * 1.3}; const uint8_t g = s.at(p); if (!grassy(g) || g == Wood) continue; const double d = s.toRoad(p); if (d > 26) continue;
      const double likely = g == Garden ? .42 : g == Strip ? (B ? .12 : .08) : g == LawnMapped ? .035 : .05; if (Site::field(p, 7, 43) * .8 + Site::chance(p, 44) * .4 > .18 + likely * 1.1) continue;
      static const uint8_t sorts[] = {Rose, Spiraea, Lilac, Forsythia, Rose, Spiraea}; uint8_t k = sorts[int(Site::field(p, 22, 45) * 5.99)]; if (Site::chance(p, 46) < .3) k = sorts[int(Site::chance(p, 47) * 5.99)]; if (g == Strip) k = Site::chance(p, 48) < .7 ? Rose : Spiraea; const double r = sizeOf(k).r; if (s.toWall(p) < r * .55 || indoors(p, r * .5) || !may(k, p, .25) || !on(p, r * .6, [](uint8_t c) { return grassy(c) || c == Worn; })) { if (k != Rose && s.toWall(p) > .45 && may(Rose, p, .25) && on(p, .4, [](uint8_t c) { return grassy(c); })) k = Rose; else continue; }
      stand(k, p, {std::cos(x * 7 + y), std::sin(x * 7 + y)}, uint8_t(g == LawnMapped ? 1 : 2), uint8_t(70 + 150 * Site::chance(p, 49))); take(p, sizeOf(k).r * .8); }
  }

  // Strips and the edge of the lawns along main streets: beds and low hedges in runs.
  void strips(bool B) {
    const auto it = N.cell.find(cellOf(tx, ty)); if (it == N.cell.end()) return;
    for (uint32_t id : it->second) { const Way& w = N.ways[id]; if (w.cls < 2 || w.cls > 6 || w.bent || w.r->flags & cityin::Tunnel) continue; const uint64_t habit = mix(uint64_t(w.r->name ? w.r->name : uint64_t(w.r->id)) * 40503u + 5);
      for (int side : {-1, 1}) { const double liked = Site::lot(habit, uint32_t(4 + side)); for (double t = w.cutA + 6; t < w.length - w.cutB - 6; t += 2.06) { V d; const V c = along(w, t, &d); if (len(c - mid()) > 190) continue; const V r = V{d.y, -d.x} * double(side), e = c + V{d.y, -d.x} * w.shift + r * (w.w / 2);
          // the first green beside the kerb or behind the pavement
          double in = .6; while (in < 7 && !grassy(s.at(e + r * in))) in += .5; if (in >= 7) continue; const double f = Site::field(e, 16, 61 + uint32_t(side)); const V p = e + r * (in + .55);
          if (liked < (B ? .5 : .35) && f > .42 && on(p, .4, [](uint8_t x) { return grassy(x); }) && may(HedgeA, p, .2)) { stand(liked < .2 ? HedgeB : HedgeA, p, d, 2, uint8_t(96 + 40 * Site::chance(p, 62))); take(p, .75); }
          else if (w.cls >= 3 && f < (B ? .34 : .26) && on(p + r * .1, .5, [](uint8_t x) { return grassy(x); }) && may(BedFlowers, p + r * .1, .15)) { stand(BedFlowers, p + r * .1, d, 2); take(p + r * .1, .95); } } } }
  }

  void lawns(bool B, V org) {
    // Short grass fills the square metres of a grid, so a row of them is one entry: `size` says how many follow each other to the east (treePieces takes them apart again).
    int run = 0, runY = -1, runX = 0; uint8_t runWho = 0; const auto lay = [&](int x, int y, uint8_t who) { if (run && runY == y && runX + run == x && runWho == who && run < 255) { ++o.trees.back().size; ++run; return; } run = 0; const size_t n = o.trees.size(); stand(GrassShort, {org.x + x + .5, org.y + y + .5}, {1, 0}, who, 1, false); if (o.trees.size() != n) { run = 1; runX = x; runY = y; runWho = who; } };
    std::vector<std::pair<V, std::pair<V, uint8_t>>> tallOnes;
    for (int y = 0; y < 256; ++y) for (int x = 0; x < 256; ++x) { const V p{org.x + x + .5, org.y + y + .5}; const uint8_t g = s.at(p); if (!grassy(g)) continue; const double d = s.toRoad(p); if (d > (g == Wood ? 8 : 13)) continue; if (!offPlace(p) || d < .85 || atCrossing(p, .3)) continue;
      bool whole = true; for (V q : {V{.48, .48}, V{-.48, .48}, V{.48, -.48}, V{-.48, -.48}}) whole &= grassy(s.at(p + q)) || s.at(p + q) == Worn; const uint8_t who = g == LawnMapped ? 0 : 1; const double tall = Site::field(p, 11, 51);
      if (whole && clear(p, .52)) { if (Site::field(p, 5, 52) > (g == Garden ? .16 : .10)) lay(x, y, who); if ((tall > .72 || g == Wood) && Site::chance(p, 53) < .4 && s.toRoad(p) > .9 && !atDoor(p, .3)) tallOnes.push_back({p, {{std::cos(tall * 60), std::sin(tall * 60)}, who}}); }
      else if (s.toWall(p) < 1.5 && Site::chance(p, 54) < .5 && clear(p, .6) && !atDoor(p, .4)) tallOnes.push_back({p, {{std::cos(tall * 60), std::sin(tall * 60)}, who}}); }
    for (auto& [p, f] : tallOnes) stand(GrassLong, p, f.first, f.second);
    // grass nobody cuts, at the foot of the fences
    for (auto& [p, d] : s.fences) if (Site::field(p, 6, 55) > .45 && mine(p) && offPlace(p) && clear(p, .6) && !atDoor(p, .5) && !atCrossing(p, .5)) for (double t : {-.5, .5}) stand(GrassLong, p + d * t, d, 1);
  }

  void walls(bool B) {
    for (auto& e : s.sides) { const double l = len(e.b - e.a); const V u = (e.b - e.a) * (1 / l); const auto& h = *e.h; const uint64_t id = uint64_t(h.id); using Y = citygen::Style; const bool old = h.style == Y::Mod || h.style == Y::Neo || h.style == Y::Ecl || h.style == Y::Out || h.style == Y::Small || h.style == Y::Lib || h.style == Y::Rin;
      for (double t = .5; t < l - .4; t += 1) { const V p = e.a + u * t + e.out * .03; if (!mine(p)) continue; const double d = s.toRoad(p + e.out * .4); if (d > 22) continue; const uint8_t g = s.at(p + e.out * .75); if (g == Building || g == Road || g == 255 || g == Water) continue;
        if (Site::field(p, 4.5, 81) > (B ? .60 : .80) - (e.blank ? .15 : 0) && clear(p, .7) && offPlace(p) && !atDoor(p, .3) && !atCrossing(p, .5)) stand(WeedsWall, p, facing(e.out), 2); }
      if ((e.blank || h.lv <= 3) && old && l > 2.6 && Site::lot(id, 82) < (B ? .16 : .06)) for (double t = 1.2; t < l - 1; t += 1.9) { const V p = e.a + u * t + e.out * .02; if (s.toRoad(p) > 25 || Site::field(p, 6, 83) < .4 || !may(IvyWall, p, .3, false)) continue; if (!e.blank) { bool near = false; for (auto& q : s.open) near |= len(q.p - p) < q.half + 1.6; if (near) continue; } stand(IvyWall, p, facing(e.out), 2, uint8_t(90 + 100 * Site::chance(p, 84))); } }
  }

  void kerbs(bool B) {
    const auto it = N.cell.find(cellOf(tx, ty)); if (it == N.cell.end()) return;
    for (uint32_t id : it->second) { const Way& w = N.ways[id]; if (w.cls < 1 || w.cls > 6 || w.bent || w.r->flags & cityin::Tunnel || w.length < 6) continue;
      for (int side : {-1, 1}) { const double walk = side < 0 ? w.walkL : w.walkR; for (double t = w.cutA + 2.5; t < w.length - w.cutB - 2.5; t += 1) { V d; const V c = along(w, t, &d); if (len(c - mid()) > 190) continue; const V r = V{d.y, -d.x} * double(side), e = c + V{d.y, -d.x} * w.shift + r * (w.w / 2); if (!mine(e) || !offPlace(e) || atCrossing(e, .4)) continue;
          if (Site::field(e, 5, 91 + uint32_t(side)) > (B ? .66 : .84)) { bool meets = false; for (auto& z : segs) if (z.cls < 8 && toSegment(e + r * .1, z.a, z.b) < z.half - .02) { meets = true; break; } if (!meets) stand(WeedsGutter, e - r * .005, facing(r * -1.), 2); }
          if (walk > 1 && Site::chance(e, 92) < (B ? .10 : .035)) { const V p = e + r * (.35 + Site::chance(e, 93) * (walk + 2.5)); if (on(p, .3, [](uint8_t x) { return x == Walk || x == Forecourt || x == Square; }) && !atDoor(p, .2)) stand(WeedsJoint, p, Site::chance(p, 94) < .5 ? d : r, 2); } } } }
    // the wider pavement in front of the houses wears like the rest: patches, sunken slabs, rubbish
    for (double x = 1; x < 256; x += 3.1) for (double y = 1; y < 256; y += 3.1) { V p{tx * kTile + x, ty * kTile + y}; p = p + V{Site::chance(p, 95) * 2.6, Site::chance(p, 96) * 2.6}; const uint8_t g = s.at(p); if (g != Forecourt && g != Square && g != Path) continue; if (s.toRoad(p) > 20 || !mine(p) || !offPlace(p)) continue; const double k = Site::chance(p, 97) * (B ? 1 : 3.2); if (k > .42 || !on(p, .6, stone)) continue; const V f{std::cos(k * 300), std::sin(k * 300)};
      stand(k < .05 ? SlabA : k < .10 ? SlabB : k < .16 ? SlabC : k < .24 ? SlabSunken : k < .34 ? WeedsJoint : Rubbish, p, f, 2); }
  }

  void balconies(bool B) { for (auto& b : s.balcony) { const double c = Site::chance(b.p, uint32_t(b.rail * 10) + 7), home = Site::lot(b.house, 101); if (c > (B ? .07 + .10 * home : .10 + .16 * home)) continue; const V u{-b.out.y, b.out.x}; const V p = b.p + u * ((Site::chance(b.p, uint32_t(b.rail * 10) + 8) - .5) * 1.1); if (!mine(p)) continue; const int z = int(std::lround(b.rail * 100)) + 8; stand(BalconyPlants, p, facing(b.out), uint8_t(2 | (z >> 8) << 2), uint8_t(z & 255)); } }

  void shops(bool B) {
    for (auto& q : s.open) if (q.what == Front::Shop) { const V u{-q.out.y, q.out.x}; if (!mine(q.p)) continue; const double c = Site::chance(q.p, 111);
        // a room's width in front of the shop has to stay free, and 1.6 m to walk past
        double deep = 0; while (deep < 12 && stone(s.at(q.p + q.out * (deep + .5)))) deep += .5; const double kerb = s.toRoad(q.p + q.out * .5);
        bool cafe = false; uint8_t who = 2; for (auto& x : uses) if (x.what == 'C' && len(x.c - q.p) < 9) { cafe = true; who = x.who ? uint8_t(1) : uint8_t(0); break; } if (!cafe) cafe = Site::lot(q.house, uint32_t(112 + int(c * 3))) < (B ? .05 : .09);
        if (cafe && std::min(deep, kerb) > 4.4) { const double line = 2.0 + .3 * c; for (double row = line; row < std::min(deep - 1.9, line + 3.4); row += 1.95) for (double a : {-.8, .95}) { const V p = q.p + q.out * (row + .25 * Site::chance(q.p, uint32_t(row * 9))) + u * (a + (Site::chance(q.p, uint32_t(a * 9 + 50)) - .5) * .4); if (Site::chance(p, 113) < .15 || !on(p, .6, stone) || !may(CafeTable, p, .8)) continue; stand(CafeTable, p, {std::cos(c * 40 + a), std::sin(c * 40 + a)}, who); take(p, .72); if (a > 0 && may(CafeUmbrella, p, .5, false)) stand(CafeUmbrella, p, u, who); } continue; }
        if (c < (B ? .10 : .05)) { const V p = q.p + u * (q.half - .1) + q.out * .45; bool door = false; for (auto& x : s.open) if (x.what != Front::Shop && len(x.p - p) < x.half + .7) door = true; if (!door && mine(p) && stone(s.at(p)) && clear(p, .9) && !used(p, .4) && !atCrossing(p, .4)) { stand(Cardboard, p, facing(q.out), 2); take(p, .45); } }
        if (c > (B ? .72 : .88) && deep > 3) { const V p = q.p + u * q.half + q.out * std::min(deep - 1.7, 3.0 + c); if (may(PlanterTired, p, .5) && on(p, .5, stone)) { stand(PlanterTired, p, u, 2); take(p, .62); } }
        if (c > .5 && c < (B ? .53 : .52) && deep > 3.2) { const V p = q.p + q.out * 2.2; if (may(DeliveryScooter, p, .6) && on(p, .5, stone)) { stand(DeliveryScooter, p, q.out, 2); take(p, .9); } } }
    // tubs, once meant to keep cars off, on every wide pavement
    for (double x = 2; x < 256; x += 5) for (double y = 2; y < 256; y += 5) { V p{tx * kTile + x, ty * kTile + y}; p = p + V{Site::chance(p, 121) * 4, Site::chance(p, 122) * 4}; if (Site::field(p, 30, 123) < (B ? .55 : .7) || Site::chance(p, 124) > .3 || s.toRoad(p) > 14 || s.toWall(p) < 2.2) continue; const uint8_t g = s.at(p); if (g != Forecourt && g != Square) continue; const bool stop = Site::chance(p, 125) < .05; const uint8_t k = stop ? Pigeons : PlanterTired; if (!on(p, 1.2, stone) || !may(k, p, .6)) continue; stand(k, p, {std::cos(x), std::sin(x)}, 2); take(p, .62); }
    for (auto& x : uses) if ((x.what == 'K' || x.what == 'F') && len(x.c - mid()) < 200) for (double r = 0; r < 9; r += 1) { bool done = false; for (int a = 0; a < 8 && !done; ++a) { const V p = x.c + V{std::cos(a * kPi / 4), std::sin(a * kPi / 4)} * r; const uint8_t k = x.what == 'K' ? NewsKiosk : FlowerKiosk; if (!mine(p) || s.toWall(p) < 2.2 || indoors(p, 1.6) || !on(p, 1.4, stone) || !may(k, p, .5)) { if (!r) a = 8; continue; } V d{1, 0}; double best = 99; for (auto& z : segs) if (z.cls < 7) { const double q = toSegment(p, z.a, z.b); if (q < best) { best = q; d = (z.b - z.a) * (1 / len(z.b - z.a)); } } stand(k, p, d, 0); take(p, 1.7); done = true; } if (done) break; }
  }

  void works(bool B) {
    // scaffolding with a tarpaulin on a few old houses, never over a door, with room to walk past
    for (auto& e : s.sides) { using Y = citygen::Style; const auto& h = *e.h; const double l = len(e.b - e.a); if (e.blank || l < 6 || h.lv < 2 || h.lv > 7 || !(h.style == Y::Ecl || h.style == Y::Lib || h.style == Y::L19 || h.style == Y::Neo || h.style == Y::Mod) || Site::lot(uint64_t(h.id), 131) > (B ? .012 : .010)) continue; const V u = (e.b - e.a) * (1 / l); if (s.toRoad((e.a + e.b) * .5 + e.out * .8) > 12) continue;
      const int n = std::min(8, int(l / 2.5)), up = std::min(9, int(h.lv * 3.1 / 2)); for (int i = 0; i < n; ++i) { const V p = e.a + u * (l / 2 + (i - (n - 1) / 2.) * 2.5) + e.out * .75; if (!may(Scaffold, p, 1.1, false) || indoors(p, .2)) continue; for (int k = 0; k < up; ++k) { const int z = k * 200; stand(Scaffold, p, facing(e.out), uint8_t(2 | (z >> 8) << 2), uint8_t(z & 255)); } take(p, 1.2); }
      const V heap = e.a - u * 1.6 + e.out * 1.5; if (may(SandHeap, heap, .6) && on(heap, .8, [](uint8_t c) { return c != Building && c != 255 && c != Road; })) { stand(SandHeap, heap, u, 2); take(heap, 1.2); } }
    // a hole in the pavement with barriers round it, and heaps of sand
    for (int k = 0; k < 14; ++k) { const uint32_t r = mix(uint64_t(uint32_t(tx)) * 6151u + uint32_t(ty) * 12289u + uint32_t(k) * 389u); const V p{tx * kTile + 4 + r % 2480 / 10., ty * kTile + 4 + (r >> 12) % 2480 / 10.}; const double d = s.toRoad(p); if (d < 2.6 || d > 14 || s.toWall(p) < 2.4) continue; const double c = Site::lot(r, 7);
      if (c < (B ? .25 : .12)) { if (may(SandHeap, p, .6) && on(p, 1.1, [](uint8_t g) { return g == Forecourt || g == Yard || g == Lawn || g == Worn; })) { stand(SandHeap, p, {std::cos(c * 60), std::sin(c * 60)}, 2); take(p, 1.2); } }
      else if (c < (B ? .5 : .3)) { V u{1, 0}; double best = 99; for (auto& z : segs) if (z.cls < 7) { const double q = toSegment(p, z.a, z.b); if (q < best) { best = q; u = (z.b - z.a) * (1 / len(z.b - z.a)); } } const V n{u.y, -u.x}; bool all = on(p, 1.6, stone); for (auto [q, f] : {std::pair{p + n * 1.1, u}, {p - n * 1.1, u}, {p + u * 1.1, n}, {p - u * 1.1, n}}) all = all && may(Barrier, q, .4); if (!all) continue; for (auto [q, f] : {std::pair{p + n * 1.1, u}, {p - n * 1.1, u}, {p + u * 1.1, n}, {p - u * 1.1, n}}) stand(Barrier, q, f, 2); stand(SlabSunken, p, u, 2); if (c < .4) stand(SandHeap, p, u, 2, 40); take(p, 2); } }
  }

  void markets() {   // stands only where the map has a market
    for (auto& x : uses) if (x.what == 'M' && len(x.c - mid()) < 200 + x.r) { if (x.p.size() < 3) { for (int i = 0; i < 6; ++i) { const V p = x.c + V{(i % 3 - 1) * 3.8, (i / 3) * 5. - 2.5}; if (on(p, 1.2, [](uint8_t g) { return g != Building && g != Road && g != 255 && g != Path; }) && !indoors(p, 1.5) && may(MarketStand, p, .5)) { stand(MarketStand, p, {1, 0}, 1); take(p, 1.6); } } continue; }
        V u = x.p[1] - x.p[0]; for (size_t i = 0; i < x.p.size(); ++i) { const V e = x.p[(i + 1) % x.p.size()] - x.p[i]; if (len(e) > len(u)) u = e; } u = u * (1 / std::max(.1, len(u))); const V n{u.y, -u.x}; std::vector<P2> ring; for (V q : x.p) ring.push_back({int32_t(q.x * 100), int32_t(q.y * 100)});
        for (double a = -x.r; a < x.r; a += 5.2) for (double b = -x.r; b < x.r; b += 3.7) { const V p = x.c + n * a + u * (b + Site::chance({a, b}, 141) * .5); if (!mine(p) || !within(ring, p.x * 100, p.y * 100) || Site::chance(p, 142) < .22 || indoors(p, 1.6) || !on(p, 1.2, [](uint8_t g) { return g != Building && g != Road && g != 255 && g != Path; }) || !may(MarketStand, p, .5)) continue; stand(MarketStand, p, u, x.who); take(p, 1.6); } }
  }
};

static void things(Out& o, const City& C, const Net& N, int tx, int ty, const Place& place) { Planter P(o, C, N, tx, ty, place); P.run(); }

}  // namespace placesgen
