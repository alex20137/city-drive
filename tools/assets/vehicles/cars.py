"""Car tables from a few measurements. gen() works out stations, windows, doors and lamps, so every variant is built the same careful way."""
import math
from lib import *
import lib as t
def lamp_box(yi, yo, z0, z1, slant=0, taper=0):  # maps u (0 inner, 1 outer), v (0 low, 1 high) to the lamp's place
    return lambda u, v: (lerp(yi, yo, u), lerp(z0 + slant * u, z1 + slant * u - taper * (1 - u), v))
def P(m, *uv): return [m(u, v) for u, v in uv]
def R(m, u0, v0, u1, v1): return P(m, (u0, v0), (u1, v0), (u1, v1), (u0, v1))
def heads(style, m, x, s=1.0):
    if style == 'led':     # two projectors under a daytime strip that turns down at the outer end
        i = [('chrome', R(m, .05, .60, .46, .94), .030), ('head', (*m(.42, .42), .036 * s), .016, .74), ('head', (*m(.66, .44), .036 * s), .016, .74), ('head', P(m, (.06, .06), (.94, .06), (.94, .18), (.06, .18)), .010, 'plain'), ('ind', P(m, (.80, .74), (.96, .74), (.96, .90), (.80, .90)), .012, 'plain'), ('chrome', R(m, .80, .24, .96, .68), .030)]
        return dict(x=x, poly=P(m, (0, .10), (.12, 0), (1, 0), (1.03, .5), (1, 1), (.10, .92), (0, .55)), r=.016, depth=.075, **{'in': i})
    if style == 'halogen':  # one big reflector and a separate amber corner
        i = [('head', (*m(.36, .50), .062 * s), .016, .40), ('chrome', R(m, .58, .10, .72, .90), .030), ('ind', R(m, .76, .10, .96, .90), .016, 'plain')]
        return dict(x=x, poly=P(m, (0, .08), (.08, 0), (1, 0), (1.03, .5), (.98, 1), (.06, .96), (0, .8)), r=.022, depth=.070, **{'in': i})
    if style == 'twin':     # dipped and main beam bowls side by side
        i = [('head', (*m(.27, .50), .046 * s), .016, .45), ('head', (*m(.55, .52), .052 * s), .016, .45), ('ind', P(m, (.77, .10), (.95, .16), (.98, .88), (.80, .92)), .016, 'plain')]
        return dict(x=x, poly=P(m, (0, .16), (.10, 0), (.9, 0), (1.03, .40), (1.0, 1), (.12, .94), (0, .72)), r=.022, depth=.075, **{'in': i})
def tails(style, m, x, side=None):
    if style == 'wide':     # low and wide, light bar on top
        i = [('tail', R(m, .04, .70, .97, .93), .014, 'plain'), ('brake', R(m, .36, .36, .97, .64), .020, 'plain'), ('ind', R(m, .36, .10, .70, .28), .020, 'plain'), ('tail', R(m, .73, .06, .97, .30), .016, 'plain'), ('rev', R(m, .06, .10, .32, .62), .020, 'plain')]
        return dict(x=x, poly=P(m, (0, .12), (.06, 0), (1.03, 0), (1.03, 1), (.05, .96), (0, .8)), r=.018, depth=.050, lens='LensRed', **{'in': i})
    if style == 'hook':     # tall, with a foot running inwards
        i = [('tail', R(m, .50, .66, .97, .95), .014, 'plain'), ('brake', R(m, .50, .42, .97, .62), .020, 'plain'), ('ind', R(m, .50, .24, .97, .36), .020, 'plain'), ('rev', R(m, .06, .06, .44, .30), .020, 'plain'), ('tail', R(m, .50, .05, .97, .18), .014, 'plain')]
        return dict(x=x, poly=P(m, (0, 0), (1.03, 0), (1.03, 1), (.44, 1), (.40, .42), (0, .34)), r=.018, depth=.050, lens='LensRed', **{'in': i})
    if style == 'pillar':   # upright beside the tailgate
        i = [('tail', R(m, .10, .78, .93, .97), .012, 'plain'), ('brake', R(m, .10, .54, .93, .75), .018, 'plain'), ('ind', R(m, .10, .32, .93, .51), .018, 'plain'), ('rev', R(m, .10, .16, .93, .29), .018, 'plain'), ('tail', R(m, .10, .03, .93, .13), .012, 'plain')]
        return dict(x=x, poly=R(m, 0, 0, 1.03, 1), r=.014, depth=.040, lens='LensRear', **{'in': i})
    if style == 'block':    # nineties: three plain fields
        i = [('ind', R(m, .70, .05, .97, .95), .014, 'plain'), ('brake', R(m, .32, .05, .67, .95), .014, 'plain'), ('rev', R(m, .04, .05, .29, .42), .014, 'plain'), ('tail', R(m, .04, .48, .29, .95), .014, 'plain')]
        return dict(x=x, poly=R(m, 0, 0, 1.03, 1), r=.014, depth=.035, lens='LensRear', **{'in': i})
