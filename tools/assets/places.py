"""Things of use and of work for the streets: Blender -b -P places.py        writes import/assets/places_<name>.glb
Metres, Z up, origin on the pavement in the middle of the foot, the long side along X, Y away from the wall. All plain solid shapes, dull worn colours."""
import sys, os; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math
import numpy as np
import street as S
from mathutils import Matrix, Vector
OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'import', 'assets')); TAU = math.tau

def paint(name, col, wear=.18, rust=0., rough=.8, scale=1., two=False, stripes=None):
    """A small picture of one worn colour: blotches, streaks downwards, dirt towards v = 0."""
    n = 256; a, b, f = S.noise(n, [3, 6, 12], len(name)), S.noise(n, [8, 16, 32], len(name) + 9), S.noise(n, [64, 128], 4); v = (np.arange(n) + .5)[:, None] / n
    c = np.array(col)[None, None] * (1 - wear + 2 * wear * a[..., None]) * (.93 + .14 * f[..., None])
    if stripes is not None: c = np.where(((np.arange(n)[None, :, None] // (n // 8)) % 2) == 0, c, np.array(stripes)[None, None] * (1 - wear + 2 * wear * a[..., None]))
    if rust: k = np.clip((b - (1 - rust)) * 6, 0, 1)[..., None]; c = c * (1 - k) + np.array((.30, .19, .13)) * (.7 + .6 * f[..., None]) * k
    c = c * (1 - .25 * np.exp(-v / .12) * (.4 + a))[..., None]
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; t = N.new('ShaderNodeTexImage'); t.image = S.image(name.lower(), c); p = N['Principled BSDF']; L.new(t.outputs[0], p.inputs['Base Color']); p.inputs['Roughness'].default_value = rough; m.use_backface_culling = not two; return m

class Part:
    def __init__(s): s.v, s.f, s.uv, s.mi, s.mats = [], [], [], [], []
    def slot(s, m):
        if m not in s.mats: s.mats.append(m)
        return s.mats.index(m)
    def face(s, pts, m, uv=None):
        k = len(s.v); s.v += [tuple(p) for p in pts]; s.f.append(list(range(k, k + len(pts)))); p = np.array(pts, float); e = p[1] - p[0]; e /= max(1e-9, np.linalg.norm(e)); n = np.cross(e, p[-1] - p[0]); n /= max(1e-9, np.linalg.norm(n)); g = np.cross(n, e)
        s.uv += uv or [((q - p[0]) @ e, (q - p[0]) @ g) for q in p]; s.mi.append(s.slot(m))
    def box(s, c, d, m, turn=0., tilt=0., roll=0.):
        R = Matrix.Rotation(turn, 3, 'Z') @ Matrix.Rotation(tilt, 3, 'X') @ Matrix.Rotation(roll, 3, 'Y'); q = [Vector(c) + R @ Vector((x * d[0] / 2, y * d[1] / 2, z * d[2] / 2)) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
        for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)): s.face([q[i] for i in f], m)
    def rod(s, a, b, r, m, k=6):
        a, b = Vector(a), Vector(b); t = (b - a).normalized(); u = t.orthogonal().normalized(); w = t.cross(u); L = (b - a).length
        for i in range(k):
            p, q = (u * math.cos(x) + w * math.sin(x) for x in (TAU * i / k, TAU * (i + 1) / k)); s.face([a + p * r, a + q * r, b + q * r, b + p * r], m, [(i / k, 0), ((i + 1) / k, 0), ((i + 1) / k, L), (i / k, L)])
        s.face([b + (u * math.cos(TAU * i / k) + w * math.sin(TAU * i / k)) * r for i in range(k)], m); s.face([a + (u * math.cos(-TAU * i / k) + w * math.sin(-TAU * i / k)) * r for i in range(k)], m)
    def sheet(s, fn, nu, nv, m, two=True, uvs=1.):
        """fn(u, v) -> point; a cloth, drawn from both sides"""
        P = [[fn(i / nu, j / nv) for i in range(nu + 1)] for j in range(nv + 1)]
        for j in range(nv):
            for i in range(nu):
                q = [P[j][i], P[j][i + 1], P[j + 1][i + 1], P[j + 1][i]]; uv = [(x / nu * uvs, y / nv * uvs) for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]; s.face(q, m, uv)
                if two: s.face(q[::-1], m, uv[::-1])
    def make(s, name, smooth=()):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); u = me.uv_layers.new(name='UVMap'); u.data.foreach_set('uv', np.array(s.uv, np.float32).ravel())
        for m in s.mats: me.materials.append(m)
        me.polygons.foreach_set('material_index', s.mi); me.update(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
        if smooth: 
            import bmesh; b = bmesh.new(); b.from_mesh(me); bmesh.ops.remove_doubles(b, verts=b.verts, dist=.0005); b.to_mesh(me); b.free(); me.polygons.foreach_set('use_smooth', [me.materials[p.material_index].name in smooth for p in me.polygons])
        return o

def cardboard():
    p = Part(); r = np.random.default_rng(3); a, b = paint('Card_Brown', (.52, .41, .28), .14, rough=.95), paint('Card_Pale', (.60, .52, .40), .12, rough=.95)
    p.box((-.12, .02, .14), (.52, .38, .28), a, .12); p.box((-.05, .0, .37), (.42, .33, .18), b, -.18); p.box((.36, .04, .11), (.34, .30, .22), b, .45)
    for i in range(6): p.box((.12 + .03 * i, .30 + .012 * i, .012 + .009 * i), (.62 - .05 * i, .44 - .02 * i, .006), a if i % 2 else b, .3 + r.normal(0, .18), .03)
    p.box((-.37, .12, .36), (.20, .30, .005), a, .12, 0, .8); p.box((.13, .1, .33), (.18, .30, .005), a, .12, 0, -.7); return p, ()
def sand_heap():
    p = Part(); m = paint('Heap_Sand', (.56, .49, .37), .16, rough=1.); no = S.noise(64, [4, 8, 16], 12); at = lambda x, y: no[int(y * 20) % 64, int(x * 20) % 64]; K, J = 30, 9
    def h(t, a): x, y = t * math.cos(a) * 1.25 * (1 + .12 * math.sin(3 * a + 1)), t * math.sin(a) * .95 * (1 + .1 * math.sin(2 * a)); return Vector((x, y, max(-.01, .50 * (.5 + .5 * math.cos(math.pi * t)) * (1 + .18 * math.sin(a + 2)) + .07 * (at(x + 3, y + 3) - .5) * (t < .97))))
    p.sheet(lambda u, v: h(1 - v, u * TAU), K, J, m, False, 4)
    r = np.random.default_rng(2)
    for _ in range(16): a, t = r.random() * TAU, r.uniform(.9, 1.2); q = h(min(t, 1), a); p.box((q.x * t, q.y * t, .012), (.05, .04, .03), m, a, .3)
    return p, ('Heap_Sand',)
def scaffold():
    """One bay, 2.5 m wide and 2 m high, stacked by the game; behind a net that has seen some winters."""
    p = Part(); t, w, n = paint('Tube_Galvanised', (.42, .42, .41), .15, .25, .55), paint('Plank_Grey', (.44, .39, .32), .2, rough=.95), paint('Net_Green', (.30, .37, .30), .16, rough=.95, two=True)
    for x in (-1.25, 1.25):
        for y in (-.36, .36): p.rod((x, y, 0), (x, y, 2), .024, t)
        p.rod((x, -.36, 1.9), (x, .36, 1.9), .02, t); p.rod((x, -.36, .95), (x, .36, .95), .02, t)
    for z in (.5, .98): p.rod((-1.25, .36, z), (1.25, .36, z), .02, t)
    p.rod((-1.25, -.36, 1.9), (1.25, .36 - .72, 1.9), .02, t); p.rod((-1.25, .37, .05), (1.25, .37, 1.9), .02, t)
    for i in range(3): p.box((0, -.24 + .24 * i, 1.94), (2.48, .225, .035), w, .004 * (i - 1))
    p.sheet(lambda u, v: Vector((-1.25 + 2.5 * u, .41 + .045 * math.sin(u * 17 + v * 2) * math.sin(v * 3.1) + .05 * math.sin(v * math.pi) * math.sin(u * 5), .02 + 1.96 * v)), 16, 6, n); return p, ('Net_Green',)
def barrier():
    p = Part(); a, f, g = paint('Barrier_Boards', (.50, .13, .10), .15, .12, .6, stripes=(.64, .62, .57)), paint('Barrier_Frame', (.40, .40, .39), .15, .3, .6), paint('Barrier_Foot', (.13, .125, .12), .15, rough=.95)
    for z in (.92, .52): p.box((0, 0, z), (1.98, .03, .17), a, 0, 0, .008)
    for x in (-.86, .86): p.box((x, .02, .52), (.045, .03, 1.0), f); p.box((x, 0, .05), (.17, .62, .10), g, .06)
    return p, ()
def cafe_table():
    p = Part(); w, m, s = paint('Cafe_Wood', (.38, .27, .18), .16, rough=.7), paint('Cafe_Metal', (.17, .17, .165), .14, .12, .6), paint('Cafe_Seat', (.47, .43, .36), .14, rough=.85)
    p.rod((0, 0, .02), (0, 0, .71), .028, m, 8); p.rod((0, 0, 0), (0, 0, .025), .22, m, 14); p.rod((0, 0, .71), (0, 0, .74), .35, w, 20)
    for k, a in enumerate((.35, 2.35, 4.25)):
        d, sd = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0)); c = d * (.62 + .05 * k); turn = a + (.0, .35, -.2)[k]; d = Vector((math.cos(turn), math.sin(turn), 0)); sd = Vector((-d.y, d.x, 0))
        p.box((c.x, c.y, .45), (.40, .41, .035), s, turn)
        for i in (-1, 1): p.rod(c - d * .17 + sd * .18 * i, c - d * .16 + sd * .17 * i + Vector((0, 0, .44)), .012, m, 5); p.rod(c + d * .20 + sd * .18 * i, c + d * .22 + sd * .17 * i + Vector((0, 0, .84)), .012, m, 5)
        for z in (.62, .72, .82): q = c + d * .215; p.box((q.x, q.y, z), (.02, .37, .055), s, turn)
    p.rod((.08, .05, .74), (.08, .05, .755), .05, s, 10); p.rod((.08, .05, .75), (.08, .05, .81), .032, s, 10); p.rod((-.12, .02, .74), (-.12, .02, .775), .045, m, 10); return p, ()
