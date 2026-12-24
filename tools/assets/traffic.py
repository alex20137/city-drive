"""Generic street traffic for the driving sim: builds one GLB per vehicle, all geometry made here.

  Blender -b -P traffic.py -- build [name ...]            -> unreal/import/assets/traffic_<name>.glb
  Blender -b -P traffic.py -- render <lineup|close|rear|check> [out.png] [name ...]   (renders the exported GLBs)

1 unit = 1 m, Z up, front faces +X, left is +Y, origin on the ground at the footprint centre.
Method: a smooth subdivision shell per vehicle, then real cuts (arches, cabin, windows, lamp pockets, shut lines).
Panes, lamps and trim are pieces of that same shell, so they follow its curvature exactly.
Paint = material "CarPaint". Lamps = HeadlightEmissive, TaillightEmissive, BrakeLightEmissive,
IndicatorLeftEmissive, IndicatorRightEmissive. Wheels, SteeringWheel, Driver/Rider are separate objects."""
import bpy, bmesh, math, os, sys, time
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); UE = os.path.dirname(os.path.dirname(HERE))
OUT, REN = os.path.join(UE, 'import', 'assets'), os.path.join(UE, 'renders', 'assets')
lerp = lambda a, b, t: a + (b - a) * t
# ---------- materials ----------
SPEC = {  # base colour, roughness, metallic, extras
    'CarPaint': ((.35, .36, .38), .32, .35, dict(coat=1)), 'Glass': ((.012, .016, .017), .03, 0, dict(alpha=.58)), 'PrivacyGlass': ((.006, .008, .009), .03, 0, dict(alpha=.86)),
    'LampLens': ((.02, .02, .022), .03, 0, dict(alpha=.10)), 'LampHousing': ((.10, .10, .11), .28, .7, {}), 'Trim': ((.018, .018, .019), .5, 0, {}), 'TrimGloss': ((.008, .008, .009), .12, 0, {}),
    'Rubber': ((.012, .012, .012), .75, 0, {}), 'Tyre': ((.022, .022, .023), .82, 0, {}), 'Rim': ((.42, .43, .45), .3, .9, {}), 'RimDark': ((.05, .05, .055), .45, .6, {}), 'BrakeDisc': ((.25, .24, .23), .4, .9, {}),
    'Chrome': ((.7, .7, .71), .12, 1, {}), 'Underbody': ((.012, .012, .013), .9, 0, {}), 'Interior': ((.022, .022, .024), .8, 0, {}), 'Seat': ((.04, .04, .045), .85, 0, {}), 'BusSeat': ((.03, .07, .16), .8, 0, {}), 'BusPole': ((.75, .5, .04), .35, 0, {}),
    'NumberPlate': ((.72, .72, .70), .4, 0, {}), 'MirrorGlass': ((.6, .62, .64), .03, 1, {}), 'Skin': ((.42, .25, .17), .55, 0, {}), 'Jacket': ((.035, .05, .085), .8, 0, {}), 'Trousers': ((.03, .032, .04), .85, 0, {}), 'Shoes': ((.02, .018, .016), .6, 0, {}), 'Hair': ((.02, .013, .009), .7, 0, {}),
    'Helmet': ((.55, .55, .54), .2, 0, dict(coat=1)), 'Visor': ((.006, .006, .008), .04, .2, {}), 'TaxiChecker': ((.012, .012, .012), .35, 0, {}), 'DisplayDark': ((.01, .01, .01), .15, 0, {}),
    'ReverseLamp': ((.7, .7, .7), .15, 0, {}),
    'HeadlightEmissive': ((.9, .92, .95), .15, 0, dict(emit=((1, .95, .86), 6))), 'TaillightEmissive': ((.35, .008, .006), .2, 0, dict(emit=((1, .02, .01), .5))), 'BrakeLightEmissive': ((.42, .01, .008), .2, 0, dict(emit=((1, .025, .012), .35))),
    'IndicatorLeftEmissive': ((.75, .24, .02), .2, 0, dict(emit=((1, .32, .02), .12))), 'IndicatorRightEmissive': ((.75, .24, .02), .2, 0, dict(emit=((1, .32, .02), .12))), 'TaxiSignEmissive': ((.8, .72, .42), .4, 0, dict(emit=((1, .8, .35), .8))), 'BusDisplayEmissive': ((.3, .14, .01), .4, 0, dict(emit=((1, .45, .04), 1.2)))}
PAINT = None
def mat(n):
    m = bpy.data.materials.get(n)
    if m: return m
    m = bpy.data.materials.new(n)
    if n == '_cut': return m
    c, r, me, ex = SPEC[n]; c = PAINT if n == 'CarPaint' and PAINT else c
    m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF'].inputs; b['Base Color'].default_value = (*c, 1); b['Roughness'].default_value = r; b['Metallic'].default_value = me; m.diffuse_color = (*c, ex.get('alpha', 1))
    if 'coat' in ex: b['Coat Weight'].default_value = ex['coat']; b['Coat Roughness'].default_value = .03
    if 'alpha' in ex: b['Alpha'].default_value = ex['alpha']; m.surface_render_method = 'BLENDED'
    if 'emit' in ex: b['Emission Color'].default_value = (*ex['emit'][0], 1); b['Emission Strength'].default_value = ex['emit'][1]
    m.use_backface_culling = 'alpha' not in ex; return m
# ---------- mesh helpers ----------
def mesh(v, f, m, mi=None):
    me = bpy.data.meshes.new('m'); me.from_pydata([tuple(p) for p in v], [], f)
    for x in ([m] if isinstance(m, str) else m): me.materials.append(mat(x))
    if mi: me.polygons.foreach_set('material_index', mi)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); return me
def join(ms):
    v, f, mi, mats = [], [], [], []
    for me in ms:
        k = len(v); v += [q.co.copy() for q in me.vertices]; names = [x.name for x in me.materials]
        for p in me.polygons:
            n = names[p.material_index]
            if n not in mats: mats.append(n)
            f.append([k + i for i in p.vertices]); mi.append(mats.index(n))
    me = bpy.data.meshes.new('j'); me.from_pydata(v, [], f)
    for n in mats: me.materials.append(mat(n))
    me.polygons.foreach_set('material_index', mi); return me
def modded(me, fn):
    o = bpy.data.objects.new('t', me); bpy.context.scene.collection.objects.link(o); fn(o); d = bpy.context.evaluated_depsgraph_get(); d.update(); r = bpy.data.meshes.new_from_object(o.evaluated_get(d)); bpy.data.objects.remove(o); return r
def boolean(a, b, op='DIFFERENCE', self_=False):
    ob = bpy.data.objects.new('b', b); bpy.context.scene.collection.objects.link(ob)
    def fn(o): m = o.modifiers.new('b', 'BOOLEAN'); m.solver = 'EXACT'; m.operation = op; m.use_self = self_; m.object = ob; m.material_mode = 'TRANSFER'
    r = modded(a, fn); bpy.data.objects.remove(ob); return r
def volume(me): bm = bmesh.new(); bm.from_mesh(me); v = bm.calc_volume(signed=True); bm.free(); return v
def open_edges(me): bm = bmesh.new(); bm.from_mesh(me); n = sum(1 for e in bm.edges if len(e.link_faces) != 2); bm.free(); return n
def tidy(me):  # weld hairline slivers so they cannot trip the next cut; keep the original if that would open a gap
    r = me.copy(); bm = bmesh.new(); bm.from_mesh(r); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=3e-5); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=3e-5); bm.to_mesh(r); bm.free(); return me if open_edges(r) else r
def drop(me, name='_cut'):
    ix = [i for i, m in enumerate(me.materials) if m.name == name]; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in ix], context='FACES'); bm.to_mesh(me); bm.free(); return me
def recolour(me, n): me = me.copy(); me.materials.clear(); me.materials.append(mat(n)); me.polygons.foreach_set('material_index', [0] * len(me.polygons)); return me
def moved(me, d=(0, 0, 0), m=None): me = me.copy(); me.transform(Matrix.Translation(d) @ (m or Matrix())); return me
def mirror(me): me = me.copy(); me.transform(Matrix.Scale(-1, 4, (0, 1, 0))); me.flip_normals(); return me
def ccw(p): return p if sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) > 0 else p[::-1]
def grow(p, d):
    p = ccw(p); o = []
    for i in range(len(p)):
        a, b, c = Vector(p[i - 1]), Vector(p[i]), Vector(p[(i + 1) % len(p)]); u, w = (b - a).normalized(), (c - b).normalized(); n1, n2 = Vector((u.y, -u.x)), Vector((w.y, -w.x)); k = (n1 + n2) / max(.35, 1 + n1.dot(n2)); o.append(tuple(b + k * d))
    return o
def fillet(p, r, n=3):
    p = ccw(p); o = []
    for i in range(len(p)):
        a, b, c = Vector(p[i - 1]), Vector(p[i]), Vector(p[(i + 1) % len(p)]); q = r[i] if isinstance(r, (list, tuple)) else r; s = b + (a - b).normalized() * min(q, (a - b).length * .48); e = b + (c - b).normalized() * min(q, (c - b).length * .48)
        o += [tuple((1 - t) ** 2 * s + 2 * t * (1 - t) * b + t * t * e) for t in [j / n for j in range(n + 1)]]
    return o
circle = lambda x, z, r, n=36: [(x + r * math.cos(i * math.tau / n), z + r * math.sin(i * math.tau / n)) for i in range(n)]
rect = lambda a0, b0, a1, b1: [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
def P3(ax, p, h): return {'y': (p[0], h, p[1]), 'x': (h, p[0], p[1]), 'z': (p[0], p[1], h)}[ax]
def prism(p, ax, lo, hi, m='_cut', hole=None):  # extrude a 2D outline: 'y' = (x,z), 'x' = (y,z), 'z' = (x,y)
    p = ccw(p); n = len(p); v = [P3(ax, q, lo) for q in p] + [P3(ax, q, hi) for q in p]; nx = lambda i: (i + 1) % n
    if not hole: f = [list(range(n)), list(range(n, 2 * n))] + [[i, nx(i), n + nx(i), n + i] for i in range(n)]
    else: v += [P3(ax, q, lo) for q in hole] + [P3(ax, q, hi) for q in hole]; f = [g for i in range(n) for g in ([i, nx(i), n + nx(i), n + i], [2 * n + i, 2 * n + nx(i), 3 * n + nx(i), 3 * n + i], [i, nx(i), 2 * n + nx(i), 2 * n + i], [n + i, n + nx(i), 3 * n + nx(i), 3 * n + i])]
    return mesh(v, f, m)
def ring(p, w, ax, lo, hi): return prism(grow(p, w / 2), ax, lo, hi, hole=grow(p, -w / 2))
def rbox(c, s, r, m, rot=None, seg=2):  # rounded box, s = full sizes
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=s, verts=bm.verts); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(r, min(s) * .49), segments=seg, profile=.5, affect='EDGES', clamp_overlap=True)
    me = bpy.data.meshes.new('r'); bm.to_mesh(me); bm.free(); me.materials.append(mat(m)); me.transform(Matrix.Translation(c) @ (rot.to_4x4() if rot else Matrix())); return me
RY = lambda a: Matrix.Rotation(math.radians(a), 3, 'Y'); RZ = lambda a: Matrix.Rotation(math.radians(a), 3, 'Z'); RX = lambda a: Matrix.Rotation(math.radians(a), 3, 'X')
def crom(P, t):  # Catmull-Rom through tuples, t in 0..len-1
    i = min(int(t), len(P) - 2); u = t - i; g = lambda k: P[max(0, min(len(P) - 1, k))]; a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
    return tuple(.5 * (2 * q + (r - p) * u + (2 * p - 5 * q + 4 * r - s) * u * u + (3 * q - p - 3 * r + s) * u ** 3) for p, q, r, s in zip(a, b, c, d))
