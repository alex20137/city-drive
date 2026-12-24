"""Street furniture for a central Bucharest square: one GLB per item, everything made here (no outside images or meshes).

Blender -b -P street.py -- --build [name ...]     write unreal/import/assets/street_<name>.glb
Blender -b -P street.py -- --check                re-import every GLB and print measurements and faults
Blender -b -P street.py -- --sheet tall|small     render unreal/renders/assets/street_sheet_<which>.png from the GLBs

Conventions: metres, Z up, origin on the pavement at the foot of the item. The FRONT (sign face, lenses, open side of
the shelter, bench seat) looks along +X, so a driver reading a sign travels along -X. For a travel heading h, rotate by
h + 180 degrees. Overhead arms reach toward -Y, which is over the road when the pole stands on the driver's right.
Railing and bench run along Y. The metro stair goes below z = 0: cut the pavement with its 'ground_cutout' property.
"""
import bpy, bmesh, math, sys, os, random, time
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'import', 'assets'); REN = os.path.join(ROOT, 'renders', 'assets')
TAU = math.tau; V = Vector
T = lambda x=0, y=0, z=0: Matrix.Translation((x, y, z))
R = lambda deg, axis: Matrix.Rotation(math.radians(deg), 4, axis)
AX = R(90, 'Y')                      # turns a Z-axis lathe into one along +X

# ------------------------------------------------------------------ drawing small textures with distance fields
def grid(n, half): a = (np.arange(n) + .5) / n * 2 * half - half; return np.meshgrid(a, a)      # row 0 is the bottom
def dcirc(X, Y, x, y, r): return np.hypot(X - x, Y - y) - r
def dbox(X, Y, x, y, hx, hy, r=0):
    qx, qy = np.abs(X - x) - hx + r, np.abs(Y - y) - hy + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
def dline(X, Y, pts, r):
    d = np.full(X.shape, 9e9)
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        ex, ey = bx - ax, by - ay; t = np.clip(((X - ax) * ex + (Y - ay) * ey) / (ex * ex + ey * ey + 1e-12), 0, 1)
        d = np.minimum(d, np.hypot(X - ax - ex * t, Y - ay - ey * t))
    return d - r
def dpoly(X, Y, pts, r=0):           # convex, counter-clockwise, corners rounded by r
    d = np.full(X.shape, -9e9); outs = np.full(X.shape, 9e9)
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        l = math.hypot(bx - ax, by - ay); d = np.maximum(d, ((X - ax) * (by - ay) - (Y - ay) * (bx - ax)) / l)
    if r: outs = dline(X, Y, inset(pts, r) + inset(pts, r)[:1], r); d = np.where(d < -r, d, outs)
    return d
def inset(pts, k):
    o = []; n = len(pts)
    for i in range(n):
        p, a, b = V(pts[i]), V(pts[i - 1]), V(pts[(i + 1) % n]); u, w = (p - a).normalized(), (b - p).normalized()
        nu, nw = V((-u.y, u.x)), V((-w.y, w.x)); m = (nu + nw); m /= max(m.dot(nu), 1e-6); o.append(tuple(p + m * k))
    return o
def paint(img, d, col, px): a = np.clip(.5 - d / px, 0, 1)[..., None]; img[..., :3] = img[..., :3] * (1 - a) + np.array(col) * a; return a[..., 0]
def noise(n, octs, seed, fall=.55, stretch=1):
    r = np.random.default_rng(seed); out = np.zeros((n, n)); amp = 1
    for o in octs:
        ox, oy = o, max(1, int(o / stretch)); g = r.random((oy, ox)); x = np.arange(n) * ox / n; y = np.arange(n) * oy / n
        i, j = x.astype(int), y.astype(int); f, h = x - i, y - j; f = (f * f * (3 - 2 * f))[None]; h = (h * h * (3 - 2 * h))[:, None]; i2, j2 = (i + 1) % ox, (j + 1) % oy
        out += amp * ((g[np.ix_(j, i)] * (1 - f) + g[np.ix_(j, i2)] * f) * (1 - h) + (g[np.ix_(j2, i)] * (1 - f) + g[np.ix_(j2, i2)] * f) * h); amp *= fall
    return (out - out.min()) / (out.max() - out.min())
def bump(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; l = np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([-dx / l * .5 + .5, -dy / l * .5 + .5, 1 / l * .5 + .5], -1)
def image(name, rgb, data=False):
    h, w = rgb.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=rgb.shape[2] == 4); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    px = np.ones((h, w, 4), np.float32); px[..., :rgb.shape[2]] = np.clip(rgb, 0, 1); im.pixels.foreach_set(px.ravel()); im.file_format = 'PNG'; im.pack(); return im

RED, BLUE, WHITE, BLACK = (.70, .06, .09), (.02, .28, .60), (.93, .93, .92), (.05, .05, .05)
WALK = [([(0, .42), (0, .06)], .125), ([(-.03, .02), (-.2, -.34), (-.29, -.74)], .072), ([(-.29, -.76), (-.41, -.75)], .055), ([(.03, .02), (.17, -.34), (.4, -.64)], .072), ([(.4, -.64), (.36, -.75)], .055),
        ([(-.05, .45), (-.27, .22), (-.38, .02)], .052), ([(.05, .45), (.25, .22), (.27, -.02)], .052)]
STAND = [([(-.06, .42), (-.06, .0)], .11), ([(.06, .42), (.06, .0)], .11), ([(-.08, .0), (-.08, -.76)], .075), ([(.08, .0), (.08, -.76)], .075), ([(-.19, .44), (-.24, .0)], .05), ([(.19, .44), (.24, .0)], .05)]
def figure(X, Y, parts, cx, cy, s):
    d = dcirc(X, Y, cx, cy + .7 * s, .135 * s)
    for pts, r in parts: d = np.minimum(d, dline(X, Y, [(cx + x * s, cy + y * s) for x, y in pts], r * s))
    return d
