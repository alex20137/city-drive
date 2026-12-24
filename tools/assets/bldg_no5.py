"""Piata Romana 5 (Casa Gheorghe Petrascu) and Bulevardul Lascar Catargiu 1, built with bldg_kit.
Run:  Blender -b -P tools/assets/bldg_no5.py -- [petrascu] [catargiu1] [json] [check]
Sizes come from photos whose cameras were solved against the mapped footprints; the lists at the end say what is measured, estimated or guessed."""
import os, sys, json, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bldg_kit as K, numpy as np
A = np.array; ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(ROOT, 'import', 'buildings')
DRAFT = bool(os.environ.get('BLDG_DRAFT')); OUTG = os.environ.get('BLDG_SCRATCH', OUT) if DRAFT else OUT
nv = lambda deg: A([math.sin(math.radians(deg)), math.cos(math.radians(deg))])     # outward normal from a compass bearing
dv = lambda n: A([-n[1], n[0]])                                                     # direction of u for that normal

_bm = K._bmat
def _matte(name, atlas=None):
    """Roof sheet and pipes here are painted or dull: replace the metal map by a low constant."""
    m = _bm(name, atlas)
    if name in ('RoofGrey', 'RoofBlue', 'Zinc', 'GutterDark'):
        b = m.node_tree.nodes['Principled BSDF'].inputs['Metallic']
        for l in list(b.links): m.node_tree.links.remove(l)
        b.default_value = .12
    return m
K._bmat = _matte

# ================================================================= own builders
def arch(u, spring, r, z0, k=28):
    """Open path: right jamb foot, over a round arch, left jamb foot."""
    a = np.linspace(0, math.pi, k + 1); return np.r_[[(u + r, z0)], np.c_[u + r * np.cos(a), spring + r * np.sin(a)], [(u - r, z0)]]
def resample(P, step):
    P = A(P, float); l = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; t = np.linspace(0, l[-1], max(2, int(l[-1] / step)) + 1); return np.c_[np.interp(t, l, P[:, 0]), np.interp(t, l, P[:, 1])], t
def two(G, V, mat):
    """Quad seen from both sides. The back lies 6 mm behind the front, because the exporter drops faces that share all corners."""
    V = A(V, float); N = np.cross(V[2] - V[0], V[3] - V[1]); N /= np.linalg.norm(N); G.add(V + N * .003, [[[0, 1, 2, 3]]], mat); G.add(V - N * .003, [[[3, 2, 1, 0]]], mat)
def knot(G, path, w, n, mat, per=.27, r=.021):
    """Interlace band traced from the close-up photo: per motif an outer ring, an inner four-looped knot, a centre cross and corner loops linking to the next motif."""
    Q, t = resample(path, .02); d = np.gradient(Q, axis=0); d /= np.hypot(*d.T)[:, None]; o = np.c_[d[:, 1], -d[:, 0]]; L = t[-1]; a = w / 2; m = max(1, round(L / (a * 2.10))); p = L / m; ky = p / 2.10; rr = a * .116
    k = 26 if w > .2 else 18; q = np.linspace(0, math.tau, k, endpoint=False); c45 = math.sqrt(.5); hyp = lambda b, c, sx, sy: np.c_[sx * c45 * ((b * np.cos(q) + c * np.cos(3 * q)) - (b * np.sin(q) - c * np.sin(3 * q))), sy * c45 * ((b * np.cos(q) + c * np.cos(3 * q)) + (b * np.sin(q) - c * np.sin(3 * q)))]
    ring = np.c_[.93 * np.cos(q), .90 * np.sin(q)]; small = np.c_[.42 * np.cos(q), .62 * np.sin(q)]; cur = [(ring, 0., 6, 0.), (small, 0., 4, .8), (hyp(.42, .30, 1, 1), 0., 8, 0.), (np.c_[.90 * np.sin(q), .56 * np.sin(2 * q)], 1.05, 5, 1.)]
    prof = A([(-1, -.15), (-.62, .72), (.62, .72), (1, -.15)]) * rr
    for C, off, wv, ph in cur:
        T = np.roll(C, -1, 0) - np.roll(C, 1, 0); T /= np.hypot(*T.T)[:, None]; N = np.c_[T[:, 1], -T[:, 0]]; h = rr * (.55 + .50 * np.sin(wv * q + ph)); V, F = [], []
        for i in range(m if off == 0 else m - 1):
            for x, y in prof:
                X = C + N * (x / a); S = p * (i + .5) + (X[:, 1] + off) * ky; e = X[:, 0] * a; B = np.c_[np.interp(S, t, Q[:, 0]), np.interp(S, t, Q[:, 1])] + np.c_[np.interp(S, t, o[:, 0]), np.interp(S, t, o[:, 1])] * e[:, None]; V.append(np.c_[B, n + h + y])
        V = np.concatenate(V) if V else np.zeros((0, 3)); M = len(V) // (4 * k); i, j, g = np.meshgrid(np.arange(M), np.arange(3), np.arange(k), indexing='ij'); i, j, g = i.ravel(), j.ravel(), g.ravel(); I = lambda j_, g_: i * 4 * k + j_ * k + g_ % k
        if not M: continue
        F = np.c_[I(j, g), I(j + 1, g), I(j + 1, g + 1), I(j, g + 1)]; P = V[F]; z = np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1])[:, 2]; mid = j == 1; F = F if z[mid].sum() > 0 else F[:, ::-1]; G.add(V, [F], mat)
def twisted(r, h, turns, k=28, m=44, lobes=6, amp=.16):
    """Shaft with a spiral relief."""
    a = np.arange(k) / k * math.tau; R = []
    for z in np.linspace(0, 1, m): q = r * (1 - amp * .5 + amp * np.abs(np.sin((a * lobes + z * turns * math.tau * lobes) / 2)) ** .6 * 1.0 - amp * .5); R.append(np.c_[q * np.sin(a), np.full(k, z * h), q * np.cos(a)])
    return K.loft(np.stack(R))
def studs(G, pts, n, r, mat): G.put(K.lathe([(r, 0), (r, .012), (r * .86, .022), (r * .55, r * .75), (0, r * .95)], 12), mat, [(u, z, n) for u, z in pts], ('u', 90))
def star(u, z, r, k=8, q=.72, turn=0.): a = np.arange(2 * k) / (2 * k) * math.tau + math.pi / 2 + turn; s = np.where(np.arange(2 * k) % 2, q, 1.) * r; return np.c_[u + s * np.cos(a), z + s * np.sin(a)]
def star_rosette(G, u, z, r=.35):
    G.sweep(star(u, z, r * .74), [(0, -.01), (0, .045), (.05, .06), (.075, .05), (.095, 0)], 'Terracotta', closed=True); G.plate(star(u, z, r * .76), -.005, .012, 'TileGreen')
    leaf = K.lathe([(0, -.5), (.42, -.15), (.5, .1), (.25, .4), (0, .5)], 8)
    for i in range(16): a = math.tau * i / 16; q = .40 if i % 2 else .44; G.put(leaf, 'TileGreen', (u + r * q * math.sin(a), z + r * q * math.cos(a), .02), ('n', -math.degrees(a)), (r * .20, r * .52, r * .20))
    G.put(K.lathe([(r * .24, 0), (r * .24, .05), (r * .20, .07), (r * .17, .055), (0, .06)], 20), 'TileCream', (u, z, .012), ('u', 90)); G.put(K.lathe([(r * .27, 0), (r * .27, .035), (0, .035)], 20), 'TileGreen', (u, z, .012), ('u', 90))
def tile_frieze(G, u0, u1, z, h, n=.02, pitch=.585):
    """Glazed frieze: fan leaves, light plaques and pairs of curled birds."""
    G.plate(K.rect(u0, z, u1, z + h), n - .03, n, 'TileBlue'); k = max(1, round((u1 - u0) / pitch)); p = (u1 - u0) / k; at = [(u0 + p * i, 0, 0) for i in range(k + 1)]; mid = [(u0 + p * (i + .5), 0, 0) for i in range(k)]
    pet, rim = [], []
    for x, y in ((-.265, .44), (-.235, .66), (-.135, .86), (0, .95), (.135, .86), (.235, .66), (.265, .44)):
        t = np.array([0, .3, .62, .85, .95, 1.])[:, None]; P = 2 * t * (1 - t) * A([x * .30, y * .62]) + t * t * A([x, y]) + (1 - t) ** 2 * A([x * .12, .10]); P = P * h; T = np.gradient(P, axis=0); T /= np.hypot(*T.T)[:, None]; N = np.c_[T[:, 1], -T[:, 0]]; wd = np.interp(t[:, 0], [0, .3, .7, .92, 1], [.012, .030, .062, .058, .018]) * h; hh = n + np.interp(t[:, 0], [0, .8, 1], [.022, .045, .035])
        R = np.stack([np.c_[P - N * wd[:, None], np.full(6, n - .004)], np.c_[P, hh], np.c_[P + N * wd[:, None], np.full(6, n - .004)]], 1); R[..., 1] += z; V, F = K.loft(R, closed=False, caps=False); V_ = V[F[0][:, 0]]; nz = np.cross(V[F[0][:, 2]] - V_, V[F[0][:, 3]] - V[F[0][:, 1]])[:, 2].sum(); pet.append((V, F if nz > 0 else K._flip(F)))
        rim.append(K.tube(np.c_[P[:, 0], P[:, 1] + z, hh - .001][1:], .0055, 3))
    a_ = [(min(max(a[0], u0 + .10), u1 - .10), 0, 0) for a in at]; G.put(K.merge(*pet), 'TileGreen', a_); G.put(K.merge(*rim), 'TileCream', a_); G.put(K.moved(K.box(h * .22, h * .07, .05, .01), (0, z + h * .12, n + .02)), 'TileGreen', a_)
    G.put(K.moved(K.box(h * .19, h * .27, .05, .012), (0, z + h * .47, n + .015)), 'TileCream', mid); G.put(K.moved(K.box(h * .31, h * .40, .03, .014), (0, z + h * .47, n + .010)), 'TileGreen', mid); G.bar(u0, z, u1, z + h * .055, n - .01, n + .022, 'TileGreen', .004)
    S, S2 = [], []; q = np.linspace(0, math.pi, 11); l = np.linspace(0, 1, 9)
    for sx in (-1, 1):
        S.append(K.tube(np.r_[[(sx * h * .245 - h * .075, z + h * .06, n + .014)], np.c_[sx * h * .245 - h * .075 * np.cos(q), z + h * (.21 + .085 * np.sin(q)), np.full(11, n + .018)], [(sx * h * .245 + h * .075, z + h * .06, n + .014)]], np.r_[.020, np.full(11, .030), .020] * h / .7, 6)); S2.append(K.tube(np.c_[sx * h * (.04 + .17 * l), z + h * (.80 + .07 * np.sin(l * math.pi) - .05 * l), np.full(9, n + .012)], np.interp(l, [0, .5, 1], [.012, .026, .010]) * h / .7, 6)); S2.append(K.tube(np.c_[sx * h * (.17 + .035 * np.sin(l * 6)), z + h * (.36 + .30 * l), np.full(9, n + .012)], .012 * h / .7, 5))
    G.put(K.merge(*S), 'TileTurq', mid); G.put(K.merge(*S2), 'TileGreen', mid)
def crest(G, a, b, z, h=.95, pitch=.62):
    """Roof cresting between two points (x, y): ogee keyhole crenels with balls, pins between them, a studded kerb."""
    a, b = A(a, float), A(b, float); L = np.hypot(*(b - a)); G.use(K.Frame(a, b - a, L, 'crest')); k = round(L / pitch); p = L / k; mat = 'CrestGrey'
    G.bar(0, z - .10, L, z + .16, -.09, .09, mat, .01); G.bar(0, z + .14, L, z + .20, -.13, .13, mat, .01); s = K.lathe([(.0, -.05), (.04, -.035), (.05, 0), (.04, .035), (0, .05)], 8)
    m2 = round(L / .33)
    for nn in (-.10, .10): G.put(s, mat, [(L * (i + .5) / m2, z + .02, nn) for i in range(m2)])
    w = p * .80; z_ = z + .19; side = [(.30, 0), (.31, .07), (.40, .14), (.48, .22), (.50, .32), (.49, .46), (.45, .54), (.36, .60), (.30, .66), (.22, .71), (.12, .76), (.07, .82)]; outl = A([(x * w, z_ + y * h) for x, y in side] + [(-x * w, z_ + y * h) for x, y in side[::-1]])
    def slit(sg):
        P = A([(.17, .08), (.24, .08), (.30, .18), (.375, .25), (.38, .44), (.33, .50), (.24, .56), (.10, .67), (.04, .67), (.04, .62), (.17, .50), (.27, .43), (.27, .27), (.21, .20)]) * [w, h] + [0, z_]; return P if sg > 0 else (P * [-1, 1])[::-1]
    H = K.Geo('t', None); H.F = G.F; H.wall(outl, [K.Op(0, 0, 0, 0, pts=slit(g_), reveal=.045) for g_ in (-1, 1)], mat, n=.022, back=-.045); vf = []
    for c in H.C: vf += [(c['V'], f) for f in c['F']]
    # one crenel in frame coordinates, front and mirrored back, then repeated
    fr = G.F; R = np.stack([fr.d, fr.nrm]); loc = lambda V: np.c_[(V[:, :2] - fr.o) @ R[0], V[:, 2], (V[:, :2] - fr.o) @ R[1]]
    one = [(loc(V), [f]) for V, f in vf]; back = [(np.c_[V[:, 0], V[:, 1], -V[:, 2]], [f[:, ::-1] for f in F]) for V, F in one]
    ball = K.moved(K.lathe([(.012, -.09), (.018, -.03), (.03, -.02), (.052, .02), (.055, .05), (.04, .09), (0, .11)], 10), (0, z + .20 + h * .80, 0)); at = [(p * (i + .5), 0, 0) for i in range(k)]; G.put(K.merge(*one, *back, ball), mat, at)
    G.put(K.lathe([(.022, z + .19), (.016, z + .24), (.012, z + .20 + h * .38), (.035, z + .20 + h * .42), (.03, z + .20 + h * .48), (0, z + .20 + h * .54)], 8), mat, [(p * i, 0, 0) for i in range(1, k)])
def crest_post(G, xy, z, h=1.55):
    G.use(K.WORLD())
    with G.at(xy[0], z, -xy[1]): G.put(K.box(.24, h * .72, .24, .02), 'CrestGrey', (0, h * .36, 0)); G.put(K.box(.32, .06, .32, .01), 'CrestGrey', [(0, h * .70, 0), (0, h * .30, 0), (0, .05, 0)]); G.put(K.lathe([(.09, h * .72), (.05, h * .78), (.10, h * .84), (.13, h * .90), (.10, h * .96), (.02, h)], 14), 'CrestGrey')
def ribs(G, u0, u1, z0, z1, n, mat='Base', pitch=.135):
    k = max(1, round((u1 - u0) / pitch)); p = (u1 - u0) / k; r = p * .40; a = np.radians(np.linspace(-90, 90, 6)); ring = lambda z, q: np.c_[r * q * np.sin(a), np.full(6, z), r * q * np.cos(a)]; V, F = K.loft(np.stack([ring(z0, .0) + [0, 0, .001], ring(z0 + r * .4, .9), ring(z0 + r, 1), ring(z1, 1)]), closed=False, caps=False); G.put((V, K._flip(F)), mat, [(u0 + p * (i + .5), 0, n) for i in range(k)])
def grille(G, u0, u1, z0, z1, n=.0):
    G.put(K.tube([(0, z0, 0), (0, z1, 0)], .011, 5), 'Iron', [(u, 0, n) for u in np.linspace(u0, u1, max(3, round((u1 - u0) / .11) + 1))]); G.put(K.box(u1 - u0, .03, .012, 0), 'Iron', [((u0 + u1) / 2, z, n) for z in (z0 + .06, (z0 + z1) / 2, z1 - .06)])
def stepped(u, z0, z1, side=1.93, top=((1.87, 5.15), (1.68, 5.54), (1.46, 5.86), (1.17, 6.07), (.78, 6.20)), zs=3.0, course=.31):
    """Stepped stone background of the portals."""
    R = []; z = zs; i = 0; x = side
    R.append((x, zs))
    while z < top[0][1] - .05: z = min(z + course, top[0][1]); R.append((x, z)); i += 1; x = side - (.12 if i % 2 else 0) if z < top[0][1] - .02 else top[1][0]; R.append((x, z))
    for j in range(1, len(top)): R.append((top[j][0], top[j][1])); R.append((top[j + 1][0] if j + 1 < len(top) else 0, top[j][1]))
    R = A(R)[:-1]; return np.r_[R * [1, 1] + [u, 0], (R * [-1, 1])[::-1] + [u, 0]]
