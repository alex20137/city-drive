#include "citystream/Stream.h"
#include "citystream/Signs.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace citystream {
namespace {

constexpr uint32_t kLargest = 64u << 20;   // no part of a city is this large; a damaged number must not ask for more memory
constexpr double kTurn = 6.283185307179586;

double gap(Vec2 p, Key k, double size) {
  const double x = std::max({k.x * size - p.x, 0.0, p.x - (k.x + 1) * size});
  const double y = std::max({k.y * size - p.y, 0.0, p.y - (k.y + 1) * size});
  return std::sqrt(x * x + y * y);
}

struct Cutter {
  const std::vector<uint8_t>& bytes;
  size_t at;
  bool ok = true;
  template <class T> void take(View<T>& v, uint32_t count) {
    const size_t size = static_cast<size_t>(count) * sizeof(T);
    if (!ok || size > bytes.size() - at) { ok = false; return; }
    v.data = reinterpret_cast<const T*>(bytes.data() + at);
    v.count = count;
    at = std::min(bytes.size(), (at + size + 7) & ~size_t{7});
  }
};

template <class V> bool indicesFit(const View<uint32_t>& indices, const View<V>& vertices) {
  if (indices.count % 3) return false;
  for (uint32_t i : indices) if (i >= vertices.count) return false;
  return true;
}
bool sectionsFit(const View<Section>& sections, const View<uint32_t>& indices, uint32_t materials) {
  uint32_t next = 0;
  for (const Section& s : sections) {
    if (s.firstIndex != next || s.indices > indices.count - next || s.indices % 3 || s.material >= materials) return false;
    next += s.indices;
  }
  return next == indices.count;
}

struct Rgb { uint8_t r, g, b; };
// Colour of plain ground and of roofs, as numbers for the screen (sRGB). 0 to 15 ground, 16 and up roofs.
constexpr Rgb kColours[] = {
  {104, 99, 90}, {92, 90, 84}, {120, 113, 101}, {76, 80, 55}, {84, 88, 60}, {96, 92, 70}, {110, 108, 104}, {88, 84, 78},
  {128, 122, 110}, {58, 58, 60}, {46, 60, 62}, {98, 92, 84}, {82, 92, 62}, {122, 104, 80}, {80, 80, 80}, {62, 74, 42},   // 9 rails, 10 water, 11 railway, 12 cemetery, 13 playground, 14 car park, 15 wood
  {118, 62, 46}, {134, 74, 54}, {104, 58, 46}, {92, 90, 88}, {110, 108, 104}, {74, 74, 76}, {126, 122, 114}, {84, 60, 50},
  {140, 138, 132}, {66, 70, 74}, {96, 100, 98}, {150, 84, 60}, {112, 96, 84}, {88, 84, 80}, {120, 112, 100}, {80, 80, 82}};
Rgb lookOf(uint8_t look) { return kColours[look % (sizeof kColours / sizeof *kColours)]; }

Mesh meshOf(const View<Vertex>& vertices, const View<uint32_t>& indices, const View<Section>& sections, bool paint) {
  Mesh m;
  m.corners.resize(vertices.count);
  for (uint32_t i = 0; i < vertices.count; ++i) {
    const Vertex& v = vertices[i];
    Mesh::Corner& c = m.corners[i];
    const double x = v.x * kGroundStep, y = v.y * kGroundStep, z = v.z * kStep;
    c.x = static_cast<float>(x * 100);
    c.y = static_cast<float>(-y * 100);
    c.z = static_cast<float>(z * 100) + (paint ? .5f : 0.f);
    c.nx = c.ny = 0;
    c.nz = 1;
    // Flat ground repeats its picture every 4 m. A kerb runs along: 4 m along, and up its face.
    c.u = static_cast<float>(x / 4);
    c.v = static_cast<float>(y / 4);
    if (v.turn == 254) c.nz = -1;   // the underside of a bridge
    else if (v.turn != 255) {
      const double a = v.turn * (kTurn / 250);
      c.nx = static_cast<float>(std::cos(a));
      c.ny = static_cast<float>(-std::sin(a));
      c.nz = 0;
      c.u = static_cast<float>((y * std::cos(a) - x * std::sin(a)) / 4);
      c.v = static_cast<float>(z / .3);
    }
    const Rgb k = lookOf(v.look);
    c.r = k.r; c.g = k.g; c.b = k.b; c.a = 255;
  }
  m.indices.resize(indices.count);
  // The file winds triangles anticlockwise seen from outside, with y north. Turning y round makes that clockwise, which Unreal wants: the order stays.
  for (uint32_t i = 0; i < indices.count; ++i) m.indices[i] = indices[i];
  for (const Section& s : sections) {
    if (!s.indices) continue;
    Mesh::Range r{s.material, s.firstIndex, s.indices, UINT32_MAX, 0};
    for (uint32_t i = 0; i < s.indices; ++i) {
      const uint32_t k = m.indices[s.firstIndex + i];
      r.low = std::min(r.low, k);
      r.high = std::max(r.high, k);
    }
    m.ranges.push_back(r);
  }
  return m;
}

}  // namespace

