// Shade in the corners of the kit pieces. Reads triangles with places in the mask picture, writes for every covered pixel its spot on the piece and how open it lies,
// and the same for loose points (the painted parts get it per corner). clang++ -std=c++20 -O3 bake.cpp -o bake ; bake in.bin out.bin
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <numeric>
#include <thread>
#include <vector>
struct V { float x, y, z; };
static V operator-(V a, V b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static V operator+(V a, V b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
static V operator*(V a, float k) { return {a.x * k, a.y * k, a.z * k}; }
static float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V cross(V a, V b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static V unit(V a) { const float l = std::sqrt(dot(a, a)); return l > 0 ? a * (1 / l) : a; }
struct Node { V lo, hi; int a, b; };                       // leaf: a = first, b = -count
struct Mesh {
  std::vector<V> p; std::vector<int> order; std::vector<Node> n;
  int build(int f, int l) {
    Node q{{1e9f, 1e9f, 1e9f}, {-1e9f, -1e9f, -1e9f}, f, -(l - f)};
    for (int i = f; i < l; ++i) for (int k = 0; k < 3; ++k) { const V v = p[size_t(order[size_t(i)] * 3 + k)]; q.lo = {std::min(q.lo.x, v.x), std::min(q.lo.y, v.y), std::min(q.lo.z, v.z)}; q.hi = {std::max(q.hi.x, v.x), std::max(q.hi.y, v.y), std::max(q.hi.z, v.z)}; }
    const int me = int(n.size()); n.push_back(q); if (l - f <= 4) return me;
    const V d = q.hi - q.lo; const int ax = d.x > d.y && d.x > d.z ? 0 : d.y > d.z ? 1 : 2; const auto mid = [&](int t) { const V a = p[size_t(t) * 3], b = p[size_t(t) * 3 + 1], c = p[size_t(t) * 3 + 2]; return ax == 0 ? a.x + b.x + c.x : ax == 1 ? a.y + b.y + c.y : a.z + b.z + c.z; };
    const int m = (f + l) / 2; std::nth_element(order.begin() + f, order.begin() + m, order.begin() + l, [&](int a, int b) { return mid(a) < mid(b); });
    const int a = build(f, m), b = build(m, l); n[size_t(me)].a = a; n[size_t(me)].b = b; return me;
  }
  float hit(V o, V d, float far) const {                   // distance to the nearest face, far if none
    int st[64], k = 0; st[k++] = 0; const V inv{1 / d.x, 1 / d.y, 1 / d.z}; float best = far;
    while (k) {
      const Node& q = n[size_t(st[--k])]; float t0 = 0, t1 = best;
      const float ax = (q.lo.x - o.x) * inv.x, bx = (q.hi.x - o.x) * inv.x, ay = (q.lo.y - o.y) * inv.y, by = (q.hi.y - o.y) * inv.y, az = (q.lo.z - o.z) * inv.z, bz = (q.hi.z - o.z) * inv.z;
      t0 = std::max({t0, std::min(ax, bx), std::min(ay, by), std::min(az, bz)}); t1 = std::min({t1, std::max(ax, bx), std::max(ay, by), std::max(az, bz)}); if (t0 > t1 + 1e-5f) continue;
      if (q.b >= 0) { st[k++] = q.a; st[k++] = q.b; continue; }
      for (int i = q.a; i < q.a - q.b; ++i) { const size_t t = size_t(order[size_t(i)]) * 3; const V e1 = p[t + 1] - p[t], e2 = p[t + 2] - p[t], h = cross(d, e2); const float det = dot(e1, h); if (std::fabs(det) < 1e-12f) continue; const V s = o - p[t]; const float u = dot(s, h) / det; if (u < 0 || u > 1) continue; const V r = cross(s, e1); const float v = dot(d, r) / det; if (v < 0 || u + v > 1) continue; const float w = dot(e2, r) / det; if (w > 1e-4f && w < best) best = w; }
    }
    return best;
  }
  float open(V o, V nn, uint32_t seed, int rays) const {     // share of the sky seen, near things count more; reach 1.2 m
    const V t = unit(std::fabs(nn.x) < .8f ? cross(nn, {1, 0, 0}) : cross(nn, {0, 1, 0})), b = cross(nn, t); float s = 0; const float r0 = float(seed * 2654435761u >> 8) / 16777216.f, r1 = float((seed ^ 0x5bd1e995u) * 2246822519u >> 8) / 16777216.f;
    for (int i = 0; i < rays; ++i) { const float a = 6.2831853f * std::fmod(float(i) * .618034f + r0, 1.f), z2 = std::fmod((float(i) + .5f) / float(rays) + r1 / float(rays), 1.f), r = std::sqrt(z2), z = std::sqrt(1 - z2); const V d = t * (r * std::cos(a)) + b * (r * std::sin(a)) + nn * z; const float q = hit(o + nn * .004f, d, 1.2f); s += std::min(1.f, q / 1.2f) * .75f + (q >= 1.2f ? .25f : 0.f); }
    return s / float(rays);
  }
};
int main(int c, char** v) {
  if (c < 3) return 2;
  FILE* f = std::fopen(v[1], "rb"); FILE* g = std::fopen(v[2], "wb"); int32_t pieces; if (!f || !g || std::fread(&pieces, 4, 1, f) != 1) return 2;
  for (int k = 0; k < pieces; ++k) {
    int32_t h[4]; if (std::fread(h, 4, 4, f) != 4) return 2;  // width, height, triangles, points; per triangle 9 floats place + 6 floats pixel (first < -1e8: none)
    Mesh m; std::vector<float> uv(size_t(h[2]) * 6), pt(size_t(h[3]) * 6); m.p.resize(size_t(h[2]) * 3);
    for (int i = 0; i < h[2]; ++i) if (std::fread(&m.p[size_t(i) * 3], 4, 9, f) != 9 || std::fread(&uv[size_t(i) * 6], 4, 6, f) != 6) return 2;
    if (h[3] && std::fread(pt.data(), 4, pt.size(), f) != pt.size()) return 2;
    m.order.resize(size_t(h[2])); std::iota(m.order.begin(), m.order.end(), 0); m.build(0, h[2]);
    const size_t W = size_t(h[0]), H = size_t(h[1]); std::vector<float> out(W * H * 6, 0.f);   // u z n, normal z, open, 1 = covered
    for (int i = 0; i < h[2]; ++i) {
      const float* q = &uv[size_t(i) * 6]; if (q[0] < -1e8f) continue; const V a = m.p[size_t(i) * 3], b = m.p[size_t(i) * 3 + 1], d = m.p[size_t(i) * 3 + 2]; const V nn = unit(cross(b - a, d - a)); const float ar = (q[2] - q[0]) * (q[5] - q[1]) - (q[3] - q[1]) * (q[4] - q[0]); if (std::fabs(ar) < 1e-9f) continue;
      const int x0 = std::max(0, int(std::floor(std::min({q[0], q[2], q[4]}) - 1.5f))), x1 = std::min(int(W) - 1, int(std::ceil(std::max({q[0], q[2], q[4]}) + 1.5f))), y0 = std::max(0, int(std::floor(std::min({q[1], q[3], q[5]}) - 1.5f))), y1 = std::min(int(H) - 1, int(std::ceil(std::max({q[1], q[3], q[5]}) + 1.5f)));
      const float l = std::sqrt(std::fabs(ar)); (void)l;
      for (int y = y0; y <= y1; ++y) for (int x = x0; x <= x1; ++x) {
        const float px = float(x) + .5f, py = float(y) + .5f; float w1 = ((px - q[0]) * (q[5] - q[1]) - (py - q[1]) * (q[4] - q[0])) / ar, w2 = ((q[2] - q[0]) * (py - q[1]) - (q[3] - q[1]) * (px - q[0])) / ar, w0 = 1 - w1 - w2;
        const bool in = w0 >= -1e-4f && w1 >= -1e-4f && w2 >= -1e-4f; float* o = &out[(size_t(y) * W + size_t(x)) * 6]; if (!in && o[5] > 0) continue;
        if (!in) { w0 = std::max(0.f, w0); w1 = std::max(0.f, w1); w2 = std::max(0.f, w2); const float s = w0 + w1 + w2; w0 /= s; w1 /= s; w2 /= s; const float ex = q[0] * w0 + q[2] * w1 + q[4] * w2 - px, ey = q[1] * w0 + q[3] * w1 + q[5] * w2 - py; if (ex * ex + ey * ey > 2.6f) continue; }
        const V s = a * w0 + b * w1 + d * w2; o[0] = s.x; o[1] = s.y; o[2] = s.z; o[3] = nn.y; o[4] = nn.x * 0 + nn.z; o[5] = in ? 1.f : .5f;
      }
    }
    // second pass, on four cores: how open is each pixel
    std::vector<float> ao(W * H, 1.f); std::vector<std::thread> t; const size_t step = 2;                    // every second pixel each way, filled in below
    std::vector<V> nor(W * H, V{0, 0, 1});
    for (int i = 0; i < h[2]; ++i) { const float* q = &uv[size_t(i) * 6]; if (q[0] < -1e8f) continue; const V a = m.p[size_t(i) * 3], b = m.p[size_t(i) * 3 + 1], d = m.p[size_t(i) * 3 + 2], nn = unit(cross(b - a, d - a)); const float ar = (q[2] - q[0]) * (q[5] - q[1]) - (q[3] - q[1]) * (q[4] - q[0]); if (std::fabs(ar) < 1e-9f) continue;
      const int x0 = std::max(0, int(std::min({q[0], q[2], q[4]}) - 2)), x1 = std::min(int(W) - 1, int(std::max({q[0], q[2], q[4]}) + 2)), y0 = std::max(0, int(std::min({q[1], q[3], q[5]}) - 2)), y1 = std::min(int(H) - 1, int(std::max({q[1], q[3], q[5]}) + 2));
      for (int y = y0; y <= y1; ++y) for (int x = x0; x <= x1; ++x) { const float px = float(x) + .5f, py = float(y) + .5f, w1 = ((px - q[0]) * (q[5] - q[1]) - (py - q[1]) * (q[4] - q[0])) / ar, w2 = ((q[2] - q[0]) * (py - q[1]) - (q[3] - q[1]) * (px - q[0])) / ar, w0 = 1 - w1 - w2; const bool in = w0 >= -1e-4f && w1 >= -1e-4f && w2 >= -1e-4f; const float* o = &out[(size_t(y) * W + size_t(x)) * 6]; const V s{o[0], o[1], o[2]}; if (in || (o[5] == .5f && std::fabs(dot(s - a, nn)) < 1e-3f)) nor[size_t(y) * W + size_t(x)] = nn; } }
    for (size_t th = 0; th < 4; ++th) t.emplace_back([&, th] { for (size_t y = 0; y < H; ++y) { if ((y / 2) % 4 != th) continue; for (size_t x = 0; x < W; ++x) { const float* o = &out[(y * W + x) * 6]; if (o[5] <= 0) continue; ao[y * W + x] = m.open({o[0], o[1], o[2]}, nor[y * W + x], uint32_t(y * W + x) + 1, 40); } } });
    for (auto& x : t) x.join(); (void)step;
    std::vector<float> res; res.reserve(W * H * 6); for (size_t i = 0; i < W * H; ++i) { const float* o = &out[i * 6]; const float r[6] = {o[0], o[1], o[2], nor[i].y, ao[i], o[5]}; res.insert(res.end(), r, r + 6); }
    std::fwrite(res.data(), 4, res.size(), g); std::vector<float> po; po.resize(size_t(h[3])); for (size_t i = 0; i < po.size(); ++i) po[i] = m.open({pt[i * 6], pt[i * 6 + 1], pt[i * 6 + 2]}, unit({pt[i * 6 + 3], pt[i * 6 + 4], pt[i * 6 + 5]}), uint32_t(i) + 1, 64); std::fwrite(po.data(), 4, po.size(), g);
  }
  std::fclose(f); std::fclose(g); return 0;
}
