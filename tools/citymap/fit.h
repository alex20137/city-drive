// No road wider than the free gap between the houses on both sides: houses are solid, and a kerb inside a wall stops every car.
// Kerb parking goes first, then the lanes get narrower, then fewer. A road squeezed like this says so: its width and lanes are "inferred".
#pragma once
#include "roads.h"

namespace citymap {
struct Walls {
  struct Side { V a, b; };
  std::unordered_map<int64_t, std::vector<Side>> cell;
  std::vector<std::vector<V>> ring;
  std::unordered_map<int64_t, std::vector<int>> rings;                       // which outlines touch a cell
  static int64_t key(double x, double y) { return (int64_t(std::floor(x / 20)) << 32) ^ (int64_t(std::floor(y / 20)) & 0xffffffff); }
  void add(const std::vector<V>& p) {
    if (p.size() < 3) return;
    const int me = int(ring.size()); ring.push_back(p);
    double x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (size_t i = 0, j = p.size() - 1; i < p.size(); j = i++) {
      x0 = std::min(x0, p[i].x); x1 = std::max(x1, p[i].x); y0 = std::min(y0, p[i].y); y1 = std::max(y1, p[i].y);
      for (double x = std::floor(std::min(p[i].x, p[j].x) / 20) * 20; x <= std::max(p[i].x, p[j].x); x += 20) for (double y = std::floor(std::min(p[i].y, p[j].y) / 20) * 20; y <= std::max(p[i].y, p[j].y); y += 20) cell[key(x, y)].push_back({p[j], p[i]});
    }
    for (double x = std::floor(x0 / 20) * 20; x <= x1; x += 20) for (double y = std::floor(y0 / 20) * 20; y <= y1; y += 20) rings[key(x, y)].push_back(me);
  }
  bool inside(V q) const {
    const auto g = rings.find(key(q.x, q.y));
    if (g == rings.end()) return false;
    for (int r : g->second) { const auto& p = ring[size_t(r)]; bool in = false; for (size_t i = 0, j = p.size() - 1; i < p.size(); j = i++) if ((p[i].y > q.y) != (p[j].y > q.y) && q.x < (p[j].x - p[i].x) * (q.y - p[i].y) / (p[j].y - p[i].y) + p[i].x) in = !in; if (in) return true; }
    return false;
  }
  double nearest(V q) const {                                                // up to 20 m
    double best = 20;
    for (int i = -1; i < 2; ++i) for (int j = -1; j < 2; ++j) if (const auto g = cell.find(key(q.x + i * 20, q.y + j * 20)); g != cell.end()) for (const Side& s : g->second) {
      const V d = s.b - s.a; const double n = d.x * d.x + d.y * d.y, t = n > 0 ? std::clamp(((q.x - s.a.x) * d.x + (q.y - s.a.y) * d.y) / n, 0.0, 1.0) : 0;
      best = std::min(best, std::hypot(s.a.x + d.x * t - q.x, s.a.y + d.y * t - q.y));
    }
    return best;
  }
};

inline double freeWidth(const Walls& W, const std::vector<V>& p) {           // 0: the road runs through a house (an arch, or a wrong outline)
  double least = 20; size_t in = 0;
  for (size_t i = 1; i < p.size(); ++i) {
    const double l = len(p[i] - p[i - 1]);
    for (double s = i == 1 ? 1 : 0; s < l; s += 2) { const V q{p[i - 1].x + (p[i].x - p[i - 1].x) * s / l, p[i - 1].y + (p[i].y - p[i - 1].y) * s / l}; if (W.inside(q)) { ++in; continue; } const double d = W.nearest(q); if (d > 0.4 || !in) least = std::min(least, d); }
  }
  return in ? 0 : std::max(2.6, 2 * (least - 0.3));
}

inline void place(Road& r) {                                                 // width and shift from lanes and kerbs
  const int cars = r.car[0] + r.car[1]; const double busLeft = !r.one ? 3.25 * r.bus[1] : 0;
  r.width = cars * r.lane + r.left() + r.right() + busLeft + 0.6;
  const double from = -r.width / 2 + 0.3 + r.left() + busLeft;
  r.shift = r.one ? from + cars * r.lane / 2 : from + r.car[1] * r.lane;
  if (std::abs(r.shift) < 0.005) r.shift = 0;
}

inline bool squeeze(Road& r, double W) {
  if (r.width <= W + 0.01) return false;
  if (r.park[0] || r.park[1]) { r.park[0] = r.park[1] = cf::NoParking; place(r); }
  if (r.width > W && (r.cycle[0] || r.cycle[1])) { r.cycle[0] = r.cycle[1] = cf::NoCycle; place(r); }
  const auto narrow = [&] { const int cars = r.car[0] + r.car[1]; const double rest = r.width - cars * r.lane; r.lane = std::clamp((W - rest) / cars, 2.3, r.lane); place(r); };
  if (r.width > W) narrow();
  while (r.width > W + 0.05 && r.one && r.car[0] > 1 && r.turns[0].empty()) {  // lanes with arrows on the map are really there
     --r.car[0]; r.turns[0].clear(); r.lane = 3.2; r.said[cf::SaidLanes] = cf::Inferred; place(r); narrow(); }
  if (r.width > W && !(r.one && r.car[0] > 1)) { r.width = std::max(W, r.one ? 2.6 : 3.4); if (!r.one) r.narrow = true; if (!r.bus[0] && !r.bus[1]) r.shift = 0; }
  if (!r.one && r.car[0] == 1 && r.car[1] == 1 && !r.bus[0] && !r.bus[1]) { r.lane = std::clamp(r.width - 1.9, 1.0, r.lane); if (r.width < 4.4) r.narrow = true; }  // one car wide: both keep clear of the walls, not of each other
  r.said[cf::SaidWidth] = cf::Inferred;
  return true;
}

// The line on the map is seldom exactly in the middle of the street, and one house corner must not narrow a street of 800 m. So before a
// width is chosen: where a house stands close on one side only, the road moves away from it, at most 2.5 m and never faster than 1 in 12;
// and where a street is tight in one place only, that place becomes a road of its own. Cuts lie at points that belong to no other way.
struct Room {
  size_t aside = 0, cut = 0; double metres = 0;
  static double at(const Walls& W, V q, double h, double& left, double& right) {   // metres to the nearest wall on either side, at most 20
    left = right = 20; const double c = std::cos(h), s = std::sin(h);
    for (int i = -1; i < 2; ++i) for (int j = -1; j < 2; ++j) if (const auto g = W.cell.find(Walls::key(q.x + i * 20, q.y + j * 20)); g != W.cell.end()) for (const Walls::Side& w : g->second) {
      const V d = w.b - w.a; const double n = d.x * d.x + d.y * d.y, t = n > 0 ? std::clamp(((q.x - w.a.x) * d.x + (q.y - w.a.y) * d.y) / n, 0.0, 1.0) : 0, x = w.a.x + d.x * t - q.x, y = w.a.y + d.y * t - q.y;
      double& side = c * y - s * x > 0 ? left : right; side = std::min(side, std::hypot(x, y));
    }
    return std::min(left, right);
  }
  static std::vector<double> free(const Walls& W, const std::vector<V>& p, double through = 40) { std::vector<double> f; for (size_t i = 1; i < p.size(); ++i) { const double w = freeWidth(W, {p[i - 1], p[i]}); f.push_back(w == 0 ? through : w); } return f; }
  std::vector<Road> parts(const Walls& W, const Road& q, const std::vector<V>& p0, const std::vector<char>& own) {
    std::vector<V> p = p0; const size_t n = p.size(); std::vector<double> f = free(W, p);
    const auto score = [&](const std::vector<V>& v, const std::vector<double>& w) { double a = 0; for (size_t i = 1; i < v.size(); ++i) a += len(v[i] - v[i - 1]) * std::min(q.width, w[i - 1]); return a; };
    if (n > 2 && *std::min_element(f.begin(), f.end()) < q.width) {
      std::vector<double> s{0}, o(n, 0);
      for (size_t i = 1; i < n; ++i) s.push_back(s.back() + len(p[i] - p[i - 1]));
      for (size_t i = 1; i < n; ++i) {
        const double l = s[i] - s[i - 1], h = head(p[i - 1], p[i]); double most = 0;
        for (double d = 1; d < l; d += 2) {
          const V m{p[i - 1].x + (p[i].x - p[i - 1].x) * d / l, p[i - 1].y + (p[i].y - p[i - 1].y) * d / l}; if (W.inside(m)) continue;
          double L, R; const double near = at(W, m, h, L, R), need = q.width / 2 + 0.3 - near; if (need <= 0) continue;
          const double by = std::min({need, std::abs(R - L) / 2, 2.5}); if (by > std::abs(most)) most = L < R ? by : -by;
        }
        for (size_t k : {i - 1, i}) if (std::abs(most) > std::abs(o[k])) o[k] = most;
      }
      std::vector<double> z = o;
      for (size_t i = 0; i < n; ++i) for (size_t k = 0; k < n; ++k) if (const double v = std::abs(o[k]) - std::abs(s[i] - s[k]) / 12; v > std::abs(z[i])) z[i] = o[k] > 0 ? v : -v;
      for (size_t i = 0; i < n; ++i) { const double most = std::min(s[i], s.back() - s[i]) / 12; z[i] = std::clamp(z[i], -most, most); }
      for (int turn = 0; turn < 3; ++turn) for (size_t i = 1; i < n; ++i) { const double step = (s[i] - s[i - 1]) / 12; z[i] = std::clamp(z[i], z[i - 1] - step, z[i - 1] + step); const size_t j = n - 1 - i; const double back = (s[j + 1] - s[j]) / 12; z[j] = std::clamp(z[j], z[j + 1] - back, z[j + 1] + back); }
      std::vector<V> v = p;
      for (size_t i = 1; i + 1 < n; ++i) { const double h = head(p[i - 1], p[i + 1]); v[i].x += std::sin(h) * z[i]; v[i].y -= std::cos(h) * z[i]; }
      if (const auto g = free(W, v, 0); score(v, g) > score(p, f) + 1 && *std::min_element(g.begin(), g.end()) > 0) { p = v; f = g; ++aside; for (size_t i = 1; i < n; ++i) if (std::abs(z[i]) > 0.05) metres += s[i] - s[i - 1]; }
    }
    // pieces between the points where a cut is allowed; a piece is tight when it costs a lane or most of a metre
    struct Bit { size_t a, b; double w, l; bool tight; };
    std::vector<Bit> bits;
    for (size_t i = 1; i < n; ++i) { const double l = len(p[i] - p[i - 1]); if (!bits.empty() && !own[i - 1]) { bits.back().b = i; bits.back().w = std::min(bits.back().w, f[i - 1]); bits.back().l += l; } else bits.push_back({i - 1, i, f[i - 1], l, false}); }
    const auto cost = [&](double w) { Road t = q; squeeze(t, w); return std::pair{q.car[0] + q.car[1] - t.car[0] - t.car[1], q.width - t.width}; };
    const auto joinUp = [&] { std::vector<Bit> v; for (const Bit& x : bits) if (!v.empty() && v.back().tight == x.tight) { v.back().b = x.b; v.back().l += x.l; v.back().w = std::min(v.back().w, x.w); } else v.push_back(x); bits = v; };
    for (Bit& x : bits) { const auto [lanes, metres_] = cost(x.w); x.tight = lanes > 0 || metres_ > 0.8; }
    joinUp();
    for (Bit& x : bits) if (!x.tight && x.l < 30) x.tight = true;
    joinUp();
    std::vector<Road> out;
    for (const Bit& x : bits) {
      Road r = q; r.n.assign(q.n.begin() + long(x.a), q.n.begin() + long(x.b) + 1); r.p.assign(p.begin() + long(x.a), p.begin() + long(x.b) + 1); r.moved = true;   // the flag is taken back where nothing moved
      out.push_back(std::move(r));
    }
    cut += out.size() > 1;
    return out;
  }
};
}  // namespace citymap
