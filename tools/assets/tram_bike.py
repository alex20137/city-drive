"""A low-floor tram in sections and a bicycle with its rider. All geometry made here, no real make or livery.

  Blender -b -P tram_bike.py -- build                 -> unreal/import/assets/traffic_tram_front|tram_middle|tram_power|tram_rear|bike.glb
  Blender -b -P tram_bike.py -- render <out.png>      a picture of them

A tram is 27 m long: front, three middles, rear, 5.4 m each. Every section stands on its own middle, so the game can bend the tram
along its track. Same axes, materials and part names as traffic.py; bring them in with Content/Python/import_tram_bike.py."""
import bpy, math, os, sys
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import traffic as t
from traffic import add, join, mesh, rbox, tube, prism, rect, fillet, person, RY, RZ, OUT

HALF, W = 2.7, 2.35 / 2


def skin(cab):
    """The painted body with its dark band of windows: one outline seen from above, carried up through the heights."""
    back, sides = -HALF + .14, [-2.5, -2.38, -1.32, -1.2, -.10, .02, 1.08, 1.2]
    plan = [(back, W)] + [(x, W) for x in sides]
    if cab:
        plan += [(1.75, W), (2.0, W - .02), (2.25, W - .09), (2.45, W - .22), (2.6, W - .42), (2.68, W - .72)]
    else:
        plan += [(2.42, W), (HALF - .14, W)]
    n = len(plan)
    plan = plan + [(x, -y) for x, y in reversed(plan)]
    rows = [(.20, .05), (.26, .01), (.80, 0), (1.06, 0), (1.14, 0), (2.50, .015), (2.58, .02), (2.86, .04), (3.02, .10), (3.12, .22), (3.17, .42)]
    v, f, m = [], [], []
    names = ['CarPaint', 'TrimGloss', 'Trim']
    for z, inset in rows:
        for x, y in plan:
            k = max(0., (x - 1.2) / 1.5) if cab else 0
            rake = k * (.62 * max(0., (z - 1.0) / 2.2) ** 1.5 + .10 * max(0., (.8 - z) / .6))
            v.append((x - rake - (inset * k if cab else 0), y * (1 - inset / W), z))
    N = len(plan)
    for r in range(len(rows) - 1):
        z0, z1 = rows[r][0], rows[r + 1][0]
        for i in range(N - 1):
            j = i if i < n else N - 2 - i   # the same place on the other side
            x0, x1 = plan[j][0], plan[j + 1][0] if j + 1 < n else plan[j][0]
            nose = cab and i >= n - 6 and i < n + 5
            pillar = not nose and abs(x1 - x0) < .2
            look = 0
            if r == 0: look = 2
            elif 1.14 <= z0 and z1 <= 2.5: look = 1
            elif 1.06 <= z0 and z1 <= 2.58: look = 1
            if nose and z0 >= 1.06 and z1 <= 2.86: look = 1
            door = not nose and not pillar and abs((x0 + x1) / 2 + .71) < .1 and 0 < r < 4
            if door: look = 1
            f.append([r * N + i, r * N + i + 1, (r + 1) * N + i + 1, (r + 1) * N + i]); m.append(look)
    top = (len(rows) - 1) * N
    f.append([top + i for i in range(N)]); m.append(0)                      # roof
    f.append(list(range(N))); m.append(2)                                   # floor
    f.append([r * N for r in range(len(rows))] + [r * N + N - 1 for r in reversed(range(len(rows)))]); m.append(2)   # back wall
    return mesh(v, f, names, m)


def frames():
    """Door edges and window pillars, just proud of the glass."""
    out = []
    for s in (1, -1):
        for x in (-2.44, -1.26, -.04, 1.14):
            out.append(rbox((x, s * (W - .004), 1.82), (.07, .03, 1.42), .008, 'Trim', seg=1))
        for x in (-1.32, -.10):
            out.append(rbox((x, s * W, 1.42), (.03, .03, 2.24), .008, 'Rubber', seg=1))
        out.append(rbox((-.71, s * W, 1.42), (.025, .03, 2.24), .008, 'Rubber', seg=1))
        out.append(rbox((-.35, s * (W + .002), .96), (4.2, .012, .05), .004, 'Trim', seg=1))
    return out


def under(bogie):
    out = [rbox((0, 0, .30), (5.0, 2.05, .30), .04, 'Underbody', seg=1)]
    if bogie:
        out.append(rbox((0, 0, .28), (2.7, 2.0, .30), .05, 'Underbody', seg=1))
        for x in (-.9, .9):
            for s in (1, -1):
                out.append(t.moved(t.lathe([(.001, -.05), (.29, -.05), (.30, -.04), (.30, .04), (.29, .05), (.001, .05)], 24, 'RimDark'), (x, s * .72, .30)))
    return out