CityFile::~CityFile() { if (file_) std::fclose(file_); }

bool CityFile::open(const char* path, Unpack unpack, std::string& problem) {
  const auto no = [&](const char* why) { problem = std::string(path) + ": " + why; return false; };
  if (file_) return no("this reader is already in use");
  std::FILE* f = std::fopen(path, "rb");
  if (!f) return no("cannot be opened");
  file_ = f;
  unpack_ = unpack;
  std::fseek(f, 0, SEEK_END);
  const long long size = std::ftell(f);
  std::fseek(f, 0, SEEK_SET);
  FileHead head;
  if (std::fread(&head, sizeof head, 1, f) != 1 || std::memcmp(head.magic, "CTT1", 4) != 0) return no("is not a city file");
  if (head.version != kVersion) return no("was made for another version of the game. Run tools/make_tiles again");
  if (head.entries > 1000000 || static_cast<long long>(sizeof head + head.entries * sizeof(Entry)) > size) return no("is cut short");
  std::vector<Entry> list(head.entries);
  if (!list.empty() && std::fread(list.data(), sizeof(Entry), list.size(), f) != list.size()) return no("is cut short");
  for (const Entry& e : list) {
    if (e.part >= static_cast<uint32_t>(Part::Count) || e.offset > static_cast<uint64_t>(size) || e.packed > static_cast<uint64_t>(size) - e.offset || e.raw > kLargest) return no("is damaged");
    index_[e.part][Key{e.x, e.y}] = e;
  }
  head.city[15] = 0;
  city_ = head.city;
  return true;
}

const Entry* CityFile::find(Part part, Key key) const {
  const auto& index = index_[static_cast<size_t>(part)];
  const auto i = index.find(key);
  return i == index.end() ? nullptr : &i->second;
}

bool CityFile::fetch(Part part, Key key, std::vector<uint8_t>& raw) const {
  const Entry* e = find(part, key);
  if (!e || !file_ || !unpack_) return false;
  std::vector<uint8_t> packed(e->packed);
  {
    const std::lock_guard<std::mutex> hold(lock_);
    if (std::fseek(file_, static_cast<long>(e->offset), SEEK_SET) != 0) return false;
    if (std::fread(packed.data(), 1, packed.size(), file_) != packed.size()) return false;
  }
  if (checksum(packed.data(), packed.size()) != e->check) return false;
  raw.resize(e->raw);
  return unpack_(packed.data(), e->packed, raw.data(), e->raw);
}

