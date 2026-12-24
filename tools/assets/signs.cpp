// signs.cpp: draws the pictures of all road signs into one atlas and makes the plates and the post they hang on.
//   clang++ -std=c++20 -O2 signs.cpp -lz -o signs && ./signs <out folder>
// Own drawings after the public designs of the Romanian and Italian highway codes; no font, no photograph. Order of the pictures: core/include/citystream/Signs.h.
#include <zlib.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <string>
#include <vector>
struct V { double x, y; };
struct C { double r, g, b; };
static const C RED{188, 18, 28}, BLUE{0, 74, 150}, WHITE{238, 238, 234}, BLACK{18, 18, 18}, YELLOW{246, 188, 0}, GREY{118, 120, 122};
static double seg(V p, V a, V b) { const double dx = b.x - a.x, dy = b.y - a.y, l = dx * dx + dy * dy, t = l > 0 ? std::clamp(((p.x - a.x) * dx + (p.y - a.y) * dy) / l, 0., 1.) : 0; return std::hypot(p.x - a.x - dx * t, p.y - a.y - dy * t); }
static double box(V p, V c, double hx, double hy, double r = 0) { const double x = std::abs(p.x - c.x) - hx + r, y = std::abs(p.y - c.y) - hy + r; return std::hypot(std::max(x, 0.), std::max(y, 0.)) + std::min(std::max(x, y), 0.) - r; }
static double poly(V p, const std::vector<V>& v) { double d = 1e9; bool in = false; for (size_t i = 0, j = v.size() - 1; i < v.size(); j = i++) { d = std::min(d, seg(p, v[j], v[i])); if ((v[i].y > p.y) != (v[j].y > p.y) && p.x < (v[j].x - v[i].x) * (p.y - v[i].y) / (v[j].y - v[i].y) + v[i].x) in = !in; } return in ? -d : d; }
struct Pic { V p; C c; void in(double d, C k) { if (d < 0) c = k; } };

