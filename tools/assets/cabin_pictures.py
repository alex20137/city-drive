"""The pictures that the glass and the mirrors of the learner's car use, made from the finished ego_car.glb.
Blender -b -P cabin_pictures.py -- <ego_car.glb> <import/textures>
  cabin_dust.png      dust and wiper marks on the windscreen, over the sheet's own UV (1.5 x .86 m). Value .30 = white.
  cabin_smudge.png    fingers and wiping cloth on the two displays (repeats)
  cabin_dash.png      the top of the dashboard from above, x .35 to 1.10, y .75 to -.75 m: what the windscreen mirrors. sRGB, light under an even sky x 4.
  cabin_mirror.png    what the inside mirror shows of the car itself: colour (light under an even sky x 4, sRGB) and cover"""
import bpy, math, os, sys, numpy as np
from mathutils import Matrix, Vector
glb, OUT = sys.argv[sys.argv.index('--') + 1:][:2]; os.makedirs(OUT, exist_ok=True)
smooth = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def noise(n, octs, seed, fall=.55):
    r = np.random.default_rng(seed); out = np.zeros((n, n)); amp = 1
    for o in octs:
        g = r.random((o, o)); x = np.arange(n) * o / n; i = x.astype(int); f = x - i; f = f * f * (3 - 2 * f); j = (i + 1) % o; fx, fy = f[None, :], f[:, None]
        out += amp * ((g[np.ix_(i, i)] * (1 - fx) + g[np.ix_(i, j)] * fx) * (1 - fy) + (g[np.ix_(j, i)] * (1 - fx) + g[np.ix_(j, j)] * fx) * fy); amp *= fall
    return (out - out.min()) / (out.max() - out.min())
# the same spindles, blades and angles as in ego_car.py and in the game: (y, height up the glass, inner and outer end of the blade, first and last angle)
FANS = ((.625, -.030, .052, .663, math.radians(5.2), math.radians(89.2)), (-.045, -.030, .052, .518, math.radians(6.6), math.radians(94.6)))
def dust(): # thin in the two swept fans, thicker where no blade comes, with streaks along the sweep. Rows run from the foot of the glass up
    W, H = 2048, 1024; Y, X = np.mgrid[0:H, 0:W].astype(np.float32); y, h = (.5 - X / W) * 1.5, Y / H * .86; n1, n2 = noise(2048, [6, 13, 29], 21)[:H], noise(2048, [90, 200, 420], 22)[:H]; film = .55 + .45 * n1; sw = np.zeros((H, W)); st = np.zeros((H, W))
    for (py, ph, r0, r1, a0, a1), k in zip(FANS, (31, 32)):
        r_, an = np.hypot(y - py, h - ph), np.arctan2(h - ph, py - y); m = smooth(r_, r0, r0 + .012) * smooth(-r_, -r1, -r1 + .010) * smooth(-an, -a1, -a1 + .02) * smooth(an, a0 - .02, a0); q = np.random.default_rng(k).random(900); q = np.convolve(q, np.ones(3) / 3, 'same'); s_ = np.interp(r_, np.linspace(0, .8, 900), q)
        sw = np.maximum(sw, m); st = np.maximum(st, m * np.clip(s_ - .62, 0, 1) * (.4 + n1)); st = np.maximum(st, .32 * np.exp(-((r_ - r1) / .004) ** 2) * (an > a0) * (an < a1) * n1); st = np.maximum(st, .20 * np.exp(-((an - a1) * r_ / .005) ** 2) * (r_ > r0) * (r_ < r1) * n1)
    g = np.random.default_rng(23); sp = np.zeros((H, W)); u = g.integers(0, H * W, 2600); sp.ravel()[u] = g.random(2600); sp = np.maximum(sp, np.maximum(np.roll(sp, 1, 0), np.roll(sp, 1, 1)) * .7)
    a = .030 * film * (1 - .72 * sw) + .055 * st + .10 * sp * (1 - .6 * sw) + .010 * n2 * (1 - .5 * sw); return np.clip(a * 1.7, 0, .30) / .30
