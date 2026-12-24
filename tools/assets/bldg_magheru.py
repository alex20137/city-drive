"""Fronts at the start of Bulevardul Magheru: nos. 41 and 43 (one OSM outline, way 162570022, split here), 35, 33, 28-30 and the Red Cross corner building.
Run:   Blender -b -P tools/assets/bldg_magheru.py -- [41] [43] [35] [33] [28] [redcross] [check] [json]
Units are metres, origin = centre of the footprint's bounding box. Photos were only measured, no photo pixels are used.
Facade frames: u along the wall (left to right from the street), z up, n outwards. Comments give the photo each number was read from (px = pixels of the 1920 px wide file)."""
import sys, os, math, json
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bldg_kit as K
from bldg_kit import Op, Frame, A, rect, circle, box, lathe, extrude, tube, moved, merge, profile, smooth, TAU
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); OUT = os.path.join(ROOT, 'import', 'buildings'); CITY = K.City()
FILES = {'41': 'magheru_41', '43': 'magheru_43', '35': 'magheru_35', '33': 'magheru_33', '28': 'magheru_28_30', 'redcross': 'magheru_redcross'}

# ------------------------------------------------------------------ shared helpers
def world(f, u, z=0., n=0.): return f.world(A([u, z, n]))
def seg(f, a, b, name):
    """Frame between two points (u, n) of frame f."""
    p, q = f.world(A([a[0], 0, a[1]]))[:2], f.world(A([b[0], 0, b[1]]))[:2]; return Frame(p, q - p, np.hypot(*(q - p)), name)
def mitre(fr, loop=False):
    for f, g in zip(fr, fr[1:] + (fr[:1] if loop else [])): f.m1 = g.m0 = K._bend(f.d_end, g.d)
    return fr
def block(f, u0, u1, nf, nb, name):
    """Four frames round a box standing in the frame f: front, right, back, left."""
    P = [(u0, nf), (u1, nf), (u1, nb), (u0, nb)]; return mitre([seg(f, P[i], P[(i + 1) % 4], name + 'frbl'[i]) for i in range(4)], True)
def corners(fr): return A([f.o for f in fr])
def wrapc(G, fr, z, prof, mat='Trim', first='cut', drip=.35, closed=False):
    """Moulding round several facades that stops flat at a party line instead of turning back."""
    for i, f in enumerate(fr): a, b = fr[i - 1] if i else None, fr[i + 1] if i < len(fr) - 1 else None; G.use(f).run(0, f.L, z, prof, mat, ends=(K._bend(a.d_end, f.d) if a else first, K._bend(f.d_end, b.d) if b else 'cut'), drip=drip)
def flat_roof(G, poly, z, top=None, th=.22, mat='RoofFelt', inner='WallRear', cap='Zinc'):
    """Flat roof at z inside a parapet that rises to top."""
    P = A(poly); k = len(P); t = K.tess(P); a = P[t]; s = (a[:, 1, 0] - a[:, 0, 0]) * (a[:, 2, 1] - a[:, 0, 1]) - (a[:, 1, 1] - a[:, 0, 1]) * (a[:, 2, 0] - a[:, 0, 0]); t = np.where((s > 0)[:, None], t, t[:, ::-1]); G.use(K.WORLD()); G.xyz(np.c_[P, np.full(k, z)], [t], mat)
    if top:
        Q = K.inset(P, th); O = K.inset(P, -.05); i = np.arange(k); j = (i + 1) % k; ring = lambda X, Y: [np.c_[i, j, j + k, i + k]]
        G.xyz(np.r_[np.c_[Q, np.full(k, z)], np.c_[Q, np.full(k, top)]], [np.c_[j, i, i + k, j + k]], inner); G.xyz(np.r_[np.c_[O, np.full(k, top + .05)], np.c_[K.inset(P, th + .04), np.full(k, top + .06)]], ring(0, 0), cap)
        G.xyz(np.r_[np.c_[O, np.full(k, top - .02)], np.c_[O, np.full(k, top + .05)]], ring(0, 0), cap); Q2 = K.inset(P, th + .04); G.xyz(np.r_[np.c_[Q2, np.full(k, top + .06)], np.c_[Q2, np.full(k, top - .02)]], ring(0, 0), cap)
def party(B, f, z=3.):
    w = B.origin + f.o + f.d * f.L / 2 + f.nrm * .7
    return any(K.inside([w], b['p'])[0] for b in CITY.near(w, 60) if b['id'] not in B.ids)
def rear(G, B, f, h, z0=0., mat='WallRear', pitch=3.0, first=1.0, blank=None, w=1.25, wh=1.45, step=3.3):
    """Side no photo shows: plain render, a regular grid of windows unless it is a party wall."""
    G.use(f); blank = party(B, f) if blank is None else blank; ops = []
    if not blank and f.L > 2.4:
        k = max(1, int(f.L / step)); ops = [Op(f.L * (i + .5) / k, z, w, wh, reveal=.18) for z in np.arange(z0 + first, h - wh - .7, pitch) for i in range(k)]
    G.wall((0, z0, f.L, h), ops, mat)
    for o in ops: G.window(o, 'PVC', leaves=2, bars=(1, 1), curtain=['sheer', 'none', 'sides', 'blind'][G.rng.integers(4)], depth=.7, dirty=.15); G.bar(o.u - w / 2 - .04, o.z - .03, o.u + w / 2 + .04, o.z, -.1, .05, 'Zinc', 0)
def pickets(h=.9, gap=.11, w=.014, rails=None): return dict(module=gap, strokes=[([(gap / 2, .04), (gap / 2, h)], w)], rails=rails or (.04, h - .11, h))
def shutter(G, o, share, mat, n=-.13, pitch=.055):
    """Lowered slatted outside blind covering the top part of an opening."""
    z1 = o.z + o.h; z0 = z1 - o.h * share; k = max(2, int((z1 - z0) / pitch)); p = np.concatenate([[(0., i * pitch), (.014, i * pitch + .012), (.010, (i + .92) * pitch)] for i in range(k)]); p[:, 1] *= (z1 - z0) / (k * pitch)
    G.run(o.u - o.w / 2 + .03, o.u + o.w / 2 - .03, z0, p, mat, n=n, ends=('open', 'open'), drip=0); G.bar(o.u - o.w / 2 + .03, z0 - .03, o.u + o.w / 2 - .03, z0 + .01, n - .01, n + .02, mat, .002)
def ac(G, u, z, n=0., w=.80, pipe=True, side=1):
    G.ac_unit(u, z, n, w=w)
    if pipe: r = G.rng; t = np.linspace(0, 1, 9); h = r.uniform(.6, 1.1); G.tube(np.c_[u + side * (.42 + .22 * np.sin(t * 2.4)), z + .15 + h * t, n + .03 + .02 * np.sin(t * 3)], .018, 'PipeWhite' if r.random() < .5 else 'Cable', 6)
def band_blank(G, u0, u1, z0, z1, n, d, mat, edge=None): G.bar(u0, z0, u1, z1, n, n + d, edge or mat, .006); G.bar(u0 + .05, z0 + .05, u1 - .05, z1 - .05, n + d - .02, n + d + .008, mat, .003)
def shop(G, u0, u1, z0, z1, bays=2, door=None, n=-.18, riser=.45, transom=None, mat='ShopFrame', lit=False, depth=3., riser_mat=None):
    o = Op((u0 + u1) / 2, z0, u1 - u0, z1 - z0, reveal=.30); return o, lambda: G.shopfront(o, bays, door=door, riser=riser, transom=transom, mat=mat, lit=lit, depth=depth, riser_mat=riser_mat)
