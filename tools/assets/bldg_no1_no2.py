"""Piata Romana 1 (Casa Nicolae Petrascu, OSM way 459100709), its iron fence, the villa at no. 2, its forecourt and gate, and the concrete passage gate.
Run:   Blender -b -P tools/assets/bldg_no1_no2.py -- [house] [fence] [villa] [court] [passage] [check] [json]
Units are metres, axes parallel to the project frame, origin = bounding-box centre of each outline at ground level.
Photos were only measured (camera positions solved from ten photos); no photo pixels are used.
Facade frames: u along the wall (left to right from the street), z up, n outwards."""
import sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bldg_kit as K
from bldg_kit import Op, Frame, A, rect, circle, arc_path, spiral, tube, lathe, box, merge, moved, extrude, profile, architrave, loft, TAU
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); OUT = os.environ.get('NO1_OUT', os.path.join(ROOT, 'import', 'buildings'))
unit = lambda v: A(v) / np.hypot(*v)

# ------------------------------------------------------------------ site (project metres)
# The mapped outline follows the roof edge; the walls below it come from the photo survey: 11.1 m on the street, 7.0 + 5.4 m on the square with a slight inward bend.
S1, C1, BEND, N1, W1, SW = (-82.70, -17.94), (-80.80, -7.00), (-87.27, -4.33), (-91.75, -1.32), (-96.84, -10.85), (-96.40, -17.90)
HOUSE = [S1, C1, BEND, N1, W1, SW]
dB = unit(A(N1) - BEND); nB = A([dB[1], -dB[0]]); dE = unit(A(C1) - S1); nE = A([dE[1], -dE[0]]); dA = unit(A(BEND) - C1); nA = A([dA[1], -dA[0]])
WING_L, WING_D = 4.2, 10.8                                    # low side wing: street front, depth
EAVE, ZW, ZL, ZE = 1.35, 11.30, 10.90, 11.16                   # eaves overhang, top of the walls, lower and upper edge of the eaves (solved from six photos)
VF = A([-100.30, -10.30]); dV = A([-.883, .469]) / np.hypot(.883, .469); nV = A([dV[1], -dV[0]]); VW, VD = 9.30, 9.60       # villa: front-left corner, front direction, width, depth
VILLA = [VF, VF - nV * VD, VF - nV * VD + dV * VW, VF + dV * VW][::-1]
GS = 14.35                                                    # gate centre along side B: banner at 898 px and tall post at 967 px in the square photo
GATE = A(BEND) + dB * GS + nB * 3.4                         # middle of the forecourt gate, square with side B of no. 1

def seg(n, a, b): a, b = A(a), A(b); return Frame(a, b - a, np.hypot(*(b - a)), n)

# ------------------------------------------------------------------ materials
def materials():
    K.default_materials(); m, f = K.material, K.finish
    w = dict(under=(.590, .550, .475), soot=.42, streaks=.95, plinth=1.5, damp=.38, crack=.40, macro=1.5)
    f('Wall', 'render_smooth', (.690, .622, .505), flake=.10, brick=0, patches=1.2, seed=11, atlas=(8192, 4096), **{**w, 'under': (.785, .680, .495)}); f('WallB', 'render_smooth', (.690, .625, .510), flake=.10, brick=.03, patches=1.2, seed=17, atlas=(4096, 4096), **w)
    f('WallA', 'render_smooth', (.683, .610, .490), flake=.20, brick=0, patches=1.2, seed=19, atlas=(4096, 4096), **{**w, 'under': (.768, .672, .500)})
    f('Trim', 'limestone', (.600, .555, .480), flake=.13, brick=0, under=(.74, .70, .61), soot=.50, streaks=.85, plinth=.7, damp=.4, crack=.25, seed=12, atlas=4096)
    f('Stone', 'concrete', (.57, .535, .465), soot=.5, streaks=.5, plinth=.5, crack=.3, seed=13, atlas=2048)
    f('WallC', 'render_smooth', (.545, .490, .420), flake=.17, brick=0, patches=.6, seed=23, atlas=4096, **{**w, 'under': (.765, .705, .590), 'streaks': 1.})
    m('RoofBrown', 'metal_grey', (.350, .275, .225), res=2048); m('RoofGreen', 'metal_grey', (.335, .345, .265), res=1024); m('RoofOlive', 'metal_grey', (.335, .295, .215), res=1024); m('RoofWing', 'metal_rust', (.40, .315, .265), res=2048)
    m('Timber', 'wood_paint', (.135, .108, .090)); m('Undercoat', 'render_coarse', (.635, .590, .505), res=2048, nk=2.0); m('FrameOld', 'wood_paint', (.37, .30, .245)); m('FramePale', 'wood_paint', (.66, .64, .60)); m('FrameSteel', color=(.40, .385, .355), rough=.55, metal=.2); m('DoorGrey', 'wood_paint', (.56, .56, .54)); m('DoorIron', color=(.42, .42, .40), rough=.5, metal=.3)
    m('Zinc', 'metal_grey', (.47, .49, .50), res=512); m('Iron', color=(.050, .053, .062), rough=.52, metal=.25); m('BrickOld', 'brick', (.42, .25, .19)); m('CopingDark', 'metal_grey', (.27, .23, .21), res=512)
    m('RoomDeep', color=(.17, .16, .145), rough=.95); m('PlateBlue', color=(.12, .16, .42), rough=.35); m('BoxDark', color=(.075, .08, .095), rough=.45, metal=.2); m('RustPlate', color=(.27, .19, .16), rough=.8); m('White', color=(.86, .86, .84), rough=.4); m('Soil', color=(.25, .25, .16), rough=1.)
    m('Glass_Lantern', color=(.75, .72, .62), rough=.2, alpha=.45, two=True)

# ------------------------------------------------------------------ small sculpted parts
_LOBE = lathe([(0, -1), (.6, -.75), (1, -.1), (.8, .55), (0, 1)], 9)
def palmette(G, u, z, s=1., n=0., mat='Trim'):
    """Fan ornament on two flat necking bands; 0.42 m high at s = 1. z = foot."""
    with G.at(u, z, n, None, s):
        G.bar(-.11, 0, .11, .035, 0, .10, mat); G.bar(-.14, .035, .14, .075, 0, .13, mat); G.bar(-.10, .075, .10, .10, 0, .09, mat)
        G.put(lathe([(0, 0), (.125, 0), (.118, .030), (.06, .050), (0, .055)], 22), mat, (0, .215, .0), ('u', 90))
        for a, l, w in ((-82, .150, .040), (-49, .162, .044), (-17, .170, .043), (17, .170, .043), (49, .162, .044), (82, .150, .040)):
            b = math.radians(a); G.put(_LOBE, mat, (math.sin(b) * l * .56, .200 + math.cos(b) * l * .56, .048), ('n', -a), (w, l * .50, .042)); G.put(_LOBE, mat, (math.sin(b) * l * .90, .200 + math.cos(b) * l * .90, .055), None, (.034, .034, .036))
        for sg in (-1, 1): G.tube([(sg * p[0], p[1], .055) for p in spiral(.125, .135, .042, .010, -90, 1.2, 16)], .015, mat, 6)
        G.put(_LOBE, mat, (0, .150, .075), None, (.040, .060, .03))
def leaf_corbel(G, u, z0, z1, w, d, mat='Trim'):
    """Pendant carved leaf bracket: tapering bowl with leaf ribs."""
    t = np.linspace(0, 1, 9); R = [[(u + w / 2 * (.12 + .88 * x ** .55) * math.sin(a), z0 + (z1 - z0) * x, d * (.12 + .88 * x ** .55) * math.cos(a) * (1 + .10 * math.cos(a * 7))) for a in np.radians(np.linspace(-90, 90, 29))] for x in t]
    V, F = loft(R, closed=False, caps=False); G.add(V, K._flip(F), mat); G.bar(u - w * .56, z1, u + w * .56, z1 + .07, 0, d * 1.12, mat); G.put(_LOBE, mat, (u, z0 - .01, d * .10), None, (.05, .06, .05))
def pend(G, u, z, w=.26, d=.20, h=.34, mat='Trim'):
    """Small corbel under a hood moulding."""
    G.bar(u - w / 2, z - .07, u + w / 2, z, 0, d, mat, .01); G.bar(u - w * .42, z - .13, u + w * .42, z - .07, 0, d * .84, mat, .008)
    G.put(loft([[(-w * .38 * k, -h * t, 0), (w * .38 * k, -h * t, 0), (w * .38 * k, -h * t, d * .74 * k + .01), (-w * .38 * k, -h * t, d * .74 * k + .01)] for t, k in ((1, .16), (.86, .42), (.66, .72), (.40, 1.))]), mat, (u, z, 0))
def colonnette(G, u, z0, z1, r=.075, n=0., mat='Trim'):
    with G.at(0, 0, n):
        t = np.linspace(0, 1, 7); G.put(lathe(np.r_[[(r * 1.5, 0), (r * 1.5, .05), (r * 1.25, .07), (r * 1.32, .10), (r * 1.02, .13)], np.c_[r * (1 - .10 * t), .13 + (z1 - z0 - .36) * t], [(r * 1.15, z1 - z0 - .215), (r * 1.15, z1 - z0 - .185), (r * .92, z1 - z0 - .17), (r * .95, z1 - z0 - .13), (r * 1.45, z1 - z0 - .10)]], 18), mat, (u, z0, 0))
        G.bar(u - r * 1.7, z1 - .10, u + r * 1.7, z1, -r * 1.6, r * 1.75, mat, .01); G.bar(u - r * 1.7, z0 - .06, u + r * 1.7, z0, -r * 1.6, r * 1.75, mat, .01)

HOODIN = A([(0, 0), (0, .045), (.03, .065), (.06, .065), (.075, .085), (.12, .085), (.135, .05), (.15, .05), (.15, 0)])
HOODOUT = A([(0, 0), (0, .05), (.03, .07), (.055, .07), (.065, .045), (.085, .045), (.095, .095), (.12, .115), (.155, .115), (.175, .075), (.20, .075), (.22, .05), (.22, 0)])
def keel(u, z, r, h, k=14):
    """Keel arch: round to about 50 degrees, then an S-curve into a slender upright neck (right springing over the tip to the left one)."""
    a = np.radians(np.linspace(0, 57, k)); R = np.c_[r * np.cos(a), r * np.sin(a)]; p0 = R[-1]; tg = A([-math.sin(a[-1]), math.cos(a[-1])]); g = h - p0[1]; p1 = p0 + tg * g * .58; p3 = A([.045 * r, h]); p2 = p3 - [-.015 * r, g * .74]; s = np.linspace(0, 1, k + 4)[1:, None]
    R = np.r_[R, p0 * (1 - s) ** 3 + 3 * p1 * s * (1 - s) ** 2 + 3 * p2 * s * s * (1 - s) + p3 * s ** 3]; return np.r_[R, (R * [-1, 1])[::-1]] + [u, z]
def arch_bay(G, u, imp=(True, True), sill=True, z0=2.13, spring=3.83, w=1.38, tip=5.46, reveal=.42):
    """Mouldings of one round-arched ground-floor window with its keel-shaped hood; returns the opening."""
    r = w / 2; op = Op(u, z0, w, spring - z0 + r, 'arch', reveal=reveal); G.sweep(arc_path(u, spring, 2 * (r + .04), r + .04, 30), HOODIN); G.sweep(keel(u, spring, 1.0, tip - spring), HOODOUT); palmette(G, u, tip - .02, 1.22)
    if sill: G.sill(op, .13, .10, .10); G.sweep(rect(u - .62, z0 - .62, u + .62, z0 - .16), [(-.05, 0), (-.05, .025), (0, .035), (.03, .035), (.03, 0)], closed=True)
    for sg in (-1, 1): colonnette(G, u + sg * (r + .20), z0 + .12, spring - .33, .072, -.04)
    return op
def impost(G, u0, u1, z=3.83):
    G.run(u0, u1, z - .15, [(0, 0), (.05, .01), (.06, .05), (.11, .09), (.13, .10), (.13, .15), (0, .15)], ends=('return', 'return'), drip=.5)
def arch_grid(G, op, mat='FrameSteel'):
    """Steel glazing: two arched leaves, an outer strip with rings, small four-leaf clasps on the crossings."""
    G.window(op, mat, leaves=2, bars=(2, 4), frame=.035, leaf=.03, bar=.016, dirty=.0, curtain='none', depth=1.6, room=False); room_dark(G, op); n = -op.reveal + .085; r = op.w / 2; ri = r - .20; zs = op.spring
    p = np.r_[[(op.u + ri, op.z + .03)], arc_path(op.u, zs, 2 * ri, ri, 22), [(op.u - ri, op.z + .03)]]; G.sweep(p, [(-.015, n - .03), (-.015, n), (.015, n), (.015, n - .03)], mat)
    ring = tube(np.c_[circle(0, 0, .062, 16), np.zeros(16)], 0, closed=True, wh=(.014, .02)); at = [(op.u + sg * (r - .115), op.z + z, n) for sg in (-1, 1) for z in (.75, 1.28, 1.75)] + [(op.u + (r - .115) * math.cos(a), zs + (r - .115) * math.sin(a), n) for a in np.radians((38, 90, 142))]; G.put(ring, mat, at)
    clasp = merge(*[moved(_LOBE, (.026 * sx, .030 * sz, 0), None, (.013, .024, .009)) for sx in (-1, 1) for sz in (-1, 1)] + [moved(_LOBE, (0, 0, .004), None, (.012, .012, .012))]); G.put(clasp, mat, [(op.u + sg * .245, op.z + z, n - .01) for sg in (-1, 1) for z in (.60, 1.15, 1.70)])
