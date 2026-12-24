// See Vehicle.h. Numbers marked (guess) are chosen to feel right and have no source; the others are typical published values for a small hatchback.
#include "citydrive/Vehicle.h"

CITYDRIVE_FP_STRICT

namespace citydrive {
namespace {

constexpr double kDt = 1.0 / Vehicle::kInner, kG = 9.81;
constexpr double kBase = Vehicle::kFront + Vehicle::kRear, kTrack = 0.75;          // half the track
constexpr double kHigh = 0.53;                                                     // centre of gravity above the road
constexpr double kHub = 35, kSprung = Vehicle::kMass - 4 * kHub;                   // kg
constexpr double kYawI = 1900, kPitchI = 1600, kRollI = 450, kWheelI = 0.9, kEngineI = 0.20;  // kg m2
constexpr double kTyreK = 200000, kTyreC = 300, kRimK = 1200000, kSidewall = 0.075;  // N/m, N s/m, N/m, metres of tyre before the rim touches
constexpr double kSpringF = 24000, kSpringR = 22000, kBarF = 14000, kBarR = 8000, kDamp = 1900;
constexpr double kBendX = 0.30, kBendY = 0.40;                                     // relaxation lengths, metres
constexpr double kFinal = 3.95;
constexpr double kRatio[6] = {3.77, 2.05, 1.32, 0.97, 0.76, 0.63}, kReverse = 3.6;
constexpr double kIdle = 85, kLimit = 680, kStall = 45, kClutch = 290;             // rad/s, Nm
constexpr double kBentAt = 22000, kBurstAt = 34000;                                // N on the rim (guess)
constexpr double kX[4] = {Vehicle::kFront, Vehicle::kFront, -Vehicle::kRear, -Vehicle::kRear}, kY[4] = {kTrack, -kTrack, kTrack, -kTrack};
constexpr double kBellyX[3] = {1.65, -0.27, -0.27}, kBellyY[3] = {0, 0.7, -0.7}, kBellyZ[3] = {0.18, 0.14, 0.14};

double ln(double x) {  // own versions: the same bits everywhere
  int e = 0;
  double m = std::frexp(x, &e);
  if (m < 0.70710678118654752) { m *= 2; --e; }
  const double t = (m - 1) / (m + 1), u = t * t;
  double s = 0;
  for (int k = 21; k >= 1; k -= 2) s = s * u + 1.0 / k;
  return 2 * t * s + e * 0.69314718055994531;
}
double ex(double x) {
  const double n = dm::floor(x / 0.69314718055994531 + 0.5), r = x - n * 0.69314718055994531;
  double s = 1;
  for (int k = 14; k >= 1; --k) s = 1 + s * r / k;
  return std::ldexp(s, static_cast<int>(n));
}
double power(double x, double y) { return x > 0 ? ex(y * ln(x)) : 0; }

// Peak grip dry and wet for both kinds of tyre, what is left when sliding, slip ratio and slip angle at the peak, rolling resistance.
struct Grip { double dry[2], wet[2], slide, slideWet, k, a, roll; };
constexpr Grip kGrip[static_cast<int>(Surface::Count)] = {
    {{1.12, 1.00}, {0.86, 0.86}, 0.80, 0.72, 0.10, 0.150, 0.011},  // asphalt
    {{0.88, 0.82}, {0.52, 0.55}, 0.80, 0.72, 0.10, 0.150, 0.018},  // stone setts, worn smooth
    {{0.55, 0.50}, {0.20, 0.20}, 0.75, 0.70, 0.06, 0.090, 0.010},  // tram rail (guess, near published steel plate values)
    {{0.85, 0.80}, {0.45, 0.45}, 0.80, 0.70, 0.08, 0.120, 0.011},  // paint
    {{0.55, 0.55}, {0.25, 0.28}, 0.80, 0.80, 0.10, 0.150, 0.015},  // leaves (guess)
    {{0.19, 0.36}, {0.15, 0.30}, 0.90, 0.90, 0.12, 0.170, 0.030},  // packed snow
    {{0.08, 0.13}, {0.05, 0.07}, 0.80, 0.80, 0.05, 0.080, 0.011},  // ice; wet: near 0 degrees
};

double torqueAt(double rad) {  // full throttle, small turbocharged petrol engine of about 75 kW
  constexpr double t[] = {60, 90, 125, 168, 178, 178, 178, 176, 168, 156, 144, 131, 114, 80};  // every 500 rpm from 0
  const double f = dm::clamp(rad * 30 / dm::kPi / 500, 0, 12.999);
  const int i = static_cast<int>(f);
  return t[i] + (t[i + 1] - t[i]) * (f - i);
}
double dragAt(double rad) { return 12 + rad * 0.045; }

// "Not a number" or a wrong unit from outside must not reach the car: one such value would stay in it for good.
double sane(double v, double low, double high, double other = 0) { return v == v ? dm::clamp(v, low, high) : other; }

double toward(double v, double by) { return v > by ? v - by : v < -by ? v + by : 0; }  // friction: stops, never pushes

}  // namespace

double hydroplaningKmh(double water, double tread, double pressure) {
  water = sane(water, 0, 1000); tread = sane(tread, 0, 20, 6); pressure = sane(pressure, 50, 600, 230);
  const double wd = power(dm::mx(water, 0.1) / 25.4, 0.06), texture = 0.6372;  // texture depth 0.04 inch to the power 0.14
  const double a = dm::mx(10.409 / wd + 3.507, (28.952 / wd - 7.817) * texture);
  return 1.609344 * 1.0965 * power(pressure * 0.1450377, 0.3) * power(tread / 25.4 * 32 + 1, 0.06) * a;  // 1.0965: 10 % spin-down
}

Crash crashOf(double closing, double own, double other) {
  Crash c;
  closing = dm::abs(closing);
  const double back = closing > 8 ? 0.1 : 0.3 - closing * 0.025;  // how much of the speed springs back: less in a hard impact
  c.deltaV = (1 + back) * closing * (other <= 0 ? 1 : other / (own + other));
  const double k = c.deltaV * 3.6;  // the limits are round numbers near those used in accident research (guess)
  c.grade = k < 0.5 ? CrashGrade::None : k < 8 ? CrashGrade::Touch : k < 20 ? CrashGrade::Light : k < 40 ? CrashGrade::Serious : CrashGrade::Severe;
  return c;
}

void Vehicle::repair() {
  for (Wheel& k : w) { k.flat = k.bent = false; k.worst = 0; }
  scraped = false;
}

void Vehicle::place(double x, double y, double heading, double v) {
  const double fromX = x_, fromY = y_;
  h = heading;
  x_ = x + kCentre * dm::cos(h);
  y_ = y + kCentre * dm::sin(h);
  if (dm::hypot(x_ - fromX, y_ - fromY) > 5) fresh_ = true;  // somewhere else: stand on the ground there, do not climb to it
  vx = v; vy = r = 0;
  for (Wheel& k : w) { k.spin = v / kRadius; k.ux = k.uy = 0; }
}

void Vehicle::reset(double x, double y, double heading, double v) {
  const VehicleSetup s = setup;
  *this = Vehicle();
  setup = s;
  place(x, y, heading, v);
}

void Vehicle::step(double dt, const Pedals& given, GroundAt ground, const void* with) {
  if (!(dt > 0)) return;
  Pedals p = given;
  p.steer = sane(p.steer, -0.8, 0.8); p.throttle = sane(p.throttle, 0, 1); p.brake = sane(p.brake, 0, 1); p.clutch = sane(p.clutch, 0, 1);
  p.pullX = sane(p.pullX, -kG, kG); p.pullY = sane(p.pullY, -kG, kG);
  rest_ += dm::mn(dt, 0.25) * kInner;  // what does not fill a whole inner step waits for the next call: the same speed at 144 as at 60
  const int n = static_cast<int>(dm::floor(rest_ + 1e-6));
  rest_ -= n;
  for (int i = 0; i < n; ++i) {
    if (tick_ == 0) sample(ground, with);
    tick_ = (tick_ + 1) % 4;
    inner(p);
  }
}

// What is under the wheels, 240 times a second.
void Vehicle::sample(GroundAt ground, const void* with) {
  const double c = dm::cos(h), s = dm::sin(h), speed = dm::hypot(vx, vy);
  const int t = setup.tyres == Tyres::Winter ? 1 : 0;
  const auto high = [&](double x, double y) { return sane(ground(x, y, with).z, -10000, 10000); };
  constexpr double reach = 0.12;  // a tyre rolls onto an edge before its middle is there
  for (int i = 0; i < 4; ++i) {
    Wheel& k = w[i];
    const double px = x_ + c * kX[i] - s * kY[i], py = y_ + s * kX[i] + c * kY[i];
    Ground g = ground(px, py, with);
    g.z = sane(g.z, -10000, 10000); g.water = sane(g.water, 0, 1000);
    if (g.surface >= Surface::Count) g.surface = Surface::Asphalt;
    const double e = high(px + reach, py), o = high(px - reach, py), n = high(px, py + reach), u = high(px, py - reach);
    // the average, not the highest: the way up is then as long as the slope that pushes back, and the energy agrees
    // and a tyre folds round an edge, so it rises no faster than one in one (guess); 0.3 m/s when a kerb comes from the side
    const double most = (speed + 0.3) * 4 * kDt, target = (g.z * 2 + e + o + n + u) / 6;
    k.height += dm::clamp(target - k.height, -most, most);
    if (fresh_) { k.height = k.q = target; k.vq = 0; }
    k.gx = (e - o) / (2 * reach);
    k.gy = (n - u) / (2 * reach);
    const Grip& G = kGrip[static_cast<int>(g.surface)];
    const double wet = sane(g.wet, 0, 1), sl = G.slide + (G.slideWet - G.slide) * wet;
    k.mu = (G.dry[t] + (G.wet[t] - G.dry[t]) * wet) * (1 - 0.006 * wet * dm::mn(speed, 45));  // wet grip falls with speed
    if (wet > 0 && g.surface != Surface::Ice && g.surface != Surface::Snow) k.mu *= 1 - 0.12 * wet * sane((4 - setup.tread) / 2.4, 0, 1);  // worn tyres (guess)
    k.lift = 0;
    if (g.water > 0.5) {
      const double f = dm::clamp((speed * 3.6 / hydroplaningKmh(g.water, setup.tread, setup.pressure) - 0.7) / 0.3, 0, 1);
      k.lift = f * f * (3 - 2 * f) * dm::mn(1, (g.water - 0.5) / 1.5);  // starts at 70 % of the full speed (guess)
    }
    k.mu = k.mu * (1 - k.lift) + 0.03 * k.lift;
    if (k.flat) k.mu *= 0.55;  // (guess)
    if (sl != k.slide || k.stiff == 2.03) {
      k.slide = sl;
      k.shape = 2 - 2 / dm::kPi * dm::atan2(sl, dm::sqrt(1 - sl * sl));  // so that the curve ends at the sliding value
      k.stiff = dm::tan(dm::kPi / (2 * k.shape));                         // and has its peak at 1
    }
    k.kPeak = G.k * (k.flat ? 2 : 1);
    k.aPeak = G.a * (k.flat ? 2.5 : 1);
    k.rolling = G.roll;
  }
  if (fresh_) {
    const double f = (w[0].height + w[1].height) / 2, b = (w[2].height + w[3].height) / 2;
    heave = (f * kRear + b * kFront) / kBase;
    pitch = (f - b) / kBase;
    roll = (w[0].height - w[1].height + w[2].height - w[3].height) / (4 * kTrack);
    vHeave_ = vPitch_ = vRoll_ = 0;
    fresh_ = false;
  }
  for (int i = 0; i < 3; ++i) belly_[i] = high(x_ + c * kBellyX[i] - s * kBellyY[i], y_ + s * kBellyX[i] + c * kBellyY[i]);
}

double Vehicle::drive(const Pedals& p) {
  const double mean = (w[0].spin + w[1].spin) / 2;
  double open = 0;  // how far the clutch lets go
  if (setup.manual) {
    gear = p.gear < -1 ? -1 : p.gear > 6 ? 6 : p.gear;
    if (gear < 0 && vx > 2.5) gear = 0;  // reverse does not go in while the car rolls forwards
    open = dm::clamp((p.clutch - 0.25) / 0.5, 0, 1);  // bites between a quarter and three quarters of the way
  } else {
    if (p.gear < 0) gear = vx > 2.5 ? 0 : -1;
    else if (gear < 1) gear = 1;
    shift_ -= kDt;
    if (gear > 0 && shift_ < -0.6) {
      const double at = mean * kRatio[gear - 1] * kFinal, up = 215 + 400 * dm::sq(p.throttle), down = 115 + 190 * dm::sq(p.throttle);
      if (gear < 6 && at > up) { ++gear; shift_ = 0.15; }
      else if (gear > 1 && at < down && mean * kRatio[gear - 2] * kFinal < up * 0.92) { --gear; shift_ = 0.15; }
    }
  }
  const double ratio = gear == 0 ? 0 : gear < 0 ? -kReverse * kFinal : kRatio[gear - 1] * kFinal;

  // traction control: takes the throttle back while a driven wheel spins
  const double speed = dm::abs(vx);
  const double spin = dm::mx(dm::abs(w[0].spin), dm::abs(w[1].spin)) * kRadius - speed;
  tractionActive = false;
  if (setup.tractionControl && p.throttle > 0) {
    const double aim = 0.35 + 0.07 * speed;
    cut_ = dm::clamp(cut_ + dm::clamp((aim - spin) * 12, -14, 3) * kDt, 0.02, 1);
    tractionActive = cut_ < 0.95;
  } else {
    cut_ = 1;
  }

  if (!running && (p.start || (!setup.manual && p.throttle > 0.02))) { running = true; stalled = false; engine = kIdle; }
  double torque = -dragAt(engine);
  if (running) {
    const double full = torqueAt(engine), idle = dm::clamp(dragAt(engine) / (full + dragAt(engine)) + (kIdle - engine) * 0.03, 0, 0.55);
    double gas = dm::mx(p.throttle * cut_, idle);
    if (engine > kLimit) gas = 0;
    if (!setup.manual && shift_ > 0) gas = dm::mn(gas, 0.15);
    torque += gas * (full + dragAt(engine));
  }

  double room = 0;  // what the clutch can carry
  if (ratio != 0) {
    if (setup.manual) {
      room = kClutch * dm::sq(1 - open);  // the lining has springs: soft at first
    } else if (running) {
      const double creep = p.brake > 0.03 || p.handbrake ? 0 : dm::clamp((2 - speed) * 25, 0, 28);
      room = dm::abs(mean * ratio) > kIdle * 1.15 && mean * ratio > 0 ? kClutch : dm::mn(kClutch, creep + dm::mx(0, engine - kIdle * 1.1) * 1.3);
      if (shift_ > 0) room = 40;
    }
  }
  bite_ += dm::clamp(room - bite_, -kClutch * 20 * kDt, kClutch * 6 * kDt);
  const double carried = ratio == 0 ? 0 : dm::mn(room, bite_);
  double link = 0;
  if (carried > 0) {  // the torque that would bring both sides to the same speed in this step, as far as the clutch can
    const double after = engine + torque / kEngineI * kDt, out = 2 * kWheelI / (ratio * ratio);
    link = dm::clamp((after - mean * ratio) / (kDt * (1 / kEngineI + 1 / out)), -carried, carried);
  }
  engine = dm::mx(0, engine + (torque - link) / kEngineI * kDt);
  if (!running && engine < 1) engine = 0;
  if (running && engine < kStall) { running = false; stalled = true; }
  return link * ratio * 0.93;  // losses in the gears
}

void Vehicle::inner(const Pedals& p) {
  const double ch = dm::cos(h), sh = dm::sin(h), speed = dm::hypot(vx, vy);
  double X = 0, Y = 0, N = 0;          // forces on the car and the turning moment
  double lift = 0, tip = 0, lean = 0;  // on the body
  double feel = 0;

  double lever = p.steer;
  for (int i = 0; i < 2; ++i) if (w[i].bent) lever += 0.012;  // a bent wheel or arm: the car no longer runs straight (guess)
  give_ += ((w[0].fy + w[1].fy) * 4.6e-6 - give_) * kDt * 150;  // rubber bushes and steering arms give way: about 2 degrees at 1 g, typical for front-wheel drive
  const double tanS = dm::tan(-lever - give_);

  const double push = drive(p) / 2;
  // pedal: as firm as in the prototype up to 0.6, then harder than any tyre
  const double b = dm::clamp(p.brake, 0, 1), press = Vehicle::kMass * kRadius * (b < 0.6 ? 8.2 * b : 4.92 + (b - 0.6) * 22);
  absActive = false;

  const double drop[4] = {heave + kX[0] * pitch + kY[0] * roll, heave + kX[1] * pitch + kY[1] * roll, heave + kX[2] * pitch + kY[2] * roll, heave + kX[3] * pitch + kY[3] * roll};
  const double sink[4] = {vHeave_ + kX[0] * vPitch_ + kY[0] * vRoll_, vHeave_ + kX[1] * vPitch_ + kY[1] * vRoll_, vHeave_ + kX[2] * vPitch_ + kY[2] * vRoll_, vHeave_ + kX[3] * vPitch_ + kY[3] * vRoll_};

  for (int i = 0; i < 4; ++i) {
    Wheel& k = w[i];
    const bool front = i < 2;
    const double rest = Vehicle::kMass * kG * (front ? kRear : kFront) / (2 * kBase);

    // the tyre as a spring, with the rim behind it
    const double squeeze = rest / kTyreK + k.height - k.q - (k.flat ? 0.055 : 0), rim = squeeze - (k.flat ? 0.02 : kSidewall);
    double load = squeeze > 0 ? kTyreK * squeeze - kTyreC * k.vq : 0;
    if (rim > 0) {
      const double blow = kRimK * rim;
      load += blow;
      if (!k.flat && blow > k.worst) {
        k.worst = blow;
        if (blow > kBentAt) k.bent = true;
        if (blow > kBurstAt) k.flat = true;
      }
    }
    k.load = load = dm::mx(0, load);
    const double relative = (drop[i] - k.q), other = (drop[i ^ 1] - w[i ^ 1].q);
    const double spring = (front ? -kSpringF : -kSpringR) * relative - (front ? kBarF : kBarR) * (relative - other) - kDamp * (sink[i] - k.vq);
    lift += spring;
    tip += spring * kX[i];
    lean += spring * kY[i];
    k.vq += (load - rest - spring) / kHub * kDt;
    k.q += k.vq * kDt;

    // speed of the hub in the direction of the wheel
    const double ta = front ? tanS / (1 - tanS * kY[i] / kBase) : 0, cs = front ? 1 / dm::sqrt(1 + ta * ta) : 1, sn = ta * cs;
    const double hx = vx - r * kY[i], hy = vy + r * kX[i], along = cs * hx + sn * hy, across = cs * hy - sn * hx;
    const double radius = k.flat ? kRadius - 0.05 : kRadius;

    // the tread bends until it slides
    const double sx = k.spin * radius - along, sy = -across, roll_ = dm::abs(along);
    k.ux = (k.ux + sx * kDt) / (1 + roll_ * kDt / kBendX);
    k.uy = (k.uy + sy * kDt) / (1 + roll_ * kDt / kBendY);
    const double free = dm::mn(1, dm::hypot(sx, sy) / 2);  // nearly standing it cannot be bent further than to the peak
    k.ux = dm::clamp(k.ux, -kBendX * (k.kPeak + free), kBendX * (k.kPeak + free));
    k.uy = dm::clamp(k.uy, -kBendY * (k.aPeak + free), kBendY * (k.aPeak + free));
    k.slip = k.ux / kBendX;
    k.slipAngle = k.uy / kBendY;
    const double nx = k.slip / k.kPeak, ny = k.slipAngle / k.aPeak, use = dm::sqrt(nx * nx + ny * ny);
    const double unit = load / 3250, most = k.mu * load * dm::clamp(1 - 0.09 * (unit - 1), 0.6, 1.15);  // a loaded tyre grips a little less per newton
    double fx = 0, fy = 0;
    if (use > 1e-9) {
      const double f = most * dm::sin(k.shape * dm::atan2(k.stiff * use, 1)) / use;
      fx = f * nx;
      fy = f * ny * 0.93;
    }
    const double calm = 3000 * dm::clamp(1 - speed / 2, 0, 1) * dm::mn(1, load / 1000) * dm::mn(1, k.mu);  // the rubber damps; matters only when nearly standing
    fx = dm::clamp(fx + calm * sx, -most, most);
    fy = dm::clamp(fy + calm * sy, -most, most);
    k.fx = fx;
    k.fy = fy;
    k.use = use;

    // the wheel turns
    double turn = k.spin + ((front ? push : 0) - fx * radius) / kWheelI * kDt;
    double stop = press * (front ? 0.40 : 0.10);
    if (setup.abs && b > 0) {
      const double ratio = along * (along > 0 ? 1 : -1) > 1.4 ? 1 - k.spin * radius / along : 0;
      k.relief = dm::clamp(k.relief + dm::clamp((k.kPeak * 1.05 + 0.01 - ratio) * 160, -30, 9) * kDt, 0.0, 1);
      if (k.relief < 0.9) absActive = true;
      // rear wheels both follow the one with less grip, front ones may differ by a part only: else ice on one side turns the car
      k.relief = dm::mn(k.relief, w[i ^ 1].relief + (front ? 0.3 : 0.02));
      stop *= k.relief;
    } else {
      k.relief = 1;
    }
    if (p.handbrake && !front) stop += 900;
    k.spin = toward(turn, stop / kWheelI * kDt);

    // rolling resistance, edges that push back, and the drag of water and of a flat tyre
    double hold = load * (k.rolling + (k.flat ? 0.10 : 0)) + 60 * k.lift * roll_ * 0.2;
    hold *= dm::clamp(along * 4, -1, 1);
    const double wx = fx - hold, ex_ = -load * k.gx, ey_ = -load * k.gy;
    const double bx = cs * wx - sn * fy + ch * ex_ + sh * ey_, by = sn * wx + cs * fy + ch * ey_ - sh * ex_;
    X += bx;
    Y += by;
    N += kX[i] * by - kY[i] * bx;
    if (front) feel += fy * (0.012 + 0.030 * dm::mx(0, 1 - use)) + (i ? 1 : -1) * (fx * 0.004);
  }

  // the underbody on a kerb
  scrape = 0;
  double upB = 0, tipB = 0, leanB = 0;
  for (int i = 0; i < 3; ++i) {
    const double in = belly_[i] - kBellyZ[i] - (heave + kBellyX[i] * pitch + kBellyY[i] * roll);
    if (in <= 0) continue;
    const double f = 150000 * in;
    scrape += f;
    upB += f; tipB += f * kBellyX[i]; leanB += f * kBellyY[i];
  }
  if (scrape > 0) {
    scraped = true;
    X -= 0.5 * scrape * dm::clamp(vx * 4, -1, 1);
    Y -= 0.5 * scrape * dm::clamp(vy * 4, -1, 1);
  }

  const double wind = 0.5 * 1.2 * 0.66 * speed;
  X -= wind * vx;
  Y -= wind * vy;

  vHeave_ += (lift + upB) / kSprung * kDt;
  vPitch_ += (tip + tipB + kHigh * X) / kPitchI * kDt;
  vRoll_ += (lean + leanB + kHigh * Y) / kRollI * kDt;
  heave += vHeave_ * kDt;
  pitch += vPitch_ * kDt;
  roll += vRoll_ * kDt;

  ax = X / Vehicle::kMass;
  ay = Y / Vehicle::kMass;
  const double dvx = ax + p.pullX + r * vy, dvy = ay + p.pullY - r * vx;
  vx += dvx * kDt;
  vy += dvy * kDt;
  r += N / kYawI * kDt;
  h = dm::wrap(h + r * kDt);
  x_ += (ch * vx - sh * vy) * kDt;
  y_ += (sh * vx + ch * vy) * kDt;
  steerTorque += (dm::clamp(feel / 15 * 0.45, -12, 12) - steerTorque) * kDt * 60;  // ratio 15, half of it taken by the power steering (guess)
}

}  // namespace citydrive
