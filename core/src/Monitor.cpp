// The law monitor: watches the learner and logs what a patient examiner would.
#include "SimShared.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

void Sim::watch(double dt) {
  Player& P = *player_;
  const City& C = city_;
  const Edge* prefer[3];
  std::size_t preferred = 0;
  if (route_)
    for (std::size_t i = uz(ri_); i < route_->size() && preferred < 3; ++i) prefer[preferred++] = (*route_)[i];
  double favour = 3;
  if (keen_ && P.indicator && preferred) {  // it signals the turn of the way and is about to make it: half round, it is not on the road straight across
    const Guide g = guide();
    if (g.valid && !g.end && g.dist < 25 && P.indicator == (g.angle > 0 ? -1 : 1)) favour = 8;
  }
  const City::Located loc = C.locate(P.x, P.y, P.v < -0.3 ? dm::wrap(P.h) : P.h, prefer, preferred, P.z, favour);  // the second wrap only settles the last bit, as in the prototype
  if (!loc.edge) return;
  const Edge& e = *loc.edge;
  const Edge* was = P.edge;
  P.edge = &e;
  P.s = loc.p.s;
  P.lat = loc.p.lat;
  P.z = e.zAt(P.s);
  sett_ = e.way->surface == "sett";
  const double v = P.v * 3.6, pc = dm::cos(P.h), ps = dm::sin(P.h);
  const auto law = [this](Code c, double cooldown = 9) { emit(EventKind::Law, c, cooldown); };
  const auto good = [this](Code c, double cooldown = 9) { emit(EventKind::Good, c, cooldown); };

  // route progress
  if (route_) {
    const int i = routeFind(&e, std::max(0, ri_ - 1));
    if (i >= 0 && i < ri_ + 6) {
      ri_ = i;
      offRouteFor_ = 0;
      onRouteAt_ = P.dist;
    } else if (keen_ && stillThere()) {  // in the middle of a wide junction the nearest piece of road is often not the one it is turning into
    } else if ((offRouteFor_ += dt) > 2.5 && P.v > 1) {
      City::Route r;
      if (uz(ri_) + 1 < route_->size()) missed_.push_back({(*route_)[uz(ri_)]->index, (*route_)[uz(ri_) + 1]->index});
      if (findRoute(e, P.s, r)) {
        route_ = std::make_shared<const City::Route>(std::move(r));
        ri_ = 0;
        emit(EventKind::Info, Code::Reroute, 6);
        turnedAt_ = P.dist;  // nor who was told to turn only now
      }
      offRouteFor_ = 0;
    }
    if (!done_ && within(P.x - dest_.x, P.y - dest_.y, 11)) { done_ = true; emit(EventKind::Info, Code::Arrived); }
  }

  // speed
  const double over = v - e.limitKmh;
  if (land_) {
    const double limit = limitIn(*land_, e.limitKmh, wet_, sight_);
    const bool known = e.way->sureLimit || e.limitKmh == land_->town;  // without a sign the law says 50 in town
    const Speeding q = speeding(*land_, v, limit, known);
    overFor_ = q.what != Speeding::Fine ? overFor_ + dt : 0;
    if (overFor_ > 2) {
      Event x;
      x.overKmh = static_cast<int>(dm::round(v - limit));
      x.limitKmh = static_cast<int>(limit);
      x.step = q.step;
      x.detail = known ? Case::Plain : Case::Estimated;
      emit(q.what == Speeding::Offence ? EventKind::Law : EventKind::Slip, q.far ? Code::Speed60 : q.step ? Code::Speed40 : Code::Speed10, 25, &x);
    }
  } else overFor_ = over > dm::mx(5, v * 0.05) ? overFor_ + dt : 0;
  if (!land_ && overFor_ > 2) {
    Event x;
    x.overKmh = static_cast<int>(dm::round(over));
    x.limitKmh = static_cast<int>(e.limitKmh);
    emit(EventKind::Law, over <= 15 && over - 5 <= 10 ? Code::Speed10 : over <= 45 ? Code::Speed40 : Code::Speed60, 25, &x);
  }

  // wrong way
  const double hd = dm::abs(dm::wrap(loc.p.h - P.h));
  const bool crossed = hd < 1.2 && loc.p.lat < -e.width / 2 - 0.3 && e.oncomingLeft;  // left of the dashes that lead into this road
  wrongFor_ = P.v > 1 && (crossed || (hd > 2.2 && e.oneWay && loc.p.d < e.width / 2)) ? wrongFor_ + dt : 0;
  if (wrongFor_ > 1.3) law(Code::Wrong, 20);

  // signals and stop signs: did the front of the car cross the line?
  const double fx = P.x + pc * 1.9, fy = P.y + ps * 1.9;
  P.signal = SignalAhead();
  const bool onLine = hd < 1.2 && loc.p.d < e.width / 2 + 1.5;
  if (onLine)
    pathAhead(62, [&](const Edge& q, double b) {
      for (const auto& g : q.signals) {
        const double f = b + g.s - 1.9;
        if (f > 0 && (!P.signal.valid || f < P.signal.dist)) {
          const LightState l = signal(g.signal);
          P.signal = {true, g.signal, f, l.colour, l.left};
        }
      }
    });
  const SignalAhead S0 = signalWas_, S1 = P.signal;
  if (S0.valid && onLine && S0.dist < 3 && P.v > 0.6 && (!S1.valid || S1.signal != S0.signal)) {
    const Signal& g = C.signals()[uz(S0.signal)];
    const Light l = signal(S0.signal).colour;
    const bool passed = (g.x - fx) * dm::cos(g.h) + (g.y - fy) * dm::sin(g.h) < 0.6;
    if (passed && l == Light::Red && land_ && g.arrow) arrow_ = {true, g.h, 30};  // free only to the right: countryRules() looks where it goes
    else if (passed && l == Light::Red) law(Code::Red, 4);
    else if (passed && l == Light::Amber && amber_.signal == S0.signal && amber_.dist > amber_.v * 0.9 + amber_.v * amber_.v / 6 + 4) law(Code::Amber);  // could have stopped
  }
  if (S1.valid && S1.light == Light::Amber && amber_.signal != S1.signal && S1.left > C.amberSeconds() - 0.25) { amber_.signal = S1.signal; amber_.dist = S1.dist; amber_.v = P.v; }
  if (S1.valid && S1.light == Light::Red && amber_.signal == S1.signal) amber_.signal = -1;
  signalWas_ = S1;
  for (const int k : win_.yields) {
    const std::size_t i = uz(k);
    const Yield& y = C.yields()[i];
    const double dx = y.x - fx, dy = y.y - fy;
    if (dm::abs(dx) + dm::abs(dy) > 25 || dm::abs(dm::wrap(y.h - P.h)) > 1.0) continue;
    const Rel r(dx, dy, dm::cos(y.h), dm::sin(y.h));
    if (dm::abs(r.l) > y.width / 2 + 0.6) continue;
    if (r.f > 0 && r.f < 9) { yieldMin_[i] = dm::mn(yieldMin_[i], P.v); yieldSeen_[i] = t_; }
    if (r.f <= 0 && r.f > -2 && yieldSeen_[i] != 0 && t_ - yieldSeen_[i] < 3) {
      if (y.stop && (!land_ || y.visible())) { if (yieldMin_[i] < 0.45) good(Code::FullStop); else law(Code::Stop); }
      yieldSeen_[i] = 0;
      yieldMin_[i] = 99;
    }
  }
  const bool light = S1.valid, notGreen = light && S1.light != Light::Green;
  waitGreen_ = P.v < 0.4 && light && S1.dist < 14 && !notGreen ? waitGreen_ + dt : 0;

  // crossings
  for (const int k : win_.crossings) {
    const std::size_t i = uz(k);
    const Crossing& c = C.crossings()[i];
    const double dx = c.x - P.x, dy = c.y - P.y;
    if (crossingPeds_[i].empty() || dm::abs(dx) + dm::abs(dy) > 30) continue;
    if (dm::abs(dx * ps - dy * pc) > c.width / 2) continue;
    for (const Pedestrian* q : crossingPeds_[i]) {
      if (q->stage != PedStage::Cross) continue;
      const Rel r(q->x - P.x, q->y - P.y, pc, ps);
      const bool approaching = dm::sign(r.l) != dm::sign((-q->s * ps - q->c * pc) * q->dir);
      if (dm::abs(q->u) < c.width / 2 - 0.1 && r.f > 1 && r.f < 3.6 && dm::abs(r.l) < (approaching ? 3.4 : 1.7) && P.v > 1.2) { law(Code::Ped, 10); danger_ = t_; }
      if (P.v < 1 && r.f > 0 && r.f < 9 && dm::abs(r.l) < 4.5 && !(notGreen && S1.dist < 9)) good(Code::YieldPed, 14);
    }
  }

  // following
  lead_.reset();
  for (const ActorPtr& o : nearby_) {
    if (o == player_ || o->isStatic || dm::abs(o->z - P.z) > 3) continue;
    const Rel r(o->x - P.x, o->y - P.y, pc, ps);
    if (r.f > 0 && r.f < 45 && dm::abs(r.l) < 1.2 + r.f * 0.02 && dm::abs(dm::wrap(o->h - P.h)) < 0.7 && (!lead_ || r.f < leadDist_)) {
      lead_ = o;
      leadDist_ = r.f;
      leadGap_ = r.f - o->length / 2 - 2;
    }
  }
  const int leadId = lead_ ? lead_->id : -1;
  if (leadId != leadWas_) { leadWas_ = leadId; followFor_ = 0; leadT_ = t_; }
  const double seconds = lead_ && P.v > 5 ? leadGap_ / P.v : 9;
  followFor_ = seconds < 0.85 && t_ - cutT_ > 6 && t_ - leadT_ > 2.5 && lead_->kind != Kind::Scooter ? followFor_ + dt : 0;
  if (followFor_ > 2.2) emit(land_ ? EventKind::Slip : EventKind::Law, Code::Follow, 22);  // no country names a number

  // never leave the learner trapped in a jam
  const auto forward = [&](const Actor& c) { return (c.x - P.x) * pc + (c.y - P.y) * ps; };
  const bool boxed = P.v < 0.4 && !P.parked && !(notGreen && S1.dist < 6) &&
                     std::any_of(cars_.begin(), cars_.end(), [&](const ActorPtr& c) { return c->v < 0.4 && t_ - c->heldAt > 4 && within(c->x - P.x, c->y - P.y, 9) && forward(*c) > 0; });
  jamFor_ = boxed ? jamFor_ + dt : dm::mx(0, jamFor_ - dt * 3);
  if (jamFor_ > 30) {
    jamFor_ = 0;
    emit(EventKind::Info, Code::Cleared, 1);
    for (const ActorPtr& c : cars_)
      if (c->v < 0.6 && c->kind != Kind::Tram && within(c->x - P.x, c->y - P.y, 34) && forward(*c) > -3) c->goneAt = t_ + 0.6;
  }

  // whole cities: a knot that nobody has untied for more than a minute, trams and those beside included
  if (keen_) {
    // having to back off is no way out: only 12 m forward count, or being somewhere else altogether
    if (!within(P.x - knotX_, P.y - knotY_, 12) && ((P.x - knotX_) * dm::cos(knotH_) + (P.y - knotY_) * dm::sin(knotH_) > -3 || !within(P.x - knotX_, P.y - knotY_, 60))) { knotX_ = P.x; knotY_ = P.y; knotH_ = P.h; knotFor_ = 0; }
    const bool nose = std::any_of(cars_.begin(), cars_.end(), [&](const ActorPtr& c) {  // somebody stands across my way
      const Rel r(c->x - P.x, c->y - P.y, dm::cos(P.h), dm::sin(P.h));
      return c->v < 0.6 && dm::cos(c->h - P.h) < 0.3 && r.f > 0 && r.f < 4 + c->length / 2 && dm::abs(r.l) < 1.6;
    });
    const bool waits = P.parked || (notGreen && S1.dist < 16 && !nose) || pedClose() || (lead_ && leadGap_ < 9 && t_ - lead_->heldAt < 4 && dm::cos(lead_->h - P.h) > 0.5);
    const bool others = std::any_of(cars_.begin(), cars_.end(), [&](const ActorPtr& c) { return c->v < 0.6 && within(c->x - P.x, c->y - P.y, 7 + c->length / 2); });
    if (!waits && others && dm::abs(P.v) < 2.5) knotFor_ += dt;
    if (knotFor_ > 60) {
      knotFor_ = 0;
      emit(EventKind::Info, Code::Cleared, 1);
      for (const ActorPtr& c : cars_)
        if (c->v < 0.8 && (within(c->x - P.x, c->y - P.y, 12 + c->length / 2) || (within(c->x - P.x, c->y - P.y, 40) && forward(*c) > 0 && dm::cos(c->h - P.h) < -0.5))) c->goneAt = t_ + 0.6;
    }
  }

  // box blocking
  const Cluster* mid = C.centralCluster();
  if (!C.whole())
    for (const int k : win_.clusters) {
      const Cluster& c = C.clusters()[uz(k)];
      if (within(P.x - c.centre.x, P.y - c.centre.y, c.radius)) mid = &c;
    }
  const bool inBox = mid && within(P.x - mid->centre.x, P.y - mid->centre.y, mid->radius) && !(notGreen && S1.dist < 16);
  // whole cities: a queue before the stop line is not in the junction, and whoever lets people cross stands there rightly
  const bool allowed = keen_ && ((S1.valid && S1.dist < 16) || std::any_of(onRoad_.begin(), onRoad_.end(), [&](const Pedestrian* p) {
                                   const Rel r(p->x - P.x, p->y - P.y, dm::cos(P.h), dm::sin(P.h));
                                   return r.f > 0 && r.f < 11 && dm::abs(r.l) < 6;
                                 }));
  if (inBox && !wasInBox_) boxQueue_ = !keen_ || (lead_ && lead_->v < 2.5 && leadGap_ < 20);  // could be seen on the way in? Who waits in the middle to turn left does no wrong
  wasInBox_ = inBox;
  boxFor_ = inBox && P.v < 0.4 && !(lead_ && lead_->kind == Kind::Tram) && !pedClose() && !allowed && boxQueue_ ? boxFor_ + dt : 0;
  if (boxFor_ > 7) { law(Code::Block, 40); if (keen_) boxQueue_ = false; }  // once each time

  // turns without signalling
  if (P.indicator) P.lastIndicatorAt = t_;
  turned_ += -P.yaw * dt;
  turned_ *= 1 - dt * 0.32 * (keen_ ? dm::mn(1, P.v / 7) : 1);  // a turn at walking pace, or with a stop in it, is a turn too
  if (was && was != &e && (was->next.size() > 1 || !was->signals.empty())) {
    const Pose a = was->at(was->len), b = e.at(dm::mn(e.len, 14));
    if (dm::abs(dm::wrap(dm::atan2(b.y - a.y, b.x - a.x) - a.h)) > 0.5) forkAt_ = P.dist;  // it turned off there; a street that bends later on is no turn
  }
  if (dm::abs(turned_) > 0.85 && P.v > 1.5 && &e != turnEdge_) {
    const bool choice = keen_ ? P.dist - forkAt_ < 25 : !was || was->next.size() > 1 || !was->signals.empty();  // was there another way, where the turn began?
    const bool ring = land_ && e.way->ring;  // into a roundabout and round it: no duty to signal was found
    if (choice && !ring && !(t_ - P.lastIndicatorAt < 7)) law(Code::Signal, 14);
    else if (choice && !ring && land_ && coaching_ && land_->signalMetres > 0 && e.limitKmh <= land_->town && P.dist - blinkOn_[turned_ > 0] < land_->signalMetres && P.dist - turnedAt_ > land_->signalMetres + 25) {
      Event x;
      x.detail = Case::Late;
      emit(EventKind::Slip, Code::Signal, 14, &x);
    }
    turnedAt_ = P.dist;
    turnEdge_ = &e;
    turned_ = 0;
    if (P.indicator && !P.hazard) cancelIndicatorAt_ = t_ + 0.8;
  }
  if (cancelIndicatorAt_ != 0 && t_ > cancelIndicatorAt_) { P.indicator = 0; cancelIndicatorAt_ = 0; }

  // horn
  if (P.horn && !hornWas_) {
    hornT_ = t_;
    const bool risk = t_ - danger_ < 4 || t_ - cutT_ < 3 || (lead_ && leadGap_ < 4 && P.v > 4);
    if (!land_) { if (!risk) law(Code::Horn, 15); }
    else if (!risk) {
      const bool warns = land_->horn == citydrive::Horn::WarningAllowed, presses = lead_ && leadGap_ < 12 && t_ - honks_[0] < 15;  // the third time in 15 s (choice)
      if (warns ? presses : e.limitKmh <= land_->town) law(Code::Horn, 15);
      else if (!(warns && P.indicator && P.v > 1)) emit(EventKind::Slip, Code::Horn, 15);  // before a manoeuvre a warning is right
      honks_[0] = honks_[1];
      honks_[1] = t_;
    }
  }
  hornWas_ = P.horn;

  // trams
  if (dm::abs(P.v) > 1) movedAt_ = t_;
  for (const ActorPtr& ptr : cars_) {
    const Actor& o = *ptr;
    if (o.kind != Kind::Tram) continue;
    const double dx = o.x - P.x, dy = o.y - P.y, d = dm::hypot(dx, dy);
    if (d > 30) continue;
    const double across = dm::abs(dm::sin(o.h - P.h));
    const Rel r(dx, dy, dm::cos(o.h), dm::sin(o.h));
    const double l = dm::abs(r.l);
    if (!land_ && o.stopFor > 1 && !o.atIsland && l < 5 && r.f > 0 && r.f < 26 && P.v > 2.5 && across < 0.4) law(Code::Tram);
    if (keen_ && (o.leadId != P.id || t_ - movedAt_ > 3)) {}  // it brakes for somebody else, or for a car that has long been standing
    else if (o.stopFor <= 0 && o.acc < -3 && o.why != Why::Ped && -r.f > 0 && -r.f < 16 && l < 2.5 && across > 0.4) { law(Code::Tramway); danger_ = t_; }
    if (P.v < 0.5 && o.v > 2 && d < 22 && across > 0.4) good(Code::Tram, 30);
  }

  if (land_) countryRules(dt, e, hd);

  // zone notice
  if (C.hasTrafficZone() && !zoneTold_ && e.way->name == "Corso di Porta Romana" && dm::abs(dm::wrap(P.h - 2.36)) < 1 &&
      within(P.x - C.trafficZone().x, P.y - C.trafficZone().y, 14)) {
    zoneTold_ = true;
    emit(EventKind::Info, Code::TrafficZone);
  }

  // field notes: tell the learner about odd places, one at a time, important ones first
  const bool quiet = t_ - noteT_ <= 8;
  int best = -1;
  double bestDist = 0;
  for (const int k : win_.notes) {
    const std::size_t i = uz(k);
    const Note& n = C.notes()[i];
    if (noteTold_[i] || (quiet && !n.top)) continue;
    if (n.way && route_ && std::none_of(route_->begin(), route_->end(), [&n](const Edge* q) { return q->way->id == n.way; })) continue;
    const double d = dm::hypot(P.x - n.x, P.y - n.y);
    if (!(d < n.radius + 16)) continue;
    if (best >= 0) {
      const bool top = C.notes()[uz(best)].top;
      if (n.top != top ? top : d >= bestDist) continue;
    }
    best = static_cast<int>(i);
    bestDist = d;
  }
  if (best >= 0) {
    noteTold_[uz(best)] = 1;
    noteT_ = t_ + (C.notes()[uz(best)].top ? 6 : 0);
    Event x;
    x.note = best;
    emit(EventKind::Info, Code::Note, 0, &x);
  }

  // smoothness
  if (dm::abs(P.ax) > 3.4 && t_ - danger_ > 4) {
    P.calm = 0;
    P.harsh += dt;
  } else if (P.v > 2) {
    P.calm += dt;
  }
  if (P.calm > 60) { P.calm = 0; good(Code::Smooth); }
}