def tube(path, m, n=10, k=4, e=2.0, closed=False):  # path = (x, y, z, half-width across, half-height); e = superellipse power
    if closed: S = [tuple(p) for p in path]
    else: S = [crom(path, i / k) for i in range((len(path) - 1) * k + 1)]
    v, f = [], []; N = len(S)
    for i, s in enumerate(S):
        a, b = Vector(S[(i - 1) % N if closed else max(0, i - 1)][:3]), Vector(S[(i + 1) % N if closed else min(N - 1, i + 1)][:3]); t = (b - a).normalized(); side = Vector((0, 0, 1)).cross(t) if abs(t.z) < .95 else Vector((0, 1, 0))
        if abs(t.y) < .3 and abs(t.z) < 1.01: side = (Vector((0, 1, 0)) - t * t.y).normalized()
        side.normalize(); up = t.cross(side)
        for j in range(n): c, q = math.cos(j * math.tau / n), math.sin(j * math.tau / n); v.append(Vector(s[:3]) + side * (math.copysign(abs(c) ** (2 / e), c) * s[3]) + up * (math.copysign(abs(q) ** (2 / e), q) * s[4]))
    for i in range(N if closed else N - 1):
        for j in range(n): a, b, i2 = i * n + j, i * n + (j + 1) % n, (i + 1) % N * n; f.append([a, b, i2 + (j + 1) % n, i2 + j])
    if not closed: f += [list(range(n)), list(range((N - 1) * n, N * n))]
    return mesh(v, f, m)
def lathe(prof, n, m, mi=None, face=0):  # face: 1 = open sheet looking along +Y, -1 = looking at the axis; prof = (radius, y) pairs, spun round the Y axis
    v = [(r * math.cos(i * math.tau / n), y, r * math.sin(i * math.tau / n)) for r, y in prof for i in range(n)]; f, ids = [], []
    for j in range(len(prof) - 1):
        for i in range(n): f.append([j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i]); ids.append(mi[j] if mi else 0)
    me = mesh(v, f, m, ids); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    if face and sum(f.calc_area() * (f.normal.y if face > 0 else -(f.normal.x * f.calc_center_median().x + f.normal.z * f.calc_center_median().z)) for f in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free(); return me
# ---------- the shell: smooth solid that everything is cut from ----------
class Shell:
    def __init__(s, cage, m='CarPaint', fit=None, lev=2):
        v, f, cr = cage; base = mesh(v, f, m)
        if cr:
            at = base.attributes.new('crease_edge', 'FLOAT', 'EDGE')
            for e in base.edges: at.data[e.index].value = max(cr.get(e.vertices[0], 0) if cr.get(e.vertices[0]) == cr.get(e.vertices[1]) else 0, 0)
        def sub(l): 
            def fn(o): q = o.modifiers.new('s', 'SUBSURF'); q.levels = l; q.use_limit_surface = True
            return modded(base, fn)
        s.me, s.ref, s.low = sub(lev), sub(lev + 1), sub(lev - 1 or 1)
        if fit:
            lo = [min(q.co[i] for q in s.ref.vertices) for i in range(3)]; hi = [max(q.co[i] for q in s.ref.vertices) for i in range(3)]; L, W, H = fit; M = Matrix.Diagonal((L / (hi[0] - lo[0]), W / (hi[1] - lo[1]), H / hi[2], 1)) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, 0, 0))
            for me in (s.me, s.ref, s.low): me.transform(M)
        s.ref.calc_loop_triangles(); s.rv = [q.co.copy() for q in s.ref.vertices]; s.rn = [q.normal.copy() for q in s.ref.vertices]; s.rt = [tuple(t.vertices) for t in s.ref.loop_triangles]; s.bvh = BVHTree.FromPolygons(s.rv, s.rt); s.out = s.me.copy(); s.parts = {}
    def off(s, d, m='_cut', low=False):
        me = recolour(s.low if low else s.me, m); src = [q.normal.copy() for q in (s.low if low else s.me).vertices]
        for q, n in zip(me.vertices, src): q.co += n * d
        return me
    def inner(s, d):  # the shell scaled inwards by d: unlike an offset it can never fold over itself at tight corners
        hi = [max(q.co[i] for q in s.low.vertices) for i in range(3)]; me = recolour(s.low, '_cut'); me.transform(Matrix.Diagonal((*[(h - d) / h for h in hi], 1))); return me
    def cut(s, tool, depth=None, m='Trim', shift=None, keep=.9):  # depth: leave everything deeper than this alone
        if depth or shift: tool = boolean(tool, s.off(-depth) if depth else moved(recolour(s.me, '_cut'), shift))
        tool = recolour(tool, m); v0 = volume(s.out)
        ok = lambda v: keep * v0 < v < v0 * (1 - 2e-6); best = None
        for k in range(8):  # exact booleans can still fail on near-coplanar input: check the result, nudge, try again
            r = boolean(s.out, moved(tool, [j * k * 2.3e-4 for j in (1, .31, .57)]) if k else tool, self_=k % 2 == 1); v1 = volume(r)
            if ok(v1) and open_edges(r) == 0: s.out = tidy(r); return
            if ok(v1): best = r
        print('  WARN cut not clean:', m, [tuple(round(c, 2) for c in f([q.co for q in tool.vertices])) for f in (lambda q: map(min, zip(*q)), lambda q: map(max, zip(*q)))], 'volume %.3f -> %.3f' % (v0, v1), 'open edges', open_edges(r))
        if best: s.out = best
    def piece(s, tool, m, out=.002, thick=.006, shift=None, sheet=False, closed=False):  # a slab of the shell inside the tool
        a = moved(recolour(s.me, m), shift) if shift else s.off(out, m); r = boolean(a, recolour(tool, '_cut' if sheet else m), 'INTERSECT')
        if not sheet: r = boolean(r, moved(recolour(s.me, '_cut'), [c + math.copysign(thick, c) if abs(c) > 1e-6 else 0 for c in shift]) if shift else s.off(out - thick))
        if closed: return r
        r = drop(r)
        if not len(r.polygons): print('  WARN empty piece', m)
        return r
    def slab(s, tool, m, **k): return recolour(s.piece(tool, m, closed=True, **k), m)  # closed on every side: for thin parts seen from behind (wipers, grille bars)
    def hit(s, o, d): h = s.bvh.ray_cast(Vector(o), Vector(d)); return h[0]
    def top(s, x, y=0): h = s.hit((x, y, 9), (0, 0, -1)); return h.z if h else 0
    def y(s, x, z): h = s.hit((x, 3, z), (0, -1, 0)); return h.y if h else 0
    def normal(s, p):
        c, _, i, d = s.bvh.find_nearest(p)
        a, b, e = (s.rv[k] for k in s.rt[i]); n0, n1, n2 = (s.rn[k] for k in s.rt[i]); u, w, q = b - a, e - a, c - a; d00, d01, d11, d20, d21 = u.dot(u), u.dot(w), w.dot(w), q.dot(u), q.dot(w); k = d00 * d11 - d01 * d01 or 1e-12; g = (d11 * d20 - d01 * d21) / k; h = (d00 * d21 - d01 * d20) / k
        return (n0 * (1 - g - h) + n1 * g + n2 * h).normalized(), d
def add(name, ms, shell=None, origin=(0, 0, 0), parent=None, ang=34, thin=1):
    ms = [m for m in (ms if isinstance(ms, list) else [ms]) if len(m.polygons)]
    if not ms: return
    me = join(ms)
    if thin < 1: me = modded(me, lambda o: setattr(o.modifiers.new('d', 'DECIMATE'), 'ratio', thin))
    me.name = name; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=2e-5); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], ngon_method='EAR_CLIP')
    a = math.radians(ang)
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) != 2 or e.calc_face_angle(9) < a
    bm.to_mesh(me); bm.free(); me.validate()
    if shell:  # hand the untouched shell's normals back to every cut face, so cuts never dent the reflections
        base = [n.vector.copy() for n in me.corner_normals]
        for p in me.polygons:
            n, d = shell.normal(p.center)
            if d < .02 and n.dot(p.normal) > .9:
                for li, vi in zip(p.loop_indices, p.vertices):
                    q, dd = shell.normal(me.vertices[vi].co)
                    if dd < .02 and q.dot(p.normal) > .75: base[li] = q
        me.normals_split_custom_set(base)
    uv = me.uv_layers.new(name='UVMap').data
    for p in me.polygons:
        i = max(range(3), key=lambda k: abs(p.normal[k])); g = [k for k in range(3) if k != i]
        for li, vi in zip(p.loop_indices, p.vertices): co = me.vertices[vi].co; uv[li].uv = (co[g[0]], co[g[1]])
    if any(origin): me.transform(Matrix.Translation([-c for c in origin]))
    o = bpy.data.objects.new(name, me); o.location = origin; bpy.context.scene.collection.objects.link(o)
    if parent: o.parent = parent
    return o
# ---------- wheels ----------
def wheel(r, w, rim, style, n=32, both=False):  # both = dressed on both sides (two-wheelers)
    h = w / 2; g = .006; t = r - .004; o = .014
    tyre = lathe([(rim - .004, -h * .78), (rim + .012, -h * .9), (lerp(rim, r, .45), -h), (r - .03, -h * .97), (r - .008, -h * .82), (t, -h * .62)] + [q for y in (-h * .36, 0, h * .36) for q in ((r, y - g - .002), (r - .007, y - g), (r - .007, y + g), (r, y + g + .002))] + [(t, h * .62), (r - .008, h * .82), (r - .03, h * .97), (lerp(rim, r, .45), h), (rim + .012, h * .9), (rim - .004, h * .78)], n, 'Tyre')
    ps = [tyre]; f = h * .74
    ps.append(lathe([(rim - .004, -h * .78), (rim - .02, -h * .6), (rim - .035, 0), (rim - .03, h * .45), (rim - .012, f - .012), (rim - .008, f), (rim + .003, f + .004), (rim + .004, h * .78)], n, ['RimDark', 'Rim'], [0, 0, 0, 1, 1, 1, 1], face=-1))
    ps.append(lathe([(.001, -h * .2), (rim * .72, -h * .2), (rim * .72, -h * .06), (.001, -h * .06)], 28, 'BrakeDisc')); ps.append(lathe([(.001, -h * .34), (rim - .03, -h * .34), (rim - .03, -h * .28), (.001, -h * .28)], 24, 'RimDark'))  # closed, so the wheel is not see-through from behind
    if style in ('five', 'ten', 'twin'):
        k = {'five': 5, 'ten': 10, 'twin': 10}[style]
        for i in range(k):
            a = i * math.tau / k + (0 if style != 'twin' else (.13 if i % 2 else -.13) + 0); wd = {'five': (.034, .026, .04), 'ten': (.013, .011, .014), 'twin': (.015, .012, .016)}[style]; v = []; fc = []
            S = [(.03, wd[0], f - .012, .03), (lerp(.03, rim, .5), wd[1], f - .002, .024), (rim - .012, wd[2], f - .01, .024)]
            for rr, hw, y, d in S: v += [(rr, y - d, -hw), (rr, y - .006, -hw), (rr, y, -hw * .72), (rr, y, hw * .72), (rr, y - .006, hw), (rr, y - d, hw)]
            for j in range(2): fc += [[j * 6 + q, j * 6 + (q + 1) % 6, j * 6 + 6 + (q + 1) % 6, j * 6 + 6 + q] for q in range(6)]
            fc += [[0, 1, 2, 3, 4, 5], [12, 13, 14, 15, 16, 17]]; sp = mesh(v, fc, 'Rim'); sp.transform(Matrix.Rotation(a, 4, 'Y')); ps.append(sp)
        ps.append(lathe([(.062, f - .045), (.06, f - .008), (.052, f), (.03, f + .003), (.027, f + .007), (.001, f + .007)], 22, ['Rim', 'RimDark'], [0, 0, 0, 1, 1], face=1))
    elif style == 'cover':  # plain pressed trim with slots
        ps.append(lathe([(rim - .012, f - .012), (rim * .82, f + .004), (rim * .45, f + .002), (rim * .3, f + .012), (.001, f + .015)], 36, 'Rim', face=1))
        for i in range(12): b = rbox((rim * .66, f + .002, 0), (rim * .26, .012, .017), .005, 'RimDark', seg=1); b.transform(Matrix.Rotation(i * math.tau / 12, 4, 'Y')); ps.append(b)
    elif style == 'truck':
        ps.append(lathe([(rim - .012, f - .03), (rim * .8, f - .10), (rim * .52, f - .10), (rim * .47, f - .03), (rim * .36, f + .01), (rim * .2, f + .02), (.001, f + .02)], 40, 'Rim', face=1))
        for i in range(10):
            a = i * math.tau / 10; c, q = math.cos(a), math.sin(a); nut = lathe([(.018, 0), (.018, .03), (.001, .034)], 6, 'Chrome', face=1); nut.transform(Matrix.Translation((rim * .62 * c, f - .10, rim * .62 * q))); ps.append(nut)
            hole = lathe([(.03, 0), (.001, .001)], 12, 'RimDark', face=1); hole.transform(Matrix.Translation((rim * .72 * c, f - .094, rim * .72 * q))); ps.append(hole)
    if both: ps = ps[:2] + [q for a in [lathe([(rim - .03, .002), (.001, .002)], 24, 'RimDark', face=1)] + ps[4:] for q in (a, mirror(a))]
    return join(ps)
