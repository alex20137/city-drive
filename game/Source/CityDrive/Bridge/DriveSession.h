// Runs one drive on the engine-independent core and prepares what the renderer needs: interpolated poses,
// stable instance slots, signal states and text. No engine types, so it can be tested without Unreal.
#pragma once

#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

#include "Bridge/CityCoords.h"
#include "citydrive/CityFile.h"
#include "citydrive/Clearance.h"
#include "citydrive/Lessons.h"
#include "citydrive/Life.h"
#include "citydrive/Sim.h"

namespace citybridge {

// One entry per imported vehicle. A tram is drawn as five sections, which follow its track one by one.
enum class Model : uint8_t { Hatchback, Saloon, Estate, Suv, Taxi, Van, Bus, Scooter, Bike, TramFront, TramMiddle, TramPower, TramRear,
                             HatchOld, City, SaloonOld, EstateNew, Crossover, TaxiMilan, VanSmall, Lorry, Trolleybus, ScooterBox, Box, Count };
constexpr int kModels = static_cast<int>(Model::Count);
const char* assetName(Model m);  // file name in unreal/import/assets without .glb; "" for Box

struct Colour { float r = 0, g = 0, b = 0; };  // linear
Colour paint(Model m, double pick, bool milan = false);  // pick is Actor::colour

struct Placement { Vec3 cm; double yawDeg = 0, pitchDeg = 0, rollDeg = 0; };  // nose up and right side down are positive, as in Unreal

struct VehicleView {
  int id = 0;
  Model model = Model::Box;
  int slot = 0;            // instance index within the model. Fixed for the life of the vehicle
  bool fresh = false;      // first time this vehicle uses the slot: no motion since the last frame
  Placement at;
  double travelled = 0;    // metres, for wheel spin
  Colour paint;
  float own = 0;           // the city (0 Bucharest, 1 Milan) plus 0 to 0.98 of its own: plate, dirt
  bool braking = false, left = false, right = false;  // lamps, blinking already applied
  double length = 4, width = 1.8, height = 1.5;       // metres, for Box
};

struct PersonView { int id = 0, slot = 0; Placement at; Colour coat; bool walking = false; double stride = 0; };

struct EgoView {
  Placement at;
  double speedKmh = 0, travelled = 0;
  double steeringWheelRad = 0;  // right positive
  double roadWheelRad = 0;      // right positive
  double throttle = 0, brake = 0;
  bool braking = false, reverse = false, left = false, right = false;
};

struct SignalPost { Placement at; bool mast = false; };  // foot of the pole, front towards the traffic it controls
struct SignPost { Placement at; bool stop = false; };

struct Inputs { double steer = 0, throttle = 0, brake = 0; bool horn = false; };  // steer -1 left .. 1 right

struct Message { std::string title, advice; bool law = false, slip = false, good = false, others = false; double t = 0; int speedKmh = 0; };

// A line of the "Where to?" list. Practice drives start at their own place; all others go on from where the car is.
// index -1: a street found by its name, at `to`.
struct Choice { std::string name, detail; double metres = 0; bool practice = false; int index = 0; citydrive::Vec2 to; };

struct Nav { bool valid = false; std::string text; int metres = 0; };

// What is switched on in a real city beyond the rules of its country. The hand-made square stays as it was.
struct Realism {
  bool physics = true;  // the learner's car has a body with weight, tyres and an engine
  int drivers = 2;      // the others as people: 0 off, 1 calm, 2 normal, 3 busy, 4 rough
};

class DriveSession {
 public:
  // city is the text of a square, data/clean/<city>.json, or a whole city, <city>.city, which needs zlib to unpack.
  // Returns false and says why if the drive cannot start.
  bool start(std::string_view city, const char* lessonId, int level, uint32_t seed, bool ride, std::string& error, citydrive::file::Unpack unpack = nullptr,
             std::string_view life = {}, double density = -1, const Realism& real = Realism());  // life: <city>.life, cars and people beside the traffic; density: 0 empty .. 1 noon on a weekday .. 1.5, below 0 as the level says
  bool running() const { return sim_ != nullptr; }