def portal(G, u, zs, spring, R=1.69, stone='Stone'):
    """Round-arched stone portal: stepped background, three rolls, twin twisted colonnettes, interlace band. Returns the clear radius."""
    G.wall(stepped(u, 0, 0, zs=zs), [K.Op(0, 0, 0, 0, pts=K.A(arch(u, spring, R - .02, zs - .01)), reveal=.05)], stone, n=.018, back=0)
    roll = lambda c, r, k=6: [(c + r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, math.pi, k)]
    P = [(0, 0), (.0, .055)] + [(-.05 + x - 0, .045 + y) for x, y in roll(0, .045)] + [(-.105, -.02)] + [(-.15 + x, -.02 + y) for x, y in roll(0, .042)] + [(-.20, -.075)] + [(-.24 + x, -.075 + y) for x, y in roll(0, .038)] + [(-.29, -.13)] + [(-.55, -.13), (-.55, -.09), (-.60, -.085), (-.64, -.10), (-.65, -.13), (-.65, -.42)]
    a = np.linspace(0, math.pi, 37); G.sweep(np.c_[u + R * np.cos(a), spring + R * np.sin(a)], P, stone, caps=False); zb = zs + .40; zi = spring - .13
    for s in (-1, 1):
        V = [(R, 0.), (R, -.10), (R - .29, -.13), (R - .55, -.13), (R - .55, -.09), (R - .60, -.085), (R - .65, -.10), (R - .65, -.42)]; ring = A(V)
        pr = np.stack([np.c_[u + s * ring[:, 0], np.full(len(ring), z), ring[:, 1]] for z in (zs, spring)]); Vv, F = K.loft(pr, closed=False, caps=False); G.add(Vv, F if s < 0 else K._flip(F), stone)
        for x, y in ((R - .075, -.03), (R - .215, -.075)): G.put(twisted(.064, zi - zb, 3.7 * s, 16, 50, 3, .17), stone, (u + s * x, zb, y))
        G.bar(*(sorted((u + s * (R + .03), u + s * (R - .30)))[0:1]), zs, sorted((u + s * (R + .03), u + s * (R - .30)))[1], zb, -.14, .10, stone, .012); G.rosette(u + s * (R - .13), (zs + zb) / 2, .115, .10, 4, stone); G.sweep(K.rect(u + s * (R - .13) - .13, (zs + zb) / 2 - .13, u + s * (R - .13) + .13, (zs + zb) / 2 + .13), [(-.012, .098), (-.012, .118), (.012, .118), (.012, .098)], stone, closed=True)
        x0, x1 = sorted((u + s * (R + .02), u + s * (R - .29))); G.bar(x0, zi, x1, spring + .06, -.13, .075, stone, .012); G.bar(x0 + .05, zi + .05, x1 - .05, spring + .01, .06, .088, stone, .01)
    q = arch(u, spring, R - .42, zs + .02, 40); knot(G, q, .235, -.125, stone); G.F.drip(u - R, u + R, zs, .5, .3); return R - .65
