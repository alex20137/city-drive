// density <x.tiles>: where the most facade pieces stand within 300 m of a point.
#include <algorithm>
#include <cstdio>
#include <cmath>
#include <zlib.h>
#include <map>
#include "citystream/Stream.h"
using namespace citystream;
int main(int, char** a) { CityFile f; std::string why; if (!f.open(a[1], [](const uint8_t* p, uint32_t n, uint8_t* q, uint32_t r) { uLongf g = r; return uncompress(q, &g, p, n) == Z_OK; }, why)) return 1; std::map<std::pair<int, int>, size_t> n, wn; for (int y = -90; y < 90; ++y) for (int x = -90; x < 90; ++x) { RawPieces p; if (f.has(Part::Pieces, {x, y}) && f.read({x, y}, p)) n[{x, y}] = p.pieces.count; RawTile t; if (f.has(Part::Tile, {x, y}) && f.read({x, y}, t)) wn[{x, y}] = t.walls.count; }
  std::vector<std::pair<size_t, std::pair<int, int>>> s; for (auto& [k, v] : n) { size_t sum = 0; for (int dy = -2; dy <= 2; ++dy) for (int dx = -2; dx <= 2; ++dx) { const double gx = std::max(0, std::abs(dx) - 1) * 256 + (dx ? 128 : 0), gy = std::max(0, std::abs(dy) - 1) * 256 + (dy ? 128 : 0); if (std::hypot(gx, gy) <= 300) if (auto i = n.find({k.first + dx, k.second + dy}); i != n.end()) sum += i->second; } s.push_back({sum, k}); }
  std::sort(s.rbegin(), s.rend()); for (size_t i = 0; i < s.size(); i += i < 10 ? 1 : s.size() / 8) std::printf("%zu pieces round (%d, %d) m\n", s[i].first, s[i].second.first * 256 + 128, s[i].second.second * 256 + 128); size_t w = 0; for (int dy = -4; dy <= 4; ++dy) for (int dx = -4; dx <= 4; ++dx) w += wn[{dx, dy}]; std::printf("walls within 1 km of the centre: about %zu\n", w); }
