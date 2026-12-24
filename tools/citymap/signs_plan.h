// Which signs stand where. Every one of them says what a rule in this file says, and every rule comes from the map or from the law; a guess
// (cf::Invented) gets none. Here only the wanted place is worked out: road, side, distance to the junction. tools/citystream/signs.h then finds
// the free spot nearest to it, clear of carriageway, houses, trees and other posts.
#pragma once
#include "junctions.h"

namespace citymap {
struct TurnRule { uint32_t road, via; std::string type; };

class SignPlan {
 public:
  Net& N; cf::CityFile& F; const Planner& P; const std::vector<TurnRule>& rules; bool ro;
  std::vector<V> outline;  // the hand-made ground
  std::map<std::string, size_t> put, left;             // counted: signs, and rules without one, by reason
  SignPlan(Net& n, cf::CityFile& f, const Planner& p, const std::vector<TurnRule>& r, bool romania) : N(n), F(f), P(p), rules(r), ro(romania) {}

  void all() {
    index(); giveWay(); rings(); turns(); priority(); crossings(); oneWays(); limits(); merge();
  }
  void report() const { printf("  signs: %zu posts\n", F.posts.size()); for (auto& [w, n] : put) printf("    %s: %zu\n", w.c_str(), n); for (auto& [w, n] : left) printf("    without a sign: %s: %zu\n", w.c_str(), n); }

 private:
  struct Want { uint32_t road; int dir; double s; int side, order; cf::Plate plate; std::vector<cf::Plate> under; };
  std::vector<Want> W;
  struct Rule { double s; int kind, said; bool merging; };
  std::map<std::pair<uint32_t, int>, std::vector<Rule>> yields, lights;
  std::map<std::pair<uint32_t, uint32_t>, std::set<uint32_t>> no;   // road, point -> roads one may not turn into

  const Road& road(const Step& s) const { return N.road[size_t(s.road)]; }
  static bool same2(const Step& a, const Step& b) { return a.road == b.road && a.dir == b.dir; }
  bool may(const Step& in, const Step& out) const { if (in.road == out.road && in.dir != out.dir) return false; if (std::abs(wrap(P.outHead(out) - P.inHead(in))) >= 2.6) return false; const auto q = no.find({uint32_t(in.road), P.point(in)}); return q == no.end() || !q->second.count(uint32_t(out.road)); }
  double edgeOut(const Step& o) const { return P.edge({o.road, -o.dir, o.k}); }
  bool insideJunction(const Step& s, double most = 24) const { const auto b = P.walk(s, -1, 60); return P.of[P.point(s)] >= 0 && b.back().d < most && b.size() > 1 && P.of[P.point(b.back().s)] == P.of[P.point(s)]; }
  // a short piece between two points of one junction whose far point somebody else reaches too: the sign stands there, at the longer road
  bool signedBehind(const Step& s) const {
    const auto b = P.walk(s, -1, 60); const Step& f = b.back().s; const uint32_t n = P.point(f); const auto I = P.into(n);
    for (const Step& q : I) if (road(q).one && !(q.road == f.road && q.dir == f.dir && q.k == f.k) && std::abs(wrap(P.inHead(q) + M_PI - P.inHead(s))) > 1.6 && !std::any_of(I.begin(), I.end(), [&](const Step& o) { return !same2(o, q) && !insideJunction(o) && std::abs(wrap(P.inHead(q) + M_PI - P.inHead(o))) < 2.4; })) return false;
    return true;
  }
  double room(const Step& o) const { return P.walk(o, 1, 80).back().d; }
  bool before(const Step& s, double d, uint32_t& r, int& dir, double& at) const { cf::Line l; if (!P.line(P.walk(s, -1, 60), d, l)) return false; r = l.road; dir = l.back ? -1 : 1; at = l.s / 100.0; return true; }
  double after(const Step& o, double d) const { const Road& r = road(o); return std::clamp(r.cum[size_t(o.k)] + o.dir * d, 0.0, r.cum.back()); }
  void want(uint32_t r, int dir, double s, int side, int order, cf::Sign k, int value, int who, std::vector<cf::Plate> under = {}) { W.push_back({r, dir, s, side, order, {uint8_t(k), uint8_t(value), uint8_t(who)}, std::move(under)}); }
  void wantBefore(const Step& s, double d, int order, cf::Sign k, int value, int who) { uint32_t r; int dir; double at; if (before(s, d, r, dir, at)) want(r, dir, at, 0, order, k, value, who); }

