// Pedestrians, and the director: local habits aimed at the learner, always survivable.
#include "SimShared.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

// --- people -----------------------------------------------------------------------------
// They come walking along the pavement, wait at the kerb, cross, and walk away along the pavement. They look before they step out and
// while they cross; drivers give way to whoever is on the road (Traffic.cpp). Nobody appears or vanishes where the learner can see it.

// Not every tram line runs in a street: where one leaves the asphalt, its rails and the width of a tram are no pavement.
void Sim::layRails() {
  double x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (const Edge& e : city_.tramEdges())
    for (const Vec2& p : e.pts) { x0 = dm::mn(x0, p.x); y0 = dm::mn(y0, p.y); x1 = dm::mx(x1, p.x); y1 = dm::mx(y1, p.y); }
  if (x1 < x0) return;
  rails_.reset(8, x0, y0, x1, y1);
  for (const Edge& e : city_.tramEdges())
    for (double s = 0; s <= e.len; s += 1) {
      const Pose p = e.at(s);
      if (auto* cell = rails_.find(rails_.index(p.x), rails_.index(p.y))) cell->push_back({p.x, p.y});
    }
}

bool Sim::byRails(double x, double y) const {
  for (int i = -1; i < 2; ++i)
    for (int j = -1; j < 2; ++j)
      if (const auto* cell = rails_.find(rails_.index(x) + i, rails_.index(y) + j))
        for (const Vec2& p : *cell)
          if (within(p.x - x, p.y - y, 2)) return true;
  return false;
}

bool Sim::pavement(double x, double y, double room) const { return city_.offRoad(x, y) > room && !city_.insideBuilding(x, y) && !byRails(x, y); }

// Follows the pavement from (x, y): straight on where there is room, round the corner where a road or a wall comes.
void Sim::stroll(double x, double y, double h, int steps, std::vector<Vec2>& out) const {
  constexpr double step = 1.5;
  for (int i = 0; i < steps; ++i) {
    double best = 1e9, bx = 0, by = 0, bh = 0;
    for (int k = 0; k < 11; ++k) {
      const double turn = (k % 2 ? 0.3 : -0.3) * ((k + 1) / 2), a = h + turn, c = dm::cos(a), s = dm::sin(a), px = x + c * step, py = y + s * step;
      const double o = city_.offRoad(px, py);
      if (!(o > 0.6) || dm::abs(turn) >= best || city_.insideBuilding(px, py) || byRails(px, py)) continue;
      double cost = dm::abs(turn) + 0.35 * dm::mx(0, o - 2.2) + 0.8 * dm::mx(0, 1.1 - o);
      if (city_.insideBuilding(px - s * 0.4, py + c * 0.4) || city_.insideBuilding(px + s * 0.4, py - c * 0.4)) cost += 0.4;
      if (cost < best) { best = cost; bx = px; by = py; bh = a; }
      if (best < 0.02) break;
    }
    if (best > 1e8) return;
    x = bx; y = by; h = bh;
    out.push_back({x, y});
  }
}

// How far from the middle of a crossing line the pavement begins on one side; 0 when it does not begin within reach.
double Sim::kerb(const Crossing& at, double c, double s, double side, double most) const {
  for (int i = 0; 0.4 + i * 0.2 < most; ++i) {
    const double q = 0.4 + i * 0.2, u = side * (at.width / 2 + q), v = side * (at.width / 2 + 1.4);
    if (!pavement(at.x - s * u, at.y + c * u, 0.5)) continue;
    return q < 1.4 && pavement(at.x - s * v, at.y + c * v, 0.5) ? v : u;
  }
  return 0;
}

// Where a crossing really begins and ends. Some lead over a second carriageway before there is a pavement to stand on, and an island
// too small to walk along is no end. Worked out once, when somebody first wants to cross there.
const Sim::Ends& Sim::ends(int crossing) {
  Ends& E = ends_[uz(crossing)];
  if (E.known) return E;
  E.known = true;
  E.ok = true;
  const Crossing& at = city_.crossings()[uz(crossing)];
  const double c = dm::cos(at.h), s = dm::sin(at.h);
  for (int side = -1; side < 2; side += 2) {
    bool found = false, was = false;
    for (int i = 0; i < 108 && !found; ++i) {
      double u = side * (at.width / 2 + 0.4 + i * 0.2);
      const bool now = pavement(at.x - s * u, at.y + c * u, 0.5), begins = now && !was;
      was = now;
      if (!begins) continue;
      const double v = side * (at.width / 2 + 1.4);
      if (i < 5 && pavement(at.x - s * v, at.y + c * v, 0.5)) u = v;
      const double x = at.x - s * u, y = at.y + c * u;
      for (int way = 0; way < 2; ++way) {
        std::vector<Vec2>& w = E.walk[(side > 0 ? 2 : 0) + way];
        w.clear();
        stroll(x, y, way ? at.h : at.h + dm::kPi, 45, w);
        double far = 0;
        for (const Vec2& p : w) far = dm::mx(far, dm::hypot(p.x - x, p.y - y));
        if (far < 12) w.clear(); else found = true;
      }
      (side > 0 ? E.hi : E.lo) = u;
    }
    E.ok = E.ok && found;
  }
  return E;
}

// Could the learner see somebody standing here? Not behind the car, not far away and not behind a building.
bool Sim::inSight(double x, double y) const {
  const Player& P = *player_;
  const double dx = x - P.x, dy = y - P.y, d = dm::hypot(dx, dy);
  if (d > 130 || dx * dm::cos(P.h) + dy * dm::sin(P.h) < 0) return false;
  const int n = static_cast<int>(dm::floor(d / 2));
  for (int i = 1; i < n; ++i)
    if (city_.insideBuilding(P.x + dx * i / n, P.y + dy * i / n)) return false;
  return true;
}

