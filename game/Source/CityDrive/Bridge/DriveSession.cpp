#include "Bridge/DriveSession.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace citybridge {

using namespace citydrive;

const char* assetName(Model m) {
  static const char* const names[] = {"traffic_hatchback", "traffic_saloon", "traffic_estate_boxy", "traffic_suv", "traffic_taxi",
                                      "traffic_van", "traffic_bus", "traffic_scooter", "traffic_bike",
                                      "traffic_tram_front", "traffic_tram_middle", "traffic_tram_power", "traffic_tram_rear",
                                      "traffic_hatch_old", "traffic_city", "traffic_saloon_old", "traffic_estate", "traffic_crossover", "traffic_taxi_it",
                                      "traffic_van_small", "traffic_lorry", "traffic_trolleybus", "traffic_scooter_box", ""};
  return names[static_cast<int>(m)];
}

namespace {

// Which body a vehicle gets. Shares out of 100, by eye: many small and old cars, in Bucharest more saloons, in Milan more city cars and scooters.
Model modelFor(const Actor& a, bool milan) {
  const int n = static_cast<int>(a.colour * 9973.0) % 100;  // the colour picks the paint, so use other digits of it to pick the body
  switch (a.kind) {
    case Kind::Taxi: return milan ? Model::TaxiMilan : Model::Taxi;
    case Kind::Van: return n < 62 ? Model::Van : Model::Lorry;
    case Kind::Siren: return Model::Van;  // no ambulance mesh yet
    case Kind::Bus: return n < 85 ? Model::Bus : Model::Trolleybus;
    case Kind::Scooter: return n < 70 ? Model::Scooter : Model::ScooterBox;
    case Kind::Bike: return Model::Bike;
    case Kind::Tram: return Model::Box;  // see noteTram
    default: break;
  }
  struct Share { Model m; int bucharest, milan; };
  static constexpr Share cars[] = {{Model::Hatchback, 17, 21}, {Model::HatchOld, 9, 9}, {Model::City, 7, 20}, {Model::Saloon, 13, 5}, {Model::SaloonOld, 14, 3},
                                   {Model::EstateNew, 7, 8}, {Model::Estate, 4, 2}, {Model::Suv, 13, 12}, {Model::Crossover, 11, 14}, {Model::VanSmall, 5, 6}};
  // About a quarter of the moving cars on the square in Bucharest are taxis.
  int left = a.kind == Kind::Parked || milan ? n : n * 100 / 74;
  for (const Share& s : cars) if ((left -= milan ? s.milan : s.bucharest) < 0) return s.m;
  return a.kind == Kind::Parked ? Model::Hatchback : milan ? Model::Hatchback : Model::Taxi;
}

float ownNumber(const Actor& a, bool milan) { return (milan ? 1.f : 0.f) + static_cast<float>(static_cast<int>(a.colour * 99991.0) % 97) / 99.f; }

double lerp(double a, double b, double f) { return a + (b - a) * f; }
double turn(double a, double b, double f) { return a + dm::wrap(b - a) * f; }
bool blinkOn(double t) { return std::fmod(t, 0.75) < 0.42; }  // same rhythm as the prototype

struct Words { Code code; const char* title; const char* advice; };
constexpr Words kLaw[] = {
    {Code::Red, "Red light", "Stop behind the line."},
    {Code::Amber, "Amber you could have stopped for", "Stop if you safely can."},
    {Code::Stop, "Stop sign without a full stop", "Wheels fully still at the line, even if nobody is coming."},
    {Code::Ped, "Pedestrian not given way", "Slow down when someone is on or next to the crossing."},
    {Code::Speed10, "A little over the limit", "Watch the limit on the display."},
    {Code::Speed40, "Well over the limit", "Watch the limit on the display."},
    {Code::Speed60, "Far over the limit", "This is the heaviest class of offence."},
    {Code::Wrong, "Against the traffic", "Stop, hazard lights on, reverse out slowly when it is clear."},
    {Code::Signal, "Turned without indicating", "Signal before you move and keep it on until you finish."},
    {Code::Follow, "Too close to the car in front", "Leave two seconds. If someone takes the gap, make a new one."},
    {Code::Block, "Stopped inside the junction", "Wait behind the line until your exit is clear."},
    {Code::Horn, "Horn with no danger", "You do not need to answer the others."},
    {Code::Tram, "Passed a stopped tram on the right", "People step straight into your lane."},
    {Code::Tramway, "Cut across a tram", "Trams cannot steer and need a long way to stop."},
    {Code::Arrow, "Turned against the arrow in your lane", "The painted arrow binds you. If you are in the wrong lane, follow it and turn back later."},
    {Code::LaneSignal, "Changed lane without indicating", "Mirror, signal, look over your shoulder, then move."},
    {Code::CutUp, "Cut in front of someone", "They had to brake hard. Move over only when you see the whole car in your mirror."},
    {Code::GiveWay, "Did not give way", "Someone with priority had to brake hard for you. Wait for a gap you do not have to force."},
    {Code::Zebra, "Stopped on the crossing", "If the queue ahead stands still, wait before the zebra."},
    {Code::Kerb, "Up on the pavement", "Slow down first, then steer. Look where you want to go."},
    {Code::Crash, "Contact", "Look at what you could see three seconds earlier."},
};
constexpr Words kSlip[] = {
    {Code::Missed, "Missed the turn", "Never mind. Keep going, never brake or cut across for it. There is a new route."},
    {Code::Between, "Between two lanes", "Pick one lane and stay in its middle. Look far ahead, not at the bonnet."},
    {Code::Hesitate, "Still standing at green", "Check left and right, then go. Have first gear and your eyes ready before it changes."},
    {Code::Slow, "Too slow for an open road", "A steady speed near the limit is easier for others to read."},
    {Code::Blinker, "Indicator still on", "Others think you are about to turn. Cancel it."},
    {Code::Harsh, "Braked hard for nothing", "Look further ahead and lift off the accelerator earlier."},
};
constexpr Words kOther[] = {
    {Code::Cutin, "Somebody cut in", "Ease off and rebuild the gap."},
    {Code::Tail, "Someone is close behind you", "Hold your speed and leave extra room in front."},
    {Code::Honk, "You were honked at", "It is information, not an order. Check that it is clear, then go."},
    {Code::Filter, "A scooter passed between the lanes", "Hold your line. A steady car is easy to pass."},
    {Code::Parked, "Double-parked van ahead", "Slow, look behind, signal left, pass with a door's width."},
    {Code::Jay, "Someone is crossing away from the zebra", "Brake smoothly and let them reach the far side."},
    {Code::Runner, "Someone jumped the light", "Look left and right before moving off on green."},
    {Code::Door, "A parked car opened its door", "Leave a metre beside parked cars when you can."},
    {Code::Siren, "Ambulance behind you", "Signal, move aside where there is room, and stop if you need to."},
};
constexpr Words kGood[] = {
    {Code::YieldPed, "Gave way at a crossing", ""}, {Code::FullStop, "Complete stop", ""}, {Code::Gap, "Let someone in and kept your gap", ""},
    {Code::Tram, "Let the tram go first", ""},      {Code::Smooth, "A minute of smooth driving", ""},
};
constexpr Words kInfo[] = {
    {Code::RearEnded, "Someone touched your car", "Not your fault."},
    {Code::Arrived, "You have arrived", ""},
    {Code::Reroute, "New route", "Carry on, the directions have changed."},
    {Code::TrafficZone, "You entered the limited-traffic zone", ""},
};

template <std::size_t N>
const Words* find(const Words (&table)[N], Code c) {
  for (const Words& w : table)
    if (w.code == c) return &w;
  return nullptr;
}

bool describe(const Event& e, const City& city, Message& m) {
  m = {};
  m.t = e.t;
  m.speedKmh = e.speedKmh;
  m.law = e.kind == EventKind::Law;
  m.good = e.kind == EventKind::Good;
  m.others = e.kind == EventKind::Other;
  m.slip = e.kind == EventKind::Slip;
  if (e.code == Code::Note) {
    if (e.note < 0 || static_cast<std::size_t>(e.note) >= city.notes().size()) return false;
    const Note& n = city.notes()[static_cast<std::size_t>(e.note)];
    m.title = n.title;
    m.advice = n.text;
    return true;
  }
  CountryText here;
  if (say(city.country(), e, here)) {  // the words of the country the car is in
    m.title = here.title;
    m.advice = here.advice;
    if (*here.penalty) m.advice += std::string(" ") + here.penalty + ".";
    return true;
  }
  const Words* w = m.law ? find(kLaw, e.code) : m.slip ? find(kSlip, e.code) : m.good ? find(kGood, e.code) : e.kind == EventKind::Other ? find(kOther, e.code) : find(kInfo, e.code);
  if (!w) return false;
  m.title = w->title;
  m.advice = w->advice;
  return true;
}

// Beside the kerb, facing the traffic that travels along h. In the map data some lights sit in the middle of a junction,
// where every usual spot is asphalt: then take the closest clear spot to either side or on the far side of the junction,
// where the driver waiting at the line can still see it.
Placement kerbside(const City& city, double x, double y, double h, double width, double gap) {
  const double c = dm::cos(h), s = dm::sin(h), usual = width / 2 + gap;
  double bestX = x + s * usual, bestY = y - c * usual, best = 1e9;
  for (double on = 0; on <= 45 && on < best; on += 0.5)
    for (double more = 0; more <= 45 && on + more < best; more += 0.5)
      for (const double side : {1.0, -1.0}) {
        const double d = side * (usual + more), px = x + c * on + s * d, py = y + s * on - c * d;
        const double cost = on + more + (side < 0 ? 1 : 0);
        if (cost < best && city.offRoad(px, py) > gap * 0.6) { best = cost; bestX = px; bestY = py; }
      }
  return {simToUnreal(bestX, bestY), yawToUnreal(dm::wrap(h + dm::kPi))};
}

constexpr double kKerbHeight = 0.13;  // as in the scene builder

// On a bridge or in an underpass posts and signs stand as high as their road, not on the ground.
void heightsOfPosts(const City& city, std::vector<double>& lights, std::vector<double>& signs) {
  lights.assign(city.signals().size(), 0);
  signs.assign(city.yields().size(), 0);
  std::unordered_map<int64_t, std::vector<const Edge*>> raised;
  for (const Edge& e : city.edges()) {
    if (e.z.empty()) continue;
    raised[e.way->id].push_back(&e);
    for (const Edge::SignalAt& g : e.signals) lights[static_cast<std::size_t>(g.signal)] = e.zAt(g.s);
  }
  for (std::size_t i = 0; i < signs.size(); ++i) {
    const Yield& y = city.yields()[i];
    const auto on = raised.find(y.way);
    if (!y.sure || on == raised.end()) continue;
    double best = 6;
    for (const Edge* e : on->second)
      for (const Edge::YieldAt& g : e->yields) {
        const Pose p = e->at(g.s, 0);
        const double far = dm::hypot(p.x - y.x, p.y - y.y);
        if (far < best && dm::cos(p.h - y.h) > 0.7) { best = far; signs[i] = e->zAt(g.s); }
      }
  }
}

}  // namespace

