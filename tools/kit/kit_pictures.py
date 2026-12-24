"""Pictures that sit behind the glass and on the sign bands, all our own: 16 rooms, 16 trades with their show windows, 2 passages, 32 sign bands with plain trade words (no names of firms).
Blender -b -t 4 -P kit_pictures.py -- <out folder>   (through the render lock)
A room is seen from as far in front of the window as the room is deep, so its back wall is half as large as the window: the shader counts on that."""
import bpy, sys, os, math, random
import numpy as np
OUT = sys.argv[sys.argv.index('--') + 1]; os.makedirs(OUT, exist_ok=True); N = 384
def lin(h): c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]; return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c]
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    s.cycles.device = 'GPU'; s.cycles.samples = 64; s.cycles.use_denoising = True; s.cycles.max_bounces = 8; s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGBA'; s.view_settings.view_transform = 'Standard'; w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1); return s
def mat(c, rough=.7, glow=0.):
    m = bpy.data.materials.new('m'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*lin(c), 1); b.inputs['Roughness'].default_value = rough
    if glow: b.inputs['Emission Color'].default_value = (*lin(c), 1); b.inputs['Emission Strength'].default_value = glow
    return m
def box(x, y, z, w, d, h, c, rough=.7, glow=0., turn=0.):
    """x middle, y nearest side (into the room), z bottom"""
    v = [(sx * w / 2, sy * d, sz * h) for sz in (0, 1) for sx, sy in ((-1, 0), (1, 0), (1, 1), (-1, 1))]; me = bpy.data.meshes.new('b'); me.from_pydata(v, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); me.materials.append(c if not isinstance(c, str) else mat(c, rough, glow)); o = bpy.data.objects.new('b', me); o.location = (x, y, z); o.rotation_euler[2] = turn; bpy.context.scene.collection.objects.link(o); return o
def shell(w, d, h, wall, floor, ceil='d8d4ca'):
    t = .1; box(0, d, 0, w + 1, t, h, wall); box(-w / 2 - t / 2, 0, 0, t, d, h, wall); box(w / 2 + t / 2, 0, 0, t, d, h, wall); box(0, 0, -t, w + 1, d, t, floor, .4); box(0, 0, h, w + 1, d, t, ceil)
