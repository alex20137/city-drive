#include "citydrive/CityFile.h"

#include <array>
#include <cstring>

namespace citydrive::file {

uint32_t checksum(std::string_view s) {  // CRC-32
  static const std::array<uint32_t, 256> table = [] {
    std::array<uint32_t, 256> t{};
    for (uint32_t i = 0; i < 256; ++i) {
      uint32_t c = i;
      for (int k = 0; k < 8; ++k) c = c & 1 ? 0xEDB88320u ^ c >> 1 : c >> 1;
      t[i] = c;
    }
    return t;
  }();
  uint32_t c = ~0u;
  for (const char q : s) c = table[(c ^ static_cast<uint8_t>(q)) & 255] ^ c >> 8;
  return ~c;
}

namespace {

// One description of every record serves for writing and for reading, so the two cannot drift apart.
class Out {
 public:
  std::string s;
  bool ok = true;
  void number(uint64_t v) { while (v > 127) { s += static_cast<char>(v | 128); v >>= 7; } s += static_cast<char>(v); }
  template <class T> void u(const T& v) { number(static_cast<uint64_t>(v)); }
  template <class T> void i(const T& v) { const int64_t q = static_cast<int64_t>(v); number(static_cast<uint64_t>(q) << 1 ^ static_cast<uint64_t>(q >> 63)); }
  template <class T> void near(const T& v, int64_t& last) { i(static_cast<int64_t>(v) - last); last = static_cast<int64_t>(v); }
  template <class V> std::size_t size(const V& v) { number(v.size()); return v.size(); }
  void text(const std::string& v) { number(v.size()); s += v; }
};

class In {
 public:
  explicit In(std::string_view t) : p(t.data()), end(t.data() + t.size()) {}
  const char *p, *end;
  bool ok = true;
  uint64_t number() {
    uint64_t v = 0;
    for (int k = 0; k < 64; k += 7) {
      if (p >= end) break;
      const uint8_t b = static_cast<uint8_t>(*p++);
      v |= static_cast<uint64_t>(b & 127) << k;
      if (!(b & 128)) return v;
    }
    ok = false;
    p = end;
    return 0;
  }
  int64_t zig() { const uint64_t v = number(); return static_cast<int64_t>(v >> 1) ^ -static_cast<int64_t>(v & 1); }
  template <class T> void u(T& v) { const uint64_t q = number(); v = static_cast<T>(q); if (static_cast<uint64_t>(v) != q) ok = false; }
  template <class T> void i(T& v) { const int64_t q = zig(); v = static_cast<T>(q); if (static_cast<int64_t>(v) != q) ok = false; }
  template <class T> void near(T& v, int64_t& last) {
    last = static_cast<int64_t>(static_cast<uint64_t>(last) + static_cast<uint64_t>(zig()));
    v = static_cast<T>(last);
    if (static_cast<int64_t>(v) != last) ok = false;
  }
  template <class V> std::size_t size(V& v) {  // nothing here is shorter than one byte, so a wild number is caught before memory is asked for
    const uint64_t n = number();
    if (n > static_cast<uint64_t>(end - p)) { ok = false; v.clear(); return 0; }
    v.resize(static_cast<std::size_t>(n));
    return v.size();
  }
  void text(std::string& v) {
    const uint64_t n = number();
    if (n > static_cast<uint64_t>(end - p)) { ok = false; return; }
    v.assign(p, static_cast<std::size_t>(n));
    p += n;
  }
};

struct At { int64_t x = 0, y = 0; };
template <class S, class P> void point(S& q, P& v, At& at) { q.near(v.x, at.x); q.near(v.y, at.y); }
template <class S, class V> void line(S& q, V& v, At& at) { q.size(v); for (auto& p : v) point(q, p, at); }
template <class S, class V> void refs(S& q, V& v, int64_t& at) { q.size(v); for (auto& n : v) q.near(n, at); }
template <class S, class V, class F> void list(S& q, V& v, F&& each) { q.size(v); for (auto& e : v) { if (!q.ok) return; each(e); } }

template <class S, class N> void net(S& q, N& n) {
  At at;
  int64_t id = 0, node = 0, z = 0, last = 0;
  list(q, n.nodes, [&](auto& v) { point(q, v, at); q.near(v.z, z); });
  q.u(n.drivable);
  list(q, n.roads, [&](auto& r) {
    q.near(r.id, id); q.u(r.name); q.u(r.turns[0]); q.u(r.turns[1]); q.u(r.kind); q.u(r.cls);
    for (int k = 0; k < 2; ++k) { q.u(r.lanes[k]); q.u(r.bus[k]); q.u(r.cycle[k]); q.u(r.park[k]); }
    q.u(r.limit); q.u(r.surface); q.u(r.headroom); q.i(r.layer); q.u(r.flags); q.u(r.laneWidth); q.u(r.width); q.i(r.shift); q.u(r.said);
    refs(q, r.nodes, node); line(q, r.course, at);
  });
  list(q, n.lines, [&](auto& l) { q.near(l.road, last); q.u(l.s); q.u(l.kind); q.u(l.back); q.u(l.tram); q.u(l.said); q.u(l.junction); q.u(l.phase); });
  list(q, n.arrows, [&](auto& a) { q.near(a.road, last); q.u(a.k); q.u(a.turns); q.u(a.back); q.u(a.said); });
  list(q, n.controllers, [&](auto& c) { point(q, c.at, at); q.u(c.radius); q.u(c.amber); q.u(c.clear); q.u(c.offset); list(q, c.green, [&](auto& g) { q.u(g); }); });
  list(q, n.junctions, [&](auto& j) { point(q, j.at, at); q.u(j.radius); refs(q, j.nodes, node); });
  list(q, n.zebras, [&](auto& c) { q.near(c.node, node); q.near(c.road, last); q.u(c.flags); q.u(c.junction); q.u(c.stops); });
  list(q, n.bans, [&](auto& b) { q.near(b.from, last); q.near(b.via, node); q.near(b.to, last); q.u(b.only); });
  list(q, n.rails, [&](auto& r) { q.near(r.id, id); q.u(r.kind); q.u(r.oneWay); q.i(r.layer); refs(q, r.nodes, node); });
  list(q, n.platforms, [&](auto& p) { line(q, p, at); });
  list(q, n.notes, [&](auto& w) { q.u(w.title); q.u(w.text); point(q, w.at, at); q.u(w.radius); q.u(w.top); q.i(w.way); });
  list(q, n.oncomingLeft, [&](auto& w) { q.i(w); });
}

template <class S, class C> void rules(S& q, C& c, int64_t& lat, int64_t& lon) {
  q.i(lat); q.i(lon); q.u(c.name); q.u(c.title);
  net(q, c.net);
}

template <class S, class C> void signs(S& q, C& c) {
  At at;
  int64_t road = 0;
  list(q, c.posts, [&](auto& p) {
    q.near(p.road, road); q.u(p.s); q.u(p.back); q.u(p.side); q.u(p.edge); point(q, p.at, at); q.i(p.turn); q.u(p.square);
    list(q, p.plates, [&](auto& t) { q.u(t.kind); q.u(t.value); q.u(t.said); });
  });
  list(q, c.bars, [&](auto& b) { q.near(b.from, road); q.near(b.to, road); refs(q, b.via, road); });
}

bool soundSigns(const CityFile& c) {
  for (const Post& p : c.posts) {
    if (p.road >= c.net.drivable || p.back > 1 || p.side > 2 || p.plates.empty() || p.plates.size() > 4) return false;
    for (const Plate& t : p.plates) if (!t.kind || t.kind >= static_cast<uint8_t>(Sign::Count) || t.said > Surveyed) return false;
  }
  for (const Bar& b : c.bars) {
    if (b.from >= c.net.drivable || b.to >= c.net.drivable || b.via.empty()) return false;
    for (const uint32_t v : b.via) if (v >= c.net.drivable) return false;
  }
  return true;
}

// The outlines at the head of a tile. Same record as House in the tool.
void outlines(In& q, At at, std::vector<std::vector<P2>>& out) {
  int64_t id = 0, last = 0;
  uint64_t skip = 0;
  const auto byte = [&q] { if (q.p >= q.end) q.ok = false; return q.ok ? static_cast<uint8_t>(*q.p++) : uint8_t{0}; };
  const uint64_t n = q.number();
  for (uint64_t k = 0; k < n && q.ok; ++k) {
    q.near(id, last); q.u(skip);
    byte(); byte(); byte();
    const uint8_t flags = byte();
    q.u(skip); q.u(skip);
    std::vector<P2> p;
    line(q, p, at);
    if (!(flags & 20) && p.size() > 2) out.push_back(std::move(p));  // parts lie inside their building; 16: a road runs through or under it
  }
}

constexpr std::size_t kRow = 24;  // six numbers per section in the table

// Every number that points somewhere must point to something, so that nobody has to check again while driving.
bool sound(const CityFile& c) {
  const Net& n = c.net;
  const auto word = [&](uint32_t w) { return w < c.words.size(); };
  const auto nodes = [&](const std::vector<uint32_t>& v) { for (const uint32_t k : v) if (k >= n.nodes.size()) return false; return true; };
  if (!word(c.name) || !word(c.title) || n.drivable > n.roads.size()) return false;
  for (const Road& r : n.roads)
    if (!word(r.name) || !word(r.turns[0]) || !word(r.turns[1]) || r.cls > 3 || r.nodes.size() < 2 || !nodes(r.nodes) || (!r.course.empty() && r.course.size() != r.nodes.size()) || r.laneWidth < 100) return false;
  for (uint32_t i = 0; i < n.drivable; ++i)
    if (!n.roads[i].lanes[0] || (!(n.roads[i].flags & OneWay) && !n.roads[i].lanes[1])) return false;
  for (const Controller& k : n.controllers)
    if (k.green.empty() || k.green.size() > 8) return false;
  for (const Line& l : n.lines) {
    if (l.tram ? l.road >= n.rails.size() : l.road >= n.drivable) return false;
    if (l.kind == SignalLine && (l.junction >= n.controllers.size() || l.phase >= n.controllers[l.junction].green.size())) return false;
  }
  for (const Arrows& a : n.arrows) if (a.road >= n.drivable || a.k >= n.roads[a.road].nodes.size() || !word(a.turns)) return false;
  for (const Junction& j : n.junctions) if (!nodes(j.nodes)) return false;
  for (const Zebra& z : n.zebras) if (z.node >= n.nodes.size() || z.road >= n.drivable || z.junction > n.controllers.size()) return false;
  for (const Ban& b : n.bans) if (b.from >= n.drivable || b.to >= n.drivable || b.via >= n.nodes.size()) return false;
  for (const Rail& r : n.rails) if (r.nodes.size() < 2 || !nodes(r.nodes)) return false;
  for (const Word3& w : n.notes) if (!word(w.title) || !word(w.text)) return false;
  return true;
}

bool open(std::string_view file, const Section& s, Unpack unpack, std::string& raw) {
  const std::string_view packed = file.substr(s.at, s.packed);
  if (packed.size() != s.packed || s.raw > (256u << 20) || checksum(packed) != s.sum) return false;
  raw.resize(s.raw);
  return unpack(reinterpret_cast<const uint8_t*>(packed.data()), packed.size(), reinterpret_cast<uint8_t*>(raw.data()), raw.size());
}

}  // namespace

bool sections(std::string_view file, std::vector<Section>& out) {
  out.clear();
  uint32_t n = 0;
  if (file.size() < 8 || !isCityFile(file)) return false;
  std::memcpy(&n, file.data() + 4, 4);
  if (n > (file.size() - 8) / kRow) return false;
  std::size_t at = 8 + n * kRow;
  for (uint32_t i = 0; i < n; ++i) {
    Section s{};
    std::memcpy(&s, file.data() + 8 + i * kRow, kRow);
    s.at = at;
    if (s.packed > file.size() - at) return false;
    at += s.packed;
    out.push_back(s);
  }
  return true;
}

bool read(std::string_view file, Unpack unpack, CityFile& out, bool houses, std::string& error) {
  std::vector<Section> all;
  out = CityFile();
  error = "city file: damaged, or not a city file";
  if (!sections(file, all)) return false;
  int found = 0;
  std::string raw;
  {  // the table itself: a tile with a wrong number would put houses on the road
    uint32_t want = 0;
    if (all.empty() || all.back().kind != 12 || all.back().x || all.back().y || all.back().raw != 4 || !open(file, all.back(), unpack, raw)) return false;
    std::memcpy(&want, raw.data(), 4);
    if (checksum(file.substr(4, 4 + (all.size() - 1) * kRow)) != want) return false;
  }
  for (const Section& s : all) {
    if (s.kind != 1 && s.kind != 8 && s.kind != 13 && !(s.kind == 3 && houses)) continue;
    if (!open(file, s, unpack, raw)) return false;
    In q(raw);
    if (s.kind == 1) {
      list(q, out.words, [&](auto& w) { q.text(w); });
      found |= 1;
    } else if (s.kind == 3) {
      outlines(q, {static_cast<int64_t>(s.x) * kTileCm, static_cast<int64_t>(s.y) * kTileCm}, out.houses);
      if (!q.ok) return false;
      continue;
    } else if (s.kind == 13) {
      signs(q, out);
    } else {
      int64_t lat = 0, lon = 0;
      rules(q, out, lat, lon);
      out.lat = static_cast<double>(lat) / 1e7;
      out.lon = static_cast<double>(lon) / 1e7;
      found |= 2;
    }
    if (!q.ok || q.p != q.end) return false;
  }
  if (found != 3 || !sound(out) || !soundSigns(out)) return false;
  error.clear();
  return true;
}

bool writeRules(const CityFile& city, std::string& raw) {
  Out q;
  int64_t lat = static_cast<int64_t>(city.lat * 1e7 + 0.5), lon = static_cast<int64_t>(city.lon * 1e7 + 0.5);
  rules(q, city, lat, lon);
  raw = std::move(q.s);
  return sound(city);
}

bool writeSigns(const CityFile& city, std::string& raw) {
  Out q;
  signs(q, city);
  raw = std::move(q.s);
  return soundSigns(city);
}

}  // namespace citydrive::file
