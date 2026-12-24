// The living street: the learner's car, traffic, trams, pedestrians, local habits and the law monitor.
//
//   citydrive::City city;                       // load once, share between sims
//   std::string error;
//   if (!city.load(jsonText, error)) ...
//   citydrive::SimOptions o;
//   o.start = {20, -164}; o.startHeadingDeg = 111; o.hasDest = true; o.dest = {-191, 141};
//   o.level = 3; o.seed = 42;
//   citydrive::Sim sim(city, o);                // sim.ok() is false if there is no road at the start
//   each frame: sim.setControls(c); sim.advance(deltaSeconds);
//
// The simulation always moves in fixed steps of 1/60 s. The same city, options and control inputs
// always give the same result. The City must outlive the Sim.
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <vector>

#include "citydrive/City.h"
#include "citydrive/DetMath.h"
#include "citydrive/Life.h"
#include "citydrive/Drivers.h"
#include "citydrive/Vehicle.h"

namespace citydrive {

constexpr double kStep = 1.0 / 60.0;

enum class Kind : uint8_t { Player, Car, Taxi, Van, Bus, Scooter, Bike, Tram, Siren, Parked };
enum class Why : uint8_t { None, Signal, Sign, Box, Ped, Car, Give, Stop };  // what a driver is slowing for
enum class PedState : uint8_t { Wait, Walk, Done };  // what the legs do: stand, walk, or nowhere left to go
enum class PedStage : uint8_t { Arrive, Kerb, Cross, Leave };  // along the pavement, waiting to cross, on the road, along the pavement again

enum class EventKind : uint8_t { Law, Other, Good, Info, Slip };  // Slip: a mistake, but no offence
enum class Code : uint8_t {
  Red, Amber, Stop, Ped, Speed10, Speed40, Speed60, Wrong, Signal, Follow, Block, Horn, Tram, Tramway, Kerb, Crash,  // law
  RearEnded, Arrived, Reroute, Cleared, TrafficZone, Note,                                                           // info
  Cutin, Tail, Honk, Filter, Parked, Jay, Runner, Door, Siren,                                                       // things others did
  YieldPed, FullStop, Gap, Smooth,                                                                                   // good driving
  Arrow, LaneSignal, CutUp, GiveWay, Zebra, Missed, Between, Hesitate, Slow, Blinker, Harsh,                         // only from the coach
  Cyclist,                                                                                                           // only by the rules of a country
  Count
};
const char* name(Kind k);
const char* name(EventKind k);
const char* name(Code c);  // the short names used by the prototype's law tables, e.g. "speed10"

// Which case of the rule it was, for the words (see say() in Country.h).
enum class Case : uint8_t { Plain, Waiting, WaitingFast, PassedStopped, Estimated, Late };

enum class Hit : uint8_t { None, Wall, Pedestrian, Vehicle };

struct Event {
  double t = 0;
  EventKind kind = EventKind::Info;
  Code code = Code::Note;
  double x = 0, y = 0;  // where the learner was
  int speedKmh = 0;
  int overKmh = 0, limitKmh = 0;  // speeding only
  int step = 0;                   // speeding only: class of the country, from 0
  Case detail = Case::Plain;
  Hit hit = Hit::None;            // contact only
  Kind other = Kind::Car;         // contact with a vehicle only
  int note = -1;                  // index into City::notes(), for Code::Note
};

struct Level {
  int cars = 0, peds = 0;
  double aggression = 0;
  double every = 0;  // mean seconds between staged events; 0 means never
  std::vector<Code> events;
};
constexpr int kLevels = 5;
const Level& level(int n);  // 1 Empty, 2 Sunday, 3 Weekday, 4 Rush hour, 5 Everything

struct PathSample { double d, x, y, h; };

using RoutePtr = std::shared_ptr<const City::Route>;

// Every car-sized thing: the learner, traffic, trams, parked cars and double-parked vans.
struct Actor {
  int id = 0;
  Kind kind = Kind::Car;
  double x = 0, y = 0, h = 0, v = 0;  // pose of the centre, speed in m/s
  double z = 0;                       // height of the road under it
  double length = 4.2, width = 1.78;
  double colour = 0;                  // 0..1, for the renderer to pick a paint from
  int indicator = 0;                  // -1 left, 0 off, 1 right
  bool braking = false;
  bool hazard = false;
  bool isStatic = false;              // double-parked, never moves
  double doorOpenedAt = 0;            // parked cars: time the door opened, 0 when closed
  int side = 0;                       // parked cars: 1 right kerb, -1 left kerb
  std::vector<Pose> trail;            // long vehicles: where the front has been, so the body can bend
  std::vector<PathSample> samples;    // the path about to be driven

