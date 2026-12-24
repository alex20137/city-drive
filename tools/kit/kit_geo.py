"""Shapes for the facade kit. A piece is made in the frame of its wall: u to the right seen from the street, z up, n out of the wall.
In the mesh x = u, y = -n, z = z, so a piece stands with its x axis along the wall and looks towards -y.
Needs only numpy, so it runs without starting Blender."""
import math
import numpy as np

WALL, TRIM, BASE, PAINT, GLASS, SHOP, PASS, GABLE = 'KitWall', 'KitTrim', 'KitBase', 'KitPaint', 'KitGlass', 'KitShop', 'KitPass', 'KitGable'
MATS = [WALL, TRIM, BASE, PAINT, GLASS, SHOP, PASS, GABLE]
PANES = (GLASS, SHOP, PASS)
# Vertex colour of a pane: r, g = place on the pane itself (0..1 along, 0..1 up), b, a = its size / 4 m; b = 0: no glass there, the window stands open.
OPEN = (1, 1, 1, .1)
# Vertex colour: rgb = own colour (linear), alpha says whose colour a painted face takes: 1 its own, .75 the house's window frames, .5 its shutters, .25 its sign or fabric.
def lin(c):
    if isinstance(c, str): c = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in c)
def own(c, k=1.): return (*[v * k for v in lin(c)], 1.)
def spray(c): return (*lin(c), .94)                                # own colour, but people spray and paste on it
FRAME, SHUTTER, FABRIC = (1, 1, 1, .75), (1, 1, 1, .5), (1, 1, 1, .25)
IRON, STEEL, ZINC, DARK, RUST = own('2b2a28'), own('8d9193'), own('9aa0a2'), own('141312'), own('6a4a38')
WHITE = (1, 1, 1, 1)


def _t(a, b, c): return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
def tess(poly, holes=()):
    """Triangles of an outline with holes: holes are joined to the outline by a slit, then ears are cut."""
    P = [tuple(p) for p in poly]; P = P if sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P))) > 0 else P[::-1]
    H = [[tuple(p) for p in h] for h in holes]; H = [h if sum(h[i - 1][0] * h[i][1] - h[i][0] * h[i - 1][1] for i in range(len(h))) < 0 else h[::-1] for h in H]
    def hits(a, b, L): return any(_t(a, b, L[i - 1]) * _t(a, b, L[i]) < -1e-14 and _t(L[i - 1], L[i], a) * _t(L[i - 1], L[i], b) < -1e-14 for i in range(len(L)))
    H.sort(key=lambda h: -max(p[0] for p in h))
    for n, h in enumerate(H):
        best = None
        for i, p in enumerate(h):
            for j, q in enumerate(P):
                d = math.dist(p, q)
                if (best is None or d < best[0]) and not hits(p, q, P) and not any(hits(p, q, o) for o in H[n:]): best = (d, i, j)
        _, i, j = best; P = P[:j + 1] + h[i:] + h[:i + 1] + P[j:]
    idx = list(range(len(P))); out = []
    while len(idx) > 3:
        done = False; order = sorted(range(len(idx)), key=lambda k: math.dist(P[idx[k - 1]], P[idx[(k + 1) % len(idx)]]))
        for k in order:
            i, j, l = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]; a, b, c = P[i], P[j], P[l]
            if _t(a, b, c) <= 1e-12: continue
            if any(P[m] not in (a, b, c) and _t(a, b, P[m]) >= -1e-12 and _t(b, c, P[m]) >= -1e-12 and _t(c, a, P[m]) >= -1e-12 for m in idx): continue
            out.append((a, b, c)); idx.pop(k); done = True; break
        if not done: idx.pop(min(range(len(idx)), key=lambda k: abs(_t(P[idx[k - 1]], P[idx[k]], P[idx[(k + 1) % len(idx)]]))))
    a, b, c = (P[i] for i in idx)
    if _t(a, b, c) > 1e-12: out.append((a, b, c))
    return out


