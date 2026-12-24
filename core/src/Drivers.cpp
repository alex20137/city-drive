// Other drivers who behave like people (see Drivers.h).
//
// Where the numbers come from. Known: a horn after 7 to 9 s behind a car that stands at green is the middle of a field study (Doob and Gross 1968);
// 0.7 s to brake when expected, 1.25 s for brake lights, 1.5 s for a surprise (Green 2000); queues at a light move off about 2 s per car, 2 s lost
// at the start (Highway Capacity Manual). From memory, not looked up again. All shares of characters, chances and seconds between situations are GUESSES.
#include "SimShared.h"
#include "citydrive/Drivers.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

namespace {
struct Type { double push, react, lag, patience, care, dream, pushes; };
constexpr Type kTypes[] = {
    // push  react lag  patience care dream pushes
    {0.14, 0.9, 0.1, 11, 0.7, 0.00, 0},      // Careful
    {0.34, 0.7, 0.3, 7.5, 0.0, 0.02, 0},     // Ordinary
    {0.28, 1.1, 0.6, 12, 0.2, 0.25, 0},      // Dreamer
    {0.22, 0.8, 0.2, 14, 0.4, 0.00, 0},      // Courteous
    {0.62, 0.45, 0.3, 3.5, 0.0, 0.02, 0.3},  // Hurried
    {0.86, 0.3, 0.4, 1.8, 0.0, 0.02, 0.8},   // Pushy
};
constexpr double kShare[4][6] = {  // calm, normal, busy, rough
    {0.30, 0.46, 0.06, 0.16, 0.02, 0.00},
    {0.15, 0.50, 0.08, 0.12, 0.13, 0.02},
    {0.08, 0.38, 0.08, 0.08, 0.28, 0.10},
    {0.04, 0.26, 0.08, 0.04, 0.35, 0.23},
};
constexpr double kEvery[] = {70, 32, 19, 12};
constexpr double kReact = 1.5, kSoft = 3;
}  // namespace

const char* name(Nature n) {
  static const char* const names[] = {"careful", "ordinary", "dreamer", "courteous", "hurried", "pushy"};
  return names[static_cast<int>(n)];
}
const char* name(Act a) {
  static const char* const names[] = {"honk", "wave", "tookpriority", "cutin", "scooter", "bus", "taxi", "dropoff", "doublepark", "dream"};
  return names[static_cast<int>(a)];
}
const char* name(Reason r) {
  static const char* const names[] = {"", "green", "freejunction", "slow", "stands", "waitsforperson", "waitsfortraffic"};
  return names[static_cast<int>(r)];
}

double Drivers::need(double v, double gap) {
  if (v < 0.1) return 0;
  const double left = gap - v * kReact;
  return left < 0.3 ? 99 : v * v / (2 * left);
}

Drivers::Drivers(int stress, Manners habits, uint32_t seed)
    : stress_(stress < 1 ? 1 : stress > 4 ? 4 : stress), habits_(habits), seed_(seed), rng_(seed * 2654435761u ^ 0x5bd1e995u) {
  every_ = kEvery[stress_ - 1];
}

const Mind* Drivers::mind(int id) const {
  const auto it = std::lower_bound(minds_.begin(), minds_.end(), id, [](const Mind& m, int n) { return m.id < n; });
  return it != minds_.end() && it->id == id ? &*it : nullptr;
}
Mind* Drivers::find(int id) { return const_cast<Mind*>(mind(id)); }

void Drivers::born(Actor& c) {
  if (c.kind == Kind::Tram || c.kind == Kind::Siren) return;
  Rng R(seed_ * 40503u ^ static_cast<uint32_t>(c.id) * 2654435761u);
  Mind m;
  m.id = c.id;
  double r = R.next();
  int n = 0;
  while (n < 5 && (r -= kShare[stress_ - 1][n]) > 0) ++n;
  if (c.kind == Kind::Bus && n > 3) n = 1;  // a bus driver does not race
  m.nature = static_cast<Nature>(n);
  const Type& T = kTypes[n];
  const auto about = [&R](double v, double by) { return v * (1 - by + 2 * by * R.next()); };
  m.react = about(T.react, 0.35);
  m.lag = about(T.lag, 0.5);
  m.patience = about(T.patience, 0.35);
  m.care = about(T.care, 0.5);
  m.dream = T.dream;
  m.pushes = R.next() < T.pushes;
  c.aggression = dm::clamp(T.push + (R.next() - 0.5) * 0.16 + (c.kind == Kind::Taxi || c.kind == Kind::Scooter ? 0.08 : 0), 0, 1);
  c.limitFactor = (0.86 + c.aggression * 0.42) * about(1, 0.05);
  c.headway = (1.5 - c.aggression * 0.8) * about(1, 0.15);
  minds_.push_back(m);
}