Colour paint(Model m, double pick, bool milan) {
  struct Tin { Colour c; int share; };  // shares out of 100
  static constexpr Tin cars[] = {{{.66f, .66f, .64f}, 24}, {{.36f, .37f, .38f}, 14}, {{.19f, .195f, .20f}, 12}, {{.075f, .078f, .082f}, 11}, {{.010f, .010f, .012f}, 16}, {{.016f, .035f, .11f}, 6},
                                 {{.045f, .10f, .20f}, 4}, {{.30f, .012f, .012f}, 5}, {{.12f, .008f, .014f}, 2}, {{.30f, .26f, .19f}, 2}, {{.10f, .075f, .05f}, 1}, {{.018f, .06f, .035f}, 1}, {{.42f, .10f, .012f}, 1}, {{.20f, .27f, .30f}, 1}};
  static constexpr Tin vans[] = {{{.68f, .68f, .66f}, 74}, {{.30f, .31f, .32f}, 10}, {{.05f, .052f, .055f}, 5}, {{.02f, .05f, .16f}, 7}, {{.30f, .02f, .015f}, 4}};
  static constexpr Tin scooters[] = {{{.012f, .012f, .013f}, 32}, {{.60f, .60f, .58f}, 24}, {{.17f, .175f, .18f}, 18}, {{.28f, .012f, .012f}, 12}, {{.03f, .16f, .17f}, 8}, {{.02f, .05f, .18f}, 6}};
  const auto of = [pick](const auto& t) { double n = std::clamp(pick, 0.0, .999999) * 100; for (const Tin& x : t) if ((n -= x.share) < 0) return x.c; return t[0].c; };
  switch (m) {
    case Model::Taxi: return {.80f, .46f, .012f};
    case Model::TaxiMilan: return {.68f, .68f, .66f};
    case Model::Bus: return milan ? (pick < .6 ? Colour{.58f, .33f, .03f} : Colour{.05f, .22f, .10f}) : (pick < .6 ? Colour{.58f, .58f, .57f} : Colour{.035f, .13f, .30f});  // invented
    case Model::Trolleybus: return milan ? Colour{.05f, .22f, .10f} : Colour{.42f, .05f, .045f};  // invented
    case Model::Van: case Model::VanSmall: case Model::Lorry: return of(vans);
    case Model::Scooter: case Model::ScooterBox: return of(scooters);
    case Model::TramFront: case Model::TramMiddle: case Model::TramPower: case Model::TramRear: return pick < .7 ? Colour{.62f, .36f, .045f} : Colour{.03f, .11f, .07f};  // invented
    default: return of(cars);
  }
}

