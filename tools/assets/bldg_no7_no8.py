"""Piata Romana 7 (Casa Nanu-Muscel), Piata Romana 8 (Casa Sabba Stefanescu) and Bulevardul Dacia 37, plus their street fence.
Run:   Blender -b -P tools/assets/bldg_no7_no8.py -- [muscel] [sabba] [dacia37] [fence] [fence8] [check] [json]   (no names = everything)
Units are metres, axes x east, y north, z up; origin of each GLB = centre of its footprint's bounding box. Photos were only measured, no photo pixels are used.
Facade frames: u along the wall (left to right from the street), z up, n outwards."""
import sys, os, math, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bldg_kit as K
from bldg_kit import Op, Frame, A, rect, circle, arc_path, spiral, tube, lathe, box, merge, moved, extrude, loft, profile, smooth, tess, TAU
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); OUT = os.path.join(ROOT, 'import', 'buildings')
rad = math.radians; T = 'Trim'

# =================================================================== shared helpers
class SFrame(Frame):
    """Facade frame whose local metres are multiplied by S (number 8 was measured in units that need a final scale)."""
    S = 1.
    def world(s, P): return Frame.world(s, P) * s.S
def scale_all(k):
    SFrame.S = k; K.WORLD = lambda: SFrame((0, 0), (1, 0), 0, 'world')
def mitre(fr, closed=False):
    for f, g in zip(fr, fr[1:] + (fr[:1] if closed else [])): f.m1 = g.m0 = K._bend(f.d_end, g.d)
    return fr
_BL = lathe([(0, -1), (.75, -.65), (1, 0), (.75, .65), (0, 1)], 7)
_BS = lathe([(0, -1), (.8, -.55), (1, 0), (.8, .55), (0, 1)], 5)
def knob(G, P, r, mat=T): return G.put(_BL, mat, P, None, r)
def leaf(G, u, z, n, h, w, ang=0., curl=.35, mat=T, lob=4, N=7, C=5):
    """Acanthus leaf growing from (u, z); ang = degrees from upright, clockwise. Notched lobes, raised midrib, grooved blades; the tip curls out of the wall."""
    lob = 3 if lob < 4 else 4; C = 5 if h < .22 else 7; t = np.r_[[(i + q) / lob for i in range(lob) for q in (0., .52, .90)], 1.]; g = np.r_[[q for i in range(lob) for q in (.66, 1.05, .92)], .10]; c = np.linspace(-1, 1, C); e = np.interp(t, (0, .12, .38, .75, 1), (.34, .66, 1., .72, .25)); wd = w / 2 * e * g
    dr = h * .055 * np.tile([-.4, .5, 1.], lob); dr = np.r_[dr, 0.]; X = wd[:, None] * c[None]; Z = np.repeat((h * (t - curl * .30 * smooth(t, .72, 1)))[:, None], C, 1) + dr[:, None] * np.abs(c[None]) ** 1.5
    Q = (h * curl * smooth(t, .30, 1.) * .55 + .36 * w * np.interp(t, (0, .3, 1), (.6, 1., .7)))[:, None] - .30 * w * np.abs(c[None]) ** 1.8 * (1 - .45 * t[:, None]) + .06 * w * (np.abs(c[None]) < .1) - .035 * w * np.cos(np.abs(c[None]) * math.pi * 2.6) * (np.abs(c[None]) > .1); b = rad(ang); V, F = loft(np.stack([u + X * math.cos(b) + Z * math.sin(b), z - X * math.sin(b) + Z * math.cos(b), n + Q], -1), closed=False, caps=False); G.add(V, F, mat)
_BELL = lathe([(.05, 0), (.26, -.10), (.36, -.42), (.30, -.72), (.42, -1.), (.20, -.93), (0, -.9)], 7)
def husk(G, u, z, n, s, k=3, mat=T, f=.80):
    """Drop of k bell flowers hanging from (u, z), the first one s tall."""
    o = 0.
    for i in range(k): q = s * f ** i; G.put(_BELL, mat, (u, z - o, n), None, (q, q, q * .55)); o += q * .86
    knob(G, (u, z - o - s * .12, n + s * .04), s * .11, mat)
def volute(G, u, z, n, r, side=1, turns=1.9, th=None, mat=T, a0=90., eye=True, k=26, ks=6):
    s = spiral(0, 0, r, r * .16, a0, turns, k) * [side, 1]; t = np.linspace(0, 1, k); th = th or r * .22; G.add(*tube(np.c_[s + [u, z], n + r * .16 * t], np.linspace(th, th * .55, k), ks), mat)
    if eye: G.put(_BL, mat, (u, z, n + r * .18), None, (r * .24, r * .24, r * .2))
def lumps(G, P, r, mat=T, flat=.8):
    g = G.rng
    for q in P: k = r * g.uniform(.75, 1.25); G.put(_BL, mat, tuple(q), ('n', g.uniform(-60, 60)), (k, k * 1.3, k * flat))
def swag(G, path, r, n, mat=T, dens=1.):
    """Garland of leaves and fruit along a path (u, z)."""
    P = A(path); l = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; k = max(4, int(l[-1] / (r * .55) * dens)); g = G.rng
    for i, x in enumerate(np.linspace(0, l[-1], k)):
        c = A([np.interp(x, l, P[:, 0]), np.interp(x, l, P[:, 1])]); f = r * (.65 + .5 * math.sin(math.pi * x / l[-1]))
        for j in (-1, 0, 1): G.put(_BL, mat, (c[0] + g.uniform(-.2, .2) * f, c[1] + j * f * .5, n + f * (.5 - .25 * abs(j))), ('n', g.uniform(-70, 70)), (f * .36, f * .6, f * .36))
def plan(G, path, z, prof, mat=T, drip=.0):
    """Moulding along a path (u, n) seen from above, running left to right with the street on the +n side; prof = (n, z) from bottom to top."""
    P = A(path); p = A(prof); d = np.diff(P, axis=0); d /= np.hypot(*d.T)[:, None]; o = np.c_[-d[:, 1], d[:, 0]]; o0 = np.r_[o[:1], o]; o1 = np.r_[o, o[-1:]]; b = o0 + o1; b /= np.maximum((b * o1).sum(1), .4)[:, None]
    R = np.stack([np.stack([P[i, 0] + b[i, 0] * p[:, 0], z + p[:, 1], P[i, 1] + b[i, 1] * p[:, 0]], -1) for i in range(len(P))]); V, F = loft(R, closed=False, caps=False); G.add(V, [F[0][:, [0, 3, 2, 1]]], mat)
    if drip: G._drip(P[:, 0].min(), P[:, 0].max(), z, .8, drip)
    return R
def lid(G, path, z, mat=T, up=True):
    """Level surface over an outline (u, n)."""
    P = A(path); P = P if K.area2(P) > 0 else P[::-1]; t = tess(P); G.add(np.c_[P[:, 0], np.full(len(P), z), P[:, 1]], [t[:, ::-1] if up else t], mat)
BAL = lathe([(.060, 0), (.060, .05), (.034, .075), (.032, .11), (.058, .24), (.066, .34), (.056, .46), (.032, .68), (.026, .80), (.030, .84), (.048, .87), (.048, .90), (.036, .92), (.062, .94), (.062, 1)], 12)
def balusters(G, us, z0, z1, n, r=1., mat=T): G.put(BAL, mat, [(u, z0, n) for u in us], None, (r, z1 - z0, r))
def rinceau(G, u0, u1, z0, z1, n=0., mat=T, pitch=None, amp=1.):
    """Carved acanthus scroll frieze: a waving stem, a spiral with rosette in every wave, leaves on both sides."""
    h = z1 - z0; L = u1 - u0
    if L < h * .5: return
    p = pitch or h * 2.05; k = max(1, round(L / p)); p = L / k; zc = (z0 + z1) / 2; r = h * .33; g = G.rng
    for i in range(k):
        c = u0 + p * (i + .5); sg = 1 if i % 2 else -1; a = np.linspace(0, TAU * 1.45, 30); q = r * (1 - a / a[-1] * .80); b = rad(150) - a; X = c + q * np.cos(b); Z = zc + sg * q * np.sin(b); G.add(*tube(np.c_[X, Z, n + .024 * amp + .040 * amp * a / a[-1]], np.linspace(h * .075, h * .040, 30), 6), mat)
        for j in range(1, 25, 3): t = math.degrees(math.atan2(X[j + 1] - X[j], Z[j + 1] - Z[j])); o = 1 if j % 2 else -1; leaf(G, X[j], Z[j], n + .010 + .02 * amp * j / 25, h * (.40 - .009 * j), h * (.27 - .005 * j), t + 40 * o * sg, .45, mat, 3)
        for e in range(5): G.put(_BS, mat, (X[-1] + h * .055 * math.cos(e * 1.257), Z[-1] + h * .055 * math.sin(e * 1.257), n + .070 * amp), None, h * .055)
        knob(G, (X[-1], Z[-1], n + .085 * amp), h * .045, mat); s = np.linspace(0, 1, 7); G.add(*tube(np.c_[c - p / 2 + p * .32 * s, zc - sg * h * (.32 - .42 * s ** 2) * .9, np.full(7, n + .022)], h * .062, 5), mat)
        for x, y, w, t in ((-.47, .36, .40, 78), (-.40, -.12, .34, 150), (-.30, -.42, .34, 96), (.36, .40, .34, -80), (.46, .10, .34, -160), (.36, -.38, .36, -100), (.05, .46, .26, 86), (.10, -.47, .26, -94)): leaf(G, c + x * p, zc + sg * y * h, n + .006, h * w, h * .27, t * sg if sg > 0 else 180 - t, .45, mat, 3)
def running_scroll(G, u0, u1, z0, z1, n=0., mat=T):
    """Vitruvian wave band."""
    h = z1 - z0; k = max(1, round((u1 - u0) / (h * 1.35))); p = (u1 - u0) / k; r = h * .36; a = np.linspace(0, TAU * 1.25, 18); q = r * (1 - a / a[-1] * .72); b = rad(200) - a; w = tube(np.r_[[(-p * .72, -h * .36, .012), (-p * .50, -h * .30, .014)], np.c_[q * np.cos(b), q * np.sin(b), .014 + .010 * a / a[-1]]], np.r_[h * .05, h * .07, np.linspace(h * .075, h * .04, 18)], 5); G.put(w, mat, [(u0 + p * (i + .55), (z0 + z1) / 2, n) for i in range(k)])
    G.put(moved(_BS, (0, 0, 0), None, (h * .10, h * .16, .02)), mat, [(u0 + p * (i + .02), z0 + h * .78, n + .008) for i in range(1, k)]); G.bar(u0, z0 - .012, u1, z0 + .012, n, n + .018, mat, .004); G.bar(u0, z1 - .012, u1, z1 + .012, n, n + .018, mat, .004)
EGG = lathe([(0, -1), (.55, -.75), (.95, -.1), (1, .35), (.7, .85), (0, 1)], 8)
def eggs(G, u0, u1, z, n, p=.10, h=.045, mat=T):
    k = max(1, int((u1 - u0) / p)); q = (u1 - u0) / k; G.put(EGG, mat, [(u0 + q * (i + .5), z, n) for i in range(k)], None, (p * .34, h, .024)); G.put(_BS, mat, [(u0 + q * i, z, n) for i in range(1, k)], None, (p * .09, h * .95, .016))
def beads(G, u0, u1, z, n, p=.05, r=.013, mat=T): k = max(1, int((u1 - u0) / p)); q = (u1 - u0) / k; G.put(_BS, mat, [(u0 + q * (i + .5), z, n) for i in range(k)], None, (r * 1.3, r, r))
def cartouche(G, u, z, w, h, n=0., mat=T, crown=True, plain=False):
    """Convex blank shield in a scrolled and leafy frame, about w wide and h high over all."""
    a, b = w * .23, h * .29; V, F = lathe([(0, 0), (1, 0), (1, .45), (.90, .75), (.80, .45), (.76, .40), (.62, .66), (.44, .86), (.24, .98), (.07, 1.03), (0, 1.033)], 26); G.put((V, F), mat, (u, z, n), ('u', 90), (a, .10 * min(w, h) + .02, b))
    m = min(w, h); wx = lambda x: u + x * w
    for sx in (-1, 1):
        volute(G, wx(sx * .25), z + h * .27, n + .02, m * .115, sx, 1.6, m * .036, mat, k=16); volute(G, wx(sx * .24), z - h * .25, n + .02, m * .095, sx, 1.5, m * .032, mat, a0=-90, k=16); volute(G, wx(sx * .37), z + h * .02, n + .01, m * .10, -sx, 1.5, m * .032, mat, a0=180, k=14); t = np.linspace(0, 1, 11)
        G.add(*tube(np.c_[wx(sx * (.255 + .055 * np.sin(t * math.pi))), z + h * (-.20 + .42 * t), n + .02 + .02 * np.sin(t * math.pi)], m * .038, 6), mat); G.add(*tube(np.c_[wx(sx * (.33 + .09 * np.sin(t * math.pi * 1.0))), z + h * (-.30 + .52 * t), n + .012 + .01 * np.sin(t * math.pi)], m * .026, 5), mat)
        for x, y, l, t_ in ((.30, .20, .24, 28), (.40, .12, .20, 8), (.40, -.08, .22, 172), (.31, -.22, .24, 150), (.14, .36, .18, 60), (.12, -.36, .20, 128)): leaf(G, wx(sx * x), z + h * y, n + .01, m * l * 1.15, m * .17, sx * t_, .5, mat, 3)
    if crown:
        for t_ in (-34, 34, 0): leaf(G, u + .04 * w * math.sin(rad(t_)), z + h * .29, n + .03, h * (.24 if t_ == 0 else .19), h * .15, t_, .7, mat, 3)
    for t_ in (152, 208, 180): leaf(G, u, z - h * .27, n + .02, h * .24, h * .15, t_, .5, mat, 3)
def face(G, u, z, n, s=1., hair=True, mat=T):
    """Mask of a young woman, height field over an ellipsoid, 0.38 s high; the features are a free reading."""
    g = lambda x, y, a, b, sx, sy: np.exp(-((x - a) / sx) ** 2 - ((y - b) / sy) ** 2)
    with G.at(u, z, n, scale=s):
        th, ph = np.radians(np.linspace(-100, 100, 45)), np.radians(np.linspace(-82, 80, 48)); T_, P_ = np.meshgrid(th, ph); x, y, c = np.sin(T_) * np.cos(P_), np.sin(P_), np.cos(T_) * np.cos(P_)
        d = .050 * g(x, y, 0, -.10, .13, .13) + .032 * g(x, y, 0, .10, .10, .22) + .014 * g(x, y, 0, .36, .55, .12) - .024 * (g(x, y, -.40, .14, .20, .10) + g(x, y, .40, .14, .20, .10)) + .015 * (g(x, y, -.40, .13, .13, .055) + g(x, y, .40, .13, .13, .055)) + .016 * g(x, y, 0, -.42, .19, .04) + .015 * g(x, y, 0, -.53, .16, .05) - .015 * g(x, y, 0, -.475, .24, .02) + .018 * g(x, y, 0, -.80, .22, .12) - .008 * g(x, y, 0, -.63, .20, .05)
        k = 1 + d / .15; V, F = loft(np.stack([.128 * x * k * (1 - .16 * np.clip(-y, 0, 1)), .188 * y, .02 + .150 * c * k], -1), closed=False, caps=False); G.add(V, F, mat)
        if hair:
            lumps(G, [(.125 * math.sin(e), .085 + .115 * math.cos(e * .85), .06 + .10 * math.cos(e)) for e in np.linspace(-1.6, 1.6, 17)], .032, mat); lumps(G, [(.09 * math.sin(e), .17 + .03 * math.cos(e), .09 + .05 * math.cos(e)) for e in np.linspace(-1.4, 1.4, 11)], .034, mat)
            for sg in (-1, 1): lumps(G, [(sg * (.125 + .018 * math.sin(4 * e)), .04 - .26 * e, .05 - .01 * e) for e in np.linspace(0, 1, 9)], .027, mat)
def console(G, u, z, w, h, d, mat=T, n=0., flower=False):
    """Scrolled bracket, top at z: big volute at the top, small one below, acanthus down the front and a leaf drop."""
    with G.at(u, z, n):
        t = np.linspace(0, 1, 16); r1, r2 = h * .16, h * .085; f = r1 * .6 + (d - r1 * .6) * (1 - smooth(t, .02, .72)) ** 1.15 + h * .045 * np.sin(np.clip((t - .55) / .45, 0, 1) * math.pi); y = -h * .10 - h * .82 * t; P = np.r_[[(0, y[-1])], np.c_[f, y][::-1], [(0, y[0])]]; G.add(*extrude(P, -w * .42, w * .42, 'u'), mat); G.bar(-w * .58, -h * .10, w * .58, 0, 0, d * 1.06, mat, .008); G.bar(-w * .52, -h * .14, w * .52, -h * .10, 0, d * 1.0, mat, .006)
        for zz, nn, r in ((-h * .10 - r1 * .9, d - r1 * .85, r1), (-h * .92 + r2 * .3, f[-1] + r2 * .2, r2)):
            G.put(lathe([(0, -w * .50), (r * .3, -w * .52), (r * .38, -w * .48), (r * .8, -w * .48), (r, -w * .44), (r * .92, 0), (r, w * .44), (r * .8, w * .48), (r * .38, w * .48), (r * .3, w * .52), (0, w * .50)], 16), mat, (0, zz, nn), ('n', -90))
        for sx in (-1, 1): e = np.linspace(0, 1, 11); G.add(*tube(np.c_[np.full(11, sx * w * .43), -h * (.24 + .60 * e), np.interp(.17 + .7 * e, t, f) - .01], h * .018, 5), mat)
        for a, b, l in ((.20, 0, .34), (.42, 0, .30), (.62, 0, .26)):
            q = np.linspace(0, 1, 7); tt = np.clip(a + l * q, 0, 1); c = np.linspace(-1, 1, 5); wd = w * .40 * np.sin(np.pi * np.clip(.2 + .78 * q, 0, 1)) ** .7 * (1 + .14 * np.cos(q * 18)); V, F = loft(np.stack([wd[:, None] * c[None], np.repeat(-h * (.10 + .82 * tt)[:, None], 5, 1), (np.interp(tt, t, f) + .010 + .035 * q ** 3)[:, None] + .02 * (1 - c[None] ** 2)], -1), closed=False, caps=False); G.add(V, K._flip(F), mat)
        leaf(G, 0, -h * .90, .02, h * .20, w * .62, 180, .5, mat); [leaf(G, sx * w * .2, -h * .90, .01, h * .15, w * .4, 180 - sx * 28, .5, mat) for sx in (-1, 1)]
        if flower: G.rosette(0, -h * .50, w * .30, f[8] + .02, 6, mat)
def acanthus_field(G, u0, u1, z0, z1, n0, n1, mat=T, rows=3, cols=6):
    """Overlapping leaves on a sloping soffit from (z0, n0) at the wall up to (z1, n1)."""
    for r in range(rows):
        for c in range(cols + r % 2): x = u0 + (u1 - u0) * (c + (.5 if r % 2 == 0 else 0)) / cols; t = r / rows; L = math.hypot(z1 - z0, n1 - n0)
        for c in range(cols + r % 2):
            x = u0 + (u1 - u0) * (c + (.5 if r % 2 == 0 else 0)) / cols; t = r / rows
            with G.at(x, z0 + (z1 - z0) * t, n0 + (n1 - n0) * t, ('u', math.degrees(math.atan2(n1 - n0, z1 - z0)))): leaf(G, 0, 0, 0, L / rows * 1.35, (u1 - u0) / cols * 1.15, (x - (u0 + u1) / 2) / (u1 - u0) * 40, .5, mat)
def putto(G, u, z, n, s, side=1, mat=T, seated=False):
    """Small chubby figure, about s high, built from rounded bodies."""
    e = lathe([(0, -1), (.5, -.86), (.87, -.5), (1, 0), (.87, .5), (.5, .86), (0, 1)], 12); p = lambda x, y, w, r, a=0: G.put(e, mat, (x * s * side, y * s, w * s), ('n', -a * side), tuple(A(r) * s))
    with G.at(u, z, n):
        p(0, .46, .05, (.115, .17, .10)); p(.0, .60, .05, (.125, .10, .09)); p(.01, .82, .07, (.085, .105, .09)); p(0, .33, .05, (.12, .09, .10))
        lumps(G, [(s * (.09 * math.sin(a)) * side, s * (.875 + .035 * math.cos(a)), s * (.07 + .05 * math.cos(3 * a))) for a in np.linspace(-1.9, 1.9, 12)], s * .035, mat)
        if seated: p(.10, .27, .14, (.065, .15, .065), 55); p(-.08, .24, .14, (.065, .15, .065), 20); p(.24, .12, .16, (.045, .13, .045), 10); p(-.12, .06, .16, (.045, .13, .045), -8)
        else: p(.05, .22, .05, (.062, .15, .065), 4); p(-.06, .22, .07, (.062, .15, .065), -8); p(.055, .06, .04, (.045, .11, .045)); p(-.08, .06, .06, (.045, .11, .045))
        p(.17, .55, .07, (.036, .13, .04), 38); p(.25, .42, .11, (.030, .10, .032), 8); p(-.16, .62, .06, (.036, .12, .04), 118); p(-.27, .72, .08, (.030, .10, .032), 150)