def wheels(spec, W, out, parent):  # spec: name -> (x, r, width, rim, style); outer face sits `out` inside the body side
    done = {}
    for ax, (x, r, w, rim, st) in spec.items():
        for sd, sg in (('L', 1), ('R', -1)):
            y = sg * (W / 2 - out - w / 2); k = (r, w, rim, st, sg)
            if k not in done: me = wheel(r, w, rim, st); o = add('Wheel_' + ax + sd, me if sg > 0 else mirror(me)); done[k] = o.data
            else: o = bpy.data.objects.new('Wheel_' + ax + sd, done[k]); bpy.context.scene.collection.objects.link(o)
            o.name = 'Wheel_' + ax + sd; o.location = (x, y, r); o.parent = parent
# ---------- people ----------
def blob(segs, m, vox=.016, tris=2200):
    ms = []
    for a, b, ra, rb in segs:
        bm = bmesh.new()
        for c, r in ((a, ra), (b, rb)):
            r = r if isinstance(r, tuple) else (r, r, r); g = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1); bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*r, 1)), verts=g['verts'])
        h = bmesh.ops.convex_hull(bm, input=bm.verts); bmesh.ops.delete(bm, geom=list({g for g in h['geom_interior'] + h['geom_unused'] if isinstance(g, bmesh.types.BMVert)}), context='VERTS'); bm.faces.ensure_lookup_table(); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new('h'); bm.to_mesh(me); bm.free(); me.materials.append(mat(m)); ms.append(me)
    def fn(o): q = o.modifiers.new('r', 'REMESH'); q.mode = 'VOXEL'; q.voxel_size = vox; q = o.modifiers.new('s', 'SMOOTH'); q.iterations = 5; q.factor = .5
    me = modded(join(ms), fn); me.calc_loop_triangles(); k = min(1, tris / max(1, len(me.loop_triangles)))
    def dc(o): q = o.modifiers.new('d', 'DECIMATE'); q.ratio = k
    return recolour(modded(me, dc), m)
def person(hip, chest, neck, head, sh, elbow, hand, knee, ankle, toe, helmet=False, legs=True):
    two = lambda p: [(p[0], p[1], p[2]), (p[0], -p[1], p[2])]; V = Vector; J = [(V(hip) + V((0, 0, .04)), V(chest), (.14, .185, .13), (.145, .20, .15)), (V(chest), V(neck) - V((0, 0, .06)), (.14, .195, .13), (.085, .115, .055)), (V(neck) - V((0, 0, .06)), V(neck) + V((0, 0, .015)), .078, .070)]; T = []; S = []; H = []
    for i in (0, 1):
        s, e, h = two(sh)[i], two(elbow)[i], two(hand)[i]; s = (s[0], s[1], s[2] - .02); J += [(V(neck) - V((0, 0, .055)), s, (.072, .07, .055), .074), (V(chest) + V((0, 0, .04)), s, (.10, .10, .11), .074), (s, e, .072, .058), (e, h, .058, .042)]; d = (V(h) - V(e)).normalized(); H.append((V(h), V(h) + d * .07, (.035, .035, .035), (.032, .03, .03)))
        if legs: k, a, t = two(knee)[i], two(ankle)[i], two(toe)[i]; hp = (hip[0], .085 * (1 - 2 * i), hip[2]); T += [((hip[0], 0, hip[2]), hp, (.125, .13, .11), (.12, .1, .1)), (hp, k, .092, .062), (k, V(a) + V((0, 0, .03)), .062, .044)]; S += [(V(a) - V((.05, 0, .03)), V(t), (.045, .04, .045), (.045, .04, .028))]
    ps = [blob(J, 'Jacket', tris=2600), blob(H, 'Trim' if helmet else 'Skin', .011, 500)]
    if legs: ps += [blob(T, 'Trousers', tris=1800), blob(S, 'Shoes', .012, 600)]
    if not helmet: h = V(head); ps += [blob([(h + V((0, 0, .03)), h + V((.02, 0, -.07)), (.092, .076, .092), (.06, .052, .045)), (h + V((.085, 0, -.015)), h + V((.098, 0, -.035)), .012, .016), (h - V((.01, 0, .06)), V(neck) - V((0, 0, .02)), .052, .055)], 'Skin', .011, 1100), blob([(h + V((-.02, 0, .055)), h + V((-.045, 0, 0)), (.09, .083, .08), (.06, .08, .06))], 'Hair', .012, 600)]
    return ps
# ---------- car shell from a table of stations ----------
def car_cage(c):
    fr = c.get('fr', [0, .42, .8, 1]); W = c['W'] / 2; v, f, cr = [], [], {}; ix = {}
    def fx(prof, z):
        for (z0, x0), (z1, x1) in zip(prof, prof[1:]):
            if z <= z1: return lerp(x0, x1, max(0, min(1, (z - z0) / (z1 - z0))))
        return prof[-1][1]
    def rows(st):
        x, zt, cab, w, bow = st[:5]; zb = c['zb'] + (st[5] if len(st) > 5 else 0); w *= W; zs, zl = min(c['zs'](x), zt - .10), min(c['zl'](x), zt - .045)
        zs = lerp(min(zs, zt - .13), zs, cab) if cab < 1 else zs; yc = lerp(w * .80, c['roof'], cab); zc = zt - lerp(.014, c.get('drip', .055), cab); z1 = lerp(zb, zs, c.get('r1', .28)); z2 = lerp(zb, zs, c.get('r2', .66))
        return [(w * .90, zb), (w * .985, z1), (w, z2), (w * c.get('sh', .988), zs), (w * lerp(.925, c.get('bl', .925), cab), zl), (yc, zc)], zt, x, bow, zb
    st = c['st']; N = len(st)
    def put(k, p):
        if k not in ix: ix[k] = len(v); v.append(p)
        return ix[k]
    for i, s in enumerate(st):
        R, zt, x, bow, zb = rows(s); end = 1 if i == 0 else -1 if i == N - 1 else 0; prof = c['nose'] if end == 1 else c['tail'] if end else None; ins = c.get('ins', .06)
        for sg in (1, -1):
            for r in range(6):
                for q in range(4):
                    edge = q == 3 or r in (0, 5)
                    if not edge and not end: continue
                    y = R[r][0] * fr[q]; z = R[r][1] if r < 5 else lerp(zt, R[5][1], fr[q] ** 2.2)
                    if end: X = fx(prof, z) - end * abs(bow) * (y / R[2][0]) ** 2.4; X -= end * (ins if q == 3 else ins * .35 if r in (0, 5) else 0)
                    else: X = x - (bow * fr[q] ** 2 if r == 5 else bow * .45 * (1 if r == 4 else 0) * (1 if 0 < s[2] < 1 else 0))
                    k = put((i, r, q, sg if q else 1), (X, sg * y, z))
                    if q == 3: cr[k] = c.get('cr', {}).get(r, 0)
    for i in range(N):
        for sg in (1, -1):
            K = lambda i, r, q: ix[(i, r, q, sg if q else 1)]
            path = [(0, q) for q in range(4)] + [(r, 3) for r in range(1, 6)] + [(5, q) for q in (2, 1, 0)]
            if i < N - 1: f += [[K(i, *a), K(i, *b), K(i + 1, *b), K(i + 1, *a)] for a, b in zip(path, path[1:])]
            if i in (0, N - 1): f += [[K(i, r, q), K(i, r, q + 1), K(i, r + 1, q + 1), K(i, r + 1, q)] for r in range(5) for q in range(3)]
    return v, f, {k: x for k, x in cr.items() if x}
def seat(x, y, z, w=.5, m='Seat', head=True):
    ps = [rbox((x, y, z), (.5, w, .15), .05, m, RY(-6)), rbox((x - .30, y, z + .33), (.14, w * .96, .62), .06, m, RY(-14))]
    if head: ps.append(rbox((x - .39, y, z + .70), (.09, .25, .17), .04, m, RY(-10)))
    return ps
def torus(R, r, m, n=22, k=6): return tube([(0, R * math.cos(i * math.tau / n), R * math.sin(i * math.tau / n), r, r) for i in range(n)], m, k, closed=True)
def steering(c, tilt, parent, R=.185):
    ps = [torus(R, .015, 'Trim'), rbox((0, 0, -.01), (.05, .15, .11), .03, 'Trim'), rbox((.004, 0, .0), (.016, R * 1.9, .035), .007, 'Trim'), rbox((.004, 0, -R * .5), (.016, .04, R), .007, 'Trim')]; me = join(ps); me.transform(RY(tilt).to_4x4()); return add('SteeringWheel', moved(me, c), origin=c, parent=parent)
def lamps(S, c, parent):
    """Front and rear lamp units: a pocket in the shell, emitters inside it, clear lens flush with the paint."""
    L = {k: [] for k in ('HeadlightEmissive', 'TaillightEmissive', 'BrakeLightEmissive', 'IndicatorLeftEmissive', 'IndicatorRightEmissive', 'ReverseLamp')}; lens = []
    for end, un in ((1, c['head']), (-1, c['rear'])):
        lo, hi = sorted((end * un['x'], end * 9)); dp = un.get('depth', .045); po = fillet(un['poly'], un.get('r', .02))
        for sg in (1, -1):
            fl = lambda p: [(sg * a, b) for a, b in p]; tool = prism(fl(po), 'x', lo, hi); s3 = (-end * dp, -sg * dp * .55, 0)
            S.cut(boolean(tool, moved(recolour(S.me, '_cut'), s3)), m='LampHousing')
            for kind, p, d in un['in']:
                n = {'ind': 'IndicatorLeftEmissive' if sg > 0 else 'IndicatorRightEmissive', 'head': 'HeadlightEmissive', 'tail': 'TaillightEmissive', 'brake': 'BrakeLightEmissive', 'rev': 'ReverseLamp'}[kind]
                L[n].append(S.piece(prism(fl(p), 'x', lo, hi), n, shift=(-end * d, -sg * d * .55, 0), thick=.012))
            lens.append(S.piece(prism(fl(grow(po, .0005)), 'x', lo, hi), 'LampLens', out=-.0015, sheet=True))
    for e, un in ((1, c.get('high')),):
        if un: L['BrakeLightEmissive'].append(S.piece(prism(un, 'x', -9, -.4), 'BrakeLightEmissive', out=.004, thick=.02))
    for n, nm in (('HeadlightEmissive', 'Lights_Head'), ('TaillightEmissive', 'Lights_Tail'), ('BrakeLightEmissive', 'Lights_Brake'), ('ReverseLamp', 'Lights_Reverse')): add(nm, L[n], S, parent=parent)
    add('Lights_Lens', lens, S, parent=parent); return L