void Sim::addPed(Birth how) {
  const Player& P = *player_;
  const auto& all = city_.crossings();
  const bool first = how != Birth::Unseen;
  std::vector<int> C;
  for (const int k : win_.crossings) {
    const std::size_t i = uz(k);
    const double d = dm::hypot(all[i].x - P.x, all[i].y - P.y);
    if (d < 120 && d > (first ? 0 : 18) && (city_.whole() || crossingPeds_[i].size() < 3)) C.push_back(static_cast<int>(i));
  }
  if (C.empty()) return;
  auto q = std::make_shared<Pedestrian>();
  const auto choose = [&] { return C[static_cast<std::size_t>(dm::floor(rng_.next() * static_cast<double>(C.size())))]; };
  q->crossing = choose();
  const int other = choose();
  const Crossing& one = all[uz(q->crossing)];
  if ((one.x - P.x) * dm::cos(P.h) + (one.y - P.y) * dm::sin(P.h) < -10) q->crossing = other;  // rather where the learner is going than behind
  q->at = all[uz(q->crossing)];
  q->side = rng_.next() < 0.5 ? -1 : 1;
  int way = rng_.next() < 0.5 ? 0 : 1;
  q->turn = rng_.next() < 0.5 ? 0 : 1;
  q->offset = (rng_.next() - 0.5) * 2.6;
  q->pace = 1.1 + rng_.next() * 0.5;
  q->waitFor = 0.4 + rng_.next() * 1.6;
  q->colour = rng_.next();
  q->bold = rng_.next() < cfg_->aggression * 0.5;
  const double pick = rng_.next();
  const Ends& E = ends(q->crossing);
  if (!E.ok) return;
  q->c = dm::cos(q->at.h);
  q->s = dm::sin(q->at.h);
  q->u = q->side > 0 ? E.hi : E.lo;
  q->to = q->side > 0 ? E.lo : E.hi;
  q->dir = -q->side;
  const auto line = [&](double u) { return Vec2{q->at.x - q->s * u + q->c * q->offset, q->at.y + q->c * u + q->s * q->offset}; };
  Vec2 k = line(q->u), z = line(q->to);
  if (!pavement(k.x, k.y, 0.4) || !pavement(z.x, z.y, 0.4)) { q->offset = 0; k = line(q->u); }
  q->home = q->shift = q->offset;
  const int here = q->side > 0 ? 2 : 0;
  if (E.walk[here + way].empty()) way = 1 - way;
  const std::vector<Vec2>& w = E.walk[here + way];
  const int n = static_cast<int>(w.size());
  const auto room = [&](const Vec2& p) {  // not under the nose of something that swings over the kerb
    return std::none_of(nearby_.begin(), nearby_.end(), [&p](const ActorPtr& v) { return within(v->x - p.x, v->y - p.y, v->length / 2 + 3); });
  };
  int from = -1;  // 0 is the kerb, more is further along the pavement
  if (first) {
    from = static_cast<int>(dm::floor(pick * (n + 1)));
  } else {
    for (int i = 0; i <= n && from < 0; ++i) {
      const Vec2 p = i ? w[uz(i - 1)] : k, more = i < n ? w[uz(i)] : p;
      if (!inSight(p.x, p.y) && !inSight(more.x, more.y) && room(more)) from = std::min(i + 1, n);  // well round the corner, not half hidden by it
    }
  }
  if (from < 0) return;
  const Vec2 p = from ? w[uz(from - 1)] : k;
  if (!room(p)) return;
  q->x = p.x;
  q->y = p.y;
  q->id = nextId_++;
  q->state = PedState::Walk;
  q->speed = q->pace;
  if (how == Birth::Leaving) {
    q->stage = PedStage::Leave;
    q->path.assign(w.begin() + from, w.end());
  } else {
    for (int i = from - 1; i > 2; --i) q->path.push_back(w[uz(i - 1)]);
    q->path.push_back(k);
  }
  if (from && !q->path.empty()) q->h = dm::atan2(q->path[0].y - q->y, q->path[0].x - q->x);
  else q->h = dm::atan2(q->c * q->dir, -q->s * q->dir);
  peds_.push_back(std::move(q));
}

// On a crossing without lights people come in one after the other for ever. When cars have waited a while, those at the kerb let some of them go.
bool Sim::peopleMayGo(const Pedestrian& q) {
  const auto same = [&q](const Turn& t) { return t.crossing == q.crossing; };
  auto it = std::find_if(turns_.begin(), turns_.end(), same);
  if (it == turns_.end()) { turns_.push_back({q.crossing, t_, t_}); return true; }
  if (t_ - it->last > 6) it->since = t_;          // it has been empty for a while: a new turn
  if (t_ - it->since > 12) return false;
  it->last = t_;
  return true;
}

// Metres from (x, y) to the learner's car.
double Sim::fromLearner(double x, double y) const {
  const Player& P = *player_;
  const Rel r(x - P.x, y - P.y, dm::cos(P.h), dm::sin(P.h));
  return dm::mx(dm::abs(r.f) - P.length / 2, dm::abs(r.l) - P.width / 2);
}

// The learner's car has ended up on the pavement: walk round it. Turns want, the way to go, as little as needed; false when there is no way.
bool Sim::roundLearner(Pedestrian& q, double& want) const {
  if (!within(q.x - player_->x, q.y - player_->y, 5)) return true;
  while (q.leg + 1 < q.path.size() && fromLearner(q.path[q.leg].x, q.path[q.leg].y) < 0.6) ++q.leg;  // that point is under the car
  const double now = fromLearner(q.x, q.y);
  for (int k = 0; k < 11; ++k) {
    const double a = want + (k % 2 ? 0.3 : -0.3) * ((k + 1) / 2), x = q.x + dm::cos(a) * 0.6, y = q.y + dm::sin(a) * 0.6, at = fromLearner(x, y);
    if (at < 0.45 && at < now + 0.1) continue;
    if (k && !pavement(x, y, 0.25)) continue;
    want = a;
    return true;
  }
  return false;
}

// One step along the pavement. Returns true at the end of the path.
bool Sim::amble(Pedestrian& q, double dt) const {
  while (q.leg < q.path.size() && dm::hypot(q.path[q.leg].x - q.x, q.path[q.leg].y - q.y) < (q.leg + 1 < q.path.size() ? 0.8 : 0.15)) ++q.leg;
  if (q.leg >= q.path.size()) return true;
  const bool last = q.leg + 1 == q.path.size();
  const Vec2& p = q.path[q.leg];
  const double a = dm::atan2(p.y - q.y, p.x - q.x), aside = last ? 0 : q.home * 0.25;  // not everybody on the same line
  double want = dm::atan2(p.y + dm::cos(a) * aside - q.y, p.x - dm::sin(a) * aside - q.x);
  if (!roundLearner(q, want)) {  // no way past: wait a little, then turn back
    q.state = PedState::Wait;
    q.speed = 0;
    if ((q.waited += dt) > 6) { q.stage = PedStage::Leave; q.waited = q.held = 0; q.leg = 0; q.path.clear(); stroll(q.x, q.y, q.h + dm::kPi, 45, q.path); }
    return false;
  }
  const double e = dm::wrap(want - q.h);
  q.h = dm::wrap(q.h + dm::clamp(e, -3 * dt, 3 * dt));
  q.speed = q.pace * dm::mx(0, dm::cos(e));
  q.x += dm::cos(q.h) * q.speed * dt;
  q.y += dm::sin(q.h) * q.speed * dt;
  q.state = PedState::Walk;
  return false;
}

// Metres from (x, y) to where the front of a long vehicle will be in the next second and a half: its middle follows the lane, its front swings wide.
double Sim::swing(const Actor& v, double x, double y) const {
  constexpr double step = 0.25;
  const double fast = dm::mx(v.v, 1.5), most = fast / (v.length * 0.62) * 0.95 * step, look = 1.5 + v.length * 0.35 + fast * 0.32, front = v.length / 2 - 1.2;
  double px = v.x, py = v.y, h = v.h, least = 1e9;
  for (int i = 1; i < 7; ++i) {
    const PathSample z = ahead(v, look + fast * step * i);
    h += dm::clamp(dm::wrap(dm::atan2(z.y - py, z.x - px) - h), -most, most);
    const double c = dm::cos(h), s = dm::sin(h);
    px += c * fast * step;
    py += s * fast * step;
    const Rel r(x - px - c * front, y - py - s * front, c, s);
    least = dm::mn(least, dm::mx(dm::abs(r.l) - v.width / 2, dm::abs(r.f) - 1.3));
  }
  return least;
}

