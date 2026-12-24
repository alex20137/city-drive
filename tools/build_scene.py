"""Build Piata Romana as real 3D geometry, render previews, export GLB for Unreal.
Blender -b -P build_scene.py -- <clean.json> <out folder> [--render] [--export]"""
import bpy, json, math, sys, random, os, time
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt, tessellate_polygon
args = sys.argv[sys.argv.index('--') + 1:]; D = json.load(open(args[0])); OUT = args[1]; T0 = time.time()
CX, CY, R = -50.0, 25.0, 230.0; KERB = 0.13; random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
# ---------- tileable textures (made here, so nothing to license) ----------
def noise(n, octs, seed, fall=0.55):
    r = np.random.default_rng(seed); out = np.zeros((n, n)); amp = 1
    for o in octs:
        g = r.random((o, o)); x = np.arange(n) * o / n; i = x.astype(int); f = x - i; f = f * f * (3 - 2 * f); j = (i + 1) % o
        a = g[np.ix_(i, i)]; b = g[np.ix_(i, j)]; c = g[np.ix_(j, i)]; d = g[np.ix_(j, j)]; fx = f[None, :]; fy = f[:, None]
        out += amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy); amp *= fall
    return (out - out.min()) / (out.max() - out.min())
def image(name, rgb, data=False):
    n = rgb.shape[0]; im = bpy.data.images.new(name, n, n, alpha=False); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    px = np.ones((n, n, 4), np.float32); px[..., :3] = np.clip(rgb, 0, 1); im.pixels.foreach_set(px.ravel()); im.filepath_raw = os.path.join(OUT, 'textures', name + '.png'); im.file_format = 'PNG'; im.save(); im.pack(); return im