class Geo:
    def __init__(s, name, w, h):
        s.name, s.w, s.h = name, w, h; s.V, s.F, s.M, s.C, s.U, s.Q, s.drips = [], [], [], [], [], [], []; s.q = 0
        s.room = None                                               # u0, u1, z0, z1 of the room behind the glass
        s.at = lambda u, z, n: (u, z, n)

    # ---- raw faces; points are (u, z, n), seen anticlockwise from outside
    def face(s, pts, mat, col=WHITE, flat=None, chart=None):
        """flat: the points rolled out in a plane (metres), chart: faces that belong together there; by default each face lies on its own."""
        P = [s.at(*p) for p in pts]; b = len(s.V); s.V += P; s.F.append(tuple(range(b, b + len(P)))); s.M.append(mat); s.C.append(col)
        if flat is None:
            A = np.array(P, float); x = unit(A[1] - A[0]); n = np.cross(x, A[-1] - A[0]); y = np.cross(unit(n), x); flat = [(float((p - A[0]) @ x), float((p - A[0]) @ y)) for p in A]; chart = None
        if chart is None: s.q += 1; chart = s.q
        s.U.append([tuple(map(float, q)) for q in flat]); s.Q.append(chart)
    def sheet(s): s.q += 1; return s.q

    # ---- flat things parallel to the wall
    def flat(s, poly, n, mat, holes=(), col=WHITE):
        q = s.sheet()
        for t in tess(poly, holes): s.face([(u, z, n) for u, z in t], mat, col, t, q)
    def rect(s, u0, z0, u1, z1, n, mat, col=WHITE): s.face([(u0, z0, n), (u1, z0, n), (u1, z1, n), (u0, z1, n)], mat, col)
    def walled(s, holes, n=0., mat=WALL, area=None):
        """The wall face of a cell with openings; each hole is a closed outline, anticlockwise."""
        u0, z0, u1, z1 = area or (-s.w / 2, 0, s.w / 2, s.h); s.flat(box2(u0, z0, u1, z1), n, mat, holes)
    def reveal(s, poly, n0, n1, mat=WALL, sill=None, open_=False):
        """The four inner sides of an opening, from n0 (outside) back to n1. sill: another material for faces that look up."""
        k = len(poly)
        for i in range(k - (1 if open_ else 0)):
            a, b = poly[i], poly[(i + 1) % k]; up = b[0] - a[0] > abs(b[1] - a[1])
            s.face([(*a, n0), (*b, n0), (*b, n1), (*a, n1)][::1], sill if up and sill else mat)
    def ring(s, poly, inner, n0, n1, mat, col=WHITE):
        """A raised band between two outlines with equal corner counts: front at n1, both edges down to n0."""
        k = len(poly)
        for i in range(k):
            j = (i + 1) % k; a, b, c, d = poly[i], poly[j], inner[j], inner[i]
            s.face([(*a, n1), (*b, n1), (*c, n1), (*d, n1)], mat, col); s.face([(*b, n1), (*a, n1), (*a, n0), (*b, n0)], mat, col); s.face([(*d, n1), (*c, n1), (*c, n0), (*d, n0)], mat, col)

    # ---- solids
    def box(s, u0, u1, z0, z1, n0, n1, mat, col=WHITE, skip='b'):
        """n1 is the front. skip: any of f(ront) b(ack) l r t(op) d(own)."""
        q = {'f': [(u0, z0, n1), (u1, z0, n1), (u1, z1, n1), (u0, z1, n1)], 'b': [(u1, z0, n0), (u0, z0, n0), (u0, z1, n0), (u1, z1, n0)], 'l': [(u0, z0, n0), (u0, z0, n1), (u0, z1, n1), (u0, z1, n0)],
             'r': [(u1, z0, n1), (u1, z0, n0), (u1, z1, n0), (u1, z1, n1)], 't': [(u0, z1, n1), (u1, z1, n1), (u1, z1, n0), (u0, z1, n0)], 'd': [(u0, z0, n0), (u1, z0, n0), (u1, z0, n1), (u0, z0, n1)]}
        for k, f in q.items():
            if k not in skip: s.face(f, mat, col)
    def run(s, u0, u1, prof, mat, caps='lr', col=WHITE):
        """A moulding along the wall. prof = [(n, z), ...] from the top back edge round the front to the bottom back edge."""
        q = s.sheet(); y = 0
        for (n0, z0), (n1, z1) in zip(prof, prof[1:]):
            y1 = y - math.hypot(n1 - n0, z1 - z0); s.face([(u0, z1, n1), (u1, z1, n1), (u1, z0, n0), (u0, z0, n0)], mat, col, [(u0, y1), (u1, y1), (u1, y), (u0, y)], q); y = y1
        for c, u in (('l', u0), ('r', u1)):
            if c in caps:
                for t in tess(prof): s.face([(u, z, n) for n, z in (t if c == 'l' else t[::-1])], mat, col)
    def sweep(s, path, sec, mat, closed=False, col=WHITE):
        """A moulding round an opening. path: outline (u, z), walked so that the opening lies on its left; sec: [(away from the opening, n), ...] from inside to outside."""
        p = [np.array(q, float) for q in path]; k = len(p); R = []
        for i in range(k):
            a = p[i - 1] if i or closed else None; c = p[(i + 1) % k] if i < k - 1 or closed else None; d0 = unit(p[i] - a) if a is not None else None; d1 = unit(c - p[i]) if c is not None else None
            d0 = d1 if d0 is None else d0; d1 = d0 if d1 is None else d1; m = np.array([d0[1] + d1[1], -d0[0] - d1[0]]); m = m / max(.3, 1 + float(d0 @ d1)); R.append([(p[i][0] + m[0] * o, p[i][1] + m[1] * o, n) for o, n in sec])
        for i in range(k if closed else k - 1):
            A, B = R[i], R[(i + 1) % k]
            q = s.sheet(); y = 0; l = math.dist(p[i], p[(i + 1) % k]); d = unit(p[(i + 1) % k] - p[i]); off = lambda R_: float((np.array(R_[:2]) - p[i]) @ d)
            for j in range(len(sec) - 1): y1 = y + math.dist(sec[j], sec[j + 1]); s.face([A[j], A[j + 1], B[j + 1], B[j]], mat, col, [(off(A[j]), y), (off(A[j + 1]), y1), (off(B[j + 1]), y1), (off(B[j]), y)], q); y = y1
        return R
    def tube(s, path, r, mat=PAINT, col=IRON, k=4, flat=None, turn=0.):
        """A bar along points (u, z, n). flat = (half width, half thickness) for flat iron."""
        P = [np.array(q, float) for q in path]; rings = []
        for i, p in enumerate(P):
            d = unit((P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])); up = np.array([0, 1., 0]) if abs(d[1]) < .9 else np.array([1., 0, 0]); a = unit(np.cross(up, d)); b = np.cross(d, a); rx, ry = flat or (r, r)
            rings.append([p + a * math.cos(t) * rx * (1.414 if k == 4 else 1) + b * math.sin(t) * ry * (1.414 if k == 4 else 1) for t in (np.arange(k) + .5) / k * math.tau + turn])
        for A, B in zip(rings, rings[1:]):
            for j in range(k): s.face([tuple(A[j]), tuple(A[(j + 1) % k]), tuple(B[(j + 1) % k]), tuple(B[j])], mat, col)
    def bar(s, u0, z0, u1, z1, n, w, d, col=FRAME, mat=PAINT):
        """A flat strip in the wall plane with a front and two sides, for window frames: 6 triangles. w across, d deep, front at n."""
        a = np.array([u1 - u0, z1 - z0]); l = np.hypot(*a); t = np.array([-a[1], a[0]]) / l * w / 2; p = [(u0 - t[0], z0 - t[1]), (u1 - t[0], z1 - t[1]), (u1 + t[0], z1 + t[1]), (u0 + t[0], z0 + t[1])]
        s.face([(*p[0], n), (*p[1], n), (*p[2], n), (*p[3], n)], mat, col); s.face([(*p[1], n), (*p[0], n), (*p[0], n - d), (*p[1], n - d)], mat, col); s.face([(*p[3], n), (*p[2], n), (*p[2], n - d), (*p[3], n - d)], mat, col)

    # ---- building parts
    def drip(s, u0, u1, z, length, k=1.): s.drips.append((u0, u1, z, length, k))      # rain runs off here: soot streaks below
    def window(s, u0, u1, z0, z1, n, leaves=(1, 1), bars=(1, 1), fw=.055, lw=.045, transom=None, col=FRAME, glass=GLASS, panel=0., depth=.05, open_=None, handle=True):
        """Glass, outer frame, leaves with their own frames, bars. leaves: relative widths; transom: height of the fixed light on top; panel: solid lower part of a French window."""
        if s.room is None: s.room = (-s.w / 2 + .1, s.w / 2 - .1, 0, s.h - .25)
        X = [u0 + fw + (u1 - u0 - 2 * fw) * sum(leaves[:i]) / sum(leaves) for i in range(len(leaves) + 1)]; ajar = None
        if open_ is None: s.rect(u0, z0, u1, z1, n - depth * .55, glass)
        else:                                                       # one leaf swung into the room or tipped in at the top: behind it the room without glass
            k, how = open_; head = z1 - fw - (transom + fw if transom else 0); m0, m1 = X[k], X[k + 1]; ajar = k
            if m0 > u0 + fw + .01: s.rect(u0, z0, m0, z1, n - depth * .55, glass)
            if m1 < u1 - fw - .01: s.rect(m1, z0, u1, z1, n - depth * .55, glass)
            if transom: s.rect(m0, head, m1, z1, n - depth * .55, glass)
            s.rect(m0, z0, m1, head, n - .16, glass, OPEN); keep = s.at
            if how == 'swing':
                hinge = m0 if k == 0 else m1; t = 1 if k == 0 else -1; q = [hinge + t * .02, hinge + t * .07]; s.box(min(q), max(q), z0 + fw, head, n - .15, n + .012, PAINT, col, 'b')
            else:
                H_ = head - z0 - fw; s.at = lambda a, b, c: keep(a, b, c - max(0., b - z0 - fw) / H_ * .13); s.rect(m0 + lw, z0 + fw + lw, m1 - lw, head - lw, n - .01, glass)
                for a in ((m0 + lw / 2, z0 + fw, m0 + lw / 2, head), (m1 - lw / 2, head, m1 - lw / 2, z0 + fw), (m0, head - lw / 2, m1, head - lw / 2), (m1, z0 + fw + lw / 2, m0, z0 + fw + lw / 2)): s.bar(*a, n + .012, lw, depth * .8, col)
                s.at = keep
        o = fw / 2
        for a in ((u0 + o, z0, u0 + o, z1), (u1 - o, z1, u1 - o, z0), (u0, z1 - o, u1, z1 - o), (u1, z0 + o, u0, z0 + o)): s.bar(*a, n, fw, depth, col)
        top = z1 - fw
        if transom: top = z1 - fw - transom; s.bar(u0 + fw, top - o, u1 - fw, top - o, n, fw, depth, col); top -= fw
        x = u0 + fw; W = (u1 - u0 - 2 * fw) / sum(leaves); b = z0 + fw
        for i, l in enumerate(leaves):
            x1 = x + W * l; q = lw / 2; m = n + .012
            if i == ajar: x = x1; continue
            for a in ((x + q, b, x + q, top), (x1 - q, top, x1 - q, b), (x, top - q, x1, top - q), (x1, b + q, x, b + q)): s.bar(*a, m, lw, depth * .8, col)
            if transom and l * W > .3: pass
            for c in range(1, bars[0]): v = x + lw + (x1 - x - 2 * lw) * c / bars[0]; s.bar(v, b + lw, v, top - lw, m - .01, .022, .02, col)
            lo = b + lw
            if panel: s.rect(x + lw, b + lw, x1 - lw, b + panel, m - .015, PAINT, col); s.bar(x + lw, b + panel, x1 - lw, b + panel, m, lw, depth * .5, col); lo = b + panel
            for r in range(1, bars[1]): v = lo + (top - lw - lo) * r / bars[1]; s.bar(x + lw, v, x1 - lw, v, m - .01, .022, .02, col)
            x = x1
    def slats(s, u0, u1, z0, z1, n, pitch=.055, bulge=.014, col=SHUTTER, end=True):
        """A roller shutter curtain: rounded laths."""
        k = max(1, round((z1 - z0) / pitch)); h = (z1 - z0) / k
        for i in range(k):
            a = z0 + i * h; s.face([(u0, a, n), (u1, a, n), (u1, a + h * .72, n + bulge), (u0, a + h * .72, n + bulge)], PAINT, col); s.face([(u0, a + h * .72, n + bulge), (u1, a + h * .72, n + bulge), (u1, a + h, n), (u0, a + h, n)], PAINT, col)
        if end: s.box(u0, u1, z0 - .035, z0, n - .01, n + .02, PAINT, col, 'bt')
    def louvre(s, u, z0, w, h, place, pitch=.075, col=SHUTTER, mid=True):
        """One leaf of a slatted wooden shutter. place(x, z, n) puts it: x from its hinge 0..w, n out of its own front."""
        f = .055; t = .035; keep = s.at; s.at = lambda a, b, c: keep(*place(a, b, c))
        try:
            for a0, a1, b0, b1 in ((0, f, z0, z0 + h), (w - f, w, z0, z0 + h), (f, w - f, z0, z0 + f * 1.4), (f, w - f, z0 + h - f, z0 + h)): s.box(a0, a1, b0, b1, 0, t, PAINT, col, '' if a0 == 0 or a1 == w else 'blr')
            spans = [(z0 + f * 1.4, z0 + h - f)]
            if mid: m = z0 + h * .42; s.box(f, w - f, m, m + f, 0, t, PAINT, col, 'blr'); spans = [(z0 + f * 1.4, m), (m + f, z0 + h - f)]
            for a, b in spans:
                k = max(1, round((b - a) / pitch)); d = (b - a) / k
                for i in range(k): zz = a + i * d; s.face([(f, zz, t * .85), (w - f, zz, t * .85), (w - f, zz + d * .95, t * .15), (f, zz + d * .95, t * .15)], PAINT, col)
            s.rect(w - f, z0, f, z0 + h, .004, PAINT, tuple(np.array(col) * (.35, .35, .35, 1)))
        finally: s.at = keep
    def grille(s, u0, u1, z0, z1, n, gap=.13, rows=(.08, .5, .92), r=.008, col=IRON, spikes=False):
        k = max(2, round((u1 - u0) / gap))
        for i in range(1, k): u = u0 + (u1 - u0) * i / k; s.tube([(u, z0, n), (u, z1 + (.08 if spikes else 0), n)], r, col=col)
        for v in rows: z = z0 + (z1 - z0) * v; s.tube([(u0, z, n), (u1, z, n)], r, col=col, flat=(r * 1.8, r * .8))

    # ---- finish
    def triangles(s): return sum(len(f) - 2 for f in s.F)