  void index() {
    for (const cf::Line& l : F.net.lines) if (!l.tram) (l.kind == cf::SignalLine ? lights : yields)[{l.road, l.back ? -1 : 1}].push_back({l.s / 100.0, l.kind, l.said, P.merging.count({l.road, l.back}) > 0 && l.said == cf::Inferred});
    for (const cf::Ban& b : F.net.bans) no[{b.from, b.via}].insert(b.to);
  }
  // 0 none, 1 a guess, 2 by the law for changing lanes, 3 inferred, 4 mapped; -1 there is a light
  int yieldOf(const Step& s) const {
    const auto b = P.walk(s, -1, 45); int best = 0;
    for (size_t i = 1; i < b.size(); ++i) {
      const Step& q = b[i].s; const Road& r = road(q); const double a = r.cum[size_t(q.k)], e = b[i - 1].s.road == q.road ? r.cum[size_t(b[i - 1].s.k)] : r.cum[size_t(std::clamp(q.k + q.dir, 0, int(r.n.size()) - 1))];
      const auto in = [&](double v) { return v >= std::min(a, e) - 0.05 && v <= std::max(a, e) + 0.05; };
      if (const auto g = lights.find({uint32_t(q.road), q.dir}); g != lights.end()) for (auto& l : g->second) if (in(l.s)) return -1;
      if (const auto g = yields.find({uint32_t(q.road), q.dir}); g != yields.end()) for (auto& l : g->second) if (in(l.s)) best = std::max(best, l.said == cf::Invented ? 1 : l.merging ? 2 : l.said == cf::Inferred ? 3 : 4);
      if (i && P.of[P.point(q)] >= 0) break;
    }
    return best;
  }

