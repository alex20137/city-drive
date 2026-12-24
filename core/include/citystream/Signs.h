// What a road sign looks like: its shape, its size and its picture in the atlas (tools/assets/signs.cpp draws the pictures in this order).
// The kinds are citydrive::file::Sign. Sizes are the usual ones for streets in towns in Romania (SR 1848) and Italy (Reg. C.d.S.): discs 60 cm, triangles 90 cm.
#pragma once
#include <cstdint>

namespace citystream {

enum class Shape : uint8_t { Post, Disc, Up, Down, Octagon, Square, Diamond, Count };
struct SignLook { Shape shape; uint8_t cell; float wide, high; };   // metres; cell 255: there is no such sign

constexpr uint8_t limitCell(uint8_t kmh) {
  constexpr uint8_t all[] = {5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130};
  for (uint8_t i = 0; i < 16; ++i) if (all[i] == kmh) return static_cast<uint8_t>(8 + i);
  return 255;
}

constexpr SignLook signLook(uint8_t kind, uint8_t value, bool italy) {
  switch (kind) {
    case 1: return {Shape::Down, 1, .9f, .78f};
    case 2: return {Shape::Octagon, 2, .7f, .7f};
    case 3: return italy ? SignLook{Shape::Up, 4, .9f, .78f} : SignLook{Shape::Diamond, 3, .8f, .8f};   // Italy: II.43 before a junction
    case 4: return {Shape::Disc, 5, .6f, .6f};
    case 5: return {Shape::Disc, 6, .6f, .6f};
    case 6: return {Shape::Square, 7, .6f, .6f};
    case 7: return {Shape::Disc, limitCell(value), .6f, .6f};
    case 8: return {Shape::Square, 24, .6f, .8f};
    case 9: return {Shape::Square, 25, .6f, .8f};
    case 10: return {Shape::Square, 26, .8f, .6f};
    case 11: return {Shape::Square, 27, .8f, .6f};
    case 12: return {Shape::Square, 28, .6f, .6f};
    case 13: case 14: case 15: case 16: case 17: case 18: case 19: case 20: case 21: return {Shape::Disc, static_cast<uint8_t>(16 + kind), .6f, .6f};   // 29 .. 37
    case 22: case 23: case 24: return {Shape::Square, static_cast<uint8_t>((italy ? 19 : 16) + kind), .6f, .3f};   // 38 .. 43
    case 25: return {Shape::Square, 44, .6f, .6f};
    default: return {Shape::Square, 255, 0, 0};
  }
}

}  // namespace citystream
