// One city map in, one compact city file out.   Build and use: see build.sh in this folder.
//   make_city <map.json | map.osm.pbf> <bucuresti|milano> <out.city> [lanes.json lanes_onelane.json] [clean square.json]
// The map is OpenStreetMap (c) OpenStreetMap contributors, ODbL 1.0; so is the result. Lane guesses are worked out from the same map.
// The square is unreal/data/clean/<city>.json (tools/clean_data.py): inside it, roads and their courses are taken over unchanged, with the remarks
// of people who drive there. Nothing else goes in.
#include <cstdio>
#include <ctime>
#include "citydrive/CityFile.h"
#include "fit.h"
#include "halves.h"
#include "heights.h"
#include "signs_plan.h"
#include "pack.h"

using namespace citymap;

namespace {
double ms() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return double(t.tv_sec) * 1e3 + double(t.tv_nsec) / 1e6; }

struct Words {
  std::vector<std::string> list{""};
  std::map<std::string, uint32_t> at{{"", 0}};
  uint32_t of(const std::string& s) { auto [i, fresh] = at.try_emplace(s, uint32_t(list.size())); if (fresh) list.push_back(s); return i->second; }
};

struct Section { uint32_t kind; int32_t x, y; std::string raw; };

std::string pack_(std::vector<Section> all) {
  std::string table, body;
  all.push_back({12, 0, 0, ""});
  for (Section& s : all) {
    if (s.kind == 12) { const uint32_t n = uint32_t(all.size()), sum = cf::checksum(std::string(reinterpret_cast<const char*>(&n), 4) + table); s.raw.assign(reinterpret_cast<const char*>(&sum), 4); }
    uLongf n = compressBound(s.raw.size());
    std::string z(n, 0);
    compress2(reinterpret_cast<Bytef*>(z.data()), &n, reinterpret_cast<const Bytef*>(s.raw.data()), s.raw.size(), 9);
    const pack::Section q{s.kind, s.x, s.y, uint32_t(n), uint32_t(s.raw.size()), uint32_t(crc32(0, reinterpret_cast<const Bytef*>(z.data()), uInt(n)))};
    table.append(reinterpret_cast<const char*>(&q), sizeof q);
    body.append(z, 0, n);
  }
  const uint32_t n = uint32_t(all.size());
  std::string f = "CTY1";
  f.append(reinterpret_cast<const char*>(&n), 4);
  return f + table + body;
}

// "LT|T|TR" of the lane guesser -> "left;through|through|through;right"
std::string words(const std::string& s) {
  std::string o;
  for (char c : s) { if (c == '|') { o += c; continue; } if (!o.empty() && o.back() != '|') o += ';'; o += c == 'L' ? "left" : c == 'R' ? "right" : "through"; }
  return o;
}
// The plainest arrows that let everybody go where the roads lead: left from the left lane, right from the right one.
std::string plainArrows(int n, bool L, bool T, bool R) {
  std::vector<std::string> v(size_t(n), T ? "through" : L && !R ? "left" : R && !L ? "right" : "");
  if (L) v.front() = n > 2 || !T ? "left" : "left;through";
  if (R) v.back() = T ? "through;right" : "right";
  if (!T && L && R) for (int i = 1; i + 1 < n; ++i) v[size_t(i)] = i < n / 2 ? "left" : "right";
  return join(v, '|');
}
uint8_t arrowBits(const std::string& s) {
  uint8_t b = 0;
  for (const auto& q : split(s, ';')) b |= q == "left" || q == "sharp_left" ? 1 : q == "through" ? 2 : q == "right" || q == "sharp_right" ? 4 : q == "slight_left" ? 8 : q == "slight_right" ? 16 : q == "reverse" ? 32 : q == "merge_to_left" ? 64 : q == "merge_to_right" ? 128 : 0;
  return b;
}

// Closed rings of a multipolygon from ways that only fit end to end.
std::vector<std::vector<pack::P2>> rings(std::vector<std::vector<pack::P2>> parts) {
  std::vector<std::vector<pack::P2>> out;
  while (!parts.empty()) {
    auto r = std::move(parts.back()); parts.pop_back();
    for (bool grew = true; grew && !(r.front() == r.back());) {
      grew = false;
      for (size_t i = 0; i < parts.size() && !grew; ++i) {
        auto& p = parts[i];
        if (p.back() == r.back()) std::reverse(p.begin(), p.end());
        if (!(p.front() == r.back())) continue;
        r.insert(r.end(), p.begin() + 1, p.end()); parts.erase(parts.begin() + long(i)); grew = true;
      }
    }
    if (r.size() > 3 && r.front() == r.back()) { r.pop_back(); out.push_back(std::move(r)); }
  }
  return out;
}
double area(const std::vector<pack::P2>& p) { double a = 0; for (size_t i = 0, j = p.size() - 1; i < p.size(); j = i++) a += double(p[j].x) * p[i].y - double(p[i].x) * p[j].y; return a / 2; }

uint8_t houseKind(const std::string& b) {  // the numbers of section 3
  return b == "yes" ? 0 : b == "apartments" ? 1 : b == "residential" || b == "house" || b == "detached" || b == "semidetached_house" || b == "terrace" ? 2 : b == "church" || b == "cathedral" || b == "chapel" ? 3 : b == "garage" || b == "garages" || b == "shed" || b == "kiosk" || b == "service" || b == "roof" || b == "hut" || b == "carport" ? 4 : b == "industrial" || b == "warehouse" ? 5 : 6;
}
bool wayOfSquare(const osm::Map& M, int64_t id) { static std::set<int64_t> all; if (all.empty()) for (const auto& w : M.ways) all.insert(w.id); return all.count(id); }
}  // namespace

