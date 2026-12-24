// Where something moves in the streets, placed by rule from the map: pigeons, leaves and a bag along the kerb, steam, flags, covered piles.
// Invented and seeded by the map ids, the same on every run. Only places are written (tile list of trees, kinds from 200 on); what stands
// there, and whether it is out in this weather, is decided by the game (Motion/CityMotion.cpp). Included by make_tiles.cpp after street_things.h.
// Nothing of this lies in a lane: pigeons keep 1.4 m from the carriageway, leaves stay in the gutter, steam and flags stay out of every
// driver's line to a sign or a signal.
#pragma once

namespace motiongen {

using streetgen::Builder; using streetgen::town;
enum Spot : uint8_t { Pigeons = 200, Drift, Bag, Steam, Flag, Tarp };   // `size`: birds in the flock, -, -, -, height of the pole in decimetres, -
inline std::atomic<size_t> made[6]{};

static void things(Out& o, const City& C, const Net& N, int tx, int ty, const Place& place) {
  const auto cell = N.cell.find(cellOf(tx, ty)); if (cell == N.cell.end()) return;
  Builder B(o, C, N, tx, ty, place);
  const std::vector<Tree> there = o.trees; const V corner{(tx + .5) * kTile, (ty + .5) * kTile};
  for (const Tree& t : there) if (t.kind != streetgen::LitterA && t.kind != streetgen::LitterB && t.kind != streetgen::LeavesA && t.kind != streetgen::LeavesB && !(t.kind >= streetgen::PatchA && t.kind <= streetgen::ManholePave)) B.take(corner + V{t.x / 100., t.y / 100.}, t.kind == streetgen::Bench || t.kind == streetgen::Shelter ? 1. : .4);
  const auto count = [&](uint8_t kind) { ++made[kind - Pigeons]; };
  const auto flock = [&](V p, uint32_t r) { if (B.put(Pigeons, p, {1, 0}, .8, false, 1.2, 1.4, uint8_t(3 + r % 6))) count(Pigeons); };
  // pigeons where people sit, eat and throw things away
  for (const Tree& t : there) {
    if (t.kind != streetgen::Bench && t.kind != streetgen::BinB && t.kind != streetgen::BinM && t.kind != streetgen::Container && t.kind != streetgen::Shelter) continue;
    const V p = corner + V{t.x / 100., t.y / 100.}; const uint32_t r = mix(uint64_t(uint32_t(int32_t(p.x * 100))) << 32 ^ uint32_t(int32_t(p.y * 100)) ^ 77u); if (r % 100 > (t.kind == streetgen::Bench ? 34u : 14u)) continue;
    const double a = (r >> 8) % 628 / 100.; for (int k = 0; k < 4; ++k) { const V q = p + V{std::cos(a + k * 1.57), std::sin(a + k * 1.57)} * 2.1; const size_t n = o.trees.size(); flock(q, r >> 16); if (o.trees.size() != n) break; }
  }
  for (uint32_t id : cell->second) {
    const Way& w = N.ways[id]; if (w.cls < 1 || w.cls > 6 || w.r->flags & cityin::Tunnel || w.bent) continue; const double use = w.length - w.cutA - w.cutB; if (use < 8) continue;
    const auto rnd = [&](int what, int i, int side) { return mix((uint64_t(w.r->id) * 1000003u + uint64_t(what + 5000)) * 1000003u + uint64_t(i) * 4u + uint64_t(side + 1)) % 1000 / 1000.; };
    for (int side : {-1, 1}) {
      const double walk = side < 0 ? w.walkL : w.walkR, edge = w.w / 2; if (walk < 1.2) continue;
      const auto each = [&](double step, int what, double chance, double before, const auto& f) { const double phase = rnd(what, 997, side) * step; int i = 0; for (double s = phase; s < use; s += step, ++i) {
        const double at = w.cutA + s; if (rnd(what, i, side) > chance || (w.cutA > 0 && at < w.cutA + before) || (w.cutB > 0 && at > w.length - w.cutB - before)) continue; V d; const V c = along(w, at, &d); const V r{d.y, -d.x}, foot = c + r * w.shift; if (len(foot - B.mid()) < 230) f(i, foot, d, r); } };
      const auto spot = [&](V c, V r, double in) { return c + r * (side * (edge + in)); };
      if (walk >= 3) each(110, 1, .35, 12, [&](int i, V c, V, V r) { flock(spot(c, r, 1.5 + rnd(2, i, side) * (walk - 2.8)), uint32_t(rnd(3, i, side) * 1000)); });
      each(48, 4, town ? .45 : .65, 9, [&](int, V c, V d, V r) { const V p = c + r * (side * (edge - .22)); if (B.mine(p) && B.offPlace(p)) { B.emit(Drift, p, d); count(Drift); } });
      if (walk >= 2) each(380, 5, .5, 25, [&](int, V c, V d, V r) { const V p = spot(c, r, 1.); if (B.mine(p) && B.offPlace(p) && B.clear(p, .7) && !B.indoors(p, .5)) { B.emit(Bag, p, d); count(Bag); } });
      if (walk >= 1.8) each(170, 6, .4, 22, [&](int, V c, V d, V r) { if (B.put(Steam, spot(c, r, walk * .55), d, .5, true, .5, .8)) count(Steam); });
      // a flag on a pole aslant from a front, over the heads of the people below
      if (w.cls >= 3) each(140, 7, .3, 26, [&](int i, V c, V, V r) {
        const V out = r * double(-side); for (double x = 1.4; x < walk + 5; x += .1) { const V p = spot(c, r, x); if (!B.indoors(p, 0)) continue; const V tip = p + out * 1.2; if (!B.mine(p) || !B.offPlace(p) || !B.clear(tip, .5) || B.hidden(tip, 1.5) || B.used(tip, 1.3)) return;
          B.take(tip, 1.3); B.emit(Flag, p + out * .06, out, uint8_t(42 + int(rnd(8, i, side) * 12))); count(Flag); return; } });
      // building material under a tarpaulin, against the houses
      if (w.cls <= 3 && walk >= 2.4) each(150, 9, town ? .15 : .3, 16, [&](int, V c, V d, V r) { if (B.put(Tarp, spot(c, r, walk - .95), d, .95, false, .1, 1.)) count(Tarp); });
    }
  }
}

static void report() { std::printf("things that move: %zu flocks of pigeons, %zu stretches of drifting leaves, %zu bags, %zu steam, %zu flags, %zu covered piles\n", made[0].load(), made[1].load(), made[2].load(), made[3].load(), made[4].load(), made[5].load()); }

}  // namespace motiongen
