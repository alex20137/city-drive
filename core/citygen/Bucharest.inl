// Bucharest's own houses: seventeen families (fourteen and, after survey/FAMILIES.md, yard house, redone low house, plain villa), each with its own parts (tools of the maker: streets/maker/lib/fam_a.py, fam_b.py, fam_c.py). No part is shared with Milan.
// Included by Buildings.cpp, after pieces(), boxes() and roof(); everything here is reached through those functions when Building::fam is set.
// Sizes: inferred from how these kinds of houses are built. Which house gets which family: mapped where the tags say it, else inferred or invented (Building::whoStyle).
namespace {
using Q = Part;
struct Range { double a, b; };
struct FamRule {
  const char* name; Range g, h; int under; double margin; uint8_t body; int lo, hi;                 // ground storey, storey height, levels in the ground piece, plain strip at the ends, number for afar, usual levels
  Q win, small, deep, closed, bal, bow, stair, ground, shop, door, gate, corner, cornerFoot, top, gable; const char* pat[4]; int pats; double shut, ac; int roof;   // roof: 0 flat, 1 pitched
  uint32_t tint[8]; double wear; uint8_t surface[4], trim[4], base[4];
};
constexpr Q no = Part::Count;
// Columns: W window, K small windows, R ribbon window, L loggia, B balcony, Y bay window, C balcony running through, _ plain wall.
const FamRule kFam[] = {
  {"none", {3, 3}, {3, 3}, 1, .5, 8, 1, 1, no, no, no, no, no, no, no, no, no, no, no, no, no, no, no, {"W", "W", "W", "W"}, 1, 0, 0, 0, {0}, .3, {0}, {0}, {0}},
  {"mag", {4.3, 4.9}, {3.0, 3.25}, 1, .35, 4, 5, 12, Q::mag_win, no, no, no, Q::mag_box, no, no, Q::fif_gw, Q::mag_shop, Q::mag_door, no, Q::mag_cor, Q::mag_corg, Q::mag_top, no, {"WBWW", "RRC", "CCCW", "RWRB"}, 4, .2, .22, 0, {0xbdb5a4, 0xb3ab9a, 0xaaa394, 0xc4bba8, 0xa79e8e, 0xb8ac95, 0xb5b1a6, 0xbeb199}, .5, {0, 1, 5, 1}, {0, 1, 0, 3}, {2, 1, 3, 4}},
  {"ibl", {3.3, 3.6}, {2.95, 3.2}, 1, .4, 4, 3, 6, Q::ibl_win, no, no, no, Q::ibl_bal, Q::ibl_bow, no, Q::ibl_gw, Q::fif_shop, Q::ibl_door, Q::ecl_gate, Q::ibl_cor, no, Q::ibl_top, no, {"WYW", "BWY", "WBW", "YWW"}, 4, .3, .2, 0, {0xd0c5ad, 0xc2b69c, 0xd9cfb8, 0xb8b0a2, 0xc9b492, 0xc4c1b6, 0xcfb59a, 0xb4b7ac}, .52, {0, 1, 1, 0}, {0, 0, 1, 3}, {0, 0, 1, 3}},
  {"neo", {3.5, 3.8}, {3.3, 3.6}, 1, .5, 2, 1, 4, Q::neo_win, no, no, no, Q::neo_bal, Q::neo_log, no, Q::neo_gw, no, Q::neo_porch, no, no, no, Q::neo_eave, no, {"WYB", "WBW", "YW", "BWW"}, 4, 0, .06, 1, {0xe2dccb, 0xd9cdb2, 0xd2c8b6, 0xe6dfd2, 0xcdbf9f, 0xc9c5b9, 0xdccaa8, 0xd8d5ca}, .42, {0, 1, 0, 0}, {1, 1, 0, 3}, {0, 1, 0, 1}},
  {"ecl", {4.0, 4.5}, {3.75, 4.15}, 1, .35, 3, 1, 4, Q::ecl_win, no, no, no, Q::ecl_bal, no, no, Q::ecl_gw, Q::ecl_shop, Q::ecl_door, Q::ecl_gate, Q::ecl_cor, Q::ecl_corg, Q::ecl_top, no, {"WWB", "WBW", "WW", "BWWW"}, 4, 0, .1, 1, {0xd8c79f, 0xcbb689, 0xdccfb8, 0xb9b09c, 0xd2ac86, 0xb3b8a6, 0xc7a47c, 0xc9c6bb}, .58, {0, 0, 1, 0}, {0, 1, 3, 0}, {0, 0, 1, 0}},
  {"cot", {3.2, 3.5}, {3.05, 3.35}, 1, .45, 2, 1, 4, Q::cot_win, no, no, no, Q::ibl_bal, Q::cot_ver, no, Q::cot_gw, no, Q::cot_door, no, no, no, Q::cot_eave, no, {"WY", "WWY", "YW", "WBW"}, 4, .25, .1, 1, {0xd9ceb2, 0xcfbf9d, 0xe0d8c6, 0xc8b28e, 0xbfc2b2, 0xd6b89a, 0xcac3b4, 0xddc9a4}, .42, {0, 1, 0, 1}, {0, 1, 3, 3}, {1, 0, 3, 0}},
  {"wag", {3.5, 4.0}, {3.3, 3.6}, 1, .3, 1, 1, 2, Q::wag_win, no, no, no, no, no, no, Q::wag_win, Q::wag_shop, Q::wag_door, no, no, no, Q::wag_top, no, {"W", "W", "W", "W"}, 1, 0, .1, 1, {0xd6c9a6, 0xcdb58a, 0xc9c2b0, 0xbecbb6, 0xd9b99a, 0xb7c3c6, 0xdcd3bd, 0xc7a98c}, .55, {0, 1, 0, 0}, {0, 3, 3, 0}, {0, 0, 0, 1}},
  {"fif", {3.8, 4.2}, {3.0, 3.2}, 1, .45, 7, 3, 9, Q::fif_win, no, Q::fif_log, no, Q::fif_bal, no, no, Q::fif_gw, Q::fif_shop, Q::fif_door, Q::fif_gate, no, no, Q::fif_top, no, {"WWB", "BWW", "WWLW", "WBWW"}, 4, .3, .2, 0, {0xc9bd9f, 0xbcae90, 0xd2c5a6, 0xb0a996, 0xc6a987, 0xbab6a8, 0xd0b795, 0xa9a698}, .5, {1, 1, 0, 1}, {0, 1, 1, 0}, {0, 3, 1, 0}},
  {"six", {3.0, 3.25}, {2.7, 2.8}, 1, .15, 5, 4, 11, Q::six_win, Q::six_kit, Q::six_log, Q::six_clo, no, no, Q::six_st, Q::six_gw, Q::pan_shop, Q::six_door, no, no, no, Q::six_top, Q::six_gab, {"WLLW", "LWKL", "WLKW", "LLWW"}, 4, .76, .3, 0, {0xb6b0a0, 0xc2bba8, 0xa9a89f, 0xbfae92, 0xb3b7ae, 0xcabf9f, 0xada392, 0xb9a590}, .5, {2, 4, 1, 4}, {2, 3, 0, 2}, {0, 0, 3, 0}},
  {"pan", {3.1, 3.35}, {2.7, 2.8}, 1, .1, 5, 5, 12, Q::pan_win, Q::pan_kit, Q::pan_log, Q::pan_clo, no, no, Q::pan_st, Q::pan_gw, Q::pan_shop, Q::pan_door, no, no, no, Q::pan_top, Q::pan_gab, {"WLKW", "LWWK", "LLW", "WKLW"}, 4, .8, .34, 0, {0xa9a69c, 0xb3ab9a, 0x9d9d97, 0xbcb09a, 0xaf9f8b, 0x9da09b, 0xc0b8a2, 0xa89f94}, .55, {2, 2, 4, 2}, {2, 2, 0, 2}, {0, 3, 0, 0}},
  {"uni", {6.4, 6.9}, {2.9, 3.05}, 2, .2, 5, 7, 12, Q::uni_win, no, Q::uni_bal, Q::uni_clo, no, Q::uni_bay, no, Q::uni_win, Q::uni_arc, Q::uni_door, no, Q::uni_cor, no, Q::uni_top, no, {"WYWL", "LWWY", "YWLW", "WWL"}, 4, .35, .3, 0, {0xd2c9b4, 0xc8bea8, 0xddd5c3, 0xbdb4a1, 0xcdbd9c, 0xc4c0b4, 0xd6c7a8, 0xb8b3a6}, .38, {5, 0, 1, 5}, {1, 0, 1, 3}, {4, 1, 3, 4}},
  {"bou", {4.2, 4.6}, {2.75, 2.9}, 1, .2, 5, 6, 13, Q::bou_win, no, Q::bou_log, Q::bou_clo, no, Q::bou_bay, no, Q::pan_gw, Q::bou_shop, Q::bou_door, no, no, no, Q::bou_top, no, {"LWYW", "YLW", "WLLW", "LYWW"}, 4, .62, .36, 0, {0xc4b69a, 0xb9a88c, 0xcfc6b2, 0xae9a80, 0xb7b2a5, 0xc79f7c, 0xa9a89e, 0xd0bd98}, .48, {1, 0, 4, 1}, {11, 8, 10, 11}, {0, 3, 4, 2}},
  {"ins", {3.1, 3.35}, {2.7, 2.8}, 1, .15, 5, 4, 12, Q::ins_win, Q::ins_kit, Q::ins_log, Q::ins_clo, no, no, Q::ins_st, Q::ins_gw, Q::pan_shop, Q::ins_door, no, no, no, Q::ins_top, Q::ins_gab, {"WLKW", "LWWK", "LLW", "WLLW"}, 4, .72, .26, 0, {0xe3d9bf, 0xe0c79c, 0xcdd5c4, 0xe6dfd0, 0xdcb99c, 0xc7cfd4, 0xe2cf8f, 0xd3cbc0}, .1, {0, 0, 0, 0}, {4, 5, 3, 6}, {0, 3, 0, 2}},
  {"inf", {3.25, 3.5}, {2.85, 3.0}, 1, .3, 10, 2, 9, Q::inf_win, no, no, no, Q::inf_bal, no, no, Q::inf_gar, Q::inf_shop, Q::inf_door, no, no, no, Q::inf_top, no, {"WB", "BWB", "WWB", "BW"}, 4, .15, .18, 0, {0xe6e0d2, 0xd3bfa0, 0xe9e6df, 0xc3a58c, 0xb4b8ba, 0xdccdae, 0xd9d3c6, 0xb9c0b4}, .1, {0, 0, 5, 0}, {3, 3, 7, 0}, {0, 3, 2, 4}},
  {"gla", {4.6, 5.0}, {3.55, 3.8}, 1, .08, 6, 4, 30, Q::gla_cur, no, no, no, no, no, no, Q::gla_gf, Q::gla_gf, Q::gla_door, no, Q::gla_cor, no, Q::gla_top, no, {"W", "W", "W", "W"}, 1, 0, 0, 0, {0x7d8486, 0x6a757b, 0x8f9390, 0x5f6a70, 0x9a968c, 0x747a78, 0x858c94, 0x6e6a62}, .06, {5, 5, 5, 5}, {3, 1, 7, 3}, {2, 3, 2, 4}},
  {"yrd", {3.2, 3.5}, {2.9, 3.0}, 1, .3, 1, 1, 2, Q::yrd_win, no, no, no, no, no, no, Q::yrd_win, Q::wag_shop, Q::yrd_door, no, no, no, Q::yrd_top, no, {"W", "W", "W", "W"}, 1, 0, .14, 1, {0xd3c59c, 0xc3cbb0, 0xaeaca4, 0xd8cdb0, 0xbfb59e, 0xb8bfae, 0xcdb795, 0xc4c1b8}, .5, {0, 0, 1, 0}, {0, 3, 0, 1}, {0, 1, 0, 3}},
  {"red", {3.1, 3.2}, {2.9, 3.0}, 1, .3, 1, 1, 3, Q::red_win, no, no, no, Q::inf_bal, no, no, Q::red_win, Q::inf_shop, Q::red_door, no, no, no, Q::red_top, no, {"W", "WB", "W", "WWB"}, 4, 0, .3, 1, {0xe6e3da, 0xdcd8cc, 0xe4d8b8, 0xd3d5d3, 0xe0cdb4, 0xcfd6c8, 0xebe8e0, 0xc9c7c2}, .15, {0, 0, 0, 0}, {3, 0, 3, 9}, {3, 2, 0, 4}},
  {"vl0", {3.0, 3.1}, {2.9, 2.95}, 1, .3, 10, 1, 3, Q::vl0_win, no, no, no, Q::inf_bal, no, no, Q::vl0_win, Q::inf_shop, Q::vl0_door, no, no, no, Q::inf_top, no, {"WB", "BW", "WBW", "W"}, 4, 0, .2, 0, {0xe9e7e2, 0xdedcd6, 0xc9c9c6, 0xe4dfd4, 0xb4b4b1, 0xebeae6, 0xd2ccc0, 0xa3a4a3}, .1, {0, 0, 0, 0}, {3, 3, 9, 3}, {3, 2, 4, 3}},
};
static_assert(sizeof kFam / sizeof *kFam == size_t(Fam::Count));
const FamRule& fam(const Building& b) { return kFam[size_t(b.fam)]; }

// ---------------------------------------------------------------- what is known of single houses
struct Seen { int64_t id; Fam fam; int back; };
constexpr Seen kSeen[] = {
#include "BucharestFacts.inl"
};
const Seen* seenIn(int64_t id) { const auto* e = std::end(kSeen); const auto* k = std::lower_bound(std::begin(kSeen), e, id, [](const Seen& s, int64_t v) { return s.id < v; }); return k != e && k->id == id ? k : nullptr; }
template <class B> const Seen* seen(const B& b) { if constexpr (requires { b.backSet; }) return nullptr; else return seenIn(b.id); }      // with the survey's own reader (Building::backSet) in, that one speaks and this list is silent

// ---------------------------------------------------------------- which family
struct Spot2 { double x, y, r; };                                       // metres from the middle of Piata Romana, x east, y north; circles drawn by hand from general knowledge (inferred)
constexpr Spot2 kCotroceni{-2580, -1500, 950}, kTaberei{-5300, -2900, 1700};
bool in(const Spot2& s, V2 p) { return std::hypot(p.x - s.x, p.y - s.y) < s.r; }
bool unirii(V2 p) { return p.x > -900 && p.x < 2500 && std::fabs(p.y + 2130 + (p.x) * .035) < 190; }  // the axis from the Parliament to Piata Alba Iulia
bool suits(Fam f, const Building& b) { const FamRule& r = kFam[size_t(f)]; return b.lv >= r.lo && b.lv <= r.hi + 2 && (f != Fam::Uni || b.area > 250) && (f != Fam::Six && f != Fam::Pan && f != Fam::Ins && f != Fam::Bou ? true : b.area > 130); }
Fam familyOf(const Town& t, const Building& b) {
  if (b.style == Style::Special || b.style == Style::Small || b.style == Style::Count) return Fam::None;
  const double r = unit(mix(uint64_t(b.id), 200)), q = unit(mix(uint64_t(b.id), 201)); const int lv = b.lv;
  if (const auto k = t.looks.find(b.street); k != t.looks.end()) {      // the street has a look of its own: its shares, among the families that this house can be
    double all = 0; for (int i = 1; i < int(Fam::Count); ++i) if (suits(Fam(i), b)) all += k->second.share[i];
    if (all > 0) { double x = r * all; for (int i = 1; i < int(Fam::Count); ++i) if (suits(Fam(i), b)) { x -= k->second.share[i]; if (x <= 0) return Fam(i); } }
  }
  const bool tower = lv >= 4 && b.area > 160, long_ = b.len > 1.8 * b.wid;
  switch (b.style) {
    case Style::Mod: if (lv >= 6) return b.party < .12 && r < .35 ? Fam::Fif : Fam::Mag; return b.party < .15 && r < .3 && lv >= 3 ? Fam::Fif : lv >= 3 ? Fam::Ibl : Fam::Cot;
    case Style::Ecl: return lv <= 2 && ((long_ && b.wid < 11) || (lv == 1 && r < .6)) ? Fam::Wag : lv >= 5 ? Fam::Mag : Fam::Ecl;
    case Style::Neo: if (lv == 1 && long_ && r < .6) return Fam::Wag; if (lv >= 5) return Fam::Ibl; return in(kCotroceni, b.c) ? (r < .66 ? Fam::Cot : r < .9 ? Fam::Neo : Fam::Ibl) : r < .3 ? Fam::Neo : r < .62 ? Fam::Cot : r < .8 && lv >= 2 ? Fam::Ibl : Fam::Ecl;
    case Style::Out: if (lv >= 4) return Fam::Inf; if (lv == 1) return r < .25 && b.len > 1.8 * b.wid && b.wid < 11 ? Fam::Wag : r < .75 ? Fam::Yrd : Fam::Red; return r < .4 ? Fam::Cot : r < .75 ? Fam::Red : r < .9 ? Fam::Vl0 : Fam::Ibl;
    case Style::Pan:
      if (!tower) return Fam::Inf;
      if (unirii(b.c) && lv >= 7) return Fam::Uni;
      if (b.year >= 1981 && b.road >= 2 && lv >= 6) return Fam::Bou;
      if (q < .30) return Fam::Ins;
      if (b.year > 0 ? b.year < 1970 : in(kTaberei, b.c) ? r < .8 : lv <= 5 && r < .3) return lv <= 13 ? Fam::Six : Fam::Pan;
      return b.year <= 0 && b.road >= 2 && lv >= 8 && b.ring < 5.5 && r < .5 ? Fam::Bou : Fam::Pan;
    case Style::New: return lv <= 3 && b.party < .3 ? Fam::Vl0 : Fam::Inf;
    case Style::Glass: case Style::Tow: return lv >= 4 ? Fam::Gla : Fam::Inf;
    case Style::Pub: return Fam::Fif;
    default: return lv >= 6 ? Fam::Pan : Fam::Ecl;
  }
}

// ---------------------------------------------------------------- one house's choices
struct Plan3 { double g, h; int under, up; bool shops; int back; double depth; const char* pat; Look look; uint32_t street, make; double wear; int attic; };
int among(uint32_t street, uint32_t house, Part p, int few) {           // the street uses a few of the kinds, the house takes one of those
  const int n = info(p).variants; if (n < 2) return 0; few = std::min(few, n); const uint32_t s = mix(street, 300 + uint32_t(p)); int step = 1 + int((s >> 8) % uint32_t(n - 1)); while (std::gcd(step, n) != 1) step = step % (n - 1) + 1;
  return int((s % uint32_t(n) + uint32_t(step) * (house % uint32_t(few))) % uint32_t(n));
}
// Upper storeys set back by d behind the street fronts: how much shorter the wall of line i is up there at its beginning and at its end (less than nothing at an inner corner).
struct Ends { double a = 0, b = 0; bool ok = true; };
bool steps(const Building& b, size_t i) {                               // the street fronts step back, and a side wall that simply carries a front on in a straight line
  const size_t n = b.f.size(); const Line& l = b.f[i]; if (l.kind == Side::Front) return true; if (l.kind != Side::Side || l.seg.empty()) return false;
  for (const size_t j : {(i + 1) % n, (i + n - 1) % n}) { const Line& o = b.f[j]; if (o.kind != Side::Front || o.arc > 0 || o.seg.empty()) continue; const bool after = j == (i + 1) % n; const Edge &e = b.e[size_t(after ? l.seg.back() : o.seg.back())], &g = b.e[size_t(after ? o.seg.front() : l.seg.front())]; if (std::fabs(e.n.x * g.n.y - e.n.y * g.n.x) < .35 && e.n.x * g.n.x + e.n.y * g.n.y > 0) return true; }
  return false;
}
Ends ends(const Building& b, size_t i, double d) {
  const size_t n = b.f.size(); Ends o; const auto off = [&](size_t k) { return steps(b, k) ? d : 0; };
  const auto corner = [&](size_t ip, size_t iq, bool second) { const Line &p = b.f[ip], &q = b.f[iq];   // q follows p; how far along itself the asked one moves
    if (p.arc > 0 || q.arc > 0) return d;                              // the round corner moves inwards both ways
    const Edge &e = b.e[size_t(p.seg.back())], &g = b.e[size_t(q.seg.front())]; const double det = e.n.x * g.n.y - e.n.y * g.n.x, dp = off(ip), dq = off(iq);
    if (std::fabs(det) < .35 && std::fabs(dp - dq) > .01) { o.ok = false; return 0.; } if (std::fabs(det) < .02) return 0.;
    const V2 x{(-dp * g.n.y + dq * e.n.y) / det, (-dq * e.n.x + dp * g.n.x) / det}; return second ? x.x * g.u.x + x.y * g.u.y : -(x.x * e.u.x + x.y * e.u.y); };
  if (b.f[i].seg.empty() || b.f[(i + 1) % n].seg.empty() || b.f[(i + n - 1) % n].seg.empty()) { o.ok = false; return o; }
  o.a = corner((i + n - 1) % n, i, true); o.b = corner(i, (i + 1) % n, false); const double L = b.f[i].L; if (b.f[i].arc <= 0 && (L - o.a - o.b < (steps(b, i) ? 2.4 : .3) || o.a < -3 || o.b < -3)) o.ok = false; return o;
}
bool stepsBack(const Building& b, double d) { for (size_t i = 0; i < b.f.size(); ++i) if (b.f[i].arc <= 0 && !ends(b, i, d).ok) return false; return b.f.size() > 2; }
Plan3 decide3(const Building& b) {
  const FamRule& f = fam(b); Plan3 p{}; const uint64_t id = uint64_t(b.id); const auto u = [&](uint32_t k) { return unit(mix(id, k)); }; p.make = mix(id, 210); p.street = b.street ? b.street : mix(uint64_t(int64_t(b.c.x / 220) * 7919 + int64_t(b.c.y / 220)), 5);
  const auto step = [](double v) { return std::round(v / .05) * .05; }; p.h = step(f.h.a + (f.h.b - f.h.a) * u(211)); p.g = step(f.g.a + (f.g.b - f.g.a) * u(212));
  const bool block = b.lv >= 4 || b.fam == Fam::Uni; p.shops = f.shop != no && (b.set < 14 || b.shops > 0) && (b.shops > 0 || (b.shopHabit >= 0) ? b.shops > 0 || b.shopHabit > 0 || (b.look && b.look->shops >= .7f && b.lv >= 5 && b.road >= 2) : (block && (b.road >= 3 || (b.road == 2 && u(213) < .5))) || (b.fam == Fam::Uni && b.road >= 2) || (b.fam == Fam::Ecl && b.lv >= 2 && b.road >= 3 && u(213) < .5));      // mapped, or a block on a large street; side streets stay for living
  if (b.plan && !b.plan->rows.empty()) p.shops = b.plan->rows[0].find('S') != std::string::npos;
  if (!p.shops && b.fam == Fam::Mag) p.g = 3.9; if (!p.shops && b.fam == Fam::Bou) p.g = 3.3;
  if ((b.fam == Fam::Pan || b.fam == Fam::Six || b.fam == Fam::Ins) && p.shops) p.g = 3.55; if (b.fam == Fam::Ibl && p.shops) p.g = 3.8;
  if (b.plan && b.plan->ground > 0) p.g = b.plan->ground; if (b.plan && b.plan->storey > 0) p.h = b.plan->storey;
  p.under = b.lv > f.under ? f.under : b.lv; if (p.under == 1 && f.under == 2) p.g = 4.2; p.up = b.lv - p.under;
  p.back = b.fam == Fam::Mag && b.lv >= 6 && u(214) < .55 ? 1 + (b.lv >= 8 && u(215) < .5) : 0; if (const Seen* k = b.fam == Fam::Mag ? seen(b) : nullptr; k && k->back >= 0) p.back = std::min(k->back, std::max(0, p.up - 1)); if (b.plan && b.plan->back >= 0) p.back = std::min(b.plan->back, std::max(0, p.up - 1)); if (p.back) { double wide = 0; for (const Line& l : b.f) if (l.kind == Side::Front) wide = std::max(wide, l.L); if (wide < 8 || b.wid < 8 || b.yard) p.back = 0;
    if (p.back && !stepsBack(b, 1.8)) p.back = 0; }      // the walls of the upper storeys must still close at every corner
  p.depth = p.back ? 1.8 : 0;
  const StreetLook* own = b.look; p.pat = f.pat[int(mix(p.street, 216, p.make % 2) % uint32_t(f.pats))];
  p.attic = b.fam == Fam::Inf && b.lv >= 2 ? (u(217) < (b.lv <= 3 && b.party < .3 ? .72 : .34) && !b.yard ? 2 : 0) : b.fam == Fam::Uni && b.lv >= 5 ? 1 : b.fam == Fam::Bou && u(217) < .5 ? 3 : 0;
  if (b.plan && !b.plan->rows.empty()) p.attic = 0;
  Look& k = p.look; const uint32_t shade3 = mix(p.street, 218, p.make % 3) % 8; uint32_t wall = f.tint[shade3]; if (own && own->colours) wall = own->colour[mix(id, 219) % uint32_t(own->colours)]; k.wall = shade(wall, .94 + .12 * u(220), .05 * (u(221) - .5));
  p.wear = std::clamp(f.wear + (u(222) - .5) * .7 + (b.poor ? .25 : 0) + (b.risky ? .15 : 0), .03, 1.); if (b.fam != Fam::Ins && b.fam != Fam::Inf && b.fam != Fam::Red && b.fam != Fam::Vl0 && b.fam != Fam::Gla && u(223) < .16) p.wear = .06 + .1 * u(224); if (b.wearSet >= 0) p.wear = b.wearSet / 255.; k.wear = uint8_t(255 * p.wear); if (b.paint) k.wall = b.paint;
  k.surface = f.surface[mix(p.street, 225, p.make % 2) % 4]; k.trim = f.trim[p.make / 7 % 4]; if (b.fam == Fam::Ins) k.trim = uint8_t(4 + mix(p.street, 226, p.make % 2) % 8); k.base = f.base[p.make / 11 % 4]; k.shutter = oneOf(mix(id, 227), {4, 20, 16, 30, 26, 4}); return p;
}
uint8_t frame3(const Building& b, const Plan3& p, uint32_t c) {
  switch (b.fam) {
    case Fam::Gla: return p.make % 3 == 0 ? 4 : 3;
    case Fam::Red: return p.make % 4 == 0 ? 3 : 0;
    case Fam::Yrd: return oneOf(p.make / 5 % 3 ? p.make / 13 : c, {20, 44, 30, 0, 0, 6});
    case Fam::Vl0: case Fam::Inf: return p.make % 5 < 2 ? 0 : p.make % 5 < 4 ? 3 : 2;
    case Fam::Ins: return p.make % 6 == 0 ? 2 : 0;
    case Fam::Neo: case Fam::Cot: return oneOf(p.make / 5 % 5 ? p.make / 13 : c, {22, 38, 36, 0, 0, 4});
    case Fam::Ecl: case Fam::Wag: return oneOf(p.make / 5 % 3 ? p.make / 13 : c, {30, 34, 32, 0, 0, 4});
    case Fam::Uni: return oneOf(c, {45, 6, 40, 4, 5, 0});
    case Fam::Pan: case Fam::Six: case Fam::Bou: return oneOf(c, {58, 10, 22, 3, 3, 4});
    default: return oneOf(c, {40, 24, 28, 2, 0, 6});
  }
}

// ---------------------------------------------------------------- the front as a row of columns
struct Column { char k; double w, u; };
double natural(const FamRule& f, char k) { const Part p = k == 'K' && f.small != no ? f.small : k == 'L' && f.deep != no ? f.deep : k == 'Y' && f.bow != no ? f.bow : k == 'B' && f.bal != no ? f.bal : k == 'S' && f.stair != no ? f.stair : k == 'D' ? f.door : f.win; return info(p).w; }
std::vector<Column> columns(const FamRule& f, const char* pat, double from, double to, int doorEvery, bool door, char blank = 0) {
  const double L = to - from; const int m = int(std::strlen(pat)); std::vector<Column> best; double how = 1e9;
  for (int n = 1; n < 90; ++n) {
    std::vector<Column> c; double s = 0;
    for (int j = 0; j < n; ++j) { char k = pat[std::min(j, n - 1 - j) % m]; if (blank && j % 3 != 1) k = '_'; if (door) { const bool here = doorEvery && n > doorEvery + 2 ? j % doorEvery == doorEvery / 2 && n - j > 2 : j == n / 2; if (here) k = f.stair != no ? 'S' : 'D'; } c.push_back({k, natural(f, k), 0}); s += c.back().w; }
    const double q = std::fabs(std::log(L / s)); if (q < how) { how = q; best = c; } else if (s > L * 1.6) break;
  }
  double s = 0; for (auto& c : best) s += c.w; double u = from; for (auto& c : best) { c.w *= L / s; c.u = u + c.w / 2; u += c.w; } return best;
}
// One storey of a front that was measured: the pieces stand where the windows are, the rest is plain wall.
std::vector<Column> planned(const FamRule& f, const FrontPlan& q, size_t row, double from, double to) {
  const std::string& r = q.rows[std::min(row, q.rows.size() - 1)]; const size_t n = r.size(); std::vector<Column> c; const double L = to - from; if (!n || L <= 0) return c;
  if (n != q.at.size()) { double s = 0; for (char k : r) s += natural(f, k); double u = from; for (char k : r) { const double w = natural(f, k) * L / s; c.push_back({k, w, u + w / 2}); u += w; } return c; }
  std::vector<double> m; for (float a : q.at) m.push_back(from + L * std::clamp(double(a), .01, .99)); double u = from;
  for (size_t j = 0; j < n; ++j) {
    const double left = j ? (m[j] - m[j - 1]) / 2 : m[j] - from, right = j + 1 < n ? (m[j + 1] - m[j]) / 2 : to - m[j]; double w = std::min({2 * std::min(left, right), natural(f, r[j]) * 1.3}); if (left + right - w < .3) { c.push_back({r[j], m[j] + right - u, (u + m[j] + right) / 2}); u = m[j] + right; continue; }
    if (m[j] - w / 2 - u > .05) c.push_back({'_', m[j] - w / 2 - u, (u + m[j] - w / 2) / 2}); else w = 2 * (m[j] - u); c.push_back({r[j], w, m[j]}); u = m[j] + w / 2; if (m[j] + right - u > .05) { c.push_back({'_', m[j] + right - u, (u + m[j] + right) / 2}); u = m[j] + right; }
  }
  return c;
}
}  // namespace

