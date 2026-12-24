"""Life at street level: worn posts, papers on poles, cables, name plates, bicycles, leaves, litter, pigeons. One GLB per item, everything made here.
What is drawn follows the reference photos of the square. Street names are real; no other words, brand marks or operator logos.

Blender -b -P street3.py -- --build [name ...]     write unreal/import/assets/street3_<name>.glb
Blender -b -P street3.py -- --check [name ...]     re-import and print size, triangles, faults
Blender -b -P street3.py -- --sheet 1|2|3|4        render unreal/renders/furniture/street3_sheet_<n>.png from the GLBs

Same conventions as street.py and street2.py, whose helpers are used: metres, Z up, origin on the ground at the foot, front along +X,
overhead arms toward -Y. Items named pole_* and name_plate_* are clamped round a pole: their origin is the foot of that pole.
Leaves, litter, papers and pigeons are solid geometry with small pictures or none, never cut-out transparency.
"""
import sys, os; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math, random, time
import numpy as np
from mathutils import Vector, Matrix
import street as S, street2 as F
from street2 import T, R, AX, TAU, V, mat, rect, rounded, circle, fillet, dbox, dcirc, dline, paint, image, grid, worn, leaf, twig, shrub, rag, notice, steel, alu, lamp, tall, black, dark
OUT = S.OUT; REN = os.path.join(S.ROOT, 'renders', 'furniture')
class P(F.P):
    def ring(s, ro, ri, z0, z1, m, k=28, M=None, b=.0012): return super().ring(ro, ri, z0, z1, m, k, M, b)       # a rounded edge, so that no face has zero area
small = dict(tile=(1., 1.), px=(256, 256))
galv = lambda: worn('Galvanised_Small', (.56, .58, .59), .45, .8, 21, grime=.45, chips=.12, streak=.3, **small)
postdark = lambda: worn('Post_Dark', (.105, .115, .115), .48, .3, 91, grime=.75, chips=.45, tile=(1., 1.), px=(256, 256))
band = lambda: mat('Post_Band', (.74, .74, .70), .45)

# ------------------------------------------------------------------ letters, from the plain face that comes with Blender
def stamp(I, text, cx, cy, h, col, width=None, bold=0):
    """Paint text into a picture whose pixels are square; cx, cy, h in pixels, row 0 at the bottom; narrowed to width if longer; bold thickens it by so many quarter pixels."""
    c = bpy.data.curves.new('Text', 'FONT'); c.body = text; c.align_x = 'CENTER'; c.size = 1; o = bpy.data.objects.new('Text', c); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.update()
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.calc_loop_triangles(); q = np.array([tuple(v.co)[:2] for v in me.vertices]); t = [tuple(a.vertices) for a in me.loop_triangles]; bpy.data.objects.remove(o)
    cap = .70; k = h / cap; w = (q[:, 0].max() - q[:, 0].min()) * k; kx = k * min(1, (width or 9e9) / w); q = np.stack([cx + (q[:, 0] - (q[:, 0].max() + q[:, 0].min()) / 2) * kx, cy - h / 2 + q[:, 1] * k], 1); n = 4; H, W_ = I.shape[:2]; A = np.zeros((H * n, W_ * n), bool)
    for a, b, d in t:
        a, b, d = q[a] * n, q[b] * n, q[d] * n; x0, x1 = max(0, int(min(a[0], b[0], d[0]))), min(W_ * n, int(max(a[0], b[0], d[0])) + 2); y0, y1 = max(0, int(min(a[1], b[1], d[1]))), min(H * n, int(max(a[1], b[1], d[1])) + 2)
        if x1 <= x0 or y1 <= y0: continue
        X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); e = lambda p, r: (r[0] - p[0]) * (Y - p[1]) - (r[1] - p[1]) * (X - p[0]); u, v, w_ = e(a, b), e(b, d), e(d, a); A[y0:y1, x0:x1] |= ((u >= 0) & (v >= 0) & (w_ >= 0)) | ((u <= 0) & (v <= 0) & (w_ <= 0))
    for _ in range(bold): A = A | np.roll(A, 1, 0) | np.roll(A, 1, 1) | np.roll(A, -1, 1)
    A = A.reshape(H, n, W_, n).mean((1, 3))[..., None]; I[:] = I * (1 - A) + np.array(col) * A
NAMES = {'romana': ('Piața', 'Romană'), 'magheru': ('Bulevardul', 'General Gheorghe Magheru'), 'dacia': ('Bulevardul', 'Dacia'), 'catargiu': ('Bulevardul', 'Lascăr Catargiu'), 'bastiliei': ('Strada', 'Căderea Bastiliei'), 'mendeleev': ('Strada', 'Dimitri Ivanovici Mendeleev'), 'dorobanti': ('Calea', 'Dorobanților')}
def name_plate(key):
    """Dark green enamel plate with a white line and white letters, held off a pole at 3 m by two bands, as in photos catargiu_dacia/02 and no8_sabba_stefanescu/02."""
    def f():
        a, n = NAMES[key]; b = P('Name_Plate_' + key.title()); g = galv(); w, h = (.66 if len(n) < 18 else .90), .30; px = 512 if w < .7 else 700; py = int(px * h / w); I = np.ones((py, px, 3)) * (.015, .19, .125); Y, X = np.mgrid[0:py, 0:px] + .5; u = px / w; d = dbox(X, Y, px / 2, py / 2, px / 2 - .018 * u, py / 2 - .018 * u, .012 * u); paint(I, np.abs(d) - .0028 * u, (.88, .88, .84), 1.)
        stamp(I, a, px / 2, py * .735, .040 * u, (.88, .88, .84)); stamp(I, n, px / 2, py * .39, .066 * u, (.88, .88, .84), px * .86, 2); r = S.noise(700, [4, 9, 20], 31)[:py, :px]; s = S.noise(700, [60, 120], 32, stretch=.2)[:py, :px]; I *= (1 - .22 * np.clip(r * 1.3 - .35, 0, 1) - .06 * s)[..., None]; m = mat('Plate_' + key.title(), rough=.28, img=image('plate_' + key, I))
        x, z, t = .155, 3.12, .004; o = rounded(rect(w / 2, h / 2), .018, 3); b.plate([(y, q + z) for y, q in o], x, x + t, g)
        for sd, xx in ((1, x + t + .0006), (-1, x - .0006)): q = [(sd * y, zz) for y, zz in S.inset(o, .002)]; b.face([(xx, y, zz + z) for y, zz in q], [(sd * y / w + .5, zz / h + .5) for y, zz in q], m)
        for zz in (z - .09, z + .09): b.ring(.104, .094, zz - .012, zz + .012, g, 20); b.box((.126, 0, zz), (.054, .035, .020), g, .002)
        return b, []
    return f

