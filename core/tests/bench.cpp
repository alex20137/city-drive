// How long one step takes: bench <data folder> [lesson]
// Wall time is what a frame feels. Where the system can report it, the worst processor time is printed too:
// on a busy machine the worst wall time is mostly the system giving the processor to something else.
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

#include "citydrive/Lessons.h"

using namespace citydrive;

namespace {
double cpuMicros() {
#if defined(CLOCK_THREAD_CPUTIME_ID)
  timespec t;
  clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t);
  return static_cast<double>(t.tv_sec) * 1e6 + static_cast<double>(t.tv_nsec) / 1e3;
#else
  return 0;
#endif
}
}  // namespace

int main(int argc, char** argv) {
  if (argc < 2) return 2;
  int n = 0;
  const Lesson* all = lessons(n);
  using Clock = std::chrono::steady_clock;
  for (const char* cityName : {"bucuresti", "milano"}) {
    std::ifstream f(std::string(argv[1]) + "/" + cityName + ".json", std::ios::binary);
    const std::string text((std::istreambuf_iterator<char>(f)), {});
    City city;
    std::string error;
    const auto t0 = Clock::now();
    if (!city.load(text, error)) { std::fprintf(stderr, "%s\n", error.c_str()); return 1; }
    std::printf("%s: load %.1f ms\n", cityName, std::chrono::duration<double, std::milli>(Clock::now() - t0).count());
    double route = 0;
    for (int i = 0; i < n; ++i) {
      if (std::strcmp(all[i].city, cityName)) continue;
      const auto e = city.locate(all[i].startX, all[i].startY, all[i].startHeadingDeg * dm::kPi / 180).edge;
      City::Route r;
      const auto a = Clock::now();
      city.route(e, all[i].destX, all[i].destY, r);
      route = std::max(route, std::chrono::duration<double, std::micro>(Clock::now() - a).count());
    }
    std::printf("  slowest route search %.0f us (when starting, and after a wrong turn)\n", route);
    for (int lv = 1; lv <= kLevels; ++lv) {
      std::vector<double> us;
      double worstCpu = 0;
      for (int i = 0; i < n; ++i) {
        if (std::strcmp(all[i].city, cityName) || (argc > 2 && std::strcmp(argv[2], all[i].id))) continue;
        SimOptions o = all[i].options(lv, 11);
        o.autoDrive = true;
        Sim sim(city, o);
        for (int k = 0; k < 60 * 120 && !sim.done(); ++k) {
          const double c = cpuMicros();
          const auto a = Clock::now();
          sim.step();
          us.push_back(std::chrono::duration<double, std::micro>(Clock::now() - a).count());
          worstCpu = std::max(worstCpu, cpuMicros() - c);
        }
      }
      if (us.empty()) continue;
      double sum = 0;
      for (double u : us) sum += u;
      std::sort(us.begin(), us.end());
      std::printf("  level %d: %6zu steps, mean %6.2f us, median %6.2f, 99%% %6.2f, worst %7.2f (processor time %.2f)\n", lv, us.size(), sum / static_cast<double>(us.size()), us[us.size() / 2], us[us.size() * 99 / 100], us.back(), worstCpu);
    }
  }
}
