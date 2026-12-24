"""Puts pieces together in Blender and takes pictures.
Blender -b -t 4 -P kit_scene.py -- '<json>'      (through the render lock)
 {"kit": folder with kit.glb and kit_mask.png, "tex": folder with the kit's pictures, "assets": import/assets, "street": file made by tests/street, "city": "bucuresti" | "milano", "seed": 1,
  "views": [{"out": png, "eye": [x, y, z], "target": [x, y, z], "lens": mm}], "res": [w, h], "samples": n, "sun": [bearing, height], "context": true}
 or {"parts": ["b_mod_win", ...], ...}: a row of single pieces to check."""
import bpy, sys, os, json, math, random, time
sys.dont_write_bytecode = True
import numpy as np
from mathutils import Vector
J = json.loads(sys.argv[sys.argv.index('--') + 1]); KIT, TEX = J['kit'], J['tex']; MIL = J.get('city') == 'milano'; T0 = time.time()
def lin(h): c = [(h >> k & 255) / 255 for k in (16, 8, 0)] if isinstance(h, int) else [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]; return tuple(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c)
FRAMES = [lin(c) for c in ('dcdcd6', 'c9c4b4', '6b4a31', '2c2b2a', '9b9fa0', '7a4433')]
SHUTTERS = [lin(c) for c in ('3c5442', '6b4a35', '77797a', 'cdc3a8', 'dad9d3', '2a3a31')]
FABRICS = [lin(c) for c in ('7a2f28', '2f5a43', 'c9b48c', '3a4f6b', 'a8622e', 'b9b3a4', '5f6b4a', '8c8a84')]
STONE, CONCRETE, WHITEP = (.46, .42, .34), (.33, .315, .285), (.62, .60, .55)
BASES = [None, (.42, .38, .30), (.045, .043, .042), (.25, .235, .215), (.44, .37, .28)]

bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; LINK = sc.collection.objects.link
IM = {}
def pic(name, data=False, folder=None):
    if name not in IM: IM[name] = bpy.data.images.load(os.path.join(folder or TEX, name)); IM[name].colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    return IM[name]

class Net:
    """Small helper to write shader sums as code. Values are sockets or numbers."""
    def __init__(s, m): m.use_nodes = True; s.t = m.node_tree; s.t.nodes.clear(); s.L = s.t.links
    def n(s, kind, **k):
        x = s.t.nodes.new('ShaderNode' + kind)
        for a, b in k.items(): setattr(x, a, b)
        return x
    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.L.new(v, sock)
        elif v is not None: sock.default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 and sock.type == 'RGBA' else v
    def m(s, op, a, b=None, c=None, clamp=False):
        x = s.n('Math', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)): s.put(x.inputs[i], v) if v is not None else None
        return x.outputs[0]
    def add(s, a, b): return s.m('ADD', a, b)
    def mul(s, a, b): return s.m('MULTIPLY', a, b)
    def sub(s, a, b): return s.m('SUBTRACT', a, b)
    def step(s, x, a, b): q = s.n('MapRange', interpolation_type='SMOOTHSTEP'); s.put(q.inputs['Value'], x); s.put(q.inputs['From Min'], a); s.put(q.inputs['From Max'], b); return q.outputs['Result']
    def mix(s, f, a, b, how='MIX'): q = s.n('Mix', data_type='RGBA', blend_type=how, clamp_factor=True); s.put(q.inputs[0], f); s.put(q.inputs[6], a); s.put(q.inputs[7], b); return q.outputs[2]
    def scale(s, col, f): q = s.n('Mix', data_type='RGBA', blend_type='MULTIPLY'); q.inputs[0].default_value = 1; s.put(q.inputs[6], col); c = s.n('CombineColor'); [s.put(i, f) for i in c.inputs[:3]]; s.L.new(c.outputs[0], q.inputs[7]); return q.outputs[2]
    def attr(s, name, where='OBJECT'): q = s.n('Attribute', attribute_name=name, attribute_type=where); return q
    def img(s, name, vec, data=False, box=True, folder=None, clip=False): q = s.n('TexImage', image=pic(name, data, folder)); q.projection = 'BOX' if box else 'FLAT'; q.projection_blend = .1 if box else 0; q.extension = 'CLIP' if clip else 'REPEAT'; s.L.new(vec, q.inputs[0]); return q
    def split(s, v): q = s.n('SeparateXYZ'); s.L.new(v, q.inputs[0]); return q.outputs
    def rgb(s, c): q = s.n('SeparateColor'); s.L.new(c, q.inputs[0]); return q.outputs
    def vec(s, x, y, z): q = s.n('CombineXYZ'); [s.put(i, v) for i, v in zip(q.inputs, (x, y, z))]; return q.outputs[0]
    def dot(s, a, b): q = s.n('VectorMath', operation='DOT_PRODUCT'); s.put(q.inputs[0], a); s.put(q.inputs[1], b); return q.outputs['Value']
    def space(s, v, a, b): q = s.n('VectorTransform', vector_type='VECTOR', convert_from=a, convert_to=b); s.put(q.inputs[0], v); w = s.n('VectorMath', operation='NORMALIZE'); s.L.new(q.outputs[0], w.inputs[0]); return w.outputs[0]
    def on_wall(s):
        """Metres along the wall, through it and up: the same count from bay to bay, so no surface starts again at a joint."""
        g = s.n('NewGeometry'); p = g.outputs['Position']; return s.vec(s.dot(p, s.space((1, 0, 0), 'OBJECT', 'WORLD')), s.dot(p, s.space((0, 1, 0), 'OBJECT', 'WORLD')), s.split(p)[2])
    def zoom(s, v, tile, off=(0, 0, 0)): q = s.n('Mapping'); s.L.new(v, q.inputs[0]); q.inputs['Scale'].default_value = (1 / tile,) * 3; q.inputs['Location'].default_value = off; return q.outputs[0]
    def out(s, colour, rough, height=None, reach=.004, metal=0., spec=.35, emit=None, strength=1.):
        b = s.n('BsdfPrincipled'); s.put(b.inputs['Base Color'], colour); s.put(b.inputs['Roughness'], rough); s.put(b.inputs['Metallic'], metal); b.inputs['Specular IOR Level'].default_value = spec
        if height is not None: q = s.n('Bump'); q.inputs['Distance'].default_value = reach; q.inputs['Strength'].default_value = 1.; s.L.new(height, q.inputs['Height']); s.L.new(q.outputs[0], b.inputs['Normal'])
        if emit is not None: s.put(b.inputs['Emission Color'], emit); s.put(b.inputs['Emission Strength'], strength)
        o = s.n('OutputMaterial'); s.L.new(b.outputs[0], o.inputs[0]); return b
