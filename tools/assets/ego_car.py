"""The learner's own car: a generic left-hand-drive compact hatchback, built from splines (nothing traced, no brand).
Blender -b -P ego_car.py -- <import/assets folder> <renders/assets folder> [--export [--fresh]] [--render driver,front,rear,cabin]
--export bakes the shade, dust and wear of the cabin once (Cycles, about a minute) and keeps it beside the .glb until the shape changes; --fresh bakes again
+X forward, +Y left, Z up, metres, origin on the ground at the centre of the footprint.
Moving parts are separate objects with the origin on their pivot:
  Wheel_FL/FR/RL/RR spin about local Y; SteeringWheel turns about its local X (the column axis);
  Stalk_Indicator, Stalk_Wiper, Pedal_*, GearLever, Handbrake pivot at their base.
Screens and mirrors (InstrumentScreen, CentreScreen, Mirror_L/R/C) are single plain faces (the door mirrors slightly convex, 1.4 m radius), UV 0-1, U left to right and V up as the driver sees them.
The cabin has two UV sets: the first tiles grain and weave (12 cm), the second is one atlas for the whole cabin with contact shade, dust and wear.
Wiper_L and Wiper_R turn about their local Z (the spindle), 0 to WIPER_END degrees; the sheet Glass_Windscreen has UV = metres on the glass / (1.5, .86)."""
import bpy, math, os, sys, time
import numpy as np
from mathutils import Matrix, Vector
args = sys.argv[sys.argv.index('--') + 1:]; OUT, REN = args[0], args[1]; T0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
WB_F, WB_R, WHEEL_Z, WHEEL_R, WHEEL_Y = 1.30, -1.32, .318, .318, .772 # axles, hub height, tyre radius, half track
EYE = np.array([-.10, .36, 1.20]); SEAT_Y = .36; ARCH = .356
np.seterr(all='ignore') # this numpy build raises false matmul warnings on macOS; real problems are caught by the non-finite check below

# ================= textures (made here, nothing to license) =================
smooth = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def noise(n, octs, seed, fall=.55):
    r = np.random.default_rng(seed); out = np.zeros((n, n)); amp = 1
    for o in octs:
        g = r.random((o, o)); x = np.arange(n) * o / n; i = x.astype(int); f = x - i; f = f * f * (3 - 2 * f); j = (i + 1) % o; fx, fy = f[None, :], f[:, None]
        out += amp * ((g[np.ix_(i, i)] * (1 - fx) + g[np.ix_(i, j)] * fx) * (1 - fy) + (g[np.ix_(j, i)] * (1 - fx) + g[np.ix_(j, j)] * fx) * fy); amp *= fall
    return (out - out.min()) / (out.max() - out.min())
def image(name, rgb, data=False):
    if (rgb.shape[0] & (rgb.shape[0] - 1)) or (rgb.shape[1] & (rgb.shape[1] - 1)):  # Unreal takes only power-of-two sizes from a GLB
        H, W = (2 ** math.ceil(math.log2(v)) for v in rgb.shape[:2]); y, x = np.linspace(0, rgb.shape[0] - 1, H), np.linspace(0, rgb.shape[1] - 1, W); y0, x0 = y.astype(int), x.astype(int); y1, x1 = np.minimum(y0 + 1, rgb.shape[0] - 1), np.minimum(x0 + 1, rgb.shape[1] - 1); fy, fx = (y - y0)[:, None, None], (x - x0)[None, :, None]
        rgb = (rgb[y0][:, x0] * (1 - fx) + rgb[y0][:, x1] * fx) * (1 - fy) + (rgb[y1][:, x0] * (1 - fx) + rgb[y1][:, x1] * fx) * fy
    h, w = rgb.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=False); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    px = np.ones((h, w, 4), np.float32); px[..., :3] = np.clip(rgb, 0, 1); im.pixels.foreach_set(px.ravel()); im.pack(); return im
