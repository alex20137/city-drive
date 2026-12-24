// Reads Content/Data/bucuresti.facts ("FCT1"): what is known of single houses of Bucharest, by OpenStreetMap number. Made by facts/run.sh; the readable form is facts/facts.jsonl.
// Contains OpenStreetMap data, (c) OpenStreetMap contributors, ODbL 1.0. Every value says where it comes from (Who). Used by make_tiles only; no file, or a house that is not in it: everything stays as it was.
#pragma once
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <string_view>

namespace facts {
enum Who : uint8_t { Mapped, Seen, Inferred, Invented };
enum Roof : uint8_t { NoRoof, Flat, Gabled, Hipped, Mansard, Pyramidal, Skillion, HalfHipped, Gambrel, Saltbox, FourSaltbox, Dome, Round, OtherRoof };
enum Wall : uint8_t { NoWall, Glass, Concrete, MetalWall, Brick, Stone, Plaster, Wood, OtherWall };
enum Top : uint8_t { NoTop, Tiles, Sheet, GlassTop, Grass, Gravel, Solar, OtherTop };
enum Has : uint16_t { WallColour = 1, RoofColour = 2, Heritage = 4, Historic = 8, Risky = 16, Poor = 32, Redone = 64, BeingBuilt = 128, Abandoned = 256, Parts = 512, Test = 1024, Conflict = 2048, OddHeight = 4096, NextOutline = 8192, NoHouse = 16384 };
struct House {
  uint32_t name, address, type, first;            // texts (book.text); type: blocks of one type may share one model (facts/block_types.json); first: its points
  uint16_t year, height, has;                     // 0 = not known; height: dm
  uint8_t wall[3], roof[3];                       // sRGB, only with WallColour, RoofColour
  uint8_t storeys, sure, near;                    // with the ground floor, without attic; chance in % that they are right, and right within one
  uint8_t who, from;                              // two bits each: storeys, year, wall colour, roof shape; from: line of sources.json
  uint8_t roofShape, attic, wallMade, roofMade;   // attic: 255 not known
  uint8_t setback, uses, doors, yearLoose, group, cellar, spare;      // setback: how many of the storeys stand back; yearLoose: plus or minus years; group: 1 landmark 2 block 3 main street 4 large 5 small
  Who whoStoreys() const { return Who(who & 3); } Who whoYear() const { return Who(who >> 2 & 3); } Who whoWall() const { return Who(who >> 4 & 3); } Who whoRoof() const { return Who(who >> 6); }
  uint32_t wallRgb() const { return uint32_t(wall[0]) << 16 | uint32_t(wall[1]) << 8 | wall[2]; } uint32_t roofRgb() const { return uint32_t(roof[0]) << 16 | uint32_t(roof[1]) << 8 | roof[2]; }
};
static_assert(sizeof(House) == 44, "the record of facts/tools/merge.py");
struct Point { int32_t x, y; uint32_t kind; uint8_t what; int8_t level; uint16_t gap; };      // cm from the city's origin; kind: text such as "shop=bakery" or, for a door, "main"; what: 0 a use, 1 a door, 2 a use of the whole building (its middle); level: 127 not said; gap: 0 in or on the outline (mapped), else dm to the wall, joined to the nearest house (inferred)
static_assert(sizeof(Point) == 16, "the point of facts/tools/merge.py");

class Book {
 public:
  bool load(const std::string& path) {            // false, and empty, if the file is missing or damaged
    std::ifstream in(path, std::ios::binary); f_.assign((std::istreambuf_iterator<char>(in)), {}); uint32_t h[7] = {}; const auto fail = [&] { *this = Book(); return false; }; if (f_.size() < 32 || f_.compare(0, 4, "FCT1")) return fail(); std::memcpy(h, f_.data() + 4, 28); if (h[0] != 1 || h[2] != sizeof(House) || h[4] != sizeof(Point) || !h[5]) return fail();
    n_ = h[1]; points_ = h[3]; text_ = h[5]; aHouse_ = 32 + size_t(n_) * 8; aPoint_ = aHouse_ + size_t(n_) * sizeof(House); aText_ = aPoint_ + size_t(points_) * sizeof(Point); if (aText_ + text_ != f_.size() || f_.back()) return fail();
    for (uint32_t i = 0; i < n_; ++i) { const House k = get<House>(aHouse_, i); if (k.name >= text_ || k.address >= text_ || k.type >= text_ || size_t(k.first) + k.uses + k.doors > points_ || (i && id(i) <= id(i - 1))) return fail(); } for (uint32_t i = 0; i < points_; ++i) if (get<Point>(aPoint_, i).kind >= text_) return fail();
    return true;
  }
  bool empty() const { return !n_; } uint32_t size() const { return n_; } int64_t id(uint32_t i) const { return get<int64_t>(32, i); } House at(uint32_t i) const { return get<House>(aHouse_, i); }
  bool find(int64_t want, House& k) const { uint32_t lo = 0, hi = n_; while (lo < hi) { const uint32_t m = (lo + hi) / 2; if (id(m) < want) lo = m + 1; else hi = m; } if (lo >= n_ || id(lo) != want) return false; k = at(lo); return true; }
  std::string_view text(uint32_t at) const { return f_.data() + aText_ + at; }      // UTF-8
  template <class F> void points(const House& k, const F& f) const { for (uint32_t i = k.first; i < k.first + k.uses + k.doors; ++i) f(get<Point>(aPoint_, i)); }
 private:
  template <class T> T get(size_t base, uint32_t i) const { T t; std::memcpy(&t, f_.data() + base + size_t(i) * sizeof(T), sizeof t); return t; }
  std::string f_; uint32_t n_ = 0, points_ = 0, text_ = 0; size_t aHouse_ = 0, aPoint_ = 0, aText_ = 0;
};
inline Book book;                                 // filled by make_tiles for Bucharest, empty for every other city

// ---------------------------------------------------------------- for houses.h. Fields that a version of core/citygen does not have are left out.
inline bool window(std::string_view k) { return k.starts_with("shop=") || k.starts_with("craft=") || k == "amenity=restaurant" || k == "amenity=cafe" || k == "amenity=bar" || k == "amenity=pub" || k == "amenity=fast_food" || k == "amenity=pharmacy" || k == "amenity=bank" || k == "amenity=casino" || k == "amenity=bureau_de_change" || k == "amenity=ice_cream" || k == "amenity=post_office" || k == "amenity=gambling" || k == "office=estate_agent" || k == "office=insurance" || k == "office=travel_agent" || k == "tourism=hotel"; }      // what stands behind a shop window
// while the houses are read: only what is mapped or seen, so it goes before every rule and every street profile
template <class Building> bool apply(Building& b, House& k) {
  if (!book.find(b.id, k)) return false;
  if (k.storeys && k.whoStoreys() <= Seen) { b.levels = k.storeys; b.fromHeight = false; }
  if (k.year) b.year = k.year;
  b.heritage |= (k.has & Heritage) != 0; b.historic |= (k.has & Historic) != 0; b.poor |= (k.has & Poor) != 0; b.risky |= (k.has & Risky) != 0;
  if constexpr (requires { b.roofKind; }) { if (k.roofMade == Tiles) b.roofKind = 1; else if (k.roofMade == Sheet) b.roofKind = 2; }
  if constexpr (requires { b.redoneSet; }) { if (k.has & Redone) b.redoneSet = 1; }
  if constexpr (requires { b.paint; }) { if (k.has & WallColour) b.paint = k.wallRgb(); }
  return true;
}
// before analyse(): storeys worked out for those who still have none, and the shops. A list of shops that is already there stays.
template <class Town> void finish(Town& t, size_t& known, size_t& worked, size_t& shops) {
  if (book.empty()) return; const bool own = t.shops.empty();
  for (auto& b : t.b) { House k; if (!book.find(b.id, k)) continue; ++known; if (!b.levels && k.storeys) { b.levels = k.storeys; b.fromHeight = true; ++worked; }
    if (own && !(k.has & NextOutline)) book.points(k, [&](const Point& p) { if (p.what == 1 || (p.level != 127 && p.level != 0) || !window(book.text(p.kind))) return; auto s = b.p[0]; s.x = p.x / 100.; s.y = p.y / 100.; t.shops.push_back(s); ++shops; }); }
}
}  // namespace facts
