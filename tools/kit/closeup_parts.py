"""Small geometry of the house fronts seen from close by, for the kit's builder (lies beside kit_build.py; apply_closeup.py puts in the calls).
install(K) does three things: every window of the kit gets frames with real, bevelled profiles, a rebate and a rain rail; the wall material is told the size of its field
(vertex colour = field / 8 m, for the joints of panel blocks); thirteen new families x_cu_* join the kit. All shapes are invented after what is common in Bucharest, none copied from a photo."""
import math
import numpy as np
import kit_geo
from kit_geo import *

SMALL = 'KitSmall'; PAPER = (1, 1, 1, .5)
WIRE, WIRE2, WPIPE, OLDZINC, BRASS, CASTIRON = own('1b1a19'), own('3a3836'), own('d8d7d0'), own('83898a'), own('a58a4a'), own('5b4a3e')
def spot(x, y, w, h): return (x / 2048, y / 2048, (x + w) / 2048, (y + h) / 2048)                      # places on the sheet cu_small
SHEET = [spot(i * 256, 0, 256, 362) for i in range(8)]; PLATE = [spot(i * 256, 362, 256, 150) for i in range(8)]; NOTE = [spot(i * 256, 1024, 256, 181) for i in range(8)]; BILL = [spot(i * 512, 1205, 512, 331) for i in range(4)]
GASDOOR, ELDOOR, PHONE, BOARD, GRILLE = spot(0, 512, 512, 512), spot(512, 512, 512, 512), spot(1024, 512, 256, 512), spot(1280, 512, 256, 512), spot(1536, 512, 512, 512)
GREY, OCHRE, CREAMY, BAKELITE, ZINCY, BLACK = (spot(i * 256 + 60, 1700, 40, 40) for i in range(6))

# ---------------------------------------------------------------- windows
def bar(s, u0, z0, u1, z1, n, w, d, col=FRAME, mat=PAINT):
    """A strip in the wall plane. Wide ones (frames) get bevelled edges that catch the light: 10 triangles instead of 6; thin ones stay as they were."""
    if w < .035: return FLAT_BAR(s, u0, z0, u1, z1, n, w, d, col, mat)
    a = np.array([u1 - u0, z1 - z0]); t = np.array([-a[1], a[0]]) / np.hypot(*a); b = min(.012, w * .2); L = [(-w / 2, n - d), (-w / 2, n - b), (-w / 2 + b, n), (w / 2 - b, n), (w / 2, n - b), (w / 2, n - d)]
    for (o0, n0), (o1, n1) in zip(L, L[1:]): s.face([(u0 + t[0] * o0, z0 + t[1] * o0, n0), (u1 + t[0] * o0, z1 + t[1] * o0, n0), (u1 + t[0] * o1, z1 + t[1] * o1, n1), (u0 + t[0] * o1, z0 + t[1] * o1, n1)], mat, col)
FLAT_BAR, PLAIN_WINDOW = None, None
def window(s, u0, u1, z0, z1, n, leaves=(1, 1), bars=(1, 1), fw=.055, lw=.045, transom=None, col=FRAME, glass=GLASS, panel=0., depth=.05, open_=None, handle=True, **k):
    """The kit's window with thicker members, a dark rebate between frame and leaf, a rain rail on every leaf and a stop against the wall."""
    small = min(u1 - u0, z1 - z0) < .7; f, l = (fw, lw) if small else (min(.085, fw * 1.28), min(.075, lw * 1.35)); PLAIN_WINDOW(s, u0, u1, z0, z1, n, leaves, bars, f, l, transom, col, glass, panel, depth * 1.25, open_, handle, **k)
    if small or col == own('3a3835'): return
    black = own('0d0c0b'); W = (u1 - u0 - 2 * f) / sum(leaves); x = u0 + f; top = z1 - f - ((transom + f) if transom else 0)
    for i, q in enumerate(leaves):
        x1 = x + W * q
        if not (open_ and open_[0] == i):
            s.box(x + l * .4, x1 - l * .4, z0 + f + l * .55, z0 + f + l * .95, n + .008, n + .036, PAINT, col, 'b')                                # rain rail
            for u in (x, x1): s.rect(u - .003, z0 + f, u + .003, top, n + .0135, PAINT, black)                                                    # joint between the leaves
        x = x1
    s.rect(u0 + f, z0 + f - .003, u1 - f, z0 + f + .003, n + .0135, PAINT, black)
    for a, b in ((u0, u0 + .012), (u1 - .012, u1)): s.rect(a, z0, b, z1, n + .002, PAINT, own('5b564d'))                                          # the ragged joint with the wall, filled with old putty