def tri(side, up): h = side * math.sqrt(3) / 2; p = [(-side / 2, -h / 3), (side / 2, -h / 3), (0, 2 * h / 3)]; return p if up else [(-x, -y) for x, y in p]
def octagon(a): t = a * math.tan(math.pi / 8); return [(a, -t), (a, t), (t, a), (-t, a), (-a, t), (-a, -t), (-t, -a), (t, -a)]
def circle(r, k=48): return [(r * math.cos(i * TAU / k), r * math.sin(i * TAU / k)) for i in range(k)]
def rect(hx, hy): return [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
def rounded(pts, r, k=5):
    o = []
    for c, p, a, b in zip(inset(pts, r), pts, pts[-1:] + pts[:-1], pts[1:] + pts[:1]):
        u, w = (V(p) - V(a)).normalized(), (V(b) - V(p)).normalized(); a0 = math.atan2(-u.x, u.y); a1 = math.atan2(-w.x, w.y); a1 += TAU if a1 < a0 else 0
        o += [(c[0] + r * math.cos(a0 + (a1 - a0) * i / k), c[1] + r * math.sin(a0 + (a1 - a0) * i / k)) for i in range(k + 1)]
    return o
def letters(X, Y, cx, cy, h, w):     # S T O P from rings and bars, height h, stroke w
    hw = .26 * h; gap = .66 * h; d = np.full(X.shape, 9e9); ring = lambda x, y, a, b: np.maximum(dbox(X, Y, x, y, a, b, min(a, b) * .85), -dbox(X, Y, x, y, a - w, b - w, max(min(a, b) * .85 - w, .001)))
    x = cx - 1.5 * gap; b = (h / 2 + w / 2) / 2; c = (h / 2 - w / 2) / 2
    top = np.maximum(ring(x, cy + c, hw, b), np.minimum(X - x, cy + c - Y)); bot = np.maximum(ring(x, cy - c, hw, b), np.minimum(x - X, Y - (cy - c))); d = np.minimum(top, bot)
    x += gap; d = np.minimum(d, np.minimum(dbox(X, Y, x, cy + h / 2 - w / 2, hw, w / 2), dbox(X, Y, x, cy, w / 2, h / 2)))
    x += gap; d = np.minimum(d, ring(x, cy, hw, h / 2))
    x += gap; d = np.minimum(d, dbox(X, Y, x - hw + w / 2, cy, w / 2, h / 2)); d = np.minimum(d, np.maximum(ring(x, cy + c, hw, b), x - hw * .3 - X))
    for s in (1, -1): d = np.minimum(d, dbox(X, Y, x - hw * .35, cy + c + s * (b - w / 2), hw * .65, w / 2))
    return d

def sign_art(kind, n=512):
    if kind == 'give_way': half = .54; X, Y = grid(n, half); px = 2 * half / n; I = np.ones((n, n, 3)) * WHITE; p = tri(.9, False); paint(I, dpoly(X, Y, inset(p, .008), .035), RED, px); paint(I, dpoly(X, Y, inset(p, .092), .012), WHITE, px)
    if kind == 'stop': half = .36; X, Y = grid(n, half); px = 2 * half / n; I = np.ones((n, n, 3)) * WHITE; paint(I, dpoly(X, Y, octagon(.335)), RED, px); paint(I, letters(X, Y, 0, 0, .235, .04), WHITE, px)
    if kind == 'no_entry': half = .31; X, Y = grid(n, half); px = 2 * half / n; I = np.ones((n, n, 3)) * WHITE; paint(I, dcirc(X, Y, 0, 0, .29), RED, px); paint(I, dbox(X, Y, 0, 0, .225, .05, .006), WHITE, px)
    if kind == 'one_way':
        half = .31; X, Y = grid(n, half); px = 2 * half / n; I = np.ones((n, n, 3)) * WHITE; paint(I, dbox(X, Y, 0, 0, .288, .288, .03), BLUE, px); paint(I, dbox(X, Y, 0, -.06, .042, .165), WHITE, px)
        paint(I, dpoly(X, Y, [(-.145, .06), (.145, .06), (0, .235)]), WHITE, px)
    if kind == 'crossing':
        half = .31; X, Y = grid(n, half); px = 2 * half / n; I = np.ones((n, n, 3)) * WHITE; paint(I, dbox(X, Y, 0, 0, .288, .288, .03), BLUE, px); t = [(x, y - .035) for x, y in tri(.5, True)]; paint(I, dpoly(X, Y, t, .012), WHITE, px)
        for i in range(5): x = -.15 + i * .075; paint(I, dpoly(X, Y, [(x - .022, -.163), (x + .014, -.163), (x + .022, -.135), (x - .014, -.135)]), BLACK, px)
        paint(I, figure(X, Y, WALK, 0, -.018, .148), BLACK, px)
    return I, half

# ------------------------------------------------------------------ materials
MAT = {}; UVS = {}
def lin(c): return tuple(((x + .055) / 1.055) ** 2.4 if x > .04045 else x / 12.92 for x in c)
def mat(name, color=(.8, .8, .8), rough=.5, metal=0, img=None, nrm=None, nk=1, emit=None, alpha=None, clip=False, uv=1.0, two=False):
    if name in MAT: return MAT[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']; b.inputs['Base Color'].default_value = (*lin(color), 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    m.use_backface_culling = not two
    if img: t = N.new('ShaderNodeTexImage'); t.image = img; L.new(t.outputs[0], b.inputs['Base Color'])
    if clip: g = N.new('ShaderNodeMath'); g.operation = 'GREATER_THAN'; g.inputs[1].default_value = .45; L.new(t.outputs[1], g.inputs[0]); L.new(g.outputs[0], b.inputs['Alpha'])
    if nrm: t2 = N.new('ShaderNodeTexImage'); t2.image = nrm; q = N.new('ShaderNodeNormalMap'); q.inputs[0].default_value = nk; L.new(t2.outputs[0], q.inputs[1]); L.new(q.outputs[0], b.inputs['Normal'])
    if emit:
        if img: L.new(t.outputs[0], b.inputs['Emission Color'])
        else: b.inputs['Emission Color'].default_value = (*lin(emit[0]), 1)
        b.inputs['Emission Strength'].default_value = emit[1]
    if alpha is not None: b.inputs['Alpha'].default_value = alpha
    MAT[name] = m; UVS[name] = uv; return m
galv = lambda: mat('Galvanised_Steel', (.62, .64, .65), .42, .85)
black = lambda: mat('Signal_Housing', (.07, .07, .075), .55)
iron = lambda: mat('Cast_Iron_Dark', (.13, .145, .14), .45, .5)
green = lambda: mat('Painted_Metal_Green', (.10, .20, .16), .42, .1)
grey = lambda: mat('Painted_Metal_Grey', (.36, .38, .39), .45, .1)
dark = lambda: mat('Dark_Void', (.03, .03, .03), .9)
white = lambda: mat('Reflective_White', WHITE, .35)
steel = lambda: mat('Stainless_Steel', (.75, .75, .74), .28, 1)
glass = lambda: mat('Glass_Clear', (.75, .85, .83), .05, 0, alpha=.22, two=True)
paper = lambda: mat('Blank_Poster', (.86, .85, .81), .7)
lens = lambda c: mat('Signal_' + c, *{'Red': ((.45, .03, .02), .25), 'Amber': ((.45, .24, .02), .25), 'Green': ((.02, .36, .20), .25)}[c], emit=({'Red': (1, .10, .05), 'Amber': (1, .62, .05), 'Green': (.05, 1, .62)}[c], 6))
def concrete():
    if 'Concrete' in MAT: return MAT['Concrete']
    f = noise(512, [64, 128, 256], 1, .8); b = noise(512, [3, 6, 12, 24], 2); g = .56 + .10 * (b - .5) + .10 * (f - .5); return mat('Concrete', rough=.85, img=image('concrete_color', np.stack([g, g * .985, g * .955], -1)), nrm=image('concrete_normal', bump(f, 1.2), True), nk=.6)
def granite():
    if 'Granite' in MAT: return MAT['Granite']
    f = noise(512, [128, 256], 11, .9); b = noise(512, [4, 8, 16], 12); g = .50 + .30 * (f - .5) + .06 * (b - .5); return mat('Granite', rough=.6, img=image('granite_color', np.stack([g, g * .985, g * .97], -1)))
def tiles():
    if 'Wall_Tile' in MAT: return MAT['Wall_Tile']
    n = 512; yy, xx = np.mgrid[0:n, 0:n]; r = yy // 64; j = ((yy % 64) < 3) | (((xx + (r % 2) * 64) % 128) < 3); t = np.random.default_rng(3).random((8, 4))[r % 8, ((xx + (r % 2) * 64) // 128) % 4]; g = np.where(j, .45, .80 + .06 * (t - .5)) * (1 - .12 * noise(n, [3, 6, 12], 4))
    return mat('Wall_Tile', rough=.25, img=image('tile_color', np.stack([g, g * .985, g * .93], -1)), nrm=image('tile_normal', bump(np.where(j, 0., 1.), .8), True))
def wood():
    if 'Bench_Wood' in MAT: return MAT['Bench_Wood']
    f = noise(512, [48, 96, 192], 21, .7, 24); b = noise(512, [4, 9], 22, .6, 6); g = .38 + .22 * (.6 * f + .4 * b - .5); return mat('Bench_Wood', rough=.55, img=image('wood_color', np.stack([.10 + g * 1.12, .07 + g * .80, .05 + g * .54], -1)), nrm=image('wood_normal', bump(f, 1.4), True), nk=.5)
def covers():                         # abstract colour blocks, no words, no titles
    if 'Magazine_Covers' in MAT: return MAT['Magazine_Covers']
    r = np.random.default_rng(8); X, Y = grid(512, 1); I = np.ones((512, 512, 3)) * .12; px = 2 / 512; pal = [(.75, .16, .14), (.12, .30, .52), (.88, .72, .22), (.20, .45, .33), (.85, .84, .80), (.42, .22, .42), (.90, .50, .22), (.25, .25, .28)]
    for i in range(6):
        for k in range(4):
            x, y = -1 + (i + .5) / 3, -1 + (k + .5) / 2; a, b, c = r.permutation(8)[:3]; paint(I, dbox(X, Y, x, y, .148, .225, .004), pal[a], px); paint(I, dbox(X, Y, x, y + .165, .12, .032), pal[b], px); q = r.random()
            paint(I, dcirc(X, Y, x + .03, y - .06, .085) if q < .5 else dbox(X, Y, x, y - .07, .10, .085), pal[c], px)
            for z in range(2): paint(I, dbox(X, Y, x - .03, y - .175 - z * .022, .08, .005), pal[b], px)
    return mat('Magazine_Covers', rough=.4, img=image('covers_color', I))

# ------------------------------------------------------------------ mesh parts
class P:
    """One object. Every solid added is closed, so its winding is checked by signed volume."""
    def __init__(s, name, loc=(0, 0, 0)): s.name, s.loc, s.v, s.f, s.m, s.uv, s.mats, s.nor = name, V(loc), [], [], [], [], [], None
    def add(s, vs, fs, m, uv=None, M=None, solid=True):
        vs = [V(p) for p in vs]; vs = [M @ p for p in vs] if M else vs
        if solid:
            o = vs[0].copy(); rel = [p - o for p in vs]; vol = sum(rel[f[0]].dot(rel[f[i]].cross(rel[f[i + 1]])) for f in fs for i in range(1, len(f) - 1))
            if vol < 0: fs = [tuple(reversed(f)) for f in fs]; uv = [list(reversed(u)) for u in uv] if uv else None
        if m not in s.mats: s.mats.append(m)
        k = len(s.v); s.v += vs; sc = UVS[m.name]
        for i, f in enumerate(fs):
            s.f.append(tuple(k + j for j in f)); s.m.append(s.mats.index(m))
            if uv: s.uv += uv[i]; continue
            q = [vs[j] for j in f]; n = V((0, 0, 0))
            for a, b in zip(q, q[1:] + q[:1]): n += a.cross(b)
            ax = max(range(3), key=lambda t: abs(n[t])); s.uv += [((p.y, p.z) if ax == 0 else (p.x, p.z) if ax == 1 else (p.x, p.y)) for p in q] if sc == 1 else [((p.y * sc, p.z * sc) if ax == 0 else (p.x * sc, p.z * sc) if ax == 1 else (p.x * sc, p.y * sc)) for p in q]
        return s
    def box(s, c, size, m, b=.006, M=None, seg=2):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=size, verts=bm.verts); b = min(b, min(size) * .45)
        if b > 0: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, segments=seg, profile=.5, affect='EDGES')
        bm.verts.index_update(); vs = [v.co + V(c) for v in bm.verts]; fs = [tuple(v.index for v in f.verts) for f in bm.faces]; bm.free(); return s.add(vs, fs, m, M=M)
    def loft(s, rings, m, uv=None, M=None):      # closed rings of equal length, both ends capped
        k = len(rings[0]); vs = [p for r in rings for p in r]; fs = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(len(rings) - 1) for j in range(k)]
        fs += [tuple(range(k))[::-1], tuple(range((len(rings) - 1) * k, len(rings) * k))]; return s.add(vs, fs, m, uv, M)
    def lathe(s, prof, m, k=28, M=None): return s.loft([[(r * math.cos(i * TAU / k), r * math.sin(i * TAU / k), z) for i in range(k)] for r, z in prof], m, M=M)
    def ring(s, ro, ri, z0, z1, m, k=28, M=None, b=0):   # washer
        prof = [(ri, z0), (ro - b, z0), (ro, z0 + b), (ro, z1 - b), (ro - b, z1), (ri, z1)]; n = len(prof); vs = [(r * math.cos(i * TAU / k), r * math.sin(i * TAU / k), z) for i in range(k) for r, z in prof]
        return s.add(vs, [(i * n + j, ((i + 1) % k) * n + j, ((i + 1) % k) * n + (j + 1) % n, i * n + (j + 1) % n) for i in range(k) for j in range(n)], m, M=M)
    def tube(s, path, r, m, k=12, M=None, ref=None, flat=1, phase=0):   # swept section; flat squeezes it, ref sets its first axis
        pts = [V(p) for p in path]; n = len(pts); rs = r if isinstance(r, (list, tuple)) else [r] * n; tan = [((pts[min(i + 1, n - 1)] - pts[i]).normalized() + (pts[i] - pts[max(i - 1, 0)]).normalized()).normalized() for i in range(n)]
        a = V(ref) if ref else tan[0].orthogonal(); rings = []
        for p, t, q in zip(pts, tan, rs): a = (a - t * a.dot(t)).normalized(); b = t.cross(a); rings.append([p + a * math.cos(phase + i * TAU / k) * q + b * math.sin(phase + i * TAU / k) * q * flat for i in range(k)])
        return s.loft(rings, m, M=M)
    def bar(s, path, w, h, m, M=None, ref=(0, 1, 0)): return s.tube(path, w / math.sqrt(2), m, 4, M, ref, h / w, math.pi / 4)     # rectangular section
    def plate(s, pts, x0, x1, m, M=None, b=0):   # outline in (y, z), thickness along x
        q = inset(pts, b) if b else pts; rings = [[(x0, *p) for p in q]] + ([[(x0 + b, *p) for p in pts], [(x1 - b, *p) for p in pts]] if b else []) + [[(x1, *p) for p in q]]; return s.loft(rings, m, M=M)
    def face(s, pts, uv, m, M=None): return s.add(pts, [tuple(range(len(pts)))], m, [uv], M, solid=False)
    def bolts(s, r, z, m, n=4, d=.018, M=None):
        for i in range(n): a = (i + .5) * TAU / n; s.lathe([(d, z), (d, z + .016), (d * .55, z + .018), (d * .5, z + .035)], m, 6, (M or Matrix()) @ T(r * math.cos(a), r * math.sin(a)))
        return s
    def make(s, parent=None, sharp=38):
        me = bpy.data.meshes.new(s.name); me.from_pydata([p - s.loc for p in s.v], [], s.f); me.polygons.foreach_set('material_index', s.m); u = me.uv_layers.new(name='UVMap'); u.data.foreach_set('uv', np.array(s.uv, np.float32).ravel())
        for m in s.mats: me.materials.append(m)
        me.polygons.foreach_set('use_smooth', [True] * len(s.f)); me.update(); o = bpy.data.objects.new(s.name, me); o.location = s.loc; bpy.context.scene.collection.objects.link(o)
        if s.nor is not None: me.normals_split_custom_set_from_vertices(s.nor)
        else: me.set_sharp_from_angle(angle=math.radians(sharp)); w = o.modifiers.new('WN', 'WEIGHTED_NORMAL'); w.keep_sharp = True; w.weight = 60
        if parent: o.parent = parent
        return o
