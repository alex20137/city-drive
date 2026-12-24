// Setup, the step loop, the learner's car and contact.
#include "SimShared.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

// Code::Door is left out until the picture can show an opening door. The director still knows how to stage it.
const Level& level(int n) {
  static const Level levels[kLevels] = {
      {0, 0, 0, 0, {}},
      {12, 5, 0.1, 0, {}},
      {26, 12, 0.35, 32, {Code::Filter, Code::Parked, Code::Cutin}},
      {38, 18, 0.6, 19, {Code::Filter, Code::Parked, Code::Cutin, Code::Tail, Code::Honk, Code::Jay}},
      {48, 24, 0.85, 12, {Code::Filter, Code::Parked, Code::Cutin, Code::Tail, Code::Honk, Code::Jay, Code::Runner, Code::Siren, Code::Cutin}},
  };
  return levels[n < 1 ? 0 : n > kLevels ? kLevels - 1 : n - 1];
}

const char* name(Kind k) {
  static const char* const names[] = {"player", "car", "taxi", "van", "bus", "scooter", "bike", "tram", "siren", "parked"};
  return names[static_cast<int>(k)];
}
const char* name(EventKind k) {
  static const char* const names[] = {"law", "other", "good", "info", "slip"};
  return names[static_cast<int>(k)];
}
const char* name(Code c) {
  static const char* const names[] = {"red", "amber", "stop", "ped", "speed10", "speed40", "speed60", "wrong", "signal", "follow", "block", "horn",
                                      "tram", "tramway", "kerb", "crash", "rearended", "arrived", "reroute", "cleared", "ztl", "note", "cutin", "tail",
                                      "honk", "filter", "parked", "jay", "runner", "door", "siren", "yieldped", "fullstop", "gap", "smooth",
                                      "arrow", "lanesignal", "cutup", "giveway", "zebra", "missed", "between", "hesitate", "slow", "blinker", "harsh", "cyclist", ""};
  return names[static_cast<int>(c)];
}

Sim::Sim(const City& city, const SimOptions& o)
    : city_(city), cfg_(&citydrive::level(o.level)), rng_(o.seed), keen_(o.keen || !city.whole()), auto_(o.autoDrive), level_(o.level < 1 ? 1 : o.level > kLevels ? kLevels : o.level), t_(o.startTime),
      player_(std::make_shared<Player>()) {
  cooldown_.assign(5 * static_cast<std::size_t>(Code::Count), -99.0);
  crossingPeds_.resize(city.crossings().size());
  ends_.resize(city.crossings().size());
  layRails();
  if (keen_ && city.country().land != Land::None) {
    land_ = &city.country();
    waitSeen_.assign(city.crossings().size(), -99);
    waitWho_.assign(city.crossings().size(), 0);
    own_ = *cfg_;
    if (const auto& staged = land_->habits.events[level_ - 1]; !staged.empty()) own_.events = staged;
    cfg_ = &own_;
  }
  yieldMin_.assign(city.yields().size(), 99);
  yieldSeen_.assign(city.yields().size(), 0);
  noteTold_.assign(city.notes().size(), 0);
  Player& P = *player_;
  P.kind = Kind::Player;
  P.length = 4.0;
  P.width = 1.75;
  P.heldAt = 0;
  const City::Located loc = city.locate(o.start.x, o.start.y, o.startHeadingDeg * dm::kPi / 180);
  if (!loc.edge) return;
  const Edge& e = *loc.edge;
  const Pose p = e.at(loc.p.s, e.laneOff(std::clamp(o.startLane, 0, e.lanes - 1)));
  P.x = p.x; P.y = p.y; P.h = p.h;
  P.edge = &e;
  P.s = loc.p.s;
  if (o.hasDest) {
    hasDest_ = true;
    dest_ = o.dest;
    if (!city.whole()) city.field(dest_.x, dest_.y, field_);
    City::Route r;
    if (findRoute(e, P.s, r)) route_ = std::make_shared<const City::Route>(std::move(r));
  }
  wantCars_ = o.cars < 0 ? cfg_->cars : o.cars;
  wantPeds_ = o.peds < 0 ? cfg_->peds : o.peds;
  coaching_ = o.coach;
  if (!city_.whole()) {
    density_ = o.density;
    life_ = o.life && o.life->carsOf.size() == city.edges().size() + 1 ? o.life : nullptr;
    if (life_ && o.crowd > 0) crowd_ = std::make_unique<Crowd>(*life_, o.crowd);
  }
  if (o.stress > 0) drivers_ = std::make_unique<Drivers>(o.stress, o.habits, o.seed);
  if (o.physics) { car_ = std::make_unique<Vehicle>(); car_->setup = o.vehicle; road_ = o.road; }
  nextEvent_ = cfg_->every > 0 ? 14 : 1e9;
  if (city_.whole()) { city_.everything(win_); parkCars(); } else moveWindow(true);
  for (int i = 0; i < wantCars_; ++i) spawn(true);
  nearby_.push_back(player_);
  nearby_.insert(nearby_.end(), cars_.begin(), cars_.end());
  nearbyCars_ = cars_.size();
  for (int i = 0; i < wantPeds_; ++i) addPed(Birth::Arriving);  // the street is already alive when the drive begins
  for (int i = 0; i < wantPeds_ / 2; ++i) addPed(Birth::Leaving);
  ok_ = true;
}

