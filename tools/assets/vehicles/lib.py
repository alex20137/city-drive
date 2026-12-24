"""Generic street traffic for the driving sim: builds one GLB per vehicle, all geometry made here.

  Blender -b -P traffic.py -- build [name ...]            -> unreal/import/assets/traffic_<name>.glb
  Blender -b -P traffic.py -- render <lineup|close|rear|check> [out.png] [name ...]   (renders the exported GLBs)

1 unit = 1 m, Z up, front faces +X, left is +Y, origin on the ground at the footprint centre.
Method: a smooth subdivision shell per vehicle, then real cuts (arches, cabin, windows, lamp pockets, shut lines).
Panes, lamps and trim are pieces of that same shell, so they follow its curvature exactly.
Paint = material "CarPaint". Lamps = HeadlightEmissive, TaillightEmissive, BrakeLightEmissive,
IndicatorLeftEmissive, IndicatorRightEmissive. Wheels, SteeringWheel, Driver/Rider are separate objects."""
import bpy, bmesh, math, os, random, sys, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); UE = os.path.dirname(os.path.dirname(HERE))
OUT, REN = os.path.join(HERE, 'out'), os.path.join(HERE, 'shots'); TMP = os.path.join(HERE, 'baked'); os.makedirs(TMP, exist_ok=True)
lerp = lambda a, b, t: a + (b - a) * t
A = lambda *v: np.array(v, float)
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
# ---------- materials ----------
SPEC = {  # base colour, roughness, metallic, extras
    'CarPaint': ((.35, .36, .38), .32, .35, dict(coat=1)), 'Glass': ((.012, .016, .017), .03, 0, dict(alpha=.58)), 'PrivacyGlass': ((.006, .008, .009), .03, 0, dict(alpha=.86)),
    'LampLens': ((.02, .02, .022), .03, 0, dict(alpha=.10)), 'LampHousing': ((.10, .10, .11), .28, .7, {}), 'Trim': ((.018, .018, .019), .5, 0, {}), 'TrimGloss': ((.008, .008, .009), .12, 0, {}),
    'Rubber': ((.012, .012, .012), .75, 0, {}), 'Tyre': ((.022, .022, .023), .82, 0, {}), 'Rim': ((.42, .43, .45), .3, .9, {}), 'RimDark': ((.05, .05, .055), .45, .6, {}), 'BrakeDisc': ((.25, .24, .23), .4, .9, {}),
    'Chrome': ((.7, .7, .71), .12, 1, {}), 'Underbody': ((.012, .012, .013), .9, 0, {}), 'Interior': ((.022, .022, .024), .8, 0, {}), 'Seat': ((.04, .04, .045), .85, 0, {}), 'BusSeat': ((.03, .07, .16), .8, 0, {}), 'BusPole': ((.75, .5, .04), .35, 0, {}),
    'NumberPlate': ((.72, .72, .70), .4, 0, {}), 'MirrorGlass': ((.6, .62, .64), .03, 1, {}), 'Skin': ((.42, .25, .17), .55, 0, {}), 'Jacket': ((.035, .05, .085), .8, 0, {}), 'Trousers': ((.03, .032, .04), .85, 0, {}), 'Shoes': ((.02, .018, .016), .6, 0, {}), 'Hair': ((.02, .013, .009), .7, 0, {}),
    'Helmet': ((.55, .55, .54), .2, 0, dict(coat=1)), 'Visor': ((.006, .006, .008), .04, .2, {}), 'TaxiChecker': ((.012, .012, .012), .35, 0, {}), 'DisplayDark': ((.01, .01, .01), .15, 0, {}),
    'ReverseLamp': ((.7, .7, .7), .15, 0, {}), 'Checker': ((.012, .012, .012), .35, 0, {}), 'LensRed': ((.16, .004, .004), .03, 0, dict(alpha=.42)), 'LensSmoke': ((.02, .02, .022), .03, 0, dict(alpha=.35)), 'Dash': ((.03, .03, .032), .7, 0, {}),
    'Reflector': ((.62, .62, .63), .16, 1, {}), 'ReflexRed': ((.20, .006, .005), .16, 0, {}), 'SatinMetal': ((.34, .34, .35), .38, 1, {}), 'Headliner': ((.22, .215, .20), .9, 0, {}), 'Card': ((.03, .03, .032), .75, 0, {}), 'Belt': ((.03, .03, .032), .6, 0, {}),
    'Caliper': ((.16, .155, .15), .5, .7, {}), 'Rust': ((.10, .055, .032), .85, 0, {}), 'Tread': ((.022, .022, .023), .88, 0, {}), 'Silencer': ((.055, .05, .046), .6, .7, {}), 'Shirt': ((.42, .43, .45), .85, 0, {}), 'Glove': ((.018, .018, .02), .7, 0, {}), 'Bag': ((.05, .055, .05), .85, 0, {}), 'Sticker': ((.6, .6, .6), .4, 0, {}), 'BusBand': ((.03, .10, .24), .3, 0, {}),
    'GlassFront': ((.012, .016, .017), .03, 0, dict(alpha=.5)), 'GlassRear': ((.012, .016, .017), .03, 0, dict(alpha=.6)), 'LensRear': ((.02, .02, .022), .03, 0, dict(alpha=.1)), 'LensFront': ((.02, .02, .022), .03, 0, dict(alpha=.1)),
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
def folds(me): bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); t = BVHTree.FromBMesh(bm); n = sum(1 for a, b in t.overlap(t) if a < b and not set(bm.faces[a].verts) & set(bm.faces[b].verts)); bm.free(); return n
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
    def __init__(s, cage, m='CarPaint', fit=None, lev=2, sculpt=None, tris=9500):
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
        s.near = .02
        if sculpt:  # creases, bumper steps and recesses are pushed into a dense copy; the working shell is that copy with fewer triangles
            hi = sub(5); hi.transform(M); n = len(hi.vertices); P, N = np.empty(n * 3), np.empty(n * 3); hi.vertices.foreach_get('co', P); hi.vertices.foreach_get('normal', N); P, N = P.reshape(-1, 3), N.reshape(-1, 3); P = P + N * sculpt(P, N)[:, None]
            lo, up = P.min(0), P.max(0); P = (P - A((lo[0] + up[0]) / 2, 0, 0)) * A(fit[0] / (up[0] - lo[0]), fit[1] / (up[1] - lo[1]), fit[2] / up[2]); hi.vertices.foreach_set('co', P.ravel()); hi.update(); s.ref = hi
            for k in range(9):  # simplifying can fold flat parts over themselves, which later cuts cannot stand: try other targets until it does not
                def dc(o): q = o.modifiers.new('d', 'DECIMATE'); q.ratio = tris * (1 + .023 * k) / (2 * len(hi.polygons))
                me = modded(hi, dc); bad = folds(me)
                if not k or bad < s.bad: s.me, s.bad = me, bad
                if not bad: break
            s.near = .0065
            if s.bad: print('  WARN shell folds over itself in', s.bad, 'places')
        s.ref.calc_loop_triangles(); s.rv = [q.co.copy() for q in s.ref.vertices]; s.rn = [q.normal.copy() for q in s.ref.vertices]; s.rt = [tuple(t.vertices) for t in s.ref.loop_triangles]; s.bvh = BVHTree.FromPolygons(s.rv, s.rt); s.out = s.me.copy(); s.parts = {}
    def off(s, d, m='_cut', low=False):
        me = recolour(s.low if low else s.me, m); src = [q.normal.copy() for q in (s.low if low else s.me).vertices]
        for q, n in zip(me.vertices, src): q.co += n * d
        return me
    def inner(s, d):  # the shell scaled inwards by d: unlike an offset it can never fold over itself at tight corners
        hi = [max(q.co[i] for q in s.low.vertices) for i in range(3)]; me = recolour(s.low, '_cut'); me.transform(Matrix.Diagonal((*[(h - d) / h for h in hi], 1))); return me
    def solid(s, tool, outer, inner, m, m_in='_cut', m_side='_cut'):
        """Closed slab of the skin near the tool, between two layers. A layer is a distance along the normal or a shift. Small, so booleans on it are quick."""
        if not hasattr(s, 'co'):
            n = len(s.me.vertices); s.co, s.no = np.empty(n * 3), np.empty(n * 3); s.me.vertices.foreach_get('co', s.co); s.me.vertices.foreach_get('normal', s.no); s.co, s.no = s.co.reshape(-1, 3), s.no.reshape(-1, 3); s.fv = [tuple(p.vertices) for p in s.me.polygons]; s.flo, s.fhi = np.array([s.co[list(f)].min(0) for f in s.fv]), np.array([s.co[list(f)].max(0) for f in s.fv])
        t = np.empty(len(tool.vertices) * 3); tool.vertices.foreach_get('co', t); t = t.reshape(-1, 3); far = lambda q: abs(q) if np.ndim(q) == 0 else np.abs(np.array(q)).max(); g = .02 + max(far(outer), far(inner)); lo, hi = t.min(0) - g, t.max(0) + g; F = [s.fv[i] for i in np.nonzero(((s.fhi > lo) & (s.flo < hi)).all(1))[0]]
        if not F: return mesh([(0, 0, 50), (.1, 0, 50), (0, .1, 50), (0, 0, 50.1)], [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)], m)
        u = sorted({v for f in F for v in f}); ix = {v: k for k, v in enumerate(u)}; n = len(u); lay = lambda q: s.co[u] + (s.no[u] * q if np.ndim(q) == 0 else np.array(q, float)); E = {}
        for f in F:
            for a, b in zip(f, f[1:] + f[:1]): E[(a, b)] = 1
        rim = [(a, b) for a, b in E if (b, a) not in E]; f = [[ix[v] for v in q] for q in F] + [[n + ix[v] for v in reversed(q)] for q in F] + [[ix[b], ix[a], n + ix[a], n + ix[b]] for a, b in rim]; names = [m] + [q for q in dict.fromkeys((m_in, m_side)) if q != m]
        me = bpy.data.meshes.new('s'); me.from_pydata([tuple(p) for p in np.concatenate([lay(outer), lay(inner)])], [], f); [me.materials.append(mat(q)) for q in names]; me.polygons.foreach_set('material_index', [0] * len(F) + [names.index(m_in)] * len(F) + [names.index(m_side)] * len(rim)); return me
    def cut(s, tool, depth=None, m='Trim', shift=None, keep=.9):  # depth or shift: leave everything deeper than this alone
        whole = recolour(tool, m); v0 = volume(s.out); nudge = lambda me, k: moved(me, [j * k * 2.3e-4 for j in (1, .31, .57)]) if k else me
        ok = lambda v: keep * v0 < v < v0 * (1 - 2e-6); best = None
        for k in range(8):  # exact booleans can still fail on near-coplanar input: check the result, nudge, try again
            tool = nudge(whole, k)
            if depth or shift:
                tool = boolean(s.solid(tool, (.02, .007, .011, .004, .015, .0025, .009, .03)[k], shift or -depth * (1 + .04 * k), m, m, m), tool, 'INTERSECT', self_=k % 2 == 1)
                if (not len(tool.polygons) or open_edges(tool)) and k < 7: continue
            r = boolean(s.out, tool, self_=k == 7); v1 = volume(r)
            if ok(v1) and open_edges(r) == 0: s.out = tidy(r); return
            if ok(v1): best = r
        print('  WARN cut not clean:', m, [tuple(round(c, 2) for c in f([q.co for q in whole.vertices])) for f in (lambda q: map(min, zip(*q)), lambda q: map(max, zip(*q)))], 'volume %.3f -> %.3f' % (v0, v1), 'open edges', open_edges(r))
        if best: s.out = best
    def piece(s, tool, m, out=.002, thick=.006, shift=None, sheet=False, closed=False):  # a slab of the shell inside the tool
        flat = recolour(tool, '_cut' if sheet else m); best = None
        for k in range(7):
            th = thick * (1 + .05 * k); deep = [c + math.copysign(th, c) if abs(c) > 1e-6 else 0 for c in shift] if shift else out - th
            r = boolean(s.solid(tool, shift or out + 4e-5 * k, deep, m), moved(flat, [j * k * 2.3e-4 for j in (1, .31, .57)]) if k else flat, 'INTERSECT', self_=k == 6)
            if len(r.polygons) and open_edges(r) == 0: break
            if len(r.polygons) and (best is None or len(r.polygons) > len(best.polygons)): best = r
        else: r = best or r
        if closed: return r
        r = drop(r)
        if not len(r.polygons): print('  WARN empty piece', m, [round(min(v.co[i] for v in tool.vertices), 2) for i in range(3)], [round(max(v.co[i] for v in tool.vertices), 2) for i in range(3)])
        return r
    def slab(s, tool, m, **k): return recolour(s.piece(tool, m, closed=True, **k), m)  # closed on every side: for thin parts seen from behind (wipers, grille bars)
    def hit(s, o, d): h = s.bvh.ray_cast(Vector(o), Vector(d)); return h[0]
    def top(s, x, y=0): h = s.hit((x, y, 9), (0, 0, -1)); return h.z if h else 0
    def y(s, x, z): h = s.hit((x, 3, z), (0, -1, 0)); return h.y if h else 0
    def normal(s, p):
        c, _, i, d = s.bvh.find_nearest(p)
        a, b, e = (s.rv[k] for k in s.rt[i]); n0, n1, n2 = (s.rn[k] for k in s.rt[i]); u, w, q = b - a, e - a, c - a; d00, d01, d11, d20, d21 = u.dot(u), u.dot(w), w.dot(w), q.dot(u), q.dot(w); k = d00 * d11 - d01 * d01 or 1e-12; g = (d11 * d20 - d01 * d21) / k; h = (d00 * d21 - d01 * d20) / k
        return (n0 * (1 - g - h) + n1 * g + n2 * h).normalized(), d
ROUGHLY = {'Trim', 'TrimGloss', 'Rubber', 'LampHousing', 'Underbody', 'Interior', 'Card', 'Reflector', 'ReflexRed', 'Chrome', 'SatinMetal', 'Seat', 'BusSeat', 'BusPole', 'DisplayDark', 'BusDisplayEmissive', 'BrakeLightEmissive', 'TaillightEmissive', 'ReverseLamp', 'IndicatorLeftEmissive', 'IndicatorRightEmissive', 'Rust', 'RimDark'}
def add(name, ms, shell=None, origin=(0, 0, 0), parent=None, ang=34, thin=1, uvs={}):  # uvs: material name -> function(corner, normal) giving its place in that material's own picture
    ms = [m for m in (ms if isinstance(ms, list) else [ms]) if len(m.polygons)]
    if not ms: return
    me = join(ms)
    if thin < 1: me = modded(me, lambda o: setattr(o.modifiers.new('d', 'DECIMATE'), 'ratio', thin))
    me.name = name; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=2e-5); 
    fine = {i for i, m in enumerate(me.materials) if m.name not in ROUGHLY}; es = [e for e in bm.edges if e.link_faces and all(f.material_index not in fine for f in e.link_faces)]  # flat trim does not need the triangles it inherited from the shell
    if es: bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(2.2 if shell and shell.near < .01 else .8), use_dissolve_boundaries=False, verts=[v for v in bm.verts if v.link_faces and all(f.material_index not in fine for f in v.link_faces)], edges=es, delimit={'MATERIAL'})
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], ngon_method='EAR_CLIP')
    a = math.radians(ang)
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) != 2 or e.calc_face_angle(9) < a
    bm.to_mesh(me); bm.free(); me.validate()
    if shell:  # hand the untouched shell's normals back to every cut face, so cuts never dent the reflections
        base = [n.vector.copy() for n in me.corner_normals]
        for p in me.polygons:
            n, d = shell.normal(p.center)
            if d < shell.near and n.dot(p.normal) > (.9 if shell.near > .01 else .45):
                for li, vi in zip(p.loop_indices, p.vertices):
                    q, dd = shell.normal(me.vertices[vi].co)
                    if dd < shell.near * 1.5 and q.dot(p.normal) > (.75 if shell.near > .01 else .25): base[li] = q
        me.normals_split_custom_set(base)
    uv = me.uv_layers.new(name='UVMap').data
    for p in me.polygons:
        i = max(range(3), key=lambda k: abs(p.normal[k])); g = [k for k in range(3) if k != i]
        fn = uvs.get(me.materials[p.material_index].name)
        for li, vi in zip(p.loop_indices, p.vertices): co = me.vertices[vi].co; uv[li].uv = fn(co, p.normal) if fn else (co[g[0]], co[g[1]])
    if any(origin): me.transform(Matrix.Translation([-c for c in origin]))
    o = bpy.data.objects.new(name, me); o.location = origin; bpy.context.scene.collection.objects.link(o)
    if parent: o.parent = parent
    return o
# ---------- wheels ----------
def spokes(rim, f, k, S, off=0):  # S: stations along the spoke = (radius, half width, front y, depth); eight-sided section, so the edges catch light
    ps = []
    for i in range(k):
        v, fc = [], []
        for rr, hw, y, d in S: v += [(rr, y - d, -hw * .7), (rr, y - d * .45, -hw), (rr, y - .004, -hw * .92), (rr, y, -hw * .62), (rr, y, hw * .62), (rr, y - .004, hw * .92), (rr, y - d * .45, hw), (rr, y - d, hw * .7)]
        for j in range(len(S) - 1): fc += [[j * 8 + q, j * 8 + (q + 1) % 8, j * 8 + 8 + (q + 1) % 8, j * 8 + 8 + q] for q in range(8)]
        fc += [list(range(8)), list(range(len(v) - 8, len(v)))]; sp = mesh(v, fc, 'Rim'); sp.transform(Matrix.Rotation(i * math.tau / k + off, 4, 'Y')); ps.append(sp)
    return ps
def ring_of(n, r, y, make):  # the same small part n times round the axle
    ps = []
    for i in range(n): q = make(); q.transform(Matrix.Rotation(i * math.tau / n, 4, 'Y') @ Matrix.Translation((r, y, 0))); ps.append(q)
    return ps
