// The compact city file. One file per city:
//   "CTY1" | u32 sections | per section: u32 kind, i32 tile x, i32 tile y, u32 packed bytes, u32 raw bytes, u32 checksum | packed sections
// Kind 1 strings, 2 road net (whole city, always in memory), 3 one map tile (buildings, trees, greens; read when needed).
// Lengths are whole centimetres from the city's origin, so a coordinate comes back as the very same double the JSON file gave.
#pragma once
#include <map>
#include "osm.h"
namespace pack {
struct P2 { int32_t x = 0, y = 0; bool operator==(const P2&) const = default; };
enum From : uint8_t { FromMap, FromNeighbour, FromClass, FromSurvey };  // who says so
struct Road {
  int64_t id = 0; uint32_t name = 0, turn = 0, turnBack = 0; uint8_t cls = 0, lanes = 0, lanesBack = 0, bus = 0, busBack = 0, surface = 0, limit = 50, parkL = 0, parkR = 0; int8_t layer = 0; uint8_t clearance = 0;  // decimetres, 0 unknown
  uint16_t flags = 0, width = 0; uint8_t from = 0;  // two bits each: lanes, limit, surface, parking
  std::vector<uint32_t> n; bool operator==(const Road&) const = default;
};
enum Flag : uint16_t { OneWay = 1, NoPaint = 2, Bridge = 4, Tunnel = 8, Ring = 16, Private = 32, Covered = 64, BusAgainst = 128, TramIn = 256 };
struct Mark { uint32_t node = 0; uint8_t kind = 0, detail = 0; bool operator==(const Mark&) const = default; };  // 1 signal 2 stop 3 give way 4 crossing 5 calming 6 camera; detail: direction, signals, island
struct Ban { uint32_t from, via, to; uint8_t only; bool operator==(const Ban&) const = default; };
struct Rail { int64_t id = 0; uint8_t oneWay = 0; std::vector<uint32_t> n; bool operator==(const Rail&) const = default; };
struct Net { std::vector<P2> nodes; std::vector<Road> roads; std::vector<Mark> marks; std::vector<Ban> bans; std::vector<Rail> rails; std::vector<std::vector<P2>> platforms; bool operator==(const Net&) const = default; };
struct House { int64_t id = 0; uint16_t height = 0; uint8_t levels = 0, kind = 0, roof = 0, flags = 0; uint32_t name = 0, colour = 0; std::vector<P2> p; bool operator==(const House&) const = default; };  // flags: 1 height tagged, 2 storeys tagged, 4 part, 8 has holes
struct Tile { std::vector<House> houses; std::vector<P2> trees; std::vector<std::vector<P2>> green, walls; bool operator==(const Tile&) const = default; };
struct City { std::vector<std::string> strings{""}; Net net; std::map<std::pair<int, int>, Tile> tiles; };

struct W { std::string s; int32_t x = 0, y = 0; void b(uint8_t v) { s += char(v); } void u(uint64_t v) { while (v > 127) { s += char(v | 128); v >>= 7; } s += char(v); } void i(int64_t v) { u(uint64_t(v) << 1 ^ uint64_t(v >> 63)); } void p(P2 q) { i(q.x - x); i(q.y - y); x = q.x; y = q.y; } void line(const std::vector<P2>& v) { u(v.size()); for (auto q : v) p(q); } void t(const std::string& v) { u(v.size()); s += v; } };
struct R { osm::Pb q; int32_t x = 0, y = 0; explicit R(std::string_view s) : q(s) {} uint8_t b() { if (q.p >= q.e) { q.bad = true; return 0; } return *q.p++; } uint64_t u() { return q.var(); } int64_t i() { return q.zig(); } P2 p() { x += int32_t(i()); y += int32_t(i()); return {x, y}; } size_t count() { const uint64_t n = u(); if (n > uint64_t(q.e - q.p)) { q.bad = true; return 0; } return n; } std::vector<P2> line() { std::vector<P2> v(count()); for (auto& z : v) z = p(); return v; } };

inline std::string write(const Net& N) {
  W w; w.line(N.nodes); int64_t id = 0; uint32_t at = 0; w.u(N.roads.size());
  for (auto& r : N.roads) { w.i(r.id - id); id = r.id; w.u(r.name); w.u(r.turn); w.u(r.turnBack); w.b(r.cls); w.b(uint8_t(r.lanes << 4 | r.lanesBack)); w.b(r.bus); w.b(r.busBack); w.b(r.surface); w.b(r.limit); w.b(uint8_t(r.parkL << 4 | r.parkR)); w.b(uint8_t(r.layer)); w.b(r.clearance); w.u(r.flags); w.u(r.width); w.b(r.from); w.u(r.n.size()); for (uint32_t n : r.n) { w.i(int64_t(n) - at); at = n; } }
  at = 0; w.u(N.marks.size()); for (auto& m : N.marks) { w.i(int64_t(m.node) - at); at = m.node; w.b(m.kind); w.b(m.detail); } w.u(N.bans.size()); for (auto& b : N.bans) { w.u(b.from); w.u(b.via); w.u(b.to); w.b(b.only); }
  id = 0; w.u(N.rails.size()); for (auto& r : N.rails) { w.i(r.id - id); id = r.id; w.b(r.oneWay); w.u(r.n.size()); for (uint32_t n : r.n) { w.i(int64_t(n) - at); at = n; } } w.u(N.platforms.size()); for (auto& p : N.platforms) w.line(p); return w.s;
}
inline bool read(std::string_view s, Net& N) {
  R r(s); N.nodes = r.line(); int64_t id = 0, at = 0; N.roads.resize(r.count());
  for (auto& o : N.roads) { o.id = id += r.i(); o.name = uint32_t(r.u()); o.turn = uint32_t(r.u()); o.turnBack = uint32_t(r.u()); o.cls = r.b(); uint8_t l = r.b(); o.lanes = l >> 4; o.lanesBack = l & 15; o.bus = r.b(); o.busBack = r.b(); o.surface = r.b(); o.limit = r.b(); l = r.b(); o.parkL = l >> 4; o.parkR = l & 15; o.layer = int8_t(r.b()); o.clearance = r.b(); o.flags = uint16_t(r.u()); o.width = uint16_t(r.u()); o.from = r.b(); o.n.resize(r.count()); for (auto& n : o.n) { n = uint32_t(at += r.i()); if (n >= N.nodes.size()) return false; } }
  at = 0; N.marks.resize(r.count()); for (auto& m : N.marks) { m.node = uint32_t(at += r.i()); m.kind = r.b(); m.detail = r.b(); } N.bans.resize(r.count()); for (auto& b : N.bans) { b.from = uint32_t(r.u()); b.via = uint32_t(r.u()); b.to = uint32_t(r.u()); b.only = r.b(); }
  id = 0; N.rails.resize(r.count()); for (auto& o : N.rails) { o.id = id += r.i(); o.oneWay = r.b(); o.n.resize(r.count()); for (auto& n : o.n) { n = uint32_t(at += r.i()); if (n >= N.nodes.size()) return false; } } N.platforms.resize(r.count()); for (auto& p : N.platforms) p = r.line(); return !r.q.bad;
}
inline std::string write(const Tile& T, P2 o) {
  W w; w.x = o.x; w.y = o.y; int64_t id = 0; w.u(T.houses.size()); for (auto& h : T.houses) { w.i(h.id - id); id = h.id; w.u(h.height); w.b(h.levels); w.b(h.kind); w.b(h.roof); w.b(h.flags); w.u(h.name); w.u(h.colour); w.line(h.p); } w.line(T.trees); w.u(T.green.size()); for (auto& g : T.green) w.line(g); w.u(T.walls.size()); for (auto& g : T.walls) w.line(g); return w.s;
}
inline bool read(std::string_view s, P2 o, Tile& T) {
  R r(s); r.x = o.x; r.y = o.y; int64_t id = 0; T.houses.resize(r.count()); for (auto& h : T.houses) { h.id = id += r.i(); h.height = uint16_t(r.u()); h.levels = r.b(); h.kind = r.b(); h.roof = r.b(); h.flags = r.b(); h.name = uint32_t(r.u()); h.colour = uint32_t(r.u()); h.p = r.line(); } T.trees = r.line(); T.green.resize(r.count()); for (auto& g : T.green) g = r.line(); T.walls.resize(r.count()); for (auto& g : T.walls) g = r.line(); return !r.q.bad;
}
struct Section { uint32_t kind; int32_t tx, ty; uint32_t packed, raw, sum; };
inline std::string save(const City& C, int tileCm, size_t* netBytes = nullptr) {
  std::vector<Section> S; std::string body; const auto add = [&](uint32_t k, int x, int y, const std::string& raw) { uLongf n = compressBound(raw.size()); std::string z(n, 0); compress2(reinterpret_cast<Bytef*>(z.data()), &n, reinterpret_cast<const Bytef*>(raw.data()), raw.size(), 9); S.push_back({k, x, y, uint32_t(n), uint32_t(raw.size()), uint32_t(crc32(0, reinterpret_cast<const Bytef*>(z.data()), uInt(n)))}); body.append(z, 0, n); };
  W s; s.u(C.strings.size()); for (auto& t : C.strings) s.t(t); add(1, 0, 0, s.s); add(2, 0, 0, write(C.net)); if (netBytes) *netBytes = body.size(); for (auto& [k, t] : C.tiles) add(3, k.first, k.second, write(t, {k.first * tileCm, k.second * tileCm}));
  std::string f = "CTY1"; const uint32_t n = uint32_t(S.size()); f.append(reinterpret_cast<const char*>(&n), 4); f.append(reinterpret_cast<const char*>(S.data()), S.size() * sizeof(Section)); return f + body;
}
inline bool unpack(const Section& s, std::string_view z, std::string& raw) { if (s.raw > (256u << 20) || crc32(0, reinterpret_cast<const Bytef*>(z.data()), uInt(z.size())) != s.sum) return false; raw.resize(s.raw); uLongf n = s.raw; return uncompress(reinterpret_cast<Bytef*>(raw.data()), &n, reinterpret_cast<const Bytef*>(z.data()), z.size()) == Z_OK && n == s.raw; }
inline bool load(std::string_view f, int tileCm, City& C) {
  if (f.size() < 8 || f.substr(0, 4) != "CTY1") return false; uint32_t n; std::memcpy(&n, f.data() + 4, 4); if (n > (f.size() - 8) / sizeof(Section)) return false; size_t at = 8 + n * sizeof(Section); std::string raw;
  for (uint32_t i = 0; i < n; ++i) { Section s; std::memcpy(&s, f.data() + 8 + i * sizeof(Section), sizeof s); if (s.packed > f.size() - at || !unpack(s, f.substr(at, s.packed), raw)) return false; at += s.packed;
    if (s.kind == 1) { R r(raw); C.strings.resize(r.count()); for (auto& t : C.strings) t = std::string(r.q.bytes()); if (r.q.bad) return false; } else if (s.kind == 2) { if (!read(raw, C.net)) return false; } else if (s.kind == 3 && !read(raw, {s.tx * tileCm, s.ty * tileCm}, C.tiles[{s.tx, s.ty}])) return false; } return true;
}
}  // namespace pack
