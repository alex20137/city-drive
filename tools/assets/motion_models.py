"""The small things that move: python3 motion_models.py [out.glb]. Plain Python, no Blender. Writes import/motion/motion.glb.
Metres, Z up, X ahead, Y left. Vertex colours are linear; their alpha says how freely a corner moves (cloth) or whose colour it takes. Everything made here."""
import json, math, os, random, struct, sys
TAU = math.tau
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def add(a, b): return tuple(x + y for x, y in zip(a, b))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def unit(a): l = math.sqrt(sum(x * x for x in a)) or 1; return tuple(x / l for x in a)

class Shape:
    def __init__(s): s.p, s.n, s.t, s.c, s.f = [], [], [], [], []
    def grid(s, rows, col, uv=None, close=False):
        """Rows of points, smooth. Seen from outside the row index grows to the right-hand side of the point index (anticlockwise faces)."""
        a, b = len(rows), len(rows[0]); base = len(s.p); N = [[(0, 0, 0)] * b for _ in rows]
        quads = [(i, j) for i in range(a - 1) for j in range(b if close else b - 1)]
        for i, j in quads:
            q = [(i, j), (i + 1, j), (i + 1, (j + 1) % b), (i, (j + 1) % b)]; P = [rows[u][v] for u, v in q]; n = cross(sub(P[2], P[0]), sub(P[3], P[1]))
            for u, v in q: N[u][v] = add(N[u][v], n)
        for i in range(a):
            for j in range(b): s.p.append(rows[i][j]); s.n.append(unit(N[i][j])); s.t.append(uv(i, j) if uv else (j / b, i / a)); s.c.append(col(i, j) if callable(col) else col)
        k = lambda i, j: base + i * b + j % b
        for i, j in quads: s.f += [(k(i, j), k(i + 1, j), k(i + 1, j + 1)), (k(i, j), k(i + 1, j + 1), k(i, j + 1))]
    def loft(s, rings, col):   # rings along +X, each anticlockwise seen from ahead
        s.grid(rings, col, close=True)
    def tube(s, path, r, col, k=5):
        rows = []
        for i, p in enumerate(path):
            d = unit(sub(path[min(i + 1, len(path) - 1)], path[max(i - 1, 0)])); u = unit(cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))); w = cross(d, u); q = r[i] if isinstance(r, (list, tuple)) else r
            rows.append([tuple(p[m] + q * (u[m] * math.cos(TAU * j / k) + w[m] * math.sin(TAU * j / k)) for m in range(3)) for j in range(k)])
        s.grid(rows, col, close=True)

GREY, DARK, NECK, HEAD, LEG, BAR = (.15, .165, .195, 1), (.045, .05, .06, 1), (.045, .085, .06, 1), (.05, .06, .075, 1), (.27, .035, .028, 0), (.01, .01, .012, 1)
def ring(x, y0, z, ry, rz, k=9): return [(x, ry * math.cos(TAU * i / k), z + rz * math.sin(TAU * i / k)) for i in range(k)]
def turn(p, a, at): c, s_ = math.cos(a), math.sin(a); x, z = p[0] - at[0], p[2] - at[2]; return (at[0] + x * c - z * s_, p[1], at[2] + x * s_ + z * c)