def gen(L, W, H, wb, fo, r, body='hatch', zn=.80, zc=1.01, belt=(.955, 1.0), sh=.845, xh=.80, rim=None, tw=.205, ws='five', zb=.17, wf=.915, bf=.13, wr=.95, roof=.575, deck=1.10, tailrake=.30, drop=.07, crisp=1.0,
        head='led', tail='hook', hx=.56, rx=.36, hz=(.60, .755), hy=(.40, .955), hslant=.035, tz=None, ty=None, grille=None, lowgrille=None, face='wide', clad=False, quarter=None, gap=.040, floor=.27, surround='TrimGloss', privacy=True, skirt=True, fogs=True, **over):
    hw = W / 2; k = W / 1.78; xN, xT = L / 2, -L / 2; xf = xN - fo; xr = xf - wb; ra = r + gap; xc = xf - .29; xH = xc - xh; zh = H - .035; xB = xf - 1.555; g = lambda q: zn + (zc - zn) * q ** .72
    be = lambda x: lerp(belt[0], belt[1], (xc - x) / (xc - xr))
    top = lambda x: lerp(zc, zh, min(1, max(0, (xc - x) / xh))) if x > xH else H - drop * max(0, (xH - .4 - x) / (xH - .4 - xT)) ** 1.6
    st = [(xN - .115, zn, 0, wf, bf, .015), (xN - .30, g(.20), 0, lerp(wf, 1, .66), bf * .62), (xf + .08, g(.52), 0, 1, .05), (xc, zc, 0, 1, .10), ((xc + xH) / 2, lerp(zc, zh, .55), .5, 1, .12), (xH, zh, 1, 1, .09), (xH - .5, H, 1, 1, .02)]
    if body == 'saloon':
        xb = xT + .92; xd = xT + .50; st += [(xb + .28, H - drop, 1, 1, -.03), ((xb + xd) / 2 + .03, lerp(H - drop, deck, .60), .5, .995, -.09), (xd, deck, 0, .985, -.06), (xT + .28, deck + .004, 0, .965, -.02), (xT + .10, deck - .014, 0, wr - .03, .09, .025)]
        tp = [(.15, xT + .06), (.34, xT), (.60, xT), (.84, xT + .02), (deck - .02, xT + .07)]; cab_r = xT + .72
        back = [(.61 * k, deck + .055), (.485 * k, H - .125)]
    else:
        q = tailrake; st += [(xr + .15, top(xr + .15), 1, 1, 0), (xT + .55, top(xT + .55), 1, .992, 0), (xT + .36 + q * .25, top(xT + .38), 1, .975, .01), (xT + .20 + q * .35, top(xT + .2) - .02, 1, wr - .01, .07, .025)]
        tp = [(.15, xT + .06), (.34, xT), (.58, xT), (.80, xT + .035), (1.0, xT + .075 + q * .10), (H - .08, xT + .03 + q)]; cab_r = xT + .32
        back = [(.60 * k, belt[1] + .065), (.50 * k, H - .165)]
    zu = lambda x: top(x) - .112; ax = lambda z, o0, o1: lerp(xc - o0, xH - o1, (z - zc) / (zh - zc))
    # side glass
    b0 = xB + .045; fz = zu(xB); f1 = be(xc - .4) + .032; side = [([(ax(f1, .36, .30), f1), (b0, be(xB) + .034), (b0, fz), (ax(fz - .004, .36, .13), fz - .004)], [.03, .025, .025, .09], 'Glass')]
    b1 = xB - .045; gm = 'PrivacyGlass' if privacy else 'Glass'; e = xr + ra * .52
    if body == 'saloon': side.append(([(b1, be(xB) + .034), (xr + .20, be(xr) + .038), (xr + .06, be(xr) + .075), (xr + .46, zu(xr + .5) - .014), (b1, fz)], [.025, .03, .04, .10, .025], 'Glass'))
    elif quarter:
        side.append(([(b1, be(xB) + .034), (xr + .22, be(xr) + .036), (xr + .20, zu(xr + .2)), (b1, fz)], .03, gm)); q0, q1 = xr + .13, xT + quarter; side.append(([(q0, be(xr) + .038), (q1 - .02, be(xr) + .055), (q1 + .10, zu(q1) - .030), (q0 - .02, zu(q0))], [.03, .05, .07, .03], gm))
    else: side.append(([(b1, be(xB) + .034), (xr + .16, be(xr) + .040), (xr + .04, be(xr) + .125), (xr + .15, zu(xr + .15) - .012), (b1, fz)], [.025, .04, .05, .06, .025], gm))
    dt = lambda x: top(x) - .068; da = xf - ra - .035; doors = [([(da, floor), (da, sh), (ax(be(xc - .3), .27, .2), be(xc - .3) + .012), (ax(dt(xB) - .006, .3, .03), dt(xB) - .006), (xB + .0008, dt(xB)), (xB + .0008, floor)], [.06, .07, .05, .11, .03, .05])]
    if body == 'saloon': doors.append(([(xB - .0005, floor), (xB - .0005, dt(xB)), (xr + .50, dt(xr + .5) - .012), (xr + .04, be(xr) + .05), (xr + ra * .55, sh - .10), (xr + ra + .02, r + .20), (xr + ra + .03, floor)], [.03, .03, .10, .07, .12, .10, .05]))
    elif quarter: doors.append(([(xB - .0005, floor), (xB - .0005, dt(xB)), (xr + .165, dt(xr + .2)), (xr + .165, be(xr) - .03), (xr + ra * .72, sh - .14), (xr + ra + .02, r + .16), (xr + ra + .03, floor)], [.03, .03, .05, .10, .12, .10, .05]))
    else: doors.append(([(xB - .0005, floor), (xB - .0005, dt(xB)), (xr + .16, dt(xr + .16) - .012), (xr - .005, be(xr) + .11), (xr + ra * .60, sh - .12), (xr + ra + .02, r + .18), (xr + ra + .03, floor)], [.03, .03, .08, .08, .12, .10, .05]))
    dkr = deck if body == 'saloon' else 0; tz = tz or ((.80, .97) if tail == 'wide' else (.74, 1.06)); ty = ty or ((.36 if tail == 'wide' else .52), .962)
    hm = lamp_box(hy[0] * hw / .89, hw * hy[1], hz[0], hz[1], hslant); tm = lamp_box(ty[0] * hw / .89, hw * ty[1], *tz)
    if body == 'saloon': boot = [[(.60 * k, .615), (.625 * k, deck - .035), (-.625 * k, deck - .035), (-.60 * k, .615)]]; bx = xT + .36
    else: boot = [[(.655 * k, .60), (.665 * k, belt[1]), (.56 * k, H - .115), (-.56 * k, H - .115), (-.665 * k, belt[1]), (-.655 * k, .60)]]; bx = xT + .45
    gr = grille if grille is not None else [([(-.44 * k, hz[0] + .035), (.44 * k, hz[0] + .035), (.40 * k, hz[1] - .035), (-.40 * k, hz[1] - .035)], 3, .035)]
    lg = lowgrille if lowgrille is not None else [([(-.50 * k, .245), (.50 * k, .245), (.56 * k, .40), (-.56 * k, .40)], 4, .05)]
    pl = [('y', rect(xB - .047, be(xB) + .02, xB + .047, fz + .006), 'TrimGloss', .001, .012, -2, 2)]
    if skirt: pl += [('y', fillet(rect(xr + ra - .02, .08, xf - ra + .02, zb + .075), .02), 'Trim', .007, .015, -2, 2), ('x', fillet(rect(-.70 * k, .08, .70 * k, zb + .145), .04), 'Trim', .006, .015, -4, xr - ra), ('x', fillet(rect(-.66 * k, .08, .66 * k, zb + .055), .03), 'Trim', .006, .015, xf + ra, 4)]
    if fogs:
        for sg in (1, -1): pl.append(('x', fillet([(sg * a * k, z) for a, z in ((.635, .27), (.80, .30), (.82, .415), (.66, .40))][::sg], .022), 'Trim', .003, .012, xf + ra, 4))
    if clad: pl += [('y', fillet(rect(xr + ra - .02, .08, xf - ra + .02, zb + .185), .03), 'Trim', .012, .02, -2, 2), ('x', fillet(rect(-1, .08, 1, .47), .05), 'Trim', .009, .018, -4, xr - ra * .9), ('x', fillet(rect(-1, .08, 1, .36), .05), 'Trim', .009, .018, xf + ra * .9, 4)]
    c = dict(paint=(.055, .075, .12), L=L, W=W, H=H, zb=zb, roof=roof * k, zs=lambda x: sh + .02 * (xc - x) / (xc - xr), zl=lambda x: be(x), cr={3: .5 * crisp, 5: .35 * crisp, 0: .4, 4: .15 * crisp}, r=r, tw=tw, rim=rim or r - .108, ws=ws, gap=gap, xf=xf, xr=xr, mid=xB, floor=floor,
        nose=[(.15, xN - .055), (.30, xN - .004), (.50, xN), (.64, xN - .022), (zn, xN - .085)], tail=tp, st=st, cabin=(cab_r, xc + .03), side=side, front=[(.665 * k, zc + .035), (.515 * k, zh - .045), (-.515 * k, zh - .045), (-.665 * k, zc + .035)], back=back + [(-y, z) for y, z in back[::-1]], doors=doors,
        bonnet=[(xN - .20, .60 * k), (xN - .20, -.60 * k), (xc + .055, -.705 * k), (xc + .055, .705 * k)], boot=boot, bootx=bx, head=heads(head, hm, xN - hx, k), rear=tails(tail, tm, -xT - rx), grille=gr + lg, mirror=(ax(be(xc - .3), .33, .2), be(xc - .3) + .035), ms=(.13, .20, .14), handles=[(xB + .13, sh + .012), (xr + .33, sh + .024)],
        pf=.465, pr=.72 if body != 'saloon' else .74, plates=pl, dash=(xc - .12, zc - .115), seat=xf - 1.30, bench=xr + .42, form=dict(bz=.575, bf=.565, line=lambda x: sh + .035 + .02 * (xc - x) / (xc - xr), crease=.0085, hollow=.013, flare=.009, gate=(deck - .10) if body == 'saloon' else belt[1] + .015, ridge=.0028))
    if body == 'saloon': c.update(rearwiper=False, shelf=(xr + .10, deck - .07, .46), high=rect(-.13, H - .142, .13, H - .130))
    if clad: c.update(clad='Trim', cw=.050)
    fm = over.pop('form', None); c.update(over)
    if fm: c['form'].update(fm)
    return c