  void giveWay() {
    for (const cf::Line& l : F.net.lines) {
      if (l.tram || l.kind == cf::SignalLine) continue;
      if (l.said == cf::Invented) { ++left["give way, guessed at a boulevard (kept as a guess, nobody judged by it)"]; continue; }
      if (P.merging.count({l.road, l.back}) && l.said == cf::Inferred) { ++left["give way of a slip road by the law for changing lanes"]; continue; }
      want(l.road, l.back ? -1 : 1, l.s / 100.0, 0, 0, l.kind == cf::StopLine ? cf::Sign::Stop : cf::Sign::GiveWay, 0, l.said);
    }
  }
  void rings() {
    for (uint32_t n = 0; n < N.node.size(); ++n) {
      if (P.arms(n) < 3) continue;
      const auto O = P.outOf(n);
      if (!std::any_of(O.begin(), O.end(), [&](const Step& o) { return road(o).ring && !road(o).circle; })) { if (std::any_of(O.begin(), O.end(), [&](const Step& o) { return road(o).circle; })) ++left["round square that is no roundabout on the map: no roundabout sign"]; continue; }
      for (const Step& s : P.into(n)) { if (road(s).ring || insideJunction(s, 12) || !std::any_of(O.begin(), O.end(), [&](const Step& o) { return road(o).ring && !road(o).circle && may(s, o); })) continue; wantBefore(s, P.edge(s) + 1.5, 1, cf::Sign::Roundabout, 0, cf::Mapped); }
    }
  }
  static int side(double a) { return a > 0.5 ? 1 : a < -0.5 ? -1 : 0; }
  void turns() {
    std::set<std::tuple<uint32_t, uint32_t, std::string>> done; std::map<std::pair<uint32_t, uint32_t>, bool> only;
    for (const TurnRule& t : rules) if (t.type.starts_with("only")) only[{t.road, t.via}] = true;
    static const std::set<int64_t> unclear{4276104, 23625183, 182938483, 1189716333};   // ways where check_signs found that the core, whose lines are smoother, reads the bend differently: the rule stays, the sign does not
    for (const TurnRule& t : rules) {
      if (unclear.count(N.road[t.road].way->id)) { ++left["turn rule at a bend that can be read two ways (kept as a rule)"]; continue; }
      if (!done.insert({t.road, t.via, t.type}).second) continue;
      if (!t.type.starts_with("only") && only.count({t.road, t.via})) { ++left["turn ban said already by the ordered direction"]; continue; }
      const auto I = P.into(t.via); int arms = 0; for (const Step& s : I) arms += uint32_t(s.road) == t.road;
      for (const Step& s : I) {
        if (uint32_t(s.road) != t.road) continue;
        if (arms > 1) { ++left["turn rule on a road that runs through the point: direction not clear"]; break; }
        int can = 0, could = 0; bool some = false;   // bits: 1 right, 2 straight on, 4 left
        for (const Step& o : P.outOf(t.via)) { if (o.road == s.road && o.dir != s.dir) continue; const double a = wrap(P.outHead(o) - P.inHead(s)); if (std::abs(a) >= 2.6) continue; const int b = 1 << (side(a) + 1); could |= b; if (may(s, o)) { can |= b; some = true; } }
        cf::Sign k = cf::Sign::None; const std::string& y = t.type;
        const auto order = [&]() { return can == 1 ? cf::Sign::OnlyRight : can == 4 ? cf::Sign::OnlyLeft : can == 2 ? cf::Sign::OnlyStraight : can == 3 ? cf::Sign::StraightOrRight : can == 6 ? cf::Sign::StraightOrLeft : can == 5 ? cf::Sign::LeftOrRight : cf::Sign::None; };
        if (y == "no_u_turn") k = cf::Sign::NoUTurn;
        else if (!some) { ++left["turn rule: no way on for cars at all"]; continue; }
        else if (y == "no_left_turn") k = !(can & 4) && (could & 4) ? cf::Sign::NoLeft : cf::Sign::None;
        else if (y == "no_right_turn") k = !(can & 1) && (could & 1) ? cf::Sign::NoRight : cf::Sign::None;
        else if (y == "no_straight_on") k = !(can & 2) ? order() : cf::Sign::None;
        else if (y == "only_right_turn" ? can == 1 : y == "only_left_turn" ? can == 4 : y == "only_straight_on" ? can == 2 : false) k = order();
        if (k == cf::Sign::None) { ++left["turn rule whose words do not fit the bend of the road (kept as a rule)"]; continue; }
        if (could == can && y != "no_u_turn") { ++left["turn rule where there is no other way anyway"]; continue; }
        wantBefore(s, P.edge(s) + 2, 1, k, 0, cf::Mapped);
      }
    }
  }
  void priority() {
    for (uint32_t n = 0; n < N.node.size(); ++n) {
      if (P.arms(n) < 3) continue;
      const auto I = P.into(n); std::vector<int> y; for (const Step& s : I) y.push_back(yieldOf(s));
      if (std::any_of(y.begin(), y.end(), [](int v) { return v < 0; })) continue;
      for (size_t i = 0; i < I.size(); ++i) {
        const Step& s = I[i]; if (y[i] || road(s).ring || road(s).link || insideJunction(s)) continue;
        int sure = 0; bool all_ = true;
        for (size_t j = 0; j < I.size(); ++j) { const Step& q = I[j]; if (j == i || q.road == s.road) continue; const double a = std::abs(wrap(P.inHead(q) - P.inHead(s))); if (a > 2.3 && !y[j]) continue; if (!P.meet(n, s, q)) { if (y[j] < 3) continue; } if (y[j] >= 3) sure = std::max(sure, y[j]); else all_ = false; }
        if (!sure) continue;
        if (!all_) { ++left["priority not certain against every arm"]; continue; }
        wantBefore(s, P.edge(s) + 8, 0, cf::Sign::Priority, 0, sure == 4 ? cf::Mapped : cf::Inferred);
      }
    }
  }
  void crossings() {
    for (const cf::Zebra& z : F.net.zebras) {
      if (z.flags & 1) { ++left["crossing with lights"]; continue; }
      if (z.flags & 4) { ++left["crossing the map does not call marked"]; continue; }
      if (P.arms(z.node) > 2) { ++left["crossing mapped on the middle of a junction"]; continue; }
      for (const Step& s : P.into(z.node)) {
        const double p = road(s).cum[size_t(s.k)]; bool lit = false;
        for (int d : {s.dir}) if (const auto g = lights.find({uint32_t(s.road), d}); g != lights.end()) for (auto& l : g->second) lit |= std::abs(l.s - p) < 12;
        if (lit) { ++left["crossing at the line of a light"]; continue; }
        wantBefore(s, 2.4, 2, cf::Sign::Crossing, 0, cf::Mapped);
      }
    }
  }

