// A careful robot driver, used for tests, for demonstrations and for steering help.
#include "SimShared.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

// The lane on this road that leads to the lane whose painted arrow matches the route, or -1.
int Sim::arrowLane() const {
  if (!route_) return -1;
  const City::Route& R = *route_;
  const Player& P = *player_;
  const std::size_t here = uz(ri_);
  if (P.edge != R[here]) return -1;
  double d = -P.s;
  for (std::size_t j = here; j < R.size() && d < 75; d += R[j++]->len) {
    const Edge& e = *R[j];
    const auto& t = *e.turns;
    if (static_cast<int>(t.size()) != e.lanes || e.lanes < 2 || (e.dir < 0 && e.oneWay)) continue;
    std::size_t k = j;
    double run = 0;
    const char* want = nullptr;
    while (!want && k + 1 < R.size() && run <= 35) {
      const double g = dm::wrap(R[k + 1]->hd[0] - R[k]->endHeading());
      want = g > 0.6 ? "left" : g < -0.6 ? "right" : nullptr;
      run += R[++k]->len;
    }
    const auto shows = [&want](const std::string& arrow) { return arrow.find(want) != std::string::npos; };
    if (!want || std::none_of(t.begin(), t.end(), shows)) continue;
    const int now = std::min(robotLane_, P.edge->lanes - 1);
    int best = -1;
    for (int z = 0; z < P.edge->lanes; ++z) {
      int l = z;
      bool ok = true;
      for (std::size_t i = here; i < j; ++i) {
        ok = ok && City::laneFits(*R[i], l, *R[i + 1]);
        l = City::laneMap(*R[i], l, *R[i + 1]);
      }
      if (ok && shows(t[uz(e.lanes - 1 - l)]) && (best < 0 || std::abs(z - now) < std::abs(best - now))) best = z;
    }
    return best;
  }
  return -1;
}

// Metres in which it moves over to where it wants to be.
double Sim::robotFar() const {
  const Player& P = *player_;
  // round something: be there when the nose is, however short the way is; changing lanes: the bias itself moves slowly enough
  if (dm::abs(robotBias_) > 0.3 || robotReach_ < 1e8) return dm::mn(dm::mx(5, P.v * 1.3), dm::mx(3.5, robotReach_));
  return robotRight_ > 0 || dm::abs(P.lat) > P.edge->width / 2 ? 7 : dm::mx(14, P.v * 2.2) * (robotEase_ > 0 ? 3 : 1);
}

bool Sim::robotPath(double d, Pose& out) const {  // where the robot wants to be d metres from now
  const Player& P = *player_;
  const Edge *e = P.edge, *before = nullptr;
  double s = P.s + d;
  std::size_t i = uz(ri_);
  int l = std::min(robotLane_, e->lanes - 1), laneBefore = 0;
  while (s > e->len) {
    const Edge* n = route_ && i + 1 < route_->size() ? (*route_)[++i] : e->next.empty() ? nullptr : e->next[0];
    if (!n) return false;
    s -= e->len;
    before = e;
    laneBefore = l;
    l = City::laneMap(*e, l, *n);
    e = n;
  }
  if (keen_) {
    Pose z;
    const Edge* to = route_ && i + 1 < route_->size() ? (*route_)[i + 1] : e->next.empty() ? nullptr : e->next[0];
    const double mine = e->laneOff(l) + robotBias_, far = robotFar();
    const auto side = [&](double at) { return P.lat + (P.edge->laneOff(std::min(robotLane_, P.edge->lanes - 1)) + robotBias_ - P.lat) * dm::mn(1, at / far); };
    if ((before && roundCorner(*before, before == P.edge ? side(d - s) : before->laneOff(laneBefore) + robotBias_, *e, mine, s, z)) ||
        (to && roundCorner(*e, before ? mine : side(d + e->len - s), *to, to->laneOff(City::laneMap(*e, l, *to)) + robotBias_, s - e->len, z))) {
      const double k = dm::mx(0, 1 - d / (robotEase_ > 0 ? 20 : 8));  // from where the car really is
      out = {z.x + robotAway_.x * k, z.y + robotAway_.y * k, z.h};
      return true;
    }
  }
  if (keen_ && !before) {  // glide to the lane and the way round things together: added on top, the way round a van came out two to three times too wide
    out = e->at(s, P.lat + (e->laneOff(l) + robotBias_ - P.lat) * dm::mn(1, d / robotFar()));
    return true;
  }
  const double off = before ? City::glide(*before, laneBefore, *e, l, s) : P.lat + (e->laneOff(l) - P.lat) * dm::mn(1, d / 14);
  out = e->at(s, off + robotBias_);
  return true;
}

// Parked cars, as three circles each, that could matter in the next seconds; and how far to keep off them to one side.
void Sim::robotPast(double dt) {
  const Player& P = *player_;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h), far = 6 + dm::mx(0, P.v) * 2.4;
  auto& C = robotParked_;
  C.clear();
  eachParkedNear(P.x + pc * 10, P.y + ps * 10, [&](const ActorPtr& o) {
    const Rel r(o->x - P.x, o->y - P.y, pc, ps);
    if (r.f < -7 || r.f > far + 9 || dm::abs(r.l) > 16 || dm::abs(o->z - P.z) > 3) return false;
    const double c = dm::cos(o->h), s = dm::sin(o->h), k = o->length / 2 - o->width / 2;
    for (int i = -1; i <= 1; ++i) C.push_back({o->x + c * k * i, o->y + s * k * i, static_cast<double>(o->id)});
    return false;
  });
  double left = 0, right = 0;  // how far it would have to move that way
  Pose q;
  if (!C.empty())
    for (double d = 0; d < far && robotPath(d, q); d += 1) {
      const double c = dm::cos(q.h), s = dm::sin(q.h);
      for (const Pose& o : C) {
        const Rel r(o.x - q.x, o.y - q.y, c, s);
        if (r.f > 0.5 || r.f < (d < 0.5 ? -3 : -0.5)) continue;
        const double l = r.l + robotAside_, need = 1.6 + 0.3 - dm::abs(l);  // without the way round it
        if (need <= 0 || need > 1.3) continue;
        (l > 0 ? left : right) = dm::mx(l > 0 ? left : right, need);
        robotReach_ = dm::mn(robotReach_, dm::mx(0, d - 1.5));
      }
    }
  const double want = left > 0 && right > 0 ? (right - left) / 2 : right - left;
  robotAside_ += dm::clamp(want - robotAside_, -1.2 * dt, 1.2 * dt);
}