void Sim::setControls(const Controls& c) {
  // A badly calibrated pedal or wheel can report "not a number"; one such frame would freeze the steering for good.
  const auto pedal = [](double v, double low) { return v == v ? dm::clamp(v, low, 1) : 0.0; };
  player_->steer = pedal(c.steer, -1);
  player_->throttle = pedal(c.throttle, 0);
  player_->brake = pedal(c.brake, 0);
  player_->horn = c.horn;
  pedals_ = c;
  pedals_.clutch = pedal(c.clutch, 0);
}
void Sim::setIndicator(int dir) { player_->indicator = dir < 0 ? -1 : dir > 0 ? 1 : 0; }
bool Sim::setReverse(bool reverse) {
  if (dm::abs(player_->v) >= 0.8) return false;
  player_->reverse = reverse;
  return true;
}

bool Sim::emit(EventKind k, Code c, double cooldown, const Event* extra) {
  double& last = cooldown_[static_cast<std::size_t>(k) * static_cast<std::size_t>(Code::Count) + static_cast<std::size_t>(c)];
  if (t_ - last < cooldown) return false;
  if (keen_ && (c == Code::Kerb || (c == Code::Crash && extra && extra->hit == Hit::Wall))) {  // wedged in against a wall: that is one mistake, not one every nine seconds
    Stuck& s = stuck_[c == Code::Kerb];
    const bool same = t_ - s.t < 60 && within(player_->x - s.x, player_->y - s.y, 15);
    s.t = t_;
    if (same) return false;
    s.x = player_->x; s.y = player_->y;
  }
  last = t_;
  Event e = extra ? *extra : Event();
  e.t = t_; e.kind = k; e.code = c;
  e.x = player_->x; e.y = player_->y;
  e.speedKmh = static_cast<int>(dm::round(player_->v * 3.6));
  log_.push_back(e);
  if (k == EventKind::Law || k == EventKind::Slip) ++bad_;
  if (k == EventKind::Good) ++good_;
  return true;
}

// Through a whole city the way to the destination is known from everywhere, so leaving the route costs no search.
bool Sim::findRoute(const Edge& e, double s, City::Route& out) const {
  if (city_.whole()) return city_.route(&e, dest_.x, dest_.y, out);
  const Projection q = e.project(dest_.x, dest_.y);
  const uint32_t lanes = &e == player_->edge ? City::spread(1u << std::min(lane(), 31), e.len - s, e.lanes) : ~0u;
  return city_.drivable(field_, &e, lanes, out, q.d < 5 && q.s < s - 5, missed_);
}

int Sim::routeFind(const Edge* e, int from) const {
  for (std::size_t i = uz(from); i < route_->size(); ++i)
    if ((*route_)[i] == e) return static_cast<int>(i);
  return -1;
}

int Sim::advance(double seconds) {
  if (seconds > 0) pending_ = dm::mn(pending_ + seconds, 0.1);  // after a long hitch, slow down rather than jump
  int n = 0;
  while (pending_ >= kStep) { step(); pending_ -= kStep; ++n; }
  return n;
}

