// Tests of the city loader: files are read back exactly, damaged ones are refused, and a moving car never reaches a street that was not asked for in time.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <map>
#include <set>
#include <string>

#include "citystream/Stream.h"

using namespace citystream;

namespace {
int failed = 0;
void check(bool ok, const char* what) {
  if (!ok) { std::printf("FAILED: %s\n", what); ++failed; }
}

bool copy(const uint8_t* from, uint32_t packed, uint8_t* to, uint32_t raw) {   // the tests do without packing
  if (packed != raw) return false;
  std::memcpy(to, from, raw);
  return true;
}
template <class T> void put(std::string& to, const std::vector<T>& v) {
  to.append(reinterpret_cast<const char*>(v.data()), v.size() * sizeof(T));
  while (to.size() & 7) to += '\0';
}
std::string tile() {
  // One square of asphalt, 10 m wide, anticlockwise from above, and one kerb face that looks east.
  const std::vector<Vertex> v = {{-1000, -1000, 0, 0, 255}, {1000, -1000, 0, 0, 255}, {1000, 1000, 0, 0, 255}, {-1000, 1000, 0, 0, 255}, {1000, -1000, 0, 0, 0}, {1000, 1000, 0, 0, 0}, {1000, 1000, 13, 0, 0}};
  const std::vector<uint32_t> i = {0, 1, 2, 0, 2, 3, 4, 5, 6};
  const std::vector<Section> s = {{0, 0, 6, 0}, {3, 6, 3, 0}};
  std::vector<Wall> w(1);
  w[0] = {};
  w[0].x = 200; w[0].y = 300; w[0].length = 1200; w[0].height = 1500; w[0].turn = 0; w[0].bays = 4; w[0].storeys = 5; w[0].ground = 36; w[0].r = 1; w[0].g = 2; w[0].b = 3;
  TileHead h{};
  h.magic = kTileMagic; h.vertices = 7; h.indices = 9; h.sections = 2; h.walls = 1;
  std::string raw(reinterpret_cast<const char*>(&h), sizeof h);
  put(raw, v); put(raw, i); put(raw, s); put(raw, w);
  return raw;
}
bool save(const char* path, const std::map<std::pair<int, int>, std::string>& tiles, uint32_t version = kVersion) {
  FileHead h{{'C', 'T', 'T', '1'}, version, static_cast<uint32_t>(tiles.size()), 0, "test"};
  std::vector<Entry> e;
  uint64_t at = sizeof h + tiles.size() * sizeof(Entry);
  for (const auto& [k, raw] : tiles) {
    const uint32_t n = static_cast<uint32_t>(raw.size());
    e.push_back({k.second, k.first, at, n, n, checksum(reinterpret_cast<const uint8_t*>(raw.data()), n), 0});
    at += n;
  }
  std::FILE* f = std::fopen(path, "wb");
  if (!f) return false;
  std::fwrite(&h, sizeof h, 1, f);
  std::fwrite(e.data(), sizeof(Entry), e.size(), f);
  for (const auto& [k, raw] : tiles) std::fwrite(raw.data(), 1, raw.size(), f);
  return std::fclose(f) == 0;
}
}  // namespace

