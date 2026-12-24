# Eight pedestrians for the Bucharest streets, modelled entirely by script.
#   Blender -b -P tools/assets/people.py -- build [names]     -> import/assets/people_<name>.glb, import/assets/people.json
#   Blender -b -P tools/assets/people.py -- render [views]    -> renders/people/*.png
# Bodies, heads, hands, shoes and clothes start as distance fields that are meshed with OpenVDB, are posed by a
# 19-bone skeleton with smooth weights, and the loose clothes are then draped over the moving body with a cloth solver.
# Metres; a person faces +x, left is +y, z is up; the origin is on the ground under the pelvis.
import bpy, sys, os, json, math, zlib, struct, time
import numpy as np
import pyopenvdb as vdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.environ.get('PEOPLE_OUT') or os.path.join(ROOT, 'import', 'assets')  # PEOPLE_OUT, PEOPLE_REN: work somewhere else first
REN = os.environ.get('PEOPLE_REN') or os.path.join(ROOT, 'renders', 'people')
A = lambda *v: np.array(v, float)
rad = math.radians
np.seterr(all='ignore')


# ------------------------------------------------------------------ small maths
def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def norm(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
def Rx(d): c, s = math.cos(rad(d)), math.sin(rad(d)); return A([1, 0, 0], [0, c, -s], [0, s, c])
def Ry(d): c, s = math.cos(rad(d)), math.sin(rad(d)); return A([c, 0, s], [0, 1, 0], [-s, 0, c])
def Rz(d): c, s = math.cos(rad(d)), math.sin(rad(d)); return A([c, -s, 0], [s, c, 0], [0, 0, 1])
def Raxis(a, d):
    a = np.asarray(a, float); a = a / np.linalg.norm(a); K = A([0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]); t = rad(d)
    return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K
def spline(xs, ys, x):  # monotone cubic (no overshoot) through the keys
    xs, ys = np.asarray(xs, float), np.asarray(ys, float); h = np.diff(xs); d = np.diff(ys) / h; m = np.zeros(len(xs)); m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(xs) - 1): m[i] = 0 if d[i - 1] * d[i] <= 0 else 3 * (h[i - 1] + h[i]) / ((2 * h[i] + h[i - 1]) / d[i - 1] + (h[i] + 2 * h[i - 1]) / d[i])
    x = np.clip(x, xs[0], xs[-1]); i = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2); t = (x - xs[i]) / h[i]
    return (1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * h[i] * m[i] + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * h[i] * m[i + 1]

_rng = np.random.default_rng(7); _lat = _rng.random((64, 64, 64)).astype(np.float32)
def noise(p, f=1.0, o=0):  # smooth value noise in -1..1
    q = np.asarray(p, np.float32) * np.asarray(f, np.float32) + o * 17.31 + 1000; i = np.floor(q).astype(np.int64); t = q - i; t = t * t * (3 - 2 * t); i &= 63; j = (i + 1) & 63
    x, y, z = t[..., 0], t[..., 1], t[..., 2]; L = lambda a, b, c: _lat[a, b, c]
    c00 = L(i[..., 0], i[..., 1], i[..., 2]) * (1 - x) + L(j[..., 0], i[..., 1], i[..., 2]) * x; c10 = L(i[..., 0], j[..., 1], i[..., 2]) * (1 - x) + L(j[..., 0], j[..., 1], i[..., 2]) * x
    c01 = L(i[..., 0], i[..., 1], j[..., 2]) * (1 - x) + L(j[..., 0], i[..., 1], j[..., 2]) * x; c11 = L(i[..., 0], j[..., 1], j[..., 2]) * (1 - x) + L(j[..., 0], j[..., 1], j[..., 2]) * x
    return 2 * ((c00 * (1 - y) + c10 * y) * (1 - z) + (c01 * (1 - y) + c11 * y) * z) - 1
def fbm(p, f=1.0, n=4, o=0): return sum(noise(p, np.asarray(f) * 2 ** k, o + k) / 2 ** k for k in range(n)) / (2 - 2 ** (1 - n))


# ------------------------------------------------------------------ distance fields
def smin(a, b, k): h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25
def smax(a, b, k): return -smin(-a, -b, k)
def ell(p, c, r, R=None):
    q = p - np.asarray(c); q = q @ R if R is not None else q; r = np.asarray(r, float); k0 = np.linalg.norm(q / r, axis=-1); k1 = np.linalg.norm(q / (r * r), axis=-1); return k0 * (k0 - 1) / np.maximum(k1, 1e-9)
def cone(p, a, b, ra, rb, sq=None):  # capsule with two radii; sq = (axis, factor) flattens it
    a, b = np.asarray(a, float), np.asarray(b, float); pa, ba = p - a, b - a; t = np.clip(pa @ ba / (ba @ ba), 0, 1); q = pa - t[..., None] * ba
    if sq: ax = np.asarray(sq[0], float); q = q + (q @ ax)[..., None] * ax * (1 / sq[1] - 1)
    return np.linalg.norm(q, axis=-1) - (ra + (rb - ra) * t)
def loft(p, S, n=2.3):  # S = rows (z, front, back, half-width, centre x); radial distance to a stacked superellipse
    S = np.asarray(S, float); z = p[..., 2]; g = [spline(S[:, 0], S[:, i], z) for i in range(1, 5)]; x = p[..., 0] - g[3]; y = p[..., 1]
    q = np.hypot(x, y) + 1e-9; f = ((np.abs(x) / np.where(x > 0, g[0], g[1])) ** n + (np.abs(y) / g[2]) ** n) ** (1 / n); d = q * (1 - 1 / np.maximum(f, .05))
    return np.maximum(d, np.maximum(S[0, 0] - z, z - S[-1, 0]))
def mir(p): return np.stack([p[..., 0], np.abs(p[..., 1]), p[..., 2]], -1)

def mesh_field(fn, lo, hi, vox, relax=0, iso=0.0):  # -> verts, quads+tris of fn = iso, evaluated near the surface only
    lo, hi = np.asarray(lo, float), np.asarray(hi, float); n = np.ceil((hi - lo) / vox).astype(int) + 1; c = 6; m = np.ceil(n / c).astype(int) + 1
    g = np.stack(np.meshgrid(*[lo[i] + vox * c * (np.arange(m[i]) + .5) for i in range(3)], indexing='ij'), -1).reshape(-1, 3); d = fn(g).reshape(m); near = np.abs(d - iso) < vox * c * 1.6
    D = np.repeat(np.repeat(np.repeat(np.where(d > iso, 1., -1.), c, 0), c, 1), c, 2).astype(np.float32); o = np.argwhere(near) * c; k = np.stack(np.meshgrid(*[np.arange(c)] * 3, indexing='ij'), -1).reshape(-1, 3)
    I = (o[:, None] + k[None]).reshape(-1, 3)
    for s in range(0, len(I), 400000): J = I[s:s + 400000]; D[J[:, 0], J[:, 1], J[:, 2]] = fn(lo + J * vox) - iso
    G = vdb.FloatGrid(float(D.max())); G.copyFromArray(D); V, T, Q = G.convertToPolygons(isovalue=0.0, adaptivity=0.0) if hasattr(G, 'convertToPolygons') else (*G.convertToQuads(), None)
    V = V.astype(float) * vox + lo; F = [tuple(int(v) for v in f[::-1]) for f in Q] + [tuple(int(v) for v in f[::-1]) for f in T]
    V, F = biggest(V, F)
    T = tris(F)  # outward faces
    if np.einsum('ij,ij->', V[T[:, 0]] - V.mean(0), np.cross(V[T[:, 1]] - V.mean(0), V[T[:, 2]] - V.mean(0))) < 0: F = [f[::-1] for f in F]
    if relax: V = relaxed(V, F, lambda q: fn(q) - iso, relax)
    return V, F
def biggest(V, F):  # drop crumbs
    p = np.arange(len(V)); T = np.array([f[:3] for f in F] + [(f[0], f[2], f[-1]) for f in F])
    while True:
        m = p[T].min(1); q = p.copy()
        for i in range(3): np.minimum.at(q, T[:, i], m)
        q = q[q]
        if (q == p).all(): break
        p = q
    r, c = np.unique(p, return_counts=True); keep = np.isin(p, r[c > .15 * c.max()]); ix = np.cumsum(keep) - 1; return V[keep], [tuple(ix[v] for v in f) for f in F if keep[f[0]]]
def grad(fn, V, e=.0015): return norm(np.stack([fn(V + A(*[e if i == j else 0 for j in range(3)])) - fn(V - A(*[e if i == j else 0 for j in range(3)])) for i in range(3)], -1))
def edges(F): E = np.array([(f[i], f[(i + 1) % len(f)]) for f in F for i in range(len(f))]); return E
def laplace(V, E, n=1, k=.5, fixed=None):
    c = np.zeros(len(V)); np.add.at(c, E[:, 0], 1); np.add.at(c, E[:, 1], 1)
    for _ in range(n):
        s = np.zeros_like(V); np.add.at(s, E[:, 0], V[E[:, 1]]); np.add.at(s, E[:, 1], V[E[:, 0]]); W = V + k * (s / np.maximum(c, 1)[:, None] - V); V = W if fixed is None else np.where(fixed[:, None], V, W)
    return V
def relaxed(V, F, fn, n):  # even out the grid without leaving the surface
    E = edges(F)
    for _ in range(n):
        V = laplace(V, E, 2, .5); g = grad(fn, V); V = V - np.clip(fn(V), -.01, .01)[:, None] * g
    return V

def tris(F): return np.array([t for f in F for t in ([f] if len(f) == 3 else [(f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1)])], int)
def vnormals(V, T):
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); N = np.zeros_like(V)
    for i in range(3): np.add.at(N, T[:, i], n)
    return norm(N)
def to_mesh(V, F, name='m'): me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in f) for f in F]); me.update(); return me
def from_mesh(me): V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V); return V.reshape(-1, 3), [tuple(p.vertices) for p in me.polygons]
def modded(V, F, fn, group=None):
    me = to_mesh(V, F); o = bpy.data.objects.new('m', me); bpy.context.scene.collection.objects.link(o)
    if group is not None:
        g = o.vertex_groups.new(name='g')
        for i, w in enumerate(group): g.add([i], float(w), 'REPLACE')
    fn(o); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); r = from_mesh(e.to_mesh()); bpy.data.objects.remove(o); bpy.data.meshes.remove(me); return r
def decimate(V, F, tri, group=None, k=1.0):
    have = sum(len(f) - 2 for f in F)
    if have <= tri: return V, F
    def fn(o):
        m = o.modifiers.new('d', 'DECIMATE'); m.ratio = tri / have; m.use_collapse_triangulate = True
        if group is not None: m.vertex_group = 'g'; m.vertex_group_factor = k; m.invert_vertex_group = True
    return modded(V, F, fn, group)
def keep_faces(V, F, ok):  # ok = bool per vertex; keep faces with every corner ok
    F = [f for f in F if all(ok[i] for i in f)]; u = np.unique([i for f in F for i in f]); ix = np.full(len(V), -1); ix[u] = np.arange(len(u)); return V[u], [tuple(ix[i] for i in f) for f in F], u


# ------------------------------------------------------------------ skeleton
BONES = ['pelvis', 'spine', 'chest', 'neck', 'head', 'uarmL', 'farmL', 'handL', 'uarmR', 'farmR', 'handR', 'thighL', 'shinL', 'footL', 'toeL', 'thighR', 'shinR', 'footR', 'toeR']
BI = {b: i for i, b in enumerate(BONES)}
REST_ABD = 28.0  # degrees the arms hang away from the body in the rest pose

class Skeleton:
    def __init__(s, p):
        H = s.H = p['H']; k = s.sole = p.get('sole', .025); s.p = p; z = lambda f: f * H + k; w = p['shoulder']; h = p.get('hip', .088)
        s.arm = A(.03, math.sin(rad(REST_ABD)), -math.cos(rad(REST_ABD))); s.arm /= np.linalg.norm(s.arm); s.U, s.Fo = .170 * H, .146 * H
        J = s.J = {'pelvis': A(-.005, 0, z(.535)), 'spine': A(-.012, 0, z(.595)), 'chest': A(-.02, 0, z(.69)), 'neck': A(-.028, 0, z(.842)), 'head': A(-.008, 0, z(1) - .172 * p.get('hs', 1))}
        s.eye = A(.012, 0, z(1) - .117 * p.get('hs', 1))  # middle of the head at eye level
        for q, n in ((1, 'L'), (-1, 'R')):
            m = A(1, q, 1); S = A(-.015, w, z(.798)); E = S + s.arm * s.U; W = E + s.arm * s.Fo
            J['uarm' + n], J['farm' + n], J['hand' + n] = S * m, E * m, W * m
            J['thigh' + n], J['shin' + n], J['foot' + n], J['toe' + n] = A(-.004, h, z(.515)) * m, A(.006, h * .98, z(.283)) * m, A(-.022, h * .96, z(.0) + .078) * m, A(.112 * p.get('foot', 1), h * 1.02, k + .012) * m
    def weights(s, V, arm=None, torso=None, legs='trousers', foot=False):
        J, z, y = s.J, V[:, 2], V[:, 1]; W = np.zeros((len(V), len(BONES))); H = s.H
        a = smooth(-.055, .055, z - J['spine'][2]); b = smooth(-.06, .06, z - J['chest'][2]); c = smooth(-.025, .03, z - J['neck'][2]); d = smooth(-.03, .03, z - J['head'][2] + .35 * (V[:, 0] - J['head'][0]))
        W[:, 0] = (1 - a); W[:, 1] = a * (1 - b); W[:, 2] = a * b * (1 - c); W[:, 3] = a * b * c * (1 - d); W[:, 4] = a * b * c * d
        hz = J['thighL'][2]; wide = .13 if legs == 'skirt' else .018; share = smooth(hz + .05, hz - .10, z) * (.8 if legs == 'skirt' else 1); L = smooth(-wide, wide, y); kz, az = J['shinL'][2], J['footL'][2]
        sh = smooth(kz + .05, kz - .05, z) * (.5 if legs == 'skirt' else 1); ft = smooth(az + .035, az - .02, z) if foot else 0 * z; to = smooth(J['toeL'][0] - .02, J['toeL'][0] + .02, V[:, 0]) if foot else 0 * z
        W *= (1 - share)[:, None]
        for n, l in (('L', L), ('R', 1 - L)): q = share * l; W[:, BI['thigh' + n]] = q * (1 - sh); W[:, BI['shin' + n]] = q * sh * (1 - ft); W[:, BI['foot' + n]] = q * sh * ft * (1 - to); W[:, BI['toe' + n]] = q * sh * ft * to
        m = mir(V); S = J['uarmL']; da = arm(m) if arm else np.ones(len(V)); dt = torso(m) if arm else np.zeros(len(V))
        g = 1 / (1 + np.exp(np.clip((da - dt) / .012, -40, 40))); u = (m - S) @ norm(A(0, .85, -.5)); g = g * smooth(-.055, .055, u); t = (m - S) @ s.arm; e = smooth(-.045, .045, t - s.U); h = smooth(-.02, .025, t - s.U - s.Fo)
        W *= (1 - g)[:, None]
        for n, l in (('L', y > 0), ('R', y <= 0)): q = g * l; W[:, BI['uarm' + n]] += q * (1 - e); W[:, BI['farm' + n]] += q * e * (1 - h); W[:, BI['hand' + n]] += q * e * h
        return W / W.sum(1, keepdims=True)

    # ---- posing: every bone gets a rotation about its rest joint and the joint's new place
    def finish(s, R, root, feet, face):
        J, M = s.J, {}
        def put(b, r, par=None): M[b] = (r, (root if par is None else M[par][0] @ (J[b] - J[par]) + M[par][1]))
        put('pelvis', R['pelvis']); put('spine', R['spine'], 'pelvis'); put('chest', R['chest'], 'spine'); put('neck', R['neck'], 'chest'); put('head', R['head'], 'neck')
        for n in 'LR': put('uarm' + n, R['uarm' + n], 'chest'); put('farm' + n, R['farm' + n], 'uarm' + n); put('hand' + n, R['hand' + n], 'farm' + n)
        for q, n in ((1, 'L'), (-1, 'R')):
            hip = M['pelvis'][0] @ (J['thigh' + n] - J['pelvis']) + M['pelvis'][1]; an, Rf, Rt, out = feet[n]; l1, l2 = np.linalg.norm(J['shin' + n] - J['thigh' + n]), np.linalg.norm(J['foot' + n] - J['shin' + n])
            v = an - hip; L = min(np.linalg.norm(v), (l1 + l2) * .9995); d = v / np.linalg.norm(v); f = A(math.cos(rad(out)), q * math.sin(rad(out)), 0); hinge = np.cross(f, d); hinge /= np.linalg.norm(hinge); f = np.cross(d, hinge)
            c = (l1 * l1 + L * L - l2 * l2) / (2 * l1 * L); kn = hip + d * l1 * c + f * l1 * math.sqrt(max(0, 1 - c * c))
            def fr(a, b, h): x = (b - a) / np.linalg.norm(b - a); h = h - (h @ x) * x; h = h / np.linalg.norm(h); return np.stack([x, h, np.cross(x, h)], 1)
            y = A(0, 1, 0); M['thigh' + n] = (fr(hip, kn, hinge) @ fr(J['thigh' + n], J['shin' + n], y).T, hip); M['shin' + n] = (fr(kn, an, hinge) @ fr(J['shin' + n], J['foot' + n], y).T, kn)
            M['foot' + n] = (Rf, an); M['toe' + n] = (Rt, Rf @ (J['toe' + n] - J['foot' + n]) + an)
        return M
    def arms(s, R, n, swing, abd, flex, twist=0):
        q = 1 if n == 'L' else -1; Rs = R['chest'] @ Ry(-swing) @ Rx(-q * (REST_ABD - abd + 2)) @ Rz(q * twist); d = s.arm * A(1, q, 1); ax = np.cross(d, A(1, 0, 0)); R['uarm' + n] = Rs; R['farm' + n] = Rs @ Raxis(ax, flex); R['hand' + n] = R['farm' + n] @ Raxis(ax, 6)
    def foot(s, f):  # one foot over the cycle, 0 = heel strike: ankle x, ankle z, foot pitch (toe up +), toe pitch
        C = s.p['cycle']; an, toe = s.J['footL'], s.J['toeL']; heel = A(an[0] - .058, 0, 0); f = f % 1; hp = s.p.get('heelup', 1)
        pitch = lambda f: float(spline([0, .05, .11, .30, .40, .50, .62, .69, .78, .87, .94, 1], [17, 9, 0, 0, -7 * hp, -22 * hp, -50 * hp, -54 * hp, -26 * hp, 2, 16, 17], f))
        def stance(f):
            th = pitch(f); dx = C * (.27 - f) - an[0]; piv = heel if th > 0 else A(toe[0], 0, toe[2]); r = Ry(-th) @ (A(an[0], 0, an[2]) - piv); return A(piv[0] + dx + r[0], piv[2] + r[2])
        k = s.p.get('foot', 1); L = .288 * k * (.97 if s.p['shoe'] == 'ankle' else 1); tip = {'sneaker': .013, 'derby': .010, 'boot': .012, 'ankle': .008}[s.p['shoe']]
        def low(th, tt):  # lowest point of the sole below the ankle
            R, Q = Ry(-th), Ry(-tt); j = R @ A(toe[0] - an[0], 0, toe[2] - an[2]); return min([(R @ A(x, 0, -an[2]))[2] for x in (-.066, toe[0] - an[0])] + [j[2] + (Q @ A(x, 0, z - toe[2]))[2] for x, z in ((0, 0), (.03, 0), (an[0] - .062 + L * .94 - toe[0], tip * .6), (an[0] - .062 + L + .004 - toe[0], tip + .002))])
        bend = lambda f, th: th * (1 - max(0, 1 - smooth(.56, .74, f)) if th < 0 else 1)
        if f <= .62: q = stance(f); th = pitch(f); q = q + A(0, max(0, -low(th, bend(f, th)) - q[1]))
        else:
            t = (f - .62) / .38; e = 1e-3; p0, p1 = stance(.62), stance(0); m0 = (stance(.62) - stance(.62 - e)) / e * .38; m1 = A(-C * .38 * .55, -.05); h = lambda a, b, c, d: (1 + 2 * t) * (1 - t) ** 2 * a + t * (1 - t) ** 2 * b + t * t * (3 - 2 * t) * c + t * t * (t - 1) * d
            q = h(p0, m0 * A(.8, 1), p1, m1)
            th = pitch(f); q = q + A(0, max(0, .016 * math.sin(math.pi * t) ** .5 - low(th, bend(f, th)) - q[1]))
        th = pitch(f); return q[0], q[1], th, bend(f, th)
    def feet(s, f):
        r = {}; b = s.p.get('base', .05); out = s.p.get('out', 7)
        for q, n, g in ((1, 'L', f), (-1, 'R', f + .5)): x, z, th, tt = s.foot(g); r[n] = (A(x, q * b, z), Rz(q * out) @ Ry(-th), Rz(q * out) @ Ry(-tt), out)
        return r
    def walk(s, f):
        p = s.p; w = 2 * math.pi; c, C = math.cos(w * f), p['cycle'] / 1.4; yaw = -5.5 * C * c; ls = 3.2 * math.sin(w * (f - .02)) * p.get('sway', 1); lean, st = p.get('lean', 2.5), p.get('stoop', 0); R = {}
        R['pelvis'] = Rz(yaw) @ Rx(ls) @ Ry(lean * .6); R['spine'] = Rz(yaw * .2) @ Rx(ls * .2) @ Ry(lean + st * .45); R['chest'] = Rz(-yaw * .85) @ Rx(-ls * .35) @ Ry(lean + st); hd = p.get('headdown', 2)
        R['neck'] = Rz(-yaw * .3) @ Ry(lean * .7 + st * .85 + hd * .5); R['head'] = Ry(hd + 1.0 * math.cos(2 * w * f))
        for q, n in ((1, 'L'), (-1, 'R')):
            a = p.get('swing' + n, p.get('swing', 21)); sw = -a * math.cos(w * f) * q; fl = p.get('flex' + n, p.get('flex', 16)); s.arms(R, n, sw + p.get('arm0' + n, 0) - 2 - (lean + st) * -.6, p.get('abd' + n, p.get('abd', 9)), fl + max(0, sw) * .75 + a * .12, p.get('twist', 8))
        feet = s.feet(f); root = s.root(f); return s.finish(R, root, feet, None)
    def root(s, f):  # pelvis height: as high as the straightest supporting leg allows, on a smooth two-beat curve
        w = 2 * math.pi; amp = .017 * s.p['cycle'] / 1.4; wave = lambda f: -amp * math.cos(2 * w * (f - .055)); sway = .019 * s.p.get('sway', 1)
        if not hasattr(s, 'rz'):
            l = np.linalg.norm(s.J['shinL'] - s.J['thighL']) + np.linalg.norm(s.J['footL'] - s.J['shinL']); d = s.J['pelvis'][2] - s.J['thighL'][2]; hy = s.J['thighL'][1]; best = 9
            for i in range(48):
                f1 = i / 48; x, z, th, _ = s.foot(f1)
                if f1 < .60 or f1 > .93: h = math.sqrt(max(.01, (l * s.p.get('straight', .992)) ** 2 - (x - .012 * math.cos(w * f1)) ** 2 - (hy - s.p.get('base', .05)) ** 2)); best = min(best, z + h + d - wave(f1))
            s.rz = best
        return A(.004, sway * math.cos(w * (f - .30)), s.rz + wave(f))
    def stand(s):
        p = s.p; J = s.J; lean, st, hd = p.get('lean', 2.5) * .3, p.get('stoop', 0), p.get('headdown', 2); q = p.get('side', 1); R = {}  # q = side that carries the weight
        R['pelvis'] = Rz(-4 * q) @ Rx(3.5 * q); R['spine'] = Rz(-2 * q) @ Rx(-.5 * q) @ Ry(lean + st * .45); R['chest'] = Rz(1 * q) @ Rx(-2.5 * q) @ Ry(lean + st - 1); R['neck'] = Rz(8 * q) @ Ry(st * .85); R['head'] = Rz(17 * q) @ Rx(-1.5 * q) @ Ry(hd)
        for n in 'LR': s.arms(R, n, 2 + (3 if n == 'L' else -2) + p.get('arm0' + n, 0) * .6 + (lean + st) * .6, p.get('abd' + n, p.get('abd', 9)) + p.get('abdstand', -2.5), p.get('flex' + n, p.get('flex', 16)) * .9, p.get('twist', 8) + 6)
        ft = {}; o = .012; l = (np.linalg.norm(J['shinL'] - J['thighL']) + np.linalg.norm(J['footL'] - J['shinL'])) * .996
        for g, n in ((1, 'L'), (-1, 'R')): free = g != q; out = 22 if free else 9; ft[n] = (A(.085 if free else -.045, g * (.125 if free else .075), J['foot' + n][2]), Rz(g * out), Rz(g * out), out * (1.1 if free else .8))
        x = -.005; y = q * .035; hip = R['pelvis'] @ (J['thigh' + ('L' if q > 0 else 'R')] - J['pelvis']); a = ft['L' if q > 0 else 'R'][0]; z = a[2] + math.sqrt(l * l - (a[0] - x - hip[0]) ** 2 - (a[1] - y - hip[1]) ** 2) - hip[2]
        return s.finish(R, A(x, y, z), ft, None)