def nmap(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; l = np.sqrt(dx * dx + dy * dy + 1); return np.stack([-dx / l * .5 + .5, -dy / l * .5 + .5, 1 / l * .5 + .5], -1)
def srgb(l, tint): l = np.clip(l[..., None] * np.array(tint), 0, 1); return np.where(l < .0031308, l * 12.92, 1.055 * np.maximum(l, 1e-9) ** (1 / 2.4) - .055)
n = 512; yy, xx = np.mgrid[0:n, 0:n]
def cells(n, k, seed): # distances to the nearest two seeds of a jittered grid of k x k cells, repeating
    r = np.random.default_rng(seed).random((k, k, 2)) * .85 + .075; g = (np.arange(n) + .5) * k / n; X, Y = np.meshgrid(g, g); cx, cy = X.astype(int), Y.astype(int); a = np.full((n, n), 9.); b = a.copy()
    for i in (-1, 0, 1):
        for j in (-1, 0, 1): q = r[(cy + j) % k, (cx + i) % k]; d = np.hypot(cx + i + q[..., 0] - X, cy + j + q[..., 1] - Y); b = np.where(d < a, a, np.minimum(b, d)); a = np.minimum(a, d)
    return a, b
G_ = 1024; a, b = cells(G_, 132, 3); pits = np.clip((b - a) / .30, 0, 1) ** .7; GRAIN = pits * .8 + noise(G_, [256, 512], 4) * .25 + noise(G_, [40, 80], 6) * .35; TX_GRAIN = image('car_grain_normal', nmap(GRAIN, 1.5), True) # soft-touch grain, pebbles just under a millimetre
cr = np.abs(noise(G_, [48, 96], 3) - .5) * 2; TX_LEATHER = image('car_leather_normal', nmap(np.minimum(cr, .35) + .035 * pits, 4.4), True) # creases one to two millimetres apart
wv = np.where(((xx // 8) + (yy // 8)) % 2, np.sin(xx / 8 * math.pi) ** 2, np.sin(yy / 8 * math.pi) ** 2); fz = noise(n, [128, 256], 5)
TX_CLOTH_N = image('car_cloth_normal', nmap(wv * .8 + fz * .3, 1.0), True); TX_CLOTH = image('car_cloth_color', np.repeat((.17 + .07 * wv + .06 * (fz - .5))[..., None], 3, -1) * [1, 1.01, 1.05])
def weave(k, seed): # plain weave of k threads each way: height and one random shade per thread
    y, x = np.mgrid[0:G_, 0:G_] * k / G_; i, j = x.astype(int), y.astype(int); u, v = x - i, y - j; over = (i + j) % 2; h = np.where(over, np.sin(u * math.pi) * (.55 + .45 * np.sin(v * math.pi)), np.sin(v * math.pi) * (.55 + .45 * np.sin(u * math.pi))); q = np.random.default_rng(seed); w_, f_ = q.random((k, k)), q.random((k, k)); sl = noise(G_, [k // 2, k], seed)
    return h, np.where(over, w_[j // 6 % k, i], f_[j, i // 6 % k]) * .6 + sl * .4 # a thread keeps its shade for six crossings
wh, wt = weave(128, 7); TX_BAND = image('car_band_color', srgb((.045 + .16 * wt ** 1.6) * (.45 + .55 * wh), (1, .985, .96))); TX_BAND_N = image('car_band_normal', nmap(wh + .2 * noise(G_, [512], 8), 1.3), True) # dashboard band, melange
wh, wt = weave(170, 9); TX_KNIT = image('car_knit_color', srgb((.27 + .15 * wt) * (.72 + .28 * wh), (1, .975, .935))); TX_KNIT_N = image('car_knit_normal', nmap(wh * .8 + .4 * noise(G_, [256, 512], 10), .9), True) # pillars and roof lining
y, x = np.mgrid[0:G_, 0:G_] / G_; hx, hy = x * 34, y * 40; o_ = hy.astype(int) % 2 * .5; dh = np.hypot((hx + o_) % 1 - .5, (hy % 1 - .5) * .87); hole = np.clip((.30 - dh) / .05, 0, 1); TX_PERF = image('car_perforated_color', srgb(.019 * (1 - hole) + .0012, (1, 1, 1))); TX_PERF_N = image('car_perforated_normal', nmap(-np.clip((.36 - dh) / .12, 0, 1), 2.2), True)
def seg7(d, X, Y, x0, y0, w, h, t): # one digit, distances in pixels
    on = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg'}[d]; m = np.zeros(X.shape, bool)
    for s, (a, b, c, e) in dict(a=(0, h - t, w, h), g=(0, h / 2 - t / 2, w, h / 2 + t / 2), d=(0, 0, w, t), f=(0, h / 2, t, h), b=(w - t, h / 2, w, h), e=(0, 0, t, h / 2), c=(w - t, 0, w, h / 2)).items():
        if s in on: m |= (X >= x0 + a) & (X < x0 + c) & (Y >= y0 + b) & (Y < y0 + e)
    return m
def dials():
    W, H = 1024, 390; Y, X = np.mgrid[0:H, 0:W].astype(float); im = np.zeros((H, W, 3)) + [.008, .011, .016]
    for cx, val, col in ((215, .0, (.2, .65, 1)), (809, .13, (.2, .65, 1))):
        r = np.hypot(X - cx, Y - 185); a = (math.radians(225) - np.arctan2(Y - 185, X - cx)) % math.tau / math.radians(270); arc = a <= 1
        im[(r > 150) & (r < 156) & arc] = (.35, .38, .42); tick = np.abs(((a * 12 + .5) % 1) - .5) < .055; im[(r > 128) & (r < 150) & arc & tick] = (.9, .9, .92); im[(np.abs(((a * 48 + .5) % 1) - .5) < .11) & (r > 140) & (r < 150) & arc] = (.5, .52, .55)
        an = math.radians(225 - 270 * val); u = (X - cx) * math.cos(an) + (Y - 185) * math.sin(an); v = np.abs(-(X - cx) * math.sin(an) + (Y - 185) * math.cos(an)); im[(u > 62) & (u < 138) & (v < 3.4)] = (1, .25, .1); im[(r > 56) & (r < 59)] = col
    im[seg7('0', X, Y, 482, 170, 60, 110, 13)] = (.95, .96, 1); im[(np.abs(X - 512) < 130) & (np.abs(Y - 120) < 1.2)] = (.3, .33, .38)
    im[(np.abs(X - 512) < 90) & (np.abs(Y - 82) < 9)] = (.10, .12, .15); im[(X > 422) & (X < 540) & (np.abs(Y - 82) < 9)] = (.2, .7, .45); return im
def mapscreen():
    W, H = 1024, 600; Y, X = np.mgrid[0:H, 0:W].astype(float); im = np.zeros((H, W, 3)) + [.045, .055, .07]
    for a, b, c, w in ((.2, 1, -390, 9), (1, .35, -640, 7), (-.7, 1, 120, 7), (1, -.8, -350, 5), (.05, 1, -120, 6), (.1, 1, -520, 6), (1, .1, -900, 6), (1, .05, -230, 5)): im[np.abs(a * X + b * Y + c) / math.hypot(a, b) < w] = (.17, .19, .23)
    r = np.hypot(X - 560, Y - 285); im[np.abs(r - 58) < 11] = (.2, .22, .27); im[r < 47] = (.05, .11, .07); im[(np.abs(.2 * X + Y - 390) / 1.02 < 5) & (X < 505)] = (.15, .5, 1); im[(np.abs(r - 58) < 5) & (Y < 285)] = (.15, .5, 1)
    im[:, :92] = (.022, .026, .034)
    for k in range(5): im[(np.abs(X - 46) < 17) & (np.abs(Y - 90 - k * 105) < 17)] = ((.25, .55, .95) if k == 3 else (.33, .36, .4))
    im[Y > 556] = (.022, .026, .034); return im
TX_DIAL, TX_MAP = image('car_instrument_demo', dials()), image('car_centre_demo', mapscreen())
def dust(): # alpha of the film on the windscreen: thin in the two swept fans, thicker where no blade comes, with streaks along the sweep
    W, H = 2048, 1024; Y, X = np.mgrid[0:H, 0:W].astype(np.float32); y, h = (.5 - X / W) * 1.5, Y / H * .86; n1, n2 = noise(2048, [6, 13, 29], 21)[:H], noise(2048, [90, 200, 420], 22)[:H]; film = .55 + .45 * n1; sw = np.zeros((H, W)); st = np.zeros((H, W))
    for (py, ph, r0, r1, k) in ((.60, -.07, .10, .72, 31), (-.08, -.07, .08, .56, 32)):
        r_, an = np.hypot(y - py, h - ph), np.arctan2(h - ph, py - y); m = smooth(r_, r0, r0 + .012) * smooth(-r_, -r1, -r1 + .010) * smooth(-an, -1.92, -1.90) * smooth(an, .06, .08); q = np.random.default_rng(k).random(900); q = np.convolve(q, np.ones(3) / 3, 'same'); s_ = np.interp(r_, np.linspace(0, .8, 900), q); sw = np.maximum(sw, m); st = np.maximum(st, m * np.clip(s_ - .62, 0, 1) * (.4 + n1)); st = np.maximum(st, .32 * np.exp(-((r_ - r1) / .004) ** 2) * (an > .07) * (an < 1.9) * n1)
    g = np.random.default_rng(23); sp = np.zeros((H, W)); u = g.integers(0, H * W, 2600); sp.ravel()[u] = g.random(2600); sp = np.maximum(sp, np.maximum(np.roll(sp, 1, 0), np.roll(sp, 1, 1)) * .7)
    a = .030 * film * (1 - .72 * sw) + .055 * st + .10 * sp * (1 - .6 * sw) + .010 * n2 * (1 - .5 * sw); a *= 1 + 1.3 * smooth(-h, -.05, 0); return np.clip(a * 1.7, 0, .30)

# ================= materials =================
MAT = {}; ATLAS = 2048; TX_TONE, TX_ORM = [bpy.data.images.new(k, ATLAS, ATLAS, alpha=False) for k in ('car_cabin_tone', 'car_cabin_orm')]; TX_ORM.colorspace_settings.name = 'Non-Color' # filled by the bake at the end
gt = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree'); gt.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat') # the exporter looks for this name
def cabin(name, color, rough=.5, metal=0, normal=None, nk=.6, tex=None, coat=0):
    """Material of the cabin: colour, roughness and metal are multiplied by the atlas on the second UV set (tone .5 and roughness .85 are neutral)."""
    m = mat(name, color, rough, metal, coat, normal, tex, nk=nk); N, L = m.node_tree.nodes, m.node_tree.links; I = N['Principled BSDF'].inputs; uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'Atlas'
    o = N.new('ShaderNodeTexImage'); o.image = TX_ORM; L.new(uv.outputs[0], o.inputs[0]); q = N.new('ShaderNodeSeparateColor'); L.new(o.outputs[0], q.inputs[0]); g = N.new('ShaderNodeGroup'); g.node_tree = gt; L.new(q.outputs[0], g.inputs[0])
    for k, sock, v in ((1, 'Roughness', rough / .85), (2, 'Metallic', metal)): f = N.new('ShaderNodeMath'); f.operation = 'MULTIPLY'; f.inputs[1].default_value = v; L.new(q.outputs[k], f.inputs[0]); L.new(f.outputs[0], I[sock])
    if not tex: t = N.new('ShaderNodeTexImage'); t.image = TX_TONE; L.new(uv.outputs[0], t.inputs[0]); x = N.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = 1; x.inputs[7].default_value = (*[min(2 * c, 1) for c in color], 1); L.new(t.outputs[0], x.inputs[6]); L.new(x.outputs[2], I['Base Color'])
def mat(name, color, rough=.5, metal=0, coat=0, normal=None, tex=None, emit=None, alpha=1, spec=.5, nk=.6):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']; I = b.inputs
    I['Base Color'].default_value = (*color, 1); I['Roughness'].default_value = rough; I['Metallic'].default_value = metal; I['Specular IOR Level'].default_value = spec
    if coat: I['Coat Weight'].default_value = coat; I['Coat Roughness'].default_value = .03
    if tex: t = N.new('ShaderNodeTexImage'); t.image = tex; L.new(t.outputs[0], I['Base Color'])
    if normal: t = N.new('ShaderNodeTexImage'); t.image = normal; q = N.new('ShaderNodeNormalMap'); q.inputs[0].default_value = nk; L.new(t.outputs[0], q.inputs[1]); L.new(q.outputs[0], I['Normal'])
    if emit:
        I['Emission Strength'].default_value = emit[1]
        if isinstance(emit[0], tuple): I['Emission Color'].default_value = (*emit[0], 1)
        else: t = N.new('ShaderNodeTexImage'); t.image = emit[0]; L.new(t.outputs[0], I['Emission Color'])
    if alpha < 1: I['Alpha'].default_value = alpha; m.surface_render_method = 'BLENDED'
    m.use_backface_culling = alpha == 1 and name not in ('Glass_Frit', 'Gap_Black', 'Underbody'); MAT[name] = m; return m # culling off exports as doubleSided
mat('Body_Paint', (.018, .085, .19), .34, .35, coat=1)
mat('Gap_Black', (.006, .006, .006), .9); mat('Trim_Gloss_Black', (.008, .008, .009), .12, coat=.5); mat('Trim_Black', (.015, .015, .0155), .82, normal=TX_GRAIN, nk=.45); mat('Seal_Rubber', (.010, .010, .010), .92)
mat('Chrome', (.75, .76, .78), .12, 1); mat('Satin_Metal', (.45, .46, .48), .32, 1); mat('Alloy', (.42, .43, .45), .28, .9, coat=.4); mat('Alloy_Dark', (.05, .05, .055), .4, .6)
mat('Tyre', (.014, .014, .014), .82); mat('Brake_Disc', (.4, .4, .41), .35, 1); mat('Underbody', (.012, .012, .012), .9); mat('Plate_White', (.75, .76, .77), .4)
mat('Glass_Windscreen', (.75, .85, .82), .0, alpha=.05); mat('Glass_Tint', (.10, .13, .13), .0, alpha=.22); mat('Glass_Lens', (.8, .8, .82), .02, alpha=.12); mat('Glass_Frit', (.004, .004, .004), .25)
mat('Mirror_Glass', (.88, .89, .9), .0, 1); mat('Lamp_Housing', (.02, .02, .022), .3, .3); mat('Lamp_Reflector', (.7, .7, .72), .15, 1)
for k, c, e in (('Light_Headlight', (.85, .87, .9), (1, .96, .9)), ('Light_Daytime', (.85, .87, .9), (.92, .96, 1)), ('Light_Brake', (.35, .004, .004), (1, .02, .01)), ('Light_Tail', (.25, .003, .003), (1, .015, .01)), ('Light_Indicator_L', (.55, .16, .01), (1, .32, .01)), ('Light_Indicator_R', (.55, .16, .01), (1, .32, .01)), ('Light_Reverse', (.7, .7, .7), (1, 1, 1))): mat(k, c, .18, coat=1, emit=(e, .02))
cabin('Dash_Soft', (.022, .0225, .0238), .62, normal=TX_LEATHER, nk=.6); cabin('Dash_Hard', (.030, .0305, .0315), .84, normal=TX_GRAIN, nk=.5); cabin('Dash_Fabric', (.1, .1, .1), 1, normal=TX_BAND_N, tex=TX_BAND, nk=.8); cabin('Speaker_Grille', (.02, .02, .02), .95, normal=TX_PERF_N, tex=TX_PERF, nk=.8)
cabin('Cabin_Black', (.021, .021, .0215), .66); cabin('Cabin_Gloss', (.008, .008, .009), .14); cabin('Cabin_Satin', (.45, .46, .48), .30, 1); cabin('Thread', (.13, .13, .135), .8); cabin('Belt', (.02, .02, .021), .7, normal=TX_CLOTH_N)
cabin('Headliner', (.42, .41, .39), 1, normal=TX_KNIT_N, tex=TX_KNIT, nk=.5); cabin('Pillar_Trim', (.30, .295, .28), 1, normal=TX_KNIT_N, tex=TX_KNIT, nk=.7); cabin('Seat_Cloth', (.2, .2, .21), 1, tex=TX_CLOTH, normal=TX_CLOTH_N); cabin('Seat_Bolster', (.022, .022, .024), .6, normal=TX_LEATHER)
cabin('Carpet', (.016, .016, .017), 1, normal=TX_CLOTH_N); cabin('Leather', (.019, .019, .0197), .48, normal=TX_LEATHER, nk=.5); cabin('Switch_Red', (.35, .01, .01), .4); mat('Symbol_White', (.7, .7, .7), .5, emit=((1, 1, 1), .15))
CABIN = {'Dashboard': 1, 'DoorTrim': .5, 'Pillars': .5, 'SteeringWheel': .8, 'Stalk_Indicator': .5, 'Stalk_Wiper': .5, 'Console': .3, 'GearLever': .3, 'Handbrake': .3, 'Interior': .14, 'Seats': .14, 'Pedal_Clutch': .2, 'Pedal_Brake': .2, 'Pedal_Accelerator': .2} # objects in the atlas and the share of full resolution they get
SWAP = {'Trim_Black': 'Cabin_Black', 'Trim_Gloss_Black': 'Cabin_Gloss', 'Satin_Metal': 'Cabin_Satin', 'Chrome': 'Cabin_Satin', 'Seal_Rubber': 'Cabin_Black', 'Underbody': 'Cabin_Black', 'Switch': 'Cabin_Black', 'Dash_Decor': 'Cabin_Satin'} # in the cabin these share a material
mat('Screen_Instrument', (.004, .004, .005), .22, emit=(TX_DIAL, 1)); mat('Screen_Centre', (.004, .004, .005), .16, emit=(TX_MAP, 1))

# ================= mesh plumbing =================
def newell(P): Q = np.roll(P, -1, 0); return np.array([((P[:, 1] - Q[:, 1]) * (P[:, 2] + Q[:, 2])).sum(), ((P[:, 2] - Q[:, 2]) * (P[:, 0] + Q[:, 0])).sum(), ((P[:, 0] - Q[:, 0]) * (P[:, 1] + Q[:, 1])).sum()]) / 2
def unit(v): return v / max(np.linalg.norm(v), 1e-12)
OBJ = []
class Obj:
    """Collects geometry; coordinates are local to `origin`/`rot`."""
    def __init__(s, name, origin=(0, 0, 0), rot=None): s.name, s.origin, s.rot = name, origin, rot; s.v, s.f, s.n, s.t, s.uv, s.k = [], [], [], [], [], 0; OBJ.append(s)
    def add(s, V, F, CN, tags, M=None, uv=None):
        V = np.asarray(V, float)
        if M is not None:
            A = np.array(M)[:3, :3]; V = V @ A.T + np.array(M)[:3, 3]; B = np.linalg.inv(A).T; flip = np.linalg.det(A) < 0; CN = [[unit(B @ c) for c in q] for q in CN]
            if flip: F = [f[::-1] for f in F]; CN = [q[::-1] for q in CN]; uv = uv and [q[::-1] for q in uv]
        s.v.append(V); s.f += [[i + s.k for i in f] for f in F]; s.n += CN; s.t += tags if isinstance(tags, list) else [tags] * len(F); s.uv += uv or [None] * len(F); s.k += len(V)
    def make(s, root):
        V = np.concatenate(s.v); me = bpy.data.meshes.new(s.name); me.from_pydata(V.tolist(), [], s.f)
        tg = [('Light_Indicator_L' if V[f].mean(0)[1] + s.origin[1] > 0 else 'Light_Indicator_R') if t == 'Light_Indicator' else t for t, f in zip(s.t, s.f)]; tg = [SWAP.get(t, t) for t in tg] if s.name in CABIN else tg; ms = sorted(set(tg))
        for m in ms: me.materials.append(MAT[m])
        me.polygons.foreach_set('material_index', [ms.index(t) for t in tg]); me.polygons.foreach_set('use_smooth', [True] * len(s.f)); uv = []
        for f, c, u in zip(s.f, s.n, s.uv): # box projection, one texture repeat = 12 cm
            if u is None: a = int(np.argmax(np.abs(np.sum(c, 0)))); i, j = ((1, 2), (0, 2), (0, 1))[a]; u = [(V[k][i] / .12, V[k][j] / .12) for k in f]
            uv += u
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.array(uv, np.float32).ravel()); me.normals_split_custom_set([tuple(map(float, x)) for c in s.n for x in c])
        o = bpy.data.objects.new(s.name, me); sc.collection.objects.link(o); o.location = s.origin; o.parent = root
        if s.rot is not None: o.rotation_euler = s.rot.to_euler()
        return o
def auto_normals(V, F, thr=48):
    """Area-weighted corner normals, split where faces meet at more than thr degrees."""
    fn = [newell(V[f]) for f in F]; fu = [unit(x) for x in fn]; at = {}; c = math.cos(math.radians(thr))
    for i, f in enumerate(F):
        for k in f: at.setdefault(k, []).append(i)
    return [[unit(sum(fn[j] for j in at[k] if fu[j] @ fu[i] > c)) for k in f] for i, f in enumerate(F)]
def solid(o, VF, tag, M=None, thr=48, both=False):
    V, F = np.asarray(VF[0], float), VF[1]; CN = auto_normals(V, F, thr); M = np.eye(4) if M is None else np.array(M); o.add(V, F, CN, tag, M)
    if both: o.add(V, F, CN, tag, np.diag([1, -1, 1, 1]) @ M) # mirrored copy on the other side of the car
def at(x, y, z, rx=0, ry=0, rz=0): return np.array(Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(rz), 4, 'Z') @ Matrix.Rotation(math.radians(ry), 4, 'Y') @ Matrix.Rotation(math.radians(rx), 4, 'X'))
def loft(R, cap=True, closed_u=False):
    """Closed rings of equal length, listed so that consecutive rings and points give outward faces (fixed up by volume)."""
    R = [np.asarray(r, float) for r in R]; m = len(R[0]); V = np.concatenate(R); k = len(R); F = [[i * m + j, i * m + (j + 1) % m, (i + 1) % k * m + (j + 1) % m, (i + 1) % k * m + j] for i in range(k if closed_u else k - 1) for j in range(m)]
    if cap and not closed_u: F += [list(range(m))[::-1], [(k - 1) * m + j for j in range(m)]]
    if sum(V[f].mean(0) @ newell(V[f]) for f in F) < 0: F = [f[::-1] for f in F]
    return V, F
def rrect(a, b, r, k=5): r = min(r, a * .999, b * .999); return np.array([(sx * (a - r) + r * math.cos(t), sy * (b - r) + r * math.sin(t)) for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))) for t in [(q + i / k) * math.pi / 2 for i in range(k + 1)]])
def rbox(lx, ly, lz, r=.01, k=4, corner=None):
    """Box with rounded edges, centred; `corner` rounds the outline in the YZ plane more than the edge bevel r."""
    c = corner or r; e = min(r, lx / 2 * .999); R = []
    for i in range(k + 1): t = i / k * math.pi / 2; d = e * (1 - math.sin(t)); q = rrect(ly / 2 - d, lz / 2 - d, max(c - d, .0004)); R.append(np.c_[np.full(len(q), -lx / 2 + e * (1 - math.cos(t))), q])
    return loft(R + [np.c_[-q[:, 0], q[:, 1:]] for q in R[::-1]])
def lathe(prof, k=48, axis='x', closed=False):
    """prof: (along axis, radius)."""
    P = []
    for a, r in prof: t = np.arange(k) * math.tau / k; c, s_ = r * np.cos(t), r * np.sin(t); f = np.full(k, float(a)); P.append(np.c_[f, c, s_] if axis == 'x' else np.c_[c, f, s_] if axis == 'y' else np.c_[c, s_, f])
    return loft(P, not closed, closed)
def cyl(r, l, b=.002, k=32, axis='x', r2=None): r2 = r2 or r; h = l / 2; return lathe([(-h, r - b), (-h + b, r), (h - b, r2), (h, r2 - b)], k, axis)
def tube(path, rad, k=14, closed=False):
    P = np.asarray(path, float); m = len(P); rad = np.broadcast_to(rad, (m,)); T = np.array([unit((P[(i + 1) % m] if closed or i < m - 1 else P[i]) - (P[i - 1] if closed or i else P[i])) for i in range(m)]); up = np.array([0, 0, 1.]) if abs(T[0][2]) < .9 else np.array([1., 0, 0]); R = []
    for i in range(m): a = unit(np.cross(T[i], up)); b = np.cross(a, T[i]); up = b; R.append([P[i] + rad[i] * (a * math.cos(t) + b * math.sin(t)) for t in np.arange(k) * math.tau / k])
    return loft(R, not closed, closed)
def bs(C, t, closed=False):
    """Uniform cubic B-spline along the first axis (the limit of subdividing the control cage)."""
    C = np.asarray(C, float); m = len(C); t = np.asarray(t, float); i = np.floor(t).astype(int)
    if closed: g = lambda j: C[j % m]
    else: i = np.minimum(i, m - 2); E = np.concatenate([[2 * C[0] - C[1]], C, [2 * C[-1] - C[-2]]]); g = lambda j: E[j + 1]
    f = (t - i).reshape(-1, *[1] * (C.ndim - 1)); return ((1 - f) ** 3 * g(i - 1) + (3 * f ** 3 - 6 * f * f + 4) * g(i) + (-3 * f ** 3 + 3 * f * f + 3 * f + 1) * g(i + 1) + f ** 3 * g(i + 2)) / 6

def box(lx, ly, lz): x, y, z = lx / 2, ly / 2, lz / 2; return np.array([(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]), [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]] # sharp, for parts below a millimetre or two
def bar(lx, ly, lz, r=.001): # box with one bevel all round, 44 triangles
    x, y, z = lx / 2, ly / 2, lz / 2; q = lambda a, b: [(a, b - r), (a - r, b), (-a + r, b), (-a, b - r), (-a, -b + r), (-a + r, -b), (a - r, -b), (a, -b + r)]; return loft([[(s_, u * k0, v * k1) for u, v in q(y, z)] for s_, k0, k1 in ((-x, 1 - r / y, 1 - r / z), (-x + r, 1, 1), (x - r, 1, 1), (x, 1 - r / y, 1 - r / z))])
def plate(lx, ly, h, r, b=.0006, k=3): return loft([np.c_[rrect(lx / 2 - d, ly / 2 - d, max(r - d, .0003), k), np.full(4 * k + 4, z)] for z, d in ((0, 0), (h - b, 0), (h - .3 * b, .3 * b), (h, b))]) # rounded plate lying on z = 0
def frame(p, n, t): M = np.eye(4); n = unit(n); t = unit(t - n * (t @ n)); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = t, np.cross(n, t), n, p; return M # x along t, z along n
def resample(P, step): P = np.asarray(P, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, :3], axis=0), axis=1))]; k = max(int(round(d[-1] / step)), 1); q = np.linspace(0, d[-1], k + 1); return np.stack([np.interp(q, d, P[:, i]) for i in range(P.shape[1])], 1)
def stitches(o, P, N, side=0, pitch=.0058, l=.0041, w=.00052, h=.00048, tag='Thread'):
    """Sewn thread along a line on a surface with normals N, moved sideways by `side`."""
    Q = resample(np.c_[P, N], pitch); V, F = [], []; S_ = [(-.5, -.0008), (-.36, .8), (0, 1), (.36, .8), (.5, -.0008)]
    for a, b in zip(Q[:-1], Q[1:]):
        M = frame((a + b)[:3] / 2, (a + b)[3:], (b - a)[:3]); k = len(V) * 20; V.append(np.array([(l * x, side + w * c * (1 if e > 0 else .7), h * e * d if e > 0 else e) for x, e in S_ for c, d in ((1, -.3), (.55, .95), (-.55, .95), (-1, -.3))]) @ M[:3, :3].T + M[:3, 3]); F += [[k + i * 4 + j, k + i * 4 + 1 + j, k + i * 4 + 5 + j, k + i * 4 + 4 + j][::-1] for i in range(4) for j in range(3)]
    V = np.concatenate(V); F = F if newell(V[F[4]]) @ Q[0, 3:] > 0 else [f[::-1] for f in F]; solid(o, (V, F), tag, thr=80)
def text(o, word, size, tag, fn): # flat letters; fn puts (n, 2) points, centred, onto a surface
    c = bpy.data.curves.new('t', 'FONT'); c.body = word; c.size = size; c.align_x, c.align_y = 'CENTER', 'CENTER'; c.resolution_u = 2; q = bpy.data.objects.new('t', c); sc.collection.objects.link(q); bpy.context.view_layer.update(); me = q.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); V = np.array([v.co[:2] for v in me.vertices]); F = [list(f.vertices) for f in me.polygons]; bpy.data.objects.remove(q); W = fn(V); solid(o, (W, F), tag)
