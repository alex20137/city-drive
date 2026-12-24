// See Life.h.
#include "citydrive/Life.h"

#include <algorithm>
#include <cstring>

#include "citydrive/Sim.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

namespace {
constexpr double kStrip = 2.5;   // metres between the points of a strip
constexpr char kMagic[8] = {'C', 'T', 'L', '1', 0, 0, 0, 0};
struct Head { char magic[8]; uint32_t mark, raw, count[6]; };
template <class T> void put(std::string& s, const std::vector<T>& v) { s.append(reinterpret_cast<const char*>(v.data()), v.size() * sizeof(T)); }
template <class T> bool take(const std::string& s, std::size_t& at, std::vector<T>& v, uint32_t n) {
  if (n > (s.size() - at) / sizeof(T)) return false;
  v.resize(n);
  if (n) std::memcpy(v.data(), s.data() + at, n * sizeof(T));
  at += n * sizeof(T);
  return true;
}
uint32_t mix(uint32_t a, uint32_t b) { uint32_t h = a * 2654435761u ^ (b + 0x9E3779B9u) * 2246822519u; h ^= h >> 15; h *= 3266489917u; return h ^ h >> 13; }
}  // namespace

uint32_t LifeFile::mark(const City& city) {
  uint32_t m = static_cast<uint32_t>(city.edges().size());
  for (const Edge& e : city.edges()) m = mix(m, static_cast<uint32_t>(static_cast<int64_t>(dm::floor(e.len * 10 + e.width * 1000 + e.pts[0].x * 7))));
  return m;
}

std::string LifeFile::pack(const City& city) const {   // head, then the arrays as they are; whoever writes the file packs them
  Head h = {};
  std::memcpy(h.magic, kMagic, 8);
  h.mark = mark(city);
  std::string body;
  put(body, carsOf); put(body, cars); put(body, strips); put(body, points); put(body, room); put(body, spots);
  h.raw = static_cast<uint32_t>(body.size());
  const std::size_t n[] = {carsOf.size(), cars.size(), strips.size(), points.size(), room.size(), spots.size()};
  for (int i = 0; i < 6; ++i) h.count[i] = static_cast<uint32_t>(n[i]);
  return std::string(reinterpret_cast<const char*>(&h), sizeof h) + body;
}

bool LifeFile::read(std::string_view text, file::Unpack unpack, const City& city, std::string& error) {
  *this = LifeFile();
  Head h;
  error = "life file: damaged";
  if (text.size() < sizeof h) return false;
  std::memcpy(&h, text.data(), sizeof h);
  if (std::memcmp(h.magic, kMagic, 8) != 0 || h.raw > (256u << 20)) return false;
  if (h.mark != mark(city)) { error = "life file: made for another state of the map; run make_life again"; return false; }
  std::string body(h.raw, 0);
  if (!unpack(reinterpret_cast<const uint8_t*>(text.data()) + sizeof h, text.size() - sizeof h, reinterpret_cast<uint8_t*>(body.data()), body.size())) return false;
  std::size_t at = 0;
  bool ok = take(body, at, carsOf, h.count[0]) && take(body, at, cars, h.count[1]) && take(body, at, strips, h.count[2]) && take(body, at, points, h.count[3]) &&
            take(body, at, room, h.count[4]) && take(body, at, spots, h.count[5]) && at == body.size() && carsOf.size() == city.edges().size() + 1 && room.size() == points.size() &&
            std::is_sorted(carsOf.begin(), carsOf.end()) && carsOf.back() == cars.size();
  for (const Strip& s : strips) {
    ok = ok && s.points > 1 && s.first <= points.size() && s.points <= points.size() - s.first;
    for (const int32_t l : s.link) ok = ok && l >= -1 && l < static_cast<int64_t>(strips.size()) * 2;
  }
  if (!ok) { *this = LifeFile(); return false; }
  error.clear();
  return true;
}

