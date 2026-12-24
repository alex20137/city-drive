// Other drivers: parking, spawning, choosing a way, deciding and moving.
#include "SimShared.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

namespace {
struct Body { double length, width, accel, comfort; };
Body bodyOf(Kind k) {
  switch (k) {
    case Kind::Taxi: return {4.5, 1.82, 2.1, 2.8};
    case Kind::Van: return {5.4, 2.0, 1.4, 2.3};
    case Kind::Bus: return {12, 2.5, 1.0, 1.8};
    case Kind::Scooter: return {1.9, 0.7, 3, 3.2};
    case Kind::Bike: return {1.7, 0.55, 1, 2.2};
    case Kind::Tram: return {27, 2.35, 0.8, 1.3};
    case Kind::Siren: return {5.6, 2.05, 2.4, 3};
    default: return {4.2, 1.78, 1.9, 2.6};
  }
}
}  // namespace

void Sim::parkCars() {
  Rng R(99);  // the same cars are parked whatever the seed
  for (const Edge& e : city_.edges()) parkAlong(e, R);
  indexParked();
}

// Follows the learner. Streets that come into reach get their parked cars, the same ones every time; those left behind lose them.
void Sim::moveWindow(bool now) {
  const Player& P = *player_;
  if (!now && within(P.x - winAt_.x, P.y - winAt_.y, 64)) return;
  winAt_ = {P.x, P.y};
  std::vector<int> was;
  was.swap(win_.edges);
  city_.around(P.x, P.y, 310, win_);
  const auto has = [](const std::vector<int>& v, int i) { return std::binary_search(v.begin(), v.end(), i); };
  parked_.erase(std::remove_if(parked_.begin(), parked_.end(), [&](const ActorPtr& c) { return !has(win_.edges, c->edge->index); }), parked_.end());
  for (int i : win_.edges)
    if (!has(was, i)) {
      Rng R(static_cast<uint32_t>(i) * 2654435761u ^ 99u);
      parkAlong(city_.edges()[uz(i)], R);
      if (life_) parkLife(city_.edges()[uz(i)]);
    }
  indexParked();
  if (density_ > 0) weighTraffic();
}

// The cars half or wholly on the pavement, from the city's life file. They stay where they are: none pulls out or opens a door.
void Sim::parkLife(const Edge& e) {
  for (uint32_t k = life_->carsOf[uz(e.index)]; k < life_->carsOf[uz(e.index) + 1]; ++k) {
    const LifeFile::Car& q = life_->cars[k];
    const double x = q.x / 100.0, y = q.y / 100.0;
    if (within(x - player_->x, y - player_->y, 4)) continue;
    auto c = std::make_shared<Actor>();
    c->id = nextId_++;
    c->kind = Kind::Parked;
    c->x = x; c->y = y; c->h = q.h / 10000.0;
    c->length = 4.1; c->width = 1.75;
    c->colour = Rng(k * 2654435761u + 5u).next();
    c->side = q.side ? 1 : -1;
    c->edge = &e;
    c->isStatic = true;
    parked_.push_back(std::move(c));
  }
}

// How many vehicles the streets around carry at this hour, and where: a boulevard with six lanes draws many, a side street few.
void Sim::weighTraffic() {
  static constexpr double perKm[] = {2, 9, 20, 26};  // on each lane
  const Player& P = *player_;
  double sum = 0, near = 0;
  pull_.clear();
  for (const int i : win_.edges) {
    const Edge& e = city_.edges()[uz(i)];
    const Pose m = e.at(e.len / 2);
    const double d = dm::hypot(m.x - P.x, m.y - P.y), n = perKm[e.way->cls] * e.lanes * e.len / 1000 * (e.tight ? (e.width < 4.1 ? 0 : 0.2) : 1) * (e.blind ? 0.3 : 1);
    if (d < 245 + e.len / 2) sum += n;
    if (d < 245) near += n;
    pull_.push_back(sum);
  }
  static constexpr int most[kLevels] = {0, 42, 84, 98, 110};
  wantCars_ = static_cast<int>(dm::clamp(near * density_, 5, most[level_ - 1]));
}

const Edge& Sim::anyStreet() {
  const double r = rng_.next() * pull_.back();
  const std::size_t i = static_cast<std::size_t>(std::lower_bound(pull_.begin(), pull_.end(), r) - pull_.begin());
  return city_.edges()[uz(win_.edges[std::min(i, pull_.size() - 1)])];
}

void Sim::indexParked() {
  double x0 = player_->x, x1 = x0, y0 = player_->y, y1 = y0;
  for (const ActorPtr& c : parked_) { x0 = dm::mn(x0, c->x); x1 = dm::mx(x1, c->x); y0 = dm::mn(y0, c->y); y1 = dm::mx(y1, c->y); }
  parkedGrid_.reset(30, x0, y0, x1, y1);
  for (const ActorPtr& c : parked_) parkedGrid_.find(parkedGrid_.index(c->x), parkedGrid_.index(c->y))->push_back(c);
}

void Sim::parkAlong(const Edge& e, Rng& R) {
  const Player& P = *player_;
  {
    const Way& w = *e.way;
    if (e.dir < 0 && w.oneWay) return;
    const bool right = (e.dir > 0 ? w.parkRight : w.parkLeft) != 0, left = e.oneWay && w.parkLeft != 0;
    // The map cuts a street into pieces of 15 to 30 m. In a full city only the real corners stay free, so that the row goes on from piece to piece.
    const bool city = density_ > 0;
    const auto corner = [&](bool end) {
      const double h = end ? e.hd.back() : e.hd.front();
      const auto& on = end ? e.next : e.prev;
      if (on.size() != 1 || dm::abs(dm::wrap((end ? on[0]->hd.front() : on[0]->hd.back()) - h)) > 0.45) return true;
      const auto& in = city_.into(end ? e.to : e.from);
      return std::any_of(in.begin(), in.end(), [&](const Edge* q) { return dm::abs(dm::sin(dm::wrap(q->hd.back() - h))) > 0.4; });
    };
    const double from = city && !corner(false) ? 2.8 : 9, to = city && !corner(true) ? 2.7 : 9, full = city ? 0.93 : 0.82;
    for (int sd = 1; sd >= -1; sd -= 2) {
      if (!(sd > 0 ? right : left)) continue;
      const int how = e.dir > 0 ? (sd > 0 ? w.parkRight : w.parkLeft) : w.parkLeft;  // 1 along the kerb, 2 at an angle, 3 square to it
      for (double s = from; s < e.len - to; s += how > 1 ? 2.9 : 5.6) {
        if (R.next() > full) continue;
        if (std::any_of(e.crossings.begin(), e.crossings.end(), [s](const auto& c) { return dm::abs(c.s - s) < 7; })) continue;
        if (std::any_of(e.signals.begin(), e.signals.end(), [s](const auto& g) { return dm::abs(g.s - s) < 9; })) continue;
        const Pose p = e.at(s, sd * (e.width / 2 - (how > 1 ? 2.3 : 1.15)));
        if (dm::hypot(p.x - P.x, p.y - P.y) < 5) continue;
        const auto& around = city_.edgesNear(p.x, p.y);
        if (std::any_of(around.begin(), around.end(), [&](const Edge* q) { return q->way != &w && q->project(p.x, p.y).d < q->width / 2 + 0.6; })) continue;
        auto c = std::make_shared<Actor>();
        c->id = nextId_++;
        c->kind = Kind::Parked;
        c->x = p.x; c->y = p.y;
        c->h = p.h + (sd < 0 && !e.oneWay ? dm::kPi : 0);
        if (how > 1) c->h = dm::wrap(c->h - sd * (how == 2 ? 0.9 : 1.5));  // nose to the kerb
        c->length = 4.1; c->width = 1.75;
        c->colour = R.next();
        c->side = sd;
        if (!city_.whole()) {
          c->edge = &e;
          c->s = s;
          c->z = e.zAt(s);
          if (std::find(pulledOut_.begin(), pulledOut_.end(), static_cast<int64_t>(e.index) * 100000 + static_cast<int64_t>(s * 10) * sd) != pulledOut_.end()) continue;
        }
        parked_.push_back(std::move(c));
      }
    }
  }
}