void roundCorners(Building& b) {
  const FamRule& f = fam(b); if (b.plan || f.corner == no || b.f.size() < 2 || b.lv < 2) return; const double R = f.corner == Part::ecl_cor ? 1.7 : f.corner == Part::ibl_cor ? 1.8 : f.corner == Part::uni_cor ? 3. : f.corner == Part::gla_cor ? 2.4 : 2.8;
  for (size_t i = 0; i < b.f.size(); ++i) {
    const size_t j = (i + 1) % b.f.size(); Line &a = b.f[i], &c = b.f[j]; if (a.kind != Side::Front || c.kind != Side::Front || a.arc > 0 || c.arc > 0 || a.L < 2 * R + 2 || c.L < 2 * R + 2 || (a.road == c.road && std::min(a.L, c.L) < 9)) continue;
    const int ea = a.seg.back(), ec = c.seg.front(); Edge &x = b.e[size_t(ea)], &y = b.e[size_t(ec)]; if ((ea + 1) % int(b.e.size()) != ec || x.L < R + .5 || y.L < R + .5) continue;
    const double turn_ = std::atan2(x.u.x * y.u.y - x.u.y * y.u.x, x.u.x * y.u.x + x.u.y * y.u.y); if (std::fabs(turn_ - 1.5707963) > .09) continue;       // the corner pieces are made for a right angle, 5 degrees either way
    if (unit(mix(uint64_t(b.id), 230 + uint32_t(i))) > (f.corner == Part::ecl_cor ? .75 : .8)) continue;
    const V2 v = x.b; const int n = f.corner == Part::ecl_cor ? 1 : 5; std::vector<Edge> arc; V2 last{v.x - x.u.x * R, v.y - x.u.y * R}; const V2 first = last;
    for (int k = 1; k <= n; ++k) {
      const double t = 1.5707963 * k / n, du = -R + R * std::sin(t), dn = -R + R * std::cos(t); V2 p{v.x + x.u.x * du + x.n.x * dn, v.y + x.u.y * du + x.n.y * dn}; if (k == n) p = {v.x + y.u.x * R, v.y + y.u.y * R};
      Edge e = x; e.a = last; e.b = p; e.L = dist(e.a, e.b); e.u = {(p.x - last.x) / e.L, (p.y - last.y) / e.L}; e.n = {e.u.y, -e.u.x}; arc.push_back(e); last = p;
    }
    x.b = first; x.L = dist(x.a, x.b); y.a = last; y.L = dist(y.a, y.b); a.L -= R; c.L -= R;
    Line l; l.kind = Side::Front; l.road = std::max(a.road, c.road); l.u = a.u; l.d = std::min(a.d, c.d); l.cls = std::max(a.cls, c.cls); l.gap = std::min(a.gap, c.gap); l.arc = R; l.corner = v; for (const Edge& e : arc) l.L += e.L;
    const size_t at_ = size_t(ea) + 1; b.e.insert(b.e.begin() + long(at_), arc.begin(), arc.end()); for (Line& q : b.f) for (int& s : q.seg) if (s >= int(at_)) s += n;
    for (int k = 0; k < n; ++k) l.seg.push_back(int(at_) + k);
    b.f.insert(b.f.begin() + long(i) + 1, l); ++i;
  }
  b.p.clear(); for (const Edge& e : b.e) b.p.push_back(e.a);
}
// A family that was given for another number of storeys than the house really has (the street profiles guess the kind, the map knows the storeys): the nearest one of the same time that is built that high.
Fam instead(const Building& b) {
  const int lv = b.lv; const auto first = [&](std::initializer_list<Fam> l) { for (Fam f : l) if (suits(f, b)) return f; return b.fam; };
  switch (b.fam) {
    case Fam::Neo: case Fam::Ecl: case Fam::Cot: case Fam::Wag: case Fam::Ibl: case Fam::Mag: case Fam::Fif: return lv <= 2 ? first({Fam::Cot, Fam::Ecl}) : lv <= 5 ? first({Fam::Ibl, Fam::Fif}) : b.ring < 2.5 ? first({Fam::Mag, Fam::Six}) : first({Fam::Fif, Fam::Six, Fam::Pan, Fam::Mag});
    case Fam::Six: case Fam::Pan: case Fam::Ins: case Fam::Bou: case Fam::Uni: return lv >= 12 ? first({Fam::Pan, Fam::Bou, Fam::Ins}) : lv >= 5 ? first({Fam::Pan, Fam::Six, Fam::Bou, Fam::Fif}) : lv >= 3 ? first({Fam::Fif}) : first({Fam::Inf, Fam::Vl0});
    case Fam::Inf: case Fam::Yrd: case Fam::Red: case Fam::Vl0: return lv >= 12 ? first({Fam::Ins}) : first({Fam::Inf, Fam::Vl0});
    case Fam::Gla: return first({Fam::Inf, Fam::Vl0}); default: return b.fam; }
}
void family(Town& t, Building& b) {
  b.own = true;
  double most = -1; for (const Line& l : b.f) if (l.kind == Side::Front && l.road >= 0) { const Road& r = t.roads[size_t(l.road)]; const double v = l.L * (1 + r.cls) * (r.street ? 1 : .3); if (v > most) { most = v; b.street = r.street; } }
  if (const auto k = t.looks.find(b.street); k != t.looks.end()) b.look = &k->second; if (const auto k = t.plans.find(b.id); k != t.plans.end()) b.plan = &k->second; if (b.plan && b.plan->fam != Fam::None) b.fam = b.plan->fam; else if (const Seen* k = seen(b); k && k->fam != Fam::None) b.fam = k->fam; else if (b.fam != Fam::None && b.lv && !suits(b.fam, b)) b.fam = instead(b);
  if (b.fam == Fam::None) b.fam = familyOf(t, b);
}
const char* name(Fam f) { return kFam[size_t(f)].name; }
Fam famOf(const char* n) { for (int i = 0; i < int(Fam::Count); ++i) if (!std::strcmp(kFam[i].name, n)) return Fam(i); return Fam::Count; }
double height3(const Building& b) { const Plan3 p = decide3(b); return p.g + p.up * p.h; }              // the top of the last full wall; what stands on it is a piece
double backFrom(const Building& b) { const Plan3 p = decide3(b); return p.back ? p.g + (p.up - p.back) * p.h : height3(b); }