int DriveSession::Pool::take() {
  if (free.empty()) return used++;
  const int s = free.back();
  free.pop_back();
  return s;
}

namespace {
Message describe(const Tip& q) {
  Message m;
  m.title = q.law ? "Too close to a cyclist" : "Mirror distance";
  m.advice = q.text;
  m.law = q.law;
  m.slip = !q.law;
  m.t = q.t;
  m.speedKmh = static_cast<int>(dm::round(q.kmh));
  return m;
}
constexpr int kNarrowChoice = 1000;  // practice in narrow streets, behind the lessons of Lessons.cpp
const Lesson& practice(int index) {
  int n = 0;
  return index >= kNarrowChoice ? clearanceLessons(n)[index - kNarrowChoice] : lessons(n)[index];
}
}  // namespace

bool DriveSession::start(std::string_view text, const char* lessonId, int level, uint32_t seed, bool ride, std::string& error, file::Unpack unpack, std::string_view life, double density, const Realism& real) {
  *this = DriveSession();
  const Lesson* l = findLesson(lessonId);
  if (!l) { error = std::string("There is no lesson called ") + lessonId; return false; }
  auto city = std::make_unique<City>();
  if (file::isCityFile(text)) {
    file::CityFile packed;
    if (!unpack || !file::read(text, unpack, packed, true, error) || !city->load(packed, error)) return false;
  } else if (!city->load(text, error)) return false;
  SimOptions o = l->options(level, seed);
  o.autoDrive = ride;
  o.coach = !ride;
  o.keen = true;
  // A real square is full. How other drivers behave still depends on the level alone.
  static constexpr int cars[kLevels] = {0, 22, 38, 48, 60}, peds[kLevels] = {0, 16, 24, 30, 36};
  const int row = std::clamp(level, 1, kLevels) - 1;
  o.cars = cars[row];
  o.peds = peds[row];
  auto extra = std::make_unique<LifeFile>();
  std::string problem = "no file";
  if (!city->whole() && !life.empty() && unpack && extra->read(life, unpack, *city, problem)) {
    // Cars at the kerb and people on the pavement make a street look lived in and nobody has to deal with them, so there are plenty even
    // on a quiet level. The traffic is what a learner has to cope with: it grows with the level.
    static constexpr double traffic[kLevels] = {0, 0.6, 1.1, 1.25, 1.4}, crowd[kLevels] = {0, 1, 1.3, 1.4, 1.5};
    o.life = extra.get();
    o.density = density < 0 ? traffic[row] : std::min(density, 1.5);
    o.crowd = density < 0 ? crowd[row] : std::min(density, 1.5);
  }
  if (!city->whole()) {
    o.physics = real.physics;
    o.stress = std::clamp(real.drivers, 0, 4);
    const Land land = city->country().land;
    o.habits = land == Land::Romania ? Manners::Bucharest : land == Land::Italy ? Manners::Milan : land == Land::Portugal ? Manners::Lisbon : Manners::Any;
  }
  auto sim = std::make_unique<Sim>(*city, o);
  if (!sim->ok()) { error = "The lesson does not start on a road in this city file"; return false; }
  city_ = std::move(city);
  life_ = std::move(extra);
  lifeProblem_ = problem;
  sim_ = std::move(sim);
  if (!city_->whole()) {
    Clearance::Options watch;
    watch.speak = !ride;
    clearance_ = std::make_unique<Clearance>(*city_, watch);
  }
  lesson_ = l;
  ride_ = ride;
  static Land last = Land::None;
  from_ = last;
  last = land();

  lookAround();
  record();
  player_.was = player_.now;
  wasWheel_ = wheel_;
  buildViews();
  for (auto& [id, t] : cars_) t.fresh = true;  // nothing has been drawn yet
  for (auto& [id, t] : sections_) t.fresh = true;
  beginStretch();
  return true;
}

