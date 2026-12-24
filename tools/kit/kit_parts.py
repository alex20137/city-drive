"""The pieces of the facade kit: the first ten families in full, and the simple parts that a street needs round them.
Every function returns one Geo in metres. Variants are told apart in Buildings.cpp (variantOf), keep both in step."""
import math
import numpy as np
from kit_geo import *

OLDWOOD, PVC, CONC = own('8a7a63'), own('e4e4df'), own('8f8c84')
LEAFY, TERRA, PLASTIC = own('3f5a2c'), own('9a5a3c'), own('b9bcb8')
GALV, SHEET = own('7f8688'), own('9aa09c')
MARBLE = own('b9b2a4')
def rect_hole(u0, u1, z0, z1): return box2(u0, z0, u1, z1)

# ---------------------------------------------------------------- small things that sit inside a cell
def flower_box(g, u, z, n, w=.6):
    g.box(u - w / 2, u + w / 2, z, z + .16, n - .09, n + .09, PAINT, TERRA, 'bd')
    r = np.random.default_rng(int(abs(u * 100)) + 7)
    for i in range(9): a, b, c = u + (r.random() - .5) * w * .95, z + .14 + r.random() * .12, n + (r.random() - .5) * .16; d = .05 + r.random() * .05; g.face([(a - d, b - d * .4, c), (a + d, b - d * .2, c + .05), (a + d * .5, b + d * 1.4, c + .02), (a - d * .6, b + d, c - .02)], PAINT, LEAFY if i % 4 else own('a03a3a'))
def shutter_box(g, u0, u1, z1, h, n): g.box(u0, u1, z1 - h, z1, n - .1, n, PAINT, FRAME, 'bt')
def deep(g, u0, u1, z0, z1, d, side=WALL, back=WALL, holes=(), ceiling=TRIM, floor=BASE):
    """A recess: two sides, ceiling, floor and a back wall with openings."""
    g.face([(u0, z0, 0), (u0, z0, -d), (u0, z1, -d), (u0, z1, 0)][::1], side); g.face([(u1, z0, -d), (u1, z0, 0), (u1, z1, 0), (u1, z1, -d)], side)
    g.face([(u0, z1, -d), (u1, z1, -d), (u1, z1, 0), (u0, z1, 0)][::1], ceiling); g.face([(u0, z0, 0), (u1, z0, 0), (u1, z0, -d), (u0, z0, -d)], floor)
    g.flat(box2(u0, z0, u1, z1), -d, back, holes)
def back_wall(g, u0, u1, z0, z1, d, door=(-.95, -.1), win=(.1, 1.2), sill=.85, head=2.15, shut=0., bars=(1, 1)):
    """The inner wall of a loggia: a balcony door and a window side by side."""
    D, W = rect_hole(door[0], door[1], z0 + .02, z0 + head), rect_hole(win[0], win[1], z0 + sill, z0 + head); deep(g, u0, u1, z0, z1, d, holes=[D, W])
    for H in (D, W): g.reveal(H, -d, -d - .1)
    g.window(door[0], door[1], z0 + .02, z0 + head, -d - .1, (1,), (1, 2), panel=.75); g.window(win[0], win[1], z0 + sill, z0 + head, -d - .1, (1, 1), bars)
    if shut: h = (head - sill) * shut; g.slats(win[0] + .02, win[1] - .02, z0 + head - h, z0 + head, -d - .05)

# ================================================================ Bucharest, between the wars
def b_mod_win(v):
    g = Geo('b_mod_win', 3.0, 3.1); w, h = g.w, g.h; ajar = {4: (2, 'swing'), 5: (1, 'tip')}.get(v); v = {4: 0, 5: 2}.get(v, v)
    if v < 2:                                                       # wide low window, three leaves, sill line running from bay to bay
        u0, u1, z0, z1 = -1.08, 1.08, .92, 2.44; H = rect_hole(u0, u1, z0, z1); g.walled([H]); g.reveal(H, 0, -.2)
        g.run(-w / 2, w / 2, [(0, .92), (.075, .90), (.075, .83), (.05, .81), (0, .78)], TRIM, ''); g.drip(-w / 2, w / 2, .8, .5, .35); g.drip(-1.1, 1.1, .8, .7, .8)
        g.run(-w / 2, w / 2, [(0, 2.56), (.045, 2.55), (.045, 2.46), (0, 2.44)], TRIM, '')
        g.window(u0, u1, z0, z1, -.2, (1, 1.15, 1), (1, 1), transom=.34, open_=ajar)
        g.rect(-w / 2, .0, w / 2, .05, .012, TRIM)
        for x in (-1.29, 1.29):                                      # shallow pilasters between the bays
            g.box(x - .13, x + .13, .92, 2.44, 0, .03, TRIM, skip='btd')
    else:                                                           # two-leaf window in a raised frame, sunken field under it
        u0, u1, z0, z1 = -.82, .82, .86, 2.5; H = rect_hole(u0, u1, z0, z1); P = rect_hole(-.82, .82, .14, .66); g.walled([H, P]); g.reveal(H, 0, -.2); g.reveal(P, 0, -.04); g.rect(-.82, .14, .82, .66, -.04, WALL)
        g.sweep(H, [(0, 0), (0, .03), (.09, .03), (.1, .05), (.15, .05), (.15, 0)], TRIM, closed=True)
        g.box(-1.02, 1.02, z0 - .09, z0, 0, .13, TRIM, skip='b'); g.drip(-1.02, 1.02, z0 - .09, .9, .9)
        g.window(u0, u1, z0, z1, -.2, (1, 1), (1, 2), transom=.36, open_=ajar)
        g.rect(-w / 2, 0, w / 2, .06, .01, TRIM)
    if v % 2: shutter_box(g, u0 + .02, u1 - .02, z1, .16, -.07); g.slats(u0 + .03, u1 - .03, z1 - .16 - (.62 if v == 1 else .95), z1 - .16, -.11)
    return g
def b_mod_ribbon(v):
    g = Geo('b_mod_ribbon', 3.0, 3.1); w = g.w; u0, u1, z0, z1 = -w / 2 + .09, w / 2 - .09, .98, 2.4; H = rect_hole(u0, u1, z0, z1); g.walled([H]); g.reveal(H, 0, -.14)
    g.run(-w / 2, w / 2, [(0, .98), (.11, .95), (.11, .88), (0, .84)], TRIM, ''); g.run(-w / 2, w / 2, [(0, 2.52), (.09, 2.5), (.09, 2.42), (0, 2.4)], TRIM, ''); g.drip(-w / 2, w / 2, .86, .75, .7)
    for z in (.2, .42, .64): g.run(-w / 2, w / 2, [(0, z + .05), (.02, z + .045), (.02, z + .005), (0, z)], WALL, '')
    g.window(u0, u1, z0, z1, -.14, (1, 1, 1, 1), (1, 1), transom=.3 if v != 2 else None)
    if v: g.slats(u0 + .03, u1 - .03, z1 - (.5 if v == 1 else 1.0), z1, -.06)
    return g
def curved_front(u0, u1, bow, r, k=6):
    """Path of a balcony front: straight, with round corners."""
    P = [(u0, 0)]; P += [(u0 + r - r * math.cos(t), bow - r + r * math.sin(t)) for t in np.linspace(0, math.pi / 2, k)]; P += [(u1 - r + r * math.sin(t), bow - r + r * math.cos(t)) for t in np.linspace(0, math.pi / 2, k)]; return P + [(u1, 0)]
def plan_run(g, path, prof, mat, col=WHITE):
    """A moulding that follows a path in plan. path = [(u, n), ...] walked from left to right; prof = [(out, z), ...] top inside -> top outside -> bottom."""
    p = [np.array(q, float) for q in path]; k = len(p); R = []
    for i in range(k):
        d0 = unit(p[i] - p[i - 1]) if i else None; d1 = unit(p[i + 1] - p[i]) if i < k - 1 else None; d0 = d1 if d0 is None else d0; d1 = d0 if d1 is None else d1; m = np.array([-d0[1] - d1[1], d0[0] + d1[0]]) / max(.4, 1 + float(d0 @ d1)); R.append([(p[i][0] + m[0] * o, z, p[i][1] + m[1] * o) for o, z in prof])
    S = [0]; [S.append(S[-1] + float(np.linalg.norm(b - a))) for a, b in zip(p, p[1:])]; q = g.sheet(); y = 0
    for j in range(len(prof) - 1):
        y1 = y - math.dist(prof[j], prof[j + 1])
        for i in range(k - 1): g.face([R[i][j + 1], R[i + 1][j + 1], R[i + 1][j], R[i][j]], mat, col, [(S[i], y1), (S[i + 1], y1), (S[i + 1], y), (S[i], y)], q)
        y = y1
def fan(g, path, z, mat, up=True, col=WHITE):
    P = [(u, n) for u, n in path]; T = tess(P[::-1]); q = g.sheet()
    for t in T: t = t if not up else t[::-1]; g.face([(u, z, n) for u, n in t], mat, col, [(u, n) for u, n in t], q)
def b_mod_loggia(v):
    g = Geo('b_mod_loggia', 3.0, 3.1); w, h = g.w, g.h; u0, u1, z0, z1 = -w / 2 + .14, w / 2 - .14, .16, 2.78; g.walled([rect_hole(u0, u1, z0, z1)]); back_wall(g, u0, u1, z0, z1, 1.1, door=(-1.0, -.12), win=(.08, 1.12))
    path = curved_front(u0 - .06, u1 + .06, .42, .34); low = .62 if v == 2 else 1.02; t = .1
    prof = [(-t, z0 + low), (0.03, z0 + low), (.03, z0 + low - .07), (0, z0 + low - .08), (0, z0 + .1), (.035, z0 + .08), (.035, z0 - .1), (0, z0 - .13), (-t, z0 - .13)]
    plan_run(g, path, prof[1:-1], WALL); plan_run(g, path, [(-t, z0 + low), (.03, z0 + low)][::1], TRIM); plan_run(g, [(u, max(0, n)) for u, n in path][::-1], [(t, z0 + low), (t, z0)][::1], WALL)
    fan(g, path, z0 - .13, TRIM, up=False); fan(g, path, z0, BASE, up=True); g.drip(u0, u1, z0 - .1, .5, .5); g.drip(u0, u1, 1.1, .7, .7)
    if v == 2:
        for z in (.74, .87, 1.0): g.tube([(u, z0 + z, n) for u, n in path], .016, col=IRON)
        for u, n in path[2:-2:3]: g.tube([(u, z0 + low, n), (u, z0 + 1.0, n)], .012, col=IRON)
    if v == 1:                                                      # closed in by the owner: light metal frame on the parapet
        a, b, c, d = u0, u1, z0 + low, z1; g.window(a, b, c, d, .05, (1, 1, 1, 1), (1, 1), fw=.045, lw=.035, depth=.05); g.box(a, b, d - .04, d + .05, -.02, .1, PAINT, SHEET, 'b')
    return g

# ================================================================ Bucharest, panel blocks
def joints(g, holes, n=0.):
    """A concrete panel with its open joints: the panel stands a little proud of the joint filler."""
    w, h = g.w, g.h; j = .018; P = [(-w / 2 + j, j), (w / 2 - j, j), (w / 2 - j, h - j), (-w / 2 + j, h - j)]; g.flat(P, n, WALL, holes); Q = box2(-w / 2, 0, w / 2, h)
    for i in range(4): k = (i + 1) % 4; g.face([(*P[i], n), (*P[k], n), (*P[k], n - .02), (*P[i], n - .02)][::-1], BASE); g.face([(*Q[i], n - .02), (*Q[k], n - .02), (*P[k], n - .02), (*P[i], n - .02)], BASE)
