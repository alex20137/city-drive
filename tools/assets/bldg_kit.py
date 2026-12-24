"""Building kit for the Piata Romana scene. Everything here is generated; no outside pixels or meshes.

    import sys; sys.path.insert(0, '<unreal>/tools/assets'); import bldg_kit as K        (inside Blender 4.3 -b -P)
    Blender -b -P bldg_kit.py -- textures | sample | parts | check file.glb | preview '<json>'

Short guide with examples: data/buildings_kit.md
Every builder works in the local frame of a facade: u = metres along the wall (left to right seen from the street),
z = up, n = out of the wall. Facade 0 has n = 0 on the footprint line.
"""
import bpy, os, sys, math, json, time, subprocess
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt, tessellate_polygon

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
CITY_JSON = os.path.join(ROOT, 'import', 'piata_romana_clean.json'); TEX = os.path.join(ROOT, 'import', 'textures'); REFS = os.path.join(ROOT, 'refs')
SCRATCH = os.environ.get('BLDG_SCRATCH', '/tmp/city-drive/bldg_kit')
LOCK = os.environ.get('RENDER_LOCK', '/tmp/city-drive/render_lock.sh')
TAU = math.tau; EPS = 1e-9; np.seterr(all='ignore')          # this numpy build raises false matmul warnings
def A(x): return np.asarray(x, dtype=np.float64)
def lin(c): c = A(c); return np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92)
def srgb(c): c = np.clip(A(c), 0, 1); return np.where(c > .0031308, 1.055 * c ** (1 / 2.4) - .055, c * 12.92)

# =================================================================== 1. city data and facade frames
class Frame:
    """Maps local (u, z, n) to building coordinates (x, y, z). R: signed radius for a curved facade, positive = bulging out."""
    def __init__(s, o, d, L, name='F', m0=0., m1=0., R=None):
        s.o = A(o)[:2]; s.d = A(d)[:2] / np.hypot(*A(d)[:2]); s.nrm = np.array([s.d[1], -s.d[0]]); s.L = float(L); s.name = name; s.m0, s.m1, s.R = m0, m1, R
        s.drips = []; s.marks = []          # weathering sources, filled by the builders and by drip()/mark()
    def world(s, P):
        P = A(P); u, z, n = P[..., 0], P[..., 1], P[..., 2]
        if s.R is None: xy = s.o + u[..., None] * s.d + n[..., None] * s.nrm
        else: a = u / s.R; c, k = np.cos(a), np.sin(a); r = np.stack([s.nrm[0] * c - s.nrm[1] * k, s.nrm[0] * k + s.nrm[1] * c], -1); xy = s.o - s.nrm * s.R + (s.R + n)[..., None] * r
        return np.concatenate([xy, z[..., None]], -1)
    @property
    def d_end(s):
        if s.R is None: return s.d
        c, k = math.cos(s.L / s.R), math.sin(s.L / s.R); return np.array([s.d[0] * c - s.d[1] * k, s.d[0] * k + s.d[1] * c])
    def drip(s, u0, u1, z, length=1.2, k=.6): s.drips.append((u0, u1, z, length, k)); return s
    def mark(s, kind, u, z, w, h, color=None, k=1., on='Wall'):
        """Weathering at (u = centre, z = bottom), w x h metres. kind: 'flake' (lost render), 'brick' (down to brick), 'patch' (repair), 'stain', 'scribble' (abstract graffiti), 'clean'.
        on = the finish it goes on, or None for every finish of this facade."""
        s.marks.append((kind, u, z, w, h, color, k, on)); return s
WORLD = lambda: Frame((0, 0), (1, 0), 0, 'world')       # u = x, n = -y: for roofs, domes and anything free-standing