def skin(V, W, M, J):
    R = np.stack([M[b][0] for b in BONES]); t = np.stack([M[b][1] - M[b][0] @ J[b] for b in BONES]); return np.einsum('nb,bij,nj->ni', W, R, V) + W @ t


# ------------------------------------------------------------------ the head. Local frame: origin between the eyes' height and the ears, x forward
def head_field(h):
    g = lambda k, d=0: h.get(k, d); fem, age, fat, jw, nl, nw, lip = g('fem'), g('age'), g('fat'), g('jaw', 1), g('nose', 1), g('nosew', 1), g('lip', 1)
    ex, ey = .0690, .0318; sock = .0125
    def eye_open(p): dy = p[..., 1] - ey; dz = p[..., 2] - .0008 - .06 * dy; u = np.clip(dy / .0152, -1, 1); up = (.0043 + .0006 * fem - .0010 * age) * g('eyeopen', 1) * (1 - np.abs(u + .12) ** 2.2) ; lo = .0037 * (1 - np.abs(u - .1) ** 2.4); return np.maximum(np.maximum(dz - up, -lo - dz), np.abs(dy) - .0150)
    def f(P, lids=True):
        p = mir(P); d = ell(p, (-.014, 0, .034), (.099, .0765, .083)); d = smin(d, ell(p, (.024, 0, .036), (.063, .060, .054)), .02)
        d = smin(d, ell(p, (.030, 0, -.036), (.054, .0465 + .005 * fat - .0055 * fem, .066)), .02)
        ja = A(-.004, .0430 * jw + .005 * fat - .002 * fem, -.066 + .004 * fem); ch = A(.064, .0115 * jw, -.103); d = smin(d, cone(p, ja, ch, .0145, .0140), .024); d = smin(d, cone(p, ja, (-.012, .0545, -.02), .0125, .015), .02)
        d = smin(d, ell(p, (.0725, 0, -.102 - g('chin')), (.0165, .019 * jw, .0155)), .018)
        d = smin(d, ell(p, (.0455, .0405, -.0270), (.0300, .0220, .0230)), .026)  # cheekbone
        d = smin(d, ell(p, (.043, .032 + .006 * fat - .0045 * fem, -.056), (.033, .021 + .009 * fat, .034)), .02)
        d = smin(d, ell(p, (.064, 0, -.064), (.0275, .031, .028)), .022)  # muzzle
        if age or fat: d = smin(d, ell(p, (.032, .046 * jw, -.088), (.030, .013, .017)), .02 + .008 * age); d = smin(d, ell(p, (.030, 0, -.112), (.036, .032, .013 + .010 * fat)), .02)
        d = smin(d, cone(p, (.0845, .010, .0165), (.066, .046, .0185), .0082 - .0042 * fem, .0072 - .0020 * fem), .018)  # brow
        if fem: d = smin(d, ell(p, (.040, 0, .044), (.0515, .050, .036)), .02)
        d = smax(d, -ell(p, (.1025, .0335, -.0005), (.0185 - .0015 * fem, .0215, .0118)), .020)  # socket
        d = smax(d, -ell(p, (.088, .0765, -.072), (.040, .022, .036)), .030) if fat < .3 else d  # hollow of the cheek
        n1 = A(.1085 + .004 * nl, 0, -.0375 * nl - .001 * age); d = smin(d, cone(p, (.0842, 0, .010), n1 - A(.0062, 0, -.0045), .0050, .0068 * nw), .011); d = smin(d, cone(p, (.0765, 0, .004), (.0890, 0, n1[2] + .002), .0070, .0125 * nw), .014); d = smin(d, ell(p, n1 - A(.0012, 0, 0), (.0088, .0092 * nw, .0078)), .008)
        d = smin(d, ell(p, (.0940, .0112 * nw, n1[2] - .0034), (.0105, .0058, .0064)), .0050); d = smax(d, -ell(p, (n1[0] - .0130, .0062 * nw, n1[2] - .0110), (.0062, .0030, .0046)), .003)
        d = smax(d, -cone(p, (.0905, .0195 * nw, n1[2] + .001), (.0880, .0215 * nw, n1[2] - .010), .0016, .0016), .006)  # crease beside the wing
        d = smin(d, ell(p, (.0893, .0050, -.0652), (.0074, .0115, .0050 * lip)), .006); d = smin(d, ell(p, (.0862, .015, -.0672), (.0068, .0120, .0038 * lip)), .007); d = smin(d, ell(p, (.0878, 0, -.0757), (.0082, .0180, .0060 * lip)), .006)
        d = smax(d, -cone(p, (.0982, 0, -.046), (.1000, 0, -.0595), .0030, .0040), .0035)  # philtrum
        ml = p[..., 2] + .0700 - .0012 * np.cos(p[..., 1] * 260) + (.12 + .5 * age) * np.maximum(p[..., 1] - .016, 0) ** 1.35; d = smax(d, -np.maximum(np.maximum(np.abs(ml) - .0008, p[..., 1] - .0268), .0905 - .0110 * (p[..., 1] / .0268) ** 2 - p[..., 0]), .0030)  # line of the mouth
        d = smax(d, -ell(p, (.0965, 0, -.0885), (.0085, .015, .0048)), .010)
        if age: q = cone(p, (.092, .019, -.043), (.079, .031, -.074), .0022, .0016); d = smax(d, -q, .009 * age + .002)
        if lids:
            e = A(ex, ey, 0); r = np.linalg.norm(p - e, axis=-1); d = smin(d, np.maximum(r - .0141, -(p[..., 0] - ex + .004)), .0085); op = eye_open(p); d = np.maximum(d, -np.maximum(np.maximum(op, .0112 - r), ex + .003 - p[..., 0]))
        # ear
        c = A(-.014, .0755, -.020); R = Rz(-24) @ Ry(-10); q = (p - c) @ R; es = g('ear', 1) + .08 * age; sh = ell(q, (0, .004, .006), (.0175 * es, .0052, .0215 * es)); sh = smin(sh, ell(q, (.004, .003, -.017), (.0105 * es, .0052, .0125 * es)), .008)
        sh = smax(sh, -ell(q, (.0035, .0105, .003), (.0115, .0062, .0165)), .003); sh = smin(sh, ell(q, (.0115, .005, -.003), (.0035, .0040, .006)), .003); sh = smax(sh, -ell(q, (.005, .0095, -.004), (.0055, .0085, .0065)), .002)
        d = smin(d, sh, .0055)
        # neck, reaching down into the collar
        nk = .0555 - .0105 * fem + .006 * fat; b = A(-.040, 0, -.215); d = smin(d, cone(p, (-.020, 0, -.055), b, nk, nk + .003), .022); d = smin(d, cone(p, (-.020, .056, -.050), (-.004, .016, -.185), .0105, .010), .02)
        if not fem: d = smin(d, ell(p, (.0205, 0, -.146), (.012, .010, .016)), .022)
        return d
    f.eye = A(ex, ey, 0); f.open = eye_open; return f

HL = {  # height of the hairline round the head, front (0 deg) to nape (180)
    'man': ([0, 22, 38, 50, 60, 70, 80, 88, 102, 118, 140, 180], [.064, .063, .061, .053, .040, .020, -.010, -.014, .010, -.012, -.055, -.070]),
    'receding': ([0, 18, 34, 48, 66, 80, 88, 102, 118, 140, 180], [.078, .082, .094, .080, .038, -.008, -.008, .010, -.012, -.055, -.068]),
    'woman': ([0, 25, 45, 62, 75, 84, 92, 104, 118, 140, 180], [.076, .071, .058, .036, .012, -.012, -.010, .006, -.010, -.060, -.085])}
def hairline(p, kind): a = np.degrees(np.arctan2(np.abs(p[..., 1]), p[..., 0] + .012)); return p[..., 2] - spline(*HL[kind], a) - .0045 * noise(p, 70) - .002 * noise(p, 190)

# ------------------------------------------------------------------ pictures: PNG in and out of numpy, no outside images
def png(img):
    img = np.clip(img * 255 + .5, 0, 255).astype(np.uint8); h, w, c = img.shape; raw = np.zeros((h, 1 + w * c), np.uint8); raw[:, 0] = 1; r = img.reshape(h, -1); raw[:, 1:] = r; raw[:, 1 + c:] = r[:, c:] - r[:, :-c]
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d)); return b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, {1: 0, 3: 2, 4: 6}[c], 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw.tobytes(), 7)) + ch(b'IEND', b'')
def normal_map(h, du, dv, k=1.0, wrap=True):  # height in metres on a grid whose pixels measure du x dv metres; row 0 is v = 1
    a = np.roll(h, -1, 1) - np.roll(h, 1, 1); b = np.roll(h, 1, 0) - np.roll(h, -1, 0)
    if not wrap: a[:, 0] = a[:, -1] = 0; b[0] = b[-1] = 0
    n = np.stack([-k * a / (2 * du), -k * b / (2 * dv), np.ones_like(h)], -1); return norm(n) * .5 + .5
def tnoise(n, f, o=0, ax=1, ay=1):  # noise that tiles over the unit square, n x n
    u = np.arange(n) / n * 2 * np.pi; U, V = np.meshgrid(u, u); r = f / (2 * np.pi); q = np.stack([np.cos(U) * r * ax + 50, np.sin(U) * r * ax + np.cos(V) * r * ay * .618 + 50, np.sin(V) * r * ay + 50 + .3 * np.cos(U) * r * ax], -1); return noise(q, 1, o)
def paint_head(fn, bvh, h, n=1024, z0=-.2, z1=.13):
    m = n // 2; th = (np.arange(m) + .5) / m * 2 * np.pi - np.pi; zz = z1 - (np.arange(m) + .5) / m * (z1 - z0); X = np.zeros((m, m, 3)); last = A(.08, 0, 0)
    for i, z in enumerate(zz):
        for j, t in enumerate(th):
            d = Vector((math.cos(t), math.sin(t), 0)); o = Vector((-.012 if z > -.06 else -.012 - .1 * (-.06 - z), 0, z)); hit = bvh.ray_cast(o + d * .3, -d)[0]; X[i, j] = hit if hit else (o + d * .02)
    # refine to n x n
    g = np.clip((np.arange(n) + .5) / 2 - .5, 0, m - 1); i0 = np.floor(g).astype(int); i1 = np.minimum(i0 + 1, m - 1); t = (g - i0)[:, None, None]; Y = X[i0] * (1 - t) + X[i1] * t; t = (g - i0)[None, :, None]; P = Y[:, i0] * (1 - t) + Y[:, i1] * t
    p = mir(P); x, y, z = p[..., 0], p[..., 1], p[..., 2]; fr = smooth(.02, .05, x); age, fem = h.get('age', 0), h.get('fem', 0); tone = A(*h['skin']) * .90; G = lambda c, s: np.exp(-sum(((p[..., i] - c[i]) / s[i]) ** 2 for i in range(3)))
    C = np.ones((n, n, 3)) * tone; C *= (1 + .035 * fbm(P, 45, 3) + .03 * noise(P, 420) + .02 * noise(P, 900))[..., None]
    red = .55 * G((.10, 0, -.037), (.03, .02, .016)) + .26 * G((.06, .046, -.034), (.05, .022, .018)) + .5 * smooth(.074, .082, y) * smooth(-.06, -.04, z) + .25 * G((.075, 0, -.10), (.03, .02, .015)); red *= h.get('flush', 1); dark = 1 - tone.mean()
    C *= 1 - red[..., None] * A(-.02, .21, .22); C *= 1 - .10 * (G((.08, .032, -.0125), (.03, .015, .006)) * (1 + .8 * age))[..., None] * A(.9, 1.1, .8)  # under the eyes
    C *= 1 - .24 * G((.085, .031, .0088), (.03, .018, .0050))[..., None]  # lid crease
    ho = np.zeros((n, n)); dz = p - fn.eye; op = fn.open(p); rim = np.exp(-(np.maximum(op, 0) / .0018) ** 2) * (x > .06) * (np.abs(y - .0318) < .019); up = smooth(-.001, .002, z - .0008); C *= 1 - ((.74 + .14 * fem) * rim * up + .34 * rim * (1 - up))[..., None]
    # brows
    bz = .0180 + .0038 * np.sin(np.clip((y - .012) / .044, 0, 1) * 2.6) + h.get('browz', 0); bw = (.0054 - .0016 * fem) * h.get('brow', 1) * smooth(.006, .014, y) * (1 - .75 * smooth(.034, .056, y)); br = smooth(1.25, .5, np.abs(z - bz) / np.maximum(bw, 1e-4)) * (y > .008) * (y < .056) * (x > .03)
    st = .5 + .5 * noise(np.stack([y * 260 + z * 500, z * 900 - y * 400, 0 * z], -1), 1); br = np.clip(br * (.55 + .75 * st), 0, .92); C = lerp(C, A(*h.get('browcol', h['hair'])), br[..., None] * .95); ho += br * .0004
    # lips
    ml = z + .0700 - .0012 * np.cos(y * 260) + (.12 + .5 * age) * np.maximum(y - .016, 0) ** 1.35; L = h.get('lip', 1); w = np.clip(1 - (y / .0272) ** 2, 0, 1); upl = (.0072 * L * w ** .6 - .0014 * np.exp(-(y / .003) ** 2)); lol = .0092 * L * w ** .7
    li = np.where(ml > 0, smooth(1.12, .88, ml / np.maximum(upl, 1e-4)), smooth(1.15, .8, -ml / np.maximum(lol, 1e-4))) * (y < .0272) * (x > .06); C = lerp(C, tone * A(*h.get('lipcol', (.86, .62, .60))), (li * .85)[..., None]); C *= 1 - (.55 * np.exp(-(ml / .0010) ** 2) * (y < .0278) * (x > .06))[..., None]; ho += li * .0004 * noise(np.stack([y * 900, z * 60, 0 * z], -1), 1)
    C *= 1 - .75 * (G((.0970, .0060, -.0485 * h.get('nose', 1)), (.006, .0032, .0026)))[..., None]
    # beard shadow or beard
    b = h.get('beard', 0)
    if b:
        zb = -.010 - .044 * smooth(-.005, .068, x); jawl = smooth(zb + .005, zb - .012, z); mou = (np.abs(y) < .034) & (z < -.052); reg = np.where(x > .068, np.where(z > -.052, 0, 1.) * smooth(.050, .036, y + .35 * (z + .052)), smooth(.064, .050, x) * 0 + jawl) ; reg = np.clip(reg, 0, 1) * smooth(-.135, -.115, z) * smooth(-.012, .010, x) * (1 - li)
        k = 40; reg = np.clip(reg, 0, 1)
        for _ in range(10): reg = (reg + np.roll(reg, 3, 0) + np.roll(reg, -3, 0) + np.roll(reg, 3, 1) + np.roll(reg, -3, 1)) / 5
        s = .5 + .5 * noise(P, (900, 900, 420)); C = lerp(C, A(*h.get('beardcol', h['hair'])), (reg * b * (.45 + .55 * s))[..., None]); ho += reg * b * s * .0006
    # wrinkles, spots, pores
    ho += .00006 * noise(P, 1400) + .00012 * fbm(P, 300, 2) * (1 + age)
    if age:
        fo = fr * smooth(.026, .034, z) * smooth(.062, .050, z) * smooth(.050, .03, y); ho -= age * .0007 * fo * np.maximum(0, np.sin(z * 780 + 6 * noise(P, 25))) ** 6
        cr = np.exp(-(((y - .058) / .010) ** 2 + ((z - .001) / .012) ** 2)); ho -= age * .0006 * cr * np.maximum(0, np.sin(np.arctan2(z - .001, y - .040) * 22)) ** 4; ho -= age * .0002 * smooth(-.105, -.12, z) * np.maximum(0, np.sin(z * 420 + 3 * noise(P, 30))) ** 5
        ho -= age * .0005 * G((.09, .03, -.083), (.03, .02, .02)) * np.maximum(0, np.sin(y * 900 + 5 * noise(P, 60))) ** 4; sp = smooth(.50, .62, noise(P, 95, 3)) * smooth(-.05, .02, z); C *= 1 - age * .16 * sp[..., None] * A(.6, 1, 1.2)
    # scalp and the soft edge of the hair
    if h.get('line'):
        hl = hairline(P, h['line']); s = .5 + .5 * noise(P, (260, 700, 500)); k = np.clip(smooth(-.007, .009, hl + .007 * (s - .5)), 0, 1) * h.get('scalp', .9); C = lerp(C, A(*h['hair']) * .8, k[..., None])
    R = np.hypot(P[..., 0] + .012, P[..., 1]); return np.clip(C, 0, 1), normal_map(ho, 2 * np.pi * .078 / n, (z1 - z0) / n, 1.0, False), P


