// The self-driving driver on random routes through a packed city: does it arrive, and if not, where and why does it stay?
//   routes <x.city> <routes> <radius m> <level> <seed> [trace route-number]
// Seeds only choose the routes and the traffic; the same call gives the same drive.
#include <zlib.h>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <iterator>
#include <map>
#include <string>
#include "citydrive/CityFile.h"
#include "citydrive/Sim.h"
using namespace citydrive;
static double ms() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return double(t.tv_sec) * 1e3 + double(t.tv_nsec) / 1e6; }
static bool unpack(const uint8_t* a, std::size_t n, uint8_t* b, std::size_t m) { uLongf k = m; return uncompress(b, &k, a, n) == Z_OK && k == m; }
int main(int c, char** a) {
  if (c < 6) return 2;
  City city; std::string e;
  { std::ifstream f(a[1], std::ios::binary); std::string s((std::istreambuf_iterator<char>(f)), {}); file::CityFile q; double t = ms(); if (!file::read(s, unpack, q, true, e)) { puts(e.c_str()); return 1; } const double r = ms() - t; t = ms(); if (!city.load(q, e)) { puts(e.c_str()); return 1; } printf("read %.0f ms, built %.0f ms; %zu directed edges, %zu signals, %zu signs, %zu crossings, %zu buildings\n", r, ms() - t, city.edges().size(), city.signals().size(), city.yields().size(), city.crossings().size(), city.buildings().size()); }
  std::size_t blind = 0, cut = 0; double road = 0; for (const Edge& q : city.edges()) { blind += q.blind; cut += !q.reachable; road += q.oneWay ? q.len : q.len / 2; } printf("%.0f km of road; edges that lead to dead ends only %zu, not reachable %zu\n", road / 1000, blind, cut);
  const int want = atoi(a[2]), level = atoi(a[4]), trace = c > 6 ? atoi(a[6]) : 0; const double R = atof(a[3]); Rng r(uint32_t(atoi(a[5])));
  int done = 0, n = 0; double km = 0, mins = 0, worst = 0; std::map<std::string, int> all;
  while (n < want) {
    const auto& E = city.edges();
    const Edge& s = E[std::size_t(r.next() * double(E.size()))]; const Edge& g = E[std::size_t(r.next() * double(E.size()))]; const Pose p = s.at(s.len / 2), q = g.at(g.len / 2);
    if (s.len < 25 || g.len < 25 || s.blind || !s.reachable || !g.reachable || !s.z.empty() || !g.z.empty() || dm::hypot(p.x, p.y) > R || dm::hypot(q.x, q.y) > R || dm::hypot(p.x - q.x, p.y - q.y) < R * .5) continue;
    ++n; if (trace && n != trace) continue;
    SimOptions o; o.start = {p.x, p.y}; o.startHeadingDeg = p.h * 180 / dm::kPi; o.hasDest = true; o.dest = {q.x, q.y}; o.level = level; o.seed = 11u + uint32_t(n); o.autoDrive = true; o.coach = true;
    Sim sim(city, o);
    double L = 0; if (sim.route()) for (auto* k : *sim.route()) L += k->len;
    if (!sim.route()) { printf("%2d %s -> %s: NO ROUTE\n", n, s.way->name.c_str(), g.way->name.c_str()); continue; }
    double still = 0, longest = 0, m = 0, off = 0, say = 0; Pose at{}, offAt{}; int reroute = 0; std::size_t read = 0;
    while (!sim.done() && sim.time() < L / 3 + 420) {
      const double t = ms(); sim.step(); worst = dm::mx(worst, ms() - t);
      const Player& P = sim.player(); m += P.v * kStep;
      if (P.v < .3) { still += kStep; if (still > longest) { longest = still; at = {P.x, P.y, P.h}; } } else still = 0;
      if (P.offRoad > off) { off = P.offRoad; offAt = {P.x, P.y, P.h}; }
      for (; read < sim.log().size(); ++read) reroute += sim.log()[read].code == Code::Reroute;
      if (trace && sim.time() > say) { say += 2; printf("t %5.0f  %8.1f %8.1f v %4.1f lane %d/%d s %4.0f/%4.0f lat %5.2f off %5.2f  light %s %4.0f  lead %d %.1f  %s way %lld\n", sim.time(), P.x, P.y, P.v, sim.lane(), P.edge->lanes, P.s, P.edge->len, P.lat, P.offRoad, !P.signal.valid ? "-" : P.signal.light == Light::Red ? "red" : P.signal.light == Light::Green ? "green" : "amber", P.signal.dist, sim.lead() ? int(sim.lead()->kind) : -1, sim.leadGap(), P.edge->way->name.c_str(), static_cast<long long>(P.edge->way->id)); if (P.v < .3 && getenv("AROUND")) for (auto& o2 : sim.cars()) if (dm::hypot(o2->x - P.x, o2->y - P.y) < 40) printf("        %d %s %.0f,%.0f h %.0f v %.1f why %d lead %d gap %.1f red %.0f wait %.0f\n", o2->id, name(o2->kind), o2->x, o2->y, o2->h * 57.3, o2->v, int(o2->why), o2->leadId, o2->gap, o2->red, o2->wait); }
      if (still > 180 || off > 12) break;
    }
    const Player& P = sim.player(); std::map<std::string, int> k; for (auto& v : sim.log()) if (v.kind == EventKind::Law || v.kind == EventKind::Slip || v.code == Code::Cleared) { ++k[name(v.code)]; ++all[name(v.code)]; }
    done += sim.done(); km += m / 1000; mins += sim.time() / 60;
    printf("%2d %-26.26s -> %-26.26s %4.1f km %s %4.0f s, drove %4.1f km, longest stop %3.0f s at %.0f,%.0f, off the road %.1f m at %.0f,%.0f, rerouted %d |", n, s.way->name.c_str(), g.way->name.c_str(), L / 1000, sim.done() ? "arrived" : "FAILED ", sim.time(), m / 1000, longest, at.x, at.y, off, offAt.x, offAt.y, reroute);
    for (auto& [x, y] : k) printf(" %s %d", x.c_str(), y);
    if (!sim.done()) printf(" || ends at %.0f,%.0f way %lld %s", P.x, P.y, static_cast<long long>(P.edge->way->id), P.edge->way->name.c_str());
    puts("");
    if (!sim.done() && getenv("AROUND")) {
      printf("    me %.1f %.1f h %.0f v %.1f lane %d/%d s %.0f/%.0f steer %.2f thr %.2f brake %.2f light %s %.1f\n", P.x, P.y, P.h * 57.3, P.v, sim.lane(), P.edge->lanes, P.s, P.edge->len, P.steer, P.throttle, P.brake, !P.signal.valid ? "-" : P.signal.light == Light::Red ? "red" : "go", P.signal.dist);
      for (auto& o : sim.cars()) if (dm::hypot(o->x - P.x, o->y - P.y) < 28) printf("    car %d %s at %.1f %.1f h %.0f v %.1f why %d lead %d gap %.1f wait %.0f red %.0f stuck %.0f held %.0f slip %.0f free %.0f back %.1f ghost %.1f edge %lld%s lane %d s %.0f/%.0f\n", o->id, name(o->kind), o->x, o->y, o->h * 57.3, o->v, int(o->why), o->leadId, o->gap, o->wait, o->red, o->stuckFor, sim.time() - o->heldAt, sim.time() - o->slipUntil, sim.time() - o->freeUntil, o->backing, double(o->ghost), static_cast<long long>(o->edge->way->id), o->edge->dir < 0 ? "-" : "", o->lane, o->s, o->edge->len);
      const Actor* f = sim.lead(); for (int i = 0; f && i < 25; ++i) { const Actor* nx = nullptr; for (auto& o : sim.cars()) if (o->id == f->leadId) nx = o.get(); printf("    ahead: %d %s at %.0f %.0f why %d red %.0f edge %lld%s s %.0f/%.0f wait %.0f next %zu\n", f->id, name(f->kind), f->x, f->y, int(f->why), f->red, f->edge ? static_cast<long long>(f->edge->way->id) : 0LL, f->edge && f->edge->dir < 0 ? "-" : "", f->s, f->edge ? f->edge->len : 0, f->wait, f->next.size()); f = nx; }
      for (auto& q : sim.pedestrians()) if (dm::hypot(q->x - P.x, q->y - P.y) < 28) printf("    ped %d at %.1f %.1f state %d jay %d\n", q->id, q->x, q->y, int(q->state), q->jay);
      for (auto& q : sim.obstacles()) if (dm::hypot(q->x - P.x, q->y - P.y) < 28) printf("    van at %.1f %.1f\n", q->x, q->y);
    }
    fflush(stdout);
  }
  printf("arrived %d of %d; %.0f km, %.0f min driven, slowest step %.1f ms; per km:", done, trace ? 1 : n, km, mins, worst); for (auto& [x, y] : all) printf(" %s %.2f", x.c_str(), y / km); puts("");
}