def wheel(r, w, rim, style, n=34, both=False):  # both = dressed on both sides (two-wheelers)
    h = w / 2; f = h * .74; gr = [-h * .38, h * .38] if not both else [0]
    side = [(rim - .003, .76), (rim + .006, .86), (rim + .016, .90), (rim + .022, .955), (lerp(rim, r, .5), 1.0), (lerp(rim, r, .68), .995), (lerp(rim, r, .72), .975), (r - .020, .955), (r - .010, .90), (r - .003, .80), (r - .0005, .68)]
    out = [(a, b * h) for a, b in side]; tr = [q for y in gr for q in ((r, y - .0065), (r - .007, y), (r, y + .0065))]; prof = [(a, -b) for a, b in out] + tr + out[::-1]
    ps = [lathe(prof, n, ['Tyre', 'Tread'], [1 if len(side) - 3 <= j < len(side) + len(tr) + 1 else 0 for j in range(len(prof) - 1)])]
    ps.append(lathe([(rim - .004, -h * .78), (rim - .018, -h * .6), (rim - .034, -h * .1), (rim - .030, h * .3), (rim - .020, f - .024), (rim - .010, f - .010), (rim - .007, f), (rim - .001, f + .004), (rim + .005, f + .002), (rim + .006, h * .76)], n, ['RimDark', 'Rim'], [0, 0, 0, 0, 1, 1, 1, 1, 1], face=-1))
    ps.append(lathe([(rim * .34, -h * .02), (rim * .36, -h * .20), (rim * .80, -h * .20), (rim * .81, -h * .14), (rim * .81, -h * .08), (rim * .80, -h * .02), (rim * .36, -h * .02), (rim * .34, h * .16), (.001, h * .16)], 22, ['Rust', 'BrakeDisc'], [0, 1, 0, 0, 0, 1, 0, 0])); ps.append(lathe([(.001, -h * .40), (rim - .03, -h * .40), (rim - .03, -h * .34), (.001, -h * .34)], 18, 'RimDark'))  # closed, so the wheel is not see-through from behind
    hub = lambda q: lathe([(.066, f - .050), (.064, f - .016), (.056, f - .008), (.040, f - .010), (.034, f - .004), (.029, f + .001), (.024, f + .003), (.001, f + .004)], 20, ['Rim', 'RimDark'], [0, 0, 0, 0, 1, q, q], face=1)
    nuts = lambda R, y, m='Chrome': ring_of(5, R, y, lambda: lathe([(.010, -.006), (.009, .007), (.001, .009)], 6, m, face=1))
    if style in ('five', 'ten', 'twin'):
        R = rim - .010; m = lerp(.03, R, .5)
        if style == 'five': ps += spokes(rim, f, 5, [(.03, .036, f - .010, .034), (m * .8, .027, f - .004, .032), (lerp(m, R, .55), .026, f - .002, .030), (R - .016, .034, f - .004, .028), (R + .003, .052, f - .012, .022)])
        if style == 'ten': ps += spokes(rim, f, 10, [(.03, .014, f - .008, .030), (m, .0105, f - .001, .030), (R - .018, .0115, f - .003, .026), (R + .003, .019, f - .012, .020)])
        if style == 'twin':
            for o in (.17, -.17): ps += spokes(rim, f, 5, [(.028, .018, f - .010, .032), (m, .0125, f - .002, .030), (R - .018, .0135, f - .003, .026), (R + .003, .024, f - .012, .020)], o)
        ps += [hub(1)] + nuts(.046, f - .010, 'RimDark')
    elif style == 'cover':  # pressed plastic trim with real slots: a dark dish behind raised sectors
        ps.append(lathe([(rim - .010, f - .020), (rim * .5, f - .022), (.001, f - .022)], 28, 'RimDark', face=1)); ps.append(lathe([(rim - .008, f - .014), (rim - .014, f + .002), (rim - .024, f + .005), (rim - .034, f + .002), (rim - .036, f - .016)], n, 'Rim', face=1))
        ps += spokes(rim, f, 9, [(.05, .020, f + .010, .02), (rim * .55, .034, f + .007, .02), (rim - .055, .046, f + .004, .018), (rim - .026, .050, f - .001, .012)]); ps.append(lathe([(rim * .40, f - .004), (rim * .38, f + .009), (rim * .24, f + .013), (rim * .20, f + .017), (.001, f + .019)], 28, 'Rim', face=1))
    elif style == 'truck':
        ps.append(lathe([(rim - .012, f - .03), (rim - .03, f - .06), (rim * .8, f - .10), (rim * .56, f - .105), (rim * .50, f - .09), (rim * .47, f - .03), (rim * .44, f - .01), (rim * .36, f + .01), (rim * .2, f + .02), (.001, f + .02)], 40, ['Rim', 'Rust'], [0, 0, 0, 0, 0, 0, 0, 0, 0], face=1))
        ps += ring_of(10, rim * .62, f - .10, lambda: lathe([(.026, .001), (.024, .008), (.017, .009), (.016, .032), (.001, .036)], 8, ['Chrome', 'Rust'], [1, 1, 0, 0], face=1)); hole = lambda: lathe([(.034, .004), (.030, .006), (.028, .002), (.001, .001)], 12, ['Rim', 'Underbody'], [0, 0, 1], face=1); ps += ring_of(8, rim * .79, f - .098, hole)
    if both: ps = ps[:2] + [q for a in [lathe([(rim - .03, .002), (.001, .002)], 24, 'RimDark', face=1)] + ps[4:] for q in (a, mirror(a))]
    return join(ps)
def caliper(x, r, y, rim, sg):  # stands still, so it belongs to the body; seen between the spokes
    ps = []; R = rim * .66
    for a0 in (150,): ps.append(tube([(R * math.cos(math.radians(a0 + k)), 0, R * math.sin(math.radians(a0 + k)), .030, .030) for k in (-26, -18, 0, 18, 26)], 'Caliper', 8, 2, 5))
    return moved(join(ps), (x, y, r))
def wheels(spec, W, out, parent):  # spec: name -> (x, r, width, rim, style); outer face sits `out` inside the body side
    done = {}
    for ax, (x, r, w, rim, st) in spec.items():
        for sd, sg in (('L', 1), ('R', -1)):
            y = sg * (W / 2 - out - w / 2); k = (r, w, rim, st, sg)
            if k not in done: me = wheel(r, w, rim, st); o = add('Wheel_' + ax + sd, me if sg > 0 else mirror(me)); done[k] = o.data
            else: o = bpy.data.objects.new('Wheel_' + ax + sd, done[k]); bpy.context.scene.collection.objects.link(o)
            o.name = 'Wheel_' + ax + sd; o.location = (x, y, r); o.parent = parent
# ---------- people ----------
_rng = np.random.default_rng(3); _lat = _rng.random((32, 32, 32))
def noise3(p, f, o=0):  # smooth value noise, -1..1
    q = np.asarray(p, float) * np.asarray(f, float) + 500 + o * 7.31; i = np.floor(q).astype(int); t = q - i; t = t * t * (3 - 2 * t); i &= 31; j = (i + 1) & 31; g = lambda a, b, c: _lat[a[:, 0], b[:, 1], c[:, 2]]; x, y, z = t.T
    l = lambda u, v, w: u + (v - u) * w; return 2 * l(l(l(g(i, i, i), g(j, i, i), x), l(g(i, j, i), g(j, j, i), x), y), l(l(g(i, i, j), g(j, i, j), x), l(g(i, j, j), g(j, j, j), x), y), z) - 1
def folds_in(me, joints, base=.004, f=16):
    """Creases in cloth: soft ones everywhere, rings that press together where a limb bends. joints = (place, direction of the limb, height, reach)."""
    n = len(me.vertices); P, N = np.empty(n * 3), np.empty(n * 3); me.vertices.foreach_get('co', P); me.vertices.foreach_get('normal', N); P, N = P.reshape(-1, 3), N.reshape(-1, 3); w = P + .035 * np.stack([noise3(P, 9, k) for k in range(3)], 1); d = base * (1 - 2.2 * np.abs(noise3(w, (f, f, f * .6), 4))) + base * .5 * noise3(P, 40, 5)
    for c, u, h, reach in joints: c, u = np.array(c), np.array(u, float); u = u / np.linalg.norm(u); t = ((w - c) * u).sum(1); k = np.exp(-(np.linalg.norm(P - c, axis=1) / reach) ** 2); d += k * h * (np.abs(np.sin(t * 95 + 2.4 * noise3(P, 14, 6))) ** .7 * -1 + .5)
    me.vertices.foreach_set('co', (P + N * d[:, None]).ravel()); me.update(); return me
def blob(segs, m, vox=.016, tris=2200, folds=None):
    ms = []
    for a, b, ra, rb in segs:
        bm = bmesh.new()
        for c, r in ((a, ra), (b, rb)):
            r = r if isinstance(r, tuple) else (r, r, r); g = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1); bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*r, 1)), verts=g['verts'])
        h = bmesh.ops.convex_hull(bm, input=bm.verts); bmesh.ops.delete(bm, geom=list({g for g in h['geom_interior'] + h['geom_unused'] if isinstance(g, bmesh.types.BMVert)}), context='VERTS'); bm.faces.ensure_lookup_table(); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new('h'); bm.to_mesh(me); bm.free(); me.materials.append(mat(m)); ms.append(me)
    def fn(o): q = o.modifiers.new('r', 'REMESH'); q.mode = 'VOXEL'; q.voxel_size = vox; q = o.modifiers.new('s', 'SMOOTH'); q.iterations = 5; q.factor = .5
    me = modded(join(ms), fn)
    if folds is not None: me = folds_in(me, *folds)
    me.calc_loop_triangles(); k = min(1, tris / max(1, len(me.loop_triangles)))
    def dc(o): q = o.modifiers.new('d', 'DECIMATE'); q.ratio = k
    return recolour(modded(me, dc), m)
def person(hip, chest, neck, head, sh, elbow, hand, knee, ankle, toe, helmet=False, legs=True, coat='Jacket', fine=1):
    two = lambda p: [(p[0], p[1], p[2]), (p[0], -p[1], p[2])]; V = Vector; J = [(V(hip) + V((0, 0, .04)), V(chest), (.14, .185, .13), (.145, .20, .15)), (V(chest), V(neck) - V((0, 0, .06)), (.14, .195, .13), (.085, .115, .055)), (V(neck) - V((0, 0, .06)), V(neck) + V((0, 0, .015)), .078, .070)]; T = []; S = []; H = []
    for i in (0, 1):
        s, e, h = two(sh)[i], two(elbow)[i], two(hand)[i]; s = (s[0], s[1], s[2] - .02); J += [(V(neck) - V((0, 0, .055)), s, (.072, .07, .055), .074), (V(chest) + V((0, 0, .04)), s, (.10, .10, .11), .074), (s, e, .072, .058), (e, h, .058, .042)]; d = (V(h) - V(e)).normalized(); H.append((V(h), V(h) + d * .07, (.035, .035, .035), (.032, .03, .03)))
        if legs: k, a, t = two(knee)[i], two(ankle)[i], two(toe)[i]; hp = (hip[0], .085 * (1 - 2 * i), hip[2]); T += [((hip[0], 0, hip[2]), hp, (.125, .13, .11), (.12, .1, .1)), (hp, k, .092, .062), (k, V(a) + V((0, 0, .03)), .062, .044)]; S += [(V(a) - V((.05, 0, .03)), V(t), (.045, .04, .045), (.045, .04, .028))]
    sd = lambda p: [V(q) for q in two(p)]; E, SH, HN = sd(elbow), sd(sh), sd(hand); jf = [(E[i], HN[i] - SH[i], .009, .085) for i in (0, 1)] + [(HN[i] - (HN[i] - E[i]).normalized() * .05, HN[i] - E[i], .007, .05) for i in (0, 1)] + [(V(hip) + V((0, 0, .06)), (0, 0, 1), .010, .20), (SH[0] - V((0, .05, .06)), SH[0] - E[0], .006, .08), (SH[1] - V((0, -.05, .06)), SH[1] - E[1], .006, .08)]
    k = min(1, fine); ps = [blob(J, coat, .0125 if fine > 1 else .016, 2600 * fine, (jf, .0045)), blob(H, 'Glove' if helmet else 'Skin', .009, 700 * k)]
    if legs: K, A_ = sd(knee), sd(ankle); tf = [(K[i], K[i] - V(hip), .009, .10) for i in (0, 1)] + [(A_[i] + V((0, 0, .05)), (0, 0, 1), .009, .07) for i in (0, 1)] + [((hip[0] + .08, 0, hip[2]), (1, 0, 0), .007, .16)]; ps += [blob(T, 'Trousers', .0125, 1800 * fine, (tf, .004)), blob(S, 'Shoes', .010, 800)]
    if not helmet: h = V(head); ps += [blob([(h + V((0, 0, .03)), h + V((.02, 0, -.07)), (.092, .076, .092), (.06, .052, .045)), (h + V((.085, 0, -.015)), h + V((.098, 0, -.035)), .012, .016), (h - V((.01, 0, .06)), V(neck) - V((0, 0, .02)), .052, .055)], 'Skin', .011, 1100 * k), blob([(h + V((-.02, 0, .055)), h + V((-.045, 0, 0)), (.09, .083, .08), (.06, .08, .06))], 'Hair', .012, 600 * k)]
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
    ps = [rbox((x, y, z), (.5, w * .62, .13), .045, m, RY(-6)), rbox((x - .29, y, z + .33), (.12, w * .60, .60), .05, m, RY(-14))]
    for sg in (1, -1): ps += [rbox((x + .01, y + sg * w * .37, z + .012), (.48, w * .25, .165), .05, m, RY(-6) @ RX(-sg * 10)), rbox((x - .265, y + sg * w * .37, z + .29), (.17, w * .22, .50), .055, m, RY(-14) @ RZ(sg * 12))]
    if head: ps += [rbox((x - .385, y, z + .735), (.10, .26, .17), .045, m, RY(-10), 3)] + [tube([(x - .345, y + s * .06, z + .58, .006, .006), (x - .375, y + s * .06, z + .70, .006, .006)], 'SatinMetal', 6, 1) for s in (1, -1)]
    return ps
def torus(R, r, m, n=22, k=6): return tube([(0, R * math.cos(i * math.tau / n), R * math.sin(i * math.tau / n), r, r) for i in range(n)], m, k, closed=True)
def steering(c, tilt, parent, R=.185):
    ps = [torus(R, .015, 'Trim'), rbox((0, 0, -.01), (.05, .15, .11), .03, 'Trim'), rbox((.004, 0, .0), (.016, R * 1.9, .035), .007, 'Trim'), rbox((.004, 0, -R * .5), (.016, .04, R), .007, 'Trim')]; me = join(ps); me.transform(RY(tilt).to_4x4()); return add('SteeringWheel', moved(me, c), origin=c, parent=parent)
AXIS = {1: Matrix.Rotation(math.radians(-90), 4, 'Z'), -1: Matrix.Rotation(math.radians(90), 4, 'Z')}  # turns parts built along +Y to look forwards or backwards
def stud(S, end, y, z, me, out=0, flat=0):  # sets a part built round +Y on the skin at (y, z), square to it; flat = share of the pure x direction
    p = S.hit((end * 9, y, z), (-end, 0, 0)); n = (S.normal(p)[0] * (1 - flat) + Vector((end, 0, 0)) * flat).normalized(); return moved(me, p + n * out, Vector((0, 1, 0)).rotation_difference(n).to_matrix().to_4x4())
def cells(p, a=.019, b=.040, gap=.0024):  # lamp element divided into small prisms, as moulded lenses are
    ys, zs = [q[0] for q in p], [q[1] for q in p]; y0, y1, z0, z1 = min(ys), max(ys), min(zs), max(zs); n, m = max(1, round((y1 - y0) / a)), max(1, round((z1 - z0) / b)); u, v = (y1 - y0) / n, (z1 - z0) / m
    return [[rect(y0 + i * u + gap / 2, z0 + j * v + gap / 2, y0 + (i + 1) * u - gap / 2, z0 + (j + 1) * v - gap / 2) for i in range(n) for j in range(m) if (i + j) % 2 == k] for k in (0, 1)]
def lamps(S, c, parent):
    """Front and rear lamp units: a pocket in the shell, reflectors and emitters inside it, clear lens flush with the paint. Returns the emitters and the parts that belong to the body."""
    L = {k: [] for k in ('HeadlightEmissive', 'TaillightEmissive', 'BrakeLightEmissive', 'IndicatorLeftEmissive', 'IndicatorRightEmissive', 'ReverseLamp')}; lens = []; T = []; uvs = {}; pockets = []
    for end, un in ((1, c['head']), (-1, c['rear'])):
        lo, hi = sorted((end * un['x'], end * 9)); dp = un.get('depth', .055); po = fillet(un['poly'], un.get('r', .02)); lm = un.get('lens', 'LensFront' if end > 0 else 'LensRear')
        ys, zs = [q[0] for q in po], [q[1] for q in po]; box = (min(ys) - .004, min(zs) - .004, max(ys) + .004, max(zs) + .004); uvs[lm] = lambda q, n, b=box, k=.5 * (end > 0): (k + .5 * (.01 + .98 * (abs(q.y) - b[0]) / (b[2] - b[0])), .01 + .98 * (q.z - b[1]) / (b[3] - b[1])); LENS[end] = (box, po, un)
        for sg in (1, -1):
            fl = lambda p: [(sg * a, b) for a, b in p]; tool = prism(fl(po), 'x', lo, hi); s3 = (-end * dp, -sg * dp * .55, 0)
            pockets.append(boolean(S.solid(tool, .02, s3, 'LampHousing', 'LampHousing', 'LampHousing'), recolour(tool, 'LampHousing'), 'INTERSECT'))
            for kind, p, d, *st in un['in']:
                n = {'ind': 'IndicatorLeftEmissive' if sg > 0 else 'IndicatorRightEmissive', 'head': 'HeadlightEmissive', 'tail': 'TaillightEmissive', 'brake': 'BrakeLightEmissive', 'rev': 'ReverseLamp', 'chrome': 'Reflector'}[kind]; sh = lambda e: (-end * (d + e), -sg * (d + e) * .55, 0)
                if len(p) == 3 and not hasattr(p[0], '__len__'):  # round: a bright bowl with the light source in it
                    y, z, r = p; q = S.hit((end * 9, sg * y, z), (-end, 0, 0)); at = Matrix.Translation(q + Vector((-end * d, -sg * d * .5, 0))) @ AXIS[end]
                    bowl = lathe([(r * 1.14, -.012), (r * 1.10, .003), (r * 1.02, .004), (r * .97, -.003), (r * .84, -.016), (r * .6, -.025), (.001, -.027)], 28, ['LampHousing', 'Reflector'], [0, 0, 1, 1, 1, 1], face=1); s = st[0] if st else .52
                    bulb = lathe([(r * s, -.022), (r * s * .96, -.010), (r * s * .7, -.002), (r * s * .36, .002), (.001, .003)], 20, n, face=1); [m.transform(at) for m in (bowl, bulb)]; T.append(bowl); L[n].append(bulb); continue
                if kind == 'chrome': T.append(S.piece(prism(fl(p), 'x', lo, hi), n, shift=sh(0), thick=.010)); continue
                T.append(S.piece(prism(fl(grow(p, .0035)), 'x', lo, hi), 'Reflector' if kind in ('rev', 'head') or end > 0 else 'ReflexRed' if kind in ('brake', 'tail') else 'Reflector', shift=sh(.010), thick=.006)); whole = prism(fl(p), 'x', lo, hi)
                if st and st[0] == 'plain': L[n].append(S.piece(whole, n, shift=sh(0), thick=.012)); continue
                for k, cs in enumerate(cells(p, *st)):
                    if cs: L[n].append(S.piece(boolean(join([prism(fl(q), 'x', lo, hi) for q in cs]), whole, 'INTERSECT'), n, shift=sh(.0035 * k), thick=.010))
            lens.append(S.piece(prism(fl(grow(po, .0005)), 'x', lo, hi), lm, out=-.0015, sheet=True))
    S.cut(join(pockets), m='LampHousing')
    hi_ = c.get('high')
    if hi_: L['BrakeLightEmissive'].append(S.piece(boolean(join([prism(q, 'x', -9, -.4) for k in cells(hi_, .020, 1, .003) for q in k]), prism(hi_, 'x', -9, -.4), 'INTERSECT'), 'BrakeLightEmissive', out=.002, thick=.016)); T.append(S.piece(prism(grow(hi_, .006), 'x', -9, -.4), 'TrimGloss', out=.0015, thick=.012))
    for q in c.get('lip_lamp', []): L['BrakeLightEmissive'].append(q)
    for n, nm in (('HeadlightEmissive', 'Lights_Head'), ('TaillightEmissive', 'Lights_Tail'), ('BrakeLightEmissive', 'Lights_Brake'), ('ReverseLamp', 'Lights_Reverse')): add(nm, L[n], S, parent=parent)
    add('Lights_Lens', lens, S, parent=parent, uvs=uvs); return L, T
