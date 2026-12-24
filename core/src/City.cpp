#include "citydrive/City.h"

#include <algorithm>
#include <cstdlib>
#include <functional>
#include <map>
#include <set>
#include <utility>

#include "citydrive/CityFile.h"
#include "citydrive/Json.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

namespace {

using Key = std::pair<int64_t, int64_t>;

// Points are joined up by position to the centimetre, which is the precision of the data.
Key positionKey(double x, double y) { return {static_cast<int64_t>(dm::round(x * 100)), static_cast<int64_t>(dm::round(y * 100))}; }

const std::vector<const Edge*>& noEdges() {
  static const std::vector<const Edge*> none;
  return none;
}

template <class M, class K>
const typename M::mapped_type& lookup(const M& m, const K& k) {
  static const typename M::mapped_type empty{};
  const auto it = m.find(k);
  return it == m.end() ? empty : it->second;
}

}  // namespace

Edge::Edge(std::vector<Vec2> points, bool isTram) : tram(isTram), pts(std::move(points)) {
  cum.push_back(0);
  for (std::size_t i = 1; i < pts.size(); ++i) {
    const double dx = pts[i].x - pts[i - 1].x, dy = pts[i].y - pts[i - 1].y, a = dm::atan2(dy, dx);
    cum.push_back(cum[i - 1] + dm::hypot(dx, dy));
    hd.push_back(a);
    sn.push_back(dm::sin(a));
    cs.push_back(dm::cos(a));
  }
  len = cum.back();
}

Pose Edge::at(double s, double off) const {
  s = dm::clamp(s, 0, len);
  std::size_t i = 1;
  while (i < cum.size() - 1 && cum[i] < s) ++i;
  const Vec2 &a = pts[i - 1], &b = pts[i];
  double L = cum[i] - cum[i - 1];
  if (L == 0) L = 1;
  const double f = (s - cum[i - 1]) / L;
  return {a.x + (b.x - a.x) * f + sn[i - 1] * off, a.y + (b.y - a.y) * f - cs[i - 1] * off, hd[i - 1]};
}

double Edge::zAt(double s) const {
  if (z.empty()) return 0;
  s = dm::clamp(s, 0, len);
  std::size_t i = 1;
  while (i < cum.size() - 1 && cum[i] < s) ++i;
  const double L = cum[i] - cum[i - 1];
  return z[i - 1] + (z[i] - z[i - 1]) * (L > 0 ? (s - cum[i - 1]) / L : 0);
}

Projection Edge::project(double x, double y) const {
  Projection best;
  for (std::size_t i = 1; i < pts.size(); ++i) {
    const Vec2 &a = pts[i - 1], &b = pts[i];
    const double dx = b.x - a.x, dy = b.y - a.y;
    double L2 = dx * dx + dy * dy;
    if (L2 == 0) L2 = 1e-6;
    const double f = dm::clamp(((x - a.x) * dx + (y - a.y) * dy) / L2, 0, 1), px = a.x + dx * f, py = a.y + dy * f;
    const double d = dm::hypot(x - px, y - py);
    if (d < best.d) best = {d, cum[i - 1] + dm::sqrt(L2) * f, (x - px) * sn[i - 1] - (y - py) * cs[i - 1], hd[i - 1]};
  }
  return best;
}

double Edge::laneOff(int lane) const {
  if (lane > lanes - 1) lane = lanes - 1;
  return oneWay ? (lanes / 2.0 - 0.5 - lane) * laneWidth + shift : (lanes - 0.5 - lane) * laneWidth + shift;
}

// --- lanes across a join --------------------------------------------------------------

Edge::Link City::makeLink(const Edge& a, const Edge& b) {
  Edge::Link link;
  link.to = &b;
  double t = 0;
  const double right = !b.oneWay && !b.tram && dm::abs(dm::wrap(b.hd[0] - a.endHeading())) > 0.5 ? b.laneOff(b.lanes - 1) : -1e9;  // turning into a two-way street: never over its centre line
  for (int l = 0; l < a.lanes; ++l) {
    const Pose p = a.at(a.len, a.laneOff(l)), e = b.at(0);
    const Projection q = b.project(p.x, p.y);
    const double lat = q.s > 0.01 ? q.lat : (p.x - e.x) * b.sn[0] - (p.y - e.y) * b.cs[0];
    t += l - (b.laneOff(0) - lat) / (b.laneWidth != 0 ? b.laneWidth : 3.2);
    link.entry.push_back(dm::mx(right, dm::clamp(lat, -b.width / 2 - 4, b.width / 2 + 4)));
  }
  link.shift = static_cast<int>(dm::clamp(dm::round(t / a.lanes), -(b.lanes - 1), a.lanes - 1));
  return link;
}

// Where a road splits, the way to the right leaves from the right lanes and the way to the left from the left ones, wherever the lines of the map meet.
void City::turnLanes(Edge& e) {
  if (e.next.size() < 2 || e.lanes < 2) return;
  std::vector<double> turn;
  for (const Edge* q : e.next) { const Pose a = e.at(e.len), b = q->at(dm::mn(q->len, 14)); turn.push_back(dm::wrap(dm::atan2(b.y - a.y, b.x - a.x) - a.h)); }
  std::size_t on = 0;
  for (std::size_t i = 1; i < turn.size(); ++i) if (dm::abs(turn[i]) < dm::abs(turn[on])) on = i;
  for (std::size_t i = 0; i < turn.size(); ++i) {
    const bool ahead = i == on && dm::abs(turn[i]) < 0.6;  // straight on
    const bool right = i == on ? turn[i] < 0 : turn[i] < turn[on];
    if (!ahead && i != on && dm::abs(turn[i] - turn[on]) < 0.12) continue;
    int& shift = e.links[i].shift;
    const int there = e.next[i]->lanes;
    if (!ahead) shift = right ? 0 : e.lanes - there;
    // arrows that are on the map have the last word
    if (!e.sureTurns || !e.turns || static_cast<int>(e.turns->size()) != e.lanes) continue;
    const char* want = ahead ? "through" : right ? "right" : "left";
    int low = -1, high = -1;
    for (int l = 0; l < e.lanes; ++l)
      if ((*e.turns)[static_cast<std::size_t>(e.lanes - 1 - l)].find(want) != std::string::npos) { if (low < 0) low = l; high = l; }
    if (low >= 0) shift = std::clamp(shift, std::min(low, high - there + 1), std::max(low, high - there + 1));
  }
}

// Which lanes may not go where. An arrow counts from the fork it belongs to: often it is painted long before, and the road is cut into pieces on the way.
void City::obeyArrows(Edge& e) {
  if (e.next.size() < 2 || e.lanes < 2 || !e.sureTurns || !e.turns || static_cast<int>(e.turns->size()) != e.lanes || (e.dir < 0 && !e.oneWay)) return;
  const auto arrow = [&e](int l) -> const std::string& { return (*e.turns)[static_cast<std::size_t>(e.lanes - 1 - l)]; };
  const auto side = [](double w) { return w > 0.5 ? 1 : w < -0.5 ? -1 : 0; };
  const double end = e.endHeading();
  const auto leads = [&](const std::string& t, int way) {
    if (t.empty() || t.find("none") != std::string::npos) return true;
    if (way == 0) return t.find("through") != std::string::npos || t.find("merge") != std::string::npos || t.find("slight") != std::string::npos;
    return t.find(way > 0 ? "left" : "right") != std::string::npos;
  };
  std::vector<int> way;
  for (const Edge* q : e.next) {
    const Pose a = e.at(e.len), b = q->at(dm::mn(q->len, 14));
    way.push_back(side(dm::wrap(dm::atan2(b.y - a.y, b.x - a.x) - a.h)));
  }
  for (int l = 0; l < e.lanes && l < 32; ++l) {
    const std::string& t = arrow(l);
    bool other = false;  // is there a way on that both the lane and its arrow allow?
    for (std::size_t i = 0; i < way.size(); ++i) other |= leads(t, way[i]) && laneFits(e, l, *e.next[i]);
    if (!other) continue;
    for (std::size_t i = 0; i < way.size(); ++i) {
      if (leads(t, way[i])) continue;
      bool served = false, later = false;  // does another lane lead there? Does the arrow mean a turn that is still to come?
      for (int z = 0; z < e.lanes; ++z) served |= leads(arrow(z), way[i]) && laneFits(e, z, *e.next[i]);
      const Edge* q = e.next[i];
      for (double d = 0; way[i] == 0 && !later && q && d < 70; d += q->len) {
        const Edge* on = nullptr;
        for (const Edge* k : q->next) {
          const int w = side(dm::wrap(k->hd[0] - end));
          later |= w != 0 && leads(t, w);
          if (w == 0 && (!on || dm::abs(dm::wrap(k->hd[0] - end)) < dm::abs(dm::wrap(on->hd[0] - end)))) on = k;
        }
        q = on;
        if (!q) break;
      }
      if (served && !later) e.links[i].forbidden |= 1u << l;
    }
  }
}