namespace {
struct Box { double x, y, c, s, l, w; };  // middle, heading, half the length, half the width
double beyond(const Box& b, double x, double y) {  // how far a point lies outside the box
  const double dx = x - b.x, dy = y - b.y, f = dm::abs(dx * b.c + dy * b.s) - b.l, r = dm::abs(dx * b.s - dy * b.c) - b.w;
  return f > 0 && r > 0 ? dm::hypot(f, r) : dm::mx(f, r);
}
double between(const Box& a, const Box& b) {
  double d = 1e9;
  for (const auto& [p, q] : {std::pair{&a, &b}, std::pair{&b, &a}})
    for (int i = 0; i < 6; ++i) {  // corners and the middle of the long sides
      const double f = p->l * (i / 2 - 1), r = p->w * (i % 2 ? 1 : -1);
      d = dm::mn(d, beyond(*q, p->x + p->c * f + p->s * r, p->y + p->s * f - p->c * r));
    }
  return d;
}
}  // namespace

bool Sim::robotOut(double& steer) const {
  const Player& P = *player_;
  if ((P.signal.valid && P.signal.light != Light::Green && P.signal.dist < 6) || P.sign < 5 || pedClose()) return false;
  std::vector<std::pair<Box, double>> near;  // and how fast they are
  for (const auto* list : {&nearby_, &statics_})
    for (const ActorPtr& o : *list)
      if (o != player_ && o->goneAt == 0 && dm::abs(o->z - P.z) < 3 && within(o->x - P.x, o->y - P.y, 7 + o->length / 2)) {
        if (o->trail.empty() || o->length <= 8) { near.push_back({{o->x, o->y, dm::cos(o->h), dm::sin(o->h), o->length / 2, o->width / 2}, dm::abs(o->v)}); continue; }
        std::vector<Pose> B;  // a bus or tram bends, so piece by piece
        body(*o, B);
        for (const Pose& b : B) near.push_back({{b.x, b.y, dm::cos(b.h), dm::sin(b.h), dm::mx(1.4, o->width / 2), o->width / 2}, dm::abs(o->v)});
      }
  const auto me = [&](double x, double y, double h) { return Box{x, y, dm::cos(h), dm::sin(h), P.length / 2, P.width / 2}; };
  const Box here = me(P.x, P.y, P.h);
  double best = 1e9;
  bool found = false;
  for (const double w : {0.0, -0.25, 0.25, -0.5, 0.5, -1.0, 1.0}) {
    double h = P.h, x = P.x - here.c * 1.25, y = P.y - here.s * 1.25;  // the rear axle follows
    bool good = true;
    for (double d = 0.4; good && d < 2.9; d += 0.4) {
      h -= dm::atan2(dm::sin(w * 0.6), dm::cos(w * 0.6)) / 2.5 * 0.4;
      x += dm::cos(h) * 0.4; y += dm::sin(h) * 0.4;
      const Box b = me(x + dm::cos(h) * 1.25, y + dm::sin(h) * 1.25, h);
      good = std::none_of(near.begin(), near.end(), [&](const auto& o) { const double g = between(b, o.first); return g < 0.3 + o.second && g < between(here, o.first) - 0.005; }) &&
             std::none_of(robotParked_.begin(), robotParked_.end(), [&](const Pose& o) { return within(o.x - b.x, o.y - b.y, 1.7) && (o.x - P.x) * here.c + (o.y - P.y) * here.s > 0; }) &&
             std::none_of(peds_.begin(), peds_.end(), [&](const PedPtr& p) { return beyond(b, p->x, p->y) < 0.7; }) && dm::abs(P.edge->project(b.x, b.y).lat) < dm::mx(P.edge->width / 2 - 0.9, dm::abs(P.lat) + 0.02);
    }
    if (good && dm::abs(w - P.steer) < best) { best = dm::abs(w - P.steer); steer = w; found = true; }
  }
  return found;
}

// Mirror and shoulder: is there room in the lane at this sideways position, or is somebody there or about to be? Then slower says how fast to go to let them by.
bool Sim::robotRoom(double off, double& slower) const {
  const Player& P = *player_;
  const double side = off - P.lat, sd = side < 0 ? -1 : 1, h = P.edge->at(P.s).h, c = dm::cos(h), s = dm::sin(h);
  bool room = true;
  for (const ActorPtr& ptr : nearby_) {
    const Actor& o = *ptr;
    if (ptr == player_ || o.goneAt != 0 || dm::abs(o.z - P.z) > 3 || !within(o.x - P.x, o.y - P.y, 45)) continue;
    const Rel r(o.x - P.x, o.y - P.y, c, s);
    if (r.l * sd + o.width / 2 < 1.1 || r.l * sd - o.width / 2 > dm::abs(side) + 1.2) continue;  // on my other side, or beyond that lane
    const double along = o.v * dm::cos(dm::wrap(o.h - h)), gap = dm::abs(r.f) - (o.length + P.length) / 2, closing = dm::mx(0, r.f > 0 ? P.v - along : along - P.v);
    if (gap > (r.f > 0 ? 1.5 + P.v * 0.3 + closing * closing / 8 : 2 + along * 0.4 + closing * 0.5 + closing * closing / 6)) continue;
    room = false;
    slower = dm::mn(slower, dm::mx(2.5, along - 2));
  }
  return room;
}