  std::map<std::tuple<std::string, int, int>, std::vector<std::pair<V, double>>> halves;   // one-way roads with a name, by place
  bool divided(const Road& r) const {   // one half of a street whose other half runs beside it the other way
    const V a = r.p[r.p.size() / 2 - (r.p.size() > 2 ? 0 : 1)], b = r.p[std::min(r.p.size() - 1, r.p.size() / 2 + (r.p.size() > 2 ? 1 : 0))], m{(a.x + b.x) / 2, (a.y + b.y) / 2}; const double h = head(a, b);
    if (r.name().empty()) return false;
    for (int x = -1; x < 2; ++x) for (int y = -1; y < 2; ++y) if (const auto g = halves.find({r.name(), int(std::floor(m.x / 60)) + x, int(std::floor(m.y / 60)) + y}); g != halves.end()) for (auto& [q, k] : g->second) if (std::cos(k - h) < -0.8) { const V d = q - m; if (std::abs(d.x * std::sin(h) - d.y * std::cos(h)) < 38 && std::abs(d.x * std::cos(h) + d.y * std::sin(h)) < 25) return true; }
    return false;
  }
  void oneWays() {
    for (const Road& r : N.road) if (r.drivable && r.one && !r.ring) for (size_t i = 1; i < r.p.size(); ++i) { const double l = len(r.p[i] - r.p[i - 1]); for (double s = std::min(5., l / 2); s < l; s += 15) { const V q{r.p[i - 1].x + (r.p[i].x - r.p[i - 1].x) * s / l, r.p[i - 1].y + (r.p[i].y - r.p[i - 1].y) * s / l}; halves[{r.name(), int(std::floor(q.x / 60)), int(std::floor(q.y / 60))}].push_back({q, head(r.p[i - 1], r.p[i])}); } }
    for (uint32_t n = 0; n < N.node.size(); ++n) for (auto [i, k] : N.at[n]) {
      const Road& r = N.road[size_t(i)]; if (!r.one || r.ring) continue;
      const int last = int(r.n.size()) - 1, who = tag(r.way->t, "oneway").empty() ? cf::Inferred : cf::Mapped; const Tags& t = r.way->t; const auto I = P.into(n);
      if (k > 0) {   // the end: nobody may drive in here
        const Step e{i, 1, k}; const double back = P.inHead(e) + M_PI;
        if (std::any_of(I.begin(), I.end(), [&](const Step& q) { return q.road != i && std::abs(wrap(back - P.inHead(q))) < 2.4; })) {
          const double d = P.edge(e) + 1, have = P.walk(e, -1, 60).back().d; uint32_t r2; int dir; double at;
          if (insideJunction(e, 14) && signedBehind(e)) ++left["no entry inside a junction, between its own points"];
          else if (have < d + 1) ++left["no entry: the road is shorter than the junction is wide"];
          else if (before(e, d, r2, dir, at) && !N.road[r2].one) ++left["no entry: the one-way stretch ends inside the junction"];
          else if (before(e, d, r2, dir, at)) {
            const bool bus = tag(t, "oneway:bus") == "no" || tag(t, "oneway:psv") == "no" || r.bus[1], bike = tag(t, "oneway:bicycle") == "no";
            std::vector<cf::Plate> u; if (bus || bike) u.push_back({uint8_t(bus && bike ? cf::Sign::ExceptBoth : bus ? cf::Sign::ExceptBus : cf::Sign::ExceptBike), 0, cf::Mapped});
            want(r2, -1, at, 2, 0, cf::Sign::NoEntry, 0, who, u);
            if (r.width >= 7.5) want(r2, -1, at, 1, 0, cf::Sign::NoEntry, 1, who, u);
          }
        }
      }
      if (k < last && !r.link) {
        const Step o{i, 1, k};
        const bool news = std::any_of(I.begin(), I.end(), [&](const Step& q) { return q.road != i && may(q, o) && (!road(q).one || std::abs(wrap(P.outHead(o) - P.inHead(q))) > 0.6 || road(q).ring); });
        if (!news) continue;
        if (divided(r)) { ++left["one-way: half of a divided road"]; continue; }
        if (room(o) < edgeOut(o) + 8) { ++left["one-way: the road is too short"]; continue; }
        std::vector<cf::Plate> u; if (r.bus[1]) u.push_back({uint8_t(cf::Sign::BusAgainst), 0, cf::Mapped});
        want(uint32_t(i), 1, after(o, edgeOut(o) + 1.5), 0, 4, cf::Sign::OneWay, 0, who, u);
      }
    }
  }