def pigeon(pose):
    s = Shape(); z0 = .115 if pose != 'fly' else 0; tip = {'stand': .24, 'peck': -.32, 'fly': .05}[pose]; at = (0, 0, z0); T = lambda P: [turn((p[0], p[1], p[2] + z0), tip, at) for p in P]
    body = [(-.225, .003, .022, .003), (-.215, .003, .026, .004), (-.13, .004, .028, .010), (-.085, .004, .042, .030), (-.02, 0, .058, .052), (.04, .002, .057, .056), (.085, .012, .040, .044), (.105, .02, .012, .014)]
    tail = lambda i, j: DARK if i < 2 else GREY
    s.loft([T(ring(x, 0, z, a, b)) for x, z, a, b in body], tail)
    neck = {'peck': [(.060, 0, .020), (.095, 0, .040), (.118, 0, .012), (.135, 0, -.035)], 'stand': [(.050, 0, .025), (.082, 0, .066), (.088, 0, .102), (.098, 0, .128)], 'fly': [(.06, 0, .012), (.10, 0, .028), (.125, 0, .036), (.15, 0, .040)]}[pose]
    s.tube(T(neck), [.044, .034, .025, .020], lambda i, j: NECK if i < 3 else HEAD, 8)
    e = T([neck[-1]])[0]; u = unit((.55, 0, -.85)) if pose == 'peck' else (1, 0, -.05); w = unit(cross((0, 1, 0), u)); w = tuple(-q for q in w)
    s.loft([[tuple(e[m] + u[m] * x + (0, 1, 0)[m] * r * math.cos(TAU * i / 8) + w[m] * r * math.sin(TAU * i / 8) for m in range(3)) for i in range(8)] for x, r in ((-.02, .010), (-.008, .021), (.006, .022), (.020, .015), (.027, .007), (.046, .001))], lambda i, j: HEAD if i < 4 else BAR)
    if pose != 'fly':
        for q in (1, -1):   # folded wings with two bars, and the legs
            pts = [(.055, .010), (.045, .038), (-.01, .046), (-.08, .028), (-.175, .004), (-.10, -.010), (-.02, -.022), (.035, -.016)]; out = lambda x: q * (.0600 * math.sqrt(max(.08, 1 - ((x - .01) / .165) ** 2)) + .003); b = len(s.p); n = unit((0, q, .25))
            for x, z in [(-.03, .010)] + pts: s.p.append(T([(x, out(x), z + .004)])[0]); s.n.append(n); s.t.append((0, 0)); s.c.append(GREY if x > -.1 else DARK)
            for i in range(8): a_, b_ = b + 1 + i, b + 1 + (i + 1) % 8; s.f.append((b, a_, b_) if q < 0 else (b, b_, a_))
            for x0 in (-.050, -.088):
                P = T([(x, out(x) + q * .003, z + .004) for x, z in ((x0, -.012), (x0 + .013, -.015), (x0 - .004, .030), (x0 - .017, .026))]); s.grid([[P[0], P[1]], [P[3], P[2]]] if q > 0 else [[P[1], P[0]], [P[2], P[3]]], BAR)
            s.tube([(.004, q * .020, .085), (.002, q * .021, .040), (.006, q * .021, .004)], .0042, LEG, 4)
            for t in (-32, 0, 32, 180): c = math.radians(t); l = .030 if t != 180 else .014; s.tube([(.006, q * .021, .004), (.006 + l * math.cos(c), q * .021 + l * math.sin(c), .003)], .0028, LEG, 3)
    else:   # open wings, flat; the material beats them
        for q in (1, -1):
            sp = [(.03, .070, -.060, .012), (.12, .092, -.052, .018), (.20, .082, -.060, .014), (.27, .040, -.070, .006), (.325, -.030, -.075, 0)]
            rows = [[(a + (b - a) * m / 3, q * y, z + (.006 if m in (1,) else 0)) for m in range(4)] for y, a, b, z in sp]; col = lambda i, j: DARK if i > 2 or j == 3 else BAR if j == 2 and i < 3 else GREY
            s.grid(rows if q < 0 else [r[::-1] for r in rows], col if q < 0 else (lambda i, j: col(i, 3 - j)))
        s.grid([[(-.16, -.02, .008), (-.16, .02, .008)], [(-.275, -.058, .004), (-.275, .058, .004)]], DARK)
    return s
def far():
    s = Shape(); c = (.012, .012, .014, 1); s.loft([ring(x, 0, 0, r, r * .9, 5) for x, r in ((-.17, .012), (-.05, .045), (.09, .045), (.19, .022), (.24, .002))], c); s.grid([[(-.12, -.02, 0), (-.12, .02, 0)], [(-.27, -.06, 0), (-.27, .06, 0)]], c)
    for q in (1, -1):
        rows = [[(a, q * y, 0), (b, q * y, 0)] for y, a, b in ((.03, .09, -.07), (.20, .13, -.06), (.36, .07, -.07), (.47, -.04, -.075))]; s.grid(rows if q < 0 else [r[::-1] for r in rows], c)
    return s