void DriveSession::lookAround() {
  lookedAt_ = sim_->window();
  const bool whole = city_->whole();
  const auto near = [&](double x, double y) { return whole || dm::hypot(x - lookedAt_.x, y - lookedAt_.y) < 420; };
  standing_.clear();
  posts_.clear();
  postSignal_.clear();
  signs_.clear();
  std::fill(std::begin(standingSlots_), std::end(standingSlots_), 0);
  const bool milan = city_->name() == "milano";
  for (const ActorPtr& a : sim_->parked()) {
    VehicleView v;
    v.id = a->id;
    v.model = modelFor(*a, milan);
    v.slot = standingSlots_[static_cast<int>(v.model)]++;
    v.at = {simToUnreal(a->x, a->y, a->z), yawToUnreal(a->h)};
    if (a->isStatic) {  // on the pavement, or half on it: every wheel on its own ground
      const double c = dm::cos(a->h), s = dm::sin(a->h);
      const auto ground = [&](double f, double r) { return city_->offRoad(a->x + c * f + s * r, a->y + s * f - c * r) > 0 ? kKerbHeight : 0; };
      const double fl = ground(1.3, -0.75), fr = ground(1.3, 0.75), rl = ground(-1.3, -0.75), rr = ground(-1.3, 0.75);
      v.at.cm.z += (fl + fr + rl + rr) / 4 * kCmPerMetre;
      v.at.pitchDeg = dm::atan2((fl + fr - rl - rr) / 2, 2.6) * 180 / dm::kPi;
      v.at.rollDeg = dm::atan2((fl + rl - fr - rr) / 2, 1.5) * 180 / dm::kPi;
    }
    v.paint = paint(v.model, a->colour, milan);
    v.own = ownNumber(*a, milan);
    v.length = a->length; v.width = a->width;
    standing_.push_back(v);
  }
  if (lightHeights_.size() != city_->signals().size() || signHeights_.size() != city_->yields().size()) heightsOfPosts(*city_, lightHeights_, signHeights_);
  for (std::size_t i = 0; i < city_->signals().size(); ++i) {
    const Signal& s = city_->signals()[i];
    if (s.tram || !near(s.x, s.y)) continue;
    const auto [it, isNew] = knownPosts_.try_emplace(static_cast<int>(i));
    if (isNew) {
      Placement p = kerbside(*city_, s.x, s.y, s.h, s.width, 0.7);
      p.cm.z += lightHeights_[i] * kCmPerMetre;
      // The arm reaches over the road only from the driver's right.
      const Vec3 at = simToUnreal(s.x, s.y), right = simToUnreal(dm::sin(s.h), -dm::cos(s.h));
      const bool onRight = (p.cm.x - at.x) * right.x + (p.cm.y - at.y) * right.y > 0;
      it->second = {p, onRight && s.width >= 9 && dm::hypot(p.cm.x - at.x, p.cm.y - at.y) < (s.width / 2 + 1) * kCmPerMetre};
    }
    posts_.push_back(it->second);
    postSignal_.push_back(static_cast<int>(i));
  }
  for (std::size_t i = 0; i < city_->yields().size(); ++i) {
    const Yield& y = city_->yields()[i];
    if (!y.sure || y.posted || !near(y.x, y.y)) continue;  // a sign nobody has recorded is not put up; most of the others stand in the tiles
    const auto [it, isNew] = knownSigns_.try_emplace(static_cast<int>(i));
    if (isNew) {
      it->second = {kerbside(*city_, y.x, y.y, y.h, y.width, 0.6), y.stop};
      it->second.at.cm.z += signHeights_[i] * kCmPerMetre;
    }
    signs_.push_back(it->second);
  }
}

void DriveSession::beginStretch() {
  const Player& P = sim_->player();
  began_ = {P.x, P.y, P.h};
  stretch_ = sim_->log().size();
  stretchT_ = sim_->time();
  if (clearance_) { clearance_->restart(); readTips_ = 0; }
  waiting_.clear();
  said_.clear();
  vanDue_ = false;
  saidT_ = -99;
}

void DriveSession::settle() {
  record();
  player_.was = player_.now;
  wasWheel_ = wheel_;
  buildViews();
}

void DriveSession::openChoices() {
  if (!sim_) return;
  choices_.clear();
  typed_.clear();
  choice_ = 0;
  const Player& P = sim_->player();
  int n = 0;
  const Place* p = places(city_->name().c_str(), n);
  for (int i = 0; i < n; ++i) {
    if (dm::hypot(p[i].x - P.x, p[i].y - P.y) < 90) continue;
    Choice c;
    c.name = p[i].name;
    c.detail = p[i].detail;
    c.index = i;
    City::Route r;
    if (P.edge && city_->route(P.edge, p[i].x, p[i].y, r)) {
      for (const Edge* e : r) c.metres += e->len;
      c.metres = dm::mx(50, c.metres - P.s - (r.back()->len - r.back()->project(p[i].x, p[i].y).s));
    }
    choices_.push_back(std::move(c));
  }
  std::stable_sort(choices_.begin(), choices_.end(), [](const Choice& a, const Choice& b) { return (a.metres > 0 ? a.metres : 1e9) < (b.metres > 0 ? b.metres : 1e9); });
  if (!city_->whole()) {  // more than the square
    // Well-known places all over the city, found by name like a typed street. The way there is worked out when one is chosen.
    static constexpr const char* kBucharest[] = {"Calea Dorobantilor", "Strada Radu Beller", "Piata Victoriei", "Piata Unirii", "Soseaua Kiseleff", "Bulevardul Camil Ressu", "Drumul Taberei"};
    static constexpr const char* kMilan[] = {"Corso di Porta Romana", "Piazza Cinque Giornate", "Corso Buenos Aires", "Piazzale Loreto", "Corso Sempione", "Viale Certosa", "Via Ripamonti"};
    const std::size_t from = choices_.size();
    const auto add = [&](const auto& names) {
      for (const char* name : names) {
        const auto found = city_->search(name, P.x, P.y, 1);
        if (found.empty() || found[0].metres < 150) continue;
        Choice c;
        c.name = found[0].name;
        char t[48];
        std::snprintf(t, sizeof t, "%.1f km in a straight line", found[0].metres / 1000);
        c.detail = t;
        c.index = -1;
        c.to = found[0].at;
        choices_.push_back(std::move(c));
      }
    };
    if (city_->name() == "milano") add(kMilan); else if (city_->name() == "bucuresti") add(kBucharest);
    std::stable_sort(choices_.begin() + static_cast<std::ptrdiff_t>(from), choices_.end(), [&P](const Choice& a, const Choice& b) { return dm::hypot(a.to.x - P.x, a.to.y - P.y) < dm::hypot(b.to.x - P.x, b.to.y - P.y); });
  }
  const Lesson* l = lessons(n);
  for (int i = 0; i < n; ++i) {
    if (city_->name() != l[i].city) continue;
    Choice c;
    c.name = l[i].title;
    c.detail = "Practice";
    c.practice = true;
    c.index = i;
    choices_.push_back(std::move(c));
  }
  l = clearanceLessons(n);
  for (int i = 0; i < n && !city_->whole(); ++i) {
    if (city_->name() != l[i].city) continue;
    Choice c;
    c.name = l[i].title;
    c.detail = "Practice: narrow street";
    c.practice = true;
    c.index = kNarrowChoice + i;
    choices_.push_back(std::move(c));
  }
  choosing_ = !choices_.empty();
}