// Where everybody around will be in the next three seconds, a quarter of a second apart, if they go on as they do now.
void Sim::robotForesee() {
  const Player& P = *player_;
  foreseen_.clear();
  for (const ActorPtr& ptr : nearby_) {
    const Actor& o = *ptr;
    if (ptr == player_ || o.goneAt != 0 || dm::abs(o.z - P.z) > 3 || !within(o.x - P.x, o.y - P.y, 40)) continue;
    const double c = dm::cos(o.h), s = dm::sin(o.h), k = dm::mx(0, o.length / 2 - o.width / 2);
    line_.clear();  // the way of the vehicle, from its tail on
    if (!o.trail.empty() && o.length > 8) {
      body(o, bodyScratch_);
      for (std::size_t i = 0; i < bodyScratch_.size(); ++i) line_.push_back({-o.length / 2 + 1.2 + 2.6 * static_cast<double>(i), bodyScratch_[i].x, bodyScratch_[i].y, bodyScratch_[i].h});
    } else {
      for (int i = -1; i <= 1; ++i) line_.push_back({k * i, o.x + c * k * i, o.y + s * k * i, o.h});
    }
    const std::size_t parts = line_.size();
    for (const PathSample& q : o.samples)
      if (q.d > line_.back().d + 0.5 && (q.x - o.x) * c + (q.y - o.y) * s > k) line_.push_back(q);
    Foreseen f;
    f.r = 0.82 + o.width / 2 - 0.1;
    f.parts = static_cast<int>(parts);
    double v = o.v, d = 0;
    for (int n = 0; n <= kForesee; ++n) {
      for (std::size_t i = 0; i < parts; ++i) {
        const double at = line_[i].d + d;
        std::size_t j = 1;
        while (j + 1 < line_.size() && line_[j].d < at) ++j;
        const PathSample &a = line_[j - 1], &b = line_[j];
        const double g = (at - a.d) / dm::mx(b.d - a.d, 0.01);
        f.at.push_back({a.x + (b.x - a.x) * g, a.y + (b.y - a.y) * g, b.h});
      }
      if (n < 3 && !(o.v < 0.3 && robotWait_ > 3)) v = dm::mx(0, v + dm::clamp(o.acc, -4, 1.2) * 0.25);
      d += v * 0.25;
    }
    f.id = o.id;
    foreseen_.push_back(std::move(f));
  }
}

// Could the car head for speed u on its way without touching anybody? Whoever runs into its back has to look out themselves.
bool Sim::robotSafe(double u, double margin, int& who) const {
  const Player& P = *player_;
  const auto& S = robotSamples_;
  if (S.size() < 2) return true;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);
  Pose mine[kForesee + 1][3];
  double v = P.v, d = 0;
  for (int n = 0; n <= kForesee; ++n) {
    for (int i = 0; i < 3; ++i) {
      const double at = d + (i - 1) * 1.25;
      if (at <= 0) { mine[n][i] = {P.x + pc * at, P.y + ps * at, P.h}; continue; }
      std::size_t j = 0;
      while (j + 1 < S.size() && S[j].d < at) ++j;
      const PathSample a = j > 0 ? S[j - 1] : PathSample{0, P.x, P.y, P.h}, &b = S[j];
      const double g = (at - a.d) / (b.d - a.d);
      mine[n][i] = {a.x + (b.x - a.x) * g, a.y + (b.y - a.y) * g, b.h};
    }
    v = dm::mx(0, v + dm::clamp(u - v, -0.9, 0.45));
    d += v * 0.25;
  }
  for (const Foreseen& f : foreseen_) {
    double now = 1e9;
    for (int n = 0; n <= kForesee; ++n) {
      const Pose& me = mine[n][1];
      const Pose* o = &f.at[static_cast<std::size_t>(n * f.parts)];
      if (n > 0 && !within(o[0].x - me.x, o[0].y - me.y, 30)) continue;
      double near = 1e9;
      for (int i = 0; i < f.parts; ++i)
        for (const Pose& q : mine[n]) near = dm::mn(near, dm::hypot(o[i].x - q.x, o[i].y - q.y));
      if (n == 0) { now = near; continue; }
      if (near >= f.r + margin || near > now - 0.03) continue;
      const Pose& nose = o[f.parts - 1];
      if (dm::cos(dm::wrap(nose.h - me.h)) > 0.3 && (nose.x - me.x) * dm::cos(me.h) + (nose.y - me.y) * dm::sin(me.h) < 0.3) continue;
      who = f.id;
      return false;
    }
  }
  return true;
}

void Sim::autopilot() { if (ok_) autopilot(kStep); }

// How far the route can be followed from this lane before it squeezes the car out, up to 200 m.
double Sim::robotRun(int lane) const {
  const Player& P = *player_;
  const City::Route& R = *route_;
  double d = P.edge->len - P.s;
  for (std::size_t i = uz(ri_); i + 1 < R.size() && d < 200; ++i) {
    if (!City::laneFits(*R[i], lane, *R[i + 1])) return d;
    if (R[i]->lanes == 1 && R[i + 1]->lanes > 1) return 200;  // there the lane is chosen afresh
    lane = City::laneMap(*R[i], lane, *R[i + 1]);
    d += R[i + 1]->len;
  }
  return 200;
}

// Signals and moves over one lane at a time towards the lane that leads on. slower: how fast to go so that a gap comes alongside; stay: metres to where the car must not go on in this lane.
void Sim::robotLanes(double dt, double& slower, double& stay) {
  Player& P = *player_;
  const Edge& e = *P.edge;
  const int from = std::min(robotLane_, e.lanes - 1);
  int want = from;
  double run = 200;
  const bool on = route_ && &e == (*route_)[uz(ri_)];
  const int arrow = arrowLane();
  if (arrow >= 0) {
    want = arrow;
  } else if (on) {
    run = robotRun(from);
    double most = run;
    for (int z = 0; z < e.lanes; ++z) {
      const double d = robotRun(z);
      if (d > most + 0.5 || (d > run + 0.5 && d > most - 0.5 && std::abs(z - from) < std::abs(want - from))) { most = d; want = z; }
    }
  }
  if (want != from && run >= 200) run = e.len - P.s;
  const bool settled = dm::abs(P.lat - e.laneOff(from) - robotBias_) < (e.len < 30 ? 1.8 : 0.7);  // in a small roundabout nobody drives in the middle of a lane
  robotAsk_ = want != from ? robotAsk_ + dt : 0;
  if (want == from) {
    robotLate_ = 0;
    if (settled && robotTurn_ != 0) { if (P.indicator == robotTurn_) P.indicator = 0; robotTurn_ = 0; }
    return;
  }
  const int to = want > from ? from + 1 : from - 1;
  robotTurn_ = P.indicator = want > from ? -1 : 1;
  const bool room = robotRoom(e.laneOff(to), slower);
  if (settled && room && robotAsk_ > 0.8 && P.v * 3 < e.len - P.s + 25) {
    robotLane_ = to;
    robotBias_ = to > from ? dm::mn(0, robotBias_ + e.laneOff(from) - e.laneOff(to)) : robotBias_ + e.laneOff(from) - e.laneOff(to);  // the way round a van stays where it was
    return;
  }
  if (robotAsk_ < 0.8) slower = 1e9;
  // Running out of road: slowly, so that a gap can come; never across the others. Then on along this lane, and round.
  if (run > 60) return;
  slower = dm::mn(slower, dm::mx(2.5, dm::sqrt(6 + 2 * dm::mx(0, run - 8))));
  if (arrow >= 0 || run > 7 || uz(ri_) + 1 >= route_->size()) return;
  const double left = e.len - P.s;
  if (left <= 7 && !City::laneFits(e, from, *(*route_)[uz(ri_) + 1])) {
    const City::Steps::value_type step{e.index, (*route_)[uz(ri_) + 1]->index};
    if (missed_.empty() || missed_.back() != step) missed_.push_back(step);
    for (const Edge* n : e.next) {
      City::Route r;
      if (!City::laneFits(e, from, *n) || !findRoute(*n, 0, r)) continue;
      r.insert(r.begin(), &e);
      route_ = std::make_shared<const City::Route>(std::move(r));
      ri_ = 0;
      emit(EventKind::Info, Code::Reroute, 6);
      turnedAt_ = P.dist;
      return;
    }
  }
  robotLate_ += dt;  // no other way from here: wait for a gap, but not for ever
  if (robotLate_ < 8) stay = run - 1;
}

