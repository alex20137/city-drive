// What makes an ordinary street look lived in, placed by rule from the map: trees, furniture, wires, wear, fences, lawns, car parks.
// Everything here is invented (seeded by the map ids, the same on every run); no sign, arrow or limit is made. Included by make_tiles.cpp.
// Things go into the tile's tree list (8 bytes each, instanced and streamed by the game); wires, cracks and ground go into the ground mesh.
// The numbers of the kinds are those of Stream/CityStreetKit.h.
#pragma once

namespace streetgen {

enum Thing : uint8_t { Linden, Plane, Lamp, Bollard, BallBollard, SlimPost, BinB, BinM, Bench, CabinetA, CabinetB, CabinetU, Container, Bags, WasteBell, BikeHoop, BicycleBlack, BicycleRed, KickScooter, LitterA, LitterB,
  LeavesA, LeavesB, PatchA, PatchB, PatchC, Manhole, Drain, ManholePave, PlanterShrub, LowPlanter, StopPost, Shelter, Column, PoleBox, WirePole, Hedge, Fence, LowWall, Count };

inline int town = 0;   // 0 Bucharest, 1 Milan; set by main()

static double dot(V a, V b) { return a.x * b.x + a.y * b.y; }
static double toSegment(V p, V a, V b) { const V d = b - a; const double l = dot(d, d), t = l > 0 ? std::clamp(dot(p - a, d) / l, 0., 1.) : 0; return len(p - (a + d * t)); }

inline std::vector<V> oldTrees;   // streets known to have big old trees whose crowns meet over the road (rows T of data/places/<city>.uses)

struct Builder {
  Out& o; const City& C; const Net& N; int tx, ty; const Place& place;
  struct Seg { V a, b; double half; uint8_t cls; };
  struct Sight { V post, near, far; double keen = 1; };   // keen: how much of a thing's width counts
  struct Box { double x0, y0, x1, y1; const std::vector<P2>* p; };
  std::vector<Seg> segs; std::vector<Sight> sights; std::vector<std::pair<V, double>> keep; std::vector<Box> houses; std::vector<V> mappedTrees;
  std::unordered_map<int64_t, std::vector<std::pair<V, double>>> taken;

  static int64_t small(V p) { return (int64_t(std::floor(p.x / 4)) << 32) ^ uint32_t(int32_t(std::floor(p.y / 4))); }
  bool mine(V p) const { return std::floor(p.x / kTile) == tx && std::floor(p.y / kTile) == ty; }
  V mid() const { return {(tx + .5) * kTile, (ty + .5) * kTile}; }
  double fromCentre(V p) const { return len(p - (town ? V{-990, 1380} : V{300, -1500})); }

