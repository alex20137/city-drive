"""Academy of Economic Studies palace, Piata Romana 6 (OSM relation 2274298). Run: Blender -b -P bldg_no6.py -- [palace] [wing] [rear] [glass]
Sizes come from a camera solve over eight photos tied to the mapped front line; heights are metres above the pavement at the building.
Four GLBs share one origin: palace (square front, rotunda, dome), wing (street wing), rear (hall, tower, courtyards), glass (new block over no. 7)."""
import sys, os, math; sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ.setdefault('BLDG_SCRATCH', '/tmp/city-drive/no6')
import numpy as np, bpy, bldg_kit as K
from mathutils.geometry import tessellate_polygon
from mathutils import Vector
A, TAU, rad, box, lathe, Op, rect = K.A, math.tau, math.radians, K.box, K.lathe, K.Op, K.rect
ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(ROOT, 'import', 'buildings'); ID = 2274298

# ---- levels, metres above the pavement
PL, GB, GT, J0, LED, FL, RAIL, PED = 1.62, 2.31, 5.33, 5.93, 6.34, 6.62, 7.22, 7.60
W1B, W1T, W2B, W2T, ABT, ARB = 6.66, 10.67, 12.42, 14.58, 14.63, 14.82
AT0, ATT, WAB, WAT, BR0, BR1, RDG, NRG = 17.0, 18.32, 17.47, 18.83, 19.60, 20.15, 22.65, -6.0
WW, WG, WA = 1.40, 1.36, .90

def roof_textures():
    """Silver-painted roof sheet and light diamond scales, made from the kit's own generated textures."""
    base, d = K._file, os.path.join(K.SCRATCH, 'tex_no6'); os.makedirs(d, exist_ok=True)
    def image(p, a, q=92): h, w = a.shape[:2]; im = bpy.data.images.new('t', w, h); px = np.ones((h, w, 4), np.float32); px[..., :3] = a; im.pixels.foreach_set(np.clip(px, 0, 1).ravel()); im.filepath_raw = p; im.file_format = 'PNG' if p.endswith('png') else 'JPEG'; im.save(quality=q); bpy.data.images.remove(im)
    g = K._raw(base('metal_grey', 'color')); image(os.path.join(d, 'no6_silver_color.jpg'), (g / g.mean((0, 1)) - 1) * .55 * [1, 1, 1] * .72 + [.688, .698, .700]); r = K._raw(base('metal_grey', 'rough')); image(os.path.join(d, 'no6_silver_rough.png'), np.stack([r[..., 0], r[..., 1] * .95, r[..., 2] * .55], -1))
    n = 1024; y, x = (np.mgrid[0:n, 0:n].astype(np.float32) + .5) / n * 6; a, b = x + y, x - y; fa, fb = a % 1, b % 1; e = np.minimum(np.minimum(fa, 1 - fa), np.minimum(fb, 1 - fb)); t = np.random.default_rng(5).random((12, 12))[np.floor(a).astype(int) % 6, np.floor(b).astype(int) % 6]; m = K.fnoise(n, 2.4, 1, 40, 77); k = K.smooth(e, 0, .06)
    image(os.path.join(d, 'no6_scales_color.jpg'), ((.70 + .07 * (t - .5) + .022 * m) * (.66 + .34 * k))[..., None] * [.975, 1., 1.02]); image(os.path.join(d, 'no6_scales_normal.jpg'), K.normal_map(.0035 * k + .0035 * fb + .003 * fa, 1.5), 94); image(os.path.join(d, 'no6_scales_rough.png'), np.stack([np.ones_like(m), .46 + .04 * m, np.full_like(m, .42)], -1)); K.TILE.update(no6_silver=2., no6_scales=1.5, no6_rows=1.5)
    a, b = y * 2, x * 2 / 3 + .5 * (np.floor(y * 2) % 2); fa, fb = a % 1, b % 1; e = np.minimum(np.minimum(fa, 1 - fa), 3 * np.minimum(fb, 1 - fb)); t = np.random.default_rng(6).random((12, 4))[np.floor(a).astype(int) % 12, np.floor(b).astype(int) % 4]; k = K.smooth(e, 0, .10)      # low sheet rows on the dome panels
    image(os.path.join(d, 'no6_rows_color.jpg'), ((.685 + .045 * (t - .5) + .025 * m) * (.72 + .28 * k))[..., None] * [.99, 1., 1.0]); image(os.path.join(d, 'no6_rows_normal.jpg'), K.normal_map(.0025 * k + .003 * (1 - fa), 1.5), 94); image(os.path.join(d, 'no6_rows_rough.png'), np.stack([np.ones_like(m), .50 + .05 * m, np.full_like(m, .40)], -1))
    def pick(tex, kind, res=2048):
        if not tex.startswith('no6_'): return base(tex, kind, res)
        return base('metal_grey', kind, res) if tex == 'no6_silver' and kind == 'normal' else os.path.join(d, '%s_%s.%s' % (tex, kind, 'png' if kind == 'rough' else 'jpg'))
    K._file = pick
def materials(atlas=4096):
    K.clear(); K.default_materials(); m = K.material
    K.finish('Wall', 'render_coarse', tint=(.705, .680, .608), flake=.003, brick=0., soot=.34, streaks=.85, plinth=0, patches=.5, crack=.12, atlas=atlas, seed=3, normal=False)
    K.finish('Ground', 'render_coarse', tint=(.690, .665, .592), flake=.006, brick=0., soot=.34, streaks=.7, plinth=1.7, damp=.5, patches=.7, crack=.15, atlas=atlas, seed=5, normal=False)
    K.finish('Trim', 'limestone', tint=(.725, .700, .630), soot=.40, streaks=.7, plinth=0, crack=.05, atlas=atlas, seed=7)
    K.finish('Blank', 'render_smooth', tint=(.700, .670, .595), flake=.02, brick=.05, soot=.45, streaks=1., plinth=0, patches=1.2, crack=.4, atlas=4096, seed=9)
    K.finish('Crust', 'limestone', tint=(.50, .475, .42), soot=1., streaks=1.6, plinth=0, crack=.6, flake=.03, atlas=1024, seed=8)
    m('Joint', 'limestone', (.815, .795, .735), res=1024); m('Column', 'render_coarse', (.722, .698, .628), res=2048); m('SoffitStone', 'limestone', (.50, .475, .42), res=1024); m('DomeRows', 'no6_rows', None, res=2048)
    m('Scales', 'no6_scales', None, res=2048); m('RoofGrey', 'no6_silver', None, res=2048); m('RoofTrim', 'no6_silver', None, res=1024)
    m('Zinc', 'metal_grey', (.560, .575, .585), res=512); m('Frame', 'wood_paint', (.250, .092, .052)); m('Door', 'wood_paint', (.250, .120, .085)); m('DoorDark', 'wood_paint', (.105, .085, .075))
    m('Stain', color=(.23, .21, .185), rough=.95); m('Pots', color=(.42, .20, .12), rough=.9); m('Leaves', color=(.13, .20, .07), rough=.9, two=True); m('Blooms', color=(.62, .12, .12), rough=.8, two=True)
    m('Frosted', color=(.62, .64, .63), rough=.45); m('Gold', color=(.45, .33, .13), rough=.45, metal=.7); m('PlaqueBlank', color=(.30, .29, .27), rough=.4)
    m('DoorRed', 'wood_paint', (.38, .09, .07)); m('Pavement', 'concrete', (.55, .54, .52)); m('FlatRoof', color=(.30, .30, .30), rough=.95)

# ---- frames. n = 0 is the plane of the measured front line; the glass of the upper floors stands at about n = .04
B0 = K.City().building(ID); ORG = A(B0.origin); loc = lambda x, y: A([x, y]) - ORG
FA, FB = A([-57.9, 95.0]), A([-31.8, 83.4]); CH = np.hypot(*(FB - FA)); SAG = 1.526; RF = (CH * CH / 4 + SAG * SAG) / (2 * SAG)
def front():
    d = (FB - FA) / CH; h = math.asin(CH / 2 / RF); c, s = math.cos(h), math.sin(h); return K.Frame(FA - ORG, (d[0] * c - d[1] * s, d[0] * s + d[1] * c), 2 * h * RF, 'front', R=-RF)
UF = lambda uc: RF * (math.asin((uc - CH / 2) / RF) + math.asin(CH / 2 / RF))      # position along the chord -> along the curve
RC, RR = A([-59.87, 100.87]), 4.80; R1, DR = 182.1, 360 / 7                          # rotunda centre, wall radius, bearing of the right bay, bay step
T0, T1 = 311.0, 156.0                                                               # rotunda wall runs from bearing T0 (street side) to T1 (square side)
def rotunda(): t = rad(T0); return K.Frame(RC - ORG + RR * A([math.sin(t), math.cos(t)]), (-math.cos(t), math.sin(t)), rad(T0 - T1) * RR, 'rotunda', R=RR)
UR = lambda th: rad(T0 - th) * RR
WL = 78.2; WX = A([-64.6, 104.3])
def west(): d = A([.0511, -.9987]); return K.Frame(WX - d * WL - ORG, d, WL, 'west')
US = lambda s: WL - s                                                                # distance north of the rotunda corner -> u of the wing frame

def arun(G, u0, u1, z, P, ref, mat='Trim', ends=('return', 'return'), drip=0, back=None):
    """Moulding given in absolute n; ref = the plane whose corner the returns turn round."""
    P = A(P).copy(); P[:, 0] -= ref; return G.run(u0, u1, z, P, mat, n=ref, ends=ends, drip=drip, back=back)
def awall(G, shape, ops=(), mat='Wall', raised=(), low=None, reveal_mat=None, n=0., back=None):
    """Kit wall with the plane its edges return to given in absolute n."""
    return G.wall(shape, ops, mat, raised, low, reveal_mat, n, 0. if back is None else back - n)
def pipe(G, u, z0, z1, wall, r=.055, top=None, shoe=False, off=.12):
    with G.at(0, 0, wall): G.downpipe(u, z0, z1, off, r, 'Zinc', top=None if top is None else (u, top[0], top[1] - wall), shoe=shoe)
def bond(u0, u1, z0, z1, ops=(), course=.31, length=.95, j=.026, h=.010):
    """Ashlar joints as thin recesses, leaving out stones that fall into openings."""
    return K.blocks(u0, u1, z0, z1, course, length, j, h)

# ---------------------------------------------------------------- ornaments and orders
def column(G, u, n, r=.42, z0=PED, z1=ABT, k=22, full=False, mat='Column'):
    a = (0, 360) if full else (-125, 125); b = z0 + .42; cb = z1 - .60; t = np.linspace(0, 1, 7); rr = r * (1 - .13 * t ** 1.7); q = lambda c, e, x0, x1, m=6: [(c[0] + e * math.cos(rad(x)), c[1] + e * math.sin(rad(x))) for x in np.linspace(x0, x1, m)]
    G.put(box(r * 2.78, .15, r * 2.78, .008), 'Trim', (u, z0 + .075, n))
    base = [(r * 1.28, z0 + .15)] + q((r * 1.24, z0 + .215), .065, -90, 90) + [(r * 1.17, z0 + .29), (r * 1.10, z0 + .315)] + q((r * 1.10, z0 + .355), .035, -90, 90, 5) + [(r * 1.03, z0 + .40), (r, z0 + .42)]
    G.put(lathe(np.r_[base, np.c_[rr, b + (cb - b) * t]], k, *a), mat, (u, 0, n)); tp = rr[-1]
    q2 = np.linspace(0, 1, 7); cap = [(tp, cb)] + q((tp + .01, cb + .035), .035, -90, 90, 5) + [(tp, cb + .08), (tp, cb + .17), (tp + .035, cb + .175), (tp + .035, cb + .205), (tp + .005, cb + .21)] + [(tp + .005 + .15 * e ** 2.4, cb + .21 + .22 * e) for e in q2] + [(tp + .155, cb + .46), (tp + .10, cb + .47)]
    G.put(lathe(cap, k, *a), mat, (u, 0, n)); w = 1.12 * r / .42
    G.put(box(w, .11, w, .012), 'Trim', (u, z1 - .055, n)); G.put(box(w - .09, .05, w - .09, .01), 'Trim', (u, z1 - .135, n))
    leaf = K.loft(np.stack([np.stack([.075 * math.sin(math.pi * min(1, .28 + .72 * t)) ** .6 * np.linspace(-1, 1, 5), np.full(5, .23 * t), .022 + .16 * t ** 2.6 + .022 * (1 - np.linspace(-1, 1, 5) ** 2)], -1) for t in np.linspace(0, 1, 7)]), closed=False, caps=False)
    for th in np.linspace(-84, 84, 8): V, F = leaf; c, s = math.cos(rad(th)), math.sin(rad(th)); W = np.c_[V[:, 0] * c + (tp + V[:, 2]) * s, V[:, 1], -V[:, 0] * s + (tp + V[:, 2]) * c]; G.add(W + [u, cb + .20, n], F, mat)
    zs = np.arange(b + .33, cb - .1, .335); ring = lathe([(0, 0)], 3) if False else None                    # light joints of the drums
    for z in zs: x = float(np.interp((z - b) / (cb - b), t, rr)); G.put(lathe([(x - .004, -.014), (x + .003, -.011), (x + .003, .011), (x - .004, .014)], 18, -110, 110), 'Joint', (u, z, n))
LUMP = lathe([(0, -1), (.62, -.72), (1, -.1), (.8, .55), (0, 1)], 7)
def lumps(G, P, r, mat='Trim', flat=.8):
    """Leaf and berry clusters: small irregular knobs at the given points."""
    g = G.rng
    for q in P: k = r * g.uniform(.75, 1.25); G.put(LUMP, mat, tuple(q), ('n', g.uniform(-60, 60)), (k, k * 1.25, k * flat))
def key_ornament(G, u, z, n):
    """Panelled block under the sill, and a scrolled body with a bead row and leaf drops that ends on the arch; z = foot of the body."""
    with G.at(u, z - .06, n):
        G.put(box(.74, .52, .15, .010), 'Trim', (0, .97, .07)); G.put(box(.82, .055, .21, .010), 'Trim', (0, 1.235, .10)); G.sweep(rect(-.27, .80, .27, 1.14), [(-.03, .145), (-.03, .165), (0, .175), (.035, .175), (.045, .145)], 'Trim', closed=True)
        G.put(box(.20, .13, .05, .008), 'Trim', (0, 1.02, .155)); G.put(box(.28, .035, .06, .006), 'Trim', (0, 1.10, .16)); [G.put(box(.09, .10, .19, .010), 'Trim', (sg * .325, .70, .09)) for sg in (-1, 1)]
        G.put(box(.60, .05, .27, .008), 'Trim', (0, .685, .13)); G.put(box(.52, .05, .23, .008), 'Trim', (0, .635, .11)); t = np.linspace(0, 1, 9); hw = .235 - .135 * t ** .8; zz = .61 - .60 * t; f = .20 - .085 * np.sin(np.pi * t * .9) * t - .03 * t
        G.add(*K.loft(np.stack([[(-w, y, -.02), (-w, y, m * .8), (-w * .72, y, m), (w * .72, y, m), (w, y, m * .8), (w, y, -.02)] for w, y, m in zip(hw, zz, f)][::-1])), 'Trim'); G.put(lathe([(0, -.115), (.055, -.115), (.068, -.09), (.068, .09), (.055, .115), (0, .115)], 14), 'Trim', (0, .02, .135), ('n', 90))
        for sg in (-1, 1): G.add(*K.tube([(sg * w * .80, y, m + .004) for w, y, m in zip(hw, zz, f)], .017, 6), 'Trim')
        G.put(LUMP, 'Trim', [(0, float(np.interp(y, zz[::-1], zz[::-1])), float(np.interp(y, zz[::-1], f[::-1])) + .006) for y in np.linspace(.56, .10, 10)], None, .021)
        for sg in (-1, 1): lumps(G, [(sg * (.30 - .10 * e + G.rng.uniform(-.025, .025)), .60 - .47 * e, .045 + .03 * math.sin(math.pi * e)) for e in np.linspace(0, 1, 13)], .042)