LENS = {}  # what the picture for the lenses needs: outline and coloured fields of the current vehicle
def crest(t, up, dn): return np.where(t > 0, np.exp(-np.maximum(t, 0) / up), np.exp(-np.maximum(-t, 0) / dn))
def sdbox(a, b, ha, hb, r): u, v = np.abs(a) - ha + r, np.abs(b) - hb + r; return np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0) - r
def sculpt(c):
    """What makes a pressed steel body of a smooth blob: crease along the shoulder, hollow doors, flared arches, bumper steps, plate recess, bonnet lines."""
    g = dict(line=lambda x: c['handles'][0][1] + .03 - .02 * x, crease=.006, hollow=.010, flare=.008, bz=.585, bf=.56, bump=.018, plate=.018, ridge=.005, gate=None); g.update(c.get('form', {})); xf, xr, r = c['xf'], c['xr'], c['r']; ra = r + c.get('gap', .045)
    def fn(P, N):
        x, y, z = P.T; nx, ny, nz = N.T; ay = np.abs(y); side = ss(.40, .80, np.abs(ny)); rear, front = ss(.30, .75, -nx), ss(.30, .75, nx); up = ss(.55, .9, nz); d = .0016 * ss(.6, .95, -nz) * np.cos(x * 7 + .4) * np.cos(y * 9); L = g['line'](x)
        between = ss(xr + ra - .02, xr + ra + .22, x) * ss(xf - ra + .02, xf - ra - .22, x); d += side * g['crease'] * crest(z - L, .13, .030) * ss(xf + ra, xf - ra, x) * (z < L + .5)
        d -= side * between * g['hollow'] * np.exp(-((z - lerp(c.get('floor', .30) + .10, g['line'](0), .32)) / .085) ** 2); d += side * between * .007 * ss(.36, .30, z)
        for xw in (xf, xr): rr = np.hypot(x - xw, z - r - .012); d += side * g['flare'] * (1 - ss(0, .075, np.abs(rr - ra)))
        cr = np.maximum(rear, side * ss(xr - ra + .02, xr - ra - .10, x)); d += cr * g['bump'] * ss(-.010, .010, g['bz'] - z); d -= rear * .010 * np.exp(-((z - g['bz'] + .13) / .045) ** 2) * ss(.9, .6, ay)
        cf = np.maximum(front, side * ss(xf + ra - .02, xf + ra + .08, x)); d += cf * g['bump'] * .6 * ss(-.010, .010, g['bf'] - z)
        if g['plate']: d -= rear * g['plate'] * ss(.012, -.012, sdbox(y, z - c['pr'] - .004, .315, .080, .03))
        if g['gate']: d += rear * .007 * crest(z - g['gate'] + .05 * ay, .10, .028) * ss(.80, .55, ay)
        if g['ridge']: k = np.abs(ay - lerp(.40, .56, np.clip((xf + .55 - x) / 1.0, 0, 1))); d += up * g['ridge'] * np.exp(-k / .035) * ss(c['cabin'][1] - .05, c['cabin'][1] + .15, x)
        return d
    return fn
def lip(S, x, l, w, m='CarPaint', n=14, drop=.03, th=.030):  # roof spoiler: follows the roof, thins out towards the ends; returns it and the centre of its rear edge
    v, f = [], []; k = 8
    for i in range(n + 1):
        s = -1 + 2 * i / n; y = s * w / 2; L = l * (1 - .30 * abs(s) ** 5); t = th * (1 - .55 * abs(s) ** 6); z0 = S.top(x, y); z1 = z0 - drop
        v += [(x + .02, y, z0 - .010), (x, y, z0 + .0015), (x - L * .5, y, lerp(z0, z1, .42) + .004), (x - L + .008, y, z1 + .001), (x - L, y, z1 - .004), (x - L + .001, y, z1 - t * .62), (x - L + .012, y, z1 - t * .75), (x - L * .35, y, z0 - .045)]
    for i in range(n): f += [[i * k + j, i * k + (j + 1) % k, i * k + k + (j + 1) % k, i * k + k + j] for j in range(k)]
    f += [list(range(k)), list(range(n * k, n * k + k))]; z = S.top(x, 0) - drop; return mesh(v, f, m), Vector((x - l, 0, z - .004 - th * .31))
def lip_lamp(at, w=.30, h=.010): return mesh([(at.x + dx, y, at.z + dz) for y in [w * (i / 14 - .5) for i in range(15)] for dx, dz in ((.004, h), (-.0025, h * .8), (-.0025, -h * .8), (.004, -h))], [[i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j] for i in range(14) for j in range(4)] + [[0, 1, 2, 3], [56, 57, 58, 59]], 'BrakeLightEmissive')
def plate(S, end, z, x=None, seed=1, off=0):  # slightly bowed aluminium plate in a dark holder
    X = (max(end * S.hit((end * 9, y, z + dz), (-end, 0, 0)).x for y in (0, .15, -.15, .262, -.262) for dz in (-.06, 0, .06)) * end if x is None else x) + end * (.008 + off); n, m = 9, 3; rnd = random.Random(seed); bow = rnd.uniform(.002, .005); cor = rnd.choice((1, -1)); v, f = [], []
    for j in range(m + 1):
        for i in range(n + 1): a, b = -1 + 2 * i / n, -1 + 2 * j / m; v.append((X + end * (-bow * a * a + .0035 * max(0, a * cor - .72) * (1 - b) * 3 + .0008 * math.sin(a * 5 + seed)), a * .26, z + b * .056))
    f = [[j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i] for j in range(m) for i in range(n)]; k = len(v); v += [(p[0] - end * .0022, p[1], p[2]) for p in v]; f += [[a + k for a in reversed(q)] for q in f]
    rim = [j for j in range(n + 1)] + [j * (n + 1) + n for j in range(1, m + 1)] + [m * (n + 1) + i for i in range(n - 1, -1, -1)] + [j * (n + 1) for j in range(m - 1, 0, -1)]; f += [[a, b, b + k, a + k] for a, b in zip(rim, rim[1:] + rim[:1])]
    return [mesh(v, f, 'NumberPlate'), rbox((X - end * .022, 0, z - .004), (.028, .536, .132), .004, 'Trim', seg=1)]