  // driver state
  double accel = 2, comfort = 2.6;
  const Edge* edge = nullptr;
  const Edge* came = nullptr;  // the road before this one, and how far to the side it was left
  double cameOff = 0;
  double right = 0;            // keeps to the right by this much, because somebody comes
  double s = 0;
  int lane = 0;
  double off = 0;
  std::vector<const Edge*> next;
  RoutePtr follow;
  double aggression = 0, limitFactor = 1, speedSet = 0, headway = -1, lateralRate = 1.4, bias = 0;
  double acc = 0, wait = 0, ghost = 0, tick = 0, stopFor = 0, turnAngle = 0;
  double red = 1e9, sign = 1e9, gap = 1e9, ending = 1e18;
  Why why = Why::None;
  int leadId = -1, touches = -1;
  double heldAt = -99, freeUntil = -1e18, blockedFor = 0, stuckFor = 0, goneAt = 0, bornAt = 0;
  double slipUntil = -1e18;  // whole cities only: lets itself out of a knot, past the others who stand in it
  double backing = 0, holdUntil = -99;  // metres still to back up out of a knot; waiting after it until this time
  double indicatorNext = 1e18;
  int indicatorHeld = 0;
  bool indicatorSet = false, runsRed = false, yielded = false, dead = false, atIsland = false;
  bool holds = false;  // would move over, but the learner is there
  int cutLane = -1;
  bool inLine = false, metByLearner = false, metShort = false;  // sideways, this one and the learner are in one another's way; who moved there, and without leaving room?
  double metAt = -99;
  std::shared_ptr<Actor> avoid;
  const Edge::YieldAt* stoppedAt = nullptr;
  const Edge::StopAt* servedStop = nullptr;
  double manners = 0;  // 0..1, a fixed trait: compared with the shares in Habits
};
using ActorPtr = std::shared_ptr<Actor>;

struct SignalAhead { bool valid = false; int signal = -1; double dist = 0; Light light = Light::Green; double left = 0; };

struct Player : Actor {
  double steer = 0, throttle = 0, brake = 0;  // steer -1 left .. 1 right; pedals 0..1
  bool reverse = false, horn = false;
  double wheel = 0;       // the steering angle actually reached, -1..1
  double ax = 0, yaw = 0; // acceleration in m/s2; yaw rate, positive clockwise
  double lat = 0;         // sideways position on the current edge, right positive
  double offRoad = 0;     // metres past the edge of the asphalt
  double dist = 0;        // metres driven
  double calm = 0, harsh = 0;
  double lastIndicatorAt = -99;
  bool parked = true;     // until the accelerator is first pressed the car does not creep
  SignalAhead signal;
};

struct Pedestrian {
  int id = 0;
  int crossing = -1;                 // index into City::crossings(), -1 when crossing away from a zebra
  Crossing at;                       // the line being walked
  double c = 1, s = 0;               // cosine and sine of at.h
  double u = 0, to = 0, offset = 0;  // on the road: metres across it (left of at.h positive), where the walk ends, and metres along the road
  double pace = 1.2, speed = 0;      // the usual walking speed, and the speed now
  double waitFor = 0, colour = 0;
  int side = 1;
  double dir = 1;
  PedState state = PedState::Wait;
  PedStage stage = PedStage::Arrive;
  bool bold = false, jay = false;
  bool letsGo = false;               // whole cities only: stays at the kerb for now, so that waiting cars get their turn
  double x = 0, y = 0, h = 0;
  std::vector<Vec2> path;            // the pavement still to walk, from leg on
  std::size_t leg = 0;
  int turn = 1;                      // which way along the pavement after the crossing
  double home = 0, shift = 0;        // the usual offset, and the one wanted now to get round a standing car
  double held = 0, clear = 0, look = 0, waited = 0;
  bool blocked = false;              // a standing vehicle covers the way across
};
using PedPtr = std::shared_ptr<Pedestrian>;

struct SimOptions {
  bool physics = false;        // the learner's car has a real body (see Vehicle.h). Off: exactly the prototype
  VehicleSetup vehicle;
  Ground road;                 // with physics: weather and surface everywhere, until setGround says it place by place
  Vec2 start;
  double startHeadingDeg = 0;  // anticlockwise from east
  int startLane = 0;           // 0 is the rightmost
  bool hasDest = false;
  Vec2 dest;
  int level = 3;               // 1..5
  uint32_t seed = 7;
  bool autoDrive = false;      // the careful robot drives
  double startTime = 0;        // moves the signal programme along
  int cars = -1, peds = -1;    // how many at once; -1 takes the numbers of the level
  bool keen = false;           // on the hand-made square too: the drivers as they are in a whole city. Without it the square stays bit for bit the prototype
  const LifeFile* life = nullptr;  // whole cities only: cars on the pavements, and people beside the traffic (see Life.h). Has to outlive the Sim
  double density = 0;          // whole cities only: how full the roads are, 1 is noon on a weekday. The traffic then follows the size of the roads around. 0: cars as above
  double crowd = 0;            // whole cities only, with life: how many people are about, 1 is noon on a weekday
  int stress = 0;              // the other drivers as people: 0 off, 1 calm, 2 normal, 3 busy, 4 rough rush hour (see Drivers.h)
  Manners habits = Manners::Any;
  bool coach = false;          // also watch for the mistakes the prototype did not know about (see Coach.cpp)
};

struct Controls {
  double steer = 0, throttle = 0, brake = 0; bool horn = false;
  double clutch = 0; int gear = 1; bool handbrake = false, start = false;  // only with SimOptions::physics; clutch, gear and start only with a manual gearbox
};

struct Guide {  // the next manoeuvre on the route
  bool valid = false, end = false;
  double dist = 0, angle = 0;  // angle positive left
  const Way* onto = nullptr;
  int routeIndex = 0;
};

class Sim {
 public:
  Sim(const City& city, const SimOptions& options);
  Sim(const Sim&) = delete;
  Sim& operator=(const Sim&) = delete;