// Do not stop where others or people have to pass: hold before a junction or a zebra until there is room behind it.
double Sim::robotHold(double queue) const {
  const Player& P = *player_;
  const double nose = 2;
  if (queue > 90) return 1e9;
  double hold = 1e9;
  Pose q;
  const auto keepClear = [&](double from, double to) {  // metres along my way, from the middle of the car
    if (from - nose < 0.3 || from - nose < P.v * P.v / 7) return;  // too late to stop before it
    if (queue - 2 - P.length - 0.8 < to && queue > from) hold = dm::mn(hold, from - nose);
  };
  pathAhead(dm::mn(queue, 70), [&](const Edge& e, double b) {
    for (const auto& c : e.crossings) keepClear(b + c.s - 2.6, b + c.s + 2.2);
    for (const auto& g : e.signals) {
      const Cluster& c = city_.clusters()[uz(city_.signals()[uz(g.signal)].cluster)];
      const double from = b + g.s - 0.8;
      double to = from;
      for (double d = from + 2; d < from + 70 && robotPath(d, q); d += 3) {
        if (within(q.x - c.centre.x, q.y - c.centre.y, dm::mn(c.radius, 26))) to = d;
        else if (to > from) break;
      }
      if (to > from) keepClear(from, to);
    }
  });
  return hold;
}

