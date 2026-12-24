"""seam_view.py <PiataRomanaGround.glb> <plan.ppm of plan_view> <centre x> <centre y> <width m> <out.ppm>: lays the hand-made ground into the picture, to check that streets meet at the edge."""
import json, struct, sys
glb, plan, cx, cy, W, out = sys.argv[1], sys.argv[2], *map(float, sys.argv[3:6]), sys.argv[6]
b = open(glb, 'rb').read(); n = struct.unpack_from('<I', b, 12)[0]; j = json.loads(b[20:20 + n]); o = 28 + n
def acc(i):
    a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; at = o + v.get('byteOffset', 0) + a.get('byteOffset', 0); k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]; f = {5126: 'f', 5125: 'I', 5123: 'H', 5121: 'B'}[a['componentType']]
    r = struct.unpack_from('<%d%s' % (a['count'] * k, f), b, at); return r if k == 1 else [r[q:q + k] for q in range(0, len(r), k)]
p = open(plan, 'rb').read(); head = p.split(b'\n', 1)[0]; N = int(head.split()[1]); px = bytearray(p[len(head) + 1:]); s = N / W
look = {'Asphalt': (70, 70, 110), 'Paving': (190, 170, 170), 'Kerbstone': (230, 210, 210), 'Lawns': (80, 130, 60)}
tris = []
for m in j['meshes']:
    for q in m['primitives']:
        name = j['materials'][q['material']]['name'] if 'material' in q else ''; pos = acc(q['attributes']['POSITION']); idx = acc(q['indices'])
        for t in range(0, len(idx), 3):
            v = [pos[i] for i in idx[t:t + 3]]; tris.append((max(c[1] for c in v) + (.5 if 'paint' in name else 0), look.get(name, (255, 255, 255) if 'paint' in name else (120, 160, 90)), [((c[0] - cx) * s + N / 2, (c[2] + cy) * s + N / 2) for c in v]))
tris.sort(key=lambda t: t[0])
for _, c, v in tris:
    (ax, ay), (bx, by), (dx, dy) = v; A = (bx - ax) * (dy - ay) - (dx - ax) * (by - ay)
    if abs(A) < 1e-9: continue
    for y in range(max(0, int(min(ay, by, dy))), min(N - 1, int(max(ay, by, dy))) + 1):
        for x in range(max(0, int(min(ax, bx, dx))), min(N - 1, int(max(ax, bx, dx))) + 1):
            X, Y = x + .5, y + .5; u = ((bx - X) * (dy - Y) - (dx - X) * (by - Y)) / A; w = ((dx - X) * (ay - Y) - (ax - X) * (dy - Y)) / A
            if u >= 0 and w >= 0 and u + w <= 1: k = 3 * (y * N + x); px[k:k + 3] = bytes(c)
open(out, 'wb').write(head + b'\n' + px)