// On the pavement: a step aside when a vehicle cuts the corner too close, or when the long side of a bus swings over it.
bool Sim::dodge(Pedestrian& q, double dt) {
  static constexpr double kWays[8][2] = {{1, 0}, {0.7, 0.7}, {0, 1}, {-0.7, 0.7}, {-1, 0}, {-0.7, -0.7}, {0, -1}, {0.7, -0.7}};
  for (const ActorPtr& ptr : nearby_) {
    const Actor& v = *ptr;
    const double far = v.length > 8 ? 34 : 14;
    if (dm::abs(v.x - q.x) > far || dm::abs(v.y - q.y) > far || (dm::abs(v.v) < 0.2 && (v.length < 8 || v.next.empty()))) continue;
    double half = v.length / 2;
    if (!v.trail.empty() && v.length > 8) { body(v, bodyScratch_); half = 1.3; }
    else bodyScratch_.assign(1, {v.x, v.y, v.h});
    const double soon = 1 + dm::abs(v.v) * 0.8, bumper = v.length / 2;
    const auto room = [&](double x, double y) {  // metres to where it is now or will be in a moment
      double least = 1e9;
      for (const Pose& p : bodyScratch_) {
        const Rel r(x - p.x, y - p.y, dm::cos(p.h), dm::sin(p.h));
        least = dm::mn(least, dm::mx(dm::abs(r.l) - v.width / 2, dm::mx(r.f - half - (v.samples.empty() ? soon : 0.2), -r.f - half - 0.2)));
      }
      if (v.length > 8 && !v.next.empty()) return dm::mn(least, swing(v, x, y));
      for (const PathSample& z : v.samples) {  // the way that it is going to take
        if (z.d > bumper + soon) break;
        const Rel r(x - z.x, y - z.y, dm::cos(z.h), dm::sin(z.h));
        least = dm::mn(least, dm::mx(dm::abs(r.l) - v.width / 2, dm::abs(r.f) - 1.3));
      }
      return least;
    };
    double best = room(q.x, q.y);
    if (best > (v.length > 8 ? 0.7 : 0.5)) continue;  // a bus waits until there is 0.6
    int way = -1;
    for (int k = 0; k < 8; ++k) {
      const double x = q.x + kWays[k][0] * 0.4, y = q.y + kWays[k][1] * 0.4, at = room(x, y);
      if (at > best + 0.05 && pavement(x, y, 0.25)) { best = at; way = k; }
    }
    if (way < 0) continue;
    q.x += kWays[way][0] * 2 * dt;
    q.y += kWays[way][1] * 2 * dt;
    q.state = PedState::Walk;
    q.speed = 2;
    return true;
  }
  return false;
}

// Where a vehicle is about to cross the line that a person walks: m.d metres from its bumper, at m.u on the line, m.half either side.
// It starts from where the bumper really is, which in a bend is not where the lane is, and goes on along the planned path S.
bool Sim::meetPath(const Actor& v, const std::vector<PathSample>& S, const Pedestrian& q, Meet& m) {
  const bool tram = v.kind == Kind::Tram;  // a tram's position is its front
  const double c = dm::cos(v.h), s = dm::sin(v.h), nose = tram ? 1.2 : v.length / 2;
  double x0 = v.x + c * nose, y0 = v.y + s * nose, a0 = (x0 - q.at.x) * q.c + (y0 - q.at.y) * q.s - q.offset, u0 = (y0 - q.at.y) * q.c - (x0 - q.at.x) * q.s, way = 0;
  const std::size_t first = tram ? 0 : 1, n = S.size() > first ? S.size() - first : 1;
  for (std::size_t i = 0; i < n; ++i) {
    const double x = S.size() > first ? S[first + i].x : x0 + c * 10, y = S.size() > first ? S[first + i].y : y0 + s * 10;  // no plan yet: straight on
    const double dx = x - q.at.x, dy = y - q.at.y, a = dx * q.c + dy * q.s - q.offset, u = dy * q.c - dx * q.s, step = dm::hypot(x - x0, y - y0);
    if ((a > 0) != (a0 > 0)) {
      const double f = a0 / (a0 - a), k = dm::mn(3, dm::abs((u - u0) / (a - a0)));
      m.u = u0 + (u - u0) * f;
      m.half = v.width / 2 * dm::sqrt(1 + k * k);
      m.d = way + step * f;
      if (dm::abs(m.u - (q.u + q.to) / 2) < dm::abs(q.u - q.to) / 2 + m.half + 1) return true;
    }
    way += step;
    x0 = x; y0 = y; a0 = a; u0 = u;
  }
  return false;
}

// Does a straight body stand across the line? Then m says from where to where, and how far its tail is from the line.
bool Sim::meetBody(const Pose& p, double back, double front, double width, const Pedestrian& q, Meet& m) {
  const double C = dm::cos(p.h), S = dm::sin(p.h), ca = C * q.c + S * q.s, sa = S * q.c - C * q.s;  // along the road and across it
  const double dx = p.x - q.at.x, dy = p.y - q.at.y, a = dx * q.c + dy * q.s, u = dy * q.c - dx * q.s, w = width / 2;
  const double t0 = a - back * ca, t1 = a + front * ca, more = w * dm::abs(sa);
  if (q.offset < dm::mn(t0, t1) - more - 0.3 || q.offset > dm::mx(t0, t1) + more + 0.3) return false;
  double mid, half;
  if (dm::abs(ca) > 0.5) {
    const double t = dm::clamp((q.offset - a) / ca, -back, front);
    mid = u + sa * t;
    half = w / dm::abs(ca);
  } else {
    mid = u + sa * (front - back) / 2;
    half = dm::abs(sa) * (front + back) / 2 + w * dm::abs(ca);
  }
  const double from = m.on ? dm::mn(m.u - m.half, mid - half) : mid - half, to = m.on ? dm::mx(m.u + m.half, mid + half) : mid + half;
  if (!m.on) m.d = dm::abs(t0 - q.offset);  // from the line to the tail
  m.on = true;
  m.u = (from + to) / 2;
  m.half = (to - from) / 2;
  return true;
}

bool Sim::meetNow(const Actor& v, const Pedestrian& q, Meet& m) {
  m = Meet();
  if (!v.trail.empty() && v.length > 8) {
    body(v, bodyScratch_);
    double tail = 0;
    bool on = false;
    for (const Pose& p : bodyScratch_) {
      if (!on && meetBody(p, 1.3, 1.3, v.width, q, m)) { on = true; m.d += tail; }
      else meetBody(p, 1.3, 1.3, v.width, q, m);
      tail += 2.6;
    }
    return m.on;
  }
  return meetBody({v.x, v.y, v.h}, v.length / 2 + (v.v < -0.1 ? 3 : 0), v.length / 2, v.width, q, m);
}