def b_pan_win(v):
    g = Geo('b_pan_win', 3.2, 2.75)
    if v == 2:                                                      # kitchen and bathroom
        A, B = rect_hole(-1.15, .15, .92, 2.3), rect_hole(.72, 1.2, 1.55, 2.3); joints(g, [A, B]); g.reveal(A, 0, -.13); g.reveal(B, 0, -.13); g.window(-1.15, .15, .92, 2.3, -.13, (1, 1)); g.window(.72, 1.2, 1.55, 2.3, -.13, (1,))
        for a, b, z in ((-1.2, .2, .92), (.68, 1.24, 1.55)): g.box(a, b, z - .035, z, 0, .07, PAINT, ZINC, 'b'); g.drip(a, b, z - .03, .8, .9)
        return g
    new = v in (3, 4, 6); u0, u1, z0, z1 = -1.05, 1.05, .9, 2.32; H = rect_hole(u0, u1, z0, z1); d = .22 if new else .13
    if new:                                                         # insulated from outside: no joints, thicker wall, a plain band round the window
        g.walled([H]); g.ring(box2(u0 - .14, z0 - .14, u1 + .14, z1 + .14), H, 0, .02, TRIM); g.reveal(H, 0, -d, TRIM)
    else:
        joints(g, [H]); g.reveal(H, 0, -d); g.ring(box2(u0 - .06, z0 - .06, u1 + .06, z1 + .06), H, 0, .018, WALL)
    g.box(u0 - .07, u1 + .07, z0 - .04, z0, 0, .09, PAINT, PVC if new else ZINC, 'b'); g.drip(u0 - .07, u0 + .1, z0 - .04, 1., 1.); g.drip(u1 - .1, u1 + .07, z0 - .04, 1., 1.); g.drip(u0, u1, z0 - .04, .5, .5)
    if v in (0, 5): g.window(u0, u1, z0, z1, -d, (1, 1, 1), (1, 1), fw=.06, lw=.055, open_=(0, 'swing') if v == 5 else None)
    elif v == 1: shutter_box(g, u0, u1, z1, .17, -d + .12); g.window(u0, u1, z0, z1 - .15, -d, (1.25, 1), fw=.07, lw=.06); g.slats(u0 + .04, u1 - .04, z1 - .17 - .42, z1 - .17, -d + .05)
    else:
        g.window(u0, u1, z0, z1, -d, (1, 1, 1) if v == 3 else (1.4, 1), fw=.07, lw=.06, open_=(1, 'tip') if v == 6 else None)
        if v == 4: shutter_box(g, u0, u1, z1, .17, -d + .12); g.slats(u0 + .04, u1 - .04, z1 - .17 - .8, z1 - .17, -d + .05)
    return g
def b_pan_loggia(v):
    g = Geo('b_pan_loggia', 3.2, 2.75); w, h = g.w, g.h; u0, u1, z0, z1 = -w / 2 + .1, w / 2 - .1, .14, 2.6; bars = v in (1, 5); O = rect_hole(u0, u1, z0, z1); g.walled([O])
    g.rect(-w / 2, 0, w / 2, .03, .004, BASE)
    if v in (2, 3): g.room = (u0, u1, z0, z1 + .1)
    back_wall(g, u0, u1, z0, z1, 1.1, door=(-1.2, -.36), win=(-.14, 1.24), head=2.1, shut=.45 if v == 0 else 0) if v not in (2, 3, 5) else None
    top = z0 + .98
    if not bars:                                                    # parapet: a ribbed concrete slab hung in front
        a, b, n0, n1 = u0 - .05, u1 + .05, .0, .1; g.box(a, b, z0 - .1, top, n0, n1, WALL, skip='' if v not in (2, 3) else 'b'); g.box(a - .01, b + .01, top, top + .045, n0 - .02, n1 + .02, TRIM, skip='')
        k = 9
        for i in range(k): c = a + (b - a) * (i + .5) / k; g.box(c - .1, c + .1, z0 + .02, top - .08, n1, n1 + .03, WALL, skip='b')
        g.drip(a, b, top, .8, .8)
    else:
        g.box(u0, u1, z0 - .08, z0 + .02, -.05, .08, TRIM, skip='b')
        if v == 1:
            for i in range(17): u = u0 + .06 + (u1 - u0 - .12) * i / 16; g.tube([(u, z0, .03), (u, top, .03)], .008, col=IRON, k=4)
            g.tube([(u0, top, .03), (u1, top, .03)], .02, col=IRON); g.tube([(u0, z0 + .1, .03), (u1, z0 + .1, .03)], .012, col=IRON)
        else: g.rect(u0, z0 + .02, u1, top, .03, PAINT, SHEET); [g.box(u0 + (u1 - u0) * i / 4 - .02, u0 + (u1 - u0) * i / 4 + .02, z0 + .02, top, .03, .05, PAINT, GALV, 'btd') for i in range(1, 4)]
    if v in (2, 3, 5):
        n = .06
        if v == 2: g.window(u0, u1, top + .04, z1, n, (1, 1, 1, 1), fw=.06, lw=.05, col=PVC, depth=.06)
        elif v == 3: g.window(u0, u1, top + .04, z1, n, (1,) * 6, (1, 2), fw=.035, lw=.025, col=OLDWOOD, depth=.04)
        else: g.window(u0, u1, top, z1, n, (1,) * 5, fw=.045, lw=.03, col=PLASTIC, transom=.36, depth=.04)
        g.box(u0, u1, z1 - .02, z1 + .05, -.02, n + .06, PAINT, SHEET, 'b'); g.drip(u0, u1, z1 - 1.5, .3, .5)
    if v == 4:                                                      # half closed in
        g.window(u0, .25, top + .04, z1, .06, (1, 1), (1, 2), fw=.05, lw=.035, col=PVC, depth=.05); g.box(.2, .27, top + .04, z1, -.04, .08, PAINT, PVC, 'b')
    if v == 6:                                                      # washing and boxes
        for i, (c, l) in enumerate((('c9c4b4', .75), ('5b6f8c', .6), ('a24a42', .7), ('d9d6cc', .55))): u = -1.1 + i * .62; g.rect(u, 2.05 - l, u + .5, 2.05, -.1, PAINT, own(c)); g.rect(u + .5, 2.05 - l, u, 2.05, -.1, PAINT, own(c, .6))
        g.tube([(u0, 2.05, -.1), (u1, 2.05, -.1)], .005, col=STEEL)
    return g
def b_pan_stair(v):
    g = Geo('b_pan_stair', 2.8, 2.75); u0, u1, z0, z1 = -.62, .62, .35, 2.45; H = rect_hole(u0, u1, z0, z1); joints(g, [H]); g.reveal(H, 0, -.16); g.drip(u0, u1, z0, .35, .9)
    if v == 0: g.window(u0, u1, z0, z1, -.16, (1, 1), (1, 1), fw=.05, lw=.04, transom=.9, col=RUST)
    else:                                                           # concrete lattice in front of the glass
        g.rect(u0, z0, u1, z1, -.15, GLASS); g.room = (u0, u1, 0, 2.75)
        for i in range(1, 4): c = u0 + (u1 - u0) * i / 4; g.box(c - .03, c + .03, z0, z1, -.14, -.02, TRIM, skip='btd')
        for i in range(1, 7): c = z0 + (z1 - z0) * i / 7; g.box(u0, u1, c - .03, c + .03, -.14, -.03, TRIM, skip='blr')
    return g

# ================================================================ Milan, late 19th century
def persiane(g, u0, u1, z0, z1, state):
    """Slatted shutters: 0 folded back on the wall, 1 ajar, 2 closed."""
    h = z1 - z0; w = (u1 - u0) / 2 - .004; P = .085
    if state == 0:
        g.louvre(0, z0, w, h, lambda x, z, n: (u0 - w - .03 + x, z, .075 + n), P); g.louvre(0, z0, w, h, lambda x, z, n: (u1 + .03 + x, z, .075 + n), P)
    elif state == 1:
        a, b = math.radians(28), math.radians(64)
        g.louvre(0, z0, w, h, lambda x, z, n: (u0 + x * math.cos(a) - n * math.sin(a), z, -.03 + x * math.sin(a) + n * math.cos(a)), P)
        g.louvre(0, z0, w, h, lambda x, z, n: (u1 + (x - w) * math.cos(b) + n * math.sin(b), z, -.03 - (x - w) * math.sin(b) + n * math.cos(b)), P)
    else:
        g.louvre(0, z0, w, h, lambda x, z, n: (u0 + x, z, -.065 + n), P); g.louvre(0, z0, w, h, lambda x, z, n: (u0 + w + .008 + x, z, -.065 + n), P)
def m_l19_win(v):
    g = Geo('m_l19_win', 2.3, 3.7); ajar = {6: (1, 'swing'), 7: (0, 'swing')}.get(v); v = {6: 0, 7: 3}.get(v, v); hood, state = v >= 3, v % 3; w = g.w; u0, u1, z0, z1 = -.53, .53, .82, 2.92; H = rect_hole(u0, u1, z0, z1); g.walled([H]); g.reveal(H, 0, -.2)
    g.run(-w / 2, w / 2, [(0, .2), (.05, .19), (.09, .15), (.09, .1), (.05, .07), (.05, .02), (0, 0)], TRIM, ''); g.drip(-w / 2, w / 2, 0.02, .1, .4)
    path = [(u1, z0), (u1, z1), (u0, z1), (u0, z0)]; g.sweep(path, [(0, 0), (0, .03), (.07, .03), (.075, .05), (.14, .05), (.15, .065), (.17, .065), (.17, 0)], TRIM)
    g.run(-.8, .8, SILL(.16, .1) and [(0, z0), (.15, z0 - .015), (.15, z0 - .07), (.11, z0 - .1), (.02, z0 - .13), (0, z0 - .13)], TRIM); g.drip(-.8, .8, z0 - .12, .8, .9)
    for x in (-.62, .62): g.run(x - .06, x + .06, [(0, z0 - .13), (.11, z0 - .13), (.1, z0 - .2), (.04, z0 - .3), (0, z0 - .32)], TRIM)
    if hood:
        z = z1 + .17; g.rect(-.7, z, .7, z + .13, .03, TRIM); g.box(-.7, .7, z, z + .14, 0, .03, TRIM, skip='bf'); g.run(-.88, .88, [(0, z + .36), (.2, z + .33), (.23, z + .3), (.23, z + .25), (.17, z + .2), (.08, z + .17), (.05, z + .14), (0, z + .14)], TRIM); g.drip(-.88, .88, z + .3, .3, .6)
        for x in (-.72, .72): g.run(x - .055, x + .055, [(0, z + .14), (.13, z + .14), (.12, z + .02), (.06, z - .1), (.05, z - .2), (0, z - .22)], TRIM)
    else: g.run(-.74, .74, [(0, z1 + .27), (.09, z1 + .255), (.09, z1 + .21), (.05, z1 + .17), (0, z1 + .17)], TRIM)
    g.window(u0, u1, z0, z1, -.2, (1, 1), (1, 3 if state < 2 else 1), fw=.05, lw=.045, open_=ajar); persiane(g, u0, u1, z0 + .02, z1 - .02, state)
    return g