bool City::arrowForbids(const Edge& a, int lane, const Edge& b) {
  const Edge::Link* l = findLink(a, b);
  return l && lane >= 0 && lane < 32 && (l->forbidden >> lane & 1u) != 0;
}

const Edge::Link* City::findLink(const Edge& a, const Edge& b) {
  for (const auto& l : a.links)
    if (l.to == &b) return &l;
  return nullptr;
}

int City::laneShift(const Edge& a, const Edge& b) {
  const Edge::Link* l = findLink(a, b);
  return l ? l->shift : makeLink(a, b).shift;
}

int City::laneMap(const Edge& a, int lane, const Edge& b) {
  if (a.tram || b.tram) return 0;
  const int l = lane - laneShift(a, b);
  return l < 0 ? 0 : l > b.lanes - 1 ? b.lanes - 1 : l;
}

bool City::laneFits(const Edge& a, int lane, const Edge& b) {
  if (arrowForbids(a, lane, b)) return false;
  const int i = lane - laneShift(a, b);
  return i >= 0 && i < b.lanes;
}

double City::glide(const Edge& a, int laneA, const Edge& b, int laneB, double s) {
  const double t = b.laneOff(laneB);
  if (s > 18 || laneA < 0 || laneA >= a.lanes) return t;
  const Edge::Link* l = findLink(a, b);
  const double e = l ? l->entry[static_cast<std::size_t>(laneA)] : makeLink(a, b).entry[static_cast<std::size_t>(laneA)], k = s / 18;
  return e + (t - e) * k * k * (3 - 2 * k);
}

// --- loading --------------------------------------------------------------------------

// Everything a map says, before it is made into a network. Both kinds of file are read into this.
struct City::Source {
  struct Track { std::vector<Vec2> p; int64_t from, to; };
  struct Rule { int64_t from, via, to; bool only; };
  struct Strip { int64_t way; double from, to, width; };
  std::map<int64_t, Vec2> nodes;
  std::map<int64_t, std::vector<double>> wayZ;
  std::vector<Track> tracks;
  std::vector<Vec2> platforms;
  double lat = 0, lon = 0;
  std::vector<Rule> rules;
  std::vector<Strip> fills;
  std::vector<int64_t> oncomingLeft;
  double main = 0;                   // heading of the main road, degrees
  std::vector<std::string>* words = nullptr;
  const file::Net* net = nullptr;    // a packed city: lines, phases and heights are worked out already
  const std::vector<file::Bar>* bars = nullptr;
  const std::vector<file::Post>* posts = nullptr;
};

namespace {
// The lookup grids cover the whole map, so one stray coordinate would ask for more memory than there is.
bool onMap(const Vec2& p) { return dm::abs(p.x) < 1e5 && dm::abs(p.y) < 1e5; }

std::vector<std::string> arrows(const std::string& turn) {
  std::vector<std::string> out;
  for (std::size_t a = 0;;) {
    const std::size_t b = turn.find('|', a);
    out.push_back(turn.substr(a, b == std::string::npos ? b : b - a));
    if (b == std::string::npos) return out;
    a = b + 1;
  }
}
}  // namespace

bool City::load(std::string_view text, std::string& error) {
  Json data;
  if (!Json::parse(text, data, error)) return false;
  *this = City();
  name_ = data["name"].str();
  label_ = data["label"].str();
  Source S;
  for (const auto& m : data["nodes"].members()) S.nodes[std::strtoll(m.first.c_str(), nullptr, 10)] = {m.second[0].num(), m.second[1].num()};

  for (const auto& n : S.nodes)
    if (!onMap(n.second)) { error = "city: node " + std::to_string(n.first) + " is more than 100 km away"; return false; }

  for (const Json& j : data["ways"].items()) {
    Way w;
    w.id = j["id"].integer();
    w.name = j["name"].str();
    w.cls = static_cast<int>(dm::clamp(j["c"].num(), 0, 3));
    for (const Json& n : j["n"].items()) {
      w.nodes.push_back(n.integer());
      if (!S.nodes.count(w.nodes.back())) { error = "city: way " + std::to_string(w.id) + " uses an unknown node"; return false; }
    }
    if (w.nodes.size() < 2) { error = "city: way " + std::to_string(w.id) + " has fewer than two nodes"; return false; }
    for (const Json& p : j["p"].items()) w.course.push_back({p[0].num(), p[1].num()});
    std::vector<double> heights;
    for (const Json& q : j["z"].items()) heights.push_back(q.num());
    if (heights.size() == w.nodes.size()) S.wayZ[w.id] = heights;
    if (!w.course.empty() && (w.course.size() != w.nodes.size() || !std::all_of(w.course.begin(), w.course.end(), onMap))) {
      error = "city: way " + std::to_string(w.id) + " has a wrong course";
      return false;
    }
    w.lanes = std::max(1, j["lanes"].toInt(1));
    w.oneWay = j["one"].truthy();
    w.limitKmh = j["lim"].num(50);
    w.surface = j["surf"].str();
    const std::string& turn = j["turn"].str();
    for (std::size_t a = 0;;) {
      const std::size_t b = turn.find('|', a);
      w.turns.push_back(turn.substr(a, b == std::string::npos ? b : b - a));
      if (b == std::string::npos) break;
      a = b + 1;
    }
    w.laneWidth = j["lw"].num(3);
    w.width = j["w"].num(6);
    w.parkRight = j["pr"].toInt();
    w.parkLeft = j["pl"].toInt();
    w.square = w.name.compare(0, 3, "Pia") == 0;
    ways_.push_back(std::move(w));
  }
  for (const Json& j : data["sig"].items()) signals_.push_back({j["x"].num(), j["y"].num(), j["h"].num(), j["w"].num(), j["way"].integer(), 0, 0});
  for (const Json& j : data["yield_"].items()) yields_.push_back({j["x"].num(), j["y"].num(), j["h"].num(), j["w"].num(), j["way"].integer(), j["k"].str() == "stop"});
  for (const Json& j : data["cross"].items()) crossings_.push_back({j["x"].num(), j["y"].num(), j["h"].num(), j["w"].num(), j["sig"].truthy()});
  for (const Json& j : data["tram"].items()) {
    std::vector<Vec2> pts;
    for (const Json& p : j["p"].items()) pts.push_back({p[0].num(), p[1].num()});
    if (pts.size() > 1 && j["n"].size() > 1) S.tracks.push_back({std::move(pts), j["n"][0].integer(), j["n"][j["n"].size() - 1].integer()});
  }
  for (const Json& j : data["platforms"].items()) {
    double x = 0, y = 0;
    for (const Json& q : j.items()) { x += q[0].num(); y += q[1].num(); }
    if (j.size()) S.platforms.push_back({x / static_cast<double>(j.size()), y / static_cast<double>(j.size())});
  }
  for (const Json& r : data["restr"].items()) S.rules.push_back({r[0].integer(), r[1].integer(), r[2].integer(), r[3].truthy()});
  for (const Json& j : data["buildings"].items()) {
    Building b;
    for (const Json& p : j["p"].items()) b.outline.push_back({p[0].num(), p[1].num()});
    if (!std::all_of(b.outline.begin(), b.outline.end(), onMap)) { error = "city: a building is more than 100 km away"; return false; }
    b.height = j["h"].num();
    if (b.outline.size() > 2) buildings_.push_back(std::move(b));
  }
  S.main = data["main"].num();
  const Json& survey = data["survey"];
  for (const Json& f : survey["fills"].items()) S.fills.push_back({f[0].integer(), f[1].num(), f[2].num(), f[3].num()});
  for (const Json& g : survey["guides"].items()) S.oncomingLeft.push_back(g["into"].integer());
  if (survey["ztl"].isObject()) { hasZone_ = true; zone_ = {survey["ztl"]["x"].num(), survey["ztl"]["y"].num()}; }
  for (const Json& n : survey["notes"].items())
    notes_.push_back({n["x"].num(), n["y"].num(), n["r"].num(), n["top"].truthy(), n["way"].integer(), n["t"].str(), n["d"].str()});
  return build(S, error);
}