bool CityFile::read(Key key, RawTile& out) const {
  if (!fetch(Part::Tile, key, out.bytes) || out.bytes.size() < sizeof(TileHead)) return false;
  TileHead h;
  std::memcpy(&h, out.bytes.data(), sizeof h);
  if (h.magic != kTileMagic) return false;
  out.key = key;
  Cutter cut{out.bytes, sizeof h};
  cut.take(out.vertices, h.vertices);
  cut.take(out.indices, h.indices);
  cut.take(out.sections, h.sections);
  cut.take(out.paintVertices, h.paintVertices);
  cut.take(out.paintIndices, h.paintIndices);
  cut.take(out.paintSections, h.paintSections);
  cut.take(out.walls, h.walls);
  cut.take(out.buildings, h.buildings);
  cut.take(out.trees, h.trees);
  cut.take(out.signs, h.signs);
  return cut.ok && indicesFit(out.indices, out.vertices) && indicesFit(out.paintIndices, out.paintVertices) &&
         sectionsFit(out.sections, out.indices, static_cast<uint32_t>(Ground::Count)) && sectionsFit(out.paintSections, out.paintIndices, static_cast<uint32_t>(Paint::Count));
}

bool CityFile::read(Key key, RawSky& out) const {
  if (!fetch(Part::Skyline, key, out.bytes) || out.bytes.size() < sizeof(SkyHead)) return false;
  SkyHead h;
  std::memcpy(&h, out.bytes.data(), sizeof h);
  if (h.magic != kSkyMagic) return false;
  out.key = key;
  Cutter cut{out.bytes, sizeof h};
  cut.take(out.vertices, h.vertices);
  cut.take(out.indices, h.indices);
  return cut.ok && indicesFit(out.indices, out.vertices);
}

bool CityFile::read(Key key, RawPieces& out) const {
  if (!fetch(Part::Pieces, key, out.bytes) || out.bytes.size() < sizeof(PiecesHead)) return false;
  PiecesHead h;
  std::memcpy(&h, out.bytes.data(), sizeof h);
  if (h.magic != kPiecesMagic) return false;
  out.key = key;
  Cutter cut{out.bytes, sizeof h};
  cut.take(out.groups, h.groups);
  cut.take(out.pieces, h.pieces);
  if (!cut.ok) return false;
  for (const Group& g : out.groups) if (g.first > out.pieces.count || g.count > out.pieces.count - g.first) return false;
  return true;
}

Mesh groundMesh(const RawTile& t) {
  Mesh m = meshOf(t.vertices, t.indices, t.sections, false);
  // Paving and kerbs lie along the streets of the tile (kGrain); the number goes where nothing else is.
  for (const Mesh::Range& r : m.ranges)
    if (r.material == static_cast<uint32_t>(Ground::Paving) || r.material == static_cast<uint32_t>(Ground::Kerb))
      for (uint32_t i = r.first; i < r.first + r.indices; ++i) m.corners[m.indices[i]].a = t.vertices[m.indices[i]].look;
  // Sloping roofs: every face has its own corners, so the corner's normal is the face's.
  for (const Mesh::Range& r : m.ranges) {
    if (r.material != static_cast<uint32_t>(Ground::Plain)) continue;
    for (uint32_t i = r.first; i < r.first + r.indices; i += 3) {
      Mesh::Corner &a = m.corners[m.indices[i]], &b = m.corners[m.indices[i + 1]], &c = m.corners[m.indices[i + 2]];
      if (a.z == b.z && b.z == c.z) continue;
      const float ux = b.x - a.x, uy = b.y - a.y, uz = b.z - a.z, vx = c.x - a.x, vy = c.y - a.y, vz = c.z - a.z;
      float nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
      const float l = std::sqrt(nx * nx + ny * ny + nz * nz);
      if (l < 1e-6f) continue;
      if (nz < 0) { nx = -nx; ny = -ny; nz = -nz; }
      for (Mesh::Corner* k : {&a, &b, &c}) { k->nx = nx / l; k->ny = ny / l; k->nz = nz / l; }
    }
  }
  for (const Mesh::Range& r : m.ranges)
    if (r.material == static_cast<uint32_t>(Ground::Wire))
      for (uint32_t i = r.first; i < r.first + r.indices; ++i) {
        Mesh::Corner& c = m.corners[m.indices[i]];
        const Rgb k = lookOf(9);
        c.r = k.r; c.g = k.g; c.b = k.b;
        c.a = t.vertices[m.indices[i]].look;
      }
  return m;
}

