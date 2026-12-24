// check_signs <x.city> <x.tiles> [list.txt]: do the signs that stand in the tiles say what the core judges by, and does every rule that needs one have one?
// Knows nothing of signs_plan.h: the rules come from the core (City), the places from the tiles.
#include <zlib.h>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <map>
#include <set>
#include <unordered_map>
#include "citydrive/City.h"
#include "citydrive/CityFile.h"
#include "citystream/Stream.h"
using namespace citydrive; namespace cf = citydrive::file; using cf::Sign;
static bool unpack(const uint8_t* a, std::size_t n, uint8_t* b, std::size_t m) { uLongf k = m; return uncompress(b, &k, a, n) == Z_OK && k == m; }
static bool unpack32(const uint8_t* a, uint32_t n, uint8_t* b, uint32_t m) { return unpack(a, n, b, m); }
struct Standing { double x, y, z, h; uint32_t post; std::vector<std::pair<Sign, int>> plates; };   // h: heading of the driver who reads it
static double wrap(double a) { return std::remainder(a, 2 * M_PI); }

int main(int c, char** a) {
  if (c < 3) return 2;
  City C; cf::CityFile F; std::string e; { std::ifstream f(a[1], std::ios::binary); std::string s((std::istreambuf_iterator<char>(f)), {}); cf::CityFile G; if (!cf::read(s, unpack, G, true, e)) { puts(e.c_str()); return 1; } F = G; if (!C.load(G, e)) { puts(e.c_str()); return 1; } }
  citystream::CityFile T; if (!T.open(a[2], unpack32, e)) { puts(e.c_str()); return 1; }
  FILE* list = c > 3 ? fopen(a[3], "w") : nullptr; std::map<std::string, size_t> bad, ok, why;
  const auto fail = [&](const std::string& w, double x, double y, const std::string& more = "") { ++bad[w]; if (list) fprintf(list, "ERROR %s (%.0f,%.0f) %s\n", w.c_str(), x, y, more.c_str()); };
  const auto reason = [&](const std::string& w, double x, double y) { ++why[w]; if (list) fprintf(list, "reason %s (%.0f,%.0f)\n", w.c_str(), x, y); };
  std::vector<Standing> S; std::unordered_map<int64_t, std::vector<int>> grid; const auto cell = [](double x, double y) { return (int64_t(std::floor(x / 25)) << 32) ^ (int64_t(std::floor(y / 25)) & 0xffffffff); };
  std::unordered_map<int64_t, std::vector<std::pair<double, double>>> trees, tall;   // what stands on the ground; what is tall enough to hide a sign
  for (int ty = -120; ty < 120; ++ty) for (int tx = -120; tx < 120; ++tx) { if (!T.has(citystream::Part::Tile, {tx, ty})) continue; citystream::RawTile R; if (!T.read({tx, ty}, R)) { fail("tile damaged", tx, ty); continue; } const double mx = (tx + .5) * 256, my = (ty + .5) * 256;
    for (auto& t : R.trees) { const double x = mx + t.x / 100., y = my + t.y / 100.; if (t.kind >= 19 && t.kind <= 28) continue;   // litter, leaves, patches and covers lie flat (kinds: Stream/CityStreetKit.h)
      trees[cell(x, y)].push_back({x, y}); if (t.kind < 2 || t.kind == 32 || t.kind == 33) tall[cell(x, y)].push_back({x, y});
      ++ok["things that stand on the ground"]; const double o = C.offRoad(x, y, 0); if (o < -.5) { fail("a thing stands in a lane of the core, kind " + std::to_string(t.kind), x, y, std::to_string(o)); } else if (o < 0) reason("a thing less than 50 cm inside the lane edge of the core, kind " + std::to_string(t.kind), x, y); }
    for (auto& s : R.signs) { if (!s.kind) { S.push_back({mx + s.x / 100., my + s.y / 100., s.z / 100., wrap(s.turn / 65536. * 2 * M_PI + M_PI), s.post, {}}); if (s.post >= F.posts.size()) { fail("post without a plan", S.back().x, S.back().y); S.pop_back(); } } else if (!S.empty() && S.back().post == s.post) S.back().plates.push_back({Sign(s.kind), s.value}); else fail("plate without a post", mx + s.x / 100., my + s.y / 100.); } }
  for (int i = 0; i < int(S.size()); ++i) grid[cell(S[size_t(i)].x, S[size_t(i)].y)].push_back(i);
  const auto near = [&](double x, double y, double r, const auto& f) { for (double dx = -25; dx <= 25; dx += 25) for (double dy = -25; dy <= 25; dy += 25) if (const auto g = grid.find(cell(x + dx, y + dy)); g != grid.end()) for (int i : g->second) if (std::hypot(S[size_t(i)].x - x, S[size_t(i)].y - y) < r) f(i, S[size_t(i)]); };
  const Way* W0 = C.ways().data(); std::vector<std::vector<const Edge*>> of(C.ways().size()); for (const Edge& q : C.edges()) of[size_t(q.way - W0)].push_back(&q);
  const auto has = [](const Standing& s, Sign k) { for (auto& p : s.plates) if (p.first == k) return true; return false; };
  // the edge a driver is on who passes this post
  const auto edgeAt = [&](const Standing& s, bool against, double& at) { const cf::Post& p = F.posts[s.post]; const Edge* best = nullptr; double least = 1e9; for (const Edge* q : of[p.road]) { const Projection g = q->project(p.at.x / 100., p.at.y / 100.); const double d = g.d + 3 * (1 - std::cos(q->at(g.s).h - s.h) * (against ? -1 : 1)); if (d < least) { least = d; best = q; at = q->project(s.x, s.y).s; if (std::abs(at - g.s) > 20) at = g.s; } } return best; };
  // the junction ahead: the last edge before a choice
  const auto ahead = [&](const Edge* q, double at, double most, const auto& stop) { double d = q->len - at; std::vector<const Edge*> way{q}; while (d < most && !stop(way.back())) { if (way.back()->next.size() != 1) break; const Edge* n = way.back()->next[0]; bool plain = true; for (const Edge* o : C.into(n->from)) plain &= o == way.back() || (o->way == n->way && o->from == n->to); if (!plain) break; if (std::find(way.begin(), way.end(), n) != way.end()) break; way.push_back(n); d += n->len; } return way; };
  const auto side = [](double t) { return t > .5 ? 4 : t < -.5 ? 1 : 2; };

  for (int i = 0; i < int(S.size()); ++i) {
    const Standing& s = S[size_t(i)]; const cf::Post& p = F.posts[s.post]; const cf::Road& R = F.net.roads[p.road]; double at = 0; const bool noEntry = has(s, Sign::NoEntry); const Edge* q = edgeAt(s, noEntry, at); ++ok["posts"];
    if (!q) { fail("no driver can see this post from the front", s.x, s.y); continue; }
    const Pose here = q->at(at); double off = 9; for (double d = -6; d <= 6; d += 1) { const double o = wrap(q->at(std::clamp(at + d, 0., q->len)).h + (noEntry ? M_PI : 0) - s.h); if (std::abs(o) < std::abs(off)) off = o; }   // within 6 m, for the hairpins
    double kink = 0; for (double d = -10; d < 10; d += 1) kink += std::abs(wrap(q->at(std::clamp(at + d + 1, 0., q->len)).h - q->at(std::clamp(at + d, 0., q->len)).h));
    if (std::abs(off) > .6 && kink > 1) reason("stands at a hairpin or kink, where the road turns by more than 57 degrees within 20 m: which way it faces is not clear-cut", s.x, s.y); else if (std::abs(off) > .6) fail("faces the wrong way", s.x, s.y, std::to_string(off));
    const double right = (s.x - here.x) * std::sin(s.h) - (s.y - here.y) * std::cos(s.h); if (right < 0 && !(q->oneWay)) fail("on the left of a two-way road", s.x, s.y);
    // where it stands
    const bool high = std::abs(s.z - .12) > .06; const double off_ = high ? 1 : C.offRoad(s.x, s.y, s.z - .12); if (off_ >= -.05 && off_ < .15) reason("post less than 15 cm beside the lane edge of the core, on the drawn pavement", s.x, s.y); if (off_ < -.05) reason("on drawn pavement, but inside the core's round filling of a junction or a crossing road's lane", s.x, s.y); if (off_ < -3) fail("in a carriageway", s.x, s.y, std::to_string(C.offRoad(s.x, s.y, s.z - .12)));
    if (C.insideBuilding(s.x, s.y)) fail("in a house", s.x, s.y);
    for (double dx = -25; dx <= 25; dx += 25) for (double dy = -25; dy <= 25; dy += 25) if (const auto g = trees.find(cell(s.x + dx, s.y + dy)); g != trees.end()) for (auto [x, y] : g->second) if (std::hypot(x - s.x, y - s.y) < .95) fail("in a tree, lamp or other thing", s.x, s.y);
    { const double ax = p.at.x / 100. - 20 * std::cos(s.h), ay = p.at.y / 100. - 20 * std::sin(s.h), dx = ax - s.x, dy = ay - s.y, l = std::hypot(dx, dy); bool hid = false;   // from the middle of the road 20 m before
      for (double gx = -25; gx <= 25; gx += 25) for (double gy = -25; gy <= 25; gy += 25) if (const auto g = tall.find(cell(s.x + gx, s.y + gy)); g != tall.end()) for (auto [x, y] : g->second) { const double t = ((x - s.x) * dx + (y - s.y) * dy) / l; if (t > .3 && t < l - 1 && std::abs((x - s.x) * dy - (y - s.y) * dx) / l < .8) hid = true; } if (hid) reason("a tree, shelter or column stands in the line of sight from 20 m", s.x, s.y); }
    near(s.x, s.y, .95, [&](int j, const Standing&) { if (j > i) fail("two posts in one place", s.x, s.y); });
    int limits = 0; for (auto& t : s.plates) limits += t.first == Sign::Limit || t.first == Sign::Zone30; if (limits > 1) fail("two limits on one post", s.x, s.y); if (has(s, Sign::Priority) && (has(s, Sign::GiveWay) || has(s, Sign::Stop))) fail("priority and give way on one post", s.x, s.y);
    for (auto [k, v] : s.plates) {
      ++ok["plates"];
      const auto yieldAhead = [&](bool stop, bool any) { const auto w = ahead(q, at, 30, [](const Edge*) { return false; }); double d = -at; for (const Edge* g : w) { for (auto& y : g->yields) if (d + y.s > -14 && d + y.s < 30 && (any || y.stop == stop)) return true; d += g->len; } return false; };
      if (k == Sign::GiveWay || k == Sign::Stop) { if (!yieldAhead(k == Sign::Stop, false)) fail("give way or stop, but no such rule in the core", s.x, s.y, std::to_string(R.id) + " at " + std::to_string(at) + " of " + std::to_string(q->len)); }
      else if (k == Sign::Priority) { const auto w = ahead(q, at, 60, [](const Edge*) { return false; }); bool y = false; for (const Edge* g : w) for (auto& z : g->yields) y |= g != q || z.s > at; if (y) fail("priority road, but one gives way", s.x, s.y); }
      else if (k == Sign::Limit || k == Sign::Zone30) { if (std::lround(q->limitKmh) != (k == Sign::Limit ? v : 30)) fail("another limit in the core", s.x, s.y, std::to_string(v)); if (!q->way->sureLimit) fail("limit sign for a limit nobody mapped", s.x, s.y); }
      else if (k == Sign::NoEntry) { if (!q->oneWay || !p.back) fail("no entry, but the core lets cars in", s.x, s.y); }
      else if (k == Sign::OneWay) { if (!q->oneWay) fail("one-way sign on a two-way road", s.x, s.y); }
      else if (k == Sign::Crossing) { const auto w = ahead(q, at, 16, [](const Edge*) { return false; }); bool z = false; double d = -at; for (const Edge* g : w) { for (auto& x : g->crossings) if (d + x.s > -3 && d + x.s < 16) z |= !C.crossings()[size_t(x.crossing)].signalled; d += g->len; } if (!z) { for (auto& x : C.crossings()) if (std::hypot(x.x - s.x, x.y - s.y) < 16 && !x.signalled) { z = true; break; } if (z) reason("crossing found beside the road, not on the edge", s.x, s.y); else fail("crossing sign without a crossing", s.x, s.y); } }
      else if (k == Sign::Roundabout) { const auto w = ahead(q, at, 40, [](const Edge* g) { for (const Edge* n : g->next) if (n->way->ring) return true; return false; }); bool r = false; for (const Edge* n : w.back()->next) r |= n->way->ring; if (!r) fail("roundabout sign without a roundabout", s.x, s.y); }
      else if (k == Sign::Residential || k == Sign::ResidentialEnd) { if (R.kind != cf::Living) fail("residential sign on another road", s.x, s.y); }
      else if (k == Sign::BusAgainst) { if (!q->oneWay || !R.bus[1]) fail("bus panel without the lane", s.x, s.y); }
      else if (k >= Sign::OnlyRight && k <= Sign::NoLeft) {
        const auto w = ahead(q, at, 60, [&](const Edge* g) { return F.net.roads[size_t(g->way - W0)].id && g->next.size() != 1; }); const Edge* g = w.back(); int can = 0; const auto turns = [&](const Edge* x) { int b = 0; for (const Edge* n : x->next) b |= side(wrap(n->hd[0] - x->endHeading())); return b; }; can = turns(g);
        const auto fits = [&](int m) { return k == Sign::OnlyRight ? m == 1 : k == Sign::OnlyLeft ? m == 4 : k == Sign::OnlyStraight ? m == 2 : k == Sign::StraightOrRight ? m == 3 : k == Sign::StraightOrLeft ? m == 6 : k == Sign::LeftOrRight ? m == 5 : k == Sign::NoRight ? !(m & 1) : !(m & 4); }; bool good = fits(can); for (const Edge* x : w) good |= fits(turns(x)) && x->next.size() && C.into(x->to).size() + x->next.size() > 2; if (!good) fail("turn sign against the core", s.x, s.y, std::to_string(R.id) + " " + std::to_string(int(k)) + " can " + std::to_string(can) + [&] { std::string t; for (const Edge* x : g->next) t += " " + std::to_string(int(x->way->id)) + ":" + std::to_string(wrap(x->hd[0] - g->endHeading())).substr(0, 5); return t; }()); }
    }
    near(s.x, s.y, 25, [&](int j, const Standing& o) { if (j <= i || std::cos(o.h - s.h) < .8 || F.posts[o.post].road != p.road) return; if ((has(s, Sign::Priority) && (has(o, Sign::GiveWay) || has(o, Sign::Stop))) || (has(o, Sign::Priority) && (has(s, Sign::GiveWay) || has(s, Sign::Stop)))) { double b = 0; if (edgeAt(o, false, b) == q) fail("priority and give way on the same stretch", s.x, s.y); } for (auto& t : s.plates) for (auto& u : o.plates) if (t.first == Sign::Limit && u.first == Sign::Limit && t.second != u.second) fail("two limits side by side", s.x, s.y); });
  }
  // --- does every rule have its sign
  std::set<uint32_t> up; for (auto& s : S) up.insert(s.post); std::unordered_map<uint32_t, std::vector<const cf::Post*>> planned; for (auto& p : F.posts) planned[p.road].push_back(&p);
  const auto plannedNear = [&](const Way* w, double x, double y, Sign k, double r) { const auto g = planned.find(uint32_t(w - W0)); if (g != planned.end()) for (auto* p : g->second) for (auto& t : p->plates) if (t.kind == uint8_t(k) && std::hypot(p->at.x / 100. - x, p->at.y / 100. - y) < r) return p->square ? 2 : 1; return 0; };
  const auto stands = [&](const Way* w, double x, double y, double h, double r, const auto& f) { bool y_ = false; near(x, y, r, [&](int, const Standing& s) { y_ |= std::cos(s.h - h) > .6 && f(s) && (F.posts[s.post].road == uint32_t(w - W0) || C.ways()[F.posts[s.post].road].id == w->id); }); return y_; };
  std::map<std::pair<const Way*, int>, std::vector<std::pair<double, int>>> said; for (auto& l : F.net.lines) if (!l.tram && l.kind != cf::SignalLine) said[{W0 + l.road, l.back}].push_back({l.s / 100., l.said});
  for (auto& y : C.yields()) { const Way* w = nullptr; for (const Edge* g : C.edgesNear(y.x, y.y)) if (g->way->id == y.way && g->project(y.x, y.y).d < .5 && std::cos(g->at(g->project(y.x, y.y).s).h - y.h) > .9) w = g->way; if (!w) continue; const Sign k = y.stop ? Sign::Stop : Sign::GiveWay; ++ok["give-way and stop rules"];
    if (y.guessed) { reason("give way only guessed: nothing stands there, nobody is judged", y.x, y.y); continue; } if (stands(w, y.x, y.y, y.h, 24, [&](const Standing& s) { return has(s, k); })) { ++ok["  with their sign"]; if (!y.posted) fail("the core does not know that the sign stands", y.x, y.y); continue; }
    const int pl = plannedNear(w, y.x, y.y, k, 1); if (pl == 2) reason("give way or stop on the hand-made ground: its posts come from the game", y.x, y.y); else if (pl) reason("give way or stop: no free spot for the post", y.x, y.y); else if (!y.sure) reason("give way of a slip road: the law for changing lanes, no sign", y.x, y.y); else fail("give way or stop without a sign", y.x, y.y); }
  for (const Edge& g : C.edges()) {
    if (g.oneWay && !g.way->ring) {   // its end
      bool mouth = false; const double back = g.endHeading() + M_PI; for (const Edge* q : C.into(g.to)) mouth |= q->way != g.way && std::abs(wrap(back - q->endHeading())) < 2.4; const Vec2 z = g.pts.back();
      const auto longer = [&] { const Edge* b = &g; double l = g.len; while (l < 14 && b->prev.size() == 1 && b->prev[0]->oneWay) { b = b->prev[0]; if (const Vec2 y = b->pts.back(); stands(b->way, y.x, y.y, b->endHeading() + M_PI, 45, [&](const Standing& s) { return has(s, Sign::NoEntry); })) return true; l += b->len; } return false; };
      if (mouth) { ++ok["one-way mouths"]; if (longer()) ++ok["  with no entry on the road just behind a piece shorter than 14 m"]; else if (stands(g.way, z.x, z.y, back, 45, [&](const Standing& s) { return has(s, Sign::NoEntry); })) ++ok["  with no entry"]; else if (const int pl = plannedNear(g.way, z.x, z.y, Sign::NoEntry, 45)) reason(pl == 2 ? "one-way mouth on the hand-made ground" : "one-way mouth: no free spot for the post", z.x, z.y); else { double l = 0; const Edge* b = &g; std::set<const Edge*> seen; while (l < 60 && seen.insert(b).second) { l += b->len; const auto& in = C.into(b->from); size_t out = 0; for (const Edge* o : b->prev.empty() ? std::vector<const Edge*>{} : b->prev[0]->next) out += o != b; if (in.size() != 1 || b->prev.size() != 1 || out) break; b = b->prev[0]; } bool behind = true; for (const Edge* f : b->prev) if (f->oneWay && !f->way->ring) { bool other = false; for (const Edge* o : C.into(b->from)) other |= o->way != f->way && o->len > 1 && std::abs(wrap(f->endHeading() + M_PI - o->endHeading())) < 2.4; if (other && !stands(f->way, b->pts[0].x, b->pts[0].y, f->endHeading() + M_PI, 45, [&](const Standing& s) { return has(s, Sign::NoEntry); })) behind = false; if (!other) behind = false; }
        if (l < 30 && behind) reason("one-way mouth between two points of one junction (a piece shorter than 30 m); the sign stands at the longer road behind it", z.x, z.y); else if (l < 14) reason("one-way mouth: the piece is shorter than 14 m, no place for a post outside the junction", z.x, z.y); else fail("one-way mouth without a sign", z.x, z.y, std::to_string(g.way->id) + " len " + std::to_string(int(l)) + " edge " + std::to_string(int(g.len)) + " in " + std::to_string(C.into(g.to).size()) + " out " + std::to_string(g.next.size()) + " w " + std::to_string(int(g.width)) + (behind ? " behind" : " not behind")); } }
    }
    for (const Edge* n : g.next) if (!n->tram && n->way->sureLimit && n->limitKmh != g.limitKmh && n->limitKmh != 50 && F.net.roads[size_t(n->way - W0)].kind != cf::Living) { ++ok["steps into another mapped limit"]; const Pose z = n->at(std::min(n->len, 14.)); const int want = int(n->limitKmh); if (stands(n->way, z.x, z.y, z.h, 45, [&](const Standing& s) { for (auto& t : s.plates) if ((t.first == Sign::Limit && t.second == want) || (t.first == Sign::Zone30 && want == 30)) return true; return false; })) ++ok["  with their sign "]; else if (const int pl = plannedNear(n->way, z.x, z.y, Sign::Limit, 45)) reason(pl == 2 ? "limit on the hand-made ground" : "limit: no free spot for the post", z.x, z.y); else if (n->len < 40) reason("limit begins on a piece shorter than 40 m", z.x, z.y); else fail("mapped limit begins without a sign", z.x, z.y, std::to_string(n->way->id)); }
  }
  size_t all = 0; for (auto& [w, n] : bad) all += n; printf("%s: %zu errors\n", a[1], all); for (auto& [w, n] : bad) printf("  ERROR %s: %zu\n", w.c_str(), n); for (auto& [w, n] : ok) printf("  %s: %zu\n", w.c_str(), n); for (auto& [w, n] : why) printf("  reason: %s: %zu\n", w.c_str(), n); if (list) fclose(list); return all > 0;
}
