// The sound of the game without any engine: Director (game thread) turns what happens into a list of voices, Mixer (audio thread)
// plays them. The offline test renders exactly what the player would hear.
//   Mixer m; for every sound: m.setSound(id, samples, frames, channels);
//   each frame: director.update(state, seconds, mixer);      audio thread: mixer.render(stereoFloats, frames);
#pragma once
#include <atomic>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <unordered_map>
#include <vector>

#include "CitySoundList.h"

namespace citysound {

constexpr int kRate = 48000;
enum class Bus : uint8_t { World, Horn };

// Loudness is given in LUFS before the master level: what one would measure if this voice played alone.
struct Voice { uint32_t key = 0; Id id = Id::Count; Bus bus = Bus::World; float lufs = -60, rate = 1, pan = 0, cut = 20000; };  // pan -1 left .. 1 right; cut: low-pass in Hz
struct Shot { Id id = Id::Count; Bus bus = Bus::World; float lufs = -60, rate = 1, pan = 0, cut = 20000; int delay = 0; };      // delay in samples

// Slider 0..1. Half is -12 dB, a fifth is -28 dB, 0 is silence.
inline float sliderGain(float v) { return v <= 0 ? 0.f : v >= 1 ? 1.f : v * v; }

class Mixer {
 public:
  static constexpr int kVoices = 48, kShots = 16, kQueue = 64, kBlock = 64, kAhead = 128;
  static constexpr float kCeiling = 0.5f;  // -6 dBFS before the master level: nothing gets past it
  Mixer();
  void setSound(Id id, std::vector<int16_t> samples, int channels);  // before the first render
  bool has(Id id) const { return !sounds_[static_cast<int>(id)].data.empty(); }
  // game thread
  void show(const std::vector<Voice>& voices, float master, float horns);
  bool play(const Shot& s);  // false: the queue is full, the sound is dropped
  // audio thread
  void render(float* stereo, int frames);
  int active() const { return active_.load(std::memory_order_relaxed); }

 private:
  struct Sound { std::vector<int16_t> data; int channels = 1; uint32_t frames = 0; };
  struct Frame { int n = 0; Voice v[kVoices]; float master = 0, horns = 0; };
  struct Player { bool on = false, once = false, leaving = false; uint32_t key = 0; Id id = Id::Count; Bus bus = Bus::World; double pos = 0; float rate = 1, rateTo = 1, l = 0, r = 0, lTo = 0, rTo = 0, a = 1, aTo = 1, y[4] = {}; int delay = 0; };
  void block(float* out, int n);
  void run(Player& p, float* world, float* horn, int n);
  static void aim(Player& p, float lufs, float rate, float pan, float cut);
  Sound sounds_[kSounds];
  Frame frames_[3];
  std::atomic<int> middle_{1};  // index of the frame that waits; +4 when it is new
  int writing_ = 0, reading_ = 2;
  Shot queue_[kQueue];
  std::atomic<unsigned> head_{0}, tail_{0};
  std::atomic<int> active_{0};
  Player loops_[kVoices + 16], shots_[kShots];
  float master_ = 0, horns_ = 0;
  float line_[kAhead][2] = {}, need_[kAhead], avg_[kAhead], held_ = 1;
  double sum_ = kAhead;
  int at_ = 0;
  float spare_[kBlock * 2] = {};
  int have_ = 0;
};

enum class Surface : uint8_t { Asphalt, Sett, Concrete, Unpaved };
enum class Body : uint8_t { Car, Van, Bus, Scooter, Bike, Tram, Siren };

struct Other { int id = 0; Body body = Body::Car; double x = 0, y = 0, h = 0, v = 0, accel = 0, turning = 0; };  // x east, y north in m; h anticlockwise from east; v m/s; turning: 1/m, bend of its path

// Everything the sound wants to know about this moment. Whatever the game does not know yet keeps its default.
struct State {
  bool paused = false, night = false;
  float rain = 0;              // 0..1
  float window = 0;            // 0 shut .. 1 open
  double x = 0, y = 0, h = 0;  // own car
  double v = 0, ax = 0, throttle = 0, brake = 0, yaw = 0;
  bool engine = true, reverse = false, handbrake = false, wipers = false, horn = false;
  double rpm = -1; int gear = 0;  // -1: worked out here from speed and throttle
  double load = -1;               // -1: the throttle
  double slip = 0;                // 0..1, tyres sliding (from the car physics, when there is some)
  bool lampOn = false;            // the indicator lamp is lit now
  Surface surface = Surface::Asphalt;
  double offRoad = 0;             // metres past the asphalt
  bool rail = false; double railSide = 0; double railAlong = 0;  // nearest track: metres from its middle to the car, and how parallel (0..1)
  double railGauge = 1.435;
  int people = 0;                 // within about 25 m
  bool crossing = false, crossingGo = false; double crossingX = 0, crossingY = 0;
  double busy = 0.5;              // 0..1, how much traffic the level has: how often a horn is heard somewhere
  std::vector<Other> others;
};

class Director {
 public:
  explicit Director(uint32_t seed = 1) : rng_(seed * 2654435761u + 1) {}
  float master = 0.5f;  // sliders 0..1; the game starts low
  float horns = 0.5f;
  void update(const State& s, double dt, Mixer& m);
  // single things that happened, by the place where they happened
  void honk(const State& s, double x, double y, Body by, Mixer& m);
  void bell(const State& s, double x, double y, Mixer& m);
  void door(const State& s, double x, double y, Mixer& m);
  void kerb(double speed, Mixer& m);
  void bump(double speed, Mixer& m);
  void stall(Mixer& m);
  double rpm() const { return rpm_; }
  int gear() const { return gear_; }
  const std::vector<Voice>& voices() const { return out_; }

 private:
  struct Place { double d, pan; float cut, loss; };
  Place place(const State& s, double x, double y) const;
  void loop(uint32_t key, Id id, double lufs, double rate = 1, double pan = 0, double cut = 20000, Bus bus = Bus::World);
  void shot(Mixer& m, Id id, double lufs, double rate = 1, double pan = 0, double cut = 20000, double delay = 0, Bus bus = Bus::World);
  void powertrain(const State& s, double dt, Mixer& m);
  void traffic(const State& s, double dt, Mixer& m);
  void city(const State& s, double dt, Mixer& m);
  double u() { rng_ ^= rng_ << 13; rng_ ^= rng_ >> 17; rng_ ^= rng_ << 5; return rng_ / 4294967296.0; }
  uint32_t rng_;
  std::vector<Voice> out_, street_;
  std::unordered_map<uint32_t, int> shown_;
  struct Seen { double v = 0, bellAt = -99, airAt = -99; uint64_t tick = 0; };
  std::unordered_map<int, Seen> seen_;
  uint64_t tick_ = 0;
  double t_ = 0, rpm_ = 0, load_ = 0, on_ = 0, shiftFor_ = 0, startFor_ = 0, wiper_ = 0, bird_ = 3, far_ = 20, sinceShift_ = 9;
  int gear_ = 1;
  bool first_ = true, engineWas_ = false, lampWas_ = false, brakeWas_ = false, wiperBack_ = false;
  double railWas_ = 0; bool railHad_ = false;
};

}  // namespace citysound
