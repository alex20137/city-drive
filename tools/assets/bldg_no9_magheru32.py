"""Piata Romana 9 (OSM way 317347463, 1955-1959) and Bulevardul Magheru 32-36 (way 317347462, 1961).
Run:   Blender -b -P tools/assets/bldg_no9_magheru32.py -- square|boulevard|long|rear|all [json]
Four GLBs: square (curved front, Dacia front, billboard), boulevard (the 63 m Magheru front and its south return), long (link with passage
and the long block), rear (courtyard walls and roofs). Units are metres. The first two sit at the origin of no. 9, the other two at the origin of 32-36.
Photos were only measured, no photo pixels are used. Facade frames: u along the wall (left to right from the street), z up, n outwards."""
import sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bldg_kit as K
from bldg_kit import Op, Frame, A, rect, circle, box, tube, lathe, merge, moved, extrude
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); OUT = os.path.join(ROOT, 'import', 'buildings')
ORG9, ORG32 = A([-.005, -12.145]), A([17.66, -90.02])
# ------------------------------------------------------------------ levels, measured on the rectified Magheru photo (no. 9)
FP = 2.74; SILL = {f: 10.2 + FP * (f - 3) for f in range(3, 8)}; WH = 1.60; WW = 1.36        # window sills of floors 3 to 7, window height and width
GRV = [12.15, 14.89, 17.62, 20.35, 23.0]; BELT, C1B, C1T, BAND0, FRZ, CORN = 9.40, 7.05, 7.42, 6.35, 23.55, 23.95
S2, H2, S1, H1 = 7.50, 1.48, 4.76, 1.40; AT8, AT9, LEDGE, ARCH, ROOF = 24.45, 26.80, 26.20, 28.90, 30.05; NA = -1.1; SOF = 3.0
# ------------------------------------------------------------------ plan (project metres)
PA, PB, PS, PR = A([-25.86, -7.26]), A([-8.88, 17.20]), A([-4.11, -66.83]), A([9.0, -61.87])
unit = lambda v: A(v) / np.hypot(*v)
CH = unit(PA - PB); CN = A([CH[1], -CH[0]]); LC = float(np.hypot(*(PA - PB))); TH = math.radians(27.); WP, STEP, SAG = 3.8, .45, 1.97
loc = lambda x, y: PB + CH * x + CN * y
P1, P2 = loc(WP * math.cos(TH), -WP * math.sin(TH)), loc(LC - WP * math.cos(TH), -WP * math.sin(TH))
_x = WP * math.cos(TH) - STEP * math.sin(TH); _y = -WP * math.sin(TH) - STEP * math.cos(TH); Q1 = loc(_x, _y); _h = LC / 2 - _x; RAD = (_h ** 2 + SAG ** 2) / (2 * SAG); HA = math.asin(_h / RAD); LARC = 2 * RAD * HA
LDAC = 24.4; PE = PB + LDAC * A([math.cos(math.radians(2.6)), math.sin(math.radians(2.6))])
LD = unit(A([35.48, -139.24]) - PR); LEND = A([35.48, -139.24]); LN = A([LD[1], -LD[0]]); LL = 8.0
def frame(a, b, name, org): a, b = A(a), A(b); return Frame(a - org, b - a, np.hypot(*(b - a)), name)
class Site:
    """All facade frames for one GLB origin, with mitre angles at the corners."""
    def __init__(s, org):
        s.org = org; f = lambda a, b, n: frame(a, b, n, org)
        s.dac = f(PE, PB, 'dacia'); s.pb = f(PB, P1, 'pierB'); s.pa = f(P2, PA, 'pierA'); s.mag = f(PA, PS, 'magheru'); s.ret = f(PS, PR + LN * -.6 + unit(PR - PS) * .02, 'return')
        s.arc = Frame(Q1 - org, CH * math.cos(HA) - CN * math.sin(HA), LARC, 'arc', R=-RAD); s.link = f(PR, PR + LD * LL, 'link'); s.long = f(PR + LD * LL, LEND, 'long'); s.end = f(LEND, (47.38, -134.89), 'end')
        s.wh = f((24.95, 20.42), (PE[0], 20.42), 'white'); s.whs = f((PE[0], 20.42), PE + A([0, .02]), 'whiteside')
        for a, b in ((s.dac, s.pb), (s.pa, s.mag), (s.mag, s.ret), (s.long, s.end), (s.wh, s.whs)): a.m1 = b.m0 = K._bend(a.d, b.d)
def meet(f, n, g, m):
    """u on f and u on g where the plane f at n crosses the plane g at m."""
    a, b = f.o + f.nrm * n, g.o + g.nrm * m; t = np.linalg.solve(np.c_[f.d, -g.d], b - a); return float(t[0]), float(t[1])
class B0:
    def __init__(s, ids, org): s.ids, s.origin = ids, org
# ------------------------------------------------------------------ materials
def materials():
    m = K.material; K.default_materials()
    m('Brown', 'wood_paint', (.33, .20, .13)); m('OldWhite', 'wood_paint', (.72, .69, .62)); m('DarkFrame', color=(.12, .10, .09), rough=.4); m('Slat', color=(.80, .77, .70), rough=.5); m('SlatWhite', color=(.86, .85, .82), rough=.45); m('SlatBrown', color=(.27, .18, .14), rough=.55); m('SlatDark', color=(.17, .13, .11), rough=.55)
    m('RailWhite', color=(.80, .79, .75), rough=.5); m('RailGreen', color=(.17, .30, .23), rough=.5); m('RailGrey', color=(.42, .43, .39), rough=.55); m('RailBrown', color=(.27, .20, .14), rough=.6); m('RailDark', color=(.09, .10, .09), rough=.5)
    m('SheetWhite', color=(.80, .79, .74), rough=.55); m('SheetGreen', color=(.10, .36, .24), rough=.6); m('SheetBrown', color=(.33, .25, .17), rough=.7); m('Board', color=(.50, .38, .24), rough=.85); m('Tarp', color=(.62, .61, .58), rough=.8, two=True); m('Reed', color=(.52, .38, .24), rough=.9); m('Poly', color=(.62, .68, .66), rough=.3, alpha=.72, two=True)
    m('SignRed', 'render_smooth', (.61, .115, .09), nk=.12, rough=.42); m('SignRed2', 'render_smooth', (.58, .11, .085), nk=.12, rough=.42); m('SignWhite', color=(.86, .85, .83), rough=.45); m('SignDark', color=(.075, .085, .10), rough=.35); m('BannerDark', 'render_smooth', (.17, .16, .20), nk=.2, rough=.6); m('SignGreen', color=(.14, .40, .22), rough=.45); m('SignTeal', color=(.08, .33, .36), rough=.4); m('SignOrange', color=(.63, .27, .14), rough=.5); m('SignYellow', color=(.70, .57, .24), rough=.5); m('Film', color=(.20, .30, .23), rough=.35)
    m('PolyGreen', color=(.33, .37, .28), rough=.5, alpha=.86, two=True); m('Duct', color=(.46, .455, .43), rough=.6); m('InkBlack', color=(.045, .045, .055), rough=.5); m('InkBlue', color=(.06, .12, .28), rough=.5); m('InkRed', color=(.34, .08, .08), rough=.5); m('InkTeal', color=(.08, .27, .29), rough=.5); m('InkSilver', color=(.55, .55, .54), rough=.4); m('Joint', color=(.33, .30, .25), rough=.9); m('PaintBlue', 'render_smooth', (.63, .66, .67)); m('PaintOchre', 'render_smooth', (.66, .57, .42)); m('PassPaint', 'render_smooth', (.60, .54, .34)); m('Paving', 'concrete', (.45, .44, .42)); m('Bitumen', 'render_coarse', (.27, .27, .26)); m('Goods', color=(.52, .42, .30), rough=.8); m('GoodsRed', color=(.50, .16, .15), rough=.8); m('GoodsBlue', color=(.20, .28, .42), rough=.8); m('ShopWhite', color=(.80, .79, .75), rough=.7); m('ShopWood', color=(.44, .33, .21), rough=.8); m('GraniteGrey', 'plinth', (.42, .42, .42)); m('RailGlass', color=(.60, .68, .66), rough=.05, alpha=.22, two=True)
def finishes(atlas=(8192, 4096), trav=(8192, 1024), conc=(8192, 2048), wall=(.77, .685, .55)):
    K.finish('Wall', 'render_smooth', wall, flake=.004, brick=.0, under=(.62, .56, .47), soot=.30, streaks=.8, plinth=0, patches=.5, crack=.22, dirt=(.24, .21, .17), atlas=atlas, normal=False, seed=3, macro=1.5)
    K.finish('Trav', 'limestone', (.74, .69, .59), soot=.48, streaks=1.0, plinth=1.1, damp=.5, patches=.8, dirt=(.24, .215, .18), atlas=trav, normal=False, seed=5, macro=1.4)
    K.finish('Conc', 'render_coarse', (.70, .635, .52), flake=.02, brick=0, under=(.54, .49, .42), soot=.48, streaks=1.1, plinth=0, crack=.4, dirt=(.20, .18, .155), atlas=conc, normal=False, seed=9, macro=1.5)
# ------------------------------------------------------------------ small parts
def meander(h, m=.235, b=.017):
    a, c = m * .25, m * .75; t, l = h - .02, .09; r = .045
    q = [(a, l + r), (a, t - r), (a + r * .6, t), (c - r * .6, t), (c, t - r), (c, l + r), (c + r * .6, l), (m + a - r * .6, l), (m + a, l + r)]
    return dict(module=m, strokes=[(q, b)], rails=(l - .03, h))
def loops(h=.20, m=.125, b=.0095): a, c = m * .2, m * .8; return dict(module=m, strokes=[([(a, .0), (a, h * .72), (a + .02, h * .93), (c - .02, h * .93), (c, h * .72), (c, .0)], b)], rails=(.01, h))
def rail(G, path, z, h, mat='RailWhite'): G.railing(path, z, h, meander(h), mat, rail=(.035, .022), depth=.012, posts=0)
def lowrail(G, u, z, w, n=0., mat='RailDark', h=.21): G.railing([(u - w / 2, n), (u + w / 2, n)], z, h, loops(h), mat, rail=(.012, .012), depth=.007, posts=0)
_AC = None
def ac(G, u, z, n=0., w=.80, h=.56, d=.28, hose=None, mat='ACWhite'):
    """Outdoor unit; hose = (du, dz) where the insulated pipe enters the wall."""
    global _AC
    if _AC is None:
        r = .215; _AC = (lathe([(r, .002), (0, .002)], 20), merge(*[tube(np.c_[circle(0, 0, r * q, 18), np.zeros(18)], .0045, 3, closed=True) for q in (.22, .42, .62, .82, 1.)], *[moved(box(2 * r, .008, .006), (0, 0, 0), ('n', a)) for a in (20, 80, 140)]))
    w *= G.rng.uniform(.93, 1.06); c = n + .11 + d / 2; f = n + .11 + d; x = u - w * .15; G.put(box(w, h, d, .018), mat, (u, z + h / 2, c)); G.put(_AC[0], 'Dark', (x, z + h / 2, f), ('u', 90)); G.put(_AC[1], mat, (x, z + h / 2, f + .008))
    G.put(box(.012, h * .8, .006), 'Zinc', (u + w * .28, z + h / 2, f)); G.put(box(.04, .035, d + .18), 'Zinc', [(u - w * .32, z - .02, n + (d + .18) / 2), (u + w * .32, z - .02, n + (d + .18) / 2)]); G.put(box(.03, .24, .03), 'Zinc', [(u - w * .32, z - .13, n + .015), (u + w * .32, z - .13, n + .015)])
    if hose is None: hose = (G.rng.choice([-1, 1]) * G.rng.uniform(.62, .85), G.rng.uniform(.5, 1.0))
    du, dz = hose; sg = 1 if du > 0 else -1; a = A([u + sg * w / 2, z + h * .3, c]); G.tube([a, a + [sg * .05, -.03, -.08], (u + du, z + h * .25 + dz * .25, n + .05), (u + du * 1.02, z + dz * .75, n + .045), (u + du * .98, z + h * .2 + dz, n + .0)], .021, G.rng.choice(['ACWhite', 'Zinc', 'Cable']), k=6)
    if G.F.name != 'world': G.F.drip(u - .1, u + .25, z - .1, 1.1, .75)
def dish(G, u, z, n=.45, r=.42, turn=25, mat='SignWhite'):
    t = np.linspace(0, 1, 6); p = [(r * x, .10 * x * x) for x in t] + [(r * x, .10 * x * x - .012) for x in t[::-1]]
    with G.at(u, z, n, ('z', turn)), G.at(0, 0, 0, ('u', 72)): G.put(lathe(p, 22), mat); G.tube([(0, .05, r * .8), (0, .42, 0)], .010, 'Zinc', 5); G.put(box(.05, .09, .05), 'Zinc', (0, .42, 0))
    G.tube([(u, z, n), (u, z - .25, n * .5), (u, z - .28, 0)], .02, 'Zinc', 6)
def wedge(G, u0, u1, z, n0, n1, th0=.27, th1=.13, mat='Conc'):
    """Balcony slab, top at z, thicker at the wall, with a small drip edge."""
    G.add(*extrude([(n0, z), (n0, z - th0), (0 if n0 < 0 else n0, z - th0), (n1 - .05, z - th1), (n1 - .05, z - th1 - .02), (n1, z - th1 - .02), (n1, z)], u0, u1, 'u'), mat); G.F.drip(u0 + .05, u1 - .05, z - .02, .5, .9); G.F.drip(u0 - .1, u0 + .12, z - th0, 1.6, .95); G.F.drip(u1 - .12, u1 + .1, z - th0, 1.6, .95)