def plate_uv(c, k):  # picture of 16 plates, two across, eight down
    def uv(q, n): e = 1 if q.x > 0 else -1; z = c['pf'] if e > 0 else c['pr']; return ((k % 2 + min(1, max(0, .5 + e * q.y / .52))) / 2, 1 - (k // 2 + min(1, max(0, .5 - (q.z - z) / .112))) / 8)
    return uv
def wiper(S, a, b, lo, hi, out=.012, pivot=True):  # arm, blade holder and rubber lying on the glass; a = pivot, b = tip in (y, z)
    a, b = Vector(a), Vector(b); u = (b - a).normalized(); n = Vector((-u.y, u.x)); n = n if n.y > 0 else -n; bar = lambda p, q, w0, w1, o=0: prism([tuple(p + n * o - n * w0), tuple(q + n * o - n * w1), tuple(q + n * o + n * w1), tuple(p + n * o + n * w0)], 'x', lo, hi); mid = a.lerp(b, .56)
    ps = [S.slab(bar(a.lerp(b, .14), b, .005, .003), 'Rubber', out=out, thick=.010), S.slab(bar(a.lerp(b, .30), a.lerp(b, .84), .0035, .0035, .001), 'Trim', out=out + .005, thick=.006), S.slab(bar(a, mid, .0085, .005, .004), 'Trim', out=out + .011, thick=.007)]
    if pivot: ps.append(stud(S, 1 if lo > 0 else -1, a.x, a.y, lathe([(.017, 0), (.016, .016), (.010, .024), (.001, .025)], 12, 'Trim', face=1)))
    return ps
def exhaust(S, y, z, end=-1, r=.027):
    p = S.hit((end * 9, y, z + .10), (-end, 0, 0)); x = p.x + .035; q = lathe([(r * .1, -.05), (r * .84, -.05), (r * .86, -.002), (r * .93, .002), (r, -.002), (r, -.12), (r * .9, -.20)], 18, ['Underbody', 'SatinMetal'], [0, 0, 1, 1, 1, 1]); return moved(q, (x, y, z), Matrix.Rotation(math.radians(3), 4, 'Y') @ AXIS[end])
def car(c):
    S = Shell(car_cage(c), fit=(c['L'] - c.get('trimx', 0), c['W'], c['H']), sculpt=sculpt(c), tris=c.get('tris', 9500)); W = c['W'] / 2; body = bpy.data.objects.new('Body', None); xf, xr, r = c['xf'], c['xr'], c['r']; ra = r + c.get('gap', .045); mid = c['mid']; za = r + c.get('az', .012)
    T = []; G = []; X = []; form = c.get('form', {}); bz, bf = form.get('bz', .60), form.get('bf', .56)
    zf = c.get('floor', .30); zt = za + ra + .035; x0, x1 = c['cabin']  # cabin, stepped over the wheel housings
    lo_, hi_ = max(x0, xr + ra + .05), min(x1, xf - ra - .05); cab = [(lo_, zf), (hi_, zf), (hi_, zt), (x1, zt), (x1, 4), (x0, 4), (x0, zt), (lo_, zt)] if x0 < lo_ else [(x0, zf), (hi_, zf), (hi_, zt), (x1, zt), (x1, 4), (x0, 4)]
    S.cut(boolean(S.inner(.045), prism(cab, 'y', -2, 2), 'INTERSECT'), m='Interior', keep=.08)
    wells = []
    for x in (xf, xr):
        for sg in (1, -1):
            lo, hi = sorted((sg * (W - .36), sg * 2)); lk = .085 if x == xf else 0  # deeper front wells: 35 degrees of steering clears the inner wall
            wells.append(prism(circle(x, za, ra, 48), 'y', lo - (lk if sg > 0 else 0), hi + (0 if sg > 0 else lk)))
            m = c.get('clad'); T.append(S.piece(prism(circle(x, za, ra + (c.get('cw', .055) if m else .012), 48), 'y', lo + (.1 if sg > 0 else 0), hi - (0 if sg > 0 else .1), hole=circle(x, za, ra - .002, 48)), m or 'CarPaint', out=.010 if m else .003, thick=.02)); T.append(caliper(x, r, sg * (W - .018 - c['tw'] * .5), c['rim'], sg))
    S.cut(join(wells), m='Underbody', keep=.7); S.cut(join([prism(fillet(p, rr), 'y', -2, 2) for p, rr, _ in c['side']]), m='Trim')
    # glazing: opening, pane just under the skin, black surround
    for p, rr, gm in c['side']: q = fillet(p, rr); t = prism(q, 'y', -2, 2); G.append(S.piece(t, gm, out=-.005, sheet=True)); T.append(S.piece(prism(grow(q, .016), 'y', -2, 2, hole=q), c.get('surround', 'TrimGloss'), out=.0025, thick=.012))
    for p, lo, hi, gm in ((c['front'], mid, 4, 'GlassFront'), (c['back'], -4, mid, 'GlassRear')):
        if not p: continue
        q = fillet(p, .06, 5); t = prism(q, 'x', lo, hi); S.cut(t, m='Trim'); G.append(S.piece(t, gm, out=-.004, sheet=True)); T.append(S.piece(prism(grow(q, .014), 'x', lo, hi, hole=q), 'Rubber', out=.0015, thick=.010))
    for ax, p, m, o, th, lo, hi in c['plates']: T.append(S.piece(prism(p, ax, lo, hi), m, out=o, thick=th))
    for p, slats, dp in c['grille']:
        q = fillet(p, .025); t = prism(q, 'x', xf, 4); S.cut(t, m='Trim', shift=(-dp, 0, 0)); zs = [b for a, b in p]; ya = max(a for a, b in p); z0, z1 = min(zs), max(zs)
        bars = [prism(rect(-ya, lerp(z0, z1, (i + .5) / slats) - .005, ya, lerp(z0, z1, (i + .5) / slats) + .005), 'x', xf, 4) for i in range(slats)]; T.append(S.slab(boolean(join(bars), t, 'INTERSECT'), 'TrimGloss', shift=(-.012, 0, 0), thick=.012)); nv = max(4, round(2 * ya / .075)); T.append(S.slab(boolean(join([prism(rect(-ya + 2 * ya * i / nv - .003, z0, -ya + 2 * ya * i / nv + .003, z1), 'x', xf, 4) for i in range(1, nv)]), t, 'INTERSECT'), 'Trim', shift=(-.018, 0, 0), thick=.008))
        T.append(S.piece(prism(grow(q, .010), 'x', xf, 4, hole=grow(q, -.003)), c.get('gm', 'TrimGloss'), out=.004, thick=.014))
    more = c.get('extra', lambda S: [])(S); c = dict(c, lip_lamp=[q for q in more if q.materials[0].name == 'BrakeLightEmissive']); T += [q for q in more if q.materials[0].name != 'BrakeLightEmissive']; L, LT = lamps(S, c, body); T += LT
    # shut lines go last: their hairline edges upset any cut made after them. Two steps: a shallow wide one that rounds the edge, a deep narrow one
    groove = lambda t, d=.012: S.cut(t, d, 'Rubber')
    dr = [ring(fillet(p, rr), .0060, 'y', -2, 2) for p, rr in c['doors']]; groove(boolean(dr[0], dr[1], 'UNION') if len(dr) == 2 else join(dr)); p = c['bonnet']; groove(ring(fillet(p, .08), .0055, 'z', .45, 3))
    for p in c['boot']: groove(ring(fillet(p, .05), .0055, 'x', -4, c.get('bootx', xr - .1)))
    if not c.get('clean'):
        for a, b, z in ((-4, xr - ra + .03, bz + .002), (xf + ra - .03, 4, bf + .002)):
            groove(join([prism(rect(a, z, b, z + .0045), 'y', *sorted((sg * W * (.60 if a < 0 else .50), sg * 2))) for sg in (1, -1)]), .010)
        fy = c.get('flap', (xr + .02, c['handles'][-1][1] - .02)); groove(ring(fillet(rect(fy[0] - .07, fy[1] - .07, fy[0] + .07, fy[1] + .07), .03), .004, 'y', -2, -.3))  # fuel flap
    # hang-on parts
    mx, mz = c['mirror']; my = S.y(mx, mz); ms = c.get('ms', (.12, .20, .135)); yc = my + ms[1] * .5 + .045
    shell = rbox((mx, yc, mz + .045), ms, .05, 'CarPaint', RZ(-8), 4); cup = rbox((mx - ms[0] * .36, yc, mz + .045), (ms[0] * .36, ms[1] * .985, ms[2] * .97), .02, 'Trim', RZ(-8), 2); arm = rbox((mx + .01, my + .03, mz - .005), (.07, .12, .035), .015, 'Trim'); mg = rbox((mx - ms[0] * .55, yc, mz + .046), (.008, ms[1] * .84, ms[2] * .78), .003, 'MirrorGlass', RZ(-8), 1); rep = rbox((mx + ms[0] * .46, yc + ms[1] * .18, mz + .045), (.02, ms[1] * .5, .014), .005, 'IndicatorLeftEmissive', RZ(-8), 1)
    for q in (shell, cup, arm, mg): T += [q, mirror(q)]
    L['IndicatorLeftEmissive'].append(rep); L['IndicatorRightEmissive'].append(recolour(mirror(rep), 'IndicatorRightEmissive'))
    for n, nm in (('IndicatorLeftEmissive', 'Indicator_L'), ('IndicatorRightEmissive', 'Indicator_R')): add(nm, L[n], S, parent=body)
    for x, z in c['handles']: T.append(S.piece(prism(fillet(rect(x - .10, z - .016, x + .10, z + .016), .015), 'y', -2, 2), c.get('hm', 'CarPaint'), out=.024, thick=.030)); T.append(S.piece(prism(fillet(rect(x - .085, z - .030, x + .085, z - .014), .008), 'y', -2, 2), 'Underbody', out=.0015, thick=.004))
    T += plate(S, 1, c['pf'], seed=len(c['st']) + 3, off=c.get('po', 0)) + plate(S, -1, c['pr'], seed=len(c['st']))
    if not c.get('clean'):  # handle bar with the plate lamps, parking sensors, reflectors, fog lamp, tow eye covers
        if c.get('bar', True): h = S.hit((-9, 0, c['pr'] + .088), (1, 0, 0)); T.append(rbox((h.x + .004, 0, c['pr'] + .080), (.034, .58, .026), .008, c.get('barm', 'TrimGloss')))
        dot = lambda: lathe([(.0125, -.002), (.0125, .0012), (.0112, .0018), (.0108, .0008), (.0098, .0008), (.0088, .0026), (.001, .0030)], 16, ['Trim', 'Card'], [0, 0, 0, 0, 1, 1], face=1)
        for e, z in ((-1, c.get('ps', bz - .10)), (1, c.get('psf', bf - .02))): T += [stud(S, e, s * y, z, dot(), .001) for s in (1, -1) for y in ((.24, .64) if e < 0 else (.34, .70))]
        rz = c.get('rz', .37); T += [S.piece(prism(fillet(rect(*sorted((s * .55, s * .73))[:1], rz, sorted((s * .55, s * .73))[1], rz + .035), .008), 'x', -4, xr - ra), 'ReflexRed', out=.0045 + c.get('ro', 0), thick=.012) for s in (1, -1)]
    if c['back'] and c.get('rearwiper', True): z = min(b for a, b in c['back']); T += wiper(S, (.04, z - .030), (-.36, z + .055), -4, mid, .008)
    if c['front']:  # wipers lie on the screen
        q = c['front']; z = min(b for a, b in q) + .004; y = max(a for a, b in q)
        for a, b in (((y * .80, z - .016), (y * .02, z + .035)), ((-y * .06, z - .016), (-y * .84, z + .035))): T += wiper(S, a, b, mid, 4, pivot=False)
        T.append(S.piece(prism(fillet([(y * .97, z - .055), (y * .97, z - .008), (-y * .97, z - .008), (-y * .97, z - .055)], .01), 'x', c['cabin'][1] - .5, 4), 'Trim', out=.002, thick=.01))  # scuttle
    T += [exhaust(S, -W * c.get('ey', .56), zf + c.get('ez', -.055))]; T += [tube([(xr - ra - .05, y, zf - .05, .20, .075), (xr - ra - .30, y, zf - .05, .20, .075)], 'Silencer', 14, 1, 3) for y in (-.18,)] + [tube([(xr, -W + .30, r, .045, .045), (xr, W - .30, r, .045, .045)], 'Underbody', 8, 1), rbox((xf + ra + .10, 0, zf - .06), (.30, W * 1.3, .03), .01, 'Underbody', seg=1)]
    # cabin
    dx, dz = c['dash']; sx = c['seat']; sz = c.get('sz', .50); hw = W - .14; X += [rbox((dx, 0, dz), (.42, hw * 1.86, .24), .07, 'Interior', RY(8), 3), rbox((sx + .35, 0, zf + .13), (.8, .2, .24), .04, 'Interior'), rbox((dx - .20, .37 * c['W'] / 1.78, dz + .10), (.16, .36, .10), .04, 'Card', RY(10)), rbox((dx - .19, -.02, dz + .11), (.02, .26, .15), .008, 'TrimGloss', RY(10), 1)]
    sd = sz - max(0, sz + .922 + .012 - (min(S.top(sx + u, .37 * c['W'] / 1.78 + v) for u in (-.30, -.20, -.08) for v in (0, .09)) - .05))  # low roofs: front seats and driver drop until the head clears the lining
    for y in (.37, -.37): X += seat(sx, y * c['W'] / 1.78, sd)
    if c.get('bench') is not None:
        bx = c['bench']; X += [rbox((bx, y, sz + .02), (.5, hw * .82, .16), .05, 'Seat') for y in (hw * .43, -hw * .43)] + [rbox((bx - .30, y, sz + .33), (.14, hw * .82, .56), .06, 'Seat', RY(-20)) for y in (hw * .43, -hw * .43)] + [rbox((bx - .40, y, sz + .665), (.08, .25, .14), .035, 'Seat', RY(-15), 3) for y in (.42, 0, -.42)]
        if c.get('shelf'): X.append(rbox((c['shelf'][0], 0, c['shelf'][1]), (c['shelf'][2], hw * 1.75, .03), .012, 'Card'))
    if c['front']: zz = max(b for a, b in c['front']); h = S.hit((9, 0, zz - .055), (-1, 0, 0)); X += [rbox((h.x - .07, 0, zz - .075), (.035, .21, .062), .018, 'Card', RY(-8), 2), rbox((h.x - .035, 0, zz - .045), (.05, .03, .03), .008, 'Card', seg=1)]
    dy = .37 * c['W'] / 1.78; X += [tube([(sx - .32, dy + .21, sd + .66, .003, .024), (sx - .10, dy + .12, sd + .56, .003, .024), (sx + .06, dy - .03, sd + .34, .003, .024), (sx + .02, dy - .20, sd + .14, .003, .024)], 'Belt', 6, 4, 4)]
    ob = add('Body', [S.out] + T, S, uvs={'NumberPlate': plate_uv(c, c.get('no', 0)), 'TaxiSignEmissive': lambda q, n, z=S.top(-.32) + .015: (.5 + q.y / .42 * (1 if n.x > 0 else -1), (q.z - z) / .13)}); ob['shell'] = 1
    for o in bpy.context.scene.objects:
        if o.parent == body: o.parent = ob
    bpy.data.objects.remove(body); ob.name = 'Body'
    add('Glass', G, S, parent=ob, uvs=glass_uv(c)); add('Interior', X, parent=ob); stx = sx + .43; stz = sz + .36; steering((stx, dy, stz), -24, ob)
    b = sx - .13; drv = person((b, 0, sd + .14), (b - .07, 0, sd + .42), (b - .09, 0, sd + .66), (b - .06, 0, sd + .79), (b - .08, .17, sd + .56), (b + .13, .24, sd + .33), (stx - .08, .16, stz + .03), (b + .42, .1, sd + .2), (b + .74, .09, zf + .1), (b + .88, .09, zf + .06), legs=False)
    add('Driver', moved(join(drv), (0, dy, 0)), parent=ob, ang=60, thin=.48); wheels({'F': (xf, r, c['tw'], c['rim'], c['ws']), 'R': (xr, r, c['tw'], c['rim'], c['ws'])}, c['W'], .018, ob); return ob
# ---------- vehicle tables ----------
# stations: x, centre-line height, cabin 0..1, width factor, plan bow, floor lift
CARS = {}
CARS['hatchback'] = dict(paint=(.30, .025, .022), L=4.2, W=1.78, H=1.47, zb=.19, roof=.575, zs=lambda x: .80 - .035 * x, zl=lambda x: .925 - .035 * x, cr={3: .45, 5: .25, 0: .4}, r=.328, tw=.205, rim=.222, ws='twin', xf=1.29, xr=-1.29, mid=-.3,
    nose=[(.15, 2.03), (.32, 2.09), (.5, 2.10), (.62, 2.07), (.74, 1.98)], tail=[(.15, -2.03), (.35, -2.10), (.62, -2.10), (.85, -2.05), (1.0, -1.98), (1.42, -1.74)],
    st=[(1.95, .74, 0, .84, .20, .02), (1.72, .82, 0, .93, .10), (1.36, .895, 0, .985, .05), (1.0, .955, 0, 1, .09), (.52, 1.235, .5, 1, .11), (.08, 1.43, 1, 1, .08), (-.42, 1.475, 1, 1, .02), (-.98, 1.46, 1, 1, 0), (-1.42, 1.425, 1, .985, 0), (-1.66, 1.395, 1, .97, -.02), (-1.78, 1.37, 1, .92, .09, .03)],
    cabin=(-1.80, 1.02), side=[([(.60, .965), (-.215, .985), (-.215, 1.335), (.06, 1.33)], [.03, .03, .03, .08], 'Glass'), ([(-.30, .985), (-1.12, 1.01), (-1.24, 1.11), (-1.16, 1.31), (-.30, 1.335)], [.03, .04, .04, .05, .03], 'PrivacyGlass')],
    front=[(.66, 1.0), (.50, 1.375), (-.50, 1.375), (-.66, 1.0)], back=[(.58, 1.05), (.47, 1.31), (-.47, 1.31), (-.58, 1.05)],
    doors=[([(.90, .30), (.90, .84), (.72, .955), (.06, 1.375), (-.2592, 1.385), (-.2592, .30)], [.06, .06, .06, .12, .03, .05]), ([(-.2605, .30), (-.2605, 1.385), (-1.12, 1.355), (-1.28, 1.10), (-1.06, .74), (-.90, .52), (-.90, .30)], [.03, .03, .08, .1, .15, .1, .05])],
    bonnet=[(1.86, .60), (1.86, -.60), (1.05, -.70), (1.05, .70)], boot=[[(.66, .60), (.66, 1.0), (.55, 1.345), (-.55, 1.345), (-.66, 1.0), (-.66, .60)]], bootx=-1.65,
    head=dict(x=1.45, poly=[(.42, .60), (.80, .655), (.875, .765), (.70, .765), (.44, .70)], **{'in': [('head', (.575, .674, .036), .020), ('head', (.672, .697, .030), .020), ('chrome', [(.455, .628), (.525, .638), (.525, .690), (.46, .675)], .026), ('ind', [(.728, .668), (.80, .680), (.856, .750), (.745, .748)], .014, .013, .05)]}),
    rear=dict(x=1.6, poly=[(.52, .80), (.88, .78), (.88, 1.02), (.70, 1.0), (.52, .90)], **{'in': [('brake', [(.695, .914), (.866, .914), (.866, 1.003), (.712, .984)], .014, .021, .034), ('tail', [(.545, .866), (.868, .860), (.868, .905), (.60, .905)], .012, .0105, .07), ('ind', [(.70, .803), (.866, .797), (.866, .852), (.70, .857)], .014, .016, .06), ('rev', [(.54, .815), (.690, .806), (.690, .857), (.54, .859)], .014, .013, .06)]}), form=dict(bz=.578, gate=.985),
    grille=[([(-.40, .635), (.40, .635), (.37, .69), (-.37, .69)], 2, .03), ([(-.52, .25), (.52, .25), (.46, .37), (-.46, .37)], 4, .05)], mirror=(.70, .985), handles=[(-.13, .80), (-.98, .825)], pf=.50, pr=.70,
    plates=[('y', fillet(rect(-.90, .10, .90, .275), .02), 'Trim', .006, .014, -2, 2), ('x', fillet(rect(-.62, .10, .62, .30), .04), 'Trim', .006, .014, -4, -1.8), ('y', rect(-.305, 1.0, -.21, 1.33), 'TrimGloss', .001, .012, -2, 2)], dash=(.88, .86), seat=.02, bench=-.86,
    extra=lambda S: spoil(S, -1.60, .185, 1.04) + [aerial(S, -1.42)], no=0)
CARS['saloon'] = dict(paint=(.055, .075, .12), L=4.2, W=1.78, H=1.45, zb=.18, roof=.565, zs=lambda x: .80 - .045 * x, zl=lambda x: .92 - .045 * x, cr={3: .5, 5: .3, 0: .4}, r=.328, tw=.205, rim=.225, ws='five', xf=1.30, xr=-1.27, mid=-.3,
    nose=[(.15, 2.04), (.32, 2.10), (.5, 2.10), (.62, 2.07), (.72, 2.0)], tail=[(.15, -2.03), (.35, -2.10), (.6, -2.09), (.85, -2.07), (1.05, -2.02)],
    st=[(1.95, .715, 0, .84, .20, .02), (1.72, .80, 0, .93, .10), (1.36, .87, 0, .985, .05), (1.02, .925, 0, 1, .09), (.53, 1.215, .5, 1, .11), (.08, 1.41, 1, 1, .08), (-.40, 1.455, 1, 1, .02), (-.82, 1.425, 1, 1, -.05), (-1.20, 1.235, .52, .995, -.09), (-1.56, 1.045, 0, .98, -.07), (-1.78, 1.045, 0, .955, -.03), (-1.95, 1.03, 0, .90, .10, .03)],
    cabin=(-1.42, 1.04), side=[([(.60, .955), (-.215, .985), (-.215, 1.315), (.06, 1.31)], [.03, .03, .03, .08], 'Glass'), ([(-.30, .985), (-1.06, 1.015), (-1.17, 1.06), (-.83, 1.285), (-.30, 1.315)], [.03, .03, .03, .07, .03], 'Glass')],
    front=[(.66, .975), (.49, 1.355), (-.49, 1.355), (-.66, .975)], back=[(.62, 1.10), (.49, 1.355), (-.49, 1.355), (-.62, 1.10)],
    doors=[([(.90, .30), (.90, .82), (.72, .945), (.06, 1.355), (-.2592, 1.365), (-.2592, .30)], [.06, .06, .06, .12, .03, .05]), ([(-.2605, .30), (-.2605, 1.365), (-.86, 1.325), (-1.24, 1.06), (-1.05, .74), (-.88, .52), (-.88, .30)], [.03, .03, .1, .08, .15, .1, .05])],
    bonnet=[(1.86, .60), (1.86, -.60), (1.07, -.70), (1.07, .70)], boot=[[(.60, .625), (.62, 1.074), (-.62, 1.074), (-.60, .625)]], bootx=-1.72,
    head=dict(x=1.45, poly=[(.42, .605), (.80, .630), (.87, .742), (.70, .745), (.44, .685)], **{'in': [('head', (.665, .686, .034), .020), ('head', (.565, .664, .030), .020), ('chrome', [(.455, .622), (.52, .628), (.52, .678), (.462, .665)], .026), ('ind', [(.722, .650), (.80, .655), (.850, .728), (.735, .728)], .014, .013, .05)]}),
    rear=dict(x=1.65, poly=[(.42, .84), (.88, .80), (.88, .97), (.42, .955)], **{'in': [('brake', [(.64, .884), (.868, .878), (.868, .925), (.64, .922)], .014, .021, .06), ('tail', [(.435, .927), (.868, .930), (.868, .957), (.435, .944)], .011, .0105, .06), ('rev', [(.435, .850), (.60, .840), (.60, .884), (.435, .887)], .014, .013, .06), ('tail', [(.435, .892), (.61, .889), (.61, .921), (.435, .920)], .014, .021, .06), ('ind', [(.64, .830), (.868, .812), (.868, .872), (.64, .878)], .014, .016, .07)]}), high=rect(-.13, 1.335, .13, 1.348), form=dict(bz=.600, line=lambda x: .835 - .035 * x, gate=.985), rearwiper=False, shelf=(-1.22, .985, .42), bar=False, no=1,
    grille=[([(-.36, .55), (.36, .55), (.38, .665), (-.38, .665)], 4, .035), ([(-.55, .24), (.55, .24), (.48, .34), (-.48, .34)], 3, .05)], mirror=(.70, .97), handles=[(-.13, .80), (-.95, .835)], hm='Chrome', surround='Chrome', pf=.45, pr=.52,
    plates=[('y', fillet(rect(-.90, .10, .90, .245), .02), 'Trim', .006, .014, -2, 2), ('x', fillet(rect(-.60, .10, .60, .27), .04), 'Trim', .006, .014, -4, -1.8), ('y', rect(-.305, 1.0, -.21, 1.31), 'TrimGloss', .001, .012, -2, 2), ('x', rect(-.33, .77, .33, .795), 'Chrome', .006, .012, -4, -1.8)], dash=(.88, .85), seat=.0, bench=-.82)
CARS['estate_boxy'] = dict(trimx=.044, paint=(.46, .43, .33), L=4.2, W=1.68, H=1.42, zb=.20, roof=.605, drip=.035, fr=[0, .45, .88, 1], bl=.965, sh=.995, ins=.03, zs=lambda x: .80, zl=lambda x: .885, cr={3: .8, 5: .75, 0: .7, 4: .3}, r=.295, tw=.165, rim=.185, ws='cover', xf=1.27, xr=-1.20, mid=-.3,
    nose=[(.15, 2.04), (.36, 2.10), (.50, 2.10), (.54, 2.05), (.82, 2.03)], tail=[(.15, -2.04), (.36, -2.10), (.50, -2.10), (.54, -2.06), (.9, -2.05), (1.4, -1.86)],
    st=[(1.98, .80, 0, .95, .04, .03), (1.78, .835, 0, .985, .03), (1.40, .865, 0, 1, .02), (.92, .90, 0, 1, .04), (.58, 1.16, .55, 1, .05), (.28, 1.37, 1, 1, .04), (-.30, 1.42, 1, 1, .01), (-.90, 1.425, 1, 1, 0), (-1.50, 1.41, 1, 1, 0), (-1.74, 1.40, 1, .995, 0), (-1.86, 1.385, 1, .975, .02, .03)],
    cabin=(-1.88, .95), side=[([(.565, .923), (-.217, .923), (-.217, 1.312), (.215, 1.296)], .025, 'Glass'), ([(-.29, .92), (-1.02, .92), (-1.02, 1.325), (-.29, 1.325)], .025, 'Glass'), ([(-1.10, .922), (-1.765, .926), (-1.665, 1.303), (-1.10, 1.322)], .025, 'Glass')],
    front=[(.645, .955), (.535, 1.292), (-.535, 1.292), (-.645, .955)], back=[(.63, .957), (.54, 1.315), (-.54, 1.315), (-.63, .957)],
    doors=[([(.84, .30), (.84, .86), (.70, .90), (.30, 1.345), (-.2532, 1.365), (-.2532, .30)], [.04, .03, .03, .05, .02, .03]), ([(-.2545, .30), (-.2545, 1.365), (-1.055, 1.365), (-1.055, .86), (-.86, .62), (-.84, .30)], [.02, .02, .03, .08, .1, .04])],
    bonnet=[(1.95, .71), (1.95, -.71), (.99, -.72), (.99, .72)], boot=[[(.70, .58), (.70, .92), (.60, 1.355), (-.60, 1.355), (-.70, .92), (-.70, .58)]], bootx=-1.75,
    head=dict(x=1.85, r=.012, depth=.035, poly=[(.445, .592), (.792, .592), (.792, .742), (.445, .742)], **{'in': [('head', (.572, .667, .056), .010, .45), ('chrome', rect(.458, .604, .690, .73), .018), ('ind', rect(.704, .604, .784, .73), .010, .0135, .13)]}),
    rear=dict(x=1.9, r=.01, depth=.03, poly=[(.60, .60), (.81, .60), (.81, .90), (.60, .90)], **{'in': [('ind', rect(.610, .818, .80, .890), .008, .0135, .08), ('brake', rect(.610, .738, .80, .813), .008, .0135, .08), ('tail', rect(.610, .663, .80, .733), .008, .0135, .08), ('rev', rect(.610, .61, .80, .658), .008, .0135, .06)]}), clean=True, form=dict(bump=0, flare=.0, hollow=.004, crease=.004, ridge=.003, plate=.012, gate=.90, line=lambda x: .845), gm='Chrome', no=2,
    grille=[([(-.41, .59), (.41, .59), (.41, .735), (-.41, .735)], 6, .03)], mirror=(.60, .93), ms=(.08, .17, .105), handles=[(-.12, .775), (-.90, .775)], hm='Trim', surround='Trim', pf=.445, pr=.66, po=.022,
    plates=[('x', fillet(rect(-1, .37, 1, .52), .015), 'Trim', .022, .035, 1.72, 4), ('x', fillet(rect(-1, .37, 1, .52), .015), 'Trim', .022, .035, -4, -1.78), ('y', rect(-.82, .53, .86, .565), 'Trim', .010, .016, -2, 2), ('y', rect(1.66, .53, 1.95, .565), 'Trim', .010, .016, -2, 2), ('y', rect(-1.95, .53, -1.58, .565), 'Trim', .010, .016, -2, 2)], dash=(.78, .80), seat=.0, sz=.47, bench=-.80,
    extra=lambda S: [q for y in (.56, -.56) for q in [rail(S, y, .02, -1.60)]] + [S.piece(prism(q, 'x', -4, -1.8), 'SatinMetal', out=.024, thick=.02) for q in (rect(-1, .505, 1, .513), rect(-1, .377, 1, .385))])
CARS['suv'] = dict(paint=(.50, .51, .52), L=4.2, W=1.78, H=1.66, zb=.23, roof=.60, drip=.05, zs=lambda x: .945 - .02 * x, zl=lambda x: 1.07 - .025 * x, cr={3: .5, 5: .3, 0: .5}, r=.345, tw=.215, rim=.225, ws='five', gap=.05, clad='Trim', cw=.06, floor=.36, xf=1.27, xr=-1.27, mid=-.3,
    nose=[(.18, 2.0), (.34, 2.08), (.6, 2.10), (.85, 2.08), (.98, 2.02)], tail=[(.18, -2.0), (.38, -2.09), (.62, -2.10), (.95, -2.06), (1.12, -2.0), (1.6, -1.80)],
    st=[(1.97, .955, 0, .88, .15, .05), (1.75, 1.02, 0, .95, .08), (1.38, 1.055, 0, .99, .05), (1.0, 1.095, 0, 1, .08), (.60, 1.365, .5, 1, .10), (.22, 1.575, 1, 1, .07), (-.35, 1.64, 1, 1, .02), (-.95, 1.64, 1, 1, 0), (-1.42, 1.615, 1, .99, 0), (-1.70, 1.59, 1, .975, -.02), (-1.83, 1.56, 1, .93, .08, .05)],
    cabin=(-1.84, 1.02), side=[([(.62, 1.115), (-.215, 1.125), (-.215, 1.50), (.20, 1.485)], [.03, .03, .03, .07], 'Glass'), ([(-.30, 1.125), (-1.06, 1.14), (-1.06, 1.49), (-.30, 1.50)], .035, 'PrivacyGlass'), ([(-1.14, 1.145), (-1.56, 1.19), (-1.52, 1.44), (-1.14, 1.485)], [.03, .08, .08, .03], 'PrivacyGlass')],
    front=[(.68, 1.145), (.53, 1.525), (-.53, 1.525), (-.68, 1.145)], back=[(.62, 1.17), (.51, 1.49), (-.51, 1.49), (-.62, 1.17)],
    doors=[([(.86, .36), (.86, .98), (.72, 1.09), (.19, 1.535), (-.2592, 1.55), (-.2592, .36)], [.06, .06, .06, .1, .03, .05]), ([(-.2605, .36), (-.2605, 1.55), (-1.10, 1.535), (-1.10, 1.0), (-.92, .74), (-.86, .36)], [.03, .03, .04, .1, .15, .05])],
    bonnet=[(1.90, .66), (1.90, -.66), (1.05, -.72), (1.05, .72)], boot=[[(.68, .66), (.68, 1.13), (.57, 1.53), (-.57, 1.53), (-.68, 1.13), (-.68, .66)]], bootx=-1.70,
    head=dict(x=1.55, poly=[(.46, .80), (.86, .79), (.86, .90), (.48, .90)], **{'in': [('head', rect(.50, .876, .85, .890), .012, .0105, .03), ('head', (.565, .836, .027), .018), ('head', (.640, .836, .027), .018), ('ind', rect(.70, .806, .85, .862), .014, .013, .06)]}),
    rear=dict(x=1.65, poly=[(.50, .92), (.88, .90), (.88, 1.10), (.70, 1.09), (.50, 1.03)], **{'in': [('brake', [(.70, 1.015), (.868, 1.015), (.868, 1.086), (.715, 1.078)], .014, .021, .034), ('tail', [(.52, .969), (.868, .966), (.868, 1.006), (.535, 1.012)], .012, .0105, .07), ('ind', [(.68, .918), (.868, .912), (.868, .957), (.68, .960)], .014, .016, .06), ('rev', [(.52, .930), (.67, .919), (.67, .960), (.52, .962)], .014, .013, .06)]}), form=dict(bz=.655, bf=.62, bump=.012, gate=1.10, line=lambda x: .985 - .02 * x), ps=.555, rz=.43, ro=.009, no=3,
    grille=[([(-.42, .68), (.42, .68), (.43, .88), (-.43, .88)], 5, .035), ([(-.56, .34), (.56, .34), (.50, .46), (-.50, .46)], 3, .05)], mirror=(.70, 1.145), ms=(.13, .20, .15), handles=[(-.13, .945), (-.97, .96)], pf=.56, pr=.80,
    plates=[('y', fillet(rect(-.90, .10, .90, .41), .02), 'Trim', .010, .018, -2, 2), ('x', fillet(rect(-1, .10, 1, .50), .05), 'Trim', .008, .016, -4, -1.62), ('x', fillet(rect(-1, .10, 1, .33), .04), 'Trim', .008, .016, 1.62, 4), ('x', rect(-.45, .26, .45, .34), 'Chrome', .014, .02, 1.7, 4), ('x', rect(-.45, .28, .45, .37), 'Chrome', .014, .02, -4, -1.7), ('y', rect(-.305, 1.13, -.21, 1.49), 'TrimGloss', .001, .012, -2, 2)], dash=(.90, 1.0), seat=.04, sz=.62, bench=-.84,
    extra=lambda S: [rail(S, y, .06, -1.46) for y in (.56, -.56)] + spoil(S, -1.66, .17, 1.08) + [aerial(S, -1.45)])
def rail(S, y, a, b): h = lambda x, d: (x, y, S.top(x, y) + d, .013, .013); return tube([h(a, -.01), h(a - .07, .035), h(lerp(a, b, .35), .042), h(lerp(a, b, .7), .042), h(b + .07, .035), h(b, -.01)], 'Trim', 8, 4)
def aerial(S, x): z = S.top(x); return tube([(x + .06, 0, z - .012, .022, .014), (x, 0, z + .012, .016, .016), (x - .08, 0, z + .045, .008, .010), (x - .14, 0, z + .058, .003, .003)], 'Trim', 8, 3)
def spoil(S, x, l, w): q, at = lip(S, x, l, w); return [q, lip_lamp(at)]
def spoiler(S, x, l, w): z0, z1 = S.top(x), S.top(x - l * .6); a = math.atan2(z0 - z1, l * .6) * .8; return rbox((x - l / 2, 0, z0 + .002 - l / 2 * math.sin(a)), (l, w, .04), .016, 'CarPaint', RY(-math.degrees(a)), 3)
def taxi_extra(S):
    z = S.top(-.32)
    return [S.piece(prism(fillet(rect(a, .640, b, .790), .012), 'y', *q), 'Sticker', out=.0016, thick=.006) for a, b in ((-.236, .80), (-.985, -.303)) for q in ((-2, 0), (0, 2))] + [rbox((-.32, 0, z + .006), (.20, .44, .035), .012, 'Trim'), tube([(-.32, -.20, z + .078, .062, .056), (-.32, -.17, z + .080, .068, .064), (-.32, .17, z + .080, .068, .064), (-.32, .20, z + .078, .062, .056)], 'TaxiSignEmissive', 20, 3, 4), aerial(S, -.95)]
def stretch(c, L, W, s):  # longer saloon: same family, different proportions and face
    d = dict(c); kx = L / c['L']; ky = W / c['W']; X = lambda x: x * kx; px = lambda p: [(X(a), b) for a, b in p]; py = lambda p: [(a * ky, b) for a, b in p]
    d.update(L=L, W=W, st=[(X(q[0]), *q[1:]) for q in c['st']], nose=[(z, X(x)) for z, x in c['nose']], tail=[(z, X(x)) for z, x in c['tail']], cabin=tuple(X(x) for x in c['cabin']), side=[(px(p), r, m) for p, r, m in c['side']], doors=[(px(p), r) for p, r in c['doors']], bonnet=[(X(a), b * ky) for a, b in c['bonnet']], boot=[py(p) for p in c['boot']], bootx=X(c['bootx']), front=py(c['front']), back=py(c['back']), xf=X(c['xf']), xr=X(c['xr']), mirror=(X(c['mirror'][0]), c['mirror'][1]), handles=[(X(a), b) for a, b in c['handles']], dash=(X(c['dash'][0]), c['dash'][1]), bench=X(c['bench']), zs=lambda x: c['zs'](x / kx), zl=lambda x: c['zl'](x / kx))
    for k in ('head', 'rear'): d[k] = dict(c[k], x=X(c[k]['x']), poly=py(c[k]['poly'])); d[k]['in'] = [(a, py(p) if hasattr(p[0], '__len__') else (p[0] * ky, p[1], p[2]), *z) for a, p, *z in c[k]['in']]
    d['plates'] = [(ax, px(p) if ax == 'y' else py(p), m, o, t, lo * kx, hi * kx) for ax, p, m, o, t, lo, hi in c['plates']]; d.update(s); return d
CARS['taxi'] = stretch(CARS['saloon'], 4.5, 1.82, dict(paint=(.80, .46, .012), H=1.46, r=.335, ws='ten', surround='TrimGloss', hm='CarPaint', extra=taxi_extra, shelf=(-1.30, .985, .42), no=9))
CARS['taxi'].update(tris=10400, pf=.50, pr=.770, gap=.045, bar=True, plates=[(q[0], [(a * 4.5 / 4.2, b) for a, b in q[1]] if q[0] == 'y' else q[1], *q[2:]) for q in CARS['saloon']['plates'] if q[2] != 'Chrome']); CARS['taxi']['boot'] = [[(.60, .652), (.625, 1.066), (-.625, 1.066), (-.60, .652)]]
CARS['taxi']['grille'] = [([(-.44, .615), (.44, .615), (.42, .665), (-.42, .665)], 2, .03), ([(-.42, .24), (.42, .24), (.50, .39), (-.50, .39)], 5, .05)]
def van_extra(S):
    ps = [S.piece(prism(fillet(rect(y - .075, .30, y + .075, .345), .008), 'x', -4, -2.3), 'ReflexRed', out=.034, thick=.02) for y in (.80, -.80)] + [S.piece(prism(fillet(rect(.03, .99, .16, 1.035), .012), 'x', -4, -2.3), 'Trim', out=.022, thick=.03), S.piece(prism(fillet(rect(-.34, .695, .34, .725), .01), 'x', -4, -2.3), 'Trim', out=.02, thick=.03)]
    for sg in (1, -1): ps += [stud(S, -1, sg * y, z, rbox((0, .012, 0), (.045, .035, .10), .012, 'Trim'), 0) for y, z in ((.84, .70), (.84, 1.55), (.79, 2.0))]  # hinges
    return ps
CARS['van'] = dict(trimx=.04, paint=(.68, .69, .69), L=5.4, W=2.0, H=2.35, zb=.24, roof=.83, drip=.10, fr=[0, .45, .85, 1], bl=.985, sh=1.0, r1=.22, r2=.6, zs=lambda x: 1.02 if x < 1.2 else 1.02, zl=lambda x: 1.22, cr={3: .3, 5: .3, 0: .5}, r=.345, tw=.225, rim=.215, ws='cover', gap=.055, floor=.42, xf=1.78, xr=-1.62, mid=1.0,
    nose=[(.18, 2.60), (.36, 2.69), (.6, 2.70), (.85, 2.66), (1.04, 2.56)], tail=[(.18, -2.66), (.4, -2.70), (.7, -2.69), (1.5, -2.68), (2.3, -2.64)],
    st=[(2.48, 1.02, 0, .87, .22, .04), (2.26, 1.12, 0, .95, .13), (2.02, 1.20, 0, .985, .10), (1.80, 1.30, .03, 1, .12), (1.36, 1.76, .5, 1, .14), (.92, 2.18, 1, 1, .10), (.45, 2.315, 1, 1, .03), (-.3, 2.35, 1, 1, 0), (-1.2, 2.35, 1, 1, 0), (-2.1, 2.34, 1, 1, 0), (-2.42, 2.33, 1, 1, 0), (-2.58, 2.30, 1, .985, .03, .03)],
    cabin=(.10, 1.88), side=[([(1.44, 1.285), (.52, 1.285), (.52, 1.90), (.98, 1.90)], [.04, .05, .05, .08], 'Glass')],
    front=[(.80, 1.355), (.67, 2.08), (-.67, 2.08), (-.80, 1.355)], back=None,
    doors=[([(1.33, .42), (1.33, .98), (1.52, 1.20), (.96, 1.99), (.43, 2.0), (.43, .42)], [.06, .15, .05, .1, .05, .05]), ([(.32, .46), (.32, 2.03), (-.98, 2.05), (-.98, .46)], .06)],
    bonnet=[(2.46, .68), (2.46, -.68), (1.93, -.82), (1.93, .82)], boot=[[(.004, .50), (.80, .50), (.80, 1.4), (.77, 2.16), (.004, 2.16)], [(-.80, .50), (-.004, .50), (-.004, 2.16), (-.77, 2.16), (-.80, 1.4)]], bootx=-2.3,
    head=dict(x=2.05, poly=[(.56, .82), (.93, .84), (.98, 1.05), (.80, 1.05), (.58, .93)], **{'in': [('head', (.690, .893, .044), .018), ('head', (.808, .945, .044), .018), ('ind', [(.868, .866), (.93, .874), (.968, 1.036), (.885, 1.032)], .014, .013, .04)]}),
    rear=dict(x=2.45, depth=.03, poly=[(.875, .95), (1.02, .95), (1.02, 1.42), (.875, 1.42)], **{'in': [('ind', rect(.884, 1.308, 1.02, 1.411), .008, .016, .035), ('brake', rect(.884, 1.187, 1.02, 1.301), .008, .016, .035), ('tail', rect(.884, 1.066, 1.02, 1.180), .008, .016, .035), ('rev', rect(.884, .959, 1.02, 1.059), .008, .016, .035)]}), po=.012, clean=True, form=dict(bump=0, crease=.0, hollow=.006, plate=.0, ridge=.004, flare=.012), no=4, high=rect(-.15, 2.20, .15, 2.218),
    grille=[([(-.46, .74), (.46, .74), (.48, .88), (-.48, .88)], 4, .04), ([(-.60, .34), (.60, .34), (.56, .48), (-.56, .48)], 3, .05)], mirror=(1.40, 1.33), ms=(.13, .20, .30), handles=[(.58, 1.12), (.20, 1.12)], hm='Trim', surround='TrimGloss', pf=.60, pr=.62,
    plates=[('y', rect(-1.16, .62, 1.26, .72), 'Trim', .012, .02, -2, 2), ('x', fillet(rect(-1.1, .10, 1.1, .56), .04), 'Trim', .010, .018, 2.18, 4), ('x', fillet(rect(-1.1, .10, 1.1, .46), .04), 'Trim', .03, .04, -4, -2.3), ('y', rect(-2.5, 1.345, -.95, 1.365), 'Trim', .008, .012, -2, 2)], dash=(1.62, 1.18), seat=.66, sz=.84, extra=van_extra)
# ---------- 12 m low-floor bus ----------
def bus():
    c = dict(L=12, W=2.5, zb=.27, roof=1.135, drip=.13, fr=[0, .5, .9, 1], bl=1, sh=1, r1=.12, r2=.5, zs=lambda x: .95, zl=lambda x: 1.9, cr={5: .2, 0: .5}, ins=.10,
        nose=[(.2, 5.93), (.5, 6.0), (1.1, 6.0), (2.2, 5.93), (2.95, 5.80)], tail=[(.2, -5.95), (.6, -6.0), (1.4, -6.0), (2.4, -5.97), (3.0, -5.90)],
        st=[(5.6, 2.93, 1, .985, .22, .03), (5.35, 2.95, 1, 1, .04)] + [(x, 2.96, 1, 1, 0) for x in (4.4, 2.0, -.8, -3.6, -5.4)] + [(-5.80, 2.95, 1, .99, .08, .03)])
    S = Shell(car_cage(c), fit=(12, 2.5, 2.98)); W = 1.25; xf, xr, r = 3.30, -2.65, .478; ra = .56; za = r + .02; T, G, X = [], [], []; body = bpy.data.objects.new('BodyTmp', None)
    zt = za + ra + .05; cab = [(-5.6, 1.12), (xr - .68, 1.12), (xr - .68, zt), (xr + .68, zt), (xr + .68, .36), (xf - .68, .36), (xf - .68, zt), (xf + .68, zt), (xf + .68, .36), (5.86, .36), (5.86, 4), (-5.6, 4)]
    S.cut(boolean(S.inner(.05), prism(cab, 'y', -2, 2), 'INTERSECT'), m='Interior', keep=.08)
    for x in (xf, xr):
        for sg in (1, -1): lo, hi = sorted((sg * .55, sg * 2)); S.cut(prism(circle(x, za, ra, 48), 'y', lo, hi), m='Underbody'); T.append(caliper(x, r, sg * 1.05, .288, sg)); T.append(S.piece(prism(circle(x, za, ra + .035), 'y', lo + (.3 if sg > 0 else 0), hi - (0 if sg > 0 else .3), hole=circle(x, za, ra - .002)), 'Trim', out=.008, thick=.02))
    # doors on the kerb side (-Y): front, middle, rear
    DR = [(4.55, 5.55), (.15, 1.50), (-4.75, -3.55)]; z0, z1 = 1.02, 2.52
    def pane(p, ax, lo, hi, rr=.05, m='Glass'): q = fillet(p, rr); t = prism(q, ax, lo, hi); S.cut(t, m='Trim'); G.append(S.piece(t, m, out=-.004, sheet=True))
    # black glazing band, then real openings in it
    for sg in (1, -1): lo, hi = sorted((sg * .6, sg * 2)); T.append(S.piece(prism(fillet(rect(-5.70, .97, 5.62, 2.60), .08), 'y', lo, hi), 'TrimGloss', out=.004, thick=.008, closed=True))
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
    front_glass = ws = [(1.10, 1.06), (1.09, 2.32), (-1.09, 2.32), (-1.10, 1.06)]; T.append(S.piece(prism(fillet([(1.30, .98), (1.30, 2.90), (-1.30, 2.90), (-1.30, .98)], .10), 'x', 5.572, 7), 'TrimGloss', out=.005, thick=.009, closed=True)); fb = T.pop(); t = prism(fillet(ws, .12), 'x', 5.0, 7); S.cut(t, m='Trim'); G.append(S.piece(t, 'GlassFront', out=-.004, sheet=True)); T.append(drop(boolean(fb, recolour(t, 'Trim'))))
    T += [S.piece(prism(fillet(rect(-.86, 2.44, .86, 2.77), .03), 'x', 5, 7), 'DisplayDark', out=.005, thick=.01), S.piece(prism(rect(-.80, 2.47, .80, 2.74), 'x', 5, 7), 'BusDisplayEmissive', out=.0065, thick=.004)]
    T += [S.piece(prism(fillet(rect(-.30, 2.50, .30, 2.76), .02), 'x', -7, -5), 'DisplayDark', out=.005, thick=.01), S.piece(prism(rect(-.27, 2.52, .27, 2.74), 'x', -7, -5), 'BusDisplayEmissive', out=.0065, thick=.004)]
    t = prism(fillet(rect(-.95, 1.62, .95, 2.45), .10), 'x', -7, -5.5); S.cut(t, m='Trim'); G.append(S.piece(t, 'PrivacyGlass', out=-.004, sheet=True)); S.cut(ring(fillet(rect(-.95, .55, .95, 1.50), .05), .012, 'x', -7, -5.5), .015, 'Rubber')
    T.append(S.piece(join([prism(rect(-.75, z, .75, z + .025), 'x', -7, -5.5) for z in (.99, 1.04, 1.09, 1.14, 1.19, 1.24, 1.29, 1.34)]), 'Trim', out=.012, thick=.016)); T.append(S.piece(prism(rect(-1.3, .2, 1.3, .44), 'x', 5.3, 7), 'Trim', out=.006, thick=.02)); T.append(S.piece(prism(rect(-1.3, .2, 1.3, .46), 'x', -7, -5.4), 'Trim', out=.006, thick=.02))
    lc = dict(head=dict(x=5.45, poly=[(.72, .56), (1.20, .58), (1.22, .80), (.74, .74)], r=.04, **{'in': [('head', (.835, .652, .056), .016), ('head', (.968, .672, .056), .016), ('ind', [(1.058, .604), (1.178, .614), (1.196, .772), (1.066, .752)], .012, .020, .05)]}),
        rear=dict(x=5.6, r=.03, poly=rect(1.02, .62, 1.20, 1.46), **{'in': [('ind', (1.11, 1.35, .070), .006, .90), ('brake', (1.11, 1.17, .070), .006, .90), ('tail', (1.11, .99, .070), .006, .90), ('rev', (1.11, .81, .070), .006, .90)]}), high=rect(-.3, 2.62, .3, 2.65))
    L, LT = lamps(S, lc, body); T += LT
    for i, x in enumerate((1.9, -.6, -4.3)): L['IndicatorLeftEmissive'].append(S.piece(prism(rect(x - .04, .70, x + .04, .73), 'y', .6, 2), 'IndicatorLeftEmissive', out=.008, thick=.012)); L['IndicatorRightEmissive'].append(S.piece(prism(rect(x - .04, .70, x + .04, .73), 'y', -2, -.6), 'IndicatorRightEmissive', out=.008, thick=.012))
    for n, nm in (('IndicatorLeftEmissive', 'Indicator_L'), ('IndicatorRightEmissive', 'Indicator_R')): add(nm, L[n], S, parent=body)
    # mirrors on arms ahead of the screen pillars, roof pods, plates, wipers
    for sg in (1, -1): T += [tube([(5.62, sg * 1.10, 2.72, .02, .02), (5.90, sg * 1.20, 2.74, .02, .02), (6.03, sg * 1.27, 2.66, .02, .02), (6.03, sg * 1.28, 2.50, .02, .02)], 'Trim', 8, 5), rbox((6.02, sg * 1.29, 2.30), (.11, .24, .42), .045, 'Trim', RZ(sg * 12), 3), rbox((5.963, sg * 1.283, 2.30), (.008, .20, .36), .003, 'MirrorGlass', RZ(sg * 12), 1)]
    T += [rbox((2.6, 0, 3.05), (2.3, 1.75, .24), .09, 'CarPaint', seg=3), rbox((-1.9, 0, 3.04), (2.6, 1.85, .22), .09, 'CarPaint', seg=3), rbox((-4.6, 0, 3.02), (1.3, 1.6, .18), .07, 'Trim', seg=3), rbox((.35, 0, 3.0), (.7, .7, .07), .03, 'Trim')]
    T += [rbox((2.6 + d, 0, 3.171), (.5, 1.2, .012), .004, 'Trim', seg=1) for d in (-.6, .6)]
    T += plate(S, 1, .50, seed=5) + plate(S, -1, .52, seed=8)
    for a, q in (((1.02, 1.045), (.10, 1.17)), ((-.06, 1.045), (-.98, 1.17))): T += wiper(S, a, q, 5, 7, .012)
    # front and rear furniture: service flap, bumper joints, fog lamps, tow covers, reflectors, washer jets, grab handles, tail pipe
    for y in (.62, -.62): S.cut(prism(rect(y - .003, .28, y + .003, .56 if y else .5), 'x', 5, 7), .012, 'Rubber')
    S.cut(join([prism(rect(-1.4, .955, 1.4, .961), 'x', 5.2, 7), prism(rect(-1.4, .545, .60, .551) if 0 else rect(-.66, .905, .66, .911), 'x', 5.2, 7)]), .012, 'Rubber')
    fog = lambda: lathe([(.052, -.004), (.050, .006), (.043, .007), (.040, .002), (.030, -.0), (.001, .003)], 20, ['Trim', 'Reflector'], [0, 0, 0, 1, 1], face=1); T += [stud(S, 1, s * .92, .40, fog(), .006) for s in (1, -1)]
    T += [S.piece(prism(fillet(rect(y - .05, z - .035, y + .05, z + .035), .008), 'x', *k), 'ReflexRed' if k[0] < 0 else 'Reflector', out=.012, thick=.02) for y, z, k in ((.85, .34, (-7, -5)), (-.85, .34, (-7, -5)))]
    T += [S.piece(prism(rect(x - .045, .70, x + .045, .735), 'y', *k), 'ReflexRed', out=.005, thick=.01) for x in (4.0, 1.2, -4.9) for k in ((-2, -.6), (.6, 2))]
    T += [tube([(S.hit((9, y0, .965), (-1, 0, 0)).x + .003, y0, .975, .006, .006), (S.hit((9, y0, .965), (-1, 0, 0)).x + .045, y0 + .02, .975, .009, .009), (S.hit((9, y1, .965), (-1, 0, 0)).x + .045, y1 - .02, .975, .009, .009), (S.hit((9, y1, .965), (-1, 0, 0)).x + .003, y1, .975, .006, .006)], 'Trim', 8, 2) for y0, y1 in ((.55, .95), (-.95, -.55))] + [exhaust(S, -.80, .235, r=.045)]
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
    for i, (x, y, coat) in enumerate(((1.45, .98, 'Bag'), (-.05, .54, 'Shirt'), (2.2, -.98, 'Jacket'), (-1.55, -.98, 'Bag'))):  # a few passengers
        h = (x - .10, 0, .97); X += [moved(q, (0, y, 0)) for q in person(h, (x - .13, 0, 1.24), (x - .14, 0, 1.47), (x - .10, 0, 1.60), (x - .14, .17, 1.37), (x + .02, .23, 1.13), (x + .22, .10, 1.04), (x + .3, .1, .9), (x + .3, .1, .5), (x + .4, .1, .46), legs=False, coat=coat, fine=.3)]
    ob = add('Body', [S.out] + T, S, uvs={'NumberPlate': plate_uv(dict(pf=.50, pr=.52), 6), 'BusDisplayEmissive': lambda q, n: (.5 + q.y / 1.6, (q.z - 2.47) / .27) if q.x > 0 else (.005 + .225 * (.27 - q.y) / .54, (q.z - 2.52) / .22)})
    for o in bpy.context.scene.objects:
        if o.parent == body: o.parent = ob
    bpy.data.objects.remove(body); add('Glass', G, S, parent=ob, uvs=glass_uv(dict(front=front_glass, back=None, side=[([(0, .9), (0, 2.6)], 0, '')], L=12))); add('Interior', X, parent=ob); steering((5.13, .66, 1.24), -58, ob, .22)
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
    B += [fender(xr, r, .275, 95, 195, .072, 'Trim'), rbox((-.896, 0, .515), (.004, .19, .156), .0015, 'NumberPlate', RY(14), 1), rbox((-.880, 0, .52), (.022, .205, .178), .006, 'Trim', RY(14)), rbox((-.880, 0, .418), (.012, .055, .035), .006, 'ReflexRed', RY(14)), rbox((-.873, 0, .612), (.05, .07, .02), .008, 'Trim', RY(14))]
    B += [tube([(xr + (r + .012) * math.cos(math.radians(a)), 0, r + (r + .012) * math.sin(math.radians(a)), .064, .004) for a in (196, 208, 222)], 'Rubber', 8, 2, 4)]  # mud flap
    B += [tube([(-.52 - .016 * i, .148, .25, .002, .075), (-.52 - .016 * i, .156, .25, .002, .070)], 'SatinMetal', 8, 1, 4) for i in range(9)]
    B += [rbox((-.68, sg * .158, .60), (.10, .006, .022), .003, 'ReflexRed', None, 1) for sg in (1, -1)] + [tube([(-.10, sg * .137, .40, .004, .004), (-.30, sg * .172, .545, .004, .004), (-.60, sg * .160, .575, .004, .004), (-.84, sg * .075, .665, .004, .004)], 'Rubber', 6, 5) for sg in (1, -1)]  # joint between the side panel and the frame
    B += [tube([(.02, sg * .140, .752, .005, .005), (-.28, sg * .150, .782, .005, .005), (-.60, sg * .128, .832, .005, .005), (-.75, sg * .066, .832, .005, .005)], 'Card', 6, 4) for sg in (1, -1)] + [tube([(-.30, .06, .30, .010, .010), (-.36, .17, .12, .010, .010), (-.40, .18, .08, .010, .010)], 'Trim', 8, 2)]
    tail = moved(tube([(-.855, -.075, .715, .024, .026), (-.90, -.045, .715, .024, .026), (-.915, 0, .715, .024, .026), (-.90, .045, .715, .024, .026), (-.855, .075, .715, .024, .026)], 'TaillightEmissive', 10, 3, 3)); brk = rbox((-.931, 0, .715), (.02, .075, .034), .008, 'BrakeLightEmissive')
    ob = add('Body', B, uvs={'NumberPlate': lambda q, n: ((min(1, max(0, .5 - q.y / .19))) / 2, .5 + min(1, max(0, (q.z - .4393) / .1514)) / 2)}); add('Lights_Tail', tail, parent=ob); add('Lights_Brake', brk, parent=ob)
    # everything that turns with the bars, pivoting on the steering head
    F = [fender(xf, r, .272, 25, 150, .07, 'CarPaint')]; hd = (.30, 0, .93)
    for sg in (1, -1): F += [tube([(xf, sg * .082, r, .018, .018), (.655, sg * .082, .42, .021, .021), (.60, sg * .07, .54, .021, .021)], 'Chrome', 10, 3)]
    F += [tube([(.60, -.08, .535, .025, .025), (.60, .08, .535, .025, .025)], 'Trim', 8, 1), tube([(.60, 0, .53, .022, .022), (.29, 0, .98, .022, .022)], 'Trim', 10, 1)]
    F += [tube([(.235, 0, 1.005, .075, .04), (.29, 0, 1.01, .115, .065), (.36, 0, .995, .105, .065), (.415, 0, .975, .06, .04)], 'CarPaint', 18, 5, 2.4), tube([(.232, -.055, 1.03, .03, .018), (.232, .055, 1.03, .03, .018)], 'DisplayDark', 10, 1, 3)]
    F += [tube([(.29, 0, 1.0, .013, .013), (.275, sg * .16, 1.02, .013, .013), (.225, sg * .325, 1.035, .013, .013)], 'Trim', 8, 5) for sg in (1, -1)] + [tube([(.247, sg * .235, 1.03, .019, .019), (.219, sg * .347, 1.036, .019, .019)], 'Rubber', 10, 2) for sg in (1, -1)] + [tube([(.29, sg * .20, 1.028, .006, .008), (.285, sg * .27, 1.03, .006, .008), (.262, sg * .335, 1.03, .005, .006)], 'Chrome', 6, 3) for sg in (1, -1)]
    for sg in (1, -1): F += [tube([(.268, sg * .185, 1.03, .006, .006), (.28, sg * .23, 1.13, .006, .006), (.275, sg * .27, 1.20, .006, .006)], 'Trim', 8, 4), rbox((.275, sg * .275, 1.235), (.035, .13, .085), .03, 'Trim', None, 3), rbox((.256, sg * .275, 1.235), (.006, .11, .068), .002, 'MirrorGlass', None, 1)]
    lamp = lathe([(.030, -.014), (.029, -.004), (.018, .003), (.001, .005)], 20, 'HeadlightEmissive', face=1); at = Matrix.Translation((.424, 0, .985)) @ RY(-12).to_4x4() @ AXIS[1]; lamp.transform(at); bowl = lathe([(.066, -.030), (.064, .004), (.058, .006), (.054, .000), (.046, -.012), (.034, -.018), (.001, -.019)], 28, ['Trim', 'Reflector'], [0, 0, 1, 1, 1, 1], face=1); bowl.transform(at); F.append(bowl)
    F += [tube([(.29, sg * .05, 1.0, .004, .004), (.36, sg * .10, 1.05, .004, .004), (.42, sg * .07, .93, .004, .004), (.44, sg * .03, .80, .004, .004)], 'Rubber', 6, 4) for sg in (1, -1)] + [lathe([(.080, .055), (.080, .058), (.040, .058), (.040, .055)], 24, 'BrakeDisc')] * 0 + [rbox((xf - .085, .070, r + .05), (.05, .03, .07), .010, 'Caliper')]
    st = add('Steering', F, origin=hd, parent=ob)
    add('Lights_Head', moved(lamp, [-c for c in hd]), parent=st)
    for sg, nm, m in ((1, 'Indicator_L', 'IndicatorLeftEmissive'), (-1, 'Indicator_R', 'IndicatorRightEmissive')): add(nm, [rbox((-.86, sg * .095, .70), (.05, .035, .03), .012, m), rbox((.525, sg * .105, .72), (.045, .05, .032), .012, m, RY(30))], parent=ob)
    for nm, x, w in (('Wheel_F', xf, .10), ('Wheel_R', xr, .115)): o = add(nm, wheel(r, w, .152, 'five', 36, True)); o.location = (x, 0, r); o.parent = st if nm == 'Wheel_F' else ob
    bpy.data.objects['Wheel_F'].location = Vector((xf, 0, r)) - Vector(hd)
    hx = -.02; head = Vector((hx, 0, 1.585)); rd = person((-.27, 0, .915), (-.20, 0, 1.22), (-.10, 0, 1.46), head, (-.13, .185, 1.385), (.0, .30, 1.15), (.19, .29, 1.055), (.14, .125, .80), (.12, .115, .405), (.27, .12, .345), helmet=True, fine=2)
    pack = blob([((-.335, 0, 1.36), (-.355, 0, 1.09), (.060, .125, .070), (.085, .150, .085)), ((-.40, 0, 1.17), (-.40, 0, 1.08), (.050, .105, .05), (.055, .110, .05))], 'Bag', .0125, 1400, ([((-.35, 0, 1.05), (0, 0, 1), .006, .12)], .003)); rd += [pack] + [tube([(-.31, sg * .085, 1.40, .003, .021), (-.21, sg * .115, 1.485, .003, .021), (-.09, sg * .115, 1.44, .003, .021), (-.055, sg * .120, 1.30, .003, .021), (-.12, sg * .165, 1.14, .003, .021), (-.27, sg * .140, 1.07, .003, .021)], 'Belt', 6, 5, 4) for sg in (1, -1)]
    cage = bmesh.new(); bmesh.ops.create_cube(cage, size=2); cage = ([v.co.copy() for v in cage.verts], [[v.index for v in f.verts] for f in cage.faces], {}); H = Shell(cage, 'Helmet', fit=(.31, .25, .30 / 2)); D = Matrix.Translation(head + Vector((-.005, 0, .01)))
    for me in (H.me, H.ref, H.low, H.out): me.transform(D)
    H.rv = [v.co.copy() for v in H.ref.vertices]; H.bvh = BVHTree.FromPolygons(H.rv, H.rt); vz = head.z
    H.cut(prism(rect(-1, vz - .35, 1, vz - .105), 'y', -1, 1), m='Trim'); vis = fillet([(.17, vz - .035), (.17, vz + .062), (-.17, vz + .062), (-.17, vz - .035)], .02); vt = prism(vis, 'x', hx + .02, 1); H.cut(vt, .008, 'Trim')
    rd += [H.out, H.piece(vt, 'Visor', out=.002, thick=.006)]; add('Rider', rd, H, parent=ob, ang=50); return ob
# ---------- pictures ----------
def srgb(c): c = np.clip(c, 0, 1); return np.where(c < .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
def picture(name, a, data=False, fmt='PNG'):  # a = rows from the top, linear colour or plain data, 3 or 4 channels
    h, w, k = a.shape; im = bpy.data.images.get(name) or bpy.data.images.new(name, w, h, alpha=k == 4); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; px = np.ones((h, w, 4), np.float32); px[..., :k] = np.clip(a, 0, 1)
    if not data: px[..., :3] = srgb(px[..., :3])
    f = os.path.join(TMP, name + ('.png' if fmt == 'PNG' else '.jpg')); im.alpha_mode = 'CHANNEL_PACKED' if k == 4 else 'NONE'; im.pixels.foreach_set(px[::-1].ravel()); im.filepath_raw = f; im.file_format = fmt; im.save(quality=93); bpy.data.images.remove(im); im = bpy.data.images.load(f, check_existing=False); im.name = name; im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; im.alpha_mode = 'CHANNEL_PACKED' if k == 4 else 'NONE'; return im
def blur(a, n):
    for ax in (0, 1):
        for _ in range(2): p = np.concatenate([np.repeat(np.take(a, [0], ax), n, ax), a, np.repeat(np.take(a, [-1], ax), n + 1, ax)], ax); q = np.cumsum(p, ax); a = (np.take(q, range(2 * n + 1, q.shape[ax]), ax) - np.take(q, range(0, q.shape[ax] - 2 * n - 1), ax)) / (2 * n + 1)
    return a
def grain(h, w, f, seed=0, oct=4):  # smooth value noise, 0..1, f = cells across the height
    rng = np.random.default_rng(seed); out = np.zeros((h, w)); s = 0
    for k in range(oct):
        m = f * 2 ** k; n = max(2, round(m * w / h)); g = rng.random((m + 2, n + 2)); y, x = (np.arange(h) + .5) / h * m, (np.arange(w) + .5) / w * n; i, j = y.astype(int), x.astype(int); u, v = (y - i)[:, None], (x - j)[None]; u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        out += ((g[i][:, j] * (1 - v) + g[i][:, j + 1] * v) * (1 - u) + (g[i + 1][:, j] * (1 - v) + g[i + 1][:, j + 1] * v) * u) / 2 ** k; s += 1 / 2 ** k
    return out / s
def lettering(text, h, face='DIN Alternate Bold.ttf', gap=1.0, up=4, cap=.98):  # white on black, h pixels high from the baseline to the top of a capital, trimmed
    f = '/System/Library/Fonts/Supplemental/' + face; cu = bpy.data.curves.new('t', 'FONT'); cu.body = text; cu.space_character = gap
    if os.path.exists(f): cu.font = bpy.data.fonts.load(f, check_existing=True)
    o = bpy.data.objects.new('t', cu); bpy.context.scene.collection.objects.link(o); dg = bpy.context.evaluated_depsgraph_get(); dg.update(); me = o.evaluated_get(dg).to_mesh(); me.calc_loop_triangles(); V = np.array([v.co[:2] for v in me.vertices]); F = [tuple(t.vertices) for t in me.loop_triangles]; bpy.data.objects.remove(o)
    k = h * up / cap / .7; lo = V.min(0); V = (V - lo) * k; W, H = (np.ceil(V.max(0)) + 1).astype(int); im = np.zeros((H, W), bool)
    for t in F:
        p = V[list(t)]; x0, y0 = np.floor(p.min(0)).astype(int); x1, y1 = np.ceil(p.max(0)).astype(int) + 1; X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); e = [(p[(i + 1) % 3][0] - p[i][0]) * (Y - p[i][1]) - (p[(i + 1) % 3][1] - p[i][1]) * (X - p[i][0]) for i in range(3)]; m = (np.minimum(np.minimum(*e[:2]), e[2]) >= 0) | (np.maximum(np.maximum(*e[:2]), e[2]) <= 0); q = im[y0:y1, x0:x1]; q |= m[:q.shape[0], :q.shape[1]]
    im = im[::-1].astype(float); H, W = -(-H // up) * up, -(-W // up) * up; a = np.zeros((H, W)); a[H - im.shape[0]:, :im.shape[1]] = im; return a.reshape(H // up, up, W // up, up).mean((1, 3))
def stamp(im, a, cx, cy, col, k=1.0):  # lettering centred at pixel (cx, cy)
    h, w = a.shape; y, x = int(cy - h / 2), int(cx - w / 2); q = im[max(0, y):y + h, max(0, x):x + w]; a = a[max(0, -y):, max(0, -x):][:q.shape[0], :q.shape[1], None] * k; q[:] = q * (1 - a) + np.asarray(col) * a
def fit_width(a, w):  # squeezes lettering to at most w pixels
    if a.shape[1] <= w: return a
    x = (np.arange(int(w)) + .5) * a.shape[1] / w - .5; i = np.clip(np.floor(x).astype(int), 0, a.shape[1] - 2); t = np.clip(x - i, 0, 1); return a[:, i] * (1 - t) + a[:, i + 1] * t
def sdpoly(X, Y, p):  # signed distance to an outline, inside < 0
    d = np.full(X.shape, 9e9); ins = np.zeros(X.shape, bool)
    for (ax, ay), (bx, by) in zip(p, p[1:] + p[:1]):
        ex, ey = bx - ax, by - ay; wx, wy = X - ax, Y - ay; t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey + 1e-12), 0, 1); d = np.minimum(d, np.hypot(wx - ex * t, wy - ey * t)); c = (ay > Y) != (by > Y); ins ^= c & (X < ex * (Y - ay) / (ey if abs(ey) > 1e-12 else 1e-12) + ax)
    return np.where(ins, -d, d)
# Made-up numbers in the Romanian pattern. Each has a letter group with Q, which the real register does not use, so none can belong to a real car.
PLATES = ['B 47 QRA', 'B 118 QLT', 'IF 26 QDN', 'B 93 QVE', 'B 204 QMS', 'PH 15 QTR', 'B 161 QBC', 'B 72 QNP', 'CT 09 QAL', 'B 139 QXG', 'B 58 QHU', 'AG 31 QSE', 'B 226 QFK', 'IF 84 QZB', 'B 17 QJD', 'B 175 QWN']
def plates_picture():
    H, W = 128, 512; C, R, Z = np.zeros((1024, 1024, 3)), np.zeros((1024, 1024)), np.zeros((1024, 1024))
    for k, t in enumerate(PLATES):
        a = np.ones((H, W, 3)) * (.66, .66, .635); z = np.zeros((H, W)); r = np.full((H, W), .34); Y, X = np.mgrid[0:H, 0:W] + .5; e = np.minimum(np.minimum(X, W - X), np.minimum(Y, H - Y) * 1.12); ink = (.012, .012, .013)
        line = ss(1.4, .4, np.abs(e - 5.5)); a = a * (1 - line[..., None]) + np.array(ink) * line[..., None]; z += line * .6; b = (X > 8) & (X < 52) & (Y > 8) & (Y < H - 8); a[b] = (.004, .028, .26)
        for i in range(12): u = i * math.tau / 12; s = np.hypot(X - 30 - 13 * math.cos(u), Y - 42 - 13 * math.sin(u)); a = np.where((s < 2.6)[..., None], (.62, .47, .02), a)
        stamp(a, lettering('RO', 24), 30, 94, (.66, .66, .635)); l, n, q = t.split(' '); parts = [lettering(x, 80, gap=1.06) for x in (l, n, q)]; room = W - 60 - 14 - 44; tot = sum(p.shape[1] for p in parts); f = min(1, room / tot); parts = [fit_width(p, p.shape[1] * f) for p in parts]; g = (W - 62 - sum(p.shape[1] for p in parts)) / 4; x = 56 + g
        for p in parts: stamp(a, p, x + p.shape[1] / 2, 64, ink); m = np.zeros((H, W, 3)); stamp(m, p, x + p.shape[1] / 2, 64, (1, 1, 1)); z += m[..., 0]; x += p.shape[1] + g
        for bx in (59 if False else .5 * W - .19 / .52 * W, .5 * W + .19 / .52 * W): s = np.hypot(X - bx, Y - 64); z -= .0 * s
        n1, n2 = grain(H, W, 3, k * 7 + 1), grain(H, W, 24, k * 7 + 2); film = np.clip(.10 + .55 * ss(.45, .8, n1) * n2 + .45 * (Y / H) ** 3 * n2 + .5 * ss(.62, .85, n2) * ss(.3, 1, Y / H), 0, .72) * (.5 + 1.0 * ((k * 37) % 10) / 10); film = np.clip(film + .35 * ss(3, 0, np.abs(e - 9)) * n2, 0, .8)[..., None]
        a = a * (1 - film) + np.array((.15, .125, .10)) * film; r = r + .45 * film[..., 0] + .10 * (n2 - .5); y0, x0 = k // 2 * H, k % 2 * W; C[y0:y0 + H, x0:x0 + W] = a; R[y0:y0 + H, x0:x0 + W] = r; Z[y0:y0 + H, x0:x0 + W] = blur(z, 1)
    gx, gy = (np.roll(Z, -1, 1) - np.roll(Z, 1, 1)) * .55, (np.roll(Z, -1, 0) - np.roll(Z, 1, 0)) * .55; n = np.stack([-gx, gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); return C, np.stack([np.ones_like(R), R, np.zeros_like(R)], -1), n * .5 + .5
def square_plates():  # two-line plates for two-wheelers, 2 x 2 made-up numbers
    n = 256; C = np.zeros((2 * n, 2 * n, 3)); Y, X = np.mgrid[0:n, 0:n] + .5
    for k, (a, b) in enumerate((('B 47', 'QRA'), ('B 118', 'QLT'), ('B 93', 'QVE'), ('IF 26', 'QDN'))):
        p = np.ones((n, n, 3)) * (.66, .66, .635); e = np.minimum(np.minimum(X, n - X), np.minimum(Y, n - Y)); m = ss(2, .6, np.abs(e - 7)); p = p * (1 - m[..., None]) + .012 * m[..., None]; p[(X > 11) & (X < 50) & (Y > 11) & (Y < 122)] = (.004, .028, .26); stamp(p, lettering('RO', 20), 31, 98, (.66, .66, .635))
        for i in range(12): u = i * math.tau / 12; p[np.hypot(X - 31 - 13 * math.cos(u), Y - 45 - 13 * math.sin(u)) < 2.6] = (.62, .47, .02)
        stamp(p, fit_width(lettering(a, 84), 180), 150, 70, (.012,) * 3); stamp(p, fit_width(lettering(b, 92), 220), 128, 184, (.012,) * 3); g = np.clip(.12 + .6 * grain(n, n, 5, k) * grain(n, n, 40, k + 9) + .3 * (Y / n) ** 3, 0, .6)[..., None]; C[k // 2 * n:k // 2 * n + n, k % 2 * n:k % 2 * n + n] = p * (1 - g) + np.array((.15, .125, .10)) * g
    return C
def glass_uv(c):
    f, b = c['front'], c['back']; box = lambda p: (max(q[0] for q in p) + .01, min(q[1] for q in p) - .01, max(q[1] for q in p) + .01)
    def uv(p, u0, v0, w, h): y, z0, z1 = box(p); return lambda q, n: (u0 + w * (.5 + .5 * q.y / y), v0 + h * (q.z - z0) / (z1 - z0))
    zz = [q[1] for p, _, _ in c['side'] for q in p] or [0, 1]; z0, z1 = min(zz) - .01, max(zz) + .01; L = c['L']; d = {'Glass': lambda q, n: (.02 + .44 * (q.x / L + .5), .02 + .20 * (q.z - z0) / (z1 - z0)), 'PrivacyGlass': lambda q, n: (.52 + .44 * (q.x / L + .5), .02 + .20 * (q.z - z0) / (z1 - z0))}
    if b: d['GlassRear'] = uv(b, 0, .25, .5, .75)
    if f: d['GlassFront'] = uv(f, .5, .25, .5, .75)
    return d
def glass_picture(c, n=1024):
    """One picture for all panes: rear screen (heater wires, black edge, wiped fan), windscreen (black edge, sensor field, tint, stickers), side panes plain and dark. The fourth channel is how much the pane hides."""
    a = np.zeros((n, n, 4)); half, q = n // 2, n * 3 // 4; a[..., :3] = (.010, .013, .013); a[..., 3] = .50; a[q:, half:, 3] = .86; f = grain(n - q, n, 40, 5) ; g = ss(.55, 1, np.linspace(0, 1, n - q))[:, None] * f; a[q:, :, :3] = a[q:, :, :3] * (1 - g[..., None]) + np.array((.13, .115, .095)) * g[..., None]; a[q:, :, 3] += (1 - a[q:, :, 3]) * g * .30
    for p, x0, rear in ((c['back'], 0, True), (c['front'], half, False)):
        if not p: continue
        ym = max(v[0] for v in p) + .01; z0, z1 = min(v[1] for v in p) - .01, max(v[1] for v in p) + .01; Y, Z = np.meshgrid(((np.arange(half) + .5) / half * 2 - 1) * ym, z1 - (np.arange(q) + .5) / q * (z1 - z0)); w = 2 * ym; pr = ccw(fillet(p, .06, 5)); d = -sdpoly(Y, Z, pr); C = np.ones((q, half, 3)) * (.010, .013, .013); O = np.full((q, half), .60 if rear else .46)
        n1, n2 = grain(q, half, 5, 3 + rear), grain(q, half, 90, 9 + rear, 3); wet = np.hypot(Y - .04, Z - (z0 - .02)) if rear else np.minimum(np.hypot(Y - ym * .78, Z - z0), np.hypot(Y + ym * .06, Z - z0)); sweep = ss(.43, .40, wet) if rear and c.get('rearwiper', True) else 0 * wet if rear else ss(ym * .95, ym * .92, wet)
        film = (.10 + .16 * n1) * (.6 + .8 * n2) * (1 - .8 * sweep) * (1.35 if rear else .8); edge = .22 * np.exp(-((wet - (.415 if rear else ym * .935)) / .008) ** 2) * n2 * (1 if not rear or c.get('rearwiper', True) else 0); film = np.clip(film + edge, 0, .6)
        C = C * (1 - film[..., None]) + np.array((.15, .135, .11)) * film[..., None]; O = O + (1 - O) * film * .75
        if rear:
            for i in range(11): zl = lerp(z0 + .07, z1 - .07, i / 10); m = ss(.0018, .0006, np.abs(Z - zl)) * (d > .045) * .55; C = C * (1 - m[..., None]) + np.array((.05, .022, .012)) * m[..., None]; O = O + (1 - O) * m
        else:
            t = ss(z1 - .13, z1 - .03, Z) * .75; O = O + (1 - O) * t; m = ((np.abs(Y) < .10) & (Z > z1 - .12)) | (np.hypot(Y, Z - z1 + .12) < .06); O[m] = 1; C[m] = (.008, .008, .009)
            for y, col in ((-ym * .80, (.40, .42, .40)), (-ym * .80 + .075, (.10, .22, .34))): m = (np.abs(Y - y) < .028) & (np.abs(Z - z0 - .085) < .028); C[m] = col; O[m] = .9
        ds = (np.hypot(((Y / .011) % 1) - .5, ((Z / .011) % 1) - .5) < .42 * ss(.050, .024, d)) & (d > .02); fr = np.maximum(ss(.026, .023, d), ds * .95); C = C * (1 - fr[..., None]) + np.array((.008, .008, .009)) * fr[..., None]; O = np.maximum(O, fr); a[:q, x0:x0 + half, :3] = C; a[:q, x0:x0 + half, 3] = O
    return a
def lens_picture(n=256):
    """Clear plastic over the lamps: black rim, red over the tail and brake fields, dust in the lower corners. Left half rear, right half front."""
    a = np.zeros((n, 2 * n, 4)); a[..., :3] = .02; a[..., 3] = .08
    for end, x0 in ((-1, 0), (1, n)):
        if end not in LENS: continue
        (y0, z0, y1, z1), po, un = LENS[end]; Y, Z = np.meshgrid(lerp(y0, y1, ((np.arange(n) + .5) / n - .01) / .98), lerp(z1, z0, ((np.arange(n) + .5) / n - .01) / .98)); C = np.ones((n, n, 3)) * .02; O = np.full((n, n), .08); red = np.full((n, n), 9.)
        for kind, p, *_ in un['in']:
            if kind in ('tail', 'brake') and hasattr(p[0], '__len__'): red = np.minimum(red, sdpoly(Y, Z, ccw(p)))
            elif kind in ('tail', 'brake'): red = np.minimum(red, np.hypot(Y - p[0], Z - p[1]) - p[2])
        m = ss(.008, .005, red); C = C * (1 - m[..., None]) + np.array((.24, .003, .003)) * m[..., None]; O = np.maximum(O, m * .26); d = -sdpoly(Y, Z, ccw(po)); e = ss(.0055, .0035, d); C = C * (1 - e[..., None]) + .008 * e[..., None]; O = np.maximum(O, e * .97); du = np.clip(.10 * grain(n, n, 30, 4) + .4 * ss(.03, 0, d) * grain(n, n, 60, 5) * ss(z1, z0, Z), 0, .35); C = C * (1 - du[..., None]) + np.array((.16, .14, .115)) * du[..., None]; O = O + (1 - O) * du * .6; a[:, x0:x0 + n, :3] = C; a[:, x0:x0 + n, 3] = O
    return a
PANES = {}
# ---------- baking: every solid part of a vehicle shares one picture set, the paint gets a mask in a sheet that all vehicles share ----------
OWN = {'CarPaint', 'NumberPlate', 'MirrorGlass', 'Glass', 'GlassFront', 'GlassRear', 'PrivacyGlass', 'LampLens', 'LensRear', 'LensFront', 'ReverseLamp', 'HeadlightEmissive', 'TaillightEmissive', 'BrakeLightEmissive', 'IndicatorLeftEmissive', 'IndicatorRightEmissive', 'TaxiSignEmissive', 'BusDisplayEmissive'}
SHEET = 4096; TILES = {'bus': (0, 0, 2048, 1536), 'scooter': (0, 1536, 2048, 512), 'van': (0, 2048, 2048, 1024), 'suv': (0, 3072, 2048, 1024), 'hatchback': (2048, 0, 2048, 1024), 'saloon': (2048, 1024, 2048, 1024), 'estate_boxy': (2048, 2048, 2048, 1024), 'taxi': (2048, 3072, 2048, 1024)}  # x, y from the bottom left, width, height
SHARP = {'Interior': .34, 'Underbody': .30, 'Card': .5, 'Headliner': .3, 'Seat': .5, 'BusSeat': .4, 'BusPole': .4, 'Rubber': .6, 'RimDark': .6, 'Silencer': .3, 'Belt': .5, 'Rust': .5, 'Rim': 1.7, 'Tyre': 1.3, 'Tread': .9, 'BrakeDisc': .8, 'Caliper': .7, 'Sticker': 2.6, 'Reflector': 1.4, 'ReflexRed': 1.4, 'LampHousing': .9, 'Skin': 1.1, 'Hair': .8}  # picture detail by material, 1 = body trim
WHEEL = {'Tyre', 'Tread', 'Rim', 'RimDark', 'BrakeDisc', 'Rust', 'Chrome'}
def uv_layer(me): return me.uv_layers['UVMap'].data
def unwrap(objs, pick, weight, aspect=1, angle=62, margin=.0022):
    """Cuts the chosen faces into islands, gives each kind its share of detail and packs them into the unit square."""
    sc = bpy.context.scene; sc.tool_settings.use_uv_select_sync = True; bpy.ops.object.select_all(action='DESELECT'); objs = [o for o in objs if any(pick(m.name) for m in o.data.materials)]
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_mode(type='FACE'); bpy.ops.object.mode_set(mode='OBJECT')
    def choose(ok):
        k = 0
        for o in objs:
            nm = [ok(m.name) for m in o.data.materials]; mi = np.empty(len(o.data.polygons), int); o.data.polygons.foreach_get('material_index', mi); sel = np.array(nm)[mi]; k += sel.sum(); vs = np.zeros(len(o.data.vertices), bool); es = np.zeros(len(o.data.edges), bool); o.data.vertices.foreach_set('select', vs); o.data.edges.foreach_set('select', es); o.data.polygons.foreach_set('select', sel)
        return k
    for w in sorted({weight(m.name) for o in objs for m in o.data.materials if pick(m.name)}):
        same = lambda n: pick(n) and weight(n) == w
        if not choose(same): continue
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0, scale_to_bounds=False); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT'); ua = sa = 0; todo = []
        for o in objs:
            me = o.data; uv = np.empty(len(me.loops) * 2, np.float32); uv_layer(me).foreach_get('uv', uv); uv = uv.reshape(-1, 2); ls = []
            for p in me.polygons:
                if p.select: ls += p.loop_indices; q = uv[p.loop_start:p.loop_start + p.loop_total]; ua += abs(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1))) / 2; sa += p.area
            todo.append((me, uv, ls))
        k = w * math.sqrt(sa / max(ua, 1e-12))
        for me, uv, ls in todo: uv[ls] *= np.array((k * .1 / aspect, k * .1), np.float32); uv_layer(me).foreach_set('uv', uv.ravel())
    choose(pick); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.pack_islands(rotate=aspect == 1, margin_method='ADD', margin=margin, shape_method='AABB' if aspect == 1 else 'CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT')
