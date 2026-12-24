// Reads a trace written by trace.mjs from standard input, runs the same lesson in C++ and compares.
// parity <data folder> [--strict]
// Prints one line of key=value pairs. With --strict, exits 1 unless every step is bit-identical.
#include <array>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <map>
#include <string>
#include <vector>

#include "citydrive/Lessons.h"
#include "drivers.h"

using namespace citydrive;

namespace citydrive {
struct SimInspector {
  static int robotLane(const Sim& s) { return s.robotLane_; }
  static double waitGreen(const Sim& s) { return s.waitGreen_; }
  static std::size_t staged(const Sim& s) { return s.staged_.size(); }
};
}  // namespace citydrive

namespace {

struct Hash {
  uint32_t h = 0x811c9dc5u;
  Hash& add(double x) {
    x += 0.0;
    uint32_t w[2];
    std::memcpy(w, &x, 8);
    for (uint32_t q : w) { h = (h ^ q) * 16777619u; h ^= h >> 13; }
    return *this;
  }
};

uint32_t digest(const City& c) {
  Hash d;
  for (const Signal& g : c.signals()) d.add(g.x).add(g.y).add(g.axis).add(g.cluster);
  for (const auto* list : {&c.edges(), &c.tramEdges()})
    for (const Edge& e : *list) {
      d.add(e.len).add(static_cast<double>(e.from)).add(static_cast<double>(e.to)).add(e.lanes).add(e.width).add(e.shift).add(e.limitKmh).add(e.hd[0]);
      for (const auto& q : e.signals) d.add(q.s).add(q.signal);
      for (const auto& q : e.yields) d.add(q.s).add(q.stop);
      for (const auto& q : e.crossings) d.add(q.s).add(q.crossing);
      for (const auto& q : e.stops) d.add(q.s);
      for (const Edge* n : e.next) { d.add(n->index); if (!e.tram) d.add(City::laneShift(e, *n)); }
    }
  return d.h;
}

struct Row { double x, y, h, v; uint32_t player, cars, street; uint16_t nCars, nPeds; };
static_assert(sizeof(Row) == 48, "row layout must match trace.mjs");

Row row(const Sim& sim) {
  const Player& P = sim.player();
  Hash p, c, s;
  p.add(P.x).add(P.y).add(P.h).add(P.v).add(P.wheel).add(P.steer).add(P.throttle).add(P.brake).add(P.indicator).add(P.s).add(P.lat).add(P.edge->index).add(P.dist)
      .add(P.offRoad).add(P.calm).add(P.signal.valid ? P.signal.dist : -1).add(sim.routeIndex()).add(SimInspector::robotLane(sim))
      .add(static_cast<double>(sim.log().size())).add(sim.lead() ? sim.leadGap() : -1).add(SimInspector::waitGreen(sim));
  for (const PathSample& q : P.samples) p.add(q.x).add(q.y);
  for (const ActorPtr& a : sim.cars())
    c.add(a->id).add(static_cast<int>(a->kind)).add(a->x).add(a->y).add(a->h).add(a->v).add(a->s).add(a->off).add(a->lane).add(a->edge->index).add(a->acc)
        .add(a->indicator).add(a->braking).add(a->stopFor).add(a->ghost).add(a->wait).add(a->tick).add(static_cast<double>(a->samples.size()))
        .add(static_cast<double>(a->trail.size())).add(a->colour).add(a->aggression);
  for (const PedPtr& q : sim.pedestrians()) s.add(q->id).add(q->x).add(q->y).add(q->h).add(q->u).add(static_cast<int>(q->state)).add(q->waitFor);
  for (const ActorPtr& o : sim.obstacles()) s.add(o->id).add(o->x).add(o->y).add(o->h);
  s.add(static_cast<double>(sim.parked().size())).add(static_cast<double>(SimInspector::staged(sim)));
  for (const ActorPtr& o : sim.parked()) if (o->doorOpenedAt != 0) s.add(o->id);
  return {P.x, P.y, P.h, P.v, p.h, c.h, s.h, static_cast<uint16_t>(sim.cars().size()), static_cast<uint16_t>(sim.pedestrians().size())};
}

int die(const std::string& why) { std::fprintf(stderr, "parity: %s\n", why.c_str()); return 2; }

}  // namespace