# ================================================================ Milan, 1950s to 70s
def slab_edge(g): w = g.w; g.run(-w / 2, w / 2, [(0, .2), (.02, .2), (.02, .0), (0, .0)], TRIM, ''); g.drip(-w / 2, w / 2, .02, .1, .4)
def m_con_win(v):
    g = Geo('m_con_win', 3.0, 3.1); ajar = (1, 'tip') if v == 6 else None; v = 0 if v == 6 else v; w = g.w; slab_edge(g)
    if v == 5:                                                      # kitchen and bathroom
        A, B = rect_hole(-1.1, -.1, 1.1, 2.5), rect_hole(.55, 1.15, 1.1, 2.5); g.walled([A, B])
        for (a, b), s in (((-1.1, -.1), .3), ((.55, 1.15), .85)): g.reveal(rect_hole(a, b, 1.1, 2.5), 0, -.16); g.box(a - .06, b + .06, 1.055, 1.1, -.05, .05, TRIM, skip='b'); g.window(a, b, 1.1, 2.5, -.16, (1,)); g.slats(a + .02, b - .02, 2.5 - 1.4 * s, 2.5, -.09); g.drip(a - .06, b + .06, 1.06, .7, .8)
        return g
    wide = v >= 3; u0, u1 = (-1.12, 1.12) if wide else (-.8, .8); z0, z1 = (.92, 2.5); shut = ((0., .35, 1.), (.08, .6))[wide][v - 3 if wide else v]; H = rect_hole(u0, u1, z0, z1); g.walled([H]); g.reveal(H, 0, -.17, TRIM if wide else WALL)
    if wide: g.ring(box2(u0 - .07, z0 - .07, u1 + .07, z1 + .07), H, 0, .025, TRIM)
    g.box(u0 - .08, u1 + .08, z0 - .05, z0, -.05, .07, TRIM, skip='b'); g.drip(u0 - .08, u1 + .08, z0 - .04, .8, .8)
    if shut < .97: g.window(u0, u1, z0, z1, -.17, (1, 1, 1) if wide else (1, 1), fw=.055, lw=.05, open_=ajar)
    if shut: g.slats(u0 + .02, u1 - .02, z1 - (z1 - z0 - .03) * shut, z1, -.1)
    if v == 1: g.tube([(u0, z0 + .12, .03), (u1, z0 + .12, .03)], .014, col=IRON)
    return g
def m_con_loggia(v):
    g = Geo('m_con_loggia', 3.4, 3.1); w = g.w; u0, u1, z0, z1 = -w / 2 + .1, w / 2 - .1, .2, 2.84; g.walled([rect_hole(u0, u1, z0, z1)]); slab_edge(g); back_wall(g, u0, u1, z0, z1, 1.1, door=(-1.25, -.35), win=(-.05, 1.3), sill=.8, head=2.25, shut=.0 if v in (1, 3) else .5)
    n = .32; top = z0 + 1.0; g.box(u0 - .05, u1 + .05, z0 - .2, z0, -.02, n, TRIM, skip='b'); g.drip(u0, u1, z0 - .05, .14, .6)
    if v in (0, 3):                                                 # solid front, stone cap
        g.box(u0 - .05, u1 + .05, z0, top, n - .1, n - .02, WALL, skip=''); g.box(u0 - .07, u1 + .07, top, top + .04, n - .12, n, TRIM, skip=''); g.drip(u0, u1, top, .8, .7)
        for u in (u0 - .05, u1 - .03): g.box(u, u + .08, z0, top, -.02, n - .1, WALL, skip='b')
    else:
        for i in range(15 if v in (1, 4) else 5): u = u0 + (u1 - u0) * i / (14 if v in (1, 4) else 4); g.tube([(u, z0, n - .05), (u, top, n - .05)], .008 if v in (1, 4) else .018, col=IRON)
        g.tube([(u0 - .02, top, -.02), (u0 - .02, top, n - .05), (u1 + .02, top, n - .05), (u1 + .02, top, -.02)], .022, col=IRON)
        if v == 2:                                                  # frosted panes, drawn as pale sheets
            for i in range(4): a = u0 + (u1 - u0) * i / 4; g.box(a + .04, a + (u1 - u0) / 4 - .04, z0 + .1, top - .08, n - .055, n - .045, PAINT, own('9fa9a4'), '')
        else: g.tube([(u0, z0 + .09, n - .05), (u1, z0 + .09, n - .05)], .01, col=IRON)
    if v >= 3:                                                      # awning on two arms, let down to the rail
        a, b = u0 + .04, u1 - .04; Z = z1 - .05; P = [(Z, -.1), (Z - .35, .28), (Z - .8, .62)]; q = g.sheet()
        for (za, na), (zb, nb) in zip(P, P[1:]): g.face([(a, zb, nb), (b, zb, nb), (b, za, na), (a, za, na)], PAINT, FABRIC); g.face([(b, zb, nb - .01), (a, zb, nb - .01), (a, za, na - .01), (b, za, na - .01)], PAINT, (.55, .55, .55, .25))
        g.rect(a, Z - .98, b, Z - .8, .62, PAINT, FABRIC); g.tube([(a, Z - .8, .62), (b, Z - .8, .62)], .018, col=STEEL)
        for u in (a, b): g.tube([(u, 1.5, -.0), (u, Z - .8, .62)], .01, col=STEEL)
    if v in (1, 2): flower_box(g, -.7, top - .16, n + .06, .7); flower_box(g, .5, top - .16, n + .06, .7)
    return g

# ================================================================ ground floors
def fascia(g, z, h=.85, n=.0): pass
def shop_glass(g, u0, u1, z0, z1, n, parts, fw=.05, col=FRAME, door=None, transom=0.):
    """A row of panes; door: index of the pane that is a glazed door, set back a little."""
    x = u0; W = (u1 - u0) / sum(parts)
    for i, p in enumerate(parts):
        a, b = x, x + W * p; isd = i == door; m = n - .0; lo = .06 if isd else z0
        g.rect(a, lo, b, z1, m - .03, SHOP)
        for q in ((a + fw / 2, lo, a + fw / 2, z1), (b - fw / 2, z1, b - fw / 2, lo), (a, z1 - fw / 2, b, z1 - fw / 2), (b, lo + fw / 2, a, lo + fw / 2)): g.bar(*q, m, fw, .06, col)
        if transom: g.bar(a, z1 - transom, b, z1 - transom, m, fw, .05, col)
        if isd: g.bar(a + fw, .16, b - fw, .16, m + .005, .2, .02, col); g.tube([(b - fw - .06, .95, m + .05), (b - fw - .06, 1.35, m + .05)], .014, col=STEEL)
        x = b
def x_shop(v):
    g = Geo('x_shop', 3.2, 4.0); w = g.w; g.room = (-w / 2 + .05, w / 2 - .05, .0, 3.15)
    if v in (6, 7):                                                 # opening cut in the stone base of an old house
        u0, u1 = -1.12, 1.12; H = arch(u0, u1, .0, 2.35, 12, .82) if v == 6 else rect_hole(u0, u1, 0, 3.05); area = (-w / 2, 0, w / 2, 4.0)
        g.flat([(-w / 2, 0), *[(p[0], p[1]) for p in ([H[0]] + H[:1:-1] + [H[1]])], (w / 2, 0), (w / 2, 4), (-w / 2, 4)], 0, BASE); g.reveal(H[1:] + H[:1], 0, -.28, BASE, open_=True)
        s = [(0, 0), (0, .03), (.12, .03), (.13, .05), (.17, .05), (.17, 0)]; g.sweep(H[1:] + H[:1], s, BASE)
        z = 3.05 if v == 7 else 2.35; shop_glass(g, u0, u1, .45, z, -.28, (1, .95, 1), door=1, transom=.5 if v == 7 else 0)
        for a, b in ((u0, u0 + .76), (u1 - .76, u1)): g.box(a, b, 0, .45, -.34, -.24, BASE, skip='b')
        if v == 6: g.flat([(u0, 2.35), *H[2:][::1]][1:], -.3, SHOP); g.sweep(H[2:], [(-.06, -.25), (0, -.25)], PAINT, col=FRAME); [g.bar(0, 2.35, .0 + x * 1.0, 2.35 + z_ * .74, -.27, .04, .03, FRAME) for x, z_ in ((-.7, .7), (0, 1), (.7, .7))]
        g.run(-w / 2, w / 2, [(0, 4.0), (.12, 3.98), (.12, 3.9), (.06, 3.84), (0, 3.82)], TRIM, ''); g.drip(-w / 2, w / 2, 3.84, .3, .5)
        return g
    # modern fronts: two piers, a band above for the sign, the front in between
    pier = {0: .16, 1: .16, 2: .16, 3: .1, 4: .22, 5: .18, 8: .4, 9: .16}[v]; u0, u1 = -w / 2 + pier, w / 2 - pier; top = 3.12; d = {4: .1, 8: .25}.get(v, .14)
    for a, b in ((-w / 2, u0), (u1, w / 2)): g.rect(a, 0, b, top, 0, BASE)
    g.rect(-w / 2, top, w / 2, 4.0, 0, WALL); H = rect_hole(u0, u1, 0, top); g.reveal(H[1:] + H[:1], 0, -d, BASE, open_=True)
    g.box(u0, u1, top - .1, top, -d, -.02, PAINT, GALV, 'blrt')      # the box of the roller shutter
    g.box(u0, u0 + .035, 0, top - .1, -d, -.05, PAINT, GALV, 'bltd'); g.box(u1 - .035, u1, 0, top - .1, -d, -.05, PAINT, GALV, 'brtd')
    t = top - .1; low = {0: .42, 1: .12, 2: .5, 3: .08, 4: .4, 5: .75, 8: .6, 9: .1}[v]; parts, door = {0: ((1.1, .95, 1.1), 1), 1: ((.95, 1.2, 1.2), 0), 2: ((1.3, 1.3, .95), 2), 3: ((1, 1, 1), 1), 4: ((1, .9, 1), 1), 5: ((.8, .8, .95, .8), 2), 8: ((1, 1), None), 9: ((1.5, 1.5), None)}[v]
    if v == 4:                                                      # entrance set back between two show windows
        e = .8; x = .48; g.room = (-w / 2, w / 2, 0, 3.15)
        for s in (-1, 1):
            a, b = sorted((s * u1, s * x)); g.rect(a, low, b, t, -d - .03, SHOP); g.box(a, b, 0, low, -d - .1, -d, BASE, skip='b')
            for q in ((a, low + .025, b, low + .025), (a, t - .025, b, t - .025)): g.bar(*q, -d, .05, .05)
            for c in (a + .025, b - .025): g.bar(c, low, c, t, -d, .05, .05)
            p = [(s * x, 0, -d), (s * x, 0, -d - e), (s * x, t, -d - e), (s * x, t, -d)]; g.face(p if s < 0 else p[::-1], SHOP)
        g.face([(-x, 0, -d), (x, 0, -d), (x, 0, -d - e), (-x, 0, -d - e)], BASE); g.face([(-x, t, -d - e), (x, t, -d - e), (x, t, -d), (-x, t, -d)], TRIM); shop_glass(g, -x, x, .06, t, -d - e, (1,), door=0, transom=.45); g.box(-x, x, 0, .06, -d - .1, -d + .02, BASE, skip='b')
        return g
    shop_glass(g, u0 + .035, u1 - .035, low, t, -d, parts, fw={3: .035, 5: .07, 9: .04}.get(v, .05), door=door, transom={0: .5, 5: .6, 2: .45}.get(v, 0))
    x = u0 + .035; W = (u1 - u0 - .07) / sum(parts)
    for i, p in enumerate(parts):
        a, b = x, x + W * p; x = b
        if i != door: g.box(a, b, 0, low, -d - .1, -d + .02, PAINT if v == 5 else BASE, FRAME if v == 5 else WHITE, 'b')
        else: g.box(a, b, 0, .06, -d - .3, -d + .1, BASE, skip='b')
        if v == 5 and i != door: g.bar(a + .1, low * .5, b - .1, low * .5, -d + .035, .42, .015, FRAME)
    if v == 8: g.grille(u0 + .04, u1 - .04, low, t, -.05, .16, (.05, .35, .65, .95), .008, GALV)
    return g
def x_shop_shut(v):
    g = Geo('x_shop_shut', 3.2, 4.0); w = g.w; u0, u1, top = -w / 2 + .16, w / 2 - .16, 3.12
    for a, b in ((-w / 2, u0), (u1, w / 2)): g.rect(a, 0, b, top, 0, BASE)
    g.rect(-w / 2, top, w / 2, 4.0, 0, WALL); H = rect_hole(u0, u1, 0, top); g.reveal(H[1:] + H[:1], 0, -.12, BASE, open_=True); c = (spray('7f8688'), spray('6d6257'), spray('a7aaa6'))[v]
    g.box(u0, u1, top - .28, top, -.12, -.01, PAINT, c, 'blrt'); g.slats(u0 + .04, u1 - .04, .02, top - .28, -.1, .1, .012, c); g.box(u0, u0 + .05, 0, top - .28, -.12, -.06, PAINT, c, 'bltd'); g.box(u1 - .05, u1, 0, top - .28, -.12, -.06, PAINT, c, 'brtd'); g.drip(u0, u1, top - .3, 1.6, .6)
    return g
