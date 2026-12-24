// cityfile [folders with the data the Unreal game reads]
// The city file and what only whole cities have: written and read back, damaged files, lights, search by name, routes.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

#include "citydrive/CityFile.h"
#include "citydrive/Sim.h"

using namespace citydrive;

namespace {
int failures = 0;
void expect(bool ok, const char* what) { if (!ok) { ++failures; std::printf("FAILED: %s\n", what); } }

bool plain(const uint8_t* from, std::size_t n, uint8_t* to, std::size_t m) { if (n != m) return false; std::memcpy(to, from, n); return true; }  // stands in for zlib

std::string pack(const std::vector<std::pair<uint32_t, std::string>>& in) {
  std::string table, body;
  const uint32_t n = static_cast<uint32_t>(in.size() + 1);
  const auto put = [](std::string& s, uint32_t v) { s.append(reinterpret_cast<const char*>(&v), 4); };
  const auto row = [&](uint32_t kind, const std::string& raw) { put(table, kind); put(table, 0); put(table, 0); put(table, static_cast<uint32_t>(raw.size())); put(table, static_cast<uint32_t>(raw.size())); put(table, file::checksum(raw)); body += raw; };
  for (const auto& [kind, raw] : in) row(kind, raw);
  std::string count, sum;
  put(count, n);
  put(sum, file::checksum(count + table));
  row(12, sum);
  return "CTY1" + count + table + body;
}

// 21 x 21 streets, 150 m apart. Every fifth one is a boulevard with two lanes each way; streets running north are one-way by turns.
file::CityFile grid() {
  file::CityFile c;
  c.words = {"", "credit", "test", "Bulevardul Ștefan cel Mare", "Strada Țepeș Vodă", "Strada Unu"};
  c.name = c.title = 2;
  c.lat = 44.4466; c.lon = 26.0975;
  for (int y = 0; y < 21; ++y) for (int x = 0; x < 21; ++x) c.net.nodes.push_back({(x - 10) * 15000, (y - 10) * 15000, 0});
  const auto at = [](int x, int y) { return static_cast<uint32_t>(y * 21 + x); };
  for (int k = 0; k < 42; ++k) {
    file::Road r;
    const int i = k % 21;
    const bool east = k < 21, wide = i % 5 == 0;
    r.id = 1000 + k; r.name = wide ? 3 : east ? 4 : 5; r.kind = wide ? file::Primary : file::Residential; r.cls = wide ? 3 : 0;
    for (int j = 0; j < 21; ++j) r.nodes.push_back(east ? at(j, i) : at(i, j));
    r.flags = !east && !wide ? file::OneWay : 0;
    if (r.flags && i % 2) std::vector<uint32_t>(r.nodes.rbegin(), r.nodes.rend()).swap(r.nodes);
    r.lanes[0] = wide ? 2 : 1; r.lanes[1] = r.flags ? 0 : r.lanes[0];
    r.laneWidth = 320; r.width = static_cast<uint16_t>((r.lanes[0] + r.lanes[1]) * 320 + 60);
    r.said = static_cast<uint16_t>(file::Mapped);
    c.net.roads.push_back(r);
  }
  c.net.drivable = 42;
  file::Controller k; k.at = {0, 0}; k.radius = 200; k.green = {20, 25};
  c.net.controllers.push_back(k);
  for (uint32_t road : {10u, 31u}) for (uint8_t back : {uint8_t{0}, uint8_t{1}}) { file::Line l; l.road = road; l.back = back; l.s = back ? 150000 + 1000 : 150000 - 1000; l.phase = road == 31; l.said = file::Mapped; c.net.lines.push_back(l); }
  c.net.bans.push_back({10, at(10, 10), 31, 0});
  return c;
}
}  // namespace

