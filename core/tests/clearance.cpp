// clearance: mirror distance. Exact geometry, the choice when to speak, and that watching changes nothing.
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <string>

#include "citydrive/Clearance.h"

using namespace citydrive;

namespace {
int failures = 0;
void expect(bool ok, const char* what) { if (!ok) { ++failures; std::printf("FAILED: %s\n", what); } }
bool near(double a, double b, double by = 1e-9) { return std::fabs(a - b) < by; }

// The same gap by brute force: many points of the box, those between nose and tail.
double sampled(const CarShape& car, const Pose& me, const Box& q, int& side) {
  double lo = 1e9, hi = -1e9;
  constexpr int n = 700;
  for (int i = 0; i <= n; ++i) for (int j = 0; j <= n; ++j) {
    if (i % n && j % n) continue;  // the rim is enough, together with the cut lines below
    const double a = (double(i) / n - .5) * q.length, b = (double(j) / n - .5) * q.width;
    const double x = q.at.x + std::cos(q.at.h) * a - std::sin(q.at.h) * b - me.x, y = q.at.y + std::sin(q.at.h) * a + std::cos(q.at.h) * b - me.y;
    const double f = x * std::cos(me.h) + y * std::sin(me.h), l = x * std::sin(me.h) - y * std::cos(me.h);
    if (f <= car.front && f >= -car.back) { lo = std::fmin(lo, l); hi = std::fmax(hi, l); }
  }
  side = lo > hi ? 0 : lo + hi >= 0 ? 1 : -1;
  return side == 0 ? 1e9 : (side > 0 ? lo : -hi) - car.mirrorHalf;
}

SideGap gap(Beside kind, double metres, double kmh, int id = 1, double closing = 40) {
  SideGap s;
  const GapNeed n = gapNeed(kind, kmh);
  s.kind = kind; s.metres = metres; s.least = n.least; s.want = n.want; s.id = id; s.closing = closing;
  s.tone = metres < n.least ? Tone::Tight : metres < n.want ? Tone::Close : Tone::Good;
  return s;
}
// Holds one moment for some seconds.
void hold(Clearance& c, double& t, double seconds, double kmh, const SideGap& l, const SideGap& r, bool line = false, bool over = false) {
  for (double end = t + seconds; t < end; t += kStep) {
    Clearance::Moment m;
    m.t = t; m.v = kmh / 3.6; m.dt = kStep; m.hasLine = line; m.passingLine = over;
    c.judge(m, l, r);
  }
}
}  // namespace