bool City::load(file::CityFile& f, std::string& error) {
  *this = City();
  const file::Net& n = f.net;
  name_ = f.words[f.name];
  label_ = f.words[f.title];
  Source S;
  S.net = &n;
  S.words = &f.words;
  S.bars = &f.bars;
  S.posts = &f.posts;
  const auto metres = [](int32_t cm) { return static_cast<double>(cm) / 100; };
  const auto place = [&](uint32_t k) { return Vec2{metres(n.nodes[k].x), metres(n.nodes[k].y)}; };
  for (std::size_t i = 0; i < n.nodes.size(); ++i) {
    S.nodes.emplace_hint(S.nodes.end(), static_cast<int64_t>(i), place(static_cast<uint32_t>(i)));
    if (!onMap(place(static_cast<uint32_t>(i)))) { error = "city: a node is more than 100 km away"; return false; }
  }
  static const char* const surface[] = {"asphalt", "sett", "concrete", "unpaved"};
  ways_.reserve(n.drivable);
  for (std::size_t i = 0; i < n.drivable; ++i) {
    const file::Road& r = n.roads[i];
    Way w;
    w.id = r.id;
    w.name = f.words[r.name];
    w.cls = r.cls;
    w.nodes.assign(r.nodes.begin(), r.nodes.end());
    for (const file::P2& p : r.course) w.course.push_back({metres(p.x), metres(p.y)});
    w.oneWay = r.flags & file::OneWay;
    w.lanesBack = w.oneWay ? 0 : r.lanes[1];
    w.lanes = r.lanes[0] + w.lanesBack;
    w.limitKmh = r.limit;
    w.surface = surface[r.surface & 3];
    w.turns = arrows(f.words[r.turns[0]]);
    w.turnsBack = arrows(f.words[r.turns[1]]);
    w.laneWidth = r.laneWidth / 100.0;
    w.width = r.width / 100.0;
    w.shift = r.shift / 100.0;
    w.parkRight = r.park[0];
    w.parkLeft = r.park[1];
    w.square = r.flags & file::Square;
    w.ring = r.flags & file::Ring;
    w.bridge = r.flags & file::Bridge;
    w.tunnel = r.flags & file::Tunnel;
    w.sureLimit = file::said(r.said, file::SaidLimit) >= file::Mapped;
    ways_.push_back(std::move(w));
  }
  for (const file::Zebra& z : n.zebras) {
    const file::Road& r = n.roads[z.road];
    const Vec2 p = place(z.node);
    const auto k = static_cast<std::size_t>(std::find(r.nodes.begin(), r.nodes.end(), z.node) - r.nodes.begin()), last = r.nodes.size() - 1;
    const Vec2 a = place(r.nodes[k ? k - 1 : 0]), b = place(r.nodes[std::min(k + 1, last)]);
    Crossing c{p.x, p.y, dm::atan2(b.y - a.y, b.x - a.x), r.width / 100.0, (z.flags & 1) != 0};
    c.cluster = static_cast<int>(z.junction) - 1;
    c.stops = z.stops;
    c.z = n.nodes[z.node].z / 100.0;
    crossings_.push_back(c);
  }
  for (const file::Controller& c : n.controllers) {
    Cluster k;
    k.offset = c.offset;
    k.centre = {metres(c.at.x), metres(c.at.y)};
    k.radius = c.radius / 10.0;
    k.amber = c.amber;
    k.clear = c.clear;
    k.green.assign(c.green.begin(), c.green.end());
    amber_ = k.amber;
    clusters_.push_back(std::move(k));
  }
  for (const file::Rail& r : n.rails) {
    if (r.kind) continue;
    Source::Track t{{}, r.nodes.front(), r.nodes.back()};
    for (const uint32_t k : r.nodes) t.p.push_back(place(k));
    S.tracks.push_back(std::move(t));
  }
  for (const auto& p : n.platforms) {
    double x = 0, y = 0;
    for (const file::P2& q : p) { x += metres(q.x); y += metres(q.y); }
    if (p.size() > 1) S.platforms.push_back({x / static_cast<double>(p.size()), y / static_cast<double>(p.size())});
  }
  for (const file::Ban& b : n.bans) S.rules.push_back({b.from, b.via, b.to, b.only != 0});
  S.oncomingLeft = n.oncomingLeft;
  S.lat = f.lat;
  S.lon = f.lon;
  for (const file::Word3& w : n.notes) notes_.push_back({metres(w.at.x), metres(w.at.y), w.radius / 10.0, w.top != 0, w.way, f.words[w.title], f.words[w.text]});
  buildings_.reserve(f.houses.size());
  for (const auto& h : f.houses) {
    Building b;
    for (const file::P2& q : h) b.outline.push_back({metres(q.x), metres(q.y)});
    if (!std::all_of(b.outline.begin(), b.outline.end(), onMap)) { error = "city: a building is more than 100 km away"; return false; }
    buildings_.push_back(std::move(b));
  }
  return build(S, error);
}