def sill2(G, u, n):
    """Sill of the second-floor windows with its two small triglyph blocks."""
    with G.at(0, 0, n):
        G.run(u - .86, u + .86, W2B - .13, K.profile('sill', .13, .17), 'Trim', drip=0); G.F.drip(u - .86, u + .86, W2B - .13, 1.1, .8)
        for sg in (-1, 1):
            G.put(box(.17, .34, .10, .008), 'Trim', (u + sg * .72, W2B - .30, .05)); G.put(box(.20, .035, .13, .006), 'Trim', (u + sg * .72, W2B - .145, .06))
            for x in (-.05, 0, .05): G.put(lathe([(0, -.045), (.016, -.03), (.014, 0), (0, 0)], 6), 'Trim', (u + sg * .72 + x, W2B - .47, .07))
            for x in (-.03, .03): G.put(box(.012, .24, .008, 0), 'Stain', (u + sg * .72 + x, W2B - .30, .1005))
def upper_ops(u): return Op(u, W1B, WW, W1T - W1B, 'arch', reveal=.20), Op(u, W2B, WW, W2T - W2B, reveal=.20)
CUR = ['sheer', 'sides', 'sheer', 'sheer', 'half', 'none']
def upper_windows(G, a, b, n):
    r = G.rng; zt = W1T - W1B - 1.02
    with G.at(0, 0, n):
        G.sweep(a.head_path, [(.185, 0), (.185, .012), (.212, .012), (.212, 0)], 'Joint')
        G.window(a, leaves=2, bars=(1, 2), transom=zt, top=(1, 1), frame=.085, leaf=.095, bar=.055, curtain=r.choice(['sheer', 'blind', 'sheer', 'sides', 'half']), dirty=.04, lit=r.random() < .15)
        c, z0, zc, rr, nf = a.u, W1B + zt, W1T - WW / 2, .335, -.115; ring = np.r_[[(c + rr, z0)], K.arc_path(c, zc, 2 * rr, rr, 14), [(c - rr, z0)]]; G.sweep(ring, [(-.030, nf - .04), (-.030, nf), (.030, nf), (.030, nf - .04)], 'Frame'); G.bar(c - .022, z0, c + .022, zc + rr, nf - .04, nf - .006, 'Frame', 0)
        for t in (22, 68, 112, 158): d = A([math.cos(rad(t)), math.sin(rad(t))]); m = A([c, zc]) + d * (rr + .62) / 2; G.put(box(.045, .62 - rr, .035, .004), 'Frame', (*m, nf - .02), ('n', t - 90))
        G.window(b, leaves=2, bars=(2, 2), transom=1.42, top=(4, 1), frame=.07, leaf=.070, bar=.018, curtain=r.choice(CUR), dirty=.04, lit=r.random() < .15)
def flower_rack(G, u, z, n, w=1.0):
    """Iron lattice rack hung outside the rail, mostly empty, as in the photos of 2023."""
    r = G.rng; a, b = u - w / 2 - .06, u + w / 2 + .06; q = lambda x: [(x, z, n - .07), (x, z, n + .10), (x, z + .20, n + .19), (x, z + .20, n - .07)]; k = max(3, round((b - a) / .26)); X = np.linspace(a, b, k + 1)
    for i in range(4): G.tube([q(a)[i], q(b)[i]], .008, 'Iron', 4)
    for x in (a, b): G.tube(q(x), .008, 'Iron', 4, closed=True)
    for x0, x1 in zip(X, X[1:]):
        for i, j in ((1, 2), (0, 1)): G.tube([q(x0)[i], q(x1)[j]], .006, 'Iron', 4); G.tube([q(x0)[j], q(x1)[i]], .006, 'Iron', 4)
    if r.random() > .45: return
    x = u + r.uniform(-.2, .2) * w; pw = r.uniform(.34, .5); V, F = K.box(pw, .16, .15, .01); V = V.copy(); V[:, 0] *= 1 + .5 * (V[:, 1]); V[:, 2] *= 1 + 1.2 * V[:, 1]; G.put((V, F), 'Pots', (x, z + .10, n + .03))
    leaf = K.loft(np.stack([np.stack([.5 * math.sin(math.pi * (.1 + .85 * t)) * A([-1., 1.]), np.full(2, t), np.full(2, .25 * t * t)], -1) for t in np.linspace(0, 1, 4)]), closed=False, caps=False)
    for i in range(46): t = r.uniform(.05, .11); G.put(leaf, 'Leaves', (x + r.uniform(-.5, .5) * pw, z + r.uniform(.14, .24), n + r.uniform(-.03, .09)), ('z', r.uniform(-180, 180)), (t * .5, t * r.uniform(.8, 1.8), t))
def dormer(G, u, n):
    """Attic window: jamb strips with consoles, segment hood running back into the mansard, a pipe on either side."""
    o = Op(u, WAB, WA, WAT - WAB, reveal=.16); hw, zs = .64, 18.98; arc = K.arc_path(u, zs + .02, 1.72, .27, 14)
    with G.at(0, 0, n):
        front_ = np.r_[[(u - hw, AT0), (u + hw, AT0), (u + hw, zs)], K.arc_path(u, zs, 2 * hw, .19, 10)[1:-1], [(u - hw, zs)]]
        G.wall(front_, [o], 'Wall', back=-.6); G.window(o, leaves=1, bars=(1, 1), frame=.05, leaf=.05, curtain=G.rng.choice(['none', 'none', 'blind', 'sides']), depth=1.1, lit=G.rng.random() < .12); G.sweep(o.head_path, K.architrave(.11, .035, 1), 'Trim')
        G.run(u - .56, u + .56, WAB - .09, K.profile('sill', .09, .09), 'Trim', drip=.5)
        for sg in (-1, 1):
            G.bar(u + sg * .73 - .10, AT0 + .05, u + sg * .73 + .10, zs - .42, -.35, .05, 'Trim', .008); G.bracket(u + sg * .70, zs + .02, .17, .48, .27, 'Trim'); G.put(box(.26, .06, .42, .008), 'Trim', (u + sg * .73, zs - .44, -.12))
            G.tube([(u + sg * .93, ATT - .02, -.10), (u + sg * .93, AT0 + .08, -.10)], .045, 'Zinc', 10)
        G.bracket(u, zs + .10, .16, .27, .16, 'Trim', 'scroll')
        G.sweep(arc, [(-.03, -.5), (-.03, .22), (0, .24), (.01, .30), (.045, .30), (.05, .35), (.11, .39), (.15, .39), (.15, -.5)], 'Trim')
        ring = np.r_[K.arc_path(u, zs + .02, 2.04, .30, 14) + [0, .125], (K.arc_path(u, zs + .02, 1.98, .29, 14) + [0, .10])[::-1]]; G.plate(ring, -1.9, .405, 'RoofTrim')
        for sg in (-1, 1): x = u + sg * .80; G.add(A([(x, ATT - .1, -.05), (x, zs + .06, -.05), (x, zs + .06, -1.7), (x, ATT - .1, -.4)]), [[[0, 1, 2, 3]], [[3, 2, 1, 0]]], 'RoofTrim')
    G.F.drip(u - .75, u + .75, WAB - .09, .5, .5)

def entablature(G, u0, u1, f, w, back, ends=('return', 'return'), z=ARB, lamps=False):
    """Architrave, frieze, dentil course, corona and gutter. f = plane of the frieze, w = wall plane behind it."""
    P = A([(w, 0), (f - .03, 0), (f - .03, .29), (f + .02, .30), (f + .02, .34), (f + .07, .42), (f + .07, .47), (f - .01, .48), (f - .01, 1.28), (f + .04, 1.30), (f + .06, 1.36), (f + .06, 1.56), (f + .10, 1.58), (f + .66, 1.60), (f + .66, 1.57), (f + .70, 1.57), (f + .70, 1.80), (f + .73, 1.82), (f + .76, 1.90), (f + .84, 1.98), (f + .90, 2.02), (f + .90, 2.09), (w, 2.20)])
    arun(G, u0, u1, z, P, f, 'Trim', ends, 0, back); G.dentils(u0 + .02, u1 - .02, z + 1.385, .175, .27, .25, .27, 'Trim', n=f + .06)
    G.F.drip(u0, u1, z, 1.0, .45); G.F.drip(u0, u1, z + 1.3, .9, .5); G.F.drip(u0, u1, z + 1.55, .5, .5)
    G.gutter(u0 - (.8 if ends[0] == 'return' else 0), u1 + (.8 if ends[1] == 'return' else 0), z + 2.24, f + .80, .075, 'Zinc', brackets=.9)
    if lamps:
        for u in np.arange(u0 + .9, u1 - .5, 2.86): G.tube([(u, z + 2.15, f + .55), (u, z + 2.42, f + .55), (u, z + 2.47, f + .72)], .014, 'Iron', 5); G.put(box(.14, .10, .11, .01), 'Iron', (u, z + 2.46, f + .76))
def roof(G, u0, u1, n, rear=9.2, dn=0., zb=20.9, seam=.56, gate=None):
    """Lower slope in diamond metal, small dentil cornice at the break, standing seams up to the ridge, and the slope behind."""
    b = n - 1.02; P = [(n + .06, ATT - .03), (n + .08, ATT + .05), (n - .10, ATT + .10), (n - .52, BR0 - .45), (n - .74, BR0)]
    G.run(u0, u1, 0, P, 'Scales', ends=('open', 'open'), drip=0)
    arun(G, u0, u1, BR0, A([(b, 0), (b + .26, 0), (b + .26, .20), (b + .31, .22), (b + .31, .27), (b + .50, .29), (b + .50, .40), (b + .54, .44), (b + .54, .52), (b - .1, .58)]), b + .26, 'RoofTrim', drip=0, back=b - .3); G.dentils(u0, u1, BR0 + .06, .15, .085, .085, .09, 'RoofTrim', n=b + .26)
    z0, z1, na, nr = BR1 + .01, RDG, b + .30, NRG + dn; G.run(u0, u1, 0, [(na, z0), (nr, z1)], 'RoofGrey', ends=('open', 'open'), drip=0); G.run(u0, u1, 0, [(nr, z1), (dn - rear, zb)][::1], 'RoofGrey', ends=('open', 'open'), drip=0)
    k = round((u1 - u0) / seam); us = np.linspace(u0, u1, k + 1)
    for u in us: G.tube([(u, z0, na), (u, z1, nr)], 0, 'RoofGrey', wh=(.022, .06)); G.tube([(u, z1, nr), (u, zb, dn - rear)], 0, 'RoofGrey', wh=(.022, .06))
    step = lambda uu: G._us(uu[0], uu[1], .6); us2 = G._us(u0, u1, .6); G.tube([(u, z1 + .03, nr) for u in us2], .06, 'RoofTrim', 8)
    for f_ in (.16, .20): G.tube([(u, z0 + (z1 - z0) * f_ + .13, na + (nr - na) * f_) for u in us2], .014, 'Zinc', 6)                       # snow rail
    for u in us[1::2]: z, nn = z0 + (z1 - z0) * .17, na + (nr - na) * .17; G.tube([(u, z, nn), (u, z + .19, nn + .02)], 0, 'Zinc', wh=(.03, .006))
    r = G.rng
    for i in range(int((u1 - u0) / 4)): u = r.uniform(u0 + .5, u1 - .5); t = r.uniform(.3, .85); G.put(box(.5, .012, .02, 0), 'RoofTrim', (u, z0 + (z1 - z0) * t + .01, na + (nr - na) * t))

def cheek(G, x, n):
    """Side face where a projecting piece of roof stands in front of the next one."""
    b = n - 1.02; q = [(n + .05, ATT - .1), (n - .10, ATT + .10), (n - .52, BR0 - .45), (n - .74, BR0), (b + .30, BR1), (NRG, RDG), (NRG, ATT - .1)]; t = K.tess(q); G.add(A([(x, z, m) for m, z in q]), [t, t[:, ::-1]], 'RoofTrim')
def rustic(G, u0, u1, n, ops, z0=PL, z1=J0, course=.46, back=0., extra=(), ret=(False, False)):
    """Coarse ground-floor wall with smooth joints and a half-round roll in each joint."""
    k = round((z1 - z0) / course); c = (z1 - z0) / k; R = [(rect(u0, z0 + i * c + .055, u1, z0 + (i + 1) * c - .055), .035) for i in range(k)] + list(extra)
    awall(G, (u0, z0, u1, z1), ops, 'Ground', raised=R, n=n, back=back)
    for i in range(k):
        z = z0 + (i + .5) * c; busy = []
        for o in ops:
            if o.z - .1 < z < o.z + o.h + .1: busy.append((o.u - o.w / 2 - .12, o.u + o.w / 2 + .12))
        for q, _ in extra:
            if q[:, 1].min() - c / 2 < z < q[:, 1].max() + c / 2: busy.append((q[:, 0].min() - .05, q[:, 0].max() + .05))
        x = u0 + (.55 if i % 2 else 1.02)
        while x < u1 - .2:
            if not any(a < x < b for a, b in busy): G.bar(x - .012, z - c / 2 + .055, x + .012, z + c / 2 - .055, n + .01, n + .038, 'Joint', 0)
            x += 1.02 + .10 * math.sin(7.3 * x)
    t = np.radians(np.linspace(-90, 90, 6)); roll = np.c_[.032 * np.cos(t), .026 * np.sin(t)]
    for i in range(1, k):
        z = z0 + i * c; cuts = [(u0, u0)]
        for o in sorted(ops, key=lambda o: o.u):
            s = K.span(o.poly, 1, z + 1e-5) if o.z < z < o.z + o.h else None
            for q, _ in extra:
                e = K.span(q, 1, z + 1e-5) if q[:, 1].min() < z < q[:, 1].max() and abs(q[:, 0].mean() - o.u) < 2 else None
                if e: s = (min(s[0], e[0]), max(s[1], e[1])) if s else e
            if s: cuts.append((s[0] - .02, s[1] + .02))
        cuts.append((u1, u1))
        for a, b in zip(cuts, cuts[1:]):
            if b[0] - a[1] > .05: G.run(a[1], b[0], z, roll, 'Ground', n=n, ends=('cut', 'cut'), drip=0)
