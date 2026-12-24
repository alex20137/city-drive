// The car on a test ground, against textbook and published values. No city, no sound. Prints every value with its limits.
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>

#include "citydrive/Vehicle.h"
using namespace citydrive;

namespace {
int failed = 0;
void check(const char* what, double v, double lo, double hi, const char* unit) {
  const bool ok = v >= lo && v <= hi;
  if (!ok) ++failed;
  std::printf("%s %-52s %8.2f %-5s (%g to %g)\n", ok ? "ok  " : "FAIL", what, v, unit, lo, hi);
}
struct World { Ground base; double kerbX = 1e9, kerbZ = 0.12, holeX = 1e9, holeL = 0.6, holeZ = -0.08, edgeY = 1e9, slope = 0; bool split = false; };
Ground at(double x, double y, const void* w) {
  const World& W = *static_cast<const World*>(w);
  Ground g = W.base;
  g.z += W.slope * x;
  if (x > W.kerbX) g.z += W.kerbZ;
  if (y > W.edgeY) g.z += W.kerbZ;
  if (x > W.holeX && x < W.holeX + W.holeL && y > 0) g.z += W.holeZ;
  if (W.split && y > 0) g.surface = Surface::Ice;
  return g;
}
Ground road(Surface s, double wet = 0, double water = 0) { Ground g; g.surface = s; g.wet = wet; g.water = water; return g; }
double hz = 60;

struct Stop { double metres, yaw, side; bool locked; };
Stop brake(double kmh, const World& W, VehicleSetup s) {
  Vehicle c; c.setup = s; c.reset(0, 0, 0, kmh / 3.6);
  Pedals p; 
  for (int i = 0; i < hz * 0.5; ++i) { p.throttle = 0.1; c.step(1 / hz, p, at, &W); }
  c.vx = kmh / 3.6;
  const double x0 = c.x(); p.throttle = 0; p.brake = 1;
  bool locked = false;
  for (int i = 0; i < hz * 90 && c.vx > 0.02; ++i) { c.step(1 / hz, p, at, &W); if (c.vx > 5 && c.w[0].spin < 1) locked = true; }
  return {c.x() - x0, c.h * 180 / dm::kPi, c.y(), locked};
}
double sprint(double kmh, VehicleSetup s, Ground g, double limit = 60) {
  World W; W.base = g; Vehicle c; c.setup = s; c.reset(0, 0, 0);
  Pedals p; p.throttle = 1;
  double t = 0, change = -1; p.gear = 1;
  while (t < limit && c.vx < kmh / 3.6) {
    if (s.manual) {
      p.clutch = t < 0.4 ? 1 : t < 1.6 ? 0.62 - (t - 0.4) * 0.3 : 0;  // revs first, then the clutch
      if (p.gear < 5 && c.rpm() > 6200 && change < 0) { ++p.gear; change = 0.35; }
      p.throttle = change > 0 ? 0 : t < 0.4 ? 0.35 : 1; if (change > 0) p.clutch = 1;
      change -= 1 / hz;
    }
    c.step(1 / hz, p, at, &W); t += 1 / hz;
  }
  return t;
}
// Slowly tighter at a constant speed: the greatest sideways push, and how much more steering it takes than at walking pace.
void corner(double kmh, Ground g, double& most, double& under) {
  World W; W.base = g; Vehicle c; c.reset(0, 0, 0, kmh / 3.6);
  Pedals p; most = 0; under = 0; double a1 = 0, d1 = 0, a2 = 0, d2 = 0;
  for (int i = 0; i < hz * 25; ++i) {
    p.steer = -0.012 * i / hz; p.throttle = dm::clamp((kmh / 3.6 - c.vx) * 0.8 + 0.1, 0, 1);
    c.step(1 / hz, p, at, &W);
    const double g_ = c.ay / 9.81, d = -p.steer - c.r / dm::mx(c.vx, 1) * 2.55;
    most = dm::mx(most, g_);
    if (g_ > 0.1 && a1 == 0) { a1 = g_; d1 = d; }
    if (g_ > 0.4 && a2 == 0) { a2 = g_; d2 = d; }
  }
  if (a2 > 0) under = (d2 - d1) / (a2 - a1) * 180 / dm::kPi;
}
struct Kerb { double v, worst; int flat, bent; bool scraped; double heave; };
Kerb kerb(double kmh, World W, double angle = 0, double throttle = 0.12, double secs = 4) {
  Vehicle c; c.reset(0, 0, angle, kmh / 3.6);
  Pedals p; Kerb k{}; 
  for (int i = 0; i < hz * secs; ++i) { p.throttle = c.vx < kmh / 3.6 ? throttle : 0; c.step(1 / hz, p, at, &W); if (c.scraped) k.scraped = true; }
  k.v = c.vx * 3.6; k.heave = c.heave;
  for (const Wheel& w : c.w) { k.worst = dm::mx(k.worst, w.worst / 1000); k.flat += w.flat; k.bent += w.bent; }
  return k;
}
}  // namespace

