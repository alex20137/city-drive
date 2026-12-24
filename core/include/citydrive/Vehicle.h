// The body of the learner's car: four wheels with tyres, springs, brakes, engine, clutch and gearbox.
// Knows nothing about the city: it asks a function what is under a wheel. Off unless SimOptions::physics is set.
//
//   Vehicle car;  car.reset(x, y, h);
//   car.step(1.0 / 60, pedals, ground, context);
//
// Inside it always moves in steps of 1/960 s, so 60 and 120 calls a second give the same bits while the controls are the same.
// Any other rate runs at the right speed too; one call moves at most a quarter of a second.
// Axes: x forwards, y to the left, turning anticlockwise positive. Steering and the core's yaw are positive to the right.
#pragma once

#include <cstdint>

#include "citydrive/DetMath.h"

namespace citydrive {

enum class Surface : uint8_t { Asphalt, Setts, Rail, Paint, Leaves, Snow, Ice, Count };
enum class Tyres : uint8_t { Summer, Winter };

struct Ground {
  double z = 0;                        // metres. Either true heights with the hills in them (then pullX, pullY stay 0), or only kerbs and potholes
  Surface surface = Surface::Asphalt;
  double wet = 0;                      // 0 dry .. 1 wet through
  double water = 0;                    // standing water, millimetres
};
using GroundAt = Ground (*)(double x, double y, const void* with);

struct VehicleSetup {
  bool abs = true, tractionControl = true, manual = false;
  Tyres tyres = Tyres::Summer;
  double tread = 6;                    // millimetres; the law wants 1.6
  double pressure = 230;               // kPa
};

struct Pedals {
  double steer = 0;                    // angle at the road wheels in radians, positive to the right
  double throttle = 0, brake = 0;      // 0..1
  double clutch = 0;                   // manual: 1 is pressed down
  int gear = 1;                        // manual: -1, 0, 1..6. Automatic: only the sign counts
  bool handbrake = false, start = false;
  double pullX = 0, pullY = 0;         // what the slope does, m/s2, forwards and to the left; only if the hills are not in Ground::z
};

struct Wheel {
  double spin = 0;                     // rad/s
  double ux = 0, uy = 0;               // how far the tread is bent, metres
  double q = 0, vq = 0;                // height of the hub against rest, and its speed
  double load = 0, fx = 0, fy = 0;     // newtons
  double slip = 0, slipAngle = 0;      // slip ratio; tangent of the slip angle
  double use = 0;                      // 1: at the limit of grip, above: sliding
  double lift = 0;                     // hydroplaning: share of the tyre that floats, 0..1
  double relief = 1;                   // what the ABS lets through
  double worst = 0;                    // hardest blow on the rim so far, newtons
  double height = 0, gx = 0, gy = 0;   // ground under it and its slope, in the world
  double rolling = 0.011;               // rolling resistance
  double mu = 1, slide = 0.8, kPeak = 0.1, aPeak = 0.15, shape = 1.41, stiff = 2.03;
  bool flat = false, bent = false;
};

enum class CrashGrade : uint8_t { None, Touch, Light, Serious, Severe };
struct Crash { double deltaV = 0; CrashGrade grade = CrashGrade::None; };  // deltaV: change of the car's own speed, m/s
// Two bodies that meet and stay nearly together. other <= 0: something that does not move away, such as a wall.
Crash crashOf(double closing, double own, double other);

// The speed in km/h at which a tyre floats completely (Gallaway and others, FHWA 1979), for water in millimetres.
double hydroplaningKmh(double water, double tread, double pressure);

class Vehicle {
 public:
  static constexpr double kMass = 1325;                      // with a driver
  static constexpr double kFront = 1.0, kRear = 1.55;        // centre of gravity to the axles
  static constexpr double kCentre = (kRear - kFront) / 2;    // the middle of the car is this far behind the centre of gravity
  static constexpr double kRadius = 0.30;
  static constexpr int kInner = 960;

  VehicleSetup setup;

  void reset(double x, double y, double h, double v = 0);    // x, y: the middle of the car
  void step(double dt, const Pedals& p, GroundAt ground, const void* with);
  void place(double x, double y, double h, double v);        // moved from outside; keeps engine and damage
  void burst(int wheel) { w[wheel].flat = true; }
  void repair();

  double x() const { return x_ - kCentre * dm::cos(h); }     // the middle of the car
  double y() const { return y_ - kCentre * dm::sin(h); }

  // wheels: front left, front right, rear left, rear right
  Wheel w[4];
  double h = 0, vx = 0, vy = 0, r = 0;                       // at the centre of gravity
  double ax = 0, ay = 0;                                     // what a passenger feels along and across, m/s2
  double heave = 0, pitch = 0, roll = 0;                     // of the body against rest; nose up and left side up positive
  double engine = 85;                                        // rad/s; idling
  bool running = true, stalled = false;
  int gear = 1;
  double steerTorque = 0;                                    // Nm at the steering wheel, for force feedback; positive pushes to the right
  bool absActive = false, tractionActive = false;
  double scrape = 0;                                         // newtons on the underbody now
  bool scraped = false;
  double rpm() const { return engine * 30 / dm::kPi; }

 private:
  void sample(GroundAt ground, const void* with);
  void inner(const Pedals& p);
  double drive(const Pedals& p);                             // torque on both driven wheels together
  double x_ = 0, y_ = 0, vHeave_ = 0, vPitch_ = 0, vRoll_ = 0;
  double give_ = 0, cut_ = 1, shift_ = 0, bite_ = 0, belly_[3] = {0, 0, 0};
  double rest_ = 0;                                          // time not yet used, in inner steps
  int tick_ = 0;
  bool fresh_ = true;                                        // not standing on the ground yet
};

}  // namespace citydrive