// What the prototype did not know: rules that differ from country to country. Only where land_ is set.
void Sim::countryRules(double dt, const Edge& e, double hd) {
  Player& P = *player_;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);

  // how long before a turn did the signal go on?
  if (P.indicator) {  // since where has it been on, for each side; a flick to the other side in between changes nothing
    const std::size_t side = P.indicator < 0;
    if (P.dist - blinkLast_[side] > 8) blinkOn_[side] = P.dist;
    blinkLast_[side] = P.dist;
  }
  if (P.parked) turnedAt_ = P.dist;  // who has only just set off could not signal earlier

  // a green arrow beside a red light frees the turn to the right and nothing else
  if (arrow_.on) {
    arrow_.left -= dm::abs(P.v) * dt;
    if (dm::wrap(P.h - arrow_.h) < -0.7) arrow_.on = false;
    else if (arrow_.left < 0) { arrow_.on = false; emit(EventKind::Law, Code::Red, 4); }
  }

  // people who wait at a zebra without lights
  for (const int k : win_.crossings) {
    const std::size_t i = uz(k);
    const Crossing& c = city_.crossings()[i];
    if (c.signalled || crossingPeds_[i].empty() || dm::abs(dm::cos(P.h - c.h)) < 0.7 || dm::abs(c.z - P.z) > 3) continue;
    const Rel r(c.x - P.x, c.y - P.y, pc, ps);
    if (r.f < -3 || r.f > 80 || dm::abs(r.l) > c.width / 2) continue;
    if (r.f > 1.9) {
      if (r.f - 1.9 - 2.6 < P.v * 1 + P.v * P.v / 4) continue;  // too late for a gentle stop: 1 s and 2 m/s2 (choice)
      for (const Pedestrian* q : crossingPeds_[i])
        if (q->stage == PedStage::Kerb && !q->blocked && !q->letsGo && q->waited > 0.5) { waitWho_[i] = q->id; waitSeen_[i] = t_; break; }
    } else if (P.v > 2 && hd < 1.2) {
      passedZebra(k);
    }
  }

  for (const ActorPtr& ptr : cars_) {
    const Actor& o = *ptr;
    if (!within(o.x - P.x, o.y - P.y, 40) || dm::abs(o.z - P.z) > 3) continue;
    const Rel r(P.x - o.x, P.y - o.y, dm::cos(o.h), dm::sin(o.h));  // where I am, seen from it
    const double same = dm::cos(o.h - P.h);
    // a tram that stands at a stop without an island, and I drive along beside it. Its place is its nose
    if (o.kind == Kind::Tram && o.stopFor > 0.5 && !o.atIsland && same > 0.9 && P.v > 1.5 && r.f + 1.9 > 2.2 - o.length && r.f < 1 && dm::abs(r.l) > 1.6 && dm::abs(r.l) < 5.5 &&
        (land_->tramStop == TramSide::Either || r.l > 0))
      emit(EventKind::Law, Code::Tram, 20);
    // past a cyclist
    if (o.kind == Kind::Bike && same > 0.7 && P.v > o.v + 0.5 && dm::abs(r.f) < 2.5 && r.l < 0) {
      const double gap = -r.l - (o.width + P.width) / 2;
      const int mine = o.edge == &e ? std::clamp(o.lane, 0, e.lanes - 1) : 0;
      const double line = e.laneOff(mine) - e.laneWidth / 2, over = line - (P.lat - P.width / 2);  // metres of the car beyond the line of the lane
      const bool close = land_->cyclistMetres > 0 ? gap < land_->cyclistMetres : over < (P.v * 3.6 > 50 ? P.width / 2 : 0);
      if (close && gap < 3) emit(EventKind::Law, Code::Cyclist, 12);
    }
  }
}

