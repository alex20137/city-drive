// The coach: mistakes that an examiner would mark but that no camera would fine. It watches, and changes nothing.
#include "SimShared.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

namespace {
bool has(const std::string& s, const char* word) { return s.find(word) != std::string::npos; }

// Two roads meet, none of them with a light or a sign, and he comes from the right: he goes first.
bool fromTheRight(const Edge* mine, const Actor& me, const Actor& him) {
  const double a = dm::wrap(him.h - me.h);  // anticlockwise of my heading: from my right
  if (!mine || !him.edge || him.edge->tram || a < 0.5 || a > 2.6) return false;
  const auto plain = [](const Edge& e) { return e.signals.empty() && e.yields.empty(); };
  return plain(*mine) && plain(*him.edge) && him.sign > 25 && !mine->way->ring;
}
}  // namespace

// The field notes marked "top" say where the paint itself is wrong. Nobody is told off for paint that lies.
bool Sim::paintLies(double x, double y) const {
  for (const Note& n : city_.notes())
    if (n.top && within(x - n.x, y - n.y, n.radius + 14)) return true;
  return false;
}

void Sim::coach(double dt) {
  Player& P = *player_;
  if (!P.edge) return;
  Coach& K = coach_;
  const Edge& e = *P.edge;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);
  const bool along = dm::abs(dm::wrap(e.at(P.s).h - P.h)) < 0.5 && dm::abs(P.lat) < e.width / 2 && !P.reverse;
  const bool standing = dm::abs(P.v) < 0.4;
  const Guide g = guide();
  const bool van = std::any_of(statics_.begin(), statics_.end(), [&](const ActorPtr& o) { return within(o->x - P.x, o->y - P.y, 34); });
  const bool stopAhead = P.signal.valid && P.signal.light != Light::Green && P.signal.dist < 60;
  const auto slip = [this](Code c, double cooldown) { emit(EventKind::Slip, c, cooldown); };
  const auto law = [this](Code c, double cooldown) { emit(EventKind::Law, c, cooldown); };

  // ---- a turn of the route that was driven past
  if (route_.get() != K.route) {
    if (K.route && K.turnDist < 45 && !K.fresh) slip(Code::Missed, 8);
    K.route = route_.get();
    K.turnDist = 1e9;
    K.fresh = false;
  } else if (g.valid && offRouteFor_ == 0) {
    K.turnDist = g.end ? 1e9 : g.dist;
  }

  // ---- the arrow painted in the lane against the way the car really went
  if (&e != K.edge) {
    const Edge* was = K.edge;
    if (was && K.along && was->sureTurns && was->lanes > 1 && (city_.whole() ? K.arrowFor <= 0 : City::arrowForbids(*was, K.last, e)) && static_cast<int>(was->turns->size()) == was->lanes && (was->dir > 0 || was->oneWay) &&
        std::find(was->next.begin(), was->next.end(), &e) != was->next.end() && !paintLies(P.x, P.y)) {
      K.arrow = (*was->turns)[uz(was->lanes - 1 - std::clamp(K.last, 0, was->lanes - 1))];
      K.arrowHeading = was->endHeading();
      K.arrowFor = 28;
    }
    K.from = was;
    K.edge = &e;
    K.lane = lane();
    K.laneFor = 0;
    K.newLane = K.lane;
    K.between = 0;
    K.settle = 20;  // where lanes join or split, the lane number settles first
  }
  K.last = lane();
  if (K.arrowFor > 0) {
    K.arrowFor -= dm::abs(P.v) * dt;
    if (K.arrowFor <= 0 && !K.arrow.empty() && !has(K.arrow, "none")) {
      const double went = dm::wrap(P.h - K.arrowHeading);
      const bool left = has(K.arrow, "left"), right = has(K.arrow, "right"), on = has(K.arrow, "through") || has(K.arrow, "merge") || (!city_.whole() && has(K.arrow, "slight"));
      if ((went > 0.7 && !left) || (went < -0.7 && !right) || (dm::abs(went) < 0.3 && !on)) law(Code::Arrow, 15);
    }
  }
  K.along = along;

  // ---- changing lane: signal first, and not into somebody's front bumper
  if (P.indicator) K.signalledAt = t_;
  if (K.settle > 0) {
    K.settle -= dm::abs(P.v) * dt;
    K.lane = K.newLane = lane();
    K.laneFor = 0;
  } else if (e.lanes > 1 && along && P.v > 2) {
    const int now = lane();
    if (now != K.lane) {
      if (now != K.newLane) { K.newLane = now; K.laneFor = 0; }
      K.laneFor += dt;
      if (K.laneFor > 0.7 && dm::abs(P.lat - e.laneOff(now)) < e.laneWidth * 0.38) {
        if (t_ - K.signalledAt > 4.5) law(Code::LaneSignal, 12);
        K.lane = now;
        K.movedAt = t_;
      }
    } else {
      K.laneFor = 0;
    }
    // straddling: the nearest lane centre is a good way off, and stays so
    const bool off = dm::abs(P.lat - e.laneOff(now)) > e.laneWidth * 0.33;
    K.between = off && !van && P.v > 3 && !P.indicator && !paintLies(P.x, P.y) ? K.between + dt : 0;
    if (K.between > 4) { slip(Code::Between, 25); K.between = 0; }
  } else {
    K.between = 0;
  }

  // ---- somebody had to brake hard because of the learner
  for (const int i : win_.yields) {
    const Yield& y = city_.yields()[uz(i)];
    if (land_ ? !y.visible() : y.guessed) continue;  // nobody is judged by a line without a sign that can be seen
    if (!city_.whole() && (P.x + pc * 1.9 - y.x) * dm::cos(y.h) + (P.y + ps * 1.9 - y.y) * dm::sin(y.h) < 1) continue;  // not over the line yet, or only its nose, to see: it may still stop
    if (within(y.x - P.x, y.y - P.y, y.width / 2 + 3) && dm::abs(dm::wrap(y.h - P.h)) < 1 && P.v > 0.5) K.enteredAt = t_;
  }
  if (P.v > 1)
    for (const ActorPtr& o : cars_) {
      if (o->leadId != P.id || !(o->acc < -3.4) || !(o->v > 2.5) || !within(o->x - P.x, o->y - P.y, 20)) continue;
      const Rel r(o->x - P.x, o->y - P.y, pc, ps);
      const double behind = -r.f - (o->length + P.length) / 2, faster = dm::mx(0, o->v - P.v);
      const bool tight = city_.whole() || behind < 0.5 * o->v + faster + faster * faster / 5;  // some brake although there was room
      const double road = P.s < 20 && K.from ? K.from->endHeading() : e.at(P.s).h;
      if (!city_.whole() && r.f > -8 && o->sign < 6 && dm::cos(o->h - P.h) < 0.9) continue;  // he brakes for his own line
      if (t_ - K.movedAt < 2.5 && r.f < -1 && dm::cos(o->h - P.h) > 0.6) { if (tight) law(Code::CutUp, 12); }
      else if (t_ - K.enteredAt < 4 && dm::cos(o->h - P.h) < 0.9) law(Code::GiveWay, 12);
      else if (!city_.whole() && r.f > -1 && dm::abs(dm::wrap(o->h - road)) > 0.5 && fromTheRight(P.s < 20 && K.from ? K.from : &e, P, *o)) law(Code::GiveWay, 12);
    }

  // ---- standing on the zebra while the queue ahead does not move
  bool onZebra = false;
  if (standing && !P.parked)
    for (const int i : win_.crossings) {
      const Crossing& c = city_.crossings()[uz(i)];
      if (!within(c.x - P.x, c.y - P.y, c.width / 2 + 3)) continue;
      const Rel r(P.x - c.x, P.y - c.y, dm::cos(c.h), dm::sin(c.h));
      onZebra |= dm::abs(dm::cos(P.h - c.h)) > 0.8 && dm::abs(r.l) < c.width / 2 && dm::abs(r.f) < 2.2;
    }
  K.zebra = onZebra ? K.zebra + dt : 0;
  if (!city_.whole() && !(lead_ && leadGap_ < 10 && lead_->v < 1)) K.zebra = 0;  // no queue: it waits at the line behind the zebra, as it should
  if (K.zebra > 4) { law(Code::Zebra, 30); K.zebra = 0; }

  // ---- hesitation, dawdling, a forgotten indicator, braking at nothing
  const bool crossing = standing && std::any_of(cars_.begin(), cars_.end(), [&](const ActorPtr& c) {
    const Rel r(c->x - P.x, c->y - P.y, pc, ps);
    if (!city_.whole() && dm::abs(r.l) > 2 && dm::abs(dm::sin(c->h - P.h)) < 0.3 && !(g.valid && !g.end && g.dist < 30 && g.angle > 0.6)) return false;  // it only passes on its own side
    return r.f > 0 && r.f < 13 + c->length / 2 && dm::abs(r.l) < 3 + c->length / 2;
  });
  const bool blocked = (lead_ && leadGap_ < 9) || crossing || pedClose() || van;
  K.green = standing && !P.parked && P.signal.valid && P.signal.light == Light::Green && P.signal.dist < 14 && !blocked && t_ - danger_ > 5 ? K.green + dt : 0;
  if (K.green > 4) { slip(Code::Hesitate, 25); K.green = 0; }

  double calm = 1e9;  // metres of plain road ahead
  if (g.valid) calm = g.dist;
  const bool dawdles = along && !stopAhead && !blocked && !(lead_ && leadGap_ < 35) && calm > 60 && P.v > 1 && P.v * 3.6 < e.limitKmh * 0.45 && e.lanes > 1;
  const bool open = dawdles && e.len - P.s > 15 && P.ax < 0.8;
  K.slow = open ? K.slow + dt : dawdles && !city_.whole() ? K.slow : 0;  // real streets are cut into short pieces: one end or one touch of the pedal does not start the count again
  if (K.slow > 7) { slip(Code::Slow, 40); K.slow = 0; }

  K.blinking = P.indicator && !P.hazard && P.v > 4 && dm::abs(turned_) < 0.25 && K.laneFor == 0 && (!g.valid || g.dist > 130) && t_ - K.movedAt > 5 && !van ? K.blinking + dt : 0;
  if (K.blinking > 9) { slip(Code::Blinker, 30); K.blinking = 0; }

  const bool others = !city_.whole() && std::any_of(cars_.begin(), cars_.end(), [&](const ActorPtr& c) {  // somebody comes from the side or moves over
    const Rel r(c->x - P.x, c->y - P.y, pc, ps);
    return r.f > 0 && r.f < 12 + P.v * 2 && dm::abs(r.l) < 9 && dm::abs(dm::sin(c->h - P.h)) > 0.12 && c->v > 0.5;
  });
  const bool reason = blocked || others || stopAhead || (lead_ && leadGap_ < 25) || t_ - danger_ < 4 || t_ - cutT_ < 4 || calm < 25 || (hasDest_ && within(P.x - dest_.x, P.y - dest_.y, 40));
  K.hard = P.ax < -5.2 && P.v > 3 && !reason ? K.hard + dt : 0;
  if (K.hard > 0.35) { slip(Code::Harsh, 20); K.hard = 0; }
}