  Builder(Out& out, const City& city, const Net& net, int x, int y, const Place& pl) : o(out), C(city), N(net), tx(x), ty(y), place(pl) {
    const auto it = N.cell.find(cellOf(tx, ty));
    if (it != N.cell.end()) for (uint32_t id : it->second) {
      const Way& w = N.ways[id];
      for (size_t k = 1; k < w.p.size(); ++k) { const V d = w.p[k] - w.p[k - 1]; const double l = len(d); if (l < .01) continue; const V r{d.y / l, -d.x / l}; const V off = r * w.shift; segs.push_back({w.p[k - 1] + off, w.p[k] + off, w.w / 2, uint8_t(w.cls)}); }
    }
    for (int dx = -1; dx < 2; ++dx) for (int dy = -1; dy < 2; ++dy) if (const auto t = C.tiles.find({tx + dx, ty + dy}); t != C.tiles.end()) {
      for (auto& h : t->second.houses) { if (h.p.size() < 3) continue; Box b{1e18, 1e18, -1e18, -1e18, &h.p}; for (auto& q : h.p) { b.x0 = std::min(b.x0, q.x / 100.); b.x1 = std::max(b.x1, q.x / 100.); b.y0 = std::min(b.y0, q.y / 100.); b.y1 = std::max(b.y1, q.y / 100.); } houses.push_back(b); }
      for (auto& q : t->second.trees) mappedTrees.push_back({q.x / 100., q.y / 100.});
    }
    // What a driver has to see: from the lane 3 to 60 m before to a post on either side. And what has to stay free: crossings and posts.
    for (auto& t : C.items) {
      const V p = {t.p.x / 100., t.p.y / 100.}; if (len(p - mid()) > 300) continue; const V d{std::cos(t.h), std::sin(t.h)}, r{d.y, -d.x};
      if (t.kind == 3) keep.push_back({p, std::max(4.5, t.width / 200. + 2)});
      if (t.kind >= 4 && t.kind <= 9) { double half = 4; if (t.road < N.way.size() && N.way[t.road] >= 0) half = N.ways[size_t(N.way[t.road])].w / 2; for (double s : {1., -1.}) { const V post = p + r * (s * (half + .5)); sights.push_back({post, p - d * 3., p - d * 60.}); keep.push_back({post, 1.6}); } }
    }
    // The posts of signs.h: where they stand in this tile, and where they were planned in the tiles around it.
    const auto sign = [&](const roadsigns::Post& q, V post) { const V d{std::cos(q.h), std::sin(q.h)}; sights.push_back({post, q.at - d * 6., q.at - d * 30., .5}); keep.push_back({post, .9}); };
    for (auto& s : o.signs) if (!s.kind && s.post < roadsigns::plan.posts.size()) sign(roadsigns::plan.posts[s.post], {(tx + .5) * kTile + s.x / 100., (ty + .5) * kTile + s.y / 100.});
    for (int dx = -1; dx < 2; ++dx) for (int dy = -1; dy < 2; ++dy) if (dx || dy) if (const auto g = roadsigns::plan.cell.find(cellOf(tx + dx, ty + dy)); g != roadsigns::plan.cell.end()) for (uint32_t i : g->second) { const auto& q = roadsigns::plan.posts[i]; const V d{std::cos(q.h), std::sin(q.h)}, r{d.y, -d.x}, post = q.at + r * ((q.side == 1 ? -1 : 1) * (q.edge + .75)); if (std::abs(post.x - mid().x) < 165 && std::abs(post.y - mid().y) < 165) sign(q, post); }
  }
  bool hidden(V p, double radius) const {   // would it stand between a driver and a sign or a signal?
    for (auto& s : sights) {
      if (std::abs(p.x - s.post.x) > 70 || std::abs(p.y - s.post.y) > 70) continue;
      const double near = radius * s.keen; if (toSegment(p, s.post, s.near) < near || toSegment(p, s.post, s.far) < near || toSegment(p, s.near, s.far) < near) return true;
      const auto side = [&](V a, V b) { return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x); }; const double u = side(s.post, s.near), v = side(s.near, s.far), w = side(s.far, s.post); if ((u > 0 && v > 0 && w > 0) || (u < 0 && v < 0 && w < 0)) return true;
    }
    return false;
  }
  bool clear(V p, double margin) const {   // off every carriageway; a lane to a yard or a garage is kept wider open
    for (auto& s : segs) if (toSegment(p, s.a, s.b) < s.half + margin + (s.cls >= 7 ? .9 : 0)) return false; return true;
  }
  bool indoors(V p, double margin) const {
    for (auto& b : houses) { if (p.x < b.x0 - margin || p.x > b.x1 + margin || p.y < b.y0 - margin || p.y > b.y1 + margin) continue; if (within(*b.p, p.x * 100, p.y * 100)) return true; for (size_t i = 0, j = b.p->size() - 1; i < b.p->size(); j = i++) if (toSegment(p, {(*b.p)[j].x / 100., (*b.p)[j].y / 100.}, {(*b.p)[i].x / 100., (*b.p)[i].y / 100.}) < margin) return true; }
    return false;
  }
  bool offPlace(V p) const { for (auto& g : place.outline) if (Clipper2Lib::PointInPolygon(pt(p), g) != Clipper2Lib::PointInPolygonResult::IsOutside) return false; return true; }
  bool used(V p, double radius) const { const int gx = int(std::floor(p.x / 4)), gy = int(std::floor(p.y / 4)); for (int x = gx - 1; x <= gx + 1; ++x) for (int y = gy - 1; y <= gy + 1; ++y) if (const auto it = taken.find((int64_t(x) << 32) ^ uint32_t(y)); it != taken.end()) for (auto& [q, r] : it->second) if (len(q - p) < r + radius) return true; return false; }
  void take(V p, double radius) { taken[small(p)].push_back({p, radius}); }
  // `face`: where the model's +x looks (its long side for leaves, shelters, benches and bins runs across it).
  void emit(uint8_t kind, V p, V face, uint8_t size = 128) {
    const double yaw = std::atan2(-face.y, face.x) / (2 * kPi); const double x = (p.x - (tx + .5) * kTile) * 100, y = (p.y - (ty + .5) * kTile) * 100; if (!Out::fits(x) || !Out::fits(y)) return;
    o.trees.push_back({int16_t(std::lround(x)), int16_t(std::lround(y)), kind, uint8_t(int(std::lround(yaw * 256)) & 255), size, 2});
  }
  // A thing that stands on the ground: never on a road, in a house or at its door, on a crossing, on the hand-made square or on another thing.
  bool put(uint8_t kind, V p, V face, double radius, bool tall, double wall = .7, double road = .25, uint8_t size = 128) {
    if (!mine(p) || used(p, radius) || !clear(p, road) || !offPlace(p)) return false;
    for (auto& [q, r] : keep) if (len(q - p) < r + radius) return false;
    if (tall && hidden(p, radius + .2)) return false;
    if (indoors(p, wall)) return false;
    take(p, radius); emit(kind, p, face, size); return true;
  }
  // flat wear: may lie anywhere on the ground
  void lay(uint8_t kind, V p, V face) { if (mine(p) && offPlace(p)) emit(kind, p, face); }