class Surf:
    def fine(s, cuts, where): # extra lines through a region, so that rounded outlines cut into it stay round
        for k, vals in cuts:
            for v in vals: s.cut(lambda V: np.where(where(V), V[:, k] - v, 1.))
        return s
    """Smooth surface that can be sliced exactly along signed-distance curves. V columns: position, normal, then free attributes."""
    def __init__(s, V, F, T, flat=None): s.V, s.F, s.T, s.flat = V, F, T, flat or [False] * len(F)
    @staticmethod
    def grid(P, attr, tag, closed=False, out=None):
        """P (nv, nu, 3), attr (nv, nu, k). out(centres) gives a direction the normals should agree with."""
        nv, nu = P.shape[:2]; X = P.reshape(-1, 3); w = {}; ix = [w.setdefault(tuple(q), i) for i, q in enumerate(np.round(X, 5).tolist())]; F = []
        for i in range(nv - 1):
            for j in range(nu if closed else nu - 1):
                f = [ix[i * nu + j], ix[i * nu + (j + 1) % nu], ix[(i + 1) * nu + (j + 1) % nu], ix[(i + 1) * nu + j]]; f = [a for a, b in zip(f, f[1:] + f[:1]) if a != b]
                if len(f) > 2: F.append(f)
        FN = np.array([newell(X[f]) for f in F]); C = np.array([X[f].mean(0) for f in F])
        if (FN * out(C)).sum() < 0: F = [f[::-1] for f in F]; FN = -FN
        N = np.zeros_like(X)
        for f, q in zip(F, FN): N[f] += q
        N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]; return Surf(np.c_[X, N, attr.reshape(len(X), -1)], F, [tag] * len(F))
    def mean(s): L = np.array([len(f) for f in s.F]); fl = np.concatenate([np.asarray(f) for f in s.F]); return np.add.reduceat(s.V[fl], np.r_[0, np.cumsum(L)[:-1]], axis=0) / L[:, None]
    def cut(s, fn):
        d = fn(s.V); d = np.where(np.abs(d) < 2e-4, 0, d); sg = np.sign(d).astype(int).tolist(); new, A, B, F, T, G = {}, [], [], [], [], []; n0 = len(s.V)
        for f, t, g in zip(s.F, s.T, s.flat):
            q = [sg[i] for i in f]
            if min(q) >= 0 or max(q) <= 0: F.append(f); T.append(t); G.append(g); continue
            hi, lo = [], []
            for a, b in zip(f, f[1:] + f[:1]):
                if sg[a] >= 0: hi.append(a)
                if sg[a] <= 0: lo.append(a)
                if sg[a] * sg[b] < 0:
                    e = (min(a, b), max(a, b))
                    if e not in new: new[e] = n0 + len(A); A.append(e[0]); B.append(e[1])
                    hi.append(new[e]); lo.append(new[e])
            for p in (hi, lo):
                if len(p) > 2: F.append(p); T.append(t); G.append(g)
        if A: k = (d[A] / (d[A] - d[B]))[:, None]; W = s.V[A] * (1 - k) + s.V[B] * k; W[:, 3:6] /= np.linalg.norm(W[:, 3:6], axis=1)[:, None]; s.V = np.r_[s.V, W]
        s.F, s.T, s.flat = F, T, G; return s
    def paint(s, fn, tag, only=None, cut=True):
        if cut: s.cut(fn)
        d = fn(s.mean()); s.T = [tag if x < 0 and (only is None or t in only) else t for x, t in zip(d, s.T)]; return s
    def pick(s, tags, inv=False): k = [i for i, t in enumerate(s.T) if (t in tags) != inv]; return Surf(s.V.copy(), [list(s.F[i]) for i in k], [s.T[i] for i in k], [s.flat[i] for i in k])
    def drop(s, tags): q = s.pick(tags, True); s.F, s.T, s.flat = q.F, q.T, q.flat; return s
    def push(s, d): s.V = s.V.copy(); s.V[:, :3] += s.V[:, 3:6] * d; return s
    def border(s, idx=None):
        E = {}
        for i in (range(len(s.F)) if idx is None else idx):
            f = s.F[i]
            for a, b in zip(f, f[1:] + f[:1]):
                if (b, a) in E: del E[(b, a)]
                else: E[(a, b)] = i
        return E
    def sink(s, tag, depth, wall, floor):
        """Push the faces with this tag inwards and wall the sides: panel gaps, grilles, lamp recesses."""
        idx = [i for i, t in enumerate(s.T) if t == tag]
        if not idx: return s
        E = s.border(idx); u = sorted({k for i in idx for k in s.F[i]}); m = {k: len(s.V) + j for j, k in enumerate(u)}; W = s.V[u].copy(); W[:, :3] -= W[:, 3:6] * depth; s.V = np.r_[s.V, W]
        for a, b in E: s.F.append([a, b, m[b], m[a]]); s.T.append(wall); s.flat.append(True)
        for i in idx: s.F[i] = [m[k] for k in s.F[i]]; s.T[i] = floor
        return s
    def groove(s, fn, where=None, hw=.0019, depth=.012, only=('Body_Paint',)):
        """A shut line along fn = 0."""
        big = lambda V: fn(V) if where is None else np.where(where(V), fn(V), 1.)
        s.cut(lambda V: fn(V) - hw); s.cut(lambda V: fn(V) + hw); C = s.mean(); d = np.abs(fn(C)) < hw
        if where is not None: d &= where(C)
        s.T = ['_g' if x and t in only else t for x, t in zip(d, s.T)]; return s.sink('_g', depth, 'Gap_Black', 'Gap_Black')
    def skin(s, depth, inner, edge, dfn=None):
        """Give the shell thickness: an inside surface plus walls round every opening."""
        E = s.border(); nf = len(s.F); k = len(s.V); W = s.V.copy(); dd = depth if dfn is None else dfn(s.V)[:, None]; W[:, :3] -= W[:, 3:6] * dd; W[:, 3:6] *= -1; it = [inner(c) for c in s.mean()]; s.V = np.r_[s.V, W]
        for i in range(nf):
            if s.flat[i] or s.T[i] == 'Gap_Black': continue
            s.F.append([j + k for j in s.F[i]][::-1]); s.T.append(it[i]); s.flat.append(False)
        for a, b in E: s.F.append([b, a, a + k, b + k]); s.T.append(edge); s.flat.append(True)
        return s
    def to(s, o, M=None, uv=None):
        used = sorted({k for f in s.F for k in f}); m = {k: i for i, k in enumerate(used)}; CN = []
        for f, g in zip(s.F, s.flat): n_ = unit(newell(s.V[f][:, :3])); CN.append([n_] * len(f) if g else [s.V[k, 3:6] for k in f])
        o.add(s.V[used][:, :3], [[m[k] for k in f] for f in s.F], CN, list(s.T), M, uv and [[tuple(q) for q in uv(s.V[f])] for f in s.F]); return s
    def contour(s, fn):
        """The curves fn = 0 as open or closed chains of rows of V."""
        s.cut(fn); on = np.abs(fn(s.V)) < 2e-4; nx = {}
        for f in s.F:
            for a, b in zip(f, f[1:] + f[:1]):
                if on[a] and on[b]: nx.setdefault(a, set()).add(b); nx.setdefault(b, set()).add(a)
        ends = [k for k in nx if len(nx[k]) == 1] + list(nx); seen, out = set(), []
        for k in ends:
            if k in seen: continue
            c = [k]; seen.add(k)
            while True:
                q = [j for j in nx[c[-1]] if j not in seen]
                if not q: break
                c.append(q[0]); seen.add(q[0])
            if len(c) > 2: out.append(s.V[c + ([k] if k in nx[c[-1]] and len(c) > 3 else [])])
        return out
# signed distances (negative inside)
def rnd(r, *d): D = np.stack(d) + r; return np.minimum(D.max(0), 0) + np.sqrt((np.maximum(D, 0) ** 2).sum(0)) - r
def poly(u, v, pts, r=0):
    P = np.array(pts, float); d = np.full(u.shape, 1e9); s_ = np.ones(u.shape)
    for a, b in zip(P, np.roll(P, 1, 0)):
        e = b - a; wx, wy = u - a[0], v - a[1]; h = np.clip((wx * e[0] + wy * e[1]) / (e @ e), 0, 1); d = np.minimum(d, (wx - e[0] * h) ** 2 + (wy - e[1] * h) ** 2)
        c1, c2, c3 = v >= a[1], v < b[1], e[0] * wy > e[1] * wx; s_ = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s_, s_)
    return s_ * np.sqrt(d) - r
def line(u, v, a, b): e = np.array(b) - np.array(a); e = e / np.hypot(*e); return e[0] * (v - a[1]) - e[1] * (u - a[0]) # positive to the left of a->b

# ================= body: two spline skins, below and above the belt line =================
LOW = np.array([(2.15, 0), (2.145, .22), (2.115, .46), (2.03, .68), (1.86, .825), (1.55, .892), (1.10, .905), (.50, .905), (-.20, .905), (-.85, .905), (-1.40, .90), (-1.82, .85), (-2.05, .70), (-2.135, .42), (-2.15, 0)])
BASE = np.array([(1.11, 0), (1.095, .20), (1.05, .40), (.965, .60), (.83, .742), (.62, .788), (.30, .806), (-.08, .813), (-.48, .813), (-.90, .804), (-1.30, .782), (-1.63, .725), (-1.85, .59), (-1.97, .34), (-2.0, 0)])
TOP = np.array([(.33, 0), (.325, .16), (.305, .33), (.26, .475), (.17, .565), (.02, .595), (-.18, .61), (-.42, .617), (-.68, .617), (-.95, .61), (-1.20, .595), (-1.42, .555), (-1.57, .46), (-1.66, .27), (-1.70, 0)])
def roofz(x, y): return np.interp(-x, [-.36, -.1, .3, .8, 1.3, 1.7], [1.416, 1.456, 1.478, 1.470, 1.428, 1.368]) - .078 * (np.abs(y) / .6) ** 2.2
def basez(x, y): return np.interp(x, [-2.0, -1.3, 0, .8, .95, 1.11], [1.03, 1.012, .985, .972, .985, 1.0])
def ring(h): return np.r_[h, (h * [1, -1, 1])[-2:0:-1]] # left half -> whole ring
wf = lambda x: np.interp(x, [.9, 1.4, 1.8, 2.15], [0, .30, .70, 1]); wr = lambda x: np.interp(-x, [.6, 1.6, 2.15], [0, .5, 1])
ROWS = [(.20, .175, .23, .30, .25, .76), (.19, .165, .215, .11, .10, .85), (.235, .20, .26, .035, .035, .885), (.36, .33, .40, .004, 0, .899), (.50, .50, .54, 0, .002, .903), (.60, .64, .68, .008, .012, .903), (.672, .76, .80, .03, .03, .899), (.722, .86, .90, .072, .05, .886), (.762, .935, .985, .15, .085, .864)]
cage = []
for zf, zs, zr, of, or_, w in ROWS:
    x = LOW[:, 0] - of * smooth(LOW[:, 0], .9, 2.0) + or_ * smooth(-LOW[:, 0], 1.0, 2.0); cage.append(np.c_[x, LOW[:, 1] * w / .905, zs + (zf - zs) * wf(LOW[:, 0]) + (zr - zs) * wr(LOW[:, 0])])
b0 = np.c_[BASE, basez(BASE[:, 0], BASE[:, 1])]; sh = cage[-1]
for f in (.10, .40, .74): q = sh * (1 - f) + b0 * f; q[:, 2] += .050 * math.sin(math.pi * min(f * 1.15, 1)) * smooth(sh[:, 0], 1.0, 2.0) + .006 * math.sin(math.pi * f); cage.append(q)
cage.append(b0); CL = np.stack([ring(q) for q in cage])
nh = 215; ref = bs(LOW, np.linspace(0, 14, 1401)); L_ = np.r_[0, np.cumsum(np.hypot(*np.diff(ref, axis=0).T))]; half = np.interp(np.linspace(0, L_[-1], nh + 1), L_, np.linspace(0, 14, 1401)); TU = np.r_[half, 28 - half[-2:0:-1]]
def skin_grid(cage3, tv): return bs(bs(cage3, tv).swapaxes(0, 1), TU, True).swapaxes(0, 1)
def arcs(P): # distance along each row from the front centre / rear centre, same on both sides
    d = np.linalg.norm(np.diff(P[:, :nh + 1], axis=1), axis=2); c = np.c_[np.zeros(len(P)), np.cumsum(d, 1)]; full = np.c_[c, c[:, -2:0:-1]]; return full, c[:, -1:] - full
tv = np.r_[np.linspace(0, 8, 78), np.linspace(8, 12, 46)[1:]]; P = skin_grid(CL, tv); sg = np.sign(P[..., 1])
# sculpting: shoulder crease, door scallop, wheel arch flares
X, Y, Z = P[..., 0], np.abs(P[..., 1]), P[..., 2]; side = smooth(Y, .6, .8); zc = .815 + .018 * (-X) ; d = Z - zc; fade = smooth(X, -1.95, -1.5) * smooth(-X, -1.75, -1.2)
add = .011 * np.where(d > 0, np.exp(-(d / .022) ** 2), np.exp(-(d / .075) ** 2)) * fade - .008 * np.exp(-((Z - .45) / .12) ** 2) * smooth(X, -1.05, .0) * smooth(-X, -1.05, .0)
for wx in (WB_F, WB_R): rr = np.hypot(X - wx, Z - WHEEL_Z); add += .013 * np.exp(-((rr - ARCH - .012) / .032) ** 2)
P[..., 1] += sg * add * side; sF, sR = arcs(P); LB = Surf.grid(P, np.stack([sF, sR, np.repeat(tv[:, None], P.shape[1], 1)], -1), 'Body_Paint', True, lambda C: C - [0, 0, .55])
print('body extents', P.reshape(-1, 3).min(0).round(3), P.reshape(-1, 3).max(0).round(3))
def surf_at(S, a, b, ax, sgn): # position and normal of the skin nearest to a point seen along axis ax
    o = [i for i in range(3) if i != ax]; V = S.V[S.V[:, ax] * sgn > .3]; r = V[np.argmin((V[:, o[0]] - a) ** 2 + (V[:, o[1]] - b) ** 2)]; return r[:3].copy(), r[3:6].copy()
SKIN = Surf(LB.V.copy(), [], [])
x_, y_, z_ = (lambda V: V[:, 0]), (lambda V: np.abs(V[:, 1])), (lambda V: V[:, 2]); s1, s2, lev = (lambda V: V[:, 6]), (lambda V: V[:, 7]), (lambda V: V[:, 8])
# wheel openings
for wx in (WB_F, WB_R): LB.paint(lambda V: np.where(y_(V) > .45, np.hypot(x_(V) - wx, z_(V) - WHEEL_Z) - ARCH, 1), '_hole')
LB.drop(['_hole'])
# lamps
HEAD = lambda V: poly(s1(V), z_(V), [(.50, .665), (.53, .695), (.80, .735), (1.08, .775), (1.13, .762), (1.02, .69), (.78, .652)], .012)
TAIL = lambda V: np.where(x_(V) < 0, poly(s2(V), z_(V), [(.40, .835), (.40, .895), (.70, .915), (1.02, .925), (1.05, .90), (.94, .82), (.80, .775), (.62, .785)], .012), 1)
front = lambda f: (lambda V: np.where(x_(V) > 0, f(V), 1))
LB.paint(front(HEAD), '_head'); LB.paint(TAIL, '_tail')
GR_UP = front(lambda V: poly(s1(V), z_(V), [(-.01, .632), (.40, .640), (.455, .668), (.40, .668), (-.01, .664)], .008)); GR_LO = front(lambda V: poly(s1(V), z_(V), [(-.01, .275), (.50, .285), (.60, .33), (.56, .405), (-.01, .405)], .012)); CURT = front(lambda V: poly(s1(V), z_(V), [(.80, .31), (.87, .33), (.89, .49), (.85, .50), (.79, .40)], .012))
LB.paint(GR_UP, '_grille'); LB.paint(GR_LO, '_grille'); LB.paint(CURT, '_grille')
REFL = lambda V: np.where(x_(V) < 0, poly(s2(V), z_(V), [(.62, .43), (.82, .44), (.82, .455), (.62, .45)], .006), 1); LB.paint(REFL, 'Light_Tail')
# black lower skirt, cowl panel in front of the windscreen
LB.paint(lambda V: z_(V) - np.interp(np.abs(x_(V)), [0, .9, 1.7, 2.1], [.235, .235, .27, .255]) - .07 * smooth(-x_(V), 1.7, 2.0) , 'Trim_Black', ('Body_Paint',))
LB.paint(lambda V: np.where((x_(V) > .5) & (lev(V) > 9), np.maximum(11.62 - lev(V), .70 - x_(V)) * .2, 1), 'Trim_Black', ('Body_Paint',))
# handle cups
HX = ((-.20, .862), (-1.00, .876))
for hx, hz in HX: LB.paint(lambda V: np.where(y_(V) > .6, rnd(.028, np.abs(x_(V) - hx + .02) - .055, np.abs(z_(V) - hz) - .029), 1), '_cup')
LB.sink('_cup', .016, 'Body_Paint', 'Body_Paint')
# shut lines
DOORS = lambda V: poly(x_(V), z_(V), [(.755, .30), (.775, .62), (.765, 1.3), (-1.215, 1.3), (-1.20, .87), (-1.11, .755), (-.955, .63), (-.905, .46), (-.87, .30)], .035)
LB.groove(DOORS, lambda V: y_(V) > .55); LB.groove(lambda V: x_(V) + .36 + .02 * (z_(V) - .6), lambda V: (y_(V) > .55) & (DOORS(V) < 0))
HOOD = lambda V: poly(x_(V), y_(V), [(.6, -.2), (.6, .72), (1.25, .735), (1.70, .69), (1.88, .56), (1.975, .30), (1.995, 0), (1.995, -.2)], .02)
LB.groove(HOOD, lambda V: (lev(V) > 6.5) & (lev(V) < 11.7) & (x_(V) > .8))
HATCH = lambda V: rnd(.07, s2(V) - .635 + .10 * (z_(V) - .7), .672 - z_(V)); LB.groove(HATCH, lambda V: x_(V) < -1.3)
LB.groove(lambda V: z_(V) - (.672 - .52 * np.clip(x_(V) + 1.86, 0, 1)), lambda V: (x_(V) < -1.5) & (s2(V) > .62))
LB.groove(lambda V: z_(V) - (.665 - .62 * np.clip(1.86 - x_(V), 0, 1)), lambda V: (x_(V) > 1.5) & (s1(V) > .85))
LB.groove(lambda V: np.where(V[:, 1] < -.6, rnd(.03, np.abs(x_(V) + 1.40) - .075, np.abs(z_(V) - .875) - .055), 1)) # fuel flap, right side
# grille recesses, lamp units
BODY, TRIM = Obj('Body'), Obj('Body_Trim'); LH, LT = Obj('Lamps_Front'), Obj('Lamps_Rear')
g = LB.pick(['_grille']); bars = Surf(g.V.copy(), g.F, g.T).push(-.012)
for k in range(5): bars.paint(lambda V: np.abs(z_(V) - .292 - k * .027) - .0055, '_bar')
bars.paint(lambda V: np.abs(z_(V) - .655) - .003, '_chr'); b2 = bars.pick(['_bar', '_chr']); b2.T = ['Trim_Gloss_Black' if t == '_bar' else 'Satin_Metal' for t in b2.T]; b2.skin(.012, lambda c: 'Trim_Black', 'Trim_Black'); b2.to(TRIM)
LB.sink('_grille', .035, 'Trim_Gloss_Black', 'Gap_Black')
h = LB.pick(['_head']); lens = Surf(h.V.copy(), h.F, ['Glass_Lens'] * len(h.F)).push(-.0015); lens.to(LH); h.push(-.022); h.T = ['_x'] * len(h.F)
h.paint(front(lambda V: np.abs(HEAD(V) + .017) - .0055), 'Light_Daytime'); h.paint(front(lambda V: np.maximum(np.abs(HEAD(V) + .017) - .0055, .93 - s1(V))), 'Light_Indicator'); h2 = h.pick(['Light_Daytime', 'Light_Indicator']); h2.skin(.015, lambda c: 'Lamp_Housing', 'Lamp_Housing'); h2.to(LH)
LB.sink('_head', .055, 'Lamp_Housing', 'Lamp_Housing')
for yy_, zz_ in ((.66, .700), (.745, .717)):
    p, nn = surf_at(SKIN, yy_, zz_, 0, 1)
    for s_ in (1, -1): solid(LH, lathe([(-.03, .021), (.004, .021), (.007, .019), (.0065, .0165)], 28), 'Lamp_Reflector', at(p[0] - .032, s_ * p[1], p[2])); solid(LH, lathe([(-.004, .0165), (.004, .0160), (.0085, .0125), (.0112, .007), (.012, .0015)], 28), 'Light_Headlight', at(p[0] - .032, s_ * p[1], p[2]))