def leaf():
    s = Shape(); s.grid([[(-.036, -.004, .006), (-.036, 0, .004), (-.036, .004, .006)], [(-.010, -.026, .012), (-.012, 0, 0), (-.010, .024, .008)], [(.018, -.018, .010), (.016, 0, .002), (.018, .020, .014)], [(.042, -.002, .012), (.042, 0, .010), (.042, .002, .012)]], (1, 1, 1, 1)); return s
def bag():
    s = Shape(); r = random.Random(4); rows = []; bump = [[r.uniform(.72, 1.18) for _ in range(11)] for _ in range(8)]
    for i in range(8):
        z = .012 + .30 * (i / 7) ** .9; w = (.05, .125, .145, .14, .125, .10, .085, .10)[i]; rows.append([(w * bump[i][j] * math.cos(TAU * j / 11), .72 * w * bump[(i + 3) % 8][j] * math.sin(TAU * j / 11), z + .018 * bump[i][(j * 3) % 11]) for j in range(11)])
    s.grid(rows[::-1], (.52, .52, .50, .5), close=True)
    for q in (1, -1): s.grid([[(-.05, q * .05, .30), (-.03, q * .05, .30)], [(-.03, q * .06, .40), (-.012, q * .055, .385)], [(.03, q * .06, .40), (.012, q * .055, .385)], [(.05, q * .05, .30), (.03, q * .05, .30)]], (.5, .5, .48, .5))
    return s
def flag():
    s = Shape(); d = unit((1, 0, .78)); at = lambda q: tuple(d[m] * q for m in range(3)); s.tube([at(0), at(1.42)], .014, (.30, .29, .27, 0), 6); s.tube([at(1.42), at(1.46)], .022, (.45, .33, .10, 0), 6)
    rows = []
    for i in range(12):
        t = i / 11; g = 1 - .38 * t ** .6; rows.append([(lambda q: (at(q)[0], .055 * t ** .5 * math.sin(j * 1.75 + .7) + .02 * math.sin(3 * t + j), at(q)[2] - .012 - 1.30 * t + .10 * t * (j / 9 - .5)))(.95 + (j / 9 - .5) * .86 * g) for j in range(10)])
    s.grid(rows, lambda i, j: (1, 1, 1, .02 + .98 * (i / 11)), uv=lambda i, j: ((i + .02) / 11.04, j / 9)); return s
def tarp():
    s = Shape(); r = random.Random(9); nx, ny = 17, 13; lump = [(r.uniform(-.55, .55), r.uniform(-.28, .28), r.uniform(.16, .30), r.uniform(.06, .16)) for _ in range(9)]; rows = []
    for i in range(nx):
        row = []
        for j in range(ny):
            u, v = i / (nx - 1) * 2 - 1, j / (ny - 1) * 2 - 1; e = max(abs(u), abs(v)); x, y = .78 * math.copysign(min(1, abs(u) * 1.18), u), .43 * math.copysign(min(1, abs(v) * 1.22), v); top = .52 + sum(h * math.exp(-((x - a) ** 2 + (y - b) ** 2) / q ** 2) for a, b, q, h in lump)
            k = min(1, max(0, (e - .80) / .20)); fold = .035 * math.sin(9 * x + 13 * y) * k; row.append((x * (1 + .10 * k) + fold, y * (1 + .16 * k) + fold, top * (1 - k) + .012 * k + .02 * math.sin(5 * x + 3 * y) * (1 - k)))
        rows.append(row)
    s.grid(rows, lambda i, j: (1, 1, 1, .10 + .9 * max(0, (max(abs(i / 8 - 1), abs(j / 6 - 1)) - .74) / .26)), uv=lambda i, j: (i * .1, j * .1))
    for a, b in ((-.5, .1), (.42, -.12)): s.grid([[(a - .10, b - .05, .60), (a - .10, b + .05, .60)], [(a, b - .05, .72), (a, b + .05, .72)], [(a + .10, b - .05, .60), (a + .10, b + .05, .60)]], (.17, .055, .03, 0))
    return s