void DriveSession::moveChoice(int by) {
  const int n = static_cast<int>(choices_.size());
  if (choosing_ && n > 0) choice_ = ((choice_ + by) % n + n) % n;
}

void DriveSession::type(char letter) {
  if (!sim_ || !choosing_) return;
  if (letter != '\b') typed_ += letter;
  else if (!typed_.empty()) typed_.pop_back();
  if (typed_.empty()) { openChoices(); return; }
  choices_.clear();
  choice_ = 0;
  const Player& P = sim_->player();
  for (const Found& f : city_->search(typed_, P.x, P.y)) {
    Choice c;
    c.name = f.name;
    char s[48];
    std::snprintf(s, sizeof s, "%.1f km from here in a straight line", f.metres / 1000);
    c.detail = s;
    c.index = -1;
    c.to = f.at;
    choices_.push_back(std::move(c));
  }
}

bool DriveSession::goToChoice() {
  if (!sim_ || !choosing_ || choices_.empty()) return false;
  const Choice& c = choices_[static_cast<std::size_t>(choice_)];
  int n = 0;
  Vec2 to;
  if (c.practice) {
    const Lesson& l = practice(c.index);
    const double h = l.startHeadingDeg * dm::kPi / 180;
    const City::Located at = city_->locate(l.startX, l.startY, h);
    if (!at.edge) return false;
    const Pose p = at.edge->at(at.p.s, at.edge->laneOff(0));
    sim_->standAt(p.x, p.y, p.h);
    to = {l.destX, l.destY};
  } else if (c.index < 0) {
    to = c.to;
  } else {
    const Place& p = places(city_->name().c_str(), n)[c.index];
    to = {p.x, p.y};
  }
  if (!sim_->setDestination(to.x, to.y)) return false;
  choosing_ = false;
  settle();
  beginStretch();
  return true;
}

bool DriveSession::standAt(double x, double y, double headingRad) {
  if (!sim_) return false;
  const City::Located at = city_->locate(x, y, headingRad);
  if (!at.edge) return false;
  const Pose p = at.edge->at(at.p.s, at.edge->laneOff(0));
  sim_->standAt(p.x, p.y, p.h);
  settle();
  beginStretch();
  if (choosing_) openChoices();  // the distances in the list
  return true;
}

bool DriveSession::driveAgain() {
  if (!sim_) return false;
  const Vec2 to = sim_->destination();
  sim_->standAt(began_.x, began_.y, began_.h);
  if (!sim_->setDestination(to.x, to.y)) return false;
  choosing_ = false;
  settle();
  beginStretch();
  return true;
}

// Notes where everything is after a step, keeping the step before for interpolation.
void DriveSession::record() {
  const Player& P = sim_->player();
  ++steps_;
  player_.was = player_.now;
  player_.now = {P.x, P.y, P.h};
  player_.wasZ = steps_ > 1 && dm::abs(P.z - player_.z) < 1 ? player_.z : P.z;
  player_.z = P.z;
  player_.wasDist = player_.dist;
  player_.dist += P.v * kStep;
  wasWheel_ = wheel_;
  wheel_ = P.wheel;
  wasRise_ = rise_;
  const double want = P.offRoad > 0.1 ? kKerbHeight : 0;
  rise_ += dm::clamp(want - rise_, -0.02, 0.02);  // climbs the kerb in about a tenth of a second

  const auto note = [this](std::unordered_map<int, Track>& map, Pool& pool, int id, Model model, const Pose& p, double z, double moved) {
    const auto [it, isNew] = map.try_emplace(id);
    Track& t = it->second;
    if (isNew) { t.slot = pool.take(); t.model = model; t.now = p; t.z = z; }
    t.was = dm::hypot(p.x - t.now.x, p.y - t.now.y) > 3 ? p : t.now;  // a jump is a jump, not a fast move
    t.now = p;
    t.wasZ = t.z;
    t.z = z;
    t.wasDist = t.dist;
    t.dist += moved;
    t.seen = steps_;
  };
  const auto car = [&](const ActorPtr& a) {
    if (a->kind == Kind::Tram) {
      noteTram(*a, [&](int id, Model m, const Pose& p) { note(sections_, pools_[static_cast<int>(m)], id, m, p, a->z, a->v * kStep); });
      return;
    }
    Model m = modelFor(*a, city_->name() == "milano");
    if (const auto known = cars_.find(a->id); known != cars_.end()) {
      m = known->second.model;
    } else {
      // A parked car that pulls out is the same car: it keeps its body, and its place at the kerb is empty.
      const Vec3 here = simToUnreal(a->x, a->y);
      const auto same = std::find_if(standing_.begin(), standing_.end(), [&](const VehicleView& v) { return dm::hypot(v.at.cm.x - here.x, v.at.cm.y - here.y) < 60; });
      if (same != standing_.end()) { m = same->model; standing_.erase(same); ++standingChanges_; }
    }
    note(cars_, pools_[static_cast<int>(m)], a->id, m, {a->x, a->y, a->h}, a->z, a->v * kStep);
  };
  if (!city_->whole() && (sim_->window().x != lookedAt_.x || sim_->window().y != lookedAt_.y)) { lookAround(); ++standingChanges_; }
  for (const ActorPtr& a : sim_->cars()) car(a);
  for (const ActorPtr& a : sim_->obstacles()) car(a);
  for (const PedPtr& p : sim_->pedestrians()) note(walkers_, peoplePool_, p->id, Model::Box, {p->x, p->y, p->h}, p->at.z, p->state == PedState::Walk ? p->speed * kStep : 0);
  for (const Passer& p : sim_->passers()) note(walkers_, peoplePool_, p.id, Model::Box, {p.x, p.y, p.h}, 0, p.walking ? p.speed * kStep : 0);

  for (auto it = cars_.begin(); it != cars_.end();)
    if (it->second.seen != steps_) { pools_[static_cast<int>(it->second.model)].give(it->second.slot); it = cars_.erase(it); } else ++it;
  for (auto it = sections_.begin(); it != sections_.end();)
    if (it->second.seen != steps_) { pools_[static_cast<int>(it->second.model)].give(it->second.slot); it = sections_.erase(it); } else ++it;
  for (auto it = walkers_.begin(); it != walkers_.end();)
    if (it->second.seen != steps_) { peoplePool_.give(it->second.slot); it = walkers_.erase(it); } else ++it;
}

