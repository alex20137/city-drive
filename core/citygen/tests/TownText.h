// A town as plain text, only for the tests and for the pictures in Blender. Made by tools/kit/proto/export_town.py.
#pragma once
#include "../Buildings.h"
#include <cstdio>
#include <cstring>
inline bool readTown(const char* path, citygen::Town& t) {
  FILE* f = std::fopen(path, "r"); if (!f) return false; char w[64]; bool ok = true;
  while (ok && std::fscanf(f, "%63s", w) == 1) {
    if (!std::strcmp(w, "town")) { int c; ok = std::fscanf(f, "%d %lf %lf", &c, &t.centre.x, &t.centre.y) == 3; t.city = c ? citygen::City::Milan : citygen::City::Bucharest; }
    else if (!std::strcmp(w, "road")) { citygen::Road r; int n; ok = std::fscanf(f, "%d %lf %d", &r.cls, &r.width, &n) == 3; for (int i = 0; ok && i < n; ++i) { citygen::V2 p; ok = std::fscanf(f, "%lf %lf", &p.x, &p.y) == 2; r.p.push_back(p); } t.roads.push_back(r); }
    else if (!std::strcmp(w, "shop")) { citygen::V2 p; ok = std::fscanf(f, "%lf %lf", &p.x, &p.y) == 2; t.shops.push_back(p); }
    else if (!std::strcmp(w, "house")) {
      citygen::Building b; long long id; char use[64]; int her, his, high, n;
      ok = std::fscanf(f, "%lld %63s %d %lf %d %d %d %d", &id, use, &b.levels, &b.year, &her, &his, &high, &n) == 8; b.id = id; b.use = citygen::useOf(use); b.heritage = her; b.historic = his; b.fromHeight = high;
      for (int i = 0; ok && i < n; ++i) { citygen::V2 p; ok = std::fscanf(f, "%lf %lf", &p.x, &p.y) == 2; b.p.push_back(p); } t.b.push_back(b);
    } else ok = false;
  }
  std::fclose(f); return ok;
}