def corner(g, mat, i, j, c):
    """Vertex colour of one corner as kit_build writes it: walls carry the size of their field."""
    return (min(1., g.w / 8), min(1., g.h / 8), 0., 1.) if mat == WALL and g.name.startswith('b_pan') else c

# ---------------------------------------------------------------- small things. u along the wall, z up, n out of it
def pic(g, u0, z0, u1, z1, n, at, col=WHITE, curl=0.):
    """A picture from the sheet, flat or with a corner that has come loose."""
    a, b, c, d = at
    if not curl: g.face([(u0, z0, n), (u1, z0, n), (u1, z1, n), (u0, z1, n)], SMALL, col, [(a, d), (c, d), (c, b), (a, b)]); return
    k = 4; m = [(i / k) for i in range(k + 1)]; lift = lambda s, t: n + max(0., (s if curl > 0 else 1 - s) + (1 - t) - 1.05) ** 2 * abs(curl)
    for s0, s1 in zip(m, m[1:]):
        for t0, t1 in zip(m, m[1:]): g.face([(u0 + (u1 - u0) * s, z0 + (z1 - z0) * t, lift(s, t)) for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))], SMALL, col, [(a + (c - a) * s, d + (b - d) * t) for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))])
def crate(g, u0, u1, z0, z1, n0, n1, front, side, bev=.006):
    """A cupboard: pictured front, plain sides, bevelled front edges."""
    pic(g, u0 + bev, z0 + bev, u1 - bev, z1 - bev, n1, front); a, b, c, d = side; U4 = [(a, d), (c, d), (c, b), (a, b)]; f = lambda P: g.face(P, SMALL, WHITE, U4)
    O = [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]; I = [(u0 + bev, z0 + bev), (u1 - bev, z0 + bev), (u1 - bev, z1 - bev), (u0 + bev, z1 - bev)]
    for i in range(4): j = (i + 1) % 4; f([(*O[i], n1 - bev), (*O[j], n1 - bev), (*I[j], n1), (*I[i], n1)]); f([(*O[j], n1 - bev), (*O[i], n1 - bev), (*O[i], n0), (*O[j], n0)])
def pipe(g, P, r, col, k=7, clips=()):
    g.tube(P, r, col=col, k=k)
    for z in clips: u, n = P[0][0], P[0][2]; g.tube([(u, z, n), (u, z + .025, n)], r * 1.22, col=GALVA, k=k); g.box(u - .012, u + .012, z, z + .025, 0, n, PAINT, GALVA, 'b')
GALVA = own('7f8688')
def x_cu_gas(v):
    g = Geo('x_cu_gas', .7, 1.9); d = (.24, .20, .26)[v]; w, h, z = ((.30, .62, .35), (.25, .5, .62), (.34, .66, .13))[v]; crate(g, -w, w, z, z + h, 0, d, GASDOOR, OCHRE); g.box(-w - .02, w + .02, z + h, z + h + .015, 0, d + .03, PAINT, OCHREPAINT, 'b')
    for u, top in ((-w + .1, 1.9), (w - .12, z + h + .35)): pipe(g, [(u, z + h, .06), (u, top, .06)], .017, OCHREPAINT, 6)
    pipe(g, [(w - .12, z + h + .35, .06), (w - .12, z + h + .35, .0)], .017, OCHREPAINT, 6); pipe(g, [(-w + .1, -.02, .06), (-w + .1, z, .06)], .021, OCHREPAINT, 6); return g