Crowd::Crowd(const LifeFile& life, double density) : life_(life), density_(density), most_(static_cast<std::size_t>(dm::clamp(150 * density, 0, 225))) {
  double x0 = 0, y0 = 0, x1 = 0, y1 = 0;
  for (const LifeFile::Point& p : life.points) { x0 = dm::mn(x0, p.x / 100.); x1 = dm::mx(x1, p.x / 100.); y0 = dm::mn(y0, p.y / 100.); y1 = dm::mx(y1, p.y / 100.); }
  stripsAt_.reset(64, x0, y0, x1, y1);
  spotsAt_.reset(64, x0, y0, x1, y1);
  for (std::size_t i = 0; i < life.strips.size(); ++i) {
    const LifeFile::Point& p = life.points[life.strips[i].first + life.strips[i].points / 2u];
    if (auto* c = stripsAt_.find(stripsAt_.index(p.x / 100.), stripsAt_.index(p.y / 100.))) c->push_back(static_cast<int>(i));
  }
  for (std::size_t i = 0; i < life.spots.size(); ++i)
    if (auto* c = spotsAt_.find(spotsAt_.index(life.spots[i].x / 100.), spotsAt_.index(life.spots[i].y / 100.))) c->push_back(static_cast<int>(i));
  here_.assign(life.strips.size() + life.spots.size(), 0);
}

double Crowd::length(int strip) const { return (life_.strips[static_cast<std::size_t>(strip)].points - 1) * kStrip; }

// The points lie about 2.5 m apart, so s is only nearly in metres; side is a share of the room, -1 .. 1.
Pose Crowd::on(int strip, double s, double side) const {
  const LifeFile::Strip& S = life_.strips[static_cast<std::size_t>(strip)];
  const double k = dm::clamp(s / kStrip, 0, S.points - 1.0001), f = k - dm::floor(k);
  const std::size_t i = S.first + static_cast<std::size_t>(dm::floor(k));
  const LifeFile::Point &a = life_.points[i], &b = life_.points[i + 1];
  const double dx = (b.x - a.x) / 100., dy = (b.y - a.y) / 100., l = dm::mx(0.01, dm::hypot(dx, dy)), r = (life_.room[i] + (life_.room[i + 1] - life_.room[i]) * f) / 50. * side;
  return {a.x / 100. + dx * f + dy / l * r, a.y / 100. + dy * f - dx / l * r, dm::atan2(dy, dx)};
}

void Crowd::add(double x, double y, double h, const Mind& m, uint32_t dice) {
  Passer p;
  p.id = next_++;
  p.x = x; p.y = y; p.h = h;
  p.colour = (dice % 9973) / 9973.;
  p.walking = m.strip >= 0;
  p.speed = p.walking ? m.pace : 0;
  people_.push_back(p);
  minds_.push_back(m);
}

void Crowd::look(const Player& P) {
  constexpr double reach = 185;
  at_ = {P.x, P.y};
  for (std::size_t i = 0; i < people_.size();) {   // who is left behind
    if (dm::hypot(people_[i].x - P.x, people_[i].y - P.y) > reach + 35) { people_[i] = people_.back(); minds_[i] = minds_.back(); people_.pop_back(); minds_.pop_back(); } else ++i;
  }
  const int nStrips = static_cast<int>(life_.strips.size());
  const auto far = [&](int k) {
    if (k >= nStrips) { const LifeFile::Spot& s = life_.spots[static_cast<std::size_t>(k - nStrips)]; return dm::hypot(s.x / 100. - P.x, s.y / 100. - P.y); }
    const LifeFile::Strip& s = life_.strips[static_cast<std::size_t>(k)];
    const LifeFile::Point& p = life_.points[s.first + s.points / 2u];
    return dm::hypot(p.x / 100. - P.x, p.y / 100. - P.y);
  };
  now_.erase(std::remove_if(now_.begin(), now_.end(), [&](int k) { if (far(k) < reach + 40) return false; here_[static_cast<std::size_t>(k)] = 0; return true; }), now_.end());
  std::vector<std::pair<double, int>> fresh;
  const auto gather = [&](const CellGrid<int>& g, int from) {
    for (int i = g.index(P.x - reach); i <= g.index(P.x + reach); ++i)
      for (int j = g.index(P.y - reach); j <= g.index(P.y + reach); ++j)
        if (const auto* c = g.find(i, j))
          for (const int k : *c)
            if (const double d = far(k + from); !here_[static_cast<std::size_t>(k + from)] && d < reach) fresh.push_back({d, k + from});
  };
  gather(stripsAt_, 0);
  gather(spotsAt_, nStrips);
  std::sort(fresh.begin(), fresh.end());
  for (const auto& [d, k] : fresh) {
    if (people_.size() >= most_) break;
    here_[static_cast<std::size_t>(k)] = 1;
    now_.push_back(k);
    const uint32_t seed = mix(static_cast<uint32_t>(k), 77);
    if (k >= nStrips) {
      const LifeFile::Spot& s = life_.spots[static_cast<std::size_t>(k - nStrips)];
      if (seed % 256 >= s.many * dm::mn(1, density_)) continue;
      Mind m;
      m.home = k;
      add(s.x / 100., s.y / 100., s.h / 10000., m, mix(seed, 5));
      continue;
    }
    const double want = life_.strips[static_cast<std::size_t>(k)].busy / 10. * density_;
    const int n = static_cast<int>(dm::floor(want + (seed % 1000) / 1000.));
    for (int i = 0; i < n; ++i) {
      const uint32_t r = mix(seed, static_cast<uint32_t>(i) + 100), q = mix(r, 9);
      Mind m;
      m.strip = k; m.home = k;
      m.dir = r & 1 ? 1 : -1;
      m.s = (r >> 4) % 1000 / 1000. * length(k);
      m.pace = 1.05 + (q % 100) / 180.;
      m.side = m.dir * (0.25 + (q >> 8) % 100 / 170.);
      if (i && (q >> 16) % 100 < 34 && !minds_.empty() && minds_.back().strip == k) {   // two who walk together
        const Mind& w = minds_.back();
        m.dir = w.dir; m.pace = w.pace; m.s = w.s; m.side = w.side > 0.4 ? w.side - 0.75 : w.side < -0.4 ? w.side + 0.75 : -w.side;
      }
      const Pose p = on(k, m.s, m.side);
      add(p.x, p.y, m.dir > 0 ? p.h : dm::wrap(p.h + dm::kPi), m, mix(q, 3));
    }
  }
}

