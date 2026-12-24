// Three country profiles. Source of every rule, number and amount: docs/COUNTRY_RULES.md, where what is not confirmed is marked;
// such points are left out here. "choice" = invented for the game.
#include "citydrive/Country.h"

#include <algorithm>
#include <cmath>

#include "citydrive/Sim.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

namespace {
Country noCountry() { return Country(); }

Country romania() {
  Country c;
  c.land = Land::Romania; c.name = "Romania";
  c.town = 50; c.road = 90; c.mainRoad = 100; c.motorway = 130;
  c.slipBelow = 10; c.stepsTown = c.stepsOutside = {20, 30, 40, 50, 70}; c.farStep = 4;
  c.waiting = Waiting::Advice; c.waitingMaxKmh = 30;
  c.tramStop = TramSide::Either; c.tramMoving = TramPass::RightUnlessNoRoom; c.tramTurningLeftWaits = true;
  c.ring = Ring::InsideFirstBySign;
  c.horn = Horn::WarningAllowed;
  c.signalMetres = 50;
  c.dippedByDayInTown = true;
  c.habits = {0.35, 0.35, 0.35, 1.2, 0.68, 0.10, 0.10, 0.05, 5.5, {{}, {}, {Code::Cutin, Code::Parked, Code::Jay, Code::Honk}, {Code::Cutin, Code::Tail, Code::Honk, Code::Honk, Code::Jay, Code::Jay, Code::Parked, Code::Filter}, {Code::Cutin, Code::Tail, Code::Honk, Code::Honk, Code::Jay, Code::Jay, Code::Parked, Code::Filter, Code::Runner, Code::Siren, Code::Cutin}}};  // all choice
  return c;
}

Country italy() {
  Country c;
  c.land = Land::Italy; c.name = "Italy";
  c.town = 50; c.road = 90; c.mainRoad = 110; c.motorway = 130;
  c.alcohol = 0.5;
  c.allowance = 5; c.allowanceShare = 0.05; c.stepsTown = c.stepsOutside = {10, 40, 60}; c.farStep = 2;
  c.waiting = Waiting::Offence;
  c.tramStop = TramSide::Right; c.tramMoving = TramPass::RightUnlessNoRoom;
  c.ring = Ring::EntrySign;
  c.cyclistMetres = 1.5;
  c.amberSeconds = 4;
  c.habits = {0.30, 0.30, 0.35, 1.2, 0.56, 0.06, 0.09, 0.23, 0, {{}, {}, {Code::Filter, Code::Filter, Code::Parked, Code::Parked, Code::Cutin}, {Code::Filter, Code::Filter, Code::Parked, Code::Parked, Code::Cutin, Code::Tail, Code::Honk, Code::Jay}, {Code::Filter, Code::Filter, Code::Parked, Code::Parked, Code::Cutin, Code::Tail, Code::Honk, Code::Jay, Code::Runner, Code::Siren, Code::Cutin}}};  // slow streets measured in Milan, the rest choice
  return c;
}

Country portugal() {
  Country c;
  c.land = Land::Portugal; c.name = "Portugal";
  c.town = 50; c.road = 90; c.mainRoad = 100; c.motorway = 120;
  c.alcohol = 0.5; c.alcoholNovice = 0.2;
  c.slipBelow = 5; c.stepsTown = {20, 40, 60}; c.stepsOutside = {30, 60, 80}; c.farStep = 2;
  c.waiting = Waiting::Advice;
  c.tramStop = TramSide::Right; c.tramMoving = TramPass::LeftAsUsual;
  c.ring = Ring::InsideFirst;
  c.cyclistMetres = 1.5;
  c.habits = {0.26, 0.61, 0.46, 1.2, 0.60, 0.09, 0.10, 0.13, 0, {{}, {}, {Code::Cutin, Code::Parked, Code::Filter}, {Code::Cutin, Code::Tail, Code::Honk, Code::Jay, Code::Parked, Code::Filter, Code::Runner}, {Code::Cutin, Code::Tail, Code::Honk, Code::Jay, Code::Parked, Code::Filter, Code::Runner, Code::Runner, Code::Siren, Code::Cutin}}};  // zebras and signalling counted in Portugal (not in Lisbon), the rest choice
  return c;
}
}  // namespace

const Country& country(Land land) {
  static const Country all[] = {noCountry(), romania(), italy(), portugal()};
  return all[land < Land::Count ? static_cast<std::size_t>(land) : 0];
}