OLD = dict(CARS); CARS.clear()
fin = lambda S, x: aerial(S, x)

def bumpers(zf, zr, x, xr, y=1):  # unpainted bumpers of older cars
    return [('x', fillet(rect(-y, zf[0], y, zf[1]), .02), 'Trim', .018, .03, x, 4), ('x', fillet(rect(-y, zr[0], y, zr[1]), .02), 'Trim', .018, .03, -4, -xr)]
def plain(c):  # solid coloured fields instead of little bricks
    for k in ('head', 'rear'): c[k] = dict(c[k]); c[k]['in'] = [(q[0], q[1], q[2], 'plain') if hasattr(q[1][0], '__len__') and q[0] != 'chrome' else q for q in c[k]['in']]
    return c
CARS['hatchback'] = gen(4.12, 1.77, 1.46, 2.58, .83, .318, head='led', tail='hook', extra=lambda S: spoil(S, -1.62, .17, 1.06) + [fin(S, -1.35)])
CARS['saloon'] = gen(4.42, 1.80, 1.455, 2.66, .86, .325, 'saloon', zn=.79, zc=1.0, xh=.86, tail='wide', ws='ten', surround='Chrome', extra=lambda S: [fin(S, -1.05)])
CARS['estate'] = gen(4.42, 1.79, 1.485, 2.66, .85, .322, 'estate', zn=.79, xh=.86, tail='wide', ty=(.40, .962), tz=(.80, .985), quarter=.46, tailrake=.22, drop=.05, ws='twin', extra=lambda S: [rail(S, y, .02, -1.75) for y in (.57, -.57)] + spoil(S, -1.86, .13, 1.06))
CARS['suv'] = gen(4.34, 1.82, 1.645, 2.64, .84, .352, 'suv', zn=.96, zc=1.16, belt=(1.115, 1.155), sh=.985, xh=.74, zb=.22, floor=.35, tw=.225, wf=.93, bf=.11, tailrake=.24, drop=.06, quarter=.50, clad=True, fogs=False, gap=.05, hz=(.755, .885), tz=(.90, 1.13), tail='hook', pf=.56, pr=.80, sz=.63, roof=.60, grille=[([(-.45, .70), (.45, .70), (.47, .905), (-.47, .905)], 5, .04)], lowgrille=[([(-.55, .36), (.55, .36), (.50, .47), (-.50, .47)], 3, .05)], form=dict(bz=.665, bf=.64), extra=lambda S: [rail(S, y, .04, -1.55) for y in (.58, -.58)] + spoil(S, -1.78, .15, 1.10) + [fin(S, -1.45)])
CARS['crossover'] = gen(4.20, 1.78, 1.56, 2.58, .84, .335, 'suv', zn=.89, zc=1.09, belt=(1.045, 1.095), sh=.92, xh=.76, zb=.20, floor=.32, tw=.215, wf=.92, tailrake=.34, drop=.10, clad=True, fogs=False, gap=.045, hz=(.70, .82), tz=(.86, 1.02), tail='wide', ty=(.40, .962), ws='twin', head='twin', pf=.52, pr=.76, sz=.57, roof=.59, grille=[([(-.42, .73), (.42, .73), (.40, .815), (-.40, .815)], 2, .035)], lowgrille=[([(-.52, .32), (.52, .32), (.56, .47), (-.56, .47)], 4, .05)], form=dict(bz=.62, bf=.60), extra=lambda S: spoil(S, -1.66, .17, 1.08) + [fin(S, -1.35)])
CARS['city'] = gen(3.80, 1.66, 1.50, 2.36, .74, .292, zn=.84, zc=1.04, belt=(.975, 1.02), sh=.86, xh=.66, tw=.175, wf=.90, bf=.17, drop=.08, tailrake=.24, hz=(.64, .80), hy=(.46, .95), hslant=.03, head='halogen', tail='pillar', ty=(.74, .965), tz=(.72, 1.0), ws='cover', roof=.585, sz=.54, grille=[([(-.40, .70), (.40, .70), (.37, .745), (-.37, .745)], 1, .03)], extra=lambda S: spoil(S, -1.52, .13, .98) + [aerial(S, -.1)])
CARS['hatch_old'] = gen(3.86, 1.64, 1.415, 2.46, .76, .285, zn=.77, zc=.965, belt=(.915, .945), sh=.81, xh=.70, tw=.165, wf=.95, bf=.06, wr=.97, drop=.05, tailrake=.38, crisp=1.7, roof=.585, hz=(.585, .725), hy=(.44, .955), hslant=0, head='halogen', tail='pillar', ty=(.70, .965), tz=(.66, .92), ws='cover', surround='Trim', privacy=False, skirt=False, fogs=False, hm='Trim', gm='Trim', po=.018, pf=.445, pr=.60, sz=.48, ms=(.09, .17, .11),
    grille=[([(-.41, .60), (.41, .60), (.41, .70), (-.41, .70)], 4, .03)], lowgrille=[], clean=True, form=dict(bump=0, flare=.003, hollow=.006, crease=.007, plate=0, ridge=.002), extra=lambda S: [aerial(S, -.05)])