def side_walls(G, poly_uz, depth, mat, n0=0.):
    """Pushes an open outline (u, z) back from the front plane (cheeks and barrel roof of a dormer)."""
    P = A(poly_uz); k = len(P); V = np.r_[np.c_[P, np.full(k, n0)], np.c_[P, np.full(k, n0 - depth)]]; i = np.arange(k - 1); G.add(V, [np.c_[i, i + k, i + 1 + k, i + 1]], mat); return G
def tri_out(G, pts, mat):
    """Flat face in frame coordinates (u, z, n), any order of the corners, visible from both sides."""
    P = A(pts); k = len(P); G.add(P, [np.array([[0, i, i + 1] for i in range(1, k - 1)]), np.array([[0, i + 1, i] for i in range(1, k - 1)])], mat)
def strokes(G, S, at, mat='Iron', flat=.012):
    """Ironwork. S = [(points (s, z), width)], at(s, z) -> (u, z, n)."""
    for p, w in S: G.add(*tube([at(*x) for x in A(p)], 0, wh=(w, flat)), mat)
def joints(u0, u1, z0, z1, c=.42, j=.012, h=.006): return K.blocks(u0, u1, z0, z1, c, None, j, h)
def materials():
    K.default_materials(); m = K.material
    m('Frame7', color=(.215, .165, .135), rough=.45); m('Frame', color=(.80, .79, .74), rough=.5); m('FrameBrown', 'wood_paint', (.29, .195, .135)); m('Door8', 'wood_paint', (.20, .125, .085)); m('Iron', color=(.055, .055, .058), rough=.5, metal=.3); m('Door7', color=(.10, .085, .075), rough=.42, metal=.25)
    m('Zinc7', 'limestone', (.485, .54, .585), rough=.42); m('Lead7', 'limestone', (.45, .45, .43), rough=.6); m('Zinc7Cap', 'render_smooth', (.76, .755, .72), rough=.5); m('Pipe', color=(.60, .615, .62), rough=.38, metal=.6); m('Lead', 'limestone', (.56, .53, .465), rough=.6); m('Lead2', 'limestone', (.50, .485, .445), rough=.6); m('Gutter8', color=(.07, .07, .075), rough=.5, metal=.2); m('PipeCream', color=(.70, .64, .50), rough=.55)
    m('Silver', 'render_smooth', (.70, .71, .72), rough=.48); m('Slate', 'render_smooth', (.50, .50, .49), rough=.62, res=512); m('SlateB', 'render_smooth', (.44, .445, .45), rough=.62, res=512); m('SlateC', 'render_smooth', (.55, .55, .535), rough=.62, res=512); m('Paving', 'limestone', (.55, .53, .48)); m('Step', 'limestone', (.60, .58, .53)); m('Glass_Canopy', color=(.45, .48, .48), rough=.40, alpha=.65, two=True)
    m('SignBlack', color=(.035, .035, .038), rough=.35); m('SignRed', 'wood_paint', (.36, .20, .13)); m('SignBrown', 'wood_paint', (.36, .20, .13)); m('ShopFrame', color=(.045, .045, .048), rough=.4, metal=.2); m('SteelShop', color=(.62, .62, .61), rough=.35, metal=.7); m('AwnGlass', color=(.17, .085, .06), rough=.25, alpha=.9, two=True); m('BoxGrey', color=(.42, .42, .40), rough=.6); m('Plaque', color=(.55, .52, .44), rough=.6); m('White', color=(.82, .81, .77), rough=.6)

# =================================================================== Piata Romana 7, Casa Nanu-Muscel
# local plan: x along the square front from its west end, y into the house. Widths: mapped front 10.04 m, raised by 5 percent because two photos solved from number 6 ask for it.
ID7 = 778824988; X1, Y1, X2, Y2, Y3, Y4 = 10.54, 5.43, 11.68, 11.0, 13.2, 18.5; CAP, SPR, CORN, ATT, RIDGE = 2.20, 8.58, 9.76, 10.52, 14.62; ORI = ((6.10, 0), (6.50, -.60), (9.12, -.60), (9.52, 0))
def site7():
    scale_all(1.); c = K.City(); p = A(c.b[ID7]['p']); a, b = p[4], p[5]; d = (b - a) / np.hypot(*(b - a)); i = A([-d[1], d[0]]); P = lambda x, y: a + d * (x - .25) + i * y
    B = c.building(ID7, outline=[P(*q) for q in ((0, .5), (5.1, .5), (5.1, 0), (X1, 0), (X1, Y1), (X2, Y1), (X2, Y2), (X1, Y2), (X1, Y4), (0, Y4), (0, 12.1), (-3.2, 12.1), (-3.2, 5.15), (0, 5.15))], h=RIDGE); L = lambda x, y: P(x, y) - B.origin
    def seg(n, q, r): u, v = L(*q), L(*r); return Frame(u, v - u, np.hypot(*(v - u)), n)
    F = {n: seg(n, q, r) for n, q, r in (('L', (0, .5), (5.1, .5)), ('C', (5.1, .5), (5.1, 0)), ('M', (5.1, 0), (X1, 0)), ('S1', (X1, 0), (X1, Y1)), ('R', (X1, Y1), (X2, Y1)), ('E', (X2, Y1), (X2, Y2)), ('R2', (X2, Y2), (X1, Y2)), ('S2', (X1, Y2), (X1, Y3)), ('S3', (X1, Y3), (X1, Y4)), ('N', (X1, Y4), (0, Y4)), ('W3', (0, Y4), (0, 12.1)), ('W2', (0, 12.1), (-3.2, 12.1)), ('W1', (-3.2, 12.1), (-3.2, 5.15)), ('W0', (-3.2, 5.15), (0, 5.15)), ('W', (0, 5.15), (0, .5)), ('NB', (X1, Y3), (0, Y3)))}
    mitre([F[k] for k in 'L C M S1 R E R2 S2 S3 N W3 W2 W1 W0 W'.split()], True)
    U = {n: seg(n, q, r) for n, q, r in (('Ma', (5.1, 0), ORI[0]), ('o1', ORI[0], ORI[1]), ('oa', ORI[1], (7.02, -.6)), ('o2', ORI[1], ORI[2]), ('ob', (8.60, -.6), ORI[2]), ('o3', ORI[2], ORI[3]), ('Mb', ORI[3], (X1, 0)), ('e1', (X2, Y1), (X2, Y1 + 1.12)), ('e2', (X2, Y2 - 1.12), (X2, Y2)))}
    return B, F, U, L
def finishes7():
    f = K.finish; f('Wall', 'render_smooth', (.86, .85, .825), soot=.05, streaks=.16, plinth=.6, damp=.12, crack=.02, dirt=(.42, .39, .34), seed=11, atlas=(4096, 4096)); f(T, 'limestone', (.700, .650, .570), soot=.16, streaks=.38, plinth=.5, damp=.3, crack=.05, dirt=(.36, .32, .27), seed=13, atlas=(4096, 4096))
    f('WallRear', 'render_smooth', (.80, .79, .755), soot=.22, streaks=.5, plinth=1.1, crack=.2, normal=False, seed=15, atlas=(4096, 2048)); f('Plinth', 'limestone', (.70, .665, .60), soot=.28, streaks=.4, plinth=1.2, damp=.45, seed=17, atlas=(4096, 2048))
def entab7(G, fr, frieze=True):
    """Architrave bead, acanthus frieze, egg band, dentils, modillions and gutter cornice round the frames fr."""
    w = lambda z, p, m=T, dr=0: G.wrap(fr, z, A(p), m, closed=False, drip=dr); w(9.15, [(0, 0), (.03, .005), (.06, .03), (.075, .07), (.075, .09), (0, .09)]); w(9.24, [(0, 0), (.07, 0), (.07, .065), (0, .065)]); w(9.305, [(0, 0), (.09, 0), (.10, .02), (.12, .03), (.12, .05), (0, .05)])
    w(9.44, [(0, 0), (.47, 0), (.47, .02), (.455, .02), (.455, .12), (.475, .125), (.475, .145), (.49, .15), (.505, .19), (.535, .235), (.575, .26), (.59, .265), (.59, .30), (0, .32)], dr=.7); w(9.758, [(-.35, 0), (.60, 0), (.60, .012), (-.35, .03)], 'Pipe')
    w(9.355, [(0, 0), (.13, 0), (.13, .085), (0, .085)]); w(SPR + .21, [(-.02, 0), (.014, 0), (.014, .37), (-.02, .37)])
    for f in fr:
        G.use(f); e0, e1 = .02 + max(0, -f.m0) * .1, .02 + max(0, -f.m1) * .1
        if f.L > .3: eggs(G, e0, f.L - e1, 9.195, .062); G.dentils(e0, f.L - e1, 9.248, .05, .035, .03, .045, T, n=.06)
        if frieze and f.L > .35: rinceau(G, .03, f.L - .03, 8.80, 9.145, .014)
        s0 = .12 if f.m0 >= 0 else .52; s1 = .12 if f.m1 >= 0 else .52; k = max(1, round((f.L - s0 - s1) / .47) + 1) if f.L - s0 - s1 > .1 else (1 if f.L > .55 else 0); us = np.linspace(s0, f.L - s1, k) if k > 1 else [f.L / 2] * k
        for u in us: modillion(G, u, 9.44)
_MOD = None
def modillion(G, u, z, d=.35, w=.205, rot=None):
    global _MOD
    if _MOD is None:
        t = np.linspace(0, 1, 9); P = np.r_[[(0, -.03), (.10, -.115)], np.c_[.10 + .13 * np.sin(t * math.pi / 2), -.115 + .05 * t], [(.33, -.085), (.33, -.02), (0, -.02)]]; g = [extrude(P, -.062, .062, 'u'), moved(box(.17, .022, .35, .004), (0, -.011, .175)), moved(lathe([(0, -.075), (.046, -.075), (.050, -.05), (.040, 0), (.050, .05), (.046, .075), (0, .075)], 12), (0, -.068, .29), ('n', 90)), moved(lathe([(0, -.072), (.030, -.072), (.030, .072), (0, .072)], 8), (0, -.095, .10), ('n', 90))]; _MOD = merge(*g)
    G.put(_MOD, T, (u, z, .10), rot, (w / .17, 1.12, d / .33))
def archi7(G, fr):
    G.wrap(fr, SPR, A([(0, 0), (.035, 0), (.035, .075), (.05, .08), (.05, .10), (.065, .11), (.085, .15), (.10, .16), (.10, .20), (0, .215)]), T, closed=False, drip=0)
    for f in fr:
        G.use(f)
        if f.L > .2: beads(G, .02, f.L - .02, SPR + .128, .075, .062, .02)
def win7(G, o, rows=4, curtain='sheer', arch=True, tz=None):
    """Dark brown casement: two leaves with two panes across, curved transom with a carved boss, top light in four."""
    tz = tz or o.h * .645; G.window(o, 'Frame7', leaves=2, bars=(2, rows), transom=tz, top=(4, 1), frame=.055, leaf=.045, bar=.024, curtain=curtain, depth=1.5); n = -o.reveal + .085; x = np.linspace(-1, 1, 15); y = o.z + tz + .045 * np.cos(x * math.pi) * (1 - .2 * np.abs(x)) + .01
    P = np.c_[o.u + x * (o.w / 2 - .03), y]; G.add(*tube(np.c_[P, np.full(15, n)], .034, 7), 'Frame7'); G.add(*tube(np.c_[P + [0, .045], np.full(15, n)], .016, 6), 'Frame7'); G.add(*tube(np.c_[P - [0, .045], np.full(15, n)], .014, 6), 'Frame7')
    u, z = o.u, o.z + tz + .03; volute(G, u - .035, z, n + .03, .045, -1, 1.3, .010, 'Frame7', k=10, eye=False); volute(G, u + .035, z, n + .03, .045, 1, 1.3, .010, 'Frame7', k=10, eye=False); leaf(G, u, z - .02, n + .03, .13, .07, 0, .5, 'Frame7', 2, 5, 3); leaf(G, u, z + .02, n + .03, .12, .06, 180, .5, 'Frame7', 2, 5, 3)
def roll(G, o, gap=.23, r=.075):
    """Half-round roll moulding round a ground floor arch, a hand's breadth away from the opening."""
    a = np.linspace(180, 0, 9); G.sweep(o.head_path, [(gap - .035, 0), (gap - .035, .018), (gap, .018)] + [(gap + r + r * math.cos(rad(t)), .018 + r * math.sin(rad(t))) for t in a] + [(gap + 2 * r + .03, .018), (gap + 2 * r + .03, 0)], 'Wall')
def ionic7(G, u, w=.76, d=.10, z0=CAP, z1=SPR, cut=False):
    """Fluted pilaster with an angular Ionic capital, garlands hanging off the volutes and flower drops in the flutes."""
    a = w / 2; zc = z1 - .66; fl = 5; g = (w - .06) / fl; R = [(rect(u - a, z0 + .42, u + a, zc), 0)]; xs = [u - a + .03 + g * (i + .5) for i in range(fl)]
    for x in xs: R.append((np.r_[arc_path(x, zc - .06, g * .66, g * .33, 8), [(x - g * .33, z0 + .52), (x + g * .33, z0 + .52)]], -.030))
    G.wall((u - a, z0 + .42, u + a, zc), (), T, raised=R, n=d, back=-d); G.bar(u - a - .09, z0, u + a + .09, z0 + .15, 0, d + .09, T, .008); G.run(u - a, u + a, z0 + .15, profile('base', .27, .08), T, n=d, drip=0, back=0)
    for i, x in enumerate(xs): husk(G, x, zc - .16, d - .012, .095, 7 if i % 2 else 5, T, .93); husk(G, x, z0 + 1.35 - (.10 if i % 2 else 0), d - .012, .085, 6, T, .95)
    with G.at(u, zc, d):
        G.bar(-a - .01, 0, a + .01, .05, -d, .025, T, .01); beads(G, -a, a, .07, .02, .05, .016); G.run(-a, a, .09, A([(0, 0), (.02, .06), (.06, .22), (.10, .30)]), T, drip=0, back=-d); r = .165
        for sx in (-1, 1):
            with G.at(sx * (a - .03), .27, .02, ('z', sx * 38)):
                sp = spiral(0, 0, r, r * .12, 90, 2.1, 34) * [sx, 1]; e = np.linspace(0, 1, 34); G.add(*tube(np.c_[sp, .05 + .075 * e], np.linspace(.034, .016, 34), 6), T); G.put(lathe([(0, -.09), (r * .94, -.09), (r * .94, .03), (r * .7, .045), (0, .075)], 20), T, (0, 0, 0), ('u', 90)); knob(G, (0, 0, .14), .035)
            P = np.c_[sx * np.linspace(.07, a + .02, 9), .06 - .17 * np.sin(np.linspace(.35, 1, 9) * math.pi * .55) + .03, np.zeros(9)]; swag(G, P[:, :2], .085, .05, dens=.9); lumps(G, [(sx * (a + .03), .06 - .05 * j, .06) for j in range(4)], .038)
            G.add(*extrude([(0, .43), (sx * (a + .02), .47), (sx * (a + .13), .55), (sx * (a + .10), .61), (sx * a, .55), (0, .50)][::1 if sx > 0 else -1], -.05, .13), T)
        G.bar(-a - .02, .58, a + .02, .66, -d, .10, T, .01); G.put(_BL, T, (0, .26, .10), None, (.085, .075, .06)); [leaf(G, .02 * math.sin(rad(t)), .36, .08, .24, .10, t, .6, T, 2, 6, 3) for t in (-62, -32, 0, 32, 62)]
def attic7(G, f, z1=ATT, u0=0., u1=None):
    u1 = f.L if u1 is None else u1; G.use(f).wall((u0, CORN, u1, z1), (), 'Wall', n=-.06, back=-.4)
def round_dormer(G, u, z, w, zs, r_out, depth=1.9, hood=.26, oval=None):
    """Plastered dormer with a round hood. u centre, z foot, w opening, zs springing height, r_out half width of the body."""
    a = r_out; zt = zs; arc = arc_path(u, zt, 2 * a, a, 24); front = np.r_[[(u - a, z), (u + a, z)], arc]
    if oval: o = Op(u, oval[0], oval[1], oval[2], 'circle', reveal=.26)
    else: o = Op(u, z + .55, w, zs + w / 2 - z - .55, 'arch', reveal=.42)
    G.wall(front, [o], 'Wall', back=-.3); side_walls(G, np.r_[[(u + a, z)], arc, [(u - a, z)]], depth, 'Wall')
    G.window(o, 'Frame7', leaves=1 if oval else 2, bars=(1, 2) if oval else (1, 2), frame=.05, leaf=.04, curtain='none', depth=1.); G.sweep(o.head_path if not oval else o.poly, [(0, 0), (0, .03), (.05, .035), (.07, .055), (.11, .055), (.13, 0)], T, closed=bool(oval))
    p = [(0, -.02), (0, .06), (.05, .07), (.07, .10), (.10, .11), (.11, .16), (.17, .20), (.20, .25), (.24, .26), (.24, -.0)]; q = [(x * hood / .24 - .10, y) for x, y in p]; G.sweep(arc, q, T); top = arc_path(u, zt, 2 * (a + hood - .10), a + hood - .10, 24); side_walls(G, top, depth, 'Zinc7', .24)
    for sx in (-1, 1):                                                                              # the hood turns into a short level moulding at its feet and runs back along the cheeks
        x0, x1 = sorted((u + sx * (a - .10), u + sx * (a + hood - .10))); prof = A([(0, 0), (.06, .01), (.08, .05), (.16, .08), (.18, .15), (.25, .19), (.26, .24), (0, .26)]); G.put(box(x1 - x0, .20, .22, .01), T, ((x0 + x1) / 2, zt - .09, .12)); V = A([(u + sx * a, zt - .20, .2), (u + sx * (a + .13), zt - .13, .24), (u + sx * (a + .16), zt, .25), (u + sx * a, zt, .25)]); W = V.copy(); W[:, 2] = -depth; Q, F = loft(np.stack([V, W])); G.add(Q, F, T)
    return o
def oeil(G, u, z, w=1.12, h=1.75, mat='Lead7'):
    """Oval roof window in a carved zinc frame: shell crest, egg ring, scrolls and leaves."""
    a, b = w * .30, h * .27; ring = lambda k: circle(u, z, a * k, 40, b * k); G.sweep(ring(1.), [(0, -.3), (0, .16), (.03, .19), (.07, .19), (.09, .15), (.16, .13), (.19, .09), (.21, 0)], mat, closed=True); P = ring(1.40); G.put(EGG, mat, [(x, y, .15) for x, y in P[::2]], None, (.034, .045, .03)); G.plate(ring(1.02), -.30, -.28, 'Gutter8'); G.put(merge(box(.03, 2 * b, .03, 0)), 'Frame7', (u, z, -.12)); G._pane(ring(1.), -.13, 'Glass')
    for sx in (-1, 1):
        volute(G, u + sx * w * .20, z + h * .37, .13, h * .075, -sx, 1.7, .034, mat, k=16); volute(G, u + sx * w * .43, z + h * .02, .09, h * .055, sx, 1.5, .030, mat, k=14); volute(G, u + sx * w * .15, z - h * .37, .10, h * .06, sx, 1.4, .028, mat, a0=-90, k=14); q = np.linspace(0, 1, 13)
        G.add(*tube(np.c_[u + sx * w * (.24 + .20 * np.sin(q * math.pi * .62)), z + h * (.34 - .27 * q), .10 + .03 * np.sin(q * math.pi)], np.linspace(.050, .036, 13), 7), mat); G.add(*tube(np.c_[u + sx * w * (.445 - .30 * q ** 1.6), z + h * (-.02 - .35 * q), .08 + .03 * np.sin(q * math.pi)], np.linspace(.050, .032, 13), 7), mat)
        [leaf(G, u + sx * w * x_, z + h * y, .10, h * .15, w * .13, sx * an, .4, mat, 3) for x_, y, an in ((.40, .20, 160), (.40, -.14, 195), (.27, -.28, 215))]
    for t_ in (-50, -25, 25, 50, 0): b_ = rad(t_); q = np.linspace(0, 1, 7); G.add(*tube(np.c_[u + w * .24 * q * np.sin(b_), z + h * .34 + h * .13 * q * np.cos(b_), .10 + .07 * np.sin(q * math.pi * .8)], np.linspace(.016, .042, 7), 6), mat)
    leaf(G, u, z + h * .43, .14, h * .11, w * .13, 0, .6, mat, 3); [leaf(G, u, z - h * .35, .08, h * .20, w * .18, t_, .4, mat, 3) for t_ in (155, 205, 180)]; G.bar(u - w * .42, z - h * .62, u + w * .42, z - h * .57, -.2, .06, 'Zinc7Cap', .004)