# ------------------------------------------------------------------ parts. uv is per triangle corner
class Part:
    def __init__(s, V, F, uv, mat, W=None, N=None, bind=None, thick=0): s.V, s.T, s.uv, s.mat, s.W, s.N, s.bind, s.pose, s.thick = np.asarray(V, float), tris(F), uv, mat, W, N, bind, {}, thick
def fit_uv(V, T, box, axes=None):  # squeeze a part's projection into one cell of an atlas
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); k = np.abs(n).argmax(1); lo, hi = V.min(0), V.max(0); sc = (hi - lo).max() + 1e-9; q = (V - lo) / sc; ax = A([1, 2], [0, 2], [0, 1]).astype(int)[k]
    uv = np.stack([np.take_along_axis(q[T[:, i]], ax, 1) for i in range(3)], 1); return A(box[0], box[1]) + (uv * .92 + .04) * A(box[2], box[3])
def cell(i, n=4): return ((i % n) / n, 1 - (i // n + 1) / n, 1 / n, 1 / n)
HV = .875  # the head picture fills v = 0 .. HV of the skin atlas; eyes and hands use the strip above
EYE, HAND = (0, HV, .125, .125), (.25, HV, .5, .125)

def build_head(sk, h):
    fn = head_field(h); V, F = mesh_field(fn, (-.14, -.11, -.215), (.14, .11, .14), .002); keep = V[:, 2] > -.205; bvh = BVHTree.FromPolygons([tuple(v) for v in V], F); C, Nm, P = paint_head(fn, bvh, h)
    if h.get('line'): keep &= ~((hairline(V, h['line']) > .045) & (V[:, 2] > .02))
    V, F, _ = keep_faces(V, F, keep); V, F = decimate(V, F, 6500); T = tris(F)
    uv = np.stack([(np.arctan2(V[:, 1], V[:, 0] + .012) + np.pi) / (2 * np.pi), (V[:, 2] + .2) / .33 * HV], -1)[T]; e = uv[..., 0]; e[(e.max(1) - e.min(1) > .5)[:, None] & (e < .5)] += 1
    s = h.get('hs', 1); G = V * s + sk.eye; parts = [Part(G, T, uv, 'Skin', head_weights(sk, G))]
    a, b = np.meshgrid(np.linspace(0, np.pi * .62, 9), np.linspace(0, 2 * np.pi, 17)); X = np.stack([np.cos(a), np.sin(a) * np.cos(b), np.sin(a) * np.sin(b)], -1).reshape(-1, 3); q = tris([(j * 9 + k, j * 9 + k + 1, (j + 1) * 9 + k + 1, (j + 1) * 9 + k) for j in range(16) for k in range(8)])
    r = np.stack([a * np.cos(b), a * np.sin(b)], -1).reshape(-1, 2) / (np.pi * .62) * .48 + .5
    for y in (1, -1): Y = (X @ Rz(.6 * y).T * .0122 + fn.eye * A(1, y, 1)) * s + sk.eye; parts.append(Part(Y, q, (r * A(EYE[2], EYE[3]) + A(EYE[0], EYE[1]))[q], 'Skin', only('head', len(Y))))
    n = C.shape[0]; m = int(n * HV); at = np.ones((n, n, 3)) * A(*h['skin']) * .88 * A(1, .95, .93); nm = np.ones((n, n, 3)) * A(.5, .5, 1); ix = (np.arange(m) * n / m).astype(int); at[n - m:] = C[ix]; nm[n - m:] = Nm[ix]
    g = np.stack(np.meshgrid(np.arange(n), np.arange(n - m), [0], indexing='xy'), -1)[:, :, 0].astype(float); at[:n - m] *= (1 + .07 * fbm(g, .03, 3) + .03 * noise(g, .4))[..., None]
    c = n // 8; yy, xx = np.mgrid[0:c, 0:c] / c - .5 + .5 / c; R = np.hypot(xx, yy) / .48 * 111.6; an = np.arctan2(yy, xx); E = np.ones((c, c, 3)) * A(.56, .52, .49); E *= (1 - .25 * smooth(30, 75, R))[..., None]; E = lerp(E, A(.75, .5, .45), (.4 * smooth(45, 85, R))[..., None])
    ir = A(*h.get('iris', (.24, .15, .09))) * .72 * (.60 + .4 * smooth(8, 24, R) + .25 * np.sin(an * 23) * np.sin(an * 7 + 1))[..., None]; E = lerp(E, ir, smooth(30.5, 28, R)[..., None]); E = lerp(E, A(.05, .04, .035), (np.exp(-((R - 28.5) / 2.6) ** 2) * .75)[..., None]); E = lerp(E, A(.015, .012, .012), smooth(14, 12, R)[..., None]); at[:c, :c] = E * (1 - .50 * smooth(-.02, -.20, yy))[..., None]
    return parts, fn, (at, nm)
def only(b, n): W = np.zeros((n, len(BONES))); W[:, BI[b]] = 1; return W
def head_weights(sk, G, reach=0): W = np.zeros((len(G), len(BONES))); J = sk.J; d = smooth(-.035, .035, G[:, 2] - J['head'][2] + .5 * (G[:, 0] - J['head'][0])); c = smooth(-.03, .03, G[:, 2] - J['neck'][2]); W[:, 4] = d; W[:, 3] = (1 - d) * c; W[:, 2] = (1 - d) * (1 - c); return W

# ---- hair: a grooved shell that dies away into the skin at the hairline, dressed with strand cards
def hair_flow(p, style, part=0.):
    if style in ('long', 'bob'): f = np.stack([-.25 - 2.0 * (p[..., 0] + .01), np.sign(p[..., 1] - part) * .55, -1.0 + 0 * p[..., 0]], -1); return f
    if style == 'fringe': f = np.stack([np.where(p[..., 0] > -.02, .9, -.3), .25 + 0 * p[..., 0], np.where(p[..., 0] > -.02, -.35, -1)], -1); return f
    return np.stack([-1 + 0 * p[..., 0], np.sign(p[..., 1] + .02) * .25, np.where(p[..., 2] > .06, 0, -.45)], -1)
def build_hair(sk, h, fn, cut=None, cards=1.0):  # cut = field of a hat: hair inside it is removed
    st = h['style']; rng = np.random.default_rng(3); long = st in ('long', 'bob'); vol = h.get('vol', 1); part = h.get('part', .0)
    def tk(p):
        hl = hairline(p, h['line']); 
        if long: t = (.013 + .006 * smooth(0, .08, p[..., 2])) * vol; g = noise(p, (230, 230, 14), 1) * .0024 + noise(p, (90, 90, 9), 2) * .003; t = t * lerp(1, .40 + .60 * smooth(.004, .040, np.abs(p[..., 1] - part)), smooth(-.01, .05, p[..., 0])) - .006 * np.exp(-((p[..., 1] - part) / .004) ** 2) * smooth(.05, .09, p[..., 2]) * smooth(-.07, -.02, p[..., 0])
        else: t = (.0045 + (.012 if st == 'fringe' else .009) * smooth(.015, .085, p[..., 2])) * vol; g = noise(p, (40, 210, 210) if st != 'fringe' else (90, 190, 150), 1) * .0016 + noise(p, (25, 80, 80), 2) * .0022
        return t * smooth(-.001, .024 + (.014 * smooth(.02, .07, p[..., 0]) if long else 0), hl) + g * smooth(.004, .02, hl) - .0032
    def f(p):
        d = fn(p, False) - tk(p)
        if long:
            q = mir(p); lo = -.30 if st == 'long' else -.105; g = noise(p, (230, 230, 14), 1) * .0024 + noise(p, (80, 80, 8), 2) * .0045
            if st == 'long': c = smin(cone(q, (-.022, .070, .03), (-.024, .083, -.075), .020, .027), cone(q, (-.024, .083, -.075), (-.012, .092, -.20), .027, .024), .02); c = smin(c, cone(q, (-.012, .092, -.20), (.012, .098, -.29), .024, .010), .02); b = ell(p, (-.078, 0, -.10), (.054, .088, .185))
            else: c = smin(cone(q, (-.022, .070, .03), (-.022, .083, -.045), .020, .027), cone(q, (-.022, .083, -.045), (-.008, .071, -.100), .027, .013), .02); b = ell(p, (-.062, 0, -.03), (.056, .083, .088))
            if cut is None: c = smin(c, cone(q, (.052, .030, .088), (.050, .064, .040), .010, .013), .02); c = smin(c, cone(q, (.050, .064, .040), (.022, .078, -.020), .013, .017), .02)  # the sweep over the temples
            else: c = smin(cone(q, (-.030, .058, .02), (-.030, .064, -.070), .017, .019), cone(q, (-.030, .064, -.070), (-.022, .062, -.118), .019, .010), .02); b = ell(p, (-.058, 0, -.045), (.050, .070, .085))
            d = smin(d, smin(c, b, .03) - g, .018)
        return d
    V, F = mesh_field(f, (-.17, -.15, -.33), (.15, .15, .17), .0032); out = fn(V, False) > -.0006; out &= V[:, 2] < .2
    if cut: out &= cut(V) > .0
    V, F, _ = keep_faces(V, F, out); B = bedges(F); B = np.concatenate([B, B[:, ::-1]]); fx = np.ones(len(V), bool); fx[B.ravel()] = False; V = laplace(V, B, 6, .5, fx); V, F = decimate(V, F, 3600 if long else 2400); T = tris(F); N = vnormals(V, T); fc = V[T].mean(1); fnm = norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]))
    if long: th = np.arctan2(V[:, 1], V[:, 0] + .02); e = th[T]; e[(e.max(1) - e.min(1) > np.pi)[:, None] & (e < 0)] += 2 * np.pi; uv = np.stack([e * .09, V[T][..., 2]], -1); top = fnm[:, 2] > .8; uv[top] = np.stack([V[T[top]][..., 0], np.abs(V[T[top]][..., 1])], -1)
    else: a = np.arctan2(V[:, 2] - .01, V[:, 1]); e = a[T]; e[(e.max(1) - e.min(1) > np.pi)[:, None] & (e < 0)] += 2 * np.pi; uv = np.stack([e * .085, V[T][..., 0]], -1); bk = fnm[:, 0] < -.65; uv[bk] = V[T[bk]][..., 1:]
    uv = uv / A(.16, .16); uv[..., 0] = np.abs((uv[..., 0] * .5) % 1 - 0) ; uv = wrap_cell(uv, (0, 0, .5, 1)); P = [Part(V, T, uv, 'Hair')]
    # cards
    ar = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1); n = int((420 if long else 520) * cards); I = rng.choice(len(T), n, p=ar / ar.sum()); b = rng.dirichlet((1, 1, 1), n); p = (V[T[I]] * b[..., None]).sum(1); nn = norm((N[T[I]] * b[..., None]).sum(1))
    fl = hair_flow(p, st, part); fl += rng.normal(0, .16 if long else .22, fl.shape); fl = norm(fl - (fl * nn).sum(1, keepdims=True) * nn); sd = np.cross(nn, fl); L = (rng.uniform(.05, .09, n) if long else rng.uniform(.018, .034, n) * (1.35 if st == 'fringe' else 1) * vol)[:, None]; w = (rng.uniform(.010, .018, n) if long else rng.uniform(.010, .016, n))[:, None]
    if cut: g = cut(p) > .004; p, nn, fl, sd, L, w = p[g], nn[g], fl[g], sd[g], L[g], w[g]; n = len(p)
    k = 3; X = []; bv = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(t) for t in T.tolist()]); c = p - nn * .0022
    for i in range(k + 1):
        X += [c - sd * w * .5, c + sd * w * .5]
        if i == k: break
        c = c + fl * L / k
        for j in range(n):  # lie along the shell; hang free once past its edge
            q, m, _, dist = bv.find_nearest(Vector(c[j])); q, m = np.array(q), np.array(m); o = c[j] - q
            if abs(o @ m) > .75 * dist: c[j] = q + m * (.0012 + .0022 * (i + 1) * (.6 if long else 1.3)); fl[j] = norm(fl[j] - (fl[j] @ m) * m + (A(0, 0, -.25) if long else 0))
            else: fl[j] = norm(fl[j] + A(0, 0, -.45 if long else -.1))
    X = np.stack(X, 1); face = ((X[..., 0] > .045) & (np.abs(X[..., 1]) < .056) & (X[..., 2] > -.12) & (hairline(X, h['line']) < -.006)).any(1); X, nn, n = X[~face], nn[~face], int((~face).sum())  # no loose strand across the face
    Q = tris([(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(k)]); TT = (Q[None] + np.arange(n)[:, None, None] * 2 * (k + 1)).reshape(-1, 3); r = rng.integers(0, 4, n); u0 = .5 + r * .125
    uvv = np.stack([np.stack([u0 + (j % 2) * .125, np.full(n, 1 - (j // 2) / k)], -1) for j in range(2 * (k + 1))], 1).reshape(-1, 2); P.append(Part(X.reshape(-1, 3), TT, uvv[TT], 'Hair', N=np.repeat(norm(nn + A(0, 0, .15)), 2 * (k + 1), 0)))
    s = h.get('hs', 1)
    for q in P: q.V = q.V * s + sk.eye; q.W = head_weights(sk, q.V) if st == 'long' else only('head', len(q.V))
    return P
def wrap_cell(uv, box):  # repeat inside a cell by mirroring, so no triangle straddles its edge
    c = np.floor(uv.mean(1, keepdims=True)); q = np.clip(uv - c, -.0, 1.0); return A(box[0], box[1]) + (q * .98 + .01) * A(box[2], box[3])
def hair_picture(col, n=512, grey=0):  # left half: solid strands; right half: four strand cards with alpha
    rng = np.random.default_rng(11); x = np.arange(n) / n; y = np.arange(n) / n; X, Y = np.meshgrid(x, y); g = lambda f, o, s: noise(np.stack([X * f + .02 * np.sin(Y * 7) * f * .3, Y * s, 0 * X], -1), 1, o); st = .5 * g(160, 1, 3) + .3 * g(340, 2, 5) + .35 * g(48, 3, 2)
    c = np.ones((n, n, 4)); c[..., :3] = A(*col) * (1 + (.55 - .25 * float(np.mean(col))) * st)[..., None]
    if grey: c[..., :3] = lerp(c[..., :3], A(.62, .61, .60), (grey * smooth(.05, .5, g(230, 7, 2.5)))[..., None])
    c[:, n // 2:, :3] *= (1.12 - .22 * (1 - Y[:, n // 2:]))[..., None]; al = np.ones((n, n)); u = (X[:, n // 2:] * 8) % 1; k = noise(np.stack([X[:, n // 2:] * 210, Y[:, n // 2:] * 2.0, 0 * u], -1), 1, 5) * .5 + .5; v = Y[:, n // 2:]; al[:, n // 2:] = smooth(.0, .16, u) * smooth(1, .84, u) * smooth(-.06, .06, k - .12 - .80 * v ** 1.25); c[..., 3] = al
    return np.clip(c, 0, 1), normal_map(st * .00030, .16 / n * 2, .16 / n, .8)

# ---- hands: local axes X towards the thumb, Y out of the palm, Z towards the finger tips
def hand_field(curl=(22, 32, 22), spread=.7, thumb=.35):
    fg = []
    for i, (x, z, L, r) in enumerate(((.029, .090, .074, .0086), (.0095, .094, .083, .0088), (-.0100, .090, .077, .0083), (-.0280, .082, .060, .0074))):
        p = A(x, 0, z); a = 0; q = [p]; k = 1 + .12 * i
        for j, f in enumerate((.46, .30, .24)): a += curl[j] * k; p = p + A(x * .06 * spread * (1 if j == 0 else .3), math.sin(rad(a)), math.cos(rad(a))) * L * f * 1.05; q.append(p)
        fg.append((q, r))
    th = [A(.019, .008, .018), A(.042, .013 + .010 * thumb, .050), A(.052 - .012 * thumb, .018 + .020 * thumb, .080), A(.053 - .030 * thumb, .022 + .024 * thumb, .104 - .006 * thumb)]
    def f(P):
        d = cone(P, (0, 0, -.06), (0, .001, .012), .029, .0275, ((0, 1, 0), .74))
        for q, r in fg: b = q[0]; d = smin(d, cone(P, (b[0] * .62, .002, .012), b, .0145, .0118), .016)
        d = smin(d, ell(P, (.022, .011, .036), (.016, .013, .028)), .014); d = smin(d, ell(P, (-.022, .010, .040), (.012, .010, .030)), .014); d = smin(d, cone(P, th[0], th[1], .0130, .0115), .012); e = smin(cone(P, th[1], th[2], .0112, .0096), cone(P, th[2], th[3], .0098, .0078), .004); d = smin(d, e, .006)
        for q, r in fg:
            e = smin(cone(P, q[0], q[1], r * 1.12, r), cone(P, q[1], q[2], r * 1.02, r * .92), .004); e = smin(e, cone(P, q[2], q[3], r * .95, r * .78), .004); d = smin(d, e, .0035)
        return d
    return f
def build_hand(sk, n, k=1.0, grip=False, mat='Skin', box=HAND, tri=1150):
    f = hand_field((62, 78, 48), .2, .9) if grip else hand_field(); V, F = mesh_field(f, (-.06, -.05, -.06), (.085, .10, .21), .0024); V, F, _ = keep_faces(V, F, V[:, 2] > -.045); V, F = decimate(V, F, tri); T = tris(F); uv = fit_uv(V, T, box); a = sk.arm; t = A(1, 0, 0) - a[0] * a; t /= np.linalg.norm(t); nn = np.cross(a, t)
    G = sk.J['handL'] + (V * k) @ np.stack([t, nn, a]); q = sk.J['handL']; w = smooth(-.03, .01, V[:, 2] * k); W = np.zeros((len(G), len(BONES)))
    if n == 'R': G = G * A(1, -1, 1); T = T[:, ::-1]; uv = uv[:, ::-1]
    W[:, BI['hand' + n]] = w; W[:, BI['farm' + n]] = 1 - w; return Part(G, T, uv, mat, W)

# ---- shoes
SHOE = {  # heights along the shoe: heel to toe; sole = (heel, waist, ball, toe spring)
    'sneaker': dict(top=[.066, .094, .100, .080, .062, .052, .040], sole=(.030, .026, .022, .010), grow=.0045, wide=1.05),
    'derby': dict(top=[.060, .084, .090, .070, .050, .041, .030], sole=(.026, .012, .010, .008), grow=.0035, wide=.98),
    'boot': dict(top=[.07, .11, .125, .088, .060, .050, .038], sole=(.030, .020, .018, .009), grow=.005, wide=1.04, shaft=.17, sr=.050),
    'ankle': dict(top=[.07, .11, .122, .080, .050, .040, .028], sole=(.038, .012, .008, .006), grow=.002, wide=.92, shaft=.155, sr=.043)}
def build_shoes(sk, kind, cu, cs, cl=None, low=False):
    s = dict(SHOE[kind]);
    if low and 'shaft' in s: s['shaft'] = .135; s['sr'] -= .004
    ax = sk.J['footL'][0]; ay = sk.J['footL'][1]; L = .288 * sk.p.get('foot', 1) * (.97 if kind == 'ankle' else 1); x0 = ax - .062; K = [0, .12, .30, .46, .66, .85, 1.0]; k = sk.p.get('foot', 1)
    hw = lambda u: spline([0, .04, .12, .28, .45, .66, .84, .94, 1.0], np.array([.020, .028, .0325, .0325, .0365, .0470, .0420, .0300, .012]) * s['wide'] * k, u); yc = lambda u: spline([0, .3, .7, .9, 1], [0, .001, .004, -.001, -.006], u) + ay
    sb = lambda u: spline([0, .75, .9, 1], [0, 0, s['sole'][3] * .4, s['sole'][3] * 1.3], u); st = lambda u: spline([0, .25, .40, .66, .9, 1], [s['sole'][0], s['sole'][0], s['sole'][1], s['sole'][2], s['sole'][2] + s['sole'][3] * .4, s['sole'][2] + s['sole'][3]], u)
    def up(P):
        u = np.clip((P[..., 0] - x0) / L, 0, 1); ex = np.abs(P[..., 0] - x0 - u * L); y = P[..., 1] - yc(u); zs = st(u) - .004; h = spline(K, s['top'], u) - zs; w = hw(u); z = P[..., 2] - zs; q = np.hypot(y, np.maximum(z, 0)) + 1e-9; g = ((np.abs(y) / w) ** 2.5 + (np.maximum(z, 0) / h) ** 2.1) ** (1 / 2.3); d = q * (1 - 1 / np.maximum(g, .05)); d = np.where(d > 0, np.hypot(d, ex), d + ex)
        if s.get('shaft'): c = cone(P, (ax - .010, ay, .06), (ax - .012, ay, s['shaft']), s['sr'] * .96, s['sr']); c += .0012 * np.sin(P[..., 2] * 190 + 3 * noise(P, 18)) * smooth(.16, .09, P[..., 2]); d = smin(d, np.maximum(c, P[..., 2] - s['shaft']), .025)
        else: d = smin(d, cone(P, (ax - .004, ay, .06), (ax - .008, ay, .105), .036, .036), .02)
        d += .0010 * np.exp(-((u - .62) / .06) ** 2) * np.sin(u * 190) * smooth(.03, .05, P[..., 2]); return np.maximum(d, -z)
    def so(P):
        u = np.clip((P[..., 0] - x0) / L, 0, 1); ex = np.abs(P[..., 0] - x0 - u * L); y = np.abs(P[..., 1] - yc(u)); a, b = sb(u), st(u); d = np.maximum(y - hw(u) - s['grow'] * smooth(0, .05, u), ex); d = np.where(y - hw(u) > 0, np.hypot(np.maximum(y - hw(u), 0), ex) - s['grow'], ex - s['grow'] * .8 + np.minimum(y - hw(u), 0) * .2); m = np.abs(P[..., 2] - (a + b) / 2) - (b - a) / 2
        ar = smooth(.28, .31, u) * smooth(.52, .44, u) * (.55 if kind in ('ankle', 'derby') else .12); m = np.maximum(m, a + (b - a) * ar - P[..., 2]); return smax(d, m, .004)
    out = []
    for f, c, tri, hi, v in ((up, cu, 1000, .22, .0042), (so, cs, 560, .06, .0036)):
        V, F = mesh_field(f, (x0 - .02, ay - .08, -.008), (x0 + L + .02, ay + .08, hi), v); V, F = decimate(V, F, tri); T = tris(F)
        for n in 'LR':
            G = V if n == 'L' else V * A(1, -1, 1); t = T if n == 'L' else T[:, ::-1]; W = np.zeros((len(G), len(BONES))); b = smooth(sk.J['toeL'][0] - .022, sk.J['toeL'][0] + .018, G[:, 0]); W[:, BI['toe' + n]] = b; W[:, BI['foot' + n]] = 1 - b; hi2 = smooth(.10, .17, G[:, 2]) * .55; W *= (1 - hi2)[:, None]; W[:, BI['shin' + n]] = hi2; out.append(Part(G, t, fit_uv(G, t, cell(c)), 'Gear', W))
    if cl is not None:
        for i in range(5):
            u = .36 + .055 * i; x = x0 + u * L; z = float(spline(K, s['top'], u)); y = float(yc(u)); w = .021 - .001 * i; V, T = tube([A(x + .004 * j, y + w * a, z + .003 - .011 * a * a) for j, a in enumerate(np.linspace(-1, 1, 6))], .0024, 5)
            for n in 'LR': G = V if n == 'L' else V * A(1, -1, 1); t = T if n == 'L' else T[:, ::-1]; out.append(Part(G, t, fit_uv(G, t, cell(cl)), 'Gear', only('foot' + n, len(G))))
    return out
def tube(path, r, n=6, cap=True, sq=None):  # -> verts, tris along a path; r may vary
    P = np.asarray(path, float); r = np.broadcast_to(r, len(P)); t = norm(np.gradient(P, axis=0)); u = A(0, 0, 1) if abs(t[0][2]) < .8 else A(1, 0, 0); V = []
    for i in range(len(P)):
        u = u - (u @ t[i]) * t[i]; u /= np.linalg.norm(u); w = np.cross(t[i], u); a = np.arange(n) * 2 * np.pi / n; V.append(P[i] + r[i] * (np.cos(a)[:, None] * u * (sq or 1) + np.sin(a)[:, None] * w))
    V = np.concatenate(V); F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(P) - 1) for j in range(n)]
    if cap: F += [tuple(range(n))[::-1], tuple(range(len(V) - n, len(V)))]
    return V, tris(F)


# ------------------------------------------------------------------ body and clothes as fields in the rest pose
class Body:
    def __init__(s, sk):
        p, H, k = sk.p, sk.H, sk.sole; s.sk = sk; z = lambda f: f * H + k; S = p['shoulder']; cw, cd, ww, wd, hw, hd, bl, bu = p['m']; s.m = p['m']
        s.rows = np.array([(z(.435), .40 * hd, .46 * hd, .84 * hw, -.004), (z(.475), .46 * hd, .55 * hd, .98 * hw, -.004), (z(.512), .46 * hd + bl * .35, .58 * hd, hw, -.004), (z(.56), .48 * hd + bl * .8, .50 * hd, .5 * hw + .5 * max(ww, hw * .92), -.004),
            (z(.615), .52 * wd + bl, .48 * wd, ww, -.004), (z(.675), .50 * lerp(wd, cd, .5) + bl * .55 + bu * .2, .50 * lerp(wd, cd, .6), lerp(ww, cw, .62), -.010), (z(.727), .52 * cd + bu, .50 * cd, cw, -.014), (z(.772), .46 * cd + bu * .35, .51 * cd, cw * 1.02, -.018),
            (z(.796), .37 * cd, .45 * cd, S * .86, -.022), (z(.821), .27 * cd, .36 * cd, S * .60, -.026), (z(.846), .062, .066, .070, -.030), (z(.90), .056, .056, .054, -.022)])
        t = p.get('limb', 1); s.ar = np.array([.056, .044, .041, .028]) * t * p.get('armk', 1); s.lr = np.array([.082, .056, .050, .037]) * t
    def torso(s, P, e=0): R = s.rows.copy(); R[:, 1:4] += e; return loft(P, R)
    def arm(s, P, r=None): J = s.sk.J; r = s.ar if r is None else r; return smin(cone(P, J['uarmL'] - A(0, .018, .022), J['farmL'], r[0] * .94, r[1]), cone(P, J['farmL'], J['handL'], r[2], r[3]), .015)
    def leg(s, P, e=0):
        J, r = s.sk.J, s.lr + e; h, k, a = J['thighL'], J['shinL'], J['footL']; d = smin(cone(P, h + A(.004, .004, -.02), k + A(-.002, 0, .03), r[0], r[1]), cone(P, k, a + A(0, 0, .02), r[2], r[3]), .03); c = lerp(k, a, .30); return smin(d, ell(P, c + A(-.020, .004, 0), (.043 + e, .044 + e, .115)), .03)
    def foot(s, P): J = s.sk.J; a, t = J['footL'], J['toeL']; g = {'boot': .011, 'ankle': .001}.get(s.sk.p['shoe'], .002); return smin(cone(P, a + A(-.02, 0, -.035), t + A(.035, 0, .012), .040, .032), cone(P, a, a + A(-.006, 0, .075), .040 + g, .042 + g), .02)
    def all(s, P): p = mir(P); d = smin(s.torso(p), s.leg(p), .02); d = smin(d, s.arm(p), .03); return np.minimum(d, s.foot(p))
    def collider(s): J = s.sk.J; V, F = mesh_field(s.all, (-.25, -.62, -.01), (.32, .62, J['head'][2] - .02), .016); W = s.sk.weights(V, s.arm, s.torso, foot=True); return V, F, W

class Coat:  # any upper garment; style decides collar, front and surface
    def __init__(s, b, c):
        s.b, s.c = b, c; sk = b.sk; H, k = sk.H, sk.sole; z = lambda f: f * H + k; e = c['ease']; R = b.rows.copy(); hem = s.hem = c['hem']; fl = c.get('flare', .02); s.zs = z
        e2 = np.interp(R[:, 0], [z(.50), z(.62), z(.72), z(.80), z(.846)], [e, e * 1.05, e * .9, min(e, .018), .010]); R[:, 1:4] += e2[:, None]
        if c.get('boxy'): m = R[:, 0] < z(.70); top = R[R[:, 0] > z(.72)][0]; R[m, 3] = lerp(R[m, 3], np.maximum(R[m, 3], top[3]), c['boxy']); R[m, 1] = np.maximum(R[m, 1], lerp(R[m, 1], top[1], c['boxy'])); R[m, 2] = np.maximum(R[m, 2], lerp(R[m, 2], top[2] * .97, c['boxy']))
        if c.get('waist'): R[:, 1:4] -= (c['waist'] * np.exp(-((R[:, 0] - z(.615)) / .07) ** 2))[:, None]
        q = R[R[:, 0] >= z(.50)]; h = q[0]; low = [(hem - .08, h[1] + fl * 1.15, h[2] + fl * 1.1, h[3] + fl, h[4]), (hem, h[1] + fl, h[2] + fl, h[3] + fl * .9, h[4])] if hem < z(.50) - .05 else [(hem - .08, h[1] - .01, h[2] - .01, h[3] - .012, h[4])]
        s.R = np.array(low + [r for r in q if r[0] > hem + .03]); r = c.get('sleeve', (.074, .064, .056)); r = (r[0] - .005, r[1], r[2]); s.sr = r; J = sk.J; s.S, s.E, s.Wr = J['uarmL'], J['farmL'], J['handL']; s.cuff = np.linalg.norm(s.Wr - s.S) + c.get('cuff', .015)
        ph = np.array([np.pi, 0.]); s.npl = tuple(s.ring(ph))
    def torso(s, P): return loft(P, s.R, 2.25)
    def arm(s, P): r = s.sr; a = s.b.sk.arm; return smin(cone(P, s.S - A(.0, .020, .024), s.E, r[0], r[1]), cone(P, s.E, s.Wr + a * .10, r[1], r[2]), .02) + (.011 if s.c['style'] != 'lapel' else .0) * smooth(s.cuff - .055, s.cuff - .01, (P - s.S) @ a)
    def f(s, P): p = mir(P); return smin(s.torso(p), s.arm(p), .045)
    def alongarm(s, P): return (mir(P) - s.S) @ s.b.sk.arm
    def armshare(s, P): p = mir(P); return smooth(-.012, .012, s.torso(p) - s.arm(p))
    def neck(s, P): x = P[..., 0] + .030; k = s.c.get('neckw', 1); r = np.sqrt((x / np.where(x > 0, .080, .062)) ** 2 + (P[..., 1] / .078) ** 2 + 1e-9); return np.where(P[..., 2] > s.zs(.77), (k - r) * .07, -.07)
    def ring(s, ph, off=0):  # the neck edge by bearing: where the coat meets an upright oval round the neck
        k = s.c.get('neckw', 1); r = k / np.sqrt((np.cos(ph) / np.where(np.cos(ph) > 0, .080, .062)) ** 2 + (np.sin(ph) / .078) ** 2); p = np.stack([-.030 + r * np.cos(ph), r * np.sin(ph), 0 * ph], -1); lo, hi = np.full(len(ph), s.zs(.77)), np.full(len(ph), s.zs(.90))
        for _ in range(18): m = (lo + hi) / 2; p[:, 2] = m; i = s.f(p) < off; lo, hi = np.where(i, m, lo), np.where(i, hi, m)
        p[:, 2] = lo; return p
    def vee(s, P): zb = s.c.get('vee'); return None if zb is None else np.where(P[..., 0] > -.01, ((P[..., 2] - s.zs(zb)) * s.c.get('veek', .30) - np.abs(P[..., 1])), -1)
    def trim(s, V, F, detail=False):
        V, F = cut(V, F, lambda P: s.hem - P[..., 2]); V, F = cut(V, F, s.neck); V, F = cut(V, F, lambda P: np.where(s.armshare(P) > .4, s.alongarm(P) - s.cuff, -1.))
        if s.c.get('vee'): V, F = cut(V, F, s.vee)
        return V, F
    def mesh(s, vox, fn=None, relax=3): H = s.b.sk.H; V, F = mesh_field(fn or s.f, (-.36, -.75, s.hem - .06), (.38, .75, H * .93), vox, relax); return s.trim(V, F)
def bedges(F):  # border edges
    E = {}
    for f in F:
        for i in range(len(f)): a, b = f[i], f[(i + 1) % len(f)]; E[(a, b)] = 1
    return np.array([e for e in E if (e[1], e[0]) not in E], int).reshape(-1, 2)
def cut(V, F, g):  # remove where g > 0 and pull the new border onto g = 0
    old = set(map(int, bedges(F).ravel())); d = g(V); F = [f for f in F if np.mean([d[i] for i in f]) < 0]; u = np.unique([i for f in F for i in f]); ix = np.full(len(V), -1); ix[u] = np.arange(len(u)); old = {ix[i] for i in old if ix[i] >= 0}; V = V[u]; F = [tuple(int(ix[i]) for i in f) for f in F]
    B = bedges(F); m = np.array(sorted(set(map(int, B.ravel())) - old), int)
    if len(m) == 0: return V, F
    fx = np.ones(len(V), bool); fx[m] = False; e = .001
    for _ in range(4):
        V = laplace(V, B, 1, .5, fx); q = V[m]; d = g(q); G = np.stack([(g(q + e * np.eye(3)[i]) - g(q - e * np.eye(3)[i])) / (2 * e) for i in range(3)], -1); l = (G ** 2).sum(-1); ok = (np.abs(d) < .05) & (l > .05); st = np.where(ok, d / np.maximum(l, .05), 0); V[m] = q - np.clip(st, -.02, .02)[:, None] * G
    return V, F
def slit(V, F, where, axis=1):  # open a slit along the plane y = 0 where where(V) holds
    V = V.copy(); s = np.array([np.mean(V[list(f), 1]) > 0 for f in F]); L = {i for f, q in zip(F, s) if q for i in f}; R = {i for f, q in zip(F, s) if not q for i in f}; ok = where(V); m = sorted(i for i in L & R if ok[i]); V[m, 1] = 0
    if len(m) < 3: return V, F
    top = max(m, key=lambda i: V[i, 2]); m = [i for i in m if i != top]; nw = {i: len(V) + k for k, i in enumerate(m)}; V = np.concatenate([V, V[m]]); return V, [tuple(nw.get(i, i) for i in f) if q else f for f, q in zip(F, s)]

class Legs:  # trousers or skirt
    def __init__(s, b, c): s.b, s.c = b, c; sk = b.sk; s.J = sk.J; s.top = .635 * sk.H + sk.sole; s.hem = c['hem']
    def f(s, P):
        p = mir(P); b, c, J = s.b, s.c, s.J; e = c.get('ease', .012); t = b.torso(p, e * .8)
        if c['kind'] == 'skirt':
            R = b.rows.copy(); R[:, 1:4] += e; q = R[R[:, 0] >= b.sk.H * .505 + b.sk.sole]; h = q[0]; fl = c.get('flare', .02); R = np.array([(s.hem - .08, h[1] + fl * 1.1, h[2] + fl * 1.1, h[3] + fl, h[4])] + list(q)); return loft(p, R, 2.2)
        h, k, a = J['thighL'], J['shinL'], J['footL']; r = c['r']; d = smin(cone(p, h + A(.002, .006, -.01), k, r[0], r[1]), cone(p, k, a + A(.012, 0, -.10), r[1], r[2]), .02); d = smax(d, lerp(.0065, -.02, smooth(b.sk.H * .42 + b.sk.sole, b.sk.H * .485 + b.sk.sole, p[..., 2])) - p[..., 1], .012); return smin(t, d, .035 * 1.0)
    def mesh(s, vox):
        V, F = mesh_field(s.f, (-.3, -.36, s.hem - .06), (.36, .36, s.top + .05), vox, 3); V, F = cut(V, F, lambda P: P[..., 2] - s.top)
        return cut(V, F, lambda P: s.hem - P[..., 2] + (s.c.get('break', .012) * smooth(-.05, .06, P[..., 0]) if s.c['kind'] != 'skirt' else 0))


# ------------------------------------------------------------------ draping
STEP, WARM = 3, 24; CYC = 12 * STEP
PARENT = dict(spine='pelvis', chest='spine', neck='chest', head='neck', **{a + n: b + (n if b not in ('chest', 'pelvis') else '') for n in 'LR' for a, b in (('uarm', 'chest'), ('farm', 'uarm'), ('hand', 'farm'), ('thigh', 'pelvis'), ('shin', 'thigh'), ('foot', 'shin'), ('toe', 'foot'))})
def between(sk, A_, B_, t):  # turn every bone part of the way, keeping bone lengths
    M = {}
    for b in BONES:
        Q = A_[b][0].T @ B_[b][0]; an = math.degrees(math.acos(max(-1, min(1, (np.trace(Q) - 1) / 2)))); ax = A(Q[2, 1] - Q[1, 2], Q[0, 2] - Q[2, 0], Q[1, 0] - Q[0, 1]); r = A_[b][0] @ (Raxis(ax, an * t) if an > .01 else np.eye(3)); q = PARENT.get(b); M[b] = (r, lerp(A_[b][1], B_[b][1], t) if q is None else M[q][0] @ (sk.J[b] - sk.J[q]) + M[q][1])
    return M
def timeline(sk):  # frames of the drape: rest -> walk phase 0, one lap to settle, one lap to keep, then into the standing pose
    P = {f: sk.walk(f / CYC) for f in range(CYC)}; st = sk.stand(); rest = {b: (np.eye(3), sk.J[b]) for b in BONES}; e = lambda t: t * t * (3 - 2 * t)
    T = [between(sk, rest, P[0], e(i / WARM)) for i in range(WARM)] + [P[f % CYC] for f in range(2 * CYC + 11)] + [between(sk, P[10], st, e((i + 1) / 20)) for i in range(20)] + [st] * 34
    keep = {'Walk_%02d' % i: WARM + CYC + i * STEP for i in range(12)}; keep['Stand'] = len(T) - 1; return P, st, T, keep
def frames(sk, V, W, tl):  # a skinned mesh on every frame
    T = tl[2]; done = {id(M): None for M in T}
    for M in T:
        if done[id(M)] is None: done[id(M)] = skin(V, W, M, sk.J).astype(np.float32)
    return np.array([done[id(M)] for M in T], np.float32)
def pc2(fr, path): n, v, _ = fr.shape; open(path, 'wb').write(b'POINTCACHE2\0' + struct.pack('<iiffi', 1, v, 0., 1., n) + fr.astype('<f4').tobytes())
def moving(name, V, F, fr, tmp):
    o = bpy.data.objects.new(name, to_mesh(V, F, name)); bpy.context.scene.collection.objects.link(o); fn = os.path.join(tmp, name + '.pc2'); pc2(fr, fn); m = o.modifiers.new('c', 'MESH_CACHE'); m.cache_format = 'PC2'; m.filepath = fn; m.frame_start = 1; m.forward_axis, m.up_axis = 'POS_Y', 'POS_Z'; m.interpolation = 'NONE'; return o
def drape(V, F, fr, pin, colliders, keep, tmp, mass=.35, stiff=18, bend=2.0, grow=.0, dist=.004, quality=6, self_=False, every=False, reach=None):
    def hold(X, S):
        if reach is None: return X
        d = X - S; l = np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; return S + d / l * reach[:, None] * np.tanh(l / reach[:, None])
    sc = bpy.context.scene; sc.gravity = (0, 0, -9.81); sc.render.fps = 30; objs = []; t = time.time()
    for i, (cv, cf, cfr, th) in enumerate(colliders):
        o = moving('col%d' % i, cv, cf, cfr, tmp); m = o.modifiers.new('x', 'COLLISION'); o.collision.thickness_outer = th; o.collision.cloth_friction = 1.5; o.collision.damping = .5; objs.append(o)
    o = moving('cloth', V, F, fr, tmp); objs.append(o); g = o.vertex_groups.new(name='pin')
    for i, w in enumerate(pin):
        if w > .001: g.add([i], float(w), 'REPLACE')
    c = o.modifiers.new('cloth', 'CLOTH'); s = c.settings; s.quality = quality; s.mass = mass; s.air_damping = 1.2; s.bending_model = 'ANGULAR'; s.tension_stiffness = s.compression_stiffness = stiff; s.shear_stiffness = stiff * .4; s.bending_stiffness = bend; s.tension_damping = s.compression_damping = 8; s.shear_damping = 8; s.bending_damping = 1.0
    s.vertex_group_mass = 'pin'; s.pin_stiffness = 1.0; s.shrink_min = -grow; q = c.collision_settings; q.use_collision = True; q.distance_min = dist; q.collision_quality = 3; q.use_self_collision = self_; q.self_distance_min = .004
    c.point_cache.frame_start = 1; c.point_cache.frame_end = len(fr); out = {}; want = {f + 1: n for n, f in keep.items()}; al = []
    for f in range(1, len(fr) + 1):
        sc.frame_set(f)
        if f in want or every:
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); X = np.empty(len(V) * 3); e.data.vertices.foreach_get('co', X); X = X.reshape(-1, 3)
            X = hold(X, fr[f - 1])
            if every: al.append(X.astype(np.float32))
            if f in want: out[want[f]] = ease(X, F)
    for x in objs: me = x.data; bpy.data.objects.remove(x); bpy.data.meshes.remove(me)
    print('  draped %d verts over %d frames in %.0f s' % (len(V), len(fr), time.time() - t), flush=True); return out, np.array(al)
def ease(V, F, n=5):  # Taubin smoothing: takes out single-vertex jags, keeps the folds; borders stay
    E = edges(F); fx = np.zeros(len(V), bool); fx[np.unique(bedges(F))] = True
    B = bedges(F)
    for _ in range(n): V = laplace(V, E, 1, .50, fx); V = laplace(V, E, 1, -.52, fx); V = laplace(V, B, 1, .45, ~fx)
    return V
def bindto(V, gV, gT):  # hang points on a cloth mesh: barycentric foot + offset in the local frame
    bv = BVHTree.FromPolygons([tuple(v) for v in gV], [tuple(t) for t in gT.tolist()]); N = vnormals(gV, gT); I = np.zeros(len(V), int); B = np.zeros((len(V), 3)); O = np.zeros((len(V), 3))
    for i, v in enumerate(V):
        q, _, t, _ = bv.find_nearest(Vector(v)); a, b, c = gV[gT[t]]; q = np.array(q); M = np.stack([b - a, c - a], 1); w = np.linalg.lstsq(M, q - a, rcond=None)[0]; I[i] = t; B[i] = (1 - w.sum(), w[0], w[1])
    O = np.einsum('nij,nj->ni', tframe(gV, gT, N, I, B).transpose(0, 2, 1), V - (gV[gT[I]] * B[..., None]).sum(1)); return I, B, O
def tframe(V, T, N, I, B): n = norm((N[T[I]] * B[..., None]).sum(1)); e = V[T[I, 1]] - V[T[I, 0]]; e = norm(e - (e * n).sum(1, keepdims=True) * n); return np.stack([e, np.cross(n, e), n], -1)
def follow(b, V, T): I, B, O = b; N = vnormals(V, T); return (V[T[I]] * B[..., None]).sum(1) + np.einsum('nij,nj->ni', tframe(V, T, N, I, B), O)


# ------------------------------------------------------------------ cloth pictures (all patterns are computed)
def grid(n): y, x = np.mgrid[0:n, 0:n]; return (x + .5) / n, 1 - (y + .5) / n
def fabric(kind, col, n=512, size=.25, col2=None):
    x, y = grid(n); c = np.ones((n, n, 3)) * A(*col); big = tnoise(n, 9, 3) * .6 + tnoise(n, 21, 4) * .4; fine = np.random.default_rng(5).random((n, n)); fine = (fine + np.roll(fine, 1, 0) + np.roll(fine, 1, 1) + np.roll(fine, (1, 1), (0, 1))) / 2 - 1
    if kind == 'wool':  # melange coating with a faint diagonal
        tw = np.sin(2 * np.pi * (x + y) * 64); fz = tnoise(n, 150, 6, 1, .5); c *= (1 + .05 * big + .16 * fine + .035 * tw + .06 * fz)[..., None]; h = .00022 * fz + .00016 * tw + .00022 * fine + .0004 * big
    elif kind == 'nylon':  # padded jacket shell: smooth with fine crinkles
        r = 1 - np.abs(tnoise(n, 30, 7, 1, 1.7)); r2 = 1 - np.abs(tnoise(n, 60, 8, 1.5, 1)); c *= (1 + .03 * big + .03 * fine)[..., None]; h = .00012 * r ** 4 + .00005 * r2 ** 4 + .0008 * big
    elif kind == 'jersey':  # brushed sweatshirt
        k = np.sin(2 * np.pi * x * 128) * np.sin(2 * np.pi * (y * 96 + .5 * np.floor(x * 128 % 2))); fz = tnoise(n, 120, 6); c *= (1 + .04 * big + .11 * fine + .03 * k + .05 * fz)[..., None]; h = .00010 * k + .00016 * fz + .00016 * fine + .0007 * big
    elif kind == 'knit':  # stocking-stitch ribs
        N = 24; u = (x * N) % 1; v = (y * N * 1.25 + np.abs(u - .5) * 1.1) % 1; st = np.sin(np.pi * u) ** .6 * (.55 + .45 * np.sin(np.pi * v) ** .7); rib = .5 + .5 * np.cos(2 * np.pi * x * N / 4); c *= (.62 + .42 * st + .12 * rib + .10 * fine + .06 * big)[..., None]; h = .0016 * st + .0022 * rib
        if col2: b = ((y * 3) % 1 < .22)[..., None]; c = np.where(b, c / A(*col) * A(*col2), c)
    elif kind == 'print':  # headscarf: small flowers on a dark ground, scattered on a jittered lattice
        rng = np.random.default_rng(9); h = .00012 * np.sin(2 * np.pi * x * 170) * np.sin(2 * np.pi * y * 170) + .0008 * big; c *= (1 + .05 * fine + .08 * big)[..., None]
        for i in range(8):
            for j in range(8):
                cx, cy = (i + .5 * (j % 2) + .3 * rng.random()) / 8, (j + .3 * rng.random()) / 8; dx = (x - cx + .5) % 1 - .5; dy = (y - cy + .5) % 1 - .5; r = np.hypot(dx, dy) * 8; a = np.arctan2(dy, dx) + rng.random() * 6; pet = .25 + .045 * np.cos(5 * a); C = A(*(col2 or (.8, .3, .25))) * (1 if rng.random() < .6 else A(.9, .8, .75)); m = smooth(pet + .03, pet - .03, r)[..., None]; c = lerp(c, C, m); c = lerp(c, A(.85, .72, .35), smooth(.10, .07, r)[..., None]); lf = np.exp(-(((dx * 8 - .33) / .13) ** 2 + ((dy * 8 - .22) / .06) ** 2))[..., None]; c = lerp(c, A(.25, .36, .2), np.clip(lf * 1.4, 0, 1))
    elif kind == 'plaid':
        s = lambda t: (np.abs(((t * 2) % 1) - .5) < .13) * .5 + (np.abs(((t * 2) % 1) - .08) < .015) * .8; c = lerp(c, A(*(col2 or (.2, .2, .2))), np.clip(.55 * (s(x) + s(y)), 0, .9)[..., None]); c *= (1 + .10 * fine + .04 * big)[..., None]; h = .00016 * np.sin(2 * np.pi * (x + y) * 90) + .00015 * fine + .0004 * big
    return np.clip(c, 0, 1), normal_map(h, size / n, size / n)
def leg_picture(kind, col, L, n=1024):  # one trouser leg unrolled: u = .5 is the front, v = 0 the hem
    x, y = grid(n); g = np.stack([np.cos(2 * np.pi * x) * .08, np.sin(2 * np.pi * x) * .08, y * L], -1); fine = np.random.default_rng(6).random((n, n)); fine = (fine + np.roll(fine, 1, 0)) - 1; big = fbm(g, 9, 3); c = np.ones((n, n, 3)) * A(*col); W = .44; near = lambda t, w: np.exp(-(((x - t + .5) % 1 - .5) * W / w) ** 2); z = y * L
    if kind == 'denim':
        front = np.exp(-(((x - .5) / .13) ** 2)); f = .75 * front * smooth(.30, .55, y) * smooth(1.0, .7, y) + .55 * front * np.exp(-((y - .50) / .07) ** 2) + .25 * np.exp(-((x % 1 - .02) / .12) ** 2) * smooth(.5, .8, y); f *= .75 + .5 * big; tw = np.sin(2 * np.pi * (x * 230 + z / .0019 * .35)); sl = noise(np.stack([x * 400, y * 30, 0 * x], -1), 1, 3)
        c = lerp(c, c * .35 + A(.50, .56, .62) * .62, np.clip(f, 0, .8)[..., None]); c *= (1 + .10 * tw + .16 * fine + .12 * big + .12 * sl)[..., None]; h = .00013 * tw + .00010 * fine + .0005 * big
        for t, w in ((.75, .004), (.25, .004)): pk = np.sin(z * 520 + 2 * noise(g, 30)); m = near(t, w); c *= (1 + m * (.25 + .30 * pk))[..., None]; h += .0010 * m + .0005 * m * pk
        hem = smooth(.021, .019, z); st = np.exp(-((z - .018) / .0009) ** 2) * (np.sin(x * 2 * np.pi * 130) > -.3); c = lerp(c, A(.60, .42, .22), (st * .7)[..., None]); c *= (1 + hem * .10 * (1 + np.sin(x * 60)))[..., None]; h += hem * .0008
    else:  # wool or cotton trousers with side seams and a pressed crease
        tw = np.sin(2 * np.pi * (x * 180 + z * 420)); c *= (1 + .05 * tw + .13 * fine + .07 * big)[..., None]; h = .00008 * tw + .00008 * fine + .0004 * big; m = near(.75, .0014) + near(.25, .0014); c *= (1 - .30 * m)[..., None]; h -= .0006 * m; hem = np.exp(-((z - .035) / .0012) ** 2); c *= (1 - .10 * hem)[..., None]; h -= .0003 * hem
        if kind == 'crease': m = near(.5, .0022) * smooth(.95, .7, y); c *= (1 + .16 * m)[..., None]; h += .0016 * m
    dirt = smooth(.10, 0, z) * (.5 + .5 * big); c = lerp(c, A(.30, .28, .25), (dirt * .22)[..., None]); return np.clip(c, 0, 1), normal_map(h, W / n, L / n)
def gear_picture(cells, n=512, k=4):  # small atlas: every cell one plain material with its own grain
    C = np.ones((n, n, 3)) * .5; H = np.zeros((n, n)); m = n // k; X, Y = grid(m); g = np.stack([X, Y, 0 * X], -1)
    for i, (col, kind) in cells.items():
        r, q = (i // k) * m, (i % k) * m; b = fbm(g, 5, 4, i); f = noise(g, 60, i); c = np.ones((m, m, 3)) * A(*col)
        if kind == 'leather': c = c * (1 + (.16 * b + .10 * f) * (1.15 - max(col)))[..., None]; h = .00008 * f + .00025 * b
        elif kind == 'knit': s = np.sin(X * 2 * np.pi * 32); c = c * (.85 + .18 * s + .08 * f)[..., None]; h = .0009 * s
        elif kind == 'cloth': s = np.sin(X * 2 * np.pi * 42) * np.sin(Y * 2 * np.pi * 42); c = c * (1 + .08 * s + .08 * b)[..., None]; h = .0003 * s
        elif kind == 'rubber': c = c * (1 + .08 * b - .22 * smooth(.2, .0, Y))[..., None]; h = .0002 * f
        elif kind == 'stripe': s = (np.sin(X * 2 * np.pi * 4) > .2)[..., None]; c = np.where(s, c, c * .45 + .5); c = c * (1 + .06 * b)[..., None]; h = .0006 * b
        elif kind == 'zip': s = np.sin(Y * 2 * np.pi * 24); c = c * (.75 + .35 * s)[..., None]; h = .0008 * s
        else: c = c * (1 + .06 * b)[..., None]; h = .0002 * b
        C[r:r + m, q:q + m] = c; H[r:r + m, q:q + m] = h
    return np.clip(C, 0, 1), normal_map(H, .16 / m, .16 / m)


# ------------------------------------------------------------------ uv for clothes, in metres divided by the pattern size
def unwrap(e): e = e.copy(); m = (e.max(1) - e.min(1) > np.pi)[:, None] & (e < 0); e[m] += 2 * np.pi; return e
def coat_uv(c, V, T, size=.25):
    P = V[T]; fc = P.mean(1); arm = c.armshare(fc) > .5; m = mir(V); a = c.b.sk.arm; t1 = norm(np.cross(a, A(1, 0, 0))); t2 = np.cross(a, t1); q = m - c.S; e = np.arctan2(q @ t2, q @ t1); uvA = np.stack([unwrap(e[T]) * .062, -(q @ a)[T]], -1)
    e = np.arctan2(V[:, 1], V[:, 0] + .02); uv = np.stack([unwrap(e[T]) * .175, V[T][..., 2]], -1); n = norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])); top = np.abs(n[:, 2]) > .8; uv[top] = P[top][..., [1, 0]]; uv[arm] = uvA[arm]; return uv / size
def leg_uv(l, V, T):
    J = l.J; z = V[:, 2]
    if l.c['kind'] == 'skirt': e = np.arctan2(V[:, 1], V[:, 0]); return np.stack([unwrap(e[T]) * .19, V[T][..., 2]], -1) / .25
    s = np.where(V[T].mean(1)[:, 1] > 0, 1, -1)[:, None]; k = J['shinL'][2]; ax = lambda i: np.where(z > k, lerp(J['shinL'][i], J['thighL'][i], np.clip((z - k) / (J['thighL'][2] - k), 0, 1)), lerp(J['footL'][i], J['shinL'][i], np.clip((z - J['footL'][2]) / (k - J['footL'][2]), 0, 1))); cx, cy = ax(0), ax(1); e = np.arctan2(V[T][..., 1] * s - cy[T], V[T][..., 0] - cx[T]); return np.stack([unwrap(e) / (2 * np.pi) + .5, np.clip((z[T] - l.hem + .003) / (l.top - l.hem), .001, .999)], -1)


# ------------------------------------------------------------------ tailoring: everything sewn on to a garment
def project(fn, P, off, n=6):
    for _ in range(n): P = P - np.clip(fn(P) - off, -.03, .03)[:, None] * grad(fn, P)
    return P
def ray(fn, a, z, off=0, cx=-.02):  # surface point at bearing a (radians) and height z
    d = np.stack([np.cos(a), np.sin(a), 0 * a], -1); o = np.stack([0 * a + cx, 0 * a, z], -1); lo, hi = np.zeros_like(a), np.full_like(a, .42)
    for _ in range(18): m = (lo + hi) / 2; i = fn(o + d * m[:, None]) < off; lo, hi = np.where(i, m, lo), np.where(i, hi, m)
    return o + d * lo[:, None]
def sheet(X):  # grid (nu, nv, 3) -> verts, quads
    a, b, _ = X.shape; return X.reshape(-1, 3), [(i * b + j, (i + 1) * b + j, (i + 1) * b + j + 1, i * b + j + 1) for i in range(a - 1) for j in range(b - 1)]
def patch(c, y0, y1, z0, z1, off=.005, nu=8, nv=6, skew=0., taper=None, bulge=0):  # a flap or strip lying on the front, given by y and z
    u = np.concatenate([[0], np.linspace(0, 1, nu), [1]]); v = np.concatenate([[0], np.linspace(0, 1, nv), [1]]); U, W = np.meshgrid(u, v, indexing='ij'); y = lerp(y0, y1, U); z = lerp(z0, z1, W) + skew * (U - .5); o = np.full(U.shape, off) + bulge * np.sin(np.pi * U) * np.sin(np.pi * W); 
    if taper is not None: o *= lerp(taper, 1, U)
    o[0] = o[-1] = -.001; o[:, 0] = o[:, -1] = -.001; x = np.full(y.size, .0); p = np.stack([x, y.ravel(), z.ravel()], -1); lo, hi = np.full(y.size, -.04), np.full(y.size, .42)
    for _ in range(18): m = (lo + hi) / 2; q = p.copy(); q[:, 0] = m; i = c.torso(mir(q)) < o.ravel(); lo, hi = np.where(i, m, lo), np.where(i, hi, m)
    p[:, 0] = lo; V, F = sheet(p.reshape(U.shape + (3,))); T = tris(F); return V, orient(V, T, A(1, 0, 0))
def orient(V, T, d): n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]).sum(0); return T if n @ d > 0 else T[:, ::-1]
def side_patch(c, a0, a1, z0, z1, off, nu=7, nv=5, skew=0.):  # the same, placed by bearing: for pockets on the flank
    u = np.concatenate([[0], np.linspace(0, 1, nu), [1]]); v = np.concatenate([[0], np.linspace(0, 1, nv), [1]]); U, W = np.meshgrid(u, v, indexing='ij'); o = np.full(U.shape, off); o[0] = o[-1] = -.001; o[:, 0] = o[:, -1] = -.001; p = ray(lambda q: c.torso(mir(q)) - o.ravel(), np.radians(lerp(a0, a1, U)).ravel(), (lerp(z0, z1, W) + skew * (U - .5)).ravel()); V, F = sheet(p.reshape(U.shape + (3,))); T = tris(F); m = np.radians((a0 + a1) / 2); return V, orient(V, T, A(math.cos(m), math.sin(m), 0))
def disc(p, n, r, t=.004): n = n / np.linalg.norm(n); V, T = tube([p - n * .001, p + n * t * .7, p + n * t, p + n * t * .75], np.array([1, 1, .8, .35]) * r, 10); return V, T
def neck_ring(c, ph, off=0): return c.ring(ph, off)
def stand_collar(c, h=.065, th=.012, puff=.0, n=56, lean=.10, droop=.012):  # zip-up or knitted collar
    ph = np.linspace(-np.pi, np.pi, n, endpoint=False); B = neck_ring(c, ph, -.004); d = norm(np.stack([np.cos(ph), np.sin(ph), 0 * ph], -1)); up = np.stack([.18 * np.ones(n) * (np.cos(ph) < 2), 0 * ph, np.ones(n)], -1); hh = (h - droop * smooth(-.2, 1, np.cos(ph)))[:, None]; X = []
    for t, o in ((-.30, .004), (.0, .006), (.25, th * .75 + puff), (.55, th * .8 + puff * .5), (.62, th * .7 + puff * .4), (.85, th * .7 + puff), (1.0, th * .35), (1.0, -th * .4), (.7, -th * .75), (.2, -th * .6), (-.25, -th * .5)): X.append(B + up * hh * t + d * (o - lean * hh * max(t, 0)))
    X = np.stack(X, 1); X = np.concatenate([X, X[:1]]); V, F = sheet(X); return V, tris(F)
def lapels(c, wl=.082, wc=.066, st=.030, notch=True):  # stand, fall and lapels of a tailored coat, as one folded strip per side
    zb, k = c.zs(c.c['vee']), c.c.get('veek', .30); a, b = c.npl; z = np.linspace(zb, zb + .5, 200); P = ray(c.f, np.arctan2((z - zb) * k, .11 + 0 * z), z); y = (z - zb) * k
    p = np.stack([0 * z + .1, y, z], -1); lo, hi = np.full(200, -.03), np.full(200, .4)
    for _ in range(18): m = (lo + hi) / 2; p[:, 0] = m; i = c.f(p) < 0; lo, hi = np.where(i, m, lo), np.where(i, hi, m)
    p[:, 0] = lo; e = int(np.argmax(c.neck(p) > 0)) or 199; p = p[:e]; f1 = math.atan2(p[-1, 1], p[-1, 0] + .03); R = neck_ring(c, np.linspace(f1, np.pi, 60)); path = np.concatenate([p, R[1:]]); ln = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; sv = ln[e - 1] / ln[-1]
    S = np.unique(np.r_[np.linspace(0, sv, 17), np.linspace(sv, 1, 18), sv * .90, sv * .905, sv * .97, sv * .975]); X = np.stack([np.interp(S * ln[-1], ln, path[:, i]) for i in range(3)], -1); out = norm(np.stack([X[:, 0] + .03, X[:, 1], 0 * S], -1)); b2 = smooth(sv * .85, min(1, sv * 1.5), S)[:, None]; di = norm(A(0, .94, .16) * (1 - b2) + (out + A(0, 0, -.35)) * b2)
    w = np.interp(S / sv, [0, .12, .55, .90, .905, .97, .975, 1.2, 1 / sv], [.004, .030, wl * .8, wl, wl * .52 if notch else wl, wc * .62 if notch else wl, wc, wc, wc]); s = st * smooth(sv * .8, min(1, sv * 1.7), S); L = project(c.f, X + di * w[:, None], .007); rows = []; up = A(-.1, 0, 1)
    rows.append(X - out * .006 - A(0, 0, .02)); rows.append(X + up * (s * .6)[:, None] - out * .002); rows.append(X + up * s[:, None] + out * .001); T0 = X + up * (s + .003)[:, None] + out * .008; rows.append(T0)
    for t in (.3, .62, .9, 1.0): q = lerp(T0, L, t); g = project(c.f, q, .007); hang = t ** 1.5; q = lerp(q + (out * .010 + di * .002) * math.sin(math.pi * t), g + grad(c.f, g) * .004 * math.sin(math.pi * t), np.clip(hang + (1 - b2), 0, 1)); rows.append(q)
    rows.append(project(c.f, L - di * .003, .002)); G = np.stack(rows, 1); V, F = sheet(G); T = tris(F); n = vnormals(V, T); T = T if (n[:len(V) // 3] @ A(1, 0, 0)).mean() > 0 else T[:, ::-1]; V2 = V * A(1, -1, 1); return np.concatenate([V, V2]), np.concatenate([T, T[:, ::-1] + len(V)])
def wrap_ring(c, spec, cx=-.022):  # scarf or lowered hood: soft rolls lying round the neck. spec: list of (R front, R back, r front, r back, dz front, dz back)
    a, b = c.npl; zc = lambda x: a[2] + (x - a[0]) * (b[2] - a[2]) / (b[0] - a[0])
    def f(P):
        x, y, z = P[..., 0] - cx, P[..., 1], P[..., 2]; r = np.hypot(x, y); ph = np.arctan2(y, x); k = .5 - .5 * np.cos(ph); d = None
        for i, (Rf, Rb, rf, rb, zf, zb) in enumerate(spec):
            R = lerp(Rf, Rb, k); q = lerp(rf, rb, k) * (1 + .10 * np.sin(ph * 3 + i * 2)); dz = z - zc(P[..., 0]) - lerp(zf, zb, k) - .006 * np.sin(ph * 2 + 1.7 * i); e = np.hypot(r - R, dz * .82) - q; w = np.arctan2(dz, r - R); e += .10 * q * np.sin(w * 5 + ph * (2.2 + i) + 2.5 * noise(P, 14, i)) + .0016 * noise(P, 70, i); d = e if d is None else smin(d, e, .007)
        return d
    return f
def mesh_part(f, lo, hi, vox, tri, relax=0): V, F = mesh_field(f, lo, hi, vox, relax); V, F = decimate(V, F, tri); return V, tris(F)
def tail(c, y0, z0, z1, w, lean=.0, off=.012, th=.007):  # hanging end of a scarf, resting on the chest
    n = 15; m = 7; X = []
    for j, (s, o) in enumerate([(-1, 0), (-1, 1), (-.6, 1.25), (-.2, .95), (.2, 1.3), (.6, .95), (1, 1.1), (1, 0)]):
        z = np.linspace(z0, z1, n); y = y0 + lean * np.linspace(0, 1, n) + s * w * .5 * (1 - .12 * np.sin(np.linspace(0, 6, n))); p = np.stack([0 * z + .05, y, z], -1); lo, hi = np.full(n, -.04), np.full(n, .42); t = off + th * o
        for _ in range(18): q = (lo + hi) / 2; p[:, 0] = q; i = c.torso(mir(p)) < t; lo, hi = np.where(i, q, lo), np.where(i, hi, q)
        p[:, 0] = lo; X.append(p)
    V, F = sheet(np.stack(X, 1)); return V, orient(V, tris(F), A(1, 0, 0))

# ---- headwear, in head coordinates
def beanie(fn, slouch=.0, cuff=True):
    pl = lambda p: p[..., 2] - np.interp(p[..., 0], [-.11, -.02, .02, .10], [-.038, -.022, .010, .040])
    def f(p):
        g = pl(p); t = .0065 + .006 * smooth(.02, .09, g); d = fn(p, False); q = ell(p, (-.012, 0, .040), (.107, .088, .098)); d = np.minimum(smax(d, -g - .02, .01), q) ; d = smin(d, ell(p, (-.030 - slouch, 0, .098 + slouch * .4), (.062, .055, .030 + slouch * .8)), .03); a = np.arctan2(p[..., 1], p[..., 0] + .012); d = d - t + .0010 * np.cos(a * 46) + .0022 * noise(p, (16, 16, 40), 4)
        if cuff: d = np.minimum(d, d - .0055 * smooth(.052, .047, g) * smooth(-.004, .004, g))
        return smax(d, -g, .006)
    return f, lambda p: np.where(pl(p) < -.003, .02, -1.)
def flat_cap(fn):
    pl = lambda p: p[..., 2] - np.interp(p[..., 0], [-.11, .02, .10], [.004, .030, .046])
    def f(p):
        g = pl(p); d = smin(fn(p, False), ell(p, (-.012, 0, .040), (.104, .083, .088)), .02) - .006; c = ell(p, (.006, 0, .088), (.122, .101, .034), Ry(9)); c = smin(c, ell(p, (-.045, 0, .072), (.074, .088, .046)), .03); d = smin(smax(d, -g, .008), c, .022); d += .0022 * noise(p, 26, 3) + .0014 * np.cos(np.arctan2(p[..., 1], p[..., 0]) * 8) * smooth(.09, .11, p[..., 2])
        x = p[..., 0]; y = p[..., 1]; zz = .049 - 2.2 * (y ** 2) - .32 * (x - .09); v = np.maximum(np.maximum(np.abs(p[..., 2] - zz) - .0032, np.hypot((x - .085) / .064, y / .080) * .07 - .07), .070 - x); return smin(d, v, .006)
    return f, lambda p: np.where(pl(p) < -.003, .02, -1.)
def headscarf(fn, vol=.014):  # a square of cloth folded over the hair and tied under the chin
    def f(p):
        d = smin(fn(p, False), ell(p, (-.020, 0, .030), (.108, .087, .093)), .02); d = smin(d, ell(p, (-.045, 0, -.070), (.066, .078, .080)), .05); d = smin(d, cone(p, (.014, .026, -.100), (.014, -.026, -.100), .036, .036), .045); d = smin(d, ell(p, (-.088, 0, -.150), (.030, .080, .075)), .05) - vol
        an = np.arctan2(p[..., 2] + .125, -(p[..., 0] - .055)); r = np.hypot(p[..., 2] + .125, p[..., 0] - .055); d += .0042 * np.sin(an * 15 + 2.5 * noise(p, 13)) * smooth(.03, .08, r) * smooth(.20, .11, r) * smooth(.03, .05, np.abs(p[..., 1])) + .0026 * noise(p, 24, 3) + .0016 * noise(p, 60, 5)
        o = np.hypot(p[..., 1] / (.0690 - .03 * np.maximum(-.03 - p[..., 2], 0)), (p[..., 2] + .022) / np.where(p[..., 2] > -.022, .076, .097)); d = smax(d, -np.maximum((o - 1) * .07 + .45 * np.maximum(.050 - p[..., 0], 0), -p[..., 0]), .005); lo = -.134 - .95 * (.055 - p[..., 0]) + .24 * np.abs(p[..., 1]); return np.maximum(d, lo - p[..., 2])
    return f, None

# ---- things people carry
def tote(w=.34, h=.36, d=.13, full=.7, n=2):  # origin where the hand grips; hangs down
    def f(P):
        q = P - A(0, 0, -.17 - h / 2); t = np.clip(q[..., 2] / h + .5, 0, 1); hd = d * .5 * (full * np.sin(np.pi * np.clip(.5 * (1.28 - t), 0, .5)) + .10); hw = w * .5 * (1 - .07 * np.sin(np.pi * t)); g = ((np.abs(q[..., 0]) / hw) ** 5 + (np.abs(q[..., 1]) / hd) ** 2.4) ** (1 / 3.); r = np.hypot(q[..., 0], q[..., 1]) + 1e-6; e = r * (1 - 1 / np.maximum(g, .05)); e = smax(e, np.abs(q[..., 2] + .004 * noise(P, 9)) - h / 2, .022); return e + .0055 * noise(P, (13, 20, 11), 2) + .0030 * np.sin(q[..., 2] * 60 + q[..., 0] * 40 + 4 * noise(P, 9)) * smooth(.1, .9, t)
    V, T = mesh_part(f, (-w * .62, -d, -.20 - h), (w * .62, d, -.13), .0085, 1300); H = []
    for s in (1, -1): a = np.linspace(0, np.pi, 13); x = np.cos(a) * w * .24; z = np.where(np.sin(a) > .02, -.168 + .168 * np.sin(a) ** .55, -.20); H.append(tube(np.stack([x * (1 - .55 * np.sin(a) ** 2), s * (d * .16) * (1 - np.sin(a) * .85), z], -1), .0042, 6, True, 2.0))
    return (V, T), H
def backpack(c, sk):
    z = lambda f: f * sk.H + sk.sole; zt, zb = z(.835), z(.60); bx = float(ray(c.f, A(np.pi), A(z(.73)))[0][0]); m = A(bx - .070, 0, (zt + zb) / 2)
    def f(P):
        p = mir(P) - m; hz = (zt - zb) / 2; top = smooth(hz * .3, hz, p[..., 2]); q = np.abs(p) - (A(.075, .145, hz) - .05) + np.stack([.030 * top, .012 * top, 0 * top], -1); d = np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - .05; pk = p - A(-.085, 0, -hz * .38); r = np.abs(pk) - A(.012, .085, hz * .36); d = smin(d, np.linalg.norm(np.maximum(r, 0), axis=-1) + np.minimum(r.max(-1), 0) - .022, .008); d = smin(d, ell(p, (.0, .148, -hz * .45), (.045, .028, hz * .42)), .008); return d + .0028 * noise(P, 16) + .0012 * noise(P, 45) - .002 * np.exp(-((p[..., 2] - hz * .52 + .12 * np.maximum(p[..., 0], -.05)) / .006) ** 2)
    out = [(*mesh_part(f, m - A(.17, .22, .26), m + A(.12, .22, .26), .0075, 2200), 6)]
    ph = np.r_[np.linspace(zt - .02, zt - .02, 1)]; Q = [A(bx - .02, .052, zt - .035)]
    y = np.linspace(.055, .085, 9); a = np.linspace(2.65, .55, 14); path = [A(-.02 + .10 * math.cos(t), .116 + .004 * math.sin(t), z(.79) + .10 * max(0, math.sin(t))) for t in a] + [A(.09, .118 + .010 * i * i / 2, z(.755) - .045 * i) for i in range(1, 5)] + [A(.02, .20, z(.625)), A(-.06, .16, z(.615)), A(bx - .02, .11, z(.62))]
    P = project(c.f, np.array(path),   .012, 10); P = laplace(P, np.array([(i, i + 1) for i in range(len(P) - 1)]), 3, .5, np.isin(np.arange(len(P)), [0, len(P) - 1])); P = project(c.f, P, .013, 10); P = np.concatenate([P[:-1], [A(bx - .03, .11, z(.62))]]); ln = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; kk = ln[16] / ln[-1]; u = np.linspace(0, 1, 44); P = np.stack([np.interp(u * ln[-1], ln, P[:, i]) for i in range(3)], -1); P = laplace(P, np.array([(i, i + 1) for i in range(43)]), 4, .5, np.isin(np.arange(44), [0, 43])); P[:-1] = np.where((c.f(P[:-1]) < .010)[:, None], project(c.f, P[:-1], .011, 6), P[:-1]); g = laplace(grad(c.f, P), np.array([(i, i + 1) for i in range(43)]), 4, .5); g = norm(g); t = norm(np.gradient(P, axis=0)); sd = norm(np.cross(g, t)); w = lerp(.021, .009, smooth(kk - .04, kk + .04, u))[:, None]; G = np.stack([P - sd * w - g * .010, P - sd * w + g * .003, P + g * .007, P + sd * w + g * .003, P + sd * w - g * .010], 1); V, F = sheet(G); T = tris(F); N = vnormals(V, T); T = T if (N.reshape(G.shape)[:, 2] * g).sum() > 0 else T[:, ::-1]
    out += [(V, T, 7), (V * A(1, -1, 1), T[:, ::-1], 7)]; return out
def handbag(c, sk, side=-1):  # on the shoulder, behind the hip and clear of the arm
    z = lambda f: f * sk.H + sk.sole; hy = float(ray(c.torso, A(rad(118)), A(z(.555)))[0][1]); ctr = A(-.150, hy + .036, z(.555)); T0 = Rz(9)
    def f(P): p = (P - ctr) @ T0; q = np.abs(p) - A(.092, .018, .068); d = np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - .020; fl = np.maximum(np.maximum(np.abs(p[..., 1] - .039) - .003, np.abs(p[..., 0]) - .100), np.maximum(-.020 - p[..., 2], p[..., 2] - .080)); return np.minimum(d, smax(fl, np.hypot(np.maximum(np.abs(p[..., 0]) - .08, 0), np.maximum(-.0 - p[..., 2], 0)) - .02, .004)) + .0014 * noise(P, 22)
    out = [(*mesh_part(f, ctr - A(.15, .10, .12), ctr + A(.15, .10, .12), .0058, 900), 7)]; S = c.S; e = lambda x: ctr + T0 @ A(x, 0, .075); path = [e(.080), S + A(.020, .010, -.21), S + A(.058, -.030, -.10), S + A(.040, -.045, .02), S + A(-.01, -.05, .075), S + A(-.055, -.045, .03), S + A(-.095, -.035, -.10), e(-.080)]
    s = np.linspace(0, len(path) - 1, 40); P = np.stack([np.interp(s, range(len(path)), np.array(path)[:, i]) for i in range(3)], -1); P = laplace(P, np.array([(i, i + 1) for i in range(39)]), 5, .5, np.isin(np.arange(40), [0, 39])); g = lambda q: np.where(q[..., 2] > S[2] - .03, c.f(q), c.torso(mir(q)))
    for _ in range(3): inside = (g(P) < .010) & (np.arange(40) > 1) & (np.arange(40) < 38); P[inside] = project(g, P[inside], .010, 6)
    V, T = tube(P, .0036, 6, True, 2.4); out.append((V, T, 7)); return [(v * A(1, side, 1), t if side > 0 else t[:, ::-1], k) for v, t, k in out]


# ------------------------------------------------------------------ glTF writer: 13 meshes that share indices, uvs, materials and pictures
def write_glb(path, name, parts, poses, mats):
    order = [m for m in mats if any(p.mat == m for p in parts)]; prim = []
    for m in order:
        P = [p for p in parts if p.mat == m]; idx, uvs, tr, o, tt = [], [], [], 0, 0
        for k, p in enumerate(P):
            c = np.concatenate([p.T.reshape(-1, 1).astype(float), np.round(p.uv.reshape(-1, 2), 6)], 1); u, inv = np.unique(c, axis=0, return_inverse=True); idx.append(inv.reshape(-1, 3) + o); uvs.append(u[:, 1:]); tr.append((k, u[:, 0].astype(int))); o += len(u); tt += len(p.T)
        prim.append((m, P, np.concatenate(idx), np.concatenate(uvs), tr, tt))
    buf = bytearray(); views, acc = [], []
    def view(b, target=None):
        while len(buf) % 4: buf.append(0)
        v = dict(buffer=0, byteOffset=len(buf), byteLength=len(b)); buf.extend(b); v.update(target=target) if target else 0; views.append(v); return len(views) - 1
    def accessor(a, ct, ty, target, mm=False): v = view(a.tobytes(), target); d = dict(bufferView=v, componentType=ct, count=a.size if ty == 'SCALAR' else len(a), type=ty); d.update(min=[float(x) for x in a.min(0)], max=[float(x) for x in a.max(0)]) if mm else 0; acc.append(d); return len(acc) - 1
    sh = {m: (accessor(i.astype('<u4').ravel(), 5125, 'SCALAR', 34963), accessor((u * A(1, -1) + A(0, 1)).astype('<f4'), 5126, 'VEC2', 34962)) for m, _, i, u, _, _ in prim}; meshes, nodes = [], []; yup = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], -1).astype('<f4')
    for pose in poses:
        pr = []
        for m, P, i, u, tr, _ in prim:
            X = np.concatenate([P[k].pose[pose][0][v] for k, v in tr]); N = np.concatenate([P[k].pose[pose][1][v] for k, v in tr]); pr.append(dict(attributes=dict(POSITION=accessor(yup(X), 5126, 'VEC3', 34962, True), NORMAL=accessor(yup(norm(N)), 5126, 'VEC3', 34962), TEXCOORD_0=sh[m][1]), indices=sh[m][0], material=order.index(m), mode=4))
        meshes.append(dict(name=pose, primitives=pr)); nodes.append(dict(name=pose, mesh=len(meshes) - 1))
    images, tex, ml = [], [], []
    def picture(n, img): images.append(dict(name=n, mimeType='image/png', bufferView=view(png(img)))); tex.append(dict(source=len(images) - 1, sampler=0)); return len(tex) - 1
    for m in order:
        q = mats[m]; pb = dict(baseColorTexture=dict(index=picture('%s_%s_color' % (name, m), q['base'])), metallicFactor=0.0, roughnessFactor=q['rough']); d = dict(name=m, pbrMetallicRoughness=pb, doubleSided=True, normalTexture=dict(index=picture('%s_%s_normal' % (name, m), q['normal']), scale=q.get('scale', 1.0)))
        if q['base'].shape[2] == 4: d.update(alphaMode='MASK', alphaCutoff=.42)
        ml.append(d)
    js = dict(asset=dict(version='2.0', generator='people.py'), scene=0, scenes=[dict(name=name, nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes, materials=ml, textures=tex, images=images, samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], accessors=acc, bufferViews=views)
    while len(buf) % 4: buf.append(0)
    js['buffers'] = [dict(byteLength=len(buf))]; j = json.dumps(js, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(buf)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(buf), 0x004E4942) + bytes(buf)); return sum(q[5] for q in prim), {q[0]: q[5] for q in prim}, os.path.getsize(path)

class Rim:  # turned-in hem: gives an open edge of cloth its thickness
    def __init__(s, V, F, off=.005, deep=.030):
        s.B = bedges(F); s.b = np.unique(s.B); E = edges(F); isb = np.zeros(len(V), bool); isb[s.b] = True; E = np.concatenate([E, E[:, ::-1]]); E = E[isb[E[:, 0]] & ~isb[E[:, 1]]]; s.E, s.n, s.off, s.deep = E, len(V), off, (deep if np.isscalar(deep) else np.asarray(deep)[s.b][:, None]); ix = np.full(len(V), -1); ix[s.b] = np.arange(len(s.b)); s.ix = ix; k = len(s.b)
        s.T = np.array([t for a, b in s.B for t in ((b, a, s.n + ix[a]), (b, s.n + ix[a], s.n + ix[b]), (s.n + ix[b], s.n + ix[a], s.n + k + ix[a]), (s.n + ix[b], s.n + k + ix[a], s.n + k + ix[b]))], int).reshape(-1, 3)
    def grow(s, V, T):
        N = vnormals(V, T); N = norm(laplace(N, np.concatenate([s.B, s.B[:, ::-1]]), 3, .5)); d = np.zeros_like(V); c = np.zeros(len(V)); np.add.at(d, s.E[:, 0], V[s.E[:, 1]] - V[s.E[:, 0]]); np.add.at(c, s.E[:, 0], 1); d = norm(laplace(d, np.concatenate([s.B, s.B[:, ::-1]]), 4, .6)[s.b]); d = norm(d - (d * N[s.b]).sum(1, keepdims=True) * N[s.b]); a = V[s.b] - N[s.b] * s.off; b = a + d * s.deep; return np.concatenate([V, a, b])


# ------------------------------------------------------------------ the eight people
# m = chest half-width, chest depth, waist half-width, waist depth, hip half-width, hip depth, belly, bust
LIGHT, PALE, OLIVE, RUDDY, TAN, BROWN, UMBER = (.73, .54, .45), (.76, .58, .50), (.69, .50, .39), (.73, .50, .41), (.66, .47, .36), (.45, .30, .215), (.55, .385, .29)
PEOPLE = {
 'mihai': dict(H=1.77, sole=.026, shoulder=.170, m=(.170, .232, .158, .218, .174, .230, .020, 0), cycle=1.44, abd=11.5, side=1, tint=(.17, .18, .21),
    head=dict(skin=LIGHT, hair=(.21, .17, .14), grey=.55, line='man', style='short', beard=.42, beardcol=(.36, .33, .31), age=.35, iris=(.30, .24, .15), nose=1.05),
    coat=dict(style='lapel', cloth='wool', ease=.026, hem=.66, flare=.026, vee=.705, sleeve=(.075, .061, .053), buttons=3, pockets='flap'), legs=dict(kind='crease', hem=.050, r=(.094, .076, .082), col=(.16, .165, .18)),
    shoe='derby', scarf=dict(col=(.42, .10, .10), kind='knit'), gear={0: ((.09, .06, .05), 'leather'), 1: ((.05, .045, .04), 'rubber'), 2: ((.05, .04, .04), 'cloth'), 3: ((.07, .07, .08), 'knit'), 4: ((.10, .08, .07), 'flat'), 9: ((.75, .76, .78), 'cloth')}),
 'elena': dict(H=1.68, sole=.036, foot=.90, shoulder=.149, hip=.086, m=(.140, .200, .118, .165, .168, .212, 0, .020), cycle=1.36, base=.032, out=4, sway=1.2, abd=12, abdR=15, arm0R=9, swingR=7, flexR=26, armk=.86, limb=.93, side=-1, tint=(.56, .44, .32),
    head=dict(fem=1, skin=PALE, hair=(.24, .14, .08), line='woman', style='long', part=.018, vol=1.2, lipcol=(.78, .42, .43), jaw=.88, nose=.92, nosew=.88, lip=1.12, iris=(.20, .30, .30), hs=.955),
    coat=dict(style='lapel', cloth='wool', ease=.022, hem=.50, flare=.050, vee=.700, waist=.012, sleeve=(.066, .053, .046), belt=.625, pockets='slant'), legs=dict(kind='denim', hem=.100, r=(.086, .060, .052), col=(.13, .15, .20), ease=.006, grow=.006),
    shoe='ankle', bag='shoulder', turtle=1, gear={0: ((.10, .07, .06), 'leather'), 1: ((.05, .04, .035), 'rubber'), 3: ((.05, .05, .055), 'flat'), 4: ((.18, .12, .08), 'flat'), 7: ((.27, .13, .08), 'leather'), 9: ((.78, .74, .67), 'knit')}),
 'andrei': dict(H=1.84, sole=.030, foot=1.06, shoulder=.171, m=(.160, .212, .140, .190, .162, .212, 0, 0), cycle=1.50, abd=12, limb=.97, side=1, swing=23, tint=(.23, .34, .29),
    head=dict(skin=OLIVE, hair=(.10, .075, .06), line='man', style='fringe', vol=1.15, beard=.18, iris=(.22, .13, .08), jaw=.96, brow=1.15),
    coat=dict(style='hoodie', cloth='jersey', ease=.030, hem=.885, sleeve=(.078, .063, .052), boxy=.75, neckw=1.05), legs=dict(kind='denim', hem=.052, r=(.092, .072, .066), col=(.20, .27, .40), grow=.018),
    shoe='sneaker', bag='backpack', gear={0: ((.80, .79, .76), 'leather'), 1: ((.86, .85, .82), 'rubber'), 2: ((.88, .88, .86), 'cloth'), 3: ((.75, .75, .75), 'knit'), 5: ((.62, .62, .60), 'zip'), 6: ((.10, .11, .13), 'cloth'), 7: ((.07, .075, .08), 'flat'), 8: ((.80, .80, .78), 'cloth')}),
 'ioana': dict(H=1.64, sole=.036, foot=.89, shoulder=.150, hip=.088, m=(.146, .212, .130, .180, .180, .226, .005, .026), cycle=1.30, base=.034, out=5, sway=1.15, abd=12, abdstand=1.5, armk=.88, limb=.98, side=1, tint=(.50, .12, .15),
    head=dict(fem=1, skin=LIGHT, hair=(.36, .17, .09), line='woman', style='bob', part=-.02, vol=1.15, lipcol=(.80, .40, .40), jaw=.94, nose=.98, nosew=.95, lip=1.0, age=.12, iris=(.25, .32, .22), hs=.955, fat=.25),
    coat=dict(style='puffer', cloth='nylon', ease=.034, hem=.80, sleeve=(.076, .068, .056), boxy=.35, baffle=.078, amp=.0062), legs=dict(kind='skirt', cloth='plaid', hem=.520, ease=.012, flare=.022, col=(.27, .26, .27), col2=(.50, .42, .33)),
    shoe='ankle', scarf=dict(col=(.72, .68, .60), kind='knit'), gear={0: ((.11, .075, .055), 'leather'), 1: ((.06, .045, .035), 'rubber'), 3: ((.065, .06, .065), 'flat'), 5: ((.30, .30, .30), 'zip')}),
 'gheorghe': dict(H=1.69, sole=.028, shoulder=.164, m=(.172, .250, .172, .260, .178, .245, .050, 0), cycle=1.25, base=.062, out=12, stoop=7, headdown=-4, lean=3, abd=13, abdR=15, swingR=9, flexR=7, swing=15, sway=1.25, straight=.985, side=-1, tint=(.36, .31, .23),
    head=dict(skin=RUDDY, hair=(.70, .69, .67), line='receding', style='short', beard=.26, beardcol=(.42, .40, .38), age=1, fat=.55, nose=1.14, nosew=1.18, ear=1.05, iris=(.30, .36, .40), browcol=(.55, .53, .50), brow=1.3, moustache=(.40, .38, .36), flush=1.3),
    coat=dict(style='lapel', cloth='wool', ease=.034, hem=.76, flare=.012, vee=.735, veek=.26, sleeve=(.080, .066, .057), boxy=.4, buttons=4, pockets='flap'), legs=dict(kind='wool', hem=.040, r=(.106, .089, .090), col=(.25, .22, .18), grow=.022),
    shoe='boot', hat='flatcap', knit=dict(col=(.24, .22, .20), kind='wool'), bag='tote', bagcol='stripe', gear={0: ((.13, .09, .065), 'leather'), 1: ((.06, .05, .045), 'rubber'), 3: ((.10, .10, .10), 'knit'), 4: ((.12, .09, .07), 'flat'), 6: ((.20, .33, .52), 'stripe'), 7: ((.20, .33, .52), 'cloth'), 9: ((.30, .34, .32), 'knit')}),
 'maria': dict(H=1.56, sole=.028, foot=.90, shoulder=.152, hip=.092, m=(.162, .245, .162, .240, .196, .268, .040, .036), cycle=1.25, base=.060, out=11, stoop=9, headdown=-5, lean=3, abd=15, abdL=17.5, swingL=8, flexL=6, swing=13, sway=1.35, straight=.985, side=1, limb=1.06, tint=(.30, .19, .22),
    head=dict(fem=1, skin=TAN, hair=(.62, .60, .58), age=1, fat=.6, nose=1.05, nosew=1.10, lip=.80, jaw=.98, lipcol=(.88, .66, .62), iris=(.26, .18, .11), browcol=(.45, .42, .40), brow=.8, hs=.96, eyeopen=.92),
    coat=dict(style='lapel', cloth='wool', ease=.030, hem=.46, flare=.050, vee=.745, veek=.24, sleeve=(.078, .064, .055), buttons=4, pockets='flap', round=1), legs=dict(kind='skirt', cloth='wool', hem=.345, ease=.016, flare=.052, col=(.17, .16, .19)),
    shoe='boot', hat='headscarf', knit=dict(col=(.30, .09, .11), col2=(.80, .62, .40), kind='print'), bag='tote', gear={0: ((.08, .07, .065), 'leather'), 1: ((.05, .045, .04), 'rubber'), 3: ((.24, .18, .15), 'flat'), 4: ((.13, .08, .09), 'flat'), 6: ((.62, .56, .44), 'cloth'), 7: ((.55, .49, .38), 'cloth'), 9: ((.40, .36, .38), 'knit')}),
 'sandu': dict(H=1.74, sole=.030, shoulder=.170, m=(.172, .232, .156, .212, .170, .228, .012, 0), cycle=1.40, abd=13, side=-1, swing=20, tint=(.12, .15, .22),
    head=dict(skin=BROWN, hair=(.055, .045, .04), line='man', style='short', beard=.92, iris=(.11, .07, .05), nose=1.06, nosew=1.14, lip=1.18, brow=1.35, lipcol=(.80, .60, .60), flush=.4),
    coat=dict(style='puffer', cloth='nylon', ease=.040, hem=.80, sleeve=(.086, .077, .062), boxy=.55, baffle=.095, amp=.0076), legs=dict(kind='denim', hem=.050, r=(.098, .080, .074), col=(.13, .16, .24), grow=.018),
    shoe='boot', hat='beanie', knit=dict(col=(.36, .37, .38), kind='knit'), gear={0: ((.36, .25, .15), 'leather'), 1: ((.12, .09, .07), 'rubber'), 3: ((.12, .12, .13), 'knit'), 5: ((.13, .13, .15), 'zip')}),
 'ana': dict(H=1.66, sole=.030, foot=.92, shoulder=.152, hip=.090, m=(.152, .222, .145, .202, .186, .240, .015, .028), cycle=1.32, base=.045, out=7, sway=1.1, abd=13, abdstand=1.5, armk=.92, side=-1, limb=1.02, tint=(.33, .40, .36),
    head=dict(fem=1, skin=UMBER, hair=(.09, .065, .055), line='woman', style='bob', part=.02, vol=.8, lipcol=(.80, .50, .50), age=.45, fat=.3, nose=1.02, nosew=1.10, lip=1.12, iris=(.14, .09, .06), jaw=.93, hs=.96, flush=.7),
    coat=dict(style='puffer', cloth='nylon', ease=.034, hem=.56, flare=.030, sleeve=(.078, .068, .056), waist=.008, baffle=.112, amp=.0062), legs=dict(kind='wool', hem=.060, r=(.088, .066, .058), col=(.12, .12, .13), ease=.007, grow=.010),
    shoe='sneaker', hat='beanie', knit=dict(col=(.70, .52, .28), kind='knit'), slouch=.010, gear={0: ((.32, .33, .35), 'cloth'), 1: ((.82, .81, .78), 'rubber'), 2: ((.80, .80, .78), 'cloth'), 3: ((.10, .10, .11), 'knit'), 5: ((.30, .30, .30), 'zip')}),
}

def build(name):
    t0 = time.time(); p = PEOPLE[name]; sk = Skeleton(p); b = Body(sk); tl = timeline(sk); keep = tl[3]; tmp = bpy.app.tempdir; parts = []; c = Coat(b, p['coat']); st = c.c['style']; l = Legs(b, p['legs']); skirt = l.c['kind'] == 'skirt'; h = p['head']
    # head, hair, hat
    hp, fn, (ht, hn) = build_head(sk, h); parts += hp; s = h.get('hs', 1); hat = None
    if p.get('hat'):
        hat, inside = {'beanie': lambda: beanie(fn, p.get('slouch', 0)), 'flatcap': lambda: flat_cap(fn), 'headscarf': lambda: headscarf(fn)}[p['hat']](); V, F = mesh_field(hat, (-.21, -.15, -.31), (.19, .15, .20), .0034 if p['hat'] == 'headscarf' else .0030); V, F, _ = keep_faces(V, F, (fn(V, False) > .0012) | (V[:, 2] < -.19)); V, F = decimate(V, F, 3600); T = tris(F)
        uv = np.stack([unwrap(np.arctan2(V[:, 1], V[:, 0] + .012)[T]) * .095, V[T][..., 2]], -1); n = norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])); up = np.abs(n[:, 2]) > .8; uv[up] = V[T[up]][..., :2]; G = V * s + sk.eye; parts.append(Part(G, T, uv / (.13 if p['knit']['kind'] == 'knit' else .22), 'Knit', head_weights(sk, G) if p['hat'] == 'headscarf' else only('head', len(G))))
        if p['hat'] == 'headscarf':
            K = lambda q: smin(smin(ell(q, (.052, 0, -.136), (.016, .021, .015)), cone(q, (.050, .010, -.145), (.060, .034, -.205), .009, .017, ((1, 0, 0), .45)), .008), cone(q, (.050, -.010, -.145), (.064, -.026, -.195), .009, .016, ((1, 0, 0), .45)), .008) + .0015 * noise(q, 60); V, T = mesh_part(K, (.02, -.07, -.24), (.10, .07, -.11), .0035, 500); G = V * s + sk.eye; parts.append(Part(G, T, V[T][..., 1:] / .22, 'Knit', head_weights(sk, G)))
    if h.get('style'): parts += build_hair(sk, h, fn, inside if hat else None, .8 if not hat else .65)
    if h.get('moustache'):
        fm = lambda q: smax(ell(mir(q), (.0915, .012, -.0585), (.0092, .0215, .0060), Rx(-14)), -(fn(q) + .001), .002) - .0010 * noise(q, (120, 700, 160)); V, T = mesh_part(fm, (.06, -.05, -.09), (.12, .05, -.03), .0016, 600); parts.append(Part(V * s + sk.eye, T, wrap_cell(np.stack([V[T][..., 1] / .16 % .5 + .2, V[T][..., 2] / .16], -1), (0, 0, .5, 1)), 'Hair', only('head', len(V))))
    # body, trousers or skirt, coat: each layer is draped over the ones below
    CV, CF, CW = b.collider(); cf = frames(sk, CV, CW, tl); H = sk.H; z = lambda f: f * H + sk.sole
    LV, LF = l.mesh(.0156 if skirt or l.c['r'][2] < .07 else .0170 if l.c['r'][2] < .09 else .0182); LT = tris(LF); LW = sk.weights(LV, None, None, 'skirt' if skirt else 'trousers'); pin = np.maximum(smooth(z(.545), z(.59), LV[:, 2]), .02 if skirt else .09 + (.16 if l.c['r'][2] > .06 else .55) * smooth(l.hem + .10, l.hem + .02, LV[:, 2])); L, La = drape(LV, LF, frames(sk, LV, LW, tl), pin, [(CV, CF, cf, .004)], keep, tmp, mass=.30, stiff=20, bend=1.0 if l.c['kind'] != 'denim' else 2.6, grow=l.c.get('grow', .015 if not skirt else .0), every=True, reach=None if skirt else lerp(.045, .032, smooth(z(.30), l.hem, LV[:, 2])))
    puff = st == 'puffer'; GV, GF = c.mesh(.0181)
    if st == 'lapel' and c.hem < .70: GV, GF = slit(GV, GF, lambda V: (V[:, 2] < z(.50)) & (V[:, 0] > 0))
    GT = tris(GF); GW = sk.weights(GV, c.arm, c.torso, 'skirt'); al = c.alongarm(GV); on = smooth(-.02, .15, al) * c.armshare(GV); pin = smooth(z(.72), z(.79), GV[:, 2]) * (1 - on)
    if c.c.get('belt'): pin = np.maximum(pin, .8 * np.exp(-((GV[:, 2] - z(c.c['belt'])) / .02) ** 2) * (1 - c.armshare(GV)))
    if c.hem > .7 and st != 'lapel': pin = np.maximum(pin, .5 * smooth(c.hem + .05, c.hem + .01, GV[:, 2]) * (1 - c.armshare(GV)))
    if p.get('bag') == 'backpack': pin = np.maximum(pin, .7 * smooth(-.04, -.09, GV[:, 0]) * smooth(z(.60), z(.66), GV[:, 2]) * (1 - c.armshare(GV)))
    front = np.exp(-(GV[:, 1] / .035) ** 2) * (GV[:, 0] > 0) * (1 - c.armshare(GV)); pin = np.maximum(pin, (.05 + (.22 * front * smooth(z(.50) - .04, z(.52), GV[:, 2]) + .12 * smooth(c.hem + .06, c.hem, GV[:, 2]) * (c.hem > .7) if st == 'lapel' else 0)) + (.15 if puff else .10) * on + .10 * smooth(c.cuff - .07, c.cuff - .01, al) * on); G, _ = drape(GV, GF, frames(sk, GV, GW, tl), pin, [(CV, CF, cf, .006), (LV, LF, La, .003)], keep, tmp, mass=.55 if not puff else .4, stiff=22, bend=3.0 if not puff else 7.0, grow=c.c.get('grow', .008 if not puff else .004), reach=lerp(.30, .030, smooth(-.03, .06, al) * c.armshare(GV))); del La, cf
    # legs below the coat only
    ok = LV[:, 2] < (z(.50) + .03 if st == 'lapel' and c.hem < .7 else c.hem + (.13 if c.hem < .7 else .10)); lv, lf, ix = keep_faces(LV, LF, ok); lt = tris(lf); rim = Rim(lv, lf, .004, .022); uv = leg_uv(l, lv, lt); q = Part(lv, np.zeros((0, 3), int), None, 'Bottom'); E = rim.grow(lv, lt); q.T = np.concatenate([lt, rim.T]); src = np.r_[np.arange(len(lv)), rim.b, rim.b]; q.uv = np.concatenate([uv, leg_uv(l, lv, src[rim.T])]); q.V = E; q.clothe = {n: rim.grow(X[ix], lt) for n, X in L.items()}; parts.append(q)
    # coat
    hemd = lambda V: np.where((V[:, 2] < c.hem + .004) | (c.alongarm(V) > c.cuff - .02), .028, .007)  # deep turn-ups at hem and cuffs, narrow facings elsewhere
    if not puff: rim = Rim(GV, GF, .006, hemd(GV)); q = Part(rim.grow(GV, GT), np.zeros((0, 3), int), None, 'Coat'); q.T = np.concatenate([GT, rim.T]); src = np.r_[np.arange(len(GV)), rim.b, rim.b]; q.uv = np.concatenate([coat_uv(c, GV, GT), coat_uv(c, GV, src[rim.T])]); q.clothe = {n: rim.grow(X, GT) for n, X in G.items()}; parts.append(q)
    else:  # quilted shell: baffles are modelled finely and hung on the draped cloth
        per, am = c.c['baffle'], c.c['amp']
        def quilt(P):
            m = mir(P); a = c.armshare(P) > .5; u = np.where(a, c.alongarm(P) - .02, P[..., 2] - c.hem - .004) / per; g = np.abs(np.sin(np.pi * u)); w = noise(P, (34, 34, 14), 2) * .5 + noise(P, (75, 75, 26), 3) * .5; fr = np.where((np.abs(P[..., 1]) < .022) & (P[..., 0] > 0) & ~a, 0, 1); return c.f(P) - am * (g ** .55 * 1.7 - .55) * lerp(.35, 1, fr) * (1 - .55 * smooth(z(.77), z(.83), P[..., 2])) - .0040 * w * (1.2 - g) - .0022 * noise(np.where(a[..., None], P * A(1, 1, .3), P * A(1, 1, .25)), 150, 6) * (1 - g) ** 1.5
        V, F = mesh_field(quilt, (-.38, -.78, c.hem - .05), (.40, .78, H * .93), .0078); V, F = c.trim(V, F); V, F = decimate(V, F, 13500); T = tris(F); rim = Rim(V, F, .010, hemd(V)); bd = bindto(V, GV, GT); q = Part(rim.grow(V, T), np.zeros((0, 3), int), None, 'Coat'); q.T = np.concatenate([T, rim.T]); src = np.r_[np.arange(len(V)), rim.b, rim.b]; q.uv = np.concatenate([coat_uv(c, V, T), coat_uv(c, V, src[rim.T])]); q.clothe = {n: rim.grow(follow(bd, X, GT), T) for n, X in G.items()}; parts.append(q)
    def drop(V, T, uv, mat='Knit'):  # a loose strip on the front: follows the draped coat smoothly, never cuts into it
        bd = bindto(V, GV, GT); E = edges(T.tolist()); E = np.concatenate([E, E[:, ::-1]]); W = sk.weights(V, c.arm, c.torso, 'skirt'); q = Part(V, T, uv, mat); q.clothe = {}
        for n, X in G.items(): S0 = skin(V, W, (tl[1] if n == 'Stand' else tl[0][int(n[5:]) * STEP]), sk.J); d = follow(bd, X, GT) - S0; d = np.stack([np.median(d[:, i]) + np.clip(d[:, i] - np.median(d[:, i]), -.03, .03) for i in range(3)], -1); q.clothe[n] = S0 + laplace(d, E, 25, .5) + A(.003, 0, 0)
        parts.append(q)
    def sew(V, T, mat, cl=None, uv=None): bd = bindto(V, GV, GT); q = Part(V, T, uv if uv is not None else (coat_uv(c, V, T) if mat == 'Coat' else fit_uv(V, T, cell(cl))), mat); q.clothe = {n: follow(bd, X, GT) for n, X in G.items()}; parts.append(q)
    up = lambda V: sk.weights(V, c.arm, c.torso, 'skirt'); chest = lambda V: (lambda W: W)(neckw(sk, V)); zf = z
    if st == 'lapel':
        V, T = lapels(c, wl=.080 if not c.c.get('round') else .070, notch=not c.c.get('round')); sew(V, T, 'Coat'); zb = z(c.c['vee']); low = z(.50) if c.hem < .7 else c.hem + .012
        V, T = patch(c, -.030, .004, low, zb + .01, .0045, 4, 14, taper=.05); sew(V, T, 'Coat'); k = c.c.get('buttons', 0)
        for i in range(k): zz = lerp(zb - .015, z(.52), i / max(1, k - 1)) if c.hem < .7 else lerp(zb - .015, c.hem + .13, i / max(1, k - 1)); P = patch_point(c, .018, zz, .002); g = grad(c.torso, P[None])[0]; V, T = disc(P, g, .0125, .005); sew(V, T, 'Gear', 4)
        for y in (1, -1):
            if c.c.get('pockets') == 'flap': V, T = side_patch(c, 24 * y, 62 * y, z(.525), z(.525) + .058, .0065, skew=-.012); sew(V, T, 'Coat')
            else: V, T = side_patch(c, 42 * y, 52 * y, z(.50), z(.50) + .15, .006, 4, 7); sew(V, T, 'Coat')
        if c.c.get('belt'):
            zz = z(c.c['belt']); a = np.linspace(-np.pi, np.pi, 72, endpoint=False); rows = [ray(lambda q: c.torso(mir(q)) - o, a, np.full(72, zz + d)) for d, o in ((-.019, -.002), (-.018, .005), (0, .007), (.018, .005), (.019, -.002))]; X = np.stack(rows, 1); X = np.concatenate([X, X[:1]]); V, F = sheet(X); T = tris(F); n = vnormals(V, T); T = T if (n * (V - V.mean(0))).sum() > 0 else T[:, ::-1]; sew(V, T, 'Coat')
            for y0, y1, z1 in ((.030, .052, -.20), (.010, -.018, -.17)): V, T = patch(c, -.017, .017, zz + z1, zz + .004, .010, 3, 9); f = np.clip((zz - V[:, 2]) / -z1, 0, 1); V[:, 1] += lerp(y0, y1, f) - .02 * (1 - f); V = V + A(1, 0, 0) * (c.torso(mir(V)) < .006)[:, None] * .004; sew(V, T, 'Coat')
            K = lambda q: ell(q, patch_point(c, .015, zz, .014), (.014, .024, .021)) + .0012 * noise(q, 70); o = patch_point(c, .015, zz, .014); V, T = mesh_part(K, o - .04, o + .04, .004, 260); sew(V, T, 'Coat')
    elif st == 'puffer':
        V, T = stand_collar(c, .070, .017, .003) if not p.get('scarf') else stand_collar(c, .030, .010, .0); parts.append(Part(V, T, coat_uv(c, V, T), 'Coat', chest(V))); top = float(c.ring(np.array([0.]))[0][2]); V, T = patch(c, -.0040, .0040, c.hem + .006, top, .0085 + am * .3, 3, 26); sew(V, T, 'Gear', 5, zip_uv(V, T))
        for y in (1, -1): V, T = side_patch(c, 48 * y, 50.5 * y, z(.525), z(.525) + .15, .008 + am * .6, 3, 6, skew=0); sew(V, T, 'Gear', 5, zip_uv(V, T))
    elif st == 'hoodie':
        f = wrap_ring(c, [(.078, .118, .020, .046, -.002, -.030), (.070, .085, .016, .030, .012, .018)]); n0 = c.npl[0][2]; V, T = mesh_part(lambda q: smin(f(q), ell(q, (-.125, 0, n0 - .075), (.036, .100, .072)), .03) + .003 * noise(q, 24), (-.24, -.19, n0 - .20), (.12, .19, n0 + .10), .0062, 2350); parts.append(Part(V, T, coat_uv(c, V, T), 'Coat', chest(V)))
        V, T = patch(c, -.135, .135, c.hem + .055, c.hem + .225, .008, 9, 7, bulge=.006); e = np.clip((V[:, 2] - c.hem - .10) / .125, 0, 1); V[:, 1] *= 1 - .34 * e; V = np.where((c.torso(mir(V)) < .003)[:, None], project(lambda q: c.torso(mir(q)), V, .005), V); sew(V, T, 'Coat')
        for a0, w, mode in ((c.hem, .055, 0),): a = np.linspace(-np.pi, np.pi, 90, endpoint=False); rows = [ray(lambda q: c.torso(mir(q)) - o, a, np.full(90, a0 + d)) for d, o in ((.002, -.004), (.001, .004), (w * .5, .006), (w * .95, .0045), (w, -.001))]; X = np.stack(rows, 1); X = np.concatenate([X, X[:1]]); V, F = sheet(X); T = tris(F); n = vnormals(V, T); T = T if (n * (V - V.mean(0))).sum() > 0 else T[:, ::-1]; sew(V, T, 'Coat')
        for y in (1, -1): zz = c.npl[1][2]; pp = np.array([patch_point(c, y * (.030 + .004 * i), zz - .010 - .024 * i, .006) for i in range(8)]); V, T = tube(pp, np.r_[np.full(7, .0026), .0036], 6); sew(V, T, 'Gear', 8)
    # what shows at the neck
    if p.get('scarf'):
        f = wrap_ring(c, [(.074, .070, .026, .023, .008, .012), (.082, .078, .024, .022, -.022, -.012 if puff else -.004)] if not puff else [(.069, .068, .025, .023, .046, .022), (.086, .084, .028, .025, .020, -.004)]); n0 = c.npl[0][2]; V, T = mesh_part(f, (-.17, -.16, n0 - .16), (.14, .16, n0 + .14), .0046, 2600); parts.append(Part(V, T, np.stack([unwrap(np.arctan2(V[:, 1], V[:, 0] + .022)[T]) * .08, (V[:, 2] * .8 + np.hypot(V[:, 0] + .022, V[:, 1]) * 1.1)[T]], -1)[..., ::-1] / .13, 'Knit', chest(V)))
        if puff: V, T = tail(c, .045, c.npl[1][2] + .01, z(.66), .115, .02, .016, .008); drop(V, T, V[T][..., 1:] / .13)
    if st == 'lapel':  # shirt or jumper inside the V, and a roll neck
        f = lambda q: smin(b.torso(q, .010) + .014 * smooth(.04, -.01, q[..., 0]), cone(q, (-.034, 0, z(.83)), (-.018, 0, z(.875 if p.get('turtle') else .850)), .062 if not h.get('fem') else .056, .060 if not h.get('fem') else .053), .03); V, F = mesh_field(f, (-.13, -.13, z(.66)), (.2, .13, z(.90)), .008); V, F, _ = keep_faces(V, F, (V[:, 2] > z(.665)) & (V[:, 2] < z(.872 if p.get('turtle') else .848)) & (np.abs(V[:, 1]) < np.maximum((V[:, 2] - z(c.c['vee'])) * c.c.get('veek', .30) + .022, .010)) & (V[:, 2] > z(c.c['vee']) - .02) & ((V[:, 0] > .015) | ((V[:, 2] > z(.825)) & bool(p.get('turtle'))))); V, F = decimate(V, F, 900); T = tris(F); parts.append(Part(V, T, fit_uv(V, T, cell(9)), 'Gear', up(V)))
        if p.get('scarf') and not puff:
            for y, ln in ((1, .66), (-1, .69)): V, T = tail(b_as(c, b), .030 * y, c.npl[1][2] + .02, z(ln), .085, .004 * y, .019 if y > 0 else .012, .006); drop(V, T, V[T][..., 1:] / .13)
    # shins under a skirt, or socks
    if skirt: V, F = mesh_field(lambda q: smin(b.leg(mir(q)), 1 + 0 * q[..., 0], .01) - .002, (-.2, -.25, .05), (.2, .25, l.hem + .16), .008); V, F, _ = keep_faces(V, F, (V[:, 2] > .07) & (V[:, 2] < l.hem + .15)); V, F = decimate(V, F, 1600); T = tris(F); W = sk.weights(V, None, None, foot=True)
    else: J = sk.J['footL']; V, F = mesh_field(lambda q: cone(mir(q), J + A(-.004, 0, -.012), J + A(-.004, 0, .13), .036, .036), (-.15, -.2, .03), (.15, .2, .36), .008); V, F, _ = keep_faces(V, F, V[:, 2] < J[2] + .19); V, F = decimate(V, F, 500); T = tris(F); W = sk.weights(V, None, None, foot=True)
    parts.append(Part(V, T, fit_uv(V, T, cell(3)), 'Gear', W)); lace = 2 if 2 in p['gear'] else None; parts += build_shoes(sk, p['shoe'], 0, 1, lace, not skirt)
    bag = p.get('bag'); hk = (.88 if h.get('fem') else .95) * H / 1.74; carry = 'R' if name == 'gheorghe' else 'L'
    for n in 'LR': parts.append(build_hand(sk, n, hk, bag == 'tote' and n == carry))
    if bag == 'tote':
        (V, T), hs = tote(.33 if name == 'gheorghe' else .30, .34 if name == 'gheorghe' else .30, .14); a = sk.arm * A(1, 1 if carry == 'L' else -1, 1); grip = sk.J['hand' + carry] + a * .088 * hk + A(0, -.034 if carry == 'L' else .034, .0) * hk
        for v, t, k in [(V, T, 6)] + [(*q, 7) for q in hs]: q = Part(v, t, fit_uv(v, t, cell(k)), 'Gear'); q.hang = ('hand' + carry, grip); parts.append(q)
    elif bag: 
        for v, t, k in (backpack(c, sk) if bag == 'backpack' else handbag(c, sk)):
            if bag == 'backpack' and k == 7: sew(v, t, 'Gear', 7)
            else: parts.append(Part(v, t, fit_uv(v, t, cell(k)), 'Gear', rigid(sk, v, bag)))
    # pose everything
    P, sp, _, _ = tl; M = {'Walk_%02d' % i: P[i * STEP] for i in range(12)}; M['Stand'] = sp
    for q in parts:
        for i, (n, m) in enumerate(M.items()):
            if hasattr(q, 'clothe'): X = q.clothe[n]; N = vnormals(X, q.T)
            elif hasattr(q, 'hang'): bn, g = q.hang; r, t = m[bn]; o = r @ (g - sk.J[bn]) + t; sw = 0 if n == 'Stand' else 4.5 * math.sin(2 * math.pi * (i / 12 + .1)); X = q.V @ (Rz(4) @ Ry(sw)).T + o; N = vnormals(X, q.T)
            else:
                X = skin(q.V, q.W, m, sk.J); N = vnormals(X, q.T) if q.N is None else norm(np.einsum('nb,bij,nj->ni', q.W, np.stack([m[k][0] for k in BONES]), q.N))
            q.pose[n] = (X, N)
    kn = p.get('scarf') or p.get('knit') or dict(col=(.5, .5, .5), kind='knit'); lc = l.c; mats = {'Skin': dict(base=ht, normal=hn, rough=.60)}
    if any(q.mat == 'Hair' for q in parts): hb, hh = hair_picture(h['moustache'] if h.get('moustache') and not h.get('style') else h['hair'], 512, h.get('grey', 0)); mats['Hair'] = dict(base=hb, normal=hh, rough=.74)
    cb, cn = fabric(c.c['cloth'], (.76, .76, .76)); mats['Coat'] = dict(base=cb, normal=cn, rough={'wool': .92, 'nylon': .60, 'jersey': .90}[c.c['cloth']])
    lb, ln = fabric(lc['cloth'], lc['col'], 512, .25, lc.get('col2')) if skirt else leg_picture(lc['kind'], lc['col'], l.top - l.hem); mats['Bottom'] = dict(base=lb, normal=ln, rough=.88); kb, k2 = fabric(kn['kind'], kn['col'], 512, .13 if kn['kind'] == 'knit' else .22, kn.get('col2')); mats['Knit'] = dict(base=kb, normal=k2, rough=.90)
    gb, gn = gear_picture(p['gear']); mats['Gear'] = dict(base=gb, normal=gn, rough=.68); os.makedirs(OUT, exist_ok=True); path = os.path.join(OUT, 'people_%s.glb' % name); n, by, size = write_glb(path, 'people_' + name, parts, list(M), mats)
    lows = {k: min(float(q.pose[k][0][:, 2].min()) for q in parts) for k in M}; top = max(float(q.pose['Stand'][0][:, 2].max()) for q in parts); print('%s: %d triangles %s, %.1f MB, height %.3f, lowest point %.3f..%.3f, %.0f s' % (name, n, by, size / 1e6, top, min(lows.values()), max(lows.values()), time.time() - t0), flush=True)
    return dict(name=name, glb='people_%s.glb' % name, height_m=round(top, 3), cycle_m=p['cycle'], coat_material='Coat')