// Before stepping out: is there anybody who could not stop any more, or who would have to brake harder than is polite?
bool Sim::mayStart(Pedestrian& q) {
  const double usual = q.bold ? 2.6 : 4;
  q.blocked = false;
  for (const ActorPtr& ptr : nearby_) {
    const Actor& v = *ptr;
    const bool learner = ptr == player_;
    if ((q.jay && learner) || dm::abs(v.x - q.at.x) > 90 || dm::abs(v.y - q.at.y) > 90) continue;
    const Rel r(q.at.x - v.x, q.at.y - v.y, dm::cos(v.h), dm::sin(v.h));
    if (r.f > 0 && v.v > 1 && dm::abs(r.l) < q.at.width / 2 + 1) {
      if (!q.at.signalled && !q.jay && r.f / v.v < usual && (learner || q.waited < 15)) return false;
      if (learner && r.f - 3 < v.v * 1.2 + v.v * v.v / 8) return false;
    }
    Meet m;
    const double fast = dm::abs(v.v);
    if (meetNow(v, q, m)) {
      const double left = (m.u - q.u) * q.dir;
      if (left + m.half + 0.5 < 0) continue;
      if (fast < 0.3) {
        if (q.waited > 6 && left - m.half > 3 && v.kind != Kind::Tram) continue;  // go as far as that and walk round it
        q.blocked = true;
        return false;
      }
      if ((left - m.half - 0.5) / q.pace < (v.v < 0 ? v.length : m.d) / fast + 0.5) return false;
      continue;
    }
    if (!meetPath(v, v.samples, q, m)) continue;
    const double left = (m.u - q.u) * q.dir, near = dm::mx(0, left - m.half - 0.5) / q.pace, far = (left + m.half + 0.5) / q.pace;
    const double d = m.d, a = learner ? 3 : v.accel;
    if (far < 0) continue;
    const bool first = v.kind == Kind::Tram || v.kind == Kind::Siren;
    if (far + (first ? 1.5 : 0.7) < (dm::sqrt(v.v * v.v + 2 * a * dm::mx(0, d)) - v.v) / a) continue;  // across before it can be here
    if (v.v > 2 && (d + v.length) / v.v + (first ? 1 : 0.5) < near) continue;                          // it is past before I get there
    if (first) {  // a tram goes first, unless it stands and will stand
      if (v.v < 0.3 && d > 1.2 && (v.why != Why::None || v.stopFor > far + 1)) continue;
      return false;
    }
    if (v.v < 0.3 ? d > (learner || v.why != Why::None ? 0.4 : 5) : d - 1.2 > v.v * (learner ? 1.2 : 0.5) + v.v * v.v / (learner ? 8 : 7)) continue;  // it can stop without trouble
    return false;
  }
  return true;
}

// Where to get round whatever stands in front of somebody on the road: the nearest offset with a gap between the vehicles, or their own.
double Sim::wayRound(const Pedestrian& q) {
  double best = q.offset, cost = 9;
  for (int side = -1; side < 2; side += 2) {
    double at = q.offset;
    bool moved = true;
    for (int tries = 0; tries < 8 && moved; ++tries) {
      moved = false;
      for (const ActorPtr& ptr : nearby_) {
        const Actor& v = *ptr;
        if (dm::abs(v.v) >= 0.3 || dm::abs(v.x - q.x) > 40 || dm::abs(v.y - q.y) > 40) continue;
        double a0 = 1e9, a1 = -1e9, u0 = 1e9, u1 = -1e9;
        const auto box = [&](double x, double y, double h, double half) {
          const double ca = dm::cos(h) * q.c + dm::sin(h) * q.s, sa = dm::sin(h) * q.c - dm::cos(h) * q.s, dx = x - q.at.x, dy = y - q.at.y;
          const double a = dx * q.c + dy * q.s, u = dy * q.c - dx * q.s, ea = half * dm::abs(ca) + v.width / 2 * dm::abs(sa), eu = half * dm::abs(sa) + v.width / 2 * dm::abs(ca);
          a0 = dm::mn(a0, a - ea); a1 = dm::mx(a1, a + ea); u0 = dm::mn(u0, u - eu); u1 = dm::mx(u1, u + eu);
        };
        if (!v.trail.empty() && v.length > 8) {
          body(v, bodyScratch_);
          for (const Pose& p : bodyScratch_) box(p.x, p.y, p.h, 1.3);
        } else {
          box(v.x, v.y, v.h, v.length / 2);
        }
        const double from = q.dir > 0 ? u0 - q.u : q.u - u1, to = q.dir > 0 ? u1 - q.u : q.u - u0;  // metres in front of me
        if (to < 0 || from > 2 || at < a0 - 0.45 || at > a1 + 0.45) continue;
        at = side > 0 ? a1 + 0.6 : a0 - 0.6;
        moved = true;
      }
    }
    if (!moved && dm::abs(at - q.home) < 9 && dm::abs(at - q.offset) < cost) { cost = dm::abs(at - q.offset); best = at; }
  }
  return best;
}

// Would a step along the road, forwards or back, lead into a vehicle?
bool Sim::fullBeside(const Pedestrian& q, double way) {
  const double x = q.x + q.c * way * 0.5, y = q.y + q.s * way * 0.5;
  for (const ActorPtr& ptr : nearby_) {
    const Actor& v = *ptr;
    if (dm::abs(v.x - x) > v.length + 1 || dm::abs(v.y - y) > v.length + 1) continue;
    const auto into = [&](const Pose& p, double half) {
      const double c = dm::cos(p.h), s = dm::sin(p.h);
      const Rel now(q.x - p.x, q.y - p.y, c, s), then(x - p.x, y - p.y, c, s);
      const double d = dm::mx(dm::abs(then.f) - half, dm::abs(then.l) - v.width / 2);
      return d < 0.3 && d < dm::mx(dm::abs(now.f) - half, dm::abs(now.l) - v.width / 2);
    };
    if (!v.trail.empty() && v.length > 8) {
      body(v, bodyScratch_);
      for (const Pose& p : bodyScratch_)
        if (into(p, 1.3)) return true;
    } else if (into({v.x, v.y, v.h}, v.length / 2)) {
      return true;
    }
  }
  return false;
}