def normal(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; l = np.sqrt(dx * dx + dy * dy + 1); return np.stack([-dx / l * .5 + .5, -dy / l * .5 + .5, 1 / l * .5 + .5], -1)
os.makedirs(os.path.join(OUT, 'textures'), exist_ok=True); n = 1024; g3 = lambda a: np.repeat(a[..., None], 3, -1)
fine = noise(n, [128, 256, 512], 1, .8); big = noise(n, [3, 6, 12, 24], 2); crack = np.abs(noise(n, [6, 12, 24, 48], 3) - .5); crack = np.clip(1 - crack / .006, 0, 1) * (noise(n, [4, 8], 4) > .52)
asp = .17 + .10 * fine + .07 * (big - .5) - .09 * crack; puddle = np.clip((noise(n, [2, 4, 8, 16], 9) - .56) * 9, 0, 1)
TX = {'asphalt': (image('asphalt_color', g3(asp) * [1, 1, 1.03] * 1.55), image('asphalt_rough', np.stack([np.ones_like(fine), np.clip((.72 + .2 * fine) * .8, .05, 1), np.zeros_like(fine)], -1), True), image('asphalt_normal', normal(fine - crack * 1.2, 2.2), True))}
yy, xx = np.mgrid[0:n, 0:n]; row = yy // 128; joint = ((yy % 128) < 4) | (((xx + (row % 2) * 128) % 256) < 4); tone = np.random.default_rng(5).random((8, 8))[row % 8, ((xx + (row % 2) * 128) // 256) % 8]
pav = .44 + .10 * (tone - .5) + .09 * (fine - .5) + .10 * (big - .5); gum = np.clip((noise(n, [96, 192], 21) - .80) * 14, 0, 1); pav = np.where(joint, .21, pav * (1 - .35 * gum))
TX['paving'] = (image('paving_color', g3(pav) * [1, .98, .95]), image('paving_rough', np.stack([np.ones_like(fine), np.clip(.5 + .25 * fine - .2 * puddle, .1, 1), np.zeros_like(fine)], -1), True), image('paving_normal', normal(np.where(joint, 0, .9 + .1 * fine), 1.6), True))
# kerbstones: 4 m of 1 m stones along u; v runs up the face (.145 m) and over the top (.16 m)
kv, ku = np.mgrid[0:n, 0:n] / n; ks = np.random.default_rng(31).random(4)[(ku * 4).astype(int) % 4]; kd = np.abs((ku * 4 + .5) % 1 - .5) < .006; low = np.clip(1 - kv / .13, 0, 1)
kb = (.42 + .10 * (ks - .5) + .08 * (fine - .5) + .10 * (big - .5)) * (1 - .35 * low); kb = kb * (1 - .45 * np.clip((noise(n, [4, 9, 18], 33) - .62) * 6, 0, 1) * (kv < .5)); kb = np.where(kd, .18, kb)
TX['kerb'] = (image('kerb_color', g3(kb) * [1, .98, .94]), image('kerb_rough', np.stack([np.ones_like(fine), .78 + .15 * fine, np.zeros_like(fine)], -1), True), image('kerb_normal', normal(np.where(kd, 0, .9 + .1 * fine), 1.4), True))
# plain fronts of the streets beyond the square: 4 x 4 windows, 3.2 m each
fv, fu = np.mgrid[0:n, 0:n] / n * 4; ci, ri = fu.astype(int) % 4, fv.astype(int) % 4; a_, b_ = fu % 1, fv % 1; win = (np.abs(a_ - .5) < .25) & (b_ > .28) & (b_ < .80); rim = (np.abs(a_ - .5) < .29) & (b_ > .23) & (b_ < .84) & ~win; bar = win & ((np.abs(a_ - .5) < .012) | (np.abs(b_ - .64) < .010)); cur = np.random.default_rng(41).random((4, 4))[ri, ci]; dirt = np.clip(1 - .10 * (big - .5) - .12 * np.clip((.28 - b_) * 4, 0, 1) * (np.abs(a_ - .5) < .27), 0, 1)
fr = .72 * dirt + .05 * (fine - .5); fr = np.where(rim, fr * 1.12, fr); fr = np.where(win, np.where(cur > .72, .30, .10 + .06 * cur), fr); fr = np.where(bar, .55, fr)
TX['front'] = (image('front_color', g3(fr)), image('front_rough', np.stack([np.ones_like(fine), np.where(win & ~bar, .12, .85), np.zeros_like(fine)], -1), True), image('front_normal', normal(np.where(win, 0, np.where(rim, 1.2, 1)), 2.0), True))
pl = .8 + .1 * (big - .5) + .07 * (fine - .5); TX['plaster'] = (image('plaster_color', g3(pl)), image('plaster_rough', np.stack([np.ones_like(fine), .75 + .2 * fine, np.zeros_like(fine)], -1), True), image('plaster_normal', normal(fine, .8), True))
MAT = {}
def mat(name, color=(1, 1, 1), rough=.6, metal=0, tex=None, tint=None, emit=None, alpha_noise=0):
    if name in MAT: return MAT[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']; b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if tex:
        c, r, nn = TX[tex]; ti = N.new('ShaderNodeTexImage'); ti.image = c
        if tint: mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1; mx.inputs[7].default_value = (*tint, 1); L.new(ti.outputs[0], mx.inputs[6]); L.new(mx.outputs[2], b.inputs['Base Color'])
        else: L.new(ti.outputs[0], b.inputs['Base Color'])
        tr = N.new('ShaderNodeTexImage'); tr.image = r; sp = N.new('ShaderNodeSeparateColor'); L.new(tr.outputs[0], sp.inputs[0]); L.new(sp.outputs[1], b.inputs['Roughness'])
        tn = N.new('ShaderNodeTexImage'); tn.image = nn; nm = N.new('ShaderNodeNormalMap'); nm.inputs[0].default_value = .8; L.new(tn.outputs[0], nm.inputs[1]); L.new(nm.outputs[0], b.inputs['Normal'])
    if tex in ('asphalt', 'paving'): # rain: broad, never-repeating puddles, dark and mirror-smooth
        gc = N.new('ShaderNodeNewGeometry'); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = .16; nz.inputs['Detail'].default_value = 5; L.new(gc.outputs['Position'], nz.inputs['Vector']); rp = N.new('ShaderNodeMapRange'); rp.inputs[1].default_value = .5; rp.inputs[2].default_value = .64; L.new(nz.outputs[0], rp.inputs[0])
        mu = N.new('ShaderNodeMix'); mu.inputs[3].default_value = .04; L.new(rp.outputs[0], mu.inputs[0]); L.new(sp.outputs[1], mu.inputs[2]); L.new(mu.outputs[0], b.inputs['Roughness']); iv = N.new('ShaderNodeMath'); iv.operation = 'SUBTRACT'; iv.inputs[0].default_value = .8; L.new(rp.outputs[0], iv.inputs[1]); iv.use_clamp = True; L.new(iv.outputs[0], nm.inputs[0])
        dk = N.new('ShaderNodeMix'); dk.data_type = 'RGBA'; dk.blend_type = 'MULTIPLY'; dk.inputs[7].default_value = (.45, .45, .47, 1); L.new(rp.outputs[0], dk.inputs[0]); L.new(ti.outputs[0], dk.inputs[6]); L.new(dk.outputs[2], b.inputs['Base Color'])
    if emit: b.inputs['Emission Color'].default_value = (*emit[0], 1); b.inputs['Emission Strength'].default_value = emit[1]
    MAT[name] = m; return m
# ---------- mesh collector ----------
class M:
    def __init__(s): s.v, s.f, s.m, s.uv, s.mats = [], [], [], [], []
    def face(s, pts, mt, uv=None):
        k = len(s.v); s.v += pts; s.f.append(tuple(range(k, k + len(pts))))
        if mt not in s.mats: s.mats.append(mt)
        s.m.append(s.mats.index(mt)); s.uv += uv or [(p[0] / 3, p[1] / 3) for p in pts]
    def box(s, c, ax, ay, hx, hy, z0, z1, mt):
        P = [(c[0] + ax[0] * a * hx + ay[0] * b * hy, c[1] + ax[1] * a * hx + ay[1] * b * hy) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        if ax[0] * ay[1] - ax[1] * ay[0] < 0: P.reverse()
        s.face([(*p, z1) for p in P], mt); s.face([(*p, z0) for p in reversed(P)], mt)
        for i in range(4): a, b = P[i], P[(i + 1) % 4]; s.face([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], mt)
    def cyl(s, x, y, z0, z1, r0, r1, mt, k=10):
        A = [(math.cos(i * math.tau / k), math.sin(i * math.tau / k)) for i in range(k)]
        for i in range(k): a, b = A[i], A[(i + 1) % k]; s.face([(x + a[0] * r0, y + a[1] * r0, z0), (x + b[0] * r0, y + b[1] * r0, z0), (x + b[0] * r1, y + b[1] * r1, z1), (x + a[0] * r1, y + a[1] * r1, z1)], mt)
        s.face([(x + a[0] * r1, y + a[1] * r1, z1) for a in A], mt)
    def make(s, name):
        if not s.f: return
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.polygons.foreach_set('material_index', s.m); u = me.uv_layers.new(name='UVMap'); u.data.foreach_set('uv', np.array(s.uv, np.float32).ravel())
        for x in s.mats: me.materials.append(x)
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
near = lambda x, y, r=R: math.hypot(x - CX, y - CY) < r
# ---------- beyond the extract the wide streets run straight on, so that no road ends in the open ----------
FAR, ends = 1250.0, []
for r in list(D['roads']):
    if r['w'] < 9: continue
    for e_, n_ in ((r['p'][0], r['p'][1]), (r['p'][-1], r['p'][-2])):
        d0 = math.hypot(e_[0] - CX, e_[1] - CY)
        joined = any(o_ is not r and math.hypot(q[0] - e_[0], q[1] - e_[1]) < .6 for o_ in D["roads"] for q in o_["p"])
        if d0 < (330 if joined else 270): continue
        dx, dy = e_[0] - n_[0], e_[1] - n_[1]; l = math.hypot(dx, dy) or 1; dx, dy = dx / l, dy / l
        if (dx * (e_[0] - CX) + dy * (e_[1] - CY)) / d0 < .7: continue  # runs along the edge, not outwards
        t = FAR - d0; q = (e_[0] + dx * t, e_[1] + dy * t); D['roads'].append({'id': 0, 'name': '', 'w': r['w'], 'surf': r['surf'], 'p': [list(e_), list(q)]}); ends.append((e_, (dx, dy), t, r['w']))
print('streets carried on', len(ends))
# ---------- ground: exact union of every carriageway, raised kerbs everywhere else ----------
V, F = [], []
def poly(p): k = len(V); V.extend(Vector(q) for q in p); F.append(list(range(k, k + len(p))))
B = FAR + 60; poly([(CX - B, CY - B), (CX + B, CY - B), (CX + B, CY + B), (CX - B, CY + B)])
for r in D['roads']:
    w = r['w'] / 2
    for a, b in zip(r['p'], r['p'][1:]):
        if not (near(*a, B) and near(*b, B)): continue
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        if l < .02: continue
        nx, ny = -(b[1] - a[1]) / l * w, (b[0] - a[0]) / l * w; poly([(a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)])
    for q in r['p']:
        if near(*q, B - 12): poly([(q[0] + w * math.cos(i * math.tau / 20), q[1] + w * math.sin(i * math.tau / 20)) for i in range(20)])
for f in D['fills']:
    c, s_, w = math.cos(f['h']), math.sin(f['h']), f['w'] / 2 + .2; poly([(f['x'] + c * a - s_ * b, f['y'] + s_ * a + c * b) for a, b in ((-.6, -w), (.6, -w), (.6, w), (-.6, w))])
NR = len(F); fj = os.path.join(os.path.dirname(os.path.abspath(args[0])), 'furniture.json'); HOLES = json.load(open(fj)).get('ground_cutouts', []) if os.path.exists(fj) else []
for h_ in HOLES: poly(h_) # openings in the pavement for the metro stairs
v2, _, f2, _, _, of = delaunay_2d_cdt(V, [], F, 1, 1e-3); C2 = np.array([[sum(v2[i][k] for i in t) / len(t) for k in (0, 1)] for t in f2]); road = np.zeros(len(f2), bool)
for q in F[1:NR]: # is the triangle's centre inside any carriageway piece? (all pieces are convex)
    p_ = np.array([V[i][:2] for i in q]); d_ = np.roll(p_, -1, 0) - p_; s_ = d_[:, 0] * (C2[:, None, 1] - p_[:, 1]) - d_[:, 1] * (C2[:, None, 0] - p_[:, 0]); road |= (s_ >= -1e-6).all(1) | (s_ <= 1e-6).all(1)
gone = np.zeros(len(f2), bool)
for h_ in HOLES:
    p_ = np.array(h_); d_ = np.roll(p_, -1, 0) - p_; s_ = d_[:, 0] * (C2[:, None, 1] - p_[:, 1]) - d_[:, 1] * (C2[:, None, 0] - p_[:, 0]); gone |= ((s_ >= -1e-6).all(1) | (s_ <= 1e-6).all(1)) & ~road
# slivers between two carriageways are no islands: a raised patch under 1.5 square metres becomes road
side, up = {}, list(range(len(f2)))
def top(i):
    while up[i] != i: up[i] = up[up[i]]; i = up[i]
    return i
for i, t in enumerate(f2):
    if road[i]: continue
    for a, b in zip(t, list(t[1:]) + [t[0]]): j = side.setdefault((min(a, b), max(a, b)), i); up[top(i)] = top(j)
size = {}
for i, t in enumerate(f2):
    if not road[i]: P = [v2[k] for k in t]; size[top(i)] = size.get(top(i), 0) + abs(sum(P[k].x * P[(k + 1) % len(P)].y - P[(k + 1) % len(P)].x * P[k].y for k in range(len(P)))) / 2
drop = [i for i in range(len(f2)) if not road[i] and size[top(i)] < 1.5]; road[drop] = True; print('slivers made road', len(drop))
print('triangles', len(f2), 'road', int(road.sum()), 'opened', int(gone.sum()))
G = M(); asph, pave, kerb = mat('Asphalt', tex='asphalt'), mat('Paving', tex='paving'), mat('Kerbstone', tex='kerb'); edges = {}
for t, r, g_ in zip(f2, road, gone):
    if g_: continue
    P = [v2[i] for i in t]; ar = sum(P[i].x * P[(i + 1) % len(P)].y - P[(i + 1) % len(P)].x * P[i].y for i in range(len(P)))
    if abs(ar) < 1e-7: continue
    t = list(t) if ar > 0 else list(reversed(t)); z = 0 if r else KERB; k = 6 if r else 4; G.face([(v2[i].x, v2[i].y, z) for i in t], asph if r else pave, [(v2[i].x / k, v2[i].y / k) for i in t])
    for a, b in zip(t, t[1:] + t[:1]): edges.setdefault((min(a, b), max(a, b)), []).append((r, a, b))
rim, back_ = {}, {}
for e in edges.values():
    if len(e) == 2 and e[0][0] != e[1][0]:
        _, a, b = e[0] if e[0][0] else e[1]
        if (v2[b] - v2[a]).length > 1e-4: rim.setdefault(a, []).append(b); back_.setdefault(b, []).append(a)
def out(a, b): d = v2[b] - v2[a]; return Vector((d.y, -d.x)) / d.length
def corner(at, mine, other): # neighbouring stones meet on the line that halves the angle between them
    if other is None: return mine * .16
    m = mine + other; k = m.length_squared / 2; return m * (.16 / k) if k > .25 else mine * .16
nk, seen = 0, set()
starts = [a for a in rim if len(back_.get(a, [])) != 1 or len(rim[a]) != 1] + list(rim)
for a0 in starts:
    for b0 in rim[a0]:
        a, b, run_ = a0, b0, 0.0
        while (a, b) not in seen:
            seen.add((a, b)); p, q = v2[a], v2[b]; l = (q - p).length; me_ = out(a, b); nx_ = rim.get(b, []); pv_ = back_.get(a, [])
            op, oq = corner(p, me_, out(pv_[0], a) if len(pv_) == 1 else None), corner(q, me_, out(b, nx_[0]) if len(nx_) == 1 else None); u0, u1 = run_ / 4, (run_ + l) / 4; h_ = KERB + .015; ve, vt = .145 / .305, 1.0; nk += 1
            G.face([(q.x, q.y, 0), (p.x, p.y, 0), (p.x, p.y, h_), (q.x, q.y, h_)], kerb, [(u1, 0), (u0, 0), (u0, ve), (u1, ve)]); G.face([(q.x, q.y, h_), (p.x, p.y, h_), (p.x + op.x, p.y + op.y, h_), (q.x + oq.x, q.y + oq.y, h_)], kerb, [(u1, ve), (u0, ve), (u0, vt), (u1, vt)]); run_ += l
            if len(nx_) != 1: break
            a, b = b, nx_[0]
G.make('Ground'); print('ground faces', len(f2), 'kerb pieces', nk)
gr = M(); grass = mat('Grass', (.07, .11, .035), .95)
for g in D['green']:
    if near(*g[0]):
        for t in tessellate_polygon([[Vector((*p, 0)) for p in g]]): P = [(*g[i], KERB + .03) for i in t]; P = P if (P[1][0] - P[0][0]) * (P[2][1] - P[0][1]) - (P[2][0] - P[0][0]) * (P[1][1] - P[0][1]) > 0 else P[::-1]; gr.face(P, grass)
gr.make('Lawns')
# ---------- paint: a hair above the road, chipped at the edges ----------
K = M(); wh, old = mat('Road paint', (.78, .78, .74), .45), mat('Road paint old', (.6, .6, .57), .6); red = mat('Road paint red', (.42, .07, .06), .6); ON_RED = (-76.0, 15.2) # photo square_views/01: the arrows before this stop line stand on red patches
def pt(x, y, h, a, b, z=.003): return (x + math.cos(h) * a + math.sin(h) * b, y + math.sin(h) * a - math.cos(h) * b, z)
def paint(x, y, h, pts, m=None, z=.003): P = [pt(x, y, h, *q, z) for q in pts]; ar = sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))); K.face(P if ar > 0 else P[::-1], m or wh)
for x, y, h, l, w, wear, kind in D['quads']:
    if not near(x, y, 330): continue
    if kind == 'tooth': paint(x, y, h, [(-l / 2, 0), (l / 2, w / 2), (l / 2, -w / 2)]); continue
    k = max(1, int(l * w / .12)); long = l >= w; L = l if long else w; k = max(1, int(L / .35))
    for i in range(k):
        if random.random() < wear * .03: continue
        a, b = -L / 2 + L * i / k, -L / 2 + L * (i + 1) / k; e = [(1 if random.random() > wear * .5 else random.uniform(.93, 1)) for _ in range(2)]; W = w if long else l
        paint(x, y, h, [(a, -W / 2 * e[0]), (b, -W / 2 * e[0]), (b, W / 2 * e[1]), (a, W / 2 * e[1])] if long else [(-W / 2 * e[0], a), (W / 2 * e[1], a), (W / 2 * e[1], b), (-W / 2 * e[0], b)], old if wear > .4 else None)