  // Advances by a frame. The core runs whole steps of 1/60 s; what is drawn lies between the last two
  // of them, so it is up to one step (17 ms) behind the simulation. Returns how many steps ran.
  int tick(double seconds, const Inputs& in);

  // The list of destinations on the navigation screen.
  void openChoices();
  void closeChoices() { choosing_ = false; }
  bool choosing() const { return choosing_; }
  // "What is different here", for the list screen after a change of city. from: the country of the drive before, Land::None at the first.
  const citydrive::Card& differences(citydrive::Land from) const { return citydrive::whatIsDifferent(from, land()); }
  // The same for this drive: against the country driven in before, as long as the program runs.
  const citydrive::Card& card() const { return citydrive::whatIsDifferent(from_ == land() ? citydrive::Land::None : from_, land()); }
  citydrive::Land land() const { return city_ ? city_->country().land : citydrive::Land::None; }
  void setWeather(bool wet, double sightMetres) { if (sim_) sim_->setWeather(wet, sightMetres); }
  void moveChoice(int by);
  void type(char letter);       // looks for a street by name while the list is open; '\b' takes back the last letter
  const std::string& typed() const { return typed_; }
  int choice() const { return choice_; }
  const std::vector<Choice>& choices() const { return choices_; }
  bool goToChoice();            // sets off for the chosen place; everything before it leaves the debrief
  bool driveAgain();            // the same stretch once more, from where it began
  bool standAt(double x, double y, double headingRad);  // puts the car on the nearest lane that runs this way; false if there is none
  citydrive::Vec2 goal() const { return sim_ ? sim_->destination() : citydrive::Vec2(); }
  void setPaused(bool p) { paused_ = p; }
  bool paused() const { return paused_; }

  void indicate(int dir);       // pressing the same side again switches it off
  bool toggleReverse();         // false while the car is still moving
  void toggleHazard();

  const EgoView& ego() const { return ego_; }
  const std::vector<VehicleView>& moving() const { return moving_; }
  const std::vector<VehicleView>& standing() const { return standing_; }  // parked cars
  const std::vector<PersonView>& people() const { return people_; }
  int movingSlots(Model m) const { return pools_[static_cast<int>(m)].used; }
  int standingSlots(Model m) const { return standingSlots_[static_cast<int>(m)]; }
  int peopleSlots() const { return peoplePool_.used; }
  int standingChanges() const { return standingChanges_; }  // goes up when a parked car drives off, and when the part of the city around the car moves on

  const std::string& lifeProblem() const { return lifeProblem_; }  // why the city has no cars and people of its own; empty if it has

  const std::vector<SignalPost>& signalPosts() const { return posts_; }
  citydrive::Light light(int post) const;
  const std::vector<SignPost>& signs() const { return signs_; }

  Nav nav() const;
  double limitKmh() const;
  double time() const { return sim_ ? sim_->time() : 0; }
  bool done() const { return sim_ && sim_->done(); }
  // What is to be shown now, at most one at a time. Mistakes come first and at once; what other people do is explained once and then left alone for a while.
  // Whatever is not said on the way is in the debrief.
  bool takeMessages(std::vector<Message>& out);
  std::vector<Message> debrief() const;          // everything worth talking about, in order; the same thing twice is one line
  std::string debriefSummary() const;
  const citydrive::Lesson* lesson() const { return lesson_; }
  const citydrive::Sim* sim() const { return sim_.get(); }
  // Mirror distance: left() and right() for the read-out, report().text() for the end. Null on the hand-made square.
  const citydrive::Clearance* clearance() const { return clearance_.get(); }
  void setRoadPosts(std::vector<citydrive::RoadPost> posts) { if (clearance_) clearance_->setPosts(std::move(posts)); }