def fillet(pts, r, k=6):
    pts = [V(p) for p in pts]; o = [pts[0]]
    for a, p, b in zip(pts, pts[1:], pts[2:]):
        u, w = (a - p), (b - p); q = min(r, u.length * .48, w.length * .48); A, B = p + u.normalized() * q, p + w.normalized() * q
        o += [A * (1 - t) ** 2 + p * 2 * t * (1 - t) + B * t * t for t in (i / k for i in range(k + 1))]
    return o + [pts[-1]]
def flange(p, r, m, plate=.17, n=4):
    p.box((0, 0, .01), (plate * 2, plate * 2, .02), m, .004); p.lathe([(r * 1.35, .02), (r * 1.3, .03), (r * 1.02, .07)], m, 20); p.bolts(plate * 1.12, .02, steel(), n, .013)

# ------------------------------------------------------------------ signals
def head(body, kids, x0, y, ztop, d, cols, tag='', board=False, fig=None):
    """Lamp housing whose back is at x0; lenses become their own objects with the origin at the lens centre."""
    s, dep, r = d * 1.32, d * .55 + .03, d / 2; bk = black(); xf = x0 + dep; h = s * len(cols)
    if board:
        w, zc = s / 2 + .10, ztop - h / 2; body.plate(rounded([(y + a, zc + b) for a, b in rect(w + .028, h / 2 + .128)], .06), x0 + dep * .45, x0 + dep * .45 + .006, white()); body.plate(rounded([(y + a, zc + b) for a, b in rect(w, h / 2 + .10)], .05), x0 + dep * .45 + .003, x0 + dep * .45 + .012, bk)
    for i, c in enumerate(cols):
        z = ztop - s * (i + .5); body.box((x0 + dep / 2, y, z), (dep, s, s - .003), bk, .018, seg=3); M = T(xf, y, z) @ AX; body.ring(r + .016, r - .002, -.004, .014, bk, 32, M, .003)
        k, L, th = 28, d * 1.0, .0035; vs = []; a0, a1 = math.radians(-28), math.radians(208)       # tunnel visor, open below, cut back at the sides
        for j in range(k + 1):
            a = a0 + (a1 - a0) * j / k; l = L * (.42 + .58 * max(0, math.sin(a)) ** .8)
            for rr, xx in ((r + .012, 0), (r + .012 + th, 0), (r + .010 + th, l), (r + .010, l)): vs.append((xf + .006 + xx, y + rr * math.cos(a), z + rr * math.sin(a)))
        body.add(vs, [(4 * j + q, 4 * j + (q + 1) % 4, 4 * j + 4 + (q + 1) % 4, 4 * j + 4 + q) for j in range(k) for q in range(4)] + [(0, 3, 2, 1), (4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3)], bk)
        e = P('Lens_%s%s' % (c, tag), (xf + .004, y, z)); m = ped_lens(c) if fig else lens(c); q = 5; rings = [[(xf + .004 + .016 * (1 - (t / q) ** 2), y + r * t / q * math.cos(g * TAU / 32), z + r * t / q * math.sin(g * TAU / 32)) for g in range(32)] for t in range(q, 0, -1)]
        vs = [p for R_ in rings for p in R_] + [(xf + .02, y, z)]; fs = [(a * 32 + g, a * 32 + (g + 1) % 32, a * 32 + 32 + (g + 1) % 32, a * 32 + 32 + g) for a in range(q - 1) for g in range(32)] + [((q - 1) * 32 + g, (q - 1) * 32 + (g + 1) % 32, q * 32) for g in range(32)]
        e.add(vs, fs, m, [[((vs[j][1] - y) / d + .5, (vs[j][2] - z) / d + .5) for j in f] for f in fs], solid=False); kids.append(e)
def ped_lens(c):
    if 'Signal_Ped_' + c in MAT: return MAT['Signal_Ped_' + c]
    X, Y = grid(256, 1); I = np.zeros((256, 256, 3)) + .012; paint(I, figure(X, Y, STAND if c == 'Red' else WALK, 0, 0, .88), (1, .10, .06) if c == 'Red' else (.05, 1, .6), 2 / 256)
    return mat('Signal_Ped_' + c, rough=.3, img=image('ped_%s' % c.lower(), I), emit=((1, 1, 1), 5))
def straps(p, r, x1, y, zs, m):
    for z in zs: p.ring(r + .008, r - .002, z - .02, z + .02, m, 24, b=.002); p.box(((r + x1) / 2, y, z), (x1 - r + .01, .05, .03), m, .004)
def cap(r, z): return [(r, z), (r * 1.12, z + .002), (r * 1.12, z + .02), (r * .8, z + .045), (r * .3, z + .056)]
def signal_pole():
    b, k = P('Signal_Pole'), []; g = grey(); flange(b, .057, g, .15); b.lathe([(.057, .02), (.057, 3.5)], g, 28); b.lathe(cap(.057, 3.5), g, 28); b.box((-.055, 0, .75), (.02, .075, .32), g, .006); b.lathe([(.009, 0), (.009, .008)], steel(), 6, T(-.065, 0, .86) @ R(-90, 'Y'))
    head(b, k, .13, 0, 3.32, .21, ('Red', 'Amber', 'Green')); straps(b, .057, .14, 0, (2.62, 3.18), g); return b, k
def signal_mast():
    b, k = P('Signal_Mast'), []; g = grey(); flange(b, .115, g, .23); b.lathe([(.115, .02), (.108, 1.2), (.085, 6.35)], g, 32); b.lathe(cap(.085, 6.35), g, 32); b.box((-.105, 0, .8), (.03, .11, .4), g, .008); Y = lambda t: (0, -t, 6.05 + .25 * math.sin(min(t / 5.6, 1) * math.pi / 2))
    n = 16; b.tube([Y(5.6 * i / n) for i in range(n + 1)], [.062 - .027 * i / n for i in range(n + 1)], g, 20); b.lathe([(.036, 0), (.040, .001), (.040, .012), (.02, .022)], g, 20, T(*Y(5.6)) @ R(90, 'X'))
    b.tube([(0, 0, 6.05), (0, -.16, 6.055)], .078, g, 24)
    ya = -4.7; za = Y(4.7)[2]; head(b, k, .13, ya, za + .60, .30, ('Red', 'Amber', 'Green'), '_Overhead', True)
    for z in (za,): b.ring(.052, .036, -.05, .05, g, 24, T(0, ya, z) @ R(90, 'X'), .003); b.box((.085, ya, z), (.11, .07, .06), g, .006); b.box((.115, ya, z), (.03, .06, .8), g, .006)
    head(b, k, .165, 0, 3.32, .21, ('Red', 'Amber', 'Green'), '_Near'); straps(b, .103, .175, 0, (2.62, 3.18), g); return b, k
def signal_pedestrian():
    b, k = P('Pedestrian_Signal'), []; g = grey(); flange(b, .045, g, .13); b.lathe([(.045, .02), (.045, 2.95)], g, 24); b.lathe(cap(.045, 2.95), g, 24); head(b, k, .115, 0, 2.80, .21, ('Red', 'Green'), fig=True); straps(b, .045, .125, 0, (2.35, 2.68), g)
    y = mat('Push_Button_Yellow', (.85, .62, .08), .45); b.box((.075, 0, 1.08), (.07, .10, .19), y, .012, seg=3); b.ring(.031, .022, 0, .010, black(), 24, T(.11, 0, 1.06) @ AX, .002); b.lathe([(.022, 0), (.022, .008), (.014, .013)], steel(), 24, T(.11, 0, 1.06) @ AX); return b, k