def balconet7(G, c, half, cant, d, z0, z1, groups, mat=T, panel=None, thick=.13):
    """Bow-fronted parapet with canted ends below a window: half-round base, plinth step, balusters or a carved panel, moulded top."""
    P = [(c - half - cant, 0), (c - half, d), (c + half, d), (c + half + cant, 0)]; a = np.linspace(-90, 90, 9); q = lambda k: [(P[0][0] - k * .9, 0), (P[1][0] - k * .35, d + k), (P[2][0] + k * .35, d + k), (P[3][0] + k * .9, 0)]
    plan(G, P, z0, [(0, 0), (.02, 0), (.02, .03)] + [(.03 + .085 * math.cos(rad(t)), .125 + .085 * math.sin(rad(t))) for t in a] + [(.02, .22), (.0, .24)], mat, drip=.8); lid(G, q(.02), z0, mat, up=False); zb, zt = z0 + .24, z1 - .15; plan(G, P, z1 - .15, [(0, 0), (.03, .01), (.04, .05), (.06, .06), (.07, .11), (.07, .15), (-.18, .16)], mat, drip=.5); lid(G, q(.0), z1 - .003, 'Pipe')
    plan(G, P, zb, [(0, 0), (0, (zt - zb) * .32), (-.03, (zt - zb) * .34)], mat); zg = zb + (zt - zb) * .34
    for i, (p, r) in enumerate(zip(P, P[1:])):
        p, r = A(p), A(r); dd = (r - p) / np.hypot(*(r - p)); L = np.hypot(*(r - p))
        with G.at(p[0], 0, p[1], ('z', math.degrees(math.atan2(-dd[1], dd[0])))):
            if i != 1 or not groups: G.wall((-.02, zg, L + .02, zt), (), mat, raised=[(rect(.06, zg + .05, L - .06, zt - .05), -.012)] if i != 1 and L > .3 else [], n=-.03, back=-.1)
            else:
                hs = [Op(x, zg + .02, w, zt - zg - .06, reveal=thick) for x, w, k in groups]; G.wall((-.02, zg, L + .02, zt), hs, mat, n=-.03, back=-.1)
                for (x, w, k), o in zip(groups, hs): balusters(G, x - w / 2 + w * (np.arange(k) + .5) / k, o.z, o.z + o.h, -.03 - thick * .45, .92, mat)
                G.plate(rect(.1, zg, L - .1, zt), -.42, -.40, 'Room')
            if i == 1 and panel: panel(L, zg, zt)
    return P
def muscel(path):
    K.clear(); materials(); finishes7(); B, F, U, L = site7(); G = K.Geo('no7_muscel', B, seed=7); f = F['M']
    # ---- plinth with basement windows and running-scroll band
    base = {'L': [Op(2.8, .30, .95, .72, reveal=.35)], 'M': [Op(2.90, .30, .95, .72, reveal=.35)], 'S1': [Op(3.1, .30, .90, .72, reveal=.35)], 'S2': [Op(1.1, .3, .8, .72, reveal=.35)]}
    for n in ('L', 'C', 'M', 'S1', 'R', 'E', 'R2', 'S2'):
        g = G.use(F[n]); f = F[n]; ops = base.get(n, []); door = [Op(2.78, 0, 1.9, 2.3, reveal=.55)] if n == 'E' else []; g.wall((0, 0, f.L, 1.74), ops + ([Op(2.78, 0, 1.9, 1.74, reveal=.55)] if n == 'E' else []), 'Plinth', n=.06, back=-.1, raised=K.blocks(0, f.L, .02, .98, .48, 1.05, .014, .010))
        for o in ops: g.window(o, 'Frame7', leaves=2, bars=(1, 1), curtain='none', dirty=.6, depth=1.); g.surround(o, .10, .03, T, foot=False); [g.tube([(o.u - o.w / 2 + .1 + .125 * i, o.z, -.10), (o.u - o.w / 2 + .1 + .125 * i, o.z + o.h, -.10)], .009, 'Iron', 6) for i in range(7)]
        us = [(0, f.L)] if n != 'E' else [(0, 1.83), (3.73, f.L)]
        for a, b in us: g.wall((a, 1.74, b, CAP), (), T, n=.035, back=-.1); running_scroll(g, a + .04, b - .04, 1.78, 2.03, .035)
    ring = [F[k] for k in 'L C M S1 R'.split()]; e = F['E']; cap = A([(0, 0), (.05, .01), (.06, .05), (.10, .06), (.12, .12), (.12, .15), (0, .17)]); str_ = A([(.05, 0), (.10, .01), (.10, .05), (.08, .08), (.05, .10)]); ex = {}
    for nm, a, b in (('ea', 0, 1.83), ('eb', 3.73, e.L)): ex[nm] = Frame(e.o + e.d * a, e.d, b - a, nm)
    for z, pr in ((CAP - .15, cap), (.99, str_)):
        for lst in (ring + [ex['ea']], [ex['eb'], F['R2'], F['S2']]): mitre(lst); G.wrap(lst, z, pr, T, closed=False, drip=.3)
    mitre([F[k] for k in 'L C M S1 R E R2 S2 S3 N W3 W2 W1 W0 W'.split()], True)
    # ---- square front, set-back left bay
    f = F['L']; G.use(f); I = Op(2.8, CAP, 1.24, 2.38, 'arch', reveal=.24); J = Op(2.8, 6.64, 2.86, 1.90, reveal=.26); G.wall((0, CAP, f.L, CORN), [I, J], 'Wall', raised=joints(0, f.L, CAP, SPR), back=-.3); win7(G, I); roll(G, I)
    G.window(J, 'Frame7', leaves=4, bars=(1, 1), frame=.06, leaf=.045, curtain='none', depth=1.6); G.sweep(J.head_path, [(0, 0), (0, .012), (.05, .012), (.06, 0)], 'Wall'); [G.put(box(.68, 1.78, .012, 0), 'Curtain', (2.8 + x, 7.58, -.48)) for x in (-1.06, -.35, .36, 1.05)]
    ionic7(G, .52); ionic7(G, 4.70); balconet7(G, 2.80, 1.38, .30, .46, 5.50, 6.62, [(.62, .92, 5), (1.96, .92, 5)])
    for sx in (-1, 1): console(G, 2.80 + sx * 1.18, 5.50, .29, 1.28, .42)
    G.put(extrude([(-.13, 0), (.13, 0), (.20, .62), (-.20, .62)], 0, .13), T, (2.80, 4.56, 0)); face(G, 2.80, 4.93, .11, 1.28); leaf(G, 2.8, 4.72, .12, .26, .24, 180, .5); G.bar(I.u - .72, CAP - .02, I.u + .72, CAP + .045, 0, .13, T, .008); G.bar(2.2, 6.62, 3.4, 6.665, .02, .20, 'Gutter8', .005)
    f.drip(1.1, 4.5, 5.5, 1.0, .5)
    # ---- square front, right part with the oriel
    f = F['C']; G.use(f).wall((0, CAP, f.L, CORN), (), 'Wall', raised=joints(0, f.L, CAP, SPR)); f = F['M']; G.use(f); H = Op(2.90, CAP, 1.22, 2.38, 'arch', reveal=.24); G.wall((0, CAP, f.L, 5.75), [H], 'Wall', raised=joints(0, f.L, CAP, 5.76), back=-.3); win7(G, H); roll(G, H); G.bar(H.u - .74, CAP - .02, H.u + .74, CAP + .045, 0, .13, T, .008)
    for n in ('Ma', 'Mb'): g = U[n]; G.use(g).wall((0, 5.75, g.L, CORN), (), 'Wall', raised=joints(0, g.L, 5.76, SPR))
    for n in ('o1', 'o3'): g = U[n]; G.use(g).wall((0, 5.44, g.L, CORN), (), 'Wall', raised=joints(0, g.L, 5.76, SPR))
    g = U['o2']; G.use(g); c = 1.29; W = Op(c, 6.60, 1.14, 1.92, 'segment', rise=.16, reveal=.24); G.wall((0, 5.44, g.L, CORN), [W], 'Wall', raised=joints(0, g.L, 5.76, SPR), back=-.3); win7(G, W, 1, 'sheer', tz=1.27); G.sweep(W.head_path, [(.10, 0), (.10, .010), (.13, .010), (.13, 0)], 'Wall'); G.bar(W.u - .62, 6.56, W.u + .62, 6.60, .0, .17, 'Gutter8', .005)
    G.use(f)
    def shield(L_, z0, z1): cartouche(G, L_ / 2 - .02, (z0 + z1) / 2, 1.42, z1 - z0 + .06, -.03); [volute(G, L_ / 2 - .02 + sx * x, (z0 + z1) / 2 + y, .0, q, sx, 1.6, .026) for sx in (-1, 1) for x, y, q in ((.42, .13, .09), (.44, -.12, .08))]; G.sweep(rect(L_ / 2 - .72, z0 + .03, L_ / 2 + .68, z1 - .03), [(0, -.03), (.0, -.015), (.025, -.015), (.03, -.03)], T, closed=True)
    P = balconet7(G, 2.71, 1.40, .44, .76, 5.42, 6.56, None, panel=shield)
    lid(G, [(6.10 - 5.1, 0), (6.45 - 5.1, .66), (9.17 - 5.1, .66), (9.55 - 5.1, 0)], 5.415, T, up=False); soffit7(G, 2.71)
    for sx, a_ in ((-1, -14), (1, 14)):
        with G.at(2.71 + sx * 1.22, 5.42, 0, ('z', sx * 16)): console(G, 0, 0, .46, 1.52, .62); [leaf(G, x, -.13, .60, .46, .20, 180 - x * 40, .15) for x in (-.17, .17, 0)]; [leaf(G, sy * .20, -.40, .26, .62, .28, 180 + sy * 14, .45) for sy in (-1, 1)]; [leaf(G, x, -1.30, .10, .36, .20, 180 - x * 160, .6) for x in (-.13, .13, 0)]; volute(G, -.27, -.16, .36, .13, -1, 1.7, .035); volute(G, .27, -.16, .36, .13, 1, 1.7, .035)
        sg = sx; leaf(G, 2.71 + sg * .85, 5.0, .06, .62, .30, sg * 105, .5); leaf(G, 2.71 + sg * .75, 4.82, .05, .50, .24, sg * 140, .5)
    G.put(merge(moved(lathe([(0, -.09), (.045, -.09), (.05, .06), (.03, .09), (0, .09)], 12), rot=('u', 65)), moved(box(.04, .12, .04, .005), (0, .08, -.06))), 'White', (2.33, 5.02, .50))            # camera under the oriel
    f.mark('stain', 4.9, 1.0, .5, .5, None, .35)
    # ---- south-east side
    f = F['S1']; G.use(f); c = 3.12; Q = Op(c, CAP, 1.10, 2.36, 'arch', reveal=.24); V = Op(c, 6.46, 1.02, 2.06, reveal=.24); G.wall((0, CAP, f.L, CORN), [Q, V], 'Wall', raised=joints(0, f.L, CAP, SPR), back=-.3); win7(G, Q); roll(G, Q); win7(G, V, 1, tz=1.42); G.bar(c - .7, CAP - .02, c + .7, CAP + .045, 0, .13, T, .008)
    G.sweep(V.head_path, [(0, 0), (0, .025), (.10, .025), (.12, .05), (.20, .05), (.22, 0)], T); balconet7(G, c, .68, .06, .26, 5.36, 6.44, [(.68, .98, 5)]); G.bar(c - .55, 6.43, c + .55, 6.465, .0, .2, 'Gutter8', .005)
    for sx in (-1, 1): console(G, c + sx * .56, 5.37, .21, .62, .24); G.bracket(c + sx * .68, SPR + .02, .16, .34, .16, T); husk(G, c + sx * .68, SPR - .34, .05, .12, 4)
    face(G, c, 5.07, .09, 1.05); leaf(G, c, 4.88, .1, .24, .22, 180, .5); [leaf(G, c + sx * .13, 5.0, .06, .26, .16, sx * 110, .5) for sx in (-1, 1)]; cartouche(G, c, 8.52, .40, .36, .05)
    # ---- entrance body
    f = F['R']; G.use(f).wall((0, CAP, f.L, CORN), (), 'Wall', raised=joints(0, f.L, CAP, SPR)); f = F['E']; G.use(f); c = f.L / 2; ri, ro, zs = 1.28, 1.64, 9.60; door = Op(c, .92, 1.9, 3.35, 'segment', rise=.32, reveal=.55); niche = Op(c, 5.72, 2 * ri, zs + ri - 5.72, 'arch', reveal=.32)
    G.wall(np.r_[[(0, CAP), (1.83, CAP), (1.83, CAP - .001), (3.73, CAP - .001), (3.73, CAP), (f.L, CAP), (f.L, CORN), (c + ro, CORN)], arc_path(c, zs, 2 * ro, ro, 24)[1:-1], [(c - ro, CORN), (0, CORN)]], [Op(c, CAP, 1.9, .92 + 3.35 - CAP, 'segment', rise=.32, reveal=.55), niche], 'Wall', raised=joints(0, 1.35, CAP, SPR) + joints(f.L - 1.35, f.L, CAP, SPR), back=-.3)
    wo = Op(c, 6.42, 1.52, 2.10, reveal=.18)
    with G.at(0, 0, -.32): G.wall(np.r_[[(c - ri, 5.72), (c + ri, 5.72)], arc_path(c, zs, 2 * ri, ri, 24)], [wo], 'Wall'); win7(G, wo, 2, tz=1.45); G.surround(wo, .12, .05, T); balusters(G, np.linspace(c - .62, c + .62, 7), 5.86, 6.32, .16, .9); G.bar(c - .78, 6.32, c + .78, 6.42, 0, .25, T, .01); G.bar(c - .78, 5.72, c + .78, 5.86, 0, .25, T, .01)
    G.sweep(niche.head_path, [(0, 0), (0, .05), (.06, .055), (.08, .09), (.15, .09), (.17, .05), (.24, .05), (.26, 0)], T); rc = ro - .02
    G.sweep(arc_path(c, zs, 2 * rc, rc, 30), [(-.10, 0), (-.10, .05), (-.02, .09), (.0, .12), (.0, .46), (.10, .46), (.12, .49), (.16, .50), (.22, .57), (.25, .59), (.29, .59), (.30, .2), (.30, -1.6)], T); side_walls(G, arc_path(c, zs, 2 * (rc + .31), rc + .31, 30), 2.4, 'Zinc7', .60)
    for t in np.linspace(12, 168, 11): b = rad(t); G.put(box(.17, .06, .34, .01), T, (c + (rc - .035) * math.cos(b), zs + (rc - .035) * math.sin(b), .27), ('n', 90 - t if False else t - 90)); G.put(lathe([(0, -.075), (.05, -.075), (.05, .075), (0, .075)], 12), T, (c + (rc - .06) * math.cos(b), zs + (rc - .06) * math.sin(b), .38), ('n', t))
    for sx in (-1, 1):
        x = c + sx * (ri + .72); G.wall((x - .30, CAP, x + .30, SPR), (), 'Wall', n=.06, back=-.06, raised=joints(x - .30, x + .30, CAP, SPR)); swag(G, [(x - .16, 8.50), (x - .02, 8.34), (x + .16, 8.50)], .12, .08); husk(G, x, 8.42, .07, .20, 8, T, .92); lumps(G, [(x + G.rng.uniform(-.10, .10), 8.30 - .1 * j, .11) for j in range(6)], .05); putto(G, c + sx * .42, 8.66, -.22, 1.28, sx, seated=True)
        swag(G, [(c + sx * .25, 8.72), (c + sx * .55, 8.55), (c + sx * .95, 8.62), (c + sx * 1.05, 8.30)], .15, -.20)
    cartouche(G, c, 8.92, .75, .85, -.24); lumps(G, [(c + 1.0 * math.cos(a), 9.55 + .95 * math.sin(a), -.20) for a in np.linspace(.35, 2.8, 26)], .075)
    G.wrap(mitre([Frame(f.o, f.d, 1.12, 'x')]), SPR, A([(0, 0), (.0, .01)]), T, closed=False, drip=0) if False else None
    entrance7(G, c, door); f = F['R2']; G.use(f).wall((0, CAP, f.L, CORN), (), 'Wall', raised=joints(0, f.L, CAP, SPR)); f = F['S2']; G.use(f); a = Op(1.1, CAP, 1.05, 2.36, 'arch', reveal=.24); b = Op(1.1, 6.46, 1.0, 2.06, reveal=.24); G.wall((0, CAP, f.L, CORN), [a, b], 'Wall', raised=joints(0, f.L, CAP, SPR)); win7(G, a); win7(G, b, 1, tz=1.42); roll(G, a, .18, .06); G.sill(b, .12, .10); G.surround(b, .14, .05)
    # ---- entablature, attic, dormers
    U1 = [F['L'], F['C'], U['Ma'], U['o1'], U['o2'], U['o3'], U['Mb'], F['S1'], F['R'], U['e1']]; U2 = [U['e2'], F['R2'], F['S2']]; mitre(U1); mitre(U2); entab7(G, U1); entab7(G, U2)
    mitre([F['L'], F['C'], U['Ma'], U['o1'], U['oa']]); archi7(G, [F['L'], F['C'], U['Ma'], U['o1'], U['oa']]); mitre([U['ob'], U['o3'], U['Mb'], F['S1'], F['R'], U['e1']]); archi7(G, [U['ob'], U['o3'], U['Mb'], F['S1'], F['R'], U['e1']]); mitre(U2); archi7(G, U2)
    g = U['o2']; G.use(g); c = g.L / 2
    for sx in (-1, 1): t = np.linspace(0, 1, 11); P = np.c_[c + sx * (.80 - .52 * t), SPR + .11 + .20 * smooth(t, 0, 1)]; [G.add(*tube(np.c_[P + [0, dz], np.full(11, nn)], r, 6), T) for dz, nn, r in ((.075, .075, .028), (.0, .055, .034), (-.07, .035, .026))]; volute(G, c + sx * .24, SPR + .30, .085, .095, sx, 1.7, .026)
    cartouche(G, c, SPR + .36, .40, .50, .05)
    z2 = 10.93
    for n in ('L', 'C', 'Ma', 'Mb', 'S1', 'R', 'R2', 'S2'): attic7(G, F.get(n) or U[n])
    for n in ('o1', 'o3'): attic7(G, U[n], z2)
    g = U['o2']; G.use(g); hs = [Op(x, 10.10, .50, .60, reveal=.16) for x in (.98, 1.64)]; G.wall((0, CORN, g.L, z2), hs, 'Wall', n=-.06, back=-.4, raised=[(rect(.24, 10.16, .60, 10.66), .015), (rect(2.02, 10.16, 2.38, 10.66), .015)]); [balusters(G, o.u - .25 + .5 * (np.arange(3) + .5) / 3, o.z, o.z + o.h, -.14, 1.1) for o in hs]; G.plate(rect(.6, 10.0, 2.0, 10.8), -.42, -.40, 'Wall')
    cz = A([(-.42, .0), (.0, .0), (.015, .01), (.015, .05), (-.42, .09)]); mitre([U['o1'], U['o2'], U['o3']]); G.wrap([U['o1'], U['o2'], U['o3']], z2, cz, 'Wall', closed=False, drip=.4)
    for lst in ([F['L'], F['C'], U['Ma']], [U['Mb'], F['S1'], F['R'], U['e1']], U2): mitre(lst); G.wrap(lst, ATT, A([(-.45, .0), (.0, .0), (.015, .005), (.015, .045), (-.02, .06), (-.02, .035), (-.30, .02), (-.45, .10)]), 'Zinc7Cap', closed=False, drip=.4)
    G.use(F['M']); round_dormer(G, 2.86, 10.45, 1.02, 12.10, .86)
    G.use(F['S1']); o = round_dormer(G, 3.12, 10.45, .8, 12.05, .82, oval=(10.72, .84, 1.62)); cartouche(G, 3.12, 13.02, .62, .74, .22); face(G, 3.12, 12.98, .27, .72); [husk(G, 3.12 + sx * .66, 12.0, .06, .19, 6, T, .9) for sx in (-1, 1)]; [volute(G, 3.12 + sx * .30, 12.62, .18, .11, sx, 1.6, .03) for sx in (-1, 1)]; swag(G, [(2.72, 10.72), (3.12, 10.58), (3.52, 10.72)], .10, .05)
    # ---- roofs
    steps = ((0, 0), (1.06, 4.02)); R = lambda *q: [L(*p) for p in q]
    G.mansard(R((.22, .86), (7.6, .86), (7.6, 12.6), (.22, 12.6)), 10.46, ((0, 0), (1.06, 3.86)), 'Zinc7', .55); xa, ya, xb, yb, ia, za, zb = 5.05, .34, 10.22, 12.9, 1.06, 10.46, RIDGE - .10; q = lambda x, y, z_: (*L(x, y), z_)
    for pts in ([q(xa, ya, za), q(xb, ya, za), q(xb - ia, ya + ia, zb), q(xa, ya + ia, zb)], [q(xb, ya, za), q(xb, yb, za), q(xb - ia, yb - ia, zb), q(xb - ia, ya + ia, zb)], [q(xb, yb, za), q(xa, yb, za), q(xa, yb - ia, zb), q(xb - ia, yb - ia, zb)], [q(xa, yb, za), q(xa, ya, za), q(xa + .02, ya + ia, zb), q(xa + .02, yb - ia, zb)], [q(xa, ya + ia, zb), q(xb - ia, ya + ia, zb), q(xb - ia, yb - ia, zb), q(xa, yb - ia, zb)]): G.roof_plane(pts, 'Zinc7', .55)
    G.use(K.WORLD()); e = [q(xa, yb - ia, zb), q(xa, ya + ia, zb), q(xb - ia, ya + ia, zb), q(xb - ia, yb - ia, zb)]; [G.tube([(v[0], v[2] + .02, -v[1]), (w_[0], w_[2] + .02, -w_[1])], .045, 'Zinc7Cap', 8) for v, w_ in zip(e, e[1:])]
    G.mansard(R((8.4, 5.80), (11.34, 5.80), (11.34, 10.65), (8.4, 10.65)), 10.46, ((0, 0), (1.02, 3.86)), 'Zinc7', .55)
    G.use(F['L']); 
    with G.at(2.72, 12.95, -1.02, ('u', -15.5)): oeil(G, 0, 0)
    wing7(G, F, L); pipe7(G, F['S1'], .14, 9.7, ATT); pipe7(G, F['S1'], F['S1'].L - .16, 9.7, ATT)
    return G.export(path)