class Nodes:
    def __init__(s, m): m.use_nodes = True; s.t = m.node_tree; s.t.nodes.clear(); s.out = s.t.nodes.new('ShaderNodeOutputMaterial'); s.geo = s.t.nodes.new('ShaderNodeNewGeometry'); s.tc = s.t.nodes.new('ShaderNodeTexCoord')
    def put(s, v, pin):
        if hasattr(v, 'is_linked'): s.t.links.new(v, pin)
        else: pin.default_value = v
    def add(s, kind, props={}, **pins):
        n = s.t.nodes.new('ShaderNode' + kind)
        for k, v in props.items(): setattr(n, k, v)
        for k, v in pins.items(): s.put(v, n.inputs[int(k[1:]) if k[0] == 'i' and k[1:].isdigit() else k])
        return n
    def m(s, op, a, b=0., c=0.): return s.add('Math', dict(operation=op), i0=a, i1=b, i2=c).outputs[0]
    def mul(s, a, b): return s.m('MULTIPLY', a, b)
    def plus(s, *v):
        o = v[0]
        for q in v[1:]: o = s.m('ADD', o, q)
        return o
    def ramp(s, x, a, b, c=0., d=1.): return s.add('MapRange', dict(interpolation_type='SMOOTHSTEP'), Value=x, **{'From Min': a, 'From Max': b, 'To Min': c, 'To Max': d}).outputs[0]
    def noise(s, f, det=2., stretch=None, src=None):
        v = src or s.tc.outputs['Object']
        if stretch: v = s.add('VectorMath', dict(operation='MULTIPLY'), i0=v, i1=stretch).outputs[0]
        return s.add('TexNoise', Vector=v, Scale=f, Detail=det, Roughness=.55).outputs[0]
    def mix(s, a, b, f): n = s.add('Mix', dict(data_type='RGBA')); s.put(f, n.inputs[0]); s.put(a, n.inputs[6]); s.put(b, n.inputs[7]); return n.outputs[2]
    def grey(s, v): n = s.add('CombineColor'); [s.put(v, n.inputs[i]) for i in range(3)]; return n.outputs[0]
    def times(s, col, v): n = s.add('Mix', dict(data_type='RGBA', blend_type='MULTIPLY')); n.inputs[0].default_value = 1; s.put(col, n.inputs[6]); s.put(s.grey(v), n.inputs[7]); return n.outputs[2]
    def ao(s, dist, local=False): return s.add('AmbientOcclusion', dict(samples=10, only_local=local), Distance=dist).outputs['AO']
    def xyz(s, v): return s.add('SeparateXYZ', i0=v).outputs