double Drivers::care(const Actor& c) const {
  const Mind* m = mind(c.id);
  return m ? m->care : 0;
}

void Drivers::tell(Sim& s, const Actor& c, Act a, Reason r, bool atLearner, bool right, double need) {
  DriverEvent e;
  e.t = s.t_; e.act = a; e.reason = r; e.who = c.id; e.kind = c.kind; e.x = c.x; e.y = c.y;
  e.atLearner = atLearner; e.learnerIsRight = right; e.need = need;
  if (const Mind* m = mind(c.id)) e.nature = m->nature;
  if (c.edge) e.street = c.edge->way;
  else if (s.player_->edge) e.street = s.player_->edge->way;
  events_.push_back(e);
}

// Two ways cross and the usual rules have spoken. mine and his: metres to the place where they meet; cross: his heading there against mine.
bool Drivers::gives(Sim& s, Actor& c, const Actor& o, double mine, double his, double ti, double tj, double cross, bool give) {
  Mind* m = find(c.id);
  if (!m || o.kind == Kind::Tram || o.kind == Kind::Siren) return give;
  const bool learner = &o == s.player_.get();
  const bool a = c.sign < 25, b = o.sign < 25, his1 = a != b ? a : cross > 0;  // is the other one first?
  if (mine - c.length / 2 < 1) return give;                                    // already there: standing still in the way helps nobody
  if (m->tookFrom == o.id && s.t_ < m->took + 4) return false;                 // has begun, and goes on
  const double room = his - o.length / 2 - 2.4, n = need(dm::mx(0, o.v), room);
  if (learner && !give && his1 && n > kSoft) return true;  // however pushy: not where the learner would have to brake hard
  if (!give || !his1 || !m->pushes || tj < 2 || tj < ti - 1 || n > (learner ? kSoft : 2.5) || c.why == Why::Ped) return give;
  if (learner && (stress_ < 2 || s.t_ < waveNext_ - 6)) return give;
  m->tookFrom = o.id;
  m->took = s.t_;
  if (learner) tell(s, c, Act::TookPriority, Reason::None, true, true, n);
  return false;
}

// The learner has waited at a give-way line for a while, and this one, who has priority, comes slowly: some stop and wave.
double Drivers::lets(Sim& s, Actor& c) {
  const Player& P = *s.player_;
  const bool mine = waver_ == c.id && s.t_ < waveUntil_;
  if (!mine && (waver_ >= 0 || s.t_ < waveNext_ || still_ < 2 || P.sign > 5 || c.v > 8 || c.v < 0.5 || (P.signal.valid && P.signal.dist < 25))) return 1e9;
  if (!within(P.x - c.x, P.y - c.y, 32) || dm::abs(P.v) > (mine ? 4 : 0.5)) return 1e9;
  if (!mine) {
    const Mind* m = mind(c.id);
    if (!m || (m->nature != Nature::Courteous && (m->nature != Nature::Careful || c.id % 2)) || c.sign < 25 || c.why == Why::Signal || c.kind == Kind::Bus) return 1e9;
  }
  for (const PathSample& q : c.samples) {
    if (q.d > 28) break;
    for (double d = 2; d < 15; d += 2.4) {
      const Sim::RoutePoint r = s.playerPath(d);
      if (!r.e) break;
      const Pose p = r.e->at(r.s, r.e->laneOff(0));
      const double turn = dm::abs(dm::wrap(p.h - q.h));
      if (!within(p.x - q.x, p.y - q.y, 2.6) || turn < 0.5 || turn > 2.75) continue;
      const double g = q.d - c.length / 2 - 3.5;
      if (!mine) {
        if (g < 3 || c.v * c.v / (2 * g) > 1.8) return 1e9;
        waver_ = c.id;
        waveUntil_ = s.t_ + 8;
        tell(s, c, Act::Wave);
      }
      return dm::mx(0, g);
    }
  }
  return 1e9;
}