// Where the map ends, the way on leads back: put the car on the closest road from which the place can be reached.
bool Sim::turnRound(double x, double y) {
  Player& P = *player_;
  const Edge* to = nullptr;
  double best = 160, at = 0;
  City::Field way;  // one search instead of one per candidate
  city_.field(x, y, way);
  for (const int k : win_.edges) {
    const Edge& e = city_.edges()[uz(k)];
    const Projection j = e.project(P.x, P.y);
    if (j.d >= best || e.len < 12 || e.way->cls < 1) continue;
    const double s = dm::clamp(j.s, 4, e.len - 8);
    const Pose p = e.at(s, e.laneOff(0));
    City::Route r;  // a street that holds the place itself still needs a way round to it
    if (!isFree(p.x, p.y, 9) || (way.next[uz(k)] < 0 ? !city_.route(&e, x, y, r) : !way.reaches(e))) continue;
    to = &e; best = j.d; at = s;
  }
  if (!to) return false;
  const Pose p = to->at(at, to->laneOff(0));
  standAt(p.x, p.y, p.h);
  return true;
}

void Sim::standAt(double x, double y, double h) {
  Player& P = *player_;
  P.x = x; P.y = y; P.h = dm::wrap(h);
  P.v = P.ax = P.yaw = P.wheel = 0;
  P.reverse = P.hazard = false; P.indicator = 0; P.parked = true;
  const City::Located at = city_.locate(x, y, P.h);
  if (at.edge) { P.edge = at.edge; P.s = at.p.s; P.lat = at.p.lat; }
  for (const ActorPtr& c : cars_)
    if (c->kind != Kind::Tram && within(c->x - x, c->y - y, 9)) c->goneAt = t_;
  robotEdge_ = nullptr;
  robotLane_ = keen_ ? lane() : 0;
  robotBias_ = 0;
  signalWas_ = SignalAhead();
  amber_.signal = -1;
  turned_ = wrongFor_ = overFor_ = waitGreen_ = followFor_ = boxFor_ = jamFor_ = 0;
  coach_ = Coach();
}

bool Sim::setDestination(double x, double y) {
  if (!ok_ || !player_->edge) return false;
  City::Route r;
  const Vec2 before = dest_;
  City::Field old;
  if (!city_.whole()) { old = std::move(field_); city_.field(x, y, field_); }
  dest_ = {x, y};
  missed_.clear();
  turnedAt_ = player_->dist;  // the first turn may be close
  if (!findRoute(*player_->edge, player_->s, r) && !(turnRound(x, y) && findRoute(*player_->edge, player_->s, r))) {
    dest_ = before;
    if (!city_.whole()) field_ = std::move(old);
    return false;
  }
  route_ = std::make_shared<const City::Route>(std::move(r));
  hasDest_ = true;
  ri_ = 0;
  offRouteFor_ = 0;
  done_ = false;
  coach_.fresh = true;  // a new destination is not a missed turn
  return true;
}

}  // namespace citydrive