bool City::build(Source& S, std::string& error) {
  auto& nodes = S.nodes;
  const auto& wayZ = S.wayZ;
  if (ways_.empty()) { error = "city: no ways in the data"; return false; }
  std::map<int64_t, int> use;
  for (const Way& w : ways_)
    for (int64_t n : std::set<int64_t>(w.nodes.begin(), w.nodes.end())) ++use[n];

  std::map<Key, std::vector<int>> signalAt, yieldAt, crossAt;
  if (!S.net) {
    for (std::size_t i = 0; i < signals_.size(); ++i) signalAt[positionKey(signals_[i].x, signals_[i].y)].push_back(static_cast<int>(i));
    for (std::size_t i = 0; i < yields_.size(); ++i) yieldAt[positionKey(yields_[i].x, yields_[i].y)].push_back(static_cast<int>(i));
  }
  for (std::size_t i = 0; i < crossings_.size(); ++i) crossAt[positionKey(crossings_[i].x, crossings_[i].y)].push_back(static_cast<int>(i));

  // directed edges between junctions
  const auto addEdge = [&](const Way& w, std::size_t first, std::size_t last, int dir) {
    std::vector<int64_t> ids;
    std::vector<Vec2> pts;
    for (std::size_t k = first; k <= last; ++k) {
      ids.push_back(w.nodes[k]);
      pts.push_back(w.course.empty() ? nodes[w.nodes[k]] : w.course[k]);
    }
    if (dir < 0) {
      std::reverse(ids.begin(), ids.end());
      std::reverse(pts.begin(), pts.end());
    }
    Edge e(pts, false);
    if (e.len < 0.05) return;
    if (const auto q = wayZ.find(w.id); q != wayZ.end()) {
      e.z.assign(q->second.begin() + static_cast<std::ptrdiff_t>(first), q->second.begin() + static_cast<std::ptrdiff_t>(last) + 1);
      if (dir < 0) std::reverse(e.z.begin(), e.z.end());
    }
    if (S.net) {
      double h = 0;
      for (const int64_t k : ids) { e.z.push_back(S.net->nodes[static_cast<std::size_t>(k)].z / 100.0); h = dm::mx(h, dm::abs(e.z.back())); }
      if (h == 0) e.z.clear();
      for (std::size_t k = 1; k <= first; ++k) {
        const Vec2 a = w.course.empty() ? nodes[w.nodes[k - 1]] : w.course[k - 1], b = w.course.empty() ? nodes[w.nodes[k]] : w.course[k];
        e.from0 += dm::hypot(b.x - a.x, b.y - a.y);
      }
    }
    e.turns = dir < 0 && w.lanesBack ? &w.turnsBack : &w.turns;
    e.index = static_cast<int>(edges_.size());
    e.way = &w;
    e.from = ids.front();
    e.to = ids.back();
    e.lanes = w.oneWay ? w.lanes : w.lanesBack ? (dir > 0 ? w.lanes - w.lanesBack : w.lanesBack) : std::max(1, w.lanes / 2);
    e.oneWay = w.oneWay;
    e.laneWidth = w.laneWidth;
    e.width = w.width;
    e.limitKmh = w.limitKmh;
    e.shift = S.net ? w.shift * dir : (w.parkLeft - w.parkRight) * 1.05 * dir;
    e.dir = dir;
    for (std::size_t k = 1; k < ids.size(); ++k) {
      const Vec2 p = pts[k];
      const Key kk = positionKey(p.x, p.y);
      const double s = e.cum[k], h = e.hd[k - 1];
      for (int g : lookup(signalAt, kk)) {
        const Signal& q = signals_[static_cast<std::size_t>(g)];
        if (q.way == w.id && dm::abs(dm::wrap(q.h - h)) < 0.6) e.signals.push_back({s, g});
      }
      for (int g : lookup(yieldAt, kk)) {
        const Yield& q = yields_[static_cast<std::size_t>(g)];
        if (q.way == w.id && dm::abs(dm::wrap(q.h - h)) < 0.9) e.yields.push_back({s, q.stop});
      }
      const Vec2 node = nodes[ids[k]];  // a crossing belongs to all roads through the node
      for (int c : lookup(crossAt, positionKey(node.x, node.y))) e.crossings.push_back({s, c});
    }
    edges_.push_back(std::move(e));
  };
  for (const Way& w : ways_) {
    std::size_t a = 0;
    for (std::size_t i = 1; i < w.nodes.size(); ++i) {
      if (i != w.nodes.size() - 1 && use[w.nodes[i]] <= 1) continue;
      addEdge(w, a, i, 1);
      if (!w.oneWay) addEdge(w, a, i, -1);
      a = i;
    }
  }
  if (edges_.empty()) { error = "city: no usable edges"; return false; }
  const std::size_t roadSignals = signals_.size();
  if (S.net) {
    arrows_.reserve(S.net->arrows.size());
    std::map<Key, const file::Arrows*> at;  // by road, then point and side
    for (const file::Arrows& a : S.net->arrows) at[{a.road, static_cast<int64_t>(a.k) * 2 + a.back}] = &a;
    for (Edge& e : edges_) {
      const auto& n = e.way->nodes;
      const double end = e.dir > 0 ? e.from0 + e.len : e.from0;
      double s = 0, best = 1e9;
      std::size_t k = 0;
      for (std::size_t i = 0; i < n.size(); ++i) {  // the point where this edge ends: by place, as a ring passes one twice
        const auto place = [&](std::size_t q) { return e.way->course.empty() ? nodes[n[q]] : e.way->course[q]; };
        if (i) { const Vec2 a = place(i - 1), b = place(i); s += dm::hypot(b.x - a.x, b.y - a.y); }
        if (n[i] == e.to && dm::abs(s - end) < best) { best = dm::abs(s - end); k = i; }
      }
      const auto it = at.find({static_cast<int64_t>(e.way - ways_.data()), static_cast<int64_t>(k) * 2 + (e.dir < 0)});
      if (it == at.end()) continue;
      arrows_.push_back(arrows((*S.words)[it->second->turns]));
      e.turns = &arrows_.back();
      e.sureTurns = false;
    }
  }

  // A packed city knows its lines: metres along the way, on one side of it.
  if (S.net) {
    std::map<const Way*, std::vector<Edge*>> along;
    for (Edge& e : edges_) along[e.way].push_back(&e);
    for (const file::Line& l : S.net->lines) {
      if (l.tram) continue;
      const Way& w = ways_[l.road];
      const double s = l.s / 100.0;
      for (Edge* e : lookup(along, &w)) {
        if ((e->dir < 0) != (l.back != 0) || s < e->from0 || s > e->from0 + e->len + 0.02) continue;
        const double q = dm::clamp(l.back ? e->from0 + e->len - s : s - e->from0, 0, e->len);
        const Pose p = e->at(q);
        if (l.kind == file::SignalLine) {
          e->signals.push_back({q, static_cast<int>(signals_.size())});
          signals_.push_back({p.x, p.y, p.h, w.width, w.id, static_cast<int>(l.junction), l.phase});
        } else {
          e->yields.push_back({q, l.kind == file::StopLine});
          yields_.push_back({p.x, p.y, p.h, w.width, w.id, l.kind == file::StopLine, l.said >= file::Mapped, l.said == file::Invented});
        }
        break;
      }
    }
  }

  if (S.posts) {  // which stop and give-way signs stand among the posts
    std::multimap<int64_t, Yield*> at;
    for (std::size_t i = 0; i < yields_.size(); ++i) at.emplace(yields_[i].way, &yields_[i]);
    for (const file::Post& p : *S.posts) {
      if (p.square || !std::any_of(p.plates.begin(), p.plates.end(), [](const file::Plate& t) { return t.kind == static_cast<uint8_t>(file::Sign::GiveWay) || t.kind == static_cast<uint8_t>(file::Sign::Stop); })) continue;
      const auto [a, b] = at.equal_range(ways_[p.road].id);
      Yield* best = nullptr;
      double least = 8;
      for (auto i = a; i != b; ++i) {
        const double d = dm::hypot(i->second->x - p.at.x / 100.0, i->second->y - p.at.y / 100.0);
        if (d < least && !i->second->posted && dm::cos(i->second->h - p.turn / 10000.0) > 0.5) { least = d; best = i->second; }
      }
      if (best) best->posted = true;
    }
  }

  if (S.posts)  // a green arrow beside a traffic light
    for (const file::Post& p : *S.posts)
      if (std::any_of(p.plates.begin(), p.plates.end(), [](const file::Plate& t) { return t.kind == static_cast<uint8_t>(file::Sign::GreenArrow) && t.said >= file::Mapped; }))
        for (Signal& g : signals_)
          if (g.way == ways_[p.road].id && dm::hypot(g.x - p.at.x / 100.0, g.y - p.at.y / 100.0) < 8 && dm::cos(g.h - p.turn / 10000.0) > 0.5) g.arrow = true;

  // where a signal or sign sits on a zebra, the line to stop at is just before the zebra
  if (!S.net) for (Edge& e : edges_) {
    const auto lineFor = [&e](double s) {
      for (const auto& c : e.crossings)
        if (dm::abs(c.s - s) < 3.5) return dm::mx(dm::mn(0.6, e.len / 2), c.s - 3.6);
      return s;
    };
    const auto onZebra = [&e](double s) { return std::any_of(e.crossings.begin(), e.crossings.end(), [s](const Edge::CrossingAt& c) { return dm::abs(c.s - s) < 3.5; }); };
    for (auto& q : e.signals) {
      if (!onZebra(q.s)) continue;
      q.s = lineFor(q.s);
      const Pose p = e.at(q.s);
      signals_[static_cast<std::size_t>(q.signal)].x = p.x;
      signals_[static_cast<std::size_t>(q.signal)].y = p.y;
    }
    for (auto& q : e.yields) q.s = lineFor(q.s);
  }

  // tram tracks use the same edge type
  tramWay_.resize(1);
  tramWay_[0].name = "tram";
  tramWay_[0].cls = 9;
  tramWay_[0].turns = {""};
  std::set<int64_t> tramInto;
  for (std::size_t i = 0; i < S.tracks.size(); ++i) {
    Edge e(std::move(S.tracks[i].p), true);
    if (e.len < 0.05) continue;
    e.index = static_cast<int>(tram_.size());
    e.way = &tramWay_[0];
    e.from = S.tracks[i].from;
    e.to = S.tracks[i].to;
    e.turns = &tramWay_[0].turns;
    e.width = 2.4;
    e.limitKmh = 35;
    tramInto.insert(e.to);
    tram_.push_back(std::move(e));
  }
  for (const Edge& e : tram_)
    if (!tramInto.count(e.from)) tramStarts_.push_back(&e);
  if (S.net) {
    std::vector<int> tramOf;  // the track of every tram rail; one too short to use has none
    std::size_t at = 0;
    for (const file::Rail& r : S.net->rails) {
      const bool here = !r.kind && at < tram_.size() && tram_[at].from == r.nodes.front() && tram_[at].to == r.nodes.back();
      tramOf.push_back(here ? static_cast<int>(at++) : -1);
      if (!here) continue;
      Edge& e = tram_[at - 1];
      double h = 0;
      for (const uint32_t k : r.nodes) { e.z.push_back(S.net->nodes[k].z / 100.0); h = dm::mx(h, dm::abs(e.z.back())); }
      if (h == 0 || e.z.size() != e.pts.size()) e.z.clear();
    }
    for (const file::Line& l : S.net->lines) {
      if (!l.tram || l.kind != file::SignalLine || tramOf[l.road] < 0) continue;
      Edge& e = tram_[static_cast<std::size_t>(tramOf[l.road])];
      const double s = dm::clamp(l.s / 100.0, 0, e.len);
      const Pose p = e.at(s);
      e.signals.push_back({s, static_cast<int>(signals_.size())});
      signals_.push_back({p.x, p.y, p.h, 2.4, 0, static_cast<int>(l.junction), l.phase, true});
    }
  }
  for (Edge& e : tram_)
    for (const Vec2& p : S.platforms) {
      const Projection q = e.project(p.x, p.y);
      if (q.d < 5 && q.s > 1 && q.s < e.len - 0.5 &&
          std::all_of(e.stops.begin(), e.stops.end(), [&q](const Edge::StopAt& z) { return dm::abs(z.s - q.s) > 40; }))
        e.stops.push_back({q.s, true});
    }
  if (S.net)
    for (std::vector<Edge>* set : {&edges_, &tram_})
      for (Edge& q : *set) {
        std::sort(q.signals.begin(), q.signals.end(), [](const auto& a, const auto& b) { return a.s < b.s; });
        std::sort(q.yields.begin(), q.yields.end(), [](const auto& a, const auto& b) { return a.s < b.s; });
      }

  // signal programme: one controller per cluster
  std::vector<std::vector<int>> members;
  for (std::size_t i = 0; i < (S.net ? 0 : roadSignals); ++i) {
    Signal& g = signals_[i];
    const bool central = dm::hypot(g.x, g.y) < 125;
    std::size_t c = 0;
    for (; c < clusters_.size(); ++c) {
      if (clusters_[c].central != central) continue;
      if (central || std::any_of(members[c].begin(), members[c].end(), [&](int q) {
            const Signal& o = signals_[static_cast<std::size_t>(q)];
            return dm::hypot(o.x - g.x, o.y - g.y) < 62;
          }))
        break;
    }
    if (c == clusters_.size()) {
      clusters_.emplace_back();
      clusters_.back().central = central;
      clusters_.back().offset = static_cast<double>(c * 17);
      members.emplace_back();
    }
    members[c].push_back(static_cast<int>(i));
    g.cluster = static_cast<int>(c);
  }
  for (std::size_t c = 0; c < members.size(); ++c) {
    double x = 0, y = 0;
    for (int g : members[c]) { x += signals_[static_cast<std::size_t>(g)].x; y += signals_[static_cast<std::size_t>(g)].y; }
    const double n = static_cast<double>(members[c].size());
    clusters_[c].centre = {x / n, y / n};
    clusters_[c].mainHeading = clusters_[c].central ? S.main * dm::kPi / 180 : signals_[static_cast<std::size_t>(members[c][0])].h;
  }
  if (name_ == "milano" && !S.net) { greenA_ = 28; amber_ = 4; allRed_ = 2; greenB_ = 24; }
  if (!S.net) for (Signal& g : signals_) g.axis = axis(clusters_[static_cast<std::size_t>(g.cluster)], g.h);

  // legal continuations of every edge
  std::map<int64_t, std::vector<const Edge*>> out, tramOut, into;
  for (const Edge& e : edges_) { out[e.from].push_back(&e); into[e.to].push_back(&e); }
  for (const Edge& e : tram_) tramOut[e.from].push_back(&e);
  into_.assign(into.begin(), into.end());
  std::map<Key, std::vector<int64_t>> banned, only;
  for (const Source::Rule& r : S.rules) (r.only ? only : banned)[{r.from, r.via}].push_back(r.to);
  const auto idOf = [&](const Way* w) { return S.net ? static_cast<int64_t>(w - ways_.data()) : w->id; };  // a mapped way may have been cut in two
  const auto has = [](const std::vector<int64_t>& v, int64_t id) { return std::find(v.begin(), v.end(), id) != v.end(); };
  for (Edge& e : tram_) e.next = lookup(tramOut, e.to);
  for (Edge& e : edges_) {
    const Key k{idOf(e.way), e.to};
    std::vector<const Edge*> o;
    for (const Edge* q : lookup(out, e.to))
      if (!(q->way == e.way && q->to == e.from)) o.push_back(q);
    if (only.count(k)) {
      std::vector<const Edge*> f;
      for (const Edge* q : o)
        if (has(only[k], idOf(q->way))) f.push_back(q);
      if (!f.empty()) o = f;
    }
    const auto& no = lookup(banned, k);
    for (const Edge* q : o)
      if (!has(no, idOf(q->way)) && dm::abs(dm::wrap(q->hd[0] - e.endHeading())) < 2.6) e.next.push_back(q);
  }
  for (Edge& e : edges_)
    for (const Edge* q : e.next) {
      e.links.push_back(makeLink(e, *q));
      if (!S.net || q->tram) continue;
      // Where roads lie side by side the place of the end alone can lead lanes past the edge of the next road, although there is room for them:
      // as many lanes go on as can. And one turns right from the right lane, left from the left one.
      const int spare = e.lanes - q->lanes;
      const double turn = dm::wrap(q->hd[0] - e.endHeading());
      int& shift = e.links.back().shift;
      shift = spare > 0 && e.next.size() > 1 && dm::abs(turn) > 0.5 ? (turn < 0 ? 0 : spare) : std::clamp(shift, std::min(0, spare), std::max(0, spare));
    }

  if (S.net) {
    for (Edge& e : edges_) turnLanes(e);
    for (Edge& e : edges_) obeyArrows(e);
  }

  if (S.bars) {
    std::map<const Way*, std::vector<Edge*>> along;
    for (Edge& e : edges_) along[e.way].push_back(&e);
    for (const file::Bar& b : *S.bars) {
      const Way* to = &ways_[b.to];
      const auto over = [&](const Edge* q) { return std::any_of(b.via.begin(), b.via.end(), [&](uint32_t v) { return q->way == &ways_[v]; }); };
      std::vector<std::vector<const Edge*>> open;
      for (const Edge* e : lookup(along, &ways_[b.from])) open.push_back({e});
      while (!open.empty()) {
        const std::vector<const Edge*> path = std::move(open.back());
        open.pop_back();
        for (const Edge* q : path.back()->next) {
          if (std::find(path.begin(), path.end(), q) != path.end()) continue;
          std::vector<const Edge*> on = path;
          on.push_back(q);
          if (q->way == to && path.size() > 1) {
            edges_[static_cast<std::size_t>(path.back()->index)].barred = true;
            bars_.push_back(std::move(on));
          } else if (over(q) && path.size() < 24) {
            open.push_back(std::move(on));
          }
        }
      }
    }
    std::sort(bars_.begin(), bars_.end(), [](const auto& a, const auto& b) { return a[a.size() - 2]->index < b[b.size() - 2]->index; });
  }

  // a signal drawn in the middle of the junction: the line to stop at is before the road that crosses, or whoever waits there blocks it
  if (!S.net) for (Edge& e : edges_) {
    if (e.signals.empty()) continue;
    double back = 0;
    for (const Edge* f : lookup(into, e.to)) {
      const double a = dm::abs(dm::wrap(f->endHeading() - e.endHeading())), sn = dm::sin(a);
      if (f == &e || sn < 0.5 || std::all_of(f->next.begin(), f->next.end(), [&e](const Edge* q) { return q->way == e.way && q->to == e.from; })) continue;
      if (f->way == e.way && f->from == e.to) continue;
      back = dm::mx(back, (f->width / 2 + e.width / 2 * dm::abs(dm::cos(a))) / sn);
    }
    for (auto& q : e.signals) {
      if (q.s <= e.len - back) continue;
      q.s = dm::mx(dm::mn(0.6, e.len / 2), e.len - back);
      const Pose p = e.at(q.s);
      signals_[static_cast<std::size_t>(q.signal)].x = p.x;
      signals_[static_cast<std::size_t>(q.signal)].y = p.y;
    }
  }

  for (Edge& e : edges_)
    for (const Edge* q : e.next) edges_[static_cast<std::size_t>(q->index)].prev.push_back(&e);

  // spatial indexes
  double x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  const auto grow = [&](const Vec2& p) { x0 = dm::mn(x0, p.x); y0 = dm::mn(y0, p.y); x1 = dm::mx(x1, p.x); y1 = dm::mx(y1, p.y); };
  for (const Edge& e : edges_)
    for (const Vec2& p : e.pts) grow(p);
  grid_.reset(24, x0, y0, x1, y1);
  whole_ = x1 - x0 < 1200 && y1 - y0 < 1200;
  country_ = &citydrive::country(landOf(name_, S.lat, S.lon));
  const auto tile = [&](CellGrid<int>& g) { g.reset(kTile, x0, y0, x1, y1); };
  tile(tileEdges_); tile(tileCrossings_); tile(tileYields_); tile(tileNotes_); tile(tileClusters_); tile(tileTrams_);
  const auto put = [](CellGrid<int>& g, double x, double y, int i) {
    auto* c = g.find(g.index(x), g.index(y));
    if (c && (c->empty() || c->back() != i)) c->push_back(i);
  };
  for (const Edge& e : edges_)
    for (double s = 0; s < e.len + 40; s += 40) { const Pose p = e.at(s); put(tileEdges_, p.x, p.y, e.index); }
  for (const Edge& e : tram_)
    for (double s = 0; s < e.len + 40; s += 40) { const Pose p = e.at(s); put(tileTrams_, p.x, p.y, e.index); }
  for (std::size_t i = 0; i < crossings_.size(); ++i) put(tileCrossings_, crossings_[i].x, crossings_[i].y, static_cast<int>(i));
  for (std::size_t i = 0; i < yields_.size(); ++i) put(tileYields_, yields_[i].x, yields_[i].y, static_cast<int>(i));
  for (std::size_t i = 0; i < clusters_.size(); ++i) put(tileClusters_, clusters_[i].centre.x, clusters_[i].centre.y, static_cast<int>(i));
  for (const Edge& e : edges_)
    for (double s = 0; s <= e.len + 6; s += 6) {
      const Pose p = e.at(dm::mn(s, e.len));
      for (int i = -1; i <= 1; ++i)
        for (int j = -1; j <= 1; ++j) {
          auto* cell = grid_.find(grid_.index(p.x) + i, grid_.index(p.y) + j);
          if (cell && (cell->empty() || cell->back() != &e)) cell->push_back(&e);  // edges are added one at a time, so a repeat is always last
        }
    }
  x0 = y0 = 1e9;
  x1 = y1 = -1e9;
  for (const Building& b : buildings_)
    for (const Vec2& p : b.outline) grow(p);
  if (!buildings_.empty()) buildingGrid_.reset(24, x0, y0, x1, y1);
  for (const Building& b : buildings_) {
    double bx0 = 1e9, bx1 = -1e9, by0 = 1e9, by1 = -1e9;
    for (const Vec2& p : b.outline) { bx0 = dm::mn(bx0, p.x); bx1 = dm::mx(bx1, p.x); by0 = dm::mn(by0, p.y); by1 = dm::mx(by1, p.y); }
    for (int i = buildingGrid_.index(bx0); i <= buildingGrid_.index(bx1); ++i)
      for (int j = buildingGrid_.index(by0); j <= buildingGrid_.index(by1); ++j) buildingGrid_.find(i, j)->push_back(&b);
  }

  for (const Source::Strip& f : S.fills) {
    const auto e = std::find_if(edges_.begin(), edges_.end(), [&f](const Edge& q) { return q.way->id == f.way; });
    if (e == edges_.end()) continue;
    for (double s = f.from; s < dm::mn(f.to, e->len); s += 1) {
      const Pose q = e->at(s, -e->width / 2 - f.width / 2);
      fills_.push_back({q.x, q.y, q.h, f.width + 0.6});
    }
  }
  for (const int64_t id : S.oncomingLeft)
    for (Edge& e : edges_)
      if (e.way->id == id) e.oncomingLeft = true;
  for (std::size_t i = 0; i < notes_.size(); ++i) put(tileNotes_, notes_[i].x, notes_[i].y, static_cast<int>(i));
  tramStops(S);
  findBlind();
  listStreets();
  return true;
}