int main() {
  const char* path = "citystream_test.tiles";
  std::string why;
  {
    save(path, {{{0, 0}, tile()}});
    CityFile f;
    check(f.open(path, &copy, why), "a sound file opens");
    check(f.city() == "test" && f.count(Part::Tile) == 1 && f.has(Part::Tile, {0, 0}) && !f.has(Part::Tile, {1, 0}), "the index is right");
    RawTile t;
    check(f.read(Key{0, 0}, t) && t.vertices.count == 7 && t.walls.count == 1, "the tile reads back");
    RawTile none;
    check(!f.read(Key{5, 5}, none), "a tile that is not there is not read");
    const Mesh m = groundMesh(t);
    check(m.corners.size() == 7 && m.ranges.size() == 2 && m.ranges[1].material == 3 && m.ranges[1].low == 4 && m.ranges[1].high == 6, "sections keep their materials");
    check(m.corners[0].x == -500 && m.corners[0].y == 500, "north becomes minus y");
    // Unreal takes (b - c) x (a - c) as the way a triangle looks.
    for (int k : {0, 6}) {
      const Mesh::Corner &a = m.corners[m.indices[static_cast<size_t>(k)]], &b = m.corners[m.indices[static_cast<size_t>(k + 1)]], &c = m.corners[m.indices[static_cast<size_t>(k + 2)]];
      const float ux = b.x - c.x, uy = b.y - c.y, uz = b.z - c.z, vx = a.x - c.x, vy = a.y - c.y, vz = a.z - c.z;
      check((uy * vz - uz * vy) * a.nx + (uz * vx - ux * vz) * a.ny + (ux * vy - uy * vx) * a.nz > 0, "triangles look the way their corners say");
    }
    const std::vector<Piece> w = wallPieces(t);
    check(w.size() == 1 && w[0].look[0] == 4 + 256 * 5 && w[0].look[4] == 66051.f && std::fabs(w[0].look[3] - .24f) < 1e-5f, "a wall keeps its numbers");
    check(w[0].x == 230 && w[0].y == -330 && std::fabs(w[0].scaleX - 11.4f) < 1e-5f, "the wall stands behind the facade pieces");
  }
  {
    // Every kind of damage is refused, none of it crashes: cut short, one wrong byte, indices outside, another version.
    const std::string good = tile();
    std::string bad = good;
    bad[sizeof(TileHead) + 7 * 8 + 0] = 99;   // an index beyond the corners, with a right checksum
    save(path, {{{0, 0}, bad}, {{0, 1}, good}});
    CityFile f;
    RawTile t;
    check(f.open(path, &copy, why) && !f.read(Key{0, 0}, t) && f.read(Key{1, 0}, t), "an index outside its list is refused, its neighbour is not");
    for (size_t cut : {size_t{0}, size_t{10}, size_t{40}, size_t{70}, size_t{200}}) {
      std::string all;
      std::FILE* in = std::fopen(path, "rb");
      for (int c; (c = std::fgetc(in)) != EOF;) all += static_cast<char>(c);
      std::fclose(in);
      const char* part = "citystream_cut.tiles";
      std::FILE* o = std::fopen(part, "wb");
      std::fwrite(all.data(), 1, cut, o);
      std::fclose(o);
      CityFile g;
      check(!g.open(part, &copy, why), "a file that is cut short does not open");
      std::remove(part);
    }
    std::FILE* o = std::fopen(path, "r+b");
    std::fseek(o, -20, SEEK_END);
    std::fputc(77, o);
    std::fclose(o);
    CityFile g;
    check(g.open(path, &copy, why) && !g.read(Key{1, 0}, t), "a wrong byte is noticed");
    save(path, {{{0, 0}, good}}, kVersion + 1);
    CityFile v;
    check(!v.open(path, &copy, why), "another version is refused");
  }
  {
    // A car drives 6 km through a full grid at 25 m/s. Two parts are finished per third of a second, which is slower than measured.
    std::map<std::pair<int, int>, std::string> grid;
    for (int y = -8; y < 8; ++y) for (int x = -8; x < 32; ++x) grid[{y, x}] = tile();
    save(path, grid);
    CityFile f;
    check(f.open(path, &copy, why), "the grid opens");
    RingPlanner plan(f, {});
    std::set<std::pair<int, std::pair<int, int>>> stands;
    plan.move({0, 0}, {0, 0});
    for (const Want& w : plan.wanted()) stands.insert({static_cast<int>(w.layer), {w.key.x, w.key.y}});
    double nearest = 1e9;
    size_t most = 0, coming = 0, going = 0;
    for (int step = 0; step < 720; ++step) {
      const Vec2 car{step * 25 / 3.0, 40 * std::sin(step * .02)};
      plan.move(car, {25, 0});
      int done = 0;
      double last = -1;
      for (const Want& w : plan.wanted()) {
        check(w.layer != Layer::Body || w.distance >= last, "the nearest street comes first");
        if (w.layer == Layer::Body) last = w.distance;
        const auto key = std::make_pair(static_cast<int>(w.layer), std::make_pair(w.key.x, w.key.y));
        if (stands.count(key)) continue;
        if (w.layer == Layer::Body) {
          const double x = std::max({w.key.x * kTile - car.x, 0.0, car.x - (w.key.x + 1) * kTile}), y = std::max({w.key.y * kTile - car.y, 0.0, car.y - (w.key.y + 1) * kTile});
          nearest = std::min(nearest, std::hypot(x, y));
        }
        if (done++ < 2) { stands.insert(key); ++coming; }
      }
      for (auto i = stands.begin(); i != stands.end();) {
        if (plan.leaves(static_cast<Layer>(i->first), {i->second.first, i->second.second})) { i = stands.erase(i); ++going; }
        else ++i;
      }
      most = std::max(most, stands.size());
    }
    check(nearest > 900, "no street is missing within 900 m of the car");
    check(coming < 900 && going < 900, "nothing comes and goes at the edge");
    std::printf("nearest missing street %.0f m, at most %zu parts, %zu came, %zu went\n", nearest, most, coming, going);
  }
  std::remove(path);
  if (!failed) std::puts("all right");
  return failed ? 1 : 0;
}