# ------------------------------------------------------------------ signs
def sign(kind, title, outline, zc, corner):
    def f():
        b = P(title); g = galv(); lo, hi = min(p[1] for p in outline), max(p[1] for p in outline); top = zc + hi - .03; flange(b, .03, g, .09); b.lathe([(.03, .02), (.03, top)], g, 20); b.lathe(cap(.03, top), black(), 20)
        art, half = sign_art(kind); m = mat('Sign_Face_' + title.replace('Sign_', ''), rough=.38, img=image('sign_' + kind, art)); o = rounded(outline, corner) if corner else outline; pts = [(y, z + zc) for y, z in o]; x0, x1 = .05, .068
        b.plate(pts, x0, x1, g, b=.002); q = inset(pts, .003); b.face([(x1 + .0006, *p) for p in q], [(p[0] / half / 2 + .5, (p[1] - zc) / half / 2 + .5) for p in q], m)
        zs = (zc + lo * .5, zc + hi * .5) if kind != 'give_way' else (zc - .12, zc + .16)
        for z in zs: b.box((.044, 0, z), (.014, min(.34, (hi - lo) * .5) if kind != 'give_way' or z > zc else .14, .035), g, .003); b.ring(.036, .029, z - .015, z + .015, g, 20, b=.002); b.box((-.04, 0, z), (.018, .03, .024), g, .003)
        return b, []
    return f

# ------------------------------------------------------------------ lamp, shelter, small furniture
def lamp_mat(): return mat('Lamp_Emissive', (.9, .85, .75), .3, emit=((1, .86, .66), 12))
def street_lamp():
    b, k = P('Street_Lamp'), []; m = iron(); H = 9.4
    b.lathe([(.27, 0), (.27, .10), (.25, .13), (.21, .16), (.19, .22), (.185, .80), (.20, .84), (.20, .89), (.17, .93), (.135, 1.05), (.12, 1.12), (.125, 1.15), (.125, 1.19), (.105, 1.22), (.10, 1.5), (.068, H - .5), (.082, H - .48), (.082, H - .40), (.066, H - .38), (.062, H - .05), (.08, H - .03), (.08, H + .02), (.05, H + .06), (.045, H + .12), (.02, H + .2), (.004, H + .22)], m, 32)
    b.box((.184, 0, .5), (.02, .14, .42), m, .006); b.bolts(.235, .13, steel(), 6, .012)
    for sd, nm in ((1, 'R'), (-1, 'L')):
        arc = fillet([(0, 0, H - .44), (0, sd * .55, H - .30), (0, sd * 1.25, H - .02), (0, sd * 1.75, H + .03)], .5, 8); b.tube(arc, [.045 - .013 * i / (len(arc) - 1) for i in range(len(arc))], m, 16); b.tube(fillet([(0, 0, H - 1.05), (0, sd * .42, H - .85), (0, sd * .80, H - .22)], .35, 8), .014, m, 10)
        S = [(1.60, .036, .034, 0), (1.70, .05, .045, 0), (1.80, .11, .06, .004), (1.95, .145, .07, .008), (2.20, .15, .068, .008), (2.38, .125, .055, .003), (2.47, .06, .03, -.004)]; rings = []
        for y, hx, hz, dz in S: rings.append([(hx * math.copysign(abs(math.cos(a)) ** .75, math.cos(a)), sd * y, H + .03 + dz + (hz if math.sin(a) > 0 else hz * .45) * math.copysign(abs(math.sin(a)) ** .75, math.sin(a))) for a in (i * TAU / 24 for i in range(24))])
        b.loft(rings, m); z = H + .03 + .008 - .0315; e = P('Lamp_Panel_' + nm, (0, sd * 2.09, z)); e.loft([[(x, sd * 2.09 + y, z + dz) for x, y in rounded(rect(.10, .18), .03)] for dz in (-.008, .006)], lamp_mat()); k.append(e)
    return b, k
def bus_shelter():
    b, k = P('Bus_Shelter'), []; m = grey(); W, D_, H = 4.2, 1.5, 2.45; hx, hy = D_ / 2, W / 2
    for y in (-hy + .05, 0, hy - .05): b.box((-hx + .05, y, H / 2 - .05), (.08, .08, H - .1), m, .01); b.box((-hx + .05, y, .008), (.17, .17, .016), m, .004)
    for y in (-hy + .05, hy - .05): b.box((hx - .30, y, H / 2 - .05), (.08, .08, H - .1), m, .01); b.box((hx - .30, y, .008), (.17, .17, .016), m, .004); b.box((-.12, y, H - .10), (D_ - .3, .06, .08), m, .008)
    b.box((-hx + .05, 0, H - .10), (.07, W - .1, .08), m, .008); b.box((hx - .30, 0, H - .10), (.07, W - .1, .08), m, .008)
    prof = lambda x: H + .03 + .07 * (1 - (x / (hx + .15)) ** 2); xs = [-(hx + .10) + (D_ + .32) * i / 12 for i in range(13)]; o = [(x, prof(x)) for x in xs] + [(x, prof(x) - .06) for x in reversed(xs)]; b.loft([[(x, y, z) for x, z in o] for y in (-hy - .12, hy + .12)], m); b.box((hx + .21, 0, prof(hx + .21) - .035), (.045, W + .26, .10), m, .012)
    gl = P('Shelter_Glass'); st = steel()
    for y in (-1.03, 1.03):
        gl.box((-hx + .05, y, 1.22), (.010, 1.90, 1.90), glass(), .002, seg=1)
        for z in (.45, 2.0):
            for q in (-.96, .96): b.box((-hx + .05, y + q, z), (.03, .07, .06), st, .005)
    gl.box((-.17, -hy + .05, 1.22), (.92, .010, 1.90), glass(), .002, seg=1); k.append(gl)
    for z in (.45, 2.0):
        for x in (-.64, .39): b.box((x, -hy + .05, z), (.07, .03, .06), st, .005)
    b.box((-.125, hy - .05, 1.22), (1.08, .13, 1.98), m, .015)
    for s_ in (1, -1): b.box((-.125, hy - .05 + s_ * .063, 1.24), (.94, .012, 1.76), paper(), .003)
    b.box((-hx + .13, 0, 1.45), (.04, .46, .66), m, .01); b.box((-hx + .152, 0, 1.45), (.006, .40, .60), paper(), .001)
    for y in (-1.45, -.35, .6): b.bar(fillet([(-hx + .08, y, .40), (-.18, y, .40)], .05), .05, .03, m); b.bar([(-.38, y, .0), (-.38, y, .39)], .05, .05, m, ref=(1, 0, 0))
    for i in range(4): b.box((-.50 + i * .098, -.42, .435), (.086, 2.3, .032), wood(), .006, M=None)
    return b, k
def bench():
    b = P('Bench'); m = iron(); seat = [(.26, .445), (.165, .452), (.07, .448), (-.025, .438), (-.12, .425)]
    for y in (-.72, 0, .72):
        b.bar(fillet([(.30, y, .015), (.255, y, .06), (.235, y, .24), (.285, y, .385), (.27, y, .418), (-.13, y, .397), (-.215, y, .50), (-.315, y, .86)], .07, 6), .045, .028, m); b.bar(fillet([(-.30, y, .015), (-.235, y, .06), (-.165, y, .22), (-.115, y, .40)], .10, 6), .045, .028, m); b.bar(fillet([(.235, y, .235), (.03, y, .29), (-.165, y, .22)], .12, 6), .03, .016, m)
        for x in (.31, -.31): b.box((x, y, .008), (.10, .07, .016), m, .004)
        if y: b.bar(fillet([(.265, y, .42), (.285, y, .60), (.20, y, .655), (-.10, y, .635), (-.235, y, .60)], .06, 6), .045, .018, m)
    for x, z in seat: b.box((x, 0, z), (.082, 1.8, .034), wood(), .008)
    tilt = math.degrees(math.atan2(.10, .36))
    for z in (.575, .675, .775, .86): b.box((0, 0, 0), (.030, 1.8, .078), wood(), .008, M=T(-.215 - (z - .5) * .2778 + .030, 0, z) @ R(-tilt, 'Y'))
    return b, []
def bin_():
    b = P('Litter_Bin'); m = green(); b.lathe([(.17, 0), (.17, .03), (.12, .05), (.12, .07), (.205, .09), (.215, .11), (.215, .15), (.205, .16), (.205, .68), (.22, .69), (.225, .71), (.22, .735), (.205, .74)], m, 40); b.lathe([(.185, .735), (.185, .7455)], dark(), 40)
    for i in range(24): a = i * TAU / 24; b.box((.209, 0, .42), (.012, .028, .50), m, .004, R(math.degrees(a), 'Z'), 1)
    for i in range(3): b.lathe([(.011, .70), (.011, .97)], steel(), 12, R(60 + i * 120, 'Z') @ T(.195, 0, 0))
    b.lathe([(.225, .955), (.235, .965), (.235, .985), (.20, 1.02), (.12, 1.055), (.03, 1.068)], m, 40); return b, []
def bollard():
    b = P('Bollard'); m = iron(); b.lathe([(.105, 0), (.105, .03), (.09, .05), (.075, .07), (.068, .12), (.058, .18), (.052, .70), (.060, .715), (.060, .735), (.052, .75), (.052, .84), (.066, .855), (.066, .875), (.05, .89), (.062, .92), (.066, .95), (.058, .982), (.036, 1.003), (.01, 1.01)], m, 32); b.ring(.0535, .045, .76, .83, white(), 32, b=.001); return b, []
def railing():
    b = P('Pavement_Railing'); m = green(); hy = 1.0
    for y in (-hy + .025, hy - .025): b.box((0, y, .53), (.05, .05, 1.06), m, .006); b.lathe([(.034, 1.055), (.036, 1.065), (.030, 1.085), (.012, 1.10)], m, 16, T(0, y)); b.box((0, y, .006), (.12, .05, .012), m, .003)
    b.box((0, 0, 1.0), (.045, 1.94, .035), m, .008); b.box((0, 0, .16), (.035, 1.94, .03), m, .006); b.box((0, 0, .84), (.03, 1.94, .02), m, .005)
    for i in range(15): b.lathe([(.008, .16), (.008, 1.0)], m, 10, T(0, -.875 + i * .125))
    for i in range(16): b.ring(.036, .027, -.006, .006, m, 20, T(0, -.9375 + i * .125, .913) @ AX, .002)
    return b, []