Land landOf(std::string_view city, double lat, double lon) {
  if (city == "bucuresti") return Land::Romania;
  if (city == "milano") return Land::Italy;
  if (city == "lisboa") return Land::Portugal;
  if (lat > 43.6 && lat < 48.3 && lon > 21.5 && lon < 28.7) return Land::Romania;  // well inside, for a city with a name that is not known here
  if (lat > 37 && lat < 46.3 && lon > 7.7 && lon < 13.5) return Land::Italy;
  if (lat > 37 && lat < 42 && lon > -9.6 && lon < -7) return Land::Portugal;
  return Land::None;
}

Speeding speeding(const Country& c, double kmh, double limit, bool known) {
  Speeding out;
  const double raw = kmh - limit, over = raw - dm::mx(c.allowance, kmh * c.allowanceShare);
  // the needle trembles: below 5 km/h nothing is said anywhere (choice)
  if (over <= 0 || raw <= 5) return out;
  if (c.land == Land::None) { out.what = Speeding::Offence; return out; }
  const std::vector<int>& steps = limit > c.town ? c.stepsOutside : c.stepsTown;
  const double counted = c.allowance > 0 ? over : dm::round(raw);
  while (static_cast<std::size_t>(out.step) < steps.size() && counted > steps[static_cast<std::size_t>(out.step)]) ++out.step;
  out.what = !known || counted < c.slipBelow ? Speeding::Advice : Speeding::Offence;
  out.far = out.step >= c.farStep;
  return out;
}

double limitIn(const Country& c, double limit, bool wet, double sight) {
  if (c.land == Land::Romania && sight < 100) return dm::mn(limit, limit > c.town ? 50 : 30);
  if (c.land == Land::Italy && wet && limit > c.road) return dm::mn(limit, limit > c.mainRoad ? 110 : 90);
  return limit;
}

namespace {
const char* speedPenalty(Land land, const Event& e) {
  static constexpr const char* ro[] = {"2 penalty points", "3 penalty points", "4 penalty points", "6 penalty points", "Licence suspended for 90 days", "Licence suspended for 120 days"};
  static constexpr const char* it[] = {"Art. 142, 42 to 173 euros", "Art. 142, 173 to 694 euros", "Art. 142, 543 to 2,170 euros, licence suspended for 1 to 3 months", "Art. 142, 845 to 3,382 euros, licence suspended for 6 to 12 months"};
  static constexpr const char* pt[] = {"60 to 300 euros", "120 to 600 euros", "300 to 1,500 euros", "500 to 2,500 euros"};
  const int k = std::max(0, e.step);
  if (e.kind != EventKind::Law) return "";
  if (land == Land::Romania) return ro[std::min(k, 5)];
  if (land == Land::Italy) return it[std::min(k, 3)];
  return land == Land::Portugal && e.limitKmh <= 50 ? pt[std::min(k, 3)] : "";
}
}  // namespace

