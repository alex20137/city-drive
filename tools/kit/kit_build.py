"""Builds the whole kit: shapes -> places in one mask picture -> shade and rain marks -> kit.glb + kit.json + kit_mask.png.
<python with numpy> kit_build.py <out folder> [family ...]   Blender's own python will do; Blender itself is not started."""
import sys, os, math, json, struct, subprocess, time, zlib
sys.dont_write_bytecode = True
import numpy as np
import kit_parts as K
import closeup_parts; closeup_parts.install(K)
from kit_geo import *
HERE = os.path.dirname(os.path.abspath(__file__)); np.seterr(all='ignore')
PXM, ATLAS, GAP = 130, (8192, 4096), 3
MASKED = (WALL, TRIM, BASE)
def pane_places(g):
    """Place of every corner on its own pane, and the pane's size."""
    box = {}
    for i, m in enumerate(g.M):
        if m in PANES: P = np.array([p for p in g.U[i]]); k = g.Q[i]; lo, hi = box.get(k, (P.min(0), P.max(0))); box[k] = (np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0)))
    return box

def png(path, a):
    a = np.ascontiguousarray(a); h, w, c = a.shape; raw = np.zeros((h, w * c + 1), np.uint8); raw[:, 1:] = a.reshape(h, -1); d = a.astype(np.int16).reshape(h, -1); raw[1:, 0] = 2; raw[1:, 1:] = (d[1:] - d[:-1]).astype(np.uint8)
    k = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b)); open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + k(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, {1: 0, 3: 2, 4: 6}[c], 0, 0, 0)) + k(b'IDAT', zlib.compress(raw.tobytes(), 6)) + k(b'IEND', b''))
def noise(n, m, beta, lo, hi, seed):
    """Seamless noise n rows by m columns with power falling as f^-beta, about 0 +- 1."""
    r = np.random.default_rng(seed); f = np.hypot(np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(m)[None] * m * n / m); a = np.where((f >= lo) & (f <= hi), np.maximum(f, 1e-6) ** (-beta / 2), 0); z = np.fft.irfft2(a * np.exp(2j * np.pi * r.random(a.shape)), (n, m)); return z / z.std()

def charts(g, PXM):
    """Rolls the masked faces out: per chart its corners in pixels; packs them on shelves. Returns (w, h, per face list of pixel places or None)."""
    C = {}
    for i, (m, q) in enumerate(zip(g.M, g.Q)):
        if m in MASKED: C.setdefault(q, []).append(i)
    boxes = []
    for q, fs in C.items():
        P = np.array([p for i in fs for p in g.U[i]]); lo, hi = P.min(0), P.max(0); d = (hi - lo) * PXM; turn = d[1] > d[0]
        w, h = (d[1], d[0]) if turn else (d[0], d[1]); boxes.append([math.ceil(h) + GAP, math.ceil(w) + GAP, fs, lo, turn])
    boxes.sort(key=lambda b: (-b[0], -b[1])); out = [None] * len(g.F)
    if not boxes: return 0, 0, out
    area = sum(b[0] * b[1] for b in boxes); W = max(max(b[1] for b in boxes), int(math.sqrt(area) * 1.12)); x = y = sh = 0; used = 0
    shelves = []                                                    # first fit on open shelves, highest first
    for h, w, fs, lo, turn in boxes:
        for s in shelves:
            if h <= s[1] and s[2] + w <= W: break
        else: s = [sum(t[1] for t in shelves), h, 0]; shelves.append(s)
        X, Y = s[2] + GAP / 2, s[0] + GAP / 2; s[2] += w; used = max(used, s[2])
        for i in fs: out[i] = [((X + (p[1] - lo[1]) * PXM, Y + (p[0] - lo[0]) * PXM) if turn else (X + (p[0] - lo[0]) * PXM, Y + (p[1] - lo[1]) * PXM)) for p in g.U[i]]
    return used, sum(s[1] for s in shelves), out