def area2(p): p = A(p); q = np.roll(p, -1, 0); return float((p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum() / 2)
def inside(pts, poly):
    pts, poly = A(pts), A(poly); x, y = pts[:, 0], pts[:, 1]; r = np.zeros(len(pts), bool); a, b = poly, np.roll(poly, -1, 0)
    for (ax, ay), (bx, by) in zip(a, b):
        if ay == by: continue
        r ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    return r

def _bend(d0, d1): return math.tan(max(-2.6, min(2.6, (math.atan2(d1[1], d1[0]) - math.atan2(d0[1], d0[0]) + math.pi) % TAU - math.pi)) / 2)
class Building:
    """Footprint in local metres: origin at the bbox centre, counter-clockwise. F[i] is the facade frame of edge i."""
    def __init__(s, ids, outline, h, city=None):
        p = A(outline); s.ids = ids; s.h = h; s.origin = (p.min(0) + p.max(0)) / 2; p = p if area2(p) > 0 else p[::-1]; s.world_p = p; s.p = p - s.origin; s.city = city; n = len(p)
        e = np.roll(s.p, -1, 0) - s.p; L = np.hypot(e[:, 0], e[:, 1]); h_ = np.arctan2(e[:, 1], e[:, 0]); t = (np.roll(h_, -1) - h_ + math.pi) % TAU - math.pi   # turn at the end of edge i
        s.turn = t; m = np.tan(np.clip(t, -2.6, 2.6) / 2); s.F = [Frame(s.p[i], e[i], L[i], 'E%d' % i, m[i - 1], m[i]) for i in range(n)]
    def line(s, i0, i1, name=None):
        """One straight frame from the start of edge i0 to the end of edge i1, for walls mapped in several nearly straight pieces."""
        n = len(s.p); a, b = s.p[i0], s.p[(i1 + 1) % n]; f = Frame(a, b - a, np.hypot(*(b - a)), name or 'L%d_%d' % (i0, i1)); f.m0, f.m1 = _bend(s.F[i0 - 1].d, f.d), _bend(f.d, s.F[(i1 + 1) % n].d); return f
    def arc(s, i0, i1, name=None):
        """One curved frame through edges i0..i1 (inclusive, wraps). Best-fit circle; the ends stay on the footprint."""
        n = len(s.p); idx = [i0]
        while idx[-1] != i1: idx.append((idx[-1] + 1) % n)
        P = s.p[idx + [(i1 + 1) % n]]; M = np.c_[2 * P, np.ones(len(P))]; c = np.linalg.lstsq(M, (P ** 2).sum(1), rcond=None)[0][:2]; a, b = P[0], P[-1]
        mid = (a + b) / 2; ch = b - a; q = np.array([ch[1], -ch[0]]) / np.hypot(*ch); c = mid + q * np.dot(c - mid, q); r = np.hypot(*(a - c)); sg = 1. if np.dot(mid + q * 1e-3 - c, q) > 0 else -1.
        ra = (a - c) / r; ang = math.atan2(*(lambda u, v: (u[0] * v[1] - u[1] * v[0], u @ v))(ra, (b - c) / r)); ang = ang % TAU if sg > 0 else -((-ang) % TAU); nr = ra * sg
        turn = _bend
        d0 = np.array([-nr[1], nr[0]]); ca, sa = math.cos(ang), math.sin(ang); d1 = np.array([d0[0] * ca - d0[1] * sa, d0[0] * sa + d0[1] * ca]); f = Frame(a, d0, r * abs(ang), name or 'A%d_%d' % (i0, i1), turn(s.F[i0 - 1].d, d0), turn(d1, s.F[(i1 + 1) % n].d), sg * r)
        err = max(abs(np.hypot(*(q_ - c)) - r) for q_ in P); f.fit_error = err; return f
    def describe(s):
        print('building', s.ids, 'origin', s.origin.round(2), 'h', s.h, 'size', np.ptp(s.p, 0).round(2))
        for i, f in enumerate(s.F):
            w = s.origin + f.o + f.d * f.L / 2 + f.nrm * .6; who = ''
            if s.city:
                for b in s.city.near(w, 60):
                    if b['id'] not in s.ids and inside([w], b['p'])[0]: who = 'party wall with %s' % b['id']
            print('  edge %2d  L %6.2f  faces %3d deg (0 = north, clockwise)  turn %4d  %s' % (i, f.L, round(math.degrees(math.atan2(f.nrm[0], f.nrm[1])) % 360), round(math.degrees(s.turn[i])), who))
        return s
class City:
    def __init__(s, path=CITY_JSON): s.d = json.load(open(path)); s.b = {b['id']: b for b in s.d['buildings']}
    def near(s, w, r): return [b for b in s.d['buildings'] if np.hypot(*(A(b['p']).mean(0) - A(w)[:2])) < r]
    def building(s, *ids, outline=None, h=None):
        """One id, or several ids with an outline (project metres) that replaces the mapped one."""
        if outline is None:
            if len(ids) > 1: raise ValueError('several ids: pass outline= with the joined footprint, or build them one by one')
            outline = s.b[ids[0]]['p']
        return Building(list(ids), outline, h or max(s.b[i]['h'] for i in ids if i in s.b), s)

# =================================================================== 2. photos: load, enlarge, rectify, measure
def _exif_turn(path):
    try:
        d = open(path, 'rb').read(200000); i = d.find(b'Exif\0\0')
        if i < 0: return 1
        t = d[i + 6:]; e = 'little' if t[:2] == b'II' else 'big'; g = lambda a, n: int.from_bytes(t[a:a + n], e); o = g(4, 4)
        for k in range(g(o, 2)):
            q = o + 2 + 12 * k
            if g(q, 2) == 0x112: return g(q + 8, 2)
    except Exception: pass
    return 1
_FONT = dict(zip('0123456789-.', ('111101101101111', '010110010010111', '111001111100111', '111001111001111', '101101111001001', '111100111001111', '111100111101111', '111001010010010', '111101111101111', '111101111001111', '000000111000000', '000000000000010')))
def _text(img, x, y, t, col, k=3):
    for ch in t:
        g = np.array(list(_FONT[ch]), int).reshape(5, 3).repeat(k, 0).repeat(k, 1); H, W = img.shape[:2]
        if 0 <= y and y + 5 * k <= H and 0 <= x and x + 3 * k <= W: r = img[y:y + 5 * k, x:x + 3 * k]; r[:] = np.where(g[..., None] > 0, A(col), r * .35)
        x += 4 * k
def save_png(path, rgb):
    """rgb: H x W x 3 in 0..1, first row on top"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); h, w = rgb.shape[:2]; im = bpy.data.images.new('tmp', w, h); px = np.ones((h, w, 4), np.float32); px[..., :3] = np.clip(rgb, 0, 1)[::-1]
    im.pixels.foreach_set(px.ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im); return path
def homography(src, dst):
    M = []
    for (x, y), (u, v) in zip(src, dst): M += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    return np.linalg.svd(A(M))[2][-1].reshape(3, 3)
def _app(H, p): p = A(p); q = np.c_[p.reshape(-1, 2), np.ones(p.size // 2)] @ H.T; return (q[:, :2] / q[:, 2:]).reshape(p.shape)
class Photo:
    """Pixels count from the top left of the full-size upright photo. quad = facade corners TL, TR, BR, BL in pixels."""
    def __init__(s, path):
        s.path = path if os.path.isabs(path) else os.path.join(REFS, path); im = bpy.data.images.load(s.path); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
        a = a.reshape(h, w, 4)[::-1, :, :3]; t = _exif_turn(s.path); a = {3: lambda: a[::-1, ::-1], 6: lambda: np.rot90(a, -1), 8: lambda: np.rot90(a, 1)}.get(t, lambda: a)(); s.a = a; s.h, s.w = a.shape[:2]
    def crop(s, out, x0, y0, x1, y1, zoom=1., grid=0):
        """Enlarged cut-out; grid = pixel spacing of labelled lines in original pixels, to read positions off."""
        xs = np.arange(x0, x1, 1 / zoom); ys = np.arange(y0, y1, 1 / zoom); X, Y = np.meshgrid(xs, ys); im = s._at(X, Y, 1 / zoom)
        if grid:
            for g in range(math.ceil(x0 / grid) * grid, int(x1), grid): i = int((g - x0) * zoom); im[:, i] = (1, .2, .2); _text(im, i + 3, 3, str(g), (1, 1, .3))
            for g in range(math.ceil(y0 / grid) * grid, int(y1), grid): i = int((g - y0) * zoom); im[i] = (1, .2, .2); _text(im, 3, i + 3, str(g), (1, 1, .3))
        return save_png(out, im)
    def _at(s, X, Y, step=1.):
        a = s.a; k = 1
        while step >= 2 * k: k *= 2
        if k > 1: h, w = s.h // k * k, s.w // k * k; a = a[:h, :w].reshape(h // k, k, w // k, k, 3).mean((1, 3)); X = X / k; Y = Y / k
        H, W = a.shape[:2]; ok = (X >= 0) & (Y >= 0) & (X < W - 1) & (Y < H - 1); x = np.clip(X, 0, W - 1.001); y = np.clip(Y, 0, H - 1.001); i, j = x.astype(int), y.astype(int); f, g = (x - i)[..., None], (y - j)[..., None]
        o = (a[j, i] * (1 - f) + a[j, i + 1] * f) * (1 - g) + (a[j + 1, i] * (1 - f) + a[j + 1, i + 1] * f) * g; return np.where(ok[..., None], o, .5)
    def aspect(s, quad):
        """Width / height of the real rectangle behind quad (pinhole camera, uncropped photo). Unreliable for nearly frontal or cropped photos: returns (aspect, note)."""
        c = A([s.w / 2, s.h / 2]); m = [np.r_[A(q) - c, 1] for q in (quad[3], quad[2], quad[0], quad[1])]; m1, m2, m3, m4 = m      # BL BR TL TR
        k2 = np.dot(np.cross(m1, m4), m3) / np.dot(np.cross(m2, m4), m3); k3 = np.dot(np.cross(m1, m4), m2) / np.dot(np.cross(m3, m4), m2); n2, n3 = k2 * m2 - m1, k3 * m3 - m1; d = n2[2] * n3[2]
        if abs(d) < 1e-10: return math.sqrt((n2[:2] @ n2[:2]) / (n3[:2] @ n3[:2])), 'frontal: plain pixel ratio'
        f2 = -(n2[0] * n3[0] + n2[1] * n3[1]) / d
        if not 0 < f2 < (6 * max(s.w, s.h)) ** 2: return math.sqrt((n2[:2] @ n2[:2]) / (n3[:2] @ n3[:2])), 'no usable focal length: plain pixel ratio, check with a known size'
        q = lambda n: (n[0] ** 2 + n[1] ** 2) / f2 + n[2] ** 2; return math.sqrt(q(n2) / q(n3)), 'focal length %.0f px (%.0f mm equivalent)' % (math.sqrt(f2), math.sqrt(f2) / max(s.w, s.h) * 36)
    def facade(s, quad, w, h=None, u0=0., z0=0.):
        """Rectifier for a facade quad that is w metres wide. h: height of the quad in metres, or None to work it out from the perspective."""
        note = 'given'
        if h is None: asp, note = s.aspect(quad); h = w / asp
        r = Rect(s, quad, w, h, u0, z0); r.note = note; return r
class Rect:
    def __init__(s, ph, quad, w, h, u0, z0): s.ph, s.w, s.h, s.u0, s.z0 = ph, w, h, u0, z0; m = [(u0, z0 + h), (u0 + w, z0 + h), (u0 + w, z0), (u0, z0)]; s.H = homography(quad, m); s.G = np.linalg.inv(s.H)
    def to_m(s, px): return _app(s.H, px)                 # photo pixels -> (u, z) metres on the facade plane
    def to_px(s, uz): return _app(s.G, uz)
    def save(s, out, ppm=100, pad=.5, grid=1., box=None):
        """Flat view in metres, with labelled lines every `grid` metres (every fifth one stronger). box = (u0, z0, u1, z1) for a detail."""
        a = box or (s.u0 - pad, s.z0 - pad, s.u0 + s.w + pad, s.z0 + s.h + pad); W, H = int((a[2] - a[0]) * ppm), int((a[3] - a[1]) * ppm); U, Z = np.meshgrid(a[0] + (np.arange(W) + .5) / ppm, a[3] - (np.arange(H) + .5) / ppm); P = s.to_px(np.stack([U, Z], -1)); dx = np.hypot(*(P[H // 2, W // 2] - P[H // 2, W // 2 - 1])); im = s.ph._at(P[..., 0], P[..., 1], dx)
        if grid:
            f = '%d' if grid >= 1 else '%.1f' if grid >= .1 else '%.2f'
            for k in range(math.ceil(a[0] / grid), math.floor(a[2] / grid) + 1): i = min(int((k * grid - a[0]) * ppm), W - 1); im[:, i] = im[:, i] * .4 + A((1, .1, .1)) * (.6 if k % 5 == 0 else .35); _text(im, i + 3, 3, f % (k * grid), (1, 1, .3), 2)
            for k in range(math.ceil(a[1] / grid), math.floor(a[3] / grid) + 1): i = min(int((a[3] - k * grid) * ppm), H - 1); im[i] = im[i] * .4 + A((1, .1, .1)) * (.6 if k % 5 == 0 else .35); _text(im, 3, i + 3, f % (k * grid), (1, 1, .3), 2)
        return save_png(out, im)

# =================================================================== 3. textures (seamless, made from noise)
def fnoise(n, beta=2., lo=1, hi=None, seed=0, ax=1., ay=1.):
    """Periodic noise with a power-law spectrum, mean 0, deviation 1. ax/ay stretch it along x/y."""
    r = np.random.default_rng(seed); fx = np.fft.rfftfreq(n, 1 / n)[None] * ax; fy = np.fft.fftfreq(n, 1 / n)[:, None] * ay; f = np.hypot(fx, fy); amp = np.where((f >= lo) & (f <= (hi or n)), np.maximum(f, 1e-6) ** (-beta / 2 - .5), 0); amp[0, 0] = 0
    a = np.fft.irfft2(amp * np.exp(1j * TAU * r.random(amp.shape)), (n, n)).astype(np.float32); return a / a.std()
def smooth(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def normal_map(h, tile):
    px = tile / h.shape[0]; dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px); dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px); l = np.sqrt(dx * dx + dy * dy + 1); return np.stack([-dx / l * .5 + .5, -dy / l * .5 + .5, 1 / l * .5 + .5], -1)
def cracks(n, seed, w=.02, amount=.3): a = fnoise(n, 2.2, 2, 200, seed); m = fnoise(n, 3, 1, 6, seed + 1); return np.exp(-(np.abs(a) / w) ** 2) * smooth(m, 1.2 - 2 * amount, 1.8 - 2 * amount)
def _bricks(n, seed, nx=8, ny=28, joint=.010, tile=2.08):
    y, x = (np.mgrid[0:n, 0:n].astype(np.float32) + .5) / n; w = fnoise(n, 2, 4, 120, seed) * .0009; Y = (y + w) * ny; row = np.floor(Y).astype(int) % ny; X = (x + np.roll(w, 77, 0)) * nx + .5 * (row % 2); col = np.floor(X).astype(int) % nx
    dx = np.minimum(X % 1, 1 - X % 1) * tile / nx; dy = np.minimum(Y % 1, 1 - Y % 1) * tile / ny; d = np.minimum(dx, dy) - joint / 2 + fnoise(n, 1.6, 20, 400, seed + 1) * .0009; r = np.random.default_rng(seed + 2).random((ny, nx, 3)).astype(np.float32); t = r[row, col]
    m = smooth(d, 0, .004); g = fnoise(n, 1.0, 40, None, seed + 3); b = fnoise(n, 2.5, 2, 60, seed + 4)
    c = np.stack([.60 + .13 * (t[..., 0] - .5), .34 + .10 * (t[..., 0] - .5) + .04 * (t[..., 1] - .5), .26 + .07 * (t[..., 0] - .5)], -1) * (1 + .05 * g + .05 * b)[..., None] * np.where(t[..., 2] > .9, .62, 1)[..., None]; mo = np.array([.66, .63, .57]) * (1 + .05 * g + .06 * b)[..., None]
    h = m * .008 + (t[..., 1] - .5) * .003 * m + g * .0005; return mo * (1 - m[..., None]) + c * m[..., None], h, .88 + .05 * g * .3
TILE = dict(render_smooth=3., render_coarse=2., render_flaking=4., limestone=2.4, plinth=1.5, concrete=3., metal_grey=2., metal_rust=2., wood_paint=1., brick=2.08, scales=1.2)
def _tex(name, n):
    g3 = lambda a: np.repeat(np.asarray(a, np.float32)[..., None], 3, -1); fine = lambda s, b=.6: fnoise(n, b, n // 16, n // 3, s); T = TILE[name]; metal = 0.; o = lambda b, lo, hi, s, **k: fnoise(n, b, lo, hi, s, **k)
    if name in ('render_smooth', 'render_coarse'):
        co = name[7] == 'c'; b, m, f = o(2.6, 1, 24, 1 + co), o(1.8, 8, 200, 3 + co), fine(5 + co); k = cracks(n, 7 + co, .010, .12 if co else .22); gr = np.maximum(o(.2, 90, 420, 9), -1.2) if co else f
        h = (gr * .0011 + m * .0006 if co else m * .00022 + f * .00007 + o(2, 3, 60, 19, ax=2.5) * .00025) - k * .0008; spec = smooth(fine(11, .2), 2.4, 3.2); g = .86 + .016 * b + .012 * m + (.030 if co else .010) * f - .28 * k - .16 * spec; c = g3(g) * np.array([1, .99, .965]) + b[..., None] * np.array([.004, 0, -.006]); r = .88 + .03 * f + .03 * b
    if name == 'render_flaking':
        base, hb, _ = _bricks(n, 60, 16, 56, tile=4.); a = o(3.1, 2, 300, 21) + .035 * o(1.6, 40, 500, 22); q1, q2 = np.quantile(a[::4, ::4], [.80, .955]); u = smooth(a, q1, q1 + .02); br = smooth(a + .06 * o(1.8, 20, 200, 23), q2, q2 + .05); f = fine(24); b = o(2.6, 1, 20, 25); k = cracks(n, 26, .014, .5) * (1 - u); rim = np.exp(-((a - q1) / .05) ** 2) * (1 - u)
        s = g3(.85 + .02 * b + .012 * f - .32 * k + .05 * rim) * np.array([1, .985, .95]); un = g3(.66 + .05 * f + .03 * b) * np.array([1, .975, .93]); c = s * (1 - u[..., None]) + un * u[..., None]; c = c * (1 - br[..., None]) + base * br[..., None] * .95; h = -.006 * u - .007 * br + br * hb + f * .0001 * (1 - u) + np.maximum(o(.2, 180, 800, 27), -1) * .0008 * u * (1 - br) - k * .001; r = .86 + .06 * u + .02 * f
    if name == 'limestone':
        f, b = fine(31), o(2.4, 1, 30, 32); bed = o(2, 4, 200, 33, ax=2.5); p = o(1.0, 60, 380, 34); pore = smooth(p, 2.0, 2.7); g = .85 + .016 * b + .009 * bed + .014 * f - .16 * pore; c = g3(g) * np.array([1, .985, .945]) + bed[..., None] * np.array([.006, .002, -.005]); h = -pore * .0012 + f * .00008 + bed * .00012; r = .80 + .04 * f + .03 * bed
    if name == 'plinth':      # washed stone chips in cement
        a = o(-.2, 90, 240, 41); t = o(-.2, 90, 240, 42); chip = smooth(a, .15, .35); f, b = fine(43), o(2.4, 1, 20, 44); g = .60 + .03 * b + .02 * f; c = g3(g) * np.array([1, .985, .95]) * (1 - chip[..., None]) + chip[..., None] * (g3(.76 + .11 * np.tanh(t)) * np.array([1, .97, .93]) + np.tanh(t)[..., None] * np.array([.02, 0, -.02])); h = chip * .0011 + f * .0001; r = .82 - .14 * chip + .03 * f
    if name == 'concrete':
        f, b = fine(51), o(2.6, 1, 30, 52); p = smooth(o(.4, 50, 260, 53), 2.7, 3.1); s = o(2., 2, 90, 54, ax=.12); g = .70 + .035 * b + .012 * f + .018 * s - .22 * p; c = g3(g) * np.array([1, .99, .965]); h = -p * .002 + b * .0004 + f * .00008; r = .84 + .03 * f + .04 * b
    if name == 'metal_grey':  # weathered galvanised sheet
        f, b = fine(61, 1), o(2.4, 1, 40, 62); s = o(2., 3, 200, 63, ax=.10); sp = o(.8, 25, 60, 64); k = smooth(o(2.4, 3, 200, 65), 1.5, 2.3); g = .60 + .035 * b + .022 * s + .012 * sp + .008 * f; c = g3(g) * np.array([.97, .995, 1.02]) * (1 - .5 * k[..., None]) + k[..., None] * .5 * np.array([.46, .31, .21]); h = b * .0009 + f * .00002; r = .48 + .05 * b + .04 * s + .25 * k; metal = .55 * (1 - k)
    if name == 'metal_rust':  # old brown roof paint, worn to grey, with rust bleeding down
        f, b = fine(71, 1), o(2.3, 1, 60, 72); s = o(2.2, 2, 200, 73, ax=.08); a = o(2.2, 2, 260, 74) + .7 * s; w = smooth(a, 1.25, 1.55); k = smooth(o(2., 2, 300, 75) + .5 * s, 1.0, 2.0); c = np.array([.40, .285, .235]) * (1 + .07 * b + .05 * s + .03 * f)[..., None]; c = c * (1 - k[..., None] * .7) + k[..., None] * .7 * np.array([.52, .31, .19]) * (1 + .10 * f + .08 * b)[..., None]
        c = c * (1 - w[..., None]) + w[..., None] * np.array([.53, .54, .53]) * (1 + .05 * b + .04 * f)[..., None]; h = b * .0009 - w * .0002 + f * .00004; r = .68 + .06 * b + .10 * k - .10 * w; metal = .25 * w
    if name == 'wood_paint':  # painted timber, grain upright, paint crackled and lost in places
        g_ = o(1.7, 6, 700, 81, ax=.03); f = fine(82); cr = smooth(o(1.4, 20, 600, 83, ax=.10), 1.5, 2.1); a = o(2., 3, 400, 84, ax=.35); w = smooth(a, 2.0, 2.15); g = .86 + .02 * g_ + .01 * f - .22 * cr; c = g3(g) * np.array([1, .99, .97]); c = c * (1 - w[..., None]) + w[..., None] * np.array([.56, .47, .38]) * (1 + .10 * g_)[..., None]; h = g_ * .00012 - cr * .0004 - w * .0004; r = .55 + .05 * f + .25 * w + .1 * cr
    if name == 'brick': c, h, r = _bricks(n, 90)
    if name == 'scales':      # round-ended roof scales, 8 across, blue-grey slate look
        y, x = (np.mgrid[0:n, 0:n].astype(np.float32) + .5) / n; nx, ny = 8, 12; rnd = np.random.default_rng(91).random((ny, nx, 3)).astype(np.float32); f, b = fine(92), o(2.2, 2, 80, 93); c = h = None
        for back in (1, 0):   # the upper row lies on top of the row below it
            Y = y * ny; k = np.floor(Y).astype(int) - back; fy = Y - k; X = x * nx + .5 * (k % 2); col = np.floor(X).astype(int); fx = np.abs(X - col - .5); t = rnd[k % ny, col % nx]; tip = (.5 - np.sqrt(np.maximum(.25 - np.minimum(fx, .488) ** 2, 0))) * 1.25; d = np.minimum(fy - tip, (.5 - fx) * 1.5); on = fy > tip
            sh = 1 - .55 * np.exp(-np.maximum(d, 0) / .03) if back == 0 else np.ones_like(d); g_ = smooth(.5 - fx, 0, .02); cc = np.array([.47, .50, .53], np.float32) * ((1 + .20 * (t[..., 0] - .5) + .05 * b + .02 * f) * sh * (.5 + .5 * g_))[..., None] + (t[..., 1:2] - .5) * np.array([.03, 0, -.03], np.float32); hh = .006 - .0045 * (fy - back * 0) + (t[..., 2] - .5) * .001 - .003 * (1 - g_)
            if c is None: c, h = cc * .82, hh - .004
            else: c = np.where(on[..., None], cc, c); h = np.where(on, hh, h)
        r = .62 + .05 * f
    return np.clip(c, 0, 1), h, np.clip(r, .05, 1), metal
def _save(name, a, fmt='JPEG', q=92, data=False):
    h, w = a.shape[:2]; im = bpy.data.images.new(name, w, h); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; px = np.ones((h, w, 4), np.float32); px[..., :3] = a if a.ndim == 3 else a[..., None]; im.pixels.foreach_set(np.clip(px, 0, 1).ravel()); im.filepath_raw = os.path.join(TEX, name + ('.jpg' if fmt == 'JPEG' else '.png')); im.file_format = fmt; im.save(quality=q); bpy.data.images.remove(im)
def make_textures(names=None, n=2048):
    """Writes bldg_<name>_color.jpg, _normal.jpg (OpenGL, +Y up) and _rough.png (red 1, green roughness, blue metal) plus two grey masks."""
    os.makedirs(TEX, exist_ok=True)
    for nm in names or TILE:
        t = time.time(); c, h, r, m = _tex(nm, n); _save('bldg_%s_color' % nm, c); _save('bldg_%s_normal' % nm, normal_map(h, TILE[nm]), q=94, data=True); k = np.stack([np.ones_like(r), r, np.broadcast_to(np.asarray(m, np.float32), r.shape)], -1)[::2, ::2]; _save('bldg_%s_rough' % nm, k, 'PNG', data=True); print('texture', nm, round(time.time() - t, 1), 's', flush=True)
    if not names:
        a = fnoise(n, 2.4, 1, 60, 201) + .5 * fnoise(n, 1.6, 20, 500, 202); _save('bldg_mask_soot', smooth(a, -1.2, 2.2), 'PNG', data=True); s = fnoise(n, 1.4, 8, 500, 203, ax=.02) + .5 * fnoise(n, 2, 3, 60, 204, ax=.1); _save('bldg_mask_streaks', smooth(s, .2, 2.4), 'PNG', data=True)

# =================================================================== 4. materials
MATS = {}
def material(name, tex=None, tint=None, color=None, rough=None, metal=0., alpha=None, res=1024, nk=1., two=False, tile=None):
    """Plain material. tint / color are sRGB 0..1 as picked from a photo; a tint is the average colour the texture ends up with."""
    MATS[name] = dict(tex=tex, tint=tint, color=color, rough=rough, metal=metal, alpha=alpha, res=res, nk=nk, two=two, tile=tile, bake=None); return name
def finish(name, tex='render_smooth', tint=(.80, .76, .68), flake=0., brick=.15, under=(.62, .59, .54), soot=.3, streaks=.6, plinth=.9, damp=.35, patches=0., crack=.2, dirt=(.30, .28, .25), atlas=4096, normal=None, res=2048, seed=1, macro=1.):
    """Weathered wall finish: its colour is baked into one atlas per building on the second UV set, so it survives GLB export.
    flake = share of render lost, brick = share of that which goes down to brick, plinth = height of rising dirt in metres, patches = repairs per 100 m2.
    normal: bake a normal atlas too (flake edges, cracks); default only when flake > .04."""
    MATS[name] = dict(tex=tex, tint=tint, color=None, rough=None, metal=0., alpha=None, res=res, nk=1., two=False, tile=None, bake=dict(flake=flake, brick=brick, under=under, soot=soot, streaks=streaks, plinth=plinth, damp=damp, patches=patches, crack=crack, dirt=dirt, atlas=atlas, normal=flake > .04 if normal is None else normal, seed=seed, macro=macro)); return name
def default_materials():
    MATS.clear(); m = material
    m('Wall', 'render_smooth', (.80, .76, .68), res=2048); m('Trim', 'limestone', (.80, .77, .70), res=2048); m('Plinth', 'plinth'); m('Concrete', 'concrete'); m('Brick', 'brick'); m('RoofGrey', 'metal_grey', res=2048); m('RoofRust', 'metal_rust', res=2048); m('Scales', 'scales', res=2048); m('Zinc', 'metal_grey', (.52, .54, .55), res=512)
    m('Frame', 'wood_paint', (.32, .22, .15)); m('FrameWhite', 'wood_paint', (.86, .85, .81)); m('PVC', color=(.90, .90, .89), rough=.35); m('Door', 'wood_paint', (.30, .19, .12)); m('Timber', 'wood_paint', (.27, .20, .15)); m('ShopFrame', color=(.16, .16, .17), rough=.4, metal=.3)
    m('Iron', color=(.06, .06, .065), rough=.5, metal=.2); m('IronRust', 'metal_rust', res=512); m('Steel', color=(.62, .63, .64), rough=.35, metal=.9); m('Cable', color=(.05, .05, .05), rough=.6); m('Dark', color=(.03, .03, .03), rough=.9); m('ACWhite', color=(.82, .81, .77), rough=.5)
    m('Glass', color=(.10, .12, .125), rough=.04, alpha=.24, two=True); m('Glass_Dirty', color=(.42, .41, .37), rough=.30, alpha=.55, two=True); m('Room', color=(.36, .33, .29), rough=.95); m('RoomLit', color=(.78, .68, .52), rough=.9); m('Curtain', color=(.80, .78, .72), rough=.95, two=True); m('CurtainDark', color=(.45, .38, .30), rough=.95, two=True)
    m('Sign', color=(.42, .43, .45), rough=.45); m('Awning', color=(.50, .16, .13), rough=.85, two=True); m('Shutter', color=(.58, .58, .57), rough=.5, metal=.2); m('Lamp', color=(.95, .93, .86), rough=.3)
default_materials()
_CACHE = {}
def _raw(path):
    if path not in _CACHE: im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); _CACHE[path] = a.reshape(h, w, 4)[..., :3]
    return _CACHE[path]
def _file(tex, kind, res=2048):
    f = 'bldg_%s_%s.%s' % (tex, kind, 'png' if kind == 'rough' else 'jpg'); p = os.path.join(TEX, f); full = 1024 if kind == 'rough' else 2048; res = min(full, res if kind != 'rough' else max(256, res // 2))
    if res == full: return p
    q = os.path.join(SCRATCH, 'tex_%d' % res, f)
    if not os.path.exists(q) or os.path.getmtime(q) < os.path.getmtime(p): os.makedirs(os.path.dirname(q), exist_ok=True); im = bpy.data.images.load(p); im.scale(res, res); im.filepath_raw = q; im.save(quality=92); bpy.data.images.remove(im)
    return q
def _image(path, data): im = bpy.data.images.load(path, check_existing=True); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; im.name = os.path.splitext(os.path.basename(path))[0]; return im
def _factor(tex, tint):
    if tint is None: return np.ones(3)
    k = lin(tint) / lin(_raw(_file(tex, 'color'))[::16, ::16]).mean((0, 1))
    if k.max() > 1: print('note: tint', tint, 'is brighter than texture', tex, '- clipped'); k = np.minimum(k, 1)
    return k
def _bmat(name, atlas=None):
    d = MATS[name]; m = bpy.data.materials.get(name)
    if m: bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']; m.use_backface_culling = not d['two']; b.inputs['Metallic'].default_value = d['metal']
    if d['color'] is not None: b.inputs['Base Color'].default_value = (*lin(d['color']), 1)
    if d['rough'] is not None: b.inputs['Roughness'].default_value = d['rough']
    if d['alpha'] is not None: b.inputs['Alpha'].default_value = d['alpha']; m.surface_render_method = 'BLENDED'
    if d['tex']:
        def T(path, data, uv): t = N.new('ShaderNodeTexImage'); t.image = _image(path, data); u = N.new('ShaderNodeUVMap'); u.uv_map = uv; L.new(u.outputs[0], t.inputs[0]); return t
        c = T(atlas['color'], False, 'Weather') if atlas else T(_file(d['tex'], 'color', d['res']), False, 'UVMap'); k = np.ones(3) if atlas else _factor(d['tex'], d['tint'])
        if k.min() < .999: x = N.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = 1; L.new(c.outputs[0], x.inputs[6]); x.inputs[7].default_value = (*k, 1); L.new(x.outputs[2], b.inputs['Base Color'])
        else: L.new(c.outputs[0], b.inputs['Base Color'])
        r = T(_file(d['tex'], 'rough', d['res']), True, 'UVMap'); s = N.new('ShaderNodeSeparateColor'); L.new(r.outputs[0], s.inputs[0]); L.new(s.outputs[1], b.inputs['Roughness']); L.new(s.outputs[2], b.inputs['Metallic'])
        q = N.new('ShaderNodeNormalMap'); q.inputs[0].default_value = d['nk']; n = T(atlas['normal'], True, 'Weather') if atlas and atlas.get('normal') else T(_file(d['tex'], 'normal', d['res']), True, 'UVMap'); q.uv_map = 'Weather' if atlas and atlas.get('normal') else 'UVMap'; L.new(n.outputs[0], q.inputs[1]); L.new(q.outputs[0], b.inputs['Normal'])
    return m

# =================================================================== 5. shapes: functions returning (vertices in (u, z, n), [face arrays])
def _flip(F): return [f[:, ::-1] for f in F]
def volume(V, F):
    t = 0.
    for f in F:
        for k in range(1, f.shape[1] - 1): t += np.einsum('ij,ij->i', V[f[:, 0]], np.cross(V[f[:, k]], V[f[:, k + 1]])).sum()
    return t / 6
def _out(V, F): return (V, F) if volume(V, F) >= 0 else (V, _flip(F))
_BX = None
def box(w, h, d, b=0.):
    """Box centred on 0: w along u, h along z, d along n; b = bevel."""
    global _BX
    if _BX is None:
        S = [(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]; ix = {(c, x): 3 * i + x for i, c in enumerate(S) for x in range(3)}; q, t = [], []
        for x in range(3):
            o = [y for y in range(3) if y != x]
            for sg in (-1, 1): c = [None] * 4; q.append([ix[(tuple(sg if y == x else (p if y == o[0] else r) for y in range(3)), x)] for p, r in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            for p in (-1, 1):
                for r in (-1, 1): e = lambda v, w_: ix[(tuple(v if y == x else (p if y == o[0] else r) for y in range(3)), w_)]; q.append([e(-1, o[0]), e(1, o[0]), e(1, o[1]), e(-1, o[1])])
        t = [[ix[(c, 0)], ix[(c, 1)], ix[(c, 2)]] for c in S]; _BX = (A(S).repeat(3, 0), np.tile(np.eye(3), (8, 1)), np.array(q), np.array(t))
        V = _BX[0] * (1 - .1 * (1 - _BX[1]))
        for k in (2, 3): f = _BX[k]; n = np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]]); bad = (n * V[f].mean(1)).sum(1) < 0; f[bad] = f[bad][:, ::-1]
    s = A([w, h, d]) / 2
    if b <= 0: V = A([(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]) * s; return V, [np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])]
    b = min(b, s.min() * .9); return _BX[0] * (s - b * (1 - _BX[1])), [_BX[2], _BX[3]]
def tess(poly):
    p = A(poly); t = np.array(tessellate_polygon([[Vector((x, y, 0)) for x, y in p]]), int).reshape(-1, 3)
    if len(t): a, b, c = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]; s = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]); t[s < 0] = t[s < 0][:, ::-1]
    return t
def extrude(poly, n0, n1, axis='n'):
    """Closed outline pushed from n0 to n1. axis 'n': outline in (u, z). axis 'u': outline in (n, z), pushed along u. axis 'z': outline in (u, n)."""
    p = A(poly); p = p if area2(p) > 0 else p[::-1]; k = len(p); t = tess(p); i = np.arange(k); j = (i + 1) % k; q = np.r_[np.c_[p, np.full(k, n0)], np.c_[p, np.full(k, n1)]]; F = [np.c_[i, j, j + k, i + k], np.r_[t[:, ::-1], t + k]]
    V = {'n': q, 'u': q[:, [2, 1, 0]], 'z': q[:, [0, 2, 1]]}[axis]; return _out(V, F)
def lathe(prof, k=24, a0=0., a1=360.):
    """Turned shape around the vertical: prof = [(radius, z)] from bottom to top. Angle 0 points out of the wall (+n), 90 along +u."""
    p = A(prof); full = abs(a1 - a0) >= 360; a = np.radians(np.linspace(a0, a1, k + 1))[:k if full else None]; m = len(a); V = np.stack([p[None, :, 0] * np.sin(a)[:, None], np.broadcast_to(p[None, :, 1], (m, len(p))), p[None, :, 0] * np.cos(a)[:, None]], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(k), np.arange(len(p) - 1), indexing='ij'); i, j = i.ravel(), j.ravel(); g = lambda i, j: (i % m) * len(p) + j; return V, [np.c_[g(i, j), g(i + 1, j), g(i + 1, j + 1), g(i, j + 1)]]
def loft(rings, closed=True, caps=True):
    """Rings (m, k, 3) of equal length joined up; closed = each ring is a loop."""
    R = A(rings); m, k = R.shape[:2]; i, j = np.meshgrid(np.arange(m - 1), np.arange(k if closed else k - 1), indexing='ij'); i, j = i.ravel(), j.ravel(); g = lambda i, j: i * k + j % k; F = [np.c_[g(i, j), g(i, j + 1), g(i + 1, j + 1), g(i + 1, j)]]; V = R.reshape(-1, 3)
    if caps and closed: c = np.array([[0, x, x + 1] for x in range(1, k - 1)]); F += [np.r_[c[:, ::-1], c + (m - 1) * k]]; return _out(V, F)
    return V, F
def tube(path, r, k=8, closed=False, wh=None, up=(0, 0, 1)):
    """Pipe along 3D points. wh = (width, thickness) gives a flat bar instead; up steers its thickness direction. r may be a list."""
    P = A(path); m = len(P); d = np.roll(P, -1, 0) - P; d /= np.linalg.norm(d, axis=1)[:, None] + EPS; d0 = np.roll(d, 1, 0)
    if not closed: d[-1] = d0[-1]; d0[0] = d[0]
    T = d + d0; T /= np.linalg.norm(T, axis=1)[:, None] + EPS; mt = 1 / np.clip((T * d).sum(1), .45, 1); u = A(up); u = u if abs(u @ T[0]) < .95 else A((1, 0, 0) if abs(T[0][0]) < .9 else (0, 1, 0)); X = np.cross(u, T); bad = np.linalg.norm(X, axis=1) < .05; N = np.zeros_like(P); prev = None
    for i in range(m):
        v = X[i] if not bad[i] or prev is None else prev - (prev @ T[i]) * T[i]; v = v / (np.linalg.norm(v) + EPS)
        if prev is not None and v @ prev < 0: v = -v
        N[i] = prev = v
    B = np.cross(T, N)
    if wh: c = A([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * A(wh) / 2; r = np.ones(m)
    else: a = np.arange(k) / k * TAU; c = np.c_[np.cos(a), np.sin(a)]; r = np.broadcast_to(A(r), (m,)) if np.ndim(r) == 0 else A(r)
    if wh: N = N * mt[:, None]
    R = P[:, None] + r[:, None, None] * (c[None, :, :1] * N[:, None] + c[None, :, 1:] * B[:, None])
    if not closed: return loft(R)
    V, F = loft(np.concatenate([R, R[:1]]), caps=False); F = [np.where(F[0] >= m * len(c), F[0] - m * len(c), F[0])]; V = V[:m * len(c)]; return _out(V, F)
def merge(*parts):
    V, F, o = [], [], 0
    for v, f in parts: V.append(v); F += [x + o for x in f]; o += len(v)
    return np.concatenate(V), F
def moved(part, at=(0, 0, 0), rot=None, scale=None):
    V, F = part; V = V * (A(scale) if scale is not None else 1)
    if rot: V = V @ _rot(*rot).T
    return V + A(at), F
def _rot(axis, deg): i = 'uzn'.index(axis); j, k = (i + 1) % 3, (i + 2) % 3; c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); M = np.eye(3); M[j, j] = M[k, k] = c; M[k, j] = s; M[j, k] = -s; return M

# ---- flat outlines in (u, z)
def rect(u0, z0, u1, z1): return A([(u0, z0), (u1, z0), (u1, z1), (u0, z1)])
def circle(u, z, r, k=32, rz=None): a = np.arange(k) / k * TAU; return np.c_[u + r * np.cos(a), z + (rz or r) * np.sin(a)]
def inset(poly, d):
    """Move every side inwards by d (negative = outwards), corners mitred. d may be a list, one per side."""
    p = A(poly); sg = 1 if area2(p) > 0 else -1; e = np.roll(p, -1, 0) - p; l = np.hypot(e[:, 0], e[:, 1]); e = e / np.maximum(l, EPS)[:, None]; n = np.c_[-e[:, 1], e[:, 0]] * sg; d = np.broadcast_to(A(d), (len(p),)); n0, d0 = np.roll(n, 1, 0), np.roll(d, 1)
    det = n0[:, 0] * n[:, 1] - n0[:, 1] * n[:, 0]; ok = np.abs(det) > .02; q = np.where(ok, det, 1); x = (d0 * n[:, 1] - d * n0[:, 1]) / q; y = (n0[:, 0] * d - n[:, 0] * d0) / q; m = (n0 + n) / 2 * ((d0 + d) / 2)[:, None]; return p + np.where(ok[:, None], np.c_[x, y], m)
def clip(poly, axis, val, side):
    """Part of the outline with coordinate[axis] >= val (side = 1) or <= val (side = -1)."""
    p = A(poly); o = []
    for a, b in zip(p, np.roll(p, -1, 0)):
        da, db = (a[axis] - val) * side, (b[axis] - val) * side
        if da >= 0: o.append(a)
        if da * db < 0: o.append(a + (b - a) * da / (da - db))
    o = [q for i, q in enumerate(o) if np.hypot(*(q - o[i - 1])) > 1e-6] if len(o) > 2 else []; return A(o) if len(o) > 2 else np.zeros((0, 2))
def span(poly, axis, val):
    p = A(poly); r = []
    for a, b in zip(p, np.roll(p, -1, 0)):
        if (a[axis] > val) != (b[axis] > val): r.append((a + (b - a) * (val - a[axis]) / (b[axis] - a[axis]))[1 - axis])
    return (min(r), max(r)) if len(r) > 1 else None
def ogee(u, z, w, h, k=12):
    """Pointed S-curve arch as an open path from the right springing over the tip to the left one."""
    r = w / 2; a = np.radians(np.linspace(0, 55, k)); R = np.c_[r * np.cos(a), r * np.sin(a)]; p0, p1, p2 = R[-1], A([0, max(r / math.sin(math.radians(55)), h * .72)]), A([0, h]); t = np.linspace(0, 1, k)[1:, None]; R = np.r_[R, p0 * (1 - t) ** 2 + 2 * p1 * t * (1 - t) + p2 * t * t]; return np.r_[R, (R * [-1, 1])[::-1][1:]] + [u, z]
def arc_path(u, z, w, rise, k=20):
    """Open path of a round (rise = w/2), flat-segment or basket arch, right springing to left."""
    if rise >= w / 2 - 1e-6: a = np.linspace(0, math.pi, k + 1); return np.c_[u + w / 2 * np.cos(a), z + rise * np.sin(a)]
    r = (w * w / 4 + rise * rise) / (2 * rise); b = math.asin(w / 2 / r); a = np.linspace(math.pi / 2 - b, math.pi / 2 + b, k + 1); return np.c_[u + r * np.cos(a), z + rise - r + r * np.sin(a)]
class Op:
    """An opening. u = centre, z = bottom, w x h overall. head: 'flat', 'arch', 'segment' (needs rise), 'circle', 'ogee'. reveal = depth of the wall edge. pts = own outline."""
    def __init__(s, u, z, w, h, head='flat', rise=None, reveal=.22, pts=None, mat=None):
        s.u, s.z, s.w, s.h, s.head, s.reveal, s.mat = u, z, w, h, head, reveal, mat; s.rise = 0. if head == 'flat' else rise or {'arch': w / 2, 'segment': w * .12, 'circle': h, 'ogee': w * .7}[head]; s.spring = z + h - s.rise; b = A([(u - w / 2, z), (u + w / 2, z)])
        if pts is not None: s.poly = A(pts); s.u, s.z = s.poly.min(0) + np.ptp(s.poly, 0) / 2 * [1, 0]; s.w, s.h = np.ptp(s.poly, 0); s.spring = s.z + s.h
        elif head == 'flat': s.poly = rect(u - w / 2, z, u + w / 2, z + h)
        elif head == 'circle': s.poly = circle(u, z + h / 2, w / 2, 40, h / 2)
        else: s.poly = np.r_[b, ogee(u, s.spring, w, s.rise) if head == 'ogee' else arc_path(u, s.spring, w, s.rise)]
        if area2(s.poly) < 0: s.poly = s.poly[::-1]
    @property
    def head_path(s): return np.r_[s.poly[1:], s.poly[:1]] if s.head != 'circle' else s.poly          # right jamb foot, over the top, to the left jamb foot
# ---- moulding profiles: points (n, z) from bottom to top, z = 0 at the bottom, n = 0 on the wall
def profile(kind, h, d):
    """kind: cornice, crown, string, sill, base, plinthcap, cyma, bead, flat, modern, coping. h = height, d = projection."""
    q = lambda c, r, a0, a1, k=6: [(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a))) for a in np.linspace(a0, a1, k)]
    P = dict(cornice=[(0, 0), (.08, 0), (.08, .10)] + q((.30, .12), .20, 180, 92) + [(.30, .36), (.36, .36), (.36, .42), (.80, .44), (.80, .68), (.83, .70), (.83, .74)] + q((.83, .92), .16, -90, 0) + [(1, .93), (1, 1), (0, 1)],
             crown=[(0, 0), (.12, .02)] + q((.12, .40), .38, -80, -5) + [(.52, .45), (.52, .52)] + q((1, .52), .44, 180, 95) + [(1, .97), (1, 1), (0, 1)], string=[(0, 0), (.35, 0), (.35, .14)] + q((.35, .42), .28, -90, 0) + [(.75, .42), (.75, .55), (1, .60), (1, .90), (.92, 1), (0, 1.04)],
             sill=[(0, 0), (.45, .02), (.50, .22), (.92, .25), (.92, .36), (1, .42), (1, .84), (.95, .92), (0, 1.12)], base=[(1, 0), (1, .55)] + q((.70, .70), .28, -30, 80) + [(.45, .98), (.40, 1), (0, 1)], plinthcap=[(0, 0), (.6, .05), (.6, .2)] + q((.55, .5), .40, -50, 60) + [(.3, .92), (0, 1)],
             cyma=[(0, 0)] + q((0, .5), .5, -90, 0) + q((1, .5), .5, 180, 90)[1:] + [(0, 1)], bead=[(0, 0)] + [(d_, z) for d_, z in q((.3, .5), .5, -60, 60, 8)] + [(0, 1)], flat=[(0, 0), (1, 0), (1, 1), (0, 1)], modern=[(0, 0), (.9, 0), (1, .08), (1, .92), (.97, 1), (0, 1.05)], coping=[(0, 0), (.6, .02), (.62, .12), (1, .12), (1, .75), (0, 1)])[kind]
    return A(P) * [d, h]
def architrave(w, d, steps=2):
    """Profile (offset outwards from the opening, n) for sweep(): stepped bands with a raised outer lip, w wide, d thick."""
    P = [(0, 0)]; b = w * .72 / steps
    for i in range(steps): n = d * (.42 + .26 * i / max(steps - 1, 1)); P += [(b * i, n), (b * (i + 1) - .006, n)]
    return A(P + [(w * .74, d * .95), (w * .80, d), (w * .95, d), (w, d * .80), (w, 0)])

# =================================================================== 6. Geo: collects everything, then writes merged meshes
class Geo:
    """G = Geo('no1', building); G.use(frame); G.wall(...) ...; G.export(path). Builders return self."""
    def __init__(s, name, building=None, seed=1): s.name, s.b, s.F, s.M, s.C, s.rng = name, building, WORLD(), [(np.eye(3), np.zeros(3))], [], np.random.default_rng(seed)
    def use(s, frame): s.F = frame; return s
    class _At:
        def __init__(c, g, m): c.g, c.m = g, m
        def __enter__(c): R, t = c.g.M[-1]; r, o = c.m; c.g.M.append((R @ r, R @ o + t)); return c.g
        def __exit__(c, *a): c.g.M.pop()
    def at(s, u=0, z=0, n=0, rot=None, scale=1.):
        """with G.at(u, z, n, rot=('z', 30)): ...  moves and turns whatever is built inside."""
        return Geo._At(s, ((_rot(*rot) if rot else np.eye(3)) * scale, A([u, z, n])))
    def add(s, V, F, mat, uv=None):
        """Raw faces: V (k, 3) in (u, z, n), F list of index arrays, counter-clockwise from outside. uv = matching list of (m, corners, 2) in metres."""
        if mat not in MATS: raise KeyError('unknown material %r: define it with material() or finish()' % mat)
        R, t = s.M[-1]; V = A(V) @ R.T + t; F = [np.asarray(f, np.int64) for f in F if len(f)]; U = []; keep = []
        if np.linalg.det(R) < 0: F = _flip(F); uv = [q[:, ::-1] for q in uv] if uv else None
        for i, f in enumerate(F):
            P = V[f]; N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) if f.shape[1] == 3 else np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1]); l = np.linalg.norm(N, axis=1); ok = l > 1e-9; f, P, N = f[ok], P[ok], N[ok]
            if not len(f): continue
            ax = np.argmax(np.abs(N) * [1, 1, 1.05], 1); a, b, n = P[..., 0].copy(), P[..., 1].copy(), P[..., 2]; i0, i1 = ax == 0, ax == 1; a[i0] -= n[i0] * np.sign(N[i0, 0])[:, None]; b[i1] -= n[i1] * np.sign(N[i1, 1])[:, None]
            U.append((np.stack([a, b], -1), uv[i][ok] if uv else None)); keep.append(f)
        if keep: s.C.append(dict(V=s.F.world(V), F=keep, U=U, mat=mat, fr=s.F))
        return s
    def put(s, part, mat, at=(0, 0, 0), rot=None, scale=None):
        """Place a shape once, or many times if `at` is a list of points."""
        V, F = part; V = V * (A(scale) if scale is not None else 1.)
        if rot: V = V @ _rot(*rot).T
        T = A(at).reshape(-1, 3); k = len(V); W = (V[None] + T[:, None]).reshape(-1, 3); o = np.arange(len(T)) * k; return s.add(W, [(f[None] + o[:, None, None]).reshape(-1, f.shape[1]) for f in F], mat)
    def xyz(s, V, F, mat, uv=None):
        """Raw faces in building coordinates (x, y, z)."""
        V = A(V); f, m = s.F, s.M; s.F, s.M = WORLD(), [(np.eye(3), np.zeros(3))]; s.add(np.c_[V[:, 0], V[:, 2], -V[:, 1]], F, mat, uv); s.F, s.M = f, m; return s
    def bar(s, u0, z0, u1, z1, n0, n1, mat, b=.004):
        """Box from corner to corner; follows the curve on curved facades."""
        if s.F.R and u1 - u0 > .7 and len(s.M) == 1:
            us = s._us(u0, u1); k = len(us); a, c = min(n0, n1), max(n0, n1); V, F = loft(np.stack([np.stack([us, np.full(k, z), np.full(k, n)], -1) for z, n in ((z0, a), (z1, a), (z1, c), (z0, c))], 1)); return s.add(V, F, mat)
        return s.put(box(u1 - u0, z1 - z0, abs(n1 - n0), b), mat, ((u0 + u1) / 2, (z0 + z1) / 2, (n0 + n1) / 2))
    def sheet(s, u0, u1, z, d, mat, up=False):
        """Level surface from the wall out to d, seen from below (or from above with up=True)."""
        us = s._us(u0, u1); k = len(us); i = np.arange(k - 1); f = np.c_[i, i + 1, i + 1 + k, i + k]; return s.add(np.r_[np.c_[us, np.full(k, z), np.zeros(k)], np.c_[us, np.full(k, z), np.full(k, d)]], [f[:, ::-1] if up else f], mat)
    def plate(s, poly, n0, n1, mat): return s.add(*extrude(poly, n0, n1), mat)
    def tube(s, path, r, mat, k=8, **kw): return s.add(*tube(path, r, k, **kw), mat)
    def _us(s, u0, u1, step=.3): return np.linspace(u0, u1, max(1, math.ceil(abs(u1 - u0) / step)) + 1) if s.F.R else A([u0, u1])

    # ---------------------------------------------------------------- walls
    def wall(s, shape, ops=(), mat='Wall', raised=(), low=None, reveal_mat=None, n=0., back=0.):
        """Flat (or curved) wall face with openings and relief. shape = (u0, z0, u1, z1) or an outline. ops: Op list, holes with reveals.
        raised: [(outline, height)], later entries win; heights may be negative. mat for raised areas, low for the rest."""
        P = rect(*shape) if np.ndim(shape) == 1 else A(shape); loops = [P] + [o.poly for o in ops] + [A(r[0]) for r in raised]; E, V, o = [], [], 0
        for p in loops: k = len(p); V.append(p); E += [(o + i, o + (i + 1) % k) for i in range(k)]; o += k
        if s.F.R: z0, z1 = P[:, 1].min(), P[:, 1].max(); g = s._us(P[:, 0].min(), P[:, 0].max())[1:-1]; V.append(np.c_[g, np.full(len(g), z0)]); V.append(np.c_[g, np.full(len(g), z1)]); E += [(o + i, o + len(g) + i) for i in range(len(g))]
        v, _, f, *_ = delaunay_2d_cdt([Vector(p) for p in np.concatenate(V)], E, [], 0, 1e-5); v = A([tuple(p) for p in v]); f = np.array([t for t in f if len(t) == 3], int); c = v[f].mean(1); fa = np.cross(np.c_[v[f[:, 1]] - v[f[:, 0]], np.zeros(len(f))], np.c_[v[f[:, 2]] - v[f[:, 0]], np.zeros(len(f))])[:, 2]; f[fa < 0] = f[fa < 0][:, ::-1]
        lev = np.where(inside(c, P), 0., np.nan); hole = np.full(len(f), -1); isr = np.zeros(len(f), bool)
        for poly, h in raised:
            q = A(poly); i = np.where((c >= q.min(0)).all(1) & (c <= q.max(0)).all(1) & ~np.isnan(lev))[0]; i = i[inside(c[i], q)] if len(i) else i; lev[i] = h; isr[i] = h != 0
        for k, op in enumerate(ops): i = inside(c, op.poly); hole[i] = k; lev[i] = np.nan
        ok = ~np.isnan(lev); lo = low or mat
        for m in {mat, lo}:
            i = ok & (isr if m != lo else ~isr) if mat != lo else ok
            if i.any(): t = f[i]; s.add(np.c_[v[t].reshape(-1, 2), np.repeat(lev[i], 3) + n], [np.arange(3 * len(t)).reshape(-1, 3)], m)
        nv = len(v); T = np.tile(np.arange(len(f)), 3); a = np.r_[f[:, 0], f[:, 1], f[:, 2]]; b = np.r_[f[:, 1], f[:, 2], f[:, 0]]; key = a * nv + b; od = np.argsort(key); rk = b * nv + a; pos = np.minimum(np.searchsorted(key[od], rk), len(key) - 1); nb = np.where(key[od][pos] == rk, T[od[pos]], -1)
        L = lev[T]; good = ok[T]; L2 = np.where(nb >= 0, lev[nb], np.nan); hn = np.where(nb >= 0, hole[nb], -1); rv = A([-o.reveal for o in ops] + [0.]); L2 = np.where(hn >= 0, rv[hn], np.where(np.isnan(L2), back, L2)); e = good & (L > L2 + 1e-6)
        for h in range(-1, len(ops)):
            i = np.where(e & (hn == h))[0]
            if not len(i): continue
            A_, B_ = v[a[i]], v[b[i]]; c4 = lambda p, l: np.c_[p, l + n]; W = np.concatenate([c4(A_, L[i]), c4(A_, L2[i]), c4(B_, L2[i]), c4(B_, L[i])]); r_ = np.round(W * 1e5).astype(np.int64); _, first, inv = np.unique(r_, axis=0, return_index=True, return_inverse=True); k = len(i); q = inv.reshape(-1)[np.arange(4 * k)].reshape(4, k).T; s.add(W[first], [q], (ops[h].mat or reveal_mat or mat) if h >= 0 else mat)
        return s
    def run(s, u0, u1, z, prof, mat='Trim', n=0., ends=('return', 'return'), drip=.35, back=None):
        """Straight moulding along the wall, bottom at z. prof = profile(...) or points (n, z). n = plane it sits on.
        ends: 'return' (moulding turns back to the wall), 'corner' (mitred with the next facade), 'cut', 'open', or a number = tan of the mitre angle."""
        p = A(prof); us = s._us(u0, u1); k = len(p); sh = []
        for e, m in zip(ends, (s.F.m0, s.F.m1)): sh.append(p[:, 0] + n if e == 'return' else (p[:, 0] + n) * m if e == 'corner' else np.zeros(k) if isinstance(e, str) else (p[:, 0] + n) * e)
        if ends[0] == 'return': sh[0] = p[:, 0]
        if ends[1] == 'return': sh[1] = p[:, 0]
        U = np.repeat(us[:, None], k, 1); U[0] = u0 - sh[0]; U[-1] = u1 + sh[1]; R = np.stack([U, np.broadcast_to(p[:, 1] + z, U.shape), np.broadcast_to(p[:, 0] + n, U.shape)], -1); m = len(us); V, F = loft(R, closed=False, caps=False)
        F = _flip(F) if np.cross(R[-1, 0] - R[0, 0], R[0, 1] - R[0, 0]) @ A([0, p[1, 0] * 0, 0]) < 0 else F; s.add(V, [F[0][:, [0, 3, 2, 1]]], mat); bk = min(0., n) if back is None else back
        for e, i, sg in ((ends[0], 0, -1), (ends[1], -1, 1)):
            r = R[i]
            if e == 'return': b = r.copy(); b[:, 2] = bk; V, F = loft([r, b], closed=False, caps=False); s.add(V, [F[0][:, [0, 1, 2, 3]] if sg < 0 else F[0][:, [0, 3, 2, 1]]], mat)
            elif e == 'cut': t = tess(p[:, ::1]); q = p[t]; o = (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0]); t = np.where((o > 0)[:, None] == (sg < 0), t, t[:, ::-1]); s.add(r, [t], mat)
        if drip and p[:, 0].max() > .03: s._drip(u0, u1, z + p[:, 1].min(), .4 + 3 * p[:, 0].max(), drip)
        return s
    def _drip(s, u0, u1, z, length, k):
        R, t = s.M[-1]; a, b = R @ A([u0, z, 0]) + t, R @ A([u1, z, 0]) + t
        if abs(a[1] - b[1]) < .02 and s.F.name != 'world': s.F.drip(min(a[0], b[0]), max(a[0], b[0]), a[1], length, k)
    def sweep(s, path, prof, mat='Trim', closed=False, n=0., caps=True):
        """Moulding along a path in the wall plane, e.g. an architrave. path (u, z) runs counter-clockwise round the opening; prof = points (offset outwards, n)."""
        P = A(path); p = A(prof); m, k = len(P), len(p); d = np.roll(P, -1, 0) - P; d = d if closed else np.r_[d[:-1], d[-2:-1]]; d /= np.hypot(d[:, 0], d[:, 1])[:, None] + EPS; o = np.c_[d[:, 1], -d[:, 0]]; o0 = np.roll(o, 1, 0)
        if not closed: o0[0] = o[0]
        b = o + o0; b /= np.maximum((b * o).sum(1), .35)[:, None]; W = P[:, None] + b[:, None] * p[None, :, :1]; R = np.concatenate([W, np.broadcast_to(p[None, :, 1:] + n, (m, k, 1))], -1); R = np.concatenate([R, R[:1]]) if closed else R; V, F = loft(R, closed=False, caps=False); f = F[0]
        if closed: f = np.where(f >= m * k, f - m * k, f); V = V[:m * k]
        s.add(V, [f], mat)
        if caps and not closed:
            t = tess(p); q = p[t]
            for i, sg in ((0, 1), (-1, -1)): s.add(R[i], [t if sg > 0 else t[:, ::-1]], mat)
        return s
    def wrap(s, frames, z, prof, mat='Trim', edges=None, drip=.35, closed=None):
        """The same moulding round several facades with mitred corners. frames = a Building (edges = edge numbers in order, default all) or a list of frames
        that follow each other, straight or curved. Loose ends turn back to the wall."""
        if isinstance(frames, Building): closed = edges is None if closed is None else closed; frames = [frames.F[i] for i in (range(len(frames.F)) if edges is None else edges)]
        keep = s.F; k = len(frames)
        for i, f in enumerate(frames):
            a, b = frames[i - 1] if i or closed else None, frames[(i + 1) % k] if i < k - 1 or closed else None; s.use(f).run(0, f.L, z, prof, mat, ends=(_bend(a.d_end, f.d) if a else 'return', _bend(f.d_end, b.d) if b else 'return'), drip=drip)
        s.F = keep; return s
    def sill(s, op, d=.08, h=.07, over=.07, mat='Trim', drip=.8):
        a = op.w / 2; s.run(op.u - a - over, op.u + a + over, op.z - h, profile('sill', h, d), mat, drip=0); V = A([(op.u - a, op.z - .001, 0), (op.u + a, op.z - .001, 0), (op.u + a, op.z + .025, -op.reveal + .08), (op.u - a, op.z + .025, -op.reveal + .08)]); s.add(V, [[[0, 1, 2, 3]]], mat); s._drip(op.u - a - over, op.u + a + over, op.z - h, .9, drip); return s
    def surround(s, op, w=.16, d=.06, mat='Trim', steps=2, foot=True, ears=0.):
        """Architrave round an opening; foot=False closes it along the sill too. ears = width of the small side steps at the top."""
        if ears and op.head == 'flat': u0, u1, z0, z1 = op.u - op.w / 2, op.u + op.w / 2, op.z, op.z + op.h; e = w * 1.1; path = [(u1, z0), (u1, z1 - e), (u1 + ears, z1 - e), (u1 + ears, z1), (u0 - ears, z1), (u0 - ears, z1 - e), (u0, z1 - e), (u0, z0)]; s.bar(u1 - .001, z1 - e, u1 + ears, z1, 0, d * .42, mat, 0); s.bar(u0 - ears, z1 - e, u0 + .001, z1, 0, d * .42, mat, 0); return s.sweep(path, architrave(w, d, steps), mat)
        return s.sweep(op.head_path if foot else op.poly, architrave(w, d, steps), mat, closed=not foot or op.head == 'circle')
    def quoins(s, u, z0, z1, mat='Trim', side=1, course=.36, long=.62, short=.38, d=.03, joint=.012):
        """Corner stones at u; side = 1 stones lie towards +u, -1 towards -u."""
        k = max(1, round((z1 - z0) / course)); c = (z1 - z0) / k
        for i in range(k): w = long if i % 2 else short; s.put(box(w, c - joint, d + .02, .008), mat, (u + side * w / 2, z0 + c * (i + .5), d / 2 - .01))
        return s

    # ---------------------------------------------------------------- windows and doors
    def _pane(s, poly, n, glass):
        t = tess(poly)
        if len(t): c = poly.mean(0); k = s.rng.normal(0, .0025, 2); s.add(np.c_[poly, n + (poly - c) @ k], [t], glass)
    def _leaf(s, poly, cols, rows, nf, mat, glass, lf, bar, ang=0, hinge=0, panel=0., broken=0., dirty=0.):
        a, b = poly.min(0), poly.max(0); hu = a[0] if hinge <= 0 else b[0]
        with s.at(hu, 0, nf, ('z', ang if hinge <= 0 else -ang)), s.at(-hu, 0, -nf):
            s.sweep(poly, [(-lf, nf - .045), (-lf, nf - .006), (-lf + .008, nf + .006), (-.002, nf + .006), (-.002, nf - .045)], mat, closed=True); q = inset(poly, lf); a, b = q.min(0), q.max(0)
            if panel: zp = a[1] + panel; s.wall((a[0], a[1], b[0], zp), (), mat, raised=[(rect(a[0] + .03, a[1] + .03, b[0] - .03, zp - .03), -.012), (rect(a[0] + .07, a[1] + .07, b[0] - .07, zp - .07), -.002)], n=nf - .012); s.bar(a[0], zp, b[0], zp + .05, nf - .04, nf + .002, mat); a = A([a[0], zp + .05]); q = clip(q, 1, a[1], 1)
            us, zs = np.linspace(a[0], b[0], cols + 1), np.linspace(a[1], b[1], rows + 1); B = []
            for u in us[1:-1]:
                r = span(q, 0, u + 1e-6)
                if r: s.put(box(bar, r[1] - r[0], .03, .004), mat, (u, sum(r) / 2, nf - .018))
            for z in zs[1:-1]:
                r = span(q, 1, z + 1e-6)
                if r: s.put(box(r[1] - r[0], bar, .028, .004), mat, (sum(r) / 2, z, nf - .018))
            for i in range(cols):
                ci = clip(clip(q, 0, us[i], 1), 0, us[i + 1], -1)
                for j in range(rows):
                    if len(ci) > 2 and s.rng.random() >= broken:
                        c = clip(clip(ci, 1, zs[j], 1), 1, zs[j + 1], -1)
                        if len(c) > 2: s._pane(c, nf - .02, 'Glass_Dirty' if glass == 'Glass' and s.rng.random() < dirty else glass)
    def _fan(s, hi, count, nf, mat, glass, leaf, bar, dirty=0.):
        s._leaf(hi, 1, 1, nf, mat, glass, leaf, bar, dirty=dirty); a, b = hi.min(0), hi.max(0); w = b[0] - a[0]; c = A([(a[0] + b[0]) / 2, a[1]]); r1 = min(w / 2, b[1] - a[1]) * .36; s.sweep(arc_path(*c, 2 * r1, r1), [(-bar / 2, nf - .03), (-bar / 2, nf), (bar / 2, nf), (bar / 2, nf - .03)], mat)
        for t in np.linspace(0, math.pi, count + 2)[1:-1]: d = A([math.cos(t), math.sin(t)]); e = c + d / math.sqrt((d[0] / (w / 2 - leaf)) ** 2 + (d[1] / (b[1] - a[1] - leaf)) ** 2); f = c + d * r1; m = (e + f) / 2; s.put(box(bar, np.hypot(*(e - f)), .028, .004), mat, (*m, nf - .015), ('n', math.degrees(t) - 90))
    def window(s, op, mat='Frame', glass='Glass', leaves=2, bars=(1, 3), transom=None, top=(2, 1), fan=0, frame=.06, leaf=.05, bar=.024, n=None, open=0, dirty=0., broken=0., panel=0., curtain='auto', lit=False, depth=1.3, room=True, outer=None):
        """Joinery, glass, curtains and room box for an Op of any shape.
        leaves x bars=(cols, rows) per leaf; transom = height above the sill where the top light starts, top = (panes across, panes up) or fan = number of radial bars.
        open = degrees (inwards), a number or one per leaf; panel = solid lower part in metres (French window); dirty / broken = share of panes.
        curtain: auto, none, sides, sheer, half, blind. n = plane of the frame face (default: .10 in front of the back of the reveal)."""
        nb = -op.reveal; nf = nb + .07 if n is None else n; nb = min(nb, nf - .06); P = op.poly; s.sweep(P, [(-frame, nb), (-frame, nf - .012), (-frame + .01, nf), (.004, nf)], mat, closed=True); q = inset(P, frame - .004); a, b = q.min(0), q.max(0); lo, hi = q, None
        if transom: zt = op.z + transom; r = span(q, 1, zt); s.bar(r[0] - .01, zt - .035, r[1] + .01, zt + .035, nb, nf + .012, mat, .008); lo, hi = clip(q, 1, zt - .033, -1), clip(q, 1, zt + .033, 1)
        us = np.linspace(a[0], b[0], leaves + 1); op_ = [open] * leaves if np.ndim(open) == 0 else open
        for i in range(leaves): c = clip(clip(lo, 0, us[i], 1), 0, us[i + 1], -1); s._leaf(c, *bars, nf, mat, glass, leaf, bar, op_[i], -1 if i < leaves / 2 else 1, panel, broken, dirty)
        if leaves == 2 and not any(op_): r = span(lo, 0, us[1] + 1e-4); s.bar(us[1] - .018, r[0] + .01, us[1] + .018, r[1] - .01, nf, nf + .018, mat, .006); s.put(merge(box(.02, .09, .012, .003), moved(box(.018, .02, .05, .004), (0, 0, .025))), 'Steel', (us[1] + .02, op.z + min(1.05, op.h * .45), nf + .008))
        if hi is not None and len(hi):
            if fan: s._fan(hi, fan, nf, mat, glass, leaf * .8, bar, dirty)
            else: s._leaf(hi, *top, nf, mat, glass, leaf * .8, bar, dirty=dirty)
        if room: s.room(op, lit, depth, curtain, nb)
        return s
    def room(s, op, lit=False, depth=1.3, curtain='auto', n=None):
        nb = -op.reveal if n is None else n; a, b = op.poly.min(0) - .02, op.poly.max(0) + .02; d = nb - depth; V = A([(a[0], a[1], nb), (b[0], a[1], nb), (b[0], b[1], nb), (a[0], b[1], nb), (a[0], a[1], d), (b[0], a[1], d), (b[0], b[1], d), (a[0], b[1], d)]); s.add(V, [[[4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [0, 4, 7, 3], [1, 2, 6, 5]]], 'RoomLit' if lit else 'Room'); w, h = b - a; r = s.rng
        if curtain == 'auto': curtain = r.choice(['none', 'sides', 'sheer', 'half', 'blind', 'sides'])
        if curtain == 'none': return s
        m = 'Curtain' if r.random() < .8 else 'CurtainDark'; nc = nb - .10
        def cloth(u0, u1, z0, z1, amp=.028, pitch=.11): k = max(6, int(abs(u1 - u0) / pitch * 6)); u = np.linspace(u0, u1, k + 1); ph = r.random() * 6; z = np.linspace(z0, z1, 5); f = 1.15 - .35 * (z - z0) / (z1 - z0); N = nc + amp * f[:, None] * (np.sin(u * TAU / pitch + ph) + .4 * np.sin(u * TAU / pitch * .43 + ph * 2))[None]; R = np.stack([np.broadcast_to(u, N.shape), np.broadcast_to(z[:, None], N.shape), N], -1); V, F = loft(R, closed=False, caps=False); s.add(V, F, m)
        if curtain == 'sides': f = r.uniform(.14, .32); cloth(a[0], a[0] + w * f, a[1], b[1]); cloth(b[0] - w * r.uniform(.14, .32), b[0], a[1], b[1])
        if curtain == 'sheer': cloth(a[0], b[0], a[1] + .02, b[1], .018, .085)
        if curtain == 'half': cloth(a[0], b[0], a[1], a[1] + h * r.uniform(.42, .6), .014, .07)
        if curtain == 'blind': z = b[1] - h * r.uniform(.2, .75); s.bar(a[0] + .03, z, b[0] - .03, b[1], nc, nc + .004, m, 0); s.bar(a[0] + .03, z - .02, b[0] - .03, z, nc - .004, nc + .012, 'Curtain')
        return s
    def door(s, op, mat='Door', leaves=2, panels=(.30, .45, .25), glazed=0, transom=None, frame=.09, n=None, fan=0, knob='Steel', step=.12, step_mat='Plinth'):
        """Panelled timber door. panels = heights as shares of the leaf, bottom to top; the top `glazed` panels are glass. transom = leaf height when there is a light above."""
        nb = -op.reveal; nf = nb + .09 if n is None else n; s.sweep(op.head_path, [(-frame, nb), (-frame, nf - .01), (-frame + .015, nf + .01), (.004, nf + .01)], mat); q = inset(op.poly, frame - .004); a, b = q.min(0), q.max(0); a[1] = op.z + .01; top = b[1]
        if transom: top = op.z + transom; s.bar(a[0] - .01, top, b[0] + .01, top + .09, nb, nf + .03, mat, .01); hi = clip(q, 1, top + .088, 1); s._fan(hi, fan, nf, mat, 'Glass', .04, .024) if fan else s._leaf(hi, 2 * leaves, 1, nf, mat, 'Glass', .04, .024)
        elif op.head != 'flat': raise ValueError('an arched door needs transom= (height of the leaves)')
        us = np.linspace(a[0], b[0], leaves + 1); sh = np.cumsum((0,) + tuple(panels)) / sum(panels); st = .10; H = top - a[1]
        for i in range(leaves):
            u0, u1 = us[i] + .003, us[i + 1] - .003; ra = []; gl = []
            for j in range(len(panels)):
                z0, z1 = a[1] + H * sh[j] + (.16 if j == 0 else .05), a[1] + H * sh[j + 1] - (.10 if j == len(panels) - 1 else .05); p = rect(u0 + st, z0, u1 - st, z1)
                if j >= len(panels) - glazed: gl.append(Op((u0 + u1) / 2, z0, u1 - u0 - 2 * st, z1 - z0, reveal=.03)); s._pane(p, nf - .022, 'Glass')
                else: ra += [(inset(p, -.022), .012), (p, -.014), (inset(p, .035), -.014), (inset(p, .055), -.002)]
                s.sweep(p, [(0, nf), (.006, nf + .014), (.018, nf + .010), (.022, nf)], mat, closed=True)
            s.wall((u0, a[1], u1, top), gl, mat, raised=ra, n=nf, back=-.05); s.bar(u0 + .04, a[1] + .02, u1 - .04, a[1] + .14, nf + .001, nf + .006, knob, .001)
        c = us[leaves // 2] if leaves > 1 else b[0] - .02; s.bar(c - .02, a[1], c + .02, top, nf, nf + .022, mat, .006) if leaves > 1 else None; s.put(merge(box(.045, .24, .008, .002), moved(lathe([(.012, 0), (.012, .04), (.03, .05), (.034, .07), (.02, .088), (0, .09)], 14), (0, .03, .004), ('u', 90))), knob, (c + .07 if leaves > 1 else c - .05, op.z + 1.02, nf + .004))
        if step: s.put(box(op.w + .3, step, .42, .012), step_mat, (op.u, op.z - step / 2, .17 - op.reveal / 2))
        return s.room(op, False, 1.5, 'none', nb)

    # ---------------------------------------------------------------- columns, brackets, balustrades, ironwork, balconies
    def _capital(s, u, z, w, d, h, kind, mat, round_=False):
        """Cap whose top is at z + h. w = shaft width, d = shaft projection (pilaster) or radius (column)."""
        put = lambda p, zz, hh, dd: (s.put(lathe([(0, zz)] + [(w / 2 + a, zz + b) for a, b in profile(p, hh, dd)] + [(0, zz + hh)], 28, -100, 100), mat, (u, 0, 0)) if round_ else s.run(u - w / 2, u + w / 2, zz, profile(p, hh, dd), mat, n=d, drip=0, back=0))
        n1 = w / 2 if round_ else d; put('bead', z, h * .10, w * .05)
        if kind in ('ionic', 'corinthian'):
            zb = z + h * .12; hb = h * .70; k = 9; t = np.linspace(0, 1, k); fl = w * .14 * t ** 3
            if round_: s.put(lathe(np.c_[w / 2 + fl, zb + hb * t], 28, -100, 100), mat, (u, 0, 0))
            else: s.run(u - w / 2, u + w / 2, zb, np.c_[fl, hb * t], mat, n=d, drip=0, back=0)
            r = h * (.30 if kind == 'ionic' else .16); zv = z + h * .82 - r; a = np.linspace(0, TAU * 2.1, 44); q = r * (1 - a / a[-1] * .84)
            for sg in (-1, 1):
                P = np.c_[u + sg * (w / 2 + r * .05 + q * np.cos(a + 1.57) * -1), zv + q * np.sin(a + 1.57), n1 + fl[-1] + .012 + .02 * a / a[-1]]; s.add(*tube(P, np.linspace(r * .16, r * .09, len(P)), 6), mat); s.put(lathe([(0, -.01), (r * .2, 0), (r * .15, r * .12), (0, r * .16)], 10), mat, (u + sg * (w / 2 + r * .05), zv, n1 + fl[-1] + .03), ('u', 90))
            if kind == 'corinthian':
                for row, (cnt, hh, ph) in enumerate(((3 if not round_ else 5, .48, 0.), (2 if not round_ else 4, .74, .5))):
                    for i in range(cnt):
                        t = np.linspace(0, 1, 9); lw = w / (3 if not round_ else 3.4) * .5; c = np.linspace(-1, 1, 7); wid = lw * np.sin(np.pi * np.clip(.18 + t * .80, 0, 1)) ** .7 * (1 + .10 * np.cos(t * 22)); X = wid[:, None] * c[None]; Z = np.repeat((zb + hh * h * .9 * (t - .16 * smooth(t, .75, 1)))[:, None], 7, 1); N = (.012 + .16 * h * smooth(t, .55, 1.0) + .012)[:, None] - .25 * lw * c[None] ** 2 + .012 * (np.abs(c[None]) < .2)
                        if round_: th = (i + .5 - cnt / 2) / cnt * math.pi * 1.05; V = np.stack([(w / 2 + N) * np.sin(th) + X * np.cos(th), Z, (w / 2 + N) * np.cos(th) - X * np.sin(th)], -1)
                        else: V = np.stack([X + (i + .5 - cnt / 2) * w / cnt, Z, N + d], -1)
                        V, F = loft(V + [u, 0, 0], closed=False, caps=False); s.add(V, F, mat)
        else: s.put(box(w * 1.0, h * .5, 2 * n1 if round_ else d, 0), mat, (u, z + h * .35, 0 if round_ else d / 2)) if not round_ else s.put(lathe([(w * .5, z + h * .08), (w * .5, z + h * .5)], 28, -100, 100), mat, (u, 0, 0)); put('plinthcap', z + h * .45, h * .30, w * .10)
        e = w * (.16 if kind != 'doric' else .13); s.run(u - w / 2, u + w / 2, z + h * .80, profile('flat', h * .20, e), mat, n=n1, drip=0, back=0)
    def pilaster(s, u, z0, z1, w=.5, d=.09, mat='Trim', cap='doric', cap_h=None, base=True, flutes=0, panel=False):
        """Flat pilaster centred on u. cap: doric, ionic, corinthian or None."""
        h = cap_h or w * (.45 if cap in ('doric', None) else .85); zb = z0 + w * .5 if base else z0; zt = z1 - (h if cap else 0); a = w / 2; R = []
        if flutes: g = (w - .08) / flutes; R = [(np.r_[arc_path(u - a + .04 + g * (i + .5), zt - .10 - g * .35, g * .7, g * .35, 8), np.c_[A([-.35, .35]) * g + u - a + .04 + g * (i + .5), [zb + .1] * 2]], -.018) for i in range(flutes)]
        if panel: R = [(rect(u - a + w * .16, zb + w * .2, u + a - w * .16, zt - w * .2), -.02)]
        s.wall((u - a, zb, u + a, zt), (), mat, raised=[(rect(u - a, zb, u + a, zt), 0)] + R, n=d, back=-d)
        if base: s.run(u - a, u + a, z0, profile('flat', w * .22, w * .10), mat, n=d, drip=0, back=0); s.run(u - a, u + a, z0 + w * .22, profile('base', w * .28, w * .08), mat, n=d, drip=0, back=0)
        if cap: s._capital(u, zt, w, d, h, cap, mat)
        return s
    def half_column(s, u, z0, z1, r=.2, mat='Trim', cap='doric', cap_h=None, base=True, full=False, k=28):
        """Engaged column with a slight swelling. full = free-standing round column (then use G.at to set n)."""
        h = cap_h or r * (1.0 if cap == 'doric' else 1.9); zb = z0 + r * .9 if base else z0; zt = z1 - (h if cap else 0); t = np.linspace(0, 1, 9); rr = r * (1 - .14 * t ** 1.8); a = (0, 360) if full else (-100, 100); s.put(lathe(np.c_[rr, zb + (zt - zb) * t], k, *a), mat, (u, 0, 0))
        if base: s.put(box(r * 2.7, r * .32, r * 2.7, .006), mat, (u, z0 + r * .16, 0)); q = [(r * 1.0 + r * .30 * math.cos(b), z0 + r * .47 + r * .15 * math.sin(b)) for b in np.linspace(-1.57, 1.57, 7)] + [(r * 1.08, z0 + r * .66)] + [(r * 1.0 + r * .16 * math.cos(b), z0 + r * .76 + r * .09 * math.sin(b)) for b in np.linspace(-1.57, 1.57, 6)] + [(r, z0 + r * .9)]; s.put(lathe(q, k, *a), mat, (u, 0, 0))
        if cap: s._capital(u, zt, r * 1.72, 0, h, cap, mat, True)
        return s
    def bracket(s, u, z, w=.18, h=.45, d=.35, mat='Trim', kind='scroll'):
        """Console whose top is at z. kind: scroll, block, step (corbelled), slab (plain cantilever)."""
        t = np.linspace(0, 1, 14)
        if kind == 'scroll':
            c = np.c_[d * (.16 + .84 * smooth(t, .05, 1.0) ** 1.1 + .06 * np.sin(t * math.pi * 2)), -h * (1 - .86 * t)]; P = np.r_[[(0, -h * 1.0)], c, [(d, -h * .10), (0, -h * .10)]]; s.add(*moved(extrude(P, -w / 2, w / 2, 'u'), (u, z, 0)), mat); s.bar(u - w * .62, z - h * .10, u + w * .62, z, 0, d * 1.06, mat, .008); r1, r2 = h * .15, h * .10
            for zz, nn, r in ((z - h * .10 - r1 * .95, d - r1 * .9, r1), (z - h + r2 * 1.1, d * .16 + r2 * .3, r2)): s.put(lathe([(0, -w * .56), (r * .5, -w * .56), (r * .55, -w * .53), (r * .8, -w * .53), (r, -w * .5), (r, w * .5), (r * .8, w * .53), (r * .55, w * .53), (r * .5, w * .56), (0, w * .56)], 20), mat, (u, zz, nn), ('n', -90))
            V, F = loft(np.stack([np.stack([np.full(14, u + x * w * .22), z + c[:, 1] + 0, c[:, 0] + .012 * (1 - x * x) + .004], -1) for x in np.linspace(-1, 1, 5)]), closed=False, caps=False); s.add(V, _flip(F), mat)
        if kind == 'block': s.put(box(w, h, d, .01), mat, (u, z - h / 2, d / 2)); s.put(box(w * .6, h * .55, .02, .006), mat, (u, z - h / 2, d + .008))
        if kind == 'step':
            for i in range(4): s.put(box(w * (1 + .12 * i), h / 4, d * (i + 1) / 4, .008), mat, (u, z - h + h / 4 * (i + .5), d * (i + 1) / 8))
        if kind == 'slab': s.add(*moved(extrude([(0, -h), (0, 0), (d, 0), (d, -h * .3)], -w / 2, w / 2, 'u'), (u, z, 0)), mat)
        return s
    def dentils(s, u0, u1, z, h=.10, w=.08, gap=.06, d=.08, mat='Trim', n=0.): k = max(1, int((u1 - u0 + gap) / (w + gap))); p = (u1 - u0 - w) / max(k - 1, 1); return s.put(box(w, h, d + .02, .004), mat, [(u0 + w / 2 + p * i, z + h / 2, n + d / 2 - .01) for i in range(k)])
    def _path(s, path, step=1.2):
        """(u0, u1, n) or a list of (u, n) points -> list of straight pieces (start, direction, length); long pieces are split on curved facades."""
        P = A([(path[0], path[2]), (path[1], path[2])]) if np.ndim(path[0]) == 0 else A(path)
        if s.F.R: Q = [P[0]]; [Q.extend(a + (b - a) * t for t in np.linspace(0, 1, max(1, round(abs(b[0] - a[0]) / step)) + 1)[1:]) for a, b in zip(P, P[1:])]; P = A(Q)
        return P, [(a, (b - a) / np.hypot(*(b - a)), np.hypot(*(b - a))) for a, b in zip(P, P[1:])]
    def _along(s, a, d): return s.at(a[0], 0, a[1], ('z', math.degrees(math.atan2(-d[1], d[0]))))
    def balustrade(s, path, z, h=.95, mat='Trim', spacing=.21, pier=.32, pier_every=2.4, r=.062):
        """Stone balustrade. path = (u0, u1, n of its centre line) or [(u, n), ...]. Piers at the ends and about every pier_every metres."""
        P, S = s._path(path, pier_every); hb, ht = h * .16, h * .13; hz = h - hb - ht; pr = A([(1.05, 0), (1.05, .06), (.62, .10), (.55, .14), (.95, .26), (1.08, .36), (.95, .48), (.55, .68), (.42, .80), (.50, .84), (.78, .87), (.80, .90), (.60, .92), (1.05, .94), (1.05, 1)]) * [r, hz]; bl = lathe(pr, 12)
        for a, d, L in S:
            with s._along(a, d):
                k = max(1, round(L / pier_every)); g = L / k; w = r * 3.6
                s.bar(0, z, L, z + hb, -w / 2, w / 2, mat, .01); s.run(0, L, z + h - ht, profile('string', ht, w * .22), mat, n=w / 2, ends=('open', 'open'), drip=0); s.bar(0, z + h - ht, L, z + h, -w * .7, w / 2 + .001, mat, .008)
                for i in range(k): m = max(1, round((g - pier) / spacing)); s.put(bl, mat, [(i * g + pier / 2 + (g - pier) * (j + .5) / m, z + hb, 0) for j in range(m)])
                for i in range(k + 1): s.put(box(pier, h + .02, pier, .01), mat, (i * g, z + h / 2 + .01, 0)); s.put(box(pier + .08, .06, pier + .08, .012), mat, (i * g, z + h + .05, 0)); s.put(box(pier * .6, h * .45, pier + .02, .005), mat, (i * g, z + h * .50, 0))
        return s
    def railing(s, path, z, h=1.0, pattern='pickets', mat='Iron', rail=(.045, .012), depth=.012, posts=1.6, post=.03, **kw):
        """Wrought iron from a 2D pattern. pattern = name in PATTERNS, or a function (module width, height) -> [(points, bar width)], or a dict(module=, strokes=, finials=[(x, z, kind)])."""
        P, S = s._path(path, posts or 1.2)
        for a, d, L in S:
            if L < .02: continue
            pt = pattern if isinstance(pattern, dict) else (PATTERNS[pattern] if isinstance(pattern, str) else pattern)(h=h, **kw); m = pt['module']; k = max(1, round(L / m)); sx = L / (k * m); parts = []
            for pts, w in pt['strokes']:
                q = A(pts) * [sx, 1]; parts.append(tube(np.c_[q, np.zeros(len(q))], w / 2, 6) if pt.get('round') else tube(np.c_[q, np.zeros(len(q))], 0, wh=(w, depth)))
            at = [(i * m * sx, z, 0) for i in range(k)]
            with s._along(a, d):
                if parts: s.put(merge(*parts), mat, at)
                for x, zz, kind in pt.get('finials', ()): s.put(FINIAL[kind](), mat, [(u + x * sx, zz + z, 0) for u, *_ in at] + ([(L, zz + z, 0)] if x == 0 else []))
                for zz in pt.get('rails', (.06, h)): s.put(box(L, rail[1], rail[0], .003), mat, (L / 2, z + zz, 0))
                if posts:
                    c = max(1, round(L / posts)); s.put(box(post, h + .02, post, .004), mat, [(L * i / c, z + h / 2, 0) for i in range(c + 1)])
        return s
    def balcony(s, u0, u1, z, d=.9, th=.14, mat='Trim', prof='string', brackets=3, bw=.18, bh=.42, kind='scroll', rail='iron', pattern='scroll', rail_h=1.0, iron='Iron', soffit=None, **kw):
        """Slab balcony, top at z. rail: iron, stone, solid or None."""
        s.run(u0 + .02, u1 - .02, z - th, profile(prof, th, .06), mat, n=d - .06, back=0, drip=.7); P = profile(prof, th, .06); a, b = P[0, 0], P[-1, 0]; s.sheet(u0 + .02, u1 - .02, z, d - .06, soffit or mat, True); s.sheet(u0 + .02, u1 - .02, z - th, d - .06, soffit or mat)
        us = np.linspace(u0 + bw, u1 - bw, brackets) if np.ndim(brackets) == 0 else brackets
        for u in us: s.bracket(u, z - th, bw, bh, d * .78, mat, kind)
        q = .05; path = [(u0 + q, 0), (u0 + q, d - q), (u1 - q, d - q), (u1 - q, 0)]
        if rail == 'iron': s.railing(path, z, rail_h, pattern, iron, **kw)
        if rail == 'stone': q = .16; s.balustrade([(u0 + q, .1), (u0 + q, d - q), (u1 - q, d - q), (u1 - q, .1)], z, rail_h, mat, **kw)
        if rail == 'solid':
            for x0, x1, n0, n1 in ((u0, u1, d - .10, d), (u0, u0 + .1, 0, d), (u1 - .1, u1, 0, d)): s.bar(x0, z, x1, z + rail_h, n0, n1, mat, .008)
        return s

    # ---------------------------------------------------------------- roofs (these take building coordinates x, y, z)
    def roof_plane(s, pts, mat='RoofGrey', seam=.6, seam_h=.035, seam_w=.018, cross=2.0, both=False):
        """One flat roof face from 3D points (x, y, z), with standing seams down the slope and staggered cross joints. seam=None leaves it plain."""
        P = A(pts); c = P.mean(0); n = np.zeros(3)
        for a, b in zip(P, np.roll(P, -1, 0)): n += np.cross(a - c, b - c)
        if n[2] < 0: P = P[::-1]; n = -n
        n /= np.linalg.norm(n) + EPS; dn = A([0, 0, -1]) + n * n[2]; dn = A([0, -1, 0]) - n * -n[1] if np.linalg.norm(dn) < 1e-3 else dn; dn /= np.linalg.norm(dn); ac = np.cross(n, dn); ac = -ac; q = np.c_[(P - c) @ -ac, (P - c) @ -dn]; t = tess(q); X, Y = -ac, -dn
        if np.cross(X, Y) @ n < 0: X = -X; q[:, 0] *= -1; t = tess(q)
        off = A([float(c @ X), float(c @ Y)]); s.xyz(P, [t], mat, [(q + off)[t]])
        if both: s.xyz(P - n * .02, [t[:, ::-1]], mat, [(q + off)[t[:, ::-1]]])
        if not seam: return s
        lo, hi = q.min(0), q.max(0); k = max(1, round((hi[0] - lo[0]) / seam)); g = (hi[0] - lo[0]) / k; at = lo[0] + g * np.arange(0, k + 1); at[0] += .01; at[-1] -= .01; B, O = [], []; V = []
        for a in at:
            r = []
            for p0, p1 in zip(q, np.roll(q, -1, 0)):
                if (p0[0] > a) != (p1[0] > a): r.append(p0[1] + (p1[1] - p0[1]) * (a - p0[0]) / (p1[0] - p0[0]))
            r.sort(); V += [(a, (r0 + r1) / 2, r1 - r0, seam_w, seam_h) for r0, r1 in zip(r[::2], r[1::2]) if r1 - r0 > .05]
        if cross:
            for i in range(k):
                a = lo[0] + g * (i + .5); y = lo[1] + cross * (.5 if i % 2 else 1.)
                while y < hi[1] - .1:
                    if inside([(a - g * .48, y), (a + g * .48, y)], q).all(): V.append((a, y, .014, g - seam_w, .006))
                    y += cross
        bx, bf = box(1, 1, 1); W = [];   # box axes: u = across, z = along the slope, n = up
        for a, y, l, w, h in V: v = bx * [w, l, h] + [a, y, h / 2 - .004]; W.append(c + v[:, :1] * X + v[:, 1:2] * Y + v[:, 2:] * n)
        if W: W = np.concatenate(W); f = bf[0]; s.xyz(W, [(f[None] + 8 * np.arange(len(V))[:, None, None]).reshape(-1, 4)], mat)
        return s
    def mansard(s, poly, z0, steps=((.0, 0.), (.9, 2.6), (1.5, 3.0)), mat='RoofGrey', seam=.6, edges=None, top='flat', cap_mat=None, hips=True):
        """Mansard round an outline (x, y). steps = [(inset, height)], first row at the eaves; several rows make a curved slope.
        edges = numbers of the edges that slope (others rise straight, for party walls). top: 'flat', None, or 'ridge' roll at the last break."""
        p = A(poly); p = p if area2(p) > 0 else p[::-1]; k = len(p); on = np.ones(k) if edges is None else np.isin(np.arange(k), list(edges)).astype(float); R = [np.c_[inset(p, i * on), np.full(k, z0 + h)] for i, h in steps]
        for a, b in zip(R, R[1:]):
            for i in range(k):
                j = (i + 1) % k; v = [a[i], a[j], b[j], b[i]]
                if on[i]: s.roof_plane(v, mat, seam)
                else: s.xyz(v, [[[0, 1, 2, 3]]], 'Wall')
        e = np.roll(p, -1, 0) - p; h_ = np.arctan2(e[:, 1], e[:, 0]); turn = (h_ - np.roll(h_, 1) + math.pi) % TAU - math.pi
        if hips:
            for i in range(k):
                if abs(turn[i]) > .3: s.F, f = WORLD(), s.F; s.add(*tube([(r[i][0], r[i][2] + .02, -r[i][1]) for r in R], .035, 8), mat); s.F = f
        T = R[-1]; s.F, f = WORLD(), s.F; ring = [(x, z + .02, -y) for x, y, z in T]; s.add(*tube(ring, .05, 8, closed=True), mat); s.F = f
        if top: t = tess(T[:, :2]); s.xyz(T, [t], cap_mat or mat)
        return s
    def hip_roof(s, poly, z0, pitch=28., mat='RoofGrey', seam=.6, gable_mat='Wall', over=0., ridge=True):
        """Hipped or gabled roof on a CONVEX outline (x, y); split L shapes into convex parts and let them overlap. pitch = degrees, or one per edge with None for a gable end."""
        p = A(poly); p = p if area2(p) > 0 else p[::-1]; k = len(p); pi = [pitch] * k if np.ndim(pitch) == 0 else list(pitch); t = A([0 if x is None else math.tan(math.radians(x)) for x in pi]); g = [x is None for x in pi]; p = inset(p, [-over] * k); e = np.roll(p, -1, 0) - p; e /= np.hypot(*e.T)[:, None]; nr = np.c_[-e[:, 1], e[:, 0]]; h = lambda i, x: t[i] * ((x - p[i]) @ nr[i]); sl = [i for i in range(k) if not g[i]]; edges = {}
        for i in sl:
            q = p.copy()
            for j in sl:
                if j == i or not len(q): continue
                d = [h(j, x) - h(i, x) for x in q]; o = []
                for a in range(len(q)):
                    b = (a + 1) % len(q)
                    if d[a] >= -1e-9: o.append(q[a])
                    if (d[a] > 1e-9 and d[b] < -1e-9) or (d[a] < -1e-9 and d[b] > 1e-9): o.append(q[a] + (q[b] - q[a]) * d[a] / (d[a] - d[b]))
                q = A(o)
            if len(q) > 2:
                Q = [(x[0], x[1], z0 + h(i, x)) for x in q]; s.roof_plane(Q, mat, seam)
                for a, b in zip(Q, Q[1:] + Q[:1]):
                    if min(a[2], b[2]) > z0 + .05 or abs(a[2] - b[2]) > .05: edges[tuple(sorted((tuple(np.round(a, 3)), tuple(np.round(b, 3)))))] = 1
        f, s.F = s.F, WORLD()
        for a, b in edges if ridge else (): 
            if np.linalg.norm(A(a) - b) > .1: s.add(*tube([(x, z + .015, -y) for x, y, z in (a, b)], .035, 8), mat)
        s.F = f
        for i in range(k):
            if g[i] and gable_mat:
                a, b = p[i], p[(i + 1) % k]; ts = {0., 1.}
                for j in sl:
                    for m in sl:
                        if j < m: d0, d1 = h(j, a) - h(m, a), h(j, b) - h(m, b); ts |= {d0 / (d0 - d1)} if d0 * d1 < 0 else set()
                pts = [(a + (b - a) * x) for x in sorted(ts)]; top = [(*x, z0 + min(h(j, x) for j in sl)) for x in pts]; V = A([(*a, z0), (*b, z0)] + top[::-1]); L = np.hypot(*(b - a)); t2 = tess(np.c_[(V[:, :2] - a) @ (b - a) / L, V[:, 2]]); s.xyz(V, [t2], gable_mat)
        return s
    def dome(s, x, y, z, r, h, kind='dome', sides=32, ribs=8, mat='RoofGrey', rib_r=.05, finial=.9, eaves=0., phase=0., seams=0):
        """Dome or turret cap at (x, y), base at z. kind: dome, bell, onion, cone, or a list of (radius, height). sides = 4 gives a pyramid, 8 an octagon; ribs sit on the corners when they divide sides."""
        t = np.linspace(0, 1, 18); P = {'dome': np.c_[np.cos(t * math.pi / 2), np.sin(t * math.pi / 2)], 'cone': A([(1, 0), (0, 1)]), 'bell': np.c_[(1 - t) ** 1.0 * .55 + .45 * np.cos(t * math.pi / 2) ** 3 - .0, t], 'onion': np.c_[np.interp(t, [0, .12, .3, .5, .7, .85, 1], [.86, .98, 1, .82, .42, .16, 0]), t]}[kind] * [r, h] if isinstance(kind, str) else A(kind); P[-1, 0] = max(P[-1, 0], .02)
        if eaves: P = np.r_[[(P[0, 0] + eaves, P[0, 1] - eaves * .35)], P]
        f, s.F = s.F, WORLD(); K_ = 360 / sides
        with s.at(x, z, -y, ('z', phase + (K_ / 2 if sides < 12 else 0))):
            V, F = lathe(P, sides); R = max(P[:, 0]); l = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; k = len(P); i, j = F[0][:, 0] // k, F[0][:, 0] % k; w = R * TAU / sides; uv = np.stack([np.stack([i * w, l[j]], -1), np.stack([(i + 1) * w, l[j]], -1), np.stack([(i + 1) * w, l[j + 1]], -1), np.stack([i * w, l[j + 1]], -1)], 1); s.add(V, F, mat, [uv])
            for cnt, rr in ((ribs, rib_r), (seams, .014)):
                for i in range(cnt): a = TAU * i / cnt; s.add(*tube(np.c_[P[:, 0] * math.sin(a), P[:, 1] + rr * .2, P[:, 0] * math.cos(a)], rr, 6), mat)
            zt = P[-1, 1]
            if finial: q = finial; s.put(lathe([(.16 * q, 0), (.17 * q, .05 * q), (.07 * q, .10 * q), (.05 * q, .22 * q), (.13 * q, .32 * q), (.15 * q, .40 * q), (.12 * q, .48 * q), (.04 * q, .56 * q), (.025 * q, .75 * q), (.045 * q, .79 * q), (.02 * q, .84 * q), (.004, q)], 14), mat, (0, zt - .04 * q, 0))
        s.F = f; return s
    def dormer(s, u, z, w=1.0, h=1.5, depth=1.6, n=-.25, style='gable', rise=None, mat='Trim', roof='RoofGrey', win=None, border=.16, op=None):
        """Dormer in the current facade frame: front at n, body running back `depth` into the roof. style: gable, segment, round, flat, hip. w x h = window size. win = dict of window() options."""
        a = w / 2 + border; r = rise if rise is not None else {'gable': w * .38, 'segment': w * .22, 'round': a, 'flat': .06, 'hip': .05}[style]; H = h + border * .9; e = .09
        top = {'gable': lambda x, y: A([(u + x, z + H), (u, z + H + y), (u - x, z + H)]), 'flat': lambda x, y: A([(u + x, z + H + .02), (u - x, z + H + .06)]), 'hip': lambda x, y: A([(u + x, z + H), (u - x, z + H)])}.get(style, lambda x, y: arc_path(u, z + H, 2 * x, y, 18)); T = top(a, r)
        o = op or (Op(u, z + .06, w, h - .06, 'arch', reveal=.14) if style == 'round' else Op(u, z + .06, w, h - .06, reveal=.14)); front = np.r_[[(u - a, z), (u + a, z)], T]
        with s.at(0, 0, n):
            s.wall(front, [o], mat); s.window(o, **{**dict(leaves=2, bars=(1, 2), curtain='none', depth=.8), **(win or {})}); s.surround(o, .09, .035, mat); s.run(u - a - .04, u + a + .04, z - .05, profile('sill', .07, .09), mat, drip=0); V = A([(u - a, z, 0), (u - a, z + H, 0), (u - a, z + H, -depth), (u - a, z, -depth)]); s.add(V, [[[0, 1, 2, 3]]], roof); s.add(V + [2 * a, 0, 0], [[[3, 2, 1, 0]]], roof)
            if style == 'hip':
                P = A([(u - a - e, z + H, e), (u + a + e, z + H, e), (u + a + e, z + H, -depth), (u - a - e, z + H, -depth), (u, z + H + w * .45, -a), (u, z + H + w * .45, -depth)]); s.add(P, [[[0, 1, 4]], [[1, 2, 5, 4], [3, 0, 4, 5]]], roof); s.add(P[:4], [[[3, 2, 1, 0]]], 'Timber'); s.run(u - a - e, u + a + e, z + H - .06, profile('flat', .07, .02), 'Timber', n=e, drip=0, back=-depth)
            else:
                Q = top(a + e, r + e * (.7 if style != 'gable' else r / a + .35)); k = len(Q); lo = np.c_[Q[:, 0], Q[:, 1] - .035]; ring = np.r_[Q, lo[::-1]]; s.add(*extrude(ring, -depth, e, 'n'), roof)
                s.sweep(T if style != 'flat' else T, [(-.05, 0), (-.05, .05), (.0, .06), (.03, .085), (.055, .085), (.055, 0)], mat)
                if style in ('gable', 'segment'): s.run(u - a, u + a, z + H - .06, profile('string', .08, .05), mat, drip=0)
        return s

    # ---------------------------------------------------------------- eaves, gutters, pipes, chimneys, fittings
    def eaves(s, u0, u1, z, d=.8, mat='Timber', rafter=.7, fascia=.16, soffit=True, rw=.09, rh=.13):
        """Projecting timber eaves: soffit boards, rafter ends every `rafter` metres and a fascia; underside at z."""
        if soffit: s.sheet(u0, u1, z + rh, d, mat)
        if rafter: k = max(1, round((u1 - u0) / rafter)); P = [(0, z), (d * .80, z), (d * .93, z + rh * .55), (d * .95, z + rh), (0, z + rh)]; s.put(extrude(P, -rw / 2, rw / 2, 'u'), mat, [(u0 + (u1 - u0) * (i + .5) / k, 0, 0) for i in range(k)])
        return s.bar(u0, z + rh - .02, u1, z + rh - .02 + fascia, d - .025, d, mat, .004)
    def gutter(s, u0, u1, z, n, r=.075, mat='Zinc', ends=('cut', 'cut'), brackets=.8):
        """Half-round gutter, rim at z, back edge at n."""
        a = np.radians(np.linspace(180, 360, 11)); o = np.c_[n + r + r * np.cos(a), r * np.sin(a)]; i = np.c_[n + r + (r - .004) * np.cos(a), (r - .004) * np.sin(a)]; P = np.r_[o, [(n + 2 * r + .008, .006), (n + 2 * r - .004, .010)], i[::-1]]
        s.run(u0, u1, z, P, mat, ends=ends, drip=0)
        for u, e in ((u0, ends[0]), (u1, ends[1])):
            if e == 'cut': s.add(*moved(extrude(o, -.002, .002, 'u'), (u, z, 0)), mat)
        if brackets: q = np.c_[n + r + (r + .004) * np.cos(a), (r + .004) * np.sin(a)]; b = tube(np.c_[np.zeros(11), q[:, 1], q[:, 0]], 0, wh=(.025, .005), up=(1, 0, 0)); k = max(1, round((u1 - u0) / brackets)); s.put(b, mat, [(u0 + (u1 - u0) * (i + .5) / k, z, 0) for i in range(k)])
        return s
    def downpipe(s, u, z0, z1, n=.10, r=.05, mat='Zinc', top=None, clips=1.8, shoe=True):
        """Pipe from z1 down to z0; top = (u, z, n) of the gutter outlet it bends up to; shoe = kicked-out foot."""
        P = [(u, z1, n), (u, z0 + .15, n)]
        if top is not None: t = A(top); P = [t, t - [0, .10, 0], (u, z1 + .06, n)] + P[1:]
        if shoe: P = P[:-1] + [(u, z0 + .22, n), (u, z0 + .10, n + .12)]
        Q = [A(P[0])]
        for a, b, c in zip(P, P[1:], P[2:]):
            a, b, c = A(a), A(b), A(c); l = min(.09, np.linalg.norm(b - a) * .45, np.linalg.norm(c - b) * .45); p, q = b + (a - b) / np.linalg.norm(a - b) * l, b + (c - b) / np.linalg.norm(c - b) * l; Q += [p * (1 - t) ** 2 + 2 * b * t * (1 - t) + q * t * t for t in np.linspace(0, 1, 5)]
        s.add(*tube(Q + [A(P[-1])], r, 14, up=(1, 0, 0)), mat); k = max(2, round((z1 - z0) / clips)); zs = np.linspace(z0 + .5, z1 - .3, k); s.put(merge(lathe([(r, -.02), (r + .008, -.02), (r + .008, .02), (r, .02)], 14), moved(box(.02, .02, n, 0), (0, 0, -n / 2))), mat, [(u, z, n) for z in zs])
        s.put(lathe([(r, -.03), (r + .01, -.03), (r + .01, .03), (r, .03)], 14), mat, [(u, z, n) for z in np.arange(z0 + 1.1, z1 - .5, 2.0)]); s._drip(u - .12, u + .12, z0 + .6, .6, .4) if s.rng.random() < .5 else None; return s
    def cable(s, pts, r=.008, sag=.03, mat='Cable'):
        """Loose cable through 3D points; sag as a share of each span."""
        P = [A(pts[0])]
        for a, b in zip(pts, pts[1:]): a, b = A(a), A(b); L = np.linalg.norm(b - a); P += [a + (b - a) * t - [0, 4 * sag * L * t * (1 - t), 0] for t in np.linspace(0, 1, 9)[1:]]
        return s.add(*tube(P, r, 5), mat)
    def chimney(s, x, y, z0, z1, w=.6, d=.45, mat='Brick', pots=2, turn=0., cap='Concrete'):
        """Brick stack at (x, y) in building coordinates, with corbelled head, mortar cap and pots."""
        f, s.F = s.F, WORLD()
        with s.at(x, 0, -y, ('z', turn)):
            s.put(box(w, z1 - z0, d, .004), mat, (0, (z0 + z1) / 2, 0)); c = .075
            for i, e in enumerate((.03, .06, .03)): s.put(box(w + 2 * e, c - .004, d + 2 * e, .004), mat, (0, z1 - .28 + i * c, 0))
            s.put(box(w + .10, .06, d + .10, .02), cap, (0, z1 + .03, 0)); s.put(lathe([(.11, 0), (.12, .04), (.09, .06), (.08, .30), (.10, .32), (.10, .36), (.075, .36), (.07, .1)], 14), mat, [((i + .5 - pots / 2) * w / max(pots, 1), z1 + .05, 0) for i in range(pots)]) if pots else None
        s.F = f; return s
    def ac_unit(s, u, z, n=0., w=.80, h=.55, d=.28, mat='ACWhite', pipe=None):
        """Air conditioner on brackets, bottom at z. pipe = (u, z) where the hose enters the wall."""
        c = n + .10 + d / 2; s.put(box(w, h, d, .02), mat, (u, z + h / 2, c)); f = n + .10 + d; r = h * .40; x = u - w * .14; s.put(lathe([(r, .002), (0, .002)], 28), 'Dark', (x, z + h / 2, f), ('u', 90)); g = [tube(np.c_[circle(0, 0, r * q, 28), np.zeros(28)], .003, 4, closed=True) for q in np.linspace(.15, 1, 8)] + [moved(box(2 * r, .006, .006), (0, 0, 0), ('n', a)) for a in (0, 45, 90, 135)]; s.put(merge(*g), mat, (x, z + h / 2, f + .012))
        s.put(box(.05, .035, d + .16, 0), 'Zinc', [(u - w * .32, z - .02, n + (d + .16) / 2), (u + w * .32, z - .02, n + (d + .16) / 2)]); s.put(box(.03, .25, .03, 0), 'Zinc', [(u - w * .32, z - .14, n + .015), (u + w * .32, z - .14, n + .015)]); p = pipe or (u + w * .5 + .25, z + h + .1); a = A([u + w / 2, z + h * .3, c]); q = A([p[0], p[1], n + .01])
        s.add(*tube([a, a + [.06, .02, 0], A([p[0], a[1] + .1, n + .06]), A([p[0], p[1] - .1, n + .05]), q], .022, 7), 'ACWhite'); s.cable([(u + w * .3, z, c), (u + w * .3, z - .5, n + .03), (u + w * .28, z - 1.1, n + .02)], .006, 0, 'ACWhite'); s._drip(u + w * .2, u + w * .4, z - 1.0, 1.2, .7); return s
    def vent(s, u, z, w=.25, h=.18, mat='Zinc', n=0.): s.sweep(rect(u - w / 2, z, u + w / 2, z + h), [(-.015, n), (-.015, n + .018), (.01, n + .018), (.01, n)], mat, closed=True); s.put(moved(box(w - .02, .003, .025), rot=('u', 35)), mat, [(u, z + zz, n + .008) for zz in np.arange(.02, h - .01, .022)]); return s.plate(rect(u - w / 2, z, u + w / 2, z + h), n - .002, n + .001, 'Dark')

    # ---------------------------------------------------------------- shop fronts (blank signs only)
    def shopfront(s, op, bays=3, door=None, riser=.35, transom=None, mat='ShopFrame', glass='Glass', post=.06, depth=3., lit=False, riser_mat=None, n=None):
        """Glazed shop front filling an Op. door = number of the bay that holds a glass door; transom = height above the floor."""
        nb = -op.reveal; nf = nb + .08 if n is None else n; a, b = op.poly.min(0), op.poly.max(0); s.sweep(op.poly, [(-post, nb), (-post, nf), (.003, nf)], mat, closed=True); us = np.linspace(a[0] + post, b[0] - post, bays + 1); zt = a[1] + transom if transom else b[1] - post
        for i in range(1, bays): s.bar(us[i] - post / 2, a[1], us[i] + post / 2, b[1], nb, nf, mat)
        if transom: s.bar(a[0], zt - .03, b[0], zt + .03, nb, nf + .01, mat)
        for i in range(bays):
            u0, u1 = us[i] + post / 2, us[i + 1] - post / 2
            if transom: s._pane(rect(u0, zt + .03, u1, b[1] - post), nf - .03, glass)
            if i == door: s.sweep(rect(u0, a[1] + .01, u1, zt - .035), [(-.05, nf - .045), (-.05, nf + .005), (0, nf + .005)], mat, closed=True); s._pane(rect(u0 + .05, a[1] + .06, u1 - .05, zt - .08), nf - .02, glass); s.tube([(u1 - .11, a[1] + .85, nf + .05), (u1 - .11, a[1] + 1.35, nf + .05)], .014, 'Steel'); continue
            z = a[1] + post
            if riser: s.bar(u0, z, u1, a[1] + riser, nb + .01, nf - .015, riser_mat or mat); z = a[1] + riser; s.bar(u0, z, u1, z + .04, nb, nf + .01, mat); z += .04
            s._pane(rect(u0, z, u1, zt - (.03 if transom else 0)), nf - .03, glass)
        q = rect(a[0], a[1], b[0], b[1]); s.room(Op(0, 0, 0, 0, pts=q), lit, depth, 'none', nb); s.bar(a[0] + .1, a[1], b[0] - .1, a[1] + .45, nb - .75, nb - .15, 'Room', .01); return s
    def sign_band(s, u0, u1, z0, z1, d=.12, mat='Sign', edge='ShopFrame', n=0.): s.bar(u0, z0, u1, z1, n, n + d, edge, .006); s.bar(u0 + .03, z0 + .03, u1 - .03, z1 - .03, n + d - .01, n + d + .006, mat, .003); s._drip(u0, u1, z0, .5, .3); return s
    def awning(s, u0, u1, z, drop=.5, proj=1.1, valance=.22, mat='Awning', n=0., scallop=0., arms=True):
        """Fabric awning from the wall at height z, falling by drop over proj, with a hanging valance (scallop = wave depth)."""
        k = max(8, int((u1 - u0) / .12)); u = np.linspace(u0, u1, k + 1); t = np.linspace(0, 1, 7); bay = np.sin((u - u0) / (u1 - u0) * math.pi * max(1, round((u1 - u0) / 1.4))) ** 2; Z = z - drop * t[:, None] - .035 * np.sin(t * math.pi)[:, None] * (.4 + bay[None]); R = np.stack([np.broadcast_to(u, Z.shape), Z, np.broadcast_to(n + .05 + proj * t[:, None], Z.shape)], -1); V, F = loft(R[::-1], closed=False, caps=False); s.add(V, F, mat)
        zb = z - drop - valance + scallop * np.abs(np.sin((u - u0) / .24 * math.pi)); w = .012 * np.sin(u * 9); R = np.stack([np.c_[u, zb, n + .05 + proj + w], np.c_[u, np.full(k + 1, z - drop), np.full(k + 1, n + .05 + proj)]]); V, F = loft(R, closed=False, caps=False); s.add(V, F, mat); s.tube([(u0, z - drop, n + .045 + proj), (u1, z - drop, n + .045 + proj)], .018, 'Zinc'); s.bar(u0, z - .06, u1, z + .06, n, n + .12, 'Zinc', .02)
        if arms:
            for x in (u0 + .15, u1 - .15): s.tube([(x, z - .35, n + .02), (x, z - drop - .02, n + proj)], .013, 'Zinc')
        return s
    def roller_shutter(s, u0, u1, z0, z1, n=0., closed=1., mat='Shutter', pitch=.075, case=.24, case_d=.22):
        """Roller shutter with side guides and box, bottom edge down to 1 - closed of the height."""
        zc = z1 - case; zb = z0 + (zc - z0) * (1 - closed); k = max(1, int((zc - zb) / pitch)); t = np.linspace(0, 1, 6); P = np.concatenate([np.c_[n + .012 * np.sin(t * math.pi) ** .6 + .004, zb + pitch * (i + t * .92)] for i in range(k)])
        if closed > 0: s.run(u0 + .03, u1 - .03, 0, np.r_[P, [(n, zc)]], mat, ends=('open', 'open'), drip=0); s.bar(u0 + .03, zb - .02, u1 - .03, zb + .04, n, n + .025, mat)
        for a in (u0, u1 - .06): s.bar(a, z0, a + .06, zc, n - .01, n + .04, mat)
        return s.bar(u0, zc, u1, z1, n - .01, n + case_d, mat, .02) if case else s

    # ---------------------------------------------------------------- small carved pieces
    def rosette(s, u, z, r=.2, n=0., petals=8, mat='Trim'):
        s.put(lathe([(0, 0), (r, 0), (r, .02), (r * .9, .035), (r * .82, .015), (0, .015)], 32), mat, (u, z, n), ('u', 90)); p = lathe([(0, -.5), (.5, -.2), (.55, .1), (.3, .4), (0, .5)], 10)
        for i in range(petals): a = TAU * i / petals; s.put(p, mat, (u + r * .46 * math.sin(a), z + r * .46 * math.cos(a), n + .018), ('n', -math.degrees(a)), (r * .32, r * .62, r * .16))
        return s.put(lathe([(0, -1), (.7, -.7), (1, 0), (.7, .7), (0, 1)], 14), mat, (u, z, n + .02), None, (r * .2, r * .2, r * .2))
    def garland(s, u0, u1, z, sag=.25, r=.05, mat='Trim', n=0., drops=True):
        """Hanging swag of leaves and fruit between two points."""
        L = u1 - u0; k = max(8, int(L / (r * .55))); t = np.linspace(0, 1, k); c = np.c_[u0 + L * t, z - sag * 4 * t * (1 - t), np.full(k, n + r * .5)]; g = r * (.55 + .75 * np.sin(t * math.pi)); b = lathe([(0, -1), (.75, -.65), (1, 0), (.75, .65), (0, 1)], 8)
        for i in range(k):
            for j in (-1, 0, 1): s.put(b, mat, c[i] + [0, j * g[i] * .75, (.35 - .35 * abs(j)) * g[i] + s.rng.uniform(-.004, .004)], None, g[i] * s.rng.uniform(.48, .66))
        if drops:
            for u in (u0, u1): s.put(b, mat, [(u + s.rng.uniform(-.2, .2) * r, z - r * .8 * i, n + r * .35) for i in range(6)], None, r * .55)
        return s
    def cartouche(s, u, z, w=.5, h=.7, d=.08, mat='Trim', n=0.):
        V, F = lathe([(0, 0), (1, 0), (1, .55), (.88, .9), (.74, .55), (.70, .45), (.45, .8), (0, .95)], 32); s.put((V, F), mat, (u, z, n), ('u', 90), (w * .40, d, h * .42))
        for sx in (-1, 1):
            for sz in (-1, 1): a = np.linspace(0, TAU * 1.4, 26); q = w * .17 * (1 - a / a[-1] * .75); P = np.c_[u + sx * (w * .36 + q * np.cos(a)), z + sz * (h * .36 + q * np.sin(a)), n + .02 + .02 * a / a[-1]]; s.add(*tube(P, np.linspace(d * .32, d * .14, 26), 6), mat)
        return s

# =================================================================== 7. relief patterns, ironwork patterns
def blocks(u0, u1, z0, z1, course=.4, length=.9, joint=.018, h=.022, stagger=True):
    """Rustication as input for wall(raised=...): courses of raised stones. length=None gives plain horizontal bands."""
    R = []; k = max(1, round((z1 - z0) / course)); c = (z1 - z0) / k
    for i in range(k):
        a, b = z0 + c * i + joint / 2, z0 + c * (i + 1) - joint / 2
        if not length: R.append((rect(u0, a, u1, b), h)); continue
        m = max(1, round((u1 - u0) / length)); g = (u1 - u0) / m; x = [u0] + [u0 + g * (j + (.5 if stagger and i % 2 else 0)) for j in range(0 if stagger and i % 2 else 1, m)] + [u1]
        for p, q in zip(x, x[1:]): R.append((rect(p + (joint / 2 if p > u0 else 0), a, q - (joint / 2 if q < u1 else 0), b), h))
    return R
def voussoirs(op, length=.4, count=9, joint=.018, h=.022, key=.10):
    """Wedge stones over an opening, to append after blocks(): clears the wall round the head and raises the stones. key = extra length of the keystone."""
    u, w = op.u, op.w; R = []
    if op.head == 'flat': c = A([u, op.z + op.h - w * .9]); a = math.atan2(w / 2, w * .9); an = np.linspace(-a, a, count + 1); base = lambda t: A([c[0] + math.tan(t) * w * .9, op.z + op.h]); out = lambda t, l: A([c[0] + math.tan(t) * (w * .9 + l), op.z + op.h + l])
    else: r0 = (w * w / 4 + op.rise ** 2) / (2 * op.rise); c = A([u, op.z + op.h - r0]); a = math.pi / 2 if op.rise >= w / 2 - 1e-6 else math.asin(w / 2 / r0); an = np.linspace(-a, a, count + 1); base = lambda t: c + A([math.sin(t), math.cos(t)]) * (r0 - .004); out = lambda t, l: c + A([math.sin(t), math.cos(t)]) * (r0 + l)
    R.append((A([out(t, length + joint) for t in np.linspace(a, -a, 24)] + [base(-a), base(a)]) if op.head != 'flat' else A([base(-a), base(a), out(a, length + joint), out(-a, length + joint)]), 0.))
    for i in range(count):
        e = joint / 2 / (length + w / 2); t0, t1 = an[i] + e, an[i + 1] - e; l = length + (key if i == count // 2 else 0); ts = np.linspace(t0, t1, 4); R.append((A([base(t) for t in ts] + [out(t, l) for t in ts[::-1]]), h + (.02 if i == count // 2 and key else 0)))
    return R
def spiral(x, z, r0, r1, a0, turns, k=22): a = np.radians(a0) + np.linspace(0, TAU * turns, k); r = np.linspace(r0, r1, k); return np.c_[x + r * np.cos(a), z + r * np.sin(a)]
def scroll_c(x, z, h, w, side=1, turns=1.1):
    """C-scroll of height h whose back lies at x; side = 1 opens towards +x."""
    r = h * .2; a = np.linspace(0, TAU * turns, 20); q = r * (1 - a / a[-1] * .72); t = np.c_[(r - q * np.cos(a)) , q * np.sin(a)]; up = np.c_[side * t[:, 0], h / 2 - r + t[:, 1]]; return (np.r_[(up * [1, -1])[::-1], up] + [x, z], w)
def _pickets(h, gap=.12, w=.016, knob='ball', top=.10): return dict(module=gap, strokes=[([(gap / 2, .02), (gap / 2, h + top)], w)], rails=(.12, h - .02), finials=[(gap / 2, h + top, knob)] if knob else [], round=True)
def _scroll(h, w=.42, b=.014):
    m = w / 2; H = h - .12; S = [([(0, .06), (0, h)], b), ([(m, .06), (m, h)], b)]
    for x, sd in ((0, 1), (w, -1)): S += [scroll_c(x + sd * .008, .06 + H * .27, H * .50, b, sd), scroll_c(x + sd * .008, .06 + H * .76, H * .44, b, sd)]
    return dict(module=w, strokes=S + [(circle(m, .06 + H * .52, .045, 14), b)], rails=(.06, h - .06, h))
def _hearts(h, w=.30, b=.014): c = w / 2; r = w * .21; S = [([(0, .06), (0, h)], b)]; S += [(np.r_[[(c, .16)], np.c_[c + sg * w * .40 * np.sin(np.linspace(.2, 2.2, 12)), .16 + (h * .55) * np.linspace(.08, .92, 12)], spiral(c + sg * r, h * .55 + .13, r, r * .3, 0 if sg > 0 else 180, .8 * sg, 16)], b) for sg in (-1, 1)]; return dict(module=w, strokes=S + [([(c, .06), (c, .30)], b), (circle(c, h - .12, .05, 14), b)], rails=(.06, h - .06, h))
def _diamond(h, w=.5, b=.016): return dict(module=w, strokes=[([(0, .06), (0, h)], b), ([(0, .06), (w, h)], b), ([(w, .06), (0, h)], b), (circle(w / 2, h / 2 + .03, w * .18, 18), b)], rails=(.06, h))
def _deco(h, w=.6, b=.02): return dict(module=w, strokes=[([(0, .06), (0, h)], b)] + [([(w * f, .06), (w * f, h * g), (w * (1 - f), h * g), (w * (1 - f), .06)], b) for f, g in ((.14, .86), (.28, .66), (.42, .46))], rails=(.06, h * .93, h))
def _bars(h, gap=.8, n=4, b=.02): return dict(module=gap, strokes=[([(0, .06 + (h - .06) * i / n), (gap, .06 + (h - .06) * i / n)], b) for i in range(n)], rails=(h,), round=True)
PATTERNS = dict(pickets=_pickets, scroll=_scroll, hearts=_hearts, diamond=_diamond, deco=_deco, bars=_bars)
FINIAL = dict(ball=lambda: lathe([(.010, -.03), (.022, -.025), (.022, -.01), (.012, 0), (.026, .02), (.030, .035), (.024, .052), (0, .062)], 10), spear=lambda: lathe([(.010, -.03), (.022, -.02), (.012, 0), (.026, .03), (.018, .08), (0, .14)], 8), bud=lambda: lathe([(.018, -.06), (.030, -.05), (.018, -.02), (.034, .02), (.036, .05), (.020, .085), (.024, .10), (0, .13)], 10))

# =================================================================== 8. weathering atlas
def _samp(T, a, b, sx, sy=None, ox=0., oy=0.):
    """Bilinear, repeating look-up of tile T (row 0 = bottom) at metre coordinates a (columns) x b (rows)."""
    n = T.shape[0]; m = T.shape[1]; x = ((a + ox) / sx * m) % m; y = ((b + oy) / (sy or sx) * n) % n; i, j = x.astype(int) % m, y.astype(int) % n; f = (x - np.floor(x)).astype(np.float32); g = (y - np.floor(y)).astype(np.float32); i2, j2 = (i + 1) % m, (j + 1) % n
    if T.ndim == 3: f = f[:, None]; g = g[:, None, None]
    else: g = g[:, None]
    R = T[j][:, i] * (1 - f) + T[j][:, i2] * f if len(a) < 4 * m else None
    if R is None: R = T[j][:, i] * (1 - f) + T[j][:, i2] * f
    return R * (1 - g) + (T[j2][:, i] * (1 - f) + T[j2][:, i2] * f) * g
def _mip(a, ppt):
    k = 1
    while ppt >= 2 * k: k *= 2
    n = a.shape[0] // k; return a if k == 1 else a.reshape(n, k, n, k, -1).mean((1, 3)).squeeze()
_NZ = {}
def _nz(key, *arg, **kw):
    if key not in _NZ: _NZ[key] = fnoise(*arg, **kw)
    return _NZ[key]
def _paint(d, fr, a0, b0, W, H, ppm, seed, name='Wall'):
    """One facade of one finish: colour (sRGB) and normal, row 0 at the bottom."""
    MK = [k for k in fr.marks if k[7] in (None, name)]; q = d['bake']; tex = d['tex']; a = (a0 + (np.arange(W) + .5) / ppm).astype(np.float32); b = (b0 + (np.arange(H) + .5) / ppm).astype(np.float32); tile = lambda t, k: _mip(lin(_raw(_file(t, k))).astype(np.float32) if k == 'color' else _raw(_file(t, k)), 2048 / TILE[t] / ppm); look = lambda t, k: _samp(tile(t, k), a, b, TILE[t]); o = lambda k: (seed * 7.31 + k * 3.77) % 50
    C = look(tex, 'color') * _factor(tex, d['tint']).astype(np.float32); m1 = _samp(_nz('m1', 1024, 2.6, 1, 60, 301), a, b, 11., ox=o(1)); m2 = _samp(_nz('m2', 1024, 2.2, 1, 200, 302), a, b, 5.3, ox=o(2), oy=o(3)); C *= (1 + q['macro'] * (.055 * m1 + .035 * m2))[..., None]; C *= 1 + q['macro'] * m1[..., None] * np.array([.012, 0, -.02], np.float32)
    h = None; br = None; nm = look(tex, 'normal') if q['normal'] else None; AA = a[None]; BB = b[:, None]; Lin = lambda c: lin(c).astype(np.float32)
    def zone(u, z, w, hh, soft=.05): return np.clip(np.minimum((w / 2 - np.abs(AA - u)), (hh / 2 - np.abs(BB - z - hh / 2))) / soft + .5, 0, 1)
    ell = lambda u, z, w, hh: np.sqrt(((AA - u) / (w / 2)) ** 2 + ((BB - z - hh / 2) / (hh / 2)) ** 2); r = np.random.default_rng(seed)
    P = [(k[1], k[2], k[3], k[4], k[5], k[6]) for k in MK if k[0] == 'patch']
    for _ in range(int(q['patches'] * W * H / ppm ** 2 / 100 + r.random())): P.append((r.uniform(a[0], a[-1]), r.uniform(max(b[0], 0), b[-1]), r.uniform(.4, 1.8), r.uniform(.3, 1.4), None, r.uniform(.4, .9)))
    for u, z, w, hh, col, k in P:
        g = np.clip(zone(u, z, w, hh, .10) + .16 * m2 - .1, 0, 1); g = smooth(g, .35, .55) * k; t = Lin(col) if col else C[::16, ::16].mean((0, 1)) * r.uniform(.86, 1.16) * (1 + r.uniform(-.05, .05) * np.array([1, 0, -1], np.float32)); C = C * (1 - g[..., None]) + (t * (1 + .04 * m2))[..., None if np.ndim(m2) < 2 else slice(None)] * g[..., None] if False else C * (1 - g[..., None]) + (t[None, None] * (1 + .04 * m2)[..., None]) * g[..., None]
    fl = [k for k in MK if k[0] in ('flake', 'brick')]
    if q['flake'] or fl:
        f = _samp(_nz('f', 2048, 3.0, 2, 500, 303), a, b, 6.7, ox=o(4), oy=o(5)) + .28 * _samp(_nz('f2', 1024, 2.4, 6, 400, 304), a, b, 2.9, ox=o(6)); th = np.quantile(f[::7, ::7], 1 - min(q['flake'], .9)) if q['flake'] else 9.; f = f + .55 * np.exp(-np.maximum(BB, 0) / .7) * (b0 < 1)
        for u0, u1, z, l, k in fr.drips:
            if k > .5: f = f + .5 * zone((u0 + u1) / 2, z - .7, u1 - u0 + .1, .7, .3)
        for k in fl: f = np.maximum(f, th + (1.2 - ell(*k[1:5])) + .5 * f)
        u_ = smooth(f - th, 0, .035); t2 = np.quantile(f[::7, ::7], 1 - max(q['flake'] * q['brick'], 1e-4)) if q['flake'] and q['brick'] else 99.; g = f - max(t2, th + .15)
        for k in fl:
            if k[0] == 'brick': g = np.maximum(g, .75 - ell(*k[1:5]) + .38 * f)
        br = smooth(g, 0, .06); und = look('render_coarse', 'color') * _factor('render_coarse', q['under']).astype(np.float32) * (1 + .10 * m2)[..., None]; rim = np.exp(-((f - th + .03) / .03) ** 2) * (1 - u_); sh = np.exp(-((f - th - .05) / .03) ** 2)
        C = C * (1 + .12 * rim)[..., None]; C = C * (1 - u_[..., None]) + und * (1 - .30 * sh)[..., None] * u_[..., None]; C = C * (1 - br[..., None]) + look('brick', 'color') * br[..., None]; h = -.007 * u_ - .008 * br
        if nm is not None: nm = nm * (1 - u_[..., None]) + look('render_coarse', 'normal') * u_[..., None]; nm = nm * (1 - br[..., None]) + look('brick', 'normal') * br[..., None]
    if q['crack']:
        c = _samp(_nz('c', 2048, 2.75, 2, 400, 305), a, b, 9.1, ox=o(7), oy=o(8)); g = np.hypot(np.gradient(c, axis=0), np.gradient(c, axis=1)) + 1e-4; seg = _samp(_nz('sg', 1024, 2.2, 2, 90, 306), a, b, 6.1, ox=o(14)); k = np.clip(1.0 - np.abs(c - .3) / g * .8, 0, 1) * smooth(m1 + 1.1 * seg, 2.6 - 2.6 * q['crack'], 3.1 - 2.6 * q['crack']); C *= (1 - .45 * k)[..., None]; h = (0 if h is None else h) - .002 * k
    D = np.zeros((H, W), np.float32); soot, st = _mip(_raw(_file_mask('soot')), 2048 / 7 / ppm)[..., 0], _raw(_file_mask('streaks'))[..., 0][::4]
    D += q['soot'] * (.12 + .85 * _samp(soot, a, b, 7.3, ox=o(9), oy=o(10)) ** 1.3)
    if q['plinth'] and b0 < q['plinth']: t = np.clip((q['plinth'] * (1 + .25 * m2) - BB) / q['plinth'], 0, 1); D = 1 - (1 - D) * (1 - q['damp'] * t ** 1.3)
    s1 = _samp(st, a, b[:1] * 0, 1.7, 9., ox=o(11))[0]; s1 = np.clip(s1 * 1.6, 0, 1)
    if q['streaks']:
        for u0, u1, z, l, k in fr.drips:
            i0, i1 = np.searchsorted(a, [u0 - .06, u1 + .06]); j0, j1 = np.searchsorted(b, [z - 2.6 * l, z + .01])
            if i1 - i0 < 2 or j1 - j0 < 2: continue
            x = a[i0:i1]; t = (z - b[j0:j1])[:, None]; c = np.clip(1.3 * _samp(st, x, b[j0:j1], 1.3, 14., ox=o(12) + z, oy=o(13)) + 1.1 * _samp(st, x, b[j0:j1], 6.5, 30., ox=o(15) + z), 0, 1); end = np.exp(-np.minimum(np.abs(x - u0), np.abs(x - u1)) / .07); w = np.clip(np.minimum(x - u0, u1 - x) / .05 + 1, 0, 1); ll = l * (.45 + 1.3 * s1[i0:i1]); I = k * q['streaks'] * w * (np.exp(-1.9 * t / ll) * np.clip(.16 + .85 * c + .5 * end * (.4 + c), 0, 1) + .30 * np.exp(-t / .07)); D[j0:j1, i0:i1] = 1 - (1 - D[j0:j1, i0:i1]) * (1 - np.clip(I, 0, .92))
    for k in MK:
        if k[0] == 'stain': D = 1 - (1 - D) * (1 - k[6] * .8 * smooth(1.15 - ell(*k[1:5]) + .22 * m2, 0, .7))
        if k[0] == 'clean': D *= 1 - k[6] * smooth(1.1 - ell(*k[1:5]) + .15 * m2, 0, .4)
    dc = Lin(q['dirt']); D = np.clip(D, 0, .95)[..., None]; C = C * (1 - D) + C * dc * 1.9 * D * .75 + dc * C.mean() * D * .25
    for k in MK:
        if k[0] == 'scribble':
            _, u, z, w, hh, col, op_, _ = k; t = np.linspace(0, 1, 240); ph = r.uniform(0, 6, 6); X = u + w * (.40 * np.sin(t * 7.3 + ph[0]) + .16 * np.sin(t * 29 + ph[1])); Z = z + hh / 2 + hh * (.30 * np.sin(t * 38 + ph[2]) + .18 * np.sin(t * 71 + ph[3])); i0, i1 = np.searchsorted(a, [u - w * .7, u + w * .7]); j0, j1 = np.searchsorted(b, [z - .1, z + hh + .1])
            if i1 - i0 < 2 or j1 - j0 < 2: continue
            m = np.zeros((j1 - j0, i1 - i0), np.float32); wd = max(.012, .6 / ppm)
            for x0, z0 in zip(np.interp(np.linspace(0, 1, 2400), t, X), np.interp(np.linspace(0, 1, 2400), t, Z)): i, j = int((x0 - a[i0]) * ppm), int((z0 - b[j0]) * ppm); e = int(wd * ppm) + 1; m[max(0, j - e):j + e + 1, max(0, i - e):i + e + 1] = 1
            C[j0:j1, i0:i1] = C[j0:j1, i0:i1] * (1 - m[..., None] * op_ * .85) + Lin(col or (.10, .12, .20)) * m[..., None] * op_ * .85
    if nm is not None and h is not None: gx, gy = np.gradient(h, axis=1) * ppm, np.gradient(h, axis=0) * ppm; v = nm * 2 - 1; v = np.stack([v[..., 0] - np.clip(gx, -1.5, 1.5) * v[..., 2], v[..., 1] - np.clip(gy, -1.5, 1.5) * v[..., 2], v[..., 2]], -1); v /= np.linalg.norm(v, axis=-1, keepdims=True); nm = v * .5 + .5
    return srgb(C).astype(np.float32), nm
def _file_mask(k): return os.path.join(TEX, 'bldg_mask_%s.png' % k)
def _pack(sz, W, H, gap=6):
    """Shelf packing: largest common scale (px per metre) and positions."""
    od = sorted(range(len(sz)), key=lambda i: -sz[i][1])
    def fit(k):
        x = y = sh = 0; pos = {}
        for i in od:
            w, h = math.ceil(sz[i][0] * k) + gap, math.ceil(sz[i][1] * k) + gap
            if x + w > W: x, y, sh = 0, y + sh, 0
            if w > W or y + h > H: return None
            pos[i] = (x, y); x += w; sh = max(sh, h)
        return pos
    lo, hi = .5, 400.
    for _ in range(40):
        m = (lo + hi) / 2; lo, hi = (m, hi) if fit(m) else (lo, m)
    return lo, fit(lo)
def _bake(name, chunks, tag, log=True):
    """Paint the atlas of a finish and return its images plus UV2 for every face array."""
    t = time.time(); d = MATS[name]; fr, lim = [], []
    for c in chunks:
        lo = np.min([u.reshape(-1, 2).min(0) for u, _ in c['U']], 0); hi = np.max([u.reshape(-1, 2).max(0) for u, _ in c['U']], 0)
        if c['fr'] in fr: i = fr.index(c['fr']); lim[i] = (np.minimum(lim[i][0], lo), np.maximum(lim[i][1], hi))
        else: fr.append(c['fr']); lim.append((lo, hi))
    N = d['bake']['atlas']; W, H = (x // (4 if os.environ.get('BLDG_DRAFT') else 1) for x in ((N, N) if np.ndim(N) == 0 else N)); k, pos = _pack([hi - lo + .02 for lo, hi in lim], W, H)
    if k < 40: print('note: atlas', name, 'only', round(k), 'px per metre; split the building into two finishes or raise atlas=')
    k = min(k, 260.); im = np.zeros((H, W, 3), np.float32); im[:] = srgb(_factor(d['tex'], d['tint']) * .7); nm = np.tile(np.array([.5, .5, 1], np.float32), (H, W, 1)) if d['bake']['normal'] else None; uv = []
    for i, f in enumerate(fr):
        x, y = pos[i]; sz = lim[i][1] - lim[i][0]; w, h = min(math.ceil(sz[0] * k) + 5, W - x), min(math.ceil(sz[1] * k) + 5, H - y); c, n = _paint(d, f, lim[i][0][0] - 2 / k, lim[i][0][1] - 2 / k, w, h, k, d['bake']['seed'] * 101 + i, name); im[y:y + h, x:x + w] = c
        if nm is not None: nm[y:y + h, x:x + w] = n
    for c in chunks: i = fr.index(c['fr']); o = A([pos[i][0] + 2, pos[i][1] + 2]) - lim[i][0] * k; uv.append([(u * k + o) / [W, H] for u, _ in c['U']])
    out = {}
    for kind, a in (('color', im), ('normal', nm)):
        if a is None: continue
        p = os.path.join(SCRATCH, 'atlas', '%s_%s_%s.jpg' % (tag, name, kind)); os.makedirs(os.path.dirname(p), exist_ok=True); g = bpy.data.images.new('atlas', W, H); g.colorspace_settings.name = 'Non-Color' if kind == 'normal' else 'sRGB'; px = np.ones((H, W, 4), np.float32); px[..., :3] = np.clip(a, 0, 1); g.pixels.foreach_set(px.ravel()); g.filepath_raw = p; g.file_format = 'JPEG'; g.save(quality=90); bpy.data.images.remove(g); out[kind] = p
        old = bpy.data.images.get(os.path.splitext(os.path.basename(p))[0]); bpy.data.images.remove(old) if old else None
    print('atlas %s: %d facades, %dx%d, %.0f px per metre, %.1f s' % (name, len(fr), W, H, k, time.time() - t), flush=True); return out, uv

# =================================================================== 9. build, export, check, preview
def _group(m): return 'glass' if m.startswith('Glass') else 'rooms' if m.startswith(('Room', 'Curtain')) else 'walls' if MATS[m]['bake'] else 'parts'
def _build(G):
    if any(MATS[c['mat']]['bake'] for c in G.C): pass
    mats, uv2 = {}, {}
    for m in dict.fromkeys(c['mat'] for c in G.C):
        if MATS[m]['bake']: ch = [c for c in G.C if c['mat'] == m]; at, uv = _bake(m, ch, G.name); mats[m] = _bmat(m, at); uv2.update({id(c): u for c, u in zip(ch, uv)})
        else: mats[m] = _bmat(m)
    root = bpy.data.objects.new(G.name, None); bpy.context.scene.collection.objects.link(root); obs = [root]
    for g in ('walls', 'parts', 'rooms', 'glass'):
        C = [c for c in G.C if _group(c['mat']) == g]
        if not C: continue
        names = list(dict.fromkeys(c['mat'] for c in C)); V, L, S, M, U, U2, o, l = [], [], [], [], [], [], 0, 0
        for c in C:
            T = MATS[c['mat']]; ts = T['tile'] or TILE.get(T['tex'], 1.); V.append(c['V'])
            for i, f in enumerate(c['F']): k = f.shape[1]; n = len(f); L.append((f + o).ravel()); S.append(l + k * np.arange(n)); l += k * n; M.append(np.full(n, names.index(c['mat']))); u, e = c['U'][i]; U.append(((e if e is not None else u) / ts).reshape(-1, 2)); U2.append(uv2[id(c)][i].reshape(-1, 2)) if g == 'walls' else None
            o += len(c['V'])
        V, L, S, M, U = (np.concatenate(x) for x in (V, L, S, M, U)); me = bpy.data.meshes.new('%s_%s' % (G.name, g)); me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype(np.float32).ravel()); me.loops.add(len(L)); me.loops.foreach_set('vertex_index', L.astype(np.int32)); me.polygons.add(len(S)); me.polygons.foreach_set('loop_start', S.astype(np.int32)); me.polygons.foreach_set('material_index', M.astype(np.int32)); me.polygons.foreach_set('use_smooth', np.ones(len(S), bool))
        for n in names: me.materials.append(mats[n])
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', U.astype(np.float32).ravel())
        if g == 'walls': me.uv_layers.new(name='Weather').data.foreach_set('uv', np.concatenate(U2).astype(np.float32).ravel())
        me.uv_layers[0].active = True; me.uv_layers[0].active_render = True; me.update(calc_edges=True); me.set_sharp_from_angle(angle=math.radians(38)); ob = bpy.data.objects.new(me.name, me); ob.parent = root; bpy.context.scene.collection.objects.link(ob); obs.append(ob)
    return obs
def export(G, path):
    """Bake, build the meshes, write the GLB and print the counts. Placement: put the GLB at G.b.origin (x, y), no rotation."""
    t = time.time(); obs = _build(G); bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    if G.b is not None: obs[0]['osm_ids'] = ','.join(map(str, G.b.ids)); obs[0]['place_x'], obs[0]['place_y'] = map(float, G.b.origin)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_image_format='AUTO', export_extras=True, export_animations=False, export_skins=False, export_morph=False, export_cameras=False, export_lights=False)
    tri = {o.name: sum(len(p) for p in [np.ones(1)]) * 0 + _tris(o.data) for o in obs[1:]}; print('EXPORT %s  %.1f MB  %d triangles %s  %.0f s' % (path, os.path.getsize(path) / 1e6, sum(tri.values()), tri, time.time() - t), flush=True)
    if G.b is not None: print('PLACE at x %.3f y %.3f (project metres), osm %s' % (*G.b.origin, G.b.ids))
    return path
Geo.export = export; Geo.build = _build
def _tris(me): n = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', n); return int((n - 2).sum())
def clear(): bpy.ops.wm.read_factory_settings(use_empty=True)
def check(path):
    """Re-import a GLB into an empty scene and list size, triangles, materials, textures and faults."""
    clear(); bpy.ops.import_scene.gltf(filepath=path); me = [o for o in bpy.data.objects if o.type == 'MESH']; P = np.concatenate([(lambda a: (o.data.vertices.foreach_get('co', a), a)[1])(np.empty(len(o.data.vertices) * 3, np.float32)).reshape(-1, 3) @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world)[:3, 3] for o in me]); bad = []
    if not np.isfinite(P).all(): bad.append('bad coordinates')
    for m in bpy.data.materials:
        b = m.node_tree and m.node_tree.nodes.get('Principled BSDF')
        if not b: bad.append('no Principled BSDF: ' + m.name)
    for im in bpy.data.images:
        if im.type == 'IMAGE' and not im.has_data and not im.size[0]: bad.append('image without data: ' + im.name)
    r = dict(file=path, mb=round(os.path.getsize(path) / 1e6, 1), triangles=sum(_tris(o.data) for o in me), box=[P.min(0).round(2).tolist(), P.max(0).round(2).tolist()], meshes={o.name: (_tris(o.data), [u.name for u in o.data.uv_layers]) for o in me}, materials=sorted(m.name for m in bpy.data.materials), images={i.name: tuple(i.size) for i in bpy.data.images if i.size[0]}, faults=bad)
    print('CHECK'); [print('  %-10s %s' % kv) for kv in r.items()]; return r
def preview(glb, out, eye, target, lens=35, res=(1600, 1000), sun=(215, 42), at=None, others=(), context=True, samples=64, night=False, exposure=0.):
    """Street-level daylight picture, rendered in its own Blender through the render lock (waits its turn).
    eye / target in project metres if at = building origin (x, y) is given, else in GLB coordinates. sun = (compass bearing, height) in degrees; exposure in stops, for shaded fronts.
    others = [(glb, (x, y)), ...]; context = grey blocks for the surrounding buildings."""
    job = dict(glb=[(os.path.abspath(glb), list(map(float, at if at is not None else (0, 0))))] + [(os.path.abspath(g), list(map(float, p))) for g, p in others], out=os.path.abspath(out), eye=list(map(float, eye)), target=list(map(float, target)), lens=lens, res=[min(res[0], 1600), min(res[1], 1000)], sun=sun, context=bool(context and at is not None), samples=min(samples, 64), night=night, exposure=exposure)
    cmd = [bpy.app.binary_path, '-b', '-P', os.path.abspath(__file__), '--', 'preview', json.dumps(job)]; t = time.time(); r = subprocess.run(([LOCK] if os.path.exists(LOCK) else []) + cmd, capture_output=True, text=True); ok = os.path.exists(out) and os.path.getmtime(out) > t - 1; print('PREVIEW', out if ok else 'FAILED\n' + r.stdout[-3000:] + r.stderr[-2000:], round(time.time() - t), 's', flush=True); return out if ok else None
def _render(job):
    clear(); sc = bpy.context.scene; C = sc.collection
    for g, (x, y) in job['glb']:
        old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=g)
        for o in bpy.data.objects:
            if o not in old and not o.parent: o.location.x += x; o.location.y += y
    def flat(name, V, F, col, rough=.9): me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*lin(col), 1); b.inputs['Roughness'].default_value = rough; me.materials.append(m); o = bpy.data.objects.new(name, me); C.objects.link(o)
    x0, y0 = job['glb'][0][1]; flat('Ground', [(x0 + a * 400, y0 + b * 400, -.02) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)], (.42, .42, .42), .85)
    if job['context']:
        for b in City().near((x0, y0), 110):
            p = A(b['p']); p = p if area2(p) > 0 else p[::-1]
            if any(inside([A(at)], p)[0] or np.hypot(*(p.min(0) / 2 + p.max(0) / 2 - at)) < 1.5 for _, at in job['glb']) or inside([job['eye'][:2]], p)[0]: continue
            k = len(p); flat('Context', [(*q, 0) for q in p] + [(*q, b['h']) for q in p], [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)] + [tuple(range(k, 2 * k))], (.62, .60, .56))
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; bg = N['Background']; az, el = job['sun']; night = job['night']
    if night: bg.inputs[0].default_value = (.03, .045, .09, 1); bg.inputs[1].default_value = .6
    else:
        s = N.new('ShaderNodeTexSky'); s.sky_type = 'NISHITA'; s.sun_disc = False; s.sun_elevation = math.radians(el); s.sun_rotation = math.radians(az); s.dust_density = 2.; L.new(s.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .19
        l = bpy.data.lights.new('Sun', 'SUN'); l.energy = 4.2; l.angle = .012; l.color = (1, .93, .84); o = bpy.data.objects.new('Sun', l); e, a = math.radians(el), math.radians(az); o.rotation_euler = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))).to_track_quat('Z', 'Y').to_euler(); C.objects.link(o)
    for m in bpy.data.materials:
        b = m.node_tree and m.node_tree.nodes.get('Principled BSDF')
        if b and night and m.name.split('.')[0] in ('RoomLit', 'Lamp'): b.inputs['Emission Color'].default_value = (1, .72, .42, 1); b.inputs['Emission Strength'].default_value = 2.5
    c = bpy.data.cameras.new('C'); c.lens = job['lens']; c.clip_end = 900; o = bpy.data.objects.new('C', c); o.location = job['eye']; o.rotation_euler = (Vector(job['target']) - Vector(job['eye'])).to_track_quat('-Z', 'Y').to_euler(); C.objects.link(o); sc.camera = o
    if 'cycles' not in bpy.context.preferences.addons: bpy.ops.preferences.addon_enable(module='cycles')
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    r = sc.render; r.engine = 'CYCLES'; y = sc.cycles; y.device = 'GPU'; y.samples = job['samples']; y.use_denoising = True; y.time_limit = 15; y.max_bounces = 6; y.transparent_max_bounces = 16; r.resolution_x, r.resolution_y = job['res']; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = job.get('exposure', 0.); os.makedirs(os.path.dirname(job['out']), exist_ok=True); r.filepath = job['out']; r.image_settings.file_format = 'PNG'; bpy.ops.render.render(write_still=True)

# =================================================================== 10. sample: a made-up corner house that uses nearly every builder
def parts(path):
    """Board of single pieces in front of a curved wall, to see what the names mean."""
    clear(); default_materials(); G = Geo('parts', seed=2); L = 26.; F = Frame((-13, 0), (1, 0), L, 'board'); G.use(F); finish('Wall', 'render_flaking', (.72, .68, .60), soot=.35, plinth=.6, atlas=2048); ops = []; x = 1.1
    for i, h in enumerate(('flat', 'segment', 'arch', 'ogee', 'circle')): ops.append(Op(x + 2.1 * i, 3.6, 1.2, 1.2 if h == 'circle' else 2.1, h))
    G.wall((0, 0, L, 7), ops)
    for i, o in enumerate(ops): G.window(o, **[dict(bars=(1, 3), curtain='sides'), dict(bars=(2, 2), curtain='sheer', open=(0, 35)), dict(transom=1.45, fan=4, curtain='half'), dict(mat='FrameWhite', bars=(1, 2), curtain='blind'), dict(leaves=1, bars=(3, 3), curtain='none')][i]); G.surround(o, .16, .06, foot=o.head != 'circle'); G.sill(o) if o.head != 'circle' else None
    for i, c in enumerate(('doric', 'ionic', 'corinthian')): G.pilaster(.6 + 1.1 * i, 0, 3.1, .45, .09, cap=c, panel=i == 0, flutes=5 if i else 0); G.half_column(4. + 1.1 * i, 0, 3.1, .2, cap=c)
    for i, k in enumerate(('scroll', 'block', 'step', 'slab')): G.bracket(7.2 + .6 * i, 3.0, kind=k)
    G.rosette(7.4, 1.9, .22); G.cartouche(8.2, 1.9); G.garland(8.7, 9.6, 2.1, .2, .045)
    for i, k in enumerate(('cornice', 'crown', 'string', 'sill', 'plinthcap', 'cyma', 'modern')): G.run(11.1 + 1.25 * i, 12.05 + 1.25 * i, 5.9, profile(k, .34, .3))
    for i, k in enumerate(('gable', 'segment', 'round', 'flat', 'hip')): G.dormer(12. + 1.75 * i, 3.6, .75, 1.05, .8, n=.8, style=k)
    G.balustrade((10.6, 14.6, .5), 0, .95)
    for i, k in enumerate(PATTERNS): G.railing((.4 + 2.4 * i, 2.5 + 2.4 * i, 3.4), 0, 1.0, k, **({'knob': 'spear'} if k == 'pickets' else {}))
    for i, (k, n_, m) in enumerate((('dome', 32, 'RoofGrey'), ('bell', 8, 'RoofRust'), ('onion', 32, 'Scales'), ('cone', 4, 'Scales'))): G.dome(3.2 + 2.9 * i, -1.2, 0, 1.0, 1.3, k, sides=n_, ribs=8 if n_ > 4 else 4, mat=m, finial=.5, rib_r=.03)
    G.roller_shutter(20.2, 22.4, 0, 2.6, .02, .7); G.awning(22.8, 25.4, 2.7, scallop=.05); G.ac_unit(16.4, 1.9); G.vent(18.2, 2.2); G.downpipe(19.2, 0, 6.2, top=(19.2, 6.9, .4)); G.gutter(16.5, 25.8, 6.98, .3); return G.export(path)
def sample(path):
    clear(); default_materials()
    finish('Wall', 'render_smooth', (.79, .70, .55), flake=.07, brick=.2, soot=.35, streaks=.8, patches=1.5); finish('Trim', 'limestone', (.80, .76, .67), soot=.40, streaks=.55, plinth=0, atlas=2048); finish('Stone', 'limestone', (.70, .67, .60), soot=.45, streaks=.6, plinth=1.2, atlas=2048)
    B = Building([0], [(0, 0), (12, 0), (12, 8), (0, 8)], 12.5); G = Geo('sample', B, seed=4); W, S_, H = B.F[3], B.F[0], 9.6     # F[0] faces south, F[3] west
    for f in (S_, W):
        G.use(f); L = f.L; south = f is S_; n = 5 if south else 3; us = [L * (i + .5) / n for i in range(n)]
        # ground floor: plinth, rusticated stone, arched openings, a door and a shop
        ops, win = [], []
        for i, u in enumerate(us):
            if south and i == 2: ops.append(Op(u, .15, 1.5, 3.05, 'arch', reveal=.35))
            elif south and i == 3: ops.append(Op(L * .8, .15, 4.0, 2.9, reveal=.25))
            elif not (south and i == 4): ops.append(Op(u, 1.0, 1.25, 2.2, 'arch', reveal=.28)); win.append(ops[-1])
        R = blocks(0, L, .9, 3.75, .38, .85)
        for o in ops: R += voussoirs(o, .38, 9 if o.w < 2 else 15)
        G.wall((0, .9, L, 3.75), [o for o in ops if o.z > .9] + [Op(0, 0, 0, 0, pts=clip(o.poly, 1, .9, 1), reveal=o.reveal) for o in ops if o.z < .9], 'Stone', raised=R); G.wall((0, 0, L, .9), [Op(0, 0, 0, 0, pts=clip(o.poly, 1, .9, -1), reveal=o.reveal) for o in ops if o.z < .9], 'Plinth', n=.05, back=-.4); x = 0.
        for o in sorted([o for o in ops if o.z < .9], key=lambda o: o.u) + [None]: e = o.u - o.w / 2 if o else L; G.run(x, e, .86, profile('plinthcap', .09, .06), 'Stone', n=.03, ends=('corner' if x == 0 else 'cut', 'corner' if o is None else 'cut')); x = o.u + o.w / 2 if o else x
        for i, o in enumerate(win): G.window(o, 'FrameWhite' if i % 2 else 'Frame', transom=1.52, bars=(1, 2), fan=3, dirty=.3); G.sill(o, mat='Stone')
        if south:
            G.door(ops[2], transom=2.1, fan=5, glazed=1); s = ops[3]; G.shopfront(s, 4, door=1, transom=2.15); G.sign_band(s.u - 2.05, s.u + 2.05, 3.12, 3.62, .14, n=.03); G.awning(s.u - 2., s.u + .1, 3.05, .45, 1.0, scallop=.05, n=.03); G.roller_shutter(s.u + 1., s.u + 2., .15, 3.05, n=-.02, closed=.45)
        # first floor: French windows, balcony, pilasters; second floor: eared windows
        G.wrap(B, 3.75, profile('string', .28, .16), edges=[3, 0]) if south else None; o1 = [Op(u, 4.15, 1.1, 2.35, 'segment', reveal=.24) if south and 0 < i < 4 else Op(u, 4.75, 1.1, 1.75, 'segment', reveal=.24) for i, u in enumerate(us)]; o2 = [Op(u, 7.15, 1.0, 1.45, reveal=.22) for u in us]
        G.wall((0, 4.0, L, H), o1 + o2, 'Wall')
        for i, o in enumerate(o1):
            tall = o.h > 2; G.window(o, panel=.5 if tall else 0, bars=(1, 3), open=[0, 55] if i == 1 else 0, dirty=.2, broken=.0); G.surround(o, .15, .06); G.bracket(o.u, o.z + o.h + .30, .16, .30, .12)
            if not tall: G.sill(o)
        for i, o in enumerate(o2): G.window(o, 'PVC' if i == 0 else 'Frame', leaves=2, bars=(1, 1 if i == 0 else 3), dirty=.3, broken=.06 if i == 2 else 0); G.surround(o, .14, .05, ears=.10); G.sill(o)
        for i, u in enumerate([.45] + [L * k / n for k in range(1, n)] + [L - .45]): G.pilaster(u, 4.03, 8.95, .42, .08, cap=('corinthian', 'ionic')[south], flutes=0, panel=i % 2 == 0)
        # cornice, gutter, weathering marks
        G.run(0, L, 8.95, profile('flat', .22, .05), ends=('corner', 'corner'), drip=0); G.dentils(.1, L - .1, 9.20, .12, .10, .08, .12); G.run(0, L, 9.16, profile('cornice', .52, .55), ends=('corner', 'corner')); G.gutter(0, L, 9.80, .50, ends=('corner', 'cut') if south else ('cut', 'corner'))
        if south: f.mark('scribble', 10.9, 5.0, .9, .3, (.12, .14, .3), .7).mark('brick', 3.6, 5.2, .9, 1.1).mark('patch', 8.2, 5.4, 1.0, 1.2, (.72, .70, .66), .9)
    G.use(S_).balcony(2.6, 9.4, 4.05, .95, brackets=4, pattern='scroll'); G.downpipe(11.75, .1, 9.0, top=(11.75, 9.78, .56)); G.ac_unit(1.2, 6.65, n=.0); G.vent(6.0, 8.68); G.garland(5.4, 6.6, 7.02, .16, .035); G.cable([(0, 8.6, .12), (4, 8.55, .1), (8, 8.6, .1), (12, 8.5, .12)]); G.rosette(4.8, 8.80, .11)
    G.use(W).balustrade((.6, 7.4, .32), 4.03, .7, r=.045, pier=.2); G.railing([(0, 1.6), (8, 1.6)], 0, 1.3, 'pickets', knob='bud', posts=2.0)
    for i in (1, 2): G.use(B.F[i]).wall((0, 0, B.F[i].L, H + .1), (), 'Wall')
    G.mansard(B.p, 9.68, [(.0, 0.), (.45, 1.1), (.75, 1.9), (1.3, 2.4)], 'RoofRust'); G.use(S_)
    for i, u in enumerate((2.4, 6., 9.6)): G.dormer(u, 9.95, .8, 1.15, 1.2, n=-.12, style=('gable', 'round', 'segment')[i], roof='RoofRust')
    G.dome(-6 + 1.2, -4 + 1.2, 11.6, 1.5, 2.3, 'bell', sides=8, ribs=8, mat='RoofGrey', eaves=.25); G.put(lathe([(1.25, 0), (1.25, 1.4), (1.5, 1.5)], 24), 'Trim', (1.2, 10.2, -1.2)); G.chimney(3.5, 1.5, 11.5, 13.6); G.hip_roof(inset(B.p, 1.3), 12.0, 12., 'RoofRust')
    return G.export(path)

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if a[:1] == ['textures']: make_textures(a[1:] or None)
    elif a[:1] == ['sample']: p = sample(os.path.join(SCRATCH, 'kit_sample.glb')); check(p)
    elif a[:1] == ['parts']: parts(os.path.join(SCRATCH, 'kit_parts.glb'))
    elif a[:1] == ['check']: check(a[1])
    elif a[:1] == ['preview']: _render(json.loads(a[1]))
    elif a: print(__doc__)