// The place of a tram is its front axle, 1.2 m behind its nose; the rest hangs along the way the front has come (see Sim::body).
void DriveSession::noteTram(const Actor& a, const std::function<void(int, Model, const Pose&)>& section) const {
  constexpr int kSections = 5;
  static constexpr Model kinds[kSections] = {Model::TramFront, Model::TramMiddle, Model::TramPower, Model::TramMiddle, Model::TramRear};
  const double each = a.length / kSections;
  const auto behind = [&a](double back) {
    double x = a.x, y = a.y, h = a.h;
    if (back <= 0) return Vec2{x - dm::cos(h) * back, y - dm::sin(h) * back};
    for (std::size_t i = a.trail.size(); i-- > 0;) {
      const Pose& p = a.trail[i];
      const double l = dm::hypot(p.x - x, p.y - y);
      if (l >= back) return Vec2{x + (p.x - x) * back / l, y + (p.y - y) * back / l};
      back -= l;
      x = p.x; y = p.y; h = p.h;
    }
    return Vec2{x - dm::cos(h) * back, y - dm::sin(h) * back};
  };
  Vec2 front = behind(-1.2);
  for (int i = 0; i < kSections; ++i) {
    const Vec2 rear = behind((i + 1) * each - 1.2);
    section(a.id * 8 + i, kinds[i], {(front.x + rear.x) / 2, (front.y + rear.y) / 2, dm::atan2(front.y - rear.y, front.x - rear.x)});
    front = rear;
  }
}

Placement DriveSession::between(const Track& t, double f, double z) const {
  return {simToUnreal(lerp(t.was.x, t.now.x, f), lerp(t.was.y, t.now.y, f), lerp(t.wasZ, t.z, f) + z), yawToUnreal(turn(t.was.h, t.now.h, f))};
}

int DriveSession::tick(double seconds, const Inputs& in) {
  if (!sim_ || paused_) return 0;
  if (seconds > 0) pending_ = std::min(pending_ + seconds, 0.1);  // after a long hitch, slow down rather than jump
  int n = 0;
  while (pending_ >= kStep) {
    if (!ride_) {
      const double most = dm::clamp(1.05 - dm::abs(sim_->player().v) * 0.035, 0.45, 1);  // calmer steering at speed, as in the prototype
      sim_->setControls({in.steer * most, in.throttle, in.brake, in.horn});
    }
    sim_->step();
    if (clearance_) clearance_->step(*sim_);
    record();
    pending_ -= kStep;
    ++n;
  }
  buildViews();
  return n;
}

void DriveSession::buildViews() {
  const double f = pending_ / kStep, t = sim_->time();
  const bool on = blinkOn(t);
  const Player& P = sim_->player();
  ego_.at = between(player_, f, lerp(wasRise_, rise_, f));
  ego_.speedKmh = dm::abs(P.v) * 3.6;
  ego_.travelled = lerp(player_.wasDist, player_.dist, f);
  const double wheel = lerp(wasWheel_, wheel_, f);
  ego_.steeringWheelRad = wheel * 2.4;
  ego_.roadWheelRad = wheel * 0.6 / (1 + dm::sq(P.v / 10) * 0.9);  // the angle the core steers by
  ego_.throttle = P.throttle;
  ego_.brake = P.brake;
  ego_.braking = P.brake > 0.03;
  ego_.reverse = P.reverse;
  ego_.left = on && (P.hazard || P.indicator < 0);
  ego_.right = on && (P.hazard || P.indicator > 0);

  moving_.clear();
  const auto put = [&](const ActorPtr& a, std::unordered_map<int, Track>& map, int id) {
    const auto it = map.find(id);
    if (it == map.end()) return;
    Track& k = it->second;
    VehicleView v;
    v.id = id;
    v.model = k.model;
    v.slot = k.slot;
    v.fresh = k.fresh;
    k.fresh = false;
    v.at = between(k, f);
    v.travelled = lerp(k.wasDist, k.dist, f);
    v.paint = paint(k.model, a->colour, city_->name() == "milano");
    v.own = ownNumber(*a, city_->name() == "milano");
    v.braking = a->braking;
    v.left = on && (a->hazard || a->indicator < 0);
    v.right = on && (a->hazard || a->indicator > 0);
    v.length = a->length;
    v.width = a->width;
    v.height = 1.6;
    moving_.push_back(v);
  };
  const auto add = [&](const ActorPtr& a) {
    if (a->kind == Kind::Tram) for (int i = 0; i < 5; ++i) put(a, sections_, a->id * 8 + i);
    else put(a, cars_, a->id);
  };
  for (const ActorPtr& a : sim_->cars()) add(a);
  for (const ActorPtr& a : sim_->obstacles()) add(a);

  people_.clear();
  for (const PedPtr& p : sim_->pedestrians()) {
    const auto it = walkers_.find(p->id);
    if (it == walkers_.end()) continue;
    PersonView v;
    v.id = p->id;
    v.slot = it->second.slot;
    v.at = between(it->second, f, kKerbHeight * dm::clamp(city_->offRoad(p->x, p->y) / 0.25, 0, 1));  // up the kerb with the last step
    v.coat = paint(Model::Hatchback, p->colour);
    v.walking = p->state == PedState::Walk;
    v.stride = lerp(it->second.wasDist, it->second.dist, f);
    people_.push_back(v);
  }
  for (const Passer& p : sim_->passers())
    if (const auto it = walkers_.find(p.id); it != walkers_.end()) people_.push_back({p.id, it->second.slot, between(it->second, f, kKerbHeight), paint(Model::Hatchback, p.colour), p.walking, lerp(it->second.wasDist, it->second.dist, f)});
}

