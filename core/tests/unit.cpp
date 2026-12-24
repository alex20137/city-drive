// Checks that do not need the prototype: unit <data folder>
// The last line is a digest of many whole runs. It must be the same for every compiler, optimisation level and processor.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <map>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include "citydrive/Json.h"
#include "citydrive/Lessons.h"
#include "drivers.h"

using namespace citydrive;

namespace {
int failures = 0;
void expect(bool ok, const char* what) {
  if (!ok) { ++failures; std::printf("FAILED: %s\n", what); }
}

struct Digest {
  uint64_t h = 1469598103934665603ull;
  void add(double x) { x += 0.0; uint64_t b; std::memcpy(&b, &x, 8); h = (h ^ b) * 1099511628211ull; h ^= h >> 29; }
};

uint64_t drive(const City& city, const Lesson& lesson, int level, uint32_t seed, int steps) {
  SimOptions o = lesson.options(level, seed);
  o.autoDrive = true;
  Sim sim(city, o);
  Digest d;
  for (int i = 0; i < steps && !sim.done(); ++i) {
    sim.step();
    d.add(sim.player().x); d.add(sim.player().y); d.add(sim.player().h);
    for (const auto& c : sim.cars()) { d.add(c->x); d.add(c->y); d.add(c->h); }
    for (const auto& p : sim.pedestrians()) d.add(p->u);
  }
  d.add(static_cast<double>(sim.log().size()));
  return d.h;
}

void json() {
  Json j;
  std::string e;
  expect(Json::parse(" {\"a\": [1, -2.5, 1e3, 0.1], \"b\": \"x\\u0219\\n\\ud83d\\ude97\", \"c\": null, \"d\": true}", j, e), "valid document");
  expect(j["a"][1].num() == -2.5 && j["a"][2].num() == 1000 && j["a"][3].num() == 0.1, "numbers");
  expect(j["b"].str() == "x\xC8\x99\n\xF0\x9F\x9A\x97", "string escapes");
  expect(j["missing"]["deeper"][7].isNull() && j["c"].isNull() && j["d"].truthy(), "missing values are null");
  expect(Json::parse("12345678901234567890.123456789e-5", j, e) && j.num() == 12345678901234567890.123456789e-5, "long numbers");
  for (const char* bad : {"", "{", "[1,", "[1 2]", "{\"a\" 1}", "\"abc", "tru", "1 2", "-", "1.", "[\"\\u12\"]", "{\"a\":1,}"}) expect(!Json::parse(bad, j, e) && !e.empty(), bad);
  expect(!Json::parse(std::string(5000, '['), j, e), "depth limit");
}

void maths() {
  expect(dm::sin(0) == 0 && dm::cos(0) == 1 && dm::atan2(0, -1) == dm::kPi && dm::hypot(3, 4) == 5 && dm::pow4(3) == 81, "exact values");
  expect(dm::round(2.5) == 3 && dm::round(-2.5) == -2 && dm::round(0.49999999999999994) == 0, "rounding");
  double worst = 0;
  for (double x = -40; x < 40; x += 0.00731) {
    worst = dm::mx(worst, dm::abs(dm::sin(x) - std::sin(x)));
    worst = dm::mx(worst, dm::abs(dm::cos(x) - std::cos(x)));
    worst = dm::mx(worst, dm::abs(dm::atan2(x, 7 - x) - std::atan2(x, 7 - x)));
    worst = dm::mx(worst, dm::abs(dm::tan(x / 60) - std::tan(x / 60)));
    expect(dm::wrap(x) >= -dm::kPi && dm::wrap(x) < dm::kPi, "wrap range");
  }
  expect(worst < 1e-15, "close to the platform library");
}

void controls(const City& city) {
  const Lesson& b1 = *findLesson("b1");
  Sim sim(city, b1.options(1, 7));
  expect(sim.ok() && sim.route() && sim.route()->size() > 3, "a route is found");
  for (int i = 0; i < 120; ++i) sim.step();
  expect(sim.player().v == 0, "the car waits until the accelerator is pressed");
  sim.setControls({0, 1, 0, false});
  for (int i = 0; i < 180; ++i) sim.step();
  expect(sim.player().v > 5, "throttle");
  expect(!sim.setReverse(true), "no reverse gear while moving");
  sim.setIndicator(-1);
  sim.setControls({0, 0, 1, true});
  for (int i = 0; i < 240; ++i) sim.step();
  expect(sim.player().v == 0 && sim.player().indicator == -1, "brake to a stop, indicator stays on");
  bool horn = false;
  for (const Event& e : sim.log()) horn |= e.code == Code::Horn;
  expect(horn, "horn with no danger is logged");
  expect(sim.setReverse(true), "reverse once still");
  sim.setControls({0, 0.5, 0, false});
  const double y = sim.player().y;
  for (int i = 0; i < 60; ++i) sim.step();
  expect(sim.player().v < 0 && sim.player().y < y, "reversing");
  const double t = sim.time();
  int n = 0;
  for (int i = 0; i < 144; ++i) n += sim.advance(1.0 / 144);
  expect(n >= 59 && n <= 60 && dm::abs(sim.time() - t - n * kStep) < 1e-9, "frame times turn into whole steps");
  expect(sim.advance(5) <= 6, "a long hitch does not run away");

  SimOptions far;
  far.start = {5000, 5000};
  Sim lost(city, far);
  lost.step();
  expect(!lost.ok(), "no road at the start is reported");
}

// The right-turn channel from Piata Romana into Bulevardul Magheru (way 119238384 into 44499684). Staying left of the dashed line
// leads into the oncoming half of the boulevard, and the learner must hear about it.
void rightTurnChannel(const City& city) {
  const Vec2 left[] = {{-62, 16.3}, {-43, 5}, {-38.8, -6.4}, {-21.8, -54.7}, {-5, -102}};
  for (const bool wrongSide : {false, true}) {
    Sim sim(city, findLesson("b7")->options(1, 1));
    int events = 0, next = 0;
    if (wrongSide) sim.setPose(-75.7, 27, -0.6);
    for (int i = 0; i < 60 * 40; ++i) {
      sim.autopilot();
      const Player& P = sim.player();
      if (wrongSide && next < 5) {
        const double e = dm::wrap(dm::atan2(left[next].y - P.y, left[next].x - P.x) - P.h);
        sim.setControls({dm::clamp(-2 * e, -1, 1), P.v < 6 ? 0.5 : 0, 0, false});
        if (dm::hypot(left[next].x - P.x, left[next].y - P.y) < 5) ++next;
      }
      sim.step();
    }
    for (const Event& e : sim.log()) events += e.kind == EventKind::Law && e.code == Code::Wrong;
    expect(wrongSide ? events > 0 : events == 0, wrongSide ? "left of the dashes in the right-turn channel is the wrong side" : "the channel itself is not the wrong side");
  }
}

// Just past the dashes, still short of the oncoming lanes: the learner should hear about it here, not only once traffic is coming at them.
void justPastTheDashes(const City& city) {
  const Edge* road = nullptr;
  for (const Edge& e : city.edges())
    if (e.oncomingLeft) road = &e;
  expect(road != nullptr, "the road after the right-turn channel is marked");
  if (!road) return;
  for (const double off : {-6.5, -3.4}) {
    Sim sim(city, findLesson("b7")->options(1, 1));
    const Pose p = road->at(10, off);
    sim.setPose(p.x, p.y, p.h);
    int events = 0;
    for (int i = 0; i < 60 * 5; ++i) {
      sim.setControls({0, 0.5, 0, false});
      sim.step();
    }
    for (const Event& e : sim.log()) events += e.kind == EventKind::Law && e.code == Code::Wrong;
    expect(off < -5 ? events > 0 : events == 0, off < -5 ? "one lane left of the dashes is the wrong side" : "the left lane inside the dashes is fine");
  }
}

// Makes each mistake on purpose, and once the right way, to see that the coach speaks up only for the mistake.
void coachSpeaks(const City& city) {
  const auto options = [] { SimOptions o = findLesson("b1")->options(1, 1); o.coach = true; return o; };
  const auto count = [](const Sim& sim, Code c) { int n = 0; for (const Event& e : sim.log()) n += e.code == c; return n; };
  const Edge* wide = nullptr;  // a long road with several lanes
  for (const Edge& e : city.edges())
    if (e.lanes >= 3 && e.len > 80 && (!wide || e.len > wide->len)) wide = &e;
  expect(wide != nullptr, "there is a wide road to practise on");
  if (!wide) return;
  // Slides along the road at 9 m/s, sideways as told.
  const auto slide = [&](Sim& sim, double seconds, auto&& off) {
    for (double t = 0; t < seconds; t += kStep) {
      const Pose p = wide->at(dm::mn(4 + 9 * t, wide->len - 2), off(t));
      sim.setPose(p.x, p.y, p.h);
      sim.setControls({0, sim.player().v < 9 ? 1.0 : 0.0, 0, false});
      sim.step();
    }
  };
  for (const bool signalled : {false, true}) {
    Sim sim(city, options());
    if (signalled) sim.setIndicator(-1);
    slide(sim, 8, [&](double t) { return wide->laneOff(0) + (wide->laneOff(1) - wide->laneOff(0)) * dm::clamp((t - 3.5) / 2, 0, 1); });
    expect((count(sim, Code::LaneSignal) > 0) != signalled, signalled ? "a signalled lane change is fine" : "a lane change without a signal is noticed");
    expect(count(sim, Code::Between) == 0, "changing lane is not straddling");
  }
  {
    Sim sim(city, options());
    slide(sim, 9, [&](double) { return (wide->laneOff(0) + wide->laneOff(1)) / 2; });
    expect(count(sim, Code::Between) > 0, "driving between two lanes is noticed");
  }
  // Standing at a green light, and on a zebra.
  {
    const Signal& g = city.signals().front();
    const City::Located at = city.locate(g.x, g.y, g.h);
    Sim sim(city, options());
    if (at.edge) {
      const Pose p = at.edge->at(dm::mx(1, at.p.s - 6), 0);
      sim.setControls({0, 0.2, 0, false});
      sim.step();
      for (int i = 0; i < 60 * 100; ++i) { sim.setPose(p.x, p.y, p.h); sim.setControls({0, 0, 1, false}); sim.step(); }
      expect(count(sim, Code::Hesitate) > 0, "waiting at a green light is noticed");
    }
    for (const Crossing& c : city.crossings()) {
      const City::Located z = city.locate(c.x, c.y, c.h);
      if (!z.edge || dm::abs(z.p.lat) > 3) continue;
      Sim still(city, options());
      still.setControls({0, 0.2, 0, false});
      still.step();
      for (int i = 0; i < 60 * 8; ++i) { still.setPose(c.x, c.y, c.h); still.setControls({0, 0, 1, false}); still.step(); }
      expect(count(still, Code::Zebra) > 0, "standing on a zebra is noticed");
      break;
    }
  }
  // Dawdling, a forgotten indicator, braking at nothing: far from the next turn, on the way down the boulevard.
  {
    Sim sim(city, options());
    const Pose p = wide->at(8, wide->laneOff(0));
    const Place far = {"", "", "", -137, -133};
    sim.standAt(p.x, p.y, p.h);
    expect(sim.player().v == 0 && sim.setDestination(far.x, far.y), "the car can be put on a road and sent on from there");
    for (int i = 0; i < 60 * 3; ++i) { sim.setControls({0, 1, 0, false}); sim.step(); }
    expect(count(sim, Code::Harsh) == 0, "driving off is not harsh braking");
    const bool open = !sim.player().signal.valid || sim.player().signal.light == Light::Green || sim.player().signal.dist > 60;
    for (int i = 0; i < 40; ++i) { sim.setControls({0, 0, 1, false}); sim.step(); }
    expect(!open || sim.guide().dist < 25 || count(sim, Code::Harsh) > 0, "braking hard for nothing is noticed");
  }
  // Carrying on from place to place, also from the end of the map.
  int n = 0;
  const Place* where = places("bucuresti", n);
  expect(n >= 8 && places("nowhere", n) == nullptr, "there are places to choose from");
  places("bucuresti", n);
  for (int i = 0; i < n; ++i)
    for (const char* lesson : {"b1", "b2", "b3", "b4", "b5", "b6", "b7"}) {
      const Lesson* l = findLesson(lesson);
      SimOptions o = options();
      o.start = {l->destX, l->destY};
      const Edge* end = nullptr;
      for (const Edge* e : city.edgesNear(l->destX, l->destY))
        if (e->project(l->destX, l->destY).d < 5) end = e;
      if (!end) continue;
      const Projection j = end->project(l->destX, l->destY);
      o.startHeadingDeg = end->at(j.s).h * 180 / dm::kPi;
      Sim sim(city, o);
      const bool close = dm::hypot(where[i].x - l->destX, where[i].y - l->destY) < 60;
      expect(close || (sim.setDestination(where[i].x, where[i].y) && !sim.done() && sim.route()), "every place can be reached from the end of every lesson");
    }
}

// A busy square may clog for a while, but it must clear again, and no two vehicles may end up standing on one another.
void noKnots(const City& city) {
  int arrived = 0, piled = 0;
  for (const char* id : {"b2", "b6"})
    for (uint32_t seed = 1; seed <= 6; ++seed) {
      SimOptions o = findLesson(id)->options(3, seed);
      o.autoDrive = true;
      o.cars = 38;
      o.peds = 24;
      Sim sim(city, o);
      std::map<std::pair<int, int>, int> on;  // seconds that two vehicles have had their centres within a metre
      for (int i = 0; i < 60 * 180 && !sim.done(); ++i) {
        sim.step();
        if (i % 60) continue;
        const auto& cars = sim.cars();
        for (std::size_t a = 0; a < cars.size(); ++a)
          for (std::size_t b = a + 1; b < cars.size(); ++b)
            if (dm::hypot(cars[a]->x - cars[b]->x, cars[a]->y - cars[b]->y) < 1 && ++on[{cars[a]->id, cars[b]->id}] == 5) ++piled;
      }
      arrived += sim.done();
    }
  expect(arrived == 12, "every ride through the busy square arrives");
  expect(piled == 0, "no two vehicles stand on one another");
}

bool inPlainView(const City& city, const Player& P, double x, double y, double far) {
  const double dx = x - P.x, dy = y - P.y, d = dm::hypot(dx, dy);
  if (d > far || dx * dm::cos(P.h) + dy * dm::sin(P.h) < 0.3 * d) return false;
  const int n = static_cast<int>(d / 2);
  for (int i = 1; i < n; ++i)
    if (city.insideBuilding(P.x + dx * i / n, P.y + dy * i / n)) return false;
  return true;
}

// Is a point inside a vehicle? A long one bends along its way.
bool covers(const Actor& c, double x, double y) {
  const auto box = [&](const Pose& p, double half) {
    const double a = dm::cos(p.h), b = dm::sin(p.h), dx = x - p.x, dy = y - p.y;
    return dm::abs(dx * a + dy * b) < half && dm::abs(dx * b - dy * a) < c.width / 2;
  };
  if (c.trail.empty() || c.length < 8) return box({c.x, c.y, c.h}, c.length / 2);
  std::vector<Pose> parts;
  Sim::body(c, parts);
  for (const Pose& p : parts)
    if (box(p, 1.3)) return true;
  return false;
}

// Whole rides through full streets, watching everybody on foot at every step.
void people(const City& city, const std::vector<const char*>& ids) {
  struct Seen { double x, y, h, off; bool hit; };
  int hits = 0, spins = 0, jumps = 0, popped = 0, onRoad = 0, tooLate = 0, unfair = 0, touched = 0, blamed = 0, rides = 0, arrived = 0, crossed = 0;
  for (const char* id : ids)
    for (const int lv : {3, 5})
      for (const uint32_t seed : {1u, 2u}) {
        SimOptions o = findLesson(id)->options(lv, seed);
        o.autoDrive = true;
        o.cars = lv == 3 ? 38 : 60;
        o.peds = lv == 3 ? 24 : 36;
        Sim sim(city, o);
        const Player& P = sim.player();
        std::map<int, Seen> before;
        for (int i = 0; i < 60 * 180 && !sim.done(); ++i) {
          const Pose was = {P.x, P.y, P.h};
          sim.step();
          std::map<int, Seen> now;
          for (const PedPtr& ptr : sim.pedestrians()) {
            const Pedestrian& q = *ptr;
            const auto b = before.find(q.id);
            const bool known = b != before.end();
            Seen s = {q.x, q.y, q.h, i % 4 && known ? b->second.off : city.offRoad(q.x, q.y), known && b->second.hit};
            if (known) {
              spins += dm::abs(dm::wrap(q.h - b->second.h)) > 4.0 / 60;
              jumps += dm::hypot(q.x - b->second.x, q.y - b->second.y) > 0.06;
            } else if (i > 0) {
              popped += inPlainView(city, P, q.x, q.y, 60);
              onRoad += s.off < 0;
            }
            for (const ActorPtr& c : sim.cars())
              if (!s.hit && dm::abs(c->v) > 0.25 && dm::abs(c->x - q.x) < c->length && dm::abs(c->y - q.y) < c->length && covers(*c, q.x, q.y)) { s.hit = true; ++hits; }
            if (known && b->second.off >= 0 && s.off < 0) {  // this moment they step onto the road: could everybody still stop?
              ++crossed;
              for (const ActorPtr& c : sim.cars()) {
                const double a = dm::cos(c->h), e = dm::sin(c->h), dx = q.x - c->x, dy = q.y - c->y, gap = dx * a + dy * e - (c->kind == Kind::Tram ? 1.2 : c->length / 2);
                tooLate += c->v > 3 && gap > 0 && dm::abs(dx * e - dy * a) < c->width / 2 && gap < c->v * c->v / 16;
              }
              const double dx = q.x - P.x, dy = q.y - P.y, gap = dx * dm::cos(P.h) + dy * dm::sin(P.h) - 2;
              unfair += P.v > 3 && gap > 0 && dm::abs(dx * dm::sin(P.h) - dy * dm::cos(P.h)) < 2 && gap < P.v * 0.8 + P.v * P.v / 12;
            }
            now[q.id] = s;
          }
          for (const auto& [ped, s] : before)
            if (!now.count(ped)) popped += inPlainView(city, sim.player(), s.x, s.y, 60) && inPlainView(city, [&] { Player p; p.x = was.x; p.y = was.y; p.h = was.h; return p; }(), s.x, s.y, 60);
          before = std::move(now);
        }
        for (const Event& e : sim.log()) {
          touched += (e.code == Code::Crash || e.code == Code::RearEnded) && e.hit == Hit::Pedestrian;
          blamed += e.code == Code::Ped;
        }
        ++rides;
        arrived += sim.done();
      }
  std::printf("people: %d rides, %d steps onto the road, hit by traffic %d, touched by the learner %d, blamed %d, too late for a car %d, for the learner %d, spins %d, jumps %d, seen to come or go %d, begun on the road %d\n",
              rides, crossed, hits, touched, blamed, tooLate, unfair, spins, jumps, popped, onRoad);
  expect(arrived >= rides - 1, "full streets with people do not lock up");  // two lanes that overlap in the square in Milan can still knot one ride
  expect(crossed > 20 * rides, "people do cross the road");
  expect(hits == 0, "traffic runs into nobody");
  expect(touched == 0 && blamed == 0, "a careful driver touches nobody and is not blamed for it");
  expect(tooLate == 0, "nobody steps out in front of a car that cannot stop");
  expect(unfair == 0, "nobody steps out in front of a learner who cannot stop");
  expect(spins == 0 && jumps == 0, "people turn and walk like people");
  expect(popped == 0, "nobody appears or vanishes in front of the learner");
  expect(onRoad == 0, "people come along the pavement, not out of the asphalt");
}

// The rule itself has not gone soft: whoever drives on past people who are crossing hears about it, and who waits is praised.
void crossingRule(const City& city, const char* id) {
  int blamed = 0, praised = 0;
  for (uint32_t seed = 1; seed <= 4; ++seed)
    for (const bool rude : {true, false}) {
      SimOptions o = findLesson(id)->options(5, seed);
      o.cars = 0;
      o.peds = 36;
      Sim sim(city, o);
      for (int i = 0; i < 60 * 100 && !sim.done(); ++i) {
        sim.autopilot();
        if (rude) sim.setControls({sim.player().steer, sim.player().v < 8 ? 0.6 : 0.0, 0, false});
        sim.step();
      }
      for (const Event& e : sim.log()) { blamed += e.code == Code::Ped && rude; praised += e.code == Code::YieldPed && !rude; expect(rude || e.code != Code::Ped, "who gives way is not blamed"); }
    }
  expect(blamed > 0, "driving on past somebody who is crossing is noticed");
  expect(praised > 0, "waiting for somebody who is crossing is noticed");
}

// A learner who ends up on the pavement or drives about at random upsets the street more than any traffic: people have to step aside,
// walk back, walk round the car and give up waiting, and still move like people.
void roughRides(const City& city, const std::vector<const char*>& ids) {
  struct Seen { double x, y, kerb; };
  int jumps = 0, through = 0, rails = 0, rides = 0;
  double longest = 0;
  for (const char* id : ids)
    for (const char* driver : {"random", "kerb", "block"})
      for (const uint32_t seed : {1u, 2u, 3u}) {
        SimOptions o = findLesson(id)->options(5, seed);
        o.peds = 36;
        Sim sim(city, o);
        TestDriver hand(driver, seed);
        const Player& P = sim.player();
        std::map<int, Seen> before;
        double still = 0;
        for (int i = 0; i < 60 * (hand.is("block") ? 230 : 120) && !sim.done(); ++i) {
          hand.act(sim);
          sim.step();
          still = P.v == 0 ? still + 1.0 / 60 : 0;
          std::map<int, Seen> now;
          for (const PedPtr& ptr : sim.pedestrians()) {
            const Pedestrian& q = *ptr;
            const auto b = before.find(q.id);
            Seen s = {q.x, q.y, 0};
            if (b != before.end()) {
              jumps += dm::hypot(q.x - b->second.x, q.y - b->second.y) > 0.045;
              if (q.stage == PedStage::Kerb) s.kerb = b->second.kerb + 1.0 / 60;
              if (still > 3) {  // nobody walks into a car that stands there
                const auto depth = [&](double x, double y) {
                  const double c = dm::cos(P.h), e = dm::sin(P.h), dx = x - P.x, dy = y - P.y;
                  return dm::mn(P.length / 2 - dm::abs(dx * c + dy * e), P.width / 2 - dm::abs(dx * e - dy * c));
                };
                through += depth(q.x, q.y) > 0 && depth(b->second.x, b->second.y) <= 0;
              }
            }
            longest = dm::mx(longest, s.kerb);
            if (i % 20 == 0 && q.stage != PedStage::Cross)
              for (const Edge& e : city.tramEdges()) rails += e.project(q.x, q.y).d < 1.4;
            now[q.id] = s;
          }
          before = std::move(now);
        }
        ++rides;
      }
  std::printf("rough rides: %d, jumps %d, walked into the standing learner %d, longest wait at a kerb %.0f s, waiting or strolling on the rails %d\n", rides, jumps, through, longest, rails);
  expect(jumps == 0, "who stepped aside walks back to the kerb");
  expect(through == 0, "people walk round a learner's car that stands on the pavement");
  expect(longest < 95, "nobody waits at a kerb for ever");
  expect(rails == 0, "the rails of a tram are no pavement");
}

void noDoors() {
  for (int lv = 1; lv <= kLevels; ++lv)
    for (const Code c : level(lv).events) expect(c != Code::Door, "no level stages an opening door, which the picture cannot show");
}

void brokenInput(const City& city, std::string text) {
  const double nan = std::nan("");
  Sim sim(city, findLesson("b1")->options(1, 3));
  sim.setControls({nan, nan, nan, false});
  sim.step();
  sim.setControls({0.5, 1, 0, false});
  for (int i = 0; i < 120; ++i) sim.step();
  expect(sim.player().v > 1 && sim.player().wheel > 0.4, "one unreadable frame from a pedal or wheel does no lasting harm");
  for (const double x : {1e12, -1e300, nan}) {
    Sim away(city, findLesson("b1")->options(1, 3));
    away.setPose(x, x, 0);
    away.step();
    expect(away.time() > 0, "far off the map the drive goes on");  // the sanitizer build checks the lookups
  }
  City c;
  std::string error;
  const std::size_t at = text.find("\"nodes\""), number = text.find('[', at) + 1;
  text.insert(number, "9e99");
  expect(!c.load(text, error) && !error.empty(), "a coordinate far off the map is refused");
}
}  // namespace