def cafe_umbrella():
    p = Part(); c, w, g = paint('Umbrella_Cloth', (.60, .54, .43), .12, rough=.95, two=True), paint('Umbrella_Pole', (.36, .27, .19), .12, rough=.7), paint('Umbrella_Foot', (.38, .37, .35), .15, rough=.95)
    p.box((0, 0, .05), (.5, .5, .1), g, .2); p.rod((0, 0, .08), (0, 0, 2.56), .022, w, 8); K = 8
    def roof(u, v):
        a = u * TAU; k = a * K / TAU; f = k - math.floor(k); edge = 1.42 * math.cos(math.pi / K) / math.cos((f - .5) * TAU / K); sag = .07 * math.sin(f * math.pi) * v
        return Vector((math.cos(a) * edge * v, math.sin(a) * edge * v, 2.52 - .44 * v ** 1.1 - sag))
    p.sheet(roof, 32, 4, c); p.sheet(lambda u, v: roof(u, 1) - Vector((0, 0, .17 * v * (1 + .1 * math.sin(u * 60)))), 32, 1, c)
    for i in range(K): a = TAU * i / K; p.rod((0, 0, 1.95), (math.cos(a) * .72, math.sin(a) * .72, 2.29), .008, w, 4)
    return p, ('Umbrella_Cloth',)