void Drivers::temper(Sim& s, Actor& c) {
  Mind* m = find(c.id);
  if (!m) return;
  const double acc = c.acc, t = s.t_;

  if (m->drop == 1) {  // stops at the right to let somebody out
    if (c.v > 0.2) c.acc = dm::mn(c.acc, -1.7);
    else { m->drop = 2; c.stopFor = 9 + rng_.next() * 7; }
    return;
  }
  if (m->drop == 2) {
    if (c.stopFor <= 0) { m->drop = 0; c.hazard = false; c.bias = 0; }
    return;
  }

  if (c.v < 0.3) {
    m->waiting += 0.1;
    if (acc <= 0.1) {
      m->go = -1;
      m->from = static_cast<uint8_t>(c.why);
    } else {
      const Why from = static_cast<Why>(m->from);
      if (m->go < 0) {
        double wait = m->react;
        if (from == Why::Give || from == Why::Sign) wait = m->react * 0.6 + m->care * 0.8;  // looks once more
        if (from == Why::Signal && rng_.next() < m->dream) {
          wait += 1.5 + rng_.next() * 3;
          tell(s, c, Act::Dream, Reason::Green, false);
        }
        m->go = t + wait;
      }
      if (t < m->go) c.acc = 0;
    }
  } else {
    m->go = -1;
    if (c.v > 1.5) m->waiting = m->crept = 0;
  }

  // sees it a moment late, but only where there is room for that
  if (c.v > 3 && acc < -0.8 && (c.why == Why::Car || c.why == Why::Signal)) {
    if (m->was > -0.3) m->lagUntil = t + m->lag;
    if (t < m->lagUntil && c.gap > 3 + c.v * 0.7 + c.v * c.v / 9) { c.acc = dm::mn(0, dm::mx(acc, m->was)); return; }
  }
  m->was = acc;

  // waits to be let in, and creeps forward
  if (c.why == Why::Give && c.leadId > 0 && m->waiting > 1.5 && m->crept < 1.2 && c.gap > 0.7 && c.v < 0.7 && !(c.holdUntil > t) && m->nature != Nature::Careful && c.kind != Kind::Bus) {
    c.acc = dm::clamp((0.45 - c.v) * 2, -2, 0.9);
    m->crept += c.v * 0.1;
  }
}

void Drivers::step(Sim& s, double dt) {
  const Player& P = *s.player_;
  still_ = dm::abs(P.v) < 0.4 ? still_ + dt : 0;
  if (waver_ >= 0 && (s.t_ > waveUntil_ || (dm::abs(P.v) > 2 && P.sign > 25))) { waver_ = -1; waveNext_ = s.t_ + 20; }
  beside(s, dt);
  tick_ -= dt;
  if (tick_ > 0) return;
  tick_ = 0.1;
  honking(s, 0.1);
  if (s.t_ > swept_ + 5) {  // forget who is gone
    swept_ = s.t_;
    std::size_t k = 0;
    const auto& C = s.cars_;
    minds_.erase(std::remove_if(minds_.begin(), minds_.end(), [&](const Mind& m) {
      while (k < C.size() && C[k]->id < m.id) ++k;
      return !(k < C.size() && C[k]->id == m.id);
    }), minds_.end());
  }
}

