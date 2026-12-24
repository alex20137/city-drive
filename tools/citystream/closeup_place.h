// Where the small things of closeup_parts.py go on a house. Works on the finished list of one house from citygen::pieces(); same house, same things, on every drive.
// Every place is INVENTED by rule from the house's number; nothing here says that a real house has this box or that pipe.
#pragma once
#include "Buildings.h"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <map>
#include <string>
#include <vector>
namespace closeup {
enum Family { Gas, Power, Bells, Paper, Number, Wires, Pipe, Flue, Vent, Sill, Door, Lamp, Bracket, Count };
inline constexpr const char* kName[Count] = {"x_cu_gas", "x_cu_power", "x_cu_bells", "x_cu_paper", "x_cu_number", "x_cu_wires", "x_cu_pipe", "x_cu_flue", "x_cu_vent", "x_cu_sill", "x_cu_door", "x_cu_lamp", "x_cu_bracket"};
inline constexpr int kVariants[Count] = {3, 3, 3, 5, 8, 4, 4, 3, 3, 3, 3, 2, 3};
inline constexpr bool kInventedNumbers = false;   // eight made-up plates would contradict the real addresses; switch on only with mapped numbers (addr:housenumber, not carried by make_city yet)
struct Extra { Family family; int variant; double x, y, z, yaw, scaleU, scaleZ; size_t like; };       // like: the piece whose four free values it takes over

// The same whole-number chance as Cu.h and Cu.n in closeup.py.
inline uint32_t h(uint32_t a, uint32_t b, uint32_t c) { uint32_t v = a * 1664525u + b * 22695477u + c * 747796405u + 1013904223u; v ^= v >> 16; v *= 2246822519u; v ^= v >> 13; v *= 3266489917u; v ^= v >> 16; return v; }
inline double n(uint32_t v, uint32_t i) { return (h(v, i, 3u) >> 8) / 16777216.0; }
// Column of damp in the 9.5 m field ix of a wall: true if the material draws one there. along = metres along the wall as the material counts them (Unreal place . wall direction / 100).
struct Damp { double along, top; };
inline bool dampAt(uint32_t wall, double wear, int ix, Damp& d) { const uint32_t q = h(wall, uint32_t(ix + 65536), 77u); if (!(n(q, 1) < 0.06 + 0.42 * wear)) return false; d = {(ix + 0.2 + 0.6 * n(q, 2)) * 9.5, 2.6 + 11.0 * n(q, 4)}; return true; }

// Free places on the parts of Bucharest's own kit (streets/maker), measured by fit_maker.py. Without that file only houses of the old parts get small things.
struct Spot { const char* part; int variant; Family thing; float u, z, n; };
#if __has_include("closeup_spots.inl")
inline const Spot kSpots[] = {
#include "closeup_spots.inl"
};
#else
inline const Spot kSpots[] = {{"", 0, Count, 0, 0, 0}};
#endif
inline const Spot* spot(const char* part, int variant, Family thing) { static const std::map<std::string, const Spot*> all = [] { std::map<std::string, const Spot*> m; for (const Spot& s : kSpots) m[std::string(s.part) + "/" + std::to_string(s.variant * 100 + s.thing)] = &s; return m; }(); const auto i = all.find(std::string(part) + "/" + std::to_string(variant * 100 + thing)); return i == all.end() ? nullptr : i->second; }

// A house of the new kit. That kit has pipes, cables, gas boxes, bells and door notices of its own, so only what it lacks is added, and only where the wall is bare.
inline void addNew(const std::vector<citygen::Piece>& p, size_t first, size_t last, citygen::V2 offset, std::vector<Extra>& out) {
  using citygen::Piece; const auto ends = [](const char* s, const char* e) { const size_t a = std::strlen(s), b = std::strlen(e); return a >= b && !std::strcmp(s + a - b, e); };
  const auto along = [&](const Piece& q) { return (q.x + offset.x) * std::cos(q.yaw) + (q.y + offset.y) * std::sin(q.yaw); };
  const auto put = [&](const Piece& q, size_t i, Family f, int v, double u, double z, double n, double su = 1, double sz = 1) { out.push_back({f, v % kVariants[f], q.x + std::cos(q.yaw) * u + std::sin(q.yaw) * n, q.y + std::sin(q.yaw) * u - std::cos(q.yaw) * n, z, q.yaw, su, sz, i}); };
  struct Wall { double lo = 1e9, hi = -1e9, top = 0; size_t any = 0; std::vector<size_t> all; }; std::map<uint16_t, Wall> walls;
  for (size_t i = first; i < last; ++i) {
    const Piece& q = p[i]; const char* name = citygen::info(q.part).name; const bool ground = q.z < .5, door = ends(name, "_door"), win = ends(name, "_win") || ends(name, "_kit"), gw = ends(name, "_gw"); const double w = citygen::info(q.part).w * q.scaleU, a = along(q), h_ = citygen::info(q.part).h * q.scaleZ;
    if (std::strncmp(name, "bu_", 3) && h_ > 2.5) { Wall& l = walls[q.line]; l.lo = std::min(l.lo, a - w / 2); l.hi = std::max(l.hi, a + w / 2); l.top = std::max(l.top, q.z + h_); l.any = i; l.all.push_back(i); }
    const uint32_t c = h(q.look.wall, uint32_t(int(std::floor(a * 4)) + 65536), uint32_t(int(q.z * 4)) * 64u + uint32_t(q.part)); const double wear = q.look.wear / 255.; const auto any = [&](uint32_t k) { return int(n(c, k) * 97); };
    const auto at = [&](Family f, int v, double su = 1) { if (const Spot* s = spot(name, q.variant, f)) put(q, i, f, v, s->u * q.scaleU, q.z + s->z * q.scaleZ, s->n + .001, su); };
    if (door) { if (n(c, 4) < .5) at(Lamp, any(5)); }                    // its doors come with a bell panel
    else if (gw || (win && ground)) { const double t = n(c, 1); if (t < .07) at(Power, 2); else if (t < .07 + .12 + .10 * wear) at(Paper, 3, .7); else if (t < .34) at(Bracket, any(2)); else if (t < .46) at(Vent, any(2)); }
    else if (win) { const double t = n(c, 1); if (t < (q.look.surface == 2 ? .16 : .09)) at(Flue, any(2)); else if (t > .975) at(Bracket, 1); }
  }
  for (const auto& [line, l] : walls) {                                        // a torn pipe above a column of damp, where every part beside it has bare sides
    if (l.hi - l.lo < 4) continue; const Piece& q = p[l.any]; const double wear = q.look.wear / 255.;
    for (int ix = int(std::floor(l.lo / 9.5)); ix <= int(std::floor(l.hi / 9.5)); ++ix) {
      Damp d; if (!dampAt(q.look.wall, wear, ix, d) || d.along < l.lo + .3 || d.along > l.hi - .3) continue; bool ok = true; double out_ = 0, top = 0; const double end = d.top - 1.5;
      for (const size_t i : l.all) { const Piece& k = p[i]; const double w = citygen::info(k.part).w * k.scaleU, side = std::fabs(along(k) - d.along) - w / 2; if (std::fabs(side) > .06 && side > 0) continue; if (k.z + citygen::info(k.part).h * k.scaleZ < end) continue; const Spot* s = spot(citygen::info(k.part).name, k.variant, Pipe); if (!s || side < -.12) { ok = false; break; } out_ = std::max(out_, double(s->n)); top = std::max(top, k.z + citygen::info(k.part).h * k.scaleZ); }
      if (!ok || top < end + 1.5) continue; const int k = std::max(1, int(std::lround((top - end) / 3.2))); const double s = (top - end) / (3.2 * k); for (int j = 0; j < k; ++j) put(q, l.any, Pipe, j ? 0 : 1, d.along - along(q), end + 3.2 * s * j, out_, 1, s);
    }
  }
}

// p[first, last): the pieces of one house. offset: what the game adds to map metres before they become the world place / 100 (x east, y north). drop: pieces to leave out (the stretched downpipes).
inline void add(const std::vector<citygen::Piece>& p, size_t first, size_t last, citygen::V2 offset, std::vector<Extra>& out, std::vector<size_t>& drop) {
  for (size_t i = first; i < last; ++i) if (spot(citygen::info(p[i].part).name, p[i].variant, Pipe) || spot(citygen::info(p[i].part).name, p[i].variant, Bells) || spot(citygen::info(p[i].part).name, p[i].variant, Flue) || spot(citygen::info(p[i].part).name, p[i].variant, Bracket)) { addNew(p, first, last, offset, out); return; }
  using citygen::Part; using citygen::Piece; struct Wall { double lo = 1e9, hi = -1e9, across = 0, yaw = 0, storey = 1e9, top = 0; size_t any = 0; std::vector<double> joints, doors; }; std::map<uint16_t, Wall> walls;
  const auto along = [&](const Piece& q) { return (q.x + offset.x) * std::cos(q.yaw) + (q.y + offset.y) * std::sin(q.yaw); };
  const auto put = [&](const Piece& q, size_t i, Family f, int v, double u, double z, double su = 1, double sz = 1) { out.push_back({f, v % kVariants[f], q.x + std::cos(q.yaw) * u, q.y + std::sin(q.yaw) * u, z, q.yaw, su, sz, i}); };
  const auto window = [](Part k) { return k == Part::b_mod_win || k == Part::b_mod_ribbon || k == Part::b_pan_win || k == Part::b_out_win || k == Part::b_neo_win || k == Part::b_ecl_win; };
  for (size_t i = first; i < last; ++i) { const Piece& q = p[i]; const double w = citygen::info(q.part).w * q.scaleU, a = along(q); if (q.part == Part::x_door || q.part == Part::x_ground_win || window(q.part) || q.part == Part::x_shop || q.part == Part::x_shop_shut) { Wall& l = walls[q.line]; l.lo = std::min(l.lo, a - w / 2); l.hi = std::max(l.hi, a + w / 2); l.yaw = q.yaw; l.any = i; if (q.z < .1) l.joints.push_back(a + w / 2); else l.storey = std::min(l.storey, q.z); l.top = std::max(l.top, q.z + citygen::info(q.part).h * q.scaleZ); if (q.part == Part::x_door) l.doors.push_back(a); } }
  for (size_t i = first; i < last; ++i) {
    const Piece& q = p[i]; const uint32_t c = h(q.look.wall, uint32_t(int(std::floor(along(q) * 4)) + 65536), uint32_t(int(q.z * 4)) * 64u + uint32_t(q.part)); const double w = citygen::info(q.part).w * q.scaleU, wear = q.look.wear / 255.; const bool pan = q.look.surface == 2 || q.look.surface == 4; const auto chance = [&](uint32_t k, double s) { return n(c, k) < s; }; const auto any = [&](uint32_t k) { return int(n(c, k) * 97); };
    if (q.part == Part::x_door) {
      const double side = pan ? -w / 2 - .22 : -w / 2 + .10;                // panel blocks have a porch wall in the way
      if (kInventedNumbers) put(q, i, Number, any(1), side, 2.12); if (!pan && chance(2, .85)) put(q, i, Paper, any(3) % 3, side - .04, 1.05);       // beside a porch there is no room between it and the window
      if (chance(4, .5)) put(q, i, Lamp, any(5), w / 2 - .12, 2.15); if (chance(6, .75)) put(q, i, Bells, any(7), w / 2 - .02, 1.22);
    } else if (q.part == Part::x_ground_win) {
      double nearDoor = 1e9; if (const auto l = walls.find(q.line); l != walls.end()) for (const double d : l->second.doors) nearDoor = std::min(nearDoor, std::fabs(d - along(q) - w / 2));
      const double t = n(c, 1); if (nearDoor > 1.9) { if (t < .15) put(q, i, Gas, any(2), w / 2, .13); else if (t < .24) put(q, i, Power, any(2), w / 2, .13); else if (t < .34) put(q, i, Paper, pan ? 3 : 3 + any(2) % 2, w / 2, 1.15, pan ? .85 : 1); else if (t < .40) put(q, i, Bracket, any(2), w / 2, 2.2 + n(c, 5)); else if (t < .50) put(q, i, Vent, any(2), w / 2, 2.55); }
      if (q.variant == 2 && chance(3, .25 + .5 * wear)) put(q, i, Sill, any(4), 0, 1.352 * q.scaleZ + .028, .86 * q.scaleU);
    } else if (window(q.part) && q.z > 1 && chance(1, pan ? .16 : .10)) put(q, i, Flue, any(2), w / 2 - .20, q.z + 1.75 * q.scaleZ);
    else if (q.part == Part::x_downpipe) {                                     // a real pipe is a stack of pieces, not one piece pulled to the height of the house
      drop.push_back(i); const double H = citygen::info(q.part).h * q.scaleZ; const int k = std::max(1, int(std::lround((H - .1) / 3.2))); const double s = (H - .1) / (3.2 * k), t = n(c, 1); const int foot = t < .06 + .22 * wear ? 1 : t < .55 ? 2 : 0;
      for (int j = 0; j < k; ++j) put(q, i, Pipe, j == 0 ? foot : n(c, 10 + uint32_t(j)) < .25 * wear ? 3 : 0, 0, .13 + 3.2 * s * j, 1, s);
    }
  }
  bool cabled = false; for (size_t i = first; i < last; ++i) cabled |= p[i].part == Part::x_cables;      // the kit has hung some already
  for (const auto& [line, l] : walls) {
    if (l.hi - l.lo < 4) continue; const Piece& q = p[l.any]; const double at = along(q), wear = q.look.wear / 255.; const uint32_t c = h(q.look.wall, uint32_t(int(l.lo * 4) + 65536), 500u + line);
    if (!cabled && l.storey < 50 && n(c, 1) < .15 + .5 * wear) for (double a = l.lo + 2.5, e = l.hi - 2.4; a < e; a += 5) put(q, l.any, Wires, int(n(c, uint32_t(3 + a)) * 97), a - at, l.storey - 2.42);
    for (int ix = int(std::floor(l.lo / 9.5)); ix <= int(std::floor(l.hi / 9.5)); ++ix) {   // a torn pipe above a column of damp, where one can hang between two windows
      Damp d; if (!dampAt(q.look.wall, wear, ix, d) || d.along < l.lo + .3 || d.along > l.hi - .3) continue; double free = 1e9; for (const double j : l.joints) free = std::min(free, std::fabs(j - d.along)); if (free > .32) continue;
      const double end = std::min(d.top, l.top - 3) - 1.5; const int k = std::max(1, int(std::lround((l.top - end) / 3.2))); const double s = (l.top - end) / (3.2 * k); for (int j = 0; j < k; ++j) put(q, l.any, Pipe, j ? 0 : 1, d.along - at, end + 3.2 * s * j, 1, s);
    }
  }
}
// For tools/citystream/make_tiles.cpp, once citygen::Part has the thirteen x_cu_ families (apply_place.py): all[from, end) is one house, whole.
#ifdef CLOSEUP_PARTS
inline void addPieces(std::vector<citygen::Piece>& all, size_t from) {
  std::vector<Extra> x; std::vector<size_t> drop; add(all, from, all.size(), {0, 0}, x, drop); std::vector<citygen::Piece> more; int k = 0;
  for (const Extra& e : x) { citygen::Piece q = all[e.like]; q.part = citygen::Part(int(citygen::Part::x_cu_gas) + int(e.family)); q.variant = uint8_t(e.variant); q.x = e.x; q.y = e.y; q.z = e.z; q.scaleU = e.scaleU; q.scaleZ = e.scaleZ; q.look.seed = uint8_t(q.look.seed + 37 * ++k); more.push_back(q); }
  std::sort(drop.begin(), drop.end()); for (size_t i = drop.size(); i--;) all.erase(all.begin() + long(drop[i])); all.insert(all.end(), more.begin(), more.end());
}
#endif
}  // namespace closeup
