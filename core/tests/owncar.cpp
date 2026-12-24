// The car with a real body in the real streets: owncar <data folder>. The careful robot drives every lesson, with and without it.
#include <chrono>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>

#include "citydrive/Lessons.h"
using namespace citydrive;

int main(int argc, char** argv) {
  if (argc < 2) return 2;
  int n = 0, arrived[2] = {0, 0}, bad[2] = {0, 0}, drives = 0, wrong = 0;
  double us[2] = {0, 0}, steps[2] = {0, 0};
  const Lesson* all = lessons(n);
  for (const char* name : {"bucuresti", "milano"}) {
    std::ifstream f(std::string(argv[1]) + "/" + name + ".json", std::ios::binary);
    const std::string text((std::istreambuf_iterator<char>(f)), {});
    City city; std::string error;
    if (!city.load(text, error)) { std::fprintf(stderr, "%s\n", error.c_str()); return 1; }
    for (int i = 0; i < n; ++i) {
      if (std::strcmp(all[i].city, name)) continue;
      ++drives;
      for (int body = 0; body < 2; ++body) {
        SimOptions o = all[i].options(3, 11);
        o.autoDrive = true; o.physics = body == 1;
        Sim sim(city, o), twin(city, o);
        const auto t0 = std::chrono::steady_clock::now();
        int k = 0;
        for (; k < 60 * 240 && !sim.done(); ++k) sim.step();
        us[body] += std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t0).count(); steps[body] += k;
        arrived[body] += sim.done(); bad[body] += sim.badCount();
        if (body) {
          for (int j = 0; j < k; ++j) twin.step();
          if (twin.player().x != sim.player().x || twin.player().v != sim.player().v || twin.rngState() != sim.rngState()) ++wrong;
          std::printf("%s %s: %s after %d s, %d mistakes, flat tyres %d\n", name, all[i].id, sim.done() ? "arrived" : "NOT there", k / 60, sim.badCount(), sim.vehicle()->w[0].flat + sim.vehicle()->w[1].flat + sim.vehicle()->w[2].flat + sim.vehicle()->w[3].flat);
          for (const Event& e : sim.log()) if (e.kind == EventKind::Law) std::printf("    %.0f s code %d at %d km/h\n", e.t, static_cast<int>(e.code), e.speedKmh);
        }
      }
    }
  }
  // full throttle straight on: over kerbs and into whatever comes
  {
    std::ifstream f(std::string(argv[1]) + "/bucuresti.json", std::ios::binary);
    const std::string text((std::istreambuf_iterator<char>(f)), {});
    City city; std::string error;
    if (!city.load(text, error)) return 1;
    for (int i = 0; i < n; ++i) {
      if (std::strcmp(all[i].city, "bucuresti")) continue;
      SimOptions o = all[i].options(3, 11); o.physics = true;
      Sim sim(city, o); Controls c; c.throttle = 1;
      double top = 0, worst = 0; int flat = 0, k = 0;
      for (; k < 60 * 30; ++k) { sim.setControls(c); sim.step(); top = dm::mx(top, sim.player().v); worst = dm::mx(worst, sim.crash().deltaV); const Player& p = sim.player(); if (!(p.x == p.x && p.v == p.v && dm::abs(p.v) < 60)) { ++wrong; break; } }
      for (const Wheel& w : sim.vehicle()->w) flat += w.flat;
      std::printf("%s straight on: top %.0f km/h, hardest impact %.0f km/h, flat tyres %d, underbody %d, mistakes %d, now %.1f km/h\n", all[i].id, top * 3.6, worst * 3.6, flat, sim.vehicle()->scraped, sim.badCount(), sim.player().v * 3.6);
    }
  }
  std::printf("%d drives; arrived %d without, %d with the body; mistakes %d and %d; not repeatable: %d; whole step %.1f and %.1f us\n", drives, arrived[0], arrived[1], bad[0], bad[1], wrong, us[0] / steps[0], us[1] / steps[1]);
  return wrong || arrived[1] < arrived[0] ? 1 : 0;
}