  bool ok() const { return ok_; }

  // learner controls
  void setControls(const Controls& c);
  Vehicle* vehicle() { return car_.get(); }                            // null without physics
  void setRoad(const Ground& g) { road_ = g; }                         // the weather changes
  void setGround(GroundAt at, const void* with) { groundAt_ = at; groundWith_ = with; }  // kerbs, potholes, rails, puddles by place
  const Crash& crash() const { return crash_; }                        // the last impact
  void setIndicator(int dir);         // -1 left, 0 off, 1 right. Latched: it cancels itself after a turn, like a real stalk
  bool setReverse(bool reverse);      // refused (returns false) unless nearly still
  void setWeather(bool wet, double sightMetres) { wet_ = wet; sight_ = sightMetres; }  // some limits depend on it
  void setHazard(bool on) { player_->hazard = on; }
  void setAuto(bool on) { auto_ = on; }
  void standAt(double x, double y, double headingRad);  // puts the car somewhere else, at rest, and clears the spot
  bool setDestination(double x, double y);  // drive on to another place from wherever the car is. If the road leads off the map, the car is turned round first
  void setPose(double x, double y, double h) { player_->x = x; player_->y = y; player_->h = dm::wrap(h); }  // move the car, keeping its speed

  void step();                        // one fixed step of 1/60 s
  int advance(double seconds);        // whole steps for a frame of this length; returns how many ran
  double stepFraction() const { return pending_ / kStep; }  // 0..1, how far the clock is into the next step, for smooth drawing
  void autopilot();                   // sets the learner's controls as the robot would; call before step() to override some of them