void Crowd::step(double dt, const Player& P) {
  if (most_ == 0) return;
  if (dm::hypot(P.x - at_.x, P.y - at_.y) > 24) look(P);
  const double pc = dm::cos(P.h), ps = dm::sin(P.h);
  for (std::size_t i = 0; i < people_.size(); ++i) {
    Mind& m = minds_[i];
    if (m.strip < 0) continue;
    Passer& q = people_[i];
    const double dx = q.x - P.x, dy = q.y - P.y;
    if (dm::abs(dx) < 6 && dm::abs(dy) < 6) {   // the learner's car on the pavement: stand still, and turn back when it stays there
      const double f = dx * pc + dy * ps, l = dx * ps - dy * pc;
      if (dm::abs(f) < P.length / 2 + 0.9 + dm::abs(P.v) * 0.8 && dm::abs(l) < P.width / 2 + 0.6) {
        q.walking = false; q.speed = 0;
        if ((m.rest += dt) > 3) { m.rest = 0; m.dir = -m.dir; m.side = -m.side; m.s += m.dir * 1.0; }
        continue;
      }
    }
    m.s += m.dir * m.pace * dt;
    if (m.s < 0 || m.s > length(m.strip)) {
      const int32_t to = life_.strips[static_cast<std::size_t>(m.strip)].link[m.s < 0 ? 0 : 1];
      if (to >= 0) { m.strip = to / 2; const bool end = to & 1; m.s = end ? length(m.strip) : 0; const int d = end ? -1 : 1; m.side = dm::abs(m.side) * d; m.dir = d; }
      else { m.dir = -m.dir; m.side = -m.side; m.s = dm::clamp(m.s, 0, length(m.strip)); }
    }
    // The feet follow the line with a little delay, so nobody jumps from one strip to the next or snaps round a corner.
    const Pose p = on(m.strip, m.s + m.dir * 1.2, m.side);
    const double ex = p.x - q.x, ey = p.y - q.y, d = dm::hypot(ex, ey);
    if (d < 0.3) { q.walking = true; q.speed = m.pace; continue; }
    const double e = dm::wrap(dm::atan2(ey, ex) - q.h);
    q.h = dm::wrap(q.h + dm::clamp(e, -2.6 * dt, 2.6 * dt));
    q.speed = dm::mn(m.pace * 1.5, m.pace * (d > 2.4 ? 1.4 : d < 0.9 ? 0.7 : 1)) * dm::mx(0, dm::cos(e));
    q.x += dm::cos(q.h) * q.speed * dt;
    q.y += dm::sin(q.h) * q.speed * dt;
    q.walking = q.speed > 0.1;
    if (d > 4) m.s -= m.dir * m.pace * dt;   // the line waits for whoever has further to go
  }
}

bool Crowd::touches(double x, double y, double r) const {
  return std::any_of(people_.begin(), people_.end(), [&](const Passer& q) { return dm::abs(q.x - x) < r && dm::abs(q.y - y) < r && dm::hypot(q.x - x, q.y - y) < r; });
}

}  // namespace citydrive
