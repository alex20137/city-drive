// Shared by the Sim source files only.
#pragma once

#include <algorithm>
#include <cstddef>

#include "citydrive/Sim.h"

CITYDRIVE_FP_STRICT

namespace citydrive {

constexpr double kSpacing = 2.4;  // metres between path samples

inline std::size_t uz(int i) { return static_cast<std::size_t>(i); }

// hypot(dx, dy) < r, skipping the square root when one side alone is already too long.
inline bool within(double dx, double dy, double r) { return dm::abs(dx) < r && dm::abs(dy) < r && dm::hypot(dx, dy) < r; }

// Finds how far ahead (f) and to the side (l, right positive) a point is, seen from a pose.
struct Rel {
  double f, l;
  Rel(double dx, double dy, double c, double s) : f(dx * c + dy * s), l(dx * s - dy * c) {}
};

// Round a corner from lane offset oa of a into lane offset ob of b, as a car drives it and not over the point where the lines of
// the map meet. z: metres past the end of a. False where this is no corner, or not near it.
inline bool roundCorner(const Edge& a, double oa, const Edge& b, double ob, double z, Pose& out) {
  if (z < -20 || z > 20) return false;
  const double ha = a.endHeading(), hb = b.hd[0], turn = dm::wrap(hb - ha);
  if (dm::abs(turn) < 0.35 || dm::abs(turn) > 2.6) return false;
  const Pose p = a.at(a.len, oa), q = b.at(0, ob);
  const double ca = dm::cos(ha), sa = dm::sin(ha), cb = dm::cos(hb), sb = dm::sin(hb), dx = q.x - p.x, dy = q.y - p.y;
  const double la = (dx * sb - dy * cb) / dm::sin(turn), X = p.x + ca * la, Y = p.y + sa * la, lb = (X - q.x) * cb + (Y - q.y) * sb;
  if (dm::abs(la) > 12 || dm::abs(lb) > 12) return false;
  const auto room = [](double len, double off) { return (len < 13 ? len / 2 : len) + off; };  // a short piece between two corners: half for each
  const double t = dm::mn(dm::clamp(4.5 * dm::tan(dm::abs(turn) / 2), 6.5, 10), dm::mn(room(a.len, la), room(b.len, -lb))), run = lb - la + 2 * t;
  if (t < 2 || run < 2) return false;
  const double w = (z - la + t) / run, u = 1 - w;
  if (w < 0 || w > 1) return false;
  const double ax = X - ca * t, ay = Y - sa * t, bx = X + cb * t, by = Y + sb * t;
  out = {u * u * ax + 2 * u * w * X + w * w * bx, u * u * ay + 2 * u * w * Y + w * w * by, dm::wrap(ha + turn * w)};
  return true;
}

template <class F>
void Sim::eachParkedNear(double x, double y, F&& f) const {  // f returns true to stop
  const int i = parkedGrid_.index(x), j = parkedGrid_.index(y);
  for (int a = -1; a < 2; ++a)
    for (int b = -1; b < 2; ++b)
      if (const auto* cell = parkedGrid_.find(i + a, j + b))
        for (const ActorPtr& o : *cell)
          if (f(o)) return;
}

template <class F>
void Sim::along(const Actor& c, double max, F&& f) const {
  const Edge* e = c.edge;
  double b = -c.s;
  std::size_t i = 0;
  while (b < max) {
    f(*e, b);
    b += e->len;
    if (i >= c.next.size()) return;
    e = c.next[i++];
  }
}

template <class F>
void Sim::pathAhead(double max, F&& f) const {
  const Player& P = *player_;
  const Edge* e = P.edge;
  double b = -P.s;
  int i = route_ ? routeFind(e, std::max(0, ri_ - 1)) : -1;
  while (e && b < max) {
    f(*e, b);
    b += e->len;
    if (i >= 0) { ++i; e = uz(i) < route_->size() ? (*route_)[uz(i)] : nullptr; }
    else e = e->next.empty() ? nullptr : e->next[0];
  }
}

}  // namespace citydrive
