// Reads <city>.city, the packed map ("CTY1"). Same bytes as pack.h of the map part; kinds it does not know are skipped. See FORMAT.md.
#pragma once
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <map>
#include <string>
#include <string_view>
#include <vector>
#include <zlib.h>

namespace cityin {
struct P2 { int32_t x = 0, y = 0; };
struct Road { int64_t id = 0; uint32_t name = 0, turn = 0, turnBack = 0; uint8_t cls = 0, lanes = 0, lanesBack = 0, bus = 0, busBack = 0, surface = 0, limit = 50, parkL = 0, parkR = 0; int8_t layer = 0; uint8_t clearance = 0; uint16_t flags = 0, width = 0; uint8_t from = 0; std::vector<uint32_t> n; };
enum Flag : uint16_t { OneWay = 1, NoPaint = 2, Bridge = 4, Tunnel = 8, Ring = 16, Private = 32, Covered = 64, BusAgainst = 128, TramIn = 256 };
struct Mark { uint32_t node = 0; uint8_t kind = 0, detail = 0; };
struct Rail { int64_t id = 0; uint8_t oneWay = 0; std::vector<uint32_t> n; };
struct House { int64_t id = 0; uint16_t height = 0; uint8_t levels = 0, kind = 0, roof = 0, flags = 0; uint32_t name = 0, colour = 0; std::vector<P2> p; std::vector<std::vector<P2>> holes; };
struct Tile { std::vector<House> houses; std::vector<P2> trees; std::vector<std::vector<P2>> green, walls; };
struct Strip { uint8_t kind, dir, width, arrow, line, who; };
struct Cross { int32_t shift = 0; std::vector<Strip> strips; uint8_t walkL = 255, walkR = 255; };
struct Item { uint8_t kind = 0; uint32_t road = 0; P2 p; double h = 0; uint32_t width = 0; uint8_t who = 0, extra = 0; };
struct Area { uint8_t kind = 0; std::vector<P2> p; std::vector<std::vector<P2>> holes; };
struct City { std::map<uint32_t, std::vector<P2>> course; std::map<std::pair<int, int>, std::vector<Area>> areas, lines;  std::vector<std::string> strings; std::vector<P2> nodes; std::vector<Road> roads; std::vector<Mark> marks; std::vector<Rail> rails; std::vector<Cross> cross; std::vector<int32_t> z; std::vector<Item> items; std::map<std::pair<int, int>, Tile> tiles; };

struct R {
  const uint8_t *p, *e; bool bad = false; int32_t x = 0, y = 0;
  explicit R(std::string_view s) : p(reinterpret_cast<const uint8_t*>(s.data())), e(p + s.size()) {}
  uint8_t b() { if (p >= e) { bad = true; return 0; } return *p++; }
  uint64_t u() { uint64_t v = 0; for (int s = 0; s < 64; s += 7) { if (p >= e) { bad = true; return 0; } const uint8_t c = *p++; v |= uint64_t(c & 127) << s; if (!(c & 128)) return v; } bad = true; return 0; }
  int64_t i() { const uint64_t v = u(); return int64_t(v >> 1) ^ -int64_t(v & 1); }
  size_t count() { const uint64_t n = u(); if (n > uint64_t(e - p)) { bad = true; return 0; } return n; }
  std::string text() { const size_t n = count(); std::string s(reinterpret_cast<const char*>(p), n); p += n; return s; }
  P2 pt() { x += int32_t(i()); y += int32_t(i()); return {x, y}; }
  std::vector<P2> line() { std::vector<P2> v(count()); for (auto& q : v) q = pt(); return v; }
};
struct Section { uint32_t kind; int32_t tx, ty; uint32_t packed, raw, sum; };
inline House house(R& r, int64_t& id) { House h; h.id = id += r.i(); h.height = uint16_t(r.u()); h.levels = r.b(); h.kind = r.b(); h.roof = r.b(); h.flags = r.b(); h.name = uint32_t(r.u()); h.colour = uint32_t(r.u()); h.p = r.line(); return h; }
inline bool load(const char* path, City& C, std::string& why) {
  std::ifstream in(path, std::ios::binary); std::string f((std::istreambuf_iterator<char>(in)), {}); if (f.size() < 8 || f.compare(0, 4, "CTY1")) { why = "not a packed map"; return false; }
  uint32_t n; std::memcpy(&n, f.data() + 4, 4); size_t at = 8 + size_t(n) * sizeof(Section); if (at > f.size()) { why = "cut short"; return false; }
  for (uint32_t k = 0; k < n; ++k) {
    Section s; std::memcpy(&s, f.data() + 8 + k * sizeof(Section), sizeof s); if (s.packed > f.size() - at || s.raw > (512u << 20)) { why = "cut short"; return false; }
    std::string raw(s.raw, 0); uLongf got = s.raw; if (uncompress(reinterpret_cast<Bytef*>(raw.data()), &got, reinterpret_cast<const Bytef*>(f.data() + at), s.packed) != Z_OK || got != s.raw) { why = "damaged"; return false; } at += s.packed; R r(raw); int64_t id = 0, a = 0;
    if (s.kind == 1) { C.strings.resize(r.count()); for (auto& t : C.strings) t = r.text(); }
    else if (s.kind == 2) {
      C.nodes = r.line(); C.roads.resize(r.count());
      for (auto& o : C.roads) { o.id = id += r.i(); o.name = uint32_t(r.u()); o.turn = uint32_t(r.u()); o.turnBack = uint32_t(r.u()); o.cls = r.b(); uint8_t l = r.b(); o.lanes = l >> 4; o.lanesBack = l & 15; o.bus = r.b(); o.busBack = r.b(); o.surface = r.b(); o.limit = r.b(); l = r.b(); o.parkL = l >> 4; o.parkR = l & 15; o.layer = int8_t(r.b()); o.clearance = r.b(); o.flags = uint16_t(r.u()); o.width = uint16_t(r.u()); o.from = r.b(); o.n.resize(r.count()); for (auto& q : o.n) { q = uint32_t(a += r.i()); if (q >= C.nodes.size()) { why = "damaged"; return false; } } }
      a = 0; C.marks.resize(r.count()); for (auto& m : C.marks) { m.node = uint32_t(a += r.i()); m.kind = r.b(); m.detail = r.b(); } for (size_t q = r.count(); q--;) { r.u(); r.u(); r.u(); r.b(); }
      id = 0; C.rails.resize(r.count()); for (auto& o : C.rails) { o.id = id += r.i(); o.oneWay = r.b(); o.n.resize(r.count()); for (auto& q : o.n) q = uint32_t(a += r.i()); }
    } else if (s.kind == 3) { r.x = s.tx * 25600; r.y = s.ty * 25600; Tile& T = C.tiles[{s.tx, s.ty}]; for (size_t q = r.count(); q--;) T.houses.push_back(house(r, id)); T.trees = r.line(); T.green.resize(r.count()); for (auto& g : T.green) g = r.line(); T.walls.resize(r.count()); for (auto& g : T.walls) g = r.line(); }
    else if (s.kind == 4) { C.cross.resize(r.count()); for (auto& c : C.cross) { c.shift = int32_t(r.i()); c.strips.resize(r.b()); for (auto& t : c.strips) { const uint8_t k1 = r.b(); t.kind = k1 & 15; t.dir = k1 >> 4; t.width = r.b(); t.arrow = r.b(); t.line = r.b(); t.who = r.b(); } c.walkL = r.b(); c.walkR = r.b(); } }
    else if (s.kind == 5) { C.z.resize(r.count()); for (auto& z : C.z) z = int32_t(r.i()); }
    else if (s.kind == 6) { C.items.resize(r.count()); for (auto& t : C.items) { t.kind = r.b(); t.road = uint32_t(r.u()); t.p = r.pt(); t.h = double(r.i()) / 10000; t.width = uint32_t(r.u()); t.who = r.b(); t.extra = r.b(); } }
    else if (s.kind == 7) { r.x = s.tx * 25600; r.y = s.ty * 25600; Tile& T = C.tiles[{s.tx, s.ty}]; for (size_t q = r.count(); q--;) { House h = house(r, id); h.holes.resize(r.count()); for (auto& g : h.holes) g = r.line(); T.houses.push_back(std::move(h)); } }
    else if (s.kind == 9) { r.x = s.tx * 25600; r.y = s.ty * 25600; auto& to = C.areas[{s.tx, s.ty}]; for (size_t q = r.count(); q--;) { Area t; t.kind = r.b(); t.p = r.line(); t.holes.resize(r.count()); for (auto& g : t.holes) g = r.line(); if (t.kind < 100 && t.p.size() > 2) to.push_back(std::move(t)); else if (t.kind >= 100 && t.p.size() > 1) C.lines[{s.tx, s.ty}].push_back(std::move(t)); } }
    else if (s.kind == 10) { for (size_t q = r.count(); q--;) { const auto k = uint32_t(r.u()); if (k >= C.roads.size()) { r.bad = true; break; } auto& p = C.course[k]; p.resize(C.roads[k].n.size()); for (auto& v : p) v = r.pt(); } }
    if (r.bad) { why = "damaged section"; return false; }
  }
  if (!C.cross.empty() && C.cross.size() != C.roads.size()) { why = "cross-sections do not match the roads"; return false; }
  if (!C.z.empty() && C.z.size() != C.nodes.size()) { why = "heights do not match the points"; return false; }
  return true;
}
}  // namespace cityin
