"""Where the street furniture of Piata Romana stands, and the trolleybus wires above it.

python3 place_furniture.py                      writes import/furniture.json, prints the tests, draws renders/furniture/plan.png (plan needs Pillow)
Blender -b -P place_furniture.py -- --wires     writes import/assets/trolley_wires.glb, in world coordinates
Blender -b -P place_furniture.py -- --view 1|2|3    renders renders/furniture/view_<n>.png from 1.2 m above the road

Frame: metres, x east, y north, z up. h turns a model as built (x east, y north) anticlockwise, in radians.
Every item says how sure its place is. stated: a mapped coordinate, moved at most 1.5 m. inferred: read from photos, or a mapped
coordinate that had to move further because the simplified road of the game covers it. guessed: a sensible place, no evidence for the spot.
Lanes, which the sight test needs, come from the roads in piata_romana_clean.json if they carry them, else from ../data/bucuresti.json.
Map data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import sys; sys.dont_write_bytecode = True
import json, math, os, struct, array, collections, random
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); IMP = os.path.join(ROOT, 'import'); REN = os.path.join(ROOT, 'renders', 'furniture')
C = json.load(open(os.path.join(IMP, 'piata_romana_clean.json'), encoding='utf8')); CX, CY, RAD, KERB = -50., 25., 230., .13
hyp, cos, sin, atan2, pi = math.hypot, math.cos, math.sin, math.atan2, math.pi
near = lambda x, y, r=RAD: hyp(x - CX, y - CY) < r

# ------------------------------------------------------------------ the ground: signed distances to carriageways and buildings, crossings
CELL = 8.
class Grid:
    def __init__(s): s.c = collections.defaultdict(list)
    def put(s, o, x0, y0, x1, y1, m):
        for i in range(int((x0 - m) // CELL), int((x1 + m) // CELL) + 1):
            for j in range(int((y0 - m) // CELL), int((y1 + m) // CELL) + 1): s.c[i, j].append(o)
    def at(s, x, y): return s.c.get((int(x // CELL), int(y // CELL)), ())
REACH = 30.; SEG = Grid(); BLD = Grid(); ROADS = {r['id']: r for r in C['roads']}
for r in C['roads']:
    for a, b in zip(r['p'], r['p'][1:]):
        if min(hyp(a[0] - CX, a[1] - CY), hyp(b[0] - CX, b[1] - CY)) < 420: SEG.put((*a, b[0] - a[0], b[1] - a[1], r['w'] / 2, r['id']), min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]), r['w'] / 2 + REACH)
for f in C['fills']: SEG.put((f['x'] - .6 * cos(f['h']) , f['y'] - .6 * sin(f['h']), 1.2 * cos(f['h']), 1.2 * sin(f['h']), -(f['w'] / 2 + .2), 0), f['x'], f['y'], f['x'], f['y'], f['w'] + REACH)
def rd(x, y):
    """Distance to the nearest carriageway edge, negative on the road. Same shapes as tools/build_scene.py: capsules along each road, and the fill rectangles."""
    best = REACH
    for ax, ay, dx, dy, w, _ in SEG.at(x, y):
        q = dx * dx + dy * dy or 1e-9; t = ((x - ax) * dx + (y - ay) * dy) / q
        if w < 0: l = math.sqrt(q); u = max(-t * l, (t - 1) * l); v = abs((x - ax) * dy - (y - ay) * dx) / l + w; d = max(u, v) if u < 0 or v < 0 else hyp(u, v)
        else: t = max(0., min(1., t)); d = hyp(x - ax - t * dx, y - ay - t * dy) - w
        if d < best: best = d
    return best
def grad(x, y, e=.06):
    gx, gy = rd(x + e, y) - rd(x - e, y), rd(x, y + e) - rd(x, y - e); l = hyp(gx, gy) or 1e-9; return gx / l, gy / l
for b in C['buildings']:
    p = b['p'][:-1] if b['p'][0] == b['p'][-1] else b['p']; xs, ys = [q[0] for q in p], [q[1] for q in p]
    if near((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 330): BLD.put((p, b['id'], b['h']), min(xs), min(ys), max(xs), max(ys), 12)
def bd(x, y, what=False):
    """Distance to the nearest building wall, negative inside; None-like 12 beyond that."""
    best, who = 12., None
    for p, i, h in BLD.at(x, y):
        ins = False; d = 1e9; k = len(p)
        for j in range(k):
            ax, ay = p[j - 1]; bx, by = p[j]; ex, ey = bx - ax, by - ay; t = max(0., min(1., ((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey or 1e-9))); d = min(d, hyp(x - ax - t * ex, y - ay - t * ey))
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax: ins = not ins
        d = -d if ins else d
        if d < best: best, who = d, (i, h)
    return (best, who) if what else best
def inpoly(x, y, p):
    ins = False
    for (ax, ay), (bx, by) in zip(p[-1:] + p[:-1], p):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax: ins = not ins
    return ins
green = lambda x, y: any(inpoly(x, y, g) for g in C['green'])
def crossings():
    s = [q for q in C['quads'] if q[6] == 'white' and abs(q[3] - 4) < .01 and abs(q[4] - .5) < .01]; out = []
    while s:
        g = [s.pop()]
        for q in g:
            for o in [o for o in s if abs(o[2] - q[2]) < .01 and hyp(o[0] - q[0], o[1] - q[1]) < 1.15]: s.remove(o); g.append(o)
        x, y, h = sum(q[0] for q in g) / len(g), sum(q[1] for q in g) / len(g), g[0][2]; out.append((x, y, h, len(g) - .5))
    return out
CROSS = crossings()
def oncross(x, y, m=0.):
    for cx, cy, h, w in CROSS:
        a, b = (x - cx) * cos(h) + (y - cy) * sin(h), (x - cx) * sin(h) - (y - cy) * cos(h)
        if abs(a) < 2.1 + m and abs(b) < w / 2 + 2.6 + m: return True
    return False

ISLAND = {}
def island(x, y, s=.5):
    """The traffic island or median that x, y stands on, as a set of half metre cells; None on a pavement, which is ground that reaches a building."""
    k0 = (round(x / s), round(y / s))
    if k0 in ISLAND: return ISLAND[k0]
    seen = {k0}; todo = [k0]; got = None
    for k in todo:
        if k in ISLAND: got = ISLAND[k]; break
        if bd(k[0] * s, k[1] * s) < .6: break
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (k[0] + d[0], k[1] + d[1])
            if q not in seen and rd(q[0] * s, q[1] * s) > 0: seen.add(q); todo.append(q)
        if len(todo) > 12000: got = frozenset(todo); break            # a median that runs out of the map: no building in 3,000 square metres
    else: got = frozenset(todo)
    for k in seen: ISLAND[k] = got
    return got
def lanes():
    """{way: (lanes on one side, one way, lane width, shift)}: which lines drivers follow on a road. Same sums as Edge in js/city.js."""
    path = os.path.join(ROOT, '..', 'data', 'bucuresti.json'); ways = {w['id']: w for w in json.load(open(path, encoding='utf8'))['ways']} if os.path.exists(path) else {}; out = {}
    for r in C['roads']:
        w = r if 'lanes' in r else ways.get(r['id'], {}); n = w.get('lanes') or max(1, round(r['w'] / 3.3)); one = w.get('one', 1); out[r['id']] = (n if one else max(1, n // 2), one, w.get('lw') or r['w'] / n, (w.get('pl', 0) - w.get('pr', 0)) * 1.05)
    return out
LANES = lanes()
def approach(g, back=60., step=2.):
    """Where drivers' eyes are on the way to a signal or sign at g: one list per lane of (x, y, metres before it), the nearest first. Follows the roads upstream."""
    lists = collections.defaultdict(list); wrap = lambda a: (a + pi) % (2 * pi) - pi
    def walk(r, d, i, x, y, done, depth):    # up the road from point x, y on its segment i, driven along d
        p = r['p'] if d > 0 else r['p'][::-1]; n, one, lw, sh = LANES[r['id']]; next_ = math.ceil((done + .01) / step) * step
        while i >= 0 and done < back:
            (ax, ay) = p[i]; l = hyp(x - ax, y - ay)
            if l > 1e-6:
                ux, uy = (x - ax) / l, (y - ay) / l
                while next_ <= min(done + l, back):
                    t = next_ - done
                    for k in range(n):
                        o = ((n / 2 - .5 - k) if one else (n - .5 - k)) * lw + sh * d - .35; lists[r['id'], d, k].append((x - ux * t + uy * o, y - uy * t - ux * o, next_))       # the driver sits 35 cm left of the middle of the lane
                    next_ += step
            done += l; x, y = ax, ay; i -= 1
        if done < back - 1 and depth < 3:
            h = atan2(p[1][1] - p[0][1], p[1][0] - p[0][0]); ups = []
            for q in C['roads']:
                for e in (1, -1):
                    if e < 0 and LANES[q['id']][1] or q is r: continue
                    v = q['p'] if e > 0 else q['p'][::-1]; m = hyp(v[-1][0] - p[0][0], v[-1][1] - p[0][1])
                    if m < 4 and abs(wrap(atan2(v[-1][1] - v[-2][1], v[-1][0] - v[-2][0]) - h)) < 1.: ups.append((m, q, e, v))
            for m, q, e, v in ups:
                if m < min(u[0] for u in ups) + .5: walk(q, e, len(v) - 2, *v[-1], done, depth + 1)
    best = None
    for r in C['roads']:
        for d in (1, -1):
            if d < 0 and LANES[r['id']][1]: continue
            p = r['p'] if d > 0 else r['p'][::-1]
            for i, (a, b) in enumerate(zip(p, p[1:])):
                q = hyp(b[0] - a[0], b[1] - a[1])
                if q < .01 or abs(wrap(atan2(b[1] - a[1], b[0] - a[0]) - g['h'])) > .9: continue
                t = max(0, min(1, ((g['x'] - a[0]) * (b[0] - a[0]) + (g['y'] - a[1]) * (b[1] - a[1])) / q / q)); x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t; m = hyp(g['x'] - x, g['y'] - y) + abs(wrap(atan2(b[1] - a[1], b[0] - a[0]) - g['h'])) * .3 - t * .01
                if m < 3 and (best is None or m < best[0]): best = (m, r, d, i, x, y)
    if best: walk(*best[1:], 0., 0)
    return {k: sorted(set(v), key=lambda q: q[2]) for k, v in lists.items()}

# ------------------------------------------------------------------ the models: what each covers on the ground, read from its file
def glb(path):
    raw = open(path, 'rb').read(); n = struct.unpack('<I', raw[12:16])[0]; return json.loads(raw[20:20 + n]), raw, 28 + n
def low_points(path, z0, z1, height=False):
    j, raw, base = glb(path); out = []
    def walk(i, o):
        n = j['nodes'][i]; t = n.get('translation', (0, 0, 0)); o = [o[k] + t[k] for k in range(3)]
        if 'mesh' in n:
            for p in j['meshes'][n['mesh']]['primitives']:
                a = j['accessors'][p['attributes']['POSITION']]
                if a['min'][1] + o[1] > z1 or a['max'][1] + o[1] < z0: continue
                v = j['bufferViews'][a['bufferView']]; k = base + v.get('byteOffset', 0) + a.get('byteOffset', 0); f = array.array('f'); f.frombytes(raw[k:k + 12 * a['count']])
                for i in range(0, len(f), 3):
                    if z0 <= f[i + 1] + o[1] <= z1: out.append((f[i] + o[0], -f[i + 2] - o[2], f[i + 1] + o[1])[:3 if height else 2])
        for c in n.get('children', ()): walk(c, o)
    for r in j['scenes'][0]['nodes']: walk(r, (0, 0, 0))
    return out
FOOT = {}
def foot(m, top=2.2):
    """Box on the ground x0, x1, y0, y1. Up to 2.2 m counts for people walking; up to 3.2 m, with roofs and flags, for the road and the walls."""
    if (m, top) not in FOOT:
        if m == 'post': b = (-.17, .17, -.17, .17)          # a signal pole or sign the game itself puts up
        elif '_tree_' in m: b = (-.28, .28, -.28, .28)
        elif HUNG(m): b = (-.12, .12, -.12, .12)
        elif 'leaning' in m: b = (-.12, .12, -.24, .12)
        else: q = low_points(os.path.join(IMP, 'assets', m + '.glb'), 0, top); b = tuple(round(v, 3) for v in (min(p[0] for p in q), max(p[0] for p in q), min(p[1] for p in q), max(p[1] for p in q)))
        FOOT[m, top] = b
    return FOOT[m, top]