SURF = json.load(open(os.path.join(TEX, 'kit_surfaces.json')))
def detail(s, name, v, two=True, off=(0, 0, 0)):
    """Detail colour (1 = mean), height, roughness of one surface, seen at two sizes so that it does not repeat."""
    t = SURF[name]['tile']; a = s.img(f'kit_{name}_color.png', s.zoom(v, t, off)); h = s.rgb(s.img(f'kit_{name}_hr.png', s.zoom(v, t, off), True).outputs[0]); c = s.scale(a.outputs[0], 2.5)
    if two: b = s.img(f'kit_{name}_color.png', s.zoom(v, t * 2.63, (.37, .11, .53))); c = s.mix(.5, c, s.scale(b.outputs[0], 2.5))
    return c, h[0], h[1]
def facade(m, kind):
    """Wall, trim and base: scan, house colour, blotches, rain marks, dirt from the mask picture, broken render."""
    s = Net(m); v = s.on_wall(); uv = s.n('UVMap', uv_map='UVMap.001').outputs[0]; mk = s.rgb(s.img('kit_mask.png', uv, True, False, KIT).outputs[0]); wall = s.attr('wall').outputs['Color']; wear = s.attr('wear').outputs['Fac']; w = s.rgb(s.img('kit_weather.png', s.zoom(v, 11.), True).outputs[0]); w2 = s.rgb(s.img('kit_weather.png', s.zoom(v, 3.1, (.2, .7, .4)), True).outputs[0])
    if kind == 'KitWall':
        idx = s.attr('surface').outputs['Fac']; col = None
        for i, (name, two) in enumerate((('smooth', True), ('coarse', True), ('panel', True), ('clinker', False), ('mosaic', False), ('stone', False))):
            c, h, r = detail(s, name, v, two); on = s.m('COMPARE', idx, float(i), .5)
            col, hh, rr = (c, h, r) if col is None else (s.mix(on, col, c), s.add(s.mul(hh, s.sub(1., on)), s.mul(h, on)), s.add(s.mul(rr, s.sub(1., on)), s.mul(r, on)))
        base = s.mix(1., wall, col, 'MULTIPLY')
    elif kind == 'KitTrim': c, hh, rr = detail(s, 'smooth', v); base = s.mix(1., s.attr('trim').outputs['Color'], c, 'MULTIPLY')
    else: c, hh, rr = detail(s, 'stone', v, False); c2, h2, r2 = detail(s, 'coarse', v); on = s.attr('cement').outputs['Fac']; hh = s.add(s.mul(hh, s.sub(1., on)), s.mul(h2, on)); rr = s.add(s.mul(s.mul(rr, s.attr('gloss').outputs['Fac']), s.sub(1., on)), s.mul(r2, on)); base = s.mix(1., s.attr('base').outputs['Color'], s.mix(on, c, c2), 'MULTIPLY')
    blotch = s.add(1., s.mul(s.sub(w[0], .5), s.add(.16, s.mul(wear, .75)))); base = s.scale(base, blotch); base = s.scale(base, s.add(1., s.mul(s.sub(w2[1], .5), s.add(.08, s.mul(wear, .4)))))
    faded = s.mix(s.mul(s.mul(w2[0], wear), .55), base, s.scale(s.mix(.5, base, (.46, .44, .40)), 1.08)); base = faded
    rain = s.mul(s.step(s.add(w[2], s.mul(s.sub(w[1], .5), .8)), .55, .95), s.mul(wear, .28))
    soot = s.m('ADD', s.mul(mk[1], s.add(.16, s.mul(wear, .95))), rain, clamp=True); soot = s.m('MINIMUM', soot, .86); dirt = s.scale(s.mix(.6, base, (.2, .175, .15)), .42); col = s.mix(soot, base, dirt)
    damp = s.scale(col, s.sub(1., s.mul(s.sub(1., mk[0]), .42)))                      # corners
    if kind != 'KitBase':
        region = s.step(s.add(w[0], s.mul(s.sub(w[1], .5), .35)), .50, .74); edge = s.sub(1.13, s.mul(s.mul(wear, .52), s.add(.25, s.mul(region, .75)))); harm = s.add(s.mul(mk[2], .72), s.mul(s.sub(w2[1], .5), .38)); harm = s.add(harm, s.mul(s.sub(w2[0], .5), .5)); harm = s.add(harm, .16)
        gone = s.step(harm, edge, s.add(edge, .018)); soft = s.m('LESS_THAN', s.attr('surface').outputs['Fac'], 1.5) if kind == 'KitWall' else 1.; gone = s.mul(gone, soft); b, bh, br = detail(s, 'bare', v); col = s.mix(gone, damp, s.mix(1., b, (.235, .215, .19), 'MULTIPLY')); hh = s.sub(s.add(s.mul(hh, .5), .5), s.mul(gone, s.add(.45, s.mul(bh, .3)))); rough = s.add(s.mul(rr, .35), .6)
    else: col = damp; rough = rr
    s.out(col, s.m('MAXIMUM', rough, soot), hh, .006)
