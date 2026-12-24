// What a piece of a house means to the street in front of it: doors, gates and shops need a free way, balconies carry plants, fences stand only once.
// Both kits: the shared one (Milan, and Bucharest without its own) and Bucharest's own (core/citygen/BucharestParts.inl). Used by places.h, street_things.h and make_life.cpp.
#pragma once
#include <cmath>
#include <map>
#include <vector>
#if __has_include("Buildings.h")
#include "Buildings.h"
#else
#include "citygen/Buildings.h"
#endif

namespace roles {
using P = citygen::Part;
inline bool door(P p) { switch (p) { case P::x_door: case P::b_neo_porch: case P::b_out_porch: case P::b_pan_stair: case P::mag_door: case P::ibl_door: case P::neo_porch: case P::ecl_door: case P::cot_door: case P::wag_door: case P::fif_door: case P::six_door: case P::pan_door: case P::uni_door: case P::bou_door: case P::ins_door: case P::inf_door: case P::gla_door: case P::yrd_door: case P::red_door: case P::vl0_door: case P::bu_wic: return true; default: return false; } }
inline bool gate(P p) { switch (p) { case P::x_gate: case P::x_garage: case P::m_ind_gate: case P::ecl_gate: case P::fif_gate: case P::inf_gar: case P::wag_gate: return true; default: return false; } }
inline bool shop(P p) { switch (p) { case P::x_shop: case P::x_shop_shut: case P::x_shop_empty: case P::mag_shop: case P::ecl_shop: case P::wag_shop: case P::fif_shop: case P::pan_shop: case P::uni_arc: case P::bou_shop: case P::inf_shop: case P::bu_shut: case P::bu_empty: return true; default: return false; } }
inline bool openShop(P p) { return shop(p) && p != P::x_shop_shut && p != P::x_shop_empty && p != P::bu_shut && p != P::bu_empty; }
struct Rail { P part; int kind; float out, top; };
inline constexpr Rail kRails[] = {
#include "bucharest_rails.inl"
};
// distance of an open balcony's rail from the wall and height of its top above the piece's foot; false: no balcony, or closed in
inline bool rail(P p, int kind, double& out, double& top) {
  switch (p) { case P::x_balc_plain: out = .97; top = 1.05; return true; case P::x_balc_solid: out = .95; top = 1.; return true; case P::x_balc_iron: out = .64; top = 1.05; return true; case P::x_new_balc: case P::x_tow_balc: out = 1.22; top = 1.2; return true;
    case P::b_pan_loggia: out = .03; top = 1.14; return true; case P::b_mod_loggia: case P::m_con_loggia: out = .03; top = 1.18; return true; default: break; }
  for (const Rail& r : kRails) if (r.part == p && r.kind == kind) { out = r.out; top = r.top; return true; } return false;
}
// The garden fences that belong to the houses themselves (bu_fen, bu_yard). Whoever else wants to put up a fence asks here first.
struct Fences {
  struct Run { citygen::V2 a, b; }; std::map<std::pair<int, int>, std::vector<Run>> at; static int c(double v) { return int(std::floor(v / 32)); }
  void add(citygen::V2 a, citygen::V2 b) { for (int x = c(std::min(a.x, b.x) - 6); x <= c(std::max(a.x, b.x) + 6); ++x) for (int y = c(std::min(a.y, b.y) - 6); y <= c(std::max(a.y, b.y) + 6); ++y) at[{x, y}].push_back({a, b}); }
  bool near(double x, double y, double r) const { const auto k = at.find({c(x), c(y)}); if (k == at.end()) return false; for (const Run& q : k->second) { const double dx = q.b.x - q.a.x, dy = q.b.y - q.a.y, l = dx * dx + dy * dy, t = l > 0 ? std::fmin(1., std::fmax(0., ((x - q.a.x) * dx + (y - q.a.y) * dy) / l)) : 0; if (std::hypot(x - q.a.x - dx * t, y - q.a.y - dy * t) < r) return true; } return false; }
};
inline Fences fences;      // filled by make_tiles once the houses are known
}  // namespace roles