 private:
  struct Pool {
    int used = 0;
    std::vector<int> free;
    int take();
    void give(int slot) { free.push_back(slot); }
  };
  struct Track {
    citydrive::Pose was, now;
    double wasDist = 0, dist = 0, wasZ = 0, z = 0;
    int slot = 0;
    Model model = Model::Box;
    bool fresh = true;
    uint64_t seen = 0;
  };
  void record();
  void settle();  // after the car was put somewhere else
  void beginStretch();
  struct Waiting { Message m; int rank = 0; double least = 0; };  // rank: 3 offence, 2 place or route, 1 advice, 0 praise; least: seconds before the same is said again
  bool words(const citydrive::Event& e, Message& m) const;
  void consider(const Message& m, citydrive::EventKind kind, citydrive::Code code);
  bool vanAhead(bool& gone) const;
  std::vector<Message> everything() const;
  void lookAround();  // what stands still near the car: parked cars, signals, signs
  void buildViews();
  Placement between(const Track& t, double f, double z = 0) const;
  void noteTram(const citydrive::Actor& a, const std::function<void(int id, Model, const citydrive::Pose&)>& section) const;

  std::unique_ptr<citydrive::City> city_;
  std::unique_ptr<citydrive::LifeFile> life_;
  std::unique_ptr<citydrive::Sim> sim_;
  std::unique_ptr<citydrive::Clearance> clearance_;
  std::size_t readTips_ = 0;
  std::vector<Waiting> waiting_;
  std::vector<std::pair<std::string, double>> said_;  // title, and when it was last shown
  Message van_;
  bool vanDue_ = false;
  double saidT_ = -99;
  int saidRank_ = 0;
  citydrive::Land from_ = citydrive::Land::None;
  const citydrive::Lesson* lesson_ = nullptr;
  bool paused_ = false, ride_ = false;
  double pending_ = 0;
  uint64_t steps_ = 0;
  Track player_;
  double wasWheel_ = 0, wheel_ = 0, wasRise_ = 0, rise_ = 0;
  std::unordered_map<int, Track> cars_, walkers_, sections_;  // sections of trams: id of the tram times 8, plus its number
  Pool pools_[kModels], peoplePool_;
  int standingSlots_[kModels] = {};
  EgoView ego_;
  std::vector<VehicleView> moving_, standing_;
  std::vector<PersonView> people_;
  std::vector<SignalPost> posts_;
  std::vector<SignPost> signs_;
  std::vector<int> postSignal_;  // which light of the city each post shows
  std::unordered_map<int, SignalPost> knownPosts_;  // finding a place at the kerb is slow, so it is done once
  std::unordered_map<int, SignPost> knownSigns_;
  std::vector<double> lightHeights_, signHeights_;  // metres above the ground, per light and sign of the city
  citydrive::Vec2 lookedAt_;
  std::size_t read_ = 0, stretch_ = 0;  // how much of the log has been shown, and where this stretch begins in it
  double stretchT_ = 0;
  int standingChanges_ = 0, choice_ = 0;
  bool choosing_ = false;
  std::vector<Choice> choices_;
  std::string typed_, lifeProblem_;
  citydrive::Pose began_;
};

// Engine fonts may lack Romanian letters; this turns UTF-8 text into plain ASCII.
std::string plainText(std::string_view utf8);

// Fog. Contrast falls to 5% at the visibility distance V (the meteorological definition), so the
// extinction per metre is ln(20) / V. Unreal's height fog lets 2^(-D/1000 * d) of the light through over
// d centimetres (exp2 is in the published shader; the 1/1000 scale is from memory and must be checked),
// that is an extinction of ln(2) * D / 10 per metre. Setting the two equal gives D = 43.2 / V.
constexpr double kLn20 = 2.995732273553991, kLn2 = 0.693147180559945;
constexpr double fogDensityForVisibility(double metres) { return kLn20 / metres * 10.0 / kLn2; }

}  // namespace citybridge