for kind, x, y, h in D['arrows']:
    if not near(x, y, 330): continue
    on_red = math.hypot(x - ON_RED[0], y - ON_RED[1]) < 5; arrow = lambda pts: paint(x, y, h, pts, None, .007 if on_red else .003)
    if on_red: paint(x, y, h, [(-2.5, -.75), (2.6, -.75), (2.6, .75), (-2.5, .75)], red)
    if 'through' in kind: arrow([(-2.2, -.08), (1, -.08), (1, .08), (-2.2, .08)]); arrow([(2.4, 0), (1, .42), (1, -.42)])
    for nme, s in (('left', -1), ('right', 1)):
        if nme in kind:
            if 'through' not in kind: arrow([(-2.2, -.08), (.7, -.08), (.7, .08), (-2.2, .08)])
            arrow([(.35, 0), (.7, 0), (.95, s * .55), (.6, s * .55)]); arrow([(.2, s * .5), (1.35, s * .5), (.78, s * 1.25)])
K.make('Markings')
# ---------- buildings with real window recesses ----------
TINT = [(.56, .49, .38), (.46, .44, .40), (.60, .55, .46), (.36, .33, .29), (.50, .41, .31), (.41, .42, .43)]
glass, lit = mat('Window glass', (.02, .025, .03), .04, 0), mat('Window lit', (.9, .6, .3), .3, emit=((1, .55, .22), .9)); frame, metal, roofm = mat('Frame', (.5, .49, .47), .5), mat('Dark metal', (.05, .05, .055), .4, .8), mat('Roof', (.16, .155, .15), .9)
shop = [mat('Shop light %d' % i, c, .3, emit=(c, e)) for i, (c, e) in enumerate((((1, .8, .52), 1.5), ((.75, .88, 1), 1.4), ((1, .66, .34), 1.3)))]; signs = [mat('Fascia %d' % i, c, .45) for i, c in enumerate(((.32, .03, .03), (.03, .08, .22), (.04, .16, .08), (.05, .05, .05), (.45, .3, .05)))]
nb = nw = 0
for b in D['buildings']:
    p = [tuple(q) for q in b['p']]; p = p[:-1] if p[0] == p[-1] else p; mx, my = sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)
    if not near(mx, my) or b['h'] < 3 or len(p) < 3: continue
    if sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) < 0: p.reverse()
    rr = random.Random(b['id']); H = b['h'] + KERB; ti = rr.randrange(len(TINT)); wall = mat('Plaster %d' % ti, tex='plaster', tint=TINT[ti]); o = M(); gh = 4.4 if H > 10 else 0; fl = max(1, round((H - gh - .5) / 3.15)); fh = (H - gh - .5) / fl; bal = rr.random() < .45 and H > 12; ww = rr.uniform(.5, .62); wh_ = rr.uniform(.5, .62)
    for i in range(len(p)):
        a, c = p[i], p[(i + 1) % len(p)]; L = math.hypot(c[0] - a[0], c[1] - a[1])
        if L < .05: continue
        ux, uy = (c[0] - a[0]) / L, (c[1] - a[1]) / L; nx, ny = uy, -ux; P = lambda s, z, d=0: (a[0] + ux * s - nx * d, a[1] + uy * s - ny * d, z)
        quad = lambda s0, s1, z0, z1, m, d=0: o.face([P(s0, z0, d), P(s1, z0, d), P(s1, z1, d), P(s0, z1, d)], m, [(s0 / 3, z0 / 3), (s1 / 3, z0 / 3), (s1 / 3, z1 / 3), (s0 / 3, z1 / 3)])
        def hole(s0, s1, z0, z1, a0, a1, b0, b1, dep, gm, mull):
            global nw; nw += 1
            quad(s0, s1, z0, b0, wall); quad(s0, s1, b1, z1, wall); quad(s0, a0, b0, b1, wall); quad(a1, s1, b0, b1, wall)
            o.face([P(a0, b0), P(a1, b0), P(a1, b0, dep), P(a0, b0, dep)], frame); o.face([P(a0, b1, dep), P(a1, b1, dep), P(a1, b1), P(a0, b1)], wall); o.face([P(a0, b0, dep), P(a0, b1, dep), P(a0, b1), P(a0, b0)], wall); o.face([P(a1, b0), P(a1, b1), P(a1, b1, dep), P(a1, b0, dep)], wall); quad(a0, a1, b0, b1, gm, dep)
            for t in mull: m_ = a0 + (a1 - a0) * t; quad(m_ - .035, m_ + .035, b0, b1, frame, dep - .04)
            quad(a0, a1, b1 - .06, b1, frame, dep - .04); quad(a0, a1, b0, b0 + .06, frame, dep - .04)
        street = L > 5 and near(mx, my, 190); k = max(1, round(L / 3.1)); bw = L / k
        if L < 2 or not near(mx, my, 215): quad(0, L, 0, H, wall)
        else:
            if gh:
                for j in range(k):
                    s0 = j * bw
                    if street: hole(s0, s0 + bw, 0, gh, s0 + .22, s0 + bw - .22, .45, 3.1, .3, rr.choice(shop) if rr.random() < .55 else glass, (.5,)); 
                    else: quad(s0, s0 + bw, 0, gh, wall)
                if street:
                    j = 0
                    while j < k: q = min(k - j, rr.randint(1, 3)); cx, cy, _ = P((j + q / 2) * bw, 0, -.07); o.box((cx, cy), (ux, uy), (nx, ny), q * bw / 2 - .12, .07, 3.25, 3.9, rr.choice(signs)); j += q
                    cx, cy, _ = P(L / 2, 0, -.12); o.box((cx, cy), (ux, uy), (nx, ny), L / 2, .12, gh - .18, gh, frame)
            for f in range(fl):
                z0 = gh + f * fh
                for j in range(k):
                    s0 = j * bw; g_ = bw * (1 - ww) / 2; door = bal and j % 3 == 1; b0 = z0 + (.1 if door else .85); b1 = z0 + fh - .45; b1 = max(b1, b0 + .8); hole(s0, s0 + bw, z0, z0 + fh, s0 + g_, s0 + bw - g_, b0, min(b1, z0 + fh - .1), .2, lit if rr.random() < .13 else glass, (.5,))
                    if door:
                        cx, cy, _ = P(s0 + bw / 2, 0, -.5); o.box((cx, cy), (ux, uy), (nx, ny), bw * .42, .5, z0 - .08, z0 + .06, frame); cx, cy, _ = P(s0 + bw / 2, 0, -.97); o.box((cx, cy), (ux, uy), (nx, ny), bw * .42, .02, z0 + 1.0, z0 + 1.05, metal)
                        for t in range(9): cx, cy, _ = P(s0 + bw * (.08 + .84 * t / 8), 0, -.97); o.box((cx, cy), (ux, uy), (nx, ny), .012, .012, z0 + .06, z0 + 1.0, metal)
            quad(0, L, gh + fl * fh, H, wall); cx, cy, _ = P(L / 2, 0, -.18); o.box((cx, cy), (ux, uy), (nx, ny), L / 2 + .1, .2, H - .3, H, frame)
        quad(0, L, H, H + .7, wall); o.face([P(L, H - .1, .25), P(0, H - .1, .25), P(0, H + .7, .25), P(L, H + .7, .25)], wall); o.face([P(0, H + .7), P(L, H + .7), P(L, H + .7, .25), P(0, H + .7, .25)], frame)
    for t in tessellate_polygon([[Vector((*q, 0)) for q in p]]): P_ = [(*p[i], H) for i in t]; o.face(P_ if (P_[1][0] - P_[0][0]) * (P_[2][1] - P_[0][1]) - (P_[2][0] - P_[0][0]) * (P_[1][1] - P_[0][1]) > 0 else P_[::-1], roofm)
    o.make('Building_%d' % b['id']); nb += 1