def light(x, y, z, sx, sy, e, col=(1, 1, 1), rot=(0, 0, 0)): l = bpy.data.lights.new('l', 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y, l.energy, l.color = sx, sy, e, col; o = bpy.data.objects.new('l', l); o.location = (x, y, z); o.rotation_euler = rot; bpy.context.scene.collection.objects.link(o); o.visible_camera = False
def shoot(s, w, d, h, path):
    c = bpy.data.cameras.new('c'); c.sensor_fit = 'HORIZONTAL'; c.sensor_width = 36; c.lens = 36 * d / w; o = bpy.data.objects.new('c', c); o.location = (0, -d, h / 2); o.rotation_euler = (math.pi / 2, 0, 0); s.collection.objects.link(o); s.camera = o; c.clip_start = d * .98; s.render.resolution_x = N; s.render.resolution_y = N; s.render.pixel_aspect_y = h / w; s.render.pixel_aspect_x = 1
    if h / w < 1: s.render.pixel_aspect_x, s.render.pixel_aspect_y = w / h, 1
    s.render.filepath = path; bpy.ops.render.render(write_still=True)
def room(i):
    r = random.Random(i); s = clear(); w, d, h = 2.9, 4., 2.8; wall = r.choice(['c9b99a', 'b7c0b4', 'd6cfbf', 'c4a68c', 'aeb7bf', 'dcd7cb', 'b9a48e']); shell(w, d, h, wall, r.choice(['6b4a32', '8a6a48', '7d7468', '5a4030']))
    light(0, -.05, 1.5, 2.6, 2.4, 95, (.85, .93, 1), (math.pi / 2, 0, 0)); warm = i % 4 == 3
    k = i % 4; dark = r.choice(['4a3322', '6b5238', '3a3a3c', '8a7a62'])
    if k == 0:                                                      # sitting room
        box(-.5, 2.7, 0, 1.7, .8, .42, r.choice(['7a5a48', '5a6a72', '8a8478', '6a3a34'])); box(-.5, 3.35, .4, 1.7, .2, .45, '6e6256'); box(1.0, 3.4, 0, .8, .5, 2.0, dark); box(-.5, 3.96, 1.4, .9, .03, .6, r.choice(['a08a5a', '5a7a8a', '8a4a3a'])); box(.2, 1.7, 0, .9, .5, .4, dark); box(-1.2, 1.2, 0, .5, .5, .5, '7a8a6a')
    elif k == 1:                                                    # kitchen
        box(0, 3.4, 0, 2.6, .6, .9, 'cfcabb'); box(0, 3.65, 1.5, 2.6, .32, .75, r.choice(['b9b2a0', '8a6a4a', '9aa6a0'])); box(-1.0, 3.38, 0, .62, .62, 1.95, 'd9d9d5'); box(.3, 1.6, .72, 1.1, .7, .05, '8a6a48'); [box(.3 + a * .5, 1.65 + b * .55, 0, .05, .05, .72, '6a5238') for a in (-1, 1) for b in (0, 1)]
    elif k == 2:                                                    # bedroom, wardrobe
        box(-.4, 2., 0, 1.6, 1.9, .5, r.choice(['c9c2b0', '8a9aa8', 'a8785a'])); box(-.4, 3.85, .4, 1.7, .1, .7, dark); box(1.1, 3.2, 0, .65, .7, 2.2, dark); box(1.1, 1.0, 0, .6, .5, .8, dark); box(.95, 3.98, 1.5, .3, .02, .4, '5a4a3a')
    else:                                                           # shelves of books and a lamp
        for a in range(5):
            box(0, 3.6, .1 + a * .48, 2.5, .3, .03, dark); x = -1.2
            while x < 1.15: b = r.uniform(.03, .09); box(x + b / 2, 3.62, .13 + a * .48, b * .95, .2, r.uniform(.2, .36), r.choice(['7a3a2a', '3a4a5a', '8a7a4a', 'b8a888', '3a4a34', '5a3a4a'])); x += b
        box(.6, 1.6, 0, 1.2, .6, .74, dark); box(.9, 1.8, .74, .16, .16, .35, 'e8c88a', glow=3)
    o = box(0, 2, 2.45, .3, .3, .2, 'f0d8a8', glow=.35); shoot(s, w, d, h, f'{OUT}/room_{i:02}.png')
# 0 pharmacy 1 café 2 books, paper 3 optician 4 hairdresser 5 bakery 6 florist 7 grocer 8 tobacco, pawn shop 9 restaurant 10 clothes 11 butcher, cheese 12 laundry 13 shoes 14 ironmonger 15 wine
GOODS = [['e8e8e4', '7ab0a0', '4a8a6a', 'd8e8e0', 'a0c8d0'], ['c8a84a', '8a6a3a', '6a3a2a', 'b8b0a0', 'e8dcc8'], ['7a3a2a', '3a4a6a', '8a7a4a', 'b8a888', '3a5a44'], ['e8e8e8', '2a2a30', 'c8c8c8', '5a6a7a', 'a0b0c0'], ['2a2a2a', 'c8a0a8', 'e0d8d0', '8a5a6a', '9a9a9a'], ['b98a5a', 'c9a066', 'a06a3a', 'd8b888', '8a5a30'],
         ['a03a5a', 'd88a9a', '3a7a3a', 'e8d85a', '7a4a9a'], ['c23a2a', 'd9a23a', '3a6a9a', '4a8a4a', 'e8e2d2'], ['2a2a30', '8a8a90', 'c8a84a', '5a2a30', '3a4a6a'], ['902a2a', 'e8e2d2', '3a5a3a', 'c8b090', '7a5a3a'], ['3a4a6a', 'c8b8a0', '8a3a3a', '4a4a4c', 'd8d0c8'], ['a03a30', 'd8a898', 'e8d8a8', 'f0e8d8', '8a2a24'],
         ['e8e8f0', 'a8b8d0', 'd0d8e0', '6a8aa8', 'c8c0b8'], ['3a2a20', '8a5a3a', '1a1a1c', 'a03a3a', 'c8b8a0'], ['c86a2a', '6a7a8a', '3a3a3a', 'b8b0a0', '4a6a8a'], ['2a3a24', '5a1a24', '3a2a20', 'c8b070', '6a7a5a']]
WALLS = ['e4e8e4', 'c8a878', 'd8d2c4', 'e0e4e8', 'dcd4d0', 'e0cfa8', 'd8dcc8', 'd8d2c4', 'a89878', 'b88a6a', 'dcd8d2', 'e8e8e6', 'e4e8ec', 'c8bcae', 'b8b4aa', '8a6a50']
FLOORS = ['b8b4aa', '6a4a34', '7a5a3a', 'a8a8a6', '5a5a5c', '9a8468', '8a8478', '9a9488', '4a3626', '6a3a2a', '8a6a4a', 'b0b0ac', 'a8a8a4', '6a5a4a', '6a6864', '4a3020']
SHELF = ['f0f0ec', '6a4a30', '7a5436', 'e8e8ea', 'd8d8d4', 'a87a4a', '6a7a5a', 'd8d8d4', '5a4028', '5a3424', 'd0c8bc', 'e8e8e8', 'e0e0dc', '8a6a4c', '6a6e70', '4a3020']
def calm(c, k): v = [int(c[a:a + 2], 16) for a in (0, 2, 4)]; m = sum(v) / 3; return ''.join(f'{int((x * (1 - k) + (m * .6 + 40) * k)):02x}' for x in v)
def shop(i):
    r = random.Random(50 + i); s = clear(); w, d, h = 3.1, 4.5, 3.1; shell(w, d, h, WALLS[i], FLOORS[i], 'e8e6e0'); C = GOODS[i]; pal = [mat(calm(c, k), .5) for c in C for k in (.1, .3, .5)]; shelf = mat(SHELF[i]); dark = mat('2a2624')
    if i in (1, 9, 15): [box(x, y, h - .75, .22, .22, .16, 'ffdca0', glow=14) for x in (-.8, .1, .95) for y in (1.2, 2.8)]; light(0, 2.2, h - .1, 2.6, 3.6, 80, (1, .82, .6))
    else: [box(x, y, h - .06, .16, 1.1, .05, 'fff4e0', glow=9) for x in (-.8, .8) for y in (1., 2.6)]; light(0, 2.2, h - .1, 2.6, 3.6, 125, (1, .96, .9))
    light(0, -.05, 1.6, 2.8, 2.6, 30, (.85, .93, 1), (math.pi / 2, 0, 0))
    def rack(y0, z0, n, step, lo, hi, wide=(.06, .22), back=True, skip=0.):
        for a in range(n):
            z = z0 + a * step; box(0, y0, z, 2.9, .36, .03, shelf); x = -1.4
            while x < 1.35:
                b = r.uniform(*wide)
                if r.random() > skip: box(x + b / 2, y0 + .02, z + .03, b * .92, .25, r.uniform(lo, hi), r.choice(pal))
                x += b * 1.03
    def sides(n, z0, step, lo, hi, which=(-1, 1), wide=(.08, .26)):
        for sx in which:
            for a in range(n):
                z = z0 + a * step; box(sx * 1.49, .3, z, .1, 4.0, .03, shelf); y = .35
                while y < 4.1: b = r.uniform(*wide); box(sx * 1.50, y, z + .03, .08, b * .92, r.uniform(lo, hi), r.choice(pal)); y += b * 1.03
    def table(x, y, q=.7, chairs=True):
        box(x, y, .72, q, q, .04, shelf); box(x, y + q / 2, 0, .07, .07, .72, dark)
        if chairs: [box(x + a * (q / 2 + .25), y + .12, 0, .38, .4, .45, dark) or box(x + a * (q / 2 + .42), y + .12, .45, .05, .4, .45, dark) for a in (-1, 1)]
        box(x + .1, y + .2, .76, .1, .1, .14, r.choice(pal))
    def counter(x, y, wide, glass=False, high=1.): box(x, y, 0, wide, .6, high, shelf); box(x, y - .03, high, wide + .08, .66, .04, 'c8c0b0'); [box(x - wide / 2 + .12 + a * .2, y - .02, .5, .15, .03, .22, r.choice(pal)) for a in range(int(wide / .2)) if glass]; box(x + wide * .3, y + .15, high + .04, .34, .25, .3, dark)
    if i in (0, 2, 7, 8, 14, 15): rack(d - .4, .25, 5, .5, .14, .4, (.03, .08) if i in (2,) else (.07, .11) if i == 15 else (.06, .2)); sides(4, .3, .55, .15, .42)
    if i in (0, 8, 3): counter(.3, 2.6, 1.7, i != 8)
    if i in (7, 2, 14): [box(x, y, 0, .6, 1.2, 1.1, shelf) or [box(x + r.uniform(-.24, .24), y + r.uniform(0, 1.1), 1.1, .13, .13, r.uniform(.1, .28), r.choice(pal)) for _ in range(12)] for x, y in ((-.55, 1.2), (.6, 2.1))]
    if i == 15: [table(x, y, .5) for x, y in ((-.7, 1.4), (.7, 2.2))]
    if i == 1: rack(d - .4, 1.3, 3, .42, .1, .3); counter(.2, 3.0, 2.3, True, 1.1); [table(x, y, .6) for x, y in ((-.75, .9), (.75, 1.5))]; box(-1.52, .6, 1.2, .03, 1.2, .9, '3a3a38'); box(.9, 3.1, 1.14, .5, .4, .45, '9a9a9c')
    if i == 9: [table(x, y, .7) for x, y in ((-.8, .7), (.75, 1.2), (-.7, 2.3), (.8, 2.9))]; box(0, d - .05, 1.2, 1.6, .03, .9, '5a4a34'); [box(-1.53, y, 1.3, .03, .6, .7, r.choice(pal)) for y in (.8, 1.9, 3.0)]; counter(.0, 3.7, 1.8, False, 1.1)
    if i == 3: [box(sx * 1.5, .5 + a * .5, .8 + z * .28, .06, .34, .07, '3a3a40') for sx in (-1, 1) for a in range(7) for z in range(5)]; [box(-1.25 + a * .5, d - .08, 1. + z * .3, .32, .05, .08, '3a3a40') for a in range(6) for z in range(5)]; box(-.8, 1.2, 0, .5, .5, .75, shelf); box(-.8, 1.4, .75, .3, .03, .4, 'c8d8e0')
    if i == 4: [box(sx * 1.52, .5 + a * 1.2, .8, .03, .8, 1.3, 'b8c8d0', .05) or box(sx * 1.4, .5 + a * 1.2, .72, .3, .9, .05, shelf) or box(sx * .85, .65 + a * 1.2, 0, .55, .55, .55, dark) or box(sx * .6, .65 + a * 1.2, .55, .12, .55, .55, dark) for sx in (-1, 1) for a in range(3)]; rack(d - .4, 1.0, 3, .45, .12, .3, skip=.2); counter(0, 3.6, 1.2)
    if i == 5: [box(0, d - .3, .9 + a * .42, 2.8, .3, .03, shelf) or [box(-1.25 + b * .28, d - .34, .93 + a * .42, .24, .28, r.uniform(.1, .17), r.choice(pal)) for b in range(10)] for a in range(4)]; counter(0, 2.6, 2.4, True, 1.15); [box(-1. + b * .22, 2.6, 1.2, .16, .3, .09, r.choice(pal)) for b in range(8)]
    if i == 6:
        for _ in range(26): x, y, z = r.uniform(-1.3, 1.3), r.uniform(.6, 4.), r.choice((0, 0, .5)); q = r.uniform(.12, .2); box(x, y, z, q * 1.4, q * 1.4, .3, '6a6e6a'); [box(x + r.uniform(-.16, .16), y + r.uniform(-.14, .14), z + .3, .05, .05, r.uniform(.15, .5), '4a6a34', turn=r.random() * 3) for _ in range(9)]; c = r.choice(pal); [box(x + r.uniform(-.18, .18), y + r.uniform(-.16, .1), z + r.uniform(.5, .8), .07, .07, .06, c, turn=r.random()) for _ in range(9)]
        rack(d - .4, .9, 3, .6, .2, .45)
    if i in (10, 12): [[box(sx * 1.25, .5 + a * .07, .55 if i == 10 else .9, .45, .05, r.uniform(.8, 1.0), r.choice(pal)) for a in range(46) if r.random() > .12] and box(sx * 1.25, .4, 1.62 if i == 10 else 1.95, .03, 3.4, .03, dark) for sx in (-1, 1)]; rack(d - .4, .4, 4, .5, .08, .16, (.25, .34))
    if i == 10: box(0, 1.7, 0, .9, 1.2, .8, shelf); [box(-.3 + a * .3, 1.8 + b * .4, .8, .26, .34, r.uniform(.05, .2), r.choice(pal)) for a in range(3) for b in range(3)]
    if i == 12: counter(.0, 2.4, 1.8); [box(-1. + a * .7, d - .5, 0, .62, .5, .95, 'e8e8e8') or box(-1. + a * .7, d - .52, .3, .34, .02, .34, '3a4450') for a in range(4)]
    if i == 11: counter(0, 2.3, 2.7, True, 1.15); [box(-1.2 + a * .2, d - .35, 1.7, .11, .2, r.uniform(.35, .75), r.choice(pal[:9])) for a in range(13)]; rack(d - .4, 2.5, 1, .4, .1, .2); [box(-1.2 + b * .24, 2.3, 1.2, .2, .4, .1, r.choice(pal)) for b in range(10)]
    if i == 13: [[box(sx * 1.49, .3, .4 + z * .36, .14, 4., .03, shelf)] + [box(sx * 1.46, .4 + a * .28, .43 + z * .36, .1, .22, .11, r.choice(pal)) for a in range(14)] for sx in (-1, 1) for z in range(6)]; [box(0, d - .3, .4 + z * .36, 2.8, .3, .03, shelf) or [box(-1.25 + a * .28, d - .3, .43 + z * .36, .2, .2, .12, r.choice(pal)) for a in range(10)] for z in range(6)]; box(0, 1.9, 0, .6, 1.4, .42, '8a4a3a')
    shoot(s, w, d, h, f'{OUT}/shop_{i:02}.png')
def passage(i):
    """What one sees through an open gate: a vaulted passage and the yard in daylight behind it."""
    r = random.Random(200 + i); s = clear(); w, d, h = 3.4, 9., 3.9; box(-w / 2 - .05, 0, 0, .1, 5.5, h, 'a89878'); box(w / 2 + .05, 0, 0, .1, 5.5, h, 'a89878'); box(0, 0, -.1, 8, d, .1, '6a655c'); box(0, 0, h - .3, w, 5.5, .1, 'b8ad98'); box(0, d, 0, 9, .2, 9, ('c9a878', 'b8b0a0')[i]); light(0, 7, 8, 6, 3, 1500, (.95, .97, 1)); light(0, -.3, 2, 3, 3, 60, (.85, .93, 1), (math.pi / 2, 0, 0))
    for a in range(3): box(-1.3 + a * 1.3, d - .03, 1.2, .6, .04, 1.5, '39444a'); box(-1.3 + a * 1.3, d - .05, 2.75, .8, .06, .08, 'd8cdb0')
    for _ in range(5): x, y = r.uniform(-1.5, 1.5), r.uniform(6.2, 8.4); box(x, y, 0, .4, .4, .4, '9a5a3c'); [box(x + r.uniform(-.3, .3), y + r.uniform(-.3, .3), .35 + r.random() * .8, .16, .1, .12, '46602c', turn=r.random() * 3) for _ in range(26)]
    box(-1.62, 1.2, 1.1, .05, 1.0, .7, 'b8b8b4'); box(1.55, 6.2, 0, .1, 1.7, 1., '3a5a7a'); shoot(s, w, d, h, f'{OUT}/pass_{i:02}.png')
def display(i):
    """What stands in the shop window, by itself with nothing behind it."""
    r = random.Random(90 + i); s = clear(); s.render.film_transparent = True; w, d, h = 3.1, 9., 3.1; C = GOODS[i]; pal = [mat(calm(c, k), .45) for c in C for k in (.1, .4)]; light(0, -.6, 2.9, 2.8, 1., 90, (1, .95, .87), (.5, 0, 0)); light(0, -2.5, 1.5, 4, 3, 60, (.85, .93, 1), (math.pi / 2, 0, 0)); T = box(0, .0, .36, 3.4, .5, .05, 'cfc8b8')
    def round_(x, y, z, rad, high, m, top=1., n=20):
        v = [(rad * q * math.cos(6.2832 * a / n), rad * q * math.sin(6.2832 * a / n), t) for t, q in ((0, .92), (high * .7, 1), (high, top)) for a in range(n)]; f = [(k * n + a, k * n + (a + 1) % n, (k + 1) * n + (a + 1) % n, (k + 1) * n + a) for k in range(2) for a in range(n)] + [tuple(range(2 * n, 3 * n))]; me = bpy.data.meshes.new('r'); me.from_pydata(v, [], f); me.materials.append(m); o = bpy.data.objects.new('r', me); o.location = (x, y, z); s.collection.objects.link(o)
    x = -1.45
    while x < 1.45:
        k = r.random(); y = r.uniform(.08, .32); m = r.choice(pal); z = .41
        if i in (10, 10) and k < .6:                                 # a dressed bust on a stand
            round_(x + .2, y, z, .03, .55, pal[0]); round_(x + .2, y, z + .5, .19, .62, m, .55); round_(x + .2, y, z + 1.12, .055, .1, m); x += .5
        elif i == 6 and k < .8:                                    # plants
            round_(x + .13, y, z, .11, .22, m, 1.08); [box(x + .13 + r.uniform(-.13, .13), y + r.uniform(-.1, .1), z + .2, .05, .05, r.uniform(.12, .55), '4a6a34', turn=r.random() * 3) for _ in range(14)]; [round_(x + .13 + r.uniform(-.14, .14), y - .05, z + r.uniform(.4, .8), .035, .05, r.choice(pal)) for _ in range(6)]; x += .36
        elif i in (1, 4, 9, 12) and k < .75: x += .5
        elif k < .35: q = r.uniform(.04, .08); [round_(x + q + a * q * 2.2, y, z, q, r.uniform(.2, .34), m, .4) for a in range(3)]; x += q * 7
        elif k < .6: b = r.uniform(.14, .3); [box(x + b / 2, y, z + a * .11, b * (1 - a * .12), .16, .1, r.choice(pal)) for a in range(r.randint(1, 4))]; x += b + .04
        elif k < .75: box(x + .16, .3, z, .3, .02, .42, 'e6e2d6'); box(x + .16, .29, z + .2, .22, .01, .15, m); x += .36
        else: x += r.uniform(.1, .35)
    for a in range(r.randint(1, 3)): box(r.uniform(-1.3, 1.3), .02, r.uniform(1.2, 1.9), r.uniform(.2, .42), .005, r.uniform(.28, .55), r.choice(['e8e4d8', 'd8d4c4', 'c9b78a']))      # notes stuck to the glass
    shoot(s, w, d, h, f'{OUT}/show_{i:02}.png')
WORDS = [('FARMACIE', 0), ('COFETĂRIE', 1), ('LIBRĂRIE', 2), ('OPTICĂ MEDICALĂ', 0), ('FRIZERIE · COAFOR', 3), ('COVRIGI CALZI', 4), ('FLORI', 5), ('MAGAZIN MIXT', 1), ('CASĂ DE AMANET', 6), ('PIZZERIE', 4), ('CROITORIE', 2), ('MEZELURI · BRÂNZETURI', 7), ('CURĂȚĂTORIE', 0), ('CAFENEA', 3), ('PAPETĂRIE · COPIATOR', 6), ('ÎNCĂLȚĂMINTE', 7),
         ('FARMACIA', 8), ('PANIFICIO', 9), ('TABACCHI', 10), ('FERRAMENTA', 11), ('CARTOLERIA', 12), ('PARRUCCHIERE', 13), ('OTTICA', 8), ('BAR · CAFFÈ', 14), ('GELATERIA', 9), ('PIZZERIA', 15), ('LAVANDERIA', 12), ('MACELLERIA', 15), ('LIBRERIA', 11), ('FIORAIO', 13), ('ENOTECA', 14), ('CALZATURE', 10)]
LOOKS = [('e9ede8', '1f7a48'), ('7a2f2a', 'f3e3c0'), ('24382f', 'd9c48a'), ('1e1e20', 'e8e6e2'), ('b5371f', 'fff0d0'), ('ecdfe4', 'a0325a'), ('d8b13a', '1c1a18'), ('27406b', 'f0eee6'), ('dfe6e0', '2a7a4a'), ('e6d8b8', '6a3a22'), ('1b3556', 'f4f4f0'), ('5a5248', 'efe6d2'), ('cfd6d8', '2a4a66'), ('2b2a2c', 'c9b27a'), ('4a1f22', 'e9d6ae'), ('8f2b22', 'f7efe0')]
FONTS = ['/System/Library/Fonts/Supplemental/' + f for f in ('Futura.ttc', 'GillSans.ttc', 'Bodoni 72.ttc', 'Rockwell.ttc', 'Arial Narrow Bold.ttf', 'Georgia Bold.ttf', 'Copperplate.ttc', 'Trebuchet MS Bold.ttf')]
def signs():
    s = clear(); s.cycles.samples = 24; s.cycles.use_denoising = False; F = [bpy.data.fonts.load(f) for f in FONTS if os.path.exists(f)]; r = random.Random(3)
    for i, (t, k) in enumerate(WORDS):
        x, y = (i % 2) * 5., -(i // 2) * 1.; bg, fg = LOOKS[k]
        def plane(cx, cy, w, h, c, z=0.): me = bpy.data.meshes.new('p'); me.from_pydata([(cx - w / 2, cy - h / 2, z), (cx + w / 2, cy - h / 2, z), (cx + w / 2, cy + h / 2, z), (cx - w / 2, cy + h / 2, z)], [], [(0, 1, 2, 3)]); me.materials.append(flat(c)); o = bpy.data.objects.new('p', me); s.collection.objects.link(o)
        def flat(c): m = bpy.data.materials.new('f'); m.use_nodes = True; n = m.node_tree; n.nodes.clear(); e = n.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (*lin(c), 1); o = n.nodes.new('ShaderNodeOutputMaterial'); n.links.new(e.outputs[0], o.inputs[0]); return m
        plane(x + 2.5, y - .5, 5, 1, bg); q = bpy.data.curves.new('t', 'FONT'); q.body = t; q.align_x = 'CENTER'; q.align_y = 'CENTER'; q.size = .62; q.space_character = 1.12
        if F: q.font = F[(i * 5 + i // 8) % len(F)]
        o = bpy.data.objects.new('t', q); o.location = (x + 2.5, y - .5, .01); s.collection.objects.link(o); q.materials.append(flat(fg)); bpy.context.view_layer.update(); w = o.dimensions.x
        if w > 4.3: o.scale = (4.3 / w,) * 3
        if i % 3 == 0: [plane(x + 2.5, y - .5 + a * .42, 4.8, .025, fg, .005) for a in (-1, 1)]
    c = bpy.data.cameras.new('c'); c.type = 'ORTHO'; c.ortho_scale = 16.; o = bpy.data.objects.new('c', c); o.location = (5, -8, 5); s.collection.objects.link(o); s.camera = o; s.render.resolution_x, s.render.resolution_y = 1280, 2048; s.render.filepath = f'{OUT}/kit_signs.png'; bpy.ops.render.render(write_still=True)
def sheet(names, cols, path):
    im = [bpy.data.images.load(f'{OUT}/{n}.png') for n in names]; rows = -(-len(im) // cols); W = np.zeros((rows * N, cols * N, 4), np.float32)
    for i, m in enumerate(im): a = np.empty(N * N * 4, np.float32); m.pixels.foreach_get(a); W[(rows - 1 - i // cols) * N:(rows - i // cols) * N, i % cols * N:(i % cols + 1) * N] = a.reshape(N, N, 4)
    o = bpy.data.images.new('sheet', cols * N, rows * N, alpha=True); o.pixels.foreach_set(W.ravel()); o.filepath_raw = path; o.file_format = 'PNG'; o.save(); [os.remove(f'{OUT}/{n}.png') for n in names]
for i in range(16): room(i)
sheet([f'room_{i:02}' for i in range(16)], 4, f'{OUT}/kit_rooms.png')
for i in range(16): shop(i)
sheet([f'shop_{i:02}' for i in range(16)], 4, f'{OUT}/kit_shops.png')
for i in range(16): display(i)
sheet([f'show_{i:02}' for i in range(16)], 4, f'{OUT}/kit_windows.png')
for i in range(2): passage(i)
sheet([f'pass_{i:02}' for i in range(2)], 2, f'{OUT}/kit_passage.png')
if 'signs' in sys.argv: signs(); print('PICTURES DONE')
