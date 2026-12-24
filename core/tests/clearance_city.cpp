// clearance_city <folder with .city and .tiles> <city> find | drive <minutes> <careful|empty|sloppy|lesson> [seeds]
// Mirror distance on real streets: tips per 10 km, the tightest moments, the time it costs. Needs zlib; not part of ctest.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <fstream>
#include <iterator>
#include <map>
#include <memory>
#include <string>

#include <zlib.h>

#include "citydrive/CityFile.h"
#include "citydrive/Clearance.h"
#include "citystream/Stream.h"

using namespace citydrive;

namespace {
bool unpackCity(const uint8_t* p, std::size_t n, uint8_t* q, std::size_t r) { uLongf g = r; return uncompress(q, &g, p, n) == Z_OK && g == r; }
bool unpackTile(const uint8_t* p, uint32_t n, uint8_t* q, uint32_t r) { uLongf g = r; return uncompress(q, &g, p, n) == Z_OK && g == r; }

// What the game does with the loaded tiles: trees, lamps and sign posts round the car.
struct Posts {
  citystream::CityFile file;
  citystream::Key at{1 << 20, 0};
  std::vector<RoadPost> last;
  std::size_t count = 0;
  void follow(double x, double y, Clearance& c) {
    const citystream::Key k{static_cast<int>(std::floor(x / citystream::kTile)), static_cast<int>(std::floor(y / citystream::kTile))};
    if (k == at) return;
    at = k;
    std::vector<RoadPost> all;
    for (int i = -1; i < 2; ++i) for (int j = -1; j < 2; ++j) {
      citystream::RawTile t;
      const citystream::Key q{k.x + i, k.y + j};
      if (!file.has(citystream::Part::Tile, q) || !file.read(q, t)) continue;
      const citystream::Vec2 m = citystream::centreOf(q);
      for (const auto& e : t.trees) if (const double r = postRadius(e.kind); r > 0) all.push_back({m.x + e.x * .01, m.y + e.y * .01, r, 0});
      for (const auto& e : t.signs) if (e.kind == 0) all.push_back({m.x + e.x * .01, m.y + e.y * .01, 0.03, 0});
    }
    count = all.size();
    last = all;
    c.setPosts(std::move(all));
  }
};

std::size_t parkedOn(const Sim& sim, const Edge& e) { return static_cast<std::size_t>(std::count_if(sim.parked().begin(), sim.parked().end(), [&](const ActorPtr& p) { return p->edge == &e; })); }
}  // namespace