def soffit7(G, c):
    """Carved underside of the oriel."""
    t = np.linspace(0, 1, 9); prof = np.c_[.02 + .60 * t ** 1.5, 4.86 + .55 * t ** .8]; V, F = loft(np.stack([np.c_[np.full(9, x), prof[:, 1], prof[:, 0]] for x in np.linspace(c - .98, c + .98, 12)]), closed=False, caps=False); G.add(V, F, T); G.add(V, K._flip(F), T)
    with G.at(c + .02, 5.02, .22, ('u', 38)):                                                        # rocaille shell with a lip and a leaf drop
        for a in np.linspace(-78, 78, 11): b = rad(a); q = np.linspace(0, 1, 9); R = .10 + .36 * q; G.add(*tube(np.c_[R * np.sin(b) * 1.25, -.10 + R * np.cos(b) * .95, .06 + .13 * np.sin(q * math.pi * .75)], np.linspace(.018, .048, 9), 6), T)
        e = np.linspace(rad(-84), rad(84), 23); G.add(*tube(np.c_[.475 * np.sin(e) * 1.25, -.10 + .475 * np.cos(e) * .95, .135 + .018 * np.cos(e * 11)], .036, 7), T); G.put(EGG, T, (0, -.10, .13), ('n', 180), (.13, .20, .10)); [volute(G, sx * .20, -.16, .11, .11, sx, 1.6, .03) for sx in (-1, 1)]; [leaf(G, .06 * math.sin(rad(a)), -.22, .10, .40, .22, a, .6) for a in (150, 210, 180)]
    for sx in (-1, 1):
        q = np.linspace(0, 1, 15); P = np.c_[c + sx * (.42 + .52 * q), 5.20 - .34 * np.sin(q * math.pi * .9) * (1 - .2 * q), .36 - .20 * np.sin(q * math.pi)]; G.add(*tube(P, np.linspace(.05, .035, 15), 7), T); G.add(*tube(P + [0, .075, .03], .022, 6), T); volute(G, c + sx * .50, 5.26, .42, .10, -sx, 1.6, .032); volute(G, c + sx * .93, 5.02, .22, .10, sx, 1.6, .032); [leaf(G, P[k][0], P[k][1], P[k][2] + .03, .30, .17, sx * a, .5) for k, a in ((3, 150), (6, 120), (9, 170), (12, 140))]
def pipe7(G, f, u, z1, zt):
    G.use(f); n = .13; G.tube([(u, zt + .04, -.05), (u, zt + .05, .10), (u, zt - .03, .20), (u, zt - .16, .22), (u, 9.10, .22), (u, 8.95, .20), (u, 8.70, .20), (u, 8.45, n)], .045, 'Pipe', 10); G.downpipe(u, .35, 8.45, n, .045, 'Pipe', clips=1.9); G.downpipe(u, .08, 1.9, n + .07, .055, 'Pipe', clips=1.4)
def entrance7(G, c, o):
    """Iron and glass door under a round marquise, reached by steps."""
    G.sweep(o.head_path, [(0, .0), (0, .10), (.05, .12), (.10, .12), (.13, .16), (.20, .16), (.24, .10), (.26, 0)], T); n = -.42; q = K.inset(o.poly, .05); G.sweep(o.head_path, [(-.08, n - .06), (-.08, n + .03), (0, n + .03)], 'Door7'); G._pane(q, n - .02, 'Glass'); G.room(Op(o.u, o.z, o.w, o.h, reveal=.55), False, 2.2, 'none', n - .1); zt = o.z + 2.45; G.bar(c - .92, zt - .05, c + .92, zt + .05, n - .04, n + .05, 'Door7', .01); G.bar(c - .035, o.z, c + .035, zt, n - .03, n + .05, 'Door7', .008)
    for sx in (-1, 1):
        x0, x1 = sorted((c + sx * .06, c + sx * .87)); G.bar(x0, o.z, x1, o.z + .62, n - .02, n + .015, 'Door7', .008); G.sweep(rect(x0 + .07, o.z + .10, x1 - .07, o.z + .54), [(0, n + .015), (.01, n + .03), (.025, n + .015)], 'Door7', closed=True); m = (x0 + x1) / 2; S = [([(x0 + .02, y), (x1 - .02, y)], .03) for y in (.66, 1.0, 2.36)] + [([(x, .66), (x, 2.38)], .03) for x in (x0 + .02, x1 - .02)]
        for y, r in ((1.28, .15), (1.62, .12), (2.05, .15)): S += [(spiral(m + sy * .17, y, r, .03, 90 if sy > 0 else 90, 1.5 * sy, 20), .016) for sy in (-1, 1)]
        S += [([(m, .66), (m, 2.36)], .018), (circle(m, 1.45, .07, 16), .014)] + [(spiral(m + sy * .17, .83, .10, .03, 0, 1.3 * sy, 14), .014) for sy in (-1, 1)]; strokes(G, S, lambda s, z: (s, o.z + z, n + .02), 'Door7', .014); G.tube([(c + sx * .10, o.z + 1.0, n + .10), (c + sx * .10, o.z + 1.35, n + .10)], .014, 'SteelShop')
    strokes(G, [(np.c_[c + .8 * math.cos(rad(a)) * np.linspace(.15, 1, 6), zt + .08 + .62 * math.sin(rad(a)) * np.linspace(.15, 1, 6)], .014) for a in range(20, 170, 20)], lambda s, z: (s, z, n + .02), 'Door7')
    for i in range(5): d = .32 * (5 - i); G.put(box(2.7 + .28 * (4 - i), .184, d + .5, .012), 'Step', (c, .184 * (i + .5), (d + .5) / 2 - .5 + .06))
    # marquise: ribs over a half-oval plan, glass between them, scrolled brackets below
    a = np.linspace(-90, 90, 23); rim = A([(c + 1.95 * math.sin(rad(t)), 4.92 + .06 * math.cos(rad(t)), .55 + 1.45 * math.cos(rad(t))) for t in a]); hub = A([(c + .75 * math.sin(rad(t)), 5.42, .08) for t in a]); V, Fc = loft(np.stack([hub, (hub + rim) / 2 + [0, .10, 0], rim]), closed=False, caps=False); G.add(V, Fc, 'Glass_Canopy'); G.add(V - [0, .012, 0], K._flip(Fc), 'Glass_Canopy')
    for h, r in zip(hub[::2], rim[::2]): G.tube([h, (h + r) / 2 + [0, .115, 0], r], .016, 'Iron', 6)
    G.tube(rim, .030, 'Iron', 8); G.tube(rim - [0, .10, 0], .014, 'Iron', 6); G.tube(np.r_[[(c - 1.95, 4.92, .02)], rim[:1]], .03, 'Iron'); G.tube(np.r_[[(c + 1.95, 4.92, .02)], rim[-1:]], .03, 'Iron'); G.tube(hub, .03, 'Iron', 8); G.put(_BS, 'Iron', rim, None, .045)
    for p in rim[1:-1]: G.put(_BELL, 'Iron', p - [0, .10, 0], None, .06)
    for sx in (-1, 1):
        x = c + sx * 1.30
        with G.at(x, 0, 0, ('z', -90)): strokes(G, [([(.02, 4.05), (.02, 4.92)], .03), ([(.02, 4.90), (1.45, 4.90)], .03), (np.c_[.05 + 1.25 * np.sin(np.linspace(0, 1.4, 12)), 4.10 + .72 * (1 - np.cos(np.linspace(0, 1.4, 12)))], .026), (spiral(.32, 4.62, .20, .04, 180, 1.6, 24), .02), (spiral(.75, 4.74, .12, .03, 0, 1.6, 20), .018), (spiral(.16, 4.30, .10, .03, 90, 1.4, 16), .016)], lambda s, z: (s, z, 0), 'Iron', .016)
def wing7(G, F, L):
    """Set-back bay towards number 6 (photo from before the restoration) and the plain rear parts (guessed)."""
    f = F['W0']; G.use(f); ops = [Op(x, z, .82, h, reveal=.24) for x in (.98, 2.22) for z, h in ((CAP + .1, 2.2), (6.55, 1.95))]; G.wall((0, 0, f.L, CORN), ops, 'Wall', raised=joints(0, f.L, CAP, SPR)); [win7(G, o, 2, tz=o.h * .70) for o in ops]; [(G.surround(o, .12, .045), G.sill(o, .12, .10)) for o in ops]; G.bar(0, CAP - .13, f.L, CAP, 0, .10, T); rinceau(G, .05, f.L - .05, 8.80, 9.145)
    G.run(0, f.L, 9.30, profile('cornice', .46, .52), T, ends=('return', 'cut'), drip=.5); G.run(0, f.L, SPR, profile('string', .18, .08), T, ends=('return', 'cut')); G.wall((0, CORN, f.L, ATT), (), 'Wall', n=-.06, back=-.4); f = F['W1']; G.use(f).wall((0, 0, f.L, ATT), (), 'WallRear'); f = F['W2']; G.use(f).wall((0, 0, f.L, ATT), (), 'WallRear')
    f = F['W']; G.use(f).wall((0, 0, f.L, ATT), (), 'Wall', raised=joints(0, f.L, CAP, SPR)); G.mansard([L(*p) for p in ((-3.0, 5.4), (.6, 5.4), (.6, 11.9), (-3.0, 11.9))], 10.46, ((0, 0), (.95, 3.4)), 'Zinc7', .55)
    G.use(F['W0'])
    with G.at(1.6, 12.4, -.80, ('u', -15.5)): oeil(G, 0, 0, .95, 1.45)
    f = F['NB']; G.use(f).wall((0, 7.6, f.L, ATT), (), 'WallRear'); z = 7.9
    for n in ('S3', 'N', 'W3'):
        f = F[n]; G.use(f); k = 0 if n == 'W3' else max(1, round(f.L / 2.6)); ops = [Op(f.L * (i + .5) / k, zz, .95, h, reveal=.2) for i in range(k) for zz, h in ((1.5, 1.7), (5.0, 1.7))]; G.wall((0, 0, f.L, z), ops, 'WallRear'); [G.window(o, 'Frame7', leaves=2, bars=(1, 2)) for o in ops]; [G.sill(o, .06, .06, mat='WallRear') for o in ops]; G.run(0, f.L, z - .16, profile('string', .2, .12), 'WallRear', ends=('return', 'return'))
    G.xyz([(*L(*p), z - .05) for p in ((0, 12.1), (X1, 12.1), (X1, Y4), (0, Y4))], [[[0, 1, 2, 3]]], 'Zinc7')
    c = L(7.6, 12.2); G.chimney(c[0], c[1], 10.4, 15.1, .9, .5, 'WallRear', 3, math.degrees(math.atan2(-(L(1, 0) - L(0, 0))[1], 1)) * 0 - 44)
    # urn with a small figure on the attic corner of the entrance body
    f = F['R']; G.use(f)
    with G.at(.80, CORN + .02, -.10): G.put(box(.62, .58, .62, .02), 'Wall', (0, .29, -.25)); G.bar(-.36, .56, .36, .64, -.61, .11, T, .012); G.put(lathe([(.0, 0), (.16, 0), (.15, .05), (.07, .10), (.07, .17), (.16, .26), (.25, .46), (.27, .60), (.20, .70), (.18, .76), (.24, .82), (.24, .86), (0, .87)], 20), T, (.13, .64, -.30)); swag(G, [(-.08, 1.16), (.13, 1.02), (.34, 1.16)], .10, -.05); putto(G, -.22, .64, -.14, 1.0, 1)

# =================================================================== Piata Romana 8, Casa Sabba Stefanescu
# measured units: x along the Dacia front, y into the house, z up, all multiplied by S8 on export. x = 20.5 is the end of the flat front of Dacia 37 = mapped corner (12.02, 45.42).
ID8, ID37, S8 = 171045087, 171045067, 1.047; TC = A([-1.15, 1.76])
def pj(x, y): return A([12.02 + S8 * (x - 20.5), 45.42 + S8 * y])
_w = A([-.12, 1.]) / math.hypot(.12, 1); _o = A([-_w[1], _w[0]])
def wp(a, o=0.): return A([-2.42, 2.6]) + _w * a + _o * o            # a metres along the west wall from the turret, o metres out of it
WEND = 14.4
def site8():
    scale_all(S8); c = K.City(); out = [(-.69, .32), (2.5, .32), (2.5, 0), (13.14, 0), (13.14, .26), (15.82, .26), (15.82, 26.4), (10.5, 26.4), (10.5, 21.3), (5.8, 21.3), (5.8, 22.4), (1.5, 22.4), (1.5, 20.2), tuple(wp(17.7, .32)), tuple(wp(2.3, .32)), tuple(wp(2.3)), tuple(wp(-.64))]
    B = c.building(ID8, outline=[pj(*q) for q in out], h=14.3); o = B.origin; L = lambda x, y: (pj(x, y) - o) / S8
    def seg(n, q, r): u, v = L(*q), L(*r); return SFrame(u, v - u, np.hypot(*(v - u)), n)
    F = {n: seg(n, q, r) for n, q, r in (('N', out[0], out[1]), ('NC', out[1], out[2]), ('M', out[2], out[3]), ('RC', out[3], out[4]), ('R', out[4], out[5]), ('EA', out[5], out[6]), ('B1', out[6], out[7]), ('B2', out[7], out[8]), ('B3', out[8], out[9]), ('B4', out[9], out[10]), ('B5', out[10], out[11]), ('B6', out[11], out[12]), ('B7', out[12], out[13]), ('WV', out[13], wp(WEND, .32)), ('WM', wp(WEND, .32), out[14]), ('WC', out[14], out[15]), ('WN', out[15], out[16]), ('CH', out[16], out[0]))}
    U = {n: seg(n, q, r) for n, q, r in (('DW', (-2.42, 2.6), (-2.80, 1.83)), ('DC', (-2.80, 1.83), (-.80, -.10)), ('DS', (-.80, -.10), (-.05, .32)), ('Nu', (-.05, .32), (2.5, .32)), ('WNu', wp(2.3), wp(0)), ('RF', (3.70, 1.02), (11.94, 1.02)), ('RW', wp(13.1, -.72), wp(3.5, -.72)), ('RN', (.2, .93), (3.6, .93)), ('RWN', wp(3.4, -.62), wp(.6, -.62)), ('RR', (12.3, 1.0), (15.82, 1.0)))}
    return B, F, U, L
def finishes8():
    K.material('Carve', 'limestone', (.63, .565, .445)); f = K.finish; f('Wall', 'render_smooth', (.80, .735, .585), flake=.004, brick=.02, under=(.62, .58, .50), soot=.26, streaks=.7, plinth=1.6, damp=.4, crack=.18, patches=.12, dirt=(.27, .235, .18), seed=21, atlas=(4096, 4096)); f('WallWest', 'render_smooth', (.80, .735, .585), flake=.008, brick=.02, under=(.60, .56, .49), soot=.32, streaks=.8, plinth=1.6, damp=.45, crack=.25, dirt=(.27, .235, .18), seed=23, atlas=(4096, 4096))
    f(T, 'limestone', (.765, .70, .56), soot=.42, streaks=.9, plinth=1., damp=.4, crack=.1, dirt=(.25, .21, .16), seed=25, atlas=(4096, 4096)); f('PlinthDark', 'render_smooth', (.115, .10, .09), soot=.3, streaks=.6, plinth=.8, damp=.5, crack=.2, dirt=(.36, .33, .28), seed=27, atlas=(2048, 1024))
    f('WallRear', 'render_coarse', (.70, .645, .53), flake=.05, soot=.45, streaks=.8, plinth=1.4, crack=.3, normal=False, seed=29, atlas=(4096, 2048))
G0, SC, FF, CT, FR, CO, EV = 1.35, 5.19, 5.40, 8.99, 9.33, 10.19, 10.53         # plinth top, string course, first floor wall, corbel table, frieze, cornice, eaves
def rust(ops, u0, u1, z0=G0, z1=SC, vl=.46, cnt=9, c=.40):
    """Bevelled horizontal bands with long wedge stones round the arches."""
    R = K.blocks(u0, u1, z0, z1, c, None, .055, .034)
    for o in ops:
        u, w = o.u, o.w
        for i in range(12):                                                                       # bands end in alternating long and short stones beside the openings
            z = z0 + (z1 - z0) / max(1, round((z1 - z0) / c)) * i
            if o.z - .1 < z + .2 < o.spring and i % 2: R += [(rect(u - w / 2 - .36, z + .02, u - w / 2 - .20, z + .38), 0.), (rect(u + w / 2 + .20, z + .02, u + w / 2 + .36, z + .38), 0.)]
        R += [(rect(u - w / 2 - .20, o.z, u + w / 2 + .20, o.spring), 0.)]
        R += K.voussoirs(Op(u, o.z, w + .40, o.h + .20, o.head), vl, cnt, .035, .034, key=.16)
    return R
def win8(G, o, lattice=False, curtain='sides', mat='Frame', open=0):
    """White casement with a transom, arched light split in two (or a gridded one in the middle axis)."""
    r = o.rise or .55; tz = o.h - r - .10 if o.head != 'flat' else o.h * .70; G.window(o, mat, leaves=2, bars=(2, 5) if lattice else (1, 1), transom=tz, top=(4, 2) if lattice else (2, 1), frame=.07, leaf=.055, curtain=curtain, depth=1.4, open=open, dirty=.25); n = -o.reveal + .09; G.run(o.u - o.w / 2, o.u + o.w / 2, o.z + tz - .05, A([(0, 0), (.02, .0), (.035, .05), (.05, .06), (.05, .09), (0, .10)]), mat, n=n, ends=('cut', 'cut'), drip=0); G.dentils(o.u - o.w / 2 + .03, o.u + o.w / 2 - .03, o.z + tz - .075, .022, .02, .016, .02, mat, n=n)
def hood8(G, o, crown=.52, r=.17):
    """Round hood moulding on two mask consoles with a leafy cartouche at the crown."""
    zs = o.spring; ro = o.w / 2 + .22; G.sweep(o.head_path, [(0, 0), (0, .035), (.05, .035), (.06, .055), (.11, .055), (.13, 0)], T); G.sweep(arc_path(o.u, zs, 2 * ro, ro, 26), [(-.04, 0), (-.04, .05), (.0, .07), (.03, .12), (.08, .13), (.10, .18), (.17, .20), (.19, .19), (.19, 0)], T)
    for sx in (-1, 1):
        x = o.u + sx * (ro + .06); G.bar(x - .13, zs - .06, x + .13, zs, 0, .20, T, .01); face(G, x, zs - .25, .05, .86, mat='Carve'); [leaf(G, x + sy * .07, zs - .38, .03, .24, .13, 180 - sy * 22, .5) for sy in (-1, 1)]; leaf(G, x, zs - .36, .06, .30, .15, 180, .5); volute(G, x - .08, zs - .10, .11, .05, -1, 1.4, .016, k=12); volute(G, x + .08, zs - .10, .11, .05, 1, 1.4, .016, k=12)
    z = zs + ro + .10; cartouche(G, o.u, z, .80, crown, .13, mat='Carve'); [leaf(G, o.u + sx * .20, z - .02, .12, .36, .15, sx * 78, .5) for sx in (-1, 1)]; [leaf(G, o.u + sx * .30, z - .12, .10, .26, .12, sx * 104, .5) for sx in (-1, 1)]