far = M(); FT = [mat('Front %d' % i, tex='front', tint=c) for i, c in enumerate([(.74, .68, .57), (.66, .64, .60), (.80, .75, .66), (.56, .53, .49), (.68, .60, .50), (.62, .62, .62)])]; mapped = []; shops = mat('Far shops', (.05, .052, .055), .25); nf = 0
def plain(p, H, k):
    if sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) < 0: p = p[::-1]
    m = FT[k % len(FT)]; g0 = KERB + 4 if H > 10 else KERB
    for a, b in zip(p, p[1:] + p[:1]):
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        if l < .3: continue
        c_ = max(1, round(l / 3.2)) / 4; f_ = max(1, round((H - g0) / 3.2)) / 4
        if g0 > 1: far.face([(*a, 0), (*b, 0), (*b, g0), (*a, g0)], shops)
        far.face([(*a, 0 if g0 < 1 else g0), (*b, 0 if g0 < 1 else g0), (*b, H), (*a, H)], m, [(0, 0), (c_, 0), (c_, f_), (0, f_)] if l > 2 else [(0, 0), (.02, 0), (.02, f_), (0, f_)])
    for t in tessellate_polygon([[Vector((*q, 0)) for q in p]]): P_ = [(*p[i], H) for i in t]; far.face(P_ if (P_[1][0] - P_[0][0]) * (P_[2][1] - P_[0][1]) - (P_[2][0] - P_[0][0]) * (P_[1][1] - P_[0][1]) > 0 else P_[::-1], roofm)