CARS['hatch_old']['plates'] = CARS['hatch_old']['plates'][:1] + bumpers((.35, .53), (.35, .54), 1.505, 1.625) + [('y', rect(-.80, .50, .78, .545), 'Trim', .010, .016, -2, 2)]
CARS['saloon_old'] = gen(4.28, 1.70, 1.425, 2.58, .80, .295, 'saloon', zn=.76, zc=.955, belt=(.905, .935), sh=.80, xh=.74, tw=.175, wf=.95, bf=.06, wr=.97, deck=1.00, drop=.05, crisp=1.7, roof=.60, hz=(.575, .715), hy=(.44, .955), hslant=0, head='halogen', tail='block', ty=(.42, .965), tz=(.655, .82), ws='cover', surround='Trim', privacy=False, skirt=False, fogs=False, hm='Trim', gm='Chrome', po=.018, pf=.435, pr=.735, sz=.47, ms=(.09, .17, .11),
    grille=[([(-.41, .59), (.41, .59), (.41, .695), (-.41, .695)], 6, .03)], lowgrille=[], clean=True, form=dict(bump=0, flare=.003, hollow=.006, crease=.007, plate=0, ridge=.002), extra=lambda S: [aerial(S, -.05)])
CARS['saloon_old']['plates'] = CARS['saloon_old']['plates'][:1] + bumpers((.345, .52), (.345, .535), 1.685, 1.585) + [('y', rect(-.86, .50, .84, .545), 'Trim', .010, .016, -2, 2)]
OLD['estate_boxy']['no'] = OLD['van']['no'] = 0
CARS['estate_boxy'] = plain(OLD['estate_boxy']); CARS['van'] = plain(OLD['van'])
def roof_sign(S, x, w=.44):
    z = S.top(x); return [rbox((x, 0, z + .006), (.20, w, .035), .012, 'Trim'), tube([(x, -w * .46, z + .078, .062, .056), (x, -w * .39, z + .080, .068, .064), (x, w * .39, z + .080, .068, .064), (x, w * .46, z + .078, .062, .056)], 'TaxiSignEmissive', 20, 3, 4)]