// On the road: 1 when something comes that cannot stop, 2 when something stands in the way.
int Sim::mustHold(const Pedestrian& q) {
  int hold = 0;
  for (const ActorPtr& ptr : nearby_) {
    const Actor& v = *ptr;
    if (dm::abs(v.x - q.x) > 60 || dm::abs(v.y - q.y) > 60) continue;
    Meet m;
    const bool on = meetNow(v, q, m);
    if (!on && (v.v < 0.3 || !meetPath(v, v.samples, q, m))) continue;
    const bool moving = dm::abs(v.v) >= 0.3;
    const double left = (m.u - q.u) * q.dir, near = left - m.half - (on && moving && v.length > 8 ? 0.8 : 0.35), far = left + m.half + 0.35;  // the tail of a bus cuts in
    if (far < 0 || near > 0.5 || (near < -0.3 && !(on && moving && left > 0))) continue;
    if (on) {
      if (moving) return 1;
      hold = 2;
      continue;
    }
    const double d = m.d;
    const bool learner = ptr == player_, tram = v.kind == Kind::Tram;
    if (d / v.v > far / q.pace + (tram ? 1 : 0.3)) continue;
    if (d - 0.6 > v.v * (learner ? 0.7 : 0.15) + v.v * v.v / (tram ? 5 : 12)) continue;
    return 1;
  }
  return hold;
}

void Sim::leaveKerb(Pedestrian& q) {  // the crossing is behind, or given up: on along the pavement
  q.stage = PedStage::Leave;
  q.path.clear();
  q.leg = 0;
  q.look = q.held = 0;
  if (q.crossing >= 0) {
    auto& v = crossingPeds_[uz(q.crossing)];
    v.erase(std::remove(v.begin(), v.end(), &q), v.end());
    const Ends& E = ends_[uz(q.crossing)];
    const int here = q.u > 0 ? 2 : 0;
    const std::vector<Vec2>& w = E.walk[here + (E.walk[here + q.turn].empty() ? 1 - q.turn : q.turn)];
    q.path.assign(w.begin() + 1, w.end());
  } else {
    stroll(q.x, q.y, q.turn ? q.at.h : q.at.h + dm::kPi, 45, q.path);
  }
}

void Sim::walk(double dt) {
  const auto busy = std::count_if(peds_.begin(), peds_.end(), [](const PedPtr& q) { return q->stage != PedStage::Leave; });
  int want = wantPeds_;
  if (!city_.whole()) {  // where there are few crossings there are few people on them, or no car would ever get through
    pedsNear_ -= dt;
    if (pedsNear_ < 0) {
      pedsNear_ = 1;
      crossingsNear_ = static_cast<int>(std::count_if(win_.crossings.begin(), win_.crossings.end(), [&](int k) { const Crossing& c = city_.crossings()[uz(k)]; return within(c.x - player_->x, c.y - player_->y, 120); }));
    }
    want = std::min(want, crossingsNear_ + crossingsNear_ / 2);
  }
  if (busy < want && static_cast<int>(peds_.size()) < want * 2 && rng_.next() < dt * 4) addPed(Birth::Unseen);
  onRoad_.clear();
  for (const PedPtr& ptr : peds_) {
    Pedestrian& q = *ptr;
    const double ahead = dm::atan2(q.c * q.dir, -q.s * q.dir);
    if (q.stage != PedStage::Cross && dodge(q, dt)) {
      if (q.stage == PedStage::Kerb) q.held = 2.5;
      continue;
    }
    if (q.stage == PedStage::Kerb && q.held > 0 && (q.held -= dt) <= 0) {  // stepped aside a moment ago: walk back to the kerb
      q.held = 0;
      q.stage = PedStage::Arrive;
      q.leg = 0;
      q.path.assign(1, {q.at.x - q.s * q.u + q.c * q.offset, q.at.y + q.c * q.u + q.s * q.offset});
      if (q.crossing >= 0) { auto& v = crossingPeds_[uz(q.crossing)]; v.erase(std::remove(v.begin(), v.end(), &q), v.end()); }
    }
    if (q.stage == PedStage::Arrive) {
      if (amble(q, dt)) {
        q.stage = PedStage::Kerb;
        const double dx = q.x - q.at.x, dy = q.y - q.at.y;
        q.u = dy * q.c - dx * q.s;
        q.home = q.shift = q.offset = dx * q.c + dy * q.s;
        if (q.crossing >= 0) crossingPeds_[uz(q.crossing)].push_back(&q);
      }
    }
    if (q.stage == PedStage::Kerb) {
      const double e = dm::wrap(ahead - q.h), h = q.h;
      q.h = dm::wrap(q.h + dm::clamp(e, -3 * dt, 3 * dt));
      q.state = PedState::Wait;
      q.speed = 0;
      q.waitFor -= dt;
      if (q.waitFor <= 0) q.waited += dt;
      if (q.waitFor <= 0 && dm::abs(e) < 0.4 && q.held <= 0 && (q.look -= dt) <= 0) {
        q.look = 0.1;
        bool go = true;
        LightState l;
        const double time = dm::abs(q.to - q.u) / q.pace;
        if (q.at.signalled && city_.roadLight(q.at, t_, l)) go = l.colour == Light::Red && l.left > dm::mx(time * 0.75, time - 3);
        if (q.jay) {  // a bold one: waits until the learner is near, but never too near to stop
          const Player& P = *player_;
          const double d = dm::hypot(q.at.x - P.x, q.at.y - P.y) - 2, v = dm::mx(0, P.v);
          if (d < v * 1.3 + v * v / 8 + 6 || q.waited > 9) { leaveKerb(q); q.h = h; go = false; }
          else if (d > v * 2.2 + v * v / 5 + 12) go = false;
        }
        if (go && !city_.whole() && !q.at.signalled && !q.jay && (q.letsGo = !peopleMayGo(q))) go = false;
        if (go && mayStart(q)) { q.stage = PedStage::Cross; q.look = 0; q.h = h; }  // one turn a step
        else if (q.waited > (q.at.signalled ? 80 : 40)) { leaveKerb(q); q.h = h; }   // not here, then
      }
    }
    if (q.stage == PedStage::Cross) {
      const int hold = mustHold(q);
      if (hold == 2) {
        q.held += dt;
        if (q.held > 1 && dm::abs(q.shift - q.offset) < 0.01 && (q.look -= dt) <= 0) {  // it does not move: walk round it
          q.shift = wayRound(q);
          q.look = 0.5;
          if (q.held > 8 && q.crossing >= 0 && dm::abs(q.shift - q.offset) < 0.01) {  // no way through at all: back to where they came from
            const Ends& E = ends_[uz(q.crossing)];
            q.dir = -q.dir;
            q.to = q.dir > 0 ? E.hi : E.lo;
            q.held = 0;
          }
        }
      } else if (hold == 0) {
        q.held = 0;
      }
      q.clear = hold ? 0 : q.clear + dt;
      if (q.clear > 2.5) q.shift = q.home;
      double along = hold == 1 ? 0 : dm::clamp(q.shift - q.offset, -q.pace * dt, q.pace * dt);
      if (along != 0 && fullBeside(q, dm::sign(along))) { along = 0; q.shift = q.offset; }  // straight on, then
      const double x = q.x, y = q.y, n = q.u + q.dir * q.pace * (along != 0 ? 0.6 : 1) * dt;
      bool over = false;
      q.offset += along;
      if (!hold) { over = (q.to - n) * q.dir <= 0; q.u = over ? q.to : n; }
      q.x = q.at.x - q.s * q.u + q.c * q.offset;
      q.y = q.at.y + q.c * q.u + q.s * q.offset;
      const double dx = q.x - x, dy = q.y - y, way = dm::hypot(dx, dy);
      const bool moving = way > 1e-4;
      const double e = dm::wrap((moving ? dm::atan2(dy, dx) : ahead) - q.h);
      q.h = dm::wrap(q.h + dm::clamp(e, -3 * dt, 3 * dt));
      q.speed = way / dt;
      q.state = moving ? PedState::Walk : PedState::Wait;
      if (over) leaveKerb(q);
      else onRoad_.push_back(&q);
    } else if (q.stage == PedStage::Leave) {
      if (q.state != PedState::Done && amble(q, dt)) {  // the path ends: further along, or back again
        q.path.clear();
        q.leg = 0;
        stroll(q.x, q.y, q.h, 20, q.path);
        if (q.path.empty()) stroll(q.x, q.y, q.h + dm::kPi, 20, q.path);
        if (q.path.empty()) { q.state = PedState::Done; q.speed = 0; }
      }
    }
  }
  peds_.erase(std::remove_if(peds_.begin(), peds_.end(), [&](const PedPtr& q) {
    bool gone = dm::hypot(q->x - player_->x, q->y - player_->y) > 170;
    if (!gone && q->stage == PedStage::Leave && (q->look -= dt) <= 0) {  // out of sight twice running, so not just half behind a corner
      q->look = 0.6;
      if (inSight(q->x, q->y)) q->held = 0;
      else gone = ++q->held > 1;
    }
    if (!gone) return false;
    if (q->crossing >= 0) { auto& v = crossingPeds_[uz(q->crossing)]; v.erase(std::remove(v.begin(), v.end(), q.get()), v.end()); }
    onRoad_.erase(std::remove(onRoad_.begin(), onRoad_.end(), q.get()), onRoad_.end());
    return true;
  }), peds_.end());
}