def utility_cabinet():
    b = P('Utility_Cabinet'); m = mat('Cabinet_Paint', (.50, .53, .50), .5, .05); b.box((0, 0, .06), (.44, 1.24, .12), concrete(), .012); b.box((0, 0, .68), (.38, 1.18, 1.14), m, .012); o = [(-.225, 1.25), (.225, 1.25), (.225, 1.275), (0, 1.32), (-.225, 1.285)]; b.loft([[(x, y, z) for x, z in o] for y in (-.63, .63)], m)
    for s_ in (1, -1):
        b.box((.193, s_ * .288, .68), (.016, .562, 1.06), m, .005)
        for i in range(6):
            for z in (.30, 1.03): b.box((.204, s_ * .288, z + i * .024), (.012, .36, .010), m, .003, seg=1); b.box((.2015, s_ * .288, z + .012 + i * .024), (.002, .35, .012), dark(), 0)
        for z in (.30, .68, 1.06): b.lathe([(.011, z - .05), (.011, z + .05)], steel(), 12, T(.196, s_ * .572))
    b.box((.207, .045, .70), (.012, .032, .16), dark(), .004); b.lathe([(.009, 0), (.009, .05)], steel(), 12, T(.220, .045, .66)); b.box((.203, -.36, .80), (.003, .12, .08), paper(), .001); return b, []
def advertising_column():
    b = P('Advertising_Column'); m = green(); b.lathe([(.70, 0), (.70, .10), (.66, .14), (.64, .18), (.64, .42), (.665, .45), (.665, .49), (.60, .53), (.59, .55), (.59, 2.72), (.62, 2.74), (.66, 2.79), (.68, 2.80), (.68, 2.98), (.74, 3.02), (.76, 3.06), (.76, 3.10), (.70, 3.14), (.62, 3.28), (.46, 3.42), (.26, 3.51), (.10, 3.55), (.09, 3.60), (.05, 3.66), (.012, 3.69)], m, 64)
    p = paper(); n = 5
    for i in range(n):       # blank curved sheets
        a0, a1 = TAU * i / n + .035, TAU * (i + 1) / n - .035; k = 14; vs = []
        for j in range(k + 1): a = a0 + (a1 - a0) * j / k; vs += [(r * math.cos(a), r * math.sin(a), z) for r, z in ((.588, .62), (.595, .62), (.595, 2.65), (.588, 2.65))]
        b.add(vs, [(4 * j + q, 4 * j + (q + 1) % 4, 4 * j + 4 + (q + 1) % 4, 4 * j + 4 + q) for j in range(k) for q in range(4)] + [(0, 3, 2, 1), (4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3)], p); b.box((.596, 0, 1.635), (.02, .035, 2.14), m, .004, R(math.degrees(TAU * i / n), 'Z'))
    return b, []
def newspaper_kiosk():
    b, k = P('Newspaper_Kiosk'), []; m = green(); cr = mat('Kiosk_Cream', (.80, .76, .66), .55); hx, hy = .95, 1.25; z0, z1 = .12, 2.42; w = .05; b.box((0, 0, .06), (2 * hx + .06, 2 * hy + .06, .12), concrete(), .012)
    b.box((-hx + w / 2, 0, (z0 + z1) / 2), (w, 2 * hy, z1 - z0), m, .006); H = z1 - z0; zc = (z0 + z1) / 2
    for s_ in (1, -1):        # side walls: solid below, glazed case above
        y = s_ * (hy - w / 2); b.box((0, y, z0 + .40), (2 * hx - .02, w, .80), m, .006); b.box((0, y, 2.27), (2 * hx - .02, w, .30), m, .006)
        for x in (-hx + .10, 0, hx - .10): b.box((x, y, 1.52), (.09, w, 1.22), m, .006)
        b.box((0, y - s_ * .10, 1.52), (2 * hx - .2, .02, 1.22), cr, 0); q = P('Kiosk_Glass_%s' % ('R' if s_ > 0 else 'L')); q.box((0, y, 1.52), (2 * hx - .2, .008, 1.20), glass(), 0); k.append(q)
        for x in (-.44, .44):
            for z in (1.22, 1.78): u = [(0, 0), (1, 0), (1, .5), (0, .5)]; b.face([(x - s_ * -.34 * (1), y - s_ * .086, z - .22), (x - s_ * .34, y - s_ * .086, z - .22), (x - s_ * .34, y - s_ * .086, z + .22), (x + s_ * .34, y - s_ * .086, z + .22)], [(a, c + (.5 if z > 1.5 else 0)) for a, c in u], covers())
    b.box((hx - w / 2, 0, z0 + .42), (w, 2 * hy - .02, .84), m, .006); b.box((hx - w / 2, 0, 2.24), (w, 2 * hy - .02, .36), m, .006); b.box((0, 0, z1 - .02), (2 * hx - .04, 2 * hy - .04, .04), cr, 0)
    for y in (-hy + .09, hy - .09): b.box((hx - w / 2, y, 1.51), (w + .02, .18, 1.12), m, .008)
    b.box((hx + .10, 0, .985), (.42, 2 * hy - .10, .045), cr, .01); b.box((0, 0, .135), (2 * hx - .1, 2 * hy - .1, .03), dark(), 0)
    b.box((-hx + .20, 0, 1.55), (.28, 2 * hy - .3, .025), cr, .003); b.box((-hx + .20, 0, 1.10), (.28, 2 * hy - .3, .025), cr, .003)
    for z in (1.33, 1.78): b.face([(-hx + .10, -1.0, z - .20), (-hx + .10, 1.0, z - .20), (-hx + .05, 1.0, z + .20), (-hx + .05, -1.0, z + .20)], [(0, 0), (2.0, 0), (2.0, .5), (0, .5)], covers())
    M = T(hx + .13, 0, .55) @ R(-17, 'Y'); b.box((0, 0, 0), (.03, 2.1, .74), m, .006, M)      # raked rack below the counter
    b.face([M @ V((.0165, y, z)) for y, z in ((-1.0, -.33), (1.0, -.33), (1.0, .33), (-1.0, .33))], [(0, 0), (2, 0), (2, .75), (0, .75)], covers())
    for z in (-.33, 0): b.box((.035, 0, z), (.05, 2.08, .014), steel(), .003, M)
    M = T(hx, 0, 2.10) @ R(-14, 'Y'); b.box((.42, 0, 0), (.84, 2 * hy - .34, .025), m, .006, M)                       # lifted shutter
    for y in (-1.0, 1.0): b.tube([(hx + .01, y, 1.72), M @ V((.62, y, -.01))], .009, steel(), 10)
    r0 = [(-hx - .28, -hy - .28), (hx + .28, -hy - .28), (hx + .28, hy + .28), (-hx - .28, hy + .28)]; b.loft([[(x, y, z1) for x, y in r0], [(x * 1.03, y * 1.025, z1 + .03) for x, y in r0], [(x * 1.03, y * 1.025, z1 + .15) for x, y in r0], [(x * .97, y * .975, z1 + .18) for x, y in r0], [(x * .28, y * .50, z1 + .55) for x, y in r0]], m)
    e = P('Kiosk_Light', (0, 0, z1 - .05)); e.box((0, 0, z1 - .05), (.10, 1.4, .03), mat('Kiosk_Light_Emissive', (.9, .9, .85), .4, emit=((1, .93, .82), 6)), .004); k.append(e); return b, k