namespace {
bool countryWords(const Country& c, const Event& e, CountryText& out) {
  if (c.land == Land::None || (e.kind != EventKind::Law && e.kind != EventKind::Slip)) return false;
  const bool law = e.kind == EventKind::Law, ro = c.land == Land::Romania, it = c.land == Land::Italy;
  const auto three = [&](const char* a, const char* b, const char* d) { return ro ? a : it ? b : d; };
  out = {};
  switch (e.code) {
    case Code::Red:
      out = {"Red light", three("Stop behind the line. Only a flashing green arrow to the right lets you turn, after people and cars that have green.", "Stop behind the line. A green arrow frees only its own direction.", "Stop behind the line. A lit green arrow frees only its own direction."),
             three("865 to 1,081.25 lei, licence suspended for 30 days", "Art. 146, 167 to 665 euros", "120 to 600 euros, very serious offence")};
      return true;
    case Code::Amber: out = {"Amber you could have stopped for", "Stop if you safely can.", three("432.50 to 648.75 lei", "", "60 to 300 euros")}; return true;
    case Code::Stop: out = {"Stop sign without a full stop", "Wheels fully still at the line, even if nobody is coming.", three("", "Art. 145, 167 to 665 euros", "")}; return true;
    case Code::Ped:
      out.penalty = law ? three(e.detail == Case::Plain ? "1,297.50 to 1,730 lei, licence suspended for 60 days" : "", "Art. 191, 167 to 665 euros", e.detail == Case::Plain ? "120 to 600 euros, serious offence" : "") : "";
      if (e.detail == Case::PassedStopped) { out.title = "Overtook a car that had stopped at the zebra"; out.advice = "It hides whoever is crossing. Stop beside or behind it."; }
      else if (e.detail == Case::WaitingFast) { out.title = "Over 30 past somebody waiting at the zebra"; out.advice = "With one lane each way, 30 km/h is the most in town when somebody wants to cross."; }
      else if (e.detail == Case::Waiting) {
        out.title = it ? "Did not stop for somebody waiting at the zebra" : "Somebody was waiting at the zebra";
        out.advice = three("You must give way once they are on the crossing on your side. Slow down early, so that you can.", "In Italy you stop also for a person who is about to step on.", "The duty here is towards those who have started. Slow down before every crossing and be ready to stop.");
      } else { out.title = "Pedestrian not given way"; out.advice = "Slow down before the crossing and wait until they have passed."; }
      return true;
    case Code::Speed10: case Code::Speed40: case Code::Speed60:
      out.penalty = speedPenalty(c.land, e);
      out.title = !law ? "A little fast" : e.code == Code::Speed10 ? "Over the limit" : e.code == Code::Speed40 ? "Well over the limit" : "Far over the limit";
      out.advice = e.detail == Case::Estimated ? "No limit is recorded for this road. Drive by the signs you see." : "Watch the limit on the display.";
      return true;
    case Code::Wrong: out = {"Against the traffic", "Stop, hazard lights on, reverse out slowly when it is clear.", ""}; return true;
    case Code::Signal:
      if (e.detail == Case::Late && ro) out = {"Signalled late", "The signal goes on at least 50 m before the turn in town, 100 m outside.", ""};
      else out = {"Turned without indicating", "Signal before you move and keep it on until you finish.", three("432.50 to 648.75 lei", "Art. 154, 42 to 173 euros", "")};
      return true;
    case Code::Follow: out = {"Close to the car in front", "The law gives no number. Two seconds is a good habit. If someone takes the gap, make a new one.", ""}; return true;
    case Code::Block: out = {"Stopped inside the junction", "Wait behind the line until your exit is clear.", three("3 penalty points, 6 where there are lights", "Art. 145, 167 to 665 euros", "")}; return true;
    case Code::Horn:
      if (!law) out = {"Horn with no danger", ro ? "A short warning before a manoeuvre is allowed here. This was not one." : "Outside town the horn is still only a warning.", ""};
      else out = {ro ? "Honked to push someone aside" : "Horn with no danger", three("One warning is allowed, pressing others is not.", "In town the horn is only for real and immediate danger.", "In town the horn is only for imminent danger. At night flash the lights instead."), three("Licence suspended for 30 days", "Art. 156, 42 to 173 euros", "60 to 300 euros")};
      return true;
    case Code::Tram: out = {ro ? "Passed a tram standing at a stop" : "Passed a standing tram on the right", three("No island here: wait behind the tram until its doors are shut and the road is clear.", "No island here: people step straight into your lane. Never pass on the right.", "No island here: do not pass on the right while people get on or off."), three("", "Art. 148, 167 to 665 euros, licence suspended for 1 to 3 months", "")}; return true;
    case Code::Tramway: out = {"Cut across a tram", "Trams cannot steer and need a long way to stop.", three("", "Art. 145, 167 to 665 euros", "")}; return true;
    case Code::Cyclist: out = {"Too close to a cyclist", three("Move over so that the car crosses the lane line, above 50 km/h by half its width. If you cannot, wait behind.", "Leave 1.5 m where the road allows. If you cannot, wait behind.", "Leave 1.5 m and slow down. If you cannot, wait behind."), ""}; return true;
    default: return false;
  }
}
}  // namespace

bool say(const Country& c, const Event& e, CountryText& out) {
  const bool any = countryWords(c, e, out);
  if (e.kind != EventKind::Law) out.penalty = "";
  return any;
}