// Letters as strokes in a box 1 wide and 1.5 high.
static std::vector<std::vector<V>> glyph(char ch) {
  const auto arc = [](double cx, double cy, double rx, double ry, double a, double b) { std::vector<V> v; const int n = 14; for (int i = 0; i <= n; ++i) { const double t = (a + (b - a) * i / n) * M_PI / 180; v.push_back({cx + rx * std::cos(t), cy + ry * std::sin(t)}); } return v; };
  switch (ch) {
    case '0': case 'O': return {arc(.5, .75, .42, .7, 0, 360)};
    case '1': return {{{.22, 1.1}, {.6, 1.45}, {.6, .05}}};
    case '2': { auto v = arc(.5, 1.02, .4, .43, 165, -35); v.push_back({.1, .05}); v.push_back({.92, .05}); return {v}; }
    case '3': return {arc(.47, 1.09, .38, .36, 150, -90), arc(.47, .39, .42, .34, 90, -150)};
    case '4': return {{{.72, .05}, {.72, 1.45}, {.06, .42}, {.98, .42}}};
    case '5': { auto v = arc(.46, .48, .44, .43, 120, -145); v.insert(v.begin(), {{.86, 1.45}, {.24, 1.45}, {.16, .78}}); return {v}; }
    case '6': { auto v = arc(.5, .46, .4, .41, 180, 540); v.insert(v.begin(), {{.78, 1.45}, {.32, 1.0}, {.12, .6}}); return {v}; }
    case '7': return {{{.08, 1.45}, {.92, 1.45}, {.38, .05}}};
    case '8': return {arc(.5, 1.1, .34, .35, 0, 360), arc(.5, .4, .42, .36, 0, 360)};
    case '9': { auto v = arc(.5, 1.04, .4, .41, 0, 360); v.insert(v.end(), {{.88, .9}, {.68, .5}, {.22, .05}}); return {v}; }
    case 'S': { auto v = arc(.5, 1.09, .38, .36, 30, 270); auto w = arc(.5, .39, .4, .34, 90, -150); v.insert(v.end(), w.begin(), w.end()); return {v}; }
    case 'T': return {{{.05, 1.45}, {.95, 1.45}}, {{.5, 1.45}, {.5, .05}}};
    case 'P': { auto v = arc(.5, 1.07, .4, .38, 90, -90); v.insert(v.begin(), {.12, 1.45}); v.push_back({.12, .69}); return {{{.12, .05}, {.12, 1.45}}, v}; }
    case 'Z': return {{{.08, 1.45}, {.92, 1.45}, {.08, .05}, {.92, .05}}};
    case 'N': return {{{.1, .05}, {.1, 1.45}, {.9, .05}, {.9, 1.45}}};
    case 'A': return {{{.02, .05}, {.5, 1.45}, {.98, .05}}, {{.2, .5}, {.8, .5}}};
    case 'E': return {{{.9, 1.45}, {.12, 1.45}, {.12, .05}, {.9, .05}}, {{.12, .77}, {.75, .77}}};
    case 'X': return {{{.05, 1.45}, {.95, .05}}, {{.95, 1.45}, {.05, .05}}};
    case 'C': return {arc(.55, .75, .45, .7, 48, 312)};
    case 'B': { auto v = arc(.5, 1.1, .34, .35, 90, -90), w = arc(.5, .4, .42, .35, 90, -90); v.insert(v.begin(), {.12, 1.45}); v.push_back({.12, .75}); w.insert(w.begin(), {.12, .75}); w.push_back({.12, .05}); return {{{.12, .05}, {.12, 1.45}}, v, w}; }
    case 'U': { auto v = arc(.5, .5, .4, .45, 180, 360); v.insert(v.begin(), {.1, 1.45}); v.push_back({.9, 1.45}); return {v}; }
    default: return {};
  }
}
static void text(Pic& q, const std::string& s, V mid, double high, double wide, double thick, C k) {   // high: of a letter; wide: of a letter
  static std::map<char, std::vector<std::vector<V>>> all; const double gap = wide * .3, W = double(s.size()) * wide + double(s.size() - 1) * gap;
  for (size_t i = 0; i < s.size(); ++i) { auto g = all.find(s[i]); if (g == all.end()) g = all.emplace(s[i], glyph(s[i])).first; const double x0 = mid.x - W / 2 + double(i) * (wide + gap), y0 = mid.y - high / 2; if (q.p.x < x0 - thick || q.p.x > x0 + wide + thick) continue;
    for (auto& l : g->second) for (size_t j = 1; j < l.size(); ++j) q.in(seg(q.p, {x0 + l[j - 1].x * wide, y0 + l[j - 1].y / 1.5 * high}, {x0 + l[j].x * wide, y0 + l[j].y / 1.5 * high}) - thick / 2, k); }
}
static void arrow(Pic& q, const std::vector<V>& way, double thick, double headLong, double headWide, C k) {   // the last point is the tip
  const V b = way.back(), a = way[way.size() - 2]; const double l = std::hypot(b.x - a.x, b.y - a.y), ux = (b.x - a.x) / l, uy = (b.y - a.y) / l; const V n{b.x - ux * headLong, b.y - uy * headLong};
  for (size_t i = 1; i < way.size(); ++i) { const V p = way[i - 1], e = i + 1 == way.size() ? n : way[i]; const double m = std::hypot(e.x - p.x, e.y - p.y), vx = (e.x - p.x) / m, vy = (e.y - p.y) / m, s = (q.p.x - p.x) * vx + (q.p.y - p.y) * vy, t = std::abs((q.p.x - p.x) * vy - (q.p.y - p.y) * vx); if (s > (i > 1 ? -thick / 2 : 0) && s < m + .01 && t < thick / 2) q.c = k; if (i > 1) q.in(std::hypot(q.p.x - p.x, q.p.y - p.y) - thick / 2, k); }
  q.in(poly(q.p, {b, {n.x - uy * headWide / 2, n.y + ux * headWide / 2}, {n.x + uy * headWide / 2, n.y - ux * headWide / 2}}), k);
}
static void walker(Pic& q, V at, double h, C k) {   // a person walking to the left, h high
  const auto P = [&](double x, double y) { return V{at.x + x * h, at.y + y * h}; }; const auto L = [&](V a, V b, double w) { q.in(seg(q.p, a, b) - w * h / 2, k); };
  q.in(std::hypot(q.p.x - P(-.03, .92).x, q.p.y - P(-.03, .92).y) - .085 * h, k); L(P(0, .74), P(.03, .46), .19); L(P(.02, .45), P(-.12, .22), .11); L(P(-.12, .22), P(-.2, .02), .09); L(P(.04, .45), P(.14, .22), .11); L(P(.14, .22), P(.27, .03), .09); L(P(-.02, .76), P(-.2, .52), .07); L(P(.03, .76), P(.2, .55), .07);
}
static void busSide(Pic& q, V c, double w, C k, C hole) { const double h = w * .42; q.in(box(q.p, c, w / 2, h / 2, w * .05), k); for (int i = 0; i < 4; ++i) q.in(box(q.p, {c.x - w * .36 + i * w * .24, c.y + h * .16}, w * .095, h * .17), hole); for (double x : {-.28, .28}) { q.in(std::hypot(q.p.x - c.x - x * w, q.p.y - c.y + h * .5) - w * .1, hole); q.in(std::hypot(q.p.x - c.x - x * w, q.p.y - c.y + h * .5) - w * .075, k); } }
static void bike(Pic& q, V c, double w, C k) { const double t = w * .045, r = w * .21; const V a{c.x - w * .28, c.y - w * .1}, b{c.x + w * .28, c.y - w * .1}, m{c.x - w * .03, c.y - w * .1}, s{c.x - w * .11, c.y + w * .17}, f{c.x + w * .18, c.y + w * .17}; for (V o : {a, b}) q.in(std::abs(std::hypot(q.p.x - o.x, q.p.y - o.y) - r) - t / 2, k); for (auto [x, y] : std::initializer_list<std::pair<V, V>>{{a, m}, {m, s}, {a, s}, {s, f}, {m, f}, {f, b}, {f, {f.x - w * .02, f.y + w * .1}}, {{f.x - w * .02, f.y + w * .1}, {f.x + w * .08, f.y + w * .1}}, {s, {s.x - w * .02, s.y + w * .06}}, {{s.x - w * .08, s.y + w * .06}, {s.x + w * .05, s.y + w * .06}}}) q.in(seg(q.p, x, y) - t / 2, k); }

