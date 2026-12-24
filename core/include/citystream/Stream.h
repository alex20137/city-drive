// Loading a city round a moving car. No engine types: reading, building and planning are the same in the tests and in the game.
#pragma once
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>

#include "citystream/Format.h"

namespace citystream {

struct Key {
  int32_t x = 0, y = 0;
  bool operator==(const Key&) const = default;
};
struct KeyHash { size_t operator()(const Key& k) const { return static_cast<size_t>(static_cast<uint32_t>(k.x)) * 73856093u ^ static_cast<uint32_t>(k.y) * 19349663u; } };
struct Vec2 { double x = 0, y = 0; };

inline Vec2 centreOf(Key k, double size = kTile) { return {(k.x + .5) * size, (k.y + .5) * size}; }

/** How to undo the packing (zlib). The game passes the engine's own, the tests pass the system's. */
using Unpack = bool (*)(const uint8_t* from, uint32_t packed, uint8_t* to, uint32_t raw);

/** The arrays of one unpacked tile. They point into `bytes`. */
template <class T> struct View {
  const T* data = nullptr;
  uint32_t count = 0;
  const T* begin() const { return data; }
  const T* end() const { return data + count; }
  const T& operator[](size_t i) const { return data[i]; }
};
struct RawTile {
  Key key;
  std::vector<uint8_t> bytes;
  View<Vertex> vertices;
  View<uint32_t> indices;
  View<Section> sections;
  View<Vertex> paintVertices;
  View<uint32_t> paintIndices;
  View<Section> paintSections;
  View<Wall> walls;
  View<Building> buildings;
  View<Tree> trees;
  View<Sign> signs;
};
struct RawPieces {
  Key key;
  std::vector<uint8_t> bytes;
  View<Group> groups;
  View<Placed> pieces;
};
struct RawSky {
  Key key;
  std::vector<uint8_t> bytes;
  View<SkyVertex> vertices;
  View<uint32_t> indices;
};

/** Read-only and safe to use from several threads at once. */
class CityFile {
 public:
  CityFile() = default;
  CityFile(const CityFile&) = delete;
  CityFile& operator=(const CityFile&) = delete;
  ~CityFile();
  bool open(const char* path, Unpack unpack, std::string& problem);
  bool has(Part part, Key key) const { return find(part, key) != nullptr; }
  bool read(Key key, RawTile& out) const;     // false: not in the file, or damaged
  bool read(Key key, RawSky& out) const;
  bool read(Key key, RawPieces& out) const;
  size_t count(Part part) const { return index_[static_cast<size_t>(part)].size(); }
  const std::string& city() const { return city_; }

 private:
  const Entry* find(Part part, Key key) const;
  bool fetch(Part part, Key key, std::vector<uint8_t>& raw) const;
  std::FILE* file_ = nullptr;
  mutable std::mutex lock_;
  Unpack unpack_ = nullptr;
  std::string city_;
  std::unordered_map<Key, Entry, KeyHash> index_[static_cast<size_t>(Part::Count)];
};

/** A mesh in the engine's axes: centimetres from the tile's centre, X east, Y south, Z up. Triangles are wound for Unreal. */
struct Mesh {
  struct Corner { float x, y, z; float nx, ny, nz; float u, v; uint8_t r, g, b, a; };
  struct Range { uint32_t material, first, indices, low, high; };
  std::vector<Corner> corners;
  std::vector<uint32_t> indices;
  std::vector<Range> ranges;
};

/** One copy of a kit piece. Centimetres from the tile's centre in the engine's axes; yaw in degrees. */
constexpr int kLooks = 5;   // free values per copy: bays + 256 storeys, style + 256 wear, chance, ground floor as a share of the height, colour as r*65536 + g*256 + b
struct Piece { float x, y, z, yaw, scaleX, scaleY, scaleZ; float look[kLooks]; };

Mesh groundMesh(const RawTile& tile);
/** Takes the triangles of one ground material out of a mesh and returns them as a mesh of their own. */
Mesh takeOut(Mesh& from, uint32_t material);
Mesh paintMesh(const RawTile& tile, double repairs = 1);   // repairs: this share of the repairs of the road is there
Mesh skyMesh(const RawSky& sky);
std::vector<Piece> wallPieces(const RawTile& tile);   // stretched copies of one wall, 1 m long, 1 m high
std::vector<Piece> kitPieces(const RawPieces& tile, const Group& group);   // free values: colour; wear + 256 surface + 65536 frame; shutter + 256 room + 65536 lit; chance; 0
std::vector<Piece> treePieces(const RawTile& tile, uint8_t kind);
std::vector<Piece> signPieces(const RawTile& tile, uint8_t shape, bool italy);   // citystream::Shape; free values: picture in the atlas, wear

enum class Layer : uint8_t { Body, Detail, Sky, Count };
struct Want { Layer layer; Key key; double distance; };

/** Which parts should stand, from where the car is and where it is going. No threads and no clock. */
class RingPlanner {
 public:
  struct Rings { double detail = 300, body = 1000, sky = 4000, slack = 60, ahead = 3; };  // metres; ahead: seconds
  RingPlanner(const CityFile& file, const Rings& rings) : file_(file), rings_(rings) {}
  void move(Vec2 car, Vec2 velocity) { car_ = car; velocity_ = velocity; }
  /** Everything that should stand now, nearest first. */
  std::vector<Want> wanted() const;
  /** May this part go? It stays until it is `slack` metres outside its ring, so that nothing comes and goes at the edge. */
  bool leaves(Layer layer, Key key) const;
  /** From the car to the nearest edge of the tile; 0 inside it. */
  double distance(Layer layer, Key key) const;

 private:
  double reach(Layer layer) const { return layer == Layer::Body ? rings_.body : layer == Layer::Detail ? rings_.detail : rings_.sky; }
  const CityFile& file_;
  Rings rings_;
  Vec2 car_, velocity_;
};

}  // namespace citystream