Mesh takeOut(Mesh& from, uint32_t material) {
  Mesh out;
  std::unordered_map<uint32_t, uint32_t> moved;
  std::vector<uint32_t> left;
  std::vector<Mesh::Range> ranges;
  for (Mesh::Range r : from.ranges) {
    const auto first = from.indices.begin() + static_cast<std::ptrdiff_t>(r.first), last = first + static_cast<std::ptrdiff_t>(r.indices);
    if (r.material != material) {
      r.first = static_cast<uint32_t>(left.size());
      left.insert(left.end(), first, last);
      ranges.push_back(r);
      continue;
    }
    const uint32_t at = static_cast<uint32_t>(out.indices.size());
    for (auto i = first; i != last; ++i) {
      const auto put = moved.emplace(*i, static_cast<uint32_t>(out.corners.size()));
      if (put.second) out.corners.push_back(from.corners[*i]);
      out.indices.push_back(put.first->second);
    }
    out.ranges.push_back({r.material, at, r.indices, 0, static_cast<uint32_t>(out.corners.size()) - 1});
  }
  if (!out.ranges.empty()) {
    from.indices = std::move(left);
    from.ranges = std::move(ranges);
  }
  return out;
}

// For what the numbers of the strips mean see Format.h. The material reads: u across in metres or shares, v the second number.
Mesh paintMesh(const RawTile& t, double repairs) {
  Mesh m = meshOf(t.paintVertices, t.paintIndices, t.paintSections, true);
  for (uint32_t i = 0; i < t.paintVertices.count; ++i) {   // everything here lies flat
    const Vertex& v = t.paintVertices[i];
    Mesh::Corner& c = m.corners[i];
    c.nx = c.ny = 0;
    c.nz = 1;
    c.u = v.look;
    c.v = v.turn;
  }
  std::vector<uint32_t> kept;
  std::vector<bool> lowered(t.paintVertices.count);
  for (Mesh::Range& r : m.ranges) {
    const auto kind = static_cast<Paint>(r.material);
    const float down = kind == Paint::Repair ? .2f : kind == Paint::Lane || kind == Paint::Setts ? .35f : 0;
    // Each corner once: the corners of the kinds lie mixed, so low..high would take in others and push the strips under the road.
    for (uint32_t i = r.first; i < r.first + r.indices && down > 0; ++i)
      if (const uint32_t c = m.indices[i]; !lowered[c]) {
        lowered[c] = true;
        m.corners[c].z -= down;
      }
    const uint32_t first = static_cast<uint32_t>(kept.size());
    for (uint32_t i = r.first; i + 5 < r.first + r.indices + (kind == Paint::Repair ? 0 : 3); i += kind == Paint::Repair ? 6 : 3) {
      if (kind == Paint::Repair) {
        const Mesh::Corner& c = m.corners[m.indices[i]];   // the first corner has the smaller numbers
        if (std::fmod(c.u * .37 + c.v * .61, 1) >= repairs) continue;
      }
      for (uint32_t k = 0; k < (kind == Paint::Repair ? 6u : 3u); ++k) kept.push_back(m.indices[i + k]);
    }
    r.first = first;
    r.indices = static_cast<uint32_t>(kept.size()) - first;
  }
  m.indices = std::move(kept);
  m.ranges.erase(std::remove_if(m.ranges.begin(), m.ranges.end(), [](const Mesh::Range& r) { return r.indices == 0; }), m.ranges.end());
  return m;
}