ROAD, BRAKE = (.150, .128, .100, 1), (.045, .032, .024, 1)
def recipe(name, c):
    """How a material looks in detail: returns colour, roughness, metal, occlusion, dust and height (metres) as node outputs."""
    m = bpy.data.materials[name]; g = Nodes(m); (col, r, me, _) = SPEC[name]; col = (*col, 1); w = name in WHEEL; o = g.tc.outputs['Object']; P = g.xyz(o if w else g.geo.outputs['Position']); N = g.xyz(g.geo.outputs['Normal']); x, y, z = P; nx, ny, nz = N
    n1, n2, n3 = g.noise(3.2, 3.), g.noise(42., 3.), g.noise(420., 2.); wide, tight = g.ao(.30, w), g.ao(.030, w); nook = g.m('SUBTRACT', 1., tight); height = None; inside = name in ('Interior', 'Seat', 'Card', 'Belt', 'BusSeat', 'BusPole', 'Jacket', 'Skin', 'Hair', 'Shirt', 'Headliner') 
    low = g.ramp(z, .95, .15); spray = 0.
    for xw in (c['xf'], c['xr']): spray = g.plus(spray, g.mul(g.ramp(g.m('ABSOLUTE', g.m('SUBTRACT', x, xw - c['r'] - .16)), .42, .02), g.ramp(z, .90, .22)))
    rear = g.ramp(nx, -.35, -.8); flat = g.ramp(nz, .55, .95); patch = g.ramp(n1, .28, .72, .35, 1.35); speck = g.ramp(n2, .25, .8, .55, 1.25)
    if name == 'CarPaint':
        runs = g.noise(1., 3., (26., 26., 1.1)); film = g.plus(g.mul(low, .24), g.mul(spray, .34), g.mul(g.mul(rear, g.ramp(z, 1.35, .25)), .20), .035, g.mul(flat, .05)); film = g.mul(g.mul(film, patch), g.mul(speck, g.ramp(runs, .3, .75, .72, 1.25)))
        dust = g.m('MINIMUM', g.plus(film, g.mul(nook, .26)), .8); occ = g.mul(g.m('POWER', wide, .85), g.m('POWER', tight, .7)); fine = g.noise(1., 4., (90., 9., 9.)); wear = g.plus(g.mul(g.ramp(n1, .3, .8), .35), g.mul(g.ramp(fine, .62, .74), .4), g.mul(speck, .12)); cc = g.add('CombineColor'); [g.put(v, cc.inputs[i]) for i, v in enumerate((occ, dust, wear))]; return g, cc.outputs[0], None, None, None, None
    dust = 0.; rough = r
    if w:
        rad = g.m('SQRT', g.plus(g.mul(x, x), g.mul(z, z))); ang = g.m('ARCTAN2', z, x); R = c['r']
        if name == 'Tread':
            s = g.m('FRACT', g.plus(g.mul(ang, 64 / math.tau), g.mul(g.m('ABSOLUTE', y), 9.))); s2 = g.m('FRACT', g.plus(g.mul(ang, 64 / math.tau), g.mul(y, 26.), .5)); cut = g.m('MAXIMUM', g.ramp(g.m('ABSOLUTE', g.m('SUBTRACT', s, .5)), .11, .07), g.mul(g.ramp(g.m('ABSOLUTE', g.m('SUBTRACT', s2, .5)), .05, .03), .7)); groove = g.ramp(rad, R - .001, R - .006); hole = g.m('MAXIMUM', cut, groove)
            height = g.mul(hole, -.004); col = g.mix((.030, .029, .028, 1), (.006, .006, .006, 1), hole); dust = g.mul(g.mul(patch, speck), g.m('SUBTRACT', .30, g.mul(hole, .22))); rough = .86
        elif name == 'Tyre':
            band = g.m('SINE', g.mul(rad, 1500.)); height = g.plus(g.mul(band, .00012), g.mul(n3, .0002)); dust = g.mul(g.plus(.16, g.mul(g.ramp(rad, R - .05, R - .005), .22), g.mul(nook, .5)), g.mul(patch, speck)); rough = .74
        elif name in ('Rim', 'Chrome'): dust = g.mul(g.plus(.07, g.mul(nook, .75), g.mul(g.m('SUBTRACT', 1., wide), .55), g.mul(g.ramp(rad, c['rim'] - .06, c['rim'] - .01), .10)), g.mul(patch, speck))
        elif name == 'BrakeDisc': ring = g.noise(1., 3., None, g.add('CombineXYZ', i0=g.mul(rad, 700.)).outputs[0]); rough = g.ramp(ring, .3, .7, .22, .42); dust = g.mul(speck, .12); height = g.mul(ring, .0001)
        else: dust = g.mul(speck, .30)
    elif not inside:
        dust = g.mul(g.plus(g.mul(low, .22), g.mul(spray, .26), g.mul(g.mul(rear, low), .14), g.mul(flat, .16), .05, g.mul(nook, .22)), g.mul(patch, speck)); k = {'Reflector': .0, 'LampHousing': .12, 'ReflexRed': .5, 'Underbody': 1.2, 'TrimGloss': .7, 'Sticker': .5, 'Helmet': .15, 'Visor': .1, 'SatinMetal': .8}.get(name, 1); dust = g.mul(dust, k)
    else: dust = g.mul(g.mul(flat, speck), .10 if name != 'BusPole' else .02)
    if name in ('Trim', 'Card', 'Interior', 'Rubber', 'LampHousing'): height = g.mul(n3, .00035); col = g.times(col, g.ramp(n2, .2, .8, .82, 1.2))
    if name == 'Trim': col = g.mix(col, (.045, .044, .042, 1), g.mul(g.ramp(n1, .35, .75), .55))  # plastic that has greyed in the sun
    if name in ('Seat', 'BusSeat', 'Jacket', 'Trousers', 'Shirt', 'Bag', 'Headliner', 'Belt'): weave = g.mul(g.m('SINE', g.mul(g.plus(x, y), 2600.)), g.m('SINE', g.mul(z, 2600.))); height = g.plus(g.mul(weave, .00008), g.mul(n3, .0005), g.mul(n2, .0010)); col = g.times(col, g.mul(g.ramp(n2, .2, .8, .75, 1.2), g.ramp(n3, .2, .8, .85, 1.15)))
    if name == 'Interior': up = g.ramp(nz, -.55, -.85); col = g.mix(col, (.20, .195, .18, 1), g.mul(up, g.ramp(z, c['head_z'] - .3, c['head_z'] - .1)))  # the lining of the roof is light
    if name == 'Reflector': height = g.mul(g.m('POWER', g.m('ABSOLUTE', g.m('SINE', g.mul(y, math.pi / .0095))), .7), -.0012); rough = g.ramp(n2, .3, .8, .10, .22); col = g.times(col, g.ramp(tight, .2, 1., .25, 1.))
    if name == 'ReflexRed': v = g.add('TexVoronoi', dict(feature='DISTANCE_TO_EDGE'), Vector=o, Scale=330.).outputs[0]; height = g.mul(v, .0015); col = g.times(col, g.ramp(v, 0., .35, .75, 1.35))
    if name == 'Skin': col = g.mix(g.times(col, g.ramp(n2, .2, .8, .85, 1.1)), (.34, .13, .09, 1), g.mul(g.ramp(n1, .5, .8), .3))
    if name == 'Hair': height = g.mul(g.noise(1., 3., (900., 900., 90.)), .002)
    if name == 'Silencer': col = g.mix(col, (.09, .045, .022, 1), g.ramp(n2, .4, .65)); me = g.ramp(n2, .65, .4, .1, .7)
    if name == 'Sticker':
        im, x0, z0, x1, z1 = c['sticker']; sg = g.m('SIGN', y); u = g.plus(.5, g.mul(g.mul(g.m('SUBTRACT', x, (x0 + x1) / 2), -1 / (x1 - x0)), sg)); v = g.mul(g.m('SUBTRACT', z, z0), 1 / (z1 - z0)); t = g.add('TexImage', dict(image=im, extension='EXTEND'), Vector=g.add('CombineXYZ', i0=u, i1=v).outputs[0]); col = t.outputs[0]
    lid = g.m('MINIMUM', dust, .82); mud = BRAKE if name in ('Rim', 'BrakeDisc', 'Chrome', 'RimDark') else ROAD; col = g.mix(col, mud, lid); occ = g.mul(wide, g.m('POWER', tight, .6)); col = g.times(col, g.ramp(occ, 0., 1., .45, 1.)); rough = g.plus(rough, g.mul(g.m('SUBTRACT', n2, .5), .16 if name != 'Reflector' else 0.), g.mul(g.m('SUBTRACT', n1, .5), .14 if name != 'Reflector' else 0.), g.mul(lid, .45)); rough = g.m('MAXIMUM', g.m('MINIMUM', rough, .97), .06); metal = g.mul(g.m('SUBTRACT', 1., lid), me); return g, col, rough, metal, occ, height
