// cut_map <country.osm.pbf> <out.json> <south> <west> <north> <east>
// Cuts a city out of an OpenStreetMap country file and writes it in the form of an Overpass answer, which build_map.py reads.
// Kept: every way with a node inside the box, whole; every relation that has one of these ways or a node inside; tagged nodes inside.
// Map data (c) OpenStreetMap contributors, ODbL.
// Build: clang++ -std=c++20 -O2 -o cut_map tools/cut_map.cpp -lz
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <map>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <zlib.h>

using u8 = unsigned char;
struct Span { const u8 *p = nullptr, *e = nullptr; bool more() const { return p < e; } };
[[noreturn]] void bad(const char* why) { throw std::runtime_error(why); }

uint64_t varint(Span& s) {
  uint64_t v = 0;
  for (int shift = 0; shift < 64; shift += 7) {
    if (s.p >= s.e) bad("the file ends inside a number");
    const u8 b = *s.p++;
    v |= uint64_t(b & 127) << shift;
    if (!(b & 128)) return v;
  }
  bad("a number is too long");
}
int64_t zig(uint64_t v) { return int64_t(v >> 1) ^ -int64_t(v & 1); }

struct Field { int id = 0; uint64_t num = 0; Span data; };
bool next(Span& s, Field& f) {
  if (!s.more()) return false;
  const uint64_t key = varint(s);
  f.id = int(key >> 3);
  switch (key & 7) {
    case 0: f.num = varint(s); f.data = {}; return true;
    case 2: { const uint64_t n = varint(s); if (n > uint64_t(s.e - s.p)) bad("a field is longer than its block"); f.data = {s.p, s.p + n}; s.p += n; return true; }
    case 1: if (s.e - s.p < 8) bad("short field"); s.p += 8; f.data = {}; return true;
    case 5: if (s.e - s.p < 4) bad("short field"); s.p += 4; f.data = {}; return true;
    default: bad("unknown kind of field");
  }
}

struct Block { std::vector<std::string_view> text; int64_t gran = 100, lat0 = 0, lon0 = 0; std::vector<Span> groups; };

void read(const char* path, const std::function<void(const Block&)>& each) {
  FILE* f = std::fopen(path, "rb");
  if (!f) bad("cannot open the map file");
  std::vector<u8> head, blob, raw;
  for (u8 n4[4]; std::fread(n4, 1, 4, f) == 4;) {
    const size_t n = size_t(n4[0]) << 24 | n4[1] << 16 | n4[2] << 8 | n4[3];
    if (n > 65536) bad("not a map file");
    head.resize(n);
    if (std::fread(head.data(), 1, n, f) != n) bad("short file");
    Span h{head.data(), head.data() + n}; Field a; std::string type; size_t size = 0;
    while (next(h, a)) { if (a.id == 1) type.assign((const char*)a.data.p, a.data.e - a.data.p); if (a.id == 3) size = a.num; }
    if (size > (32u << 20)) bad("block too large");
    blob.resize(size);
    if (std::fread(blob.data(), 1, size, f) != size) bad("short file");
    if (type != "OSMData") continue;
    Span b{blob.data(), blob.data() + size}, packed, plain; size_t full = 0;
    while (next(b, a)) { if (a.id == 1) plain = a.data; if (a.id == 2) full = a.num; if (a.id == 3) packed = a.data; }
    if (packed.p) {
      if (full > (32u << 20)) bad("block too large");
      raw.resize(full); uLongf got = full;
      if (uncompress(raw.data(), &got, packed.p, packed.e - packed.p) != Z_OK || got != full) bad("cannot unpack a block");
      plain = {raw.data(), raw.data() + full};
    } else if (!plain.p) bad("block packed in a way this reader does not know");
    Block B; Span s = plain;
    while (next(s, a)) {
      if (a.id == 1) { Field t; Span q = a.data; while (next(q, t)) if (t.id == 1) B.text.emplace_back((const char*)t.data.p, t.data.e - t.data.p); }
      if (a.id == 2) B.groups.push_back(a.data);
      if (a.id == 17) B.gran = int64_t(a.num);
      if (a.id == 19) B.lat0 = int64_t(a.num);
      if (a.id == 20) B.lon0 = int64_t(a.num);
    }
    each(B);
  }
  std::fclose(f);
}

using Tags = std::vector<std::pair<uint32_t, uint32_t>>;
std::string_view word(const Block& B, uint64_t i) { if (i >= B.text.size()) bad("missing text"); return B.text[i]; }

void nodes(const Block& B, const std::function<void(int64_t, int64_t, int64_t, const Tags&)>& each) {
  Tags tags;
  for (Span g : B.groups) for (Field a; next(g, a);) {
    if (a.id == 1) bad("plain nodes are not expected in this file");
    if (a.id != 2) continue;
    Span d = a.data, ids, lat, lon, kv;
    for (Field f; next(d, f);) { if (f.id == 1) ids = f.data; if (f.id == 8) lat = f.data; if (f.id == 9) lon = f.data; if (f.id == 10) kv = f.data; }
    int64_t id = 0, la = 0, lo = 0;
    while (ids.more()) {
      id += zig(varint(ids)); la += zig(varint(lat)); lo += zig(varint(lon));
      tags.clear();
      while (kv.more()) { const uint64_t k = varint(kv); if (!k) break; tags.emplace_back(uint32_t(k), uint32_t(varint(kv))); }
      each(id, B.lat0 + B.gran * la, B.lon0 + B.gran * lo, tags);
    }
  }
}
struct Item { int64_t id = 0; Tags tags; std::vector<int64_t> refs; std::vector<uint32_t> roles, kinds; };
void items(const Block& B, int what, const std::function<void(const Item&)>& each) {  // 3 ways, 4 relations
  for (Span g : B.groups) for (Field a; next(g, a);) {
    if (a.id != what) continue;
    Item w; std::vector<uint32_t> k, v; Span d = a.data;
    const auto list = [](Span s, auto& to) { while (s.more()) to.push_back(uint32_t(varint(s))); };
    for (Field f; next(d, f);) {
      if (f.id == 1) w.id = int64_t(f.num);
      if (f.id == 2) list(f.data, k);
      if (f.id == 3) list(f.data, v);
      if (f.id == 8 && what == 4) list(f.data, w.roles);
      if (f.id == (what == 3 ? 8 : 9)) { int64_t r = 0; for (Span s = f.data; s.more();) w.refs.push_back(r += zig(varint(s))); }
      if (f.id == 10 && what == 4) list(f.data, w.kinds);
    }
    if (k.size() != v.size()) bad("tags do not pair up");
    for (size_t i = 0; i < k.size(); ++i) w.tags.emplace_back(k[i], v[i]);
    each(w);
  }
}