// Whole cities: which stops have an island? Not where cars drive between the rails and the platform, and not where the map has a stop
// without a platform on rails that lie in the road. On a track bed of its own nobody knows, so nobody is judged there.
void City::tramStops(const Source& S) {
  if (!S.net) return;
  const auto cars = [&](const Edge& t, double s, double off) {
    const Pose p = t.at(s, off);
    const double z = t.zAt(s);
    const auto& near = edgesNear(p.x, p.y);
    return std::any_of(near.begin(), near.end(), [&](const Edge* e) { const Projection q = e->project(p.x, p.y); return q.d < e->width / 2 && dm::abs(e->zAt(q.s) - z) < 3; });
  };
  for (Edge& e : tram_) {
    for (Edge::StopAt& z : e.stops)
      for (const auto& poly : S.net->platforms) {
        if (poly.size() < 2) continue;
        double x = 0, y = 0, near = 1e9;
        for (const file::P2& q : poly) { x += q.x / 100.0; y += q.y / 100.0; }
        const Projection m = e.project(x / static_cast<double>(poly.size()), y / static_cast<double>(poly.size()));
        if (m.d >= 5 || m.s != z.s) continue;
        const double side = m.lat < 0 ? -1 : 1;
        for (const file::P2& q : poly) near = dm::mn(near, dm::mx(0, e.project(q.x / 100.0, q.y / 100.0).lat * side));
        z.island = near < 3.4 || !cars(e, z.s, side * (1.2 + near) / 2);  // no room for a car between them
      }
    for (const auto& p : S.net->platforms) {
      if (p.size() != 1) continue;
      const Projection q = e.project(p[0].x / 100.0, p[0].y / 100.0);
      if (q.d > 1 || q.s < 1 || q.s > e.len - 0.5 || std::any_of(e.stops.begin(), e.stops.end(), [&q](const Edge::StopAt& z) { return dm::abs(z.s - q.s) <= 40; })) continue;
      e.stops.push_back({q.s, !(cars(e, q.s, 0) && cars(e, q.s, 2.2))});
    }
    std::sort(e.stops.begin(), e.stops.end(), [](const auto& a, const auto& b) { return a.s < b.s; });
  }
}