def smudge(): # faint wiping arcs, a few finger marks and specks
    n = 512; Y, X = np.mgrid[0:n, 0:n] / n; g = np.random.default_rng(5); a = .25 * noise(n, [3, 7, 15], 6) * (.6 + .4 * np.sin(np.hypot(X + .3, Y + .9) * 260 + 5 * noise(n, [4, 9], 7)))
    for _ in range(15):
        cx, cy, t = g.random(), g.random(), g.random() * 6.28; u, v = (X - cx) * math.cos(t) + (Y - cy) * math.sin(t), -(X - cx) * math.sin(t) + (Y - cy) * math.cos(t); d = np.hypot(u / .030, v / (.020)); a = np.maximum(a, (.35 + .5 * g.random()) * smooth(-d, -1, -.6) * (.55 + .45 * np.sin(np.hypot(u + .02, v) * 1500)))
    u = g.integers(0, n * n, 260); a.ravel()[u] = np.maximum(a.ravel()[u], .5 + .5 * g.random(260)); return np.clip(a, 0, 1)
def save(name, px, alpha=False):
    h, w = px.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=alpha); q = np.ones((h, w, 4), np.float32); q[..., :px.shape[2] if px.ndim == 3 else 3] = px if px.ndim == 3 else px[..., None]; im.alpha_mode = 'CHANNEL_PACKED' if alpha else 'STRAIGHT'; im.pixels.foreach_set(q.ravel()); im.filepath_raw = os.path.join(OUT, name + '.png'); im.file_format = 'PNG'; im.save(); print(name, px.shape, 'mean', px.reshape(-1, px.shape[2] if px.ndim == 3 else 1).mean(0).round(3), 'most', px.max().round(3))
srgb = lambda l: np.where(l < .0031308, l * 12.92, 1.055 * np.maximum(l, 1e-9) ** (1 / 2.4) - .055)

bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
save('cabin_dust', dust()); save('cabin_smudge', smudge())
bpy.ops.import_scene.gltf(filepath=glb); O = bpy.data.objects
for o in list(O):
    if o.name.startswith(('Glass_', 'Wiper_')): bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'; pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices(); [setattr(d, 'use', d.type == 'METAL') for d in pr.devices]
sc.cycles.device = 'GPU'; sc.cycles.samples = 256; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 8; sc.cycles.time_limit = 40; sc.view_settings.view_transform = 'Raw'; sc.render.film_transparent = True; sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '16'
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
cam = O.new('Cam', bpy.data.cameras.new('Cam')); sc.collection.objects.link(cam); sc.camera = cam
def shoot(W, H):
    sc.render.resolution_x, sc.render.resolution_y = W, H; f = os.path.join(OUT, 'tmp.exr'); sc.render.filepath = f; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(f, check_existing=False); px = np.zeros(W * H * 4, np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im); os.remove(f); return px.reshape(H, W, 4)
# the inside mirror: seen from the driver's eye as the mirror folds it over, 0.63 m in front of the glass
c, eye, look = Vector((.405, 0, 1.305)), Vector((-.10, .36, 1.20)), Vector((-2.25, 0, -.04)).normalized(); D = (eye - c).length; facing = math.sqrt((1 + look.dot((eye - c).normalized())) / 2)
cam.data.sensor_fit = 'HORIZONTAL'; cam.location = c - look * D; cam.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = 2 * math.atan(.232 * facing / 2 / D); cam.data.clip_start = D + .02
cam.location.z -= .055  # the roof lining hangs 5 cm lower than in most cars and would cover the horizon, so the frame is drawn that much higher
for k in ('Mirror_C', 'MirrorHousing_C'): O[k].hide_render = True
px = shoot(1024, 256); px[..., :3] = srgb(np.clip(px[..., :3] * 4 / np.maximum(px[..., 3:], 1e-3), 0, 1)); save('cabin_mirror', px, True); print('mirror: degrees across', round(math.degrees(cam.data.angle), 1), 'facing', round(facing, 3)); sc.render.pixel_aspect_y = 1
# the dashboard from above
for o in O:
    if o.type == 'MESH' and o.name not in ('Dashboard', 'Body', 'InstrumentScreen', 'CentreScreen', 'DoorTrim'): o.hide_render = True
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 1.5; cam.data.clip_start = .01; cam.location = (.725, 0, 1.08); cam.rotation_euler = Matrix(((0, 1, 0), (-1, 0, 0), (0, 0, 1))).to_euler()  # picture right = car right, picture up = forwards
px = shoot(1024, 512); save('cabin_dash', srgb(np.clip(px[..., :3] * px[..., 3:] * 4, 0, 1)))