// Not on a road of the way, but no farther from it than the width of a junction, and not for long.
bool Sim::stillThere() const {
  const Player& P = *player_;
  if (P.dist - onRouteAt_ > 40) return false;
  for (std::size_t i = uz(ri_); i < route_->size() && i < uz(ri_) + 4; ++i)
    if ((*route_)[i]->project(P.x, P.y).d < 8) return true;
  return false;
}

// The front of the car goes over a zebra without lights.
void Sim::passedZebra(int crossing) {
  const std::size_t i = uz(crossing);
  Player& P = *player_;
  const Crossing& c = city_.crossings()[i];
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);
  Event x;
  for (const ActorPtr& o : cars_) {  // somebody stands there to let people cross
    if (o->why != Why::Ped || o->v > 0.5 || o->kind == Kind::Tram || !within(o->x - P.x, o->y - P.y, 14) || dm::cos(o->h - P.h) < 0.8) continue;
    const Rel r(o->x - P.x, o->y - P.y, pc, ps), z(c.x - o->x, c.y - o->y, pc, ps);
    const bool people = std::any_of(crossingPeds_[i].begin(), crossingPeds_[i].end(), [](const Pedestrian* q) { return q->stage == PedStage::Cross; });
    if (people && dm::abs(r.l) > 1.6 && dm::abs(r.l) < 7 && z.f > o->length / 2 && z.f < o->length / 2 + 6) { x.detail = Case::PassedStopped; emit(EventKind::Law, Code::Ped, 10, &x); return; }
  }
  const double seen = waitSeen_[i];
  waitSeen_[i] = -99;
  if (t_ - seen > 8) return;
  for (const Pedestrian* q : crossingPeds_[i]) {
    if (q->id != waitWho_[i] || q->stage != PedStage::Kerb || q->letsGo || q->blocked) continue;
    const bool fast = land_->waitingMaxKmh && P.v * 3.6 > land_->waitingMaxKmh + 3 && !P.edge->oneWay && P.edge->lanes == 1 && P.edge->limitKmh <= land_->town;
    x.detail = fast ? Case::WaitingFast : Case::Waiting;
    emit(land_->waiting == Waiting::Offence || fast ? EventKind::Law : EventKind::Slip, Code::Ped, 10, &x);
    return;
  }
}

}  // namespace citydrive