int main(int argc, char** argv) {
  if (argc > 1) hz = std::strcmp(argv[1], "120") ? 60 : 120;
  const VehicleSetup S; VehicleSetup bare = S, winter = S, hand = S, worn = S; bare.abs = false; winter.tyres = Tyres::Winter; hand.manual = true; worn.tread = 1.6;
  World W;
  std::puts("-- braking, metres");
  const auto dist = [&](const char* n, double v, Ground g, VehicleSetup s, double lo, double hi) { World w; w.base = g; check(n, brake(v, w, s).metres, lo, hi, "m"); };
  dist("50 dry", 50, road(Surface::Asphalt), S, 8.5, 11);
  dist("100 dry", 100, road(Surface::Asphalt), S, 34, 41);
  dist("100 dry, no ABS, wheels locked", 100, road(Surface::Asphalt), bare, 41, 52);
  dist("50 wet", 50, road(Surface::Asphalt, 1), S, 11, 16);
  dist("100 wet", 100, road(Surface::Asphalt, 1), S, 45, 65);
  dist("100 wet, no ABS", 100, road(Surface::Asphalt, 1), bare, 60, 85);
  dist("50 snow, winter tyres", 50, road(Surface::Snow), winter, 24, 36);
  dist("50 snow, summer tyres", 50, road(Surface::Snow), S, 43, 65);
  dist("100 snow, winter tyres", 100, road(Surface::Snow), winter, 95, 145);
  dist("50 ice, winter tyres", 50, road(Surface::Ice), winter, 65, 130);
  dist("100 ice, winter tyres", 100, road(Surface::Ice), winter, 230, 500);
  dist("50 wet setts", 50, road(Surface::Setts, 1), S, 18, 28);
  { World w; w.split = true; const Stop a = brake(60, w, S); check("left wheels on ice, ABS: turned by", dm::abs(a.yaw), 0, 30, "deg"); }
  { World w; check("ABS keeps the front wheels turning (locked = 1)", brake(100, w, S).locked, 0, 0, ""); check("without ABS they lock", brake(100, w, bare).locked, 1, 1, ""); }
  std::puts("-- engine and gears");
  check("0-100 automatic", sprint(100, S, road(Surface::Asphalt)), 9, 13, "s");
  check("0-100 manual", sprint(100, hand, road(Surface::Asphalt)), 9, 13.5, "s");
  check("0-50 automatic", sprint(50, S, road(Surface::Asphalt)), 3, 5, "s");
  check("0-30 on ice, winter tyres", sprint(30, winter, road(Surface::Ice)), 8, 40, "s");
  { Vehicle c; c.reset(0, 0, 0); Pedals p; for (int i = 0; i < hz * 12; ++i) c.step(1 / hz, p, at, &W); check("automatic creeps at", c.vx * 3.6, 4, 9, "km/h"); }
  { Vehicle c; c.setup = hand; c.reset(0, 0, 0); Pedals p; p.clutch = 1; for (int i = 0; i < hz; ++i) c.step(1 / hz, p, at, &W);
    check("clutch down: idles at", c.rpm(), 700, 900, "rpm"); p.clutch = 0; for (int i = 0; i < hz * 2; ++i) c.step(1 / hz, p, at, &W); check("clutch dropped without throttle: stalls", c.stalled, 1, 1, "");
    p.clutch = 1; p.start = true; for (int i = 0; i < hz; ++i) c.step(1 / hz, p, at, &W); check("starts again", c.running, 1, 1, "");
    p.start = false; p.throttle = 0.25; for (int i = 0; i < hz * 4; ++i) { p.clutch = dm::mx(0, 0.75 - i / hz * 0.25); c.step(1 / hz, p, at, &W); } check("slow clutch with throttle: drives off", c.running && c.vx > 1, 1, 1, ""); }
  std::puts("-- hill of 18 %");
  { const double pull = -9.81 * 0.18 / dm::sqrt(1 + 0.18 * 0.18);
    Vehicle c; c.reset(0, 0, 0); Pedals p; p.pullX = pull; p.brake = 0.5; for (int i = 0; i < hz * 5; ++i) c.step(1 / hz, p, at, &W); check("held on the brake, moved", dm::abs(c.x()) * 100, 0, 8, "cm");
    const double x0 = c.x(); double back = 0; p.brake = 0; p.throttle = 0.7; for (int i = 0; i < hz * 5; ++i) { c.step(1 / hz, p, at, &W); back = dm::mx(back, x0 - c.x()); } check("automatic, pulls away; rolled back", back * 100, 0, 60, "cm"); check("  after 5 s", c.vx * 3.6, 12, 60, "km/h");
    c.setup = hand; c.reset(0, 0, 0); p = Pedals(); p.pullX = pull; p.handbrake = true; p.clutch = 1; for (int i = 0; i < hz * 3; ++i) c.step(1 / hz, p, at, &W); check("held on the handbrake, moved", dm::abs(c.x()) * 100, 0, 8, "cm");
    const double x1 = c.x(); back = 0; for (int i = 0; i < hz * 5; ++i) { const double t = i / hz; p.throttle = 0.6; p.clutch = dm::mx(0, 0.75 - t * 0.2); p.handbrake = t < 1.1; c.step(1 / hz, p, at, &W); back = dm::mx(back, x1 - c.x()); } check("manual with handbrake, rolled back", back * 100, 0, 10, "cm"); check("  running and moving", c.running && c.vx > 2, 1, 1, "");
    c.reset(0, 0, 0); p = Pedals(); p.pullX = pull; p.clutch = 1; for (int i = 0; i < hz * 2; ++i) c.step(1 / hz, p, at, &W); check("clutch down, no brake: rolls back", -c.vx * 3.6, 5, 14, "km/h"); }
  std::puts("-- corners");
  { double m, u; corner(50, road(Surface::Asphalt), m, u); check("dry, 50 km/h: most sideways", m, 0.78, 1.0, "g"); corner(80, road(Surface::Asphalt), m, u); check("dry, 80 km/h: most sideways", m, 0.78, 1.0, "g"); check("understeer gradient", u, 1, 5, "deg/g");
    corner(50, road(Surface::Asphalt, 1), m, u); check("wet, 50 km/h", m, 0.55, 0.82, "g"); corner(40, road(Surface::Snow), m, u); check("snow, summer tyres, 40 km/h", m, 0.1, 0.22, "g"); }
  std::puts("-- water");
  check("floats at, 5 mm, 6 mm tread", hydroplaningKmh(5, 6, 230), 75, 100, "km/h"); check("floats at, 5 mm, 1.6 mm tread", hydroplaningKmh(5, 1.6, 230), 65, 92, "km/h"); check("rule of Horne, 6.35 sqrt(kPa), for comparison", 6.35 * dm::sqrt(230), 90, 100, "km/h");
  dist("100 in 5 mm of water", 100, road(Surface::Asphalt, 1, 5), S, 65, 200); dist("50 in 5 mm of water", 50, road(Surface::Asphalt, 1, 5), S, 11, 18);
  std::puts("-- kerbs of 12 cm, potholes");
  { World k; k.kerbX = 4;
    Kerb a = kerb(5, k, 0, 0.35, 8); check("5 km/h straight up: blow on the rim", a.worst, 0, 21.9, "kN"); check("  tyres burst", a.flat, 0, 0, ""); check("  body now higher", a.heave * 100, 9, 15, "cm");
    a = kerb(20, k); check("20 km/h: blow", a.worst, 0, 200, "kN"); std::printf("     bent %d burst %d scraped %d speed %.1f\n", a.bent, a.flat, a.scraped, a.v);
    a = kerb(50, k); check("50 km/h: tyres burst", a.flat, 1, 4, ""); std::printf("     blow %.0f kN bent %d scraped %d speed %.1f\n", a.worst, a.bent, a.scraped, a.v);
    k = World(); k.edgeY = 1.3; a = kerb(30, k, 0.07); check("30 km/h, brushing it at 4 deg: burst", a.flat, 0, 0, ""); std::printf("     blow %.0f kN speed %.1f\n", a.worst, a.v);
    k = World(); k.holeX = 10; a = kerb(20, k); check("pothole 8 cm deep, 60 long, 20 km/h: burst", a.flat, 0, 0, ""); a = kerb(50, k); std::printf("     at 50 km/h: blow %.0f kN bent %d burst %d\n", a.worst, a.bent, a.flat);
    k = World(); k.kerbX = 4; k.kerbZ = 0.20; a = kerb(10, k); check("20 cm kerb: underbody scrapes", a.scraped, 1, 1, ""); }
  std::puts("-- burst tyre at 80 km/h, hands still");
  for (int i : {0, 2}) { Vehicle c; c.reset(0, 0, 0, 80 / 3.6); Pedals p; p.throttle = 0.15; for (int j = 0; j < hz; ++j) c.step(1 / hz, p, at, &W); const double y0 = c.y(); c.burst(i); for (int j = 0; j < hz * 2; ++j) c.step(1 / hz, p, at, &W);
    check(i ? "rear left: drifts to the left after 2 s" : "front left: drifts to the left after 2 s", c.y() - y0, 0.2, 15, "m"); }
  std::puts("-- standing still, crashes");
  { Vehicle c; c.reset(0, 0, 0); Pedals p; p.brake = 0.3; for (int i = 0; i < hz * 5; ++i) c.step(1 / hz, p, at, &W); const double x0 = c.x(); for (int i = 0; i < hz * 60; ++i) c.step(1 / hz, p, at, &W); check("creeps in a minute on the brake", dm::abs(c.x() - x0) * 1000, 0, 1, "mm"); check("body at rest", dm::abs(c.heave) * 1000, 0, 3, "mm"); }
  check("50 km/h into a wall: change of speed", crashOf(50 / 3.6, 1325, 0).deltaV * 3.6, 50, 58, "km/h"); check("50 km/h into a standing equal car", crashOf(50 / 3.6, 1325, 1325).deltaV * 3.6, 25, 29, "km/h");
  // wild controls: nothing may blow up, and 60 and 120 calls a second must agree to the last bit
  { Vehicle a, b; a.reset(0, 0, 0, 10); b.reset(0, 0, 0, 10); World k; k.kerbX = 60; k.holeX = 30; Rng rng(3); Pedals p; bool same = true, sane = true; double top = 0;
    for (int i = 0; i < 60 * 240; ++i) {
      if (i % 30 == 0) { p.steer = rng.next() * 1.2 - 0.6; p.throttle = rng.next() < 0.6 ? rng.next() : 0; p.brake = rng.next() < 0.3 ? rng.next() : 0; p.gear = rng.next() < 0.1 ? -1 : 1; p.handbrake = rng.next() < 0.1; k.base.surface = static_cast<Surface>(static_cast<int>(rng.next() * 7)); k.base.wet = rng.next(); k.base.water = rng.next() * 6; }
      if (i % 900 == 0) { a.repair(); b.repair(); const double v = i % 1800 ? 35 : 8; a.place(0, 0, 0, v); b.place(0, 0, 0, v); }
      a.step(1.0 / 60, p, at, &k); b.step(1.0 / 120, p, at, &k); b.step(1.0 / 120, p, at, &k);
      same = same && a.x() == b.x() && a.vx == b.vx && a.h == b.h && a.engine == b.engine && a.pitch == b.pitch;
      top = dm::mx(top, dm::hypot(a.vx, a.vy)); sane = sane && a.vx == a.vx && dm::abs(a.heave) < 0.6 && dm::abs(a.roll) < 0.6;
    }
    check("4 minutes of wild driving: 60 and 120 a second equal", same, 1, 1, ""); check("  nothing blew up", sane, 1, 1, ""); check("  fastest", top * 3.6, 10, 230, "km/h"); }
  std::puts("-- uneven step rates, bad input, true heights, burst in a bend");
  { double least = 1e9, most = 0;
    for (double f : {30.0, 50.0, 60.0, 90.0, 144.0, 165.0, 1000.0, 5000.0}) { Vehicle c; c.reset(0, 0, 0, 20); Pedals p; p.throttle = 0.1; for (int i = 0; i < static_cast<int>(f * 5 + 0.5); ++i) c.step(1 / f, p, at, &W); least = dm::mn(least, c.x()); most = dm::mx(most, c.x()); }
    check("5 s at 30 to 5000 steps a second: distances differ by", most - least, 0, 0.1, "m"); }
  { const double nan = std::nan(""); bool sane = true;
    for (int i = 0; i < 12; ++i) {
      Vehicle c; World k; Pedals p; p.throttle = 0.5; c.reset(0, 0, 0, 10);
      k.base.wet = i == 5 ? nan : 1; k.base.water = i == 7 ? nan : 5;
      switch (i) { case 0: p.throttle = nan; break; case 1: p.steer = nan; break; case 2: p.pullX = nan; break; case 3: c.setup.pressure = 0; break; case 4: c.setup.tread = -30; break; case 6: k.base.z = nan; break;
        case 8: p.steer = 90; break; case 9: c.setup.tread = nan; break; case 10: p.brake = nan; break; case 11: k.base.surface = static_cast<Surface>(99); break; default: break; }
      for (int j = 0; j < 300; ++j) c.step(1 / hz, p, at, &k);
      sane = sane && c.x() == c.x() && c.vx == c.vx && c.engine == c.engine && c.steerTorque == c.steerTorque && dm::abs(c.heave) < 1;
    }
    check("nonsense from outside does not stay in the car", sane, 1, 1, ""); }
  { Vehicle c; c.setup = hand; Pedals p; p.clutch = 1; c.step(1 / hz, p, at, &W); check("a new car is idling", c.running, 1, 1, ""); }
  { World k; k.base.z = 80; k.slope = 0.18; Vehicle c; c.setup = hand; c.reset(50, 0, 0); Pedals p; p.clutch = 1; for (int i = 0; i < hz * 2; ++i) c.step(1 / hz, p, at, &k);
    check("18 % hill as true heights, 80 m up: rolls back", -c.vx * 3.6, 5, 14, "km/h"); check("  body above the road", (c.heave - 80 - 0.18 * c.x()) * 100, -8, 8, "cm"); }
  for (int b : {2, 3}) { Vehicle c; c.reset(0, 0, 0, 70 / 3.6); Pedals p; p.steer = -0.045; p.throttle = 0.3; for (int i = 0; i < hz * 3; ++i) c.step(1 / hz, p, at, &W); c.burst(b); double slip = 0; for (int i = 0; i < hz * 3; ++i) { c.step(1 / hz, p, at, &W); slip = dm::mx(slip, dm::abs(dm::atan2(c.vy, c.vx)) * 180 / dm::kPi); }
    check(b == 2 ? "left bend at 0.36 g, inner rear bursts: tail out by" : "  outer rear bursts, no correction: tail out by", slip, b == 2 ? 0 : 8, b == 2 ? 8 : 180, "deg"); }
  { Vehicle c; c.reset(0, 0, 0, 20); Pedals p; p.throttle = 0.4; p.steer = 0.02; const auto t0 = std::chrono::steady_clock::now(); for (int i = 0; i < 6000; ++i) c.step(1.0 / 60, p, at, &W); check("time for a step of 1/60 s", std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t0).count() / 6000, 0, 200, "us"); }
  std::printf("%d failed\n", failed);
  return failed ? 1 : 0;
}