void Sim::step() {
  if (!ok_) return;
  constexpr double dt = kStep;
  t_ += dt;
  Player& P = *player_;
  if (auto_) autopilot(dt);
  drive(dt);
  if (!city_.whole()) moveWindow(false);
  nearby_.clear();
  nearby_.push_back(player_);
  nearby_.insert(nearby_.end(), cars_.begin(), cars_.end());
  nearby_.insert(nearby_.end(), statics_.begin(), statics_.end());
  nearbyCars_ = cars_.size();
  predict();
  const bool held = P.signal.valid && P.signal.light != Light::Green;
  P.red = held ? P.signal.dist : 1e9;
  if (dm::abs(P.v) > 0.5 || (held && P.signal.dist < 18)) P.heldAt = t_;
  if (keen_ && lead_ && leadGap_ < 9 && lead_->v < 1) P.heldAt = dm::mx(P.heldAt, lead_->heldAt);  // in a queue at a light, however long
  if (keen_ && P.edge) {  // the others see whether the learner has to give way
    P.sign = 1e9;
    pathAhead(30, [&P](const Edge& e, double b) { for (const auto& y : e.yields) if (b + y.s - 2 > -1) P.sign = dm::mn(P.sign, b + y.s - 2); });
  }
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);
  for (const ActorPtr& ptr : cars_) {
    Actor& c = *ptr;
    if (c.goneAt != 0 && t_ > c.goneAt) { c.dead = true; continue; }
    c.tick -= dt;
    if (c.tick <= 0) { think(c, 0.1 - c.tick); c.tick = 0.1; }  // drivers decide ten times a second
    move(c, dt);
    const double dx = c.x - P.x, dy = c.y - P.y;
    if ((c.kind != Kind::Tram || !city_.whole()) && dm::hypot(dx, dy) > (c.kind == Kind::Tram ? 330 : 270)) c.dead = true;
    if (c.v < 0.3 && t_ - c.heldAt > 4) {
      c.stuckFor += dt;
      if (c.leadId == 0 && c.stuckFor > 9 && dm::abs(P.v) < 0.5 && (dm::cos(c.h - P.h) < 0.6 || (!city_.whole() && dm::abs(dx * ps - dy * pc) > 1.2)) && !(c.freeUntil > t_) && c.backing <= 0 && !(c.holdUntil > t_)) getRound(c);
      if (!city_.whole() && c.stuckFor > 3 && inKnot(c)) { c.slipUntil = t_ + 5; c.stuckFor = 0; }
      if (c.stuckFor > 16) {
        const double d = dm::hypot(dx, dy), f = dx * pc + dy * ps;
        if (d > 70 || (f < -8 && d > 22)) c.dead = true;
      }
    } else if (c.v > 1.5) {
      c.stuckFor = 0;
    }
  }
  if (!city_.whole()) loosen();
  cars_.erase(std::remove_if(cars_.begin(), cars_.end(), [](const ActorPtr& c) { return c->dead; }), cars_.end());
  const auto n = std::count_if(cars_.begin(), cars_.end(), [](const ActorPtr& c) { return c->kind != Kind::Tram; });
  if (n < wantCars_ && rng_.next() < dt * 3) spawn(false);
  tramT_ -= dt;
  const auto& starts = city_.tramStarts();
  if (!city_.whole()) {  // a tram comes in from out of sight
    if (tramT_ < 0 && !win_.trams.empty() && level_ > 1) {
      tramT_ = 0.5;
      const Edge& e = city_.tramEdges()[uz(win_.trams[static_cast<std::size_t>(dm::floor(rng_.next() * static_cast<double>(win_.trams.size())))])];
      const Pose a = e.at(1);
      const double d = dm::hypot(a.x - P.x, a.y - P.y);
      if (d > 170 && d < 290 && dm::cos(a.h - dm::atan2(P.y - a.y, P.x - a.x)) > 0 && isFree(a.x, a.y, 35)) { tramT_ = 38 + rng_.next() * 25; add(Kind::Tram, &e, 1, 0)->off = 0; }
    }
  } else if (tramT_ < 0 && !starts.empty() && level_ > 1) {
    tramT_ = 38 + rng_.next() * 25;
    const Edge* e = starts[static_cast<std::size_t>(dm::floor(rng_.next() * static_cast<double>(starts.size())))];
    const Pose a = e->at(1);
    if (isFree(a.x, a.y, 35)) add(Kind::Tram, e, 1, 0)->off = 0;
  }
  walk(dt);
  if (crowd_) crowd_->step(dt, P);
  if (drivers_) { drivers_->direct(*this, dt); drivers_->step(*this, dt); } else direct(dt);
  events();
  contact();
  watch(dt);
  if (coaching_) coach(dt);
}