def unit(v): return v / max(1e-12, float(np.linalg.norm(v)))
def box2(u0, z0, u1, z1): return [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]
def arch(u0, u1, z0, spring, k=12, rise=None):
    """Outline of an opening with a round (or flatter) head, anticlockwise."""
    c, r = (u0 + u1) / 2, (u1 - u0) / 2; e = r if rise is None else rise
    return [(u0, z0), (u1, z0)] + [(c + r * math.cos(t), spring + e * math.sin(t)) for t in np.linspace(0, math.pi, k + 1)]
def grow(poly, d):
    p = [np.array(q, float) for q in poly]; k = len(p); out = []
    for i in range(k):
        a, b, c = p[i - 1], p[i], p[(i + 1) % k]; d0, d1 = unit(b - a), unit(c - b); m = np.array([d0[1] + d1[1], -d0[0] - d1[0]]) / max(.3, 1 + float(d0 @ d1)); out.append(tuple(b + m * d))
    return out
ARCHITRAVE = [(0, 0), (0, .035), (.045, .035), (.05, .05), (.12, .05), (.125, .07), (.155, .07), (.165, .06), (.165, 0)]
SILL = lambda d, h: [(0, h), (d, h * .82), (d, h * .3), (d - .03, h * .3), (d - .03, 0), (0, 0)]