def balusters(G, u0, u1, z, d, h=.86, mat='Conc'):
    """Concrete balustrade of no. 9: square tapered bars under a flat handrail."""
    q = .075; P = [(u0 + q, .0), (u0 + q, d - q), (u1 - q, d - q), (u1 - q, .0)]
    for (a, b) in zip(P[:-1], P[1:]):
        a, b = A(a), A(b); L = np.hypot(*(b - a)); k = max(1, round((L - .16) / .148)); t = (np.arange(k) + .5) / k; along = abs(b[0] - a[0]) > .5; m = (a + b) / 2
        sz = lambda x, y: box(L + .15, y, x, .006) if along else box(x, y, L, .006)
        G.put(sz(.17, .085), mat, (m[0], z + h - .042, m[1])); G.put(sz(.13, .06), mat, (m[0], z + .03, m[1])); b_ = K.loft([[(-.034, 0, -.03), (.034, 0, -.03), (.034, 0, .03), (-.034, 0, .03)], [(-.026, .42, -.024), (.026, .42, -.024), (.026, .42, .024), (-.026, .42, .024)], [(-.034, h - .08, -.03), (.034, h - .08, -.03), (.034, h - .08, .03), (-.034, h - .08, .03)]])
        G.put(K._out(*b_), mat, [(*(lambda p: (p[0], z + .055, p[1]))(a + (b - a) * (.08 + (L - .16) * x) / L),) for x in t])
    G.put(box(.16, h, .16, .008), mat, [(u0 + .08, z + h / 2, d - .08), (u1 - .08, z + h / 2, d - .08)])
def parapet(G, u0, u1, z, d, h=.74, mat='Conc', rmat='RailDark'):
    """Solid concrete parapet of 32-36 with a low iron rail on top."""
    for a, b, n0, n1 in ((u0, u1, d - .09, d), (u0, u0 + .08, 0, d - .09), (u1 - .08, u1, 0, d - .09)): G.bar(a, z - .02, b, z + h, n0, n1, mat, .006)
    G.bar(u0 - .02, z + h - .06, u1 + .02, z + h, d - .11, d + .025, mat, .006); G.railing([(u0 + .04, 0), (u0 + .04, d - .05), (u1 - .04, d - .05), (u1 - .04, 0)], z + h, .22, loops(.22, .15), rmat, rail=(.016, .012), depth=.008, posts=0); G.F.drip(u0, u1, z + h - .05, .8, 1.); 
def sheetrail(G, path, z, h, mat): 
    for a, b in zip(path[:-1], path[1:]):
        a, b = A(a), A(b); L = np.hypot(*(b - a)); k = max(2, int(L / .11)); d = (b - a) / L; o = A([-d[1], d[0]])
        for i in range(k): p, q = a + (b - a) * i / k, a + (b - a) * (i + 1) / k; w = .006 * (i % 2); V = [(*(lambda x: (x[0], zz, x[1]))(s + o * w),) for s, zz in ((p, z + .05), (q, z + .05), (q, z + h - .03), (p, z + h - .03))]; G.add(V + [(v[0] + o[0] * .012, v[1], v[2] + o[1] * .012) for v in V], [[[0, 1, 2, 3], [7, 6, 5, 4]]], mat)
def glazed(G, u0, u1, z0, z1, d, mat='PVC', panes=4, low=None, side=2, roof='SheetWhite', transom=None, n0=0.):
    """Balcony closed in with frames: glazed front and sides between z0 and z1, low = height of a solid lower part."""
    b = .055; zl = z0 + (low or 0)
    def face(L, k):
        us = np.linspace(0, L, k + 1); G.bar(0, z0, L, z0 + b, -b, 0, mat); G.bar(0, z1 - b, L, z1, -b, 0, mat)
        for i, x in enumerate(us): x = min(max(x, b / 2), L - b / 2); G.bar(x - b / 2, z0, x + b / 2, z1, -b, 0, mat)
        if low: G.bar(0, zl - b / 2, L, zl + b / 2, -b, .004, mat); G.bar(b, z0 + b, L - b, zl, -b * .6, -.012, mat)
        zt = zl + (z1 - zl) * transom if transom else None
        if zt: G.bar(0, zt - b / 2, L, zt + b / 2, -b, .002, mat)
        for a_, c_ in zip(us[:-1], us[1:]):
            for p, q in ([(zl + b / 2, zt - b / 2), (zt + b / 2, z1 - b)] if zt else [(zl + (b / 2 if low else b), z1 - b)]): G._pane(rect(a_ + b / 2, p, c_ - b / 2, q), -b * .5, 'Glass_Dirty' if G.rng.random() < .25 else 'Glass')
            if G.rng.random() < .55: G.sheet_cloth(a_ + b / 2, c_ - b / 2, zl + .06, z1 - b, -b - .06)
    with G.at(u0, 0, d): face(u1 - u0, panes)
    with G.at(u0, 0, n0, ('z', -90)): face(d - n0, side)
    with G.at(u1, 0, d, ('z', 90)): face(d - n0, side)
    if roof: G.bar(u0 - .05, z1, u1 + .05, z1 + .05, n0, d + .06, roof, .004)
def cloth(G, u0, u1, z0, z1, n, mat='Curtain', amp=.02, pitch=.13):
    k = max(4, int((u1 - u0) / pitch * 3)); u = np.linspace(u0, u1, k + 1); N = n + amp * np.sin(u * K.TAU / pitch + G.rng.random() * 6); R = np.stack([np.stack([u, np.full(k + 1, z), N], -1) for z in (z0, z1)]); V, F = K.loft(R, closed=False, caps=False); G.add(V, F, mat)
K.Geo.sheet_cloth = cloth
CURT = ['sides', 'sheer', 'sheer', 'half', 'blind', 'sides', 'sheer', 'none']
def surround(G, op, w=.075, d=.030, mat='Wall'): G.sweep(op.poly, [(0, -.002), (0, d), (w, d), (w + .012, 0)], mat, closed=True)
def window(G, op, code='p', rl=None, ring=True, sill=True, depth=1.2):
    """code: p white frame, t with top light, o old wood, b brown, d dark, a open leaf; then s / H closed or half roller shutter (white), S / D brown or dark shutter, g green flower box, x no low rail."""
    r = G.rng; c = code[0]; mat = dict(p='PVC', t='PVC', o='OldWhite', b='Brown', d='DarkFrame', a='PVC', e='OldWhite')[c]; kw = dict(leaves=2, bars=(1, 1), frame=.055, leaf=.055, dirty=.12 if c in 'pta' else .4, curtain=str(r.choice(CURT)), lit=bool(r.random() < .10), depth=depth)
    if c == 't': kw.update(transom=op.h * .70, top=(2, 1))
    if c in 'ae': kw['open'] = [float(r.uniform(20, 60)), 0] if r.random() < .5 else [0, float(r.uniform(20, 60))]
    if op.w > 1.8: kw['leaves'] = 3
    G.window(op, mat, **kw); u0, u1 = op.u - op.w / 2, op.u + op.w / 2; sh = [x for x in code[1:] if x in 'sHSDh']
    if sh: x = sh[0]; m = dict(s='Slat', H='SlatWhite', h='SlatWhite', S='SlatBrown', D='SlatDark')[x]; G.roller_shutter(u0 + .01, u1 - .01, op.z + .02, op.z + op.h - .005, -op.reveal + .115, dict(s=.97, S=.96, D=1., H=.45, h=.28)[x], m, .062, .17, .06)
    if ring: surround(G, op)
    if sill: G.bar(u0 - .05, op.z - .045, u1 + .05, op.z, -op.reveal + .06, .055, 'Conc' if K.MATS.get('Conc') else 'Wall', .006); G.F.drip(u0 - .05, u1 + .05, op.z - .04, 1.0, .75)
    if 'g' in code: G.bar(u0 + .02, op.z + .03, u1 - .02, op.z + .22, .02, .20, 'SheetGreen'); G.put(lathe([(0, 0), (.07, .03), (.05, .10), (0, .12)], 6), 'RailGreen', [(x, op.z + .20, .11) for x in np.arange(u0 + .1, u1 - .05, .11)])
    elif 'x' not in code and r.random() < .85: lowrail(G, op.u, op.z + .01, op.w - .02, .0, rl or str(r.choice(['RailDark', 'RailGrey', 'RailWhite', 'RailDark'])))
def frenchwin(G, op, code='p', leaves=2, panel=.0):
    r = G.rng; mat = dict(p='PVC', o='OldWhite', b='Brown', d='DarkFrame', a='PVC')[code[0]]; G.window(op, mat, leaves=leaves, bars=(1, 1), frame=.055, leaf=.06, panel=panel, dirty=.15, curtain=str(r.choice(['sheer', 'sides', 'sheer', 'sheer', 'half'])), lit=bool(r.random() < .10), depth=1.4, open=[float(r.uniform(25, 70)) if code[0] == 'a' else 0] + [0] * (leaves - 1)); surround(G, op, .06, .02)
    if 's' in code: G.roller_shutter(op.u - op.w / 2 + .01, op.u + op.w / 2 - .01, op.z + .02, op.z + op.h, -op.reveal + .11, .97, 'Slat', .062, .20, .08)
    if 'S' in code: G.roller_shutter(op.u - op.w / 2 + .01, op.u + op.w / 2 - .01, op.z + .02, op.z + op.h, -op.reveal + .11, .5, 'SlatBrown', .062, .20, .08)
def hjoint(u0, u1, z): return [(rect(u0, z - .062, u1, z - .036), -.02), (rect(u0, z + .036, u1, z + .062), -.02)]
def vjoint(u, z0, z1): return [(rect(u - .062, z0, u - .036, z1), -.02), (rect(u + .036, z0, u + .062, z1), -.02)]
CORNICE = A([(0, 0), (.05, .0), (.06, .05), (.40, .10), (.44, .12), (.44, .10), (.46, .10), (.52, .16), (.52, .34), (.55, .36), (.55, .40), (0, .42)])
STRING = A([(0, 0), (.10, .02), (.14, .08), (.14, .12), (.26, .16), (.32, .20), (.32, .30), (.28, .34), (0, .38)])
ATOP = A([(0, 0), (.03, 0), (.05, .06), (.05, .30), (.16, .34), (.18, .36), (.18, .44), (0, .46)])
def goods(G, u0, u1, z, n):
    """A little life behind shop glass: shelves with boxes."""
    r = G.rng
    for zz in np.arange(z + .5, z + 2.0, .45): G.bar(u0, zz, u1, zz + .03, n - .35, n, 'ShopWood', 0); xs = np.arange(u0 + .06, u1 - .1, .16); [G.bar(x, zz + .03, x + r.uniform(.07, .14), zz + .03 + r.uniform(.12, .32), n - .25, n - .05, str(r.choice(['Goods', 'GoodsRed', 'GoodsBlue', 'SignWhite', 'SignTeal', 'SignYellow'])), 0) for x in xs if r.random() < .8]
def shop(G, u0, u1, kind, z1=SOF, sign=None, n=0.):
    """One shop bay between piers in the plane n: glass, door, shut, film, dark, board."""
    r = G.rng; w = u1 - u0; op = Op((u0 + u1) / 2, .04, w, z1 - .04, reveal=.10); zs = z1 - .5 if sign else z1
    with G.at(0, 0, n):
        if kind in ('glass', 'door', 'film', 'dark'):
            q = Op((u0 + u1) / 2, .04, w, zs - .04, reveal=.10); k = max(2, round(w / 1.15)); G.shopfront(q, k, int(r.integers(k)) if kind != 'film' else None, riser=.42 if kind != 'dark' else 0, transom=2.15 if zs > 2.55 else None, mat=str(r.choice(['ShopFrame', 'PVC', 'Steel', 'ShopFrame'])) if kind != 'dark' else 'ShopFrame', lit=bool(r.random() < .55), depth=2.6, riser_mat='GraniteGrey' if r.random() < .5 else None)
            if kind == 'film': G.bar(u0 + .06, .5, u1 - .06, zs - .1, -.075, -.066, 'Film', 0)
            elif kind != 'dark': goods(G, u0 + .15, u1 - .15, 0, -1.6)
            if kind in ('glass', 'door'):
                for x in np.arange(u0 + .5, u1 - .3, .9):
                    if r.random() < .5: a = r.uniform(.7, 1.5); G.bar(x, a, x + r.uniform(.3, .55), a + r.uniform(.35, .7), -.045, -.040, str(r.choice(['SignWhite', 'SignOrange', 'SignTeal', 'SignRed', 'SignYellow'])), 0)
        if kind == 'shut': G.bar(u0, .0, u1, zs, -.12, -.10, 'Dark'); G.roller_shutter(u0 + .02, u1 - .02, .03, zs, -.09, 1., 'Shutter', .09, .26, .2); G.F.mark('scribble', (u0 + u1) / 2, .5, w * .7, 1.2, (.12, .13, .2), .8, on=None)
        if kind == 'board': [G.bar(q, 0, min(q + 1.246, u1), zs, -.12, -.08, 'Board', .002) for q in np.arange(u0, u1, 1.25)]; G.bar(u0 + w * .55, 0, u1 - .08, 2.1, -.08, -.05, 'Brown')
        if sign: G.sign_band(u0 + .03, u1 - .03, zs, z1 - .02, .10, sign)
