// Junctions: which points belong together, where one stops, who waits for whom, and lights with phases that do not contradict each other.
#pragma once
#include <functional>
#include <numeric>
#include <queue>
#include "roads.h"

namespace citymap {

struct Net {
  std::vector<cf::Node> node;                      // cm
  std::vector<int64_t> osmNode;
  std::vector<const Tags*> tags;                   // of the points, null if none
  std::vector<Road> road;
  std::vector<std::vector<std::pair<int, int>>> at;  // drivable roads through a point: road, position
  V place(uint32_t n) const { return {node[n].x / 100.0, node[n].y / 100.0}; }
};

struct Step { int road = -1, dir = 1, k = 0; };      // standing at point k of a road, travelling along dir
inline bool same(const Step& a, const Step& b) { return a.road == b.road && a.dir == b.dir && a.k == b.k; }

struct Walk { Step s; double d; };                    // d: metres of road from the point one started at

struct Approach {
  Step in;                                            // arrives at the first point of the junction
  double h = 0; V at; double edge = 0;                // heading there; from the point back to the edge of the crossing road
  std::vector<Walk> back;                             // the road behind, up to 60 m or the next junction
  double line = -1;                                   // metres before the point
  cf::Said who = cf::Inferred;
  bool light = false; int phase = 0;
};

struct Junction { std::vector<uint32_t> n; V c; double radius = 0; std::vector<Approach> in; int controller = -1; bool lights = false; };

class Planner {
 public:
  Net& N;
  cf::Net& out;
  std::vector<int> of;                                // junction of a point, -1 none
  std::vector<Junction> J;
  std::map<std::string, size_t> count;
  Planner(Net& n, cf::Net& o) : N(n), out(o) {}

  int arms(uint32_t n) const { int c = 0; for (auto [r, k] : N.at[n]) c += k == 0 || k + 1 == int(N.road[size_t(r)].n.size()) ? 1 : 2; return c; }
  const Tags& tags(uint32_t n) const { static const Tags none; return N.tags[n] ? *N.tags[n] : none; }
  bool may(int r, int dir) const { return dir > 0 || !N.road[size_t(r)].one; }

  // The drivers who arrive at a point.
  std::vector<Step> into(uint32_t n) const {
    std::vector<Step> v;
    for (auto [r, k] : N.at[n]) { const int last = int(N.road[size_t(r)].n.size()) - 1; if (k > 0) v.push_back({r, 1, k}); if (k < last && may(r, -1)) v.push_back({r, -1, k}); }
    return v;
  }
  std::vector<Step> outOf(uint32_t n) const {
    std::vector<Step> v;
    for (auto [r, k] : N.at[n]) { const int last = int(N.road[size_t(r)].n.size()) - 1; if (k < last) v.push_back({r, 1, k}); if (k > 0 && may(r, -1)) v.push_back({r, -1, k}); }
    return v;
  }
  uint32_t point(const Step& s) const { return N.road[size_t(s.road)].n[size_t(s.k)]; }
  V where(const Step& s) const { return N.road[size_t(s.road)].p[size_t(s.k)]; }
  double inHead(const Step& s) const { return N.road[size_t(s.road)].heading(size_t(s.k), s.dir); }
  double outHead(const Step& s) const { return N.road[size_t(s.road)].leaving(size_t(s.k), s.dir); }

  // One point back or on, across the ends of ways where only the tags change. False where there is a choice, or nothing.
  bool move(Step& s, int sign, double& d) const {
    const Road& r = N.road[size_t(s.road)];
    const int k = s.k + sign * s.dir;
    if (k >= 0 && k < int(r.n.size())) { d += std::abs(r.cum[size_t(k)] - r.cum[size_t(s.k)]); s.k = k; return true; }
    const uint32_t n = point(s);
    if (arms(n) != 2) return false;
    for (const Step& q : sign < 0 ? into(n) : outOf(n)) if (q.road != s.road) { s = q; return move(s, sign, d); }
    return false;
  }
  std::vector<Walk> walk(Step s, int sign, double most) const {  // stops at the next point with a choice, which is still in the list
    std::vector<Walk> v{{s, 0}};
    double d = 0;
    while (d < most) { const Step was = s; if (!move(s, sign, d)) break; if (same(s, was)) break; v.push_back({s, d}); if (arms(point(s)) > 2) break; }
    return v;
  }

  // The road that crosses there: from the point to its edge, along the approach.
  double edge(const Step& s) const {
    const Road& me = N.road[size_t(s.road)];
    const double h = inHead(s); double c = 0;
    for (auto [r, k] : N.at[point(s)]) {
      if (r == s.road) continue;
      const Road& q = N.road[size_t(r)];
      for (int m : {k - 1, k + 1}) if (m >= 0 && m < int(q.n.size())) { const double g = head(N.place(q.n[size_t(k)]), N.place(q.n[size_t(m)])), x = std::abs(std::sin(g - h)); if (x > 0.5) c = std::max(c, q.width / 2 / x + std::abs(std::cos(g - h) / x) * me.width / 2); }
    }
    return std::min(c, 25.0);
  }

