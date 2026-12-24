// What fills a street besides the traffic: cars left on and along the pavement, and people who walk, wait at stops and stand at shops.
// The places are worked out beforehand by tools/citystream/make_life.cpp (<city>.life) from the map, the houses and everything that stands
// on the pavements, so that nothing here blocks a lane, a crossing, a corner, a stop, a rail or another thing. All of it is invented.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "citydrive/City.h"
#include "citydrive/CityFile.h"

namespace citydrive {

struct Player;

struct LifeFile {
  struct Car { int32_t x, y; int16_t h; uint8_t how, side; };   // cm; h in 1/10000 rad; how: 0 on the road, 1 half on the pavement, 2 on it; side 1 right, 0 left of its edge
  struct Strip { uint32_t first; uint16_t points; uint8_t busy, cls; int32_t link[2]; };   // a pavement to walk along; busy: people on it at noon on a weekday, in tenths; link: other strip * 2 + its end, or -1
  struct Point { int32_t x, y; };                               // cm
  struct Spot { int32_t x, y; int16_t h; uint8_t kind, many; }; // somewhere to stand; kind: 0 shop, 1 stop; many: how likely, 0..255
  std::vector<uint32_t> carsOf;   // per edge of the city, plus one: its first car
  std::vector<Car> cars;
  std::vector<Strip> strips;
  std::vector<Point> points;
  std::vector<uint8_t> room;      // per point: free to either side, cm / 2
  std::vector<Spot> spots;

  bool read(std::string_view text, file::Unpack unpack, const City& city, std::string& error);
  std::string pack(const City& city) const;   // the raw form, before zlib
  static uint32_t mark(const City& city);     // which road net it was made for
};

struct Passer { int id = 0; double x = 0, y = 0, h = 0, speed = 0, colour = 0; bool walking = false; };

// The people who have nothing to do with the traffic. They only look at the learner's car, and never change anything in the simulation.
class Crowd {
 public:
  Crowd(const LifeFile& life, double density);
  void step(double dt, const Player& P);
  const std::vector<Passer>& people() const { return people_; }
  bool touches(double x, double y, double r) const;

 private:
  struct Mind { int strip = -1, dir = 1; double s = 0, pace = 1.2, side = 0, rest = 0; int home = 0; };
  void look(const Player& P);
  void add(double x, double y, double h, const Mind& m, uint32_t dice);
  double length(int strip) const;
  Pose on(int strip, double s, double side) const;
  const LifeFile& life_;
  double density_;
  std::size_t most_;
  CellGrid<int> stripsAt_, spotsAt_;
  std::vector<char> here_;        // strips, then spots, that have got their people
  std::vector<int> now_;
  std::vector<Passer> people_;
  std::vector<Mind> minds_;
  Vec2 at_{1e9, 1e9};
  int next_ = 1 << 24;            // far from the numbers of the simulation
};

}  // namespace citydrive