void Sim::spawn(bool first) {
  const Player& P = *player_;
  const auto& E = win_.edges;
  if (E.empty()) return;
  static constexpr double busy[] = {0.35, 0.8, 1, 1};
  for (int k = 0; k < 40; ++k) {
    const bool full = density_ > 0 && !pull_.empty() && pull_.back() > 0;
    const Edge& e = full ? anyStreet() : city_.edges()[uz(E[static_cast<std::size_t>(dm::floor(rng_.next() * static_cast<double>(E.size())))])];
    if (e.len < 8) continue;
    if (!full && rng_.next() > busy[e.way->cls] * (e.tight ? (keen_ && e.width < 4.1 ? 0 : 0.15) : 1)) continue;
    const double s = 3 + rng_.next() * (e.len - 6);
    const int lane = static_cast<int>(dm::floor(rng_.next() * e.lanes));
    const Pose p = e.at(s, e.laneOff(lane));
    const double d = dm::hypot(p.x - P.x, p.y - P.y);
    if (d < (first ? 22 : 75) || d > 240) continue;
    const bool inView = dm::abs(dm::wrap(dm::atan2(p.y - P.y, p.x - P.x) - P.h)) < 0.9;
    if (!first && inView && d < 130) continue;
    if (std::any_of(cars_.begin(), cars_.end(), [&p](const ActorPtr& c) { return within(c->x - p.x, c->y - p.y, 11); }) || personNear(p.x, p.y, 16)) continue;
    if (std::any_of(e.signals.begin(), e.signals.end(), [s](const auto& g) { return dm::abs(g.s - s) < 6; })) continue;
    const double r = rng_.next();
    if (full || land_) {  // the country says who is about (Habits); without one fewer scooters outside Milan. In a full city buses keep to the bigger roads that are not tight
      const bool milan = city_.name() == "milano";
      const double scooters = land_ ? land_->habits.scooter : milan ? 0.13 : 0.04, taxis = land_ ? land_->habits.taxi : 0.05, vans = land_ ? land_->habits.van : 0.1;
      const double cars = land_ ? land_->habits.car : 1 - scooters - taxis - vans - 0.055;
      const bool bus = e.way->cls >= 2 && !(full && e.tight);
      add(r < cars ? Kind::Car : r < cars + taxis ? Kind::Taxi : r < cars + taxis + vans ? Kind::Van : r < cars + taxis + vans + scooters ? Kind::Scooter : bus ? Kind::Bus : Kind::Car, &e, s, lane);
      return;
    }
    add(r < 0.62 ? Kind::Car : r < 0.7 ? Kind::Taxi : r < 0.79 ? Kind::Van : r < 0.94 ? Kind::Scooter : e.way->cls >= 2 ? Kind::Bus : Kind::Car, &e, s, lane);
    return;
  }
}

ActorPtr Sim::add(Kind kind, const Edge* e, double s, int lane) {
  const Body K = bodyOf(kind);
  const Pose p = e->at(s, e->laneOff(lane));
  auto c = std::make_shared<Actor>();
  c->aggression = dm::clamp(cfg_->aggression * (0.5 + rng_.next()) + (kind == Kind::Taxi || kind == Kind::Scooter ? 0.12 : 0), 0, 1);
  c->id = nextId_++;
  c->kind = kind;
  c->length = K.length; c->width = K.width; c->accel = K.accel; c->comfort = K.comfort;
  c->x = p.x; c->y = p.y; c->h = p.h;
  c->z = e->zAt(s);
  c->v = kind == Kind::Tram ? 5 : 4;
  c->edge = e;
  c->s = s;
  c->lane = lane;
  c->off = e->laneOff(lane);
  c->colour = rng_.next();
  c->tick = rng_.next() * 0.12;
  c->limitFactor = 0.86 + c->aggression * 0.42;
  c->manners = c->colour * 997 - dm::floor(c->colour * 997);
  if (drivers_) drivers_->born(*c);
  cars_.push_back(c);
  return c;
}

Actor* Sim::carById(int id) const {  // among the cars alive at the start of this step, which are in id order
  const auto a = nearby_.begin() + 1, b = a + static_cast<std::ptrdiff_t>(nearbyCars_);
  const auto it = std::lower_bound(a, b, id, [](const ActorPtr& c, int n) { return c->id < n; });
  return it != b && (*it)->id == id ? it->get() : nullptr;
}

double Sim::extend(Actor& c, double need) {
  double sum = 0;
  for (const Edge* e : c.next) sum += e->len;
  double L = c.edge->len - c.s + sum;
  while (L < need) {
    const Edge* last = c.next.empty() ? c.edge : c.next.back();
    const auto& o = last->next;
    if (o.empty()) return L;
    const Edge* pick = nullptr;
    if (c.follow && !c.follow->empty()) {
      const auto i = std::find(c.follow->begin(), c.follow->end(), last);
      if (i != c.follow->end() && i + 1 != c.follow->end() && std::find(o.begin(), o.end(), *(i + 1)) != o.end()) pick = *(i + 1);
    }
    if (!pick) {
      static constexpr double pull[] = {0.5, 1.2, 2.2, 3};
      double w[16];
      const std::size_t n = std::min<std::size_t>(o.size(), 16);
      const double h = last->endHeading();
      for (std::size_t i = 0; i < n; ++i) w[i] = (o[i]->tram ? 1 : pull[o[i]->way->cls] * (o[i]->tight ? (keen_ && o[i]->width < 4.1 ? 0.002 : 0.1) : 1)) * (1.25 - dm::mn(1, dm::abs(dm::wrap(o[i]->hd[0] - h)) / 2.4));
      if (n > 1 && last->lanes > 1 && !last->tram) {  // prefer the ways this lane actually leads to
        int l = std::min(c.lane, c.edge->lanes - 1);
        const Edge* e = c.edge;
        for (const Edge* q : c.next) { l = City::laneMap(*e, l, *q); e = q; }
        if (std::any_of(o.begin(), o.end(), [&](const Edge* q) { return City::laneFits(*last, l, *q); }))
          for (std::size_t i = 0; i < n; ++i)
            if (!City::laneFits(*last, l, *o[i])) w[i] *= c.aggression > 0.9 ? 0.06 : 0.002;
      }
      if (last->barred && n > 1) {  // forbidden to who comes from there
        std::vector<const Edge*> path{c.edge};
        path.insert(path.end(), c.next.begin(), c.next.end());
        for (std::size_t i = 0; i < n; ++i) if (!city_.mayGoOn(path.data(), path.size(), o[i])) w[i] = 0;
      }
      double total = 0;
      for (std::size_t i = 0; i < n; ++i) total += w[i];
      double r = rng_.next() * total;
      std::size_t i = 0;
      while (i < n - 1 && (r -= w[i]) > 0) ++i;
      pick = o[i];
    }
    c.next.push_back(pick);
    L += pick->len;
  }
  return L;
}