# ------------------------------------------------------------------ on poles: papers, boxes, cables
def pole_papers(seed, rows):
    def f():
        """Layers of posted papers and what is left of them, round a pole about 20 cm thick."""
        b = P('Pole_Papers'); r = random.Random(seed); cols = ((.76, .74, .68), (.66, .62, .50), (.70, .70, .69), (.62, .30, .24), (.72, .62, .26))
        for i in range(rows):
            z = 1.02 + r.random() * .92; a = r.random() * TAU; w, h = r.uniform(.07, .20), r.uniform(.07, .27); rad = .1062 + .0012 * i; k = 7; m = mat('Paper_%d' % (i % 5), tuple(c * r.uniform(.9, 1.0) for c in cols[i % 5]), .85); lo = [z - h / 2 + r.uniform(-.018, .035) * (1 if j % 2 else .3) for j in range(k)]; hi = [z + h / 2 - r.uniform(0, .05) * (j % 3 == 0) for j in range(k)]
            vs = [(rad * math.cos(a + (j / (k - 1) - .5) * w / rad), rad * math.sin(a + (j / (k - 1) - .5) * w / rad), q) for row in (lo, hi) for j, q in enumerate(row)]; b.add(vs, [(j, j + 1, k + j + 1, k + j) for j in range(k - 1)], m, solid=False)
            if i % 5 != 3:                          # a few printed lines and a block, no words
                ink = mat('Paper_Ink', (.16, .16, .18), .8)
                for q in range(4 if h > .14 else 2):
                    zz = z + h * (.30 - .17 * q); ww = w * (.62 if q % 2 else .42); hh = .006 if q else .016; rr = rad + .0008; vs = [(rr * math.cos(a + (j / 3 - .5) * ww / rr), rr * math.sin(a + (j / 3 - .5) * ww / rr), zz + e) for e in (-hh, hh) for j in range(4)]; b.add(vs, [(j, j + 1, 5 + j, 4 + j) for j in range(3)], ink, solid=False)
        for i in range(3): z = r.uniform(1.0, 1.9); b.ring(.1165, .1005, z, z + r.uniform(.02, .045), mat('Tape_Clear', (.55, .53, .47), .35), 20)
        return b, []
    return f
def pole_box():
    """Grey joint box with bands, a pipe to the ground, and the coil of spare cable that hangs on many poles here (photo no5_gheorghe_petrascu/07)."""
    b = P('Pole_Box'); g = galv(); c = worn('Box_Plastic', (.47, .48, .47), .55, 0, 93, grime=.7, chips=0, streak=.6, **small); k = black(); z = 2.62; b.box((.165, 0, z), (.11, .20, .28), c, .010); b.box((.223, 0, z), (.012, .18, .26), c, .004); b.box((.150, 0, z + .152), (.15, .23, .012), c, .003)
    for y, q in ((-.075, .10), (.075, .10), (-.075, -.10), (.075, -.10)): b.lathe([(.007, 0), (.007, .004)], steel(), 8, T(.229, y, z + q) @ AX)
    for q in (z - .09, z + .09): b.ring(.110, .094, q - .010, q + .010, g, 20)
    b.tube([(.150, .05, 0), (.150, .05, z - .13)], .014, g, 8); b.tube(fillet([(.150, -.05, z + .13), (.135, -.05, 3.2), (.098, -.03, 5.3)], .1), .009, k, 6)
    for q in (.5, 1.35, 2.1): b.ring(.108, .097, q - .007, q + .007, g, 20); b.box((.13, .05, q), (.05, .04, .014), g, .002)
    for q in (3.4, 4.3, 5.2): b.ring(.100, .078, q - .008, q + .008, k, 16)
    r = random.Random(4)
    for i in range(4):                              # the coil
        ry, rz, ph, ox = .17 + .015 * i, .22 + .02 * r.random(), r.random(), .085 + .018 * i; b.tube([(ox + .012 * math.sin(j * TAU / 24 * 2 + ph * 6), .02 * i - .02 + ry * math.cos(j * TAU / 24), 5.32 + rz * math.sin(j * TAU / 24) - .06) for j in range(25)], .008, k, 5)
    return b, []

# ------------------------------------------------------------------ lamp and mast
def lamp_twin_arm():
    """Plain grey pole with two curved arms, as in photos no8_sabba_stefanescu/01 and 02 and no6_ase_palace/01. Arms along Y; lens centres at (0, -1.45, 8.62) and (0, 1.45, 8.62)."""
    b, k = P('Street_Lamp_Twin'), []; m = F.polegrey(); hd = worn('Lamp_Head_Grey', (.20, .21, .22), .4, .4, 49, tile=(1., 1.), px=(256, 256), grime=.35, chips=.1); L, zl = 1.45, 8.62; S.flange(b, .105, m, .19); b.lathe([(.105, .02), (.105, 1.25), (.098, 1.30), (.056, 7.5), (.056, 8.60)], m, 28); b.lathe([(.056, 8.60), (.058, 8.62), (.03, 8.67), (.004, 8.68)], m, 20); b.box((.098, 0, .80), (.022, .10, .42), m, .008); b.lathe([(.010, 0), (.010, .006)], steel(), 6, T(.109, 0, .95) @ AX)
    for z in (7.42, 7.80): b.ring(.074, .05, z - .05, z + .05, m, 24, b=.004)
    for sd, nm in ((1, 'R'), (-1, 'L')):
        n = 20; Y = lambda t: (0, sd * (.05 + (L - .40) * t ** 1.25), 7.45 + 1.27 * math.sin(t * math.pi / 2)); b.tube([Y(i / n) for i in range(n + 1)], [.034 - .008 * i / n for i in range(n + 1)], m, 14); ry, rx = .34, .17
        b.loft([[(rx * e * math.cos(i * TAU / 36), sd * L + ry * e * math.sin(i * TAU / 36), z) for i in range(36)] for e, z in ((.80, zl + .012), (.97, zl + .018), (1, zl + .035), (.98, zl + .055), (.80, zl + .085), (.45, zl + .105), (.10, zl + .110))], hd); b.tube([Y(.97), (0, sd * (L - .30), zl + .115), (0, sd * (L - .14), zl + .085)], [.027, .030, .022], m, 12)
        e = P('Lamp_Lens_' + nm); e.loft([[(x, sd * L + y, zl + z) for x, y in rounded(rect(.105 * q, .22 * q), .05)] for q, z in ((.94, .0), (1, .004), (1, .016))], lamp()); k.append(e)
    rag(b, (.107, 0, 1.55), .13, .22, 21, wrap=.0965); return b, k