def tymp_window(G, u, zs, spring, r, stone='Stone'):
    """Twin arched lights with a stub column and interlace, filling a portal of clear radius r."""
    c = .56; rr = .43; sp = 4.52; n = -.24; ops = [K.Op(u + s * c, 3.12, 2 * rr, sp + rr - 3.12, 'arch', reveal=.36) for s in (-1, 1)]
    a = np.linspace(math.radians(35), math.radians(145), 15); top = np.c_[u + (r - .06) * np.cos(a), spring + (r - .06) * np.sin(a)]; R2 = .67; L = []
    for s, q in ((-1, np.linspace(math.radians(88), math.radians(38), 10)), (1, np.linspace(math.radians(142), math.radians(92), 10))): L += [(u + s * c + R2 * math.cos(t), sp + R2 * math.sin(t)) for t in q]
    eye = np.r_[top, L]; G.wall(arch(u, spring, r + .02, zs, 36), ops + [K.Op(0, 0, 0, 0, pts=eye, reveal=.36)], stone, n=n, back=n - .1); G.plate(K.inset(K.Op(0, 0, 0, 0, pts=eye).poly, -.02), n - .36, n - .34, 'Dark'); G.sweep(eye, [(0, 0), (0, .03), (.03, .04), (.05, .03), (.05, 0)], stone, closed=True, n=n) if False else None
    for o, s in zip(ops, (-1, 1)):
        G.sweep(arch(o.u, sp, rr, 3.12), [(0, 0), (.0, .03), (.03, .045), (.06, .03), (.06, 0)], stone, n=n); t = np.linspace(0, math.pi, 25); knot(G, np.c_[o.u + (rr + .15) * np.cos(t), sp + (rr + .15) * np.sin(t)], .15, n + .005, stone, .2, .015); w = K.Op(o.u, 3.42, 2 * rr - .10, sp + rr - 3.50, 'arch', reveal=.36)
        with G.at(0, 0, n):
            G.wall(np.r_[o.poly * [1, 1]], [w], stone, n=-.30, back=-.36); G.window(w, 'IronBlue', leaves=1, bars=(1, 1), n=-.31, curtain='sheer', depth=.9); q = K.inset(w.poly, .13); G.sweep(q, [(-.018, -.31), (-.018, -.285), (.018, -.285), (.018, -.31)], 'IronBlue', closed=True)
            for z in np.arange(3.62, 4.7, .27):
                for x in (-1, 1): G.put(K.box(.10, .018, .02, 0), 'IronBlue', (o.u + x * (w.w / 2 - .09), z, -.295)); G.put(K.tube(np.c_[K.circle(0, 0, .035, 10), np.zeros(10)], .008, 4, closed=True), 'IronBlue', (o.u + x * (w.w / 2 - .09), z + .13, -.295))
            knot(G, [(o.u - rr + .04, 3.27), (o.u + rr - .04, 3.27)], .20, -.295, stone, .24, .016)
    with G.at(u, 0, n + .02):
        G.bar(-.17, zs, .17, 3.45, -.16, .12, stone, .012); G.put(K.lathe([(.17, 3.45), (.17, 3.50), (.14, 3.54), (.155, 3.58), (.125, 3.62), (.115, 4.05), (.145, 4.08), (.145, 4.12), (.12, 4.15)], 24), stone); G.put(K.loft([[(x * w, z, y * w) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, z in ((.11, 4.13), (.18, 4.28), (.20, 4.30), (.20, 4.36), (.18, 4.38), (.18, 4.42))]), stone)
def flower(G, u, z, n, r, k, m='IronBlue'):
    """Cast rosette in a ring."""
    G.put(K.tube(np.c_[K.circle(0, 0, r, 18), np.zeros(18)], .008, 5, closed=True), m, (u, z, n)); lf = K.lathe([(0, -.5), (.30, -.30), (.46, .12), (.30, .40), (0, .5)], 7); a = np.arange(k) * math.tau / k
    for t in a: G.put(lf, m, (u + r * .50 * math.sin(t), z + r * .50 * math.cos(t), n), ('n', -math.degrees(t)), (r * (.92 if k == 4 else .60), r * .78, r * .40))
    G.put(K.lathe([(r * .20, 0), (r * .16, r * .22), (0, r * .28)], 8), m, (u, z, n), ('u', 90))
def iron_door(G, op, zt, style):
    """Double iron and glass door between fixed side strips; blank plate over the round head, as since 2023. zt = bottom of the head.
    style 'panes' = door to the square (2020 photo), 'lattice' = door to the boulevard (2012 and 2020 photos)."""
    nb = -op.reveal; u0, u1 = op.u - op.w / 2, op.u + op.w / 2; m = 'IronBlue'; G.sweep(op.head_path, [(-.06, nb), (-.06, nb + .07), (.004, nb + .07)], m); G.bar(u0, zt - .07, u1, zt + .06, nb, nb + .10, m, .01); G.bar(u0, zt + .0, u1, zt + .03, nb, nb + .125, m, .006); head = K.clip(op.poly, 1, zt + .05, 1); G.plate(K.inset(head, .05), nb + .02, nb + .045, 'Sign')
    G.room(K.Op(op.u, op.z, op.w, zt - op.z), depth=1.6, curtain='none', n=nb); z0, z1 = op.z + .02, zt - .07; n = nb + .045; B = lambda a, za, b, zb, d=.012, mm=m: G.put(K.box(b - a, zb - za, d * 2, 0), mm, ((a + b) / 2, (za + zb) / 2, n))
    G._pane(K.rect(u0 + .03, z0 + .03, u1 - .03, z1), n - .02, 'Glass'); lat = style == 'lattice'; sb = .36; ball = K.lathe([(0, -.017), (.013, -.010), (.017, 0), (.013, .010), (0, .017)], 8)
    for s in (-1, 1):
        o = op.u + s * (op.w / 2 - .03); i_ = o - s * .245; c = (o + i_) / 2; X = lambda a, b: sorted((a, b))
        for x, w_ in ((o, .06), (i_, .045)): B(x - w_ / 2, z0, x + w_ / 2, z1, .022)
        a, b = X(o, i_); B(a, z0, b, z0 + sb, .010); G.sweep(K.rect(a + .05, z0 + .05, b - .05, z0 + sb - .05), [(-.008, n + .008), (-.004, n + .016), (.004, n + .016), (.008, n + .008)], m, closed=True); step = .205 if lat else .31; k = int((z1 - z0 - sb) / step); step = (z1 - z0 - sb) / k
        for j in range(k):
            zc = z0 + sb + step * (j + .5); flower(G, c, zc, n, .080, 6 if lat else 4)
            if lat: B(a, zc + step / 2 - .008, b, zc + step / 2 + .008)
            else:
                for q in (-1, 1): B(a, zc + q * .098 - .006, b, zc + q * .098 + .006); t = np.linspace(-.5, 3.6, 10); G.put(K.tube(np.c_[q * (.040 + .030 * np.cos(t)), .030 * np.sin(t), np.zeros(10)], .008, 4), m, (c, zc + step / 2, n))
        # leaf
        a, b = X(op.u + s * .010, i_ - s * .025); G.sweep(K.rect(a, z0, b, z1), [(-.050, n - .03), (-.050, n + .022), (-.040, n + .030), (0, n + .030), (0, n - .03)], m, closed=True); a, b, zb, zt_ = a + .05, b - .05, z0 + .05, z1 - .05; W = b - a
        if not lat:
            zp = zb + .44; B(a, zb, b, zp, .014); cx, cz = (a + b) / 2, zb + .22; hx, hy = W * .40, .125
            for g_ in (1., .62): t = A([(-1, -.35), (-.80, -.35), (-.80, -.75), (-.55, -1), (.55, -1), (.80, -.75), (.80, -.35), (1, -.35), (1, .35), (.80, .35), (.80, .75), (.55, 1), (-.55, 1), (-.80, .75), (-.80, .35), (-1, .35)]) * [hx * g_, hy * g_]; G.sweep(t + [cx, cz], [(-.010, n + .012), (-.005, n + .024), (.005, n + .024), (.010, n + .012)], m, closed=True)
            B(a, zp, b, zp + .03, .02); zp += .03
            for x in np.linspace(a, b, 7)[1:-1]: B(x - .009, zp, x + .009, zt_, .016)
            for z in np.linspace(zp, zt_, 8)[1:-1]: B(a, z - .009, b, z + .009, .013)
        else:
            zr = zb + 1.12; zq = zr + .19; xs = np.linspace(a, b, 5)
            for z in np.linspace(zb, zr, 7): B(a, z - .007, b, z + .007); G.put(ball, m, [(x, z, n + .010) for x in xs[1:-1]])
            for x in xs[1:-1]: B(x - .007, zb, x + .007, zq)
            B(a, zq - .008, b, zq + .008); [flower(G, (x + y) / 2, (zr + zq) / 2, n, .076, 6) for x, y in zip(xs, xs[1:])]
            rows = 9; hz = (zt_ - zq) / rows; cw = W / 4; t = np.linspace(0, 1, 7); g = lambda q: q - .10 * np.sin(q * math.tau); sc = np.linspace(0, 4.2, 9); rr = .020 * np.linspace(1, .45, 9); curl = [K.tube(np.c_[sx * (.012 + .022 + -rr * np.cos(sc)), sz * (.030 - rr * np.sin(sc)), np.zeros(9)], .0045, 4) for sx in (-1, 1) for sz in (-1, 1)]; node = K.merge(ball, *curl); at = []
            for j in range(rows + 1):
                for q in range(5):
                    x = a + cw * (q + (.5 if j % 2 == 0 else 0)); z = zq + hz * j
                    if x > b + .001: continue
                    if a + .01 < x < b - .01 and 0 < j < rows: at.append((x, z, n + .008))
                    if j < rows:
                        for sx in (-1, 1):
                            if a - .001 <= x + sx * cw / 2 <= b + .001: G.put(K.tube(np.c_[x + sx * cw / 2 * g(t), z + hz * t, np.full(7, n)], .0065, 4), m)
            G.put(node, m, at); G.cartouche((a + b) / 2, zq + (zt_ - zq) * .56, .24, .36, .03, m, n + .012)
        G.put(K.lathe([(0, -.03), (.022, -.02), (.026, 0), (.022, .02), (0, .03)], 10), 'Brass', (op.u + s * .036, z0 + 1.08, n + .055)) if s > 0 else None
def lantern(G, u, z, n=.0):
    with G.at(u, z, n): G.tube([(0, 0, 0), (0, .02, .10), (0, .14, .20), (0, .20, .24)], .012, 'Iron', 6); G.put(K.lathe([(.03, -.20), (.09, .06), (.11, .07), (.10, .09), (.03, .18), (.0, .22)], 6), 'Iron', (0, .02, .24)); G.put(K.lathe([(.028, -.17), (.082, .05)], 6), 'Lamp', (0, .02, .245), None, 1.06); G.put(K.box(.09, .16, .02), 'Iron', (0, 0, .005))
def studded(G, u, z0, w, h, bw=.33, mat='Trim'):
    """Flat stone frame with a thin outer lip and round bosses."""
    o = K.Op(u, z0, w, h); G.sweep(o.head_path, [(0, 0), (0, .035), (.05, .035), (.06, .022), (bw - .07, .022), (bw - .06, .05), (bw - .02, .06), (bw, .045), (bw, 0)], mat); c = bw / 2; k = round((w + 2 * c) / .46); m = round((h + c) / .46); X = np.linspace(u - w / 2 - c, u + w / 2 + c, k + 1); Z = np.linspace(z0 + .16, z0 + h + c, m + 1)
    studs(G, [(x, Z[-1]) for x in X] + [(s, z) for z in Z[:-1] for s in (X[0], X[-1])], .022, .055, mat); G.F.drip(u - w / 2 - bw, u + w / 2 + bw, z0, .3, .3)
def hood_window(G, u, z0, w, h, mat='Trim', shutter=None, sill=True, curtain='sides', lights=3):
    """Upper windows: stepped plaster frame, coved dentil hood, thin rope cords at the sides, sill on two blocks."""
    o = K.Op(u, z0, w, h, reveal=.30); a = w / 2; t = z0 + h
    G.run(u - a, u + a, t + .66, [(0, 0), (.03, 0), (.04, .02), (.05, .10), (.10, .15), (.11, .17), (.11, .21), (.13, .22), (.13, .24), (0, .26)], mat); G.dentils(u - a + .02, u + a - .02, t + .60, .065, .07, .055, .045, mat)
    for s in (-1, 1): G.put(K.tube([(u + s * (a + .19), z0 + .62, .015), (u + s * (a + .19), t - .10, .015)], .022, 8), mat); G.put(K.moved(K.box(.05, .012, .012, 0), (u + s * (a + .19), 0, .032), ('n', 0)), mat, [(0, z, 0) for z in np.arange(z0 + .66, t - .12, .045)]); G.put(K.box(.09, .09, .05, .008), mat, [(u + s * (a + .19), z0 + .58, .02), (u + s * (a + .19), t - .06, .02)])
    G.window(o, 'Frame', leaves=lights, bars=(1, 1), transom=h * .76, top=(lights, 1), curtain=curtain, frame=.07, leaf=.055); G.run(u - a, u + a, z0 + h * .76 - .05, [(0, 0), (.03, .0), (.035, .05), (.05, .06), (.05, .09), (0, .10)], 'Frame', n=-.22, drip=0); G.dentils(u - a + .06, u + a - .06, z0 + h * .76 - .07, .022, .03, .025, .02, 'Frame', n=-.22)
    if shutter: G.roller_shutter(u - a, u + a, z0, t, n=-.10, closed=shutter, mat='ShutterBrown', case=.16, case_d=.02)
    else: G.bar(u - a, t - .14, u + a, t, -.20, -.10, 'ShutterBrown', .01)
    if sill:
        G.run(u - a - .22, u + a + .22, z0 - .20, [(0, 0), (.10, 0), (.10, .03), (.14, .05), (.15, .09), (.20, .10), (.20, .17), (.17, .20), (0, .22)], mat, drip=.8)
        for s in (-1, 1): G.bar(u + s * (a - .02) - .16, z0 - .40, u + s * (a - .02) + .16, z0 - .19, 0, .13, mat, .015)
    return o, [(K.rect(u - a - .32, z0 - .02, u + a + .32, t + .42), .03), (np.r_[[(u + a + .30, t + .40), (u + a + .06, t + .62), (u + a + .06, t + .93), (u - a - .06, t + .93), (u - a - .06, t + .62), (u - a - .30, t + .40)]], .03)]
def teeth(u, w, zj, z0, z1, k=7):
    """Outline of the sunk field round a balcony door, ending in a row of small round arches."""
    x0, x1 = u - w / 2, u + w / 2; p = w / (k - .35); aw = p * .65; P = [(x0 + .0, zj), (x1, zj), (x1, z0)]
    for i in range(k)[::-1]:
        c = x0 + aw / 2 + p * i; t = np.linspace(0, math.pi, 7); P += list(np.c_[c + aw / 2 * np.cos(t), z1 - aw / 2 + aw / 2 * np.sin(t)])
        if i: P += [(c - aw / 2, z0), (c - aw / 2 - (p - aw), z0)]
    return A(P + [(x0, z0)])
def knob(G, u, z, n, r=.17, mat='Trim'):
    """Onion-shaped stone knob with a ribbed cap."""
    G.put(K.lathe([(r * 1.15, 0), (r * 1.15, .04), (r * .8, .07), (r * .72, .12), (r * .98, .16)], 20), mat, (u, z, n)); a = np.arange(40) / 40 * math.tau; q = 1 + .035 * np.cos(a * 10); G.put(K.loft([np.c_[r * rr * q * np.sin(a), np.full(40, zz), r * rr * q * np.cos(a)] for rr, zz in ((.98, .15), (1.0, .24), (.96, .32), (.78, .40), (.45, .455), (.12, .475))]), mat, (u, z, n))
def stone_balcony(G, u0, u1, piers, d, zb=6.08, zf=6.92, zt=7.86, cuts=8, mat='Trim'):
    """Deep stone balcony: slab front with ogee-ish cut-outs, panelled piers with knobs, iron panels."""
    P = [(u1, zb), (u1, zf), (u0, zf), (u0, zb)]; p = (u1 - u0 - 1.1) / cuts; B = []
    for i in range(cuts): c = u0 + .55 + p * (i + .5); w = min(.21, p * .27); B += [(c - w, zb), (c - w, zb + .34), (c - w * .7, zb + .44), (c - w * .5, zb + .45), (c - w * .5, zb + .55), (c, zb + .60), (c + w * .5, zb + .55), (c + w * .5, zb + .45), (c + w * .7, zb + .44), (c + w, zb + .34), (c + w, zb)]; G.put(K.lathe([(.13, 0), (.13, .05), (.10, .07), (.095, .10), (.07, .14), (0, .16)], 18), 'TileGreen', (c, zb + .06, .0), ('u', 90))
    G.plate(A(P + B), -.05, d, mat); G.run(u0, u1, zb - .02, [(0, 0), (.035, .02), (.05, .07), (.035, .12), (0, .14)], mat, n=d, back=d, drip=.6) if False else None
    G.F.drip(u0, u1, zb, .8, .5); q = .17; e = u1 - u0
    G.bar(u0, zf - .02, u1, zf + .05, 0, d + .02, mat, .01)
    for x in piers:
        x0, x1 = x - .24, x + .24; G.bar(x0, zf, x1, zt + .10, d - .46, d + .03, mat, .01); G.sweep(K.rect(x - .11, zf + .16, x + .11, zt - .08), [(0, 0), (.0, -.012), (.03, .012), (.045, 0)], mat, closed=True, n=d + .03); G.put(K.loft([[(x + a * w, z, d - .215 + b * w * 1.02) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, z in ((.29, zt + .10), (.29, zt + .16), (.17, zt + .24))]), mat); knob(G, x, zt + .22, d - .215, .16, mat)
        G.put(K.loft([[(x + a * .27, z, b) for a, b in ((-1, -.02), (1, -.02), (1, n1), (-1, n1))] for z, n1 in ((zb - .72, .20), (zb - .60, .30), (zb - .42, .36), (zb - .30, .62), (zb - .20, .72), (zb - .12, .74), (zb - .10, d - .16), (zb + .02, d - .12))]), mat)
        with G.at(x, zb - .72, .10):
            G.bar(-.29, -.02, .29, .06, -.12, .14, mat, .01); G.put(K.lathe([(.02, -.46), (.06, -.42), (.05, -.38), (.12, -.30), (.24, -.10), (.27, -.02)], 16), mat, (0, 0, -.04), None, (1, 1, .55))
            leaf = K.lathe([(0, -.5), (.35, -.25), (.45, .1), (.3, .42), (0, .5)], 8)
            for t in (-60, -30, 0, 30, 60): G.put(leaf, mat, (.21 * math.sin(math.radians(t)), -.17, -.04 + .125 * math.cos(math.radians(t))), ('n', t * .35), (.11, .27, .07)); G.put(K.lathe([(0, -.05), (.05, 0), (0, .05)], 8), mat, (.25 * math.sin(math.radians(t)), -.045, -.04 + .15 * math.cos(math.radians(t))))
    xs = sorted(piers)
    for a, b in zip(xs, xs[1:]):
        g0, g1 = a + .24, b - .24; m = (g0 + g1) / 2; G.bar(g0, zt - .10, g1, zt, d - .30, d, mat, .01); G.bar(m - .09, zf, m + .09, zt - .09, d - .28, d - .01, mat, .008)
        for x0, x1 in ((g0, m - .09), (m + .09, g1)): iron_panel(G, x0, x1, zf + .05, zt - .10, d - .12)
    for x, s in ((u0 + .10, 1), (u1 - .10, -1)):          # stone returns to the wall
        G.bar(x - .10, zf, x + .10, zt, 0, d - .40, mat, .01); G.bar(x - .13, zt - .06, x + .13, zt, 0, d - .40, mat, .01); knob(G, x + s * .06, zt, .20, .15, mat)
def iron_panel(G, x0, x1, z0, z1, n):
    m = 'Iron'; k = max(4, round((x1 - x0) / .085)); G.put(K.box(.014, z1 - z0, .014, 0), m, [(x, (z0 + z1) / 2, n) for x in np.linspace(x0 + .03, x1 - .03, k)]); G.put(K.box(x1 - x0, .022, .022, 0), m, [((x0 + x1) / 2, z, n) for z in (z0 + .02, z0 + .11, z1 - .11, z1 - .02)])
    c = (x0 + x1) / 2; s = min(.30, (x1 - x0) / 3.6); G.put(K.lathe([(.092, -.012), (.10, 0), (.092, .012), (.078, .012), (.072, .006), (0, .010)], 20), m, [(c + s * i, (z0 + z1) / 2, n + .008) for i in (-1, 0, 1)], ('u', 90)); G.put(K.box(.10, .10, .016, .004), m, [(x, z, n + .008) for x in (x0 + .06, x1 - .06) for z in (z0 + .065, z1 - .065)])
_qa = lambda cx, cz, a0, r=.24, h=.21: np.c_[cx + r * np.cos(np.radians(np.linspace(a0, a0 + 90, 5))), cz + h * np.sin(np.radians(np.linspace(a0, a0 + 90, 5)))]
FENCE = dict(module=.24, rails=(.05, .28, 1.05, 1.26), strokes=[([(0, .05), (0, 1.26)], .028), ([(.12, .28), (.12, 1.05)], .016)] + [(_qa(cx, z, a0) if cz == 0 else _qa(cx, z + .21, a0), .017) for z in (.06, 1.05) for cx, cz, a0 in ((0, 0, 0), (.24, 0, 90), (.24, 1, 180), (0, 1, 270))], finials=[(0, 1.275, 'ball')])     # interlaced quarter circles centred on the cell corners
def fence(G, path, z=.42, gates=(), post=2.4):
    """Iron fence on a low rendered wall. path in building coordinates (x, y)."""
    for i, (a, b) in enumerate(zip(path, path[1:])):
        a, b = A(a, float), A(b, float); L = np.hypot(*(b - a)); f = K.Frame(a, b - a, L, 'fence%d' % i); G.use(f); G.bar(0, -.05, L, z - .06, -.14, .14, 'Yard', .01); G.run(0, L, z - .07, [(0, 0), (.17, 0), (.17, .05), (.05, .10), (-.05, .10), (-.17, .05), (-.17, 0)], 'Yard', ends=('open', 'open'), drip=.4); G.railing((0, L, 0), z, 1.27, FENCE, posts=None, rail=(.040, .032)); k = max(1, round(L / post))
        for u in np.linspace(0, L, k + 1): G.put(K.box(.05, 1.42, .05, .004), 'Iron', (u, z + .70, 0)); G.put(K.lathe([(.02, 0), (.045, .03), (.045, .06), (0, .10)], 10), 'Iron', (u, z + 1.41, 0))
def gate(G, a, b, z=.0, h=1.69):
    """Double-leaf gate between two narrow round-topped grid panels."""
    a, b = A(a, float), A(b, float); L = np.hypot(*(b - a)); G.use(K.Frame(a, b - a, L, 'gate')); t = np.linspace(0, math.pi, 15); pyr = K.lathe([(.030, 0), (.030, .02), (.048, .04), (.048, .055), (0, .13)], 4)
    for u in (0, L):
        for x in (u - .17, u + .17): G.put(K.box(.042, h, .042, .003), 'Iron', (x, z + h / 2, 0))
        G.put(K.tube(np.c_[u + .17 * np.cos(t), z + h + .17 * np.sin(t), np.zeros(15)], 0, wh=(.036, .045), up=(0, 0, 1)), 'Iron'); G.put(K.tube(np.c_[u + .075 * np.cos(t), z + h + .075 * np.sin(t), np.zeros(15)], .009, 5), 'Iron')
        for g in np.radians((0, 36, 72, 108, 144, 180)): G.put(K.tube([(u + .075 * math.cos(g), z + h + .075 * math.sin(g), 0), (u + .165 * math.cos(g), z + h + .165 * math.sin(g), 0)], .009, 4), 'Iron')
        for zz in (z + h, z + h - .21, z + .63, z + .42): G.put(K.box(.34, .032, .04, .003), 'Iron', (u, zz, 0))
        for zz in (z + h - .105, z + .525): G.put(K.loft([[(x * w_, y * h_, n_) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w_, h_, n_ in ((.13, .075, -.02), (.13, .075, .015), (.075, .035, .045))]), 'Iron', (u, zz, 0))
        G.put(K.box(.30, .014, .014, 0), 'Iron', [(u, zz, 0) for zz in np.arange(z + .70, z + h - .24, .088)]); G.put(K.box(.014, h - .84, .014, 0), 'Iron', [(u + x, z + (h + .42) / 2, 0) for x in (-.075, 0, .075)]); G.put(K.box(.34, .40, .02, .003), 'Iron', (u, z + .22, 0))
    a0, a1 = .20, L - .20; c = L / 2
    for x0, x1 in ((a0, c - .025), (c + .025, a1)): G.railing((x0, x1, 0), z + h - 1.27, 1.27, FENCE, posts=None, rail=(.034, .032)); G.bar(x0, z + .06, x1, z + .36, -.008, .008, 'Iron', .002); G.sweep(K.rect(x0 + .03, z + .08, x1 - .03, z + .34), [(-.01, .008), (-.006, .018), (.006, .018), (.01, .008)], 'Iron', closed=True)
    for x in (a0, a1): G.put(K.box(.04, h + .08, .04, .003), 'Iron', (x, z + h / 2 + .06, 0))
    G.put(K.box(.05, h + .12, .05, .003), 'Iron', (c, z + h / 2 + .06, 0)); G.put(pyr, 'Iron', (c, z + h + .12, 0), ('z', 45)); G.put(K.lathe([(.016, 0), (.016, .03), (.036, .05), (.040, .07), (.026, .09), (0, .095)], 14), 'Brass', (c + .09, z + h - .72, .02), ('u', 90)); G.bar(c + .03, z + h - .86, c + .13, z + h - .58, -.01, .02, 'Iron', .002)
def stairs(G, u, w, z1, k=8, n0=.0, tread=.30, land=.45, wall='Yard', side=2.75):
    h = z1 / k; e = land + tread * (k - 1)
    for i in range(k): d = n0 + land + tread * (k - 1 - i); G.bar(u - w / 2, h * i - (.05 if not i else 0), u + w / 2, h * (i + 1), n0 - .3, d, 'Granite', .008); G.bar(u - w / 2, h * (i + 1) - .035, u + w / 2, h * (i + 1), d - .02, d + .025, 'Granite', .008)
    for s in (-1, 1):
        x = u + s * (w / 2 + .17); P = [(n0 - .02, -.05), (n0 + e + .1, -.05), (n0 + e + .1, 1.02), (n0 + land + .1, side - .25), (n0 + land, side - .02), (n0 - .02, side - .02)]; hole = [K.A([(n0 + land + .35 + .42 * j, a) for a in ()]) for j in ()]; G.add(*K.moved(K.extrude(P, -.13, .13, 'u'), (x, 0, 0)), wall)
        c = [(n0 + e + .12, 1.02), (n0 + land + .1, side - .25), (n0 + land, side - .02), (n0, side - .02)]; G.add(*K.tube([(x, zz + .04, nn) for nn, zz in c], 0, wh=(.34, .09), up=(1, 0, 0)), 'Trim')
        for j in range(4): nn = n0 + land + .42 + .42 * j; zz = 1.02 + (side - 1.27) * (n0 + e + .1 - nn) / (e - land) - .42; G.put(K.box(.27, .34, .06, .002), 'BlockStone', (x, zz, nn))
        with G.at(x, 0, n0 + e + .30): G.put(K.lathe([(.24, -.05), (.24, .18), (.21, .22), (.21, 1.02), (.25, 1.06), (.25, 1.14), (.12, 1.24), (0, 1.26)], 8), wall, (0, 0, 0), ('z', 22.5))
def timber_dormer(G, u, z0, n, w=2.3, h=1.05, back=3.2, over=.55):
    """Three-light timber dormer with a clipped gable, floor at z0, front at n."""
    a = w / 2; m = 'Timber'; top = z0 + h; rz = top + .50; f = .62                       # f = half length of the short front ridge
    with G.at(0, 0, n):
        ops = [K.Op(u - .72, z0 + .14, .50, h - .24, reveal=.10, pts=[(u - .97, z0 + .14), (u - .47, z0 + .14), (u - .47, top - .06), (u - .97, top - .34)]), K.Op(u, z0 + .14, .66, h - .18, reveal=.10), K.Op(u + .72, z0 + .14, .50, h - .24, reveal=.10, pts=[(u + .47, z0 + .14), (u + .97, z0 + .14), (u + .97, top - .34), (u + .47, top - .06)])]
        G.wall([(u - a, z0), (u + a, z0), (u + a, top - .22), (u + f, rz - .06), (u - f, rz - .06), (u - a, top - .22)], ops, m)
        for o in ops: G.window(o, m, leaves=1, bars=(1, 1), curtain='none', depth=.7, frame=.045, leaf=.04)
        for s in (-1, 1): G.add([(u + s * a, z0 - .4, 0), (u + s * a, top - .2, 0), (u + s * a, top - .2, -back), (u + s * a, z0 - .4, -back)], [[[0, 1, 2, 3]] if s < 0 else [[3, 2, 1, 0]]], m); G.bar(u + s * .355 - .05, z0 + .06, u + s * .355 + .05, rz - .08, 0, .05, m); G.bar(u + s * (a - .06) - .06, z0, u + s * (a - .06) + .06, top - .22, 0, .05, m)
        G.bar(u - a - .10, z0 - .02, u + a + .10, z0 + .10, -.05, .14, m, .01); G.put(K.box(.10, .14, .22, .02), m, [(u + x, z0 - .10, .06) for x in np.linspace(-a, a, 7)]); e = a + .42; ez = top - .42
        # roof: flat ridge strip and two slopes, slightly raised over the front
        for s in (-1, 1):
            q = [(u + s * f, rz + .04, over), (u + s * e, ez, over - .1), (u + s * e, ez, -back), (u + s * f, rz + .04, -back)]; V, F = K.loft(np.stack([A(q), A(q) - [0, .06, 0]])); G.add(V, F, 'RoofGrey'); V, F = K.loft(np.stack([A(q) - [0, .062, 0], A(q) - [0, .10, 0]])); G.add(V, F, m)
            for nn in (over - .08, over - .5): G.add(*K.tube([(u + s * f, rz - .10, nn), (u + s * (e - .05), ez - .10, nn)], 0, wh=(.07, .12), up=(0, 0, 1)), m)
        q = [(u - f, rz + .04, over), (u + f, rz + .04, over), (u + f, rz + .10, -back), (u - f, rz + .10, -back)]; V, F = K.loft(np.stack([A(q), A(q) - [0, .10, 0]])); G.add(V, F, 'RoofGrey'); G.bar(u - f, rz - .14, u + f, rz - .02, over - .12, over - .04, m)
def battens(G, P, zlow, pitch=.98, gap=.34, mat='RoofGrey', org=None, wh=(.052, .075), joints=0):
    """Pairs of square ribs running up a roof slope; the first two points of P are the eaves edge."""
    P = A(P); X = P[1] - P[0]; X = X / np.linalg.norm(X); N = np.cross(X, P[len(P) - 1] - P[0]); N /= np.linalg.norm(N); N = N if N[2] > 0 else -N; Y = np.cross(N, X); Y = Y if Y[2] > 0 else -Y; q = np.c_[(P - P[0]) @ X, (P - P[0]) @ Y]; h = (P - P[0]) @ N; s0 = 0 if org is None else ((A(org) - P[0]) @ X) % pitch; q[:, 0] -= s0; a, b = q[:, 0].min(), q[:, 0].max(); G.use(K.WORLD()); w = lambda p: (p[0], p[2], -p[1]); L = np.linalg.norm(P[1] - P[0])
    for i in range(int(a // pitch) - 1, int(b // pitch) + 2):
        for x in (i * pitch - gap / 2 + pitch / 2, i * pitch + gap / 2 + pitch / 2):
            Y_ = []
            for j in range(len(q)):
                c, d = q[j], q[(j + 1) % len(q)]
                if (c[0] > x) != (d[0] > x): t = (x - c[0]) / (d[0] - c[0]); Y_.append((c[1] + (d[1] - c[1]) * t, h[j] + (h[(j + 1) % len(q)] - h[j]) * t))
            if len(Y_) >= 2:
                y0, y1 = min(Y_), max(Y_)
                if y1[0] - y0[0] > .12: G.add(*K.tube([w(P[0] + X * (x + s0) + Y * y + N * (e + wh[1] * .3)) for y, e in (y0, y1)], 0, wh=wh, up=w(N)), mat)
                if joints and y1[0] - y0[0] > .5: y = y0[0] + (y1[0] - y0[0]) * (.30 if round(x / gap) % 2 else .68); x_ = min(x + gap, q[:, 0].max() - .3); (G.add(*K.tube([w(P[0] + X * (v_ + s0) + Y * y + N * .004) for v_ in (x, x_)], 0, wh=(.03, .012), up=w(N)), mat) if x_ > x + gap * .9 else None)
def skylight(G, plane, u, s, w=.78, h=1.15):
    """Roof window lying on a slope. plane(u, s) -> point and axes."""
    o, X, Y, N = plane(u, s); c = lambda x, y, z: o + X * x + Y * y + N * z
    def slab(x0, x1, y0, y1, z0, z1, mat): V = A([c(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]); G.xyz(V, K._out(np.c_[V], [A([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])])[1], mat)
    for q in ((-w / 2, w / 2, 0, .07), (-w / 2, w / 2, h - .07, h), (-w / 2, -w / 2 + .07, 0, h), (w / 2 - .07, w / 2, 0, h)): slab(*q, -.05, .09, 'ShopFrame')
    slab(-w / 2 + .06, w / 2 - .06, .06, h - .06, .03, .04, 'SkyGlass')

# ================================================================= materials
def mats5():
    K.default_materials(); m = K.material
    K.finish('Wall', 'render_smooth', (.795, .735, .62), flake=.006, brick=.0, under=(.66, .62, .54), soot=.40, streaks=.75, plinth=0, patches=1.2, crack=.3, atlas=4096)
    K.finish('Trim', 'limestone', (.665, .61, .505), soot=.60, streaks=.7, plinth=0, atlas=4096)
    K.finish('Stone', 'limestone', (.575, .505, .415), soot=.45, streaks=.5, plinth=0, atlas=2048)
    K.finish('Base', 'limestone', (.645, .59, .495), soot=.55, streaks=.8, plinth=1.4, damp=.45, atlas=4096)
    K.finish('Yard', 'render_smooth', (.82, .79, .73), soot=.40, streaks=.6, plinth=.5, atlas=2048)
    m('RoofGrey', 'metal_grey', (.52, .52, .505), res=2048); m('CrestGrey', 'concrete', (.60, .595, .565)); m('Timber', 'wood_paint', (.225, .165, .125)); m('Frame', 'wood_paint', (.21, .13, .095)); m('Zinc', 'metal_grey', (.42, .425, .375), res=512); m('GutterDark', 'metal_grey', (.27, .275, .26), res=512)
    m('TileGreen', color=(.31, .405, .335), rough=.42); m('TileBlue', color=(.20, .28, .32), rough=.42); m('TileTurq', color=(.36, .48, .48), rough=.40); m('TileCream', color=(.53, .52, .415), rough=.45); m('Terracotta', 'concrete', (.42, .345, .28)); m('BlockStone', 'limestone', (.47, .405, .32)); m('BrownStone', 'limestone', (.63, .575, .49))
    m('ShutterBrown', color=(.37, .33, .27), rough=.6); m('IronBlue', color=(.07, .085, .11), rough=.45, metal=.3); m('Brass', color=(.72, .55, .25), rough=.3, metal=.9); m('Granite', 'concrete', (.27, .27, .28)); m('Sign', color=(.17, .165, .18), rough=.5); m('Awning', color=(.47, .42, .365), rough=.9, two=True); m('AwningNavy', color=(.09, .10, .17), rough=.9, two=True); m('SkyGlass', color=(.20, .25, .29), rough=.08); m('Hedge', color=(.10, .17, .075), rough=1., two=True); m('HedgeLight', color=(.155, .235, .10), rough=.9, two=True); m('DishWhite', color=(.82, .82, .79), rough=.5)

# ================================================================= Piata Romana 5
def petrascu(path):
    K.clear(); mats5(); P0, P1, P3, P5, P6, P7 = map(A, ((-99.62, 108.48), (-107.34, 98.12), (-77.86, 90.92), (-83.81, 111.64), (-89.03, 110.76), (-90.21, 104.51)))
    n1, n2, n3 = nv(219.4), nv(168), nv(77); d1, d2, d3 = dv(n1), dv(n2), dv(n3); SET, TW, SQ, CH, LB = 2.0, 4.28, 9.85, .72, 16.9
    M0 = P1 - n1 * SET; Q0, Q1, Q2 = M0 + d1 * 18.32, A([-90.62, 86.61]), A([-88.84, 86.75]); Q3 = P3 - d2 * SQ; E = P3 + d3 * LB
    B = K.City().building(171045146, outline=[P0, P1, P1 + d1 * TW, M0 + d1 * TW, Q0, Q1, Q2, Q3, P3 - d2 * CH, P3 + d3 * CH, E, P5, P6, P7], h=13.7).describe(); O = B.origin; G = K.Geo('no5_petrascu', B, seed=5)
    FT, FR, FA, FB_, FC, FS, FH, FE = B.F[1], B.F[2], B.F[4], B.F[5], B.F[6], B.F[7], B.F[8], B.F[9]; FM = K.Frame(M0 - O, d1, 18.32, 'main', 0, B.F[3].m1); street = [FM, FA, FB_, FC, FS, FH, FE]; s_ = lambda u: u + SQ; e_ = lambda u: u - CH
    ZW, ZM = 2.62, 11.72
    # ---- basement, ribs and ledge, moulding, tile frieze, eaves: all round the street sides
    doorC, doorS = 6.56, s_(-8.18); cut = {'main': [(doorC, 2.04)], 'E7': [(doorS, 2.04)]}; bw = {'main': [(10.6, 1.0, .30, .70), (15.2, 1.0, .30, .70)], 'E5': [(.9, .7, .30, .65)], 'E7': [(s_(-3.35), 1.25, .30, .65)], 'E9': [(e_(x), .8, .30, .95) for x in (2.5, 5.0, 8.2, 9.8, 12.6)]}
    for f in [FT, FR] + street:
        G.use(f); u0 = TW if f is FM else 0; ops = [K.Op(0, 0, 0, 0, pts=K.rect(u - w / 2, 1.4, u + w / 2, 2.62), reveal=.45) for u, w in cut.get(f.name, ())]; bo = [K.Op(u, z, w, h, reveal=.28) for u, w, z, h in bw.get(f.name, ())]
        order = [FT, FR] if f in (FT, FR) else street; i_ = order.index(f); x0 = max(0, .05 * K._bend(order[i_ - 1].d, f.d)) if i_ else 0; x1 = max(0, .05 * K._bend(f.d, order[i_ + 1].d)) if i_ + 1 < len(order) else 0
        G.wall((u0 - x0, -.05, f.L + x1, 2.62), ops + bo, 'Base', n=.05, raised=K.blocks(u0, f.L, .05, 1.45, .45, 1.0, .012, .012) if f in (FT, FR, FE, FH) else ())
        for o in bo: G.plate(o.poly, -.24, -.22, 'Dark'); grille(G, o.u - o.w / 2, o.u + o.w / 2, o.z, o.z + o.h, -.03)
        xs = [u0] + [x for u, w in cut.get(f.name, ()) for x in (u - w / 2 - .30, u + w / 2 + .30)] + [f.L]
        for a, b in zip(xs[::2], xs[1::2]):
            if f is FT: continue
            zr = 1.52 if f in (FE, FH, FR) else .34; G.bar(a, zr - .08, b, zr, .04, .085, 'Base', .008); xs_ = [a + .01] + [y for q in bo if zr < 1 and a < q.u < b for y in (q.u - q.w / 2 - .09, q.u + q.w / 2 + .09)] + [b - .01]
            for a_, b_ in zip(xs_[::2], xs_[1::2]): ribs(G, a_, b_, zr, 2.50, .05)
            for a_, b_ in zip(xs_[1:-1:2], xs_[2:-1:2]): ribs(G, a_, b_, 1.14, 2.50, .05); G.bar(a_, 1.06, b_, 1.14, .04, .085, 'Base', .008)
    led = [(0, 0), (.09, .0), (.10, .05), (.13, .07), (.17, .08), (.17, .19), (.15, .22), (0, .27)]
    for fs in ([FT, FR], [FM, FA, FB_, FC, FS, FH, FE]):
        for i, f in enumerate(fs):
            G.use(f); xs = [TW if f is FM else 0] + [x for u, w in cut.get(f.name, ()) for x in (u - w / 2 - .02, u + w / 2 + .02)] + [f.L]
            for j, (a, b) in enumerate(zip(xs[::2], xs[1::2])): G.run(a, b, 2.48, led, 'Trim', ends=(K._bend(fs[i - 1].d, f.d) if j == 0 and i else 'cut', K._bend(f.d, fs[i + 1].d) if b == f.L and i + 1 < len(fs) else 'cut'), drip=.8)
    G.wrap(street, ZM - .03, [(0, 0), (.03, 0), (.035, .03), (.06, .045), (.07, .07), (.13, .09), (.13, .14), (.11, .16), (0, .17)], 'Trim', drip=.9)
    for f in street:
        G.use(f); u0 = 3.6 if f is FM else 0; G.dentils(u0 + .02, f.L - .02, ZM - .055, .028, .045, .03, .045, 'Trim'); G.bar(u0, ZM + .1, f.L, 13.5, -.25, 0, 'BlockStone', 0); tile_frieze(G, u0, f.L, ZM + .13, .70)
        k = max(1, round((f.L - u0) / .60)); p = (f.L - u0) / k; us = [u0 + p * (i + .5) for i in range(k)]; G.dentils(u0 + .03, f.L - .03, 12.62, .07, .055, .05, .10, 'BlockStone')
        G.put(K.box(p * .30, .30, .11, .02), 'BlockStone', [(u, 12.98, .06) for u in us]); G.put(K.box(p * .62, .26, .06, .03), 'BlockStone', [(u + p / 2, 12.96, .04) for u in us if u + p * .8 < f.L]); t = np.linspace(0, math.tau * 1.1, 14)
        G.put(K.tube(np.c_[(.02 + .012 * t) * np.cos(t), (.02 + .010 * t) * np.sin(t), np.full(14, .075)], .014, 4), 'BlockStone', [(u + p / 2 + x, 12.96, 0) for u in us if u + p * .8 < f.L for x in (-.09, .09)])
        r = [(0, 13.10), (.16, 13.08), (.22, 13.14), (.55, 13.11), (.62, 13.04), (.74, 13.04), (.80, 13.09), (.98, 13.10), (1.02, 13.16), (1.02, 13.27), (0, 13.42)]; G.put(K.extrude(r, -.055, .055, 'u'), 'Timber', [(u, 0, 0) for u in us])
        for nn in (.42, .68): G.bar(u0 + .15, 13.18, f.L - .15, 13.30, nn - .03, nn + .03, 'Timber', .004)
    G.wrap(street, 12.50, [(0, 0), (.05, 0), (.06, .04), (.09, .06), (.09, .11), (0, .12)], 'BlockStone', drip=0); G.wrap(street, 12.72, [(0, 0), (.10, 0), (.13, .03), (.13, .06), (0, .08)], 'BlockStone', drip=0); G.wrap(street, 13.12, [(0, 0), (.06, 0), (.10, .05), (.10, .10), (0, .10)], 'BlockStone', drip=0)
    G.wrap(street, 13.27, [(0, .14), (1.06, 0), (1.06, .05), (0, .19)], 'Timber', drip=0); g = np.radians(np.linspace(180, 360, 9)); G.wrap(street, 13.33, [(1.05, -.02)] + [(1.125 + .075 * math.cos(a), .02 + .085 * math.sin(a)) for a in g] + [(1.20, .035), (1.05, .05)], 'GutterDark', drip=0)
    for f in street: G.use(f); k = max(1, round(f.L / 2.3)); G.put(K.box(.13, .13, .025, .006), 'GutterDark', [(f.L * (i + .5) / k, 13.30, 1.21) for i in range(k) if not (f is FM and f.L * (i + .5) / k < 4)])

    # ---- tower
    G.use(FT); lo = K.Op(2.10, 2.90, 2.02, 2.34, reveal=.32); up = K.Op(2.12, 7.52, 1.51, 2.71, reveal=.30); tr = [(K.rect(.95, 7.5, 3.30, 10.55), .03), (K.rect(1.10, 10.5, 3.15, 11.05), .03)]
    G.wall((0, ZW, TW, 11.45), [lo, up], 'Wall', raised=tr); G.window(lo, 'Frame', leaves=3, bars=(1, 1), transom=1.72, top=(3, 1), curtain='sides'); G.window(up, 'Frame', leaves=3, bars=(1, 1), transom=2.05, top=(3, 1), curtain='sheer'); G.roller_shutter(1.365, 2.875, 7.52, 10.23, n=-.10, closed=.14, mat='ShutterBrown', case=.14, case_d=.02); G.bar(1.09, 5.10, 3.11, 5.24, -.2, -.1, 'ShutterBrown', .01)
    G.run(1.05, 3.20, 10.95, [(0, 0), (.04, 0), (.05, .05), (.10, .09), (.12, .11), (.12, .15), (0, .17)], 'Trim'); G.dentils(1.08, 3.17, 10.86, .07, .06, .05, .06, 'Trim')
    for x in (.84, 3.41): G.tube([(x, 8.1, .015), (x, 10.1, .015)], .022, 'Trim'); G.put(K.box(.09, .09, .05, .008), 'Trim', [(x, 8.05, .02), (x, 10.15, .02)])
    G.run(1.12, 3.12, 7.36, K.profile('sill', .14, .20), 'Trim', drip=.8); G.wall((1.22, 6.30, 3.02, 7.37), (), 'Trim', n=.13, raised=[(np.r_[[(c - .17, 6.42), (c + .17, 6.42)], K.arc_path(c, 7.10, .34, .15)], -.10) for c in (1.56, 2.12, 2.68)]); G.run(1.09, 3.15, 6.12, K.profile('string', .20, .24), 'Trim', drip=.8)
    for x in (1.35, 2.89): G.bracket(x, 6.13, .20, .22, .20, 'Trim')
    for x in (1.84, 2.40): G.bar(x - .035, 6.38, x + .035, 7.2, .12, .165, 'Trim', .01)
    # upper stage of the tower: four sides of a box 3.84 x 4.4, twin arched loggia, tiles, cap
    TB = [P1 - O, P1 + d1 * 3.84 - O, P1 + d1 * 3.84 - n1 * 4.4 - O, P1 - n1 * 4.4 - O]; TF = [K.Frame(TB[i], TB[(i + 1) % 4] - TB[i], np.hypot(*(TB[(i + 1) % 4] - TB[i])), 'T%d' % i) for i in range(4)]
    tops = [K.Op(u, 12.42, w, 1.70, 'arch', reveal=.34) for u, w in ((1.20, 1.0), (2.62, 1.0))]
    for i, f in enumerate(TF):
        G.use(f); G.wall((0, 11.4, f.L, 15.4), tops if i == 0 else (), 'Wall', raised=[(K.rect(c - .55, 11.62, c + .55, 12.18), -.03) for c in (1.33, 2.52)] if i == 0 else ()); G.bar(0, 15.02, f.L, 15.12, 0, .06, 'Timber'); k = 7; G.put(K.box(.10, .13, .92, .01), 'Timber', [(f.L * (j + .5) / k, 15.20, .46) for j in range(k)])
        if i == 0:
            q = np.r_[[(0, 13.75), (0, 15.02), (3.84, 15.02), (3.84, 13.75)], np.c_[2.62 + .82 * np.cos(np.linspace(0, 2.62, 14)), 13.62 + .82 * np.sin(np.linspace(0, 2.62, 14))], np.c_[1.20 + .82 * np.cos(np.linspace(.52, math.pi, 14)), 13.62 + .82 * np.sin(np.linspace(.52, math.pi, 14))]]; G.plate(q, .0, .025, 'TileBlue')
        else: G.plate(K.rect(.05, 14.0, f.L * (.72 if i == 1 else 1), 15.02), 0, .025, 'TileBlue')
        rg = np.random.default_rng(7 + i); L = K.lathe([(0, -.5), (.35, -.2), (.4, .1), (0, .5)], 6); pts = [(x, z) for x in np.arange(.1, f.L * (.70 if i == 1 else .99), .115) for z in np.arange(13.86, 14.98, .12)]
        pts = [(x, z) for x, z in pts if (i == 0 and all(math.hypot(x - c, z - 13.62) > .90 for c in (1.2, 2.62))) or (i and z > 14.05)]
        for j, (x, z) in enumerate(pts): G.put(L, ('TileGreen', 'TileGreen', 'TileTurq', 'TileCream')[(j * 7 + int(x * 9)) % 4 if (j % 5) else 3], (x + rg.uniform(-.02, .02), z + rg.uniform(-.02, .02), .03), ('n', rg.uniform(0, 360)), (.075, .15, .035))
        k = round(f.L / .33)
        if i in (0, 1): G.put(K.box(.02, .50, .02), 'Trim', [(x, 11.9, -.012) for c in (1.33, 2.52) for x in np.linspace(c - .48, c + .48, 9)]) if i == 0 else None
    G.use(TF[0]); [G.window(K.Op(o.u, o.z, o.w, o.h, 'arch', reveal=.40), 'Frame', leaves=2, bars=(1, 1), curtain='none', n=-.36) for o in tops]
    for o in tops: t = np.linspace(0, math.pi, 21); G.sweep(np.c_[o.u + .5 * np.cos(t), 13.62 + .5 * np.sin(t)], [(0, 0), (0, .04), (.26, .04), (.28, .06), (.33, .06), (.33, 0)], 'Trim')
    G.run(.45, 3.35, 12.27, K.profile('sill', .15, .14), 'Trim', drip=.8)
    for u in (.66, 1.91, 3.16): G.put(K.lathe([(.16, 12.42), (.16, 12.50), (.12, 12.54), (.115, 13.25), (.14, 13.28), (.14, 13.32)], 18), 'Trim', (u, 0, -.10)); G.bar(u - .19, 13.32, u + .19, 13.62, -.30, .07, 'Trim', .02)
    # buttress strip on the corner of the tower: proud, with a moulded and weathered cap, ending on a small ledge
    G.use(FR); G.wall((0, ZW, FR.L, 11.45), (), 'Wall'); G.use(FT); G.bar(3.82, 3.72, TW + .07, 11.24, -SET + .02, .07, 'Wall', .01); G.add(*K.loft([[(3.78, z, -SET + .02), (x, z, -SET + .02), (x, z, y), (3.78, z, y)] for z, x, y in ((3.56, TW + .02, .02), (3.66, TW + .12, .12), (3.74, TW + .12, .12))]), 'Trim')
    G.add(*K.loft([[(3.76 + i, z, -SET + .02), (x, z, -SET + .02), (x, z, y), (3.76 + i, z, y)] for z, x, y, i in ((11.20, TW + .08, .08, 0), (11.26, TW + .16, .16, -.03), (11.34, TW + .24, .24, -.05), (11.42, TW + .24, .24, -.05), (11.44, TW + .20, .20, 0), (12.16, 3.90, -.02, 0))]), 'Trim'); G.dentils(3.80, TW + .06, 11.12, .06, .05, .04, .05, 'Trim', n=.07); G.awning(.10, 3.55, 2.62, .50, 1.7, .26, 'AwningNavy')
    # tower cap: eaves, bent pyramid, collar and spike
    f0 = TF[0]; e = .95; c = (TB[0] + TB[2]) / 2; dd, nn = f0.d, f0.nrm
    def ring(hu, hn, z): return [(*(c + dd * a * hu + nn * b * hn), z) for a, b in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
    R = [ring(1.92 + e, 2.2 + e, 15.28), ring(1.92 + .35, 2.2 + .30, 15.86), ring(.62, .62, 18.08), ring(.40, .40, 18.32)]; V = [A(r) for r in R]
    for a, b, m in ((V[0], V[1], 'RoofGrey'), (V[1], V[2], 'RoofGrey')):
        for i in range(4): Q_ = [a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]]; G.roof_plane(Q_, m, None); battens(G, Q_, 0)
    G.use(K.WORLD()); wx = lambda P: [(x, z, -y) for x, y, z in P]
    for i in range(4): G.add(*K.tube(wx([V[0][i], V[1][i], V[2][i]]), .035, 6), 'RoofGrey'); G.add(*K.tube(wx([V[0][i], V[0][(i + 1) % 4]]), 0, wh=(.05, .16)), 'GutterDark')
    two(G, A(wx(V[0])) - [0, .03, 0], 'Timber'); rr = lambda s, z: [(x, z, -y) for x, y, _ in ring(s, s, 0)]; G.add(*K.loft([rr(.82, 17.86), rr(.80, 17.94), rr(.55, 18.24), rr(.30, 18.62), rr(.17, 18.78)]), 'CrestGrey')
    G.put(K.lathe([(.14, 18.72), (.16, 18.84), (.09, 18.90), (.12, 18.98), (.07, 19.08), (.045, 19.5), (.07, 19.55), (.03, 19.62), (.05, 19.74), (.03, 19.80), (.045, 19.86), (0, 19.95)], 12), 'CrestGrey', (c[0], 0, -c[1]))

    # ---- main Boulevard Catargiu wall
    G.use(FM); R, wo = [], []; spring = 6.16 - 1.69
    pd = K.Op(0, 0, 0, 0, pts=arch(doorC, spring, 1.66, 2.62), reveal=.30); pw = K.Op(0, 0, 0, 0, pts=arch(10.605, spring, 1.66, 2.75), reveal=.30); b1, b2 = K.Op(6.735, 6.95, 1.69, 3.50, reveal=.30), K.Op(10.705, 6.95, 1.63, 3.50, reveal=.30)
    for o in (b1, b2): R.append((teeth(o.u, 2.02, 6.9, 10.92, 11.32), -.09))
    h3, r3 = hood_window(G, 15.38, 7.67, 1.72, 2.92, shutter=.12); g3 = K.Op(15.24, 2.86, 2.10, 2.83, reveal=.32)
    G.wall((TW - .1, ZW, FM.L, 11.9), [pd, pw, b1, b2, h3, g3], 'Wall', raised=R + r3); zw = portal(G, doorC, 2.72, spring); zw = portal(G, 10.605, 2.90, spring); tymp_window(G, 10.605, 2.90, spring, 1.04); G.bar(8.80, 2.70, 12.40, 2.905, -.42, .16, 'Trim', .015); dop = K.Op(doorC, 1.4, 2.04, spring + 1.02 - 1.4, 'arch', reveal=.62); iron_door(G, dop, 4.32, 'lattice')
    for s in (-1, 1): G.bar(*sorted((doorC + s * 1.02, doorC + s * 1.34))[:1], 1.40, sorted((doorC + s * 1.02, doorC + s * 1.34))[1], 2.74, -.60, .07, 'Stone', .01)
    for o, cl in ((b1, 1.), (b2, 1.)): balcony_door(G, o, cl)
    stone_balcony(G, 4.50, 12.72, (4.78, 8.61, 12.44), 1.16); star_rosette(G, 15.25, 7.09, .35); studded(G, 15.24, 2.86, 2.10, 2.83); G.window(g3, 'Frame', leaves=3, bars=(1, 1), transom=2.12, top=(3, 1), curtain='sides'); G.bar(14.19, 5.54, 16.29, 5.69, -.2, -.1, 'ShutterBrown', .01)
    G.awning(13.0, 18.1, 2.84, .55, 1.45, .24, 'Awning', n=.17); G.bar(16.32, 7.83, 17.18, 11.10, .05, .17, 'Sign', .01); G.put(K.box(.04, .04, .08), 'Iron', [(x, z, .03) for x in (16.5, 17.0) for z in (8.2, 10.7)])
    for u, z1 in ((12.62, 13.2), (17.30, 13.2)): G.downpipe(u, .25, 12.0, n=.20, r=.062, top=(u - .35, 13.24, 1.10)); G.put(K.lathe([(.066, -.12), (.085, -.10), (.09, .08), (.078, .12), (.066, .12)], 16), 'Zinc', [(u, 9.3, .20), (u, 5.0, .20)])
    G.downpipe(4.60, .25, 12.0, n=.20, r=.062, top=(4.75, 13.28, 1.05)); G.put(K.lathe([(.066, -.12), (.085, -.10), (.09, .08), (.066, .12)], 16), 'Zinc', [(4.60, 9.3, .20)]); lantern(G, 4.72, 4.55); lantern(G, 8.60, 4.65); G.bar(4.95, 3.55, 5.02, 3.8, 0, .1, 'ACWhite'); G.cable([(4.4, 6.9, .03), (4.45, 5.2, .02), (4.72, 4.75, .03)]); G.cable([(13.0, 11.6, .02), (15.2, 11.58, .03), (18.3, 11.6, .02)], .007, .004)
    stairs(G, doorC, 2.30, 1.40, n0=.05); a = np.radians(np.linspace(0, 90, 9)); V, F = K.loft([np.c_[np.full(9, u), .9 + .75 * np.sin(a), .10 + .95 * np.cos(a)] for u in (9.0, 12.3)], closed=False, caps=False); G.add(V, F, 'IronRust'); G.add(V - [0, .02, .02], K._flip(F), 'IronRust')
    for u in np.arange(9.0, 12.35, .11): G.tube(np.c_[np.full(9, u), .9 + .76 * np.sin(a), .10 + .96 * np.cos(a)], .018, 'Iron', 5)
    FM.mark('stain', 4.9, 3.0, .9, 3.2, k=.5).mark('patch', 13.4, 4.2, .9, 1.3, (.80, .76, .68), .7).mark('flake', 13.05, 2.8, .5, .7).mark('patch', 17.7, 5.8, .8, 1.0, (.86, .81, .71), .6).mark('stain', 8.6, 9.4, 1.6, 1.5, k=.3); FT.mark('stain', 3.9, 9.6, .7, 1.7, k=.45).mark('patch', .5, 5.6, .8, 1.2, (.80, .755, .66), .6)

    # ---- bow with the open loggia
    CAP, SPR = 9.86, 10.56; cfg = ((FA, .72, FA.L, 1.24, .50, (.98,)), (FB_, 0, FB_.L, FB_.L / 2, .88, ()), (FC, 0, 1.40, .74, .62, (1.17,)))
    for f, a0, a1, uc, w, cols in cfg:
        G.use(f); L = f.L; ar = K.Op(0, 0, 0, 0, pts=np.r_[[(uc - w / 2, SPR), (uc + w / 2, SPR)], K.arc_path(uc, SPR, w, w / 2)[0:]], reveal=.34); gw = K.Op(L / 2 if f is FB_ else (1.02 if f is FA else .98), 2.88, .62, 2.70, reveal=.30)
        G.wall((0, ZW, L, 6.45), [gw], 'Wall'); G.window(gw, 'Frame', leaves=1, bars=(1, 1), transom=2.02, top=(1, 1), curtain='sheer'); G.roller_shutter(gw.u - .31, gw.u + .31, 2.88, 5.58, n=-.10, closed=(.42, .22, .5)[(FA, FB_, FC).index(f)], mat='ShutterBrown', case=.14, case_d=.02)
        G.run(gw.u - .40, gw.u + .40, 5.90, [(0, 0), (.03, 0), (.04, .05), (.09, .08), (.10, .12), (.10, .15), (0, .17)], 'Trim'); G.dentils(gw.u - .37, gw.u + .37, 5.865, .035, .07, .02, .04, 'Trim')
        G.wall((0, SPR, L, 11.9), [ar], 'Wall', back=-.34); t = np.linspace(0, math.pi, 19); G.sweep(np.c_[uc + w / 2 * np.cos(t), SPR + w / 2 * np.sin(t)], [(0, 0), (0, .02), (.23, .02), (.235, .05), (.30, .06), (.30, 0)], 'Trim'); G.sheet(0, L, SPR, -.34, 'Trim') if False else None
        for x0, x1 in ((0, a0), (a1, L)):
            if x1 - x0 > .05: G.wall((x0, 7.8, x1, SPR + .02), (), 'Wall', back=-.4); G.bar(x0, 7.8, x1, SPR, -.40, -.36, 'Wall', 0)
        for x in (a0, a1):
            if .05 < x < L - .05: two(G, [(x, 7.8, 0), (x, SPR, 0), (x, SPR, -.4), (x, 7.8, -.4)], 'Wall')
        for x in cols: column(G, f.world(A([x, 0, -.17])), math.degrees(math.atan2(f.nrm[0], f.nrm[1])), CAP, SPR, .135)
        # inner wall with French windows
        ni = -.80; z0 = 7.86; g0, g1 = {'E4': (-.25, L - .41), 'E5': (.40, L - .40), 'E6': (.41, 2.05)}[f.name]; iw = K.Op((g0 + g1) / 2, z0, g1 - g0 - .10, 3.12, reveal=.08)
        with G.at(0, 0, ni): G.wall((g0, z0 - .02, g1, 11.45), [iw], 'Timber'); G.window(iw, 'Frame', leaves=2, bars=(1, 1), transom=2.15, top=(2, 1), curtain='none', depth=1.6)
        if f is FA: G.wall((-.9, z0 - .02, -.2, 11.45), (), 'Wall', n=ni)
        if f is FC: G.wall((2.0, z0 - .02, L + .2, 11.45), (), 'Wall', n=ni)
    pr = [(0, -.02), (.05, 0), (.06, .04), (.10, .08), (.12, .10), (.12, .16), (.16, .18), (.16, .24), (.13, .30), (.09, .33), (.09, .37)]; top = [(.09, 1.16), (.11, 1.17), (.12, 1.22), (.17, 1.25), (.18, 1.36), (.20, 1.38), (.20, 1.48), (.17, 1.52), (-.36, 1.52)]; bow = [FA, FB_, FC]; G.wrap(bow, 6.38, pr, 'Trim', drip=.9); G.wrap(bow, 6.38, top, 'Trim', drip=.9)
    for i, f in enumerate(bow):
        G.use(f); m0, m1 = (0 if f is FA else .09 * math.tan(K._bend(bow[i - 1].d, f.d))), 0; ext = .09 * abs(K._bend(FA.d, FB_.d)); x0, x1 = -(ext if i else 0), f.L + (ext if i < 2 else 0); c = f.L / 2; hw = .62 if f is FB_ else .52
        G.wall((x0, 6.72, x1, 7.58), (), 'Trim', n=.09, raised=[(K.rect(c - hw, 6.84, c + hw, 7.46), -.03), (K.rect(c - hw + .07, 6.91, c + hw - .07, 7.39), .0), (K.rect(c - hw + .11, 6.95, c + hw - .11, 7.35), -.02)])
        f.drip(0, f.L, 6.4, 1.4, .6)
    poly = [f.o + f.d * 0 for f in bow] + [FC.o + FC.d * FC.L, M0 + d1 * 17.4 - n1 * 1.5 - O]; fl = A(poly)
    for z, up in ((7.84, 1), (11.42, -1)): t = K.tess(fl); G.xyz(np.c_[fl, np.full(len(fl), z)], [t if up > 0 else t[:, ::-1]], 'Trim')
    for p, b in ((Q1 - O, 197.5), (Q2 - O, 149)): n_ = nv(b); column(G, A([*(p - n_ * .20), 0]), b, CAP, SPR, .155, True)
    G.cable([tuple(0 for _ in ())] and [(0, 0, 0), (0, 0, .001)], .001) if False else None

    # ---- front to the square
    G.use(FS); pd = K.Op(0, 0, 0, 0, pts=arch(doorS, spring, 1.66, 2.62), reveal=.30); b3 = K.Op(doorS, 6.95, 1.60, 3.52, reveal=.30); h4, r4 = hood_window(G, s_(-3.49), 7.8, 1.70, 2.68, curtain='sheer'); g4 = K.Op(s_(-3.42), 2.87, 2.10, 2.65, reveal=.32)
    G.wall((0, ZW, FS.L, 11.9), [pd, b3, h4, g4], 'Wall', raised=[(teeth(doorS, 1.85, 6.9, 10.95, 11.36), -.09)] + r4); portal(G, doorS, 2.72, spring); dop = K.Op(doorS, 1.4, 2.04, spring + 1.02 - 1.4, 'arch', reveal=.62); iron_door(G, dop, 4.32, 'panes')
    for s in (-1, 1): G.bar(sorted((doorS + s * 1.02, doorS + s * 1.34))[0], 1.40, sorted((doorS + s * 1.02, doorS + s * 1.34))[1], 2.74, -.60, .07, 'Stone', .01)
    balcony_door(G, b3, 0); stone_balcony(G, doorS - 1.90 + .28, doorS + 2.06, (doorS - 1.34, doorS + 1.78), 1.16, cuts=4); star_rosette(G, s_(-3.33), 7.11, .33); studded(G, s_(-3.42), 2.87, 2.10, 2.65); G.window(g4, 'Frame', leaves=3, bars=(1, 1), transom=2.0, top=(3, 1), curtain='sides'); G.roller_shutter(g4.u - 1.05, g4.u + 1.05, 2.87, 5.52, n=-.10, closed=.36, mat='ShutterBrown', case=.14, case_d=.02)
    G.downpipe(s_(-5.45), .25, 12.0, n=.20, r=.062, top=(s_(-5.15), 13.24, 1.10)); G.put(K.lathe([(.066, -.12), (.085, -.10), (.09, .08), (.066, .12)], 16), 'Zinc', [(s_(-5.45), 9.3, .20), (s_(-5.45), 5.0, .20)]); G.bar(s_(-1.96), 7.86, s_(-.98), 11.05, .05, .17, 'Sign', .01); lantern(G, s_(-5.95), 4.65); stairs(G, doorS, 2.30, 1.40, n0=.05, wall='Trim')
    for s in (-1, 1): G.wall(K.rect(*sorted((doorS + s * 1.02, doorS + s * 1.42))[:1], 11.0, sorted((doorS + s * 1.02, doorS + s * 1.42))[1], 11.28), (), 'Stone', n=.012)
    FS.mark('patch', s_(-6.3), 8.6, .7, 1.3, (.86, .81, .71), .6).mark('stain', s_(-1.2), 3.0, .8, 1.6, k=.4).mark('flake', s_(-.95), 2.8, .3, .5)
    # ---- rounded corner: thick engaged column on a small corbel
    G.use(FH); G.wall((0, ZW, FH.L, 11.9), (), 'Wall'); cx = FH.L / 2
    with G.at(cx, 0, -.10): G.put(K.lathe([(.46, 4.62), (.46, 11.72)], 36), 'Wall'); G.put(K.lathe([(.40, 4.36), (.50, 4.38), (.54, 4.44), (.50, 4.50), (.48, 4.54), (.47, 4.62)], 36), 'Trim'); G.put(K.loft([[(x * w, z, y * w) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, z in ((.20, 3.62), (.34, 3.80), (.44, 3.88), (.52, 3.90), (.52, 4.02), (.50, 4.04), (.50, 4.30), (.54, 4.32), (.54, 4.38))]), 'Trim')
    G.use(FE); G.downpipe(.42, .25, 12.0, n=.20, r=.062, top=(.55, 13.24, 1.10)); G.put(K.lathe([(.066, -.12), (.085, -.10), (.09, .08), (.066, .12)], 16), 'Zinc', [(.42, 9.3, .20), (.42, 5.0, .20)])

    # ---- Strada Caderea Bastiliei side: three bays
    G.use(FE); hs, gs, Rr = [], [], []
    for i, x in enumerate((3.30, 9.71, 14.64)):
        o, r = hood_window(G, e_(x), 7.8, 1.70, 2.68, shutter=(.18, .16, 1.)[i], curtain='sheer'); hs.append(o); Rr += r; q = K.Op(e_(x) - (.02 if i else .05), 2.87, 2.10, 2.65, reveal=.32); gs.append(q); star_rosette(G, e_(x), 7.11, .33); studded(G, q.u, 2.87, 2.10, 2.65); G.window(q, 'Frame', leaves=3, bars=(1, 1), transom=2.0, top=(3, 1), curtain='sides')
        if i == 2: G.roller_shutter(q.u - 1.05, q.u + 1.05, 2.87, 5.52, n=-.10, closed=1., mat='ShutterBrown', case=.14, case_d=.02)
    G.wall((0, ZW, FE.L, 11.9), hs + gs, 'Wall', raised=Rr); G.downpipe(e_(16.45), .25, 12.0, n=.20, r=.062, top=(e_(16.2), 13.24, 1.10)); bd = K.Op(e_(15.4), .15, .85, 1.75, reveal=.2); G.bar(bd.u - .42, .1, bd.u + .42, 1.42, .04, .075, 'Door', .01); G.ac_unit(e_(16.0), 5.9, .0, .7, .5, .26) if False else None
    r_ = np.random.default_rng(3)
    for i in range(15): FE.mark('scribble', r_.uniform(1, 15.6), r_.uniform(.35, 1.0), r_.uniform(.5, 1.4), r_.uniform(.25, .6), tuple([(.08, .08, .09), (.10, .12, .20), (.45, .12, .10), (.55, .35, .15)][i % 4]), .8, on='Base')
    FE.mark('scribble', e_(7.2), 2.95, .7, .25, (.55, .15, .12), .55); FE.mark('patch', e_(12.2), 3.4, 1.1, 1.0, (.80, .74, .62), .6); FE.mark('stain', e_(6.5), 9.8, 1.4, 1.8, k=.3)
    # ---- sides nobody can see from the street: plain
    G.use(B.F[0]).wall((0, 0, B.F[0].L, 14.6), (), 'Yard')
    for i in (11, 12, 13):
        f = B.F[i]; G.use(f); o = [K.Op(f.L * (j + .5) / n, z, 1.1, 1.7, reveal=.2) for n in (max(1, round(f.L / 3.4)),) for j in range(n) for z in (3.5, 8.2)]; G.wall((0, 0, f.L, 13.6), o, 'Yard'); [G.window(q, 'Frame', curtain='sheer') for q in o]; G.eaves(0, f.L, 13.35, .5)
    roof5(G, B, O, M0, n1, d1, n2, d2, P3, n3, d3, E, P0, P5, P6, P7, Q0, Q1, Q2, Q3, CH)
    # ---- fence and yard
    y = lambda u, n: tuple(M0 + d1 * u + n1 * n - O); ys = lambda u, n: tuple(P3 + d2 * u + n2 * n - O); fx = 4.6; sl = lambda u: ys(u, .6 + (-.5 - u) * 3.0 / 7.2); a, b = A(sl(-.5)), A(sl(-7.7)); lo_, hi_ = 0., 9.
    for _ in range(60): t = (lo_ + hi_) / 2; p = a + (b - a) * t; lo_, hi_ = (t, hi_) if n1 @ (p + O - M0) < fx else (lo_, t)
    v = tuple(p); uv = float((A(v) + O - M0) @ d1)
    fence(G, [y(.0, fx), y(5.2, fx)]); gate(G, y(5.4, fx), y(7.7, fx)); fence(G, [y(7.9, fx), v]); fence(G, [v, sl(-9.45)]); gate(G, sl(-9.25), sl(-7.05)); fence(G, [sl(-6.85), sl(-.5)])
    for a, b in ((y(8.1, fx - .16), y(uv - .3, fx - .16)), (y(.1, fx - .16), y(5.1, fx - .16))): a, b = A(a), A(b); L = np.hypot(*(b - a)); G.use(K.Frame(a, b - a, L, 'hedge')); hedge(G, L, .42, 1.62)
    G.use(K.WORLD()); yd = A([y(0, 0), y(0, fx), v, sl(-.5), ys(-.6, 0), tuple(Q3 - O), tuple(Q2 - O), tuple(Q1 - O), tuple(Q0 - O)]); t = K.tess(yd); G.xyz(np.c_[yd, np.full(len(yd), .02)], [t], 'Granite')
    return G.export(path)
def hedge(G, L, z0, z1):
    r = np.random.default_rng(int(L * 100)); k = int(L * 560); V = []; F = []
    c = np.c_[r.uniform(0, L, k), r.uniform(z0, z1, k), r.uniform(-.05, .05, k)]; a = r.uniform(0, 6.28, (k, 1)); t = np.c_[np.cos(a), np.sin(a), r.uniform(-.5, .5, (k, 1))] * .055; s = np.c_[-np.sin(a), np.cos(a), r.uniform(-.5, .5, (k, 1))] * .03
    G.bar(0, z0, L, z1 - .03, -.03, .03, 'Hedge', 0); V = np.stack([c - t - s, c + t - s, c + t + s, c - t + s], 1).reshape(-1, 3); q = np.arange(4 * k).reshape(-1, 4); G.add(V[q[::3]].reshape(-1, 3), [np.arange(4 * len(q[::3])).reshape(-1, 4)], 'HedgeLight'); G.add(V[np.delete(q, np.s_[::3], 0)].reshape(-1, 3), [np.arange(4 * (k - len(q[::3]))).reshape(-1, 4)], 'Hedge')
def column(G, p, bearing, cap, spr, r, corner=False):
    """Loggia column with a spiral shaft, beaded edges and a cube capital, at a point given in building coordinates."""
    f = G.F; n = nv(bearing); G.use(K.Frame(A(p[:2]), dv(n), 1, 'col%d' % int(1000 * abs(p[0])))); z0 = 7.90; G.bar(-r * 1.45, z0, r * 1.45, z0 + .09, -r * 1.45, r * 1.45, 'Trim', .01); G.put(K.lathe([(r * 1.4, z0 + .09), (r * 1.45, z0 + .13), (r * 1.3, z0 + .17), (r * 1.1, z0 + .19), (r * 1.2, z0 + .23), (r * 1.05, z0 + .27)], 24), 'Trim'); G.put(twisted(r, cap - z0 - .29, 2.1, 30, 58, 5, .22), 'Trim', (0, z0 + .25, 0))
    q = np.linspace(0, 1, 40); b = K.lathe([(0, -.012), (.012, 0), (0, .012)], 6)
    for i in range(5): a = math.tau * (i + .5) / 5 - q * 2.1 * math.tau; G.put(b, 'Trim', np.c_[r * .97 * np.sin(a), z0 + .27 + q * (cap - z0 - .32), r * .97 * np.cos(a)])
    w = r * 1.55; G.put(K.lathe([(r * .98, cap - .06), (r * 1.15, cap - .03), (r * 1.0, cap)], 20), 'Trim'); G.put(K.loft([[(x * s, z, y * s) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for s, z in ((r * .95, cap - .01), (w, cap + .16), (w, cap + .46), (w * 1.08, cap + .47), (w * 1.12, cap + .52), (w * 1.2, cap + .60), (w * 1.25, cap + .62), (w * 1.25, spr))]), 'Trim')
    for s in (0, 90, 180, 270):
        with G.at(0, 0, 0, ('z', s)): G.sweep(K.rect(-w * .78, cap + .20, w * .78, cap + .42), [(0, -.02), (0, .018), (.025, .018), (.03, 0)], 'Trim', closed=True, n=w); G.put(K.tube(np.c_[K.circle(0, 0, .055, 12, .07), np.zeros(12)], .012, 4, closed=True), 'Trim', [(x, cap + .31, w + .004) for x in (-w * .38, w * .38)]); G.dentils(-w * 1.05, w * 1.05, cap + .49, .04, .035, .025, .02, 'Trim', n=w * 1.08)
    G.use(f)
def balcony_door(G, o, closed):
    a = o.w / 2; G.window(o, 'Frame', leaves=2, bars=(1, 1), transom=2.62, top=(2, 1), panel=.75, curtain='sheer', frame=.08, leaf=.07); G.run(o.u - a, o.u + a, o.z + 2.56, [(0, 0), (.03, 0), (.045, .04), (.06, .05), (.06, .10), (0, .11)], 'Frame', n=-.22, drip=0); G.dentils(o.u - a + .06, o.u + a - .06, o.z + 2.53, .025, .03, .025, .025, 'Frame', n=-.22)
    if closed: G.roller_shutter(o.u - a, o.u + a, o.z, o.z + o.h, n=-.12, closed=closed, mat='ShutterBrown', case=.18, case_d=.03)
    else: G.bar(o.u - a, o.z + o.h - .15, o.u + a, o.z + o.h, -.22, -.12, 'ShutterBrown', .01)
    for s in (-1, 1): x0, x1 = sorted((o.u + s * 1.04, o.u + s * 1.42)); G.bar(x0, 10.98, x1, 11.28, -.02, .014, 'BrownStone', .003)
    G.sill(o, .06, .06, .04)
    for x in np.linspace(o.u - 1.0 + .23, o.u + 1.0 - .23, 6): G.bar(x - .045, 10.80, x + .045, 10.94, -.09, .0, 'Trim', .012)
def roof5(G, B, O, M0, n1, d1, n2, d2, P3, n3, d3, E, P0, P5, P6, P7, Q0, Q1, Q2, Q3, CH):
    """Hipped roof with a cresting round a flat top, bow cap, dormers, skylights, vent, dish."""
    Z = lambda n: 13.38 + (1.12 - n) * .667 if n > .1 else 14.06 + (.1 - n) * K_
    ZD = 18.40; D, D2, D3 = 5.96, 5.20, 4.20; ks = lambda d: (ZD - 14.06) / (d + .1); K_ = ks(D)      # deck set back from each front, from the triangulated posts
    def X(na, a, nb, b): return np.linalg.solve(A([na, nb]), [a, b])
    cM, cS, cE = n1 @ M0, n2 @ P3, n3 @ P3; hip = lambda na, ca, nb, cb, n: X(na, ca + n, nb, cb + n)
    V = {n: hip(n1, cM, n2, cS, n) for n in (1.12, .1, -D)}; ny = nv(126); ch = lambda n: (X(n2, cS + n, ny, ny @ (P3 - d2 * CH) + n), X(n3, cE + n, ny, ny @ (P3 - d2 * CH) + n)); C0, C1 = ch(1.12), ch(.1); R1 = X(n1, cM - D, n2, cS - D2); R2 = X(n2, cS - D2, n3, cE - D3); q = lambda p, z: (*(p - O), z); m = lambda u, n: M0 + d1 * u + n1 * n
    LE = P0 + (P0 - A([-107.34, 98.12])) * 0; t = (P0 - A([-107.34, 98.12])); LE = A([-107.34, 98.12]) + t * ((n1 @ A([-107.34, 98.12]) - (cM - D)) / -(n1 @ t)); LM = A([-107.34, 98.12]) + t * ((n1 @ A([-107.34, 98.12]) - (cM - 2.3)) / -(n1 @ t)); en = E; RE = en - n3 * D3; z0, z1 = Z(1.12), Z(.1)
    s = .60
    def rf(*P, seam=s): X_ = [q(p, z) for p, z in P]; G.roof_plane(X_, 'RoofGrey', None); battens(G, X_, z0 + .05) if seam == s else None
    rf((m(3.8, 1.12), z0), (V[1.12], z0), (V[.1], z1), (m(3.8, .1), z1)); rf((m(3.8, .1), z1), (V[.1], z1), (R1, ZD), (LE, ZD), (LM, Z(-2.3)), (m(3.8, -2.3), Z(-2.3)))
    rf((V[1.12], z0), (C0[0], z0), (C1[0], z1), (V[.1], z1)); rf((V[.1], z1), (C1[0], z1), (R2, ZD), (R1, ZD)); rf((C0[0], z0), (C0[1], z0), (C1[1], z1), (C1[0], z1), seam=None); rf((C1[0], z1), (C1[1], z1), (R2, ZD), seam=None)
    e0, e1 = en + n3 * 1.12, en + n3 * .1; rf((C0[1], z0), (e0, z0), (e1, z1), (C1[1], z1)); rf((C1[1], z1), (e1, z1), (RE, ZD), (R2, ZD)); DM = A([-91.6, 102.6]); rf((LE, ZD), (R1, ZD), (R2, ZD), (RE, ZD), (DM, ZD), seam=1.2)
    zr = 13.55; rf((RE, ZD), (P5, zr), (P6, zr)); rf((RE, ZD), (P6, zr), (P7, zr), (DM, ZD)); rf((DM, ZD), (P7, zr), (P0, zr), (LE, ZD))
    G.use(K.WORLD()); w = lambda p, z: (p[0] - O[0], z, -(p[1] - O[1]))
    for P in ([(V[1.12], z0), (V[.1], z1), (R1, ZD)], [(C0[0], z0), (C1[0], z1), (R2, ZD)], [(C0[1], z0), (C1[1], z1), (R2, ZD)]): G.add(*K.tube([w(*x) for x in P], .04, 8), 'RoofGrey')
    # bow cap
    bn = [G.b.F[4].nrm, G.b.F[5].nrm, G.b.F[6].nrm]; bc = [bn[i] @ (p - O) for i, p in enumerate((Q0, Q1, Q2))]; sq = n2 @ (P3 - O)
    def bowring(n): a = X(bn[0], bc[0] + n, bn[1], bc[1] + n); b = X(bn[1], bc[1] + n, bn[2], bc[2] + n); c = X(bn[2], bc[2] + n, n2, sq + n); d = X(n1, n1 @ (M0 - O) + n, bn[0], bc[0] + n) if abs(np.cross(n1, bn[0])) > .2 else M0 - O + d1 * 18.0 + n1 * n; return [d, a, b, c]
    ap = A([-90.05, 88.95]) - O; r0, r1 = bowring(1.12), bowring(.35); zc = 13.96; bk = [ap + A([1.5, 2.2]), ap + A([-2.0, 1.8])]
    for i in range(3): G.roof_plane([(*r0[i], z0), (*r0[i + 1], z0), (*r1[i + 1], zc), (*r1[i], zc)], 'RoofGrey', None); G.roof_plane([(*r1[i], zc), (*r1[i + 1], zc), (*ap, 16.70)], 'RoofGrey', None); battens(G, [(*r0[i], z0), (*r0[i + 1], z0), (*r1[i + 1], zc), (*r1[i], zc)], 0, .85, .30); battens(G, [(*r1[i], zc), (*r1[i + 1], zc), (*ap, 16.70)], 0, .85, .30)
    G.roof_plane([(*r1[3], zc), (*bk[0], 14.2), (*ap, 16.70)], 'RoofGrey', None); G.roof_plane([(*bk[1], 14.2), (*r1[0], zc), (*ap, 16.70)], 'RoofGrey', None); G.use(K.WORLD())
    for i in range(4): G.add(*K.tube([(r0[i][0], z0, -r0[i][1]), (r1[i][0], zc, -r1[i][1]), (ap[0], 16.72, -ap[1])], .035, 6), 'RoofGrey')
    G.put(K.lathe([(.34, 16.42), (.30, 16.52), (.18, 16.72), (.15, 16.80), (.18, 16.86), (.12, 16.92), (.10, 17.18), (.13, 17.22), (.09, 17.28), (.14, 17.36), (.16, 17.44), (.12, 17.54), (.03, 17.64), (0, 17.70)], 8), 'CrestGrey', (ap[0], 0, -ap[1]))
    # cresting with its scalloped kerb
    a, b, c, d = LE - O + d1 * .3, R1 - O, R2 - O, RE - O - d3 * .3; crest(G, a, b, ZD + .02); crest(G, b, c, ZD + .02); crest(G, c, d, ZD + .02); [crest_post(G, p, ZD) for p in (b, c)]
    for p0, p1, n in ((a, b, n1), (b, c, n2), (c, d, n3)):
        L = np.hypot(*(p1 - p0)); k = round(L / .62); f = K.Frame(p0, p1 - p0, L, 'kerb'); G.use(f); t = np.linspace(0, math.pi, 7)
        for i in range(k): u = L * (i + .5) / k; hw = L / k / 2 - .015; P = np.c_[u + hw * np.cos(t), .30 - .20 * np.sin(t)]; G.add(*K.tube([(x, ZD + .05 - y * K_ / 1.05, y * 1.0) for x, y in P], .022, 5), 'CrestGrey')
    # dormers
    zd = 14.78; nd, nd2, nd3 = (.1 - (zd - 14.06) / ks(d) + .02 for d in (D, D2, D3)); G.use(K.Frame(M0 - O, d1, 18, 'dm')); timber_dormer(G, 8.90, zd, nd, 2.6); G.use(K.Frame(P3 - O, d2, 1, 'ds')); timber_dormer(G, -8.40, zd, nd2, 2.6); G.use(K.Frame(P3 - O, d3, 1, 'de')); timber_dormer(G, 6.8, zd, nd3, 2.6); timber_dormer(G, 13.3, zd, nd3, 2.6)
    # skylights: positions from the solved 2023 view
    mk = lambda o, dd, nn, k_: (lambda u, h, g=math.hypot(1, k_): (A([*(o - O + dd * u + nn * (.1 - (h - 14.06) / k_)), h]), A([*dd, 0]), A([*(-nn / g), k_ / g]), A([*(nn * k_ / g), 1 / g]))); pm = mk(M0, d1, n1, ks(D)); pe = mk(P3, d3, n3, ks(D3))
    for u, h in SKY: skylight(G, pm, u, h)
    for u, h in ((3.6, 14.4), (9.3, 14.4), (10.3, 14.4)): skylight(G, pe, u, h)
    # round vent, dish, end walls and stacks
    G.use(K.Frame(P3 - O, d2, 1, 'dv')); hv = 15.2; G.put(K.lathe([(.22, 0), (.22, .75), (.29, .76), (.31, .80), (.29, .84), (.22, .85), (.20, .80), (.20, .2)], 24), 'CrestGrey', (-3.6, hv, .1 - (hv - 14.06) / ks(D2) - .35), ('u', 90)); G.put(K.lathe([(0, .3), (.20, .3)], 24), 'Dark', (-3.6, hv, .1 - (hv - 14.06) / ks(D2) - .1), ('u', 90))
    p = RE - O + n3 * .9 - d3 * .6; G.use(K.WORLD())
    with G.at(p[0], ZD, -p[1]):
        G.tube([(0, -3., 0), (0, 2.6, 0)], .05, 'Zinc'); r = np.linspace(0, .90, 9); prof = [(x, .22 * (x / .9) ** 2) for x in r] + [(x, .22 * (x / .9) ** 2 - .02) for x in r[::-1]]
        with G.at(0, 3.0, 0, ('z', 150)), G.at(0, 0, 0, ('u', 62)): G.put(K.lathe(prof, 36), 'DishWhite'); G.tube([(0, 0, .9), (0, .9, .1)], .018, 'Zinc'); G.put(K.lathe([(.05, .85), (.07, 1.0), (0, 1.02)], 10), 'Dark')
    f = K.Frame(en - O, P5 - en, np.hypot(*(P5 - en)), 'end'); G.use(f); G.wall([(0, 0), (f.L, 0), (f.L, 14.2), (f.L * .5, 16.6), (f.L * .5, 15.9), (0.5, 14.3), (0, 14.3)], (), 'Yard', back=-.3); ew = RE - O
    for a_, b_, h_ in ((en - O - n3 * .6, en - O - n3 * 2.4, 15.9), (en - O - n3 * 2.4, en - O - n3 * 4.2, 17.4), (en - O - n3 * 4.2, ew - n3 * .4, 19.0)): L = np.hypot(*(b_ - a_)); G.use(K.Frame(a_, b_ - a_, L, 'step%d' % int(h_))); G.bar(0, 13.6, L, h_, -.32, .02, 'Yard', .01); G.bar(-.04, h_, L + .04, h_ + .07, -.38, .08, 'Concrete', .01)
    for x, y_, h_, w_ in ((-101.2, 105.9, 19.4, 1.3), (-102.6, 104.6, 18.9, .9), (-92.5, 102.0, 19.5, 1.1)): G.chimney(x - O[0], y_ - O[1], 15.0, h_, w_, .55, 'Concrete', 0, 37)
SKY = ((4.35, 15.55), (5.25, 15.55), (10.95, 15.0), (14.45, 14.80), (15.35, 14.80), (16.25, 14.80))

# ================================================================= Bulevardul Lascar Catargiu 1
def relief(G, u0, u1, z, h, n=.0, mat='Trim'):
    """Carved panel: a pair of leafy scrolls springing from a centre leaf."""
    c = (u0 + u1) / 2; L = (u1 - u0) / 2; leaf = K.lathe([(0, -.5), (.32, -.2), (.42, .1), (.22, .4), (0, .5)], 7)
    for s in (-1, 1):
        for j, (x, r) in enumerate(((.36, .36), (.78, .27))):
            a = np.linspace(0, math.tau * 1.35, 26); q = h * r * (1 - a / a[-1] * .82); sg = 1 if j == 0 else -1; P = np.c_[c + s * (L * x + q * np.cos(a)), z + h / 2 + sg * q * np.sin(a), n + .02 + .03 * a / a[-1]]; G.add(*K.tube(P, np.linspace(.030, .014, 26) * h / .45, 6), mat)
            for t in range(0, 20, 3): G.put(leaf, mat, (P[t, 0] + s * .02, P[t, 1] + sg * .02, n + .03), ('n', math.degrees(a[t]) * s * -1 + 40), (.10 * h / .45, .20 * h / .45, .05))
            G.put(K.lathe([(.05, 0), (.045, .03), (0, .045)], 10), mat, (P[-1, 0], P[-1, 1], n + .03), ('u', 90))
    for t in (-50, -25, 0, 25, 50): G.put(leaf, mat, (c + h * .22 * math.sin(math.radians(t)), z + h * (.32 + .22 * math.cos(math.radians(t))), n + .03), ('n', -t), (.11 * h / .45, h * .55, .06))
def balconet(G, u0, u1, z0=6.55, zs=7.40, d=.26, mat='Trim'):
    """Box parapet under a window: moulded ledge on two consoles, panel, scroll stones at the ends."""
    G.wall((u0 + .12, z0 + .14, u1 - .12, zs - .02), (), mat, n=d, back=0, raised=[(K.rect(u0 + .42, z0 + .30, u1 - .42, zs - .16), -.02)]); G.sweep([(u0 + .12, d), (u0 + .12, 0)], [(0, z0)], mat) if False else None
    for s, x in ((-1, u0 + .12), (1, u1 - .12)):
        two(G, [(x, z0 + .1, 0), (x, zs, 0), (x, zs, d), (x, z0 + .1, d)], mat); c = x - s * .13; t = np.linspace(0, math.pi, 9); P = [(-.05, z0 + .14), (d + .05, z0 + .14)] + [(d - .07 + .12 * math.cos(a), zs + .16 + .12 * math.sin(a)) for a in t] + [(-.05, zs + .10)]; G.put(K.extrude(P, -.13, .13, 'u'), mat, (c, 0, 0)); G.put(K.lathe([(.10, -.145), (.10, .145)], 16), mat, (c, zs + .16, d - .07), ('n', 90)); G.put(K.lathe([(0, -.155), (.05, -.155), (.05, .155), (0, .155)], 12), mat, (c, zs + .16, d - .07), ('n', 90)); G.bracket(x - s * .16, z0 + .01, .20, .40, .30, mat)
    G.run(u0, u1, z0, [(0, 0), (d + .02, 0), (d + .05, .04), (d + .11, .06), (d + .12, .13), (d + .07, .16), (0, .17)], mat, drip=.9); G.bar(u0 + .38, zs - .05, u1 - .38, zs + .06, 0, d + .05, mat, .01)
def stone_dormer(G, u0, u1, z0, zc, w0, w1, wz, wh, n=-.05, depth=1.7, lights=2):
    """Flat-topped masonry dormer with a small cornice."""
    with G.at(0, 0, n):
        o = K.Op((w0 + w1) / 2, wz, w1 - w0, wh, reveal=.16); G.wall((u0, z0, u1, zc), [o], 'Wall'); G.window(o, 'Frame', leaves=lights, bars=(1, 1), curtain='none', depth=1.2); G.surround(o, .10, .03, 'Trim')
        for x in (u0, u1): two(G, [(x, z0, 0), (x, zc, 0), (x, zc, -depth), (x, z0, -depth)], 'Wall')
        G.run(u0, u1, zc - .10, [(0, 0), (.03, .01), (.04, .06), (.10, .09), (.12, .14), (.17, .16), (.17, .24), (0, .27)], 'Trim', back=-depth, drip=.6); G.bar(u0 - .15, zc + .13, u1 + .15, zc + .19, -depth, .16, 'RoofBlue', .005)
def seg_window(G, u, z, w, h, sill=True, bars=(1, 2), lights=2):
    o = K.Op(u, z, w, h, 'segment', rise=w * .14, reveal=.26); G.window(o, 'Frame', leaves=lights, bars=bars, transom=h * .72, top=(lights, 1), curtain='sheer'); G.surround(o, .13, .03, 'Trim')
    if sill: G.run(u - w / 2 - .20, u + w / 2 + .20, z - .16, K.profile('sill', .16, .18), 'Trim', drip=.9)
    return o
def flat_window(G, u, z, w, h, sill=False, lights=2, curtain='auto', frame=True):
    o = K.Op(u, z, w, h, reveal=.26); G.window(o, 'Frame', leaves=lights, bars=(1, 1), transom=h * .74, top=(lights, 1), curtain=curtain)
    if frame: G.surround(o, .10, .025, 'Trim')
    if sill: G.run(u - w / 2 - .20, u + w / 2 + .20, z - .16, K.profile('sill', .16, .18), 'Trim', drip=.9)
    return o
def catargiu1(path):
    K.clear(); mats5(); m = K.material
    K.finish('Wall', 'render_coarse', (.80, .745, .64), flake=.010, brick=.0, under=(.66, .62, .53), soot=.25, streaks=.5, plinth=.0, patches=.9, crack=.35, atlas=4096); K.finish('Trim', 'limestone', (.76, .715, .62), soot=.38, streaks=.6, plinth=0, atlas=4096); K.finish('Base', 'render_coarse', (.62, .58, .495), soot=.5, streaks=.9, plinth=1.2, damp=.6, flake=.05, atlas=2048); K.finish('Yard', 'render_coarse', (.60, .57, .50), soot=.5, streaks=.8, plinth=.8, atlas=1024)
    m('RoofBlue', 'metal_grey', (.545, .565, .575), res=2048)
    m('Brick', 'brick', (.52, .40, .335)); m('Billboard', color=(.80, .81, .82), rough=.45); m('Frame', 'wood_paint', (.17, .13, .115))
    v = [A(p) for p in ((-128.2, 57.19), (-138.63, 52.91), (-134.04, 49.55), (-128.08, 45.79), (-124.94, 37.77), (-123.03, 32.9), (-113.63, 34.81), (-114.66, 46.63), (-123.62, 53.36))]; df = (v[7] - v[6]) / np.hypot(*(v[7] - v[6])); nf = A([df[1], -df[0]]); b0, b1, bp = 3.45, 8.90, .40; f_ = lambda u, n=0.: v[6] + df * u + nf * n
    B = K.City().building(363435531, outline=[*v[:7], f_(b0), f_(b0, bp), f_(b1, bp), f_(b1), v[7], v[8]], h=14.8).describe(); O = B.origin; G = K.Geo('no5_catargiu1', B, seed=11); F = B.F; ring0 = A(v) - O
    def frames(P): e = np.roll(P, -1, 0) - P; k = len(P); return [K.Frame(P[i], e[i], np.hypot(*e[i]), 'r%d' % i, K._bend(e[i - 1], e[i]), K._bend(e[i], e[(i + 1) % k])) for i in range(k)]
    FL, FF, FB, FR, N1, N2 = F[5], F[6], F[8], F[10], F[11], F[12]; ZC = 11.32; b_ = lambda u: u - b0; r_ = lambda u: u - b1
    # ---- walls below the plinth line
    for i, f in enumerate(F):
        G.use(f); st = i >= 4; ops = []; e0, e1 = (max(0, .06 * m_) for m_ in (f.m0, f.m1))
        if st:
            ws = {5: ((2.0, .6), (6.7, 1.2)), 6: ((1.55, .8),), 8: ((b_(6.0), 1.5),), 10: ((1.1, .8),), 11: ((1.8, .9), (9.4, .9)), 12: ((3.0, .9),)}.get(i, ())
            ops = [K.Op(u, .55, w, .85, reveal=.25) for u, w in ws]
        G.wall((-e0, -.05, f.L + e1, 1.90), ops, 'Base' if st else 'Yard', n=.06)
        for o in ops: G.plate(o.poly, -.20, -.18, 'Dark'); grille(G, o.u - o.w / 2, o.u + o.w / 2, o.z, o.z + o.h, .0); G.surround(o, .09, .03, 'Trim', foot=False) if False else None
        if not st: G.wall((0, 1.88, f.L, ZC + .3), (), 'Yard')
    str_ = [F[i] for i in range(4, 13)]; G.wrap(str_, 1.86, [(0, 0), (.08, 0), (.09, .05), (.13, .07), (.13, .15), (.06, .20), (0, .21)], 'Trim', drip=1.); G.wrap(str_, 2.62, [(0, 0), (.03, .01), (.045, .05), (.03, .09), (0, .10)], 'Trim', drip=.5)
    # ---- cornice, stopping against the bay
    cor = [(0, 0), (.04, 0), (.05, .04), (.09, .07), (.11, .12), (.11, .14), (.16, .15), (.16, .20), (.38, .205), (.38, .33), (.41, .335), (.42, .36), (.47, .39), (.52, .44), (.55, .455), (.55, .49), (0, .50)]
    for fs in ([F[4], FL, FF], [FR, N1, N2]): G.wrap(fs, ZC, cor, 'Trim', drip=1.1); G.wrap(fs, ZC - .42, [(0, 0), (.03, .01), (.04, .05), (0, .07)], 'Trim', drip=.3); G.wrap(fs, ZC + .46, [(.42, 0), (.57, 0), (.60, .03), (.60, .09), (.57, .10), (.30, .12)], 'RoofBlue', drip=0)
    # ---- Bulevardul Dacia flank
    G.use(F[4]); G.wall((0, 1.88, F[4].L, ZC + .3), [flat_window(G, 2.7, 7.6, 1.05, 2.4, True)], 'Wall')
    G.use(FL); o = [flat_window(G, 1.915, 7.44, .93, 2.16, True, 1), flat_window(G, 1.915, 4.26, .80, 1.52, True, 1), flat_window(G, 6.6, 7.47, 1.60, 2.73, False, 2, 'sheer'), seg_window(G, 6.72, 2.9, 1.50, 2.74)]; G.wall((0, 1.88, FL.L, ZC + .3), o, 'Wall', raised=[(K.rect(.95, 7.0, 2.9, 10.2), .0)] if False else ()); balconet(G, 5.05, 8.15); stone_dormer(G, 4.55, 8.05, 11.85, 13.80, 5.2, 7.45, 12.25, 1.13)
    G.bar(.9, 1.0, 2.9, 1.75, .06, .10, 'Sign', .01); G.bar(3.4, .95, 5.6, 1.70, .06, .10, 'Billboard', .01); G.bar(8.2, .55, 9.2, 1.75, .06, .11, 'Billboard', .01); G.ac_unit(3.7, 3.2, .0, .8, .56, .28)
    FL.mark('patch', 8.75, 3.9, 1.3, 3.6, (.76, .73, .66), .85).mark('stain', 5.4, 5.6, 1.6, 1.4, k=.6).mark('flake', 3.1, 2.3, .9, .6).mark('patch', 3.6, 8.6, 1.2, 1.6, (.70, .66, .57), .5).mark('stain', .6, 9.5, .8, 2.4, k=.5)
    # ---- front, left and right of the bay
    G.use(FF); o = [flat_window(G, 1.50, 7.49, 1.12, 2.64, False, 2), seg_window(G, 1.55, 2.9, 1.12, 2.70)]; G.wall((0, 1.88, FF.L, ZC + .3), o, 'Wall'); balconet(G, .42, 2.72); G.downpipe(3.10, .2, 11.0, n=.10, r=.055, top=(3.10, 11.75, .55)); FF.mark('stain', 2.6, 5.4, 1., 3., k=.5).mark('patch', .4, 4.0, .7, 3.4, (.76, .73, .66), .7)
    G.use(FR); o = [flat_window(G, r_(9.90), 7.45, 1.12, 2.70, False, 2), seg_window(G, r_(9.90), 2.9, 1.12, 2.70)]; G.wall((0, 1.88, FR.L, ZC + .3), o, 'Wall'); balconet(G, r_(9.90) - 1.0 + .06, r_(9.90) + 1.06); stone_dormer(G, r_(9.0), r_(11.0), 11.85, 13.62, r_(9.35), r_(10.5), 12.1, 1.03, lights=1); FR.mark('stain', 2.2, 8.8, .8, 2.6, k=.5)
    # ---- street side towards Bulevardul Lascar Catargiu: no usable photo, same rhythm kept plain
    G.use(N1); L = N1.L; o = []
    for x in (1.9, 5.6, 9.3): o.append(flat_window(G, x, 7.47, 1.15, 2.65, True)); o.append(flat_window(G, x, 2.9, 1.15, 2.6, True)) if x != 5.6 else None
    d = K.Op(5.6, 1.88, 1.4, 3.1, reveal=.3); G.door(d, 'Door', leaves=2, transom=2.4); G.surround(d, .2, .05, 'Trim'); o.append(d); G.wall((0, 1.88, L, ZC + .3), o, 'Wall')
    for i in range(6): G.bar(4.6, .31 * i - (.05 if not i else 0), 6.6, .31 * (i + 1) + (.02 if i == 5 else 0), 0, 2.2 - .30 * i, 'Granite', .008)
    G.use(N2); G.wall((0, 1.88, N2.L, ZC + .3), [flat_window(G, 3.0, 7.47, 1.15, 2.65, True), flat_window(G, 3.0, 2.9, 1.15, 2.6, True)], 'Wall')
    # ---- the projecting bay
    for f in (F[7], F[9]): G.use(f); G.wall((0, 1.88, f.L, 12.3), (), 'Wall')
    G.use(FB); W = FB.L; cu, cl = K.Op(b_(6.07), 7.28, 1.76, 3.40, 'segment', rise=.32, reveal=.28), K.Op(b_(5.93), 2.90, 1.85, 2.54, reveal=.28)
    G.wall((0, 1.88, W, 12.1), [cu, cl], 'Wall', raised=[(K.rect(b_(4.35), 6.7, b_(4.86), 10.9), .02), (K.rect(b_(7.34), 6.7, b_(7.9), 10.9), .02)]); G.window(cu, 'Frame', leaves=3, bars=(1, 1), transom=2.35, top=(3, 1), curtain='sheer'); G.window(cl, 'Frame', leaves=2, bars=(1, 1), transom=1.8, top=(2, 1), curtain='none'); G.surround(cu, .12, .03, 'Trim'); G.surround(cl, .10, .025, 'Trim'); G.run(b_(4.54), b_(7.25), 2.70, K.profile('sill', .18, .22), 'Trim', drip=.9)
    for u in (3.85, 8.47): G.pilaster(b_(u), 2.0, 11.07, .74, .10, 'Trim', 'corinthian', .80, base=True)
    c = b_(6.0); G.bar(c - 1.8, 6.38, c + 1.8, 6.60, 0, .98, 'Trim', .015); G.run(c - 1.8, c + 1.8, 6.44, [(0, 0), (.05, .02), (.07, .08), (.10, .10), (.10, .17), (0, .18)], 'Trim', n=.98, back=0, drip=.9); G.balustrade([(c - 1.72, .0), (c - 1.72, .90), (c + 1.72, .90), (c + 1.72, .0)], 6.60, .72, 'Trim', .19, .28, 6)
    for s in (-1, 1):
        G.bracket(c + s * 1.42, 6.40, .30, .78, .72, 'Trim'); G.garland(c + s * 1.42 - .10, c + s * 1.42 + .10, 6.25, .08, .05, 'Trim', .72, False); G.put(K.lathe([(.10, 0), (.12, .03), (.05, .07), (.06, .10), (.14, .18), (.16, .26), (.12, .32), (.05, .35), (.06, .39), (0, .44)], 18), 'Trim', (c + s * 1.72, 7.36, .90))
    G.cartouche(c, 6.10, .34, .40, .06, 'Trim'); zf = 11.07
    G.run(0, W, zf, [(0, 0), (.12, 0), (.13, .05), (.18, .07), (.20, .13), (.24, .15), (.24, .20), (0, .22)], 'Trim', drip=.9); G.bar(0, zf + .2, W, 11.95, 0, .05, 'Trim', 0)
    for a, b in ((4.42, 5.42), (5.52, 6.70), (6.80, 7.86)): G.sweep(K.rect(b_(a), 11.32, b_(b), 11.82), [(-.03, 0), (-.03, .025), (0, .025), (0, 0)], 'Trim', closed=True, n=.05); relief(G, b_(a) + .06, b_(b) - .06, 11.34, .46, .05)
    G.run(b_(4.4), b_(7.9), 11.86, K.profile('sill', .20, .26), 'Trim', drip=.6)
    for s, a, b in ((-1, -.06, b_(4.40)), (1, b_(7.92), W + .06)):
        m_ = (a + b) / 2; G.bar(a + .06, zf + .2, b - .06, 12.10, -.2, .20, 'Trim', .01); G.run(a + .06, b - .06, 12.00, [(0, 0), (.05, .02), (.07, .08), (.20, .11), (.24, .17), (.32, .20), (.32, .30), (.28, .33), (0, .36)], 'Trim', n=.20, back=-.25, drip=1.)
        for x in np.linspace(a + .22, b - .22, 3): G.bracket(x, 12.02, .14, .62, .16, 'Trim') if False else G.put(K.extrude([(.20, 11.40), (.24, 11.42), (.27, 11.6), (.34, 11.85), (.36, 12.02), (.20, 12.02)], -.075, .075, 'u'), 'Trim', (x, 0, 0))
        G.bar(a, 12.35, b, 12.42, -.25, .54, 'RoofBlue', .005)
        # scroll stone leaning on the attic
        t = np.linspace(0, 1, 12); x0, x1 = (m_ + .30 * -s, m_ + s * .42); P = [(x0, 12.40), (x0, 13.45)] + [(x0 + (x1 - x0) * q, 12.62 + .83 * (1 - q) ** 2.2) for q in t] + [(x1, 12.40)]; G.plate(P, -.30, .04, 'Trim'); G.put(K.lathe([(.17, -.20), (.17, .20), (.10, .24), (.06, .20), (0, .24)], 20), 'Trim', [(x0 + s * .14, 13.32, -.12), (x1 - s * .10, 12.62, -.12)], ('u', 90))
    # attic storey with its low gable
    a0, a1, ap = b_(4.05), b_(8.05), b_(6.05); ez, az = 14.42, 15.12; o = K.Op(b_(6.05), 12.10, 3.1, 1.80, reveal=.14)
    with G.at(0, 0, -.06):
        G.wall([(a0, 11.9), (a1, 11.9), (a1, ez), (ap, az - .05), (a0, ez)], [o], 'Wall'); G.window(o, 'Dark', leaves=4, bars=(1, 1), curtain='none', depth=1.6)
        for x in (a0, a1): two(G, [(x, 11.9, 0), (x, ez, 0), (x, ez, -3.2), (x, 11.9, -3.2)], 'Wall')
        for s in (-1, 1):
            q = A([(ap, az, .42), (ap + s * 2.55, az - .885, .42), (ap + s * 2.55, az - .885, -3.2), (ap, az, -3.2)]); V, Fc = K.loft(np.stack([q + [0, .05, 0], q - [0, .02, 0]])); G.add(V, Fc, 'RoofBlue'); G.add(*K.tube([(ap, az - .08, .36), (ap + s * 2.5, az - .95, .36)], 0, wh=(.06, .12), up=(0, 0, 1)), 'Trim')
    G.ac_unit(b_(4.22), 12.72, .10, .86, .64, .32); G.ac_unit(b_(4.98), 12.36, .06, .66, .42, .26); G.ac_unit(b_(4.50), 9.0, .02, .64, .45, .26); FB.mark('stain', b_(5.0), 6.6, 1.2, 1.8, k=.6).mark('stain', b_(7.6), 5.6, 1.2, 2.2, k=.5).mark('patch', b_(4.6), 4.6, .9, 1.6, (.71, .675, .58), .6).mark('flake', b_(3.9), 11.3, .6, .5)
    # ---- mansard, upper cornice with blocks, flat roof
    t_ = A(v[7]) + dv(nv(27)) * 11.2 - O; ring0 = A([ring0[i] for i in range(1, 8)] + [t_]); full = K.inset(A([p.tolist() for p in v]) - O, -.30); G.use(K.WORLD()); G.xyz(np.c_[A(full), np.full(len(full), 11.83)], [K.tess(A(full))], 'RoofBlue'); st = ((-.42, 0), (-.16, .14), (.12, .75), (.42, 1.75), (.62, 2.62)); G.mansard(ring0, 11.86, st, 'RoofBlue', None, top=None)
    for a, b in zip(st, st[1:]):
        ra, rb = (np.c_[A(K.inset(ring0, i)), np.full(len(ring0), 11.86 + h)] for i, h in (a, b))
        for i in range(len(ra)): j = (i + 1) % len(ra); battens(G, [ra[i], ra[j], rb[j], rb[i]], 0, 1.16, .58, 'RoofBlue', (*ring0[i], 11.86), (.022, .045), 1)
    R = K.inset(ring0, .62)
    fr = frames(A(R)); ztop = 14.44; G.wrap(fr, ztop, [(0, 0), (.05, 0), (.06, .06), (.10, .08), (.10, .22), (.34, .23), (.36, .27), (.36, .36), (0, .40)], 'Trim', closed=True, drip=.6); G.wrap(fr, ztop + .35, [(.10, 0), (.39, 0), (.39, .05), (.10, .07)], 'RoofBlue', closed=True, drip=0)
    for f in fr: G.use(f); k = max(1, round(f.L / .72)); G.put(K.box(.17, .15, .24, .01), 'Trim', [(f.L * (i + .5) / k, ztop + .15, .20) for i in range(k)])
    G.use(K.WORLD()); top = A(K.inset(ring0, .50)); G.xyz(np.c_[top, np.full(len(top), ztop + .38)], [K.tess(top)], 'RoofBlue')
    # ---- steep pavilion behind the bay
    q = lambda u, n, z: (*(f_(u, n) - O), z); rows = [[q(u, n, z) for u, n in ((a, c1), (b, c1), (b, c0), (a, c0))] for a, b, c1, c0, z in ((3.35, 8.95, -.45, -6.3, 12.2), (3.75, 8.62, -.95, -5.7, 14.4), (4.10, 8.35, -1.35, -5.2, 16.0), (4.32, 8.15, -1.60, -4.9, 17.12))]
    for a, b in zip(rows, rows[1:]):
        for i in range(4): j = (i + 1) % 4; G.roof_plane([a[i], a[j], b[j], b[i]], 'RoofBlue', None); battens(G, [a[i], a[j], b[j], b[i]], 0, 1.10, .55, 'RoofBlue', (A(rows[0][i]) + A(rows[0][j])) / 2, (.022, .045), 1)
    G.use(K.WORLD()); w = lambda p: (p[0], p[2], -p[1])
    for i in range(4): G.add(*K.tube([w(r[i]) for r in rows], .045, 8), 'RoofBlue')
    T = A([x[:2] for x in rows[-1]]); pf = frames(T); G.wrap(pf, 17.02, [(0, 0), (.05, .02), (.07, .08), (.14, .11), (.14, .19), (0, .21)], 'RoofBlue', closed=True, drip=0); T2 = A(K.inset(T, -.13)); ap = T.mean(0)
    for i in range(4): j = (i + 1) % 4; G.roof_plane([(*T2[i], 17.21), (*T2[j], 17.21), (*ap, 17.66)], 'RoofBlue', None); battens(G, [(*T2[i], 17.21), (*T2[j], 17.21), (*ap, 17.66)], 0, 1.10, .55, 'RoofBlue', (*(T2[i] + T2[j]) / 2, 17.21), (.022, .045))
    G.use(K.WORLD()); G.put(K.lathe([(.09, 17.6), (.12, 17.7), (.05, 17.78), (0, 17.80)], 10), 'RoofBlue', (ap[0], 0, -ap[1]))
    # ---- blank board on a steel frame (as in the 2023 photo), chimneys, aerial
    G.use(K.Frame(v[6] - O, df, 12, 'board')); G.bar(3.36, 13.92, 9.50, 16.90, .72, .90, 'Billboard', .015); G.sweep(K.rect(3.36, 13.92, 9.50, 16.90), [(-.02, .88), (-.02, .93), (.06, .93), (.06, .88)], 'ACWhite', closed=True)
    for u in (3.7, 5.6, 7.4, 9.1):
        G.tube([(u, 13.9, .66), (u, 16.8, .66)], .04, 'Steel')
        for z in (14.7, 16.4): G.tube([(u, z, .66), (u, z, -1.35 if 4.2 < u < 8.4 else -.5)], .035, 'Steel')
        G.tube([(u, 16.4, .66), (u, 14.75, -1.0)], .025, 'Steel')
    p = v[5] + (v[6] - v[5]) * .42 + A([-.19, .98]) * 1.9 - O; G.chimney(p[0], p[1], 14.5, 16.4, 1.45, .6, 'Brick', 0, 11); p = A(f_(2.6, -4.2)) - O; G.chimney(p[0], p[1], 14.5, 16.2, 1.0, .6, 'Brick', 0, 85); p = A(f_(10.6, -5.5)) - O; G.chimney(p[0], p[1], 14.5, 16.0, 1.0, .6, 'Brick', 0, 85); G.use(K.WORLD()); p = v[5] + (v[6] - v[5]) * .2 + A([-.19, .98]) * 1.5 - O; G.tube([(p[0], 14.8, -p[1]), (p[0], 17.3, -p[1])], .018, 'Steel')
    # ---- iron fence in front of the bay
    y = lambda u, n: tuple(f_(u, n) - O); fence(G, [y(.75, .25), y(.75, 2.3), y(6.9, 2.3)], .42); gate(G, y(7.1, 2.3), y(9.0, 2.3)); fence(G, [y(9.2, 2.3), y(11.5, 2.3), y(11.5, .25)], .42)
    return G.export(path)

# ================================================================= what is known and what is not
INFO = [
 dict(name='no5_petrascu', glb='import/buildings/no5_petrascu.glb', osm_ids=[171045146], height_m=18.4,
  height_basis='Measured. Cameras of the March 2023 and 2011 street photos were solved against the mapped footprint (remaining error about 2 to 4 pixels) and heights read from them: flat roof deck behind the cresting 18.4 m, eaves about 13.3 m, cresting posts and tower spike 19.95 m, dish on the rear mast 22.3 m. The camera of the 2023 photo was assumed 1.65 m above the pavement. Expect 3 to 5 percent error (own estimate, no surveyed height available). The 7.8 m in the city data is far too low and was not used.',
  measured=['Boulevard front and square front: widths, floor levels, windows, balconies, bow with loggia, tower (photos of 2023 and 2011, checked against each other)', 'Roof slopes, flat deck, tower cap and bow cap, dormers, skylights, round vent, dish', 'Interlace band, twisted colonnettes and portal rolls: pattern from close-up photos', 'Twin window beside the boulevard door (straight-on 2020 photo)', 'Both iron doors: pane and bar layout (2020 photos); lunettes covered by a blank board, as since 2023', 'Tile frieze: fans, light plaques, blue ground, turquoise arches (close-up of 2023)', 'Fence and gate pattern (straight-on gate photo of 2020), white fence wall, hedge screen, two awnings, two upright sign boards (blank)', 'Three window bays on the Caderea Bastiliei side: positions from an oblique night photo of 2024'],
  estimated=['Overall height scale, 3 to 5 percent', 'Bow and front wall lines: fitted to the photos, up to about 1 to 3 m inside the simplified corner drawn on the map', 'Depths that no photo shows from the side: loggia 0.8 m, balconies 1.16 m, portal reveals', 'Fence distance from the house, 4.6 m on the boulevard', 'Colours: ratios to the plaster within the same photo', 'Interlace and tile relief are simplified versions of the real pattern'],
  guessed=['Courtyard and party walls (north side): plain render with ordinary windows', 'Rear roof slopes, end wall steps and rear chimneys', 'Upper part of the Caderea Bastiliei roof beyond the two dormers, skylights there', 'Room interiors, curtains, door halls', 'Basement windows behind the hedge', 'Position of small stains, cracks, repairs and abstract graffiti marks'],
  photos=['refs/no5_gheorghe_petrascu/%s.jpg' % n for n in ('07', '15', '03', '09', '10', '11', '13', '14', '06', '05')] + ['refs/square_views/10.jpg', 'refs/square_views/11.jpg'], photo_use='measuring only, no photo pixels in any texture'),
 dict(name='no5_catargiu1', glb='import/buildings/no5_catargiu1.glb', osm_ids=[363435531], height_m=17.66,
  height_basis='Measured from two distant photos (2023 and 2013) whose cameras were solved against the mapped footprint: main cornice 11.8 m, upper cornice 14.8 m, top of the steep pavilion roof 17.7 m, blank board 16.9 m. Both cameras were assumed 1.65 m above the pavement. The 2023 camera fits only to about 14 pixels, so expect 5 to 8 percent error (own estimate). The 11 m in the city data is an estimate and was not used.',
  measured=['Square front: projecting bay, balcony, windows, pilasters, frieze panels, attic window (2023 and 2013 photos)', 'Bulevardul Dacia flank: windows, box parapet, stone dormer, blank notice boards', 'Mansard, block cornice, steep pavilion, chimneys, aerial (2013 photo)', 'Large blank board on its steel frame and the air conditioners (2023 photo)'],
  estimated=['Overall height scale, 5 to 8 percent', 'Depth of the bay 0.4 m, balcony about 1 m', 'Right half of the front: partly hidden in 2023, taken from the 2013 photo and symmetry', 'Ground floor windows partly hidden by a tree and signs', 'Fence position and pattern (same pattern as at number 5)', 'Capitals and carved panels are simplified'],
  guessed=['Whole side towards Bulevardul Lascar Catargiu, including door and steps: no usable photo, same rhythm kept plain', 'Courtyard sides: plain blank walls', 'Flat roof surfaces, rooms, curtains', 'Small stains, cracks and repairs'],
  photos=['refs/square_views/01.jpg', 'refs/square_views/07.jpg'], photo_use='measuring only, no photo pixels in any texture'),
]
def placed(path):
    """Origin stored in the GLB by the exporter."""
    f = open(path, 'rb'); f.seek(12); n = int.from_bytes(f.read(4), 'little'); f.read(4); d = json.loads(f.read(n)); e = next(x['extras'] for x in d['nodes'] if 'place_x' in x.get('extras', {})); return round(e['place_x'], 3), round(e['place_y'], 3)
def write_json():
    """Written last: the game imports every building listed here."""
    out = []
    for e in INFO:
        x, y = placed(os.path.join(OUT, os.path.basename(e['glb']))); d = dict(name=e['name'], glb=e['glb'], osm_ids=e['osm_ids'], x=x, y=y, z=0.0, rotation=0); d.update({k: v for k, v in e.items() if k not in d}); out.append(d)
    json.dump(out, open(os.path.join(OUT, 'no5.json'), 'w'), indent=1, ensure_ascii=False)
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['petrascu', 'catargiu1', 'check', 'json']
    if 'petrascu' in a: petrascu(os.path.join(OUTG, 'no5_petrascu.glb'))
    if 'catargiu1' in a: catargiu1(os.path.join(OUTG, 'no5_catargiu1.glb'))
    if 'check' in a: [K.check(os.path.join(OUTG, 'no5_%s.glb' % n)) for n in ('petrascu', 'catargiu1')]
    if 'json' in a: write_json()