def redband(G, u0, u1, z0=2.68, z1=4.66, n=.34, d=.16, mats=('SignRed', 'SignRed2'), lamps=True):
    """Blank advertising band in panels, with a white frame."""
    e = .07; k = max(1, round((u1 - u0) / 3.05)); us = np.linspace(u0 + e, u1 - e, k + 1); G.bar(u0, z0, u1, z0 + e, n, n + d + .02, 'SignWhite', .004); G.bar(u0, z1 - e, u1, z1, n, n + d + .02, 'SignWhite', .004)
    for a in (u0, u1 - e): G.bar(a, z0 + e, a + e, z1 - e, n, n + d + .02, 'SignWhite', .004)
    for i in range(k): G.bar(us[i] + .002, z0 + e, us[i + 1] - .002, z1 - e, n + .02, n + d, mats[int(G.rng.random() < .4)], .002)
    G.bar(u0, z0 + .02, u1, z1 - .02, n - .01, n + .02, 'Zinc', 0)
    for x in np.arange(u0 + .8, u1 - .3, 1.6): G.bar(x - .025, z1 - .30, x + .025, z1 - .25, 0, n, 'Zinc', 0); G.bar(x - .025, z0 + .25, x + .025, z0 + .30, 0, n, 'Zinc', 0)
def board(G, u, z, w, h, n=.45, mat='SignRed', edge='SignWhite', d=.10, e=.07):
    G.bar(u - w / 2, z, u + w / 2, z + h, n, n + d, edge, .006); G.bar(u - w / 2 + e, z + e, u + w / 2 - e, z + h - e, n + d - .005, n + d + .008, mat, 0)
    for x in (u - w * .35, u + w * .35):
        for y in (z + .2, z + h - .2): G.bar(x - .025, y - .025, x + .025, y + .025, 0, n, 'Zinc', 0)
# ------------------------------------------------------------------ ground and first floors of no. 9: piers, shops, red band, first-floor windows, travertine belt, second floor
def tag(G, u, z, w, h, n=.003, mat=None, b=.022):
    """Abstract sprayed scrawl: one or two looping ribbons that spell nothing."""
    r = G.rng; mat = mat or str(r.choice(['InkBlack', 'InkBlack', 'InkBlue', 'InkRed', 'InkTeal']))
    for q in range(int(r.integers(1, 3))):
        m = int(r.integers(4, 8)); t = np.linspace(0, 1, 16 * m); up = h > w; a, c = (h, w) if up else (w, h); ph = r.random(4) * 6.3; j = np.interp(t, np.linspace(0, 1, m + 1), r.uniform(.45, 1., m + 1))
        x = a * (t - .5) + a / m * .55 * np.sin(K.TAU * m * t + ph[0]); y = c * .5 * j * np.sin(K.TAU * m * t * .5 + ph[1]) + c * .12 * np.sin(K.TAU * m * t * 1.5 + ph[2]); P = np.c_[-y, x] if up else np.c_[x, y]; P[:, 0] = np.clip(P[:, 0], -w / 2, w / 2); P[:, 1] = np.clip(P[:, 1], -h / 2, h / 2); P += [u, z + h / 2]
        d = np.gradient(P, axis=0); d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]; o = np.c_[-d[:, 1], d[:, 0]] * (b / 2 * np.interp(t, [0, .1, .85, 1], [.5, 1, 1, .3]))[:, None]; k = len(P); V = np.r_[np.c_[P + o, np.full(k, n)], np.c_[P - o, np.full(k, n)]]; i = np.arange(k - 1); G.add(V, [np.c_[i, i + k, i + k + 1, i + 1]], mat); n += .0012
def pier(G, u, w=.72, d=.82, z1=SOF, marks=True):
    G.bar(u - w / 2, .0, u + w / 2, z1 + .02, -d, 0, 'Trav', .008); G.bar(u - w / 2 - .035, 0, u + w / 2 + .035, .47, -d, .035, 'Trav', .012)
    for z in (.95, 1.45, 1.95, 2.45): G.bar(u - w / 2 - .001, z, u + w / 2 + .001, z + .007, -d - .001, .0015, 'Joint', 0)
    G.bar(u - .035, .47, u - .005, z1, -.02, .0016, 'Joint', 0); r = G.rng
    if marks:
        for _ in range(int(r.integers(0, 4))): h = r.uniform(.25, .95); tag(G, u + r.uniform(-.06, .06), r.uniform(.55, 1.45), r.uniform(.22, w - .18), h, b=r.uniform(.012, .026))
        for sg in (-1, 1):
            if r.random() < .4:
                with G.at(u + sg * w / 2, 0, -d * .5, ('z', 90 * sg)): tag(G, 0, r.uniform(.6, 1.2), .5, r.uniform(.3, .8))
        if r.random() < .5: G.bar(u - .13, 1.55 + r.uniform(-.2, .4), u + .12, 1.95 + r.uniform(0, .3), .001, .004, 'SignWhite', 0)
def base9(G, L, piers, wins, solid=(), extra1=(), shops=None, f1=None, f2=None, ends=('corner', 'corner'), triple=(), acs=(), n1=-.24, band=None, pw=.72):
    """piers: u of the pier axes; wins: window axes of floors 1 and 2; solid: (u0, u1) closed ground-floor stretches."""
    r = G.rng; N = -1.0; xs = [0.] + sorted([x for p in piers for x in (p - pw / 2, p + pw / 2)] + [x for s in solid for x in s]) + [L]; gaps = []; pcs = sorted([(p - pw / 2, p + pw / 2) for p in piers] + list(solid)); a = 0.
    for p, q in pcs + [(L, L)]:
        if p - a > .5: gaps.append((a, p))
        a = max(a, q)
    for p in piers: pier(G, p, pw)
    for p, q in solid: G.bar(p, 0, q, SOF + .02, N, 0, 'Trav', .006); G.bar(p - .02 * (p > .1), 0, q + .02 * (q < L - .1), .47, N, .035, 'Trav', .01)
    kinds = shops or [str(r.choice(['glass', 'door', 'dark', 'glass', 'film', 'shut'])) for _ in gaps]; ops = [Op((p + q) / 2, .0, q - p + .5, SOF, reveal=.12) for p, q in gaps]
    V = [(0, SOF, N), (L, SOF, N), (L, SOF, 0), (0, SOF, 0)]
    if G.F.R: us = G._us(0, L); k = len(us); V = np.r_[np.c_[us, np.full(k, SOF), np.full(k, N)], np.c_[us, np.full(k, SOF), np.zeros(k)]]; i = np.arange(k - 1); G.add(V, [np.c_[i, i + 1, i + 1 + k, i + k]], 'Conc')
    else: G.add(V, [[[0, 1, 2, 3]]], 'Conc')
    for (p, q), kd in zip(gaps, kinds): shop(G, p - .02, q + .02, kd.split(':')[0], sign=(kd.split(':') + [None])[1], n=N)
    G.wall((0, SOF, L, S1 - .06), (), 'Trav', back=-.7)                                                              # beam behind the red band
    o1 = [Op(u, S1, 2.3 if u in triple else WW, H1, reveal=.18) for u in wins] + [Op(u, S1, w_, H1, reveal=.18) for u, w_ in extra1]; o2 = [Op(u, S2, 2.25 if u in triple else WW, H2, reveal=.17) for u in wins]
    with G.at(0, 0, n1): G.wall((0, S1 - .06, L, BAND0 + .02), o1, 'Wall', back=-.7); [window(G, o, c, ring=False) for o, c in zip(o1, f1 or ['p'] * 99)]
    for p in piers + [x for s in solid for x in ((s[0] + .3,) if s[1] - s[0] < 1 else (s[0] + .28, s[1] - .28))]: G.bar(p - .35, S1 - .06, p - .035, BAND0, n1, 0, 'Trav', .008); G.bar(p - .005, S1 - .06, p + .35, BAND0, n1, 0, 'Trav', .008); G.bar(p - .036, S1 - .06, p - .004, BAND0, n1, -.05, 'Trav', 0); G.bar(p - .04, BAND0 - .16, p + .04, BAND0 - .001, -.06, .001, 'Joint', 0)
    us = [0, L]; G.wall((0, BAND0, L, C1B + .02), (), 'Trav', raised=[(rect(0, BAND0 + .10, L, BAND0 + .13), -.02), (rect(0, C1B - .12, L, C1B - .09), -.02)] + [(rect(x, BAND0 + .13, x + .008, C1B - .12), -.008) for x in np.arange(.9, L - .3, 1.12)], back=-.7)
    G.run(0, L, C1B, STRING, 'Trav', ends=ends, drip=1.)
    pan = []; e = sorted([(o.u - o.w / 2 - .17, o.u + o.w / 2 + .17) for o in o2]); a = .32
    for p, q in e + [(L - .32, L)]:
        if p - a > .25: pan.append((rect(a, S2 + .02, p, BELT - .20), -.045))
        a = q
    G.wall((0, C1T, L, BELT), o2, 'Wall', raised=pan + [(rect(0, BELT - .10, L, BELT - .07), -.02)], back=-.7); [window(G, o, c, ring=False) for o, c in zip(o2, f2 or ['p'] * 99)]; G.run(0, L, BELT - .05, A([(0, 0), (.05, .02), (.05, .08), (0, .11)]), 'Wall', ends=ends, drip=.3)
    for t in acs: ac(G, *t)
def top9(G, L, u0=0., u1=None, ends=('corner', 'corner')):
    G.run(0, L, FRZ, CORNICE, 'Conc', ends=ends, drip=1.); G.F.drip(0, L, FRZ, .8, .5)
def attic9(G, u0, u1, cols, tall, n, codes9, codes8, panels=(), hw=1.08, ends=('return', 'return'), top=ROOF, topmat='Wall', back=-.3):
    """The two upper storeys: windows, thin strips either side, tall fins that rise over the roof edge, ledge, architrave and parapet."""
    r = G.rng; L0 = u0; o9 = [Op(u, AT9, WW - .04, 1.60, reveal=.17) for u in cols]; o8 = [Op(u, AT8, WW - .04, 1.32, reveal=.17) for u in cols]
    pan = []
    for a, b in [(u - hw, u + hw) for u in cols] + list(panels): pan += [(rect(a, AT9 - .42, b, ARCH - .06), -.045), (rect(a, 24.0, b, LEDGE - .06), -.045)]
    with G.at(0, 0, n):
        G.wall((u0, 23.9, u1, top), o9 + o8, topmat, raised=pan, back=back)
        for o, c in zip(o9, codes9): window(G, o, c)
        for o, c in zip(o8, codes8): window(G, o, c + 'x', sill=False)
        G.run(u0, u1, LEDGE, A([(0, 0), (.035, .0), (.05, .03), (.05, .07), (0, .10)]), topmat, ends=ends, drip=.25); G.run(u0, u1, ARCH, A([(0, 0), (.035, 0), (.035, .05), (0, .06)]), topmat, ends=ends, drip=0); G.run(u0, u1, 29.58, ATOP, topmat, ends=ends, drip=.5)
        G.run(u0, u1, 30.02, A([(-.3, .0), (.21, 0), (.22, -.03), (.23, 0), (.23, .025), (-.3, .05)]), 'Zinc', ends=ends, drip=0)
        for u in tall: G.bar(u - .25, 23.92, u + .25, 30.22, -.02, .24, topmat, .012); G.bar(u - .31, 30.18, u + .31, 30.36, -.25, .32, topmat, .015); G.bar(u - .33, 30.36, u + .33, 30.39, -.27, .34, 'Zinc', .006); G.bar(u - .28, 29.62, u + .28, 29.70, 0, .27, topmat, .008)
def bodywall(G, L, cols, z0=BELT, joints=()):
    """Floors 3 to 7. cols: list of dict(u, k, c = 5 codes from floor 7 down to floor 3 ...). Kinds: w window, l loggia strip, b balcony bay."""
    ops, W, raised = [], [], []
    for g in GRV: raised += hjoint(0, L, g)
    for u in joints: raised += vjoint(u, BELT + .1, 23.0)
    for c in cols:
        if c['k'] == 'w':
            for f, code in zip((7, 6, 5, 4, 3), c['c']): o = Op(c['u'], SILL[f], WW, WH, reveal=.17); ops.append(o); W.append((o, code))
        if c['k'] == 'b':
            for f in range(3, 8): ops.append(Op(c['u'], SILL[f] - .56, 2.66, 2.12, reveal=.86))
        if c['k'] == 'l': ops.append(Op(c['u'], BELT + .02, c.get('w', 2.66), 23.32 - BELT - .02, reveal=1.15)); raised += [(rect(c['u'] - 1.33 - .34, BELT + .05, c['u'] - 1.33 - .25, FRZ), -.03), (rect(c['u'] + 1.33 + .25, BELT + .05, c['u'] + 1.33 + .34, FRZ), -.03)]
    G.wall((0, z0, L, FRZ + .02), ops, 'Wall', raised=raised, back=-.3); [window(G, o, c) for o, c in W]
def backwall(G, u, w, z0, z1, n, door, code, leaves=2, floors=None):
    with G.at(0, 0, n): op = Op(*door, reveal=.12); G.wall((u - w / 2 - .02, z0 - .05, u + w / 2 + .02, z1 + .05), [op], 'Wall', back=-.3); frenchwin(G, op, code, leaves)