def island_mast():
    """The one tall pole on the island: grey steel, a tapped-off supply box, two groups of cameras, a low planter box round its foot (photos no6_ase_palace/01, no9_curved_block/02 and 03)."""
    b = P('Island_Mast'); m = F.polegrey(); g = galv(); c = worn('Mast_Box', (.50, .52, .53), .5, .2, 95, grime=.5, chips=.1, streak=.5, **small); k = black(); w = worn('Camera_White', (.70, .70, .68), .4, 0, 97, grime=.4, chips=0, **small); pl = worn('Planter_Cream', (.62, .56, .46), .85, 0, 45, grime=.8, chips=.35, under=(.42, .40, .37), mottle=.1, fleck=.15, tile=(1., 1.), px=(512, 512))
    a, t, H = .55, .07, .40
    for s in (1, -1): b.box((s * (a - t / 2), 0, H / 2), (t, 2 * a, H), pl, .008); b.box((0, s * (a - t / 2), H / 2), (2 * a - 2 * t, t, H), pl, .008)
    b.box((0, 0, H - .09), (2 * a - 2 * t, 2 * a - 2 * t, .06), worn('Soil', (.15, .11, .08), .95, 0, 69, tile=(1., 1.), px=(256, 256), grime=.2, chips=0, fleck=.5, mottle=.25), .01); r = random.Random(3); gr = (twig('Grass_Dry', (.36, .33, .15)), twig('Grass_Green', (.19, .27, .10)))
    for i in range(110):
        x, y = r.uniform(-.45, .45), r.uniform(-.45, .45)
        if math.hypot(x, y) > .14: leaf(b, V((x, y, H - .06)), V((r.gauss(0, .35), r.gauss(0, .35), 1)), V((r.random() - .5, r.random() - .5, .1)), r.uniform(.05, .17), .012, gr[r.random() < .5])
    b.lathe([(.125, H - .1), (.120, 1.2), (.098, 6.0), (.075, 11.4), (.05, 11.42), (.004, 11.45)], m, 28); b.tube([(0, 0, 11.4), (0, 0, 12.1)], .012, g, 8)
    b.box((.19, 0, 9.35), (.24, .34, .78), c, .02); b.box((.19, 0, 9.77), (.28, .38, .03), c, .006)
    for z in (9.1, 9.6, 7.4): b.ring(.100, .078, z - .03, z + .03, g, 24, b=.003)
    for sd in (1, -1): b.tube(fillet([(0, 0, 8.35), (0, sd * .46, 8.35), (0, sd * .46, 8.22)], .08), .020, g, 10); b.lathe([(.02, 0), (.09, -.02), (.095, -.10), (.075, -.12)], w, 20, T(0, sd * .46, 8.22)); b.lathe([(.075, -.12), (.068, -.16), (.04, -.195), (.004, -.205)], F.screen(), 20, T(0, sd * .46, 8.22))
    b.box((0, 0, 6.35), (.05, 1.30, .05), g, .004); b.box((0, 0, 6.35), (1.10, .05, .05), g, .004)
    for i, (x, y, h, d) in enumerate(((0, .62, 80, 12), (0, .35, 40, 10), (0, -.62, -80, 12), (0, -.36, -120, 10), (.52, 0, 10, 14), (-.52, 0, 170, 12))): M = T(x, y, 6.46) @ R(h, 'Z') @ R(d, 'Y'); b.box((0, 0, 0), (.27, .085, .085), w, .012, M); b.box((.02, 0, .052), (.33, .11, .008), w, .003, M); b.box((.137, 0, 0), (.006, .065, .065), F.screen(), .002, M); b.box((0, 0, -.07), (.03, .03, .08), g, .003, M)
    b.box((.135, 0, 5.6), (.10, .24, .34), c, .012)
    for y, z0, z1 in ((.03, .9, 9.0), (-.03, 1.4, 6.3), (0, 5.8, 8.9)): b.tube([(-.118, y, z0), (-.100, y, (z0 + z1) / 2), (-.092 if z1 > 8 else -.10, y, z1)], .011, k, 6)
    for z in (1.6, 2.6, 3.6, 4.6, 5.4, 7.0, 8.0): b.ring(.132 - .0052 * z, .112 - .0052 * z, z - .008, z + .008, k, 20)
    rag(b, (.115, 0, 1.75), .17, .26, 23, wrap=.1185); rag(b, (-.115, 0, 1.45), .15, .22, 24, -1, wrap=.1195); return b, []

# ------------------------------------------------------------------ posts
def slim_post(lean=0.):
    def f():
        b = P('Slim_Post' + ('_Leaning' if lean else '')); m = worn('Post_Plain_Grey', (.40, .415, .42), .5, .35, 99, grime=.7, chips=.3, streak=.5, **small); M = R(lean, 'X'); b.lathe([(.030, -.02), (.030, .93), (.027, .945), (.004, .952)], m, 16, M); b.lathe([(.062, 0), (.062, .006), (.034, .014)], m, 16)
        return b, []
    return f
def bollard_leaning():
    """The dark post with a light band, knocked over by a wheel: its foot plate lifted, the slab beside it cracked."""
    b = P('Bollard_Leaning'); m = postdark(); M = T(.0, 0, -.012) @ R(13, 'X') @ R(5, 'Y'); b.lathe([(.105, 0), (.105, .03), (.09, .05), (.075, .07), (.068, .12), (.058, .18), (.052, .70), (.060, .715), (.060, .735), (.052, .75), (.052, .84), (.066, .855), (.066, .875), (.05, .89), (.062, .92), (.066, .95), (.058, .982), (.036, 1.003), (.01, 1.01)], m, 24, M); b.ring(.0535, .045, .76, .83, band(), 24, M, .001); r = random.Random(6); c = mat('Broken_Concrete', (.36, .34, .31), .95)
    for i in range(9): a = r.random() * TAU; d = r.uniform(.11, .20); s = r.uniform(.012, .035); b.box((d * math.cos(a), d * math.sin(a), s * .35), (s * 1.6, s * 1.2, s * .8), c, s * .2, None, 1)
    return b, []
def bollard_stub():
    """What stays when a post is gone: a rusty foot plate and a sheared stump."""
    b = P('Bollard_Stub'); m = worn('Stub_Rust', (.24, .13, .08), .85, .3, 101, grime=.5, chips=.3, under=(.36, .21, .12), **small); b.lathe([(.105, 0), (.105, .022), (.085, .034), (.060, .040)], m, 24); k = 18; b.loft([[(.050 * math.cos(i * TAU / k), .050 * math.sin(i * TAU / k), z + (.022 * math.sin(i * 2.4) + .015 * math.sin(i * TAU / k) if z > .05 else 0)) for i in range(k)] for z in (.034, .085)], m); b.bolts(.085, .02, steel(), 3, .009); return b, []