def x_shop_empty(v):
    """To let: 0 papered over from inside, 1 a bare room behind dusty panes."""
    g = x_shop(0 if v == 0 else 3); g.name = 'x_shop_empty'; r = np.random.default_rng(v)
    if v: g.M = [GLASS if m == SHOP else m for m in g.M]
    else: g.C = [own('a99a7c', .8 + .3 * r.random()) if m == SHOP else c for m, c in zip(g.M, g.C)]; g.M = [PAINT if m == SHOP else m for m in g.M]
    for i in range(7 if v == 0 else 3): a, b = -1.2 + r.random() * 2.0, .7 + r.random() * 1.6; g.rect(a, b, a + .3 + r.random() * .25, b + .42, -.163, PAINT, own(('d8d4c6', 'c9b27a', 'aab4b8')[i % 3]))
    return g
def courses(g, z0, z1, h, holes, n=.03, joint=.022, mat=BASE):
    """Stone courses with sunken joints; holes = [(u0, u1, z0, z1)], cut out square."""
    w = g.w; k = max(1, round((z1 - z0) / h)); d = (z1 - z0) / k
    for i in range(k):
        a, b = z0 + i * d + joint / 2, z0 + (i + 1) * d - joint / 2; cuts = sorted((h0, h1) for h0, h1, c0, c1 in holes if c0 < b - .02 and c1 > a + .02); x = -w / 2
        for c0, c1 in cuts + [(w / 2, w / 2)]:
            if c0 - x > .03: g.run(x, c0, [(0, b), (n, b - .012), (n, a + .012), (0, a)], mat, ('' if x <= -w / 2 + 1e-6 else 'l') + ('' if c0 >= w / 2 - 1e-6 else 'r'))
            x = c1
def x_ground_win(v):
    g = Geo('x_ground_win', 2.6, 4.0); w = g.w
    if v < 2:                                                       # Milan, old house: stone base, coursed render, iron grille
        u0, u1, z0, z1 = -.56, .56, 1.25, 3.05; H = rect_hole(u0, u1, z0, z1) if v == 0 else arch(u0, u1, z0, 2.65, 10, .4); C = rect_hole(-.34, .34, .28, .62)
        g.walled([H, C], 0, BASE); g.reveal(H, 0, -.24, BASE); g.reveal(C, 0, -.18, BASE); g.rect(-.34, .28, .34, .62, -.18, PAINT, DARK); g.grille(-.34, .34, .28, .62, -.05, .11, (.5,), .007, IRON)
        g.run(-w / 2, w / 2, [(0, .95), (.05, .93), (.07, .9), (.07, .02), (0, 0)][:4] + [(.07, 0)], BASE, '') if False else None
        for a, b in ((-w / 2, -.34), (.34, w / 2)): g.run(a, b, [(0, .98), (.06, .95), (.06, 0)], BASE, 'r' if a < 0 else 'l')
        g.run(-.34, .34, [(0, .98), (.06, .95), (.06, .62), (0, .62)], BASE, ''); g.run(-.34, .34, [(0, .28), (.06, .28), (.06, 0)], BASE, '')
        courses(g, 1.02, 3.8, .39, [(u0 - .16, u1 + .16, z0 - .1, z1 + .18)], .028); g.sweep([H[1], *H[2:], H[0]] if v else [(u1, z0), (u1, z1), (u0, z1), (u0, z0)], [(0, 0), (0, .05), (.13, .05), (.15, .03), (.15, 0)], TRIM); g.box(u0 - .18, u1 + .18, z0 - .1, z0, 0, .1, TRIM, skip='b'); g.drip(u0 - .18, u1 + .18, z0 - .08, .5, .8)
        g.run(-w / 2, w / 2, [(0, 4.0), (.13, 3.97), (.13, 3.9), (.07, 3.84), (0, 3.8)], TRIM, ''); g.window(u0, u1, z0, z1, -.24, (1, 1), (1, 2)); g.grille(u0, u1, z0, z1 - (.02 if v == 0 else .12), -.06, .14, (.06, .36, .66, .95), .009)
        g.drip(-w / 2, w / 2, .5, .5, .5)
    elif v == 2:                                                    # Bucharest between the wars: smooth base, barred window
        u0, u1, z0, z1 = -.85, .85, 1.35, 3.0; H = rect_hole(u0, u1, z0, z1); C = rect_hole(-.45, .45, .3, .62); g.walled([H, C]); g.reveal(H, 0, -.2); g.reveal(C, 0, -.15); g.rect(-.45, .3, .45, .62, -.15, PAINT, DARK); g.grille(-.45, .45, .3, .62, -.03, .12, (.5,), .006, RUST)
        for a, b in ((-w / 2, -.45), (.45, w / 2)): g.run(a, b, [(0, .84), (.05, .8), (.05, 0)], BASE, 'r' if a < 0 else 'l')
        g.run(-.45, .45, [(0, .84), (.05, .8), (.05, .62), (0, .62)], BASE, ''); g.run(-.45, .45, [(0, .3), (.05, .3), (.05, 0)], BASE, '')
        g.box(u0 - .1, u1 + .1, z0 - .07, z0, 0, .1, TRIM, skip='b'); g.drip(u0 - .1, u1 + .1, z0 - .06, .8, .9); g.window(u0, u1, z0, z1, -.2, (1, 1, 1)); r = .008
        for i in range(8): g.tube([(u0 + .12 + i * .21, z0 + .05, .07), (u0 + .12 + i * .21, z1 - .05, .07)], r, col=RUST if i % 3 == 0 else IRON)      # basket grille in front of the wall
        for z in (z0 + .06, (z0 + z1) / 2, z1 - .06): g.tube([(u0 + .05, z, 0), (u0 + .05, z, .07), (u1 - .05, z, .07), (u1 - .05, z, 0)], .009, col=IRON)
        g.run(-w / 2, w / 2, [(0, 3.98), (.08, 3.96), (.08, 3.86), (0, 3.82)], TRIM, '')
        for z in (3.2, 3.4, 3.6): g.run(-w / 2, w / 2, [(0, z + .05), (.018, z + .045), (.018, z + .005), (0, z)], WALL, '')
    elif v == 3:                                                    # panel block without shops
        u0, u1, z0, z1 = -.95, .95, 1.5, 2.9; H = rect_hole(u0, u1, z0, z1); g.walled([H]); g.reveal(H, 0, -.13); g.run(-w / 2, w / 2, [(0, 1.02), (.04, .99), (.04, 0)], BASE, ''); g.box(u0 - .06, u1 + .06, z0 - .04, z0, 0, .08, PAINT, ZINC, 'b'); g.drip(u0, u1, z0 - .03, .8, .9); g.window(u0, u1, z0, z1, -.13, (1, 1, 1))
        g.grille(u0, u1, z0, z1, .02, .14, (.04, .5, .96), .008, own('c9c9c2')); [g.tube([(u0 + a, z0 + .05, .02), (u0 + a + .5, z1 - .05, .02)], .006, col=own('c9c9c2')) for a in (.1, .7, 1.3)]
    elif v == 4:                                                    # condominium: stone slabs, shutters down
        u0, u1, z0, z1 = -.8, .8, 1.3, 2.9; H = rect_hole(u0, u1, z0, z1); g.walled([H], 0, BASE); g.reveal(H, 0, -.17, BASE); g.box(u0 - .06, u1 + .06, z0 - .05, z0, -.03, .06, TRIM, skip='b'); g.slats(u0 + .02, u1 - .02, z0 + .03, z1, -.1)
        g.grille(u0, u1, z0, z1, -.02, .13, (.05, .95), .008); g.run(-w / 2, w / 2, [(0, 4.0), (.03, 4.0), (.03, 3.72), (0, 3.72)], TRIM, ''); g.run(-w / 2, w / 2, [(0, .34), (.025, .33), (.025, 0)], TRIM, ''); g.drip(u0, u1, z0, .7, .6)
    else:                                                           # ringhiera: small barred window, worn render
        u0, u1, z0, z1 = -.48, .48, 1.4, 2.75; H = rect_hole(u0, u1, z0, z1); g.walled([H]); g.reveal(H, 0, -.22); g.run(-w / 2, w / 2, [(0, .72), (.04, .69), (.04, 0)], BASE, ''); g.box(u0 - .1, u1 + .1, z0 - .08, z0, 0, .09, TRIM, skip='b'); g.drip(u0 - .1, u1 + .1, z0 - .06, .7, 1.); g.window(u0, u1, z0, z1, -.22, (1, 1), (1, 2)); g.grille(u0, u1, z0, z1, -.05, .14, (.06, .5, .94), .009)
    return g
def leaf_panels(g, u0, u1, z0, z1, n, k=3, col=FRAME):
    """A timber leaf with k raised fields."""
    g.box(u0, u1, z0, z1, n - .05, n, PAINT, col, 'b'); H = z1 - z0; hs = {3: (.2, .33, .33), 2: (.3, .52), 4: (.15, .25, .25, .22)}[k]; gap = (1 - sum(hs)) / (k + 1); z = z0
    for q in hs: a, b = z + gap * H, z + (gap + q) * H; g.ring(box2(u0 + .08, a, u1 - .08, b), box2(u0 + .12, a + .04, u1 - .12, b - .04), n, n + .028, PAINT, col); z = b
def iron_door(g, u0, u1, z0, z1, n, pattern=0):
    """Glazed door with an iron grid: the usual entrance of the 1930s."""
    m = (u0 + u1) / 2; g.window(u0, u1, z0, z1, n, (1, 1), (1, 1), fw=.06, lw=.07, col=IRON, panel=.42, transom=.45)
    for a, b in ((u0 + .13, m - .07), (m + .07, u1 - .13)):
        for i in range(1, 4): u = a + (b - a) * i / 4; g.tube([(u, z0 + .55, n + .03), (u, z1 - .6, n + .03)], .007, col=IRON)
        for z in ((.9, 1.25, 1.6, 1.95) if pattern == 0 else (1.0, 1.1, 1.8, 1.9)): g.tube([(a, z0 + z, n + .03), (b, z0 + z, n + .03)], .007, col=IRON)
    g.tube([(m - .1, z0 + .85, n + .06), (m - .1, z0 + 1.3, n + .06)], .016, col=own('a58a4a')); g.tube([(m + .1, z0 + .85, n + .06), (m + .1, z0 + 1.3, n + .06)], .016, col=own('a58a4a'))