void DriveSession::indicate(int dir) {
  if (sim_) sim_->setIndicator(sim_->player().indicator == dir ? 0 : dir);
}
bool DriveSession::toggleReverse() { return sim_ && sim_->setReverse(!sim_->player().reverse); }
void DriveSession::toggleHazard() {
  if (sim_) sim_->setHazard(!sim_->player().hazard);
}

Light DriveSession::light(int post) const { return sim_->signal(postSignal_[static_cast<std::size_t>(post)]).colour; }

double DriveSession::limitKmh() const { return sim_ && sim_->player().edge ? sim_->player().edge->limitKmh : 50; }

Nav DriveSession::nav() const {
  Nav n;
  if (!sim_) return n;
  const Guide g = sim_->guide();
  if (!g.valid) return n;
  n.valid = true;
  n.metres = static_cast<int>(g.dist > 95 ? dm::round(g.dist / 50) * 50 : dm::mx(0, dm::round(g.dist / 10) * 10));
  if (g.end) { n.text = "Destination"; return n; }
  n.text = g.angle > 2.4 ? "Turn back left" : g.angle > 0.6 ? "Left" : g.angle < -2.4 ? "Turn back right" : g.angle < -0.6 ? "Right" : "Straight on";
  if (g.onto && !g.onto->name.empty()) n.text += ", " + plainText(g.onto->name);
  return n;
}

// The words for an event. Two need more than the event itself: why somebody honked, and notes of the map that no driver needs to hear.
bool DriveSession::words(const Event& e, Message& m) const {
  if (!describe(e, *city_, m)) return false;
  if (e.code == Code::Note) {
    struct Better { const char* was; const char* title; const char* advice; };  // the same places, said for somebody at the wheel
    static constexpr Better table[] = {
        {"Five lanes feed six", nullptr, nullptr},  // about the map, not about driving
        {"Same trap from the other side", "Do not turn left too early", "First cross the northbound side, then turn left to go south. Turning at once leads against one-way traffic."},
        {"The left arrow with no left", "Not into the first road on the left", "It is one-way towards you. Go straight over it and turn left at the next one."},
        {"This lane runs out", "The inside lane ends", "Use the middle or the right lane: the inside one runs into oncoming traffic. If you are in it, give way and move right."}};
    for (const Better& q : table)
      if (m.title == q.was) {
        if (!q.title) return false;
        m.title = q.title;
        m.advice = q.advice;
      }
    return true;
  }
  if (e.code == Code::Honk && sim_->drivers()) {
    const auto& all = sim_->drivers()->events();
    for (auto k = all.rbegin(); k != all.rend() && k->t > e.t - 0.5; ++k) {
      if (k->act != Act::Honk || !k->atLearner || k->t > e.t + 0.5) continue;
      if (k->learnerIsRight) { m.title = "Honked at, but you are right"; m.advice = "You have to wait here. Stay until the way is clear."; }
      else if (k->reason == Reason::Green) m.advice = "The light is green. Look left and right, then go.";
      else if (k->reason == Reason::FreeJunction) m.advice = "It is information, not an order. Look both ways once more. If it is clear, go.";
      else if (k->reason == Reason::Slow) m.advice = "You are far below the limit. If the road is free, speed up gently.";
      else if (k->reason == Reason::Stands) m.advice = "You are standing in the lane. If nothing is in your way, go on. If you need time, hazard lights on.";
      break;
    }
  }
  return true;
}

// The double-parked van: said when it can be seen and there is still time to act, not when it was put there.
bool DriveSession::vanAhead(bool& gone) const {
  const Player& P = sim_->player();
  gone = true;
  for (const ActorPtr& o : sim_->obstacles()) {
    const double dx = o->x - P.x, dy = o->y - P.y, f = dx * dm::cos(P.h) + dy * dm::sin(P.h), l = dx * dm::sin(P.h) - dy * dm::cos(P.h);
    if (f < 0 || f > 150 || dm::abs(l) > 5 + f * 0.25) continue;
    gone = false;
    if (P.v > 1.5 && f > 8 && f < dm::mx(25, P.v * 5) && dm::abs(l) < 5.5) return true;
  }
  return false;
}

void DriveSession::consider(const Message& m, EventKind kind, Code code) {
  Waiting w{m, 1, 420};
  if (kind == EventKind::Law || code == Code::RearEnded) { w.rank = 3; w.least = 45; }
  else if (kind == EventKind::Info) { w.rank = 2; w.least = code == Code::Note ? 0 : code == Code::Reroute ? 90 : 20; }
  else if (kind == EventKind::Slip) w.least = 180;
  else if (kind == EventKind::Good) { w.rank = 0; w.least = 420; }
  if (code == Code::Speed10) {  // "a little fast" while slowing down after "over the limit" is the same news again
    const double now = sim_->time();
    for (const Event& e : sim_->log())
      if (now - e.t < 45 && (e.code == Code::Speed40 || e.code == Code::Speed60 || (e.code == Code::Speed10 && e.kind == EventKind::Law && !m.law))) return;
  }
  if (code == Code::Missed) std::erase_if(waiting_, [](const Waiting& q) { return q.m.title == "New route"; });  // the same news twice
  waiting_.push_back(std::move(w));
}

