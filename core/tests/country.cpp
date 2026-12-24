// The rules that differ from country to country, each on a small street net made here.
// Built with -DBASE_CORE against a core without Country.h, the scenes that taught something wrong fail; that is how they were checked.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <functional>
#include <map>
#include <string>

#include "citydrive/CityFile.h"
#include "citydrive/Sim.h"

namespace citydrive {
struct SimInspector {
  static Player& me(Sim& s) { return *s.player_; }
  static ActorPtr add(Sim& s, Kind k, const Edge* e, double at, int lane) { return s.add(k, e, at, lane); }
  static void wait(Sim& s, int crossing, double side) {  // somebody at the kerb who stays there
    const Crossing& c = s.city_.crossings()[static_cast<std::size_t>(crossing)];
    auto q = std::make_shared<Pedestrian>();
    q->id = s.nextId_++;
    q->crossing = crossing; q->at = c; q->c = dm::cos(c.h); q->s = dm::sin(c.h);
    q->u = side * (c.width / 2 + 0.5); q->to = -q->u; q->dir = -side;
    q->x = c.x - q->s * q->u; q->y = c.y + q->c * q->u;
    q->stage = PedStage::Kerb; q->waitFor = 1e6; q->waited = 1;
    s.crossingPeds_[static_cast<std::size_t>(crossing)].push_back(q.get());
    s.peds_.push_back(q);
  }
  static ActorPtr van(Sim& s, double x, double y, double h) {  // stands in the lane
    auto v = std::make_shared<Actor>();
    v->id = s.nextId_++; v->kind = Kind::Van; v->length = 5.4; v->width = 2; v->x = x; v->y = y; v->h = h; v->isStatic = true; v->bornAt = s.time();
    s.statics_.push_back(v);
    return v;
  }
};
}  // namespace citydrive

using namespace citydrive;