  // state for the renderer and the interface
  const City& city() const { return city_; }
  Vec2 window() const { return winAt_; }                               // moves on in steps; the parked cars change with it
  double time() const { return t_; }
  const Country* rules() const { return land_; }                       // null: the prototype's own rules
  int levelNumber() const { return level_; }
  const Player& player() const { return *player_; }
  const std::vector<ActorPtr>& cars() const { return cars_; }          // moving traffic and trams
  const std::vector<ActorPtr>& parked() const { return parked_; }
  const std::vector<ActorPtr>& obstacles() const { return statics_; }  // double-parked vans
  const std::vector<PedPtr>& pedestrians() const { return peds_; }
  const std::vector<Passer>& passers() const { static const std::vector<Passer> none; return crowd_ ? crowd_->people() : none; }  // people who take no part in the traffic
  LightState signal(int index) const { return city_.light(city_.signals()[static_cast<std::size_t>(index)], t_); }
  const std::vector<Event>& log() const { return log_; }               // grows only; remember how far you have read
  const City::Route* route() const { return route_.get(); }
  Vec2 destination() const { return dest_; }
  int routeIndex() const { return ri_; }
  Guide guide() const;
  bool done() const { return done_; }                                  // arrived
  int lane() const;                                                    // the learner's lane, 0 rightmost
  const Actor* lead() const { return lead_.get(); }                    // the vehicle in front in the same lane, or null
  double leadGap() const { return leadGap_; }                          // bumper to bumper, only meaningful when lead() is set
  bool honkedAt(double& t, Vec2& at) const { t = honkT_; at = honk_; return honkT_ > -99; }
  const Drivers* drivers() const { return drivers_.get(); }  // null when off; drivers()->events() grows only, like log()
  int badCount() const { return bad_; }
  int goodCount() const { return good_; }
  uint32_t rngState() const { return rng_.state(); }

  // Where the body of a long vehicle is: points about 2.6 m apart from tail to nose.
  static void body(const Actor& a, std::vector<Pose>& out);

 private:
  friend struct SimInspector;  // for tests
  friend class Drivers;
  struct Staged {  // an event the director has set up
    Code code; ActorPtr car; Vec2 at; double t = 0; bool on = false; double onT = 0; bool end = false; PedPtr person;
  };
  struct RoutePoint { const Edge* e = nullptr; double s = 0; };
  struct Meet { bool on = false; double d = 0, u = 0, half = 0; };  // where a vehicle and a person's line meet; on: it is across the line now
  struct Ends { bool known = false, ok = false; double lo = 0, hi = 0; std::vector<Vec2> walk[4]; };  // of a crossing: kerb to kerb, and the pavements from there

  bool emit(EventKind k, Code c, double cooldown = 9, const Event* extra = nullptr);
  // setup and population
  void parkCars();
  void parkAlong(const Edge& e, Rng& R);
  void indexParked();
  void parkLife(const Edge& e);
  void weighTraffic();
  const Edge& anyStreet();
  void moveWindow(bool now);
  void spawn(bool first);
  ActorPtr add(Kind kind, const Edge* e, double s, int lane);
  enum class Birth : uint8_t { Unseen, Arriving, Leaving };  // the last two only before the first picture
  void addPed(Birth how);
  bool isFree(double x, double y, double r) const;
  bool personNear(double x, double y, double r) const;
  template <class F> void eachParkedNear(double x, double y, F&& f) const;
  Actor* carById(int id) const;
  // traffic
  double extend(Actor& c, double need);
  PathSample ahead(const Actor& c, double d) const;
  template <class F> void along(const Actor& c, double max, F&& f) const;
  void think(Actor& c, double dt);
  bool lets(const Actor& c, const Edge& e, double s) const;
  bool touching(const Actor& c, double mx, double my, bool rub);
  bool pedBehind(const Actor& c, double d, double r) const;
  bool canBackUp(const Actor& c);
  bool mustBackUp(const Actor& c);
  struct Turn { int crossing; double since, last; };
  bool peopleMayGo(const Pedestrian& q);
  std::vector<Turn> turns_;
  double knotAt_ = 0, robotPush_ = 0, robotBack_ = 0;
  void loosen();
  static bool queueAhead(const Actor& c, const Actor& o);
  bool inQueue(const Actor& c) const;
  bool inKnot(const Actor& c) const;
  void getRound(Actor& c);
  double meetRight(const Actor& me, const Edge& e, double s, double base) const;
  double learnerGap(const Actor& c, double x, double y, double h) const;
  void move(Actor& c, double dt);
  // street life
  void walk(double dt);
  void layRails();
  bool byRails(double x, double y) const;
  bool pavement(double x, double y, double room) const;
  void stroll(double x, double y, double h, int steps, std::vector<Vec2>& out) const;
  double kerb(const Crossing& at, double c, double s, double side, double most) const;
  const Ends& ends(int crossing);
  bool inSight(double x, double y) const;
  double fromLearner(double x, double y) const;
  bool roundLearner(Pedestrian& q, double& want) const;
  bool amble(Pedestrian& q, double dt) const;
  double swing(const Actor& v, double x, double y) const;
  bool dodge(Pedestrian& q, double dt);
  static bool meetPath(const Actor& v, const std::vector<PathSample>& S, const Pedestrian& q, Meet& m);
  static bool meetBody(const Pose& a, double back, double front, double width, const Pedestrian& q, Meet& m);
  bool meetNow(const Actor& v, const Pedestrian& q, Meet& m);
  bool mayStart(Pedestrian& q);
  double wayRound(const Pedestrian& q);
  bool fullBeside(const Pedestrian& q, double way);
  int mustHold(const Pedestrian& q);
  void leaveKerb(Pedestrian& q);
  bool jaywalk();
  RoutePoint playerPath(double d) const;
  void direct(double dt);
  bool fire(Code k);
  void events();
  // learner
  void drive(double dt);
  bool learnerCame(const Actor& o) const;
  void contact();
  void predict();
  // law monitor
  void watch(double dt);
  void countryRules(double dt, const Edge& e, double hd);
  void passedZebra(int crossing);
  void coach(double dt);
  bool turnRound(double x, double y);
  bool paintLies(double x, double y) const;
  template <class F> void pathAhead(double max, F&& f) const;
  bool pedClose() const;
  // robot
  int arrowLane() const;
  bool robotPath(double d, Pose& out) const;
  double robotFar() const;
  double kerbFrom() const;
  void robotPast(double dt);
  bool robotOut(double& steer) const;  // wedged in beside somebody: which way do the wheels have to point so that no gap gets smaller?
  struct Robot { enum Why : uint8_t { Free, Signal, Sign, Ahead, Give, Box, Person, Foresee, Gap, Van }; Why why = Free; int who = -1; };
  double robotRun(int lane) const;
  void robotLanes(double dt, double& slower, double& stay);
  double robotHold(double queue) const;
  bool robotRoom(double off, double& slower) const;
  void robotForesee();
  bool robotSafe(double u, double margin, int& who) const;
  void autopilot(double dt);
  void autopilotPlain(double dt);