def patch_point(c, y, z, off):  # point on the front of a garment
    lo, hi = -.04, .42
    for _ in range(18):
        m = (lo + hi) / 2
        if c.torso(mir(np.array([[m, y, z]])))[0] < off: lo = m
        else: hi = m
    return A(lo, y, z)
def neckw(sk, V): W = np.zeros((len(V), len(BONES))); k = smooth(sk.J['neck'][2] + .015, sk.J['neck'][2] + .075, V[:, 2]) * .55; W[:, BI['neck']] = k; W[:, BI['chest']] = 1 - k; return W
def rigid(sk, V, bag): W = np.zeros((len(V), len(BONES))); k = np.ones(len(V)) if bag == 'backpack' else smooth(sk.J['spine'][2] + .05, sk.J['chest'][2] + .08, V[:, 2]); W[:, BI['chest']] = k; W[:, BI['spine']] = (1 - k) * .6; W[:, BI['pelvis']] = (1 - k) * .4; return W
def zip_uv(V, T): b = cell(5); y = V[:, 1]; q = np.stack([(y - y.min()) / (np.ptp(y) + 1e-9), (V[:, 2] / .02) % 1], -1)[T]; e = q[..., 1]; e[(e.max(1) - e.min(1) > .5)[:, None] & (e < .5)] = 1; return A(b[0], b[1]) + (q * .9 + .05) * A(b[2], b[3])
class b_as:  # lets a scarf end rest on the jumper instead of the coat
    def __init__(s, c, b): s.torso = lambda P: np.minimum(b.torso(P, .010), c.torso(P))