PathSample Sim::ahead(const Actor& c, double d) const {
  const Edge *e = c.edge, *before = nullptr;
  double s = c.s + d;
  std::size_t i = 0;
  int l = c.lane, laneBefore = 0;
  while (s > e->len && i < c.next.size()) {
    s -= e->len;
    const Edge* n = c.next[i++];
    before = e;
    laneBefore = l;
    l = City::laneMap(*e, l, *n);
    e = n;
  }
  const double side = c.bias + c.right, reach = c.right > 0 ? 7 : 18;
  double off;
  if (keen_ && !e->tram) {
    Pose z;
    const Edge *from = before ? before : c.came, *to = i < c.next.size() ? c.next[i] : nullptr;
    const double mine = e->laneOff(l) + side;
    if (from && !from->tram && roundCorner(*from, before == c.edge ? c.off + (before->laneOff(laneBefore) + side - c.off) * dm::mn(1, (d - s) / reach) : before ? before->laneOff(laneBefore) + side : c.cameOff, *e, mine, s, z)) return {d, z.x, z.y, z.h};
    if (to && !to->tram && roundCorner(*e, e == c.edge ? c.off + (mine - c.off) * dm::mn(1, (d + e->len - s) / reach) : mine, *to, to->laneOff(City::laneMap(*e, l, *to)) + side, s - e->len, z)) return {d, z.x, z.y, z.h};
  }
  if (e->tram) off = 0;
  else if (e != c.edge) off = City::glide(*before, laneBefore, *e, l, s) + side;
  else { const double t = c.holds ? c.off : e->laneOff(l) + side; off = c.off + (t - c.off) * dm::mn(1, d / reach); }
  const Pose p = e->at(s, off);
  return {d, p.x, p.y, p.h};
}

void Sim::body(const Actor& o, std::vector<Pose>& out) {
  out.clear();
  const auto& T = o.trail;
  for (double d = -o.length / 2 + 1.2; d < o.length / 2 - 1; d += 2.6) {
    double k = o.length / 2 - d - 1.2;  // distance back along the trail
    bool found = false;
    for (std::size_t i = T.empty() ? 0 : T.size() - 1; i > 0 && k > 0; --i) {
      const Pose &a = T[i], &b = T[i - 1];
      const double l = dm::hypot(a.x - b.x, a.y - b.y);
      if (l >= k) {
        const double f = k / l;
        out.push_back({a.x + (b.x - a.x) * f, a.y + (b.y - a.y) * f, a.h});
        found = true;
        break;
      }
      k -= l;
    }
    if (found) continue;
    const Pose a = T.empty() ? Pose{o.x, o.y, o.h} : T[0];
    out.push_back({a.x - dm::cos(a.h) * k, a.y - dm::sin(a.h) * k, a.h});
  }
}

// Does this driver let somebody go first who waits at the kerb? A habit, not the law. People on the road are another matter: see meetPath.
bool Sim::lets(const Actor& c, const Edge& e, double s) const {
  if (!land_) return c.aggression < 0.55;
  static constexpr double much[kLevels] = {1.5, 1.5, 1, 0.8, 0.6};
  const Habits& h = land_->habits;
  return c.manners < dm::mn(0.95, (s < 15 || e.len - s < 15 ? h.waitsAtZebra : h.waitsBetween) * much[level_ - 1]);
}

