// The test drivers, matching the list in trace.mjs line for line.
#pragma once
#include <cstring>

#include "citydrive/Sim.h"

struct TestDriver {
  const char* name;
  citydrive::Rng rng;
  double steer = 0, throttle = 0, brake = 0;
  bool horn = false, halt = false, flipped = false;
  int n = 0;

  TestDriver(const char* driver, uint32_t seed) : name(driver), rng(seed + 1000) {}
  bool is(const char* s) const { return std::strcmp(name, s) == 0; }
  bool isAuto() const { return is("auto"); }

  // Sets the controls for the next step. Returns false for an unknown driver.
  bool act(citydrive::Sim& sim) {
    using namespace citydrive;
    const int step = n++;
    if (isAuto()) return true;
    const Player& P = sim.player();
    if (is("random")) {
      if (step % 30 == 0) {
        steer = (rng.next() - 0.5) * 0.7;
        const double a = rng.next();
        throttle = a < 0.65 ? 0.2 + rng.next() * 0.8 : 0;
        brake = a > 0.85 ? rng.next() : 0;
        const double b = rng.next();
        if (b < 0.1) sim.setIndicator(-1);
        else if (b < 0.2) sim.setIndicator(1);
        else if (b < 0.3) sim.setIndicator(0);
        horn = rng.next() < 0.1;
        if (rng.next() < 0.12) sim.setReverse(!P.reverse);
      }
      sim.setControls({steer, throttle, brake, horn});
      return true;
    }
    sim.autopilot();
    Controls c{P.steer, P.throttle, P.brake, P.horn};
    const auto go = [&c](double t) { c.brake = 0; c.throttle = t; };
    if (is("red")) { if (P.signal.valid && P.signal.light == Light::Red) go(0.5); }
    else if (is("amber")) { if (P.signal.valid && P.signal.light != Light::Green) go(0.5); }
    else if (is("stop")) { if (P.v < 3) go(0.5); }
    else if (is("fast")) { if (P.v < 16.4) go(0.6); }
    else if (is("faster")) { if (P.v < 21) go(1); }
    else if (is("signal")) sim.setIndicator(0);
    else if (is("ped")) go(P.v < 8 ? 0.6 : 0);
    else if (is("follow")) { if (sim.lead() && sim.leadGap() > 2.5 && P.v < sim.lead()->v + 1) go(0.7); }
    else if (is("horn")) c.horn = std::fmod(sim.time(), 6) < 0.4;
    else if (is("kerb")) { if (sim.time() > 5) c.steer = 0.5; }
    else if (is("crash")) go(0.6);
    else if (is("dawdle")) { if (P.v < 0.4 && P.signal.valid && P.signal.light == Light::Green && P.signal.left > 14) { c.brake = 1; c.throttle = 0; } }
    else if (is("wrong")) {
      if (!flipped) { sim.setPose(P.x, P.y, P.h + dm::kPi); flipped = true; }
      c.steer = 0;
      go(0.3);
    } else if (is("block")) {
      const Cluster* m = sim.city().centralCluster();
      if (dm::hypot(P.x - m->centre.x, P.y - m->centre.y) < 20 && !(P.signal.valid && P.signal.dist < 16)) halt = true;
      if (halt) { c.brake = 1; c.throttle = 0; }
    } else return false;
    sim.setControls(c);
    return true;
  }
};