for b in D['buildings']:
    p = [tuple(q) for q in b['p']]; p = p[:-1] if p[0] == p[-1] else p
    if len(p) < 3 or b['h'] < 3 or near(sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)): continue
    plain(p, b['h'] + KERB, b['id']); nf += 1; xs, ys = [q[0] for q in p], [q[1] for q in p]; mapped.append((sum(xs) / len(p), sum(ys) / len(p), math.hypot(max(xs) - min(xs), max(ys) - min(ys))))
def clear(x, y, m): return all(math.hypot(x - a[0] - (b[0] - a[0]) * t, y - a[1] - (b[1] - a[1]) * t) > r['w'] / 2 + m for r in D['roads'] for a, b in zip(r['p'], r['p'][1:]) for q in [(b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 or 1e-9] for t in [max(0, min(1, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / q))])
fk, taken = random.Random(77), mapped
for e_, (dx, dy), t_, w in ends: # guessed: closed rows of town houses, as along the mapped part of these streets
    for sd in (1, -1):
        s_ = 6.0
        while s_ < t_ - 40:
            l, dep = fk.uniform(18, 42), fk.uniform(12, 16); o_ = w / 2 + 6; c = lambda a, b: (e_[0] + dx * a - dy * sd * b, e_[1] + dy * a + dx * sd * b); p = [c(s_, o_), c(s_ + l, o_), c(s_ + l, o_ + dep), c(s_, o_ + dep)]; mid = c(s_ + l / 2, o_ + dep / 2)
            if all(clear(*q, 3) for q in p + [mid, c(s_ + l / 2, o_)]) and all(math.hypot(mid[0] - q[0], mid[1] - q[1]) > (l + q[2]) / 2 for q in taken): plain(p, fk.uniform(17, 29), fk.randrange(99)); taken.append((*mid, l)); nf += 1
            s_ += l + (fk.uniform(8, 14) if fk.random() < .25 else 0)
far.make('Far_buildings'); print('plain buildings beyond', nf)
print('buildings', nb, 'windows', nw, round(time.time() - T0), 's')
# ---------- signals, give-way signs, lamps, trees ----------
S = M(); black, red, amb, grn = mat('Signal black', (.015, .015, .015), .5), mat('Signal red', (1, .02, .01), .4, emit=((1, .03, .01), 25)), mat('Signal off', (.03, .03, .025), .3), mat('Signal green', (.01, 1, .35), .4, emit=((.02, 1, .4), 18)); sr, sw = mat('Sign red', (.55, .01, .015), .35), mat('Sign white', (.8, .8, .8), .35)
def disc(c, n_, r, m, k=16): u = (-n_[1], n_[0]); S.face([(c[0] + u[0] * r * math.cos(t * math.tau / k), c[1] + u[1] * r * math.cos(t * math.tau / k), c[2] + r * math.sin(t * math.tau / k)) for t in range(k)], m)
for g in D['signals']:
    if not near(g['x'], g['y'], 200): continue
    c, s = math.cos(g['h']), math.sin(g['h']); x, y = g['x'] + s * (g['w'] / 2 + .7), g['y'] - c * (g['w'] / 2 + .7); S.cyl(x, y, 0, 3.6, .07, .06, metal); go = abs(math.sin(g['h'] + .35)) < .75
    bx, by = x - c * .02, y - s * .02; S.box((bx, by), (c, s), (-s, c), .12, .16, 2.55, 3.5, black)
    for z, m in ((3.33, amb if go else red), (3.02, amb), (2.71, grn if go else amb)): disc((bx - c * .125, by - s * .125, z), (-c, -s), .105, m)
for g in D['yields']:
    if not near(g['x'], g['y'], 200): continue
    c, s = math.cos(g['h']), math.sin(g['h']); x, y = g['x'] + s * (g['w'] / 2 + .6), g['y'] - c * (g['w'] / 2 + .6); S.cyl(x, y, 0, 3, .035, .035, frame, 8); u = (s, -c)
    for r, m, d in ((.46, sr, .05), (.3, sw, .056)): zc = 2.72; S.face([(x - c * d + u[0] * r * a, y - s * d + u[1] * r * a, zc + r * b) for a, b in ((-.95, .55), (0, -1.05), (.95, .55))], m)
S.make('Signals_and_signs')
lampm = mat('Lamp', (1, .8, .5), .4, emit=((1, .74, .42), 60)); LP = M(); nl = 0; done = []
rd = [r for r in D['roads'] if r['w'] > 9]
def onroad(x, y, m=0):
    for r in D['roads']:
        for a, b in zip(r['p'], r['p'][1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]; q = dx * dx + dy * dy or 1e-9; t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / q))
            if math.hypot(x - a[0] - dx * t, y - a[1] - dy * t) < r['w'] / 2 + m: return True
    return False