def balcony_b(G, u, f, enc=None, door='p', n=-.86):
    """Balcony bay of no. 9: recess, slab, concrete balustrade; enc closes it in."""
    z = SILL[f] - .56; backwall(G, u, 2.66, z, z + 2.12, n, (u, z + .06, 2.2, 1.98), door, 3); G.add([(u - 1.33, z + .012, n), (u + 1.33, z + .012, n), (u + 1.33, z + .012, 0), (u - 1.33, z + .012, 0)], [[[3, 2, 1, 0]]], 'Conc'); wedge(G, u - 1.67, u + 1.67, z + .02, 0, 1.0); balusters(G, u - 1.67, u + 1.67, z + .02, 1.0)
    G.F.drip(u - 1.6, u - 1.33, z + .9, 1.6, .8); G.F.drip(u + 1.33, u + 1.6, z + .9, 1.6, .8)
    if enc: kw = dict(mat='PVC', panes=4); kw.update(enc); glazed(G, u - 1.62, u + 1.62, z + .90, z + 2.32, .95, **kw)
def loggia(G, u, codes, rails, w=2.66, side=1, cont=False, z7top=23.32, dw=1.75, proj=.98, deep=1.15, slabw=None):
    """Loggia strip: five floors with slabs that reach out proj metres; rails = one entry per floor from 7 down."""
    for f, c, rl in zip((7, 6, 5, 4, 3), codes, rails):
        z = SILL[f] - .56; top = z7top if f == 7 else SILL[f + 1] - .56 - .15; x = u + side * (w / 2 - dw / 2 - .28); backwall(G, u, w, z, top, -deep, (x, z + .05, dw, 2.12), c); s = slabw or w / 2
        if f == 3 and cont: G.bar(u - w / 2, z - .14, u + w / 2, z, -deep, .0, 'Conc', 0); continue
        G.bar(u - w / 2, z - .14, u + w / 2, z, -deep, .0, 'Conc', 0); wedge(G, u - s, u + s, z, 0, proj); dorail(G, [(u - s + .04, 0), (u - s + .04, proj - .05), (u + s - .04, proj - .05), (u + s - .04, 0)], z, rl)
def dorail(G, path, z, rl):
    a, *b = rl.split('+'); m = dict(w='RailWhite', g='RailGreen', y='RailGrey', b='RailBrown', d='RailDark')[a]; rail(G, path, z, .93, m)
    for x in b:
        q = [(p[0] + (.03 if i in (0, 1) else -.03), p[1] - (.0 if i in (0, 3) else .03)) for i, p in enumerate(path)]
        if x in ('W', 'G', 'B'): sheetrail(G, q, z, .93, dict(W='SheetWhite', G='SheetGreen', B='SheetBrown')[x])
        if x == 'banner': u0, u1, n = path[1][0], path[2][0], path[1][1]; G.bar(u0 + .1, z + .25, u1 - .15, z + .95, n + .02, n + .026, 'SignWhite', 0)
        if x == 'plants':
            for i in range(9): p = A(path[1]) + (A(path[2]) - A(path[1])) * G.rng.random(); G.put(lathe([(0, 0), (.09, .0), (.12, .2), (.16, .24), (.10, .42), (0, .5)], 7), str(G.rng.choice(['RailGreen', 'SheetGreen', 'GoodsRed'])), (p[0], z, p[1] - .14))
        if x == 'things': u0, u1 = path[1][0], path[2][0]; G.bar(u0 + .3, z, u0 + .75, z + .75, .2, .65, 'ShopWood', .01); G.bar(u1 - .9, z + .42, u1 - .4, z + .46, .1, .6, 'SignWhite', .01); G.tube([(u1 - .65, z, .35), (u1 - .65, z + .42, .35)], .02, 'Steel'); G.bar(u0 + .9, z, u0 + 1.05, z + 1.3, -.2, .1, 'RailGrey', .01)
def truss(G, u0, u1, z0, z1, depth, n, step=2.2):
    """Steel lattice behind a billboard standing in the plane n."""
    us = np.linspace(u0 + .15, u1 - .15, max(2, round((u1 - u0) / step)) + 1); H = z1 - z0; T = lambda a, b, r=.032: G.tube([a, b], r, 'Zinc', 5)
    for x in us:
        T((x, z0, n), (x, z1, n), .04); T((x, z0, n - depth), (x, z1, n - .12)); T((x, z0, n), (x, z0, n - depth))
        for t in (.33, .66): zz = z0 + H * t; T((x, zz, n), (x, zz, n - depth * (1 - t)), .022); T((x, zz, n), (x, z0 + H * (t - .33), n - depth * (1.33 - t)), .02)
    for t in (0, .33, .66, .97): zz = z0 + H * t; T((us[0], zz, n - .03), (us[-1], zz, n - .03), .028); T((us[0], zz, n - depth * (1 - t)), (us[-1], zz, n - depth * (1 - t)), .025)
    for a, b in zip(us[:-1], us[1:]): T((a, z0, n - .04), (b, z1, n - .04), .02); T((b, z0, n - depth), (a, z0 + H * .66, n - depth * .34), .02)
def billboard(G, u0, u1, z0, z1, n, d=.18):
    k = max(1, round((u1 - u0) / 2.4)); us = np.linspace(u0, u1, k + 1)
    for i in range(k): G.bar(us[i] + .003, z0, us[i + 1] - .003, z1, n, n + d, 'SignRed' if G.rng.random() < .6 else 'SignRed2', .004)
    G.bar(u0, z1, u1, z1 + .05, n - .03, n + d + .03, 'SignRed2', 0); G.bar(u0, z0 - .06, u1, z0, n - .02, n + d, 'Zinc', 0)
def roofpoly(G, P, z, mat='Bitumen'): P = A(P) - G.b.origin; t = K.tess(P); G.xyz(np.c_[P, np.full(len(P), z)], [t], mat)
def banner(G, u, w, z0, z1, mat, foot=None, n=.05):
    G.bar(u - w / 2 - .06, z0 - .06, u + w / 2 + .06, z1 + .06, n - .04, n, 'SignRed2' if foot else 'SignRed', .004); G.bar(u - w / 2, z0, u + w / 2, z1, n, n + .02, mat, 0)
    if foot: G.bar(u - w / 2 + .01, z0 + .01, u + w / 2 - .01, z0 + foot, n + .015, n + .024, 'SignRed', 0)
    for zz in np.arange(z0 + .3, z1, .55): G.put(box(.10, .02, .03), 'Zinc', [(u - w / 2 - .10, zz, .03), (u + w / 2 + .10, zz, .03)])
# ================================================================== 1. the square: curved front, corner piers, Dacia front
def arcframe(a, b, sag, org, name):
    """Frame along a concave arc from a to b, sag metres deep."""
    a, b = A(a), A(b); c = unit(b - a); n = A([c[1], -c[0]]); h = np.hypot(*(b - a)) / 2; R = (h * h + sag * sag) / (2 * sag); t = math.asin(h / R); return Frame(a - org, c * math.cos(t) - n * math.sin(t), 2 * R * t, name, R=-R)