def room_dark(G, op, d=1.7):
    """Unlit ground-floor room: a dark shallow box with one pale curtain edge."""
    nb = -op.reveal; a, b = op.poly.min(0) - .02, op.poly.max(0) + .02; V = A([(x, z, n) for n in (nb, nb - d) for x, z in ((a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1]))]); G.add(V, [[[4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [0, 4, 7, 3], [1, 2, 6, 5]]], 'RoomDeep')
def wavy(op_u, z, a): return [(op_u + a, z), (op_u + a - .02, z + .09), (op_u + a * .72, z + .155), (op_u + a * .45, z + .165), (op_u + a * .30, z + .13), (op_u + a * .16, z + .165), (op_u, z + .12), (op_u - a * .16, z + .165), (op_u - a * .30, z + .13), (op_u - a * .45, z + .165), (op_u - a * .72, z + .155), (op_u - a + .02, z + .09), (op_u - a, z)]
def casement(G, u, z0=7.35, h=1.70, w=.98, mat='FrameOld', hood=True, bars=(2, 4), reveal=.26, **kw):
    """First-floor window: two leaves of 2 x 4 panes, scalloped lintel, stepped 'eared' hood."""
    op = Op(u, z0, w, h, pts=[(u - w / 2, z0), (u + w / 2, z0)] + [(x, zz) for x, zz in wavy(u, z0 + h, w / 2)], reveal=reveal); jo = Op(u, z0, w, h, reveal=reveal); G.window(jo, mat, bars=bars, frame=.05, leaf=.045, bar=.028, dirty=.12, **kw); G.bar(u - w / 2, z0 + h, u + w / 2, z0 + h + .2, -reveal - .03, -reveal + .05, 'Trim')
    G.sweep(wavy(u, z0 + h, w / 2 + .005), [(0, 0), (0, .035), (.035, .055), (.06, .03), (.06, 0)]); G.sill(op, .12, .10, .13)
    if hood:
        a, b, e = .74, .40, z0 + h + .02; p = [(u + a - .10, e), (u + a, e), (u + a, e + .55), (u + b, e + .55), (u + b, e + .84), (u - b, e + .84), (u - b, e + .55), (u - a, e + .55), (u - a, e), (u - a + .10, e)]
        G.sweep(p, [(-.06, 0), (-.06, .035), (-.03, .05), (.0, .05), (.015, .075), (.055, .075), (.065, .03), (.065, 0)])
    return op
def lozenge(G, u, z):
    """Carved lozenge with corner discs in a sunk octagon (the sinking is cut in the wall)."""
    with G.at(u, z, 0, None, 1.12): _lozenge(G, 0, 0)
def _lozenge(G, u, z):
    G.sweep([(u, z - .30), (u + .30, z), (u, z + .30), (u - .30, z)], [(-.05, -.05), (-.05, .0), (-.02, .015), (0, .015), (.02, .035), (.05, .035), (.06, -.05)], closed=True)
    d = merge(moved(lathe([(0, 0), (.062, 0), (.062, .06), (.045, .075), (.03, .055), (0, .06)], 18), rot=('u', 90))); G.put(d, 'Trim', [(u, z - .39, -.05), (u + .39, z, -.05), (u, z + .39, -.05), (u - .39, z, -.05)])
    G.rosette(u, z, .15, -.05, 8)
    for a in range(4): b = math.radians(90 * a); G.put(_LOBE, 'Trim', (u + .19 * math.sin(b), z + .19 * math.cos(b), -.04), ('n', -90 * a), (.035, .07, .03))
OCT = lambda u, z, a=.49, c=.20: A([(u - a + c, z - a), (u + a - c, z - a), (u + a, z - a + c), (u + a, z + a - c), (u + a - c, z + a), (u - a + c, z + a), (u - a, z + a - c), (u - a, z - a + c)])
def frieze(G, u0, u1, phase=0., wavy=True):
    """Wavy stepped moulding, chequer dentils and bed moulding under the eaves."""
    P, per = [], 1.245; k0, k1 = math.floor((u0 - phase) / per), math.ceil((u1 - phase) / per)
    for k in range(k0, k1): b = phase + k * per; P += [(b + x, 10.22 + z) for x, z in [(0, 0), (.13, 0), (.13, .08)] + [(.13 + .985 * t, .08 + .15 * math.sin(math.pi * t) ** .8) for t in np.linspace(.06, .94, 9)] + [(1.115, .08), (1.115, 0)]]
    if not wavy: G.run(u0, u1, 10.20, [(0, 0), (.03, .01), (.05, .04), (.05, .07), (0, .09)], ends=('corner', 'corner'), drip=.3)
    else: P = A(P); P = P[(P[:, 0] > u0 + .02) & (P[:, 0] < u1 - .02)]; P = np.r_[[(u0 + .01, P[0, 1])], P, [(u1 - .01, P[-1, 1])]]; G.sweep(P[::-1], [(-.045, 0), (-.045, .025), (-.01, .04), (.02, .065), (.05, .065), (.06, 0)])
    G.bar(u0, 10.62, u1, 10.655, 0, .06, 'Trim')
    for i, z in enumerate((10.66, 10.755)):
        k = max(2, int((u1 - u0) / .12)); g = (u1 - u0) / k; G.put(box(.060, .085, .05), 'Trim', [(u0 + g * (j + (.25 if i else .75)), z + .045, .025) for j in range(k)])

# ------------------------------------------------------------------ roof as the lower envelope of sloping planes (outline with one inward bend)
def cut(poly, f):
    """Keep the part of a plan polygon where f >= 0."""
    d = [f(p) for p in poly]; o = []
    for i, p in enumerate(poly):
        q, a, b = poly[(i + 1) % len(poly)], d[i], d[(i + 1) % len(poly)]
        if a >= -1e-9: o.append(p)
        if (a > 1e-9 and b < -1e-9) or (a < -1e-9 and b > 1e-9): o.append(p + (q - p) * a / (a - b))
    return o
def roof_height(P, tan):
    e = [unit(b - a) for a, b in zip(P, P[1:])]; hs = [(lambda x, a=a, v=v, t=t: t * float((x - a) @ A([-v[1], v[0]]))) for a, v, t in zip(P, e, tan)]; return hs
def main_roof(G, B):
    p = B.p; f = B.F[:5]; O = []                                   # eaves line: all sides but the party wall
    ln = [(a.o + a.nrm * EAVE, a.d) for a in B.F[:5]] + [(B.F[5].o, B.F[5].d)]
    def x(i, j): (a, d), (b, e) = ln[i], ln[j]; t = np.linalg.solve(np.c_[d, -e], b - a); return a + d * t[0]
    E = [x(5, 0), x(0, 1), x(1, 2), x(2, 3), x(3, 4), x(4, 5)]; hs = roof_height(E, [math.tan(math.radians(a)) for a in (23, 25.5, 25.5, 24, 24)]); Z = ZE; hE, hA, hB, hN, hW = hs; big = [A(v) for v in ((-40, -40), (40, -40), (40, 40), (-40, 40))]; s0 = B.F[5].o; sn = B.F[5].nrm
    for cell, front in ((lambda x: hA(x) - hB(x), hA), (lambda x: hB(x) - hA(x), hB)):
        S = [hE, front, hN, hW]
        for i, h in enumerate(S):
            q = cut(big, cell); q = cut(q, lambda x: -float((x - s0) @ sn)); q = cut(q, h)
            for g in S:
                if g is not h and len(q): q = cut(q, lambda x: g(x) - h(x))
            if len(q) > 2 and abs(K.area2(q)) > .05: G.roof_plane([(*v, Z + h(v)) for v in q], 'RoofBrown', .62, cross=2.2)
    top = lambda v: Z + min(hE(v), max(hA(v), hB(v)), hN(v), hW(v)); return E, top
def rafters(G, f, u0, u1, d, z, gap=.80):
    """Sloping rafter ends with a cut nose; z = lower edge of the eaves board."""
    k = max(1, round((u1 - u0) / gap)); P = [(0, z + .40), (0, z + .22), (d * .66, z + .065), (d * .69, z + .025), (d * .76, z + .015), (d * .79, z + .055), (d * .86, z + .045), (d * .89, z + .015), (d * .93, z + .03), (d * .97, z + .13)]; G.use(f).put(extrude(P, -.06, .06, 'u'), 'Timber', [(u0 + (u1 - u0) * (i + .5) / k, 0, 0) for i in range(k)])

# ------------------------------------------------------------------ corner oriel, in the frame of the corner's bisector (u = 0 on the axis, n = 0 on the corner)
def oriel(G, B):
    c = B.p[1]; n = unit(nE + nA); t = A([-n[1], n[0]]); X = Frame(c, t, 2., 'oriel'); hw, fr = .81, .88
    front = Frame(c + n * fr - t * hw, t, 2 * hw, 'o_front'); back = 1.78; left = Frame(c + n * (fr - back) - t * hw, n, back, 'o_left'); right = Frame(c + n * fr + t * hw, -n, back, 'o_right'); FR = [left, front, right]
    left.m0 = 0; left.m1 = front.m0 = K._bend(left.d, front.d); front.m1 = right.m0 = K._bend(front.d, right.d); right.m1 = 0
    for f, u, w in ((front, hw + .01, .90), (left, back - .80, .86), (right, .80, .86)):
        G.use(f); op = Op(u, 7.62, w, 1.56, pts=[(u - w / 2, 7.62), (u + w / 2, 7.62)] + wavy(u, 9.14, w / 2), reveal=.13); G.wall((0, 6.90, f.L, ZW), [op]); jo = Op(u, 7.62, w, 1.52, reveal=.13)
        G.window(jo, 'FrameOld', bars=(2, 4), frame=.045, leaf=.04, bar=.026, dirty=.1, depth=.55, n=-.05, curtain='none' if f is not front else 'auto'); G.sweep(wavy(u, 9.14, w / 2), [(0, 0), (0, .03), (.03, .05), (.05, .025), (.05, 0)])
        hp = K.ogee(u, 9.02, 1.30, .90, 14); hp[:, 1] = 9.02 + (hp[:, 1] - 9.02) * .98; G.sweep(hp, HOODOUT * [.80, .95]); s = G.F.m0; frieze(G, 0 if f is not right else .02, f.L)
        for sg in (-1, 1): pend(G, max(.13, min(f.L - .13, u + sg * .74)), 9.04, .25, .19, .36)
        G.run(u - w / 2 - .12, u + w / 2 + .12, 7.52, profile('sill', .09, .07), drip=.6)
        for q in (rect(max(.12, u - .60), 7.02, min(f.L - .12, u + .60), 7.30),): G.sweep(q, [(-.045, 0), (-.045, .02), (-.01, .035), (.02, .035), (.02, 0)], closed=True)
        G.drips = None
    G.wrap(FR, 7.36, [(0, 0), (.04, .0), (.05, .03), (.09, .06), (.09, .11), (0, .13)]); G.wrap(FR, 6.40, [(.30, 0), (.33, .02), (.33, .09), (.27, .12), (.24, .18), (.14, .30), (.10, .38), (.10, .44), (.03, .50), (0, .50)], drip=.6)
    # panelled band: slightly tapering, three panels in front, two on each side
    bh = 1.095; G.use(X); ring = lambda w, z, f_: [(-w, z, -1.35), (w, z, -1.35), (w, z, f_), (-w, z, f_)]
    prof = [(1.01, 5.40, 1.09), (1.01, 5.46, 1.09), (1.045, 5.48, 1.125), (1.045, 5.58, 1.125), (1.03, 5.62, 1.11), (1.06, 6.32, 1.14), (1.10, 6.36, 1.18), (1.10, 6.41, 1.18)]; G.put(loft([ring(*p) for p in prof]), 'Trim')
    for f, us in ((Frame(c + n * 1.125 - t * 1.045, t, 2.09, 'band_f'), (.31, 1.045, 1.78)), (Frame(c + n * -.80 - t * 1.045, n, 1.925, 'band_l'), (.92, 1.52)), (Frame(c + n * 1.125 + t * 1.045, -n, 1.925, 'band_r'), (.40, 1.0))):
        G.use(f)
        for u in us: w = (.41 if u == 1.045 else .20) if f.name == 'band_f' else .26; G.sweep(rect(u - w, 5.74, u + w, 6.22), [(-.05, -.03), (-.05, .012), (-.02, .03), (.03, .03), (.035, -.03)], closed=True)
    # stepped corbel, neck, flared capital, pier with rounded shoulders and battered foot
    G.use(X); st = [(.29, 4.66, .60), (.29, 4.80, .60), (.42, 4.82, .67), (.42, 4.91, .67), (.50, 4.94, .73), (.58, 4.96, .78), (.58, 5.06, .78), (.66, 5.09, .84), (.75, 5.11, .88), (.75, 5.22, .88), (.84, 5.26, .95), (.92, 5.28, 1.00), (.97, 5.33, 1.05), (.97, 5.40, 1.05)]
    G.put(loft([ring(*p) for p in st]), 'Trim'); cap = [(.42, 3.60, .74), (.42, 3.66, .74), (.47, 3.68, .79), (.47, 3.74, .79), (.44, 3.76, .76), (.44, 4.00, .76), (.49, 4.04, .81), (.61, 4.08, .93), (.63, 4.10, .95), (.63, 4.19, .95), (.58, 4.23, .90), (.46, 4.33, .78), (.38, 4.45, .70), (.35, 4.52, .66), (.40, 4.55, .71), (.40, 4.60, .71), (.34, 4.62, .65), (.34, 4.67, .65)]
    G.put(loft([ring(*p) for p in cap]), 'Trim'); sh = [(.60, 0., 1.16), (.60, .34, 1.16), (.565, .40, 1.12), (.55, 1.30, 1.09), (.50, 1.38, 1.05), (.485, 1.9, 1.03), (.475, 2.6, 1.00), (.47, 3.00, .97), (.465, 3.25, .92), (.455, 3.42, .87), (.445, 3.52, .80), (.43, 3.60, .74)]; G.put(loft([ring(*p) for p in sh]), 'Wall')
    # security camera on the pier
    with G.at(-.30, 3.24, .93): G.bar(-.03, -.03, .03, .05, 0, .03, 'White'); G.tube([(0, 0, .02), (0, -.03, .10)], .014, 'White'); G.put(box(.07, .07, .19, .015), 'White', (0, -.05, .17), ('u', 12))
    # square timber eaves turned to the corner, hip rafters, steep pyramid
    o, H, ze = .22, 2.02, 10.90; cn = c + n * o; q = [cn + t * a * H + n * b * H for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; loc = lambda a, b, z: (a, z, o + b)
    V = [loc(a * H, b * H, ze + dz) for dz in (0, .16) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; G.put(loft([V[:4], V[4:]]), 'Timber')
    for a, b in ((-1, 1), (1, 1)): G.tube([loc(a * .75, b * .60, ze - .02), loc(a * (H - .02), b * (H - .02), ze - .02)], 0, 'Timber', wh=(.13, .13))
    k = 5
    for i in range(k): s = -H + .22 + (2 * H - .44) * i / (k - 1); a = max(.62, abs(s) - .0); G.tube([loc(s, a, ze - .03), loc(s, H - .06, ze - .03)], 0, 'Timber', wh=(.085, .11))
    for sg in (-1, 1):
        for i in range(4): s = H - .34 - .82 * i; a = max(.80, abs(s)) if s > -.7 else .80; G.tube([loc(sg * a, s, ze - .03), loc(sg * (H - .06), s, ze - .03)], 0, 'Timber', wh=(.085, .11))
    for h0, h1, z0, z1, m in ((H + .03, H + .03, 11.03, 11.12, 'RoofGreen'),): G.put(loft([[loc(a * h0, b * h0, z0) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [loc(a * h1, b * h1, z1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]]), m)
    P = lambda a, b, h, z: (*(cn + t * a * h + n * b * h), z); cs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; h1, z1, zt = 1.53, 11.42, 14.02
    for i in range(4): a, b = cs[i], cs[(i + 1) % 4]; m = 'RoofOlive' if i in (1, 2) else 'RoofBrown'; G.roof_plane([P(*a, H + .03, 11.12), P(*b, H + .03, 11.12), P(*b, h1, z1), P(*a, h1, z1)], m, .7, cross=None); G.roof_plane([P(*a, h1, z1), P(*b, h1, z1), P(*b, .03, zt), P(*a, .03, zt)], m, .6, cross=1.2)
    for a in cs: G.tube([loc(a[0] * (H + .03), a[1] * (H + .03), 11.14), loc(a[0] * h1, a[1] * h1, z1 + .01), loc(a[0] * .02, a[1] * .02, zt)], .035, 'RoofGreen', 6)
    G.put(lathe([(.10, 0), (.12, .04), (.05, .09), (.04, .20), (.10, .26), (.115, .31), (.08, .37), (.03, .42), (.022, .60), (.005, .74)], 14), 'RoofGreen', (0, zt - .06, o), None, (.85, .72, .85))
    sl = math.degrees(math.atan2(h1, zt - z1))
    for w_, rot in ((n, 0), (-t, -90), (t, 90)):          # hooded ear-shaped vents, one per visible face
        z = 12.60; d = h1 * (zt - z) / (zt - z1); f = Frame(cn + w_ * d, A([-w_[1], w_[0]]), 1, 'vent'); G.use(f); pr = K.ogee(0, .16, .30, .22, 8); poly = np.r_[[(-.15, 0), (.15, 0)], pr]; G.put(moved(extrude(poly, -.42, .10, 'n')), 'RoofGreen', (0, z - .05, 0)); G.put(extrude(K.inset(poly, .035), .098, .104, 'n'), 'Dark', (0, z - .05, 0))

# ------------------------------------------------------------------ balcony over the door
def balcony(G, u0=.82, u1=4.52, z=6.32, d=.95):
    G.run(u0, u1, z - .26, [(0, 0), (.02, .02), (.02, .09), (.05, .12), (.05, .20), (.0, .24)], n=d - .05, back=0, drip=.9, mat='Stone'); G.sheet(u0, u1, z - .02, d - .05, 'Stone', True)
    zb = 5.62; zf = lambda s: zb + (6.08 - zb) * min(1., s * 1.04) ** 1.12                                   # sloping underside from the wall (s = 0) to the slab edge (s = 1)
    R = np.random.default_rng(6); us, ss = np.linspace(u0 + .06, u1 - .06, 124), np.linspace(0, 1, 34); dd = d - .06; rag = lambda a, x, y: a * (math.sin(x * 9 + 1) * .5 + math.sin(x * 23 + y * 17) * .35 + math.sin(x * 47 - y * 31) * .25)
    def gone(u, s):
        n = s * dd; e = math.hypot((u - 2.72) / .52, (n - .50) / .30) + rag(.20, u, n); f2 = math.hypot((u - 4.12) / .22, (n - .66) / .20) + rag(.25, u, n); return e < 1 or f2 < 1
    V, F, keep = [(u, zf(s) + (.012 * rag(1, u, s) if .02 < s < .97 else 0), s * dd) for u in us for s in ss], [], None
    for i in range(len(us) - 1):
        for j in range(len(ss) - 1):
            if not gone((us[i] + us[i + 1]) / 2, (ss[j] + ss[j + 1]) / 2): a = i * len(ss) + j; F.append((a, a + len(ss), a + len(ss) + 1, a + 1))
    G.add(V, [np.array(F)], 'WallA'); W2 = A(V) + [0, .045, 0]; G.add(W2, [np.array(F)[:, ::-1]], 'BrickOld'); E2 = {}
    for q in F:
        for a, b in zip(q, q[1:] + q[:1]): E2[(a, b)] = 1
    rim = [(a, b) for a, b in E2 if (b, a) not in E2]; n0 = len(V); G.add(np.r_[A(V), W2], [np.array([(b, a, a + n0, b + n0) for a, b in rim])], 'BrickOld')
    for u, sg in ((u0 + .06, -1), (u1 - .06, 1)): q = A([(0, zb)] + [(s * dd, zf(s)) for s in ss[1:]] + [(0, 6.08)]); G.put(extrude(q, -.01, .01, 'u'), 'WallA', (u, 0, 0))
    for u in np.arange(u0 + .25, u1 - .1, .36): G.bar(u - .04, 6.10, u + .04, 6.24, 0, d - .10, 'Timber', 0)
    G.bar(3.2, 6.02, 3.24, 6.06, .1, .8, 'RustPlate', 0); G.bar(3.62, 6.00, 3.65, 6.05, .1, .8, 'RustPlate', 0)
    for u, k in ((1.50, 1), (2.16, 1), (3.40, 1), (4.05, .55)):       # quarter-round brackets; the last one is broken
        q = [(0, 5.22)] + [(.36 * k * math.sin(a), 5.22 + .30 - .30 * math.cos(a)) for a in np.linspace(.25, math.pi / 2, 8)] + [(.36 * k, 5.60), (.42 * k, 5.62), (.42 * k, 5.70), (0, 5.70)]; G.put(extrude(q, -.14, .14, 'u'), 'Trim', (u, 0, 0))
    f = d - .11
    def pier(u, n): G.bar(u - .14, z, u + .14, z + .66, n - .11, n + .11, 'Stone', .012); G.bar(u - .18, z + .66, u + .18, z + .73, n - .15, n + .15, 'Stone', .012); G.bar(u - .15, z + .60, u + .15, z + .66, n - .12, n + .12, 'Stone', .012); G.put(lathe([(.15, 0), (.15, .02), (.138, .035)] + [(.138 * math.cos(a), .035 + .15 * math.sin(a)) for a in np.linspace(.12, math.pi / 2, 8)], 20), 'Stone', (u, z + .73, n))
    P = [u0 + .16, u0 + .82, u1 - .82, u1 - .16]
    for u in P: pier(u, f)
    for a, b in ((P[0], P[1]), (P[1], P[2]), (P[2], P[3])):
        G.bar(a + .14, z, b - .14, z + (.20 if b - a < 1 else .16), f - .07, f + .07, 'Stone', .01); L = b - a - .28; k = max(1, round(L / .42)); g = L / k; S = []
        for i in range(k): S += [(spiral(g * (i + .27), .20, .085, .018, 90, 1.6, 20), .016), (spiral(g * (i + .73), .20, .085, .018, 90, -1.6, 20), .016), ([(g * (i + .5), .02), (g * (i + .5), .40)], .014), ([(g * i, .06), (g * (i + .20), .32), (g * (i + .5), .40), (g * (i + .80), .32), (g * (i + 1), .06)], .014)]
        with G.at(a + .14, z + .14, f): G.put(merge(*[tube(np.c_[A(p), np.zeros(len(p))], 0, wh=(w, .010)) for p, w in S]), 'Iron'); G.bar(0, .40, L, .43, -.02, .02, 'Iron')
    for sg, u in ((-1, u0 + .11), (1, u1 - .11)): G.bar(u - .07, z, u + .07, z + .55, 0, f - .1, 'Stone', .01); G.bar(u - .10, z + .55, u + .10, z + .61, 0, f - .1, 'Stone', .01)
    G.F.mark('brick', 4.75, 6.0, .8, .9, None, 1., 'WallA'); G.F.drip(u0 + .3, u1 - .3, 5.62, 1.3, .9)

# ------------------------------------------------------------------ front door with iron grilles
def front_door(G, u=2.78, z=1.50, w=1.24, spring=4.05):
    op = Op(u, z, w, spring - z + w / 2, 'arch', reveal=.36); G.sweep(arc_path(u, spring, w + .10, w / 2 + .05, 30), HOODIN); G.sweep(keel(u, spring, .96, 1.20), HOODOUT); palmette(G, u, 5.24, .92)
    for sg in (-1, 1): colonnette(G, u + sg * (w / 2 + .24), z + .72, spring - .35, .072, -.02)
    impost(G, u - w / 2 - .46, u - w / 2, spring); impost(G, u + w / 2, u + w / 2 + .46, spring); zt = 2.24
    G.window(op, 'DoorGrey', 'Glass_Dirty', leaves=2, bars=(1, 1), transom=zt, top=(1, 1), frame=.055, leaf=.065, bar=.03, curtain='none', depth=2.2, panel=.12); n = -op.reveal + .10; a = w / 2 - .055; bar = lambda x0, z0, x1, z1, t=.016: G.bar(min(x0, x1) - (t / 2 if x0 == x1 else 0), min(z0, z1) - (t / 2 if z0 == z1 else 0), max(x0, x1) + (t / 2 if x0 == x1 else 0), max(z0, z1) + (t / 2 if z0 == z1 else 0), n - .012, n + .006, 'DoorIron', 0)
    for sg in (-1, 1):
        x0, x1 = u + sg * .075, u + sg * (a - .055); lo, hi = min(x0, x1), max(x0, x1); z0, z1 = z + .26, z + zt - .10; i0, i1 = lo + .075, hi - .075; m = (lo + hi) / 2
        for x in (lo, hi, i0, i1): bar(x, z0, x, z1)
        for zz in (z0, z0 + .10, z + .92, z + 1.0, z1 - .10, z1): bar(lo, zz, hi, zz)
        for zz in np.arange(z0 + .17, z1 - .1, .075): bar(lo, zz, i0, zz, .010); bar(i1, zz, hi, zz, .010)
        for x in (m - .058, m + .058): bar(x, z + 1.0, x, z1, .012)
        for zz in (z + 1.12, z + 1.26, z + 1.84, z + 1.98):
            bar(i0, zz, i1, zz, .012); G.put(_LOBE, 'DoorIron', [(x, zz, n) for x in (m - .058, m + .058)], None, (.020, .020, .016))
        for k in range(26): b = TAU * k / 26; G.put(_LOBE, 'DoorIron', (m + .115 * math.sin(b), z + 1.55 + .135 * math.cos(b), n + .012), ('n', -math.degrees(b) + (48 if math.sin(b) > 0 else -48)), (.016, .050, .010))
        G.put(lathe([(0, 0), (.062, 0), (.055, .025), (0, .04)], 16), 'DoorIron', (m, z + 1.55, n), ('u', 90))
        for sx in (-1, 1):
            for sz in (-1, 1): q = spiral(m + sx * .068, z + .64 + sz * .17, .062, .014, 180 if sx > 0 else 0, 1.35 * (sx * sz), 20); G.tube([(x, y, n + .006) for x, y in q], 0, 'DoorIron', wh=(.016, .012))
            G.tube([(m + sx * .035, z + .47, n + .006), (m + sx * .030, z + .64, n + .006), (m + sx * .035, z + .81, n + .006)], 0, 'DoorIron', wh=(.014, .012))
        bar(m, z + .42, m, z + .88, .018)
        r = a - .075                                                    # fan light: radial frame of small blocks and a grid
        for q in (r, r - .075): G.tube([(u + sg * max(.075, q * math.cos(b)), spring + q * math.sin(b), n) for b in np.linspace(0, math.pi / 2 - .12, 12)], 0, 'DoorIron', wh=(.014, .014))
        for b in np.linspace(.06, 1.36, 12): G.tube([(u + sg * (r - .075) * math.cos(b), spring + (r - .075) * math.sin(b), n), (u + sg * r * math.cos(b), spring + r * math.sin(b), n)], 0, 'DoorIron', wh=(.012, .012))
        for x in (.075, .15, .26, .37): bar(u + sg * x, spring - .22, u + sg * x, spring + math.sqrt(max(0, (r - .075) ** 2 - x * x)), .012)
        for zz in (spring - .06, spring + .10): bar(u + sg * .075, zz, u + sg * math.sqrt((r - .075) ** 2 - max(0, zz - spring) ** 2), zz, .012)
    G.put(merge(box(.025, .16, .012, .003), moved(tube([(0, 0, 0), (0, 0, .05), (.09, -.01, .055)], .008, 6), (0, .03, 0))), 'Steel', (u + .03, z + 1.02, n + .01)); return op
def door_steps(G, u=2.78, top=1.50):
    k = 7; r = top / k; W = [.95, .95, 1.00, 1.05, 1.55, 1.95, 2.25]
    for i in range(k): zt = top - r * i; n1 = .34 + .31 * i; G.put(box(2 * W[i], r + .001 if i < k - 1 else r, n1 + .36, .014), 'Stone', (u, zt - r / 2, n1 / 2 - .18)); G.bar(u - W[i] - .02, zt - .05, u + W[i] + .02, zt, n1 - .02, n1 + .03, 'Stone', .012)
    for sg in (-1, 1):
        x = u + sg * 1.20; q = [(.0, 0), (1.12, 0), (1.12, 1.42), (1.06, 1.56)] + [(.56 + .50 * math.cos(a), 1.62 + .30 * math.sin(a)) for a in np.linspace(.2, math.pi, 10)] + [(0, 1.62)]; G.put(extrude(q, -.24, .24, 'u'), 'Stone', (x, 0, 0)); G.bar(x - .27, 1.40, x + .27, 1.46, 0, 1.15, 'Stone', .012)

def loss(pts, seed, amp=.030):
    """Ragged outline of a place where the top coat has fallen off (corner points u, z traced from the photos)."""
    P = A(pts); P = P if K.area2(P) > 0 else P[::-1]; r = np.random.default_rng(seed); o = []
    for a, b in zip(P, np.roll(P, -1, 0)):
        L = np.hypot(*(b - a)); k = max(1, int(L / .055)); m = A([a[1] - b[1], b[0] - a[0]]) / L; e = np.convolve(r.normal(0, 1, k + 4), (.3, .5, .3), 'same')[2:-2]; o += [a + (b - a) * i / k + m * amp * (e[i] if i else 0) for i in range(k)]
    return A(o)
def undercoat(G, P, d=.032):
    """Pebbly undercoat at the bottom of a loss."""
    G.plate(P, -d - .02, -d + .004, 'Undercoat')
def ochre(f, u, z, w, h, c, k=.85, on='Wall', n=9):
    """Uneven area where the older yellow paint shows: a few soft overlapping patches instead of one rectangle."""
    r = np.random.default_rng(int(u * 97 + z * 31 + f.L * 7))
    for _ in range(n): a, b = r.uniform(.20, .52, 2); f.mark('flake', u + r.uniform(-.5, .5) * w * (1 - a), z + r.uniform(0, 1) * h * (1 - b), w * a * .9, h * b * .9, tuple(A(c) * r.uniform(.94, 1.04)), k, on)
# ------------------------------------------------------------------ house
def house(path):
    K.clear(); materials(); B = K.Building([459100709], HOUSE, ZW, K.City()); B.describe(); G = K.Geo('no1', B, seed=3); E, A_, B_, N, W, S = B.F
    pl = lambda G, f, u0, u1, h=1.36, d=.10, mat='Wall': G.use(f).run(u0, u1, 0, [(d + .05, 0), (d + .05, .55), (d, .62), (d, h - .10), (d * .4, h), (0, h)], mat, ends=('corner' if u0 == 0 else 'return', 'corner' if u1 == f.L else 'return'), drip=0)
    LE = [loss(q, 50 + i) for i, q in enumerate((
        [(4.39, 2.24), (4.82, 2.24), (4.83, 3.20), (4.70, 3.34), (4.56, 3.36), (4.44, 3.24), (4.39, 3.10)], [(6.88, 2.24), (7.31, 2.24), (7.31, 3.42), (7.14, 3.40), (7.02, 3.44), (6.89, 3.30)],
        [(9.12, 5.02), (9.55, 5.00), (9.55, 5.72), (9.37, 6.04), (9.20, 5.88), (9.14, 5.45)], [(6.40, 6.02), (6.54, 6.04), (6.56, 5.80), (6.52, 5.48), (6.44, 5.62)], [(1.40, 4.95), (2.45, 5.00), (2.62, 5.45), (2.30, 5.95), (1.70, 6.00), (1.35, 5.60)],
        [(6.25, 6.86), (7.25, 6.88), (7.10, 7.03), (6.55, 7.04)], [(7.50, 7.42), (7.76, 7.42), (7.74, 7.95), (7.58, 7.80)], [(2.35, 7.40), (2.76, 7.42), (2.74, 8.20), (2.45, 8.05)], [(10.02, 1.50), (10.42, 1.50), (10.46, 2.9), (10.25, 3.55), (10.02, 3.2)], [(4.05, 1.72), (4.34, 1.70), (4.30, 1.98), (4.10, 1.95)]))]
    LA = [loss(q, 70 + i) for i, q in enumerate(([(.80, 2.02), (1.18, 2.00), (1.12, 2.42), (.86, 2.50)], [(5.75, 4.85), (6.10, 4.88), (6.05, 5.25), (5.80, 5.20)], [(1.35, 6.86), (2.05, 6.87), (1.90, 7.02), (1.45, 7.03)], [(4.4, 6.86), (5.6, 6.87), (5.3, 7.04), (4.7, 7.0)]))]; LB = [loss(q, 80 + i) for i, q in enumerate(([(.14, 5.25), (.55, 5.30), (.62, 5.75), (.40, 6.12), (.16, 6.0)], [(4.05, 1.95), (4.42, 1.95), (4.40, 2.18), (4.10, 2.2)]))]
    # --- E: street front (Mendeleev)
    G.use(E); uc = (3.36, 5.85, 8.34); ops = [arch_bay(G, u) for u in uc] + [casement(G, u) for u in uc]; oc = [(4.605, 5.42), (7.095, 5.42)]
    nook = [(rect(u + sg * .89 - .11, 2.20, u + sg * .89 + .11, 3.66), -.14) for u in uc for sg in (-1, 1)]; G.wall((0, 0, E.L, ZW), ops, raised=[(OCT(*o), -.06) for o in oc] + nook + [(q, -.032) for q in LE]); [undercoat(G, q) for q in LE]
    for o in ops[:3]: arch_grid(G, o)
    for o in oc: lozenge(G, *o)
    impost(G, uc[0] - 1.28, uc[0] - .69); impost(G, uc[0] + .69, uc[1] - .69); impost(G, uc[1] + .69, uc[2] - .69); impost(G, uc[2] + .69, uc[2] + 1.22)
    for a, b in ((uc[0] - 1.10, uc[0] - .74), (uc[0] + .74, uc[1] - .74), (uc[1] + .74, uc[2] - .74), (uc[2] + .74, uc[2] + 1.10)): G.bar(a, 1.30, b, 1.62, 0, .13, 'Trim', .02); G.bar(a + .02, 1.62, b - .02, 2.18, 0, .07, 'Trim', .012)
    string = lambda f, a, b, e0='return', e1='return': (G.use(f).run(a, b, 7.13, [(0, 0), (.05, .02), (.06, .07), (.11, .10), (.11, .16), (0, .19)], ends=(e0, e1), drip=.35), G.run(a, b, 6.30, [(0, 0), (.09, .0), (.11, .03), (.16, .08), (.16, .16), (.11, .20), (.07, .30), (.04, .42), (0, .44)], ends=(e0, e1), drip=.9))
    string(E, 0, E.L - .55); frieze(G.use(E), .55, E.L - .5, 2.74); pl(G, E, 0, E.L - .45)
    # party gable at the left end: pier, half column on a carved corbel, block entablature, stepped parapet over the roof
    G.use(E); G.bar(-.02, 0, .62, 8.45, 0, .06, 'Wall', .01); leaf_corbel(G, .30, 8.52, 9.02, .50, .30); G.bar(.02, 9.09, .60, 9.42, 0, .34, 'Trim', .02); G.bar(-.02, 9.42, .64, 9.50, 0, .38, 'Trim', .015); G.half_column(.31, 9.50, 10.42, .17, cap=None); G.bar(.05, 10.42, .57, 10.52, 0, .36, 'Trim', .012)
    for z0, z1, d in ((10.52, 10.78, .28), (10.78, 10.90, .40), (10.90, 11.10, .34), (11.10, 11.24, .50), (11.24, 11.36, .60)): G.bar(-.04, z0, .62, z1, 0, d, 'Trim', .015)
    G.bar(-.04, 11.36, .62, 12.42, -.6, .42, 'Wall', .01); G.bar(-.10, 12.42, .68, 12.56, -.65, .50, 'Trim', .02)
    # --- A: first part of the square front
    G.use(A_); wa = arch_bay(G, 3.20); wu = casement(G, 2.98); G.wall((0, 0, A_.L, ZW), [wa, wu], 'WallA', raised=[(rect(3.20 + sg * .89 - .11, 2.20, 3.20 + sg * .89 + .11, 3.66), -.14) for sg in (-1, 1)] + [(q, -.032) for q in LA]); [undercoat(G, q) for q in LA]; arch_grid(G, wa); impost(G, 3.20 - 1.22, 3.20 - .69); impost(G, 3.20 + .69, 3.20 + 1.22)
    for sg in (-1, 1): a, b = sorted((3.20 + sg * .74, 3.20 + sg * 1.12)); G.bar(a, 1.30, b, 1.62, 0, .13, 'Trim', .02); G.bar(a + .02, 1.62, b - .02, 2.18, 0, .07, 'Trim', .012)
    string(A_, .55, A_.L, 'return', 'cut'); frieze(G.use(A_), .5, A_.L, 2.36); pl(G, A_, .45, A_.L, mat='WallA'); G.use(A_).vent(5.6, .55, .42, .30)
    # --- B: door, balcony, triple window
    G.use(B_); dr = front_door(G); tri = []
    for u, w, zb, tip in ((1.50, .56, 6.40, 9.78), (2.65, .90, 6.36, 9.99), (3.76, .56, 6.40, 9.78)):
        o = Op(u, zb, w, 9.0 - zb, reveal=.34); tri.append(o); G.window(o, 'FramePale', leaves=2 if w > .7 else 1, bars=(1 if w > .7 else 1, 4), frame=.05, leaf=.05, bar=.028, dirty=.15, panel=.45)
        G.sweep([(u + w / 2, zb), (u + w / 2, 9.0), (u - w / 2, 9.0), (u - w / 2, zb)], [(0, 0), (0, .03), (.05, .03), (.05, .055), (.085, .055), (.085, 0)]); rr = (tip - 9.17) / (w / 2 + .20); ar = lambda q: arc_path(u, 9.17, 2 * q, q * rr, 26)
        G.sweep(ar(w / 2 + .06), [(0, 0), (0, .035), (.045, .05), (.05, 0)]); G.sweep(ar(w / 2 + .15), [(0, 0), (0, .05), (.03, .075), (.06, .075), (.07, .10), (.10, .115), (.12, .085), (.125, 0)])
    for u in (1.06, 2.05, 3.27, 4.20): pend(G, u, 9.17, .24, .17, .32)
    G.wall((0, 0, B_.L, ZW), [dr] + tri, 'WallA', raised=[(rect(2.78 + sg * .86 - .11, 2.14, 2.78 + sg * .86 + .11, 3.88), -.12) for sg in (-1, 1)] + [(q, -.032) for q in LB]); [undercoat(G, q) for q in LB]; balcony(G); frieze(G, 0, B_.L, 2.03); door_steps(G); pl(G, B_, 0, 1.55, mat='WallA'); pl(G, B_, 4.0, B_.L, mat='WallA')
    G.use(B_); G.bar(4.00, 3.27, 4.22, 3.42, 0, .012, 'PlateBlue'); G.bar(1.04, 3.26, 1.20, 3.40, 0, .015, 'RustPlate'); G.bar(3.84, 2.28, 4.12, 2.66, 0, .11, 'BoxDark', .008); G.bar(3.87, 2.60, 4.09, 2.63, .108, .114, 'Dark', 0)
    for u in (.55, 4.80): G.bar(u - .30, .42, u + .30, 1.02, .02, .105, 'Dark', 0); G.sweep(rect(u - .30, .42, u + .30, 1.02), [(-.02, 0), (-.02, .14), (.05, .14), (.05, 0)], closed=True); [G.tube([(u + x, .42, .12), (u + x, 1.02, .12)], .008, 'Iron', 5) for x in (-.18, -.06, .06, .18)]
    G.bar(5.15, .30, B_.L + .30, .92, 0, .14, 'RustPlate', .01); G.cable([(3.72, 2.86, .02), (3.95, 2.74, .02), (4.02, 2.80, .02)], .006)
    # --- NW and W sides above the low wing
    G.use(N); ops = [casement(G, u, 7.32, 1.66, .95, **k) for u, k in ((2.45, {}), (4.65, {}), (7.45, dict(mat='FramePale')))]; G.wall((0, 0, N.L, ZW), ops, 'WallB'); frieze(G, 0, N.L, 1.2, False)
    G.use(W); ops = [casement(G, u, 7.25, 1.90, 1.12, hood=False, mat='FrameOld', reveal=.18) for u in (1.55, 3.25)] + [Op(u, 3.0, .85, 2.3, 'segment', .10, reveal=.2) for u in (2.0, 3.2)]
    for o in ops[2:]: G.window(o, 'FrameOld', bars=(2, 4), dirty=.7, curtain='none')
    G.wall((0, 0, W.L, ZW), ops, 'WallB'); frieze(G, 0, W.L, 0, False); G.tube([(.75, 9.42, .10), (4.05, 9.46, .10)], .022, 'RustPlate'); [G.sweep(rect(u - .62, 7.20, u + .62, 9.24), [(0, 0), (0, .02), (.05, .035), (.06, 0)], closed=True) for u in (1.55, 3.25)]
    G.use(S); up = lambda u: 0; G.wall((0, 0, S.L, ZW), [], 'WallB')
    # --- roof
    edge, top = main_roof(G, B); fr = [E, A_, B_, N, W]
    for i, f in enumerate(fr):
        G.use(f); u0, e = (.62 if i == 0 else 0), ('cut' if i == 0 else 'corner', 'cut' if i == 4 else 'corner'); G.run(u0, f.L, ZL + .12, [(0, .28), (EAVE - .02, 0), (EAVE - .02, .02), (0, .30)], 'Timber', ends=e, drip=0); G.run(u0, f.L, ZL, [(EAVE - .04, 0), (EAVE, 0), (EAVE, .14), (EAVE - .04, .14)], 'Timber', ends=e, drip=0)
        G.run(u0, f.L, ZL + .03, [(EAVE - .02, 0), (EAVE + .03, 0), (EAVE + .04, .10), (EAVE + .06, .11), (EAVE + .07, .16), (EAVE + .05, .25), (EAVE - .02, .25)], 'RoofBrown' if i == 0 else 'RoofGreen', ends=e, drip=0)
    G.use(E).put(extrude([(0, ZL + .02), (EAVE, ZL), (EAVE + .05, ZL + .27), (0, ZL + .85)], .585, .625, 'u'), 'RoofBrown')
    for f, a, b in ((E, .70, E.L - .75), (A_, .75, A_.L - .05), (B_, .1, B_.L), (N, 0, N.L), (W, 0, W.L)): rafters(G, f, a, b, EAVE, ZL)
    oriel(G, B)
    # stepped party parapet along the south side, following the roof slope
    G.use(S); L = S.L; ST = [(0, .5, 12.70), (.5, 1.85, 13.20), (1.85, 3.2, 13.85), (3.2, 4.55, 14.40), (4.55, 8.40, 15.0), (8.40, 9.75, 14.40), (9.75, 11.1, 13.85), (11.1, 12.5, 13.20), (12.5, L, 12.70)]; P = [(0, ZW)]
    for a, b, z in ST: P += [(a, z - .13), (b, z - .13)]; G.bar(a - .06, z - .13, b + .06, z, -.40, .08, 'Trim', .02); G.bar(a - .02, z - .19, b + .02, z - .13, -.36, .04, 'Trim', .01)
    P += [(L, ZW)]; G.put(extrude(P[::-1], -.32, 0., 'n'), 'WallB')
    # dormers: small gabled boxes with a round-headed louvred opening
    def dormer(f, u, n=-1.0, w=.50):
        c = f.o + f.d * u + f.nrm * n; z = top(c) - .06; G.use(f); a = w / 2 + .20; o = Op(u, z + .14, w, .55, 'arch', rise=.20, reveal=.10)
        with G.at(0, 0, n):
            G.wall([(u - a, z), (u + a, z), (u + a, z + .58), (u, z + .58 + a * .72), (u - a, z + .58)], [o], 'Timber'); G.plate(K.inset(o.poly, -.01), -.14, -.12, 'Dark'); [G.bar(u - w / 2, z + .20 + i * .09, u + w / 2, z + .225 + i * .09, -.10, -.03, 'Timber', 0) for i in range(5)]; G.sweep(o.head_path, [(0, 0), (0, .03), (.05, .03), (.05, 0)], 'Timber')
            for sg in (-1, 1): G.add([(u + sg * a, z, 0), (u + sg * a, z + .58, 0), (u + sg * a, z + .58, -1.5), (u + sg * a, z, -1.5)], [[[0, 1, 2, 3] if sg < 0 else [3, 2, 1, 0]]], 'RoofBrown')
            q = [(u + (a + .22), z + .58 - .16), (u, z + .58 + a * .72 + .02), (u - (a + .22), z + .58 - .16)]; G.sweep(q, [(0, -2.2), (0, .28), (.045, .28), (.045, -2.2)], 'RoofBrown'); G.sweep([(q[0][0] - .06, q[0][1] - .02), (q[1][0], q[1][1] - .06), (q[2][0] + .06, q[2][1] - .02)], [(0, .18), (0, .24), (.05, .24), (.05, .18)], 'Timber')
    for f, u in ((E, 3.42), (E, 5.85), (A_, 3.30), (B_, 2.45)): dormer(f, u, -.8 if f is B_ else -1.05)
    def stack(f, u, n, w, d, h, foot=False):
        c = f.o + f.d * u + f.nrm * n; z = top(c); m = -math.degrees(math.atan2(f.d[1], f.d[0])); a = math.degrees(math.atan2(f.d[1], f.d[0])); G.chimney(c[0], c[1], z - .5, z + h, w, d, 'BrickOld', 0, a, 'CopingDark'); G.use(f); G.bar(u - w / 2 - .06, z - .55, u + w / 2 + .06, z + .20, n - d / 2 - .06, n + d / 2 + .06, 'RoofGreen', .01)
    stack(N, .98, -.30, .56, .50, 1.10); stack(N, 5.95, -.45, .98, .72, 1.80); stack(A_, 5.71, -.40, .58, .42, .85); stack(A_, 7.17, -3.96, .74, .50, .75); stack(W, 5.3, -2.2, .60, .5, .9)
    for f, u, n in ((N, 7.9, -1.6), (W, 6.1, -2.4)): c = f.o + f.d * u + f.nrm * n; q = [f.o + f.d * (u + a) + f.nrm * (n + b) for a, b in ((-.45, .32), (.45, .32), (.45, -.32), (-.45, -.32))]; V = [(*p, top(p) + .10) for p in q]; G.xyz(V + [(x, y, z - .2) for x, y, z in V], [[[1, 0, 4, 5], [2, 1, 5, 6], [3, 2, 6, 7], [0, 3, 7, 4]]], 'RoofGreen'); G.xyz([(x, y, z - .005) for x, y, z in V], [[[0, 1, 2, 3]]], 'Glass_Dirty'); G.xyz([(x, y, z - .10) for x, y, z in V], [[[0, 1, 2, 3]]], 'Room')
    for f, u, n in ((A_, 8.22, -3.94),): c = f.o + f.d * u + f.nrm * n; z = top(c); G.xyz(*(lambda VF: (VF[0], VF[1]))(tube([(c[0], c[1], z - .1), (c[0], c[1], z + .8), (c[0] + .10, c[1], z + .95), (c[0] + .28, c[1], z + .93), (c[0] + .33, c[1], z + .82)], .045, 10)), 'Zinc')
    # rain pipes
    for f, u, t in ((E, .86, (.86, 11.10, .85)), (E, 9.60, (9.20, 11.10, .75)), (A_, 6.80, (6.75, 11.10, .85))): G.use(f).downpipe(u, .35, 10.30, .13, .055, 'Zinc', t)
    G.use(N).downpipe(.42, 7.05, 10.25, .13, .055, 'Zinc', (.30, 11.08, .95), shoe=False); G.downpipe(9.75, 6.85, 10.2, .13, .055, 'Zinc', (9.4, 11.08, .95)); G.use(W).downpipe(4.35, 4.9, 10.2, .13, .055, 'Zinc', (4.35, 11.08, .95))
    wing(G, B)
    # weathering read off the photos
    y, g_, pale = (.765, .665, .485), (.565, .535, .475), (.80, .755, .665)
    gs, ye = (.610, .570, .495), (.805, .675, .455)                 # worn grey wash, old ochre
    for u, z, w, h, c in ((1.45, 2.85, .8, 1.0, gs), (3.4, 6.72, 2.2, .3, pale), (8.9, 6.74, 1.3, .3, pale), (4.6, 9.75, .9, .5, gs), (7.3, 9.6, .7, .7, gs), (5.0, 7.9, .5, 1.0, pale), (9.2, 8.3, .6, .9, pale), (2.0, 6.05, 1.5, .2, pale), (5.9, 6.02, 2.2, .22, pale), (8.9, 6.0, 1.0, .25, pale), (3.36, 4.62, .7, .35, pale), (5.85, 4.62, .7, .35, pale), (8.34, 4.62, .7, .35, pale), (1.9, 9.0, .5, 1.0, pale)): E.mark('flake', u, z, w, h, c, .9)
    for u, z, w, h in ((3.95, 4.65, .8, 1.2), (5.25, 4.65, .6, 1.2), (6.40, 4.65, .6, 1.0), (7.85, 4.75, .55, 1.0), (8.95, 4.6, .4, .7), (6.8, 7.4, .85, 1.0), (4.15, 7.35, .5, .6), (10.35, 2.9, .5, .9), (2.75, 4.7, .5, .9), (4.6, 4.2, .6, .5), (7.1, 4.2, .6, .5)): ochre(E, u, z, w, h, ye, .95)
    for u, w in ((1.6, 2.2), (3.6, 2.6), (5.9, 2.8), (8.2, 2.6), (10.0, 2.0)): E.mark('stain', u, 8.95, w, 1.9, None, .42)
    for u, w in ((1.6, 2.2), (4.0, 2.6), (6.2, 2.4)): A_.mark('stain', u, 9.2, w, 1.6, None, .35, 'WallA')
    for u, w in ((1.2, 2.2), (4.0, 2.4)): B_.mark('stain', u, 9.5, w, 1.3, None, .30, 'WallA')
    for u, z, w, h in ((7.6, 6.60, 1.35, .09), (4.55, 1.38, .60, .12), (7.05, 1.38, .65, .13), (9.7, 1.38, .55, .12), (1.75, 3.28, .32, .13)): E.mark('brick', u, z, w, h, None, 1., None)
    for u, z, w, h in ((1.5, 2.2, 1.3, 2.4), (1.2, 4.1, .9, 1.0), (4.6, 2.4, 1.6, 2.2), (5.5, 1.6, 1.6, 1.4), (5.9, 4.4, .9, 1.0), (1.1, 7.6, .8, 1.4)): ochre(A_, u, z, w, h, y, .6, 'WallA')
    for u, z, w, h, c in ((1.05, 1.9, .45, 1.1, g_), (3.9, 6.75, 1.2, .2, g_), (5.2, 9.2, .7, .5, pale), (6.4, 3.9, .5, .4, g_)): A_.mark('flake', u, z, w, h, c, 1., 'WallA')
    for u, z, w, h in ((.65, 2.3, .9, 2.2), (4.7, 2.3, 1.2, 2.6), (4.9, 7.4, .8, 1.4), (.5, 7.2, .7, 1.8)): ochre(B_, u, z, w, h, y, .6, 'WallA')
    for u, z, w, h, c in ((.75, 4.8, .8, 1.5, g_), (4.55, 2.05, .75, .42, g_), (1.2, 4.6, .9, .7, pale), (3.9, 4.7, .9, .6, pale), (5.0, 4.6, .5, 1.0, g_), (4.0, 10.3, 1.0, .5, pale)): B_.mark('flake', u, z, w, h, c, 1., 'WallA')
    for u, z, w, h, c, k in ((8.55, 7.35, .62, 1.5, (.60, .62, .64), 'patch'), (9.2, 7.3, 1.3, 1.9, (.62, .56, .46), 'patch'), (6.0, 7.4, 1.0, 1.4, (.765, .64, .45), 'flake'), (6.4, 7.9, .7, .9, (.745, .60, .40), 'flake'), (8.6, 7.6, .8, 2.0, (.74, .55, .33), 'stain'), (3.55, 7.6, .7, 1.2, pale, 'flake'), (1.3, 7.8, .8, 1.6, pale, 'flake'), (1.6, 10.0, 1.4, .7, pale, 'flake')): N.mark(k, u, z, w, h, c, .85, 'WallB')
    for u, z, w, h in ((3.4, 6.35, 2.2, .7), (1.0, 7.4, .6, .9)): W.mark('flake', u, z, w, h, g_, 1., 'WallB')
    G.export(path); return B

def wing(G, B):
    """Single-storey side wing in the gap towards no. 2: stepped street gable, lean-to roof, three tall windows to the court, small hipped porch."""
    p = B.p; d = dB; o = p[3]; dn = unit(p[4] - p[3]); st = Frame(o, d, WING_L, 'wing_st'); q = o + d * WING_L; ct = Frame(q, dn, WING_D, 'wing_ct'); zt = [6.95, 6.62, 6.30, 5.98, 5.62]; w = WING_L / 5
    P = [(0, 0), (WING_L, 0)]
    for i in range(4, -1, -1): P += [(w * (i + 1), zt[i]), (w * i, zt[i])]
    o1 = Op(1.75, 2.60, .56, 1.62, reveal=.20); G.use(st); G.window(o1, 'FramePale', bars=(1, 4), dirty=.3); G.sill(o1, .10, .09, .08); G.wall(P, [o1], 'WallB', back=-.32)
    G.add([(x, z, -.32) for x, z in P], [K.tess(P)[:, ::-1]], 'WallB')
    for i, z in enumerate(zt): G.bar(w * i - .10, z, w * (i + 1) + (.10 if i < 4 else .12), z + .10, -.40, .08, 'Trim', .02); G.bar(w * i - .04, z - .07, w * (i + 1) + .04, z, -.36, .04, 'Trim', .01)
    G.run(0, WING_L, 0, [(.14, 0), (.14, .55), (.09, .62), (.09, 1.15), (0, 1.25)], 'WallB', drip=0); G.bar(.48, 3.34, .92, 3.46, 0, .012, 'PlateBlue')
    for u, z, w_, h in ((3.55, 3.75, .85, .55), (2.95, 4.25, .7, .35), (3.75, 2.75, .55, 1.0), (3.35, 2.9, .5, .55), (3.8, 1.9, .5, .7), (3.1, 3.5, .35, .4), (3.45, 2.2, .35, .35), (2.75, 3.75, .3, .25)): st.mark('brick', u, z, w_, h, None, 1., 'WallB')
    for u, z, w_, h, c in ((1.0, 2.2, 1.3, 2.2, (.765, .665, .485)), (.9, 5.4, 1.3, 1.1, (.57, .54, .48))): ochre(st, u, z, w_, h, c, .9, 'WallB')
    for u, z, w_, h in ((2.9, 5.1, .9, .5), (3.6, 4.7, .8, .6)): st.mark('flake', u, z, w_, h, (.43, .405, .365), 1., 'WallB'); st.mark('stain', u, z - .3, w_, h, None, .6, 'WallB')
    ze = 4.72; G.use(ct); ops = [Op(1.45, 1.75, .66, 1.95, reveal=.22), Op(5.15, 1.25, .92, 2.45, reveal=.22), Op(8.30, .65, 1.16, 3.05, reveal=.22)]; G.wall((0, 0, WING_D, ze), ops, 'WallC')
    for o_, b, pn in zip(ops, ((1, 4), (2, 4), (2, 4)), (0, 0, .5)): G.window(o_, 'FramePale', bars=b, dirty=.4, panel=pn); a, t = o_.w / 2 + .10, o_.z + o_.h + .08; G.sweep([(o_.u + a, o_.z), (o_.u + a, t), (o_.u + .10, t), (o_.u, t + .09), (o_.u - .10, t), (o_.u - a, t), (o_.u - a, o_.z)], [(0, 0), (0, .04), (.03, .06), (.06, .06), (.07, 0)]); G.sill(o_, .12, .10, .12)
    for u, z, w_, h in ((2.0, 3.6, 1.6, 1.0), (3.3, 3.7, 1.5, .8), (6.6, 2.2, 1.2, 2.2), (9.6, .8, 1.0, 3.6), (4.0, .4, 1.2, .8), (.5, 2.5, .6, 1.8)): ct.mark('flake', u, z, w_, h, None, 1., 'WallC')
    n = B.F[3]; a0, a1 = o - dn * -.30, p[4]; b0, b1 = q + dn * .30, q + dn * WING_D; ov = ct.nrm * .22; G.roof_plane([(*a0, 7.02), (*a1, 7.02), (*(b1 + ov), ze + .06), (*(b0 + ov), ze + .06)], 'RoofWing', .66, cross=1.7)
    G.use(ct).gutter(.30, WING_D, ze + .03, .20, .07, 'Zinc'); G.downpipe(.25, .3, 4.1, .13, .05, 'Zinc', (.45, ze - .03, .28)); G.downpipe(10.45, .3, 4.1, .13, .05, 'Zinc', (10.2, ze - .03, .28)); G.cable([(2.5, 4.6, .04), (3.0, 2.6, .10), (4.65, 1.4, .03)], .007, .05); G.cable([(.4, 4.35, .03), (5, 4.3, .03), (10.4, 4.4, .03)], .008, .01)
    c = q + dn * 4.6 + d * -2.0; G.use(Frame(c, d, 1, 'wing_vent')); zv = 5.6; G.put(lathe([(.09, 0), (.09, .55)], 12), 'Zinc', (0, zv, 0)); G.put(lathe([(.17, .55), (.0, .74)], 4), 'RoofWing', (0, zv, 0)); G.bar(-.2, zv - .1, .2, zv + .1, -.2, .2, 'RoofWing')
    # porch block behind the wing
    x = q + dn * WING_D - d * 1.45; po = [x, x + dn * 2.9, x + dn * 2.9 - d * 2.5, x - d * 2.5]; F = [seg('porch%d' % i, po[i], po[(i + 1) % 4]) for i in range(4)]; H = 5.05      # set back from the wing (photo 02 shows the end wall of the wing), clear of the villa
    for i, f in enumerate(F):
        G.use(f); f.m0 = f.m1 = K._bend(F[i - 1].d, f.d)
        if i == 0:
            o_ = Op(1.35, 1.15, .95, 1.75, reveal=.10); G.wall((0, 0, f.L, H), [o_], 'WallB', raised=[(np.r_[[(1.12, 3.35), (1.58, 3.35)], arc_path(1.35, 3.72, .46, .23, 12)], .03), (np.r_[[(1.17, 3.40), (1.53, 3.40)], arc_path(1.35, 3.70, .36, .18, 12)], -.05)]); G.window(o_, 'FrameOld', bars=(1, 1), dirty=.3); G.sweep(rect(.62, .85, 2.08, 3.12), [(-.12, 0), (-.12, .02), (0, .03), (.02, 0)], closed=True)
        else: G.wall((0, 0, f.L, H), [], 'WallB')
    G.wrap(F, 4.45, [(0, 0), (.04, .02), (.05, .08), (.02, .10), (0, .12)], edges=None, closed=True); G.wrap(F, H - .12, [(0, 0), (.30, .06), (.30, .12), (0, .14)], 'WallB', closed=True, drip=0); G.hip_roof(po, H + .02, 24, 'RoofWing', .6, over=.34)
    G.use(F[0]).downpipe(2.55, .3, 4.5, .12, .05, 'Zinc', (2.65, H - .05, .30))
    # square chimney-like piers at the inner corner
    x = q + dn * (WING_D - .15) - d * .2; G.use(Frame(x, d, 1, 'pier')); G.put(box(.62, 5.0, .62, .01), 'WallB', (-.3, 2.5, 0)); G.bar(-.72, 5.0, .12, 5.09, -.42, .42, 'Trim', .02)

# ------------------------------------------------------------------ wrought iron with C-scroll friezes: the fence of no. 1 and the forecourt gate share the pattern
def c_curve(m, z0, z1, r=.026):
    """One C between two rails, its back on the bar at x = 0, its curls near the middle of the bay."""
    h = m / 2; c = h - r * .72; mid = (z0 + z1) / 2; up = spiral(c, z1 - r - .012, r * .30, r, 200, .95, 13)[:-1]; back = [(.034, z1 - .016), (.018, z1 - .045), (.012, (z1 + mid) / 2), (.010, mid)]; P = np.r_[up, back]; return np.r_[P, (P[:-1] * [1, -1] + [0, 2 * mid])[::-1]]
def big_c(g, z0, z1):
    """Tall C-scroll filling a bay of width g: back on the bar at x = 0, open hooks at the far side (traced from the gate photo)."""
    k = A([(75, 25), (78, 43), (98, 53), (117, 42), (121, 22), (106, 5), (76, 0), (42, 12), (17, 48), (4, 90), (0, 120)]) * 1.; q = []
    p = np.r_[[2 * k[0] - k[1]], k, [(4, 150)]]
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, 5)[:-1]: a, b, c, d = p[i - 1:i + 3]; q.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    q = A(q + [k[-1]]); h = (z1 - z0) / 2; q = np.c_[.013 + q[:, 0] / 160 * g, z1 - q[:, 1] / 120 * h]; return np.r_[q, (q[:-1] * [1, -1] + [0, z0 + z1])[::-1]]
FINIAL = lathe([(.012, 0), (.020, .004), (.020, .020), (.013, .026), (.014, .045), (.022, .053), (.031, .060), (.031, .067), (.017, .073)] + [(.024 * math.sin(a), .096 - .024 * math.cos(a)) for a in np.linspace(.75, math.pi, 9)], 16)
def bar_unit(m, bars, friezes, top, w=.020, ball=.030, collar=True):
    """One bay: bar with ball finial at x = 0, C-scrolls to both sides."""
    q = [moved(box(w, b - a, w), (0, (a + b) / 2, 0)) for a, b in bars]
    if top: q.append(moved(lathe([(.010, -.07), (.024, -.062), (.024, -.050), (.012, -.042), (.012, -.030), (.020, -.026), (ball, 0), (ball * .72, ball * .72), (.002, ball)], 9), (0, top - ball, 0)))
    for z0, z1 in friezes:
        c = c_curve(m, z0, z1)
        for sg in (-1, 1): q.append(tube(np.c_[c * [sg, 1], np.zeros(len(c))], 0, wh=(.009, .012)))
        if collar: q.append(moved(box(.036, .024, .030, .004), (0, (z0 + z1) / 2, 0)))
    return merge(*q)
def post(G, u, h, w=.055, mat='Iron', bud=True, n=0.):
    G.bar(u - w / 2, .02, u + w / 2, h, n - w / 2, n + w / 2, mat, .004); G.bar(u - w * .8, h - .02, u + w * .8, h + .01, n - w * .8, n + w * .8, mat, .004)
    if bud: G.put(lathe([(.030, 0), (.034, .015), (.018, .03), (.020, .045), (.044, .075), (.047, .095), (.036, .13), (.014, .17), (.002, .19)], 12), mat, (u, h, n))
RAILS = (1.78, 1.58, .585, .405)
def iron_panel(G, a, b, foot=.30, mat='Iron', m=.133):
    k = max(1, round((b - a) / m)); g = (b - a) / k; un = bar_unit(g, [(foot, 1.79)], [(1.58, 1.78), (.405, .585)], 1.885); G.put(un, mat, [(a + g * (i + .5), 0, 0) for i in range(k)])
    for z in RAILS: G.bar(a, z - .009, b, z + .009, -.022, .022, mat, .003)
BASE_WALL = [(-.17, 0), (.17, 0), (.17, .17), (.145, .19), (.145, .235), (.165, .26), (.165, .30), (.12, .325), (-.12, .325), (-.165, .30), (-.165, .26), (-.145, .235), (-.145, .19), (-.17, .17)]
def isect(a, d, b, e): t = np.linalg.solve(np.c_[d, -e], A(b) - a); return a + d * t[0]
FN, FQ = 2.0, 4.24                                            # distance of the fence from the street wall and from the square front (survey)
def fence_line():
    a = A(S1) + nE * FN - dE * 1.1; c = isect(A(S1) + nE * FN, dE, A(C1) + nA * FQ, dA); b = isect(A(C1) + nA * FQ, dA, A(BEND) + nB * FQ, dB); e = A(BEND) + nB * FQ + dB * (GS - 1.52); return [a, c, b, e]
def fence(path):
    K.clear(); materials(); L = fence_line(); hull = [L[0], L[1], L[2], L[3], A(BEND) + dB * 9.6, A(BEND), A(C1), A(S1) - dE * 1.1]; B = K.Building([], hull, 2.); G = K.Geo('no1_fence', B, seed=5); o = B.origin
    fr = [seg(n, L[i] - o, L[i + 1] - o) for i, n in enumerate(('street', 'squareA', 'squareB'))]; uS = lambda u: u + 1.1
    def stretch(f, a, b, base=True, gate=False):
        G.use(f); k = max(1, round((b - a) / 1.77)); us = np.linspace(a, b, k + 1)
        for u in us: post(G, u, 1.88)
        for p, q in zip(us, us[1:]): iron_panel(G, p + .028, q - .028, .30 if base else .40)
        if base: G.put(extrude(BASE_WALL, a, b, 'u'), 'Stone'); f.mark('stain', (a + b) / 2, 0, b - a, .16, (.33, .34, .26), .6, 'Stone')
        if gate: G.bar(a + .03, .06, b - .03, .40, -.012, .012, 'Iron', .004); [G.bar(a + .03, z - .02, b - .03, z + .02, -.025, .025, 'Iron', .003) for z in (.07, .23, .39)]; G.tube([(a + .05, .42, -.03), (b - .05, 1.56, -.03)], .012, 'Iron', 6)
    E_, A_, B_ = fr; g0 = uS(11.05); stretch(E_, 0, g0); stretch(E_, g0 + .06, E_.L - .12, False, True)
    G.use(E_); G.put(box(.30, 1.0, .30, .012), 'Stone', (E_.L, .30, 0)); post(G, E_.L, 1.98, .08)
    stretch(A_, .16, A_.L); ub = float((A(BEND) + nB * FQ + dB * 2.78 - (L[2])) @ dB); w = 1.15; stretch(B_, 0, ub - w / 2 - .05); e1 = float((A(BEND) + nB * FQ + dB * 9.75 - L[2]) @ dB); stretch(B_, ub + w / 2 + .05, e1); stretch(B_, e1 + .06, B_.L - .10, False, True)
    # pedestrian gate in front of the door: solid lower panel, lock case, intercom on the left post
    G.use(B_); a, b = ub - w / 2, ub + w / 2
    for u in (a - .03, b + .03): post(G, u, 1.96, .07)
    G.bar(a + .02, .08, a + .06, 1.90, -.02, .02, 'Iron'); G.bar(b - .06, .08, b - .02, 1.90, -.02, .02, 'Iron'); G.tube([(a + .02, 1.88, 0), (a + .04, 1.94, 0), (a + .09, 1.93, 0)], .016, 'Iron', 6); G.tube([(b - .02, 1.86, 0), (b - .05, 1.92, 0), (b - .10, 1.90, 0)], .016, 'Iron', 6)
    iron_panel(G, a + .06, b - .06, .38); G.bar(a + .06, .08, b - .06, .38, -.010, .010, 'Iron', .003); G.sweep(rect(a + .10, .12, b - .10, .34), [(-.02, .010), (-.02, .018), (.01, .018), (.01, .010)], 'Iron', closed=True)
    G.bar(a + .015, .86, a + .075, 1.10, .02, .05, 'BoxDark', .008); G.put(lathe([(0, .06), (.018, .06), (.030, .045), (.028, .02), (.010, 0)], 12), 'RustPlate', (a + .055, 1.0, .05), ('u', 90)); G.bar(a - .19, 1.18, a - .075, 1.46, .02, .06, 'BoxDark', .006); [G.bar(a - .17 + .032 * i, 1.22 + .03 * j, a - .155 + .032 * i, 1.235 + .03 * j, .058, .063, 'Zinc', 0) for i in range(3) for j in range(4)]
    # planted strip behind the fence, stone path to the steps
    loc = lambda P: [(*(A(p) - o), .035) for p in P]; soil = [L[1] - nE * .2 - nA * .2, L[2] - nB * .18, L[3] - nB * .2, A(BEND) + dB * 9.6, A(BEND), A(C1)]; V = loc(soil); G.xyz(V, [K.tess([v[:2] for v in V])], 'Soil'); st = [L[0] - nE * .18, L[1] - nE * .18 - nA * .2, A(C1), A(S1) - dE * 1.1]; V = loc(st); G.xyz([(x, y, z + .004) for x, y, z in V], [K.tess([v[:2] for v in V])], 'Concrete')
    R = np.random.default_rng(3); K.material('Grass', color=(.27, .35, .15), rough=.8, two=True); K.material('GrassDry', color=(.46, .43, .25), rough=.9, two=True); q = A(soil); lo, hi = q.min(0), q.max(0); P = lo + R.random((26000, 2)) * (hi - lo); P = P[K.inside(P, q)]; c0 = A(BEND) + dB * 2.78; P = P[~((abs((P - c0) @ dB) < .8) & ((P - c0) @ nB > 0))] - o; thin = R.random(len(P)) < .55 + .45 * np.sin(P[:, 0] * 1.3) * np.cos(P[:, 1] * 1.7); P = P[thin]
    for m, sel in (('Grass', R.random(len(P)) < .8), ('GrassDry', None)):      # rough lawn between fence and house
        Q = P[sel] if sel is not None else P[R.random(len(P)) < .15]; k = len(Q); a = R.uniform(0, TAU, (k, 3)); h = R.uniform(.05, .15, (k, 3)); w = .006; e = R.normal(0, .05, (k, 3, 2)); b = np.stack([np.cos(a), np.sin(a)], -1) * w; f0 = Q[:, None] + R.normal(0, .025, (k, 3, 2)); V = np.stack([np.dstack([f0 - b, np.full((k, 3), .03)]), np.dstack([f0 + b, np.full((k, 3), .03)]), np.dstack([f0 + e, .03 + h])], 2).reshape(-1, 3); G.xyz(V, [np.arange(len(V)).reshape(-1, 3)], m)
    c = A(BEND) + dB * 2.78; V = [(*(c + dB * a + nB * n - o), .06) for a, n in ((-.75, FQ - .1), (.75, FQ - .1), (.75, 1.2), (-.75, 1.2))]; G.xyz(V, [K.tess([v[:2] for v in V])], 'Concrete')
    G.export(path); return B

# ------------------------------------------------------------------ villa at no. 2
def villa_materials():
    materials(); m, f = K.material, K.finish; f('Wall', 'render_smooth', (.845, .840, .815), flake=0, soot=.10, streaks=.30, plinth=.35, damp=.12, crack=.06, seed=21, atlas=4096); f('Trim', 'limestone', (.875, .865, .835), soot=.12, streaks=.25, plinth=.2, crack=.04, seed=22, atlas=2048)
    m('Tile', 'scales', (.27, .165, .15), res=2048); m('FrameBrown', 'wood_paint', (.235, .135, .10)); m('DoorBrown', 'wood_paint', (.215, .115, .085)); m('Granite', 'limestone', (.36, .295, .215), res=1024); m('GraniteEdge', 'limestone', (.45, .38, .285), res=512); m('SillRed', color=(.42, .17, .14), rough=.6); m('PipeBrown', color=(.20, .13, .11), rough=.5, metal=.2); m('PanelWhite', color=(.88, .88, .86), rough=.5); m('Stone', 'limestone', (.86, .85, .81))
def villa(path):
    K.clear(); villa_materials(); B = K.Building([], VILLA, 9.75); G = K.Geo('no2_villa', B, seed=8); Fr = max(B.F, key=lambda f: f.nrm @ nV); i0 = B.F.index(Fr); Lf, Rf, Bk = B.F[i0 - 1], B.F[(i0 + 1) % 4], B.F[(i0 + 2) % 4]; H = 9.75; G.use(Fr)
    x0, x1 = 2.67, 6.63; P = .13
    lo = [Op(u, 3.02, 1.30, 1.98, reveal=.22) for u in (1.47, 7.83)]; hi = [Op(u, 6.75, 1.32, 1.72, reveal=.22) for u in (1.47, 7.83)]; dr = Op(4.65, 2.42, 1.38, 2.78, 'arch', reveal=.34 + P); bd = Op(4.65, 6.42, 1.24, 2.12, reveal=.24 + P); sh = Op(7.76, .02, 1.86, 2.16, reveal=.16)
    G.wall((0, 0, Fr.L, H), lo + hi + [dr, bd, sh], raised=[(rect(x0, 0, x1, H), P)])
    for o in lo: G.window(o, 'FrameBrown', leaves=3, bars=(1, 1), transom=1.42, top=(3, 1), frame=.06, leaf=.045, curtain='sheer'); hood(G, o)
    for o in hi: G.window(o, 'FrameBrown', leaves=3, bars=(1, 1), transom=1.18, top=(3, 1), frame=.06, leaf=.045, curtain='none'); G.surround(o, .10, .025, steps=1)
    G.window(bd, 'FrameBrown', leaves=2, bars=(1, 1), transom=1.55, top=(2, 1), frame=.06, curtain='none')
    G.use(Fr); G.run(.0, x0, 6.60, profile('string', .15, .09), ends=('corner', 'cut')); G.run(x1, Fr.L, 6.60, profile('string', .15, .09), ends=('cut', 'corner')); G.run(x0, x1, 6.72, profile('string', .15, .09), n=P, ends=('return', 'return')); G.run(0, x0, 2.30, profile('string', .10, .04), ends=('corner', 'cut'), drip=.1); G.run(x1, Fr.L, 2.30, profile('string', .10, .04), ends=('cut', 'corner'), drip=.1)
    for z in (9.10,): G.run(0, x0, z, profile('string', .14, .07), ends=('corner', 'cut')); G.run(x1, Fr.L, z, profile('string', .14, .07), ends=('cut', 'corner')); G.run(x0, x1, z, profile('string', .14, .07), n=P)
    # arched door with stone surround and wall lanterns
    with G.at(0, 0, P):
        G.sweep(dr.head_path, architrave(.34, .09, 3)); r = .69
        for sg in (-1, 1): G.bar(4.65 + sg * .86 - .20, 4.36, 4.65 + sg * .86 + .20, 4.48, 0, .14, 'Trim', .012)
        for sg in (-1, 1):
            u = 4.65 + sg * 1.30; G.tube([(u, 4.20, 0), (u, 4.20, .12), (u, 4.12, .16)], .012, 'Iron', 6); G.put(lathe([(.035, 0), (.075, .20), (.08, .22), (.02, .30), (.012, .34)], 8), 'Iron', (u, 4.02, .16)); G.put(lathe([(.030, .02), (.068, .19)], 8), 'Glass_Lantern', (u + .0, 4.02, .16), None, 1.03); G.put(lathe([(.0, .04), (.022, .06), (.022, .12), (0, .15)], 8), 'Lamp', (u, 4.02, .16))
    n = -dr.reveal; nb = n + .09; G.sweep(dr.head_path, [(-.08, n), (-.08, nb), (.004, nb), (.004, n)], 'DoorBrown'); q = K.inset(dr.poly, .076); G.plate(q, n, n + .05, 'DoorBrown')
    for sg in (-1, 1):
        for z0, z1 in ((2.60, 3.20), (3.30, 4.30)): a, b = sorted((4.65 + sg * .06, 4.65 + sg * .54)); G.sweep(rect(a, z0, b, z1), [(-.05, n + .05), (-.05, n + .06), (-.02, n + .075), (0, n + .05)], 'DoorBrown', closed=True)
        w = [(4.65 + sg * .06, 4.42), (4.65 + sg * .54, 4.42)] + [(4.65 + sg * .54 * math.cos(a), 4.50 + .54 * math.sin(a)) for a in np.linspace(.1, 1.42, 9)]; w = A(w) if sg > 0 else A(w)[::-1]; G.plate(w, n + .045, n + .056, 'Glass_Dirty')
    G.bar(4.63, 2.45, 4.67, 5.0, n + .05, n + .08, 'DoorBrown'); G.bar(4.70, 3.30, 4.73, 3.60, n + .07, n + .12, 'Steel', .008)
    # balcony on consoles, with slab balusters in two panels
    b0, b1, bz, d = 3.48, 5.82, 6.42, 1.05 + P; G.run(b0, b1, bz - .26, [(0, 0), (.03, .03), (.03, .10), (.10, .16), (.10, .24), (0, .26)], n=d - .10, back=0, drip=.5); G.sheet(b0, b1, bz - .005, d - .10, 'Stone', True); G.sheet(b0, b1, bz - .26, d - .10, 'Trim')
    for u in (3.72, 5.58): q = [(0, -1.05), (.10, -1.02), (.16, -.86), (.20, -.55), (.34, -.30), (.62, -.16), (.86, -.10), (.86, 0), (0, 0)]; G.put(extrude(A(q) * [.95, 1.05], -.12, .12, 'u'), 'Trim', (u, bz - .26, P))
    q = [(0, -.72), (.10, -.70), (.16, -.42), (.30, -.12), (.34, 0), (0, 0)]; G.put(extrude(q, -.13, .13, 'u'), 'Trim', (4.65, bz - .30, P)); [G.bar(4.65 + x - .025, bz - .92, 4.65 + x + .025, bz - .40, P + .12, P + .20, 'Trim', .01) for x in (-.07, .07)]
    def para(a, b, lb=False):
        G.bar(a, bz, b, bz + .16, d - .24, d - .06, 'Trim', .008); G.bar(a - .02, bz + .86, b + .02, bz + .98, d - .28, d - .02, 'Trim', .012)
    para(b0 + .02, b1 - .02)
    for u, w in ((b0 + .13, .26), (4.65, .24), (b1 - .13, .26)): G.bar(u - w / 2, bz, u + w / 2, bz + .88, d - .26, d - .04, 'Trim', .01)
    for a, b in ((b0 + .26, 4.53), (4.77, b1 - .26)): G.put(box(.115, .72, .09, .008), 'Trim', [(a + (b - a) * (i + .5) / 4, bz + .51, d - .15) for i in range(4)])
    for u in (b0 + .11, b1 - .11):
        G.bar(u - .09, bz, u + .09, bz + .16, P, d - .24, 'Trim', .008); G.bar(u - .13, bz + .86, u + .13, bz + .98, P, d - .2, 'Trim', .012); G.put(box(.09, .72, .115, .008), 'Trim', [(u, bz + .51, P + .14 + .20 * i) for i in range(4)])
    # stair: ten risers between pedestals with urns, four wider ones below
    rs = 2.42 / 14; tr = .29; nst = P + .55
    for i in range(14):
        z = 2.42 - rs * i; w = .88 if i < 10 else .88 + .16 + .11 * (i - 9); n1 = nst + tr * i; G.bar(4.65 - w, 0, 4.65 + w, z, 0 if i == 0 else n1 - tr - .05, n1, 'Granite', .006); G.bar(4.65 - w - .01, z - .035, 4.65 + w + .01, z, n1 - .02, n1 + .025, 'GraniteEdge', .006)
    for sg in (-1, 1):
        u = 4.65 + sg * 1.06; n2 = nst + tr * 9 + .10; q = [(0, 0), (n2 - .3, 0), (n2 - .3, 1.10), (nst + .1, 2.75), (0, 2.75)]; G.put(extrude(q, -.15, .15, 'u'), 'Wall', (u, 0, 0)); G.sweep([(0, 0)], [(0, 0)]) if False else None
        G.put(loft([[(u - .18, z, nn), (u + .18, z, nn), (u + .18, z + .10, nn), (u - .18, z + .10, nn)] for z, nn in ((2.75, 0.02), (2.75, nst + .1), (1.10, n2 - .3))]), 'Trim'); G.bar(u - .22, 0, u + .22, 1.36, n2 - .42, n2 + .02, 'Wall', .01); G.bar(u - .27, 1.36, u + .27, 1.46, n2 - .47, n2 + .07, 'Trim', .02)
        G.put(lathe([(.13, 0), (.13, .03), (.05, .07), (.045, .12), (.09, .17), (.165, .27), (.18, .36), (.165, .42), (.215, .47), (.215, .50), (.17, .50), (.14, .44), (0, .42)], 24), 'Trim', (u, 1.46, n2 - .2)); G.put(_LOBE, 'Trim', [(u + .165 * math.sin(a), 1.77, n2 - .2 + .165 * math.cos(a)) for a in np.arange(12) * TAU / 12], None, (.02, .06, .02))
    # basement door and window under a small tiled canopy, meter cupboard
    G.window(Op(7.76, .02, 1.86, 2.16, reveal=.16), 'FrameBrown', leaves=2, bars=(1, 1), frame=.06, leaf=.05, curtain='none'); G.bar(7.72, .02, 8.66, .74, -.16, -.02, 'Wall'); f = Fr; a, b = f.o + f.d * 6.70, f.o + f.d * 8.95; G.roof_plane([(*a, 2.86), (*b, 2.86), (*(b + f.nrm * .75), 2.52), (*(a + f.nrm * .75), 2.52)], 'Tile', None); G.bar(6.72, 2.42, 8.93, 2.50, .66, .73, 'FrameBrown'); [G.tube([(u, 2.40, .03), (u, 2.46, .70)], 0, 'FrameBrown', wh=(.07, .09)) for u in (6.85, 7.8, 8.8)]
    G.bar(3.02, .85, 3.40, 1.40, P, P + .02, 'PanelWhite', .004)
    for u in (x0 - .05, x1 + .05): G.downpipe(u, .15, 9.0, .06, .04, 'PipeBrown', None, shoe=False)
    # sides and back: only a strip of the side towards no. 1 shows in the photos
    for f, us in ((Lf, (1.9, 4.8, 7.7)), (Rf, (2.2, 7.2)), (Bk, (1.9, 4.65, 7.4))):
        G.use(f); ops = [Op(f.L - u, 3.02, 1.15, 1.85, reveal=.20) for u in us] + [Op(f.L - u, 6.75, 1.15, 1.72, reveal=.20) for u in us]; G.wall((0, 0, f.L, H), ops)
        for o in ops: G.window(o, 'FrameBrown', leaves=2, bars=(1, 1), transom=o.h - .5, top=(2, 1), frame=.06); G.surround(o, .11, .03, steps=1); G.sill(o, .10, .06, .06, 'SillRed' if f is Lf else 'Trim')
        for z, h, dd in ((6.60, .15, .09), (2.30, .10, .04), (9.10, .14, .07)): G.run(0, f.L, z, profile('string', h, dd), ends=('corner', 'corner'), drip=.2)
    G.use(Lf).downpipe(Lf.L - .35, .15, 8.9, .10, .05, 'Zinc', (Lf.L - .35, 9.6, .55)); G.ac_unit(1.0, 2.9)
    fr = [Fr, Rf, Bk, Lf]; G.wrap(fr, H - .10, [(0, 0), (.70, 0), (.70, .02), (0, .02)], 'Timber', closed=True, drip=0); G.wrap(fr, H - .14, [(.66, 0), (.72, 0), (.72, .16), (.66, .16)], 'FrameBrown', closed=True, drip=0)
    for f in fr: k = round(f.L / .6); G.use(f).put(extrude([(0, 0), (0, -.13), (.60, -.09), (.66, 0)], -.045, .045, 'u'), 'FrameBrown', [(f.L * (i + .5) / k, H - .08, 0) for i in range(k)]); G.gutter(-.6, f.L + .6, H + .02, .71, .065, 'PipeBrown')
    G.hip_roof([p for p in B.p], H + .04, 23, 'Tile', None, over=.74); G.chimney(-1.2, -1.5, H + .9, H + 3.0, .7, .5, 'Brick', 1); G.export(path); return B
def hood(G, o):
    """Moulded window head on two fluted consoles with small acroteria."""
    u, z = o.u, o.z + o.h; w = o.w / 2; G.bar(u - w - .16, z + .02, u + w + .16, z + .28, 0, .05, 'Trim', .006); G.run(u - w - .22, u + w + .22, z + .28, profile('cornice', .20, .20)); G.sill(o, .10, .08, .10)
    for sg in (-1, 1): x = u + sg * (w + .10); G.bar(x - .11, z - .22, x + .11, z + .28, 0, .10, 'Trim', .01); [G.bar(x + k * .06 - .018, z - .18, x + k * .06 + .018, z + .18, .09, .12, 'Trim', .006) for k in (-1, 0, 1)]; G.bar(x - .13, z + .20, x + .13, z + .28, 0, .14, 'Trim', .01)
    for x, s in ((u - w - .06, .11), (u, .16), (u + w + .06, .11)): G.put(extrude([(x - s, z + .48), (x + s, z + .48), (x, z + .48 + s * .75)], .02, .15), 'Trim')

# ------------------------------------------------------------------ forecourt of no. 2: bronze-painted double gate, white boundary walls, paving
def court_outline():
    loc = lambda u, d: GATE + dB * u + nB * d; return [loc(-1.75, .02), loc(1.75, .02), loc(1.75, -9.5), VF + dV * VW, VF, loc(-7.25, -13.2), loc(-3.85, -4.0), loc(-1.75, -3.4)]
def own_textures():
    """Two generated textures this script adds to the kit's set: black iron dry-brushed with copper, and plated chestnut bark."""
    d = os.path.join(K.SCRATCH, 'own_tex'); os.makedirs(d, exist_ok=True); n = 1024; fn, sm = K.fnoise, K.smooth
    if not hasattr(K, '_file0'): K._file0 = K._file; K._file = lambda t, kind, res=2048: os.path.join(d, '%s_%s.png' % (t, kind)) if t in ('gate_bronze', 'bark') else K._file0(t, kind, res)
    K.TILE.update(gate_bronze=.45, bark=1.1)
    def save(nm, kind, a):
        im = K.bpy.data.images.new(nm, n, n); im.colorspace_settings.name = 'sRGB' if kind == 'color' else 'Non-Color'; px = np.ones((n, n, 4), np.float32); px[..., :3] = a if np.ndim(a) == 3 else np.repeat(np.asarray(a)[..., None], 3, -1); im.pixels.foreach_set(np.clip(px, 0, 1).ravel()); im.filepath_raw = os.path.join(d, '%s_%s.png' % (nm, kind)); im.file_format = 'PNG'; im.save(); K.bpy.data.images.remove(im)
    for nm in ('gate_bronze', 'bark'):
        if os.path.exists(os.path.join(d, nm + '_rough.png')): continue
        if nm == 'gate_bronze':
            a = .8 * fn(n, 2.0, 1, 30, 301) + .75 * fn(n, .9, 30, 420, 302, ax=.5, ay=.10) + .35 * fn(n, .6, 60, 400, 305); k = .85 * sm(a, .3, 2.6); f = fn(n, .8, 40, 300, 303); c = np.array([.125, .100, .092]) * (1 + .10 * f)[..., None] * (1 - k[..., None]) + k[..., None] * np.array([.49, .315, .235]) * (1 + .08 * f)[..., None]; h = .00006 * fn(n, 1.0, 20, 200, 304) + .00006 * k; r = .52 - .08 * k + .03 * f; m = .25 + .15 * k
        else:
            a = np.abs(fn(n, 1.7, 5, 90, 311, ax=.22)); b = np.abs(fn(n, 1.7, 5, 70, 312, ax=.8)); cr = np.maximum(1 - sm(a, .05, .55), .8 * (1 - sm(b, .02, .22))); f = fn(n, .9, 30, 400, 313); g = fn(n, 2.2, 1, 30, 314); c = np.array([.40, .345, .30]) * (1 + .10 * f + .10 * g)[..., None] * (1 - .72 * cr)[..., None]; h = -.010 * cr + .0006 * f; r = .92 - .02 * f; m = np.zeros((n, n))
        save(nm, 'color', c); save(nm, 'normal', K.normal_map(h, K.TILE[nm])); save(nm, 'rough', np.stack([np.ones((n, n)), r, m], -1))
def tarp(G):
    """White banner cloth gathered on the left leaf and tied with string, as in the photo; blank on purpose."""
    S = [(1.965, .13, .335, .05), (1.80, .125, .325, .06), (1.60, .115, .315, .065), (1.42, .125, .295, .055), (1.335, .150, .265, .040), (1.29, .150, .270, .040), (1.20, .115, .305, .055), (1.0, .075, .345, .070), (.80, .035, .390, .075), (.66, .005, .425, .075), (.60, -.005, .440, .070), (.585, .0, .30, .055), (.45, -.02, .245, .055), (.25, -.045, .200, .055), (.12, -.055, .175, .045), (.05, -.04, .15, .03), (.012, -.03, .18, .015)]; k = 56; R = []
    zs = A([q[0] for q in S])[::-1]; zz = np.unique(np.r_[np.linspace(.012, 1.965, 70), zs])[::-1]; at = lambda j: np.interp(zz, zs, A([q[j] for q in S])[::-1])
    for z, a, b, d in zip(zz, at(1), at(2), at(3)):
        t = np.arange(k) * TAU / k; w = 1 + .10 * np.sin(5 * t + 1.3 * math.sin(z * 3)) + .07 * np.sin(11 * t + z * 4); lo = z + (.07 * (np.cos(t) + 1) / 2 if .56 < z < .70 else 0); R.append(np.c_[(a + b) / 2 + (b - a) / 2 * np.cos(t) * (1 + .03 * np.sin(7 * t + z * 9)), np.broadcast_to(lo, k), .085 + d * np.sin(t) * w])
    V, F = loft([[tuple(p) for p in q] for q in R]); G.add(V, F, 'Tarp'); ring = tube(np.c_[circle(.2075, 0, .062, 24), np.zeros(24)], .004, 6, closed=True); G.tube([(.2075 + .064 * math.cos(x), 1.312 + .004 * math.sin(3 * x), .085 + .048 * math.sin(x)) for x in np.linspace(0, TAU, 26)], .004, 'Twine', 6); [G.tube([(.21, 1.31, .135), (.205 + .02 * j, 1.26, .150), (.20 + .012 * j, 1.20 - .02 * j, .150)], .003, 'Twine', 5) for j in (-1, 0, 1)]
    for u, z, nn in ((.075, .66, .158), (.10, .47, .142), (.05, .27, .143), (.03, .11, .131)): G.put(tube(np.c_[circle(0, 0, .010, 14), np.zeros(14)], .003, 6, closed=True), 'Copper', (u, z, nn))
def court(path):
    K.clear(); villa_materials(); own_textures(); K.material('GateBronze', 'gate_bronze', res=1024); K.material('Copper', color=(.62, .38, .26), rough=.35, metal=.7); K.material('Brass', color=(.62, .50, .28), rough=.4, metal=.7); K.material('Tarp', color=(.84, .86, .88), rough=.42); K.material('Twine', color=(.62, .54, .38), rough=.9); K.material('Soil', color=(.20, .165, .13), rough=1.); K.material('Twig', color=(.13, .10, .08), rough=.9); K.material('Paving', 'limestone', (.735, .690, .645), res=2048); K.material('PavingB', 'limestone', (.700, .660, .620), res=2048); 
    t, n = dB, nB; loc = lambda u, d: GATE + t * u + n * d; P = court_outline(); B = K.Building([], P, 2.6); o = B.origin; G = K.Geo('no2_court', B, seed=9); f = Frame(GATE - t * 1.39 - o, t, 2.78, 'gate'); G.use(f); M = 'GateBronze'
    ga = .162
    for a, b, sg in ((.07, 1.375, -1), (1.405, 2.71, 1)):
        k = 8; g = (b - a - .07) / k; un = bar_unit(g, [(.05, 1.92)], [(1.715, 1.915), (.425, .625)], None, .024); un = merge(un, moved(FINIAL, (0, 1.927, 0))); G.put(un, M, [(a + .035 + g * (i + .5), 0, 0) for i in range(k)])
        for i in range(-1, k):                                  # one tall C per bay, turned left and right in turn
            x0, sx = (a + .035 + g * (i + 1.5), -1) if i % 2 else (a + .035 + g * (i + .5), 1); q = big_c(g, .062, .318) * [sx, 1] + [x0, 0]
            if a + .02 < q[:, 0].min() and q[:, 0].max() < b - .02: G.put(tube(np.c_[q, np.zeros(len(q))], 0, wh=(.009, .014)), M)
        for z in (.05, .33, .425, .625, 1.715, 1.915): G.bar(a, z - .012, b, z + .012, -.022, .022, M, .003); G.put(lathe([(0, -.0), (.010, 0), (.007, .006), (0, .008)], 8), M, [(a + .035 + g * (i + .5), z, .022) for i in range(k)], ('u', 90))
        for u in (a + .018, b - .018): G.bar(u - .02, .03, u + .02, 1.93, -.022, .022, M, .004)
        x = a if sg < 0 else b; G.tube([(x - sg * .02, 1.92, 0), (x - sg * .005, 2.02, 0), (x - sg * .04, 2.055, 0), (x - sg * .085, 2.03, 0)], .024, M, 8)
    G.bar(1.36, .02, 1.42, 1.98, -.018, .045, M, .004)
    for z, w, h in ((1.975, .045, .014), (1.989, .052, .012), (2.001, .062, .022), (2.023, .054, .010)): G.bar(1.39 - w, z, 1.39 + w, z + h, .015 - w, .015 + w, M, .004)
    G.put(lathe([(.034, 0), (.047, .012), (.046, .026), (.028, .036), (.024, .058), (.036, .068), (.046, .080), (.047, .098), (.036, .126), (.018, .150), (.006, .166), (0, .172)], 18), M, (1.39, 2.033, .015))
    G.bar(1.425, .90, 1.502, 1.28, -.012, .030, M, .005); G.put(lathe([(0, .0), (.022, 0), (.022, .006), (.010, .012), (0, .013)], 18), M, (1.452, 1.115, .030), ('u', 90)); G.put(extrude(np.r_[arc_path(1.4635, 1.22, .056, .028, 12), arc_path(1.4635, .955, .056, .028, 12) * [-1, -1] + [2 * 1.4635, 2 * .955]], .030, .034, 'n'), M); G.bar(1.448, .985, 1.462, 1.02, .033, .037, 'Brass', 0)
    G.tube([(1.452, 1.115, .034), (1.455, 1.112, .070), (1.50, 1.095, .082), (1.545, 1.100, .080), (1.585, 1.075, .074), (1.60, 1.050, .070)], [.009, .010, .010, .013, .012, .005], 'Copper', 10); tarp(G)
    for u, h, r in ((-.02, 2.08, .055), (2.80, 2.43, .062)): G.put(lathe([(r, 0), (r, h), (r + .006, h), (r + .006, h + .03), (0, h + .035)], 18), M, (u, 0, .02))
    for u, z in ((.04, .40), (.04, 1.62), (2.74, .40), (2.74, 1.62)): G.bar(u - .06, z - .04, u + .06, z + .04, -.03, .03, M, .006)
    G.bar(-.1, 0, 2.88, .03, -.14, .14, 'PavingB', .008)
    def wall(a, b, h=2.45, th=.24, foot=True):
        a, b = A(b) - o, A(a) - o; m_ = unit(b - a); m_ = A([m_[1], -m_[0]]) * th; a, b = a + m_, b + m_; w = seg('w', a, b);    # face and foot towards the court
        G.use(w); G.wall((0, 0, w.L, h), [], n=0); r = seg('wb', b - w.nrm * th, a - w.nrm * th); G.use(r); G.wall((0, 0, r.L, h), []); G.use(w); [G.bar(u - .01, 0, u + .01, h, -th, 0, 'Wall', 0) for u in (0, w.L)]; G.bar(-.07, h, w.L + .07, h + .11, -th - .045, .045, 'Trim', .015); foot and G.run(0, w.L, 0, [(.10, 0), (.10, .14), (.06, .18), (0, .18)], 'Trim', ends=('return', 'return'), drip=0)
        for u in np.arange(1.9, w.L - .5, 2.4): G.bar(u - .16, 0, u + .16, h, 0, .05, 'Wall', .006)
    wall(loc(1.66, .02), loc(1.60, -.45), 2.20, foot=False); wall(loc(1.60, -.45), loc(.98, -4.0), 2.06); wall(loc(.98, -4.0), loc(1.35, -9.6), 2.06); wall(loc(-1.62, -1.55), loc(-1.62, -.12), 1.96); G.use(Frame(loc(-1.76, -.6) - o, n, .8, 'pier')); 
    # paving in stone slabs with narrow joints
    V = [(*(p - o), .010) for p in A(P)]; G.xyz(V, [K.tess([v[:2] for v in V])], 'Concrete'); q = A(P) - o; s = [.60, .60]; hb = A([(1, 0), (0, 1)]); mn, mx = -22, 22
    for i in range(mn, mx):
        for j in range(mn, mx):
            c = GATE - o + t * (i * .60) + n * (j * .60 + (.3 if i % 2 else 0)); cs = [c + t * a + n * b for a, b in ((-.297, -.297), (.297, -.297), (.297, .297), (-.297, .297))]
            ins = K.inside(cs, q)
            if np.hypot(*(c - (loc(.42, -4.4) - o))) < 1.0 or not ins.any(): continue
            cs = cs if K.area2(cs) > 0 else cs[::-1]; mt = 'Paving' if (i * 7 + j * 3) % 5 else 'PavingB'
            if ins.all(): G.xyz([(*p, .022) for p in cs] + [(*p, .0) for p in cs], [[[0, 1, 2, 3], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]], mt); continue
            for x in range(6):
                for y in range(6):
                    c2 = c + t * ((x - 2.5) * .099) + n * ((y - 2.5) * .099); k2 = A([c2 + t * a + n * b for a, b in ((-.0495, -.0495), (.0495, -.0495), (.0495, .0495), (-.0495, .0495))])
                    if K.inside([c2], q)[0]: k2 = k2 if K.area2(k2) > 0 else k2[::-1]; G.xyz([(*p, .022) for p in k2], [[[0, 1, 2, 3]]], mt)
    c = loc(.42, -4.4) - o; a = np.arange(24) * TAU / 24; V = [(c[0] + 1.02 * math.cos(x) * (1 + .06 * math.sin(3 * x)), c[1] + 1.02 * math.sin(x), .045) for x in a]; G.xyz(V, [K.tess([v[:2] for v in V])], 'Soil'); G.use(Frame(loc(.2, -1.0) - o, t, 1, 'cover')); G.put(lathe([(0, .030), (.33, .030), (.33, .025), (.36, .025)], 28), 'RustPlate', (0, 0, 0))
    R = np.random.default_rng(12)                                   # fallen twigs and withered flower stalks
    for _ in range(110):
        c = GATE - o + t * R.uniform(-4, 1.2) + n * -R.uniform(.4, 11)
        if K.inside([c], q)[0]: a, L = R.uniform(0, TAU), R.uniform(.04, .16); G.xyz(*tube([(*(c + A([math.cos(a + b), math.sin(a + b)]) * L * s), .028 + .006 * s) for s, b in ((-.5, 0), (0, .2), (.5, .5))], .004, 4), 'Twig')
    G.export(path); return B

# ------------------------------------------------------------------ old horse chestnut in the forecourt (trunk with two stems; crown size from the square photo)
def tree(path):
    K.clear(); materials(); own_textures(); K.material('Bark', 'bark', (.285, .240, .205), res=1024, nk=1.5); K.material('LeafA', color=(.25, .37, .11), rough=.55, two=True); K.material('LeafB', color=(.33, .45, .15), rough=.55, two=True)
    r = np.random.default_rng(4); p = GATE + dB * .42 - nB * 4.4; B = K.Building([], [p + A(v) * .5 for v in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 15.5); G = K.Geo('no2_tree', B, seed=2); tips = []
    def bark(P, R, m=110):
        """Stem with plated bark: vertical ridges broken into plates, 5 to 25 mm deep."""
        P = np.array(P, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; z = np.linspace(0, s[-1], int(s[-1] / .022)); C = np.c_[[np.interp(z, s, P[:, i]) for i in range(3)]].T; q = np.interp(z, s, R)[:, None]; a = np.linspace(0, TAU, m, endpoint=False)[None]; zz = z[:, None]
        wob = a + .10 * np.sin(zz * 3.1 + 2) + .06 * np.sin(zz * 7.7 + a * 3); g = np.abs(np.sin(wob * 13 + .8 * np.sin(zz * 5 + a * 4))) ** .55; h = np.abs(np.sin(zz * 21 + 2.6 * np.sin(np.floor(wob * 13 / np.pi) * 2.4) + 1.2 * np.sin(a * 9))) ** .45; n = r.normal(0, 1, (len(z), m)); n = (n + np.roll(n, 1, 0) + np.roll(n, 1, 1) + np.roll(n, -1, 0)) / 4
        rr = q * (1 + .05 * np.sin(a * 2 + zz) + .035 * np.sin(a * 5 - zz * 1.7)) + .024 * (g * h - .6) + .004 * n; V = np.stack([C[:, :1] + rr * np.cos(a), C[:, 1:2] + rr * np.sin(a), np.repeat(C[:, 2:], m, 1)], -1).reshape(-1, 3); i = np.arange(len(z) - 1)[:, None] * m; j = np.arange(m)[None]; j1 = (j + 1) % m; G.xyz(V, [np.stack([i + j, i + j1, i + m + j1, i + m + j], -1).reshape(-1, 4)], 'Bark')
    def limb(a, d, L, r0, r1, lv):
        d = d / np.linalg.norm(d); k = 7; P = [A(a)]; v = d.copy()
        for i in range(k): v = v + r.normal(0, .10, 3) + [0, 0, .045]; v /= np.linalg.norm(v); P.append(P[-1] + v * L / k)
        bark(P, np.linspace(r0, r1, k + 1)) if lv < 1 else G.xyz(*tube(P, np.linspace(r0, r1, k + 1), 8 if lv < 2 else 5), 'Bark')
        if lv >= 3: tips.extend(P[2:]); return
        for i in range((3, 5, 5)[lv]):
            j = r.integers(3, k + 1) if i else k; s = np.cross(v, r.normal(size=3)); s /= np.linalg.norm(s); limb(P[j], v * .75 + s * (.75 if lv else .5) + [0, 0, .10], L * r.uniform(.50, .68), (r1 if j == k else r0 * .55) * .9, r1 * .40, lv + 1)
    u3, n3 = A([*dB, 0]), A([*nB, 0]); t = np.linspace(0, 1, 9); bark([(0, 0, -.1), (0, 0, .12), (.02, 0, .5), (.03, .02, 1.4), (.02, .05, 2.35), (.02, .05, 2.75), (.02, .05, 3.0)], [.58, .47, .38, .34, .355, .27, .03], 150)
    limb(A([0, 0, 2.35]) - u3 * .13, A([0, 0, 1.]) - u3 * .10, 5.4, .30, .19, 0); limb(A([0, 0, 2.2]) + u3 * .22, A([0, 0, 1.]) + u3 * .10 - n3 * .05, 5.0, .225, .15, 0); limb(A([0, 0, 5.2]) + n3 * .1, A([0, 0, .7]) + n3 * .8, 3.4, .13, .07, 1); limb(A([0, 0, 5.4]) - u3 * .3, A([0, 0, .6]) - u3 * .9, 3.3, .13, .07, 1); limb(A([0, 0, 5.0]) + u3 * .4, A([0, 0, .6]) + u3 * .9 - n3 * .3, 3.3, .12, .07, 1)
    c = A([0, 0, 9.9]) - u3 * 1.0; R = A([4.8, 4.8, 5.7]); T = A(tips); T = T[(((T - c) / R) ** 2).sum(1) < 1.25]; w = r.normal(size=(8600, 3)); w /= np.linalg.norm(w, axis=1)[:, None]; w = w[w[:, 2] > -.86]; lump = 1 + .10 * np.sin(w[:, 0] * 7 + 1) * np.cos(w[:, 1] * 6) + .07 * np.sin(w[:, 2] * 9 + w[:, 0] * 5); Q = c + w * R * (lump * r.uniform(.70, 1.0, len(w)) ** .6)[:, None]; pts = np.r_[T[r.integers(0, len(T), 1500)] + r.normal(0, .25, (1500, 3)), Q]
    side = pts @ u3 < .3; pts = pts[pts[:, 2] > np.where(side, 5.9, 4.8)]; sh = A([0, 0, 0]) + np.c_[r.normal(0, .30, (150, 2)), r.uniform(2.6, 5.0, 150)]; pts = np.r_[pts, sh + u3 * .15]
    lf = [(0, 0, 0), (.055, .10, .012), (.045, .17, .0), (0, .23, -.03), (-.045, .17, 0), (-.055, .10, .012)]; one = []
    for a in (-100, -58, -20, 20, 58, 100): b = math.radians(a); s = 1 - abs(a) / 260; one.append(A([(x * math.cos(b) + y * math.sin(b), -x * math.sin(b) + y * math.cos(b), z - .10 * y) for x, y, z in lf]) * s)
    V0 = np.concatenate(one); F0 = np.concatenate([np.array([[0, 5, 4], [0, 4, 3], [0, 3, 2], [0, 2, 1]]) + 6 * i for i in range(6)])
    for m, sel in (('LeafA', r.random(len(pts)) < .55),):
        for mat, s in ((m, sel), ('LeafB', ~sel)):
            P = pts[s]; k = len(P); out = (P - c) / R; out /= np.linalg.norm(out, axis=1)[:, None] + 1e-6; nz = out * .8 + A([0, 0, .55]) + r.normal(0, .30, (k, 3)); nz /= np.linalg.norm(nz, axis=1)[:, None]; x = np.cross(nz, r.normal(size=(k, 3))); x /= np.linalg.norm(x, axis=1)[:, None]; y = np.cross(nz, x); sc = np.where(P[:, 2] < 4.95, .55, 1.) * r.uniform(.95, 1.45, k); sc = sc[:, None, None]; W = P[:, None] + sc * (V0[None, :, :1] * x[:, None] + V0[None, :, 1:2] * y[:, None] + V0[None, :, 2:] * nz[:, None]); G.xyz(W.reshape(-1, 3), [(F0[None] + len(V0) * np.arange(k)[:, None, None]).reshape(-1, 3)], mat)
    G.export(path); return B

# ------------------------------------------------------------------ low plain range behind no. 1 and no. 2 (south part of way 459100712): no photo shows it
def rear(path):
    K.clear(); villa_materials(); K.finish('Wall', 'render_smooth', (.70, .66, .57), soot=.35, streaks=.5, plinth=.9, seed=31, atlas=2048); P = [(-90.22, -20.34), (-102.15, -20.13), (-122.61, -19.90), (-122.11, -28.70), (-90.01, -28.22)]; B = K.Building([], P, 4.6); G = K.Geo('no2_rear', B, seed=6)
    for f in B.F:
        G.use(f); k = max(1, int(f.L // 3.6)); ops = [Op(f.L * (i + .5) / k, 1.2, 1.1, 1.7, reveal=.2) for i in range(k)] if f.L > 5 else []; G.wall((0, 0, f.L, 4.6), ops); [(G.window(o, 'FrameBrown', bars=(1, 3), dirty=.3), G.sill(o)) for o in ops]
    q = [p for i, p in enumerate(B.p)]; q = [B.p[i] for i in range(len(B.p)) if np.hypot(*(B.p[i] + B.origin - A((-102.15, -20.13)))) > .5]; G.hip_roof(q, 4.62, 17, 'RoofRust', .62, over=.35); G.wrap(B, 4.44, profile('string', .18, .14), drip=.4); G.export(path); return B

# ------------------------------------------------------------------ cast-concrete passage gate with folk rosettes (photos no2_villa/05-07; its place on the square is not known)
def passage(path):
    K.clear(); materials(); K.finish('Cast', 'plinth', (.455, .440, .405), soot=.65, streaks=.9, plinth=.35, damp=.4, crack=.15, seed=41, atlas=2048); W, D = 2.52, .95; B = K.Building([], [(-W / 2 - .55, -D / 2 - .1), (W / 2 + .55, -D / 2 - .1), (W / 2 + .55, D / 2 + .1), (-W / 2 - .55, D / 2 + .1)], 3.1); G = K.Geo('passage_gate', B, seed=1); f = Frame((-W / 2, -D / 2), (1, 0), W, 'front'); bk = Frame((W / 2, D / 2), (-1, 0), W, 'back'); pw = .175; top = 3.10
    def star(u, z, r=.125):
        G.put(lathe([(0, 0), (r, 0), (r, .035), (r * .93, .045), (r * .88, .030), (0, .030)], 36), 'Cast', (u, z, 0), ('u', 90)); pet = loft([[(-w, y, 0), (0, y, h), (w, y, 0)] for y, w, h in ((.0, .001, .001), (.25, .10, .05), (.5, .135, .07), (.75, .10, .05), (1., .001, .001))], closed=False, caps=False)
        for i in range(6): a = 60 * i; G.put(pet, 'Cast', (u, z, .030), ('n', a), (r * .88, r * .88, .25)); b = math.radians(a + 30); c0 = (u + r * .76 * math.sin(b), z + r * .76 * math.cos(b), .030); G.put(moved(pet, (0, -.5, 0)), 'Cast', c0, ('n', a + 120), (r * .55, r * .80, .20))
    for F in (f, bk):
        G.use(F); G.rng
        for u in (pw / 2, W - pw / 2):
            G.bar(u - pw / 2, 0, u + pw / 2, 2.62, -pw, 0, 'Cast', .012); k = 26; z = np.linspace(.45, 2.45, k); zz = A([(u + (.030 if i % 2 else -.030), y) for i, y in enumerate(z)]); G.sweep(zz, [(-.014, 0), (0, .014), (.014, 0)], 'Cast')
        a0, a1 = pw + .02, W - pw - .02
        def beam(rise, zs, n0, n1): b = [(a0 + (a1 - a0) * t, zs + rise * math.sin(math.pi * t) ** .9) for t in np.linspace(0, 1, 25)]; G.put(extrude([(a1, top - .02), (a0, top - .02)] + b, n0, n1), 'Cast')
        for j in range(3): beam(.24 - .0 * j, 2.62 - .055 * j, -.17, -.005 - .035 * j)
        e = .55; end = [(0, top - .42), (-.08, top - .42), (-.12, top - .36), (-.30, top - .36), (-.34, top - .27), (-.42, top - .27), (-.46, top - .17), (-e, top - .12), (-e + .03, top)]; G.put(extrude([(W + .001, top), (0, top)][::-1] + [(W, top - .30), (0, top - .30)][::1], -.17, 0), 'Cast') if False else None
        G.bar(-.02, top - .20, W + .02, top, -.17, .0, 'Cast', .01)
        for sg in (0, 1): q = A(end + [(.02, top), (.02, top - .42)]); q = q if not sg else q * [-1, 1] + [W, 0]; G.put(extrude(q, -.17, 0), 'Cast')
        for u in (.40, W - .40): star(u, top - .16)
        [F.mark('scribble', u_, z_, .13, h_, c_, .55, 'Cast') for u_, z_, h_, c_ in ((.09, 1.75, .22, (.45, .12, .25)), (.09, 1.50, .16, (.45, .12, .25)), (.09, 1.05, .24, (.10, .10, .11)), (.09, .55, .20, (.10, .10, .11)), (W - .09, 1.70, .18, (.40, .10, .25)), (W - .09, 1.45, .15, (.40, .10, .25)))]
    for u in (pw / 2, W - pw / 2):
        G.use(f); q = [(.30, top - .02), (-D - .30, top - .02), (-D - .30, top - .10), (-D - .22, top - .18), (-D - .14, top - .20), (-D - .10, top - .28), (.10, top - .28), (.14, top - .20), (.22, top - .18), (.30, top - .10)]; G.put(extrude(A(q) - [0, .22], -.10, .10, 'u'), 'Cast', (u, 0, 0)); G.bar(u - .05, .12, u + .05, .92, -D + pw, -pw, 'Cast', .01)
    for x, rot in ((pw * .5 - .05, -90), (W - pw * .5 + .05, 90)):
        with G.at(x, .52, -D / 2, ('z', rot)): star(0, 0, .13)
    G.export(path); return B

# ------------------------------------------------------------------ record
def sites():
    b = lambda P: K.Building([], P, 1.).origin; L = fence_line(); t = GATE + dB * .42 - nB * 4.4
    return dict(house=b(HOUSE), fence=b([*L, A(BEND) + dB * 9.6, BEND, C1, A(S1) - dE * 1.1]), villa=b(VILLA), court=b(court_outline()), tree=t, rear=b([(-90.22, -20.34), (-102.15, -20.13), (-122.61, -19.90), (-122.11, -28.70), (-90.01, -28.22)]))
FILES = dict(house='no1_no2.glb', fence='no1_no2_fence.glb', villa='no1_no2_villa.glb', court='no1_no2_court.glb', tree='no1_no2_tree.glb', rear='no1_no2_rear.glb', passage='no1_no2_passage_gate.glb')
def P_(k): return os.path.join(OUT, FILES[k])
def zmax(k, mat):
    """Highest point of one material in an exported part."""
    K.clear(); K.bpy.ops.import_scene.gltf(filepath=P_(k)); z = [(o.matrix_world @ o.data.vertices[i].co).z for o in K.bpy.data.objects if o.type == 'MESH' for q in o.data.polygons if o.data.materials[q.material_index].name.split('.')[0] == mat for i in q.vertices]; return round(max(z), 2)
def record():
    """Placement list for the game. The concrete passage gate is left out: where it stands on the square is not known."""
    R = 'refs/no1_nicolae_petrascu/'; V = 'refs/no2_villa/'; st = sites(); use = 'measuring only, no photo pixels in any texture'
    D = dict(
        house=dict(osm_ids=[459100709], height_m=15.0, height_to_finial_m=14.5, height_basis='Solved from photos: ten camera positions fitted to one set of wall points, scaled so that the front matches the mapped outline. Lower edge of the eaves 10.9 m, main ridge 15.0 m, spire tip 14.0 m, top of its finial 14.5 m, stepped party parapet 15.0 m. Expect about 3 percent error overall and up to 0.25 m on the eaves. The 14 m in the city data is only an estimate and was not used.',
            measured=['Street front: three arched windows with keel-shaped hoods, upper windows, lozenges, mouldings, all levels and positions (photos 04, 05, 09, 12)', 'Corner oriel, its corbel, pier, turned square eaves and spire (photos 04 to 07, square photo)', 'Square front: arched window, door with iron grilles, broken balcony, triple window (photos 07, 10, 11, square photo)', 'Eaves: 1.35 m overhang and height, solved from four to five photos per side', 'Roof silhouette, dormers, four chimneys, vent pipe and stepped parapet as seen in the square photo', 'Main places where the render has fallen off, traced from photos 04 and 12'],
            estimated=['Overall scale, about 3 percent; the walls stand inside the mapped outline, which follows the roof', 'Side wing: 4.2 m wide, 10.8 m deep, heights and window order from photo 02', 'Upper north-west and west windows, porch block (photo 02, no camera solution)', 'Balcony depth 0.95 m, depth of reveals and mouldings', 'Smaller paint and soot marks: right kind and area, not the exact outline'],
            guessed=['West side below the wing roof, except one window pair', 'South party wall', 'Roof slopes away from the square, west chimney', 'Room interiors, basement'],
            photos=[R + '%02d.jpg' % i for i in (2, 4, 5, 6, 7, 8, 9, 10, 11, 12)] + ['refs/square_views/01.jpg']),
        fence=dict(osm_ids=[], height_m=2.17, height_basis='Railing 1.89 m above the pavement, posts with buds 2.17 m; estimated from photos 04, 05 and 07 with the solved cameras.', optional=True,
            measured=['Bar pattern, C-scroll friezes, ball finials, post rhythm, corner gate (photos 04, 05, 07)', 'Distance from the walls: 2.0 m on the street, 4.2 m on the square'],
            estimated=['Plinth profile and height', 'Pedestrian gate in front of the door', 'Lawn behind the railing'], guessed=['Drive gate next to the forecourt, 3 m wide: only its last post is visible in photo 08 of no. 2', 'Paved strip on the street side'], photos=[R + '04.jpg', R + '05.jpg', R + '07.jpg', R + '09.jpg', 'refs/square_views/01.jpg', V + '08.jpg']),
        villa=dict(osm_ids=[459100712], height_m=zmax('villa', 'Tile'), height_basis='Estimated from one frontal photo through the gate: door 2.8 m to the crown, first-floor sills 6.75 m, eaves about 9.8 m, ridge from an assumed 23 degree slope that agrees with the bit of roof visible in the square photo.',
            measured=['Order and proportions of the front: arched door, stair with urns, balcony on consoles, window heads, basement door with tiled canopy (photo 08)'],
            estimated=['Footprint 9.3 x 9.6 m: the map has no outline for the villa, only the combined outline 459100712; it was derived from the gap between no. 1 and no. 3 and from the gate photo, expect up to 1.5 m error', 'All heights, about 8 percent', 'Part of the front above the photo edge, eaves and tiled hip roof (square photo shows one corner)'],
            guessed=['Both sides and the back, window layout included', 'Chimney, room interiors'], photos=[V + '08.jpg', V + '02.jpg', V + '03.jpg', V + '04.jpg', R + '02.jpg', 'refs/square_views/01.jpg']),
        court=dict(osm_ids=[], height_m=2.46, height_basis='Gate 1.93 m to the top rail, side posts 2.1 and 2.4 m, boundary wall about 2.2 m; scaled by the door handle and bar spacing in the gate photo.',
            measured=['Bronze-painted double gate: bar count, scrolls, finials, lock, posts, all traced from photo 08', 'Tied-up white banner on the left leaf (left blank)', 'Paving, boundary wall with sloping coping, tree pit'],
            estimated=['Gate width 2.8 m', 'Place of the gate, 14.35 m along the square front of no. 1: from the banner and the tall gate post in the square photo, about 0.3 m', 'Course of the boundary wall'], guessed=['Forecourt behind the parts seen through the gate'], photos=[V + '08.jpg', 'refs/square_views/01.jpg']),
        tree=dict(osm_ids=[], height_m=zmax('tree', 'Bark'), height_with_leaves_m=15.5, height_basis='Crown top in leaf about 15.5 m, estimated from the square photo against the ridge of no. 1. The listed file is the bare winter tree and ends at the highest branch.', note='Winter version without leaves. The version in leaf is import/buildings/no1_no2_tree_leaf.glb, same place.', optional=True,
            measured=['Trunk, fork and low shoots (photo 08)', 'Crown outline (square photo)'], estimated=['Height and crown width, about 10 percent'], guessed=['Branches inside the crown', 'The version in leaf has no spring flowers'], photos=[V + '08.jpg', 'refs/square_views/01.jpg']),
        rear=dict(osm_ids=[], height_m=zmax('rear', 'RoofRust'), height_basis='Guessed. It fills the south part of outline 459100712, which the villa entry replaces.', optional=True, measured=[], estimated=['Outline from the map'], guessed=['Everything else: plain single-storey range with a tin roof; no photo shows it'], photos=[]))
    out = []
    for k, d in D.items():
        x, y = st[k]; e = dict(name=FILES[k][:-4], glb='import/buildings/' + FILES[k], osm_ids=d.pop('osm_ids'), x=round(float(x), 3), y=round(float(y), 3), z=0.0, rotation=0); e.update(d); e['photo_use'] = use; out.append(e)
    json.dump(out, open(os.path.join(OUT, 'no1_no2.json'), 'w'), indent=1, ensure_ascii=False); print('JSON', len(out), 'entries')

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else list(FILES) + ['check']; os.makedirs(OUT, exist_ok=True)
    for k in FILES:
        if k in a: globals()[k](P_(k))
    if 'check' in a:
        for k in FILES:
            if os.path.exists(P_(k)): K.check(P_(k))
    if 'json' in a: record()
    for k, v in sites().items(): print('SITE', k, np.round(v, 3).tolist())
