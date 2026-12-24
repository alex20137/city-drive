// Cuts a polygon with holes into triangles. The method is that of the mapbox "earcut" library (ISC licence), written anew for whole numbers.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>
#include <vector>

namespace ear {
struct Pt { int64_t x, y; };
struct Node { uint32_t i; int64_t x, y; Node *prev = nullptr, *next = nullptr; uint32_t z = 0; Node *pz = nullptr, *nz = nullptr; bool steiner = false; };

class Cutter {
 public:
  // rings[0] is the outline, the others are holes. The numbers in the answer count through all rings. Triangles come out anticlockwise.
  std::vector<uint32_t> cut(const std::vector<std::vector<Pt>>& rings) {
    out.clear(); pool.clear();
    if (rings.empty()) return out;
    uint32_t base = 0;
    Node* outer = list(rings[0], base, true);
    base += uint32_t(rings[0].size());
    if (!outer || outer->next == outer->prev) return out;
    std::vector<Node*> queue;
    for (size_t r = 1; r < rings.size(); ++r) { Node* l = list(rings[r], base, false); base += uint32_t(rings[r].size()); if (!l) continue; if (l == l->next) l->steiner = true; Node *p = l, *left = l; do { if (p->x < left->x || (p->x == left->x && p->y < left->y)) left = p; p = p->next; } while (p != l); queue.push_back(left); }
    std::sort(queue.begin(), queue.end(), [](Node* a, Node* b) { return a->x != b->x ? a->x < b->x : a->y < b->y; });
    for (Node* h : queue) outer = eliminate(h, outer);
    minx = miny = INT64_MAX; int64_t mx = INT64_MIN, my = INT64_MIN;
    for (auto& p : rings[0]) { minx = std::min(minx, p.x); miny = std::min(miny, p.y); mx = std::max(mx, p.x); my = std::max(my, p.y); }
    const double s = double(std::max(mx - minx, my - miny)); inv = s > 0 ? 32767 / s : 0;
    linked(outer, 0);
    return out;
  }
 private:
  std::vector<uint32_t> out; std::deque<Node> pool; int64_t minx = 0, miny = 0; double inv = 0;
  static __int128 area(const Node* p, const Node* q, const Node* r) { return __int128(q->y - p->y) * (r->x - q->x) - __int128(q->x - p->x) * (r->y - q->y); }
  static bool same(const Node* a, const Node* b) { return a->x == b->x && a->y == b->y; }
  static int sign(__int128 v) { return (v > 0) - (v < 0); }
  Node* insert(uint32_t i, Pt p, Node* last) { pool.push_back({i, p.x, p.y}); Node* n = &pool.back(); if (!last) { n->prev = n->next = n; } else { n->next = last->next; n->prev = last; last->next->prev = n; last->next = n; } return n; }
  static void drop(Node* p) { p->next->prev = p->prev; p->prev->next = p->next; if (p->pz) p->pz->nz = p->nz; if (p->nz) p->nz->pz = p->pz; }
  Node* list(const std::vector<Pt>& r, uint32_t base, bool ccw) {
    __int128 a = 0; for (size_t i = 0, j = r.size() - 1; i < r.size(); j = i++) a += __int128(r[j].x) * r[i].y - __int128(r[i].x) * r[j].y;
    Node* last = nullptr; const bool fwd = (a > 0) == ccw;   // the outline runs anticlockwise, holes the other way
    if (fwd) for (size_t i = 0; i < r.size(); ++i) last = insert(base + uint32_t(i), r[i], last); else for (size_t i = r.size(); i--;) last = insert(base + uint32_t(i), r[i], last);
    if (last && same(last, last->next)) { drop(last); last = last->next; }
    return last;
  }
  Node* filter(Node* s, Node* e = nullptr) { if (!s) return s; if (!e) e = s; Node* p = s; bool again; do { again = false; if (!p->steiner && (same(p, p->next) || area(p->prev, p, p->next) == 0)) { drop(p); p = e = p->prev; if (p == p->next) break; again = true; } else p = p->next; } while (again || p != e); return e; }
  void linked(Node* e, int pass) {
    if (!e) return; if (!pass && inv) index(e); Node* stop = e;
    while (e->prev != e->next) { Node *p = e->prev, *n = e->next; if (inv ? hashed(e) : plain(e)) { put(p->i, e->i, n->i); drop(e); e = n->next; stop = n->next; continue; } e = n;
      if (e == stop) { if (!pass) linked(filter(e), 1); else if (pass == 1) { e = cure(filter(e)); linked(e, 2); } else if (pass == 2) split(e); break; } }
  }
  void put(uint32_t a, uint32_t b, uint32_t c) { out.push_back(a); out.push_back(b); out.push_back(c); }
  static bool inside(const Node* a, const Node* b, const Node* c, const Node* p) { return __int128(c->x - p->x) * (a->y - p->y) >= __int128(a->x - p->x) * (c->y - p->y) && __int128(a->x - p->x) * (b->y - p->y) >= __int128(b->x - p->x) * (a->y - p->y) && __int128(b->x - p->x) * (c->y - p->y) >= __int128(c->x - p->x) * (b->y - p->y); }
  static bool blocks(const Node* a, const Node* b, const Node* c, const Node* p) { return !(p->x == a->x && p->y == a->y) && inside(a, b, c, p) && area(p->prev, p, p->next) >= 0; }
  static bool plain(Node* e) { const Node *a = e->prev, *b = e, *c = e->next; if (area(a, b, c) >= 0) return false; for (Node* p = c->next; p != a; p = p->next) if (blocks(a, b, c, p)) return false; return true; }
  bool hashed(Node* e) {
    const Node *a = e->prev, *b = e, *c = e->next; if (area(a, b, c) >= 0) return false;
    const int64_t x0 = std::min({a->x, b->x, c->x}), y0 = std::min({a->y, b->y, c->y}), x1 = std::max({a->x, b->x, c->x}), y1 = std::max({a->y, b->y, c->y});
    const uint32_t lo = order(x0, y0), hi = order(x1, y1); Node *p = e->pz, *n = e->nz;
    const auto hit = [&](Node* q) { return q->x >= x0 && q->x <= x1 && q->y >= y0 && q->y <= y1 && q != a && q != c && blocks(a, b, c, q); };
    while (p && p->z >= lo && n && n->z <= hi) { if (hit(p)) return false; p = p->pz; if (hit(n)) return false; n = n->nz; }
    while (p && p->z >= lo) { if (hit(p)) return false; p = p->pz; } while (n && n->z <= hi) { if (hit(n)) return false; n = n->nz; } return true;
  }
  Node* cure(Node* s) { Node* p = s; do { Node *a = p->prev, *b = p->next->next; if (!same(a, b) && cross(a, p, p->next, b) && locally(a, b) && locally(b, a)) { put(a->i, p->i, b->i); drop(p); drop(p->next); p = s = b; } p = p->next; } while (p != s); return filter(p); }
  void split(Node* s) { Node* a = s; do { for (Node* b = a->next->next; b != a->prev; b = b->next) if (a->i != b->i && diagonal(a, b)) { Node* c = bridge(a, b); a = filter(a, a->next); c = filter(c, c->next); linked(a, 0); linked(c, 0); return; } a = a->next; } while (a != s); }
  Node* eliminate(Node* h, Node* outer) { Node* b = find(h, outer); if (!b) return outer; Node* r = bridge(b, h); filter(r, r->next); return filter(b, b->next); }
  static Node* find(Node* h, Node* outer) {
    Node *p = outer, *m = nullptr; const int64_t hx = h->x, hy = h->y; double qx = -1e300; if (same(h, p)) return p;
    do { if (same(h, p->next)) return p->next; if (hy <= p->y && hy >= p->next->y && p->next->y != p->y) { const double x = double(p->x) + double(hy - p->y) * double(p->next->x - p->x) / double(p->next->y - p->y); if (x <= double(hx) && x > qx) { qx = x; m = p->x < p->next->x ? p : p->next; if (x == double(hx)) return m; } } p = p->next; } while (p != outer);
    if (!m) return nullptr; const Node* stop = m; const double mx = double(m->x), my = double(m->y); double tm = 1e300; p = m;
    const auto in = [](double ax, double ay, double bx, double by, double cx, double cy, double px, double py) { return (cx - px) * (ay - py) >= (ax - px) * (cy - py) && (ax - px) * (by - py) >= (bx - px) * (ay - py) && (bx - px) * (cy - py) >= (cx - px) * (by - py); };
    do { if (hx >= p->x && double(p->x) >= mx && hx != p->x && in(double(hy) < my ? double(hx) : qx, double(hy), mx, my, double(hy) < my ? qx : double(hx), double(hy), double(p->x), double(p->y))) { const double t = std::abs(double(hy - p->y)) / double(hx - p->x); if (locally(p, h) && (t < tm || (t == tm && (p->x > m->x || (p->x == m->x && sector(m, p)))))) { m = p; tm = t; } } p = p->next; } while (p != stop); return m;
  }
  static bool sector(const Node* m, const Node* p) { return area(m->prev, m, p->prev) < 0 && area(p->next, m, m->next) < 0; }
  uint32_t order(int64_t px, int64_t py) const { const auto spread = [](uint32_t v) { v = (v | v << 8) & 0x00FF00FF; v = (v | v << 4) & 0x0F0F0F0F; v = (v | v << 2) & 0x33333333; return (v | v << 1) & 0x55555555; }; return spread(uint32_t(std::clamp(double(px - minx) * inv, 0., 32767.))) | spread(uint32_t(std::clamp(double(py - miny) * inv, 0., 32767.))) << 1; }
  void index(Node* s) { std::vector<Node*> v; Node* p = s; do { p->z = order(p->x, p->y); v.push_back(p); p = p->next; } while (p != s); std::stable_sort(v.begin(), v.end(), [](Node* a, Node* b) { return a->z < b->z; }); for (size_t i = 0; i < v.size(); ++i) { v[i]->pz = i ? v[i - 1] : nullptr; v[i]->nz = i + 1 < v.size() ? v[i + 1] : nullptr; } }
  static bool on(const Node* p, const Node* q, const Node* r) { return q->x <= std::max(p->x, r->x) && q->x >= std::min(p->x, r->x) && q->y <= std::max(p->y, r->y) && q->y >= std::min(p->y, r->y); }
  static bool cross(const Node* p1, const Node* q1, const Node* p2, const Node* q2) { const int a = sign(area(p1, q1, p2)), b = sign(area(p1, q1, q2)), c = sign(area(p2, q2, p1)), d = sign(area(p2, q2, q1)); return (a != b && c != d) || (!a && on(p1, p2, q1)) || (!b && on(p1, q2, q1)) || (!c && on(p2, p1, q2)) || (!d && on(p2, q1, q2)); }
  static bool locally(const Node* a, const Node* b) { return area(a->prev, a, a->next) < 0 ? area(a, b, a->next) >= 0 && area(a, a->prev, b) >= 0 : area(a, b, a->prev) < 0 || area(a, a->next, b) < 0; }
  static bool diagonal(Node* a, Node* b) {
    if (a->next->i == b->i || a->prev->i == b->i) return false;
    for (Node* p = a;;) { if (p->i != a->i && p->next->i != a->i && p->i != b->i && p->next->i != b->i && cross(p, p->next, a, b)) return false; p = p->next; if (p == a) break; }
    if (same(a, b) && area(a->prev, a, a->next) > 0 && area(b->prev, b, b->next) > 0) return true;
    if (!locally(a, b) || !locally(b, a)) return false;
    bool in = false; const double px = double(a->x + b->x) / 2, py = double(a->y + b->y) / 2; for (Node* p = a;;) { if ((double(p->y) > py) != (double(p->next->y) > py) && px < double(p->next->x - p->x) * (py - double(p->y)) / double(p->next->y - p->y) + double(p->x)) in = !in; p = p->next; if (p == a) break; }
    return in && (area(a->prev, a, b->prev) != 0 || area(a, b->prev, b) != 0);
  }
  Node* bridge(Node* a, Node* b) { pool.push_back({a->i, a->x, a->y}); Node* a2 = &pool.back(); pool.push_back({b->i, b->x, b->y}); Node* b2 = &pool.back(); Node *an = a->next, *bp = b->prev; a->next = b; b->prev = a; a2->next = an; an->prev = a2; b2->next = a2; a2->prev = b2; bp->next = b2; b2->prev = bp; return b2; }
};
}  // namespace ear