def painted(m):
    s = Net(m); c = s.attr('Color', 'GEOMETRY'); a = c.outputs['Alpha']; col = c.outputs['Color']; v = s.on_wall(); wear = s.attr('wear').outputs['Fac']; w = s.rgb(s.img('kit_weather.png', s.zoom(v, 2.3), True).outputs[0]); w2 = s.rgb(s.img('kit_weather.png', s.zoom(v, .55, (.3, .3, .1)), True).outputs[0]); base = col
    for at, name in ((.75, 'frame'), (.5, 'shutter'), (.25, 'fabric')): base = s.mix(s.m('COMPARE', a, at, .1), base, s.mix(1., col, s.attr(name).outputs['Color'], 'MULTIPLY'))
    base = s.scale(base, s.add(1., s.mul(s.sub(w[1], .5), s.add(.25, s.mul(wear, .8))))); chip = s.mul(s.step(s.add(w2[1], s.mul(s.sub(w[0], .5), .5)), s.sub(1.02, s.mul(wear, .32)), s.sub(1.06, s.mul(wear, .32))), s.m('GREATER_THAN', a, .4)); base = s.mix(s.mul(chip, .8), base, (.14, .11, .085)); base = s.mix(s.mul(s.step(w[2], .4, 1.), s.mul(wear, .45)), base, s.scale(base, .45)); s.out(base, s.add(.38, s.mul(w[1], .35)), None, spec=.4)
def window(m, shop):
    """A pane that shows a painted room: the look goes from the window plane (0..1, 0..1) into a box, the point it meets is looked up in the picture taken from in front."""
    s = Net(m); uv = s.split(s.n('UVMap', uv_map='UVMap').outputs[0]); px, py = uv[0], uv[1]; g = s.n('NewGeometry'); d = s.n('VectorTransform', vector_type='VECTOR', convert_from='WORLD', convert_to='OBJECT'); s.L.new(g.outputs['Incoming'], d.inputs[0]); D = s.split(d.outputs[0]); W, H, Z = (3.0, 3.1, 4.4) if shop else (2.8, 2.75, 3.6)
    dx, dy, dz = s.mul(D[0], -1 / W), s.mul(D[2], -1 / H), s.m('MAXIMUM', s.mul(D[1], -1 / Z), 1e-4)       # into the room is +y of the piece
    def wallhit(p, q): f = s.m('GREATER_THAN', q, 0.); sgn = s.m('MAXIMUM', s.m('ABSOLUTE', q), 1e-5); return s.m('DIVIDE', s.add(s.mul(f, s.sub(1., p)), s.mul(s.sub(1., f), p)), sgn)
    t = s.m('MINIMUM', s.m('MINIMUM', wallhit(px, dx), wallhit(py, dy)), s.m('DIVIDE', 1., dz)); t = s.m('MAXIMUM', t, 0.); z = s.m('MINIMUM', s.mul(t, dz), 1.); k = s.m('DIVIDE', 1., s.add(1., z)); near = lambda p, q: s.add(.5, s.mul(s.sub(s.add(p, s.mul(q, t)), .5), k)); X, Y = near(px, dx), near(py, dy); X, Y = (s.m('MAXIMUM', s.m('MINIMUM', q, .994), .006) for q in (X, Y))
    room = s.attr('room').outputs['Fac']; cols, rows = (4, 2) if shop else (4, 4); i = s.m('MODULO', room, float(cols * rows)); cx = s.m('MODULO', i, float(cols)); cy = s.m('FLOOR', s.m('DIVIDE', i, float(cols)))
    at = s.vec(s.m('DIVIDE', s.add(cx, X), float(cols)), s.m('DIVIDE', s.add(s.sub(float(rows - 1), cy), Y), float(rows)), 0.); inside = s.img('kit_shops.png' if shop else 'kit_rooms.png', at, False, False).outputs[0]
    fres = s.n('Fresnel'); fres.inputs[0].default_value = 1.55; gl = s.n('BsdfGlossy'); gl.inputs['Roughness'].default_value = .015; gl.inputs['Color'].default_value = (.95, .97, .97, 1); w = s.n('TexNoise'); w.inputs['Scale'].default_value = .9; s.L.new(g.outputs['Position'], w.inputs['Vector']); b = s.n('Bump'); b.inputs['Distance'].default_value = .012; b.inputs['Strength'].default_value = .35; s.L.new(w.outputs[0], b.inputs['Height']); s.L.new(b.outputs[0], gl.inputs['Normal']); em = s.n('Emission'); s.L.new(inside, em.inputs[0]); em.inputs[1].default_value = J.get('shoplight', .30) if shop else J.get('roomlight', .34); body = em.outputs[0]
    if not shop:
        c = s.m('FLOOR', s.m('DIVIDE', room, 16.)); c = s.m('MODULO', c, 8.); q = s.vec(s.m('DIVIDE', s.add(s.m('MODULO', c, 4.), s.m('MAXIMUM', s.m('MINIMUM', px, .99), .01)), 4.), s.m('DIVIDE', s.add(s.sub(1., s.m('FLOOR', s.m('DIVIDE', c, 4.))), s.m('MAXIMUM', s.m('MINIMUM', py, .99), .01)), 2.), 0.); cur = s.img('kit_curtains.png', q, False, False); df = s.n('BsdfDiffuse'); s.L.new(s.scale(cur.outputs[0], .62), df.inputs[0]); mx = s.n('MixShader'); s.L.new(cur.outputs[1], mx.inputs[0]); s.L.new(body, mx.inputs[1]); s.L.new(df.outputs[0], mx.inputs[2]); body = mx.outputs[0]
    if shop:                                                       # the window display, a third of a metre behind the glass
        tt = s.m('DIVIDE', .32 / Z, dz); qx, qy = (s.m('MAXIMUM', s.m('MINIMUM', s.add(p, s.mul(q, tt)), .995), .005) for p, q in ((px, dx), (py, dy))); i2 = s.m('FLOOR', s.m('DIVIDE', room, 2.)); i2 = s.m('MODULO', room, 8.); q = s.vec(s.m('DIVIDE', s.add(s.m('MODULO', i2, 4.), qx), 4.), s.m('DIVIDE', s.add(s.sub(1., s.m('FLOOR', s.m('DIVIDE', i2, 4.))), qy), 2.), 0.); sh = s.img('kit_windows.png', q, False, False); e2 = s.n('Emission'); s.L.new(sh.outputs[0], e2.inputs[0]); e2.inputs[1].default_value = J.get('shoplight', .30) * 1.5; mx = s.n('MixShader'); s.L.new(sh.outputs[1], mx.inputs[0]); s.L.new(body, mx.inputs[1]); s.L.new(e2.outputs[0], mx.inputs[2]); body = mx.outputs[0]
    dust = s.n('BsdfDiffuse'); dust.inputs[0].default_value = (.35, .33, .3, 1); m0 = s.n('MixShader'); s.put(m0.inputs[0], s.mul(s.attr('wear').outputs['Fac'], .05 if shop else .10)); s.L.new(body, m0.inputs[1]); s.L.new(dust.outputs[0], m0.inputs[2]); m1 = s.n('MixShader'); s.L.new(fres.outputs[0], m1.inputs[0]); s.L.new(m0.outputs[0], m1.inputs[1]); s.L.new(gl.outputs[0], m1.inputs[2]); o = s.n('OutputMaterial'); s.L.new(m1.outputs[0], o.inputs[0])
