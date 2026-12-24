// Puts up the posts that tools/citymap/signs_plan.h asks for (section 13 of <city>.city): each on the free spot nearest to where it belongs, clear of the
// carriageway as it is really drawn, of houses, trees, rails and other posts. A post without such a spot is left out and counted. Included by make_tiles.cpp.
#pragma once
#include "citystream/Signs.h"

namespace roadsigns {
struct Plate { uint8_t kind, value, who; };
struct Post { uint32_t road; uint8_t side, square; double edge, h; V at; std::vector<Plate> plates; };
struct Plan { std::vector<Post> posts; std::unordered_map<int64_t, std::vector<uint32_t>> cell; bool italy = false; std::atomic<size_t> up{0}, plates{0}; std::unordered_map<int64_t, std::vector<V>> lights; std::mutex lock; std::map<std::string, size_t> lost; };
inline Plan plan;

inline bool load(const char* path, const City& C, bool italy) {
  for (auto& t : C.items) if (t.kind == 4) { const V p = m(t.p); for (int x = -1; x < 2; ++x) for (int y = -1; y < 2; ++y) plan.lights[cellOf(int(std::floor(p.x / kTile)) + x, int(std::floor(p.y / kTile)) + y)].push_back(p); }   // posts of traffic lights
  std::ifstream in(path, std::ios::binary); std::string f((std::istreambuf_iterator<char>(in)), {}); uint32_t n; if (f.size() < 8) return false; std::memcpy(&n, f.data() + 4, 4); size_t at = 8 + size_t(n) * sizeof(cityin::Section); plan.italy = italy;
  for (uint32_t k = 0; k < n; ++k) {
    cityin::Section s; std::memcpy(&s, f.data() + 8 + k * sizeof s, sizeof s); const size_t here = at; at += s.packed; if (s.kind != 13) continue;
    std::string raw(s.raw, 0); uLongf got = s.raw; if (uncompress(reinterpret_cast<Bytef*>(raw.data()), &got, reinterpret_cast<const Bytef*>(f.data() + here), s.packed) != Z_OK) return false;
    cityin::R r(raw); int64_t road = 0; const size_t many = r.count(); plan.posts.reserve(many);
    for (size_t i = 0; i < many && !r.bad; ++i) { Post p; road += r.i(); p.road = uint32_t(road); r.u(); r.u(); p.side = uint8_t(r.u()); p.edge = double(r.u()) / 100; p.at = m(r.pt()); p.h = double(r.i()) / 10000; p.square = uint8_t(r.u()); p.plates.resize(r.count()); for (auto& t : p.plates) { t.kind = uint8_t(r.u()); t.value = uint8_t(r.u()); t.who = uint8_t(r.u()); } plan.posts.push_back(std::move(p)); }
    if (r.bad) return false;
  }
  for (uint32_t i = 0; i < plan.posts.size(); ++i) { const Post& q = plan.posts[i]; const V p = q.at + V{std::sin(q.h), -std::cos(q.h)} * ((q.side == 1 ? -1 : 1) * (q.edge + .75)); plan.cell[cellOf(int(std::floor(p.x / kTile)), int(std::floor(p.y / kTile)))].push_back(i); }
  return true;
}

// Another carriageway at this height, with `more` metres around it.
inline bool onCarriageway(const Net& N, V p, double z, double more) {
  const auto c = N.cell.find(cellOf(int(std::floor(p.x / kTile)), int(std::floor(p.y / kTile)))); if (c == N.cell.end()) return false;
  for (uint32_t id : c->second) { const Way& w = N.ways[id]; for (size_t k = 1; k < w.p.size(); ++k) { const V a = w.p[k - 1], d = w.p[k] - a, q = p - a; const double l = len(d), s = std::clamp((q.x * d.x + q.y * d.y) / l, 0., l); if (len(q - d * (s / l)) > w.w / 2 + std::abs(w.shift) + more) continue; if (std::abs(w.z[k - 1] + (w.z[k] - w.z[k - 1]) * std::clamp(s / l, 0., 1.) - z) < 2.5) return true; } }
  return false;
}
inline bool nearSign(const Out& o, int tx, int ty, V p, double r) { for (auto& s : o.signs) if (!s.kind && std::hypot(s.x / 100. + (tx + .5) * kTile - p.x, s.y / 100. + (ty + .5) * kTile - p.y) < r) return true; return false; }

inline void stand(Out& o, const City& C, const Net& N, int tx, int ty, const Place& place, const Paths64& cut, const auto& onRoad) {
  const auto mine = plan.cell.find(cellOf(tx, ty)); if (mine == plan.cell.end()) return;
  struct Stood { V p; double h; }; std::vector<Stood> have; std::vector<V> trees; std::vector<const cityin::House*> houses; std::map<std::string, size_t> lost;
  for (int dx = -1; dx < 2; ++dx) for (int dy = -1; dy < 2; ++dy) if (const auto t = C.tiles.find({tx + dx, ty + dy}); t != C.tiles.end()) { for (auto& q : t->second.trees) trees.push_back(m(q)); for (auto& h : t->second.houses) if (!(h.flags & 4)) houses.push_back(&h); }
  if (const auto l = plan.lights.find(cellOf(tx, ty)); l != plan.lights.end()) trees.insert(trees.end(), l->second.begin(), l->second.end());
  const auto inHouse = [&](V p) { for (const auto* h : houses) if (std::abs(h->p[0].x / 100. - p.x) < 200 && std::abs(h->p[0].y / 100. - p.y) < 200 && within(h->p, p.x * 100, p.y * 100)) return true; return false; };
  const auto rail = [&](V p) { const auto r = N.railsAt.find(cellOf(int(std::floor(p.x / kTile)), int(std::floor(p.y / kTile)))); if (r == N.railsAt.end()) return false; for (auto& [a, b] : r->second) { const V d = b.first - a.first, q = p - a.first; const double l2 = std::max(1e-6, d.x * d.x + d.y * d.y), t = std::clamp((q.x * d.x + q.y * d.y) / l2, 0., 1.); if (len(q - d * t) < 1.5) return true; } return false; };
  // the most urgent first: they get the best places
  std::vector<uint32_t> order = mine->second; const auto rank = [&](uint32_t i) { const uint8_t k = plan.posts[i].plates[0].kind; return k <= 2 ? 0 : k == 5 ? plan.posts[i].plates[0].value ? 6 : 1 : k >= 13 && k <= 21 ? 2 : k == 12 ? 3 : 4; }; std::stable_sort(order.begin(), order.end(), [&](uint32_t a, uint32_t b) { return rank(a) < rank(b); });
  for (uint32_t i : order) {
    const Post& p = plan.posts[i]; const uint8_t k = p.plates[0].kind; if (p.square) continue; bool crossing = false; for (auto& t : p.plates) crossing |= t.kind == 12;
    const V u{std::cos(p.h), std::sin(p.h)}, r{u.y, -u.x}; const int32_t wi = p.road < N.way.size() ? N.way[p.road] : -1; if (wi < 0) { ++lost["its road is not drawn"]; continue; } const Way& w = N.ways[size_t(wi)];
    double z = 0; { double best = 1e9; for (size_t q = 1; q < w.p.size(); ++q) { const V a = w.p[q - 1], d = w.p[q] - a, g = p.at - a; const double l = len(d), s = std::clamp((g.x * d.x + g.y * d.y) / l, 0., l), e = len(g - d * (s / l)); if (e < best) { best = e; z = w.z[q - 1] + (w.z[q] - w.z[q - 1]) * s / l; } } } const bool high = std::abs(z) > .05;
    // how far along: before the junction rather than in it. Metres against or with the driver who reads it
    double back = 9, on = 9; if (k <= 2) { back = 9; on = 2; } else if (crossing) { back = 8; on = 1.5; } else if (k == 5) { back = 1; on = 9; } else if (k >= 13 && k <= 21) { back = 12; on = 1; } else if (k == 3 || k == 4 || k == 9 || k == 11) { back = 12; on = 5; } else { back = 2; on = 16; }
    double least = 1e9; V spot{}; std::string why = "no room: carriageway"; const double walk = std::min(w.walkL, w.walkR);
    for (int turn = 0; turn < (p.side == 2 || w.r->flags & cityin::OneWay ? 2 : 1); ++turn)   // on a one-way street the left kerb is one's own too
      { const double sgn = (p.side == 1) != (turn == 1) ? -1 : 1;
      for (double a = -back; a <= on; a += .5) for (double out = high ? std::clamp(walk - .1, .2, .75) : .75; out <= (high ? .76 : 4.3); out += high ? 9 : .25) {
        const double cost = std::abs(a) * .5 + (out - .75) * 1.1 + (turn ? 6 : 0); if (cost >= least) continue; const V q = p.at + u * a + r * (sgn * (p.edge + out));
        if (std::abs(q.x - (tx + .5) * kTile) > kTile / 2 - .6 || std::abs(q.y - (ty + .5) * kTile) > kTile / 2 - .6) continue;   // every tile looks after its own ground, so nobody has to know the neighbour's posts
        const V around[] = {{0, 0}, r * .42, r * -.42, u * .3, u * -.3}; bool bad = false;
        for (V d : around) bad = bad || (high ? false : onRoad(q + d)); if (bad || onCarriageway(N, q, z, high ? .05 : .3)) continue;
        for (V d : around) bad = bad || inHouse(q + d); if (bad) { why = "no room: a house"; continue; }
        if (!high && rail(q)) { why = "no room: tram rails"; continue; }
        for (V t : trees) if (len(t - q) < 1.1) { bad = true; break; } if (bad) { why = "no room: a tree or a traffic light"; continue; }
        for (auto& s : have) { const V d = s.p - q; const double far = len(d); if (far < 1.1 || (far < 3 && std::cos(s.h - p.h) > .5 && std::abs(d.x * r.x + d.y * r.y) < .8)) { bad = true; break; } } if (bad) { why = "no room: another post"; continue; }
        for (auto& g : place.outline) bad = bad || Clipper2Lib::PointInPolygon(pt(q), g) != Clipper2Lib::PointInPolygonResult::IsOutside; if (bad) { why = "at the edge of the hand-made ground"; continue; }
        if (!high) for (auto& g : cut) bad = bad || Clipper2Lib::PointInPolygon(pt(q), g) != Clipper2Lib::PointInPolygonResult::IsOutside; if (bad) { why = "over an underpass"; continue; }
        least = cost; spot = q; } }
    if (least > 1e8) { ++lost[why + " (" + std::to_string(k) + (k == 5 && p.plates[0].value ? ", the second one)" : ")")]; continue; }
    double turned = p.h; { double best = 1e9; for (size_t q = 1; q < w.p.size(); ++q) { const V a = w.p[q - 1], d = w.p[q] - a, g = spot - a; const double l = len(d), s = std::clamp((g.x * d.x + g.y * d.y) / l, 0., l), e = len(g - d * (s / l)); if (e < best) { best = e; turned = std::atan2(d.y, d.x); } } if (std::cos(turned - p.h) < 0) turned += kPi; if (std::cos(turned - p.h) < .5) turned = p.h; }   // where the road bends the sign looks along it at its own place
    std::vector<citystream::Sign> up; double top = plan.italy ? 2.2 : 2.1; const auto cm = [](double v) { return int16_t(std::lround(v * 100)); }; const uint16_t face = uint16_t(int64_t(std::llround((turned + kPi) / (2 * kPi) * 65536)) & 65535); const int16_t x = cm(spot.x - (tx + .5) * kTile), y = cm(spot.y - (ty + .5) * kTile), base = cm(z + .12); bool all = true;
    for (size_t q = p.plates.size(); q--;) { const Plate& t = p.plates[q]; const auto L = citystream::signLook(t.kind, t.value, plan.italy); if (L.cell == 255) { ++lost["there is no such sign"]; all = false; continue; } up.push_back({x, y, base, face, uint16_t(cm(top + L.high / 2)), t.kind, t.value, i}); top += L.high + .03; }
    if (up.empty()) continue; (void)all; o.signs.push_back({x, y, base, face, uint16_t(cm(top)), 0, 0, i}); o.signs.insert(o.signs.end(), up.begin(), up.end()); have.push_back({spot, p.h}); ++plan.up; plan.plates += up.size();
  }
  const std::lock_guard<std::mutex> hold(plan.lock); for (auto& [t, n] : lost) plan.lost[t] += n;
}
inline void report() { std::printf("signs: %zu posts with %zu plates of %zu planned\n", plan.up.load(), plan.plates.load(), plan.posts.size()); for (auto& [w, n] : plan.lost) std::printf("  left out, %s: %zu\n", w.c_str(), n); }
}  // namespace roadsigns
