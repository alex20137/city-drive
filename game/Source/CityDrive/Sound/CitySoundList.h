// Every sound of the game: the one list that the generator (make/synth.cpp) and the mixer share, so names cannot drift apart.
// X(id, loops, channels, loudness of the file in LUFS: whole file for loops, loudest 400 ms for single sounds)
#pragma once
#define CITY_SOUNDS(X) \
  /* own car, heard from inside */ \
  X(eng_0800_off, 1, 1, -24) X(eng_1300_off, 1, 1, -24) X(eng_2000_off, 1, 1, -24) X(eng_3000_off, 1, 1, -24) X(eng_4200_off, 1, 1, -24) X(eng_5600_off, 1, 1, -24) \
  X(eng_0800_on, 1, 1, -24) X(eng_1300_on, 1, 1, -24) X(eng_2000_on, 1, 1, -24) X(eng_3000_on, 1, 1, -24) X(eng_4200_on, 1, 1, -24) X(eng_5600_on, 1, 1, -24) \
  X(starter, 0, 1, -24) X(stall, 0, 1, -24) \
  X(tyre_slow, 1, 2, -24) X(tyre_fast, 1, 2, -24) X(tyre_wet, 1, 2, -24) X(tyre_sett, 1, 1, -24) X(tyre_rough, 1, 1, -24) X(tyre_rails, 1, 1, -24) \
  X(rail_thump, 0, 1, -26) X(kerb_hit, 0, 1, -25) X(bump, 0, 1, -25) X(skid, 1, 1, -24) \
  X(wind, 1, 2, -24) X(rain_roof, 1, 2, -24) X(rain_glass, 1, 2, -25) X(rain_street, 1, 2, -24) \
  X(wiper_out, 0, 1, -24) X(wiper_back, 0, 1, -24) X(ind_tick, 0, 1, -32) X(ind_tock, 0, 1, -32) \
  X(handbrake_on, 0, 1, -26) X(handbrake_off, 0, 1, -27) X(gear, 0, 1, -28) X(door_open, 0, 1, -27) X(door_shut, 0, 1, -25) \
  /* horns */ \
  X(horn_own, 1, 1, -24) X(horn_small_short, 0, 1, -24) X(horn_dual_double, 0, 1, -24) X(horn_dual_long, 0, 1, -24) X(horn_van, 0, 1, -24) X(horn_scooter, 0, 1, -24) \
  X(horn_far_1, 0, 2, -24) X(horn_far_2, 0, 2, -24) X(horn_far_3, 0, 2, -24) \
  /* others, heard in the street */ \
  X(car_tyre, 1, 1, -24) X(car_engine, 1, 1, -24) X(bus_idle, 1, 1, -24) X(bus_drive, 1, 1, -24) X(bus_air, 0, 1, -24) X(scooter, 1, 1, -24) \
  X(tram_roll, 1, 1, -24) X(tram_motor, 1, 1, -24) X(tram_curve, 1, 1, -24) X(tram_bell, 0, 1, -24) X(tram_bell_2, 0, 1, -24) X(siren, 1, 1, -24) \
  /* the city */ \
  X(city_day, 1, 2, -24) X(city_night, 1, 2, -24) X(people, 1, 2, -24) \
  X(sparrow_1, 0, 1, -24) X(sparrow_2, 0, 1, -24) X(sparrow_3, 0, 1, -24) X(blackbird_1, 0, 1, -24) X(blackbird_2, 0, 1, -24) X(pigeon, 0, 1, -24) \
  X(cross_wait, 1, 1, -28) X(cross_go, 1, 1, -24)

namespace citysound {
enum class Id : unsigned char {
#define X(id, loop, ch, lufs) id,
  CITY_SOUNDS(X)
#undef X
  Count
};
constexpr int kSounds = static_cast<int>(Id::Count);
struct Info { const char* name; bool loop; int channels; float lufs; };
inline const Info& info(Id i) {
  static const Info all[] = {
#define X(id, loop, ch, lufs) {#id, loop != 0, ch, lufs},
      CITY_SOUNDS(X)
#undef X
  };
  return all[static_cast<int>(i)];
}
// The revs each engine loop was made at (whole engine cycles must fit the loop, so they are a little off the round numbers).
constexpr int kLayers = 6;
constexpr double kLayerSamples = 131072;
constexpr double layerRpm(int i) {
  constexpr double want[kLayers] = {800, 1300, 2000, 3000, 4200, 5600};
  return static_cast<double>(static_cast<int>(want[i] / 120 * kLayerSamples / 48000 + 0.5)) * 120 * 48000 / kLayerSamples;
}
}  // namespace citysound