const Card& whatIsDifferent(Land from, Land to) {
  static const Card nothing{"", {}};
  static const Card bucharest{"Bucharest: what is different here", {
      "Tram at a stop without an island: wait behind it until the doors are shut and the road is clear.",
      "Someone wants to cross at a zebra: slow to 30. Once they are on it, you must stop.",
      "Roundabout sign: cars inside go first.",
      "No signs: the car from the right goes first. A tram goes before you, unless it turns left.",
      "Flashing green arrow: you may turn right on red, after people and cars that have green.",
      "Alcohol: zero for everybody. Lights on by day, also in town."}};
  static const Card milan{"Milan: what is different here", {
      "Stop for a person waiting at the zebra, not only for one already on it.",
      "Roundabout: read the sign at the entry. Without a give-way sign, the car entering from the right goes first.",
      "Pass a moving tram on the right if there is room. At a stop without an island, never on the right.",
      "Leave 1.5 m beside a cyclist where the road allows.",
      "Horn in town: only for real danger.",
      "Area C has cameras: Monday to Friday, 7:30 to 19:30, 7.50 euros a day."}};
  static const Card lisbon{"Lisbon: what is different here", {
      "Trams go first at junctions, even from your left.",
      "Tram stopped, no island, people getting on or off: do not pass on the right.",
      "Roundabout: cars inside go first. Right lane only for the first exit; for later exits move right after the exit before yours.",
      "Someone waits at a zebra: slow down and be ready to stop. Many drivers do not.",
      "Motorbikes may use the bus lanes: check your mirror before you turn right.",
      "Leave 1.5 m beside a cyclist. Motorways are 120, with blue signs."}};
  static const Card roIt{"From Bucharest to Milan", {
      "Stop also for a person who is about to step on the zebra. In Bucharest the duty begins once they are crossing.",
      "Roundabout: read the sign at the entry. Being inside does not give priority by itself; without a sign, the right goes first.",
      "Standing tram without an island: never pass on the right. A tram that turns left goes first here too.",
      "No signs: the car from the right goes first, however small its street.",
      "The warning honk of Bucharest is an offence in a Milan street.",
      "Beside a cyclist it is 1.5 m where the road allows, not the lane line. Area C has cameras, Monday to Friday 7:30 to 19:30."}};
  static const Card roPt{"From Bucharest to Lisbon", {
      "Trams go first at junctions, even from your left and even when they turn left.",
      "A moving tram is overtaken on the left as usual; on the right only if it does not use that side.",
      "Roundabout: right lane only for the first exit. For later exits move right after the exit before yours.",
      "No signs: the car from the right goes first, however small its street.",
      "Horn in town only in imminent danger. Leave 1.5 m beside a cyclist.",
      "Motorways are 120, with blue signs; green signs are main roads. Motorbikes may use the bus lanes."}};
  static const Card itRo{"From Milan to Bucharest", {
      "Standing tram without an island: wait behind it. Passing on the left is not allowed either.",
      "Zebra: you must give way once people are crossing on your side. If one waits, slow to 30 where there is one lane each way.",
      "Roundabout with its sign: cars inside go first.",
      "No signs: the right goes first, but the class of the road counts too. A left-turning tram waits for you.",
      "Flashing green arrow: you may turn right on red, after people and cars that have green.",
      "Alcohol: zero for everybody. Lights on by day, also in town. Signal at least 50 m before a turn."}};
  static const Card itPt{"From Milan to Lisbon", {
      "Roundabout: cars inside always go first. Right lane only for the first exit; for later exits move right after the exit before yours.",
      "A moving tram is overtaken on the left as usual; on the right only if it does not use that side.",
      "Zebra: the duty is towards people who have started. Still slow down before each one; many drivers do not stop.",
      "Leave 1.5 m beside a cyclist, and slow down too.",
      "Motorbikes may use the bus lanes: check your mirror before you turn right.",
      "Motorways are 120, with blue signs; green signs are main roads."}};
  static const Card ptRo{"From Lisbon to Bucharest", {
      "Standing tram without an island: wait behind it. Passing on the left is not allowed either.",
      "A moving tram is passed on the right. On the left only in a one-way street or if there is no room on the right.",
      "Somebody waits at a zebra: at most 30 where there is one lane each way. Once they are on it, you must stop.",
      "No signs: the right goes first, but the class of the road counts too. A left-turning tram waits for you.",
      "Flashing green arrow: you may turn right on red, after people and cars that have green.",
      "Alcohol: zero for everybody. Lights on by day, also in town. Signal at least 50 m before a turn."}};
  static const Card ptIt{"From Lisbon to Milan", {
      "Stop also for a person who is about to step on the zebra, not only for one who has started.",
      "Roundabout: read the sign at the entry. Being inside does not give priority by itself; without a sign, the right goes first.",
      "A moving tram is passed on the right if there is room, not on the left.",
      "Bus lanes: only for those named on the sign, most of them all day. No driving in them just to turn.",
      "Area C has cameras: Monday to Friday, 7:30 to 19:30, 7.50 euros a day.",
      "Motorways are 130, or 110 in rain, with green signs."}};
  if (from == to) return nothing;
  switch (to) {
    case Land::Romania: return from == Land::Italy ? itRo : from == Land::Portugal ? ptRo : bucharest;
    case Land::Italy: return from == Land::Romania ? roIt : from == Land::Portugal ? ptIt : milan;
    case Land::Portugal: return from == Land::Romania ? roPt : from == Land::Italy ? itPt : lisbon;
    default: return nothing;
  }
}

}  // namespace citydrive