OCHREPAINT = own('b9a24a')
def x_cu_power(v):
    g = Geo('x_cu_power', .8, 3.); w, h, z, d = ((.32, .72, .7, .18), (.36, 1.15, .13, .30), (.25, .5, 1.15, .14))[v]; crate(g, -w, w, z, z + h, 0, d, ELDOOR, GREY)
    if v == 1: g.box(-w - .03, w + .03, 0, .13, 0, d + .03, BASE, skip='b')
    pipe(g, [(-w + .08, z + h, .04), (-w + .08, 3., .04)], .02, WPIPE, 6, (z + h + .4, 2.6)); pipe(g, [(-w + .15, z + h, .035), (-w + .15, z + h + .9, .035), (-w + .5, z + h + .98, .03)], .009, WIRE, 4); pipe(g, [(0, 0, .04), (0, z, .04)], .024, GALVA, 6) if v != 1 else None; return g
def x_cu_bells(v):
    g = Geo('x_cu_bells', .3, .6)
    if v == 0: crate(g, -.075, .075, 0, .30, 0, .035, PHONE, ZINCY, .004)
    elif v == 1: crate(g, -.09, .09, 0, .36, 0, .03, BOARD, BAKELITE, .004); g.box(-.12, .12, .40, .42, 0, .10, PAINT, OLDZINC, 'b')
    else: crate(g, -.075, .075, 0, .30, 0, .035, PHONE, ZINCY, .004); crate(g, .11, .23, .02, .26, 0, .025, BOARD, BAKELITE, .003); pic(g, -.09, -.17, .06, -.045, .003, NOTE[6], PAPER, .05)
    g.tube([(.05, .3, .012), (.06, .5, .008), (.05, .6, .004)], .004, col=WIRE, k=3); return g
def x_cu_paper(v):
    """Notices beside a door or on a wall, one over another, corners loose, remains of older ones."""
    g = Geo('x_cu_paper', 1.2, .9); r = np.random.default_rng(100 + v)
    if v < 3:
        for i in range((3, 5, 7)[v]):
            big = r.random() < .55; w, h = (.21, .297) if big else (.148, .105); u, z = r.uniform(-.42, .42 - w), r.uniform(.0, .62); at = SHEET[int(r.integers(8))] if big else NOTE[int(r.integers(8))]; t = r.normal(0, .035); keep = g.at; cu, cz = u + w / 2, z + h / 2
            g.at = lambda a, b, c: (cu + (a - cu) * math.cos(t) - (b - cz) * math.sin(t), cz + (a - cu) * math.sin(t) + (b - cz) * math.cos(t), c); pic(g, u, z, u + w, z + h, .002 + i * .0022, at, PAPER, r.choice([0., .06, -.06, .10])); g.at = keep
    else: w = (.62, .95)[v - 3]; pic(g, -w / 2, .05, w / 2, .05 + w * .62, .003, BILL[int(r.integers(4))], PAPER, .05); pic(g, -w * .2, .02, w * .62, .02 + w * .5, .006, BILL[int(r.integers(4))], PAPER, -.08)
    return g