def car(c):
    S = Shell(car_cage(c), fit=(c['L'] - c.get('trimx', 0), c['W'], c['H'])); W = c['W'] / 2; body = bpy.data.objects.new('Body', None); xf, xr, r = c['xf'], c['xr'], c['r']; ra = r + c.get('gap', .045); mid = c['mid']; za = r + c.get('az', .012)
    T = []; G = []; X = []; SK = []
    zf = c.get('floor', .30); zt = za + ra + .035; x0, x1 = c['cabin']  # cabin, stepped over the wheel housings
    lo_, hi_ = max(x0, xr + ra + .05), min(x1, xf - ra - .05); cab = [(lo_, zf), (hi_, zf), (hi_, zt), (x1, zt), (x1, 4), (x0, 4), (x0, zt), (lo_, zt)] if x0 < lo_ else [(x0, zf), (hi_, zf), (hi_, zt), (x1, zt), (x1, 4), (x0, 4)]
    S.cut(boolean(S.inner(.045), prism(cab, 'y', -2, 2), 'INTERSECT'), m='Interior', keep=.08)
    for x in (xf, xr):
        for sg in (1, -1):
            lo, hi = sorted((sg * (W - .36), sg * 2)); lk = .085 if x == xf else 0  # deeper front wells: 35 degrees of steering clears the inner wall
            S.cut(prism(circle(x, za, ra), 'y', lo - (lk if sg > 0 else 0), hi + (0 if sg > 0 else lk)), m='Underbody')
            m = c.get('clad'); T.append(S.piece(prism(circle(x, za, ra + (c.get('cw', .055) if m else .022)), 'y', lo + (.1 if sg > 0 else 0), hi - (0 if sg > 0 else .1), hole=circle(x, za, ra - .002)), m or 'CarPaint', out=.010 if m else .005, thick=.02))
    # glazing: opening, pane just under the skin, black surround
    for p, rr, gm in c['side']: q = fillet(p, rr); t = prism(q, 'y', -2, 2); S.cut(t, m='Trim'); G.append(S.piece(t, gm, out=-.005, sheet=True)); T.append(S.piece(prism(grow(q, .016), 'y', -2, 2, hole=q), c.get('surround', 'TrimGloss'), out=.0025, thick=.012))
    for p, lo, hi in ((c['front'], mid, 4), (c['back'], -4, mid)):
        if not p: continue
        q = fillet(p, .06); t = prism(q, 'x', lo, hi); S.cut(t, m='Trim'); G.append(S.piece(t, 'Glass', out=-.004, sheet=True)); T.append(S.piece(prism(grow(q, .014), 'x', lo, hi, hole=q), 'TrimGloss', out=.0015, thick=.010))
    for ax, p, m, o, th, lo, hi in c['plates']: T.append(S.piece(prism(p, ax, lo, hi), m, out=o, thick=th))
    for p, slats, dp in c['grille']:
        q = fillet(p, .025); t = prism(q, 'x', xf, 4); S.cut(boolean(t, moved(recolour(S.me, '_cut'), (-dp, 0, 0))), m='Trim'); zs = [b for a, b in p]; ya = max(a for a, b in p); z0, z1 = min(zs), max(zs)
        bars = [prism(rect(-ya, lerp(z0, z1, (i + .5) / slats) - .006, ya, lerp(z0, z1, (i + .5) / slats) + .006), 'x', xf, 4) for i in range(slats)]; T.append(S.slab(boolean(join(bars), t, 'INTERSECT'), 'TrimGloss', shift=(-.012, 0, 0), thick=.012))
    L = lamps(S, c, body)
    # shut lines go last: their hairline edges upset any cut made after them
    for p, rr in c['doors']: S.cut(ring(fillet(p, rr), .006, 'y', -2, 2), .010, 'Rubber')
    p = c['bonnet']; S.cut(ring(fillet(p, .08), .006, 'z', .45, 3), .010, 'Rubber')
    for p in c['boot']: S.cut(ring(fillet(p, .05), .006, 'x', -4, c.get('bootx', xr - .1)), .010, 'Rubber')
    # hang-on parts
    mx, mz = c['mirror']; my = S.y(mx, mz); ms = c.get('ms', (.12, .20, .135)); yc = my + ms[1] * .5 + .045
    shell = rbox((mx, yc, mz + .045), ms, .05, 'CarPaint', RZ(-8), 3); arm = rbox((mx + .01, my + .03, mz - .005), (.07, .12, .035), .015, 'Trim'); mg = rbox((mx - ms[0] / 2 + .002, yc, mz + .047), (.008, ms[1] * .86, ms[2] * .8), .003, 'MirrorGlass', RZ(-8), 1); rep = rbox((mx + ms[0] * .46, yc + ms[1] * .18, mz + .045), (.02, ms[1] * .5, .014), .005, 'IndicatorLeftEmissive', RZ(-8), 1)
    for q in (shell, arm, mg): T += [q, mirror(q)]
    L['IndicatorLeftEmissive'].append(rep); L['IndicatorRightEmissive'].append(recolour(mirror(rep), 'IndicatorRightEmissive'))
    for n, nm in (('IndicatorLeftEmissive', 'Indicator_L'), ('IndicatorRightEmissive', 'Indicator_R')): add(nm, L[n], S, parent=body)
    for x, z in c['handles']: T.append(S.piece(prism(fillet(rect(x - .10, z - .016, x + .10, z + .016), .015), 'y', -2, 2), c.get('hm', 'CarPaint'), out=.024, thick=.03))
    for end, z in ((1, c['pf']), (-1, c['pr'])): h = S.hit((end * 4, 0, z), (-end, 0, 0)); h.x += end * (c.get('po', 0) if end > 0 else 0); T += [rbox((h.x + end * .006, 0, z), (.014, .52, .112), .004, 'NumberPlate', seg=1), rbox((h.x - end * .001, 0, z), (.018, .545, .135), .005, 'Trim', seg=1)]
    if c['front']:  # wipers lie on the screen
        q = c['front']; z = min(b for a, b in q) + .012; y = max(a for a, b in q)
        for a, b in (((y * .82, z), (y * .02, z + .035)), ((-y * .02, z), (-y * .84, z + .035))): T.append(S.slab(prism([a, b, (b[0], b[1] + .014), (a[0], a[1] + .014)], 'x', mid, 4), 'Trim', out=.014, thick=.013))
    ex = S.hit((-4, -W * .6, zf - .02), (1, 0, 0)); ex = ex.x if ex else -c['L'] / 2; T.append(tube([(ex + .35, -W * .6, zf - .07, .028, .028), (ex + .03, -W * .6, zf - .07, .028, .028)], 'Chrome', 12, 1))
    for q in c.get('extra', lambda S: [])(S): T.append(q)
    # cabin
    dx, dz = c['dash']; sx = c['seat']; sz = c.get('sz', .50); hw = W - .14; X += [rbox((dx, 0, dz), (.42, hw * 1.86, .24), .07, 'Interior', RY(8)), rbox((sx + .35, 0, zf + .13), (.8, .2, .24), .04, 'Interior')]
    sd = sz - max(0, sz + .922 + .012 - (min(S.top(sx + u, .37 * c['W'] / 1.78 + v) for u in (-.30, -.20, -.08) for v in (0, .09)) - .05))  # low roofs: front seats and driver drop until the head clears the lining
    for y in (.37, -.37): X += seat(sx, y * c['W'] / 1.78, sd)
    if c.get('bench') is not None: bx = c['bench']; X += [rbox((bx, 0, sz + .02), (.5, hw * 1.7, .16), .05, 'Seat'), rbox((bx - .30, 0, sz + .33), (.14, hw * 1.66, .56), .06, 'Seat', RY(-20))] + [rbox((bx - .40, y, sz + .66), (.08, .24, .13), .035, 'Seat', RY(-15)) for y in (.42, -.42)]
    ob = add('Body', [S.out] + T, S); 
    for o in bpy.context.scene.objects:
        if o.parent == body: o.parent = ob
    bpy.data.objects.remove(body); ob.name = 'Body'
    add('Glass', G, S, parent=ob); add('Interior', X, parent=ob); dy = .37 * c['W'] / 1.78; stx = sx + .43; stz = sz + .36; steering((stx, dy, stz), -24, ob)
    b = sx - .13; V = lambda x, y, z: (x, y, z); drv = person((b, 0, sd + .14), (b - .07, 0, sd + .42), (b - .09, 0, sd + .66), (b - .06, 0, sd + .79), (b - .08, .17, sd + .56), (b + .13, .24, sd + .33), (stx - .08, .16, stz + .03), (b + .42, .1, sd + .2), (b + .74, .09, zf + .1), (b + .88, .09, zf + .06), legs=False)
    add('Driver', moved(join(drv), (0, dy, 0)), parent=ob, ang=60, thin=.35); wheels({'F': (xf, r, c['tw'], c['rim'], c['ws']), 'R': (xr, r, c['tw'], c['rim'], c['ws'])}, c['W'], .018, ob); return ob
# ---------- vehicle tables ----------
# stations: x, centre-line height, cabin 0..1, width factor, plan bow, floor lift
CARS = {}
CARS['hatchback'] = dict(paint=(.30, .025, .022), L=4.2, W=1.78, H=1.47, zb=.19, roof=.575, zs=lambda x: .80 - .035 * x, zl=lambda x: .925 - .035 * x, cr={3: .45, 5: .25, 0: .4}, r=.328, tw=.205, rim=.222, ws='twin', xf=1.29, xr=-1.29, mid=-.3,
    nose=[(.15, 2.03), (.32, 2.09), (.5, 2.10), (.62, 2.07), (.74, 1.98)], tail=[(.15, -2.03), (.35, -2.10), (.62, -2.10), (.85, -2.05), (1.0, -1.98), (1.42, -1.74)],
    st=[(1.95, .74, 0, .84, .20, .02), (1.72, .82, 0, .93, .10), (1.36, .895, 0, .985, .05), (1.0, .955, 0, 1, .09), (.52, 1.235, .5, 1, .11), (.08, 1.43, 1, 1, .08), (-.42, 1.475, 1, 1, .02), (-.98, 1.46, 1, 1, 0), (-1.42, 1.425, 1, .985, 0), (-1.66, 1.395, 1, .97, -.02), (-1.78, 1.37, 1, .92, .09, .03)],
    cabin=(-1.80, 1.02), side=[([(.60, .965), (-.215, .985), (-.215, 1.335), (.06, 1.33)], [.03, .03, .03, .08], 'Glass'), ([(-.30, .985), (-1.12, 1.01), (-1.24, 1.11), (-1.16, 1.31), (-.30, 1.335)], [.03, .04, .04, .05, .03], 'PrivacyGlass')],
    front=[(.66, 1.0), (.50, 1.375), (-.50, 1.375), (-.66, 1.0)], back=[(.58, 1.05), (.47, 1.31), (-.47, 1.31), (-.58, 1.05)],
    doors=[([(.90, .30), (.90, .84), (.72, .955), (.06, 1.375), (-.255, 1.385), (-.255, .30)], [.06, .06, .06, .12, .03, .05]), ([(-.265, .30), (-.265, 1.385), (-1.12, 1.355), (-1.28, 1.10), (-1.06, .74), (-.90, .52), (-.90, .30)], [.03, .03, .08, .1, .15, .1, .05])],
    bonnet=[(1.86, .60), (1.86, -.60), (1.05, -.70), (1.05, .70)], boot=[[(.66, .60), (.66, 1.0), (.55, 1.345), (-.55, 1.345), (-.66, 1.0), (-.66, .60)]], bootx=-1.65,
    head=dict(x=1.45, poly=[(.44, .60), (.80, .66), (.86, .755), (.70, .755), (.46, .69)], **{'in': [('head', circle(.60, .672, .034, 20), .022), ('head', circle(.695, .692, .028, 20), .022), ('ind', [(.75, .665), (.80, .675), (.85, .74), (.77, .735)], .012)]}),
    rear=dict(x=1.6, poly=[(.52, .80), (.88, .78), (.88, 1.02), (.70, 1.0), (.52, .90)], **{'in': [('brake', [(.70, .90), (.87, .90), (.87, .985), (.72, .975)], .012), ('tail', [(.55, .85), (.87, .845), (.87, .89), (.55, .89)], .012), ('ind', [(.70, .80), (.87, .795), (.87, .835), (.70, .84)], .012), ('rev', [(.55, .815), (.68, .805), (.68, .84), (.55, .842)], .012)]}), high=rect(-.14, 1.362, .14, 1.376),
    grille=[([(-.40, .635), (.40, .635), (.37, .69), (-.37, .69)], 2, .03), ([(-.52, .25), (.52, .25), (.46, .37), (-.46, .37)], 4, .05)], mirror=(.70, .985), handles=[(-.13, .80), (-.98, .825)], pf=.50, pr=.70,
    plates=[('y', fillet(rect(-.90, .10, .90, .275), .02), 'Trim', .006, .014, -2, 2), ('x', fillet(rect(-.62, .10, .62, .30), .04), 'Trim', .006, .014, -4, -1.8), ('y', rect(-.305, 1.0, -.21, 1.33), 'TrimGloss', .001, .012, -2, 2)], dash=(.88, .86), seat=.02, bench=-.86,
    extra=lambda S: [spoiler(S, -1.56, .25, 1.0), aerial(S, -1.42)])
