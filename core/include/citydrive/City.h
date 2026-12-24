// The street network: directed edges, lanes, signals, crossings and routing. Immutable once loaded,
// so any number of simulations (on any threads) can share one City.
// Coordinates: x = metres east, y = metres north, headings in radians anticlockwise from east.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "citydrive/Country.h"
#include "citydrive/DetMath.h"

namespace citydrive {

struct Vec2 { double x = 0, y = 0; };
struct Pose { double x = 0, y = 0, h = 0; };

struct Way {
  int64_t id = 0;
  std::string name;
  int cls = 0;  // 0 side street .. 3 boulevard
  std::vector<int64_t> nodes;
  std::vector<Vec2> course;  // one point per node when the road runs beside the nodes it shares with others; otherwise empty
  int lanes = 1;
  bool oneWay = false;
  double limitKmh = 50;
  std::string surface;  // "asphalt", "sett", "concrete"
  std::vector<std::string> turns;  // painted arrows, left lane first; empty string means none
  double laneWidth = 3;
  double width = 6;
  int parkRight = 0, parkLeft = 0;  // 1 along the kerb, 2 diagonal, 3 square to it
  bool square = false;  // part of a named piazza, where nobody double-parks
  // From here on only cities from a .city file know more than the defaults.
  int lanesBack = 0;       // lanes against the drawing direction; 0: half of lanes
  std::vector<std::string> turnsBack;  // the arrows for them
  double shift = 0;        // sideways offset of the line between the directions, right positive
  bool sureLimit = true;  // somebody has seen them; otherwise worked out
  bool ring = false, bridge = false, tunnel = false;
};

struct Cluster {  // one signal controller
  bool central = false;
  double offset = 0;  // seconds
  Vec2 centre;
  double mainHeading = 0;
  std::vector<double> green;  // seconds for every phase of its own programme; empty: the two axes of the city's programme
  double amber = 3, clear = 2, radius = 26;
};
struct Signal { double x = 0, y = 0, h = 0, width = 0; int64_t way = 0; int cluster = 0; int axis = 0; bool tram = false; bool arrow = false; };  // axis: 0 main road, 1 cross street, or the phase; arrow: a green arrow to the right frees that turn while the light is red
struct Yield { double x = 0, y = 0, h = 0, width = 0; int64_t way = 0; bool stop = false; bool sure = true; bool guessed = false; bool posted = false; bool visible() const { return !guessed && (sure || posted); } };  // sure: the sign is on the map; guessed: nobody knows, so nobody is judged by it; posted: its sign stands among the posts of the city file
struct Crossing { double x = 0, y = 0, h = 0, width = 0; bool signalled = false; int cluster = -1; uint32_t stops = 0; double z = 0; };  // stops: a bit for every phase in which traffic runs across
struct Building { std::vector<Vec2> outline; double height = 0; };
struct Note { double x = 0, y = 0, radius = 0; bool top = false; int64_t way = 0; std::string title, text; };

enum class Light : uint8_t { Green, Amber, Red };
struct LightState { Light colour = Light::Green; double left = 0; };

struct Projection {  // of a point onto an edge
  double d = 1e9;    // gap to the centre line
  double s = 0;      // distance along
  double lat = 0;    // sideways, right positive
  double h = 0;      // heading of the edge there
};

struct Edge {
  struct SignalAt { double s; int signal; };
  struct YieldAt { double s; bool stop; };
  struct CrossingAt { double s; int crossing; };
  struct StopAt { double s; bool island; };
  struct Link {  // how the lanes of this edge run into the next one
    const Edge* to = nullptr;
    int shift = 0;               // lane l here continues as lane l - shift there
    std::vector<double> entry;   // sideways position on the next edge where each lane arrives
    unsigned forbidden = 0;      // whole cities: bit l is set where the arrow recorded for lane l points another way
  };

  int index = 0;
  const Way* way = nullptr;
  int64_t from = 0, to = 0;
  int lanes = 1;
  bool oneWay = true, tram = false;
  bool tight = false;         // whole cities only: two-way, but two cars hardly pass each other
  bool oncomingLeft = false;  // guide dashes lead into this road and the oncoming half lies open to their left
  double laneWidth = 0, width = 0, limitKmh = 50, shift = 0, len = 0;
  int dir = 1;
  std::vector<Vec2> pts;
  std::vector<double> cum, hd, sn, cs;  // cumulative length; heading, sine and cosine per segment
  std::vector<SignalAt> signals;
  std::vector<YieldAt> yields;
  std::vector<CrossingAt> crossings;
  std::vector<StopAt> stops;
  std::vector<const Edge*> next;  // legal continuations, in a fixed order
  std::vector<Link> links;        // parallel to next
  std::vector<const Edge*> prev;  // the edges that lead here
  std::vector<double> z;          // height of each point in metres; empty where the road lies on the ground
  double zAt(double s) const;
  const std::vector<std::string>* turns = nullptr;  // arrows of this direction, left lane first
  bool sureTurns = true; // they are on the map
  double from0 = 0;      // where it begins along its way, in metres of the way's drawing direction
  bool blind = false;    // leads to nowhere but dead ends: no through traffic
  bool reachable = true; // from the streets of the city
  bool barred = false;   // where one goes on from here depends on where one came from (a ban over a whole road)