  int routeFind(const Edge* e, int from) const;
  bool findRoute(const Edge& e, double s, City::Route& out) const;
  struct Stuck { double x = 0, y = 0, t = -1e9; } stuck_[2];
  bool stillThere() const;
  double onRouteAt_ = -1e9;
  double forkAt_ = -1e9;  // P.dist where it last left a piece of road from which there was more than one way on
  City::Steps missed_;  // turns of the way that were not made on this trip

  const City& city_;
  const Level* cfg_;
  Level own_;                      // the level with the events of the country
  const Country* land_ = nullptr;  // whose rules the learner is judged by and whose habits the others have
  bool wet_ = false;
  double sight_ = 1e9;
  Rng rng_;
  const bool keen_;  // everything the prototype did not have: always in a whole city
  std::unique_ptr<Drivers> drivers_;
  bool ok_ = false, auto_ = false, done_ = false;
  int wantCars_ = 0, wantPeds_ = 0;
  const LifeFile* life_ = nullptr;
  std::unique_ptr<Crowd> crowd_;
  double density_ = 0;
  std::vector<double> pull_;  // per edge of the window: how much traffic it draws, added up
  int level_ = 3, nextId_ = 1, bad_ = 0, good_ = 0;
  double t_ = 0, pending_ = 0;
  std::shared_ptr<Player> player_;
  Vec2 aside_{0, 0};  // the last answers of touching()
  int heldBy_ = -1;
  std::vector<ActorPtr> cars_, statics_, parked_, nearby_;
  std::size_t nearbyCars_ = 0;  // nearby_ is the learner, then this many cars in id order, then the obstacles
  CellGrid<ActorPtr> parkedGrid_;
  CellGrid<Vec2> rails_;        // a point every metre along the tram lines
  std::vector<PedPtr> peds_;
  std::vector<std::vector<Pedestrian*>> crossingPeds_;  // waiting at the kerb or crossing
  std::vector<Pedestrian*> onRoad_;                     // everybody who is crossing, also away from a zebra
  std::vector<Ends> ends_;
  std::vector<Event> log_;
  std::vector<double> cooldown_;
  bool hasDest_ = false;
  Vec2 dest_;
  RoutePtr route_;
  City::Field field_;  // the way to the destination from everywhere; only in a whole city
  int ri_ = 0;
  double offRouteFor_ = 0;
  // the part of the city that is alive: everything within reach of the learner, by index in rising order. In a city
  // small enough to be all in reach it never changes, and every loop runs exactly as it did over the full lists.
  City::Around win_;
  Vec2 winAt_;
  std::vector<int64_t> pulledOut_;  // parked cars that drove off, so that they are not there again on the way back
  // director
  double pedsNear_ = 0;
  int crossingsNear_ = 0;
  double nextEvent_ = 1e9, cutTry_ = 0, sirenT_ = -99;
  bool wantCut_ = false;
  Code lastEvent_ = Code::Count;
  std::vector<Staged> staged_;
  double tramT_ = 6;
  double honkT_ = -99;
  Vec2 honk_;
  // monitor
  double cutT_ = -99, danger_ = -99, hitT_ = -99, hornT_ = -99, noteT_ = -99, leadT_ = -99, cancelIndicatorAt_ = 0;
  double overFor_ = 0, wrongFor_ = 0, waitGreen_ = 0, followFor_ = 0, jamFor_ = 0, boxFor_ = 0, turned_ = 0;
  bool wasInBox_ = false, boxQueue_ = false;
  double movedAt_ = -99;
  SignalAhead signalWas_;
  struct { int signal = -1; double dist = 0, v = 0; } amber_;
  std::vector<double> yieldMin_, yieldSeen_;
  const Edge* turnEdge_ = nullptr;
  ActorPtr lead_;
  double leadDist_ = 0, leadGap_ = 0;
  int leadWas_ = -1;
  bool hornWas_ = false, zoneTold_ = false;
  bool sett_ = false;
  std::vector<char> noteTold_;
  // country rules
  std::vector<double> waitSeen_;   // by crossing: when somebody waited there and the learner could still stop gently
  std::vector<int> waitWho_;
  struct { bool on = false; double h = 0, left = 0; } arrow_;  // drove on at red beside a green arrow: only to the right
  double blinkOn_[2] = {-1e9, -1e9}, blinkLast_[2] = {-1e9, -1e9}, turnedAt_ = -1e9;  // metres driven when the signal went on and was last on, right and left; and at the last turn
  double honks_[2] = {-99, -99};
  // coach
  struct Coach {
    const City::Route* route = nullptr;
    const Edge* edge = nullptr;
    const Edge* from = nullptr;  // the edge before it
    bool fresh = true, along = false;
    double turnDist = 1e9, arrowFor = 0, arrowHeading = 0, laneFor = 0, signalledAt = -99, movedAt = -99, enteredAt = -99;
    double between = 0, zebra = 0, green = 0, slow = 0, blinking = 0, hard = 0, settle = 0;
    int lane = 0, newLane = 0, last = 0;
    std::string arrow;
  } coach_;
  void driveBody(double dt);
  static Ground under(double x, double y, const void* sim);
  std::unique_ptr<Vehicle> car_;
  Controls pedals_;
  Ground road_;
  GroundAt groundAt_ = nullptr;
  const void* groundWith_ = nullptr;
  Crash crash_;
  double shownV_ = 0, shownH_ = 0, shownX_ = 0, shownY_ = 0;
  bool atKerb_ = false;
  bool coaching_ = false;
  // robot
  int robotLane_ = 0;
  const Edge* robotEdge_ = nullptr;
  const void* robotStopped_ = nullptr;
  double robotBias_ = 0, robotWait_ = 0, robotAsk_ = 0;
  double robotLate_ = 0, robotBox_ = 0, robotEase_ = 0, robotRight_ = 0, robotYield_ = 0, robotAmber_ = 0, robotShy_ = 0, robotAside_ = 0, robotReach_ = 1e9, robotSlip_ = 0, knotFor_ = 0, knotX_ = 0, knotY_ = 0, knotH_ = 0;
  Vec2 robotAway_;     // from the ideal line to where the car is
  Robot robotWhy_;     // what holds it back now
  int robotTurn_ = 0;  // the way it signals for a change of lane
  static constexpr int kForesee = 12;
  struct Foreseen { double r = 0; int parts = 0, id = 0; std::vector<Pose> at; };  // parts points for each moment, tail to nose
  std::vector<Foreseen> foreseen_;
  std::vector<PathSample> line_;
  // scratch, kept to avoid allocating every step
  std::vector<Pose> bodyScratch_;
  std::vector<PathSample> robotSamples_;
  std::vector<PathSample> robotClose_;  // parts of the vehicles close by. d: half their width, h: how fast they go my way
  std::vector<Pose> robotParked_;  // h: the number of the car
};

}  // namespace citydrive