BAY = [LARC / 2 + (i - 3) * 3.1 for i in range(7)]; EDG = [LARC / 2 + (i - 3.5) * 3.1 for i in range(8)]
def square():
    G = K.Geo('no9_square', B0([317347463], ORG9), seed=11); S = Site(ORG9); r = G.rng
    # ---------------- curved part
    f = S.arc; G.use(f); L = f.L
    base9(G, L, EDG[1:7], BAY, solid=[(0, EDG[0] + .36), (EDG[7] - .36, L)], shops=['dark', 'shut', 'glass:SignRed', 'door', 'glass', 'shut', 'film'], f1=['o', 'd', 'd', 'o', 'd', 'd', 'p'], f2=['p', 'p', 'a', 'p', 'p', 'p', 'p'], ends=('return', 'return'),
          acs=[(EDG[2] - .05, 7.95), (EDG[2] - .05, 8.60), (EDG[4] + .1, 7.80), (EDG[5], 7.80), (EDG[5], 8.45), (EDG[6], 7.95), (EDG[6], 8.60), (EDG[1] - .1, 5.0), (EDG[5] + .1, 5.2)])
    board(G, BAY[0] + 1.4, 7.55, 4.1, 1.65, .14, 'SignWhite', 'SignRed', .06, .10); board(G, BAY[0], 4.85, 2.2, 1.45, .02, 'RailGrey', 'SignWhite', .04, .05)
    ops = [Op(u, BELT + .02, 2.55, 23.02 - BELT, reveal=1.0) for u in BAY]; G.wall((0, BELT, L, FRZ + .02), ops, 'Wall', raised=[(rect(u - 1.2, 23.12, u + 1.2, 23.50), -.05) for u in BAY] + [(rect(e - .15, BELT + .1, e + .15, 23.45), .05) for e in EDG], back=-.6)
    for e in (EDG[0] - .52, EDG[7] + .52): G.bar(e - .2, BELT, e + .2, FRZ, 0, .16, 'Wall', .01)
    doors = [['p', 'p', 'p', 'ps', 'p'], ['p', 'p', 'p', 'ps', 'p'], ['a', 'p', 'p', 'ps', 'p'], ['p', 'a', 'p', 'p', 'p'], ['p', 'p', 'a', 'a', 'a'], ['p', 'p', 'p', 'p', 'p'], ['p', 'p', 'p', 'p', 'o']]
    rails = [['g', 'g', 'w', 'w+W', ''], ['g+plants', 'g+things', 'w', 'w+W', ''], ['g', 'y+things', 'y+plants', 'w+W', ''], ['w', 'd+things', 'w', 'w', ''], ['w+things', 'd+things', 'w', 'w', ''], ['w', 'y', 'd+banner', 'w', ''], ['y+plants', 'w+things', 'w+banner', 'w', '']]
    for u, d, rl in zip(BAY, doors, rails): loggia(G, u, d, rl, w=2.55, side=-1, cont=True, z7top=23.02, dw=1.72, proj=.78, deep=1.0, slabw=1.27)
    z = SILL[3] - .56; a, b = EDG[0] - .35, EDG[7] + .35; G.bar(a, z - .15, b, z, -.02, .95, 'Conc'); G.bar(a, z - .27, b, z - .14, -.02, .35, 'Conc'); f.drip(a, b, z - .1, 1.3, 1.)
    for p, q, m in ((a + .04, EDG[3], 'RailWhite'), (EDG[3], EDG[6], 'RailGreen'), (EDG[6], b - .04, 'RailBrown')): rail(G, ([(p, 0)] if m == 'RailWhite' else []) + [(p, .9), (q, .9)] + ([(q, 0)] if m == 'RailBrown' else []), z, .93, m)
    sheetrail(G, [(EDG[6], .87), (b - .1, .87)], z, .9, 'SheetBrown'); sheetrail(G, [(EDG[3], .87), (EDG[6], .87)], z, .85, 'PolyGreen'); G.bar(EDG[6] - .03, z, EDG[6] + .03, z + 2.3, -.9, .75, 'SheetBrown', 0); G.bar(BAY[6] - .5, z + .55, BAY[6] + 1., z + .95, .93, .94, 'SignWhite', 0)
    top9(G, L, ends=('return', 'return'))
    for u, zz in ((BAY[0] + .95, 22.35), (BAY[2] + 1.0, 21.95), (BAY[3] + 1.02, 21.85), (BAY[4] + 1.02, 21.95), (BAY[5] - 1.0, 22.0), (BAY[6] - .8, 22.9), (BAY[1] + 1.0, 19.0), (BAY[3] + 1.0, 19.3), (BAY[0] - 1., 16.4), (BAY[3] + 1.0, 16.6), (BAY[4] - 1.0, 16.6), (BAY[5] - 1., 16.7), (BAY[4] + 1.0, 13.9), (BAY[5] - 1.0, 13.7), (BAY[6] + 1.0, 13.8), (BAY[0] + .9, 11.4), (BAY[1] - 1., 11.45), (BAY[2] - 1.0, 11.45), (BAY[5] + .9, 11.4)): ac(G, u, zz, -.72, w=.72, h=.52, hose=(.3, .35))
    attic9(G, 0, L, BAY, EDG, -.5, ['p', 'pHg', 'ps', 'p', 'p', 'p', 'b'], ['oh', 'p', 'p', 'ph', 'p', 'p', 'bD'], back=-.7)
    with G.at(0, 0, -.5):
        for u, zz in ((BAY[2] - .3, 26.22), (BAY[3] + .35, 26.22), (BAY[4] - 1.05, 26.5), (BAY[4] - 1.05, 24.9), (BAY[6] - 1.15, 27.5)): ac(G, u, zz)
        for u in (BAY[0], BAY[2]): G.add([(u - 1.0, 26.0, .02), (u + 1.0, 26.0, .02), (u + 1.05, 25.72, .75), (u - 1.05, 25.72, .75)], [[[0, 1, 2, 3], [3, 2, 1, 0]]], 'Tarp')
    # ---------------- corner piers
    ub = meet(S.dac, NA, S.pb, -.5); ua = meet(S.pa, -.5, S.mag, NA)
    for f, side in ((S.pb, 0), (S.pa, 1)):
        G.use(f); e = ('corner', 'return') if not side else ('return', 'corner'); base9(G, f.L, [], [], solid=[(0, f.L)], ends=e); [tag(G, r.uniform(.8, 3.0), r.uniform(.5, 1.7), r.uniform(.6, 1.3), r.uniform(.3, .7), b=r.uniform(.02, .045), mat=c) for c in ('InkBlack', 'InkTeal', 'InkSilver', 'InkBlack', 'InkRed')]
        G.bar(1.0, .05, 2.5, 2.35, -.002, .02, 'SheetGreen' if side else 'DarkFrame', 0); G.wall((0, BELT, f.L, FRZ + .02), (), 'Wall', raised=[(rect(.18, BELT + .12, f.L - .18, 23.2), -.03)], back=-.6); top9(G, f.L, ends=e); board(G, f.L / 2, 4.95, 3.5, 3.3, .42)
        if side: banner(G, f.L / 2 - .05, 2.75, 10.0, 23.0, 'SignWhite')
        else: banner(G, f.L / 2 + .05, 2.6, 10.0, 23.05, 'BannerDark', 2.4)
        u0, u1 = (ua[0] * 0, ua[0]) if side else (ub[1], f.L); attic9(G, u0, u1, [], [], -.5, [], [], panels=[(u0 + (.45 if side else .3), u1 - (.3 if side else .45))], ends=('return', K._bend(f.d, S.mag.d)) if side else (K._bend(S.dac.d, f.d), 'return'), back=-.8)
        with G.at(0, 0, -.5): ac(G, (u0 + u1) / 2 + (.2 if side else .9), 26.45)
    # ---------------- Dacia front, x counted from the square corner
    f = S.dac; G.use(f); X = lambda x: LDAC - x; cx = [22.45, 19.4, 16.1, 12.8, 9.4, 6.1, 2.79]
    base9(G, f.L, [X(x) for x in (20.95, 17.75, 14.45, 11.1, 7.75, 4.45)], [X(x) for x in cx], solid=[(0, .9), (f.L - 1.5, f.L)], shops=['door:SignDark', 'shut', 'dark', 'glass:SignOrange', 'door', 'film', 'dark'], f1=['o', 'p', 'd', 'pH', 'o', 'p', 'd'], f2=['p', 'p', 'o', 'p', 'p', 'p', 'p'], ends=('return', 'corner'),
          acs=[(X(11.1), 5.1), (X(7.75), 5.2), (X(21.0), 5.0), (X(14.4), 7.7), (X(4.9), 7.7)])
    W = [['p', 'p', 'pg', 'p', 'p'], ['a', 'p', 'p', 'p', 'd'], ['pg', 'p', 'p', 'p', 'p'], ['p', 'o', 'ps', 'p', 'p'], None, None, ['pH', 'p', 'p', 'pg', 'd']]
    bodywall(G, f.L, [dict(u=X(x), k='l' if c is None else 'w', c=c) for x, c in zip(cx, W)], joints=[X(x) for x in (20.95, 17.75, 14.45, 11.25)])
    loggia(G, X(6.1), ['p', 'p', 'p', 'p', 'd'], ['y', 'y', 'g+G', 'w+W', ''], cont=True); loggia(G, X(9.4), ['p', 'p', 'p', 'p', 'p'], ['d+plants', 'y', 'y+G', 'w+W', ''], cont=True)
    a, b = X(9.4) - 1.6, X(6.1) + 1.6; z = SILL[3] - .56; wedge(G, a, b, z, 0, .98); m = X(7.75); rail(G, [(a + .04, 0), (a + .04, .93), (m, .93)], z, .93, 'RailWhite'); sheetrail(G, [(a + .07, .9), (m, .9)], z, .93, 'SheetWhite'); rail(G, [(m, .93), (b - .04, .93), (b - .04, 0)], z, .93, 'RailBrown'); sheetrail(G, [(m, .9), (b - .07, .9)], z, .93, 'SheetGreen')
    for x, fl, kw in ((6.1, 5, dict(mat='Zinc', panes=6)), (9.4, 5, dict(mat='PVC', panes=4, transom=.68)), (9.4, 6, dict(mat='Zinc', panes=5)), (6.1, 3, dict(mat='Brown', panes=4))): zz = SILL[fl] - .56; glazed(G, X(x) - 1.28, X(x) + 1.28, zz + .93, zz + 2.58, .92, roof=None, **kw)
    top9(G, f.L, ends=('return', 'corner'))
    for x, zz in ((4.0, 15.4), (11.2, 16.6), (11.3, 11.3), (22.3, 15.1), (19.2, 12.2), (16.3, 15.1), (22.4, 9.75), (12.4, 14.9), (16.2, 12.3), (7.75, 19.4)): ac(G, X(x), zz)
    for x in (12.8, 16.1, 19.4): f.drip(X(x) - 1.6, X(x) + 1.6, 23.0, 2., .3)
    c9 = [22.4 - 3.0, 16.1, 12.8, 9.4, 6.1, 2.95]; attic9(G, 1.9, ub[0], [X(x) for x in c9], [X(x) for x in (11.1, 7.75, 4.45)], NA, ['p', 'b', 'p', 'p', 'o', 'd'], ['ph', 'p', 'p', 'p', 'o', 'oh'], panels=[(2.1, 3.7)], hw=1.05, ends=('return', K._bend(f.d, S.pb.d)), back=-.5)
    with G.at(0, 0, NA):
        for x, zz in ((13.2, 26.25), (19.8, 25.9), (5.0, 24.9)): ac(G, X(x), zz)
        G.tube([(X(3.4) - 1.2, 25.85, .8), (X(3.4) + 1.2, 25.85, .8)], .012, 'Zinc', 5); G.add([(X(2.9) - 1.0, 26.0, .02), (X(2.9) + 1.0, 26.0, .02), (X(2.9) + 1.05, 25.8, .85), (X(2.9) - 1.05, 25.8, .85)], [[[0, 1, 2, 3], [3, 2, 1, 0]]], 'Tarp')
    redband(G, .15, f.L - .75)
    G.downpipe(.25, .3, 23.4, .1, .06); ln = [(u, 24.75, -.1) for u in np.linspace(1, f.L - .5, 12)]; G.tube([(p[0], 24.8, .3) for p in ln], .015, 'Zinc', 5); [G.tube([(p[0], 23.95, .3), (p[0], 24.8, .3)], .013, 'Zinc', 5) for p in ln]
    # ---------------- blank red band and roof board of the square
    G.use(arcframe(PB + CN * .30 + CH * .15, PA + CN * .30 - CH * .15, 3.35, ORG9, 'band')); redband(G, 0, G.F.L, n=.05, d=.18)
    cB = S.dac.o + S.dac.d * ub[0] + S.dac.nrm * NA + ORG9; cA = S.mag.o + S.mag.d * ua[1] + S.mag.nrm * NA + ORG9; fb = arcframe(cB, cA, 3.45, ORG9, 'roofboard'); G.use(fb); billboard(G, 0, fb.L, 30.5, 33.95, -.25)
    us = np.linspace(.8, fb.L - .8, 13); [G.tube([(u, 30.0, -.32), (u, 33.9, -.32)], .045, 'Zinc', 5) for u in us]; [G.tube([(u, 30.0, -2.2), (u, 33.3, -.4)], .035, 'Zinc', 5) for u in us]
    G.use(S.dac); billboard(G, X(11.0), ub[0], 30.5, 33.95, NA - .25); truss(G, X(11.0), ub[0], 30.0, 33.9, 1.8, NA - .3)
    G.use(S.mag); billboard(G, ua[1], 11.0, 30.5, 33.95, NA - .25); truss(G, ua[1], 11.0, 30.0, 33.9, 1.8, NA - .3)
    # ---------------- white neighbour slice on Dacia that the map counts to no. 9
    f = S.wh; G.use(f); L = f.L; ST = [10.85, 13.70, 16.45]; W_ = L - 1.55; ops = [Op(W_ / 2 + .02, z, W_ - .06, .98, reveal=.22) for z in ST]; G.wall((0, 3.5, L, 20.75), ops, 'White', back=-.4)
    for o in ops:
        G.window(o, 'PVC' if r.random() < .6 else 'OldWhite', leaves=9, bars=(1, 1), frame=.045, leaf=.04, curtain='none', dirty=.3, depth=2.); G.sill(o, mat='White')
        for u in (1.6, 4.3, 6.4):
            if r.random() < .7: ac(G, u + r.uniform(-.5, .5), o.z - .75)
    G.run(0, L, 20.7, A([(0, 0), (.05, 0), (.05, .12), (-.3, .14)]), 'White', ends=('cut', 'corner'), drip=1.); G.F.mark('patch', L - 1.6, 18.2, 2.2, 1.4, (.55, .56, .55))
    with G.at(0, 0, -.12): glazed(G, .02, L - .3, 20.8, 21.85, .1, 'PVC', panes=12, side=1, n0=-1.2)
    with G.at(0, 0, -1.6): G.wall((0, 20.7, L, 23.0), (), 'White', back=-.3)
    board(G, L / 2 - .1, 3.75, L - .5, 6.2, .10, 'BannerDark', 'Zinc', .06, .04)
    us = [.1, 3.0, 6.0, L - .2]; G.wall((0, 0, L, 3.55), [Op((p + q) / 2, .02, q - p - .3, 2.95, reveal=.12) for p, q in zip(us[:-1], us[1:])], 'White', back=-.3)
    for p, q, k, s in zip(us[:-1], us[1:], ('door', 'dark', 'door'), ('SignTeal', 'SignRed', 'SignDark')): shop(G, p + .15, q - .15, k, 2.97); G.sign_band(p + .05, q - .05, 2.55, 3.3, .22, s)
    f = S.whs; G.use(f); ops = [Op(f.L / 2, z, f.L - .5, 1.5, reveal=.15) for z in (4.6, 7.4, 10.3, 13.2, 16.0, 18.7)]; G.wall((0, 0, f.L, 20.75), ops, 'White', back=-.3); [G.window(o, 'OldWhite', dirty=.4, curtain='sheer', depth=.9) for o in ops]
    G.wall((0, 20.75, f.L, 23.0), (), 'White', n=-.4, back=-.7); [ac(G, f.L / 2, z) for z in (9.4, 15.2)]
    for i in range(3): f = S.dac; G.use(f); G.cable([(u_, 6.52 + .04 * i, .05 + .012 * i) for u_ in np.linspace(.3, f.L - .3, 8)], .007, .035)
    return G