CARS['saloon'] = dict(paint=(.055, .075, .12), L=4.2, W=1.78, H=1.45, zb=.18, roof=.565, zs=lambda x: .80 - .045 * x, zl=lambda x: .92 - .045 * x, cr={3: .5, 5: .3, 0: .4}, r=.328, tw=.205, rim=.225, ws='five', xf=1.30, xr=-1.27, mid=-.3,
    nose=[(.15, 2.04), (.32, 2.10), (.5, 2.10), (.62, 2.07), (.72, 2.0)], tail=[(.15, -2.03), (.35, -2.10), (.6, -2.09), (.85, -2.07), (1.05, -2.02)],
    st=[(1.95, .715, 0, .84, .20, .02), (1.72, .80, 0, .93, .10), (1.36, .87, 0, .985, .05), (1.02, .925, 0, 1, .09), (.53, 1.215, .5, 1, .11), (.08, 1.41, 1, 1, .08), (-.40, 1.455, 1, 1, .02), (-.82, 1.425, 1, 1, -.05), (-1.20, 1.235, .52, .995, -.09), (-1.56, 1.045, 0, .98, -.07), (-1.78, 1.045, 0, .955, -.03), (-1.95, 1.03, 0, .90, .10, .03)],
    cabin=(-1.42, 1.04), side=[([(.60, .955), (-.215, .985), (-.215, 1.315), (.06, 1.31)], [.03, .03, .03, .08], 'Glass'), ([(-.30, .985), (-1.06, 1.015), (-1.17, 1.06), (-.83, 1.285), (-.30, 1.315)], [.03, .03, .03, .07, .03], 'Glass')],
    front=[(.66, .975), (.49, 1.355), (-.49, 1.355), (-.66, .975)], back=[(.62, 1.10), (.49, 1.355), (-.49, 1.355), (-.62, 1.10)],
    doors=[([(.90, .30), (.90, .82), (.72, .945), (.06, 1.355), (-.255, 1.365), (-.255, .30)], [.06, .06, .06, .12, .03, .05]), ([(-.265, .30), (-.265, 1.365), (-.86, 1.325), (-1.24, 1.06), (-1.05, .74), (-.88, .52), (-.88, .30)], [.03, .03, .1, .08, .15, .1, .05])],
    bonnet=[(1.86, .60), (1.86, -.60), (1.07, -.70), (1.07, .70)], boot=[[(.60, .62), (.62, 1.09), (-.62, 1.09), (-.60, .62)]], bootx=-1.72,
    head=dict(x=1.45, poly=[(.42, .62), (.80, .64), (.86, .735), (.70, .735), (.44, .675)], **{'in': [('head', [(.46, .632), (.60, .64), (.60, .685), (.47, .665)], .02), ('head', circle(.675, .688, .032, 20), .022), ('ind', [(.74, .65), (.80, .66), (.85, .725), (.76, .72)], .012)]}),
    rear=dict(x=1.65, poly=[(.42, .84), (.88, .80), (.88, .97), (.42, .955)], **{'in': [('brake', [(.64, .895), (.87, .89), (.87, .96), (.64, .95)], .012), ('tail', [(.45, .893), (.60, .890), (.60, .945), (.45, .94)], .012), ('rev', [(.45, .85), (.60, .842), (.60, .882), (.45, .886)], .012), ('ind', [(.64, .835), (.87, .815), (.87, .88), (.64, .885)], .012)]}), high=rect(-.13, 1.335, .13, 1.348),
    grille=[([(-.36, .55), (.36, .55), (.38, .665), (-.38, .665)], 4, .035), ([(-.55, .24), (.55, .24), (.48, .34), (-.48, .34)], 3, .05)], mirror=(.70, .97), handles=[(-.13, .80), (-.95, .835)], hm='Chrome', surround='Chrome', pf=.45, pr=.52,
    plates=[('y', fillet(rect(-.90, .10, .90, .245), .02), 'Trim', .006, .014, -2, 2), ('x', fillet(rect(-.60, .10, .60, .27), .04), 'Trim', .006, .014, -4, -1.8), ('y', rect(-.305, 1.0, -.21, 1.31), 'TrimGloss', .001, .012, -2, 2), ('x', rect(-.33, .77, .33, .795), 'Chrome', .006, .012, -4, -1.8)], dash=(.88, .85), seat=.0, bench=-.82)
CARS['estate_boxy'] = dict(trimx=.044, paint=(.46, .43, .33), L=4.2, W=1.68, H=1.42, zb=.20, roof=.605, drip=.035, fr=[0, .45, .88, 1], bl=.965, sh=.995, ins=.03, zs=lambda x: .80, zl=lambda x: .885, cr={3: .8, 5: .75, 0: .7, 4: .3}, r=.295, tw=.165, rim=.185, ws='cover', xf=1.27, xr=-1.20, mid=-.3,
    nose=[(.15, 2.04), (.36, 2.10), (.50, 2.10), (.54, 2.05), (.82, 2.03)], tail=[(.15, -2.04), (.36, -2.10), (.50, -2.10), (.54, -2.06), (.9, -2.05), (1.4, -1.86)],
    st=[(1.98, .80, 0, .95, .04, .03), (1.78, .835, 0, .985, .03), (1.40, .865, 0, 1, .02), (.92, .90, 0, 1, .04), (.58, 1.16, .55, 1, .05), (.28, 1.37, 1, 1, .04), (-.30, 1.42, 1, 1, .01), (-.90, 1.425, 1, 1, 0), (-1.50, 1.41, 1, 1, 0), (-1.74, 1.40, 1, .995, 0), (-1.86, 1.385, 1, .975, .02, .03)],
    cabin=(-1.88, .95), side=[([(.565, .923), (-.217, .923), (-.217, 1.312), (.215, 1.296)], .025, 'Glass'), ([(-.29, .92), (-1.02, .92), (-1.02, 1.325), (-.29, 1.325)], .025, 'Glass'), ([(-1.10, .922), (-1.765, .926), (-1.665, 1.303), (-1.10, 1.322)], .025, 'Glass')],
    front=[(.645, .955), (.535, 1.292), (-.535, 1.292), (-.645, .955)], back=[(.63, .957), (.54, 1.315), (-.54, 1.315), (-.63, .957)],
    doors=[([(.84, .30), (.84, .86), (.70, .90), (.30, 1.345), (-.25, 1.365), (-.25, .30)], [.04, .03, .03, .05, .02, .03]), ([(-.258, .30), (-.258, 1.365), (-1.055, 1.365), (-1.055, .86), (-.86, .62), (-.84, .30)], [.02, .02, .03, .08, .1, .04])],
    bonnet=[(1.95, .71), (1.95, -.71), (.99, -.72), (.99, .72)], boot=[[(.70, .58), (.70, .92), (.60, 1.355), (-.60, 1.355), (-.70, .92), (-.70, .58)]], bootx=-1.75,
    head=dict(x=1.85, r=.012, depth=.035, poly=[(.445, .592), (.792, .592), (.792, .742), (.445, .742)], **{'in': [('head', fillet(rect(.46, .604, .68, .73), .015), .016), ('ind', rect(.70, .604, .784, .73), .012)]}),
    rear=dict(x=1.9, r=.01, depth=.03, poly=[(.60, .60), (.81, .60), (.81, .90), (.60, .90)], **{'in': [('ind', rect(.615, .815, .80, .885), .008), ('brake', rect(.615, .715, .80, .80), .008), ('tail', rect(.615, .655, .80, .705), .008), ('rev', rect(.615, .61, .80, .645), .008)]}),
    grille=[([(-.41, .59), (.41, .59), (.41, .735), (-.41, .735)], 6, .03)], mirror=(.60, .93), ms=(.08, .17, .105), handles=[(-.12, .775), (-.90, .775)], hm='Trim', surround='Trim', pf=.445, pr=.66, po=.022,
    plates=[('x', fillet(rect(-1, .37, 1, .52), .015), 'Trim', .022, .035, 1.72, 4), ('x', fillet(rect(-1, .37, 1, .52), .015), 'Trim', .022, .035, -4, -1.78), ('y', rect(-.82, .53, .86, .565), 'Trim', .010, .016, -2, 2), ('y', rect(1.66, .53, 1.95, .565), 'Trim', .010, .016, -2, 2), ('y', rect(-1.95, .53, -1.58, .565), 'Trim', .010, .016, -2, 2)], dash=(.78, .80), seat=.0, sz=.47, bench=-.80,
    extra=lambda S: [q for y in (.56, -.56) for q in [rail(S, y, .02, -1.60)]])
CARS['suv'] = dict(paint=(.50, .51, .52), L=4.2, W=1.78, H=1.66, zb=.23, roof=.60, drip=.05, zs=lambda x: .945 - .02 * x, zl=lambda x: 1.07 - .025 * x, cr={3: .5, 5: .3, 0: .5}, r=.345, tw=.215, rim=.225, ws='five', gap=.05, clad='Trim', cw=.06, floor=.36, xf=1.27, xr=-1.27, mid=-.3,
    nose=[(.18, 2.0), (.34, 2.08), (.6, 2.10), (.85, 2.08), (.98, 2.02)], tail=[(.18, -2.0), (.38, -2.09), (.62, -2.10), (.95, -2.06), (1.12, -2.0), (1.6, -1.80)],
    st=[(1.97, .955, 0, .88, .15, .05), (1.75, 1.02, 0, .95, .08), (1.38, 1.055, 0, .99, .05), (1.0, 1.095, 0, 1, .08), (.60, 1.365, .5, 1, .10), (.22, 1.575, 1, 1, .07), (-.35, 1.64, 1, 1, .02), (-.95, 1.64, 1, 1, 0), (-1.42, 1.615, 1, .99, 0), (-1.70, 1.59, 1, .975, -.02), (-1.83, 1.56, 1, .93, .08, .05)],
    cabin=(-1.84, 1.02), side=[([(.62, 1.115), (-.215, 1.125), (-.215, 1.50), (.20, 1.485)], [.03, .03, .03, .07], 'Glass'), ([(-.30, 1.125), (-1.06, 1.14), (-1.06, 1.49), (-.30, 1.50)], .035, 'PrivacyGlass'), ([(-1.14, 1.145), (-1.56, 1.19), (-1.52, 1.44), (-1.14, 1.485)], [.03, .08, .08, .03], 'PrivacyGlass')],
    front=[(.68, 1.145), (.53, 1.525), (-.53, 1.525), (-.68, 1.145)], back=[(.62, 1.17), (.51, 1.49), (-.51, 1.49), (-.62, 1.17)],
    doors=[([(.86, .36), (.86, .98), (.72, 1.09), (.19, 1.535), (-.255, 1.55), (-.255, .36)], [.06, .06, .06, .1, .03, .05]), ([(-.265, .36), (-.265, 1.55), (-1.10, 1.535), (-1.10, 1.0), (-.92, .74), (-.86, .36)], [.03, .03, .04, .1, .15, .05])],
    bonnet=[(1.90, .66), (1.90, -.66), (1.05, -.72), (1.05, .72)], boot=[[(.68, .66), (.68, 1.13), (.57, 1.53), (-.57, 1.53), (-.68, 1.13), (-.68, .66)]], bootx=-1.70,
    head=dict(x=1.55, poly=[(.46, .80), (.86, .79), (.86, .90), (.48, .90)], **{'in': [('head', rect(.50, .855, .85, .885), .012), ('head', circle(.58, .826, .021, 18), .02), ('head', circle(.65, .826, .021, 18), .02), ('ind', rect(.72, .81, .85, .842), .012)]}),
    rear=dict(x=1.65, poly=[(.50, .92), (.88, .90), (.88, 1.10), (.70, 1.09), (.50, 1.03)], **{'in': [('brake', [(.70, 1.0), (.87, 1.0), (.87, 1.075), (.72, 1.07)], .012), ('tail', [(.53, .97), (.87, .96), (.87, .99), (.53, 1.0)], .012), ('ind', [(.68, .921), (.87, .915), (.87, .95), (.68, .953)], .012), ('rev', [(.53, .927), (.66, .923), (.66, .953), (.53, .957)], .012)]}), high=rect(-.16, 1.555, .16, 1.57),
    grille=[([(-.42, .68), (.42, .68), (.43, .88), (-.43, .88)], 5, .035), ([(-.56, .34), (.56, .34), (.50, .46), (-.50, .46)], 3, .05)], mirror=(.70, 1.145), ms=(.13, .20, .15), handles=[(-.13, .945), (-.97, .96)], pf=.56, pr=.80,
    plates=[('y', fillet(rect(-.90, .10, .90, .41), .02), 'Trim', .010, .018, -2, 2), ('x', fillet(rect(-1, .10, 1, .50), .05), 'Trim', .008, .016, -4, -1.62), ('x', fillet(rect(-1, .10, 1, .33), .04), 'Trim', .008, .016, 1.62, 4), ('x', rect(-.45, .26, .45, .34), 'Chrome', .014, .02, 1.7, 4), ('x', rect(-.45, .28, .45, .37), 'Chrome', .014, .02, -4, -1.7), ('y', rect(-.305, 1.13, -.21, 1.49), 'TrimGloss', .001, .012, -2, 2)], dash=(.90, 1.0), seat=.04, sz=.62, bench=-.84,
    extra=lambda S: [rail(S, y, .06, -1.46) for y in (.56, -.56)] + [spoiler(S, -1.62, .25, 1.04), aerial(S, -1.45)])