def sill8(G, o, w=None):
    """Ledge on two little consoles with a panelled apron and a stepped foot."""
    a = (w or o.w) / 2 + .24; u, z = o.u, o.z; G.run(u - a, u + a, z - .15, profile('string', .15, .17), T, drip=.9); G.wall((u - a + .10, z - .62, u + a - .10, z - .15), (), T, raised=[(rect(u - a + .32, z - .54, u + a - .32, z - .22), -.02)], n=.045, back=-.05)
    for sx in (-1, 1): console(G, u + sx * (a - .20), z - .15, .15, .40, .14); G.bar(u + sx * (a - .20) - .085, z - .66, u + sx * (a - .20) + .085, z - .56, 0, .07, T, .01); G.add(*extrude([(u + sx * (a - .20) - .085, z - .66), (u + sx * (a - .20), z - .74), (u + sx * (a - .20) + .085, z - .66)], 0, .055), T)
    G.bar(u - a + .30, z - .70, u + a - .30, z - .63, 0, .04, T, .006); G.bar(u - .24, z - .74, u + .24, z - .68, 0, .04, T, .006)
def corbels(G, f, skip=(), z=CT):
    """Battlement-like corbel table."""
    k = max(2, round(f.L / .27)); p = f.L / k; us = [p * (i + .5) for i in range(k) if not any(a < p * (i + .5) < b for a, b in skip)]; G.use(f).put(merge(moved(box(.165, .30, .13, .008), (0, -.15, .065)), moved(box(.165, .13, .19, .008), (0, -.065, .095))), T, [(u, z + .32, 0) for u in us])
    for a, b in K_gaps(0, f.L, skip): G.bar(a, z + .30, b, z + .345, 0, .20, T, .006)
def K_gaps(a, b, skip):
    r = []; x = a
    for s, e in sorted(skip): r += [(x, s)] if s > x + .02 else []; x = max(x, e)
    return r + ([(x, b)] if b > x + .02 else [])
def cornice8(G, fr, brackets=True, skip=()):
    G.wrap(fr, 9.78, A([(0, 0), (.03, .0), (.04, .05), (.06, .07), (.06, .10), (0, .10)]), T, closed=False, drip=0); G.wrap(fr, 10.13, A([(0, 0), (.10, 0), (.10, .03), (.40, .035), (.40, .13), (.42, .14), (.42, .17), (.44, .18), (.45, .24), (.49, .31), (.54, .35), (.54, .39), (0, .42)]), T, closed=False, drip=.9)
    for f in fr:
        if f.name in skip: continue
        G.use(f); s0, s1 = [.18 if m >= 0 else .40 for m in (f.m0, f.m1)]; L_ = f.L - s0 - s1
        if L_ < .05: continue
        for u in np.linspace(s0, f.L - s1, max(2, round(L_ / .44) + 1)): G.bar(u - .095, 9.97, u + .095, 10.13, 0, .30, T, .012); G.bar(u - .115, 10.095, u + .115, 10.135, 0, .34, T, .006); [G.put(_BS, T, (u + .035 * math.cos(e), 10.045 + .035 * math.sin(e), .30), None, (.022, .022, .018)) for e in np.arange(4) * 1.571]; knob(G, (u, 10.045, .31), .014)
def frieze8(G, f, carved=(), skip=()):
    """Sunken frieze panels, some with a cherub head between carved scrolls."""
    G.use(f)
    for a, b in carved:
        c = (a + b) / 2; G.bar(a, 9.40, b, 9.74, 0, .008, 'Carve', 0); G.sweep(rect(a, 9.40, b, 9.74), [(0, 0), (.0, .02), (.03, .03), (.05, 0)], T, closed=True); rinceau(G, a + .03, c - .16, 9.42, 9.72, .005, pitch=(b - a - .4) / 2, mat='Carve'); rinceau(G, c + .16, b - .03, 9.42, 9.72, .005, pitch=(b - a - .4) / 2, mat='Carve'); face(G, c, 9.56, .03, .95, mat='Carve'); [leaf(G, c + sx * .10, 9.62, .05, .24, .13, sx * 60, .5) for sx in (-1, 1)]; leaf(G, c, 9.44, .05, .22, .14, 180, .5); [leaf(G, c + .05 * sx, 9.70, .05, .16, .09, sx * 30, .6) for sx in (-1, 0, 1)]
    for a, b in K_gaps(.12, f.L - .12, [(a - .10, b + .10) for a, b in carved] + list(skip)):
        if b - a > .3: G.sweep(rect(a + .05, 9.43, b - .05, 9.72), [(0, 0), (0, .022), (.03, .03), (.05, .022), (.06, 0)], T, closed=True)
def wall8(G, f, ops, z1=EV, mat='Wall', z0=FF): G.use(f).wall((0, z0, f.L, z1), ops, mat, raised=joints(0, f.L, z0, CT, .36, .014, .008), back=-.3)
def finial8(G, x, y, z, h=2.55):
    """Zinc post with a scrolled iron cage and a long needle; z = its foot."""
    f = K.WORLD(); G.use(f)
    with G.at(x, z, -y): G.put(loft(np.stack([[(-a, q, -a), (a, q, -a), (a, q, a), (-a, q, a)] for a, q in ((.34, 0), (.24, .22), (.17, .46), (.15, .52))])), 'Lead2'); G.put(box(.40, .07, .40, .01), 'Lead2', (0, .54, 0)); G.put(box(.20, .56, .20, .015), 'Lead2', (0, .85, 0)); G.put(box(.30, .06, .30, .01), 'Lead2', [(0, 1.14, 0), (0, .98, 0)]); G.put(lathe([(.09, 1.16), (.05, 1.22), (.05, 1.30), (.09, 1.33), (.04, 1.38), (.06, 1.46), (.12, 1.56), (.13, 1.63), (.07, 1.70), (.05, 1.76), (.08, 1.79), (.03, 1.84), (.045, 1.92), (.022, 1.98), (.035, 2.04), (.015, 2.10), (.004, h)], 12), 'Lead2'); [G.tube(np.c_[(.13 + spiral(0, 0, .09, .02, 200, 1.4, 16)[:, 0]) * math.cos(a), 1.60 + spiral(0, 0, .09, .02, 200, 1.4, 16)[:, 1], (.13 + spiral(0, 0, .09, .02, 200, 1.4, 16)[:, 0]) * math.sin(a)], .011, 'Iron', 5) for a in np.arange(6) * TAU / 6]
def cresting(G, f, z, h=.46):
    """Iron ridge cresting: quatrefoils and ovals between two rails."""
    p = .50; k = round(f.L / p); p = f.L / k; m = h / 2; e = np.linspace(0, TAU, 17); q = np.c_[.105 * np.cos(e) * (1 + .35 * np.cos(4 * e)), .105 * np.sin(e) * (1 + .35 * np.cos(4 * e))]
    S = [(q + [p * .25, m], .030), (np.c_[p * .75 + .115 * np.cos(e), m + .085 * np.sin(e)], .030), ([(p * .75 - .115, m), (p * .75 - .165, m + .05), (p * .75 - .165, m + .13)], .024), ([(p * .75 + .115, m), (p * .75 + .165, m + .05), (p * .75 + .165, m + .13)], .024), ([(p * .75 - .115, m), (p * .75 - .165, m - .05), (p * .75 - .165, m - .13)], .024), ([(p * .75 + .115, m), (p * .75 + .165, m - .05), (p * .75 + .165, m - .13)], .024), ([(p * .25, m + .13), (p * .25, h)], .028), ([(p * .25, 0), (p * .25, m - .13)], .028)]
    G.use(f).put(merge(*[tube(np.c_[A(a), np.zeros(len(a))], 0, wh=(w, .03)) for a, w in S]), 'Lead2', [(p * i, z, 0) for i in range(k)]); G.bar(0, z - .02, f.L, z + .035, -.03, .03, 'Lead2', .005); G.bar(0, z + h - .04, f.L, z + h, -.035, .035, 'Lead2', .006); G.put(box(.045, h + .10, .06, .005), 'Lead2', [(p * i, z + h / 2 + .04, 0) for i in range(0, k + 1, 2)])
def zdormer(G, u, z, n=0.):
    """Ornate zinc dormer: pediment, shell top, side scrolls with balls and two little obelisks. z = foot."""
    m = 'Lead2'
    with G.at(u, z, n):
        o = Op(0, .20, .50, .86, reveal=.10); G.wall((-.36, 0, .36, 1.12), [o], m, back=-.2); G.window(o, m, leaves=1, bars=(1, 1), frame=.035, leaf=.03, curtain='none', depth=.6, dirty=.7); G.sweep(o.head_path, [(0, 0), (0, .03), (.06, .03), (.07, 0)], m); G.bar(-.62, -.08, .62, .10, -.4, .14, m, .01); G.bar(-.56, .10, .56, .15, -.3, .10, m, .01)
        G.run(-.36, .36, 1.08, profile('cornice', .17, .13), m, back=-1.2, drip=0); G.add(*extrude([(-.36, 1.24), (.36, 1.24), (.0, 1.62)], -1.2, .05), m)
        for sx in (-1, 1): G.add(*tube([(sx * .50, 1.25, .12), (0, 1.70, .12)], 0, wh=(.09, .10)), m); G.add(*tube([(sx * .47, 1.23, .06), (0, 1.62, .06)], 0, wh=(.05, .16)), m)
        G.bar(-.20, 1.66, .20, 2.02, -.10, .10, m, .01); G.bar(-.27, 1.98, .27, 2.05, -.12, .13, m, .008); a = np.linspace(0, math.pi, 17); G.add(*extrude(np.c_[.22 * np.cos(a), 2.05 + .22 * np.sin(a)], -.10, .10), m); G.sweep(arc_path(0, 2.05, .44, .22, 16), [(-.03, .10), (-.03, .13), (.02, .13), (.02, .10)], m); [G.put(_BL, m, (.10 * math.cos(rad(t)), 2.07 + .10 * math.sin(rad(t)), .10), ('n', t - 90), (.028, .085, .03)) for t in (20, 55, 90, 125, 160)]; G.put(lathe([(.04, 2.27), (.05, 2.30), (.02, 2.34), (.03, 2.40), (.003, 2.62)], 8), m)
        for sx in (-1, 1):
            t = np.linspace(0, 1, 13); G.add(*tube(np.c_[sx * (.40 + .16 * t ** 2 + .05 * np.sin(t * TAU)), 1.02 - .74 * t, np.full(13, .02)], 0, wh=(.09, .16)), m); volute(G, sx * .54, .27, .10, .10, sx, 1.5, .026, m, k=14); G.put(lathe([(0, -.09), (.065, -.065), (.09, 0), (.065, .065), (0, .09)], 12), m, (sx * .56, .24, .06)); volute(G, sx * .43, .98, .10, .06, sx, 1.4, .02, m, k=12)
            G.put(merge(moved(box(.13, .10, .13, .005), (0, .05, 0)), moved(loft(np.stack([[(-a_, q, -a_), (a_, q, -a_), (a_, q, a_), (-a_, q, a_)] for a_, q in ((.05, .10), (.055, .14), (.012, .44))])), (0, 0, 0))), m, (sx * .46, 1.25, .04))
        side_walls(G, [(.36, 0), (.36, 1.12)], 1.3, m); side_walls(G, [(-.36, 1.12), (-.36, 0)], 1.3, m)
def obelisk(G, u, z, n, h=1.05, mat=T):
    with G.at(u, z, n, None, h): G.put(box(.26, .16, .26, .01), mat, (0, .08, 0)); G.put(box(.20, .14, .20, .01), mat, (0, .22, 0)); G.put(box(.28, .05, .28, .01), mat, (0, .31, 0)); G.put(lathe([(.08, .33), (.12, .38), (.08, .43), (.10, .46)], 12), mat); G.put(loft(np.stack([[(-a, q, -a), (a, q, -a), (a, q, a), (-a, q, a)] for a, q in ((.10, .46), (.115, .52), (.05, .92), (.07, .93), (.004, 1.0))])), mat)
def pipe8(G, f, u, z0, z1, n=.12): G.use(f).downpipe(u, z0, z1, n, .055, 'PipeCream', clips=1.7)
def bellied_rail(G, P, z, h=.98):
    """Curved balcony railing: big C-scrolls, ovals and a shell in the middle, swelling outwards. P = path (u, n)."""
    P = A(P); d = np.diff(P, axis=0); L = np.hypot(*d.T); d /= L[:, None]; cum = np.r_[0, np.cumsum(L)]; tot = cum[-1]; o = np.c_[-d[:, 1], d[:, 0]]
    def at(s, y):
        i = int(np.clip(np.searchsorted(cum, s) - 1, 0, len(L) - 1)); q = P[i] + d[i] * (s - cum[i]); bl = .17 * math.sin(math.pi * min(max((h - y) / h, 0), 1) ** .8) ** 1.2; c = o[i].copy()
        for j, w in ((i - 1, s - cum[i]), (i + 1, cum[i + 1] - s)):
            if 0 <= j < len(L) and w < .25: c = c + o[j] * (.5 - 2 * w)
        c /= np.hypot(*c); return (q[0] + c[0] * bl, z + y, q[1] + c[1] * bl)
    S = [([(tot * i / 60, y) for i in range(61)], w) for y, w in ((h, .042), (h - .17, .018), (.05, .026))]; k = max(3, round(tot / .62)); k += 1 - k % 2; p = tot / k
    for i in range(k):
        c = p * (i + .5); mid = i == k // 2
        for sg in (-1, 1):
            t = np.linspace(0, 1, 16); S += [(np.r_[spiral(c + sg * .13, .30, .035, .12, 0, 1.25 * sg, 16), [(c + sg * (.13 + .10 * q), .42 + .20 * q) for q in (.4, .8)], spiral(c + sg * .17, .66, .10, .025, 200 if sg > 0 else -20, -1.3 * sg, 16)], .018)]; S += [(np.c_[c + sg * (p * .5 - .02 - .10 * np.sin(t * math.pi)), .06 + .72 * t], .016), (spiral(c + sg * p * .33, .14, .075, .02, 90, 1.4 * sg, 14), .014), (spiral(c + sg * p * .28, h - .085, .055, .015, 90, 1.3 * sg, 12), .013)]
        S += [(np.c_[c + .13 * np.cos(np.linspace(0, TAU, 17)), h - .20 + .045 * np.sin(np.linspace(0, TAU, 17))], .014)]
        S += [([(c + .012 * math.sin(rad(a)), .20), (c + .17 * math.sin(rad(a)), .20 + .30 * math.cos(rad(a)) + .04)], .013) for a in ((-62, -40, -20, 0, 20, 40, 62) if mid or i % 2 == 0 else (-30, 0, 30))]
    strokes(G, [(np.clip(A(q), [0, 0], [tot, h]), w) for q, w in S], at, 'Iron', .014); [G.tube([at(cum[i], y) for y in np.linspace(0, h, 8)], .016, 'Iron', 6) for i in range(len(cum))]
def portal8(G, f):
    """Carved entrance: fluted side pilasters, basket arch, blank cartouche, canopy with two urns, oval window in a wreath of wedge stones above."""
    G.use(f); c = 1.60; o = Op(c, .10, 1.38, 2.86, 'segment', rise=.40, reveal=.62); ov = Op(c, 3.78, .90, .62, 'circle', reveal=.28); return o, ov
def portal_parts8(G, f, o, ov):
    G.use(f); c = o.u; G.sweep(o.head_path, [(0, -.3), (0, .03), (.06, .05), (.08, .09), (.15, .10), (.17, .06), (.21, .06)], T); n = -.42; tz = 2.02; zt = o.z + tz; G.sweep(o.head_path, [(-.07, n - .06), (-.07, n + .04), (0, n + .04)], 'Door8'); G.bar(c - .69, zt - .02, c + .69, zt + .11, n - .05, n + .08, 'Door8', .012); G.dentils(c - .62, c + .62, zt - .05, .035, .03, .02, .05, 'Door8', n=n)
    G.wall(K.clip(K.inset(o.poly, .06), 1, zt + .11, 1), [Op(c, zt + .20, .86, .46, 'circle', reveal=.03)], 'Door8', n=n, back=n - .05); G._pane(circle(c, zt + .43, .43, 28, .23), n - .02, 'Glass'); G.sweep(circle(c, zt + .43, .43, 32, .23), [(0, n), (.0, n + .03), (.03, n + .04), (.05, n)], 'Door8', closed=True); G.room(Op(o.u, o.z, o.w, o.h, reveal=.62), False, 2., 'none', n - .1)
    for sx in (-1, 1):
        x0, x1 = sorted((c + sx * .02, c + sx * .64)); m = (x0 + x1) / 2; g = Op(m, o.z + .92, .34, .86, pts=circle(m, o.z + 1.35, .16, 28, .43), reveal=.03); G.wall((x0, o.z, x1, zt), [g], 'Door8', n=n, back=n - .05, raised=[(rect(x0 + .07, o.z + .12, x1 - .07, o.z + .72), -.016), (rect(x0 + .12, o.z + .17, x1 - .12, o.z + .67), .004)])
        G.sweep(g.poly, [(0, n), (0, n + .03), (.03, n + .045), (.05, n + .02), (.055, n)], 'Door8', closed=True); G._pane(g.poly, n - .025, 'Glass'); G.sweep([(m + .19, o.z + .42), (m, o.z + .62), (m - .19, o.z + .42), (m, o.z + .22)], [(-.02, n), (-.02, n + .03), (.02, n + .03), (.02, n)], 'Door8', closed=True); G.rosette(m, o.z + .42, .07, n + .01, 6, 'Door8'); [leaf(G, m + sy * .15, o.z + 1.84, n + .01, .16, .10, sy * 70, .5, 'Door8', 3, 5, 3) for sy in (-1, 1)]
        strokes(G, [([(m, o.z + .95), (m, o.z + 1.76)], .012)] + [(spiral(m + sy * .07, o.z + y, .06, .015, 90, 1.4 * sy, 14), .010) for sy in (-1, 1) for y in (1.12, 1.35, 1.58)], lambda s, z: (s, z, n + .005), 'Iron', .010)
        x = c + sx * .97; G.bar(x - .19, G0 - .02, x + .19, G0 + .28, 0, .22, T, .012); G.wall((x - .15, G0 + .28, x + .15, 2.86), (), T, n=.15, back=0, raised=[(rect(x - .15, G0 + .28, x + .15, 2.86), 0)] + [(rect(x - .11 + .055 * i, G0 + .36, x - .08 + .055 * i, 2.60), -.018) for i in range(5)]); G.bar(x - .19, 0, x + .19, G0 - .02, 0, .24, 'PlinthDark', .01); console(G, x, 3.20, .30, .42, .34); leaf(G, x, 2.62, .15, .22, .20, 0, .5)
        G.put(lathe([(.10, 0), (.12, .05), (.07, .10), (.06, .15), (.13, .25), (.165, .36), (.15, .46), (.09, .52), (.12, .56), (.07, .62), (.03, .70), (0, .74)], 16), T, (c + sx * .86, 3.40, .20)); lumps(G, [(c + sx * .86 + .13 * math.sin(a), 3.72, .20 + .13 * math.cos(a)) for a in np.linspace(-1.5, 1.5, 7)], .045)
    G.run(c - 1.02, c + 1.02, 3.20, profile('cornice', .20, .30), T, n=.10, drip=1.); G.wall((c - .84, 2.96, c + .84, 3.20), (), T, n=.10, back=0); cartouche(G, c, 3.06, .62, .40, .12, mat='Carve'); [leaf(G, c + sx * .30, 3.04, .11, .36, .14, sx * 84, .5) for sx in (-1, 1)]; [leaf(G, c + sx * .56, 2.96, .11, .28, .13, sx * 112, .5) for sx in (-1, 1)]
    G.window(ov, 'Iron', leaves=1, bars=(1, 1), frame=.04, leaf=.03, curtain='none', dirty=.8, depth=1.); G.sweep(ov.poly, [(0, 0), (0, .03), (.05, .045), (.08, .10), (.13, .10), (.16, .05), (.19, .045), (.20, 0)], T, closed=True); G.put(box(1.7, .12, .75, .015), 'Step', (c, .05, .30))