MAGC = [2.79, 6.1, 9.4, 12.83, 16.2, 19.6, 22.9, 26.26, 29.6, 32.96, 36.4, 39.8, 43.6, 46.7, 49.75, 52.7, 55.55, 58.4, 61.35]
def boulevard():
    G = K.Geo('no9_boulevard', B0([317347463, 317347462], ORG9), seed=21); S = Site(ORG9); r = G.rng; f = S.mag; G.use(f); L = f.L; c = MAGC
    piers = [4.45, 7.75, 11.1, 14.5, 17.9, 21.2, 24.6, 27.9, 31.3, 34.7, 38.1, 41.6, 45.1, 48.2, 51.2, 54.1, 57.0]
    base9(G, L, piers, c, solid=[(0, 1.75), (60.3, L)], shops=['dark', 'film', 'board:SignDark', 'glass:SignRed', 'door:SignRed', 'glass:SignDark', 'door:SignDark', 'dark', 'glass', 'dark', 'dark:SignWhite', 'glass', 'shut', 'door:SignTeal', 'glass:SignDark', 'dark', 'dark', 'glass'],
          f1=['p', 'p', 'o', 'o', 'o', 'oD', 'oD', 'o', 'p', 'd', 'p', 'o', 'p', 'pH', 'o', 'p', 'p', 'p', 'o'], f2=['pH', 'p', 'p', 'p', 'p', 'o', 'p', 'p', 'p', 'ps', 'pH', 'p', 'p', 'o', 'p', 'p', 'p', 'd', 'p'], triple=(19.6, 32.96, 46.7, 58.4),
          acs=[(4.4, 5.25), (7.7, 5.2), (11.1, 5.2), (17.9, 5.2), (27.9, 5.3), (4.6, 7.6), (7.75, 7.95), (11.15, 7.95), (17.7, 8.0), (30.9, 7.8), (34.6, 8.05), (45.1, 7.9), (51.3, 8.0), (57.0, 5.2)])
    W = {0: ['p', 'p', 'p', 'p', 'dx'], 3: ['pg', 'ps', 't', 'b', 'p'], 4: ['pg', 'ps', 't', 'b', 'pH'], 6: ['a', 'p', 'o', 'p', 'oh'], 7: ['p', 'p', 'o', 'p', 'o'], 8: ['p', 'p', 'a', 'pg', 'p'], 10: ['p', 'b', 'p', 'd', 'd'], 11: ['p', 'p', 'd', 'p', 'p'], 12: ['p', 'p', 'p', 'p', 'd'], 14: ['p', 'o', 'p', 'p', 'p'], 15: ['p', 'p', 'p', 'pD', 'p'], 16: ['p', 'pH', 't', 'p', 'bS'], 18: ['pH', 'pH', 'o', 't', 'bS']}
    cols = [dict(u=u, k='w' if i in W else 'l' if i in (1, 2) else 'b', c=W.get(i)) for i, u in enumerate(c)]
    bodywall(G, L, cols, joints=[14.5, 24.6, 27.9, 38.1, 41.6, 51.2, 54.1]); top9(G, L); f.drip(0, L, 23.5, 1.0, .5)
    loggia(G, c[1], ['p', 'p', 'a', 'p', 'b'], ['d+plants', 'd+plants', 'w+things', 'w+things', ''], cont=True); loggia(G, c[2], ['b', 'p', 'b', 'b', 'p'], ['g+G', 'w', 'b+B', 'w', ''], cont=True)
    z = SILL[3] - .56; a, m, b = c[1] - 1.62, 7.75, c[2] + 1.62; wedge(G, a, b, z, 0, .98); rail(G, [(a + .04, 0), (a + .04, .93), (m, .93)], z, .93, 'RailBrown'); sheetrail(G, [(a + .07, .9), (m, .9)], z, .93, 'SheetBrown'); rail(G, [(m, .93), (b - .04, .93), (b - .04, 0)], z, .93, 'RailWhite'); G.bar(m - .02, z, m + .02, z + 2.4, -.2, .8, 'SheetBrown', 0)
    zz = SILL[7] - .56
    for sg in (-1, 1): G.bar(c[1] + sg * 1.15 - .16, zz, c[1] + sg * 1.15 + .16, zz + 1.6, -.1, -.04, 'GoodsRed', .01)
    k = 9; us = np.linspace(c[2] - 1.3, c[2] + 1.3, 25); R = np.stack([np.stack([us, np.full(25, z_), n_ + .012 * (np.arange(25) % 2)], -1) for z_, n_ in ((zz + 2.45, .05), (zz + 2.36, .55), (zz + 1.75, .98))]); V, F = K.loft(R, closed=False, caps=False); G.add(V, F, 'Tarp')
    zz = SILL[6] - .56; glazed(G, c[2] - 1.36, c[2] + 1.36, zz + .02, zz + 2.55, 1.02, 'PVC', panes=4, low=1.0, roof=None); zz = SILL[5] - .56; G.bar(c[2] - 1.3, zz + 1.75, c[2] + 1.3, zz + 1.8, -.2, -.15, 'Brown', 0); [G.bar(x - .02, zz, x + .02, zz + 2.5, -.2, -.15, 'Brown', 0) for x in np.linspace(c[2] - 1.3, c[2] + 1.3, 5)]; G.sheet_cloth(c[2] - 1.25, c[2] - .3, zz + .8, zz + 2.4, -.25); G.sheet_cloth(c[2] + .2, c[2] + 1.25, zz + .8, zz + 1.75, -.25)
    enc = {(5, 6): dict(mat='Zinc', panes=6), (5, 4): dict(mat='PVC', panes=3, transom=.55), (9, 7): dict(mat='PVC', panes=3), (9, 4): dict(mat='DarkFrame', panes=4, transom=.7), (13, 4): dict(mat='PVC', panes=4), (13, 7): None, (17, 7): dict(mat='PVC', panes=4), (17, 4): dict(mat='PVC', panes=3, transom=.6), (17, 3): dict(mat='OldWhite', panes=4, transom=.6)}
    for i, dr in ((5, 'oopod'), (9, 'pbodd'), (13, 'poppd'), (17, 'ppbpp')):
        for fl, d in zip((7, 6, 5, 4, 3), dr): balcony_b(G, c[i], fl, enc.get((i, fl)), d)
    zz = SILL[5] - .56; G.bar(c[17] - 1.3, zz + .85, c[17] + 1.5, zz + 1.45, .86, .89, 'Reed', 0); zz = SILL[6] - .56; G.roller_shutter(c[17] - 1.3, c[17] + 1.3, zz + .1, zz + 2.1, -.70, .8, 'Slat', .062, .2, .1)
    for u, z in ((17.65, 21.9), (21.5, 21.9), (26.1, 20.75), (30.1, 20.75), (34.95, 22.4), (36.9, 20.75), (16.1, 18.0), (17.8, 19.2), (21.4, 19.2), (29.75, 18.05), (35.0, 19.0), (12.5, 15.35), (31.2, 16.3), (29.3, 15.35), (35.1, 16.8), (12.75, 12.55), (16.3, 12.55), (30.9, 13.6), (28.35, 13.6), (31.6, 13.1), (11.45, 10.55), (11.45, 11.2), (28.3, 10.75), (35.2, 10.9), (43.3, 18.1), (44.9, 21.8), (49.9, 20.8), (45.0, 13.4), (52.9, 18.0), (52.6, 12.7), (55.7, 20.7), (60.05, 19.4), (60.05, 18.75), (56.6, 13.4), (56.5, 10.7), (48.3, 13.8), (50.3, 10.2), (11.2, 19.3), (11.15, 16.35)): ac(G, u, z)
    dish(G, 24.1, 19.3); dish(G, 34.9, 20.0, r=.30, mat='Zinc'); G.bar(11.14, 9.6, 11.36, 22.7, .02, .20, 'Duct', .01); [G.bar(11.12, z_, 11.38, z_ + .04, .0, .215, 'Duct', 0) for z_ in np.arange(10.2, 22.6, 1.5)]; G.downpipe(41.6, 3.2, 23.4, .12, .065); f.drip(41.4, 41.8, 23.0, 6., .8)
    for u, zz in ((25.0, 22.4), (38.4, 22.4)): G.tube([(u, zz, .02), (u + .05, zz - .8, .04), (u + .5, zz - 1.55, .05), (u + .9, zz - 1.6, .04)], .022, 'ACWhite', 6)
    # ---------------- the two set-back storeys and the terrace structures
    ua = meet(S.pa, -.5, f, NA); us = meet(f, NA, S.ret, -1.0)
    attic9(G, ua[1], us[0], c[:18], [4.45, 7.75, 11.1], NA, ['b', 'b', 'p', 'p', 'p', 'oS', 'oS', 'oS', 'd', 't', 't', 'p', 'p', 'o', 'p', 'pH', 'p', 'p'], ['pS', 'pS', 'p', 'd', 'p', 'p', 'p', 'p', 'd', 'p', 'p', 'p', 'o', 'p', 'p', 'd', 'd', 'd'], panels=[(60.0, us[0] - .5)], ends=(K._bend(S.pa.d, f.d), K._bend(f.d, S.ret.d)), back=-.5)
    G.use(f).downpipe(41.6, 24.0, 29.5, NA + .1, .06)
    with G.at(0, 0, NA):
        for u, z in ((3.4, 26.25), (4.75, 27.9), (15.6, 26.25), (22.7, 26.25), (26.0, 26.25), (29.7, 26.25), (34.8, 26.2), (36.0, 26.2), (35.4, 24.7), (44.8, 26.6), (47.6, 24.9), (52.9, 26.2), (57.0, 27.3), (57.6, 26.3), (55.9, 25.7)): ac(G, u, z)
    dish(G, 2.0, 27.5, -.6)
    glazed(G, 7.95, 10.85, 23.98, 25.75, .15, 'PVC', panes=5, n0=NA, side=2); glazed(G, 17.9, 27.3, 23.98, 25.85, .12, 'OldWhite', panes=12, n0=NA, side=2, transom=None, roof='SheetWhite')
    for x in np.linspace(10.95, 17.7, 5): G.bar(x - .03, 23.98, x + .03, 25.6, .05, .11, 'OldWhite', 0); G.bar(x - .03, 25.6, x + .03, 25.66, NA, .11, 'OldWhite', 0)
    G.bar(10.95, 24.02, 17.7, 24.08, .04, .10, 'OldWhite', 0); G.add([(10.9, 25.68, .15), (17.75, 25.68, .15), (17.75, 25.85, NA), (10.9, 25.85, NA)], [[[0, 1, 2, 3], [3, 2, 1, 0]]], 'Poly'); G.sheet_cloth(15.3, 17.6, 24.1, 25.6, .03, 'Tarp')
    x = np.arange(17.8, 27.45, .075); R = np.stack([np.stack([x, 25.98 - .10 * t + .015 * (np.arange(len(x)) % 2), np.full(len(x), NA + (.35 - NA) * t)], -1) for t in (1, 0)]); V, F = K.loft(R, closed=False, caps=False); G.add(V, F, 'SheetWhite'); G.add(V + [0, -.01, 0], K._flip(F), 'SheetWhite')
    G.add([(43.2, 24.9, .25), (49.0, 24.9, .25), (49.0, 25.9, NA), (43.2, 25.9, NA)], [[[0, 1, 2, 3], [3, 2, 1, 0]]], 'Poly'); [G.tube([(x, 24.0, .22), (x, 24.9, .25), (x, 25.9, NA)], .025, 'OldWhite', 5) for x in (43.2, 45.1, 47.1, 49.0)]
    for x in np.arange(51.0, L - .1, 1.55): x1 = min(x + 1.5, L + .1); G.bar(x, 23.98, x1, 24.85, .28, .295, 'RailGlass', 0)
    for a, b in ((.5, 7.9), (27.4, 43.0)): G.tube([(a, 24.75, .3), (b, 24.75, .3)], .014, 'RailDark', 5); [G.tube([(x, 23.95, .3), (x, 24.75, .3)], .012, 'RailDark', 5) for x in np.arange(a, b + .1, 1.5)]
    redband(G, .9, 22.1); redband(G, 22.15, 42.0); redband(G, 42.05, L - .85); board(G, 35.0, 5.95, 3.7, 1.45, .06, 'SignWhite', 'SignWhite', .05); board(G, 40.0, 6.1, 5.6, 1.25, .06, 'SignDark', 'SignDark', .06)
    for i in range(4): G.cable([(u_, 6.52 + .035 * i + (.03 if k_ % 2 else 0), .05 + .012 * i) for k_, u_ in enumerate(np.arange(1., 62.5, 3.35))], .007, .035)
    # ---------------- south return towards the passage
    f = S.ret; G.use(f); L = f.L
    base9(G, L, [], [3.02, 7.7, 12.2], solid=[(0, 1.45), (3.05, 4.5), (12.0, L)], extra1=[(5.25, .66), (10.1, .62)], shops=['dark', 'glass'], f1=['p', 'p', 'p', 'px', 'px'], f2=['pg', 'p', 'p'], triple=(7.7,), ends=('corner', 'return'), acs=[(1.9, 7.9), (6.0, 7.75), (13.7, 7.9), (13.4, 3.3), (13.5, 2.5)])
    ch = [dict(u=3.02, k='w', c=['pH', 'pH', 'p', 't', 'bS']), dict(u=7.7, k='b'), dict(u=12.2, k='w', c=['p', 'p', 'p', 'd', 'p'])]; bodywall(G, L, ch, joints=[2.12, 3.92, 11.25]); top9(G, L, ends=('corner', 'return'))
    for fl, d in zip((7, 6, 5, 4, 3), 'ppopp'): balcony_b(G, 7.7, fl, dict(mat='PVC', panes=3) if fl == 4 else None, d)
    zz = SILL[4] - .56; G.bar(6.15, zz + .95, 9.25, zz + 2.25, 1.0, 1.01, 'SignWhite', 0); banner(G, 1.08, 1.85, 9.95, 23.1, 'BannerDark', 2.0); banner(G, 5.12, 1.95, 9.95, 22.8, 'BannerDark', 2.0)
    ac(G, 12.0, 12.6); dish(G, 3.9, 8.0); dish(G, 8.7, 5.0, r=.38); G.bar(9.9, 7.55, 11.6, 8.9, .02, .05, 'SignRed2', 0)
    attic9(G, us[1], 14.1, [3.0, 4.65, 6.3, 7.95, 9.6, 11.25], [], -1.0, ['d', 'p', 'p', 'p', 't', 't'], ['d', 'd', 'd', 'd', 'd', 'd'], panels=[(12.3, 13.9)], hw=.66, ends=(K._bend(S.mag.d, f.d), 'return'), back=-.5)
    G.use(f); x = np.linspace(5.9, 14.2, 9); [G.tube([(a, 25.35, .1), (a, 23.95, .1)], .015, 'Zinc', 5) for a in x]; G.add([(5.8, 25.35, .15), (14.2, 25.35, .15), (14.2, 25.75, -1.0), (5.8, 25.75, -1.0)], [[[0, 1, 2, 3], [3, 2, 1, 0]]], 'Tarp')
    for a in np.arange(.05, 5.6, 1.5): G.bar(a, 23.98, a + 1.45, 24.85, .28, .295, 'RailGlass', 0)
    billboard(G, 1.5, 11.6, 30.6, 34.8, -1.35); truss(G, 1.5, 11.6, 30.05, 34.75, 3.8, -1.4)
    G.bar(4.45, 0, 4.85, 3.85, -.9, .55, 'SignDark', .01); G.bar(11.6, 0, 12.0, 3.85, -.9, .55, 'SignDark', .01); G.bar(4.45, 2.85, 12.0, 3.85, -.1, .58, 'SignDark', .01); G.bar(4.9, 2.45, 11.55, 2.8, .3, .62, 'SignDark', .01); G.bar(6.4, 3.12, 10.0, 3.55, .58, .62, 'Lamp', .01); G.bar(1.3, 2.75, 4.3, 3.7, .02, .08, 'GoodsBlue', 0); G.bar(3.1, .95, 4.4, 2.65, .02, .04, 'SignOrange', 0)
    for u, w, c_ in ((.75, 1.0, 'InkSilver'), (3.7, 1.1, 'InkRed'), (13.2, 1.2, 'InkBlack'), (.7, .8, 'InkBlue')): tag(G, u, .5 + G.rng.random() * .5, w, .8, mat=c_, b=.04)
    return G
# ================================================================== 3. link with the passage, and the long block 32-36
SL = {1: 5.10, 2: 7.85, 3: 10.70, 4: 13.50, 5: 16.30, 6: 19.10, 7: 21.90}; LH = 1.55; LROOF = 27.0
LW = [1.75, 4.73, 10.4, 13.8, 19.4, 22.45, 25.5, 31.1, 34.97, 40.4, 43.35, 46.35, 51.7, 54.95, 60.3, 63.25, 66.2, 71.5]; LB = [7.35, 16.55, 28.4, 37.5, 49.0, 57.7, 69.05]
def fence(G, u0, u1, z, n, h=.92):
    """Concrete roof balustrade of slim bars."""
    G.bar(u0, z, u1, z + .12, n - .07, n + .07, 'Conc'); G.bar(u0, z + h - .10, u1, z + h, n - .08, n + .08, 'Conc'); x = np.arange(u0 + .1, u1, .17); G.put(box(.07, h - .2, .08), 'Conc', [(a, z + h / 2, n) for a in x]); G.put(box(.16, h, .15), 'Conc', [(a, z + h / 2, n) for a in np.arange(u0 + .1, u1, 3.4)])
