// Mirror distance: how much air is left between the tips of the learner's mirrors and whatever is beside the car, and whether that is
// enough for the speed. It only watches a Sim: no random numbers, and nothing it does can change a drive.
// The gaps wanted are ADVICE of this program, except where a Tip says law (passing a cyclist; docs/COUNTRY_RULES.md, row 10).
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "citydrive/Lessons.h"
#include "citydrive/Sim.h"

namespace citydrive {

// The learner's car as it is drawn (import/assets/ego_car.glb), metres from the middle of the car. The simulation itself uses a slightly smaller one.
struct CarShape { double front = 2.16, back = 2.14, half = 0.915, mirrorHalf = 1.099; };

enum class Beside : uint8_t { None, Parked, Standing, SameWay, Oncoming, Crossing, Cyclist, Scooter, Tram, Walker, PersonOnRoad, Post, Wall, Kerb };
enum class Tone : uint8_t { None, Good, Close, Tight };  // for the read-out: nothing there, green, yellow, red
const char* name(Beside b);

// The gap in metres: under least is too tight for the speed, from want up is comfortable.
struct GapNeed { double least = 0, want = 0; };
GapNeed gapNeed(Beside b, double kmh);
double speedForGap(Beside b, double metres);  // the highest speed, km/h, at which this gap is not too tight

struct Box { Pose at; double length = 0, width = 0; };
// From the line through the mirror tip, along the car, to the nearest part of the thing that lies between the car's nose and its tail.
// side: 1 right, -1 left, 0: nothing beside the car. Negative: it reaches past the tip.
double gapToBox(const CarShape& car, const Pose& me, const Box& box, int& side);
double gapToRound(const CarShape& car, const Pose& me, double x, double y, double radius, int& side);
double gapToLine(const CarShape& car, const Pose& me, Vec2 a, Vec2 b, int& side);

struct SideGap {
  Beside kind = Beside::None;
  double metres = 1e9;
  double least = 0, want = 0;
  double closing = 0;      // km/h by which the learner passes it; negative: it passes the learner
  bool his = false;        // it came past the learner by itself, so the gap is not the learner's doing
  int id = 0;              // of the Actor or Pedestrian, 0 for the rest
  Tone tone = Tone::None;
  double kerb = 1e9;       // from the side of the body to the edge of the asphalt, negative past it
  double room = 0;         // metres to this side before the car leaves its lane or something is too near
};

struct Tip {
  double t = 0, x = 0, y = 0, heading = 0, kmh = 0, closing = 0, metres = 0, least = 0;
  int side = 0;            // 1 right, -1 left
  Beside kind = Beside::None;
  bool law = false;        // breaks a rule of the country. Otherwise it is advice
  std::string text;
};

struct Tight { bool any = false; double metres = 1e9, least = 0, kmh = 0, closing = 0, t = 0, x = 0, y = 0, heading = 0; int side = 0, id = 0; Beside kind = Beside::None; };

struct ClearanceReport {
  Tight left, right;            // the smallest gap on each side while driving (kerbs not counted)
  double metres = 0, seconds = 0, tightSeconds = 0;  // seconds: at more than 10 km/h
  double tightShare() const { return seconds > 0 ? tightSeconds / seconds : 0; }
  int trend = 0;                // 1 better towards the end, -1 worse, 0 the same or too short a drive to say
  double firstHalf = 0, secondHalf = 0;              // share of time too tight
  int advice = 0, law = 0;
  std::vector<Tight> worst;     // the tightest moments for their speed, at most ten, tightest first
  std::string text() const;     // two or three plain sentences for the end of the drive
};

struct RoadPost { double x = 0, y = 0, radius = 0.1, z = 0; };
double postRadius(uint8_t thing);  // of a citystream::Tree by its kind (streetgen::Thing); 0: nothing a mirror could hit

class Clearance {
 public:
  enum class Country : uint8_t { Unknown, Romania, Italy, Portugal };
  struct Options { CarShape car; Country country = Country::Unknown; bool speak = true; };  // Unknown: by the name of the city

  explicit Clearance(const City& city) : Clearance(city, Options()) {}
  Clearance(const City& city, const Options& options);

  void setPosts(std::vector<RoadPost> posts);  // lamps, trees and sign posts near the car. The core does not know them; the picture does
  void step(const Sim& sim);                   // once after every Sim::step()
  void restart();                              // a new drive: forgets tips and numbers

  // What the dashboard draws.
  const SideGap& left() const { return side_[0]; }
  const SideGap& right() const { return side_[1]; }
  const std::vector<Tip>& tips() const { return tips_; }  // grows only; remember how far you have read
  ClearanceReport report() const;

  // The decision alone, for a moment that is already measured. step() ends here.
  struct Moment { double t = 0, x = 0, y = 0, heading = 0, v = 0, dt = 0; bool turning = false, reverse = false, passingLine = false, hasLine = false; };
  void judge(const Moment& m, const SideGap& left, const SideGap& right);

 private:
  struct Line { Vec2 a, b; };
  void gather(const Sim& sim);
  void take(double metres, int side, Beside kind, int id, double closing, double kmh, bool his = false);
  void say(const Moment& m, const SideGap& s, int side, bool law);
  void note(const Moment& m, const SideGap& s, int side);

  const City& city_;
  Options options_;
  CellGrid<int> blocks_;          // buildings by the squares they touch
  std::vector<RoadPost> posts_;
  // near the car, gathered again every few metres
  std::vector<Line> walls_;
  std::vector<RoadPost> nearPosts_;
  std::vector<ActorPtr> nearParked_;
  Vec2 gathered_{1e18, 1e18};
  double gatheredT_ = -1e9;
  std::vector<Pose> body_;
  SideGap side_[2];
  // the tips
  std::vector<Tip> tips_;
  double held_[2] = {0, 0}, saidT_ = -1e9, lastT_[2][14] = {};
  Beside heldKind_[2] = {Beside::None, Beside::None};
  int lawId_ = 0;
  // the numbers
  struct Piece { double seconds = 0, tight = 0; };
  std::vector<Piece> pieces_;     // of 200 m
  struct Passer { int id = 0; double t = 0; bool his = false; };
  std::vector<Passer> passers_;   // moving vehicles beside the car, and who came to whom
  Tight least_[2], now_[2];
  std::vector<Tight> worst_;
  double metres_ = 0;
};

// Narrow streets for practice. They lie outside the hand-made squares, so they need the whole-city files.
const Lesson* clearanceLessons(int& count);
const Lesson* findClearanceLesson(const char* id);

}  // namespace citydrive