bool Sim::pedClose() const {
  return std::any_of(onRoad_.begin(), onRoad_.end(), [&](const Pedestrian* q) { return within(q->x - player_->x, q->y - player_->y, 9); });
}

// Somebody who is about to cross in front of the learner, away from any zebra: a person already walking beside the route,
// or else one who comes out of a house or round a corner. Whether they really step out is decided at the kerb (see walk).
bool Sim::jaywalk() {
  const Player& P = *player_;
  const double lo = P.v * P.v / 5 + P.v * 2.2 + 12;
  const auto aim = [&](Pedestrian& q, const Edge& e, double s, double x, double y) {  // is this a place to cross, and where would it end?
    if (s < 4 || s > e.len - 4 || std::any_of(e.crossings.begin(), e.crossings.end(), [&](const auto& c) { return dm::abs(c.s - s) < 12; })) return false;
    const Pose m = e.at(s);
    const Crossing at = {m.x, m.y, m.h, e.width, false};
    const double c = dm::cos(m.h), sn = dm::sin(m.h), u = (y - m.y) * c - (x - m.x) * sn, to = kerb(at, c, sn, -dm::sign(u), 6);
    if (dm::abs(u) < e.width / 2 || to == 0) return false;
    q.crossing = -1;
    q.at = at;
    q.c = c;
    q.s = sn;
    q.u = u;
    q.to = to;
    q.dir = dm::sign(to - u);
    q.side = u > 0 ? 1 : -1;
    q.jay = true;
    q.waitFor = 0.2;
    q.waited = q.look = 0;
    return true;
  };
  PedPtr who;
  for (const PedPtr& q : peds_) {
    if (who) break;
    if (q->jay || (q->stage != PedStage::Leave && q->stage != PedStage::Arrive) || q->state != PedState::Walk) continue;
    pathAhead(lo + 30, [&](const Edge& e, double b) {
      if (who) return;
      const Projection j = e.project(q->x, q->y);
      if (b + j.s < lo || b + j.s > lo + 30 || j.d < e.width / 2 || j.d > e.width / 2 + 4) return;
      if (!aim(*q, e, j.s, q->x, q->y)) return;
      who = q;
      q->stage = PedStage::Kerb;
      q->path.clear();
      q->leg = 0;
      q->held = 0;
      q->home = q->shift = q->offset = (q->x - q->at.x) * q->c + (q->y - q->at.y) * q->s;
    });
  }
  if (!who) {
    const double pace = 1.35, more = P.v * 4;  // they need a few seconds to the kerb
    for (double d = lo + more; d < lo + more + 40 && !who; d += 3) {
      const RoutePoint r = playerPath(d);
      if (!r.e) break;
      for (int side = 1; side > -2 && !who; side -= 2) {
        const Pose k = r.e->at(r.s, side * (r.e->width / 2 + 1));
        if (!pavement(k.x, k.y, 0.5)) continue;
        for (double out = 2; out < 9; out += 0.5) {  // out of the first door, or already there but hidden
          const Pose p = r.e->at(r.s, side * (r.e->width / 2 + out));
          const bool door = city_.insideBuilding(p.x, p.y);
          if (!door && (city_.offRoad(p.x, p.y) < 0.5 || inSight(p.x, p.y))) { if (city_.offRoad(p.x, p.y) < 0.5) break; continue; }
          const Pose z = door ? r.e->at(r.s, side * (r.e->width / 2 + out + 0.4)) : p;
          if (door && !city_.insideBuilding(z.x, z.y)) break;
          auto q = std::make_shared<Pedestrian>();
          if (!aim(*q, *r.e, r.s, k.x, k.y)) break;
          q->id = nextId_++;
          q->pace = pace;
          q->colour = rng_.next();
          q->x = z.x;
          q->y = z.y;
          q->h = dm::atan2(k.y - z.y, k.x - z.x);
          q->state = PedState::Walk;
          q->speed = pace;
          q->path.push_back({k.x, k.y});
          who = q;
          peds_.push_back(std::move(q));
          break;
        }
      }
    }
  }
  if (!who) return false;
  who->turn = rng_.next() < 0.5 ? 0 : 1;
  Staged s;
  s.code = Code::Jay;
  s.at = {who->at.x, who->at.y};
  s.t = t_;
  s.person = who;
  staged_.push_back(std::move(s));
  return true;
}

// --- the director -------------------------------------------------------------------------

Sim::RoutePoint Sim::playerPath(double d) const {  // the point d metres ahead along the learner's route
  const Player& P = *player_;
  const Edge* e = P.edge;
  double s = P.s + d;
  std::size_t i = uz(ri_);
  while (s > e->len) {
    s -= e->len;
    const Edge* n = nullptr;
    if (route_ && i + 1 < route_->size()) n = (*route_)[++i];
    else if (!e->next.empty()) n = e->next[0];
    if (!n) return {};
    e = n;
  }
  return {e, s};
}

