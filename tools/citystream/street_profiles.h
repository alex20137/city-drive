// Reads Content/Data/bucuresti.streets ("SPR1"): the look of every named street of Bucharest, stretch by stretch, and of every house on it.
// Made by streets/profiles/tools/make.sh from OpenStreetMap ((c) OpenStreetMap contributors, ODbL 1.0) and from rules; every value says where it comes from (Who).
// Used by make_tiles only; the game never opens the file. No file, or a street or house that is not in it: everything stays as the rules had it.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <string_view>
#include <vector>

namespace streets {
enum Who : uint8_t { Mapped, Seen, Inferred, Invented };
enum Family : uint8_t { Vagon, Merchant, Eclectic, NeoRomanian, Mediterranean, Cube, InterwarBlock, Parcel, Fifties, Slab4, Slab10, Tower10, Panel10, Front80, Civic, YardHouse, Redone, Villa90, Villa20, Infill, NewEstate, Office, OldPublic, School, Hall, Small, Church, Families };
enum Group : uint8_t { OldTown, Interwar, LowHouses, Blocks, CivicCentre, New, Halls, Groups };                     // which palette a family takes
enum Fence : uint8_t { NoFence, WroughtIron, ConcretePanels, SheetMetal, SteelBars, WireMesh, WoodSlats, BrickAndIron, RenderedWall, HedgeAndRail, LawnRail, GreySlats };
enum Pave : uint8_t { Asphalt, SmallBlocks, SquareSlabs, Granite, OldSlabs, Earth, StripedBlocks };
enum Post : uint8_t { NoPost, CastBollard, ConcreteBall, SteelPost, Chain, ConcreteBlock };
enum Lamp : uint8_t { ConcretePole, SteelPole, Ornamental, TwoArms, LawnLamp };
enum Park : uint8_t { NoParking, AlongKerb, HalfOnPavement, NoseIn, InYards };
enum Wire : uint8_t { NoWires, FewCables, Bundles, Tangles };
enum Tree : uint8_t { NoTree, Linden, Plane, Ash, Maple, BoxElder, HorseChestnut, Plum, Elm, Acacia, Catalpa, Mulberry, Poplar, Birch, Oak, Conifer, Willow, GoldenRain, TreeOfHeaven, Trees };
enum Shape : uint8_t { Round, Wide, Little, Slim, Needles };                                                        // for models that do not know the kind
struct Kind { uint8_t what, share; };                                                                              // share of 255
struct Rgb { uint8_t r, g, b; uint32_t hex() const { return uint32_t(r) << 16 | uint32_t(g) << 8 | b; } };

struct Stretch {                                // shares and amounts are 0..255 unless said otherwise
  uint8_t cls, group, floorsLow, floorsUsual, floorsHigh;       // class of the street as in the packed map; group of most houses; floors: a sixth lie below the first, an eighth above the last
  uint8_t era[7];                               // before 1920, -1947, -1959, -1977, -1989, -2007, since
  Kind family[6];                               // 255 = none
  Rgb wall[Groups][4];                          // wall colours by group, commonest first
  int8_t light;                                 // the whole street a little lighter or darker, half percents
  uint8_t wear, redone;                         // redone: insulated and repainted houses
  uint8_t roof[3], roofColour[3];               // flat, tiles, sheet metal; number in kRoof
  uint8_t closedBalconies, ironBalconies, openBalconies, awnings;
  uint8_t setback, gardens, built;              // setback: back of the pavement to the house, dm; gardens: houses with a front garden; built: how much of both sides is houses
  uint8_t fence[2], fenceSecond, fenceHeight, fenceColour;      // fenceHeight: 2 cm; colour: number in kFence
  uint8_t shops; Kind shop[5];                  // shops: share of the fronts; kinds: order of SHOPS in tools/know.py
  uint8_t tree[2], treeSecond, treeStep, treeHeight, treeEven;  // treeStep: quarter metres between trees on one side, 0 = none; height: dm
  uint8_t pave, road, rough;                    // road: 0 asphalt 1 concrete 2 setts 3 paving 4 unpaved
  uint8_t post, posts, lamp, lampStep, park, parked, wire, carries;   // lampStep: m; carries: 1 poles with cables, 2 tram, 4 trolleybus
  uint8_t bins, bags, coolers, dishes, graffiti, benches, kiosks, hoardings, flowers, vines;
  uint8_t who[2];
  Who whoTrees() const { return Who(who[0] & 3); } Who whoTreeKind() const { return Who(who[0] >> 2 & 3); } Who whoShops() const { return Who(who[0] >> 4 & 3); } Who whoFloors() const { return Who(who[0] >> 6); }
  Who whoFence() const { return Who(who[1] & 3); } Who whoColour() const { return Who(who[1] >> 2 & 3); } Who whoParking() const { return Who(who[1] >> 4 & 3); } Who whoRoad() const { return Who(who[1] >> 6); }
  static double part(uint8_t v) { return v / 255.; }
};
static_assert(sizeof(Stretch) == 169, "the record of tools/profiles.py");
struct House { uint16_t stretch; uint8_t floors, family, bits, r, g, b, wear, roof, seed, shop;
  int era() const { return bits & 7; } Who whoFloors() const { return Who(bits >> 3 & 3); } Who whoFamily() const { return Who(bits >> 5 & 3); } bool redone() const { return bits >> 7; }
  int roofKind() const { return roof & 3; } int roofColour() const { return roof >> 2 & 7; } Who whoColour() const { return Who(roof >> 5 & 3); } int shops() const { return shop & 15; } bool shopFront() const { return shop >> 4 & 1; } uint32_t wall() const { return uint32_t(r) << 16 | uint32_t(g) << 8 | b; } };
static_assert(sizeof(House) == 12, "the record of tools/profiles.py");

// House paint fades and gets dusty: a colour out of the rules may only be so strong (blue least of all, brick red most). Colours seen on a photo come from the facts table and are not touched. INVENTED limits.
inline uint32_t calm(uint32_t rgb) {
  const double c[3] = {double(rgb >> 16 & 255), double(rgb >> 8 & 255), double(rgb & 255)}, hi = std::max({c[0], c[1], c[2]}), lo = std::min({c[0], c[1], c[2]}); if (hi < 1 || !rgb) return rgb;
  const double most = c[2] >= hi ? .055 : c[1] >= hi ? .08 : c[0] - c[1] > .6 * (c[0] - lo) ? .36 : .33, is = (hi - lo) / hi; if (is <= most) return rgb;
  const double k = most / is; uint32_t o = 0; for (double v : c) o = o << 8 | uint32_t(hi - (hi - v) * k + .5); return o;
}
constexpr uint32_t kRoof[3][6] = {{0x5F5E5B, 0x84827C, 0x5F5E5B, 0x84827C, 0x5F5E5B, 0x84827C}, {0x8A4A35, 0xA2523A, 0x6B4437, 0x574A45, 0x8A4A35, 0xA2523A}, {0x8B9093, 0x7D5240, 0x8C3A32, 0x5B4038, 0x4C6352, 0x5E6266}};
constexpr uint32_t kFence[7] = {0x2B2D2C, 0x4C3A2C, 0x3F5A45, 0x8B8D8C, 0x6D3A2E, 0xC9C6BD, 0x32465A};
// the family in the words of core/citygen: Style of today's kit (255: leave it to the rules), and Fam of the new building maker (0: leave it to the rules)
inline uint8_t style(uint8_t family) { constexpr uint8_t k[Families] = {4, 4, 4, 3, 3, 2, 2, 6, 2, 5, 5, 5, 5, 5, 2, 6, 6, 7, 7, 7, 7, 8, 9, 9, 255, 1, 0}; return family < Families ? k[family] : 255; }
inline uint8_t maker(const House& h) {
  enum { None, Mag, Ibl, Neo, Ecl, Cot, Wag, Fif, Six, Pan, Uni, Bou, Ins, Inf, Gla, Yrd, Red, Vl0 }; const int n = h.floors;
  switch (h.family) {
    case Vagon: return n <= 2 ? Wag : Ecl; case Merchant: case Eclectic: return n <= 4 ? Ecl : Ibl; case NeoRomanian: return n <= 4 ? Neo : Ibl; case Mediterranean: return n <= 4 ? Cot : Ibl;
    case Cube: return n >= 3 ? Ibl : Cot; case InterwarBlock: return n >= 6 ? Mag : Ibl; case Parcel: return n == 1 ? Wag : Cot; case Fifties: return n >= 3 ? Fif : Cot;
    case Slab4: case Slab10: case Tower10: return h.redone() ? Ins : n < 4 ? Fif : Six; case Panel10: return h.redone() ? Ins : Pan; case Front80: return n >= 6 ? Bou : Pan; case Civic: return n >= 7 ? Uni : Bou;
    case YardHouse: return n <= 2 ? Yrd : Cot; case Redone: return n <= 3 ? Red : Inf; case Villa90: case Villa20: return n <= 3 ? Vl0 : Inf; case Infill: case NewEstate: return Inf; case Office: return n >= 4 ? Gla : Inf;
    case OldPublic: return n <= 4 ? Ecl : Mag; case School: return n >= 3 ? Fif : None; default: return None; }
}
inline Shape shape(uint8_t tree) { constexpr Shape k[Trees] = {Round, Round, Wide, Round, Round, Round, Round, Little, Round, Wide, Wide, Round, Slim, Slim, Round, Needles, Round, Little, Wide}; return tree < Trees ? k[tree] : Round; }

class Book {
 public:
  bool load(const std::string& path) {          // false, and empty, if the file is missing or damaged
    std::ifstream in(path, std::ios::binary); f_.assign((std::istreambuf_iterator<char>(in)), {}); uint32_t h[8] = {}; const auto fail = [&] { *this = Book(); return false; }; if (f_.size() < 36 || f_.compare(0, 4, "SPR1")) return fail(); std::memcpy(h, f_.data() + 4, 32); if (h[0] != 2 || h[6] < sizeof(Stretch)) return fail();
    names_ = h[1]; stretches_ = h[2]; points_ = h[3]; houses_ = h[4]; size_ = h[6]; aName_ = 36; aSpan_ = aName_ + size_t(names_) * 16; aLook_ = aSpan_ + size_t(stretches_) * 8; aPoint_ = aLook_ + size_t(stretches_) * size_; aId_ = aPoint_ + size_t(points_) * 4; aHouse_ = aId_ + size_t(houses_) * 8; aText_ = aHouse_ + size_t(houses_) * sizeof(House);
    if (aText_ + h[5] != f_.size()) return fail();
    for (uint32_t i = 0; i < names_; ++i) { const Name n = get<Name>(aName_, i); if (size_t(n.text) + n.length > h[5] || size_t(n.first) + n.count > stretches_) return fail(); } for (uint32_t i = 0; i < stretches_; ++i) { const Span s = get<Span>(aSpan_, i); if (size_t(s.first) + s.count > points_) return fail(); }
    return true;
  }
  bool empty() const { return !stretches_; } uint32_t stretches() const { return stretches_; } uint32_t houses() const { return houses_; }
  // Which stretch of the street called `name` (as in the map, UTF-8) runs nearest to x, y (metres from the city's origin)? -1: the street is not in the book, or none of it within `reach`.
  int find(std::string_view name, double x, double y, double reach = 400) const {
    uint32_t lo = 0, hi = names_; while (lo < hi) { const uint32_t m = (lo + hi) / 2; if (text(m) < name) lo = m + 1; else hi = m; } if (lo >= names_ || text(lo) != name) return -1;
    const Name n = get<Name>(aName_, lo); double best = reach * reach; int at = -1; for (uint32_t i = n.first; i < n.first + n.count; ++i) { const Span s = get<Span>(aSpan_, i); for (uint32_t k = s.first; k < s.first + s.count; ++k) { int16_t p[2]; std::memcpy(p, f_.data() + aPoint_ + size_t(k) * 4, 4); const double d = (p[0] - x) * (p[0] - x) + (p[1] - y) * (p[1] - y); if (d < best) { best = d; at = int(i); } } } return at;
  }
  Stretch look(int stretch) const { Stretch s; std::memcpy(&s, f_.data() + aLook_ + size_t(stretch) * size_, sizeof s); return s; }
  bool house(int64_t id, House& h) const { uint32_t lo = 0, hi = houses_; while (lo < hi) { const uint32_t m = (lo + hi) / 2; if (get<int64_t>(aId_, m) < id) lo = m + 1; else hi = m; } if (lo >= houses_ || get<int64_t>(aId_, lo) != id) return false; h = get<House>(aHouse_, lo); return true; }
  // for checks: every name with its stretches
  template <class F> void each(const F& f) const { for (uint32_t i = 0; i < names_; ++i) { const Name n = get<Name>(aName_, i); f(text(i), int(n.first), int(n.count)); } }
 private:
  struct Name { uint32_t text, length, first, count; }; struct Span { uint32_t first, count; };
  template <class T> T get(size_t base, uint32_t i) const { T t; std::memcpy(&t, f_.data() + base + size_t(i) * sizeof(T), sizeof t); return t; }
  std::string_view text(uint32_t i) const { const Name n = get<Name>(aName_, i); return std::string_view(f_).substr(aText_ + n.text, n.length); }
  std::string f_; uint32_t names_ = 0, stretches_ = 0, points_ = 0, houses_ = 0, size_ = 0; size_t aName_ = 0, aSpan_ = 0, aLook_ = 0, aPoint_ = 0, aId_ = 0, aHouse_ = 0, aText_ = 0;
};
inline Book book;                               // filled by make_tiles for Bucharest, empty for every other city

// ---------------------------------------------------------------- for houses.h; works with today's core/citygen and with the building maker's (what a version does not have is left out)
template <class Building> bool dress(Building& b, House& h) {       // before analyse(): floors, family, colour, wear, shop front
  if (!book.house(b.id, h)) return false;
  using Style = decltype(b.given); const uint8_t s = style(h.family); const bool plain = h.family == Small || h.family == Church || h.family == Hall;
  if (h.whoFloors() == Seen) { b.levels = h.floors; b.fromHeight = false; }              // counted on a photo: wins over the map
  else if (!b.levels && !(h.family == Small || h.family == Church)) { b.levels = h.floors; b.fromHeight = true; }
  // Cotroceni is a mixture of neo-Romanian houses, villas of the 1930s and modernist cubes (survey/FAMILIES.md, seen); the profile's rules give it as many stucco town houses as the centre. Two in three of those that nobody knows become one of the others (invented).
  if constexpr (requires { b.p[0].x; }) if (h.family == Eclectic && h.whoFamily() >= Inferred && !b.p.empty() && std::hypot(b.p[0].x + 2580, b.p[0].y + 1500) < 1050) { const uint32_t k = uint32_t(uint64_t(b.id) * 0x9E3779B97F4A7C15ULL >> 40) % 100; if (k < 66) h.family = k < 26 ? NeoRomanian : k < 46 ? Mediterranean : Cube; }
  if (s != 255) b.given = Style(style(h.family));
  if constexpr (requires { b.fam; }) if (!plain && !int(b.fam)) b.fam = decltype(b.fam)(maker(h));
  if constexpr (requires { b.paint; }) { if (!plain) { b.paint = calm(h.wall()); b.wearSet = h.wear; b.redoneSet = h.redone(); } b.shopHabit = h.shopFront(); b.roofKind = uint8_t(h.roofKind()); }
  return true;
}
template <class Town, class Road> void number(Town& t, Road& r, std::string_view name) {   // the building maker's per-street choices: one number and one set of shares and colours per stretch
  if constexpr (requires { r.street; t.looks; }) {
    if (book.empty() || name.empty() || r.p.empty()) return; const auto m = r.p[r.p.size() / 2]; const int at = book.find(name, m.x, m.y); if (at < 0) return; r.street = uint32_t(at) + 1; auto& l = t.looks[r.street]; if (l.colours) return;
    const Stretch s = book.look(at); if constexpr (requires { l.shops; }) l.shops = float(Stretch::part(s.shops)); for (const Kind& k : s.family) if (k.what < Families) { House h{}; h.family = k.what; h.floors = s.floorsUsual; l.share[maker(h)] += float(Stretch::part(k.share)); } l.share[0] = 0; for (const Rgb& c : s.wall[std::min<uint8_t>(s.group, Groups - 1)]) l.colour[l.colours++] = calm(c.hex());
  }
}
}  // namespace streets