  // ------------------------------------------------------------ thin things in the ground mesh
  uint32_t shared(V p, double z, uint8_t look, uint8_t turn) { return o.corner(pt(p), int(std::lround(z * 100)), look, turn); }
  void quad(uint8_t look, uint8_t turn, V a, double za, V b, double zb, V c, double zc, V d, double zd) { const uint32_t i[] = {shared(a, za, look, turn), shared(b, zb, look, turn), shared(c, zc, look, turn), shared(d, zd, look, turn)}; for (int q : {0, 1, 2, 0, 2, 3}) o.bin[size_t(Ground::Plain)].push_back(i[q]); }
  void hang(uint8_t turn, V a, double za, uint8_t wa, V b, double zb, uint8_t wb, double thick) { const uint32_t i[] = {shared(a, za, wa, turn), shared(b, zb, wb, turn), shared(b, zb + thick, wb, turn), shared(a, za + thick, wa, turn)}; for (int q : {0, 1, 2, 0, 2, 3}) o.bin[size_t(Ground::Wire)].push_back(i[q]); }
  // wa, wb: how freely the ends swing, 0 to 1; a cable with a sag swings in its middle
  void wire(V a, double za, V b, double zb, double sag, double thick = .022, double wa = 0, double wb = 0) {
    const double l = len(b - a); if (l < .5 || l > 60 || !mine((a + b) * .5)) return; const V u = (b - a) * (1 / l); const int n = sag > 0 ? 3 : 1; const V nr{u.y, -u.x};
    const uint8_t t1 = Raised::turnOf(nr), t2 = Raised::turnOf(nr * -1.);
    for (int q = 0; q < n; ++q) { const double s0 = double(q) / n, s1 = double(q + 1) / n, z0 = za + (zb - za) * s0 - sag * 4 * s0 * (1 - s0), z1 = za + (zb - za) * s1 - sag * 4 * s1 * (1 - s1); const V p = a + u * (l * s0), e = a + u * (l * s1);
      const auto free = [&](double s) { return uint8_t(std::lround(255 * std::clamp(sag > 0 ? std::sin(kPi * s) : wa + (wb - wa) * s, 0., 1.))); };
      hang(t1, p, z0, free(s0), e, z1, free(s1), thick); hang(t2, e, z1, free(s1), p, z0, free(s0), thick); }
  }
  void strip(uint8_t look, V a, V b, double wide, double z) {   // flat, anticlockwise
    const double l = len(b - a); if (l < .02) return; const V u = (b - a) * (1 / l), r{u.y, -u.x}; quad(look, 255, a + r * (wide / 2), z, b + r * (wide / 2), z, b - r * (wide / 2), z, a - r * (wide / 2), z);
  }