for r in rd:
    for a, b in zip(r['p'], r['p'][1:]):
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        for i in range(max(1, int(l / 26))):
            t = (i + .5) / max(1, int(l / 26)); ux, uy = (b[0] - a[0]) / max(l, .01), (b[1] - a[1]) / max(l, .01)
            for sd in (1, -1):
                x, y = a[0] + (b[0] - a[0]) * t + uy * sd * (r['w'] / 2 + 1), a[1] + (b[1] - a[1]) * t - ux * sd * (r['w'] / 2 + 1)
                if not near(x, y, 185) or onroad(x, y, .5) or any(math.hypot(x - q[0], y - q[1]) < 21 for q in done): continue
                done.append((x, y)); LP.cyl(x, y, 0, 8.4, .1, .06, metal); ix, iy = x - uy * sd * 1.6, y + ux * sd * 1.6; LP.box(((x + ix) / 2, (y + iy) / 2), (-uy * sd, ux * sd), (ux, uy), .8, .035, 8.35, 8.42, metal); LP.box((ix, iy), (-uy * sd, ux * sd), (ux, uy), .32, .13, 8.33, 8.45, metal); LP.face([(ix + p_ * .28 * -uy * sd + q_ * .1 * ux, iy + p_ * .28 * ux * sd + q_ * .1 * uy, 8.325) for p_, q_ in ((-1, -1), (-1, 1), (1, 1), (1, -1))], lampm)
                li = bpy.data.lights.new('Lamp', 'SPOT'); li.energy = 1400; li.color = (1, .74, .45); li.spot_size = 2.5; li.spot_blend = .7; li.shadow_soft_size = .15; lo = bpy.data.objects.new('Lamp_%d' % nl, li); lo.location = (ix, iy, 8.2); sc.collection.objects.link(lo); nl += 1