t = LB.pick(['_tail']); lens = Surf(t.V.copy(), t.F, ['Glass_Lens'] * len(t.F)).push(-.0012); lens.to(LT); t.push(-.009); t.T = ['Light_Tail'] * len(t.F)
t.paint(lambda V: rnd(.008, TAIL(V) + .016, z_(V) - .866), 'Light_Brake'); t.paint(lambda V: rnd(.006, np.abs(z_(V) - .884) - .010, .64 - s2(V), TAIL(V) + .010), 'Light_Indicator'); t.paint(lambda V: rnd(.006, np.abs(z_(V) - .884) - .010, s2(V) - .60, TAIL(V) + .010), 'Light_Reverse'); t.to(LT)
LB.sink('_tail', .010, 'Lamp_Housing', 'Lamp_Housing')
# rolled arch edges
for (a, b) in list(LB.border()):
    p, q = LB.V[a], LB.V[b]
    if any(abs(math.hypot(r[0] - wx, r[2] - WHEEL_Z) - ARCH) < 2e-3 and abs(math.hypot(q[0] - wx, q[2] - WHEEL_Z) - ARCH) < 2e-3 for r in (p,) for wx in (WB_F, WB_R)):
        W = np.stack([p, q]); W[:, 1] -= np.sign(W[:, 1]) * .035; k = len(LB.V); LB.V = np.r_[LB.V, W]; LB.F.append([b, a, k, k + 1]); LB.T.append('Trim_Black'); LB.flat.append(True)
LB.to(BODY)

# ---------- glasshouse ----------
top3 = np.c_[TOP, roofz(TOP[:, 0], TOP[:, 1])]; tan = np.gradient(BASE, axis=0); nor = np.c_[tan[:, 1], -tan[:, 0]]; nor /= -np.hypot(*nor.T)[:, None]; nor *= np.sign((nor * (BASE - [-.4, 0])).sum(1))[:, None]; cg = []
for f in (0, .30, .62, .90): q = b0 * (1 - f) + top3 * f; q[:, :2] += nor * (.030 * 4 * f * (1 - f)); cg.append(q)
cg.append(top3); sx = np.clip(TOP[:, 0], -1.15, -.15)
for f in (.09, .32, .66, 1): x, y = TOP[:, 0] * (1 - f) + sx * f, TOP[:, 1] * (1 - f); cg.append(np.c_[x, y, roofz(x, y)])
CG = np.stack([ring(q) for q in cg]); tg = np.r_[np.linspace(0, 4.2, 40), np.linspace(4.2, 8, 26)[1:]]; P = skin_grid(CG, tg); a_, c_ = arcs(P); uA, uC = 4.15, 11.75
iA, iC = [np.array([np.interp(u, half, a_[i, :nh + 1]) for i in range(len(P))])[:, None] for u in (uA, uC)]; T_ = np.r_[np.zeros((1, P.shape[1])), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), 0)]; Te = np.stack([np.interp(4, tg, T_[:, j]) for j in range(P.shape[1])])[None].repeat(len(P), 0)
GH = Surf.grid(P, np.stack([a_ - iA, a_ - iC, T_, Te], -1), 'Body_Paint', True, lambda C: C - [-.4, 0, 1.0]); print('roof', P.reshape(-1, 3).max(0).round(3)); GSK = Surf(GH.V.copy(), [], [])
qA, qC, T, TE = (lambda V: V[:, 6]), (lambda V: V[:, 7]), (lambda V: V[:, 8]), (lambda V: V[:, 9])
WS = lambda V: rnd(.05, qA(V) + .018, .022 - T(V), T(V) - TE(V) + .012); DLO = lambda V: rnd(.03, .025 - qA(V), .012 - T(V), T(V) - TE(V) + .055, line(x_(V), z_(V), (-1.40, 1.0), (-1.06, 1.36))); RW = lambda V: rnd(.05, .055 - qC(V), .06 - T(V), T(V) - TE(V) + .075); BP = lambda V: np.abs(x_(V) + .365) - .036
GH.paint(lambda V: DLO(V) - .011, 'Trim_Gloss_Black'); GH.paint(DLO, '_side'); GH.paint(BP, 'Trim_Gloss_Black', ('_side',)); GH.paint(lambda V: WS(V) - .004, 'Seal_Rubber', ('Body_Paint',)); GH.paint(WS, '_ws'); GH.paint(RW, '_rw')
INN = GH.pick(['_ws', '_side', '_rw'], True) # inside trim is made from the skin before the shut lines are cut into it
GH.groove(lambda V: DLO(V) - .024, lambda V: T(V) > .0); GH.groove(lambda V: rnd(.05, .018 - qC(V), T(V) - TE(V) + .02), lambda V: qC(V) > -.1)
for tag, nm, m, fn, fr in (('_ws', 'Glass_Windscreen', 'Glass_Windscreen', WS, .015), ('_side', 'Glass_Side', 'Glass_Tint', lambda V: np.maximum(DLO(V), -BP(V)), .008), ('_rw', 'Glass_Rear', 'Glass_Tint', RW, .03)):
    g = GH.pick([tag]).push(-.004); g.T = [m] * len(g.T); fq = (lambda V: np.minimum(-fn(V) - fr, rnd(.03, y_(V) - .060, TE(V) - T(V) - .186))) if tag == '_ws' else (lambda V: -fn(V) - fr); g.paint(fq, 'Glass_Frit')
    g.pick(['Glass_Frit']).to(BODY); q = g.pick([m]) # print is opaque: with the body it can be drawn by Nanite
    if tag == '_ws': # dots that get smaller away from the print, and the film of dust just inside the sheet
        for d_, rad in ((.0030, .00150), (.0070, .00115), (.0106, .00080)):
            for c in Surf(q.V.copy(), [list(f) for f in q.F], list(q.T)).contour(lambda V: fq(V) - d_):
                Q = resample(c, .0042)[:-1]; n_ = Q[:, 3:6] / np.linalg.norm(Q[:, 3:6], axis=1)[:, None]; u_ = np.cross(n_, [0, 1, 0]); u_ /= np.linalg.norm(u_, axis=1)[:, None]; w_ = np.cross(n_, u_); an = np.arange(6) * math.tau / 6; V = (Q[:, None, :3] - n_[:, None] * .0009 + rad * (u_[:, None] * np.cos(an)[None, :, None] + w_[:, None] * np.sin(an)[None, :, None])).reshape(-1, 3); BODY.add(V, [[k * 6 + j for j in range(6)][::-1] for k in range(len(Q))], [[-n_[k]] * 6 for k in range(len(Q))], 'Glass_Frit')
    g = q
    if tag == '_side':
        for s_, e in ((1, '_L'), (-1, '_R')): c = g.mean()[:, 1] * s_ > 0; q = Surf(g.V, [f for f, k in zip(g.F, c) if k], [f for f, k in zip(g.T, c) if k]); q.to(Obj(nm + e))
    elif tag == '_ws': g.to(Obj(nm), uv=lambda V: np.c_[.5 - V[:, 1] / 1.5, V[:, 8] / .86]) # u: metres to the right / 1.5, v: metres up the glass / 0.86
    else: g.to(Obj(nm))
GH.drop(['_ws', '_side', '_rw'])
INN.cut(lambda V: DLO(V) - .021); INN.cut(lambda V: DLO(V) - .027); nf = len(INN.F)
PIL = Obj('Pillars'); INN.skin(.03, lambda c: 'Seal_Rubber' if abs(DLO(c[None])[0] - .024) < .003 else 'Headliner' if c[2] > 1.375 and abs(c[1]) < .56 and c[0] > -1.6 else 'Pillar_Trim', 'Seal_Rubber', lambda V: .018 + .022 * smooth(T(V) - TE(V), 0, .10)); INN.F, INN.T, INN.flat = INN.F[nf:], INN.T[nf:], INN.flat[nf:]; INN.T = ['Dash_Hard' if c[0] > .45 and c[2] < 1.03 else t for c, t in zip(INN.mean(), INN.T)]; INN.to(PIL); GH.to(BODY)
# cladding of the windscreen pillars, on top of the plain inside skin
QA = a_[:, :nh + 1] - iA; rows = [i for i in range(len(P)) if tg[i] < 4.12]
def pil(i, q): return np.stack([np.interp(q, QA[i], P[i, :nh + 1, k]) for k in range(3)], -1)
def clad(q, d): # d: how far inwards, one value per q; two more rows run down behind the dashboard
    A = np.stack([pil(i, q) for i in rows]); n_ = np.cross(np.gradient(A, axis=0), np.gradient(A, axis=1)); n_ /= np.linalg.norm(n_, axis=2)[..., None]; n_ *= np.sign((n_ * (A - [-.4, 0, 1.0])).sum(2))[..., None]; A = A - n_ * np.asarray(d)[None, :, None]; dn = A[0] - A[1]; dn /= np.linalg.norm(dn, axis=1)[:, None]; A = np.concatenate([A[:1] + dn * .06, A[:1] + dn * .03, A]); N = np.concatenate([n_[:1]] * 2 + [n_]); low = np.r_[-.06, -.03, np.cumsum(np.r_[0, np.linalg.norm(np.diff(A[2:, 0], axis=0), axis=1)])]; k = np.clip(1 - (low + .02) / .17, 0, 1.2) ** 2; return A - N * (k * .026)[:, None, None] * np.sin(np.linspace(0, math.pi, len(q)))[None, :, None] + (np.gradient(A, axis=1) / np.linalg.norm(np.gradient(A, axis=1), axis=2)[..., None]) * (k[:, None] * np.linspace(-.016, .042, len(q)))[..., None], N # the foot spreads towards the dashboard
u = np.r_[0, .02, .06, .12, .2, .3, .4, .5, .6, .7, .8, .88, .94, .98, 1]; q = -.026 + .056 * u; dd = .006 + .023 * (1 - np.abs(2 * u - 1) ** 3.6) ** .60; A, An = clad(q, dd); CLAD = Surf.grid(A, np.stack([np.repeat(q[None], len(A), 0), np.repeat(np.arange(len(A))[:, None], len(q), 1)], -1), 'Pillar_Trim', False, lambda C: C * 0 + [-1, -.8, 0]); CLAD.to(PIL); CLAD.to(PIL, np.diag([1, -1, 1, 1]))
A2, _ = clad(np.array([.030, .034]), [.018, .018]); solid(PIL, tube(resample(A2[:, 1], .03), .0062, 10), 'Seal_Rubber', both=True) # door seal
t_ = 2 + int(.60 * (len(A) - 3)); p0, up_, n0 = A[t_, 7], unit(A[t_ + 1, 7] - A[t_ - 1, 7]), unit(np.cross(A[t_, 9] - A[t_, 5], A[t_ + 1, 7] - A[t_ - 1, 7])); n0 *= np.sign(n0 @ (EYE - p0)) # airbag tab, reads up the pillar on the left and down on the right
for s_ in (1, -1): S_ = np.array([1, s_, 1]); M = frame(p0 * S_, n0 * S_, up_ * S_ * s_); solid(PIL, plate(.040, .0125, .0016, .006), 'Switch', M); text(PIL, 'AIRBAG', .0072, 'Thread', lambda V: np.c_[V, np.full(len(V), .0018)] @ M[:3, :3].T + M[:3, 3])

# ---------- exterior details ----------
for hx, hz in HX:
    p, nn = surf_at(SKIN, hx, hz, 1, 1); solid(TRIM, rbox(.030, .205, .024, .008, 4), 'Body_Paint', at(hx + .012, p[1] + .016, hz, rz=-90 + math.degrees(math.atan2(-nn[0], nn[1])), rx=0), both=True)
    for e in (-.085, .085): solid(TRIM, rbox(.030, .03, .018, .006), 'Body_Paint', at(hx + .012 + e, p[1] + .001, hz, rz=-90), both=True)
for sgn, z, nm in ((1, .515, 'front'), (-1, .755, 'rear')): # blank plates
    p, nn = surf_at(SKIN, 0, z, 0, sgn); tilt = math.degrees(math.asin(nn[2])) * -sgn; solid(TRIM, rbox(.018, .535, .125, .005, 3), 'Trim_Black', at(p[0] + sgn * .001, 0, z, ry=tilt)); solid(TRIM, rbox(.004, .520, .110, .0015, 2, .006), 'Plate_White', at(p[0] + sgn * .011, 0, z + math.sin(math.radians(-tilt)) * .01 * sgn, ry=tilt))
p, nn = surf_at(SKIN, 0, .845, 0, -1); solid(TRIM, rbox(.022, .46, .022, .008), 'Trim_Gloss_Black', at(p[0] - .004, 0, .838)) # strip with plate lamps over the rear plate
# roof spoiler with the high brake light
ys = np.linspace(-.50, .50, 31); R = []
for y in ys:
    k = 1 - .16 * (abs(y) / .5) ** 3; p = lambda x: surf_at(GSK, x, abs(y), 2, 1)[0][2]; xt = -1.80 + .10 * (abs(y) / .5) ** 2.5; zt = roofz(np.array(-1.52), np.array(y)) - .034; R.append([(-1.40, y, p(-1.40) - .004), (-1.50, y, p(-1.50) + .006), (-1.62, y, zt + .020), (xt + .01, y, zt + .004), (xt, y, zt - .003), (xt + .012, y, zt - .013), (-1.60, y, p(-1.60) - .015)])
R = np.array(R); solid(TRIM, loft(list(bs(R.swapaxes(0, 1)[[0, 1, 2, 3, 3, 4, 5, 5, 6]], np.linspace(0, 8, 33)).swapaxes(0, 1))), 'Body_Paint', thr=60); zt = float(roofz(np.array(-1.52), np.array(0.))) - .034; solid(LT, rbox(.008, .26, .009, .003), 'Light_Brake', at(-1.795, 0, zt - .002))
# wipers
fc_ = [j for j in range(P.shape[1]) if P[0, j, 0] > .5]; WG = lambda h: (lambda A: A[np.argsort(A[:, 1])])(np.array([[np.interp(h, T_[:, j], P[:, j, k]) for k in range(3)] for j in fc_]))
def ws(y, h, d=0): # point on the outside of the windscreen, h along the glass from its base, d in front of it
    a, b = WG(max(h, 0)), WG(max(h, 0) + .02); f = lambda A, y: np.array([np.interp(y, A[:, 1], A[:, k]) for k in range(3)]); p_, up_ = f(a, y), unit(f(b, y) - f(a, y)); n_ = unit(np.cross(f(a, y - .01) - f(a, y + .01), up_)); n_ *= np.sign(n_[0]); return p_ + up_ * min(h, 0) + n_ * d, n_, up_
def sweep(Y, H, D, sec, scale): # one section (up the glass, away from the glass) along a line on the windscreen
    R = []
    for y, h, d, k in zip(Y, H, D, scale): p_, n_, up_ = ws(y, h, d); R.append([p_ + up_ * a * k[0] + n_ * b * k[1] for a, b in sec])
    return loft(R)
WIPER_END = {'Wiper_L': 84., 'Wiper_R': 88.}
GL_ = [ws(y, h) for y in np.linspace(-.70, .70, 141) for h in np.linspace(0, .82, 83)]; GLP, GLN = np.array([g[0] for g in GL_]), np.array([g[1] for g in GL_])
for nm, y0, y1, h0, h1, yp, yc in (('Wiper_L', .575, -.035, .020, .030, .625, .245), ('Wiper_R', -.095, -.560, .020, .030, -.045, -.325)):
    R0, a0 = math.hypot(yp - y1, h1 + .030), math.atan2(h1 + .030, yp - y1); tip = np.array([ws(yp - R0 * math.cos(a), -.030 + R0 * math.sin(a))[0] for a in np.linspace(a0, a0 + math.radians(WIPER_END[nm]), 24)])
    fan = np.array([ws(yp - k * math.cos(a), -.030 + k * math.sin(a))[0] for k in np.linspace(0, R0, 7) for a in np.linspace(a0, a0 + math.radians(WIPER_END[nm]), 12)])
    ax = np.linalg.svd(fan - fan.mean(0))[2][2]; ax *= np.sign(ax[0]); p0 = ws(yp, -.030)[0]; W_M = frame(p0, ax, tip[0] - p0); W_I = np.linalg.inv(W_M); W_ = Obj(nm, tuple(p0), Matrix(W_M[:3, :3].tolist())) # x along the blade, z along the spindle
    blade = [(W_I @ np.r_[ws(y_, float(np.interp(y_, [y1, y0], [h1, h0])))[0], 1])[:3] for y_ in np.linspace(y0, y1, 7)]; rows_ = []
    for a in np.radians(np.linspace(0, WIPER_END[nm], 8)): # the sprung arm follows the glass: how far it dips at each place of the sweep
        def off(dip):
            R_1 = np.array(Matrix.Rotation(-a, 3, 'Z') @ Matrix.Rotation(dip, 3, 'Y')); d = []
            for q in blade: w = W_M[:3, :3] @ (R_1 @ q) + p0; k = np.argmin(((GLP - w) ** 2).sum(1)); d.append((w - GLP[k]) @ GLN[k])
            return np.array(d)
        best = min(np.radians(np.linspace(-14, 14, 113)), key=lambda q: abs(np.mean(off(q)) - .001)); rows_.append((round(math.degrees(best), 2), (off(best).min() * 1000).round(), (off(best).max() * 1000).round()))
    print(nm, 'axis', ax.round(3), 'radius', round(R0, 3), 'start', round(math.degrees(a0), 1), 'dip, mm off the glass least and most', rows_)
    wp = lambda VF, tag, M=None, **k: solid(W_, VF, tag, W_I if M is None else W_I @ M, **k)
    Y = np.linspace(y0, y1, 41); H = np.linspace(h0, h1, 41); e_ = np.clip(np.minimum(np.arange(41), np.arange(41)[::-1]) / 3, 0, 1); wing = .35 + .65 * np.sqrt(e_)
    wp(sweep(Y, H, 0 * Y, [(-.0005, 0), (.0005, 0), (.0014, .0050), (-.0014, .0050)], [(1, 1)] * 41), 'Seal_Rubber', thr=30) # wiping lip
    wp(sweep(Y, H, 0 * Y + .0045, [(-.0062, 0), (.0062, 0), (.0068, .0018), (.0052, .0032), (.0022, .0052), (.0008, .0098), (-.0006, .0100), (-.0022, .0058), (-.0058, .0030), (-.0068, .0016)], [(k, .5 + .5 * k) for k in wing]), 'Seal_Rubber', thr=40) # flexible back with its spoiler
    for ye, he in ((y0, h0), (y1, h1)): q_, n_, up_ = ws(ye, he, .0075); wp(rbox(.016, .0125, .0075, .0022, 2), 'Trim_Black', frame(q_, n_, np.array([0, 1., 0])))
    q_, n_, up_ = ws(yc, np.interp(yc, [y1, y0], [h1, h0]), .0145); wp(rbox(.052, .0150, .0115, .003, 3), 'Trim_Black', frame(q_, n_, np.array([0, 1., 0]))); wp(cyl(.0028, .0175, .0006, 12, 'y'), 'Trim_Black', frame(q_, n_, np.array([0, 1., 0])) @ at(.004, 0, .001))
    t = np.linspace(0, 1, 22); hc = np.interp(yc, [y1, y0], [h1, h0]); Y = yp + (yc - .018 - yp) * t; H = -.030 + (hc + .030) * smooth(t, .0, .85) ; D = np.interp(t, [0, .12, .22, .55, .9, 1], [.010, .012, .017, .023, .021, .018]); wd = np.interp(t, [0, .2, .24, 1], [1.5, 1.35, 1, .72]); wp(sweep(Y, H, D, [(-.0055, 0), (.0055, 0), (.0066, .0012), (.0066, .0036), (.0044, .0056), (-.0044, .0056), (-.0066, .0036), (-.0066, .0012)], [(k, 1.15 if x < .22 else 1 - .25 * x) for k, x in zip(wd, t)]), 'Trim_Black', thr=35) # arm, thick at the root
    q_, n_, up_ = ws(yp - .16 * (yp - yc), -.024, .0165); wp(cyl(.0024, .021, .0005, 10, 'y'), 'Satin_Metal', frame(q_, n_, np.array([0, 1., 0]))) # hinge pin
    q_, n_, up_ = ws(yp, -.030, .004); wp(lathe([(-.03, .012), (.0, .0125), (.006, .0135), (.014, .0130), (.019, .0095), (.0205, .001)], 24, 'z'), 'Trim_Black', frame(q_, unit(n_ + [0, 0, .6]), np.array([0, 1., 0])))
