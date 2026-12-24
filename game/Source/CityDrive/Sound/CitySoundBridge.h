// Reads the drive (citydrive::Sim, only its public side) and tells the Director. No engine types; the core stays as it is.
#pragma once
#include <algorithm>
#include <cmath>
#include <unordered_map>

#include "CitySoundCore.h"
#include "citydrive/Sim.h"

namespace citysound {

// What the simulation does not know. The car physics may fill rpm, gear, load, slip, engine later; until then leave them.
struct Around { float rain = 0; bool night = false, paused = false, lampLeft = false, lampRight = false, engine = true; float window = 0; double rpm = -1, load = -1, slip = 0; int gear = 0; };

class DriveListener {
 public:
  State state;
  void update(const citydrive::Sim& sim, const Around& a, double dt, Director& d, Mixer& m) {
    using namespace citydrive;
    const citydrive::Player& P = sim.player();
    const City& city = sim.city();
    State& s = state;
    if (&sim != sim_ || sim.time() < t_) { sim_ = &sim; read_ = sim.log().size(); s = State(); near_.clear(); nearX_ = 1e18; edge_ = -1; heading_.clear(); offWas_ = P.offRoad > 0.35; double at; Vec2 w; honk_ = sim.honkedAt(at, w) ? at : -99; }
    t_ = sim.time();
    s.paused = a.paused; s.night = a.night; s.rain = a.rain; s.window = a.window; s.wipers = a.rain > 0.05f;
    s.x = P.x; s.y = P.y; s.h = P.h; s.v = P.v; s.ax = P.ax; s.yaw = P.yaw; s.throttle = P.throttle; s.brake = P.brake; s.reverse = P.reverse; s.horn = P.horn;
    s.engine = a.engine; s.rpm = a.rpm; s.gear = a.gear; s.load = a.load; s.slip = a.slip;
    s.handbrake = P.parked || (sim.done() && std::fabs(P.v) < 0.3);
    s.lampOn = a.lampLeft || a.lampRight;
    s.offRoad = P.offRoad;
    s.surface = Surface::Asphalt;
    if (P.edge && P.edge->way) { const std::string& n = P.edge->way->surface; s.surface = n == "sett" ? Surface::Sett : n == "concrete" ? Surface::Concrete : n == "unpaved" ? Surface::Unpaved : Surface::Asphalt; }
    s.busy = (sim.levelNumber() - 1) / 4.0;

    // what lies around changes slowly
    if (std::hypot(P.x - nearX_, P.y - nearY_) > 40) {
      nearX_ = P.x; nearY_ = P.y;
      City::Around r; if (city.whole()) city.everything(r); else city.around(P.x, P.y, 90, r);
      near_ = r.trams; cross_.clear();
      for (int i : r.crossings) if (city.crossings()[static_cast<std::size_t>(i)].signalled && i * 7919 % 3 == 0) cross_.push_back(i);  // a guess: one signal in three ticks. The map does not say which
    }
    s.rail = false;
    int best = -1; citydrive::Projection q;
    for (int i : near_) { const citydrive::Projection p = city.tramEdges()[static_cast<std::size_t>(i)].project(P.x, P.y); if (p.d < 4 && p.d < q.d && std::fabs(p.d - std::fabs(p.lat)) < 0.4) { q = p; best = i; } }
    if (best >= 0) { s.rail = best == edge_; s.railSide = q.lat; s.railAlong = std::fabs(std::cos(q.h - P.h)); }
    edge_ = best;
    s.crossing = false;
    double cd = 28 * 28;
    for (int i : cross_) { const Crossing& c = city.crossings()[static_cast<std::size_t>(i)]; const double e = (c.x - P.x) * (c.x - P.x) + (c.y - P.y) * (c.y - P.y); LightState l; if (e < cd && city.roadLight(c, sim.time(), l)) { cd = e; s.crossing = true; s.crossingX = c.x; s.crossingY = c.y; s.crossingGo = l.colour == Light::Red; } }

    s.others.clear();
    for (const ActorPtr& c : sim.cars()) {
      if (std::hypot(c->x - P.x, c->y - P.y) > 90 || std::fabs(c->z - P.z) > 8) continue;
      Other o; o.id = c->id; o.x = c->x; o.y = c->y; o.h = c->h; o.v = c->v; o.accel = c->acc; o.body = body(c->kind);
      if (c->kind == Kind::Tram) { auto [at, fresh] = heading_.try_emplace(c->id, c->h); if (!fresh && dt > 0 && std::fabs(c->v) > 0.5) o.turning = std::remainder(c->h - at->second, 6.283185307) / (std::fabs(c->v) * dt); at->second = c->h; }
      s.others.push_back(o);
    }
    s.people = 0;
    for (const PedPtr& p : sim.pedestrians()) if (std::hypot(p->x - P.x, p->y - P.y) < 25) ++s.people;

    // things that happened
    for (; read_ < sim.log().size(); ++read_) {
      const Event& e = sim.log()[read_];
      if (e.code == Code::Crash || e.code == Code::RearEnded) { if (e.hit == Hit::Wall || e.hit == Hit::Vehicle || e.code == Code::RearEnded) d.bump(std::max(std::fabs(vWas_), e.speedKmh / 3.6), m); }
      if (e.code == Code::Door) for (const ActorPtr& c : sim.parked()) if (c->doorOpenedAt > sim.time() - 0.5) d.door(s, c->x, c->y, m);
    }
    const bool off = P.offRoad > 0.35;
    if (off != offWas_ && std::fabs(P.v) > 0.3 && t_ - kerbAt_ > 0.4) { kerbAt_ = t_; d.kerb(off ? P.v : P.v * 0.5, m); }
    offWas_ = off;
    double at; Vec2 where;
    if (sim.honkedAt(at, where) && at > honk_) {
      honk_ = at; const Actor* who = nullptr; double w = 100;
      for (const ActorPtr& c : sim.cars()) { const double e = (c->x - where.x) * (c->x - where.x) + (c->y - where.y) * (c->y - where.y); if (e < w && c->kind != Kind::Tram && c->kind != Kind::Bike) { w = e; who = c.get(); } }
      d.honk(s, where.x, where.y, who ? body(who->kind) : Body::Car, m);
    }
    vWas_ = P.v;
    d.update(s, dt, m);
  }

 private:
  static Body body(citydrive::Kind k) { using citydrive::Kind; return k == Kind::Van ? Body::Van : k == Kind::Bus ? Body::Bus : k == Kind::Scooter ? Body::Scooter : k == Kind::Bike ? Body::Bike : k == Kind::Tram ? Body::Tram : k == Kind::Siren ? Body::Siren : Body::Car; }
  const citydrive::Sim* sim_ = nullptr;
  std::size_t read_ = 0;
  double t_ = 0, nearX_ = 1e18, nearY_ = 0, honk_ = -99, kerbAt_ = -99, vWas_ = 0;
  bool offWas_ = false;
  int edge_ = -1;
  std::vector<int> near_, cross_;
  std::unordered_map<int, double> heading_;
};

}  // namespace citysound