def x_cu_number(v): g = Geo('x_cu_number', .3, .18); b = PLATE[v]; crate(g, -.12, .12, 0, .14, .0, .010, b, GREY, .002); [g.tube([(u, .07, .009), (u, .07, .015)], .006, col=RUST, k=5) for u in (-.106, .106)]; return g
def x_cu_wires(v):
    """Cables that were never taken away: bundles in loops, a splice, a coil, ends going down the wall."""
    g = Geo('x_cu_wires', 5., 2.6); r = np.random.default_rng(200 + v); hooks = np.r_[-2.5, np.sort(r.uniform(-1.9, 1.9, (2, 3, 1, 3)[v])), 2.5]                      # clips where somebody had a drill, not at even steps
    for i in range((3, 5, 2, 7)[v]):
        z = 2.2 + .035 * i * (1 if v < 3 else .5) + r.normal(0, .012); P = []
        for a, b in zip(hooks, hooks[1:]): sag = r.uniform(.008, .05) * abs(b - a) * (2.4 if r.random() < .15 else 1); P += [(a + (b - a) * t, z - sag * 4 * t * (1 - t) + .015 * math.sin(a * 7 + i), .025 + .012 * (i % 3) + .02 * 4 * t * (1 - t)) for t in np.linspace(0, 1, 7)[:-1]]
        P.append((hooks[-1], z + .015 * math.sin(hooks[-1] * 7 + i), .03)); g.tube(P, r.uniform(.004, .0095), col=WIRE if r.random() < .75 else WPIPE if r.random() < .5 else WIRE2, k=4)
    for u in hooks[1:-1]: g.box(u - .012, u + .012, 2.14, 2.42, 0, .05, PAINT, RUST, 'b')
    for i in range(1 + v): u = r.uniform(-2, 2); l = r.uniform(.5, 2.); g.tube([(u, 2.2, .03), (u + .03, 2.05, .012), (u + r.normal(0, .05), 2.2 - l * .5, .010), (u + r.normal(0, .04), 2.2 - l, .012)], .005, col=WIRE, k=4)
    if v % 2: u = r.uniform(-1.5, 1.5); c = (u, 1.92); [g.tube([(c[0] + (.12 + .008 * k) * math.cos(t), c[1] + (.14 + .008 * k) * math.sin(t), .02 + .006 * k) for t in np.linspace(0, math.tau, 15)], .005, col=WIRE, k=4) for k in range(4)]
    crate(g, -.3 + v * .2, -.14 + v * .2, 2.0, 2.12, 0, .06, CREAMY, CREAMY, .004); return g
def x_cu_pipe(v):
    """Downpipe in pieces of 3.2 m that are stacked, not stretched: 0 whole, 1 the last piece, torn off 1.4 m above the ground, 2 cast-iron foot with shoe, 3 dented and leaking joint."""
    g = Geo('x_cu_pipe', .2, 3.2); r = .055; n = .095
    if v in (0, 3):
        P = [(0, 0, n), (0, 1.02, n)] if v == 0 else [(0, 0, n), (0, .55, n), (.012, .75, n - .008), (0, .98, n), (0, 1.02, n)]; g.tube(P, r, col=OLDZINC, k=9)
        for a, b in ((1.0, 2.12), (2.10, 3.2)): g.tube([(0, a, n), (.004, a + .02, n), (0, b, n)], r * (1.05 if v == 0 or a < 2 else .98), col=OLDZINC, k=9)
        for z in (.9, 2.0, 3.05): g.tube([(0, z, n), (0, z + .03, n)], r * 1.17, col=GALVA, k=9); g.box(-.012, .012, z, z + .03, 0, n, PAINT, RUST, 'b')
    elif v == 1:
        g.tube([(0, 1.62, n), (0, 3.2, n)], r, col=OLDZINC, k=9); g.tube([(.0, 1.66, n), (.012, 1.5, n + .015), (.05, 1.36, n + .06)], r * .92, col=OLDZINC, k=9); g.tube([(.012, 1.5, n + .015), (.05, 1.36, n + .06)], r * .84, col=DARK, k=9)
        for z in (2.1, 3.05): g.tube([(0, z, n), (0, z + .03, n)], r * 1.17, col=GALVA, k=9); g.box(-.012, .012, z, z + .03, 0, n, PAINT, RUST, 'b')
        g.box(-.012, .012, .85, .88, 0, .10, PAINT, RUST, 'b'); g.tube([(-.06, .865, .10), (-.03, .865, .15), (.03, .865, .15)], .008, col=RUST, k=4)                       # the clip that is left
    else:
        g.tube([(0, .22, n), (0, 1.85, n)], r * 1.12, col=CASTIRON, k=9); g.tube([(0, .24, n), (0, .13, n + .03), (0, .07, n + .13)], r * 1.12, col=CASTIRON, k=9); [g.tube([(0, z, n), (0, z + .07, n)], r * 1.32, col=CASTIRON, k=9) for z in (.62, 1.80)]; g.tube([(0, 1.85, n), (0, 3.2, n)], r, col=OLDZINC, k=9); g.tube([(0, 2.7, n), (0, 2.73, n)], r * 1.17, col=GALVA, k=9)
    return g