int main(int argc, char** argv) {
  const CarShape car;
  int side = 0;
  const Pose me{100, 50, 0};
  // A parked car 1.8 wide whose side is 3 m to the right of the middle of mine.
  expect(near(gapToBox(car, me, {{100, 50 - 3.9, 0}, 4.1, 1.8}, side), 3 - 1.099) && side == 1, "a parallel car on the right");
  expect(near(gapToBox(car, me, {{100, 50 + 3.9, dm::kPi}, 4.1, 1.8}, side), 3 - 1.099) && side == -1, "one on the left, facing the other way");
  // Turned by 45 degrees: the corner is half the diagonal of the sums away.
  expect(near(gapToBox(car, me, {{100, 46, dm::kPi / 4}, 2, 2}, side), 4 - std::sqrt(2.0) - 1.099) && side == 1, "a square on its corner");
  // The near corner lies ahead of the nose: only the part beside the car counts. Its lower left edge runs at 45 degrees through (2 + 2.16, ...).
  expect(near(gapToBox(car, me, {{100 + 2.16 + 1, 46, dm::kPi / 4}, 2, 2}, side), 4 - (std::sqrt(2.0) - 1) - 1.099) && side == 1, "a corner past the nose is cut off");
  expect(gapToBox(car, me, {{110, 47, 0}, 4, 1.8}, side) > 1e8 && side == 0, "a car ahead is not beside");
  expect(gapToBox(car, me, {{90, 47, 0}, 4, 1.8}, side) > 1e8 && side == 0, "nor one behind");
  expect(near(gapToRound(car, me, 100, 48, .25, side), 2 - .25 - 1.099) && side == 1, "a post");
  expect(near(gapToRound(car, me, 100 + 2.16 + .15, 48, .25, side), 2 - .2 - 1.099), "a post just past the nose");
  expect(near(gapToLine(car, me, {80, 52}, {120, 52}, side), 2 - 1.099) && side == -1, "a wall on the left");
  expect(near(gapToLine(car, me, {100, 48}, {100, 40}, side), 2 - 1.099) && side == 1, "the end of a wall");
  uint32_t s = 7;
  const auto chance = [&s](double a, double b) { s = s * 1664525u + 1013904223u; return a + (b - a) * (s >> 8) / 16777216.0; };
  double worst = 0;
  int seen = 0;
  for (int i = 0; i < 2000; ++i) {
    const Pose p{chance(-9000, 9000), chance(-9000, 9000), chance(-3, 3)};
    const Box q{{p.x + chance(-6, 6), p.y + chance(-6, 6), chance(-3, 3)}, chance(.5, 6), chance(.4, 2.5)};
    int a = 0, b = 0;
    const double g = gapToBox(car, p, q, a), h = sampled(car, p, q, b);
    if (!b) { expect(!a || g < 1e8, "beside or not"); continue; }
    if (a == b) { ++seen; worst = std::fmax(worst, std::fabs(g - h)); }
    else expect(g < 0, "the side only matters when it touches the middle line");
  }
  expect(seen > 800 && worst < 0.02, "2000 turned boxes against their outline point by point");
  std::printf("%d turned boxes, largest difference %.4f m (points are 1 cm apart)\n", seen, worst);

  for (int b = 1; b < 14; ++b) for (int v = 0; v < 90; v += 5) {
    const Beside k = static_cast<Beside>(b);
    if (k == Beside::Crossing) continue;
    const GapNeed n = gapNeed(k, v), m = gapNeed(k, v + 5);
    expect(n.want > n.least && m.least > n.least && m.want >= n.want, "more speed needs more room");
    expect(near(speedForGap(k, n.least), v, 1e-6), "and the way back");
  }

  const City nowhere;
  const SideGap none;
  double t = 100;
  {
    Clearance c(nowhere);
    hold(c, t, 60, 7, none, gap(Beside::Parked, .05, 7));
    expect(c.tips().empty(), "silent at walking pace, however narrow");
    hold(c, t, 60, 30, none, gap(Beside::Parked, .45, 30));
    expect(c.tips().empty(), "45 cm to parked cars at 30 km/h is close, not too tight");
    hold(c, t, .2, 45, none, gap(Beside::Parked, .40, 45));
    expect(c.tips().empty(), "a fifth of a second is not worth a word");
    SideGap left; left.room = 1;
    hold(c, t, 3, 45, left, gap(Beside::Parked, .40, 45));
    expect(c.tips().size() == 1 && c.tips()[0].text == "Slow down or move left: 40 cm to the parked cars." && !c.tips()[0].law, "one short tip");
    hold(c, t, 30, 45, left, gap(Beside::Parked, .40, 45));
    expect(c.tips().size() == 1, "and a pause");
    hold(c, t, 20, 45, left, gap(Beside::Parked, .40, 45));
    expect(c.tips().size() == 2, "again when it goes on");
    const ClearanceReport r = c.report();
    expect(r.right.any && near(r.right.metres, .40) && !r.left.any && r.tightSeconds > 50 && r.advice == 2 && r.law == 0, "the numbers of the drive");
    std::printf("%s\n", r.text().c_str());
  }
  {
    Clearance c(nowhere);
    hold(c, t, 3, 45, gap(Beside::Oncoming, .2, 45), gap(Beside::Parked, .3, 45));
    expect(c.tips().size() == 1 && c.tips()[0].text == "Slow down: 20 cm on the left, 30 cm on the right.", "tight on both sides: only slower helps");
    Clearance d(nowhere);
    hold(d, t, 9, 45, gap(Beside::SameWay, .1, 45, 1, 1), none);
    expect(d.tips().empty(), "a car that drives beside the learner is not the learner's mistake");
  }
  const auto cyclist = [&](Clearance::Country country, double metres, double kmh, bool line, bool over, double closing = 20) {
    Clearance::Options o;
    o.country = country;
    Clearance c(nowhere, o);
    hold(c, t, 2, kmh, none, gap(Beside::Cyclist, metres, kmh, 5, closing), line, over);
    return c.tips().empty() ? 0 : c.tips()[0].law ? 2 : 1;
  };
  using Country = Clearance::Country;
  expect(cyclist(Country::Italy, 1.4, 30, false, false) == 2 && cyclist(Country::Italy, 1.6, 30, false, false) == 0, "Italy: 1.5 m");
  expect(cyclist(Country::Portugal, 1.4, 30, true, true) == 2, "Portugal: 1.5 m");
  expect(cyclist(Country::Romania, 1.4, 30, true, true) == 0 && cyclist(Country::Romania, 1.4, 30, true, false) == 2, "Romania: over the line, no metres");
  expect(cyclist(Country::Romania, .7, 30, false, false) == 1, "Romania without a line: advice only");
  expect(cyclist(Country::Italy, 1.4, 30, false, false, 1) == 0, "riding along behind each other is not passing");

  // The square with traffic: with and without the watcher the drive is the same, bit for bit.
  if (argc > 1) {
    std::ifstream in(std::string(argv[1]) + "/bucuresti.json", std::ios::binary);
    const std::string text((std::istreambuf_iterator<char>(in)), {});
    City city;
    std::string error;
    expect(city.load(text, error), "the square loads");
    SimOptions o = findLesson("b1")->options(4, 11);
    o.autoDrive = true;
    Sim a(city, o), b(city, o);
    Clearance c(city);
    bool same = true;
    for (int i = 0; i < 60 * 60; ++i) {
      a.step(); b.step(); c.step(b);
      same &= a.player().x == b.player().x && a.player().v == b.player().v && a.rngState() == b.rngState() && a.log().size() == b.log().size();
    }
    expect(same, "watching changes nothing");
  }
  std::printf(failures ? "%d checks failed\n" : "all checks passed\n", failures);
  return failures ? 1 : 0;
}
