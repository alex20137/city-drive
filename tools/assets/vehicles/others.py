"""Bus, trolleybus, tram, scooters and bicycle."""
import sys, math, bpy
import lib as t
from lib import *
sys.modules['traffic'] = t
import tram_old
def bus():
    t.bus(); return 12, 2.5
def trolley():
    t.bus(); P = [rbox((-1.2, 0, 3.20), (2.2, 1.5, .26), .06, 'Trim', seg=2), rbox((-.9, 0, 3.36), (1.1, 1.0, .12), .04, 'SatinMetal', seg=1)]
    for s in (1, -1): P += [tube([(-.7, s * .28, 3.42, .045, .045), (-1.5, s * .28, 3.66, .036, .036), (-6.6, s * .30, 5.42, .020, .020)], 'Trim', 10, 2), rbox((-6.66, s * .30, 5.47), (.20, .05, .07), .015, 'Trim', seg=1), tube([(-6.2, s * .30, 5.28, .006, .006), (-6.12, s * .32, 4.2, .006, .006), (-6.05, s * .42, 2.95, .006, .006)], 'Rubber', 5, 2)] + [rbox((-1.1, s * .28, 3.42), (.5, .10, .10), .02, 'Rust', seg=1)]
    P.append(rbox((-6.04, 0, 1.98 + .85), (.10, 1.1, .16), .03, 'Trim', seg=1)); add('Extra', P); return 12, 2.5
