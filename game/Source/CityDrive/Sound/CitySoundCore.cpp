#include "CitySoundCore.h"

#include <algorithm>

namespace citysound {
namespace {
double gainOf(double lufs, Id id) { return std::pow(10.0, (lufs - static_cast<double>(info(id).lufs)) / 20); }
double between(double v, double a, double b) { return std::clamp((v - a) / (b - a), 0.0, 1.0); }
double toDb(double g) { return 20 * std::log10(std::max(g, 1e-5)); }
// A small petrol car with five gears: metres per second for each 1000/min. Ratios 3.73 2.05 1.32 0.97 0.76, final drive 4.07, wheel radius 0.30 m:
// usual for a 1.2 litre hatchback, a guess for this one.
constexpr double kPerThousand[6] = {0, 2.07, 3.77, 5.85, 7.96, 10.16};
constexpr double kIdle = 800;
}  // namespace

// ---------------------------------------------------------------- mixer
Mixer::Mixer() { for (int i = 0; i < kAhead; ++i) need_[i] = avg_[i] = 1; }

void Mixer::setSound(Id id, std::vector<int16_t> samples, int channels) {
  Sound& s = sounds_[static_cast<int>(id)];
  s.channels = channels < 2 ? 1 : 2;
  s.frames = static_cast<uint32_t>(samples.size() / static_cast<std::size_t>(s.channels));
  if (s.frames < 8) { s = Sound(); return; }
  s.data = std::move(samples);
}

void Mixer::show(const std::vector<Voice>& voices, float master, float horns) {
  Frame& f = frames_[writing_];
  f.n = static_cast<int>(std::min<std::size_t>(voices.size(), kVoices));
  std::copy_n(voices.begin(), f.n, f.v);
  f.master = sliderGain(master); f.horns = sliderGain(horns);
  writing_ = middle_.exchange(writing_ + 4, std::memory_order_acq_rel) & 3;
}

bool Mixer::play(const Shot& s) {
  const unsigned h = head_.load(std::memory_order_relaxed);
  if (h - tail_.load(std::memory_order_acquire) >= kQueue) return false;
  queue_[h % kQueue] = s;
  head_.store(h + 1, std::memory_order_release);
  return true;
}

void Mixer::aim(Player& p, float lufs, float rate, float pan, float cut) {
  const double g = gainOf(lufs, p.id), a = (std::clamp(static_cast<double>(pan), -1.0, 1.0) + 1) * 0.785398163;
  p.lTo = static_cast<float>(g * std::cos(a) * 1.41421356); p.rTo = static_cast<float>(g * std::sin(a) * 1.41421356);
  p.rateTo = std::clamp(rate, 0.25f, 3.f);
  p.aTo = cut >= 19000 ? 1.f : static_cast<float>(1 - std::exp(-6.2831853 * std::max(cut, 40.f) / kRate));
}

void Mixer::run(Player& p, float* world, float* horn, int n) {
  const Sound& s = sounds_[static_cast<int>(p.id)];
  int i0 = 0;
  if (p.delay > 0) { i0 = std::min(n, p.delay); p.delay -= i0; if (i0 == n) return; }
  if (p.once && p.pos == 0) { p.l = p.lTo; p.r = p.rTo; p.rate = p.rateTo; p.a = p.aTo; }  // its own attack is in the file
  const float k = p.leaving ? 0.022f : 0.033f;  // each 1.3 ms: 60 ms and 40 ms to get there
  const float lT = p.leaving ? 0 : p.lTo, rT = p.leaving ? 0 : p.rTo;
  const float l1 = p.l + (lT - p.l) * k, r1 = p.r + (rT - p.r) * k, a1 = p.a + (p.aTo - p.a) * k, q1 = p.rate + (p.rateTo - p.rate) * k * 2;
  const float d = 1.f / static_cast<float>(n);
  float* out = p.bus == Bus::Horn ? horn : world;
  const int16_t* x = s.data.data();
  const uint32_t N = s.frames;
  const auto at = [&](int64_t j, int c) -> float {
    if (p.once) { if (j < 0 || j >= N) return 0; } else { j %= N; if (j < 0) j += N; }
    return static_cast<float>(x[j * s.channels + c]) * (1.f / 32768);
  };
  for (int i = i0; i < n; ++i) {
    const float u = static_cast<float>(i) * d, L = p.l + (l1 - p.l) * u, R = p.r + (r1 - p.r) * u, a = p.a + (a1 - p.a) * u;
    const int64_t j = static_cast<int64_t>(p.pos);
    const float f = static_cast<float>(p.pos - static_cast<double>(j));
    float v[2] = {0, 0};
    for (int c = 0; c < s.channels; ++c) {
      const float m = at(j - 1, c), z = at(j, c), o = at(j + 1, c), w = at(j + 2, c);
      const float y = z + 0.5f * f * (o - m + f * (2 * m - 5 * z + 4 * o - w + f * (3 * (z - o) + w - m)));  // cubic through four samples
      float& s1 = p.y[c * 2]; float& s2 = p.y[c * 2 + 1];
      s1 += a * (y - s1); s2 += a * (s1 - s2);
      v[c] = s2;
    }
    if (s.channels == 1) v[1] = v[0];
    out[i * 2] += v[0] * L * 0.70710678f; out[i * 2 + 1] += v[1] * R * 0.70710678f;  // a mono sound in the middle goes to both sides at -3 dB each, so its loudness stays
    if (s.channels == 2) { out[i * 2] += v[0] * L * 0.29289322f; out[i * 2 + 1] += v[1] * R * 0.29289322f; }
    p.pos += p.rate + (q1 - p.rate) * u;
    if (p.once ? p.pos >= N : p.pos >= N) { if (p.once) { p.on = false; return; } p.pos -= N; }
  }
  p.l = l1; p.r = r1; p.a = a1; p.rate = q1;
  if (p.leaving && p.l < 1e-5f && p.r < 1e-5f) p.on = false;
}

void Mixer::block(float* out, int n) {
  if (middle_.load(std::memory_order_acquire) & 4) {
    reading_ = middle_.exchange(reading_, std::memory_order_acq_rel) & 3;
    const Frame& f = frames_[reading_];
    for (Player& p : loops_) if (p.on) {
      bool wanted = false;
      for (int i = 0; i < f.n && !wanted; ++i) wanted = f.v[i].key == p.key && f.v[i].id == p.id;
      p.leaving = !wanted;
    }
    for (int i = 0; i < f.n; ++i) {
      const Voice& v = f.v[i];
      if (v.id >= Id::Count || !has(v.id)) continue;
      Player* mine = nullptr; Player* free = nullptr;
      for (Player& p : loops_) { if (p.on && p.key == v.key && p.id == v.id) { mine = &p; break; } if (!p.on && !free) free = &p; }
      if (!mine) {
        if (!free) continue;
        mine = free; *mine = Player(); mine->on = true; mine->key = v.key; mine->id = v.id; mine->bus = v.bus;
        mine->pos = (v.key * 2654435761u) % sounds_[static_cast<int>(v.id)].frames;  // two cars of a kind do not run in step
        aim(*mine, v.lufs, v.rate, v.pan, v.cut);
        mine->rate = mine->rateTo; mine->a = mine->aTo;
      } else aim(*mine, v.lufs, v.rate, v.pan, v.cut);
    }
  }
  for (unsigned t = tail_.load(std::memory_order_relaxed); t != head_.load(std::memory_order_acquire); ) {
    const Shot q = queue_[t % kQueue];
    tail_.store(++t, std::memory_order_release);
    if (q.id >= Id::Count || !has(q.id)) continue;
    for (Player& p : shots_) if (!p.on) { p = Player(); p.on = p.once = true; p.id = q.id; p.bus = q.bus; p.delay = q.delay; aim(p, q.lufs, q.rate, q.pan, q.cut); break; }  // all busy: this one is left out
  }
  float world[kBlock * 2] = {}, horn[kBlock * 2] = {};
  int count = 0;
  for (Player& p : loops_) if (p.on) { run(p, world, horn, n); ++count; }
  for (Player& p : shots_) if (p.on) { run(p, world, horn, n); ++count; }
  active_.store(count, std::memory_order_relaxed);
  const Frame& f = frames_[reading_];
  const float m1 = master_ + (f.master - master_) * 0.004f, h1 = horns_ + (f.horns - horns_) * 0.02f;  // the master level moves slowly, about a third of a second: also the way in from silence
  for (int i = 0; i < n; ++i) {
    const float u = static_cast<float>(i) / static_cast<float>(n), H = horns_ + (h1 - horns_) * u, M = master_ + (m1 - master_) * u;
    const float l = world[i * 2] + horn[i * 2] * H, r = world[i * 2 + 1] + horn[i * 2 + 1] * H, top = std::max(std::fabs(l), std::fabs(r));
    // Limiter: the lowest gain needed within the next 128 samples, let go slowly, and averaged over the same 128. The sound waits that long, so it is never late.
    need_[at_] = top > kCeiling ? kCeiling / top : 1;
    float low = 1; for (float g : need_) low = std::min(low, g);
    held_ = low < held_ ? low : held_ + (low - held_) * 0.00015f;  // 140 ms to let go
    sum_ += held_ - avg_[at_]; avg_[at_] = held_;
    const int was = (at_ + 1) % kAhead;
    line_[at_][0] = l; line_[at_][1] = r;
    const float g = static_cast<float>(sum_ / kAhead) * M;
    out[i * 2] = line_[was][0] * g; out[i * 2 + 1] = line_[was][1] * g;
    at_ = was;
  }
  master_ = m1; horns_ = h1;
}

void Mixer::render(float* out, int frames) {
  while (frames > 0) {
    if (have_ == 0) { block(spare_, kBlock); have_ = kBlock; }
    const int n = std::min(frames, have_);
    std::copy_n(spare_ + (kBlock - have_) * 2, n * 2, out);
    out += n * 2; frames -= n; have_ -= n;
  }
}

// ---------------------------------------------------------------- director
void Director::loop(uint32_t key, Id id, double lufs, double rate, double pan, double cut, Bus bus) {
  if (lufs < -72) return;
  out_.push_back({key, id, bus, static_cast<float>(lufs), static_cast<float>(rate), static_cast<float>(pan), static_cast<float>(cut)});
}
void Director::shot(Mixer& m, Id id, double lufs, double rate, double pan, double cut, double delay, Bus bus) {
  if (lufs < -66) return;
  m.play({id, bus, static_cast<float>(lufs), static_cast<float>(rate), static_cast<float>(pan), static_cast<float>(cut), static_cast<int>(delay * kRate)});
}

Director::Place Director::place(const State& s, double x, double y) const {
  const double dx = x - s.x, dy = y - s.y, d = std::max(3.0, std::sqrt(dx * dx + dy * dy)), right = dx * std::sin(s.h) - dy * std::cos(s.h);
  Place p;
  p.d = d;
  p.pan = 0.75 * right / d;
  // 6 dB for each doubling from 4 m on, gone at 90 m; shut windows take the top away and 7 dB more
  p.loss = static_cast<float>(-20 * std::log10(d / 4) + toDb(1 - between(d, 55, 90)) - 7 * (1 - s.window));
  p.cut = static_cast<float>((1700 + 9000 * s.window) / (1 + d / 90));
  return p;
}

void Director::powertrain(const State& s, double dt, Mixer& m) {
  sinceShift_ += dt;
  const double v = std::fabs(s.v), pedal = s.load >= 0 ? s.load : s.brake > 0.03 ? 0 : s.throttle;
  if (s.engine && !engineWas_) { shot(m, Id::starter, -31); startFor_ = 1.15; rpm_ = kIdle * 1.3; }
  if (!s.engine && engineWas_) startFor_ = 0;
  engineWas_ = s.engine;
  startFor_ = std::max(0.0, startFor_ - dt);
  on_ += ((s.engine && startFor_ <= 0 ? 1 : 0) - on_) * std::min(1.0, dt / 0.12);
  int want = s.gear;
  double rpm = s.rpm;
  if (s.rpm < 0) {  // no gearbox in the game yet: change gear as a calm driver would
    int g = std::max(1, std::abs(gear_));
    const double now = v / kPerThousand[g] * 1000;
    if (shiftFor_ <= 0 && sinceShift_ > 0.9) {
      if (now > 2350 + 2300 * pedal && g < 5) ++g;
      else if (g > 1 && now < 1250 + 900 * pedal) --g;
    }
    want = s.reverse ? -1 : g;
    const double geared = v / kPerThousand[std::max(1, std::abs(want))] * 1000;
    rpm = std::max(geared, kIdle + (std::abs(want) == 1 ? 1100 * pedal : 0));  // the clutch slips when setting off
    if (shiftFor_ > 0) rpm = std::max(kIdle, geared * 0.94);
  }
  if (want != gear_) { if (!first_) { if (v > 0.5 || want < 0 || gear_ < 0) shot(m, Id::gear, -41, 0.96 + 0.08 * u()); shiftFor_ = 0.32; } gear_ = want; sinceShift_ = 0; }
  shiftFor_ = std::max(0.0, shiftFor_ - dt);
  const double top = 4200 * dt;  // the flywheel does not jump
  rpm_ += s.rpm < 0 ? std::clamp((rpm - rpm_) * std::min(1.0, dt / 0.09), -top, top) : rpm - rpm_;
  load_ += ((shiftFor_ > 0 ? 0 : pedal) - load_) * std::min(1.0, dt / 0.08);
  if (on_ < 0.003) return;
  const double r = std::clamp(rpm_, 400.0, 6800.0), L = std::clamp(load_, 0.0, 1.0);
  int i = 0;
  while (i < kLayers - 2 && r > layerRpm(i + 1)) ++i;
  const double w = between(std::log(r), std::log(layerRpm(i)), std::log(layerRpm(i + 1)));
  const double level = -38.5 + 11 * between(r, 800, 5600) + 5.5 * L + toDb(on_);
  for (int k = 0; k < 2; ++k)
    for (int q = 0; q < 2; ++q) {
      const double share = (k ? w : 1 - w) * (q ? L : 1 - L);
      if (share > 0.0005) loop(static_cast<uint32_t>(1 + (i + k) + q * 8), static_cast<Id>(static_cast<int>(Id::eng_0800_off) + i + k + q * kLayers), level + 10 * std::log10(share), r / layerRpm(i + k));
    }
}

void Director::traffic(const State& s, double dt, Mixer& m) {
  street_.clear();
  ++tick_;
  std::swap(out_, street_);  // the street is collected on its own, then only the loudest go in
  const double ec = std::cos(s.h), es = std::sin(s.h);
  for (const Other& o : s.others) {
    const double dx = o.x - s.x, dy = o.y - s.y, d2 = dx * dx + dy * dy;
    if (d2 > 90 * 90) continue;
    Seen& was = seen_[o.id];
    if (was.tick == 0) was.v = o.v;
    was.tick = tick_;
    const Place p = place(s, o.x, o.y);
    const double d = std::max(1.0, std::sqrt(d2)), v = std::fabs(o.v);
    const double nearing = (s.v * ec - o.v * std::cos(o.h)) * dx / d + (s.v * es - o.v * std::sin(o.h)) * dy / d;  // m/s, positive when they come together
    const double doppler = std::clamp(343 / (343 - std::clamp(nearing, -30.0, 30.0)), 0.92, 1.09);
    const double speedDb = 32 * std::log10(std::max(v, 0.3) / 13.9);  // rolling noise: about 30 to 35 times the logarithm of the speed
    const uint32_t key = 1000u + static_cast<uint32_t>(o.id) * 4u;
    const double push = std::clamp(o.accel / 2, 0.0, 1.0);
    const auto put = [&](uint32_t part, Id id, double lufs, double rate) { loop(key + part, id, lufs + p.loss, rate * doppler, p.pan, p.cut); };
    switch (o.body) {
      case Body::Car: case Body::Van: case Body::Siren: {
        const double big = o.body == Body::Van ? 2 : 0, revs = 0.5 + std::fmod(v, 7.5) / 7.5 * 0.55 + 0.15 * push;
        put(0, Id::car_tyre, -23 + big + speedDb, 0.88 + 0.2 * between(v, 3, 20));
        put(1, Id::car_engine, -35 + big + 7 * push + 4 * between(v, 0, 14), (v < 0.4 ? 0.45 : revs) * (0.93 + 0.14 * ((o.id * 37 % 100) / 100.0)));
        if (o.body == Body::Siren) loop(key + 2, Id::siren, -27 + p.loss, doppler, p.pan, p.cut);
        break; }
      case Body::Bus: {
        const double go = between(v, 0.5, 5);
        put(0, Id::bus_idle, -29 + toDb(std::sqrt(1 - go)), 1);
        put(1, Id::bus_drive, -26 + 4 * push + toDb(std::sqrt(go)), 0.75 + std::fmod(v, 5) / 5 * 0.4);
        put(2, Id::car_tyre, -21 + speedDb, 0.82);
        if (v < 0.15 && was.v >= 0.15 && t_ - was.airAt > 6) { was.airAt = t_; shot(m, Id::bus_air, -31 + p.loss, 1, p.pan, p.cut * 1.5, 0.5); }
        break; }
      case Body::Scooter: put(0, Id::scooter, -29 + 5 * push + 4 * between(v, 0, 12), v < 0.4 ? 0.38 : 0.6 + 0.55 * between(v, 0, 14)); break;
      case Body::Bike: break;
      case Body::Tram: {
        put(0, Id::tram_roll, -22 + 25 * std::log10(std::max(v, 0.3) / 8), 0.75 + 0.35 * between(v, 0, 14));
        put(1, Id::tram_motor, -31 + 4 * push + toDb(between(v, 0.2, 2)), std::max(0.3, v / 8));
        const double bend = std::clamp(std::fabs(o.turning) * 30, 0.0, 1.0);  // wheels sing in bends of less than about 100 m; here kept quiet
        if (bend > 0.3) put(2, Id::tram_curve, -39 + toDb(bend) + toDb(between(v, 0.5, 4)), 0.9 + 0.1 * between(v, 0, 10));
        const double c = std::cos(o.h), sn = std::sin(o.h), front = -(dx * c + dy * sn), side = std::fabs(-dx * sn + dy * c);
        const bool inWay = front > 0 && front < 35 && side < 2.6 && v > 1, off = was.v < 0.3 && v >= 0.3;
        if ((inWay && t_ - was.bellAt > 7) || (off && t_ - was.bellAt > 15)) { was.bellAt = t_; bell(s, o.x, o.y, m); }
        break; }
    }
    was.v = v;
  }
  if (tick_ % 600 == 0) std::erase_if(seen_, [this](const auto& e) { return e.second.tick + 600 < tick_; });
  std::swap(out_, street_);
  for (Voice& v : street_) if (shown_.count(v.key * 4 + static_cast<uint32_t>(v.id) % 4)) v.lufs += 3;  // whoever is heard already stays a little longer
  std::sort(street_.begin(), street_.end(), [](const Voice& a, const Voice& b) { return a.lufs > b.lufs || (a.lufs == b.lufs && a.key < b.key); });
  std::unordered_map<uint32_t, int> now;
  for (Voice& v : street_) {
    const uint32_t k = v.key * 4 + static_cast<uint32_t>(v.id) % 4;
    if (shown_.count(k)) v.lufs -= 3;
    if (now.size() >= 22 || v.lufs < -62) continue;
    now[k] = 1; out_.push_back(v);
  }
  shown_.swap(now);
  (void)dt;
}

void Director::city(const State& s, double dt, Mixer& m) {
  const double open = 6 * s.window;
  loop(60, s.night ? Id::city_night : Id::city_day, (s.night ? -49 : -40) + open, 1, 0, 1600 + 9000 * s.window);
  if (s.people > 0) loop(61, Id::people, std::min(-41.0, -51 + 9 * std::log10(static_cast<double>(s.people))) + open - (s.night ? 4 : 0), 1, 0, 1300 + 6000 * s.window);
  if (s.crossing) { const Place p = place(s, s.crossingX, s.crossingY); if (p.d < 30) loop(62, s.crossingGo ? Id::cross_go : Id::cross_wait, -37 + p.loss + toDb(1 - between(p.d, 20, 30)), 1, p.pan, p.cut * 1.6); }
  bird_ -= dt;
  if (bird_ <= 0) {  // by day, not in the rain
    const double r = u();
    if (!s.night && s.rain < 0.1 && std::fabs(s.v) < 12) shot(m, static_cast<Id>(static_cast<int>(Id::sparrow_1) + static_cast<int>(r * 5.999)), -49 + 5 * u() + open, 0.94 + 0.12 * u(), 1.4 * u() - 0.7, 3500 + 9000 * s.window);
    bird_ = 2.5 - 9 * std::log(1 - u() * 0.98);
  }
  far_ -= dt;
  if (far_ <= 0) {  // somebody honks a few streets away
    if (s.busy > 0.05) shot(m, static_cast<Id>(static_cast<int>(Id::horn_far_1) + static_cast<int>(u() * 2.999)), -40 + 5 * u(), 0.9 + 0.2 * u(), 1.4 * u() - 0.7, 1500 + 5000 * s.window, 0, Bus::Horn);
    far_ = 8 - (s.night ? 150 : 45) / std::max(0.2, s.busy) * 0.5 * std::log(1 - u() * 0.98);
  }
}

void Director::update(const State& s, double dt, Mixer& m) {
  if (s.paused) { m.show({}, 0, horns); return; }
  dt = std::clamp(dt, 0.0, 0.1);
  t_ += dt;
  out_.clear();
  const double v = std::fabs(s.v);
  powertrain(s, dt, m);

  // tyres. The peak of the noise hardly moves with speed, so there are two loops and little change of pitch; stones really do knock faster
  const double wet = std::min(1.0, s.rain * 1.4), roll = toDb(between(v, 0.1, 2.5)), fast = between(v, 7, 20);
  const bool off = s.offRoad > 0.35;
  if (v > 0.1) {
    const double base = -31 + 33 * std::log10(std::max(v, 1.0) / 13.9) + roll;
    if (s.surface == Surface::Sett && !off) {
      loop(20, Id::tyre_sett, -28 + 26 * std::log10(std::max(v, 1.0) / 8) + roll, std::clamp(v / 8, 0.35, 1.9));
      loop(21, Id::tyre_slow, base - 3, 0.95);
    } else {
      const double more = s.surface == Surface::Concrete ? 2 : 0;
      loop(21, Id::tyre_slow, base + more + 10 * std::log10(1.001 - fast), 0.85 + 0.25 * between(v, 0, 14));
      loop(22, Id::tyre_fast, base + more + 10 * std::log10(0.0001 + fast), 0.85 + 0.2 * between(v, 7, 30));
      if (off || s.surface == Surface::Unpaved) loop(23, Id::tyre_rough, -28 + 22 * std::log10(std::max(v, 1.0) / 8) + roll, std::clamp(0.5 + v / 14, 0.5, 1.4));
    }
    if (wet > 0) loop(24, Id::tyre_wet, -36 + 35 * std::log10(std::max(v, 1.0) / 13.9) + toDb(wet) + roll, 0.9 + 0.2 * between(v, 5, 25), 0, 5000);
    if (v > 5) loop(25, Id::wind, -45 + 55 * std::log10(v / 13.9) + 8 * s.window, 0.8 + 0.4 * between(v, 5, 35));
    if (s.slip > 0.05) loop(26, Id::skid, -38 + 9 * std::min(1.0, s.slip) + toDb(between(v, 0.5, 4)), 0.92 + 0.12 * s.slip);
  }
  // tram rails: a knock for each rail that a wheel crosses, front then back, and a soft singing along them
  if (s.rail) {
    const double half = s.railGauge / 2;
    if (railHad_ && std::fabs(s.railSide - railWas_) < 1.5 && v > 0.5)
      for (double r : {-half, half}) if ((railWas_ < r) != (s.railSide < r)) {
        const double lufs = std::min(-27.0, -34 + 8 * std::log10(1 + v)) - 5 * s.railAlong;
        shot(m, Id::rail_thump, lufs, 0.95 + 0.1 * u(), 0, 20000);
        shot(m, Id::rail_thump, lufs - 2, 0.90 + 0.1 * u(), 0, 20000, std::min(1.2, 2.5 / v));  // wheelbase 2.5 m
      }
    if (s.railAlong > 0.9 && std::fabs(s.railSide) < 1.7 && v > 1) loop(27, Id::tyre_rails, -36 + 22 * std::log10(v / 8), 0.8 + 0.3 * between(v, 0, 16));
  }
  railHad_ = s.rail; railWas_ = s.railSide;

  if (s.rain > 0.02) {
    const double r = toDb(s.rain);
    loop(30, Id::rain_roof, -31 + r); loop(31, Id::rain_glass, -37 + r + 3 * between(v, 5, 20)); loop(32, Id::rain_street, -42 + r + 9 * s.window, 1, 0, 2500 + 9000 * s.window);
  }
  if (s.wipers) {  // 45 double strokes a minute
    wiper_ -= dt;
    if (wiper_ <= 0) { shot(m, wiperBack_ ? Id::wiper_back : Id::wiper_out, -40, 0.98 + 0.04 * u(), wiperBack_ ? -0.15 : 0.15); wiper_ += wiperBack_ ? 0.63 : 0.70; wiperBack_ = !wiperBack_; if (wiper_ < 0) wiper_ = 0; }
  } else if (wiperBack_) { shot(m, Id::wiper_back, -40); wiperBack_ = false; wiper_ = 0; } else wiper_ = 0;

  if (!first_) {
    if (s.lampOn != lampWas_) shot(m, s.lampOn ? Id::ind_tick : Id::ind_tock, -41, 1, -0.1);
    if (s.handbrake != brakeWas_) shot(m, s.handbrake ? Id::handbrake_on : Id::handbrake_off, -36, 1, 0.15);
  }
  lampWas_ = s.lampOn; brakeWas_ = s.handbrake;
  if (s.horn) loop(40, Id::horn_own, -20, 1, 0, 3500, Bus::Horn);

  traffic(s, dt, m);
  city(s, dt, m);
  first_ = false;
  if (out_.size() > static_cast<std::size_t>(Mixer::kVoices)) out_.resize(Mixer::kVoices);
  m.show(out_, master, horns);
}

void Director::honk(const State& s, double x, double y, Body by, Mixer& m) {
  const Place p = place(s, x, y);
  const double r = u();
  const Id id = by == Body::Scooter ? Id::horn_scooter : by == Body::Van || by == Body::Bus ? Id::horn_van : r < 0.4 ? Id::horn_small_short : r < 0.8 ? Id::horn_dual_double : Id::horn_dual_long;
  shot(m, id, std::min(-18.0, -9.0 + p.loss), 0.95 + 0.1 * u(), p.pan, p.cut * 1.5, 0, Bus::Horn);
}
void Director::bell(const State& s, double x, double y, Mixer& m) { const Place p = place(s, x, y); shot(m, u() < 0.7 ? Id::tram_bell : Id::tram_bell_2, std::min(-26.0, -20.0 + p.loss), 1, p.pan, p.cut * 2); }
void Director::door(const State& s, double x, double y, Mixer& m) { const Place p = place(s, x, y); shot(m, Id::door_open, -27 + p.loss, 1, p.pan, p.cut); shot(m, Id::door_shut, -23 + p.loss, 0.95 + 0.1 * u(), p.pan, p.cut, 2.5 + 2 * u()); }
void Director::kerb(double speed, Mixer& m) { shot(m, Id::kerb_hit, -31 + 7 * between(std::fabs(speed), 0, 10), 0.95 + 0.1 * u()); }
void Director::bump(double speed, Mixer& m) { shot(m, Id::bump, -29 + 7 * between(std::fabs(speed), 0, 10), 0.95 + 0.1 * u()); }
void Director::stall(Mixer& m) { shot(m, Id::stall, -31); }

}  // namespace citysound