def metro_entrance():
    """Pit 2.4 m wide; walk in from +X, 18 risers of 0.16 m go down toward -X into a short lit passage."""
    b, k = P('Metro_Entrance'), []; g, t, c, st = granite(), tiles(), concrete(), steel(); n, rise, tread = 18, .16, .30; hy, X1 = 1.2, 2.85; X0 = X1 - n * tread - .25; zb = -n * rise; w = .25; Lp = 2.6
    for i in range(n): x = X1 - i * tread; z = -(i + 1) * rise; b.box((x - tread / 2 - .01, 0, z - .12), (tread + .02, 2 * hy, .24), g, .006, seg=1); b.box((x - tread - .0 + .035 - .02, 0, z + .001), (.035, 2 * hy - .1, .004), mat('Nosing_Yellow', (.80, .62, .12), .6), 0)
    b.box((X0 - Lp / 2 + .1, 0, zb - .12), (Lp + .5, 2 * hy, .24), g, 0); XE = X0 - Lp
    for s_ in (1, -1):        # side walls: full height beside the stair, stopping below the paving along the passage
        b.box(((X1 + X0 - w) / 2, s_ * (hy + w / 2), (zb - .24) / 2), (X1 - X0 + w, w, -zb + .24), t, 0); b.box(((X0 - w + XE) / 2, s_ * (hy + w / 2), (zb - .24 - .32) / 2), (X0 - w - XE, w, -zb + .24 - .32), t, 0)
    b.box((X0 - w / 2, 0, -.30), (w, 2 * hy, .60), t, 0); b.box(((X0 + XE) / 2 - w / 2, 0, -.44), (X0 - XE - w, 2 * hy, .24), c, 0); b.box((XE + .02, 0, zb / 2 - .15), (.04, 2 * hy, -zb - .30), t, 0); b.box((X1 + .10, 0, -.30), (.20, 2 * hy, .60), g, 0)
    b.box((X1 + .10, 0, .005), (.20, 2 * hy, .010), g, .003)
    for i in range(3):         # warning studs strip at the top step
        for j in range(20): b.lathe([(.017, .009), (.012, .015)], mat('Nosing_Yellow'), 10, T(X1 + .05 + i * .05, -1.14 + j * .12))
    zc = .16; xm = (X1 + .20 + X0 - w) / 2; xl = X1 + .20 - X0 + w
    for s_ in (1, -1): b.box((xm, s_ * (hy + w / 2), zc / 2), (xl, w + .04, zc), g, .012)
    b.box((X0 - w / 2, 0, zc / 2), (w + .04, 2 * hy - .04, zc), g, .012)
    m = green(); yr = hy + w / 2; xr0, xr1 = X0 - w / 2, X1 + .08; b.tube(fillet([(xr1, yr, 1.1), (xr0, yr, 1.1), (xr0, -yr, 1.1), (xr1, -yr, 1.1)], .12, 6), .026, m, 14); L = xr1 - xr0; posts = [(xr0 + L * i / 4, s_ * yr) for i in range(5) for s_ in (1, -1)] + [(xr0, 0)]
    for x, y in posts: b.lathe([(.05, zc), (.05, zc + .015), (.024, zc + .025), (.024, 1.1)], m, 16, T(x, y))
    for s_ in (1, -1): b.tube([(xr1, s_ * yr, .27), (xr0, s_ * yr, .27)], .015, m, 10)
    b.tube([(xr0, yr, .27), (xr0, -yr, .27)], .015, m, 10)
    N = int(L / .12)
    for i in range(1, N):
        for s_ in (1, -1): b.tube([(xr0 + L * i / N, s_ * yr, .27), (xr0 + L * i / N, s_ * yr, 1.1)], .008, m, 8)
    for i in range(1, 22): b.tube([(xr0, -yr + 2 * yr * i / 22, .27), (xr0, -yr + 2 * yr * i / 22, 1.1)], .008, m, 8)
    sl = rise / tread
    for s_ in (1, -1):        # wall handrails follow the flight
        y = s_ * (hy - .09); f = lambda x: .90 - (X1 - x) * sl; b.tube(fillet([(X1 + .10, y, .90), (X1, y, .90), (X1 - n * tread, y, .90 + zb), (X0 - .3, y, .90 + zb)], .15, 6), .021, st, 14)
        for i in range(5): x = X1 - .75 - i * 1.05; b.tube(fillet([(x, s_ * hy, f(x) - .09), (x, y, f(x) - .09), (x, y, f(x) - .01)], .04, 4), .008, st, 8)
        b.tube(fillet([(X1 + .08, y, .90), (X1 + .08, y, .01)], .05), .021, st, 14)
    e = P('Metro_Light', (X0 - 1.2, 0, -.59)); e.box((X0 - 1.2, 0, -.59), (1.6, .16, .06), mat('Metro_Light_Emissive', (.92, .94, .95), .4, emit=((.95, .97, 1), 10)), .008); k.append(e)
    b.props = {'ground_cutout': [XE - .05, -(hy + w), X1 + .20, hy + w], 'cutout_open': [X0 - w, -(hy + w), X1 + .20, hy + w], 'depth': -zb}; return b, k
def trolley_pole():
    b, k = P('Trolleybus_Pole'), []; m = grey(); g = galv(); por = mat('Insulator', (.30, .12, .07), .25); H = 8.2; b.lathe([(.22, 0), (.22, .30), (.20, .34), (.135, .36), (.135, .42), (.13, 1.6), (.095, H)], m, 32); b.lathe(cap(.095, H), m, 32); za = 6.35; L = 5.0
    b.tube([(0, 0, za), (0, -L, za + .10)], .030, g, 16); b.ring(.135, .10, za - .07, za + .07, g, 28, b=.004); b.box((0, -.15, za), (.05, .10, .10), g, .008); b.ring(.115, .09, H - .42, H - .30, g, 28, b=.004)
    b.tube([(0, -.10, H - .36), (0, -L + .75, za + .115)], .009, g, 8); b.tube([(0, -.10, H - .40), (0, -2.0, za + .065)], .009, g, 8)
    for y0, z0, y1, z1 in ((-.10, H - .36, -L + .75, za + .115),): u = V((0, y1 - y0, z1 - z0)).normalized(); c = V((0, y0, z0)) + u * .55; b.tube([c + u * (i * .02 - .10) for i in range(11)], [.018 if i % 2 else .034 for i in range(11)], por, 14)
    zw = 5.72; W = P('Trolley_Wires', (0, -3.95, zw))
    for y in (-3.65, -4.25):  # two contact wires 0.6 m apart, each on an insulated hanger
        zt = za + .10 * -y / L; b.ring(.038, .029, -.025, .025, g, 18, T(0, y, zt) @ R(90, 'X'), .002); b.lathe([(.010, zw + .10), (.010, zt - .03)], g, 10, T(0, y)); b.lathe([(.012, zw + .20), (.036, zw + .215), (.036, zw + .235), (.02, zw + .25), (.036, zw + .265), (.036, zw + .285), (.02, zw + .30), (.036, zw + .315), (.03, zw + .335), (.012, zw + .345)], por, 18, T(0, y))
        b.tube([(-.14, y, zw + .035), (-.05, y, zw + .09), (.05, y, zw + .09), (.14, y, zw + .035)], .008, g, 8); b.box((0, y, zw + .024), (.34, .014, .030), g, .003); W.tube([(-3 + i, y, zw) for i in range(7)], .0072, mat('Copper_Wire', (.42, .27, .18), .4, 1), 8)
    k.append(W); b.props = {'wire_height': zw, 'wire_offsets_y': [-3.65, -4.25], 'wire_span_x': [-3.0, 3.0]}; return b, k

# ------------------------------------------------------------------ trees: branches grow toward free space, thickness follows what they carry
def bark(kind):
    nm = 'Bark_' + kind
    if nm in MAT: return MAT[nm]
    if kind == 'Ridged':
        a = noise(512, [14, 28, 56], 31, .6, 5); f = noise(512, [64, 128], 32); rd = np.abs(a - .5) * 2; h = np.clip(rd * 1.5, 0, 1) * .8 + .2 * f; g = .20 + .26 * h; col = np.stack([g * 1.06, g * .97, g * .85], -1)
    else:                     # flaking bark in pale patches
        a = noise(512, [5, 10, 20], 41, .6, 1.4); f = noise(512, [64, 128], 42); st = np.digitize(a, [.38, .5, .62]); pal = np.array([(.36, .34, .28), (.47, .45, .37), (.55, .53, .43), (.63, .61, .50)]); col = pal[st] * (.92 + .16 * f[..., None]); h = st / 3 + .15 * f
    return mat(nm, rough=.9, img=image(nm.lower() + '_color', col), nrm=image(nm.lower() + '_normal', bump(h, 3.0), True))
def leaf_card(kind):
    nm = 'Leaves_' + kind
    if nm in MAT: return MAT[nm]
    n = 512; X, Y = grid(n, 1); r = random.Random(5 if kind == 'Linden' else 6); base = np.array((.33, .45, .17) if kind == 'Linden' else (.39, .50, .21)); I = np.ones((n, n, 4)); I[..., :3] = base * .85; I[..., 3] = 0; px = 2 / n
    def put(d, col): a = np.clip(.5 - d / px, 0, 1); I[..., :3] = np.where(a[..., None] > .02, I[..., :3] * (1 - a[..., None]) + col * a[..., None], I[..., :3]); I[..., 3] = np.maximum(I[..., 3], a)
    stem = [(0, -1), (.03, -.5), (-.02, 0), (.03, .45), (0, .7)]; tw = np.array((.24, .20, .11)); put(dline(X, Y, stem, .010), tw); spots = [(-.62 + 1.28 * i / 10, (1 if i % 2 else -1)) for i in range(11)] + [(.68, 0)]; r.shuffle(spots)
    for y, sd in spots:
        x0 = .02 * math.sin(y * 5); ang = math.pi / 2 - sd * r.uniform(.75, 1.25) if sd else math.pi / 2; pl = .10; bx, by = x0 + math.cos(ang) * pl, y + math.sin(ang) * pl; S = r.uniform(.42, .54) * (1 if kind == 'Linden' else 1.08); put(dline(X, Y, [(x0, y), (bx, by)], .007), tw)
        u = ((X - bx) * math.cos(ang) + (Y - by) * math.sin(ang)) / S; v = (-(X - bx) * math.sin(ang) + (Y - by) * math.cos(ang)) / S; tone = base * r.uniform(.8, 1.22) * np.array((r.uniform(.92, 1.1), 1, r.uniform(.85, 1.1)))
        if kind == 'Linden':  # heart-shaped, finely toothed, pointed
            t = np.clip(u + .05, 0, 1.05) / 1.05; wd = .43 * np.sin(np.pi * t ** .62) ** .85 * (1 - .25 * t) + .008 * np.sin(t * 70); d = np.where((u > -.05) & (u < 1), np.abs(v) - wd, 1) * S; vein = np.abs(((u - np.abs(v) * .8) * 6.5) % 1 - .5)
        else:                 # five pointed lobes
            rr = np.hypot(u - .28, v); th = np.arctan2(v, u - .28); c = np.cos(th * 5) ; lob = .33 + .19 * np.sign(c) * np.abs(c) ** 1.3; lob = lob * (1 + .25 * np.cos(th)) + .012 * np.cos(th * 25); d = (rr - lob) * S; vein = np.abs(((rr * 7 - np.abs(np.sin(th * 2.5)) * 1.5) % 1) - .5)
        shade = (1 - .10 * (np.abs(v) > 0) * np.where(v > 0, 1, .2) - .12 * (vein < .06) + .10 * np.clip(u, 0, 1))[..., None] * tone; mid = np.abs(v) < .012; shade = np.where(mid[..., None], tone * 1.3, shade); put(d, shade)
    return mat(nm, rough=.62, img=image(nm.lower(), I), clip=True, two=True)