def x_cu_flue(v):
    """Flue of a flat's own gas boiler: white double pipe, soot round it; 1 with a drain hose, 2 a row of two."""
    g = Geo('x_cu_flue', .5, .5)
    for u in ((0,), (0,), (-.16, .14))[v]: g.tube([(u, .25, 0), (u, .24, .24)], .05, col=WPIPE, k=10); g.tube([(u, .24, .22), (u, .238, .32)], .033, col=own('a5a49c'), k=10); g.tube([(u, .25, .0), (u, .25, .008)], .085, col=own('cfcdc2'), k=12); g.flat([(u + .03 * math.cos(t), .238 + .03 * math.sin(t)) for t in np.arange(8) / 8 * math.tau], .322, PAINT, col=DARK)
    if v == 1: g.tube([(.14, .1, 0), (.14, .09, .06), (.15, -.5, .03), (.13, -1.1, .025)], .009, col=own('c9c6b8'), k=5)
    return g
def x_cu_vent(v):
    g = Geo('x_cu_vent', .4, .4); w = (.10, .15, .075)[v]; crate(g, -w, w, .2 - w, .2 + w, 0, .012, GRILLE, CREAMY, .003); return g
def x_cu_sill(v):
    """Sheet sill for a 2.1 m window: folded nose, upstands, seams, a little bent. Scale along the wall to fit."""
    g = Geo('x_cu_sill', 2.24, .1); r = np.random.default_rng(300 + v); k = 9; us = np.linspace(-1.12, 1.12, k); dz = r.normal(0, .0035, k) * (1 + v); dn = r.normal(0, .004, k) * (1 + v); C_ = (OLDZINC, own('6a4b3a'), own('d6d5cd'))[v]
    L = [(-.12, .055), (.075, .030), (.080, .024), (.080, .002), (.072, .000)]
    for i in range(k - 1):
        for (n0, z0), (n1, z1) in zip(L, L[1:]): f = lambda q, n, z: (us[q], z + (dz[q] if n > 0 else 0), n + (dn[q] if n > 0 else 0)); g.face([f(i, n1, z1), f(i + 1, n1, z1), f(i + 1, n0, z0), f(i, n0, z0)], PAINT, C_)
    for s in (-1, 1): g.box(s * 1.12 - .006, s * 1.12 + .006, .02, .085, -.10, .06, PAINT, C_, 'b')
    g.box(-.004, .004, .03, .062, -.1, .075, PAINT, C_, 'b'); return g
def x_cu_door(v):
    """Metal door of a stair, a bin room or a cellar, 1 x 2.1 m, flat on the wall in its angle frame: 0 plain sheet with two stiffeners, 1 two leaves, 2 with a grille and a patch welded on."""
    g = Geo('x_cu_door', 1.3, 2.3); w = (.48, .62, .48)[v]; c = (own('6b7a76'), own('5a4338'), own('8a8d86'))[v]; H = 2.08
    for a, b in ((-w - .06, -w), (w, w + .06)): g.box(a, b, 0, H + .06, 0, .05, PAINT, c, 'b')
    g.box(-w - .06, w + .06, H, H + .06, 0, .055, PAINT, c, 'b'); leaves = [(-w + .006, w - .006)] if v != 1 else [(-w + .006, -.004), (.004, w - .006)]
    for a, b in leaves:
        k, m = 6, 10; r = np.random.default_rng(v + 9); dent = r.normal(0, .0035, (m + 1, k + 1)); dent[0] = dent[-1] = 0; dent[:, 0] = dent[:, -1] = 0; p = lambda i, j: (a + (b - a) * j / k, .02 + (H - .03) * i / m, .030 + dent[i, j])
        for i in range(m):
            for j in range(k): g.face([p(i, j), p(i, j + 1), p(i + 1, j + 1), p(i + 1, j)], PAINT, c)
        for z in (.09, 1.02, H - .14): g.box(a + .03, b - .03, z, z + .045, .028, .044, PAINT, c, 'b')
        for z in (.3, 1.75): g.tube([(a - .004, z, .045), (a - .004, z + .12, .045)], .011, col=RUST, k=6)
    u = leaves[-1][0] + .07 if v == 1 else w - .09; g.box(u - .022, u + .022, .92, 1.14, .03, .040, PAINT, STEEL, 'b'); g.tube([(u, 1.06, .04), (u, 1.06, .085), (u - .11, 1.055, .085)], .009, col=STEEL, k=6); g.box(-w, w, -.02, .02, 0, .07, PAINT, RUST, 'b')
    if v == 2: pic(g, -.2, 1.45, .2, 1.85, .036, GRILLE); g.box(-.28, .06, .30, .56, .03, .037, PAINT, own('7a6a58'), 'b')
    pic(g, -w + .12, 1.42, -w + .27, 1.525, .046, NOTE[(3, 5, 1)[v]], PAPER, .05); return g