# ------------------------------------------------------------------ pictures of the finished files
_glb = {}
def load(n, pose, at, yaw, tint=None):  # one pose out of a written GLB, coat tinted the way the game does it
    if n not in _glb:
        old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, 'people_%s.glb' % n)); new = [o for o in bpy.data.objects if o not in old]; _glb[n] = {o.name.split('.')[0]: o for o in new if o.type == 'MESH'}
        for o in new: o.hide_render = True
        for m in {m for o in new if o.type == 'MESH' for m in o.data.materials}:
            if m.name.startswith('Coat'):
                t = m.node_tree; b = next(x for x in t.nodes if x.type == 'BSDF_PRINCIPLED'); l = b.inputs['Base Color'].links[0].from_socket; k = t.nodes.new('ShaderNodeMix'); k.data_type = 'RGBA'; k.blend_type = 'MULTIPLY'; k.inputs[0].default_value = 1; t.links.new(l, k.inputs[6]); c = tint or PEOPLE[n]['tint']; k.inputs[7].default_value = tuple((v / .76) ** 2.2 for v in c) + (1,); t.links.new(k.outputs[2], b.inputs['Base Color'])
    o = _glb[n][pose].copy(); bpy.context.scene.collection.objects.link(o); o.hide_render = False; o.rotation_mode = 'XYZ'; o.rotation_euler = (0, 0, rad(yaw)); o.location = at; return o