def plinth(G, u0, u1, n, back=0.):
    arun(G, u0, u1, 0, A([(n + .10, -.12), (n + .10, 1.05), (n + .07, 1.10), (n + .07, 1.32), (n + .12, 1.36), (n + .12, 1.42), (n + .07, 1.50), (n + .05, 1.56), (n + .035, PL), (n, PL)]), n, 'Ground', drip=0, back=back); G.F.drip(u0, u1, 1.36, .8, .5)
def ledge(G, u0, u1, n, back=0., ends=('return', 'return')):
    arun(G, u0, u1, J0 - .10, A([(n, 0), (n + .02, .02), (n + .02, .10), (n + .07, .13), (n + .10, .20), (n + .20, .24), (n + .20, .40), (n + .16, .46), (n + .06, .51), (n - .6, .52)]), n, 'Trim', ends=ends, drip=0, back=back); G.F.drip(u0, u1, J0 - .1, .8, .5)
def gf_window(G, u, n):
    o = Op(u, GB, WG, GT - GB, 'segment', rise=.13, reveal=.32); G.gf = getattr(G, 'gf', []); return o
def gf_fill(G, o, n):
    with G.at(0, 0, n):
        G.window(o, leaves=2, bars=(2, 4), transom=o.h - 1.02, top=(4, 1), frame=.08, leaf=.075, bar=.022, curtain=G.rng.choice(['blind', 'sheer', 'half', 'sides', 'none']), dirty=.05, lit=G.rng.random() < .2)
        G.sill(o, .10, .11, .04, 'Trim'); G.put(K.extrude([(o.u - .13, GT - .02), (o.u + .13, GT - .02), (o.u + .19, J0 - .06), (o.u - .19, J0 - .06)], .0, .16), 'Trim')
        a = K.arc_path(o.u, GT - .13, WG, .13, 8); G.sweep(a, [(0, 0), (0, .05), (.10, .05), (.10, 0)], 'Trim')

def column_body(G, F, u0, u1, wins, cols, nplain=-1.0, dorm=True, flowers=.9):
    """The projecting part with giant half-columns. u0..u1 in the frame, windows and columns by centre."""
    G.use(F); ops = [upper_ops(u) for u in wins]; g = [gf_window(G, u, 1.05) for u in wins]; r = G.rng
    plinth(G, u0, u1, 1.05, back=nplain); rustic(G, u0, u1, 1.05, g, back=nplain); [gf_fill(G, o, 1.05) for o in g]; ledge(G, u0, u1, 1.05, back=nplain)
    G.sheet(u0, u1, LED + .02, 1.05, 'Trim', True)
    flat = [o for p in ops for o in p]; awall(G, (u0, LED, u1, ARB + .1), flat, 'Wall', raised=bond(u0, u1, LED, ARB, flat), low='Joint', reveal_mat='Wall', n=.23, back=nplain)
    for u, (a, b) in zip(wins, ops):
        upper_windows(G, a, b, .24); sill2(G, u, .24); key_ornament(G, u, 10.84, .24)
        G.sweep(a.head_path, [(0, 0), (0, .02), (.05, .02), (.05, 0)], 'Trim', n=.24)
        x = [c for c in cols if c < u][-1] + .70, [c for c in cols if c > u][0] - .70; bal = [(x[0], .86), (x[1], .86)]
        G.balustrade([(x[0] - .1, .86), (x[1] + .1, .86)], LED + .02, RAIL - LED - .02, 'Trim', spacing=.205, pier=.16, pier_every=3, r=.058); G.bar(x[0], LED, x[1], LED + .30, .24, .72, 'Trim', .01)
        if r.random() < flowers: flower_rack(G, u, LED + .46, 1.08, 1.0)
        G.F.drip(u - .6, u + .6, LED + .0, 1.2, .7)
    for c in cols:
        a, b = max(u0, c - .70), min(u1, c + .70); awall(G, (a, LED + .0, b, PED - .1), (), 'Wall', raised=bond(a, b, LED, PED - .1, course=.31), low='Joint', n=1.0, back=.24); G.run(a, b, PED - .12, K.profile('plinthcap', .12, .05), 'Trim', n=1.01, drip=.3, back=.24); G.sheet(a, b, PED, 1.0, 'Trim', True)
        column(G, c, .42)
    entablature(G, u0, u1, .80, .23, nplain, lamps=True); attic(G, u0, u1, .45, wins if dorm else [], back=nplain)
def attic(G, u0, u1, n, dorms, back=-1., rear=9.2, dn=0.):
    G.run(u0 - .3, u1 + .3, 0, [(n + 1.22, AT0 + .03), (n, AT0 + .10)], 'Zinc', ends=('open', 'open'), drip=0)
    e = [u0] + [x for u in sorted(dorms) for x in (u - .63, u + .63)] + [u1]
    for a, b in zip(e[::2], e[1::2]): awall(G, (a, AT0, b, ATT), (), 'Wall', raised=bond(a, b, AT0 + .1, ATT, course=.40, length=1.0), low='Joint', n=n, back=back); arun(G, a, b, ATT - .07, [(n, 0), (n + .10, .01), (n + .12, .03), (n + .12, .08), (n - .1, .10)], n, 'Zinc', back=back)
    G.gutter(u0, u1, AT0 + .16, n + 1.02, .05, 'Zinc', brackets=1.4)
    for u in dorms: dormer(G, u, n + .10)

# ================================================================= palace: front on the square, rotunda, dome
class skew:
    """Shears what is built near the party wall: .065 m sideways per metre of depth at u = e, nothing 2.6 m before it."""
    def __init__(s, G, e): s.G, s.e = G, e
    def __enter__(s):
        o = s.o = s.G.add
        def add(V, F, mat, *a, **kw): V = A(V).copy(); V[:, 0] += .065 * np.maximum(0, -V[:, 2]) * K.smooth(V[:, 0], s.e - 2.6, s.e - .1); return o(V, F, mat, *a, **kw)
        s.G.add = add
    def __exit__(s, *e): del s.G.add
def palace():
    G = K.Geo('no6_palace', B0, seed=6); F = front(); u = UF; wins = [u(x) for x in (4.30, 7.16, 9.99, 12.87, 15.75, 18.62, 21.50)]; cols = [u(x) for x in (2.90, 5.73, 8.58, 11.44, 14.32, 17.19, 20.06, 22.95)]; b0, b1, e1 = u(2.32), u(23.55), F.L
    column_body(G, F, b0, b1, wins, cols)
    # plain bay beside the rotunda: blank jointed wall, set back, with a pipe in each corner
    p0 = u(-1.1); G.use(F); plinth(G, p0, b0 + .05, -.55); rustic(G, p0, b0 + .05, -.55, [], back=-1.5); ledge(G, p0, b0 + .05, -.55, back=-1.5)
    awall(G, (p0, LED, b0 + .05, ARB + .1), (), 'Wall', raised=bond(p0, b0 + .05, LED, ARB), low='Joint', n=-1.0, back=-1.6); G.bar(p0, LED, u(-.36), ARB + .1, -1.0, -.62, 'Wall', .01)
    entablature(G, p0 - 1.2, b0 + .05, -.52, -1.0, -1.6); attic(G, p0 - 1.0, b0 + .05, -.85, [], back=-1.6)
    pipe(G, u(-.22), LED + .1, ARB + 1.2, -1.00, .068, top=(ARB + 1.75, -.2), shoe=False); pipe(G, u(2.16), .1, ARB + 1.2, -0.98, .068, top=(ARB + 1.75, -.2), shoe=True); pipe(G, u(2.10), AT0 + .15, ATT, -0.82, .05, shoe=False); pipe(G, u(-.1), AT0 + .15, ATT, -0.82, .05, shoe=False)
    gate_bay(G, F, b1, e1)
    for x0, x1, n, dn in ((u(-4.6), b0, -.85, 0), (b0, b1, .45, 0)): roof(G, x0, x1, n, dn=dn)
    with skew(G, e1): roof(G, b1, e1, .22)
    G.use(F)
    for x, n in ((b0, .45), (b1, .45)): cheek(G, x, n)
    # blank end wall towards no. 7, with metal coping along the roof line
    prof = A([(-9.2, 0), (.36, 0), (.36, ARB + 1.55), (.9, ARB + 1.60), (.9, AT0 + .1), (.24, AT0 + .1), (.24, ATT), (-.50, BR0), (-.45, BR1), (NRG, RDG + .10), (-9.2, 21.05)])
    with skew(G, e1): G.add(*K.moved(K.extrude(prof, -.14, .16, 'u'), (e1, 0, 0)), 'Blank'); G.F.mark('stain', e1 + 3, 15, 1.6, 6, None, .5, 'Blank').mark('flake', e1 + 5.6, 17.2, .25, 3.6, None, 1, 'Blank')
    with skew(G, e1): G.tube([(e1 + .02, z + .05, n) for n, z in prof[5:]], 0, 'RoofTrim', wh=(.40, .03), up=(1, 0, 0)); G.tube([(e1 + .02, ATT, .30), (e1 + .02, BR0, -.46)], 0, 'RoofTrim', wh=(.42, .10), up=(1, 0, 0))
    ring = [F.world(A([x, 0, -9.2]))[:2] for x in np.linspace(u(-1), e1, 12)]; V = A([(*p, 0) for p in ring] + [(*p, 20.92) for p in ring]); i = np.arange(11); G.xyz(V, [np.c_[i + 1, i, i + 12, i + 13]], 'Blank')
    # chimneys, flue, small fittings near the gate end
    q = lambda x, n: F.world(A([x, 0, n]))[:2]; x, y = q(u(17.8), -5.4); G.use(K.WORLD()); G.put(lathe([(.17, 20.8), (.17, 23.62), (.20, 23.62), (.20, 23.69), (.14, 23.69), (.14, 23.5)], 16), 'Zinc', (x, 0, -y)); G.put(lathe([(.30, 20.8), (.30, 21.9), (.18, 22.1)], 16), 'Zinc', (x, 0, -y)); [G.tube([(x, 23.2, -y), (x + a, 21.6, -y + b)], .008, 'Cable', 5) for a, b in ((1.4, .8), (-1.3, .9), (.2, -1.6))]
    x, y = q(u(23.0), -5.7); G.chimney(x, y, 20.5, 23.15, .50, .42, 'Brick', 0, 25, 'Concrete')
    rotunda_part(G)
    # cables looped along the ledge
    G.use(F)
    for z, n, s in ((J0 - .22, 1.12, .012), (J0 - .27, 1.13, .02)): G.cable([(x, z, n) for x in np.linspace(b0 + .3, b1 - .3, 9)], .009, s)
    G.cable([(b1 + .4, 15.4, .46), (b1 + .45, 9.0, .46), (b1 + .5, 6.5, .46)], .008, .004); G.cable([(e1 - .5, 14.2, .44), (e1 - .45, 7.8, .46), (e1 - .2, 5.4, .9)], .010, .01)
    return G
def gate_bay(G, F, u0, u1):
    G.use(F); c = UF(26.17); a, b = upper_ops(c); gate = Op(c, .05, 2.90, 5.08, 'arch', reveal=.75); W, N = .38, .92
    for x0, x1 in ((u0, c - 1.45), (c + 1.45, u1)): plinth(G, x0, x1, N, back=.1)
    low = Op(c, PL - .001, 2.90, 5.13 - PL + .001, 'arch', reveal=.75); gate_stones(G, u0, u1, c, N, low); ledge(G, u0, u1, N, back=.1); G.sheet(u0, u1, LED + .02, N, 'Trim', True)
    for sg in (-1, 1): G.bar(c + sg * 1.45 - .001, 0, c + sg * 1.45 + .001, PL, N - .75, N, 'Ground', 0)
    nf = N - .62; zs = 3.68; gate_leaves(G, c, nf, zs); fanlight(G, c, nf, zs); head(G, c, 5.20, N + .10)
    # balcony on two big consoles with wreaths
    s0, s1, zt, d = c - 1.74, c + 1.74, LED + .06, 1.55
    for sg in (-1, 1):
        x = c + sg * 1.42; G.use(F)
        console(G, x, zt - .34, N)
    arun(G, s0 + .1, s1 - .1, zt - .33, A([(d - .16, 0), (d - .12, .04), (d - .12, .09), (d - .03, .13), (d, .17), (d, .30), (d - .02, .33), (d - .1, .33)]), d - .1, 'Crust', back=.38, drip=.9); G.sheet(s0 - .02, s1 + .02, zt, d - .08, 'Trim', True); G.sheet(s0, s1, zt - .33, d - .15, 'SoffitStone'); r = G.rng
    G.F.mark('stain', c, zt - .30, 3.7, .30, None, 1., 'Crust').mark('stain', c - .5, zt - .32, 1.9, .22, None, 1., 'Crust')
    for i in range(int((s1 - s0 - .9) / .10)): G.put(LUMP, 'Trim', (s0 + .5 + i * .10, zt - .43, N + .015), None, (.034, .048, .026))
    for q0, q1 in ((-.75, .30), (.15, .55), (.95, .35)):                                 # clusters of lost skin on the underside
        for i in range(16): e = r.uniform(.012, .055); G.put(lathe([(e * .5, 0), (0, .001)], 7), 'Joint', (c + q0 + r.gauss(0, .22) if hasattr(r, 'gauss') else c + q0 + r.normal(0, .22), zt - .3315, N + .12 + abs(q1 * r.uniform(.2, 1.))), ('u', 180), (1, 1, r.uniform(.4, 1)))
    G.balustrade([(s0 + .17, .45), (s0 + .17, d - .18), (s1 - .17, d - .18), (s1 - .17, .45)], zt, .80, 'Trim', spacing=.235, pier=.27, pier_every=3.4, r=.062); flower_rack(G, c - .35, zt + .52, d + .06, 1.5)
    G.F.drip(s0, s1, zt - .33, 1.3, .9); G.F.mark('stain', c, J0 - .9, 3.4, .9, None, .6, 'Ground')
    # wall above, arched window under a hood on long consoles
    awall(G, (u0, LED, u1, ARB + .1), [a, b], 'Wall', raised=bond(u0, u1, LED, ARB, [a, b]), low='Joint', n=W - .01, back=-.2); upper_windows(G, a, b, W); G.sweep(a.head_path, [(0, 0), (0, .02), (.05, .02), (.05, 0)], 'Trim', n=W)
    with G.at(0, 0, W):
        G.run(c - 1.18, c + 1.18, 11.50, A([(.0, 0), (.10, .02), (.12, .08), (.34, .10), (.34, .20), (.38, .22), (.46, .32), (.46, .38), (0, .66)]), 'Trim', drip=1.); G.dentils(c - 1.1, c + 1.1, 11.52, .07, .06, .05, .08, 'Trim', n=.10)
        for sg in (-1, 1): G.bracket(c + sg * 1.02, 11.54, .21, 1.42, .30, 'Trim'); G.garland(c + sg * 1.02 - .06, c + sg * 1.02 + .06, 10.30, .22, .045, 'Trim', .05, drops=False)
        G.bracket(c, 11.52, .30, .80, .24, 'Trim'); G.cartouche(c, 11.05, .34, .5, .07, 'Trim', .20); G.run(c - .82, c + .82, W2B - .08, K.profile('sill', .08, .08), 'Trim', drip=.4)
    wall_anchor(G, UF(24.45), 9.3, W); entablature(G, u0, u1, .60, W - .01, -.2, ends=('return', 'cut')); attic(G, u0, u1, .22, [c], back=-.8)
    pipe(G, u0 + .16, .1, ARB + 1.2, 0.40, .072, top=(ARB + 1.75, .95), shoe=True); pipe(G, u0 + .14, AT0 + .15, ATT, 0.24, .05, shoe=False)
    # iron plant stand by the gate
    x0, x1 = u0 + .25, c - 1.62