def sign(m):
    s = Net(m); uv = s.split(s.n('UVMap', uv_map='UVMap').outputs[0]); i = s.m('MODULO', s.attr('room').outputs['Fac'], 16.); i = s.add(i, 16. if MIL else 0.); r = s.m('FLOOR', s.m('DIVIDE', i, 2.)); c = s.m('MODULO', i, 2.); at = s.vec(s.m('DIVIDE', s.add(c, uv[0]), 2.), s.m('DIVIDE', s.add(s.sub(15., r), uv[1]), 16.), 0.); q = s.img('kit_signs.png', at, False, False).outputs[0]; w = s.rgb(s.img('kit_weather.png', s.zoom(s.on_wall(), 2.), True).outputs[0]); s.out(s.scale(q, s.add(.62, s.mul(w[1], .4))), .42)
def plain(name, col, rough=.8): m = bpy.data.materials.new(name); s = Net(m); s.out(col, rough); return m
def mean(im): a = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(a); a = a.reshape(-1, 4)[::97, :3]; return np.where(a > .04045, ((a + .055) / 1.055) ** 2.4, a / 12.92).mean(0)
def ground(name, scan, tile, colour, stone=None, blotch=.5):
    """A scan brought to the given mean colour, at two sizes, with large stains."""
    m = bpy.data.materials.new(name); s = Net(m); p = s.n('NewGeometry').outputs['Position']; S = os.path.join(J['assets'], '..', 'textures', 'scans'); f = scan + '_color.jpg'; a = s.img(f, s.zoom(p, tile), False, True, S); b = s.img(f, s.zoom(p, tile * 2.37, (.31, .77, 0)), False, True, S); h = s.img(scan + '_arm.jpg', s.zoom(p, tile), True, True, S); k = tuple(float(c / v) for c, v in zip(colour, mean(pic(f, False, S)))); w = s.rgb(s.img('kit_weather.png', s.zoom(p, 17.), True).outputs[0]); w2 = s.rgb(s.img('kit_weather.png', s.zoom(p, 4.3), True).outputs[0])
    c = s.mix(1., s.mix(.45, a.outputs[0], b.outputs[0]), k, 'MULTIPLY') if max(k) <= 1 else s.mix(1., s.scale(s.mix(.45, a.outputs[0], b.outputs[0]), max(k)), tuple(v / max(k) for v in k), 'MULTIPLY')
    if stone: c = s.mix(s.m('LESS_THAN', s.attr('edge', 'GEOMETRY').outputs['Fac'], .15), c, stone)
    c = s.scale(c, s.add(1 - blotch / 2, s.mul(w[1], blotch))); c = s.scale(c, s.add(.85, s.mul(w2[1], .3))); r = s.rgb(h.outputs[0]); s.out(c, s.add(s.mul(r[1], .5), .45), s.rgb(a.outputs[0])[0], .005, spec=.25); return m