  Edge() = default;
  Edge(std::vector<Vec2> points, bool isTram);
  Pose at(double s, double off = 0) const;
  Projection project(double x, double y) const;
  double laneOff(int lane) const;  // sideways position of a lane centre; lane 0 is the rightmost
  double endHeading() const { return hd.back(); }
};

// Vectors of T in square cells, for quick "what is near here" lookups.
template <class T>
class CellGrid {
 public:
  void reset(double cell, double x0, double y0, double x1, double y1) {
    cell_ = cell;
    i0_ = index(x0) - 2; j0_ = index(y0) - 2;
    w_ = index(x1) + 3 - i0_; h_ = index(y1) + 3 - j0_;
    cells_.assign(static_cast<std::size_t>(w_) * static_cast<std::size_t>(h_), {});
  }
  int index(double v) const {
    const double c = dm::floor(v / cell_);
    return c > -1e9 && c < 1e9 ? static_cast<int>(c) : -1000000000;  // far off the map, or not a number: a cell that never exists
  }
  const std::vector<T>* find(int i, int j) const {
    i -= i0_; j -= j0_;
    if (i < 0 || j < 0 || i >= w_ || j >= h_) return nullptr;
    return &cells_[static_cast<std::size_t>(j) * static_cast<std::size_t>(w_) + static_cast<std::size_t>(i)];
  }
  std::vector<T>* find(int i, int j) { return const_cast<std::vector<T>*>(static_cast<const CellGrid*>(this)->find(i, j)); }
  std::vector<std::vector<T>>& cells() { return cells_; }

 private:
  double cell_ = 24;
  int i0_ = 0, j0_ = 0, w_ = 0, h_ = 0;
  std::vector<std::vector<T>> cells_;
};

namespace file { struct CityFile; }

// A street to drive to, found by its name.
struct Found { std::string name; Vec2 at; int edge = -1; double metres = 0; int cls = 0; };  // metres: straight from the place asked about

class City {
 public:
  struct Located { const Edge* edge = nullptr; Projection p; };
  struct Fill { double x, y, h, width; };  // open asphalt between the two directions
  using Route = std::vector<const Edge*>;
  // The way to one destination from everywhere: found by one search backwards from it. After a wrong turn the new
  // route is read off, not searched.
  struct Field { std::vector<float> cost; std::vector<int32_t> next; bool reaches(const Edge& e) const { return cost[static_cast<std::size_t>(e.index)] < 1e9f; } };
  // What lies in one square of the map, by index, in rising order.
  struct Around { std::vector<int> edges, crossings, yields, notes, clusters, trams; };
  static constexpr double kTile = 256;

  City() = default;
  City(const City&) = delete;
  City& operator=(const City&) = delete;
  City(City&&) = default;
  City& operator=(City&&) = default;

  // Builds the network from the text of data/<city>.json. Returns false and sets error if it cannot.
  bool load(std::string_view json, std::string& error);

  // The same from a packed city (see CityFile.h). Its words are moved out of it.
  bool load(file::CityFile& packed, std::string& error);

  const std::string& name() const { return name_; }
  const std::string& label() const { return label_; }
  const std::vector<Way>& ways() const { return ways_; }
  const std::vector<Edge>& edges() const { return edges_; }
  const std::vector<Edge>& tramEdges() const { return tram_; }
  const std::vector<const Edge*>& tramStarts() const { return tramStarts_; }
  const std::vector<Signal>& signals() const { return signals_; }
  const std::vector<Yield>& yields() const { return yields_; }
  const std::vector<Crossing>& crossings() const { return crossings_; }
  const std::vector<Building>& buildings() const { return buildings_; }
  const std::vector<Cluster>& clusters() const { return clusters_; }
  const std::vector<Note>& notes() const { return notes_; }
  const Cluster* centralCluster() const;
  const Country& country() const { return *country_; }  // whose rules hold here; Land::None if the file does not say
  bool hasTrafficZone() const { return hasZone_; }
  Vec2 trafficZone() const { return zone_; }
  double amberSeconds() const { return amber_; }

