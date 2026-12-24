"""More street furniture for the square, one GLB per item, everything made here (no outside images or meshes).
Shapes and colours follow what the reference photos show; no words, brand marks or operator logos are drawn.

Blender -b -P street2.py -- --build [name ...]     write unreal/import/assets/street2_<name>.glb
Blender -b -P street2.py -- --check [name ...]     re-import and print size, triangles, faults
Blender -b -P street2.py -- --sheet 1|2|3          render unreal/renders/furniture/street2_sheet_<n>.png from the GLBs

Same conventions as street.py, whose mesh and drawing helpers are used: metres, Z up, origin on the ground at the foot,
front along +X, overhead arms toward -Y. Glowing glass and lit panels carry the material "Lamp". Covers are flat, 4 mm proud.
"""
import sys, os; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, math, random, time
import numpy as np
from mathutils import Vector, Matrix
import street as S
from street import T, R, AX, TAU, V, mat, rect, rounded, circle, fillet, dbox, dcirc, dline, paint, image, grid, bump, lin
OUT = S.OUT; REN = os.path.join(S.ROOT, 'renders', 'furniture')

# ------------------------------------------------------------------ worn materials: one picture covers width x height metres, dirt gathers at the foot
TILE = {}
def rnoise(w, h, cx, cy, seed, octs=4, fall=.55):
    r = np.random.default_rng(seed); out = np.zeros((h, w)); amp = 1
    for o in range(octs):
        a, b = min(cx << o, w // 2), min(cy << o, h // 2); g = r.random((b, a)); x = np.arange(w) * a / w; y = np.arange(h) * b / h; i, j = x.astype(int), y.astype(int)
        f, k = x - i, y - j; f = (f * f * (3 - 2 * f))[None]; k = (k * k * (3 - 2 * k))[:, None]; i2, j2 = (i + 1) % a, (j + 1) % b
        out += amp * ((g[np.ix_(j, i)] * (1 - f) + g[np.ix_(j, i2)] * f) * (1 - k) + (g[np.ix_(j2, i)] * (1 - f) + g[np.ix_(j2, i2)] * f) * k); amp *= fall
    return (out - out.min()) / (out.max() - out.min())
def finish(name, col, rough, h, metal=0, k=1.0, tile=None, emit=None):
    """Principled material from arrays: colour, roughness (green channel, as glTF wants it) and a normal map made from height."""
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']; m.use_backface_culling = True; low = name.lower()
    t = N.new('ShaderNodeTexImage'); t.image = image(low + '_color', col); L.new(t.outputs[0], b.inputs['Base Color'])
    t = N.new('ShaderNodeTexImage'); t.image = image(low + '_rough', np.stack([np.ones_like(rough), rough, np.full_like(rough, metal)], -1), True); q = N.new('ShaderNodeSeparateColor'); L.new(t.outputs[0], q.inputs[0]); L.new(q.outputs[1], b.inputs['Roughness']); L.new(q.outputs[2], b.inputs['Metallic'])
    t = N.new('ShaderNodeTexImage'); t.image = image(low + '_normal', bump(h, k), True); q = N.new('ShaderNodeNormalMap'); L.new(t.outputs[0], q.inputs[1]); L.new(q.outputs[0], b.inputs['Normal'])
    S.MAT[name] = m; S.UVS[name] = 1.0
    if tile: TILE[name] = tile
    return m
def worn(name, color, rough=.5, metal=0, seed=1, tile=(2., 4.), px=(512, 1024), grime=.6, chips=.3, under=(.33, .20, .12), streak=.35, mottle=.10, fleck=0., k=.8):
    if name in S.MAT: return S.MAT[name]
    w, h = px; c = np.ones((h, w, 3)) * color; z = ((np.arange(h) + .5) / h * tile[1])[:, None]; ar = tile[1] / tile[0]; n1 = rnoise(w, h, 3, max(1, int(3 * ar)), seed); n2 = rnoise(w, h, 24, int(24 * ar), seed + 1); fine = rnoise(w, h, w // 4, h // 4, seed + 2, 2); st = rnoise(w, h, 40, 3, seed + 3, 3)
    c = c * (1 + mottle * 2 * (n1 - .5) + fleck * 2 * (fine - .5) + .05 * (n2 - .5))[..., None]; ro = np.full((h, w), rough) + .10 * (n2 - .5) + .06 * (fine - .5); ht = .5 + .10 * fine * (.3 + fleck)
    s = np.clip((st - .56) * 5, 0, 1) * streak * (.5 + .5 * n1); c = c * (1 - .55 * s)[..., None]; ro += .12 * s
    d = np.clip(grime * (1.05 * np.exp(-z / .16) * (.45 + n2) + .55 * np.exp(-z / .75) * n1 + .30 * np.clip(n1 - .45, 0, 1) + .12 * n2), 0, .93)[..., None]; c = c * (1 - d) + np.array((.235, .21, .175)) * (.8 + .4 * fine[..., None]) * d; ro = ro * (1 - d[..., 0]) + .88 * d[..., 0]
    e = rnoise(w, h, 18, int(18 * ar), seed + 5, 5, .62); lim = .80 - .13 * np.exp(-z / .35) - .05 * chips; q = np.clip((e - lim) * 40, 0, 1) * (chips > 0) * min(1, chips * 3); rim = np.clip((e - lim + .02) * 40, 0, 1) * (chips > 0)
    c = c * (1 - .25 * rim[..., None]); c = c * (1 - q[..., None]) + np.array(under) * (.65 + .7 * fine[..., None]) * q[..., None]; ro = ro * (1 - q) + .85 * q; ht = ht - .35 * q
    return finish(name, c, np.clip(ro, .08, 1), ht, metal, k, tile)
class P(S.P):
    """Parts from street.py, with textures laid on in metres for the worn materials. Every part keeps the origin of the file, whatever is asked."""
    def __init__(s, name, origin=None): super().__init__(name)
    def add(s, vs, fs, m, uv=None, M=None, solid=True):
        if uv is None and m.name in TILE:
            vs = [V(p) for p in vs]; vs = [M @ p for p in vs] if M else vs; M = None; a, b = TILE[m.name]; uv = []
            for f in fs:
                q = [vs[j] for j in f]; n = V((0, 0, 0))
                for u, w in zip(q, q[1:] + q[:1]): n += u.cross(w)
                ax = max(range(3), key=lambda t: abs(n[t])); uv.append([(p.y / a, p.z / b) if ax == 0 else (p.x / a + .37, p.z / b) if ax == 1 else (p.x / a, .5 + p.y / b) for p in q])
        return super().add(vs, fs, m, uv, M, solid)
lamp = lambda: mat('Lamp', (.95, .91, .82), .35, emit=((1, .86, .66), 10))
tall = dict(tile=(1., 10.), px=(256, 2048))
iron = lambda: worn('Cast_Iron_Black', (.085, .09, .09), .42, .3, 3, grime=.5, chips=.25)
polegrey = lambda: worn('Pole_Grey', (.43, .45, .46), .48, .35, 5, grime=.65, chips=.35, streak=.5, **tall)
kgreen = lambda: worn('Kiosk_Green', (.075, .165, .125), .38, .05, 7, grime=.55, chips=.25)
offwhite = lambda: worn('Painted_White', (.80, .80, .77), .45, 0, 9, grime=.45, chips=.12, streak=.28, mottle=.05)
panelgrey = lambda: worn('Panel_Grey', (.58, .60, .61), .42, .3, 11, grime=.5, chips=.08, streak=.26, mottle=.05)
alu = lambda: worn('Aluminium', (.66, .67, .67), .36, .85, 13, grime=.35, chips=0, streak=.4)
red = lambda: worn('Painted_Red', (.62, .085, .06), .4, 0, 15, grime=.5, chips=.25)
black = lambda: mat('Rubber_Black', (.06, .06, .062), .75)
dark, steel, glass = S.dark, S.steel, S.glass
def stone(name='Dark_Stone', c=(.30, .305, .315), seed=17, **k): return worn(name, c, .72, 0, seed, tile=(1., 2.), px=(512, 1024), grime=k.pop('grime', .45), chips=k.pop('chips', 0), streak=.2, mottle=.12, fleck=k.pop('fleck', .42), k=1.4)
def timetable():          # rows of short strokes: reads as a printed notice, says nothing
    if 'Notice_Paper' in S.MAT: return S.MAT['Notice_Paper']
    n = 512; r = np.random.default_rng(4); X, Y = grid(n, 1); I = np.ones((n, n, 3)) * (.87, .86, .82) * (1 - .10 * S.noise(n, [3, 6, 12], 6))[..., None]; p = 2 / n; ink = (.20, .21, .24); paint(I, dbox(X, Y, 0, .86, .90, .07), (.62, .14, .12), p); paint(I, dbox(X, Y, -.30, .69, .55, .035), ink, p)
    for i in range(24):
        y = .56 - i * .06; x = -.9; paint(I, dbox(X, Y, -.86, y, .04, .017), (.62, .14, .12), p)
        while x < .82: w = r.uniform(.02, .06); paint(I, dbox(X, Y, x + .1 + w, y, w, .011), ink, p); x += 2 * w + .04
    return mat('Notice_Paper', rough=.6, img=image('notice_color', I))
def notice(p, c, w, h, side=1, axis='x'):   # one sheet facing side * axis, centre c
    x, y, z = c; q = [(-w / 2, -h / 2, 0, 0), (w / 2, -h / 2, 1, 0), (w / 2, h / 2, 1, 1), (-w / 2, h / 2, 0, 1)]
    pts = [(x, y + side * a, z + b) if axis == 'x' else (x - side * a, y, z + b) for a, b, _, _ in q]; p.face(pts, [(u, v) for *_, u, v in q], timetable())
def rag(p, c, w, h, seed, side=1, wrap=0):  # what is left of a torn poster, on a face looking along +-x, or glued round a pole of radius wrap
    r = random.Random(seed); x, y, z = c; k = 14; edge = []; m = worn('Torn_Paper', (.72, .70, .64), .8, 0, 19, tile=(1., 1.), px=(256, 256), grime=.35, chips=.5, under=(.45, .42, .38), mottle=.2)
    for i in range(k): a = i * TAU / k; e = r.uniform(.72, 1.05); edge.append((side * w / 2 * e * max(-1, min(1, 1.35 * math.cos(a))), h / 2 * e * max(-1, min(1, 1.35 * math.sin(a)))))
    def at(u, v): return (side * (wrap + .002) * math.cos(u / wrap), (wrap + .002) * math.sin(u / wrap), z + v) if wrap else (x, y + u, z + v)
    vs = [at(0, 0)] + [at(u * q / 4, v * q / 4) for q in range(1, 5) for u, v in edge]; uv = [(.5, .5)] + [(u * q / 4 / w + .5, v * q / 4 / h + .5) for q in range(1, 5) for u, v in edge]
    fs = [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)] + [(1 + q * k + i, 1 + q * k + k + i, 1 + q * k + k + (i + 1) % k, 1 + q * k + (i + 1) % k) for q in range(3) for i in range(k)]; p.add(vs, fs, m, [[uv[j] for j in f] for f in fs], solid=False)
def screen(): return mat('Display_Dark', (.03, .035, .045), .12)

# ------------------------------------------------------------------ clock, bollard, signs
def pole_clock():
    b, k = P('Pole_Clock'), []; m = iron(); face = lamp(); ink = mat('Clock_Black', (.03, .03, .035), .4); zc, r = 3.86, .40
    b.lathe([(.27, 0), (.27, .05), (.245, .07), (.23, .13), (.225, .17), (.19, .20), (.185, .62), (.205, .65), (.205, .69), (.15, .75), (.11, .80)], m, 8); b.bolts(.235, .045, steel(), 4, .012)
    for i in range(8): a = (i + .5) * TAU / 8; b.box((.1745, 0, .41), (.012, .085, .30), m, .004, R(math.degrees(a), 'Z'))
    b.lathe([(.105, .79), (.115, .82), (.115, .85), (.085, .89), (.075, .95), (.055, 2.75), (.085, 2.79), (.09, 2.82), (.085, 2.85), (.055, 2.90), (.048, 3.10), (.075, 3.14), (.08, 3.20), (.05, 3.27), (.045, 3.46)], m, 28)
    for i in range(12): a = i * TAU / 12; c, s = math.cos(a), math.sin(a); b.tube([(.075 * c, .075 * s, .98), (.056 * c, .056 * s, 2.72)], .0075, m, 6)
    for s in (1, -1):                       # scrolls that carry the drum
        b.tube([(0, s * (.05 + .33 * math.sin(t * math.pi / 2)), 3.02 + .52 * t + .06 * math.sin(t * math.pi)) for t in (i / 14 for i in range(15))], [.018 - .006 * i / 14 for i in range(15)], m, 10)
        b.tube([(0, s * (.16 + .055 * (1 - t) * math.cos(t * 3.4 * math.pi)), 3.21 + .055 * (1 - t) * math.sin(t * 3.4 * math.pi)) for t in (i / 26 for i in range(27))], .008, m, 8)
    M = T(0, 0, zc) @ AX; b.ring(r + .035, r - .035, -.135, .135, m, 56, M, .012); b.ring(r + .055, r + .02, -.022, .022, m, 56, M, .008)
    for s in (1, -1): b.ring(r + .012, r - .05, .118, .15, m, 56, T(0, 0, zc) @ R(90 * s, 'Y'), .006)
    b.lathe([(.05, zc + r + .03), (.06, zc + r + .06), (.035, zc + r + .09), (.05, zc + r + .13), (.03, zc + r + .17), (.012, zc + r + .23), (.003, zc + r + .30)], m, 20)
    e = P('Clock_Faces', (0, 0, zc)); e.lathe([(r - .036, -.085), (r - .036, .085)], face, 48, M); k.append(e); g = P('Clock_Glass', (0, 0, zc))
    for s in (1, -1):
        B = lambda deg, rr, z0, w, h, t=.006, o=.0: b.box((s * (.088 + o), 0, 0), (t, w, h), ink, .0015, T(0, 0, zc) @ R(-deg * s, 'X') @ T(0, 0, rr), 1)
        for i in range(60): B(i * 6, .318 if i % 5 == 0 else .334, 0, .024 if i % 15 == 0 else .018 if i % 5 == 0 else .005, .072 if i % 15 == 0 else .058 if i % 5 == 0 else .022)
        B(305, .075, 0, .034, .25, o=.008); B(60, .115, 0, .024, .35, o=.015); b.lathe([(.02, 0), (.02, .03), (.012, .034)], ink, 20, T(s * .086, 0, zc) @ R(90 * s, 'Y'))
        n = 6; g.lathe([(r - .052, .125)] + [((r - .055) * math.cos(i / n * 1.45), .127 + .028 * math.sin(i / n * 1.45)) for i in range(n + 1)], glass(), 48, T(0, 0, zc) @ R(90 * s, 'Y'))
    k.append(g); return b, k
def ball_bollard():
    b = P('Ball_Bollard'); m = stone(); r = .165; n = 14; a0 = -math.asin((r - .012) / r) ; b.lathe([(.105, 0), (.105, .008), (.095, .012)] + [(r * math.cos(a), r + r * math.sin(a)) for a in (-1.05 + (math.pi / 2 - .06 + 1.05) * i / n for i in range(n + 1))], m, 28); return b, []
def metro_sign():
    b, k = P('Metro_Sign'), []; m = red(); w = offwhite(); fr = alu(); blue = mat('Sign_Blue', (.045, .13, .44), .35); zc = 3.05; hs = .39
    S.flange(b, .045, m, .13, 4); b.lathe([(.045, .02), (.045, 1.0)], m, 24); b.lathe([(.0455, 1.0), (.0455, 1.55)], w, 24); b.lathe([(.045, 1.55), (.045, 2.1)], m, 24); b.lathe([(.0455, 2.1), (.0455, zc - hs)], w, 24)
    b.box((0, 0, zc), (.17, hs * 2 + .05, hs * 2 + .05), fr, .012); b.box((0, 0, zc + hs + .035), (.20, hs * 2 + .09, .02), fr, .005)
    e = P('Metro_Panel', (0, 0, zc)); c = .0865
    for s in (1, -1): e.box((s * c, 0, zc), (.012, hs * 2 - .03, hs * 2 - .03), lamp(), .003)
    k.append(e); H, W, t = .24, .225, .085; O = [(-W, -H), (-W + t, -H), (-W + t, H - .20), (0, -.08), (W - t, H - .20), (W - t, -H), (W, -H), (W, H), (W - t, H), (0, .055), (-W + t, H), (-W, H)]
    for s in (1, -1):     # plain letter cut from sheet, in convex pieces that meet flush
        for q in ([O[0], O[1], O[2], O[10], O[11]], [O[2], O[3], O[9], O[10]], [O[3], O[4], O[8], O[9]], [O[4], O[5], O[6], O[7], O[8]]): x0 = s * (c + .005); b.loft([[(x, y, z + zc) for y, z in q] for x in (x0, x0 + s * .008)], blue)
    return b, k
def bus_stop_post():
    b = P('Bus_Stop_Post'); g = worn('Galvanised', (.58, .60, .61), .45, .8, 21, grime=.5, chips=.12, streak=.4); S.flange(b, .03, g, .10); b.lathe([(.03, .02), (.03, 2.95)], g, 20); b.lathe(S.cap(.03, 2.95), black(), 20)
    n = 512; X, Y = grid(n, 1); p = 2 / n; I = np.ones((n, n, 3)) * (.055, .20, .47); w = (.92, .92, .90)
    d = dbox(X, Y, 0, .12, .52, .50, .12); paint(I, d, w, p); paint(I, dbox(X, Y, 0, .26, .43, .20, .05), (.055, .20, .47), p)
    for s in (1, -1): paint(I, dcirc(X, Y, s * .34, -.22, .075), (.055, .20, .47), p); paint(I, dbox(X, Y, s * .33, -.42, .09, .09, .03), w, p); paint(I, dbox(X, Y, s * .60, .22, .035, .14, .03), w, p)
    paint(I, dbox(X, Y, 0, -.76, .93, .10), (.80, .80, .78), p); I *= (1 - .12 * S.noise(n, [3, 6, 24], 8))[..., None]; art = mat('Stop_Flag', rough=.4, img=image('stop_flag_color', I))
    M = T(0, .30, 2.55); b.box((0, 0, 0), (.022, .50, .56), g, .005, M)
    for s in (1, -1): b.face([M @ V((s * .0118, s * y, z)) for y, z in ((-.242, -.272), (.242, -.272), (.242, .272), (-.242, .272))], [(0, 0), (1, 0), (1, 1), (0, 1)], art)
    for z in (2.36, 2.74): b.ring(.037, .029, z - .018, z + .018, g, 20, b=.002); b.box((0, .045, z), (.026, .05, .03), g, .003)
    b.box((.042, 0, 1.42), (.045, .34, .50), g, .008); b.box((-.045, 0, 1.42), (.045, .34, .50), g, .008); notice(b, (.0655, 0, 1.42), .29, .45); notice(b, (-.0685, 0, 1.42), .29, .45, -1); rag(b, (.0315, 0, .95), .05, .14, 3); return b, []

# ------------------------------------------------------------------ flowers and leaves (solid geometry, no cut-out pictures)
PETAL = {'Petal_Red': (.72, .05, .07), 'Petal_Pink': (.87, .42, .55), 'Petal_White': (.90, .88, .82), 'Petal_Yellow': (.92, .70, .10), 'Petal_Violet': (.42, .20, .55)}
def leaf(p, o, d, up, l, w, m):
    d = d.normalized(); s = d.cross(up).normalized() * w / 2; n = s.cross(d).normalized(); a, c = o + d * l * .45 + n * l * .06, o + d * l; p.add([o, a - s - n * w * .15, a, a + s - n * w * .15, c], [(0, 2, 1), (0, 3, 2), (1, 2, 4), (2, 3, 4)], m, [[(0, 0)] * 3] * 4, solid=False)
def twig(name, c): m = mat(name, c, .55, two=True); return m
def bunch(p, x, y, z, r, col, seed, n=15, h=.30):     # a bucket of cut flowers
    q = random.Random(seed); m = mat(col, PETAL[col], .55); g = twig('Leaf_Green', (.16, .30, .11)); pail = mat(('Pail_Black', 'Pail_White', 'Pail_Green')[seed % 3], ((.05, .05, .055), (.74, .74, .72), (.12, .26, .17))[seed % 3], .45)
    p.lathe([(r * .72, 0), (r * .98, .24), (r * 1.06, .245), (r * 1.06, .26), (r * .92, .26), (r * .90, .20)], pail, 18, T(x, y, z))
    for i in range(n):
        a, e = q.random() * TAU, math.sqrt((i + .5) / n) * 1.25; o = V((x + r * e * math.cos(a), y + r * e * math.sin(a), z + .25 + h * (1 - .28 * e * e) + q.uniform(-.02, .02))); u = V((math.cos(a) * e * .5, math.sin(a) * e * .5, 1)).normalized(); f = q.uniform(.026, .036); M = Matrix.Translation(o) @ u.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        p.lathe([(f * .25, -f * .7), (f * .85, -f * .35), (f * 1.0, f * .1), (f * .72, f * .55), (f * .60, f * .30), (f * .28, f * .62), (f * .05, f * .5)], m, 9, M); p.tube([(x + r * .5 * e * math.cos(a), y + r * .5 * e * math.sin(a), z + .2), tuple(o - u * f * .5)], .003, g, 4)
        for _ in range(3): w = q.random() * TAU; leaf(p, o - u * q.uniform(.03, .12), V((math.cos(w), math.sin(w), q.uniform(-.1, .7))), u, q.uniform(.06, .11), .03, g)
def shrub(p, x, y, z, rx, ry, rz, n, m, seed):
    q = random.Random(seed)
    for i in range(n):
        w, t = q.random() * TAU, q.uniform(-.15, 1); c = math.sqrt(max(0, 1 - t * t)); d = V((c * math.cos(w), c * math.sin(w), t)); e = q.uniform(.78, 1.04); o = V((x + d.x * rx * e, y + d.y * ry * e, z + d.z * rz * e)); leaf(p, o, (d + V((q.gauss(0, .5), q.gauss(0, .5), q.gauss(.3, .4)))), d + V((0, 0, .01)), q.uniform(.045, .075), q.uniform(.022, .034), m[q.random() > .7])
    p.loft([[(x + rx * .80 * math.sqrt(max(.02, 1 - t * t)) * math.cos(i * TAU / 14), y + ry * .80 * math.sqrt(max(.02, 1 - t * t)) * math.sin(i * TAU / 14), z + rz * .80 * t) for i in range(14)] for t in (-.2, .2, .5, .75, .95)], mat('Shrub_Core', (.045, .07, .03), .9))

# ------------------------------------------------------------------ kiosks
def cornice(b, hx, hy, z, m, out=.30):       # flared pale roof edge with a shallow hipped top
    R0 = lambda e, zz, c=.03: [(x, y, zz) for x, y in rounded(rect(hx + e, hy + e), max(.02, c), 3)]
    b.loft([R0(.02, z), R0(.035, z + .03), R0(.05, z + .05)] + [R0(.05 + (out - .05) * (1 - math.cos(t * math.pi / 2)), z + .05 + .16 * math.sin(t * math.pi / 2)) for t in (.25, .5, .75, 1)] + [R0(out + .012, z + .215), R0(out + .012, z + .30), R0(out - .005, z + .315), R0(out - .08, z + .32), R0(-.55, z + .43)], m)
def flower_kiosk():
    b, k = P('Flower_Kiosk'), []; m, w = kgreen(), offwhite(); hx, hy, z0, z1 = 1.05, 1.5, .08, 2.38; tr = worn('Kiosk_Tread', (.065, .14, .105), .45, .2, 23, grime=.7, chips=.35); b.box((0, 0, .04), (2 * hx + .08, 2 * hy + .08, .08), S.concrete(), .012); b.box((0, 0, z0 + .012), (2 * hx - .1, 2 * hy - .1, .02), worn('Kiosk_Floor', (.34, .33, .31), .7, 0, 25, grime=.4, chips=0), 0)
    for x in (-hx + .05, hx - .05):
        for y in (-hy + .05, hy - .05): b.box((x, y, (z0 + z1) / 2), (.10, .10, z1 - z0), m, .012)
    gl = P('Flower_Kiosk_Glass'); door = (-.05, .95)
    def wall(axis, at, a0, a1, low=.80, posts=1, closed=False):
        L = a1 - a0; c = (a0 + a1) / 2; W = lambda u, d, z, su, sd, sz, mm, bv=.006: b.box((at + d, u, z) if axis == 'x' else (u, at + d, z), (sd, su, sz) if axis == 'x' else (su, sd, sz), mm, bv); o = math.copysign(1, at)
        W(c, 0, z0 + low / 2, L, .04, low, m); n = int((low - .12) / .045)
        for i in range(n): W(c, o * .024, z0 + .08 + i * .045, L - .07, .014, .018, tr, .004)
        W(c, 0, z0 + low + .02, L, .075, .045, m); W(c, 0, z1 - .05, L, .07, .10, m); W(c, 0, 1.98, L, .05, .035, m)
        for i in range(posts + 2): u = a0 + L * i / (posts + 1); W(min(max(u, a0 + .02), a1 - .02), 0, (z0 + low + z1) / 2, .045, .06, z1 - z0 - low, m)
        if closed: W(c, 0, (z0 + low + z1) / 2, L - .02, .025, z1 - z0 - low - .04, m)
        else: gl.box((at, c, (z0 + low + z1) / 2) if axis == 'x' else (c, at, (z0 + low + z1) / 2), (.008, L - .03, z1 - z0 - low - .06) if axis == 'x' else (L - .03, .008, z1 - z0 - low - .06), glass(), 0)
    ex, ey = hx - .05, hy - .05; wall('x', -ex, -ey, ey, .8, 3, True); wall('y', ey, -ex, ex); wall('y', -ey, -ex, ex); wall('x', ex, -ey, door[0], .8, 1); wall('x', ex, door[1], ey, .8, 0)
    b.box((ex, (door[0] + door[1]) / 2, 2.31), (.07, door[1] - door[0], .14), m, .006)                        # doorway, the leaf stands open
    M = T(ex + .02, door[1], 0) @ R(-68, 'Z') @ T(0, -.475, 0)
    for y in (-.445, .445): b.box((0, y, 1.17), (.045, .06, 2.05), w, .006, M)
    for z in (.17, .80, 2.17): b.box((0, 0, z), (.045, .84, .09), w, .006, M)
    b.box((0, 0, .48), (.02, .84, .56), w, .003, M); gl.box((0, 0, 1.49), (.008, .84, 1.30), glass(), 0, M); b.tube(fillet([(.03, -.44, 1.0), (.075, -.44, 1.0), (.075, -.44, 1.14), (.03, -.44, 1.14)], .02), .008, steel(), 8, M)
    cornice(b, hx, hy, z1, w, .34); b.box((0, 0, z1 - .012), (2 * hx - .16, 2 * hy - .16, .02), w, 0); e = P('Flower_Kiosk_Light', (0, 0, z1 - .05))
    for y in (-.7, .7): e.box((0, y, z1 - .045), (.09, .9, .035), lamp(), .005)
    k += [gl, e]; sh = mat('Shelf_White', (.76, .76, .73), .5); cs = list(PETAL); q = random.Random(2)
    for z in (.55, 1.05, 1.52): b.box((-ex + .22, 0, z), (.36, 2 * ey - .1, .025), sh, .003)
    for i in range(6): bunch(b, -ex + .23, -1.12 + i * .44, 1.0625, .10, cs[(i * 2 + 1) % 5], i + 3, 11, .16); bunch(b, -ex + .23, -1.0 + i * .42, .5625, .10, cs[(i + 2) % 5], i + 8, 9, .14)
    b.box((ex - .35, -.9, .52), (.45, .95, .035), sh, .004); b.box((ex - .35, -.9, .29), (.38, .85, .42), sh, .006)
    for j, (x, z, n) in enumerate(((hx + .20, .30, 3), (hx + .50, .04, 3))):         # stepped stand on the pavement, left of the door
        b.box((x, -.86, z - .02), (.29, 1.18, .03), worn('Stand_Wood', (.36, .25, .16), .7, 0, 27, tile=(1., 1.), px=(256, 256), grime=.5, chips=0, mottle=.25, streak=.6), .004)
        for y in (-1.38, -.34): b.box((x, y, z / 2 - .015), (.24, .035, max(.03, z - .03)), sh, .003)
        for i in range(n): bunch(b, x, -1.26 + i * .40, z, .125, cs[(i + 2 * j) % 5], i + 5 * j, 20)
    bunch(b, hx + .24, 1.22, 0, .15, 'Petal_White', 21, 22, .38); bunch(b, hx + .55, 1.32, 0, .13, 'Petal_Red', 22, 20, .30); return b, k
def ticket_kiosk():
    b, k = P('Ticket_Kiosk'), []; m, a, w = panelgrey(), alu(), offwhite(); hx, hy, z0, z1 = .85, 1.3, .06, 2.32; b.box((0, 0, .03), (2 * hx - .06, 2 * hy - .06, .06), S.concrete(), .008); slat = worn('Slat_Grey', (.56, .57, .58), .5, .1, 29, grime=.7, chips=.12, streak=.6)
    for s in (1, -1):
        for i in range(8): b.box((s * (hx - .02), 0, z0 + .055 + i * .108), (.035, 2 * hy - .09, .098), slat, .007); b.box((0, s * (hy - .02), z0 + .055 + i * .108), (2 * hx - .09, .035, .098), slat, .007)
        for y in (-hy + .035, hy - .035): b.box((s * (hx - .035), y, (z0 + z1) / 2), (.075, .075, z1 - z0), a, .010)
    for i in range(8, 20): b.box((-hx + .02, 0, z0 + .055 + i * .108), (.035, 2 * hy - .09, .098), slat, .007)
    b.box((0, 0, .50), (2 * hx - .10, 2 * hy - .10, .86), dark(), 0); gl = P('Ticket_Kiosk_Glass'); zs, zt = .94, 2.10; zc = (zs + zt) / 2
    b.box((0, 0, 1.995), (2 * hx - .08, 2 * hy - .08, .02), w, 0)
    for s in (1, -1):
        y = s * (hy - .03); gl.box((.0, y, zc), (2 * hx - .20, .008, zt - zs - .1), glass(), 0)
        for x in (-hx + .12, 0, hx - .12): b.box((x, y, zc), (.05, .05, zt - zs), a, .006)
        for z in (zs, zt): b.box((0, y, z), (2 * hx - .1, .055, .05), a, .006)
        notice(b, (-.36, y + s * .006, 1.62), .42, .58, s, 'y')
    x = hx - .03
    for z in (zs, zt): b.box((x, 0, z), (.06, 2 * hy - .1, .05), a, .006)
    for y in (-.62, .62): b.box((x, y, zc), (.06, .06, zt - zs), a, .006); b.box((x, math.copysign(.93, y), zc), (.03, .56, zt - zs - .04), w, .003); notice(b, (x + .017, math.copysign(.93, y), 1.72), .46, .62); notice(b, (x + .017, math.copysign(.93, y), 1.19), .40, .30)
    gl.box((x - .02, 0, 1.60), (.008, 1.18, .94), glass(), 0); b.box((x, 0, 1.115), (.05, 1.18, .04), a, .004); b.box((x + .10, 0, .985), (.34, 1.30, .035), w, .008); b.box((x - .08, 0, 1.045), (.16, .34, .07), steel(), .01); b.box((x + .012, 0, 2.02), (.06, 1.16, .13), a, .006)
    k.append(gl); e = P('Ticket_Kiosk_Light', (0, 0, 1.96)); e.box((-.1, 0, 1.965), (.10, 1.5, .03), lamp(), .004); k.append(e); b.box((-.2, .1, 1.05), (.55, .9, .03), w, .004); b.box((-.25, .25, 1.24), (.05, .42, .30), black(), .01); b.box((-hx + .08, 0, 1.55), (.02, 2.2, .9), mat('Kiosk_Back', (.45, .43, .38), .7), 0)
    b.box((.06, 0, z1 + .03), (2 * hx + .42, 2 * hy + .20, .10), m, .012); b.box((.10, 0, z1 + .19), (2 * hx + .46, 2 * hy + .24, .27), w, .02); b.box((.10, 0, z1 + .072), (2 * hx + .468, 2 * hy + .248, .022), red(), .003); b.box((.10, 0, z1 + .335), (2 * hx + .40, 2 * hy + .18, .03), m, .008)
    b.box((-.35, .55, z1 + .45), (.62, .62, .24), a, .02); b.box((-.35, .55, z1 + .45), (.64, .50, .03), dark(), 0)
    M = T(.10, -hy - .52, 0); r = red(); b.box((0, 0, .05), (.44, .54, .10), dark(), .006, M); b.box((0, 0, .95), (.52, .64, 1.72), r, .018, M); b.box((.262, 0, .97), (.012, .58, 1.62), r, .005, M); b.box((.27, -.06, 1.48), (.016, .34, .27), black(), .008, M); b.box((.279, -.06, 1.48), (.004, .28, .20), screen(), .001, M)
    for y, z, sy, sz in ((.19, 1.52, .10, .16), (.19, 1.28, .10, .10), (-.10, 1.17, .24, .10), (.17, 1.03, .13, .07), (-.10, .72, .30, .16)): b.box((.271, y, z), (.014, sy, sz), steel(), .004, M); b.box((.279, y, z), (.003, sy * .7, sz * .28), dark(), 0, M)
    b.box((.0, 0, 1.835), (.56, .68, .035), r, .01, M); rag(b, (.10 + .2685, -hy - .62, .45), .16, .2, 5); return b, k
def lift_box():
    b, k = P('Lift_Box'), []; m, a = panelgrey(), alu(); d = worn('Lift_Steel', (.60, .61, .61), .32, .9, 31, grime=.4, chips=0, streak=.3, mottle=.06); hx, hy, H = 1.15, 1.05, 3.05
    b.box((0, 0, .07), (2 * hx + .10, 2 * hy + .10, .14), S.granite(), .010); b.box((-.02, 0, H / 2 + .05), (2 * hx - .06, 2 * hy - .06, H - .1), dark(), 0)
    def panels(axis, s, cols, skip=()):
        L = 2 * (hy if axis == 'x' else hx); rows = (.14, 1.10, 2.06, H)
        for i in range(cols):
            for j in range(3):
                if (i, j) in skip: continue
                u = -L / 2 + L * (i + .5) / cols; z = (rows[j] + rows[j + 1]) / 2; su, sz = L / cols - .012, rows[j + 1] - rows[j] - .012; b.box((s * hx, u, z) if axis == 'x' else (u, s * hy, z), (.035, su, sz) if axis == 'x' else (su, .035, sz), m, .006)
    panels('x', -1, 2); panels('y', 1, 2); panels('y', -1, 3, ((1, 1), (1, 2))); gl = P('Lift_Glass')
    for i in range(4): z = 1.24 + i * .455; b.box((0, -hy, z), (2 * hx / 3 - .03, .03, .43), a, .008); b.box((0, -hy - .012, z), (.50, .02, .34), screen(), .004)
    for y in (-.80, .80): b.box((hx, y, H / 2 + .07), (.035, .50, H - .16), m, .006)
    b.box((hx, 0, 2.72), (.035, 1.10, .65), m, .006); b.box((hx - .07, 0, 1.24), (.03, 1.10, 2.2), dark(), 0)          # recessed door with two leaves
    for s in (1, -1): b.box((hx - .045, s * .272, 1.235), (.03, .538, 2.17), d, .004); gl.box((hx - .027, s * .272, 1.40), (.006, .20, 1.20), glass(), 0); b.box((hx - .0315, s * .272, 1.40), (.004, .23, 1.24), screen(), .001); b.box((hx + .01, s * .565, 1.26), (.05, .05, 2.24), a, .008)
    b.box((hx + .01, 0, 2.37), (.05, 1.18, .06), a, .008); b.box((hx - .02, 0, .147), (.10, 1.08, .012), steel(), .002); b.box((hx + .14, 0, 2.52), (.30, 1.36, .05), a, .012)
    e = P('Lift_Light', (hx + .12, 0, 2.49)); e.box((hx + .12, 0, 2.485), (.10, .80, .025), lamp(), .004); k += [gl, e]
    b.box((hx + .022, .80, 1.12), (.02, .15, .36), steel(), .006); b.box((hx + .033, .80, 1.22), (.004, .09, .07), screen(), .001)
    for z in (1.10, 1.02): b.lathe([(.020, 0), (.020, .006), (.014, .010)], black(), 20, T(hx + .032, .80, z) @ AX)
    b.box((0, 0, H + .05), (2 * hx + .16, 2 * hy + .16, .10), a, .012); b.box((-.1, 0, H + .14), (1.5, 1.4, .10), m, .02)
    for i in range(7): b.box((-hx - .02, .0, 2.62 + i * .05), (.03, .9, .012), a, .002, None, 1)
    rag(b, (hx + .019, -.82, 1.55), .28, .36, 7); rag(b, (hx + .0192, -.72, 1.05), .16, .20, 9); return b, k

# ------------------------------------------------------------------ fountain, bikes, cross
def drinking_fountain():
    b = P('Drinking_Fountain'); m = worn('Fountain_Green', (.09, .20, .16), .4, .2, 33, grime=.6, chips=.35); st = steel(); pr = [(.17, 0), (.17, .04), (.145, .06), (.13, .11), (.105, .15), (.085, .22), (.075, .32), (.075, .62), (.09, .67), (.095, .70), (.08, .74), (.10, .78), (.17, .82), (.205, .86), (.215, .885), (.21, .90), (.195, .90), (.185, .875), (.12, .845), (.03, .838)]; b.lathe(pr, m, 40)
    for i in range(12): a = i * TAU / 12; c, s = math.cos(a), math.sin(a); b.tube([(.076 * c, .076 * s, .27), (.076 * c, .076 * s, .60)], .009, m, 6)
    b.lathe([(.035, .840), (.035, .846), (.005, .8465)], steel(), 24); b.tube([(-.12, 0, .85), (-.12, 0, .93), (-.10, 0, .965), (-.06, 0, .975), (-.035, 0, .96)], [.013, .013, .012, .011, .010], st, 14); b.lathe([(.024, .845), (.024, .858), (.015, .864)], st, 18, T(-.12, 0)); b.lathe([(.022, 0), (.022, .012), (.012, .02)], st, 20, T(.077, 0, .53) @ AX)
    b.box((0, 0, .004), (.62, .62, .008), S.concrete(), .002); b.box((.24, 0, .0055), (.10, .30, .011), dark(), .001)
    for i in range(9): b.box((.24, -.128 + i * .032, .011), (.10, .010, .008), m, .002)
    return b, []
def bicycle(b, M, col, seed=0):
    """Plain step-through city bike, front along +X, standing at the origin."""
    q = random.Random(seed); r = .315; xw = .53; pm = worn('Bike_' + col[0], col[1], .35, .1, 35 + len(col[0]), tile=(1., 2.), px=(256, 512), grime=.4, chips=.2); bk = black(); st = alu(); tube = lambda pts, rr, m, n=8: b.tube(pts, rr, m, n, M)
    for x in (-xw, xw):
        n = 36
        for rr, w, m in ((r, .021, bk), (r - .030, .012, st)):
            k = 8; vs = [M @ V((x + (rr + w * math.cos(j * TAU / k)) * math.cos(i * TAU / n), w * .9 * math.sin(j * TAU / k), r + .021 + (rr + w * math.cos(j * TAU / k)) * math.sin(i * TAU / n))) for i in range(n) for j in range(k)]; b.add(vs, [(i * k + j, ((i + 1) % n) * k + j, ((i + 1) % n) * k + (j + 1) % k, i * k + (j + 1) % k) for i in range(n) for j in range(k)], m)
        c = V((x, 0, r + .021)); b.lathe([(.020, -.045), (.028, -.03), (.028, .03), (.020, .045)], st, 12, M @ Matrix.Translation(c) @ R(90, 'X'))
        for i in range(18): a = i * TAU / 18; s = .028 if i % 2 else -.028; b.tube([c + V((.027 * math.cos(a + .5 * (-1) ** (i // 2)), s, .027 * math.sin(a + .5 * (-1) ** (i // 2)))), c + V(((r - .035) * math.cos(a), 0, (r - .035) * math.sin(a)))], .0016, steel(), 3, M)
        a0, a1 = (.15, 2.75) if x < 0 else (.55, 2.5); arc = [(x + (r + .045) * math.cos(a0 + (a1 - a0) * i / 14), 0, r + .021 + (r + .045) * math.sin(a0 + (a1 - a0) * i / 14)) for i in range(15)]; b.tube(arc, .030, bk, 8, M, ref=(0, 1, 0), flat=.25)
    ax, az = xw, r + .021; hb = V((.40, 0, .70)); ht = V((.355, 0, .87)); bb = V((-.06, 0, .285)); sc = V((-.20, 0, .66)); rw = V((-xw, 0, az))
    tube([ht, hb], .021, pm, 12); tube([hb + V((-.0, 0, .04)), (.22, 0, .43), (.08, 0, .33), bb], .025, pm, 12); tube([bb, sc], .018, pm, 12); tube([ht - V((0, 0, .03)), (.14, 0, .53), (-.13, 0, .47)], .014, pm, 10)
    for s in (1, -1):
        tube([bb + V((0, s * .03, 0)), (-.30, s * .045, .305), rw + V((0, s * .055, 0))], .010, pm); tube([sc + V((0, s * .012, -.03)), (-.32, s * .05, .54), rw + V((0, s * .055, 0))], .008, pm); tube([hb + V((0, s * .035, -.02)), (.445, s * .045, .56), (ax, s * .052, az)], [.014, .013, .009], pm)
        tube([ht + V((-.03, 0, .13)), (.33, s * .10, 1.01), (.27, s * .24, 1.02), (.20, s * .29, 1.01)], .011, st, 10); tube([(.24, s * .262, 1.018), (.155, s * .315, 1.004)], .017, bk, 10); tube([(.30, s * .19, 1.01), (.345, s * .25, .995), (.315, s * .29, .985)], .006, bk, 6)
        an = q.uniform(0, 3); c = V((.165 * math.cos(an) * s, s * .075, .165 * math.sin(an) * s)); tube([bb + V((0, s * .06, 0)), bb + c], .010, st); b.box(bb + c + V((0, s * .05, 0)), (.09, .085, .022), bk, .006, M)
    b.box(hb + V((0, 0, -.015)), (.05, .085, .03), pm, .01, M); tube([ht, ht + V((-.03, 0, .14))], .014, st, 10); tube([sc, (-.235, 0, .84)], .013, st, 10); b.loft([[(M @ V((-.38 + .30 * t, hw * math.cos(j * TAU / 12), .865 + .012 * math.cos(t * 6) + hh * math.sin(j * TAU / 12)))) for j in range(12)] for t, hw, hh in ((0, .055, .018), (.12, .095, .03), (.4, .08, .032), (.7, .035, .025), (1, .018, .014))], bk)
    b.lathe([(.088, -.006), (.092, 0), (.088, .006)], bk, 28, M @ Matrix.Translation(bb + V((0, -.045, 0))) @ R(90, 'X')); b.box((-.29, -.052, .318), (.46, .014, .075), bk, .006, M); tube([(-.10, .05, .27), (-.17, .17, .015)], .008, st, 8)
    b.box((.60, 0, .80), (.24, .32, .012), bk, .003, M)                  # front basket from wire
    for z in (.80, .87, .94, 1.01): tube([(.49, -.16, z), (.71, -.17, z), (.73, 0, z), (.71, .17, z), (.49, .16, z), (.49, -.16, z)], .0035, bk, 5)
    for i in range(7): y = -.15 + i * .05; tube([(.71, y, .80), (.725, y, 1.01)], .0028, bk, 4); tube([(.49, y, .80), (.49, y, 1.01)], .0028, bk, 4)
    for i in range(4):
        for s in (1, -1): x = .53 + i * .05; tube([(x, s * .155, .80), (x, s * .168, 1.01)], .0028, bk, 4)
    tube([(.40, 0, .74), (.50, 0, .80)], .010, bk, 6); b.box((.735, 0, .84), (.03, .06, .045), mat('Bike_Lamp_Off', (.7, .7, .68), .2), .01, M); b.box((-.60, 0, .71), (.025, .06, .04), mat('Reflector_Red', (.45, .03, .02), .25), .008, M)
BIKES = (('Teal', (.07, .36, .36)), ('Orange', (.78, .34, .07)), ('White', (.74, .74, .71)))
def bike_dock():
    b, k = P('Bike_Dock'), []; m = worn('Dock_Dark', (.13, .14, .15), .45, .3, 37, grime=.6, chips=.2); a = alu(); n, sp = 10, .64; y0 = -sp * (n - 1) / 2; b.box((0, 0, .03), (.42, n * sp + .1, .06), m, .012)
    for i in range(n):
        y = y0 + i * sp; b.plate([(-.07, 0), (.07, 0), (.07, .62), (.05, .78), (-.05, .78), (-.07, .62)], -.07, .07, m, T(0, y, .06) @ R(0, 'Z'), .012); b.box((.075, y, .60), (.03, .10, .26), a, .010); b.box((.092, y, .64), (.008, .07, .10), black(), .003); b.box((.088, y, .53), (.012, .05, .03), screen(), .002); b.box((.10, y, .74), (.06, .05, .05), black(), .010)
    for i, j in ((0, 0), (1, 1), (3, 0), (4, 2), (7, 0)): y = y0 + i * sp; bicycle(b, T(.90, y + .0, .0) @ R(180, 'Z') @ T(0, 0, 0), BIKES[j], i)
    y = y0 - .78; b.box((0, y, .03), (.36, .60, .06), m, .01); b.box((0, y, 1.08), (.14, .46, 2.05), m, .02); b.box((.074, y, 1.62), (.012, .38, .66), a, .006); notice(b, (.0815, y, 1.62), .34, .60); b.box((.075, y, 1.10), (.016, .26, .20), black(), .006); b.box((.084, y, 1.10), (.004, .20, .14), screen(), .001); b.box((0, y, 2.14), (.20, .52, .05), a, .012); return b, k
def carved_wood():
    if 'Carved_Oak' in S.MAT: return S.MAT['Carved_Oak']
    w, h = 512, 1024; g = rnoise(w, h, 60, 4, 41, 3); b = rnoise(w, h, 6, 3, 42, 4); cr = rnoise(w, h, 26, 2, 43, 3); ck = np.clip((cr - .74) * 14, 0, 1); f = rnoise(w, h, 200, 40, 44, 2); t = .75 + .55 * (g - .5) + .35 * (b - .5) + .15 * (f - .5); c = np.array((.225, .150, .105)) * t[..., None]; gy = np.clip(b * 1.4 - .5, 0, 1)[..., None] * .45; c = c * (1 - gy) + np.array((.30, .275, .25)) * t[..., None] * gy; c *= (1 - .75 * ck)[..., None]
    return finish('Carved_Oak', c, np.clip(.78 + .12 * (f - .5), 0, 1), .4 * g + .1 * f - .8 * ck, 0, 1.8, (1., 2.))
def wooden_cross():
    """Tall ringed cross with a lower beam and two short uprights, as in the photos; its carving is a pattern of our own."""
    b = P('Wooden_Cross'); m = carved_wood(); pl = worn('Plinth_Cream', (.74, .67, .54), .8, 0, 45, tile=(2., 2.), px=(512, 512), grime=.75, chips=.35, under=(.45, .42, .38), mottle=.08, fleck=.12); b.box((0, 0, .24), (1.10, 2.70, .48), pl, .012); b.box((0, 0, .505), (1.16, 2.76, .055), stone('Plinth_Cap', (.60, .57, .51), 47), .010)
    z0 = .53; D = .20; zr, ro, ri = 3.12, .78, .60
    def beam(c, L, w, axis, d=D, ends=(1, 1), carve=True):       # axis 'y' or 'z'; stepped chamfered ends, raised borders and diamonds on both faces
        s = lambda along, across, dep: (dep, across, along) if axis == 'z' else (dep, along, across); cc = V(c); b.box(c, s(L, w, d), m, .016)
        for e, on in zip((-1, 1), ends):
            if on: o = V(s(e * (L / 2 + .035), 0, 0)); b.box(cc + o, s(.07, w * .70, d * .70), m, .016); b.box(cc + o * (1 + .055 / o.length), s(.05, w * .42, d * .42), m, .012)
        if not carve: return
        for f in (1, -1):
            x = f * d / 2
            for t in (-1, 1): b.box(cc + V(s(0, t * (w / 2 - .024), x)), s(L - .06, .014, .014), m, .004, None, 1)
            n = max(1, int(L / .20))
            for i in range(n):
                u = -L / 2 + L * (i + .5) / n; o = cc + V(s(u, 0, x))
                if i % 3 == 1:
                    for a in range(6): b.box((0, 0, 0), (.016, .018, .062), m, .005, T(*o) @ R(a * 60, 'X') @ T(0, 0, .036), 1)
                    b.lathe([(.016, -.006), (.016, .008), (.008, .012)], m, 10, T(*o) @ R(90 * f, 'Y'))
                else: b.box((0, 0, 0), (.018, .062, .062), m, .006, T(*o) @ R(45, 'X'), 1); b.box((0, 0, 0), (.028, .026, .026), m, .004, T(*o) @ R(45, 'X'), 1)
    beam((0, 0, (z0 + 3.98) / 2), 3.98 - z0, .24, 'z', D, (0, 1)); beam((0, 0, zr), 1.96, .22, 'y', D * .9); b.ring(ro, ri, -.065, .065, m, 64, T(0, 0, zr) @ AX, .012)
    for f in (1, -1):
        b.ring(ro - .02, ro - .038, .060, .075, m, 64, T(0, 0, zr) @ R(90 * f, 'Y'), .003); b.ring(ri + .038, ri + .02, .060, .075, m, 64, T(0, 0, zr) @ R(90 * f, 'Y'), .003)
        for i in range(32): b.box((f * .066, 0, 0), (.016, .036, .036), m, .005, T(0, 0, zr) @ R(i * 360 / 32 + 5.6, 'X') @ T(0, 0, (ro + ri) / 2) @ R(45, 'X'), 1)
    beam((0, 0, 1.72), 1.74, .19, 'y', D * .95)
    for s in (1, -1): beam((0, s * .62, (z0 + 1.98) / 2), 1.98 - z0, .19, 'z', D * .85, (0, 1)); b.box((0, s * .62, z0 + .012), (.30, .30, .024), S.iron(), .004); [b.lathe([(.018, 0), (.018, .012), (.010, .018)], S.iron(), 6, T(f * D * .47, s * .62, 1.72) @ R(90 * f, 'Y')) for f in (1, -1)]
    b.box((0, 0, z0 + .012), (.34, .36, .024), S.iron(), .004); b.box((D / 2 + .012, 0, 1.72), (.012, .34, .17), mat('Brass_Aged', (.62, .52, .32), .4, .9), .003); return b, []

# ------------------------------------------------------------------ poles
def lamp_single_arm():
    """The lens centre hangs at (0, -1.6, 8.20): on a 0.13 m pavement that is where the game already lights the road."""
    b, k = P('Street_Lamp_Single'), []; m = polegrey(); hd = worn('Lamp_Head_Grey', (.20, .21, .22), .4, .4, 49, tile=(1., 1.), px=(256, 256), grime=.35, chips=.1); L, zl = 1.6, 8.20; S.flange(b, .105, m, .19); b.lathe([(.105, .02), (.105, 1.25), (.098, 1.30), (.050, 7.7), (.050, 8.05)], m, 28); b.lathe([(.062, 7.62), (.066, 7.64), (.066, 7.86), (.056, 7.90)], m, 24); b.lathe([(.050, 8.05), (.052, 8.07), (.03, 8.12), (.004, 8.13)], m, 20)
    b.box((.098, 0, .80), (.022, .10, .42), m, .008); b.lathe([(.010, 0), (.010, .006)], steel(), 6, T(.109, 0, .95) @ AX); n = 20; Y = lambda t: (0, -.04 - (L - .34) * t, 7.74 + .62 * math.sin(t * math.pi / 2) ** 1.0); b.tube([Y(i / n) for i in range(n + 1)], [.034 - .008 * i / n for i in range(n + 1)], m, 16)
    zh = zl + .06; ry, rx = .36, .19                                     # flat oval head
    b.loft([[(rx * e * math.cos(i * TAU / 40), -L + ry * e * math.sin(i * TAU / 40), z) for i in range(40)] for e, z in ((.80, zl + .012), (.97, zl + .018), (1, zl + .035), (.98, zl + .055), (.80, zl + .085), (.45, zl + .105), (.10, zl + .110))], hd)
    b.tube([Y(.96), (0, -L + .36, zl + .115), (0, -L + .16, zl + .085)], [.030, .032, .024], m, 14); e = P('Lamp_Lens', (0, -L, zl)); e.loft([[(x, -L + y, zl + z) for x, y in rounded(rect(.115 * q, .235 * q), .05)] for q, z in ((.94, .0), (1, .004), (1, .016))], lamp()); k.append(e)
    for i in range(6): b.box((0, -L - .15 + i * .06, zl + .108), (.16, .008, .014), hd, .002, None, 1)
    rag(b, (.107, 0, 1.62), .14, .26, 11, wrap=.0935); rag(b, (-.106, 0, 1.50), .12, .20, 12, -1, wrap=.0955); b.props = {'light_centre': [0, -L, zl]}; return b, k
def trolley_pole_plain():
    """Bare steel pole for span wires; the wires themselves are in trolley_wires.glb. Eye band at 7.1 m."""
    b = P('Trolley_Pole'); m = worn('Trolley_Pole_Paint', (.47, .485, .48), .5, .3, 51, grime=.75, chips=.28, streak=.7, **tall); c = S.concrete(); b.lathe([(.27, 0), (.27, .05), (.25, .07), (.17, .08)], c, 28); b.lathe([(.155, .06), (.155, .55), (.148, .57), (.148, 2.9), (.142, 2.92), (.135, 2.95), (.122, 5.6), (.116, 5.64), (.108, 5.67), (.098, 8.0)], m, 32); b.lathe([(.098, 8.0), (.112, 8.01), (.112, 8.04), (.07, 8.09), (.01, 8.11)], m, 28); b.box((.146, 0, .95), (.025, .13, .36), m, .008)
    for z in (6.25, 7.1): b.ring(.122, .10, z - .045, z + .045, S.galv(), 28, b=.004)
    for i in range(4): a = i * 90; b.ring(.030, .017, -.007, .007, S.galv(), 14, R(a, 'Z') @ T(.142, 0, 7.1) @ R(90, 'X'), .002)
    rag(b, (.152, 0, 1.75), .20, .30, 13, wrap=.148); rag(b, (-.1515, 0, 1.55), .19, .34, 14, -1, wrap=.148); rag(b, (.1525, 0, 1.36), .13, .16, 15, wrap=.148); return b, []

# ------------------------------------------------------------------ covers: flat plates 4 mm proud, relief drawn in the pictures
def relief(name, X, Y, h, wear, seed, col=(.235, .225, .215), dirt=(.17, .15, .125), metal=.55):
    n = X.shape[0]; f = S.noise(n, [128, 256], seed, .8); b = S.noise(n, [3, 6, 12, 24], seed + 1); low = np.clip(1 - h, 0, 1); c = np.array(col) * (.80 + .35 * b + .25 * (f - .5))[..., None]; rust = np.clip(b * 2 - 1.05, 0, 1)[..., None] * .7; c = c * (1 - rust) + np.array((.31, .185, .11)) * (.7 + .6 * f[..., None]) * rust; d = (low * .75 + .15 * b)[..., None]; c = c * (1 - d) + np.array(dirt) * (.7 + .5 * f[..., None]) * d; ro = np.clip(wear + .30 * low + .18 * (f - .5) + .2 * rust[..., 0], .15, 1); return finish(name, c, ro, h + .10 * f, metal, 3.2)
def disc(b, r, m, k=72, t=.004):
    vs = [(r * math.cos(i * TAU / k), r * math.sin(i * TAU / k), 0) for i in range(k)] + [((r - .004) * math.cos(i * TAU / k), (r - .004) * math.sin(i * TAU / k), t) for i in range(k)]; uv = lambda p: (p[0] / r / 2 + .5, p[1] / r / 2 + .5); fs = [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)] + [tuple(range(k, 2 * k))]; b.add(vs, fs, m, [[uv(vs[j]) for j in f] for f in fs], solid=False)
def slab(b, hx, hy, m, t=.004):
    o = rect(hx, hy); vs = [(x, y, 0) for x, y in o] + [(x * (1 - .004 / hx), y * (1 - .004 / hy), t) for x, y in o]; h = max(hx, hy); uv = lambda p: (p[0] / h / 2 + .5, p[1] / h / 2 + .5); fs = [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)] + [(4, 5, 6, 7)]; b.add(vs, fs, m, [[uv(vs[j]) for j in f] for f in fs], solid=False)
def manhole_road():
    b = P('Manhole_Road'); r = .40; X, Y = grid(1024, r); q = np.hypot(X, Y); a = np.arctan2(Y, X); on = lambda d: np.clip(.5 - d / .0016, 0, 1); h = np.where(q > .318, .85, .12); h = np.where(np.abs(q - .318) < .005, 0, h); h = np.maximum(h, on(np.abs(q - .298) - .010)); h = np.maximum(h, on(np.abs(q - .165) - .006))
    s = np.minimum(np.abs(((a / TAU * 24) % 1) - .5) / 24 * TAU * q, 9); h = np.maximum(h, np.where((q > .185) & (q < .275), on(s - .011), 0)); cx, cy = (X / .036 + .5) % 1 - .5, (Y / .036 + .5) % 1 - .5; h = np.maximum(h, np.where(q < .150, on((np.maximum(abs(cx), abs(cy)) - .30) * .036), 0))
    for t in (0, math.pi): h = np.where(np.hypot(X - .232 * math.cos(t), Y - .232 * math.sin(t)) < .020, 0, h)
    disc(b, r, relief('Manhole_Road_Iron', X, Y, h, .34, 61)); return b, []
def manhole_pavement():
    b = P('Manhole_Pavement'); r = .34; X, Y = grid(512, r); q = np.maximum(np.abs(X), np.abs(Y)); on = lambda d: np.clip(.5 - d / .0024, 0, 1); h = np.where(q > .295, .9, .15); h = np.where(np.abs(q - .293) < .005, 0, h)
    for s, o in ((1, 0), (-1, .5)): U, W = (X + s * Y) / math.sqrt(2) / .030 + o, (X - s * Y) / math.sqrt(2) / .030; e = (np.floor(U) + np.floor(W)) % 2 == (0 if s > 0 else 1); u, w = U % 1 - .5, W % 1 - .5; h = np.maximum(h, np.where((q < .272) & e, on((np.hypot(u / 2.4, w) - .16) * .030), 0))
    for x, y in ((-.23, 0), (.23, 0)): h = np.where(dbox(X, Y, x, y, .012, .040, .010) < 0, 0, h)
    slab(b, r, r, relief('Manhole_Pavement_Iron', X, Y, h, .42, 63, (.26, .255, .245))); return b, []
def drain_cover():
    b = P('Drain_Cover'); hx, hy = .19, .27; X, Y = grid(512, hy); on = lambda d: np.clip(.5 - d / .002, 0, 1); f = np.maximum(np.abs(X) - hx, np.abs(Y) - hy); h = np.where(f > -.030, .9, .7); h = np.where(np.abs(f + .031) < .003, 0, h); sl = np.zeros(X.shape)
    for i in range(9):
        for s in (1, -1): sl = np.maximum(sl, on(dbox(X, Y, s * .075, -.200 + i * .050, .062, .013, .012)))
    h = h * (1 - sl); m = relief('Drain_Iron', X, Y, h, .45, 65, (.215, .205, .195)); im = m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].links[0].from_node.image; p = np.empty(512 * 512 * 4, np.float32); im.pixels.foreach_get(p); p = p.reshape(512, 512, 4); p[..., :3] *= (1 - .93 * sl)[..., None]; im.pixels.foreach_set(p.ravel()); im.pack(); slab(b, hx, hy, m); return b, []

# ------------------------------------------------------------------ planter, scooter, waste
def low_planter():
    b = P('Low_Planter'); m = stone('Terrazzo_Pale', (.60, .585, .55), 67, grime=.8, fleck=.30); hx, hy, H = .30, .75, .50; B = lambda e, z: [(x, y, z) for x, y in rounded(rect(hx + e, hy + e), .05, 4)]
    b.loft([B(-.05, .05), B(-.045, .055), B(-.012, .40), B(0, .41), B(0, H - .01), B(-.01, H), B(-.05, H), B(-.055, H - .01), B(-.06, H - .07)], m)
    for y in (-.5, .5): b.box((0, y, .027), (.44, .16, .054), m, .006)
    b.box((0, 0, H - .075), (2 * hx - .13, 2 * hy - .13, .05), worn('Soil', (.15, .11, .08), .95, 0, 69, tile=(1., 1.), px=(256, 256), grime=.2, chips=0, fleck=.5, mottle=.25), .01); g = (twig('Leaf_Box_Dark', (.13, .22, .09)), twig('Leaf_Box_Light', (.24, .34, .13)))
    for i, y in enumerate((-.47, 0, .47)): shrub(b, 0, y, H - .02, .21, .25, .27 - .03 * (i == 1), 620, g, 70 + i)
    q = random.Random(9)
    for i in range(9): leaf(b, V((q.uniform(-.2, .2), q.uniform(-.65, .65), H - .035)), V((q.gauss(0, 1), q.gauss(0, 1), .1)), V((0, 0, 1)), .07, .035, twig('Leaf_Fallen', (.42, .29, .12)))
    b.box((hx - .055 + .012, .21, H - .035), (.03, .03, .012), mat('Litter_White', (.85, .84, .8), .7), .005); return b, []
def waste_bell(kind, col):
    def f():
        b = P('Waste_Bell_' + kind); m = worn('Bell_' + kind, col, .5, 0, 71 + len(kind), grime=.55, chips=0, streak=.55, mottle=.12); bk = black(); pr = [(.585, .10), (.60, .13), (.60, .22), (.578, .25), (.572, .60), (.560, .95), (.535, 1.20), (.480, 1.42), (.385, 1.58), (.24, 1.68), (.13, 1.715), (.12, 1.76), (.05, 1.775)]
        sq = lambda r, z: 1 + .035 * (z < 1.45); b.lathe([(.55, .02), (.56, .10), (.57, .105)], dark(), 48); b.lathe(pr, m, 56)
        for i in range(20):         # moulded ribs
            a = i * 18 + 9
            if min(abs((a - t + 180) % 360 - 180) for t in (0, 90, 180, 270)) < 14: continue
            b.tube([((r + .004) * math.cos(math.radians(a)), (r + .004) * math.sin(math.radians(a)), z) for r, z in ((.576, .28), (.570, .60), (.560, .93), (.535, 1.18))], .016, m, 6)
        for i in range(4):
            M = R(i * 90, 'Z') @ T(.49, 0, 1.36) @ R(63, 'Y'); b.ring(.145, .105, -.03, .045, bk, 28, M, .008); b.lathe([(.108, -.02), (.108, .010)], dark(), 28, M)
            for j in range(5): b.box((-.075 + j * .0375, 0, .025), (.004, .19 - abs(j - 2) * .03, .03), bk, .001, M, 1)
        b.box((.590, 0, .72), (.012, .34, .42), mat('Label_White', (.80, .80, .76), .5), .004); notice(b, (.5975, 0, .72), .28, .36); b.tube([(0, -.07, 1.74), (0, -.07, 1.85), (0, -.04, 1.885), (0, .04, 1.885), (0, .07, 1.85), (0, .07, 1.74)], .013, S.galv(), 10)
        for i in range(4): b.lathe([(.05, 0), (.05, .11)], bk, 14, R(45 + 90 * i, 'Z') @ T(.46, 0, 0))
        return b, []
    return f
def waste_container():
    b = P('Waste_Container'); m = worn('Container_Plastic', (.15, .20, .17), .55, 0, 79, grime=.7, chips=0, streak=.6, mottle=.12); lid = worn('Container_Lid', (.12, .165, .14), .5, 0, 81, grime=.4, chips=0, streak=.3); g = S.galv(); bk = black(); O = lambda hx, hy, z, r=.08: [(x, y, z) for x, y in rounded(rect(hx, hy), r, 4)]
    b.loft([O(.36, .53, .26), O(.39, .56, .30), O(.49, .655, 1.10), O(.53, .69, 1.105), O(.53, .69, 1.17), O(.51, .67, 1.175)], m); hx, hy = .53, .69; n = 10
    pr = [(-hx - .02, 1.175), (-hx - .02, 1.21)] + [(-(hx + .01) * math.cos(t), 1.21 + .17 * math.sin(t)) for t in (math.pi * i / n for i in range(1, n))] + [(hx + .02, 1.21), (hx + .02, 1.175)]; b.loft([[(x * e, y, 1.175 + (z - 1.175) * e2) for x, z in pr] for y, e, e2 in ((-hy - .015, .985, .90), (-hy + .01, 1, 1), (hy - .01, 1, 1), (hy + .015, .985, .90))], lid)
    for i in range(6): y = -.55 + i * .22; b.tube([(x * 1.004, y, z + .002) for x, z in pr[2:-2]], .010, lid, 6)
    for s in (1, -1):
        b.lathe([(.022, 0), (.022, .09), (.034, .092), (.034, .10)], g, 16, T(0, s * .69, 1.02) @ R(-90 * s, 'X')); b.tube(fillet([(s * .53, -.45, 1.14), (s * .585, -.45, 1.14), (s * .585, .45, 1.14), (s * .53, .45, 1.14)], .04), .013, bk, 10)
        for i in range(5): y = -.44 + i * .22; b.bar([(s * .402, y, .34), (s * .489, y, 1.06)], .05, .02, m)
        for y in (-.42, .42):
            M = T(s * .33, y, 0) @ R(17 * (1 if y > 0 else -2) * s, 'Z'); b.box((0, 0, .245), (.13, .11, .02), g, .003, M); [b.box((-.02, q * .035, .17), (.05, .006, .15), g, .002, M) for q in (1, -1)]; b.lathe([(.095, -.022), (.10, -.018), (.10, .018), (.095, .022)], bk, 28, M @ T(-.035, 0, .10) @ R(90, 'X')); b.lathe([(.05, -.026), (.05, .026)], g, 18, M @ T(-.035, 0, .10) @ R(90, 'X'))
    notice(b, (.4595, .25, .78), .20, .26); rag(b, (.465, -.22, .80), .18, .22, 17); b.box((0, .05, 1.0), (.2, .2, .1), dark(), 0); return b, []
def bin_framed():
    b = P('Bin_Framed'); fr = iron(); m = worn('Bin_Panel', (.20, .21, .22), .5, .3, 83, grime=.6, chips=.3); b.tube(fillet([(0, -.29, .0), (0, -.29, 1.02), (0, .29, 1.02), (0, .29, .0)], .07, 6), .019, fr, 14)
    for y in (-.29, .29): b.lathe([(.055, 0), (.055, .008), (.03, .014)], fr, 18, T(0, y))
    o = lambda e, z: [(x, y, z) for x, y in rounded(rect(.15 + e, .235 + e), .03, 3)]; b.loft([o(-.03, .20), o(-.025, .195), o(0, .88), o(.01, .885), o(.01, .915), o(-.012, .915), o(-.014, .84)], m); b.box((0, 0, .842), (.26, .43, .006), dark(), 0)
    for s in (1, -1): b.tube([(0, s * .29, .66), (0, s * .235, .66)], .012, fr, 10); b.box((s * .150, 0, .60), (.010, .34, .012), fr, .002); b.box((s * .142, 0, .34), (.010, .34, .012), fr, .002)
    return b, []
def bike_hoop():
    b = P('Bike_Hoop'); m = iron(); b.tube(fillet([(0, -.24, 0), (0, -.24, .82), (0, .24, .82), (0, .24, 0)], .23, 10), .024, m, 16)
    for y in (-.24, .24): b.lathe([(.07, 0), (.07, .008), (.035, .016)], m, 20, T(0, y))
    return b, []
def delivery_scooter():
    """The project's own traffic scooter without its rider, on its centre stand, with a plain carrier box."""
    b = P('Delivery_Scooter'); k = []; old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, 'traffic_scooter.glb')); obs = [o for o in bpy.data.objects if o not in old]
    for o in obs:
        if o.type == 'MESH' and o.name.split('.')[0] == 'Steering': o.rotation_mode = 'XYZ'; o.rotation_euler.z += math.radians(24)
    bpy.context.view_layer.update(); off = {'HeadlightEmissive': (.62, .64, .66), 'TaillightEmissive': (.30, .02, .015), 'BrakeLightEmissive': (.36, .02, .015), 'IndicatorLeftEmissive': (.62, .27, .05), 'IndicatorRightEmissive': (.62, .27, .05)}
    for o in obs:
        if o.type != 'MESH' or o.name.startswith('Rider'): continue
        W = Matrix.Translation((0, 0, .022)) @ o.matrix_world
        for i, q in enumerate(o.data.materials):
            nm = q.name.split('.')[0]
            if nm in off: o.data.materials[i] = mat('Scooter_' + nm.replace('Emissive', '_Off'), off[nm], .2)
            elif nm == 'CarPaint': o.data.materials[i] = mat('Scooter_Paint', (.26, .30, .33), .35)
        me = o.data.copy(); me.transform(W); me.name = 'Scooter_' + o.name.split('.')[0]; q = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(q); k.append(q)
    for o in obs: bpy.data.objects.remove(o)
    f = worn('Carrier_Fabric', (.10, .29, .27), .8, 0, 85, tile=(1., 1.), px=(512, 512), grime=.35, chips=0, mottle=.15, fleck=.25); bk = black(); g = S.galv(); xc, zc = -.62, 1.13
    b.box((xc, 0, .885), (.40, .36, .025), g, .006); b.box((xc, 0, zc), (.44, .46, .46), f, .035, seg=3); b.box((xc, 0, zc + .16), (.448, .468, .012), bk, .004)
    for s in (1, -1): b.box((xc, s * .234, zc - .02), (.36, .006, .05), mat('Reflective_Strip', (.72, .73, .72), .3, .3), .002)
    b.box((xc - .224, 0, zc - .02), (.006, .38, .05), mat('Reflective_Strip'), .002); b.tube(fillet([(xc + .08, 0, zc + .23), (xc + .06, 0, zc + .275), (xc - .06, 0, zc + .275), (xc - .08, 0, zc + .23)], .02), .010, bk, 8)
    for s in (1, -1): b.tube([(-.20, s * .08, .27), (-.26, s * .15, .02), (-.33, s * .165, .012)], .011, g, 8); b.box((-.27, s * .155, .008), (.07, .035, .014), g, .004); b.tube([(-.78, s * .13, .80), (-.80, s * .15, .885), (-.45, s * .15, .885), (-.42, s * .13, .80)], .008, bk, 6)
    return b, k

ITEMS = dict(pole_clock=pole_clock, ball_bollard=ball_bollard, flower_kiosk=flower_kiosk, ticket_kiosk=ticket_kiosk, lift_box=lift_box, metro_sign=metro_sign, drinking_fountain=drinking_fountain, bike_dock=bike_dock, wooden_cross=wooden_cross, lamp_single_arm=lamp_single_arm, bus_stop_post=bus_stop_post,
    manhole_road=manhole_road, manhole_pavement=manhole_pavement, drain_cover=drain_cover, low_planter=low_planter, delivery_scooter=delivery_scooter, waste_bell_yellow=waste_bell('Yellow', (.72, .55, .07)), waste_bell_blue=waste_bell('Blue', (.07, .15, .42)), waste_bell_green=waste_bell('Green', (.06, .30, .15)),
    waste_container=waste_container, trolley_pole_plain=trolley_pole_plain, bin_framed=bin_framed, bike_hoop=bike_hoop)
def clear(): S.clear(); TILE.clear()
def build(names):
    os.makedirs(OUT, exist_ok=True)
    for nm in names or ITEMS:
        t0 = time.time(); clear(); b, kids = ITEMS[nm](); o = b.make()
        for e in kids:
            if isinstance(e, S.P): e.make(o)
            else: e.parent = o
        for a, v in getattr(b, 'props', {}).items(): o[a] = v
        f = os.path.join(OUT, 'street2_%s.glb' % nm); bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', export_yup=True, export_apply=True, export_extras=True, export_animations=False, export_image_format='JPEG', export_image_quality=88); print('BUILT %-28s %6.2f MB %5.1f s' % (nm, os.path.getsize(f) / 1e6, time.time() - t0), flush=True)
def check(names):
    """Same faults street.py looks for, on our files."""
    keep, S.ITEMS = S.ITEMS, dict.fromkeys(names or ITEMS); load0 = S.load; S.load = load; join = os.path.join
    old = S.os.path.join; S.os.path.join = lambda *a: old(*[p.replace('street_', 'street2_', 1) if isinstance(p, str) and p.startswith('street_') and p.endswith('.glb') else p for p in a])
    try: S.check()
    finally: S.os.path.join = old; S.ITEMS = keep; S.load = load0
def load(nm): old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, ('' if nm.startswith('street') else 'street2_') + nm + '.glb')); return [o for o in bpy.data.objects if o not in old]
SHEETS = {'1': dict(width=17, look=(-.1, 3.0), elev=16, post=(-8.0, 0), items=[('flower_kiosk', -5.6, 6.5, 28), ('ticket_kiosk', -.6, 6.5, 24), ('lift_box', 4.4, 6.5, 30), ('pole_clock', 7.4, 6.5, 25), ('wooden_cross', -5.7, .4, 25), ('metro_sign', -2.9, .6, 25), ('bus_stop_post', -1.5, .3, 25), ('drinking_fountain', -.4, 0, 20), ('low_planter', 1.2, 0, 65), ('bin_framed', 2.6, 0, 25), ('ball_bollard', 3.5, 0, 0), ('bike_hoop', 4.3, 0, 35), ('delivery_scooter', 6.2, .2, -50)]),
    '2': dict(width=19, look=(0, 4.6), elev=16, post=(-9.0, 0), items=[('lamp_single_arm', -7.2, 4, 60), ('trolley_pole_plain', -4.6, 4, 20), ('bike_dock', 1.2, 4.4, 20), ('waste_bell_yellow', -6.4, 0, 15), ('waste_bell_blue', -4.9, 0, 0), ('waste_bell_green', -3.4, 0, -15), ('waste_container', -1.3, 0, 28), ('manhole_road', 1.4, 0, 0), ('manhole_pavement', 2.8, 0, 0), ('drain_cover', 4.0, 0, 90)])}
def sheet(which):
    s = SHEETS[which]; clear(); S.load = load; sc = S.stage(s['items']); S.gpu(sc); sc.cycles.time_limit = 15; sc.render.resolution_x, sc.render.resolution_y = 1600, 900; S.ref_post(*s['post']); e = math.radians(s['elev']); tx, tz = s['look']; tgt = V((tx, 0, 0)) + V((0, math.sin(e), math.cos(e))) * tz; os.makedirs(REN, exist_ok=True); S.shoot(sc, os.path.join(REN, 'street2_sheet_%s.png' % which), tgt + V((0, -math.cos(e), math.sin(e))) * 90, tgt, s['width'])
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['--build']
    if a[0] == '--build': build(a[1:])
    elif a[0] == '--check': check(a[1:])
    elif a[0] == '--sheet': sheet(a[1])