def rail(S, y, a, b): h = lambda x, d: (x, y, S.top(x, y) + d, .013, .013); return tube([h(a, -.01), h(a - .07, .035), h(lerp(a, b, .35), .042), h(lerp(a, b, .7), .042), h(b + .07, .035), h(b, -.01)], 'Trim', 8, 4)
def aerial(S, x): z = S.top(x); return tube([(x + .06, 0, z - .012, .022, .014), (x, 0, z + .012, .016, .016), (x - .08, 0, z + .045, .008, .010), (x - .14, 0, z + .058, .003, .003)], 'Trim', 8, 3)
def spoiler(S, x, l, w): z0, z1 = S.top(x), S.top(x - l * .6); a = math.atan2(z0 - z1, l * .6) * .8; return rbox((x - l / 2, 0, z0 + .002 - l / 2 * math.sin(a)), (l, w, .04), .016, 'CarPaint', RY(-math.degrees(a)), 3)
def taxi_extra(S):
    z = S.top(-.32); w = .055; x0 = -.88; sq = [prism(rect(x0 + i * w + .001, .665 + j * w + .001, x0 + (i + 1) * w - .001, .665 + (j + 1) * w - .001), 'y', -2, 2) for i in range(32) for j in (0, 1) if (i + j) % 2 == 0]
    return [S.piece(join(sq), 'TaxiChecker', out=.0012, thick=.006), rbox((-.32, 0, z + .006), (.20, .44, .035), .012, 'Trim'), tube([(-.32, -.20, z + .078, .062, .056), (-.32, -.17, z + .080, .068, .064), (-.32, .17, z + .080, .068, .064), (-.32, .20, z + .078, .062, .056)], 'TaxiSignEmissive', 20, 3, 4), aerial(S, -.95)]
def stretch(c, L, W, s):  # longer saloon: same family, different proportions and face
    d = dict(c); kx = L / c['L']; ky = W / c['W']; X = lambda x: x * kx; px = lambda p: [(X(a), b) for a, b in p]; py = lambda p: [(a * ky, b) for a, b in p]
    d.update(L=L, W=W, st=[(X(q[0]), *q[1:]) for q in c['st']], nose=[(z, X(x)) for z, x in c['nose']], tail=[(z, X(x)) for z, x in c['tail']], cabin=tuple(X(x) for x in c['cabin']), side=[(px(p), r, m) for p, r, m in c['side']], doors=[(px(p), r) for p, r in c['doors']], bonnet=[(X(a), b * ky) for a, b in c['bonnet']], boot=[py(p) for p in c['boot']], bootx=X(c['bootx']), front=py(c['front']), back=py(c['back']), xf=X(c['xf']), xr=X(c['xr']), mirror=(X(c['mirror'][0]), c['mirror'][1]), handles=[(X(a), b) for a, b in c['handles']], dash=(X(c['dash'][0]), c['dash'][1]), bench=X(c['bench']), zs=lambda x: c['zs'](x / kx), zl=lambda x: c['zl'](x / kx))
    for k in ('head', 'rear'): d[k] = dict(c[k], x=X(c[k]['x']), poly=py(c[k]['poly'])); d[k]['in'] = [(a, py(p), z) for a, p, z in c[k]['in']]
    d['plates'] = [(ax, px(p) if ax == 'y' else py(p), m, o, t, lo * kx, hi * kx) for ax, p, m, o, t, lo, hi in c['plates']]; d.update(s); return d
CARS['taxi'] = stretch(CARS['saloon'], 4.5, 1.82, dict(paint=(.80, .46, .012), H=1.46, r=.335, ws='ten', surround='TrimGloss', hm='CarPaint', extra=taxi_extra))
CARS['taxi']['pf'] = .50
CARS['taxi']['grille'] = [([(-.44, .615), (.44, .615), (.42, .665), (-.42, .665)], 2, .03), ([(-.42, .24), (.42, .24), (.50, .39), (-.50, .39)], 5, .05)]
CARS['van'] = dict(trimx=.04, paint=(.68, .69, .69), L=5.4, W=2.0, H=2.35, zb=.24, roof=.83, drip=.10, fr=[0, .45, .85, 1], bl=.985, sh=1.0, r1=.22, r2=.6, zs=lambda x: 1.02 if x < 1.2 else 1.02, zl=lambda x: 1.22, cr={3: .3, 5: .3, 0: .5}, r=.345, tw=.225, rim=.215, ws='cover', gap=.055, floor=.42, xf=1.78, xr=-1.62, mid=1.0,
    nose=[(.18, 2.60), (.36, 2.69), (.6, 2.70), (.85, 2.66), (1.04, 2.56)], tail=[(.18, -2.66), (.4, -2.70), (.7, -2.69), (1.5, -2.68), (2.3, -2.64)],
    st=[(2.48, 1.02, 0, .87, .22, .04), (2.26, 1.12, 0, .95, .13), (2.02, 1.20, 0, .985, .10), (1.80, 1.30, .03, 1, .12), (1.36, 1.76, .5, 1, .14), (.92, 2.18, 1, 1, .10), (.45, 2.315, 1, 1, .03), (-.3, 2.35, 1, 1, 0), (-1.2, 2.35, 1, 1, 0), (-2.1, 2.34, 1, 1, 0), (-2.42, 2.33, 1, 1, 0), (-2.58, 2.30, 1, .985, .03, .03)],
    cabin=(.10, 1.88), side=[([(1.44, 1.285), (.52, 1.285), (.52, 1.90), (.98, 1.90)], [.04, .05, .05, .08], 'Glass')],
    front=[(.80, 1.355), (.67, 2.08), (-.67, 2.08), (-.80, 1.355)], back=None,
    doors=[([(1.33, .42), (1.33, .98), (1.52, 1.20), (.96, 1.99), (.43, 2.0), (.43, .42)], [.06, .15, .05, .1, .05, .05]), ([(.32, .46), (.32, 2.03), (-.98, 2.05), (-.98, .46)], .06)],
    bonnet=[(2.46, .68), (2.46, -.68), (1.93, -.82), (1.93, .82)], boot=[[(.004, .50), (.80, .50), (.80, 1.4), (.77, 2.16), (.004, 2.16)], [(-.80, .50), (-.004, .50), (-.004, 2.16), (-.77, 2.16), (-.80, 1.4)]], bootx=-2.3,
    head=dict(x=2.05, poly=[(.56, .82), (.93, .84), (.98, 1.05), (.80, 1.05), (.58, .93)], **{'in': [('head', circle(.70, .895, .042, 22), .024), ('head', circle(.82, .945, .042, 22), .024), ('ind', [(.885, .86), (.93, .87), (.97, 1.03), (.90, 1.02)], .012)]}),
    rear=dict(x=2.45, depth=.03, poly=[(.875, .95), (1.02, .95), (1.02, 1.42), (.875, 1.42)], **{'in': [('ind', rect(.885, 1.29, 1.02, 1.40), .008), ('brake', rect(.885, 1.14, 1.02, 1.27), .008), ('tail', rect(.885, 1.05, 1.02, 1.12), .008), ('rev', rect(.885, .965, 1.02, 1.03), .008)]}), high=rect(-.15, 2.20, .15, 2.218),
    grille=[([(-.46, .74), (.46, .74), (.48, .88), (-.48, .88)], 4, .04), ([(-.60, .34), (.60, .34), (.56, .48), (-.56, .48)], 3, .05)], mirror=(1.40, 1.33), ms=(.13, .20, .30), handles=[(.58, 1.12), (.20, 1.12)], hm='Trim', surround='TrimGloss', pf=.60, pr=.62,
    plates=[('y', rect(-1.16, .62, 1.26, .72), 'Trim', .012, .02, -2, 2), ('x', fillet(rect(-1.1, .10, 1.1, .56), .04), 'Trim', .010, .018, 2.18, 4), ('x', fillet(rect(-1.1, .10, 1.1, .46), .04), 'Trim', .03, .04, -4, -2.3), ('y', rect(-2.5, 1.345, -.95, 1.365), 'Trim', .008, .012, -2, 2)], dash=(1.62, 1.18), seat=.66, sz=.84, extra=lambda S: [S.piece(prism(fillet(rect(-2.32, 1.42, -1.06, 1.98), .07), 'y', -2, 2), 'CarPaint', out=-.004, thick=.004)] if 0 else [])