int main(int argc, char** argv) {
  if (argc < 2) return 2;
  json();
  maths();
  noDoors();
  City bad;
  std::string error;
  expect(!bad.load("{}", error) && !error.empty(), "empty city is refused");
  expect(!bad.load("not json", error) && !error.empty(), "bad text is refused");
  int n = 0;
  const Lesson* all = lessons(n);
  Digest total;
  for (const char* name : {"bucuresti", "milano"}) {
    std::ifstream f(std::string(argv[1]) + "/" + name + ".json", std::ios::binary);
    const std::string text((std::istreambuf_iterator<char>(f)), {});
    City first;
    expect(first.load(text, error), error.c_str());
    City city = std::move(first);  // a city can be moved after loading
    if (!std::strcmp(name, "bucuresti")) { controls(city); rightTurnChannel(city); justPastTheDashes(city); coachSpeaks(city); noKnots(city); brokenInput(city, text); people(city, {"b1", "b3", "b6"}); roughRides(city, {"b1", "b4"}); }
    else { people(city, {"m4", "m5", "m6"}); roughRides(city, {"m1", "m6"}); crossingRule(city, "m4"); }
    // the same runs one after another, then all at once on threads sharing the city
    std::vector<uint64_t> once, again;
    std::vector<const Lesson*> mine;
    for (int i = 0; i < n; ++i) if (!std::strcmp(all[i].city, name)) mine.push_back(&all[i]);
    for (const Lesson* l : mine) once.push_back(drive(city, *l, 5, 3, 2400));
    again.resize(mine.size());
    std::vector<std::thread> pool;
    for (std::size_t i = 0; i < mine.size(); ++i) pool.emplace_back([&, i] { again[i] = drive(city, *mine[i], 5, 3, 2400); });
    for (auto& t : pool) t.join();
    expect(once == again, "same seed, same street, also when sharing a city between threads");
    expect(drive(city, *mine[0], 5, 4, 600) != drive(city, *mine[0], 5, 3, 600), "a different seed gives a different street");
    for (uint64_t h : once) { total.h = (total.h ^ h) * 1099511628211ull; }
  }
  std::printf("%s\ndigest %016llx\n", failures ? "FAILED" : "all checks passed", static_cast<unsigned long long>(total.h));
  return failures ? 1 : 0;
}