Mesh skyMesh(const RawSky& s) {
  Mesh m;
  m.corners.resize(s.vertices.count);
  for (uint32_t i = 0; i < s.vertices.count; ++i) {
    const SkyVertex& v = s.vertices[i];
    Mesh::Corner& c = m.corners[i];
    c.x = v.x * 2.f;
    c.y = v.y * -2.f;
    c.z = v.z;
    c.nx = c.ny = 0;
    c.nz = 1;
    if (v.turn != 255) {
      const double a = v.turn * (kTurn / 250);
      c.nx = static_cast<float>(std::cos(a));
      c.ny = static_cast<float>(-std::sin(a));
      c.nz = 0;
    }
    c.u = v.u;
    c.v = v.v;
    c.r = v.r;
    c.g = v.g;
    c.b = v.b;
    c.a = v.turn == 255 ? 0 : 255;   // no windows on roofs
  }
  m.indices.assign(s.indices.begin(), s.indices.end());
  if (!m.indices.empty()) m.ranges.push_back({0, 0, s.indices.count, 0, s.vertices.count - 1});
  return m;
}

std::vector<Piece> wallPieces(const RawTile& t) {
  std::vector<Piece> all;
  all.reserve(t.walls.count);
  for (const Wall& w : t.walls) {
    Piece p;
    // 30 cm behind the front, where the facade pieces are put on; shorter at both ends, so that it does not stand out round the corner.
    const double turn = w.turn * (kTurn / 65536), c = std::cos(turn), s = std::sin(turn), cut = w.length > 150 ? 30 : 0;
    p.x = static_cast<float>(w.x + c * cut - s * 30);
    p.y = static_cast<float>(-(w.y + s * cut + c * 30));
    p.z = w.base;
    p.yaw = static_cast<float>(-w.turn * (360.0 / 65536));
    p.scaleX = static_cast<float>((w.length - 2 * cut) / 100);
    p.scaleY = 1;
    p.scaleZ = w.height / 100.f;
    const bool blank = w.flags & Blank;
    p.look[0] = static_cast<float>((blank ? 0 : w.bays) + 256 * w.storeys);
    p.look[1] = static_cast<float>(w.style + 256 * w.wear);
    p.look[2] = (w.seed + .5f) / 256;
    p.look[3] = w.ground * 10.f / static_cast<float>(w.height ? w.height : 1);
    p.look[4] = static_cast<float>(w.r * 65536 + w.g * 256 + w.b);
    all.push_back(p);
  }
  return all;
}

std::vector<Piece> kitPieces(const RawPieces& t, const Group& g) {
  std::vector<Piece> all;
  all.reserve(g.count);
  for (uint32_t i = g.first; i < g.first + g.count; ++i) {
    const Placed& w = t.pieces[i];
    all.push_back({static_cast<float>(w.x), static_cast<float>(-w.y), static_cast<float>(w.z), static_cast<float>(-w.turn * (360.0 / 65536)), w.scaleU / 100.f, 1, w.scaleZ / 100.f,
                   {static_cast<float>(w.r * 65536 + w.g * 256 + w.b), static_cast<float>(w.wear + 256 * w.surface + 65536 * w.frame), static_cast<float>(w.shutter + 256 * w.room + 65536 * w.lit), (w.seed + .5f) / 256, 0}});
  }
  return all;
}

std::vector<Piece> treePieces(const RawTile& t, uint8_t kind) {
  std::vector<Piece> all;
  for (const Tree& w : t.trees) {
    if (w.kind != kind) continue;
    // Trees differ in size, lamps do not, plants do. Balcony plants and scaffolding (kinds 95 and 103) keep a height there instead, with its upper bits in `who`.
    const bool raised = kind == 95 || kind == 103;
    if (kind == 80) {   // short grass: a row of square metres, each turned its own way so that no pattern shows
      for (int i = 0; i < w.size; ++i) {
        const uint32_t r = (static_cast<uint32_t>(w.x + i * 100 + 32768) * 73856093u ^ static_cast<uint32_t>(w.y + 32768) * 19349663u) * 2654435761u >> 16;
        const float big = 1.f + static_cast<float>(r % 13) * .02f;
        all.push_back({static_cast<float>(w.x + i * 100), static_cast<float>(-w.y), 13.f, static_cast<float>(r % 4 * 90), big, big, .8f + static_cast<float>(r / 16 % 16) * .035f, {static_cast<float>(r % 101) / 101.f, 0, 0, 0, 0}});
      }
      continue;
    }
    const float size = kind < 2 ? .7f + static_cast<float>(w.size) / 255.f * .6f + static_cast<float>(std::max(0, w.size - 200)) * .009f : kind >= 80 && kind <= 96 && !raised ? .55f + static_cast<float>(w.size) / 255.f * .9f : 1.f;
    all.push_back({static_cast<float>(w.x), static_cast<float>(-w.y), raised ? static_cast<float>(((w.who >> 2) << 8 | w.size) + (kind == 103 ? 13 : 0)) : 13.f, w.turn * (360.f / 256), size, size, size, {w.size / 255.f, 0, 0, 0, 0}});
  }
  return all;
}