def head(G, u, z, n):
    """Head with a winged brimmed hat on the keystone. Modelled as a height field over an ellipsoid; the features are a free reading of the photo."""
    g = lambda x, y, a, b, sx, sy: np.exp(-((x - a) / sx) ** 2 - ((y - b) / sy) ** 2)
    with G.at(u, z, n):
        G.put(K.extrude([(-.16, -.20), (.16, -.20), (.27, .72), (-.27, .72)], -.12, .10), 'Trim'); G.put(K.extrude([(-.17, -.20), (.17, -.20), (.19, -.10), (-.19, -.10)], .08, .15), 'Trim')
    with G.at(u, z - .085, n - .03, scale=1.22):
        th, ph = np.radians(np.linspace(-105, 105, 76)), np.radians(np.linspace(-82, 80, 84)); T_, P_ = np.meshgrid(th, ph); x, y, c = np.sin(T_) * np.cos(P_), np.sin(P_), np.cos(T_) * np.cos(P_); f = c > .05
        d = .046 * g(x, y, 0, -.10, .13, .13) + .030 * g(x, y, 0, .10, .10, .22) + .014 * g(x, y, 0, .36, .55, .12) - .020 * (g(x, y, -.40, .14, .20, .10) + g(x, y, .40, .14, .20, .10)) + .013 * (g(x, y, -.40, .13, .13, .055) + g(x, y, .40, .13, .13, .055)) - .008 * (g(x, y, .17, -.16, .08, .08) + g(x, y, -.17, -.16, .08, .08))
        d += .010 * (g(x, y, -.52, -.12, .22, .16) + g(x, y, .52, -.12, .22, .16)) + .015 * g(x, y, 0, -.42, .19, .035) + .014 * g(x, y, 0, -.53, .16, .045) - .013 * g(x, y, 0, -.475, .24, .018) - .008 * g(x, y, 0, -.63, .20, .05) + .018 * g(x, y, 0, -.80, .22, .12) - .006 * g(x, y, 0, -.30, .05, .06)
        k = 1 + d * f / .15; neck = np.stack([.128 * x * k * (1 - .16 * np.clip(-y, 0, 1)), .30 + .188 * y, .13 + .150 * c * k], -1); V, F = K.loft(neck, closed=False, caps=False); G.add(V, F, 'Trim')
        G.put(lathe([(0, -.22), (.095, -.20), (.082, -.02), (.085, .10)], 18), 'Trim', (0, .10, .11))
        for sg in (-1, 1): lumps(G, [(sg * (.112 + .022 * math.sin(3 * e)), .20 + .24 * e, .155 + .055 * e + G.rng.uniform(-.02, .03)) for e in np.linspace(0, 1, 9)], .030)
        lumps(G, [(.112 * math.sin(e), .435 + .01 * math.cos(5 * e), .13 + .150 * math.cos(e)) for e in np.linspace(-1.35, 1.35, 13)], .027)
        G.put(lathe([(.120, -.012), (.205, -.030), (.222, -.018), (.222, -.004), (.200, .006), (.150, .022), (.143, .07), (.128, .12), (.09, .160), (.04, .178), (0, .182)], 30), 'Trim', (0, .475, .125), ('u', 6))
        for sg in (-1, 1):                                                                       # feathered wings on the hat
            for i in range(5): t = i / 4; G.put(LUMP, 'Trim', (sg * (.165 + .05 * t), .585 + .035 * i, .10 - .035 * i), ('n', -sg * (62 - 16 * i)), (.028, .115 + .01 * i, .020))
def wall_anchor(G, u, z, n):
    """Cast ornament on the wall beside the pipe: four leaf arms round a boss."""
    with G.at(u, z, n):
        G.put(LUMP, 'Stain', (0, 0, .03), None, (.045, .045, .04))
        for a in range(0, 360, 90): d = A([math.cos(rad(a)), math.sin(rad(a))]); q = A([-d[1], d[0]]); G.tube(np.r_[[(*(d * .03), .025)], [(*(d * .16), .03)]], .016, 'Stain', 6); G.put(LUMP, 'Stain', (*(d * .155), .03), ('n', a - 90), (.032, .05, .02)); [G.tube(np.c_[K.spiral(0, 0, .038, .012, a + 90 * sg, -1.1 * sg, 14) + d * .085 + q * sg * .042, np.full(14, .025)], .010, 'Stain', 5) for sg in (-1, 1)]
def console(G, x, z, N):
    """Balcony console: egg-moulded slab, leaf-covered drum with volutes, hanging wreath, long tapering leg with a relief panel and an end block."""
    r = G.rng; w = .165
    with G.at(x, z, N):
        G.put(box(.50, .05, .72, .008), 'Trim', (0, -.025, .32)); G.put(box(.42, .11, .62, .008), 'Trim', (0, -.10, .29)); egg = lathe([(0, -1), (.55, -.75), (.95, -.1), (1, .35), (.7, .85), (0, 1)], 9)
        for e in np.linspace(-.18, .18, 5): G.put(egg, 'Trim', (e, -.10, .605), None, (.033, .050, .028)); G.put(box(.010, .10, .03, 0), 'Trim', (e + .045, -.10, .605)) if e < .17 else None
        for sg in (-1, 1):
            for e in np.linspace(.06, .54, 7): G.put(egg, 'Trim', (sg * .215, -.10, e), None, (.028, .050, .033))
        G.put(lathe([(0, -w), (.145, -w), (.17, -w + .02), (.17, -w + .04), (.150, -w + .05), (.150, w - .05), (.17, w - .04), (.17, w - .02), (.145, w), (0, w)], 26), 'Trim', (0, -.33, .34), ('n', 90))
        for sg in (-1, 1): sp = K.spiral(0, 0, .135, .02, 90, 1.9, 40); G.tube(np.c_[np.full(40, sg * (w + .004)), sp[:, 1] - .33, sp[:, 0] + .34], .013, 'Trim', 6)
        lumps(G, [(r.uniform(-w + .06, w - .06), -.33 + .152 * math.sin(a), .34 + .152 * math.cos(a)) for a in np.linspace(-1.1, 1.75, 110)], .021, flat=.55); lumps(G, [(e, -.175 + .02 * math.cos(9 * e), .42) for e in np.linspace(-.12, .12, 7)], .045)
        a = np.linspace(0, TAU, 27)[:-1]; ring = lambda q, k: [(.150 * math.cos(t) + r.uniform(-k, k), -.56 + .165 * math.sin(t) + r.uniform(-k, k), .43 - .10 * math.sin(t) + r.uniform(-k, k) + q) for t in a]
        G.tube(ring(0, 0), .044, 'Trim', 8, closed=True); [lumps(G, ring(o_, .024), .023) for o_ in (.030, .022, .0, .012)]
        t = np.linspace(0, 1, 12); nz = .30 * (1 - t) ** 1.7 + .13 + .03 * t; y = -.42 - .84 * t; hw = w - .035 * t; G.add(*K.loft(np.stack([[(-h, q, -.02), (h, q, -.02), (h, q, m), (h - .028, q, m), (h - .040, q, m - .014), (-h + .040, q, m - .014), (-h + .028, q, m), (-h, q, m)] for h, q, m in zip(hw, y, nz)][::-1])), 'Trim')
        lumps(G, [(r.uniform(-.085, .085), -.60 - .60 * e, float(np.interp(.215 + .715 * e, t, nz)) - .006) for e in np.linspace(0, 1, 90)], .019, flat=.55)
        for sg in (-1, 1): lumps(G, [(sg * (w - .03 * e), -.50 - .66 * e, .55 * float(np.interp(.10 + .78 * e, t, nz))) for e in np.linspace(0, 1, 16)], .026)
        G.put(box(.36, .03, .25, .006), 'Trim', (0, -1.255, .105)); G.put(box(.33, .17, .22, .008), 'Trim', (0, -1.35, .10))
def gate_stones(G, u0, u1, c, N, low):
    """Blocks of the gate bay: every course bends at an elbow and runs into the arch, each joint with its round moulding."""
    zc, R0, k = 3.68, 1.64, 9; cz = (J0 - PL) / k; Z = [PL + i * cz for i in range(k + 1)]; TH = {5: 10., 6: 25., 7: 41., 8: 58.}; pol = lambda r_, t: (r_ * math.cos(rad(t)), zc + r_ * math.sin(rad(t))); arc = lambda a, b: [pol(R0, t) for t in np.linspace(b, a, max(2, int(abs(b - a) / 3)))]
    el = {i: ((Z[i] - zc) / math.tan(rad(t)), Z[i]) for i, t in TH.items()}; raised, tt = [], np.radians(np.linspace(-90, 90, 6)); roll = np.c_[.026 * np.sin(tt), .032 * np.cos(tt)][::-1]
    for sg, X in ((1, u1 - c), (-1, c - u0)):
        P = [[(R0, Z[i]), (X, Z[i]), (X, Z[i + 1]), (R0, Z[i + 1])] for i in range(4)] + [[(R0, Z[4]), (X, Z[4]), (X, Z[5]), el[5]] + arc(0, TH[5])] + [[pol(R0, TH[i]), el[i], (X, Z[i]), (X, Z[i + 1]), el[i + 1]] + arc(TH[i], TH[i + 1]) for i in (5, 6, 7)]
        top = (J0 - zc) / math.tan(rad(73.)); P += [[pol(R0, 58.), el[8], (X, Z[8]), (X, J0), (top, J0)] + arc(58., 73.), [pol(R0, 73.), (top, J0), (.27, J0)] + arc(73., 80.6)]
        for q in P: q = A(q); q = K.inset(q, .028); raised.append((np.c_[c + sg * q[:, 0], q[:, 1]][::sg], .035))
        for i in range(1, k):
            path = [(X, Z[i]), (R0, Z[i])] if i < 5 else [(X, Z[i]), el[i], pol(R0 - .01, TH[i])]; path = path if i < 5 else [path[0], path[1], path[2]]; q = A(path); G.sweep(np.c_[c + sg * q[:, 0], q[:, 1]][::-sg], roll, 'Ground', n=N)
        q = A([(top, J0), pol(R0, 73.)]); G.sweep(np.c_[c + sg * q[:, 0], q[:, 1]][::-sg], roll, 'Ground', n=N)
        for i in range(k): x = (X + (R0 if i < 5 else el[i][0])) / 2 + (.13 if i % 2 else -.10); G.bar(c + sg * x - .012, Z[i] + .03, c + sg * x + .012, Z[i + 1] - .03, N + .01, N + .038, 'Joint', 0)
    awall(G, (u0, PL, u1, J0), [low], 'Ground', raised=raised, n=N, back=.1)
    G.sweep(low.head_path, [(0, -.02), (0, .040), (.012, .050), (.165, .050), (.178, .040), (.178, 0)], 'Ground', n=N)
    for t in np.arange(6., 85, 13.2):
        for sg in (-1, 1): q = [(c + sg * (1.45 + e) * math.cos(rad(t)), zc + (1.45 + e) * math.sin(rad(t)), N + .051) for e in (.004, .172)]; G.tube(q, 0, 'Joint', wh=(.022, .004), up=(0, 0, 1))
    for z in np.arange(PL + .35, 3.6, .42): [G.bar(c + sg * 1.538 - .084, z, c + sg * 1.538 + .084, z + .022, N + .03, N + .053, 'Joint', 0) for sg in (-1, 1)]
def gate_leaves(G, c, nf, zs):
    """Two leaves with barred openings over solid panels, under a panelled board; frosted panes behind the bars."""
    m, z0, z1 = 'DoorDark', .05, zs - .46; G.bar(c - 1.45, zs - .46, c + 1.45, zs + .14, nf - .06, nf + .05, m, .008); G.bar(c - 1.45, zs + .06, c + 1.45, zs + .15, nf, nf + .11, m, .012); G.bar(c - 1.45, zs - .50, c + 1.45, zs - .43, nf, nf + .09, m, .010)
    for x0, x1 in ((-1.38, -.05), (.05, 1.38)): G.sweep(rect(c + x0 + .06, zs - .38, c + x1 - .06, zs + .01), [(-.035, nf + .05), (-.035, nf + .062), (0, nf + .075), (.012, nf + .05)], m, closed=True)
    G._pane(rect(c - 1.42, 1.30, c + 1.42, z1), nf - .035, 'Frosted'); G.bar(c - 1.45, z0, c + 1.45, 1.30, nf - .05, nf, m, 0)
    for sg in (-1, 1):
        X = lambda a, b: (c + min(sg * a, sg * b), c + max(sg * a, sg * b))
        for a, b in ((.0, .13), (.31, .39), (.80, .88), (1.07, 1.15), (1.33, 1.45)): x0, x1 = X(a, b); G.bar(x0, z0, x1, z1, nf - .05, nf + .035, m, .006)
        for za, zb in ((z0, .28), (1.26, 1.40), (1.98, 2.05), (2.62, 2.70), (z1 - .09, z1)): x0, x1 = X(.0, 1.45); G.bar(x0, za, x1, zb, nf - .05, nf + .030, m, .006)
        for a, b in ((.13, .31), (.39, .80), (.88, 1.07), (1.15, 1.33)):
            k = 2 if b - a > .3 else 1
            for i in range(k): x = sg * (a + (b - a) * (i + 1) / (k + 1)); G.tube([(c + x, 1.36, nf), (c + x, z1 - .05, nf)], .011, 'Iron', 6); [G.put(LUMP, 'Iron', (c + x, z, nf), None, (.024, .034, .024)) for z in (1.70, 2.34, 2.92)]
            x0, x1 = X(a + .03, b - .03); G.sweep(rect(x0, .33, x1, 1.21), [(-.02, nf), (-.02, nf + .012), (0, nf + .024), (.014, nf)], m, closed=True)
    G.bar(c - .035, z0, c + .035, z1, nf + .02, nf + .060, m, .010); G.tube([(c + .10, 1.10, nf + .03), (c + .10, 1.10, nf + .10), (c + .22, 1.09, nf + .10)], .011, 'Steel', 6); G.bar(c - 1.45, 0, c + 1.45, .05, nf - .3, nf + .2, 'Pavement', 0)
