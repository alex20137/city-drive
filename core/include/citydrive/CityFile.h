// The rules of the road in the compact city file <city>.city, made by unreal/tools/make_city.cpp from OpenStreetMap.
// Map data (c) OpenStreetMap contributors, ODbL 1.0. The file is derived from it: keep the credit, pass it on under the same licence.
//
//   "CTY1" | u32 sections | per section: u32 kind, i32 tile x, i32 tile y, u32 packed bytes, u32 raw bytes, u32 checksum | packed sections
//
// Kind 1: words. Kind 2: roads as mapped, kind 3: one tile of 256 m with buildings, kinds 4 to 7: strips, heights, paint and courtyards
// for the picture (city1/FORMAT.md). Kind 12, the last one: checksum of the table before it, so that no tile can end up in the wrong place. Kind 8, described here: everything a driver has to obey, always in memory. The core reads 1, 8 and
// the outlines of the buildings in 3, 13 if it is there (the posts with signs, and bans over a whole road), and passes over the rest. Sections are packed with zlib; the core has none of its own, so the
// caller hands in a function.
// Lengths are whole centimetres from the city's origin (x east, y north), so a coordinate comes back as the same double every time.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace citydrive::file {

constexpr int kTileCm = 25600;

struct P2 { int32_t x = 0, y = 0; bool operator==(const P2&) const = default; };
struct Node { int32_t x = 0, y = 0; int16_t z = 0; bool operator==(const Node&) const = default; };  // z: road surface over the ground, cm

// Who says so. The coach may call something a mistake only from Mapped up; Inferred is drawn and hinted at; Invented is drawn, never spoken of.
enum Said : uint8_t { Invented, Inferred, Mapped, Surveyed };

enum RoadKind : uint8_t { Living, Residential, Tertiary, Secondary, Primary, Trunk, Motorway, Service, Busway, Pedestrian };
enum Surface : uint8_t { Asphalt, Sett, Concrete, Unpaved };
enum Parking : uint8_t { NoParking, Parallel, Diagonal, Perpendicular };
enum Cycle : uint8_t { NoCycle, CycleLane, CycleTrack };
enum RoadFlag : uint16_t {
  OneWay = 1, NoPaint = 2, Bridge = 4, Tunnel = 8, Ring = 16, NoCars = 32, Covered = 64, Link = 128, TramIn = 256,
  Narrow = 512,  // two-way, but only one lane wide on the map: drivers squeeze past each other
  Square = 1024  // part of a named piazza
};
struct Road {
  int64_t id = 0;            // OpenStreetMap way
  uint32_t name = 0;         // word
  uint32_t turns[2] = {};    // word: arrows per car lane, left lane first, "left|through|through;right"; with / against the drawing direction
  uint8_t kind = 0, cls = 0; // cls 0 side street .. 3 boulevard, as the core uses it
  uint8_t lanes[2] = {};     // lanes for cars, with / against the drawing direction. A one-way road is always drawn the way it runs
  uint8_t bus[2] = {};       // bus lanes with the drawing direction (at its right kerb) / against it (at the left kerb)
  uint8_t cycle[2] = {};     // Cycle at the right / left kerb
  uint8_t park[2] = {};      // Parking at the right / left kerb
  uint8_t limit = 50, surface = 0, headroom = 0;  // headroom in dm, 0 unknown
  int8_t layer = 0;
  uint16_t flags = 0, laneWidth = 300, width = 600;  // cm; width is kerb to kerb, with bus and cycle lanes and parking bays
  int16_t shift = 0;         // cm, right positive: where the line between the directions (one-way: the middle of the car lanes) lies, seen along the drawing direction
  uint16_t said = 0;         // Said, two bits each: lanes, limit, surface, parking, turns, width, buses
  std::vector<uint32_t> nodes;
  std::vector<P2> course;    // one point per node where the road runs beside the nodes it shares with others; otherwise empty
  bool operator==(const Road&) const = default;
};
enum SaidAt { SaidLanes, SaidLimit, SaidSurface, SaidParking, SaidTurns, SaidWidth, SaidBus };
constexpr Said said(uint16_t bits, SaidAt what) { return static_cast<Said>(bits >> (2 * what) & 3); }