int main(int argc, char** argv) {
  if (argc < 2) return die("usage: parity <data folder> [--strict] < trace");
  const bool strict = argc > 2 && std::strcmp(argv[2], "--strict") == 0;
  char city[32], lesson[16], driver[16];
  int lv = 0, steps = 0, logs = 0, doneJs = 0, max = 0;
  unsigned seed = 0, digestJs = 0;
  double usJs = 0;
  if (std::scanf("CITYDRIVE-TRACE-1 %31s %15s %d %u %15s %d %d %u %d %d %lf", city, lesson, &lv, &seed, driver, &steps, &logs, &digestJs, &doneJs, &max, &usJs) != 11) return die("bad trace header");
  std::getchar();
  std::vector<Row> js(static_cast<std::size_t>(steps));
  if (std::fread(js.data(), sizeof(Row), js.size(), stdin) != js.size()) return die("trace cut short");

  std::ifstream f(std::string(argv[1]) + "/" + city + ".json", std::ios::binary);
  const std::string text((std::istreambuf_iterator<char>(f)), {});
  City town;
  std::string error;
  if (!town.load(text, error)) return die(error);
  const Lesson* L = findLesson(lesson);
  if (!L) return die("unknown lesson");
  SimOptions o = L->options(lv, seed);
  TestDriver hand(driver, seed);
  o.autoDrive = hand.isAuto();
  Sim sim(town, o);
  if (!sim.ok() || !sim.route()) return die("could not start");

  int firstPlayer = -1, firstCars = -1, firstStreet = -1, n = 0;
  double worst = 0, worstV = 0;
  for (; n < max && !sim.done(); ++n) {
    if (!hand.act(sim)) return die("unknown driver");
    sim.step();
    if (n >= steps) continue;
    const Row a = row(sim), &b = js[static_cast<std::size_t>(n)];
    if (firstPlayer < 0 && a.player != b.player) firstPlayer = n;
    if (firstCars < 0 && (a.cars != b.cars || a.nCars != b.nCars)) firstCars = n;
    if (firstStreet < 0 && (a.street != b.street || a.nPeds != b.nPeds)) firstStreet = n;
    worst = dm::mx(worst, dm::hypot(a.x - b.x, a.y - b.y));
    worstV = dm::mx(worstV, dm::abs(a.v - b.v));
  }

  // event logs
  std::map<std::string, std::array<int, 2>> count;
  int sameEvents = 0;
  bool logSame = static_cast<int>(sim.log().size()) == logs;
  for (int i = 0; i < logs; ++i) {
    double t, x, y;
    int v, over, lim, note;
    char kind[16], code[16], d[16];
    if (std::scanf("%lf %15s %15s %lf %lf %d %d %d %15s %d", &t, kind, code, &x, &y, &v, &over, &lim, d, &note) != 10) return die("bad log line");
    ++count[std::string(kind) + ":" + code][0];
    if (static_cast<std::size_t>(i) >= sim.log().size()) { logSame = false; continue; }
    const Event& e = sim.log()[static_cast<std::size_t>(i)];
    const char* hit = e.hit == Hit::None ? "-" : e.hit == Hit::Wall ? "wall" : e.hit == Hit::Pedestrian ? "ped" : name(e.other);
    const bool same = e.t == t && !std::strcmp(name(e.kind), kind) && !std::strcmp(name(e.code), code) && e.x == x && e.y == y && e.speedKmh == v && e.overKmh == over && e.limitKmh == lim && !std::strcmp(hit, d) && e.note == note;
    if (same && sameEvents == i) ++sameEvents;
    logSame = logSame && same;
  }
  for (const Event& e : sim.log()) ++count[std::string(name(e.kind)) + ":" + name(e.code)][1];
  const bool cityOk = digest(town) == digestJs, exact = cityOk && firstPlayer < 0 && firstCars < 0 && firstStreet < 0 && n == steps && logSame;
  std::printf("lesson=%s level=%d seed=%u driver=%s exact=%d city=%d steps=%d/%d done=%d/%d firstPlayer=%d firstCars=%d firstStreet=%d maxPos=%.3g maxV=%.3g log=%d/%d usJs=%.2f events=", lesson, lv, seed, driver, exact, cityOk,
              steps, n, doneJs, sim.done(), firstPlayer, firstCars, firstStreet, worst, worstV, sameEvents, logs, usJs);
  for (const auto& [k, c] : count) std::printf("%s:%d/%d,", k.c_str(), c[0], c[1]);
  std::printf("\n");
  return strict && !exact ? 1 : 0;
}
