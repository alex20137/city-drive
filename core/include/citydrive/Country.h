// The rules of the road of one country, as far as docs/COUNTRY_RULES.md confirms them, and next to them, strictly apart, how the other
// drivers behave there. Nothing in Habits is ever a reason to call something allowed.
// Numbers marked "choice" have no source; they are settings of the game and are never spoken of as law.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace citydrive {

enum class Code : uint8_t;
struct Event;

enum class Land : uint8_t { None, Romania, Italy, Portugal, Count };
enum class Waiting : uint8_t { Advice, Offence };                    // driving past somebody who waits at a zebra without lights
enum class TramSide : uint8_t { Either, Right };                     // passing a tram that stands at a stop without an island
enum class TramPass : uint8_t { RightUnlessNoRoom, LeftAsUsual };    // passing a tram that moves, in a street with two directions
enum class Ring : uint8_t { InsideFirstBySign, EntrySign, InsideFirst };  // who goes first at a roundabout
enum class Horn : uint8_t { WarningAllowed, DangerOnly };            // in town

struct Habits {  // the others. Values for level 3; the doc says which of them were measured
  double waitsAtZebra = 1, waitsBetween = 1;  // share of drivers who let somebody at the kerb go first: near a junction, and away from it
  double noIndicator = 0;                     // share who turn without signalling
  double slowStreets = 1;                     // speed factor where the limit is 30 or less
  double car = 0.62, taxi = 0.08, van = 0.09, scooter = 0.15;  // shares of the traffic; the rest are buses
  double filterSpeed = 0;                     // m/s, the most a scooter does past a learner who stands; 0: as fast as it likes
  std::vector<Code> events[5];                // what the director stages at each level; a code twice weighs double
};

struct Country {
  Land land = Land::None;
  const char* name = "";
  // limits without a sign, km/h
  int town = 50, road = 90, mainRoad = 0, motorway = 0;
  double alcohol = 0, alcoholNovice = 0;  // grams per litre of blood
  // speeding. Steps are the upper ends of the classes; the last one is open
  double allowance = 0, allowanceShare = 0;
  int slipBelow = 0;                      // over by less than this: advice, no offence
  std::vector<int> stepsTown, stepsOutside;
  int farStep = 2;                        // from this class on "far over"
  // people and trams
  Waiting waiting = Waiting::Advice;
  int waitingMaxKmh = 0;                  // somebody waits, one lane each way: not faster than this. 0: no number
  TramSide tramStop = TramSide::Right;
  TramPass tramMoving = TramPass::LeftAsUsual;
  bool tramTurningLeftWaits = false;      // at a junction without signs and lights
  Ring ring = Ring::EntrySign;
  bool rightFirst = true;                 // no signs, no lights
  // the driver
  Horn horn = Horn::DangerOnly;
  double signalMetres = 0;                // signal at least this far before a turn in town; 0: no number in the law
  double cyclistMetres = 0;               // 0: the car has to cross the line of its lane instead
  bool dippedByDayInTown = false;
  double amberSeconds = 3;                // choice
  const char* phone = "Hands-free only.";
  const char* yellow = "Stop if you safely can.";
  Habits habits;
};

const Country& country(Land land);
Land landOf(std::string_view cityName, double lat, double lon);  // lat = lon = 0: only the name counts

// How much too fast is this, by the law of the country?
struct Speeding { enum What : uint8_t { Fine, Advice, Offence } what = Fine; int step = 0; bool far = false; };
Speeding speeding(const Country& c, double kmh, double limit, bool limitKnown);
// The limit that holds in this weather. sight: metres
double limitIn(const Country& c, double limit, bool wet, double sight);

// What the coach says about an event of the learner's own driving. False: the country has nothing to add, use the general words.
// penalty is empty where the document does not confirm an amount.
struct CountryText { const char* title = ""; const char* advice = ""; const char* penalty = ""; };
bool say(const Country& c, const Event& e, CountryText& out);

// "What is different here": shown when the player changes city. from == Land::None: the first drive.
struct Card { const char* title; std::vector<const char*> lines; };
const Card& whatIsDifferent(Land from, Land to);

}  // namespace citydrive
