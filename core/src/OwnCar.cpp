// The learner's car with a real body (SimOptions::physics): between Vehicle and the city.
#include "SimShared.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

// Without a better source: flat road, the pavement 12 cm higher behind a kerb.
Ground Sim::under(double x, double y, const void* with) {
  const Sim& s = *static_cast<const Sim*>(with);
  Ground g = s.road_;
  if (s.sett_ && g.surface == Surface::Asphalt) g.surface = Surface::Setts;
  if (s.atKerb_ && s.city_.offRoad(x, y, s.player_->z) > 0.3) g.z += 0.12;
  return g;
}

void Sim::driveBody(double dt) {
  Player& P = *player_;
  Vehicle& B = *car_;
  P.wheel += dm::clamp(P.steer - P.wheel, -3.2 * dt, 3.2 * dt);
  if (P.throttle > 0.05) P.parked = false;
  // somebody else moved or stopped the car: a new place, a collision
  if (P.x != shownX_ || P.y != shownY_ || P.h != shownH_ || P.v != shownV_) B.place(P.x, P.y, P.h, P.v);

  Pedals p;
  p.steer = P.wheel * 0.6 / (1 + dm::sq(P.v / 10) * 0.9);
  p.throttle = P.throttle;
  p.brake = P.brake > 0.03 ? P.brake : 0;
  p.clutch = pedals_.clutch;
  p.gear = B.setup.manual && !auto_ ? pedals_.gear : P.reverse ? -1 : 1;
  p.handbrake = pedals_.handbrake || P.parked;
  p.start = pedals_.start;
  atKerb_ = false;
  const double c0 = dm::cos(P.h), s0 = dm::sin(P.h);
  for (int i = 0; i < 4 && !atKerb_; ++i) {
    const double f = i < 2 ? 2.2 : -2.2, l = i % 2 ? 1.1 : -1.1;
    atKerb_ = city_.offRoad(P.x + c0 * f - s0 * l, P.y + s0 * f + c0 * l, P.z) > 0;
  }
  const double v0 = P.v, ox = P.x, oy = P.y;
  const bool manual = B.setup.manual;
  if (auto_) B.setup.manual = false;  // the robot has no clutch foot
  B.step(dt, p, groundAt_ ? groundAt_ : &Sim::under, groundAt_ ? groundWith_ : this);
  B.setup.manual = manual;

  P.x = B.x(); P.y = B.y(); P.h = B.h;
  P.v = dm::abs(B.vx) < 0.004 ? 0 : B.vx;
  P.ax = (P.v - v0) / dt;
  P.yaw = -B.r;
  P.dist += dm::abs(P.v) * dt;
  shownX_ = P.x; shownY_ = P.y; shownH_ = P.h; shownV_ = P.v;
  const double way = P.v < 0 ? -1 : 1, c = dm::cos(P.h), s = dm::sin(P.h);
  if (city_.insideBuilding(P.x + c * 2 * way, P.y + s * 2 * way)) {
    P.x = ox; P.y = oy;
    if (dm::abs(P.v) > 1) { Event e; e.hit = Hit::Wall; crash_ = crashOf(P.v, Vehicle::kMass, 0); emit(EventKind::Law, Code::Crash, 9, &e); }
    P.v = 0;  // place() follows with the next step
  }
  P.offRoad = city_.offRoad(P.x, P.y, P.z);
  if (P.offRoad > kerbFrom()) emit(EventKind::Law, Code::Kerb, 12);
}

}  // namespace citydrive