# ------------------------------------------------------------------ flat things on the pavement
def patch(seed, L, W, dark_):
    def f():
        """An asphalt repair in the paving, 4 mm proud, with a sealed edge."""
        b = P('Pavement_Patch'); r = random.Random(seed); m = F.worn('Patch_Asphalt_%d' % seed, (.20, .20, .205) if dark_ else (.29, .285, .28), .92, 0, 103 + seed, tile=(1.6, 1.6), px=(512, 512), grime=.25, chips=0, streak=0, mottle=.20, fleck=.38, k=3.0); e = mat('Patch_Seal', (.10, .10, .105), .7); pts = []
        o = rounded(rect(L / 2 - .03, W / 2 - .03), .05, 3); per = []; [per.extend([(a[0] + (q[0] - a[0]) * t / 6, a[1] + (q[1] - a[1]) * t / 6) for t in range(6)] if math.dist(a, q) > .3 else [a]) for a, q in zip(o, o[1:] + o[:1])]; n = len(per)
        for i, (x, y) in enumerate(per): e_ = .010 * math.sin(i * .9 + seed) + r.uniform(-.006, .006); l = math.hypot(x, y); pts.append((x * (1 + e_ / l), y * (1 + e_ / l)))
        top = [(x * (1 - .010 / max(.01, math.hypot(x, y))), y * (1 - .010 / max(.01, math.hypot(x, y)))) for x, y in pts]; inn = [(x * (1 - .045 / math.hypot(x, y)), y * (1 - .045 / math.hypot(x, y))) for x, y in pts]
        b.add([(x, y, 0) for x, y in pts] + [(x, y, .004) for x, y in top] + [(x, y, .0045) for x, y in inn], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [(n + i, n + (i + 1) % n, 2 * n + (i + 1) % n, 2 * n + i) for i in range(n)], e, solid=False)
        b.add([(0, 0, .006)] + [(x, y, .0045) for x, y in inn], [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], m, solid=False); return b, []
    return f
LEAVES = (('Leaf_Brown', (.27, .165, .085)), ('Leaf_Tan', (.42, .29, .15)), ('Leaf_Dark', (.15, .10, .065)), ('Leaf_Ochre', (.46, .33, .11)))
def dead(b, r, x, y, z, s, m, curl=.35):            # one dry leaf lying down, curled, 6 triangles
    a = r.random() * TAU; c, q = math.cos(a), math.sin(a); t = r.uniform(-.25, .25); w = s * r.uniform(.55, .8); up = lambda u, v: z + .003 + curl * s * (abs(v) ** 1.5 * 1.6 + max(0, u) * .5) + t * u * s * .3 + abs(t) * s * .15
    P_ = [(-.5, 0), (-.12, .5), (.22, .42), (.55, 0), (.22, -.42), (-.12, -.5), (.05, 0)]; vs = [(x + s * u * c - w * v * q, y + s * u * q + w * v * c, up(u, v)) for u, v in P_]; b.add(vs, [(6, i, (i + 1) % 6) for i in range(6)], m, solid=False)
def leaves_kerb(seed, n):
    def f():
        """Wind drift of dry leaves along a kerb: 2 m long on Y, the kerb face at x = -0.16, thinning toward the road at +x."""
        b = P('Leaves_Kerb'); r = random.Random(seed); ms = [twig(k, c) for k, c in LEAVES]; cen = [(r.uniform(-.8, .8), r.uniform(.12, .35)) for _ in range(3)]
        for i in range(n):
            c, sp = cen[r.randrange(3)]; y = max(-.93, min(.93, r.gauss(c, sp) if r.random() < .75 else r.uniform(-.93, .93))); d = min(.27, abs(r.gauss(0, .085))); x = -.128 + d; dead(b, r, x, y, max(0, .030 * (1 - d / .10)) * r.random(), r.uniform(.035, .072), ms[min(3, int(r.random() ** 1.3 * 4))])
        return b, []
    return f
def leaves_loose(seed, n, rad):
    def f():
        b = P('Leaves_Loose'); r = random.Random(seed); ms = [twig(k, c) for k, c in LEAVES]
        for i in range(n): a, d = r.random() * TAU, rad * r.random() ** .7; dead(b, r, d * math.cos(a), d * math.sin(a), 0, r.uniform(.035, .075), ms[min(3, int(r.random() ** 1.3 * 4))])
        return b, []
    return f
def crumple(b, r, x, y, s, m):
    n, k = 5, 7; b.loft([[(x + s * math.sin(math.pi * (i + .5) / n) * r.uniform(.72, 1.1) * math.cos(j * TAU / k), y + s * math.sin(math.pi * (i + .5) / n) * r.uniform(.72, 1.1) * math.sin(j * TAU / k), s * .92 * (1 - math.cos(math.pi * (i + .3) / n)) * r.uniform(.9, 1.05)) for j in range(k)] for i in range(n)], m)
def litter(seed):
    def f():
        """What lies round a full bin: paper cups, crumpled paper, receipts, a can, cigarette ends. Plain colours, nothing printed on them."""
        b = P('Litter'); r = random.Random(seed); wh, br, tn, rd_, gr = mat('Litter_White', (.78, .77, .72), .75), mat('Litter_Card', (.44, .31, .19), .8), mat('Litter_Tan', (.66, .52, .33), .7), mat('Litter_Red', (.52, .10, .08), .5), mat('Litter_Can', (.60, .61, .62), .3, .9); at = lambda q=.62: (lambda a, d: (d * math.cos(a), d * math.sin(a)))(r.random() * TAU, q * r.random() ** .6)
        for i in range(1 + seed % 2): x, y = at(); M = T(x, y, .036) @ R(r.random() * 360, 'Z') @ R(86, 'Y'); b.lathe([(.027, -.05), (.036, .046), (.038, .050), (.034, .050), (.026, -.040)], (wh, br)[(i + seed) % 2], 12, M)
        for i in range(3): x, y = at(); crumple(b, r, x, y, r.uniform(.022, .042), (wh, tn, wh)[i])
        for i in range(5): x, y = at(); a = r.random() * TAU; w, h = r.uniform(.02, .05), r.uniform(.04, .09); c, s = math.cos(a), math.sin(a); vs = [(x + u * c - v * s, y + u * s + v * c, .003 + e) for u, v, e in ((-w, -h, .004), (w, -h, 0), (w * .9, 0, .010), (w, h, .002), (-w, h, .012), (-w * 1.05, 0, 0))]; b.add(vs, [(0, 1, 2, 5), (5, 2, 3, 4)], twig(('Scrap_White', 'Scrap_Tan', 'Scrap_Grey')[i % 3], ((.74, .73, .69), (.62, .50, .34), (.45, .46, .47))[i % 3]), solid=False)
        if seed % 2: x, y = at(); b.lathe([(.022, -.055), (.032, -.047), (.032, .047), (.022, .055)], gr, 12, T(x, y, .032) @ R(r.random() * 360, 'Z') @ R(90, 'Y'))
        else: x, y = at(); b.box((0, 0, 0), (.055, .085, .020), rd_, .003, T(x, y, .011) @ R(r.random() * 360, 'Z'), 1)
        for i in range(11): x, y = at(.7); M = T(x, y, .004) @ R(r.random() * 360, 'Z') @ R(90, 'Y'); b.lathe([(.0038, -.012), (.0038, .006)], mat('Butt_White', (.72, .70, .64), .9), 5, M); b.lathe([(.0039, .006), (.0039, .015)], tn, 5, M)
        return b, []
    return f