# ---------- 12 m low-floor bus ----------
def bus():
    c = dict(L=12, W=2.5, zb=.27, roof=1.135, drip=.13, fr=[0, .5, .9, 1], bl=1, sh=1, r1=.12, r2=.5, zs=lambda x: .95, zl=lambda x: 1.9, cr={5: .2, 0: .5}, ins=.10,
        nose=[(.2, 5.93), (.5, 6.0), (1.1, 6.0), (2.2, 5.93), (2.95, 5.80)], tail=[(.2, -5.95), (.6, -6.0), (1.4, -6.0), (2.4, -5.97), (3.0, -5.90)],
        st=[(5.6, 2.93, 1, .985, .22, .03), (5.35, 2.95, 1, 1, .04)] + [(x, 2.96, 1, 1, 0) for x in (4.4, 2.0, -.8, -3.6, -5.4)] + [(-5.80, 2.95, 1, .99, .08, .03)])
    S = Shell(car_cage(c), fit=(12, 2.5, 2.98)); W = 1.25; xf, xr, r = 3.30, -2.65, .478; ra = .56; za = r + .02; T, G, X = [], [], []; body = bpy.data.objects.new('BodyTmp', None)
    zt = za + ra + .05; cab = [(-5.6, 1.12), (xr - .68, 1.12), (xr - .68, zt), (xr + .68, zt), (xr + .68, .36), (xf - .68, .36), (xf - .68, zt), (xf + .68, zt), (xf + .68, .36), (5.86, .36), (5.86, 4), (-5.6, 4)]
    S.cut(boolean(S.inner(.05), prism(cab, 'y', -2, 2), 'INTERSECT'), m='Interior', keep=.08)
    for x in (xf, xr):
        for sg in (1, -1): lo, hi = sorted((sg * .55, sg * 2)); S.cut(prism(circle(x, za, ra), 'y', lo, hi), m='Underbody'); T.append(S.piece(prism(circle(x, za, ra + .035), 'y', lo + (.3 if sg > 0 else 0), hi - (0 if sg > 0 else .3), hole=circle(x, za, ra - .002)), 'Trim', out=.008, thick=.02))
    # doors on the kerb side (-Y): front, middle, rear
    DR = [(4.55, 5.55), (.15, 1.50), (-4.75, -3.55)]; z0, z1 = 1.02, 2.52
    def pane(p, ax, lo, hi, rr=.05, m='Glass'): q = fillet(p, rr); t = prism(q, ax, lo, hi); S.cut(t, m='Trim'); G.append(S.piece(t, m, out=-.004, sheet=True))
    # black glazing band, then real openings in it
    for sg in (1, -1): lo, hi = sorted((sg * .6, sg * 2)); T.append(S.piece(prism(fillet(rect(-5.70, .97, 5.62, 2.60), .08), 'y', lo, hi), 'TrimGloss', out=.0015, thick=.003, closed=True))
    band = T[-2:]; T = T[:-2]; edges = [5.50, 4.22, 2.82, 1.42, .02, -1.38, -2.78, -4.18, -5.58]
    tools = []
    for a, b in zip(edges, edges[1:]): tools.append((rect(b + .05, z0, a - .05, z1), .6, 2))
    segs = [(4.45, 1.60), (.05, -3.45), (-4.85, -5.60)]
    for a, b in segs:
        n = max(1, round((a - b) / 1.42)); w = (a - b) / n
        for i in range(n): tools.append((rect(a - (i + 1) * w + .05, z0, a - i * w - .05, z1), -2, -.6))
    for a, b in DR:
        m = (a + b) / 2
        for q0, q1 in ((a, m - .012), (m + .012, b)): tools.append((rect(q0 + .055, .46, q1 - .055, 2.44), -2, -.6))
    cutall = join([prism(fillet(p, .05), 'y', lo, hi) for p, lo, hi in tools]); S.cut(cutall, m='Trim', keep=.75); G.append(S.piece(cutall, 'Glass', out=-.004, sheet=True)); T += [drop(boolean(b, recolour(cutall, 'Trim'))) for b in band]
    dp = []
    for a, b in DR: S.cut(ring(fillet(rect(a, .34, b, 2.54), .04), .014, 'y', -2, -.6), .02, 'Rubber'); S.cut(prism(rect((a + b) / 2 - .008, .34, (a + b) / 2 + .008, 2.54), 'y', -2, -.6), .02, 'Rubber')
    for x in (xf - .75, xf + .75, xr - .75, xr + .75, -5.2): S.cut(prism(rect(x - .003, .28, x + .003, .95), 'y', -2, 2), .012, 'Rubber')
    ws = [(1.10, 1.06), (1.09, 2.32), (-1.09, 2.32), (-1.10, 1.06)]; T.append(S.piece(prism(fillet([(1.24, .98), (1.24, 2.90), (-1.24, 2.90), (-1.24, .98)], .12), 'x', 5.45, 7, hole=None), 'TrimGloss', out=.002, thick=.004, closed=True)); fb = T.pop(); t = prism(fillet(ws, .12), 'x', 5.0, 7); S.cut(t, m='Trim'); G.append(S.piece(t, 'Glass', out=-.004, sheet=True)); T.append(drop(boolean(fb, recolour(t, 'Trim'))))
    T.append(S.piece(prism(fillet(rect(-.85, 2.45, .85, 2.76), .03), 'x', 5, 7), 'DisplayDark', out=.006, thick=.01)); led = [prism(rect(-.72 + i * .06, 2.50 + j * .044, -.72 + i * .06 + .034, 2.50 + j * .044 + .022), 'x', 5, 7) for i in range(24) for j in range(5) if (i // 2 + j) % 3 == 0]; T.append(S.piece(join(led), 'BusDisplayEmissive', out=.008, thick=.008))
    t = prism(fillet(rect(-.95, 1.62, .95, 2.45), .10), 'x', -7, -5.5); S.cut(t, m='Trim'); G.append(S.piece(t, 'PrivacyGlass', out=-.004, sheet=True)); S.cut(ring(fillet(rect(-.95, .55, .95, 1.50), .05), .012, 'x', -7, -5.5), .015, 'Rubber')
    T.append(S.piece(join([prism(rect(-.75, z, .75, z + .025), 'x', -7, -5.5) for z in (.95, 1.02, 1.09, 1.16, 1.23, 1.30)]), 'Trim', out=.008, thick=.012)); T.append(S.piece(prism(rect(-1.3, .2, 1.3, .44), 'x', 5.3, 7), 'Trim', out=.006, thick=.02)); T.append(S.piece(prism(rect(-1.3, .2, 1.3, .46), 'x', -7, -5.4), 'Trim', out=.006, thick=.02))
    lc = dict(head=dict(x=5.45, poly=[(.72, .56), (1.20, .58), (1.22, .80), (.74, .74)], r=.04, **{'in': [('head', circle(.84, .655, .05, 22), .02), ('head', circle(.97, .675, .05, 22), .02), ('ind', [(1.06, .60), (1.18, .61), (1.20, .77), (1.07, .75)], .012)]}),
        rear=dict(x=5.6, r=.03, poly=rect(1.02, .62, 1.20, 1.46), **{'in': [('ind', circle(1.11, 1.35, .07, 24), .010), ('brake', circle(1.11, 1.17, .07, 24), .010), ('tail', circle(1.11, .99, .07, 24), .010), ('rev', circle(1.11, .81, .07, 24), .010)]}), high=rect(-.3, 2.62, .3, 2.65))
    L = lamps(S, lc, body)
    for i, x in enumerate((1.9, -.6, -4.3)): L['IndicatorLeftEmissive'].append(S.piece(prism(rect(x - .04, .70, x + .04, .73), 'y', .6, 2), 'IndicatorLeftEmissive', out=.008, thick=.012)); L['IndicatorRightEmissive'].append(S.piece(prism(rect(x - .04, .70, x + .04, .73), 'y', -2, -.6), 'IndicatorRightEmissive', out=.008, thick=.012))
    for n, nm in (('IndicatorLeftEmissive', 'Indicator_L'), ('IndicatorRightEmissive', 'Indicator_R')): add(nm, L[n], S, parent=body)
    # mirrors on arms ahead of the screen pillars, roof pods, plates, wipers
    for sg in (1, -1): T += [tube([(5.62, sg * 1.10, 2.72, .02, .02), (5.90, sg * 1.20, 2.74, .02, .02), (6.03, sg * 1.27, 2.66, .02, .02), (6.03, sg * 1.28, 2.50, .02, .02)], 'Trim', 8, 5), rbox((6.02, sg * 1.29, 2.30), (.11, .24, .42), .045, 'Trim', RZ(sg * 12), 3), rbox((5.963, sg * 1.283, 2.30), (.008, .20, .36), .003, 'MirrorGlass', RZ(sg * 12), 1)]
    T += [rbox((2.6, 0, 3.05), (2.3, 1.75, .24), .09, 'CarPaint', seg=3), rbox((-1.9, 0, 3.04), (2.6, 1.85, .22), .09, 'CarPaint', seg=3), rbox((-4.6, 0, 3.02), (1.3, 1.6, .18), .07, 'Trim', seg=3), rbox((.35, 0, 3.0), (.7, .7, .07), .03, 'Trim')]
    T += [rbox((2.6 + d, 0, 3.171), (.5, 1.2, .012), .004, 'Trim', seg=1) for d in (-.6, .6)]
    for e, z in ((1, .50), (-1, .52)): h = S.hit((e * 8, 0, z), (-e, 0, 0)); T += [rbox((h.x + e * .008, 0, z), (.014, .52, .112), .004, 'NumberPlate', seg=1), rbox((h.x + e * .002, 0, z), (.018, .545, .135), .005, 'Trim', seg=1)]
    for a, b in (((1.0, 1.10), (.08, 1.16)), ((-.02, 1.10), (-.94, 1.16))): T.append(S.slab(prism([a, b, (b[0], b[1] + .022), (a[0], a[1] + .022)], 'x', 5, 7), 'Trim', out=.02, thick=.018))
    # cabin: seats, poles, driver's desk
    for sg in (1, -1):
        for x in ((2.2, 1.45, .7, -.05, -.8, -1.55) if sg > 0 else (2.2, -.7, -1.55)):
            for y in (.98, .54): X += [rbox((x, sg * y, .80), (.42, .40, .07), .03, 'BusSeat', None, 1), rbox((x - .21, sg * y, 1.12), (.07, .40, .62), .03, 'BusSeat', RY(-8), 1), rbox((x, sg * y, .57), (.08, .06, .42), .01, 'Trim', seg=1)]
        for x in (-3.0, -4.0, -4.9):
            if sg < 0 and x == -4.0: continue
            for y in (.98, .54): X += [rbox((x, sg * y, 1.42), (.42, .40, .07), .03, 'BusSeat', None, 1), rbox((x - .21, sg * y, 1.72), (.07, .40, .60), .03, 'BusSeat', RY(-8), 1), rbox((x, sg * y, 1.27), (.3, .3, .28), .01, 'Trim', seg=1)]
        X.append(tube([(-5.2, sg * .33, 2.42, .016, .016), (4.3, sg * .33, 2.42, .016, .016)], 'BusPole', 8, 1))
    for x in (4.3, 1.75, -.05, -3.35): X += [tube([(x, y, .36 if x > -3 else 1.12, .016, .016), (x, y, 2.86, .016, .016)], 'BusPole', 8, 1) for y in (.33, -.33)]
    X += [rbox((5.42, .30, .98), (.42, 1.5, .26), .08, 'Interior'), rbox((4.28, .72, 1.25), (.04, .92, 1.75), .015, 'Interior', seg=1)] + seat(4.72, .66, .92)
    ob = add('Body', [S.out] + T, S)
    for o in bpy.context.scene.objects:
        if o.parent == body: o.parent = ob
    bpy.data.objects.remove(body); add('Glass', G, S, parent=ob); add('Interior', X, parent=ob); steering((5.13, .66, 1.24), -58, ob, .22)
    b = 4.59; z = .92; add('Driver', moved(join(person((b, 0, z + .14), (b - .05, 0, z + .44), (b - .06, 0, z + .69), (b - .03, 0, z + .82), (b - .05, .17, z + .58), (b + .15, .25, z + .36), (5.02, .19, 1.30), (b + .45, .1, z + .1), (b + .55, .1, z - .4), (b + .68, .1, z - .42))), (0, .66, 0)), parent=ob, ang=60, thin=.35)
    wheels({'F': (xf, r, .285, .288, 'truck'), 'R': (xr, r, .285, .288, 'truck')}, 2.5, .03, ob)
    for sg, sd in ((1, 'L'), (-1, 'R')):  # inner twin of the rear axle turns with the outer one
        o = bpy.data.objects['Wheel_R' + sd]; w = lathe([(.27, -.11), (.30, -.13), (.40, -.14), (.46, -.13), (r, -.10), (r, .10), (.46, .13), (.40, .14), (.30, .13), (.27, .11), (.24, 0)], 28, ['Tyre', 'RimDark'], [0] * 9 + [1]); inner = moved(w if sg > 0 else mirror(w), (0, -sg * .32, 0)); keep = o.data.copy(); loc = o.location.copy(); bpy.data.objects.remove(o); q = add('Wheel_R' + sd, [keep, inner]); q.location = loc; q.parent = ob
    return ob
# ---------- scooter and rider ----------
def scooter():
    r = .232; xf, xr = .718, -.60; B = []
    def loft(path, m, e=2.4, n=16, k=5): B.append(tube(path, m, n, k, e))
    loft([(.50, 0, .30, .10, .03), (.44, 0, .42, .155, .045), (.375, 0, .62, .185, .055), (.315, 0, .82, .16, .055), (.285, 0, .93, .07, .045)], 'CarPaint', 2.6, 20)   # leg shield
    loft([(.585, 0, .50, .05, .02), (.505, 0, .64, .085, .05), (.42, 0, .80, .085, .05), (.355, 0, .92, .05, .03)], 'CarPaint', 2.2)              # front spine
    loft([(.48, 0, .295, .13, .03), (.25, 0, .275, .165, .035), (.02, 0, .275, .165, .035), (-.14, 0, .30, .15, .04)], 'CarPaint', 3.5, 16); B.append(rbox((.17, 0, .315), (.50, .27, .02), .008, 'Trim'))
    loft([(-.03, 0, .33, .13, .03), (-.10, 0, .48, .135, .06), (-.16, 0, .62, .13, .08), (-.24, 0, .70, .12, .07)], 'CarPaint', 3, 20)               # under-seat front
    loft([(-.12, 0, .62, .13, .09), (-.32, 0, .63, .165, .115), (-.56, 0, .655, .16, .10), (-.78, 0, .70, .11, .065), (-.90, 0, .735, .05, .03)], 'CarPaint', 2.5, 22)
    loft([(.03, 0, .745, .075, .02), (-.06, 0, .765, .125, .045), (-.28, 0, .775, .145, .05), (-.42, 0, .80, .145, .055), (-.62, 0, .825, .125, .05), (-.76, 0, .825, .07, .025)], 'Seat', 2.8, 18)
    for sg in (1, -1): B.append(tube([(-.52, sg * .15, .80, .012, .012), (-.74, sg * .15, .84, .012, .012), (-.87, sg * .10, .855, .012, .012), (-.90, 0, .86, .012, .012)], 'Trim', 8, 4))
    B += [rbox((-.42, .05, .36), (.42, .17, .19), .06, 'Underbody', RY(5), 3), rbox((-.58, .115, .25), (.30, .06, .16), .05, 'LampHousing', seg=3), tube([(-.25, -.09, .25, .02, .02), (-.42, -.14, .24, .02, .02), (-.52, -.165, .26, .045, .05), (-.84, -.17, .31, .045, .055), (-.87, -.17, .315, .03, .035)], 'LampHousing', 14, 4), rbox((-.66, -.21, .29), (.22, .012, .075), .005, 'Chrome', RY(9), 1)]
    for sg in (1, -1): B.append(tube([(-.62, sg * .115, .27, .016, .016), (-.52, sg * .125, .60, .016, .016)], 'Chrome', 8, 1)); B.append(tube([(-.625, sg * .115, .31, .027, .027), (-.555, sg * .122, .51, .027, .027)], 'Trim', 10, 8))
    def fender(x, z, R, a0, a1, w, m, k=12): S = [(x + R * math.cos(math.radians(lerp(a0, a1, i / k))), 0, z + R * math.sin(math.radians(lerp(a0, a1, i / k))), w * (1 - .35 * abs(2 * i / k - 1) ** 3), .012 + .018 * (1 - abs(2 * i / k - 1) ** 2)) for i in range(k + 1)]; return tube(S, m, 12, 1, 2.2)
    B += [fender(xr, r, .275, 95, 195, .072, 'Trim'), rbox((-.896, 0, .515), (.012, .19, .16), .004, 'NumberPlate', RY(14)), rbox((-.872, 0, .52), (.03, .21, .19), .008, 'Trim', RY(14))]
    tail = moved(tube([(-.855, -.075, .715, .024, .026), (-.90, -.045, .715, .024, .026), (-.915, 0, .715, .024, .026), (-.90, .045, .715, .024, .026), (-.855, .075, .715, .024, .026)], 'TaillightEmissive', 10, 3, 3)); brk = rbox((-.931, 0, .715), (.02, .075, .034), .008, 'BrakeLightEmissive')
    ob = add('Body', B); add('Lights_Tail', tail, parent=ob); add('Lights_Brake', brk, parent=ob)
    # everything that turns with the bars, pivoting on the steering head
    F = [fender(xf, r, .272, 25, 150, .07, 'CarPaint')]; hd = (.30, 0, .93)
    for sg in (1, -1): F += [tube([(xf, sg * .082, r, .018, .018), (.655, sg * .082, .42, .021, .021), (.60, sg * .07, .54, .021, .021)], 'Chrome', 10, 3)]
    F += [tube([(.60, -.08, .535, .025, .025), (.60, .08, .535, .025, .025)], 'Trim', 8, 1), tube([(.60, 0, .53, .022, .022), (.29, 0, .98, .022, .022)], 'Trim', 10, 1)]
    F += [tube([(.235, 0, 1.005, .075, .04), (.29, 0, 1.01, .115, .065), (.36, 0, .995, .105, .065), (.415, 0, .975, .06, .04)], 'CarPaint', 18, 5, 2.4), tube([(.232, -.055, 1.03, .03, .018), (.232, .055, 1.03, .03, .018)], 'DisplayDark', 10, 1, 3)]
    F += [tube([(.29, 0, 1.0, .013, .013), (.275, sg * .16, 1.02, .013, .013), (.225, sg * .325, 1.035, .013, .013)], 'Trim', 8, 5) for sg in (1, -1)] + [tube([(.247, sg * .235, 1.03, .019, .019), (.219, sg * .347, 1.036, .019, .019)], 'Rubber', 10, 2) for sg in (1, -1)] + [tube([(.29, sg * .20, 1.028, .006, .008), (.285, sg * .27, 1.03, .006, .008), (.262, sg * .335, 1.03, .005, .006)], 'Chrome', 6, 3) for sg in (1, -1)]
    for sg in (1, -1): F += [tube([(.268, sg * .185, 1.03, .006, .006), (.28, sg * .23, 1.13, .006, .006), (.275, sg * .27, 1.20, .006, .006)], 'Trim', 8, 4), rbox((.275, sg * .275, 1.235), (.035, .13, .085), .03, 'Trim', None, 3), rbox((.256, sg * .275, 1.235), (.006, .11, .068), .002, 'MirrorGlass', None, 1)]
    st = add('Steering', F, origin=hd, parent=ob)
    lamp = lathe([(.001, .012), (.03, .010), (.052, .002), (.056, -.02)], 24, 'HeadlightEmissive', face=1); lamp.transform(Matrix.Translation((.418, 0, .985)) @ RY(-12).to_4x4() @ Matrix.Rotation(math.radians(-90), 4, 'Z')); add('Lights_Head', moved(lamp, [-c for c in hd]), parent=st)
    for sg, nm, m in ((1, 'Indicator_L', 'IndicatorLeftEmissive'), (-1, 'Indicator_R', 'IndicatorRightEmissive')): add(nm, [rbox((-.86, sg * .095, .70), (.05, .035, .03), .012, m), rbox((.525, sg * .105, .72), (.045, .05, .032), .012, m, RY(30))], parent=ob)
    for nm, x, w in (('Wheel_F', xf, .10), ('Wheel_R', xr, .115)): o = add(nm, wheel(r, w, .152, 'five', 36, True)); o.location = (x, 0, r); o.parent = st if nm == 'Wheel_F' else ob
    bpy.data.objects['Wheel_F'].location = Vector((xf, 0, r)) - Vector(hd)
    hx = -.02; head = Vector((hx, 0, 1.585)); rd = person((-.27, 0, .915), (-.20, 0, 1.22), (-.10, 0, 1.46), head, (-.13, .185, 1.385), (.0, .30, 1.15), (.19, .29, 1.055), (.14, .125, .80), (.12, .115, .405), (.27, .12, .345), helmet=True)
    cage = bmesh.new(); bmesh.ops.create_cube(cage, size=2); cage = ([v.co.copy() for v in cage.verts], [[v.index for v in f.verts] for f in cage.faces], {}); H = Shell(cage, 'Helmet', fit=(.31, .25, .30 / 2)); D = Matrix.Translation(head + Vector((-.005, 0, .01)))
    for me in (H.me, H.ref, H.low, H.out): me.transform(D)
    H.rv = [v.co.copy() for v in H.ref.vertices]; H.bvh = BVHTree.FromPolygons(H.rv, H.rt); vz = head.z
    H.cut(prism(rect(-1, vz - .35, 1, vz - .105), 'y', -1, 1), m='Trim'); vis = fillet([(.17, vz - .035), (.17, vz + .062), (-.17, vz + .062), (-.17, vz - .035)], .02); vt = prism(vis, 'x', hx + .02, 1); H.cut(vt, .008, 'Trim')
    rd += [H.out, H.piece(vt, 'Visor', out=.002, thick=.006)]; add('Rider', rd, H, parent=ob, ang=50); return ob
# ---------- build, check, render ----------
NAMES = ['hatchback', 'saloon', 'estate_boxy', 'suv', 'van', 'taxi', 'bus', 'scooter']
def build(n):
    global PAINT
    bpy.ops.wm.read_factory_settings(use_empty=True); t = time.time(); PAINT = CARS[n]['paint'] if n in CARS else {'bus': (.62, .64, .66), 'scooter': (.03, .16, .17)}[n]; ob = bus() if n == 'bus' else scooter() if n == 'scooter' else car(CARS[n])
    ob.name = 'Body'; dg = bpy.context.evaluated_depsgraph_get(); dg.update(); tri = 0; lo, hi = Vector((9e9,) * 3), Vector((-9e9,) * 3); blo, bhi = lo.copy(), hi.copy()
    for o in bpy.context.scene.objects:
        o.data.calc_loop_triangles(); tri += len(o.data.loop_triangles)
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            for k in range(3): lo[k] = min(lo[k], w[k]); hi[k] = max(hi[k], w[k])
    fn = os.path.join(OUT, 'traffic_%s.glb' % n); os.makedirs(OUT, exist_ok=True); bpy.ops.export_scene.gltf(filepath=fn, export_format='GLB', export_yup=True, export_apply=False, export_animations=False)
    print('BUILT %-12s %6d tris  size %.2f x %.2f x %.2f  x[%.2f %.2f] z[%.3f] %.1f s  %.1f MB' % (n, tri, *(hi - lo), lo.x, hi.x, lo.z, time.time() - t, os.path.getsize(fn) / 1e6)); print('   ', ', '.join('%s:%d' % (o.name, len(o.data.loop_triangles)) for o in bpy.context.scene.objects))
def load(n, at, rz=0, paint=None):
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, 'traffic_%s.glb' % n)); new = [o for o in bpy.data.objects if o not in old]
    for o in new:
        if o.parent is None: o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(math.radians(rz), 4, 'Z') @ o.matrix_world
        if paint and o.type == 'MESH':
            for s in o.material_slots:
                if s.material and s.material.name.startswith('CarPaint'): s.material.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*paint, 1)
    return new