// Nothing the Unreal game reads may come from Google or Esri pictures.
void clean(const char* folder) {
  int seen = 0;
  std::error_code none;
  for (const auto& f : std::filesystem::directory_iterator(folder, none)) {
    if (f.path().extension() != ".json") continue;
    std::ifstream in(f.path(), std::ios::binary);
    std::string s((std::istreambuf_iterator<char>(in)), {});
    for (char& c : s) if (c >= 'A' && c <= 'Z') c = static_cast<char>(c + 32);
    for (const char* bad : {"google", "esri", "street view", "streetview", "_gm_", "_sv_", "_air"}) expect(s.find(bad) == std::string::npos, (f.path().string() + " mentions " + bad).c_str());
    ++seen;
  }
  expect(seen > 0, folder);
}

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i) clean(argv[i]);
  const file::CityFile made = grid();
  std::string raw, again, error, words;
  expect(file::writeRules(made, raw), "a sound city can be written");
  words += static_cast<char>(made.words.size());
  for (const auto& w : made.words) { words += static_cast<char>(w.size()); words += w; }
  const std::string whole = pack({{1, words}, {8, raw}});
  file::CityFile back;
  expect(file::read(whole, plain, back, true, error), "it can be read");
  expect(back.net == made.net && back.words == made.words && back.lat == made.lat && back.lon == made.lon, "it comes back the same");
  expect(file::writeRules(back, again) && again == raw, "and is written the same again");

  int taken = 0;
  uint32_t s = 7;
  const auto chance = [&s](std::size_t n) { s = s * 1664525u + 1013904223u; return static_cast<std::size_t>(s >> 8) % n; };
  for (int i = 0; i < 1000; ++i) {
    std::string bad = whole;
    if (i % 10 == 0) bad.resize(chance(whole.size()));
    else { const std::size_t p = chance(whole.size()); bad[p] = static_cast<char>(bad[p] ^ static_cast<char>(1 + chance(255))); }
    file::CityFile q;
    taken += file::read(bad, plain, q, true, error);
  }
  expect(taken == 0, "1000 damaged files are refused");
  for (int i = 0; i < 1000; ++i) {  // the checksum fits, the content does not: nothing may crash, and what is accepted must be sound
    std::string bad = raw;
    const std::size_t p = chance(raw.size());
    bad[p] = static_cast<char>(bad[p] ^ static_cast<char>(1 + chance(255)));
    file::CityFile q;
    if (file::read(pack({{1, words}, {8, bad}}), plain, q, true, error)) { std::string r; expect(file::writeRules(q, r), "an accepted city is sound"); }
  }

  City city;
  expect(city.load(back, error) && !city.whole(), "the core takes it, as a whole city");
  expect(city.signals().size() == 4, "four lights");
  bool both = false, some = false;
  for (double t = 0; t < 200; t += 0.25) {
    bool go[2] = {false, false};
    for (const Signal& g : city.signals()) if (city.light(g, t).colour == Light::Green) go[std::fabs(std::sin(g.h)) > 0.7] = true;
    both |= go[0] && go[1];
    some |= go[0] || go[1];
  }
  expect(some && !both, "streets that cross are never green together");

  auto f = city.search("tepes", 0, 0);
  expect(!f.empty() && f[0].name == "Strada Țepeș Vodă", "search without accents");
  f = city.search("STEFAN mare", 0, 0);
  expect(!f.empty() && f[0].name == "Bulevardul Ștefan cel Mare", "search ignores case and takes parts of names");
  expect(city.search("nowhere", 0, 0).empty() && city.search("", 0, 0).empty(), "nothing found");

  SimOptions o;
  o.start = {-1400, -1350}; o.hasDest = true; o.dest = {1275, 1200}; o.level = 1; o.autoDrive = true; o.coach = true;
  Sim sim(city, o), twin(city, o);
  expect(sim.route() != nullptr, "a route right across the city");
  while (!sim.done() && sim.time() < 900) { sim.step(); twin.step(); }
  expect(sim.done(), "the driver arrives");
  expect(sim.player().x == twin.player().x && sim.player().y == twin.player().y, "the same drive twice is the same");
  int into = 0, banned = 0;
  for (const Edge& e : city.edges()) if (e.way->id == 1010 && std::hypot(e.at(e.len).x, e.at(e.len).y) < 0.01) { ++into; for (const Edge* n : e.next) banned += n->way->id == 1031; }
  expect(into == 2 && banned == 0, "a banned turn is not offered");
  std::printf(failures ? "%d checks failed\n" : "all checks passed\n", failures);
  return failures ? 1 : 0;
}