def sabba(path):
    K.clear(); materials(); finishes8(); B, F, U, L = site8(); G = K.Geo('no8_sabba', B, seed=8); M = F['M']
    # ---- dark ribbed plinth
    def plinth(f, gaps=()):
        G.use(f)
        for a, b in K_gaps(0, f.L, gaps): G.wall((a, 0, b, G0 - .06), (), 'PlinthDark', n=.05, raised=K.blocks(a, b, .06, G0 - .08, .115, None, .036, .022), back=-.1); G.run(a, b, G0 - .08, A([(0, 0), (.09, 0), (.09, .05), (.05, .10), (0, .11)]), 'PlinthDark', ends=('cut', 'cut'))
    for n in ('N', 'NC'): plinth(F[n])
    for n in ('WM', 'WC', 'WN', 'CH'): G.use(F[n]).wall((0, 0, F[n].L, G0), (), 'Wall' if n == 'CH' else 'WallWest', n=.05, back=-.1, raised=K.blocks(0, F[n].L, .02, G0 - .08, .42, None, .03, .015)); G.run(0, F[n].L, G0 - .06, A([(0, 0), (.08, 0), (.07, .05), (0, .07)]), T, ends=('cut', 'cut'), drip=.3)
    SH = [(3.06, 10.14)]; plinth(M, [(.42, 2.78)] + SH); F['N'].mark('scribble', 1.9, .4, .5, .35, (.42, .42, .40), .5, 'PlinthDark').mark('scribble', .7, .5, .35, .25, (.36, .40, .38), .5, 'PlinthDark')
    # ---- ground floor
    f = F['CH']; c = f.L / 2; gc = Op(c, 2.24, .95, 1.95, 'arch', reveal=.22); wn = F['N']; gn = Op(2.02, 2.26, .90, 1.93, 'arch', reveal=.22); door, oval = portal8(G, M)
    a2, a3, a4 = Op(5.22, 2.9, 1.53, 1.66, 'arch', reveal=.24), Op(8.90, 2.92, 1.05, 1.42, 'arch', reveal=.24), Op(1.0, 3.06, .90, 1.24, 'arch', reveal=.24)
    f = F['CH']; G.use(f).wall((0, G0, f.L, SC), [gc], 'Wall', raised=rust([gc], 0, f.L), back=-.3); win8(G, gc); f = wn; G.use(f).wall((0, G0, f.L, SC), [gn], 'Wall', raised=rust([gn], 0, f.L), back=-.3); win8(G, gn)
    for f, o in ((F['CH'], gc), (wn, gn)):
        G.use(f); G.sweep(o.head_path, [(0, 0), (0, .04), (.05, .05), (.09, .05), (.12, .02), (.14, 0)], T); G.run(o.u - .74, o.u + .74, o.z - .16, profile('string', .16, .13), T, drip=.9); G.wall((o.u - .66, G0, o.u + .66, o.z - .16), (), 'Wall', n=.05, back=0, raised=[(rect(o.u - .44, G0 + .14, o.u + .44, o.z - .28), -.025)])
    G.use(wn); G.bar(.16, 2.12, 1.14, 2.15, .03, .42, 'Gutter8', .005); [G.tube([(x, 1.75, .04), (x, 2.12, .38)], .010, 'Gutter8') for x in (.25, 1.05)]; G.bar(.40, 3.04, .82, 3.16, .03, .055, 'Plaque', .01); [volute(G, .61 + sx * .24, 3.10, .04, .05, sx, 1.4, .012, 'Plaque', k=10) for sx in (-1, 1)]
    holes = [Op(4.85, 0.02, 3.55, 2.04, reveal=.35), Op(8.52, 0.02, 3.20, 1.90, reveal=.35)]
    G.use(M).wall((0, 0, M.L, SC), [door, oval, a2, a3] + holes, 'Wall', raised=[r for r in rust([a2, a3], 0, M.L, 1.35) ] + [(rect(.30, G0, 2.90, 3.42), 0.), (circle(1.6, 4.09, .92, 30, .78), 0.)] + ring_stones(1.6, 4.09, .66, .52, .40), back=-.3); portal_parts8(G, M, door, oval)
    for o, k in ((a2, 9), (a3, 6)): win8(G, o, curtain='none'); G.sweep(o.head_path, [(0, 0), (0, .04), (.05, .05), (.09, .05), (.12, .02), (.14, 0)], T); [G.tube([(o.u - o.w / 2 + o.w * i / k, o.z, -.09), (o.u - o.w / 2 + o.w * i / k, o.z + o.h - (o.w / 2 - math.sqrt(max(0, (o.w / 2) ** 2 - (o.w / 2 - o.w * i / k) ** 2))) - .02, -.09)], .010, 'White', 6) for i in range(1, k)]; G.bar(o.u - o.w / 2, o.z + .78, o.u + o.w / 2, o.z + .81, -.11, -.085, 'White', 0)
    f = F['NC']; G.use(f).wall((0, G0, f.L, EV), (), 'Wall'); f = F['RC']; G.use(f).wall((0, 0, f.L, EV), (), 'Wall'); f = F['R']; G.use(f); s3 = Op(1.42, .02, 2.30, 1.96, reveal=.35); G.wall((0, 0, f.L, SC), [a4, s3], 'Wall', raised=rust([a4], 0, f.L), back=-.3); win8(G, a4, mat='FrameBrown'); G.sweep(a4.head_path, [(0, 0), (0, .04), (.05, .05), (.09, .05), (.12, .02), (.14, 0)], T)
    shops8(G, M, F['R'], holes, s3)
    # ---- string course
    sp = A([(0, 0), (.04, .0), (.05, .05), (.09, .07), (.13, .10), (.13, .17), (0, .21)]); mitre([F['WM'], F['WC'], F['WN']]); G.wrap([F['WM'], F['WC'], F['WN']], SC, sp, T, closed=False, drip=.7); lst = [F[k] for k in ('N', 'NC', 'M', 'RC', 'R')]; mitre(lst); G.wrap(lst, SC, sp, T, closed=False, drip=.7)
    # ---- first floor of the front
    w1, w2, w3 = Op(1.51, 6.36, .86, 1.96, 'arch', reveal=.22), Op(5.22, 6.36, 1.28, 2.21, 'arch', reveal=.22), Op(8.93, 6.36, .86, 1.96, 'arch', reveal=.22); wall8(G, M, [w1, w2, w3]); G.use(M)
    for o, l in ((w1, 0), (w2, 1), (w3, 0)): win8(G, o, bool(l), 'sheer'); hood8(G, o, .54 if not l else .40); sill8(G, o)
    pn = (4.50, 5.94); G.wall((pn[0], 8.80, pn[1], 9.84), (), T, n=.02, back=0); G.bar(pn[0] + .04, 8.84, pn[1] - .04, 9.80, 0, .026, 'Carve', 0); G.sweep(rect(pn[0], 8.80, pn[1], 9.84), [(0, 0), (0, .05), (.04, .06), (.07, .02)], T, closed=True)
    for z0, z1 in ((8.86, 9.32), (9.32, 9.80)): rinceau(G, pn[0] + .06, 5.02, z0, z1, .025, pitch=.45, mat='Carve'); rinceau(G, 5.42, pn[1] - .06, z0, z1, .025, pitch=.45, mat='Carve')
    cartouche(G, 5.22, 9.34, .74, 1.12, .06, mat='Carve'); lumps(G, [(5.22 + G.rng.uniform(-.3, .3), 9.9 + G.rng.uniform(-.06, .04), .08) for _ in range(9)], .05); f = U['Nu']; wall8(G, f, [Op(1.19, 6.37, .78, 1.70, reveal=.22)]); o = Op(1.19, 6.37, .78, 1.70, reveal=.22); flat_window8(G, f, o)
    f = F['R']; o = Op(1.19, 6.38, 1.09, 1.82, reveal=.24); wall8(G, f, [o]); G.use(f).window(o, 'FrameBrown', leaves=2, bars=(1, 1), transom=1.18, top=(1, 1), curtain='none'); G.run(.55, 1.83, 6.22, profile('string', .15, .16), T, drip=1.); G.surround(o, .10, .025, 'Wall')
    # ---- west side
    f = U['WNu']; o = Op(1.35, 6.37, .78, 1.70, reveal=.22); f.L > 0; wall8(G, f, [o], mat='WallWest'); flat_window8(G, f, o); f = F['WN']; o = Op(1.35, 2.26, .80, 1.93, 'arch', reveal=.22); G.use(f).wall((0, G0, f.L, SC), [o], 'WallWest', raised=rust([o], 0, f.L), back=-.3); win8(G, o); G.sweep(o.head_path, [(0, 0), (0, .04), (.05, .05), (.09, .05), (.12, .02), (.14, 0)], T); f = F['WC']; G.use(f).wall((0, G0, f.L, EV), (), 'WallWest')
    f = F['WM']; us = [f.L - 8.95, f.L - 5.35, f.L - 1.75]; gs = [Op(u, 2.26, 1.0, 2.10, 'arch', reveal=.22) for u in us]; ws = [Op(u, 6.36, .90, 1.98, 'arch', reveal=.22) for u in us]; G.use(f).wall((0, G0, f.L, SC), gs, 'WallWest', raised=rust(gs, 0, f.L), back=-.3); wall8(G, f, ws, mat='WallWest')
    for o in gs: G.use(f); win8(G, o); G.sweep(o.head_path, [(0, 0), (0, .04), (.05, .05), (.09, .05), (.12, .02), (.14, 0)], T); G.run(o.u - .74, o.u + .74, o.z - .16, profile('string', .16, .13), T, drip=.9)
    for o in ws: win8(G, o); hood8(G, o); sill8(G, o)
    # ---- turret drum: corbelled base, balcony, wall, cherub frieze
    D = [U['DW'], U['DC'], U['DS']]; mitre([U['WNu']] + D + [U['Nu']]); wd = Op(1.39, 5.62, .96, 2.74, 'arch', reveal=.22); wall8(G, U['DW'], []); wall8(G, U['DC'], [wd], z0=5.40); wall8(G, U['DS'], []); f = U['DC']; G.use(f); win8(G, wd, curtain='sheer'); hood8(G, wd, .58)
    G.wrap(D, 5.14, A([(-.45, 0), (.0, .0), (.02, .06), (.08, .10), (.10, .18), (.10, .26), (.0, .30)]), T, closed=False, drip=.6); wp_ = K.WORLD(); G.use(wp_); q0, q1 = L(-.66, .26), L(-2.38, 2.0)
    for q in (q0, q1): G.put(lathe([(.0, 4.12), (.13, 4.20), (.17, 4.32), (.12, 4.36), (.22, 4.55), (.44, 4.82), (.52, 4.92), (.46, 4.96), (.56, 5.05), (.56, 5.16), (0, 5.17)], 8), T, (q[0], 0, -q[1]), ('z', 22.5))
    G.use(F['CH']); cc = F['CH'].L / 2; [G.put(lathe([(0, -.22), (.12, -.22), (.16, -.20), (.16, -.12), (.13, -.10), (.13, .10), (.16, .12), (.16, .20), (.12, .22), (0, .22)], 18), T, (cc + sx * .92, 4.92, .22), ('n', 90)) for sx in (-1, 1)]; [G.bar(cc + sx * .92 - .20, 5.05, cc + sx * .92 + .20, 5.18, 0, .62, T, .015) for sx in (-1, 1)]
    G.use(f); plan(G, [(-.02, .0), (-.02, .62), (.18, .82), (2.60, .82), (2.80, .62), (2.80, 0)], 5.40, [(0, 0), (.03, .02), (.03, .08), (.07, .10), (.09, .16), (.09, .20), (0, .22)], T, drip=.9); lid(G, [(-.02, 0), (-.02, .62), (.18, .82), (2.60, .82), (2.80, .62), (2.80, 0)], 5.615, 'Step'); lid(G, [(-.02, 0), (-.02, .62), (.18, .82), (2.60, .82), (2.80, .62), (2.80, 0)], 5.405, T, up=False); bellied_rail(G, [(.03, .02), (.03, .60), (.20, .77), (2.58, .77), (2.75, .60), (2.75, .02)], 5.62)
    G.wrap(D, 8.94, A([(0, 0), (.03, .0), (.04, .05), (.08, .07), (.09, .12), (.06, .15), (0, .19)]), T, closed=False, drip=.5); frieze8(G, U['DC'], [(.42, 2.36)]); f.drip(.2, 2.6, 9.0, .9, .5)
    # ---- corbel table, frieze, cornice
    corbels(G, M, [(4.42, 6.02)]); corbels(G, F['R']); corbels(G, U['Nu']); corbels(G, F['WM']); corbels(G, U['WNu']); frieze8(G, M, [(.68, 2.34), (8.10, 9.76)], [(4.42, 6.02)]); frieze8(G, F['R']); frieze8(G, U['Nu']); frieze8(G, F['WM'], [(u - .83, u + .83) for u in us]); frieze8(G, U['WNu'])
    allc = [F['WM'], F['WC'], U['WNu']] + D + [U['Nu'], F['NC'], M, F['RC'], F['R']]; mitre(allc); cornice8(G, allc, skip=('DC', 'DW', 'NC', 'RC', 'WC')); G.use(U['DC']); G.dentils(1.62, 2.10, 9.99, .11, .055, .04, .16, T); G.dentils(2.42, 2.74, 9.99, .11, .055, .04, .16, T); G.use(U['DS']).dentils(.05, .5, 9.99, .11, .055, .04, .16, T)
    for lst in ([F['WM'], F['WC'], U['WNu']], [U['Nu'], F['NC'], M, F['RC'], F['R']]):
        mitre(lst); r = .10; a = np.radians(np.linspace(180, 360, 9)); G.wrap(lst, EV + .13, np.r_[np.c_[.50 + r + r * np.cos(a), r * np.sin(a)], [(.50 + 2 * r - .01, .01)], np.c_[.50 + r + (r - .01) * np.cos(a), (r - .01) * np.sin(a)][::-1]], 'Gutter8', closed=False, drip=0); G.wrap(lst, EV + .01, A([(-.4, 0), (.53, 0), (.53, .03), (-.4, .10)]), 'Lead2', closed=False, drip=0)
    turret8(G, U, L); roofs8(G, F, U, L)
    # ---- pipes, cables, air conditioners, boxes
    pipe8(G, wn, wn.L - .14, .2, 9.95, .13); pipe8(G, F['R'], F['R'].L - .16, 3.1, 9.95); pipe8(G, F['WN'], .16, .2, 9.95); G.use(M); G.ac_unit(7.54, 4.22, .03, .76, .56, pipe=(8.1, 4.95)); G.ac_unit(10.16, 4.24, .03, .78, .56, pipe=(9.7, 4.95)); G.bar(.10, 1.50, .36, 2.0, .03, .17, 'BoxGrey', .01); G.bar(.04, .06, .40, 1.20, .07, .26, 'BoxGrey', .01); G.use(wn); G.bar(2.62, .95, 2.92, 1.50, .07, .24, 'BoxGrey', .01); G.tube([(2.78, .95, .14), (2.80, .5, .13), (2.74, .05, .14)], .02, 'Cable'); G.tube([(2.86, 1.5, .1), (2.86, 2.1, .06)], .015, 'Cable')
    G.use(M).cable([(.05, 5.62, .10), (3.2, 5.60, .04), (6.4, 5.62, .04), (10.6, 5.60, .06)], .010, .008); G.cable([(.05, 5.68, .10), (4.0, 5.65, .04), (10.6, 5.67, .06)], .007, .010); G.use(U['Nu']).cable([(.0, 5.95, .05), (1.2, 5.72, .03), (2.55, 5.62, .10)], .009, .01); G.use(F['R']).cable([(0, 5.60, .06), (2.6, 5.66, .06)], .010, .01)
    M.mark('stain', 5.2, 4.6, 3.0, .6, None, .5).mark('flake', 3.5, 3.05, 1.0, .35).mark('flake', .35, 2.6, .35, .5).mark('flake', 2.75, 2.2, .3, .6).mark('patch', 7.2, 6.8, 1.0, .8, (.84, .78, .64), .5); F['R'].mark('stain', 1.2, 5.3, 1.6, .9, None, .6); wn.mark('flake', .3, 1.5, .5, .4)
    rear8(G, F, L); return G.export(path)
def ring_stones(u, z, a, b, l, n=16):
    """Wedge stones round an oval opening."""
    R = []
    for i in range(n):
        t0, t1 = TAU * (i + .10) / n, TAU * (i + .90) / n
        if math.sin((t0 + t1) / 2) < -.55: continue
        k = l + (.12 if i % 2 else 0); R.append((A([(u + (a + x) * math.cos(t), z + (b + x) * math.sin(t)) for x, t in ((0, t0), (0, t1), (k, t1), (k, t0))][::-1]), .034))
    return R
def flat_window8(G, f, o):
    G.use(f); win8(G, o, curtain='sheer'); G.sweep(o.head_path, [(0, 0), (0, .03), (.09, .03), (.11, .05), (.13, .05), (.14, 0)], T); u, z = o.u, o.z + o.h + .16; pr = A([(-.05, 0), (-.05, .06), (.0, .09), (.02, .14), (.08, .17), (.13, .20), (.13, 0)]); P = np.r_[[(u + .72, z + .10), (u + .42, z + .10)], arc_path(u, z + .10, .76, .38, 16)[1:-1], [(u - .42, z + .10), (u - .72, z + .10)]]; G.sweep(P, pr, T); cartouche(G, u, z + .16, .66, .52, .02, mat='Carve'); [leaf(G, u + sx * .18, z + .02, .02, .28, .13, sx * 80, .5) for sx in (-1, 1)]
    for sx in (-1, 1): console(G, u + sx * .57, z + .10, .17, .46, .16)
    sill8(G, o)
def shops8(G, M, R, holes, s3):
    """Three shop fronts as in 2023; every sign is blank."""
    G.use(M); a, b = holes; G.shopfront(a, 3, 1, .45, None, 'FrameBrown', post=.09, depth=2.6, lit=True); L_ = a.u - a.w / 2
    for i in range(4): G.put(box(.42, .38, .02, .004), 'SignBrown' if i % 2 else 'BoxGrey', (L_ + .30, .42 + i * .46, -.12))
    G.bar(3.00, 2.08, 6.80, 2.32, -.02, .72, 'SignBrown', .015); G.bar(3.00, 2.32, 6.80, 2.84, -.02, .50, 'SignRed', .015); G.bar(3.0, 2.84, 6.8, 2.88, -.02, .56, 'Gutter8', .006); [G.put(box(.10, .03, .16, .005), 'Lamp', (3.5 + .9 * i, 2.075, .45)) for i in range(4)]
    u0, u1 = 6.84, 10.18; G.bar(u0, 1.94, u1, 2.92, .02, .16, 'SignBlack', .008); G.bar(u0 + .10, 2.30, u1 - .10, 2.32, .155, .165, 'White', 0); G.bar(u0, 0, u0 + .12, 1.94, .0, .10, 'SignBlack', .006); G.bar(u1 - .10, 0, u1, 1.94, 0, .10, 'SignBlack', .006); m = 8.35
    for i in range(17): G.bar(6.98, .16 + i * .103, m, .25 + i * .103, -.20, -.16, 'SignBrown', .006)
    G.bar(6.94, .02, m + .04, .15, -.22, -.12, 'SignBlack', .006); G.bar(m, .02, m + .07, 1.94, -.25, -.10, 'SignBrown', .006); G.shopfront(Op((m + .07 + 10.08) / 2, .02, 10.08 - m - .07, 1.90, reveal=.30), 2, 1, .55, None, 'ShopFrame', post=.06, depth=2.6); G.bar(m + .15, .75, 9.2, .80, -1.0, -.45, 'SignBrown', .01)
    G.use(R); G.bar(-.42, 0, .27, 3.04, .02, .12, 'SignBlack', .006); G.bar(2.57, 0, 2.90, 3.04, .02, .12, 'SignBlack', .006); G.bar(-.42, 1.98, 2.90, 3.04, .02, .13, 'SignBlack', .006); G.bar(.52, 2.28, 2.26, 2.64, .12, .19, 'Sign', .008); G.shopfront(s3, 2, 0, .40, None, 'SteelShop', post=.05, depth=2.6, lit=True)
    for z in (.12, .52, .92, 1.32): G.bar(.02, z, .20, z + .34, .118, .13, 'BoxGrey', .004)
TROT = 9.; CUT = .318                                                                        # the turret stands 9 degrees off the street front; wide faces with round windows alternate with narrow plain ones
def octa(G, z, prof, mat):
    """Moulding round the turret: prof = (distance of the wide faces from the axis, z)."""
    k = math.radians(45 - TROT); R = []
    for h, dz in prof:
        q = A([(-(1 - CUT), -1), (1 - CUT, -1), (1, -(1 - CUT)), (1, 1 - CUT), (1 - CUT, 1), (-(1 - CUT), 1), (-1, 1 - CUT), (-1, -(1 - CUT))]) * h; R.append(np.c_[TCB[0] + q[:, 0] * math.cos(k) - q[:, 1] * math.sin(k), np.full(8, z + dz), -TCB[1] + q[:, 0] * math.sin(k) + q[:, 1] * math.cos(k)])
    V, F = loft(np.stack(R), closed=True, caps=False); G.use(K.WORLD()).add(V, F, mat)