def grow(seed, crown, trunk_h, lead, n_att, step, infl, kill, up):
    r = np.random.default_rng(seed); A = []
    while len(A) < n_att:
        p = r.uniform(-1, 1, 3); l = np.linalg.norm(p)
        if l > 1 or r.random() > .25 + .75 * l * l: continue
        q = crown(p, r)
        if q is not None: A.append(q)
    A = np.array(A); pos = [np.zeros(3)]; par = [-1]; dr = np.array([.0, .0, 1.])
    while pos[-1][2] < lead: dr = dr + r.normal(0, .014, 3) * (1, 1, 0) - np.array([pos[-1][0], pos[-1][1], 0]) * .06; dr[2] = 1; q = pos[-1] + dr / np.linalg.norm(dr) * step; par.append(len(pos) - 1); pos.append(q)
    first = next(i for i, p in enumerate(pos) if p[2] > trunk_h); N = np.array(pos); live = np.ones(len(A), bool); dist = np.full(len(A), 9e9); near_ = np.zeros(len(A), int)
    def upd(k0):
        for k in range(max(k0, first), len(pos)): d = np.linalg.norm(A - pos[k], axis=1); c = d < dist; dist[c] = d[c]; near_[c] = k
    upd(0); used = {}
    for _ in range(140):
        live &= dist > kill; idx = np.where(live & (dist < infl))[0]
        if len(idx) == 0: break
        k0 = len(pos); acc = {}
        for i in idx: v = A[i] - pos[near_[i]]; acc.setdefault(near_[i], np.zeros(3)); acc[near_[i]] = acc[near_[i]] + v / np.linalg.norm(v)
        for j, v in acc.items():
            if used.get(j, 0) > 2: continue
            v = v / np.linalg.norm(v); o = pos[j] - pos[par[j]] if par[j] >= 0 else np.array([0, 0, 1.]); o = o / np.linalg.norm(o); v = v + o * .55 + np.array([0, 0, up]) + r.normal(0, .16, 3); used[j] = used.get(j, 0) + 1; par.append(j); pos.append(pos[j] + v / np.linalg.norm(v) * step)
        if len(pos) == k0: break
        upd(k0)
    return np.array(pos), par
def tree(name, seed, kind, crown, trunk_h, lead, r_trunk, leaf, sizes, up, cards, summer=True):
    def f():
        step = .16; pos, par = grow(seed, crown, trunk_h, lead, 1500, step, 1.5, .34, up); n = len(pos); kids = [[] for _ in range(n)]
        for i, p in enumerate(par):
            if p >= 0: kids[p].append(i)
        for _ in range(2):
            q = pos.copy()
            for i in range(1, n):
                if kids[i]: q[i] = pos[i] * .5 + pos[par[i]] * .25 + pos[max(kids[i], key=lambda c: len(kids[c]))] * .25
            pos = q
        e = 2.35; w = np.zeros(n)
        for i in range(n - 1, -1, -1):
            w[i] += .22                                        # wood also thickens a little with length, not only at forks
            if not kids[i]: w[i] += 1
            if par[i] >= 0: w[par[i]] += w[i]
        rad = r_trunk * (w / w[0]) ** (1 / e); rad = np.maximum(rad, .0045); z = pos[:, 2]; rad *= 1 + .55 * np.exp(-z / .16) * (rad > r_trunk * .6); pos[0][2] = -.05
        R_ = random.Random(seed + 1); b = P(name); bk = bark(kind)
        def limb(pts, rs):
            k = 14 if rs[0] > .06 else 9 if rs[0] > .025 else 6 if rs[0] > .010 else 4 if rs[0] > .006 else 3; pts = [V(p) for p in pts]; m = len(pts); t = [(pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(m)]; a = t[0].orthogonal().normalized(); rings = []; L = 0; vv = []
            nu = max(1, round(TAU * rs[0] / .5))
            for i in range(m):
                a = (a - t[i] * a.dot(t[i])).normalized(); c = t[i].cross(a); L += (pts[i] - pts[i - 1]).length if i else 0; vv.append(L / .5 if rs[0] > .03 else L); big = rs[0] > .1
                rings.append([pts[i] + (a * math.cos(j * TAU / k) + c * math.sin(j * TAU / k)) * rs[i] * (1 + (.07 * math.sin(j * TAU / k * 3 + pts[i].z * 1.1) + .16 * math.exp(-max(pts[i].z, 0) / .14) * math.cos(j * TAU / k * 5) if big else 0)) for j in range(k)])
            uv = [[(j / k * nu, vv[i]), ((j + 1) / k * nu, vv[i]), ((j + 1) / k * nu, vv[i + 1]), (j / k * nu, vv[i + 1])] for i in range(m - 1) for j in range(k)] + [[(.5, .5)] * k] * 2; b.loft(rings, bk, uv)
        twigs = []; starts = [(0, None)]
        while starts:                                          # follow the thickest child, start a new limb for the rest
            i, frm = starts.pop(); ch = [] if frm is None else [frm]; ch.append(i)
            while kids[ch[-1]]: c = sorted(kids[ch[-1]], key=lambda q: -rad[q]); starts += [(q, ch[-1]) for q in c[1:]]; ch.append(c[0])
            rs = [rad[j] for j in ch]
            if frm is not None: rs[0] = min(rad[frm] * .8, rs[1] * 1.25)
            rs[-1] = min(rs[-1], .0035); limb(pos[ch], rs)
            for j, nx in zip(ch, ch[1:] + ch[-1:]):
                if rad[j] < .020 and pos[j][2] > 1.5:
                    d0 = V(pos[j] - pos[par[j]]).normalized()
                    for _ in range(4 if nx == j else R_.choice((2, 2, 3)) if rad[j] < .012 else R_.choice((1, 1, 2))): twigs.append((V(pos[j]), (d0 * (1.4 if nx == j else .55) + V((R_.gauss(0, .6), R_.gauss(0, .6), R_.gauss(.12, .45)))).normalized()))
        print('BUILT   ', name, len(pos), 'nodes', len(twigs), 'twig sites'); R_.shuffle(twigs); cc = V((0, 0, float(np.mean(pos[z > trunk_h][:, 2])) - .4)); lf = P(name + '_Leaves'); lf.nor = []; ends = []
        for p, d in twigs[:cards if summer else 3600]:
            l = R_.uniform(.16, .38); side = d.orthogonal() * R_.uniform(-.25, .25); a, c = p + d * l * .5 + side * l * .3, p + (d + V((0, 0, .18 if kind == 'Ridged' else .05))).normalized() * l; limb([p, a, c], [.0042, .0032, .0018]); ends.append((a, (c - p).normalized()))
            if not summer and R_.random() < .7: q = (d + V((R_.gauss(0, .7), R_.gauss(0, .7), R_.gauss(.1, .5)))).normalized(); limb([a, a + q * l * .5], [.003, .0015])
        o = b.make(sharp=80)
        if summer:
            m = leaf_card(leaf)
            for p, d in ends + [(p + V((0, 0, .05)), (d + V((R_.gauss(0, .8), R_.gauss(0, .8), .1))).normalized()) for p, d in ends if R_.random() < .55]:
                s = R_.uniform(*sizes); out = (p - cc); out = V((out.x, out.y, out.z * .8 + .5)).normalized(); d = (d * .8 + out * .45 + V((R_.gauss(0, .35), R_.gauss(0, .35), R_.gauss(-.30, .3)))).normalized(); nr = (out * .9 + V((R_.gauss(0, .38), R_.gauss(0, .38), R_.gauss(.45, .3)))); nr = (nr - d * nr.dot(d)).normalized(); sd = d.cross(nr)
                if nr.dot(out) < 0: nr, sd = -nr, -sd
                p0 = p - d * s * .25; vs = [p0 + sd * x * s + d * y * s * 1 - nr * (abs(x) * s * .32 + (y * y) * s * .22) for y in (0, .55, 1.05) for x in (-.5, 0, .5)]; fs = [(0, 1, 4, 3), (1, 2, 5, 4), (3, 4, 7, 6), (4, 5, 8, 7)]; uv = [(x + .5, y / 1.05) for y in (0, .55, 1.05) for x in (-.5, 0, .5)]
                if (vs[1] - vs[0]).cross(vs[3] - vs[0]).dot(nr) < 0: fs = [tuple(reversed(q)) for q in fs]
                lf.add(vs, fs, m, [[uv[j] for j in q] for q in fs], solid=False); lf.nor += [tuple((nr * .35 + out * .75 + V((0, 0, .30))).normalized())] * 9
            lf.make(o)
        return o, None
    return f
def crown_a(p, r): z = p[2]; w = 2.05 * (1 - .28 * max(z, 0)) * (1 + .06 * math.sin(5 * math.atan2(p[1], p[0]))); return np.array([p[0] * w, p[1] * w, 5.15 + z * 2.75])         # upright oval
def crown_b(p, r): return None if p[2] < -.55 else np.array([p[0] * 2.95 * (1 + .10 * math.sin(3 * math.atan2(p[1], p[0]) + 1)), p[1] * 2.75, 5.0 + p[2] * 2.85 + .25 * abs(p[0])])      # wide, open
TA = dict(seed=11, kind='Ridged', crown=crown_a, trunk_h=2.05, lead=5.2, r_trunk=.125, leaf='Linden', sizes=(.30, .44), up=.10, cards=3600); TB = dict(seed=23, kind='Flaking', crown=crown_b, trunk_h=2.35, lead=2.9, r_trunk=.150, leaf='Plane', sizes=(.36, .52), up=.05, cards=3600)

ITEMS = {'signal_pole': signal_pole, 'signal_mast_arm': signal_mast, 'signal_pedestrian': signal_pedestrian,
    'sign_give_way': sign('give_way', 'Sign_Give_Way', tri(.9, False), 2.62, .035), 'sign_stop': sign('stop', 'Sign_Stop', octagon(.35), 2.55, .012), 'sign_one_way': sign('one_way', 'Sign_One_Way', rect(.3, .3), 2.50, .035), 'sign_no_entry': sign('no_entry', 'Sign_No_Entry', circle(.3), 2.50, 0), 'sign_pedestrian_crossing': sign('crossing', 'Sign_Pedestrian_Crossing', rect(.3, .3), 2.50, .035),
    'lamp_double_arm': street_lamp, 'bus_shelter': bus_shelter, 'bench': bench, 'bin': bin_, 'bollard': bollard, 'railing_2m': railing, 'newspaper_kiosk': newspaper_kiosk, 'utility_cabinet': utility_cabinet, 'metro_entrance': metro_entrance, 'advertising_column': advertising_column, 'trolleybus_pole': trolley_pole,
    'tree_linden_summer': tree('Tree_Linden', **TA), 'tree_linden_winter': tree('Tree_Linden_Winter', **TA, summer=False), 'tree_plane_summer': tree('Tree_Plane', **TB), 'tree_plane_winter': tree('Tree_Plane_Winter', **TB, summer=False)}
def clear(): bpy.ops.wm.read_factory_settings(use_empty=True); MAT.clear(); UVS.clear()
def build(names):
    os.makedirs(OUT, exist_ok=True)
    for nm in names or ITEMS:
        t0 = time.time(); clear(); b, kids = ITEMS[nm]()
        if kids is not None:
            o = b.make()
            for e in kids: q = e.make(o)
            for a, v in getattr(b, 'props', {}).items(): o[a] = v
        f = os.path.join(OUT, 'street_%s.glb' % nm); bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', export_yup=True, export_apply=True, export_extras=True, export_animations=False); print('BUILT %-28s %6.2f MB %5.1f s' % (nm, os.path.getsize(f) / 1e6, time.time() - t0), flush=True)
def load(nm): old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, 'street_%s.glb' % nm)); return [o for o in bpy.data.objects if o not in old]
def check():
    """Re-import every file: size, triangles, bounds, parts, materials; faults are listed after '!!'."""
    tot = 0
    for nm in ITEMS:
        clear(); obs = load(nm); lo, hi = V((9e9,) * 3), V((-9e9,) * 3); tris = 0; bad = []; parts = []
        for o in obs:
            if o.type != 'MESH': bad.append('non-mesh ' + o.name); continue
            if max(abs(s - 1) for s in o.scale) > 1e-4 or o.rotation_quaternion.angle > 1e-3 and o.rotation_mode == 'QUATERNION': bad.append('transform on ' + o.name)
            me = o.data; me.calc_loop_triangles(); tris += len(me.loop_triangles); W = o.matrix_world
            for v in me.vertices: q = W @ v.co; lo = V(map(min, lo, q)); hi = V(map(max, hi, q))
            if o.parent: parts.append('%s@(%.2f,%.2f,%.2f)' % (o.name, *W.translation))
            elif o.location.length > 1e-4: bad.append('root not at origin')
            if not me.uv_layers: bad.append('no UV ' + o.name)
            z = sum(t.area < 1e-10 for t in me.loop_triangles); bad += ['%d zero-area tris in %s' % (z, o.name)] if z > 20 else []
            bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); seen = set(); inv = op = 0    # every closed shell must have positive volume
            for f0 in bm.faces:
                if f0.index in seen: continue
                st, sh = [f0], []; seen.add(f0.index); closed = True
                while st:
                    f = st.pop(); sh.append(f)
                    for e in f.edges:
                        if len(e.link_faces) == 1: closed = False
                        for g in e.link_faces:
                            if g.index not in seen: seen.add(g.index); st.append(g)
                if closed: c0 = sh[0].verts[0].co.copy(); inv += sum((f.verts[0].co - c0).dot((f.verts[1].co - c0).cross(f.verts[2].co - c0)) for f in sh) < -1e-9
                else: op += 1
            bm.free(); bad += ['%d inside-out shells in %s' % (inv, o.name)] if inv else []
        ms = sorted({m.name for o in obs if o.type == 'MESH' for m in o.data.materials}); em = [m for m in ms if bpy.data.materials[m].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value > 0 and (bpy.data.materials[m].node_tree.nodes['Principled BSDF'].inputs['Emission Color'].is_linked or max(bpy.data.materials[m].node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value[:3]) > 0)]
        sz = os.path.getsize(os.path.join(OUT, 'street_%s.glb' % nm)) / 1e6; tot += sz; d = hi - lo
        print('CHECK %-26s %5.2f MB %6d tris  size %.2f x %.2f x %.2f  z %.2f..%.2f\n      parts %s\n      mats %s\n      emissive %s%s' % (nm, sz, tris, *d, lo.z, hi.z, ' '.join(parts) or '-', ', '.join(ms), ', '.join(em) or '-', '\n   !! ' + '; '.join(bad) if bad else ''), flush=True)
    print('CHECK total %.1f MB in %d files' % (tot, len(ITEMS)))