LEAF = {'street3_leaves_kerb_a', 'street3_leaves_kerb_b'}; SOFT = {'street3_leaves_loose_a', 'street3_leaves_loose_b', 'street3_litter_a', 'street3_litter_b', 'street3_pigeons_a', 'street3_pigeons_b'}       # lie or walk there: nobody has to go round them
FLAT = {'street2_manhole_road', 'street2_manhole_pavement', 'street2_drain_cover', 'street3_patch_a', 'street3_patch_b', 'street3_patch_c'} | LEAF | SOFT; INROAD = {'street2_manhole_road', 'street2_drain_cover'} | LEAF
HUNG = lambda m: m.startswith(('street3_pole_', 'street3_name_plate_'))       # clamped round a pole, so it shares the pole's place
MARGIN = {}                                          # metres an item keeps from the carriageway, if more than the kerbstone; set while one is placed
FRONT = {'street_bus_shelter': (.5, 2.6, -1.9, 1.9), 'street_metro_entrance': (3.0, 5.6, -1.3, 1.3), 'street2_lift_box': (1.2, 2.8, -.9, .9), 'street2_ticket_kiosk': (.9, 2.0, -1.0, 1.0), 'street2_flower_kiosk': (1.0, 2.4, -.3, 1.2), 'street_newspaper_kiosk': (.9, 2.2, -1.1, 1.1), 'street_bench': (.3, .9, -.8, .8), 'street3_timetable_case': (.1, 1.0, -.4, .4)}   # kept clear before a counter, a door or a stop
SITES = {'no1_no2_fence': (-86.859, -6.511), 'no1_no2_court': (-102.167, -1.406), 'no1_no2_tree': (-100.088, 3.077), 'no1_no2_villa': (-106.658, -12.358)}      # from sites() in assets/bldg_no1_no2.py, used until that script has written its position file
def fences():
    """Garden fences, gates and the tree other scripts have built so far, as occupied 0.25 m cells. Models without a known position cannot be used."""
    s, used, e_ = set(), [], {k: dict(name=k, glb='import/buildings/%s.glb' % k, x=x, y=y) for k, (x, y) in SITES.items()}; d = os.path.join(IMP, 'buildings')
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else ():
        if f.endswith('.json'): e_.update({e['name']: e for e in json.load(open(os.path.join(d, f), encoding='utf8')) if isinstance(e, dict) and e.get('name') and e.get('glb')})
    for n, e in e_.items():
        if not any(k in n for k in ('fence', 'court', 'tree', 'villa', 'gate')) or not os.path.exists(os.path.join(ROOT, e['glb'])): continue
        used.append(n); a = e.get('rotation') or 0
        for x, y in low_points(os.path.join(ROOT, e['glb']), .1, 2.2): s.add((int((e['x'] + x * cos(a) - y * sin(a)) // .25), int((e['y'] + x * sin(a) + y * cos(a)) // .25)))
    return s, used
FENCE, FENCES = fences()
PROUD, BAYS = Grid(), Grid()                         # what the finished building models have standing out of the mapped outline: steps and plinths up to 2.2 m, bays and balconies up to 9 m
def triangles(path, z1):
    """Corner points of a model below z1, and its triangles that have two such points or more."""
    j, raw, base = glb(path); V_, T_ = [], []; size = {5121: 'B', 5123: 'H', 5125: 'I'}
    def arr(i, n, t): a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; k = base + v.get('byteOffset', 0) + a.get('byteOffset', 0); f = array.array(t); f.frombytes(raw[k:k + n * f.itemsize * a['count']]); return f
    def walk(i, o):
        n = j['nodes'][i]; t = n.get('translation', (0, 0, 0)); o = [o[k] + t[k] for k in range(3)]
        for p in j['meshes'][n['mesh']]['primitives'] if 'mesh' in n else ():
            a = j['accessors'][p['attributes']['POSITION']]
            if a['min'][1] + o[1] > z1 or 'indices' not in p: continue
            f = arr(p['attributes']['POSITION'], 3, 'f'); q = arr(p['indices'], 1, size[j['accessors'][p['indices']]['componentType']]); k = len(V_); V_.extend((f[m] + o[0], -f[m + 2] - o[2], f[m + 1] + o[1]) for m in range(0, len(f), 3)); T_.extend((k + q[m], k + q[m + 1], k + q[m + 2]) for m in range(0, len(q), 3))
        for c in n.get('children', ()): walk(c, o)
    for r in j['scenes'][0]['nodes']: walk(r, (0, 0, 0))
    return V_, T_
def proud():
    seen = set(); d = os.path.join(IMP, 'buildings'); out = {}
    def far(x, y):                                   # in front of the mapped wall? worked out once for each 10 cm
        k = (round(x * 10), round(y * 10))
        if k not in out: out[k] = .04 < bd(x, y) < 4 and rd(x, y) > -4
        return out[k]
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else ():
        for e in json.load(open(os.path.join(d, f), encoding='utf8')) if f.endswith('.json') else ():
            if not isinstance(e, dict) or not e.get('glb') or e.get('name') in FENCES or not os.path.exists(os.path.join(ROOT, e['glb'])): continue
            a = e.get('rotation') or 0; c, s = cos(a), sin(a); V_, T_ = triangles(os.path.join(ROOT, e['glb']), 9.); V_ = [(e['x'] + c * x - s * y, e['y'] + s * x + c * y, z) for x, y, z in V_]; ok = [.1 < z < 9 and far(x, y) for x, y, z in V_]
            for t in T_:
                for p, q in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                    if not (ok[p] and ok[q]): continue
                    p, q = V_[p], V_[q]; g, r = (PROUD, .08) if min(p[2], q[2]) < 2.2 else (BAYS, .25); m = int(math.dist(p, q) / r) + 1
                    for i in range(m + 1):
                        x, y, z = (p[k] + (q[k] - p[k]) * i / m for k in range(3)); k = (r, round(x / r), round(y / r), round(z / r) if r > .1 else 0)
                        if k not in seen: seen.add(k); g.put((x, y, z), x, y, x, y, 3.)
proud()
YARDS = {459100709: 5., 319776848: 5.}               # nos. 1 and 3 have gardens behind railings
for x, y in ((-90, 95), (-20, 83)):                   # nos. 5 and 7 too
    i = bd(x, y, True)[1]
    if i: YARDS[i[0]] = 4.5

# ------------------------------------------------------------------ placing one item, with every rule checked
ITEMS, REFUSED, RESERVED = [], [], []
def corners(it, grow=0., box=None):
    x0, x1, y0, y1 = box or foot(it['model']); c, s = cos(it['h']), sin(it['h']); return [(it['x'] + c * a - s * b, it['y'] + s * a + c * b) for a, b in ((x0 - grow, y0 - grow), (x1 + grow, y0 - grow), (x1 + grow, y1 + grow), (x0 - grow, y1 + grow))]
def overlap(p, q):
    for P in (p, q):
        for i in range(4):
            nx, ny = P[i][1] - P[i - 1][1], P[i - 1][0] - P[i][0]; a = [nx * x + ny * y for x, y in p]; b = [nx * x + ny * y for x, y in q]
            if max(a) <= min(b) or max(b) <= min(a): return False
    return True
def samples(it, step=.2):
    x0, x1, y0, y1 = foot(it['model'], 3.2); c, s = cos(it['h']), sin(it['h']); n, m = max(1, math.ceil((x1 - x0) / step)), max(1, math.ceil((y1 - y0) / step))
    for i in range(n + 1):
        for j in range(m + 1): a, b = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * j / m; yield it['x'] + c * a - s * b, it['y'] + s * a + c * b
def covers(it, x, y, m=0.):
    c, s = cos(it['h']), sin(it['h']); dx, dy = x - it['x'], y - it['y']; a, b = c * dx + s * dy, -s * dx + c * dy; x0, x1, y0, y1 = foot(it['model']); return x0 - m < a < x1 + m and y0 - m < b < y1 + m
def passage(it, others):
    """Walk from the kerb across the pavement through the item: (free width beside it, width of the pavement, what ends it)."""
    worst = None; x0, x1, y0, y1 = foot(it['model']); mid = ((x0 + x1) / 2, (y0 + y1) / 2); c, s = cos(it['h']), sin(it['h'])
    for a, b in {mid, (x0 + .05, mid[1]), (x1 - .05, mid[1]), (mid[0], y0 + .05), (mid[0], y1 - .05)}:
        x, y = it['x'] + c * a - s * b, it['y'] + s * a + c * b; gx, gy = grad(x, y); k = rd(x, y) - .16; x, y = x - gx * k, y - gy * k; run = best = 0.; t = 0.; end = 'open'; tb = tr = 0.; hit = []
        for o in others:                        # only what this line can meet
            f = foot(o['model']); e = hyp(max(-f[0], f[1]), max(-f[2], f[3])); u, v = (o['x'] - x) * gx + (o['y'] - y) * gy, abs((o['x'] - x) * gy - (o['y'] - y) * gx)
            if v < e: hit.append((u - e, u + e, o))
        while t < 25:
            px, py = x + gx * t, y + gy * t
            if t >= tb:                         # a wall d metres away cannot be met before d metres more
                d = bd(px, py)
                if d < .02: end = 'building'; break
                tb = t + d - .02
            if (int(px // .25), int(py // .25)) in FENCE: end = 'fence'; break
            if t > .4 and t >= tr:
                d = rd(px, py)
                if d < .16: end = 'road'; break
                tr = t + d - .16
            run = 0. if any(a <= t <= b and covers(o, px, py) for a, b, o in hit) else run + .05; best = max(best, run); t += .05
        if worst is None or best < worst[0]: worst = (round(best, 2), round(t, 2), end)
    return worst
def around(it, r=9.): return [o for o in ITEMS + RESERVED if abs(o['x'] - it['x']) < r and abs(o['y'] - it['y']) < r and o is not it and o['model'] not in FLAT and not HUNG(o['model'])]
POLES = {'street2_trolley_pole_plain', 'street2_lamp_single_arm', 'street3_lamp_twin_arm', 'street_lamp_double_arm', 'street3_island_mast', 'street_signal_pedestrian', 'street2_pole_clock', 'post'}      # their heads and boxes need air: 0.8 m between any two
SLIM = {'street2_trolley_pole_plain': .145, 'street2_lamp_single_arm': .10, 'street3_lamp_twin_arm': .10, 'street_lamp_double_arm': .11, 'street3_island_mast': .12, 'street_signal_pedestrian': .12, 'post': .06}; TOP = {'post': 3.4}
def top(m):
    if m not in TOP: j = glb(os.path.join(IMP, 'assets', m + '.glb'))[0]; TOP[m] = max(j['accessors'][q['attributes']['POSITION']]['max'][1] for e in j['meshes'] for q in e['primitives'])       # parts keep the origin of the file or lie lower, near enough
    return TOP[m]
SIGHT = []; SEEN = collections.defaultdict(set)      # one entry per sign and lane: (post, lane, sign x, y, half width, z, eyes); and which entries look across each 4 m cell
def sights():
    for p in RESERVED:
        sig = p['kind'] == 'signal'; f = .20 if sig else .06; x, y = p['x'] + f * cos(p['h']), p['y'] + f * sin(p['h'])
        for lane, eyes in approach(p['at']).items():
            eyes = [e for e in eyes if (e[0] - x) * cos(p['h']) + (e[1] - y) * sin(p['h']) > 2]
            if not eyes: continue
            n = len(SIGHT); SIGHT.append((p, lane, x, y, .14 if sig else .42, 2.9 if sig else 2.5, eyes))
            for ex, ey, _ in eyes:
                l = hyp(ex - x, ey - y); m = int(l / 2) + 1
                for i in range(m + 1):
                    u, v = x + (ex - x) * i / m, y + (ey - y) * i / m
                    for a in (-1, 1):
                        for b in (-1, 1): SEEN[int((u + a) // 4), int((v + b) // 4)].add(n)
def shade(it, entry):
    """For one sign seen from one lane: the part of its width that this item hides from each eye point, as (from, to) in half widths, or None."""
    p, _, x, y, w, z, eyes = entry; m = it['model']; H = 6. if '_tree_' in m else top(m); r = .17 if '_tree_' in m else SLIM.get(m); C_ = None if r else corners(it, 0, foot(m, 3.2)); out = []
    for ex, ey, s in eyes:
        dx, dy = x - ex, y - ey; l = hyp(dx, dy); dx, dy = dx / l, dy / l; q = (it['x'] - ex) * dx + (it['y'] - ey) * dy
        if not .5 < q < l - .12 or it['z'] + H < 1.33 + (z - 1.2) * q / l: out.append(None); continue        # not between them, or below the line of sight
        if r: v = (it['x'] - ex) * dy - (it['y'] - ey) * dx; a, b = v - r, v + r
        else: vs = [(cx - ex) * dy - (cy - ey) * dx for cx, cy in C_]; a, b = min(vs), max(vs)
        h = w * q / l; a, b = max(a / h, -1.), min(b / h, 1.); out.append((a, b) if b > a else None)
    return out
def share(parts):
    """The hidden share of a sign, 0 to 1, when these parts of it are hidden."""
    t, end = 0., -1.
    for a, b in sorted(q for q in parts if q): t += max(0., b - max(a, end)); end = max(end, b)
    return t / 2
ALONE, TOGETHER = .32, .5; SOME = .40; SHADES = {}               # how much of a signal, or of a sign seen alone, one item may hide, and how much of a sign all of them together (a triangle is narrow below), for 4 m of the way or longer
def tall(o): return o['model'] not in FLAT and not HUNG(o['model']) and ('_tree_' in o['model'] or top(o['model']) >= 1.4)
def hides(it):
    """True if a driver in any lane would lose too much of a sign or signal behind this item, alone or with what already stands there."""
    if '_tree_' not in it['model'] and top(it['model']) < 1.4: return False
    x, y = it['x'], it['y']; f = foot(it['model'], 3.2); C_ = corners(it, 0, f) + [(x, y)]; two = lambda c, k: any(a > k and b > k for a, b in zip(c, c[1:]))
    for n in set().union(*(SEEN.get((int(a // 4), int(b // 4)), ()) for a, b in C_)):
        e = SIGHT[n]; mine = shade(it, e); c = [share([q]) for q in mine]
        if two(c, ALONE if e[0]['kind'] == 'sign' else TOGETHER): return True
        if max(c) < .04: continue
        rest = [mine]
        for o in ITEMS + RESERVED:                   # the other posts of the game count too
            if o is it or o is e[0] or not tall(o) or abs(o['x'] - e[2]) > 62 or abs(o['y'] - e[3]) > 62: continue
            k = (n, o['model'], o['x'], o['y'], o['h'])
            if k not in SHADES: SHADES[k] = shade(o, e); SHADES[k] = SHADES[k] if any(SHADES[k]) else None
            if SHADES[k]: rest.append(SHADES[k])
        u = [share([r[i] for r in rest]) for i in range(len(c))]
        k = SOME if e[0]['kind'] == 'sign' else TOGETHER
        if any(u[i] > k and u[i + 1] > k and (c[i] or c[i + 1]) for i in range(len(c) - 1)): return True
    return False
def inview(it):
    """True if this pole already stands before part of a sign: then no box or plate, which are wider, is hung on it."""
    return any(max(share([q]) for q in shade(it, SIGHT[n])) > .02 for n in SEEN.get((int(it['x'] // 4), int(it['y'] // 4)), ()))
def fault(it, gap=.06):
    """Empty if the item may stand here, else the reason it may not."""
    m = it['model']; P = corners(it)
    if m in INROAD:
        if any(rd(*p) > -.04 for p in P): return 'cover not on the road'
        if any(oncross(*p) for p in P): return 'crossing'
        if m in LEAF and max(rd(*p) for p in P) - min(rd(*p) for p in P) > .42: return 'kerb bends'
        if any(hyp(q[0] - it['x'], q[1] - it['y']) < 9 and overlap(P, corners(dict(it, x=q[0], y=q[1], h=q[2]), 0, (-q[3] / 2, q[3] / 2, -q[4] / 2, q[4] / 2))) for q in C['quads']): return 'road paint'
        return 'item' if any(overlap(P, corners(o)) for o in ITEMS if o['model'] in FLAT and hyp(o['x'] - it['x'], o['y'] - it['y']) < 2.5) else ''
    keep = MARGIN.get(m, .17)
    for x, y in samples(it):
        d = rd(x, y)
        if d < keep: return 'carriageway'
        b = bd(x, y)
        if b < .04: return 'building'
        if oncross(x, y): return 'crossing'
        if (int(x // .25), int(y // .25)) in FENCE: return 'fence'
        if d > 2.4 and b < 5:
            w = bd(x, y, True)[1]
            if w and b < YARDS.get(w[0], 0): return 'front garden'
    if m in FLAT: return 'item' if any(overlap(P, corners(o)) for o in ITEMS + RESERVED if hyp(o['x'] - it['x'], o['y'] - it['y']) < 9 and not HUNG(o['model'])) else ''
    G = corners(it, gap); near_ = around(it, 12)
    if m not in FLAT and any(covers(it, px, py, .03) for px, py, _ in PROUD.at(it['x'], it['y'])): return 'part of a building'
    for o in near_:
        if m in POLES and o['model'] in POLES and hyp(o['x'] - it['x'], o['y'] - it['y']) < .8: return 'pole ' + o['model']
        if overlap(G, corners(o)): return 'item ' + o['model']
        if o['model'] in FRONT and overlap(P, corners(o, 0, FRONT[o['model']])): return 'space before ' + o['model']
        if m in FRONT and overlap(corners(it, 0, FRONT[m]), corners(o)): return 'own front blocked'
    if 'metro' in m and any(rd(*p) < .3 or bd(*p) < .1 for p in corners(it, 0, FRONT.get(m, foot(m)))): return 'own front blocked'
    if not green(it['x'], it['y']):
        w, full, end = passage(it, near_ + [it])
        if w < (.9 if end == 'road' else 1.2) and not (end == 'road' and full < 3): return 'passage %.2f of %.2f m' % (w, full)
    return 'hides a sign' if hides(it) else ''
def add(model, x, y, h, basis, source, reach=0., turn=None, z=None, quiet=False, gap=.06, **more):
    """Put an item at x, y or at the nearest spot within reach that breaks no rule. turn(x, y) gives the heading at a new spot."""
    first = None
    for r in [0.] + [i * .25 for i in range(1, int(reach / .25) + 1)]:
        n = 1 if r == 0 else max(8, int(r * 9))
        for i in range(n):
            px, py = x + r * cos(i * 2 * pi / n), y + r * sin(i * 2 * pi / n); it = dict(model=model, x=px, y=py, z=KERB if model not in INROAD else 0., h=turn(px, py) if turn else h); f = fault(it, gap); first = first or f
            if f: continue
            if not near(px, py, RAD + 6): continue
            if z is not None: it['z'] = z
            elif model not in INROAD and green(px, py) and '_tree_' not in model: it['z'] = KERB + .03
            if r > 1.5 and basis == 'stated': basis = 'inferred'
            if r > .3: source += '; moved %.1f m from (%.1f, %.1f): %s' % (r, x, y, first)
            it.update(basis=basis, source=source, **more); ITEMS.append(it); return it
    if not quiet: REFUSED.append((model, round(x, 1), round(y, 1), first, basis))
    return None
def to_road(x, y): g = grad(x, y); return atan2(-g[1], -g[0])          # front looks at the road
def off_road(x, y): g = grad(x, y); return atan2(g[1], g[0])
def arm(x, y): g = grad(x, y); return atan2(-g[0], g[1])               # what reaches toward -Y hangs over the road
def along(x, y): return to_road(x, y) + pi / 2
def pull(x, y, off):
    """The nearest point that is off metres from the carriageway."""
    for _ in range(4): g = grad(x, y); k = rd(x, y) - off; x, y = x - g[0] * k, y - g[1] * k
    return x, y
def set_back(model, x, y, far, basis, source, reach, turn, **k):
    """Place it with its front the first of these distances from the carriageway that the pavement allows, close to where it would stand at the kerb."""
    p = add(model, x, y, 0, basis, source, reach, turn, **k)            # where it would stand at the kerb
    if not p: return None
    ITEMS.remove(p); f = foot(model, 3.2)
    for m in far:
        MARGIN[model] = m; o = add(model, *pull(p['x'], p['y'], m + f[1] + .02), 0, p['basis'], p['source'], 1.5, turn, quiet=True, **k); MARGIN.pop(model)
        if o: o['source'] = p['source'] + ' and set back to %.1f m from the carriageway' % m; return o
    ITEMS.append(p); return p
def beside_kerb(model, x, y, h, basis, source, far=5., off=1., gap=.5, near_=.55):
    """Place it at the kerb, sliding along the kerb if the spot is taken. h: a heading, or a function of the place."""
    x, y = pull(x, y, off); cand = sorted([(d, u, v) for hand in 'LR' for u, v, d in trace(x, y, off, hand, far)]); why = None
    for d, u, v in cand:
        o = add(model, u, v, h(u, v) if callable(h) else h, basis, source + ('; moved %.1f m along the kerb: %s' % (d, why) if d > .3 else ''), 0, gap=gap, quiet=True)
        if o: return o
        why = why or fault(dict(model=model, x=u, y=v, z=KERB, h=h(u, v) if callable(h) else h), gap)
    if near_ < off: return beside_kerb(model, x, y, h, basis, source, far, near_, gap)       # a narrow pavement: closer to the kerb
    REFUSED.append((model, round(x, 1), round(y, 1), why, basis))
def dice(x, y, k=0): return random.Random('%.0f %.0f %d' % (x * 4, y * 4, k)).random()     # the same throw for the same spot in every run
TWIGS = {}
def low_twigs(m, z1=4.5):
    """Lowest branch points of a tree in 0.2 m columns, away from the trunk, below z1 over the road."""
    if m not in TWIGS:
        d = {}
        for x, y, z in low_points(os.path.join(IMP, 'assets', m + '.glb'), 1.8, z1 - KERB, True):
            if hyp(x, y) > .5: k = (int(x // .2), int(y // .2)); d[k] = min(d.get(k, (9,)), (z, x, y))
        TWIGS[m] = [(x, y, z) for z, x, y in d.values()]
    return TWIGS[m]
def overhang(it, x, y, h): c, s = cos(h), sin(h); return sum(rd(x + c * a - s * b, y + s * a + c * b) < 0 for a, b, _ in low_twigs(it['model']))
CROWN = {}
def crown(m):
    """Branch points of a tree, one for each cell of 0.35 m."""
    if m not in CROWN: CROWN[m] = list({(int(x // .35), int(y // .35), int(z // .7)): (x, y, z) for x, y, z in low_points(os.path.join(IMP, 'assets', m + '.glb'), 1.8, 30, True) if hyp(x, y) > .4}.values())
    return CROWN[m]
ARMS = {'street2_lamp_single_arm': (7.2, 0., -1.8), 'street3_lamp_twin_arm': (7.2, 1.8, -1.8), 'street_lamp_double_arm': (8.2, 2.3, -2.3)}      # above this height arms reach from here to there along Y
def touches(it, x, y, h, limit=9e9):
    """How many branch points of a tree standing there would be in a wall, a roof, a pole or a lamp arm; stops counting beyond limit."""
    P = crown(it['model']); R_ = max(hyp(p[0], p[1]) for p in P); c, s = cos(h), sin(h); n = 0; wall_ = bd(x, y) < R_ + .4; po = [o for o in ITEMS + RESERVED if o['model'] in POLES and hyp(o['x'] - x, o['y'] - y) < R_ + 2.6]
    bay = collections.defaultdict(list); [bay[int(q[0] // .5), int(q[1] // .5)].append(q) for q in BAYS.at(x, y) if hyp(q[0] - x, q[1] - y) < R_ + .4]
    roofs = [(o, foot(o['model'], 3.2), top(o['model'])) for o in ITEMS if ('shelter' in o['model'] or 'kiosk' in o['model'] or 'lift' in o['model']) and hyp(o['x'] - x, o['y'] - y) < R_ + 3.5]
    if not wall_ and not po and not bay and not roofs: return 0
    for a, b, z in P:
        if n > limit: return n
        u, v = x + c * a - s * b, y + s * a + c * b
        if any(z < t + .15 and f[0] - .15 < (u - o['x']) * cos(o['h']) + (v - o['y']) * sin(o['h']) < f[1] + .15 and f[2] - .15 < (v - o['y']) * cos(o['h']) - (u - o['x']) * sin(o['h']) < f[3] + .15 for o, f, t in roofs): n += 1; continue
        if wall_:
            d, who = bd(u, v, True)
            if d < .35 and who and z < who[1]: n += 1; continue
        if bay and any(abs(q[0] - u) < .3 and abs(q[1] - v) < .3 and abs(q[2] - z - KERB) < .3 for i in (-1, 0, 1) for k in (-1, 0, 1) for q in bay.get((int(u // .5) + i, int(v // .5) + k), ())): n += 1; continue
        for o in po:
            if z > (4. if o['model'] == 'post' else top(o['model'])): continue
            q = ARMS.get(o['model']); p = -(u - o['x']) * sin(o['h']) + (v - o['y']) * cos(o['h']); r = (u - o['x']) * cos(o['h']) + (v - o['y']) * sin(o['h'])
            if hyp(r, p - (max(q[2], min(q[1], p)) if q and z > q[0] else 0.)) < .35: n += 1; break
    return n
def clear_road(it):
    """Turn a tree so that no branch below 4.5 m reaches over the road and none is in a wall, a pole or a lamp; if no turn does it, move it back up to 1.5 m or along the kerb up to 3 m."""
    x, y, h = it['x'], it['y'], it['h']; best = None
    for back, side in [(b, 0) for b in (0, .25, .5, .75, 1., 1.25, 1.5)] + [(b, e) for e in (.75, -.75, 1.5, -1.5, 2.25, -2.25, 3., -3.) for b in (0, .5, 1.)]:
        g = grad(x, y); u, v = x + g[0] * back - g[1] * side, y + g[1] * back + g[0] * side
        if back or side: q = dict(it, x=u, y=v); ITEMS.remove(it); f = fault(q); ITEMS.append(it)
        if (back or side) and f: continue
        for i in range(48):
            a = h + (i + 1) // 2 * (1 if i % 2 else -1) * pi / 24; o = overhang(it, u, v, a)
            if best and o * 50 >= best[0]: continue
            t = touches(it, u, v, a, best[0] - o * 50 if best else 9e9); n = o * 50 + t
            if best is None or n < best[0]: best = (n, u, v, a, hyp(back, side), o, t)
            if n == 0: break
        if best[0] == 0: break
    if best[4]: it['source'] += '; moved %.2f m, branches stood over the road or in a wall or pole' % best[4]
    it.update(x=best[1], y=best[2], h=best[3], _low=best[5], _in=best[6]); return it
def trace(x, y, off, hand, length=1e9, end=None, step=.25):
    """Points beside a kerb at a fixed distance, walking with the road on the left (L) or right (R)."""
    out = []; s = 0.
    for _ in range(3): g = grad(x, y); k = rd(x, y) - off; x, y = x - g[0] * k, y - g[1] * k
    x0, y0 = x, y
    while s < length:
        out.append((x, y, s)); g = grad(x, y); t = (-g[1], g[0]) if hand == 'L' else (g[1], -g[0]); x, y = x + t[0] * step, y + t[1] * step
        for _ in range(2): g = grad(x, y); k = rd(x, y) - off; x, y = x - g[0] * k, y - g[1] * k
        s += step
        if end and hyp(x - end[0], y - end[1]) < .8 or s > 4 and hyp(x - x0, y - y0) < step * .9: break
        if not near(x, y, RAD): break
    return out
def row(model, start, off, hand, gap, basis, source, turn=to_road, first=0., **k):
    pts = trace(*start, off, hand, k.pop('length', 1e9), k.pop('end', None)); n = 0; want = first; skip = k.pop('skip', lambda x, y: False)
    for x, y, s in pts:
        if s + 1e-6 >= want:
            want += gap; m = model(x, y) if callable(model) else model
            if m and not skip(x, y): n += bool(add(m, x, y, 0, basis, source, turn=turn, quiet=True, **k))
    return n

OSM = 'OpenStreetMap node %s'
MAG = atan2(.944, -.330)                                # Magheru, looking north towards the square
TWIN, ONE, MAST, POLE = 'street3_lamp_twin_arm', 'street2_lamp_single_arm', 'street3_island_mast', 'street2_trolley_pole_plain'
def game_posts():
    """Poles the game puts up itself (kerbside() in the Bridge code): nothing may stand in them."""
    for g, gap in [(g, .7) for g in C['signals']] + [(g, .6) for g in C['yields']]:
        if not near(g['x'], g['y'], 260): continue
        c, s = cos(g['h']), sin(g['h']); cand = sorted(((on + more + (side < 0), k, side * (g['w'] / 2 + gap + more), on) for k, (on, more, side) in enumerate((a / 2, b / 2, e) for a in range(91) for b in range(91) for e in (1, -1))))
        for _, _, d, on in cand:
            x, y = g['x'] + c * on + s * d, g['y'] + s * on - c * d
            if rd(x, y) > gap * .6: RESERVED.append(dict(model='post', x=x, y=y, h=g['h'] + pi, z=KERB, mast=gap == .7 and g['w'] >= 9 and d > 0 and hyp(on, d) < g['w'] / 2 + 1, kind='signal' if gap == .7 else 'sign', at=g)); break
def builtin_lamps():
    """The same loop as the lamps in tools/build_scene.py, so the new lamps take the old places."""
    done = []; onroad = lambda x, y, m: any(hyp(x - ax - t * dx, y - ay - t * dy) < abs(w) + m for ax, ay, dx, dy, w, i in SEG.at(x, y) if i for t in (max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9))),))
    for r in C['roads']:
        if r['w'] <= 9: continue
        for a, b in zip(r['p'], r['p'][1:]):
            l = hyp(b[0] - a[0], b[1] - a[1]); n = max(1, int(l / 26))
            for i in range(int(n)):
                t = (i + .5) / n; ux, uy = (b[0] - a[0]) / max(l, .01), (b[1] - a[1]) / max(l, .01)
                for sd in (1, -1):
                    x, y = a[0] + (b[0] - a[0]) * t + uy * sd * (r['w'] / 2 + 1), a[1] + (b[1] - a[1]) * t - ux * sd * (r['w'] / 2 + 1)
                    if not near(x, y, 185) or onroad(x, y, .5) or any(hyp(x - q[0], y - q[1]) < 21 for q in done): continue
                    done.append((x, y, atan2(-uy * sd, -ux * sd), r['name']))        # turned by this, what reaches toward -Y hangs over the road
    return done

def place():
    game_posts(); sights()
    # ---- mapped things
    add('street2_pole_clock', -96.8, 62.9, -.62, 'stated', OSM % 10864971746 + ' (clock, 2 faces, pole)', 3)
    add('street2_drinking_fountain', -17.4, 20.1, 0, 'stated', OSM % 9789616244, 3, to_road)
    N = add('street_metro_entrance', 5.8, -85.4, MAG, 'stated', OSM % 125383699 + ' (north stairs); that the steps start at the north end is a guess', 4)
    U = add('street_metro_entrance', 36.8, -171.3, MAG + pi, 'stated', OSM % 453471697 + ' (south stairs); that the steps start at the south end is a guess', 4)
    add('street2_lift_box', 35.5, -152.5, 0, 'stated', OSM % 14384896632 + '; door side guessed, windows to the road as in photo magheru_north/06', 4, arm)
    for e in (N, U):
        if e: c, s = cos(e['h']), sin(e['h']); sd = 1 if e is U else -1; a, b = 3.45, 1.75 * sd; add('street2_metro_sign', e['x'] + c * a - s * b, e['y'] + s * a + c * b, e['h'], 'inferred', 'Photo magheru_north/08: M sign on a red and white post at the end of the stair parapet', 2)
    sh = 'street_bus_shelter'; ROOM = (1., .85, .7, .55, .4, .3, .17); stop = lambda i: OSM % i + ' (stop with shelter, bench, bin, light)'
    for i, x, y in ((444384784, -16., -53.1), (11263032154, 8.6, -118.7), (2522849390, 19.2, -143.2), (453480680, -38.6, -61.6), (571386276, -61.5, 71.7)):
        o = set_back(sh, x, y, ROOM, 'stated', stop(i) + '', 14 if i == 571386276 else 8, to_road); two = None
        if o and i == 453480680:    # the second one, on the side where it still stands before the same building
            g = grad(o['x'], o['y']); front = lambda x, y: bd(x + g[0] * 2.5, y + g[1] * 2.5, True)[1]; mine = front(o['x'], o['y']); best = None
            for sd in (7.5, -7.5): n = sum((front(o['x'] - g[1] * (sd + math.copysign(e * .5, sd)), o['y'] + g[0] * (sd + math.copysign(e * .5, sd))) or (0,))[0] == (mine or (1,))[0] for e in range(-4, 14)); best = max(best or (-1, 0), (n, sd))
            two = set_back(sh, o['x'] - g[1] * best[1], o['y'] + g[0] * best[1], ROOM, 'inferred', 'Photo magheru_north/14: two shelters in a row before no. 41, about 7.5 m between centres; which of the two is the mapped one is not known', 3, to_road)
        if o:                       # a bin at one end, 0.6 m clear, and the stop post at the other
            c, s = cos(o['h']), sin(o['h']); a = .1
            add('street2_bin_framed', o['x'] + c * a - s * 2.75, o['y'] + s * a + c * 2.75, o['h'], 'inferred', OSM % i + ' tagged bin=yes; which end is read from photo magheru_north/12', 1.5)
            add('street2_bus_stop_post', o['x'] + c * .6 + s * 2.9, o['y'] + s * .6 - c * 2.9, o['h'], 'guessed', 'Stop post beside ' + OSM % i, 1.5, arm)
    post, bin_ = 'street2_bus_stop_post', 'street_bin'
    for i, x, y, bench in ((2519529607, -93.2, 16.8, 0), (2990854845, -189.9, 5.4, 0), (13971073993, -148.9, 85.6, 1), (444366132, 141.8, 128.1, 0), (3211285362, 158.9, 85.4, 0)):
        o = add(post, x, y, 0, 'stated', OSM % i + ' (stop without shelter)', 8, lambda x, y: to_road(x, y) - pi / 2)
        if o:
            g = grad(o['x'], o['y']); t = (-g[1], g[0]); add(bin_, o['x'] + t[0] * 1.6 + g[0] * .3, o['y'] + t[1] * 1.6 + g[1] * .3, 0, 'inferred', OSM % i + ' tagged bin=yes; exact spot guessed', 3, to_road)
            if bench: add('street_bench', o['x'] - t[0] * 1.8 + g[0] * .9, o['y'] - t[1] * 1.8 + g[1] * .9, 0, 'inferred', OSM % i + ' tagged bench=yes; exact spot guessed', 3, to_road)
    # ---- the group on the east pavement of Magheru, as photo magheru_north/12 shows it
    k = set_back('street2_ticket_kiosk', 11.3, -124.8, (2.2, 1.8, 1.4, 1.), 'stated', OSM % 11263095690 + ' (ticket point); front to the road and room for a queue, as in photo magheru_north/12', 8, to_road)
    add('street2_bike_dock', 13.6, -120.9, 0, 'stated', OSM % 9711479198 + ' (docking station, 10 places); behind the shelter as in photo magheru_north/12', 8, off_road, gap=.9)
    ph = 'Photo magheru_north/12: %s'
    for d, t in ((4.9, 'shelter just right of the ticket kiosk'), (-14.2, 'third shelter at the left edge, about 14 m left of the kiosk')):
        if k: set_back(sh, k['x'] + .330 * d, k['y'] - .944 * d, ROOM, 'inferred', ph % t, 3.5, to_road)
    # ---- lamps: old places, new models
    ds = 'Photo no8_sabba_stefanescu/02: twin-arm lamp on the north pavement of Dacia, %s; place read by eye, within about 3 m'          # the arms of both twin lamps lie along the kerb
    for x, t in ((-16.5, 'just left of the corner of no. 8'), (12., 'right of no. 8')): beside_kerb(TWIN, x, 44.5, to_road, 'inferred', ds % t)
    for x, y, h, road in builtin_lamps():
        if any('lamp' in o['model'] and hyp(o['x'] - x, o['y'] - y) < 14 for o in ITEMS): continue
        if island(*pull(x, y, .6)): continue         # none of the photos shows a lamp on an island or median, only signs, signals and the one mast
        old = 'Place of the lamp in tools/build_scene.py'
        if 'Magheru' in road: beside_kerb('street_lamp_double_arm', x, y, h + pi / 2, 'inferred', old + '; twin arms on Magheru as in photos magheru_north/03 to 06')
        elif road == 'Piața Romană': beside_kerb(TWIN, x, y, h + pi / 2, 'inferred', old + '; twin arms on the pavement round the square as in photos no5_gheorghe_petrascu/07, no6_ase_palace/01 and no8_sabba_stefanescu/01')
        else: beside_kerb(ONE, x, y, arm, 'guessed', old + '; one arm over the road, as in photo no5_gheorghe_petrascu/07')
    # ---- pedestrian signals at both ends of every signalled crossing
    for i, x, y in ((60291807, 154.8, 18.9), (3262378102, 144.4, 39.2), (3262378104, -36.3, -4.2), (3262378123, 145.8, 28.8), (3262378125, -106., 62.2), (3262378131, 150.9, 51.9), (3262378132, -50.5, -9.5), (3262378148, -97., 74.9), (6266141957, 164.9, 39.), (6266141958, 165.5, 26.5), (6271858398, -13.9, 39.3), (6271858399, -13.5, 27.6), (7278067023, -111.8, 27.5)):
        c = min(CROSS, key=lambda c: hyp(c[0] - x, c[1] - y))
        if hyp(c[0] - x, c[1] - y) > 9: REFUSED.append(('street_signal_pedestrian', x, y, 'no painted crossing here', 'inferred')); continue
        ux, uy = sin(c[2]), -cos(c[2])
        for e in (1, -1):
            best, f = None, 'no kerb within 8 m'      # at the kerb, right of the stripes for someone about to cross, looking across at the other side
            for off in (-2.5, 2.5, -2.9, 2.9, -3.4, 3.4, -4., 4., -4.8, 4.8):
                k = None
                for t in range(40):
                    a = e * (c[3] / 2 - .5 + t * .2); px, py = c[0] + ux * a + cos(c[2]) * off * e, c[1] + uy * a + sin(c[2]) * off * e
                    if rd(px, py) < .42: continue
                    k = t if k is None else k
                    if t > k + 8: break
                    it = dict(model='street_signal_pedestrian', x=px, y=py, z=KERB, h=atan2(-uy * e, -ux * e)); f = fault(it)
                    if not f: best = it; break
                if best: break
            if best: ITEMS.append(dict(best, basis='inferred', source=OSM % i + ' (crossing with traffic lights); side of the crossing by rule: beside the stripes at the kerb'))
            else: REFUSED.append(('street_signal_pedestrian', round(px, 1), round(py, 1), f, 'inferred'))
    # ---- things read from photos
    ne = 'Photos no8_sabba_stefanescu/01 and no9_curved_block/01: %s; place read by eye, about 4 m either way'
    add('street2_flower_kiosk', -21.5, 55, atan2(-1, -.35), 'inferred', ne % 'green glazed kiosk with flowers outside, left of the Dacia crossing', 5)
    add('street2_ticket_kiosk', -26.8, 61.5, atan2(-.8, -.8), 'inferred', ne % 'ticket sales kiosk with a red machine between two green kiosks', 5)
    add('street_newspaper_kiosk', -31.0, 69.0, atan2(-.75, -1), 'inferred', ne % 'green kiosk nearest the ring road', 5)
    add(bin_, -26.5, 50.5, 0, 'inferred', ne % 'green litter bin near the kiosks', 3, to_road)
    mid = island(*pull(-81.8, 51.9, .6))         # the middle island, between the two streams from Catargiu; both stand behind its north-west tip
    if mid:
        cells = [(a * .5, b * .5) for a, b in mid]; ux, uy = -.82, .57; tip = max(cells, key=lambda q: q[0] * ux + q[1] * uy); far = [hyp(q[0] - tip[0], q[1] - tip[1]) for q in cells]
        ph_ = 'Photos no9_curved_block/02 and 03, no6_ase_palace/01: %s near the tip of the middle island; which island and how far behind its tip are worked out from sight lines, about 10 m either way'
        order = [q for d, q in sorted(zip(far, cells)) if d > 3 and rd(*q) > .8]
        def first(model, turn, why, m, ok=lambda x, y: True):
            for x, y in order:
                if rd(x, y) > m and ok(x, y):
                    o = add(model, x, y, 0, 'inferred', why, 0, turn, quiet=True)
                    if o: return o
            REFUSED.append((model, *map(round, tip), 'no room on the middle island', 'inferred'))
        ax = lambda x, y: along(x, y) - pi / 2
        face = lambda x, y: atan2(uy, ux) - .17       # both photos, taken from the north-west and from the south, show its broad side
        c_ = first('street2_wooden_cross', face, ph_ % 'ringed wooden cross on a cream plinth, just', 1.5)
        first(MAST, ax, ph_ % 'the one tall pole of the square, with cameras and a planter box round its foot, beside the cross', .95, lambda x, y: not c_ or 1.9 < hyp(x - c_['x'], y - c_['y']) < 7 and -(x - c_['x']) * uy * (1 if ux > 0 else -1) + (y - c_['y']) * abs(ux) > .8)       # on its north-east side, left of it as seen from Catargiu
    if U:
        c, s = cos(U['h']), sin(U['h'])
        for i in range(3): add('street2_bike_hoop', U['x'] + c * (-3.6 + 2.3 * i) + s * 2.2, U['y'] + s * (-3.6 + 2.3 * i) - c * 2.2, U['h'] + .0, 'inferred', 'Photos magheru_north/06 and 08: black hoops along the stair parapet', 2)
    for i, kind in enumerate(('yellow', 'blue', 'green')): x = 28.4 + .455 * i; add('street2_waste_bell_' + kind, x + .9, -164.6 - 1.32 * i, 0, 'inferred', 'Photo magheru_north/06: yellow, blue and green bells at the kerb about 10 m right of the lift', 4, to_road)
    for x, y, t in ((24.6, -146.5, 'motorcycles parked between the shelter and the lift'), (25.6, -148.2, 'motorcycles parked between the shelter and the lift')): add('street2_delivery_scooter', x + 2, y, 0, 'inferred', 'Photo magheru_north/05: ' + t, 4, lambda x, y: along(x, y) + .5)
    for x, y in ((-1, -75), (.4, -76.6)): add('street2_delivery_scooter', x, y, 0, 'inferred', 'Photo square_views/02: delivery riders wait on the pavement by the metro; spot guessed', 4, lambda x, y: off_road(x, y) + .4)
    add('street2_delivery_scooter', 6, 20.5, 0, 'guessed', 'Parked outside the cafes on Dacia', 5, off_road)
    # ---- wires need poles before trees and bollards fill the kerbs
    wires_plan()
    # ---- trees
    lin, pla, thin = 'street_tree_linden_winter', 'street_tree_plane_winter', 'street3_tree_linden_young_winter'; some = lambda x, y: lin if dice(x, y, 20) < .5 else thin
    def tree(m, x, y, h, basis, source, reach=0., **k):
        o = add(m, x, y, h, basis, source, reach, **k); return clear_road(o) if o else o
    for x, y in C['trees']:
        if near(x, y, RAD) and rd(x, y) > .6: p = abs((x + 133.3) * .571 + (y - 91.) * .821) < 1.5 and x < -130; tree(pla if p else lin, x, y, 2.4 * x % 6.28, 'stated', 'Tree in the map' + (', oriental plane, 10 m, in the Catargiu row' if p else ', kind unknown'), 2)
    for d, off in ((1., 9.8), (5.3, 8.4), (13.6, 8.6), (19., 8.2), (24.5, 8.6), (33., 8.4), (41., 8.8), (47.5, 8.3)):
        y = -85.4 - .944 * d; g = trace(-1 + .35 * d, y, off, 'R', .3)[0]; tree(lin, g[0], g[1], d * 1.7 % 6.28, 'inferred', 'Photos magheru_north/11 and 12: loose row of limes about 8 m behind the kerb; spacing read from the photos', 2.5)
    n0 = len(ITEMS); n = row(some, (-56, -15), 1.25, 'L', 11.5, 'inferred', 'Photos magheru_north/07 and 13: thin street trees at the west kerb of Magheru; spots guessed', lambda x, y: x * 3.1 % 6.28, 5., length=64); n += row(some, (-26.5, -93), 1.25, 'L', 11.5, 'inferred', 'Photos magheru_north/07 and 13: thin street trees at the west kerb of Magheru; spots guessed', lambda x, y: x * 3.1 % 6.28, 4.)
    cat = 'Photos catargiu_dacia/01 and 02: big trees on the verge of both pavements; spots guessed'; row(pla, (-104, 86.5), 1.5, 'L', 10.5, 'inferred', cat, lambda x, y: x * 2.3 % 6.28, 6., length=88); row(pla, (-120, 65.5), 1.5, 'R', 10.5, 'inferred', cat, lambda x, y: x * 2.9 % 6.28, 6., length=78)
    for o in ITEMS[n0:]:
        clear_road(o)
        if o['_in'] > 4 and o['model'] == lin: o['model'] = thin; clear_road(o)            # no room for a full crown between the front and the road
        if o['_in'] > 4: ITEMS.remove(o); REFUSED.append((o['model'], round(o['x'], 1), round(o['y'], 1), 'branches would stand in a wall, roof or lamp', o['basis']))
    for x, y in ((-35, 78.5), (-45, 85)): tree(lin, x, y, x % 6.28, 'inferred', 'Photos no6_ase_palace/01 and 08: small trees before the Academy; spots guessed', 3)
    # ---- furniture whose exact spot is a guess
    for x, y, t in ((-24, -11.5, 'Magheru east'), (-57.5, -17, 'Magheru west'), (-113, 53, 'Catargiu'), (-101.5, 85, 'Catargiu'), (-11, 45.4, 'Dacia north'), (-119, 17.8, 'Dacia west'), (139, 46, 'Dorobantilor'), (166, 18.5, 'Dorobantilor')): add('street_utility_cabinet' if x in (-24, -101.5, 139) else 'street3_cabinet_a' if x in (-57.5, -11, 166) else 'street3_cabinet_b', x, y, 0, 'guessed', 'Signal and power cabinet near the lights, ' + t, 6, to_road)
    add('street_advertising_column', -41, 79.5, 0, 'guessed', 'Advertising stands on this pavement in photos no6_ase_palace/08 to 10, its kind and spot guessed', 5); add('street_advertising_column', -18.5, 8, 0, 'guessed', 'South-east corner; advertising stands there in the photos, its kind guessed', 5)
    for y in (-100, -106.5, -133, -152): p = trace(-1 + .35 * (-85.4 - y), y, 6.4, 'R', .3)[0]; add('street_bench', p[0], p[1], 0, 'inferred', 'Photos magheru_north/06, 11, 12: people sit on low walls and slabs behind the stops; benches stand in for them, spots guessed', 3, to_road)
    for x, y in ((-49, 86.2), (-54, 87.2), (-29, 77)): add('street_bench', x, y, 0, 'guessed', 'Wide pavement before the Academy', 4, to_road)
    for x, y in ((-15.5, 17.0), (-13.0, 20.5), (36.5, -161), (34.8, -157.5), (3, 44.9), (6, 44.9)): add('street2_low_planter', x, y, 0, 'guessed', 'Low green edge of a terrace, as in photos magheru_north/02 and 06; spot guessed', 4, to_road)
    for x, y, t in ((-90.5, 118, 'Caderea Bastiliei'), (-71.5, 112, 'Caderea Bastiliei'), (-56, -83.5, 'Biserica Amzei'), (26, 55, 'Stanislav Cihoschi'), (-95, -60, 'Mendeleev')): add('street2_waste_container', x, y, 0, 'guessed', 'Side street ' + t, 7, to_road)
    row('street2_bin_framed', (-26.5, -8), .75, 'R', 23., 'inferred', 'Photos magheru_north/05, 06, 11, 12, 13: framed bins along the east kerb about every 20 m; spots guessed', along, 14.)
    row('street2_bin_framed', (-56, -15), .75, 'L', 38., 'guessed', 'West kerb of Magheru', along, 18., length=64); row('street2_bin_framed', (-26.5, -93), .75, 'L', 38., 'guessed', 'West kerb of Magheru', along, 12.)
    for s0, hand in (((-19, 43.6), 'R'), ((-10, 23.8), 'L'), ((-104, 86), 'L'), ((-120, 65), 'R')): row(bin_, s0, .8, hand, 48., 'guessed', 'Usual spacing along Dacia and Catargiu', to_road, 9., length=85)
    # ---- railings
    low = 'Photos no1_nicolae_petrascu/04 and 05: low rail at the kerb beside the zebra before no. 1; the model is our 1 m railing'
    row('street_railing_2m', (-91.5, 6.2), .42, 'L', 2.03, 'inferred', low, end=(-79.2, -.6), length=16); row('street_railing_2m', (-67.5, -4.8), .42, 'L', 2.03, 'guessed', 'Corner between two crossings, where people would otherwise step out', first=1., length=9)
    # ---- bollards
    knocked = lambda x, y: None if dice(x, y, 1) < .10 else 'street3_bollard_leaning' if dice(x, y, 1) < .18 else 'street3_bollard_stub' if dice(x, y, 1) < .23 else 'street_bollard'
    balls = 'Photos magheru_north/02, 05, 06, 11, 12, 13 and no8_sabba_stefanescu/01: grey stone balls at the kerb, about 1.45 m apart, left out before shelters'
    any_ = lambda x, y: dice(x, y, 21) * 6.283; ball = lambda x, y: None if dice(x, y, 22) < .04 else 'street2_ball_bollard'      # no two turned the same way, a few gone
    row(ball, (-27.5, -6.2), .42, 'R', 1.45, 'inferred', balls, any_, first=.4); row(ball, (-29.2, 2.5), .42, 'L', 1.45, 'inferred', balls, any_, first=.3, end=(-16.5, 23.9))
    isl = 'Photos no6_ase_palace/10, no9_curved_block/03, square_views/01: rows of dark posts with a light band round the islands, about 1.7 m apart; which island is worked out by eye'
    row('street_bollard', (-44.6, 33), .5, 'L', 1.75, 'inferred', isl, any_, length=95); row('street_bollard', (-86.5, 40), .5, 'L', 1.75, 'inferred', isl, any_, length=75)
    row('street_bollard', (-18.5, 43.3), .45, 'L', 2.4, 'inferred', 'Photo no8_sabba_stefanescu/01: single posts at the kerb left of the Dacia crossing', length=26, first=.5)
    cp = 'Photos catargiu_dacia/01 and 02: dark posts with a light band on the verge, about 2.2 m apart, some leaning, some gone'; row(knocked, (-104, 86), .5, 'L', 2.25, 'inferred', cp, length=88); row(knocked, (-120, 65), .5, 'R', 2.25, 'inferred', cp, length=78)
    wp = 'Photo magheru_north/07 (2023): slim plain grey posts at the west kerb of Magheru, about 1.9 m apart; none before the shelters at no. 41 in photo magheru_north/14'; sh_ = [o for o in ITEMS if o['model'] == sh]
    stops = lambda x, y: any(hyp(o['x'] - x, o['y'] - y) < 4.3 for o in sh_); slim = lambda x, y: 'street3_slim_post_leaning' if dice(x, y, 2) < .08 else 'street3_slim_post' if dice(x, y, 2) < .97 else 'street3_bollard_stub'
    row(slim, (-56.2, -13.2), .45, 'L', 1.9, 'inferred', wp, first=.5, length=64, skip=stops); row(slim, (-26.5, -92.5), .45, 'L', 1.9, 'inferred', wp, first=.5, skip=stops)
    # ---- covers
    dr = 'Gully grates at the kerb, usual spacing'
    for s0, hand, ln in (((-27.5, -6), 'R', 1e9), ((-56, -14), 'L', 66), ((-26.5, -93), 'L', 1e9), ((-29.5, 3), 'L', 150), ((150, 43.6), 'L', 195), ((-104, 86), 'L', 88), ((-120, 65), 'R', 78), ((-113, 35.8), 'L', 120), ((-118, 18.5), 'R', 90), ((-44.6, 33), 'L', 80), ((-86.5, 40), 'L', 70)): row('street2_drain_cover', s0, -.235, hand, 21., 'guessed', dr, first=7., length=ln)
    add('street2_manhole_road', -11.5, -105, 0, 'inferred', 'Photo magheru_north/05: round cover in the southbound side; spot guessed', 4)
    for i, (w, o, gap) in enumerate(((44499684, 1.7, 41), (668307642, -1.7, 43), (543523320, 1.7, 37), (130848152, 1.6, 39), (232079775, -1.6, 47), (723802758, 1.7, 44), (668307633, 1.7, 45), (1320256482, -1.7, 46), (778823268, 3.3, 38), (28869538, 0, 26), (23781801, 1.7, 30), (23781788, -1.7, 27), (125445934, 1.5, 48), (119238385, -1.5, 45))):
        p = resample(ROADS[w]['p'], 1.)
        for j in range(9 + i, len(p) - 4, gap): (x, y), (u, v) = p[j], p[j + 1]; add('street2_manhole_road', x + (v - y) * o, y - (u - x) * o, i + j, 'guessed', 'Sewer cover in a lane, usual spacing', 1.5, quiet=True)
    for s0, off, hand, gap in (((-27.5, -6), 3.2, 'R', 34.), ((-56, -14), 2.3, 'L', 39.), ((-26.5, -93), 2.3, 'L', 36.), ((-18, 44), 2.4, 'R', 27.), ((-12, 23.6), 1.9, 'L', 41.), ((-120, 65), 2.6, 'R', 37.), ((-104, 86), 2.6, 'L', 40.)): row('street2_manhole_pavement', s0, off, hand, gap, 'guessed', 'Cable and water covers in the pavement, usual spacing', to_road, 6., length=85)
    life(); settle()

# ------------------------------------------------------------------ trolleybus wires
def resample(p, step):
    out = [tuple(p[0])]; left = step
    for a, b in zip(p, p[1:]):
        l = hyp(b[0] - a[0], b[1] - a[1]); t = left
        while t <= l: out.append((a[0] + (b[0] - a[0]) * t / l, a[1] + (b[1] - a[1]) * t / l)); t += step
        left = t - l
    return out
# The two directions follow the bus relations on ways tagged trolley_wire=yes. Minus: driven against the way's own direction.
ROUTES = {'to_Catargiu': [-232079825, -452252360, 232079775, 130848151, 28869538, 668307633], 'to_Dacia_east': [1320256482, 452252352, 448266587, 778823269, 778823265, 448792279, 448266583, 448266586, 1214130905, 119238380, 723802758, 669156737, 232079825]}
KERBLANE = {452252360: 0., 130848151: 6.2}; HW, GAP, SPANZ, EYE = 5.64, .60, 6.10, 7.1            # 5.64 leaves 5.5 m under the deepest sag; wire height over the road, gap of the pair, height of the span wire over the pair, eye band on the pole
SUPPORT = []; LINES = {}
def route(ids, sig=6.):
    raw = []
    for i in ids:
        r = ROADS[abs(i)]; p = r['p'][::-1] if i < 0 else r['p']; o = KERBLANE.get(abs(i), r['w'] / 2 - 1.95); q = resample(p, .5)
        new = [(a[0] + (b[1] - a[1]) / l * o, a[1] - (b[0] - a[0]) / l * o) for a, b in zip(q, q[1:]) for l in (hyp(b[0] - a[0], b[1] - a[1]) or 1,)]
        raw += new
    raw = resample(raw, .5); w = [math.exp(-(k * .5 / sig) ** 2 / 2) for k in range(int(3 * sig / .5))]; n = len(raw); out = []
    for i in range(n):                      # smooth, with the window shrinking toward the two ends
        m = min(i, n - 1 - i, len(w) - 1); s = w[0]; x, y = raw[i][0] * s, raw[i][1] * s
        for k in range(1, m + 1): x += w[k] * (raw[i - k][0] + raw[i + k][0]); y += w[k] * (raw[i - k][1] + raw[i + k][1]); s += 2 * w[k]
        out.append((x / s, y / s))
    return [p for p in clear_masts(resample(out, .5)) if near(*p, RAD)]
CLEAR = 5.6 + GAP / 2 + 1.                          # a signal arm reaches 5.6 m over the road; the wires pass its tip with a metre to spare
def clear_masts(L):
    """Lead the wires round the tips of the signal arms the game puts up, easing out and back over 24 m."""
    for p in RESERVED:
        if not p.get('mast'): continue
        ax, ay = sin(p['h']), -cos(p['h']); at = [((x - p['x']) * ax + (y - p['y']) * ay, abs((x - p['x']) * ay - (y - p['y']) * ax)) for x, y in L]; idx = [i for i, (u, v) in enumerate(at) if v < 3 and -1 < u < 14]
        if not idx or min(at[i][0] for i in idx) >= CLEAR: continue
        k = CLEAR - min(at[i][0] for i in idx); i0, i1 = min(idx), max(idx); new = [(x + ax * k * e, y + ay * k * e) for i, (x, y) in enumerate(L) for d in (max(i0 - i, i - i1, 0) / 48,) for e in ((.5 + .5 * cos(pi * d) if d < 1 else 0.),)]
        for i, (a, b) in enumerate(zip(L, new)):     # as far as the road allows
            f = 1.
            while f > 0 and rd(*b) > max(-1.1, rd(*a)): f -= .05; b = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            new[i] = b
        L = new
    return L
HOLD = {POLE: (7.1, .14), ONE: (7.1, .072), TWIN: (7.1, .072), MAST: (7.5, .098)}       # what may carry wires: height of the eye, distance from the axis; Magheru's lamps are not on a wired road
ARM = 5.2                                           # a pole this close carries the pair on a bracket arm, as in photos no8_sabba_stefanescu/01 and no5_gheorghe_petrascu/07
CABLES = []
def seg_gap(p, q, a, b):
    """Shortest distance in plan between two straight pieces."""
    c = lambda o, u, v: (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    if c(p, q, a) * c(p, q, b) < 0 and c(a, b, p) * c(a, b, q) < 0: return 0.
    def d(o, u, v): l = (v[0] - u[0]) ** 2 + (v[1] - u[1]) ** 2 or 1e-9; t = max(0, min(1, ((o[0] - u[0]) * (v[0] - u[0]) + (o[1] - u[1]) * (v[1] - u[1])) / l)); return hyp(o[0] - u[0] - t * (v[0] - u[0]), o[1] - u[1] - t * (v[1] - u[1]))
    return min(d(p, a, b), d(q, a, b), d(a, p, q), d(b, p, q))
def mast_arms(): return [((p['x'], p['y']), (p['x'] + sin(p['h']) * 5.6, p['y'] - cos(p['h']) * 5.6)) for p in RESERVED if p.get('mast')]
def wires_plan():
    global LINES
    arms = mast_arms(); free = lambda p, q, m=1.: all(seg_gap(p, q, a, b) > m for a, b in arms); open_ = lambda p, q: all(bd(p[0] + (q[0] - p[0]) * i / 16, p[1] + (q[1] - p[1]) * i / 16) > .3 for i in range(16))
    kind = lambda x, y: POLE if any('lamp' in o['model'] and hyp(o['x'] - x, o['y'] - y) < 17 for o in ITEMS) or (lambda h: rd(x + sin(h) * 1.6, y - cos(h) * 1.6) > -.3)(arm(x, y)) else ONE       # a new pole carries a lamp too, unless one stands near
    def old(cx, cy, a):
        """A pole or lamp that already stands on the side a, up to 36 m away. Returns (cost, kind, x, y, z, radius)."""
        got = None
        for o in ITEMS:
            if o['model'] not in HOLD: continue
            dx, dy = o['x'] - cx, o['y'] - cy; l = hyp(dx, dy)
            if not 1.2 < l < 36: continue
            t = abs((atan2(dy, dx) - a + pi) % (2 * pi) - pi) * 180 / pi
            if t > 42 or not free((cx, cy), (o['x'], o['y'])) or not open_((cx, cy), (o['x'], o['y'])): continue
            z, r = HOLD[o['model']]; q = (l * .55 + t * .12, 'arm' if l <= ARM and t < 35 else 'old', o['x'], o['y'], o['z'] + z, r); got = min(got or (9e9,), q)
        return got
    def fresh(cx, cy, a):
        """Room for a new pole on that side, on a pavement and never on an island, or a plain wall close to the kerb."""
        got = None
        for d in (0, 8, -8, 16, -16, 26, -26, 36, -36):
            b = a + math.radians(d); ux, uy = cos(b), sin(b); kerb = None; t = 1.5
            while t < 30:
                x, y = cx + ux * t, cy + uy * t; k = rd(x, y)
                if k > .16 and kerb is None: kerb = t
                if kerb is not None and k < 0: kerb = None
                if k < -1: t += -k - .5; continue
                if kerb is not None:
                    w, who = bd(x, y, True)
                    if w < .06:
                        if (y > 40 or x > 60) and x > 24 and who[1] > 9 and t - kerb < 9 and free((cx, cy), (x, y)): got = min(got or (9e9,), (t + abs(d) * .12 + 4, 'wall', x, y, 8., 0.))
                        break
                    if k > .45 and t - kerb < 4 and not island(x, y) and free((cx, cy), (x, y)):
                        m = kind(x, y)
                        if not fault(dict(model=m, x=x, y=y, h=arm(x, y) if m == ONE else b, z=KERB)): got = min(got or (9e9,), (t * .55 + abs(d) * .12 + (t - kerb) * .5 + 9, 'new', x, y, KERB + HOLD[m][0], HOLD[m][1])); break
                    if t - kerb > 9: break
                t += .25
        return got
    for name, ids in ROUTES.items():
        L = LINES[name] = route(ids); n = len(L); turn = [0.] * n
        for i in range(8, n - 8): a, b, c = L[i - 8], L[i], L[i + 8]; turn[i] = abs((atan2(c[1] - b[1], c[0] - b[0]) - atan2(b[1] - a[1], b[0] - a[0]) + pi) % (2 * pi) - pi) / 4
        i = 4; last = -99
        while i < n - 3:
            best = None; bent = max(turn[max(0, i - 4):i + 5]); w = 13 if bent < .025 else 7
            for new in (False, True):            # what stands already first, new poles only if that will not do
                for j in range(max(3, i - w, last + 12), min(n - 3, i + w + 1), 1 if not new else 4):
                    (x, y), (u, v) = L[j], L[j + 2 if j + 2 < n else j - 2]; h = atan2(v - y, u - x) if j + 2 < n else atan2(y - v, x - u)
                    if any(seg_gap((x, y), (x, y), a, b) < 1.6 for a, b in arms): continue
                    r, l = (min((q for q in (old(x, y, h + e), fresh(x, y, h + e) if new else None) if q), default=None) for e in (-pi / 2, pi / 2)); one = [q for q in (r, l) if q and (q[1] == 'arm' or q[1] == 'new' and hyp(q[2] - x, q[3] - y) <= ARM)]
                    p_, n_ = L[max(0, j - 10)], L[min(n - 1, j + 10)]; bow = (x - p_[0]) * (n_[1] - y) - (y - p_[1]) * (n_[0] - x); out_ = r if bow > 0 else l      # on a left bend the outside is on the right
                    c = sum(q[0] if q else 60 for q in (r, l)) + 6; ends = (r, l)
                    if turn[j] > .012 and out_ and out_[0] + 14 < c: c = out_[0] + 14; ends = (r, None) if out_ is r else (None, l)      # a pull-off: the wire's own tension is the other side
                    if one: q = min(one); c, ends = q[0], (q, None) if q is r else (None, q)
                    c += abs(j - i) * .22
                    if best is None or c < best[0]: best = (c, j, h, ends)
                if best and best[0] < 40: break
            if best is None: i += 6; continue
            c, j, h, pair = best; ends = []; last = j            # never two supports within 6 m
            for q in pair:
                if not q: ends.append(None); continue
                if q[1] == 'new': m = kind(q[2], q[3]); add(m, q[2], q[3], arm(q[2], q[3]) if m == ONE else atan2(L[j][1] - q[3], L[j][0] - q[2]), 'guessed', 'Pole for the trolleybus wires' + (', which carries a lamp as well, as in photo no5_gheorghe_petrascu/07' if m == ONE else '') + '; the wires are mapped (trolley_wire=yes on these roads), the poles are not', 0)
                ends.append(('arm' if q[1] in ('arm', 'new') and hyp(q[2] - L[j][0], q[3] - L[j][1]) <= ARM else 'wall' if q[1] == 'wall' else 'old', *q[2:]))
            SUPPORT.append(dict(line=name, i=j, x=L[j][0], y=L[j][1], h=h, ends=ends)); t = max(turn[min(n - 1, j)], turn[min(n - 1, j + 16)], turn[min(n - 1, j + 30)]); i = j + int((25 if t < .008 else 17 if t < .025 else 12 if t < .05 else 9) / .5)
    # bundles of black telephone and data cable from pole to pole along the pavements, as in photos no8_sabba_stefanescu/01 and no5_gheorghe_petrascu/07
    H = [o for o in ITEMS if o['model'] in (POLE, ONE, TWIN) and not island(o['x'], o['y'])]; deg = collections.Counter(); pairs = sorted((hyp(a['x'] - b['x'], a['y'] - b['y']), i, j) for i, a in enumerate(H) for j, b in enumerate(H[:i]))
    for d, i, j in pairs:
        a, b = (H[i]['x'], H[i]['y']), (H[j]['x'], H[j]['y'])
        if not 9 < d < 33 or deg[i] > 1 or deg[j] > 1 or any(rd(a[0] + (b[0] - a[0]) * k / 12, a[1] + (b[1] - a[1]) * k / 12) < -.6 for k in range(13)) or not open_(a, b) or not free(a, b, .6): continue
        deg[i] += 1; deg[j] += 1; CABLES.append(((*a, H[i]['z'] + 6.45), (*b, H[j]['z'] + 6.45)))

# ------------------------------------------------------------------ life at street level
def nearest_road(x, y, but=None):
    best = (99., '')
    for ax, ay, dx, dy, w, i in SEG.at(x, y):
        nm = ROADS[i]['name'] if i else ''
        if w > 0 and nm and nm != but: t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9))); best = min(best, (hyp(x - ax - t * dx, y - ay - t * dy) - w, nm))
    return best
PLATES = {'Piața Romană': ('romana', 3), 'Bulevardul General Gheorghe Magheru': ('magheru', 2), 'Bulevardul Dacia': ('dacia', 3), 'Bulevardul Lascăr Catargiu': ('catargiu', 2), 'Strada Căderea Bastiliei': ('bastiliei', 1), 'Strada Dimitri Ivanovici Mendeleev': ('mendeleev', 1), 'Calea Dorobanților': ('dorobanti', 2)}
KERBS = (((-27.5, -6.2), 'R', 1e9), ((-56, -14), 'L', 66), ((-26.5, -93), 'L', 1e9), ((-19, 43.6), 'R', 85), ((-10, 23.8), 'L', 85), ((-104, 86), 'L', 88), ((-120, 65), 'R', 85))       # starting point beside a kerb, side of the road, how far
def life():
    lamps = [o for o in ITEMS if o['model'] in (ONE, TWIN)]; posts = [o for o in ITEMS if o['model'] in (ONE, TWIN, POLE, 'street_lamp_double_arm') and not island(o['x'], o['y'])]; kinds = lambda *m: [o for o in ITEMS if o['model'] in m]
    hang = lambda m, o, h, basis, why: ITEMS.append(dict(model=m, x=o['x'], y=o['y'], z=o['z'], h=h, basis=basis, source=why))
    # ---- on poles
    for road, (key, many) in PLATES.items():
        c = sorted((nearest_road(o['x'], o['y'], road)[0], k) for k, o in enumerate(posts) if nearest_road(o['x'], o['y'])[1] == road and rd(o['x'], o['y']) < 4 and not inview(o)); used = []
        for d, k in c:
            o = posts[k]
            if len(used) < many and all(hyp(o['x'] - q['x'], o['y'] - q['y']) > 38 for q in used): used.append(o); hang('street3_name_plate_' + key, o, to_road(o['x'], o['y']), 'guessed', 'Real street name; green plates on lamp poles near corners as in photos catargiu_dacia/02 and no8_sabba_stefanescu/01, which pole is a guess')
    for o in lamps:
        d = dice(o['x'], o['y'], 3); isl = island(o['x'], o['y'])
        if d < .72: hang('street3_pole_papers_a' if d < .36 else 'street3_pole_papers_b', o, dice(o['x'], o['y'], 4) * 6.283, 'guessed', 'Papers and what is left of them on lamp poles, as in photo no5_gheorghe_petrascu/07')
        if dice(o['x'], o['y'], 5) < .34 and not isl and not inview(o): hang('street3_pole_box', o, off_road(o['x'], o['y']), 'guessed', 'Joint box and coil of spare cable on a pole, as in photos no5_gheorghe_petrascu/07 and no8_sabba_stefanescu/01')
    # ---- beside things that stand there
    for o in kinds('street_bus_shelter'):
        c, s_ = cos(o['h']), sin(o['h'])
        for e in (-3.6, 3.7):
            if add('street3_timetable_case', o['x'] - .2 * c - e * s_, o['y'] - .2 * s_ + e * c, o['h'] - pi / 2, 'guessed', 'Timetable case beside a stop', 1.5, quiet=True): break
    def by(model, o, d, h=None, why='', reach=1.5, k=6):  # near an item, on the side the dice choose
        a = dice(o['x'], o['y'], k) * 6.283; return add(model, o['x'] + d * cos(a), o['y'] + d * sin(a), a * 2 if h is None else h, 'guessed', why, reach, quiet=True)
    for i, o in enumerate(kinds('street2_bike_hoop')): add(('street3_bicycle_black', 'street3_bicycle_red')[i % 2], o['x'] + .42 * cos(o['h']), o['y'] + .42 * sin(o['h']), o['h'] + pi / 2 + (.05 if i % 2 else pi - .04), 'guessed', 'Bicycle locked to the hoop', .5, quiet=True)
    n = 0
    for o in sorted(posts, key=lambda o: dice(o['x'], o['y'], 7)):
        if n < 6 and near(o['x'], o['y'], 150) and not any(hyp(q['x'] - o['x'], q['y'] - o['y']) < 40 for q in kinds('street3_bicycle_black', 'street3_bicycle_red')):
            g = grad(o['x'], o['y']); f = .33 + foot(o['model'])[1]; n += bool(add('street3_bicycle_black' if n % 2 else 'street3_bicycle_red', o['x'] + g[0] * f, o['y'] + g[1] * f, along(o['x'], o['y']) + (pi if n % 3 else 0), 'guessed', 'Bicycle locked to a lamp pole, as in photo magheru_north/14; which pole is a guess', .4, quiet=True))
    at = [(o['x'], o['y']) for o in kinds('street_metro_entrance', 'street2_flower_kiosk', 'street2_bike_dock', 'street_advertising_column')] + [(-41, 80), (-93, 72), (-104, 30), (-29, 0), (2, 44), (-58, -14)]
    for i, (x, y) in enumerate(at):
        o = add('street3_kick_scooter', *(pull(x, y, 2.) if i % 2 else (x, y)), 0, 'guessed', 'Hired kick scooter left on the pavement, as in photos no8_sabba_stefanescu/01 and no5_gheorghe_petrascu/07; spot guessed', 6, lambda x, y: along(x, y) + dice(x, y, 8) - .5, quiet=True)
        if o and i % 3 == 0: add('street3_kick_scooter', o['x'] - .62 * sin(o['h']), o['y'] + .62 * cos(o['h']), o['h'] + .07, 'guessed', 'A second one beside it', .6, quiet=True)
    for x, y in ((9, 45.5), (-52, -26), (2.5, 21)): add('street2_delivery_scooter', *pull(x, y, 1.9), 0, 'guessed', 'Waiting outside places that sell food; spot guessed', 5, lambda x, y: along(x, y) + .35, quiet=True)
    # ---- against the walls: tubs beside doors, power cabinets
    def wall(model, start, hand, ln, first, gap, off, why, most=99):
        pts = trace(*start, 1., hand, ln); want = first; got = 0
        for x, y, s_ in pts:
            if s_ < want or got >= most: continue
            g = grad(x, y); t = 0; want = s_ + gap; ok = False
            while t < 16 and not ok: d = bd(x + g[0] * t, y + g[1] * t); ok = d <= off + .02; t += max(.02, (d - off) * .9) if not ok else 0
            if ok: u, v = x + g[0] * t, y + g[1] * t; e = .05; bx, by_ = bd(u + e, v) - bd(u - e, v), bd(u, v + e) - bd(u, v - e); got += bool(add(model, u, v, atan2(by_, bx), 'guessed', why, .8, quiet=True))
    for k, (st, hand, ln) in enumerate(KERBS[:5]): wall('street3_planter_shrub', st, hand, ln, 11. + 3 * k, 26., .52, 'Clipped evergreen in a tub beside a door or shop front; spots guessed'); wall('street3_cabinet_a' if k % 2 else 'street3_cabinet_b', st, hand, ln, 24. + 5 * k, 64., .32, 'Power cabinet against the wall; spot guessed')
    # ---- on the ground
    for k, (st, hand, ln) in enumerate(KERBS):
        for off, first, gap in ((1.7, 5. + k, 17.), (2.9, 13. + k, 23.)): row(lambda x, y: ('street3_patch_a', 'street3_patch_b', 'street3_patch_c')[int(dice(x, y, 9) * 3)], st, off, hand, gap, 'guessed', 'Repair in the pavement after digging; spots guessed', along, first, length=ln)
    trees = [o for o in ITEMS if '_tree_' in o['model']]; near_tree = lambda x, y, r: any(abs(o['x'] - x) < r and abs(o['y'] - y) < r and hyp(o['x'] - x, o['y'] - y) < r for o in trees)
    for st, hand, ln in KERBS + (((-44.6, 33), 'L', 80), ((-86.5, 40), 'L', 70)):
        row(lambda x, y: None if dice(x, y, 10) < (.12 if near_tree(x, y, 4) else .45 if near_tree(x, y, 8) else .86) else 'street3_leaves_kerb_a' if near_tree(x, y, 4) and dice(x, y, 11) < .6 else 'street3_leaves_kerb_b', st, -.22, hand, 2.1, 'guessed', 'Dry leaves the wind leaves along the kerb in December, most of them near the trees', to_road, 1., length=ln)
    for o in trees:
        if near(o['x'], o['y'], 170) and dice(o['x'], o['y'], 12) < .62 and not green(o['x'], o['y']): by('street3_leaves_loose_a' if dice(o['x'], o['y'], 13) < .5 else 'street3_leaves_loose_b', o, 1.5, None, 'Dry leaves under a tree')
    for o in kinds('street_bin', 'street2_bin_framed', 'street2_waste_container', 'street2_ticket_kiosk', 'street2_waste_bell_blue'):
        if dice(o['x'], o['y'], 14) < .75: by('street3_litter_a' if dice(o['x'], o['y'], 15) < .5 else 'street3_litter_b', o, 1.1, None, 'Litter round a bin or counter')
    for o in kinds('street2_waste_container', 'street2_waste_bell_yellow') + [o for o in kinds('street2_bin_framed') if dice(o['x'], o['y'], 16) < .12]: by('street3_waste_bags', o, 1.5, to_road(o['x'], o['y']), 'Sacks put out beside a bin', 2.)
    for o in kinds('street_bench', 'street2_flower_kiosk', 'street_newspaper_kiosk', 'street2_drinking_fountain', 'street2_wooden_cross', 'street_metro_entrance'):
        if dice(o['x'], o['y'], 17) < .8: by('street3_pigeons_a' if dice(o['x'], o['y'], 18) < .55 else 'street3_pigeons_b', o, 2.6, None, 'Pigeons where people sit and eat', 2.5)
    for x, y in ((-79, 29), (-52, 48)): add('street3_pigeons_a', x, y, x, 'guessed', 'Pigeons on the traffic islands', 3, quiet=True)

# ------------------------------------------------------------------ run, test, write
def settle():
    """Things placed later can narrow the way past earlier ones: take away guessed things until 1.2 m is free again."""
    for it in list(ITEMS):
        if it['model'] in FLAT or HUNG(it['model']) or it not in ITEMS or green(it['x'], it['y']): continue
        w, full, end = passage(it, around(it, 12) + [it])
        if w > 1.199 or end == 'road': continue
        c = sorted((hyp(o['x'] - it['x'], o['y'] - it['y']), k) for k, o in enumerate(ITEMS) if o['basis'] == 'guessed' and o['model'] not in POLES and o['model'] not in FLAT and not HUNG(o['model']) and hyp(o['x'] - it['x'], o['y'] - it['y']) < 3)
        if c: o = ITEMS.pop(c[0][1]); REFUSED.append((o['model'], round(o['x'], 1), round(o['y'], 1), 'left only %.2f m to walk past' % w, o['basis']))
def run():
    place(); print('placed', len(ITEMS), 'items'); tests()
def tests():
    bad = []; free = []; tight = []
    for it in ITEMS:
        ITEMS_ = [o for o in ITEMS if o is not it]; m = it['model']; f = ''
        for x, y in samples(it, .1):
            d = rd(x, y)
            if m in INROAD: f = f or ('' if d < 0 else 'cover off the road')
            elif d < .16: f = f or 'on a carriageway or kerbstone'
            elif bd(x, y) < 0: f = f or 'inside a building'
            if m in INROAD and oncross(x, y, -.4) or m not in INROAD and oncross(x, y, -.05): f = f or 'on a crossing'
        P = corners(it)
        if HUNG(m): f = ''; P = []
        for o in around(it, 12):
            if m not in FLAT and not HUNG(m) and overlap(P, corners(o)): f = f or 'into ' + o['model']
        if m not in FLAT and not HUNG(m) and not green(it['x'], it['y']):
            w, full, end = passage(it, around(it, 12) + [it]); it['_pass'] = w
            if end in ('building', 'fence', 'open'): free.append(w); tight.append((w, full, m, round(it['x'], 1), round(it['y'], 1)))
            if w < 1.199 and end != 'road': f = f or 'leaves %.2f m of a %.2f m pavement' % (w, full)
        if f: bad.append((m, round(it['x'], 2), round(it['y'], 2), f))
    n = collections.Counter(i['model'] for i in ITEMS); b = collections.Counter(i['basis'] for i in ITEMS); print('models:'); [print('  %4d %s' % (c, m)) for m, c in n.most_common()]
    print('basis', dict(b)); print('fences known', FENCES); print('TEST carriageway, building, crossing, collision, passage: %d items, %d faults' % (len(ITEMS), len(bad))); [print('  FAULT', *q) for q in bad]
    print('TEST narrowest free passage on pavements %.2f m over %d cross sections; tightest:' % (min(free), len(free)), sorted(tight)[:4]); print('not placed (%d):' % len(REFUSED)); [print('  ', *q) for q in REFUSED]
    out = []
    for name, L in LINES.items():
        for s in (GAP / 2, -GAP / 2): out += [(name, round(p[0], 1), round(p[1], 1)) for p, q in zip(L[1:], L) if rd(p[0] + (p[1] - q[1]) * 2 * s, p[1] - (p[0] - q[0]) * 2 * s) > -.5]
    one = []; pulls = 0
    fold = [(k, round(q[0], 1), round(q[1], 1)) for k, L in LINES.items() for p, q, r in zip(L, L[1:], L[2:]) if abs((atan2(r[1] - q[1], r[0] - q[0]) - atan2(q[1] - p[1], q[0] - p[0]) + pi) % (2 * pi) - pi) > .4]; print('TEST folds in the wires:', len(fold), fold[:3])
    for s in SUPPORT:
        if None in s['ends'] and not any(e and e[0] == 'arm' for e in s['ends']):
            L, i = LINES[s['line']], s['i']; a, b, c = L[max(0, i - 10)], L[i], L[min(len(L) - 1, i + 10)]; bow = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if (bow > 0) == bool(s['ends'][0]) and any(s['ends']): pulls += 1
            else: one.append((s['line'], round(s['x'], 1), round(s['y'], 1)))
    print('TEST pull-offs toward the outside of a bend:', pulls); print('TEST wires over the carriageway: %d points off it' % len(out), out[:3], '| supports', len(SUPPORT), 'held from one side only', one, '| spans', {k: [round((b['i'] - a['i']) * .5) for a, b in zip(q, q[1:])] for k in LINES for q in ([s for s in SUPPORT if s['line'] == k],)})
    k = collections.Counter(e[0] for s in SUPPORT for e in s['ends'] if e); print('TEST wires held by', dict(k), '| longest span wire %.1f m' % max([hyp(e[1] - s['x'], e[2] - s['y']) for s in SUPPORT for e in s['ends'] if e and e[0] != 'arm'] or [0]), '| cable bundles', len(CABLES))
    arms = mast_arms(); near_ = sorted((round(min(seg_gap(p, q, a, b) for L in LINES.values() for p, q in zip(L, L[1:])) - GAP / 2, 2), round(a[0], 1), round(a[1], 1)) for a, b in arms); print('TEST signal arms: plan distance from the nearest contact wire', near_[:4])
    near_ = sorted((round(seg_gap((s['x'], s['y']), (e[1], e[2]), a, b), 2), round(a[0], 1), round(a[1], 1)) for a, b in arms for s in SUPPORT for e in s['ends'] if e); print('TEST signal arms: plan distance from the nearest span wire', near_[:3])
    on = [(i['model'], round(i['x'], 1), round(i['y'], 1)) for i in ITEMS if i['model'] in (POLE, ONE, TWIN) and island(i['x'], i['y'])]; print('TEST poles and lamps on islands and medians:', len(on), on[:8])
    off = [(round(i['x'], 1), round(i['y'], 1)) for i in ITEMS if i['model'] == ONE and rd(i['x'] + sin(i['h']) * 1.6, i['y'] - cos(i['h']) * 1.6) > -.3]; print('TEST single-arm lamps whose head is not over the road:', len(off), off)
    low = [(i['model'][7:], round(i['x'], 1), round(i['y'], 1), i['_low']) for i in ITEMS if i.get('_low')]; print('TEST trees with branches below 4.5 m over a carriageway:', len(low), low); print('TEST trees with branches in a wall, pole or lamp:', [(i['model'][7:], round(i['x'], 1), round(i['y'], 1), i['_in']) for i in ITEMS if i.get('_in')])
    print('TEST distance of roofs from the carriageway:', [(o['model'].split('_', 1)[1], round(o['x'], 1), round(o['y'], 1), round(min(rd(*q) for q in samples(o)), 2)) for o in ITEMS if o['model'] in ('street_bus_shelter', 'street2_ticket_kiosk')])
    worst = []
    for e in SIGHT:
        eyes = e[6]; parts = [(o['model'], shade(o, e)) for o in ITEMS + RESERVED if o is not e[0] and tall(o) and hyp(o['x'] - e[2], o['y'] - e[3]) < 62]; parts = [p for p in parts if any(p[1])]
        c = [share([p[1][i] for p in parts]) for i in range(len(eyes))]; n = sum(v > .5 for v in c)
        if n: worst.append((n, sum(a > .5 and b > .5 for a, b in zip(c, c[1:])), e[0]['kind'], round(e[2], 1), round(e[3], 1), e[1], [(eyes[i][2], ' + '.join(sorted({m for m, q in parts if q[i]}))) for i, v in enumerate(c) if v > .5]))
    pts = sum(len(e[6]) for e in SIGHT); print('TEST signs and signals seen from every lane, 2 to 60 m before them: %d posts of %d, %d lanes, %d eye points, more than half hidden, by all items together, at %d; for 4 m or longer: %d' % (len({(e[2], e[3]) for e in SIGHT}), len(RESERVED), len(SIGHT), pts, sum(w[0] for w in worst), sum(w[1] > 0 for w in worst))); [print('   ', *w) for w in sorted(worst, key=lambda w: (-w[1], -w[0]))[:8]]
    return bad
def lights():
    out = []
    for i in ITEMS:
        for y, z in {'street2_lamp_single_arm': ((-1.6, 8.20),), 'street_lamp_double_arm': ((-2.09, 9.40), (2.09, 9.40)), 'street3_lamp_twin_arm': ((-1.45, 8.62), (1.45, 8.62))}.get(i['model'], ()): out.append([round(i['x'] - sin(i['h']) * y, 2), round(i['y'] + cos(i['h']) * y, 2), round(i['z'] + z, 2)])
    return out
def hints():
    """Advice for the importer, by model: how far it need be drawn (metres), whether it need cast a shadow, whether a car can hit it. Nothing breaks if it is ignored."""
    far = {'leaves': 70, 'litter': 60, 'patch': 110, 'pigeons': 70, 'pole_papers': 70, 'pole_box': 130, 'name_plate': 150, 'timetable': 130, 'waste_bags': 130, 'bollard': 170, 'slim_post': 170, 'bicycle': 150, 'kick_scooter': 130, 'planter': 170, 'cabinet': 170}; out = {}
    for m in sorted({i['model'] for i in ITEMS if i['model'].startswith('street3_')}):
        k = next((v for a, v in far.items() if a in m), 0); flat = any(a in m for a in ('leaves', 'litter', 'patch', 'pole_papers')); soft = flat or HUNG(m) or 'pigeons' in m
        if k: out[m] = dict(draw_distance_m=k, cast_shadow=not flat, collision=not soft)
    return out
def write():
    r = lambda i: {**{k: (round(v, 3) if isinstance(v, float) else v) for k, v in i.items() if not k.startswith('_')}, 'h': round((i['h'] + pi) % (2 * pi) - pi, 4)}; cut = []
    for i in ITEMS:
        if i['model'] == 'street_metro_entrance': cut.append([[round(v, 2) for v in p] for p in corners(i, 0, (-3.05, 3.05, -1.45, 1.45))])
    d = dict(about='Street furniture positions. Metres, x east, y north, z up; h in radians turns the model as built anticlockwise. Models are import/assets/<model>.glb. basis: stated = mapped coordinate moved at most 1.5 m; inferred = read from photos, or a mapped coordinate moved further; guessed = sensible place without evidence for the spot.', map_source=C['source'], replaces_builtin_lamps=True, replaces_builtin_trees=True, lamp_lights=lights(), ground_cutouts=cut, model_hints=hints(), items=[r(i) for i in ITEMS])
    with open(os.path.join(IMP, 'furniture.json'), 'w', encoding='utf8') as f:
        head = {k: v for k, v in d.items() if k != 'items'}; f.write(json.dumps(head, indent=1, ensure_ascii=False)[:-2] + ',\n "items": [\n' + ',\n'.join('  ' + json.dumps(i, ensure_ascii=False) for i in d['items']) + '\n ]\n}\n')
    json.load(open(os.path.join(IMP, 'furniture.json'), encoding='utf8')); print('wrote furniture.json,', len(ITEMS), 'items,', len(d['lamp_lights']), 'lamp lights')
COL = {'lamp': (240, 170, 0), 'trolley': (150, 40, 190), '_tree_': (40, 140, 50), 'bollard': (20, 20, 20), 'shelter': (0, 90, 200), 'kiosk': (0, 130, 120), 'signal': (220, 30, 30), 'metro': (0, 40, 160), 'lift': (0, 40, 160), 'bin': (120, 80, 30), 'bench': (170, 90, 20), 'waste': (60, 130, 160), 'slim_post': (20, 20, 20), 'cover': (90, 60, 60), 'manhole': (90, 60, 60), 'railing': (200, 60, 120), 'bus_stop': (0, 90, 200), 'leaves': (190, 120, 40), 'patch': (120, 120, 120), 'litter': (150, 150, 90), 'pigeon': (90, 90, 130), 'cross': (110, 60, 20), 'island_mast': (150, 40, 190), 'planter': (60, 110, 60), 'bicycle': (200, 40, 40), 'scooter': (200, 40, 40), 'cabinet': (120, 80, 30)}
def plan(path, x0, y0, x1, y1, k, names=True):
    from PIL import Image, ImageDraw
    K = k * 2; T = lambda p: ((p[0] - x0) * K, (y1 - p[1]) * K); im = Image.new('RGB', (int((x1 - x0) * K), int((y1 - y0) * K)), (226, 222, 212)); d = ImageDraw.Draw(im)
    for g in C['green']: d.polygon([T(p) for p in g], fill=(190, 212, 165))
    for r in C['roads']:
        w = r['w'] / 2
        for a, b in zip(r['p'], r['p'][1:]): l = hyp(b[0] - a[0], b[1] - a[1]) or 1; n = (-(b[1] - a[1]) / l * w, (b[0] - a[0]) / l * w); d.polygon([T(q) for q in ((a[0] - n[0], a[1] - n[1]), (b[0] - n[0], b[1] - n[1]), (b[0] + n[0], b[1] + n[1]), (a[0] + n[0], a[1] + n[1]))], fill=(168, 170, 175))
        for q in r['p']: X, Y = T(q); d.ellipse((X - w * K, Y - w * K, X + w * K, Y + w * K), fill=(168, 170, 175))
    for f in C['fills']: d.polygon([T(p) for p in corners(dict(x=f['x'], y=f['y'], h=f['h']), 0, (-.6, .6, -f['w'] / 2 - .2, f['w'] / 2 + .2))], fill=(168, 170, 175))
    for x, y, h, l, w, _, kd in C['quads']: d.polygon([T(p) for p in corners(dict(x=x, y=y, h=h), 0, (-l / 2, l / 2, -w / 2, w / 2))], fill=(240, 240, 236))
    for b in C['buildings']: d.polygon([T(p) for p in b['p']], fill=(196, 176, 160), outline=(130, 110, 100))
    for L in LINES.values(): d.line([T(p) for p in L], fill=(150, 40, 190), width=2)
    for s in SUPPORT:
        for e in s['ends']:
            if e: d.line([T((s['x'], s['y'])), T((e[1], e[2]))], fill=(190, 110, 220), width=2); X, Y = T((e[1], e[2])); d.rectangle((X - 4, Y - 4, X + 4, Y + 4), outline=(150, 40, 190)) if e[0] == 'wall' else None
    for i in ITEMS:
        c = next((v for q, v in COL.items() if q in i['model']), (0, 0, 0)); P = [T(p) for p in corners(i, .06)]; X, Y = T((i['x'], i['y'])); big = max(abs(P[0][0] - P[2][0]), abs(P[0][1] - P[2][1]))
        if '_tree_' in i['model']: d.ellipse((X - 1.9 * K, Y - 1.9 * K, X + 1.9 * K, Y + 1.9 * K), outline=c, width=2)
        d.polygon(P, fill=c) if big > 7 else d.ellipse((X - 4, Y - 4, X + 4, Y + 4), fill=c); f = foot(i['model']); d.line([(X, Y), T((i['x'] + cos(i['h']) * (f[1] + .7), i['y'] + sin(i['h']) * (f[1] + .7)))], fill=c, width=2) if '_tree_' not in i['model'] and i['model'] not in FLAT and 'bollard' not in i['model'] else None
        if names and not any(q in i['model'] for q in ('_tree_', 'bollard', 'manhole', 'drain', 'railing')): d.text((X + 6, Y - 14), i['model'].split('_', 1)[1].replace('_', ' ') + {'stated': '', 'inferred': ' ~', 'guessed': ' ?'}[i['basis']], fill=(0, 0, 0), font_size=17)
    for i, (t, c) in enumerate((('trees', '_tree_'), ('bollards', 'bollard'), ('lamps', 'lamp'), ('trolley poles, wires, spans', 'trolley'), ('pedestrian signals', 'signal'), ('shelters, stops', 'shelter'), ('kiosks', 'kiosk'), ('bins', 'bin'), ('covers', 'cover'), ('railings', 'railing'))): d.rectangle((12, 14 + i * 30, 34, 36 + i * 30), fill=COL[c]); d.text((42, 12 + i * 30), t, fill=(0, 0, 0), font_size=22)
    d.line([T((x1 - 60, y0 + 6)), T((x1 - 10, y0 + 6))], fill=(0, 0, 0), width=5); d.text(T((x1 - 60, y0 + 6 + 24 / K)), '50 m.  ~ inferred   ? guessed   north is up', fill=(0, 0, 0), font_size=20); im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(path); print('drew', path, im.width // 2, im.height // 2)

# ------------------------------------------------------------------ in Blender: the wires, and three views
def state():
    """Blender's Python starts afresh, so work the plan out again: it is the same every time."""
    place(); have = json.load(open(os.path.join(IMP, 'furniture.json'), encoding='utf8'))['items']; assert len(have) == len(ITEMS) and all(abs(a['x'] - b['x']) < .002 and abs(a['y'] - b['y']) < .002 for a, b in zip(ITEMS, have)), 'furniture.json is older than this script: run it with plain Python first'
def wires():
    import bpy, street2 as F
    state(); F.clear(); R, T, V, AX = F.R, F.T, F.V, F.AX; mat = F.mat; cu = mat('Contact_Wire', (.035, .03, .027), .38, .85); st = mat('Span_Wire', (.04, .04, .04), .5, .7); blk = mat('Insulator_Black', (.055, .055, .06), .5); por = mat('Insulator_Porcelain', (.40, .20, .12), .22); br = mat('Fitting_Grey', (.42, .43, .43), .5, .6)
    root = F.P('Trolley_Wires'); parts = {k: F.P(k) for k in ('Contact_Wires', 'Span_Wires', 'Fittings', 'Cables')}; W, S_, H, K_ = parts.values(); cab = mat('Cable_Black', (.028, .028, .030), .62); total = 0
    for name, L in LINES.items():
        sup = sorted((s for s in SUPPORT if s['line'] == name), key=lambda s: s['i']); ks = [s['i'] for s in sup]; n = len(L)
        def z(i):                                # full height at each support, a parabola between them: 25 m sags 9 cm, never more than 11 cm
            for a, b in zip(ks, ks[1:]):
                if a <= i <= b: l = (b - a) * .5; t = (i - a) / (b - a); return HW - 4 * min(.11, .09 * (l / 25) ** 2) * t * (1 - t)
            return HW
        nor = []
        for i in range(n): a, b = L[max(0, i - 1)], L[min(n - 1, i + 1)]; l = hyp(b[0] - a[0], b[1] - a[1]); nor.append((-(b[1] - a[1]) / l, (b[0] - a[0]) / l))
        keep = [0]                               # points only where the wire bends
        for i in range(1, n - 1):
            a = nor[keep[-1]]; t = abs(a[0] * nor[i][1] - a[1] * nor[i][0])
            if t > .025 or i - keep[-1] >= 8 or i in ks: keep.append(i)
        keep.append(n - 1)
        for sd in (1, -1): W.tube([(L[i][0] + nor[i][0] * sd * GAP / 2, L[i][1] + nor[i][1] * sd * GAP / 2, z(i)) for i in keep], .012, cu, 5)
        total += (n - 1) * .5
        for s in sup:
            i = s['i']; nx, ny = nor[i]; c = V((s['x'], s['y'], 0)); N = V((nx, ny, 0)); D = V((ny, -nx, 0)); up = V((0, 0, 1)); zb = HW + .20
            S_.tube([c - N * .46 + up * zb, c + N * .46 + up * zb], .013, blk, 8)                       # insulated bar that holds the pair apart
            for sd in (1, -1):
                p = c + N * sd * GAP / 2; H.tube([p + up * (HW + .012), p + up * (zb - .01)], .006, br, 6); H.lathe([(.012, .035), (.028, .045), (.032, .075), (.024, .10), (.030, .115), (.012, .135)], blk, 10, T(p.x, p.y, HW)); H.tube([p - D * .11 + up * (HW + .014), p + D * .11 + up * (HW + .014)], .011, br, 6); H.tube([p + up * (zb + .01), p + up * SPANZ], .010, st, 5)
            for e, sd in zip(s['ends'], (-1, 1)):
                q = c + N * sd * GAP / 2 + up * SPANZ
                if not e: continue
                if e[0] == 'arm':        # bracket arm: tube with a tie rod, held by two clamps
                    foot_ = V((e[1], e[2], 0)); h = V((foot_.x - c.x, foot_.y - c.y, 0)).normalized(); a, b, za = foot_ - h * e[4], c - h * .5, SPANZ + .035; w = (a - b).length
                    S_.tube([a + up * za, b + up * za], .026, br, 8); g_ = a - h * w * .72; S_.tube([a + up * e[3], g_ + up * (za + .03)], .009, st, 5); o_ = a - h * .35; H.tube([o_ + up * za, o_ - h * .24 + up * za], .042, por, 10)
                    for zz in (za, e[3]): H.lathe([(e[4] + .002, -.045), (e[4] + .012, -.045), (e[4] + .012, .045), (e[4] + .002, .045)], br, 14, T(e[1], e[2], zz))
                    H.tube([g_ + up * (za - .03), g_ + up * (za + .05)], .034, br, 8); continue
                if e[0] == 'old': H.lathe([(e[4] + .002, -.03), (e[4] + .010, -.03), (e[4] + .010, .03), (e[4] + .002, .03)], br, 14, T(e[1], e[2], e[3]))
                a = V((e[1], e[2], e[3])); h = V((a.x - q.x, a.y - q.y, 0)).normalized(); a -= h * (e[4] if e[0] != 'wall' else -.02); l = (a - q).length; m = max(6, int(l / 1.2)); f = lambda t: q + (a - q) * t - up * (.012 * l * 4 * t * (1 - t)); S_.tube([f(j / m) for j in range(m + 1)], .010, st, 5)
                for t in (min(.45, .9 / l), max(.55, 1 - .7 / l)):            # two strain insulators: one near the wires, one near the pole
                    d = (f(t + .01) - f(t)).normalized(); M = d.to_track_quat('Z', 'Y').to_matrix().to_4x4(); M.translation = f(t); H.lathe([(.008, -.085), (.030, -.07), (.038, -.045), (.026, -.02), (.038, .005), (.038, .02), (.026, .045), (.034, .07), (.008, .085)], por, 10, M)
                if e[0] == 'wall': H.lathe([(.10, -.01), (.10, .012), (.05, .02), (.03, .05), (.012, .06)], br, 14, T(a.x, a.y, a.z) @ (-h).to_track_quat('Z', 'Y').to_matrix().to_4x4())
            S_.tube([c - N * GAP / 2 + up * SPANZ, c + N * GAP / 2 + up * SPANZ], .010, st, 5)
    for k, (a, b) in enumerate(CABLES):          # three cables of different thickness, each with its own sag
        a, b = V(a), V(b); l = (b - a).length; h = (b - a).normalized(); a, b = a + h * .10, b - h * .10; sd = V((-h.y, h.x, 0)); m = max(8, int(l / 1.6))
        for r, sag, off, dz in ((.013, .016, .00, 0.), (.008, .021 + .003 * (k % 3), .035, .05), (.010, .013 + .002 * (k % 4), -.03, -.06)): K_.tube([a + (b - a) * (j / m) + sd * off + up * (dz - sag * l * 4 * j / m * (1 - j / m)) for j in range(m + 1)], r, cab, 5)
        for p, q in ((a, -h), (b, h)): H.lathe([(.082, -.09), (.092, -.09), (.092, .09), (.082, .09)], br, 12, T(*(p + q * .10)))
    o = bpy.data.objects.new('Trolley_Wires', None); bpy.context.scene.collection.objects.link(o); [p.make(o) for p in parts.values()]
    f = os.path.join(IMP, 'assets', 'trolley_wires.glb'); bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', export_yup=True, export_apply=True, export_animations=False); F.clear(); bpy.ops.import_scene.gltf(filepath=f); bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        q = [o.matrix_world @ v.co for v in o.data.vertices]; print('CHECK', o.name, 'tris', sum(len(p.vertices) - 2 for p in o.data.polygons), 'origin', tuple(round(v, 3) for v in o.matrix_world.translation), 'min', [round(min(p[k] for p in q), 2) for k in range(3)], 'max', [round(max(p[k] for p in q), 2) for k in range(3)], [m.name for m in o.data.materials])
    print('WIRES %.0f m of double line, %d supports, %.2f MB' % (total, len(SUPPORT), os.path.getsize(f) / 1e6))
VIEWS = {'1': ((17.6, -146.5), (3., -98.), 1.5, 'Magheru northbound, stops and kiosk on the right'), '2': ((-20., 41.5), (-50., 73.), 2.4, 'ring towards Catargiu: kiosks right, island left, wires above'), '3': ((-124., 71.5), (-86., 45.5), 2.2, 'Catargiu towards the square: planes, clock, poles'), '4': ((34., 40.5), (-14., 44.), 2.6, 'Dacia westbound: twin lamps, brackets, cables'), '5': ((-101., 62.5), (-80., 51.), 2.4, 'cross and mast on the middle island'), '6': (pull(-46.5, -37., -2.6), pull(-37.5, -63., 1.2), 1.0, 'west side of Magheru: slim posts, leaves, shelters at no. 41')}
def ground(F, x0, y0, x1, y1, cut):
    """Road plane, and the pavement cut out of a half metre grid along the exact kerb line, with a kerbstone 16 cm wide."""
    import bpy
    def procedural(name, c, r, brick=None):
        m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']; b.inputs['Roughness'].default_value = r; g = N.new('ShaderNodeNewGeometry'); n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = .7; n.inputs['Detail'].default_value = 9; L.new(g.outputs['Position'], n.inputs['Vector']); x = N.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = .75; x.inputs[6].default_value = (*c, 1); q = N.new('ShaderNodeValToRGB'); q.color_ramp.elements[0].position = .3; q.color_ramp.elements[0].color = (.45, .45, .45, 1); q.color_ramp.elements[1].position = .7; L.new(n.outputs[0], q.inputs[0]); L.new(q.outputs[0], x.inputs[7]); L.new(x.outputs[2], b.inputs['Base Color'])
        if brick: t = N.new('ShaderNodeTexBrick'); t.inputs['Scale'].default_value = 1; t.inputs['Brick Width'].default_value, t.inputs['Row Height'].default_value = brick; t.inputs['Mortar Size'].default_value = .004; t.inputs['Color1'].default_value = (*c, 1); t.inputs['Color2'].default_value = (*(v * .86 for v in c), 1); t.inputs['Mortar'].default_value = (.12, .11, .10, 1); L.new(g.outputs['Position'], t.inputs['Vector']); L.new(t.outputs[0], x.inputs[6])
        F.S.MAT[name] = m; F.S.UVS[name] = 1.; return m
    road, pave, stone, grass, wall, paint = procedural('Preview_Asphalt', (.105, .105, .11), .85), procedural('Preview_Paving', (.40, .385, .36), .8, (.40, .40)), procedural('Preview_Kerb', (.42, .41, .40), .75), procedural('Preview_Grass', (.09, .15, .045), .95), procedural('Preview_Wall', (.50, .46, .40), .9), procedural('Preview_Paint', (.72, .72, .70), .7)
    G = F.P('Ground'); G.add([(x0 - 150, y0 - 150, 0), (x1 + 150, y0 - 150, 0), (x1 + 150, y1 + 150, 0), (x0 - 150, y1 + 150, 0)], [(0, 1, 2, 3)], road, solid=False); st = .5; val = {}
    def at(i, j):
        if (i, j) not in val: val[i, j] = rd(x0 + i * st, y0 + j * st)
        return val[i, j]
    def clip(p, lo, sign):                   # keep the part of a polygon [(x, y, d)] where sign * (d - lo) > 0
        out = []
        for a, b in zip(p, p[1:] + p[:1]):
            u, v = sign * (a[2] - lo), sign * (b[2] - lo)
            if u >= 0: out.append(a)
            if (u > 0) != (v > 0) and u != v: t = u / (u - v); out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(3)))
        return out
    def holes(p):
        parts = [p]
        for it in cut:
            c, s = cos(it['h']), sin(it['h']); new = []
            for q in parts:
                if hyp(q[0][0] - it['x'], q[0][1] - it['y']) > 5: new.append(q); continue
                loc = lambda v, k: (c * (v[0] - it['x']) + s * (v[1] - it['y'])) if k == 0 else (-s * (v[0] - it['x']) + c * (v[1] - it['y']))
                rest = q
                for k, lim, sg in ((0, -3.05, -1), (0, 3.05, 1), (1, -1.45, -1), (1, 1.45, 1)):
                    if not rest: break
                    w = [(v[0], v[1], loc(v, k)) for v in rest]; o = clip(w, lim, sg); rest = clip(w, lim, -sg)
                    if len(o) > 2: new.append(o)
            parts = new
        return parts
    for i in range(int((x1 - x0) / st)):
        for j in range(int((y1 - y0) / st)):
            c = [(x0 + a * st, y0 + b * st, at(a, b)) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            if max(q[2] for q in c) <= 0: continue
            out = clip(c, .16, 1)
            for p in holes(out) if len(out) > 2 else (): G.add([(q[0], q[1], KERB) for q in p], [tuple(range(len(p)))], pave, solid=False)
            if min(q[2] for q in c) < .16:
                p = clip(clip(c, 0, 1), .16, -1)
                if len(p) > 2:
                    G.add([(q[0], q[1], KERB + .015) for q in p], [tuple(range(len(p)))], stone, solid=False)
                    for a, b in zip(p, p[1:] + p[:1]):
                        if abs(a[2]) < 1e-6 and abs(b[2]) < 1e-6: G.add([(a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], KERB + .015), (a[0], a[1], KERB + .015)], [(0, 1, 2, 3), (3, 2, 1, 0)], stone, solid=False)
    for g in C['green']: G.face([(p[0], p[1], KERB + .03) for p in g], [(0, 0)] * len(g), grass)
    for x, y, h, l, w, _, k in C['quads']: G.face([(*p, .003) for p in corners(dict(x=x, y=y, h=h), 0, (-l / 2, l / 2, -w / 2, w / 2))], [(0, 0)] * 4, paint)
    for b in C['buildings']:
        p = b['p'][:-1] if b['p'][0] == b['p'][-1] else b['p']
        if hyp(p[0][0] - (x0 + x1) / 2, p[0][1] - (y0 + y1) / 2) > 200: continue
        for a, q in zip(p, p[1:] + p[:1]): G.add([(*a, 0), (*q, 0), (*q, b['h']), (*a, b['h'])], [(0, 1, 2, 3)], wall, solid=False)
    return G.make()
def view(k):
    import bpy, street2 as F
    ITEMS.extend(json.load(open(os.path.join(IMP, 'furniture.json'), encoding='utf8'))['items']); F.clear(); (ex, ey), (tx, ty), tz, what = VIEWS[k]; ux, uy = (tx - ex), (ty - ey); l = hyp(ux, uy); mx, my = ex + ux / l * 42, ey + uy / l * 42; assert rd(ex, ey) < -.8, 'the eye must be on the road'
    here = [i for i in ITEMS if hyp(i['x'] - ex, i['y'] - ey) < 190 and (i['x'] - ex) * ux / l + (i['y'] - ey) * uy / l > -12]; ground(F, mx - 62, my - 62, mx + 62, my + 62, [i for i in ITEMS if i['model'] == 'street_metro_entrance']); sc = bpy.context.scene; lib = {}
    for i in here:
        m = i['model']
        if m not in lib: c = lib[m] = bpy.data.collections.new(m); [(c.objects.link(o), sc.collection.objects.unlink(o)) for o in F.load(m)]
        e = bpy.data.objects.new(m, None); e.instance_type = 'COLLECTION'; e.instance_collection = lib[m]; e.location = (i['x'], i['y'], i['z']); e.rotation_euler.z = i['h']; sc.collection.objects.link(e)
    bpy.ops.import_scene.gltf(filepath=os.path.join(IMP, 'assets', 'trolley_wires.glb'))
    for m in bpy.data.materials:             # daylight: lamps are off, panels faint, signals show red
        if m.use_nodes and 'Principled BSDF' in m.node_tree.nodes and (m.name.startswith('Lamp') or m.name.startswith(('Signal_Amber', 'Signal_Green', 'Signal_Ped_Green'))): m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = .3 if m.name.startswith('Lamp') else .1
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; s = N.new('ShaderNodeTexSky'); s.sky_type = 'NISHITA'; s.sun_elevation = math.radians(42); s.sun_rotation = math.radians({'1': 200, '2': 190, '3': 250}.get(k, 200)); s.sun_intensity = .35; L.new(s.outputs[0], N['Background'].inputs[0]); N['Background'].inputs[1].default_value = .22
    F.S.gpu(sc); sc.cycles.time_limit = 15; sc.render.resolution_x, sc.render.resolution_y = 1600, 900; os.makedirs(REN, exist_ok=True); print('VIEW', k, what, len(here), 'items'); F.S.shoot(sc, os.path.join(REN, 'view_%s.png' % k), (ex, ey, 1.2), (tx, ty, tz), None, 24)

if __name__ == '__main__' and 'bpy' not in sys.modules:
    run(); write()
    try: import PIL
    except ImportError: print('no Pillow here, plan not drawn')
    else: os.makedirs(REN, exist_ok=True); plan(os.path.join(REN, 'plan.png'), -285, -200, 190, 250, 4, False); plan(os.path.join(REN, 'plan_square.png'), -128, -35, 42, 112, 13); plan(os.path.join(REN, 'plan_magheru.png'), -72, -195, 58, -18, 11)
elif __name__ == '__main__':
    sys.path.insert(0, os.path.join(HERE, 'assets')); a = sys.argv[sys.argv.index('--') + 1:]; wires() if a[0] == '--wires' else view(a[1])
