// The buildings of a whole city for make_tiles: hands the footprints to the building rules (citygen, made by the buildings part) and turns the answer
// into straight fronts, roofs and colours. No rule about how a building looks belongs here.
#pragma once
#include <cmath>
#include <cstring>
#include <fstream>
#include <map>
#include <set>
#include <string>
#include <vector>
#include "Buildings.h"
#include "city_in.h"
#include "earcut.h"
#include "house_facts.h"
#include "street_profiles.h"
#include "roles.h"
#include <fstream>
#include <sstream>
#include <thread>
#include <atomic>

namespace houses {
struct P3 { double x, y, z; };
struct Known { size_t at = 0; int64_t id = 0; uint8_t levels = 1, style = 0, wear = 0, seed = 0, whoLevels = 2, whoStyle = 2, roofLook = 19, r = 150, g = 145, b = 135, roofR = 90, roofG = 88, roofB = 85; double groundFloor = 3.6, eaves = 3; uint16_t walls = 0; bool inSkyline = false, through = false, large = false; double x = 0, y = 0, reach = 0; std::vector<P3> roof; };
struct Front { const Known* house; double ax, ay, bx, by, length, base, top; bool blank; uint8_t bays; uint16_t line;
  struct Deep { float s0, s1, top, in; };      // a gateway or an arcade: from s0 to s1 along the front, up to top, the wall stands `in` metres behind it
  float in = .3f, cutA = 0, cutB = 0; std::vector<Deep> deep = {}; };   // in: how far behind the front the plain wall stands, so that it closes no loggia and no shop window; cutA, cutB: what it is shorter at its ends besides

class Town {
 public:
  Town(const cityin::City& C, int city) : c_(C) { t_.city = city ? citygen::City::Milan : citygen::City::Bucharest; const double k = 111320; t_.centre = city ? citygen::V2{(9.1900 - 9.2027) * k * std::cos(45.4518 * 3.14159265358979 / 180), (45.4642 - 45.4518) * k} : citygen::V2{(26.1025 - 26.0975) * k * std::cos(44.4466 * 3.14159265358979 / 180), (44.4355 - 44.4466) * k}; }
  // Single houses of which more is known than outline and storeys (data/houses_known.txt, made by make_known.py from map tags and named pages).
  void know(const std::string& file) {
    FILE* f = std::fopen(file.c_str(), "r"); if (!f) return; char line[256], town[16], style[16], basis[16]; long long id; Fact q;
    while (std::fgets(line, sizeof line, f)) if (line[0] != '#' && std::sscanf(line, "%15s %lld %d %d %15s %d %15s", town, &id, &q.year, &q.flags, style, &q.levels, basis) == 7 && (town[0] == 'm') == (t_.city == citygen::City::Milan)) {
      q.style = citygen::Style::Count; for (int s = int(citygen::Style::Mod); s < int(citygen::Style::Count); ++s) if (!std::strcmp(style, citygen::name(citygen::Style(s)))) q.style = citygen::Style(s); facts_[id] = q; }
    std::fclose(f);
  }
  // Fronts of single houses, counted and measured on photos (data/fronts/<city>.txt): number, family, storeys, set-back storeys, ground storey, storey height, wall colour, middles of the columns, rows from the ground up; "-" leaves a value to the rules.
  void plans(const std::string& file) {
    std::ifstream f(file); std::string l; while (std::getline(f, l)) { if (l.empty() || l[0] == '#') continue; std::istringstream s(l); std::string id, fam, lv, back, g, h, wall, at, rows; if (!(s >> id >> fam >> lv >> back >> g >> h >> wall >> at >> rows)) { std::printf("%s: line not understood: %s\n", file.c_str(), l.c_str()); continue; }
      citygen::FrontPlan p; const citygen::Fam k = citygen::famOf(fam.c_str()); if (k != citygen::Fam::Count) p.fam = k; if (lv != "-") p.storeys = std::stoi(lv); if (back != "-") p.back = std::stoi(back); if (g != "-") p.ground = std::stof(g); if (h != "-") p.storey = std::stof(h); if (wall != "-") p.wall = uint32_t(std::stoul(wall, nullptr, 16));
      const auto cut = [](const std::string& q, char c, const auto& to) { std::istringstream r(q); std::string e; while (std::getline(r, e, c)) if (!e.empty()) to(e); }; if (at != "-") cut(at, ',', [&](const std::string& e) { p.at.push_back(std::stof(e)); }); if (rows != "-") cut(rows, '/', [&](const std::string& e) { p.rows.push_back(e); }); if (!p.rows.empty() && p.storeys != int(p.rows.size())) { std::printf("%s: house %s has %d storeys but %zu rows, left out\n", file.c_str(), id.c_str(), p.storeys, p.rows.size()); continue; } t_.plans[std::stoll(id)] = p; }
  }
  static uint32_t number(const std::string& name) { uint32_t h = 2166136261u; for (const char c : name) h = (h ^ uint8_t(c)) * 16777619u; return h ? h : 1; }
  const citygen::Town& town() const { return t_; }
  void add(const cityin::House& h) {
    if (h.flags & 16) through_.insert(h.id);   // a street runs through or under it
    if (h.flags & 4 || h.p.size() < 3) return;   // a part of another building
    citygen::Building b; b.id = h.id; double a = 0; for (size_t i = 0; i < h.p.size(); ++i) { const auto p = h.p[i], q = h.p[(i + 1) % h.p.size()]; a += double(p.x) * q.y - double(q.x) * p.y; }
    for (const auto& p : h.p) { const citygen::V2 v{p.x / 100., p.y / 100.}; if (b.p.empty() || std::hypot(v.x - b.p.back().x, v.y - b.p.back().y) > .02) b.p.push_back(v); } if (a < 0) std::reverse(b.p.begin(), b.p.end()); if (std::abs(a) / 2e4 < 6 || b.p.size() < 3) { ++tiny_; return; }
    static const char* const kUse[] = {"yes", "apartments", "residential", "church", "garage", "industrial", "commercial"}; b.use = citygen::useOf(kUse[std::min<int>(h.kind, 6)]); b.levels = h.levels; if (!b.levels && h.height && (h.height != 70 || facts::book.empty())) { b.levels = citygen::levelsFromHeight(h.height / 10.); b.fromHeight = true; } if (h.flags & 2) ++mapped_; if (h.colour) colour_[h.id] = h.colour - 1; if (t_.city == citygen::City::Bucharest) { facts::House k; if (facts::apply(b, k)) { if (k.has & facts::NoHouse) return; if (k.has & facts::WallColour) colour_[h.id] = k.wallRgb(); if (k.has & facts::RoofColour) factRoof_[h.id] = k.roofRgb(); } }   // mapped and seen facts, before every rule
    if (const auto q = facts_.find(h.id); q != facts_.end()) { const Fact& k = q->second; b.year = k.year; b.heritage = k.flags & 1; b.historic = k.flags & 2; b.poor = k.flags & 4; b.risky = k.flags & 8; b.given = k.style; if (!b.levels && k.levels) b.levels = k.levels; ++known_; }
    if (!h.holes.empty()) { yards_[t_.b.size()] = &h; b.yard = true; }
    if (t_.city == citygen::City::Bucharest) { streets::House look; if (streets::dress(b, look)) { ++dressed_; if (look.roofKind()) roofPaint_[h.id] = streets::kRoof[std::min(2, look.roofKind())][std::min(5, look.roofColour())]; } }   // floors, family, colour, wear and shop front from the street profiles; mapped floors stay
    if (const auto q = t_.plans.find(b.id); q != t_.plans.end()) { if (q->second.storeys) { b.levels = q->second.storeys; b.fromHeight = false; } if (q->second.wall) { b.paint = q->second.wall; colour_[b.id] = b.paint; } }
    t_.b.push_back(std::move(b));
  }
  // The shops of the map (tools/citymap/shops.py). A point beside a house, on its step or in the arcade, goes to the nearest one within 9 m. And a house of
  // some size that stands among shops, three or more within 32 m of its walls, has shops too: that is a shopping street; the map never knows them all.
  void shops(const char* path) {
    std::ifstream f(path); std::vector<citygen::V2> at; for (citygen::V2 p; f >> p.x >> p.y;) at.push_back(p); if (at.empty()) return; constexpr double S = 64; const auto c = [](double v) { return int(std::floor(v / S)); };
    std::map<std::pair<int, int>, std::vector<size_t>> houses, near; struct Box { double x0, y0, x1, y1; }; std::vector<Box> box(t_.b.size()); std::vector<char> has(t_.b.size(), 0);
    for (size_t i = 0; i < t_.b.size(); ++i) { Box& o = box[i]; o = {1e9, 1e9, -1e9, -1e9}; for (auto& p : t_.b[i].p) { o.x0 = std::min(o.x0, p.x); o.y0 = std::min(o.y0, p.y); o.x1 = std::max(o.x1, p.x); o.y1 = std::max(o.y1, p.y); } for (int x = c(o.x0 - 9); x <= c(o.x1 + 9); ++x) for (int y = c(o.y0 - 9); y <= c(o.y1 + 9); ++y) houses[{x, y}].push_back(i); }
    const auto away = [&](const citygen::Building& b, citygen::V2 q) { bool in = false; double d = 1e9; for (size_t i = 0, j = b.p.size() - 1; i < b.p.size(); j = i++) { const auto u = b.p[j], v = b.p[i]; if ((u.y > q.y) != (v.y > q.y) && q.x < (v.x - u.x) * (q.y - u.y) / (v.y - u.y) + u.x) in = !in; const double dx = v.x - u.x, dy = v.y - u.y, l = dx * dx + dy * dy, t = l > 0 ? std::clamp(((q.x - u.x) * dx + (q.y - u.y) * dy) / l, 0., 1.) : 0; d = std::min(d, std::hypot(q.x - u.x - dx * t, q.y - u.y - dy * t)); } return in ? 0. : d; };
    const auto give = [&](size_t i) { if (has[i]) return; if (!t_.b[i].p.empty()) { double x = 0, y = 0; const auto& p = t_.b[i].p; for (size_t k = 0; k < p.size(); ++k) { const auto u = p[k], v = p[(k + 1) % p.size()]; const double l = std::hypot(v.x - u.x, v.y - u.y); if (l < 1) continue; x = (u.x + v.x) / 2 - (v.y - u.y) / l * .4; y = (u.y + v.y) / 2 + (v.x - u.x) / l * .4; if (away(t_.b[i], {x, y}) == 0) { t_.shops.push_back({x, y}); has[i] = 1; return; } } } };
    for (size_t s = 0; s < at.size(); ++s) { near[{c(at[s].x), c(at[s].y)}].push_back(s); const auto h = houses.find({c(at[s].x), c(at[s].y)}); if (h == houses.end()) continue; double best = 9; size_t to = size_t(-1); for (size_t i : h->second) if (const double d = away(t_.b[i], at[s]); d < best) { best = d; to = i; } if (to != size_t(-1)) give(to); }
    mappedShops_ = t_.shops.size(); std::vector<size_t> more; for (size_t i = 0; i < t_.b.size(); ++i) { const Box& o = box[i]; if (has[i] || (o.x1 - o.x0) * (o.y1 - o.y0) < 120) continue; int n = 0; for (int x = c(o.x0 - 32); x <= c(o.x1 + 32); ++x) for (int y = c(o.y0 - 32); y <= c(o.y1 + 32); ++y) if (const auto q = near.find({x, y}); q != near.end()) for (size_t s : q->second) n += at[s].x > o.x0 - 32 && at[s].x < o.x1 + 32 && at[s].y > o.y0 - 32 && at[s].y < o.y1 + 32 && away(t_.b[i], at[s]) < 32; if (n >= 3) more.push_back(i); }
    for (size_t i : more) give(i);
  }
  void prepare(int threads = 4) {
    if (t_.city == citygen::City::Bucharest) facts::finish(t_, inBook_, worked_, bookShops_);   // storeys worked out for the rest, shops
    static const int kRank[] = {0, 0, 1, 2, 3, 3, 3}; for (const auto& r : c_.roads) { if (r.cls > 6 || r.flags & cityin::Tunnel) continue; citygen::Road o; o.cls = kRank[r.cls]; if (r.name && !c_.strings[r.name].empty()) o.street = number(c_.strings[r.name]); o.width = std::max(1, r.lanes + r.lanesBack) * 3.1 + .6 + 2.1 * ((r.parkL > 1) + (r.parkR > 1)); for (uint32_t n : r.n) { const citygen::V2 v{c_.nodes[n].x / 100., c_.nodes[n].y / 100.}; if (o.p.empty() || std::hypot(v.x - o.p.back().x, v.y - o.p.back().y) > .02) o.p.push_back(v); } if (o.p.size() > 1) { if (r.name) streets::number(t_, o, c_.strings[r.name]); t_.roads.push_back(std::move(o)); } }
    citygen::analyse(t_); all_.resize(t_.b.size()); std::vector<citygen::Upright> upright;
    std::vector<Back> backs(t_.b.size()); { std::atomic<size_t> next{0}; std::vector<std::thread> crew; for (int t = 0; t < threads; ++t) crew.emplace_back([&] { std::vector<citygen::Piece> p; for (size_t i; (i = next.fetch_add(256)) < t_.b.size();) for (size_t q = i; q < std::min(i + 256, t_.b.size()); ++q) backs[q] = reach(t_.b[q], p); }); for (auto& t : crew) t.join(); }
    for (size_t i = 0; i < t_.b.size(); ++i) {
      const citygen::Building& b = t_.b[i]; const citygen::Body o = citygen::body(t_.city, b); Known& k = all_[i]; k.at = i; k.id = b.id; k.through = through_.count(b.id) != 0; { double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; for (auto& p : b.p) { x0 = std::min(x0, p.x); x1 = std::max(x1, p.x); y0 = std::min(y0, p.y); y1 = std::max(y1, p.y); } k.large = std::max(x1 - x0, y1 - y0) > 180; k.x = (x0 + x1) / 2; k.y = (y0 + y1) / 2; k.reach = std::hypot(x1 - x0, y1 - y0) / 2 + 5; if (k.large) long_.push_back(&k); } k.levels = o.levels; k.style = o.style; k.wear = o.wear; k.whoLevels = uint8_t(o.whoLevels); k.whoStyle = uint8_t(o.whoStyle); k.groundFloor = o.ground; k.eaves = citygen::height(t_.city, b); uint64_t s = uint64_t(b.id) * 0x9E3779B97F4A7C15ULL; k.seed = uint8_t(s >> 56);
      uint32_t w = o.wall ? o.wall : 0x9A958A; if (const auto c = colour_.find(b.id); c != colour_.end()) w = c->second; k.r = uint8_t(w >> 16); k.g = uint8_t(w >> 8); k.b = uint8_t(w); k.inSkyline = k.eaves > 8.5 || b.area > 350; ++styles_[o.style];
      citygen::Roof r; citygen::roof(t_.city, b, r); P3 tri[3]; for (size_t q = 0; q + 2 < r.i.size(); q += 3) for (size_t e = 0; e < 3; ++e) { const size_t v = r.i[q + e] * 3; tri[e] = {r.v[v], r.v[v + 1], r.v[v + 2]}; if (e == 2) split(k.roof, tri[0], tri[1], tri[2]); }
      if (k.through && k.eaves < 5.2 && b.area > 150) { const double up = 5.5 - k.eaves; k.eaves += up; for (P3& v : k.roof) v.z += up; }   // a canopy over a road (toll station, petrol station): cars have to fit under it
      if (const auto y = yards_.find(i); y != yards_.end()) {   // courtyards: the rules know only the outline, so the roof becomes flat with openings, and the yard gets walls
        std::vector<std::vector<ear::Pt>> rings(1); for (const auto& p : b.p) rings[0].push_back({std::llround(p.x * 100), std::llround(p.y * 100)});
        for (const auto& g : y->second->holes) { std::vector<ear::Pt> p; for (const auto& q : g) if (p.empty() || p.back().x != q.x || p.back().y != q.y) p.push_back({q.x, q.y}); while (p.size() > 1 && p.back().x == p.front().x && p.back().y == p.front().y) p.pop_back(); if (p.size() < 3) continue; double a = 0; for (size_t q = 0; q < p.size(); ++q) a += double(p[q].x) * p[(q + 1) % p.size()].y - double(p[(q + 1) % p.size()].x) * p[q].y; if (a > 0) std::reverse(p.begin(), p.end()); rings.push_back(p);
          for (size_t q = 0; q < p.size(); ++q) { const auto u = p[q], v = p[(q + 1) % p.size()]; const double ax = u.x / 100., ay = u.y / 100., bx = v.x / 100., by = v.y / 100., L = std::hypot(bx - ax, by - ay); if (L < .3 || L > 180) continue; fronts_.push_back({&k, ax, ay, bx, by, L, 0, k.eaves + .25, L < 2.2, uint8_t(std::clamp(int(std::lround(L / std::max(1.5f, o.bay))), 1, 255)), 999}); ++k.walls; } }
        std::vector<ear::Pt> flat; for (auto& g : rings) flat.insert(flat.end(), g.begin(), g.end()); ear::Cutter ears; const auto cut = ears.cut(rings); k.roof.clear(); for (size_t q = 0; q + 2 < cut.size(); q += 3) { const auto c = [&](size_t e) { const auto p = flat[cut[q + e]]; return P3{p.x / 100., p.y / 100., k.eaves}; }; split(k.roof, c(0), c(1), c(2)); }
        r.kind.assign(1, 0);
      }
      static const uint8_t kLook[3][4] = {{19, 20, 22, 29}, {16, 17, 18, 27}, {19, 21, 25, 26}}, kRgb[3][3] = {{100, 98, 94}, {122, 68, 50}, {84, 84, 86}}; const int kind = r.kind.empty() ? 0 : r.kind[0]; k.roofLook = kLook[kind][k.seed & 3]; k.roofR = kRgb[kind][0]; k.roofG = kRgb[kind][1]; k.roofB = kRgb[kind][2]; if (const auto c = factRoof_.find(b.id); c != factRoof_.end()) { k.roofR = uint8_t(c->second >> 16); k.roofG = uint8_t(c->second >> 8); k.roofB = uint8_t(c->second); }   // the mapped roof colour
       if (const auto c = roofPaint_.find(b.id); kind && c != roofPaint_.end()) { k.roofR = uint8_t(c->second >> 16); k.roofG = uint8_t(c->second >> 8); k.roofB = uint8_t(c->second); }
      upright.clear(); citygen::walls(t_.city, b, upright); const Back& back = backs[i];
      for (const citygen::Upright& w_ : upright) {   // a line of the rules is one straight front; set-back storeys and round corners are fronts of their own
        const citygen::V2 a = w_.a, z = w_.b; const double L = std::hypot(z.x - a.x, z.y - a.y), base = w_.base, top = w_.top + (w_.top >= k.eaves - .01 ? .25 : 0); const bool blank = w_.blank; const uint16_t q = w_.line; const int bays = std::clamp(int(std::lround(L / std::max(1.5f, o.bay))), 1, 255);
        for (int n = int(std::ceil(L / 180)), s = 0; s < n; ++s) { const double t0 = double(s) / n, t1 = double(s + 1) / n; fronts_.push_back({&k, a.x + (z.x - a.x) * t0, a.y + (z.y - a.y) * t0, a.x + (z.x - a.x) * t1, a.y + (z.y - a.y) * t1, L / n, base, top, blank, uint8_t(std::max(1, bays / n)), q}); if (q < back.line.size() && b.f[q].arc <= 0 && b.f[q].kind != citygen::Side::Party) behind(b, back, q, L / n * s, fronts_.back()); } ++k.walls;
      }
    }
  }
  void assign(double tile) {
    const auto cell = [&](double v) { return int(std::floor(v / tile)); }; for (const Front& f : fronts_) byFront_[{cell((f.ax + f.bx) / 2), cell((f.ay + f.by) / 2)}].push_back(&f); for (const Known& k : all_) for (uint32_t q = 0; q < k.roof.size(); q += 3) byTri_[{cell((k.roof[q].x + k.roof[q + 1].x + k.roof[q + 2].x) / 3), cell((k.roof[q].y + k.roof[q + 1].y + k.roof[q + 2].y) / 3)}].push_back({&k, q}); for (const Known& k : all_) if (!k.roof.empty()) { double x = 0, y = 0; for (auto& p : k.roof) { x += p.x; y += p.y; } byRoof_[{cell(x / double(k.roof.size())), cell(y / double(k.roof.size()))}].push_back(&k); }
  }
  void each(const auto& f) const { for (const Known& k : all_) f(k); }
  const std::vector<const Front*>& fronts(int x, int y) const { const auto i = byFront_.find({x, y}); return i == byFront_.end() ? noFront_ : i->second; }
  // Houses so long that their pieces belong to several tiles.
  const std::vector<const Known*>& longOnes() const { return long_; }
  const std::vector<const Known*>& roofs(int x, int y) const { const auto i = byRoof_.find({x, y}); return i == byRoof_.end() ? noRoof_ : i->second; }
  const std::vector<std::pair<const Known*, uint32_t>>& triangles(int x, int y) const { const auto i = byTri_.find({x, y}); return i == byTri_.end() ? noTri_ : i->second; }
  const citygen::Building& building(const Known& k) const { return t_.b[k.at]; }
  void pieces(const Known& k, std::vector<citygen::Piece>& out) const {
    const size_t from = out.size(); citygen::pieces(t_.city, t_.b[k.at], out); const auto y = yards_.find(k.at); if (y == yards_.end()) return;
    // A house round a yard has a flat roof here: nothing may hang in the air over the yard, and what stands on the roof stands on that roof.
    using P = citygen::Part; const auto gone = [&](citygen::Piece& p) {
      if (p.part == P::x_dormer || p.part == P::x_skylight || p.part == P::ecl_dor || p.part == P::bu_sky) return true;
      if (p.part != P::x_chimney && p.part != P::x_aerial && p.part != P::x_vent && p.part != P::x_hut && p.part != P::bu_chim && p.part != P::bu_aer && p.part != P::bu_vent && p.part != P::bu_hut) return false;
      p.z = k.eaves - .05; const double room = p.part == P::x_hut || p.part == P::bu_hut ? 2.6 : .8;
      for (const auto& g : y->second->holes) { bool in = false; for (size_t i = 0, j = g.size() - 1; i < g.size(); j = i++) { const double ax = g[i].x / 100., ay = g[i].y / 100., bx = g[j].x / 100., by = g[j].y / 100.; if ((ay > p.y) != (by > p.y) && p.x < (bx - ax) * (p.y - ay) / (by - ay) + ax) in = !in; const double dx = bx - ax, dy = by - ay, t = std::clamp(((p.x - ax) * dx + (p.y - ay) * dy) / std::max(1e-6, dx * dx + dy * dy), 0., 1.); if (std::hypot(p.x - ax - dx * t, p.y - ay - dy * t) < room) return true; } if (in) return true; }
      return false; };
    out.erase(std::remove_if(out.begin() + long(from), out.end(), gone), out.end());
  }
  std::string report() const { char b[400]; size_t sky = 0; for (auto& k : all_) sky += k.inSkyline; std::snprintf(b, sizeof b, "buildings %zu (%zu with mapped storeys, %zu too small to draw, %zu in the skyline, %zu with a year, listing or style of their own); by style:", all_.size(), mapped_, tiny_, sky, known_); std::string s = b; if (!t_.shops.empty()) { size_t n = 0; for (auto& q : t_.b) n += q.shops > 0; s += " (shops: " + std::to_string(mappedShops_) + " houses on the map, " + std::to_string(n) + " with their neighbours);"; } if (dressed_) s += " (" + std::to_string(dressed_) + " from the street profiles)"; if (inBook_) s += " (" + std::to_string(inBook_) + " in the fact table, " + std::to_string(worked_) + " with storeys worked out there, " + std::to_string(bookShops_) + " shops from it)"; for (auto [k, n] : styles_) { std::snprintf(b, sizeof b, " %d:%d", k, n); s += b; } return s; }
 private:
  // How far the parts of a house reach back behind each of its fronts (recess.inl, measured on the kits), and where a gateway or an arcade reaches further than a loggia.
  struct Back { std::vector<float> line; std::vector<std::pair<uint16_t, Front::Deep>> deep; };
  static float recess(citygen::Part part, int kind) { using P = citygen::Part; struct R { P part; int kind; float in; }; static const auto all = [] { static const R k[] = {
#include "recess.inl"
    }; std::vector<std::array<float, 16>> m; m.resize(size_t(P::Count)); for (auto& a : m) a.fill(0); for (const R& r : k) if (r.kind < 16) m[size_t(r.part)][size_t(r.kind)] = r.in; return m; }(); return all[size_t(part)][size_t(kind & 15)]; }
  Back reach(const citygen::Building& b, std::vector<citygen::Piece>& p) const {
    p.clear(); citygen::pieces(t_.city, b, p); Back o; o.line.assign(b.f.size(), .3f);
    for (const auto& q : p) { const float in = recess(q.part, q.variant); if (in <= 0 || q.line >= b.f.size() || b.f[q.line].seg.empty()) continue; if (in < 1.8f) { o.line[q.line] = std::max(o.line[q.line], in + .04f); continue; }
      const citygen::V2 a = b.e[size_t(b.f[q.line].seg.front())].a, z = b.e[size_t(b.f[q.line].seg.back())].b; const double L = std::hypot(z.x - a.x, z.y - a.y); if (L < 1) continue; const citygen::PartInfo& w = citygen::info(q.part); const double s = ((q.x - a.x) * (z.x - a.x) + (q.y - a.y) * (z.y - a.y)) / L, half = w.w * q.scaleU / 2; o.deep.push_back({q.line, {float(std::max(0., s - half)), float(std::min(L, s + half)), float(q.z + w.h * q.scaleZ), in + .04f}}); }
    std::sort(o.deep.begin(), o.deep.end(), [](auto& x, auto& y) { return std::pair(x.first, x.second.s0) < std::pair(y.first, y.second.s0); }); std::vector<std::pair<uint16_t, Front::Deep>> one; for (auto& d : o.deep) if (!one.empty() && one.back().first == d.first && d.second.s0 < one.back().second.s1 + .1f && std::abs(d.second.top - one.back().second.top) < .1f) { one.back().second.s1 = std::max(one.back().second.s1, d.second.s1); one.back().second.in = std::max(one.back().second.in, d.second.in); } else one.push_back(d); o.deep = one; return o;
  }
  void behind(const citygen::Building& b, const Back& k, size_t line, double from, Front& f) const {
    const size_t m = b.f.size(); f.in = k.line[line]; const auto cut = [&](size_t a, size_t c, size_t other) { const auto &u = b.f[a].u, &v = b.f[c].u; return b.f[other].kind != citygen::Side::Party && b.f[other].arc <= 0 && u.x * v.y - u.y * v.x > .5 ? k.line[other] - .3f : 0.f; };      // round a corner the walls of both sides meet behind both
    f.cutA = cut((line + m - 1) % m, line, (line + m - 1) % m); f.cutB = cut(line, (line + 1) % m, (line + 1) % m); for (const auto& [l, d] : k.deep) if (l == line && d.s1 - from > .3 && d.s0 - from < f.length - .3 && f.base < .1) f.deep.push_back({float(std::max(0., d.s0 - from)), float(std::min(f.length, d.s1 - from)), d.top, d.in});
  }
  size_t inBook_ = 0, worked_ = 0, bookShops_ = 0; std::map<int64_t, uint32_t> factRoof_;
  size_t dressed_ = 0; std::map<int64_t, uint32_t> roofPaint_;
  struct Fact { int year = 0, flags = 0, levels = 0; citygen::Style style = citygen::Style::Count; }; std::map<int64_t, Fact> facts_; size_t known_ = 0;
  // No triangle may reach further from its tile than the file can say.
  static void split(std::vector<P3>& to, P3 a, P3 b, P3 c) { const auto d = [](P3 p, P3 q) { return std::hypot(p.x - q.x, p.y - q.y); }; const double ab = d(a, b), bc = d(b, c), ca = d(c, a); if (std::max({ab, bc, ca}) < 40) { to.insert(to.end(), {a, b, c}); return; } if (bc >= ab && bc >= ca) { std::swap(a, b); std::swap(b, c); } else if (ca >= ab) { std::swap(a, c); std::swap(b, c); } const P3 m{(a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2}; split(to, a, m, c); split(to, m, b, c); }
  size_t mappedShops_ = 0; std::map<size_t, const cityin::House*> yards_; std::set<int64_t> through_; std::vector<const Known*> long_; const cityin::City& c_; citygen::Town t_; std::vector<Known> all_; std::vector<Front> fronts_; std::map<std::pair<int, int>, std::vector<const Front*>> byFront_; std::map<std::pair<int, int>, std::vector<const Known*>> byRoof_; std::vector<const Front*> noFront_; std::map<std::pair<int, int>, std::vector<std::pair<const Known*, uint32_t>>> byTri_; std::vector<std::pair<const Known*, uint32_t>> noTri_; std::vector<const Known*> noRoof_; std::map<int64_t, uint32_t> colour_; std::map<int, int> styles_; size_t mapped_ = 0, tiny_ = 0;
};
}  // namespace houses