  // Metres before a point, walking back -> a road and a place on it.
  bool line(const std::vector<Walk>& back, double d, cf::Line& l) const {
    size_t i = 1;
    while (i + 1 < back.size() && back[i].d < d) ++i;
    if (back.size() < 2) return false;
    if (i + 1 < back.size() && back[i].d - d < 0.6) ++i;      // not on the point itself, where the zebra may be: a little before it, on the next stretch
    d = std::min(d, back[i].d - std::min(0.6, (back[i].d - back[i - 1].d) / 2));
    const Step& s = back[i].s;                        // the line lies between this point and the next one on
    const Road& r = N.road[size_t(s.road)];
    const double s0 = r.cum[size_t(s.k)], along = s0 + s.dir * (back[i].d - d);
    l.road = uint32_t(s.road); l.back = s.dir < 0; l.s = uint32_t(std::lround(std::clamp(along, 0.0, r.cum.back()) * 100));
    return true;
  }

  static bool signalled(const Tags& t) { return tag(t, "crossing") == "traffic_signals" || tag(t, "crossing:signals") == "yes" || (tag(t, "highway") == "crossing" && tag(t, "traffic_signals") == "pedestrian_crossing"); }
  static bool zebra(const Tags& t) { if (tag(t, "highway") != "crossing" && tag(t, "crossing").empty()) return false; const auto& c = tag(t, "crossing"); return c != "no" && c != "unmarked" && c != "informal" && (tag(t, "crossing:markings") != "no" || signalled(t)); }
  int said(const Tags& t, const Step& s, const char* key) const {  // 1 meant for this driver, -1 for the other one, 0 the map does not say
    const auto& v = tag(t, key);
    if (v != "forward" && v != "backward") return 0;
    const Road& r = N.road[size_t(s.road)];
    return (v == "forward") == ((s.dir > 0) != r.reversed) ? 1 : -1;
  }

  void group() {
    const size_t n = N.node.size();
    std::vector<int> up(n, -1);
    std::vector<std::array<int32_t, 4>> box(n);
    for (uint32_t i = 0; i < n; ++i) if (arms(i) >= 3) { up[i] = int(i); box[i] = {N.node[i].x, N.node[i].y, N.node[i].x, N.node[i].y}; }
    const auto top = [&](int i) { while (up[size_t(i)] != i) i = up[size_t(i)] = up[size_t(up[size_t(i)])]; return i; };
    std::vector<std::tuple<double, int, int>> near;
    for (const Road& r : N.road) {
      if (!r.drivable) continue;
      int last = -1; double s = 0;
      for (size_t k = 0; k < r.n.size(); ++k) { if (up[r.n[k]] < 0) continue; if (last >= 0 && r.cum[k] - s < (r.rank > Side || r.ring || r.link ? 28 : 12)) near.push_back({r.cum[k] - s, last, int(r.n[k])}); last = int(r.n[k]); s = r.cum[k]; }
    }
    for (uint32_t i = 0; i < n; ++i) if (up[i] >= 0) for (auto [r, k] : N.at[i]) for (int dir : {1, -1}) {  // also over the end of a way, where only the tags change
      const Road& q = N.road[size_t(r)]; const int last = int(q.n.size()) - 1;
      if (dir > 0 ? k == last : k == 0) continue;
      Step s{r, dir, k}; double d = 0; const double most = q.rank > Side || q.ring || q.link ? 28 : 12;
      while (d < most) { const int m = s.k + s.dir; const Road& e = N.road[size_t(s.road)];
        if (m >= 0 && m < int(e.n.size())) { d += std::abs(e.cum[size_t(m)] - e.cum[size_t(s.k)]); s.k = m; if (up[e.n[size_t(m)]] >= 0) break; continue; }
        const uint32_t at = e.n[size_t(s.k)]; bool on = false;
        if (N.at[at].size() == 2) for (auto [r2, k2] : N.at[at]) if (r2 != s.road) { s = {r2, k2 == 0 ? 1 : -1, k2}; on = true; break; }
        if (!on) break;
      }
      const uint32_t e = N.road[size_t(s.road)].n[size_t(s.k)];
      if (d < most && e != i && up[e] >= 0) near.push_back({d, int(std::min(i, e)), int(std::max(i, e))});
    }
    std::sort(near.begin(), near.end());
    for (auto [d, a, b] : near) {
      const int p = top(a), q = top(b);
      if (p == q) continue;
      auto &u = box[size_t(p)], &v = box[size_t(q)];
      const std::array<int32_t, 4> w{std::min(u[0], v[0]), std::min(u[1], v[1]), std::max(u[2], v[2]), std::max(u[3], v[3])};
      if (std::hypot(w[2] - w[0], w[3] - w[1]) > 8500) continue;
      up[size_t(q)] = p; u = w;
    }
    of.assign(n, -1);
    std::map<int, int> id;
    for (uint32_t i = 0; i < n; ++i) if (up[i] >= 0) { auto [it, fresh] = id.try_emplace(top(int(i)), int(J.size())); if (fresh) J.emplace_back(); of[i] = it->second; J[size_t(it->second)].n.push_back(i); }
    for (Junction& j : J) {
      for (uint32_t i : j.n) { const V p = N.place(i); j.c.x += p.x / double(j.n.size()); j.c.y += p.y / double(j.n.size()); }
      for (uint32_t i : j.n) j.radius = std::max(j.radius, len(N.place(i) - j.c));
      const int me = int(&j - J.data());
      for (uint32_t i : j.n) for (const Step& s : into(i)) {
        Approach a; a.in = s; a.back = walk(s, -1, 60);
        if (a.back.size() < 2) continue;
        const uint32_t from = point(a.back.back().s);
        if (of[from] == me && a.back.back().d < 60) continue;  // inside the junction
        a.h = inHead(s); a.at = where(s); a.edge = edge(s);
        j.in.push_back(std::move(a));
      }
    }
  }