def target(g, im): t = g.t.nodes.new('ShaderNodeTexImage'); t.image = im; g.t.nodes.active = t; [setattr(n, 'select', n == t) for n in g.t.nodes]
def bake(n, c, size=2048):
    sc = bpy.context.scene; objs = [o for o in sc.objects if o.type == 'MESH']; part = lambda q: q not in OWN; names = sorted({m.name for o in objs for m in o.data.materials}); c.setdefault('head_z', max(v.co.z for o in objs if o.name == 'Interior' for v in o.data.vertices) + .1 if 'Interior' in bpy.data.objects else 9)
    if 'Glass' in bpy.data.objects: q = [max(v.co.z for v in bpy.data.objects['Glass'].data.vertices)]; c['head_z'] = q[0] + .05
    left = [o for o in objs if not (o.name.startswith('Wheel_') and o.name.endswith('R') and o.name[:-1] + 'L' in sc.objects)]; uniq = []
    for o in left:
        if o.data not in [u.data for u in uniq]: uniq.append(o)
    t = time.time(); unwrap(uniq, part, lambda q: SHARP.get(q, 1.)); print('   uv %.1f s' % (time.time() - t)); t = time.time(); tx, ty, tw, th = TILES[n]; pn = [o for o in uniq if 'CarPaint' in [m.name for m in o.data.materials]]
    unwrap(pn, lambda q: q == 'CarPaint', lambda q: 1., tw / th, 60, .004); print('   paint uv %.1f s' % (time.time() - t)); t = time.time()
    ims = {k: bpy.data.images.new(k, size, size) for k in ('base', 'orm', 'normal')}; ims['paint'] = bpy.data.images.new('paint', tw, th); no = bpy.data.images.new('no', 16, 16)
    for k in ('orm', 'normal', 'paint'): ims[k].colorspace_settings.name = 'Non-Color'
    trees = {}
    for q in names:
        if q == 'CarPaint' or part(q): trees[q] = recipe(q, c)
        else: trees[q] = (Nodes(bpy.data.materials[q]),)
    pl = bpy.data.meshes.new('floor'); pl.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)]); fl = bpy.data.objects.new('floor', pl); sc.collection.objects.link(fl)
    sc.render.engine = 'CYCLES'; p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = True
    sc.cycles.device = 'GPU'; sc.cycles.use_denoising = False; sc.world = bpy.data.worlds.new('w'); sc.render.bake.margin = 6; sc.render.bake.margin_type = 'EXTEND'; bpy.ops.object.select_all(action='DESELECT')
    for o in uniq: o.select_set(True)
    bpy.context.view_layer.objects.active = uniq[0]
    for k in ('base', 'orm', 'normal'):
        for q, tr in trees.items():
            g = tr[0]
            if len(tr) == 1: target(g, no); continue
            _, col, rough, metal, occ, height = tr
            if q == 'CarPaint': target(g, ims['paint'] if k == 'base' else no)
            else: target(g, ims[k])
            if k == 'base' or (q == 'CarPaint' and k == 'orm'): sh = g.add('Emission', Color=col)
            elif k == 'orm': cc = g.add('CombineColor'); [g.put(v, cc.inputs[i]) for i, v in enumerate((occ, rough, metal))]; sh = g.add('Emission', Color=cc.outputs[0])
            else:
                sh = g.add('BsdfDiffuse'); bev = g.add('Bevel', dict(samples=6), Radius=.0045 if q in ('CarPaint', 'Trim', 'Interior', 'Seat', 'Card', 'Underbody') else .0012).outputs[0]
                if height is not None: bev = g.add('Bump', Height=height, Distance=1., Strength=1., Normal=bev).outputs[0]
                if q != 'CarPaint': g.put(bev, sh.inputs['Normal'])
            g.t.links.new(sh.outputs[0], g.out.inputs[0])
        sc.cycles.samples = {'base': 32, 'orm': 32, 'normal': 16}[k]; bpy.ops.object.bake(type='NORMAL' if k == 'normal' else 'EMIT', use_clear=True, margin=6)
    print('   bake %.1f s' % (time.time() - t)); bpy.data.objects.remove(fl)
    for k, im in ims.items(): im.filepath_raw = os.path.join(TMP, '%s_%s.%s' % (n, k, 'png' if k == 'paint' else 'jpg')); im.file_format = 'PNG' if k == 'paint' else 'JPEG'; im.save(quality=92)
    for o in pn:  # the paint's place in the shared sheet
        d = uv_layer(o.data); ix = [m.name for m in o.data.materials].index('CarPaint')
        for q in o.data.polygons:
            if q.material_index == ix:
                for li in q.loop_indices: u = d[li].uv; d[li].uv = ((tx + u[0] * tw) / SHEET, (ty + u[1] * th) / SHEET)
    collapse(objs, n)