def umbrella():
    s = Shape(); k = 16; rows = [[(q * math.cos(TAU * j / k) * f, q * math.sin(TAU * j / k) * f, z + (.0 if j % 2 == 0 else -.0)) for j in range(k) for f in [1 if j % 2 == 0 else g]] for q, z, g in ((.51, 1.935, .90), (.37, 2.045, .94), (.20, 2.115, .97), (.012, 2.145, 1))]; rows = [r_ for r_ in rows]
    s.grid(rows, (1, 1, 1, 1), close=True); s.tube([(0, 0, 1.02), (0, 0, 2.13)], .006, (.12, .12, .12, 0), 4); s.tube([(0, 0, .98), (0, 0, 1.10)], .013, (.02, .015, .01, 0), 5); s.tube([(0, 0, 2.14), (0, 0, 2.19)], .005, (.12, .12, .12, 0), 4); return s
def puff():
    s = Shape(); s.grid([[(0, -.5, .5), (0, .5, .5)], [(0, -.5, -.5), (0, .5, -.5)]][::-1], (1, 1, 1, 1), uv=lambda i, j: (j, i)); return s

ALL = [('Pigeon_Stand', pigeon('stand'), 'MotionBird'), ('Pigeon_Peck', pigeon('peck'), 'MotionBird'), ('Pigeon_Fly', pigeon('fly'), 'MotionWing'), ('Bird_Far', far(), 'MotionWing'), ('Leaf_Dry', leaf(), 'MotionLeaf'), ('Plastic_Bag', bag(), 'MotionBag'),
       ('Flag', flag(), 'MotionFlag'), ('Tarpaulin', tarp(), 'MotionTarp'), ('Umbrella', umbrella(), 'MotionUmbrella'), ('Puff', puff(), 'MotionPuff')]
def write(path):
    blob, views, acc, meshes, nodes, mats = bytearray(), [], [], [], [], []
    def put(data, kind, comp, n, lo=None, hi=None, target=34962):
        while len(blob) % 4: blob.append(0)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(data), target=target)); blob.extend(data); a = dict(bufferView=len(views) - 1, componentType=comp, count=n, type=kind)
        if lo: a.update(min=lo, max=hi)
        acc.append(a); return len(acc) - 1
    for name, s, mat in ALL:
        if mat not in mats: mats.append(mat)
        P = [(x, z, -y) for x, y, z in s.p]; N = [(x, z, -y) for x, y, z in s.n]; f = lambda R: struct.pack('<%df' % (len(R) * len(R[0])), *(v for r in R for v in r)); lo = [min(p[i] for p in P) for i in range(3)]; hi = [max(p[i] for p in P) for i in range(3)]
        lo, hi = [struct.unpack('<f', struct.pack('<f', v))[0] for v in lo], [struct.unpack('<f', struct.pack('<f', v))[0] for v in hi]
        at = dict(POSITION=put(f(P), 'VEC3', 5126, len(P), lo, hi), NORMAL=put(f(N), 'VEC3', 5126, len(N)), TEXCOORD_0=put(f(s.t), 'VEC2', 5126, len(P)), COLOR_0=put(f(s.c), 'VEC4', 5126, len(P)))
        I = [i for t in s.f for i in t]; ind = put(struct.pack('<%dI' % len(I), *I), 'SCALAR', 5125, len(I), target=34963); meshes.append(dict(name=name, primitives=[dict(attributes=at, indices=ind, material=mats.index(mat))])); nodes.append(dict(name=name, mesh=len(nodes)))
    j = dict(asset=dict(version='2.0', generator='motion_models.py'), scene=0, scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes, materials=[dict(name=m, doubleSided=True, pbrMetallicRoughness=dict(metallicFactor=0)) for m in mats], accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(blob))])
    t = json.dumps(j, separators=(',', ':')).encode(); t += b' ' * (-len(t) % 4); blob.extend(b'\0' * (-len(blob) % 4)); os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(t) + len(blob)) + struct.pack('<II', len(t), 0x4E4F534A) + t + struct.pack('<II', len(blob), 0x004E4942) + blob)
if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__)); path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, '..', '..', 'import', 'motion', 'motion.glb'); write(path)
    for n, s, _ in ALL: print('%-14s %4d triangles, %s to %s' % (n, len(s.f), [round(min(p[i] for p in s.p), 2) for i in range(3)], [round(max(p[i] for p in s.p), 2) for i in range(3)]))