for k in (.05, .2, .4, .6, .75): A_ = WG(k); print('glass edge at height', k, 'y', A_[:, 1].max().round(3), 'print from', round(float(A_[:, 1].max()), 3))
p = surf_at(GSK, -1.90, 1.08, 1, 1)[0]; V = GSK.V[GSK.V[:, 0] < -1.6]; B = [(lambda r: r[:3] + r[3:6] * .010)(V[np.argmin((V[:, 1] - y) ** 2 + (V[:, 8] - .085) ** 2)]) for y in np.linspace(.02, -.34, 9)]; solid(TRIM, tube(B, .006, 8), 'Trim_Black'); solid(TRIM, cyl(.022, .03, .006, 20), 'Trim_Black', at(B[0][0] - .003, .02, B[0][2] - .025))
# aerial fin
z = surf_at(GSK, -1.30, 0, 2, 1)[0][2]; R = [[(-1.30 + a * f + .5 * (1 - f) * -.06, b * f ** .8, z - .006 + h) for a, b in rrect(.075, .022, .021)] for f, h in ((1, 0), (.86, .012), (.6, .028), (.34, .042), (.12, .05))]; solid(TRIM, loft(R), 'Trim_Gloss_Black', thr=70)
# underbody and wheel tubs
[solid(TRIM, rbox(b - a, w, .04, .01), 'Underbody', at((a + b) / 2, 0, .205)) for a, b, w in ((-1.83, .94, 1.15), (.93, 1.655, .94), (1.645, 1.79, 1.15))]; solid(TRIM, rbox(1.86, 1.62, .04, .01), 'Underbody', at(0, 0, .205))
for wx, yi in ((WB_F, .475), (WB_R, .58)): # inner wall; the front one leaves room for 35 degrees of steering
    A = np.radians(np.linspace(-9, 189, 40)); rr = ARCH + .008; V = [(wx + rr * math.cos(a), .80 + .075 * smooth(math.sin(a), -.16, .06) if y > .8 else y, WHEEL_Z + rr * math.sin(a)) for y in (.875, yi) for a in A] + [(wx, yi, WHEEL_Z)]; m = len(A); F = [[i, i + 1, m + i + 1, m + i] for i in range(m - 1)] + [[m + i, m + i + 1, 2 * m] for i in range(m - 1)]
    V = np.array(V); F = [f if newell(V[f]) @ (np.array([wx, .95, WHEEL_Z]) - V[f].mean(0)) > 0 else f[::-1] for f in F]; solid(TRIM, (V, F), 'Underbody', both=True); solid(TRIM, rbox(.70, .008, .125, .002), 'Underbody', at(wx, yi - .004, .262), both=True); [solid(TRIM, rbox(.008, .815 - yi, .115, .002), 'Underbody', at(wx + e * (rr - .002), (yi + .815) / 2, .2475), both=True) for e in (1, -1)] # walls and end flaps down to the floor pan

# ---------- wheels ----------
def wheel_parts():
    prof = [(-.078, .220), (-.091, .227), (-.099, .245), (-.1025, .266), (-.100, .289), (-.092, .305), (-.080, .3135)]; tread = []
    for y0 in (-.052, -.018, .018, .052): tread += [(y0 - .0048, .3172 - abs(y0) * .02), (y0 - .0042, .3095), (y0 + .0042, .3095), (y0 + .0048, .3172 - abs(y0) * .02)]
    tyre = lathe(prof + tread + [(-a, r) for a, r in prof[::-1]] + [(.07, .215), (-.07, .215)], 96, 'y', True)
    nr, na = 34, 300; r = np.r_[np.linspace(.0305, .196, nr), .2005, .2045]; th = np.arange(na) * math.tau / na; face = np.interp(r, [.03, .055, .075, .12, .17, .19, .196, .2005, .2045], [.050, .051, .056, .068, .076, .078, .080, .0835, .081])
    P = np.stack([r[:, None] * np.sin(th), np.repeat(face[:, None], na, 1), r[:, None] * np.cos(th)], -1); S = Surf.grid(P, np.stack([np.repeat(r[:, None], na, 1), np.repeat(th[None], len(r), 0)], -1), 'Alloy', True, lambda C: C * 0 + [0, 1, 0])
    def sector(V, off): a = np.arctan2(V[:, 0], V[:, 2]) + off; w = math.tau / 5; a = (a + w / 2) % w - w / 2; r_ = np.hypot(V[:, 0], V[:, 2]); return r_ * np.cos(a), r_ * np.sin(a)
    S.paint(lambda V: poly(*sector(V, 0), [(.080, -.008), (.080, .008), (.166, .069), (.180, .040), (.186, 0), (.180, -.040), (.166, -.069)], .007), '_h'); S.paint(lambda V: poly(*sector(V, math.pi / 5), [(.100, -.002), (.100, .002), (.180, .017), (.183, 0), (.180, -.017)], .0045), '_h'); S.drop(['_h'])
    S.V[:, [0, 2]] *= 1.078; S.skin(.026, lambda c: 'Alloy_Dark', 'Alloy_Dark'); return tyre, S
TYRE, RIM = wheel_parts()
for nm, wx, s_ in (('FL', WB_F, 1), ('FR', WB_F, -1), ('RL', WB_R, 1), ('RR', WB_R, -1)):
    o = Obj('Wheel_' + nm, (wx, s_ * WHEEL_Y, WHEEL_Z)); M = np.eye(4) if s_ > 0 else at(0, 0, 0, rz=180); solid(o, TYRE, 'Tyre', M, thr=40); RIM.to(o, M)
    V, F = lathe([(-.084, .220), (-.084, .212), (-.06, .201), (.055, .201), (.078, .212)], 72, 'y', False); F = [f[::-1] for f in F[:-2]]; solid(o, (V, F), 'Alloy_Dark', M)
    solid(o, lathe([(.0, .135), (.002, .138), (.020, .138), (.022, .135)], 64, 'y'), 'Brake_Disc', M); solid(o, lathe([(0, .075), (.045, .072), (.048, .066)], 40, 'y'), 'Alloy_Dark', M); solid(o, lathe([(.03, .030), (.053, .030), (.056, .027), (.057, .001)], 32, 'y'), 'Alloy_Dark', M)
    for k in range(5): a = (k + .5) * math.tau / 5; solid(o, lathe([(.035, .0085), (.058, .0085), (.061, .006)], 6, 'y'), 'Chrome', M @ at(.052 * math.sin(a), 0, .052 * math.cos(a)))
    o = Obj('Caliper_' + nm, (wx, s_ * WHEEL_Y, WHEEL_Z)); b = -1 if wx > 0 else 1; solid(o, rbox(.055, .075, .13, .012), 'Alloy_Dark', at(b * .118, s_ * .010, .025, ry=-b * 12)); solid(o, cyl(.03, .20, .003, 20, 'y'), 'Underbody', at(0, -s_ * .11, 0))

# ---------- mirrors ----------
def flat(o, c, right, up, w, h, tag, r=0.0): # one flat rectangle or rounded face with 0-1 UVs as the viewer sees it
    q = rrect(w / 2, h / 2, r, 8) if r else np.array([(w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2), (w / 2, -h / 2)]); V = np.array([c + right * a + up * b for a, b in q]); nn = np.cross(right, up); F = [list(range(len(q)))]
    o.add(V, F, [[nn] * len(q)], tag, uv=[[(a / w + .5, b / h + .5) for a, b in q]])
def convex(o, right, up, w, h, tag, r, rad): # door mirror glass: a cap of a sphere like a real one, flat 0-1 UVs
    q = rrect(w / 2, h / 2, r, 8); nn = np.cross(right, up); m = len(q); K = np.linspace(0, 1, 8)[1:]; Q = np.r_[[[0, 0]], np.concatenate([q * k for k in K])]; sag = rad - np.sqrt(rad ** 2 - (Q ** 2).sum(1)); V = Q[:, :1] * right + Q[:, 1:] * up - sag[:, None] * nn; N = V + rad * nn; N /= np.linalg.norm(N, axis=1)[:, None]
    F = [[0, 1 + j, 1 + (j + 1) % m] for j in range(m)] + [[1 + i * m + j, 1 + (i + 1) * m + j, 1 + (i + 1) * m + (j + 1) % m, 1 + i * m + (j + 1) % m] for i in range(len(K) - 1) for j in range(m)]
    o.add(V, F, [[N[k] for k in f] for f in F], tag, uv=[[(Q[k, 0] / w + .5, Q[k, 1] / h + .5) for k in f] for f in F])
def aim(pos, look): e = unit(EYE - pos); n_ = unit(e + unit(np.array(look, float))); r = unit(np.cross([0, 0, 1], n_)); return n_, r, np.cross(n_, r) # mirror normal so that the eye sees `look`; right = the viewer's right
for s_, nm in ((1, 'L'), (-1, 'R')):
    c = np.array([.605, s_ * .985, 1.005]); look = (-1, s_ * .15, -.035); n_, r_, u_ = aim(c, look); hn = unit(np.array([-1, -s_ * .30, .06])); hr = unit(np.cross([0, 0, 1], hn)); hu = np.cross(hn, hr); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = -hn, -hr, hu, c
    H_ = Obj('MirrorHousing_' + nm); o = Obj('Mirror_' + nm, tuple(c)); convex(o, r_, u_, .168, .112, 'Mirror_Glass', .028, 1.4)
    R = [np.c_[np.full(48, x), rrect(a, b, min(a, b) * q, 11)] for x, a, b, q in ((-.022, .098, .070, .55), (-.026, .101, .073, .55), (-.020, .1045, .0765, .56), (.0, .106, .078, .58), (.03, .102, .074, .62), (.055, .088, .062, .7), (.070, .066, .045, .8), (.077, .036, .024, .9))]
    V, F = loft([np.c_[np.full(48, .012), rrect(.094, .066, .036, 11)]] + R); F = [f for f in F if len(f) < 9 or V[f][:, 0].mean() > .05]; k = len(V); solid(H_, (V, F), ['Trim_Black' if V[f][:, 0].mean() < -.012 or (V[f][:, 2].mean() < -.046) else 'Body_Paint' for f in F], M, 60)
    solid(H_, rbox(.004, .186, .130, .001, 2, .035), 'Trim_Black', M @ at(.016, 0, 0))
    p = surf_at(SKIN, .66, .955, 1, 1)[0]; B = bs(np.array([(.690, s_ * (p[1] - .030), .944), (.684, s_ * (p[1] + .004), .943), (.668, s_ * (p[1] + .040), .942), (.648, s_ * .925, .943), (.628, s_ * .965, .946)]), np.linspace(0, 4, 16)); V, F = loft([[b_ + [a, 0, c_ + (.006 * (1 - k) ** 2 if c_ > 0 else 0)] for a, c_ in rrect(.050 - .016 * k ** .7, .0145 - .0025 * k + .006 * (1 - k) ** 3, .0135 - .0025 * k, 6)] for b_, k in zip(B, np.linspace(0, 1, 16))]); solid(H_, (V, F), 'Trim_Black', thr=60)
    solid(H_, loft([[(.690 + a * k, s_ * (p[1] - .026 + e), .944 + b_ * k) for a, b_ in rrect(.062, .021, .018, 6)] for e, k in ((0, 1.08), (.010, 1.08), (.0125, 1.04), (.0125, .9))]), 'Seal_Rubber', thr=40) # gasket on the door
    solid(H_, rbox(.010, .085, .009, .003), 'Light_Indicator', M @ at(.0705, s_ * .064, -.004, rz=s_ * 27)) # repeater on the housing nose
c = np.array([.405, 0, 1.305]); n_, r_, u_ = aim(c, (-2.25, 0, -.04)); o = Obj('Mirror_C', tuple(c)); flat(o, np.zeros(3), r_, u_, .232, .060, 'Mirror_Glass', .022); H_ = Obj('MirrorHousing_C'); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = -n_, -r_, u_, c
solid(H_, loft([np.c_[np.full(36, x), rrect(a, b, min(a, b) * .9, 8)] for x, a, b in ((.001, .1165, .0305), (-.003, .119, .033), (-.002, .1225, .0365), (.004, .124, .038), (.016, .120, .034), (.026, .100, .022), (.029, .06, .010))]), 'Trim_Black', M, 60)
solid(H_, tube([c + [.02, 0, .0], c + [.040, 0, .012], c + [.058, 0, .030]], [.0085, .0080, .0085], 14), 'Trim_Black'); solid(H_, lathe([(-.014, .004), (-.011, .0095), (-.005, .0135), (.002, .0145), (.009, .0125), (.014, .006)], 24, 'z'), 'Trim_Black', at(*(c + [.060, 0, .034]), ry=-35)); solid(H_, bar(.004, .010, .004, .001), 'Trim_Gloss_Black', M @ at(-.0015, 0, -.0335))
te0 = float(Te[0, 0]); p_, n_, up_ = ws(0, te0 - .102); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = -up_, np.cross(up_, n_), -n_, p_ - n_ * .006 # x down the glass, z into the cabin
def cover(z, k, w): q = rrect(.0725 * k, w, .022, 9); return np.c_[q[:, 0], q[:, 1] * (1 - .20 * smooth(q[:, 0], -.03, .07)), z * (1 - .5 * smooth(q[:, 0], -.02, .072))]
solid(H_, loft([cover(*a) for a in ((0, 1, .046), (.012, .995, .0455), (.0135, .985, .0447), (.0150, .985, .0447), (.0165, .99, .0452), (.026, .965, .043), (.032, .91, .039), (.0350, .82, .033), (.0362, .6, .02))]), 'Trim_Black', M, 40)

# ================= interior =================
DASH, IN, SEATS, CONS = Obj('Dashboard'), Obj('Interior'), Obj('Seats'), Obj('Console')
bx = lambda y: np.interp(np.abs(y), BASE[:5, 1], BASE[:5, 0]); by = lambda x: np.interp(-x, -BASE[4:13, 0], BASE[4:13, 1])
ys = np.array([-.752, -.74, -.70, -.62, -.52, -.40, -.28, -.18, -.09, 0, .09, .18, .28, .40, .52, .62, .70, .74, .752]); cols = []
for y in ys: # from the windscreen over the crown to a tight nose, a shadow gap, the fabric band, then the lower pad
    x0 = bx(y) - .028; z0 = float(basez(bx(y), 0)) - .017; e = smooth(abs(y), .55, .75) * .05; m = np.exp(-(y / .17) ** 4) * .018
    pb = .075 if abs(y - .34) < .08 else 0; e += pb; xa, xb = x0 - .075, .660 + e # the dash steps back behind the instrument hood
    cols.append([(x0, y, z0), (x0 - .024, y, z0 - .013), (x0 - .050, y, z0 - .0215), (xa, y, .9595), (xa * .55 + xb * .45, y, .9590), (xb, y, .9510), (.640 + e, y, .9455), (.622 + e, y, .9375), (.6115 + e, y, .9250), (.6135 + e, y, .911), (.622 + e, y, .901), (.626 + e, y, .893), (.620 + e, y, .886), (.611 + e, y, .875), (.603 + e, y, .855), (.597 + e, y, .836), (.599 + e, y, .825), (.590 + e, y, .815), (.584 + e, y, .795), (.585 + e, y, .768), (.588 + e - m, y, .754), (.572 + e - pb - m, y, .738), (.572 + e - pb - m, y, .668), (.600 + e - pb - m, y, .600), (.70, y, .555), (.84, y, .55)])