std::vector<Piece> signPieces(const RawTile& t, uint8_t shape, bool italy) {
  std::vector<Piece> all;
  for (const Sign& w : t.signs) {
    const double a = w.turn * (kTurn / 65536);
    Piece p{static_cast<float>(w.x), static_cast<float>(-w.y), static_cast<float>(w.z), static_cast<float>(-w.turn * (360.0 / 65536)), 1, 1, 1, {0, static_cast<float>((w.post * 2654435761u >> 24) / 255.0), 0, 0, 0}};
    if (!w.kind) {
      if (shape) continue;
      p.scaleZ = w.up / 100.f;
    } else {
      const SignLook k = signLook(w.kind, w.value, italy);
      if (k.cell == 255 || static_cast<uint8_t>(k.shape) != shape) continue;
      p.x += static_cast<float>(std::cos(a) * 4.5);   // in front of the post
      p.y -= static_cast<float>(std::sin(a) * 4.5);
      p.z += w.up;
      p.scaleY = k.wide;
      p.scaleZ = k.high;
      p.look[0] = k.cell;
    }
    all.push_back(p);
  }
  return all;
}

double RingPlanner::distance(Layer layer, Key key) const {
  const double size = layer == Layer::Sky ? kSkyCell : kTile;
  const double now = gap(car_, key, size);
  const Vec2 soon{car_.x + velocity_.x * rings_.ahead, car_.y + velocity_.y * rings_.ahead};
  return std::min(now, gap(soon, key, size));
}

bool RingPlanner::leaves(Layer layer, Key key) const { return distance(layer, key) > reach(layer) + rings_.slack; }

std::vector<Want> RingPlanner::wanted() const {
  std::vector<Want> all;
  for (Layer layer : {Layer::Body, Layer::Detail, Layer::Sky}) {
    const double size = layer == Layer::Sky ? kSkyCell : kTile, r = reach(layer) + 1 + std::hypot(velocity_.x, velocity_.y) * rings_.ahead;
    const Part part = layer == Layer::Sky ? Part::Skyline : Part::Tile;
    const auto cell = [&](double v) { return static_cast<int32_t>(std::floor(v / size)); };
    for (int32_t y = cell(car_.y - r); y <= cell(car_.y + r); ++y)
      for (int32_t x = cell(car_.x - r); x <= cell(car_.x + r); ++x) {
        const Key k{x, y};
        const double d = distance(layer, k);
        if (d <= reach(layer) && file_.has(part, k)) all.push_back({layer, k, d});
      }
  }
  // The body of a tile always comes before its detail; the skyline can wait behind both.
  std::sort(all.begin(), all.end(), [](const Want& a, const Want& b) {
    const double x = a.distance + (a.layer == Layer::Body ? 0 : a.layer == Layer::Detail ? 1 : 500), y = b.distance + (b.layer == Layer::Body ? 0 : b.layer == Layer::Detail ? 1 : 500);
    if (x != y) return x < y;
    if (a.layer != b.layer) return a.layer < b.layer;
    return a.key.y != b.key.y ? a.key.y < b.key.y : a.key.x < b.key.x;
  });
  return all;
}

}  // namespace citystream