def fanlight(G, c, nf, zs):
    """Iron fanlight traced from the photo: outer spokes with four scrolls, a band of five rings of wire with rosettes, two plain arcs, three winged staffs with paired snakes, two loose snakes at the foot."""
    z0 = zs + .15; arc = lambda r, k=44: np.c_[r * np.cos(np.linspace(0, math.pi, k)), r * np.sin(np.linspace(0, math.pi, k))]; ir = lambda P, r, n=0., k=6, closed=False: G.tube(np.c_[A(P) + [c, z0], np.full(len(P), nf + .02 + n)], r, 'Iron', k, closed=closed)
    fan = np.r_[K.arc_path(c, zs, 2.90, 1.45, 44), [(c - 1.45, zs)]][:-1]; G.add(np.c_[fan, np.full(len(fan), nf - .02)], [K.tess(fan)], 'Frosted'); G.sweep(K.arc_path(c, zs, 2.90, 1.45, 44), [(-.15, nf - .04), (-.15, nf + .01), (-.13, nf + .03), (-.09, nf + .03), (-.07, nf + .06), (-.02, nf + .07), (0, nf + .07)], 'DoorDark')
    for r_, w in ((.905, .015), (.94, .007), (.965, .007), (.99, .007), (1.03, .015), (.655, .012), (.545, .012)): ir(arc(r_), w)
    dirs = lambda t: (A([math.cos(rad(t)), math.sin(rad(t))]), A([-math.sin(rad(t)), math.cos(rad(t))]))
    for t in np.arange(0, 181, 22.5):
        d, q = dirs(t); edge = t in (0., 180.); end = 1.155 if edge else 1.285
        if not edge: G.tube(np.c_[A([d * 1.03, d * (end + .01)]) + [c, z0], [nf + .02] * 2], 0, 'Iron', wh=(.030, .018), up=(0, 0, 1))
        for sg in (-1, 1):
            if edge and sg * (1 if t == 0 else -1) < 0: continue
            for rr, out in ((1.03, 1), (end, -1)): cc = d * (rr + out * .050) + q * sg * .062; ir(K.spiral(0, 0, .050, .012, t + 90 * sg + 90 + 90 * sg * out, -1.5 * sg * out, 22) + cc, .0085, 0., 5); ir([d * (rr + out * .10) + q * sg * .012, d * (rr + out * .055) + q * sg * .012, d * (rr + out * .004) + q * sg * .030], .008, 0., 5)
    for t in (11.25, 22.5, 33.75, 56.25, 67.5, 78.75, 101.25, 112.5, 123.75, 146.25, 157.5, 168.75): d, q = dirs(t); ir(K.circle(*(d * .967), .034, 14), .009, .008, 6, True)
    e = np.linspace(0, 1, 60)
    for t in (45., 90., 135.):
        d, q = dirs(t); ir(K.circle(*(d * .967), .085, 24), .015, .010, 6, True); L = .90
        for a in (0, math.pi): x = .011 * np.sin(e * 60 + a); ir(d * (e * L)[:, None] + q * x[:, None], .0105, 0., 5)
        for sg in (-1, 1):
            y = np.linspace(.03, .70, 46); amp = .018 + .062 * (y / .70); x = sg * amp * np.sin(y / .70 * math.pi * 3); w = np.linspace(.008, .017, 46); G.add(*K.tube(np.c_[d * y[:, None] + q * x[:, None] + [c, z0], nf + .038 + .014 * np.cos(y / .70 * math.pi * 3) * sg], w, 6), 'Iron')
            h = A([(0, .70), (-.055, .74), (-.090, .79), (-.085, .845), (-.050, .865), (-.024, .84), (-.030, .80)]) * [sg, 1]; ir([d * b + q * a for a, b in h], .0145, .018); ir([d * .865 + q * -sg * .050, d * .80 + q * -sg * .030], .018, .02)
            w_ = [(.015, .90), (.07, .955), (.15, .965), (.235, .935), (.205, .905), (.195, .895), (.165, .872), (.155, .862), (.125, .842), (.112, .838), (.080, .824), (.030, .85)]; q_ = [d * b + q * sg * a + A([c, z0]) for a, b in w_]; q_ = q_ if K.area2(q_) > 0 else q_[::-1]; G.plate(q_, nf + .026, nf + .042, 'Iron')
            for a0_, b0_, a1_, b1_ in ((.03, .90, .225, .930), (.03, .885, .19, .892), (.03, .872, .145, .858), (.03, .86, .10, .836)): ir([d * b0_ + q * sg * a0_, d * (.5 * (b0_ + b1_) + .008) + q * sg * .5 * (a0_ + a1_), d * b1_ + q * sg * a1_], .0065, .024, 5)
        ir([d * .88, d * .93], .024, .015)
    for sg in (-1, 1):
        x = np.linspace(1.0, .50, 34); y = .055 + .040 * np.sin((1.0 - x) / .50 * TAU * 1.25 + 1.2); G.add(*K.tube(np.c_[c + sg * x, z0 + y, np.full(34, nf + .035)], np.linspace(.016, .024, 34), 7), 'Iron'); ir(np.c_[sg * (.50 + .055 * np.sin(np.linspace(0, 4.4, 14)) * -1), y[-1] + .045 - .045 * np.cos(np.linspace(0, 4.4, 14))], .019, .015)
def rotunda_part(G):
    F = rotunda(); G.use(F); bays = [R1 + i * DR for i in range(3)]; c = [UR(t) for t in bays]; L = F.L; HA = 17.3; r = G.rng
    ops = [upper_ops(u) for u in c]; flat = [o for p in ops for o in p]; awall(G, (0, LED, L, ARB + .1), flat, 'Wall', raised=bond(0, L, LED, ARB, flat), low='Joint', n=-.01, back=-.3)
    for u, (a, b) in zip(c, ops): upper_windows(G, a, b, 0); sill2(G, u, 0); key_ornament(G, u, 10.84, 0); G.sweep(a.head_path, [(0, 0), (0, .02), (.05, .02), (.05, 0)], 'Trim')
    cols = sorted(UR(t + s * HA) for t in bays for s in (-1, 1))
    for x in cols: G.put(box(1.28, PED - LED - .1, 1.0, .01), 'Wall', (x, (PED + LED) / 2 - .05, .18)); G.run(x - .64, x + .64, PED - .12, K.profile('plinthcap', .12, .05), 'Trim', n=.67, drip=0); G.sheet(x - .64, x + .64, PED, .67, 'Trim', True); column(G, x, .14, .41)
    entablature(G, .1, L - .1, .46, -.01, -.5, lamps=False)
    # ground floor with portals
    n = .80; k = (RR + n) / RR; P = [Op(u, .44, 1.42 / k, 4.32, reveal=.62) for u in sorted(c)]; a0, a1 = UR(309), UR(157.5)
    fr = [(rect(o.u - .355 / k - o.w / 2, .44, o.u + o.w / 2 + .355 / k, 5.16), .0) for o in P]; edges = [a0] + [x for o in P for x in (o.u - o.w / 2 - .355 / k, o.u + o.w / 2 + .355 / k)] + [a1]
    awall(G, (a0, .0, a1, 6.10), [Op(o.u, .0, o.w, 4.76, reveal=.62) for o in P], 'Ground', n=n, back=-.2)
    for x0, x1 in zip(edges[::2], edges[1::2]): plinth(G, x0, x1, n, back=0); rustic(G, x0, x1, n + .012, [], z1=5.70, back=0)
    for i, o in enumerate(P):
        with G.at(0, 0, n):
            G.sweep([(o.u + o.w / 2, .0), (o.u + o.w / 2, 4.76), (o.u - o.w / 2, 4.76), (o.u - o.w / 2, .0)], [(0, 0), (0, .10), (.03, .12), (.27, .12), (.30, .15), (.355, .15), (.355, 0)], 'Trim'); w = o.w
            G.sweep(rect(o.u - .86, 5.27, o.u + .86, 5.93), K.architrave(.09, .035, 1), 'Trim', closed=True); q = Op(o.u, .44, w, 4.32, reveal=.62); G.door(Op(o.u, .44, w, 2.95, reveal=.62), 'Door', leaves=2, panels=(.30, .70), glazed=1, frame=.09, n=-.50, step=0); G.bar(o.u - w / 2, 3.39, o.u + w / 2, 3.55, -.62, -.44, 'Door', .01)
            t = Op(o.u, 3.55, w, 1.21, reveal=.62); G.window(t, 'Door', leaves=1, bars=(1, 1), n=-.50, curtain='none', depth=.7, frame=.08)
            for j in range(7): G.tube([(o.u - w / 2 + .15 + j * (w - .3) / 6, 3.62, -.46), (o.u - w / 2 + .15 + j * (w - .3) / 6, 4.68, -.46)], .010, 'Iron', 6)
            G.tube(np.c_[K.circle(o.u, 4.15, .30, 26), np.full(26, -.45)], .012, 'Gold', 6, closed=True); G.tube(np.c_[K.circle(o.u, 4.15, .17, 20), np.full(20, -.45)], .010, 'Gold', 6, closed=True)
            for sg in (-1, 1):
                for x in np.linspace(.13, .13 + .36, 4): G.tube([(o.u + sg * x, 1.50, -.47), (o.u + sg * x, 3.12, -.47)], .007, 'Gold', 5)
            G.bar(o.u - w / 2, .0, o.u + w / 2, .44, -.62, -.05, 'Pavement', .01)
            for j in range(3): G.bar(o.u - w / 2 - .30 * (j > 0) - .12 * j, 0, o.u + w / 2 + .30 * (j > 0) + .12 * j, .44 - .145 * j, -.06, .20 + .32 * j, 'Pavement', .012)
    for u_ in ((c[0] + c[1]) / 2, (c[1] + c[2]) / 2): G.bar(u_ - .30, 2.0, u_ + .30, 2.85, n + .05, n + .085, 'PlaqueBlank', .006)              # plaque, left blank
    for x in cols: G.use(F); G.bar(x - .17, 5.05, x + .17, 6.06, n - .02, n + .16, 'Trim', .01); G.bar(x - .10, 5.42, x + .10, 5.90, n + .15, n + .19, 'Trim', .008); G.bracket(x, 6.06, .34, .44, 1.05 + n - .15, 'Trim', 'block'); G.put(lathe([(0, -.10), (.05, -.06), (.07, 0)], 10), 'Trim', (x, 5.05, n + .08)); G.put(box(.20, .22, .03, .01), 'Trim', (x, 5.84, 1.72))
    # continuous balcony
    y0, y1 = UR(306), UR(161.5); d = 1.72; arun(G, y0 + .1, y1 - .1, 6.02, A([(d - .28, 0), (d - .24, .03), (d - .24, .08), (d - .10, .14), (d - .03, .22), (d, .26), (d, .40), (d - .03, .44), (d - .14, .46)]), d - .12, 'Trim', back=.0, drip=1.); G.sheet(y0, y1, 6.48, d - .13, 'Trim', True); G.sheet(y0, y1, 6.02, d - .27, 'Trim')
    nb = d - .20; G.balustrade([(y0 + .13, .5), (y0 + .13, nb), (y1 - .13, nb), (y1 - .13, .5)], 6.48, .78, 'Trim', spacing=.165, pier=.62, pier_every=1.62, r=.058)
    for u in c: flower_rack(G, u, 6.92, nb + .24, 1.1)
    for u in c: G.F.drip(u - .5, u + .5, 6.02, 1.4, .8)
    # drum with hooded windows, strips and carved drops
    G.run(-.2, L + .2, 0, [(1.36, AT0 + .03), (.22, AT0 + .12)], 'Zinc', ends=('open', 'open'), drip=0); dn = .22; kd = (RR + dn) / RR; o3 = [Op(u, WAB, .92 / kd, WAT - WAB, reveal=.13) for u in c]; awall(G, (-.3, AT0, L + .3, 20.1), o3, 'Wall', raised=bond(-.3, L + .3, AT0 + .1, 19.7, o3, course=.40, length=.9), low='Joint', n=dn, back=-.5)
    G.run(-.3, L + .3, 16.98, K.profile('base', .36, .07), 'Trim', n=dn, drip=0)
    for o in o3:
        u = o.u
        with G.at(0, 0, dn):
            G.window(o, leaves=1, bars=(1, 1), frame=.05, leaf=.05, curtain='none', depth=.9); G.sweep(o.head_path, K.architrave(.12, .04, 1), 'Trim'); G.run(u - .62, u + .62, WAB - .10, K.profile('sill', .10, .10), 'Trim', drip=.6)
            for sg in (-1, 1): G.bracket(u + sg * .70, 19.0, .17, .46, .24, 'Trim'); G.bar(u + sg * .70 - .09, 17.35, u + sg * .70 + .09, 18.56, 0, .035, 'Trim', .006)
            G.bracket(u, 19.08, .15, .25, .14, 'Trim'); G.run(u - .88, u - .56, 18.96, K.profile('string', .10, .27), 'Trim', drip=0); G.run(u + .56, u + .88, 18.96, K.profile('string', .10, .27), 'Trim', drip=0)
            G.sweep(K.arc_path(u, 19.04, 1.66, .27, 14), [(-.03, 0), (-.03, .22), (.01, .27), (.05, .27), (.10, .33), (.14, .33), (.15, 0)], 'Trim')
        for s in (-1, 1): x = UR(R1 + round(((T0 - math.degrees(u / RR)) - R1) / DR) * DR + s * 14.2); G.bar(x - .09, 17.36, x + .09, 19.72, dn, dn + .05, 'Trim', .006)
    for t in (R1 + DR / 2, R1 + 1.5 * DR, R1 - DR / 2 + 2, R1 + 2.5 * DR):
        x = UR(t)
        if .3 < x < L - .1:
            for i in range(9): zz = 19.25 - i * .17; G.cartouche(x + .02 * math.sin(i * 2.1), zz, .40 - .022 * i, .26, .08, 'Trim', dn) if i % 3 == 0 else G.garland(x - .17 + .008 * i, x + .17 - .008 * i, zz + .06, .09, .075, 'Trim', dn, drops=False)
    G.run(-.4, L + .4, 19.72, A([(dn, 0), (dn + .05, .02), (dn + .05, .12), (dn + .10, .15), (dn + .14, .24), (dn + .30, .27), (dn + .30, .36), (dn + .38, .45), (dn + .38, .50), (dn - .05, .56), (dn - .35, .58)]), 'Trim', drip=.6, ends=('open', 'open'))
    dome(G)