bool Sim::personNear(double x, double y, double r) const {  // somebody on the road
  return std::any_of(onRoad_.begin(), onRoad_.end(), [&](const Pedestrian* q) { return within(q->x - x, q->y - y, r); });
}

bool Sim::isFree(double x, double y, double r) const {
  for (const ActorPtr& c : cars_)
    if (within(c->x - x, c->y - y, r + c->length / 2)) return false;
  if (personNear(x, y, dm::mn(r, 9) + 12)) return false;
  return dm::hypot(player_->x - x, player_->y - y) > r;
}

void Sim::direct(double dt) {
  nextEvent_ -= dt;
  if (nextEvent_ > 0 || done_) return;
  const Level& L = *cfg_;
  Code k = L.events[static_cast<std::size_t>(dm::floor(rng_.next() * static_cast<double>(L.events.size())))];
  const auto rest = [&] { return L.every * (0.7 + rng_.next() * 0.7); };
  // cut-ins are the thing most worth practising, so they get an extra chance and are retried for a while
  if (std::find(L.events.begin(), L.events.end(), Code::Cutin) != L.events.end() && (wantCut_ || rng_.next() < 0.3)) {
    wantCut_ = !fire(Code::Cutin);
    if (!wantCut_) {
      lastEvent_ = Code::Cutin;
      nextEvent_ = rest();
    } else if ((cutTry_ += dt) > 9) {
      cutTry_ = 0;
      wantCut_ = false;
      nextEvent_ = 1;
    }
    return;
  }
  if (k == lastEvent_ && L.events.size() > 2) return;
  if (k == Code::Siren && t_ - sirenT_ < 100) return;
  if (fire(k)) {
    lastEvent_ = k;
    if (k == Code::Siren) sirenT_ = t_;
    nextEvent_ = rest();
  } else {
    nextEvent_ = 1.5;
  }
}

bool Sim::fire(Code k) {
  const Player& P = *player_;
  const Edge& e = *P.edge;
  const double lat = P.lat;
  if ((k == Code::Cutin || k == Code::Filter || k == Code::Tail) && (P.offRoad > 0 || dm::cos(P.h - e.at(P.s).h) < 0.7)) return false;  // these follow the learner, but not over the pavement
  const auto stage = [&](const ActorPtr& c) { Staged s; s.code = k; s.car = c; s.t = t_; staged_.push_back(std::move(s)); };

  if (k == Code::Cutin && (e.lanes < 2 || rng_.next() < 0.3)) {  // a parked car pulls out without looking
    if (P.v < 4) return false;
    const double lo = drivers_ ? Drivers::pullOut(P.v) : P.v * 2.3 + 6;
    const auto z = std::find_if(parked_.begin(), parked_.end(), [&](const ActorPtr& c) {
      const Projection j = e.project(c->x, c->y);
      return !c->isStatic && j.d < e.width / 2 && c->side > 0 && j.s - P.s > lo && j.s - P.s < lo + 9 && j.s < e.len - 14;
    });
    if (z == parked_.end()) return false;
    const ActorPtr from = *z;
    const Projection j = e.project(from->x, from->y);
    if (personNear(from->x, from->y, 13) || std::any_of(cars_.begin(), cars_.end(), [&](const ActorPtr& c) { return c->edge == &e && c->s > P.s && c->s < j.s + 8; })) return false;
    if (!city_.whole()) pulledOut_.push_back(static_cast<int64_t>(from->edge->index) * 100000 + static_cast<int64_t>(from->s * 10) * from->side);
    parked_.erase(z);
    for (auto& cell : parkedGrid_.cells()) cell.erase(std::remove(cell.begin(), cell.end(), from), cell.end());
    const ActorPtr c = add(Kind::Car, &e, j.s, 0);
    c->v = 0.6; c->speedSet = 5.5; c->aggression = 0.9; c->follow = route_; c->colour = from->colour;
    c->off = j.lat;
    c->x = from->x; c->y = from->y;
    c->lateralRate = 2.2;
    c->indicatorSet = true;  // and never signals
    cutT_ = t_;
    emit(EventKind::Other, Code::Cutin);
    stage(c);
    staged_.back().on = true;
    staged_.back().onT = t_;
    return true;
  }
  if (k == Code::Cutin) {  // a car overtakes in the next lane, then moves across
    if (e.lanes < 2 || P.v < 3.5 || e.len - P.s < 30) return false;
    const int mine = lane(), l = mine > 0 ? mine - 1 : mine + 1;
    const double s = P.s - 9;
    if (s < 1) return false;
    const Pose q = e.at(s, e.laneOff(l));
    if (!isFree(q.x, q.y, 3)) return false;
    const Kind kind = rng_.next() < 0.3 ? Kind::Taxi : Kind::Car;
    const ActorPtr c = add(kind, &e, s, l);
    c->v = P.v + 3.5; c->speedSet = P.v + 4.5; c->aggression = 0.95; c->cutLane = mine; c->follow = route_;
    c->h = P.h;
    stage(c);
    return true;
  }
  if (k == Code::Filter) {  // a scooter comes past between the lanes
    if (P.v > 13) return false;
    const double back = P.s - 16;
    if (back < 1) return false;
    const int sd = rng_.next() < 0.6 ? 1 : -1;
    const Pose q = e.at(back, lat + sd * 1.75);
    if (!isFree(q.x, q.y, 1.5)) return false;
    const ActorPtr c = add(Kind::Scooter, &e, back, lane());
    c->v = dm::mx(6, P.v + 4); c->speedSet = dm::mx(6.5, P.v + 5); c->aggression = 0.9; c->follow = route_;
    if (land_ && land_->habits.filterSpeed > 0 && P.v < 1.5) { c->v = dm::mn(c->v, land_->habits.filterSpeed); c->speedSet = land_->habits.filterSpeed; }
    c->bias = lat + sd * 1.75 - e.laneOff(c->lane);
    c->off = lat + sd * 1.75;
    stage(c);
    return true;
  }
  if (k == Code::Tail) {
    const double s = P.s - 14;
    if (P.v < 5 || s < 1) return false;
    const Pose q = e.at(s, lat);
    if (!isFree(q.x, q.y, 3)) return false;
    const ActorPtr c = add(Kind::Car, &e, s, lane());
    c->v = P.v + 1; c->aggression = 1; c->headway = 0.32; c->limitFactor = 1.5; c->follow = route_;
    stage(c);
    return true;
  }
  if (k == Code::Honk) {  // slow to move off on green
    if (!(waitGreen_ > 0.9 && waitGreen_ < 6)) return false;
    honkT_ = t_;
    honk_ = {P.x - dm::cos(P.h) * 7, P.y - dm::sin(P.h) * 7};
    emit(EventKind::Other, Code::Honk);
    return true;
  }
  if (k == Code::Parked || k == Code::Door) {
    const double d = dm::mx(38, P.v * 5) + rng_.next() * 25;
    const RoutePoint q = playerPath(d);
    if (!q.e || q.e->len < 26 || q.s < 9 || q.e->len - q.s < 12) return false;
    if (!city_.whole() && k != Code::Door && (q.s < 24 || q.e->len - q.s < 30)) return false;  // not where people are still turning in
    const Way& w = *q.e->way;
    if (k == Code::Door) {
      const auto z = std::find_if(parked_.begin(), parked_.end(), [&](const ActorPtr& c) {
        const Projection g = q.e->project(c->x, c->y);
        return !c->isStatic && g.d < q.e->width / 2 && dm::abs(g.s - q.s) < 12 && g.lat > 0;
      });
      if (z == parked_.end()) return false;
      (*z)->doorOpenedAt = t_;
      stage(*z);
      return true;
    }
    if (w.square || q.e->width - 2.3 * ((w.parkRight != 0) + (q.e->oneWay && w.parkLeft)) < 6.2 ||
        std::any_of(q.e->crossings.begin(), q.e->crossings.end(), [&](const auto& c) { return dm::abs(c.s - q.s) < 9; }) ||
        std::any_of(q.e->signals.begin(), q.e->signals.end(), [&](const auto& g) { return dm::abs(g.s - q.s) < 14; }))
      return false;
    const Pose p = q.e->at(q.s, q.e->laneOff(0) + (w.parkRight ? 0.25 : 0.55));
    if (!city_.whole() && q.e->laneOff(0) + (w.parkRight ? 0.25 : 0.55) - 1 + q.e->width / 2 - (q.e->oneWay && w.parkLeft ? 2.3 : 0) < 2.6) return false;  // nobody could get past: the street would be shut, not awkward
    if (!isFree(p.x, p.y, 7)) return false;
    if (keen_ && std::any_of(win_.trams.begin(), win_.trams.end(), [&](const int n) { return city_.tramEdges()[uz(n)].project(p.x, p.y).d < 2.6; })) return false;  // not on the rails: no tram gets round it
    auto v = std::make_shared<Actor>();
    v->id = nextId_++;
    v->kind = Kind::Van;
    v->length = 5.4; v->width = 2;
    v->x = p.x; v->y = p.y; v->h = p.h;
    if (!city_.whole()) v->z = q.e->zAt(q.s);  // on a slope or a bridge too
    v->hazard = true;
    v->colour = rng_.next();
    v->isStatic = true;
    v->bornAt = t_;
    statics_.push_back(v);
    stage(v);
    return true;
  }
  if (k == Code::Jay) return P.v >= 3 && jaywalk();
  if (k == Code::Runner) {  // somebody on the cross street ignores the red
    for (const ActorPtr& c : cars_)
      if (!c->runsRed && c->red < 14 && c->red > 3 && within(c->x - P.x, c->y - P.y, 55) && c->kind != Kind::Tram && dm::abs(dm::sin(c->h - P.h)) > 0.6) {
        c->runsRed = true;
        c->speedSet = 9;
        stage(c);
        return true;
      }
    return false;
  }
  if (k == Code::Siren) {
    const double s = P.s - 45;
    const Edge* E = &e;
    double S = s;
    if (S < 1) {
      E = nullptr;
      for (const Edge* q : city_.into(e.from))
        if (q->len > 20 && dm::abs(dm::wrap(q->endHeading() - e.hd[0])) < 0.8) { E = q; break; }
      if (!E) return false;
      S = dm::mx(2, E->len + s);
    }
    const Pose q = E->at(S, E->laneOff(E->lanes - 1));
    if (!isFree(q.x, q.y, 4)) return false;
    const ActorPtr c = add(Kind::Siren, E, S, E->lanes - 1);
    c->v = 9; c->aggression = 1; c->headway = 0.7;
    stage(c);
    return true;
  }
  return false;
}