def waste_bags():
    """Three tied sacks waiting to be collected."""
    b = P('Waste_Bags'); r = random.Random(8); ms = (mat('Sack_Black', (.035, .035, .038), .32), mat('Sack_Grey', (.13, .135, .14), .38)); 
    for i, (x, y, s, h) in enumerate(((0, 0, .27, .52), (.12, .46, .24, .44), (-.05, -.44, .22, .40))):
        n, k = 9, 16; rings = []
        for j in range(n): t = j / (n - 1); q = s * (.70 + .42 * math.sin(math.pi * min(1, t * 1.15 + .12))) * (1 - t ** 6 * .92); rings.append([(x + q * (1 + .07 * math.sin(3 * a + i + j) + .05 * math.sin(7 * a + 2 * j)) * math.cos(a), y + q * (1 + .07 * math.sin(4 * a - i) + .05 * math.sin(8 * a - j)) * math.sin(a), .004 + h * (t ** .9)) for a in (g * TAU / k for g in range(k))])
        b.loft(rings, ms[i % 2]); b.lathe([(.020, h - .01), (.018, h + .02), (.050, h + .07), (.030, h + .075), (.010, h + .03)], ms[i % 2], 9, T(x, y, 0))
    return b, []

# ------------------------------------------------------------------ parked things
def bike(col, basket=False, wear=1):
    def f():
        """A plain city bicycle on its stand, front along +X. Light enough to repeat: about 3,000 triangles."""
        b = P('Bicycle'); pm = mat('Frame_Paint', col, .38, .1); k, st = black(), mat('Bike_Steel', (.55, .56, .56), .35, .85); r = .335; xw = .53; zc = r + .005; t_ = lambda p, q, m, n=8: b.tube(p, q, m, n)
        for x in (-xw, xw):
            for rr, w, m, n, q in ((r - .016, .018, k, 28, 6), (r - .040, .009, st, 28, 4)): vs = [(x + (rr + w * math.cos(j * TAU / q)) * math.cos(i * TAU / n), w * math.sin(j * TAU / q), zc + (rr + w * math.cos(j * TAU / q)) * math.sin(i * TAU / n)) for i in range(n) for j in range(q)]; b.add(vs, [(i * q + j, ((i + 1) % n) * q + j, ((i + 1) % n) * q + (j + 1) % q, i * q + (j + 1) % q) for i in range(n) for j in range(q)], m)
            b.lathe([(.018, -.042), (.024, -.028), (.024, .028), (.018, .042)], st, 10, T(x, 0, zc) @ R(90, 'X'))
            for i in range(14): a = i * TAU / 14; s = .025 if i % 2 else -.025; t_([(x + .022 * math.cos(a + .6), s, zc + .022 * math.sin(a + .6)), (x + (r - .042) * math.cos(a), 0, zc + (r - .042) * math.sin(a))], .0016, st, 3)
            a0, a1 = (.3, 2.7) if x < 0 else (.6, 2.4); t = [(x + (r + .022) * math.cos(a0 + (a1 - a0) * i / 10), 0, zc + (r + .022) * math.sin(a0 + (a1 - a0) * i / 10)) for i in range(11)]; b.tube(t, .026, k, 6, None, ref=(0, 1, 0), flat=.25)
        hb, ht, bb, sc, rw, fw = (.385, 0, .72), (.35, 0, .90), (-.07, 0, .29), (-.215, 0, .75), (-xw, 0, zc), (xw, 0, zc)
        t_([ht, hb], .019, pm, 10); t_([(.375, 0, .76), bb], .017, pm); t_([(.355, 0, .87), (-.20, 0, .71)], .014, pm); t_([bb, sc], .015, pm); t_([sc, (-.245, 0, .90)], .012, st)
        for s in (1, -1):
            t_([(-.07, s * .03, .29), (xw * -1, s * .05, zc)], .009, pm, 6); t_([(-.215, s * .012, .72), (-xw, s * .05, zc)], .007, pm, 6); t_([(.39, s * .035, .70), (.43, s * .045, .58), (xw, s * .048, zc)], [.013, .012, .008], pm); t_([(.33, 0, .99), (.335, s * .12, 1.03), (.28, s * .25, 1.02), (.19, s * .29, 1.0)], .010, st); t_([(.24, s * .275, 1.01), (.16, s * .30, .995)], .016, k)
            t_([(-.07, s * .05, .29), (-.07 + s * .14, s * .06, .29 - s * .08)], .009, st, 6); b.box((-.07 + s * .14, s * .11, .29 - s * .08), (.09, .08, .02), k, .005, None, 1)
        t_([ht, (.33, 0, 1.0)], .012, st); b.loft([[(-.38 + .28 * t, w * math.cos(j * TAU / 10), .925 + h * math.sin(j * TAU / 10)) for j in range(10)] for t, w, h in ((0, .05, .016), (.15, .08, .026), (.45, .065, .026), (.75, .028, .02), (1, .015, .012))], k)
        b.lathe([(.082, -.004), (.085, 0), (.082, .004)], st, 20, T(-.07, -.045, .29) @ R(90, 'X')); b.box((-.30, -.05, .315), (.44, .010, .060), k, .004, None, 1); t_([(-.12, .05, .27), (-.20, .17, .012)], .008, st, 6); b.box((-.60, 0, .66), (.02, .05, .035), mat('Reflector_Red', (.45, .03, .02), .25), .006, None, 1)
        t_([(-.40, s_, .73) for s_ in (.05, -.05)] , .005, st, 5); b.box((-.56, 0, .735), (.34, .13, .012), st, .003, None, 1)
        for s in (1, -1): t_([(-.68, s * .06, .73), (-xw, s * .055, zc)], .005, st, 5)
        cb = mat('Lock_Cable', (.05, .07, .13), .4); t_([(-.24 + .10 * math.cos(a), .02 + .05 * math.sin(a), .55 + .11 * math.sin(a * .5)) for a in (i * TAU / 14 for i in range(15))], .007, cb, 6)
        if basket:
            for z in (.80, .88, .96, 1.02): t_([(.45, -.15, z), (.68, -.16, z), (.70, 0, z), (.68, .16, z), (.45, .15, z), (.45, -.15, z)], .004, k, 4)
            for i in range(6): y = -.15 + i * .06; t_([(.68, y, .80), (.695, y, 1.02)], .003, k, 4); t_([(.45, y, .80), (.68, y, .80)], .003, k, 4)
        return b, []
    return f