C = np.array(cols).swapaxes(0, 1); tv, tu = np.r_[np.linspace(0, 5, 26), np.linspace(5, 20, 92)[1:], np.linspace(20, 25, 22)[1:]], np.linspace(0, 18, 150); DP = lambda tv: bs(bs(C, tv).swapaxes(0, 1), tu).swapaxes(0, 1); P = DP(tv)
DS = Surf.grid(P, np.stack([np.repeat(tv[:, None], 150, 1), np.r_[np.zeros((1, 150)), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), 0)]], -1), 'Dash_Soft', False, lambda Q: Q - [.95, 0, .72]); DSK = Surf(DS.V.copy(), [], []); dl, da = (lambda V: V[:, 6]), (lambda V: V[:, 7]) # row of the cage, metres from the windscreen
def dline(t): A = DP([t - .05, t, t + .05]); n_ = np.cross(A[2] - A[0], np.gradient(A[1], axis=0)); n_ /= np.linalg.norm(n_, axis=1)[:, None]; return A[1], n_ * np.sign(n_[75] @ [-.3, 0, 1]) # a line across the dash and its normals
def dat(y, z, lo=11): V = DSK.V[DSK.V[:, 6] > lo]; q = V[np.argmin((V[:, 1] - y) ** 2 + (V[:, 2] - z) ** 2)]; return q[:3].copy(), q[3:6].copy() # front face at (y, z)
def dtop(x, y): V = DSK.V[DSK.V[:, 6] < 7]; q = V[np.argmin((V[:, 0] - x) ** 2 + (V[:, 1] - y) ** 2)]; return q[:3].copy(), q[3:6].copy()
VENTS = ((.640, .850, .122, .050), (-.640, .850, .122, .050), (.076, .782, .128, .038), (-.076, .782, .128, .038)); SPK = ((.855, 0, .058, .115, .03), (.775, .655, .030, .038, .028), (.775, -.655, .030, .038, .028)) # y, z, width, height; x, y, half sizes, corner
for x, y, a, b, c in SPK: DS.fine(((0, np.linspace(x - a - .004, x + a + .004, 13)), (1, np.r_[np.linspace(y - b - .004, y - b + c, 6), np.linspace(y + b - c, y + b + .004, 6)])), lambda V: (dl(V) < 6.5) & (np.abs(V[:, 0] - x) < a + .04) & (np.abs(V[:, 1] - y) < b + .04))
for y, z, w, h in VENTS: DS.fine(((1, [y + e * (w / 2 - d_) for e in (-1, 1) for d_ in (.0015, .004, .008, .012)]), (2, [z + e * (h / 2 - d_) for e in (-1, 1) for d_ in (.0015, .004, .008, .012)])), lambda V: (dl(V) > 9) & (np.abs(V[:, 1] - y) < w / 2 + .03) & (np.abs(V[:, 2] - z) < h / 2 + .025))
DS.paint(lambda V: (np.abs(dl(V) - 13.9) - 2.15) * .02, 'Dash_Fabric'); DS.paint(lambda V: (20.4 - dl(V)) * .03, 'Dash_Hard', ('Dash_Soft',)); DS.paint(lambda V: (np.abs(dl(V) - 16.4) - .35) * .02, 'Dash_Decor', ('Dash_Fabric', 'Dash_Soft'))
for y, z, w, h in VENTS: DS.paint(lambda V: np.where((dl(V) > 9), rnd(.012, np.abs(V[:, 1] - y) - w / 2, np.abs(V[:, 2] - z) - h / 2), 1), '_vent')
DS.sink('_vent', .034, 'Gap_Black', 'Gap_Black')
DS.paint(lambda V: rnd(.006, np.abs(da(V) - .046) - .0105, np.abs(V[:, 1]) - .600), '_slot', ('Dash_Soft',)); DS.sink('_slot', .016, 'Dash_Hard', 'Gap_Black') # defroster along the windscreen
for x, y, a, b, c in SPK: DS.paint(lambda V: np.where(dl(V) < 6.5, rnd(c, np.abs(V[:, 0] - x) - a, np.abs(V[:, 1] - y) - b), 1), 'Speaker_Grille', ('Dash_Soft',))
for x, y, a, b, c in SPK: DS.groove(lambda V: np.where(dl(V) < 6.5, rnd(c, np.abs(V[:, 0] - x) - a, np.abs(V[:, 1] - y) - b), 1), only=('Dash_Soft', 'Speaker_Grille'), hw=.0009, depth=.0030)
DS.groove(lambda V: (dl(V) - 10.9) * .010, only=('Dash_Soft', 'Dash_Fabric'), hw=.0018, depth=.010); DS.groove(lambda V: np.where(V[:, 1] < -.15, rnd(.02, np.abs(V[:, 1] + .42) - .205, np.abs(V[:, 2] - .665) - .070), 1), only=('Dash_Hard',), hw=.0015, depth=.006) # gap over the band, glove box
DS.groove(lambda V: (dl(V) - 6.55) * .0095, lambda V: (np.abs(V[:, 1]) < .738) & (np.abs(V[:, 1] - SEAT_Y) > .13), only=('Dash_Soft',), hw=.0009, depth=.0016); DS.to(DASH) # sewn seam
A, An = dline(6.55)
for lo, hi in ((0, int(np.argmax(A[:, 1] > SEAT_Y - .150))), (int(np.argmax(A[:, 1] > SEAT_Y + .150)), 150)): [stitches(DASH, A[lo:hi], An[lo:hi], e) for e in (-.0036, .0036)]
A, An = dline(1.55); d_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))]
for y in np.arange(-.594, .5941, .0099): # fins of the defroster, a wider bridge every tenth
    p_, n_ = [np.array([np.interp(y, A[:, 1], Q[:, k]) for k in range(3)]) for Q in (A, An)]; q = DSK.V[np.argmin((DSK.V[:, 7] - .046) ** 2 + (DSK.V[:, 1] - y) ** 2)]; solid(DASH, box(.0225, .0046 if round((y + .594) / .0099) % 10 == 0 else .0017, .011), 'Dash_Hard', frame(np.array([q[0], y, q[2]]) - q[3:6] * .0068, q[3:6], np.array([1., 0, 0])))
q, n_ = dtop(.985, .0); solid(DASH, lathe([(-.004, .0125), (.0006, .0125), (.0012, .0118), (.0016, .0098), (.0045, .0085), (.0066, .0055), (.0074, .001)], 28, 'z'), 'Trim_Gloss_Black', frame(q, n_, np.array([1., 0, 0]))) # light sensor
for s_ in (1, -1): # side window demisters on the corners
    q, n_ = dtop(.715, s_ * .700); M = frame(q, n_, np.array([1., 0, 0])); solid(DASH, plate(.062, .020, .0016, .008), 'Trim_Black', M); solid(DASH, plate(.052, .0115, .0018, .004), 'Gap_Black', M); [solid(DASH, bar(.0018, .0115, .0022, .0005), 'Trim_Black', M @ at(x, 0, .0014)) for x in np.linspace(-.0205, .0205, 7)]
solid(DASH, rbox(.03, .07, .012, .004), 'Satin_Metal', at(.575, -.42, .723))
def vent(y, z, w, h):
    q, n_ = dat(y, z); a_ = math.degrees(math.asin(np.clip(n_[2], -1, 1))); M = at(q[0], y, z, rz=math.degrees(math.atan2(-n_[1], -n_[0])), ry=a_); k = 9
    ring_ = lambda T, tag: solid(DASH, (lambda V, F: (V, [f[::-1] for f in F[:-2]]))(*loft([np.c_[np.full(4 * k + 4, a), rrect(w / 2 + d, h / 2 + d, .012 + d, k)] for a, d in T][::-1])), tag, M, 40)
    ring_(((.034, -.004), (.004, -.0035), (-.0010, -.0030), (-.0022, -.0018), (-.0022, .0002)), 'Trim_Gloss_Black'); ring_(((-.0022, .0002), (-.0034, .0008), (-.0036, .0020), (-.0026, .0030), (.004, .0032)), 'Satin_Metal') # funnel and rim
    wing = np.array([(-.012, .0004), (-.008, .0013), (0, .0015), (.012, .0005), (.012, -.0005), (0, -.0011), (-.008, -.0011), (-.012, -.0004)]); n = max(int(h / .0125), 2)
    for i in range(n): zz = (i - (n - 1) / 2) * h / n; solid(DASH, loft([np.c_[wing[:, 0], np.full(8, e), wing[:, 1]] for e in (-(w / 2 - .0045), w / 2 - .0045)]), 'Trim_Black', M @ at(.0115, 0, zz, ry=-12), 35)
    [solid(DASH, box(.012, .0012, h - .008), 'Trim_Black', M @ at(.029, e, 0, rz=8)) for e in np.linspace(-w / 2 + .012, w / 2 - .012, 7)]; solid(DASH, rbox(.012, .014, .0062, .0018, 2), 'Satin_Metal', M @ at(-.0015, 0, h / n * (.5 if n % 2 == 0 else 0)))
[vent(*q) for q in VENTS]
# instrument hood: a low visor that runs out into the top of the dash, black funnel round the screen
A_ = 14; c = np.array([.578, SEAT_Y, .874]); n_ = unit(np.array([-math.cos(math.radians(A_)), 0, math.sin(math.radians(A_))])); o = Obj('InstrumentScreen', tuple(c)); flat(o, np.zeros(3), np.array([0, -1., 0]), np.cross(n_, [0, -1, 0]), .252, .096, 'Screen_Instrument')
def pod(x, w, zt, zb, r, fl=.0): q = rrect(w, (zt - zb) / 2, r, 12); return np.c_[np.full(len(q), x), q[:, 0] * (1 + fl * (1 - (q[:, 1] * 2 / (zt - zb) + 1) / 2)) + SEAT_Y, q[:, 1] + (zt + zb) / 2]
inner = [pod(.606, .1375, .9345, .816, .012), pod(.590, .138, .936, .815, .014), pod(.566, .1410, .9425, .811, .020), pod(.544, .1445, .9500, .807, .026), pod(.5365, .1465, .9530, .805, .029)]; outer = [inner[-1], pod(.5342, .1484, .9552, .803, .031), pod(.5345, .1504, .9576, .801, .033, .02), pod(.5375, .1524, .9600, .799, .035, .04), pod(.544, .1545, .9626, .797, .037, .06), pod(.556, .157, .9655, .795, .039, .08), pod(.580, .160, .9695, .79, .042, .11), pod(.615, .160, .9725, .79, .044, .13), pod(.655, .156, .9725, .79, .045, .15), pod(.700, .147, .9695, .79, .045, .18), pod(.745, .134, .9640, .79, .043, .2), pod(.79, .117, .9560, .79, .04, .2), pod(.83, .10, .946, .79, .04, .2)]
for R, tag, e in ((inner, 'Dash_Hard', -1), (outer, 'Dash_Soft', 1)): V, F = loft(R); F = F[:-2]; F = [f if (V[f].mean(0) - [V[f][:, 0].mean(), SEAT_Y, .88]) @ newell(V[f]) * e >= 0 else f[::-1] for f in F]; solid(DASH, (V, F), tag, thr=70)
R = np.array(outer); top_ = [k for k in range(R.shape[1]) if R[5][k, 2] > .845]; top_ = sorted(top_, key=lambda k: math.atan2(R[5][k, 1] - SEAT_Y, R[5][k, 2] - .845)); L_ = R[5][top_] * .55 + R[6][top_] * .45; n_ = np.cross(R[6][top_] - R[5][top_], np.gradient(L_, axis=0)); n_ /= np.linalg.norm(n_, axis=1)[:, None]; n_ *= np.sign((n_ * (L_ - [.56, SEAT_Y, .85])).sum(1))[:, None]; stitches(DASH, L_, n_) # seam that follows the edge of the hood
solid(DASH, rbox(.006, .272, .118, .002, 2, .010), 'Trim_Gloss_Black', at(c[0] + .0045, SEAT_Y, c[2], ry=A_))
# centre screen
c = np.array([.548, .0, .892]); M = at(*c, rz=0) @ at(0, 0, 0, rz=-6) @ at(0, 0, 0, ry=9); o = Obj('CentreScreen', tuple(c)); flat(o, M[:3, :3] @ [-.0062, 0, 0], M[:3, :3] @ [0, -1, 0], M[:3, :3] @ [0, 0, 1], .238, .1394, 'Screen_Centre'); solid(DASH, rbox(.011, .256, .157, .004, 4, .012), 'Trim_Gloss_Black', M); solid(DASH, rbox(.07, .12, .07, .01), 'Trim_Black', at(.59, 0, .87))
# climate knobs, hazard switch, switches
xs = lambda y, z: DSK.V[np.argmin((DSK.V[:, 1] - y) ** 2 + (DSK.V[:, 2] - z) ** 2 + (DSK.V[:, 6] < 5) * 9), 0]
solid(DASH, rbox(.012, .285, .078, .004, 3, .014), 'Trim_Gloss_Black', at(xs(0, .70) - .001, 0, .702))
for y in (-.098, 0, .098): x = xs(0, .70) - .006; solid(DASH, lathe([(.004, .0275), (-.002, .0275), (-.004, .026), (-.020, .0225), (-.0225, .0205), (-.0225, .001)], 40), 'Switch', at(x, y, .702), 30); solid(DASH, lathe([(-.017, .0236), (-.0185, .0239), (-.020, .0232), (-.020, .021)], 40), 'Satin_Metal', at(x, y, .702)); solid(DASH, rbox(.002, .0018, .012, .0006, 1), 'Symbol_White', at(x - .0228, y, .713))
solid(DASH, rbox(.010, .034, .016, .003), 'Switch_Red', at(xs(0, .75) - .001, 0, .7515)); solid(DASH, lathe([(.004, .019), (-.005, .019), (-.007, .017), (-.007, .001)], 32), 'Satin_Metal', at(xs(.2, .70), .195, .705)) # hazard, start button
for i in range(3): solid(DASH, rbox(.010, .026, .020, .003), 'Switch', at(xs(.62, .69) - .001, .60 + i * .031, .690))
# steering column, wheel, stalks
TILT = 24; HUB = np.array([.335, SEAT_Y, .852]); RW_ = Matrix.Rotation(math.radians(TILT), 3, 'Y'); W4 = np.array(Matrix.Translation(HUB) @ RW_.to_4x4())
solid(DASH, loft([np.c_[np.full(40, x), rrect(a, b, .035, 9) + [0, -.006]] for x, a, b in ((.030, .040, .036), (.034, .047, .043), (.10, .056, .050), (.20, .060, .052), (.29, .058, .050))]), 'Dash_Hard', W4, 60)
SW = Obj('SteeringWheel', tuple(HUB), RW_); a = np.arange(96) * math.tau / 96; R_ = .181
def rimpt(t): c = math.cos(t); return np.array([0, R_ * math.sin(t), R_ * c if c > -.90 else -R_ * (.90 + (-c - .90) * .25)]) # slightly flattened at the bottom
SEAM = np.radians([52, -52, 128, -128]); a = np.unique(np.r_[np.arange(120) * math.tau / 120, [q + e for q in SEAM % math.tau for e in (-.010, -.0062, -.0040, -.0022, 0, .0022, .0040, .0062, .010)]]); K_ = 22; V = [] # leather joins where the spokes meet the rim
for t in a: g_ = max(0, 1 - np.abs((t - SEAM + math.pi) % math.tau - math.pi).min() / .0050); g_ = .0016 * g_ ** .6; V += [rimpt(t) + (np.array([math.cos(q), 0, 0]) * (.0170 - g_) + np.array([0, math.sin(t), math.cos(t)]) * math.sin(q) * (.0152 - g_ + .0016 * abs(math.sin(2 * t)) ** 3)) for q in np.arange(K_) * math.tau / K_]
V = np.array(V); m_ = len(a); F = [[i * K_ + j, i * K_ + (j + 1) % K_, (i + 1) % m_ * K_ + (j + 1) % K_, (i + 1) % m_ * K_ + j] for i in range(m_) for j in range(K_)]; ae = np.r_[a, math.tau]; uv = [[(ae[i + e] * R_ / .12, (j + d) / K_ * .103 / .12) for e, d in ((0, 0), (0, 1), (1, 1), (1, 0))] for i in range(m_) for j in range(K_)]
if (V[F[0]].mean(0) - rimpt(a[0])) @ newell(V[F[0]]) < 0: F, uv = [f[::-1] for f in F], [q[::-1] for q in uv]
SW.add(V, F, auto_normals(V, F, 80), 'Leather', uv=uv)
for q in SEAM: # cross stitches over each join
    for j in range(20): e = j / 20 * math.tau; rd = np.array([math.cos(e) * .0170, *(np.array([math.sin(q), math.cos(q)]) * math.sin(e) * .0152)]); n_ = unit(rd); tg_ = np.array([0, math.cos(q), -math.sin(q)]); solid(SW, bar(.0050, .0011, .0009, .0003), 'Thread', frame(rimpt(q) + rd * 1.012, n_, tg_ + np.cross(n_, tg_) * .35))