bool fence(const Building& b, size_t line, double& out) {               // it stands at the back of the pavement; without a front garden there is none
  const Fam f = b.fam; const Line& l = b.f[line]; out = std::min(l.gap - 2.4, 9.);
  return l.kind == Side::Front && l.arc <= 0 && l.L >= 1.9 && out > 1.2 && (f == Fam::Neo || f == Fam::Cot || f == Fam::Wag || f == Fam::Yrd || f == Fam::Red || f == Fam::Vl0 || (f == Fam::Inf && b.lv <= 3));
}
void walls(City city, const Building& b, std::vector<Upright>& out) {
  const double H = height(city, b), low = b.fam == Fam::None ? H : backFrom(b), d = low < H ? decide3(b).depth : 0;
  for (size_t i = 0; i < b.f.size(); ++i) {
    const Line& l = b.f[i]; if (l.seg.empty() || l.L < .3) continue; const V2 a = b.e[size_t(l.seg.front())].a, z = b.e[size_t(l.seg.back())].b; const double L = dist(a, z); if (L < .3) continue;
    if (l.arc > 0) { for (int s : l.seg) { const Edge& e = b.e[size_t(s)]; out.push_back({e.a, e.b, 0, low, true, uint16_t(i)}); } if (low >= H) continue; const Edge &p0 = b.e[size_t(l.seg.front()) - 1]; const double k = d; const V2 o{-(p0.n.x + (-p0.n.y)) * k, -(p0.n.y + p0.n.x) * k}; for (int s : l.seg) { const Edge& e = b.e[size_t(s)]; out.push_back({{e.a.x + o.x, e.a.y + o.y}, {e.b.x + o.x, e.b.y + o.y}, low, H, true, uint16_t(i)}); } continue; }      // the set-back corner is the same corner, moved inwards
    const double base = l.kind == Side::Party && l.nbTop > 0 ? l.nbTop - .4 : 0; const bool blank = l.kind == Side::Party || L < 2.2; if (base > H - .3) continue;
    if (low >= H) { out.push_back({a, z, base, H, blank, uint16_t(i)}); continue; }
    const Ends q = ends(b, i, d); const double in = steps(b, i) ? d : 0; if (in == 0 && std::fabs(q.a) < .05 && std::fabs(q.b) < .05) { out.push_back({a, z, base, H, blank, uint16_t(i)}); continue; }
    if (low > base + .3) out.push_back({a, z, base, low, blank, uint16_t(i)});
    const V2 u{(z.x - a.x) / L, (z.y - a.y) / L}, m{u.y, -u.x}; if (L - q.a - q.b > .3) out.push_back({{a.x + u.x * q.a - m.x * in, a.y + u.y * q.a - m.y * in}, {z.x - u.x * q.b - m.x * in, z.y - u.y * q.b - m.y * in}, std::max(low, base), H, blank, uint16_t(i)});
  }
}