TCB = None
def turret8(G, U, L):
    """Stone aedicule dormer on the balcony side, eight-sided drum, slate cap, crown moulding and spire."""
    global TCB
    TCB = L(*TC); octa(G, 10.45, [(1.03, 0), (1.03, 1.28), (1.07, 1.30), (1.07, 1.40), (1.03, 1.44), (1.03, 1.70)], 'Wall'); octa(G, 12.10, [(1.03, 0), (1.08, .02), (1.08, .10), (1.15, .18), (1.18, .30), (1.32, .36), (1.38, .50), (1.38, .55), (1.27, .60), (1.27, .70), (1.31, .76), (1.34, .84), (1.34, .90), (1.18, 1.0)], 'Lead'); z0, z1, r0, r1 = 13.05, 14.86, 1.25, .92; octa(G, z0, [(r0 - .02, 0), (r1 - .02, z1 - z0)], 'Gutter8'); w0 = K.WORLD()
    for i in range(8):
        wide = i % 2 == 0; ka = 1. if wide else math.sqrt(2) - CUT / math.sqrt(2); kw = 2 - 2 * CUT if wide else CUT * math.sqrt(2); G.use(w0)
        with G.at(TCB[0], 0, -TCB[1], ('z', -45 + TROT + 45 * i)):
            rows = 14
            for j in range(rows):
                t0, t1 = j / rows, (j + 1.12) / rows; ra, rb = r0 + (r1 - r0) * t0, r0 + (r1 - r0) * t1; wa, wb = ra * kw, rb * kw; n_ = 5 if wide else 2; za, zb = z0 + (z1 - z0) * t0, z0 + (z1 - z0) * min(t1, 1.0)
                for q in range(n_ + j % 2):
                    x0 = max(-.5, (q - .5 * (j % 2)) / n_ - .5); x1 = min(.5, (q + 1 - .5 * (j % 2)) / n_ - .5); g = .006
                    if x1 - x0 < .02: continue
                    na, nb = ra * ka + .022, rb * ka + .006; V = A([(x0 * wa + g, za, na), (x1 * wa - g, za, na), (x1 * wb - g, zb, nb), (x0 * wb + g, zb, nb), (x0 * wa + g, za, na - .02), (x1 * wa - g, za, na - .02)]); G.add(V, [np.array([[0, 1, 2, 3], [4, 5, 1, 0]])], ('Slate', 'SlateB', 'SlateC')[int(G.rng.integers(3))])
            for sx in (-1, 1): G.tube([(sx * r0 * kw / 2, z0, r0 * ka + .008), (sx * r1 * kw / 2, z1, r1 * ka + .008)], .014, 'Lead', 6)
            if wide:
                with G.at(0, 14.20, (r0 + (r1 - r0) * .63) * ka, ('u', -8)):
                    G.plate(circle(0, 0, .14, 20), .0, .07, 'Gutter8'); G.sweep(circle(0, 0, .14, 24), [(0, 0), (0, .13), (.03, .17), (.07, .16), (.10, .11), (.12, 0)], 'Lead', closed=True); G.sweep(arc_path(0, .02, .52, .24, 16), [(-.03, 0), (-.03, .20), (.03, .24), (.06, .22), (.07, 0)], 'Lead'); [volute(G, sx * .25, .0, .14, .07, sx, 1.4, .025, 'Lead', k=10) for sx in (-1, 1)]; [leaf(G, sx * .10, -.14, .06, .30, .14, 180 - sx * 24, .5, 'Lead', 2, 5, 3) for sx in (-1, 1)]; leaf(G, 0, -.16, .08, .42, .18, 180, .4, 'Lead', 3, 6, 3); knob(G, (0, -.52, .05), .04, 'Lead')
    octa(G, 14.80, [(.91, 0), (.92, .06), (.95, .10), (.95, .22), (.97, .26), (1.00, .40), (1.03, .42), (1.03, .54), (.97, .58), (.84, .66), (.36, .92), (.22, 1.0)], 'Lead'); G.use(w0)
    G.put(lathe([(.26, 0), (.26, .06), (.16, .12), (.12, .30), (.10, .46), (.16, .52), (.16, .58), (.09, .62), (.075, .80), (.115, .86), (.115, .92), (.06, .97), (.05, 1.12), (.08, 1.18), (.08, 1.24), (.035, 1.30), (.03, 1.50), (.05, 1.54), (.05, 1.58), (.012, 1.66), (.004, 1.80)], 12), 'Lead', (TCB[0], 15.70, -TCB[1])); f = U['DC']; G.use(f); c = 1.39; z = EV + .02
    # aedicule: base, arched window, broken eaves, gable with keystone, shell block, side scrolls, obelisks
    with G.at(0, 0, .10):
        G.wall((-.10, z, 2.88, z + .30), (), T, back=-.9); o = Op(c, z + .34, .54, 1.24, 'arch', reveal=.20); a = .72; za = z + 1.62; ap = z + 2.36; G.wall([(c - a, z + .30), (c + a, z + .30), (c + a, za), (c, ap), (c - a, za)], [o], 'Wall', back=-.3); G.window(o, 'Frame', leaves=1, bars=(1, 2), transom=.86, frame=.05, leaf=.04, curtain='none'); G.sweep(o.head_path, [(0, 0), (0, .05), (.05, .06), (.10, .06), (.12, 0)], T); side_walls(G, [(c + a, z), (c + a, za), (c, ap), (c - a, za), (c - a, z)], 1.6, 'Wall'); G.sill(o, .10, .09)
        gp = [(0, -1.5), (0, .10), (.03, .12), (.05, .18), (.10, .20), (.12, .27), (.17, .28), (.17, -1.5)]; G.sweep([(c + a + .24, za - .06), (c + a - .04, za - .06), (c, ap - .04), (c - a + .04, za - .06), (c - a - .24, za - .06)], gp, T); G.put(extrude([(-.09, 0), (.09, 0), (.15, .56), (-.15, .56)], 0, .20), T, (c, z + 1.56, 0)); [G.sweep([(c + sx * a, za - .30), (c + sx * a, za - .10)][:: 1 if sx > 0 else -1], [(0, 0), (0, .12), (.10, .12), (.10, 0)], T) for sx in (-1, 1)]
        G.bar(c - .24, ap - .02, c + .24, ap + .42, -.40, .12, T, .012); G.bar(c - .30, ap + .40, c + .30, ap + .47, -.45, .18, T, .01); q = np.linspace(0, math.pi, 17); G.add(*extrude(np.c_[c + .24 * np.cos(q), ap + .47 + .24 * np.sin(q)], -.40, .10), T); G.sweep(arc_path(c, ap + .47, .48, .24, 16), [(-.04, .10), (-.04, .14), (.03, .14), (.03, .08)], T); [G.put(_BL, T, (c + .11 * math.cos(rad(t)), ap + .49 + .11 * math.sin(rad(t)), .10), ('n', t - 90), (.030, .095, .035)) for t in (20, 55, 90, 125, 160)]
        for sx in (-1, 1): x = c + sx * (a + .14); e = np.linspace(0, 1, 15); G.add(*tube(np.c_[x + sx * (.02 + .10 * np.sin(e * TAU) + .10 * e), z + 1.42 - 1.02 * e, np.full(15, -.02)], 0, wh=(.13, .22)), T); volute(G, x + sx * .12, z + .46, .10, .13, sx, 1.6, .035); volute(G, x + sx * .02, z + 1.34, .10, .09, sx, 1.5, .028); leaf(G, x + sx * .06, z + .95, .09, .34, .16, 180, .4); obelisk(G, c + sx * 1.22, z + .30, -.18, 1.12); G.put(lathe([(.09, 0), (.12, .05), (.06, .10), (.13, .22), (.13, .30), (.05, .38), (0, .40)], 12), T, (c + sx * (a + .12), za + .10, -.12))
    f.drip(.6, 2.2, z + .3, .6, .6)
def roofs8(G, F, U, L):
    R = lambda *q: [L(*p) for p in q]; z = EV + .10; st = ((0, 0), (.30, .55), (.66, 1.45), (1.22, 2.98))
    W = lambda a, o: tuple(wp(a, o)); top = 13.60
    G.mansard(R((2.42, -.22), (13.22, -.22), (13.22, 9.5), (2.42, 9.5)), z, st, 'Silver', .78); G.mansard(R(W(2.25, .52), W(2.25, -6), W(14.5, -6), W(14.5, .52)), z, st, 'Silver', .78)
    low = ((0, 0), (.22, .55), (.60, 1.45), (.72, 1.52)); G.mansard(R((-.12, .12), (4.2, .12), (4.2, 9.), (-.12, 9.)), z - .05, low, 'Silver', .72, edges=[0]); G.mansard(R((12.4, .06), (15.80, .06), (15.80, 16.), (12.4, 16.)), z - .05, ((0, 0), (.25, .55), (.75, 1.45), (1.1, 2.1)), 'Silver', .72, edges=[0]); G.mansard(R(W(4.2, .20), W(4.2, -6), W(.35, -6), W(.35, .20)), z - .05, low, 'Silver', .72)
    mould = A([(0, 0), (.06, .02), (.10, .08), (.10, .14), (.03, .18), (.03, .27), (.09, .31), (.12, .38), (.12, .43), (-.10, .46)]); m2 = A([(0, 0), (.05, .0), (.09, .06), (.09, .13), (.02, .18), (.0, .42), (.07, .47), (.10, .55), (.10, .62), (-.25, .66)])
    for n in ('RF', 'RW'): f = U[n]; G.use(f).run(0, f.L, top - .10, mould, 'Silver', drip=0, back=-.3); cresting(G, f, 13.94, .50)
    for n in ('RN', 'RWN'): f = U[n]; G.use(f).run(0, f.L, 12.0, m2, 'Silver', drip=0, back=-.4)
    f = U['RR']; 
    for p in ((3.72, 1.14), (11.92, 1.14), tuple(wp(13.0, -.84)), tuple(wp(3.6, -.84))): q = L(*p); finial8(G, q[0], q[1], 13.60)
    M = F['M']; G.use(M); [zdormer(G, x - 2.5, 10.98, -.06) for x in (5.80, 9.68)]; G.use(F['WM']); [zdormer(G, F['WM'].L - x, 10.98, -.02) for x in (3.6, 7.2)]
    q = L(9.5, 1.6); w0 = K.WORLD(); G.use(w0); x, y = q[0], -q[1]; G.tube([(x, 13.9, y), (x, 15.75, y)], .018, 'Steel'); G.tube([(x - .75, 15.62, y), (x + .75, 15.72, y)], .010, 'Steel'); [G.tube([(x - .7 + .2 * i, 15.40 + .013 * i, y - .02), (x - .7 + .2 * i, 15.88 + .013 * i, y + .02)], .006, 'Steel', 5) for i in range(8)]
    q = L(13.9, 2.4); G.put(lathe([(.09, 0), (.09, .55), (.17, .58), (.17, .64), (.06, .70), (0, .71)], 14), 'Lead2', (q[0], 12.5, -q[1])); G.use(F['R'])
    with G.at(1.35, 11.35, -.34, ('u', -30)): G.bar(-.45, -.32, .45, .32, 0, .09, 'Lead2', .01); G._pane(rect(-.40, -.27, .40, .27), .095, 'Glass_Dirty')
    q = L(8.2, 7.); G.chimney(q[0], q[1], 13.4, 15.1, 1.2, .5, 'WallRear', 4); q = L(2.0, 12.5); G.chimney(q[0], q[1], 13.4, 15.0, .9, .5, 'WallRear', 3)
def rear8(G, F, L):
    """Loggia and timber veranda at the end of the west side (photo of 2023), and the plain rear (guessed)."""
    f = F['WV']; G.use(f); o = Op(f.L - 1.62, 1.35, 2.3, 3.0, 'arch', reveal=.35); G.wall((0, 0, f.L, SC), [o], 'WallWest', raised=rust([o], 0, f.L, vl=.42, cnt=9), back=-.35); G.room(o, False, 2.6, 'none'); G.balustrade((o.u - 1.15, o.u + 1.15, -.18), 1.35, .85, T, spacing=.22, pier=.2, pier_every=2.3); G.run(0, f.L, SC, A([(0, 0), (.13, .10), (.13, .17), (0, .21)]), T, ends=('return', 'cut')); z0, z1 = SC + .18, 8.75
    for x in np.linspace(.12, f.L - .12, 4): G.bar(x - .08, z0, x + .08, z1 - .35, -.20, -.04, 'FrameBrown', .01); [G.add(*tube([(x, z1 - .9, -.12), (x + sx * .45, z1 - .40, -.12)], 0, wh=(.08, .07)), 'FrameBrown') for sx in (-1, 1) if .1 < x + sx * .45 < f.L]
    G.bar(0, z1 - .42, f.L, z1 - .24, -.24, .02, 'FrameBrown', .01); G.railing((.12, f.L - .12, -.12), z0, .95, 'scroll', 'FrameBrown'); G.eaves(-.2, f.L, z1 - .24, .65, 'FrameBrown', .45); G.wall((0, z0, f.L, z1), [Op(1.2, z0 + .05, 1., 2.4, reveal=.2)], 'WallRear', n=-1.5); G.room(Op(1.2, z0 + .05, 1., 2.4, reveal=1.7), False, 1.5, 'none'); e = f.o + f.d * f.L; W = [tuple(L(*wp(a, o_))) for a, o_ in ((17.75, .95), (14.3, .95), (14.3, -2.6), (17.75, -2.6))]; G.xyz([(*W[0], 8.72), (*W[1], 8.72), (*W[2], 9.75), (*W[3], 9.75)], [[[3, 2, 1, 0]]], 'RoofRust'); G.xyz([(*W[0], 8.70), (*W[1], 8.70), (*W[2], 9.73), (*W[3], 9.73)], [[[0, 1, 2, 3]]], 'FrameBrown')
    q = [tuple(L(*wp(WEND, .32))), tuple(L(*wp(WEND, -6)))]; G.xyz([(*q[1], 8.3), (*q[0], 8.3), (*q[0], EV + .1), (*q[1], EV + .1)], [[[0, 1, 2, 3]]], 'WallRear')
    for n in ('EA', 'B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7'):
        f = F[n]; k = 0 if n in ('EA',) else max(1, round(f.L / 3.0)); ops = [Op(f.L * (i + .5) / k, zz, .95, 1.6, reveal=.18) for i in range(k) for zz in (1.7, 5.9)] if f.L > 1.8 else []; G.use(f).wall((0, 0, f.L, 9.0), ops, 'WallRear'); [G.window(o, 'Frame', leaves=2, bars=(1, 2), dirty=.4) for o in ops]
        if k: G.run(0, f.L, 8.88, profile('string', .2, .14), 'WallRear')
    p = [L(*q) for q in ((15.82, 15.8), (15.82, 26.4), (10.5, 26.4), (10.5, 21.3), (5.8, 21.3), (5.8, 22.4), (1.5, 22.4), (1.5, 20.2), (-4.2, 20.2), (-4.2, 15.8))]; t = tess(A(p)); G.xyz([(*q, 8.95) for q in p], [t], 'RoofRust'); a, b = L(15.82, 16.), L(-1.8, 16.); G.xyz([(*a, 8.8), (*b, 8.8), (*b, 13.6), (*a, 13.6)], [[[0, 1, 2, 3]]], 'WallRear'); a, b = L(15.82, .3), L(15.82, 16.); G.xyz([(*a, 8.8), (*b, 8.8), (*b, 12.6), (*a, 12.6)], [[[0, 1, 2, 3]]], 'WallRear')
    a = [L(*q) for q in ((3.6, 1.), (15., 1.), (15., 16.), (-1.6, 16.), (-1.6, 4.0), (3.6, 4.0))]; G.xyz([(*q, 13.0) for q in a[:0]], [], 'Silver') if False else None

# =================================================================== Bulevardul Dacia 37 (corner with Strada Stanislav Cihoschi)
def site37():
    scale_all(S8); c = K.City(); m = c.b[ID37]['p']; inv = lambda q: tuple((A(q) - A([12.02, 45.42])) / S8 + A([20.5, 0])); C2 = inv(m[2]); C3 = inv(m[1]); out = [(15.84, -.47), (20.5, -.47), C2, C3, (15.84, 26.4)]
    B = c.building(ID37, outline=[pj(*q) for q in out], h=11.45); o = B.origin; L = lambda x, y: (pj(x, y) - o) / S8; F = []
    for i in range(5): u, v = L(*out[i]), L(*out[(i + 1) % 5]); F.append(SFrame(u, v - u, np.hypot(*(v - u)), 'F%d' % i))
    return B, mitre(F, True), L
def window37(G, u, z, w=1.90, h=1.60, deep=.20):
    """Four-part brown timber window with small panes on top, in a wide flat rebate."""
    o = Op(u, z, w, h, reveal=deep); G.window(o, 'FrameBrown', leaves=4, bars=(1, 1), transom=h * .62, top=(8, 3), frame=.07, leaf=.05, dirty=.35, curtain='sheer'); return o
def balcony37(G, u, z, iron=True):
    """Shallow polygonal balcony with crumbling render and a low rusty rail; z = floor."""
    P = [(u - 1.36, 0), (u - 1.10, .72), (u + 1.10, .72), (u + 1.36, 0)]; plan(G, P, z - .20, [(-.35, -.12), (-.04, 0), (0, .02), (0, .72), (-.10, .72), (-.10, .20)], 'Render37', drip=1.); lid(G, [(u - 1.2, 0), (u - 1.0, .55), (u + 1.0, .55), (u + 1.2, 0)], z - .32, 'Render37', up=False); lid(G, P, z + .02, 'Step'); lid(G, [(p[0] * .985 + u * .015, p[1]) for p in P], z + .50, 'Render37')
    q = [(u - 1.33, .02), (u - 1.08, .67), (u + 1.08, .67), (u + 1.33, .02)]
    if iron: G.railing(q, z + .50, .17, 'diamond', 'IronRust', w=.24, posts=1.1)
def dacia37(path):
    K.clear(); materials(); f = K.finish; f('Wall', 'render_coarse', (.33, .285, .235), flake=.002, brick=.01, under=(.55, .49, .40), soot=.45, streaks=.9, plinth=.8, damp=.3, crack=.3, patches=1.2, dirt=(.20, .175, .15), seed=31, atlas=(4096, 4096)); f('Render37', 'render_coarse', (.56, .49, .40), flake=.22, brick=.05, under=(.62, .56, .47), soot=.5, streaks=1., plinth=0, crack=.4, seed=33, atlas=(2048, 1024)); f('WallRear', 'render_smooth', (.56, .53, .46), flake=.04, soot=.5, streaks=.8, plinth=1.2, crack=.3, normal=False, seed=35, atlas=(4096, 2048))
    B, F, L = site37(); G = K.Geo('dacia37', B, seed=37); f = F[0]; T0 = 10.95; Z = ((4.30, 1.66), (7.48, 1.60)); u = 2.25; G.use(f); ops = [Op(u, z, 1.90, h, reveal=.20) for z, h in Z]; shop = Op(2.42, .16, 3.90, 2.14, reveal=.45)
    G.wall((0, 0, f.L, T0), ops + [shop], 'Wall', raised=[(rect(u - 1.26, z - .30, u + 1.26, z + h + .06), -.05) for z, h in Z], back=-.3)
    for z, h in Z: window37(G, u, z, 1.90, h, .20); balcony37(G, u, z - 1.12 if z > 5 else z - 1.10); G.wall((u - 1.26, z + h + .06, u + 1.26, z + h + .12), (), 'Wall', n=.03, back=0)
    f.mark('flake', 4.35, 9.0, .55, .8, k=1).mark('flake', 4.5, 7.6, .25, .9).mark('stain', 2.2, 9.5, 4.2, 1.4, None, .6).mark('flake', .5, 5.2, .6, .5)
    G.bar(.02, 2.34, f.L + .1, 2.44, 0, .75, 'Gutter8', .01); V, Fc = loft(np.stack([[(.3, 3.05, .05), (f.L + .25, 3.05, .05)], [(.3, 2.48, .85), (f.L + .25, 2.48, .85)]]), closed=False, caps=False); G.add(V, Fc, 'AwnGlass'); G.bar(.3, 2.40, f.L + .25, 2.50, .82, .87, 'ShopFrame', .006); G.bar(.3, 3.0, f.L + .25, 3.08, .0, .08, 'ShopFrame', .006); k = 22
    for i in range(k): x = .3 + (f.L - .05) * (i + .5) / k; G.put(extrude([(-.10, 0), (0, -.13), (.10, 0)], -.004, .004), 'Iron', (x, 2.40, .85))
    for x in (.3, 1.7, 3.1, f.L + .2): G.tube([(x, 3.03, .05), (x, 2.48, .84)], .018, 'ShopFrame', 6)
    s0 = shop.u - shop.w / 2; [G.bar(s0 + i * .78 + .02, .18, s0 + i * .78 + .76, .24, -.42, -.36, 'ShopFrame', .004) for i in range(5)]; G.shopfront(shop, 5, 2, None, None, 'ShopFrame', post=.075, depth=3.); G.bar(-.02, 0, f.L, .16, -.05, .55, 'SignBrown', .012); G.bar(0, .16, .42, 2.34, .0, .06, 'SignBlack', .006); G.bar(4.42, .16, f.L, 2.34, 0, .06, 'SignBlack', .006)
    for i in range(6): x = .10 + .035 * i; G.cable([(x, T0 - .1 - .3 * i, .03 + .008 * i), (x + G.rng.uniform(-.06, .10), 7.5, .05), (x + G.rng.uniform(-.05, .16), 5.2, .05), (x + G.rng.uniform(-.05, .1), 3.1, .04)], .010 + .004 * (i % 2), .006)
    G.tube([(4.10, 6.5, .05), (4.08, 5.6, .05), (4.10, 4.5, .05)], .022, 'White', 8); G.put(box(.16, .22, .10, .01), 'BoxGrey', (4.10, 6.55, .05)); G.wrap(F[:3], T0 - .02, A([(0, 0), (.09, 0), (.09, .16), (.05, .19), (-.35, .20)]), 'Wall', closed=False, drip=.9)
    # chamfered corner and side street: same storeys; the photos only show their first half metre
    for j, n in ((1, 2), (2, 5)):
        f = F[j]; G.use(f); us = [f.L * (i + .5) / n for i in range(n)]; ops = [Op(x, z, 1.90 if j == 1 else 1.5, h, reveal=.2) for x in us for z, h in Z]; gr = [Op(x, .16, min(2.4, f.L / n - .5), 2.3, reveal=.4) for x in us]; G.wall((0, 0, f.L, T0), ops + gr, 'Wall', back=-.3)
        for o in ops: window37(G, o.u, o.z, o.w, o.h); G.sill(o, .07, .06, mat='Wall')
        for o in gr: G.shopfront(o, 3, 1 if j == 1 else None, .5, 1.8, 'ShopFrame', depth=2.2)
        G.downpipe(.16, .1, T0 - .1, .09, .055, 'Gutter8', clips=1.6); f.mark('stain', f.L * .4, 6.6, 1.2, .8, None, .5)
        if j == 1: [balcony37(G, x, z - 1.1) for x in us[:1] for z, h in Z[1:]]
    for j in (3, 4):
        f = F[j]; G.use(f); n = 2 if j == 3 else 0; ops = [Op(f.L * (i + .5) / n, z, 1.2, 1.5, reveal=.18) for i in range(n) for z, h in ((1.4, 0),) + Z]; G.wall((0, 0, f.L, T0 + .1), ops, 'WallRear'); [G.window(o, 'FrameBrown', leaves=2, bars=(1, 2), dirty=.5) for o in ops]
    P = [tuple(q) for q in B.p / S8]; G.xyz([(*q, T0 - .25) for q in P], [tess(A(P))], 'RoofRust'); q = L(18.5, 9.); G.chimney(q[0], q[1], T0 - .3, T0 + 1.3, .9, .5, 'WallRear', 3); w0 = K.WORLD(); G.use(w0); q = L(18.2, 5.); G.tube([(q[0], T0 - .3, -q[1]), (q[0], T0 + 1.5, -q[1])], .02, 'Steel')
    return G.export(path)