void Drivers::honking(Sim& s, double dt) {
  const Player& P = *s.player_;
  // Why does the learner stand or crawl, and is that right?
  Reason why = Reason::None;
  bool right = false;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);
  const bool queue = s.lead_ && s.leadGap_ < 9 && s.lead_->v < 1.5;
  if (P.edge && !s.done_ && !P.reverse) {
    const bool person = std::any_of(s.onRoad_.begin(), s.onRoad_.end(), [&](const Pedestrian* q) { const Rel r(q->x - P.x, q->y - P.y, pc, ps); return r.f > 0 && r.f < 13 && dm::abs(r.l) < 5.5; });
    const bool red = P.signal.valid && P.signal.light != Light::Green && P.signal.dist < 40;
    if (dm::abs(P.v) < 0.5) {
      if (red || queue) why = Reason::None;
      else if (person) { why = Reason::WaitsForPerson; right = true; }
      else {
        const bool traffic = std::any_of(s.cars_.begin(), s.cars_.end(), [&](const ActorPtr& o) {  // somebody crosses in front, or comes
          if (!within(o->x - P.x, o->y - P.y, 45) || (o->v < 1 && !within(o->x - P.x, o->y - P.y, 9)) || dm::abs(dm::sin(o->h - P.h)) < 0.35) return false;
          const Rel r(o->x - P.x, o->y - P.y, pc, ps);
          const double side = r.l * ((dm::cos(o->h) * ps - dm::sin(o->h) * pc) > 0 ? -1 : 1);  // metres until it is in front of me; behind: gone past
          return r.f > 0 && r.f < 22 && side > -3 && side < o->v * 5 + 3;
        });
        if (traffic) { why = Reason::WaitsForTraffic; right = true; }
        else if (s.waitGreen_ > 0) why = Reason::Green;
        else if (P.sign < 5) why = Reason::FreeJunction;
        else if (still_ > 2 && P.signal.valid && P.signal.dist < 14) why = Reason::Green;
        else if (still_ > 2 && P.offRoad <= 0 && !P.parked) why = Reason::Stands;
      }
    } else {
      const Guide g = s.guide();
      const bool slow = P.v * 3.6 < P.edge->limitKmh * 0.5 && !(s.lead_ && s.leadGap_ < 25) && !red && !person && P.sign > 25 && !(g.valid && g.dist < 45) && P.edge->way->cls > 0 && P.offRoad <= 0;
      slow_ = slow ? slow_ + dt : dm::mx(0, slow_ - 2 * dt);
      if (slow_ > 3) why = Reason::Slow;
    }
  }
  if (dm::abs(P.v) < 0.5) slow_ = 0;
  if (why != reason_) { held_ = 0; reason_ = why; }
  right_ = right;
  held_ = why == Reason::None ? 0 : held_ + dt;

  const Actor* next = nullptr;
  double nearest = 14;
  if (why != Reason::None && s.t_ > honkNext_)
    for (const ActorPtr& o : s.cars_) {
      if (o->kind == Kind::Tram || o->kind == Kind::Siren || !within(o->x - P.x, o->y - P.y, 20) || dm::cos(o->h - P.h) < 0.8) continue;
      const Rel r(o->x - P.x, o->y - P.y, pc, ps);
      const double g = -r.f - (o->length + P.length) / 2;
      if (g < 0 || g > nearest || dm::abs(r.l) > 1.8) continue;
      nearest = g;
      next = o.get();
    }
  if (next) {
    Mind* m = find(next->id);
    // Behind somebody who rightly waits, only those with little patience honk, and only on busy days
    const double k = why == Reason::Green ? 1 : why == Reason::FreeJunction ? 1.3 : why == Reason::Slow ? 1.6 : why == Reason::Stands ? (P.hazard ? 2.5 : 1.2) : why == Reason::WaitsForTraffic ? 4 : 2;
    const bool would = m && s.t_ > m->honkedAt + 4 + m->patience && (!right || (stress_ > 2 && m->nature >= Nature::Hurried));
    if (would && held_ > m->patience * k) {
      m->honkedAt = s.t_;
      honkNext_ = s.t_ + 2.5;
      s.honkT_ = s.t_;
      s.honk_ = {next->x, next->y};
      tell(s, *next, Act::Honk, why, true, right);
      s.emit(EventKind::Other, Code::Honk);
    }
  }

  // and at one another: behind one who dreams at green
  for (const ActorPtr& o : s.cars_) {
    if (o->v > 0.3 || o->leadId <= 0 || o->why != Why::Car || o->gap > 6) continue;
    const Mind* l = mind(o->leadId);
    if (!l || l->go < s.t_ || static_cast<Why>(l->from) != Why::Signal) continue;
    Mind* m = find(o->id);
    if (!m || s.t_ < m->honkedAt + 10 || s.t_ < l->go - 6 || l->waiting < 1) continue;
    if (l->seen != l->go) { const_cast<Mind*>(l)->seen = l->go; m->was = 0; m->honkedAt = dm::mx(m->honkedAt, s.t_ - 10 + dm::mn(m->patience * 0.4, 4)); continue; }  // sees it now, honks a little later
    m->honkedAt = s.t_;
    const_cast<Mind*>(l)->go = dm::mn(l->go, s.t_ + 0.7);  // wakes up
    tell(s, *o, Act::Honk, Reason::Green, false);
  }
}