void Sim::autopilot(double dt) {
  if (!keen_) return autopilotPlain(dt);
  Player& P = *player_;
  if (done_) { P.brake = 0.6; P.throttle = 0; return; }
  if (robotEdge_ && robotEdge_ != P.edge) {
    const bool follows = std::find(robotEdge_->next.begin(), robotEdge_->next.end(), P.edge) != robotEdge_->next.end();
    robotLane_ = follows ? City::laneMap(*robotEdge_, std::min(robotLane_, robotEdge_->lanes - 1), *P.edge) : lane();
    if (follows && robotEdge_->lanes == 1 && P.edge->lanes > 1 && route_ && P.edge == (*route_)[uz(ri_)]) {  // one lane opens into several: straight into the one that leads on
      int best = robotLane_;
      double none = 0;
      for (int z = 0; z < P.edge->lanes; ++z)
        if (robotRun(z) > robotRun(best) + 0.5) best = z;
      if (best != robotLane_ && robotRoom(P.edge->laneOff(best), none)) robotLane_ = best;
    }
  }
  robotEdge_ = P.edge;
  const Edge& e = *P.edge;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);

  double vt = 1e9;
  robotWhy_ = {};
  // too close already: slower than the one in front
  const auto lim = [&](double d, Robot::Why why, double v = 0, int who = -1) {
    const double u = d < 0 ? dm::mx(0, v + d) : dm::sqrt(v * v + 2 * 2.3 * d);
    if (u < vt) { vt = u; robotWhy_ = {why, who}; }
  };

  // ease round a double-parked van; where that leads over the middle of the road, only when nobody comes
  double shift = 0;
  robotReach_ = 1e9;
  for (const ActorPtr& o : statics_) {
    const double f = (o->x - P.x) * pc + (o->y - P.y) * ps;
    const Projection j = e.project(o->x, o->y);
    if (!(f > -5.5 && f < 24 && j.d < e.width / 2) || dm::abs(o->z - P.z) > 3) continue;
    const double off = dm::mn(0, j.lat - 1 - 0.88 - 0.7 - e.laneOff(std::min(robotLane_, e.lanes - 1)));
    if (off < 0 && !e.oneWay && e.laneOff(std::min(robotLane_, e.lanes - 1)) + off < e.shift + 0.9 && f > 5 && robotBias_ > off + 0.4) {
      const bool comes = std::any_of(cars_.begin(), cars_.end(), [&](const ActorPtr& c) {
        const Rel r(c->x - P.x, c->y - P.y, pc, ps);
        return dm::cos(c->h - P.h) < -0.5 && r.f > -2 && r.f < f + 14 + c->v * (f + 8) / 5 && r.l < 1 && r.l > -e.width - 1 && (c->v > 0.3 || (r.f < f + 6 && robotWait_ < 5)) && c->goneAt == 0;
      });
      const bool full = std::any_of(cars_.begin(), cars_.end(), [&](const ActorPtr& c) {  // and there is room to go in again behind it
        const Rel r(c->x - P.x, c->y - P.y, pc, ps), v(o->x - P.x, o->y - P.y, pc, ps);
        return dm::cos(c->h - P.h) > 0.5 && c->v < 2 && r.f > f + 1 && r.f < f + 11 + c->length / 2 && dm::abs(r.l - v.l) < 3 && c->goneAt == 0;
      });
      if (comes || full) { lim(f - 2.7 - 2 - 3.5, Robot::Van, 0, o->id); continue; }
    }
    shift = dm::mn(shift, off);
    if (off < -0.3 && f < 14) vt = dm::mn(vt, 28 / 3.6);  // past it slowly: the gap is a door wide, no more
    if (off < 0 && f > 0) robotReach_ = dm::mn(robotReach_, f - (o->length + P.length) / 2 - 0.5);
  }
  robotRight_ = shift < 0 ? 0 : meetRight(P, e, P.s, e.laneOff(std::min(robotLane_, e.lanes - 1)));
  shift += robotRight_;
  robotPast(dt);
  shift += robotAside_;
  if (robotShy_ > 0) { robotShy_ -= dt; shift -= 1; }  // round somebody who stands at the corner
  {
    const double line = e.laneOff(std::min(robotLane_, e.lanes - 1)), edge = dm::mx(0, e.width / 2 - 1);  // never over the kerb
    shift = dm::clamp(line + shift, -edge, edge) - line;
  }
  robotBias_ += dm::clamp(shift - robotBias_, -1.6 * dt, 1.6 * dt);

  double slower = 1e9, stay = 1e9;
  robotLanes(dt, slower, stay);
  if (slower < vt) { vt = slower; robotWhy_ = {Robot::Gap, -1}; }
  if (stay < 1e8) lim(stay, Robot::Gap);

  // steer towards a point ahead
  Pose q;
  robotAway_ = {0, 0};
  if (robotPath(0, q) && within(P.x - q.x, P.y - q.y, 4)) robotAway_ = {P.x - q.x, P.y - q.y};
  if (robotPath(3.4 + dm::mx(0, P.v) * 0.55, q)) {
    const double a = dm::wrap(dm::atan2(q.y - P.y, q.x - P.x) - P.h);
    P.steer = dm::clamp(-dm::atan2(2 * 2.5 * dm::sin(a), dm::hypot(q.x - P.x, q.y - P.y)) * (1 + dm::sq(P.v / 10) * 0.9) / 0.6 * 1.05, -1, 1);
  }

  // choose a speed: limit, bends, then everything that asks for less
  double bend = 0;
  for (double d = 3; d < 8 + P.v * 2.2; d += 3)
    if (robotPath(d, q)) bend = dm::mx(bend, dm::abs(dm::wrap(q.h - P.h)));
  vt = dm::mn(vt, dm::mn((e.limitKmh - 5) / 3.6, 12) * (sett_ ? 0.8 : 1));
  if (bend > 0.35) vt = dm::mn(vt, bend > 1.9 ? 2 : dm::clamp(8 - bend * 3.6, 3, 8));
  if (dm::abs(P.steer) > 0.95) vt = dm::mn(vt, 3);  // the wheels are hard over and that is still not enough: no faster
  if (P.signal.valid && P.signal.dist < 50) {
    const SignalAhead& s = P.signal;
    if (s.light != Light::Amber) robotAmber_ = 0;  // on amber decide once: over the line in good time, or stop
    else if (robotAmber_ == 0) robotAmber_ = s.dist + 2 < P.v * s.left && !(lead_ && leadGap_ < 12 && lead_->v < P.v - 1) ? 1 : s.dist > P.v * P.v / 10 ? -1 : 1;
    // slower than thought (a bend, somebody ahead) or a second light behind the first: stop after all while that is still gentle
    if (s.light == Light::Amber && robotAmber_ > 0 && s.dist > P.v * P.v / 6 + 1 && s.dist + 1 > P.v * (s.left - 1)) robotAmber_ = -1;
    if (s.light == Light::Red || robotAmber_ < 0) lim(s.dist - 1.3, Robot::Signal);
  }
  for (const int k : win_.yields) {
    const Yield& y = city_.yields()[uz(k)];
    const double dx = y.x - P.x, dy = y.y - P.y;
    if (dm::abs(dx) + dm::abs(dy) > 40 || dm::abs(dm::wrap(y.h - P.h)) > 0.9) continue;
    const Rel r(dx, dy, pc, ps);
    const double f = r.f - 1.9;
    if (!(f > -0.3 && f < 35 && dm::abs(r.l) < y.width / 2 + 0.6)) continue;
    if (!y.stop || robotStopped_ == &y) lim(f, Robot::Sign, 4);
    else if (f < 1.6 && P.v < 0.3) robotStopped_ = &y;  // a full stop has been made here
    else lim(f - 0.8, Robot::Sign);
  }

  // the others: who is on my way, and who crosses it
  auto& S = robotSamples_;
  S.clear();
  for (double d = 1.5; d < 40; d += 1)
    if (robotPath(d, q)) S.push_back({d, q.x, q.y, q.h}); else break;
  robotClose_.clear();
  double queue = 1e9;  // where the first one who stands or crawls ends
  for (const ActorPtr& ptr : nearby_) {
    const Actor& o = *ptr;
    if (ptr == player_ || o.goneAt != 0 || dm::abs(o.z - P.z) > 3 || !within(o.x - P.x, o.y - P.y, 45 + o.length / 2)) continue;
    auto& B = bodyScratch_;
    if (!o.trail.empty() && o.length > 8) {
      body(o, B);
    } else {
      B.clear();
      const double c = dm::cos(o.h), s = dm::sin(o.h), k = o.length / 2 - o.width / 2;
      for (int i = -1; i <= 1; ++i) B.push_back({o.x + c * i * k, o.y + s * i * k, o.h});
    }
    if (within(o.x - P.x, o.y - P.y, 13 + o.length / 2))
      for (const Pose& b : B) robotClose_.push_back({o.width / 2 - 0.1, b.x, b.y, o.v * dm::cos(dm::wrap(b.h - P.h))});
    const double R = 0.72 + o.width / 2 + (o.v < 0.3 && robotWait_ > 2 ? 0.15 : 0.5);
    for (const PathSample& z : S)
      if (std::any_of(B.begin(), B.end(), [&](const Pose& b) { return within(b.x - z.x, b.y - z.y, R); })) {
        const double gap = z.d + R - o.width / 2 - 2.1, along = dm::mx(0, o.v * dm::cos(dm::wrap(o.h - z.h)));
        if (z.d < 2 && dm::cos(o.h - P.h) > 0.5 && (o.x - P.x) * pc + (o.y - P.y) * ps < 0.5) break;  // beside or behind me
        lim(gap - 1.8 - P.v * 0.9, Robot::Ahead, along, o.id);
        if (along < 2) queue = dm::mn(queue, gap + 2);
        break;
      }
    if (!(o.v > 0.3) || o.red < 8 || o.samples.empty()) continue;
    bool met = false;  // the first place our paths meet decides
    for (std::size_t i = 0; !met && i < S.size() && S[i].d < 26; ++i)
      for (const PathSample& b : o.samples) {
        const PathSample& z = S[i];
        if (!(b.d < 28 && within(b.x - z.x, b.y - z.y, 2.3))) continue;
        met = true;
        const double cr = dm::wrap(b.h - z.h);
        if (dm::abs(cr) < 0.5) break;
        const double ti = (z.d - 2) / dm::mx(P.v, 2.2), tj = (b.d - o.length / 2) / dm::mx(o.v, 1.5);
        if (tj > ti + (o.kind == Kind::Tram ? 3.5 : robotWait_ > 12 ? 1.3 : 2.4) || tj > 7) break;
        const bool mine = P.sign < 25, his = o.sign < 25;
        bool give = o.kind == Kind::Tram || o.kind == Kind::Siren || (mine != his ? mine : cr > 0);
        if (tj < ti - 1.4) give = true;
        if (give && !(o.leadId == 0 && o.v < 1)) lim(z.d - 2 - 2.6, Robot::Give, 0, o.id);
        break;
      }
  }
  for (const PathSample& z : S) {  // parked cars never move out of the way
    if (z.d > 6 + P.v * 2.4) break;
    const auto hit = std::find_if(robotParked_.begin(), robotParked_.end(), [&](const Pose& o) { return within(o.x - z.x, o.y - z.y, 1.62) && (o.x - P.x) * pc + (o.y - P.y) * ps > 0.5; });
    if (hit == robotParked_.end()) continue;
    lim(z.d - 1.25 - 0.6, Robot::Ahead, 0, static_cast<int>(hit->h));
    break;
  }
  const double hold = robotHold(queue);
  if (hold < 1e8 && robotBox_ <= 30) { robotBox_ += P.v < 0.3 ? dt : 0; lim(hold, Robot::Box); if (robotBox_ > 30) robotBox_ = 60; }  // nobody ever leaves room: go after all
  else robotBox_ = dm::mx(0, robotBox_ - dt * 3);

  // people; somebody who has stood waiting for the standing car for a while lets it go
  const auto waved = [&](const Pedestrian& p) { return p.held > 3 && robotWait_ > 4 && P.v < 2; };
  for (const int k : win_.crossings) {
    const std::size_t i = uz(k);
    const auto& people = crossingPeds_[i];
    if (people.empty()) continue;
    const Crossing& c = city_.crossings()[i];
    const Rel r(c.x - P.x, c.y - P.y, pc, ps);
    if (r.f > 1.5 && r.f < 32 && dm::abs(r.l) < c.width / 2 && std::any_of(people.begin(), people.end(), [&](const Pedestrian* p) { return p->stage == PedStage::Cross && !waved(*p); })) lim(r.f - 4.8, Robot::Person);
    // somebody waits at the kerb of a zebra without lights: what the country asks for
    if (land_ && !c.signalled && r.f > 4 && r.f < 45 && dm::abs(r.l) < c.width / 2 && robotWait_ < 8 && dm::abs(dm::cos(P.h - c.h)) > 0.7 &&
        std::any_of(people.begin(), people.end(), [&](const Pedestrian* p) { return p->stage == PedStage::Kerb && !p->blocked && !p->letsGo; })) {
      if (land_->waiting == Waiting::Offence) { if (r.f - 4.8 > P.v * P.v / 6) lim(r.f - 4.8, Robot::Person); }
      else vt = dm::mn(vt, 28 / 3.6);
    }
  }
  for (const Pedestrian* p : onRoad_) {
    if (robotWait_ > 6 && (p->x - P.x) * pc + (p->y - P.y) * ps < 0.8) continue;  // beside or behind the car, which stands
    for (const PathSample& z : S)
      if (within(p->x - z.x, p->y - z.y, waved(*p) ? (robotWait_ > 10 ? 1.2 : 1.45) : 2.2)) { lim(z.d - 6, Robot::Person, 0, waved(*p) ? -2 : -1); break; }
    Meet m;
    if (!waved(*p) && meetPath(P, S, *p, m) && (m.u - p->u) * p->dir > -(m.half + 0.8) && (m.u - p->u) * p->dir < m.half + 6) lim(m.d - 2.8, Robot::Person);
  }

  for (const PedPtr& p : peds_) {  // nor over the corner of a pavement where somebody stands
    if (p->stage == PedStage::Cross || !within(p->x - P.x, p->y - P.y, 14)) continue;
    for (const PathSample& z : S)
      if (z.d < 12 && within(p->x - z.x, p->y - z.y, robotWait_ > 6 ? 1.05 : 1.3)) { if ((p->x - P.x) * pc + (p->y - P.y) * ps > 1) lim(z.d - 3.4, Robot::Person, 0, -2); break; }
  }

  if (P.v > 0.3) {  // and wherever the wheels point now, whatever the plan is
    const double bow = -P.yaw / P.v, far = 2.4 + P.v * 0.5 + P.v * P.v / 6;
    double x = P.x, y = P.y, h = P.h;
    for (double d = 0; d < far; d += 0.5) {
      x += dm::cos(h) * 0.5; y += dm::sin(h) * 0.5; h += bow * 0.5;
      if (d > 0.4 && d < 2 + P.v * 0.3 + P.v * P.v / 8) {
        const double c = dm::cos(h), n = dm::sin(h);
        const auto met = [&](double ox, double oy, double r) { return within(ox - x, oy - y, 0.82 + r) && (ox - x) * c + (oy - y) * n > 0.4; };
        if (std::any_of(robotParked_.begin(), robotParked_.end(), [&](const Pose& o) { return met(o.x, o.y, 0.78); })) lim(d - 1.25, Robot::Ahead);
        for (const PathSample& o : robotClose_) if (met(o.x, o.y, o.d + 0.1)) lim(d - 1.25, Robot::Ahead, dm::mx(0, o.h));
      }
      if (d >= 1.5 && std::any_of(peds_.begin(), peds_.end(), [&](const PedPtr& p) { return within(p->x - x, p->y - y, 1.2); })) { lim(d - 2.6, Robot::Person); break; }
    }
  }

  // the others move too: go only as fast as leaves everybody room
  robotForesee();
  const double top = dm::mn(vt, dm::mx(0, P.v) + 3), margin = robotWait_ > 3 ? 0.1 : 0.35;
  int who = -1;
  for (int i = 4; i >= 0; --i)
    if (i == 0 || robotSafe(top * i / 4, margin, who)) { if (i < 4) { vt = top * i / 4; robotWhy_ = {Robot::Foresee, who}; } break; }

  if (robotWait_ > 2 && (robotWhy_.why == Robot::Foresee || robotWhy_.why == Robot::Ahead) && robotEase_ <= 0) robotEase_ = 6;  // somebody close beside: straight on along him first, then into the lane
  else if (robotEase_ > 0) robotEase_ -= dt;

  // wedged in: a hand's breadth at walking pace, on the wheel that brings the car away from everybody
  if (robotSlip_ > 0) robotSlip_ -= dt;
  else if (robotWait_ > 5 && (robotWhy_.why == Robot::Foresee || robotWhy_.why == Robot::Ahead)) robotSlip_ = 3;
  if (double w = 0; robotSlip_ > 0 && vt < 0.9 && (robotWhy_.why == Robot::Foresee || robotWhy_.why == Robot::Ahead) && robotOut(w)) { vt = 0.9; P.steer = w; }

  if (robotYield_ > 0) { robotYield_ -= dt; vt = 0; }  // has just made room: the others first

  // pedals
  robotWait_ = robotYield_ > 0 ? 0 : P.v < 0.3 && robotWhy_.why != Robot::Signal ? robotWait_ + dt : dm::mx(0, robotWait_ - dt * 2);
  const double need = vt - P.v;
  P.throttle = need > 0.15 ? dm::clamp(need * 0.45, 0.12, 0.7) : 0;
  P.brake = need < (vt < 1.5 ? -0.1 : -0.35) ? dm::clamp(-need * 0.4, 0.06, 1) : vt < 0.2 ? 0.4 : 0;
  if (P.brake > 0) P.throttle = 0;
  P.reverse = false;
  // nose against a wall after a tight turn, or face to face with somebody who waits for me: back off a little, wheels the other way, and try again
  robotPush_ = P.throttle > 0.2 && dm::abs(P.v) < 0.15 ? robotPush_ + dt : 0;
  if (robotPush_ > 2.5) { robotBack_ = 3; robotPush_ = 0; }
  if (robotBack_ <= 0 && robotWait_ > 7 && (robotWhy_.why == Robot::Ahead || robotWhy_.why == Robot::Foresee)) {
    const Actor* o = robotWhy_.who > 0 ? carById(robotWhy_.who) : nullptr;
    for (const ActorPtr& z : statics_) if (z->id == robotWhy_.who) o = z.get();
    if (o && o->v < 0.3 && within(o->x - P.x, o->y - P.y, 8 + o->length / 2) && ((o->leadId == 0 && dm::cos(o->h - P.h) < 0.9) || o->isStatic || (robotWait_ > 14 && !queueAhead(P, *o)))) { robotBack_ = 4; robotYield_ = 7; robotWait_ = 0; }
  }
  if (robotBack_ <= 0 && robotWait_ > 15 && robotWhy_.why == Robot::Person && robotWhy_.who == -2) { robotBack_ = 4; robotYield_ = 7; robotWait_ = 0; robotShy_ = 25; }  // over the pavement: back
  if (robotBack_ > 0) {
    robotBack_ -= dt;
    const double back = -1.2 - dm::mx(0, -P.v);
    if (touching(P, pc * -0.6, ps * -0.6, false) || touching(P, pc * back, ps * back, false) || pedBehind(P, 0.8, 2.2) || city_.insideBuilding(P.x - pc * 2.8, P.y - ps * 2.8)) robotBack_ = 0;
    else { P.reverse = true; P.throttle = P.v > -0.9 ? 0.3 : 0; P.brake = 0; P.steer = robotYield_ > 0 ? dm::clamp(2 * dm::wrap(e.at(P.s).h - P.h), -1, 1) : -P.steer; }  // back in line with the road
  }

  // indicator
  const Guide g = guide();
  const Edge* nx = route_ && uz(ri_) + 1 < route_->size() ? (*route_)[uz(ri_) + 1] : nullptr;
  if (g.valid && !g.end && g.dist < (land_ && land_->signalMetres > 0 ? land_->signalMetres + 6 : 32)) P.indicator = g.angle > 0 ? -1 : 1;
  else if (robotAsk_ > 0) P.indicator = robotTurn_;
  else if (dm::abs(P.yaw) < 0.12 && dm::abs(e.laneOff(std::min(robotLane_, e.lanes - 1)) - P.lat) > 1.2) P.indicator = e.laneOff(std::min(robotLane_, e.lanes - 1)) > P.lat ? 1 : -1;  // changing lanes
  else if (P.v > 2 && dm::abs(dm::wrap(e.endHeading() - P.h)) < 0.15 && (!nx || dm::abs(dm::wrap(nx->endHeading() - P.h)) < 0.15)) P.indicator = 0;  // a gentle turn does not throw the stalk back
  else if (P.v > 2 && dm::abs(P.yaw) < 0.08) P.indicator = 0;
}