bool DriveSession::takeMessages(std::vector<Message>& out) {
  out.clear();
  if (!sim_) return false;
  const auto& log = sim_->log();
  Message m;
  for (; read_ < log.size(); ++read_) {
    const Event& e = log[read_];
    if (!words(e, m)) continue;
    if (e.code == Code::Parked && e.kind == EventKind::Other && !city_->whole()) { van_ = m; vanDue_ = true; }
    else consider(m, e.kind, e.code);
  }
  const double now = sim_->time();
  if (vanDue_) {
    bool gone = false;
    if (vanAhead(gone)) { van_.t = now; consider(van_, EventKind::Other, Code::Parked); vanDue_ = false; }
    else if (gone && now - van_.t > 3) vanDue_ = false;
  }
  if (clearance_)
    for (; readTips_ < clearance_->tips().size(); ++readTips_) {
      const Tip& q = clearance_->tips()[readTips_];
      waiting_.push_back({describe(q), q.law ? 3 : 1, q.law ? 45.0 : 60.0});
    }
  // Old news is no help any more; what was said a short while ago neither. An offence may wait a little longer for its turn.
  std::erase_if(waiting_, [&](const Waiting& w) {
    if (now - w.m.t > (w.rank == 3 ? 9 : w.rank == 2 ? 6 : 2.5)) return true;
    return std::any_of(said_.begin(), said_.end(), [&](const auto& q) { return q.first == w.m.title && now - q.second < w.least; });
  });
  if (waiting_.empty()) return false;
  const auto best = std::max_element(waiting_.begin(), waiting_.end(), [](const Waiting& a, const Waiting& b) { return a.rank < b.rank; });
  // Only one is on the screen. Leave the last one time to be read: three words of comfort never push an offence away.
  const double read = best->rank == 3 ? (saidRank_ == 3 ? 4.5 : 1.5) : best->rank == 2 ? 5 : best->rank == 1 ? 9 : 20;
  if (now - saidT_ < read) return false;
  Message show = best->m;
  show.t = now;
  saidRank_ = best->rank;
  saidT_ = now;
  waiting_.erase(best);
  const auto was = std::find_if(said_.begin(), said_.end(), [&](const auto& q) { return q.first == show.title; });
  if (was != said_.end()) was->second = now; else said_.push_back({show.title, now});
  out.push_back(std::move(show));
  return true;
}

std::vector<Message> DriveSession::everything() const {
  std::vector<Message> out;
  if (!sim_) return out;
  Message m;
  for (std::size_t i = stretch_; i < sim_->log().size(); ++i) {
    const Event& e = sim_->log()[i];
    if (e.code == Code::Note || e.code == Code::Reroute || e.code == Code::Arrived || e.code == Code::Cleared) continue;
    if (ride_ && (e.kind == EventKind::Law || e.kind == EventKind::Slip || e.kind == EventKind::Good)) continue;  // the robot drove, not the learner
    if (words(e, m)) { m.t -= stretchT_; out.push_back(m); }
  }
  if (clearance_) {
    for (const Tip& q : clearance_->tips()) { out.push_back(describe(q)); out.back().t -= stretchT_; }
    std::stable_sort(out.begin(), out.end(), [](const Message& a, const Message& b) { return a.t < b.t; });
  }
  return out;
}

std::vector<Message> DriveSession::debrief() const {
  std::vector<Message> out;
  std::vector<int> times;
  for (Message& m : everything()) {
    const auto same = std::find_if(out.begin(), out.end(), [&](const Message& q) { return q.title == m.title && q.law == m.law; });
    if (same != out.end()) ++times[static_cast<std::size_t>(same - out.begin())];
    else { out.push_back(std::move(m)); times.push_back(1); }
  }
  for (std::size_t i = 0; i < out.size(); ++i)
    if (times[i] > 1) out[i].title += " (" + std::to_string(times[i]) + " times)";
  return out;
}

std::string DriveSession::debriefSummary() const {
  int law = 0, good = 0, other = 0, slip = 0;
  for (const Message& m : everything()) { law += m.law; good += m.good; other += m.others; slip += m.slip; }
  if (law + slip + other == 0) return ride_ ? "Nothing awkward happened on this ride." : "A clean drive, and nobody bothered you.";
  char s[160];
  if (ride_) std::snprintf(s, sizeof s, "You watched %d local habit%s. Now try the same street yourself.", other, other == 1 ? "" : "s");
  else if (law + slip == 0) std::snprintf(s, sizeof s, "A clean drive. Other people did %d awkward thing%s and you dealt with them.", other, other == 1 ? "" : "s");
  else std::snprintf(s, sizeof s, "%d offence%s, %d smaller mistake%s, %d caused by other people, %d done well.", law, law == 1 ? "" : "s", slip, slip == 1 ? "" : "s", other, good);
  return s;
}

std::string plainText(std::string_view s) {
  struct Pair { const char* from; char to; };
  static constexpr Pair table[] = {{"ă", 'a'}, {"â", 'a'}, {"î", 'i'}, {"ș", 's'}, {"ş", 's'}, {"ț", 't'}, {"ţ", 't'}, {"Ă", 'A'}, {"Â", 'A'}, {"Î", 'I'},
                                   {"Ș", 'S'}, {"Ş", 'S'}, {"Ț", 'T'}, {"Ţ", 'T'}, {"é", 'e'}, {"è", 'e'}, {"à", 'a'}, {"ò", 'o'}, {"ù", 'u'}, {"ì", 'i'},
                                   {"’", '\''}, {"“", '"'}, {"”", '"'}, {"–", '-'}};
  std::string out;
  for (std::size_t i = 0; i < s.size();) {
    if (static_cast<unsigned char>(s[i]) < 0x80) { out += s[i++]; continue; }
    std::size_t len = 1;
    while (i + len < s.size() && (static_cast<unsigned char>(s[i + len]) & 0xC0) == 0x80) ++len;
    const std::string_view c = s.substr(i, len);
    for (const Pair& p : table)
      if (c == p.from) { out += p.to; break; }
    i += len;
  }
  return out;
}

}  // namespace citybridge