  // Where to stop on an approach: before the zebra, else before the crossing road. at: where the map puts the light or sign, -1 unknown.
  double stopAt(const Approach& a, double at) const {
    double z = -1;
    for (size_t i = 0; i < a.back.size(); ++i) {
      const Walk& w = a.back[i];
      if (w.d > std::max(24.0, at + 4) || (i + 1 == a.back.size() && of[point(w.s)] >= 0 && i)) break;
      if (zebra(tags(point(w.s))) && (at < 0 || std::abs(w.d - at) < 9 || w.d > at)) z = w.d;
    }
    if (z >= 0 && z + 3.6 > a.edge) return z + 3.6;
    if (at >= 0) return std::max(at, a.edge + 1);
    return a.edge + 1.5;
  }

  static bool clash(const Approach& a, const Approach& b, double reach) {  // would they meet if both went straight on?
    const double d = std::abs(wrap(a.h - b.h));
    if (d < 0.61 || d > 2.62) return false;
    const double x = std::sin(b.h - a.h), dx = b.at.x - a.at.x, dy = b.at.y - a.at.y;
    const double s = (dx * std::sin(b.h) - dy * std::cos(b.h)) / x, t = (dx * std::sin(a.h) - dy * std::cos(a.h)) / x;
    return s > -8 && s < reach && t > -8 && t < reach;
  }

  void lights() {
    // 1 which approaches have a light on the map
    std::set<uint32_t> used;
    for (Junction& j : J) {
      std::set<uint32_t> inside;
      for (uint32_t i : j.n) if (tag(tags(i), "highway") == "traffic_signals") { inside.insert(i); used.insert(i); }
      size_t mapped = 0, crossings = 0; int top = 0;
      std::set<std::string> crossingStreets;
      for (Approach& a : j.in) {
        top = std::max(top, int(N.road[size_t(a.in.road)].rank));
        for (size_t i = 0; i < a.back.size(); ++i) {
          const Walk& w = a.back[i];
          const uint32_t n = point(w.s);
          if (i && of[n] >= 0) break;
          if (w.d < 30 && i && signalled(tags(n))) { ++crossings; crossingStreets.insert(N.road[size_t(w.s.road)].name()); }
          if (tag(tags(n), "highway") != "traffic_signals") continue;
          const int s = said(tags(n), w.s, "traffic_signals:direction");
          if (s < 0) continue;
          if (!s && !N.road[size_t(w.s.road)].one && i) {  // could be for the other way: it belongs to the nearer junction
            const auto on = walk({w.s.road, -w.s.dir, w.s.k}, 1, 60);
            if (on.back().d < w.d && of[point(on.back().s)] >= 0) continue;
          }
          a.light = true; a.who = cf::Mapped; a.line = stopAt(a, i ? w.d : -1); used.insert(n);
          break;
        }
        if (!a.light && inside.count(point(a.in))) { a.light = true; a.who = cf::Mapped; a.line = stopAt(a, -1); }
        mapped += a.light;
      }
      j.lights = mapped > 0 || !inside.empty() || (crossings >= 2 && crossingStreets.size() >= 2 && top >= Collector);
      if (!j.lights) continue;
      ++count["junctions with lights"];
      // 2 the others: a slip road or a small street gives way, everybody else gets a light too, or the phases would mean nothing
      for (Approach& a : j.in) {
        if (a.light) { ++count["approaches with a mapped light"]; continue; }
        const Road& r = N.road[size_t(a.in.road)];
        bool sign = r.link || (r.rank <= Side && top >= Main);
        for (const Walk& w : a.back) if (w.d < 30) { const auto& h = tag(tags(point(w.s)), "highway"); sign |= (h == "give_way" || h == "stop") && said(tags(point(w.s)), w.s, "direction") >= 0; }
        const bool crosses = std::any_of(j.in.begin(), j.in.end(), [&](const Approach& b) { return &b != &a && clash(a, b, 2 * j.radius + 25); });
        if (sign || !crosses) continue;
        a.light = true; a.who = cf::Inferred; a.line = stopAt(a, -1); ++count["approaches given a light by rule"];
      }
      phases(j);
    }
    // 3 crossings with lights of their own
    std::vector<uint32_t> alone;
    for (uint32_t i = 0; i < N.node.size(); ++i) {
      if (N.at[i].empty() || used.count(i)) continue;
      const Tags& t = tags(i);
      if (!signalled(t) && tag(t, "highway") != "traffic_signals") continue;
      if (of[i] >= 0 && J[size_t(of[i])].lights) continue;
      bool near = false;
      for (auto [r, k] : N.at[i]) for (int dir : {1, -1}) { const auto w = walk({r, dir, k}, 1, 40); const int o = of[point(w.back().s)]; near |= o >= 0 && J[size_t(o)].lights; }
      if (!near) alone.push_back(i);
    }
    std::vector<std::vector<uint32_t>> sets;
    for (uint32_t i : alone) {
      auto it = std::find_if(sets.begin(), sets.end(), [&](auto& v) { return std::any_of(v.begin(), v.end(), [&](uint32_t q) { return len(N.place(q) - N.place(i)) < 26; }); });
      if (it == sets.end()) sets.push_back({i}); else it->push_back(i);
    }
    for (auto& v : sets) {
      cf::Controller c; V m;
      for (uint32_t i : v) { m.x += N.place(i).x / double(v.size()); m.y += N.place(i).y / double(v.size()); }
      c.at = {int32_t(std::lround(m.x * 100)), int32_t(std::lround(m.y * 100))}; c.radius = 60;
      c.green = {40, 14}; c.offset = uint8_t(std::abs(int(m.x + m.y)) % 61);
      const uint32_t id = uint32_t(out.controllers.size());
      bool any = false;
      for (uint32_t i : v) for (const Step& s : into(i)) {
        if (said(tags(i), s, "traffic_signals:direction") < 0) continue;
        const auto back = walk(s, -1, 20);
        cf::Line l; l.kind = cf::SignalLine; l.junction = id; l.phase = 0; l.said = cf::Mapped;
        if (line(back, zebra(tags(i)) ? 3.6 : 1.0, l)) { out.lines.push_back(l); any = true; }
        ped[i] = {id, 1};
      }
      if (any) { out.controllers.push_back(c); ++count["crossings with lights of their own"]; }
      else for (uint32_t i : v) ped.erase(i);
    }
  }

