// See motion_check.sh. The few words of HLSL that the formulas need, then checks and three pictures: clouds from above, gusts along a street, steam.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>
typedef float float2 __attribute__((ext_vector_type(2))); typedef float float3 __attribute__((ext_vector_type(3))); typedef float float4 __attribute__((ext_vector_type(4)));
namespace hlsl {
static float2 F2(float a, float b) { return {a, b}; } static float3 F3(float a, float b, float c) { return {a, b, c}; } static float4 F4(float a, float b, float c, float d) { return {a, b, c, d}; }
static float sin(float a) { return ::sinf(a); } static float cos(float a) { return ::cosf(a); } static float sqrt(float a) { return ::sqrtf(a); } static float exp(float a) { return ::expf(a); } static float floor(float a) { return ::floorf(a); } static float abs(float a) { return ::fabsf(a); }
static float frac(float a) { return a - ::floorf(a); } static float saturate(float a) { return std::clamp(a, 0.f, 1.f); } static float min(float a, float b) { return std::min(a, b); } static float max(float a, float b) { return std::max(a, b); } static float sign(float a) { return a > 0 ? 1.f : a < 0 ? -1.f : 0.f; } static float step(float e, float x) { return x >= e ? 1.f : 0.f; }
static float lerp(float a, float b, float t) { return a + (b - a) * t; } static float smoothstep(float a, float b, float x) { const float t = saturate((x - a) / (b - a)); return t * t * (3 - 2 * t); }
static float dot(float2 a, float2 b) { return a.x * b.x + a.y * b.y; } static float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; } static float length(float2 a) { return ::sqrtf(dot(a, a)); } static float length(float3 a) { return ::sqrtf(dot(a, a)); }
static float2 floor(float2 a) { return {floor(a.x), floor(a.y)}; } static float4 sin(float4 a) { return {sin(a.x), sin(a.y), sin(a.z), sin(a.w)}; } static float4 frac(float4 a) { return {frac(a.x), frac(a.y), frac(a.z), frac(a.w)}; }
#include "formulas.h"
}