// What one driver decides: how fast the road allows, what is in the way, and who goes first.
void Sim::think(Actor& c, double dt) {
  const Player& P = *player_;
  const bool tram = c.kind == Kind::Tram;
  const double hor = dm::clamp(c.v * 2.8 + 12, 16, 46), L = extend(c, hor + 25);
  if (L < hor) c.ending = L;
  if (!tram) {  // where a two-way street follows, leave the lanes that would meet its oncoming half in good time
    const Edge* e = c.edge;
    double left = e->len - c.s;
    int l = c.lane;
    for (const Edge* n : c.next) {
      const int most = City::laneShift(*e, *n) + n->lanes - 1;
      if (left > 45) break;
      if (!n->oneWay && most >= 0 && l > most) { c.lane = std::max(0, c.lane - (l - most)); break; }
      l = City::laneMap(*e, l, *n);
      e = n;
      left += n->len;
    }
  }
  // moving over: not into the learner beside, and not close in front of one who comes up faster
  c.holds = false;
  c.right = keen_ && !tram && !c.avoid ? meetRight(c, *c.edge, c.s, c.edge->laneOff(c.lane)) : 0;
  const double over = c.edge->laneOff(c.lane) + c.bias + c.right - c.off;
  if (keen_ && !tram && dm::abs(over) > 0.4 && within(P.x - c.x, P.y - c.y, 40)) {
    const double h = c.edge->at(c.s).h, along = P.v * dm::cos(dm::wrap(P.h - h));
    const Rel r(P.x - c.x, P.y - c.y, dm::cos(h), dm::sin(h));
    const double side = r.l * (over < 0 ? -1 : 1), room = dm::abs(r.f) - (c.length + P.length) / 2, closing = dm::mx(0, r.f > 0 ? c.v - along : along - c.v);
    c.holds = along > 1 && side > 0.5 && side < dm::abs(over) + c.width / 2 + 1.2 && room < 0.5 + closing * (1.3 - c.aggression * 0.6);
  }
  auto& S = c.samples;
  S.clear();
  for (double d = c.length / 2; d <= hor; d += kSpacing) S.push_back(ahead(c, d));

  // speed for limit, bends and surface
  double v0 = c.edge->limitKmh / 3.6 * c.limitFactor;
  if (c.kind == Kind::Bike) v0 = 4.6;
  if (tram) v0 = 8.5;
  if (c.kind == Kind::Siren) v0 = 15;
  if (c.edge->way->cls == 0) v0 = dm::mn(v0, 8.8 * c.limitFactor);
  if (land_ && !tram && c.edge->limitKmh <= 30 && c.kind != Kind::Bike && c.kind != Kind::Siren) v0 *= land_->habits.slowStreets;
  if (c.edge->way->surface == "sett" && !tram) v0 *= 0.85;
  if (c.speedSet != 0) v0 = c.speedSet;
  double turn = 0;
  for (std::size_t i = 1; i < S.size() && S[i].d < 6 + c.v * 1.6; ++i) turn = dm::mx(turn, dm::abs(dm::wrap(S[i].h - c.h)));
  if (turn > 0.45 && c.speedSet == 0) v0 = dm::mn(v0, tram ? 4 : dm::clamp(9 - turn * 4, 3.6, 8));
  c.turnAngle = S.empty() ? 0 : dm::wrap(S[std::min(S.size() - 1, static_cast<std::size_t>(dm::ceil((5 + c.v * 2) / kSpacing)))].h - c.h);

  double gap = 1e9, vl = 0;
  bool letBy = false;  // the learner is beside me where our ways become one
  Why why = Why::None;
  const auto stop = [&](double d, Why w, double v = 0, int who = -1) { if (d < gap) { gap = d; vl = v; why = w; c.leadId = who; } };
  if (keen_ && !tram && !c.next.empty() && !c.next.front()->tram && P.edge == c.edge && c.wait < 15) {  // the learner stands or drives in the inner lane of a sharp corner: not round it beside him, behind him
    const double t = dm::wrap(c.next.front()->hd.front() - c.edge->hd.back()), side = c.edge->project(P.x, P.y).lat - c.off, nose = c.s + c.length / 2;
    if (dm::abs(t) > 0.5 && (t < 0 ? side > 1.5 : side < -1.5) && dm::abs(side) < 5 && nose < P.s + P.length / 2 + 1 && P.s - c.s < 12 && c.edge->len - nose < 12)
      stop(dm::mx(0, dm::mn(c.edge->len - 7, P.s - P.length / 2) - nose), Why::Car, 0, 0);
  }
  c.leadId = -1;

  // signals, signs, crossings
  c.red = 1e9;
  c.sign = 1e9;
  along(c, hor, [&](const Edge& e, double b) {
    for (const auto& q : e.signals) {
      const double d = b + q.s - c.length / 2 - 1.2;
      if (d < -1.5) continue;
      const LightState now = city_.light(city_.signals()[uz(q.signal)], t_);
      const bool can = d > c.v * c.v / (2 * 3.2) - 1;
      if (c.kind == Kind::Siren || c.runsRed) continue;
      // a patient driver does not enter on green when the far side is full
      if (now.colour == Light::Green && d > -0.5 && d < 9 && c.aggression < 0.8 && std::any_of(S.begin(), S.end(), [&](const PathSample& z) {
            return z.d > d + c.length / 2 + 2 && z.d < d + c.length * 1.5 + 8 && std::any_of(nearby_.begin(), nearby_.end(), [&](const ActorPtr& o) {
                     return o.get() != &c && o->v < 0.5 && dm::abs(o->x - z.x) < 1.5 && dm::abs(o->y - z.y) < 1.5 && (city_.whole() || dm::cos(o->h - z.h) > 0);  // who comes towards me is no queue
                   });
          })) {
        stop(d, Why::Box);
        c.red = dm::mn(c.red, d);
      }
      if (now.colour == Light::Red ? (d > -0.6 || can) : now.colour == Light::Amber && can && !(c.aggression > 0.7 && d < c.v * now.left)) {
        stop(d, Why::Signal);
        c.red = dm::mn(c.red, d);
      }
    }
    for (const auto& y : e.yields) {
      const double d = b + y.s - c.length / 2 - 0.8;
      if (d > -1) c.sign = dm::mn(c.sign, d);
      if (y.stop && d > -0.5 && c.stoppedAt != &y) {
        if (d < 1.4 && c.v < 0.4) c.stoppedAt = &y;
        else stop(d, Why::Sign);
      }
    }
    for (const auto& x : e.crossings) {
      const double d = b + x.s - c.length / 2 - 2.6;
      if (d < -1.2 || d > hor || tram || !lets(c, e, x.s) || !(d > c.v * c.v / 5) || city_.crossings()[uz(x.crossing)].signalled) continue;
      for (const Pedestrian* q : crossingPeds_[uz(x.crossing)])
        if (q->stage == PedStage::Kerb && !q->blocked && !q->letsGo) stop(d, Why::Ped);  // a patient driver lets a waiting person go first
    }
    if (tram) {
      for (const auto& q : e.stops) {
        const double d = b + q.s - 2;
        if (d > -1 && c.servedStop != &q) {
          if (d < (city_.whole() ? 0.9 : 2.5) && c.v < 0.5) { c.servedStop = &q; c.stopFor = 11; c.atIsland = q.island; }
          else stop(d, Why::Stop);
        }
      }
      // trams obey the junction's signals where they come within 40 m of its centre
      const Pose a = e.at(0), z = e.at(e.len);
      const double da = dm::hypot(a.x, a.y), dz = dm::hypot(z.x, z.y);
      const Cluster* m = city_.centralCluster();
      if (m && da > 40 && dz <= 40 && b + e.len > c.length / 2) {
        const double g = e.len * (da - 40) / (da - dz), d = b + g - c.length / 2;
        if (d > -0.8 && city_.light(*m, city_.axis(*m, e.hd[0]), t_).colour != Light::Green && d > c.v * c.v / 2.8 - 2) stop(d, Why::Signal);
      }
    }
  });

  // People on the road, wherever my own lane meets their line: on this road's zebra, on another one that lies across it, or on none.
  for (const Pedestrian* q : onRoad_) {
    Meet m;
    if (dm::abs(q->x - c.x) > hor + 25 || dm::abs(q->y - c.y) > hor + 25 || !meetPath(c, S, *q, m)) continue;
    const double left = (m.u - q->u) * q->dir, front = m.d;  // metres that they still walk to the middle of my way; metres from my bumper to their line
    if (left < -(m.half + 0.65 - c.aggression * 0.35)) continue;  // already past me
    if (q->held > 3 && left > m.half + 0.8) continue;              // stuck behind another car: they wave me on
    if ((left - m.half - 0.4) / q->pace > (front + c.length + 0.5) / dm::mx(c.v, 2.5) + 3.5 - 2.3 * c.aggression) continue;  // I am long gone when they get there
    const double g = front - (c.aggression > 0.7 ? 1.8 : 2.6);
    stop(g < 0.3 ? dm::clamp(front - 0.7, 0, 0.3) : g, Why::Ped);
  }

  const double care = drivers_ ? drivers_->care(c) : 0;
  // things physically on my path
  const auto block = [&](const ActorPtr* thing, double ox, double oy, double r, double ov, double oh) {  // no thing means a person
    const double lat = c.width / 2 + r + (c.ghost > 0 ? 0.05 : 0.22);
    for (const PathSample& q : S) {
      if (!within(q.x - ox, q.y - oy, lat)) continue;
      if (&q == &S[0] && (ox - q.x) * dm::cos(q.h) + (oy - q.y) * dm::sin(q.h) < 0) continue;  // already beside or behind my nose
      const double g0 = gap;
      stop(q.d - c.length / 2 - r * 0.6, thing ? Why::Car : Why::Ped, dm::mx(0, ov * dm::cos(dm::wrap(oh - q.h))), thing ? (*thing)->id : -1);
      if (gap < g0) {
        if (thing && (*thing)->isStatic && gap < 16 && !tram) {  // steer round a double-parked van
          const Actor& o = **thing;
          const Projection j = c.edge->project(o.x, o.y);
          const Rel me(P.x - c.x, P.y - c.y, dm::cos(c.h), dm::sin(c.h));
          const bool comes = keen_ && dm::cos(P.h - c.h) < -0.5 && me.f > 0 && me.f < 24 + P.v * 5 && dm::abs(me.l) < c.edge->width && j.lat > 0;  // not against the learner
          if (j.d < c.edge->width && !comes) { c.bias = j.lat - o.width / 2 - c.width / 2 - 0.5 - c.edge->laneOff(c.lane); c.avoid = *thing; }
        }
      }
      return;
    }
  };
  for (const ActorPtr& ptr : nearby_) {
    const Actor& o = *ptr;
    const bool learner = ptr == player_;
    if (&o == &c || dm::abs(o.z - c.z) > 3 || (learner && c.freeUntil > t_ && !keen_)) continue;
    if (!learner && c.slipUntil > t_ && !queueAhead(c, o)) continue;
    const double dx = o.x - c.x, dy = o.y - c.y, dd = dx * dx + dy * dy;
    if (dd > dm::sq(hor + o.length)) continue;
    if (!o.trail.empty() && o.length > 8) {
      body(o, bodyScratch_);
      for (const Pose& q : bodyScratch_) block(&ptr, q.x, q.y, o.width / 2, o.v, q.h);
    } else {
      const double k = o.length / 2 - o.width / 2, cx = dm::cos(o.h), sy = dm::sin(o.h);
      block(&ptr, o.x - cx * k, o.y - sy * k, o.width / 2, o.v, o.h);
      block(&ptr, o.x, o.y, o.width / 2, o.v, o.h);
      block(&ptr, o.x + cx * k, o.y + sy * k, o.width / 2, o.v, o.h);
    }
    // a tram that lets people on and off without an island: wait behind it, by the rule of the country
    if (land_ && o.kind == Kind::Tram && o.stopFor > 0 && !o.atIsland && !tram && c.kind != Kind::Siren && dm::cos(o.h - c.h) > 0.8) {
      const Rel r(c.x - o.x, c.y - o.y, dm::cos(o.h), dm::sin(o.h));
      const double tail = -(r.f + c.length / 2) - (o.length - 1.2);  // metres from my nose to its tail
      if (tail > -1 && tail < hor && dm::abs(r.l) < 5 && (land_->tramStop == TramSide::Either || r.l > 1) && tail > c.v * c.v / 7 - 1) stop(dm::mx(0, tail - 1.5), Why::Ped);
    }
    // crossing paths
    if (tram || c.runsRed || c.ghost > 0 || dd > 1600 || o.samples.empty() || o.red < 8 || (o.v < 0.3 && !learner && (o.wait > 0.5 || o.stopFor > 0))) continue;
    if ((learner && (P.v < 0.5 || (keen_ && c.freeUntil > t_))) || (o.v < 0.3 && o.leadId == c.id)) continue;  // standing, and it waits for me
    bool settled = false;
    for (std::size_t i = 0; !settled && i < S.size() && S[i].d < 24; ++i)
      for (std::size_t j = 0; j < o.samples.size() && o.samples[j].d < 26; ++j) {
        const PathSample &a = S[i], &b = o.samples[j];
        if (dm::abs(a.x - b.x) > 2.4 || dm::abs(a.y - b.y) > 2.4) continue;
        const double cr = dm::wrap(b.h - a.h);
        if (dm::abs(cr) > 2.75) continue;
        if (dm::abs(cr) < 0.55) {  // merging: whoever is ahead stays ahead
          if (learner && keen_) {
            if (dm::hypot(a.x - b.x, a.y - b.y) > (c.width + o.width) / 2 + 0.2) continue;
            const Rel r(c.x - P.x, c.y - P.y, dm::cos(P.h), dm::sin(P.h));
            if (dm::abs(r.l) > 1 && r.f < (c.length + o.length) / 2 + 0.5 && b.d < a.d + (c.length + o.length) / 2 + 0.5) letBy = true;
            settled = true;
            break;
          }
          if (c.kind == Kind::Scooter || o.kind == Kind::Scooter || dm::hypot(a.x - b.x, a.y - b.y) > 1.5) continue;
          if (b.d < a.d - 0.4 || (dm::abs(a.d - b.d) <= 0.4 && o.id < c.id)) stop(dm::mx(0.4, a.d - b.d - (c.length + o.length) / 2 + 3.2), Why::Car, o.v, o.id);
          settled = true;
          break;
        }
        settled = true;
        const double ti = (a.d - c.length / 2) / dm::mx(c.v, 2.2), tj = (b.d - o.length / 2) / dm::mx(o.v, 1.5);
        if (tj > ti + (o.kind == Kind::Tram ? 3 : 1.7 - c.aggression * 0.9) + care || tj > 6) break;
        const bool mine = c.sign < 25, his = o.sign < 25;
        // signs first, then priority from the right: his heading is anticlockwise of mine
        bool give = o.kind == Kind::Tram || o.kind == Kind::Siren ? true : mine != his ? mine : cr > 0;
        if (learner && c.aggression > 0.6 && tj > ti + 0.4) give = false;
        // side by side on one road: whoever turns across the other waits
        if (learner && keen_ && dm::cos(dm::wrap(o.h - c.h)) > 0.87) give = dm::abs(dm::wrap(a.h - c.h)) > dm::abs(dm::wrap(b.h - o.h));
        // the learner rolls up to a line where he has to wait and can still stop there gently: who has priority drives on, as people do
        if (learner && keen_ && his && !mine && P.sign > -0.8 && P.v * P.v / 5 < P.sign + 1.2) break;
        if (tj < ti - 1.4) give = true;
        if (drivers_) give = drivers_->gives(*this, c, o, a.d, b.d, ti, tj, cr, give);
        if (give) stop(dm::mx(0, a.d - c.length / 2 - 2.6), Why::Give, 0, o.id);
        break;
      }
  }
  if (c.avoid) {
    const Actor& o = *c.avoid;
    if ((o.x - c.x) * dm::cos(c.h) + (o.y - c.y) * dm::sin(c.h) < -5 || std::find(statics_.begin(), statics_.end(), c.avoid) == statics_.end()) { c.avoid.reset(); c.bias = 0; }
  }
  eachParkedNear(c.x, c.y, [&](const ActorPtr& o) { if (o->doorOpenedAt != 0) block(&o, o->x, o->y, 1.5, 0, o->h); return false; });
  for (const Pedestrian* q : onRoad_)
    if (within(q->x - c.x, q->y - c.y, hor + 5)) block(nullptr, q->x, q->y, q->jay ? 0.5 : 0.3, 0, 0);
  if (c.length > 8 && !tram)  // a bus that has to swing over the corner of the pavement waits until it is empty
    for (const PedPtr& q : peds_)
      if (q->stage != PedStage::Cross && within(q->x - c.x, q->y - c.y, 25) && swing(c, q->x, q->y) < 0.6) stop(c.v * c.v / 7, Why::Ped);
  if (keen_ && !tram && dm::cos(P.h - c.h) < -0.7 && !statics_.empty()) {  // the learner comes towards me on my half, past a van: leave the room to get back
    const Rel r(P.x - c.x, P.y - c.y, dm::cos(c.h), dm::sin(c.h));
    const bool lets = P.v < 0.5 && c.aggression < 0.6 && t_ - P.heldAt > 15 && dm::abs(r.l) < 6;  // or waits behind it, for long
    if (r.f > 0 && r.f < 55 && (lets || dm::abs(r.l) < c.width / 2 + 1.2))
      for (const ActorPtr& z : statics_) {
        const Rel v(z->x - c.x, z->y - c.y, dm::cos(c.h), dm::sin(c.h));
        if (v.f < 0 || v.f < r.f - 14 || v.f > r.f + 9 || dm::abs(v.l) > 8 || dm::abs(v.l) < 1.5) continue;
        const double d = v.f - c.length / 2 - z->length / 2 - 11;
        if (d > c.v * c.v / 9 - 1) stop(dm::mx(0, d), Why::Give, 0, 0);
        else if (!lets && d < -1 && c.v < 0.3 && c.backing <= 0 && c.stuckFor > 1 && canBackUp(c)) { c.backing = 2.5; c.wait = 0; }
        break;
      }
  }
  if (c.ending < 6) c.dead = true;
  if (c.stopFor > 0) {
    c.stopFor -= dt;
    stop(0, Why::Stop);
    if (c.stopFor <= 0) c.wait = 0;
  }

  if (c.holdUntil > t_) stop(0, Why::Give);  // has just backed up: the others first

  if (drivers_) { const double d = drivers_->lets(*this, c); if (d < 1e8) stop(d, Why::Give, 0, 0); }

  // follow at a chosen headway, or brake smoothly to a line
  const double T = c.headway >= 0 ? c.headway : 1.5 - c.aggression * 0.8, s0 = c.kind == Kind::Scooter ? 1 : 1.9 - c.aggression * 0.7, dv = c.v - vl;
  const double ss = s0 + dm::mx(0, c.v * T + c.v * dv / (2 * dm::sqrt(c.accel * c.comfort)));
  double a = c.accel * (1 - dm::pow4(c.v / dm::mx(0.5, v0)) - (gap < 1e8 ? dm::sq(ss / dm::mx(0.15, gap)) : 0));
  if (why == Why::Signal || why == Why::Sign || why == Why::Box) {
    a = c.accel * (1 - dm::pow4(c.v / v0));
    const double need = c.v * c.v / (2 * dm::mx(0.15, gap));
    if (need > 1.3 || gap < 2.5) a = gap < 0.3 ? -dm::mx(need, 1) : -need;  // at the line stand still: whoever creeps on is past it before the light changes
  }
  if (letBy) a = dm::mn(a, c.v > P.v - 1.5 ? -2.5 : 0);
  c.acc = dm::clamp(a, tram && why == Why::Ped ? -3 : -7, c.accel);
  if (c.touches >= 0 && gap > 0.3) { why = Why::Car; c.leadId = c.touches; }  // the way looks free, but bumper to bumper it is not
  c.touches = -1;
  c.why = why;
  c.gap = gap;
  if (drivers_) drivers_->temper(*this, c);

  // queues inherit the reason they wait, so nobody grows impatient at a red light
  const Actor* lead = why == Why::Car && c.leadId > 0 ? carById(c.leadId) : nullptr;
  if (why == Why::Signal || why == Why::Stop || why == Why::Ped) c.heldAt = t_;
  else if (why == Why::Car && c.leadId == 0) c.heldAt = dm::mx(c.heldAt, P.heldAt);
  else if (lead && lead->v < 0.5) c.heldAt = dm::mx(c.heldAt, lead->heldAt);
  if (lead && c.lane > 0 && c.v < 0.35 && c.wait > 1 && lead->v < 0.35 && lead->leadId == c.id && dm::cos(lead->h - c.h) < -0.7) c.lane--;  // nose to nose: keep right
  if (t_ - c.heldAt < 4) {
    c.wait = 0;
  } else if (c.v < 0.35 && (why == Why::Give || why == Why::Car || why == Why::Box)) {
    c.wait += dt;
    if (c.wait > 3 + (c.id % 3) && mustBackUp(c)) { c.backing = 2.5; c.wait = 0; }
    else if (c.wait > 8 + (c.id % 6) && c.leadId != 0) { c.ghost = 2.2; c.wait = 0; }
  } else if (c.v > 1) {
    c.wait = 0;
  }
}