enum LineKind : uint8_t { SignalLine, StopLine, GiveWayLine };
struct Line {                // where the front of a car stops
  uint32_t road = 0;         // index of the road, or of the rail when tram is set
  uint32_t s = 0;            // cm along it in its drawing direction
  uint8_t kind = 0, back = 0, tram = 0, said = 0;  // back: for traffic against the drawing direction
  uint32_t junction = 0;     // signals: index of the controller
  uint8_t phase = 0;
  bool operator==(const Line&) const = default;
};
struct Arrows {              // worked out for the lanes that reach point k of a road, where the map has none
  uint32_t road = 0, k = 0, turns = 0;  // turns: word, as in Road
  uint8_t back = 0, said = 0;
  bool operator==(const Arrows&) const = default;
};
struct Controller {          // the lights of one junction. Which streams share a phase is worked out; the seconds are invented
  P2 at; uint16_t radius = 0;     // cm / dm
  uint8_t amber = 3, clear = 2;   // seconds
  uint8_t offset = 0;
  std::vector<uint8_t> green;     // seconds per phase
  bool operator==(const Controller&) const = default;
};
struct Zebra {
  uint32_t node = 0, road = 0;    // the widest road through it
  uint8_t flags = 0;              // 1 signals, 2 island, 4 paint not certain
  uint32_t junction = 0;          // 1 + controller, 0 none
  uint8_t stops = 0;              // bit per phase in which traffic crosses it
  bool operator==(const Zebra&) const = default;
};
struct Junction { P2 at; uint16_t radius = 0; std::vector<uint32_t> nodes; bool operator==(const Junction&) const = default; };  // cm / dm
struct Ban { uint32_t from = 0, via = 0, to = 0; uint8_t only = 0; bool operator==(const Ban&) const = default; };
struct Rail { int64_t id = 0; uint8_t kind = 0, oneWay = 0; int8_t layer = 0; std::vector<uint32_t> nodes; bool operator==(const Rail&) const = default; };  // kind 0 tram, 1 railway, 2 metro above ground
struct Word3 { uint32_t title = 0, text = 0; P2 at; uint16_t radius = 0; uint8_t top = 0; int64_t way = 0; bool operator==(const Word3&) const = default; };  // a note by somebody who drives there

struct Net {
  std::vector<Node> nodes;
  std::vector<Road> roads;        // the drivable ones first
  uint32_t drivable = 0;          // how many of them the simulation uses; behind them service roads, busways and pedestrian streets, for the picture
  std::vector<Line> lines;
  std::vector<Arrows> arrows;
  std::vector<Controller> controllers;
  std::vector<Junction> junctions;
  std::vector<Zebra> zebras;
  std::vector<Ban> bans;
  std::vector<Rail> rails;
  std::vector<std::vector<P2>> platforms;  // one point alone: a tram stop on the map without a platform
  std::vector<Word3> notes;
  std::vector<int64_t> oncomingLeft;  // ways into which wrong dashes lead, with the oncoming half open on their left (from the survey)
  bool operator==(const Net&) const = default;
};

// Section 13. What stands on the posts beside the road. The place is where it is wanted; tools/citystream/signs.h finds the free spot nearest to it.
enum class Sign : uint8_t {
  None, GiveWay, Stop, Priority, Roundabout, NoEntry, OneWay, Limit, Zone30, Zone30End, Residential, ResidentialEnd, Crossing,
  OnlyRight, OnlyLeft, OnlyStraight, StraightOrRight, StraightOrLeft, LeftOrRight, NoRight, NoLeft, NoUTurn,
  ExceptBus, ExceptBike, ExceptBoth, BusAgainst,
  GreenArrow,  // not a plate but a lamp: beside a traffic light, a green arrow to the right
  Count
};
struct Plate { uint8_t kind = 0, value = 0, said = 0; bool operator==(const Plate&) const = default; };  // value: km/h of a limit
struct Post {
  uint32_t road = 0, s = 0;        // cm along the road in its drawing direction
  uint8_t back = 0;                // meant for drivers who run against the drawing direction (on a one-way road: those who may not enter)
  uint8_t side = 0;                // seen by that driver: 0 right, 1 left, 2 right or else left
  uint16_t edge = 0;               // cm from the line of the road to the edge of the carriageway on that side
  P2 at; int32_t turn = 0;         // the point on the line; heading of that driver, 1/10000 rad
  uint8_t square = 0;              // stands on the hand-made ground, which has its own posts
  std::vector<Plate> plates;       // from the top
  bool operator==(const Post&) const = default;
};
struct Bar { uint32_t from = 0, to = 0; std::vector<uint32_t> via; bool operator==(const Bar&) const = default; };  // from `from` over all of `via` not into `to`

struct CityFile {
  std::vector<std::string> words{""};
  uint32_t name = 0, title = 0;        // words: "bucuresti", "Bucharest"
  double lat = 0, lon = 0;             // the origin
  Net net;
  std::vector<std::vector<P2>> houses; // outlines, when asked for
  std::vector<Post> posts;             // section 13; empty in older files
  std::vector<Bar> bars;
};

using Unpack = bool (*)(const uint8_t* from, std::size_t size, uint8_t* to, std::size_t rawSize);  // zlib

struct Section { uint32_t kind; int32_t x, y; uint32_t packed, raw, sum; std::size_t at; };
bool sections(std::string_view file, std::vector<Section>& out);                     // the table; at is the place in the file
// A damaged file is refused, never followed: checksums, lengths and every number that points somewhere are checked.
bool read(std::string_view file, Unpack unpack, CityFile& out, bool houses, std::string& error);
bool writeRules(const CityFile& city, std::string& raw);                             // the content of section 8
bool writeSigns(const CityFile& city, std::string& raw);                             // the content of section 13
uint32_t checksum(std::string_view text);                                            // crc32, as zlib counts it

inline bool isCityFile(std::string_view text) { return text.substr(0, 4) == "CTY1"; }

}  // namespace citydrive::file