def market_stand():
    p = Part(); r = np.random.default_rng(6); w, m, c, k = paint('Stand_Wood', (.42, .34, .25), .2, rough=.95), paint('Stand_Metal', (.38, .38, .36), .15, .3, .6), paint('Stand_Cloth', (.29, .36, .34), .14, rough=.95, two=True, stripes=(.57, .55, .49)), paint('Crate_Plastic', (.21, .27, .22), .14, rough=.7)
    fruit = [paint('Goods_' + n, q, .22, rough=.65) for n, q in (('Apple', (.47, .20, .13)), ('Potato', (.45, .36, .24)), ('Cabbage', (.40, .47, .29)), ('Orange', (.66, .38, .13)), ('Onion', (.52, .33, .20)))]
    p.box((0, 0, .82), (3.0, 1.0, .04), w); p.box((0, .5, .74), (3.0, .02, .14), w)
    for x in (-1.45, 1.45):
        for y, h in ((-.48, 2.45), (.55, 2.15)): p.rod((x, y, 0), (x, y, h), .02, m)
    p.rod((-1.45, -.48, 2.45), (1.45, -.48, 2.45), .018, m); p.rod((-1.45, .55, 2.15), (1.45, .55, 2.15), .018, m)
    p.sheet(lambda u, v: Vector((-1.6 + 3.2 * u, -.55 + 1.55 * v, 2.47 - .42 * v - .05 * math.sin(v * math.pi) - .03 * math.sin(u * TAU * 1.5) ** 2)), 12, 5, c); p.sheet(lambda u, v: Vector((-1.6 + 3.2 * u, 1.0 + .01 * v, 2.05 - .2 * v * (1 + .08 * math.sin(u * 44)))), 24, 1, c)
    for i in range(6):
        for j in range(2):
            if (i, j) == (4, 1): continue
            x, y = -1.22 + .49 * i, -.22 + .44 * j; q = fruit[int(r.integers(5))]; p.box((x, y, .87), (.44, .38, .05), k)
            for s in (-1, 1): p.box((x, y + s * .18, .92), (.44, .014, .14), k); p.box((x + s * .215, y, .92), (.014, .38, .14), k)
            for a in range(5):
                for b in range(4): z = Vector((x - .16 + .08 * a + r.normal(0, .008), y - .12 + .08 * b + r.normal(0, .008), .955 + r.uniform(0, .035))); p.box(z, (.070, .070, .066), q, r.random() * 3, r.random() * 3, r.random())
    for i in range(3): p.box((-1.0 + i * .8, .1, .15 + .01 * i), (.5, .36, .28), k, .1 * i)
    return p, ('Stand_Cloth',)
ITEMS = dict(cardboard=cardboard, sand_heap=sand_heap, scaffold=scaffold, barrier=barrier, cafe_table=cafe_table, cafe_umbrella=cafe_umbrella, market_stand=market_stand)
for name in ITEMS:
    S.clear(); part, smooth = ITEMS[name](); o = part.make('Places_' + name.title(), smooth); f = os.path.join(OUT, 'places_%s.glb' % name)
    bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', export_yup=True, export_apply=True, export_animations=False, export_image_format='JPEG', export_image_quality=88); print('BUILT', name, sum(len(q.vertices) - 2 for q in o.data.polygons), 'triangles', os.path.getsize(f) // 1000, 'kB')