// --- the learner's car ------------------------------------------------------------------

void Sim::drive(double dt) {
  if (car_) { driveBody(dt); return; }
  Player& P = *player_;
  const double grip = sett_ ? 0.78 : 1;
  P.wheel += dm::clamp(P.steer - P.wheel, -3.2 * dt, 3.2 * dt);
  const double creep = P.parked ? 0 : 1.5;
  double a;
  if (P.brake > 0.03) a = -8.2 * grip * P.brake * dm::sign(P.v != 0 ? P.v : 1);
  else if (P.throttle > 0.02) a = (P.reverse ? -2.2 : 3.3) * P.throttle * (1 - dm::mn(1, dm::abs(P.v) / 38));
  else a = dm::abs(P.v) < creep ? (P.reverse ? -0.9 : 0.9) : -dm::sign(P.v) * (0.45 + dm::abs(P.v) * 0.035);
  if (P.throttle > 0.05) P.parked = false;
  const double v0 = P.v;
  P.v += a * dt;
  if (P.brake > 0.03 && v0 * P.v <= 0) P.v = 0;
  if (!P.reverse && P.v < 0 && P.brake <= 0.03) P.v = dm::mn(0, P.v + 3 * dt);
  P.v = dm::clamp(P.v, -5, 38);
  P.ax = (P.v - v0) / dt;
  const double st = P.wheel * 0.6 / (1 + dm::sq(P.v / 10) * 0.9), ox = P.x, oy = P.y;
  P.yaw = P.v / 2.5 * dm::tan(st);
  P.h = dm::wrap(P.h - P.yaw * dt);
  const double c = dm::cos(P.h), s = dm::sin(P.h);
  P.x += c * P.v * dt;
  P.y += s * P.v * dt;
  P.dist += dm::abs(P.v) * dt;
  const double way = dm::sign(P.v != 0 ? P.v : 1);
  if (city_.insideBuilding(P.x + c * 2 * way, P.y + s * 2 * way)) {
    P.x = ox; P.y = oy;
    if (dm::abs(P.v) > 1) { Event e; e.hit = Hit::Wall; emit(EventKind::Law, Code::Crash, 9, &e); }
    P.v = 0;
  }
  P.offRoad = city_.offRoad(P.x, P.y, P.z);
  if (P.offRoad > kerbFrom()) {
    if (P.v > 4) P.v -= 9 * dt;
    emit(EventKind::Law, Code::Kerb, 12);
  }
}

// From how far beyond the asphalt of the map it is the pavement. The map draws roads as bands: where a wide one runs into a narrow one the lane itself
// leads over the step for a few metres, and the inner side of a corner has no rounding, although every real kerb has one.
double Sim::kerbFrom() const {
  constexpr double usual = 0.35;
  const Player& P = *player_;
  if (!P.edge || P.offRoad <= usual || city_.whole()) return usual;
  const Edge& e = *P.edge;
  double from = usual;
  const auto join = [&](const Pose& end, double width, double turn) {
    const double l = dm::abs((P.x - end.x) * dm::sin(end.h) - (P.y - end.y) * dm::cos(end.h));
    if (dm::abs(turn) > 0.6) from = dm::mx(from, 1.3);  // a kerb of 6 m radius lies up to 1.8 m behind the corner of the bands
    else if (l < width / 2 + 0.3) from = 1e9;
  };
  if (P.s < 22) for (const Edge* q : city_.into(e.from)) if (!q->tram) join(q->at(q->len), q->width, dm::wrap(e.hd[0] - q->endHeading()));
  if (e.len - P.s < 22) for (const Edge* q : e.next) join(q->at(0), q->width, dm::wrap(q->hd[0] - e.endHeading()));
  return from;
}