DP = A([(5.02, 20.24), (4.97, 20.50), (4.90, 20.62), (4.80, 21.0), (4.76, 21.6), (4.71, 22.2), (4.63, 22.8), (4.51, 23.4), (4.24, 24.0), (3.90, 24.55), (3.45, 25.10), (2.92, 25.58), (2.30, 26.02), (1.62, 26.37), (1.02, 26.60)])
class small:
    """Scales everything put into G about the current local origin."""
    def __init__(s, G, k): s.G, s.k = G, k
    def __enter__(s):
        G, k = s.G, s.k; s.o = G.xf_no6 = G.add
        def add(V, F, mat, *a, **kw): return s.o(A(V) * k, F, mat, *a, **kw)
        G.add = add
    def __exit__(s, *e): del s.G.add; del s.G.xf_no6
def dome(G):
    x, y = RC - ORG; G.use(K.WORLD()); P = DP; l = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; at = lambda s: A([np.interp(s, l, P[:, 0]), np.interp(s, l, P[:, 1])]); cs = lambda a: A([math.sin(rad(a)), 0, math.cos(rad(a))])
    def nrm(s): q = at(min(s + .05, l[-1])) - at(max(s - .05, 0)); q /= np.hypot(*q); return A([q[1], -q[0]])
    def pt(a, s, h=0.): p = at(s) + nrm(s) * h; return A([p[0] * math.sin(rad(a)), p[1], p[0] * math.cos(rad(a))])
    def patch(a0, a1, s0, s1, h, mat, na=8, ns=14, skirt=.05):
        aa, ss = np.linspace(a0, a1, na + 1), np.linspace(s0, s1, ns + 1); f = lambda s: 1.0; R = A([[pt(a, s, h) for a in aa] for s in ss]); V, F = K.loft(R, closed=False, caps=False); rr = A([at(s)[0] for s in ss]); U = np.stack([np.radians(aa)[None] * rr[:, None], np.repeat(ss[:, None], na + 1, 1)], -1).reshape(-1, 2); G.add(V, F, mat, [U[F[0]]])
        if skirt:
            loop = [(a, ss[0]) for a in aa] + [(aa[-1], s) for s in ss[1:]] + [(a, ss[-1]) for a in aa[::-1][1:]] + [(aa[0], s) for s in ss[::-1][1:-1]]; t = A([pt(a, s, h) for a, s in loop]); b = A([pt(a, s, h - skirt) for a, s in loop]); V, F = K.loft(np.stack([b, t]), caps=False); G.add(V, F, mat)
    with G.at(x, 0, -y):
        G.put(lathe(P, 84), 'RoofGrey', (0, 0, 0)); G.put(lathe([(5.02, 20.24), (5.06, 20.30), (5.06, 20.42), (4.98, 20.50)], 84), 'RoofTrim', (0, 0, 0))
        for i in range(7):
            a = 180 - (R1 + i * DR); s0, s1 = .62, l[-1] - 2.55
            # scale-clad panel with a raised rim that narrows upwards
            patch(a - 12.6, a + 12.6, s0, s1, .035, 'DomeRows', 10, 16, .035); rim = [(a - 13, s) for s in np.linspace(s0 - .06, s1 + .05, 15)] + [(q, s1 + .08) for q in np.linspace(a - 12, a + 12, 7)] + [(a + 13, s) for s in np.linspace(s1 + .05, s0 - .06, 15)] + [(q, s0 - .06) for q in np.linspace(a + 12, a - 12, 9)]
            G.tube([pt(q, s, .045) for q, s in rim], .035, 'RoofTrim', 6, closed=True); patch(a - 9, a + 9, s1 + .30, l[-1] - .75, .02, 'RoofTrim', 6, 6, .02)
            for q in (-7.5, 7.5): G.put(lathe([(0, 0), (.10, .01), (.06, .05), (0, .06)], 10), 'RoofTrim', pt(a + q, s1 + .22, .03), ('u', 60))
            # round window with eared frame
            so = float(np.interp(23.16, P[:, 1], l)); c = pt(a, so, 0); rr = math.hypot(c[0], c[2])
            with G.at(*(cs(a) * (rr + .15) + [0, 23.16, 0]), rot=('z', a)), small(G, .80):
                G.put(lathe([(.62, -.55), (.62, .10), (.60, .16), (.52, .20), (.44, .20), (.40, .14), (.36, .13), (.34, .06)], 28), 'RoofTrim', (0, 0, 0), ('u', 90)); G.put(lathe([(.36, 0), (0, 0)], 24), 'Glass', (0, 0, .05), ('u', 90)); G.put(lathe([(.36, 0), (0, 0)], 24), 'Room', (0, 0, -.25), ('u', 90)); G.put(lathe([(.36, -.28), (.36, .06)][::-1], 24), 'Room', (0, 0, 0), ('u', 90)); G.bar(-.34, -.012, .34, .012, .05, .075, 'Frame', 0); G.bar(-.012, -.34, .012, .34, .05, .075, 'Frame', 0)
                G.sweep(K.arc_path(0, .08, 1.36, .62, 16), [(0, -.7), (0, .26), (.05, .30), (.10, .30), (.10, -.9)], 'RoofTrim')
                for sg in (-1, 1): G.put(box(.30, .15, .85, .02), 'RoofTrim', (sg * .78, .06, -.18)); G.put(box(.20, .30, .30, .02), 'RoofTrim', (sg * .66, -.24, .02)); G.put(lathe([(0, -.08), (.08, -.06), (.10, 0), (.08, .06), (0, .08)], 12), 'RoofTrim', (sg * .60, -.52, .10)); G.put(lathe([(0, -.22), (.05, -.10), (.045, 0)], 8), 'RoofTrim', (sg * .60, -.58, .06))
            # ribs between the panels: two moulded triple rolls ending in knobs, a leaf strip in the middle
            b = a - DR / 2
            for sg in (-1, 1):
                top = l[-1] - .35
                for q, rr_, h in ((-2.1, .070, .06), (0, .115, .10), (2.1, .070, .06)):
                    ss = np.linspace(.62, top, 24); w = [min(1., .35 + at(s)[0] / 4.9 * .65) for s in ss]; G.add(*K.tube([pt(b + sg * (7.8 + .0) + q, s, h) for s in ss], A(w) * rr_, 7), 'RoofTrim')
                e = pt(b + sg * 7.8, .42, .12); G.put(lathe([(0, -.20), (.11, -.17), (.20, -.05), (.20, .05), (.12, .16), (0, .20)], 14), 'RoofTrim', e); patch(b + sg * 7.8 - 3.4, b + sg * 7.8 + 3.4, .02, .60, .10, 'RoofTrim', 3, 3, .1)
            ss = np.linspace(.62, l[-1] - .8, 26); G.add(*K.tube([pt(b, s, .045) for s in ss], A([min(1., .35 + at(s)[0] / 4.9 * .65) for s in ss]) * .062, 7), 'RoofTrim')
            G.put(lathe([(0, -.30), (.035, -.22), (.03, 0)], 8), 'RoofTrim', pt(b, .52, .07))
            G.put(lathe([(0, -.16), (.09, -.12), (.12, 0), (.06, .13), (0, .16)], 10), 'RoofTrim', pt(b, .45, .10))
        # lantern
        G.put(lathe([(1.10, 26.52), (1.12, 26.62), (.98, 26.70), (.90, 26.76), (.86, 26.80), (.86, 27.32), (.90, 27.35), (.95, 27.40), (.95, 27.46), (0, 27.47)], 40), 'Column', (0, 0, 0)); G.put(lathe([(.55, 27.4), (.55, 27.46)], 20), 'RoofTrim', (0, 0, 0))
        for i in range(8):
            t = 360 / 8 * i + 10; p = cs(t); G.put(lathe([(.13, 27.46), (.13, 27.52), (.105, 27.57), (.095, 28.52), (.085, 29.02), (.105, 29.05), (.125, 29.10), (.14, 29.16)], 12), 'Column', p * .74); G.put(lathe([(0, -.17), (.10, -.12), (.15, 0), (.10, .12), (0, .17)], 10), 'Column', p * .84 + [0, 27.06, 0])
        G.put(lathe([(.62, 29.16), (.88, 29.16), (.88, 29.30), (.94, 29.34), (1.02, 29.42), (1.10, 29.52), (1.12, 29.60), (1.12, 29.66), (.84, 29.70)], 36), 'Column', (0, 0, 0)); G.put(lathe([(.86, 29.69), (.84, 29.78), (.78, 29.93), (.66, 30.08), (.50, 30.20), (.34, 30.28), (.22, 30.36), (.20, 30.58)], 36), 'RoofTrim', (0, 0, 0)); G.put(lathe([(.62, 29.16), (0, 29.17)][::-1], 24), 'Stain', (0, 0, 0)); G.tube([(0, 27.4, 0), (0, 29.2, 0)], .03, 'Iron', 6)
        for i in range(8):
            t = 360 / 8 * i; p = cs(t); S = K.spiral(.62, 30.02, .16, .03, -90, -1.3, 20); G.add(*K.tube([A([q[0] * p[0], q[1], q[0] * p[2]]) for q in S], np.linspace(.045, .025, 20), 6), 'RoofTrim'); G.tube([p * .60 + [0, 30.14, 0], p * .50 + [0, 30.42, 0], p * .30 + [0, 30.62, 0]], .04, 'RoofTrim', 6)
        a = np.radians(np.linspace(-90, 90, 16)); G.put(lathe(np.c_[np.maximum(.50 * np.cos(a), .001), 31.0 + .50 * np.sin(a)], 28), 'RoofTrim', (0, 0, 0)); [G.tube([(.505 * math.cos(e) * math.sin(q), 31.0 + .505 * math.sin(e), .505 * math.cos(e) * math.cos(q)) for e in np.radians(np.linspace(-80, 80, 11))], .022, 'RoofTrim', 5) for q in np.arange(14) * TAU / 14]
        G.tube([(-.12, 27.4, -.62), (-.12, 33.95, -.62)], .016, 'Iron', 6); G.tube([(-.12, 30.6, -.62), (0, 30.6, -.28)], .010, 'Iron', 5)
        for sg in (-1, 1): p = cs(-28 + 90 * sg); G.tube([p * .8 + [0, 28.85, 0], p * 1.22 + [0, 28.82, 0], p * 1.25 + [0, 29.2, 0]], .016, 'Iron', 6); G.put(box(.15, .12, .11, .015), 'Iron', p * 1.25 + [0, 29.26, 0])

# ================================================================= the street wing
def wing():
    G = K.Geo('no6_wing', B0, seed=16); F = west(); nb = 10; SP = 2.50; ws = [4.15 + SP * i for i in range(nb)]; cs = [2.90 + SP * i for i in range(nb + 1)]; s0, s1 = 2.32, 2.90 + SP * nb + .58; s2 = s1 + 5.0
    column_body(G, F, US(s1), US(s0), sorted(US(s) for s in ws), sorted(US(s) for s in cs))
    # set-back plain bay beside the rotunda
    a, b = US(s0) - .05, US(-1.0); G.use(F); plinth(G, a, b, -.55); rustic(G, a, b, -.55, [], back=-1.5); ledge(G, a, b, -.55, back=-1.5); awall(G, (a, LED, b, ARB + .1), (), 'Wall', raised=bond(a, b, LED, ARB), low='Joint', n=-1.0, back=-1.6); G.bar(US(-.36), LED, b, ARB + .1, -1.0, -.62, 'Wall', .01); entablature(G, a, b + 1.2, -.52, -1.0, -1.6); attic(G, a, b + 1.0, -.85, [], back=-1.6)
    pipe(G, US(-.22), LED + .1, ARB + 1.2, -1.00, .068, top=(ARB + 1.75, -.2), shoe=False); pipe(G, US(2.16), .1, ARB + 1.2, -0.98, .068, top=(ARB + 1.75, -.2), shoe=True); pipe(G, US(2.1), AT0 + .15, ATT, -0.82, .05, shoe=False)
    # north part, not visible in any photo: same cornices and windows, no columns
    c = [s1 + 2.5 + 2.86 * i for i in range(int((WL - s1 - 2.0) / 2.86))]; c = [x + (WL - s1 - (c[-1] - c[0])) / 2 - (c[0] - s1) for x in c]; us = sorted(US(x) for x in c); u0, u1 = 0., US(s1); ops = [upper_ops(u) for u in us]; fl = [o for p in ops for o in p]; g = [gf_window(G, u, .92) for u in us]
    plinth(G, u0, u1, .60, back=-.5); rustic(G, u0, u1, .60, g, back=-.5); [gf_fill(G, o, .60) for o in g]; ledge(G, u0, u1, .60, back=-.5); awall(G, (u0, LED, u1, ARB + .1), fl, 'Wall', raised=bond(u0, u1, LED, ARB, fl), low='Joint', n=.0, back=-.5)
    for u, (p, q) in zip(us, ops): upper_windows(G, p, q, .01); sill2(G, u, .01); G.sweep(p.head_path, [(0, 0), (0, .03), (.10, .04), (.12, 0)], 'Trim', n=.01); G.balustrade([(u - .8, .45), (u + .8, .45)], LED + .02, RAIL - LED - .02, 'Trim', spacing=.205, pier=.16, pier_every=3, r=.058)
    entablature(G, u0, u1, .22, .0, -.5, ends=('cut', 'return')); attic(G, u0, u1, -.15, us[::1], back=-.6)
    for u in (u1 - .2, (us[7] + us[8]) / 2 if len(us) > 8 else 5., .3): pipe(G, u, .1, ARB + 1.2, 0.02, .055, top=(ARB + 1.75, .75), shoe=True)
    for x0, x1, n in ((US(s0), US(-4.4), -.85), (US(s1), US(s0), .45), (0., US(s1), -.15)): roof(G, x0, x1, n)
    G.use(F); cheek(G, US(s0), .45); cheek(G, US(s1), .45)
    # raised gable wall with a brick stack behind the first dormers, and the big rendered stack further on
    G.use(F); x = US(10.9); gb = [(-1.0, 19.6), (-1.4, 21.0), (-5.2, 22.98), (-7.6, 21.9), (-7.6, 19.4)]; G.add(*K.moved(K.extrude(gb, -.18, .18, 'u'), (x, 0, 0)), 'Blank'); G.tube([(x, z + .03, n) for n, z in gb[1:4]], 0, 'RoofTrim', wh=(.44, .03), up=(1, 0, 0))
    q = lambda s, n: F.world(A([US(s), 0, n]))[:2]; G.chimney(*q(14.5, -4.4), 20.5, 23.2, .95, .6, 'Brick', 0, 87, 'Concrete'); G.chimney(*q(28.8, -5.0), 19.5, 23.8, 1.9, .8, 'Blank', 0, 87, 'Concrete')
    G.use(F); G.add(A([(0, 0, .6), (0, 0, -9), (0, 20.9, -9), (0, RDG, NRG), (0, BR1, -.9), (0, ATT, -.15), (0, AT0, .1)]), [K.tess([(-.6, 0), (9, 0), (9, 20.9), (-NRG, RDG), (.9, BR1), (.15, ATT), (-.1, AT0)])[:, ::-1], K.tess([(-.6, 0), (9, 0), (9, 20.9), (-NRG, RDG), (.9, BR1), (.15, ATT), (-.1, AT0)])], 'Blank')
    G.bar(0, 0, US(4), 20.92, -9.2, -9.0, 'Blank', 0)
    for z, n, s in ((J0 - .22, 1.12, .012), (J0 - .3, 1.13, .02)): G.cable([(x, z, n) for x in np.linspace(US(s1) + .3, US(s0) - .3, 10)], .009, s)
    return G