_BL = lathe([(0, -1), (.75, -.65), (1, 0), (.75, .65), (0, 1)], 7)
def leaves(G, u0, z0, u1, z1, n, s=.16, mat='Trim', dens=1.):
    """Dense carved foliage filling a panel: overlapping pointed leaves with a midrib, fruit in between."""
    r = G.rng; k = int((u1 - u0) * (z1 - z0) / (s * s) * 1.5 * dens); L = K.loft(np.stack([np.stack([w * np.linspace(-1, 1, 5), np.full(5, y), .35 * (1 - np.abs(np.linspace(-1, 1, 5))) * w + .25 * math.sin(math.pi * (y + 1) / 2)], -1) for y, w in ((-1, .06), (-.5, .30), (0, .36), (.5, .24), (1, .02))]), closed=False, caps=False)
    for _ in range(k): c = (r.uniform(u0 + s * .5, u1 - s * .5), r.uniform(z0 + s * .5, z1 - s * .5)); G.put(L, mat, (c[0], c[1], n + r.uniform(0, .05)), ('n', r.uniform(0, 360)), (s * .8, s * .8, s * .55))
    G.put(_BL, mat, [(r.uniform(u0 + s, u1 - s), r.uniform(z0 + s * .6, z1 - s * .6), n + .03) for _ in range(k // 3)], None, s * .2)
def swag(G, u0, u1, z, sag, r, n, mat='Trim'):
    """Plaster swag of leaves and fruit with hanging ends."""
    t = np.linspace(0, 1, max(9, int((u1 - u0) / r * 1.3))); rn = G.rng; P = np.c_[u0 + (u1 - u0) * t, z - sag * np.sin(math.pi * t)]
    G.add(*tube(np.c_[P, np.full(len(P), n + r * .3)], r * (.45 + .35 * np.sin(math.pi * t)), 6), mat)
    for (x, y), q in zip(P, t): [G.put(_BL, mat, (x + rn.normal(0, r * .35), y + rn.normal(0, r * .4), n + r * .75), ('n', rn.uniform(0, 180)), (r * .34, r * .62, r * .40)) for _ in range(3)]
    for sd, x in ((-1, u0), (1, u1)): [G.put(_BL, mat, (x + rn.normal(0, r * .25), z - r * .55 * i, n + r * .4), ('n', rn.uniform(-40, 40)), (r * .4 * (1 - i * .08), r * .6, r * .4)) for i in range(int(sag * 1.3 / (r * .55)))]
def diamonds(G, f, z0, z1, nz, u0, u1, mats, w=.50, h=.40, skip=(), seed=1):
    """Large diamond slates laid one by one on a slope n = nz(z); mats = weighted list. skip = [(u0, u1, z)] gaps."""
    G.use(f); r = np.random.default_rng(seed); row = h / 2; k = int((z1 - z0) / row); T = {}
    for i in range(-1, k + 1):
        z = z0 + i * row
        for j in range(int((u1 - u0) / w) + 2):
            u = u0 + (j + .5 * (i % 2)) * w; P = [(u, z), (u + w / 2, z + row), (u, z + 2 * row), (u - w / 2, z + row)]
            if any(a - w * .3 < u < b + w * .3 and z + row < zz for a, b, zz in skip): continue
            P = A([(min(max(a, u0), u1), min(max(b, z0), z1)) for a, b in P]); d = .012 + .004 * r.random(); lift = A([.022, .012, .004, .012]) + d
            V = np.c_[P, [nz(q[1]) for q in P] + lift]; m = mats[r.integers(len(mats))]; T.setdefault(m, []).append(V)
    for m, q in T.items(): V = np.concatenate(q); G.add(V, [np.arange(len(V)).reshape(-1, 4)], m)
def common(wall):
    K.default_materials(); m = K.material; m('RoofFelt', 'concrete', (.36, .355, .35)); m('PipeWhite', color=(.80, .79, .75), rough=.5); m('Stucco', 'render_coarse', wall)
    m('Iron', color=(.075, .068, .065), rough=.5, metal=.2); m('FrameBrown', 'wood_paint', (.24, .15, .12), res=512); m('FrameWhite', color=(.86, .86, .84), rough=.4); m('FrameDark', color=(.075, .07, .068), rough=.42); m('SlatBrown', color=(.25, .17, .14), rough=.55); m('SlatRed', color=(.40, .21, .17), rough=.55); m('SlatGrey', color=(.52, .50, .46), rough=.5)
def finish_up(G, key): p = os.path.join(OUT, FILES[key] + '.glb'); G.export(p); return p

# ================================================================== no. 35: apartment block, photo magheru_north/13 (frontal), square_views/02
def no35():
    K.clear(); common((.64, .63, .61)); F, m = K.finish, K.material
    F('Wall', 'render_smooth', (.68, .65, .605), soot=.26, streaks=.75, plinth=0, patches=.35, crack=.35, seed=35, atlas=(4096, 4096)); F('Stone', 'limestone', (.63, .585, .53), soot=.55, streaks=.8, plinth=.8, damp=.35, seed=36, atlas=(4096, 2048)); F('Trim', 'limestone', (.76, .69, .58), soot=.45, streaks=.6, plinth=0, seed=37, atlas=2048); F('WallRear', 'render_smooth', (.64, .63, .60), soot=.4, streaks=.8, plinth=.8, patches=.8, seed=38, normal=False, atlas=(4096, 2048))
    m('SignRed', color=(.62, .03, .06), rough=.35); m('SignCream', color=(.86, .82, .76), rough=.4); m('Canopy', 'metal_grey', (.70, .69, .67)); m('CanopyDark', color=(.13, .12, .12), rough=.7); m('LoggiaWall', 'render_smooth', (.66, .60, .46)); m('Lattice', color=(.63, .62, .58), rough=.6); m('PipeYellow', color=(.72, .55, .13), rough=.5); m('DoorBrown', color=(.13, .075, .06), rough=.4, metal=.2)
    p = CITY.b[162570236]['p']; B = K.Building([162570236], [p[i] for i in (7, 6, 5, 4, 2, 0)] if K.area2(p) < 0 else [p[i] for i in (7, 1, 2, 3, 5, 0)], 26.5, CITY); print('35', [round(f.L, 2) for f in B.F]); i0 = int(np.argmax([f.L for f in B.F])); S, N = B.F[i0], B.F[(i0 + 1) % 6]; G = K.Geo('magheru_35', B, seed=35)
    U = lambda x: (x - 253) / 1350 * S.L; Z = lambda y: (1446 - y) / 44.; P0 = 2.67; z0 = 6.98; FC = [U(x) for x in (663.7, 804, 943.5, 1082.5, 1221)]; LC = [U(504.5), U(1377.5)]; SC = [U(358), U(1524)]
    # state of every tall window from the top row down: (frame, share of the blind that is down, blind colour)
    b_, w_ = 'FrameBrown', 'FrameWhite'; T = [[(b_, 0), (b_, .13), (b_, 1, 'SlatBrown'), (w_, .10), (w_, .62, 'SlatRed'), (b_, 0)], [(b_, 0), (b_, .33), (b_, 1, 'SlatBrown'), (w_, .12), (w_, .32, 'SlatRed'), (w_, 0)], [(b_, 0), (b_, .2), (b_, .55, 'SlatBrown'), (w_, .1), (w_, .08), (w_, 0)], [(b_, 0), (b_, .13), (w_, .2), (w_, .12), (b_, .12), (w_, 0)], [(b_, 0), (b_, .2), (w_, .2), (b_, 1, 'SlatBrown'), (b_, .15), (b_, 0)]]
    glazed = {(0, 2): b_, (0, 5): b_, (1, 4): b_, (1, 5): b_}
    for f, front in ((S, True), (N, False)):
        G.use(f); L = f.L; q = 1. if front else L / S.L; fc = [u * q for u in FC]; lc = [u * q for u in LC]; sc = [u * q for u in SC]; ops = []; todo = []
        for r in range(6):
            z = z0 + P0 * (5 - r)
            for j, u in enumerate(fc): o = Op(u, z, 1.50, 2.20, reveal=.20); ops.append(o); todo.append(('F', o, T[j][r] if front else T[(j * 2 + r) % 5][(r + j) % 6], r, j))
            for j, u in enumerate(lc): g = glazed.get((j, r)) if front else (b_ if (r + j) % 3 == 0 else None); o = Op(u, z, 2.30, 2.20, reveal=.20 if g else 1.35); ops.append(o); todo.append(('L', o, g, r, j))
            for j, u in enumerate(sc): o = Op(u, z + .92, 1.10, 1.28, reveal=.18); ops.append(o); todo.append(('S', o, None, r, j))
        G.wall((0, 6.95, L, 23.35), ops, 'Wall')
        for kind, o, st, r, j in todo:
            a = o.w / 2; b = o.z + o.h
            if kind == 'F':
                G.window(o, st[0], leaves=3 if st[0] == w_ and (r + j) % 3 == 0 else 2, bars=(1, 1), panel=0, dirty=.05, curtain='none' if st[1] == 1 else 'auto', depth=.9); G.sweep(o.head_path, [(0, -.05), (0, .012), (.055, .012), (.055, -.01)], 'Trim')
                if st[1]: shutter(G, o, st[1], st[2] if len(st) > 2 else 'SlatBrown', -.105)
                G.railing([(o.u - a + .02, -.045), (o.u + a - .02, -.045)], o.z, .80, pickets(.80, rails=(.05, .69, .79)), posts=None)
                if st[0] == w_ and (r * 3 + j) % 4 < 2: G.bar(o.u - a + .03, o.z + .05, o.u + a - .03, o.z + .72, -.085, -.075, 'Lattice', 0)
                G.run(o.u - a - .05, o.u + a + .05, o.z - .05, [(0, 0), (.05, .005), (.05, .04), (-.12, .055)], 'Trim', drip=1.1); f.drip(o.u - a, o.u + a, o.z - .05, .55, 1.1)
            elif kind == 'S':
                G.window(o, b_, leaves=2, bars=(1, 1), curtain='sides', depth=.8, dirty=.2); G.sweep(o.poly, [(0, -.05), (0, .012), (.045, .012), (.045, -.01)], 'Trim', closed=True); G.run(o.u - a - .04, o.u + a + .04, o.z - .045, [(0, 0), (.05, .005), (.05, .035), (-.1, .05)], 'Trim', drip=.9); s = [[1, .15, 0, .62, 0, 0], [.82, 1, 1, 0, 0, 0]][j][r] if front else [0, 1, .4][(r + j) % 3]
                if s: shutter(G, o, s, 'SlatBrown', -.09)
            else:
                if st: G.window(o, st, leaves=3, bars=(1, 1), curtain='auto', depth=.9, dirty=.1)
                else:
                    with G.at(0, 0, -1.35):
                        d = Op(o.u - .12 * (1 if j else -1), o.z + .02, 1.75, 2.0, reveal=.12); G.wall((o.u - a, o.z, o.u + a, b), [d], 'LoggiaWall', back=-.1); G.window(d, [b_, w_][(r + j) % 2], leaves=3, bars=(1, 1), curtain='auto', depth=.8, dirty=.15)
                    G.lamp = None; G.put(box(.10, .10, .10, .02), 'Lamp', (o.u, b - .05, -.7))
                    if r in (3, 1): G.bar(o.u - .5, o.z + .1, o.u + .1, o.z + .75, -1.1, -.6, 'SlatGrey', .02)       # things kept on the balcony
                G.bar(o.u - a - .06, o.z - .33, o.u + a + .06, o.z + .02, -.06, .14, 'Trim' if 0 else 'Wall', .012); G.run(o.u - a - .06, o.u + a + .06, o.z - .02, [(0, 0), (.03, 0), (.03, .05), (0, .055)], 'Trim', n=.14, drip=.9); f.drip(o.u - a, o.u + a, o.z - .33, .5, 1.2)
                k = (r + 2 * j) % 4; G.railing([(o.u - a, .04), (o.u + a, .04)], o.z + .03, .90, pickets(.90, .09 if k == 1 else .12, rails=(.05, .80, .89)), posts=1.15, post=.035)
                if front and j == 1 and r in (0, 2): G.bar(o.u - a + .02, o.z + .1, o.u + a - .02, o.z + .82, .015, .022, 'FrameDark', 0)       # sheet tied behind the railing
        # string course, cornice, stone base
        G.run(0, L, 6.72, [(0, 0), (.05, .0), (.07, .05), (.07, .09), (.13, .12), (.13, .20), (.04, .24), (0, .25)], 'Stone', ends=('return', 'corner') if front else ('corner', 'return'), drip=1.)
        G.run(0, L, 23.30, [(0, 0), (.04, 0), (.05, .04), (.16, .05), (.16, .30), (.26, .34), (.26, .36), (.30, .37), (.30, .60), (.32, .62), (.32, .67), (-.1, .72)], 'Trim', ends=('return', 'corner') if front else ('corner', 'return'), drip=.5)
        mz = [Op(u, 5.07, w, 1.28, reveal=.16) for u, w in [(sc[0], 1.10), (lc[0], 2.25)] + [(u, 1.5) for u in fc] + [(lc[1], 2.25), (sc[1], 1.12)]]; shops = []; lit = []
        if front:      # openings of the ground floor, left to right in the photo: exchange kiosk, phone shop, entrance, bank
            for x0, x1, zt, bays, door, ris in ((445, 560, 2.72, 2, None, .55), (622, 710, 2.72, 3, 1, .02), (747, 858, 2.72, 2, None, .55), (1037, 1143, 2.92, 2, None, .74), (1188, 1298, 2.92, 2, None, .74), (1331, 1444, 2.92, 3, 1, .02)): o, fn = shop(G, U(x0), U(x1), .0, zt, bays, door, riser=ris, transom=2.15 if door is not None else None); shops.append(o); lit.append(fn)
            e = Op((U(895) + U(1004)) / 2, .02, U(1004) - U(895), 3.55, reveal=.35); shops.append(e); ex = Op(1.35, .02, 2.3, 2.25, reveal=.25); shops.append(ex)
        else:
            for k in range(6): o, fn = shop(G, 1.6 + 4.4 * k, 4.4 + 4.4 * k, .0, 2.92, 2, 0 if k % 3 == 2 else None, riser=.02 if k % 3 == 2 else .74, transom=2.15 if k % 3 == 2 else None); shops.append(o); lit.append(fn)
        G.wall((0, 0, L, 6.74), mz + shops, 'Stone', raised=K.blocks(0, L, .30, 6.70, .46, 1.05, .010, .006))
        for fn in lit: fn()
        for i, o in enumerate(mz):
            G.window(o, 'FrameDark' if i % 3 else b_, leaves=3 if o.w > 2 else 2, bars=(1, 1), curtain=['blind', 'sheer', 'none'][i % 3], depth=.9, dirty=.25); G.run(o.u - o.w / 2, o.u + o.w / 2, o.z - .04, [(0, 0), (.04, 0), (.04, .035), (-.08, .05)], 'Stone', drip=1.2)
            if i in (2, 5): shutter(G, o, 1. if i == 5 else .55, 'SlatGrey' if i == 2 else 'SlatBrown', -.08)
        c0, c1 = (U(365), U(1535)) if front else (1.2, L - 1.); G.run(c0, c1, 3.93, [(0, 0), (1.22, .02), (1.30, .04), (1.30, .30), (1.26, .33), (0, .42)], 'Canopy', drip=0); G.bar(c0 - .02, 4.33, c1 + .02, 4.52, -.02, .05, 'CanopyDark', .004); f.drip(0, L, 4.40, 1.0, .9)
        if front:
            band_blank(G, U(440), U(845), 2.76, 3.50, .02, .16, 'SignRed'); band_blank(G, U(845), U(864), 2.76, 3.50, .02, .15, 'SignCream'); band_blank(G, U(1007), L + .16, 2.96, 3.50, .02, .16, 'SignCream', 'SignRed')
            # entrance: brown metal doors with glass and a big light above
            G.door(e, 'DoorBrown', leaves=2, panels=(.32, .68), glazed=1, transom=2.45, frame=.08, knob='Steel', step=.10, step_mat='Stone'); [G.bar(e.u + x - .02, 2.5, e.u + x + .02, 3.5, -.30, -.22, 'DoorBrown', .003) for x in (-.8, 0, .8)]
            # exchange kiosk with its short awning
            G.window(ex, w_, leaves=2, bars=(1, 1), panel=.7, curtain='none', depth=1.6); G.bar(-.1, 2.35, 2.78, 2.75, .02, .20, 'SignRed', .01); G.awning(-.15, 2.82, 3.05, .30, .75, .26, 'FrameWhite', n=.02); G.bar(0.02, 2.80, 2.75, 3.02, .80, .82, 'SignRed', .003)
            G.tube([(U(415), .1, .06), (U(415), 3.72, .06), (U(860), 3.72, .06)], .022, 'PipeYellow', 8); G.cable([(U(890), 3.6, .05), (U(1000), 3.72, .05), (U(1300), 3.7, .05), (U(1520), 3.65, .05)], .012); G.cable([(U(1505), 3.7, .05), (U(1508), 3.6, .06), (U(1600), 3.62, .05)], .014)
            G.bar(U(1480), 1.55, U(1524), 2.55, .0, .03, 'SlatGrey', .004); G.vent(U(304), 3.85, .22, .22, 'Dark'); [G.bar(U(x) - .10, .02, U(x) + .10, 2.35, .0, .12, m_, .01) for x, m_ in ((1318, 'SignCream'), (1311, 'SignRed'), (1454, 'SignCream'), (1462, 'SignRed'))]
            G.put(box(.16, .36, .14, .02), 'ACWhite', [(U(1015), 2.55, .09), (U(870), 2.35, .06)]); [G.put(box(.022, .022, .01, 0), 'Dark', [(U(1050) + .10 * i, .20 + .09 * k, -.115) for i in range(16) for k in range(4)])]
            for x, y in ((587, 385), (363, 772), (435, 775), (787, 552), (785, 670), (756, 745), (1022, 371), (1096, 535), (1099, 665), (1240, 773), (431, 1102), (650, 1140), (751, 1138), (792, 892), (459, 1249), (606, 1249), (792, 1250), (407, 1199), (1231, 896), (1358, 898), (1215, 1019), (1139, 1138), (1283, 1124), (1318, 1124), (1092, 1247), (1227, 1247), (1490, 1246)): o_ = min(FC + LC, key=lambda c: abs(c - U(x))); inwin = abs(o_ - U(x)) < .8 and y < 1140; ac(G, U(x), Z(y) - .02, .02 if not inwin else .06, .92 if y > 1200 else .78, pipe=not inwin and y < 1200, side=-1 if x % 2 else 1)
            # repairs in a darker mortar, as in the photo: along the party joint, slanting cracks beside both small windows, holes of old pipes
            g = (.545, .54, .53)
            for y in range(560, 1040, 60): f.mark('patch', .22, Z(y + 60), .34, 1.5, g, .9)
            for cx, cy, sl in ((335, 645, 1), (330, 748, 1), (330, 880, 1), (375, 880, -1), (1505, 865, 1), (1545, 865, -1)): [f.mark('patch', U(cx + sl * 3 * i + 2 * math.sin(i * 2.3)), Z(cy + 3 * i + 10), .22, .24, g, .9) for i in range(16)]
            for x, y, w, h in ((640, 795, 1.2, .3), (1210, 795, 1.5, .3), (1525, 990, .8, .9), (1525, 1100, 1.6, 1.1), (1003, 1080, .25, .9), (1295, 1080, .25, 1.1), (1322, 1080, .25, .9), (1028, 1080, .4, .3), (1130, 1062, .3, .4), (890, 470, .4, .45), (890, 585, .35, .4), (988, 465, .45, .4), (990, 588, .4, .4), (990, 706, .4, .35), (893, 800, .35, .35), (1500, 925, .8, .4)): f.mark('patch', U(x), Z(y) - h / 2, w, h, g, .9)
            for u in np.arange(.6, L, 1.7): f.mark('stain', u, 22.3, 1.3, 1.0, None, .35)
            # graffiti on the band above the canopy: abstract letter-like shapes only
            for u, c in zip(np.linspace(U(565), U(1470), 11), [(.50, .47, .43), (.66, .40, .44), (.66, .42, .46), (.62, .37, .42), (.38, .55, .45), (.66, .42, .46), (.40, .56, .46), (.66, .40, .45), (.64, .40, .44), (.40, .55, .46), (.62, .60, .64)]): f.mark('patch', u, 4.65, 1.5, 1.55, c, .75, on='Stone'); f.mark('scribble', u, 4.70, 1.6, 1.5, (.20, .33, .26), .9, on='Stone')
            for x, w, c in ((330, 2.2, (.20, .42, .47)), (1545, 1.7, (.55, .62, .66)), (300, 1.4, (.45, .55, .30))): f.mark('patch', U(x), 3.95, w, 1.5, c, .6, on='Stone')
            for u, z, w, h, c in ((2.95, 1.2, .5, 2., (.10, .10, .10)), (3.6, .8, .5, 2.4, (.10, .10, .10)), (13.6, 1.0, .6, 1.6, (.12, .1, .1)), (27.2, .9, 1.2, .8, (.45, .12, .10)), (28.3, 1.5, 1.4, .8, (.35, .30, .50)), (28.4, .5, 1.6, .9, (.12, .12, .12)), (28.0, 2.1, .8, .5, (.25, .4, .2))): f.mark('scribble', u, z, w, h, c, .9, on='Stone')
        else: [f.mark('stain', u, 21.5, 1.5, 1.8, None, .4) for u in np.arange(1, L, 3.)]
    for i in range(6):
        f = B.F[i]
        if f not in (S, N): rear(G, B, f, 23.95)
    flat_roof(G, B.p, 23.75, None)
    # set-back attic: tall centre with paired windows, lower wings with terraces. From the street the cornice hides 0.5 to 0.6 m of it, so it is that much taller than it looks in photo 13
    G.use(S); u0, u1 = U(567), U(1315); C = block(S, u0, u1, -.55, -10.5, 'attic'); G.use(C[0]); pr = [Op(U(x) - u0, 23.98, .72, 1.93, reveal=.16) for x in (635, 687, 776, 827, 915, 966, 1055, 1105, 1193, 1244)]; G.wall((0, 23.7, u1 - u0, 26.83), pr, 'Wall')
    for i, o in enumerate(pr): G.window(o, 'FrameDark' if i % 3 else b_, leaves=1, bars=(1, 1), curtain=['sheer', 'none', 'sides'][i % 3], depth=.8)
    G.wrap(C, 26.78, [(0, 0), (.05, 0), (.06, .10), (.12, .12), (.12, .20), (-.1, .24)], 'Trim'); ac(G, U(595) - u0, 24.75, 0, pipe=False); ac(G, U(1023) - u0, 25.15, 0, pipe=False)
    for f in C[1:]: G.use(f).wall((0, 23.7, f.L, 26.83), (), 'WallRear')
    flat_roof(G, corners(C), 26.88)
    for nm, a, b, n1 in (('wl', U(300), u0, -9.), ('wr', u1, U(1573), -9.)):
        W = block(S, a, b, -1.0, n1, nm); G.use(W[0]); wo = [Op((b - a) * t, 23.95, w, 1.15, reveal=.14) for t, w in ((.27, 1.0), (.72, 1.4))]; G.wall((0, 23.7, b - a, 26.04), wo, 'Wall'); [G.window(o, w_, leaves=2, bars=(1, 1), curtain='none', depth=.6) for o in wo]; G.wrap(W, 26.00, [(0, 0), (.08, .02), (.08, .10), (.14, .12), (.14, .20), (-.1, .24)], 'Trim')
        for f in W[1:]: G.use(f).wall((0, 23.7, f.L, 26.04), (), 'WallRear')
        flat_roof(G, corners(W), 26.12); G.use(W[0]); G.railing([(.1, -.12), (b - a - .1, -.12)], 26.17, .85, dict(module=1.2, strokes=[([(0, 0), (0, .85)], .03)], rails=(.30, .55, .85)), 'Steel' if nm == 'wr' else 'Iron', posts=None)
        if nm == 'wr': G.bar(.1, 26.52, b - a - .3, 26.97, -.17, -.15, 'Glass_Dirty', 0); G.railing([(b - a - .1, -.12), (b - a - .1, -4.)], 26.17, .85, dict(module=1.2, strokes=[([(0, 0), (0, .85)], .03)], rails=(.30, .55, .85)), 'Steel', posts=None); G.bar(.4, 26.17, 3.4, 27.32, -3.2, -2.9, 'SlatBrown', .01)
        else: G.bar(1., 26.17, 5.2, 27.72, -4.6, -4.4, 'SlatGrey', .02); G.bar(.8, 27.72, 5.6, 27.82, -4.7, -1.4, 'RoofGrey', .01); G.bar(2.2, 26.2, 4.6, 28.4, -8., -6., 'Wall', .02)
    G.use(S); G.railing([(U(572), -.75), (U(1310), -.75)], 27.00, .85, dict(module=1.55, strokes=[([(0, 0), (0, .85)], .025)], rails=(.42, .85)), 'SlatGrey', posts=None)
    t = np.linspace(0, 1, 13); a = np.c_[U(713) + (U(1165) - U(713)) * t, 27.53 + .32 * (2 * t - 1) ** 2, np.full(13, -1.)]; b = a * [1, 1, 0] + [0, .0, -5.2]; R = K.loft([a, b, b + [0, .10, 0], a + [0, .10, 0], a], closed=False, caps=False); G.add(R[0], R[1], 'SlatBrown'); G.add(R[0], K._flip(R[1]), 'SlatBrown'); [G.bar(u - .04, 26.93, u + .04, 27.58, n - .04, n + .04, 'SlatBrown', .004) for u in np.linspace(U(730), U(1150), 5) for n in (-1.3, -4.8)]
    ax, h0 = U(750), 26.98; G.tube([(ax, h0, -4), (ax, h0 + 4.4, -4)], .03, 'Steel', 6); [G.tube([(ax - w, z, -4), (ax + w, z, -4)], .012, 'Steel', 5) for z, w in ((h0 + 2.6, .45), (h0 + 3.1, .6), (h0 + 3.6, .5), (h0 + 4.3, .8))]; G.bar(U(1284), 26.88, U(1296), 28.08, -2., -1.4, 'Trim', .02)
    G.use(B.F[(i0 - 1) % 6]); G.downpipe(B.F[(i0 - 1) % 6].L - .15, .1, 23.2, .1, .05); return finish_up(G, '35')

# ================================================================== the one mapped outline of nos. 41-43, split at 18.5 m from its south end (photo 14: joint between the old house and the tall block; square view 02 gives 18.0 m)
S41 = A((-40.77, -64.25)); D41 = A((-55.42, -23.19)) - S41; D41 = D41 / np.hypot(*D41); W41 = 18.5; CUT = S41 + D41 * W41; PW = A((-59.55, -51.62))
def outline41(): p = CITY.b[162570022]['p']; g = lambda *q: min(p, key=lambda v: abs(v[0] - q[0]) + abs(v[1] - q[1])); return [tuple(S41), tuple(CUT), tuple(PW)] + [tuple(g(*q)) for q in ((-57.92, -57.29), (-59.66, -58.93), (-58.27, -64.14), (-57.43, -66.78), (-53.75, -66.54), (-52.94, -69.76), (-48.38, -69.26), (-48.30, -66.70))]
def outline43(): p = CITY.b[162570022]['p']; g = lambda *q: tuple(min(p, key=lambda v: abs(v[0] - q[0]) + abs(v[1] - q[1]))); return [tuple(CUT), g(-55.42, -23.19), g(-63.31, -26.45), g(-72.27, -25.99), g(-78.12, -68.15), g(-63.24, -67.98), g(-62.28, -62.83), g(-63.70, -61.11), g(-62.42, -49.89), g(-60.29, -49.28), tuple(PW)]

# ================================================================== no. 41: two-storey house over shops, two three-sided bays, mansard. Photo magheru_north/14 (frontal), square_views/02 (oblique)
def no41():
    K.clear(); common((.66, .61, .54)); F, m = K.finish, K.material
    F('Wall', 'render_smooth', (.735, .685, .60), soot=.5, streaks=1.0, plinth=0, patches=.6, crack=.7, damp=.4, flake=.012, brick=.0, under=(.56, .52, .46), seed=41, atlas=(4096, 4096)); F('Trim', 'limestone', (.72, .67, .59), soot=.55, streaks=1.0, plinth=0, crack=.35, seed=42, atlas=(4096, 4096)); F('Base', 'render_smooth', (.60, .59, .57), soot=.4, streaks=.6, plinth=.9, damp=.6, seed=43, atlas=2048); F('WallRear', 'render_smooth', (.62, .58, .51), flake=.04, soot=.6, streaks=.9, plinth=1.2, patches=1.2, seed=44, normal=False, atlas=2048)
    m('RoofBlue', 'metal_grey', (.60, .63, .655), res=2048, metal=.25, rough=.55); m('Zinc', 'metal_grey', (.58, .60, .62), res=512); m('FrameRed', 'wood_paint', (.27, .11, .10), res=1024); m('FrameTan', 'wood_paint', (.44, .26, .17), res=512); m('SignBlack', color=(.045, .045, .05), rough=.32); m('SignWhite', color=(.85, .84, .81), rough=.4); m('SignOrange', color=(.62, .60, .56), rough=.45); m('NetGreen', color=(.09, .31, .245), rough=.95, alpha=.52, two=True); m('PanelWhite', color=(.80, .79, .76), rough=.5); m('PipeDark', color=(.20, .20, .21), rough=.7); m('BrickCap', 'concrete', (.60, .57, .52))
    B = K.Building([162570022], outline41(), 15.5, CITY); S = B.F[0] if abs(B.F[0].L - W41) < .01 else [f for f in B.F if abs(f.L - W41) < .01][0]; G = K.Geo('magheru_41', B, seed=41); L = W41; U = lambda x: (x - 380) / 62.; Z = lambda y: (1288 - y) / 62.; T = 'Trim'; H = 11.45
    print('41', [round(f.L, 2) for f in B.F]); c0, c1, bw, fw, dp = 2.35, L - 2.35, 2.02, 1.05, .92
    P = [(0, 0), (c0 - bw, 0), (c0 - fw, dp), (c0 + fw, dp), (c0 + bw, 0), (c1 - bw, 0), (c1 - fw, dp), (c1 + fw, dp), (c1 + bw, 0), (L, 0)]; nm = ['sl', 'a1', 'a2', 'a3', 'mid', 'b1', 'b2', 'b3', 'sr']; fr = mitre([seg(S, P[i], P[i + 1], nm[i]) for i in range(9)]); fr[0].m0 = fr[-1].m1 = 0.; E = dict(zip(nm, fr)); base = 4.15
    def frieze(u0, u1, z0=11.02, z1=11.42):      # row of small upright rods with round ends under the cornice
        k = max(2, int((u1 - u0) / .115)); w = (u1 - u0) / k; G.bar(u0, z0 - .06, u1, z0 - .02, -.01, .05, T, .004); G.bar(u0, z1 + .01, u1, z1 + .05, -.01, .05, T, .004); q = A([(u0 + w * (i + .5), 0, 0) for i in range(k)]); G.put(box(.05, z1 - z0 - .10, .05, .014), T, q + [0, (z0 + z1) / 2, .02]); G.put(_BL, T, q + [0, z1 - .06, .035], None, (.036, .036, .03)); G.put(_BL, T, q + [0, z0 + .05, .03], None, (.028, .045, .025)); G.put(_BL, T, q + [0, (z0 + z1) / 2, .05], None, (.018, .03, .012))
    def stepped(o, w=.16):       # flat band round the window with a small raised step in the middle of its head
        a, b = o.w / 2, o.z + o.h; q = min(.30, a * .7); path = [(o.u + a, o.z), (o.u + a, b), (o.u - a, b), (o.u - a, o.z)]; G.sweep(path, [(0, 0), (0, .02), (.02, .035), (w * .75, .035), (w * .8, .05), (w, .05), (w, 0)], T); G.bar(o.u - q, b + w, o.u + q, b + w + .10, -.01, .05, T, .004); G.bar(o.u - q - .03, b + w + .09, o.u + q + .03, b + w + .13, -.01, .075, T, .004); [G.bar(o.u + s * (a + w * .5 + .05) - .10, b + w - .01, o.u + s * (a + w * .5 + .05) + .10, b + w + .03, -.01, .07, T, .004) for s in (-1, 1)]
    def apron(u, w, z0, z1, orn=True):       # framed panel under a first-floor window, with a swag
        G.sweep(rect(u - w / 2, z0, u + w / 2, z1), [(-.05, 0), (-.05, .02), (0, .045), (.05, .045), (.05, 0)], T, closed=True); G.bar(u - w / 2 - .10, z1 - .02, u + w / 2 + .10, z1 + .08, -.01, .10, T, .01)
        for s in (-1, 1): G.bar(u + s * (w / 2 + .10) - .055, z0 - .05, u + s * (w / 2 + .10) + .055, z1, -.01, .07, T, .008)
        if orn: swag(G, u - w * .43, u + w * .43, z1 - .16, .22 if w > .8 else .12, .085, .02)
    def win(o, small=False, tall=False, i=0):
        G.window(o, 'FrameRed', leaves=1 if small else 2, bars=(1, 1) if not (i == 4) else (2, 3), transom=o.h * .70 if not tall else 1.95, top=(2, 1), panel=.62 if tall else 0, frame=.055, leaf=.05, curtain=['sheer', 'sides', 'half', 'sheer', 'none', 'blind'][i % 6], dirty=.12, depth=1.0)
    k = 0
    for n_, f in E.items():
        G.use(f); LL = f.L; mid = n_ == 'mid'; fro = n_ in ('a2', 'b2'); sid = n_ in ('a1', 'a3', 'b1', 'b3'); ops = []; zb = base if not n_ in ('sl', 'sr', 'mid') else 3.84
        if mid: us = [5.80 - P[4][0], 9.30 - P[4][0], 12.85 - P[4][0]]; ops = [Op(us[0], 5.30, 1.0, 1.92, reveal=.20), Op(us[1], 4.32, 1.27, 2.92, reveal=.20), Op(us[2], 5.30, 1.0, 1.92, reveal=.20), Op(us[0], 8.95, 1.0, 1.92, reveal=.20), Op(us[1], 8.0, 1.27, 2.87, reveal=.20), Op(us[2], 8.95, 1.0, 1.92, reveal=.20)]
        elif fro: ops = [Op(LL / 2, 5.30, 1.05, 1.92, reveal=.20), Op(LL / 2, 8.93, 1.05, 1.92, reveal=.20)]
        elif sid: ops = [Op(LL / 2, 5.32, .56, 1.88, reveal=.18), Op(LL / 2, 8.94, .56, 1.90, reveal=.18)]
        G.wall((0, zb, LL, 12.5), ops, 'Wall')
        for i, o in enumerate(ops): win(o, sid, mid and i in (1, 4), k); k += 1; stepped(o, .13 if sid else .16)
        # floor bands: sill course of the first floor, broad moulding between the floors on the bays, sill course of the second
        if n_ not in ('sl', 'sr'):
            for o in ops:
                if o.w < 1.2:
                    up = o.z > 8
                    if up: G.run(o.u - o.w / 2 - .20, o.u + o.w / 2 + .20, o.z - .20, [(0, 0), (.05, .0), (.06, .07), (.13, .10), (.13, .17), (.10, .20), (-.12, .22)], T, drip=1.2); [G.bar(o.u + s * o.w * .42 - .05, o.z - .29, o.u + s * o.w * .42 + .05, o.z - .19, -.01, .08, T, .006) for s in (-1, 1)]
                    else: apron(o.u, min(o.w + .30, LL - .34), 4.38, o.z - .24, True)
            if mid:
                for u in (us[0], us[2]): G.sweep(rect(u - .62, 8.10, u + .62, 8.66), [(0, 0), (.02, .035), (.05, .035), (.05, 0)], T, closed=True); G.run(u - .74, u + .74, 7.74, [(0, 0), (.04, 0), (.05, .06), (.12, .09), (.13, .16), (.17, .19), (.17, .25), (0, .29)], T, drip=1.2)
            elif not mid and fro: G.sweep(rect(LL / 2 - .62, 8.12, LL / 2 + .62, 8.60), [(0, 0), (.02, .03), (.05, .03), (.05, 0)], T, closed=True)
            frieze(*((us[0] + .72, us[1] - .85) if mid else (.03, .32) if n_ in ('a2', 'b2') else (.03, .20)));
            if mid: frieze(us[1] + .85, us[2] - .72); frieze(us[2] + .75, LL - .08)
            else: frieze(LL - (.32 if fro else .20), LL - .03)
    bays = [fr[1:4], fr[5:8]]; lp = lambda z, p, **kw: wrapc(G, fr, z, A(p), T, **kw)
    lp(5.10, [(0, 0), (.05, .02), (.06, .08), (.09, .10), (.09, .15), (0, .17)], drip=1.2)
    for b in bays: G.wrap(b, 7.50, A([(0, 0), (.04, 0), (.05, .08), (.10, .11), (.11, .20), (.17, .24), (.18, .33), (.13, .40), (0, .46)]), T, drip=1.3, closed=False); G.wrap(b, 8.72, A([(0, 0), (.04, .01), (.05, .06), (0, .08)]), T, drip=0, closed=False)
    lp(3.86, [(0, 0), (.10, .0), (.10, .07), (.13, .09), (.13, .17), (.05, .20), (.05, .28), (0, .30)], drip=1.); [G.wrap(b, 3.92, A([(-.35, 0), (.02, .06), (.05, .16), (.12, .20), (.12, .30), (.03, .34), (0, .42)]), T, drip=1., closed=False) for b in bays]
    for a, c in ((0, c0), (1, c1)): G.use(S); Q = [(c - bw - .05, .0), (c - fw, dp - .30), (c + fw, dp - .30), (c + bw + .05, 0)]; G.add([(u, 3.925, n) for u, n in Q], [[[0, 1, 2, 3]]], T)
    # main cornice: rods, egg band, blocks, crown; the middle still wrapped in a torn green net
    q = np.linspace(0, math.pi / 2, 6); lp(H, np.r_[[(0, 0), (.06, 0), (.06, .05)], np.c_[.06 + .10 * (1 - np.cos(q)), .06 + .12 * np.sin(q)], [(.17, .20), (.17, .24)]], drip=0); lp(H + .24, [(.10, 0), (.10, .26)], drip=0); lp(H + .50, np.r_[[(.10, 0), (.40, 0), (.40, .10), (.43, .12)], np.c_[.43 + .10 * np.sin(q), .13 + .14 * (1 - np.cos(q))], [(.55, .30), (.55, .36), (-.1, .42)]], drip=1.3)
    for f in fr:
        G.use(f); k = max(1, round(f.L / .125)); G.put(_BL, T, [(f.L * (i + .5) / k, H + .13, .15) for i in range(k)], None, (.045, .06, .04)); k = max(1, round(f.L / .125)); G.put(box(.07, .10, .06, .008), T, [(f.L * (i + .5) / k, H + .29, .12) for i in range(k)]); k = max(1, round(f.L / (.36 if f.L < 5 else .40)));
        if f.L > .5: G.put(merge(box(.15, .16, .24, .012), moved(box(.18, .035, .27, .004), (0, .07, 0))), T, [(f.L * (i + .5) / k, H + .42, .23) for i in range(k)])
    G.use(E['mid']); M = E['mid'].L; r = G.rng; uu = np.linspace(-.05, M + .05, 90); zz = np.linspace(H - .06, H + .93, 9); N = np.array([[.60 + .03 * math.sin(u * 5.1 + z * 3) + .02 * math.sin(u * 13) + .05 * (z - H) - .12 * smooth(z, H + .15, H - .05) + r.normal(0, .006) for u in uu] for z in zz]); Zz = np.repeat(zz[:, None], 90, 1) + np.r_[[.05 * np.sin(uu * 4.3) + .03 * np.sin(uu * 11)], np.zeros((8, 90))]; V, Fc = K.loft(np.stack([np.repeat(uu[None], 9, 0), Zz, N], -1), closed=False, caps=False); G.add(V, Fc, 'NetGreen'); V, Fc = K.loft(np.stack([[(u, H + .93, .61 - .03 * math.sin(u * 5)) for u in uu], [(u, H + .97, .02) for u in uu]]), closed=False, caps=False); G.add(V, Fc, 'NetGreen')
    # attic wall with gutter, dormers with round pediments
    def dormer(u, z, n, w=.52, h=.92, s=1.):
        o = Op(u, z, w, h, 'arch', reveal=.16); a = w / 2 + .36 * s; zt = z + h - .02; G.wall(np.r_[[(u - a, z - .12), (u + a, z - .12), (u + a, zt)], K.arc_path(u, zt, 2 * a - .35, .30 * s, 16), [(u - a, zt)]], [o], T, n=n, back=n - .25); G.window(Op(u, z, w, h, 'arch', reveal=.16 - n), 'FrameRed', leaves=1, bars=(1, 1), curtain='sheer', frame=.05, depth=.7) if 0 else None
        with G.at(0, 0, n): G.window(o, 'FrameRed', leaves=1, bars=(1, 1), curtain='sheer', frame=.05, depth=.6); G.sweep(o.head_path, [(0, 0), (.0, .03), (.03, .05), (.10, .05), (.12, .08), (.16, .08), (.17, 0)], T)
        ar = K.arc_path(u, zt + .02, 2 * a - .42, .34 * s, 20); path = np.r_[[(u + a + .12, zt - .03), (u + a - .16, zt - .03)], ar, [(u - a + .16, zt - .03), (u - a - .12, zt - .03)]]; G.sweep(path, [(0, n - .02), (0, n + .05), (.05, n + .07), (.06, n + .13), (.12, n + .17), (.15, n + .20), (.19, n + .20), (.20, n - .02)], T); top = np.r_[[(u + a + .1, zt + .12)], ar + [0, .18], [(u - a - .1, zt + .12)]]
        V, Fc = K.loft([np.c_[top, np.full(len(top), n + .12)], np.c_[top, np.full(len(top), n - 1.7)]], closed=False, caps=False); G.add(V, K._flip(Fc), 'RoofBlue'); G.add(V, Fc, 'RoofBlue'); [G.add([(u + sd * a, z - .1, n), (u + sd * a, z - .1, n - 1.5), (u + sd * a, zt + .1, n - 1.5), (u + sd * a, zt + .1, n)], [[[0, 1, 2, 3]] if sd > 0 else [[3, 2, 1, 0]]], T) for sd in (-1, 1)]
    lp2 = lambda z, p, mat=T, fr_=fr, **kw: G.wrap(fr_, z, A(p), mat, closed=False, drip=0, **kw)
    for f in fr: G.use(f).wall((0, 12.3, f.L, 13.05 if f.L > 5 or f.L < .4 else 12.98), [Op(f.L / 2, 12.50, .54, .92, 'arch', reveal=.2)] if f in (E['a2'], E['b2']) else [Op(u, 12.50, .52, .90, 'arch', pts=K.clip(Op(u, 12.50, .52, .90, 'arch').poly, 1, 13.049, -1), reveal=.2) for u in us] if f is E['mid'] else (), 'Wall', n=-.02)
    G.use(E['mid']); [dormer(u, 12.50, .03, .52, .90) for u in us]
    gaps = [0.] + sum([[u - .72, u + .72] for u in us], []) + [M]; [G.gutter(a + .02, b - .02, 13.16, .10, .07) for a, b in zip(gaps[::2], gaps[1::2])]; [G.run(a, b, 12.93, [(-.02, 0), (.05, .01), (.06, .06), (.10, .08), (.10, .13), (-.1, .16)], T, ends=('cut', 'cut'), drip=.5) for a, b in zip(gaps[::2], gaps[1::2])]; [G.downpipe(u, 12.42, 13.05, .10, .045, shoe=False) for u in (us[0] + 1.35, us[1] + 1.45)]
    for b in bays:
        pg = A([(-.02, 0), (.05, .01), (.06, .06), (.10, .08), (.10, .13), (-.1, .16)]); q0, q1 = b[1].L / 2 - .74, b[1].L / 2 + .74; [G.use(b[i]).run(0, b[i].L, 12.86, pg, T, ends=('corner', 'corner'), drip=.5) for i in (0, 2)]; G.use(b[1]); G.run(0, q0, 12.86, pg, T, ends=('corner', 'cut'), drip=.5); G.run(q1, b[1].L, 12.86, pg, T, ends=('cut', 'corner'), drip=.5); dormer(b[1].L / 2, 12.50, .06, .54, .92, 1.05); [G.use(b[i]).gutter(0, b[i].L, 13.08, .10, .07) for i in (0, 2)]; G.use(b[1]).gutter(0, q0, 13.08, .10, .07); G.gutter(q1, b[1].L, 13.08, .10, .07)
    # roofs: middle mansard, cut-off spires on the bays with a flared crown and a flat pyramid on top
    pl = lambda pts, mat='RoofBlue', seam=.85: G.use(K.WORLD()).roof_plane([tuple(S.world(A(p))) for p in pts], mat, seam=seam, seam_h=.025, cross=1.6)
    G.use(S); pl([(0, 13.10, .02), (L, 13.10, .02), (L, 13.92, -.75), (0, 13.92, -.75)]); G.use(S).run(0, L, 13.88, [(0, 0), (.06, .0), (.06, .10), (-.15, .14)], 'Zinc', n=-.75, drip=0); pl([(0, 14.0, -.85), (L, 14.0, -.85), (L, 14.25, -5.), (0, 14.25, -5.)])
    G.use(S); G.add([(0, 12.3, -5), (L, 12.3, -5), (L, 14.25, -5), (0, 14.25, -5)], [[[3, 2, 1, 0]]], 'WallRear'); [G.add([(u, 12.3, 0), (u, 13.1, 0), (u, 13.92, -.75), (u, 14.25, -5), (u, 12.3, -5)], [[[0, 1, 2]], [[0, 2, 3]], [[0, 3, 4]]] if u else [[[2, 1, 0]], [[3, 2, 0]], [[4, 3, 0]]], 'WallRear') for u in (0, L)]
    for c in (c0, c1):
        base8 = A([(c - bw, -.05), (c - fw, dp), (c + fw, dp), (c + bw, -.05), (c + bw, -1.9), (c + fw, -2.8), (c - fw, -2.8), (c - bw, -1.9)]); ce = A([c, -.95]); ring = lambda s, z: A([(*(ce + (p - ce) * s), z) for p in base8])[:, [0, 2, 1]]; R = [ring(1.02, 13.04), ring(.90, 13.45), ring(.75, 14.15), ring(.62, 15.00), ring(.655, 15.12), ring(.69, 15.18)]; G.use(S)
        for lo, hi in zip(R, R[1:]):
            for i in range(8): j = (i + 1) % 8; G.add([lo[i], hi[i], hi[j], lo[j]], [[[0, 1, 2, 3]]], 'RoofBlue'); G.add([lo[i], hi[i], hi[j], lo[j]], [[[3, 2, 1, 0]]], 'RoofBlue')
        t = ring(.69, 15.21); tip = A([(c, 15.46, -.95)]); G.add(np.r_[t, tip], [np.array([(8, i, (i + 1) % 8) for i in range(8)])], 'RoofBlue'); G.add(np.r_[t, tip], [np.array([(i, 8, (i + 1) % 8) for i in range(8)])], 'RoofBlue'); [G.add(*tube([R[k_][i] for k_ in range(6)], .022, 6), 'RoofBlue') for i in range(8)]; G.add(*tube(R[5] + [0, .02, 0], .028, 6, closed=True), 'Zinc')
        for z, s in ((13.80, .825), (14.55, .689)): G.add(*tube(ring(s, z), .010, 5, closed=True), 'RoofBlue')
        for i in range(8):
            p0, p1 = [(R[k_][i] + R[k_][(i + 1) % 8]) / 2 for k_ in (0, 3)], None; G.add(*tube([(R[k_][i] + R[k_][(i + 1) % 8]) / 2 for k_ in range(4)], .010, 5), 'RoofBlue')
    for x, zt, mt in ((683, 14.85, 'BrickCap'), (880, 14.65, 'BrickCap'), (1078, 14.95, 'Brick'), (1268, 14.6, 'BrickCap')): u = U(x); w = S.world(A([u, 0, -1.9])); G.use(K.WORLD()).chimney(w[0], w[1], 13.9, zt + 1.05, .50, .38, mt, pots=0, turn=math.degrees(math.atan2(S.d[1], S.d[0])))
    # ground floor: shop fronts, sign bands (left blank), openings from photo 14
    G.use(S); it = []; fn = []
    for x0, x1, zb, zt, bays_, door, ris, mat_ in ((425, 499, .05, 2.88, 1, 0, .02, 'ShopFrame'), (552, 880, .55, 2.88, 3, None, .02, 'FrameWhite'), (884, 1121, .62, 2.92, 2, None, .02, 'FrameWhite'), (1127, 1241, .62, 2.92, 2, None, .02, 'FrameWhite'), (1282, 1363, .05, 2.92, 1, 0, .02, 'ShopFrame')): o, g = shop(G, U(x0), U(x1), zb, zt, bays_, door, riser=ris, transom=2.1 if door is not None else None, mat=mat_, lit=x0 in (425, 884)); it.append(o); fn.append(g)
    ho = Op(U(1452), .05, 1.42, 2.62, 'segment', .22, reveal=.55); G.wall((0, 0, L, 3.90), it + [ho], 'Base'); [g() for g in fn]; G.door(ho, 'ShopFrame', leaves=2, panels=(.25, .75), glazed=1, transom=2.05, frame=.07, step_mat='Base')
    band_blank(G, U(392) - .1, U(880), 2.92, 3.86, .02, .26, 'SignBlack'); band_blank(G, U(880), U(1395), 2.90, 3.84, .02, .20, 'SignWhite'); band_blank(G, U(1396), U(1512), 2.90, 3.86, .02, .22, 'SignWhite'); G.bar(U(404), 3.10, U(433), 3.60, .28, .305, 'SignOrange', .004); [G.bar(U(a), 3.02, U(b), 3.60, .22, .27, 'PanelWhite', .006) for a, b in ((932, 1120), (1163, 1342))]
    G.bar(U(518), 2.05, U(533), 2.62, 0, .30, 'SignOrange', .01); [G.bar(U(a), z, U(b), z + .10, 0, .15, 'FrameWhite', .02) for a, b, z in ((915, 975, 2.70), (1005, 1065, 2.70), (1155, 1225, 2.70))]; [G.bar(U(a), .0, U(b), .52, 0, .02, 'PanelWhite', .003) for a, b in ()]
    # balconies in the middle
    um = U(959.5); z = 7.98
    for zz, hh in ((7.97, .24), (4.36, .22)): G.run(um - 1.38, um + 1.38, zz - hh, A([(0, 0), (.0, 0), (.02, .06), (.06, .08), (.07, hh)]), T, n=.88, back=0, drip=1.4); G.sheet(um - 1.38, um + 1.38, zz, .90, T, True); G.sheet(um - 1.38, um + 1.38, zz - hh, .90, T); G.bar(um - 1.2, zz - hh - .14, um + 1.2, zz - hh, -.02, .55, T, .03); [S.mark('flake', um + d_, zz - hh, .7, hh, (.75, .72, .66), .9, on=T) for d_ in (-.7, .3, .9)]
    e = np.linspace(0, TAU, 17); ov = lambda x, z_, a, b_: np.c_[x + a * np.cos(e), z_ + b_ * np.sin(e)]; pat = dict(module=.42, strokes=[(ov(.21, .92, .075, .055), .010), ([(.06, .86), (.36, .98)], .009), ([(.06, .98), (.36, .86)], .009), ([(0, .10), (0, .84)], .014), (ov(.21, .47, .085, .20), .012), ([(.21, .10), (.21, .27)], .011), ([(.21, .67), (.21, .84)], .011), ([(.10, .10), (.10, .84)], .011), ([(.32, .10), (.32, .84)], .011)] + [(K.spiral(.21 + s * .05, .47, .045, .012, 90, s * 1.2, 12), .008) for s in (-1, 1)] + [(ov(.21, .20, .03, .03), .009)], rails=(.08, .84, 1.0)); G.railing([(um - 1.33, 0.), (um - 1.33, .84), (um + 1.33, .84), (um + 1.33, 0.)], 7.97, 1.0, pat, 'IronRust' if 0 else 'Iron', posts=1.34)
    G.put(lathe([(.10, 0), (.13, .20), (.15, .21), (.15, .24), (.12, .24)], 14), 'SlatRed', (um - 1.12, 7.98, .55)); G.railing([(um - 1.33, 0.), (um - 1.33, .84), (um + 1.33, .84), (um + 1.33, 0.)], 4.36, .95, pickets(.95, .13), posts=1.34); G.bar(um - 1.36, 4.42, um + 1.36, 5.28, .87, .885, 'PanelWhite', .002)       # blank banner in the place of a printed one
    # pipes: two along the bays, the outer two, the loose dark ones under the net
    G.downpipe(U(655), 3.2, 12.95, .14, .065, 'Zinc'); G.tube([(U(1262), 12.95, .14), (U(1262), 8.95, .14), (U(1252), 8.75, .14), (U(1247), 8.35, .14), (U(1247), 3.2, .14)], .065, 'Zinc', 10); G.downpipe(.09, 3.0, 13.0, .16, .065, 'Zinc'); G.downpipe(L - .10, 2.9, 13.2, .16, .07, 'Zinc'); G.downpipe(L - .06, .1, 2.9, .10, .05, 'PipeWhite'); [G.bar(U(x) - .09, z, U(x) + .09, z + .035, .05, .22, 'Zinc', .004) for x in (655, 1262) for z in (4.6, 6.4, 8.95, 10.6)]
    G.tube([(U(662), 11.28, .16), (U(740), 11.50, .30), (U(810), 11.72, .42), (U(822), 11.95, .50)], .07, 'PipeDark', 10); G.tube([(U(1095), 11.95, .50), (U(1105), 11.72, .42), (U(1180), 11.42, .30), (U(1258), 11.22, .16)], .07, 'PipeDark', 10)
    for x, y, w in ((859, 948, .80), (865, 910, .62), (1032, 700, .72), (1033, 882, .66), (1036, 912, .60)): G.ac_unit(U(x), Z(y), .02, w=w, h=.60 if w > .7 else .50)
    G.ac_unit(U(885), 12.45, .25, w=.66, h=.44); G.bar(um + .02, 10.22, um + .55, 10.75, -.20, .10, 'PipeDark', .01); G.bar(um + .05, 10.25, um + .52, 10.72, .09, .105, 'Zinc', .004)
    G.cable([(U(1050), Z(680), .05), (U(1080), Z(662), .06), (U(1122), Z(652), .02)], .012, .04, 'PipeWhite'); G.cable([(U(878), Z(855), .05), (U(830), Z(842), .03)], .014, .03); G.cable([(U(1050), Z(846), .06), (U(1240), Z(843), .06), (U(1400), Z(838), 1.0)], .014, .03); G.cable([(U(655), 3.95, .20), (U(760), 3.98, .22), (U(875), 4.10, .35)], .016, .10); G.cable([(.2, 3.95, .2), (1.4, 3.95, 1.0), (3.3, 3.95, 1.0), (4.4, 3.98, .2)], .012, .06); [G.tube(np.c_[circle(.05, 2.55 - .35 * i, .22, 14), np.full(14, .2 + .02 * i)], .012, 'Cable', 5, closed=True) for i in range(4)]
    G.put(box(.12, .10, .14, .02), 'Dark', [(U(1050), 7.90, .10), (U(1050), 6.20, .10), (U(1333), 7.95, 1.0)]); G.cable([(0, 11.0, .1), (0, 8, .12), (.02, 4, .1)], .012, .002)
    # weather: dark runs on the piers of the bays, light washed streaks, broken render round the pipe
    md = E['mid']
    for f in fr:
        for u in np.arange(.15, f.L, .55): f.mark('stain', u, G.rng.uniform(4.4, 9.5), G.rng.uniform(.25, .6), G.rng.uniform(1.2, 2.6), None, .5)
    for u, z_, w, h in ((.45, 9.2, .8, 2.0), (M - .5, 9.3, .9, 2.0), (2.6, 8.7, 1.1, 1.5), (M - 2.6, 5.6, 1.6, 2.4)): md.mark('stain', u, z_, w, h, (.44, .41, .35), .45)
    for u, z_, w, h in ((3.4, 9.6, 1.6, .9), (6.8, 8.4, 1.2, 1.8), (3.0, 6.1, .9, 1.2)): md.mark('clean', u, z_, w, h, (.80, .75, .67), .6)
    for u, z_, w, h in ((.3, 7.3, .5, .6), (M - .3, 5.2, .4, 1.), (4.3, 7.4, .5, .5)): md.mark('flake', u, z_, w, h, (.55, .50, .43), .9)
    for u, w, h in ((.6, .5, .9), (8.35, .9, 1.4), (17.9, .7, 1.2)): S.mark('scribble', u, .9, w, h, (.45, .08, .12) if 8 < u < 9 else (.15, .15, .16), .9, on='Base')
    for f in B.F:
        if f is not S: rear(G, B, f, 12.35)
    flat_roof(G, B.p, 12.35, None); return finish_up(G, '41')

# ================================================================== no. 43: tall block with solid parapets. Photo 14 shows its southern 6 m up to 21 m, square view 02 the same part and the south wall
def no43():
    K.clear(); common((.74, .72, .67)); F, m = K.finish, K.material
    F('Wall', 'render_smooth', (.735, .71, .66), soot=.35, streaks=.9, plinth=.6, patches=.3, crack=.3, seed=43, atlas=(4096, 4096)); F('Parapet', 'render_smooth', (.765, .73, .665), soot=.22, streaks=.8, plinth=0, patches=.4, crack=.35, seed=45, atlas=(4096, 4096)); F('WallRear', 'render_smooth', (.80, .76, .67), soot=.35, streaks=.9, plinth=.8, patches=.6, crack=.3, seed=46, normal=False, atlas=(4096, 4096)); F('Trim', 'limestone', (.72, .70, .65), soot=.5, plinth=0, seed=47, atlas=2048)
    m('SignBlack', color=(.045, .045, .05), rough=.32); m('SignYellow', color=(.82, .68, .04), rough=.4); m('PaintBlue', color=(.05, .13, .36), rough=.45); m('PanelGrey', color=(.55, .56, .56), rough=.5, metal=.1); m('Soffit', 'render_smooth', (.60, .59, .56)); m('SignRed', color=(.62, .05, .06), rough=.4)
    B = K.Building([162570022], outline43(), 32.4, CITY); fl = {i: f for i, f in enumerate(B.F)}; print('43', [round(f.L, 2) for f in B.F]); i0 = [i for i, f in fl.items() if abs(f.L - 25.1) < .1][0]; S = B.F[i0]; n1 = B.F[(i0 + 1) % len(B.F)]; n2 = B.F[(i0 + 2) % len(B.F)]; G = K.Geo('magheru_43', B, seed=43); L = S.L; U = lambda x: (x - 1537) / 62.; Z = lambda y: (1288 - y) / 63.
    TOP = [7.43 + 2.98 * k for k in range(8)]; HR = 30.95; ROOF = 27.90; HW = 18.6; DT = 8.2
    # outer edge of the balconies: slanting start 2.7 m from the south joint, straight, round the north-east corner, along the north side
    d = 1.0; R = 3.4; e2 = K.Building([0], B.p, 1).F; nr = n1; P0 = world(S, 2.70, 0, 0)[:2]; P1 = world(S, 3.35, 0, d)[:2]; tn = math.acos(np.clip(S.d @ n1.d, -1, 1)); X = A(world(S, L, 0, 0)[:2]); mt = math.tan(tn / 2); C0 = X + S.nrm * d + S.d * d * mt; t = R * mt; a, b = C0 - S.d * t, C0 + n1.d * t; Pe = world(n1, n1.L - .3, 0, d)[:2]; Pz = world(n1, n1.L - .3, 0, 0)[:2]
    f1 = Frame(P0, P1 - P0, np.hypot(*(P1 - P0)), 'pa'); f2 = Frame(P1, a - P1, np.hypot(*(a - P1)), 'pb'); f3 = Frame(a, S.d, R * tn, 'pc', R=R); f4 = Frame(b, n1.d, np.hypot(*(Pe - b)), 'pd'); f5 = Frame(Pe, Pz - Pe, np.hypot(*(Pz - Pe)), 'pe'); par = mitre([f1, f2, f3, f4, f5]); f1.m0 = f5.m1 = 0.
    arc = [f3.world(A([u, 0, 0]))[:2] for u in np.linspace(0, f3.L, 12)]; poly = [world(S, 2.70)[:2], P1] + arc + [Pe, Pz, X]; W = 'Wall'; rnd = G.rng
    prof = A([(0, 0), (0, 1.86)])
    for k, z in enumerate(TOP):
        G.wrap(par, z - 1.95, prof[:2], 'Parapet', closed=False, drip=0); G.wrap(par, z - .09, A([(0, 0), (.035, .01), (.035, .07), (-.18, .09)]), 'Trim', closed=False, drip=1.2); G.wrap(par, z - 1.75, A([(-.17, 1.74), (-.17, 0)])[::-1] * [1, 1], 'Parapet', closed=False, drip=0)
        q = A(poly); t_ = K.tess(q); G.use(K.WORLD()); G.xyz(np.c_[q, np.full(len(q), z - 1.95)], [t_, ], 'Soffit'); G.xyz(np.c_[q, np.full(len(q), z - 1.95)], [t_[:, ::-1]], 'Soffit'); G.xyz(np.c_[q, np.full(len(q), z - 1.72)], [t_, t_[:, ::-1]], 'Soffit')
        G.use(f2); [G.bar(u, z - .75, u + .06, z - .65, -.02, .13, 'Dark', .01) for u in np.arange(3.1, f2.L, 5.2)]
    # wall behind: window strip flush in the south part, long windows and glazed loggias behind the parapets
    levels = [4.70] + [z - .08 for z in TOP[:-1]]; ops = []; gl = []
    for k, z in enumerate(levels):
        h = 1.02 if k == 0 else 1.16; ops.append((Op(2.18, z + (.30 if k else .03), 1.12, .96, reveal=.16), 's', k))
        for u, w in ((4.9, 2.7), (9.0, 3.1), (13.4, 2.6), (17.6, 3.1), (21.6, 2.4)): ops.append((Op(u, z - .75 if k else z, w, h + .72 if k else h, reveal=.16), 'l', k))
    G.use(S); G.wall((0, 3.55, L, ROOF + .02), [o for o, *_ in ops], W)
    for o, kd, k in ops: G.window(o, ['FrameBrown', 'FrameWhite', 'FrameBrown', 'FrameWhite', 'FrameDark'][(k * 2 + int(o.u)) % 5], leaves=2 if o.w < 2 else 3 if o.w < 3 else 4, bars=(1, 1), curtain=['sheer', 'sides', 'none', 'blind'][(k + int(o.u)) % 4], depth=1.2, dirty=.12)
    for o, kd, k in ops:
        if kd == 's': G.run(o.u - .60, o.u + .60, o.z - .05, [(0, 0), (.08, .0), (.08, .035), (-.08, .06)], 'Trim', drip=1.4); (shutter(G, o, .72, 'SlatBrown', -.08) if k == 5 else None)
    # loggias glazed in at the front line, floors seen in the photos (5th and 7th opening from below)
    for k, fr_, a0, a1 in ((3, f2, .02, 3.4), (5, f2, .02, 6.2), (6, f2, .02, 4.8), (2, f2, 9., 13.)):
        z0, z1 = TOP[k - 1], TOP[k] - 1.95; G.use(fr_); kk = max(3, int((a1 - a0) / .62)); G.bar(a0, z0, a1, z0 + .05, -.10, -.03, 'FrameWhite', .004); G.bar(a0, z1 - .06, a1, z1, -.10, -.03, 'FrameWhite', .004); [G.bar(u - .035, z0, u + .035, z1, -.10, -.03, 'FrameWhite', .004) for u in np.linspace(a0 + .035, a1 - .035, kk + 1)]; G.bar(a0, z0 + .05, a1, z1 - .06, -.072, -.066, 'Glass', 0)
        if a0 < 1: G.use(f1); G.bar(.05, z0, f1.L - .02, z1, -.072, -.066, 'Glass', 0); [G.bar(u - .03, z0, u + .03, z1, -.10, -.03, 'FrameWhite', .004) for u in (.08, f1.L - .04)]; [G.bar(.05, zz, f1.L - .02, zz + .05, -.10, -.03, 'FrameWhite', .004) for zz in (z0, z1 - .05)]
    G.use(S)
    for z in [t - 1.72 for t in TOP[:-1]]:
        for u in (7.0, 11.3, 15.4, 19.7): G.bar(u - .12, z, u + .12, z + 2.85, 0, .98 if u in (11.3, 19.7) else .45, W, .01)       # piers between the flats
    for f in (n1, n2):
        hh = ROOF if f is n1 else HW + .9; G.use(f); os_ = [Op(f.L * (i + .5) / 2, z - (.72 if k else 0), 2.6, 1.8 if k else 1.0, reveal=.16) for k, z in enumerate(levels) for i in range(2) if z + 1.4 < hh]; G.wall((0, 3.55, f.L, hh + .02), os_, W); [G.window(o, ['FrameWhite', 'FrameBrown'][(i // 2) % 2], leaves=3, bars=(1, 1), curtain='auto', depth=1., dirty=.1) for i, o in enumerate(os_)]
        if f is n2: [G.run(o.u - 1.34, o.u + 1.34, o.z - .05, [(0, 0), (.07, 0), (.07, .04), (-.08, .06)], 'Trim', drip=1.) for o in os_]
    # roof: terrace behind the topmost parapet, set-back storey
    sw = fl[(i0 - 1) % len(B.F)]; Q0 = sw.o + sw.d * (sw.L - DT); p16, p17 = n1.o, n2.o; flat_roof(G, [S.o, p16, p17, Q0], ROOF, None); flat_roof(G, B.p, HW, None); bk = Frame(p17, Q0 - p17, np.hypot(*(Q0 - p17)), 'back'); G.use(bk); bo = [Op(bk.L * (i + .5) / 6, HW + 1.1 + 2.98 * k, 1.3, 1.45, reveal=.16) for k in range(3) for i in range(6)]; G.wall((0, HW, bk.L, ROOF + 1.0), bo, 'WallRear'); [G.window(o, 'PVC', leaves=2, bars=(1, 1), curtain='auto', depth=.7) for o in bo]; G.use(n1).wall((0, ROOF, n1.L, ROOF + 1.0), (), 'WallRear'); G.use(S); C = block(S, 3.4, L - 3., -2.4, -7.6, 'top'); G.use(C[0]); w0 = C[0].L; tp = [Op(w0 * (i + .5) / 6, ROOF + .15, 1.9, 2.1, reveal=.15) for i in range(6)]; G.wall((0, ROOF, w0, HR), tp, 'WallRear'); [G.window(o, 'FrameWhite', leaves=3, bars=(1, 1), curtain='auto', depth=.9) for o in tp]; [G.use(f).wall((0, ROOF, f.L, HR), (), 'WallRear') for f in C[1:]]; G.wrap(C, HR - .16, [(0, 0), (.25, .0), (.25, .14), (-.1, .18)], 'Trim'); flat_roof(G, corners(C), HR)
    G.use(S); G.wall((0, ROOF, 2.72, ROOF + .95), (), W); G.bar(-.03, ROOF + .95, 2.75, ROOF + 1.02, -.25, .05, 'Zinc', .004)
    # south wall above no. 41 with its column of small open landings, 5 m behind the front; other sides plain
    for i, f in fl.items():
        if f in (S, n1, n2): continue
        south = i == (i0 - 1) % len(B.F)
        if south:
            G.use(f); s = [Op(f.L - 5.0, 2.2 + 2.98 * k, .95, 1.9, reveal=.9) for k in range(4, 9)]; G.wall([(0, 0), (f.L, 0), (f.L, ROOF + 1.), (f.L - DT, ROOF + 1.), (f.L - DT, HW + .5), (0, HW + .5)], s, 'WallRear'); [G.plate(rect(o.u - .5, o.z - .02, o.u + .5, o.z + 1.95), -.92, -.90, 'LogWall') for o in s] if 0 else [G.add([(o.u - .5, o.z, -.9), (o.u + .5, o.z, -.9), (o.u + .5, o.z + 1.95, -.9), (o.u - .5, o.z + 1.95, -.9)], [[[0, 1, 2, 3]]], 'Soffit') for o in s]; [G.railing([(o.u - .46, -.08), (o.u + .46, -.08)], o.z, .95, pickets(.95), 'IronRust', posts=None) for o in s]; [f.mark('stain', o.u, o.z - 1.6, 1.0, 1.6, None, .5) for o in s]
            pt = [(f.L - 2.2, 16.4), (f.L - 1.9, 16.2), (f.L - 1.1, 16.5), (f.L - .5, 17.1)]; G.cable([(u, z, .04) for u, z in pt], .02); G.put(box(.22, .22, .10, .01), 'ACWhite', (f.L - 2.3, 16.45, .06))
        else: rear(G, B, f, HW + .5, first=1.3, pitch=2.98)
    # ground floor and mezzanine band: yellow-framed shop, black sign band, grey recess (photo 14); north of that guessed in the same manner
    G.use(S); o1, g1 = shop(G, U(1637), U(1790), .60, 2.88, 3, None, riser=.02, mat='SignYellow', lit=True); o1b = Op(U(1604), .05, .62, 2.6, reveal=.25); o2, g2 = shop(G, 4.95, 6.45, .05, 2.75, 2, 1, riser=.02, transom=2.1, mat='ShopFrame'); rest = [shop(G, 7.0 + 4.4 * i, 10.6 + 4.4 * i, .05, 2.85, 3, i % 2, riser=.02 if i % 2 == 0 else .35, transom=2.15, lit=i == 1) for i in range(4)]
    G.wall((0, 0, L, 3.57), [o1, o1b, o2] + [o for o, _ in rest], W); g1(); g2(); [g() for _, g in rest]; G.window(o1b, 'PaintBlue', leaves=1, bars=(1, 1), panel=.6, curtain='none')
    G.bar(.02, 0, U(1585), 2.70, 0, .03, 'PaintBlue', .003); [G.bar(U(a), 0, U(b), .58, 0, .035, 'PaintBlue', .003) for a, b in ((1622, 1800),)]; G.bar(U(1572), .5, U(1590), 2.55, .03, .22, 'SignYellow', .01); band_blank(G, .02, U(1796), 2.78, 3.15, .02, .10, 'SignYellow'); G.bar(-.02, 3.20, U(1825), 3.36, 0, .55, 'SignYellow', .01); G.bar(.6, 2.75, 1.45, 3.25, .05, .40, 'ACWhite', .03); [G.bar(U(1650) + .16 * i, .12, U(1650) + .16 * i + .12, .42, .034, .045, 'PanelGrey', .002) for i in range(14)]
    G.bar(4.35, 0, 4.92, 2.75, 0, .04, 'PanelGrey', .004); [G.bar(4.42, .9 + .55 * i, 4.86, 1.38 + .55 * i, .04, .055, 'FrameWhite', .002) for i in range(3)]; G.put(box(.30, .18, .16, .03), 'ACWhite', (U(1840), 2.95, .2)); band_blank(G, 6.55, 10.8, 2.95, 3.5, .02, .18, 'SignRed'); band_blank(G, 10.95, 15.2, 2.95, 3.5, .02, .18, 'PanelGrey'); band_blank(G, 15.35, L - .4, 2.95, 3.5, .02, .18, 'SignBlack')
    G.use(f2); band_blank(G, .10, 9.6, 3.52, 4.58, -.12, .22, 'SignBlack'); G.wrap(par, 3.42, A([(-.25, 0), (0, 0), (0, 1.22), (-.1, 1.24)]), 'Trim', closed=False, drip=.8); q = A(poly); G.use(K.WORLD()); G.xyz(np.c_[q, np.full(len(q), 3.42)], [K.tess(q), K.tess(q)[:, ::-1]], 'Soffit'); G.xyz(np.c_[q, np.full(len(q), 4.62)], [K.tess(q), K.tess(q)[:, ::-1]], 'Soffit')
    for f in (n1, n2): G.use(f); ss = [shop(G, .6 + (f.L - .6) / 2 * i, (f.L - .6) / 2 * (i + 1), .05, 2.85, 3, i, riser=.02, transom=2.15) for i in range(2)]; G.wall((0, 0, f.L, 3.57), [o for o, _ in ss], W); [g() for _, g in ss]; band_blank(G, .4, f.L - .4, 2.95, 3.5, .02, .18, 'PanelGrey')
    # fittings of photo 14
    G.use(S); G.bar(.0, 3.45, U(1577), 6.35, 0, .16, W, .01); G.ac_unit(U(1672), Z(868), .02, .82, .55); G.ac_unit(U(1674), Z(935), .02, .80, .55); G.bar(U(1580), Z(1000), U(1640), Z(930), .06, .42, 'ACWhite', .03); [G.add(*tube(np.c_[circle(U(1604), z, .23, 22), np.full(22, .43)], .018, 6, closed=True), 'Dark') for z in (Z(949), Z(982))]; [G.put(lathe([(0, 0), (.20, 0), (.20, .012), (0, .02)], 20), 'Dark', (U(1604), z, .415), ('u', 90)) for z in (Z(949), Z(982))]
    G.cable([(U(1640), Z(825), .03), (U(1610), Z(838), .05), (U(1590), Z(846), .03)], .02, .06); G.cable([(U(1587), Z(848), .03), (U(1584), Z(1030), .04), (U(1575), Z(1062), .06)], .014, .01); [G.tube(np.c_[circle(U(1630), Z(1046), .25 - .04 * i, 16), np.full(16, .10 + .02 * i)], .012, 'PipeWhite', 5, closed=True) for i in range(3)]; G.cable([(-.2, 8.5, .05), (.4, 8.4, .05), (4, 8.3, 1.05), (9, 8.35, 1.05)], .01, .02)
    for u in (8.4, 12.6, 20.4): ac(G, u, TOP[2] - 1.0, .02, pipe=False); ac(G, u + .3, TOP[4] - 1.0, .02, pipe=False)
    for u, z, w, h in ((1.0, 13.0, 1.0, 2.2), (.6, 18.4, .9, 2.6), (1.2, 9.4, 1.4, 1.2)): S.mark('stain', u, z, w, h, None, .5)
    for f in par[:4]:
        for u in np.arange(.4, f.L, 1.6): [f.mark('stain', u, z - 1.0, .7, .9, None, .25, on='Parapet') for z in TOP]
    S.mark('scribble', 5.0, .6, .8, 1.2, (.12, .12, .12), .8); return finish_up(G, '43')

# ================================================================== no. 33: former Gas and Electricity Society, 1935. North end bay from photo magheru_north/13, south end bay from 07; the middle is in no photo and is guessed from the two ends
def slots(G, u0, u1, z, h, n, mat='Light', th=.16, step=.155):
    """Stone parapet cut by narrow upright slots."""
    G.bar(u0, z, u1, z + .14, n - th, n, mat, .008); G.bar(u0, z + h - .13, u1, z + h, n - th - .02, n + .03, mat, .012); k = max(1, int((u1 - u0 - .30) / step)); a = (u0 + u1) / 2 - k * step / 2; [G.bar(p, z + .13, q, z + h - .12, n - th, n, mat, .006) for p, q in ((u0, a), (u1 - (a - u0), u1))]; G.put(box(step * .52, h - .25, th - .03, .006), mat, [(a + step * (i + .5), z + h / 2, n - th / 2) for i in range(k)])
def no33():
    K.clear(); common((.47, .465, .45)); F, m = K.finish, K.material
    F('Wall', 'render_coarse', (.455, .45, .435), soot=.6, streaks=1.1, plinth=1.5, damp=.5, patches=.5, crack=.3, seed=33, atlas=(4096, 4096)); F('Light', 'limestone', (.63, .62, .59), soot=.7, streaks=1.2, plinth=.8, damp=.4, crack=.2, seed=34, atlas=(4096, 4096)); F('WallRear', 'render_smooth', (.60, .57, .50), soot=.5, streaks=.8, plinth=1., patches=1., flake=.03, seed=39, normal=False, atlas=(4096, 2048)); F('Gable', 'render_smooth', (.70, .61, .43), soot=.4, streaks=.6, plinth=0, patches=1., crack=.5, seed=40, normal=False, atlas=1024)
    m('FrameSteel', color=(.25, .275, .255), rough=.55); m('AwningBlue', color=(.05, .08, .22), rough=.9, two=True); m('RoofFlash', 'metal_grey', (.50, .51, .52))
    for n, t in (('SlateA', (.42, .445, .475)), ('SlateB', (.46, .48, .505)), ('SlateC', (.37, .39, .42)), ('SlateRed', (.325, .295, .285))): m(n, 'render_smooth', t, rough=.62, res=512)
    m('HoodLight', color=(.66, .645, .61), rough=.8); m('DoorDark', color=(.07, .075, .075), rough=.35, metal=.3); m('Board', color=(.50, .52, .55), rough=.6)
    B = K.Building([1225416811], CITY.b[1225416811]['p'], 27., CITY); i0 = int(np.argmax([f.L for f in B.F])); S = B.F[i0]; L = S.L; nb = len(B.F); print('33', round(L, 2)); G = K.Geo('magheru_33', B, seed=33); U = lambda x: L + (x - 250) / 45.8; EAVE = 23.75; cu = U(103); mid = [5.24 + (L - 10.48) * (i + .5) / 6 for i in range(6)]
    axes = [(L - cu, 'south')] + [(u, 'mid') for u in mid] + [(cu, 'north')]; WZ = [(4.90, 2.10), (8.35, 1.78), (11.55, 1.78), (14.70, 1.80), (18.20, 1.52)]
    def steel(o, i):
        G.window(o, 'FrameSteel', leaves=1, bars=(1, 1), curtain=['sheer', 'none', 'half', 'sheer', 'blind'][i % 5], leaf=.03, frame=.06, dirty=.12, depth=1.1); a, n = o.w / 2, -o.reveal + .03; zt = o.z + o.h * .68; G.bar(o.u - a + .04, zt - .035, o.u + a - .04, zt + .035, n - .05, n + .045, 'FrameSteel', .004); [G.bar(o.u + x * o.w - .035, o.z + .04, o.u + x * o.w + .035, o.z + o.h - .04, n - .05, n + .05, 'FrameSteel', .004) for x in (-.26, .26)]
    G.use(S); proj = lambda k: .32 if k == 'mid' else 0.; ops = []; todo = []
    for j, (u, kd) in enumerate(axes):
        for i, (z, h) in enumerate(WZ): o = Op(u, z, 2.24, h, reveal=.26); ops.append(o); todo.append((o, i, j, kd))
        for s in (-1, 1): o = Op(u + s * .82, 21.02, .86, 1.30, 'arch', reveal=.22); ops.append(o); todo.append((o, 9, j, kd))
    eo = Op(cu, .05, 2.42, 3.60, 'arch', reveal=.75); ops.append(eo); so = [Op(u, .05, 2.62, 3.75, reveal=.35) for u, kd in axes if kd != 'north']; ops += so
    G.wall((0, 0, L, 23.1), ops, 'Wall', n=-.22, back=-.6)
    # upright piers: ends 1.1 m wide with cap, middle ones between the axes
    for u0, u1, zt, n in [(.44, 1.55, 21.40, 0.), (L - 1.55, L - .44, 21.40, 0.)] + [(a + (b - a) / 2 - .52, a + (b - a) / 2 + .52, 21.40, .12) for (a, _), (b, _) in zip(axes, axes[1:])]:
        G.wall((u0, 0, u1, zt), (), 'Wall', n=n, back=-.25); [G.bar(u, .9, u + .05, zt, n - .06, n + .018, 'Light', .004) for u in (u0 - .01, u1 - .04)]; G.run(u0, u1, zt, [(0, 0), (.05, .02), (.06, .10), (.12, .13), (.12, .22), (.03, .26), (-.25, .30)], 'Light', n=n, drip=1.2)
    for o, i, j, kd in todo:
        a, b = o.w / 2, o.z + o.h
        if i == 9: G.window(o, 'FrameSteel', leaves=2, bars=(1, 1), transom=.62, curtain='none', dirty=.2, depth=.9); G.sweep(o.head_path, [(0, -.26), (0, -.10), (.05, -.08), (.06, -.05), (.14, -.05), (.15, -.09), (.20, -.09), (.21, -.22)], 'Light'); G.bar(o.u - a - .30, 21.62, o.u - a, 21.76, -.23, -.10, 'Light', .008); G.bar(o.u + a, 21.62, o.u + a + .30, 21.76, -.23, -.10, 'Light', .008); continue
        steel(o, i + j * 2)
        with G.at(0, 0, -.22):
            G.sweep(o.poly, [(0, -.10), (0, .03), (.03, .045), (.13, .045), (.14, .02), (.17, .02), (.17, 0)], 'Light', closed=True); G.run(o.u - a - .14, o.u + a + .14, o.z - .13, [(0, 0), (.05, .01), (.10, .05), (.10, .10), (-.18, .14)], 'Light', drip=1.3)
            if 0 < i < 4: G.sweep(rect(o.u - 1.08, o.z - .92, o.u + 1.08, o.z - .28), [(0, 0), (0, .03), (.10, .035), (.11, 0)], 'Light', closed=True); S.drip(o.u - 1.1, o.u + 1.1, o.z - .2, 1.1, 1.0)
            if i == 1 and kd != 'mid' or (i, j) in ((1, 3),): G.awning(o.u - 1.08, o.u + 1.08, b - .02, .22, .30, .16, 'AwningBlue', arms=False)
            if i == 4:
                for s in (-1, 1):
                    x = o.u + s * 1.62
                    for k, (d_, h_) in enumerate(((.88, .26), (.66, .24), (.46, .24), (.28, .22))): zt = 17.24 - .24 * k; G.bar(x - .17, zt - h_, x + .17, zt, -.02, d_, 'Light', .015)
                G.bar(o.u - 1.86, 17.22, o.u + 1.86, 17.42, -.02, 1.02, 'Light', .015); G.run(o.u - 1.86, o.u + 1.86, 17.24, [(0, 0), (.05, .0), (.07, .08), (.04, .16), (0, .18)], 'Light', n=1.02, drip=1.4); slots(G, o.u - 1.84, o.u + 1.84, 17.42, .82, 1.0)
                for s in (-1, 1): G.bar(o.u + s * 1.76 - .08, 17.42, o.u + s * 1.76 + .08, 18.24, 0, 1.0, 'Light', .01); G.bar(o.u + s * 1.42 - .10, 18.24, o.u + s * 1.42 + .10, 19.95, 0, .10, 'Light', .008)
                G.bar(o.u - 1.86, 19.98, o.u + 1.86, 20.30, -.02, .06, 'Light', .008); G.run(o.u - 1.90, o.u + 1.90, 20.22, [(0, 0), (.10, .02), (.12, .08), (0, .12)], 'Light', drip=1.2); slots(G, o.u - 1.84, o.u + 1.84, 20.34, .66, .16); G.bar(o.u - 1.86, 20.98, o.u + 1.86, 21.02, -.1, .10, 'Light', 0)
    # cove, eaves and gutter line
    q = np.linspace(0, math.pi / 2, 9); G.run(0, L, 22.62, [(0, 0), (.05, .01), (.06, .07), (.10, .10), (.10, .20), (.13, .24), (.13, .32), (0, .33)], 'Light', n=-.22, ends=('cut', 'cut'), drip=.6); G.run(.44, L - .44, 22.95, np.r_[np.c_[-.22 + .92 * (1 - np.cos(q)) ** .9, .62 * np.sin(q)], [(.74, .62), (.74, .76), (.70, .80), (.20, .92)]], 'Light', ends=('return', 'return'), drip=.5, back=-.3); G.gutter(.5, L - .5, 23.82, .66, .08)
    for u0, u1 in ((.40, 1.55), (L - 1.55, L - .40)): G.bar(u0, 21.6, u1, 24.55, -.9, -.12, 'Light', .02); G.run(u0, u1, 24.50, [(0, 0), (.08, .02), (.10, .12), (0, .16)], 'Light', n=-.12, drip=1.); G.bar(u0 - .06, 24.62, u1 + .06, 24.68, -1., .0, 'Zinc', .004)
    # doorway: round arch in a broad rolled stone band; the south opening is a plain tall shop front
    t = np.linspace(-.2, math.pi, 10); p = eo.head_path; G.sweep(p, np.r_[[(0, -.75), (0, -.30), (.06, -.26)], np.c_[.30 - .20 * np.cos(t), -.14 + .20 * np.sin(t)][::1], [(.52, -.10), (.56, -.02), (.66, .02), (.74, -.02), (.76, -.22)]], 'Light'); a = eo.w / 2
    with G.at(0, 0, -.62):
        P = eo.poly; G.add(np.c_[P, np.full(len(P), -.05)], [K.tess(P)], 'Glass'); [G.bar(eo.u + x - .035, .05, eo.u + x + .035, 3.5 - .9 * abs(x) ** 2, -.08, .02, 'DoorDark', .004) for x in (-.62, 0, .62)]; [G.bar(eo.u - a, z, eo.u + a, z + h, -.08, .03, 'DoorDark', .004) for z, h in ((2.28, .16), (.05, .22), (2.62, .04))]; [G.bar(eo.u + s * .60 - .55, .25, eo.u + s * .60 + .55, .30, -.06, .02, 'DoorDark', 0) for s in (-1, 1)]; [G.tube([(eo.u + x, .95, .07), (eo.u + x, 1.95, .07)], .018, 'Steel', 8) for x in (-.09, .09)]
    G.room(Op(eo.u, .05, 2.42, 3.6, reveal=.7), lit=False, depth=3.2, curtain='none')
    for i, o in enumerate(so): G.shopfront(o, 3, door=1 if i in (2, 5) else None, riser=.45, transom=2.6, mat='FrameSteel', depth=2.5); G.sweep(o.head_path, [(0, -.35), (0, -.18), (.05, -.16), (.14, -.16), (.15, -.22)], 'Light')
    for u, kd in axes[:1]: G.bar(u - 1.90, 3.98, u + 1.90, 4.20, -.22, .55, 'Light', .015); G.bar(u - 1.9, 4.2, u - 1.72, 5.0, -.2, .5, 'Light', .02); [G.bar(u + s * 1.5 - .15, 3.80, u + s * 1.5 + .15, 3.98, -.22, .38, 'Light', .02) for s in (-1, 1)]
    so_ = Op(1.0, 2.55, .42, .55, reveal=.2); G.sweep(rect(.72, 2.45, 1.30, 3.20), [(0, 0), (0, .05), (.10, .05), (.10, 0)], 'Light', closed=True); G.plate(rect(.80, 2.55, 1.22, 3.1), 0, .006, 'Dark')
    G.bar(L - 1.42, 2.30, L - .55, 2.75, .0, .04, 'Board', .004); G.bar(L - 1.85, .7, L - 1.55, 1.6, -.2, -.02, 'Board', .01)
    # slate roof of large diamonds, rounded ridge, dormers with a broad flat hood, end gables
    z0, z1 = 23.86, 27.75; nz = lambda z: .20 - 2.15 * ((z - z0) / (z1 - z0)); dm = [cu + .12, L - cu - .12] + [mid[0] + .1, (mid[2] + mid[3]) / 2, mid[5] - .1]; G.add([(.4, z0, nz(z0)), (L - .4, z0, nz(z0)), (L - .4, z1, nz(z1)), (.4, z1, nz(z1))], [[[0, 1, 2, 3]]], 'SlateC')
    diamonds(G, S, z0, z1, nz, .40, L - .40, ['SlateA'] * 6 + ['SlateB'] * 5 + ['SlateC'] * 4 + ['SlateRed'] * 2, .37, .30, [(u - .80, u + .80, 25.45) for u in dm], 5)
    G.run(.3, L - .3, z1 - .05, np.r_[[(.0, 0), (.10, .02)], np.c_[-.12 + .24 * np.cos(q), .06 + .30 * np.sin(q)], [(-.5, .40)]], 'RoofFlash', n=nz(z1), ends=('cut', 'cut'), drip=0); G.run(.4, L - .4, z0 - .12, [(.55, 0), (.55, .04), (.18, .16)], 'RoofFlash', drip=0)
    for u in dm:
        o = Op(u, 24.12, .78, 1.26, reveal=.16)
        with G.at(0, 0, .12):
            G.wall((u - .78, 23.9, u + .78, 25.55), [o], 'Light', back=-.2); G.window(o, 'FrameWhite', leaves=2, bars=(1, 1), transom=.86, top=(1, 1), curtain='none', depth=.7, dirty=.2, open=(0, 40) if u == dm[0] else 0); G.sweep(o.poly, [(0, 0), (0, .04), (.09, .04), (.09, 0)], 'Light', closed=True)
            for s in (-1, 1): G.bar(u + s * .66 - .10, 23.95, u + s * .66 + .10, 25.35, -.02, .07, 'Light', .01); G.add([(u + s * .78, 23.6, 0), (u + s * .78, 25.6, 0), (u + s * .78, 25.6, -2.1), (u + s * .78, 23.6, -.4)], [[[3, 2, 1, 0]] if s > 0 else [[0, 1, 2, 3]]], 'Light'); [G.bar(u + s * .66 - .07, 25.0 - .1 * i, u + s * .66 + .07, 25.06 - .1 * i, .06, .10, 'Light', .004) for i in range(4)]
            hp = lambda s, z: A([(u + x * s, z, n * s if n > 0 else n) for x, n in ((-1.05, -1.7), (-1.05, .10), (-.62, .46), (.62, .46), (1.05, .10), (1.05, -1.7))]); Rr = [hp(.80, 25.40), hp(.90, 25.46), hp(1.0, 25.50), hp(1.03, 25.56), hp(1.03, 25.64)]; V, Fc = K.loft(Rr, closed=True, caps=False); G.add(V, Fc, 'HoodLight'); G.add(V, K._flip(Fc), 'HoodLight'); r5 = hp(1.03, 25.64); G.add(r5, [K.tess(r5[:, [0, 2]]), K.tess(r5[:, [0, 2]])[:, ::-1]], 'RoofFlash'); G.add(Rr[0], [K.tess(Rr[0][:, [0, 2]]), K.tess(Rr[0][:, [0, 2]])[:, ::-1]], 'HoodLight'); ap = [(u - .35, 25.92, -.55), (u + .35, 25.92, -.55), (u, 26.05, -1.7)]
            G.add(np.r_[r5, ap], [np.array([(2, 6, 3), (3, 6, 7), (1, 6, 2), (3, 7, 4), (0, 6, 1), (4, 7, 5), (2, 3, 6), (3, 7, 6), (1, 2, 6), (3, 4, 7), (0, 1, 6), (4, 5, 7)])], 'RoofFlash')
        if u in dm[:2]: G.put(lathe([(.03, .34), (.06, .30), (.20, .0), (.0, .02)], 14), 'Dark', (u + (.95 if u > 9 else -.95), 23.95, .55))
    G.tube([(.9, 23.9, .45), (1.5, 23.98, .62), (L / 2, 24.0, .64)], .015, 'Cable', 6)
    D = 10.6; back = seg(S, (L, -D), (0, -D), 'slab'); G.use(back).wall((0, 20.8, L, 28.05), (), 'WallRear'); pp = [world(S, u, 0, n)[:2] for u, n in ((0, nz(z1) - .3), (L, nz(z1) - .3), (L, -D), (0, -D))]; flat_roof(G, pp, 28.07, None)
    for f, sg in ((B.F[(i0 + 1) % nb], 1), (B.F[(i0 - 1) % nb], -1)):       # fire walls that follow the roof line and stand a little above it
        x = (lambda n: -n) if sg > 0 else (lambda n: f.L + n); pts = [(x(-.1), 0), (x(-D), 0), (x(-D), 28.45), (x(nz(z1) + .25), 28.45), (x(nz(z0)), 24.15), (x(-.1), 23.6)]; pts = pts if K.area2(pts) > 0 else pts[::-1]; G.use(f).wall(pts, (), 'Gable' if sg < 0 else 'WallRear', back=-.4); q_ = pts if K.area2(pts) < 0 else pts[::-1]; G.add([(a_, b_, -.4) for a_, b_ in pts], [K.tess(pts)[:, ::-1], K.tess(pts)], 'WallRear')
        tp = [(x(-D), 28.47), (x(nz(z1) + .25), 28.47), (x(nz(z0)), 24.17)]; [G.add([(a_[0], a_[1], .06), (b_[0], b_[1], .06), (b_[0], b_[1], -.46), (a_[0], a_[1], -.46)], [[[0, 1, 2, 3]], [[3, 2, 1, 0]]], 'Zinc') for a_, b_ in zip(tp, tp[1:])]
    w = S.world(A([L - 1.2, 0, -3.4])); G.use(K.WORLD()).chimney(w[0], w[1], 27.9, 29.7, .9, .5, 'Concrete', pots=2, turn=20); w = S.world(A([U(98), 26.9, -5.])); G.use(S); G.tube([(U(98), 28.0, -5), (U(98), 32.8, -5)], .03, 'Steel', 6); [G.tube([(U(98) - w_, z, -5), (U(98) + w_, z, -5)], .012, 'Steel', 5) for z, w_ in ((30.6, .9), (31.2, .7), (31.8, .8), (32.5, .4))]
    for i, f in enumerate(B.F):
        if i in (i0, (i0 + 1) % nb, (i0 - 1) % nb): continue
        rear(G, B, f, 21.)
    flat_roof(G, B.p, 20.8, None); G.use(S); G.downpipe(U(243), .1, 20.45, -.08, .075, 'Zinc'); G.downpipe(.18, .1, 20.45, -.08, .075, 'Zinc'); G.tube([(U(230), 24.4, -.05), (U(231), 12, .05), (U(233), 3.2, .05)], .02, 'Cable', 6); [G.bar(U(231) - .04, z, U(231) + .04, z + .06, 0, .06, 'Dark', .004) for z in np.arange(4, 20, 2.1)]; G.cable([(0, 10.9, .1), (cu - 2, 10.8, .5), (L, 10.55, .1)], .012, .01)
    for u in np.arange(.4, L, .9): S.mark('stain', u, G.rng.uniform(4, 15), .7, G.rng.uniform(1.5, 3.5), None, .5)
    for u, w, h in ((L - 1.0, .8, 1.7), (1.0, .9, 1.2)): S.mark('scribble', u, .4, w, h, (.06, .06, .06), .95); S.mark('stain', u, 2.5, 1.1, 1.2, (.55, .54, .52), .5)
    [S.mark('flake', *q_, (.60, .57, .52), .9) for q_ in ((L - 1.9, 23.1, 1., .4), (.7, 14.2, .3, .4), (3.2, 22.9, .8, .3))]; return finish_up(G, '33')

# ================================================================== nos. 28-30: white modernist block with finned stair tower, plus the narrow taller house mapped in the same outline. Photos magheru_north/06 (frontal), 05 and 04
def no28():
    K.clear(); common((.90, .87, .82)); F, m = K.finish, K.material
    F('Wall', 'render_smooth', (.875, .835, .755), soot=.10, streaks=.35, plinth=.5, damp=.25, patches=.08, crack=.06, seed=28, atlas=(4096, 4096)); F('Fin', 'render_smooth', (.735, .715, .665), soot=.25, streaks=.6, plinth=0, seed=27, normal=False, atlas=(4096, 2048)); F('Trim', 'render_smooth', (.855, .815, .735), soot=.12, streaks=.4, plinth=0, crack=.05, seed=29, normal=False, atlas=(4096, 4096)); F('Strip', 'render_smooth', (.79, .76, .70), soot=.35, streaks=.9, plinth=.6, patches=.4, seed=30, normal=False, atlas=(4096, 4096)); F('WallRear', 'render_smooth', (.76, .73, .67), soot=.3, streaks=.7, plinth=.9, patches=.5, seed=31, normal=False, atlas=(4096, 2048)); F('Stone', 'limestone', (.76, .69, .57), soot=.35, plinth=.5, seed=32, atlas=1024)
    m('BandGrey', color=(.55, .56, .535), rough=.8); m('Slate', color=(.12, .115, .11), rough=.5, metal=.2); m('PanelRed', color=(.60, .055, .045), rough=.35); m('SignRed', color=(.70, .05, .04), rough=.35); m('AwningCream', color=(.80, .74, .64), rough=.9, two=True); m('ShopDark', color=(.045, .045, .048), rough=.35, metal=.2); m('PanelOchre', color=(.52, .42, .22), rough=.55); m('Carved', 'limestone', (.70, .62, .48)); m('SignBlack', color=(.04, .04, .042), rough=.35); m('AwningGreen', color=(.10, .36, .25), rough=.9, two=True)
    p = A(CITY.b[283091435]['p']); p = p if K.area2(p) > 0 else p[::-1]; g = lambda x, y: A(min(p, key=lambda v: abs(v[0] - x) + abs(v[1] - y))); A0 = g(35.48, -139.24); D_ = g(38.65, -147.99) - A0; D_ /= np.hypot(*D_); nn = A([D_[1], -D_[0]]); LT, PR, LM = 10.5, .90, 29.2; A1 = A0 + D_ * LT; A2 = A1 + nn * PR; A3 = A2 + D_ * LM; A4 = A0 + D_ * (LT + LM); rest = [g(*q) for q in ((50.94, -182.48), (64.80, -177.46), (54.26, -148.0), (59.51, -146.10), (55.57, -135.24), (48.38, -137.74), (47.38, -134.89))]
    B = K.Building([283091435], [tuple(v) for v in [A0, A1, A2, A3, A4] + rest], 26.2, CITY); B.origin = (p.min(0) + p.max(0)) / 2; B.p = B.world_p - B.origin; e = np.roll(B.p, -1, 0) - B.p; B.F = [Frame(B.p[i], e[i], np.hypot(*e[i]), 'E%d' % i, B.F[i].m0, B.F[i].m1) for i in range(len(B.p))]; print('28', [round(f.L, 2) for f in B.F]); G = K.Geo('magheru_28_30', B, seed=28); S, J1, M, J2, X = B.F[:5]; U = lambda x: (x - 285) / 33.2; V_ = lambda x: (x - 636) / 33.2; Z = lambda y: (1207 - y) / 33.2
    # ---- finned part: lower wall in front, tower wall set back behind the fins
    WT = 14.8; fin = [U(346.5) + 1.518 * i for i in range(9)]; cw = [(a + b) / 2 for a, b in zip(fin, fin[1:])]; rows = [(Z(604), 1.18), (Z(709), 1.22), (Z(815), 1.22), (Z(919), 1.26)]; ops = []; G.use(S); o0 = [Op(u, Z(501), 1.00, .98, reveal=.34) for u in cw[:6]]; o1 = [Op(u, z, .98, h, reveal=.28) for z, h in rows for u in cw[:5]]; o2 = [Op(u, Z(1029), .80, .90, reveal=.30) for u in cw[:5]]
    a1 = Op(U(372), .02, 3.35, 3.05, 'segment', .55, reveal=.45); a2 = Op(U(572), .02, 3.40, 3.05, 'segment', .55, reveal=.45); G.wall([(0, 0), (LT, 0), (LT, 22.90), (U(339), 22.90), (U(339), 22.75), (0, 22.75)], o0 + o1 + o2 + [a1, a2], 'Wall', back=-.3)
    for i, o in enumerate(o0 + o1 + o2):
        G.window(o, 'FrameBrown' if i % 4 else 'FrameDark', leaves=2 if o.w > .9 else 1, bars=(1, 1), curtain=['sheer', 'blind', 'sides', 'none', 'half'][(i * 2 + i // 5) % 5], depth=.9, frame=.05)
        if i < len(o0 + o1): G.run(o.u - .52, o.u + .52, o.z - .045, [(0, 0), (.06, 0), (.06, .035), (-.2, .06)], 'Slate', drip=.8)
    G.use(S)
    for z, n_ in ((Z(1001), .32), (Z(1040), .32)): G.run(U(333), U(612), z, [(0, 0), (n_ - .04, .06), (n_, .07), (n_, .16), (0, .20)], 'Trim', drip=1.); G.bar(U(332), z + .17, U(613), z + .20, 0, n_ + .02, 'Slate', .003)
    for a, b in zip(o2, o2[1:]):       # carved panels between the small windows
        x0, x1 = a.u + .42, b.u - .42; G.bar(x0, o2[0].z, x1, o2[0].z + .90, -.05, .015, 'Carved', .006); leaves(G, x0, o2[0].z + .02, x1, o2[0].z + .88, .015, .17, 'Carved', 1.3)
    sec = A([(-.21, -.85), (-.21, -.45), (-.21, -.18), (-.21, .0), (-.21, .20), (-.21, .42), (-.11, .52), (.11, .52), (.21, .42), (.21, .20), (.21, 0), (.21, -.18), (.21, -.45), (.21, -.85)]); top = np.interp(sec[:, 1], [-.85, -.45, -.18, .10, .42, .52], [22.92, 23.02, 23.25, 23.66, 24.18, 24.27])
    for i, u in enumerate(fin):
        foot = np.where(sec[:, 1] < 0, 7.35, 7.35 + sec[:, 1] * 1.05) if i < 6 else np.full(14, 20.5); R = K.loft(np.stack([np.stack([sec[:, 0] + u, z, sec[:, 1]], -1) for z in (foot, foot * .5 + 11, top)]), closed=True, caps=True); G.add(*K._out(*R), 'Fin'); t = np.stack([np.stack([sec[:, 0] * 1.12 + u, top + .03 * k + .003, sec[:, 1] * 1.0 + .02 * np.sign(sec[:, 1])], -1) for k in (0, 1)])[:, 5:9]; G.add(*tube(np.r_[t[1][:1] * 1., t[1][1:3], t[1][3:]], .02, 5), 'Slate') if 0 else G.add(*tube(np.stack([sec[1:7, 0] * 0 + u, top[1:7] + .02, sec[1:7, 1]], -1), 0, wh=(.46, .03)), 'Slate')
    for a, b in zip(fin, fin[1:]): G.bar(a + .20, 22.88, b - .20, 22.94, -.8, .06, 'Slate', .004)
    ex = Frame(S.world(A([LT, 0, 0]))[:2], S.d, WT - LT, 'towerlow'); G.use(ex); o3 = [Op(u - LT, Z(490), 1.0, .85, reveal=.3) for u in cw[6:]]; G.wall((0, 19.5, WT - LT, 22.9), o3, 'Wall', back=-.3); [G.window(o, 'FrameBrown', leaves=2, bars=(1, 1), curtain='sheer', depth=.8) for o in o3]
    T = block(S, U(339), WT, -.85, -9.6, 'tower'); [G.use(f).wall((0, 19.5, f.L, 25.36), (), 'Wall' if i < 2 else 'WallRear') for i, f in enumerate(T)]; flat_roof(G, corners(T), 25.1, 25.36, inner='WallRear'); G.use(S); G.bar(WT - .02, 19.5, WT + .02, 22.9, -.9, 0, 'Trim', 0)
    G.bar(0, 22.72, U(339), 22.80, -.5, .05, 'Slate', .003); G.bar(U(300), Z(500) , U(339), Z(497), 0, .04, 'Slate', .003); G.bar(.6, .0, 1.0, 2.55, 0, .03, 'Stone', .004)
    for x0, x1 in ((0, a1.u - 1.70), (a1.u + 1.70, a2.u - 1.72), (a2.u + 1.72, LT)): G.wall((x0, 0, x1, 2.55), (), 'Stone', raised=K.blocks(x0, x1, .05, 2.5, .40, .62, .014, .012), n=.02, back=-.02)
    # white entrance in the first arch, iron lattice gate in the second
    G.window(a1, 'FrameWhite', leaves=4, bars=(1, 2), transom=2.15, top=(1, 1), panel=.55, curtain='none', depth=2.2, frame=.07); G.bar(a1.u - 1.2, 2.05, a1.u - .1, 2.35, -.42, .12, 'FrameWhite', .02)
    P = a2.poly; G.add(np.c_[P, np.full(len(P), -.46)], [K.tess(P)], 'ShopDark'); G.bar(a2.u - .70, .05, a2.u + .70, 2.35, -.42, -.36, 'ShopDark', .01); [G.bar(a2.u + s * .35 - .30, .15, a2.u + s * .35 + .30, 2.25, -.36, -.34, 'Slate', .01) for s in (-1, 1)]; pts = [(x, z, -.42) for x in np.arange(a2.u - 1.6, a2.u + 1.65, .16) for z in np.arange(.12, 2.9, .16) if abs(x - a2.u) > .78 and z < 2.45 + .5 * (1 - ((x - a2.u) / 1.7) ** 2)] ; G.put(K.lathe([(0, 0), (.055, .0), (.055, .02), (.02, .05), (0, .055)], 4), 'Slate', pts, ('u', 90))
    # ---- main block: five storeys of loggias behind solid parapets
    tops = [Z(y) for y in (493, 600, 705, 811, 917, 1021)]; bots = [Z(y) for y in (552, 658, 765, 867, 972, 1083)]; DP = .82; cx = [.58 + 4.655 * i for i in range(7)]; wx = [(a + b) / 2 + .0 for a, b in zip(cx, cx[1:])]; body = 0
    fr = [J1, M, J2]
    for i, (t, b) in enumerate(zip(tops, bots)):
        for f in fr: G.use(f).wall((0, b, f.L, t - .07), (), 'Wall', back=-.2)
        G.wrap(fr, t - .30, A([(0, 0), (.03, .01), (.035, .05), (0, .06)]), 'Trim', closed=False, drip=0); G.wrap(fr, t - .20, A([(0, 0), (.05, .02), (.07, .08), (.10, .10), (.11, .20), (-.2, .22)]), 'Slate', closed=False, drip=.8)
        G.use(M); G.sheet(0, LM, b, 0, 'Trim'); G.add([(0, b, 0), (LM, b, 0), (LM, b, -DP - .4), (0, b, -DP - .4)], [[[3, 2, 1, 0]], [[0, 1, 2, 3]]], 'Trim'); G.add([(0, t - .1, -.2), (LM, t - .1, -.2), (LM, b, -.2), (0, b, -.2)], [[[0, 1, 2, 3]]], 'Trim')
        if 0 < i < 6 - 0 and i <= 4: [G.put(box(.27, .10, .10, .02), 'Dark', (u, t - .95, .03)) for u in wx]
    for i in range(5):
        b, t, s = tops[i + 1] - .95, bots[i], i; G.use(M); os_ = [Op(u, tops[i + 1] - .30, 2.46, bots[i] - tops[i + 1] + .16, reveal=.10) for u in wx]
        with G.at(0, 0, -DP):
            G.wall((0, b - .4, LM, t + .02), os_, 'Trim', back=-.1)
            for j, o in enumerate(os_): G.window(o, 'FrameDark', leaves=3, bars=(1, 1), curtain=['sheer', 'none', 'half', 'none', 'sides', 'sheer', 'none'][(i * 3 + j) % 7], depth=1.0, frame=.05, leaf=.045)
        col = lathe([(.29, 0), (.29, t - tops[i + 1] + .52)], 28); G.put(col, 'Trim', [(u, tops[i + 1] - .5, -.42) for u in cx])
        G.add([(0, b - .3, -.2), (LM, b - .3, -.2), (LM, b - .3, -DP), (0, b - .3, -DP)], [[[0, 1, 2, 3]]], 'Trim')
        for u, sg in ((0, 1), (LM, -1)): G.add([(u, b - .4, -.2), (u, t, -.2), (u, t, -DP - .2), (u, b - .4, -DP - .2)], [[[0, 1, 2, 3]], [[3, 2, 1, 0]]], 'Trim')
    acs = {0: (1, 2, 21), 1: (0, 11, 21, 31, 50), 2: (0, 10, 11, 20, 30, 51), 3: (0, 1, 10, 11, 20, 31, 40, 50), 4: (0, 1, 11, 21, 31, 40, 50)}
    for i, q in acs.items():
        for c in q: j, s = c // 10, 1 if c % 10 else -1; u = wx[min(j, 5)] + s * 1.68; G.ac_unit(u, tops[i + 1] + .16, -DP + .03, w=.78, h=.52)
    # roof storey, set back under a wide slab
    G.use(M); r0 = V_(760); RS = block(M, V_(775), LM - .35, -2.6, -10., 'roof'); G.use(RS[0]); G.wall((0, 19.4, RS[0].L, 23.0), [Op(1.6 + 2.6 * i, 20.6, 1.9, 1.35, reveal=.1) for i in range(int(RS[0].L / 2.6))], 'Wall'); [G.window(Op(1.6 + 2.6 * i, 20.6, 1.9, 1.35, reveal=.1), 'FrameDark', leaves=2, bars=(1, 1), curtain='none', depth=.8) for i in range(int(RS[0].L / 2.6))]; [G.use(f).wall((0, 19.4, f.L, 23.0), (), 'WallRear') for f in RS[1:]]
    G.use(M); x0, x1 = V_(812), V_(1572); G.bar(x0, 22.05, x1, 22.55, -2.6, -.75, 'Trim', .03); G.bar(x0 - .05, 22.52, x1 + .05, 22.60, -2.7, -.68, 'Slate', .005); G.bar(V_(765), 22.62, LM + .02, 23.02, -10., -1.1, 'Trim', .02); G.run(V_(765), LM + .02, 22.98, [(0, 0), (.16, .02), (.18, .10), (.12, .15), (0, .17)], 'Trim', n=-1.1, drip=.5); G.bar(V_(765), 23.13, LM + .1, 23.18, -10., -.94, 'Slate', .004); G.bar(V_(765), 21.4, V_(805), 22.3, -2.6, -.9, 'Trim', .03); G.bar(LM - .30, 19.6, LM - .02, 22.4, -2.6, -.4, 'Trim', .02); G.tube([(V_(1570), 22.0, -.7), (V_(1570), 20.2, -.7)], .05, 'Zinc', 8); G.put(lathe([(0, 0), (.30, .05), (.38, .16), (.39, .17), (.30, .08), (0, .03)], 20), 'ACWhite', (V_(757), 21.95, -.55), ('u', 70)); G.tube([(V_(757), 21.4, -.7), (V_(757), 21.95, -.65)], .025, 'Steel', 6)
    G.use(K.WORLD()); q = A(B.p); flat_roof(G, [B.p[i] for i in range(len(B.p))], 19.55, None)
    # ground floor: dark glazing behind the line of the parapet, cream awnings, red portal
    G.use(M); bl = Z(1083); G.add([(0, 0, -.45), (LM, 0, -.45), (LM, bl, -.45), (0, bl, -.45)], [[[0, 1, 2, 3]]], 'ShopDark') if 0 else None
    seg_ = [(.25, 3.55, 'glass', 2, None), (3.55, 5.05, 'dark', 0, None), (5.05, 9.15, 'glass', 3, 1), (9.15, 9.95, 'dark', 0, None), (9.95, 11.85, 'ochre', 0, None), (11.85, 14.2, 'glass', 2, 0), (14.2, 16.2, 'ochre', 0, None), (16.2, 18.8, 'glass', 2, None), (18.8, 23.9, 'dark', 0, None), (23.9, LM - .3, 'glass', 4, None)]; og = [Op((a + b) / 2, .02, b - a - .02, bl - .35, reveal=.25) for a, b, k, *_ in seg_ if k == 'glass']; it = iter(og)
    with G.at(0, 0, -.45):
        G.wall((0, 0, LM, bl + .02), og, 'ShopDark', back=-.3)
        for a, b, k, n_, dr in seg_:
            if k == 'glass': o = next(it); G.shopfront(o, n_, door=dr, riser=.12, transom=2.45, mat='ShopDark', lit=a in (5.05, 23.9), depth=4.)
            if k == 'ochre': G.bar(a, .1, b, 2.75, 0, .06, 'PanelOchre', .006); [G.bar(a + .02, z, b - .02, z + .02, .06, .066, 'ShopDark', 0) for z in np.arange(.4, 2.7, .30)]
    G.add([(0, bl, 0), (LM, bl, 0), (LM, bl, -.5), (0, bl, -.5)], [[[3, 2, 1, 0]]], 'Trim')
    for a, b in ((.3, 9.2), (9.9, 18.75), (24.0, 28.6)): G.awning(a, b, bl - .10, .28, .55, .30, 'AwningCream', n=-.1)
    G.bar(9.3, .05, 9.9, 3.5, -.45, .25, 'ShopDark', .01); w0, w1 = V_(1262), V_(1428); G.bar(w0, 0, V_(1300), 5.38, 0, .95, 'PanelRed', .012); G.bar(V_(1391), 0, w1, 5.38, 0, .95, 'PanelRed', .012); G.bar(w0, 2.52, w1, 5.38, 0, .95, 'PanelRed', .012); G.bar(w0 - .06, 5.36, w1 + .06, 5.46, -.02, 1.02, 'Trim', .01); G.bar(V_(1300), 2.62, V_(1394), 4.05, .94, 1.04, 'SignRed', .01); [G.bar(a, z, b, z + .02, .945, .953, 'ShopDark', 0) for a, b, z in ((w0, w1, 4.12), (w0, V_(1300), 2.60), (V_(1391), w1, 2.60))]; [G.bar(u - .012, .0, u + .012, 5.3, .945, .953, 'ShopDark', 0) for u in (V_(1299), V_(1392))]; G.bar(V_(1300), 0, V_(1391), 2.5, .1, .14, 'Glass', 0); [G.bar(u - .04, 0, u + .04, 2.5, .08, .18, 'ShopDark', .005) for u in np.linspace(V_(1303), V_(1388), 4)]
    for u in (V_(1282), V_(1410)): G.bar(u - .14, 2.60, u + .14, 2.68, .95, 1.10, 'Lamp', .01)
    # ---- narrow house at the south end, grey and cream bands
    G.use(X); XL = X.L; k = XL / 6.95; bn = [(336, 377, 0), (427, 468, 0), (512, 553, 1), (598, 641, 1), (685, 727, 0), (773, 814, 0), (858, 902, 0), (945, 987, 1), (1028, 1047, 0)]; os_ = []; wz = [(b0[1], b1[0]) for b0, b1 in zip(bn, bn[1:])]
    for a, b in wz: z0, z1 = Z(b) + .02, Z(a); os_ += [Op((u) * k, z0, w * k, z1 - z0 - .02, reveal=.16) for u, w in ((2.10, 2.36), (5.22, 2.52))]
    G.wall((0, 0, XL, Z(336) - .02), os_ + [Op(XL / 2, .05, XL - .7, 3.35, reveal=.5)], 'Strip', back=-.3); [(G.window(o, 'FrameWhite', leaves=4, bars=(1, 1), transom=o.h * .68, top=(1, 1), curtain=['sheer', 'sides', 'none', 'half'][(i * 3) % 4], depth=1., frame=.05, leaf=.04)) for i, o in enumerate(os_)]
    for a, b, g_ in bn: G.bar(.42 * k, Z(b), XL + .02, Z(a), -.02, .16, 'BandGrey' if g_ else 'Strip', .008); G.bar(.40 * k, Z(a) - .02, XL + .04, Z(a) + .03, -.1, .19, 'Zinc', .003); X.drip(.42, XL, Z(b), .4, .5)
    o = Op(XL / 2, .05, XL - .7, 3.35, reveal=.5); G.shopfront(o, 4, door=2, riser=.4, transom=2.3, mat='ShopDark', depth=3.5); band_blank(G, .1, XL, Z(1093), Z(1043), .05, .35, 'SignBlack'); G.awning(.3, XL, Z(1090), .25, .7, .22, 'AwningGreen', n=.05, scallop=.05); zt = Z(336)
    H = block(X, 0, XL, 0, -9.0, 'nh'); [G.use(f).wall((0, 0 if i == 1 else 19.4, f.L, zt), (), 'WallRear') for i, f in enumerate(H) if i]; flat_roof(G, corners(H), zt - .5, zt, inner='Strip'); Pn = block(X, 2.9 * k, XL - .1, -1.7, -7.5, 'ph'); G.use(Pn[0]); po = Op(Pn[0].L / 2 + .1, zt - .35, 3.0 * k, 1.15, reveal=.12); G.wall((0, zt - .5, Pn[0].L, 28.6), [po], 'Strip'); G.window(po, 'FrameWhite', leaves=4, bars=(1, 1), curtain='none', depth=.8); [G.use(f).wall((0, zt - .5, f.L, 28.6), (), 'WallRear') for f in Pn[1:]]; flat_roof(G, corners(Pn), 28.6); G.use(Pn[0]); [G.bar(u - .12, 27.6, u + .12, 28.5, 0, .35, 'Strip', .02) for u in (.8, 2.0, 3.2)]; G.bar(-.1, 28.5, Pn[0].L + .1, 28.72, -.1, .45, 'SlatBrown', .01); G.use(X); G.put(lathe([(0, 0), (.42, .07), (.55, .22), (.56, .23), (.42, .10), (0, .03)], 22), 'ACWhite', (.5, zt + .8, -1.2), ('u', 65)); G.tube([(.5, zt - .4, -1.4), (.5, zt + .8, -1.3)], .03, 'Steel', 6)
    G.cable([(.35, 21, .05), (.38, 14, .06), (.30, 9, .06), (.5, 5, .1)], .015, .004)
    for i, f in enumerate(B.F):
        if i > 4: rear(G, B, f, zt if i == 5 and 0 else 19.9)
    S.cable = None; G.use(S); G.cable([(U(430), 22, .35), (U(434), 13, .06), (U(452), 7, .06), (U(455), 3.4, .05)], .010, .002); G.cable([(U(631), 9.5, .3), (U(626), 6., .1), (U(628), 3.4, .1)], .012, .003); G.cable([(U(608), 3.0, .1), (U(620), 3.6, .08), (U(632), 3.3, .1), (U(633), 1.8, .1)], .018, .03)
    for u in (.4, 1.2, 9.8): S.mark('stain', u, 0, .8, 3.0, (.62, .55, .42), .5)
    return finish_up(G, '28')

# ================================================================== Red Cross corner building: one continuous front over two mapped parts (ways 699116841 and 162570014). Photos: magheru_north/14 (east end), 13 (south front, oblique), square_views/02 (south front, oblique)
RCOUT = [(-77.68, -87.93), (-39.08, -77.55), (-37.25, -74.01), (-40.77, -64.25), (-48.30, -66.70), (-48.33, -70.65), (-54.62, -72.27), (-55.49, -69.25), (-64.83, -71.62), (-64.56, -73.46), (-67.14, -73.29), (-70.15, -73.77), (-70.21, -69.99), (-73.74, -69.66), (-74.08, -71.78), (-78.76, -72.01), (-80.23, -84.26)]
def redcross():
    K.clear(); common((.54, .485, .42)); F, m = K.finish, K.material; T = 'Trim'
    F('Wall', 'render_coarse', (.575, .515, .445), soot=.5, streaks=1.2, plinth=0, patches=.5, crack=.35, seed=61, atlas=(4096, 4096)); F('Trim', 'limestone', (.665, .60, .52), soot=.55, streaks=1.2, plinth=0, crack=.25, seed=62, atlas=(4096, 4096)); F('Base', 'render_smooth', (.76, .69, .59), soot=.35, streaks=.7, plinth=.9, damp=.5, patches=.3, seed=63, atlas=(4096, 2048)); F('WallRear', 'render_smooth', (.62, .58, .51), soot=.5, streaks=.8, plinth=1., patches=1., flake=.02, seed=64, normal=False, atlas=(4096, 2048))
    m('Carved', 'limestone', (.47, .42, .36)); m('CanopyWhite', color=(.82, .81, .78), rough=.45); m('PaintCream', 'render_smooth', (.86, .82, .74), res=1024); m('Ribbed', color=(.80, .77, .70), rough=.6); m('PlinthGrey', 'concrete', (.37, .375, .38)); m('PanelWhite', color=(.82, .81, .78), rough=.5); m('SignRed', color=(.62, .05, .05), rough=.4); m('Flag', color=(.80, .74, .70), rough=.9, two=True)
    B = K.Building([699116841, 162570014], RCOUT, 17.7, CITY); S, CH, E = B.F[:3]; print('rc', [round(f.L, 2) for f in B.F]); G = K.Geo('magheru_redcross', B, seed=61); LS = S.L; PJ = .45; xs = [(0, 0), (17, 0), (17, PJ), (21.6, PJ), (21.6, 0), (LS, 0)]; ss = [seg(S, a, b, 'rs%d' % i) for i, (a, b) in enumerate(zip(xs, xs[1:]))]; s1, j1, pb, j2, s2 = ss; fr = mitre(ss + [CH, E]); fr[0].m0 = 0.; E.m1 = 0.
    FL = [(4.82, 1.90), (8.15, 1.95), (11.18, 1.75)]; zc = 14.22
    def fluted(u0, u1, z0, z1, n=0., d=.10, mat=T, p=.125):
        G.bar(u0, z0, u1, z1, n - .02, n + d * .5, mat, .008); k = max(2, round((u1 - u0 - .10) / p)); w = (u1 - u0 - .10) / k; G.put(moved(lathe([(w * .36, 0), (w * .36, z1 - z0 - .34)], 8), (0, 0, 0)), mat, [(u0 + .05 + w * (i + .5), z0 + .16, n + d * .5) for i in range(k)]); G.bar(u0 - .03, z0, u1 + .03, z0 + .16, n - .02, n + d + .03, mat, .012); G.bar(u0 - .02, z1 - .18, u1 + .02, z1, n - .02, n + d + .03, mat, .012)
    def capital(u, z0, z1, w, n=0.):       # leafy head of a giant pilaster
        G.bar(u - w * .42, z0, u + w * .42, z1, n - .02, n + .12, T, .01); [G.bar(u - w * .5, z, u + w * .5, z + .07, n - .02, n + .19, T, .012) for z in (z0 - .04,)]; G.bar(u - w * .60, z1 - .12, u + w * .60, z1, n - .02, n + .30, T, .015); leaves(G, u - w * .52, z0 + .02, u + w * .52, z1 - .10, n + .12, .26, T, 1.5); leaves(G, u - w * .56, z1 - .55, u + w * .56, z1 - .12, n + .20, .22, T, 1.2)
    def basket(u, z, w=1.55, d=.46):       # small bowed iron balcony on a moulded slab
        t = np.linspace(0, math.pi, 13); path = np.c_[u - w / 2 * np.cos(t), np.clip(d * 1.25 * np.sin(t), 0, d)]; V, Fc = K.loft([np.c_[p_[:, 0], np.full(13, zz), p_[:, 1]] for p_, zz in ((path * [1, .55] + [0, 0], z - .20), (path * [1, .9], z - .10), (path, z - .06), (path, z))], closed=False, caps=False); G.add(V, Fc, T); G.add(V, K._flip(Fc), T); cp = np.c_[path[:, 0], np.full(13, z), path[:, 1]]; tt = K.tess(path); G.add(cp, [tt, tt[:, ::-1]], T); q_ = cp - [0, .2, 0]; q_[:, 2] *= .55; G.add(q_, [tt, tt[:, ::-1]], T)
        o_ = K.TAU; sc = lambda x, zz, r_, s: K.spiral(x, zz, r_, .012, 0 if s > 0 else 180, s * 1.3, 14); G.railing([tuple(p_ * [1, .97]) for p_ in path], z, .82, dict(module=.24, strokes=[([(0, .04), (.0, .80)], .013), (sc(.12, .24, .09, 1), .010), (sc(.12, .56, .09, -1), .010), ([(.12, .33), (.12, .47)], .010)], rails=(.05, .70, .82)), posts=None)
    def panel(u, z0, z1, w, n=0.): G.sweep(rect(u - w / 2, z0, u + w / 2, z1), [(0, n), (0, n + .03), (.05, n + .045), (.07, n)], T, closed=True)
    def bay(f, u, w=1.15, balc=True, n=0., acs=(), i=0):       # everything belonging to one window column
        r = []
        for k, (z, h) in enumerate(FL):
            o = Op(u, z, w, h, reveal=.20); r.append((o, k))
        return r
    axS = {s1: [(3.25, 1)] + [(8.25, 2), (11.75, 2), (15.25, 2)], pb: [(2.3, 3)], s2: [(LS - 21.6 - x, 4) for x in (14.3, 10.5, 6.7, 2.9)], CH: [(CH.L / 2, 5)], E: [(E.L - x, 6) for x in (8.80, 7.00, 5.20, 3.42, 1.62)]}; cnt = 0
    for f, ax in axS.items():
        G.use(f); LL = f.L; todo = [(o, k, kd, u) for u, kd in ax for o, k in bay(f, u, {5: 1.6, 6: 1.02}.get(kd, 1.18))]; G.wall((0, 3.60, LL, zc + .1), [t[0] for t in todo], 'Wall')
        for o, k, kd, u in todo:
            cnt += 1; a = o.w / 2; G.window(o, 'FrameWhite', leaves=2 if o.w < 1.5 else 3, bars=(1, 1), transom=o.h * .70, top=(1, 1), curtain=['sheer', 'none', 'blind', 'sides', 'half'][(cnt * 3) % 5], open=(0, 28) if cnt % 11 == 3 else 0, depth=1., dirty=.12)
            G.sweep([(u + a, o.z), (u + a, o.z + o.h), (u - a, o.z + o.h), (u - a, o.z)], [(0, 0), (0, .03), (.03, .05), (.10, .05), (.12, .02), (.14, .02), (.14, 0)], T)
            G.run(u - a - .14, u + a + .14, o.z - .13, [(0, 0), (.05, .01), (.07, .05), (.12, .07), (.12, .12), (-.14, .15)], T, drip=1.3)
            if k < 2: panel(u, o.z + o.h + .32, FL[k + 1][0] - .26, o.w + .10)
            if k == 2 and kd != 6 or (k == 2 and u in (ax[0][0], ax[-1][0], ax[2][0] if len(ax) > 2 else -1)): basket(u, o.z - .04, o.w + .42, .44)
            if k == 1 and kd == 2: G.railing([(u - a - .10, .12), (u + a + .10, .12)], o.z - .02, .30, pickets(.30, .10, .011), posts=None)
        # carved frieze over the windows, giant pilasters between the axes
        cuts = sorted(u for u, _ in ax); w_ = {5: 2.2, 6: 1.20}
        for u, kd in ax: ww = w_.get(kd, 1.85); G.bar(u - ww / 2, 13.06, u + ww / 2, zc, -.02, .02, 'Carved', .006); leaves(G, u - ww / 2 + .03, 13.10, u + ww / 2 - .03, zc - .02, .015, .24, 'Carved', 2.2); panel(u, 13.06, zc - .02, ww); G.bar(u - ww / 2 - .05, 12.98, u + ww / 2 + .05, 13.05, -.02, .09, T, .01)
        if f is s1:
            for u in (6.5, 10., 13.5, 16.62): w = .82 if u < 16 else .62; G.bar(u - w / 2, 4.62, u + w / 2, 12.92, -.02, .13, T, .02); capital(u, 12.92, zc, w); [G.bar(u + s * w * .33 - .02, 4.9, u + s * w * .33 + .02, 12.6, .12, .145, T, .004) for s in (-1, 1)]
            for a, b in ((.05, .75), (.85, 1.55), (1.65, 2.2), (4.3, 4.85), (4.95, 5.65)): fluted(a, b, 3.98, zc)
        elif f is pb:
            for a, b in ((.03, .62), (.70, 1.22), (LL - 1.22, LL - .70), (LL - .62, LL - .03)): fluted(a, b, 3.98, zc)
        elif f is s2:
            fluted(.10, .85, 3.98, zc); fluted(.95, 1.70, 3.98, zc); mids = [(p + q) / 2 for p, q in zip(cuts, cuts[1:])]; [fluted(u + s * .42 - .36, u + s * .42 + .36, 3.98, zc) for u in mids for s in (-1, 1)]; fluted(LL - 1.35, LL - .75, 3.98, zc); fluted(LL - .68, LL - .06, 3.98, zc)
        elif f is CH: [fluted(a, b, 3.98, zc) for a, b in ((.06, .72), (LL - .72, LL - .06))]
        else: fluted(.08, .85, 3.98, zc); fluted(LL - .92, LL - .10, 3.98, 11.9); capital(LL - .51, 12.0, zc, .75); [fluted((p + q) / 2 - .15, (p + q) / 2 + .15, 3.98, 12.9) for p, q in zip(cuts, cuts[1:])]
    for f in (j1, j2): G.use(f).wall((0, 0, f.L, zc + .1), (), 'Wall')
    # ledge over the ground floor, white canopy over the middle of the south front, main cornice with coffered soffit blocks
    wrapc(G, fr, 3.62, A([(0, 0), (.42, .02), (.46, .05), (.46, .16), (.50, .18), (.50, .24), (.10, .34), (.06, .40), (0, .42)]), T, first='return', drip=1.2)
    wrapc(G, fr, zc, A([(0, 0), (.06, 0), (.07, .08), (.14, .10), (.14, .22), (.22, .30), (.26, .30), (.26, .34), (.95, .38), (.95, .44), (.98, .46), (.98, .62), (1.03, .66), (1.10, .82), (1.12, .84), (1.12, .92), (.10, 1.06), (-.1, 1.08)]), T, first='return', drip=1.); wrapc(G, fr, zc + .93, A([(1.14, 0), (1.14, .02), (.05, .17), (0, .17)]), 'Zinc', closed=False, drip=0)
    for f in fr:
        G.use(f); k = max(1, round(f.L / .82))
        if f.L > 1: G.put(box(.22, .16, .62, .015), T, [(f.L * (i + .5) / k, zc + .30, .57) for i in range(k)])
    G.use(S); G.bar(6.0, 3.70, 21.7, 4.62, .3, 1.55, 'CanopyWhite', .02); G.bar(5.98, 4.60, 21.72, 4.66, .2, 1.58, 'Zinc', .006); [G.bar(u - .01, 3.72, u + .01, 4.60, 1.545, 1.555, 'Ribbed', 0) for u in np.arange(8, 21.7, 1.95)]; G.bar(6.1, 3.62, 21.6, 3.72, .1, 1.45, 'PaintCream', .01); G.put(lathe([(0, 0), (.09, 0), (.07, -.03), (0, -.03)], 14), 'Lamp', [(u, 3.62, .9) for u in np.arange(7.5, 21.5, 2.3)])
    for c in (8.25, 11.75, 15.25):       # sloping poles with furled plain cloth over the canopy
        for i in range(4):
            u = c - .75 + .5 * i; p0, p1 = A([u, 4.70, .10]), A([u - .15, 6.55, 1.15]); G.tube([p0, p1], .018, 'Steel', 6); t = np.linspace(.42, .98, 7); q = p0 + (p1 - p0) * t[:, None] + np.c_[.02 * np.sin(t * 20 + i), -.05 - .05 * np.sin(t * 9), 0 * t]; G.add(*tube(q, [.02, .06, .075, .08, .07, .055, .02], 7), 'Flag')
    # attic: parapet with pierced panels between small gabled blocks, chimney wall behind; curved pediment over the corner
    AZ = zc + 1.08; top = AZ + 1.02
    def pierced(f, u0, u1, z0, z1, n=-.10):
        G.use(f); r = .105; nx = max(2, int((u1 - u0 - .3) / .34)); nz = max(2, int((z1 - z0 - .24) / .30)); cu_ = (u0 + u1) / 2; ho = [Op(cu_ + (i - (nx - 1) / 2) * .34, (z0 + z1) / 2 + (j - (nz - 1) / 2) * .30 - r, 2 * r, 2 * r, 'circle', reveal=.08) for i in range(nx) for j in range(nz)]; G.wall((u0, z0, u1, z1), ho, T, n=n, back=n - .02); G.add([(u0, z0, n - .085), (u1, z0, n - .085), (u1, z1, n - .085), (u0, z1, n - .085)], [[[0, 1, 2, 3]]], 'Dark'); G.sweep(rect(u0, z0, u1, z1), [(0, n), (0, n + .05), (.05, n + .06), (.07, n)], T, closed=True)
    def attic(f, blocks_):
        G.use(f); LL = f.L; G.wall((0, zc + .9, LL, top), (), T, n=-.14); G.bar(0, top - .02, LL, top + .10, -.40, -.04, T, .015); x = .15
        for c, w, g_ in sorted(blocks_) + [(LL + .1, 0, 0)]:
            e = c - w / 2 - .06
            while x < e - .9: y = min(e, x + 2.4); pierced(f, x + .06, y - .06, AZ + .16, top - .10); x = y
            x = max(x, c + w / 2 + .06)
            if w:
                G.use(f); h = top + (.55 if g_ else .32); pts = [(c - w / 2, AZ - .1), (c + w / 2, AZ - .1), (c + w / 2, top + .16)] + ([(c, h)] if g_ else [(c + w / 2, h), (c - w / 2, h)]) + [(c - w / 2, top + .16)]; G.plate(pts, -.40, .02, T)
                if g_: G.sweep([(c + w / 2 + .06, top + .16), (c, h + .03), (c - w / 2 - .06, top + .16)], [(0, -.40), (0, .07), (.07, .10), (.10, .10), (.11, -.40)], T); G.put(lathe([(0, .05), (.16, .04), (.20, 0)], 18), T, (c, top + .02, .02), ('u', 90))
                else: G.bar(c - w / 2 - .06, h - .02, c + w / 2 + .06, h + .09, -.45, .08, T, .012); pierced(f, c - w / 2 + .12, c + w / 2 - .12, AZ + .20, top + .12, .03)
    attic(s1, [(3.25, 2.4, 0), (8.25, 1.5, 1), (15.25, 1.5, 1), (11.75, 1.5, 1)]); attic(pb, [(2.3, 3.6, 0)]); attic(s2, [(LS - 21.6 - 10.5, 2.4, 0), (LS - 21.6 - 2.9, 1.5, 1)]); attic(E, [(5.19, 2.6, 0)]); [G.use(f).wall((0, zc + .9, f.L, top), (), T, n=-.14) for f in (j1, j2)]
    G.use(CH); LL = CH.L; ar = K.arc_path(LL / 2, top + .55, LL - .5, 1.05, 24); G.plate(np.r_[[(.1, zc + 1.), (LL - .1, zc + 1.), (LL - .1, top + .55)], ar, [(.1, top + .55)]], -.55, -.05, T); G.sweep(np.r_[[(LL + .05, top + .55), (LL - .25, top + .55)], ar, [(.25, top + .55), (-.05, top + .55)]], [(0, -.55), (0, .02), (.05, .05), (.07, .14), (.14, .18), (.17, .18), (.19, -.55)], T)
    oc = A([(LL / 2 + .74 * math.cos(math.pi / 8 + i * math.pi / 4), AZ + 1.02 + .74 * math.sin(math.pi / 8 + i * math.pi / 4)) for i in range(8)]); G.sweep(oc, [(0, -.05), (0, .06), (.05, .09), (.12, .09), (.15, .03), (.15, -.05)], T, closed=True); G.plate(oc, -.05, -.02, 'PanelWhite'); swag(G, LL / 2 - 1.55, LL / 2 - .95, AZ + 1.0, .25, .10, -.05, T); swag(G, LL / 2 + .95, LL / 2 + 1.55, AZ + 1.0, .25, .10, -.05, T)
    # ground floor. East side from photo 14 (px measured from the joint with no. 41), the south side follows the axes above with openings of the size seen in the oblique photos
    G.use(E); LE = E.L; e1, g1 = shop(G, LE - 5.32, LE - 2.16, .82, 3.0, 2, None, riser=.02, mat='FrameWhite', lit=True, depth=4.); e2 = Op(LE - 1.35, .05, .92, 2.22, reveal=.16); e3, g3 = shop(G, .8, LE - 6.1, .82, 3.0, 2, None, riser=.02, mat='FrameWhite'); G.wall((0, 0, LE, 3.64), [e1, e2, e3], 'Base'); g1(); g3(); G.door(e2, 'FrameWhite', leaves=1, panels=(.22, .78), glazed=1, step_mat='PlinthGrey'); G.sweep([(LE - 1.35 + .46, .05), (LE - 1.35 + .46, 2.27), (LE - 1.35 - .46, 2.27), (LE - 1.35 - .46, .05)], [(0, 0), (0, .05), (.05, .07), (.18, .07), (.20, .04), (.22, 0)], 'PaintCream'); G.run(LE - 2.08, LE - .62, 2.46, [(0, 0), (.05, .02), (.07, .10), (.14, .13), (.14, .18), (0, .22)], 'PaintCream', drip=.4)
    for a, b in ((LE - 2.1, LE - 1.96), (LE - .70, LE - .1), (LE - 6.0, LE - 5.4), (.1, .7)): [G.bar(x, .74, x + .045, 1.38, 0, .02, 'Ribbed', .004) for x in np.arange(a, b, .065)]; G.bar(a, 1.38, b + .03, 1.43, 0, .035, 'Ribbed', .004)
    [G.bar(a, .02, b, .74, 0, .03, 'PlinthGrey', .006) for a, b in ((0, LE - 1.95), (LE - .76, LE))]; G.bar(LE - 2.42, 2.35, LE - 1.92, 3.10, .02, .55, 'SignRed', .02); G.ac_unit(LE - .70, 2.62, .02, w=.80, h=.52); G.bar(LE - 1.62, 3.02, LE - 1.40, 3.24, 0, .08, 'ACWhite', .01); G.downpipe(LE - .06, .1, zc, .14, .06, 'Zinc'); G.cable([(LE - 2.4, 3.48, .06), (LE - 1.4, 3.40, .07), (LE - .3, 3.45, .06), (LE - .12, 3.0, .08), (LE - .1, 2.2, .08)], .016, .06); G.cable([(0, 3.52, .05), (4, 3.45, .06), (8, 3.5, .06)], .013, .05)
    c1, h1 = shop(G, .55, CH.L - .55, .05, 2.95, 3, 1, riser=.02, transom=2.2, mat='FrameWhite'); G.use(CH).wall((0, 0, CH.L, 3.64), [c1], 'Base'); h1(); G.bar(.4, 3.05, CH.L - .4, 3.52, 0, .10, 'PanelWhite', .01)
    k = 0
    for f, ax in list(axS.items())[:3]:
        G.use(f); os_ = []; fn = []
        for u, kd in ax:
            for du in ((-1.02, 1.02) if kd == 1 else (0,)):
                k += 1; dr = kd in (2, 3) and k % 2 == 0
                if dr: o = Op(u + du, .05, 1.55, 2.85, reveal=.28); fn.append((o, 'd'))
                else: o = Op(u + du, .85, 1.45 if kd == 1 else 1.95, 2.10, reveal=.24); fn.append((o, 's'))
                os_.append(o)
        G.wall((0, 0, f.L, 3.64), os_, 'Base')
        for i, (o, q) in enumerate(fn):
            if q == 'd': G.door(o, 'ShopFrame', leaves=2, panels=(.28, .72), glazed=1, transom=2.15, step_mat='PlinthGrey')
            else: G.shopfront(o, 2, riser=.02, mat='FrameWhite' if i % 3 else 'ShopFrame', depth=2.5, lit=i % 4 == 1); G.run(o.u - o.w / 2 - .08, o.u + o.w / 2 + .08, o.z - .07, [(0, 0), (.08, .01), (.08, .05), (-.12, .08)], T, drip=1.)
            G.sweep([(o.u + o.w / 2, o.z), (o.u + o.w / 2, o.z + o.h), (o.u - o.w / 2, o.z + o.h), (o.u - o.w / 2, o.z)], [(0, 0), (0, .03), (.12, .03), (.14, 0)], 'PaintCream')
        x = 0.
        for o in sorted([o for o in os_ if o.z < .5], key=lambda o: o.u) + [None]: e = o.u - o.w / 2 if o else f.L; G.bar(x, .02, e, .62, 0, .04, 'PlinthGrey', .008); x = o.u + o.w / 2 if o else x
    G.use(S); G.ac_unit(23.6, 2.55, .02, w=.85, h=.60); G.put(lathe([(0, .05), (.30, .05), (.32, .03), (.32, -.03), (.30, -.05), (0, -.05)], 26), 'PanelWhite', (13.45, 2.95, .55), ('n', 90)); G.bar(13.43, 2.93, 13.47, 2.97, 0, .30, 'Iron', .004); G.bar(17.6, 3.02, 21.1, 3.50, PJ, PJ + .12, 'PanelWhite', .01)
    for u, z, n in ((7.35, 7.35, .0), (10.85, 7.35, 0), (14.4, 7.35, 0), (24.6, 7.35, .0), (31.0, 4.75, .0), (26.2, 7.4, 0), (33.9, 7.4, 0), (17.9, 7.35, PJ)): G.ac_unit(u, z, n + .02, w=.72, h=.52)
    # other sides, roof, chimney wall next to no. 41
    for i, f in enumerate(B.F):
        if i > 2: rear(G, B, f, 14.9, first=1.1, pitch=3.3, blank=None)
    flat_roof(G, B.p, 14.8, None); G.use(S); G.add([(0, 14.8, -.40), (LS, 14.8, -.40), (LS, top, -.40), (0, top, -.40)], [[[3, 2, 1, 0]]], 'WallRear'); G.use(E); G.add([(0, 14.8, -.40), (LE, 14.8, -.40), (LE, top, -.40), (0, top, -.40)], [[[3, 2, 1, 0]]], 'WallRear'); G.bar(LE - .45, 14.6, LE + .0, 17.3, -4.2, -.9, 'WallRear', .02); G.bar(LE - .52, 17.28, LE + .07, 17.42, -4.3, -.8, 'Concrete', .01); G.put(lathe([(.11, 0), (.11, .45), (.09, .45)], 12), 'Concrete', [(LE - .22, 17.4, -1.4 - .55 * i) for i in range(5)])
    pl = B.inset(3.2) if hasattr(B, 'inset') else K.inset(B.p, 3.2)
    G.use(S); [G.put(lathe([(0, 0), (.42, .07), (.55, .22), (.56, .23), (.42, .10), (0, .03)], 22), 'ACWhite', (u, 16.9, -1.8), ('u', 65)) for u in (18.6, 5.2)]; [G.tube([(u, 14.8, -2.), (u, 16.9, -1.9)], .03, 'Steel', 6) for u in (18.6, 5.2)]
    for f in fr:
        if f.L > 1:
            for u in np.arange(.4, f.L, .8): f.mark('stain', u, G.rng.uniform(4.2, 10.5), G.rng.uniform(.3, .8), G.rng.uniform(1.2, 3.), None, .6)
            for u in np.arange(.9, f.L, 2.1): f.mark('clean', u, G.rng.uniform(5., 11.), .14, G.rng.uniform(1.2, 2.6), (.74, .68, .60), .55)
    for f, u, w, h, c in ((S, 27.4, 1.2, .8, (.12, .12, .14)), (S, 35.2, .9, .7, (.35, .12, .14)), (E, 4.9, .6, .5, (.15, .2, .35))): f.mark('scribble', u, 1.0, w, h, c, .8, on='Base')
    return finish_up(G, 'redcross')

# ================================================================== placement list for the game (written last, after all exports)
def write_json():
    N, Q, PU = 'refs/magheru_north/', 'refs/square_views/', 'measuring only, no photo pixels in any texture'; Z = 'Expect about 5 percent error. '
    I = [
     ('41', [162570022], (-50.215, -58.293), 12.4, 15.5, 'Measured from one nearly frontal photo at 62 px per metre, scaled with the width of the front (18.5 m) and checked against people and doors: main cornice top 12.4 m, middle mansard 13.9 m, turret caps 15.5 m. ' + Z,
      ['Magheru front: both three-sided bays, all windows, label mouldings, sill courses, frieze, cornice, attic, dormers, turret roofs, chimney positions (photo 14)', 'Balconies, downpipes, loose dark pipes, green safety net, air conditioners, shop openings and sign bands (photo 14)'],
      ['Where the mapped outline of nos. 41-43 divides: 18.5 m from the south end (two photos give 18.0 to 18.5 m)', 'Depth of the bays 0.92 m, depth of balconies and cornice', 'Ironwork pattern of the balcony, seen only from the front'],
      ['Back and court walls, depth of the roof behind the front, flat rear roof', 'Shop interiors and rooms, panels hidden by the banner on the first-floor balcony (left blank)'], ['14.jpg'], ['02.jpg']),
     ('43', [162570022], (-62.553, -45.670), 30.95, None, 'Estimated: storey height 2.98 m measured up to 21 m in photo 14, the floors above that are outside every picture. Ground floor, mezzanine and seven rows to 28.3 m plus one set-back storey. Could be wrong by one storey. The lower west wing is set to 18.6 m because photo 14 shows only sky behind no. 41.',
      ['Southern 6 m of the Magheru front up to 21 m: parapet bands, slanted start of the balconies, window strip, glazed loggias, shop front, air conditioners (photo 14)', 'South wall above no. 41 with its column of small open landings (square view 02, oblique)'],
      ['Total height and number of upper floors', 'Depth of the tall part, 8.2 m, from the visible width of the south wall', 'Balcony depth 1.0 m', 'Position of the column of landings on the south wall, 5 m behind the front'],
      ['Magheru front north of the first 6 m: same bands continued, window rhythm invented', 'Rounded north-east corner and the whole north side', 'Set-back top storey, west wing and its height, back walls, shops beyond the first two'], ['14.jpg'], ['02.jpg']),
     ('35', [162570236], (-42.745, -106.22), 23.95, 27.0, 'Measured from a frontal photo at about 45 px per metre, scaled with the mapped width 29.45 m: main cornice top 23.95 m, centre attic 27.0 m, side attics 26.2 m (corrected for the strip that the cornice hides from the street). The aerial reaches 31.4 m. ' + Z,
      ['Whole Magheru front: every opening, blind, loggia, railing, air conditioner, repair patch, canopy, shop opening, attic and roof terrace (photo 13)', 'Colours of render, cornice and stone'],
      ['Loggia depth 1.35 m, canopy projection 1.3 m, set-back of the attics', 'Height of the photo is slightly stretched, corrected by about 4 percent'],
      ['Long side to Strada Biserica Amzei: only its first metre is visible, the front pattern is repeated on it', 'Shops of that side, back walls, roof behind the terraces, rooms'], ['13.jpg', '07.jpg'], ['02.jpg']),
     ('33', [1225416811], (-28.39, -136.48), 23.75, 28.45, 'Measured from the two photos that show its end bays, same scale as no. 35 next to it: eaves 23.75 m, roof ridge about 28.1 m after correcting for its set-back. ' + Z,
      ['North end bay: entrance arch, all window heights, balcony on stepped brackets, slotted parapets, twin arched windows, cove, diamond slates, dormer (photo 13)', 'South end bay: same system with a shop opening (photo 07)'],
      ['Projections of balcony and eaves, slope and depth of the roof', 'Dormer hood shape'],
      ['The middle 25 m of the front is in no photo: six axes repeated from the end bays between slightly projecting piers', 'Three middle dormers, shops of the middle, back wings (21 m), chimney'], ['13.jpg', '07.jpg'], []),
     ('28', [283091435], (50.14, -158.685), 23.18, 28.72, 'Measured from a frontal photo at 33.2 px per metre, scaled with the mapped width of 46 m: main parapet 21.5 m, roof storey 23.2 m, fin tower 25.4 m, narrow south house 26.2 m, its penthouse 28.7 m. ' + Z,
      ['Magheru front: parapet bands, round columns, windows, nine fins, carved panels, arches, red portal, awnings (photos 06, 05, 04)', 'Narrow banded house at the south end, mapped in the same outline (photo 06)'],
      ['Depth of the loggias 0.8 m, of the fins 0.6 m, of the roof storeys', 'Joint between the finned part and the main block: 1.2 m from the step in the map'],
      ['Inner leaves of the two ground-floor arches (partly hidden by trees and a kiosk)', 'All back and court walls, roof surfaces, shop interiors'], ['06.jpg', '05.jpg', '04.jpg'], []),
     ('redcross', [699116841, 162570014], (-58.74, -76.09), 15.15, 18.0, 'East end measured in photo 14 at 62 px per metre: ledge 3.65 m, cornice top 15.15 m, attic 16.4 m, corner pediment about 18 m. The 17.7 m in the city data fits. ' + Z,
      ['North end of the Magheru side: ledge, pilasters, frieze, cornice, shop window, door, wall panels (photo 14)', 'Order of the parts of the south front from west to east: fluted pavilion, three bays with leafy capitals and balconies over a white canopy, projecting bay, darker bays, corner with pediment and octagonal shield (photo 13, square view 02)'],
      ['All widths along the south front, read from oblique photos: up to 0.7 m off', 'Attic blocks and pierced panels, corner pediment', 'Window spacing on the Magheru side, seen faintly through the banner'],
      ['The part of the Magheru side behind the large advert (left out)', 'Ground-floor openings of the south front, corner shop, back and court walls, roof', 'Shield left blank, signs left blank'], ['14.jpg', '13.jpg'], ['02.jpg'])]
    L = []
    for k, ids, (x, y), h, ht, basis, me, es, gu, n, q in I:
        d = dict(name=FILES[k], glb='import/buildings/%s.glb' % FILES[k], osm_ids=ids if k != '43' else [], x=x, y=y, z=0.0, rotation=0, height_m=h)
        if ht: d['height_to_highest_roof_m'] = ht
        d.update(height_basis=basis, measured=me, estimated=es, guessed=gu)
        if k == '43': d['note'] = 'Stands on the north part of way 162570022, which is listed under magheru_41. Load both: that outline holds two buildings.'
        if k == 'redcross': d['note'] = 'Replaces two mapped outlines that form one front.'
        if k == '28': d['note'] = 'The outline also holds the narrow house at the south end, which is part of this file.'
        d.update(photos=[N + p for p in n] + [Q + p for p in q], photo_use=PU); assert os.path.exists(os.path.join(ROOT, d['glb'])), d['glb']; assert all(os.path.exists(os.path.join(ROOT, p)) for p in d['photos']); L.append(d)
    with open(os.path.join(OUT, 'magheru.json'), 'w') as f: json.dump(L, f, indent=1, ensure_ascii=False)
    print('JSON', len(L))

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; fn = {'41': 'no41', '43': 'no43', '35': 'no35', '33': 'no33', '28': 'no28', 'redcross': 'redcross'}; done = [globals()[fn[k]]() for k in fn if k in a]
    if 'check' in a: [K.check(p) for p in done or [os.path.join(OUT, n + '.glb') for n in FILES.values()]]
    if 'json' in a: write_json()