def ground(z=0, x0=-14, x1=40, y0=-20, y1=20):
    me = bpy.data.meshes.new('g'); me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('g', me); bpy.context.scene.collection.objects.link(o); m = bpy.data.materials.get('Paving')
    if not m:
        m = bpy.data.materials.new('Paving'); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; g = t.nodes.new('ShaderNodeNewGeometry'); k = t.nodes.new('ShaderNodeTexBrick'); k.inputs['Scale'].default_value = 1; k.inputs['Brick Width'].default_value = .4; k.inputs['Row Height'].default_value = .4; k.offset = 0; k.inputs['Mortar Size'].default_value = .004; k.inputs['Color1'].default_value = (.23, .22, .205, 1); k.inputs['Color2'].default_value = (.19, .185, .175, 1); k.inputs['Mortar'].default_value = (.09, .085, .08, 1); t.links.new(g.outputs['Position'], k.inputs['Vector']); t.links.new(k.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .85
    me.materials.append(m)
def shoot(path, eye, to, lens, w, h, ortho=None, bright=-1.35):
    sc = bpy.context.scene; c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(c); c.location = eye; c.rotation_euler = (Vector(to) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); c.data.lens = lens; sc.camera = c
    if ortho: c.data.type = 'ORTHO'; c.data.ortho_scale = ortho
    wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; t = wd.node_tree; s = t.nodes.new('ShaderNodeTexSky'); s.sky_type = 'NISHITA'; s.sun_elevation = rad(34); s.sun_rotation = rad(125); s.sun_size = rad(2.2); s.sun_intensity = .8; s.dust_density = 2.0; t.links.new(s.outputs[0], t.nodes['Background'].inputs[0]); t.nodes['Background'].inputs[1].default_value = .32
    sc.render.engine = 'CYCLES'; pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices(); [setattr(d, 'use', True) for d in pr.devices]; y = sc.cycles; y.device = 'GPU'; y.samples = 64; y.use_denoising = True; y.time_limit = 15; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = bright
    sc.render.resolution_x, sc.render.resolution_y = w, h; sc.render.filepath = path; os.makedirs(os.path.dirname(path), exist_ok=True); bpy.ops.render.render(write_still=True); print('wrote', path, flush=True)
def picture(view, names):
    bpy.ops.wm.read_factory_settings(use_empty=True); _glb.clear(); out = os.path.join(REN, 'people_%s.png' % view); W = 8
    if view.startswith('close'):  # four people, 4 m from the lens
        ground(); [load(n, 'Stand', (0, (i - 1.5) * .80, 0), 0) for i, n in enumerate(names[:4])]; shoot(out, (4, 0, 1.2), (0, 0, .93), 40, 1600, 1000)
    elif view in ('front', 'side', 'back'):  # one person at 4 m, standing and in three walking poses
        ground(); [load(names[0], q, (0, (i - 1.5) * (.78 if view != 'side' else 1.02), 0), {'front': 0, 'side': 90, 'back': 180}[view]) for i, q in enumerate(('Stand', 'Walk_00', 'Walk_03', 'Walk_08'))]; shoot(out.replace('.png', '_%s.png' % names[0]), (4, 0, 1.2), (0, 0, .93), 40 if view != 'side' else 34, 1600, 1000)
    elif view.startswith('faces'): ground(); [load(n, 'Stand', (0, (i % 4 - 1.5) * .56, 1.62 - PEOPLE[n]['H'] - .56 * 0), 0) for i, n in enumerate(names[:4])]; shoot(out, (4, 0, 1.50), (0, 0, 1.42), 62, 1600, 700)
    elif view == 'ten': ground(); [load(n, ('Walk_%02d' % (i * 5 % 12)) if i % 3 else 'Stand', (-(i % 3) * .5, (i - 3.5) * 1.0, 0), (55, -90, 100, -60, 20, 90, -100, -20)[i]) for i, n in enumerate(names[:8])]; shoot(out, (10, 0, 1.2), (0, 0, 1.0), 38, 1600, 640)
    elif view == 'far': ground(0, -200, 40, -90, 90); [load(n, 'Walk_%02d' % (i * 5 % 12), (-(8, 12, 16, 20, 24, 28, 30, 10)[i] + 8, (-1.6, 1.5, -2.6, .1, -.9, 5.6, 1.6, 3.0)[i], 0), (60, -90, 0, 90, 180, -60, 20, -120)[i]) for i, n in enumerate(names[:8])]; shoot(out, (8, 0, 1.2), (0, 0, 1.0), 50, 1600, 800)  # 8 to 30 m from the driver
    elif view == 'lineup': ground(); [load(n, 'Stand', (0, (i - 3.5) * .72, 0), (i - 3.5) * -3) for i, n in enumerate(names[:8])]; shoot(out, (5, 0, 1.2), (0, 0, .92), 29, 1600, 720)
    elif view.startswith('walk'):
        n = names[0]
        for i in range(12): r = i // 6; load(n, 'Walk_%02d' % i, ((i % 6 - 2.5) * 1.12, 0, -r * 2.15), {'walk': 0, 'walkfront': -60, 'walkback': 130}[view])
        for r in (0, 1): ground(-r * 2.15, -9, 9, -.9, 1.0)
        shoot(out, (0, -30, 1.2), (0, 0, -.12), 50, 1600, 1000, ortho=6.9)
    elif view == 'backs': ground(); [load(n, 'Walk_%02d' % (i * 7 % 12), (0, (i - 3.5) * .85, 0), 180 + (i % 2) * 30 - 15) for i, n in enumerate(names[:8])]; shoot(out, (6, 0, 1.2), (0, 0, .92), 30, 1600, 720)


def main():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['build']; names = a[1:] or list(PEOPLE)
    if a[0] == 'build':
        bpy.ops.wm.read_factory_settings(use_empty=True); fn = os.path.join(OUT, 'people.json')
        for n in names:
            row = build(n); rows = {r['name']: r for r in (json.load(open(fn)) if os.path.exists(fn) else [])}; rows[n] = row; open(fn, 'w').write(json.dumps([rows[k] for k in PEOPLE if k in rows], indent=1) + '\n')
    elif a[0] == 'render':
        for v in a[1:]: q = v.split(':'); picture(q[0], q[1].split(',') if len(q) > 1 else list(PEOPLE))
if __name__ == '__main__': main()