def normals(g):
    """Corner normals: faces that meet at less than 38 degrees are smooth."""
    V = np.round(np.array(g.V), 4); fn = []
    for f in g.F: a, b, c = (np.array(g.V[i]) for i in (f[0], f[1], f[2])); n = np.cross(b - a, c - a); l = np.linalg.norm(n); fn.append(n / l if l > 1e-12 else np.array([0, 0, 1.]))
    at = {}
    for i, f in enumerate(g.F):
        for v in f: at.setdefault(tuple(V[v]), []).append(i)
    out = []
    for i, f in enumerate(g.F):
        r = []
        for v in f: s = sum(fn[j] for j in set(at[tuple(V[v])]) if g.M[j] == g.M[i] and fn[j] @ fn[i] > .788); r.append(s / np.linalg.norm(s))
        out.append(r)
    return out, fn

def main(out, only):
    t0 = time.time(); os.makedirs(out, exist_ok=True); G = []
    for D in (K.FIRST, K.MORE):
        for fam, n in D.items():
            if only and fam not in only: continue
            for v in range(n): g = K.make(fam, v); g.id = f'{fam}_{"abcdefghij"[v]}'; g.first = D is K.FIRST; G.append(g)
    for g in G: g.N, g.fn = normals(g)
    ppm = PXM
    while True:                                                     # as fine as the picture allows; the plainer pieces three quarters as fine
        for g in G: g.pw, g.ph, g.px = charts(g, ppm if g.first else ppm * .75)
        x = y = sh = 0
        for i in sorted(range(len(G)), key=lambda i: (-G[i].ph, i)):
            g = G[i]
            if x + g.pw > ATLAS[0]: x = 0; y += sh; sh = 0
            g.ox, g.oy = x, y; x += g.pw; sh = max(sh, g.ph)
        if y + sh <= ATLAS[1]: break
        ppm *= .98
    print('mask picture:', round(ppm), 'pixels per metre,', y + sh, 'of', ATLAS[1], 'rows')
    exe = os.path.join(out, 'bake'); src = os.path.join(HERE, 'bake.cpp')
    if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src): subprocess.run(['clang++', '-std=c++20', '-O3', src, '-o', exe], check=True)
    with open(os.path.join(out, 'bake_in.bin'), 'wb') as f:
        f.write(struct.pack('<i', len(G)))
        for g in G:
            T = []; g.pt = []
            for i, q in enumerate(g.F):
                for k in range(1, len(q) - 1):
                    c = (0, k, k + 1); T += [v for j in c for v in g.V[q[j]]] + ([v for j in c for v in g.px[i][j]] if g.px[i] else [-1e9] * 6)
                if g.M[i] == PAINT:
                    m = np.mean([g.V[v] for v in q], axis=0); g.pt += [(*(np.array(g.V[v]) * .92 + m * .08), *g.fn[i]) for v in q]
            f.write(struct.pack('<4i', max(1, g.pw), max(1, g.ph), len(T) // 15, len(g.pt))); f.write(np.array(T, '<f4').tobytes()); f.write(np.array(g.pt, '<f4').tobytes())
    subprocess.run([exe, os.path.join(out, 'bake_in.bin'), os.path.join(out, 'bake_out.bin')], check=True); print('shade', round(time.time() - t0), 's')
    M = np.zeros((ATLAS[1], ATLAS[0], 3), np.uint8); M[..., 0] = 255; raw = np.memmap(os.path.join(out, 'bake_out.bin'), '<f4', 'r'); at = 0
    N1 = noise(1024, 1024, 2.2, 2, 300, 5); fine = noise(64, 4096, .9, 3, 900, 6)[8]; NS = noise(1024, 1024, 1.6, 4, 400, 9)
    for gi, g in enumerate(G):
        w, h = max(1, g.pw), max(1, g.ph); a = np.array(raw[at:at + w * h * 6]).reshape(h, w, 6); at += w * h * 6; ao = np.array(raw[at:at + len(g.pt)]); at += len(g.pt); g.open = ao
        if not g.pw: continue
        u, z, n, up, op, on = (a[..., i] for i in range(6)); on = on > 0; soot = np.zeros((h, w)); ph = (gi * 137) % 1000
        iu = ((u + 8) * 256 + ph * 3).astype(int); iz = (z * 256 + ph).astype(int); wob = N1[iz % 1024, iu % 1024]
        for u0, u1, zt, ln, k in g.drips:
            d = zt - z; inside = np.clip(np.minimum(u - u0 + .05, u1 + .05 - u) / .07, 0, 1); L = ln * (.75 + .5 * np.clip(fine[(iu * 2 + ph) % 4096] * .5 + .5, 0, 1)); s = np.clip(1 - d / L, 0, 1) ** 1.4 * (d > -.012) * inside
            thread = np.clip(.45 + .4 * fine[(iu * 3 + ph * 7) % 4096], 0, 1); edge = np.maximum(np.exp(-((u - u0) / .06) ** 2), np.exp(-((u - u1) / .06) ** 2)); soot = np.maximum(soot, s * k * np.clip(thread + edge * .55 * (u1 - u0 < g.w - .1), 0, 1))
        soot = np.where(np.abs(up) < .4, soot, 0); soot += np.clip(up - .5, 0, .5) * 1.1 * (.75 + .25 * wob)                         # dust lies on what looks up
        soot += np.clip(.75 - op, 0, 1) * .55 * (up < .5)
        if g.id.startswith(('x_ground', 'x_shop', 'x_door', 'x_gate', 'x_fence', 'm_ind', 'x_pub')): soot += np.clip(1 - z / (.55 + .2 * wob), 0, 1) ** 1.5 * .8                 # splash zone
        harm = .42 + .17 * wob + .10 * NS[(iz * 2) % 1024, (iu * 2) % 1024] + np.clip(soot, 0, 1) * .28
        px = np.stack([np.clip(op, 0, 1) ** .9, np.clip(soot, 0, 1), np.clip(harm, 0, 1)], -1); px[~on] = (1, 0, .4)
        M[g.oy:g.oy + h, g.ox:g.ox + w] = (px * 255 + .5).astype(np.uint8)
    png(os.path.join(out, 'kit_mask.png'), M)                       # row 0 at the top; texture places below are written the glTF way (v down)
    write(out, G); print('all', round(time.time() - t0), 's')

def write(out, G):
    """One GLB with one mesh per piece, and the list that the game and the assembler read."""
    blob = bytearray(); views, acc, meshes, nodes = [], [], [], []; mats = MATS + ['KitSign', 'KitSmall']; info = {}
    def put(a, comp, kind, target=None, minmax=False, norm=False):
        while len(blob) % 4: blob.append(0)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=a.nbytes, **({'target': target} if target else {}))); blob.extend(a.tobytes()); q = dict(bufferView=len(views) - 1, componentType=comp, count=len(a), type=kind)
        if minmax: q['min'], q['max'] = a.min(0).tolist(), a.max(0).tolist()
        if norm: q['normalized'] = True
        acc.append(q); return len(acc) - 1
    for g in G:
        prims = []; k = 0; shade = {}; panes = pane_places(g)
        for i, q in enumerate(g.F):
            if g.M[i] == PAINT: shade[i] = g.open[k:k + len(q)]; k += len(q)
        rm = g.room or (-g.w / 2, g.w / 2, 0, g.h)
        for mi, m in enumerate(mats):
            fs = [i for i, q in enumerate(g.M) if q == m]
            if not fs: continue
            key, P, N, T0, T1, C, I = {}, [], [], [], [], [], []
            for i in fs:
                idx = []; n = g.fn[i]; ax = int(np.argmax(np.abs(n)))
                for j, v in enumerate(g.F[i]):
                    p = g.V[v]; u, z, d = p; nn = g.N[i][j]
                    t0 = ((u, -z), (d, u), (d, -z))[(1 if ax == 1 else 0) if ax != 0 else 2] if m not in (GLASS, SHOP, PASS, 'KitSign') else ((u - rm[0]) / (rm[1] - rm[0]), 1 - (z - rm[2]) / (rm[3] - rm[2]))
                    if m == GABLE: t0 = (u / g.w + .5, 1 - z / g.h)
                    if m == 'KitSign': t0 = (u / g.w + .5, 1 - z / g.h)
                    t1 = ((g.px[i][j][0] + g.ox) / ATLAS[0], (g.px[i][j][1] + g.oy) / ATLAS[1]) if g.px[i] else (.99995, .99995)
                    c = g.C[i]; s = float(np.clip(shade[i][j], .12, 1)) ** .8 if i in shade else 1.; c = (c[0] * s, c[1] * s, c[2] * s, c[3]); c = closeup_parts.corner(g, m, i, j, c)
                    if m in PANES: lo, hi = panes[g.Q[i]]; e = np.maximum(hi - lo, 1e-6); f = (np.array(g.U[i][j]) - lo) / e; c = (float(f[0]), float(f[1]), 0. if g.C[i] == OPEN else min(1., float(e[0]) / 4), min(1., float(e[1]) / 4))
                    if m == 'KitSmall': t0 = g.U[i][j]
                    r = (round(p[0], 5), round(p[1], 5), round(p[2], 5), *np.round(nn, 3), round(t1[0], 6), round(t1[1], 6), *np.round(c, 3))
                    if r not in key: key[r] = len(P); P.append((u, z, d)); N.append((nn[0], nn[1], nn[2])); T0.append(t0); T1.append(t1); C.append([min(1, x) for x in c])        # glTF: x right, y up, z towards the viewer: exactly (u, z, n)
                    idx.append(key[r])
                for a in range(1, len(idx) - 1): I += [idx[0], idx[a], idx[a + 1]]
            prims.append(dict(material=mi, indices=put(np.array(I, '<u2' if len(P) < 65536 else '<u4'), 5123, 'SCALAR', 34963), attributes=dict(POSITION=put(np.array(P, '<f4'), 5126, 'VEC3', 34962, True), NORMAL=put(np.array(N, '<f4'), 5126, 'VEC3', 34962), TEXCOORD_0=put(np.array(T0, '<f4'), 5126, 'VEC2', 34962), TEXCOORD_1=put(np.array(T1, '<f4'), 5126, 'VEC2', 34962), COLOR_0=put((np.array(C) * 65535 + .5).astype('<u2'), 5123, 'VEC4', 34962, norm=True))))
        meshes.append(dict(name=g.id, primitives=prims)); nodes.append(dict(name=g.id, mesh=len(meshes) - 1)); V = np.array(g.V); lo, hi = V.min(0), V.max(0)
        info[g.id] = dict(w=g.w, h=g.h, triangles=g.triangles(), first=g.first, box=[[round(float(x), 3) for x in lo], [round(float(x), 3) for x in hi]], ray=dict(half_width=round(g.w / 2, 3), height=g.h, front=round(-.3 - (1.25 if 'loggia' in g.id else 0), 2), thick=.25), materials=[mats[p['material']] for p in prims])
    while len(blob) % 4: blob.append(0)
    col = dict(KitWall=(.6, .55, .47), KitTrim=(.65, .62, .55), KitBase=(.4, .38, .35), KitPaint=(1, 1, 1), KitGlass=(.05, .06, .07), KitShop=(.2, .18, .15), KitSmall=(.5, .5, .5), KitSign=(.4, .1, .1), KitPass=(.2, .2, .2), KitGable=(.6, .55, .47))
    J = dict(asset=dict(version='2.0', generator='City Drive kit_build.py'), scene=0, scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes, accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(blob))], materials=[dict(name=m, pbrMetallicRoughness=dict(baseColorFactor=[*col[m], 1], metallicFactor=0, roughnessFactor=.12 if m in PANES else .85)) for m in mats])
    j = json.dumps(J, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4); open(os.path.join(out, 'kit.glb'), 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(blob)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(blob), b'BIN\0') + bytes(blob))
    json.dump(dict(note='x = along the wall, y (glTF) = up, z = out of the wall; box in the same order. ray: the simple box for light rays, metres behind the wall face. vertex colour alpha: 1 own colour, .75 window frames, .5 shutters, .25 fabric or sign', pieces=info), open(os.path.join(out, 'kit.json'), 'w'), indent=0)
    print(len(G), 'pieces', sum(g.triangles() for g in G), 'triangles', round(len(blob) / 1e6, 2), 'MB')
if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
    for f in ('bake_in.bin', 'bake_out.bin'): os.remove(os.path.join(sys.argv[1], f))         # 700 MB nobody needs again