def x_cu_lamp(v):
    """Lamp over an entrance: 0 round bulkhead with a wire cage, 1 enamel shade on a bent arm."""
    g = Geo('x_cu_lamp', .3, .4)
    if v == 0: g.tube([(0, .2, 0), (0, .2, .05)], .11, col=own('4a4d4c'), k=14); g.tube([(0, .2, .05), (0, .2, .09), (0, .2, .115)], .085, col=own('d9d3bd'), k=14); g.flat([(.085 * math.cos(t), .2 + .085 * math.sin(t)) for t in np.arange(14) / 14 * math.tau], .116, PAINT, col=own('d9d3bd')); [g.tube([(math.cos(t) * .1, .2 + math.sin(t) * .1, .05), (math.cos(t) * .08, .2 + math.sin(t) * .08, .125), (-math.cos(t) * .08, .2 - math.sin(t) * .08, .125), (-math.cos(t) * .1, .2 - math.sin(t) * .1, .05)], .004, col=IRON, k=4) for t in (0, math.pi / 2)]
    else: g.tube([(0, .1, 0), (0, .16, .1), (0, .32, .22), (0, .34, .36), (0, .28, .40)], .011, col=IRON, k=6); [g.face([(math.cos(a) * r0, z0, .40 + math.sin(a) * r0), (math.cos(b) * r0, z0, .40 + math.sin(b) * r0), (math.cos(b) * r1, z1, .40 + math.sin(b) * r1), (math.cos(a) * r1, z1, .40 + math.sin(a) * r1)][::s], PAINT, col) for r0, z0, r1, z1 in ((.15, .17, .04, .27),) for a, b in zip(np.linspace(0, math.tau, 13), np.linspace(0, math.tau, 13)[1:]) for s, col in ((1, own('e6e4da')), (-1, own('2f4a3c')))]
    return g
def x_cu_bracket(v):
    """Iron left in the wall: 0 flag holder, 1 anchor plate of a tie rod, 2 bolts and a cut-off bracket."""
    g = Geo('x_cu_bracket', .5, .5)
    if v == 0: g.box(-.05, .05, .1, .3, 0, .012, PAINT, IRON, 'b'); g.tube([(0, .16, .01), (0, .30, .14)], .02, col=IRON, k=8)
    elif v == 1: [g.bar(-.2 * math.cos(t), .25 - .2 * math.sin(t), .2 * math.cos(t), .25 + .2 * math.sin(t), .02, .05, .02, RUST) for t in (.8, -.8)]; g.tube([(0, .25, .0), (0, .25, .05)], .028, col=RUST, k=6)
    else: [g.tube([(u, z, 0), (u, z, .04)], .008, col=RUST, k=6) for u, z in ((-.12, .1), (.1, .12), (-.1, .4), (.12, .38))]; g.box(-.14, -.09, .05, .45, 0, .006, PAINT, RUST, 'b')
    return g
NEW = dict(x_cu_gas=3, x_cu_power=3, x_cu_bells=3, x_cu_paper=5, x_cu_number=8, x_cu_wires=4, x_cu_pipe=4, x_cu_flue=3, x_cu_vent=3, x_cu_sill=3, x_cu_door=3, x_cu_lamp=2, x_cu_bracket=3)
def install(K):
    global FLAT_BAR, PLAIN_WINDOW
    if FLAT_BAR is None: FLAT_BAR, PLAIN_WINDOW = Geo.bar, Geo.window; Geo.bar, Geo.window = bar, window
    for name, n in NEW.items(): setattr(K, name, globals()[name]); K.MORE[name] = n