// Would moving by (mx, my) push this vehicle into another one, or deeper into it? Then heldBy_ says which one.
// With rub, touching along the side or with one behind holds nobody: aside_ then points away from the other one.
bool Sim::touching(const Actor& c, double mx, double my, bool rub) {
  const double C = dm::cos(c.h), S = dm::sin(c.h), k = dm::mx(0, c.length / 2 - c.width / 2), far = dm::hypot(mx, my);
  aside_ = {0, 0};
  for (const ActorPtr& ptr : nearby_) {
    const Actor& o = *ptr;
    if (&o == &c || o.dead || dm::abs(o.z - c.z) > 3 || (ptr == player_ && c.freeUntil > t_ && !keen_) || (c.slipUntil > t_ && ptr != player_ && !queueAhead(c, o)) || !within(o.x - c.x, o.y - c.y, (c.length + o.length) / 2 + 1 + far)) continue;
    const double r = (c.width + o.width) / 2 - 0.1;
    double now = 1e9, then = 1e9, ax = 0, ay = 0;
    const auto near = [&](double x, double y) {
      for (int i = c.length > 8 ? 1 : -1; i < 2; ++i) {
        const double dx = c.x + C * k * i - x, dy = c.y + S * k * i - y, d = dm::hypot(dx + mx, dy + my);
        now = dm::mn(now, dm::hypot(dx, dy));
        if (d < then) { then = d; ax = dx; ay = dy; }
      }
    };
    if (!o.trail.empty() && o.length > 8) {
      body(o, bodyScratch_);
      for (const Pose& q : bodyScratch_) near(q.x, q.y);
    } else {
      const double m = dm::mx(0, o.length / 2 - o.width / 2), cx = dm::cos(o.h), sy = dm::sin(o.h);
      for (int j = -1; j < 2; ++j) near(o.x + cx * m * j, o.y + sy * m * j);
    }
    if (then >= r || then >= now) continue;
    if (!rub || (now - then > 0.35 * far && (o.x - c.x) * mx + (o.y - c.y) * my > 0)) { heldBy_ = o.id; return true; }
    aside_ = {ax / now, ay / now};
  }
  return false;
}