pad = lambda w, h, x0, d, e=2.6, k=44: [np.c_[np.full(k, x0 - d * math.sin(f * math.pi / 2)), [(w * s * abs(math.cos(t)) ** (2 / e) * np.sign(math.cos(t)), h * s * abs(math.sin(t)) ** (2 / e) * np.sign(math.sin(t))) for t in np.arange(k) * math.tau / k]] for f, s in [(f, max(math.cos(f * math.pi / 2), .0) ** .45 if f < 1 else .05) for f in (0, .15, .3, .45, .6, .75, .87, .95, 1)]]
solid(SW, loft([np.c_[np.full(44, .045), pad(.062, .055, 0, .01)[0][:, 1:]]] + pad(.082, .064, .026, .036)), 'Dash_Soft', at(0, 0, -.004), 60); solid(SW, loft([np.c_[np.full(44, x), pad(w, h, 0, 1)[0][:, 1:]] for x, w, h in ((.034, .0865, .0685), (.026, .0868, .0688), (.0235, .0855, .0675), (.0235, .080, .062))]), 'Trim_Black', at(0, 0, -.004), 40); solid(SW, lathe([(.02, .046), (.07, .046)], 32), 'Trim_Black') # cover, its frame, hub
text(SW, 'AIRBAG', .0085, 'Thread', lambda V: np.c_[np.full(len(V), -.0088), -V[:, 0], V[:, 1] - .036]) # moulded word, no badge
for s_ in (1, -1):
    solid(SW, loft([np.c_[rrect(.0085, h, .008, 5)[:, 0] + x, np.full(24, s_ * y), rrect(.0085, h, .008, 5)[:, 1] + z] for y, x, z, h in ((.055, .020, .004, .034), (.10, .014, .010, .027), (.145, .006, .014, .021), (.176, .001, .015, .021))]), 'Trim_Gloss_Black', None, 60)
    for k, (dy, dz) in enumerate(((.100, .022), (.100, .000), (.122, .012))): solid(SW, plate(.015, .018, .0042, .003), 'Switch', at(.0045 - .004 * (k == 2), s_ * dy, dz, ry=-90)); solid(SW, box(.0006, .007, .0014), 'Symbol_White', at(.0002 - .004 * (k == 2), s_ * dy, dz))
    solid(SW, loft([np.c_[rrect(.007, w, .006, 5)[:, 0] + x, rrect(.007, w, .006, 5)[:, 1] + s_ * y, np.full(24, z)] for z, x, y, w in ((-.045, .020, .028, .015), (-.10, .014, .037, .012), (-.150, .006, .046, .011), (-.166, .002, .050, .011))]), 'Satin_Metal', None, 60)
for s_, nm in ((1, 'Stalk_Indicator'), (-1, 'Stalk_Wiper')):
    o = Obj(nm, tuple((W4 @ [.060, s_ * .045, .012, 1])[:3]), RW_); B = bs(np.array([(0, 0, 0), (0, s_ * .04, .003), (-.004, s_ * .09, .012), (-.010, s_ * .135, .024), (-.012, s_ * .160, .030)]), np.linspace(0, 4, 24)); solid(o, tube(B, np.interp(np.arange(24), [0, 3, 14, 17, 22, 23], [.0075, .0068, .0072, .0098, .0092, .0065]), 16), 'Trim_Black', thr=60); q = B[20]; solid(o, rbox(.0015, .012, .0016, .0004, 1), 'Symbol_White', at(q[0] - .0095, q[1], q[2]))
# door and rear side trims, both sides
nx, nz = 150, 66; X = np.linspace(.825, -1.86, nx); r = []
for i, t in enumerate(np.linspace(0, 1, nz)):
    top = basez(X, 0) + .004; z = top + (.235 - top) * t; dz = top - z; y = by(X) - np.interp(dz, [0, .008, .022, .05, .10, .20], [.018, .034, .044, .050, .054, .050])
    arm = np.maximum(smooth(X, -.31, -.22) * smooth(-X, -.52, -.30), smooth(X, -1.00, -.92) * smooth(-X, .42, .52)); y = y - .062 * arm * smooth(z, .605, .69) * smooth(-z, -.735, -.712) - .024 * smooth(-z, -.52, -.46) * smooth(X, -.98, -.90) * smooth(-X, -.70, -.62); y = np.where(X < -.86, np.minimum(y, y + (.565 - y) * smooth(-X, .87, .945) * smooth(-z, -.92, -.82)), y); r.append(np.stack([X, y, z], -1))
P = np.stack(r); CARD = Surf.grid(P, basez(P[..., 0], 0)[..., None] + .004 - P[..., 2:], 'Dash_Hard', False, lambda Q: Q * 0 + [0, -1, 0]); CSK = Surf(CARD.V.copy(), [], [])
for x0, x1 in ((.62, -.24), (-.45, -.89)): CARD.fine(((0, [e + d_ for e, k in ((x0, -1), (x1, 1)) for d_ in np.array([.001, .004, .009, .015, .021]) * k]), (6, [.065, .068, .073, .079, .085, .155, .152, .147, .141, .135])), lambda V: (V[:, 6] < .20) & (V[:, 0] < x0 + .045) & (V[:, 0] > x1 - .045)) # V[:, 6] is the depth below the window line
for x in (.33, -.50): CARD.fine(((0, [x + e * (.080 - d_) for e in (-1, 1) for d_ in (.001, .004, .009, .016)]), (2, [.862 + e * (.0235 - d_) for e in (-1, 1) for d_ in (.001, .004, .009, .016)])), lambda V: (np.abs(V[:, 0] - x) < .135) & (np.abs(V[:, 2] - .862) < .06))
ARM = lambda V, x, l: rnd(.018, np.abs(V[:, 0] - x) - l, np.abs(V[:, 2] - .862) - .0235)
CARD.paint(lambda V: .775 - V[:, 2] + .03 * V[:, 0], 'Dash_Soft'); CARD.paint(lambda V: rnd(.02, np.minimum(np.abs(V[:, 0] - .19) - .43, np.abs(V[:, 0] + .67) - .22), np.abs(V[:, 6] - .110) - .046), 'Dash_Fabric')
CARD.paint(lambda V: np.minimum(ARM(V, .33, .080), ARM(V, -.50, .080)), '_cup'); CARD.sink('_cup', .016, 'Trim_Gloss_Black', 'Trim_Gloss_Black')
CARD.paint(lambda V: np.hypot(V[:, 0] - .50, V[:, 2] - .42) - .076, 'Speaker_Grille', ('Dash_Hard',)); CARD.groove(lambda V: np.hypot(V[:, 0] - .50, V[:, 2] - .42) - .078, only=('Dash_Hard', 'Speaker_Grille'), hw=.002, depth=.005)
CARD.groove(lambda V: rnd(.02, np.minimum(np.abs(V[:, 0] - .19) - .43, np.abs(V[:, 0] + .67) - .22), np.abs(V[:, 6] - .110) - .046), only=('Dash_Soft', 'Dash_Fabric'), hw=.0012, depth=.004)
CARD.groove(lambda V: V[:, 6] - .042, lambda V: (V[:, 0] < .775) & (V[:, 0] > -1.0), only=('Dash_Soft',), hw=.0009, depth=.0016)
CARD.groove(lambda V: V[:, 0] + .375, only=('Dash_Hard', 'Dash_Soft', 'Dash_Fabric'), hw=.0035, depth=.02); CARD.groove(lambda V: V[:, 0] + 1.03, only=('Dash_Hard', 'Dash_Soft'), hw=.003, depth=.02)
DR = Obj('DoorTrim'); CARD.to(DR); CARD.to(DR, np.diag([1, -1, 1, 1]))
def cline(x0, x1, d): # a line on the left door, d below the window line
    x = np.linspace(x0, x1, 90); k = np.array([np.argmin((CSK.V[:, 0] - a) ** 2 + (CSK.V[:, 6] - d) ** 2) for a in x]); z = basez(x, 0) + .004 - d; pf = np.polyfit(x, CSK.V[k, 1], 6); return np.stack([x, np.polyval(pf, x), z], 1), CSK.V[k, 3:6]
for x0, x1 in ((.765, -.365), (-.385, -.98)):
    A, An = cline(x0, x1, .042); [stitches(DR, A * m_, An * m_, e) for m_ in (np.array([1, 1, 1]), np.array([1, -1, 1])) for e in (-.0036, .0036)]
for x0, x1 in ((.80, -.325), (-.405, -1.05)): # rubber lip along the glass
    x = np.linspace(x0, x1, 60); solid(DR, loft([[(a, float(b) - .011 + u_, float(c_) + .0045 + w_) for u_, w_ in ((-.013, -.006), (-.0125, .0035), (-.009, .0062), (-.002, .0066), (.004, .0045), (.006, -.006))] for a, b, c_ in zip(x, by(x), basez(x, 0))]), 'Seal_Rubber', thr=40, both=True)
for x in (.33, -.50): # pull handles in their cups
    y = CSK.V[np.argmin((CSK.V[:, 0] - x) ** 2 + (CSK.V[:, 2] - .862) ** 2), 1]; solid(DR, loft([np.c_[np.full(24, x + a), rrect(b, c_, min(b, c_) * .8, 5) + [y + d, .862]] for a, b, c_, d in ((-.068, .0030, .0100, .010), (-.064, .0045, .0115, .008), (-.040, .0045, .0115, .0015), (.0, .0045, .0110, -.001), (.040, .0045, .0105, .0015), (.064, .0045, .0100, .008), (.068, .0030, .0085, .010))]), 'Satin_Metal', thr=50, both=True)