// --- what a learner fears -------------------------------------------------------------------------

void Drivers::direct(Sim& s, double dt) {
  const Player& P = *s.player_;
  if (s.done_ || !P.edge) return;
  // The street the learner asked for: there somebody in a hurry is behind them (their own account, no measured habit).
  if (stress_ > 1 && s.t_ > streetNext_ && P.v > 2 && P.edge->way->name.find("Radu Beller") != std::string::npos) streetNext_ = s.t_ + (taxi(s, false) ? 90 : 1);
  next_ -= dt;
  if (next_ > 0) return;
  // weights: scooter, double parking, cut-in, bus, drop-off, taxi, person who steps out, siren. Local ones after COUNTRY_RULES.md, "Events"
  double w[8] = {1, 1, 1, 1, 1, stress_ > 1 ? 1.0 : 0, stress_ > 2 ? 1.0 : 0, stress_ > 3 ? 0.3 : 0};
  if (stress_ == 1) w[2] = 0.3;
  if (habits_ == Manners::Bucharest) { w[2] = 1.3; w[6] *= 2; w[0] = 0.6; }
  if (habits_ == Manners::Milan) { w[0] = 2; w[1] = 2; }
  double total = 0;
  for (double q : w) total += q;
  double r = rng_.next() * total;
  std::size_t i = 0;
  while (i < 7 && (r -= w[i]) > 0) ++i;
  static constexpr Act acts[] = {Act::Scooter, Act::DoublePark, Act::CutIn, Act::Bus, Act::DropOff, Act::Taxi};
  bool ok;
  if (i > 5) ok = !(i == 7 && s.t_ - s.sirenT_ < 100) && s.fire(i == 6 ? Code::Jay : Code::Siren);
  else ok = acts[i] != last_ && start(s, acts[i]);
  if (ok && i == 7) s.sirenT_ = s.t_;
  if (ok && i < 6) last_ = acts[i];
  next_ = ok ? every_ * (0.7 + rng_.next() * 0.7) : 0.7;
}

bool Drivers::start(Sim& s, Act a) {
  switch (a) {
    case Act::Scooter: return scooter(s);
    case Act::Bus: return bus(s);
    case Act::Taxi: return taxi(s, true);
    case Act::DropOff: return dropOff(s);
    case Act::DoublePark:
      if (!s.fire(Code::Parked)) return false;
      tell(s, *s.statics_.back(), a);
      return true;
    case Act::CutIn: {
      const std::size_t n = s.staged_.size();
      const double v = s.player_->v;
      if (!s.fire(Code::Cutin)) return false;
      if (s.staged_.size() > n) tell(s, *s.staged_.back().car, a, Reason::None, true, true, s.staged_.back().on ? need(v, dm::hypot(s.staged_.back().car->x - s.player_->x, s.staged_.back().car->y - s.player_->y) - 4.1) : 0);
      return true;
    }
    default: return false;
  }
}

bool Drivers::scooter(Sim& s) {  // between the learner and the kerb
  const Player& P = *s.player_;
  const Edge& e = *P.edge;
  const double off = P.lat + 1.75, back = P.s - 16;
  if (P.v > 13 || back < 1 || P.offRoad > 0 || dm::cos(P.h - e.at(P.s).h) < 0.9) return false;
  if (off + 0.4 > e.width / 2 - (e.way->parkRight ? 2.1 : 0)) return false;
  const Pose q = e.at(back, off);
  if (!s.isFree(q.x, q.y, 1.5) || s.pedClose()) return false;
  const double most = habits_ == Manners::Bucharest && P.v < 0.5 ? 5.5 : 6.5;  // 20 km/h past a standing queue
  const ActorPtr c = s.add(Kind::Scooter, &e, back, s.lane());
  c->v = dm::mx(most - 0.5, P.v + 3.5); c->speedSet = dm::mx(most, P.v + 4.5); c->aggression = 0.75; c->follow = s.route_;
  c->bias = off - e.laneOff(c->lane);
  c->off = off;
  c->x = q.x; c->y = q.y;
  Sim::Staged g;
  g.code = Code::Filter; g.car = c; g.t = s.t_;
  s.staged_.push_back(std::move(g));
  tell(s, *c, Act::Scooter);
  return true;
}

