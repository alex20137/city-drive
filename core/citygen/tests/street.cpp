// Everything within a radius, for a picture: street <town.txt> x y radius out.txt ; or street <town.txt> views <styles, e.g. mod,pan>: good places to look from.
#include "TownText.h"
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <string>
using namespace citygen;
int main(int c, char** v) {
  if (c < 4) return 2;
  Town t; if (!readTown(v[1], t)) return 2;
  analyse(t);
  if (std::string(v[2]) == "views") {
    struct S { double good, x, y, h, w; int cls; double share; }; std::vector<S> all; const std::string want = std::string(",") + v[3] + ",";
    for (const Road& r : t.roads) for (size_t i = 0; i + 1 < r.p.size(); ++i) for (int s : {1, -1}) {
      const V2 a = r.p[i], b = r.p[i + 1]; const double L = std::hypot(b.x - a.x, b.y - a.y); if (L < 6 || r.width < 6) continue; const double ux = (b.x - a.x) / L * s, uy = (b.y - a.y) / L * s, x = (a.x + b.x) / 2, y = (a.y + b.y) / 2; double good = 0, all_ = 0; int sides[2] = {0, 0};
      for (const Building& q : t.b) { if (std::hypot(q.c.x - x, q.c.y - y) > 150) continue; const bool in = want.find(std::string(",") + name(q.style) + ",") != std::string::npos;
        for (const Line& l : q.f) if (l.kind == Side::Front) { const Edge& e = q.e[size_t(l.seg[0])]; const double dx = (e.a.x + e.b.x) / 2 - x, dy = (e.a.y + e.b.y) / 2 - y, f = dx * ux + dy * uy, o = -dx * uy + dy * ux; if (f < 8 || f > 110 || std::fabs(o) > 26) continue; const double w = l.L / (20 + f) * std::min(q.lv, 8); all_ += w; if (in) { good += w; ++sides[o > 0]; } } }
      if (sides[0] < 2 || sides[1] < 2) continue;
      all.push_back({good - 1.0 * (all_ - good), x, y, std::atan2(uy, ux), r.width, r.cls, good / all_});
    }
    std::sort(all.begin(), all.end(), [](const S& a, const S& b) { return a.good > b.good; }); int n = 0;
    std::vector<S> kept; for (const S& s : all) { bool near = false; for (const S& k : kept) near |= std::hypot(k.x - s.x, k.y - s.y) < 60; if (near) continue; kept.push_back(s); std::printf("%.1f at %.1f %.1f heading %.3f class %d width %.1f share %.2f\n", s.good, s.x, s.y, s.h, s.cls, s.w, s.share); if (++n > 25) break; }
    return 0;
  }
  const double x = std::atof(v[2]), y = std::atof(v[3]), R = std::atof(v[4]); FILE* f = std::fopen(v[5], "w"); std::vector<Piece> p; std::vector<Box> b; Roof r; size_t houses = 0;
  for (const Building& q : t.b) {
    double d = 1e9; for (const V2 k : q.p) d = std::min(d, std::hypot(k.x - x, k.y - y)); if (d > R) continue;
    p.clear(); pieces(t.city, q, p); boxes(t.city, q, b); roof(t.city, q, r); ++houses;
    std::fprintf(f, "H %lld %s %d %d %06x %d\n", static_cast<long long>(q.id), name(q.style), q.lv, int(q.whoLevels), p.empty() ? 0u : unsigned(p[0].look.wall), p.empty() ? 0 : p[0].look.wear);
    for (const Piece& k : p) std::fprintf(f, "P %s_%c %.4f %.4f %.4f %.6f %.5f %.5f %06x %d %d %d %d %d %d %d %d %d\n", info(k.part).name, 'a' + k.variant, k.x, k.y, k.z, k.yaw, k.scaleU, k.scaleZ, unsigned(k.look.wall), k.look.wear, k.look.surface, k.look.frame, k.look.shutter, k.look.trim, k.look.base, k.look.room, k.look.lit, k.look.seed);
  }
  for (const Box& k : b) if (!k.roof) std::fprintf(f, "B %.4f %.4f %.4f %.6f %.4f %.4f %.4f %06x\n", k.x, k.y, k.z, k.yaw, k.length, k.depth, k.height, unsigned(k.wall));
  for (size_t i = 0; i < r.kind.size(); ++i) { std::fprintf(f, "R %d", r.kind[i]); for (int j = 0; j < 3; ++j) for (int m = 0; m < 3; ++m) std::fprintf(f, " %.3f", r.v[size_t(r.i[i * 3 + size_t(j)]) * 3 + size_t(m)]); std::fputc('\n', f); }
  for (const Road& q : t.roads) { bool in = false; for (const V2 k : q.p) in |= std::hypot(k.x - x, k.y - y) < R + 60; if (!in) continue; std::fprintf(f, "S %d %.2f %zu", q.cls, q.width, q.p.size()); for (const V2 k : q.p) std::fprintf(f, " %.2f %.2f", k.x, k.y); std::fputc('\n', f); }
  std::fclose(f); std::printf("%zu houses\n", houses); return 0;
}
