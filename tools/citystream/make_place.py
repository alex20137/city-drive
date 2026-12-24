"""Cuts the hand-made square out of its made-up surroundings, so that it can stand inside the generated city.
blender -b -P make_place.py -- <unreal/import folder> <out folder>
Writes <out>/piata_romana.json (outline of the ground in metres, and the map numbers of the houses the square brings itself) and <out>/PiataRomanaGround.glb
(ground, road paint and lawns up to that outline). The files of the hand-made square are only read."""
import bpy, bmesh, glob, json, math, os, sys

SOURCE, OUT = sys.argv[sys.argv.index('--') + 1:][:2]
CX, CY, R, N = -50.0, 25.0, 224.0, 48   # the middle and radius of build_scene.py, a little less than its 230 m
edge = [(CX + R * math.cos(i * math.tau / N), CY + R * math.sin(i * math.tau / N)) for i in range(N)]
# Where a street of the square ends early or runs along the edge, the edge moves inwards, so that every street crosses it nearly at a right angle: direction, distance.
for angle, far in ((145, 168), (0, 178), (180, 178), (225, 195)):
    nx, ny = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    side = [(x - CX) * nx + (y - CY) * ny - far for x, y in edge]
    cut = []
    for i, (p, d) in enumerate(zip(edge, side)):
        q, e = edge[(i + 1) % len(edge)], side[(i + 1) % len(edge)]
        if d <= 0: cut.append(p)
        if (d < 0) != (e < 0): cut.append((p[0] + (q[0] - p[0]) * d / (d - e), p[1] + (q[1] - p[1]) * d / (d - e)))
    edge = cut
edge = [(round(x, 2), round(y, 2)) for x, y in edge]
N = len(edge)

clean = json.load(open(os.path.join(SOURCE, 'piata_romana_clean.json')))
ids = set()
for b in clean['buildings']:
    p = b['p'][:-1] if b['p'][0] == b['p'][-1] else b['p']
    if math.hypot(sum(q[0] for q in p) / len(p) - CX, sum(q[1] for q in p) / len(p) - CY) < 230: ids.add(b['id'])
for path in glob.glob(os.path.join(SOURCE, 'buildings', '*.json')):
    for b in json.load(open(path)): ids.update(b.get('osm_ids', []))
json.dump({'name': 'Piata Romana', 'who': 'outline: made by hand; numbers: OpenStreetMap', 'outline': edge, 'osm_ids': sorted(ids)}, open(os.path.join(OUT, 'piata_romana.json'), 'w'))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(SOURCE, 'PiataRomana.glb'))
keep = []
for o in list(bpy.context.scene.objects):
    if o.type != 'MESH' or o.name not in ('Ground', 'Markings', 'Lawns'): bpy.data.objects.remove(o); continue
    o.data.transform(o.matrix_world); o.matrix_world.identity()
    m = bmesh.new(); m.from_mesh(o.data); before = len(m.faces)
    for i, a in enumerate(edge):   # the outline is convex, so one cut after the other leaves the inside
        b = edge[(i + 1) % N]
        bmesh.ops.bisect_plane(m, geom=m.verts[:] + m.edges[:] + m.faces[:], dist=1e-5, plane_co=(*a, 0), plane_no=(b[1] - a[1], -(b[0] - a[0]), 0), clear_outer=True)
    m.to_mesh(o.data); m.free(); o.name = o.data.name = 'Square_' + o.name; keep.append(o)
    print('PLACE', o.name, before, 'faces, now', len(o.data.polygons))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'PiataRomanaGround.glb'), export_format='GLB', export_yup=True)
print('PLACE', len(ids), 'houses replaced')