bool Drivers::bus(Sim& s) {  // stands at the kerb ahead, signals, and pulls out
  const Player& P = *s.player_;
  if (bus_) return false;
  for (double d = 75; d < 135; d += 12) {
    const Sim::RoutePoint q = s.playerPath(d);
    if (!q.e) return false;
    const Edge& e = *q.e;
    if (e.tram || e.width < 6.4 || e.way->parkRight || e.tight || e.way->square || q.s < 16 || e.len - q.s < 32 || !e.z.empty()) continue;
    if (std::any_of(e.crossings.begin(), e.crossings.end(), [&](const auto& c) { return dm::abs(c.s - q.s) < 13; })) continue;
    if (std::any_of(e.signals.begin(), e.signals.end(), [&](const auto& c) { return c.s - q.s > -10 && c.s - q.s < 30; })) continue;
    const double off = e.width / 2 - 1.4;
    const Pose p = e.at(q.s, off);
    if (!s.isFree(p.x, p.y, 12) || (d < 95 && s.inSight(p.x, p.y))) continue;
    const auto& around = s.city_.edgesNear(p.x, p.y);
    if (std::any_of(around.begin(), around.end(), [&](const Edge* z) { return z->way != e.way && z->project(p.x, p.y).d < z->width / 2 + 6; })) continue;
    const ActorPtr c = s.add(Kind::Bus, &e, q.s, 0);
    c->v = 0;
    c->x = p.x; c->y = p.y; c->h = p.h;
    busBias_ = off - e.laneOff(0);
    c->off = off;
    c->bias = busBias_;
    c->aggression = 0.3;
    c->follow = s.route_;
    c->holdUntil = s.t_ + 1e6;
    bus_ = c;
    busAt_ = s.t_;
    busSignal_ = -1;
    return P.v > 0;
  }
  return false;
}

bool Drivers::taxi(Sim& s, bool only) {  // comes up from behind, close, and has no time
  const Player& P = *s.player_;
  const Edge& e = *P.edge;
  const double back = P.s - 18;
  if (taxi_ || back < 1 || P.offRoad > 0 || (only && P.v < 5)) return false;
  const Pose q = e.at(back, e.laneOff(s.lane()));
  if (!s.isFree(q.x, q.y, 3)) return false;
  const ActorPtr c = s.add(only || rng_.next() < 0.5 ? Kind::Taxi : Kind::Car, &e, back, s.lane());
  c->v = P.v + 1; c->aggression = 0.92; c->headway = 0.45; c->limitFactor = 1.3; c->follow = s.route_;
  Mind& m = minds_.back();
  m.nature = Nature::Pushy;
  m.patience = 1.8;
  m.react = 0.3;
  m.dream = 0;
  Sim::Staged g;
  g.code = Code::Tail; g.car = c; g.t = s.t_;
  s.staged_.push_back(std::move(g));
  taxi_ = c;
  taxiAt_ = s.t_;
  taxiPast_ = false;
  tell(s, *c, Act::Taxi);
  return true;
}

bool Drivers::dropOff(Sim& s) {  // the one in front stops to let somebody out
  const Player& P = *s.player_;
  if (!s.lead_ || s.leadGap_ < 9 || s.leadGap_ > 45 || P.v < 3) return false;
  Actor& c = *s.lead_;
  Mind* m = find(c.id);
  if (!m || (c.kind != Kind::Car && c.kind != Kind::Taxi) || c.v < 3 || c.v > 12 || c.lane > 0 || c.turnAngle > 0.2 || c.turnAngle < -0.2 || !c.edge || c.edge->way->cls == 0) return false;
  const double stop = c.v * c.v / 3.4 + 4, at = c.s + stop;
  if (at > c.edge->len - 22 || need(P.v, s.leadGap_ + c.v * c.v / 3.4) > kSoft) return false;
  if (std::any_of(c.edge->crossings.begin(), c.edge->crossings.end(), [&](const auto& q) { return dm::abs(q.s - at) < 10; })) return false;
  if (std::any_of(c.edge->signals.begin(), c.edge->signals.end(), [&](const auto& q) { return dm::abs(q.s - at) < 20; })) return false;
  m->drop = 1;
  c.hazard = true;
  if (!c.edge->way->parkRight) c.bias = dm::mx(0, c.edge->width / 2 - c.width / 2 - 0.2 - c.edge->laneOff(0));
  tell(s, c, Act::DropOff, Reason::None, true, true, need(P.v, s.leadGap_ + c.v * c.v / 3.4));
  return true;
}