// Edges that lead to nothing but dead ends: traffic that turned in there would never come out again.
void City::findBlind() {
  if (whole_) return;
  const std::size_t n = edges_.size();
  std::vector<int> low(n, 0), num(n, 0), part(n, -1);  // Tarjan's strongly connected parts, without recursion
  std::vector<std::size_t> at(n, 0), path, open, size;
  int count = 0;
  for (std::size_t r = 0; r < n; ++r) {
    if (num[r]) continue;
    path.push_back(r);
    while (!path.empty()) {
      const std::size_t v = path.back();
      if (!num[v]) { num[v] = low[v] = ++count; open.push_back(v); }
      if (at[v] < edges_[v].next.size()) {
        const auto w = static_cast<std::size_t>(edges_[v].next[at[v]++]->index);
        if (!num[w]) path.push_back(w);
        else if (part[w] < 0) low[v] = std::min(low[v], num[w]);
        continue;
      }
      path.pop_back();
      if (!path.empty()) low[path.back()] = std::min(low[path.back()], low[v]);
      if (low[v] != num[v]) continue;
      size.push_back(0);
      for (std::size_t w = n; w != v;) { w = open.back(); open.pop_back(); part[w] = static_cast<int>(size.size()) - 1; ++size.back(); }
    }
  }
  const int main = static_cast<int>(std::max_element(size.begin(), size.end()) - size.begin());
  const auto spread = [&](auto&& ways, auto&& reached) {
    std::vector<std::size_t> todo;
    for (std::size_t i = 0; i < n; ++i) if (part[i] == main) { reached(edges_[i]) = true; todo.push_back(i); }
    while (!todo.empty()) {
      const std::size_t v = todo.back();
      todo.pop_back();
      for (const Edge* q : ways(edges_[v])) {
        const auto w = static_cast<std::size_t>(q->index);
        if (!reached(edges_[w])) { reached(edges_[w]) = true; todo.push_back(w); }
      }
    }
  };
  std::vector<char> out(n, 0);
  for (Edge& e : edges_) e.reachable = false;
  spread([](const Edge& e) -> const auto& { return e.next; }, [](Edge& e) -> bool& { return e.reachable; });
  spread([](const Edge& e) -> const auto& { return e.prev; }, [&out](Edge& e) -> char& { return out[static_cast<std::size_t>(e.index)]; });
  for (Edge& e : edges_) {
    e.blind = !out[static_cast<std::size_t>(e.index)];
    e.tight = !e.oneWay && e.width < 5;
  }
}

// --- finding a street by its name ------------------------------------------------------

namespace {
// Small letters without accents; everything that is neither letter nor digit becomes one space.
std::string plain(std::string_view s) {
  static constexpr char latin[] = "aaaaaaaceeeeiiiidnooooo ouuuuytsaaaaaaaceeeeiiiidnooooo ouuuuyty";  // U+00C0 .. U+00FF
  static constexpr char more[] =  // U+0100 .. U+017F
      "aaaaaaccccccccddddeeeeeeeeeegggggggghhhhiiiiiiiiiiiijjkkklllllll"
      "lllnnnnnnnnnoooooooorrrrrrssssssssttttttuuuuuuuuuuuuwwyyyzzzzzzs";
  std::string o;
  for (std::size_t i = 0; i < s.size(); ++i) {
    const unsigned c = static_cast<unsigned char>(s[i]);
    unsigned u = c;
    if (c >= 0xC0 && c < 0xE0 && i + 1 < s.size()) u = (c & 31) << 6 | (static_cast<unsigned char>(s[++i]) & 63);
    else if (c >= 0xE0) { u = 0; while (i + 1 < s.size() && (static_cast<unsigned char>(s[i + 1]) & 0xC0) == 0x80) ++i; }
    char q = ' ';
    if (u < 128) q = u >= 'A' && u <= 'Z' ? static_cast<char>(u + 32) : (u >= 'a' && u <= 'z') || (u >= '0' && u <= '9') ? static_cast<char>(u) : ' ';
    else if (u >= 0xC0 && u < 0x100) q = latin[u - 0xC0];
    else if (u >= 0x100 && u < 0x180) q = more[u - 0x100];
    else if (u == 0x218 || u == 0x219) q = 's';
    else if (u == 0x21A || u == 0x21B) q = 't';
    if (q != ' ' || (!o.empty() && o.back() != ' ')) o += q;
  }
  if (!o.empty() && o.back() == ' ') o.pop_back();
  return o;
}
}  // namespace

// Pieces of one name that lie within half a kilometre of each other are one street; the same name further off is another one.
void City::listStreets() {
  std::map<std::string_view, std::vector<const Edge*>> named;
  for (const Edge& e : edges_)
    if (!e.way->name.empty() && e.reachable && e.len > 12) named[e.way->name].push_back(&e);
  for (auto& [name, all] : named) {
    std::vector<char> done(all.size(), 0);
    for (std::size_t i = 0; i < all.size(); ++i) {
      if (done[i]) continue;
      std::vector<std::size_t> here{i};
      done[i] = 1;
      Vec2 c;
      for (std::size_t k = 0; k < here.size(); ++k) {
        const Pose p = all[here[k]]->at(all[here[k]]->len / 2);
        c.x += p.x; c.y += p.y;
        for (std::size_t j = 0; j < all.size(); ++j) {
          if (done[j]) continue;
          const Pose q = all[j]->at(all[j]->len / 2);
          if (dm::hypot(p.x - q.x, p.y - q.y) < 500) { done[j] = 1; here.push_back(j); }
        }
      }
      c.x /= static_cast<double>(here.size()); c.y /= static_cast<double>(here.size());
      const Edge* best = nullptr;
      double bd = 1e18;
      for (const std::size_t k : here) {  // the middle of the street, where one can also get away again
        const Pose p = all[k]->at(all[k]->len / 2);
        const double d = dm::hypot(p.x - c.x, p.y - c.y) + (all[k]->blind ? 1e4 : 0) + (all[k]->z.empty() ? 0 : 2e3);
        if (d < bd) { bd = d; best = all[k]; }
      }
      const Pose p = best->at(best->len / 2);
      int cls = 0;
      for (const std::size_t k : here) cls = std::max(cls, all[k]->way->cls);
      streets_.push_back({plain(name), {std::string(name), {p.x, p.y}, best->index, 0, cls}});
    }
  }
}