static void picture(const std::string& path, int w, int h, const auto& at) { std::FILE* f = std::fopen(path.c_str(), "wb"); std::fprintf(f, "P5 %d %d 255\n", w, h); for (int y = 0; y < h; ++y) for (int x = 0; x < w; ++x) std::fputc(int(255 * hlsl::saturate(at(x, y))), f); std::fclose(f); }
using hlsl::F2; using hlsl::F3; using hlsl::F4;
int main(int, char** argv) {
  const std::string out = argv[1]; int wrong = 0; const auto must = [&](bool ok, const char* what) { if (!ok) { ++wrong; std::printf("WRONG: %s\n", what); } };
  const float4 clear = F4(.8f, .6f, .22f, .55f), rain = F4(.8f, .6f, .45f, .9f), none = F4(.8f, .6f, 0, 0), eye = F4(500000, -300000, 200, 6000);
  // how far a tree goes, near the eye, at the edge of the reach and with the wind off; H 8.5 m, flex 16 cm, flutter 1.2 cm as for a street lime
  for (auto [name, wind] : {std::pair{"clear", clear}, std::pair{"rain", rain}, std::pair{"off", none}}) {
    float most = 0, trunk = 0, step1 = 0, beyond = 0, sum = 0; int n = 0;
    for (int i = 0; i < 40000; ++i) { const float t = i * .0333f; const float3 foot = F3(500000 + (i % 7) * 500.f, -300000 + (i % 5) * 300.f, 13), local = F3(((i * 37) % 400) - 200.f, ((i * 91) % 400) - 200.f, float((i * 53) % 850)); const float3 r = hlsl::wind(t, wind, eye, foot, foot + local, local, 850, 16, 1.2f, 6000), r2 = hlsl::wind(t + .0333f, wind, eye, foot, foot + local, local, 850, 16, 1.2f, 6000);
      most = hlsl::max(most, hlsl::length(r)); sum += hlsl::length(r); ++n; step1 = hlsl::max(step1, hlsl::length(r2 - r)); const float3 low = F3(0, 0, 60); trunk = hlsl::max(trunk, hlsl::length(hlsl::wind(t, wind, eye, foot, foot + low, low, 850, 16, 0, 6000))); const float3 far = F3(500000 + 6100, -300000, 13); beyond = hlsl::max(beyond, hlsl::length(hlsl::wind(t, wind, eye, far, far + local, local, 850, 16, 1.2f, 6000))); }
    std::printf("tree, wind %-5s: mean %.1f cm, most %.1f cm, most in one frame %.1f cm, trunk at 60 cm %.2f cm, beyond the reach %.1f cm\n", name, sum / n, most, step1, trunk, beyond); must(most < 36.4f, "a tree goes farther than the bound given to the engine"); must(beyond == 0, "wind beyond its reach"); if (wind.w == 0) must(most == 0, "moves without wind");
  }
  float most = 0; for (int i = 0; i < 20000; ++i) most = hlsl::max(most, hlsl::length(hlsl::cloth(i * .033f, rain, eye, eye.xyz, eye.xyz + F3(i % 90, 0, i % 130), F3(0, 1, 0), 14, 1, 8000))); std::printf("flag: most %.0f cm\n", most); must(most < 42, "a flag goes farther than its bound");
  most = 0; float late = 0; for (int i = 0; i < 4000; ++i) { const float back = i * .05f - 20; const float l = hlsl::length(hlsl::wire(3, clear, F3(-back * 100, 0, 555), F4(0, 0, 0, 1), F4(1, 0, 9, 0), 1)); most = hlsl::max(most, l); if (back > 120) late = hlsl::max(late, l); } std::printf("contact wire behind a tram at 9 m/s: most %.1f cm, 120 m behind %.1f cm\n", most, late); must(most < 15, "the wire jumps too far");
  double shade = 0, dark = 0; const int N = 700; std::vector<float> c(N * N); for (int y = 0; y < N; ++y) for (int x = 0; x < N; ++x) { c[y * N + x] = hlsl::cloud(100, clear, F3(1e6f + x * 300, -5e5f + y * 300, 0), F4(.74f, -.27f, -.62f, .72f)); shade += c[y * N + x] < .64f; dark += c[y * N + x]; } std::printf("clouds: %.0f %% of the ground in shade, light on average %.2f\n", 100 * shade / N / N, dark / N / N); must(shade / N / N > .12 && shade / N / N < .5, "too much or too little shade");
  picture(out + "/clouds.pgm", N, N, [&](int x, int y) { return c[y * N + x]; });
  { float was = 1; int turns = 0; float longest = 0, since = 0; for (int i = 0; i < 36000; ++i) { const float v = hlsl::cloud(i * .1f, clear, F3(1e6f, -5e5f, 0), F4(.74f, -.27f, -.62f, .72f)); if ((v < .64f) != (was < .64f)) { ++turns; longest = hlsl::max(longest, since); since = 0; } since += .1f; was = v; } std::printf("one place in an hour: %d changes between sun and shade, longest spell %.0f s\n", turns, longest); }
  int on = 0, changes = 0; for (int k = 0; k < 400; ++k) { float was = hlsl::room(0, k / 400.f); on += was > .5f; for (int s = 1; s < 600; ++s) { const float v = hlsl::room(float(s), k / 400.f); changes += (v > .5f) != (was > .5f); was = v; } } std::printf("rooms: %d of 400 lit, %d changes in ten minutes\n", on, changes);
  int faulty = 0; for (int k = 0; k < 4000; ++k) { float low = 1; for (int s = 0; s < 600; ++s) low = hlsl::min(low, hlsl::sign(s * .05f, k / 4000.f + .00007f)); faulty += low < .9f; } std::printf("signs: %d of 4000 flicker\n", faulty);
  picture(out + "/gusts.pgm", 600, 300, [&](int x, int y) { const float3 foot = F3(eye.x + x * 10 - 3000, eye.y, 0), top = F3(0, 0, 850); return hlsl::length(hlsl::wind(y * .1f, clear, F4(foot.x, foot.y, 0, 1e6f), foot, foot + top, top, 850, 16, 0, 1e6f)) / 16; });
  picture(out + "/puff.pgm", 600, 200, [&](int x, int y) { return hlsl::puff(x / 200 * 2.f, F2(x % 200 / 200.f, y / 200.f), x / 200 * 1.7f, 1); });
  return wrong;
}