// The robot of the prototype, kept line for line, so that the square can still be compared with it.
void Sim::autopilotPlain(double dt) {
  Player& P = *player_;
  if (done_) { P.brake = 0.6; P.throttle = 0; return; }
  if (robotEdge_ && robotEdge_ != P.edge) robotLane_ = City::laneMap(*robotEdge_, std::min(robotLane_, robotEdge_->lanes - 1), *P.edge);
  robotEdge_ = P.edge;
  const Edge& e = *P.edge;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);

  // ease round a double-parked van
  double shift = 0;
  for (const ActorPtr& o : statics_) {
    const double f = (o->x - P.x) * pc + (o->y - P.y) * ps;
    const Projection j = e.project(o->x, o->y);
    if (f > -5.5 && f < 24 && j.d < e.width / 2) shift = dm::mn(0, j.lat - 1 - 0.88 - 0.7 - e.laneOff(std::min(robotLane_, e.lanes - 1)));
  }
  robotBias_ += dm::clamp(shift - robotBias_, -1.6 * dt, 1.6 * dt);

  // lane choice
  const Guide g = guide();
  const Edge* nx = route_ && uz(ri_) + 1 < route_->size() ? (*route_)[uz(ri_) + 1] : nullptr;
  const int arrow = arrowLane();
  const double left = e.len - P.s;
  if (arrow >= 0 && left > 6) {
    robotLane_ = arrow;
  } else if (nx && &e == (*route_)[uz(ri_)] && left < 55 && left > 8) {
    const int l = std::min(robotLane_, e.lanes - 1);
    if (!City::laneFits(e, l, *nx))
      for (const int z : {l + 1, l - 1, l + 2, l - 2, l + 3})
        if (z >= 0 && z < e.lanes && City::laneFits(e, z, *nx)) { robotLane_ = z; break; }
  } else if (g.valid && !g.end && g.dist < 45 && g.dist > 12 && g.routeIndex == ri_) {
    robotLane_ = g.angle > 0.6 ? e.lanes - 1 : 0;
  }

  // steer towards a point ahead
  Pose q;
  if (robotPath(4.2 + dm::mx(0, P.v) * 0.55, q)) {
    const double a = dm::wrap(dm::atan2(q.y - P.y, q.x - P.x) - P.h);
    P.steer = dm::clamp(-dm::atan2(2 * 2.5 * dm::sin(a), dm::hypot(q.x - P.x, q.y - P.y)) * (1 + dm::sq(P.v / 10) * 0.9) / 0.6 * 1.05, -1, 1);
  }

  // choose a speed: limit, bends, then everything that asks for less
  double bend = 0;
  for (double d = 3; d < 8 + P.v * 2.2; d += 3)
    if (robotPath(d, q)) bend = dm::mx(bend, dm::abs(dm::wrap(q.h - P.h)));
  double vt = dm::mn((e.limitKmh - 5) / 3.6, 12) * (sett_ ? 0.8 : 1);
  if (bend > 0.35) vt = dm::mn(vt, dm::clamp(8 - bend * 3.6, 3, 8));
  const auto lim = [&vt](double d, double v = 0) { vt = dm::mn(vt, dm::sqrt(dm::mx(0, v * v + 2 * 2.3 * dm::mx(0, d)))); };
  if (P.signal.valid && P.signal.dist < 50) {
    const SignalAhead& s = P.signal;
    if (s.light == Light::Red || (s.light == Light::Amber && s.dist > P.v * 0.9 + P.v * P.v / 6 + 0.5)) lim(s.dist - 1.3);
  }
  for (const int k : win_.yields) {
    const Yield& y = city_.yields()[uz(k)];
    const double dx = y.x - P.x, dy = y.y - P.y;
    if (dm::abs(dx) + dm::abs(dy) > 40 || dm::abs(dm::wrap(y.h - P.h)) > 0.9) continue;
    const Rel r(dx, dy, pc, ps);
    const double f = r.f - 1.9;
    if (!(f > -0.3 && f < 35 && dm::abs(r.l) < y.width / 2 + 0.6)) continue;
    if (!y.stop || robotStopped_ == &y) lim(f, 4);
    else if (f < 1.6 && P.v < 0.3) robotStopped_ = &y;  // a full stop has been made here
    else lim(f - 0.8);
  }
  auto& S = robotSamples_;
  S.clear();
  for (double d = 2; d < 34; d += 2)
    if (robotPath(d, q)) S.push_back({d, q.x, q.y, q.h});
  for (const ActorPtr& ptr : nearby_) {
    const Actor& o = *ptr;
    if (ptr == player_ || o.freeUntil > t_ || dm::hypot(o.x - P.x, o.y - P.y) > 45) continue;
    auto& B = bodyScratch_;
    if (!o.trail.empty() && o.length > 8) {
      body(o, B);
    } else {
      B.clear();
      const double c = dm::cos(o.h), s = dm::sin(o.h), k = o.length / 2 - o.width / 2;
      for (int i = -1; i <= 1; ++i) B.push_back({o.x + c * i * k, o.y + s * i * k, o.h});
    }
    for (const PathSample& z : S)
      if (std::any_of(B.begin(), B.end(), [&](const Pose& b) { return within(b.x - z.x, b.y - z.y, 1.25 + o.width / 2); })) {
        lim(z.d - 2 - o.width / 2 - 2.2 - P.v * 0.6, dm::mx(0, o.v * dm::cos(dm::wrap(o.h - z.h))));
        break;
      }
    if (!(o.v > 0.6) || o.red < 8) continue;
    bool settled = false;  // the first place our paths meet decides
    for (std::size_t i = 0; !settled && i < S.size(); ++i) {
      const PathSample& z = S[i];
      if (!(z.d < 22)) continue;
      for (const PathSample& b : o.samples) {
        if (!(b.d < 22 && within(b.x - z.x, b.y - z.y, 2.3))) continue;
        settled = true;
        if (dm::abs(dm::wrap(b.h - z.h)) < 0.5) break;
        const double ti = z.d / dm::mx(P.v, 2), tj = b.d / o.v;
        if (tj < ti + 1.8 && tj > ti - 3 && robotWait_ < 6) lim(z.d - 5);
        break;
      }
    }
  }
  for (const int k : win_.crossings) {
    const std::size_t i = uz(k);
    const auto& people = crossingPeds_[i];
    if (people.empty()) continue;
    const Crossing& c = city_.crossings()[i];
    const Rel r(c.x - P.x, c.y - P.y, pc, ps);
    if (r.f > 1.5 && r.f < 32 && dm::abs(r.l) < c.width / 2 && std::any_of(people.begin(), people.end(), [](const Pedestrian* p) { return p->stage == PedStage::Cross; })) lim(r.f - 4.8);
  }
  for (const Pedestrian* p : onRoad_) {
    for (const PathSample& z : S)
      if (within(p->x - z.x, p->y - z.y, 2.2)) { lim(z.d - 6); break; }
    Meet m;
    if (meetPath(P, S, *p, m) && (m.u - p->u) * p->dir > -(m.half + 0.8) && (m.u - p->u) * p->dir < m.half + 6) lim(m.d - 2.8);
  }

  // pedals and indicator
  robotWait_ = P.v < 0.3 ? robotWait_ + dt : dm::mx(0, robotWait_ - dt * 2);
  const double need = vt - P.v;
  P.throttle = need > 0.15 ? dm::clamp(need * 0.45, 0.12, 0.7) : 0;
  P.brake = need < -0.35 ? dm::clamp(-need * 0.4, 0.06, 1) : vt < 0.2 ? 0.4 : 0;
  if (P.brake > 0) P.throttle = 0;
  P.reverse = false;
  if (!city_.whole()) {  // nose against a wall after a tight turn: back off a little, wheels the other way, and try again
    robotPush_ = P.throttle > 0.2 && dm::abs(P.v) < 0.15 ? robotPush_ + dt : 0;
    if (robotPush_ > 2.5) { robotBack_ = 3; robotPush_ = 0; }
    if (robotBack_ > 0) { robotBack_ -= dt; P.reverse = true; P.throttle = 0.3; P.brake = 0; P.steer = -P.steer; }
  }
  if (g.valid && !g.end && g.dist < 32) P.indicator = g.angle > 0 ? -1 : 1;
  else if (!city_.whole() && robotEdge_ == P.edge && dm::abs(e.laneOff(std::min(robotLane_, e.lanes - 1)) - P.lat) > 1.2) P.indicator = e.laneOff(std::min(robotLane_, e.lanes - 1)) > P.lat ? 1 : -1;  // changing lanes
  else if (!city_.whole() && P.v > 2 && dm::abs(dm::wrap(e.endHeading() - P.h)) < 0.15 && (!nx || dm::abs(dm::wrap(nx->endHeading() - P.h)) < 0.15)) P.indicator = 0;  // a gentle turn does not throw the stalk back
}

}  // namespace citydrive
