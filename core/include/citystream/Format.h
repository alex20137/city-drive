// <city>.tiles: the picture of a whole city in 256 m tiles, made by tools/make_tiles.cpp from <city>.city. Little endian, no engine types.
//
//   FileHead | Entry[entries], sorted by kind, y, x | packed parts (zlib), each with a checksum over the packed bytes
//
// Lengths are measured from the centre of the tile (or skyline cell): x east, y north, z up. So 25 km from the middle of the city a
// corner is as exact as in the middle. Map data (c) OpenStreetMap contributors, ODbL 1.0.
#pragma once
#include <cstdint>

namespace citystream {

constexpr double kTile = 256;          // metres; tile (x, y) covers [x*256, (x+1)*256)
constexpr double kSkyCell = 1024;      // metres; one skyline mesh
constexpr double kGroundStep = 0.005;  // ground x and y in half centimetres
constexpr double kStep = 0.01;         // everything else in centimetres
constexpr uint32_t kVersion = 1;

enum class Part : uint32_t { Tile = 0, Skyline = 1, Pieces = 2, Count };   // Pieces: what is put on the fronts near the car

struct FileHead { char magic[4]; uint32_t version, entries, pad; char city[16]; };  // magic "CTT1"
struct Entry { int32_t x, y; uint64_t offset; uint32_t packed, raw, check, part; };

// What a triangle of ground is made of. Paint lies in its own list, because it is only put down near the car.
enum class Ground : uint32_t { Asphalt, Setts, Paving, Kerb, Plain, Wire, Count };   // Plain: yards, grass and roofs, coloured by the corner. Wire: cables overhead; `look` says how far a corner swings, 0 at its support, 255 in the middle
// Lane, Setts and Repair are no paint but what the road itself shows: opaque strips a hair above it, under the paint, that know where the lane runs.
//   Lane:   look 0..250 across the lane from left to right; turn = 16 * kind + strength (0..15). kind: bits 0-1 width of the lane (0 no wheels here, 1 3 m, 2 3.3 m,
//           3 3.7 m), bit 2 a sealed crack runs along, bit 3 a seam on its right edge; 15 = gutter, look 0..250 is 0 to 1 m from the kerb
//   Setts:  look = 128 + 10 per metre from the middle of the street; turn = 40 per metre along it, again from 0 every 3.2 m
//   Repair: look k to k+1 across, turn j to j+1 along; k and j say how big it is (kRepairWide[k % 5], kRepairLong[j % 8]) and how it looks
enum class Paint : uint32_t { White, Old, Lane, Setts, Repair, Count };
constexpr double kRepairWide[5] = {.6, .9, 1.3, 2, 3}, kRepairLong[8] = {.8, 1.2, 2, 3, 5, 8, 14, 24};
constexpr uint8_t kGrain = 250;   // paving and the top of a kerb: look = main direction of the streets of the tile, 0..249 is 0 to 90 degrees from east

// Every array follows the head in this order, each filled up to a multiple of eight bytes.
struct TileHead { uint32_t magic, vertices, indices, sections, paintVertices, paintIndices, paintSections, walls, buildings, trees, cells, signs; };
constexpr uint32_t kTileMagic = 0x31454C54;  // "TLE1"
struct Vertex { int16_t x, y, z; uint8_t look, turn; };          // z in centimetres; look: colour number, or see Paint and kGrain; turn: 255 lies flat, 254 looks down, else where the face looks, in 1/250 of a turn
struct Section { uint32_t material, firstIndex, indices, pad; };
struct Wall {                    // one straight front of a building, seen from outside from left to right
  int16_t x, y;                  // its left lower corner, centimetres
  uint16_t length, height, base; // centimetres; base: above the neighbour's roof
  uint16_t turn;                 // direction from left to right, 1/65536 of a turn from east, anticlockwise
  uint8_t bays, storeys, style, flags, ground, seed, wear, r, g, b;   // ground: height of the ground floor in decimetres; r, g, b: colour of the wall (sRGB)
  uint16_t line;                 // which front of the building, for the pieces put on it later
};
enum WallFlag : uint8_t { Blank = 1 };   // no windows: above a lower neighbour, or too short
struct Building { int64_t id; uint8_t levels, style, whoLevels, whoStyle; uint16_t height, walls; };  // who: 0 mapped, 1 inferred, 2 invented, 3 survey
struct Tree { int16_t x, y; uint8_t kind, turn, size, who; };   // kind: 0 linden, 1 plane, 2 street lamp (invented); from 200 on: where something moves (tools/citystream/motion_things.h), `size` is then a free value

struct Sign { int16_t x, y, z; uint16_t turn, up; uint8_t kind, value; uint32_t post; };   // z: foot of the post, cm; turn: where it looks, as for walls; up: middle of the plate above the foot. kind: citydrive::file::Sign, 0 the post itself, `up` high; post: number in section 13 of the city file

struct SkyHead { uint32_t magic, vertices, indices, pad; };
constexpr uint32_t kSkyMagic = 0x31594B53;   // "SKY1"
struct SkyVertex { int16_t x, y; uint16_t z; uint8_t turn, u, v, r, g, b; };  // x, y in 2 cm, z in cm; u, v: bays and storeys, 0 on roofs

struct PiecesHead { uint32_t magic, groups, pieces, pad; };
constexpr uint32_t kPiecesMagic = 0x31534350;   // "PCS1"
struct Group { uint8_t part, variant; uint16_t pad; uint32_t first, count; };   // one mesh of the kit: citygen::Part and its variant
struct Placed {                 // one piece of the kit, middle of its lower edge
  int16_t x, y; uint16_t z;     // centimetres
  uint16_t turn;                // as for walls
  uint16_t scaleU, scaleZ;      // 1/100
  uint8_t r, g, b, wear, surface, frame, shutter, room, lit, seed; uint16_t line;   // citygen::Look
};

static_assert(sizeof(PiecesHead) == 16 && sizeof(Group) == 12 && sizeof(Placed) == 24);
static_assert(sizeof(FileHead) == 32 && sizeof(Entry) == 32 && sizeof(TileHead) == 48 && sizeof(Vertex) == 8 && sizeof(Section) == 16);
static_assert(sizeof(Wall) == 24 && sizeof(Building) == 16 && sizeof(Tree) == 8 && sizeof(Sign) == 16 && sizeof(SkyHead) == 16 && sizeof(SkyVertex) == 12);

inline uint32_t checksum(const uint8_t* p, uint64_t n) {   // Adler-32
  uint32_t a = 1, b = 0;
  while (n) { uint64_t k = n < 5552 ? n : 5552; n -= k; while (k--) { a += *p++; b += a; } a %= 65521; b %= 65521; }
  return b << 16 | a;
}

}  // namespace citystream
