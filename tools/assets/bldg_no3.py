"""Piata Romana 3: corner house of about 1910 (OSM way 319776848), plus its street fence as a second GLB.
Run:   Blender -b -P tools/assets/bldg_no3.py -- [house] [fence] [check]
Units are metres, origin = centre of the mapped footprint's bounding box. Photos were only measured, no photo pixels are used.
Facade frames: u along the wall (left to right from the street), z up, n outwards."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bldg_kit as K
from bldg_kit import Op, Frame, A, rect, circle, arc_path, spiral, tube, lathe, box, merge, moved, extrude, profile, smooth, TAU
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); OUT = os.path.join(ROOT, 'import', 'buildings'); OSM = 319776848
FLOOR, CORNICE, ATTIC, SLATE0, SLATE1 = 2.10, 11.0, 12.35, 13.15, 15.45; PL, JOINT = 1.30, .4063      # measured heights

# ------------------------------------------------------------------ footprint: mapped outline, walls set in under the roof edge, round corner measured from the photo
BAY1, STEP = 5.95, .65          # south-east side: length of the set-back first bay, depth of the step to the projecting body (close-up photo + square view)
def site():
    c = K.City(); p = A(c.b[OSM]['p']); org = (p.min(0) + p.max(0)) / 2; p = p if K.area2(p) > 0 else p[::-1]; d = [.25] * 13; d[4] = .60; q = K.inset(p, d) - org; d[4] = .60 - STEP; q0 = K.inset(p, d) - org
    unit = lambda v: A(v) / np.hypot(*v); f4, f5, f7 = unit(p[5] - p[4]), unit(p[6] - p[5]), unit(p[8] - p[7]); n5, n7 = A([f5[1], -f5[0]]), A([f7[1], -f7[0]]); S = q[5]; turn = math.atan2(f5[0] * f7[1] - f5[1] * f7[0], f5 @ f7); L5 = 11.3; E = S + f5 * L5
    R = (q[7] @ n7 - E @ n7) / (1 - n5 @ n7); C = E - n5 * R; N = C + n7 * R; X1 = S - f4 * BAY1; X0 = X1 + A([f4[1], -f4[0]]) * STEP; P8 = q0[4]; w = unit(q[0] - q[12]); W = q[12] + w * ((P8 - q[12]) @ w + 1.0)
    seg = lambda n, a, b, R=None: Frame(a, b - a, np.hypot(*(b - a)), n); M = {}
    for n, a, b in (('se0', P8, X0), ('ret', X0, X1), ('se1', X1, S), ('ne', S, E)): M[n] = seg(n, a, b)
    M['arc'] = Frame(E, f5, R * turn, 'arc', R=R)
    for n, a, b in (('dacia', N, q[8]), ('d8', q[8], q[9]), ('d9', q[9], q[10]), ('d10', q[10], q[11]), ('d11', q[11], q[12]), ('west', q[12], W), ('south', W, P8)): M[n] = seg(n, a, b)
    N_ = {n: seg(n, a, b) for n, a, b in (('wlow', W, q[0]), ('r0', q[0], q[1]), ('r1', q[1], q[2]), ('r2', q[2], q[3]), ('r3', q[3], P8))}
    def mitre(o, loop):
        for f, g in zip(o, o[1:] + (o[:1] if loop else [])): f.m1 = g.m0 = K._bend(f.d_end, g.d)
        if not loop: o[0].m0 = o[-1].m1 = 0.
    mitre(list(M.values()), True); mitre(list(N_.values()), False); B = K.Building([OSM], p, 15.75, c); B.origin = org; print('round corner R %.2f arc %.2f; ' % (R, M['arc'].L) + ' '.join('%s %.2f' % (k, f.L) for k, f in {**M, **N_}.items())); return B, M, N_
def materials():
    K.default_materials(); m, f = K.material, K.finish
    f('Wall', 'render_coarse', (.60, .575, .505), soot=.36, streaks=.85, plinth=1.1, damp=.45, patches=.5, crack=.25, seed=3, atlas=(4096, 4096)); f('WallRear', 'render_smooth', (.68, .655, .59), flake=.03, soot=.42, streaks=.7, plinth=1.2, patches=1.5, crack=.4, normal=False, seed=5, atlas=(4096, 2048))
    f('Trim', 'limestone', (.80, .77, .69), soot=.36, streaks=.8, plinth=.8, damp=.4, crack=.15, seed=7, atlas=(4096, 4096)); m('StoneRoof', 'limestone', (.70, .69, .64)); m('SlateHook', color=(.13, .15, .18), rough=.7)
    for n, t in (('Slate', (.505, .54, .575)), ('SlateB', (.53, .565, .60)), ('SlateC', (.475, .51, .545))): m(n, 'render_smooth', t, rough=.60, res=512)
    m('Zinc', 'metal_grey', (.47, .50, .53), res=512); m('PipeBlue', color=(.40, .45, .50), rough=.45, metal=.25); m('Iron', color=(.055, .06, .068), rough=.48, metal=.25); m('DoorIron', color=(.07, .09, .105), rough=.42, metal=.2); m('Bronze', color=(.23, .20, .14), rough=.5, metal=.55); m('Paving', 'limestone', (.62, .58, .50), res=1024); m('Step', 'limestone', (.72, .70, .64), res=512)
    m('Glass_Canopy', color=(.50, .53, .53), rough=.45, alpha=.72, two=True); m('FrameWhite', color=(.83, .83, .80), rough=.5); m('RailBrass', color=(.45, .34, .18), rough=.4, metal=.6)

# ------------------------------------------------------------------ small sculpted pieces
_BL = lathe([(0, -1), (.75, -.65), (1, 0), (.75, .65), (0, 1)], 7)
def leaf(G, u, z, n, h, w, ang=0., curl=.35, mat='Trim', lob=5, thick=None):
    """Acanthus leaf: grows from (u, z), ang = degrees from upright (positive = clockwise), tip curls out of the wall."""
    t = np.linspace(0, 1, 9); c = np.linspace(-1, 1, 5); wd = w / 2 * np.sin(np.pi * np.clip(.14 + .84 * t, 0, 1)) ** .8 * (1 + .16 * np.cos(t * lob * TAU)); X = wd[:, None] * c[None]; Z = np.repeat((h * (t - curl * .35 * smooth(t, .7, 1)))[:, None], 5, 1); N = (h * curl * smooth(t, .35, 1.) * .55 + .10 * w)[:, None] - .30 * w * c[None] ** 2 * (1 - .5 * t[:, None]) + .05 * w * (np.abs(c[None]) < .2)
    b = math.radians(ang); V, F = K.loft(np.stack([u + X * math.cos(b) + Z * math.sin(b), z - X * math.sin(b) + Z * math.cos(b), n + N], -1), closed=False, caps=False); G.add(V, F, mat)
def husk(G, u, z, n, s, k=3, mat='Trim', ang=0.):
    """Drop of k bell flowers hanging from (u, z), first one s tall."""
    b = math.radians(ang); bell = lathe([(.05, 0), (.26, -.10), (.36, -.42), (.30, -.72), (.42, -1.), (.20, -.93), (0, -.9)], 9)
    for i in range(k): q = s * .80 ** i; o = sum(s * .80 ** j * .86 for j in range(i)); G.put((bell[0], bell[1]), mat, (u - math.sin(b) * o, z - math.cos(b) * o, n), ('n', -ang) if ang else None, (q, q, q * .55))
    o = sum(s * .80 ** j * .86 for j in range(k)); G.put(_BL, mat, (u - math.sin(b) * (o + s * .12), z - math.cos(b) * (o + s * .12), n + s * .04), None, s * .11)
def flowers(G, path, r, n, mat='Trim', dens=1.):
    """Thick garland of leaves, buds and small roses along a path (u, z)."""
    P = A(path); l = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; k = max(3, int(l[-1] / (r * .62) * dens)); rn = G.rng
    for i, x in enumerate(np.linspace(0, l[-1], k)):
        c = A([np.interp(x, l, P[:, 0]), np.interp(x, l, P[:, 1])]); f = r * (.72 + .42 * math.sin(math.pi * x / l[-1]))
        if i % 4 == 1: [G.put(_BL, mat, (c[0] + f * .40 * math.cos(j * 1.2566), c[1] + f * .40 * math.sin(j * 1.2566), n + f * .5), None, (f * .36, f * .36, f * .22)) for j in range(5)]; G.put(_BL, mat, (c[0], c[1], n + f * .62), None, f * .22)
        for _ in range(3): a = rn.uniform(0, TAU); q = f * rn.uniform(.2, .85); s = f * rn.uniform(.24, .42); G.put(_BL, mat, (c[0] + q * math.cos(a), c[1] + q * math.sin(a), n + f * .45 * (1 - (q / f) ** 2) + .01), ('n', rn.uniform(0, 180)), (s * .7, s * 1.35, s * .8))
        if i % 2: a = rn.uniform(-70, 70) + (180 if i % 4 == 3 else 0); leaf(G, c[0], c[1], n + .005, f * 1.55, f * .85, a, .45, mat, 3)
def volute(G, u, z, n, r, side=1, turns=1.9, th=None, mat='Trim', a0=90., eye=True, k=30):
    """Raised spiral; the outer end starts at angle a0 and winds inwards, side mirrors it."""
    s = spiral(0, 0, r, r * .16, a0, turns, k) * [side, 1]; t = np.linspace(0, 1, k); th = th or r * .22; G.add(*tube(np.c_[s + [u, z], n + r * .16 * t], np.linspace(th, th * .55, k), 6), mat)
    if eye: G.put(_BL, mat, (u, z, n + r * .18), None, (r * .24, r * .24, r * .2))

def oak(G, u, z, n, h, ang=0., mat='Trim', acorn=False):
    """Lobed oak leaf with a raised midrib, as on the cartouches."""
    t = np.linspace(0, 1, 10); c = np.linspace(-1, 1, 5); w = h * .36 * (np.sin(np.pi * np.clip(.06 + .90 * t, 0, 1)) ** .7) * (.72 + .34 * np.cos(t * 4 * TAU + 2.6)); X = w[:, None] * c[None]; Z = np.repeat((h * t)[:, None], 5, 1); N = h * (.10 + .20 * np.sin(t * math.pi * .9))[:, None] - h * .13 * np.abs(c[None]) ** 1.5 + h * .05 * (c[None] == 0) + h * .05 * np.cos(t * 4 * TAU + 2.6)[:, None] * np.abs(c[None]); b = math.radians(ang)
    V, F = K.loft(np.stack([u + X * math.cos(b) + Z * math.sin(b), z - X * math.sin(b) + Z * math.cos(b), n + N], -1), closed=False, caps=False); G.add(V, F, mat)
    if acorn: G.put(_BL, mat, (u - h * .12 * math.cos(b), z + h * .12 * math.sin(b), n + h * .16), None, (h * .11, h * .15, h * .11))
def cartouche(G, u, z):
    """Broad curved shield with knob, side scrolls, beads, oak leaves and a hanging spray. Traced from the close-up of the south-east bay; z = middle of the shield (6.62)."""
    T = 'Trim'; t = np.linspace(0, 1, 13); zz = z - .27 + .60 * t; hw = .36 - .10 * np.sin(t * math.pi) ** .8 + .10 * smooth(t, .55, .85) * (1 - smooth(t, .85, 1.)) - .16 * smooth(t, .86, 1.); c = np.linspace(-1, 1, 11); X = hw[:, None] * c[None]; N = .10 + .055 * (1 - c[None] ** 2) + .05 * np.sin(t * math.pi * 1.5 + .3)[:, None]
    V = np.stack([u + X, np.repeat(zz[:, None], 11, 1), N], -1); G.add(*K.loft(V, closed=False, caps=False), T); e = np.r_[V[:, 0], V[-1, 1:-1], V[::-1, -1], V[0, -2:0:-1]]; G.add(*tube(e + [0, 0, -.005], .022, 6, closed=True), T); bk = e.copy(); bk[:, 2] = 0; V2, F2 = K.loft(np.stack([bk, e]), caps=False); G.add(V2, K._flip(F2), T)
    for sd in (-1, 1):
        volute(G, u + sd * .10, z + .37, .12, .085, sd, 1.8, .024); volute(G, u + sd * .43, z + .14, .12, .095, -sd, 1.8, .026); volute(G, u + sd * .33, z - .22, .11, .075, sd, 1.6, .022); a = np.linspace(0, 1, 10); G.add(*tube(np.c_[u + sd * (.36 + .10 * np.sin(a * math.pi) + .05 * a), z - .16 + .34 * a, .13 + .03 * np.sin(a * math.pi)], .024, 6), T); G.add(*tube(np.c_[u + sd * (.33 + .07 * np.sin(a * math.pi) + .05 * a), z - .16 + .34 * a, .145 + .03 * np.sin(a * math.pi)], .014, 6), T)
        G.put(_BL, T, [(u + sd * (.27 + .035 * i), z - .10 - .012 * i * i, .17) for i in range(4)] + [(u + sd * (.40 + .035 * i), z + .235 + .008 * i, .16) for i in range(4)], None, .019)
        for x, y, h, a_ in ((.30, .29, .20, 40), (.18, .33, .18, 75), (.46, .10, .24, 118), (.44, .02, .22, 100), (.50, -.06, .22, 145), (.42, -.10, .24, 170), (.34, -.16, .20, 205), (.56, -.24, .24, 140), (.50, -.32, .22, 120), (.62, -.36, .22, 165), (.40, -.28, .20, 150), (.70, -.44, .19, 190), (.68, -.40, .18, 110)): oak(G, u + sd * x, z + y, .05 + .03 * (y > -.2), h * 1.22, sd * a_, acorn=h > .21)
        x = np.linspace(0, 1, 12); [G.add(*tube(np.c_[u + sd * (.05 + .34 * x), z - .33 - .015 * j - .05 * np.sin(x * math.pi) + .05 * x, .10 + .03 * np.sin(x * math.pi) - .012 * j], .016, 6), T) for j in range(3)]; G.put(box(.05, .055, .05, .008), T, (u + sd * .09, z - .36, .10))
    G.put(box(.05, .11, .06, .012), T, (u, z - .34, .13)); G.put(_BL, T, (u, z + .42, .14), None, (.05, .07, .05))
    for y, h in ((.20, .15), (.10, .14)): [oak(G, u, z + y, .165, h, a_) for a_ in (-105, 105, 150, -150, 180)]
    G.put(_BL, T, [(u, z + .20, .20), (u - .03, z + .22, .19), (u + .03, z + .22, .19)], None, .026); G.put(_BL, T, (u, z - .10, .18), None, (.052, .075, .045)); [oak(G, u, z - .03, .16, .12, a_) for a_ in (165, 195)]
def strokes(G, S, at, mat='Iron', flat=.012, d=.12):
    """Ironwork. S = [(points (s, z), width)], at(s, z) -> (u, z, n); long pieces are split so they follow curves."""
    d = d if G.F.R else 9.
    for p, w in S:
        p = A(p); L = np.hypot(*np.diff(p, axis=0).T); q = [p[0]]
        for a, b, l in zip(p, p[1:], L): m = max(1, int(l / d)); q += [a + (b - a) * i / m for i in range(1, m + 1)]
        G.add(*tube([at(*x) for x in q], 0, wh=(w, flat)), mat)

# ------------------------------------------------------------------ ironwork of the balconies
WING = [((0, 0), (.215, 0), (.198, .245), (.115, .245), (.075, .33), (.055, .36), (.045, .60), (.105, .62), (.105, .84), (0, .84)), ((.018, .03), (.026, .245), (.10, .245), (.17, .20), (.178, .055), (.085, .055), (.085, .16), (.125, .16)), ((.02, .80), (.02, .66), (.078, .66), (.078, .80), (.045, .80), (.045, .72))]       # angular key shape outside the corner posts
def rail_front(L, h=.86, wing=True, gap=.115, a=.0):
    """Straight railing: double top rail with rings, bars, double foot rail with rings, key-shaped wings at both ends."""
    b, B = .014, .021; w = .22 if wing else 0; x0, x1 = w, L - w; c = L / 2; S = [([(x0, z), (x1, z)], B) for z in (.05, .21, h - .13)] + [([(x0 - (.10 if wing else 0), h), (x1 + (.10 if wing else 0), h)], .032)] + [([(x, 0), (x, h)], .03) for x in (x0, x1)]; m = max(2, round((x1 - x0) / gap))
    S += [([(x0 + (x1 - x0) * i / m, .21), (x0 + (x1 - x0) * i / m, h - .13)], b) for i in range(1, m)]; e = np.linspace(0, TAU, 13); k = max(1, round((x1 - x0) / .45))
    for i in range(k): x = x0 + (x1 - x0) * (i + .5) / k; S += [(np.c_[x + .052 * np.cos(e), .13 + .06 * np.sin(e)], .012), (np.c_[x + .052 * np.cos(e), h - .068 + .048 * np.sin(e)], .012)]
    if wing: S += [(A(q) * [-1, h / .84] + [x0, 0], .02) for q in WING] + [(A(q) * [1, h / .84] + [x1, 0], .02) for q in WING]
    return S
def garland_iron(G, c, z, n, h=.86):
    """Two iron swags with husk drops, in the middle of a railing."""
    x = np.linspace(0, 1, 9); y = z + h - .16
    for sd in (-1, 1): P = np.c_[c + sd * (.02 + .31 * x), y - .13 * np.sin(x * math.pi), np.full(9, n + .022)]; G.add(*tube(P, .013 + .010 * np.sin(x * math.pi), 5), 'Iron'); G.put(_BL, 'Iron', P[1:-1], None, .021); G.put(_BL, 'Iron', [(c + sd * .33, y - .035 - .055 * i, n + .024) for i in range(5)], None, (.022, .034, .018)); G.put(_BL, 'Iron', [(c + sd * (.03 + .018 * i), y - .05 - .055 * i, n + .024) for i in range(5)], None, (.018, .033, .016))
def balcony_rail(G, u0, u1, z, d, h=.86):
    strokes(G, rail_front(u1 - u0, h), lambda s, zz: (u0 + s, z + zz, d)); garland_iron(G, (u0 + u1) / 2, z, d, h)
    for u in (u0 + .10, u1 - .10): strokes(G, rail_front(d - .02, h, False), lambda s, zz: (u, z + zz, s))
    for u in (u0 + .22, u1 - .22): G.put(box(.034, h + .05, .034, .004), 'Iron', (u, z + h / 2 + .02, d))

# ------------------------------------------------------------------ stone pieces measured on the front
def pilaster(G, u, ext=(0., 0.), upper=True, seed=0):
    """Giant order. ext = extra width left / right, to wrap a corner. All heights read from the rectified photo."""
    a, b = u - ext[0], u + ext[1]; T = 'Trim'; bx = lambda w, z0, z1, d, m=T: G.bar(a - w / 2, z0, b + w / 2, z1, -.02, d, m, .008); run = lambda w, z, h, pr, n: G.run(a - w / 2, b + w / 2, z, pr if np.ndim(pr) == 2 else profile(pr, h, .05), T, n=n, drip=0, back=0)
    bx(.90, 0, FLOOR + .02, .15); bx(.86, FLOOR, 3.10, .15); G.plate(np.r_[[(a - .30, 2.12), (b + .30, 2.12), (b + .30, 2.42)], np.c_[u + .16 * np.cos(np.linspace(0, math.pi, 7)), 2.50 + .10 * np.sin(np.linspace(0, math.pi, 7))], [(a - .30, 2.42)]], .14, .163, T)
    bx(.94, 3.08, 3.45, .19); G.bar(u - .16, 3.0, u + .16, 3.12, .10, .185, T, .006); w = .94 + ext[0] + ext[1]; k = int((w - .2) / .085)
    for i in range(k): x = a - .47 + .10 + (w - .2) * (i + .5) / k; G.put(_BL, T, (x, 3.31, .19), None, (.030, .045, .022)); G.put(_BL, T, (x, 3.245, .19), None, (.014, .03, .016))
    G.sweep(rect(a - .42, 3.14, b + .42, 3.40), [(-.008, .189), (-.004, .197), (.006, .197), (.010, .189)], T, closed=True); run(.94, 3.45, .06, A([(.0, 0), (.055, .012), (.055, .05), (.03, .06), (.0, .075)]), .19)
    q = np.linspace(0, 1, 7); run(.86, 3.52, .17, np.r_[[(.075, 0), (.075, .05)], np.c_[.055 * np.cos(q * math.pi / 2) + .015, .05 + .085 * np.sin(q * math.pi / 2)], [(.012, .17), (-.05, .18)]], .15); s = np.linspace(0, 1, 9); run(.74, 3.69, .33, np.c_[.10 * (1 - np.sin(s * math.pi / 2)) ** 1.4, .33 * s], .11)
    # lower shaft: five channels, twisted leaf ribbons in the upper half, rounded filling below
    R = [(rect(a - .37, 4.0, b + .37, 6.60), 0)]; m = 5; xs = [a - .37 + .10 + (.54 + ext[0] + ext[1]) * i / (m - 1) for i in range(m)]
    for x in xs: R += [(rect(x - .033, 5.04, x + .033, 6.14), -.048), (rect(x - .028, 4.30, x + .028, 4.98), -.012), (rect(x - .028, 4.0, x + .028, 4.24), -.045)]
    G.wall((a - .37, 4.0, b + .37, 6.60), (), T, raised=R, n=.11, back=-.11)
    for x in xs:
        for i in range(6): sg = 1 if i % 2 else -1; zq = 5.12 + .175 * i; G.put(_BL, T, (x, zq, .083), ('n', sg * 32), (.017, .075, .020)); G.put(_BL, T, (x - sg * .012, zq + .085, .080), ('n', -sg * 50), (.013, .034, .016))
        G.add(*tube([(x, 4.32, .096), (x, 4.96, .096)], .018, 6), T)
    bx(.84, 6.58, 7.02, .15); G.sweep(rect(a - .36, 6.64, b + .36, 6.96), [(-.012, .149), (-.006, .162), (.008, .162), (.014, .149)], T, closed=True)
    for sd in (-1, 1): [oak(G, u + sd * x, 6.86 - .02 * k, .15, .13 - .012 * k, sd * (80 + 14 * k), acorn=k == 0) for k, x in enumerate((.02, .10, .18))]
    for k in range(6): [oak(G, u, 6.86 - .085 * k, .155 if k < 3 else .115, .125 - .008 * k, sd * (150 - 8 * k)) for sd in (-1, 1)]
    G.put(_BL, T, [(u, 6.84 - .09 * k, .18 if k < 3 else .14) for k in range(6)], None, .022); run(.84, 6.99, .06, 'string', .15); G.wall((a - .36, 7.04, b + .36, 10.40), (), T, raised=K.blocks(a - .36, b + .36, 7.04, 10.40, .42, None, .012, .010), n=.09, back=-.10)
    if not upper: return
    # carved capital: necking, bell with leaves, two volutes with husk drops, small mask-like shell, abacus
    run(.72, 10.36, .05, profile('bead', .05, .03), .10); fl = np.linspace(0, 1, 7); run(.72, 10.42, .4, np.c_[.10 * fl ** 2.2, .40 * fl], .10); G.bar(a - .40, 10.80, b + .40, 10.86, -.02, .20, T, .01); run(.80, 10.86, .13, profile('crown', .13, .06), .18)
    for i in range(4): leaf(G, a - .27 + (.54 + ext[0] + ext[1]) * i / 3, 10.41, .11, .24, .17, 0, .55)
    for sd in (-1, 1): c = (b if sd > 0 else a) + sd * .32; volute(G, c, 10.68, .225, .13, sd, 2.0, .030); husk(G, c + sd * .02, 10.53, .15, .10, 2); G.add(*tube(np.c_[np.linspace(c, u + sd * .06, 9), 10.80 - .05 * np.sin(np.linspace(0, math.pi, 9)), np.full(9, .23)], .020, 6), T)
    for i in range(5): leaf(G, u, 10.62, .19, .19, .09, -64 + 32 * i, .35)
    G.put(_BL, T, (u, 10.66, .24), None, (.055, .06, .045)); [oak(G, u, 10.50, .13, .16, a_) for a_ in (160, 180, 200)]
def jamb(G, op, band=.30, deep=.34, foot=None):
    """Broad hollow stone jamb round an arched opening: flush with the wall outside, sinking in a quarter ellipse to the window, cut by joints. Ends rounded above the sill."""
    t = np.linspace(0, math.pi / 2, 9); h = .185; prof = np.r_[[(0, -deep), (0, -h - .03), (.012, -h - .004)], np.c_[.02 + (band - .02) * np.sin(t), -h * np.cos(t) + .012], [(band + .004, .004), (band + .004, -.02)]]; P = np.asarray(op.head_path); z0 = foot or op.z; sp = op.spring
    zs = [z for z in np.arange(PL + .0, sp - .1, JOINT) if z > z0 + .25]; an = np.linspace(0, math.pi, 8); w = op.w / 2; rise = op.rise; right = [(op.u + w, z) for z in [z0] + zs]; g = .006
    seg = [np.array([(op.u + w, a + g), (op.u + w, b - g)]) for a, b in zip([z0] + zs, zs + [sp])] + [np.c_[op.u + w * np.cos(q), sp + rise * np.sin(q)] for q in (np.linspace(a + g / w, b - g / w, 6) for a, b in zip(an, an[1:]))] + [np.array([(op.u - w, b - g), (op.u - w, a + g)]) for a, b in zip([z0] + zs, zs + [sp])]
    for q in seg: G.sweep(q, prof, 'Trim')
    G.sweep(np.r_[[(op.u + w, z0 + .02)], op.head_path[1:-1], [(op.u - w, z0 + .02)]], prof - [0, .014], 'Trim', caps=False); [G.bar(op.u + sd * (w + band / 2) - band / 2, z0 - .012, op.u + sd * (w + band / 2) + band / 2, z0 + .004, -h, .012, 'Trim', .004) for sd in (-1, 1)]
def cove(op, w, deep, band, d):
    """Smaller architrave for the narrow windows: hollow reveal, then a flat band."""
    t = np.linspace(0, math.pi / 2, 7); return np.r_[[(0, -deep), (0, -deep * .82)], np.c_[w * (1 - np.cos(t)), -deep * .82 + (deep * .82 + d * .6) * np.sin(t)], [(w + .012, d * .6), (w + .018, d), (w + band - .02, d), (w + band, d * .75), (w + band, -.01)]]
def low_window(G, u, w=1.45, top=6.05, z=2.15, ornate=0, lit=False, curtain='auto', narrow=False, sill=False, band=.30, deep=.34, iron=False):
    """Arched French window; returns the hole for the wall. ornate: 0 none, 1 keystone with sprays, 2 cartouche. sill: window with moulded sill on two brackets instead of a door to a railing."""
    T, W = 'Trim', 'DoorIron' if iron else 'FrameWhite'; o = Op(u, z, w, top - z, 'arch', reveal=deep); s0 = o.spring; nf = -deep + .085; jamb(G, o, band, deep, z + (.14 if sill else 0.)); a = w / 2 - .02; tz = 4.85 - z
    G.window(o, W, bars=(1 if narrow else 2, 5), transom=tz, top=(2 if narrow else 4, 3), panel=0 if sill else .82, frame=.075, leaf=.06, bar=.026, curtain=curtain, lit=lit, depth=1.1, dirty=.08)
    G.run(u - a, u + a, 4.64, A([(0, 0), (.03, .005), (.03, .20), (.0, .21)]), W, n=nf - .02, ends=('cut', 'cut'), drip=0); x = np.linspace(-a, a, 21); up = .055 * smooth(1 - np.abs(x / a), .15, .75); [G.add(*tube(np.c_[u + x, zz + up, np.full(21, nf + dn)], rr, 6), W) for zz, dn, rr in ((4.905, .040, .020), (4.868, .028, .018), (4.84, .018, .014))]
    ring = lambda cx, cz, rx, rz, t0, t1, k: np.c_[cx + rx * np.cos(np.linspace(t0, t1, k)), cz + rz * np.sin(np.linspace(t0, t1, k))]; zb = 4.955; zt = top - .085; m = nf + .012
    G.add(*tube(np.c_[ring(u, (zb + zt) / 2, w * .265, (zt - zb) / 2, 0, TAU, 37), np.full(37, m)], .017, 7), W)
    if not narrow:
        G.bar(u - .075, 4.97, u + .075, top - .09, nf - .05, nf - .004, W, .008); G.bar(u - .07, z + .1 if sill else 3.02, u + .07, 4.68, nf - .03, nf + .022, W, .01)
        for sd in (-1, 1):       # side hooks of the fanlight: an open U with a small knob at both ends
            H = np.r_[[(.285, 5.42), (.310, 5.445), (.335, 5.42), (.345, 5.33), (.352, 5.22), (.375, 5.11)], ring(.475, 5.09, .10, .125, math.pi, TAU, 9), [(.585, 5.14), (.575, 5.21), (.545, 5.25), (.515, 5.245)]] * [w / 1.45, 1]; H = np.c_[u + sd * H[:, 0], H[:, 1], np.full(len(H), m)]; G.add(*tube(H, .015, 7), W); G.put(_BL, W, [H[0], H[-1]], None, .026)
    if iron: strokes(G, sum([[(ring(u + x * w, zz, .085, q, 0, TAU, 21), .018), (ring(u + x * w, zz, .045, q * .55, 0, TAU, 17), .014)] for x in (-.30, 0, .30) for zz, q in ((4.05, .16), (4.40, .16), (5.12, .14), (5.42, .14))], []) + [([(u - a, zz), (u + a, zz)], .02) for zz in (3.86, 4.225, 4.58)], lambda x_, z_: (x_, z_, nf + .035), 'Iron', .014)
    if sill:
        G.run(u - .93, u + .93, z - .17, A([(0, 0), (.10, .0), (.11, .05), (.16, .06), (.19, .10), (.19, .155), (.17, .17), (0, .185)]), T, drip=.8)
        for sd in (-1, 1): G.bar(u + sd * .74 - .13, z - .33, u + sd * .74 + .13, z - .16, 0, .15, T, .012); G.bar(u + sd * .74 - .15, z - .21, u + sd * .74 + .15, z - .165, 0, .175, T, .01); [leaf(G, u + sd * .74, z - .33, .07, .26, .17, a_, .35) for a_ in (180, 150, 210)]
    if ornate == 1: G.bracket(u, top + band + .12, .20, .42, .16); [oak(G, u + sd * x, top + y, .04, h, sd * a_, acorn=True) for sd in (-1, 1) for x, y, h, a_ in ((.10, .44, .24, 62), (.12, .30, .24, 88), (.26, .36, .22, 112), (.30, .22, .22, 128), (.44, .20, .20, 146), (.40, .30, .19, 96))]
    if ornate == 2: cartouche(G, u, 6.60)
    zf = z + (.14 if sill else 0.); G.add([(u - w / 2 - .02, z + .012, .0 if sill else .15), (u + w / 2 + .02, z + .012, .0 if sill else .15), (u + w / 2 + .02, z + .03, -deep), (u - w / 2 - .02, z + .03, -deep)], [[[0, 1, 2, 3]]], T); k = w / 2 + band; arch = arc_path(u, s0, 2 * k, k, 24)
    return Op(0, 0, 0, 0, pts=np.r_[([(u - w / 2, z), (u + w / 2, z)] if sill else [(u - k, z)][:0] or [(u - w / 2, z)]), [(u + w / 2, zf), (u + k, zf)] if sill else [(u + k, z)], arch, [(u - k, zf), (u - w / 2, zf)] if sill else [(u - k, z)]], reveal=deep)
def wings(G, u, z=10.52, w=.92, h=.46):
    """Keystone with three notches and two spread acanthus wings, from the close-up."""
    T = 'Trim'; G.bar(u - .115, z, u + .115, z + h, 0, .13, T, .012); G.bar(u - .15, z + h * .55, u + .15, z + h, 0, .20, T, .012); G.bar(u - .15, z + h * .50, u + .15, z + h * .56, 0, .17, T, .01); [G.put(box(.045, .15, .012, .003), T, (u + x, z + h * .78, .203)) for x in (-.085, 0, .085)]
    for sd in (-1, 1):
        for a_, l_, y in ((58, .30, .36), (74, .34, .30), (92, .30, .24)): leaf(G, u + sd * .12, z + y, .02, l_, .13, sd * a_, .35)
        t = np.linspace(0, 1, 12); G.add(*tube(np.c_[u + sd * (.13 + (w / 2 - .17) * t), z + .10 + .05 * np.sin(t * math.pi) + .02 * t, .05 + .02 * np.sin(t * math.pi)], np.linspace(.035, .02, 12), 6), T); volute(G, u + sd * (w / 2 - .06), z + .155, .035, .055, sd, 1.4, .017); volute(G, u + sd * (w / 2 - .02), z + .40, .05, .045, -sd, 1.3, .015)
def up_window(G, u, w=1.22, z=7.2, top=10.52, deep=.32, bal=True, arched=False, oval=False, curtain='auto', lit=False):
    o = Op(u, z, w, top - z, reveal=deep); nf = -deep + .08; W = 'FrameWhite'; a = w / 2; G.window(o, W, bars=(2, 6), transom=2.56, top=(1 if oval else 2 if arched else 4, 1 if oval else 2), panel=.80, frame=.075, leaf=.055, bar=.024, curtain=curtain, lit=lit, depth=1.0, dirty=.12); G.bar(u - .06, 8.0, u + .06, 9.70, nf - .03, nf + .022, W, .01); G.bar(u - a + .02, 9.62, u + a - .02, 9.92, nf - .04, nf + .025, W, .012); G.run(u - a + .02, u + a - .02, 9.86, profile('string', .07, .04), W, n=nf + .02, ends=('cut', 'cut'), drip=0)
    if oval: G.bar(u - .30, 9.94, u - .27, top - .07, nf - .03, nf + .01, W, .004); G.bar(u + .27, 9.94, u + .30, top - .07, nf - .03, nf + .01, W, .004); G.add(*tube(np.c_[u + .27 * np.cos(np.linspace(0, TAU, 29)), (9.93 + top - .07) / 2 + .225 * np.sin(np.linspace(0, TAU, 29)), np.full(29, nf + .008)], .017, 6), W)
    elif arched: G.add(*tube(np.c_[arc_path(u, 10.05, w - .22, .36), np.full(21, nf)], 0, wh=(.05, .04)), W)
    else: G.bar(u - .06, 9.92, u + .06, top - .06, nf - .04, nf + .025, W, .008)
    if bal:
        b = .98; G.balcony(u - b, u + b, 7.2, .52, .15, brackets=[u - .72, u + .72], bw=.24, bh=.40, rail=None); balcony_rail(G, u - b + .06, u + b - .06, 7.2, .45); [G.put(box(.03, .24, .02, .004), 'Trim', [(u + sd * .72 + x, 6.93, .40) for x in (-.07, 0, .07)]) for sd in (-1, 1)]
        for sd in (-1, 1): G.put(_BL, 'Trim', (u + sd * .72, 6.60, .15), None, (.085, .085, .075)); [leaf(G, u + sd * .72, 6.67, .13, .19, .11, a_, .6) for a_ in (180, 145, 215)]
    return o
def low_rail(G, u0, u1, z=2.17, n=.16):
    G.bar(u0 - .05, FLOOR - .10, u1 + .05, z, -.02, n + .06, 'Trim', .012); strokes(G, rail_front(u1 - u0, .84, u1 - u0 > 1.6), lambda s, zz: (u0 + s, z + zz, n)); garland_iron(G, (u0 + u1) / 2, z, n, .84)
def basement_window(G, u, w=.95, z=.35, h=.82):
    o = Op(u, z, w, h, reveal=.28); G.window(o, 'Frame', bars=(1, 2), dirty=.7, curtain='none', depth=.7); G.sweep(o.poly, [(0, 0), (0, .02), (.05, .02), (.05, 0)], 'Trim', closed=True)
    for i in range(7): x = u - w / 2 + w * (i + .5) / 7; G.bar(x - .008, z, x + .008, z + h - .02, -.10, -.084, 'Iron', 0)
    for q in (.22, .60): G.bar(u - w / 2, z + q, u + w / 2, z + q + .012, -.098, -.086, 'Iron', 0)
    return o
def entablature(G, frames, dent=True):
    """Architrave, frieze, block cornice, zinc cover, painted attic and its zinc edge, mitred round the whole list of frames."""
    q = np.linspace(0, math.pi / 2, 6)
    for f in frames:
        G.use(f); L = f.L; r = lambda z, p, m='Trim', dr=0.: G.run(0, L, z, A(p), m, ends=('corner', 'corner'), drip=dr)
        r(10.99, [(0, 0), (.10, .0), (.10, .07), (.125, .08), (.125, .15), (.16, .17), (.17, .21), (.12, .215), (.05, .22)], dr=.3); r(11.20, [(.05, 0), (.05, .36)]); r(11.55, np.r_[[(.05, 0), (.08, .01)], np.c_[.08 + .10 * (1 - np.cos(q)), .02 + .10 * np.sin(q)], [(.20, .13), (.20, .175)]])
        r(11.72, [(.20, 0), (.20, .155)]); r(11.875, np.r_[[(.20, 0), (.52, 0), (.52, .16), (.535, .17), (.535, .20)], np.c_[.535 + .09 * np.sin(q), .21 + .20 * (1 - np.cos(q))], [(.64, .42), (.64, .475)]], dr=.75); r(12.35, [(.64, 0), (.645, .012), (.10, .07), (-.06, .08)], 'Zinc')
        r(12.40, [(-.06, 0), (-.06, .56), (-.03, .57), (-.03, .61), (-.06, .62)]); r(13.0, [(-.06, 0), (.015, .005), (.02, -.02), (.03, -.02), (.03, .05), (-.06, .09), (-.12, .16)], 'Zinc')
        if dent: g = .42; k = max(1, round(L / g)); G.put(merge(box(.215, .15, .30, .006), moved(box(.235, .03, .32, .004), (0, .062, .0))), 'Trim', [(L * (i + .5) / k, 11.795, .345) for i in range(k)])

# ------------------------------------------------------------------ roof
def slate_n(z): t = (z - SLATE0) / (SLATE1 - SLATE0); return -.10 - .80 * t - .08 * (1 - (1 - t) ** 3)        # cross section: steep, slightly kicked out at the foot
def slates(G, f, skip=(), top=None, real=True, dn=0.):
    """Diamond slates laid one by one on a steep slope; skip = [(u0, u1, z)] gaps for dormers up to z."""
    G.use(f); z1 = top or SLATE1; zs = np.linspace(SLATE0, z1, 7); sec = lambda a, b, zz, e: G.run(a, b, SLATE0, np.c_[[slate_n(z) + dn for z in zz], A(zz) - SLATE0], 'SlateC', ends=e, drip=0); cut = sorted(skip); x = 0.
    for a, b, zt in cut: sec(x, a, zs, ('corner' if x == 0 else 'open', 'open')); sec(a, b, [z for z in np.linspace(zt, z1, 4)], ('open', 'open')); x = b
    sec(x, f.L, zs, ('corner' if x == 0 else 'open', 'corner'))
    if not real: return
    W, H = .30, .34; row = H * .5; rn = np.random.default_rng(int(f.L * 100)); T = {m: ([], []) for m in ('Slate', 'SlateB', 'SlateC')}; nr = int((z1 - SLATE0) / row); hk = []
    for r in range(nr + 1):
        z = SLATE0 + r * row
        for i in range(int((f.L + 2.4) / W) + 1):
            u = -1.2 + (i + (.5 if r % 2 else 0)) * W; a, b = z - H * .56, z + H * .5; pts = A([(u, a), (u + W * .52, z), (u, b), (u - W * .52, z)])
            if a < SLATE0 - .01: pts = pts[1:] if z < SLATE0 + .02 else np.r_[[(u - .055, SLATE0), (u + .055, SLATE0)], pts[1:]]
            pts[:, 1] = np.clip(pts[:, 1], SLATE0, z1); nn = slate_n(z) + dn; lo, hi = nn * f.m0 * -1, f.L + nn * f.m1
            if pts[:, 0].min() < lo - .02 or pts[:, 0].max() > hi + .02 or np.ptp(pts[:, 1]) < .05: continue
            if any(s0 - .10 < u < s1 + .10 and z < zt + .03 for s0, s1, zt in cut): continue
            lift = lambda p: .004 + .016 * np.clip((b - p[:, 1]) / (b - a), 0, 1) + rn.uniform(0, .003); k = len(pts); g = np.array([slate_n(q) + dn for q in pts[:, 1]]); V = np.r_[np.c_[pts, g + lift(pts)], np.c_[pts, g - .004]]; m = ('Slate', 'Slate', 'SlateB', 'SlateB', 'SlateC')[rn.integers(5)]; vs, fs = T[m]; o = sum(map(len, vs)); vs.append(V); fs += [[o] + [o + j, o + j + 1] for j in range(1, k - 1)]
            if a >= SLATE0 and rn.random() < .93: hk.append((u, a + .012, slate_n(a) + dn + .026))
            for j in range(k):
                j2 = (j + 1) % k
                if pts[j, 1] < z or pts[j2, 1] < z: fs += [[o + j, o + j + k, o + j2 + k], [o + j, o + j2 + k, o + j2]]
    if hk: G.put(box(.075, .020, .012), 'SlateHook', hk)
    for m, (vs, fs) in T.items():
        if vs: G.add(np.concatenate(vs), [np.array(fs)], m)
def roof(G, F, drum=.0):
    """Ridge roll, hips, flat zinc top and chimneys."""
    fr = list(F.values()); n1 = slate_n(SLATE1)
    for f in fr:
        G.use(f); a = np.radians(np.linspace(-60, 200, 12)); big = f.name == 'arc'; r = .195 if big else .15; bz = .27 if big else .02; c = (n1 + bz, .15 + (.06 if big else 0))
        if big: G.run(-.02, f.L + .02, SLATE1 - .16, [(n1 + .19, -.04), (n1 + .32, .0), (n1 + .32, .05), (n1 + .25, .13), (n1 + .22, .20)], 'Zinc', ends=('cut', 'cut'), drip=0)
        else: G.run(0, f.L, SLATE1 - .10, [(n1 + .03, 0), (n1 + .07, .01), (n1 + .07, .04), (n1 + .03, .10)], 'Zinc', ends=('corner', 'corner'), drip=0)
        G.run(-.03 if big else 0, f.L + .03 if big else f.L, SLATE1, np.c_[c[0] + r * np.cos(a), c[1] + r * np.sin(a)], 'Zinc', ends=('cut', 'cut') if big else ('corner', 'corner'), drip=0)
        if big:
            G.run(0, f.L, SLATE1, [(n1 + .20, -.02), (n1 + .22, .22), (n1 - .30, .24)], 'Zinc', ends=('cut', 'cut'), drip=0)
            for u in (0, f.L): G.bar(u - .02, SLATE1 - .12, u + .02, SLATE1 + .26, n1 - .30, n1 + .30, 'Zinc', .004); G.put(moved(extrude(circle(0, 0, r + .004, 20), -.012, .012), rot=('z', 90)), 'Zinc', (u - .03 if u == 0 else u + .03, SLATE1 + c[1], c[0]))
        k = max(1, round(f.L / 1.9)); arc = np.c_[c[0] + (r + .006) * np.cos(a), c[1] + SLATE1 + (r + .006) * np.sin(a)]
        for i in range(1, k): u = f.L * i / k; G.add(*tube(np.c_[np.full(12, u), arc[:, 1], arc[:, 0]], 0, wh=(.05, .010), up=(1, 0, 0)), 'Zinc')
        zz = np.linspace(SLATE0 - .02, SLATE1, 6)
        if abs(f.m1) > .02 and not f.R: G.add(*tube([(f.L + slate_n(z) * f.m1, z, slate_n(z) + .015) for z in zz], .045, 8), 'Zinc')
    ne, ar = F['ne'], F['arc']; zz = np.linspace(SLATE0, SLATE1, 6)
    G.use(ar); [(G.add([(u, z, slate_n(z) - .02) for z in zz] + [(u, z, slate_n(z) + .20) for z in zz], [[[i, i + 1, i + 7, i + 6] for i in range(5)]], 'Zinc'), G.add([(u + .006, z, slate_n(z) - .02) for z in zz] + [(u + .006, z, slate_n(z) + .20) for z in zz], [[[i + 6, i + 7, i + 1, i] for i in range(5)]], 'Zinc'), G.add(*tube([(u, z, slate_n(z) + .215) for z in zz], .035, 6), 'Zinc')) for u in (.0, ar.L)]; G.add(*tube([(ar.L * .52, z, slate_n(z) + .235) for z in np.linspace(SLATE0 + .3, SLATE0 + 1.75, 5)], 0, wh=(.05, .02)), 'Zinc')
    P = [];
    for f in fr:
        us = np.linspace(0, f.L, 9)[:-1] if f.R else [0]
        for u in us: P.append(f.world(A([u + (0 if f.R else -n1 * f.m0 * 0 - n1 * f.m0 * 1.0), 0, n1]))[:2])
    P = A(P); G.xyz(np.c_[P, np.full(len(P), SLATE1 + .16)], [K.tess(P)], 'Zinc')
    G.use(ne)
    def stack(u0, u1, n, d, z1, pots, mat='Brick'):
        G.bar(u0, 15.4, u1, z1 - .30, n - d / 2, n + d / 2, mat, .006)
        for i, e in enumerate((.04, .08, .12)): G.bar(u0 - e, z1 - .30 + i * .075, u1 + e, z1 - .23 + i * .075, n - d / 2 - e, n + d / 2 + e, mat, .004)
        G.bar(u0 - .16, z1 - .075, u1 + .16, z1, n - d / 2 - .16, n + d / 2 + .16, 'StoneRoof', .02); G.put(lathe([(.075, 0), (.08, .02), (.055, .05), (.055, .17), (.085, .175), (.085, .20), (.03, .24)], 10), 'Zinc', [(u0 + (u1 - u0) * (i + .5) / pots, z1, n) for i in range(pots)])
    stack(2.95, 6.05, -4.2, .62, 16.98, 5); stack(6.75, 8.95, -4.2, .62, 16.98, 6); stack(.95, 3.0, -7.4, .6, 16.95, 5)
def dormer(G, u, z=SLATE0 + .06, front=-.02):
    """Stone dormer: flared foot, narrow arched window, eyebrow hood with flat ears, rows of small drops."""
    T = 'Trim'; o = Op(u, z + .14, .60, 1.26, 'arch', reveal=.16); t = np.linspace(0, 1, 7); fl = .56 + .13 * (1 - t) ** 2.2; H = z + 1.18; side = np.c_[u + fl, z + .62 * t]; top = arc_path(u, H, 1.12, .42, 12); front_ = np.r_[side, top, (side * [-1, 1] + [2 * u, 0])[::-1]]
    with G.at(0, 0, front):
        G.wall(front_, [o], T, back=-1.25); G.window(o, 'FrameWhite', bars=(1, 2), transom=.82, top=(2, 1), frame=.05, leaf=.04, curtain='none', depth=.55, dirty=.3); G.sweep(o.head_path, [(0, 0), (.0, .03), (.05, .035), (.07, .02), (.07, 0)], T); G.run(u - .69, u + .69, z - .06, profile('sill', .10, .08), T, drip=.5)
        path = np.r_[[(u + .80, H + .03), (u + .60, H + .03)], arc_path(u, H + .03, 1.12, .44, 16)[1:-1], [(u - .60, H + .03), (u - .80, H + .03)]]; pr = [(-.03, -1.15), (-.03, .04), (.0, .05), (.02, .10), (.055, .12), (.06, .17), (.11, .18), (.12, .16), (.125, -1.15)]; G.sweep(path, pr, T); G.sweep(path, [(.124, -1.15), (.125, .17), (.14, .19), (.145, .17), (.145, -1.15)], 'Zinc')
        for sd in (-1, 1):
            for j in range(5): G.put(_BL, T, [(u + sd * .43, H - .16 - j * .105, .012), (u + sd * .51, H - .16 - j * .105, .012)], None, (.019, .034, .020)); G.put(_BL, T, [(u + sd * .565, H - .16 - j * .105, -.10 - .10 * i) for i in range(5)], None, (.020, .034, .026))
            leaf(G, u + sd * .43, H - .14, .0, .13, .10, 0, .3)
        leaf(G, u, H + .16, .02, .20, .14, 0, .4); G.rosette(u, H + .20, .05, .02, 5)
    return (u - .60, u + .60, z + 1.42)

# ------------------------------------------------------------------ entrance on the Dacia side, traced from the close-up photo
PX = lambda x, y, x0=721.: ((x - x0) / 646., (2650. - y) / 646.)
def door_iron():
    """Bars of one leaf (centre x = 0) in metres."""
    b, c = .019, .015; P = lambda *q: [PX(*p) for p in q]; S = []
    def both(p, w): S.append((A(p), w)); S.append((A(p) * [-1, 1], w))
    both(P((721, 725), (563, 725), (563, 970), (590, 978), (606, 998), (613, 1025), (613, 2070), (604, 2098), (585, 2112), (565, 2115), (565, 2285), (695, 2285), (695, 2170), (598, 2170), (598, 2250), (657, 2250), (657, 2140), (675, 2126), (685, 2100), (685, 1060)), b)
    both(P((685, 1062), (678, 1040), (662, 1030)), c); both(np.r_[P((662, 1030)), spiral(0, 0, .026, .007, 80, 1.2, 12) * [-1, 1] + PX(647, 1046)], c); S.append((P((613, 1108), (829, 1108)), b)); S.append((P((680, 1963), (762, 1963)), .03)); S.append((P((680, 1445), (762, 1445)), .024))
    for r, zc in ((125, 906), (93, 900)): S.append((np.r_[circle(*PX(721, zc), r / 646., 36), circle(*PX(721, zc), r / 646., 36)[:1]], b))
    S.append((np.r_[circle(*PX(721, 745), 22 / 646., 14), circle(*PX(721, 745), 22 / 646., 14)[:1]], c))
    both(np.r_[P((640, 822), (643, 790), (640, 765)), spiral(0, 0, .042, .010, 0, 1.3, 16) + PX(606, 768)], c); both(P((640, 822), (600, 800), (596, 775)), c); both(np.r_[P((690, 770), (668, 782), (650, 770)), spiral(0, 0, .022, .008, 200, 1., 10) + PX(672, 752)], c)
    both(np.r_[P((655, 900), (658, 885), (675, 880)), spiral(0, 0, .032, .008, 80, 1.5, 18) * [1, 1] + PX(677, 905)], c); both(P((658, 885), (676, 868), (680, 852), (670, 845), (662, 852)), c)
    for y in (1112, 1963): both(spiral(*PX(580, y), .046, .008, 0, 2.3, 34), c)
    S.append((np.r_[P((700, 1090)), spiral(0, 0, .045, .008, 200, 1.9, 24) + PX(721, 1064)], c)); return S
def side_iron():
    b = .019; S = []; X = lambda x, y: ((x - 411) / 646., (2650 - y) / 646.); P = lambda *q: A([X(*p) for p in q])
    def both(p, w=b): S.append((A(p), w)); S.append((A(p) * [-1, 1], w))
    both(P((338, 722), (338, 895), (354, 895), (354, 2105), (341, 2105), (341, 2285), (400, 2285), (400, 2147), (373, 2147), (373, 2245))); both(P((370, 755), (370, 872), (397, 872), (397, 722)))
    for a, e in ((890, 1115), (1215, 1440), (1555, 1785), (1885, 2110)):
        t = np.linspace(0, math.pi, 10); r = .058; z1, z0 = X(0, a)[1], X(0, e)[1]; S.append((np.r_[np.c_[r * np.cos(t), z1 - r + r * np.sin(t)], np.c_[-r * np.cos(t), z0 + r - r * np.sin(t)], [(r, z1 - r)]], b))
    for y in (1165, 1498, 1835): S.append((np.r_[circle(0, X(0, y)[1], .058, 20), circle(0, X(0, y)[1], .058, 20)[:1]], b)); both([(.058, X(0, y)[1]), (.112, X(0, y)[1])], .012)
    return S
def entrance(G, u, z=.12):
    """Iron and glass double door with side lights, lamp beam, fan-shaped marquise and stone jambs. Returns the wall opening."""
    D = 'DoorIron'; w, h = 1.98, 3.12; nb = -.42; o = Op(u, z, w, h, reveal=.62)
    with G.at(u, z, nb):
        for sd in (-1, 1): G.bar(sd * .99 - (.07 if sd > 0 else 0), 0, sd * .99 + (0 if sd > 0 else .07), h, -.10, .06, D); G.bar(sd * .655 - .045, 0, sd * .655 + .045, 2.98, -.08, .07, D, .01); G.add(*tube([(sd * .655, a, .085) for a in (0, 2.98)], .022, 8), D)
        G.bar(-.99, 2.98, .99, h, -.10, .09, D, .01); G.run(-.99, .99, 3.05, profile('crown', .10, .07), D, n=.09, ends=('cut', 'cut'), drip=0); G.bar(-.028, .02, .028, 2.98, -.03, .05, D, .008); G.put(lathe([(.045, 0), (.045, .012), (.028, .03), (0, .035)], 14), 'Lamp', [(x, 3.02, .09) for x in (-.55, -.18, .18, .55)], ('u', 90)); [G.add(*tube(np.c_[circle(x, 3.02, .048, 14), np.full(14, .095)], .006, 5, closed=True), 'Bronze') for x in (-.55, -.18, .18, .55)]
        for sd in (-1, 1):
            c = sd * .318
            for a, b in ((-.29, -.262), (.262, .29)): G.bar(c + a, .02, c + b, 2.96, -.03, .035, D)
            G.bar(c - .27, .02, c + .27, .55, -.02, .02, D); G.run(c - .27, c + .27, .50, profile('string', .05, .03), D, n=.02, ends=('cut', 'cut'), drip=0); G.sweep(rect(c - .175, .15, c + .175, .37), [(-.018, .018), (-.012, .034), (.012, .034), (.018, .018)], D, closed=True); G.bar(c - .27, .02, c + .27, .10, .0, .032, D); G.bar(c - .27, 2.93, c + .27, 2.98, -.03, .035, D)
            G.plate(rect(c - .268, .55, c + .268, 2.94), -.012, -.004, 'Glass'); strokes(G, door_iron(), lambda s, zz: (c + s, zz, .012), D, .016, .3);
            for y, k in ((2042, .046), (2085, .054), (2132, .062), (2182, .078)): zz = (2650 - y) / 646; G.put(_BL, 'Bronze', [(c - k * .45, zz, .022), (c, zz, .034), (c + k * .45, zz, .022)], None, (k * .42, k * .95, k * .34))
            zz = (2650 - 2228) / 646; G.put(_BL, 'Bronze', (c, zz, .03), None, .02); [G.put(_BL, 'Bronze', (c + .04 * math.cos(q_), zz + .04 * math.sin(q_), .02), ('n', math.degrees(q_) - 90), (.022, .042, .014)) for q_ in np.arange(4) * math.pi / 2 + math.pi / 4]
            for y, k in ((790, .040), (838, .058), (885, .044)): zz = (2650 - y) / 646; G.put(_BL, 'Bronze', [(c - k * .4, zz, .025), (c, zz, .036), (c + k * .4, zz, .025)], None, (k * .42, k * .95, k * .34))
            x = sd * .825
            G.bar(x - .125, .02, x + .125, .55, -.02, .02, D); G.sweep(rect(x - .04, .16, x + .04, .36), [(-.012, .018), (-.008, .032), (.010, .032), (.014, .018)], D, closed=True); G.plate(rect(x - .125, .55, x + .125, 2.98), -.012, -.004, 'Glass'); strokes(G, side_iron(), lambda s, zz: (x + s, zz, .012), D, .016, .3)
            G.add(*tube([(sd * .655, 2.1, .085), (sd * .655, 2.55, .12), (sd * .665, 2.98, .20)], .016, 7), D); [oak(G, sd * .655, 2.08 + y, .10, h_, a_, 'Bronze') for y, h_, a_ in ((0, .20, 180), (.04, .15, -60), (.04, .15, 60), (.12, .16, -35), (.12, .16, 35), (.18, .20, 0))]
            G.put(box(.022, .20, .02, .004), 'RailBrass', (sd * .045, 1.10, .05)); G.add(*tube([(sd * .045, 1.12, .06), (sd * .045, 1.12, .10), (sd * .13, 1.12, .10)], .011, 8), 'RailBrass')
        # lit hall: deep box with a stair and a curved railing
        G.wall((-1.02, 0, 1.02, 3.2), (), 'RoomLit', n=-3.2); Y = [(-1.02, 0, -.1), (-1.02, 0, -3.2), (-1.02, 3.2, -3.2), (-1.02, 3.2, -.1)]; G.add(Y, [[[0, 3, 2, 1]]], 'RoomLit'); G.add(A(Y) * [-1, 1, 1], [[[0, 1, 2, 3]]], 'RoomLit'); G.add([(-1.02, .005, -.62), (1.02, .005, -.62), (1.02, .005, -3.2), (-1.02, .005, -3.2)], [[[0, 1, 2, 3]]], 'Paving'); G.add([(-1.02, 3.2, -.62), (1.02, 3.2, -.62), (1.02, 3.2, -3.2), (-1.02, 3.2, -3.2)], [[[0, 3, 2, 1]]], 'RoomLit')
        for i in range(8): G.bar(-1.0, .0, 1.0, .165 * (i + 1), -1.35 - .29 * (i + 1), -1.35 - .29 * i, 'Step', .01)
        for sd in (-1, 1): G.railing([(sd * .92, -1.3), (sd * .92, -3.1)], .9, .85, 'scroll', 'Iron'); 
        G.put(lathe([(0, 0), (.05, .03), (.16, .10), (.18, .16), (.10, .20), (.02, .22), (.015, .62)], 14), 'Lamp', (0, 2.5, -1.1))
        # smooth stone jambs with rounded outer edge and fine joints, foot flaring sideways, plinth with zinc cover (all from the door photo)
        e = -nb; q = np.linspace(0, math.pi / 2, 6)
        for sd in (-1, 1):
            shaft = np.r_[[(1.0, -.1), (1.0, e + .06), (1.02, e + .10)], np.c_[1.24 + .10 * np.sin(q), e + .10 * np.cos(q)], [(1.34, -.1)]] * [sd, 1]; zs = np.r_[1.56, np.arange(1.90, 3.3, .354), 3.30]
            for a, b in zip(zs, zs[1:]): G.put(extrude(shaft, a + .004, b - .004, 'z'), 'Trim')
            G.put(extrude(shaft * [1, 1] - [0, .012], 1.5, 3.3, 'z'), 'Trim'); t = np.linspace(0, math.pi / 2, 10); foot = np.r_[[(.995, 1.10), (1.72, 1.10), (1.72, 1.23)], np.c_[1.36 + .33 * (1 - np.sin(t)), 1.24 + .27 * (1 - np.cos(t)) ** .8 + .0], [(1.36, 1.56), (.995, 1.56)]] * [sd, 1]
            G.plate(foot, -.1, e + .22, 'Trim')
            a, b = sorted((sd * .995, sd * 1.62)); G.bar(a, -.12, b, 1.10, -.10, e + .24, 'Trim', .012); G.run(*sorted((sd * 1.30, sd * 1.80)), .84, A([(0, 0), (.03, .01), (.04, .05), (.02, .08), (.06, .10), (.07, .15), (0, .17)]), 'Trim', n=e + .24, drip=0); G.bar(*[v for p_ in ((sorted((sd * 1.30, sd * 1.82))[0], 1.095), (sorted((sd * 1.30, sd * 1.82))[1], 1.125)) for v in p_], 0, e + .33, 'Zinc', .008)
    # marquise
    zc = z + 3.16; Wd, Dp = 2.05, 1.65; nr = 13; an = np.radians(np.linspace(4, 176, nr)); rim = lambda a, k=1.: (u + Wd * k * math.cos(a), zc + .38 * math.sin(a) ** .8 * k + .06, .02 + Dp * k * abs(math.sin(a)) ** .75); root = lambda a: (u + .92 * math.cos(a), zc + .06, .02 + .10 * math.sin(a)); fine = np.radians(np.linspace(4, 176, 49))
    V = A([root(a) for a in fine] + [rim(a) for a in fine]); i = np.arange(48); G.add(V, [np.c_[i, i + 1, i + 50, i + 49]], 'Glass_Canopy'); G.add(*tube([rim(a) for a in fine], 0, wh=(.05, .06)), D); G.add(*tube([root(a) for a in fine], .025, 6), D)
    for a in an: p, q = A(root(a)), A(rim(a)); m = (p + q) / 2 + [0, .05, 0]; G.add(*tube([p * (1 - t) ** 2 + 2 * m * t * (1 - t) + q * t * t for t in np.linspace(0, 1, 7)], 0, wh=(.028, .04)), D)
    for a0, a1 in zip(an, an[1:]): t = np.linspace(0, 1, 9); P = [A(rim(a0 + (a1 - a0) * x)) - [0, .03 + .09 * math.sin(math.pi * x), 0] for x in t]; G.add(*tube(P, .009, 5), D)
    for sd in (-1, 1):
        x = u + sd * .66; t = np.linspace(0, 1, 16); hi = np.c_[x + sd * .42 * t, zc + .02 + .30 * t ** .8, .06 + 1.32 * t]; lo = np.c_[x + sd * .42 * t, zc - 1.02 + 1.26 * np.sin(t * math.pi / 2) ** .9, -.30 + 1.62 * t ** 1.5]; G.add(*tube(hi, 0, wh=(.03, .035)), D); G.add(*tube(lo, 0, wh=(.03, .035)), D)
        for i in range(3, 15, 2): c = (hi[i] + lo[i]) / 2; r = np.linalg.norm(hi[i] - lo[i]) * .40; s = spiral(0, 0, r, r * .2, 90 * i, 1.6, 20); G.add(*tube(np.c_[c[0] + s[:, 0] * .15, c[1] + s[:, 1], c[2] + s[:, 0]], .008, 5), D)
        G.add(*tube(np.r_[[hi[-1]], np.c_[np.full(14, hi[-1][0]), hi[-1][1] - .09 + spiral(0, 0, .09, .02, 90, 1.4, 14)[:, 1], hi[-1][2] + spiral(0, 0, .09, .02, 90, 1.4, 14)[:, 0]]], .011, 6), D)
    G.bar(u - 1.9, -.05, u + 1.9, .06, 0, 1.15, 'Paving', .012); G.bar(u - 1.55, .0, u + 1.55, z, -.40, .72, 'Paving', .012); return o

# ------------------------------------------------------------------ facades
def bands(L, z0, z1): return K.blocks(0, L, z0, z1, JOINT, None, .016, .012)
def shell(G, f, ops, mat='Wall', joints=True, z0=0., z1=11.05, plinth=True):
    """Main wall of one facade with thin horizontal joints and its stone plinth. Openings that cross the plinth line are cut in two."""
    G.use(f); base = max(PL, z0); up = [o for o in ops if o.z >= base]; lo = [o for o in ops if o.z + o.h <= base]; thru = [o for o in ops if o not in up and o not in lo]; cut = lambda o, s: Op(0, 0, 0, 0, pts=K.clip(o.poly, 1, base, s), reveal=o.reveal)
    G.wall((0, base, f.L, z1), up + [cut(o, 1) for o in thru], mat, raised=bands(f.L, base, z1) if joints else (), n=-.012 if joints else 0.)
    if z0 >= PL: return
    G.wall((0, 0, f.L, PL), [cut(o, -1) for o in thru] + lo, mat, n=.04, back=-.05); x = 0.
    for o in sorted(thru, key=lambda o: o.u) + [None]: e = o.u - o.w / 2 - .80 if o else f.L; G.run(x, e, PL - .07, profile('plinthcap', .11, .07), 'Trim' if mat == 'Wall' else mat, n=.03, ends=('corner' if x == 0 else 'cut', 'corner' if o is None else 'cut'), drip=.4); x = o.u + o.w / 2 + .80 if o else x
def pipe(G, u, n=.13, z0=.15):
    G.bar(u - .13, 12.62, u + .13, 12.98, -.08, .11, 'PipeBlue', .03); G.downpipe(u, z0, 10.6, n, .058, 'PipeBlue'); G.add(*tube([(u, 12.64, .02), (u, 12.45, .10), (u, 12.36, .72), (u, 12.0, .73), (u, 11.70, .64), (u, 11.35, .34), (u, 11.0, .22), (u, 10.62, n)], .058, 12, up=(1, 0, 0)), 'PipeBlue')
def bay(G, u, orn, c0, c1, sill=False, narrow=False, w=None, hood=False, lit=False):
    """One full bay: ground floor window, balcony window with its keystone, basement window. Returns the holes."""
    o = [low_window(G, u, w or (1.08 if narrow else 1.45), 6.02 if narrow else 6.05, z=2.92 if sill else 2.15, ornate=orn, curtain=c0, narrow=narrow, sill=sill, band=.19 if narrow else .30, lit=lit), up_window(G, u, 1.10 if narrow else 1.22, oval=not narrow, arched=narrow, curtain=c1)]
    wings(G, u, w=.84 if narrow else .92); o.append(basement_window(G, u, .8 if narrow else .95)); return o
def annex(G, N):
    """Low rear wing in the court: one storey, thin pilasters, arched windows, overhanging gutter. Its height and style are seen at the edge of one photo, its length is only the mapped outline."""
    for n, us in (('r3', (1.9, 5.0)), ('r2', (2.4, 6.0, 9.4)), ('r1', (3.4,)), ('r0', (2.4, 6.4)), ('wlow', ())):
        f = N[n]; G.use(f); ops = []
        for u in us:
            o = Op(u, 1.45, 1.15, 2.75, 'arch', reveal=.24); G.window(o, 'FrameWhite', bars=(2, 4), transom=1.95, top=(4, 1), dirty=.2, depth=.9); G.surround(o, .16, .05); G.sill(o); ops.append(o)
        shell(G, f, ops, 'WallRear', joints=False, z1=5.35)
        if n != 'wlow':
            for u in (.42, f.L - .42): G.wall((u - .21, 0, u + .21, 5.3), (), 'WallRear', raised=[(rect(u - .13 + .09 * i, 3.9, u - .13 + .09 * i + .05, 4.75), -.03) for i in range(3)], n=.09, back=-.09); G.run(u - .21, u + .21, 4.95, profile('crown', .22, .10), 'StoneRoof', n=.09, drip=0)
        e = lambda i: ('open' if (n, i) in (('wlow', 0), ('r3', 1)) else 'corner'); E_ = (e(0), e(1)); G.run(0, f.L, 5.30, [(0, 0), (.06, .02), (.06, .28), (.10, .32), (.10, .40)], 'WallRear', ends=E_, drip=.3); G.run(0, f.L, 5.70, profile('cornice', .38, .42), 'WallRear', ends=E_, drip=.5); G.gutter(0, f.L, 6.12, .36, ends=E_, mat='PipeBlue')
    P = [N[n].world(A([0, 0, .30]))[:2] + 0 for n in ('wlow', 'r0', 'r1', 'r2', 'r3')] + [N['r3'].world(A([N['r3'].L, 0, .0]))[:2]]; P = A(P)
    P[0] = N['wlow'].world(A([0, 0, .30]))[:2]
    for k, n in ((1, 'r0'), (2, 'r1'), (3, 'r2'), (4, 'r3')): f = N[n]; P[k] = f.world(A([-.30 * f.m0, 0, .30]))[:2]
    G.mansard(P, 6.08, [(0, 0), (2.6, .95)], 'RoofGrey', edges=[0, 1, 2, 3, 4], top='flat'); G.use(N['r2']); G.ac_unit(4.2, 2.9)
def house(path):
    K.clear(); materials(); B, F, N = site(); G = K.Geo('no3', B, seed=11); ne, ar, da, s0, rt, s1 = (F[k] for k in ('ne', 'arc', 'dacia', 'se0', 'ret', 'se1'))
    # --- square front, three bays, all measured
    G.use(ne); bays = (2.13, 5.62, 9.10); pil = (.40, 3.90, 7.35, 10.85); ops = []
    for i, u in enumerate(bays): ops += bay(G, u, 0 if i == 1 else 2, ('sides', 'none', 'sheer')[i], ('sheer', 'sides', 'none')[i]); a, b = pil[i] + .47, pil[i + 1] - .47; low_rail(G, a + .06, b - .06)
    shell(G, ne, ops); pilaster(G, .40, ext=(.10, 0)); [pilaster(G, u) for u in pil[1:]]; pipe(G, 11.42, .14)
    for u in bays: ne.mark('stain', u, 5.9, 2.0, 1.1, k=.35).mark('stain', u, 1.55, 2.2, .55, k=.5)
    ne.mark('patch', 6.55, 8.9, .5, .6, (.56, .54, .48), .6).mark('stain', 11.1, 9.6, .8, 1.5, k=.5)
    # --- round corner
    G.use(ar); c = 2.02; shell(G, ar, [low_window(G, c, 1.08, 6.02, ornate=1, narrow=True, band=.17, curtain='sides'), up_window(G, c, 1.12, bal=False, arched=True, curtain='sheer'), basement_window(G, c, .8)]); wings(G, c, w=.84); low_rail(G, .35, ar.L - .35)
    b0, b1, d = .14, ar.L - .10, .52; G.balcony(b0, b1, 7.2, .60, .17, brackets=[.55, ar.L - .42], bw=.30, bh=.46, rail=None); strokes(G, rail_front(b1 - b0 - .12, .88), lambda s, zz: (b0 + .06 + s, 7.2 + zz, d), d=.10); garland_iron(G, c, 7.2, d, .88)
    for u in (b0 + .12, b1 - .12): strokes(G, rail_front(d - .02, .88, False), lambda s, zz: (u, 7.2 + zz, s))
    for u in (b0 + .28, b0 + 1.25, b1 - 1.25, b1 - .28): G.put(box(.034, .93, .034, .004), 'Iron', (u, 7.66, d))
    G.bracket(c, 7.02, .30, .50, .42); pipe(G, ar.L - .12, .14)
    # --- south-east side: first bay traced from its close-up, then the step and the projecting body with the entrance
    G.use(s1); L = s1.L; u = L - 3.0; shell(G, s1, bay(G, u, 2, 'none', 'sides', sill=True, lit=True)); pilaster(G, L - .40, ext=(0, .10)); pilaster(G, L - 5.40); pipe(G, u + 1.62, .14)
    for x, z in ((u + 1.28, 5.42), (u + .92, 10.28)): G.bar(x - .15, z - .13, x + .15, z + .13, 0, .012, 'FrameWhite', .004); G.vent(x, z - .09, .22, .18, 'FrameWhite', .012)
    s1.mark('stain', u + 1.5, 6.2, 1.7, 4.6, k=.62).mark('patch', u + 1.25, 7.9, .7, .5, (.60, .59, .55), .5).mark('patch', u - .95, 6.85, .3, .3, (.70, .69, .66), .8)
    G.use(rt); shell(G, rt, ()); pilaster(G, .33, ext=(.10, 0)) if rt.L > .9 else None
    G.use(s0); L = s0.L; e = L - 4.05; ops = [entrance(G, e)]; ops.append(low_window(G, e, 1.45, 6.05, z=3.78, ornate=2, iron=True, curtain='none', lit=True, sill=False)); ops.append(up_window(G, e, 1.22, oval=True, curtain='sides')); wings(G, e); ops += bay(G, L - 9.35, 2, 'sides', 'blind', sill=True)
    shell(G, s0, ops); pilaster(G, L - .40, ext=(0, .10)); pilaster(G, L - 7.30); pilaster(G, .42); pipe(G, L - 6.55, .14)
    # the corner pilaster of the projecting body turns round the step
    G.use(rt); T = 'Trim'; [G.bar(-.10, a, .52, b, -.02, n_, T, .008) for a, b, n_ in ((0, 3.10, .15), (3.08, 3.45, .19), (3.45, 3.72, .16), (6.58, 7.02, .15), (10.80, 10.99, .20))]; G.wall((-.10, 3.7, .48, 6.6), (), T, raised=[(rect(x - .033, 5.04, x + .033, 6.14), -.048) for x in (.06, .19, .32)], n=.11, back=-.11); G.wall((-.10, 7.0, .48, 10.85), (), T, raised=K.blocks(-.10, .48, 7.0, 10.85, .42, None, .012, .010), n=.09, back=-.09)
    # --- Dacia projection: pilaster rhythm repeated; only the end of its hood and gable shows in a photo
    G.use(da); L = da.L; m = L / 2; dp = (.62, m - 1.62, m + 1.62, L - .42); db = ((dp[0] + dp[1]) / 2, (dp[2] + dp[3]) / 2); ops = bay(G, m, 2, 'sheer', 'sides'); low_rail(G, m - 1.08, m + 1.08)
    for i, u in enumerate(db): ops += bay(G, u, 1, ('sheer', 'sides')[i], ('sides', 'none')[i], narrow=True); low_rail(G, u - .60, u + .60)
    G.bar(m - 1.02, 10.76, m + 1.02, 10.82, 0, .72, 'Trim', .01); G.run(m - 1.02, m + 1.02, 10.82, profile('cornice', .22, .14), n=.70, back=0, drip=.6); G.sheet(m - 1.12, m + 1.12, 11.045, .84, 'Zinc', True); [G.bracket(m + sd * .92, 10.76, .20, .62, .56) for sd in (-1, 1)]; shell(G, da, ops); [pilaster(G, u) for u in dp]
    gz, gt = 12.42, 14.28; o = Op(m, 13.05, .95, 1.10, 'arch', reveal=.18); q = np.linspace(0, 1, 9); sd_ = np.c_[m + 1.02 + .55 * (1 - q) ** 2.4, gz + 1.45 * q]; body = np.r_[sd_, [(m + 1.02, gt), (m - 1.02, gt)], (sd_ * [-1, 1] + [2 * m, 0])[::-1]]
    G.wall(body, [o], 'Trim', n=.02, back=-1.6); G.window(o, 'FrameWhite', bars=(1, 3), curtain='none', depth=.8, dirty=.3); G.surround(o, .12, .05, foot=False); G.run(m - 1.02, m + 1.02, gt - .10, profile('cornice', .34, .24), n=.02, back=-1.6, drip=.6); G.bar(m - 1.24, gt + .23, m + 1.24, gt + .27, -1.6, .25, 'Zinc', .008); [oak(G, m, 14.12, .03, .15, a_) for a_ in (-90, 90, 0, 180)]
    for sd in (-1, 1): volute(G, m + sd * 1.18, 12.86, .03, .20, -sd, 2.0, .05); volute(G, m + sd * 1.02, 13.62, .03, .12, sd, 1.8, .035); leaf(G, m + sd * .95, 12.95, .03, .45, .2, 0, .3); G.put(box(.05, .06, .30, .01), 'Trim', [(m + sd * 1.04, 13.6, -.4), (m + sd * 1.04, 13.95, -.4)])
    # --- set-back Dacia wing: same storeys and cornice, plainer; not visible in any photo
    for n, us in (('d8', ()), ('d9', (2.2, 5.4, 8.6, 11.8)), ('d10', ()), ('d11', (2.4, 6.6))):
        G.use(F[n]); ops = []
        for u in us: ops += [low_window(G, u, 1.08, 5.85, narrow=True, band=.18, curtain='auto'), up_window(G, u, 1.05, bal=False), basement_window(G, u, .8)]; low_rail(G, u - .66, u + .66); strokes(G, rail_front(1.04, .84, False), lambda s, zz: (u - .52 + s, 7.2 + zz, .025))
        shell(G, F[n], ops)
    # --- west and the main block's back wall above the low wing: plain; only a scrap of worn gable shows in a photo
    for n, us in (('west', (3., 7.2, 11.4, 15.6, 19.4)), ('south', (3.2, 7.4, 14.6, 19.0))):
        f = F[n]; G.use(f); ops = []
        for i, u in enumerate(us):
            for z, h in ((3.0, 2.4), (7.75, 2.2)):
                if u > f.L - 1. or (n == 'south' and z < 6.5): continue
                o = Op(u, z, 1.05, h, reveal=.22); G.window(o, 'FrameWhite', bars=(1, 3), transom=h * .72, dirty=.3); G.sill(o, mat='WallRear'); ops.append(o)
        shell(G, f, ops, 'WallRear', joints=False, z0=5.0 if n == 'south' else 0.)
    for u, z, w, h in ((5.3, 7.2, 1.5, 1.1), (11.2, 8.6, 2.2, 1.6), (17.0, 7.4, 1.8, 2.2), (21., 9.2, 1.4, 1.2)): F['south'].mark('flake', u, z, w, h, on='WallRear')
    G.use(F['west']); G.ac_unit(9.3, 8.0); G.ac_unit(17.6, 3.2); [pipe(G, u, .12) for u in (.6, 13.4)]; G.use(F['south']); G.ac_unit(10.9, 8.3); pipe(G, 12.6, .12, 6.9); G.use(F['d9']); pipe(G, .5, .12); annex(G, N)
    # --- cornice, attic, roof
    entablature(G, [s0, rt, s1, ne, ar, da, F['d8'], F['d9'], F['d10'], F['d11']]); entablature(G, [F['west'], F['south']], dent=False)
    G.use(ne); slates(G, ne, [dormer(G, u) for u in bays]); G.use(s1); slates(G, s1, [dormer(G, s1.L - 3.0)]); G.use(s0); slates(G, s0, [dormer(G, u) for u in (s0.L - 4.05, s0.L - 9.35)]); slates(G, rt); slates(G, ar, dn=.20); slates(G, da, [(m - 1.0, m + 1.0, 14.35)])
    G.use(F['d9']); slates(G, F['d9'], [dormer(G, u) for u in (3.8, 10.2)]); [slates(G, F[k]) for k in ('d8', 'd10', 'd11')]; [slates(G, F[k], real=False) for k in ('west', 'south')]; roof(G, F)
    G.use(ne); G.cable([(0, 11.28, .08), (3.2, 11.25, .08), (7.6, 11.27, .08), (11.3, 11.24, .08)], .007, .004); G.cable([(11.35, 11.2, .10), (11.33, 8, .06), (11.32, 3.2, .06)], .007, 0.)
    if os.environ.get('NO3_COUNT'):
        t = {}
        for c in G.C: k = (c['fr'].name, c['mat']); t[k] = t.get(k, 0) + sum(len(f) * (f.shape[1] - 2) for f in c['F'])
        for k, v in sorted(t.items(), key=lambda q: -q[1])[:34]: print(k, v)
    return G.export(path)

# ------------------------------------------------------------------ fence and gate to the square: a separate piece, because its line is only estimated
FU, FN, FL = -4.0, 5.0, 15.9
def fence(path):
    K.clear(); materials(); B, F, _ = site(); ne = F['ne']; o = ne.world(A([FU + FL / 2, 0, FN]))[:2]; f = Frame(-ne.d * FL / 2, ne.d, FL, 'fence'); G = K.Geo('no3_fence', None, seed=4); G.use(f); G.org = tuple(np.round(B.origin + o, 3)); H = 1.95
    def pier(u):
        G.bar(u - .30, 0, u + .30, .45, -.30, .30, 'Trim', .02); G.bar(u - .26, .45, u + .26, 1.90, -.26, .26, 'Trim', .015); G.run(u - .26, u + .26, 1.86, profile('string', .10, .05), n=.26, back=-.26, drip=.4); t = np.linspace(0, math.pi, 15); P = np.r_[[(u - .33, 1.96), (u + .33, 1.96), (u + .33, 2.12)], np.c_[u + .30 * np.cos(t) * 1.05, 2.14 + .34 * np.sin(t)], [(u - .33, 2.12)]]
        G.plate(P, -.24, .24, 'Trim')
        for sg in (1, -1): G.add(*tube(np.c_[circle(u, 2.20, .115, 24), np.full(24, sg * .245)], .032, 8, closed=True), 'Trim'); G.put(_BL, 'Trim', (u, 2.20, sg * .25), None, (.05, .05, .03))
        husk(G, u, 1.98, .27, .13, 4); [G.sweep(rect(u - .19, .60, u + .19, 1.45), [(-.01, .259), (-.005, .27), (.006, .27), (.012, .259)], 'Trim', closed=True)]
    def panel(a, b, z0=.42, posts=True):
        L = b - a; k = max(1, round(L / .13)); S = [([(0, z), (L, z)], w) for z, w in ((z0, .03), (H - .30, .024), (H - .02, .035))] + [([(L * i / k, z0), (L * i / k, H - .30)], .016) for i in range(k + 1)] + [([(L * i / k, H - .30), (L * i / k, H - .02)], .014) for i in range(0, k + 1, 2)]; strokes(G, S, lambda s, z: (a + s, z, 0), flat=.016, d=3.)
        for i in range(k): x = a + L * (i + .5) / k; G.add(*tube(np.c_[circle(x, H - .16, .045, 12), np.zeros(12)], 0, wh=(.012, .012), closed=False), 'Iron')
        m = max(1, round(L / 2.3)); G.put(box(.05, H + .06, .05, .006), 'Iron', [(a + L * i / m, (H + .06) / 2, 0) for i in range(1, m)] or [(a, H / 2, 0)]); G.put(K.FINIAL['ball'](), 'Iron', [(a + L * i / m, H + .08, 0) for i in range(1, m)] or [(a, H + .02, 0)])
    piers = (2.15, 5.25, 15.55); [pier(u) for u in piers]          # nothing before 2.15: there the bronze gate of no. 2 stands
    for a, b in zip(piers, piers[1:]):
        if b < 6:
            for x0, x1 in (((a + .29, (a + b) / 2 - .015), ((a + b) / 2 + .015, b - .29)) if a > 1 else ((a + .29, b - .29),)):
                panel(x0, x1, .10); G.bar(x0, .10, x1, .30, -.006, .006, 'Iron', 0); S = [(spiral(0, 0, .16, .03, 90, 1.7, 26) * [s_, 1] + [(x1 - x0) / 2 + s_ * .20, .98], .014) for s_ in (-1, 1)]; strokes(G, S, lambda s, z: (x0 + s, z, .012)); [G.bar(q - .022, .04, q + .022, H + (.38 if abs(q - (a + b) / 2) < .1 else .06), -.022, .022, 'Iron', .004) for q in (x0, x1)]
        else: G.bar(a + .26, 0, b - .26, .36, -.14, .14, 'Trim', .015); G.run(a + .26, b - .26, .35, profile('coping', .07, .03), n=.14, back=-.16, ends=('cut', 'cut'), drip=0); panel(a + .28, b - .28); strokes(G, [(p_ + [sd_ * 0 + .34, zz_], .022) for zz_, sd_ in ((.86, 1), (1.32, -1)) for p_ in (spiral(0, 0, .21, .03, 90 * sd_, 2.1, 34),)], lambda s, z: (a + .28 + s, z, .016))
    G.export(path); print('FENCE at', G.org, 'length', FL); return G.org

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['house', 'fence', 'check']; os.makedirs(OUT, exist_ok=True); out = os.environ.get('NO3_OUT', OUT); P, Q = os.path.join(out, 'no3.glb'), os.path.join(out, 'no3_fence.glb')
    if 'house' in a: house(P)
    if 'fence' in a: fence(Q)
    if 'check' in a: [K.check(p) for p in (P, Q) if os.path.exists(p)]