def kick_scooter():
    """Electric kick scooter on its stand, no maker's marks."""
    b = P('Kick_Scooter'); k, g = black(), worn('Scooter_Grey', (.17, .18, .19), .45, .3, 105, grime=.5, chips=.15, **small); st = alu(); acc = mat('Scooter_Lime', (.42, .62, .10), .45); M = R(-6, 'X')
    for x in (-.42, .47): b.lathe([(.045, -.024), (.098, -.024), (.110, -.012), (.110, .012), (.098, .024), (.045, .024)], k, 24, M @ T(x, 0, .112) @ R(90, 'X')); b.lathe([(.05, -.028), (.05, .028)], g, 16, M @ T(x, 0, .112) @ R(90, 'X'))
    b.loft([[(x, y, z) for y, z in rounded([(-.075, .10), (.075, .10), (.075, .165), (-.075, .165)], .015, 3)] for x in (-.34, .30)], g, M=M); b.box((-.02, 0, .168), (.56, .125, .006), k, .002, M); b.box((-.02, .0765, .132), (.50, .004, .022), acc, .001, M); b.box((-.02, -.0765, .132), (.50, .004, .022), acc, .001, M)
    b.tube([(.28, 0, .14), (.36, 0, .20), (.42, 0, .30)], [.040, .038, .034], g, 12, M); b.tube([(.415, 0, .24), (.345, 0, 1.13)], [.030, .024], g, 14, M)
    for s in (1, -1): b.tube([(.425, s * .040, .27), (.47, s * .040, .112)], .013, g, 8, M); b.tube([(.345, s * .03, 1.135), (.325, s * .25, 1.15)], .012, k, 8, M); b.tube([(.335, s * .14, 1.142), (.325, s * .25, 1.15)], .017, k, 10, M); b.tube([(.36, s * .16, 1.135), (.375, s * .23, 1.125)], .006, st, 6, M)
    b.box((.35, 0, 1.15), (.07, .09, .035), k, .010, M); b.box((.385, 0, 1.02), (.03, .045, .05), mat('Bike_Lamp_Off', (.7, .7, .68), .2), .008, M); b.tube([(-.42, 0, .235), (-.52, 0, .20), (-.555, 0, .15)], .030, k, 6, M, ref=(0, 1, 0), flat=.2); b.box((-.545, 0, .20), (.012, .05, .03), mat('Reflector_Red', (.45, .03, .02), .25), .003, M); b.tube([(-.05, .06, .11), (-.10, .15, .008)], .008, st, 6); return b, []

# ------------------------------------------------------------------ boxes, cases, planters
def scrawl(p, x, w, h, z0, seed, m, side=1, n=3):   # a sprayed line on a face looking along +-x: loops, not letters
    r = random.Random(seed); y0 = -w / 2; pts = []; t = 0
    while t < 1: a = t * n * TAU; pts.append((y0 + w * t + .10 * w * math.sin(a), z0 + h * (.5 + .42 * math.sin(a * 1.0 + 1.1) * (1 - .35 * math.sin(t * 5 + seed))))); t += .022
    L, Rr = [], []
    for i, (y, z) in enumerate(pts):
        (a, b), (c, d) = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]; l = math.hypot(c - a, d - b) or 1; q = .011 * (1 + .35 * math.sin(i * .6)); nx, nz = -(d - b) / l * q, (c - a) / l * q; L.append((x, side * (y + nx), z + nz)); Rr.append((x, side * (y - nx), z - nz))
    k = len(pts); p.add(L + Rr, [(i, k + i, k + i + 1, i + 1) for i in range(k - 1)], m, solid=False)
def cabinet(kind):
    def f():
        """Power cabinet of pale plastic on a concrete foot: grime, torn papers, a sprayed line."""
        b = P('Power_Cabinet_' + kind.upper()); a = kind == 'a'; m = worn('Cabinet_Shell_' + kind, (.62, .61, .55) if a else (.40, .43, .43), .55, 0 if a else .1, 107 + a, tile=(1.5, 1.5), px=(512, 512), grime=.95, chips=.12 if a else .4, streak=.75, mottle=.12); hx, hy, H = .17, .40 if a else .30, 1.32 if a else 1.05; g = steel()
        b.box((0, 0, .07), (2 * hx + .06, 2 * hy + .06, .14), S.concrete(), .012); b.box((0, 0, .14 + (H - .14) / 2), (2 * hx, 2 * hy, H - .14), m, .010); b.loft([[(x, y, z) for x, z in ((-hx - .03, H), (hx + .03, H), (hx + .03, H + .02), (0, H + .055), (-hx - .03, H + .03))] for y in (-hy - .03, hy + .03)], m); n = 2 if a else 1
        for i in range(n):
            y = 0 if n == 1 else (i * 2 - 1) * hy / 2; w = 2 * hy / n - .03; b.box((hx + .006, y, .16 + (H - .20) / 2), (.014, w, H - .22), m, .004)
            for j in range(5): b.box((hx + .0145, y, .30 + j * .026), (.005, w * .62, .010), dark(), .001, None, 1)
            b.box((hx + .018, y + w * .36, .72), (.014, .028, .11), dark(), .003)
            for z in (.32, H - .22): b.lathe([(.010, z - .045), (.010, z + .045)], g, 8, T(hx + .008, y - w / 2 - .002))
        ye = mat('Warning_Yellow', (.80, .62, .05), .5); x = hx + .0142; q = hy / 2 if n == 2 else 0; b.add([(x, q - .055, H - .30), (x, q + .055, H - .30), (x, q, H - .205)], [(0, 1, 2)], ye, solid=False); k = mat('Warning_Black', (.03, .03, .03), .6); bolt = [(-.006, .068), (.008, .068), (.001, .045), (.012, .045), (-.010, .012), (-.003, .036), (-.013, .036)]; b.add([(x + .0006, q + y, H - .30 + z) for y, z in bolt], [(0, 6, 2, 1), (6, 5, 2), (5, 4, 3, 2)], k, solid=False)
        rag(b, (x + .001, -q if q else -.10, .72), .20, .28, 41 + a); rag(b, (x + .0016, (-q if q else -.02) + .05, .56), .13, .16, 43 + a); rag(b, (-hx - .001, .08, .80), .22, .30, 45 + a, -1)
        scrawl(b, x + .0022, .46 if a else .34, .24, .40, 3 + a, mat('Spray_Black' if a else 'Spray_Blue', (.05, .05, .055) if a else (.08, .14, .36), .6)); scrawl(b, -hx - .0022, .50 if a else .36, .30, .45, 5 + a, mat('Spray_Red' if a else 'Spray_Black', (.45, .07, .08) if a else (.05, .05, .055), .6), -1)
        return b, []
    return f
def timetable_case():
    """Glazed notice case on two legs beside a stop: rows of short strokes stand in for the timetable."""
    b, k = P('Timetable_Case'), []; g = worn('Case_Grey', (.33, .345, .355), .45, .3, 109, grime=.6, chips=.2, streak=.5, tile=(1., 2.), px=(256, 512)); w, z0, z1 = .82, .82, 1.92; zc = (z0 + z1) / 2
    for s in (1, -1): b.box((0, s * (w / 2 + .02), .99), (.05, .04, 1.98), g, .006); b.box((0, s * (w / 2 + .02), .005), (.12, .10, .010), g, .002)
    b.box((0, 0, zc), (.025, w, z1 - z0), mat('Case_Back', (.70, .70, .67), .7), .002)
    for z in (z0, z1): b.box((0, 0, z), (.075, w + .02, .045), g, .006)
    for s in (1, -1): notice(b, (s * .0145, -.20 * s, zc + .08), .36, .66, s); notice(b, (s * .0145, .20 * s, zc + .20), .34, .42, s); notice(b, (s * .0145, .19 * s, zc - .28), .30, .24, s)
    e = P('Timetable_Case_Glass'); [e.box((s * .032, 0, zc), (.004, w - .005, z1 - z0 - .05), S.glass(), 0) for s in (1, -1)]; k.append(e); rag(b, (.0375, .26, z0 + .02), .10, .05, 47); return b, k
