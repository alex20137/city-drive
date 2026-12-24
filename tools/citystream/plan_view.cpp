// plan_view <x.tiles> <centre x m> <centre y m> <width m> <pixels> <out.ppm>: the city from above, for checking. Then: sips -s format png out.ppm --out out.png
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <zlib.h>
#include "citystream/Stream.h"
using namespace citystream;
int main(int c, char** a) {
  if (c < 7) return 2; CityFile f; std::string why; if (!f.open(a[1], [](const uint8_t* p, uint32_t n, uint8_t* q, uint32_t r) { uLongf g = r; return uncompress(q, &g, p, n) == Z_OK && g == r; }, why)) { std::puts(why.c_str()); return 1; }
  const double cx = atof(a[2]), cy = atof(a[3]), W = atof(a[4]); const int N = atoi(a[5]); const double k = N / W; std::vector<uint8_t> px(size_t(N) * N * 3, 255); std::vector<float> zb(size_t(N) * N, -1e9f);
  const auto mesh = [&](const Mesh& m, Key key, bool paint) { const Vec2 o = centreOf(key); for (auto& r : m.ranges) for (uint32_t i = r.first; i < r.first + r.indices; i += 3) { double X[3], Y[3]; float z = 0; for (int q = 0; q < 3; ++q) { const auto& v = m.corners[m.indices[i + q]]; X[q] = (o.x + v.x / 100 - cx) * k + N / 2.; Y[q] = N / 2. - (o.y - v.y / 100 - cy) * k; z += v.z / 3; } const auto& v0 = m.corners[m.indices[i]]; uint8_t col[3] = {v0.r, v0.g, v0.b}; static const uint8_t K[5][3] = {{70, 70, 74}, {110, 90, 80}, {190, 185, 178}, {225, 222, 215}, {0, 0, 0}}; if (paint) col[0] = col[1] = col[2] = r.material ? 215 : 250; else if (r.material < 4) for (int q = 0; q < 3; ++q) col[q] = K[r.material][q]; else if (v0.nz < .99f) for (auto& q : col) q = uint8_t(q * (.6 + .4 * std::fabs(v0.nx))); if (paint) z += 1;
        const double A = (X[1] - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (Y[1] - Y[0]); if (std::fabs(A) < 1e-9) continue; for (int y = std::max(0, int(std::floor(std::min({Y[0], Y[1], Y[2]})))); y <= std::min(N - 1, int(std::max({Y[0], Y[1], Y[2]}))); ++y) for (int x = std::max(0, int(std::floor(std::min({X[0], X[1], X[2]})))); x <= std::min(N - 1, int(std::max({X[0], X[1], X[2]}))); ++x) { const double u = ((X[1] - x - .5) * (Y[2] - y - .5) - (X[2] - x - .5) * (Y[1] - y - .5)) / A, v = ((X[2] - x - .5) * (Y[0] - y - .5) - (X[0] - x - .5) * (Y[2] - y - .5)) / A; if (u < 0 || v < 0 || u + v > 1) continue; const size_t at = size_t(y) * N + x; if (z < zb[at]) continue; zb[at] = z; for (int q = 0; q < 3; ++q) px[at * 3 + q] = col[q]; } } };
  for (int y = int(std::floor((cy - W / 2) / kTile)); y <= int(std::floor((cy + W / 2) / kTile)); ++y) for (int x = int(std::floor((cx - W / 2) / kTile)); x <= int(std::floor((cx + W / 2) / kTile)); ++x) { RawTile t; if (!f.read(Key{x, y}, t)) continue; mesh(groundMesh(t), t.key, false); mesh(paintMesh(t), t.key, true); }
  FILE* o = fopen(a[6], "wb"); std::fprintf(o, "P6 %d %d 255\n", N, N); fwrite(px.data(), 1, px.size(), o); fclose(o);
}