bool Sim::pedBehind(const Actor& c, double d, double r) const {
  const double x = c.x - dm::cos(c.h) * (c.length / 2 + d), y = c.y - dm::sin(c.h) * (c.length / 2 + d);
  return std::any_of(onRoad_.begin(), onRoad_.end(), [x, y, r](const Pedestrian* q) { return within(q->x - x, q->y - y, r); });
}

bool Sim::canBackUp(const Actor& c) {
  return c.kind != Kind::Tram && c.length <= 8 && c.s > 2.7 && !touching(c, dm::cos(c.h) * -3.5, dm::sin(c.h) * -3.5, false) && !pedBehind(c, 1.5, 3);
}

// The learner stands in this driver's way and does not move: back up once, and only then squeeze past.
void Sim::getRound(Actor& c) {
  if (!c.yielded && canBackUp(c)) { c.yielded = true; c.backing = 2.5; return; }
  c.freeUntil = t_ + 5;
  c.ghost = 4;
}

// Several drivers who wait for one another in a circle never get away by waiting. One of them, with free road behind, backs up a little.
bool Sim::mustBackUp(const Actor& c) {
  const auto waits = [](const Actor& o) { return o.v < 0.3 && (o.why == Why::Car || o.why == Why::Give || o.why == Why::Box); };
  const Actor *o = &c, *who = nullptr;
  for (int i = 0; i < 8; ++i) {
    if (canBackUp(*o) && (!who || o->id > who->id)) who = o;
    o = o->leadId > 0 ? carById(o->leadId) : nullptr;
    if (!o || !waits(*o)) return false;
    if (o == &c) return who == &c;
  }
  return false;
}

// One in front who goes my way: whoever lets himself out of a knot still queues behind him.
bool Sim::queueAhead(const Actor& c, const Actor& o) {
  const double C = dm::cos(c.h), S = dm::sin(c.h), f = (o.x - c.x) * C + (o.y - c.y) * S;
  return dm::cos(o.h - c.h) > 0.85 && f > (c.length + o.length) / 2 - 0.9;
}