void quote(FILE* o, std::string_view s) {
  std::fputc('"', o);
  for (const char c : s) {
    if (c == '"' || c == '\\') { std::fputc('\\', o); std::fputc(c, o); }
    else if (u8(c) < 32) std::fprintf(o, "\\u%04x", c);
    else std::fputc(c, o);
  }
  std::fputc('"', o);
}
void tagsOut(FILE* o, const Block& B, const Tags& t) {
  if (t.empty()) return;
  std::fputs(",\"tags\":{", o);
  bool first = true;
  for (auto [k, v] : t) { if (!first) std::fputc(',', o); first = false; quote(o, word(B, k)); std::fputc(':', o); quote(o, word(B, v)); }
  std::fputc('}', o);
}

int main(int n, char** v) try {
  if (n != 7) { std::puts("cut_map <country.osm.pbf> <out.json> <south> <west> <north> <east>"); return 2; }
  const int64_t S = int64_t(std::atof(v[3]) * 1e9), W = int64_t(std::atof(v[4]) * 1e9), N = int64_t(std::atof(v[5]) * 1e9), E = int64_t(std::atof(v[6]) * 1e9);
  const auto in = [&](int64_t la, int64_t lo) { return la >= S && la <= N && lo >= W && lo <= E; };
  std::unordered_set<int64_t> inside, wanted, ways;
  read(v[1], [&](const Block& B) { nodes(B, [&](int64_t id, int64_t la, int64_t lo, const Tags&) { if (in(la, lo)) inside.insert(id); }); });
  FILE* o = std::fopen(v[2], "wb");
  if (!o) bad("cannot write the result");
  std::fputs("{\"version\":0.6,\"generator\":\"cut_map\",\"copyright\":\"(c) OpenStreetMap contributors, ODbL\",\"elements\":[\n", o);
  bool first = true;
  const auto sep = [&] { if (!first) std::fputs(",\n", o); first = false; };
  size_t many[3] = {};
  read(v[1], [&](const Block& B) {
    items(B, 3, [&](const Item& w) {
      if (std::none_of(w.refs.begin(), w.refs.end(), [&](int64_t r) { return inside.count(r); })) return;
      ways.insert(w.id); wanted.insert(w.refs.begin(), w.refs.end()); ++many[1];
      sep(); std::fprintf(o, "{\"type\":\"way\",\"id\":%lld,\"nodes\":[", (long long)w.id);
      for (size_t i = 0; i < w.refs.size(); ++i) std::fprintf(o, i ? ",%lld" : "%lld", (long long)w.refs[i]);
      std::fputc(']', o); tagsOut(o, B, w.tags); std::fputc('}', o);
    });
    items(B, 4, [&](const Item& r) {
      if (r.refs.size() != r.kinds.size() || r.refs.size() != r.roles.size()) bad("members do not pair up");
      bool near = false;
      for (size_t i = 0; i < r.refs.size() && !near; ++i) near = r.kinds[i] == 0 ? inside.count(r.refs[i]) : r.kinds[i] == 1 && ways.count(r.refs[i]);
      if (!near) return;
      ++many[2]; sep(); std::fprintf(o, "{\"type\":\"relation\",\"id\":%lld,\"members\":[", (long long)r.id);
      static const char* kinds[] = {"node", "way", "relation"};
      for (size_t i = 0; i < r.refs.size(); ++i) {
        std::fprintf(o, "%s{\"type\":\"%s\",\"ref\":%lld,\"role\":", i ? "," : "", kinds[std::min(r.kinds[i], 2u)], (long long)r.refs[i]);
        quote(o, word(B, r.roles[i])); std::fputc('}', o);
      }
      std::fputc(']', o); tagsOut(o, B, r.tags); std::fputc('}', o);
    });
  });
  read(v[1], [&](const Block& B) {
    nodes(B, [&](int64_t id, int64_t la, int64_t lo, const Tags& t) {
      if (!wanted.count(id) && !(in(la, lo) && !t.empty())) return;
      ++many[0]; sep(); std::fprintf(o, "{\"type\":\"node\",\"id\":%lld,\"lat\":%.7f,\"lon\":%.7f", (long long)id, la / 1e9, lo / 1e9);
      tagsOut(o, B, t); std::fputc('}', o);
    });
  });
  std::fputs("\n]}\n", o);
  if (std::fclose(o)) bad("cannot finish the result");
  std::printf("%s: %zu nodes, %zu ways, %zu relations\n", v[2], many[0], many[1], many[2]);
} catch (const std::exception& e) { std::fprintf(stderr, "cut_map: %s\n", e.what()); return 1; }