# ------------------------------------------------------------------ comparison sheets, rendered from the exported files
SHEETS = {   # name, x, y (depth), turn from facing the camera
    'tall': dict(width=33, look=(0, 8.3), elev=24, hole=None, post=(-15.2, 0), items=[('tree_linden_summer', -11.4, 17, 0), ('tree_linden_winter', -4.6, 17, 0), ('tree_plane_summer', 3.2, 17, 0), ('tree_plane_winter', 11.4, 17, 0), ('signal_mast_arm', -6.3, 0, 22), ('lamp_double_arm', 0.6, 0, 20), ('trolleybus_pole', 9.6, 0, 28), ('signal_pole', 13.2, 0, 25)]),
    'small': dict(width=20.4, look=(-.2, 3.9), elev=24, hole=True, post=(-9.6, 0), items=[('bus_shelter', -7.0, 9.6, 25), ('newspaper_kiosk', -2.0, 9.6, 28), ('advertising_column', 1.3, 9.6, 0), ('metro_entrance', 6.0, 9.6, 215),
        ('signal_pole', -8.6, 0, 25), ('signal_pedestrian', -7.6, 0, 25), ('sign_give_way', -6.5, 0, 12), ('sign_stop', -5.4, 0, 12), ('sign_one_way', -4.4, 0, 12), ('sign_no_entry', -3.45, 0, 12), ('sign_pedestrian_crossing', -2.5, 0, 12), ('bench', -.7, 0, 30), ('bin', .95, 0, 20), ('bollard', 1.75, 0, 0), ('railing_2m', 3.3, 0, 20), ('utility_cabinet', 5.5, 0, 28)])}
def gpu(sc):
    if 'cycles' not in bpy.context.preferences.addons: bpy.ops.preferences.addon_enable(module='cycles')
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'; sc.cycles.samples = 64; sc.cycles.use_denoising = True; sc.cycles.time_limit = 12; sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 24; sc.render.resolution_x, sc.render.resolution_y = 1280, 720; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
def stage(items, hole=None):
    sc = bpy.context.scene; w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.62, .74, .92, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .75
    s = bpy.data.lights.new('Sun', 'SUN'); s.energy = 3.6; s.angle = .03; s.color = (1, .94, .86); so = bpy.data.objects.new('Sun', s); so.rotation_euler = (math.radians(48), 0, math.radians(-38)); sc.collection.objects.link(so)
    holes = []
    for nm, x, y, turn in items:
        obs = load(nm); M = T(x, y) @ R(-90 + turn, 'Z')
        for o in obs:
            if not o.parent: o.matrix_world = M @ o.matrix_world
            if nm == 'metro_entrance' and not o.parent and 'cutout_open' in o: x0, y0, x1, y1 = o['cutout_open']; holes.append([M @ V(p + (0,)) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    for m in bpy.data.materials:   # preview state: signals show red, the other lenses are off
        if m.name.startswith(('Signal_Amber', 'Signal_Green', 'Signal_Ped_Green')): m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = .12
    g = P('Ground'); gm = mat('Preview_Ground', (.55, .55, .54), .9); from mathutils.geometry import delaunay_2d_cdt; pts = [V((-90, -60)), V((90, -60)), V((90, 120)), V((-90, 120))]; fc = [[0, 1, 2, 3]]
    for h in holes: k = len(pts); pts += [V(p[:2]) for p in h]; fc.append(list(range(k, k + 4)))
    v2, _, f2, _, _, of = delaunay_2d_cdt(pts, [], fc, 1, 1e-4); g.add([(p.x, p.y, 0) for p in v2], [tuple(f) for f, o in zip(f2, of) if 1 not in o], gm, solid=False); g.make(); return sc
def ref_post(x, y):
    a, b = mat('Post_Red', (.7, .1, .08), .5), mat('Post_White', (.92, .92, .92), .5); p = P('Reference_1_75m')
    for i in range(7): p.lathe([(.06, i * .25), (.06, i * .25 + .25)], b if i % 2 else a, 24, T(x, y))
    p.make(); label('1.75 m', x, y - .5, .30)
def label(t, x, y, size):
    c = bpy.data.curves.new('L', 'FONT'); c.body = t; c.size = size; c.align_x = 'CENTER'; c.materials.append(mat('Preview_Text', (.06, .06, .06), .9)); o = bpy.data.objects.new('L', c); o.location = (x, y, .01); bpy.context.scene.collection.objects.link(o)
def shoot(sc, path, eye, tgt, ortho=None, lens_=50):
    c = bpy.data.cameras.new('C'); c.clip_end = 400
    if ortho: c.type = 'ORTHO'; c.ortho_scale = ortho
    c.lens = lens_; o = bpy.data.objects.new('C', c); o.location = eye; o.rotation_euler = (V(tgt) - V(eye)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o); sc.camera = o; sc.render.filepath = path; t0 = time.time(); bpy.ops.render.render(write_still=True); print('RENDERED', path, round(time.time() - t0, 1), 's')
def sheet(which):
    S = SHEETS[which]; clear(); sc = stage(S['items']); gpu(sc); ref_post(*S['post']); ts = S['width'] / 62
    front = 0
    for nm, x, y, _ in S['items']:
        t = nm.replace('_', ' '); off = {'metro_entrance': 4.2, 'bus_shelter': 2.1, 'newspaper_kiosk': 2.1, 'advertising_column': 1.4}.get(nm, 1.0 if which == 'small' else 1.5); low = y < 5 and front % 2 and which == 'small'; front += y < 5
        label(t.replace('sign pedestrian crossing', 'crossing sign').replace('sign ', '').replace('double arm', ''), x, y - off - (.9 if low else 0), ts * .8)
    e = math.radians(S['elev']); tx, tz = S['look']; tgt = V((tx, 0, 0)) + V((0, math.sin(e), math.cos(e))) * tz; eye = tgt + V((0, -math.cos(e), math.sin(e))) * 90; os.makedirs(REN, exist_ok=True); shoot(sc, os.path.join(REN, 'street_sheet_%s.png' % which), eye, tgt, S['width'])

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['--build']
    if a[0] == '--build': build(a[1:])
    elif a[0] == '--check': check()
    elif a[0] == '--sheet': sheet(a[1])