# ---------------------------------------------------------------- the kit
bpy.ops.import_scene.gltf(filepath=os.path.join(KIT, 'kit.glb')); PIECE = {}
for o in list(bpy.data.objects):
    if o.type == 'MESH': PIECE[o.name] = o.data
    bpy.data.objects.remove(o)
for m in bpy.data.materials:
    k = m.name.split('.')[0]
    if k in ('KitWall', 'KitTrim', 'KitBase'): facade(m, k)
    elif k == 'KitPaint': painted(m)
    elif k in ('KitGlass', 'KitShop'): window(m, k == 'KitShop')
    elif k == 'KitSign': sign(m)
MAT = {m.name.split('.')[0]: m for m in bpy.data.materials}
COUNT = [0]; STAND = {}                                                          # variants not made yet: the last one made of that family
def mesh(name):
    if name in PIECE: return PIECE[name]
    f, v = name.rsplit('_', 1); have = sorted(n for n in PIECE if n.rsplit('_', 1)[0] == f)
    if not have: STAND[f] = STAND.get(f, 0) + 1; return None
    return PIECE[have[(ord(v) - 97) % len(have)]]
def dress(o, wall, wear, surface, frame, shutter, trim, base, room, lit, seed):
    W = lin(wall); o['wall'] = W; o['wear'] = wear / 255; o['surface'] = float(surface); o['frame'] = FRAMES[frame % 6]; o['shutter'] = SHUTTERS[shutter % 6]; o['fabric'] = FABRICS[room % 8]
    o['trim'] = (tuple(min(.8, v * 1.18 + .015) for v in W), tuple(a * .72 + b * .28 for a, b in zip(STONE, W)), CONCRETE, WHITEP)[trim]; b = BASES[base]; o['base'] = b or tuple(v * .52 + .035 for v in W); o['cement'] = 0. if b else 1.; o['gloss'] = .3 if base == 2 else .8; o['room'] = float(room); o['lit'] = lit / 255
def stand(name, x, y, z, yaw, su, sz, *look):
    me = mesh(name)
    if not me: return None
    COUNT[0] += 1; o = bpy.data.objects.new(f'p{COUNT[0]}', me); o.location = (x, y, z); o.rotation_euler[2] = yaw; o.scale = (su, 1, sz); dress(o, *look); LINK(o); return o
def solid(name, V, F, mats, idx=None, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); [me.materials.append(m) for m in mats]
    if idx is not None: me.polygons.foreach_set('material_index', idx)
    o = bpy.data.objects.new(name, me); LINK(o); return o
_AS = {}
def _off(name):                                                     # nobody sits in the parked cars: lamps out
    if name.startswith('traffic'):
        for d, _ in _AS[name]:
            for m in d.materials:
                for n in (m.node_tree.nodes if m and m.node_tree else ()):
                    if n.type == 'BSDF_PRINCIPLED':
                        k = n.inputs['Emission Strength']; [m.node_tree.links.remove(l) for l in list(k.links)]; k.default_value = 0.
def asset(name, x, y, z, yaw, s=1.):
    if name not in _AS:
        old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(J['assets'], name + '.glb')); new = [o for o in bpy.data.objects if o not in old]; bpy.context.view_layer.update(); _AS[name] = [(o.data, o.matrix_world.copy()) for o in new if o.type == 'MESH']; _off(name); [bpy.data.objects.remove(o) for o in new]
    from mathutils import Matrix
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Scale(s, 4)
    for d, m in _AS[name]: o = bpy.data.objects.new(name, d); o.matrix_world = M @ m; LINK(o)
r = random.Random(J.get('seed', 1))
if 'parts' in J:                                                    # a row of pieces on a plain wall
    x = 0; y = 0
    for row in J['parts']:
        x = 0; top = 0
        for n in row:
            fam = n.split(':')[0]; opt = dict(kv.split('=') for kv in n.split(':')[1:]); names = [fam] if fam in PIECE else sorted(k for k in PIECE if k.rsplit('_', 1)[0] == fam)
            for k in names:
                w = max(v.co.x for v in PIECE[k].vertices) - min(v.co.x for v in PIECE[k].vertices); h = max(v.co.z for v in PIECE[k].vertices); w = max(w, .6)
                stand(k, x + w / 2, 0, y, 0, 1, 1, int(opt.get('wall', 'b7ab95'), 16), int(opt.get('wear', 110)), int(opt.get('surface', 0)), int(opt.get('frame', 0)), int(opt.get('shutter', 0)), int(opt.get('trim', 0)), int(opt.get('base', 0)), r.randrange(256), 0, r.randrange(256)); x += w + .25; top = max(top, h)
        y += top + .35
    solid('back', [(-30, .02 + 1.6, -5), (60, 1.62, -5), (60, 1.62, 40), (-30, 1.62, 40)], [(0, 1, 2, 3)], [plain('grey', (.25, .25, .25))])