  // ------------------------------------------------------------ along the streets
  void street(uint32_t id) {
    const Way& w = N.ways[id]; if (w.cls > 7 || w.r->flags & cityin::Tunnel) return;
    const uint32_t seed = mix(uint64_t(w.r->name ? w.r->name : uint64_t(w.r->id)) * 2654435761u + 11);   // one street keeps its habits over all its pieces
    const auto rnd = [&](int what, int i, int side) { return mix((uint64_t(w.r->id) * 1000003u + uint64_t(what)) * 1000003u + uint64_t(i) * 4u + uint64_t(side + 1)) % 1000 / 1000.; };
    const auto habit = [&](int what, int side) { return mix(uint64_t(seed) * 131u + uint64_t(what) * 17u + uint64_t(side + 1)) % 1000 / 1000.; };
    // the profile of this stretch of this street (tools/citystream/street_profiles.h); without one the seeded habits above decide
    const int stretch = town == 0 && w.r->name && !w.p.empty() ? streets::book.find(C.strings[w.r->name], w.p[w.p.size() / 2].x, w.p[w.p.size() / 2].y) : -1; const bool own = stretch >= 0; const streets::Stretch S = own ? streets::book.look(stretch) : streets::Stretch{}; const auto part = [](uint8_t v) { return v / 255.; };
    const double use = w.length - w.cutA - w.cutB; if (use < 1 || w.bent) return; const bool B = town == 0; const bool one = w.r->flags & cityin::OneWay;
    const auto at = [&](double s, V* d) { return along(w, s, d); };
    const auto each = [&](double step, int what, int side, const auto& f) { const double phase = rnd(what, 997, side) * step; int i = 0; for (double s = phase; s < use; s += step, ++i) { V d; const V c = at(w.cutA + s, &d); if (len(c - mid()) > 230) continue; const V r{d.y, -d.x}; f(i, w.cutA + s, c + r * w.shift, d, r); } };
    // flat wear on the carriageway
    if (w.cls < 7) {
      each(B ? 22. : 26., 1, 0, [&](int i, double, V c, V d, V r) { for (int side : {-1, 1}) if (rnd(1, i, side) < .8) lay(Drain, c + r * (side * (w.w / 2 - .24)), d); });
      each(B ? 27. : 40., 2, 0, [&](int i, double, V c, V d, V r) { lay(Manhole, c + r * ((rnd(2, i, 0) - .5) * (w.w - 1.6)), d); });
      each(B ? 14. : 40., 3, 0, [&](int i, double, V c, V d, V r) {   // cracks that have been sealed with tar
        if (rnd(3, i, 0) > (B ? .75 : .5)) return; V p = c + r * ((rnd(3, i, 1) - .5) * (w.w - 1)); if (!mine(p) || !offPlace(p)) return; const bool across = rnd(4, i, 0) < .35; V go = across ? r : d; const int n = 2 + int(rnd(5, i, 0) * 4);
        for (int q = 0; q < n; ++q) { const double bend = (rnd(6, i * 16 + q, 0) - .5) * 1.1; const V g{go.x - go.y * bend, go.y + go.x * bend}; const V e = p + g * (.8 / len(g)); if (std::abs(dot(e - c, r)) > w.w / 2 - .15) break; strip(9, p, e + g * (.03 / len(g)), .028 + .03 * rnd(7, i, q % 2), .006); p = e; }
      });
      each(B ? 34. : 110., 8, 0, [&](int i, double, V c, V d, V r) {   // a trench or a hole filled with newer asphalt
        if (rnd(8, i, 0) > .6) return; const double wide = .5 + rnd(9, i, 0) * 1.4, longer = .7 + rnd(10, i, 0) * 4; const V p = c + r * ((rnd(11, i, 0) - .5) * std::max(0., w.w - wide)); if (!mine(p) || !offPlace(p)) return; strip(rnd(12, i, 0) < .5 ? 25 : 29, p - d * (longer / 2), p + d * (longer / 2), wide, .003);
      });
    }
    if (w.cls > 6) return;
    for (int side : {-1, 1}) {
      const double walk = side < 0 ? w.walkL : w.walkR; if (walk < .9) continue;
      const double edge = w.w / 2; const bool approach = one ? true : side > 0;   // drivers on this side arrive at the far end of the piece
      const auto spot = [&](V c, V r, double in) { return c + r * (side * (edge + in)); };
      const auto nearEnd = [&](double s, double before, double after) { const bool endB = approach || side > 0, endA = !approach || side < 0; const bool jA = w.cutA > 0, jB = w.cutB > 0;   // only at junctions: the map cuts streets into pieces at many other places
        return (jB && endB && s > w.length - w.cutB - before) || (jA && endA && s < w.cutA + before) || (jA && s < w.cutA + after) || (jB && s > w.length - w.cutB - after); };
      const double centre = fromCentre(w.p.front());
      // trees: the signs before a junction stay in sight
      const bool trees = own ? walk >= 1.4 && S.treeStep > 0 : B ? walk >= 1.6 && w.cls >= 1 && habit(20, 0) < (w.cls >= 3 ? .85 : .75)
                           : walk >= 2.2 && ((w.cls >= 3 && centre > 1500 && habit(20, 0) < .7) || (w.cls >= 3 && walk >= 3.4 && habit(20, 0) < .5) || (centre > 2200 && habit(20, 0) < .35));
      if (trees) {
        // Big old trees: where they are known, and by the habit of the street (invented) in the older half of Bucharest.
        bool old = false; for (V q : oldTrees) if (len(q - w.p[w.p.size() / 2]) < 60) for (size_t k = 1; k < w.p.size() && !old; ++k) old = toSegment(q, w.p[k - 1], w.p[k]) < 4;
        const bool known = old; if (B && !old && !own) old = w.cls <= 5 && centre < 5500 && habit(24, 0) < .5;
        const double keep = own ? .7 + .3 * part(S.treeEven) : known ? .95 : .86, step = own ? std::max(3.5, S.treeStep / 4. * keep) : known ? 8. : B ? 10.5 : 10., in = walk >= 2.4 ? .85 : .6; const uint8_t usual = habit(21, 0) < (B ? .25 : .6) ? Plane : Linden;
        each(step, 22, side, [&](int i, double s, V c, V d, V r) {
          if (rnd(22, i, side) > keep || nearEnd(s, 22, 6)) return; const uint8_t species = own ? (streets::shape(S.tree[rnd(24, i, side) < part(S.treeSecond)]) == streets::Wide ? Plane : Linden) : usual; const V p = spot(c, r, in); for (V q : mappedTrees) if (len(q - p) < 7) return;
          const double size = own ? std::clamp((S.treeHeight / 80. * (.86 + .28 * rnd(23, i, side)) - .7) / .6, 0., 1.) : species == Plane ? .1 + .45 * rnd(23, i, side) : .25 + .6 * rnd(23, i, side);
          if (old && !hidden(p, 2.6) && !indoors(p, 3.2) && rnd(25, i, side) < .85 && put(species, p, d, 1.0, false, 2.2, .45, uint8_t(species == Plane ? 205 + 32 * rnd(26, i, side) : 218 + 37 * rnd(26, i, side)))) return;
          if (!hidden(p, 2.6)) put(species, p, d, 1.0, false, 2.2, .45, uint8_t(size * 255));
        });
      }
      // posts against parking on the pavement
      const bool posts = own ? S.post != streets::NoPost && w.cls >= 1 && w.cls <= 5 && habit(30, side) < (w.cls >= 3 ? .8 : .45) : B ? w.cls >= 1 && w.cls <= 5 && habit(30, side) < (centre < 3500 ? .6 : .4) : centre < 2600 && habit(30, side) < .35;
      if (posts) { const uint8_t kind = own ? (S.post == streets::CastBollard ? Bollard : S.post == streets::ConcreteBall || S.post == streets::ConcreteBlock ? BallBollard : SlimPost) : B ? (habit(31, side) < .4 ? Bollard : habit(31, side) < .65 ? BallBollard : SlimPost) : Bollard; each(B ? 1.6 : 2.1, 32, side, [&](int, double s, V c, V d, V r) { if (rnd(33, int(s / 14), side) > (own ? part(S.posts) : B ? .6 : .75) || nearEnd(s, 2.5, 2.5)) return; put(kind, spot(c, r, .28), d, .14, false, .5, .12); }); }
      const auto kerb = [&](int what, double step, double chance, uint8_t kind, double in, double radius, bool tall, double needs, bool faceRoad = true) {
        if (walk < needs) return; each(step, what, side, [&](int i, double s, V c, V d, V r) { if (rnd(what, i, side) > chance || nearEnd(s, 7, 5)) return; put(kind, spot(c, r, in), faceRoad ? r * double(-side) : d, radius, tall); }); };
      if (w.cls >= 1) {
        kerb(40, 42, own ? part(S.bins) : .65, B ? BinB : BinM, .5, .35, false, 1.5);
        kerb(41, 46, own ? part(S.benches) : .5, Bench, std::min(walk - .7, 1.5), 1.0, false, 3.0);
        kerb(42, 75, .6, B ? (habit(42, side) < .5 ? CabinetA : CabinetB) : CabinetU, std::min(walk - .5, 1.3), .5, true, 2.0);
        kerb(43, B ? 90 : 200, .55, PoleBox, .55, .3, true, 1.6);
        kerb(44, B ? 50 : 70, own ? part(S.flowers) : .35, PlanterShrub, .55, .4, false, 2.4);
        if (!B && w.cls >= 3) kerb(45, 130, .5, Column, 1.2, .8, true, 3.2);
        kerb(46, 120, B ? .1 : .15, WasteBell, .8, .7, true, 2.6);
      }
      // bicycles and scooters: more of them in Milan
      each(B ? 70. : 38., 50, side, [&](int i, double s, V c, V d, V r) {
        if (rnd(50, i, side) > (B ? .3 : .55) || walk < 2.2 || nearEnd(s, 7, 5)) return; const int n = 1 + int(rnd(51, i, side) * (B ? 2 : 4));
        for (int q = 0; q < n; ++q) { const V p = spot(c, r, .65) + d * (q * .9); if (rnd(52, i, side) < .6) { if (put(BikeHoop, p, d, .25, false, .9)) emit(rnd(53, i * 8 + q, side) < .5 ? BicycleBlack : BicycleRed, p + d * .14, r); } else put(KickScooter, p, r, .35, false, .9); }
      });
      // waste: containers at the kerb of Bucharest's side streets, bags beside them
      if (B && w.cls >= 1 && w.cls <= 3) each(95, 60, side, [&](int i, double s, V c, V, V r) {
        if (rnd(60, i, side) > .5 || walk < 1.9 || nearEnd(s, 14, 8)) return; V d; along(w, s, &d); const int n = 1 + int(rnd(61, i, side) * 3);
        for (int q = 0; q < n; ++q) put(Container, spot(c, r, .75) + d * (q * 1.7), r * double(-side), .8, true, .5);
        if (rnd(62, i, side) < (own ? part(S.bags) : .6)) put(Bags, spot(c, r, .7) - d * 1.4, r * double(-side), .7, false, .5);
      });
      each(B ? 17. : 48., 70, side, [&](int i, double, V c, V d, V r) { if (rnd(70, i, side) > .55) return; const V p = spot(c, r, .15 + rnd(71, i, side) * std::max(0., walk - .8)); if (!indoors(p, .4) && clear(p, .15)) lay(rnd(72, i, side) < .5 ? LitterA : LitterB, p, d); });
      each(B ? 11. : 24., 73, side, [&](int i, double, V c, V d, V r) { if (rnd(73, i, side) < .45) lay(rnd(74, i, side) < .5 ? LeavesA : LeavesB, c + r * (side * (edge - .16)), r * double(-side)); });
      each(B ? 7. : 26., 75, side, [&](int i, double, V c, V d, V r) { if (rnd(75, i, side) > .5) return; const V p = spot(c, r, .5 + rnd(76, i, side) * std::max(0., walk - 1.3)); if (!indoors(p, .8) && clear(p, .4)) lay(uint8_t(PatchA + int(rnd(77, i, side) * 3)), p, d); });
      each(31, 78, side, [&](int i, double, V c, V d, V r) { if (walk > 1.5) { const V p = spot(c, r, .5 + rnd(78, i, side) * (walk - 1)); if (!indoors(p, .6) && clear(p, .3)) lay(ManholePave, p, d); } });
      // where the land behind the pavement is open and a house stands back from it: a garden fence or wall, with gates
      if (own ? S.fence[0] != streets::NoFence && w.cls <= 6 : w.cls >= 1 && w.cls <= 4 && habit(80, side) < (B ? .65 : .4)) {
        const auto model = [](uint8_t f) { return uint8_t(f == streets::HedgeAndRail ? Hedge : f == streets::ConcretePanels || f == streets::SheetMetal || f == streets::RenderedWall ? LowWall : Fence); };
        const uint8_t usual = habit(81, side) < (B ? .7 : .35) ? Fence : habit(81, side) < (B ? .85 : .75) ? LowWall : Hedge;
        each(2.0, 82, side, [&](int i, double s, V c, V d, V r) {
          if (nearEnd(s, 4, 3) || rnd(83, int(s / 2) / 7, side) < .12 || (i % 7) == 3) return; const int which = rnd(84, int(s / 14), side) < part(S.fenceSecond); if (own && S.fence[which] == streets::NoFence) return; const uint8_t kind = own ? model(S.fence[which]) : usual; const V p = spot(c, r, walk + .2); if (roles::fences.near(p.x, p.y, 6)) return; const V back = p + r * (side * 3.0), far = p + r * (side * 11.0);
          if (indoors(back, .4) || !(indoors(far, 2) || indoors(p + r * (side * 6.5), .5)) || !clear(back, .5)) return;
          put(kind, p, d, .9, false, .5, .4);
        });
      }
    }
    // cables from post to post over Bucharest's side streets
    if (own ? S.wire > 0 && w.cls >= 1 && w.cls <= 5 : B && w.cls >= 1 && w.cls <= 3 && habit(90, 0) < .7) {
      const double step = 30; const int n = std::max(1, int(use / step));
      for (int side : {-1, 1}) { if (habit(91, side) > .75) continue; for (int i = 0; i < n; ++i) { V d0, d1; const V c0 = at(w.cutA + use * i / n, &d0), c1 = at(w.cutA + use * (i + 1) / n, &d1); const V r0{d0.y, -d0.x}, r1{d1.y, -d1.x}; const V a = c0 + r0 * (w.shift + side * (w.w / 2 + .6)), b = c1 + r1 * (w.shift + side * (w.w / 2 + .6)); if (!offPlace(a)) continue;
        const int many = own ? S.wire + int(rnd(92, i, side) * (S.wire + 1)) : 1 + int(rnd(92, i, side) * 3); for (int q = 0; q < many; ++q) wire(a, 6.4 - q * .22, b, 6.4 - q * .22 - rnd(93, i * 4 + q, side) * .2, .15 + rnd(94, i * 4 + q, side) * .45, .018);
        if (rnd(95, i, side) < .3) wire(a, 6.2, b - r1 * (side * (w.w + 1.2)), 6.0, .35, .016); } }
    }
  }
  void busStops() {
    for (auto& t : C.items) if (t.kind == 10) {
      const V p = {t.p.x / 100., t.p.y / 100.}; if (!mine(p) && len(p - mid()) > 200) continue; if (t.road >= N.way.size() || N.way[t.road] < 0) continue; const Way& w = N.ways[size_t(N.way[t.road])];
      const V d{std::cos(t.h), std::sin(t.h)}, r{d.y, -d.x}; double best = 1e9, x = 0; V foot = p; for (size_t k = 1; k < w.p.size(); ++k) { const V a = w.p[k - 1], e = w.p[k] - a; const double l = dot(e, e); if (l <= 0) continue; const V f = a + e * std::clamp(dot(p - a, e) / l, 0., 1.); if (len(p - f) < best) { best = len(p - f); foot = f; const double n = std::sqrt(l); x = dot(e, d) / n > 0 ? w.shift : -w.shift; } }
      const V kerb = foot + r * (x + w.w / 2); put(StopPost, kerb + r * .45 + d * 1.5, r * -1., .25, false, .4, .2);
      const double walk = std::max(w.walkL, w.walkR); if (walk >= 2.6) put(Shelter, kerb + r * 1.55 - d * 2., r * -1., 1.5, true, .3, .4);
    }
  }
  void tram() {
    const auto it = N.railsAt.find(cellOf(tx, ty)); if (it == N.railsAt.end()) return;
    std::vector<V> masts;
    for (const auto& [a, b] : it->second) {
      if (a.second != 0 || b.second != 0) continue; const double l = len(b.first - a.first); if (l < .5) continue; const V d = (b.first - a.first) * (1 / l), r{d.y, -d.x};
      const auto swing = [&](double s) { return l < 30 ? (s <= 0 || s >= l ? 0. : .7) : std::abs(std::cos(kPi * s / 30)); };   // it hangs from a cross wire every 30 m
      for (double s = 0; s < l; s += 7.5) { const double e = std::min(l, s + 7.5); const V p = a.first + d * s, q = a.first + d * e; if (offPlace(p)) wire(p, 5.55, q, 5.55, 0, .03, swing(s), swing(e)); }
      for (double s = l < 30 ? l / 2 : 15; s < l; s += 30) {
        const V p = a.first + d * s; if (!mine(p) || !offPlace(p)) continue; bool near = false; for (V q : masts) near |= len(q - p) < 18; if (near) continue; masts.push_back(p);
        std::vector<V> poles; for (double way : {1., -1.}) for (double x = 2; x < 16; x += .5) { const V q = p + r * (way * x); if (clear(q, .45)) { if (!indoors(q, .2)) { put(WirePole, q, r * -way, .3, true, .2, .3); poles.push_back(q); } break; } }
        if (poles.size() == 2) wire(poles[0], 6.1, poles[1], 6.1, .25, .02);
        else if (poles.size() == 1) wire(poles[0], 6.1, p + (p - poles[0]) * .6, 6.0, .15, .02);
      }
    }
  }
  // the map's own walls, fences, hedges and tree rows
  void lines() {
    const auto run = [&](const std::vector<P2>& q, uint8_t kind, double step) { double carry = step / 2; for (size_t k = 1; k < q.size(); ++k) { const V a{q[k - 1].x / 100., q[k - 1].y / 100.}, b{q[k].x / 100., q[k].y / 100.}; const double l = len(b - a); if (l < .01) continue; const V d = (b - a) * (1 / l); for (; carry < l; carry += step) { const V p = a + d * carry; if (kind == Linden) put(town ? Plane : Linden, p, d, 1.2, true, 1.2, .5); else put(kind, p, d, .9, false, .15, .5); } carry -= l; } };
    if (const auto t = C.tiles.find({tx, ty}); t != C.tiles.end() && C.lines.empty()) for (auto& g : t->second.walls) run(g, LowWall, 2.0);   // the list of walls holds fences and hedges too, without saying which; the lines below do say it
    if (const auto t = C.lines.find({tx, ty}); t != C.lines.end()) for (auto& a : t->second) { if (a.kind == 100) run(a.p, LowWall, 2.0); if (a.kind == 101 || a.kind == 105) run(a.p, Fence, 2.0); if (a.kind == 102) run(a.p, Hedge, 2.0); if (a.kind == 104) run(a.p, Linden, 8.0); }
  }
};