# ================================================================= hall, tower and the rest of the block
LEAF6 = K.loft(np.stack([np.stack([.5 * math.sin(math.pi * min(1, .3 + .7 * t)) ** .6 * np.linspace(-1, 1, 5), np.full(5, t), .02 + .16 * t ** 2.4 + .03 * (1 - np.linspace(-1, 1, 5) ** 2)], -1) for t in np.linspace(0, 1, 7)]), closed=False, caps=False)
def rear():
    G = K.Geo('no6_rear', B0, seed=26); K.finish('Hall', 'render_smooth', tint=(.705, .675, .600), flake=.004, brick=0, soot=.35, streaks=.9, plinth=0, patches=.6, crack=.2, seed=13, normal=False); K.finish('Tower', 'render_smooth', tint=(.705, .675, .600), flake=.003, brick=0, soot=.35, streaks=.9, plinth=0, patches=.5, crack=.2, seed=14, normal=False); K.finish('Tile', 'brick', tint=(.52, .25, .19), soot=.4, streaks=.2, plinth=0, atlas=1024)
    e = A([math.cos(rad(-6.94)), math.sin(rad(-6.94))]); no = A([-e[1], e[0]]); o0 = A([-23.2, 100.1]); P = lambda s, d: o0 + e * s + no * d - ORG          # s along the mapped south edge, d metres north of it
    def quad(s0, s1, d0, d1): p = [P(s0, d0), P(s1, d0), P(s1, d1), P(s0, d1)]; return [K.Frame(a, b - a, np.hypot(*(b - a)), 'q%d_%.1f_%.1f' % (i, s0, d0)) for i, (a, b) in enumerate(zip(p, p[1:] + p[:1]))], p
    def lid(p, z, mat='FlatRoof'): G.xyz([(*q, z) for q in p], [[[0, 1, 2, 3]]], mat)
    # low flat-roofed filling between the wings, open courtyards left out (plan from the map, height estimated)
    out = [(-29.0, 95.9), (-23.2, 100.1), (7.2, 96.4), (7.5, 98.3), (7.5, 100.2), (11.4, 99.7), (15.1, 127.9), (-19.7, 131.9), (-45.6, 134.9), (-47.4, 181.2), (-59.0, 181.9), (-55.6, 106.4), (-52.6, 102.4), (-28.0, 91.2)]; ho = [[(-26.8, 120), (-27.2, 114.4), (-25, 111.2), (-11.5, 110), (-10.6, 118.3)], [(-37.1, 125.7), (-30.7, 117.3), (-31.3, 125)], [(-32.6, 111.3), (-46.3, 100.4), (-38.2, 98.1), (-28.3, 106)], [(-52.8, 129.5), (-45, 129), (-57.7 + 2.4, 118.1), (-57.9 + 2.6, 125.6), (-54.4, 125.6), (-52.9, 127)]]
    out = [tuple(A(p) - ORG) for p in out]; ho = [[tuple(A(p) - ORG) for p in h] for h in ho]; H = 18.6; pts = out + [q for h in ho for q in h]; t = tessellate_polygon([[Vector((*p, 0)) for p in loop] for loop in [out] + ho]); V = A([(*p, H) for p in pts]); f = A(t).astype(int); ar = np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]])[:, 2]; f[ar < 0] = f[ar < 0][:, ::-1]; G.xyz(V, [f], 'FlatRoof')
    for loop, hole in [(out, 0)] + [(h, 1) for h in ho]:
        q = loop if (K.area2(loop) > 0) != bool(hole) else loop[::-1]
        for i, (a, b) in enumerate(zip(q, q[1:] + q[:1])):
            a, b = A(a), A(b); L = np.hypot(*(b - a)); fr = K.Frame(a, b - a, L, 'yard%d_%d' % (hole, i)); G.use(fr); k = int((L - 1.2) // 3.2) if L > 2.4 and hole else 0; ops = [Op(L * (j + .5) / k, z, 1.3, 2.1, reveal=.18) for j in range(k) for z in (1.6, 6.4, 11.2, 15.2)] if k else []
            awall(G, (0, 0, L, H + .5), ops, 'Blank'); [G.window(o, bars=(1, 2), curtain='none', depth=.6) for o in ops]; G.bar(0, H + .5, L, H + .58, -.18, .04, 'Zinc', 0)
    # hall: eave corners triangulated from four photos, east end agrees with the mapped corner within .3 m
    S0, S1, D0, D1, HE = 17.1, 34.1, 6.0, 28.0, 29.95; fr, p = quad(S0, S1, D0, D1); s, w = fr[0], fr[3]; L = s.L; G.use(s); sl = []
    q_ = L / 17.1
    for x in (.9, 4.1): sl += [Op(x * q_, HE - 2.55, .20, 1.25, reveal=.22), Op(x * q_, HE - 1.15, .20, .42, reveal=.22)]
    for i in range(12): sl += [Op((6.35 + .64 * i) * q_, HE - 2.55, .22, 1.25, reveal=.22), Op((6.35 + .64 * i) * q_, HE - 1.15, .22, .42, reveal=.22)] if i not in (4, 5) else [Op((6.35 + .64 * i) * q_, HE - 1.15, .22, .42, reveal=.22)]
    sl += [Op(15.7 * q_, HE - 1.25, .22, .5, reveal=.22)]; awall(G, (0, 18.4, L, HE), sl, 'Hall'); [G.add(np.c_[K.inset(o.poly, -.01), np.full(4, -.2)], [[[0, 1, 2, 3]]], 'Glass') or G.room(o, False, .6, 'none') for o in sl]
    for x in (.45, 5.3 * q_, L - .35): G.bar(x - .12, 18.4, x + .12, HE - .3, -.01, .04, 'Hall', 0)
    G.use(w); aw = [Op(w.L - 1.5 - 2.9 * i, HE - 3.3, .55, 1.75, 'arch', reveal=.22) for i in range(3)] + [Op(w.L - 1.5 - 2.9 * i, HE - 6.6, .55, 1.75, 'arch', reveal=.22) for i in range(3)]; awall(G, (0, 18.4, w.L, HE), aw, 'Hall'); [G.window(o, leaves=1, bars=(1, 3), curtain='none', depth=.6) for o in aw]; [G.sill(o, .10, .08, .06, 'Hall') for o in aw]
    for f_ in fr[1:3]: G.use(f_); awall(G, (0, 0 if f_ is fr[1] else 18.4, f_.L, HE), [], 'Hall')
    Q = K.Building([ID], [P(S0, D0) + ORG, P(S1, D0) + ORG, P(S1, D1) + ORG, P(S0, D1) + ORG], HE, None); off = A(Q.origin) - ORG
    for f_ in fr: f_.m0 = f_.m1 = 1.0
    prof = A([(0, 0), (.08, .02), (.08, .14), (.16, .20), (.16, .32), (.62, .34), (.86, .36), (.86, .46), (.95, .50), (.95, .60), (-.1, .70)])
    for i, f_ in enumerate(fr): G.use(f_); G.run(0, f_.L, HE - .55, prof, 'Hall', ends=(1., 1.), drip=.8); G.dentils(.1, f_.L - .1, HE - .37, .13, .16, .16, .28, 'Hall', n=.14); G.gutter(-.8, f_.L + .8, HE + .12, .90, .07, 'IronRust')
    lid(p, HE + .14); pat = dict(module=1.25, strokes=[([(0, .08), (0, .86)], .03), ([(0, .08), (1.25, .86)], .018), ([(1.25, .08), (0, .86)], .018), (K.circle(.625, .47, .17, 16), .02), (K.circle(.625, .47, .09, 12), .06)], rails=(.08, .86))
    for f_, k in ((fr[0], 6), (fr[3], 7)):
        G.use(f_); xs = np.linspace(.25, f_.L - .25, k + 1); G.put(box(.55, 1.15, .42, .02), 'Trim', [(x, HE + .72, -.35) for x in xs]); G.put(box(.62, .08, .49, .02), 'Trim', [(x, HE + 1.32, -.35) for x in xs])
        for a, b in zip(xs, xs[1:]): G.railing([(a + .28, -.35), (b - .28, -.35)], HE + .16, .9, pat, 'Iron', posts=None)
    G.use(fr[0]); G.downpipe(3.4 * q_, 10, HE - .6, .12, .06, 'IronRust', shoe=False); G.downpipe(14.05 * q_, 10, HE - .6, .12, .06, 'IronRust', shoe=False); G.use(K.WORLD()); c = P(S0 + 2.5, D0 + 2.5); G.put(K.moved(K.extrude([(-.9, 0), (.9, 0), (.9, .35), (-.9, 1.5)], -.8, .8), (0, HE + .1, 0)), 'Dark', (c[0], 0, -c[1]))
    # tower: corners, window line, steps and shoulder from a joint camera solve over six photos
    a0, a1, d0, d1, ZT = 11.3, 18.2, 10.1, 14.95, 36.45; fr, p = quad(a0, a1, d0, d1); wz, NR = ZT - 2.57, (-.18, -.18, -.18, -.40)
    for i, f_ in enumerate(fr):
        G.use(f_); W_ = f_.L; pi, pj = ((1.15, .95), (.8, .8), (.95, 1.15), (.80, .60))[i]; k = 4 if i in (0, 2) else 3; n = NR[i]; st = (W_ - pi - pj) / k; cs_ = [pi + st * (j + .5) for j in range(k)]; foot = wz - 1.55 if i != 3 else ZT - 6.70
        op = [Op(x, wz, .48, 1.04, 'arch', reveal=.18) for x in cs_]; doors = [Op(cs_[3], wz - 1.50, .52, 1.10, reveal=.16)] if i == 0 else [Op(cs_[1], ZT - 6.65, .60, 2.0, reveal=.16)] if i == 3 else []
        awall(G, (0, 18.4, W_, ZT - .28), op + doors, 'Tower', n=n)
        for a, b in ((0, pi), (W_ - pj, W_)): G.bar(a, 18.4, b, ZT, -.9, .0, 'Tower', .012); G.bar(a - .05, ZT, b + .05, ZT + .06, -.95, .06, 'Zinc', .008)
        for o in op:
            with G.at(0, 0, n): G.window(o, leaves=1, bars=(2, 3), curtain='none', depth=.6, frame=.05, leaf=.035, bar=.018); G.sweep(o.head_path, [(0, 0), (0, .03), (.06, .03), (.06, 0)], 'Tower'); G.run(o.u - .36, o.u + .36, wz - .12, K.profile('sill', .12, .09), 'Tower', drip=.4); G.bar(o.u - .36, wz + 1.13, o.u + .36, wz + 1.19, 0, .07, 'Tower', .006); G.bar(o.u - .30, wz - .62, o.u + .30, wz - .24, 0, .025, 'Tower', .006)
        for o in doors:
            with G.at(0, 0, n): G.door(o, 'DoorRed', leaves=1, panels=(.45, .55), frame=.05, n=-.10, step=0)
        for x in [pi + st * j for j in range(1, k)]:                                       # pilasters with leaf capitals
            with G.at(0, 0, n):
                G.bar(x - .165, foot, x + .165, wz + .72, -.02, .10, 'Tower', .008); G.bar(x - .20, wz + 1.08, x + .20, wz + 1.17, 0, .17, 'Tower', .008); G.bar(x - .185, wz + .70, x + .185, wz + .75, 0, .125, 'Tower', .006); G.bar(x - .15, wz + .74, x + .15, wz + 1.09, 0, .09, 'Tower', .006)
                for sg in (-1, 0, 1): G.put(LEAF6, 'Tower', (x + sg * .115, wz + .75, .085), ('n', -sg * 12), (.11, .30, .8))
                for sg in (-1, 1): G.put(lathe([(0, -.03), (.055, -.03), (.055, .03), (0, .03)], 12), 'Tower', (x + sg * .145, wz + 1.01, .12), ('u', 90))
        G.run(pi, W_ - pj, wz + 1.19, [(0, 0), (.05, .01), (.05, .06), (0, .08)], 'Tower', n=n, drip=.3); G.run(pi, W_ - pj, ZT - .46, [(0, 0), (.05, .02), (.10, .08), (.14, .10), (.14, .17), (0, .20)], 'Tower', n=n, drip=.6); G.bar(pi, ZT - .28, W_ - pj, ZT - .24, -.9, n + .16, 'Zinc', 0)
        if i == 0: G.downpipe(W_ - pj - .10, wz - 1.5, ZT - .5, .08 + n, .04, 'IronRust', shoe=False)
    kx, ky = (.95, 1.6, 2.1), (.9, 1.4, 1.85)
    for j, (z0, z1) in enumerate(((ZT - .6, ZT + .64), (ZT + .64, ZT + 1.23), (ZT + 1.23, ZT + 1.99))):      # stepped top
        ff, pp = quad(a0 + kx[j], a1 - kx[j], d0 + ky[j], d1 - ky[j]); lid(pp, z1 + .05, 'Zinc')
        for f_ in ff: G.use(f_); G.wall((0, z0, f_.L, z1), [], 'Tower'); G.bar(-.07, z1, f_.L + .07, z1 + .05, -.3, .07, 'Zinc', 0)
    c = P((a0 + a1) / 2 - .1, (d0 + d1) / 2); ff, pp = quad((a0 + a1) / 2 - .55, (a0 + a1) / 2 + .35, (d0 + d1) / 2 - .4, (d0 + d1) / 2 + .4); lid(pp, ZT + 2.400, 'Zinc')
    for f_ in ff: G.use(f_); G.wall((0, ZT + 2.000, f_.L, ZT + 2.400), [], 'Tower')
    G.use(K.WORLD()); G.put(lathe([(.30, ZT + 2.380), (.30, ZT + 2.500), (.42, ZT + 2.540), (.46, ZT + 2.640), (.46, ZT + 2.720), (.52, ZT + 2.740), (.52, ZT + 2.780), (.46, ZT + 2.820), (.38, ZT + 2.960), (.22, ZT + 3.080), (0, ZT + 3.130)], 28), 'Zinc', (c[0], 0, -c[1])); G.put(lathe([(.425, ZT + 2.545), (.465, ZT + 2.640), (.465, ZT + 2.720)], 28), 'Iron', (c[0], 0, -c[1]))
    # balcony on the street side of the tower, on four deep brackets
    G.use(fr[3]); LL = fr[3].L; b0, b1 = -.9, LL - .1; zb = ZT - 6.80; G.bar(b0, zb, b1, zb + .14, -.4, 1.0, 'Tower', .02); G.bar(b0, zb + .14, b1, zb + 1.10, .82, .98, 'Tower', .01); [G.bar(x, zb + .14, x + .16, zb + 1.10, -.4, .98, 'Tower', .01) for x in (b0, b1 - .16)]; G.bar(b0 - .04, zb + 1.10, b1 + .04, zb + 1.16, .77, 1.03, 'Zinc', 0); G.bar(b0, zb + .30, b1, zb + .38, .97, 1.03, 'Tower', .01)
    for x in np.linspace(b0 + .5, b1 - .5, 4): G.put(box(.22, .16, .10, .02), 'Tower', (x, zb + .62, 1.0))
    for x in np.linspace(b0 + .2, b1 - .2, 4): G.put(K.moved(K.extrude([(0, 0), (.97, 0), (.97, -.14), (.72, -.24), (.42, -.55), (.18, -1.05), (0, -1.9)], -.17, .17, 'u'), (x, zb, 0)), 'Tower')
    fs, ps = quad(a0 - .3, a0 + 3.0, d1 - .01, d1 + 1.7); lid(ps, ZT - 5.4, 'Zinc'); [(G.use(f_), G.wall((0, 18.4, f_.L, ZT - 5.4), [], 'Tower'), G.bar(-.05, ZT - 5.45, f_.L + .05, ZT - 5.37, -.3, .06, 'Zinc', 0)) for f_ in fs]
    # shoulder block on the south side of the tower, dropping to the hall
    fs, ps = quad(11.7, 18.05, 6.9, d0 + .02); SH = 32.5
    for i, f_ in enumerate(fs):
        G.use(f_); G.wall((0, 18.4, f_.L, SH), [], 'Tower'); G.bar(-.05, SH, f_.L + .05, SH + .07, -.4, .06, 'Zinc', 0)
        if i == 0:
            G.bar(0, 18.4, .8, SH, 0, .14, 'Tower', .01); G.bar(-.03, SH, .84, SH + .07, -.2, .20, 'Zinc', 0); G.bar(f_.L - 1.0, SH - .1, f_.L, SH + .30, -1.2, .03, 'Tower', .01); G.bar(f_.L - 1.04, SH + .30, f_.L + .04, SH + .36, -1.24, .08, 'Zinc', 0); [G.bar(x, 22, x + .02, SH - .1, -.01, .006, 'Stain', 0) for x in (2.2, 3.6)]
            G.tube([(3.3, SH - 1.0, .02), (3.3, SH - 1.0, .55), (3.45, SH - 1.7, .55)], .03, 'Iron', 6)
    lid(ps, SH); fs, ps = quad(10.92, 11.7, 7.25, d0 + .4); lid(ps, 32.25, 'Zinc')
    for i, f_ in enumerate(fs): G.use(f_); sl = [Op(x, 30.7, .16, .62, reveal=.2) for x in (f_.L - .55, f_.L - 1.15, f_.L - 1.75)] if i == 3 else []; G.wall((0, 18.4, f_.L, 32.25), sl, 'Tower'); [G.room(o, False, .4, 'none') for o in sl]; G.bar(-.04, 32.25, f_.L + .04, 32.32, -.3, .05, 'Zinc', 0)
    # plain blocks south of the hall, behind the glass box: blank rendered walls, one bay of windows between them
    for s0, s1, da, h, m_ in ((1.0, 19.1, .3, 24.4, 'Hall'), (19.08, 21.22, 1.1, 25.4, 'Hall'), (21.2, 31.0, 0., 26.6, 'Hall')):
        fs, ps = quad(s0, s1, da, D0 + .02); lid(ps, h)
        for i, f_ in enumerate(fs): G.use(f_); o_ = [Op(f_.L / 2, z, 1.0, 2.4, reveal=.2) for z in (10.2, 14.4, 18.6, 22.2)] if s1 - s0 < 2 and i == 0 else []; awall(G, (0, 0, f_.L, h + .12), o_, m_); [G.window(o, bars=(1, 3), curtain='none', depth=.6) for o in o_]; G.bar(-.04, h + .12, f_.L + .04, h + .18, -.28, .05, 'Zinc', 0)
    # stair wing between palace and hall, west of the hall
    fs, ps = quad(1.0, 10.8, 5.98, 20.0); [(G.use(f_), awall(G, (0, H, f_.L, 22.0), [], 'Blank'), G.bar(-.04, 22.0, f_.L + .04, 22.08, -.3, .05, 'Zinc', 0)) for f_ in fs]; lid(ps, 22.0)
    return G

# ================================================================= the new glass block that bridges over the back of no. 7
def glass():
    K.finish('PanelWhite', 'render_smooth', tint=(.80, .815, .82), soot=.10, streaks=.35, plinth=.6, damp=.15, crack=0, atlas=4096, seed=21, normal=False); m = K.material; m('Glass_Rose', color=(.58, .485, .47), rough=.05, alpha=.55, two=True); m('Glass_Teal', color=(.25, .29, .30), rough=.04, alpha=.50, two=True); m('PanelGrey', color=(.56, .555, .575), rough=.35); m('Glass_Rail', color=(.45, .55, .53), rough=.08, alpha=.40, two=True); m('Mullion', color=(.055, .05, .055), rough=.45, metal=.3); m('PanelJoint', color=(.40, .41, .42), rough=.8); m('Truss', color=(.86, .85, .82), rough=.6); m('Slab', 'concrete', (.70, .69, .66)); m('Soffit', color=(.07, .065, .065), rough=.8); m('GreyFrame', color=(.36, .38, .39), rough=.4, metal=.4); m('DarkPanel', color=(.12, .11, .115), rough=.6)
    G = K.Geo('no6_glass', B0, seed=36); d = A([math.cos(rad(-1.5)), math.sin(rad(-1.5))]); o = A([-32.0, 83.0]) - ORG; F = K.Frame(o, d, 36., 'glass'); G.use(F); X0, MU, NB, SK = 2.88, 1.09, 30, 4.2; X1 = X0 + MU * NB; Zb, Z = 16.07, (16.07, 19.20, 22.42, 25.93, 26.81); BK = -9.6; LB = -12.0      # LB: lower back wall, kept behind the plot of the villa at no. 7
    # white portal: leg beside the palace, beam under the box
    G.bar(-.22, 0, .38, 15.55, -1.55, 0, 'PanelWhite', .01); G.bar(-.22, 15.54, X1, Zb, -1.55, 0, 'PanelWhite', .012); [G.bar(-.225, z, .385, z + .012, -1.56, .004, 'PanelJoint', 0) for z in np.arange(1.2, 15.5, 1.2)]; [G.bar(x, 15.535, x + .012, Zb + .003, -1.55, .004, 'PanelJoint', 0) for x in np.arange(1.0, X1, 1.09 * 1.2)]
    G.F.drip(-.2, X1, Zb, .5, .5); G.sheet(.38, X1, 15.54, 0, 'PanelWhite') if False else None
    # recessed teal bay behind the leg, then a dark strip
    n = -1.55; g0, g1 = .38, 3.55; zs = [.15, 2.6, 4.3, 5.4, 8.3, 9.6, 11.6, 12.5, 13.8, 15.54]
    for z in zs: G.bar(g0, z - .035, g1, z + .035, n - .10, n + .02, 'Mullion', 0)
    for x in (g0, g0 + 2.05, g1): G.bar(x - .035, .1, x + .035, 15.54, n - .10, n + .02, 'Mullion', 0)
    for a, b in zip(zs, zs[1:]):
        for x0, x1, k in ((g0, g0 + 2.05, 0), (g0 + 2.05, g1, 1)):
            G._pane(rect(x0 + .03, a + .03, x1 - .03, b - .03), n - .04, 'Glass_Teal')
            if k and b - a > 1.0 and a > 4: G.sweep(rect(x0 + .05, a + .05, x1 - .05, b - .05), [(-.09, n - .03), (-.09, n + .03), (0, n + .03), (0, n - .03)], 'Mullion', closed=True)
    for z in (4.6, 8.6, 12.7): G.bar(g0 - .6, z, g1, z + .3, n - 4.5, n - .2, 'Slab', 0); G.bar(1.0, z - .06, 1.9, z - .02, n - 1.4, n - 1.25, 'Lamp', 0); G.bar(2.3, z - .06, 3.2, z - .02, n - 2.6, n - 2.45, 'Lamp', 0)
    G.add(A([(g0 - .6, 0, n - 4.5), (g1 + .02, 0, n - 4.5), (g1 + .02, 15.54, n - 4.5), (g0 - .6, 15.54, n - 4.5)]), [[[0, 1, 2, 3]]], 'Room'); G.bar(g1 + .02, 0, g1 + 1.25, 15.54, n - 1.3, n + .02, 'DarkPanel', 0); G.bar(g1 + .02, 0, g1 + .08, 15.54, n - 4.5, n - 1.3, 'DarkPanel', 0)      # the wide part stops in front of the villa's west corner
    # glass balustrade on the beam and set-back roof strip towards the palace
    for x0, x1 in ((-.15, 1.35), (1.37, 2.80)): G.bar(x0, Zb + .02, x1, 17.02, -.10, -.05, 'PanelGrey', .004)
    G.bar(-.18, 17.0, 2.84, 17.03, -.075, -.045, 'GreyFrame', 0); G.bar(-.18, Zb, 2.84, Zb + .06, -.09, -.02, 'GreyFrame', 0); G.sheet(-.2, X0, Zb + .01, 0, 'Slab', True); G.bar(-.2, Zb - .1, X0 + SK, Zb, BK, -1.5, 'Slab', 0)
    # soffit of the overhang, columns, wall below at the back
    q = lambda x0, x1, z, n0, n1, mat, up: G.add(A([(x0, z, n0), (x1, z, n0), (x1, z, n1), (x0, z, n1)]), [[[0, 1, 2, 3]] if not up else [[3, 2, 1, 0]]], mat)
    q(g1 + 1.2, X1, 15.56, LB, -1.5, 'Soffit', False); q(g1 + 1.2, X1, 15.56, LB, -1.5, 'Soffit', True); [G.bar(g1 + 1.2, 15.22, X1, 15.55, n_ - .15, n_ + .15, 'Soffit', 0) for n_ in (-4.0, -7.5)]
    for x in (23.6, 29.2, 34.8): G.put(lathe([(.32, 0), (.32, 15.3)], 20), 'PanelWhite', [(x, 0, -4.5), (x, 0, -8.6)])
    bx = np.arange(9.0, X1 + .1, 2.2)
    for z in (.1, 3.6, 7.1, 10.6, 14.1): G.bar(9.0, z, bx[-1], z + .12, LB + .24, LB + .38, 'Mullion', 0)
    for x in bx: G.bar(x - .03, .1, x + .03, 14.2, LB + .24, LB + .38, 'Mullion', 0)
    for z0, z1 in zip((.1, 3.6, 7.1, 10.6), (3.6, 7.1, 10.6, 14.1)): [G._pane(rect(a, z0 + .12, b, z1), LB + .30, 'Glass_Teal') for a, b in zip(bx, bx[1:])]
    G.bar(9.0, 0, bx[-1], 15.5, LB, LB + .1, 'Room', 0); G.bar(4.8, 0, 9.0, 15.5, LB, LB + .9, 'PanelWhite', 0)
    # the box: tinted curtain wall on three sides, clear strip on top, floors, inner columns and trusses
    side = K.Frame(F.world(A([X1, 0, 0]))[:2], F.nrm * -1, -BK, 'glass_e'); pb, pf = F.world(A([X0 + SK, 0, BK]))[:2], F.world(A([X0, 0, 0]))[:2]; LW = float(np.hypot(*(pf - pb))); lft = K.Frame(pb, pf - pb, LW, 'glass_w')
    for fr, L, k in ((F, X1 - X0, NB), (side, -BK, 12), (lft, LW, 9)):
        G.use(fr); a = X0 if fr is F else 0.; xs = np.linspace(a, a + L, k + 1)
        for x in xs: G.bar(x - .028, Zb, x + .028, Z[4], -.10, .035, 'Mullion', 0)
        for z in Z[1:4]: G.bar(a, z - .035, a + L, z + .035, -.10, .03, 'Mullion', 0)
        G.bar(a, Zb, a + L, Zb + .06, -.10, .03, 'Mullion', 0); G.bar(a - .03, Z[4] - .02, a + L + .03, Z[4] + .05, -.12, .05, 'GreyFrame', 0); G.bar(a, Z[0], a + .06, Z[4], -.12, .045, 'Mullion', 0); G.bar(a + L - .06, Z[0], a + L, Z[4], -.12, .045, 'Mullion', 0)
        for x0, x1 in zip(xs, xs[1:]):
            for i in range(4): G._pane(rect(x0 + .02, Z[i], x1 - .02, Z[i + 1]), -.03, 'Glass_Rose' if i < 3 else 'Glass_Rail')
    G.use(F); sx = lambda n_: X0 + SK * n_ / BK
    def slab(n0, n1, z0, z1, mat, e=.14):
        q = [(sx(n0) + e, n0), (X1 - e, n0), (X1 - e, n1), (sx(n1) + e, n1)]; G.add(A([(a, z0, b) for a, b in q] + [(a, z1, b) for a, b in q]), [[[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]], mat)
    slab(-.2, BK, Zb, Zb + .05, 'Slab'); slab(-.12, BK, 25.80, 25.86, 'Slab'); [slab(-.75, BK + .1, z - .42, z, 'Slab') for z in (19.05, 22.27, 25.80)]; G.bar(X0 + SK + .2, Zb, X1 - .2, 25.4, BK, BK + .15, 'Room', 0)
    xs = np.linspace(X0 + 1.6, X1 - 1.6, 9)
    for x in xs: G.bar(x - .22, Zb, x + .22, 25.4, -2.6, -2.15, 'Truss', .01)
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        z0, z1 = (16.2, 25.3) if i % 2 else (25.3, 16.2); m_ = (a + b) / 2
        for p, r in (((a, 25.3 if i % 2 == 0 else 16.2), (b, 16.2 if i % 2 == 0 else 25.3)),): G.tube([(p[0], p[1], -2.35), (r[0], r[1], -2.35)], 0, 'Truss', wh=(.36, .36))
    for x in np.arange(X0 + 2.4, X1 - 1.4, 2.18):
        for z in (18.60, 21.82, 25.34): G.bar(x, z - .03, x + 1.2, z, -4.2, -4.05, 'Lamp', 0)
    return G

def main():
    want = [a for a in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []) if a in PARTS] or list(PARTS); out = os.environ.get('NO6_OUT', OUT); os.makedirs(out, exist_ok=True)
    for w in want:
        materials((8192, 4096) if w == 'wing' else 4096); G = PARTS[w](); G.export(os.path.join(out, 'no6_%s.glb' % w)); c = {}
        for q in G.C: c[q['mat']] = c.get(q['mat'], 0) + sum(len(f) * (f.shape[1] - 2) for f in q['F'])
        print('tris', w, dict(sorted(c.items(), key=lambda t: -t[1])[:12])); K.check(os.path.join(out, 'no6_%s.glb' % w))
roof_textures()
PARTS = dict(palace=palace, wing=wing, rear=rear, glass=glass)
if __name__ == '__main__': main()