namespace {
int failures = 0;
void expect(bool ok, const std::string& what) { if (!ok) { ++failures; std::printf("FAILED: %s\n", what.c_str()); } }

struct Place { const char* name; double lat, lon; };
constexpr Place kRo{"bucuresti", 44.4, 26.1}, kIt{"milano", 45.4, 9.2}, kPt{"lisboa", 38.7, -9.1};

struct Make { bool post = false, line = true, arrow = false, light = false, ring = false, platform = false; uint8_t said = file::Inferred; int limit = 50; };

// A street 2.4 km long from west to east with two lanes each way, and one from south to north with one lane each way, 1.6 km long; they meet at 0,0.
// Rails in the inner eastbound lane with a stop at x = -600; zebras at x = -300 and, on the other street, at y = -400.
bool make(City& city, const Place& at, const Make& m) {
  file::CityFile c;
  c.words = {"", at.name, "Long street", "Cross street"};
  c.name = c.title = 1;
  c.lat = at.lat; c.lon = at.lon;
  auto& n = c.net;
  for (const int x : {-1200, -600, -300, 0, 600, 1200}) n.nodes.push_back({x * 100, 0, 0});   // 0..5
  for (const int y : {-800, -400, 400, 800}) n.nodes.push_back({0, y * 100, 0});              // 6..9
  for (const int x : {-1100, -600, 1100}) n.nodes.push_back({x * 100, -160, 0});             // 10..12, the rails
  for (const int x : {-300, 300}) n.nodes.push_back({x * 100, 80000, 0});                    // 13, 14
  const auto road = [&](int64_t id, uint32_t name, std::vector<uint32_t> nodes, uint8_t lanes) {
    file::Road r;
    r.id = id; r.name = name; r.kind = file::Secondary; r.cls = 2;
    r.nodes = std::move(nodes);
    r.lanes[0] = r.lanes[1] = lanes; r.laneWidth = 320; r.width = static_cast<uint16_t>(2 * lanes * 320 + 60);
    r.limit = static_cast<uint8_t>(m.limit); r.said = 0xffff;
    n.roads.push_back(r);
  };
  road(1, 2, {0, 1, 2, 3, 4, 5}, 2);
  road(2, 3, {6, 7, 3}, 1);
  road(3, 3, {3, 8, 9}, 1);
  road(4, 3, {13, 9}, 1);
  road(5, 3, {9, 14}, 1);
  if (m.ring) n.roads[2].flags |= file::Ring;
  n.drivable = 5;
  n.rails.push_back({50, 0, 1, 0, {10, 11, 12}});
  if (m.platform) n.platforms.push_back({{-61000, -330}, {-59000, -330}, {-59000, -480}, {-61000, -480}});
  else n.platforms.push_back({{-60000, -160}});
  n.zebras.push_back({2, 0, 0, 0, 0});
  n.zebras.push_back({7, 1, 0, 0, 0});
  if (m.light) {
    file::Controller k; k.at = {0, 0}; k.radius = 200; k.green = {5, 200};
    n.controllers.push_back(k);
    file::Line l; l.road = 0; l.s = 120000 - 1000; l.phase = 0; l.said = file::Mapped;
    n.lines.push_back(l);
  } else if (m.line) {
    file::Line l; l.road = 1; l.s = 80000 - 1000; l.kind = file::GiveWayLine; l.said = m.said;
    n.lines.push_back(l);
  }
  const auto post = [&](uint32_t r, uint32_t s, file::P2 p, double h, uint8_t kind) { file::Post q; q.road = r; q.s = s; q.at = p; q.turn = static_cast<int32_t>(h * 10000); q.plates.push_back({kind, 0, file::Mapped}); c.posts.push_back(q); };
  if (m.post) post(1, 79000, {0, -1000}, dm::kPi / 2, static_cast<uint8_t>(file::Sign::GiveWay));
  if (m.arrow) post(0, 119000, {-1000, 0}, 0, static_cast<uint8_t>(file::Sign::BusAgainst) + 1);  // GreenArrow
  std::string error;
  const bool ok = city.load(c, error);
  expect(ok && !city.whole(), std::string("the street net loads ") + error);
  return ok;
}

struct Seen { int law = 0, slip = 0; };
Seen seen(const Sim& sim, Code c) { Seen s; for (const Event& e : sim.log()) if (e.code == c) { s.law += e.kind == EventKind::Law; s.slip += e.kind == EventKind::Slip; } return s; }

SimOptions options(Vec2 at, double deg) { SimOptions o; o.start = at; o.startHeadingDeg = deg; o.level = 1; o.coach = true; o.cars = o.peds = 0; return o; }

// Moves the learner along a line at this speed; each: called before every step.
void slide(Sim& sim, Vec2 from, double h, double v, double seconds, const std::function<void(double)>& each = {}) {
  for (double t = 0; t < seconds; t += kStep) {
    sim.setPose(from.x + dm::cos(h) * v * t, from.y + dm::sin(h) * v * t, h);
    SimInspector::me(sim).v = v;
    sim.setControls({0, 0.1, 0, false});
    if (each) each(t);
    sim.step();
  }
}

void trams(const Place& at, bool leftToo) {
  for (const bool platform : {false, true}) {
    City city;
    if (!make(city, at, {.platform = platform})) return;
    const Edge& rail = city.tramEdges().front();
    expect(rail.stops.size() == 1, "one stop");
    if (rail.stops.empty()) return;
    for (const double y : {-4.8, 1.6}) {  // the lane right of the tram, and the other half of the road
      Sim sim(city, options({-700, -4.8}, 0));
      const ActorPtr tram = SimInspector::add(sim, Kind::Tram, &rail, rail.stops[0].s, 0);
      const auto hold = [&](double) { tram->v = 0; tram->stopFor = 9; tram->tick = 1; tram->atIsland = rail.stops[0].island; };
      hold(0);
      slide(sim, {-660, y}, 0, 7, 11, hold);
      const bool want = !platform && (y < 0 || leftToo);
      expect((seen(sim, Code::Tram).law > 0) == want, std::string(at.name) + ": past a standing tram " + (platform ? "with a platform beside it" : "without an island") + (y < 0 ? ", right of it" : ", left of it"));
      if (platform || y > 0) continue;
      Sim behind(city, options({-700, -4.8}, 0));
      const ActorPtr other = SimInspector::add(behind, Kind::Tram, &rail, rail.stops[0].s, 0);
      slide(behind, {-660, y}, 0, 7, 3.4, [&](double) { other->v = 0; other->stopFor = 9; other->tick = 1; other->atIsland = rail.stops[0].island; });  // up to 8 m behind it
      expect(seen(behind, Code::Tram).law == 0, std::string(at.name) + ": driving up behind the tram is no offence");
    }
  }
  // the others wait behind it too
  City city;
  if (!make(city, at, {})) return;
  const Edge& rail = city.tramEdges().front();
  Sim sim(city, options({-450, 4.8}, 180));
  const ActorPtr tram = SimInspector::add(sim, Kind::Tram, &rail, rail.stops[0].s, 0);
  tram->v = 0; tram->stopFor = 12; tram->atIsland = rail.stops[0].island;
  const Edge* street = nullptr;
  for (const Edge& e : city.edges()) if (e.way->id == 1 && e.dir > 0 && e.project(-600, -4.8).d < 8 && e.project(-660, -4.8).d < 8) street = &e;
  if (!street) { expect(false, "the long street is there"); return; }
  const ActorPtr car = SimInspector::add(sim, Kind::Car, street, street->project(-665, -4.8).s, 0);
  for (int i = 0; i < 60 * 11; ++i) sim.step();
  expect(car->x < -626, std::string(at.name) + ": other drivers wait behind the tram");
  for (int i = 0; i < 60 * 25; ++i) sim.step();
  expect(car->dead || car->x > -600, std::string(at.name) + ": and go on when it leaves");
}

void zebras(const Place& at, bool offence, bool thirty) {
  City city;
  if (!make(city, at, {})) return;
  int wide = -1, narrow = -1;
  for (std::size_t i = 0; i < city.crossings().size(); ++i) (dm::abs(city.crossings()[i].x) > 100 ? wide : narrow) = static_cast<int>(i);
  const auto pass = [&](int crossing, Vec2 from, double h, double kmh, bool someone, bool late) {
    Sim sim(city, options(from, h * 180 / dm::kPi));
    bool there = !someone;
    slide(sim, from, h, kmh / 3.6, 110 / (kmh / 3.6), [&](double t) { if (!there && t * kmh / 3.6 > (late ? 57 : 1)) { there = true; SimInspector::wait(sim, crossing, -1); } });  // late: 3 m before the zebra
    return seen(sim, Code::Ped);
  };
  const std::string who = at.name;
  Seen s = pass(wide, {-360, -4.8}, 0, 28, true, false);
  expect(offence ? s.law == 1 : s.law == 0 && s.slip == 1, who + ": driving past somebody who waits at a zebra");
  s = pass(wide, {-360, -4.8}, 0, 28, false, false);
  expect(s.law + s.slip == 0, who + ": nobody waits, nothing is said");
  s = pass(wide, {-360, -4.8}, 0, 28, true, true);
  expect(s.law + s.slip == 0, who + ": too late for a gentle stop, nothing is said");
  s = pass(narrow, {1.6, -460}, dm::kPi / 2, 42, true, false);
  expect(offence || thirty ? s.law == 1 : s.law == 0 && s.slip == 1, who + ": 42 km/h past somebody who waits, one lane each way");
}

void giveWay(const Place& at) {
  for (const int how : {0, 1, 2}) {  // a line somebody worked out, the same with its post, one that is on the map
    City city;
    if (!make(city, at, {.post = how == 1, .said = static_cast<uint8_t>(how == 2 ? file::Mapped : file::Inferred)})) return;
    Sim sim(city, options({1.6, -60}, 90));
    const Edge* street = nullptr;
    for (const Edge& e : city.edges()) if (e.way->id == 1 && e.dir < 0 && e.project(15, 1.6).d < 8) street = &e;
    if (!street) { expect(false, "the long street is there"); return; }
    const ActorPtr car = SimInspector::add(sim, Kind::Car, street, street->project(15, 1.6).s, 0);
    slide(sim, {1.6, -40}, dm::kPi / 2, 6, 6.2, [&](double) { car->x = 14; car->y = 1.6; car->v = 5; car->tick = 1; car->leadId = 0; car->acc = -4; car->s = street->project(14, 1.6).s; });
    expect((seen(sim, Code::GiveWay).law > 0) == (how > 0), std::string(at.name) + (how == 0 ? ": nobody is blamed at a give-way line without a sign" : ": a give-way sign counts"));
  }
}

void horn(const Place& at, bool warningAllowed) {
  City city;
  if (!make(city, at, {})) return;
  for (const int times : {1, 3}) {
    Sim sim(city, options({-900, -4.8}, 0));
    const ActorPtr lead = SimInspector::add(sim, Kind::Car, sim.player().edge, 40, 0);
    slide(sim, {-900, -4.8}, 0, 3, 14, [&](double t) {
      lead->x = sim.player().x + 12; lead->y = -4.8; lead->h = 0; lead->v = 3; lead->tick = 1; lead->acc = 0; lead->s = lead->edge->project(lead->x, lead->y).s;
      Controls c{0, 0.1, 0, false};
      for (int i = 0; i < times; ++i) c.horn |= t > 2 + i * 3 && t < 2.3 + i * 3;
      sim.setControls(c);
    });
    const Seen s = seen(sim, Code::Horn);
    expect((s.law > 0) == (!warningAllowed || times > 1), std::string(at.name) + (times > 1 ? ": honking again and again at the car in front" : ": one honk without danger"));
  }
  City again;
  if (!make(again, at, {})) return;
  Sim sim(again, options({-900, -4.8}, 0));
  const ActorPtr lead = SimInspector::add(sim, Kind::Car, sim.player().edge, 40, 0);
  slide(sim, {-900, -4.8}, 0, 10, 12, [&](double) { lead->x = sim.player().x + 9; lead->y = -4.8; lead->h = 0; lead->v = 10; lead->tick = 1; lead->acc = 0; lead->s = lead->edge->project(lead->x, lead->y).s; });
  const Seen s = seen(sim, Code::Follow);
  expect(s.law == 0 && s.slip > 0, std::string(at.name) + ": a short gap is a slip, not an offence");
}

void arrow(const Place& at) {
  for (const bool lamp : {true, false})
    for (const bool right : {true, false}) {
      City city;
      if (!make(city, at, {.arrow = lamp, .light = true})) return;
      Sim sim(city, options({-60, -4.8}, 0));
      while (sim.signal(0).colour != Light::Red || sim.signal(0).left < 60) { sim.setControls({0, 0, 1, false}); sim.step(); }
      slide(sim, {-60, -4.8}, 0, 6, 9.6);  // over the line, 10 m before the middle
      if (right) slide(sim, {-1.6, -8}, -dm::kPi / 2, 6, 6); else slide(sim, {-2, -4.8}, 0, 6, 6);
      expect((seen(sim, Code::Red).law > 0) == !(lamp && right), std::string(at.name) + ": at red, " + (lamp ? "with" : "without") + " a green arrow, " + (right ? "to the right" : "straight on"));
    }
}

void ring(const Place& at) {
  for (const bool round : {false, true}) {
    City city;
    if (!make(city, at, {.line = false, .ring = round})) return;
    SimOptions o = options({-120, -4.8}, 0);
    o.hasDest = true; o.dest = {1.6, 300};
    Sim sim(city, o);
    while (!sim.done() && sim.time() < 120) { sim.autopilot(); sim.setIndicator(0); sim.step(); }
    expect(sim.done() && (seen(sim, Code::Signal).law > 0) == !round, std::string(at.name) + (round ? ": into a roundabout without a signal" : ": a turn without a signal"));
  }
}

#ifndef BASE_CORE
void speeds() {
  const Country &ro = country(Land::Romania), &it = country(Land::Italy), &pt = country(Land::Portugal);
  struct Row { const Country* c; double v, limit; Speeding::What what; int step; bool far; };
  constexpr auto Fine = Speeding::Fine, Advice = Speeding::Advice, Offence = Speeding::Offence;
  const Row rows[] = {
      {&ro, 54, 50, Fine, 0, false}, {&ro, 57, 50, Advice, 0, false}, {&ro, 60, 50, Offence, 0, false}, {&ro, 70, 50, Offence, 0, false}, {&ro, 71, 50, Offence, 1, false}, {&ro, 85, 50, Offence, 2, false}, {&ro, 97, 50, Offence, 3, false}, {&ro, 101, 50, Offence, 4, true}, {&ro, 121, 50, Offence, 5, true},
      {&it, 55, 50, Fine, 0, false}, {&it, 58, 50, Offence, 0, false}, {&it, 65, 50, Offence, 0, false}, {&it, 66, 50, Offence, 1, false}, {&it, 94, 50, Offence, 1, false}, {&it, 100, 50, Offence, 2, true}, {&it, 120, 50, Offence, 3, true}, {&it, 136, 130, Fine, 0, false},
      {&pt, 56, 50, Offence, 0, false}, {&pt, 71, 50, Offence, 1, false}, {&pt, 91, 50, Offence, 2, true}, {&pt, 111, 50, Offence, 3, true}, {&pt, 119, 90, Offence, 0, false}, {&pt, 121, 90, Offence, 1, false}, {&pt, 151, 90, Offence, 2, true}};
  for (const Row& r : rows) {
    const Speeding s = speeding(*r.c, r.v, r.limit, true);
    expect(s.what == r.what && (s.what == Fine || (s.step == r.step && s.far == r.far)), std::string(r.c->name) + ": " + std::to_string(static_cast<int>(r.v)) + " where " + std::to_string(static_cast<int>(r.limit)) + " is allowed");
    expect(speeding(*r.c, r.v, r.limit, false).what != Offence, "a limit nobody has recorded is never an offence");
  }
  expect(limitIn(ro, 50, false, 80) == 30 && limitIn(ro, 90, false, 80) == 50 && limitIn(ro, 50, true, 500) == 50, "Romania in thick fog");
  expect(limitIn(it, 130, true, 1e9) == 110 && limitIn(it, 110, true, 1e9) == 90 && limitIn(it, 50, true, 1e9) == 50, "Italy in rain");
  expect(limitIn(pt, 120, true, 50) == 120, "Portugal: no number found");
  expect(landOf("bucuresti", 0, 0) == Land::Romania && landOf("x", 45.4, 9.2) == Land::Italy && landOf("x", 38.7, -9.1) == Land::Portugal && landOf("x", 0, 0) == Land::None, "the country follows from the city file");
}

void words() {
  const auto clean = [](const char* text, const char* where) {
    for (const char* bad : {"boulevard", "This square", "feel", "stress", "anxi", "calm", "afraid", "—"}) expect(std::strstr(text, bad) == nullptr, std::string(where) + " says " + bad + ": " + text);
    expect(std::strlen(text) < 135, std::string("too long for the screen: ") + text);
  };
  for (const Land l : {Land::Romania, Land::Italy, Land::Portugal}) {
    const Country& c = country(l);
    int n = 0;
    for (int code = 0; code < static_cast<int>(Code::Count); ++code)
      for (const EventKind k : {EventKind::Law, EventKind::Slip})
        for (const Case d : {Case::Plain, Case::Waiting, Case::WaitingFast, Case::PassedStopped, Case::Estimated, Case::Late}) {
          Event e; e.kind = k; e.code = static_cast<Code>(code); e.detail = d; e.limitKmh = 50;
          CountryText t;
          if (!say(c, e, t)) continue;
          ++n;
          expect(*t.title && *t.advice, "every message has a title and one line of advice");
          for (const char* s : {t.title, t.advice, t.penalty}) {
            clean(s, c.name);
            for (const Land o : {Land::Romania, Land::Italy, Land::Portugal}) if (o != l) expect(std::strstr(s, country(o).name) == nullptr, std::string(c.name) + " speaks of another country: " + s);
            if (l != Land::Romania) expect(std::strstr(s, " lei") == nullptr, "amounts in the money of the country");
            else expect(std::strstr(s, "euro") == nullptr, "amounts in the money of the country");
          }
          expect(k == EventKind::Law || !*t.penalty, "a slip has no penalty");
        }
    expect(n > 30, "the coach has words for every rule");
    for (const Land from : {Land::None, Land::Romania, Land::Italy, Land::Portugal}) {
      const Card& card = whatIsDifferent(from, l);
      if (from == l) { expect(card.lines.empty(), "no card without a change"); continue; }
      expect(card.lines.size() == 6 && *card.title, "six lines on every card");
      for (const char* s : card.lines) clean(s, card.title);
    }
  }
}

void others() {
  City ro, it;
  if (!make(ro, kRo, {}) || !make(it, kIt, {})) return;
  const auto scooters = [](const City& city) {
    int n = 0, all = 0;
    for (uint32_t seed = 1; seed <= 60; ++seed) {
      SimOptions o = options({-300, -4.8}, 0);
      o.level = 3; o.cars = 14; o.seed = seed;
      Sim sim(city, o);
      for (const ActorPtr& c : sim.cars()) { ++all; n += c->kind == Kind::Scooter; }
    }
    return static_cast<double>(n) / all;
  };
  const double a = scooters(ro), b = scooters(it);
  std::printf("scooters: Bucharest %.0f %%, Milan %.0f %%\n", a * 100, b * 100);
  expect(a > 0.02 && a < 0.09 && b > 0.18 && b < 0.29, "the mix of the traffic follows the city");
}

void cyclist(const Place& at, double metres) {
  City city;
  if (!make(city, at, {})) return;
  for (const double lat : {-3.35, -2.0, -0.9}) {  // a cyclist 1.3 m from the kerb; gaps of 0.8, 2.1 and 3.2 m less the widths
    Sim sim(city, options({-900, lat}, 0));
    const ActorPtr bike = SimInspector::add(sim, Kind::Bike, sim.player().edge, 330, 0);
    slide(sim, {-900, lat}, 0, 10, 6, [&](double) { bike->x = -870; bike->y = -5.4; bike->h = 0; bike->v = 4; bike->tick = 1; });
    const double gap = lat + 5.4 - (1.75 + bike->width) / 2, over = lat + 0.875 + 3.2;  // beyond the line between the lanes at -3.2
    const bool want = metres > 0 ? gap < metres : over < 0;
    expect((seen(sim, Code::Cyclist).law > 0) == want, std::string(at.name) + ": past a cyclist with " + std::to_string(gap) + " m");
  }
}

// The robot goes round a van in its lane: a door's width away, not over the whole street.
void roundTheVan(const Place& at) {
  City city;
  if (!make(city, at, {})) return;
  SimOptions o = options({-1000, -4.8}, 0);
  o.autoDrive = true; o.hasDest = true; o.dest = {1000, -4.8};
  Sim sim(city, o);
  SimInspector::van(sim, -880, -4.8, 0);
  double least = 1e9, most = -1e9;
  for (int i = 0; i < 60 * 60 && sim.player().x < -840; ++i) {
    sim.step();
    const Player& P = sim.player();
    most = dm::mx(most, P.y);
    if (dm::abs(P.x + 880) < 4) least = dm::mn(least, P.y + 4.8 - 1 - P.width / 2);
  }
  expect(sim.player().x >= -840 && seen(sim, Code::Crash).law == 0, std::string(at.name) + ": the robot gets past a van");
  expect(least > 0.4 && least < 1.6 && most < 0, std::string(at.name) + ": a door's width from the van and not on the other half, gap " + std::to_string(least) + ", farthest " + std::to_string(most));
}

// A turn at walking pace without the indicator is a turn too; with it, nothing is said about it.
void slowTurn(const Place& at) {
  for (const bool signals : {false, true}) {
    City city;
    if (!make(city, at, {})) return;
    SimOptions o = options({1.6, -60}, 90);
    o.hasDest = true; o.dest = {300, -4.8};
    Sim sim(city, o);
    for (int i = 0; i < 60 * 60 && sim.player().x < 25; ++i) {
      sim.autopilot();
      const Player& P = sim.player();
      sim.setControls({P.steer, P.v < 2 ? 0.25 : 0, P.v > 2.4 ? 0.3 : 0, false});
      SimInspector::me(sim).indicator = signals && P.y > -56 ? 1 : 0;
      sim.step();
    }
    expect(sim.player().x >= 25, "round the corner at walking pace");
    expect((seen(sim, Code::Signal).law > 0) == !signals, std::string(at.name) + (signals ? ": a slow turn with the indicator is fine" : ": a slow turn without the indicator is noticed"));
  }
}

void lanesInTime() {
  expect(City::spread(1, 20, 3) == 1 && City::spread(1, 35, 3) == 3 && City::spread(1, 65, 3) == 7 && City::spread(2, 35, 2) == 3 && City::spread(~0u, 0, 2) == 3, "a lane change takes 30 m");
  City city;
  if (!make(city, kRo, {})) return;
  City::Field f;
  city.field(1.6, 600, f);
  for (const Edge& e : city.edges()) {
    City::Route a, b;
    const bool ok = city.follow(f, &e, a);
    expect(city.drivable(f, &e, ~0u, b) == ok, "a way that is there is found");
    if (ok && a.size() > 1 && a.front()->next.size() > 1) {  // the first step did not work out three times: another way, if there is one, else the same
      City::Route c;
      const std::pair<int, int> step{a[0]->index, a[1]->index};
      expect(city.drivable(f, &e, ~0u, c, false, {step, step, step}) && !c.empty() && c.back() == a.back(), "and after a missed turn too");
    }
  }
}
#endif
}  // namespace

int main() {
  trams(kRo, true); trams(kIt, false); trams(kPt, false);
  zebras(kRo, false, true); zebras(kIt, true, false); zebras(kPt, false, false);
  for (const Place& p : {kRo, kIt, kPt}) { giveWay(p); arrow(p); ring(p); }
  horn(kRo, true); horn(kIt, false); horn(kPt, false);
#ifndef BASE_CORE
  for (const Place& p : {kRo, kIt}) { roundTheVan(p); slowTurn(p); }
  lanesInTime();
  speeds();
  words();
  others();
  cyclist(kRo, 0); cyclist(kIt, 1.5); cyclist(kPt, 1.5);
#endif
  std::printf(failures ? "%d checks failed\n" : "all checks passed\n", failures);
  return failures ? 1 : 0;
}