int main(int argc, char** argv) {
  if (argc < 4) return 2;
  const std::string base = std::string(argv[1]) + "/" + argv[2];
  std::string text, error;
  { std::ifstream in(base + ".city", std::ios::binary); text.assign(std::istreambuf_iterator<char>(in), {}); }
  file::CityFile packed;
  City city;
  if (!file::read(text, unpackCity, packed, true, error) || !city.load(packed, error)) { std::printf("%s\n", error.c_str()); return 1; }
  std::map<long long, uint16_t> said;
  for (const auto& r : packed.net.roads) said[r.id] = r.said;
  text = std::string();
  const bool find = !std::strcmp(argv[3], "find");
  if (find) {  // narrow streets with cars on one or both sides, long enough to practise in
    struct Hit { double score; std::string name; const Edge* e; double free; int parked; double metres; };
    std::map<std::string, Hit> best;
    for (const Edge& e : city.edges()) {
      const Way& w = *e.way;
      if (!e.reachable || e.blind || w.name.empty() || w.cls > 1 || e.len < 70 || e.dir < 0) continue;
      const int r = w.parkRight, l = w.parkLeft;
      if (!(r || l) || r > 1 || l > 1) continue;
      const double open = e.width - (r ? 1.15 + .875 + .1 : 0) - (l ? 1.15 + .875 + .1 : 0);
      const double score = e.len / 100 + (r && l ? 1 : 0) - std::fabs(open - 3.3) * 2 + (e.oneWay ? .5 : 0) - std::hypot(e.at(e.len / 2).x, e.at(e.len / 2).y) / 2500;
      if (open < 2.7 || open > 4.2) continue;
      const auto it = best.find(w.name);
      if (it == best.end() || it->second.score < score) best[w.name] = {score, w.name, &e, open, (r ? 1 : 0) + (l ? 2 : 0), e.len};
    }
    std::vector<Hit> all;
    for (auto& [n, h] : best) all.push_back(h);
    std::sort(all.begin(), all.end(), [](const Hit& a, const Hit& b) { return a.score > b.score; });
    const auto who = [&](file::SaidAt what, const Hit& h) { static const char* const w[] = {"invented", "inferred", "mapped", "surveyed"}; return w[file::said(said[h.e->way->id], what)]; };
    std::printf("%zu narrow streets with parked cars\n", all.size());
    for (std::size_t i = 0; i < all.size() && i < 25; ++i) {
      const Hit& h = all[i];
      const Pose p = h.e->at(8), q = h.e->at(h.e->len - 6);
      std::printf("%-34s free %.2f of %.2f m, parked %s, %s, edge %3.0f m, limit %.0f, start %.0f %.0f %.0f deg, end %.0f %.0f, way %lld, parking %s, width %s\n", h.name.c_str(), h.free, h.e->width, h.parked == 3 ? "both" : h.parked == 1 ? "right" : "left",
                  h.e->oneWay ? "one-way" : "two-way", h.metres, h.e->limitKmh, p.x, p.y, std::fmod(p.h * 180 / dm::kPi + 360, 360), q.x, q.y, static_cast<long long>(h.e->way->id), who(file::SaidParking, h), who(file::SaidWidth, h));
    }
    return 0;
  }
  const double minutes = argc > 4 ? std::atof(argv[4]) : 10;
  const std::string how = argc > 5 ? argv[5] : "careful";
  const int seeds = argc > 6 ? std::atoi(argv[6]) : 4;
  Posts posts;
  if (!posts.file.open((base + ".tiles").c_str(), unpackTile, error)) { std::printf("%s\n", error.c_str()); return 1; }

  double metres = 0, seconds = 0, tightS = 0, cost = 0, worstCost = 0, base0 = 0;
  long steps = 0;
  std::vector<float> all;
  int advice = 0, law = 0;
  // "10:470.6,2:121.3" as the last argument: what stood round the car at that time of that run, as rows for a picture from above
  const std::string shots = std::string(argc > 7 ? argv[7] : "") + ",";
  std::size_t mostNear = 0;
  std::map<std::string, int> kinds;
  struct Moment { Tight w; int run; std::string log; };
  std::vector<Moment> worst;
  std::vector<Tip> tips;
  int lessonCount = 0;
  const Lesson* L = clearanceLessons(lessonCount);
  const int runs = how == "lesson" ? lessonCount : seeds;
  Rng pick(4242);
  for (int k = 0; k < runs; ++k) {
    SimOptions o;
    if (how == "lesson") { if (std::strcmp(L[k].city, argv[2])) continue; o = L[k].options(L[k].recommendedLevel, 7); }
    else {
      const auto any = [&]() { for (;;) { const Edge& e = city.edges()[static_cast<std::size_t>(pick.next() * static_cast<double>(city.edges().size()))]; if (e.reachable && !e.blind && e.len > 40 && std::hypot(e.pts[0].x, e.pts[0].y) < 5000) return &e; } };
      const Edge *a = any(), *b = any();
      const Pose p = a->at(15), q = b->at(b->len / 2, b->laneOff(0));
      o.start = {p.x, p.y}; o.startHeadingDeg = p.h * 180 / dm::kPi; o.dest = {q.x, q.y}; o.hasDest = true; o.seed = static_cast<uint32_t>(11 + k); o.level = how == "empty" ? 1 : 3;
    }
    o.autoDrive = false; o.coach = true;
    Sim sim(city, o);
    if (!sim.ok() || !sim.route()) { std::printf("no route\n"); continue; }
    if (how == "lesson") { std::string last; for (const Edge* e : *sim.route()) if (e->way->name != last) { last = e->way->name; std::printf("%s [%d%d %.1f] > ", last.c_str(), e->way->parkLeft, e->way->parkRight, e->width); } std::printf("\n"); }
    Clearance c(city);
    std::size_t near = 0;
    while (sim.time() < minutes * 60 && !sim.done()) {
      sim.autopilot();
      if (how == "sloppy") {  // hugs the right and drives a quarter faster
        const Player& P = sim.player();
        Controls q{P.steer + (P.edge && std::fabs(P.lat - P.edge->laneOff(sim.lane())) < .75 ? .035 : 0), P.throttle, P.brake, false};
        if (q.brake < .05 && P.v > 3 && P.edge && P.v * 3.6 < P.edge->limitKmh * 1.2) q.throttle = std::fmax(q.throttle, .35);
        sim.setControls(q);
      }
      const auto t0 = std::chrono::steady_clock::now();
      sim.step();
      const auto t1 = std::chrono::steady_clock::now();
      posts.follow(sim.player().x, sim.player().y, c);
      const auto now = [] { timespec q; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &q); return static_cast<double>(q.tv_sec) * 1e3 + static_cast<double>(q.tv_nsec) * 1e-6; };  // of this thread, so that other programs do not count
      const double t2 = now();
      c.step(sim);
      const double ms = now() - t2;
      all.push_back(static_cast<float>(ms)); cost += ms; worstCost = std::fmax(worstCost, ms); ++steps;
      base0 += std::chrono::duration<double, std::milli>(t1 - t0).count();
      char stamp[32];
      std::snprintf(stamp, sizeof stamp, "%d:%.1f,", k, sim.time());
      if (shots.size() > 1 && std::fmod(sim.time() * 60 + .5, 6) < 1 && ("," + shots).find("," + std::string(stamp)) != std::string::npos) {
        const Player& P = sim.player();
        std::printf("SHOT %s %.3f %.3f %.4f %.2f %.2f\n", stamp, P.x, P.y, P.h, c.left().metres, c.right().metres);
        const auto close = [&](double x, double y) { return std::fabs(x - P.x) < 14 && std::fabs(y - P.y) < 14; };
        const auto box = [&](const char* what, const std::vector<ActorPtr>& v) { for (const ActorPtr& o : v) if (close(o->x, o->y)) std::printf("BOX %s %.3f %.3f %.4f %.2f %.2f\n", what, o->x, o->y, o->h, o->length, o->width); };
        box("parked", sim.parked()); box("moving", sim.cars()); box("standing", sim.obstacles());
        for (const RoadPost& q : posts.last) if (close(q.x, q.y)) std::printf("POST %.3f %.3f %.3f\n", q.x, q.y, q.radius);
        for (const Building& b : city.buildings()) if (std::any_of(b.outline.begin(), b.outline.end(), [&](const Vec2& q) { return std::fabs(q.x - P.x) < 40 && std::fabs(q.y - P.y) < 40; })) { std::printf("HOUSE"); for (const Vec2& q : b.outline) std::printf(" %.2f %.2f", q.x, q.y); std::printf("\n"); }
        for (const Edge* e : city.edgesNear(P.x, P.y)) { std::printf("ROAD %.2f", e->width); for (const Vec2& q : e->pts) std::printf(" %.2f %.2f", q.x, q.y); std::printf("\n"); }
      }
      near = std::max(near, parkedOn(sim, *sim.player().edge));
    }
    mostNear = std::max(mostNear, near);
    const ClearanceReport r = c.report();
    metres += r.metres; seconds += r.seconds; tightS += r.tightSeconds; advice += r.advice; law += r.law;
    if (how == "lesson") std::printf("%s %s: %s after %.0f s, %.0f m, %d tips, %s\n", L[k].id, L[k].title, sim.done() ? "arrived" : "NOT ARRIVED", sim.time(), r.metres, r.advice, r.text().c_str());
    for (const Tight& w : r.worst) {  // what the simulation itself has to say about that moment
      std::string log;
      for (const Event& e : sim.log()) if (std::fabs(e.t - w.t) < 2.5 && e.code != Code::Note) log += std::string(" ") + name(e.code);
      worst.push_back({w, k, log});
    }
    for (const Tip& t : c.tips()) { tips.push_back(t); ++kinds[name(t.kind)]; }
  }
  std::printf("%s, %s: %.1f km, %.0f s at more than 10 km/h, %d advice, %d law = %.1f tips per 10 km, too tight %.2f %% of the time\n", argv[2], how.c_str(), metres / 1000, seconds, advice, law, (advice + law) / metres * 10000, seconds > 0 ? tightS / seconds * 100 : 0);
  std::sort(all.begin(), all.end());
  std::printf("cost %.4f ms per step on average, 999 of 1000 under %.4f, worst %.3f; the simulation itself %.3f. Most parked cars on one street %zu, posts loaded %zu\n", cost / static_cast<double>(steps), static_cast<double>(all[all.size() * 999 / 1000]), worstCost, base0 / static_cast<double>(steps), mostNear, posts.count);
  for (const auto& [n, i] : kinds) std::printf("  %s %d", n.c_str(), i);
  std::printf("\n");
  std::sort(worst.begin(), worst.end(), [](const Moment& a, const Moment& b) { return a.w.metres - a.w.least < b.w.metres - b.w.least; });
  for (std::size_t i = 0; i < worst.size() && i < 10; ++i) {
    const Tight& w = worst[i].w;
    const City::Located l = city.locate(w.x, w.y, w.heading);
    std::printf("  %-14s %-5s %4.0f cm (least %3.0f) at %2.0f km/h  (%.0f, %.0f) %s, width %.1f, lane %.2f, lat %.2f of %.2f%s, passing by %.0f km/h, run %d t %.1f, log:%s\n", name(w.kind), w.side > 0 ? "right" : "left", w.metres * 100, w.least * 100, w.kmh, w.x, w.y,
                l.edge ? l.edge->way->name.c_str() : "?", l.edge ? l.edge->width : 0, l.edge ? l.edge->laneWidth : 0, l.p.lat, l.edge ? l.edge->laneOff(0) : 0, l.edge && l.edge->oneWay ? ", one-way" : "", w.closing, worst[i].run, w.t, worst[i].log.c_str());
  }
  for (const Tip& t : tips) {
    const City::Located l = city.locate(t.x, t.y, t.heading);
    std::printf("  tip %3.0f km/h (by %3.0f): %-62s (%.0f, %.0f) width %.1f lat %.2f lane %.2f\n", t.kmh, t.closing, t.text.c_str(), t.x, t.y, l.edge ? l.edge->width : 0, l.p.lat, l.edge ? l.edge->laneOff(0) : 0);
  }
  return 0;
}