def rocker(x, y, z=.7175): solid(DR, loft([[(x + a, y + b, z + c_) for a, c_ in ((-.0145, 0), (-.0145, .0045), (-.0125, .0058), (0, .0030), (.0105, .0062), (.0145, .0092), (.0150, .0080), (.0150, 0))] for b in (-.0100, -.0092, .0092, .0100)]), 'Switch', thr=35) # window switch with a lip to pull
for y_, w_ in ((.6895, .062), (-.6895, .034)): solid(DR, plate(.105 if w_ > .05 else .050, w_, .0025, .012, .001), 'Trim_Gloss_Black', at(.228 if w_ > .05 else .205, y_ + .0025, .7160))
for k in range(4): rocker(.245 - (k // 2) * .038, .690 - (k % 2) * .026 + .015)
rocker(.205, -.690); rocker(-.56, -.690); rocker(-.56, .690)
solid(DR, lathe([(-.003, .013), (.006, .012), (.008, .010)], 24, 'z'), 'Switch', at(.32, .690, .720)); [solid(DR, box(.0012, .007, .0004), 'Symbol_White', at(.2360 - (k // 2) * .038, .690 - (k % 2) * .026 + .015, .7215)) for k in range(4)]
# floor, bulkhead, tunnel, rear shelf
solid(IN, rbox(1.77, 1.36, .02, .004), 'Carpet', at(-.035, 0, .236)); solid(IN, rbox(.44, 1.13, .02, .004), 'Carpet', at(-1.13, 0, .236)); # narrower between the rear wheels
V = np.array([(.70, .74, .245), (.915, .74, .47), (.925, .80, .95), (.70, -.74, .245), (.915, -.74, .47), (.925, -.80, .95)]); solid(IN, (V, [[3, 4, 1, 0], [4, 5, 2, 1]]), 'Carpet'); solid(IN, (V + [.006, 0, 0], [[0, 1, 4, 3], [1, 2, 5, 4]]), 'Carpet') # bulkhead, with its engine side
yb = np.linspace(-.80, .80, 61); V = np.array([(np.interp(abs(y), [0, .2, .4, .6, .742, .788], [1.11, 1.095, 1.05, .965, .83, .62]) - d, y, z) for d, z in ((.10, .944), (.015, .985)) for y in yb]); solid(IN, (V, [[k + 1, k, k + 61, k + 62] for k in range(60)]), 'Gap_Black') # closes the dash to the windscreen base
solid(IN, rbox(1.62, .20, .16, .05), 'Carpet', at(-.05, 0, .30)); solid(IN, rbox(.62, 1.26, .015, .005), 'Carpet', at(-1.60, 0, .985)); solid(IN, rbox(.02, 1.26, .60, .005), 'Carpet', at(-1.345, 0, .70, ry=0))
for s_ in (1, -1): solid(IN, rbox(.52, .40, .010, .004, 3, .03), 'Carpet', at(.38, s_ * .36, .251)) # mats
solid(IN, rbox(.18, .055, .02, .006), 'Dash_Hard', at(.76, .60, .335, ry=-42)) # foot rest
# pedals (manual gearbox): origin at the hinge under the dash
for nm, y, w, h, z0, x0 in (('Pedal_Clutch', .475, .062, .058, .390, .665), ('Pedal_Brake', .365, .072, .058, .390, .665), ('Pedal_Accelerator', .255, .050, .135, .350, .690)):
    hz = .60; o = Obj(nm, (.80, y, hz)); solid(o, tube([(0, 0, 0), (-.02, 0, -.07), (-.055, 0, -.15), (x0 - .80 + .016, 0, z0 - hz)], [.009, .009, .008, .008], 10), 'Underbody'); solid(o, cyl(.012, .05, .002, 16, 'y'), 'Underbody'); M = at(x0 - .80, 0, z0 - hz, ry=32 if h < .1 else 24); solid(o, rbox(.014, w, h, .005), 'Seal_Rubber', M)
    for k in range(4 if h < .1 else 8): solid(o, rbox(.004, w * .78, .0045, .001, 1), 'Satin_Metal', M @ at(-.0075, 0, (k - (1.5 if h < .1 else 3.5)) * .0135))
# console: lofted boot of the dash down to the armrest
sec = [(.62, .100, .660), (.585, .100, .650), (.52, .098, .600), (.45, .096, .568), (.36, .095, .556), (.20, .094, .550), (.0, .094, .548), (-.115, .094, .548), (-.125, .094, .548), (-.36, .092, .545)]
R = [np.array([(x, w * a, .24 + (zt - .24) * b) for a, b in ((1, 0), (1, .55), (1, .88), (.96, .965), (.86, 1), (.4, 1), (-.4, 1), (-.86, 1), (-.96, .965), (-1, .88), (-1, .55), (-1, 0))]) for x, w, zt in sec]; solid(CONS, loft(R), 'Dash_Hard', thr=35)
solid(CONS, rbox(.30, .150, .010, .004, 3, .02), 'Trim_Gloss_Black', at(.285, 0, .553)); solid(CONS, rbox(.27, .172, .055, .022, 6), 'Leather', at(-.255, 0, .645)); solid(CONS, rbox(.24, .160, .10, .01), 'Dash_Hard', at(-.25, 0, .578))
for x in (.088, .002): solid(CONS, lathe([(.50, .037), (.558, .037), (.560, .035), (.559, .033), (.505, .030), (.505, .001)], 36, 'z'), 'Trim_Black', at(x, -.042, 0), 40)
solid(CONS, rbox(.12, .13, .012, .004, 3, .02), 'Trim_Black', at(.485, 0, .588, ry=22))
G = Obj('GearLever', (.33, 0, .555)); solid(G, loft([np.c_[rrect(a, a, a * .5) + [x, 0], np.full(24, z)] for z, a, x in ((0, .052, 0), (.012, .050, 0), (.022, .040, 0), (.030, .041, 0), (.045, .028, -.003), (.055, .029, -.004), (.075, .016, -.008), (.09, .010, -.010))]), 'Leather', thr=50); solid(G, tube([(-.010, 0, .08), (-.016, 0, .13)], .006, 12), 'Chrome'); solid(G, lathe([(.118, .011), (.124, .015), (.142, .0215), (.158, .0245), (.170, .0225), (.178, .015), (.180, .001)], 32, 'z'), 'Leather', at(-.018, 0, 0)); solid(G, lathe([(.176, .0145), (.1795, .0140), (.1802, .001)], 32, 'z'), 'Switch', at(-.018, 0, 0.001))
H = Obj('Handbrake', (-.06, .045, .555)); solid(H, tube([(0, 0, 0), (.05, 0, .022), (.10, 0, .036), (.115, 0, .040), (.20, 0, .056), (.212, 0, .058)], [.012, .012, .011, .0155, .0150, .011], 18), 'Leather', thr=60); solid(H, cyl(.006, .012, .002, 16), 'Chrome', at(.215, 0, .0585, ry=-11)); solid(CONS, rbox(.15, .05, .010, .004, 3, .02), 'Leather', at(0.02, .045, .553))
# seats
def cushion(L, w0, w1, th, bol, inner=.60, nh_=36, na=76):
    """Upholstered pad, upright along local Z, front towards local X, with raised side bolsters."""
    h = np.linspace(0, 1, nh_); a = np.arange(na) * math.tau / na; e = np.clip(np.minimum(h, 1 - h) * L / .055, 0, 1); k = np.sqrt(np.maximum(1 - (1 - e) ** 2, 0)); k = np.maximum(k, .0); w = w0 + (w1 - w0) * smooth(h, .2, 1); c = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .55; s_ = np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .62
    Y_ = s_[None] * (w * (.80 + .20 * k))[:, None]; rel = np.abs(s_)[None]; X_ = c[None] * th / 2 * (k[:, None]) + np.where(c > 0, 1, .0)[None] * bol * smooth(rel, .45, .92) * k[:, None] * (1 - .55 * smooth(h, .55, 1))[:, None] * np.minimum(c * 3, 1)[None]
    P = np.stack([X_, Y_, np.repeat((h * L)[:, None], na, 1)], -1); S = Surf.grid(P, np.stack([np.repeat(rel, nh_, 0), np.repeat(c[None], nh_, 0)], -1), 'Seat_Bolster', True, lambda C: C - [0, 0, L / 2])
    F2 = [list(range(na)), [(nh_ - 1) * na + j for j in range(na)]]
    f_ = lambda V: np.where(V[:, 7] > .1, (V[:, 6] - inner) * w0, 1.); S.paint(f_, 'Seat_Cloth'); S.groove(f_, only=('Seat_Bolster', 'Seat_Cloth'), hw=.0022, depth=.006)
    for q in (.36, .70): S.groove(lambda V: V[:, 2] - L * q, lambda V: (V[:, 7] > .1) & (V[:, 6] < inner - .01), only=('Seat_Cloth',), hw=.0018, depth=.006)
    return S
SIT = np.array([[0, 0, 1, 0], [0, -1, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1.]]); fc, fb, fh = cushion(.53, .262, .250, .13, .045), cushion(.62, .255, .205, .12, .055), cushion(.19, .135, .115, .095, .0, .0)
rc, rb, rh = cushion(.50, .60, .60, .14, .012, .42), cushion(.62, .60, .53, .13, .012, .42), cushion(.17, .13, .11, .075, 0, 0)
for y in (SEAT_Y, -SEAT_Y):
    fc.to(SEATS, at(-.245, y, .435, ry=-7) @ SIT); B = at(-.235, y, .475, ry=-21); fb.to(SEATS, B); fh.to(SEATS, B @ at(.018, 0, .650, ry=8))
    for e in (.055, -.055): solid(SEATS, cyl(.0065, .12, .001, 14, 'z'), 'Chrome', B @ at(0, e, .635))
    solid(SEATS, rbox(.46, .40, .11, .02), 'Dash_Hard', at(.01, y, .325)); solid(SEATS, rbox(.40, .045, .09, .015), 'Dash_Hard', at(-.02, y + math.copysign(.265, y), .40)); solid(SEATS, rbox(.03, .025, .11, .006), 'Seal_Rubber', at(-.20, y - math.copysign(.262, y), .50, ry=-15)); solid(SEATS, rbox(.004, .018, .014, .002), 'Switch_Red', at(-.198, y - math.copysign(.262, y), .556))
rc.to(SEATS, at(-1.06, 0, .43, ry=-8) @ SIT); B = at(-1.045, 0, .46, ry=-21); rb.to(SEATS, B)
for y in (.36, 0, -.36): rh.to(SEATS, B @ at(.0, y, .600 if y else .535, ry=6))
solid(SEATS, rbox(.42, 1.20, .16, .03), 'Dash_Hard', at(-.84, 0, .315))
# belts, visors, roof console, grab handles
for s_ in (1, -1):
    b = np.array([(-.375, s_ * .640, 1.20), (-.372, s_ * .668, 1.10), (-.370, s_ * .722, .90), (-.370, s_ * .728, .60), (-.370, s_ * .715, .34)]); q = bs(b, np.linspace(0, 4, 30)); V, F = loft([[p + [.024, 0, 0], p + [.024, -s_ * .0018, 0], p + [-.024, -s_ * .0018, 0], p + [-.024, 0, 0]] for p in q]); solid(IN, (V, F), 'Belt'); solid(IN, rbox(.075, .016, .045, .006), 'Trim_Black', at(-.375, s_ * .640, 1.205, rx=s_ * 22)); solid(IN, rbox(.03, .006, .055, .002), 'Chrome', at(-.370, s_ * .712, .82))
    V = GSK.V[(GSK.V[:, 0] > -.2) & (np.abs(GSK.V[:, 1] - s_ * .33) < .03)]; hz = lambda x: V[np.argmin(np.abs(V[:, 0] - x) + (V[:, 2] < 1.3) * 9), 2]; ang = math.degrees(math.atan2(hz(.12) - hz(.24), .12)); M = at(.175, s_ * .335, (hz(.12) + hz(.24)) / 2 - .060, ry=ang); solid(PIL, rbox(.155, .36, .016, .007, 4, .02), 'Headliner', M); solid(PIL, plate(.085, .150, .0022, .008, .001), 'Pillar_Trim', M @ at(-.012, 0, -.0078, rx=180)); solid(PIL, plate(.070, .128, .0012, .006, .0005), 'Trim_Gloss_Black', M @ at(-.012, 0, -.0098, rx=180)); solid(PIL, cyl(.0045, .06, .001, 12, 'y'), 'Trim_Black', M @ at(.066, s_ * .195, .0)); solid(PIL, rbox(.022, .018, .020, .004, 2), 'Trim_Black', M @ at(.066, s_ * -.190, .004))
solid(PIL, rbox(.15, .13, .022, .008), 'Dash_Hard', at(.155, 0, 1.392, ry=8)); solid(PIL, plate(.10, .11, .0015, .012), 'Trim_Black', at(.150, 0, 1.3815, rx=180, ry=8)); [solid(IN, rbox(.03, .035, .006, .002), 'Symbol_White', at(.15, e, 1.380, ry=8)) for e in (.035, -.035)]

# ================= objects =================
root = bpy.data.objects.new('EgoCar', None); sc.collection.objects.link(root); root.empty_display_size = .3
eye = bpy.data.objects.new('DriverEye', None); sc.collection.objects.link(eye); eye.location = EYE; eye.parent = root; eye.empty_display_size = .08
objs = [o.make(root) for o in OBJ if o.f]; me_t = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs}; print('triangles', sum(me_t.values()), me_t); print('built', round(time.time() - T0, 1), 's')
bad = [o.name for o in objs if not np.isfinite(np.array([v.co for v in o.data.vertices])).all()]; print('non-finite', bad)
bpy.context.view_layer.update()
def atlas(): # second UV set of all cabin parts, packed into one square
    cab = [o for o in objs if o.name in CABIN]
    for o in cab: o.data.uv_layers.new(name='Atlas'); o.data.uv_layers.active = o.data.uv_layers['Atlas']; o.data.uv_layers['UVMap'].active_render = True
    for o in cab:
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; me = o.data; small = np.array([me.materials[p.material_index].name in ('Thread', 'Symbol_White', 'Gap_Black') for p in me.polygons]); me.vertices.foreach_set('select', [False] * len(me.vertices)); me.edges.foreach_set('select', [False] * len(me.edges)); me.polygons.foreach_set('select', ~small); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_mode(type='FACE'); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0, correct_aspect=False, scale_to_bounds=False); bpy.ops.object.mode_set(mode='OBJECT')
        n = len(me.loops); uv = np.zeros(2 * n, np.float32); me.uv_layers['Atlas'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); me.calc_loop_triangles(); T = np.zeros(3 * len(me.loop_triangles), np.int32); me.loop_triangles.foreach_get('loops', T); T = T.reshape(-1, 3); pi_ = np.zeros(len(T), np.int32); me.loop_triangles.foreach_get('polygon_index', pi_); big = ~small[pi_]; W = np.zeros(len(me.loop_triangles), np.float32); me.loop_triangles.foreach_get('area', W); a, b = uv[T[:, 1]] - uv[T[:, 0]], uv[T[:, 2]] - uv[T[:, 0]]
        uv *= math.sqrt(W[big].sum() / max(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])[big].sum() / 2, 1e-12)) * CABIN[o.name]; me.uv_layers['Atlas'].data.foreach_set('uv', uv.ravel())
    [o.select_set(True) for o in cab]; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=False, scale=True, margin_method='FRACTION', margin=.001, shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT'); bpy.ops.object.select_all(action='DESELECT')
    for o in cab: # thread, signs and dark gaps share one neutral corner
        me = o.data; n = len(me.loops); uv = np.zeros(2 * n, np.float32); me.uv_layers['Atlas'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2) * .99 + .01; L = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', L); mi = np.zeros(len(L), np.int32); me.polygons.foreach_get('material_index', mi); small = np.isin(mi, [i for i, m in enumerate(me.materials) if m.name in ('Thread', 'Symbol_White', 'Gap_Black')]); uv[np.repeat(small, L)] = .0025; me.uv_layers['Atlas'].data.foreach_set('uv', uv.ravel())
    o = bpy.data.objects['Dashboard'].data; n = len(o.loops); uv = np.zeros(2 * n, np.float32); o.uv_layers['Atlas'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); f = max(o.polygons, key=lambda p: p.area); q = uv[list(f.loop_indices)]; print('atlas', round(math.sqrt(abs((q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1)).sum()) / 2 / f.area) * ATLAS), 'pixels per metre on the dashboard'); return cab
def bake(cab): # contact shade (12 cm), places and directions of every texel, from Cycles
    sc.render.engine = 'CYCLES'; pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices(); [setattr(d, 'use', d.type == 'METAL') for d in pr.devices]; sc.cycles.device = 'GPU'
    w = bpy.data.worlds.new('B'); sc.world = w; w.light_settings.distance = .12; res = {}; bk = bpy.data.materials.new('bake'); bk.use_nodes = True; tx = bk.node_tree.nodes.new('ShaderNodeTexImage'); bk.node_tree.nodes.active = tx; keep = {o.name: list(o.data.materials) for o in cab}
    for o in cab: [o.data.materials.__setitem__(i, bk) for i in range(len(o.data.materials))]
    for k, spp in (('POSITION', 1), ('NORMAL', 1), ('AO', 96)):
        im = bpy.data.images.new('b_' + k, ATLAS, ATLAS, alpha=True, float_buffer=True); im.colorspace_settings.name = 'Non-Color'; im.generated_color = (0, 0, 0, 0); tx.image = im; sc.cycles.samples = spp; sc.cycles.use_denoising = False
        for movers in (False, True): # moving parts do not shade the fixed ones
            sel = [o for o in cab if (o.name in MOVING) == movers]
            for o in objs: o.hide_render = 'Glass' in o.name or (not movers and o.name in MOVING)
            bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in sel]; bpy.context.view_layer.objects.active = sel[0]; bpy.ops.object.bake(type=k, margin=3, margin_type='EXTEND', use_clear=False, target='IMAGE_TEXTURES', **({'normal_space': 'OBJECT'} if k == 'NORMAL' else {}))
        px = np.zeros(ATLAS * ATLAS * 4, np.float32); im.pixels.foreach_get(px); res[k] = px.reshape(ATLAS, ATLAS, 4); bpy.data.images.remove(im)
    for o in cab: [o.data.materials.__setitem__(i, m) for i, m in enumerate(keep[o.name])]
    for o in objs: o.hide_render = False
    sc.world = None; return res['POSITION'][..., :3], res['NORMAL'][..., :3] * 2 - 1, res['AO'][..., 0]
MOVING = {'SteeringWheel', 'Stalk_Indicator', 'Stalk_Wiper', 'GearLever', 'Handbrake', 'Pedal_Clutch', 'Pedal_Brake', 'Pedal_Accelerator'}
def field(P, size, seed): # smooth noise in space, 0-1, one lump per `size` metres
    g = np.random.default_rng(seed).random((32, 32, 32)).astype(np.float32); Q = P / size + 100; i = np.floor(Q).astype(int); f = Q - i; f = f * f * (3 - 2 * f); out = 0
    for c in range(8): d = [(c >> k) & 1 for k in range(3)]; out = out + np.prod([f[..., k] if d[k] else 1 - f[..., k] for k in range(3)], 0) * g[tuple((i[..., k] + d[k]) % 32 for k in range(3))]
    return out
def finish(P, N, AO): # what the bake means: tone (.5 neutral), and occlusion / roughness (.85 neutral) / metal
    f1, f2, f3, f4 = field(P, .21, 1), field(P, .034, 2), field(P, .0062, 3), field(P, .0021, 4); up = np.clip(N[..., 2], 0, 1); shade = AO ** 1.15; crev = np.clip(1 - AO, 0, 1) * (AO > .15)
    dirt = up ** 2 * (.25 + .75 * f1) * (.35 + .65 * f2) * (.55 + .9 * f3) + .9 * crev * up * f2; specks = (f4 > .93) * up ** 2 * (f3 > .45); tone = .5 * (.62 + .38 * shade) * (.96 + .08 * f1) * (.95 + .10 * f3) + .012 * dirt + .05 * specks
    wipe = field(P * np.array([.12, 1, 1], np.float32), .011, 5); rough = .85 * (1 + .04 * (f1 - .5) + .05 * (f2 - .5) + .08 * (f3 - .5) + .03 * (wipe - .5)) + .03 * dirt; tone[:12, :12], shade[:12, :12], rough[:12, :12] = .5, .8, .85; return tone, np.stack([np.clip(shade, .03, 1), np.clip(rough, .3, 1), np.ones_like(rough)], -1)
if '--export' in args or '--render' in args:
    cab = atlas(); note = os.path.join(OUT, 'ego_car_bake.npz'); key = float(sum(abs(np.array([v.co for v in o.data.vertices])).sum() for o in objs if o.name in CABIN)) + ATLAS
    old = np.load(note) if os.path.exists(note) and '--fresh' not in args else None
    if old is None or abs(float(old['key']) - key) > 1e-3: old = dict(zip('PNA', bake(cab)), key=key); np.savez_compressed(note, **{k: np.asarray(v, np.float16 if k != 'key' else float) for k, v in old.items()}); print('baked', round(time.time() - T0, 1), 's')
    tone, orm = finish(*[np.asarray(old[k], np.float32) for k in 'PNA'])
    for im, px in ((TX_TONE, srgb(tone, (1, .99, .975))), (TX_ORM, orm)): q = np.ones((ATLAS, ATLAS, 4), np.float32); q[..., :3] = np.clip(px, 0, 1); im.pixels.foreach_set(q.ravel()); im.update(); im.pack()
A = np.array([o.matrix_world @ v.co for o in objs if 'Mirror' not in o.name for v in o.data.vertices]); print('car without mirrors', A.min(0).round(3), A.max(0).round(3), 'size', (A.max(0) - A.min(0)).round(3))
if '--export' in args:
    f = os.path.join(OUT, 'ego_car.glb'); bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', export_yup=True, export_lights=False, export_cameras=False); print('glb MB', round(os.path.getsize(f) / 1e6, 2))

# ================= previews (nothing below is exported) =================
if '--render' in args:
    shots = args[args.index('--render') + 1].split(','); sc.render.engine = 'CYCLES'; pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices(); [setattr(d, 'use', d.type == 'METAL') for d in pr.devices]
    sc.cycles.device = 'GPU'; sc.cycles.samples = 64; sc.cycles.use_denoising = True; sc.cycles.time_limit = 12; sc.cycles.max_bounces = 8; sc.cycles.transparent_max_bounces = 16; sc.render.resolution_x, sc.render.resolution_y = 1280, 720; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    for nm in ('Glass_Windscreen', 'Glass_Tint', 'Glass_Lens'): # preview glass: clear sheet plus Fresnel reflection, which plain alpha cannot show
        N, L = MAT[nm].node_tree.nodes, MAT[nm].node_tree.links; tr, gl, mx, fr = [N.new('ShaderNode' + k) for k in ('BsdfTransparent', 'BsdfGlossy', 'MixShader', 'LayerWeight')]; tr.inputs[0].default_value = (*{'Glass_Windscreen': (.93, .97, .95), 'Glass_Tint': (.55, .6, .59), 'Glass_Lens': (.95, .95, .96)}[nm], 1); gl.inputs['Roughness'].default_value = 0; po, ma = N.new('ShaderNodeMath'), N.new('ShaderNodeMath'); po.operation = 'POWER'; po.inputs[1].default_value = 5; ma.operation = 'MULTIPLY_ADD'; ma.inputs[1].default_value = .6; ma.inputs[2].default_value = .035 if nm == 'Glass_Windscreen' else .07; fr.inputs[0].default_value = .5; L.new(fr.outputs[1], po.inputs[0]); L.new(po.outputs[0], ma.inputs[0]); L.new(ma.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(gl.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N['Material Output'].inputs[0])
    for k, v in (('Light_Daytime', 6), ('Light_Tail', .5)): MAT[k].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = v
    def pm(name, c, r=.8): m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = r; return m
    asph = pm('p_asphalt', (.09, .09, .092), .75); N, L = asph.node_tree.nodes, asph.node_tree.links; nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 900; bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .35; bp.inputs['Distance'].default_value = .02; L.new(nz.outputs[0], bp.inputs['Height']); L.new(bp.outputs[0], N['Principled BSDF'].inputs['Normal'])
    paint, kerb, walls, win = pm('p_paint', (.75, .75, .72), .5), pm('p_kerb', (.42, .41, .39)), [pm('p_w%d' % i, c) for i, c in enumerate(((.55, .5, .42), (.62, .6, .55), (.45, .42, .4), (.58, .46, .38)))], pm('p_win', (.03, .035, .04), .1)
    def slab(c, s, m): bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object; o.scale = s; o.data.materials.append(m)
    slab((0, 0, -.05), (400, 400, .1), asph)
    for i in range(-20, 30): slab((i * 6 + 2, 1.75, .002), (3, .12, .004), paint)
    slab((0, -1.85, .002), (300, .12, .004), paint); slab((0, 5.2, .002), (300, .12, .004), paint)
    for s_, y in ((-1, -2.6), (1, 6.0)):
        slab((0, y + s_ * 2.5, .065), (300, 5, .13), kerb)
        for i in range(-7, 9):
            h = 13 + (i * 7 % 5) * 1.6; slab((i * 16 + 3, y + s_ * 11, h / 2), (15.4, 12, h), walls[(i + (s_ > 0) * 2) % 4])
            for f in range(int(h // 3.3)):
                for k in range(5): slab((i * 16 + 3 - 6 + k * 3, y + s_ * 5.02, 2 + f * 3.3), (1.3, .12, 1.9), win)
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; N = w.node_tree.nodes; sky = N.new('ShaderNodeTexSky'); sky.sky_type = 'NISHITA'; sky.sun_elevation = math.radians(38); sky.sun_rotation = math.radians(62); sky.sun_size = math.radians(2); w.node_tree.links.new(sky.outputs[0], N['Background'].inputs[0]); N['Background'].inputs[1].default_value = .22
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start = .02
    def shot(nm, pos, tgt, fov, ex):
        cam.location = pos; cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(fov); sc.view_settings.exposure = ex; sc.render.filepath = os.path.join(REN, 'ego_' + nm + '.png'); t = time.time(); bpy.ops.render.render(write_still=True); print('shot', nm, round(time.time() - t, 1), 's')
    E = Vector(EYE)
    if 'driver' in shots: shot('driver', E, E + Vector((math.cos(math.radians(4.9)), .0, -math.sin(math.radians(4.9)))), 78, -.6) # the view of the game
    if 'front' in shots: shot('front', (4.9, 3.3, 1.45), (.15, 0, .62), 40, -.8)
    if 'rear' in shots: shot('rear', (-4.9, 3.3, 1.75), (-.1, 0, .62), 40, -.8)
    if 'cabin' in shots: shot('cabin', (-.62, -.05, 1.27), (.55, .16, .72), 88, .5)