int main(int c, char** a) {
  if (c < 4) { puts("make_city <map> <bucuresti|milano> <out.city> [lanes.json lanes_onelane.json] [clean square.json] [places/x.json]"); return 2; }
  const bool ro = std::string(a[2]) == "bucuresti";
  const double la0 = ro ? 44.4466 : 45.4518, lo0 = ro ? 26.0975 : 9.2027, k = 111320 * std::cos(la0 * M_PI / 180);
  const double t0 = ms();
  osm::Map M;
  if (std::string(a[1]).ends_with(".pbf")) { osm::Stats s; std::string e; const osm::Box box{int32_t((la0 - .25) * 1e7), int32_t((lo0 - .3) * 1e7), int32_t((la0 + .25) * 1e7), int32_t((lo0 + .3) * 1e7)}; if (!osm::readPbf(a[1], box, [](std::string_view) { return true; }, M, s, e)) { puts(e.c_str()); return 1; } }
  else if (!osm::readJson(a[1], M)) { puts("cannot read the map"); return 1; }
  printf("%s: %zu points, %zu ways, %zu relations read in %.1f s\n", a[2], M.nodes.size(), M.ways.size(), M.rels.size(), (ms() - t0) / 1e3);

  if (c > 8) {  // roads_fix.json: only what follows from the map itself, never a measure or a picture from elsewhere
    std::ifstream in(a[8]); std::string t((std::istreambuf_iterator<char>(in)), {}), e; citydrive::Json J; size_t done = 0, stale = 0;
    if (!citydrive::Json::parse(t, J, e)) { printf("%s: %s\n", a[8], e.c_str()); return 1; }
    std::unordered_map<int64_t, osm::Way*> of; for (auto& w : M.ways) of[w.id] = &w;
    for (const auto& q : J["ways"].items()) {
      const auto i = of.find(q["id"].integer()); if (i == of.end()) { ++stale; continue; }
      bool same = true; for (const auto& [k_, v] : q["was"].members()) same = same && tag(i->second->t, k_) == v.str();
      if (!same) { ++stale; printf("correction for way %lld is stale: the map has changed, left alone\n", (long long)q["id"].integer()); continue; }
      for (const auto& [k_, v] : q["set"].members()) { auto& T = i->second->t; std::erase_if(T, [&](const auto& p) { return p.first == k_; }); if (!v.str().empty()) T.emplace_back(k_, v.str()); }
      ++done;
    }
    printf("corrections: %zu ways, %zu left alone\n", done, stale);
  }

  const auto cm = [&](const osm::Node& n) { return pack::P2{int32_t(std::lround((n.lon / 1e7 - lo0) * k * 100)), int32_t(std::lround((n.lat / 1e7 - la0) * 111320 * 100))}; };
  Words W;
  W.of("(c) OpenStreetMap contributors, ODbL 1.0, openstreetmap.org/copyright");
  cf::CityFile F;
  F.name = W.of(a[2]); F.title = W.of(ro ? "Bucharest" : "Milan"); F.lat = la0; F.lon = lo0;
  Net N;
  std::unordered_map<int64_t, uint32_t> id;
  const auto point = [&](int64_t n) { auto [i, fresh] = id.try_emplace(n, uint32_t(N.node.size())); if (fresh) { const auto p = cm(*M.node(n)); N.node.push_back({p.x, p.y, 0}); N.osmNode.push_back(n); const auto t = M.nodeTags.find(n); N.tags.push_back(t == M.nodeTags.end() ? nullptr : &t->second); } return i->second; };

  // --- lanes other people worked out from the same map
  struct Hint { int n; bool told; std::string dirs; char src; double sure; };
  std::map<std::tuple<int64_t, int, int64_t>, Hint> hints;
  std::map<std::pair<int64_t, int>, std::map<int, int>> votes;
  for (int f = 4; f < std::min(c, 6); ++f) {
    std::ifstream in(a[f]); std::string s((std::istreambuf_iterator<char>(in)), {}), e; citydrive::Json J;
    if (!citydrive::Json::parse(s, J, e)) { printf("no lane guesses in %s\n", a[f]); continue; }
    for (const auto& r : J["rows"].items()) {
      const int dir = r[1].integer() > 0 ? 1 : -1, n = int(r[6].integer());
      hints[{r[0].integer(), dir, r[2].integer()}] = {n, r[7].str() == "R", r[8].str(), r[9].str().empty() ? '?' : r[9].str()[0], r[12].num()};
      if (r[7].str() != "R") ++votes[{r[0].integer(), dir}][n];
    }
  }
  const auto voted = [&](int64_t way, int dir) { const auto i = votes.find({way, dir}); if (i == votes.end()) return 0; return std::max_element(i->second.begin(), i->second.end(), [](auto& p, auto& q) { return p.second < q.second; })->first; };

  // --- houses, for the width of the roads
  Walls walls;
  {
    const auto outline = [&](const osm::Way& w) { std::vector<V> p; for (int64_t n : w.n) if (const auto* q = M.node(n)) { const auto z = cm(*q); p.push_back({z.x / 100.0, z.y / 100.0}); } return p; };
    std::set<int64_t> outer;
    for (const auto& r : M.rels) if (tag(r.t, "type") == "multipolygon" && yes(tag(r.t, "building"))) for (const auto& m : r.m) if (m.type == 1 && m.role != "inner") outer.insert(m.ref);
    for (const auto& w : M.ways) if ((yes(tag(w.t, "building")) && tag(w.t, "building") != "roof" && number(tag(w.t, "layer")) >= 0 && number(tag(w.t, "min_height")) < 3) || outer.count(w.id)) { auto p = outline(w); if (p.size() > 3 && p.front().x == p.back().x && p.front().y == p.back().y) p.pop_back(); walls.add(p); }
  }
  std::unordered_map<int64_t, std::set<int64_t>> ofSquare;  // way -> its points in the hand-made square. There it stays in one piece and where it is; outside it is a road like any other
  if (c > 6) { std::ifstream in(a[6]); std::string t((std::istreambuf_iterator<char>(in)), {}), e; citydrive::Json J; if (citydrive::Json::parse(t, J, e)) for (const auto& w : J["ways"].items()) { const int64_t w_ = w["id"].integer(); auto& own = ofSquare[wayOfSquare(M, w_) ? w_ : w_ / 10]; for (const auto& n : w["n"].items()) own.insert(n.integer()); } }
  std::unordered_map<int64_t, int> usedBy;
  for (const auto& w : M.ways) if (rankOf(tag(w.t, "highway")) != None || !tag(w.t, "railway").empty()) for (size_t j = 0; j < w.n.size(); ++j) if (!j || w.n[j] != w.n[j - 1]) ++usedBy[w.n[j]];
  Room room;
  // --- roads. First those cars drive on, then what only the picture needs
  std::map<std::tuple<std::string, bool, int>, std::map<int, int>> street;  // name, one-way, class -> lanes of its other pieces, one direction
  for (const auto& w : M.ways) { const Rank r = rankOf(tag(w.t, "highway")); if (r == None || r > Motorway || tag(w.t, "name").empty()) continue; const int n = int(number(tag(w.t, "lanes"))); const bool one = tag(w.t, "oneway") == "yes" || tag(w.t, "oneway") == "-1"; if (n > 0) ++street[{tag(w.t, "name"), one, r}][one ? n : (n + 1) / 2]; }
  const auto like = [&](const osm::Way& w, bool one, Rank r) { const auto i = street.find({tag(w.t, "name"), one, r}); if (i == street.end()) return 0; return std::max_element(i->second.begin(), i->second.end(), [](auto& p, auto& q) { return p.second < q.second; })->first; };
  for (int pass = 0; pass < 2; ++pass)
    for (const auto& w : M.ways) {
      const auto& h = tag(w.t, "highway");
      const Rank rank = rankOf(h);
      if (rank == None || tag(w.t, "area") == "yes") continue;
      const bool drive = rank <= Motorway && carsMay(w.t);
      if (drive != (pass == 0)) continue;
      Road r;
      r.way = &w; r.rank = rank; r.link = h.ends_with("_link"); r.drivable = drive;
      const auto &one = tag(w.t, "oneway"), &jn = tag(w.t, "junction");
      r.ring = jn == "roundabout" || jn == "circular"; r.circle = jn == "circular";  // "circular": round, but by the map without the rule of a roundabout
      r.one = one == "yes" || one == "1" || one == "true" || one == "-1" || (one != "no" && (r.ring || rank == Motorway));
      r.reversed = one == "-1";
      std::array<Guess, 2> g{Guess{voted(w.id, 1)}, Guess{voted(w.id, -1)}};
      const int l = like(w, r.one, rank);
      lanes(r, g, {l, l});
      rules(r, ro); sizes(r);
      if (rank >= Service && r.said[cf::SaidWidth] != cf::Mapped) { r.width = rank == Service ? 3.6 : rank == BusOnly ? 3.5 * (r.one ? 1 : 2) : 5; r.lane = r.one || rank != Service ? 3 : 1.8; r.shift = 0; }
      const auto add = [&](Road&& q) {
        if (!drive || r.ring || number(tag(w.t, "layer")) != 0 || yes(tag(w.t, "tunnel")) || yes(tag(w.t, "covered"))) { N.road.push_back(std::move(q)); return; }
        const auto own = ofSquare.find(w.id);
        const auto inside = [&](size_t j) { return own != ofSquare.end() && own->second.count(N.osmNode[q.n[j]]) && own->second.count(N.osmNode[q.n[j + 1]]); };
        for (size_t from = 0, to; from + 1 < q.n.size(); from = to) {
          const bool in_ = inside(from); to = from + 1; while (to + 1 < q.n.size() && inside(to) == in_) ++to;
          Road part = q; part.n.assign(q.n.begin() + long(from), q.n.begin() + long(to) + 1);
          if (in_) { N.road.push_back(std::move(part)); continue; }
          std::vector<V> at_; std::vector<char> free_; for (uint32_t k_ : part.n) { at_.push_back(N.place(k_)); free_.push_back(usedBy[N.osmNode[k_]] < 2); }
          for (Road& piece : room.parts(walls, part, at_, free_)) N.road.push_back(std::move(piece));
        }
      };
      std::vector<int64_t> run;
      const auto close = [&] { if (run.size() > 1) { Road q = r; if (r.reversed) std::reverse(run.begin(), run.end()); for (int64_t n : run) if (const uint32_t p = point(n); q.n.empty() || q.n.back() != p) q.n.push_back(p); if (q.n.size() > 1) add(std::move(q)); } run.clear(); };
      for (int64_t n : w.n) if (M.node(n)) run.push_back(n); else close();
      close();
    }
  uint32_t drivable = 0;
  while (drivable < N.road.size() && N.road[drivable].drivable) ++drivable;
  for (const auto& w : M.ways) {
    const auto& q = tag(w.t, "railway");
    if (q != "tram" && q != "rail" && q != "light_rail" && q != "narrow_gauge") continue;
    if (yes(tag(w.t, "tunnel")) && q == "rail" && number(tag(w.t, "layer")) < -1) continue;  // deep under everything
    cf::Rail r; r.id = w.id; r.kind = q == "tram" ? 0 : 1; r.oneWay = tag(w.t, "oneway") == "yes"; r.layer = int8_t(number(tag(w.t, "layer")));
    for (int64_t n : w.n) if (M.node(n)) if (const uint32_t p = point(n); r.nodes.empty() || r.nodes.back() != p) r.nodes.push_back(p);
    if (r.nodes.size() > 1) F.net.rails.push_back(std::move(r));
  }
  N.at.resize(N.node.size());
  for (size_t i = 0; i < drivable; ++i) for (size_t j = 0; j < N.road[i].n.size(); ++j) N.at[N.road[i].n[j]].push_back({int(i), int(j)});

  size_t against = 0, bumps = 0;
  // --- the square: its roads are the ones the hand-made ground was built from
  citydrive::Json square; struct Piece { const citydrive::Json* w; std::unordered_map<int64_t, size_t> at; }; std::unordered_map<int64_t, std::vector<Piece>> pieces; std::set<int> fixed;
  if (c > 6) {
    std::ifstream in(a[6]); std::string s((std::istreambuf_iterator<char>(in)), {}), e;
    if (!citydrive::Json::parse(s, square, e)) { printf("square: %s\n", e.c_str()); return 1; }
    for (const auto& [k_, v] : square["sources"].members()) if (k_ != "osm" && k_ != "driver") { printf("the square has a source that may not go in: %s\n", k_.c_str()); return 1; }
    for (const auto& w : square["ways"].items()) { Piece q{&w, {}}; size_t i = 0; for (const auto& n : w["n"].items()) q.at[n.integer()] = i++; int64_t way = w["id"].integer(); if (!wayOfSquare(M, way)) way /= 10; pieces[way].push_back(std::move(q)); }
    for (uint32_t i = 0; i < drivable; ++i) {
      Road& r = N.road[i]; const auto f = pieces.find(r.way->id);
      if (f == pieces.end()) continue;
      for (const Piece& q : f->second) {
        size_t in_ = 0; for (uint32_t n : r.n) in_ += q.at.count(N.osmNode[n]);
        if (in_ < 2 || in_ * 2 < r.n.size()) continue;
        const auto& w = *q.w; const int lanes_ = int(w["lanes"].integer());
        if (r.one && r.bus[1] && r.car[0] + r.bus[1] == lanes_) { r.lane = w["lw"].num(); r.width = w["w"].num(); r.shift = 1.625; fixed.insert(int(i)); ++against; break; }  // the lessons count the lane of the buses that come the other way as one of ours: same ground, true directions
        r.car[0] = r.one ? lanes_ : std::max(1, lanes_ / 2); r.car[1] = r.one ? 0 : r.car[0]; r.bus[0] = r.bus[1] = 0; r.cycle[0] = r.cycle[1] = cf::NoCycle; r.lane = w["lw"].num();
        r.park[0] = w["pr"].truthy() ? cf::Parallel : cf::NoParking; r.park[1] = w["pl"].truthy() ? cf::Parallel : cf::NoParking; r.limit = int(w["lim"].integer()); if (r.one) r.turns[0] = w["turn"].str();
        r.width = w["w"].num(); r.shift = 1.05 * (int(w["pl"].truthy()) - int(w["pr"].truthy())); fixed.insert(int(i)); break;
      }
    }
  }
  // --- no road into a house
  size_t squeezed = 0, through = 0;
  const auto fit = [&](size_t i) { Road& r = N.road[i]; if (fixed.count(int(i)) || number(tag(r.way->t, "layer")) != 0 || yes(tag(r.way->t, "tunnel")) || yes(tag(r.way->t, "covered"))) return; std::vector<V> p = r.p; if (p.empty()) for (uint32_t n : r.n) p.push_back(N.place(n)); const double W = freeWidth(walls, p); if (W == 0) { ++through; return; } squeezed += squeeze(r, W); };
  for (size_t i = 0; i < drivable; ++i) fit(i);

  // --- where roads share a point the map draws them through it even when they lie side by side: give them a course of their own
  for (Road& r : N.road) if (r.p.empty()) for (uint32_t n : r.n) r.p.push_back(N.place(n));
  Halves halves_; halves_.narrow(N.road, drivable, fixed);
  const auto away = [&](int i, bool start) { const Road& r = N.road[size_t(i)]; const auto& n = r.n; return start ? head(N.place(n[0]), N.place(n[1])) : head(N.place(n.back()), N.place(n[n.size() - 2])); };
  size_t halves = 0, forks = 0;
  const auto aside = [&](int i, bool start, double off) {  // off to the right of the direction of travel, fading out over 45 m
    Road& r = N.road[size_t(i)]; std::vector<double> s{0};
    for (size_t j = 1; j < r.n.size(); ++j) s.push_back(s.back() + len(N.place(r.n[j]) - N.place(r.n[j - 1])));
    const double L = s.back(), fade = std::min(45.0, L);
    for (size_t j = 0; j < r.n.size(); ++j) {
      const double d = start ? s[j] : L - s[j];
      if (d >= fade && d > 0) continue;
      const size_t q = std::min(j, r.n.size() - 2); const double h = head(N.place(r.n[q]), N.place(r.n[q + 1])), w = off * (d == 0 ? 1 : std::pow(1 - d / fade, .8));
      r.p[j].x += std::sin(h) * w; r.p[j].y -= std::cos(h) * w;
    }
    r.moved = true;
  };
  for (uint32_t n = 0; n < N.node.size(); ++n) {
    struct Tip { int road; bool start; double h; };
    std::vector<Tip> T;
    for (auto [i, j] : N.at[n]) { if (j == 0) T.push_back({i, true, away(i, true)}); if (j + 1 == int(N.road[size_t(i)].n.size())) T.push_back({i, false, away(i, false)}); }
    if (T.size() < 3) continue;
    // a divided road joins an undivided one at a point on the centre line: each half ends on its own side of it
    for (const Tip& t : T) {
      const Road& two = N.road[size_t(t.road)];
      if (two.one) continue;
      std::vector<Tip> half;
      for (const Tip& q : T) if (N.road[size_t(q.road)].one && std::abs(wrap(q.h - t.h - M_PI)) < 0.7) half.push_back(q);
      if (half.size() != 2 || half[0].start == half[1].start) continue;
      for (const Tip& q : half) {
        // onto the two-way road goes the half that ends here; seen in its own direction of travel, its side of the road is to the right
        const bool with = q.start != t.start;  // does this half run along the drawing direction of the two-way road?
        const int side = with ? 0 : 1;
        aside(q.road, q.start, two.car[side] * two.lane / 2 + (with ? two.shift : -two.shift) - N.road[size_t(q.road)].shift);
      }
      ++halves;
    }
    // one road forks into two, or two become one: side by side, not on top of each other
    for (bool start : {true, false}) {
      std::vector<Tip> A, B;
      for (const Tip& q : T) if (N.road[size_t(q.road)].one) (q.start == start ? A : B).push_back(q);
      if (A.size() != 2 || B.size() != 1 || T.size() != 3) continue;
      const double d = wrap(A[0].h - A[1].h), back = B[0].h + M_PI;
      if (std::abs(d) > 0.8 || std::abs(wrap(A[0].h - back)) > 1 || std::abs(wrap(A[1].h - back)) > 1) continue;
      if (d < 0) std::swap(A[0], A[1]);  // A[0] is now the left one, looking away from the point
      const Road &l = N.road[size_t(A[0].road)], &r = N.road[size_t(A[1].road)], &m = N.road[size_t(B[0].road)];
      const double wl = l.car[0] * l.lane, wr = r.car[0] * r.lane, w = std::max(m.car[0] * m.lane, std::max(wl, wr));
      const double ol = -w / 2 + wl / 2 + m.shift - l.shift, orr = w / 2 - wr / 2 + m.shift - r.shift;  // in the direction that leads away from the point
      aside(A[0].road, start, start ? ol : -ol); aside(A[1].road, start, start ? orr : -orr);
      ++forks;
    }
  }
  size_t taken = 0;
  for (uint32_t i = 0; i < drivable; ++i) if (const auto f = pieces.find(N.road[i].way->id); f != pieces.end())
    for (const Piece& q : f->second) {
      Road& r = N.road[i]; const auto& own = (*q.w)["p"]; bool any = false;
      for (size_t j = 0; j < r.n.size(); ++j) if (const auto k_ = q.at.find(N.osmNode[r.n[j]]); k_ != q.at.end()) {
        if (own.isArray()) { const auto& v = own[k_->second]; r.p[j] = {v[0].num(), v[1].num()}; any = true; } else if (len(N.place(r.n[j])) < square["R"].num() - 60) r.p[j] = N.place(r.n[j]);
      }
      if (any) { r.moved = true; ++taken; }
    }
  {  // moved aside, but never so close to a house that a lane is lost: such a road stays where it was
    const std::vector<Road> was = N.road; std::set<int> stay = fixed;
    const auto lanes = [&](const Road& q) { Road r = q; if (number(tag(r.way->t, "layer")) == 0 && !yes(tag(r.way->t, "tunnel")) && !yes(tag(r.way->t, "covered"))) if (const double w = freeWidth(walls, r.p); w > 0) squeeze(r, w); return r.car[0] + r.car[1]; };
    for (int turn = 0; turn < 4; ++turn) {
      halves_.pushed = 0; halves_.after = halves_.most = 0; halves_.push(N.road, drivable, uint32_t(N.node.size()), walls, stay);
      const size_t many = stay.size();
      for (uint32_t i = 0; i < drivable; ++i) if (N.road[i].one && N.road[i].moved && !stay.count(int(i)) && lanes(N.road[i]) < lanes(was[i])) stay.insert(int(i));
      if (stay.size() == many || turn == 3) break;
      N.road = was;
    }
    printf("roads left in place because moving them would cost a lane: %zu\n", stay.size() - fixed.size());
  }
  printf("carriageways that lay on the oncoming one: %zu roads, %.1f km; %zu with narrower lanes, %zu moved aside, %.1f km left (at most %.2f m aside)\n", halves_.roads, halves_.before / 1000, halves_.narrowed, halves_.pushed, halves_.after / 1000, halves_.most);
  for (Road& r : N.road) if (r.moved) { bool same_ = true; for (size_t j = 0; j < r.n.size(); ++j) same_ = same_ && len(r.p[j] - N.place(r.n[j])) < 0.005; if (same_) r.moved = false; }
  for (uint32_t i = 0; i < drivable; ++i) if (N.road[i].moved) fit(i);
  for (Road& r : N.road) r.measure();

  const auto H = heights(N, F.net.rails);

  // --- junctions, lights, signs, crossings
  Planner P(N, F.net);
  P.amber = ro ? 3 : 4; P.romania = ro;
  P.group(); P.lights(); P.trams(); P.signs(); P.zebras();

  // --- the core's roads
  size_t told[4] = {}, multi = 0, guessedArrows = 0, plain = 0, cleaned = 0;
  F.net.drivable = drivable; F.net.nodes = N.node;
  const auto P2 = [](V p) { return cf::P2{int32_t(std::lround(p.x * 100)), int32_t(std::lround(p.y * 100))}; };
  static const uint8_t cls[] = {0, 0, 1, 2, 3, 3, 3, 0, 1, 0};
  for (size_t i = 0; i < N.road.size(); ++i) {
    Road& r = N.road[i]; const Tags& t = r.way->t;
    cf::Road o;
    o.id = r.way->id; o.name = W.of(r.name()); o.turns[0] = W.of(r.turns[0]); o.turns[1] = W.of(r.turns[1]);
    o.kind = uint8_t(r.rank == Living ? cf::Living : r.rank == Side ? cf::Residential : r.rank == Collector ? cf::Tertiary : r.rank == Main ? cf::Secondary : r.rank == Boulevard ? cf::Primary : r.rank == Express ? cf::Trunk : r.rank == Motorway ? cf::Motorway : r.rank == Service ? cf::Service : r.rank == BusOnly ? cf::Busway : cf::Pedestrian);
    o.cls = cls[r.rank];
    for (int d = 0; d < 2; ++d) { o.lanes[d] = uint8_t(d && r.one ? 0 : std::max(1, r.car[d])); o.bus[d] = uint8_t(r.bus[d]); o.cycle[d] = r.cycle[d]; o.park[d] = r.park[d]; }
    o.limit = uint8_t(r.limit); o.surface = r.surface; o.headroom = uint8_t(std::min(25.0, number(tag(t, "maxheight"))) * 10); o.layer = int8_t(number(tag(t, "layer")));
    o.flags = uint16_t((r.one ? cf::OneWay : 0) | (r.noPaint ? cf::NoPaint : 0) | (yes(tag(t, "bridge")) ? cf::Bridge : 0) | (yes(tag(t, "tunnel")) ? cf::Tunnel : 0) | (r.ring ? cf::Ring : 0) | (r.drivable ? 0 : cf::NoCars) | (yes(tag(t, "covered")) ? cf::Covered : 0) | (r.link ? cf::Link : 0) | (yes(tag(t, "embedded_rails")) ? cf::TramIn : 0) | (r.narrow ? cf::Narrow : 0) | (r.name().starts_with("Pia") && !r.name().starts_with("Pian") ? cf::Square : 0));
    o.laneWidth = uint16_t(std::lround(r.lane * 100)); o.width = uint16_t(std::lround(r.width * 100)); o.shift = int16_t(std::lround(r.shift * 100));
    for (auto [what, who] : r.said) o.said |= uint16_t(who << 2 * what);
    o.nodes = r.n;
    if (r.moved) for (V p : r.p) o.course.push_back(P2(p));
    if (i < drivable) ++told[r.said[cf::SaidLanes]];
    F.net.roads.push_back(std::move(o));
  }
  // --- turns that are not allowed
  std::unordered_map<int64_t, std::vector<uint32_t>> roadsOf;
  for (uint32_t i = 0; i < drivable; ++i) roadsOf[N.road[i].way->id].push_back(i);
  size_t banned = 0, unfit = 0, outside = 0, overWay = 0, onlyOut = 0; std::vector<TurnRule> turnRules;
  const auto pointsOf = [&](uint32_t e) -> const std::vector<uint32_t>& { return N.road[e].n; };
  const auto touches = [&](uint32_t e, uint32_t n) { const auto& v = pointsOf(e); return std::find(v.begin(), v.end(), n) != v.end(); };
  for (const auto& r : M.rels) {
    const auto& t = tag(r.t, "restriction");
    if (tag(r.t, "type") != "restriction" || t.empty() || t.find('@') != std::string::npos || !tag(r.t, "day_on").empty()) continue;
    const auto free_ = split(tag(r.t, "except"), ';');
    if (std::any_of(free_.begin(), free_.end(), [](const std::string& v) { return v == "motorcar" || v == "motor_vehicle" || v == "vehicle"; })) continue;
    std::vector<uint32_t> f, z, over; int64_t v = 0;
    for (const auto& m : r.m) { if (m.role == "via" && m.type == 0) v = m.ref; if (m.type != 1) continue; const auto q = roadsOf.find(m.ref); if (q == roadsOf.end()) continue; auto& to = m.role == "from" ? f : m.role == "to" ? z : over; if (m.role == "from" || m.role == "to" || m.role == "via") to.insert(to.end(), q->second.begin(), q->second.end()); }
    const bool only = t.starts_with("only");
    if (const auto q = id.find(v); v && q != id.end()) {
      const uint32_t n = q->second; bool any = false; std::erase_if(f, [&](uint32_t e) { return !touches(e, n); }); std::erase_if(z, [&](uint32_t e) { return !touches(e, n); });
      for (uint32_t i : f) {
        if (!only) { for (uint32_t j : z) if (j != i) { F.net.bans.push_back({i, n, j, 0}); any = true; } if (t == "no_u_turn") any = true; }
        else { any = true; if (z.empty()) ++onlyOut;                                       // the one way on is no road for cars here: all the others stay forbidden
          for (auto [j, k_] : N.at[n]) if (uint32_t(j) != i && std::find(z.begin(), z.end(), uint32_t(j)) == z.end()) F.net.bans.push_back({i, n, uint32_t(j), 0}); }
        if (any) turnRules.push_back({i, n, t});
      }
      ++(any ? banned : f.empty() ? outside : unfit);
    } else if (!over.empty()) {                                                             // over a whole road: what is allowed at its end depends on where one came from
      if (f.empty() || z.empty()) { ++outside; continue; }
      const auto meets = [&](const std::vector<uint32_t>& A, const std::vector<uint32_t>& B, uint32_t& at) { for (uint32_t i : A) for (uint32_t j : B) for (uint32_t n : {pointsOf(i).front(), pointsOf(i).back()}) if (touches(j, n)) { at = n; return true; } return false; };
      uint32_t in = 0, out_ = 0; if (!meets(f, over, in) || !meets(z, over, out_)) { ++unfit; continue; }
      std::set<uint32_t> no; if (!only) no.insert(z.begin(), z.end()); else for (auto [j, k_] : N.at[out_]) if (std::find(z.begin(), z.end(), uint32_t(j)) == z.end() && std::find(over.begin(), over.end(), uint32_t(j)) == over.end()) no.insert(uint32_t(j));
      for (uint32_t i : f) if (touches(i, in)) { for (uint32_t j : no) if (touches(j, out_)) F.bars.push_back({i, j, over}); if (t == "no_u_turn") turnRules.push_back({i, in, t}); }
      ++overWay;
    } else ++outside;
  }
  std::sort(F.net.bans.begin(), F.net.bans.end(), [](auto& x, auto& y) { return std::tie(x.from, x.via, x.to) < std::tie(y.from, y.via, y.to); });
  F.net.bans.erase(std::unique(F.net.bans.begin(), F.net.bans.end()), F.net.bans.end());
  // arrows where the map has none: from the lane guesser if its lanes are ours, else the plainest that fit the roads. A ban always beats a guess.
  std::unordered_map<uint64_t, std::vector<const cf::Ban*>> bansAt;
  for (const cf::Ban& b : F.net.bans) bansAt[uint64_t(b.from) << 32 | b.via].push_back(&b);
  const auto allowed = [&](uint32_t from, uint32_t via, uint32_t to) {
    const auto q = bansAt.find(uint64_t(from) << 32 | via);
    if (q == bansAt.end()) return true;
    bool only = false, named = false;
    for (const cf::Ban* b : q->second) { if (b->only) { only = true; named |= b->to == to; } else if (b->to == to) return false; }
    return !only || named;
  };
  for (uint32_t n = 0; n < N.node.size(); ++n) {
    if (P.arms(n) < 3) continue;
    for (const Step& s : P.into(n)) {
      const Road& r = N.road[size_t(s.road)]; const int d = s.dir < 0, cars = r.car[d];
      if (cars < 2 || !r.turns[d].empty() || r.ring) continue;
      ++multi;
      bool L = false, T = false, R = false;
      const double h = P.inHead(s);
      for (const Step& o : P.outOf(n)) { if ((o.road == s.road && o.dir != s.dir) || !allowed(uint32_t(s.road), n, uint32_t(o.road))) continue; const double g = wrap(P.outHead(o) - h); if (std::abs(g) < 0.55) T = true; else if (g > 0 && g < 2.6) L = true; else if (g < 0 && g > -2.6) R = true; }
      if (!L && !R) continue;
      const auto it = hints.find({r.way->id, r.one ? 1 : s.dir, N.osmNode[n]});
      cf::Arrows q; q.road = uint32_t(s.road); q.k = uint32_t(s.k); q.back = s.dir < 0; q.said = cf::Invented;
      std::string v, guess = it != hints.end() ? it->second.dirs : "";
      {  // out with directions that lead nowhere or are not allowed; a lane without any left spoils the whole guess
        bool bad = false; auto lanes = split(guess, '|');
        for (auto& lane : lanes) { std::erase_if(lane, [&](char q) { return !(q == 'L' ? L : q == 'R' ? R : T); }); bad |= lane.empty(); }
        const std::string o = join(lanes, '|');
        if (o != guess) ++cleaned;
        guess = bad ? "" : o;
      }
      if (it != hints.end() && it->second.n == cars && guess.find_first_of("LR") != std::string::npos) { v = words(guess); q.said = it->second.sure >= 0.5 ? cf::Inferred : cf::Invented; ++guessedArrows; }
      else { v = plainArrows(cars, L, T, R); ++plain; }
      q.turns = W.of(v);
      F.net.arrows.push_back(q);
    }
  }
  std::sort(F.net.arrows.begin(), F.net.arrows.end(), [](auto& x, auto& y) { return std::tie(x.road, x.k, x.back) < std::tie(y.road, y.k, y.back); });
  for (const Junction& j : P.J) { cf::Junction o; o.at = P2(j.c); o.radius = uint16_t(std::lround(j.radius * 10)); o.nodes = j.n; F.net.junctions.push_back(std::move(o)); }


  SignPlan plan(N, F, P, turnRules, ro);
  if (c > 7) { std::ifstream in(a[7]); std::string t((std::istreambuf_iterator<char>(in)), {}), e; citydrive::Json J; if (citydrive::Json::parse(t, J, e)) for (const auto& q : J["outline"].items()) plan.outline.push_back({q[0].num(), q[1].num()}); }  // the hand-made ground
  plan.all();
  // --- everything beside the road
  const auto line = [&](const osm::Way& w) { std::vector<pack::P2> p; for (int64_t n : w.n) if (const auto* q = M.node(n)) p.push_back(cm(*q)); return p; };
  std::unordered_map<int64_t, const osm::Way*> wayOf;
  for (const auto& w : M.ways) wayOf[w.id] = &w;
  struct Beside { pack::Tile t; std::string yards, areas, facts; size_t nYards = 0, nAreas = 0, nFacts = 0; pack::W wy, wa, wf; int64_t idY = 0, idF = 0; };
  std::map<std::pair<int, int>, Beside> tiles;
  const auto tile = [&](pack::P2 p) -> Beside& {
    const std::pair<int, int> q{int(std::floor(p.x / 25600.0)), int(std::floor(p.y / 25600.0))};
    auto [i, fresh] = tiles.try_emplace(q);
    if (fresh) for (pack::W* w : {&i->second.wy, &i->second.wa}) { w->x = q.first * 25600; w->y = q.second * 25600; }
    return i->second;
  };
  size_t houses = 0, courts = 0, known = 0, trees = 0, areas = 0;
  const auto areaKind = [](const Tags& t) {
    const auto &l = tag(t, "leisure"), &u = tag(t, "landuse"), &n = tag(t, "natural"), &m = tag(t, "amenity"), &w = tag(t, "waterway"), &h = tag(t, "highway");
    return n == "water" || w == "riverbank" || w == "dock" || u == "basin" || u == "reservoir" || l == "swimming_pool" ? 2 : l == "park" || l == "garden" ? 1 : n == "wood" || u == "forest" || n == "scrub" ? 3 : l == "playground" || l == "pitch" ? 5 : u == "cemetery" || m == "grave_yard" ? 6 : u == "railway" ? 7 : m == "parking" ? 8 : u == "grass" || u == "meadow" || u == "village_green" || u == "flowerbed" || n == "grassland" ? 0
         : h == "pedestrian" || h == "footway" || tag(t, "place") == "square" ? 4 : -1;
  };
  const auto put = [&](uint8_t kind, const std::vector<pack::P2>& p, const std::vector<std::vector<pack::P2>>& holes) { Beside& b = tile(p[0]); b.wa.b(kind); b.wa.line(p); b.wa.u(holes.size()); for (auto& q : holes) b.wa.line(q); ++b.nAreas; ++areas; };
  // points on the lanes of all roads for cars, to find buildings that stand over one
  std::unordered_map<int64_t, std::vector<V>> lanesAt;
  const auto cellOf = [](double v) { return int64_t(std::floor(v / 20)); };
  for (uint32_t i = 0; i < drivable; ++i) {
    const Road& r = N.road[i];
    for (size_t j = 1; j < r.p.size(); ++j) {
      const double l = len(r.p[j] - r.p[j - 1]), h = head(r.p[j - 1], r.p[j]);
      for (double s = 0; s < l; s += 3) for (double o : {-r.width / 2 + .4, 0.0, r.width / 2 - .4}) { const V q{r.p[j - 1].x + std::cos(h) * s + std::sin(h) * o, r.p[j - 1].y + std::sin(h) * s - std::cos(h) * o}; lanesAt[cellOf(q.x) << 32 ^ (cellOf(q.y) & 0xffffffff)].push_back(q); }
    }
  }
  size_t over = 0;
  const auto onRoad = [&](const std::vector<pack::P2>& p) {
    double x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (auto q : p) { x0 = std::min(x0, q.x / 100.0); x1 = std::max(x1, q.x / 100.0); y0 = std::min(y0, q.y / 100.0); y1 = std::max(y1, q.y / 100.0); }
    for (int64_t x = cellOf(x0); x <= cellOf(x1); ++x) for (int64_t y = cellOf(y0); y <= cellOf(y1); ++y) {
      const auto g = lanesAt.find(x << 32 ^ (y & 0xffffffff));
      if (g != lanesAt.end()) for (V v : g->second) { bool in = false; for (size_t i = 0, j = p.size() - 1; i < p.size(); j = i++) { const double ax = p[i].x / 100.0, ay = p[i].y / 100.0, bx = p[j].x / 100.0, by = p[j].y / 100.0; if ((ay > v.y) != (by > v.y) && v.x < (bx - ax) * (v.y - ay) / (by - ay) + ax) in = !in; } if (in) return true; }
    }
    return false;
  };
  const auto house = [&](int64_t ident, const Tags& t, std::vector<pack::P2> p, std::vector<std::vector<pack::P2>> holes) {
    const auto &b = tag(t, "building"), &part = tag(t, "building:part");
    pack::House h; h.id = ident;
    const double H_ = number(tag(t, "height")), L = number(tag(t, "building:levels"));
    h.height = uint16_t(std::clamp(H_, 0.0, 400.0) * 10); h.levels = uint8_t(std::clamp(L, 0.0, 200.0)); h.flags = uint8_t((H_ > 0) | (L > 0) << 1 | (yes(b) ? 0 : 4) | (holes.empty() ? 0 : 8));
    h.kind = houseKind(b);
    const auto& rs = tag(t, "roof:shape"); h.roof = rs.empty() ? 0 : rs == "flat" ? 1 : rs == "gabled" ? 2 : rs == "hipped" ? 3 : rs == "mansard" ? 4 : 5;
    h.name = W.of(tag(t, "name")); const auto& col = tag(t, "building:colour"); h.colour = col.size() == 7 ? uint32_t(strtoul(col.c_str() + 1, nullptr, 16)) + 1 : 0;
    if (area(p) < 0) std::reverse(p.begin(), p.end());
    for (auto& q : holes) if (area(q) > 0) std::reverse(q.begin(), q.end());
    if (onRoad(p)) { h.flags |= 16; ++over; }
    Beside& B = tile(p[0]);
    ++houses; known += h.flags & 3 ? 1 : 0;
    // facts for the look of it: use, year, protection, condition, base of a part
    const auto& sd = !tag(t, "start_date").empty() ? tag(t, "start_date") : tag(t, "building:year");
    int year = 0; for (size_t i = 0; i + 4 <= sd.size() && !year; ++i) if (std::all_of(sd.begin() + long(i), sd.begin() + long(i) + 4, [](char q) { return q >= '0' && q <= '9'; })) year = atoi(sd.substr(i, 4).c_str());
    if (year < 1200 || year > 2030) year = 0;
    const std::string use = !yes(b) ? "part:" + part : b;
    const auto& shop = !tag(t, "shop").empty() ? tag(t, "shop") : tag(t, "amenity");
    const uint8_t f = uint8_t((yes(tag(t, "heritage")) || !tag(t, "ref:RO:lmi").empty() ? 1 : 0) | (yes(tag(t, "historic")) ? 2 : 0) | (tag(t, "building:condition") == "bad" || tag(t, "building:condition") == "poor" || yes(tag(t, "ruins")) || yes(tag(t, "abandoned")) ? 4 : 0) | (!tag(t, "ref:RO:risc_seismic").empty() || !tag(t, "earthquake:risk").empty() || !tag(t, "seismic_risk").empty() ? 8 : 0));
    const double low = std::max(number(tag(t, "min_height")), number(tag(t, "building:min_level")) * 3);
    if (use != "yes" || year || f || !shop.empty() || low > 0) { pack::W& w = B.wf; w.i(ident - B.idF); B.idF = ident; w.u(W.of(use)); w.u(uint64_t(year)); w.b(f); w.u(W.of(shop)); w.u(uint64_t(std::clamp(low, 0.0, 300.0) * 10)); ++B.nFacts; }
    if (!holes.empty()) {
      ++courts;
      pack::W& w = B.wy; w.i(h.id - B.idY); B.idY = h.id; w.u(h.height); w.b(h.levels); w.b(h.kind); w.b(h.roof); w.b(h.flags); w.u(h.name); w.u(h.colour); w.line(p); w.u(holes.size()); for (auto& q : holes) w.line(q); ++B.nYards;
    } else { h.p = std::move(p); B.t.houses.push_back(std::move(h)); }
  };
  std::set<int64_t> used;  // ways that only draw the outline of a relation
  for (const auto& r : M.rels) {
    if (tag(r.t, "type") != "multipolygon") continue;
    const bool b = yes(tag(r.t, "building")) || yes(tag(r.t, "building:part"));
    const int kind = b ? -1 : areaKind(r.t);
    if (!b && kind < 0) continue;
    std::vector<std::vector<pack::P2>> o, i;
    for (const auto& m : r.m) if (m.type == 1) if (const auto w = wayOf.find(m.ref); w != wayOf.end()) { auto p = line(*w->second); if (p.size() < 2) continue; (m.role == "inner" ? i : o).push_back(std::move(p)); if (m.role != "inner") used.insert(m.ref); }
    auto O = rings(std::move(o)), I = rings(std::move(i));
    int64_t nr = -r.id * 10;  // relations count below zero, a ring at a time
    for (auto& p : O) {
      std::vector<std::vector<pack::P2>> mine;
      for (auto& q : I) { bool in = false; for (size_t x = 0, y = p.size() - 1; x < p.size(); y = x++) if ((p[x].y > q[0].y) != (p[y].y > q[0].y) && q[0].x < double(p[y].x - p[x].x) * (q[0].y - p[x].y) / double(p[y].y - p[x].y) + p[x].x) in = !in; if (in || O.size() == 1) mine.push_back(q); }
      if (b) house(nr--, r.t, p, mine); else put(uint8_t(kind), p, mine);
    }
  }
  for (const auto& w : M.ways) {
    const bool closed = w.n.size() > 3 && w.n.front() == w.n.back();
    auto p = line(w);
    if (p.size() < 2) continue;
    if (closed && p.size() > 3 && p.front() == p.back()) {
      p.pop_back();
      if (yes(tag(w.t, "building")) || yes(tag(w.t, "building:part"))) { if (!used.count(w.id) || yes(tag(w.t, "building:part"))) house(w.id, w.t, p, {}); continue; }
      const int kind = used.count(w.id) ? -1 : areaKind(w.t);
      const bool path = tag(w.t, "highway") == "pedestrian" || tag(w.t, "highway") == "footway";
      if (kind >= 0 && !(path && tag(w.t, "area") != "yes")) { if (kind < 2) tile(p[0]).t.green.push_back(p); put(uint8_t(kind), p, {}); continue; }
      p.push_back(p.front());
    }
    const auto& bar = tag(w.t, "barrier");
    if (bar == "wall" || bar == "fence" || bar == "hedge" || bar == "retaining_wall" || bar == "city_wall" || bar == "guard_rail" || bar == "jersey_barrier") tile(p[0]).t.walls.push_back(p);
    const auto& ww = tag(w.t, "waterway");
    const int shape = bar == "fence" ? 101 : bar == "hedge" ? 102 : bar == "wall" || bar == "retaining_wall" || bar == "city_wall" ? 100 : bar == "guard_rail" || bar == "jersey_barrier" ? 105 : tag(w.t, "natural") == "tree_row" ? 104 : (ww == "river" || ww == "canal" || ww == "stream" || ww == "ditch") && !yes(tag(w.t, "tunnel")) ? 103 : -1;
    if (shape > 0) put(uint8_t(shape), p, {});
    if (tag(w.t, "railway") == "platform" || tag(w.t, "highway") == "platform" || tag(w.t, "public_transport") == "platform") { std::vector<cf::P2> q; for (auto z : p) q.push_back({z.x, z.y}); F.net.platforms.push_back(std::move(q)); }
  }
  // a tram stop is one point on the rails; whether it has an island follows from the platforms, or from their absence (City::tramStops)
  { std::vector<int64_t> stops; for (const auto& [n, t] : M.nodeTags) if (tag(t, "railway") == "tram_stop" || (tag(t, "public_transport") == "stop_position" && tag(t, "tram") == "yes")) stops.push_back(n);
    std::sort(stops.begin(), stops.end()); for (const int64_t n : stops) if (const auto* q = M.node(n)) { const auto p = cm(*q); if (std::abs(p.x) < 9000000 && std::abs(p.y) < 9000000) F.net.platforms.push_back({{p.x, p.y}}); } }
  for (const auto& [n, t] : M.nodeTags) if (tag(t, "natural") == "tree") if (const auto* q = M.node(n)) { const auto p = cm(*q); tile(p).t.trees.push_back(p); ++trees; }
  for (auto& [q, b] : tiles) { std::sort(b.t.trees.begin(), b.t.trees.end(), [](auto& x, auto& y) { return std::tie(x.x, x.y) < std::tie(y.x, y.y); }); }

  // --- remarks by people who drive there
  for (const auto& n : square["survey"]["notes"].items()) { const auto& src = n["src"].str(); if (src != "driver" && src != "osm") { puts("a remark without a permitted source"); return 1; } cf::Word3 w; w.title = W.of(n["t"].str()); w.text = W.of(n["d"].str()); w.at = P2({n["x"].num(), n["y"].num()}); w.radius = uint16_t(n["r"].num() * 10); w.top = n["top"].truthy(); w.way = n["way"].integer(); F.net.notes.push_back(w); }
  for (const auto& g : square["survey"]["guides"].items()) F.net.oncomingLeft.push_back(g["into"].integer());

  // --- the sections other readers know: roads, strips, heights, paint
  pack::Net Q;
  for (const auto& n : N.node) Q.nodes.push_back({n.x, n.y});
  pack::W w4, w5, w6, w10;
  w4.u(N.road.size());
  size_t moved = 0;
  for (size_t i = 0; i < N.road.size(); ++i) {
    const Road& r = N.road[i]; const cf::Road& o = F.net.roads[i]; pack::Road q;
    q.id = o.id; q.name = o.name; q.turn = o.turns[0]; q.turnBack = o.turns[1]; q.cls = uint8_t(r.rank); q.lanes = uint8_t(std::min(15, o.lanes[0] + (r.one ? 0 : o.bus[0]) + (r.one ? o.bus[0] : 0))); q.lanesBack = uint8_t(std::min(15, int(o.lanes[1]) + (r.one ? 0 : o.bus[1]))); q.bus = o.bus[0]; q.busBack = o.bus[1];
    q.surface = o.surface; q.limit = o.limit; const auto park = [&](int d) { return uint8_t(o.park[d] ? o.park[d] + 1 : r.said.at(cf::SaidParking) == cf::Mapped ? 1 : 0); }; q.parkR = park(0); q.parkL = park(1); q.layer = o.layer; q.clearance = o.headroom; q.width = o.width;
    const auto old = [&](cf::SaidAt what) { return r.said.at(what) == cf::Mapped ? 0 : r.said.at(what) == cf::Inferred ? 1 : 2; };
    q.from = uint8_t(old(cf::SaidLanes) | old(cf::SaidLimit) << 2 | old(cf::SaidSurface) << 4 | old(cf::SaidParking) << 6);
    const Tags& t = r.way->t;
    q.flags = uint16_t((o.flags & 31) | (r.drivable || r.rank >= Service ? 0 : pack::Private) | (o.flags & cf::Covered) | (r.one && o.bus[1] ? pack::BusAgainst : 0) | (o.flags & cf::TramIn)); (void)t;
    if (r.rank == Service && !carsMay(r.way->t)) q.flags |= pack::Private;
    q.n = r.n; Q.roads.push_back(std::move(q));
    // from the left kerb to the right one
    struct S { uint8_t kind, dir; double w; uint8_t arrow, line, who, lineWho; };
    std::vector<S> v;
    const auto who = [&](cf::SaidAt what) { return uint8_t(old(what)); };
    if (r.rank < Service) {
      const uint8_t back = r.one ? 1 : 1;
      if (o.cycle[1]) v.push_back({3, back, 1.5, 0, 2, 0, 1});
      if (o.park[1]) v.push_back({uint8_t(o.park[1] == cf::Parallel ? 4 : 5), 2, r.parkWidth(1), 0, 2, who(cf::SaidParking), 1});
      for (int b = 0; b < o.bus[1]; ++b) v.push_back({1, 1, 3.25, 0, uint8_t(r.one && b + 1 == o.bus[1] ? 3 : 6), who(cf::SaidBus), 1});
      const auto cars = [&](int d) {
        const auto arrows = split(r.turns[d], '|'); const int n = r.car[d];
        for (int l = 0; l < n; ++l) {  // against the drawing direction the leftmost lane of the driver comes last
          const int z = d ? n - 1 - l : l; const bool lastOne = l + 1 == n;
          uint8_t mark = lastOne ? 0 : 1; if (d && lastOne) mark = n > 1 || r.car[0] > 1 ? 3 : r.rank >= Collector ? 1 : 0; if (!d && lastOne && o.bus[0]) mark = 6;
          v.push_back({0, uint8_t(d), r.lane, int(arrows.size()) == n ? arrowBits(arrows[size_t(z)]) : uint8_t(0), r.noPaint ? uint8_t(0) : mark, who(cf::SaidLanes), 1});
        }
      };
      if (!r.one && r.narrow && r.car[0] == 1 && r.car[1] == 1) v.push_back({0, 2, r.width - r.left() - r.right() - 0.6, 0, 0, who(cf::SaidLanes), 1});  // one lane for both directions
      else { if (!r.one) cars(1); cars(0); }
      for (int b = 0; b < o.bus[0]; ++b) v.push_back({1, 0, 3.25, 0, 0, who(cf::SaidBus), 1});
      if (o.park[0]) { if (!v.empty() && !v.back().line) v.back().line = 2; v.push_back({uint8_t(o.park[0] == cf::Parallel ? 4 : 5), 2, r.parkWidth(0), 0, 0, who(cf::SaidParking), 1}); }
      if (o.cycle[0]) { if (!v.empty()) v.back().line = 2; v.push_back({3, 0, 1.5, 0, 0, 0, 1}); }
    } else v.push_back({uint8_t(r.rank == BusOnly ? 1 : 0), uint8_t(r.one ? 0 : 2), r.width, 0, 0, 1, 1});
    w4.i(0); w4.b(uint8_t(v.size()));
    for (const S& s : v) { w4.b(uint8_t(s.kind | s.dir << 4)); w4.b(uint8_t(std::min(255L, std::lround(s.w * 20)))); w4.b(s.arrow); w4.b(s.line); w4.b(uint8_t(s.who | s.lineWho << 4)); }
    const auto &sw = tag(r.way->t, "sidewalk"), &sl = tag(r.way->t, "sidewalk:left"), &sr = tag(r.way->t, "sidewalk:right"), &sb = tag(r.way->t, "sidewalk:both");
    const auto walkOn = [&](bool left) -> uint8_t { const bool lt = left != r.reversed; const auto& own = lt ? sl : sr; const std::string u = !own.empty() ? own : !sb.empty() ? sb : sw == "both" || sw == (lt ? "left" : "right") ? "yes" : sw.empty() ? "" : "no"; return u.empty() ? 255 : u == "no" ? 0 : r.rank >= Main ? 30 : r.rank == Collector ? 25 : 18; };
    w4.b(walkOn(true)); w4.b(walkOn(false));
    if (r.moved) ++moved;
  }
  w5.u(N.node.size()); for (const auto& n : N.node) w5.i(n.z);
  w10.u(moved); for (size_t i = 0; i < N.road.size(); ++i) if (N.road[i].moved) { w10.u(i); for (V p : N.road[i].p) { const auto q = P2(p); w10.p({q.x, q.y}); } }
  {
    std::string body; pack::W& w = w6; size_t n = 0;
    const auto item = [&](uint8_t kind, uint32_t road, V p, double h, double width, uint8_t who, uint8_t extra) { const auto q = P2(p); w.b(kind); w.u(road); w.p({q.x, q.y}); w.i(std::lround(wrap(h) * 10000)); w.u(uint64_t(std::lround(width * 100))); w.b(who); w.b(extra); ++n; };
    const auto on = [&](const Road& r, double s, double& h) { size_t i = 1; while (i + 1 < r.p.size() && r.cum[i] < s) ++i; h = head(r.p[i - 1], r.p[i]); const double f = (s - r.cum[i - 1]) / std::max(1e-6, r.cum[i] - r.cum[i - 1]); return V{r.p[i - 1].x + (r.p[i].x - r.p[i - 1].x) * f, r.p[i - 1].y + (r.p[i].y - r.p[i - 1].y) * f}; };
    for (const cf::Line& l : F.net.lines) {
      if (l.tram || l.said == cf::Invented) continue;  // a guess is not painted
      const Road& r = N.road[l.road]; double h; const V p = on(r, l.s / 100.0, h); const int d = l.back;
      const double lanesW = r.car[d] * r.lane, mid = r.one ? r.shift : r.shift + (d ? -lanesW / 2 : lanesW / 2);  // right of the drawn line
      const V q{p.x + std::sin(h) * mid, p.y - std::cos(h) * mid}; const double g = h + (d ? M_PI : 0); const uint8_t who = l.said == cf::Mapped ? 0 : 1;
      item(l.kind == cf::GiveWayLine ? 2 : 1, l.road, q, g, lanesW, who, 0);
      const double kerb = d ? -(r.width / 2 + 0.6) : r.width / 2 + 0.6; const V post{p.x + std::sin(h) * kerb, p.y - std::cos(h) * kerb};
      item(l.kind == cf::SignalLine ? 4 : l.kind == cf::StopLine ? 5 : 6, l.road, post, g, 0, who, 0);
    }
    for (const cf::Zebra& z : F.net.zebras) { const Road& r = N.road[z.road]; const size_t i = size_t(std::find(r.n.begin(), r.n.end(), z.node) - r.n.begin()); item(3, z.road, r.p[i], head(r.p[i ? i - 1 : 0], r.p[std::min(i + 1, r.p.size() - 1)]), r.width, z.flags & 4 ? 1 : 0, z.flags & 3); }
    const auto bump = [](const std::string& v) { return v == "bump" || v == "yes" ? 1 : v == "hump" ? 2 : v == "table" ? 3 : v == "cushion" ? 4 : v == "mini_bumps" ? 5 : v == "rumble_strip" ? 6 : 0; };  // islands, chokers and chicanes are nothing one drives over
    for (size_t i = 0; i < N.road.size(); ++i) if (const int k = bump(tag(N.road[i].way->t, "traffic_calming")); k && k < 5 && N.road[i].rank != Foot) { double h; const Road& r = N.road[i]; const V p = on(r, r.cum.back() / 2, h); item(11, uint32_t(i), p, h, r.width, 0, uint8_t(k)); ++bumps; }  // a raised table drawn as a road of its own
    std::vector<char> had(N.node.size());  // also on service roads, which the net of junctions leaves out
    for (size_t i = 0; i < N.road.size(); ++i) for (size_t q = 0; q < N.road[i].n.size(); ++q) {
      const Road& r = N.road[i]; const uint32_t at = r.n[q];
      if (const int k = had[at] || r.rank == Foot ? 0 : bump(tag(P.tags(at), "traffic_calming")); k) { had[at] = 1; ++bumps; item(11, uint32_t(i), r.p[q], r.heading(q, 1), r.width, 0, uint8_t(k)); }
    }
    pack::W head_; head_.u(n); w.s = head_.s + w.s;
  }
  for (const auto& z : F.net.zebras) Q.marks.push_back({z.node, 4, uint8_t((z.flags & 1) | (z.flags & 2) << 1)});
  for (uint32_t i = 0; i < N.node.size(); ++i) { const auto& h = tag(P.tags(i), "highway"); if (h == "traffic_signals") Q.marks.push_back({i, 1, 0}); if (!tag(P.tags(i), "traffic_calming").empty()) Q.marks.push_back({i, 5, 0}); }
  std::sort(Q.marks.begin(), Q.marks.end(), [](auto& p, auto& q) { return p.node != q.node ? p.node < q.node : p.kind < q.kind; });
  for (const auto& b : F.net.bans) Q.bans.push_back({b.from, b.via, b.to, b.only});
  for (const auto& r : F.net.rails) if (r.kind == 0) Q.rails.push_back({r.id, r.oneWay, r.nodes});
  for (const auto& p : F.net.platforms) if (p.size() > 1) { std::vector<pack::P2> q; for (auto z : p) q.push_back({z.x, z.y}); Q.platforms.push_back(std::move(q)); }

  F.words = W.list;
  std::vector<Section> S;
  { pack::W w; w.u(W.list.size()); for (const auto& t : W.list) w.t(t); S.push_back({1, 0, 0, w.s}); }
  S.push_back({2, 0, 0, pack::write(Q)}); S.push_back({4, 0, 0, w4.s}); S.push_back({5, 0, 0, w5.s}); S.push_back({6, 0, 0, w6.s}); S.push_back({10, 0, 0, w10.s});
  { std::string raw; if (!cf::writeRules(F, raw)) { puts("the rules point to something that is not there"); return 1; } S.push_back({8, 0, 0, raw}); }
  { std::string raw; if (!cf::writeSigns(F, raw)) { puts("a sign points to something that is not there"); return 1; } S.push_back({13, 0, 0, raw}); }
  for (auto& [q, b] : tiles) {
    S.push_back({3, q.first, q.second, pack::write(b.t, {q.first * 25600, q.second * 25600})});
    const auto counted = [&](uint32_t kind, size_t n, const std::string& s) { if (!n) return; pack::W w; w.u(n); S.push_back({kind, q.first, q.second, w.s + s}); };
    counted(7, b.nYards, b.wy.s); counted(9, b.nAreas, b.wa.s); counted(11, b.nFacts, b.wf.s);
  }
  const std::string file = pack_(S);
  std::ofstream(a[3], std::ios::binary) << file;

  size_t bySaid[3][4] = {};
  for (const auto& l : F.net.lines) ++bySaid[l.kind][l.said];
  std::map<uint32_t, size_t> size; for (const auto& s : S) size[s.kind] += s.raw.size();
  printf("  roads for cars %u of %zu; lanes mapped %zu, inferred %zu, invented %zu\n", drivable, N.road.size(), told[cf::Mapped], told[cf::Inferred], told[cf::Invented]);
  printf("  approaches with several lanes and no arrows on the map %zu: %zu from the lane guesser, %zu by the plain rule; guesses corrected because a direction does not exist or is banned: %zu\n", multi, guessedArrows, plain, cleaned);
  printf("  junctions %zu; stop lines at lights: mapped %zu, inferred %zu; stop signs %zu; give way: mapped %zu, inferred %zu; zebras %zu\n", P.J.size(), bySaid[0][cf::Mapped], bySaid[0][cf::Inferred], bySaid[1][cf::Mapped], bySaid[2][cf::Mapped], bySaid[2][cf::Inferred], F.net.zebras.size());
  for (auto& [w, n] : P.count) printf("    %s: %zu\n", w.c_str(), n);
  printf("  house near one side only: %zu ways set aside from it by up to 2.5 m (%.1f km); %zu ways cut into pieces, so that one house corner does not narrow the whole street\n", room.aside, room.metres / 1000, room.cut);
  printf("  made narrower to fit between houses %zu, through a house on the map %zu; taken over from the square %zu roads, %zu with a course of their own\n", squeezed, through, fixed.size(), taken);
  printf("  speed bumps, tables and rumble strips: %zu\n", bumps);
  size_t flipped = 0; for (auto& r : N.road) flipped += r.flipped; printf("  arrows written from right to left on the map, turned round: %zu roads; one-way roads of the square with buses coming against: %zu\n", flipped, against);
  printf("  divided roads joined %zu, forks laid side by side %zu; turn rules %zu at a point, %zu over a whole road; %zu begin or lie outside the roads for cars, %zu do not fit together; %zu with only one way on that is no road for cars\n", halves, forks, banned, overWay, outside, unfit, onlyOut);
  plan.report();
  printf("  heights: %zu places where one passes over another, %zu crossings the map leaves unclear, %zu points off the ground, %zu stretches steeper than 13%% (worst %.0f%%)\n", H.crossings, H.unclear, H.raised, H.steep, H.worst * 100);
  printf("  houses %zu (storeys or height mapped %zu, with courtyards %zu, over a road or into it %zu), trees %zu, areas and lines %zu, tiles %zu, notes %zu\n", houses, known, courts, over, trees, areas, tiles.size(), F.net.notes.size());
  printf("  file %.2f MB (", double(file.size()) / 1e6); for (auto [q, n] : size) printf(" kind %u: %.2f", q, double(n) / 1e6); printf(" MB unpacked ), %.1f s\n", (ms() - t0) / 1e3);
}
