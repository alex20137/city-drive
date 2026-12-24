// dump_rules <x.city>: what the driving core makes of a city file, as lines of text for check_rules.py.
//   R way index one laneF laneB busF busB "arrowsF" "arrowsB" saidLanes saidTurns      every road for cars
//   G way dir node "arrows" said exits                                                  guessed arrows; exits: L, T, R the core lets a car take there
//   B from via to only | P way kind (paint and posts, kind 11 = speed bump) come from the maker's own counts
#include <zlib.h>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iterator>
#include "citydrive/City.h"
#include "citydrive/CityFile.h"
#include "citydrive/DetMath.h"
using namespace citydrive;
static bool unpack(const uint8_t* a, std::size_t n, uint8_t* b, std::size_t m) { uLongf k = m; return uncompress(b, &k, a, n) == Z_OK && k == m; }
int main(int c, char** a) {
  if (c < 2) return 2;
  std::ifstream f(a[1], std::ios::binary);
  std::string s((std::istreambuf_iterator<char>(f)), {}), e;
  file::CityFile q; City C;
  if (!file::read(s, unpack, q, false, e)) { fprintf(stderr, "%s\n", e.c_str()); return 1; }
  const file::CityFile keep = q;
  if (!C.load(q, e)) { fprintf(stderr, "%s\n", e.c_str()); return 1; }
  const auto& N = keep.net; const auto& W = keep.words;
  for (uint32_t i = 0; i < N.drivable; ++i) { const auto& r = N.roads[i]; printf("R\t%lld\t%u\t%d\t%d\t%d\t%d\t%d\t%s\t%s\t%d\t%d\n", (long long)r.id, i, r.flags & file::OneWay ? 1 : 0, r.lanes[0], r.lanes[1], r.bus[0], r.bus[1], W[r.turns[0]].c_str(), W[r.turns[1]].c_str(), file::said(r.said, file::SaidLanes), file::said(r.said, file::SaidTurns)); }
  for (const Edge& g : C.edges()) {
    if (g.sureTurns || !g.turns) continue;
    std::string ex, ar; const double h = g.at(g.len).h;
    bool L = false, T = false, R = false;
    for (const Edge* n : g.next) { const double d = dm::wrap(n->at(0).h - h); if (d > 0.25 && d < 2.7) L = true; if (d < -0.25 && d > -2.7) R = true; if (std::abs(d) < 0.9) T = true; }
    ex = std::string(L ? "L" : "") + (T ? "T" : "") + (R ? "R" : "");
    for (size_t k = 0; k < g.turns->size(); ++k) ar += (k ? "|" : "") + (*g.turns)[k];
    printf("G\t%lld\t%d\t%s\t%d\t%s\n", (long long)g.way->id, g.dir, ar.c_str(), g.lanes, ex.c_str());
  }
}