constexpr uint8_t kHome[16] = {0, 0, 0, 0, 0, 2, 2, 3, 3, 1, 1, 1, 5, 6, 4, 7}, kOffice[16] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 4};   // cells of kit_curtains.png: 0 nothing, 1 net, 2 sides, 3 blind half down, 4 laths, 5 one side, 6 half net, 7 drawn
void pieces3(const Building& b, std::vector<Piece>& out) {
  const FamRule& f = fam(b); const Plan3 p = decide3(b); const uint64_t id = uint64_t(b.id); const double g = p.g, h = p.h, H = g + p.up * h; uint32_t count = 0;
  const auto chance = [&](uint32_t k, uint32_t a = 0, uint32_t c = 0) { return unit(mix(id, 1000 + k, a, c)); };
  const auto add = [&](Part k, int variant, int line, double x, double y, double z, double yaw, double su, double sz, int col, int storey) -> Piece& {
    Piece q; q.part = k; q.line = uint16_t(line); q.x = x; q.y = y; q.z = z; q.yaw = yaw; q.scaleU = su; q.scaleZ = sz; q.look = p.look; const uint32_t c = mix(id, 500 + uint32_t(line), uint32_t(col), uint32_t(storey) * 256 + uint32_t(k)), c2 = mix(id, c, ++count);
    q.variant = uint8_t(std::clamp(variant, 0, info(k).variants - 1)); q.look.frame = frame3(b, p, c >> 7); q.look.room = uint8_t((c2 >> 8) % 16 + 16 * ((b.fam == Fam::Gla ? kOffice : kHome)[(c2 >> 20) % 16] + 8 * ((c2 >> 24) & 1)));      /* low half: the room, high half: what hangs in the window */ q.look.seed = uint8_t(c2 >> 16); q.look.lit = uint8_t((c2 >> 3) % 100 < 38 ? 60 + (c2 >> 10) % 150 : 0); out.push_back(q); return out.back();
  };
  if (b.fam == Fam::None) {                                            // sheds, garages and kiosks: the front on the side that looks to a street, as wide as the house
    if (b.style != Style::Small) return; int best = -1; for (size_t i = 0; i < b.f.size(); ++i) if (b.f[i].kind != Side::Party && b.f[i].L > 1.5 && (best < 0 || std::pair(b.f[i].kind == Side::Front, b.f[i].L) > std::pair(b.f[size_t(best)].kind == Side::Front, b.f[size_t(best)].L))) best = int(i);
    if (best < 0) return; const Line& l = b.f[size_t(best)]; const int n = std::clamp(int(std::lround(l.L / 3.2)), 1, 12), v = int(mix(id, 240) % 6); for (int j = 0; j < n; ++j) { const Spot s = at(b, l, (j + .5) * l.L / n); add(n > 2 ? Part::bu_shed : Part::bu_shed, n > 2 ? 1 : v, best, s.x, s.y, 0, s.yaw, l.L / n / 3.2, 1, j, 0); } return;
  }
  const auto kind = [&](Part k, int few = 2, uint32_t salt = 0) { return among(p.street, mix(id, 250 + salt), k, few); };           // one kind for the whole house, out of the street's few
  const int win = kind(f.win, 3), win2 = kind(f.win, 3, 1), main = mainLine(b);
  for (size_t li = 0; li < b.f.size(); ++li) {
    const Line& l = b.f[li]; const int i = int(li); const double L = l.L; if (l.kind == Side::Rear) continue; const bool front = l.kind == Side::Front;
    const auto put = [&](Part k, int v, double u, double z, double wu, double hz, int col, int storey, double n = 0) -> Piece& {
      const PartInfo& q = info(k); Spot s = at(b, l, u, n);
      if (wu > .5 && l.seg.size() > 1) { const Spot p0 = at(b, l, std::max(0., u - wu / 2), n), p1 = at(b, l, std::min(L, u + wu / 2), n); if (p0.yaw != p1.yaw) { const double c = dist({p0.x, p0.y}, {p1.x, p1.y}); if (c > wu * .9) { s = {(p0.x + p1.x) / 2, (p0.y + p1.y) / 2, std::atan2(p1.y - p0.y, p1.x - p0.x)}; wu = c; } } }
      if (wu > .5) wu += .012; return add(k, v, i, s.x, s.y, z, s.yaw, wu / q.w, hz / q.h, col, storey);      // places are kept in centimetres: a hair of overlap closes the joints
    };
    if (l.kind == Side::Party) { if (l.nb < 0 || H - l.nbTop < 1.2 || L < 1) continue; const double z0 = std::max(0., l.nbTop - .5), z1 = p.back ? g + (p.up - p.back) * h : H; if (z1 - z0 > .3) put(Part::bu_gab, 0, L / 2, z0, L, z1 - z0, 0, 0);
      if (p.back) { const Ends e = ends(b, li, p.depth); const double u0 = e.a, u1 = L - e.b, z = std::max(z0, z1); if (u1 - u0 > .5) put(Part::bu_gab, 0, (u0 + u1) / 2, z, u1 - u0, H - z, 1, 1); }
      continue; }
    if (l.arc > 0) {                                                   // a rounded or cut-off corner, storey by storey
      const double yaw = std::atan2(b.e[size_t(l.seg[0]) - 1].u.y, b.e[size_t(l.seg[0]) - 1].u.x); const int v = kind(f.corner, 2); const auto cor = [&](Part k, int w, double z, double hz, int s, double back = 0) { const double c = std::cos(yaw), q = std::sin(yaw); add(k, w, i, l.corner.x - (c + q) * back, l.corner.y - (q - c) * back, z, yaw, 1, hz / info(k).h, 0, s); };
      if (f.cornerFoot != no) cor(f.cornerFoot, kind(f.cornerFoot), 0, g, 0); else if (f.under == 2 && p.under == 2) { cor(f.corner, 0, 0, g / 2, 0); cor(f.corner, 0, g / 2, g / 2, 0); } else cor(f.corner, v % 2, 0, g, 0);
      for (int s = 0; s < p.up; ++s) { const bool back = p.back && s >= p.up - p.back; cor(f.corner, back ? 0 : v, g + s * h, h, s + 1, back ? p.depth : 0); }
      const double wide = 1.1 * std::tan(1.5707963 / double(l.seg.size() + (l.seg.size() == 1)) / 2); int k_ = 0;      // the cornice goes round with it, each length a little longer so that the mouldings meet
      for (int s : l.seg) { const Edge& e = b.e[size_t(s)]; const double ey = std::atan2(e.u.y, e.u.x), c = std::cos(yaw), q = std::sin(yaw); const auto rim = [&](Part k, int w, double z, double in) { add(k, w, i, (e.a.x + e.b.x) / 2 - (c + q) * in, (e.a.y + e.b.y) / 2 - (q - c) * in, z, ey, (e.L + wide) / info(k).w, 1, k_, 0); }; rim(f.top, kind(f.top, 2), H, p.back ? p.depth : 0); if (p.back) rim(Part::mag_rail, kind(Part::mag_rail), g + (p.up - p.back) * h, .06); ++k_; }
      if (b.fam == Fam::Ecl) cor(Part::ecl_dome, kind(Part::ecl_dome), H + .9, info(Part::ecl_dome).h, 0, 1.1); continue;
    }
    const Ends cut = p.back ? ends(b, li, p.depth) : Ends{}; const double lowTop = g + (p.up - p.back) * h; const bool stepped = p.back && (steps(b, li) || cut.a > .05 || cut.b > .05);
    if (stepped && !steps(b, li)) { if (cut.a > .3) put(Part::mag_rail, kind(Part::mag_rail), cut.a / 2, lowTop, cut.a, 1., 90, 1, -.08); if (cut.b > .3) put(Part::mag_rail, kind(Part::mag_rail), L - cut.b / 2, lowTop, cut.b, 1., 91, 1, -.08); }
    if (L < 1.9) { put(Part::bu_pier, 0, L / 2, 0, L, stepped ? lowTop : H, 0, 0); if (stepped && L - cut.a - cut.b > .1) put(Part::bu_pier, 0, (cut.a + L - cut.b) / 2, lowTop, L - cut.a - cut.b, H - lowTop, 0, 1, steps(b, li) ? -p.depth : 0); continue; }
    const bool blind = !front && f.gable != no && L < 16 && L < b.len * .75;
    if (blind) { const int n = std::max(1, int(std::lround(L / 3.2))), v = kind(f.gable, 2); for (int s = 0; s <= p.up; ++s) for (int j = 0; j < n; ++j) put(f.gable, v, (j + .5) * L / n, s ? g + (s - 1) * h : 0, L / n, s ? h : g, j, s); }
    const double m = std::min(f.margin, L * .12); const bool door = i == main, block = f.stair != no || b.fam == Fam::Bou || b.fam == Fam::Uni;
    const double back = p.back && steps(b, li) ? p.depth : 0; const int full = p.up - (back > 0 ? p.back : 0); const double plainTop = g + (full - (p.attic == 2)) * h;
    if (!blind) for (const double u : {m / 2, L - m / 2}) if (m > .04) { put(Part::bu_pier, 0, u, 0, m, stepped ? lowTop : plainTop, u > L / 2, 0); if (stepped) { const double a = u < L / 2 ? cut.a : L - m, e = u < L / 2 ? m : L - cut.b; if (e - a > .08) put(Part::bu_pier, 0, (a + e) / 2, lowTop, e - a, H - lowTop, u > L / 2, 1, -back); } }
    const bool plan = b.plan && !b.plan->rows.empty() && front && i == main;
    std::vector<Column> c = plan ? planned(f, *b.plan, 0, m, L - m) : blind ? std::vector<Column>{} : columns(f, front || block ? p.pat : "W", m, L - m, block ? 7 : 0, door, !front && !block && b.fam != Fam::Wag && b.fam != Fam::Gla ? '_' : 0);
    int n = int(c.size()); const int gate = plan ? int(b.plan->rows[0].find('G') == std::string::npos ? -1 : std::find_if(c.begin(), c.end(), [](const Column& q) { return q.k == 'G'; }) - c.begin()) : door && f.gate != no && n >= 5 && chance(1) < .5 ? (n / 2 >= 2 ? 0 : n - 1) : -1; const bool shop = front && p.shops, yard = b.fam == Fam::Wag && !front;
    const int gw = kind(f.ground, 2), shopv = kind(f.shop == no ? f.ground : f.shop, 3), bal = f.bal == no ? 0 : kind(f.bal, 2), bow = f.bow == no ? 0 : kind(f.bow, 2), deep = f.deep == no ? 0 : kind(f.deep, 2), rib = kind(Part::mag_rib, 2), through = kind(Part::mag_bal, 2) % 4, along = through; const double shut = f.shut * (.75 + .5 * chance(2));
    std::vector<int> run(size_t(n), 0); std::vector<uint8_t> trade(size_t(n), 0);      // shops take one to three bays; the number of the trade goes with the front, the sign and the awning; no two neighbours alike
    const auto fits = [&](int q) { return c[size_t(q)].k != 'D' && (c[size_t(q)].k != 'S' || plan) && c[size_t(q)].k != '_' && q != gate; };
    for (int j = 0, before = -1; j < n;) { if (!fits(j)) { run[size_t(j)] = j; ++j; continue; } const uint32_t t = mix(id, 265, uint32_t(i), uint32_t(j)); int wide = t % 100 < 38 ? 1 : t % 100 < 82 || c[size_t(j)].w > 4 ? 2 : 3, what = int((t >> 8) % 16); if (what == before) what = (what + 5) % 16;
      int e = j; do { run[size_t(e)] = j; trade[size_t(e)] = uint8_t(uint32_t(what) + 16 * ((t >> 16) % 16)); ++e; } while (e < n && e - j < wide && fits(e)); before = what; j = e; }
    for (int j = 0; j < n; ++j) {                                      // ground storey
      const Column& k = c[size_t(j)]; Part q; int v;
      if (plan && k.k == '_') { put(Part::bu_pier, 0, k.u, 0, k.w, g, j, 0); continue; }
      if (k.k == '_') { put(Part::bu_pier, 0, k.u, 0, k.w, stepped ? lowTop : plainTop, j, 0); if (stepped) { const double a = std::max(k.u - k.w / 2, cut.a), e = std::min(k.u + k.w / 2, L - cut.b); if (e - a > .08) put(Part::bu_pier, 0, (a + e) / 2, lowTop, e - a, H - lowTop, j, 1, -back); } continue; }      // plain wall: one piece for all storeys
      if (yard) { q = k.k == 'D' ? f.door : Part::wag_gal; v = kind(q, 2); }
      else if (k.k == 'D' || (k.k == 'S' && door && !plan)) { q = f.door; v = kind(q); } else if (j == gate) { q = f.gate; v = kind(q); }
      else if (plan && k.k != 'S') { q = f.ground; v = gw; } else if (shop) { const double r = plan ? 0 : chance(3, uint32_t(i), uint32_t(run[size_t(j)])); q = b.fam == Fam::Uni || r < .84 ? f.shop : r < .95 ? Part::bu_shut : Part::bu_empty; v = q == f.shop ? (b.fam == Fam::Uni ? shopv : int((uint32_t(shopv) + mix(id, 260, uint32_t(run[size_t(j)])) % 3) % uint32_t(info(q).variants))) : int(mix(id, 261, uint32_t(run[size_t(j)])) % uint32_t(info(q).variants)); }
      else if (b.fam == Fam::Inf || b.fam == Fam::Vl0) { const bool car = front && j == (n > 1 ? n - 1 : 0) && chance(4) < .6; q = car ? Part::inf_gar : f.win; v = car ? kind(q) : win; }
      else if (p.under == 2) { put(f.win, win == 2 ? 0 : win, k.u, 0, k.w, g / 2, j, 0); put(f.win, win == 2 ? 0 : win, k.u, g / 2, k.w, g / 2, j, 0); continue; }
      else if (b.fam == Fam::Gla) { q = front ? f.ground : f.win; v = q == f.ground ? gw : win; }
      else if (k.k == 'Y' && b.fam == Fam::Cot && front) { q = Part::cot_ver; v = bow; }
      else { q = f.ground; v = gw; if (q == f.win) v = j % 3 == 1 ? win2 : win; }
      { Piece& w = put(q, v, k.u, 0, k.w, g, j, 0); if (shop && q != f.door && q != f.gate) { w.look.room = trade[size_t(j)]; w.look.lit = uint8_t(200 + w.look.seed % 56); } }
      if (shop && (q == f.shop || q == Part::bu_shut) && b.fam != Fam::Uni && run[size_t(j)] == j) {      // one sign for the whole shop
        int e = j; while (l.seg.size() == 1 && e + 1 < n && run[size_t(e + 1)] == j) ++e; const double su = (k.u - k.w / 2 + c[size_t(e)].u + c[size_t(e)].w / 2) / 2, sw = c[size_t(e)].u + c[size_t(e)].w / 2 - k.u + k.w / 2;
        const double top = b.fam == Fam::Mag ? 3.75 : b.fam == Fam::Bou ? 3.72 : b.fam == Fam::Ecl ? 3.32 : b.fam == Fam::Wag ? 2.9 : 3.0; if (b.fam != Fam::Inf && b.fam != Fam::Gla && (b.fam != Fam::Pan && b.fam != Fam::Six && b.fam != Fam::Ins ? chance(5, uint32_t(j)) < .85 : true)) { Piece& s = put(Part::bu_sign, int(mix(id, 262, uint32_t(j)) % 5), su, std::min(top * g / info(f.shop).h, g - .75), sw - .22, .62, j, 0, b.fam == Fam::Pan || b.fam == Fam::Six || b.fam == Fam::Ins ? .2 : .06); s.look.lit = uint8_t(200 + s.look.seed % 56); s.look.room = trade[size_t(j)]; } if (chance(6, uint32_t(j)) < .2) put(Part::bu_awn, int(mix(id, 263) % 5), su, g * .58, sw - .2, 1.2, j, 0, .08).look.room = trade[size_t(j)]; }
      if (q == Part::ins_gw || q == Part::pan_gw || q == Part::six_gw || q == Part::ibl_gw || q == Part::cot_gw || q == Part::wag_win || q == Part::yrd_win) if (front && chance(7, uint32_t(i), uint32_t(j)) < .1) put(Part::bu_gas, int(mix(id, 264) % 4), k.u + k.w * .42, 0, .9, 1.2, j, 0, .04);
    }
    for (int s = 1; s <= p.up; ++s) {
      const double z = g + (s - 1) * h; const bool set = back > 0 && s > full, last = s == p.up; const double out_ = set ? -back : 0; if (plan) { c = planned(f, *b.plan, size_t(s), m, L - m); n = int(c.size()); }
      for (int j = 0; j < n; ++j) {
        const Column& k = c[size_t(j)]; char t = k.k; if (stepped && s > p.up - p.back && t != '_') { const double a = std::max(k.u - k.w / 2, cut.a), e = std::min(k.u + k.w / 2, L - cut.b); if (e - a < k.w - .06) { if (e - a > .08) put(Part::bu_pier, 0, (a + e) / 2, z, e - a, h, j, s, out_); continue; } }      // the corner of the set-back storeys cuts this bay
        if (plan && ((t == 'K' && f.small == no) || (t == 'L' && f.deep == no) || (t == 'B' && f.bal == no) || (t == 'Y' && f.bow == no) || t == 'S')) t = t == 'B' && f.deep != no ? 'L' : 'W';      // what this family has no part for
        if (plan && t == '_') { put(Part::bu_pier, 0, k.u, z, k.w, h, j, s, out_); continue; }
        if (t == '_' && !(last && p.attic == 2)) continue; if (t == 'D' || (t == 'S' && !door)) t = 'W'; if (!front && (t == 'Y' || t == 'B' || t == 'C')) t = 'W'; if (set) t = 'W';
        if (last && p.attic == 1 && front) { put(Part::uni_att, kind(Part::uni_att), k.u, z, k.w, h + .4, j, s); continue; }
        if (last && p.attic == 2) { put(Part::inf_man, kind(Part::inf_man), k.u, z, k.w, h - .1, j, s); continue; }
        Part q = f.win; int v = (j == 0 || j == n - 1) && n > 3 ? win2 : win; const uint32_t flat_ = mix(id, 270, uint32_t(i) * 100 + uint32_t(j), uint32_t(s));
        if (b.fam == Fam::Gla) { q = front || n < 3 ? Part::gla_cur : Part::gla_fin; v = kind(q, 2); }
        if (t == 'K') { q = f.small; v = int((uint32_t(kind(q)) + (flat_ % 5 == 0)) % uint32_t(info(q).variants)); }
        else if (t == 'S') { q = f.stair; v = kind(q); }
        else if (t == 'L' && f.deep != no) { if (f.closed != no && unit(flat_) < shut) { q = f.closed; v = int((flat_ >> 9) % uint32_t(info(q).variants)); } else { q = f.deep; v = deep; } }
        else if (t == 'B') { q = f.bal; const int open = b.fam == Fam::Ibl || b.fam == Fam::Cot || b.fam == Fam::Fif ? 4 : b.fam == Fam::Mag ? 3 : info(q).variants; v = bal % open; if (unit(flat_) < shut && open < info(q).variants) v = open + int((flat_ >> 9) % uint32_t(info(q).variants - open)); }
        else if (t == 'Y') { q = f.bow; v = bow; if (b.fam == Fam::Cot) { q = Part::cot_ori; v = kind(q); } if (b.fam == Fam::Neo && s < p.up && p.up > 1) q = f.win, v = win; }
        else if (t == 'R') { q = Part::mag_rib; v = rib; }
        else if (t == 'C') {                                           // a balcony that runs through: ends rounded, some stretches closed in
          const bool lo = j == 0 || c[size_t(j - 1)].k != 'C', hi = j == n - 1 || c[size_t(j + 1)].k != 'C'; if (lo && hi) { q = Part::mag_box; v = through % 3; } else if (lo || hi) { q = Part::mag_end; v = through % 3 + (lo ? 0 : 3); } else { q = Part::mag_bal; v = along; if (unit(flat_) < shut) v = 4 + int((flat_ >> 9) % 4); }
        } else if (b.fam == Fam::Pan || b.fam == Fam::Ins || b.fam == Fam::Six || b.fam == Fam::Bou) v = flat_ % 5 == 0 ? win2 : win;
        if (b.fam == Fam::Uni && v == 2 && q == f.win && s > 1) v = 0;
        put(q, v, k.u, z, k.w, h, j, s, out_);
        if (t == 'Y' && s == 1 && b.fam == Fam::Ibl) put(Part::ibl_bowf, bow == 1 || bow == 4 ? 1 : bow == 2 ? 2 : 0, k.u, z - 1., k.w, 1, j, s, .012);
        if (t == 'Y' && last && b.fam == Fam::Ibl) put(Part::ibl_bowt, kind(Part::ibl_bowt), k.u, z + h, k.w, 1.2, j, s, .01);
        const bool plain_ = t == 'W' || t == 'K'; if (plain_ && !set && chance(8, uint32_t(i) * 100 + uint32_t(j), uint32_t(s)) < f.ac) put(Part::bu_ac, int((flat_ >> 5) % 6), k.u + k.w * (flat_ & 1 ? .36 : -.36), z + (t == 'K' ? .1 : .12), .9, .7, j, s, .02);
        if (q == f.deep && f.deep != no && b.fam != Fam::Fif && (flat_ >> 11) % 100 < 28) put(Part::bu_lau, int((flat_ >> 5) % 5), k.u, z + .9, 2.4, 1.1, j, s, q == Part::bou_log || q == Part::pan_log ? .2 : .05);
        if (t == 'L' && (flat_ >> 13) % 100 < 7) put(Part::bu_dish, int((flat_ >> 3) % 3), k.u + k.w * .36, z + .95, .9, .9, j, s, .1);
      }
    }
    // what ends the wall
    const double zt = g + full * h; const int tn = std::max(1, int(std::lround(L / info(f.top).w))); const int topv = kind(f.top, 2);
    if (front || back > 0 || blind || block || b.fam == Fam::Cot || b.fam == Fam::Neo || b.fam == Fam::Wag || b.fam == Fam::Yrd || b.fam == Fam::Red || b.fam == Fam::Vl0) {
      if (p.attic == 3 && front) for (int j = 0; j < tn; ++j) put(Part::bou_man, kind(Part::bou_man), (j + .5) * L / tn, H, L / tn, 2.6, j, 0);
      else if (p.attic != 2) for (int j = 0; j < tn; ++j) put(f.top, topv, cut.a + (j + .5) * (L - cut.a - cut.b) / tn, H - (b.fam == Fam::Neo || b.fam == Fam::Cot ? .1 : 0), (L - cut.a - cut.b) / tn, info(f.top).h, j, 0, -back);
      if (back > 0) for (int j = 0; j < tn; ++j) { put(Part::mag_rail, kind(Part::mag_rail), (j + .5) * L / tn, zt, L / tn, 1., j, 1, -.08); if (chance(9) < .4) put(Part::mag_perg, kind(Part::mag_perg), (j + .5) * L / tn, zt, L / tn, 2.8, j, 1, -.3); }
    }
    if (b.fam == Fam::Yrd || b.fam == Fam::Red || b.fam == Fam::Cot || b.fam == Fam::Neo) {      // the square of eaves outside a corner; the end of each line makes it, its beginning only after a back wall, which has no eaves of its own
      const int v = b.fam == Fam::Neo ? 2 : b.fam == Fam::Red ? 1 : 0; const double w = v == 2 ? .94 : v ? .46 : .54, z = b.fam == Fam::Cot ? H + .13 : b.fam == Fam::Neo ? H - .1 : H; const size_t m_ = b.f.size(); const Line &nx = b.f[(li + 1) % m_], &pv = b.f[(li + m_ - 1) % m_];
      const auto free_ = [&](const Line& p_, const Line& q_) { return p_.kind != Side::Party && q_.kind != Side::Party && p_.arc <= 0 && q_.arc <= 0 && p_.u.x * q_.u.y - p_.u.y * q_.u.x > .8; };
      if (free_(l, nx)) put(Part::yrd_end, v, L + w / 2, z, 0, 1, 0, 0).scaleU = 1; if (pv.kind == Side::Rear && free_(pv, l)) put(Part::yrd_end, v, -w / 2, z, 0, 1, 1, 0).scaleU = 1;
    }
    if (!front) continue;
    if (b.fam == Fam::Ecl) {
      if (n >= 3 && chance(10) < .6) put(Part::ecl_att, 2 + int(p.make % 2), L / 2, H + 1.08, 2.4, 1.6, 0, 0); if (chance(11) < .35) for (int j = 0; j < tn; ++j) if (std::fabs((j + .5) * L / tn - L / 2) > 1.8) put(Part::ecl_att, int(std::array<int, 3>{0, 1, 4}[p.make / 3 % 3]), (j + .5) * L / tn, H + 1.08, L / tn, 1.6, j, 0);
      if (chance(12) < .4) for (int j = 1; j < n; j += 2) put(Part::ecl_dor, kind(Part::ecl_dor), c[size_t(j)].u, H + 1., 1.6, 2., j, 0, -.9);
    }
    if (b.fam == Fam::Neo) { for (int s = 1; s <= p.up; ++s) if (chance(13) < .5) for (int j = 0; j < tn; ++j) put(Part::neo_belt, kind(Part::neo_belt), (j + .5) * L / tn, g + (s - 1) * h - .32, L / tn, .5, j, s, .01); if (door && b.lv >= 2 && L > 7 && chance(14) < .4) put(Part::neo_tow, kind(Part::neo_tow), p.make % 2 ? 2. : L - 2., H + .5, 3.6, 4.2, 0, 0, -.05); }
    if (b.fam == Fam::Cot && door && L > 6.2 && chance(15) < .5) put(Part::cot_gab, kind(Part::cot_gab, 3), p.make % 2 ? 3.2 : L - 3.2, H + .6, 6., 3.4, 0, 0, -.02);
    if (b.fam != Fam::Gla && b.fam != Fam::Mag) { const int v = int(p.make % 3); const int parts = std::max(1, int(std::lround(H / 3.))); for (const double u : {.14, L - .14}) if (u < 1 || L > 14) for (int q = 0; q < parts; ++q) put(Part::bu_pipe, v, u, q * H / parts, .3, H / parts, u > 1, q); }
    if ((b.fam == Fam::Ecl || b.fam == Fam::Mag || b.fam == Fam::Ibl || b.fam == Fam::Pan || b.fam == Fam::Wag || b.fam == Fam::Fif) && L > 7) for (int j = 0; j < int(L / 6.5); ++j) if (chance(16, uint32_t(j)) < .75) put(Part::bu_wire, int(mix(id, 271, uint32_t(j)) % 4), (j + .5) * L / int(L / 6.5), g - .25, 6., .6, j, 0, .07);
    if (door && chance(17) < .35) put(Part::bu_note, int(p.make % 3), std::min(L - .7, L / 2 + 2.3), 1., 1.2, 1.4, 0, 0, .06);
    double o = 0;
    if (fence(b, li, o)) { const int e = std::max(2, int(std::lround(L / 2.5))), v = kind(Part::bu_fen, 3); const bool wall_ = chance(24) < (b.fam == Fam::Wag || b.fam == Fam::Yrd ? .3 : b.fam == Fam::Inf || b.fam == Fam::Vl0 ? .25 : .06); for (int j = 0; j < e; ++j) { const double u = (j + .5) * L / e; if (j == e / 2) put(Part::bu_wic, kind(Part::bu_wic), u, 0, 1.3 * (L / e / 2.5), 2., j, 0, o); else if (wall_) put(Part::bu_yard, kind(Part::bu_yard), u, 0, L / e, 2.1, j, 0, o); else put(Part::bu_fen, v, u, 0, L / e, 1.9, j, 0, o); } if (chance(18) < .6) put(Part::wag_gate, kind(Part::wag_gate), -1.6, 0, 3., 2.6, 0, 0, o); }
    else if (b.fam == Fam::Wag && door) put(Part::wag_gate, kind(Part::wag_gate), p.make % 2 ? -1.55 : L + 1.55, 0, 3., 2.6, 0, 0, -.2);
  }
  // on the roof
  if (main < 0) return; const double yaw = std::atan2(b.f[size_t(main)].u.y, b.f[size_t(main)].u.x), a = b.area; int k = 0;
  const auto top = [&](Part q, int many) { for (int j = 0; j < many; ++j, ++k) { const double x = b.c.x + (chance(20, uint32_t(k)) - .5) * .6 * b.wid, y = b.c.y + (chance(21, uint32_t(k)) - .5) * .6 * b.wid; if (!inside(b.p, x, y)) continue; double z = H - .25; double near = 1e9; for (const Edge& e : b.e) if (e.L > .3) { const double t = std::clamp((x - e.a.x) * e.u.x + (y - e.a.y) * e.u.y, 0., e.L); near = std::min(near, std::hypot(x - e.a.x - e.u.x * t, y - e.a.y - e.u.y * t)); } if (near < 1.4) continue; if (f.roof == 1) z = H + .28 + std::min(near, 5.) * .45 - .2; add(q, int(mix(id, 280, uint32_t(k)) % uint32_t(info(q).variants)), 0, x, y, z, yaw, 1, 1, k, 0); } };
  if (f.roof == 0 && b.lv >= 4) { top(Part::bu_hut, std::clamp(int(std::lround(a / 420)), 1, 6)); top(Part::bu_vent, std::min(12, int(std::lround(a / 110)))); top(Part::bu_sky, int(p.make % 2)); top(Part::bu_aer, 2 + int(p.make % 3)); }
  else if (f.roof == 0) top(Part::bu_vent, int(std::lround(a / 160))); else { top(Part::bu_chim, std::clamp(int(std::lround(a / 80)), 1, 6)); if (chance(22) < .5) top(Part::bu_aer, 1); }
  if (b.road >= 3 && b.lv >= 7 && chance(23) < .18) { const Line& l = b.f[size_t(main)]; const Spot s = at(b, l, l.L / 2, -1.5 - p.depth); add(Part::bu_bill, int(p.make % 2), main, s.x, s.y, H, s.yaw, 1, 1, 0, 0); }
}

