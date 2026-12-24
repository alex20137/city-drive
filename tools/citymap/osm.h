// OpenStreetMap in: a reader for .osm.pbf country files (zlib is the only library, it is part of the system), a reader for the
// JSON extracts at hand, and a small .osm.pbf writer that exists only to test the reader.
#pragma once
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <zlib.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <functional>
#include <iterator>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>
#include "citydrive/Json.h"
namespace osm {
using Tags = std::vector<std::pair<std::string, std::string>>;
struct Node { int64_t id; int32_t lat, lon; };             // 1e-7 degrees, the precision of the map itself
struct Way { int64_t id; std::vector<int64_t> n; Tags t; };
struct Member { int64_t ref; int type; std::string role; };  // 0 node, 1 way, 2 relation
struct Relation { int64_t id; std::vector<Member> m; Tags t; };
struct Map {
  std::vector<Node> nodes;                                 // by id
  std::unordered_map<int64_t, Tags> nodeTags;
  std::vector<Way> ways; std::vector<Relation> rels;
  const Node* node(int64_t id) const { auto i = std::lower_bound(nodes.begin(), nodes.end(), id, [](const Node& a, int64_t b) { return a.id < b; }); return i != nodes.end() && i->id == id ? &*i : nullptr; }
};
inline const std::string& tag(const Tags& t, std::string_view k) { static const std::string none; for (auto& p : t) if (p.first == k) return p.second; return none; }
struct Box { int32_t la0, lo0, la1, lo1; bool in(int32_t la, int32_t lo) const { return la >= la0 && la <= la1 && lo >= lo0 && lo <= lo1; } };

// --- protocol buffers, only what this format needs. Every read is checked against the end: a cut file ends in an error, not a crash.
struct Pb {
  const uint8_t *p, *e; bool bad = false;
  Pb(const uint8_t* a, size_t n) : p(a), e(a + n) {}
  explicit Pb(std::string_view s) : Pb(reinterpret_cast<const uint8_t*>(s.data()), s.size()) {}
  bool more() const { return p < e && !bad; }
  uint64_t var() { uint64_t v = 0; for (int s = 0; s < 64; s += 7) { if (p >= e) { bad = true; return 0; } const uint8_t b = *p++; v |= uint64_t(b & 127) << s; if (!(b & 128)) return v; } bad = true; return 0; }
  int64_t zig() { const uint64_t v = var(); return int64_t(v >> 1) ^ -int64_t(v & 1); }
  int key(int& wire) { const uint64_t k = var(); wire = int(k & 7); return int(k >> 3); }
  std::string_view bytes() { const uint64_t n = var(); if (bad || n > uint64_t(e - p)) { bad = true; return {}; } std::string_view s(reinterpret_cast<const char*>(p), n); p += n; return s; }
  void skip(int wire) { if (wire == 0) var(); else if (wire == 2) bytes(); else { const int n = wire == 1 ? 8 : wire == 5 ? 4 : -1; if (n < 0 || e - p < n) bad = true; else p += n; } }
};
struct Stats { size_t blocks = 0, nodes = 0, ways = 0, rels = 0; };

// Keeps the nodes inside the box, then the wanted ways and relations that touch them. Nodes come before ways in these files, so one pass does.
inline bool readPbf(const char* file, const Box& box, const std::function<bool(std::string_view)>& wantedKey, Map& out, Stats& st, std::string& err) {
  const int fd = open(file, O_RDONLY); struct stat s; if (fd < 0 || fstat(fd, &s)) { err = "cannot open"; return false; }
  const size_t size = size_t(s.st_size); auto* m = static_cast<const uint8_t*>(mmap(nullptr, size, PROT_READ, MAP_PRIVATE, fd, 0)); close(fd); if (m == MAP_FAILED) { err = "cannot map"; return false; }
  std::vector<uint8_t> buf; bool ok = true; std::unordered_map<int64_t, char> haveWay; auto fail = [&](const char* w) { err = w; ok = false; };
  for (size_t at = 0; ok && at + 4 <= size;) {
    const uint32_t hl = uint32_t(m[at]) << 24 | uint32_t(m[at + 1]) << 16 | uint32_t(m[at + 2]) << 8 | m[at + 3]; at += 4; if (hl > 65536 || at + hl > size) { fail("broken block header"); break; }
    Pb h(m + at, hl); at += hl; std::string_view type; uint64_t dl = 0; int w; while (h.more()) { const int k = h.key(w); if (k == 1) type = h.bytes(); else if (k == 3) dl = h.var(); else h.skip(w); }
    if (h.bad || dl > (32u << 20) || at + dl > size) { fail("file is cut short"); break; }
    Pb b(m + at, dl); at += dl; std::string_view raw, z; uint64_t rs = 0; bool other = false; while (b.more()) { const int k = b.key(w); if (k == 1) raw = b.bytes(); else if (k == 2) rs = b.var(); else if (k == 3) z = b.bytes(); else { other |= k > 3; b.skip(w); } }
    if (b.bad) { fail("broken block"); break; } if (z.empty() && raw.empty()) { fail(other ? "compressed in a way this reader does not know" : "empty block"); break; }
    if (!z.empty()) { if (rs > (32u << 20)) { fail("block too large"); break; } buf.resize(rs); uLongf n = rs; if (uncompress(buf.data(), &n, reinterpret_cast<const Bytef*>(z.data()), z.size()) != Z_OK || n != rs) { fail("damaged data"); break; } raw = {reinterpret_cast<char*>(buf.data()), rs}; }
    if (type != "OSMData") { Pb q(raw); while (q.more()) { const int k = q.key(w); if (k == 4) { auto f = q.bytes(); if (f != "OsmSchema-V0.6" && f != "DenseNodes") { fail("needs a feature this reader does not know"); break; } } else q.skip(w); } continue; }
    ++st.blocks; std::vector<std::string_view> S; std::vector<std::string_view> groups; int64_t gran = 100, la0 = 0, lo0 = 0; Pb q(raw);
    while (q.more()) { const int k = q.key(w); if (k == 1) { Pb t(q.bytes()); while (t.more()) { t.key(w); S.push_back(t.bytes()); } } else if (k == 2) groups.push_back(q.bytes()); else if (k == 17) gran = int64_t(q.var()); else if (k == 19) la0 = int64_t(q.var()); else if (k == 20) lo0 = int64_t(q.var()); else q.skip(w); }
    std::vector<char> want(S.size()); for (size_t i = 0; i < S.size(); ++i) want[i] = wantedKey(S[i]);
    const auto str = [&](uint64_t i) { return i < S.size() ? S[i] : std::string_view(); };
    const auto keep = [&](std::string_view keys, std::string_view vals, Tags& t) { Pb a(keys), c(vals); bool any = false; for (Pb x(keys); x.more();) { const uint64_t i = x.var(); any |= i < want.size() && want[i]; } if (!any) return false; while (a.more() && c.more()) { auto x = str(a.var()), y = str(c.var()); t.emplace_back(x, y); } return true; };
    for (auto g : groups) { Pb G(g); while (G.more()) {
      const int k = G.key(w);
      if (k == 2) { std::string_view ids, la, lo, kv; Pb D(G.bytes()); while (D.more()) { const int f = D.key(w); if (f == 1) ids = D.bytes(); else if (f == 8) la = D.bytes(); else if (f == 9) lo = D.bytes(); else if (f == 10) kv = D.bytes(); else D.skip(w); }
        Pb I(ids), A(la), O(lo), T(kv); int64_t id = 0, a = 0, o = 0; while (I.more()) { id += I.zig(); a += A.zig(); o += O.zig(); ++st.nodes; const int32_t x = int32_t((la0 + gran * a) / 100), y = int32_t((lo0 + gran * o) / 100); const bool in = box.in(x, y); if (in) out.nodes.push_back({id, x, y});
          bool any = false; Tags t; while (T.more()) { const uint64_t c = T.var(); if (!c) break; const uint64_t v = T.var(); if (in) { any |= c < want.size() && want[c]; t.emplace_back(str(c), str(v)); } } if (any) out.nodeTags.emplace(id, std::move(t)); }
        if (I.bad || A.bad || O.bad || T.bad) fail("broken nodes");
      } else if (k == 3) { ++st.ways; Way W; std::string_view ks, vs, rf; Pb D(G.bytes()); while (D.more()) { const int f = D.key(w); if (f == 1) W.id = int64_t(D.var()); else if (f == 2) ks = D.bytes(); else if (f == 3) vs = D.bytes(); else if (f == 8) rf = D.bytes(); else D.skip(w); }
        if (D.bad) { fail("broken way"); break; } if (!ks.empty() && !keep(ks, vs, W.t)) continue; bool in = false; int64_t r = 0; for (Pb R(rf); R.more();) { r += R.zig(); W.n.push_back(r); in |= !in && out.node(r); } if (in) { haveWay[W.id]; out.ways.push_back(std::move(W)); }
      } else if (k == 4) { ++st.rels; Relation R; std::string_view ks, vs, ro, me, ty; Pb D(G.bytes()); while (D.more()) { const int f = D.key(w); if (f == 1) R.id = int64_t(D.var()); else if (f == 2) ks = D.bytes(); else if (f == 3) vs = D.bytes(); else if (f == 8) ro = D.bytes(); else if (f == 9) me = D.bytes(); else if (f == 10) ty = D.bytes(); else D.skip(w); }
        if (D.bad) { fail("broken relation"); break; } if (!keep(ks, vs, R.t)) continue; Pb a(ro), b2(me), c(ty); int64_t r = 0; bool in = false; while (b2.more()) { r += b2.zig(); const int t = int(c.var()); R.m.push_back({r, t, std::string(str(a.var()))}); in |= t == 0 ? out.node(r) != nullptr : t == 1 && haveWay.count(r); } if (in) out.rels.push_back(std::move(R));
      } else G.skip(w); } }
  }
  munmap(const_cast<uint8_t*>(m), size); return ok;
}

inline bool readJson(const char* file, Map& M) {
  std::unordered_map<int64_t, Node> N; std::unordered_map<int64_t, size_t> W; const auto tags = [](const citydrive::Json& j) { Tags t; for (auto& m : j.members()) t.emplace_back(m.first, m.second.str()); return t; };
  const auto one = [&](const citydrive::Json& x) { const std::string& ty = x["type"].str(); const int64_t id = x["id"].integer();
    if (ty == "node") { N[id] = {id, int32_t(std::llround(x["lat"].num() * 1e7)), int32_t(std::llround(x["lon"].num() * 1e7))}; if (x["tags"].isObject()) M.nodeTags[id] = tags(x["tags"]); }
    else if (ty == "way") { const bool t = x["tags"].isObject(); auto i = W.find(id); if (i == W.end()) { W[id] = M.ways.size(); M.ways.push_back({id, {}, {}}); } else if (!t) return; Way& w = M.ways[W[id]]; w.n.clear(); for (auto& n : x["nodes"].items()) w.n.push_back(n.integer()); w.t = tags(x["tags"]); }
    else { Relation r{id, {}, tags(x["tags"])}; for (auto& m : x["members"].items()) r.m.push_back({m["ref"].integer(), m["type"].str() == "node" ? 0 : m["type"].str() == "way" ? 1 : 2, m["role"].str()}); M.rels.push_back(std::move(r)); } };
  // A city extract has one element per line and is read line by line; as one tree it would need several gigabytes.
  std::ifstream f(file, std::ios::binary); std::string l, e; citydrive::Json J; if (!std::getline(f, l)) return false;
  if (l.ends_with("\"elements\":[")) { while (std::getline(f, l)) { while (!l.empty() && (l.back() == ',' || l.back() == '\r')) l.pop_back(); if (l.empty() || l[0] != '{') continue; while (!citydrive::Json::parse(l, J, e)) { if (l.size() < 2 || (l.back() != ']' && l.back() != '}')) return false; l.pop_back(); } one(J); } }
  else { l += "\n"; l.append((std::istreambuf_iterator<char>(f)), {}); if (!citydrive::Json::parse(l, J, e)) return false; for (auto& x : J["elements"].items()) one(x); }
  for (auto& p : N) M.nodes.push_back(p.second); auto by = [](auto& a, auto& b) { return a.id < b.id; }; std::sort(M.nodes.begin(), M.nodes.end(), by); std::sort(M.ways.begin(), M.ways.end(), by); std::sort(M.rels.begin(), M.rels.end(), by); return true;
}

// --- test only: the same map written as .osm.pbf, `copies` times side by side with new ids
struct Out { std::string s; void var(uint64_t v) { while (v > 127) { s += char(v | 128); v >>= 7; } s += char(v); } void zig(int64_t v) { var(uint64_t(v) << 1 ^ uint64_t(v >> 63)); } void num(int f, uint64_t v) { var(uint64_t(f) << 3); var(v); } void str(int f, std::string_view b) { var(uint64_t(f) << 3 | 2); var(b.size()); s += b; } };
inline void writePbf(const char* file, const Map& M, int copies) {
  std::ofstream f(file, std::ios::binary); const auto blob = [&](const char* type, const std::string& raw) { uLongf n = compressBound(raw.size()); std::string z(n, 0); compress2(reinterpret_cast<Bytef*>(z.data()), &n, reinterpret_cast<const Bytef*>(raw.data()), raw.size(), 6); z.resize(n); Out b, h; b.num(2, raw.size()); b.str(3, z); h.str(1, type); h.num(3, b.s.size()); const uint32_t l = uint32_t(h.s.size()); const char x[4] = {char(l >> 24), char(l >> 16), char(l >> 8), char(l)}; f.write(x, 4); f << h.s << b.s; };
  { Out h; h.str(4, "OsmSchema-V0.6"); h.str(4, "DenseNodes"); blob("OSMHeader", h.s); }
  struct Strings { std::unordered_map<std::string, int> m; std::vector<std::string> v{""}; int of(const std::string& s) { auto [i, n] = m.try_emplace(s, int(v.size())); if (n) v.push_back(s); return i->second; } std::string table() { Out t; for (auto& s : v) t.str(1, s); return t.s; } };
  const int64_t D = 20000000000; const auto emit = [&](Strings& S, const std::string& group) { Out b; b.str(1, S.table()); b.str(2, group); blob("OSMData", b.s); };
  for (int c = 0; c < copies; ++c) for (size_t a = 0; a < M.nodes.size(); a += 8000) { Strings S; Out I, A, O, T; int64_t i = 0, x = 0, y = 0; for (size_t k = a; k < std::min(a + 8000, M.nodes.size()); ++k) { const Node& n = M.nodes[k]; const int64_t id = n.id + c * D, lo = n.lon + c * 3000000; I.zig(id - i); A.zig(n.lat - x); O.zig(lo - y); i = id; x = n.lat; y = lo; auto t = M.nodeTags.find(n.id); if (t != M.nodeTags.end()) for (auto& p : t->second) { T.var(S.of(p.first)); T.var(S.of(p.second)); } T.var(0); } Out d, g; d.str(1, I.s); d.str(8, A.s); d.str(9, O.s); d.str(10, T.s); g.str(2, d.s); emit(S, g.s); }
  for (int c = 0; c < copies; ++c) for (size_t a = 0; a < M.ways.size(); a += 8000) { Strings S; Out g; for (size_t k = a; k < std::min(a + 8000, M.ways.size()); ++k) { const Way& w = M.ways[k]; Out d, K, V, R; for (auto& p : w.t) { K.var(S.of(p.first)); V.var(S.of(p.second)); } int64_t r = 0; for (int64_t n : w.n) { R.zig(n + c * D - r); r = n + c * D; } d.num(1, uint64_t(w.id + c * D)); d.str(2, K.s); d.str(3, V.s); d.str(8, R.s); g.str(3, d.s); } emit(S, g.s); }
  for (int c = 0; c < copies; ++c) { Strings S; Out g; for (auto& q : M.rels) { Out d, K, V, O, R, T; for (auto& p : q.t) { K.var(S.of(p.first)); V.var(S.of(p.second)); } int64_t r = 0; for (auto& m : q.m) { O.var(S.of(m.role)); R.zig(m.ref + c * D - r); r = m.ref + c * D; T.var(m.type); } d.num(1, uint64_t(q.id + c * D)); d.str(2, K.s); d.str(3, V.s); d.str(8, O.s); d.str(9, R.s); d.str(10, T.s); g.str(4, d.s); } emit(S, g.s); }
}
}  // namespace osm