def long_():
    G = K.Geo('magheru32_long', B0([317347462], ORG32), seed=31); S = Site(ORG32); r = G.rng; f = S.link; G.use(f); N = -.6
    # ---------------- link: a concrete grid of 4 x 8 windows over the passage
    ux = [.95, 2.88, 4.82, 6.76]; zt = [6.70 + 2.77 * k for k in range(8)]; ops, ra, code = [], [], []
    cd = ['opop', 'pppp', 'pppp', 'poss', 'oppp', 'oooo', 'popp', 'pppp']; cd[0] = 'oapo'
    for k, z in enumerate(zt):
        for j, u in enumerate(ux): ops.append(Op(u, z - 1.60, 1.40, 1.50, reveal=.24)); code.append(cd[k][j]); ra.append((rect(u - .70, z - 2.34, u + .70, z - 1.66), -.05))
    P = [Op(1.0, 0, 1.36, 2.95, reveal=.45), Op(3.98, 0, 3.32, 3.92, reveal=.45), Op(6.98, 0, 1.30, 2.95, reveal=.45)]
    with G.at(0, 0, N):
        G.wall((0, 0, LL, 26.55), ops + P, 'LinkWall', raised=ra, back=-.3)
        for i, (o, c) in enumerate(zip(ops, code)):
            k = i // 4; c = c.replace('s', 'p') + ('s' if k == 3 else ''); window(G, o, c + ('x' if k == 1 else ''), ring=False); q = Op(o.u, o.z - .76, 1.44, 2.36); surround(G, q, .085, .055, 'LinkWall')
        G.run(0, LL, 26.55, A([(0, 0), (.10, .03), (.12, .12), (.22, .16), (.22, .26), (0, .3)]), 'Conc', drip=1.); G.wall((0, 26.8, LL, LROOF), (), 'LinkWall', back=-.3); fence(G, 0, LL, LROOF, -.1)
        for u, z in ((.55, 13.1), (2.65, 13.1), (2.75, 10.4), (4.7, 24.1), (4.75, 7.5), (.45, 7.55), (1.9, 5.9 + 2.0), (5.8, 7.8), (7.1, 7.2), (4.9, 4.4), (4.55, 26.0 - 2.1)): ac(G, u, z)
        dish(G, 1.3, 14.0, r=.36); dish(G, 1.3, 11.2, r=.45); dish(G, 4.0, 5.9, r=.25); G.run(0, LL, 4.0, A([(0, 0), (.08, .02), (.10, .08), (.0, .12)]), 'Conc', drip=1.)
        for a, b in ((.32, 1.68), (6.33, 7.63)): G.bar(a, 2.95, b, 3.9, -.05, .03, 'SheetBrown' if a < 1 else 'SignOrange', 0)
        for k in range(3): G.bar(ux[k] - .68, zt[1] - 2.28, ux[k] + .68, zt[1] - 1.55, .0, .05, 'SignDark', .004)
        # tunnel through the block, 11.9 m, open to the courtyard
        D = -11.85
        def tun(u0, u1, h, d0, d1): G.add([(u0, 0, d0), (u0, h, d0), (u0, h, d1), (u0, 0, d1), (u1, 0, d0), (u1, h, d0), (u1, h, d1), (u1, 0, d1)], [[[0, 3, 2, 1], [4, 5, 6, 7], [1, 2, 6, 5]]], 'PassPaint'); G.add([(u0, .03, d0), (u1, .03, d0), (u1, .03, d1), (u0, .03, d1)], [[[0, 1, 2, 3]]], 'Paving')
        tun(2.32, 5.64, 3.92, -.45, D); tun(.32, 1.68, 2.95, -.45, D); tun(6.33, 7.63, 2.95, -.45, -6.); G.bar(6.33, 0, 7.63, 2.95, -6.1, -6., 'Dark', 0); G.bar(6.55, .05, 7.4, 2.15, -6., -5.95, 'Brown')
        for d in (-3., -6., -9.): [G.bar(a, 0, b, 3.92, d - .2, d + .2, 'PassPaint') for a, b in ((2.32, 2.62), (5.34, 5.64))]; G.bar(2.32, 3.55, 5.64, 3.92, d - .2, d + .2, 'PassPaint')
        for x in np.arange(2.7, 5.3, .14): G.bar(x, .1, x + .025, 2.3, D + .5, D + .53, 'RailDark', 0) if not 3.4 < x < 5.0 else None
        for d in (-1.5, -7.5): G.put(box(.3, .08, .3, .02), 'Lamp', (3.98, 3.86, d))
        [G.bar(a, .0, b, .45, -.44, .02, 'Trav', .008) for a, b in ((0, .3), (1.7, 2.3), (5.66, 6.31), (7.65, LL))]
    # ---------------- long block
    f = S.long; G.use(f); L = f.L; W, ops, ra = [], [], []; pal = ['p', 'p', 'p', 'o', 'p', 'p', 'a', 'pH', 'p', 'o', 'p', 'p', 't', 'p', 'p', 'b']
    fix = {(6, 7): 'bS', (7, 7): 'bS', (3, 5): 'b', (4, 5): 'b', (5, 4): 'b', (0, 4): 't', (0, 2): 'p', (0, 1): 'pH', (1, 1): 'dS', (5, 2): 'pH', (5, 5): 'oh', (2, 7): 'o', (2, 6): 'p', (2, 5): 'p', (2, 4): 'p', (6, 1): 'd'}
    for i, u in enumerate(LW):
        for fl in range(1, 8): o = Op(u, SL[fl], WW, LH, reveal=.18); ops.append(o); W.append((o, fix.get((i, fl), str(r.choice(pal)))))
    for u in LB:
        for fl in range(2, 8): ops.append(Op(u, SL[fl] - .62, 2.62, 2.18, reveal=.62))
        o = Op(u, SL[1], 2.2, LH, reveal=.18); ops.append(o); W.append((o, str(r.choice(['p', 'o']))))
    for z in (12.75, 15.55, 18.35, 21.15, 24.0): ra += hjoint(0, L, z)
    al = sorted([(u, 'w') for u in LW] + [(u, 'b') for u in LB]); jo = [(a[0] + b[0]) / 2 for a, b in zip(al[:-1], al[1:]) if a[1] == b[1] == 'w' and not a[0] < 33.1 < b[0]] + [.17]
    for u in jo: ra += vjoint(u, 9.95, 24.0)
    e = [(u - .80, u + .80) for u in LW] + [(u - 1.45, u + 1.45) for u in LB]; e.sort(); a = .15; cells = []
    for p, q in e + [(L - .15, L)]:
        if p - a > .45: cells.append((a, p - .12))
        a = q + .12
    for p, q in cells: ra += [(rect(p, z0, q, z1), -.05) for z0, z1 in ((7.84, 9.55), (7.02, 7.70), (5.09, 6.88), (4.30, 4.95))]
    for p, q in e: ra += [(rect(p, z0, q, z1), -.05) for z0, z1 in ((7.02, 7.70), (4.30, 4.95))]
    G.wall((0, 4.15, L, 24.75), ops, 'Wall', raised=ra, back=-.62); [window(G, o, c) for o, c in W]; G.run(0, L, 9.75, A([(0, 0), (.05, .02), (.05, .09), (0, .12)]), 'Wall', drip=.6); G.run(0, L, 4.10, A([(-.05, 0), (.12, .01), (.14, .06), (.14, .12), (0, .17)]), 'Conc', drip=1.)
    G.run(0, L, 24.72, A([(0, 0), (.05, 0), (.06, .06), (.38, .12), (.42, .14), (.42, .11), (.48, .16), (.48, .42), (.51, .44), (.51, .5), (0, .53)]), 'Conc', drip=1.); f.drip(0, L, 24.7, .8, .6)
    enc = {(0, 7): dict(mat='OldWhite', panes=7), (3, 6): dict(mat='PVC', panes=4), (5, 5): dict(mat='Zinc', panes=5), (6, 6): dict(mat='PVC', panes=4, transom=.6)}
    for i, u in enumerate(LB):
        for fl in range(2, 8):
            z = SL[fl] - .62; op = Op(u, z + .05, 2.25, 2.02, reveal=.12)
            with G.at(0, 0, -.62): G.wall((u - 1.33, z - .05, u + 1.33, z + 2.24), [op], 'Wall', back=-.3); frenchwin(G, op, str(r.choice(['p', 'o', 'p', 'b', 'p', 'pS'])), 3)
            G.add([(u - 1.31, z + .012, -.62), (u + 1.31, z + .012, -.62), (u + 1.31, z + .012, 0), (u - 1.31, z + .012, 0)], [[[3, 2, 1, 0]]], 'Conc'); wedge(G, u - 1.72, u + 1.72, z + .02, 0, 1.0, .26, .12); parapet(G, u - 1.72, u + 1.72, z + .02, 1.0, .74, rmat=str(r.choice(['RailDark', 'RailGrey', 'RailWhite']))); [f.drip(x - .15, x + .15, z + .8, 1.8, .9) for x in (u - 1.45, u + 1.45)]
            if (i, fl) in enc: glazed(G, u - 1.68, u + 1.68, z + .77, z + 2.25, .97, **enc[i, fl])
    AC = [(1.4, 7), (4.9, 7), (11.0, 7.4), (24.6, 7), (1.6, 6), (10.8, 6), (13.4, 6), (18.0, 6.5), (25.6, 6), (1.7, 5), (5.9, 5.5), (12.4, 5.3), (18.1, 5.4), (25.3, 5), (26.9, 5.3), (2.0, 4), (8.9, 4.5), (19.0, 4), (25.4, 4), (29.95, 4.5), (29.95, 4.2), (25.4, 3), (30.2, 3.7), (1.9, 2), (26.0, 2), (.8, 1.2), (22.6, 1), (35.9, 7.6), (35.9, 7.3), (35.9, 6.4), (43.3, 6), (35.9, 5.4), (35.9, 4.5), (43.2, 5), (46.5, 6), (47.4, 7.4), (47.4, 5.5), (43.8, 4), (50.7, 4.6), (50.7, 4.3), (52.3, 3), (56.1, 5.5), (59.3, 7.4), (59.3, 6.5), (59.2, 4.3), (59.3, 2.3), (63.0, 7), (63.0, 6), (63.0, 5), (63.0, 4), (63.0, 3), (70.6, 7.6), (70.7, 6.6), (71.3, 3), (72.2, 3), (56.2, 2.2), (49.8, 1.2)]
    for u, k in AC: i = int(k); t = k - i; z = SL[i] - .55 + (0 if t < .05 else t * 2.4); ac(G, u, z, hose=None if r.random() < .6 else (r.choice([-1, 1]) * 1.1, 1.3))
    dish(G, 1.0, 20.0, r=.40); dish(G, 71.0, 17.3, r=.26); G.downpipe(33.1, 4.3, 24.6, .1, .06); f.drip(33.0, 33.25, 24., 8., .7)
    # set-back storey with its different owners' colours, terrace floor, balustrade, roof canopies
    n = -1.7; G.add([(0, 25.24, n), (L, 25.24, n), (L, 25.24, 0), (0, 25.24, 0)], [[[3, 2, 1, 0]]], 'Bitumen')
    seg = [(0, 12.2, 'PaintBlue', [2.6, 5.7, 8.9, 11.4]), (12.2, 21.7, 'PaintOchre', [14.6, 16.8, 19.8]), (21.7, 33.1, 'PaintOchre', []), (33.1, 43.0, 'PaintOchre', []), (43.0, 66.0, 'PaintOchre', [44.3, 47.3, 50.0, 52.7, 56.0, 58.7, 61.4, 64.2]), (66.0, L, 'PaintBlue', [])]
    with G.at(0, 0, n):
        for a, b, m, w in seg: o = [Op(u, 25.30, 2.0 if u in (8.9, 50.0, 58.7) else 1.25, 1.02, reveal=.12) for u in w]; G.wall((a, 25.2, b, LROOF), o, m, back=-.3); [window(G, q, 'px' if r.random() < .8 else 'dx', ring=False, sill=False) for q in o]
        G.run(0, L, 26.86, A([(0, 0), (.10, .02), (.12, .1), (.12, .18), (0, .2)]), 'Conc', drip=1.); fence(G, 0, L, LROOF + .04, -.05)
        [ac(G, u, z) for u, z in ((4.2, 26.3), (12.1 - .9, 26.2), (12.1 - .9, 26.8), (45.7, 26.3), (53.9, 26.3), (56.9, 26.3), (61.0, 26.3), (19.4, 26.0))]
    G.add([(12.4, 26.25, -.35), (21.5, 26.25, -.35), (21.5, 26.62, n), (12.4, 26.62, n)], [[[0, 1, 2, 3], [3, 2, 1, 0]]], 'SheetBrown'); [G.bar(x - .03, 25.25, x + .03, 26.3, -.42, -.36, 'IronRust', 0) for x in np.arange(12.5, 21.6, 1.5)]
    glazed(G, 21.8, 32.9, 25.25, 26.6, -.25, 'OldWhite', panes=14, n0=n, side=2, roof='SheetWhite'); glazed(G, 33.3, 42.8, 25.25, 26.55, -.2, 'PVC', panes=9, n0=n, side=2, roof='SheetWhite'); glazed(G, 66.2, 68.6, 25.25, 26.75, -.15, 'PVC', panes=3, n0=n, side=2); glazed(G, 71.0, L - .1, 25.25, 26.75, -.15, 'PVC', panes=4, n0=n, side=2)
    for x in np.arange(.05, 12.0, 1.5): G.bar(x, 25.24, x + 1.45, 25.95, .30, .315, 'RailGlass', 0)
    for a, b in ((-1.5, 7.0), (18.0, 26.4), (40.4, 48.4), (59.3, 67.2)):
        G.add(*extrude([(-6.6, 28.55), (-3.0, 28.3), (-3.0, 28.42), (-6.6, 28.67)], a, b, 'u'), 'Timber'); [G.bar(x - .05, 28.12, x + .05, 28.3, -6.4, -3.1, 'Timber', 0) for x in np.arange(a + .2, b, .6)]; [G.bar(x - .08, LROOF, x + .08, 28.35, q, q + .16, 'Conc', 0) for x in np.linspace(a + .4, b - .4, 4) for q in (-6.2, -3.6)]; G.bar(a + 1.2, LROOF, b - 1.2, 28.3, -6.6, -5.4, 'PaintOchre', 0)
    for u in (13.6, 31.2, 54.5): G.bar(u, LROOF, u + 1.7, 28.0, -5.2, -4.2, 'Conc', .01); G.bar(u - .15, 28.0, u + 1.85, 28.1, -5.35, -4.05, 'Conc', .01)
    # ground floor: stone piers and very different shop fronts, all signs blank
    sh = [(3.65, 10.3, 'glass', 'ShopWhite'), (10.7, 16.9, 'glass', 'ShopWhite'), (17.1, 18.6, 'dark', 'SignDark'), (18.85, 20.9, 'glass', None), (21.6, 23.35, 'door', 'SignDark'), (24.3, 28.7, 'glass', 'SignDark'), (28.9, 33.0, 'door', 'SignDark'), (34.0, 38.4, 'glass', 'ShopWhite'), (38.7, 43.2, 'door', 'ShopWhite'), (43.6, 45.6, 'dark', None), (46.7, 52.0, 'glass', 'ShopWhite'), (52.5, 57.8, 'door', 'SignWhite'), (58.1, 63.9, 'glass', 'SignTeal'), (64.4, 68.8, 'door', 'SignGreen'), (70.2, 72.7, 'dark', 'SignGreen')]
    ops = [Op((a + b) / 2, 0, b - a, 3.2, reveal=.12) for a, b, *_ in sh]; o0 = Op(1.95, 2.55, 1.75, 1.15, reveal=.15); G.wall((0, 0, L, 4.12), ops + [o0], 'Trav', back=-.3); G.window(o0, 'Steel', leaves=1, curtain='none')
    for a, b, k, s in sh:
        shop(G, a, b, k, 3.2)
        if s: G.sign_band(a - .1, b + .1, 3.12, 4.02, .16 if s != 'ShopWhite' else .3, s, edge=s)
        if s == 'ShopWhite': [G.bar(x - .13, 0, x + .13, 3.2, 0, .3, s, .01) for x in (a, b)]; G.bar(a, 0, b, .3, .0, .3, s, .01)
        if s == 'SignDark': [G.bar(x - .1, 0, x + .1, 3.2, 0, .1, s, .01) for x in (a, b)]
        for q in np.arange(a + .6, b - .3, 1.1):
            if k == 'glass': G.put(lathe([(0, .45), (.10, .46), (.17, .75), (.13, 1.0), (.19, 1.3), (.06, 1.45), (.075, 1.6), (0, 1.72)], 9), str(r.choice(['GoodsRed', 'GoodsBlue', 'SignWhite', 'SignTeal', 'Goods', 'RailGreen'])), (q, .1, -.6)); G.put(box(.03, .45, .03), 'Steel', (q, .35, -.6))
    for a, b in ((20.95, 21.5), (23.4, 24.2), (45.7, 46.6), (68.9, 70.1), (72.75, L - .02)): [G.bar(a + .02, z, b - .02, z + .36, 0, .03, 'GraniteGrey', .008) for z in np.arange(.05, 3.9, .385)]
    G.awning(52.4, 57.9, 3.1, .5, 1.7, .25, 'Tarp'); G.bar(23.55, 2.05, 23.95, 2.35, .03, .05, 'GoodsBlue', 0); ac(G, 20.6 + .65, 3.35)
    for u, z, w, h, c, b in ((1.9, .4, 2.8, 1.4, 'InkSilver', .11), (1.6, .5, 2.4, 1.1, 'InkBlack', .05), (2.6, 1.6, 1.1, .5, 'InkBlue', .03), (.75, 1.7, .8, .5, 'InkRed', .03), (46.15, .8, .7, .8, 'InkBlack', .03), (69.5, .7, .9, 1.1, 'InkBlack', .03)): tag(G, u, z, w, h, .032 if u > 40 else .004, c, b)
    f = S.end; G.use(f); ops = [Op(u, SL[k], WW, LH, reveal=.18) for u in (3.2, 9.4) for k in range(1, 8)]; G.wall((0, 0, f.L, LROOF), ops, 'Wall', back=-.3); [window(G, o, str(r.choice(['p', 'o', 'pH', 'p']))) for o in ops]
    return G