def roof(cab, pantograph):
    out = [rbox((-.4 if cab else 0, 0, 3.26), (2.9 if cab else 4.2, 1.5, .28), .07, 'CarPaint', seg=2)]
    if pantograph:
        out = [rbox((-1.5, 0, 3.26), (1.6, 1.5, .28), .07, 'CarPaint', seg=2), rbox((.9, 0, 3.24), (1.7, 1.2, .08), .02, 'Trim', seg=1)]
        for s in (1, -1):
            out += [tube([(.3, s * .45, 3.30, .02, .02), (1.75, s * .30, 4.35, .018, .018)], 'Trim', 8, 1), tube([(1.75, s * .30, 4.35, .014, .014), (.75, s * .25, 5.35, .014, .014)], 'Trim', 8, 1)]
        out += [tube([(1.75, -.32, 4.35, .02, .02), (1.75, .32, 4.35, .02, .02)], 'Trim', 8, 1)]
        out += [tube([(x, -.85, 5.28, .014, .014), (x, -.55, 5.39, .016, .016), (x, .55, 5.39, .016, .016), (x, .85, 5.28, .014, .014)], 'Trim', 8, 3) for x in (.65, .85)]
    return out


def bellows(*ends):
    out = []
    for s in ends:
        for i in range(3):
            out.append(rbox((s * (HALF - .115 + .05 * i), 0, 1.70), (.045, 2.16 - .05 * (i % 2), 2.66), .02, 'Rubber', seg=1))
    return out


def section(kind):
    cab = kind in ('front', 'rear')
    ms = [skin(cab)] + frames() + under(True) + roof(cab, kind == 'power') + (bellows(-1) if cab else bellows(1, -1))
    lamps = []
    if cab:
        ms += [rbox((2.62, 0, .50), (.16, 1.5, .24), .06, 'Trim', seg=2)]
        for s in (1, -1):
            ms.append(rbox((2.50, s * .78, .84), (.18, .46, .20), .05, 'LampHousing', RZ(-s * 24), 2))
            lamps += [t.moved(prism([(.055 * math.cos(a * math.tau / 20), .055 * math.sin(a * math.tau / 20)) for a in range(20)], 'x', -.012, .012, 'HeadlightEmissive' if kind == 'front' else 'TaillightEmissive'), (2.60 - .05 * k, s * (.70 + .13 * k), .84), RZ(-s * 24).to_4x4()) for k in (0, 1)]
            if kind == 'front':
                ms += [tube([(1.75, s * 1.14, 2.70, .02, .02), (2.02, s * 1.34, 2.70, .02, .02), (2.06, s * 1.36, 2.45, .02, .02)], 'Trim', 8, 4), rbox((2.07, s * 1.36, 2.22), (.09, .20, .44), .035, 'Trim', None, 2)]
        if kind == 'front':
            ms.append(rbox((2.09, 0, 2.70), (.03, 1.3, .20), .01, 'DisplayDark', RY(-22), 1))
    if kind == 'rear':   # looks the other way
        back = Matrix.Rotation(math.pi, 4, 'Z')
        ms = [t.moved(m, m=back) for m in ms]
        lamps = [t.moved(m, m=back) for m in lamps]
    body = add('Body', ms, ang=30)
    if lamps: add('Lights_Head' if kind == 'front' else 'Lights_Tail', lamps, parent=body)


def hoop(x, r):
    turn = RZ(90).to_4x4()
    ms = [t.moved(t.torus(r - .017, .017, 'Tyre', 40, 8), (x, 0, r), turn), t.moved(t.torus(r - .040, .010, 'Rim', 40, 6), (x, 0, r), turn), t.moved(t.lathe([(.001, -.045), (.022, -.045), (.022, .045), (.001, .045)], 12, 'Chrome'), (x, 0, r))]
    for i in range(18):
        a = i * math.tau / 18
        s = .02 * (1 if i % 2 else -1)
        ms.append(tube([(x, s, r, .0016, .0016), (x + (r - .04) * math.cos(a), 0, r + (r - .04) * math.sin(a), .0016, .0016)], 'Chrome', 4, 1))
    return ms