def bells(g, u, z, n): g.box(u - .09, u + .09, z, z + .3, n, n + .025, PAINT, STEEL, 'b'); g.rect(u - .06, z + .2, u + .06, z + .26, n + .027, PAINT, DARK)
def x_door(v):
    g = Geo('x_door', 2.8, 4.0); w = g.w; g.room = (-1.1, 1.1, 0, 3.2)
    def cut(H, mat=WALL, d=.3): g.flat([(-w / 2, 0), H[0], *H[:1:-1], H[1], (w / 2, 0), (w / 2, 4), (-w / 2, 4)], 0, mat); g.reveal(H[1:] + H[:1], 0, -d, mat, open_=True)
    steps = lambda u0, u1, d=.3: (g.box(u0, u1, 0, .07, -d, .3, BASE, skip='b'), g.box(u0, u1, .07, .14, -d, .0, BASE, skip='b'))
    if v == 0:                                                      # Bucharest 1930s: marble frame, iron and glass, round-cornered canopy
        H = rect_hole(-.85, .85, 0, 2.95); cut(H); s = [(0, -.02), (0, .06), (.26, .06), (.26, 0)]; g.sweep(H[1:] + H[:1], s, BASE); steps(-.85, .85); iron_door(g, -.85, .85, .14, 2.95, -.3)
        p = curved_front(-1.32, 1.32, .85, .3, 5); plan_run(g, p, [(0, 3.36), (0, 3.18)], TRIM); fan(g, p, 3.18, TRIM, up=False); fan(g, p, 3.36, BASE); g.drip(-1.3, 1.3, 3.2, .3, .6); bells(g, 1.2, 1.35, 0)
        g.run(-w / 2, -1.12, [(0, .84), (.05, .8), (.05, 0)], BASE, 'r'); g.run(1.12, w / 2, [(0, .84), (.05, .8), (.05, 0)], BASE, 'l')
    elif v == 1:                                                    # the same time: stepped surround, no canopy
        H = rect_hole(-.75, .75, 0, 2.7); cut(H); g.sweep(H[1:] + H[:1], [(0, 0), (0, .03), (.12, .03), (.12, .07), (.24, .07), (.24, .11), (.36, .11), (.36, 0)], TRIM); steps(-.75, .75); iron_door(g, -.75, .75, .14, 2.7, -.3, 1)
        g.box(-1.15, 1.15, 3.06, 3.16, 0, .22, TRIM, skip='b'); g.drip(-1.15, 1.15, 3.08, .4, .7); bells(g, 1.24, 1.35, 0); g.grille(-.55, .55, 3.35, 3.75, .01, .12, (.0, 1.), .007)
    elif v == 2:                                                    # panel block: concrete canopy on a wall, steel door
        H = rect_hole(-.95, .95, 0, 2.5); cut(H, d=.2); g.box(-1.35, 1.35, 2.72, 2.9, 0, 1.15, TRIM, skip='b'); g.drip(-1.35, 1.35, 2.74, .3, .8); g.box(-1.35, -1.22, 0, 2.72, 0, 1.0, WALL, skip='bt'); g.box(-1.0, 1.0, 0, .15, -.2, .9, BASE, skip='b')
        g.window(-.95, .95, .15, 2.5, -.2, (1, .62), (1, 1), fw=.07, lw=.08, col=own('5d6468'), panel=.95, transom=.4); bells(g, 1.15, 1.3, 0); g.tube([(-.2, 1.0, -.13), (-.2, 1.4, -.13)], .015, col=STEEL)
        for i, c in enumerate(('d9d6cb', 'c8d0d4', 'd8cfa8')): g.rect(1.02 + (i % 2) * .16, 1.75 + i * .2, 1.16 + (i % 2) * .16, 1.93 + i * .2, .006, PAINT, own(c))
        g.run(1.0, w / 2, [(0, 1.02), (.04, .99), (.04, 0)], BASE, 'l')
    elif v in (3, 4):                                               # Milan, old house: tall timber door in a stone frame
        H = arch(-.78, .78, 0, 2.55, 12, .7) if v == 3 else rect_hole(-.75, .75, 0, 3.1); cut(H, BASE, .32); g.sweep(H[1:] + H[:1], [(0, 0), (0, .06), (.1, .06), (.115, .09), (.22, .09), (.24, .06), (.24, 0)], TRIM); z = 2.5
        for a, b in ((-.76, -.005), (.005, .76)): leaf_panels(g, a, b, .03, z, -.3, 3)
        g.box(-.78, .78, z, z + .1, -.36, -.26, PAINT, FRAME, 'b')
        if v == 3: g.flat([q for q in H[2:]], -.33, GLASS); [g.tube([(0, 2.62, -.29), (.78 * math.cos(t) * .95, 2.6 + .62 * math.sin(t), -.29)], .01) for t in np.linspace(.35, math.pi - .35, 5)]
        else: g.rect(-.75, z + .1, .75, 3.1, -.33, GLASS); g.grille(-.75, .75, z + .1, 3.1, -.29, .13, (.5,), .008)
        g.box(-.13, .13, H[8][1] - .12 if v == 3 else 3.02, 3.62, 0, .14, TRIM, skip='b'); g.run(-w / 2, w / 2, [(0, 4.0), (.13, 3.97), (.13, 3.9), (.07, 3.84), (0, 3.8)], TRIM, ''); courses(g, 1.02, 3.8, .39, [(-1.04, 1.04, 0, 3.7)], .028)
        for a, b, c in ((-w / 2, -1.02, 'r'), (1.02, w / 2, 'l')): g.run(a, b, [(0, .98), (.06, .95), (.06, 0)], BASE, c)
        bells(g, 1.2, 1.4, .03); [g.tube([(s * .1, 1.2, -.27), (s * .1, 1.2, -.22), (s * .1, 1.1, -.22)], .018, col=own('a58a4a')) for s in (-1, 1)]
    elif v in (5, 6):                                               # condominium: marble, wide glazed front
        d = .25 if v == 5 else .45; H = rect_hole(-1.15, 1.15, 0, 2.75); cut(H, BASE, d); g.window(-1.15, 1.15, .08, 2.75, -d, (.8, 1, .8), fw=.06, lw=.055, col=own('8b7a55') if v == 5 else own('3a3835'), transom=.0 or None); g.box(-1.15, 1.15, 0, .08, -d, .05, BASE, skip='b')
        g.face([(-1.15, 2.75, -d), (1.15, 2.75, -d), (1.15, 2.75, 0), (-1.15, 2.75, 0)], TRIM); g.box(-1.3, 1.3, 2.95, 3.07, 0, .9 if v == 5 else .15, TRIM, skip='b'); g.drip(-1.3, 1.3, 2.96, .2, .5); bells(g, 1.27, 1.3, 0); g.tube([(.36, .95, -d + .06), (.36, 1.5, -d + .06)], .018, col=own('a58a4a')); g.run(-w / 2, w / 2, [(0, 4.0), (.03, 4.0), (.03, 3.72), (0, 3.72)], TRIM, '')
        for z in (.68, 1.36, 2.04): [g.box(a, b, z - .004, z + .004, 0, .002, PAINT, DARK, 'blr') for a, b in ((-w / 2, -1.15), (1.15, w / 2))]
    else:                                                           # small plain house
        H = rect_hole(-.55, .55, 0, 2.4); cut(H, d=.2); g.sweep(H[1:] + H[:1], [(0, 0), (0, .025), (.12, .025), (.12, 0)], TRIM); steps(-.7, .7, .2); leaf_panels(g, -.55, .55, .14, 2.4, -.2, 2); g.box(-.95, .95, 2.62, 2.7, 0, .7, PAINT, SHEET, 'b'); [g.tube([(s * .85, 2.2, 0), (s * .85, 2.62, .6)], .014, col=IRON) for s in (-1, 1)]; g.run(-w / 2, -.7, [(0, .6), (.04, .57), (.04, 0)], BASE, 'r'); g.run(.7, w / 2, [(0, .6), (.04, .57), (.04, 0)], BASE, 'l')
    return g
def x_gate(v):
    """Carriage gate: 0, 2 round head; 1, 3 flat head; 2 and 3 stand open and show a painted passage."""
    g = Geo('x_gate', 3.4, 4.0); w = g.w; H = arch(-1.25, 1.25, 0, 2.35, 16, 1.05) if v % 2 == 0 else rect_hole(-1.2, 1.2, 0, 3.2); g.flat([(-w / 2, 0), H[0], *H[:1:-1], H[1], (w / 2, 0), (w / 2, 4), (-w / 2, 4)], 0, BASE); d = .4; g.reveal(H[1:] + H[:1], 0, -d, BASE, open_=True)
    g.sweep(H[1:] + H[:1], [(0, 0), (0, .06), (.12, .06), (.14, .1), (.26, .1), (.28, .06), (.28, 0)], TRIM); u = H[1][0]; top = 2.35 if v % 2 == 0 else 2.65; g.room = (-1.7, 1.7, 0, 3.9)
    if v < 2:
        for a, b in ((-u, -.01), (.01, u)): leaf_panels(g, a, b, .03, top, -.36, 4)
        m = .62; g.ring(box2(m - .4, .1, m + .4, 2.05), box2(m - .37, .13, m + .37, 2.02), -.36, -.325, PAINT, FRAME)          # the small door in the big one
    else:
        g.rect(-u, 0, u, top, -d, PASS)
        for s in (-1, 1): p = [(s * u, 0, -.06), (s * u, 0, -d), (s * u, top, -d), (s * u, top, -.06)]; q = [(a - s * .06, b, c) for a, b, c in p]; g.face(q if s < 0 else q[::-1], PAINT, FRAME)
    g.box(-u, u, top, top + .11, -.42, -.3, PAINT, FRAME, 'b')
    if v % 2 == 0: g.flat(H[2:], -.38, GLASS); [g.tube([(0, top + .1, -.34), (1.2 * math.cos(t), top + .1 + .93 * math.sin(t), -.34)], .012) for t in np.linspace(.3, math.pi - .3, 7)]
    else: g.rect(-u, top + .11, u, 3.2, -.38, GLASS); g.grille(-u, u, top + .11, 3.2, -.33, .15, (.5,), .01)
    g.run(-.16, .16, [(0, 3.8), (.18, 3.78), (.15, 3.5), (.12, 3.3 if v % 2 == 0 else 3.15), (0, 3.28 if v % 2 == 0 else 3.13)], TRIM)
    g.run(-w / 2, w / 2, [(0, 4.0), (.13, 3.97), (.13, 3.9), (.07, 3.84), (0, 3.8)], TRIM, ''); courses(g, 1.02, 3.8, .39, [(-1.58, 1.58, 0, 3.75)], .028)
    for a, b, c in ((-w / 2, -u - .27, 'r'), (u + .27, w / 2, 'l')): g.run(a, b, [(0, .98), (.06, .95), (.06, 0)], BASE, c)
    return g