LP.make('Street_lamps'); TR = M(); bark, leaf = mat('Bark', (.09, .065, .045), .95), mat('Leaves', (.05, .085, .025), .8)
for x, y in D['trees']:
    if not near(x, y, 210) or onroad(x, y): continue
    h = random.uniform(6, 9); TR.cyl(x, y, 0, h * .5, .17, .1, bark, 8)
    for i in range(420):
        a, z, q = random.random() * math.tau, random.uniform(-1, 1), random.random() ** .4 * h * .3; s = math.sqrt(1 - z * z); c = Vector((x + math.cos(a) * s * q, y + math.sin(a) * s * q, h * .66 + z * q)); u = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized(); w = u.orthogonal().normalized(); TR.face([tuple(c + (u * i_ + w * j_) * .19) for i_, j_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))], leaf)
TR.make('Trees'); tris = sum(len(o.data.loop_triangles) if (o.data.calc_loop_triangles() or 1) else 0 for o in sc.objects if o.type == 'MESH'); print('lamps', nl, 'triangles', tris, round(time.time() - T0), 's')
if '--export' in args: bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'PiataRomana.glb'), export_format='GLB', export_lights=False, export_yup=True); print('glb MB', round(os.path.getsize(os.path.join(OUT, 'PiataRomana.glb')) / 1e6, 1))
if '--render' in args:
    P_ = bpy.context.preferences.addons.get('cycles') or bpy.ops.preferences.addon_enable(module='cycles') and bpy.context.preferences.addons['cycles']; pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'METAL'
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'; sc.cycles.samples = 256; sc.cycles.use_denoising = True; sc.cycles.time_limit = int(os.environ.get('TL', '25')); sc.render.resolution_percentage = int(os.environ.get('PCT', '100')); sc.cycles.max_bounces = 6; sc.render.resolution_x, sc.render.resolution_y = 1920, 1080; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; sky = N.new('ShaderNodeTexSky'); sky.sky_type = 'NISHITA'; sky.sun_disc = True; sky.sun_rotation = math.radians(250); L.new(sky.outputs[0], N['Background'].inputs[0])
    vol = None
    def shot(name, eye, tgt, lens, sun, strength, expo, fog):
        global vol
        sky.sun_elevation = math.radians(sun); N['Background'].inputs[1].default_value = strength; sc.view_settings.exposure = expo
        if fog:
            bpy.ops.mesh.primitive_cube_add(size=1, location=(CX, CY, 20)); vol = bpy.context.object; vol.scale = (420, 420, 42); m = bpy.data.materials.new('Fog'); m.use_nodes = True; m.node_tree.nodes.clear(); s = m.node_tree.nodes.new('ShaderNodeVolumeScatter'); s.inputs['Density'].default_value = fog; s.inputs['Anisotropy'].default_value = .55; ou = m.node_tree.nodes.new('ShaderNodeOutputMaterial'); m.node_tree.links.new(s.outputs[0], ou.inputs['Volume']); vol.data.materials.append(m)
        cam = bpy.data.cameras.new(name); cam.lens = lens; co = bpy.data.objects.new(name, cam); co.location = eye; co.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(co); sc.camera = co; sc.render.filepath = os.path.join(OUT, '..', 'renders', name + '.png'); bpy.ops.render.render(write_still=True); print('rendered', name, round(time.time() - T0), 's')
        if vol: bpy.data.objects.remove(vol); vol = None
    e_ = D['eyes']['inside']; EYE = (e_['x'], e_['y'], 1.25); AIM = (e_['x'] + 20 * math.cos(e_['h'] - .1), e_['y'] + 20 * math.sin(e_['h'] - .1), .2)
    W_ = os.environ.get('SHOTS', 'above,dusk,fog')
    if 'above' in W_: shot('lane_from_above', (-92, 32, 24), (-50, -10, 0), 32, 14, .32, 0, 0)
    if 'dusk' in W_: shot('drivers_eye_dusk', EYE, AIM, 21, 2.2, .22, .5, 0)
    if 'fog' in W_: shot('drivers_eye_fog', EYE, AIM, 21, 0, .05, 1.1, .022)