std::vector<Found> City::search(std::string_view words, double x, double y, std::size_t most) const {
  const std::string want = plain(words);
  std::vector<std::pair<double, const Street*>> hits;
  if (want.empty()) return {};
  for (const Street& s : streets_) {
    double score = 0;
    bool all = true;
    for (std::size_t a = 0; all && a < want.size();) {
      const std::size_t b = std::min(want.find(' ', a), want.size());
      const std::string_view w(want.data() + a, b - a);
      std::size_t at = 0;
      while ((at = s.plain.find(w, at)) != std::string::npos && at > 0 && s.plain[at - 1] != ' ') ++at;
      if (at == std::string::npos) all = false;
      else if (at + w.size() < s.plain.size() && s.plain[at + w.size()] != ' ') score += 3;  // only the beginning of a word
      a = b + 1;
    }
    if (!all) continue;
    score += s.plain == want ? -20 : static_cast<double>(s.plain.size()) * 0.05;
    hits.emplace_back(score - s.found.cls * 0.6 + dm::hypot(s.found.at.x - x, s.found.at.y - y) / 4000, &s);
  }
  std::sort(hits.begin(), hits.end(), [](const auto& a, const auto& b) { return a.first != b.first ? a.first < b.first : a.second < b.second; });
  std::vector<Found> out;
  for (std::size_t i = 0; i < hits.size() && i < most; ++i) {
    out.push_back(hits[i].second->found);
    out.back().metres = dm::hypot(out.back().at.x - x, out.back().at.y - y);
  }
  return out;
}

// --- queries --------------------------------------------------------------------------

const Cluster* City::centralCluster() const {
  for (const Cluster& c : clusters_)
    if (c.central) return &c;
  return nullptr;
}

int City::axis(const Cluster& c, double h) const {
  const double d = dm::abs(dm::wrap(h - c.mainHeading));
  return dm::mn(d, dm::kPi - d) < dm::kPi / 4 ? 0 : 1;
}

LightState City::light(const Cluster& c, int ax, double t) const {
  if (!c.green.empty()) {  // a junction with a programme of its own: its phases one after the other
    double round = 0, start = 0;
    for (std::size_t i = 0; i < c.green.size(); ++i) {
      if (static_cast<int>(i) == ax) start = round;
      round += c.green[i] + c.amber + c.clear;
    }
    const double g = c.green[static_cast<std::size_t>(ax)], at = std::fmod(t + c.offset - start + round, round);
    if (at < g) return {Light::Green, g - at};
    if (at < g + c.amber) return {Light::Amber, g + c.amber - at};
    return {Light::Red, round - at};
  }
  const double T = greenA_ + greenB_ + 2 * (amber_ + allRed_);
  double q = std::fmod(t + c.offset, T);
  if (ax) q = std::fmod(q - greenA_ - amber_ - allRed_ + T, T);
  const double g = ax ? greenB_ : greenA_;
  if (q < g) return {Light::Green, g - q};
  if (q < g + amber_) return {Light::Amber, g + amber_ - q};
  return {Light::Red, T - q};
}

bool City::roadLight(double x, double y, double h, double t, LightState& out) const {
  const Cluster* best = nullptr;
  double bd = 70;
  for (const Cluster& k : clusters_) {
    const double d = dm::hypot(k.centre.x - x, k.centre.y - y);
    if (d < bd + 40 && d < 110 && (!best || d < bd)) { best = &k; bd = d; }
  }
  if (best) out = light(*best, axis(*best, h), t);
  return best != nullptr;
}

bool City::roadLight(const Crossing& c, double t, LightState& out) const {
  if (c.cluster < 0) return roadLight(c.x, c.y, c.h, t, out);
  out = {Light::Red, 1e9};
  for (int i = 0; i < 8; ++i) {
    if (!(c.stops >> i & 1)) continue;
    const LightState l = light(clusters_[static_cast<std::size_t>(c.cluster)], i, t);
    if (l.colour != Light::Red ? out.colour == Light::Red || l.left > out.left : out.colour == Light::Red && l.left < out.left) out = l;
  }
  return true;
}

const std::vector<const Edge*>& City::edgesNear(double x, double y) const {
  const auto* c = grid_.find(grid_.index(x), grid_.index(y));
  return c ? *c : noEdges();
}

City::Located City::locate(double x, double y, double h, const Edge* const* prefer, std::size_t preferCount, double z, double favour) const {
  Located best;
  double bs = 1e9;
  for (const Edge* e : edgesNear(x, y)) {
    const Projection p = e->project(x, y);
    if (!e->z.empty() ? dm::abs(e->zAt(p.s) - z) > 3 : dm::abs(z) > 3) continue;  // a road above or below this one
    double sc = dm::mx(0, p.d - e->width / 2) * 3 + p.d * 0.35 + dm::abs(dm::wrap(p.h - h)) * 5;
    for (std::size_t i = 0; i < preferCount; ++i)
      if (prefer[i] == e) { sc -= favour; break; }
    if (sc < bs) { bs = sc; best = {e, p}; }
  }
  return best;
}

double City::offRoad(double x, double y, double z) const {
  double m = 1e9;
  for (const Edge* e : edgesNear(x, y)) {
    const Projection p = e->project(x, y);
    if (!e->z.empty() ? dm::abs(e->zAt(p.s) - z) > 3 : dm::abs(z) > 3) continue;
    m = dm::mn(m, p.d - e->width / 2);
  }
  for (const Fill& f : fills_) m = dm::mn(m, dm::hypot(x - f.x, y - f.y) - f.width / 2);
  return m;
}

bool City::insideBuilding(double x, double y) const {
  const auto* cell = buildings_.empty() ? nullptr : buildingGrid_.find(buildingGrid_.index(x), buildingGrid_.index(y));
  if (!cell) return false;
  for (const Building* b : *cell) {
    const auto& p = b->outline;
    bool c = false;
    for (std::size_t i = 0, j = p.size() - 1; i < p.size(); j = i++)
      if ((p[i].y > y) != (p[j].y > y) && x < (p[j].x - p[i].x) * (y - p[i].y) / (p[j].y - p[i].y) + p[i].x) c = !c;
    if (c) return true;
  }
  return false;
}

const std::vector<const Edge*>& City::into(int64_t node) const {
  const auto it = std::lower_bound(into_.begin(), into_.end(), node, [](const auto& a, int64_t n) { return a.first < n; });
  return it != into_.end() && it->first == node ? it->second : noEdges();
}

void City::everything(Around& out) const {
  const auto all = [](std::vector<int>& v, std::size_t n) { v.resize(n); for (std::size_t i = 0; i < n; ++i) v[i] = static_cast<int>(i); };
  all(out.edges, edges_.size()); all(out.crossings, crossings_.size()); all(out.yields, yields_.size());
  all(out.notes, notes_.size()); all(out.clusters, clusters_.size()); all(out.trams, tram_.size());
}

void City::around(double x, double y, double reach, Around& out) const {
  const auto gather = [&](const CellGrid<int>& g, std::vector<int>& v) {
    v.clear();
    for (int i = g.index(x - reach); i <= g.index(x + reach); ++i)
      for (int j = g.index(y - reach); j <= g.index(y + reach); ++j)
        if (const auto* c = g.find(i, j)) v.insert(v.end(), c->begin(), c->end());
    std::sort(v.begin(), v.end());
    v.erase(std::unique(v.begin(), v.end()), v.end());
  };
  gather(tileEdges_, out.edges); gather(tileCrossings_, out.crossings); gather(tileYields_, out.yields);
  gather(tileNotes_, out.notes); gather(tileClusters_, out.clusters); gather(tileTrams_, out.trams);
}