def pictured(name, base, orm=None, normal=None, emit=None, power=1., alpha=False, rough=.1):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); L = t.links; b = t.nodes.new('ShaderNodeBsdfPrincipled'); L.new(b.outputs[0], t.nodes.new('ShaderNodeOutputMaterial').inputs[0]); tex = lambda im: (lambda n: (setattr(n, 'image', im), n)[1])(t.nodes.new('ShaderNodeTexImage'))
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = 0
    if base: q = tex(base); L.new(q.outputs[0], b.inputs['Base Color']); alpha and L.new(q.outputs[1], b.inputs['Alpha'])
    if orm:
        s = t.nodes.new('ShaderNodeSeparateColor'); L.new(tex(orm).outputs[0], s.inputs[0]); L.new(s.outputs[1], b.inputs['Roughness']); L.new(s.outputs[2], b.inputs['Metallic']); gr = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        if not len(gr.interface.items_tree): gr.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        q = t.nodes.new('ShaderNodeGroup'); q.node_tree = gr; L.new(s.outputs[0], q.inputs[0])
    if normal: q = t.nodes.new('ShaderNodeNormalMap'); L.new(tex(normal).outputs[0], q.inputs['Color']); L.new(q.outputs[0], b.inputs['Normal'])
    if emit: L.new(tex(emit).outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = power
    if alpha: m.surface_render_method = 'BLENDED'
    m.use_backface_culling = not alpha; return m
def loadim(f, data): im = bpy.data.images.load(f, check_existing=False); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; return im
def taxi_sticker():  # black and white band with a made-up tariff; no company
    H, W = 256, 3072; X, Y = np.meshgrid(np.arange(W) + .5, np.arange(H) + .5); k = 38.4; a = np.ones((H, W, 3)) * .62; ch = ((X // k).astype(int) + (Y // k).astype(int)) % 2 == 0; a[ch & ((Y < 2 * k) | (Y > H - 2 * k)) & ((X < 1050) | (X > 2010))] = .012; ink = (.012,) * 3
    stamp(a, lettering('TAXI', 118, gap=1.15), 330, 128, ink) if 0 else None
    for x, t, h in ((1530, 'TAXI', 150),): stamp(a, lettering(t, h, gap=1.12), x, 128, ink)
    for x in (520, 2540): q = lettering('3,90 lei/km', 74); stamp(a, q, x, 128, ink)
    return picture('taxi_sticker', a)
def taxi_sign():
    a = np.ones((128, 512, 3)) * (.62, .50, .10); stamp(a, lettering('TAXI', 78, gap=1.2), 256, 64, (.012, .012, .012)); return picture('taxi_sign', a)
def dots(text, w, h, rows, size=.80):  # dot matrix panel: text set in rows of round amber lamps
    cols = round(rows * w / h); g = np.zeros((rows, cols))
    for t, cx, ht, room in text: q = lettering(t, 8 * ht, 'Arial Narrow Bold.ttf'); H, W = q.shape; H8, W8 = -(-H // 8) * 8, -(-W // 8) * 8; p = np.zeros((H8, W8)); p[H8 - H:, :W] = q; q = p.reshape(H8 // 8, 8, W8 // 8, 8).mean((1, 3)); y0 = max(0, rows - 2 - q.shape[0]) if ht < rows - 4 else (rows - q.shape[0]) // 2; x0 = int(cx * cols - q.shape[1] / 2); g[max(0, y0):y0 + q.shape[0], max(0, x0):x0 + q.shape[1]] = q[:rows, :cols]
    k = 12; Y, X = np.mgrid[0:rows * k, 0:cols * k]; r = np.hypot(X % k - k / 2 + .5, Y % k - k / 2 + .5) / k; lamp = ss(.46, .34, r); on = np.repeat(np.repeat((g > .42).astype(float), k, 0), k, 1); base = np.ones((rows * k, cols * k, 3)) * .006 + lamp[..., None] * .012; glow = (lamp * on)[..., None] * np.array((1, .46, .05)) + .0; return base + glow * .25, glow
def bus_display(): return dots((('368', .115, 15, 0), ('PIAȚA ROMANĂ', .60, 13, 0)), 1.6, .27, 22)
def collapse(objs, n):  # one material for all baked parts, one for all panes, one for all lamp covers
    c, r, nm = plates_picture(); pictured('NumberPlate', picture('plates_color', c, fmt='JPEG'), picture('plates_orm', r, True, 'JPEG'), picture('plates_normal', nm, True, 'JPEG')) if n != 'scooter' else pictured('NumberPlate', picture('plates_square', square_plates(), fmt='JPEG'), rough=.4)
    used = {m.name for o in objs for m in o.data.materials}; pictured('LampLens', picture(n + '_lens', lens_picture()), alpha=True, rough=.05) if LENS else None; pictured('Glass', picture(n + '_glass', glass_picture(PANES)), alpha=True, rough=.045) if 'Glass' in bpy.data.objects else None
    if 'TaxiSignEmissive' in used: im = taxi_sign(); pictured('TaxiSignEmissive', im, emit=im, power=.8, rough=.35)
    if 'BusDisplayEmissive' in used: a, b = bus_display(); pictured('BusDisplayEmissive', picture('bus_base', a), emit=picture('bus_glow', b), power=3.2, rough=.12)
    f = lambda k: os.path.join(TMP, '%s_%s.jpg' % (n, k)); pictured('Parts', loadim(f('base'), False), loadim(f('orm'), True), loadim(f('normal'), True)); to = lambda q: 'Glass' if q in ('GlassFront', 'GlassRear', 'PrivacyGlass') else 'LampLens' if q in ('LensRear', 'LensFront') else q if q in OWN else 'Parts'
    for q in OWN - {'NumberPlate', 'Glass', 'LampLens', 'TaxiSignEmissive', 'BusDisplayEmissive'}:
        if q in bpy.data.materials: m = bpy.data.materials[q]; m.name = q + '_old'; mat(q)
    for me in {o.data for o in objs}:
        old = [m.name.replace('_old', '') for m in me.materials]; new = list(dict.fromkeys(to(q) for q in old)); mi = np.empty(len(me.polygons), int); me.polygons.foreach_get('material_index', mi); mi = np.array([new.index(to(q)) for q in old])[mi]; used = sorted(set(mi)); me.materials.clear()
        for i in used: me.materials.append(bpy.data.materials.get(new[i]) or mat(new[i]))
        me.polygons.foreach_set('material_index', np.array([used.index(i) if i in used else 0 for i in range(len(new))])[mi])
    for o in objs:  # right wheels are mirrored copies of the left ones and use the same place in the picture
        if o.name.startswith('Wheel_') and o.name.endswith('R') and o.name[:-1] + 'L' in bpy.data.objects:
            src = bpy.data.objects[o.name[:-1] + 'L'].data; k = src.name + '_mirrored'; me = bpy.data.meshes.get(k)
            if not me: me = src.copy(); me.name = k; me.transform(Matrix.Scale(-1, 4, (0, 1, 0))); me.flip_normals()
            o.data = me
def sheet():  # all paint masks in one picture: red = shade in corners, green = dust, blue = wear
    a = np.zeros((SHEET, SHEET, 3), np.float32); a[..., 0] = 1
    for n, (x, y, w, h) in TILES.items():
        f = os.path.join(TMP, n + '_paint.png')
        if not os.path.exists(f): print('no mask yet for', n); continue
        im = loadim(f, True); p = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(p); a[y:y + h, x:x + w] = p.reshape(h, w, 4)[..., :3]; bpy.data.images.remove(im)
    im = bpy.data.images.new('sheet', SHEET, SHEET); im.colorspace_settings.name = 'Non-Color'; p = np.ones((SHEET, SHEET, 4), np.float32); p[..., :3] = a; im.pixels.foreach_set(p.ravel()); im.filepath_raw = os.path.join(OUT, 'traffic_paint_mask.png'); im.file_format = 'PNG'; im.save(); print('SHEET', im.filepath_raw)
# ---------- build, check, render ----------
BAKE = '-raw' not in sys.argv; EXTRA = dict(bus=dict(xf=3.30, xr=-2.65, r=.478, rim=.288, L=12, side=[], front=[(1.10, 1.06), (1.09, 2.32), (-1.09, 2.32), (-1.10, 1.06)], back=None), scooter=dict(xf=.718, xr=-.60, r=.232, rim=.152, L=1.9, side=[], front=None, back=None))
NAMES = ['hatchback', 'saloon', 'estate_boxy', 'suv', 'van', 'taxi', 'bus', 'scooter']
def build(n):
    global PAINT
    global PANES; LENS.clear(); bpy.ops.wm.read_factory_settings(use_empty=True); t = time.time(); PAINT = CARS[n]['paint'] if n in CARS else {'bus': (.62, .64, .66), 'scooter': (.03, .16, .17)}[n]; ob = bus() if n == 'bus' else scooter() if n == 'scooter' else car(CARS[n])
    ob.name = 'Body'; c = dict(CARS.get(n, EXTRA.get(n, {}))); PANES = c; print('   shape %.1f s' % (time.time() - t))
    if n == 'taxi': c['sticker'] = (taxi_sticker(), -1.0, .640, .80, .790)
    if BAKE: bake(n, c)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); tri = 0; lo, hi = Vector((9e9,) * 3), Vector((-9e9,) * 3); blo, bhi = lo.copy(), hi.copy()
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
    ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['build']
    if ARGS[0] == 'build':
        for n in [q for q in ARGS[1:] if q[0] != '-'] or NAMES: build(n)
    elif ARGS[0] == 'sheet': sheet()
    else: out = ARGS[2] if len(ARGS) > 2 else os.path.join(REN, 'traffic_%s.png' % ARGS[1]); render(ARGS[1], out, ARGS[3:])