// Across only where the learner can stay behind even if this one has to brake at once: its road must be free, and the gap opens, not closes.
bool Drivers::mayCut(Sim& s, Actor& c, double front, double age) {
  const double v = dm::mx(0, s.player_->v), gap = front - (c.length + s.player_->length) / 2;
  const bool free = c.gap > 8 + c.v * 1.3 && c.red > 30 && c.sign > 30 && dm::abs(c.turnAngle) < 0.3 && c.edge && c.edge->len - c.s > 18;
  if (free && gap + c.v * c.v / 7 > v * kReact + v * v / (2 * kSoft) && gap > 3.2) return true;
  if (age > 10) { c.speedSet = 0; c.headway = 1.2; }  // gives up
  return false;
}

void Drivers::beside(Sim& s, double) {  // the bus and the taxi that are staged
  const Player& P = *s.player_;
  for (const Sim::Staged& g : s.staged_)
    if (g.code == Code::Cutin && g.on && g.car->cutLane >= 0) {  // just across: does not slow down at once
      const double gap = dm::hypot(g.car->x - P.x, g.car->y - P.y) - 4.2;
      g.car->speedSet = dm::mx(4, gap < 6 + P.v * 0.8 ? P.v * 1.1 + 0.5 : P.v * 0.95);
    }
  if (bus_) {
    Actor& c = *bus_;
    if (c.dead || s.done_) { bus_.reset(); }
    else if (c.holdUntil > s.t_) {
      c.heldAt = s.t_;
      const Rel r(c.x - P.x, c.y - P.y, dm::cos(c.h), dm::sin(c.h));
      const double gap = r.f - c.length / 2 - P.length / 2, v = dm::mx(0, P.v), fair = v * kReact + v * v / (2 * kSoft) + 3;
      if (busSignal_ < 0 && gap < fair + 15 + v * 3.5) busSignal_ = s.t_;
      const bool on = busSignal_ >= 0;
      if (on) { c.indicatorSet = true; c.indicatorNext = 1e18; c.indicatorHeld = c.indicator = -1; }
      const bool mine = on && s.t_ - busSignal_ > 3 && gap > fair && gap < fair + 18;      // in front of the learner, who can still stop softly
      const bool gone = gap < -c.length - 14 || (on && s.t_ - busSignal_ > 25 && v < 0.5 && gap > 2) || s.t_ - busAt_ > 90;
      if (mine || gone) {
        c.holdUntil = -99;
        c.bias = 0;
        c.lateralRate = 1.1;
        busSignal_ = s.t_;
        if (mine) tell(s, c, Act::Bus, Reason::None, true, false, need(v, gap));
      }
    } else if (s.t_ - busSignal_ > 6) {
      c.indicatorNext = -1;
      bus_.reset();
    }
  }
  if (taxi_) {
    Actor& c = *taxi_;
    const double age = s.t_ - taxiAt_;
    if (c.dead || age > 40) { taxi_.reset(); return; }
    if (!taxiPast_ && age > 10 && P.v > 4 && c.edge == P.edge && c.lane == s.lane() && P.edge->lanes > 1 && P.edge->len - P.s > 70) {
      const int l = c.lane + 1 < P.edge->lanes ? c.lane + 1 : c.lane - 1;
      const Pose a = P.edge->at(P.s, P.edge->laneOff(l)), b = P.edge->at(dm::mx(0, P.s - 9), P.edge->laneOff(l));
      if (std::any_of(s.cars_.begin(), s.cars_.end(), [&](const ActorPtr& o) { return o.get() != &c && (within(o->x - a.x, o->y - a.y, 7) || within(o->x - b.x, o->y - b.y, 7)) && dm::abs(P.edge->project(o->x, o->y).lat - P.edge->laneOff(l)) < 1.6; })) return;
      taxiPast_ = true;
      c.cutLane = c.lane;
      c.lane = l;
      c.speedSet = P.v + 4.5;
      c.lateralRate = 2.4;
      Sim::Staged g;
      g.code = Code::Cutin; g.car = taxi_; g.t = s.t_;
      s.staged_.push_back(std::move(g));
    }
  }
}

}  // namespace citydrive