# =================================================================== street fence of number 7 (ground points taken from one photo of 2023 and one of 2014)
def fence(path):
    K.clear(); materials(); K.finish('FenceWall', 'limestone', (.66, .63, .56), soot=.3, streaks=.5, plinth=.4, damp=.6, crack=.4, seed=41, atlas=(2048, 1024)); K.material('Mesh', color=(.035, .045, .035), rough=.95, alpha=.88, two=True); K.material('GateGrey', color=(.36, .39, .42), rough=.4, metal=.5)
    Q = A([(-31.13, 77.56), (-24.77, 72.20), (-23.95, 71.45), (-23.72, 71.22), (-22.39, 69.59), (-22.34, 68.90), (-21.82, 68.45), (-19.96, 66.72)]); G = K.Geo('no7_fence', None, seed=77); org = Q.min(0) / 2 + Q.max(0) / 2; G.org = tuple(np.round(org, 3)); sg = lambda i, n: (lambda u, v: Frame(u, v - u, np.hypot(*(v - u)), n))(Q[i] - org, Q[i + 1] - org); f = [sg(i, 'f%d' % i) for i in range(7)]; H = 1.68; I = 'Iron'
    def bud_pier(u, w=.30, z0=0., z1=1.97):
        """Openwork gate post under a small bent roof with an iron bud."""
        for x in (u - w / 2, u + w / 2): G.bar(x - .022, z0, x + .022, z1 - .16, -.022, .022, I, .003)
        G.tube([(u - w / 2 - .10, z1 - .16, 0), (u - w / 2 + .02, z1 - .13, 0), (u - .05, z1 - .02, 0), (u, z1, 0), (u + .05, z1 - .02, 0), (u + w / 2 - .02, z1 - .13, 0), (u + w / 2 + .10, z1 - .16, 0)], .024, I, 8); G.put(lathe([(0, -.13), (.05, -.10), (.07, 0), (.05, .09), (.015, .13), (0, .15)], 12), I, (u, z1 - .28, 0)); G.bar(u - w / 2, z1 - .46, u + w / 2, z1 - .43, -.015, .015, I); G.bar(u - w / 2, 1.42, u + w / 2, 1.45, -.015, .015, I); G.tube([(u, z0 + .1, 0), (u, 1.45, 0)], .010, I, 6); [G.put(_BS, I, (u, y, 0), None, .020) for y in np.arange(.5, 1.4, .17)]
        strokes(G, [(spiral(u + sx * w * .23, 1.57 - sy * .07, .055, .012, 90 * sy, 1.3 * sx * sy, 14), .013) for sx in (-1, 1) for sy in (-1, 1)] + [(spiral(u + sx * w * .22, .62, .05, .012, 90, 1.3 * sx, 14), .012) for sx in (-1, 1)] + [([(u + x, .30), (u + x, .78)], .012) for x in (-.09, -.045, .045, .09)], lambda s, z: (s, z, 0), I); G.bar(u - w / 2, .10, u + w / 2, .26, -.01, .01, I)
    # low wall, railing and dust screen to the left of the gates
    a = f[0]; G.use(a); G.wall((0, 0, a.L, .36), (), 'FenceWall', back=-.34); G.add(*extrude([(.03, .35), (.03, .44), (.0, .47), (-.34, .47), (-.37, .44), (-.37, .35)], 0, a.L, 'u'), 'FenceWall'); G.wall([(0, 0), (.001, 0), (.001, .36), (0, .36)], (), 'FenceWall') if False else None; G.bar(a.L - .02, 0, a.L, .36, -.34, 0, 'FenceWall'); k = round(a.L / .125)
    G.bar(0, .56, a.L, .59, -.20, -.14, I); G.bar(0, 1.60, a.L, 1.63, -.20, -.14, I); G.bar(0, 1.40, a.L, 1.42, -.19, -.15, I); G.put(merge(moved(box(.016, 1.22, .016, 0), (0, 1.08, 0)), moved(lathe([(.008, 1.68), (.020, 1.70), (.012, 1.735), (.0, 1.79)], 6))), I, [(a.L * (i + .5) / k, 0, -.17) for i in range(k)])
    strokes(G, [(circle(a.L * (i + .5) / k + a.L / k / 2, 1.51, .042, 12), .010) for i in range(k - 1)], lambda s, z: (s, z, -.17), I)
    for u in (1.2, 3.1, 5.0, 6.9): G.bar(u - .15, .45, u - .115, 1.86, -.19, -.15, I); G.bar(u + .115, .45, u + .15, 1.86, -.19, -.15, I); G.bar(u - .17, 1.74, u + .17, 1.77, -.19, -.15, I); strokes(G, [(spiral(u + sx * .075, 1.92, .06, .015, -90, 1.4 * sx, 14), .016) for sx in (-1, 1)] + [(np.c_[u + .16 * np.cos(np.linspace(0, math.pi, 12)), 1.86 + .07 * np.sin(np.linspace(0, math.pi, 12))], .022)], lambda s, z: (s, z, -.17), I)
    def screen(u0, u1, z0, z1, n, sag=.012):
        U, Z = np.meshgrid(np.linspace(u0, u1, max(8, round((u1 - u0) / .16))), np.linspace(0, 1, 9)); top = z1(U) if callable(z1) else np.full_like(U, z1); W = n + sag * np.sin(U * 9.3 + 2 * Z) * (1 - .5 * Z) + sag * .7 * np.sin(U * 21. + 4 * Z * Z); zz = z0 + (top - z0) * Z - .012 * np.abs(np.sin(U * 5.2)) * (Z > .99); V, F = loft(np.stack([U, zz, W], -1), closed=False, caps=False); G.add(V, F, 'Mesh')
    screen(.05, a.L - .05, .50, 1.64, -.11)
    # small gate, openwork post, double gate
    b = f[1]; G.use(b); u0, u1 = .10, b.L - .24; G.bar(u0 - .03, 0, u0, 1.68, -.02, .02, I); G.bar(u1, 0, u1 + .03, 1.68, -.02, .02, I); [G.bar(u0, z, u1, z + .03, -.015, .015, I) for z in (.06, .54, .74, 1.40, 1.65)]; G.bar(u0 + .01, .09, u1 - .01, .54, -.008, .008, 'GateGrey', .002); k = 5; p = (u1 - u0) / k
    strokes(G, [(circle(u0 + p * (i + .5), .655, .055, 14), .012) for i in range(k)] + [([(u0 + p * i, .56), (u0 + p * i, 1.66)], .014) for i in range(1, k)] + [(spiral(u0 + p * (i + .5), 1.56, .058, .014, 90, 1.4, 16), .014) for i in range(k)] + [(spiral(u0 + p * (i + .5), 1.33, .035, .01, 90, 1.2, 10), .010) for i in range(k)], lambda s, z: (s, z, 0), I); G.bar(u1 - .06, .92, u1 - .02, 1.06, .0, .03, I); G.tube([(u1 - .04, 1.0, .03), (u1 - .04, 1.0, .06), (u1 - .14, 1.0, .06)], .008, I)
    G.use(f[1]); bud_pier(f[1].L - .02, .28); c = f[3]; G.use(c); L_ = c.L; m = L_ / 2; crown = lambda s: 1.50 + .40 * (.5 - .5 * np.cos(np.clip(np.minimum(s, L_ - s) / m, 0, 1) * math.pi)); G.use(c)
    for u in (.03, m, L_ - .03): G.bar(u - .035, .02, u + .035, 1.95 if u == m else 1.58, -.035, .035, I, .003)
    for x0, x1 in ((.07, m - .04), (m + .04, L_ - .07)):
        G.bar(x0, .10, x1, .42, -.012, .012, I, .002); [G.bar(x0, z, x1, z + .03, -.02, .02, I) for z in (.08, .42, 1.05)]; t = np.linspace(x0, x1, 20); G.add(*tube(np.c_[t, crown(t), np.zeros(20)], 0, wh=(.034, .03)), I); [G.tube([(x, .44, 0), (x, float(crown(x)), 0)], .009, I, 6) for x in np.linspace(x0, x1, 10)[1:-1]]; screen(x0 + .02, x1 - .02, .46, crown, .035)
    G.tube([(m + .05, 1.02, .04), (m + .05, 1.02, .08), (m + .19, 1.0, .08)], .010, I); g = f[4]; G.use(g); bud_pier(.10, .28); G.bar(.24, .08, g.L, .30, -.012, .012, I); G.bar(.24, 1.63, g.L, 1.66, -.015, .015, I); screen(.02, g.L + .30, .34, 1.66, .06, .02); [G.tube([(x, .3, 0), (x, 1.75, 0)], .009, I, 6) for x in np.arange(.3, g.L, .12)]
    # stone block and the low fence with scrolled uprights and pale buds
    h = f[5]; G.use(h); G.wall((0, 0, h.L, .44), (), 'FenceWall', n=.17, back=-.17); [G.bar(x0, 0, x1, .44, -.17, .17, 'FenceWall') for x0, x1 in ((0, .02), (h.L - .02, h.L))]; G.add(*extrude([(.20, .42), (.20, .46), (.17, .49), (.17, .52), (.12, .56), (-.12, .56), (-.17, .52), (-.20, .46), (-.20, .42)], -.03, h.L + .03, 'u'), 'FenceWall'); low_iron(G, f[6], .20, 1.42); G.b = K.City().building(outline=np.r_[Q, Q[-1:] + [-.01, -.01]], h=2.); return G.export(path)
def low_iron(G, e, zw, top0, wall=True):
    """Low pale kerb wall and the scrolled railing with white buds that runs in front of both houses. zw = top of the wall, top0 = height of the plain uprights."""
    I = 'Iron'; G.use(e); L_ = e.L; y0 = zw - .20; dz = top0 - 1.42; b = lambda z: z + y0 if z < .8 else z + dz
    if wall: G.add(*extrude([(.17, 0), (.17, zw - .08), (.13, zw - .02), (.05, zw), (-.13, zw - .01), (-.17, zw - .08), (-.17, 0)], 0, L_, 'u'), 'FenceWall')
    [G.bar(.0, b(z), L_, b(z) + .022, -.012, .012, I) for z in (.33, .45, 1.17, 1.31)]; k = 2 * max(1, round(L_ / .26)); p = L_ / k; S = []
    for i in range(k + 1):
        x = p * i; big = i % 2 == 0; top = b((1.52 if (i // 2) % 2 else 1.44) if big else 1.42); G.tube([(x, b(.18 if big else .25), 0), (x, top, 0)], .010 if big else .008, I, 5); G.put(lathe([(0, 0), (.018, .008), (.026, .028), (.018, .044), (.005, .062), (0, .066)], 7), 'White' if big else I, (x, top, 0), None, 1. if big else .5); G.put(_BS, I, [(x, b(.78), 0), (x, b(.62), 0)], None, .014)
        for sx in (-1, 1): S += [(np.r_[[(x + sx * .008, b(1.17))], [(x + sx * (.035 + .012 * math.sin(q)), b(1.14 - .07 * q)) for q in (0, .8, 1.6)], [(x + sx * .012, b(.98))]], .010), (spiral(x + sx * .036, b(1.245), .028, .008, 90, 1.2 * sx, 7), .009), (spiral(x + sx * .040, b(1.355), .028, .008, -90, -1.2 * sx, 7), .009), (spiral(x + sx * .036, b(.395), .030, .008, 90, 1.3 * sx, 7), .009), ([(x + sx * .008, b(.47)), (x + sx * .04, b(.50)), (x + sx * .03, b(.55)), (x + sx * .008, b(.62))], .009)]
    strokes(G, [(np.clip(A(q), [0, 0], [L_, 9]), w) for q, w in S], lambda s, z: (s, z, 0), I, .009)
def fence8(path):
    """The same railing on a white kerb in front of the west garden of number 8; the northern stretch only joins the two measured ends."""
    K.clear(); materials(); K.finish('FenceWall', 'render_smooth', (.80, .78, .72), soot=.3, streaks=.4, plinth=.35, damp=.7, crack=.4, seed=43, atlas=(4096, 512)); Q = A([(-19.96, 66.72), (-16.05, 49.45), (-14.10, 46.42), (-10.45, 45.88)]); G = K.Geo('no8_fence', None, seed=78); org = Q.min(0) / 2 + Q.max(0) / 2; G.org = tuple(np.round(org, 3))
    for i, (zw, top) in enumerate(((.30, 1.70), (.40, 1.88), (.40, 1.88))): a, b = Q[i] - org, Q[i + 1] - org; low_iron(G, Frame(a, b - a, np.hypot(*(b - a)), 'g%d' % i), zw, top)
    G.b = K.City().building(outline=np.r_[Q, Q[-1:] + [-.01, .01]], h=2.); return G.export(path)

PH7, PH8, SQ = 'refs/no7_nanu_muscel/', 'refs/no8_sabba_stefanescu/', 'refs/square_views/'
NOPIX = 'measuring only, no photo pixels in any texture'
INFO = [
 dict(name='no7_muscel', glb='import/buildings/no7_no8_muscel.glb', osm_ids=[ID7], height_m=14.62, height_to_cornice_m=9.76,
  height_basis='Cameras and wall points of four photos (2014 and 2023) solved together, scaled on the mapped 10.04 m square front, then raised by 5 percent as a compromise with the independent cameras of number 6, which ask for 7 to 9 percent more height. Ridge 14.6 m, cornice top 9.76 m. Expect about 5 percent error.',
  measured=['Square front: set-back left bay, oriel, all levels, window positions and widths, pilaster, balconette, consoles, entablature (photos of 2023)', 'Roof shape, round-headed dormer, tall oval dormer, oval roof window, attic balustrade', 'South-east side as far as the entrance body: window, balconette, dormer, downpipes', 'Ground-floor arches with curved transoms, plinth scroll band'],
  estimated=['Overall scale, about 5 percent', 'Depth of the oriel, balconettes and cornice', 'Entrance body: arched gable, figures, marquise and door (seen at a grazing angle and in photos from before the restoration)', 'Set-back wing towards number 6 (one photo from before the restoration, refs/no6_ase_palace/10.jpg; hidden from view in the 2023 photos)', 'Carving: right kind, size and place, but freely drawn'],
  guessed=['Windows of the far end bay of the entrance side', 'Rear wing, north-east and north-west walls, chimney', 'Rooms and curtains behind the glass', 'Steps to the entrance and basement window grilles'],
  photos=[PH7 + n for n in ('01.jpg', '02.jpg', '03.jpg', '04.jpg', '05.jpg', '06.jpg', '07.jpg', '08.jpg', '09.jpg', '10.jpg')] + ['refs/no6_ase_palace/01.jpg', 'refs/no6_ase_palace/10.jpg'], photo_use=NOPIX),
 dict(name='no8_sabba', glb='import/buildings/no7_no8_sabba.glb', osm_ids=[ID8], height_m=15.15, height_to_cornice_m=11.03, height_to_spire_tip_m=18.3,
  height_basis='Four photos (2020, 2023 and one older, year cut off in the credits) solved together; scale fitted to the mapped footprint and to the distance and height of number 7, checked with cars. Iron cresting 15.2 m, cornice 11.0 m, ridge finials 16.9 m, turret spire 18.3 m. Expect about 5 percent error.',
  measured=['Bulevardul Dacia front: all levels, axes, window sizes, hoods, corbel table, frieze panels, cornice, portal, oval window', 'Corner turret: chamfer, corbels, balcony, stone dormer, eight-sided slate cap turned 9 degrees, crown and spire', 'Sheet-metal mansard with two ornate dormers, cresting and finials', 'Shop fronts, air conditioners, boxes, downpipes as in 2023 (signs left blank)'],
  estimated=['Overall scale, about 5 percent', 'Depth of the mouldings and carved work; carving freely drawn in the right size and place', 'West side: cornice, steps and one window axis are visible, the others are hidden by a chestnut tree', 'Loggia and timber veranda at the end of the west side'],
  guessed=['Two of the three window axes and the second dormer of the west pavilion', 'All rear walls, rear roofs and chimneys', 'Rooms, curtains and shop interiors'],
  notes='The map puts the party line to number 37 in the wrong place: in the photos number 8 takes about three quarters of the joint front. The line follows the photos, the outer corners follow the map.',
  photos=[PH8 + '%02d.jpg' % n for n in range(1, 13)], photo_use=NOPIX),
 dict(name='dacia37', glb='import/buildings/no7_no8_dacia37.glb', osm_ids=[ID37], height_m=11.65,
  height_basis='Same photo solution as number 8: parapet 11.5 m above the pavement, about 5 percent error.',
  measured=['Flat front bay to Bulevardul Dacia: windows, balconies, awning, folding glass front, party line, height'],
  estimated=['Window panes, balcony rails, position of the bare render patches'],
  guessed=['Chamfered corner and the whole side-street front beyond the first half metre (same storeys and window type repeated)', 'Rear walls, roof, chimney, interiors'],
  photos=[PH8 + n for n in ('02.jpg', '04.jpg', '08.jpg', '11.jpg')], photo_use=NOPIX),
 dict(name='no7_fence', glb='import/buildings/no7_no8_fence.glb', osm_ids=[], optional=True, height_m=1.97,
  height_basis='Ground line and heights from one photo of 2023 and one of 2014, about 10 percent error.', measured=['Line of the wall, gates and stone block', 'Gate, bud posts and scroll railing pattern'], estimated=['Dust screens as in 2023, without the banners'], guessed=['Bars hidden behind the dust screens'], photos=[PH7 + n for n in ('02.jpg', '03.jpg', '10.jpg')], photo_use=NOPIX),
 dict(name='no8_fence', glb='import/buildings/no7_no8_fence8.glb', osm_ids=[], optional=True, height_m=1.98,
  height_basis='Ground points and heights from two photos, about 10 percent error.', measured=['Corner stretch in front of the west garden of number 8, white kerb, railing pattern'], estimated=[], guessed=['The 17.7 m stretch north of (-16.05, 49.45): it only joins the two measured ends with the same railing'], photos=[PH8 + n for n in ('02.jpg', '04.jpg')], photo_use=NOPIX)]
def placed(path):
    """Origin stored in the GLB by the exporter."""
    f = open(path, 'rb'); f.seek(12); n = int.from_bytes(f.read(4), 'little'); f.read(4); d = json.loads(f.read(n)); e = next(x['extras'] for x in d['nodes'] if 'place_x' in x.get('extras', {})); return round(e['place_x'], 3), round(e['place_y'], 3)
def write_json():
    """Written last: the game imports every building listed here."""
    out = []
    for e in INFO:
        x, y = placed(os.path.join(OUT, os.path.basename(e['glb']))); d = dict(name=e['name'], glb=e['glb'], osm_ids=e['osm_ids'], x=x, y=y, z=0.0, rotation=0); d.update({k: v for k, v in e.items() if k not in d}); out.append(d)
    json.dump(out, open(os.path.join(OUT, 'no7_no8.json'), 'w'), indent=1, ensure_ascii=False)
if __name__ == '__main__':
    J = dict(muscel=muscel, sabba=sabba, dacia37=dacia37, fence=fence, fence8=fence8); a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; a = a or list(J) + ['check', 'json']; os.makedirs(OUT, exist_ok=True); P = lambda n: os.path.join(OUT, 'no7_no8_%s.glb' % n)
    for n in J:
        if n in a: J[n](P(n))
    if 'check' in a: [K.check(P(n)) for n in J if os.path.exists(P(n))]
    if 'json' in a: write_json()