# ================================================================ first, plainer versions of the other window families, so that no house stays empty
def tall_window(name, w, h, u, z0, z1, head='flat', hood=None, shutters=None, base=WALL, bars=(1, 3), string=True, room=None, ajar=None):
    g = Geo(name, w, h); H = rect_hole(-u, u, z0, z1) if head == 'flat' else arch(-u, u, z0, z1 - u * (1 if head == 'round' else .35), 10, None if head == 'round' else u * .35); g.walled([H], 0, base); g.reveal(H, 0, -.2, base)
    path = H[1:] + H[:1]; g.sweep(path, [(0, 0), (0, .03), (.08, .03), (.09, .055), (.16, .055), (.16, 0)], TRIM); g.run(-u - .27, u + .27, [(0, z0), (.14, z0 - .015), (.14, z0 - .07), (.03, z0 - .13), (0, z0 - .13)], TRIM); g.drip(-u - .27, u + .27, z0 - .1, .8, .9)
    if string: g.run(-w / 2, w / 2, [(0, .17), (.05, .16), (.08, .12), (.08, .07), (0, 0)], TRIM, '')
    if hood == 'pediment':
        z = z1 + .2; g.run(-u - .32, u + .32, [(0, z + .14), (.17, z + .12), (.17, z + .06), (.06, z), (0, z)], TRIM); a = u + .32; P = [(-a, z + .13), (a, z + .13), (0, z + .5)]; g.flat(P, .05, TRIM); g.sweep([(a, z + .13), (0, z + .5), (-a, z + .13)], [(0, .05), (0, .14), (.07, .17), (.07, 0)], TRIM); g.drip(-a, a, z + .05, .4, .6)
    elif hood == 'flat':
        z = z1 + .2; g.run(-u - .32, u + .32, [(0, z + .3), (.2, z + .27), (.2, z + .2), (.08, z + .12), (.05, z), (0, z)], TRIM); g.drip(-u - .3, u + .3, z + .1, .4, .6)
    elif hood == 'key': z = H[len(H) // 2 + 1][1] if head != 'flat' else z1; g.run(-.1, .1, [(0, z + .34), (.14, z + .32), (.09, z - .02), (0, z - .02)], TRIM)
    g.window(-u, u, z0, z1 if head == 'flat' else z1 - u * (1 if head == 'round' else .35), -.2, (1, 1), bars, open_=ajar)
    if head != 'flat': g.flat(H[2:], -.23, GLASS); g.sweep(H[2:], [(-.06, -.2), (0, -.2)], PAINT, col=FRAME); g.bar(0, H[2][1], 0, H[len(H) // 2 + 1][1], -.2, .05, .04, FRAME)
    if shutters is not None: persiane(g, -u, u, z0 + .02, z1 - .02, shutters)
    return g
def b_ecl_win(v):
    if v == 5: return tall_window('b_ecl_win', 2.4, 4.0, .56, .85, 3.0, 'flat', 'flat', ajar=(1, 'swing'))
    return tall_window('b_ecl_win', 2.4, 4.0, .56, .85, 3.0, ('flat', 'flat', 'round', 'flat', 'segment')[v], ('pediment', 'flat', 'key', 'pediment', 'key')[v])
def b_neo_win(v):
    if v == 4: return tall_window('b_neo_win', 2.6, 3.6, .55, .9, 2.85, 'flat', None, bars=(1, 2), string=False, ajar=(0, 'swing'))
    return tall_window('b_neo_win', 2.6, 3.6, .55, .9, 2.85, ('round', 'round', 'segment', 'flat')[v], ('key', None, 'key', None)[v], bars=(1, 2), string=v % 2 == 0)
def b_neo_arch(v):
    g = Geo('b_neo_arch', 3.4, 3.6); r = .42; Z = 2.35; hs = [arch(c - r, c + r, .95, Z, 10) for c in (-.98, 0, .98)]; g.walled(hs)
    for H in hs: g.reveal(H, 0, -.3); g.sweep(H[1:] + H[:1], [(0, 0), (0, .035), (.05, .05), (.065, .05), (.065, 0)], TRIM); a, b = H[0][0], H[1][0]; g.window(a, b, .95, Z, -.3, (1,), (1, 2)); g.flat(H[2:], -.33, GLASS)
    for c in (-.49, .49): g.tube([(c, 1.05, .07), (c, 2.2, .07)], .06, TRIM, WHITE, 8); g.box(c - .1, c + .1, 2.2, 2.36, 0, .16, TRIM, skip='b'); g.box(c - .1, c + .1, .95, 1.06, 0, .16, TRIM, skip='b')
    g.box(-1.55, 1.55, .82, .95, 0, .2, TRIM, skip='b'); g.drip(-1.55, 1.55, .84, .8, .9); return g
def m_lib_win(v): return tall_window('m_lib_win', 2.4, 3.9, .54, .85, 2.95, ('segment', 'flat', 'segment', 'flat', 'segment')[v], ('key', 'flat', 'key', 'flat', 'key')[v], (0, 0, 2, 2, 1)[v])
def m_lib_balc(v): return tall_window('m_lib_balc', 2.4, 3.9, .56, .1, 2.95, 'segment', 'key', (0, 2, 0)[v], string=False)
def m_rin_win(v):
    g = Geo('m_rin_win', 2.6, 3.3); H = rect_hole(-.48, .48, .95, 2.55); g.walled([H]); g.reveal(H, 0, -.2); g.box(-.6, .6, .88, .95, 0, .09, TRIM, skip='b'); g.drip(-.6, .6, .9, .8, 1.); g.window(-.48, .48, .95, 2.55, -.2, (1, 1), (1, 3)); persiane(g, -.48, .48, .97, 2.53, (0, 2, 1, 0)[v]); return g
def b_out_win(v):
    g = Geo('b_out_win', 2.8, 2.9); H = rect_hole(-.7, .7, .95, 2.3); g.walled([H]); g.reveal(H, 0, -.15); g.ring(box2(-.82, .83, .82, 2.42), H, 0, .02, TRIM); g.box(-.84, .84, .8, .86, 0, .09, TRIM, skip='b'); g.drip(-.84, .84, .82, .7, .9); g.window(-.7, .7, .95, 2.3, -.15, (1, 1)); g.run(-1.4, 1.4, [(0, .5), (.03, .48), (.03, 0)], BASE, '')
    if v % 2: g.slats(-.67, .67, 2.3 - (.4 if v == 1 else .9), 2.3, -.08)
    return g
def x_new_win(v):
    g = Geo('x_new_win', 3.0, 2.9); tall = v in (1, 3); H = rect_hole(-.95, .95, .12 if tall else .9, 2.45); g.walled([H]); g.reveal(H, 0, -.2); z = H[0][1]; g.box(-1., 1., z - .03, z, 0, .06, PAINT, ZINC, 'b'); g.drip(-1, 1, z, .4, .5); g.window(-.95, .95, z, 2.45, -.2, (1, 1), fw=.06, lw=.055)
    if tall: [g.tube([(-.95 + i * .19, z + .05, .03), (-.95 + i * .19, 1.1, .03)], .008, col=IRON) for i in range(11)]; g.tube([(-.97, 1.1, .03), (.97, 1.1, .03)], .02, col=IRON)
    return g
def x_new_balc(v):
    g = x_new_win(1); g.name = 'x_new_balc'; g.w = 3.2; g.box(-1.5, 1.5, -.02, .14, 0, 1.2, TRIM, skip='b'); g.drip(-1.5, 1.5, 0, .2, .3); c = own('8fa0a0') if v else own('4a4c4c')
    g.box(-1.48, 1.48, .2, 1.1, 1.14, 1.16, PAINT, c, ''); [g.box(s * 1.47 - .01, s * 1.47 + .01, .2, 1.1, .02, 1.14, PAINT, c, 'b') for s in (-1, 1)]; g.tube([(-1.48, 1.13, 0), (-1.48, 1.13, 1.15), (1.48, 1.13, 1.15), (1.48, 1.13, 0)], .02, col=STEEL); return g
def x_glass(v):
    g = Geo('x_glass', 3.0, 3.6); w = g.w; g.room = (-w / 2, w / 2, 0, 3.4); g.rect(-w / 2, .85, w / 2, 3.6, -.06, GLASS); g.rect(-w / 2, 0, w / 2, .85, -.05, PAINT, (1.4, 1.4, 1.4, .75) if v % 2 else own('3d474c'))
    for u in (-w / 2 + .02, 0, w / 2 - .02): g.box(u - .03, u + .03, 0, 3.6, -.06, .03, PAINT, own('5a5f61'), 'btd')
    for z in (.0, .85, 2.9): g.box(-w / 2, w / 2, z, z + .06, -.06, .01, PAINT, own('5a5f61'), 'blr')
    return g
def x_tow_balc(v): g = x_new_balc(1); g.name = 'x_tow_balc'; g.w, g.h = 3.2, 2.9; return g
def x_public(v):
    g = Geo('x_public', 3.2, 3.7); H = rect_hole(-1.15, 1.15, .95, 3.05); g.walled([H]); g.reveal(H, 0, -.22); g.ring(box2(-1.3, .8, 1.3, 3.2), H, 0, .04, TRIM); g.box(-1.35, 1.35, .74, .82, 0, .12, TRIM, skip='b'); g.drip(-1.35, 1.35, .76, .7, .8); g.window(-1.15, 1.15, .95, 3.05, -.22, (1, 1, 1), (1, 1), transom=.55); g.run(-1.6, 1.6, [(0, .14), (.05, .12), (.05, .02), (0, 0)], TRIM, ''); return g
def m_ind_win(v):
    g = Geo('m_ind_win', 4.0, 4.5); H = rect_hole(-1.5, 1.5, 1.4, 3.8) if v % 2 else arch(-1.5, 1.5, 1.4, 3.4, 12, .55); g.walled([H]); g.reveal(H, 0, -.2); g.sweep(H[1:] + H[:1], [(0, 0), (0, .03), (.2, .03), (.2, 0)], TRIM); g.box(-1.65, 1.65, 1.3, 1.4, 0, .1, TRIM, skip='b'); g.drip(-1.65, 1.65, 1.32, 1.2, 1.); top = 3.8 if v % 2 else 3.4; g.window(-1.5, 1.5, 1.4, top, -.2, (1, 1, 1), (3, 4), fw=.05, lw=.03, col=own('6a5a50'))
    if v % 2 == 0: g.flat(H[2:], -.23, GLASS)
    return g
def m_ind_gate(v):
    g = Geo('m_ind_gate', 4.5, 4.5); H = rect_hole(-1.7, 1.7, 0, 3.6); g.flat([(-2.25, 0), H[0], H[3], H[2], H[1], (2.25, 0), (2.25, 4.5), (-2.25, 4.5)], 0, WALL); g.reveal(H[1:] + H[:1], 0, -.25, WALL, open_=True); g.slats(-1.68, 1.68, .04, 3.6, -.2, .12, .02, (spray('5f6f78'), spray('7a4a3a'), spray('7f8688'))[v]); g.drip(-1.7, 1.7, 3.5, .5, .5); return g

# ================================================================ walls, tops and things on walls
def x_pier(v): g = Geo('x_pier', 1., 1.); g.rect(-.5, 0, .5, 1, 0, WALL); return g
def x_blind(v): g = Geo('x_blind', 1., 1.); g.rect(-.5, 0, .5, 1, 0, GABLE); return g
def x_quoin(v):
    g = Geo('x_quoin', .5, 3.8); g.rect(-.25, 0, .25, 3.8, 0, WALL); k = 10
    for i in range(k): z = 3.8 * i / k; a = .25 if (i + v) % 2 else .16; g.run(-a, a, [(0, z + .37), (.035, z + .355), (.035, z + .025), (0, z + .01)], TRIM)
    return g
def x_balc_plain(v):
    g = Geo('x_balc_plain', 3., 1.1); a, d = 1.3, .95; g.box(-a, a, -.08, .06, 0, d, TRIM, skip='b'); g.drip(-a, a, -.05, .15, .8)
    P = [(-a + .03, 1., 0), (-a + .03, 1., d - .04), (a - .03, 1., d - .04), (a - .03, 1., 0)]; g.tube(P, .02, col=IRON); g.tube([(u, .14, n) for u, _, n in P], .012, col=IRON)
    if v < 2: [g.tube([(-a + .03 + (2 * a - .06) * i / 20, .1, d - .04), (-a + .03 + (2 * a - .06) * i / 20, 1., d - .04)], .007, col=IRON) for i in range(21)]; [g.tube([(s * (a - .03), .1, (d - .04) * i / 7), (s * (a - .03), 1., (d - .04) * i / 7)], .007, col=IRON) for s in (-1, 1) for i in range(1, 7)]
    else: g.box(-a + .05, a - .05, .16, .92, d - .05, d - .04, PAINT, own('a5a89c'), ''); [g.box(s * (a - .03) - .005, s * (a - .03) + .005, .16, .92, .03, d - .06, PAINT, own('a5a89c'), 'b') for s in (-1, 1)]
    if v == 1: flower_box(g, -.6, .85, d + .06, .7)
    return g
def x_balc_solid(v):
    g = Geo('x_balc_solid', 3., 1.1); p = curved_front(-1.32, 1.32, .9, .4 if v < 2 else .06, 6 if v < 2 else 2); t = .1; plan_run(g, p, [(.03, 1.), (.03, .93), (0, .92), (0, .06), (.03, .04), (.03, -.1)], WALL); plan_run(g, p, [(-t, 1.), (.03, 1.)], TRIM); plan_run(g, p[::-1], [(t, 1.), (t, .06)], WALL); fan(g, p, -.1, TRIM, up=False); fan(g, p, .06, BASE); g.drip(-1.3, 1.3, .95, .8, .8); g.drip(-1.3, 1.3, -.05, .1, .9)
    if v == 1: flower_box(g, .4, .9, 1.0, .8)
    return g
def x_balc_iron(v):
    g = Geo('x_balc_iron', 2.4, 1.1); a, d = .95, .62; g.run(-a, a, [(0, .05), (d, .05), (d, -.03), (d - .03, -.05), (d - .05, -.09), (0, -.09)], TRIM); g.drip(-a, a, -.05, .15, 1.)
    for u in (-.68, .68): g.run(u - .07, u + .07, [(0, -.09), (d * .8, -.09), (d * .78, -.18), (d * .5, -.24), (d * .3, -.42), (.06, -.5), (0, -.52)], TRIM)
    q = d - .05; e = a - .04; P = [(-e, 0), (-e, q), (e, q), (e, 0)]
    for z, r in ((1., .02), (.88, .009), (.13, .012)): g.tube([(u, z, n) for u, n in P], r, col=IRON)
    def fill(A, B, k):
        for i in range(k + 1):
            t = i / k; at = lambda s, z: (A[0] + (B[0] - A[0]) * s, z, A[1] + (B[1] - A[1]) * s); g.tube([at(t, .05), at(t, 1.)], .007, col=IRON)
            if i < k:
                c = (i + .5) / k; r = .5 / k
                if v % 2 == 0: g.tube([at(c + r * .82 * math.sin(s) * (1 if s < math.pi else 1), .5 + .30 * math.cos(s)) for s in np.linspace(0, math.tau, 13)], .006, col=IRON)
                else: g.tube([at(c + r * x, z) for x, z in ((0, .13), (.7, .28), (-.2, .46), (-.7, .62), (.2, .8), (0, .88))], .006, col=IRON); g.tube([at(c + r * -x, z) for x, z in ((0, .13), (.7, .28), (-.2, .46), (-.7, .62), (.2, .8), (0, .88))], .006, col=IRON)
    fill((-e, q), (e, q), 11); fill((-e, 0), (-e, q), 3); fill((e, 0), (e, q), 3); return g
def x_canopy(v):
    g = Geo('x_canopy', 3.2, .8); a, b = -1.55, 1.55; out = (1.15, .9, .16, 1.25)[v]; z0, z1 = (.1, .2, .5, .05)[v], .72; k = 1; g.box(a, b, z1, z1 + .1, 0, .12, PAINT, STEEL, 'b')
    g.face([(a, z0, out), (b, z0, out), (b, z1, .1), (a, z1, .1)], PAINT, FABRIC); g.face([(b, z0 - .01, out - .01), (a, z0 - .01, out - .01), (a, z1 - .01, .09), (b, z1 - .01, .09)], PAINT, (.5, .5, .5, .25)); n = 12
    for i in range(n): u, w = a + (b - a) * i / n, a + (b - a) * (i + 1) / n; g.face([(u, z0 - .2, out), ((u + w) / 2, z0 - .235, out), (w, z0 - .2, out), (w, z0, out), (u, z0, out)], PAINT, FABRIC)
    for u in (a + .05, b - .05): g.tube([(u, z0 + .1, .05), (u, z0, out - .02)], .012, col=STEEL)
    return g
def x_sign(v):
    g = Geo('x_sign', 3., .6); q = g.sheet(); d = (.05, .1, .05, .16, .08, .05, .1, .05)[v]; g.box(-1.5, 1.5, 0, .6, 0, d, PAINT, (.35, .35, .35, .25), 'bf'); g.face([(-1.5, 0, d), (1.5, 0, d), (1.5, .6, d), (-1.5, .6, d)], 'KitSign')
    if v in (1, 6): [g.tube([(u, .66, d), (u, .7, d + .3)], .01, col=IRON) or g.box(u - .05, u + .05, .62, .7, d + .24, d + .34, PAINT, IRON, '') for u in (-1., 0, 1.)]
    return g
def x_ac(v):
    g = Geo('x_ac', .8, .6); W, H, D = (.78, .54, .27) if v < 2 else (.7, .48, .24); n0 = .14; c = (own('d9d8d0'), own('c4c0b2'), own('dcdcd8'))[v]; g.box(-W / 2, W / 2, 0, H, n0, n0 + D, PAINT, c, ''); m = -W * .12; k = 14; R = H * .4; f = n0 + D + .004
    g.flat([(m + R * math.cos(t), H / 2 + R * math.sin(t)) for t in np.arange(k) / k * math.tau], f, PAINT, col=own('3a3c3c'))
    for r in (R, R * .7, R * .4): P = [(m + r * math.cos(t), H / 2 + r * math.sin(t), f + .008) for t in np.linspace(0, math.tau, 13)]; g.tube(P, .005, col=c, k=3)
    for t in range(4): a = t * math.pi / 4; g.bar(m - R * math.cos(a), H / 2 - R * math.sin(a), m + R * math.cos(a), H / 2 + R * math.sin(a), f + .008, .01, .008, c)
    for u in (-W / 2 + .1, W / 2 - .1): g.tube([(u, -.03, 0), (u, -.03, n0 + D)], .016, col=RUST if v else GALV); g.tube([(u, -.3, 0), (u, -.03, n0 + D * .8)], .01, col=RUST if v else GALV)
    g.tube([(W / 2, .12, n0 + .1), (W / 2 + .08, .1, .1), (W / 2 + .09, .3, .02), (W / 2 + .09, .75, .02)], .018, col=own('cfccc0'), k=5); g.tube([(-W / 2 + .1, 0, n0 + .05), (-W / 2 + .1, -.9, .03)], .008, col=own('b9b6aa'), k=3); return g
def x_dish(v):
    g = Geo('x_dish', .8, .8); c = own('cfcfca'); k, m = 14, 4; R = .38
    def p(r, t): return (r * math.cos(t), .4 + r * math.sin(t) * .96 + (r / R) ** 2 * 0, .42 + (r / R) ** 2 * .09 + r * math.sin(t) * -.25)
    for i in range(m):
        for j in range(k):
            a, b = i * R / m, (i + 1) * R / m; s, t = j / k * math.tau, (j + 1) / k * math.tau; q = [p(a, s), p(b, s), p(b, t), p(a, t)] if i else [p(0, 0), p(b, s), p(b, t)]; g.face(q, PAINT, c); g.face([(x, y, z - .006) for x, y, z in q[::-1]], PAINT, own('a8a8a2'))
    g.tube([(0, .1, .4), (0, .28, .78)], .01, col=STEEL); g.box(-.03, .03, .26, .34, .74, .82, PAINT, own('8a8a86'), ''); g.tube([(0, .4, .4), (0, .3, .06), (0, .3, 0)], .02, col=GALV); return g
def x_downpipe(v):
    g = Geo('x_downpipe', .15, 3.2); c = (own('8b9091'), own('6d5a4a'))[v]; g.tube([(0, 0.02, .09), (0, 3.2, .09)], .05, col=c, k=8); [g.tube([(0, z, .09), (0, z + .03, .09)], .06, col=GALV, k=8) for z in (.4, 1.6, 2.8)]; return g
def x_cables(v):
    g = Geo('x_cables', 6., .4); r = np.random.default_rng(v + 3)
    for i in range(3 + v): z = .1 + .08 * i; n = .03 + .02 * r.random(); P = [(-3 + 6 * t, z + .02 * r.random() - (.05 + .08 * r.random()) * math.sin(t * math.pi * 3) ** 2, n) for t in np.linspace(0, 1, 13)]; g.tube(P, .008 + .006 * r.random(), col=own('1d1c1b'), k=3)
    g.box(-.2, .1, .05, .35, 0, .09, PAINT, own('b8b6ac'), 'b'); return g
def x_laundry(v):
    g = Geo('x_laundry', 1.6, 1.); C = ('d8d4c8', '4a6a8a', 'b0504a', 'c9b35a', '6f8a6a', '8a8f98', 'e2dfd6', '35506a')
    if v % 3 == 2: flower_box(g, -.35, .02, .28, .7); flower_box(g, .4, .02, .28, .6); return g
    g.tube([(-.75, .3, .02), (-.75, .3, .5), (.75, .3, .5), (.75, .3, .02)], .008, col=PLASTIC); [g.tube([(-.75, .3, n), (.75, .3, n)], .003, col=PLASTIC, k=3) for n in (.2, .35)]; r = np.random.default_rng(v)
    x = -.72; C = ('cfcabc', '55687c', '8e5a54', 'b3a36c', '73806e', '83868c', 'd6d2c8', '3c4a5c', '9aa6b0', '4a4644')
    def cloth(a, b, top, l, n, c, taper=0.):                        # hangs in soft folds from the line, a little uneven at the hem
        k = 5; ph = r.random() * 6; U = np.linspace(a, b, k + 1); mid = (a + b) / 2
        F = [.004 + .012 * math.sin(ph + i * 2.1) for i in range(k + 1)]; Z = [top - .008 * math.sin(math.pi * i / k) for i in range(k + 1)]; L = [top - l * (.95 + .07 * math.sin(ph * 2 + i * 1.3)) for i in range(k + 1)]; B = [mid + (u - mid) * (1 - taper) for u in U]
        for i in range(k):
            t = own(c, .8 + .28 * (i % 2)); g.face([(B[i], L[i], n + 2.4 * F[i]), (B[i + 1], L[i + 1], n + 2.4 * F[i + 1]), (U[i + 1], Z[i + 1], n + F[i + 1] * .4), (U[i], Z[i], n + F[i] * .4)], PAINT, t)
            g.face([(B[i + 1], L[i + 1], n + 2.4 * F[i + 1] - .004), (B[i], L[i], n + 2.4 * F[i] - .004), (U[i], Z[i], n + F[i] * .4 - .004), (U[i + 1], Z[i + 1], n + F[i + 1] * .4 - .004)], PAINT, own(c, .7))
    while x < .55:
        kind = int(r.integers(4)); c = C[int(r.integers(10))]; n = (.2, .35, .5)[int(r.integers(3))]
        if kind == 0: w = .34 + .1 * r.random(); cloth(x + .09, x + w - .09, .3, .5, n, c, -.08); cloth(x, x + .1, .29, .24, n, c); cloth(x + w - .1, x + w, .29, .24, n, c)      # shirt
        elif kind == 1: w = .3; cloth(x, x + .145, .3, .72, n, c, .15); cloth(x + .155, x + w, .3, .7, n, c, .15)                                             # trousers
        elif kind == 2: w = .12; cloth(x, x + .1, .3, .2, n, c, .2)
        else: w = .34 + .22 * r.random(); cloth(x, x + w, .3, .38 + .3 * r.random(), n, c)
        x += w + .02 + .05 * r.random()
    return g
def x_cornice_rich(v):
    g = Geo('x_cornice_rich', 2.4, .9); w = g.w; g.run(-w / 2, w / 2, [(-.3, .9), (.52, .88), (.55, .84), (.55, .78), (.47, .74), (.42, .66), (.42, .6), (.14, .58), (.14, .4), (.1, .36), (.05, .32), (.05, .12), (.08, .1), (.08, .03), (0, 0)], TRIM, ''); g.drip(-w / 2, w / 2, .7, .7, .8); k = 4
    for i in range(k):
        u = -w / 2 + w * (i + .5) / k
        if v % 2 == 0: g.run(u - .07, u + .07, [(.14, .58), (.38, .58), (.38, .53), (.3, .46), (.2, .4), (.14, .37)], TRIM)
        else: [g.box(u + s * .15 - .05, u + s * .15 + .05, .45, .57, .13, .24, TRIM, skip='bt') for s in (-1, 1)]
    return g
def x_cornice_plain(v): g = Geo('x_cornice_plain', 3., .3); d = (.32, .45, .22)[v]; g.run(-1.5, 1.5, [(-.05, .3), (d, .28), (d, .14), (.05, .1), (.03, 0), (0, 0)], TRIM, ''); g.drip(-1.5, 1.5, .15, .2, .8); return g
def x_parapet(v): g = Geo('x_parapet', 3., .9); g.rect(-1.5, 0, 1.5, .9, 0, WALL); g.box(-1.5, 1.5, .87, .91, -.3, .05, PAINT, ZINC if v % 2 else own('6d6a64'), 'blr'); g.rect(1.5, 0, -1.5, .9, -.25, WALL); g.drip(-1.5, 1.5, .87, .9, 1.); return g
def x_eaves(v):
    g = Geo('x_eaves', 3., .6); d = (.45, .6, .75, .4)[v]; g.run(-1.5, 1.5, [(-.2, .62), (d, .5), (d, .44), (0, .44)], TRIM, ''); g.run(-1.5, 1.5, [(d, .54), (d + .02, .54), (d + .1, .5), (d + .1, .43), (d + .02, .4), (d, .42)], PAINT, '', own('7a7f80')); g.rect(-1.5, 0, 1.5, .44, 0, WALL); g.drip(-1.5, 1.5, .44, .4, .7)
    if v in (1, 2): [g.box(-1.5 + .25 + i * .5, -1.5 + .35 + i * .5, .3, .44, 0, d - .06, PAINT, own('4a3a2c'), 'bt') for i in range(6)]
    return g
def x_dormer(v):
    g = Geo('x_dormer', 1.6, 1.8); a = .62; g.flat([(-a, 0), (a, 0), (a, 1.05), (0, 1.5), (-a, 1.05)], .0, WALL, [rect_hole(-.38, .38, .2, 1.0)]); g.reveal(rect_hole(-.38, .38, .2, 1.0), 0, -.1); g.window(-.38, .38, .2, 1.0, -.1, (1, 1)); D = -2.2
    for s in (-1, 1): p = [(s * a, 0, 0), (s * a, 0, D), (s * a, 1.05, D), (s * a, 1.05, 0)]; g.face(p if s > 0 else p[::-1], WALL); q = [(s * (a + .12), .97, .12), (s * (a + .12), .97, D), (0, 1.56, D), (0, 1.56, .12)]; g.face(q if s > 0 else q[::-1], PAINT, own('6f706c'))
    g.sweep([(a + .1, .98), (0, 1.55), (-a - .1, .98)], [(-.08, .12), (0, .12)], TRIM); return g
def x_chimney(v):
    g = Geo('x_chimney', .8, 1.6); a, b = (.35, .25) if v % 2 else (.28, .28); g.box(-a, a, -.8, 1.3, -b, b, WALL if v < 3 else BASE, skip='td'); g.box(-a - .06, a + .06, 1.3, 1.42, -b - .06, b + .06, TRIM, skip=''); [g.tube([(u, 1.42, 0), (u, 1.7, 0)], .08, col=TERRA, k=8) for u in ((-.18, .18) if v % 2 else (0,))]; g.drip(-a, a, 1.3, .8, 1.); return g
def x_vent(v): g = Geo('x_vent', 1.4, 1.2); g.box(-.6, .6, 0, 1.0, -.35, .35, WALL, skip='d'); g.box(-.7, .7, 1.05, 1.13, -.45, .45, TRIM, skip=''); [g.box(-.5 + i * .4, -.3 + i * .4, .6, .85, .35, .355, PAINT, DARK, 'b') for i in range(3)]; g.drip(-.6, .6, 1., .8, 1.); return g
def x_hut(v):
    g = Geo('x_hut', 4., 2.8); g.box(-2, 2, 0, 2.6, -1.5, 1.5, WALL, skip='dt'); g.box(-2.15, 2.15, 2.6, 2.75, -1.65, 1.65, TRIM, skip=''); g.rect(-1.5, 0, -.6, 2., 1.51, PAINT, own('6a6e6c')); g.rect(.2, 1.2, 1.4, 1.9, 1.51, GLASS); g.drip(-2, 2, 2.6, 1.6, 1.); return g
def x_aerial(v):
    g = Geo('x_aerial', .6, 3.); H = (2.4, 3., 2.8, 3.4)[v]; g.tube([(0, 0, 0), (0, H, 0)], .02, col=GALV)
    for j, z in enumerate((H - .1, H - .7)[:1 + v % 2]):
        g.tube([(-.5, z, 0), (.5, z, 0)], .01, col=STEEL, k=3); [g.tube([(-.45 + i * .15, z, -.25 + .02 * i), (-.45 + i * .15, z, .25 - .02 * i)], .005, col=STEEL, k=3) for i in range(7)]
    if v == 2: [g.box(math.cos(t) * .3 - .08, math.cos(t) * .3 + .08, 1.4, 2.7, math.sin(t) * .3 - .05, math.sin(t) * .3 + .05, PAINT, own('d0d0cc'), '') for t in (0, 2.1, 4.2)]
    return g
def x_billboard(v):
    g = Geo('x_billboard', 9., 4.); c = (own('b7b2a4'), own('6f8794'))[v]
    g.box(-4.4, 4.4, 1.0, 3.9, 0, .12, PAINT, c, ''); g.box(-4.5, 4.5, .92, 1.0, -.03, .16, PAINT, IRON, ''); g.box(-4.5, 4.5, 3.9, 3.98, -.03, .16, PAINT, IRON, '')
    [g.tube([(u, 0, -.05), (u, 3.9, -.05)], .06, col=RUST) or g.tube([(u, 0, -1.6), (u, 2.9, -.05)], .04, col=RUST) for u in (-3.6, -1.2, 1.2, 3.6)]
    g.rect(-4.2, 1.2, 1.1, 3.7, .125, PAINT, own('d6d0c0')); g.rect(-3.9, 1.5, -.4, 1.8, .13, PAINT, own('8a3f33')); return g
def x_skylight(v): g = Geo('x_skylight', .8, 1.2); g.box(-.4, .4, 0, .08, -.6, .6, PAINT, own('5a5a56'), ''); return g
def x_fence(v):
    g = Geo('x_fence', 2.5, 1.7); a = 1.25; h = (.55, .45, .7, .3, .55, 1.0, .45)[v]; g.box(-a, a, 0, h, -.1, .1, BASE, skip='lr'); g.box(-a, a, h, h + .06, -.13, .13, TRIM, skip='lr'); g.box(-a, -a + .32, 0, 1.55, -.16, .16, BASE, skip='d'); g.box(-a - .03, -a + .35, 1.55, 1.64, -.19, .19, TRIM, skip=''); g.drip(-a, a, h, .4, .8); k = 15
    if v != 5:
        for i in range(k): u = -a + .42 + (2 * a - .5) * i / (k - 1); g.tube([(u, h + .06, 0), (u, 1.5 + (.08 if i % 2 else 0), 0)], .009, col=IRON)
        for z in (h + .16, 1.38): g.tube([(-a + .32, z, 0), (a, z, 0)], .014, col=IRON)
    return g
def x_shed(v): g = Geo('x_shed', 3.2, 2.6); g.box(-1.6, 1.6, 0, 2.3, -2.6, 0, WALL, skip='dt'); g.box(-1.75, 1.75, 2.3, 2.4, -2.75, .15, PAINT, own('7d7f7c'), ''); g.rect(-1.2, .02, 1.2, 2.05, .01, PAINT, (own('6d7a6a'), own('7a5a48'), own('8a8d8c'))[v % 3]); return g
def x_foot(v):
    """What gathers where a wall meets the pavement: grit, leaves, a few weeds. It hides the straight joint."""
    g = Geo('x_foot', 3., .1); r = np.random.default_rng(40 + v); n = 24; q = g.sheet(); U = np.linspace(-1.5, 1.5, n + 1); O = .035 + .05 * r.random(n + 1); Z = .012 + .028 * r.random(n + 1); O[-1], Z[-1] = O[0], Z[0]
    for i in range(n): c = own(('5b554b', '514b42', '655e52')[i % 3]); g.face([(U[i], -.01, O[i]), (U[i + 1], -.01, O[i + 1]), (U[i + 1], Z[i + 1], 0), (U[i], Z[i], 0)], PAINT, c)
    for i in range((10, 16, 6)[v]): u, a, l = -1.4 + 2.8 * r.random(), r.random() * 3, .02 + .025 * r.random(); m = .03 + .05 * r.random(); g.face([(u - l * math.cos(a), .012, m + l * math.sin(a)), (u + l * math.sin(a), .012, m + l * math.cos(a)), (u + l * math.cos(a), .02, m - l * math.sin(a)), (u - l * math.sin(a), .014, m - l * math.cos(a))][::1], PAINT, own(('7a5a30', '6a4a2a', '8a7440')[i % 3]))
    for i in range((3, 0, 7)[v]):
        u = -1.4 + 2.8 * r.random()
        for k in range(7): a, h = (r.random() - .5) * 1.2, .05 + .11 * r.random(); g.face([(u - .006 + k * .008, 0, .02), (u + .006 + k * .008, 0, .024), (u + k * .008 + a * h, h, .03 + .05 * r.random())], PAINT, own(('5c6b34', '6f7a3e', '4c5a2c')[k % 3]))
    return g
def x_gas(v):
    """Gas on the outside of the house, as in Bucharest: yellow pipe, 0 along the wall, 1 with riser and regulator box."""
    g = Geo('x_gas', 3., 2.6); c = own('c99a1e')
    if not v: g.tube([(-1.5, 2.45, .07), (1.5, 2.45, .07)], .02, col=c, k=6); return g
    g.tube([(.02, 2.45, .07), (0, 2.45, .07), (0, .95, .07)], .02, col=c, k=6); g.box(-.22, .24, .42, .98, 0, .24, PAINT, own('c9c6b8'), 'b'); g.box(-.2, .22, .44, .96, .24, .25, PAINT, own('b9a23a'), 'b'); g.tube([(0, .42, .07), (0, 0, .07)], .02, col=c, k=6); [g.box(-.12, .14, z, z + .015, .25, .256, PAINT, DARK, 'b') for z in (.82, .86, .9)]
    return g
def x_raybox(v): g = Geo('x_raybox', 1., 1.); g.box(-.5, .5, 0, 1, -1, 0, WALL, skip=''); return g

FIRST = dict(b_mod_win=6, b_mod_loggia=3, b_pan_win=7, b_pan_loggia=7, m_l19_win=8, m_con_win=7, m_con_loggia=5, x_shop=10, x_ground_win=6, x_door=8)
MORE = dict(x_billboard=2, b_mod_ribbon=3, b_pan_stair=2, x_gate=4, x_shop_shut=3, x_shop_empty=2, x_pier=1, x_blind=1, x_quoin=2, x_balc_plain=3, x_balc_solid=3, x_balc_iron=2, x_canopy=4, x_sign=8, x_ac=3, x_dish=1, x_downpipe=2, x_cables=3, x_laundry=6,
            x_cornice_rich=2, x_cornice_plain=3, x_parapet=2, x_eaves=4, x_dormer=1, x_chimney=4, x_vent=1, x_hut=1, x_aerial=4, x_skylight=1, x_fence=7, x_shed=3, x_raybox=1, x_foot=3, x_gas=2,
            b_ecl_win=6, b_neo_win=5, b_neo_arch=1, m_lib_win=5, m_lib_balc=3, m_rin_win=4, b_out_win=4, x_new_win=2, x_new_balc=2, x_glass=2, x_tow_balc=1, x_public=1, m_ind_win=2, m_ind_gate=3)
DEEPEST = .235          # nothing but a loggia may reach further back: the plain wall box of the light rays and of the distance starts 0.25 m behind the front
SHALLOW = ('b_mod_win b_mod_ribbon b_pan_win b_pan_stair b_neo_win b_neo_arch b_ecl_win b_out_win m_lib_win m_lib_balc m_l19_win m_con_win m_rin_win m_ind_win m_ind_gate x_glass x_tow_balc x_new_win x_new_balc x_public '
           'x_shop x_shop_shut x_shop_empty x_ground_win x_door x_gate x_garage').split()
def make(name, v):
    g = globals()[name](v)
    if name in SHALLOW:
        lo = min(p[2] for p in g.V)
        if lo < -DEEPEST:                                           # squeeze what lies behind 10 cm, evenly
            k = (DEEPEST - .1) / (-lo - .1); g.V = [(u, z, n if n > -.1 else -.1 + (n + .1) * k) for u, z, n in g.V]
    return g