// Does this one stand behind others at a light or a crossing? Then waiting is right.
bool Sim::inQueue(const Actor& c) const {
  const Actor* o = &c;
  for (int i = 0; i < 12; ++i) {
    if (o->why == Why::Signal || o->why == Why::Ped || o->why == Why::Stop) return true;
    o = o->leadId > 0 ? carById(o->leadId) : nullptr;
    if (!o) return false;
  }
  return false;
}

// The learner stands in a knot with others, and no light holds them: every two seconds one of the others finds a way out, at walking pace.
void Sim::loosen() {
  const Player& P = *player_;
  if (dm::abs(P.v) > 0.3 || t_ - P.heldAt < 12 || t_ < knotAt_) return;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);
  Actor* who = nullptr;
  double least = 16;
  for (const ActorPtr& ptr : cars_) {
    Actor& c = *ptr;
    if (c.dead || c.v > 0.3 || c.stuckFor < 8 || c.why == Why::Signal || c.why == Why::Ped || c.why == Why::Stop || c.slipUntil > t_) continue;
    if (inQueue(c)) continue;
    const double dx = c.x - P.x, dy = c.y - P.y, d = dm::hypot(dx, dy) + (dx * pc + dy * ps < 0 ? 6 : 0);
    if (d < least) { least = d; who = &c; }
  }
  if (!who) return;
  knotAt_ = t_ + 2;
  who->slipUntil = who->freeUntil = t_ + 5;
  who->ghost = 4;
  who->backing = 0;
  who->stuckFor = 0;
}

// Is this driver the one to let out of a circle in which everybody waits for the next one?
bool Sim::inKnot(const Actor& c) const {
  const Actor* o = &c;
  double longest = c.stuckFor;
  for (int i = 0; i < 12; ++i) {
    o = o->leadId > 0 ? carById(o->leadId) : nullptr;
    if (!o || o->v > 0.3 || o->id > c.id) return false;
    if (o == &c) return longest > 15;
    longest = dm::mx(longest, o->stuckFor);
  }
  return false;
}

// Somebody comes the other way and there is not much room: how far to keep to the right of the usual line, as far as the kerb and the parked cars allow.
double Sim::meetRight(const Actor& me, const Edge& e, double s, double base) const {
  if (e.oneWay && !std::any_of(nearby_.begin(), nearby_.end(), [](const ActorPtr& o) { return o->kind == Kind::Tram; })) return 0;
  const Pose at = e.at(s);
  const double c = dm::cos(at.h), sn = dm::sin(at.h);
  double need = base;
  for (const ActorPtr& ptr : nearby_) {
    const Actor& o = *ptr;
    if (&o == &me || o.isStatic || o.dead || o.goneAt != 0 || dm::abs(o.z - me.z) > 3 || dm::cos(o.h - at.h) > -0.7) continue;
    const double dx = o.x - me.x, dy = o.y - me.y, f = dx * c + dy * sn;
    if (f < -(me.length + o.length) / 2 - 1 || f > 24 + o.v * 3 + me.v * 2) continue;
    const Projection j = e.project(o.x, o.y);
    double lat = j.lat;
    if (j.d > e.width / 2 + 1) { if (dm::abs(e.hd.front() - at.h) + dm::abs(e.hd.back() - at.h) > 0.3 || dm::abs(o.h - at.h) < 1) continue; lat = (o.x - at.x) * sn - (o.y - at.y) * c; }
    if (dm::abs(lat) > e.width / 2 + 1) continue;
    need = dm::mx(need, lat + (o.width + me.width) / 2 + 0.35);
  }
  if (need <= base + 0.05) return 0;
  double most = e.width / 2 - me.width / 2 - 0.1;
  const Pose mid = e.at(dm::mn(e.len, s + 8));
  eachParkedNear(mid.x, mid.y, [&](const ActorPtr& o) {
    const Projection j = e.project(o->x, o->y);
    if (j.lat > base - 0.3 && j.s > s - 5 && j.s < s + 22) most = dm::mn(most, j.lat - (dm::abs(dm::sin(o->h - j.h)) > 0.5 ? o->length : o->width) / 2 - me.width / 2 - 0.35);
    return false;
  });
  return dm::mx(0, dm::mn(need, most) - base);
}

// Metres between the learner and this vehicle if it stood in this pose; below 0 is a contact.
double Sim::learnerGap(const Actor& c, double x, double y, double h) const {
  const Player& P = *player_;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h), C = dm::cos(h), S = dm::sin(h), k = dm::mx(0, c.length / 2 - c.width / 2);
  double gap = 1e9;
  for (int i = -1; i < 2; ++i)
    for (int j = -1; j < 2; ++j) gap = dm::mn(gap, dm::hypot(P.x + pc * 1.25 * i - x - C * k * j, P.y + ps * 1.25 * i - y - S * k * j));
  return gap - (0.82 + c.width / 2 - 0.1);
}