  std::map<uint32_t, std::pair<uint32_t, uint8_t>> ped;  // zebra -> controller, phases in which traffic crosses it

  void phases(Junction& j) {
    std::vector<Approach*> A;
    for (Approach& a : j.in) if (a.light) A.push_back(&a);
    if (A.empty()) { j.lights = false; return; }
    const size_t n = A.size();
    std::vector<std::vector<char>> x(n, std::vector<char>(n, 0));
    for (size_t i = 0; i < n; ++i) for (size_t k = 0; k < i; ++k) x[i][k] = x[k][i] = clash(*A[i], *A[k], 2 * j.radius + 25);
    std::vector<size_t> order(n);
    std::iota(order.begin(), order.end(), size_t(0));
    const auto rank = [&](size_t i) { const Road& r = N.road[size_t(A[i]->in.road)]; return r.rank * 10 + r.car[A[i]->in.dir < 0]; };
    std::stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) { return rank(a) > rank(b); });
    std::vector<int> col(n, -1);
    int P = 0;
    for (size_t i : order) {
      int best = -1; double like = -2;
      for (int c = 0; c < P; ++c) {
        bool ok = true; double l = -1;
        for (size_t k = 0; k < n; ++k) if (col[k] == c) { ok = ok && !x[i][k]; l = std::max(l, std::abs(std::cos(A[i]->h - A[k]->h))); }
        if (ok && l > like) { like = l; best = c; }  // with those who come the same way or head on
      }
      if (best < 0) { if (P < 4) best = P++; else { size_t least = n + 1; for (int c = 0; c < P; ++c) { size_t q = 0; for (size_t k = 0; k < n; ++k) q += col[k] == c && x[i][k]; if (q < least) { least = q; best = c; } } count["approaches forced into a phase that clashes"]++; } }
      col[i] = best;
    }
    cf::Controller c;
    c.at = {int32_t(std::lround(j.c.x * 100)), int32_t(std::lround(j.c.y * 100))};
    c.radius = uint16_t(std::lround((j.radius + 8) * 10));
    c.amber = amber; c.clear = uint8_t(std::clamp(2 + int(j.radius / 14), 2, 5));
    for (int p = 0; p < P; ++p) {
      double w = 0;
      for (size_t i = 0; i < n; ++i) if (col[i] == p) { const Road& r = N.road[size_t(A[i]->in.road)]; w = std::max(w, 7.0 * r.car[A[i]->in.dir < 0] + (r.rank >= Main ? 10 : r.rank == Collector ? 5 : 0)); }
      c.green.push_back(uint8_t(std::clamp(10 + w, 15.0, P > 2 ? 32.0 : 42.0)));
    }
    if (P == 1) c.green.push_back(14);  // nobody crosses: the red belongs to those on foot
    const int round = std::accumulate(c.green.begin(), c.green.end(), 0) + int(c.green.size()) * (c.amber + c.clear);
    c.offset = uint8_t(std::min(255, int(std::abs(j.c.x + j.c.y) / 11) % round));  // neighbours turn green one after the other
    j.controller = int(out.controllers.size());
    for (size_t i = 0; i < n; ++i) {
      A[i]->phase = col[i];
      cf::Line l; l.kind = cf::SignalLine; l.junction = uint32_t(j.controller); l.phase = uint8_t(col[i]); l.said = A[i]->who;
      if (line(A[i]->back, A[i]->line, l)) out.lines.push_back(l);
    }
    out.controllers.push_back(c);
    count["phases " + std::to_string(c.green.size())]++;
    // who walks when: a crossing on the way in is free while that way is red; on the way out, while those who go straight on to it are red
    for (uint32_t i : j.n) {
      for (const Step& s : outOf(i)) {
        for (const Walk& w : walk(s, 1, 40)) {
          const uint32_t z = point(w.s);
          if (w.d > 0 && of[z] >= 0) break;
          if (!signalled(tags(z)) || of[z] >= 0) continue;
          uint8_t bits = 0;
          const double h = outHead(s);
          for (const Approach* a : A) if (std::abs(wrap(a->h - h)) < 0.8) bits |= uint8_t(1 << a->phase);
          exits[z].first = uint32_t(j.controller); exits[z].second |= bits;
        }
      }
    }
    for (const Approach* a : A) for (const Walk& w : a->back) if (w.d < a->line && signalled(tags(point(w.s)))) { auto& e = entries[point(w.s)]; e.first = uint32_t(j.controller); e.second |= uint8_t(1 << a->phase); }
    for (auto& [z, e] : entries) if (e.first == uint32_t(j.controller)) ped[z] = {e.first, e.second};
    for (auto& [z, e] : exits) if (e.first == uint32_t(j.controller) && e.second) {
      auto [it, fresh] = ped.try_emplace(z, e);
      const uint8_t all = uint8_t((1 << c.green.size()) - 1);
      if (!fresh && it->second.first == e.first && (it->second.second | e.second) != all) it->second.second |= e.second;
      if (fresh && it->second.second == all) ped.erase(it);
    }
    entries.clear(); exits.clear();
  }
  uint8_t amber = 3;
  std::map<uint32_t, std::pair<uint32_t, uint8_t>> entries, exits;

  double weight(int r) const { const Road& q = N.road[size_t(r)]; return q.ring ? 20 : double(q.rank) - (q.link ? 0.5 : 0); }

  // Do these two meet at the point? Everybody keeps right, so an arm is left a little to one side of where it is entered.
  bool meet(uint32_t n, const Step& a, const Step& b) const {
    const auto ways = [&](const Step& s) { std::vector<double> v; const double h = inHead(s); for (const Step& o : outOf(n)) { const double g = outHead(o); if (std::abs(wrap(g - h)) < 2.6) v.push_back(g - 0.02); } return v; };
    const double ia = inHead(a) + M_PI + 0.02, ib = inHead(b) + M_PI + 0.02;
    const auto turn = [](double from, double to) { double d = std::fmod(to - from, 2 * M_PI); return d < 0 ? d + 2 * M_PI : d; };
    for (double x : ways(a)) for (double y : ways(b)) {
      if (std::abs(wrap(x - y)) < 1e-9) return true;
      const double span = turn(ia, x), p = turn(ia, ib), q = turn(ia, y);
      if ((p < span) != (q < span)) return true;
    }
    return false;
  }

  // Who gives way where the map has no sign. Four answers, and only the first two have a sign to show for it:
  //   Inferred   the law or other mapped facts settle it (see below): a line and a sign
  //   Inferred   a slip road that runs into the road beside it: the law for changing lanes, no sign (merging)
  //   Invented   a side street meets a boulevard and nobody has mapped the sign that surely stands there: traffic behaves so, nothing is put up or judged
  //   nothing    the law's own rule, priority from the right
  bool romania = true;
  std::set<std::pair<uint32_t, int>> merging;         // road and direction of slip roads that give way by the law for changing lanes
  std::map<std::string, std::pair<int, int>> votes;   // street -> mapped signs of others that give way to it, and its own
  std::map<uint32_t, std::vector<Step>> mappedAt;     // points where arms with a mapped sign arrive
  static int national(const Tags& t) { int c = 0; for (const auto& p : split(tag(t, "ref"), ';')) { const size_t a = p.find_first_not_of(' '); const std::string q = a == std::string::npos ? "" : p.substr(a); c = std::max(c, q.starts_with("DN") || (q.size() > 1 && q[0] == 'A' && isdigit(q[1])) ? 3 : q.starts_with("DJ") ? 2 : q.starts_with("DC") ? 1 : 0); } return c; }
  bool onItsPoint(const Step& s) const { double least = 1e9; for (const Step& q : into(point(s))) least = std::min(least, weight(q.road)); return weight(s.road) <= least + 0.1; }
  int mappedSign(const Step& s, const std::vector<Walk>& back, double& at) const {  // 1 stop, 2 give way
    for (size_t i = 0; i < back.size(); ++i) {
      const uint32_t q = point(back[i].s);
      if (i && of[q] >= 0) break;
      const auto& h = tag(tags(q), "highway");
      if (h != "give_way" && h != "stop") continue;
      const int d = said(tags(q), back[i].s, "direction");
      if (d < 0 || (!i && !onItsPoint(s))) continue;
      if (!d && i && !N.road[size_t(back[i].s.road)].one) { const auto on = walk({back[i].s.road, -back[i].s.dir, back[i].s.k}, 1, 60); if (on.back().d < back[i].d && of[point(on.back().s)] >= 0) continue; }
      at = i ? back[i].d : -1;
      return h == "stop" ? 1 : 2;
    }
    return 0;
  }
  void findMapped() {
    for (Junction& j : J) for (uint32_t n : j.n) {
      const auto I = into(n);
      for (const Step& s : I) {
        double at = -1; const auto back = walk(s, -1, 40);
        if (back.size() < 2 || !mappedSign(s, back, at)) continue;
        mappedAt[n].push_back(s);
        const std::string& mine = N.road[size_t(s.road)].name(); std::set<std::string> to;
        for (const Step& q : I) if (q.road != s.road && !N.road[size_t(q.road)].ring && N.road[size_t(q.road)].name() != mine && !N.road[size_t(q.road)].name().empty() && meet(n, s, q)) to.insert(N.road[size_t(q.road)].name());
        for (const auto& w : to) ++votes[w].first;
        if (!to.empty()) ++votes[mine].second;
      }
    }
  }
  int givesWay(uint32_t n, const Step& s, const std::vector<Step>& I, std::string& why) const {  // -1 not at all, 0 merging, else cf::Said + 1
    const Road& me = N.road[size_t(s.road)]; int best = -1; const double h = inHead(s);
    const auto take = [&](int v, const char* w) { if (v > best || (v == cf::Inferred + 1 && best != v)) { best = v; why = w; } };
    if (const auto m = mappedAt.find(n); m != mappedAt.end()) for (const Step& q : m->second)
      if (!same(q, s) && std::abs(wrap(inHead(q) - h)) > 2.3 && (N.road[size_t(q.road)].name() == me.name() || weight(q.road) >= weight(s.road) - 0.1)) take(cf::Inferred + 1, "opposite a mapped sign");
    for (const Step& q : I) {
      if ((q.road == s.road && q.dir != s.dir) || same(q, s) || !meet(n, s, q)) continue;
      const Road& M = N.road[size_t(q.road)];
      if (M.ring && !me.ring) { if (M.circle) take(cf::Invented + 1, "guess: into a round square that is no roundabout on the map"); else take(cf::Inferred + 1, "into a roundabout"); continue; }
      if (weight(q.road) <= weight(s.road) + 0.1) continue;
      const auto v = votes.find(M.name());
      const auto& p = tag(M.way->t, "priority_road");
      if (me.link && std::abs(wrap(inHead(q) - h)) < 0.8) take(0, "slip road, changes lanes into the road beside it");
      else if (p == "yes" || p == "designated" || p == "yes_unposted") take(cf::Inferred + 1, "onto a road tagged as priority road");
      else if (romania && national(M.way->t) >= 2 && national(M.way->t) > national(me.way->t)) take(cf::Inferred + 1, "onto a national or county road (Reg. art. 135)");
      else if (me.rank == Living && M.rank > Living) take(cf::Inferred + 1, "out of a residential zone");
      else if (v != votes.end() && !M.name().empty() && v->second.first >= 2 && v->second.second == 0) take(cf::Inferred + 1, "onto a street that others give way to, mapped at least twice");
      else if (M.rank >= Boulevard || (M.rank >= Main && me.rank <= Side && M.car[0] + M.car[1] > 2)) take(cf::Invented + 1, "guess: unmapped sign at a boulevard");
    }
    return best;
  }

  void signs() {
    findMapped();
    for (Junction& j : J) for (uint32_t n : j.n) {
      const auto I = into(n);
      if (j.lights && !std::any_of(j.in.begin(), j.in.end(), [&](const Approach& a) { return point(a.in) == n && !a.light; })) continue;
      // signs on the point itself are meant for the smallest road
      const auto& own = tag(tags(n), "highway");
      double least = 1e9;
      for (const Step& s : I) least = std::min(least, weight(s.road));
      for (const Step& s : I) {
        Approach a; a.in = s; a.back = walk(s, -1, 40); a.edge = edge(s);
        if (a.back.size() < 2) continue;
        if (j.lights) { const auto it = std::find_if(j.in.begin(), j.in.end(), [&](const Approach& q) { return same(q.in, s); }); if (it == j.in.end() || it->light) continue; }
        double at = -1; const int kind = mappedSign(s, a.back, at);
        cf::Line l;
        if (kind) {
          l.kind = kind == 1 ? cf::StopLine : cf::GiveWayLine; l.said = cf::Mapped;
          if (line(a.back, stopAt(a, at), l)) { out.lines.push_back(l); ++count["mapped signs"]; }
          continue;
        }
        if (a.back.back().d < 7 && of[point(a.back.back().s)] == int(&j - J.data())) continue;  // the middle of a wide junction
        if (own == "give_way" || own == "stop") if (weight(s.road) > least + 0.1) continue;
        std::string why; const int who = givesWay(n, s, I, why);
        if (who < 0) { if (std::any_of(I.begin(), I.end(), [&](const Step& q) { return !(q.road == s.road && q.dir != s.dir) && !same(q, s) && weight(q.road) > weight(s.road) + 0.1 && meet(n, s, q); })) ++count["give way: none, priority from the right although the other road is greater"]; continue; }
        l.kind = cf::GiveWayLine; l.said = uint8_t(who ? who - 1 : cf::Inferred);
        if (line(a.back, stopAt(a, -1), l)) { out.lines.push_back(l); ++count["give way: " + why]; if (!who) merging.insert({l.road, l.back}); }
      }
    }
    // A mapped sign on a road that runs from one point of a lit junction to another is none of the ways into it, so the loop above never sees it. It
    // holds where it stands (Piata Romana: the north-east arc gives way before Catargiu).
    for (const Junction& j : J) if (j.lights) for (uint32_t n : j.n) for (const Step& s : into(n)) {
      if (std::any_of(j.in.begin(), j.in.end(), [&](const Approach& q) { return same(q.in, s); })) continue;
      Approach a; a.in = s; a.back = walk(s, -1, 40); a.edge = edge(s); double at = -1;
      if (a.back.size() < 2) continue;
      const int kind = mappedSign(s, a.back, at); if (!kind || at < 0) continue;
      cf::Line l; l.kind = kind == 1 ? cf::StopLine : cf::GiveWayLine; l.said = cf::Mapped;
      if (!line(a.back, stopAt(a, at), l)) continue;
      // Behind a light of its own the sign only counts while the light is off: then it stays away. Behind a fork it is another matter.
      bool lit = false; const auto far = walk(s, -1, 60);
      for (size_t i = 0; i < far.size() && !lit && (!i || arms(point(far[i].s)) == 2); ++i) lit = (i && (signalled(tags(point(far[i].s))) || tag(tags(point(far[i].s)), "highway") == "traffic_signals")) || std::any_of(out.lines.begin(), out.lines.end(), [&](const cf::Line& q) { return !q.tram && q.road == uint32_t(far[i].s.road) && q.back == (far[i].s.dir < 0); });
      if (lit) { ++count["mapped signs inside a junction, behind a light: only for when it is off"]; continue; }
      out.lines.push_back(l); ++count["mapped signs inside a junction"];
    }
    std::vector<cf::Line> keep;                       // two approaches can share a stretch: one line is enough
    std::sort(out.lines.begin(), out.lines.end(), [](const cf::Line& a, const cf::Line& b) { return std::tie(a.tram, a.road, a.back, a.s, a.kind) < std::tie(b.tram, b.road, b.back, b.s, b.kind); });
    for (const cf::Line& l : out.lines) if (keep.empty() || keep.back().tram != l.tram || keep.back().road != l.road || keep.back().back != l.back || l.s - keep.back().s > 250) keep.push_back(l);
    out.lines = std::move(keep);
    twice();
  }
  // Two lines of one light within 14 m on the same way in, without a junction between them: the first one one meets stays.
  void twice() {
    std::map<std::pair<uint32_t, uint8_t>, std::vector<size_t>> on; std::vector<char> gone(out.lines.size(), 0);
    for (size_t i = 0; i < out.lines.size(); ++i) if (const cf::Line& l = out.lines[i]; !l.tram && l.kind == cf::SignalLine) on[{l.road, l.back}].push_back(i);
    for (size_t i = 0; i < out.lines.size(); ++i) {
      const cf::Line& l = out.lines[i]; if (l.tram || l.kind != cf::SignalLine) continue;
      const int dir = l.back ? -1 : 1; Step s{int(l.road), dir, 0}; double run = 0, from = l.s / 100.0;
      const Road* r = &N.road[size_t(s.road)]; bool first = true;
      while (run < 14) {
        const auto it = on.find({uint32_t(s.road), uint8_t(s.dir < 0)});
        if (it != on.end()) for (size_t j : it->second) if (j != i && !gone[j]) { const double x = run + (out.lines[j].s / 100.0 - from) * s.dir; const cf::Line& m = out.lines[j]; if (x > (first ? 0.0 : -0.01) && x < 14 && !gone[i]) {
          bool between = false;
          for (size_t k = 0; first && k < r->n.size(); ++k) if ((r->cum[k] - from) * dir > 0 && (r->cum[k] - out.lines[j].s / 100.0) * dir < 0) between |= arms(r->n[k]) > 2;
          if (!between && m.junction == l.junction && m.phase == l.phase) { gone[j] = 1; ++count["the same light mapped twice in a row: one line"]; } } }
        const double end = s.dir > 0 ? r->cum.back() : 0; run += std::abs(end - from);
        const uint32_t n = s.dir > 0 ? r->n.back() : r->n.front(); if (arms(n) != 2) break;
        bool any = false; for (const Step& q : outOf(n)) if (q.road != s.road) { s = q; any = true; break; }
        if (!any) break;
        r = &N.road[size_t(s.road)]; from = s.dir > 0 ? 0 : r->cum.back(); first = false;
      }
    }
    std::vector<cf::Line> k_; for (size_t i = 0; i < out.lines.size(); ++i) if (!gone[i]) k_.push_back(out.lines[i]);
    out.lines = std::move(k_);
  }

  void zebras() {
    std::map<std::pair<int, int>, std::vector<uint32_t>> grid;
    for (uint32_t i = 0; i < N.node.size(); ++i) {
      if (N.at[i].empty() || !zebra(tags(i))) continue;
      const Tags& t = tags(i);
      const int gx = N.node[i].x / 300, gy = N.node[i].y / 300; bool twice = false;
      for (int x = -1; x < 2; ++x) for (int y = -1; y < 2; ++y) if (const auto g = grid.find({gx + x, gy + y}); g != grid.end()) for (uint32_t q : g->second) twice |= len(N.place(q) - N.place(i)) < 2.5;
      if (twice) continue;
      grid[{gx, gy}].push_back(i);
      cf::Zebra z; z.node = i;
      z.road = uint32_t(std::max_element(N.at[i].begin(), N.at[i].end(), [&](auto& a, auto& b) { return N.road[size_t(a.first)].width < N.road[size_t(b.first)].width; })->first);
      if (yes(tag(t, "crossing:island"))) z.flags |= 2;
      if (const auto p = ped.find(i); p != ped.end()) { z.flags |= 1; z.junction = p->second.first + 1; z.stops = p->second.second; }
      else if (signalled(t)) ++count["crossings with lights whose phase is not clear (treated as without)"];
      if (tag(t, "crossing:markings").empty() && tag(t, "crossing") != "marked" && tag(t, "crossing") != "zebra" && tag(t, "crossing") != "uncontrolled" && !signalled(t)) z.flags |= 4;  // "uncontrolled" is the map's word for painted, without lights
      out.zebras.push_back(z);
    }
  }

  void trams() {
    for (uint32_t r = 0; r < out.rails.size(); ++r) {
      const cf::Rail& q = out.rails[r];
      if (q.kind) continue;
      double s = 0;
      for (size_t k = 1; k < q.nodes.size(); ++k) {
        const V a = N.place(q.nodes[k - 1]), b = N.place(q.nodes[k]);
        const double l = len(b - a), h = head(a, b);
        for (int g : nearLights(a, b)) {
          const Junction& j = J[size_t(g)];
          const double R = j.radius + 9, da = len(a - j.c), db = len(b - j.c);
          if (da <= R || (db > R && !passes(a, b, j.c, R))) continue;
          const double t = std::clamp(((j.c.x - a.x) * std::cos(h) + (j.c.y - a.y) * std::sin(h)) - std::sqrt(std::max(0.0, R * R - gap2(a, b, j.c))), 0.0, l);
          int phase = -1; double best = 0.7;
          for (const Approach& p : j.in) if (p.light) { const double d = std::abs(wrap(p.h - h)), m = std::min(d, (M_PI - d) + 0.3); if (m < best) { best = m; phase = p.phase; } }
          if (phase < 0) continue;
          cf::Line z; z.road = r; z.s = uint32_t(std::lround((s + t) * 100)); z.kind = cf::SignalLine; z.tram = 1; z.said = cf::Inferred; z.junction = uint32_t(j.controller); z.phase = uint8_t(phase);
          out.lines.push_back(z); ++count["tram lights by rule"];
        }
        s += l;
      }
    }
  }
  static double gap2(V a, V b, V c) { const double l = std::max(1e-6, len(b - a)), x = ((c.x - a.x) * (b.y - a.y) - (c.y - a.y) * (b.x - a.x)) / l; return x * x; }
  static bool passes(V a, V b, V c, double R) { const double l = std::max(1e-6, len(b - a)), t = ((c.x - a.x) * (b.x - a.x) + (c.y - a.y) * (b.y - a.y)) / l; return t > 0 && t < l && gap2(a, b, c) < R * R; }
  std::map<std::pair<int, int>, std::vector<int>> lit;
  std::vector<int> nearLights(V a, V b) {
    if (lit.empty()) for (size_t i = 0; i < J.size(); ++i) if (J[i].lights) lit[{int(std::floor(J[i].c.x / 100)), int(std::floor(J[i].c.y / 100))}].push_back(int(i));
    std::set<int> v;
    for (int x = int(std::floor((std::min(a.x, b.x) - 60) / 100)); x <= int(std::floor((std::max(a.x, b.x) + 60) / 100)); ++x) for (int y = int(std::floor((std::min(a.y, b.y) - 60) / 100)); y <= int(std::floor((std::max(a.y, b.y) + 60) / 100)); ++y) if (const auto g = lit.find({x, y}); g != lit.end()) v.insert(g->second.begin(), g->second.end());
    return {v.begin(), v.end()};
  }
};
}  // namespace citymap