def planter_shrub():
    """Square concrete tub with a clipped evergreen, as shops here put beside their doors."""
    b = P('Planter_Shrub'); m = F.stone('Tub_Concrete', (.52, .51, .48), 111, grime=.85, fleck=.22, chips=.15); B = lambda h, z: [(x, y, z) for x, y in rounded(rect(h, h), .03, 3)]; b.loft([B(.235, 0), B(.24, .01), B(.29, .47), B(.30, .475), B(.30, .54), B(.29, .55), B(.245, .55), B(.24, .54), B(.235, .47)], m); b.box((0, 0, .475), (.47, .47, .03), worn('Soil', (.15, .11, .08), .95, 0, 69, tile=(1., 1.), px=(256, 256), grime=.2, chips=0, fleck=.5, mottle=.25), .006)
    g = (twig('Leaf_Box_Dark', (.10, .18, .075)), twig('Leaf_Box_Light', (.17, .26, .10))); b.tube([(0, 0, .48), (.01, .005, .72)], .018, mat('Stem_Brown', (.23, .16, .11), .9), 7); shrub(b, 0, 0, .86, .25, .25, .28, 520, g, 81); r = random.Random(5)
    for i in range(7): dead(b, r, r.uniform(-.18, .18), r.uniform(-.18, .18), .49, .05, twig('Leaf_Brown', LEAVES[0][1]))
    crumple(b, r, .16, -.14, .022, mat('Litter_White', (.78, .77, .72), .75)); return b, []

# ------------------------------------------------------------------ pigeons
def pigeon(b, M, pose, tone):
    """Rock dove about 33 cm long, facing +X: grey, two dark wing bars, green neck. About 420 triangles."""
    g = {0: ('Pigeon_Grey', (.42, .44, .48)), 1: ('Pigeon_Dark', (.22, .23, .26)), 2: ('Pigeon_Pale', (.58, .57, .55))}[tone]; m = mat(*g, .75); d = mat('Pigeon_Bar', (.09, .09, .10), .7); n_ = mat('Pigeon_Neck', (.13, .25, .20), .38, .2); hd = mat('Pigeon_Head', (.25, .27, .32), .7); pk = mat('Pigeon_Leg', (.55, .20, .18), .7); peck = pose == 'peck'; tip = R(18 if peck else -14, 'Y'); B = M @ T(0, 0, .115) @ tip; k = 10
    ring = lambda x, z, ry, rz: [(x, ry * math.cos(i * TAU / k), z + rz * math.sin(i * TAU / k)) for i in range(k)]
    b.loft([ring(-.215, .004, .024, .004), ring(-.13, .004, .026, .010), ring(-.085, .004, .040, .030), ring(-.02, 0, .056, .052), ring(.04, .002, .056, .056), ring(.085, .012, .040, .044)], m, M=B)
    pts = [(.060, 0, .020), (.095, 0, .045), (.115, 0, .020), (.135, 0, -.035)] if peck else [(.050, 0, .025), (.085, 0, .068), (.088, 0, .105), (.098, 0, .128)]; b.tube(pts, [.044, .034, .024, .021], n_, 9, B); e = V(pts[-1]); u = V((.55, 0, -.85)) if peck else V((.97, 0, .10)); h = e + u * .006; Q = B @ T(*h) @ u.to_track_quat('X', 'Z').to_matrix().to_4x4()
    b.loft([[(x, r * math.cos(i * TAU / 9), r * math.sin(i * TAU / 9)) for i in range(9)] for x, r in ((-.024, .006), (-.012, .021), (.004, .0225), (.018, .015), (.024, .006))], hd, M=Q); b.loft([[(x, r * math.cos(i * TAU / 5), r * math.sin(i * TAU / 5) - .003) for i in range(5)] for x, r in ((.018, .0065), (.030, .0045), (.044, .001))], mat('Pigeon_Beak', (.12, .11, .11), .5), M=Q)
    for s in (1, -1):
        b.lathe([(.0045, 0), (.003, .003)], mat('Pigeon_Eye', (.75, .28, .05), .2), 6, Q @ T(.005, s * .0205, .004) @ R(-90 * s, 'X')); W = [(.055, .010), (.045, .038), (-.01, .046), (-.08, .026), (-.165, .004), (-.10, -.008), (-.02, -.022), (.035, -.016)]; w = lambda x, z: s * (.0585 * math.sqrt(max(.05, 1 - ((x - .01) / .155) ** 2)) + .004); vs = [(x, w(x, z), z + .004) for x, z in W] + [(x, w(x, z) - s * .010, z + .002) for x, z in W]; q = len(W); b.add(vs, [tuple(range(q)), tuple(range(2 * q - 1, q - 1, -1))] + [(i, q + i, q + (i + 1) % q, (i + 1) % q) for i in range(q)], m, M=B)
        for x0 in (-.052, -.088): b.add([(x, w(x, z) + s * .0014, z + .004) for x, z in ((x0, -.010), (x0 + .013, -.013), (x0 - .004, .032 - (.004 if x0 < -.06 else 0)), (x0 - .017, .028 - (.006 if x0 < -.06 else 0)))], [(0, 1, 2, 3)], d, M=B, solid=False)
        step = .022 * s if pose == 'walk' else 0; b.tube([(.004, s * .020, .080), (.002 + step, s * .021, .040), (.006 + step, s * .021, .004)], .0042, pk, 5, M)
        for t in (-32, 0, 32, 180): c = math.radians(t); l = .030 if t != 180 else .014; b.tube([(.006 + step, s * .021, .004), (.006 + step + l * math.cos(c), s * .021 + l * math.sin(c), .003)], .0028, pk, 3, M)
def pigeons(seed, n, rad):
    def f():
        b = P('Pigeons'); r = random.Random(seed); at = []
        while len(at) < n:
            x, y = r.uniform(-rad, rad), r.uniform(-rad, rad)
            if math.hypot(x, y) < rad and all(math.hypot(x - u, y - v) > .44 for u, v in at): at.append((x, y))
        for i, (x, y) in enumerate(at): pigeon(b, T(x, y) @ R(r.random() * 360, 'Z'), ('peck', 'stand', 'walk')[(i + seed) % 3], (0, 0, 1, 0, 2)[(i * 2 + seed) % 5])
        return b, []
    return f