void Sim::move(Actor& c, double dt) {
  if (c.backing > 0) {  // slowly back along the lane, to let the others out
    c.backing -= 0.8 * dt;
    if (c.backing <= 0 || c.s < 0.1 || touching(c, dm::cos(c.h) * -0.5, dm::sin(c.h) * -0.5, false) || pedBehind(c, 0.6, 1.6)) { c.backing = 0; c.v = 0; c.holdUntil = t_ + 3; return; }
    c.v = -0.8;
    c.s += c.v * dt;
    const PathSample m = ahead(c, 0);
    const double e = dm::wrap(m.h - c.h), lim = 0.8 / (c.length * 0.62) * dt, k = 1.1 * dt;
    c.h += dm::clamp(e, -lim, lim);
    c.x += dm::cos(c.h) * c.v * dt;
    c.y += dm::sin(c.h) * c.v * dt;
    const double ex = (m.x - c.x) * k, ey = (m.y - c.y) * k;
    if (!touching(c, ex, ey, false)) { c.x += ex; c.y += ey; }
    c.braking = false;
    return;
  }
  const Player& P = *player_;
  double acc = c.acc;
  if (keen_ || !(c.freeUntil > t_)) {  // nobody drives into the learner through inattention
    const double dx = P.x - c.x, dy = P.y - c.y;
    if (dm::abs(dx) + dm::abs(dy) < 40) {
      const double C = dm::cos(c.h), S = dm::sin(c.h), f = dx * C + dy * S, l = dm::abs(dx * S - dy * C), dh = P.h - c.h, facing = dm::cos(dh);
      const double cd = dm::abs(facing), sd = dm::abs(dm::sin(dh)), vr = c.v - P.v * facing, g = f - c.length / 2 - 2 * cd - 0.9 * sd;
      if (f > 0 && g < 0.7 + (vr > 0 ? vr * vr / 14 : 0) && l < c.width / 2 + 0.95 * cd + 2.1 * sd && vr > -0.2) {
        acc = -8.5;
        c.ghost = 0;
        if (g < 0.25 && P.v < 0.5) c.v = 0;
        if (c.v < 0.3 && P.v < 0.5 && c.why != Why::Signal && c.why != Why::Stop && (facing < 0.6 || g < -2)) {
          c.blockedFor += dt;
          if (c.blockedFor > 9) { c.blockedFor = 0; getRound(c); }
        }
      }
    }
  }
  if (c.kind == Kind::Tram) {
    for (const Pedestrian* q : onRoad_) {  // a tram brakes gently, but does not move off into somebody
      const Rel r(q->x - c.x, q->y - c.y, dm::cos(c.h), dm::sin(c.h));
      if (r.f > -1.5 && r.f < 1.9 + c.v * c.v / 6 && dm::abs(r.l) < c.width / 2 + 0.4) acc = dm::mn(acc, -3);
    }
  } else {
    for (const Pedestrian* q : onRoad_) {  // and nobody into a person, however impatient
      const double dx = q->x - c.x, dy = q->y - c.y, far = c.length / 2 + 0.6 + c.v * 0.1 + c.v * c.v / 15;
      if (dm::abs(dx) > far + 1 + c.length / 2 || dm::abs(dy) > far + 1 + c.length / 2) continue;
      const Rel r(dx, dy, dm::cos(c.h), dm::sin(c.h));
      if (r.f > c.length / 2 - 0.3 && r.f < far && dm::abs(r.l) < c.width / 2 + 0.3) { acc = -8.5; c.ghost = 0; }
      if (c.trail.empty() || c.length < 8) {
        if (dm::abs(r.f) < c.length / 2 && dm::abs(r.l) < c.width / 2 + 0.2) acc = -8.5;  // squeezing past
        continue;
      }
      body(c, bodyScratch_);  // nor with the side of a long bus that swings round
      for (const Pose& p : bodyScratch_) {
        const Rel z(q->x - p.x, q->y - p.y, dm::cos(p.h), dm::sin(p.h));
        if (dm::abs(z.f) < 1.5 && dm::abs(z.l) < c.width / 2 + 0.45) acc = -8.5;
      }
    }
  }
  if (c.ghost > 0) c.ghost -= dt;
  c.v = dm::mx(0, c.v + acc * dt);
  if (c.ghost > 0 && c.v < 1.2 && c.gap > 0.2 && c.why != Why::Signal && c.why != Why::Ped && c.why != Why::Stop && (c.freeUntil > t_ || !(c.leadId == 0 && c.gap < 3))) c.v = 1.2;
  if (c.v > 0 && c.kind != Kind::Tram) {
    if (touching(c, dm::cos(c.h) * 0.3, dm::sin(c.h) * 0.3, true)) { c.v = c.v > 1.2 ? dm::mx(0, c.v - 25 * dt) : 0; c.touches = heldBy_; }
    else { c.x += aside_.x * 0.6 * c.v * dt; c.y += aside_.y * 0.6 * c.v * dt; }
  }
  c.braking = c.acc < -0.6 || (c.v < 0.3 && c.why != Why::None);
  c.s += c.v * dt;
  while (c.s > c.edge->len) {
    if (c.next.empty()) { c.dead = true; return; }
    c.s -= c.edge->len;
    const Edge* e = c.next.front();
    c.next.erase(c.next.begin());
    c.came = c.edge;
    c.cameOff = c.off;
    if (!e->tram) {
      c.lane = City::laneMap(*c.edge, c.lane, *e);
      const Projection j = e->project(c.x, c.y);
      Pose z;
      if (keen_ && roundCorner(*c.came, c.cameOff, *e, e->laneOff(c.lane) + c.bias + c.right, 0, z)) c.off = e->laneOff(c.lane) + c.bias + c.right;  // the corner leads into the lane
      else if (j.d < 7) c.off = dm::clamp(j.lat, -e->width / 2, e->width / 2);
    }
    c.edge = e;
  }
  const auto leaveTrail = [&c](double x, double y, std::size_t keep) {
    if (c.trail.empty() || dm::hypot(c.trail.back().x - x, c.trail.back().y - y) > 0.7) c.trail.push_back({x, y, c.h});
    if (c.trail.size() > keep) c.trail.erase(c.trail.begin());
  };
  if (c.kind == Kind::Tram) {  // smooth the rail polyline
    const Pose q = c.edge->at(c.s), w = c.edge->at(dm::mn(c.edge->len, c.s + 2));
    c.x = q.x;
    c.y = q.y;
    c.h += dm::clamp(dm::wrap(w.h - c.h), -0.5 * dt * dm::mx(1, c.v), 0.5 * dt * dm::mx(1, c.v));
    leaveTrail(c.x, c.y, 60);
    return;
  }
  c.z = c.edge->zAt(c.s);
  const double want = c.holds ? c.off : c.edge->laneOff(c.lane) + c.bias + c.right, r = c.lateralRate * dt * dm::clamp(c.v / 4, c.avoid || c.right > 0 ? 0.45 : 0.1, 1.6);
  c.off += dm::clamp(want - c.off, -r, r);
  if (c.v > 0.02) {
    const double x0 = c.x, y0 = c.y, h0 = c.h;
    const PathSample q = ahead(c, 1.5 + c.length * 0.35 + c.v * 0.32);
    const double dx = q.x - c.x, dy = q.y - c.y, dd = dm::hypot(dx, dy), e = dm::wrap(dm::atan2(dy, dx) - c.h);
    const double lim = dm::mx(c.v, 0.6) / (c.length * 0.62) * 0.95 * dt, st = dm::clamp(e, -lim, lim);
    c.h += st * (dm::abs(e) > lim ? 1 : 0.5);
    c.x += dm::cos(c.h) * c.v * dt;
    c.y += dm::sin(c.h) * c.v * dt;
    const PathSample m = ahead(c, 0);
    const double ex = m.x - c.x, ey = m.y - c.y, er = dm::hypot(ex, ey), k = dm::mn(1, dt * dm::mn(er > 5 ? 3 : 1.1, 4 / dm::mx(er, 0.1)));  // never faster than 4 m/s
    if (!touching(c, ex * k, ey * k, false)) { c.x += ex * k; c.y += ey * k; }
    if (dd < 0.01) c.h = m.h;
    if (keen_ && c.length <= 8 && within(P.x - c.x, P.y - c.y, 8)) {  // no turning or squeezing into the side of the learner: straight on past, or stand
      const double was = learnerGap(c, x0, y0, h0);
      if (was > 0 && learnerGap(c, c.x, c.y, c.h) < dm::mn(was, 0.15)) {
        const double x1 = x0 + dm::cos(h0) * c.v * dt, y1 = y0 + dm::sin(h0) * c.v * dt;
        const bool past = learnerGap(c, x1, y1, h0) >= dm::mn(was, 0.15);
        c.x = past ? x1 : x0;
        c.y = past ? y1 : y0;
        c.h = h0;
        if (!past) { c.v = 0; c.touches = 0; }
      }
    }
  }
  if (c.length > 8) leaveTrail(c.x + dm::cos(c.h) * (c.length / 2 - 1.2), c.y + dm::sin(c.h) * (c.length / 2 - 1.2), 40);
  if (!c.indicatorSet || t_ > c.indicatorNext) {
    c.indicatorSet = true;
    c.indicatorNext = t_ + 0.8;
    c.indicatorHeld = dm::abs(c.turnAngle) > 0.4 && c.aggression < 0.62 && !(land_ && c.manners > 1 - land_->habits.noIndicator) ? (c.turnAngle > 0 ? -1 : 1) : 0;
    if (c.kind == Kind::Bike) c.indicatorHeld = 0;
  }
  c.indicator = c.indicatorHeld;
}

}  // namespace citydrive