void boxes3(const Building& b, std::vector<Box>& out) {
  const Plan3 p = decide3(b); std::vector<Upright> w; walls(City::Bucharest, b, w); const FamRule& f = fam(b);
  const auto slab = [&](V2 a, V2 c, double back, double cut0, double cut1, double z0, double z1) {
    const double L = dist(a, c); if (L - cut0 - cut1 < .6 || z1 - z0 < .3) return; const V2 u{(c.x - a.x) / L, (c.y - a.y) / L}, n{u.y, -u.x}; const double m = (cut0 + L - cut1) / 2;
    Box x; x.x = a.x + u.x * m - n.x * back; x.y = a.y + u.y * m - n.y * back; x.z = z0; x.yaw = std::atan2(u.y, u.x); x.length = L - cut0 - cut1; x.depth = .25; x.height = z1 - z0; x.wall = p.look.wall; out.push_back(x); };
  for (size_t i = 0; i < w.size(); ++i) {
    const Upright& q = w[i]; const Line& l = b.f[q.line]; const size_t m = b.f.size();
    if (l.arc > 0) { size_t k = i; while (k + 1 < w.size() && w[k + 1].line == q.line && w[k + 1].base == q.base) ++k; slab(q.a, w[k].b, .3, 0, 0, q.base, q.top); i = k; continue; }      // one box across the corner
    const bool street = l.kind == Side::Front || l.kind == Side::Side, open = street && f.deep != no; const double back = l.kind == Side::Party ? .06 : l.kind == Side::Rear ? 0 : open ? 1.55 : .5;
    const auto cut = [&](size_t k) { return back > .2 && b.f[k].kind != Side::Party && b.f[k].arc <= 0 ? back * .85 : 0.; }; const double c0 = cut((q.line + m - 1) % m), c1 = cut((q.line + 1) % m);      // so that no box looks out of the wall round the corner
    const bool arcade = p.under == 2 && p.shops && l.kind == Side::Front; if (arcade) slab(q.a, q.b, 3.5, c0, c1, q.base, p.g - .3); slab(q.a, q.b, back, c0, c1, arcade ? p.g - .3 : q.base, q.top);
  }
  if (b.area > .8 * b.len * b.wid && b.f.size()) {
    size_t k = 0; for (size_t i = 1; i < b.f.size(); ++i) if (b.f[i].L > b.f[k].L && b.f[i].arc <= 0) k = i; const V2 u = b.f[k].u; double lo[2] = {1e18, 1e18}, hi[2] = {-1e18, -1e18};
    for (const V2 q : b.p) { const double v[2] = {q.x * u.x + q.y * u.y, -q.x * u.y + q.y * u.x}; for (int i = 0; i < 2; ++i) { lo[i] = std::min(lo[i], v[i]); hi[i] = std::max(hi[i], v[i]); } }
    const double mu = (lo[0] + hi[0]) / 2, H = backFrom(b); Box x; x.roof = true; x.x = mu * u.x - lo[1] * u.y; x.y = mu * u.y + lo[1] * u.x; x.z = H - .3; x.yaw = std::atan2(u.y, u.x); x.length = hi[0] - lo[0]; x.depth = hi[1] - lo[1]; x.height = .2; x.wall = 0x6a6660; out.push_back(x);
  }
}