static void things(Out& o, const City& C, const Net& N, int tx, int ty, const Place& place) {
  Builder B(o, C, N, tx, ty, place);
  // what stands already: the lamps
  for (auto& t : o.trees) B.take({(tx + .5) * kTile + t.x / 100., (ty + .5) * kTile + t.y / 100.}, .35);
  for (V q : B.mappedTrees) B.take(q, .5);
  B.busStops(); B.lines(); B.tram();
  if (const auto it = N.cell.find(cellOf(tx, ty)); it != N.cell.end()) for (uint32_t id : it->second) B.street(id);
}

// ---------------------------------------------------------------- the land between the streets
// `rest` is what neither a road, a pavement nor an area of the map covers. Estates of blocks get lawns with paths, hedges and fences,
// low houses get gardens; the dense middle of town keeps its yards, in more than one shade.
static void land(Out& o, const City& C, const Net& N, int tx, int ty, const Place& place, const Paths64& rest, const Paths64& kerbed, const Paths64& walk) {
  if (rest.empty()) return;
  Builder B(o, C, N, tx, ty, place);
  Paths64 built; double covered = 0; std::vector<double> sizes; int tall = 0;
  for (auto& b : B.houses) { Path64 p; for (auto& q : *b.p) p.push_back(Point64(q.x * 2ll, q.y * 2ll)); p = forward(p); const double a = areaOf(p); const V c{(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2}; if (len(c - B.mid()) < 220) { covered += a; sizes.push_back(a); tall += a > 350; } built.push_back(std::move(p)); }
  built = unite(built);
  const double share = covered / (3.14 * 220 * 220); std::sort(sizes.begin(), sizes.end()); const double median = sizes.empty() ? 0 : sizes[sizes.size() / 2];
  const bool estate = share < .24 && sizes.size() > 3 && (median > 260 || tall * 4 > int(sizes.size())), low = !estate && share < .33;
  if (!estate && !low) {   // yards of the middle of town: blocks of different paving
    Paths64 left = rest;
    for (int i = 0; i < 40 && !left.empty(); ++i) { const uint32_t r = mix(uint64_t(uint32_t(tx)) * 92821u + uint32_t(ty) * 68917u + i); const int64_t x = tx * TILE + int64_t(r % 256) * U, y = ty * TILE + int64_t((r >> 8) % 256) * U; const Paths64 part = common(left, Paths64{rect(x - 12 * U, y - 9 * U, x + 12 * U, y + 9 * U)}); if (part.empty()) continue; left = minus(left, part); static const uint8_t look[] = {0, 1, 14, 2, 3}; fill(o, part, Ground::Plain, 13, look[(r >> 16) % (town ? 4 : 5)]); }
    fill(o, left, Ground::Plain, 13, 1); return;
  }
  // round every house a paved strip, the rest green
  Paths64 green = minus(minus(rest, grow(built, estate ? 2.2 : 1.2, Clipper2Lib::JoinType::Miter)), grow(walk, .1, Clipper2Lib::JoinType::Miter));
  green = grow(grow(green, -1.1, Clipper2Lib::JoinType::Miter), 1.0, Clipper2Lib::JoinType::Miter); green = common(green, rest);
  // paths across the lawns, and here and there a yard for cars
  Paths64 paths, yards; const int64_t ox = tx * TILE, oy = ty * TILE;
  for (int k = 0; k < (estate ? 4 : 2); ++k) { const uint32_t r = mix(uint64_t(uint32_t(tx)) * 7919u + uint32_t(ty) * 104729u + k); const int64_t at = int64_t(20 + r % 216) * U, w = int64_t(U * 3 / 2); if (k % 2) paths.push_back(rect(ox, oy + at, ox + TILE, oy + at + w)); else paths.push_back(rect(ox + at, oy, ox + at + w, oy + TILE)); }
  if (estate) for (int k = 0; k < 9; ++k) { const uint32_t r = mix(uint64_t(uint32_t(tx)) * 3571u + uint32_t(ty) * 9973u + k * 13); const int64_t x = ox + int64_t(r % 230) * U, y = oy + int64_t((r >> 9) % 230) * U; yards.push_back(rect(x, y, x + 22 * U, y + 11 * U)); }
  yards = common(yards, green); green = minus(minus(green, paths), yards);
  fill(o, green, Ground::Plain, 13, 3); fill(o, common(rest, paths), Ground::Paving, 13, 0); fill(o, yards, Ground::Plain, 13, 14);
  fill(o, minus(minus(minus(rest, green), paths), yards), Ground::Plain, 13, town ? 0 : 1);
  // bay lines on the yards
  for (auto& y : yards) { if (y.size() < 3 || areaOf(y) < 60) continue; int64_t x0 = INT64_MAX, y0 = x0, x1 = INT64_MIN, y1 = x1; for (auto& p : y) { x0 = std::min(x0, p.x); x1 = std::max(x1, p.x); y0 = std::min(y0, p.y); y1 = std::max(y1, p.y); }
    for (double x = double(x0) / U + .5; x < double(x1) / U - .3; x += 2.5) { const V a{x, double(y0) / U + .4}, b{x, double(y0) / U + 5.0}; if (B.mine((a + b) * .5) && Clipper2Lib::PointInPolygon(pt(a), y) != Clipper2Lib::PointInPolygonResult::IsOutside && Clipper2Lib::PointInPolygon(pt(b), y) != Clipper2Lib::PointInPolygonResult::IsOutside) B.strip(8, a, b, .1, .136); } }
  // hedges and low fences along the lawns, trees on them
  const uint8_t edge = mix(uint64_t(uint32_t(tx)) * 31 + uint32_t(ty)) % 3 ? Fence : Hedge;
  for (auto& p : green) for (size_t i = 0; i < p.size(); ++i) { const V a{double(p[i].x) / U, double(p[i].y) / U}, b{double(p[(i + 1) % p.size()].x) / U, double(p[(i + 1) % p.size()].y) / U}; const double l = len(b - a); if (l < 4) continue; const V d = (b - a) * (1 / l); const uint32_t r = mix(uint64_t(p[i].x) * 1000003u + uint64_t(p[i].y)); if (r % 100 > (estate ? 55u : 35u)) continue;
    const V in{-d.y, d.x}; for (double s = 1.2; s < l - 1; s += 2.0) { const V q = a + d * s + in * .2; if (B.mine(q) && !B.clear(q, .5) ) continue; if (B.mine(q) && !B.clear(q, 9) && !B.hidden(q, .5)) B.put(edge, q, d, .8, false, .9, .5); } }
  for (double x = 3; x < 256; x += 11) for (double y = 3; y < 256; y += 11) { const uint32_t r = mix(uint64_t(uint32_t(tx * 1024 + int(x))) * 2000003u + uint32_t(ty * 1024 + int(y))); if (r % 100 > (estate ? 38u : 30u)) continue; const V q{tx * kTile + x + (r >> 8) % 50 / 10., ty * kTile + y + (r >> 16) % 50 / 10.}; const Point64 i = pt(q); bool in = false; for (auto& p : green) in ^= Clipper2Lib::PointInPolygon(i, p) != Clipper2Lib::PointInPolygonResult::IsOutside; if (!in) continue; bool near = false; for (V t : B.mappedTrees) near |= len(t - q) < 5; if (!near && !B.clear(q, 22) && !B.hidden(q, 2.6)) B.put((r >> 24) % 3 ? Linden : Plane, q, {1, 0}, 1.5, false, 2.5, 3.0, uint8_t((r >> 5) % 170)); }
}

}  // namespace streetgen
