// Other drivers who behave like people. Off unless SimOptions::stress is above 0; then nothing here runs and nothing changes.
//
// Every driver gets a character from the seed and its own number: how hard it pushes, how late it reacts, how long it waits before it honks,
// how much room it wants. On top of the traffic rules (Traffic.cpp) it then moves off late, dreams at a green light, brakes a little late, creeps
// at a junction, takes a priority that is not its own, or stops and waves the learner through.
// Drivers::direct stages what a learner fears. Rule for all of it: at the moment something starts, a learner who needs 1.5 s to react and then
// brakes with 3 m/s2 can still stop. If that is not so, it does not start.
#pragma once

#include <cstdint>
#include <memory>
#include <vector>

#include "citydrive/DetMath.h"

namespace citydrive {

struct Actor;
struct Edge;
struct Way;
class Sim;
enum class Kind : uint8_t;

enum class Manners : uint8_t { Any, Bucharest, Milan, Lisbon };  // which local habits (docs/COUNTRY_RULES.md); only what that paper lists differs
enum class Nature : uint8_t { Careful, Ordinary, Dreamer, Courteous, Hurried, Pushy };
enum class Act : uint8_t {
  Honk,          // see Reason
  Wave,          // stops and lets the learner go first. The learner still has to look for the others
  TookPriority,  // goes although the learner has priority
  CutIn, Scooter, Bus, Taxi, DropOff, DoublePark,  // staged: a car cuts in, a scooter passes on the right, a bus pulls out, a taxi pushes, a car stops to let somebody out, a van stands in the way
  Dream          // did not see that it is green
};
enum class Reason : uint8_t { None, Green, FreeJunction, Slow, Stands, WaitsForPerson, WaitsForTraffic };
const char* name(Nature n);
const char* name(Act a);
const char* name(Reason r);

struct DriverEvent {
  double t = 0;
  Act act = Act::Honk;
  Reason reason = Reason::None;
  int who = 0;                // Actor::id
  Kind kind{};
  Nature nature = Nature::Ordinary;
  double x = 0, y = 0;        // where that vehicle was: where the horn is heard
  bool atLearner = false;
  bool learnerIsRight = false;  // honked at although waiting is right. Never tell the learner to go
  double need = 0;            // m/s2 the learner had to brake with, after 1.5 s to react, when it started; 0: no need to brake
  const Way* street = nullptr;
};

struct Mind {
  int id = 0;
  Nature nature = Nature::Ordinary;
  double react = 0.8;     // seconds to move off
  double lag = 0.3;       // seconds before it brakes for something that is still far enough
  double patience = 5;    // seconds before it honks
  double care = 0;        // extra seconds of gap it wants at a junction
  double dream = 0;       // chance to miss a green light
  bool pushes = false;    // takes a priority that is not its own, where that is safe
  // now
  double go = -1, lagUntil = -1, was = 0, crept = 0, waiting = 0, honkedAt = -99, took = -99, seen = -99;
  uint8_t from = 0;
  int8_t drop = 0;        // 1: is stopping to let somebody out, 2: stands
  int tookFrom = -1;
};

class Drivers {
 public:
  Drivers(int stress, Manners habits, uint32_t seed);
  // called from the simulation
  void born(Actor& c);
  double care(const Actor& c) const;
  bool gives(Sim& s, Actor& c, const Actor& o, double mine, double his, double ti, double tj, double cross, bool give);
  double lets(Sim& s, Actor& c);        // metres to where it stops to let the learner go, or 1e9
  void temper(Sim& s, Actor& c);        // after the decision: late, dreaming, creeping
  void step(Sim& s, double dt);         // honking, and what is staged
  void direct(Sim& s, double dt);       // instead of Sim::direct

  bool mayCut(Sim& s, Actor& c, double front, double age);  // now across in front of the learner?
  static double pullOut(double v) { return v * 1.5 + v * v / 6 + 5.5; }  // how far ahead a parked car may pull out, centre to centre

  const std::vector<DriverEvent>& events() const { return events_; }
  const Mind* mind(int id) const;
  void hurry(double seconds) { every_ = seconds; next_ = dm::mn(next_, seconds); }  // for tests: mean seconds between staged situations

  // What a learner at this speed has to brake with (m/s2), after 1.5 s, for something that stands gap metres ahead. 99: no longer possible
  static double need(double v, double gap);

 private:
  Mind* find(int id);
  bool start(Sim& s, Act a);
  bool bus(Sim& s);
  bool scooter(Sim& s);
  bool taxi(Sim& s, bool only);
  bool dropOff(Sim& s);
  void tell(Sim& s, const Actor& c, Act a, Reason r = Reason::None, bool atLearner = true, bool right = false, double need = 0);
  void honking(Sim& s, double dt);
  void beside(Sim& s, double dt);

  int stress_;
  Manners habits_;
  uint32_t seed_;
  Rng rng_;
  std::vector<Mind> minds_;  // in the order of their numbers
  std::vector<DriverEvent> events_;
  double every_ = 30, next_ = 14, tick_ = 0, swept_ = 0;
  Act last_ = Act::Honk;
  // the learner
  double still_ = 0, slow_ = 0, held_ = 0;
  Reason reason_ = Reason::None;
  bool right_ = false;

  int waver_ = -1;
  double waveUntil_ = -99, waveNext_ = 0, honkNext_ = 0, streetNext_ = 0;
  // staged
  std::shared_ptr<Actor> bus_, taxi_;
  double busBias_ = 0, busAt_ = 0, busSignal_ = -1, taxiAt_ = 0;
  bool taxiPast_ = false;
};

}  // namespace citydrive