// Seen along the road, who is moving sideways towards the other one, the learner or this vehicle?
bool Sim::learnerCame(const Actor& o) const {
  const Player& P = *player_;
  const double h = P.edge->at(P.s).h, side = (o.x - P.x) * dm::sin(h) - (o.y - P.y) * dm::cos(h) < 0 ? 1 : -1;  // 1: it is on the left
  const double mine = P.v * dm::sin(dm::wrap(P.h - h)) * side, his = -o.v * dm::sin(dm::wrap(o.h - h)) * side;
  if (dm::abs(mine - his) < 0.3) return (o.x - P.x) * dm::cos(h) + (o.y - P.y) * dm::sin(h) > 0;  // both or neither: the one behind can see it
  return mine > his;
}

void Sim::contact() {
  Player& P = *player_;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);
  for (std::size_t i = 1; keen_ && i <= nearbyCars_; ++i) {  // who came into whose way, and did that leave the other one room to react?
    Actor& o = *nearby_[i];
    const Pose road = P.edge->at(P.s);
    const Rel r(o.x - P.x, o.y - P.y, dm::cos(road.h), dm::sin(road.h));
    const bool in = dm::abs(r.f) < 20 && dm::abs(r.l) < (P.width + o.width) / 2 && dm::cos(dm::wrap(o.h - P.h)) > 0.5;
    if (in && !o.inLine) {
      const double closing = dm::mx(0, r.f > 0 ? P.v - o.v : o.v - P.v);
      o.metAt = t_;
      o.metByLearner = learnerCame(o);
      o.metShort = dm::abs(r.f) - (P.length + o.length) / 2 < 0.3 + closing * 0.8 + closing * closing / 9;
    }
    o.inLine = in;
  }
  Vec2 mine[3];
  for (int i = 0; i < 3; ++i) { const double k = (i - 1) * 1.25; mine[i] = {P.x + pc * k, P.y + ps * k}; }
  const auto touches = [&mine](double x, double y, double r) {
    for (const Vec2& q : mine)
      if (within(q.x - x, q.y - y, 0.82 + r)) return true;
    return false;
  };
  Actor* hit = nullptr;
  Actor person;  // stands in for a pedestrian
  bool ped = false;
  const auto test = [&](const ActorPtr& ptr) {
    Actor& o = *ptr;
    if (ptr == player_ || (keen_ ? o.goneAt != 0 : o.freeUntil > t_) || dm::abs(o.z - P.z) > 3 || dm::hypot(o.x - P.x, o.y - P.y) > o.length + 5) return false;
    if (!o.trail.empty() && o.length > 8) {
      body(o, bodyScratch_);
      for (const Pose& q : bodyScratch_)
        if (touches(q.x, q.y, o.width / 2 - 0.12)) { hit = &o; return true; }
      return false;
    }
    const double k = dm::mx(0, o.length / 2 - o.width / 2), r = o.width / 2 - 0.1, c = dm::cos(o.h), s = dm::sin(o.h);
    for (const double d : {-k, 0.0, k})
      if (touches(o.x + c * d, o.y + s * d, r)) { hit = &o; return true; }
    return false;
  };
  for (const ActorPtr& o : nearby_)
    if (test(o)) break;
  if (!hit) eachParkedNear(P.x, P.y, test);
  if (!hit)
    for (const PedPtr& q : peds_)
      if ((q->stage == PedStage::Cross || P.offRoad > 0.35) && touches(q->x, q->y, 0.15)) { person.x = q->x; person.y = q->y; hit = &person; ped = true; break; }
  if (!hit && crowd_ && P.offRoad > 0.35 && (crowd_->touches(P.x + pc * 1.25, P.y + ps * 1.25, 0.95) || crowd_->touches(P.x, P.y, 0.95) || crowd_->touches(P.x - pc * 1.25, P.y - ps * 1.25, 0.95))) { person.x = P.x + pc * 2; person.y = P.y + ps * 2; hit = &person; ped = true; }
  if (!hit) return;

  const double hc = dm::cos(hit->h), hs = dm::sin(hit->h);
  const double f = (hit->x - P.x) * pc + (hit->y - P.y) * ps, hf = (P.x - hit->x) * hc + (P.y - hit->y) * hs, hl = dm::abs((P.x - hit->x) * hs - (P.y - hit->y) * hc);
  bool rear = (f < -1 && hit->v > dm::abs(P.v)) || dm::abs(P.v) < 0.5 || (!ped && hit->v > 1 && hf > hit->length * 0.3 && hl < 2.2 && f < 2.6);
  if (keen_ && !ped && !hit->isStatic && hit->id > 0 && hit->kind != Kind::Parked && P.v >= 0.5 && dm::cos(dm::wrap(hit->h - P.h)) > 0.5)  // the same way: whoever moved over without room, else the one behind
    rear = hit->inLine && hit->metShort && t_ - hit->metAt < 3 ? !hit->metByLearner : !hit->inLine || hl > 1.1 ? !learnerCame(*hit) : f < 0;
  if (t_ - hitT_ > 6) {
    Event e;
    e.hit = ped ? Hit::Pedestrian : Hit::Vehicle;
    e.other = hit->kind;
    emit(rear ? EventKind::Info : EventKind::Law, rear ? Code::RearEnded : Code::Crash, 9, &e);
  }
  if (car_ && !ped && (t_ - hitT_ > 1 || hitT_ > t_)) {
    static constexpr double mass[] = {1325, 1350, 1450, 2200, 13000, 200, 90, 40000, 2500, 1350};  // in the order of Kind
    crash_ = crashOf(dm::mx(0, P.v * (hit->x - P.x) * pc + P.v * (hit->y - P.y) * ps - hit->v * ((hit->x - P.x) * hc + (hit->y - P.y) * hs)) / dm::mx(0.5, dm::hypot(hit->x - P.x, hit->y - P.y)), Vehicle::kMass, mass[static_cast<std::size_t>(hit->kind)]);
  }
  hitT_ = t_;
  if (ped) {
    P.v = 0;
  } else if (!rear && dm::abs(P.v) > 0.5) {
    P.v = -dm::sign(P.v) * dm::mn(1, dm::abs(P.v) * 0.2);
    const double dx = P.x - hit->x, dy = P.y - hit->y, h = dm::hypot(dx, dy), d = h != 0 ? h : 1;
    P.x += dx / d * 0.12;
    P.y += dy / d * 0.12;
  }
  if (!ped && !hit->isStatic) { hit->v = 0; hit->stopFor = 3; hit->freeUntil = t_ + 9; hit->goneAt = t_ + 2; }
}