def bike():
    r, xr, xf = .335, -.52, .53
    crank, seat, head, fork = (-.09, 0, .29), (-.24, 0, .80), (.36, 0, .84), (.40, 0, .70)
    bar = lambda a, b, w, m='CarPaint': tube([(*a, w, w), (*b, w, w)], m, 10, 1)
    ms = hoop(xr, r) + hoop(xf, r)
    ms += [bar(crank, seat, .016), bar(crank, fork, .019), bar(seat, head, .015), bar(head, fork, .019), bar(seat, (-.265, 0, .90), .013, 'Chrome')]
    for s in (1, -1):
        ms += [bar((crank[0], s * .03, crank[2]), (xr, s * .055, r), .009), bar((seat[0], s * .02, seat[2] - .04), (xr, s * .055, r), .008), tube([(.405, s * .02, .69, .013, .013), (.42, s * .05, .64, .013, .013), (xf, s * .055, r, .009, .009)], 'CarPaint', 8, 3)]
        ms += [tube([(.34, 0, .97, .012, .012), (.35, s * .14, .99, .012, .012), (.27, s * .27, 1.01, .012, .012), (.18, s * .29, 1.01, .012, .012)], 'Chrome', 8, 4), bar((.24, s * .285, 1.01), (.15, s * .29, 1.01), .017, 'Rubber')]
        ms += [bar((crank[0], s * .06, crank[2]), (crank[0] + s * .15, s * .075, crank[2] - s * .06), .010, 'Chrome'), rbox((crank[0] + s * .15, s * .12, crank[2] - s * .06), (.09, .09, .022), .008, 'Trim', seg=1)]
        ms += [tube([(xr + .1, s * .06, .73, .005, .005), (xr - .24, s * .06, .73, .005, .005), (xr, s * .05, r, .005, .005)], 'Trim', 6, 2)]
    ms += [bar((.345, 0, .84), (.34, 0, .97), .014, 'Chrome'), tube([(-.40, 0, .915, .07, .02), (-.30, 0, .925, .055, .025), (-.12, 0, .92, .02, .015)], 'Seat', 12, 4), t.moved(t.lathe([(.001, .032), (.09, .032), (.09, .037), (.001, .037)], 24, 'RimDark'), (crank[0], -.08, crank[2])), rbox((xr - .06, 0, .74), (.34, .13, .012), .004, 'Trim', seg=1)]
    for x, a0, a1 in ((xr, 20, 185), (xf, 25, 150)):
        ms.append(tube([(x + (r + .015) * math.cos(math.radians(a0 + (a1 - a0) * i / 10)), 0, r + (r + .015) * math.sin(math.radians(a0 + (a1 - a0) * i / 10)), .024, .004) for i in range(11)], 'Trim', 8, 1))
    body = add('Body', ms)
    add('Rider', person((-.25, 0, .98), (-.14, 0, 1.28), (-.02, 0, 1.52), (.05, 0, 1.68), (-.04, .18, 1.45), (.05, .30, 1.21), (.19, .28, 1.05), (.12, .10, .76), (.0, .11, .37), (.13, .12, .33)), parent=body, ang=50)
    add('Lights_Head', rbox((.40, 0, .92), (.03, .05, .05), .01, 'HeadlightEmissive'), parent=body)
    add('Lights_Tail', rbox((xr - .25, 0, .70), (.02, .06, .035), .008, 'TaillightEmissive'), parent=body)


MADE = {'tram_front': lambda: section('front'), 'tram_middle': lambda: section('middle'), 'tram_power': lambda: section('power'), 'tram_rear': lambda: section('rear'), 'bike': bike}


def build():
    for name, make in MADE.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        t.PAINT = (.72, .40, .05) if name != 'bike' else (.02, .06, .05)
        make()
        lo, hi, tris = Vector((9e9,) * 3), Vector((-9e9,) * 3), 0
        for o in bpy.context.scene.objects:
            o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
            for q in o.data.vertices:
                for k in range(3): lo[k] = min(lo[k], q.co[k]); hi[k] = max(hi[k], q.co[k])
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'traffic_%s.glb' % name), export_format='GLB', export_yup=True, export_apply=False, export_animations=False)
        print('BUILT %-12s %6d tris, from %s to %s' % (name, tris, [round(q, 2) for q in lo], [round(q, 2) for q in hi]))


def render(out):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    for i, n in enumerate(('tram_front', 'tram_middle', 'tram_power', 'tram_middle', 'tram_rear')): t.load(n, Vector((-5.4 * i, 3.0, 0)))
    t.load('bike', Vector((3.2, -1.6, 0)), -35); t.load('bike', Vector((1.0, -1.4, 0)), 140); t.load('hatchback', Vector((-3.5, -1.0, 0)), -20)
    sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'MATERIAL'; sc.display.shading.show_cavity = True; sc.display.shading.show_shadows = True
    sc.render.resolution_x, sc.render.resolution_y = 1600, 800; sc.render.filepath = out
    t.aim((8.5, -10.5, 2.9), (-2.5, 1.2, 1.35), 32); bpy.ops.render.render(write_still=True)


A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['build']
build() if A[0] == 'build' else render(A[1])
