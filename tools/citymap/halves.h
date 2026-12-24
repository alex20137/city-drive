// The two carriageways of a divided road are two lines on the map, often drawn closer together than their lanes are wide. Then the lane of
// those who keep left lies on the lane of those who come the other way. So where they overlap: narrower lanes first (2.75 m, only where the
// width is not mapped), then both move apart, each only as far as the houses on its right allow.
#pragma once
#include "fit.h"

namespace citymap {
struct Halves {
  static constexpr double least = 2.75, reach = 26;
  size_t roads = 0, narrowed = 0, pushed = 0; double before = 0, after = 0, most = 0;
  struct Bit { V a, b; int road; };
  std::unordered_map<int64_t, std::vector<Bit>> cell;
  static int64_t key(double x, double y) { return (int64_t(std::floor(x / 30)) << 32) ^ (int64_t(std::floor(y / 30)) & 0xffffffff); }
  static bool plain(const Road& r) { return r.drivable && r.one && !r.ring && !r.narrow; }
  static int layer(const Road& r) { return int(number(tag(r.way->t, "layer"))) * 4 + yes(tag(r.way->t, "tunnel")) * 2 + yes(tag(r.way->t, "bridge")); }
  void index(const std::vector<Road>& R, uint32_t n) {
    cell.clear();
    for (uint32_t i = 0; i < n; ++i) if (plain(R[i])) for (size_t k = 1; k < R[i].p.size(); ++k) {
      const V a = R[i].p[k - 1], b = R[i].p[k];
      for (double x = std::floor((std::min(a.x, b.x) - reach) / 30) * 30; x <= std::max(a.x, b.x) + reach; x += 30) for (double y = std::floor((std::min(a.y, b.y) - reach) / 30) * 30; y <= std::max(a.y, b.y) + reach; y += 30) cell[key(x, y)].push_back({a, b, int(i)});
    }
  }
  // How far my carriageway lies on the one that comes the other way, at a place of my line; 0 if there is none beside me.
  double over(const std::vector<Road>& R, int i, V q, double h, int& who) const {
    double worst = 0; const auto g = cell.find(key(q.x, q.y)); if (g == cell.end()) return 0;
    for (const Bit& o : g->second) {
      if (o.road == i) continue;
      const Road &m = R[size_t(i)], &r = R[size_t(o.road)]; if (layer(m) != layer(r)) continue;
      const double g_ = head(o.a, o.b); if (std::cos(g_ - h) > -.94) continue;
      const double l = len(o.b - o.a), c = std::cos(g_), s = std::sin(g_), along = (q.x - o.a.x) * c + (q.y - o.a.y) * s; if (along < 0 || along > l) continue;
      const double lat = (q.x - o.a.x) * s - (q.y - o.a.y) * c;   // I am right of it by this much, and it runs the other way: so it is right of me by as much; proper order is that both have the other on the left
      const double gap = -lat; if (gap < -1.5 || gap > 14) continue;    // on the wrong side: another street; far off: no worry
      if (const double x = (m.width + r.width) / 2 - gap; x > worst) { worst = x; who = o.road; }
    }
    return worst;
  }
  template <class F> static void each(const Road& r, F f) { for (size_t k = 1; k < r.p.size(); ++k) { const V a = r.p[k - 1], b = r.p[k]; const double l = len(b - a), h = head(a, b); for (double d = std::min(1.0, l / 2); d < l; d += 3) f(k, V{a.x + (b.x - a.x) * d / l, a.y + (b.y - a.y) * d / l}, h, std::min(3.0, l)); } }