CARS['taxi'] = gen(4.44, 1.78, 1.50, 2.66, .85, .318, 'saloon', zn=.82, zc=1.02, belt=(.965, 1.0), sh=.86, xh=.80, deck=1.08, wf=.93, bf=.10, crisp=1.2, tail='hook', ty=(.60, .962), tz=(.72, 1.0), head='twin', hz=(.625, .775), ws='cover', privacy=False, pr=.80, sz=.53,
    grille=[([(-.42, .655), (.42, .655), (.39, .755), (-.39, .755)], 3, .035)], extra=lambda S: roof_sign(S, .02) + [aerial(S, -.95)] + [S.piece(prism(fillet(rect(a, .62, b, .72), .01), 'y', *q), 'Checker', out=.0016, thick=.006) for a, b in ((-.42, .74), (-1.02, -.50)) for q in ((-2, 0), (0, 2))])
CARS['taxi_it'] = gen(4.46, 1.80, 1.52, 2.68, .86, .325, 'estate', zn=.84, zc=1.04, belt=(.985, 1.02), sh=.875, xh=.86, tail='hook', ty=(.60, .962), tz=(.76, 1.04), quarter=.46, tailrake=.24, drop=.05, ws='five', privacy=False, sz=.55, extra=lambda S: roof_sign(S, .05, .30) + spoil(S, -1.86, .13, 1.06) + [fin(S, -1.5)])
c = CARS['van_small'] = gen(4.40, 1.80, 1.82, 2.70, .86, .325, 'estate', zn=.90, zc=1.12, belt=(1.075, 1.08), sh=.95, xh=.82, zb=.19, floor=.32, wf=.93, bf=.11, wr=.985, tailrake=.10, drop=.02, crisp=1.3, roof=.70, hz=(.69, .84), tz=(.80, 1.20), ty=(.80, .97), tail='pillar', head='halogen', ws='cover', privacy=False, quarter=.5, pf=.52, pr=.70, sz=.60, fogs=False, grille=[([(-.36, .725), (.36, .725), (.34, .805), (-.34, .805)], 3, .035)], form=dict(bz=.60, bf=.60), hm='Trim', extra=lambda S: [S.piece(prism(rect(-1.75, .93, -.42, .955), 'y', *q), 'Trim', out=.012, thick=.02) for q in ((-2, 0), (0, 2))])
low = lambda p, z: [(a, min(b, z)) for a, b in p]; c['side'] = [(low(c['side'][0][0], 1.60),) + c['side'][0][1:]]; c['doors'][0] = (low(c['doors'][0][0], 1.67), c['doors'][0][1]); xB = c['xf'] - 1.555; c['doors'] = [c['doors'][0], ([(xB - .0005, .32), (xB - .0005, 1.67), (-1.06, 1.67), (-1.06, .84), (-.98, .74), (-.86, .32)], [.03, .05, .06, .05, .08, .05])]; c['handles'][1] = (xB - .18, .98)
W2 = 1.0
def box_body(S):
    x0, x1, z0, z1, w = -2.74, .30, .80, 2.98, 1.05; xm, zm = (x0 + x1) / 2, (z0 + z1) / 2; P_ = [rbox((xm, 0, zm), (x1 - x0, 2 * w, z1 - z0), .03, 'CarPaint', None, 2)]; b = lambda c, s, m='SatinMetal', r=.006: rbox(c, s, r, m, seg=1)
    for sg in (1, -1):
        for z in (z0 + .03, z1 - .03): P_.append(b((xm, sg * w, z), (x1 - x0 + .01, .03, .07)))
        for x in (x0 + .02, x1 - .02): P_.append(b((x, sg * w, zm), (.07, .03, z1 - z0)))
        P_ += [b((x0 - .008, sg * .985, zm), (.03, .08, z1 - z0 - .08)), b((x0 - .012, sg * .30, zm), (.024, .024, z1 - z0 - .16)), b((x0 - .02, sg * .30, 1.35), (.03, .05, .18), 'Trim')] + [b((x0 - .012, sg * .93, z), (.03, .16, .035)) for z in (1.0, 1.6, 2.2, 2.75)]
        P_ += [b((-1.62 + d, sg * .98, .80), (.03, .26, .10), 'Trim') for d in (-.46, .46)] + [b((-.45, sg * .96, z), (1.15, .03, .09)) for z in (.42, .60)]
    P_ += [b((x0 - .006, 0, zm), (.02, .012, z1 - z0 - .1), 'Rubber'), b((x0 - .01, 0, z0 + .03), (.03, 2.0, .09)), b((x0 - .01, 0, z1 - .04), (.03, 2.0, .09)), b((x0 + .05, 0, .50), (.10, 1.9, .10), 'Trim', .02)]
    P_ += [S.piece(prism(rect(-4, .1, .30, 1.4), 'y', *q), 'Underbody', out=.004, thick=.01) for q in ((-2, 0), (0, 2))] + [S.piece(prism(rect(-2, .1, 2, 1.4), 'x', -4, -2.3), 'Underbody', out=.004, thick=.01)]
    return P_
c = CARS['lorry'] = dict(CARS['van']); c['extra'] = box_body; c['doors'] = c['doors'][:1]; c['handles'] = c['handles'][:1]; c['boot'] = []; c['high'] = None; c['pr'] = .60; c['po'] = .03; c['plates'] = [q for q in c['plates'] if q[0] == 'x' and q[5] > 0]
c['flap'] = (.60, .62); m = lamp_box(.60, .94, .585, .70); c['rear'] = dict(x=2.45, poly=R(m, 0, 0, 1, 1), r=.01, depth=.035, lens='LensRear', **{'in': [('ind', R(m, .70, .08, .96, .92), .008, 'plain'), ('brake', R(m, .36, .08, .67, .92), .008, 'plain'), ('tail', R(m, .18, .08, .33, .92), .008, 'plain'), ('rev', R(m, .04, .08, .15, .92), .008, 'plain')]})
