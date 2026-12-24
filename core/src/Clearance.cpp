// Mirror distance. See Clearance.h.
#include "citydrive/Clearance.h"

#include <algorithm>
#include <cstdio>
#include <cstring>

CITYDRIVE_FP_STRICT

namespace citydrive {

namespace {
constexpr double kReach = 4;          // metres: farther than this nothing counts as beside the car
constexpr double kSpeakFrom = 10;     // km/h: slower than this a small gap is good driving
constexpr double kPause = 15, kPauseSame = 45;  // seconds between two tips, and between two of the same kind on the same side
constexpr double kPiece = 200;

std::size_t at(int side) { return side > 0 ? 1 : 0; }

// Keeps the part of a convex shape between tail and nose. p: along and across, right positive.
struct Local { double f, l; };
int clip(const Local* in, int n, double limit, double sign, Local* out) {
  int m = 0;
  for (int i = 0; i < n; ++i) {
    const Local &a = in[i], &b = in[(i + 1) % n];
    const double da = limit - sign * a.f, db = limit - sign * b.f;
    if (da >= 0) out[m++] = a;
    if ((da > 0 && db < 0) || (da < 0 && db > 0)) { const double u = da / (da - db); out[m++] = {a.f + (b.f - a.f) * u, a.l + (b.l - a.l) * u}; }
  }
  return m;
}
double gapToShape(const CarShape& car, const Local* p, int n, int& side) {
  Local a[8], b[10];
  side = 0;
  int m = clip(p, n, car.front, 1, a);
  if (m) m = clip(a, m, car.back, -1, b);
  if (!m) return 1e9;
  double lo = 1e9, hi = -1e9;
  for (int i = 0; i < m; ++i) { lo = dm::mn(lo, b[i].l); hi = dm::mx(hi, b[i].l); }
  side = lo + hi >= 0 ? 1 : -1;
  return (side > 0 ? lo : -hi) - car.mirrorHalf;
}
Local local(const Pose& me, double c, double s, double x, double y) { const double dx = x - me.x, dy = y - me.y; return {dx * c + dy * s, dx * s - dy * c}; }

double boxGap(const CarShape& car, const Pose& me, double c, double s, const Box& q, int& side) {
  const Local m = local(me, c, s, q.at.x, q.at.y);
  const double r = (q.length + q.width) / 2;
  side = 0;
  if (m.f - r > car.front || m.f + r < -car.back) return 1e9;
  // Its axes seen from the car: turned by the difference of the headings.
  const double qc = dm::cos(q.at.h), qs = dm::sin(q.at.h), uf = qc * c + qs * s, ul = qc * s - qs * c;
  const double a = q.length / 2, b = q.width / 2;
  const Local p[4] = {{m.f + a * uf - b * ul, m.l + a * ul + b * uf}, {m.f - a * uf - b * ul, m.l - a * ul + b * uf},
                      {m.f - a * uf + b * ul, m.l - a * ul - b * uf}, {m.f + a * uf + b * ul, m.l + a * ul - b * uf}};
  return gapToShape(car, p, 4, side);
}
double lineGap(const CarShape& car, const Pose& me, double c, double s, Vec2 a, Vec2 b, int& side) {
  const Local p[2] = {local(me, c, s, a.x, a.y), local(me, c, s, b.x, b.y)};
  side = 0;
  if (dm::mn(p[0].f, p[1].f) > car.front || dm::mx(p[0].f, p[1].f) < -car.back) return 1e9;
  return gapToShape(car, p, 2, side);
}
double roundGap(const CarShape& car, const Pose& me, double c, double s, double x, double y, double r, int& side) {
  const Local m = local(me, c, s, x, y);
  const double past = dm::mx(0, dm::mx(m.f - car.front, -car.back - m.f));
  side = 0;
  if (past > r) return 1e9;
  side = m.l >= 0 ? 1 : -1;
  return dm::abs(m.l) - dm::sqrt(r * r - past * past) - car.mirrorHalf;
}

// Mirrors of the others, as their models are drawn: where they sit along the car and how wide it is there.
struct Mirrors { double f, span; };
Mirrors mirrorsOf(Kind k) {
  switch (k) {
    case Kind::Van: case Kind::Siren: return {1.4, 2.3};
    case Kind::Bus: return {6.0, 2.82};
    case Kind::Car: case Kind::Taxi: case Kind::Parked: return {0.68, 2.0};
    default: return {0, 0};
  }
}

const char* thing(Beside b) {
  switch (b) {
    case Beside::Parked: return "the parked cars";
    case Beside::Standing: return "the standing van";
    case Beside::SameWay: return "the car beside you";
    case Beside::Oncoming: return "the oncoming car";
    case Beside::Cyclist: return "the cyclist";
    case Beside::Scooter: return "the scooter";
    case Beside::Tram: return "the tram";
    case Beside::Walker: case Beside::PersonOnRoad: return "the person on foot";
    case Beside::Post: return "the post";
    case Beside::Wall: return "the wall";
    case Beside::Kerb: return "the kerb";
    default: return "the car crossing";
  }
}
// Somebody who passes the learner chose the gap himself, and those who cross are the business of the other rules.
bool hisGap(const SideGap& s) {
  return s.his || s.kind == Beside::Crossing || (s.closing < 4 && (s.kind == Beside::SameWay || s.kind == Beside::Scooter || s.kind == Beside::Tram || s.kind == Beside::Cyclist));
}
int centimetres(double m) { return static_cast<int>(dm::round(dm::mx(0, m) * 20)) * 5; }
}  // namespace

const char* name(Beside b) {
  static const char* const names[] = {"none", "parked", "standing", "same way", "oncoming", "crossing", "cyclist", "scooter", "tram", "walker", "person on road", "post", "wall", "kerb"};
  return names[static_cast<int>(b)];
}

// Advice, not law. Every line grows with the speed: at 50 km/h a car that drifts by one degree moves 25 cm sideways in a second.
GapNeed gapNeed(Beside b, double kmh) {
  const double v = dm::mx(0, kmh);
  switch (b) {
    case Beside::Parked: case Beside::Standing: return {0.10 + 0.010 * v, 0.30 + 0.016 * v};  // a door, or a child between the cars: a metre at 45 km/h
    case Beside::SameWay: case Beside::Oncoming: return {0.10 + 0.006 * v, 0.30 + 0.012 * v};
    case Beside::Tram: return {0.15 + 0.006 * v, 0.35 + 0.012 * v};
    case Beside::Cyclist: return {0.80 + 0.010 * v, 1.50 + 0.005 * v};
    case Beside::Scooter: return {0.30 + 0.008 * v, 0.70 + 0.012 * v};
    case Beside::PersonOnRoad: return {0.40 + 0.012 * v, 1.00 + 0.012 * v};
    case Beside::Walker: return {0.10 + 0.007 * v, 0.30 + 0.014 * v};
    case Beside::Post: return {0.08 + 0.005 * v, 0.20 + 0.010 * v};
    case Beside::Wall: return {0.10 + 0.007 * v, 0.25 + 0.012 * v};
    case Beside::Kerb: return {0.05 + 0.003 * v, 0.15 + 0.008 * v};
    default: return {0, 0.3};
  }
}
double speedForGap(Beside b, double metres) {
  const double none = gapNeed(b, 0).least, per = (gapNeed(b, 100).least - none) / 100;
  return per > 0 ? dm::mx(0, (metres - none) / per) : 0;
}

double gapToBox(const CarShape& car, const Pose& me, const Box& box, int& side) { return boxGap(car, me, dm::cos(me.h), dm::sin(me.h), box, side); }
double gapToRound(const CarShape& car, const Pose& me, double x, double y, double radius, int& side) { return roundGap(car, me, dm::cos(me.h), dm::sin(me.h), x, y, radius, side); }
double gapToLine(const CarShape& car, const Pose& me, Vec2 a, Vec2 b, int& side) { return lineGap(car, me, dm::cos(me.h), dm::sin(me.h), a, b, side); }

double postRadius(uint8_t k) {
  // The order of streetgen::Thing in tools/citystream/street_things.h. Low or flat things are left out: a mirror passes over them.
  constexpr double r[] = {0.16, 0.24, 0.09, 0, 0, 0, 0.2, 0.2, 0, 0.35, 0.35, 0.35, 0.7, 0, 0.6, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.06, 0.8, 0.6, 0.2, 0.12, 0, 0, 0};
  return k < sizeof(r) / sizeof(r[0]) ? r[k] : 0;
}

Clearance::Clearance(const City& city, const Options& options) : city_(city), options_(options) {
  if (options_.country == Country::Unknown) {
    const std::string& n = city.name();
    options_.country = n == "bucuresti" ? Country::Romania : n == "milano" ? Country::Italy : n == "lisboa" ? Country::Portugal : Country::Unknown;
  }
  double x0 = 1e18, y0 = 1e18, x1 = -1e18, y1 = -1e18;
  for (const Building& b : city.buildings())
    for (const Vec2& p : b.outline) { x0 = dm::mn(x0, p.x); y0 = dm::mn(y0, p.y); x1 = dm::mx(x1, p.x); y1 = dm::mx(y1, p.y); }
  if (x0 < x1) {
    blocks_.reset(64, x0, y0, x1, y1);
    int n = 0;
    for (const Building& b : city.buildings()) {
      double ax = 1e18, ay = 1e18, bx = -1e18, by = -1e18;
      for (const Vec2& p : b.outline) { ax = dm::mn(ax, p.x); ay = dm::mn(ay, p.y); bx = dm::mx(bx, p.x); by = dm::mx(by, p.y); }
      for (int i = blocks_.index(ax); i <= blocks_.index(bx); ++i)
        for (int j = blocks_.index(ay); j <= blocks_.index(by); ++j)
          if (auto* c = blocks_.find(i, j)) c->push_back(n);
      ++n;
    }
  }
  restart();
}

void Clearance::setPosts(std::vector<RoadPost> posts) {
  posts_ = std::move(posts);
  gatheredT_ = -1e9;
}

void Clearance::restart() {
  tips_.clear();
  pieces_.clear();
  worst_.clear();
  passers_.clear();
  for (int i = 0; i < 2; ++i) {
    side_[i] = SideGap();
    least_[i] = now_[i] = Tight();
    held_[i] = 0;
    heldKind_[i] = Beside::None;
    for (double& t : lastT_[i]) t = -1e9;
  }
  saidT_ = -1e9;
  metres_ = 0;
  lawId_ = 0;
}

// Everything that stands still and lies within a few car lengths. Cars that drive off or park are noticed within a quarter of a second.
void Clearance::gather(const Sim& sim) {
  const Player& P = sim.player();
  constexpr double r = 16;
  const bool moved = !(dm::abs(P.x - gathered_.x) < 6 && dm::abs(P.y - gathered_.y) < 6);
  if (!moved && sim.time() - gatheredT_ < 0.25 && sim.time() >= gatheredT_) return;
  nearParked_.clear();
  for (const ActorPtr& o : sim.parked()) if (dm::abs(o->x - P.x) < r && dm::abs(o->y - P.y) < r) nearParked_.push_back(o);
  if (moved || gatheredT_ < -1e8) {
    gathered_ = {P.x, P.y};
    nearPosts_.clear();
    for (const RoadPost& q : posts_) if (dm::abs(q.x - P.x) < r && dm::abs(q.y - P.y) < r) nearPosts_.push_back(q);
    walls_.clear();
    for (int i = blocks_.index(P.x - r); i <= blocks_.index(P.x + r); ++i)
      for (int j = blocks_.index(P.y - r); j <= blocks_.index(P.y + r); ++j) {
        const auto* cell = city_.buildings().empty() ? nullptr : blocks_.find(i, j);
        if (!cell) continue;
        for (const int k : *cell) {
          const auto& p = city_.buildings()[static_cast<std::size_t>(k)].outline;
          for (std::size_t a = 0, b = p.size() - 1; a < p.size(); b = a++)
            if (dm::mn(p[a].x, p[b].x) < P.x + r && dm::mx(p[a].x, p[b].x) > P.x - r && dm::mn(p[a].y, p[b].y) < P.y + r && dm::mx(p[a].y, p[b].y) > P.y - r)
              walls_.push_back({p[b], p[a]});
        }
      }
  }
  gatheredT_ = sim.time();
}

void Clearance::take(double metres, int side, Beside kind, int id, double closing, double kmh, bool his) {
  if (!side || metres > kReach) return;
  SideGap& s = side_[at(side)];
  const GapNeed need = gapNeed(kind, dm::mx(kmh, kind == Beside::Oncoming ? closing / 2 : 0));
  // What matters is not the smallest gap but the one that is smallest for its kind.
  if (s.kind != Beside::None && metres - need.least >= s.metres - s.least) return;
  s.kind = kind; s.metres = metres; s.id = id; s.closing = closing; s.his = his; s.least = need.least; s.want = need.want;
  s.tone = metres < need.least ? Tone::Tight : metres < need.want ? Tone::Close : Tone::Good;
}

void Clearance::step(const Sim& sim) {
  if (!sim.ok()) return;
  const Player& P = sim.player();
  gather(sim);
  side_[0] = side_[1] = SideGap();
  const Pose me{P.x, P.y, P.h};
  const double c = dm::cos(P.h), s = dm::sin(P.h), kmh = dm::abs(P.v) * 3.6;
  const CarShape& car = options_.car;
  int side = 0;

  const auto vehicle = [&](const Actor& o, Beside kind, double closing) {
    double best[2] = {1e9, 1e9};
    const auto box = [&](const Box& q) { const double g = boxGap(car, me, c, s, q, side); if (side) best[at(side)] = dm::mn(best[at(side)], g); };
    if (o.length > 8 && !o.trail.empty()) {  // it bends
      Sim::body(o, body_);
      for (const Pose& q : body_) box({q, 2.6, o.width});
    } else {
      box({{o.x, o.y, o.h}, o.length, o.width});
    }
    if (const Mirrors m = mirrorsOf(o.kind); m.span > 0) box({{o.x + dm::cos(o.h) * m.f, o.y + dm::sin(o.h) * m.f, o.h}, 0.16, m.span});
    bool his = false;
    if (kind == Beside::SameWay || kind == Beside::Scooter || kind == Beside::Cyclist || kind == Beside::Tram) {
      if (dm::mn(best[0], best[1]) > kReach) return;
      Passer* p = nullptr;
      for (Passer& q : passers_) if (q.id == o.id) p = &q;
      if (!p) { passers_.push_back({o.id, 0, closing < 4}); p = &passers_.back(); }
      p->t = sim.time();
      his = p->his;
    }
    for (int i = 0; i < 2; ++i) take(best[i], i ? 1 : -1, kind, o.id, closing, kmh, his);
  };
  const auto far = [&](const Actor& o) { const double r = o.length + 6; return dm::abs(o.x - P.x) > r || dm::abs(o.y - P.y) > r || dm::abs(o.z - P.z) > 3; };

  std::erase_if(passers_, [&](const Passer& q) { return sim.time() - q.t > 1.5 || sim.time() < q.t; });
  for (const ActorPtr& o : nearParked_) if (!far(*o)) vehicle(*o, Beside::Parked, kmh);
  for (const ActorPtr& o : sim.obstacles()) if (!far(*o)) vehicle(*o, Beside::Standing, kmh);
  for (const ActorPtr& o : sim.cars()) {
    if (far(*o) || o->dead || o->goneAt != 0) continue;
    const double along = dm::cos(o->h - P.h), closing = (P.v - o->v * along) * 3.6;  // negative: it passes me
    const Beside kind = o->kind == Kind::Bike ? Beside::Cyclist : o->kind == Kind::Tram ? Beside::Tram : dm::abs(along) < 0.6 ? Beside::Crossing
                      : o->kind == Kind::Scooter ? Beside::Scooter : along > 0 ? Beside::SameWay : Beside::Oncoming;
    vehicle(*o, kind, closing);
  }
  for (const PedPtr& q : sim.pedestrians()) {
    if (dm::abs(q->x - P.x) > 8 || dm::abs(q->y - P.y) > 8) continue;
    const double g = roundGap(car, me, c, s, q->x, q->y, 0.25, side);
    take(g, side, q->stage == PedStage::Cross ? Beside::PersonOnRoad : Beside::Walker, q->id, kmh, kmh);
  }
  if (dm::abs(P.z) < 2) {  // on a bridge the houses are below
    for (const Line& w : walls_) { const double g = lineGap(car, me, c, s, w.a, w.b, side); take(g, side, Beside::Wall, 0, kmh, kmh); }
    for (const RoadPost& q : nearPosts_) { const double g = roundGap(car, me, c, s, q.x, q.y, q.radius, side); take(g, side, Beside::Post, 0, kmh, kmh); }
  }

  Moment m;
  m.t = sim.time(); m.x = P.x; m.y = P.y; m.heading = P.h; m.v = P.v; m.dt = kStep;
  m.turning = dm::abs(P.yaw) > 0.2 || P.indicator != 0;
  m.reverse = P.reverse;
  double room[2] = {0, 0};
  bool plain = false;  // where two roads meet the width jumps and the kerb is no straight line
  if (P.edge) {
    const Edge& e = *P.edge;
    const double lane = e.laneOff(sim.lane()), w = e.laneWidth / 2;
    const bool along = dm::abs(dm::wrap(e.at(P.s).h - P.h)) < 0.35;
    if (along) { room[0] = P.lat - car.half - (lane - w); room[1] = lane + w - P.lat - car.half; }
    m.turning |= !along;
    plain = P.s > 15 && e.len - P.s > 12;
    m.hasLine = along && !e.tight && (e.lanes > 1 || !e.oneWay);
    m.passingLine = room[0] < (kmh > 50 ? -car.half : 0);
  }
  for (int i = 0; i < 2; ++i) {
    // The kerb is measured from the body at both axles: tyres meet it, mirrors pass over it.
    SideGap& g = side_[i];
    const double l = (i ? 1 : -1) * car.half;
    double off = -1e9;
    for (const double f : {1.3, -1.32}) off = dm::mx(off, city_.offRoad(P.x + c * f + s * l, P.y + s * f - c * l, P.z));
    g.kerb = off > 1e8 ? 1e9 : -off;
    if (plain && !m.turning && !m.reverse && kmh > 30 && P.v > 0 && g.kerb > -0.5) {
      const GapNeed need = gapNeed(Beside::Kerb, kmh);
      if (g.kerb < need.least && (g.kind == Beside::None || g.metres > g.least)) take(g.kerb, i ? 1 : -1, Beside::Kerb, 0, kmh, kmh);
    }
    if ((g.kind == Beside::SameWay || g.kind == Beside::Scooter) && room[i] > 0.25) g.his = true;  // the car keeps to its lane; the other one has come over
    g.room = dm::mn(room[i], dm::mn(g.kerb - 0.1, g.kind == Beside::None ? 1e9 : g.metres - g.least));
  }
  judge(m, SideGap(side_[0]), SideGap(side_[1]));
}

void Clearance::judge(const Moment& m, const SideGap& left, const SideGap& right) {
  side_[0] = left;
  side_[1] = right;
  const double kmh = m.v * 3.6;
  metres_ += dm::abs(m.v) * m.dt;
  const bool driving = kmh > kSpeakFrom && !m.reverse;
  bool tight = false;
  for (int i = 0; i < 2; ++i) {
    const SideGap& s = side_[i];
    const int side = i ? 1 : -1;
    const bool now = driving && s.tone == Tone::Tight && !hisGap(s);
    tight |= now;
    note(m, s, side);
    if (!now || s.kind != heldKind_[i]) held_[i] = 0;
    heldKind_[i] = s.kind;
    if (now) {
      held_[i] += m.dt;
      const bool brief = s.kind == Beside::Oncoming || s.kind == Beside::Post || s.kind == Beside::Walker || s.kind == Beside::PersonOnRoad;
      if (held_[i] >= (brief ? 0.08 : 0.35)) say(m, s, side, false);
    }
    // The only rules in metres or lines there are: passing a cyclist.
    if (s.kind == Beside::Cyclist && s.id != lawId_ && driving && s.closing > 4 && options_.speak) {
      const bool metre = (options_.country == Country::Italy || options_.country == Country::Portugal) && s.metres < 1.5;
      const bool line = options_.country == Country::Romania && side > 0 && m.hasLine && !m.passingLine;
      // Italy asks for it "where the road allows": without room to the other side it stays advice.
      const bool may = options_.country != Country::Italy || side_[1 - i].room > 1.5 - s.metres || side_[1 - i].kind == Beside::None;
      if ((metre && may) || line) { say(m, s, side, true); lawId_ = s.id; }
    }
  }
  if (driving) {
    const std::size_t k = static_cast<std::size_t>(metres_ / kPiece);
    if (pieces_.size() <= k) pieces_.resize(k + 1);
    pieces_[k].seconds += m.dt;
    if (tight) pieces_[k].tight += m.dt;
  }
}

void Clearance::say(const Moment& m, const SideGap& s, int side, bool law) {
  double& same = lastT_[at(side)][static_cast<std::size_t>(s.kind)];
  if (!options_.speak || (!law && (m.t - saidT_ < kPause || m.t - same < kPauseSame))) return;
  same = saidT_ = m.t;
  Tip q;
  q.t = m.t; q.x = m.x; q.y = m.y; q.heading = m.heading; q.kmh = m.v * 3.6; q.closing = s.closing; q.metres = s.metres; q.least = s.least; q.side = side; q.kind = s.kind; q.law = law;
  const SideGap& other = side_[side > 0 ? 0 : 1];
  const int cm = centimetres(s.metres);
  char b[160];
  if (law && options_.country == Country::Romania) std::snprintf(b, sizeof b, "Pass a cyclist over the lane line, or wait behind: %d cm to the cyclist.", cm);
  else if (law) std::snprintf(b, sizeof b, "Leave a cyclist 1.5 m, or wait behind: %d cm to the cyclist.", cm);
  else if (s.kind == Beside::Cyclist) std::snprintf(b, sizeof b, "Wait behind or leave more room: %d cm to the cyclist.", cm);
  else if (other.tone == Tone::Tight) std::snprintf(b, sizeof b, "Slow down: %d cm on the left, %d cm on the right.", centimetres(side > 0 ? other.metres : s.metres), centimetres(side > 0 ? s.metres : other.metres));
  else {
    char gap[48];
    if (cm < 5) std::snprintf(gap, sizeof gap, "almost touching %s", thing(s.kind));
    else std::snprintf(gap, sizeof gap, "%d cm to %s", cm, thing(s.kind));
    if (other.room > dm::mx(0.15, 0.5 * (s.least - s.metres))) std::snprintf(b, sizeof b, "Slow down or move %s: %s.", side > 0 ? "left" : "right", gap);
    else std::snprintf(b, sizeof b, "Slow down: %s.", gap);
  }
  q.text = b;
  tips_.push_back(std::move(q));
}

// One entry for each thing passed: the moment at which it was tightest.
void Clearance::note(const Moment& m, const SideGap& s, int side) {
  const double kmh = dm::abs(m.v) * 3.6;
  Tight& n = now_[at(side)];
  const bool on = s.kind != Beside::None && s.kind != Beside::Kerb && !hisGap(s) && kmh > kSpeakFrom;
  if (n.any && (!on || s.kind != n.kind || s.id != n.id)) {
    const auto tighter = [](const Tight& a, const Tight& b) { return a.metres - a.least < b.metres - b.least; };
    if (n.metres < n.least) {
      worst_.insert(std::upper_bound(worst_.begin(), worst_.end(), n, tighter), n);
      if (worst_.size() > 10) worst_.pop_back();
    }
    n = Tight();
  }
  if (!on) return;
  const auto fill = [&](Tight& q) {
    q.any = true; q.metres = s.metres; q.least = s.least; q.kmh = kmh; q.t = m.t; q.x = m.x; q.y = m.y; q.heading = m.heading; q.side = side; q.id = s.id; q.kind = s.kind; q.closing = s.closing;
  };
  if (!n.any || s.metres - s.least < n.metres - n.least) fill(n);
  if (s.metres < least_[at(side)].metres) fill(least_[at(side)]);
}

ClearanceReport Clearance::report() const {
  ClearanceReport r;
  r.left = least_[0];
  r.right = least_[1];
  r.metres = metres_;
  for (const Piece& p : pieces_) { r.seconds += p.seconds; r.tightSeconds += p.tight; }
  if (metres_ > 1500) {  // halves of the time spent driving
    Piece half[2];
    double sum = 0;
    for (const Piece& p : pieces_) { Piece& h = half[sum < r.seconds / 2 ? 0 : 1]; h.seconds += p.seconds; h.tight += p.tight; sum += p.seconds; }
    r.firstHalf = half[0].seconds > 0 ? half[0].tight / half[0].seconds : 0;
    r.secondHalf = half[1].seconds > 0 ? half[1].tight / half[1].seconds : 0;
    const double step = dm::mx(0.01, 0.3 * dm::mx(r.firstHalf, r.secondHalf));
    r.trend = r.secondHalf < r.firstHalf - step ? 1 : r.secondHalf > r.firstHalf + step ? -1 : 0;
  }
  for (const Tip& t : tips_) ++(t.law ? r.law : r.advice);
  r.worst = worst_;
  return r;
}

std::string ClearanceReport::text() const {
  std::string out;
  char b[200];
  for (const Tight* q : {&left, &right}) {
    if (!q->any) continue;
    std::snprintf(b, sizeof b, "Smallest gap on the %s: %d cm to %s at %d km/h. ", q == &left ? "left" : "right", centimetres(q->metres), thing(q->kind), static_cast<int>(dm::round(q->kmh)));
    out += b;
  }
  if (seconds > 0) {
    std::snprintf(b, sizeof b, "Too tight for the speed %.1f %% of the time%s", tightShare() * 100, trend > 0 ? ", less towards the end." : trend < 0 ? ", more towards the end." : ".");
    out += b;
  }
  return out;
}

namespace {
constexpr Lesson kNarrow[] = {
    // One-way streets with parked cars as the map records them; the width between the kerbs is worked out, not measured.
    {"bucuresti", "bn1", "Between two rows",
     "Strada Constantin Mille, then Strada Ion Oteteleșanu: one lane, cars parked on both sides. Stay in the middle and let the speed fit the gap.", -123, -1236, 171, -107, -1185, 2},
    {"bucuresti", "bn2", "Cars on one side",
     "Strada Biserica Enei, then Strada Walter Mărăcineanu: parked cars on the left only. Watch the mirror on that side, not just the kerb.", 304, -1166, 93, -230, -946, 2},
    {"bucuresti", "bn3", "Narrow, with a town limit of 50",
     "Strada Tudor Arghezi, parked cars on both sides. The limit is not a target: a metre to a parked door needs less speed or more room.", 469, -808, 298, 163, -1081, 3},
    {"milano", "mn1", "Tighter than it looks",
     "Via Verona, then Via Gaetana Agnesi: one lane between two rows of parked cars. Look far ahead, and slow down before you look at the mirrors.", 23, -180, 315, -90, -223, 2},
    {"milano", "mn2", "Cars on the left",
     "Via Orti, parked cars on the left, then on through the side streets to Via Quadronno.", -71, 389, 191, -984, 302, 2},
    {"milano", "mn3", "Two rows again, in traffic",
     "Via Gaetana Agnesi and Via Trebbia: parked cars on both sides, and somebody behind you. Your gap decides the speed, not the car behind.", -38, -327, 98, 145, -424, 4},
    {"", "", "", "", 0, 0, 0, 0, 0, 1},
};
constexpr int kNarrowCount = static_cast<int>(sizeof(kNarrow) / sizeof(kNarrow[0])) - 1;
}  // namespace

const Lesson* clearanceLessons(int& count) {
  count = kNarrowCount;
  return kNarrow;
}
const Lesson* findClearanceLesson(const char* id) {
  for (int i = 0; i < kNarrowCount; ++i)
    if (std::strcmp(kNarrow[i].id, id) == 0) return &kNarrow[i];
  return nullptr;
}

}  // namespace citydrive