  // 1. Narrower lanes, as far as half of what is missing or 2.75 m. What counts is the overlap over 9 m or more, not the point where both halves meet.
  void narrow(std::vector<Road>& R, uint32_t n, const std::set<int>& fixed) {
    index(R, n); std::vector<double> lane(n, 0);
    for (uint32_t i = 0; i < n; ++i) if (plain(R[i])) {
      std::vector<std::array<double, 3>> v; each(R[i], [&](size_t, V q, double h, double l) { int w = -1; if (const double x = over(R, int(i), q, h, w); x > 0.05) v.push_back({x, l, double(w)}); });
      std::sort(v.rbegin(), v.rend()); double sum = 0; for (const auto& [x, l, w] : v) { before += l; sum += l; if (sum < 9 || lane[i] > 0) continue; ++roads; lane[i] = std::max(least, R[i].lane - x / (R[i].car[0] + R[size_t(w)].car[0])); }
    }
    for (uint32_t i = 0; i < n; ++i) if (lane[i] > 0 && lane[i] < R[i].lane - 0.02 && !fixed.count(int(i)) && R[i].said[cf::SaidWidth] != cf::Mapped) { R[i].lane = lane[i]; place(R[i]); ++narrowed; }
  }
  // 2. Apart, at most 1.5 m each, faded out at 1 in 12, never into a house. Where both halves come together in one point they stay as they are.
  void push(std::vector<Road>& R, uint32_t n, uint32_t nodes, const Walls& W, const std::set<int>& fixed) {
    index(R, n); std::vector<std::vector<double>> z(n); struct End { uint32_t road; bool start; }; std::vector<std::vector<End>> at(nodes); std::vector<char> two(nodes, 0);
    for (uint32_t i = 0; i < n; ++i) { z[i].assign(R[i].p.size(), 0); at[R[i].n.front()].push_back({i, true}); at[R[i].n.back()].push_back({i, false}); }
    const auto h_ = [&](const End& e) { const Road& r = R[e.road]; const size_t m = r.p.size(); return e.start ? head(r.p[0], r.p[1]) : head(r.p[m - 2], r.p[m - 1]); };   // direction of travel there
    for (uint32_t q = 0; q < nodes; ++q) for (const End& a : at[q]) { if (!R[a.road].one) { two[q] = 1; continue; } for (const End& b : at[q]) if (a.road != b.road && R[b.road].one && a.start != b.start && std::cos(h_(a) - h_(b)) < -.8) two[q] = 1; }
    for (const int i : fixed) if (i >= 0 && uint32_t(i) < n && R[size_t(i)].one) two[R[size_t(i)].n.front()] = two[R[size_t(i)].n.back()] = 1;   // where a road stays, its neighbours come back to it: no step in the kerb
    for (uint32_t i = 0; i < n; ++i) if (plain(R[i]) && !fixed.count(int(i))) each(R[i], [&](size_t k, V q, double h, double) {
      int w = -1; const double x = over(R, int(i), q, h, w); if (x <= 0.05) return; double left, right; Room::at(W, q, h, left, right);
      const double by = std::min({x / 2 + 0.1, 1.5, std::max(0.0, right - R[i].width / 2 - 0.3)}); for (size_t j : {k - 1, k}) z[i][j] = std::max(z[i][j], by);
    });
    for (int turn = 0; turn < 8; ++turn) {
      for (uint32_t i = 0; i < n; ++i) if (R[i].one) { auto& v = z[i]; const auto& p = R[i].p; for (size_t j = 1; j < v.size(); ++j) v[j] = std::max(v[j], v[j - 1] - len(p[j] - p[j - 1]) / 12); for (size_t j = v.size() - 1; j; --j) v[j - 1] = std::max(v[j - 1], v[j] - len(p[j] - p[j - 1]) / 12); }
      for (uint32_t q = 0; q < nodes; ++q) if (at[q].size() > 1) for (const End& a : at[q]) for (const End& b : at[q]) if (!a.start && b.start && plain(R[a.road]) && plain(R[b.road]) && std::cos(h_(a) - h_(b)) > .93) { double &x = z[a.road].back(), &y = z[b.road].front(); x = y = std::max(x, y); }
    }
    for (uint32_t i = 0; i < n; ++i) if (plain(R[i])) { auto& v = z[i]; auto& r = R[i]; if (fixed.count(int(i))) { std::fill(v.begin(), v.end(), 0); continue; }
      std::vector<double> s{0}; for (size_t j = 1; j < r.p.size(); ++j) s.push_back(s.back() + len(r.p[j] - r.p[j - 1]));
      const bool a = two[r.n.front()], b = two[r.n.back()]; for (size_t j = 0; j < v.size(); ++j) { if (a) v[j] = std::min(v[j], s[j] / 12); if (b) v[j] = std::min(v[j], (s.back() - s[j]) / 12); }
      if (*std::max_element(v.begin(), v.end()) < 0.05) continue;
      std::vector<V> o = r.p; for (size_t j = 0; j < v.size(); ++j) { const double h = head(o[j ? j - 1 : 0], o[std::min(j + 1, o.size() - 1)]); r.p[j].x += std::sin(h) * v[j]; r.p[j].y -= std::cos(h) * v[j]; most = std::max(most, v[j]); }
      r.moved = true; ++pushed;
    }
    index(R, n); for (uint32_t i = 0; i < n; ++i) if (plain(R[i])) each(R[i], [&](size_t, V q, double h, double l) { int w = -1; if (over(R, int(i), q, h, w) > 0.05) after += l; });
  }
};
}  // namespace citymap