else:
    H = [l.split() for l in open(J['street'])]; n = 0; B = []; R = {0: [], 1: [], 2: []}; S = []
    for a in H:
        if a[0] == 'P': stand(a[1], *map(float, a[2:8]), int(a[8], 16), *map(int, a[9:18])); n += 1
        elif a[0] == 'B': B.append((*map(float, a[1:8]), int(a[8], 16)))
        elif a[0] == 'R': R[int(a[1])].append([float(v) for v in a[2:]])
        elif a[0] == 'S': S.append((int(a[1]), float(a[2]), np.array(list(map(float, a[4:]))).reshape(-1, 2)))
    print('pieces', n, 'without a mesh yet', STAND, round(time.time() - T0), 's', flush=True)
    for x, y, z, yaw, l, d, h, wall in B:                           # the plain bodies behind the pieces
        o = bpy.data.objects.new(f'b{len(bpy.data.objects)}', PIECE['x_raybox_a']); o.location = (x, y, z); o.rotation_euler[2] = yaw; o.scale = (l, d, h); dress(o, wall, 120, 1, 0, 0, 0, 0, 0, 0, 0); LINK(o)
    tile = bpy.data.materials.new('tiles'); s = Net(tile); p = s.n('NewGeometry').outputs['Position']; a = s.img('roof_slates_02_color.jpg', s.zoom(p, 2.2), False, True, os.path.join(J['assets'], '..', 'textures', 'scans')); s.out(s.mix(1., s.scale(a.outputs[0], 2.6), (.42, .17, .09), 'MULTIPLY'), .85)
    for k, m in ((0, plain('felt', (.09, .085, .08))), (1, tile), (2, plain('sheet', (.22, .23, .22), .45))):
        if R[k]: V = [tuple(t[i:i + 3]) for t in R[k] for i in (0, 3, 6)]; solid('roof', V, [(i, i + 1, i + 2) for i in range(0, len(V), 3)], [m])
    # ---- the street: distance to the carriageways on a fine grid, kerb where it is nought
    cx, cy = J['views'][0]['eye'][:2]; G = J.get('reach', 170); q = .2; gx, gy = np.arange(cx - G, cx + G, q), np.arange(cy - G, cy + G, q); X, Y = np.meshgrid(gx, gy); D = np.full(X.shape, 1e3)
    def line_dist(p, X, Y):
        best = np.full(X.shape, 1e3)
        for a, b in zip(p, p[1:]): d = b - a; L = max(1e-9, float(d @ d)); t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / L, 0, 1); best = np.minimum(best, np.hypot(X - a[0] - d[0] * t, Y - a[1] - d[1] * t))
        return best
    # one-way streets with an oncoming bus lane on the left, as the map has them: from the left kerb cycle lane, bus lane (both against us), solid line, our lanes, parking
    def seg(m, a, b): d = b - a; return float(np.hypot(*(m - a - d * np.clip((m - a) @ d / max(1e-9, d @ d), 0, 1))))
    CON = [(np.array(v['p']), v) for v in J.get('ways', ()) if v['oneway'] and v['busback']]
    def contra(p):
        for q_, v in CON:
            if len(p) > 1 and all(min(seg(m, a, b) for a, b in zip(q_, q_[1:])) < .6 for m in ((p[0] * .8 + p[1] * .2), (p[-1] * .8 + p[-2] * .2))): return p if (p[-1] - p[0]) @ (q_[-1] - q_[0]) > 0 else p[::-1], [1.5 * v['bikeleft'], 3.1, 3. * v['forward'], 2. if v['parkr'] == 'lane' else 0.], v
    for i, (c, w, p) in enumerate(S):
        u = contra(p)
        if u: S[i] = (c, .6 + sum(u[1]), u[0])
    k = 3.
    for c, w, p in S:
        if np.hypot(*(p - (cx, cy)).T).min() > G * 1.6 and len(p) > 2: continue
        e = line_dist(p, X, Y) - w / 2; h = np.clip(k - np.abs(D - e), 0, None) / k; D = np.minimum(D, e) - h * h * k * .25 * (D < 90)        # joined with rounded corners
    asph = ground('asphalt', 'asphalt_04', 2.6, (.098, .096, .094) if not MIL else (.085, .084, .083)); newer = ground('patch', 'asphalt_02', 1.9, (.055, .054, .053), blotch=.3); pave = ground('paving', 'concrete_pavement_02' if not MIL else 'granite_tile_03', 1.9, (.27, .255, .235) if not MIL else (.25, .245, .24), stone=(.33, .32, .30) if not MIL else (.42, .40, .37)); paint = bpy.data.materials.new('paint'); s = Net(paint); w = s.rgb(s.img('kit_weather.png', s.zoom(s.n('NewGeometry').outputs['Position'], .9), True, False).outputs[0]); s.out(s.mix(s.step(w[1], .52, .66), (.62, .61, .57), (.12, .12, .12)), .7)
    solid('asphalt', [(cx - 900, cy - 900, 0), (cx + 900, cy - 900, 0), (cx + 900, cy + 900, 0), (cx - 900, cy + 900, 0)], [(0, 1, 2, 3)], [asph])
    V, F, A = [], [], []; Z = .13; ny, nx = D.shape; IN = D > 0; FAR = D > .5; far = FAR[:-1, :-1] & FAR[1:, :-1] & FAR[:-1, 1:] & FAR[1:, 1:]; some = (IN[:-1, :-1] | IN[1:, :-1] | IN[:-1, 1:] | IN[1:, 1:]) & ~far
    def vert(i, j, z): return (gx[0] + i * q, gy[0] + j * q, z)
    def cut(ia, ja, ib, jb): a, b = D[ja, ia], D[jb, ib]; t = a / (a - b); return (gx[0] + (ia + (ib - ia) * t) * q, gy[0] + (ja + (jb - ja) * t) * q)
    for j in range(ny - 1):                                         # squares well inside joined to long strips
        e = np.flatnonzero(np.diff(np.concatenate([[0], far[j].astype(np.int8), [0]])))
        for i, k in zip(e[::2], e[1::2]): b = len(V); V += [vert(i, j, Z), vert(k, j, Z), vert(k, j + 1, Z), vert(i, j + 1, Z)]; A += [1.] * 4; F.append((b, b + 1, b + 2, b + 3))
    for j, i in zip(*np.nonzero(some)):
        c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]; P = []; E = []; C = []
        for a, b in zip(c, c[1:] + c[:1]):
            ina, inb = IN[a[1], a[0]], IN[b[1], b[0]]
            if ina: P.append(vert(*a, Z)); E.append(float(D[a[1], a[0]]))
            if ina != inb: x = cut(*a, *b); P.append((*x, Z)); E.append(0.); C.append((x, ina))
        if len(P) >= 3: b = len(V); V += P; A += E; F.append(tuple(range(b, b + len(P))))
        if len(C) == 2:
            p0, p1 = (C[0][0], C[1][0]) if not C[0][1] else (C[1][0], C[0][0]); b = len(V); V += [(*p0, 0), (*p1, 0), (*p1, Z), (*p0, Z)]; A += [0.] * 4; F.append((b, b + 1, b + 2, b + 3))
    o = solid('pavement', V, F, [pave]); o.data.attributes.new('edge', 'FLOAT', 'POINT').data.foreach_set('value', A)
    def at(x, y): i, j = int((x - gx[0]) / q), int((y - gy[0]) / q); return D[j, i] if 0 <= i < nx and 0 <= j < ny else 1e3
    bodies = [(x, y, yaw, l) for x, y, z, yaw, l, d, h, _ in B]
    def clear(x, y, need):                                         # free of house walls
        for bx, by, yaw, l in bodies:
            dx, dy = x - bx, y - by
            if abs(dx) > 40 or abs(dy) > 40: continue
            u = dx * math.cos(yaw) + dy * math.sin(yaw); o = dx * math.sin(yaw) - dy * math.cos(yaw)
            if abs(u) < l / 2 + .3 and abs(o) < need: return False
        return True
    CARS = ['traffic_hatchback', 'traffic_saloon', 'traffic_estate_boxy', 'traffic_suv', 'traffic_hatchback', 'traffic_saloon', 'traffic_van']; TREE = 'street_tree_plane_summer' if MIL else 'street_tree_linden_summer'; paintV, paintF = [], []
    def stripe(x, y, h, l, w):
        c, s_ = math.cos(h), math.sin(h); b = len(paintV); paintV.extend([(x + c * a * l / 2 - s_ * e * w / 2, y + s_ * a * l / 2 + c * e * w / 2, .004) for a, e in ((-1, -1), (1, -1), (1, 1), (-1, 1))]); paintF.append((b, b + 1, b + 2, b + 3))
    if J.get('context', True):
        eye = J['views'][0]['eye']
        for c, w, p in S:
            if len(p) < 2: continue
            con = contra(p)
            for a, b in zip(p, p[1:]):
                L = float(np.hypot(*(b - a)));
                if L < 3: continue
                ux, uy = (b - a) / L; h = math.atan2(uy, ux); lanes = max(1, round((w - .6) / 3.1)); t = 1.
                if con:
                    bike, bus, own, park = con[1]; lanes = 0; left = w / 2 - .3
                    while t < L:
                        for o, l in ((left - bike, 2.), (left - bike - bus, 2.)) + ((((left - bike - bus - own), 2.),) if park else ()):
                            x, y = a[0] + ux * t - uy * o, a[1] + uy * t + ux * o
                            if at(x, y) < -.6: stripe(x, y, h, l, .13 if o < left - bike - .1 else .10)
                        if int(t / 2) % 4 == 0:
                            for i in range(1, con[2]['forward']):
                                o = left - bike - bus - own * i / con[2]['forward']; x, y = a[0] + ux * t - uy * o, a[1] + uy * t + ux * o
                                if at(x, y) < -.6: stripe(x, y, h, 3., .13)
                        t += 2.
                    if L > 9:                                       # the word stands for those who come towards us
                        f = bpy.data.curves.new('BUS', 'FONT'); f.body = 'BUS'; f.align_x = 'CENTER'; f.size = 1.35; f.fill_mode = 'FRONT'; f.materials.append(paint); g_ = bpy.data.objects.new('BUS', f); o = left - bike - bus / 2; g_.location = (a[0] + ux * L * .5 - uy * o, a[1] + uy * L * .5 + ux * o, .005); g_.rotation_euler[2] = h + math.pi / 2; g_.scale = (1., 2.6, 1.); LINK(g_)
                while t < L:                                        # lane lines
                    for i in range(1, lanes):
                        o = -w / 2 + .3 + (w - .6) * i / lanes; x, y = a[0] + ux * t - uy * o, a[1] + uy * t + ux * o
                        if at(x, y) < -1.2: stripe(x, y, h, 6. if i * 2 == lanes and lanes > 3 else 3., .13)
                    t += 6. if lanes > 3 else 7.5
                for side in (-1, 1):
                    t = 3. + r.random() * 3
                    if con and (side > 0 or not con[1][3]): t = L
                    while t < L - 2:                                # parked cars, half on the pavement now and then in Bucharest
                        o = side * (w / 2 + (-1.05 if (MIL or r.random() < .55) else .55)); x, y = a[0] + ux * t - uy * o, a[1] + uy * t + ux * o; e = at(x, y)
                        if r.random() < J.get('parked', .62) and -1.6 < e < 1. and math.hypot(x - eye[0], y - eye[1]) > 9 and abs(at(x + ux * 4, y + uy * 4) - e) < .25 and abs(at(x - ux * 4, y - uy * 4) - e) < .25 and clear(x, y, 1.4): asset(r.choice(CARS), x, y, .0 if e < -.5 else .13, h + (0 if side < 0 else math.pi) + J.get('carturn', 0) + r.uniform(-.02, .02))
                        t += 5.6 + r.random() * 1.2
                    t = 6. + r.random() * 6
                    while t < L - 3:                                # trees and lamps along the kerb
                        o = side * (w / 2 + 1.1); x, y = a[0] + ux * t - uy * o, a[1] + uy * t + ux * o
                        if .6 < at(x, y) < 1.6 and clear(x, y, 1.6) and math.hypot(x - eye[0], y - eye[1]) > J.get('free', 13): asset(TREE, x, y, .13, r.random() * 6, r.uniform(.62, .85)) if r.random() < J.get('trees', .35) else asset('street2_lamp_single_arm' if r.random() < J.get('lamps', .3) else 'street_bollard', x, y, .13, h + (math.pi / 2 if side < 0 else -math.pi / 2))
                        t += 9. + r.random() * 5
        solid('paint', paintV, paintF, [paint]); PV, PF = [], []
        for c, w, p in S:                                           # mended places, covers and gullies
            for a, b in zip(p, p[1:]):
                L = float(np.hypot(*(b - a)))
                if L < 6: continue
                ux, uy = (b - a) / L; h = math.atan2(uy, ux); t = r.random() * 8
                while t < L:
                    o = (r.random() - .5) * (w - 1.6); x, y = a[0] + ux * t - uy * o, a[1] + uy * t + ux * o
                    if at(x, y) < -1.:
                        if r.random() < .55: l, e = r.uniform(.8, 5.), r.uniform(.6, 1.3); co, si = math.cos(h), math.sin(h); k = len(PV); PV += [(x + co * i * l / 2 - si * j * e / 2, y + si * i * l / 2 + co * j * e / 2, .002) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; PF.append((k, k + 1, k + 2, k + 3))
                        else: asset('street2_manhole_road', x, y, .003, r.random() * 6)
                    t += r.uniform(5, 16)
        if PV: solid('patches', PV, PF, [newer])
        for f, e, turn, *what in J.get('traffic', ()):                     # cars on the move: metres ahead, metres to the left, with or against us
            v = J['views'][0]; h = math.atan2(v['target'][1] - eye[1], v['target'][0] - eye[0]); asset(what[0] if what else r.choice(CARS[:6]), eye[0] + math.cos(h) * f - math.sin(h) * e, eye[1] + math.sin(h) * f + math.cos(h) * e, 0, h + math.pi * turn + J.get('carturn', 0))
# ---------------------------------------------------------------- light and pictures
az, el = J.get('sun', (200, 42)); w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; N = w.node_tree.nodes; k = N.new('ShaderNodeTexSky'); k.sky_type = 'NISHITA'; k.sun_disc = False; k.sun_elevation = math.radians(el); k.sun_rotation = math.radians(az); k.dust_density = 1.4; k.air_density = 1.; k.ozone_density = 1.2; w.node_tree.links.new(k.outputs[0], N['Background'].inputs[0]); N['Background'].inputs[1].default_value = J.get('sky', .24)
l = bpy.data.lights.new('Sun', 'SUN'); l.energy = 4.4; l.angle = .0095; l.color = (1, .92, .82); o = bpy.data.objects.new('Sun', l); e, a = math.radians(el), math.radians(az); o.rotation_euler = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))).to_track_quat('Z', 'Y').to_euler(); LINK(o)
p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
for d in p.devices: d.use = d.type == 'METAL'
rd = sc.render; rd.engine = 'CYCLES'; y = sc.cycles; y.device = 'GPU'; y.samples = J.get('samples', 64); y.use_denoising = True; y.max_bounces = 6; y.transparent_max_bounces = 24; y.time_limit = J.get('limit', 45); rd.use_persistent_data = True; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = J.get('exposure', .0); rd.resolution_x, rd.resolution_y = J.get('res', (1600, 900)); rd.image_settings.file_format = 'PNG'
for v in J['views']:
    c = bpy.data.cameras.new('C'); c.lens = v.get('lens', 24); c.clip_end = 1500; o = bpy.data.objects.new('C', c); o.location = v['eye']; o.rotation_euler = (Vector(v['target']) - Vector(v['eye'])).to_track_quat('-Z', 'Y').to_euler(); LINK(o); sc.camera = o; sc.view_settings.exposure = v.get('exposure', J.get('exposure', 0.)); rd.filepath = v['out']; bpy.ops.render.render(write_still=True); print('PICTURE', v['out'], round(time.time() - T0), 's', flush=True)