// In a whole city the quickest way counts, not the shortest: seconds, with what lights, signs and turns usually take.
double City::stepCost(const Edge& a, const Edge& b) const {
  const double turn = dm::wrap(b.hd[0] - a.endHeading());
  double c = b.len / (dm::mn(b.limitKmh, 70) / 3.6 * 0.72) * (b.tight ? 2.4 : b.way->cls == 0 ? 1.7 : b.way->cls == 1 ? 1.15 : 1);
  if (dm::abs(turn) > 0.5) c += (turn > 0 ? 7 : 3) + dm::abs(turn) * 2;
  c += static_cast<double>(a.signals.size()) * 9 + static_cast<double>(a.yields.size()) * 3;
  return c;
}

void City::field(double x, double y, Field& out) const {
  out.cost.assign(edges_.size(), 2e9f);
  out.next.assign(edges_.size(), -1);
  using Item = std::pair<float, int32_t>;
  std::vector<Item> open;
  const auto later = [](const Item& a, const Item& b) { return a > b; };
  for (const Edge* e : edgesNear(x, y))
    if (e->project(x, y).d < 5) { out.cost[static_cast<std::size_t>(e->index)] = 0; open.push_back({0.f, e->index}); }
  std::make_heap(open.begin(), open.end(), later);
  while (!open.empty()) {
    std::pop_heap(open.begin(), open.end(), later);
    const auto [d, i] = open.back();
    open.pop_back();
    if (d > out.cost[static_cast<std::size_t>(i)]) continue;
    const Edge& n = edges_[static_cast<std::size_t>(i)];
    for (const Edge* e : n.prev) {
      const double c = whole_ ? d + n.len + dm::abs(dm::wrap(n.hd[0] - e->endHeading())) * 12 + (2 - std::min(2, n.way->cls)) * n.len * 0.12 : d + stepCost(*e, n);
      const std::size_t k = static_cast<std::size_t>(e->index);
      if (static_cast<float>(c) < out.cost[k]) { out.cost[k] = static_cast<float>(c); out.next[k] = i; open.push_back({static_cast<float>(c), e->index}); std::push_heap(open.begin(), open.end(), later); }
    }
  }
}

bool City::follow(const Field& f, const Edge* from, Route& out, bool passed) const {
  out.clear();
  if (!from || from->tram) return false;
  if (passed) {  // the place lies behind the car on this very road: round the block
    const Edge* best = nullptr;
    double least = 1e9;
    for (const Edge* n : from->next) {
      const double c = static_cast<double>(f.cost[static_cast<std::size_t>(n->index)]) + stepCost(*from, *n);
      if (c < least) { least = c; best = n; }
    }
    if (!best) return false;
    out.push_back(from);
    from = best;
  }
  if (!f.reaches(*from)) return false;
  int detours = 0;
  for (int i = from->index; i >= 0;) {
    out.push_back(&edges_[static_cast<std::size_t>(i)]);
    int n = f.next[static_cast<std::size_t>(i)];
    if (n >= 0 && out.back()->barred && !mayGoOn(out.data(), out.size(), &edges_[static_cast<std::size_t>(n)]) && ++detours < 20) {  // the shortest way on is forbidden to who comes from there: the next best
      double least = 1e9;
      for (const Edge* q : out.back()->next) {
        const double c = static_cast<double>(f.cost[static_cast<std::size_t>(q->index)]) + stepCost(*out.back(), *q);
        if (c < least && mayGoOn(out.data(), out.size(), q)) { least = c; n = q->index; }
      }
    }
    i = n;
  }
  return true;
}

uint32_t City::spread(uint32_t lanes, double metres, int of) {
  const uint32_t all = of >= 32 ? ~0u : (1u << of) - 1;
  for (int i = static_cast<int>(metres / 30); i > 0 && (lanes & all) != all; --i) lanes |= lanes << 1 | lanes >> 1;
  return lanes & all;
}

// The costs to the place are known from everywhere, so the search runs straight at it and looks aside only where the lanes do not work out.
bool City::drivable(const Field& f, const Edge* from, uint32_t lanes, Route& out, bool passed, const Steps& avoid) const {
  constexpr double kForced = 120;  // seconds: rather a detour of two minutes than a way that cannot be driven; but where there is no other, that one
  struct Step { const Edge* e; uint32_t lanes; int before; double g; };
  if (!from || from->tram || (!passed && !f.reaches(*from))) { out.clear(); return false; }
  std::vector<Step> steps{{from, lanes ? lanes : 1u, -1, 0}};
  using Item = std::pair<double, int>;
  std::vector<Item> open{{0, 0}};
  std::map<std::pair<int, uint32_t>, double> known;
  Route path;
  const auto trace = [&](int i, std::size_t most) {
    path.clear();
    for (; i >= 0 && path.size() < most; i = steps[static_cast<std::size_t>(i)].before) path.push_back(steps[static_cast<std::size_t>(i)].e);
    std::reverse(path.begin(), path.end());
  };
  while (!open.empty() && steps.size() < 60000) {
    std::pop_heap(open.begin(), open.end(), std::greater<>());
    const int at = open.back().second;
    open.pop_back();
    const Step S = steps[static_cast<std::size_t>(at)];
    if (f.cost[static_cast<std::size_t>(S.e->index)] <= 0 && !(passed && at == 0)) { trace(at, ~std::size_t{0}); out = path; return true; }
    if (at && S.g > known[{S.e->index, S.lanes}]) continue;
    if (S.e->barred) trace(at, 12);
    for (const Edge* n : S.e->next) {
      const std::size_t k = static_cast<std::size_t>(n->index);
      if (!f.reaches(*n) || (S.e->barred && !mayGoOn(path.data(), path.size(), n))) continue;
      uint32_t in = 0;
      for (int l = 0; l < S.e->lanes && l < 32; ++l)
        if ((S.lanes >> l & 1u) && laneFits(*S.e, l, *n)) in |= 1u << laneMap(*S.e, l, *n);
      double g = S.g + stepCost(*S.e, *n);
      if (!avoid.empty()) g += kForced * static_cast<double>(std::count(avoid.begin(), avoid.end(), std::pair{S.e->index, n->index}));
      if (!in) { g += kForced; in = (n->lanes >= 32 ? ~0u : (1u << n->lanes) - 1); }
      in = spread(in, n->len, n->lanes);
      const auto [was, fresh] = known.insert({{n->index, in}, g});
      if (!fresh) { if (was->second <= g) continue; was->second = g; }
      steps.push_back({n, in, at, g});
      open.push_back({g + static_cast<double>(f.cost[k]), static_cast<int>(steps.size()) - 1});
      std::push_heap(open.begin(), open.end(), std::greater<>());
    }
  }
  return follow(f, from, out, passed);
}

bool City::mayGoOn(const Edge* const* path, std::size_t n, const Edge* to) const {
  if (!n || !path[n - 1]->barred) return true;
  const Edge* last = path[n - 1];
  for (auto b = std::lower_bound(bars_.begin(), bars_.end(), last->index, [](const auto& a, int i) { return a[a.size() - 2]->index < i; }); b != bars_.end() && (*b)[b->size() - 2] == last; ++b) {
    const std::size_t m = b->size() - 1;
    if (b->back() == to && m <= n && std::equal(b->begin(), b->end() - 1, path + (n - m))) return false;
  }
  return true;
}

bool City::route(const Edge* from, double x, double y, Route& out) const {  // edge-based Dijkstra to the edge nearest (x, y)
  out.clear();
  if (!from || from->tram) return false;
  std::vector<const Edge*> goal;
  for (const Edge* e : edgesNear(x, y))
    if (e->project(x, y).d < 5) goal.push_back(e);
  std::vector<double> dist(edges_.size(), 1e9);
  std::vector<const Edge*> prev(edges_.size(), nullptr);
  dist[static_cast<std::size_t>(from->index)] = 0;
  struct Item { double d; uint32_t seq; const Edge* e; };
  const auto later = [](const Item& a, const Item& b) { return a.d > b.d || (a.d == b.d && a.seq > b.seq); };
  uint32_t seq = 0;
  std::vector<Item> open{{0, seq++, from}};
  while (!open.empty()) {
    std::pop_heap(open.begin(), open.end(), later);
    const double d = open.back().d;
    const Edge* e = open.back().e;
    open.pop_back();
    if (e != from && std::find(goal.begin(), goal.end(), e) != goal.end()) {
      for (const Edge* q = e; q; q = prev[static_cast<std::size_t>(q->index)]) out.push_back(q);
      std::reverse(out.begin(), out.end());
      return true;
    }
    if (d > dist[static_cast<std::size_t>(e->index)]) continue;
    const double h = e->endHeading();
    for (const Edge* n : e->next) {
      const double c = whole_ ? d + n->len + dm::abs(dm::wrap(n->hd[0] - h)) * 12 + (2 - std::min(2, n->way->cls)) * n->len * 0.12 : d + stepCost(*e, *n);
      const std::size_t i = static_cast<std::size_t>(n->index);
      if (c < dist[i]) { dist[i] = c; prev[i] = e; open.push_back({c, seq++, n}); std::push_heap(open.begin(), open.end(), later); }
    }
  }
  return false;
}

}  // namespace citydrive