// p in metres from the middle of the plate; w, h its size.
static C draw(int cell, V p) {
  Pic q{p, GREY}; const auto disc = [&](C rim, C in, double ring) { q.c = rim; q.in(std::hypot(p.x, p.y) - (.3 - ring), in); };
  const auto triangle = [&](double up) { const std::vector<V> t{{-.45, -.39 * up}, {.45, -.39 * up}, {0, .39 * up}}; const double d = poly(p, t); q.c = WHITE; q.in(d + .008, RED); q.in(d + .085, WHITE); };
  const auto order = [&] { disc(WHITE, BLUE, .012); };
  switch (cell) {
    case 1: triangle(-1); break;
    case 2: { q.c = WHITE; double d = -1e9; for (int i = 0; i < 8; ++i) d = std::max(d, p.x * std::cos(i * M_PI / 4) + p.y * std::sin(i * M_PI / 4)); q.in(d - .333, RED); text(q, "STOP", {0, 0}, .23, .115, .036, WHITE); break; }
    case 3: { const double d = std::abs(p.x) + std::abs(p.y); q.c = BLACK; q.in(d - .388, WHITE); q.in(d - .29, BLACK); q.in(d - .278, YELLOW); break; }
    case 4: triangle(1); q.in(box(p, {0, -.135}, .15, .012), BLACK); arrow(q, {{0, -.27}, {0, .14}}, .062, .12, .14, BLACK); break;
    case 5: order(); for (int i = 0; i < 3; ++i) { std::vector<V> a; for (int j = 0; j <= 8; ++j) { const double t = (90 + i * 120 + j * 10.5) * M_PI / 180; a.push_back({.165 * std::cos(t), .165 * std::sin(t)}); } arrow(q, a, .045, .085, .13, WHITE); } break;
    case 6: disc(WHITE, RED, .01); q.in(box(p, {0, 0}, .22, .055), WHITE); break;
    case 7: q.c = WHITE; q.in(box(p, {0, 0}, .287, .287, .02), BLUE); arrow(q, {{0, -.22}, {0, .23}}, .1, .17, .27, WHITE); break;
    case 24: case 25: { const bool end = cell == 25; const C k = end ? GREY : BLACK; q.c = WHITE; q.in(std::abs(box(p, {0, 0}, .28, .38, .02)) - .005, k); const double d = std::hypot(p.x, p.y - .1); q.in(d - .235, end ? GREY : RED); q.in(d - .185, WHITE); text(q, "30", {0, .1}, .19, .1, .036, k); text(q, "ZONA", {0, -.25}, .12, .085, .024, k); if (end) for (int i = -2; i < 3; ++i) q.in(seg(p, {-.24 + i * .022, -.33}, {.24 + i * .022, .33}) - .005, BLACK); break; }
    case 26: case 27: { q.c = WHITE; q.in(box(p, {0, 0}, .387, .287, .02), BLUE); q.in(poly(p, {{.1, -.2}, {.1, .08}, {.07, .08}, {.2, .22}, {.33, .08}, {.3, .08}, {.3, -.2}}), WHITE); q.in(box(p, {.2, -.13}, .035, .07), BLUE); q.in(box(p, {.2, .03}, .035, .03), BLUE);
      walker(q, {-.2, -.12}, .33, WHITE); walker(q, {-.02, -.14}, .2, WHITE); q.in(std::hypot(p.x + .09, p.y + .17) - .02, WHITE); q.in(box(p, {-.2, -.235}, .11, .022, .01), WHITE); q.in(box(p, {-.19, -.2}, .06, .02, .01), WHITE); if (cell == 27) q.in(seg(p, {-.36, -.26}, {.36, .26}) - .022, RED); break; }
    case 28: { q.c = WHITE; q.in(box(p, {0, 0}, .287, .287, .02), BLUE); q.in(poly(p, {{-.235, -.2}, {.235, -.2}, {0, .225}}), WHITE); for (int i = -2; i < 3; ++i) q.in(poly(p, {{i * .075 - .022, -.185}, {i * .075 + .022, -.185}, {i * .062 + .018, -.13}, {i * .062 - .018, -.13}}), BLACK); walker(q, {0, -.15}, .27, BLACK); break; }
    case 29: order(); arrow(q, {{-.2, 0}, {.22, 0}}, .075, .13, .2, WHITE); break;
    case 30: order(); arrow(q, {{.2, 0}, {-.22, 0}}, .075, .13, .2, WHITE); break;
    case 31: order(); arrow(q, {{0, -.2}, {0, .22}}, .075, .13, .2, WHITE); break;
    case 32: case 33: { order(); const double s = cell == 32 ? 1 : -1; arrow(q, {{-.05 * s, -.2}, {-.05 * s, .22}}, .06, .11, .165, WHITE); arrow(q, {{-.05 * s, -.1}, {-.05 * s, -.02}, {.2 * s, -.02}}, .06, .1, .155, WHITE); break; }
    case 34: order(); arrow(q, {{0, -.2}, {0, .02}, {.21, .02}}, .06, .1, .155, WHITE); arrow(q, {{0, -.2}, {0, .02}, {-.21, .02}}, .06, .1, .155, WHITE); break;
    case 35: case 36: { disc(RED, WHITE, .045); const double s = cell == 35 ? 1 : -1; arrow(q, {{-.06 * s, -.16}, {-.06 * s, .06}, {.16 * s, .06}}, .055, .1, .15, BLACK); q.in(seg(p, {-.17, .17}, {.17, -.17}) - .022, RED); q.in(.255 - std::hypot(p.x, p.y), RED); break; }
    case 37: { disc(RED, WHITE, .045); std::vector<V> a{{.09, -.16}, {.09, .04}}; for (int j = 1; j < 9; ++j) { const double t = j * M_PI / 9; a.push_back({.09 * std::cos(t), .04 + .09 * std::sin(t)}); } a.push_back({-.09, .04}); a.push_back({-.09, -.13}); arrow(q, a, .05, .1, .14, BLACK); q.in(seg(p, {-.17, .17}, {.17, -.17}) - .022, RED); q.in(.255 - std::hypot(p.x, p.y), RED); break; }
    case 38: case 39: case 40: case 41: case 42: case 43: { q.c = WHITE; q.in(std::abs(box(p, {0, 0}, .288, .138, .015)) - .004, BLACK); text(q, cell < 41 ? "EXCEPTAT" : "ECCETTO", {0, .08}, .07, .044, .013, BLACK); const int k = (cell - 38) % 3; if (k == 0) busSide(q, {0, -.045}, .24, BLACK, WHITE); if (k == 1) bike(q, {0, -.045}, .23, BLACK); if (k == 2) { busSide(q, {-.13, -.045}, .22, BLACK, WHITE); bike(q, {.14, -.045}, .21, BLACK); } break; }
    case 44: q.c = WHITE; q.in(box(p, {0, 0}, .287, .287, .02), BLUE); arrow(q, {{.13, -.21}, {.13, .22}}, .075, .13, .19, WHITE); arrow(q, {{-.13, .06}, {-.13, -.22}}, .075, .13, .19, WHITE); text(q, "BUS", {-.13, .15}, .1, .055, .018, WHITE); for (int i = 0; i < 4; ++i) q.in(box(p, {.0, -.2 + i * .13}, .006, .035), WHITE); break;
    default: if (cell >= 8 && cell < 24) { static const int v[] = {5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130}; const std::string s = std::to_string(v[cell - 8]); disc(WHITE, RED, .006); q.in(std::hypot(p.x, p.y) - .235, WHITE); s.size() < 3 ? text(q, s, {0, 0}, .25, .13, .046, BLACK) : text(q, s, {0, 0}, .2, .095, .036, BLACK); } break;
  }
  return q.c;
}
static V sizeOf(int c) { return c == 1 || c == 4 ? V{.9, .78} : c == 2 ? V{.7, .7} : c == 3 ? V{.8, .8} : c == 24 || c == 25 ? V{.6, .8} : c == 26 || c == 27 ? V{.8, .6} : c >= 38 && c <= 43 ? V{.6, .3} : V{.6, .6}; }

