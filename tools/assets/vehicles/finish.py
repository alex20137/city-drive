"""Turns a built vehicle into what the game needs: few parts, few materials, and shade, dust and tint stored in the corners of the faces instead of pictures.
Colour layer: red = open sky seen from here (shade in corners and under the car), green = road dust, blue = how see-through a pane is, alpha = 1.
UV of the slot "VehParts" = its place in the palette picture (16 x 8 fields)."""
import math, os, time
import bpy, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import lib as t
LAMPS = {'HeadlightEmissive', 'TaillightEmissive', 'BrakeLightEmissive', 'IndicatorLeftEmissive', 'IndicatorRightEmissive'}
PANES = {'Glass': .52, 'PrivacyGlass': .90, 'GlassFront': .34, 'GlassRear': .56, 'LampLens': .07, 'LensFront': .07, 'LensRear': .10, 'LensRed': .55, 'LensSmoke': .35}
OWN = LAMPS | {'CarPaint', 'NumberPlate', 'NumberPlateSquare', 'TaxiSignEmissive', 'BusDisplayEmissive', 'Livery'}
COLS, ROWS = 16, 8
def palette():
    names = [n for n in t.SPEC if n not in OWN and n not in PANES]
    return {n: i for i, n in enumerate(names)}
def palette_pictures():
    p = palette(); assert len(p) <= COLS * ROWS, len(p); C = np.zeros((ROWS, COLS, 3)); O = np.ones((ROWS, COLS, 3)) * .5
    for n, i in p.items(): c, r, m, _ = t.SPEC[n]; C[i // COLS, i % COLS] = c; O[i // COLS, i % COLS] = (1 if n in ('Tyre', 'Tread', 'Rim', 'RimDark', 'Underbody', 'Rubber', 'BrakeDisc', 'Caliper') else 0, r, m)
    big = lambda a: np.repeat(np.repeat(a, 8, 0), 8, 1); old = t.TMP; t.TMP = os.path.join(t.HERE, 'tex'); t.picture('veh_palette_color', big(C)); t.picture('veh_palette_orm', big(O), True); t.TMP = old
def halton(i, b):
    f, r = 1, 0
    while i: f /= b; r += f * (i % b); i //= b
    return r
RAYS = [(math.sqrt(1 - u) * math.cos(v), math.sqrt(1 - u) * math.sin(v), math.sqrt(u)) for u, v in ((halton(i, 2) * .98 + .01, halton(i, 3) * math.tau) for i in range(1, 29))]
def shade(objs):
    """How much of the sky each corner sees, traced against the whole vehicle and the road under it. Glass lets light through."""
    V, F = [], []
    for o in objs:
        if o.name.startswith('Glass'): continue
        k = len(V); M = o.matrix_world; V += [M @ v.co for v in o.data.vertices]; F += [tuple(k + i for i in q.vertices) for q in o.data.polygons]
    k = len(V); V += [Vector(c) for c in ((-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0))]; F.append((k, k + 1, k + 2, k + 3)); road = len(F) - 1; tree = BVHTree.FromPolygons(V, F); memo = {}
    def at(p, n):
        key = (round(p.x, 3), round(p.y, 3), round(p.z, 3), round(n.x, 1), round(n.y, 1), round(n.z, 1)); a = memo.get(key)
        if a is not None: return a
        u = Vector((0, 0, 1)) if abs(n.z) < .9 else Vector((1, 0, 0)); a1 = n.cross(u).normalized(); a2 = n.cross(a1); s = 0; q = p + n * .004
        for x, y, z in RAYS:
            d = a1 * x + a2 * y + n * z; h = tree.ray_cast(q, d, 1.6)
            if h[0] is None: s += 1
            else: e = h[3]; s += min(1, e / 1.6) ** .8 * (.9 if h[2] == road else .55)
        memo[key] = a = s / len(RAYS); return a
    return at
def dust(p, n, L, W, wheels):
    """Dust gathers low on the sides, on the tail and behind the wheels."""
    z = p.z; s = 1 - t.ss(.22, .72, z); a = .75 * s * max(.35, 1 - abs(n.z)); a += .45 * (1 - t.ss(.3, 1.3, z)) * t.ss(-L / 2 + .5, -L / 2 + .05, p.x)
    for x, r in wheels:
        d = math.hypot(p.x - (x - r * .9), z - r * .8); a += .55 * math.exp(-(d / .34) ** 2)
    return float(min(1, a + .10 * max(0, n.z)))
def finish(name, L, W, keep=()):
    t0 = time.time(); bpy.context.view_layer.update(); D = bpy.data.objects; pal = palette()
    def merge(into, *names):
        obs = [D[n] for n in names if n in D]
        if not obs: return
        base = D.get(into)
        if base is None: base = obs.pop(0); base.name = into
        for o in obs: m = o.matrix_world.copy(); o.parent = None; o.matrix_world = m
        bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.update()
        for o in obs + [base]: o.select_set(True)
        for c in [c for o in obs for c in o.children]: m = c.matrix_world.copy(); c.parent = base; c.matrix_world = m
        bpy.context.view_layer.objects.active = base; bpy.ops.object.join() if obs else None
    merge('Body', 'Interior', 'SteeringWheel', 'Lights_Reverse', 'Steering', 'Extra'); merge('Glass', 'Lights_Lens')
    if 'Glass' in D and D['Glass'].parent is None: D['Glass'].parent = D['Body']
    bpy.context.view_layer.update(); objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']; at = shade(objs); wh = sorted({(round(o.matrix_world.translation.x, 2), round(o.matrix_world.translation.z, 2)) for o in objs if o.name.startswith('Wheel_')}); done = set()
    for o in objs:
        me = o.data
        if me.name in done: continue
        done.add(me.name); M = o.matrix_world; R = M.to_3x3(); names = [m.name.split('.')[0] for m in me.materials]; names = ['NumberPlateSquare' if n == 'NumberPlate' and name.startswith('scooter') else n for n in names]; new = []; to = {}
        for i, n in enumerate(names):
            k = 'VehGlass' if n in PANES else n if n in OWN else 'VehParts'
            if k not in new: new.append(k)
            to[i] = new.index(k)
        uv = (me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap')).data; N = [q.vector.copy() for q in me.corner_normals]; col = np.ones((len(me.loops), 4), np.float32); P = [M @ v.co for v in me.vertices]; wheel = o.name.startswith('Wheel_')
        fix = []
        for p in me.polygons:
            n = names[p.material_index]; cell = pal.get(n)
            for li, vi in zip(p.loop_indices, p.vertices):
                w, nn = P[vi], (R @ N[li]).normalized()
                if cell is not None: uv[li].uv = ((cell % COLS + .5) / COLS, 1 - (cell // COLS + .5) / ROWS)
                if n in ('NumberPlate', 'NumberPlateSquare') and n == 'NumberPlate': c = uv[p.loop_indices[0]].uv if li == p.loop_indices[0] else c; q = uv[li].uv; f0 = sum((uv[i].uv.x for i in p.loop_indices)) / len(p.loop_indices) if li == p.loop_indices[0] else f0; f1 = sum((1 - uv[i].uv.y for i in p.loop_indices)) / len(p.loop_indices) if li == p.loop_indices[0] else f1; new_uv = (q.x - .5 * (f0 > .5), q.y + int(f1 * 8) / 8); fix.append((li, new_uv))
                if n in PANES: uv[li].uv = (PANES[n], 0.0 if n == 'LensRed' else 1.0)
                a = at(w, nn) if n not in PANES else 1; g = dust(w, nn, L, W, wh) if not wheel else .55 + .35 * (nn.y * w.y < 0)
                if n in ('Interior', 'Seat', 'Headliner', 'Card', 'BusSeat', 'BusPole', 'Skin', 'Hair', 'Jacket', 'Shirt', 'Belt', 'Bag', 'Trousers', 'Dash') and not o.name.startswith('Rider'): g = .05
                col[li] = (a, g, PANES.get(n, 1), 1)
        for n in ('TaxiSignEmissive',):
            if n in names:
                ls = [(li, P[vi], (R @ p.normal).x) for p in me.polygons if names[p.material_index] == n for li, vi in zip(p.loop_indices, p.vertices)]; y0, y1, z0, z1 = min(q[1].y for q in ls), max(q[1].y for q in ls), min(q[1].z for q in ls), max(q[1].z for q in ls); w_ = (z1 - z0) / (y1 - y0) * 4
                for li, q, nx in ls: u = (q.y - y0) / (y1 - y0); u = u if nx > 0 else 1 - u; uv[li].uv = (.5 + (u - .5) * .55, (q.z - z0) / (z1 - z0))
        for li, q in fix: uv[li].uv = q
        mi = [to[p.material_index] for p in me.polygons]; me.materials.clear()
        for k in new:
            m = bpy.data.materials.get(k) or bpy.data.materials.new(k); me.materials.append(m)
        me.polygons.foreach_set('material_index', mi); ca = me.color_attributes.get('Col') or me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER'); ca.data.foreach_set('color', col.ravel()); me.color_attributes.active_color = ca; me.color_attributes.render_color_index = 0
    fn = os.path.join(t.HERE, 'out', 'traffic_%s.glb' % name); tri = 0; info = []
    for o in objs: o.data.calc_loop_triangles(); tri += len(o.data.loop_triangles); info.append('%s:%d/%d' % (o.name, len(o.data.loop_triangles), len(o.data.materials)))
    for m in bpy.data.materials: m.use_nodes = True
    bpy.ops.export_scene.gltf(filepath=fn, export_format='GLB', export_yup=True, export_apply=False, export_animations=False, export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_active_vertex_color_when_no_material=True, export_image_format='NONE')
    print('BUILT %-14s %6d tris %5.1f s %.1f MB  %s' % (name, tri, time.time() - t0, os.path.getsize(fn) / 1e6, ' '.join(info)), flush=True)