void Sim::events() {
  const Player& P = *player_;
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);
  for (Staged& ev : staged_) {
    const double dx = (ev.car ? ev.car->x : ev.at.x) - P.x, dy = (ev.car ? ev.car->y : ev.at.y) - P.y, f = dx * pc + dy * ps;
    if (t_ - ev.t > 30) ev.end = true;
    const auto announce = [&](Code c) { ev.on = true; ev.onT = t_; emit(EventKind::Other, c); };
    switch (ev.code) {
      case Code::Cutin: {
        Actor& c = *ev.car;
        if (!ev.on && f > 7.5 && (!drivers_ || drivers_->mayCut(*this, c, f, t_ - ev.t))) {
          c.lane = c.cutLane;
          c.lateralRate = 2.4;
          c.speedSet = dm::mx(3, P.v * 0.92);
          cutT_ = t_;
          announce(Code::Cutin);
        }
        if (ev.on && t_ - ev.onT > 5) {
          c.speedSet = 0;
          c.headway = 1.2;
          ev.end = true;
          if (f > dm::mx(7, P.v * 1.1) && t_ - hornT_ > 5) emit(EventKind::Good, Code::Gap);
        }
        break;
      }
      case Code::Filter:
        if (f > -3 && !ev.on) announce(Code::Filter);
        if (keen_ && f > 6) ev.car->bias = 0;  // past: back into its lane, not beside it round the next corner
        if (f > 16) { ev.car->speedSet = 0; ev.car->bias = 0; ev.end = true; }
        break;
      case Code::Tail:
        if (!ev.on && f > -11 && P.v > 3) announce(Code::Tail);
        if (ev.on && t_ - ev.onT > 9) { ev.car->headway = 1.3; ev.car->limitFactor = 1; ev.end = true; }
        break;
      case Code::Parked:
        if (!ev.on && f < 55 && f > 0) announce(Code::Parked);
        break;
      case Code::Jay:
        if (!ev.on && within(dx, dy, 40) && ev.person->stage == PedStage::Cross) { danger_ = t_; announce(Code::Jay); }
        if (ev.person->stage == PedStage::Leave) ev.end = true;
        break;
      case Code::Door:
        if (!ev.on && within(dx, dy, 32)) { danger_ = t_; announce(Code::Door); }
        break;
      case Code::Runner:
        if (!ev.on && within(dx, dy, 32) && ev.car->v > 3) { danger_ = t_; announce(Code::Runner); }
        if (t_ - ev.t > 8) { ev.car->runsRed = false; ev.car->speedSet = 0; ev.end = true; }
        break;
      case Code::Siren:
        if (!ev.on && f < 0 && f > -45) announce(Code::Siren);
        break;
      default: break;
    }
  }
  staged_.erase(std::remove_if(staged_.begin(), staged_.end(), [](const Staged& s) { return s.end; }), staged_.end());
  statics_.erase(std::remove_if(statics_.begin(), statics_.end(), [&](const ActorPtr& s) { return !(t_ - s->bornAt < 70 || within(s->x - P.x, s->y - P.y, 60)); }), statics_.end());
  for (const ActorPtr& c : parked_)
    if (c->doorOpenedAt != 0 && t_ - c->doorOpenedAt > 9) c->doorOpenedAt = 0;
}

}  // namespace citydrive