  int axis(const Cluster& c, double h) const;  // 0 main road, 1 cross street
  LightState light(const Cluster& c, int axis, double t) const;
  LightState light(const Signal& s, double t) const { return light(clusters_[static_cast<std::size_t>(s.cluster)], s.axis, t); }
  bool roadLight(double x, double y, double h, double t, LightState& out) const;  // is traffic released across this crossing?
  bool roadLight(const Crossing& c, double t, LightState& out) const;
  // Streets whose name has all these words, or words that begin with them. Accents and capitals do not matter.
  std::vector<Found> search(std::string_view words, double x, double y, std::size_t most = 12) const;

  bool whole() const { return whole_; }  // small enough that everything is always "near": one square with its lessons
  void around(double x, double y, double reach, Around& out) const;
  void everything(Around& out) const;
  void field(double x, double y, Field& out) const;
  bool follow(const Field& f, const Edge* from, Route& out, bool passed = false) const;  // passed: from is where it lies, but the car is already beyond it
  const std::vector<const Edge*>& edgesNear(double x, double y) const;
  Located locate(double x, double y, double h, const Edge* const* prefer = nullptr, std::size_t preferCount = 0, double z = 0, double favour = 3) const;
  double offRoad(double x, double y, double z = 0) const;  // metres past the edge of the asphalt; negative when on it
  bool insideBuilding(double x, double y) const;
  const std::vector<const Edge*>& into(int64_t node) const;
  bool route(const Edge* from, double x, double y, Route& out) const;
  // The way of follow(), but only through lanes a car can reach in time: nobody crosses three lanes in twenty metres. lanes: bit k = can be in lane k when `from` ends.
  // avoid: steps from edge to edge that did not work out before; each time costs two minutes, so that the way does not lead round to them for ever.
  using Steps = std::vector<std::pair<int, int>>;
  bool drivable(const Field& f, const Edge* from, uint32_t lanes, Route& out, bool passed = false, const Steps& avoid = {}) const;
  static uint32_t spread(uint32_t lanes, double metres, int of);  // the lanes that can be reached from these within so many metres
  bool mayGoOn(const Edge* const* path, std::size_t n, const Edge* to) const;  // is `to`, one of the last edge's next, allowed after this path?

  static int laneShift(const Edge& a, const Edge& b);
  static int laneMap(const Edge& a, int lane, const Edge& b);  // which lane of b continues this lane of a
  static bool laneFits(const Edge& a, int lane, const Edge& b);
  static bool arrowForbids(const Edge& a, int lane, const Edge& b);  // the arrow in this lane does not lead there
  static double glide(const Edge& a, int laneA, const Edge& b, int laneB, double s);  // sideways position while the lane settles after a join

 private:
  struct Source;
  struct Street { std::string plain; Found found; };
  bool build(Source& s, std::string& error);
  void findBlind();
  void tramStops(const Source& s);
  void listStreets();
  double stepCost(const Edge& a, const Edge& b) const;  // what it costs to go on from a along b
  static Edge::Link makeLink(const Edge& a, const Edge& b);
  static void turnLanes(Edge& e);
  static void obeyArrows(Edge& e);
  static const Edge::Link* findLink(const Edge& a, const Edge& b);

  std::string name_, label_;
  const Country* country_ = &citydrive::country(Land::None);
  std::vector<Way> ways_;
  std::vector<Way> tramWay_;
  std::vector<std::vector<std::string>> arrows_;  // worked out for single edges
  std::vector<Street> streets_;
  std::vector<Edge> edges_, tram_;
  std::vector<const Edge*> tramStarts_;
  std::vector<Signal> signals_;
  std::vector<Yield> yields_;
  std::vector<Crossing> crossings_;
  std::vector<Building> buildings_;
  std::vector<Cluster> clusters_;
  std::vector<Note> notes_;
  std::vector<Fill> fills_;
  std::vector<std::vector<const Edge*>> bars_;  // from, over, into: sorted by the last but one
  std::vector<std::pair<int64_t, std::vector<const Edge*>>> into_;  // sorted by node
  CellGrid<const Edge*> grid_;
  CellGrid<const Building*> buildingGrid_;
  CellGrid<int> tileEdges_, tileCrossings_, tileYields_, tileNotes_, tileClusters_, tileTrams_;
  bool whole_ = true;
  double greenA_ = 34, amber_ = 3, allRed_ = 2, greenB_ = 26;
  bool hasZone_ = false;
  Vec2 zone_;
};

}  // namespace citydrive