def tram(kind):
    """One section, 5.4 m of a low tram. Real windows with people behind them; the front is raked and glazed down to the waist."""
    cab = kind in ('front', 'rear'); W, H = 2.35, 3.16; side_door = 1 if kind == 'rear' else -1; X0, X1 = -2.56, (2.68 if cab else 2.56); sh = -(X0 + X1) / 2
    c = dict(L=X1 - X0, W=W, zb=.22, roof=1.0, drip=.16, fr=[0, .5, .9, 1], bl=1, sh=1, r1=.12, r2=.5, zs=lambda x: .95, zl=lambda x: 2.0, cr={5: .3, 0: .6}, ins=.02 if not cab else .07, tail=[(.2, X0), (3.1, X0)], nose=[(.2, X1), (3.1, X1)] if not cab else [(.2, 2.52), (.45, 2.66), (.95, 2.68), (1.5, 2.56), (2.4, 2.22), (3.0, 1.95)])
    c['st'] = ([(2.50, 3.14, 1, 1, .0)] if not cab else [(1.98, 2.98, 1, .84, .42, .03), (1.62, 3.12, 1, .96, .16), (1.1, 3.15, 1, 1, .02)]) + [(x, 3.16, 1, 1, 0) for x in ((1.2, 0) if not cab else (.2,))] + [(-1.2, 3.16, 1, 1, 0), (-2.50, 3.14, 1, 1, .0)]
    S = Shell(car_cage(c), fit=(X1 - X0, W, H)); T, G, X = [], [], []; body = bpy.data.objects.new('BodyTmp', None)
    S.cut(boolean(S.inner(.05), prism(rect(X0 + sh + .03, .36, X1 + sh - .12, 4), 'y', -2, 2), 'INTERSECT'), m='Interior', keep=.05)
    e = [X0 + sh + .10, -1.42, -.18, 1.06, X1 + sh - .10] if not cab else [X0 + sh + .10, -1.42, -.18, 1.02]; top, low = 2.62, 1.10
    for sg in (1, -1): lo, hi = sorted((sg * .5, sg * 2)); T.append(S.piece(prism(fillet(rect(e[0] - .04, low - .06, e[-1] + (.10 if not cab else .55), top + .05), .06), 'y', lo, hi), 'TrimGloss', out=.004, thick=.008, closed=True))
    band = T[-2:]; T = T[:-2]; tools = []
    for sg in (1, -1):
        lo, hi = sorted((sg * .5, sg * 2))
        for i, (a, b) in enumerate(zip(e, e[1:])):
            if sg == side_door and i == 1: m = (a + b) / 2; tools += [(rect(a + .07, .46, m - .05, 2.52), lo, hi), (rect(m + .05, .46, b - .07, 2.52), lo, hi)]
            else: tools.append((rect(a + .045, low, b - .045, top), lo, hi))
        if cab: tools.append(([(1.11, low - .05), (1.52, low - .05), (1.40, 2.45), (1.11, 2.45)], lo, hi))
    cut = join([prism(fillet(ccw(p), .05), 'y', lo, hi) for p, lo, hi in tools]); S.cut(cut, m='Trim', keep=.6); G.append(S.piece(cut, 'Glass', out=-.004, sheet=True)); T += [drop(boolean(b, recolour(cut, 'Trim'))) for b in band]
    a, b = e[1], e[2]; lo, hi = sorted((side_door * .6, side_door * 2)); S.cut(join([ring(fillet(rect(a, .34, b, 2.66), .04), .014, 'y', lo, hi), prism(rect((a + b) / 2 - .008, .34, (a + b) / 2 + .008, 2.66), 'y', lo, hi)]), .02, 'Rubber')
    S.cut(join([prism(rect(-4, z, 4, z + .008), 'y', -2, 2) for z in (.98,)]), .010, 'Rubber'); T += [S.piece(prism(rect(-4, .30, 4, .42), 'y', -2, 2), 'Trim', out=.004, thick=.012)]
    if cab:
        ws = [(1.0, 1.22), (.86, 2.50), (-.86, 2.50), (-1.0, 1.22)]; q = prism(fillet(ws, .10), 'x', 1.2, 4); mask = S.piece(prism(fillet([(1.1, 1.12), (1.0, 2.92), (-1.0, 2.92), (-1.1, 1.12)], .10), 'x', 1.5, 4), 'TrimGloss', out=.004, thick=.008, closed=True); S.cut(q, m='Trim'); G.append(S.piece(q, 'GlassFront', out=-.004, sheet=True)); T.append(drop(boolean(mask, recolour(q, 'Trim'))))
        T.append(S.piece(prism(rect(-.62, 2.60, .62, 2.80), 'x', 1.2, 4), 'BusDisplayEmissive', out=.006, thick=.004))
        T.append(S.piece(prism(rect(-2, .1, 2, .46), 'x', 1.9, 4), 'Trim', out=.008, thick=.02)); T += wiper(S, (.10, 1.24), (-.55, 1.75), 1.2, 4, .012)
        L = {k: [] for k in ('HeadlightEmissive', 'TaillightEmissive', 'BrakeLightEmissive', 'IndicatorLeftEmissive', 'IndicatorRightEmissive')}; swap = kind == 'rear'
        for sg in (1, -1):
            f = lambda p: ccw([(sg * u, v) for u, v in p]); hs = f([(.56, .70), (.92, .74), (.95, .90), (.58, .86)]); T.append(S.piece(prism(fillet(hs, .03), 'x', 1.6, 4), 'LampHousing', out=.004, thick=.02))
            ind = 'IndicatorLeftEmissive' if (sg > 0) != swap else 'IndicatorRightEmissive'; L[ind].append(S.piece(prism(f([(.83, .755), (.92, .765), (.935, .875), (.84, .865)]), 'x', 1.6, 4), ind, out=.008, thick=.012))
            if not swap:
                for y in (.63, .745): p = S.hit((9, sg * y, .79), (-1, 0, 0)); n = S.normal(p)[0]; M = Matrix.Translation(p + n * .012) @ Vector((0, 1, 0)).rotation_difference(n).to_matrix().to_4x4(); w = lathe([(.050, -.01), (.050, .004), (.045, .006), (.040, -.002), (.030, -.012), (.001, -.016)], 24, ['LampHousing', 'Reflector'], [0, 0, 1, 1, 1], face=1); w.transform(M); T.append(w); w = lathe([(.030, -.010), (.026, -.002), (.001, .002)], 20, 'HeadlightEmissive', face=1); w.transform(M); L['HeadlightEmissive'].append(w)
                T += [tube([(1.42, sg * 1.10, 2.62, .018, .018), (1.86, sg * 1.30, 2.66, .018, .018), (1.92, sg * 1.31, 2.45, .018, .018)], 'Trim', 8, 4), rbox((1.92, sg * 1.31, 2.22), (.09, .20, .42), .035, 'Trim', None, 2)]
            else: L['TaillightEmissive'].append(S.piece(prism(f([(.58, .72), (.68, .73), (.69, .86), (.59, .85)]), 'x', 1.6, 4), 'TaillightEmissive', out=.008, thick=.012)); L['BrakeLightEmissive'].append(S.piece(prism(f([(.70, .735), (.81, .745), (.82, .865), (.71, .855)]), 'x', 1.6, 4), 'BrakeLightEmissive', out=.008, thick=.012))
        for k, nm in (('HeadlightEmissive', 'Lights_Head'), ('TaillightEmissive', 'Lights_Tail'), ('BrakeLightEmissive', 'Lights_Brake'), ('IndicatorLeftEmissive', 'Indicator_L'), ('IndicatorRightEmissive', 'Indicator_R')): add(nm, L[k], S, parent=body)
        X += [rbox((1.75, 0, 1.02), (.5, 1.7, .22), .07, 'Interior'), rbox((.98, 0, 1.40), (.05, 2.1, 2.1), .02, 'Interior', seg=1)] + seat(1.18, 0, .88)
        if kind == 'front': b = 1.10; z = .88; X += [moved(q, (0, 0, 0)) for q in person((b, 0, z + .12), (b - .04, 0, z + .42), (b - .05, 0, z + .67), (b - .02, 0, z + .80), (b - .04, .17, z + .56), (b + .16, .25, z + .34), (b + .42, .19, 1.14), (b + .45, .1, z + .1), (b + .55, .1, z - .4), (b + .68, .1, z - .42), legs=False, fine=.4)]
    # under the floor, roof, joints
    T += [rbox((sh, 0, .30), (4.6, 2.0, .24), .03, 'Underbody', seg=1), rbox((0, 0, .26), (2.7, 1.9, .26), .05, 'Underbody', seg=1)] + [moved(lathe([(.001, -.05), (.29, -.05), (.30, -.04), (.30, .04), (.29, .05), (.001, .05)], 24, 'RimDark'), (x, s * .72, .30)) for x in (-.9, .9) for s in (1, -1)]
    if kind == 'power':
        T += [rbox((-1.5, 0, 3.27), (1.6, 1.5, .26), .07, 'CarPaint', seg=2), rbox((.9, 0, 3.24), (1.7, 1.2, .08), .02, 'Trim', seg=1)]
        for s in (1, -1): T += [tube([(.3, s * .45, 3.30, .02, .02), (1.75, s * .30, 4.35, .018, .018)], 'Trim', 8, 1), tube([(1.75, s * .30, 4.35, .014, .014), (.75, s * .25, 5.35, .014, .014)], 'Trim', 8, 1)]
        T += [tube([(1.75, -.32, 4.35, .02, .02), (1.75, .32, 4.35, .02, .02)], 'Trim', 8, 1)] + [tube([(x, -.85, 5.28, .014, .014), (x, -.55, 5.39, .016, .016), (x, .55, 5.39, .016, .016), (x, .85, 5.28, .014, .014)], 'Trim', 8, 3) for x in (.65, .85)]
    else: T += [rbox((-.5 if cab else 0, 0, 3.26), (2.7 if cab else 4.0, 1.5, .24), .07, 'CarPaint', seg=2)]
    for s in ((-1,) if cab else (1, -1)):
        x = (X0 + sh) if s < 0 else (X1 + sh); T += [rbox((x + s * (.03 + .05 * i), 0, 1.70), (.045, 2.12 - .06 * (i % 2), 2.62), .02, 'Rubber', seg=1) for i in range(3)]
    for sg in (1, -1):
        for x in (-2.0, -1.62 if sg != side_door else -2.0, .28, .72): X += [rbox((x, sg * .80, .84), (.40, .60, .06), .03, 'BusSeat', None, 1), rbox((x - .20, sg * .80, 1.16), (.06, .60, .60), .03, 'BusSeat', RY(-8), 1), rbox((x, sg * .80, .58), (.08, .4, .44), .01, 'Trim', seg=1)]
        X += [tube([(-2.4, sg * .42, 2.44, .016, .016), (.9 if cab else 2.4, sg * .42, 2.44, .016, .016)], 'BusPole', 8, 1)] + [tube([(x, sg * .42, .36, .016, .016), (x, sg * .42, 2.95, .016, .016)], 'BusPole', 8, 1) for x in (-1.38, -.22)]
    for i, (x, y, coat) in enumerate({'front': [(.28, .8, 'Bag')], 'middle': [(-2.0, .8, 'Jacket'), (.72, -.8, 'Shirt')], 'power': [(.28, -.8, 'Bag')], 'rear': [(-1.62, -.8, 'Jacket')]}[kind]):
        X += [moved(q, (0, y, 0)) for q in person((x - .06, 0, .96), (x - .10, 0, 1.24), (x - .11, 0, 1.47), (x - .07, 0, 1.60), (x - .11, .17, 1.37), (x + .04, .23, 1.13), (x + .24, .10, 1.04), (x + .3, .1, .9), (x + .3, .1, .5), (x + .4, .1, .46), legs=False, coat=coat, fine=.3)]
    ob = add('Body', [S.out] + T, S, uvs={'BusDisplayEmissive': lambda q, n: (.5 + q.y / 1.24, (q.z - 2.60) / .20)})
    for o in bpy.context.scene.objects:
        if o.parent == body: o.parent = ob
    bpy.data.objects.remove(body); add('Glass', G, S, parent=ob); add('Interior', X, parent=ob); M = Matrix.Translation((-sh, 0, 0)); M = Matrix.Rotation(math.pi, 4, 'Z') @ M if kind == 'rear' else M
    for o in bpy.context.scene.objects: o.data.transform(M)
    return 5.4, W
def scooter(kind=0):
    t.scooter()
    if kind: add('Extra', [rbox((-.72, 0, 1.075), (.44, .44, .42), .03, 'Checker', None, 2), rbox((-.72, 0, 1.29), (.46, .46, .03), .012, 'Trim', None, 1), rbox((-.72, 0, .862), (.40, .36, .02), .006, 'SatinMetal', None, 1), rbox((-.945, 0, 1.08), (.006, .40, .035), .002, 'SatinMetal', None, 1)])
    return 1.9, .72
def bike(): tram_old.bike(); return 1.7, .6
MADE = dict(bus=bus, trolleybus=trolley, scooter=scooter, scooter_box=lambda: scooter(1), bike=bike, **{'tram_' + k: (lambda k=k: tram(k)) for k in ('front', 'middle', 'power', 'rear')})