def tree_young(f, k=.70):
    """A younger, thinner street lime, as photos magheru_north/07 and 13 show on the west pavement: the winter lime of street.py at 0.7 of its size."""
    import struct, json, array
    raw = open(os.path.join(OUT, 'street_tree_linden_winter.glb'), 'rb').read(); n = struct.unpack('<I', raw[12:16])[0]; j = json.loads(raw[20:20 + n]); body = bytearray(raw[28 + n:])
    for e in j['nodes'] + j['meshes']: e['name'] = 'Tree_Linden_Young_Winter'
    for i in {p['attributes']['POSITION'] for m in j['meshes'] for p in m['primitives']}:
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0); q = array.array('f', bytes(body[o:o + 12 * a['count']])); q = array.array('f', [c * k for c in q]); body[o:o + 12 * a['count']] = q.tobytes(); a['min'], a['max'] = [min(q[c::3]) for c in range(3)], [max(q[c::3]) for c in range(3)]
    h = json.dumps(j, separators=(',', ':')).encode(); h += b' ' * (-len(h) % 4); open(f, 'wb').write(struct.pack('<4sIIII', b'glTF', 2, 28 + len(h) + len(body), len(h), 0x4E4F534A) + h + struct.pack('<II', len(body), 0x004E4942) + bytes(body))

ITEMS = dict(lamp_twin_arm=lamp_twin_arm, island_mast=island_mast, slim_post=slim_post(), slim_post_leaning=slim_post(11.), bollard_leaning=bollard_leaning, bollard_stub=bollard_stub, pole_papers_a=pole_papers(2, 9), pole_papers_b=pole_papers(7, 14), pole_box=pole_box, patch_a=patch(1, 1.5, .9, True), patch_b=patch(2, .8, .7, False), patch_c=patch(3, 2.6, .55, True),
    leaves_kerb_a=leaves_kerb(1, 150), leaves_kerb_b=leaves_kerb(5, 80), leaves_loose_a=leaves_loose(2, 60, .95), leaves_loose_b=leaves_loose(9, 26, .8), litter_a=litter(1), litter_b=litter(4), waste_bags=waste_bags, bicycle_black=bike((.06, .06, .065)), bicycle_red=bike((.42, .06, .05), True), kick_scooter=kick_scooter,
    cabinet_a=cabinet('a'), cabinet_b=cabinet('b'), timetable_case=timetable_case, planter_shrub=planter_shrub, pigeons_a=pigeons(3, 6, .95), pigeons_b=pigeons(8, 3, .55), tree_linden_young_winter=tree_young, **{'name_plate_' + k: name_plate(k) for k in NAMES})
def clear(): F.clear()
def build(names):
    os.makedirs(OUT, exist_ok=True)
    for nm in names or ITEMS:
        if ITEMS[nm] is tree_young: tree_young(os.path.join(OUT, 'street3_%s.glb' % nm)); print('BUILT', nm, '(from the winter lime)'); continue
        t0 = time.time(); clear(); b, kids = ITEMS[nm](); o = b.make()
        for e in kids: e.make(o)
        f = os.path.join(OUT, 'street3_%s.glb' % nm); bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', export_yup=True, export_apply=True, export_extras=True, export_animations=False, export_image_format='JPEG', export_image_quality=88); print('BUILT %-28s %6.2f MB %5.1f s' % (nm, os.path.getsize(f) / 1e6, time.time() - t0), flush=True)
def load(nm): old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, ('' if nm.startswith('street') else 'street3_') + nm + '.glb')); return [o for o in bpy.data.objects if o not in old]
def check(names):
    """The faults street.py looks for, on these files."""
    keep, load0, old = S.ITEMS, S.load, S.os.path.join; S.ITEMS = dict.fromkeys(names or ITEMS); S.load = load; S.os.path.join = lambda *a: old(*[p.replace('street_', 'street3_', 1) if isinstance(p, str) and p.startswith('street_') and p.endswith('.glb') else p for p in a])
    try: S.check()
    finally: S.os.path.join = old; S.ITEMS = keep; S.load = load0
SHEETS = {'1': dict(width=9.6, look=(0, 1.15), elev=14, post=(-4.6, 0), items=[('bicycle_black', -3.4, 1.7, 80), ('bicycle_red', -1.5, 1.7, 70), ('kick_scooter', .2, 1.6, 60), ('timetable_case', 1.6, 1.6, 20), ('planter_shrub', 2.9, 1.5, 20), ('cabinet_a', 4.1, 1.5, 20), ('cabinet_b', 4.1, -.2, 25), ('slim_post', -4.0, 0, 0), ('slim_post_leaning', -3.6, 0, 90), ('bollard_leaning', -3.0, 0, 90), ('bollard_stub', -2.5, 0, 0), ('waste_bags', -1.6, .1, 60), ('litter_a', -.4, 0, 0), ('litter_b', .9, 0, 0), ('pigeons_a', 2.4, -.1, 0), ('leaves_kerb_a', -3.2, -1.2, 0), ('leaves_loose_a', -.9, -1.4, 0), ('patch_a', 1.1, -1.4, 0), ('patch_b', 2.7, -1.5, 0)]),
    '2': dict(width=17, look=(0, 6.0), elev=8, post=(-7.6, 0), items=[('lamp_twin_arm', -5.0, 0, 0), ('island_mast', -1.2, 0, 30), ('street2_lamp_single_arm', 2.4, 0, 60), ('pole_box', 2.4, 0, 60), ('pole_papers_b', 2.4, 0, 60), ('name_plate_catargiu', 2.4, 0, 10), ('street2_lamp_single_arm', 5.4, 0, 60), ('pole_papers_a', 5.4, 0, 60), ('name_plate_dacia', 5.4, 0, 0)]),
    '3': dict(width=4.4, look=(.1, 2.75), elev=4, post=(-2.05, 0), items=[('name_plate_romana', -1.5, 0, 0), ('name_plate_magheru', -.5, 0, 0), ('name_plate_catargiu', .5, 0, 0), ('name_plate_mendeleev', 1.5, 0, 0)]),
    '4': dict(width=4.4, look=(0, .75), elev=22, post=(-2.05, 0), items=[('pigeons_a', -1.0, -.3, 0), ('pigeons_b', 1.0, .4, 0), ('litter_a', 1.3, -.6, 0), ('leaves_kerb_a', -.2, .9, 90), ('patch_b', .2, -.6, 0)])}
def sheet(which):
    s = SHEETS[which]; clear(); S.load = load; sc = S.stage(s['items']); S.gpu(sc); sc.cycles.time_limit = 15; sc.render.resolution_x, sc.render.resolution_y = 1600, 900; S.ref_post(*s['post']); e = math.radians(s['elev']); tx, tz = s['look']; tgt = V((tx, 0, 0)) + V((0, math.sin(e), math.cos(e))) * tz; os.makedirs(REN, exist_ok=True); S.shoot(sc, os.path.join(REN, 'street3_sheet_%s.png' % which), tgt + V((0, -math.cos(e), math.sin(e))) * 90, tgt, s['width'])
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['--build']
    if a[0] == '--build': build(a[1:])
    elif a[0] == '--check': check(a[1:])
    elif a[0] == '--sheet': sheet(a[1])