static void png(const std::string& file, int w, int h, const std::vector<uint8_t>& rgb) {
  std::string raw; for (int y = 0; y < h; ++y) { raw += '\0'; raw.append(reinterpret_cast<const char*>(&rgb[size_t(y * w * 3)]), size_t(w * 3)); } uLongf n = compressBound(raw.size()); std::string z(n, 0); compress2(reinterpret_cast<Bytef*>(z.data()), &n, reinterpret_cast<const Bytef*>(raw.data()), raw.size(), 9); z.resize(n);
  std::ofstream f(file, std::ios::binary); const auto be = [](uint32_t v) { return std::string{char(v >> 24), char(v >> 16), char(v >> 8), char(v)}; }; const auto part = [&](std::string t, const std::string& d) { t += d; f << be(uint32_t(d.size())) << t << be(uint32_t(crc32(0, reinterpret_cast<const Bytef*>(t.data()), uInt(t.size())))); };
  f << "\x89PNG\r\n\x1a\n"; part("IHDR", be(uint32_t(w)) + be(uint32_t(h)) + std::string("\x08\x02\x00\x00\x00", 5)); part("IDAT", z); part("IEND", "");
}

// Meshes, 1 m x 1 m, looking to +X of the engine. u, v: 0..1 on the picture; u = 2: bare metal (rim, back, post, clamps).
struct Mesh { std::vector<float> p, n, t; std::vector<uint32_t> i;
  uint32_t at(double x, double y, double z, double nx, double ny, double nz, double u, double v) { for (double k : {x, z, y}) p.push_back(float(k)); for (double k : {nx, nz, ny}) n.push_back(float(k)); t.push_back(float(u)); t.push_back(float(v)); return uint32_t(t.size() / 2 - 1); }   // glTF has y up; the engine turns it back
  void tri(uint32_t a, uint32_t b, uint32_t c) { const auto P = [&](uint32_t k, int q) { return double(p[k * 3 + uint32_t(q)]); }; const double ux = P(b, 0) - P(a, 0), uy = P(b, 1) - P(a, 1), uz = P(b, 2) - P(a, 2), vx = P(c, 0) - P(a, 0), vy = P(c, 1) - P(a, 1), vz = P(c, 2) - P(a, 2); const double d = (uy * vz - uz * vy) * n[a * 3] + (uz * vx - ux * vz) * n[a * 3 + 1] + (ux * vy - uy * vx) * n[a * 3 + 2]; i.push_back(a); i.push_back(d > 0 ? b : c); i.push_back(d > 0 ? c : b); }
};
static Mesh plate(std::vector<V> o) {   // outline seen from the front, x to the right
  Mesh m; const double T = .012; std::vector<uint32_t> f, b; for (V q : o) { f.push_back(m.at(T, -q.x, q.y, 1, 0, 0, .5 + q.x, .5 - q.y)); b.push_back(m.at(-T, -q.x, q.y, -1, 0, 0, 2, .5)); }
  for (size_t k = 1; k + 1 < o.size(); ++k) { m.tri(f[0], f[k], f[k + 1]); m.tri(b[0], b[k], b[k + 1]); }
  for (size_t k = 0; k < o.size(); ++k) { const V p = o[k], q = o[(k + 1) % o.size()]; double nx = q.y - p.y, ny = p.x - q.x; const double l = std::hypot(nx, ny); if (l < 1e-6) continue; nx /= l; ny /= l; if (nx * (p.x + q.x) + ny * (p.y + q.y) < 0) { nx = -nx; ny = -ny; } const uint32_t a = m.at(T, -p.x, p.y, 0, -nx, ny, 2, .5), c = m.at(T, -q.x, q.y, 0, -nx, ny, 2, .5), d = m.at(-T, -q.x, q.y, 0, -nx, ny, 2, .5), e = m.at(-T, -p.x, p.y, 0, -nx, ny, 2, .5); m.tri(a, c, d); m.tri(a, d, e); }
  for (double z : {-.22, .22}) { const double x0 = -T, x1 = -.05, h = .018, w = .09; const V c[] = {{-w, z - h}, {w, z - h}, {w, z + h}, {-w, z + h}}; uint32_t q[4]; for (int k = 0; k < 4; ++k) q[k] = m.at(x1, c[k].x, c[k].y, -1, 0, 0, 2, .5); m.tri(q[0], q[1], q[2]); m.tri(q[0], q[2], q[3]); for (double s : {-1., 1.}) { const uint32_t r[] = {m.at(x0, -w, z + s * h, 0, 0, s, 2, .5), m.at(x0, w, z + s * h, 0, 0, s, 2, .5), m.at(x1, w, z + s * h, 0, 0, s, 2, .5), m.at(x1, -w, z + s * h, 0, 0, s, 2, .5)}; m.tri(r[0], r[1], r[2]); m.tri(r[0], r[2], r[3]); } }   // the clamps
  return m;
}
static Mesh post() { Mesh m; const int n = 12; const double r = .03; std::vector<uint32_t> a, b; for (int k = 0; k <= n; ++k) { const double t = 2 * M_PI * k / n, c = std::cos(t), s = std::sin(t); a.push_back(m.at(r * c, r * s, 0, c, s, 0, 2, .5)); b.push_back(m.at(r * c, r * s, 1, c, s, 0, 2, .5)); } for (size_t k = 0; k < size_t(n); ++k) { m.tri(a[k], a[k + 1], b[k + 1]); m.tri(a[k], b[k + 1], b[k]); } const uint32_t c = m.at(0, 0, 1, 0, 0, 1, 2, .5); std::vector<uint32_t> t; for (int k = 0; k <= n; ++k) t.push_back(m.at(r * std::cos(2 * M_PI * k / n), r * std::sin(2 * M_PI * k / n), 1, 0, 0, 1, 2, .5)); for (size_t k = 0; k < size_t(n); ++k) m.tri(c, t[k], t[k + 1]); return m; }
static void glb(const std::string& file, const std::string& name, const Mesh& m) {
  std::string bin; const auto add = [&](const void* p, size_t n) { const size_t at = bin.size(); bin.append(static_cast<const char*>(p), n); while (bin.size() & 3) bin += '\0'; return at; }; const size_t P = add(m.p.data(), m.p.size() * 4), N = add(m.n.data(), m.n.size() * 4), T = add(m.t.data(), m.t.size() * 4), I = add(m.i.data(), m.i.size() * 4); float lo[3] = {9, 9, 9}, hi[3] = {-9, -9, -9}; for (size_t k = 0; k < m.p.size(); ++k) { lo[k % 3] = std::min(lo[k % 3], m.p[k]); hi[k % 3] = std::max(hi[k % 3], m.p[k]); }
  char j[2400]; const size_t v = m.p.size() / 3; std::snprintf(j, sizeof j, R"({"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0,"name":"%s"}],"meshes":[{"name":"%s","primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2},"indices":3,"material":0}]}],"materials":[{"name":"Sign"}],"buffers":[{"byteLength":%zu}],"bufferViews":[{"buffer":0,"byteOffset":%zu,"byteLength":%zu},{"buffer":0,"byteOffset":%zu,"byteLength":%zu},{"buffer":0,"byteOffset":%zu,"byteLength":%zu},{"buffer":0,"byteOffset":%zu,"byteLength":%zu}],"accessors":[{"bufferView":0,"componentType":5126,"count":%zu,"type":"VEC3","min":[%f,%f,%f],"max":[%f,%f,%f]},{"bufferView":1,"componentType":5126,"count":%zu,"type":"VEC3"},{"bufferView":2,"componentType":5126,"count":%zu,"type":"VEC2"},{"bufferView":3,"componentType":5125,"count":%zu,"type":"SCALAR"}]})", name.c_str(), name.c_str(), bin.size(), P, m.p.size() * 4, N, m.n.size() * 4, T, m.t.size() * 4, I, m.i.size() * 4, v, double(lo[0]), double(lo[1]), double(lo[2]), double(hi[0]), double(hi[1]), double(hi[2]), v, v, m.i.size());
  std::string js = j; while (js.size() & 3) js += ' '; std::ofstream f(file, std::ios::binary); const auto u = [&](uint32_t k) { f.write(reinterpret_cast<const char*>(&k), 4); }; f << "glTF"; u(2); u(uint32_t(28 + js.size() + bin.size())); u(uint32_t(js.size())); f << "JSON" << js; u(uint32_t(bin.size())); f.write("BIN\0", 4); f << bin;
}
int main(int c, char** a) {
  if (c < 2) { std::puts("signs <out folder>"); return 2; } const std::string to = std::string(a[1]) + "/"; const int S = 2048, K = 256, Q = 4; std::vector<uint8_t> px(size_t(S * S * 3));
  for (int y = 0; y < S; ++y) for (int x = 0; x < S; ++x) { const int cell = y / K * 8 + x / K; const V z = sizeOf(cell); C s{0, 0, 0}; for (int i = 0; i < Q; ++i) for (int j = 0; j < Q; ++j) { const V p{((x % K + (i + .5) / Q) / K - .5) * z.x, (.5 - (y % K + (j + .5) / Q) / K) * z.y}; const C k = draw(cell, p); s.r += k.r; s.g += k.g; s.b += k.b; } uint8_t* o = &px[size_t((y * S + x) * 3)]; o[0] = uint8_t(s.r / (Q * Q)); o[1] = uint8_t(s.g / (Q * Q)); o[2] = uint8_t(s.b / (Q * Q)); }
  png(to + "sign_atlas.png", S, S, px);
  const auto ring = [](int n, double r, double from) { std::vector<V> v; for (int k = 0; k < n; ++k) v.push_back({r * std::cos(from + 2 * M_PI * k / n), r * std::sin(from + 2 * M_PI * k / n)}); return v; };
  const auto soft = [](const std::vector<V>& v, double cut) { std::vector<V> o; for (size_t k = 0; k < v.size(); ++k) { const V p = v[(k + v.size() - 1) % v.size()], q = v[k], n = v[(k + 1) % v.size()]; const double l = std::hypot(p.x - q.x, p.y - q.y), e = std::hypot(n.x - q.x, n.y - q.y); const V A{q.x + (p.x - q.x) * cut / l, q.y + (p.y - q.y) * cut / l}, B{q.x + (n.x - q.x) * cut / e, q.y + (n.y - q.y) * cut / e}; for (int t = 0; t <= 3; ++t) { const double s = t / 3., u = 1 - s; o.push_back({u * u * A.x + 2 * u * s * q.x + s * s * B.x, u * u * A.y + 2 * u * s * q.y + s * s * B.y}); } } return o; };
  glb(to + "sign_post.glb", "sign_post", post()); glb(to + "sign_disc.glb", "sign_disc", plate(ring(40, .5, 0))); glb(to + "sign_up.glb", "sign_up", plate(soft({{-.5, -.5}, {.5, -.5}, {0, .5}}, .06))); glb(to + "sign_down.glb", "sign_down", plate(soft({{-.5, .5}, {0, -.5}, {.5, .5}}, .06)));
  glb(to + "sign_octagon.glb", "sign_octagon", plate(ring(8, .5 / std::cos(M_PI / 8), M_PI / 8))); glb(to + "sign_square.glb", "sign_square", plate(soft({{-.5, -.5}, {.5, -.5}, {.5, .5}, {-.5, .5}}, .05))); glb(to + "sign_diamond.glb", "sign_diamond", plate(soft({{0, -.5}, {.5, 0}, {0, .5}, {-.5, 0}}, .05)));
}