def aim(loc, to, lens): c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(c); c.location = loc; c.rotation_euler = (Vector(to) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); c.data.lens = lens; bpy.context.scene.camera = c; return c
def render(mode, out, names):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y = 1280, 720; sc.render.filepath = out; sc.render.image_settings.file_format = 'PNG'
    if mode == 'check':  # cheap solid-shaded contact sheet: side, front 3/4, rear 3/4 per vehicle
        sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'MATERIAL'; sc.display.shading.show_cavity = True; k = {'bus': 12.6, 'van': 6}.get(names[0], 5); 
        for i, n in enumerate(names):
            for j, a in enumerate((0, -52, 128)): load(n, Vector((j * k * 1.02, 0, -i * k * .45)), a) if 0 else None
        cam = aim((0, -30, 0), (0, 0, 0), 50); cam.data.type = 'ORTHO'; cam.location = (k, -30, -k * .3 * (len(names) - 1) + 1); cam.rotation_euler = (math.radians(90), 0, 0); cam.data.ortho_scale = k * 3.1
        for i, n in enumerate(names):
            for j, a in enumerate((0, -58, 125)):
                T = Matrix.Translation((j * k, 0, -i * k * .6)) @ (Matrix.Rotation(math.radians(14), 4, 'X') if j else Matrix()) @ Matrix.Rotation(math.radians(a), 4, 'Z')
                for o in load(n, Vector()): 
                    if o.parent is None: o.matrix_world = T @ o.matrix_world
        bpy.ops.render.render(write_still=True); return
    sc.render.engine = 'CYCLES'; p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = True
    cy = sc.cycles; cy.device = 'GPU'; cy.samples = 64; cy.use_denoising = True; cy.time_limit = 12; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = -1.15
    w = sc.world = bpy.data.worlds.new('w'); w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; sky = N.new('ShaderNodeTexSky'); sky.sky_type = 'NISHITA'; sky.sun_elevation = math.radians(24); sky.sun_rotation = math.radians(215); sky.sun_size = math.radians(3); sky.sun_intensity = .35; L.new(sky.outputs[0], N['Background'].inputs[0]); N['Background'].inputs[1].default_value = .32
    g = mesh([(-80, -80, 0), (80, -80, 0), (80, 80, 0), (-80, 80, 0)], [[0, 1, 2, 3]], 'Underbody'); g.materials.clear(); m = bpy.data.materials.new('ground'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF'].inputs; b['Base Color'].default_value = (.13, .13, .135, 1); b['Roughness'].default_value = .55; g.materials.append(m); sc.collection.objects.link(bpy.data.objects.new('ground', g))
    if mode == 'lineup':
        for n, x, y, a in (('bus', -1.5, 7.6, -28), ('van', -7.6, 3.6, -40), ('suv', 5.6, 3.3, -40), ('estate_boxy', -5.0, .6, -40), ('saloon', -.6, 1.5, -40), ('taxi', 2.6, -.6, -40), ('hatchback', -1.7, -2.2, -40), ('scooter', 4.6, -2.7, -40)): load(n, Vector((x, y, 0)), a)
        aim((1.5, -15.5, 3.6), (-.3, 2.2, .75), 38)
    elif mode == 'rear':  # tails and the kerb-side doors
        for n, x, y, a in (('bus', 2.5, 7.5, 150), ('van', -4.6, 2.2, 125), ('suv', -1.7, .2, 125), ('estate_boxy', 1.2, -.4, 125), ('saloon', 4.0, -.6, 125), ('scooter', -3.6, -2.6, 130)): load(n, Vector((x, y, 0)), a)
        aim((.2, -11, 2.6), (.1, 0, .9), 36)
    else:
        names = names or ['taxi', 'scooter', 'hatchback']; load(names[0], Vector((0, 0, 0)), -38)
        for n, x, y, a in zip(names[1:], (2.55, -3.9), (-.75, 2.3), (-62, 142)): load(n, Vector((x, y, 0)), a)
        aim((2.3, -6.3, 1.5), (.55, 0, .74), 36)
    bpy.ops.render.render(write_still=True)
if __name__ == '__main__':
    A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['build']
    if A[0] == 'build':
        for n in A[1:] or NAMES: build(n)
    else: out = A[2] if len(A) > 2 else os.path.join(REN, 'traffic_%s.png' % A[1]); render(A[1], out, A[3:])
