// From map tags to a road one can drive on: how many lanes each way, what they are for, how wide it all is, and who says so.
#pragma once
#include <array>
#include <map>
#include <set>
#include <optional>
#include "citydrive/CityFile.h"
#include "osm.h"

namespace citymap {
namespace cf = citydrive::file;
using osm::tag;
using osm::Tags;

struct V { double x = 0, y = 0; };
inline V operator-(V a, V b) { return {a.x - b.x, a.y - b.y}; }
inline double len(V a) { return std::hypot(a.x, a.y); }
inline double wrap(double a) { return std::remainder(a, 2 * M_PI); }
inline double head(V a, V b) { return std::atan2(b.y - a.y, b.x - a.x); }
inline double number(const std::string& s) { std::string t = s; std::replace(t.begin(), t.end(), ',', '.'); return atof(t.c_str()); }
inline bool yes(const std::string& v) { return !v.empty() && v != "no"; }
inline std::vector<std::string> split(const std::string& s, char by) { std::vector<std::string> o; for (size_t a = 0;;) { const size_t b = s.find(by, a); o.push_back(s.substr(a, b == std::string::npos ? b : b - a)); if (b == std::string::npos) return o; a = b + 1; } }
inline std::string join(const std::vector<std::string>& v, char by) { std::string o; for (size_t i = 0; i < v.size(); ++i) { if (i) o += by; o += v[i]; } return o; }

enum Rank { Living, Side, Collector, Main, Boulevard, Express, Motorway, Service, BusOnly, Foot, None = -1 };  // the numbers of section 2
inline Rank rankOf(const std::string& h) {
  static const std::map<std::string, Rank> m{{"living_street", Living}, {"residential", Side}, {"unclassified", Side}, {"tertiary", Collector}, {"tertiary_link", Collector}, {"secondary", Main}, {"secondary_link", Main}, {"primary", Boulevard}, {"primary_link", Boulevard}, {"trunk", Express}, {"trunk_link", Express}, {"motorway", Motorway}, {"motorway_link", Motorway}, {"service", Service}, {"busway", BusOnly}, {"pedestrian", Foot}};
  const auto i = m.find(h);
  return i == m.end() ? None : i->second;
}

struct Road {
  const osm::Way* way = nullptr;
  Rank rank = None;
  bool link = false, one = false, ring = false, circle = false, reversed = false, narrow = false, drivable = false, noPaint = false;
  int car[2] = {0, 0}, bus[2] = {0, 0};           // with / against the drawing direction
  int busKerb[2] = {0, 0};                         // bus[1] of a one-way road runs at the left kerb
  cf::Cycle cycle[2] = {cf::NoCycle, cf::NoCycle};  // right, left kerb
  cf::Parking park[2] = {cf::NoParking, cf::NoParking};
  double lane = 3, width = 6, shift = 0;
  int limit = 50;
  bool zone = false;                               // a 30 zone by its tags
  cf::Surface surface = cf::Asphalt;
  std::string turns[2];
  std::map<int, cf::Said> said;
  std::vector<uint32_t> n;                         // points, in the direction of travel
  std::vector<V> p;                                // where the road really runs
  std::vector<double> cum;
  bool moved = false, flipped = false;
  const std::string& name() const { return tag(way->t, "name"); }
  double heading(size_t k, int dir) const { const size_t a = dir > 0 ? (k ? k - 1 : 0) : std::min(k + 1, p.size() - 1), b = dir > 0 ? (k ? k : 1) : (k + 1 < p.size() ? k : p.size() - 2); return head(p[a], p[b]); }  // on arrival at point k
  double leaving(size_t k, int dir) const { return dir > 0 ? head(p[std::min(k, p.size() - 2)], p[std::min(k, p.size() - 2) + 1]) : head(p[std::max<size_t>(k, 1)], p[std::max<size_t>(k, 1) - 1]); }
  void measure() { cum.assign(1, 0); for (size_t i = 1; i < p.size(); ++i) cum.push_back(cum.back() + len(p[i] - p[i - 1])); }
  double left() const { return cycle[1] * 0 + cycleWidth(1) + parkWidth(1) + (one ? bus[1] * 3.25 : 0); }     // what lies between the left kerb and the first lane for cars
  double right() const { return cycleWidth(0) + parkWidth(0) + bus[0] * 3.25; }
  double cycleWidth(int k) const { return cycle[k] ? 1.5 : 0; }
  double parkWidth(int k) const { return park[k] == cf::NoParking ? 0 : park[k] == cf::Parallel ? 2.1 : park[k] == cf::Diagonal ? 4.4 : 5.0; }
};

inline cf::Parking parking(const Tags& t, const char* side, bool& told) {
  const std::string *v = nullptr, *o = nullptr;
  for (const std::string& k : {std::string("parking:") + side, std::string("parking:both"), std::string("parking:lane:") + side, std::string("parking:lane:both")}) if (const auto& q = tag(t, k); !q.empty()) { v = &q; break; }
  if (!v) return cf::NoParking;
  told = true;
  if (*v == "no" || *v == "separate" || v->starts_with("no_") || *v == "on_kerb" || *v == "street_side" || *v == "fire_lane") return cf::NoParking;  // not on the carriageway
  for (const std::string& k : {std::string("parking:") + side + ":orientation", std::string("parking:both:orientation")}) if (const auto& q = tag(t, k); !q.empty()) { o = &q; break; }
  const std::string& w = o ? *o : *v;
  return w == "diagonal" ? cf::Diagonal : w == "perpendicular" ? cf::Perpendicular : cf::Parallel;
}

inline cf::Cycle cycling(const Tags& t, const char* side) {
  for (const std::string& k : {std::string("cycleway:") + side, std::string("cycleway:both"), std::string(side == std::string("right") ? "cycleway" : "")}) if (!k.empty()) if (const auto& q = tag(t, k); !q.empty()) return q == "lane" || q == "opposite_lane" ? cf::CycleLane : cf::NoCycle;
  return cf::NoCycle;
}

struct Guess { int lanes = 0; bool told = false; };  // cars and buses together, one direction

// lanesTold: what the lane guesser says for this way and direction, 0 if it has nothing to say.
inline void lanes(Road& r, const std::array<Guess, 2>& guess, const std::array<int, 2>& like) {
  const Tags& t = r.way->t;
  const auto n = [&](const char* k) { return std::clamp(int(number(tag(t, k))), 0, 9); };
  const auto designated = [&](std::initializer_list<const char*> keys) { for (const char* k : keys) if (const auto& v = tag(t, k); !v.empty()) { int c = 0; for (auto& q : split(v, '|')) c += q == "designated"; if (c) return c; } return 0; };
  const char *F = r.reversed ? "backward" : "forward", *B = r.reversed ? "forward" : "backward";
  const auto of = [&](std::string k, const char* d) { return n((k + ":" + d).c_str()); };
  const bool against = tag(t, "busway") == "opposite_lane" || tag(t, "busway:left") == "opposite_lane";
  r.bus[1] = std::max({of("lanes:bus", B), of("lanes:psv", B), against ? 1 : 0, r.one ? 0 : designated({r.reversed ? "bus:lanes:forward" : "bus:lanes:backward", r.reversed ? "psv:lanes:forward" : "psv:lanes:backward"})});
  r.bus[0] = std::max({of("lanes:bus", F), of("lanes:psv", F), r.one ? std::max(n("lanes:bus"), n("lanes:psv")) : 0, designated({"bus:lanes", "psv:lanes", r.reversed ? "bus:lanes:backward" : "bus:lanes:forward", r.reversed ? "psv:lanes:backward" : "psv:lanes:forward"}), tag(t, "busway") == "lane" || tag(t, "busway:right") == "lane" ? 1 : 0});
  if (!r.one && (tag(t, "busway") == "lane" || tag(t, "busway:both") == "lane" || tag(t, "busway:left") == "lane")) r.bus[1] = std::max(r.bus[1], 1);
  const int total = n("lanes"), f = of("lanes", F), b = of("lanes", B);
  std::vector<std::string> arrows[2];
  for (int k = 0; k < 2; ++k) { const std::string v = k == 0 ? (!tag(t, "turn:lanes").empty() && r.one ? tag(t, "turn:lanes") : tag(t, std::string("turn:lanes:") + F)) : r.one ? "" : tag(t, std::string("turn:lanes:") + B); if (!v.empty()) arrows[k] = split(v, '|'); }
  cf::Said who = cf::Mapped;
  if (r.one) {
    int all = f ? f : total ? total - r.bus[1] : !arrows[0].empty() ? int(arrows[0].size()) : 0;
    if (!f && total && against && total < 2) all = total;  // the number cannot include the bus lane
    if (all <= 0) { who = cf::Inferred; all = guess[0].lanes ? guess[0].lanes : like[0] ? like[0] : r.rank >= Boulevard && !r.link ? 3 : r.rank == Main && !r.link ? 2 : 1; if (!guess[0].lanes && !like[0]) who = cf::Invented; }
    if (r.bus[0] >= all) r.bus[0] = std::max(0, all - 1);
    r.car[0] = all - r.bus[0];
  } else {
    int a = f, c = b;
    if (total && !a && !c) { if (total == 1) { a = c = 1; r.narrow = true; } else { a = c = total / 2; if (total % 2) { who = cf::Inferred; (guess[1].lanes > guess[0].lanes || (arrows[1].size() > arrows[0].size()) ? c : a)++; } } }
    else if (total && !a) a = std::max(1, total - c);
    else if (total && !c) c = std::max(1, total - a);
    if (!a && !arrows[0].empty()) a = int(arrows[0].size());
    if (!c && !arrows[1].empty()) c = int(arrows[1].size());
    if (!a || !c) { who = cf::Inferred; const int usual = r.rank >= Boulevard && !r.link ? 2 : 1; if (!guess[0].lanes && !like[0] && !guess[1].lanes && !like[1]) who = cf::Invented; if (!a) a = guess[0].lanes ? guess[0].lanes : like[0] ? like[0] : usual; if (!c) c = guess[1].lanes ? guess[1].lanes : like[1] ? like[1] : usual; }
    if (r.bus[0] >= a) r.bus[0] = std::max(0, a - 1);
    if (r.bus[1] >= c) r.bus[1] = std::max(0, c - 1);
    r.car[0] = a - r.bus[0]; r.car[1] = c - r.bus[1];
  }
  r.said[cf::SaidLanes] = who;
  r.said[cf::SaidBus] = r.bus[0] || r.bus[1] ? cf::Mapped : cf::Inferred;
  // arrows for the lanes that cars use; if the map disagrees with itself about how many there are, the arrows win
  r.said[cf::SaidTurns] = cf::Mapped;
  for (int k = 0; k < 2; ++k) {
    auto& a = arrows[k];
    if (a.empty()) continue;
    if (const auto no = split(!tag(t, "vehicle:lanes").empty() && r.one ? tag(t, "vehicle:lanes") : tag(t, std::string("vehicle:lanes:") + (k ? B : F)), '|'); no.size() == a.size()) { std::vector<std::string> o; for (size_t i = 0; i < a.size(); ++i) if (no[i] != "no") o.push_back(a[i]); if (!o.empty()) a = o; }  // a cycle lane between the lanes is no lane for cars
    if (int(a.size()) == r.car[k] + r.bus[k] && r.bus[k]) {
      std::vector<std::string> use;
      for (const std::string& key : {std::string("bus:lanes"), std::string("psv:lanes"), std::string("bus:lanes:") + (k ? B : F), std::string("psv:lanes:") + (k ? B : F)}) if (const auto& v = tag(t, key); !v.empty()) use = split(v, '|');
      if (use.size() == a.size()) { std::vector<std::string> o; for (size_t i = 0; i < a.size(); ++i) if (use[i] != "designated") o.push_back(a[i]); a = o; }
      if (int(a.size()) != r.car[k]) a.resize(size_t(r.car[k]));
    }
    if (r.one && r.bus[0] && r.bus[1] && int(a.size()) == r.car[k] + r.bus[0] + r.bus[1] && a.front().empty()) { a.erase(a.begin()); a.resize(size_t(r.car[k])); r.said[cf::SaidTurns] = cf::Inferred; }  // ours lie between the two bus lanes
    if (r.one && r.bus[1] && int(a.size()) == r.car[k] + r.bus[1] && (f || total)) {  // the lane of the buses that come the other way was counted in, without an arrow
      if (a.back().empty() || a.back() == "none") a.pop_back(); else if (a.front().empty() || a.front() == "none") a.erase(a.begin());
    }
    if (r.bus[1] && (f || total) && int(a.size()) == r.car[k] + r.bus[1] && r.one) { a.clear(); r.said[cf::SaidTurns] = cf::Inferred; continue; }  // still one arrow too many: better none than cars in the lane of oncoming buses
    if (r.one && total && int(a.size()) == r.car[k] + r.bus[0] + 1 && !r.bus[0] && !r.bus[1] && cycling(t, r.reversed ? "left" : "right") == cf::CycleLane) {  // the cycle lane at the right kerb was counted among the arrows: no lane more for cars. Without its arrow, or without any if a direction would be lost
      const auto last = split(a.back(), ';'); a.pop_back(); r.said[cf::SaidTurns] = cf::Inferred;
      if (!std::all_of(last.begin(), last.end(), [&](const std::string& w) { return std::any_of(a.begin(), a.end(), [&](const std::string& q) { const auto v = split(q, ';'); return std::find(v.begin(), v.end(), w) != v.end(); }); })) { a.clear(); continue; }
    }
    if (int(a.size()) != r.car[k] && a.size() < 9) r.car[k] = std::max(1, int(a.size()));
    for (auto& q : a) { if (q == "none") q.clear(); if (q == "leftleft") q = "left"; if (q.starts_with("next_")) { q.clear(); r.said[cf::SaidTurns] = cf::Inferred; } }  // "next_left": the turn after this junction, no arrow of this one
    // Written from right to left by mistake: a right turn from the left lane past those who go straight on. Turned round, and then only "inferred".
    std::vector<double> side; for (const auto& q : a) { double s = 0; int c = 0; for (const auto& w : split(q, ';')) { const bool L = w.find("left") != std::string::npos, R = w.find("right") != std::string::npos; if (w.starts_with("merge") || w == "reverse") continue; s += L ? -1 : R ? 1 : 0; ++c; } if (c && !q.empty()) side.push_back(s / c); }
    if (side.size() > 1 && !std::is_sorted(side.begin(), side.end()) && std::is_sorted(side.rbegin(), side.rend())) { std::reverse(a.begin(), a.end()); r.said[cf::SaidTurns] = cf::Inferred; r.flipped = true; }
    r.turns[k] = join(a, '|');
  }
}

inline void sizes(Road& r) {
  const Tags& t = r.way->t;
  bool told = false;
  r.park[0] = parking(t, r.reversed ? "left" : "right", told); r.park[1] = parking(t, r.reversed ? "right" : "left", told);
  r.said[cf::SaidParking] = told ? cf::Mapped : cf::Inferred;
  r.cycle[0] = cycling(t, r.reversed ? "left" : "right"); r.cycle[1] = cycling(t, r.reversed ? "right" : "left");
  r.lane = r.narrow ? 2.6 : r.rank == Motorway || (r.rank == Express && !r.link) ? 3.5 : r.rank >= Collector ? 3.2 : 3.0;
  const int cars = r.car[0] + r.car[1];
  const double other = r.left() + r.right() + (r.one ? 0 : 3.25 * r.bus[1]) + 0.6;
  double mapped = number(tag(t, "width:carriageway")); if (mapped <= 0) mapped = number(tag(t, "width"));
  r.said[cf::SaidWidth] = cf::Inferred;
  if (mapped > 3 && mapped < 40) { const double w = (mapped - other) / cars; if (w >= 2.5 && w <= 4.2) { r.lane = w; r.said[cf::SaidWidth] = cf::Mapped; } else if (cars == 1 && w > 4.2) r.lane = 4.2; }
  if (r.one && cars == 1 && r.said[cf::SaidWidth] != cf::Mapped) r.lane = std::max(r.lane, r.link ? 4.0 : 3.6);
  r.width = cars * r.lane + other;
  const double busLeft = !r.one ? 3.25 * r.bus[1] : 0;
  // the middle of the lanes for cars (one-way), or the line between the directions, seen from the middle of the carriageway
  const double from = -r.width / 2 + 0.3 + r.left() + busLeft;
  r.shift = r.one ? from + cars * r.lane / 2 : from + r.car[1] * r.lane;
  if (std::abs(r.shift) < 0.005) r.shift = 0;
}

inline void rules(Road& r, bool romania) {
  const Tags& t = r.way->t;
  const std::string &m = tag(t, "maxspeed"), &type = tag(t, "maxspeed:type");
  const auto implied = [](const std::string& v) { return v.ends_with(":urban") ? 50 : v.ends_with(":rural") ? 90 : v.ends_with(":trunk") ? 110 : v.ends_with(":motorway") ? 130 : v.ends_with(":living_street") ? 20 : v.ends_with(":zone30") ? 30 : 0; };
  // A number is a limit somebody signposted. "RO:urban" and the like only name the law that holds where there is no sign: the limit is right, but it is the
  // default and gets no sign. Miles per hour do not exist here: a slip of an editor, not a limit.
  const auto &zone = tag(t, "zone:maxspeed"), &from = tag(t, "source:maxspeed");
  const auto thirty = [](const std::string& v) { return v.ends_with(":zone30") || v.ends_with(":30") || v == "zone30" || v == "30"; };
  int v = m.find("mph") != std::string::npos ? 0 : int(number(m)); bool two = false;
// The city file knows one limit for a road. Where the directions differ the higher one holds, it is "inferred", and no sign is put up. A direction without a number of its own has the law's limit.
  if (const int f = int(number(tag(t, r.reversed ? "maxspeed:backward" : "maxspeed:forward"))), b = int(number(tag(t, r.reversed ? "maxspeed:forward" : "maxspeed:backward"))); !v && (f || b)) {
    const int law = implied(m) ? implied(m) : implied(type) ? implied(type) : implied(from) ? implied(from) : 50;
    v = r.one ? f : std::max(f ? f : law, b ? b : law); two = !r.one && f != b;
  }
  if (!v && (thirty(m) || thirty(type) || thirty(from) || thirty(zone))) v = 30;
  r.zone = v == 30 && (thirty(zone) || (m != "30" && thirty(m)) || (type != "30" && thirty(type)) || (from != "30" && thirty(from)));
  r.said[cf::SaidLimit] = v && !two ? cf::Mapped : cf::Inferred;
  if (!v) v = implied(m);
  if (!v) v = implied(type);
  if (!v) v = implied(from);
  if (!v) v = r.rank == Living ? (romania ? 20 : 30) : r.rank == Motorway ? (r.link ? 60 : 130) : r.rank == Express && !r.link ? 70 : r.rank == Foot ? 10 : r.rank == Service ? 20 : 50;
  r.limit = std::clamp(v, 5, 130);
  const std::string& s = tag(t, "surface");
  r.surface = s.empty() || s == "asphalt" || s == "paved" ? cf::Asphalt : s == "sett" || s == "cobblestone" || s == "paving_stones" || s == "unhewn_cobblestone" || s.starts_with("cobble") || s == "bricks" ? cf::Sett : s.starts_with("concrete") ? cf::Concrete : cf::Unpaved;
  r.said[cf::SaidSurface] = s.empty() ? cf::Inferred : cf::Mapped;
  r.noPaint = tag(t, "lane_markings") == "no";
}

inline bool carsMay(const Tags& t) {
  for (const char* k : {"motorcar", "motor_vehicle", "vehicle", "access"}) if (const auto& v = tag(t, k); !v.empty()) return !(v == "no" || v == "private" || v == "permit" || v == "military" || v == "agricultural" || v == "forestry" || v == "psv" || v == "bus" || v == "emergency" || v == "delivery" || v == "official" || v == "restricted" || v == "residents" || v == "customers");
  return true;
}
}  // namespace citymap