  void limits() {
    for (uint32_t n = 0; n < N.node.size(); ++n) {
      const auto I = P.into(n), O = P.outOf(n); const bool junction = P.arms(n) > 2;
      for (const Step& o : O) {
        const Road& r = road(o); const bool mapped = r.said.at(cf::SaidLimit) == cf::Mapped; const int usual = r.rank == Living ? (ro ? 20 : 30) : 50;
        bool other = false, change = false, notLiving = false, notZone = false, any = false;
        for (const Step& q : I) {
          if (!may(q, o) || same2(q, o)) continue; const Road& f = road(q); any = true; const bool on = std::abs(wrap(P.outHead(o) - P.inHead(q))) < 0.5;
          other |= f.limit != r.limit; change |= f.limit != r.limit && f.said.at(cf::SaidLimit) == cf::Mapped && (on || !junction); notLiving |= f.rank != Living; notZone |= !f.zone;
          if (!junction && !mapped && f.said.at(cf::SaidLimit) == cf::Mapped && f.limit != r.limit && r.rank != Living) ++left["a mapped limit that ends between two junctions, nobody mapped with which sign"];
        }
        if (!any) continue;
        const bool newLiving = r.rank == Living && notLiving, newZone = r.zone && r.rank != Living && notZone, newLimit = mapped && !r.zone && (r.limit != usual ? other : r.rank != Living && change);
        if (!newLiving && !newZone && !newLimit) continue;
        const double e = junction ? edgeOut(o) : 0;
        if (insideJunction({o.road, -o.dir, o.k}) || room(o) < e + 12) { ++left["limit on a stretch too short for a sign"]; continue; }
        const double at = after(o, junction ? e + 4 : 0.5);
        if (newLiving) want(uint32_t(o.road), o.dir, at, 0, 3, cf::Sign::Residential, 0, cf::Mapped);
        if (newZone) want(uint32_t(o.road), o.dir, at, 0, 5, cf::Sign::Zone30, 30, cf::Mapped);
        if (newLimit) want(uint32_t(o.road), o.dir, at, 0, 5, cf::Sign::Limit, r.limit, cf::Mapped);
      }
      for (const Step& s : I) {
        const Road& r = road(s); if (r.rank != Living && !r.zone) continue; bool leaves = false, leavesZone = false;
        for (const Step& o : O) if (may(s, o) && !same2(s, o)) { leaves |= r.rank == Living && road(o).rank != Living; leavesZone |= r.zone && r.rank != Living && !road(o).zone && road(o).rank != Living; }
        if ((!leaves && !leavesZone) || insideJunction(s)) continue;
        wantBefore(s, (junction ? P.edge(s) : 0) + 2.5, 3, leaves ? cf::Sign::ResidentialEnd : cf::Sign::Zone30End, leaves ? 0 : 30, cf::Mapped);
      }
    }
  }

