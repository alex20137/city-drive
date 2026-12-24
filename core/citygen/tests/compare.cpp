// Same pieces as the prototype? compare <town.txt> <golden.txt>. Golden: one line per house "id style levels pieces", then "part x y z yaw su sz".
#include "TownText.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <string>
#include <vector>
#include <cstdlib>
using namespace citygen;
int main(int argc, char** argv) {
  if (argc < 3) return 2;
  Town t; if (!readTown(argv[1], t)) { std::puts("cannot read the town"); return 2; }
  const auto now = [] { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); };
  double t0 = now(); analyse(t, {true}); const double ta = now() - t0; std::vector<Piece> all; t0 = now(); for (const Building& b : t.b) pieces(t.city, b, all, {true}); const double tp = now() - t0;
  std::vector<Box> bx; Roof rf; std::vector<Piece> mine; t0 = now(); for (const Building& b : t.b) { boxes(t.city, b, bx); roof(t.city, b, rf); pieces(t.city, b, mine); } const double tb = now() - t0;
  FILE* f = std::fopen(argv[2], "r"); if (!f) return 2;
  size_t houses = 0, badStyle = 0, badLevels = 0, badList = 0, n = 0, bad = 0; double worst = 0; long long id; char st[32]; int lv, k; std::vector<Piece> p;
  while (std::fscanf(f, "%lld %31s %d %d", &id, st, &lv, &k) == 4) {
    const Building& b = t.b[houses++]; bool ok = b.id == id; if (std::strcmp(name(b.style), st)) { ++badStyle; ok = false; } if (b.lv != lv) { ++badLevels; ok = false; }
    p.clear(); pieces(t.city, b, p, {true}); if (int(p.size()) != k) ok = false;
    for (int i = 0; i < k; ++i) {
      char part[32]; double v[6]; if (std::fscanf(f, "%31s %lf %lf %lf %lf %lf %lf", part, v, v + 1, v + 2, v + 3, v + 4, v + 5) != 7) return 2;
      ++n; if (!ok) { ++bad; continue; }
      const Piece& q = p[size_t(i)]; const double w[6] = {q.x, q.y, q.z, q.yaw, q.scaleU, q.scaleZ}; double e = 0; for (int j = 0; j < 6; ++j) e = std::max(e, std::fabs(w[j] - v[j]));
      if (std::strcmp(info(q.part).name, part) || e > 1e-6) { ++bad; if (bad < 4) std::printf("  %lld piece %d: %s %s off by %g\n", id, i, part, info(q.part).name, e); } else worst = std::max(worst, e);
    }
    if (!ok && std::getenv("SHOW")) for (const Piece& q : p) std::printf("MINE %lld %s %d %.3f %.3f %.3f\n", id, info(q.part).name, q.line, q.x, q.y, q.z);
    if (!ok) { if (++badList < 6) std::printf("  %lld: prototype %s %d storeys %d pieces, here %s %d %zu\n", id, st, lv, k, name(b.style), b.lv, p.size()); }
  }
  std::fclose(f); const double h = double(t.b.size());
  std::printf("%zu houses, %zu pieces: %zu styles differ, %zu storeys, %zu houses with another list, %zu pieces; largest difference in the rest %.2g\n", houses, n, badStyle, badLevels, badList, bad, worst);
  std::printf("time per house, one core: analysis %.3f ms, pieces %.4f ms, pieces + boxes + roof %.4f ms; %zu pieces in the game's own list, %zu boxes (%.1f per house), %zu roof triangles\n", ta / h * 1e3, tp / h * 1e3, tb / h * 1e3, mine.size(), bx.size(), double(bx.size()) / h, rf.kind.size());
  for (double v : rf.v) if (!std::isfinite(v)) { std::puts("a roof corner is not a number"); return 1; }
  return bad || badList || houses != t.b.size();
}
