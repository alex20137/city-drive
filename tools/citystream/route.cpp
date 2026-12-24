// route <x.city> <out.txt> x,y x,y ...: the shortest way for a car through these places (metres, sim axes), honouring one-way streets. One "x y" per line, about every 2 m.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <queue>
#include "city_in.h"
int main(int c, char** a) {
  if (c < 5) return 2; cityin::City C; std::string why; if (!cityin::load(a[1], C, why)) { std::puts(why.c_str()); return 1; }
  struct Go { uint32_t to; double cost, length; }; std::vector<std::vector<Go>> g(C.nodes.size()), back(C.nodes.size()); const auto dist = [&](uint32_t p, uint32_t q) { return std::hypot(double(C.nodes[p].x - C.nodes[q].x), double(C.nodes[p].y - C.nodes[q].y)) / 100; };
  for (auto& r : C.roads) { if (r.cls > 4 || r.flags & cityin::Private) continue; for (size_t i = 1; i < r.n.size(); ++i) { const double d = dist(r.n[i - 1], r.n[i]), w = d * (r.cls >= 4 ? 1.6 : 1); g[r.n[i - 1]].push_back({r.n[i], w, d}); if (!(r.flags & cityin::OneWay)) g[r.n[i]].push_back({r.n[i - 1], w, d}); } }
  std::vector<uint32_t> way; uint32_t from = UINT32_MAX; double all = 0;
  for (int k = 3; k < c; ++k) {
    double x, y; std::sscanf(a[k], "%lf,%lf", &x, &y); std::vector<std::pair<double, uint32_t>> near; for (uint32_t i = 0; i < C.nodes.size(); ++i) if (!g[i].empty()) { const double d = std::hypot(C.nodes[i].x / 100. - x, C.nodes[i].y / 100. - y); if (d < 400) near.push_back({d, i}); } std::sort(near.begin(), near.end()); if (near.empty()) { std::printf("no street near %s\n", a[k]); return 1; }
    if (from == UINT32_MAX) { from = near[0].second; way.push_back(from); continue; }
    std::vector<double> best(C.nodes.size(), 1e18); std::vector<uint32_t> prev(C.nodes.size(), UINT32_MAX); std::priority_queue<std::pair<double, uint32_t>, std::vector<std::pair<double, uint32_t>>, std::greater<>> q; best[from] = 0; q.push({0, from}); while (!q.empty()) { const auto [d, i] = q.top(); q.pop(); if (d > best[i]) continue; for (auto& e : g[i]) if (d + e.cost < best[e.to]) { best[e.to] = d + e.cost; prev[e.to] = i; q.push({best[e.to], e.to}); } }
    uint32_t to = UINT32_MAX; for (auto& [d, i] : near) if (best[i] < 1e17 && i != from) { to = i; break; } if (to == UINT32_MAX) { std::printf("cannot reach %s\n", a[k]); return 1; }
    std::vector<uint32_t> leg; for (uint32_t i = to; i != from; i = prev[i]) leg.push_back(i); std::reverse(leg.begin(), leg.end()); way.insert(way.end(), leg.begin(), leg.end()); from = to;
  }
  FILE* f = std::fopen(a[2], "w"); double left = 0; for (size_t i = 1; i < way.size(); ++i) { const double d = dist(way[i - 1], way[i]); all += d; const auto p = C.nodes[way[i - 1]], q = C.nodes[way[i]]; for (; left < d; left += 2) std::fprintf(f, "%.2f %.2f\n", (p.x + (q.x - p.x) * left / d) / 100, (p.y + (q.y - p.y) * left / d) / 100); left -= d; } std::fclose(f); std::printf("%.1f km\n", all / 1000);
}