  static const char* name(int k) { static const char* const w[] = {"", "give way", "stop", "priority road", "roundabout", "no entry", "one-way", "limit", "zone 30", "end of zone 30", "residential zone", "end of residential zone", "crossing", "only right", "only left", "only straight on", "straight on or right", "straight on or left", "left or right", "no right turn", "no left turn", "no U-turn", "panel: except buses", "panel: except bicycles", "panel: except buses and bicycles", "panel: buses against the traffic"}; return w[k]; }
  bool onSquare(V p) const { bool in = false; for (size_t i = 0, j = outline.size() - 1; i < outline.size(); j = i++) if ((outline[i].y > p.y) != (outline[j].y > p.y) && p.x < (outline[j].x - outline[i].x) * (p.y - outline[i].y) / (outline[j].y - outline[i].y) + outline[i].x) in = !in; return in; }
  void merge() {
    std::stable_sort(W.begin(), W.end(), [](const Want& a, const Want& b) { return std::tuple(a.road, a.dir, a.side, a.dir * a.s, a.order) < std::tuple(b.road, b.dir, b.side, b.dir * b.s, b.order); });
    for (size_t i = 0; i < W.size();) {
      std::vector<const Want*> one{&W[i]}; size_t j = i + 1, plates = 1 + W[i].under.size();
      for (; j < W.size(); ++j) {
        const Want& w = W[j]; if (w.road != W[i].road || w.dir != W[i].dir || w.side != W[i].side || std::abs(w.s - W[i].s) > 6) break;
        if (std::any_of(one.begin(), one.end(), [&](const Want* q) { return q->plate.kind == w.plate.kind && q->plate.value == w.plate.value; })) continue;
        if (plates + 1 + w.under.size() > 3) break;
        one.push_back(&w); plates += 1 + w.under.size();
      }
      i = j; std::stable_sort(one.begin(), one.end(), [](const Want* a, const Want* b) { return a->order < b->order; });
      const Want& w = *one[0]; const Road& r = N.road[w.road]; cf::Post p; p.road = w.road; p.back = w.dir < 0; p.side = uint8_t(w.side); p.s = uint32_t(std::lround(w.s * 100)); p.edge = uint16_t(std::lround(r.width * 50));
      size_t q = 1; while (q + 1 < r.p.size() && r.cum[q] < w.s) ++q; const double h = head(r.p[q - 1], r.p[q]), f = std::clamp((w.s - r.cum[q - 1]) / std::max(1e-6, r.cum[q] - r.cum[q - 1]), 0.0, 1.0); const V at{r.p[q - 1].x + (r.p[q].x - r.p[q - 1].x) * f, r.p[q - 1].y + (r.p[q].y - r.p[q - 1].y) * f};
      const double g = wrap(h + (w.dir < 0 ? M_PI : 0)), out = (r.width / 2 + 0.8) * (w.side == 1 ? -1 : 1); p.at = {int32_t(std::lround(at.x * 100)), int32_t(std::lround(at.y * 100))}; p.turn = int32_t(std::lround(g * 10000));
      p.square = onSquare({at.x + std::sin(g) * out, at.y - std::cos(g) * out}) || onSquare(at);
      for (const Want* x : one) { p.plates.push_back(x->plate); p.plates.insert(p.plates.end(), x->under.begin(), x->under.end()); }
      if (p.square) ++left["on the hand-made ground, which has its own signs"]; else for (auto& t : p.plates) ++put[std::string(name(t.kind)) + (t.said == cf::Mapped ? " (mapped)" : " (inferred)")];
      F.posts.push_back(std::move(p));
    }
  }
};
}  // namespace citymap
