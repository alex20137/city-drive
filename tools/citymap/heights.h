// Which road passes over which: heights along bridges and underpasses, one per point. Inferred: the map knows the order, not the metres.
#pragma once
#include "junctions.h"

namespace citymap {
struct HeightReport { size_t crossings = 0, unclear = 0, raised = 0, steep = 0; double worst = 0; };

inline HeightReport heights(Net& N, std::vector<cf::Rail>& rails, bool subway = false) {
  (void)subway;
  struct Seg { int way; uint32_t a, b; int layer; bool rail; };
  std::vector<Seg> S;
  for (size_t i = 0; i < N.road.size(); ++i) { const Road& r = N.road[i]; const int l = int(number(tag(r.way->t, "layer"))); for (size_t k = 1; k < r.n.size(); ++k) S.push_back({int(i), r.n[k - 1], r.n[k], l, false}); }
  for (size_t i = 0; i < rails.size(); ++i) for (size_t k = 1; k < rails[i].nodes.size(); ++k) S.push_back({int(i), rails[i].nodes[k - 1], rails[i].nodes[k], rails[i].layer, true});
  const auto cell = [](double v) { return int(std::floor(v / 64)); };
  std::map<std::pair<int, int>, std::vector<uint32_t>> G;
  for (uint32_t i = 0; i < S.size(); ++i) { const V p = N.place(S[i].a), q = N.place(S[i].b); for (int x = cell(std::min(p.x, q.x)); x <= cell(std::max(p.x, q.x)); ++x) for (int y = cell(std::min(p.y, q.y)); y <= cell(std::max(p.y, q.y)); ++y) G[{x, y}].push_back(i); }
  std::map<uint32_t, double> lift, sink;
  std::set<std::pair<uint32_t, uint32_t>> seen;
  HeightReport out;
  for (auto& [c, v] : G) for (size_t i = 0; i < v.size(); ++i) for (size_t j = 0; j < i; ++j) {
    const Seg &u = S[v[i]], &w = S[v[j]];
    if (u.a == w.a || u.a == w.b || u.b == w.a || u.b == w.b || (u.rail && w.rail)) continue;
    const V A = N.place(u.a), B = N.place(u.b), D = N.place(w.a), E = N.place(w.b), b = B - A, e = E - D;
    const double X = b.x * e.y - b.y * e.x;
    if (X == 0) continue;
    const double s = ((D.x - A.x) * e.y - (D.y - A.y) * e.x) / X, t = ((D.x - A.x) * b.y - (D.y - A.y) * b.x) / X;
    if (s < 0 || s > 1 || t < 0 || t > 1 || !seen.insert({std::min(v[i], v[j]), std::max(v[i], v[j])}).second) continue;
    if (u.layer == w.layer) { ++out.unclear; continue; }
    ++out.crossings;
    const Seg &hi = u.layer > w.layer ? u : w, &lo = u.layer > w.layer ? w : u;
    if (hi.layer > 0) for (uint32_t n : {hi.a, hi.b}) lift[n] = std::max(lift[n], 6.0 * std::min(3, hi.layer));
    if (lo.layer < 0) for (uint32_t n : {lo.a, lo.b}) sink[n] = std::max(sink[n], 6.0 * std::min(2, -lo.layer));
  }
  std::vector<std::vector<std::pair<uint32_t, double>>> next(N.node.size());
  std::vector<char> ground(N.node.size(), 0);  // a point where some road surely lies on the ground
  std::vector<int> arms(N.node.size(), 0);
  for (const Seg& s : S) {
    const double l = len(N.place(s.a) - N.place(s.b));
    next[s.a].push_back({s.b, l}); next[s.b].push_back({s.a, l});
    ++arms[s.a]; ++arms[s.b];
    if (!s.rail && s.layer == 0 && N.road[size_t(s.way)].rank <= Boulevard) ++ground[s.a], ++ground[s.b];
  }
  const auto spread = [&](const std::map<uint32_t, double>& from) {
    std::vector<double> z(N.node.size(), 0);
    for (auto& [n0, h] : from) {
      // how far is it to the next junction on the ground? The ramp has to be down by then, if that is possible at all
      std::map<uint32_t, double> d{{n0, 0}};
      std::priority_queue<std::pair<double, uint32_t>, std::vector<std::pair<double, uint32_t>>, std::greater<>> q;
      q.push({0, n0});
      double anchor = h / 0.05;
      std::vector<std::pair<uint32_t, double>> order;
      while (!q.empty()) {
        const auto [s, n] = q.top(); q.pop();
        if (s > d[n] || s > h / 0.05) continue;
        order.push_back({n, s});
        if (s > 0 && arms[n] >= 3 && ground[n] >= 2 && !from.count(n)) { anchor = std::min(anchor, s); continue; }
        for (auto [m, l] : next[n]) if (const auto it = d.find(m); it == d.end() || s + l < it->second) { d[m] = s + l; q.push({s + l, m}); }
      }
      if (anchor >= h / 0.12) { const double slope = h / anchor; for (auto [n, s] : order) z[n] = std::max(z[n], h - slope * s); continue; }
      // no room for a ramp before the next junction: that junction lies on the ramp
      for (d = {{n0, 0}}, q.push({0, n0}); !q.empty();) {
        const auto [s, n] = q.top(); q.pop();
        if (s > d[n] || s > h / 0.1) continue;
        z[n] = std::max(z[n], h - 0.1 * s);
        for (auto [m, l] : next[n]) if (const auto it = d.find(m); it == d.end() || s + l < it->second) { d[m] = s + l; q.push({s + l, m}); }
      }
    }
    return z;
  };
  const auto U = spread(lift), D = spread(sink);
  for (size_t i = 0; i < N.node.size(); ++i) { const double z = U[i] - D[i]; N.node[i].z = int16_t(std::lround(z * 100)); out.raised += N.node[i].z != 0; }
  for (const Seg& s : S) { const double l = std::max(2.0, len(N.place(s.a) - N.place(s.b))), g = std::abs(N.node[s.a].z - N.node[s.b].z) / 100.0 / l; out.steep += g > 0.13; out.worst = std::max(out.worst, g); }
  return out;
}
}  // namespace citymap