// ---------------------------------------------------------------- roofs
namespace {
std::vector<V2> drawnIn(const Building& b, double front, double side) {   // the outline with the walls to the street (and to the side) moved inwards, neighbours' walls left alone
  std::vector<V2> p; std::vector<double> in; for (size_t i = 0; i < b.f.size(); ++i) for (int s : b.f[i].seg) { const Edge& e = b.e[size_t(s)]; if (e.L < .15) continue; p.push_back(e.a); in.push_back(b.f[i].kind == Side::Front ? front : b.f[i].kind == Side::Side ? side : 0); }
  std::vector<V2> q; const size_t n = p.size(); if (n < 3) return b.p;
  for (size_t i = 0; i < n; ++i) {
    const V2 a = p[(i + n - 1) % n], m = p[i], c = p[(i + 1) % n]; const double l0 = std::max(1e-6, dist(a, m)), l1 = std::max(1e-6, dist(m, c)); const V2 n0{-(m.y - a.y) / l0, (m.x - a.x) / l0}, n1{-(c.y - m.y) / l1, (c.x - m.x) / l1}; const double d0 = in[(i + n - 1) % n], d1 = in[i], det = n0.x * n1.y - n0.y * n1.x;
    if (std::fabs(det) < .2) { const double d = (d0 + d1) / 2; q.push_back({m.x + n1.x * d, m.y + n1.y * d}); if (std::fabs(d0 - d1) > .1) { q.back() = {m.x + n0.x * d0, m.y + n0.y * d0}; q.push_back({m.x + n1.x * d1, m.y + n1.y * d1}); } continue; }
    q.push_back({m.x + (d0 * n1.y - d1 * n0.y) / det, m.y + (n0.x * d1 - n1.x * d0) / det});
  }
  double a0 = 0; for (size_t i = 0; i < q.size(); ++i) { const V2 a = q[i], c = q[(i + 1) % q.size()]; a0 += a.x * c.y - c.x * a.y; } return a0 / 2 > b.area * .25 ? q : p;
}
}  // namespace
std::vector<V2> upper(const Building& b, double d) {                    // outline of the set-back storeys, the same corners as in walls()
  std::vector<V2> p; const auto put = [&](V2 q) { if (p.empty() || dist(p.back(), q) > .05) p.push_back(q); };
  for (size_t i = 0; i < b.f.size(); ++i) {
    const Line& l = b.f[i]; if (l.seg.empty()) continue; const Edge &f = b.e[size_t(l.seg.front())], &z = b.e[size_t(l.seg.back())];
    if (l.arc > 0) { const V2 n = b.e[size_t(l.seg.front()) - 1].n, o{-(n.x - n.y) * d, -(n.y + n.x) * d}; for (int s : l.seg) put({b.e[size_t(s)].a.x + o.x, b.e[size_t(s)].a.y + o.y}); put({z.b.x + o.x, z.b.y + o.y}); continue; }
    const Ends e = ends(b, i, d); const double in = steps(b, i) ? d : 0; put({f.a.x + f.u.x * e.a - f.n.x * in, f.a.y + f.u.y * e.a - f.n.y * in}); for (size_t k = 1; k < l.seg.size(); ++k) { const Edge& g = b.e[size_t(l.seg[k])]; put({g.a.x - g.n.x * in, g.a.y - g.n.y * in}); } put({z.b.x - z.u.x * e.b - z.n.x * in, z.b.y - z.u.y * e.b - z.n.y * in});
  }
  return p;
}
template <class B> int roofSet(const B& b) { if constexpr (requires { b.roofKind; }) return b.roofKind; else return -1; }     // from the street profiles, once they are in
void roof3(const Building& b, Roof& r) {
  const FamRule& f = fam(b); const Plan3 pl = decide3(b); const double H = height3(b); std::vector<V2> p; for (const Edge& e : b.e) if (e.L > .15) p.push_back(e.a); if (p.size() < 3) return;
  if (!f.roof) { if (pl.back) { cap(p, backFrom(b) + .03, 0, r); cap(upper(b, pl.depth), H - .05, 0, r); } else cap(pl.attic == 2 ? drawnIn(b, 1.4, 1.4) : p, H - (pl.attic == 2 ? .15 : .05), 0, r); return; }
  const uint8_t kind = roofSet(b) > 0 ? uint8_t(roofSet(b)) : b.fam == Fam::Ecl || b.fam == Fam::Wag || b.fam == Fam::Red ? (mix(uint64_t(b.id), 30) % 100 < 94 ? 2 : 1) : mix(uint64_t(b.id), 30) % 100 < (b.fam == Fam::Yrd ? 35 : 15) ? 2 : 1; const double over = b.fam == Fam::Ecl ? -.15 : b.fam == Fam::Wag ? .1 : b.fam == Fam::Yrd || b.fam == Fam::Red ? .42 : .5, pitch = kind == 2 ? .5 : .58, up = b.fam == Fam::Ecl || b.fam == Fam::Wag ? .24 : b.fam == Fam::Yrd || b.fam == Fam::Red ? .46 : .32;
  std::vector<V2> outer = moved(p, -over), inner; if (!sound(p, outer)) outer = p; double in = std::min(b.wid * .47, 6.5); while (in > .4) { inner = moved(p, in); if (sound(p, inner)) break; in *= .75; } if (in <= .4) { cap(p, H + .3, kind, r); return; }
  const uint32_t base = uint32_t(r.v.size() / 3), n = uint32_t(p.size()); const double z0 = H + up, z1 = z0 + (in + over) * pitch; for (uint32_t i = 0; i < n; ++i) r.v.insert(r.v.end(), {outer[i].x, outer[i].y, z0, inner[i].x, inner[i].y, z1});
  for (uint32_t i = 0; i < n; ++i) { const uint32_t k = (i + 1) % n; r.i.insert(r.i.end(), {base + 2 * i, base + 2 * k, base + 2 * k + 1, base + 2 * i, base + 2 * k + 1, base + 2 * i + 1}); r.kind.insert(r.kind.end(), {kind, kind}); } cap(inner, z1, kind, r);
}
void body3(const Building& b, Body& o) {
  const Plan3 p = decide3(b); const FamRule& f = fam(b); o.levels = uint8_t(std::min(255, b.lv)); o.style = f.body; o.ground = float(p.under == 2 ? p.g / 2 : p.g); o.storey = float(p.h); o.bay = float(info(f.win).w); o.plinth = b.fam == Fam::Ecl ? 1.f : .6f; o.wear = p.look.wear; o.wall = p.look.wall; o.tint = uint8_t(mix(uint64_t(b.id), 290) % 6);
}