void Sim::predict() {
  Player& P = *player_;
  auto& S = P.samples;
  S.clear();
  double x = P.x, y = P.y, h = P.h;
  const double k = P.v > 0.5 ? P.yaw / dm::mx(P.v, 0.5) : 0, end = dm::mn(26, 6 + P.v * 2.6);
  const bool on = route_ && dm::abs(P.lat) < P.edge->width / 2;
  for (double d = P.length / 2; d < end; d += kSpacing) {
    const RoutePoint q = on ? playerPath(d) : RoutePoint();
    if (q.e) {
      const Pose z = q.e->at(q.s, q.e == P.edge ? P.lat : dm::clamp(P.lat, -q.e->width / 2, q.e->width / 2));
      S.push_back({d, z.x, z.y, z.h});
    } else {
      h -= k * kSpacing;
      x += dm::cos(h) * kSpacing;
      y += dm::sin(h) * kSpacing;
      S.push_back({d, x, y, h});
    }
  }
}

int Sim::lane() const {
  if (!player_->edge) return 0;
  const Edge& e = *player_->edge;
  int b = 0;
  double m = 1e9;
  for (int i = 0; i < e.lanes; ++i) {
    const double d = dm::abs(e.laneOff(i) - player_->lat);
    if (d < m) { m = d; b = i; }
  }
  return b;
}

Guide Sim::guide() const {
  Guide g;
  if (!route_ || !ok_) return g;
  const Player& P = *player_;
  const City::Route& R = *route_;
  g.valid = true;
  double d = P.edge->len - P.s;
  for (std::size_t i = uz(ri_); i + 1 < R.size(); ++i) {
    const Edge &a = *R[i], &b = *R[i + 1];
    std::size_t j = i + 1;
    double look = 0, acc = 0, prev = a.endHeading();
    while (j < R.size() && look < 16) {
      for (double q : R[j]->hd) { acc += dm::wrap(q - prev); prev = q; }
      look += R[j]->len;
      ++j;
    }
    if (dm::abs(acc) > 0.6 && (a.next.size() > 1 || dm::abs(acc) > 1.1)) {
      g.dist = d; g.angle = acc; g.onto = R[j - 1]->way; g.routeIndex = static_cast<int>(i);
      return g;
    }
    d += b.len;
  }
  g.dist = d;
  g.end = true;
  return g;
}

}  // namespace citydrive