# ================================================================== 4. courtyard walls and roofs, seen from above and through the passage only
C9 = [(0, -40.8), (.91, -40.43), (-2.2, -31), (-4.34, -31.67), (-5.63, -27.91), (-3.57, -27.13), (-6.78, -18.08), (-7.34, -12.87), (-8.19, -8.71), (-3.54, -2.38), (.03, 4.46), (-1.82, 5.07), (-.68, 8.4), (7.41, 8.42), (7.42, 6.86), (15.89, 7.1), (15.86, 8.19)]
C32 = [(47.38, -134.89), (44.03, -125.48), (15.84, -45.92), (7.81, -48.89), (9.21, -52.93), (4.75, -54.59)]
def rear():
    G = K.Geo('no9_magheru32_rear', B0([317347463, 317347462], ORG32), seed=41); S = Site(ORG32); r = G.rng
    def plain(a, b, z1, z0=0., pitch=3.1, first=1.6, fp=2.74, s0=2.0, holes=()):
        f = frame(a, b, 'r%d' % len(G.C), ORG32); G.use(f); L = f.L; k = max(0, int((L - 1.2) // pitch)); ops = []
        for u in (np.arange(k) - (k - 1) / 2) * pitch + L / 2:
            for z in np.arange(s0, z1 - 1.9, fp):
                if z > z0 + .3 and not any(h[0] < u < h[1] and z < h[2] for h in holes): ops.append(Op(u, z, 1.3, 1.5, reveal=.16))
        hs = [Op((h[0] + h[1]) / 2, 0, h[1] - h[0], h[2], reveal=.3) for h in holes]; G.wall((0, z0, L, z1), ops + hs, 'Wall', back=-.25)
        for o in ops: G.window(o, str(r.choice(['PVC', 'PVC', 'OldWhite', 'Brown'])), bars=(1, 1), curtain=str(r.choice(['none', 'blind', 'none'])), dirty=.3, depth=1.); G.F.drip(o.u - .7, o.u + .7, o.z, 1.2, .8)
        G.run(0, L, z1 - .02, A([(-.25, 0), (.06, 0), (.06, .05), (-.25, .07)]), 'Zinc', drip=.6)
        if L > 5: G.downpipe(.4, .2, z1 - .1, .1, .06)
        for _ in range(int(L / 5)): ac(G, r.uniform(1, L - 1), r.uniform(4, z1 - 3))
    P9 = [tuple(PR), C32[-1]] + C9
    for a, b in zip(P9[:-1], P9[1:]): plain(a, b, ROOF)
    link = PR + LD * 3.98 + A(LN) * -12.6; d = unit(A(C32[2]) - A(C32[1])); t = float((link - A(C32[1])) @ d)
    for a, b in zip(C32[:-1], C32[1:]): plain(a, b, LROOF, fp=2.78, holes=[(t - 1.66, t + 1.66, 3.9), (t + 1.95, t + 3.4, 2.95)] if a == C32[1] else ())
    ea = C9[-1]; plain(ea, tuple(PE), 23.95); u = unit(PB - PE) * 1.9; plain(tuple(A(ea) + u), tuple(PE + u + S.dac.nrm * NA), ROOF, 23.9, s0=26.8); plain((25.85, 8.47), (24.95, 20.42), 23.0, s0=4.5); plain((15.88, 8.17), (25.85, 8.47), 23.0)
    # roofs
    pt = lambda f, u, n: f.o + f.d * u + f.nrm * n + ORG32; arc = lambda n: [tuple(S.arc.world(A([[u, 0, n]]))[0, :2] + ORG32) for u in np.linspace(0, LARC, 17)]
    body = [tuple(PE), tuple(PB), tuple(P1)] + arc(0) + [tuple(P2), tuple(PA), tuple(PS), tuple(PR)] + P9[1:]; roofpoly(G, body, 23.93)
    ub, ua, us = meet(S.dac, NA, S.pb, -.5), meet(S.pa, -.5, S.mag, NA), meet(S.mag, NA, S.ret, -1.0)
    top = [tuple(pt(S.dac, 1.9, NA)), tuple(pt(S.dac, ub[0], NA)), tuple(pt(S.pb, WP, -.5))] + arc(-.5) + [tuple(pt(S.pa, 0, -.5)), tuple(pt(S.mag, ua[1], NA)), tuple(pt(S.mag, us[0], NA)), tuple(pt(S.ret, 14.1, -1.0))] + P9[1:-1] + [tuple(A(ea) + u)]; roofpoly(G, top, ROOF - .02)
    lo = [tuple(PR + LN * -.6), tuple(PR + LD * LL + LN * -.6), tuple(PR + LD * LL + LN * -1.7), tuple(LEND + LN * -1.7)] + C32; roofpoly(G, lo, LROOF); roofpoly(G, [tuple(PE), ea, (25.85, 8.47), (24.95, 18.9), (15.5, 18.9)], 22.98)
    # stair heads, vents and aerials
    W = K.WORLD; G.use(W())
    def hut(x, y, w, d, z, h, turn=0., mat='PaintOchre'):
        x, y = A([x, y]) - ORG32
        with G.at(x, z, -y, ('z', turn)): G.put(box(w, h, d, .01), mat, (0, h / 2, 0)); G.put(box(w + .3, .12, d + .3, .01), 'Concrete', (0, h + .05, 0))
    G.F.name = 'world'
    for q in ((-14, -20, 5, 4, ROOF, 2.4, 70), (-9.5, -36, 4.5, 4, ROOF, 2.4, 70), (-2.5, -52, 4.5, 4, ROOF, 2.3, 70), (6, 13, 5, 4, ROOF, 2.4, 0), (-10.5, 2, 4, 3.5, ROOF, 2.4, 40), (24, -78, 4, 3.5, LROOF, 2.2, 70), (33, -104, 4, 3.5, LROOF, 2.2, 70), (41, -128, 4, 3.5, LROOF, 2.2, 70)): hut(*q)
    for x, y, z in ((-16, -14, ROOF), (-11, -29, ROOF), (-5, -44, ROOF), (-1, -57, ROOF), (3, 12, ROOF), (11, 13.5, ROOF), (20, -64, LROOF), (28, -90, LROOF), (36, -114, LROOF)): hut(x, y, 1.5, .8, z, 1.3, 20, 'Concrete'); a = A([x + 1.6, y]) - ORG32; G.tube([(a[0], z, -a[1]), (a[0], z + 3.6, -a[1])], .02, 'Zinc', 5); [G.tube([(a[0] - w, z + h, -a[1]), (a[0] + w, z + h, -a[1])], .008, 'Zinc', 4) for w, h in ((.55, 3.5), (.45, 3.25), (.35, 3.0))]
    return G
NAMES = dict(square='no9_magheru32_square', boulevard='no9_magheru32_boulevard', long='no9_magheru32_long', rear='no9_magheru32_rear')
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['all']
    for k in NAMES if 'all' in a else [x for x in a if x in NAMES]:
        K.clear(); materials(); finishes(*{'square': ((8192, 4096), (8192, 1024), (8192, 2048)), 'boulevard': ((8192, 4096), (8192, 1024), (8192, 2048)), 'long': ((8192, 4096), (8192, 1024), (8192, 4096)), 'rear': ((8192, 4096), 2048, 2048)}[k], **({'wall': (.73, .665, .55)} if k == 'long' else {}))
        K.finish('LinkWall', 'render_smooth', (.62, .56, .47), flake=.004, brick=0, under=(.5, .46, .4), soot=.5, streaks=1.2, plinth=.4, patches=.5, crack=.2, dirt=(.22, .20, .17), atlas=(2048, 4096), normal=False, seed=15, macro=1.5)
        K.finish('White', 'render_smooth', (.83, .80, .72), soot=.24, streaks=.9, plinth=0, patches=.6, crack=.3, dirt=(.25, .23, .20), atlas=2048, normal=False, seed=7)
        G = dict(square=square, boulevard=boulevard, long=long_, rear=rear)[k](); p = os.path.join(os.environ.get('NO9_OUT', OUT), NAMES[k] + '.glb'); G.export(p); K.check(p) if 'check' in a else None
