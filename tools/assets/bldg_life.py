"""Life for the buildings made with bldg_kit.py: age and dirt, lived-in flats, shops with depth, adverts, wall clutter.

    import bldg_kit as K, bldg_life as L            (inside Blender 4.3 -b -P; importing it hooks into the kit)
    Blender -b -P bldg_life.py -- props             renders the product pictures used in the adverts (through the render lock)
    Blender -b -P bldg_life.py -- textures [ads|props|decals|grime]     draws all sheets import/textures/life_*

Short guide with examples: data/buildings_life.md
Everything is drawn by this script: no photo pixels, no real names. Letters come from the free fonts that ship with Blender.
"""
import sys, os, math, json, time, zlib, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
import bldg_kit as K
from bldg_kit import A, Op, lin, srgb, smooth, fnoise, box, lathe, tube, loft, moved, merge, extrude, rect as urect, circle as ucircle
TEX, TAU = K.TEX, math.tau
def _seed(*a): return zlib.crc32(repr(a).encode())
def _rng(*a): return np.random.default_rng(_seed(*a))
def T(name, ext='jpg'): return os.path.join(TEX, 'life_%s.%s' % (name, ext))

# =================================================================== 1. where every picture sits on its sheet: name -> (sheet, x, y, w, h) in pixels of a 4096 sheet, from the top left
AT = {}
def _place(sheet, names, x, y, w, h, cols, gap=0):
    for i, n in enumerate(names): AT[n] = (sheet, x + (i % cols) * (w + gap), y + (i // cols) * (h + gap), w, h)
BANDS = ['band_net', 'band_banca', 'band_casnica', 'band_cafea', 'band_soc']                      # long fascia bands, 10.24 : 1
ROOFS = ['roof_soc', 'roof_cafea']                                                                # roof boards, 8 : 1
SIGNS = ['farmacie', 'brutarie', 'schimb', 'banca', 'telefoane', 'cafenea', 'librarie', 'optica', 'covrigi', 'florarie', 'incaltaminte', 'ceasuri', 'chiosc', 'parfumerie', 'copiere', 'notar', 'turism', 'traduceri', 'curatatorie', 'coafor', 'amanet', 'mezeluri', 'croitorie', 'bricolaj']
TALL = ['tall_cafea', 'tall_parfum', 'tall_mare', 'tall_inghetata', 'tall_vin', 'tall_casti']      # banners, 1 : 4.88
POSTERS = ['p_teatru', 'p_concert', 'p_carte', 'p_reduceri', 'p_germana', 'p_sange', 'p_film', 'p_meniu', 'p_ochelari', 'p_telefon', 'p_paine', 'p_expo']     # 2 : 3
CARDS = ['c_covrigi', 'c_cafea', 'c_credit', 'c_livrare']                                         # small landscape boards, 1.28 : 1
BOARDS = ['b_net', 'b_canapea', 'b_portocale', 'b_carti']; BOXES = ['x_sezon', 'x_cosmetice']     # square boards; light boxes 2 : 3
PAPERS = ['inchis', 'deschis', 'inchiriez', 'vanzare', 'program', 'tencuiala', 'fumatul', 'revin', 'angajam', 'impinge', 'trage', 'camere', 'nou', 'lichidare', 'cursuri', 'meditatii', 'pisica', 'chirie', 'curatenie', 'concert2', 'meniu2', 'plata', 'livrare', 'caine',
          'ziar1', 'ziar2', 'ziar3', 'ziar4', 'hartie1', 'hartie2', 'numar1', 'numar9', 'interfon', 'orar2', 'pret1', 'pret2', 'pret3', 'pret4', 'pret5', 'pret6', 'curs1', 'curs2', 'oferta', 'reducere', 'cupon', 'anunt1', 'anunt2', 'anunt3']
STICK = ['s_farm', 's_card', 's_wifi', 's_video', 's_nefum', 's_trage', 's_imp', 's_cafea', 's_pct', 's_nou', 's_oras', 's_bio', 's_24', 's_scut', 's_inima', 's_floare']
_place('ads_a', BANDS, 0, 0, 4096, 400, 1); _place('ads_a', ROOFS, 0, 2000, 4096, 512, 1); _place('ads_a', SIGNS, 0, 3026, 1024, 178, 4)
_place('ads_b', TALL, 0, 0, 420, 2048, 6); _place('ads_b', POSTERS, 2540, 0, 384, 576, 4, 2); _place('ads_b', CARDS, 2540, 1740, 384, 300, 4, 2); _place('ads_b', BOARDS, 0, 2050, 766, 766, 4, 1); _place('ads_b', BOXES, 3070, 2050, 510, 766, 2, 1); _place('ads_b', PAPERS, 0, 2820, 254, 338, 16, 2); _place('ads_b', STICK, 0, 3840, 254, 254, 16, 2)
# props sheet (2048) and decal sheet (2048, with holes)
SHELF = ['sh_farm', 'sh_food', 'sh_books', 'sh_boxes']; FAB = ['f_net', 'f_beige', 'f_flori', 'f_dungi', 'f_verde', 'f_albastru', 'f_carouri', 'f_vin']; DISP = ['d_haine', 'd_telefoane', 'd_paine', 'd_flori']
_place('props', SHELF, 0, 0, 510, 510, 4, 2); _place('props', FAB, 0, 512, 256, 512, 8); _place('props', ['ac1', 'ac2', 'ac3', 'ac4'], 0, 1024, 382, 262, 4, 2); _place('props', ['atm', 'zebra', 'venet'], 1540, 1024, 168, 262, 3, 1)
_place('props', ['meter', 'jbox', 'ventface', 'bell', 'curs', 'tabla', 'pult', 'cutii'], 0, 1290, 254, 244, 8, 2); _place('props', DISP, 0, 1538, 510, 510, 4, 2)
TAGS = ['tag%d' % i for i in range(8)]; TORN = ['torn%d' % i for i in range(6)]; LEAF = ['l_iedera', 'l_muscata', 'l_tufa', 'l_iarba']; WASH = ['w_tricou', 'w_pantaloni', 'w_cearsaf', 'w_prosop', 'w_sosete', 'w_rochie', 'w_camasa', 'w_pled']
_place('decals', TAGS, 0, 0, 510, 254, 4, 2); _place('decals', TORN, 0, 514, 340, 508, 6, 1); _place('decals', LEAF, 0, 1026, 510, 510, 4, 2); _place('decals', WASH, 0, 1540, 254, 254, 8, 2); _place('decals', ['lace', 'spikes', 'rusty', 'splat', 'st1', 'st2', 'st3', 'st4'], 0, 1796, 254, 250, 8, 2)
SIZE = dict(ads_a=4096, ads_b=4096, props=2048, decals=2048)
def uvrect(name, inset=1.):
    """(u0, v0, u1, v1) of a picture on its sheet, origin at the bottom left as in Blender."""
    s, x, y, w, h = AT[name]; n = SIZE[s]; return A([x + inset, n - y - h + inset, x + w - inset, n - y - inset]) / n

# =================================================================== 2. a small drawing engine: filled outlines with smooth edges, letters, gradients, wear
SS = 4
def _ras(E):
    """Coverage of closed outlines given as directed edges (n, 2, 2) in pixels, y down, non-zero winding. Returns x0, y0, mask."""
    E = np.asarray(E, np.float64); lo = np.floor(E.min((0, 1))).astype(int) - 1; hi = np.ceil(E.max((0, 1))).astype(int) + 2; w, h = hi - lo; P = E - lo; ya, yb = P[:, 0, 1] * SS, P[:, 1, 1] * SS; sg = np.where(yb > ya, 1., -1.); y0, y1 = np.minimum(ya, yb), np.maximum(ya, yb)
    r0 = np.ceil(y0 - .5).astype(int); r1 = np.ceil(y1 - .5).astype(int); n = np.maximum(r1 - r0, 0); i = np.repeat(np.arange(len(P)), n)
    if not len(i): return lo[0], lo[1], np.zeros((h, w), np.float32)
    r = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n) + r0[i]; t = (r + .5 - ya[i]) / (yb - ya)[i]; x = P[i, 0, 0] + t * (P[i, 1, 0] - P[i, 0, 0]); q = np.lexsort((x, r)); r, x, s = r[q], x[q], sg[i][q]     # crossings in order along each line
    first = np.r_[True, r[1:] != r[:-1]]; c = np.cumsum(s); base = np.maximum.accumulate(np.where(first, np.arange(len(r)), 0)); wd = np.round(c - (c[base] - s[base])).astype(int); prev = np.where(first, 0, np.r_[0, wd[:-1]]); on = (prev == 0) & (wd != 0); off = (prev != 0) & (wd == 0); k = on | off; d = np.where(on, 1., -1.)[k]; r, x = r[k], x[k]
    j = np.floor(x).astype(int); f = x - j; g = np.bincount(np.r_[r * (w + 1) + j, r * (w + 1) + j + 1], np.r_[d * (1 - f), d * f], h * SS * (w + 1)).reshape(h * SS, w + 1); m = np.cumsum(g, 1)[:, :w]; return lo[0], lo[1], np.clip(m.reshape(h, SS, w).mean(1), 0, 1).astype(np.float32)
def _edges(p): p = A(p); return np.stack([p, np.roll(p, -1, 0)], 1)
def _cw(p): return p if K.area2(p) > 0 else A(p)[::-1]
FD = os.path.join(bpy.utils.resource_path('LOCAL'), 'datafiles', 'fonts'); _MATH = 'NotoSansMath-Regular.woff2'
# name: (file, code of A, code of a, code of 0, extra weight). The mathematics font holds real bold, serif and script letters.
FONTS = dict(sans=(_MATH, 65, 97, 48, 0.), semi=(_MATH, 65, 97, 48, .014), black=(_MATH, 0x1D5D4, 0x1D5EE, 0x1D7EC, .028), bold=(_MATH, 0x1D5D4, 0x1D5EE, 0x1D7EC, 0.), boldit=(_MATH, 0x1D63C, 0x1D656, 0x1D7EC, 0.), serif=(_MATH, 0x1D400, 0x1D41A, 0x1D7CE, 0.), serifit=(_MATH, 0x1D468, 0x1D482, 0x1D7CE, 0.), script=(_MATH, 0x1D4D0, 0x1D4EA, 0x1D7CE, 0.), mono=('DejaVuSansMono.woff2', 0, 0, 0, .006))
_GL, _FF = {}, {}
_BASE = {'ă': ('a', 'b'), 'â': ('a', 'c'), 'î': ('i', 'c'), 'ș': ('s', ','), 'ț': ('t', ','), 'Ă': ('A', 'b'), 'Â': ('A', 'c'), 'Î': ('I', 'c'), 'Ș': ('S', ','), 'Ț': ('T', ','), 'é': ('e', '/')}
def _outline(font, ch, extra=0.):
    f, *_ , wt = FONTS[font]
    if f not in _FF: _FF[f] = bpy.data.fonts.load(os.path.join(FD, f), check_existing=True)
    o = _FF.get('ob')
    try: o.name
    except Exception: c = bpy.data.curves.new('glyph', 'FONT'); c.fill_mode = 'FRONT'; c.resolution_u = 5; o = _FF['ob'] = bpy.data.objects.new('glyph', c); bpy.context.scene.collection.objects.link(o)
    for q in list(_FF):
        if q not in ('ob',):
            try: _FF[q].name
            except Exception: _FF[q] = bpy.data.fonts.load(os.path.join(FD, q), check_existing=True)
    c = o.data; c.font = _FF[f]; W = []
    for s in (ch, ch + ch):
        c.body = s; dg = bpy.context.evaluated_depsgraph_get(); dg.update(); e = o.evaluated_get(dg); m = e.to_mesh(); v = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get('co', v); v = v.reshape(-1, 3)[:, :2].astype(float); W.append(np.ptp(v[:, 0]) if len(v) else 0)
        if s == ch: m.calc_loop_triangles(); t = np.empty(len(m.loop_triangles) * 3, np.int32); m.loop_triangles.foreach_get('vertices', t); V, t = v, t.reshape(-1, 3)
        e.to_mesh_clear()
    if not len(V): return np.zeros((0, 2, 2)), .28
    a, b, d = V[t[:, 0]], V[t[:, 1]], V[t[:, 2]]; s = (b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0]); t[s < 0] = t[s < 0][:, ::-1]; E = np.concatenate([V[t[:, [0, 1]]], V[t[:, [1, 2]]], V[t[:, [2, 0]]]]); x = wt + extra
    if x > 0: E = np.concatenate([E] + [E + [x * math.cos(a), x * math.sin(a)] for a in np.arange(12) / 12 * TAU])          # heavier letters: the outline moved round a small circle
    return E, W[1] - W[0] + x
def glyph(font, ch, extra=0.):
    k = (font, ch, extra)
    if k in _GL: return _GL[k]
    f, cA, ca, c0, wt = FONTS[font]; w0 = wt
    if ch == ' ': r = (np.zeros((0, 2, 2)), .26)
    elif ch in _BASE and cA:                     # the letter carries its own hand-drawn mark
        b, m = _BASE[ch]; E, adv = glyph(font, 'l' if ch == 'î' else b, extra); E = E.copy()
        if ch == 'î': E[..., 1] *= glyph(font, 'x', extra)[0][..., 1].max() / max(E[..., 1].max(), .01)
        x = (E[..., 0].min() + E[..., 0].max()) / 2; top = E[..., 1].max(); w = (.05 if font in ('sans', 'semi') else .067 if font != 'script' else .045) + extra + wt; x += .03 if 'it' in font or font == 'script' else 0
        if m == 'b': t = np.linspace(math.pi * 1.08, math.pi * 1.92, 9); o = np.c_[x + .13 * np.cos(t), top + .175 + .11 * np.sin(t)]; i = np.c_[x + (.13 - w) * np.cos(t), top + .175 + (.11 - w) * np.sin(t)]; p = np.r_[o, i[::-1]]
        if m == 'c': h, z = .11, top + .05; p = A([(x - .15, z), (x - .15 + w * 1.2, z), (x, z + h - w * .5), (x + .15 - w * 1.2, z), (x + .15, z), (x + w * .55, z + h + w * .4), (x - w * .55, z + h + w * .4)])
        if m == ',': p = A([(x - .035, -.065), (x + .055, -.065), (x + .045, -.13), (x - .02, -.215), (x - .06, -.20), (x - .015, -.13)])
        if m == '/': p = A([(x - .04, top + .04), (x + .01, top + .04), (x + .10, top + .17), (x + .02, top + .17)])
        r = (np.concatenate([E, _edges(_cw(p))]), adv)
    else:
        c = ch
        if cA and 'A' <= ch <= 'Z': c = chr(cA + ord(ch) - 65)
        elif cA and 'a' <= ch <= 'z': c = chr(ca + ord(ch) - 97)
        elif cA and '0' <= ch <= '9': c = chr(c0 + ord(ch) - 48)
        r = _outline(font if c != ch or not cA or cA == 65 else 'semi', c, extra)
        if r[1] <= .02 and len(r[0]): r = (r[0], np.ptp(r[0][..., 0]) + .08)
    _GL[k] = r; return r
_KERN = {('A', 'V'): -.07, ('V', 'A'): -.07, ('T', 'o'): -.07, ('T', 'e'): -.07, ('T', 'a'): -.07, ('T', 'A'): -.07, ('A', 'T'): -.07, ('L', 'T'): -.06, ('P', 'A'): -.06, ('F', 'A'): -.05, ('R', 'V'): -.02, ('A', 'Ț'): -.07, ('Ț', 'A'): -.07, ('L', 'V'): -.05, ('A', 'C'): -.02}
def typeset(s, size, font='bold', track=0., sx=1., slant=0., extra=0.):
    """Outline of a line of text at (0, 0) on the baseline, y down. Returns edges and width in pixels."""
    x, E = 0., []
    for i, ch in enumerate(s):
        e, a = glyph(font, ch, extra)
        if len(e): q = e.copy(); q[..., 0] += slant * q[..., 1]; q[..., 0] = (q[..., 0] + x) * sx; E.append(q)
        x += a + track + _KERN.get((ch, s[i + 1] if i + 1 < len(s) else ''), 0)
    E = np.concatenate(E) if E else np.zeros((1, 2, 2)); return E * [size, -size], (x - track) * sx * size
def hexc(c): return A([int(c[i:i + 2], 16) for i in (1, 3, 5)]) / 255 if isinstance(c, str) else A(c)
class Cv:
    """Picture being drawn: x to the right, y down, colours sRGB 0..1 or '#rrggbb'."""
    def __init__(s, w, h, bg='#ffffff', alpha=False): s.w, s.h = w, h; s.a = np.empty((h, w, 3), np.float32); s.a[:] = hexc(bg); s.m = np.zeros((h, w), np.float32) if alpha else None
    def mask(s, x0, y0, m, col, op=1.):
        i0, j0, i1, j1 = max(x0, 0), max(y0, 0), min(x0 + m.shape[1], s.w), min(y0 + m.shape[0], s.h)
        if i1 <= i0 or j1 <= j0: return s
        q = (m[j0 - y0:j1 - y0, i0 - x0:i1 - x0] * op)[..., None]; c = np.asarray(col[j0 - y0:j1 - y0, i0 - x0:i1 - x0] if isinstance(col, np.ndarray) and col.ndim == 3 else hexc(col), np.float32); r = s.a[j0:j1, i0:i1]; r[:] = r * (1 - q) + c * q
        if s.m is not None: k = s.m[j0:j1, i0:i1]; k[:] = 1 - (1 - k) * (1 - q[..., 0])
        return s
    def edges(s, E, col, op=1.): return s.mask(*_ras(E), col, op)
    def poly(s, p, col, op=1.): return s.edges(_edges(_cw(p)), col, op)
    def polys(s, P, col, op=1.): return s.edges(np.concatenate([_edges(_cw(p)) for p in P]), col, op)
    def rect(s, x, y, w, h, col, op=1., r=0):
        if r: r = min(r, w / 2, h / 2); t = np.linspace(0, math.pi / 2, 7); c = np.concatenate([np.c_[cx + r * np.cos(t + a), cy + r * np.sin(t + a)] for cx, cy, a in ((x + w - r, y + h - r, 0), (x + r, y + h - r, math.pi / 2), (x + r, y + r, math.pi), (x + w - r, y + r, 1.5 * math.pi))]); return s.poly(c, col, op)
        return s.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], col, op)
    def disc(s, x, y, r, col, op=1., ry=None, rot=0.): t = np.arange(48) / 48 * TAU; p = np.c_[r * np.cos(t), (ry or r) * np.sin(t)]; c, k = math.cos(rot), math.sin(rot); return s.poly(p @ A([[c, k], [-k, c]]) + [x, y], col, op)
    def ring(s, x, y, r, w, col, op=1.): t = np.arange(64) / 64 * TAU; o = np.c_[np.cos(t), np.sin(t)]; return s.edges(np.concatenate([_edges(o * (r + w / 2) + [x, y]), _edges((o * (r - w / 2) + [x, y])[::-1])]), col, op)
    def line(s, P, w, col, op=1.):
        """Thick line with round joints; w may be one width per point."""
        P = A(P); w = np.broadcast_to(A(w), (len(P),)); E = []; t = np.arange(10) / 10 * TAU; d = np.c_[np.cos(t), np.sin(t)]
        for p, q, a, b in zip(P, P[1:], w, w[1:]):
            v = q - p; l = np.hypot(*v)
            if l > 1e-6: n = A([-v[1], v[0]]) / l; E.append(_edges(_cw([p + n * a / 2, q + n * b / 2, q - n * b / 2, p - n * a / 2])))
        E += [_edges(d * a / 2 + p) for p, a in zip(P, w)]; return s.edges(np.concatenate(E), col, op)
    def text(s, x, y, t, size, font='bold', col='#ffffff', align='l', track=0., sx=1., slant=0., extra=0., op=1., fit=None, shadow=0):
        """Baseline at y; align l, c or r; fit = largest width allowed. Returns the width."""
        E, w = typeset(t, size, font, track, sx, slant, extra)
        if fit and w > fit: E = E * (fit / w); w = fit
        E = E + [x - (w / 2 if align == 'c' else w if align == 'r' else 0), y]
        if shadow: s.blur(E + shadow, shadow * .8, '#000000', .35)
        s.edges(E, col, op); return w
    def blur(s, E, r, col, op=.4):
        x0, y0, m = _ras(E); p = int(r * 3) + 1; m = np.pad(m, p); m = _soft(m, r); return s.mask(x0 - p, y0 - p, m, col, op)
    def grad(s, x, y, w, h, c0, c1, ang=90., k=1., op=1.):
        """Straight gradient; ang 90 = from top to bottom."""
        X, Y = np.meshgrid((np.arange(int(w)) + .5) / w - .5, (np.arange(int(h)) + .5) / h - .5); c, q = math.cos(math.radians(ang)), math.sin(math.radians(ang)); t = np.clip((X * c + Y * q) / (abs(c) + abs(q)) + .5, 0, 1)[..., None] ** k; return s.mask(int(x), int(y), np.ones((int(h), int(w)), np.float32), (hexc(c0) * (1 - t) + hexc(c1) * t).astype(np.float32), op)
    def glow(s, x, y, r, col, op=1., k=2.): i = np.arange(-int(r), int(r) + 1); d = np.hypot(i[None], i[:, None]) / r; return s.mask(int(x) - int(r), int(y) - int(r), (np.clip(1 - d, 0, 1) ** k).astype(np.float32), col, op)
    def img(s, im, x, y, h, rot=0., op=1., shadow=.0, anchor='b'):
        """Cut-out (RGBA, row 0 on top) of height h; x = centre, y = foot (or centre with anchor 'c')."""
        H, W = im.shape[:2]; k = H / h; b = max(1, int(k)); im = im[:H // b * b, :W // b * b].reshape(H // b, b, W // b, b, 4) if b > 1 else im[:, None, :, None]; al = im[..., 3:]; g = al.mean((1, 3)); c = (im[..., :3] * al).mean((1, 3)) / np.maximum(g, 1e-4); k /= b; H, W = g.shape[:2]; w = W / k; d = math.hypot(w, h) if rot else 0; dw, dh = int(max(w, d)) + 2, int(max(h, d)) + 2; X, Y = np.meshgrid(np.arange(dw) - dw / 2 + .5, np.arange(dh) - dh / 2 + .5); a = math.radians(rot); u = (X * math.cos(a) + Y * math.sin(a)) * k + W / 2 - .5; v = (-X * math.sin(a) + Y * math.cos(a)) * k + H / 2 - .5
        ok = (u > 0) & (v > 0) & (u < W - 1) & (v < H - 1); u, v = np.clip(u, 0, W - 1.001), np.clip(v, 0, H - 1.001); i, j = u.astype(int), v.astype(int); f, q = (u - i)[..., None], (v - j)[..., None]; L = lambda t: (t[j, i] * (1 - f) + t[j, i + 1] * f) * (1 - q) + (t[j + 1, i] * (1 - f) + t[j + 1, i + 1] * f) * q
        m = (L(g)[..., 0] * ok).astype(np.float32); y0 = y - h / 2 if anchor == 'b' else y
        if shadow: s.mask(int(x - dw / 2), int(y0 - dh / 2 + h * .02), _soft(m, h * .02), '#000000', shadow)
        return s.mask(int(x - dw / 2), int(y0 - dh / 2), m, L(c).astype(np.float32), op)
    def noise(s, amp=.02, beta=1.2, seed=1): n = fnoise(1024, beta, 2, None, seed); j, i = np.arange(s.h) % 1024, np.arange(s.w) % 1024; s.a *= 1 + amp * n[j][:, i, None]; return s
def _soft(m, r):
    """Three box blurs, close to a Gaussian of width r."""
    k = max(1, int(round(r)))
    for _ in range(3):
        for ax in (0, 1): c = np.cumsum(np.pad(m, [(k + 1, k) if x == ax else (0, 0) for x in (0, 1)], mode='edge'), ax, dtype=np.float64); n = m.shape[ax]; m = ((np.take(c, np.arange(2 * k + 1, 2 * k + 1 + n), ax) - np.take(c, np.arange(0, n), ax)) / (2 * k + 1)).astype(np.float32)
    return m
def wear(c, k=1., seed=1, fold=0, top=True, fade=.10):
    """Weather on a finished print: sun-faded, creased, dusty, with runs from the top edge and a dirty rim."""
    r = np.random.default_rng(seed); H, W = c.h, c.w; j, i = np.arange(H), np.arange(W); n1 = fnoise(1024, 2.4, 1, 60, seed % 97 + 700); n2 = fnoise(1024, 1.3, 6, 400, seed % 89 + 800); st = K._raw(K._file_mask('streaks'))[::4, ::2, 0]; g = lambda t, sy, sx: t[(j * sy).astype(int) % t.shape[0]][:, (i * sx).astype(int) % t.shape[1]]
    a = c.a; l = a.mean(-1, keepdims=True); f = np.clip(fade * k * (1 + .5 * g(n1, .7, .4)), 0, .5)[..., None]; a[:] = a * (1 - f) + (l * .45 + .36) * f; sh = 1 + .016 * k * g(n1, 1.3, .9) + .012 * k * g(n2, 1., 1.)
    for _ in range(int(k * (3 + W * H / 90000 * .5))):                                                    # creases: a light and a dark side
        x, y = r.uniform(0, W), r.uniform(0, H); t = r.choice([r.normal(0, .15), r.normal(math.pi / 2, .15), r.uniform(0, math.pi)]); L = r.uniform(.1, .5) * min(max(W, H), 900); q = int(L / 2 + 8); y0, y1, x0, x1 = max(int(y) - q, 0), min(int(y) + q, H), max(int(x) - q, 0), min(int(x) + q, W); Y, X = np.mgrid[y0:y1, x0:x1]; u = (X - x) * math.cos(t) + (Y - y) * math.sin(t); v = -(X - x) * math.sin(t) + (Y - y) * math.cos(t) + 3 * np.sin(u / 37); w = r.uniform(2, 7); sh[y0:y1, x0:x1] += r.uniform(.015, .05) * k * np.clip(1 - np.abs(u) / (L / 2), 0, 1) * (v / w) * np.exp(.5 - v * v / w / w / 2)
    for z in range(1, fold): sh[:, max(0, W * z // fold - 1):W * z // fold + 1] *= .86; sh[:, W * z // fold + 1:W * z // fold + 4] *= 1.05
    if top: s = np.clip(g(st, .25, 1.) * 1.7 - .55, 0, 1); e = np.exp(-j[:, None] / (H * .22)); sh -= .20 * k * s * e; sh -= .10 * k * np.exp(-j[:, None] / 7.); sh -= .10 * k * np.exp(-(H - 1 - j[:, None]) / (H * .05)) * (.6 + .4 * g(n2, 1, 1))
    sh -= .06 * k * (np.exp(-i[None] / 6.) + np.exp(-(W - 1 - i[None]) / 6.)); d = np.clip(1 - sh, 0, 1)[..., None]; a *= sh[..., None]; a += d * np.array([.07, .06, .045], np.float32); np.clip(a, 0, 1, a); return c
def _write(path, a, m=None, q=91):
    h, w = a.shape[:2]; im = bpy.data.images.new('sheet', w, h, alpha=m is not None); px = np.ones((h, w, 4), np.float32); px[..., :3] = np.clip(a, 0, 1)[::-1]
    if m is not None: px[..., 3] = np.clip(m, 0, 1)[::-1]; im.alpha_mode = 'STRAIGHT'
    im.pixels.foreach_set(px.ravel()); im.filepath_raw = path; im.file_format = 'PNG' if path.endswith('png') else 'JPEG'; im.save(quality=q); bpy.data.images.remove(im); print('wrote', path, '%.1f MB' % (os.path.getsize(path) / 1e6), flush=True)
def _read(path): im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(h, w, 4)[::-1].copy()

# =================================================================== 3. products for the adverts: simple shapes, rendered once as cut-outs
GOODS = (('cafea', 'corn', 'portocale', 'soc', 'inghetata', 'vin'), ('telefon', 'casti', 'crema', 'canapea', 'carti', 'valiza'))
def _pm(name, col, rough=.4, metal=0., coat=0., sss=0., noise=None, alpha=1., bump=0., trans=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, Lk = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']; b.inputs['Base Color'].default_value = (*lin(hexc(col)), 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal; b.inputs['Coat Weight'].default_value = coat; b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Alpha'].default_value = alpha; b.inputs['Transmission Weight'].default_value = trans
    if noise or bump: t = N.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = (noise or (None, 14))[1]; t.inputs['Detail'].default_value = 6; g = N.new('ShaderNodeTexCoord'); Lk.new(g.outputs['Object'], t.inputs['Vector'])
    if noise: x = N.new('ShaderNodeValToRGB'); x.color_ramp.elements[0].position, x.color_ramp.elements[1].position = .35, .68; x.color_ramp.elements[0].color = (*lin(hexc(col)), 1); x.color_ramp.elements[1].color = (*lin(hexc(noise[0])), 1); Lk.new(t.outputs['Fac'], x.inputs['Fac']); Lk.new(x.outputs['Color'], b.inputs['Base Color'])
    if bump: q = N.new('ShaderNodeBump'); q.inputs['Strength'].default_value = bump; Lk.new(t.outputs['Fac'], q.inputs['Height']); Lk.new(q.outputs['Normal'], b.inputs['Normal'])
    return m
def _goods(name, at):
    """Builds one product standing at `at` (x, z), about 2 units high, in front of a camera looking along +y."""
    def add(part, mat, pos=(0, 0, 0), rot=None, scale=None, soft=True):
        V, F = moved(part, pos, rot, scale); me = bpy.data.meshes.new(name); me.from_pydata(np.c_[V[:, 0] + at[0], -V[:, 2], V[:, 1] + at[1]].tolist(), [], [tuple(map(int, f)) for q in F for f in q]); me.materials.append(mat); me.polygons.foreach_set('use_smooth', [soft] * len(me.polygons)); me.update(); me.set_sharp_from_angle(angle=.7); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
    P = _pm; sph = lambda r, k=32, sz=1.: lathe([(r * math.sin(a), -r * sz * math.cos(a)) for a in np.linspace(0, math.pi, k // 2 + 1)], k); r = _rng(name)
    if name == 'cafea':
        w = P('ceramica', '#f4efe6', .12, coat=.6); add(lathe([(0, 0), (.45, 0), (.5, .04), (1.05, .16), (1.08, .19), (1.02, .19), (.5, .08), (0, .07)], 64), w); add(lathe([(0, .08), (.30, .08), (.33, .13), (.52, .28), (.68, .62), (.74, 1.0), (.75, 1.06), (.72, 1.06), (.70, 1.0), (.64, .64), (.5, .34), (0, .2)], 64), w)
        add(lathe([(0, .945), (.40, .945), (.62, .945), (.69, .95)], 64), P('crema', '#a8692f', .35, noise=('#d9a566', 2.2))); add(tube([(.62 + .42 * math.sin(t) ** .8, .66 + .24 * math.cos(t) - .05 * math.sin(t), 0) for t in np.linspace(.02, 3.12, 22)], .055, 14), w); add(tube([(-.9, .2, .55), (-.2, .22, .95)], .025, 8), P('inox', '#c8c8c8', .2, 1.))
        for i in range(9): add(sph(.09, 16, 1.5), P('boaba%d' % i, '#4a2814', .3), (-1.0 + .12 * (i % 5) + r.uniform(-.03, .03), .22 + .0 * i, .45 + .16 * (i // 5)), ('n', r.uniform(0, 180)))
    if name == 'corn':
        m = P('coaja', '#a8581c', .32, coat=.3, noise=('#e3a04a', 3.), bump=.25)
        for dx, dz, dn, sc, turn in ((-.12, .42, 0, 1., 8), (.35, .95, -.5, .85, -16)):
            t = np.linspace(-1, 1, 90); R = []
            for q in t: rad = .42 * (1 - abs(q) ** 2.2) ** .75 + .05; st = 1 + .10 * abs(math.sin(q * 5.2 * math.pi / 1.05)); a = q * 1.75; c = A([.95 * math.sin(a), -.95 * math.cos(a) + .95, 0]); d = A([math.sin(a), -math.cos(a), 0]); th = np.arange(24) / 24 * TAU; R.append(c + rad * st * (np.cos(th)[:, None] * d + .92 * np.sin(th)[:, None] * A([0, 0, 1])))
            add(loft(np.array(R)), m, (dx, dz, dn), ('n', turn), sc)
    if name == 'portocale':
        m = P('coaja_p', '#ef7f12', .38, coat=.25, bump=.12, sss=.15); add(sph(.72, 48, .96), m, (-.42, .7, -.25)); add(sph(.62, 48, .96), m, (.62, .6, -.55)); add(lathe([(.70 * math.sin(a), -.70 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 16)], 48), m, (.42, .66, .5), ('u', 74)); H = lambda q, z, c, n: add(lathe([(0, z), (q, z)], 48), P(c, c, .3, coat=.5), (.42, .66, .5), ('u', 74))
        H(.70, .002, '#f3a02a', 0); H(.63, .006, '#fbe3b0', 0)
        for i in range(10): a0, a1 = i * TAU / 10 + .05, (i + 1) * TAU / 10 - .05; c = (a0 + a1) / 2; p = [(.07 * math.cos(c), .07 * math.sin(c))] + [(.58 * math.cos(a), .58 * math.sin(a)) for a in np.linspace(a0, a1, 7)]; V, F = extrude(p, 0, .02, 'z'); add((V, F), P('pulpa%d' % i, '#f58a14', .15, coat=.8, sss=.3, noise=('#ffb648', 9.)), (.42, .665, .505), ('u', 74))
        add(moved(loft([[(x, .10 * math.sin(math.pi * x / .8) * s_, .06 * math.sin(math.pi * x / .8)) for s_ in (-1, -.4, .4, 1)] for x in np.linspace(.01, .79, 12)], closed=False, caps=False), (0, 0, 0), ('n', 30)), P('frunza', '#3f7d2a', .4), (-.42, 1.36, -.2))
    if name == 'soc':
        add(lathe([(0, .0), (.42, 0), (.44, .04), (.52, 1.75), (.485, 1.75), (.42, .09), (0, .08)], 64), P('sticla', '#ffffff', .02, alpha=.28)); add(lathe([(0, .09), (.415, .09), (.475, 1.48), (0, 1.48)], 64), P('sirop', '#dfe07a', .08, alpha=.88, noise=('#f0eda0', 1.5)))
        for i in range(7): add(box(.26, .26, .26, .04), P('gheata%d' % i, '#f7fbe8', .05, alpha=.55), (r.uniform(-.24, .24), 1.40 + r.uniform(-.25, .12), r.uniform(-.1, .28)), ('n', r.uniform(0, 90)))
        with_ = lambda q, z, c: add(lathe([(0, z), (q, z)], 40), P('l' + c, c, .3, coat=.4), (.40, 1.72, .22), ('u', 80)); with_(.32, 0, '#e8c52a'); with_(.285, .004, '#fbf3cf'); [add(extrude([(.03 * math.cos(b), .03 * math.sin(b))] + [(.255 * math.cos(a), .255 * math.sin(a)) for a in np.linspace(b - .3, b + .3, 6)], .006, .012, 'z'), P('felie%d' % i, '#f3d84e', .2, coat=.6), (.40, 1.72, .22), ('u', 80)) for i, b in enumerate(np.arange(8) * TAU / 8)]
        add(tube([(-.05, .3, .1), (.18, 2.3, .1)], .03, 10), P('pai', '#2f7d4a', .4)); pet, mid = P('petala', '#fdfdf6', .6, sss=.2), P('mijloc', '#e8d36a', .6)
        for i in range(70): a, q = i * 2.4, .055 * math.sqrt(i); c = A([-.72 + q * math.cos(a), .75 + q * math.sin(a) * .9 + .12 * math.cos(q * 3), .5 + .1 * math.cos(q * 3)]); add(sph(.022, 8), mid, c + [0, 0, .02]); [add(sph(.03, 8, .8), pet, c + [.04 * math.cos(b), .04 * math.sin(b), 0]) for b in np.arange(5) * TAU / 5 + i]
        add(tube([(-.72, .7, .45), (-.6, .2, .3), (-.55, .0, .2)], .025, 8), P('tija', '#5c8a3a', .5))
    if name == 'inghetata':
        add(lathe([(.02, 0), (.46, 1.15), (.49, 1.17), (.49, 1.24), (.0, 1.24)], 48), P('vafa', '#c98a45', .55, noise=('#e2ab64', 5.), bump=.4)); c = P('vafa2', '#a86a2c', .6); [add(tube([(.40 * (t) * math.sin(a + t * s_ * 2.2), 1.15 * t, .40 * t * math.cos(a + t * s_ * 2.2) * 1.02 + .012) for t in np.linspace(.08, .99, 14)], .012, 5), c) for a in np.arange(12) * TAU / 12 for s_ in (-1, 1)]
        for q, z, cc, dx in ((.52, 1.42, '#f3d6dc', -.12), (.46, 1.92, '#fbf1d8', .10), (.34, 2.30, '#7a4526', .0)): add(sph(q, 48, .86), P('cupa' + cc, cc, .4, sss=.25, bump=.5, noise=(cc, 7)), (dx, z, 0)); [add(sph(q * .3, 16, .5), P('margine' + cc, cc, .45, sss=.2, bump=.4), (dx + q * .92 * math.sin(a), z - q * .5, q * .92 * math.cos(a))) for a in np.arange(9) * TAU / 9]
    if name == 'vin':
        add(lathe([(0, 0), (.34, 0), (.36, .04), (.36, 1.35), (.33, 1.5), (.16, 1.72), (.125, 1.85), (.125, 2.3), (.14, 2.3), (.14, 2.38), (0, 2.38)], 48), P('sticla_v', '#14241a', .06, coat=1.), (-.42, 0, 0)); add(lathe([(.129, 2.0), (.131, 2.385), (0, 2.39)], 32), P('folie', '#6d1626', .35, .4), (-.42, 0, 0)); add(lathe([(.364, .35), (.364, 1.1)], 48, -75, 75), P('eticheta', '#efe6cf', .8), (-.42, 0, 0)); add(lathe([(.366, .82), (.366, .9)], 48, -60, 60), P('dunga', '#6d1626', .6), (-.42, 0, 0)); add(lathe([(.366, .5), (.366, .53)], 48, -50, 50), P('dunga2', '#b89a54', .4, .5), (-.42, 0, 0))
        add(lathe([(0, 0), (.36, .01), (.05, .05), (.035, .1), (.035, .75), (.12, .82), (.36, 1.02), (.42, 1.25), (.40, 1.5), (.34, 1.72)], 48), P('pahar', '#dfe8ea', .02, alpha=.22), (.55, 0, .3)); add(lathe([(0, .84), (.12, .835), (.35, 1.03), (.405, 1.22), (0, 1.22)], 48), P('rosu', '#7a0d20', .05, coat=.6), (.55, 0, .3))
        for i in range(26): add(sph(.09, 20), P('strugure%d' % (i % 3), ('#3a1636', '#4a1d44', '#2c1230')[i % 3], .3, coat=.3), (.02 + r.normal(0, .17), .09 + .16 * (i % 3) * r.random(), .62 + r.normal(0, .1)))
    if name == 'telefon':
        def ph(w, h, d, x, z, n, ry, col, face):
            p = [(cx + .13 * math.cos(a), cy + .13 * math.sin(a)) for cx, cy, a0 in ((w / 2 - .13, h / 2 - .13, 0), (-w / 2 + .13, h / 2 - .13, 1), (-w / 2 + .13, -h / 2 + .13, 2), (w / 2 - .13, -h / 2 + .13, 3)) for a in np.linspace(a0 * math.pi / 2, (a0 + 1) * math.pi / 2, 9)]; R = lambda part: moved(part, (0, 0, 0), ('z', ry)); add(R(extrude(p, -d / 2, d / 2)), P('corp' + col, col, .25, .7), (x, z, n)); q = K.inset(p, .035); m = P('ecran', '#101418', .08, coat=.5); add(R(extrude(q, d / 2, d / 2 + .004)), m, (x, z, n))
            if face:
                sc = P('scr', '#1f6f78', .1, coat=.5); b = sc.node_tree.nodes['Principled BSDF']; g = sc.node_tree.nodes.new('ShaderNodeTexGradient'); c = sc.node_tree.nodes.new('ShaderNodeTexCoord'); mp = sc.node_tree.nodes.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, math.radians(90), 0); ra = sc.node_tree.nodes.new('ShaderNodeValToRGB'); ra.color_ramp.elements[0].color = (.9, .25, .06, 1); ra.color_ramp.elements[1].color = (.03, .10, .32, 1); sc.node_tree.links.new(c.outputs['Generated'], mp.inputs[0]); sc.node_tree.links.new(mp.outputs[0], g.inputs[0]); sc.node_tree.links.new(g.outputs[0], ra.inputs[0]); sc.node_tree.links.new(ra.outputs[0], b.inputs['Base Color']); sc.node_tree.links.new(ra.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = .6; add(R(extrude(K.inset(q, .02), d / 2 + .004, d / 2 + .008)), sc, (x, z, n))
                for i in range(12): add(R(moved(box(.15, .15, .012, .004), (-.27 + .27 * (i % 3), -.55 + .28 * (i // 3), d / 2 + .012))), P('ic%d' % i, ('#f4c542', '#ffffff', '#58b368', '#e4572e')[i * 7 % 4], .4), (x, z, n))
            else: [add(moved(R(moved(lathe([(0, 0), (.09, 0), (.09, .03), (.07, .03), (.06, .01), (0, .01)], 24), (dx, dz, d / 2), ('u', 90)))), P('lentila', '#0c0e12', .05, coat=1.), (x, z, n)) for dx, dz in ((-.22, .72), (-.22, .45), (.02, .585))]
        ph(.98, 2.02, .09, -.35, 1.05, .2, 18, '#30343a', True); ph(.98, 2.02, .09, .52, 1.02, -.35, -22, '#8fb0a8', False)
    if name == 'casti':
        m, s = P('negru', '#e9e2d6', .45, coat=.1), P('perna', '#3a3530', .8); a = np.linspace(-1.75, 1.75, 40); add(tube(np.c_[.82 * np.sin(a), 1.05 + .95 * np.cos(a), 0 * a], 0, wh=(.16, .07), up=(0, 0, 1)), m); add(tube(np.c_[.76 * np.sin(a * .55), 1.05 + .88 * np.cos(a * .55), 0 * a], 0, wh=(.2, .08), up=(0, 0, 1)), s)
        for sg in (-1, 1): add(lathe([(0, 0), (.36, 0), (.40, .05), (.40, .16), (.34, .22), (0, .24)], 40), m, (sg * .74, .62, 0), ('n', -90 * sg)); add(lathe([(0, 0), (.38, 0), (.42, .08), (.36, .18), (.2, .18), (0, .1)], 40), s, (sg * .74, .62, 0), ('n', 90 * sg)); add(lathe([(0, 0), (.2, 0), (.2, .012), (0, .012)], 30), P('inel', '#c58a3a', .25, 1.), (sg * .985, .62, 0), ('n', -90 * sg))
    if name == 'crema':
        g, w, o = P('verde', '#7fa08a', .3, coat=.4), P('alb', '#f5f1ea', .35, coat=.3), P('auriu', '#c79a55', .25, 1.)
        add(lathe([(0, 0), (.34, 0), (.36, .04), (.36, 1.2), (.33, 1.3), (.14, 1.36), (.14, 1.45), (0, 1.45)], 48), g, (-.5, 0, 0)); add(lathe([(0, 1.45), (.16, 1.45), (.16, 1.56), (.05, 1.58), (.05, 1.74), (.13, 1.76), (.13, 1.84), (0, 1.86)], 32), o, (-.5, 0, 0)); add(tube([(-.5, 1.80, 0), (-.28, 1.80, .12), (-.22, 1.74, .15)], .035, 10), o); add(lathe([(.363, .35), (.363, .95)], 48, -60, 60), w, (-.5, 0, 0))
        add(lathe([(0, 0), (.44, 0), (.46, .05), (.46, .42), (0, .42)], 48), w, (.42, 0, .35)); add(lathe([(0, .42), (.47, .42), (.47, .66), (.45, .68), (0, .68)], 48), o, (.42, 0, .35)); add(loft([[(x * (1 - .0 * z), z * 1.35 + .1, .17 * (1 - z ** 2) * math.sqrt(max(0, 1 - (x / .27) ** 2)) * sg) for x, sg in [(x, 1) for x in np.linspace(-.26, .26, 12)] + [(x, -1) for x in np.linspace(.26, -.26, 12)]] for z in np.linspace(0, .99, 14)]), g, (.42, .15, -.4)); add(lathe([(0, 0), (.17, 0), (.17, .25), (0, .25)], 32), o, (.42, 0, -.4))
        [add(sph(.1, 16, .4), P('petale', '#f1c9cc', .5, sss=.3), (-.05 + .16 * math.cos(b), .1, .75 + .1 * math.sin(b)), ('n', b * 57)) for b in np.arange(6) * TAU / 6]
    if name == 'canapea':
        f, l = P('stofa', '#c98f2b', .9, bump=.25, noise=('#d8a13c', 60.)), P('lemn', '#5c3a22', .45); add(box(2.5, .32, .95, .08), f, (0, .42, 0)); add(box(2.5, .85, .28, .12), f, (0, .92, -.42), ('u', -8)); [add(box(1.05, .24, .85, .10), f, (sg * .54, .66, .06)) for sg in (-1, 1)]; [add(box(1.02, .55, .22, .10), f, (sg * .54, 1.0, -.22), ('u', -12)) for sg in (-1, 1)]; [add(box(.24, .62, 1., .10), f, (sg * 1.28, .66, 0)) for sg in (-1, 1)]; [add(lathe([(.03, 0), (.05, .28)], 14), l, (x, 0, n)) for x in (-1.15, 1.15) for n in (-.35, .38)]; add(box(.46, .46, .16, .07), P('perna_t', '#2f5d62', .9, bump=.2), (-.85, .98, .05), ('n', 14)); add(box(.42, .42, .15, .07), P('perna_a', '#efe7d8', .9, bump=.2), (.82, .95, .08), ('n', -12))
    if name == 'carti':
        z = 0.
        for i, (c, w, h) in enumerate((('#8c2f2a', 1.7, .26), ('#e3c16f', 1.55, .2), ('#2f5d62', 1.62, .30), ('#efe7d8', 1.4, .17), ('#38506e', 1.5, .24))): t = r.uniform(-14, 14); add(box(w, h, 1.15, .015), P('cop%d' % i, c, .5), (0, z + h / 2, 0), ('z', t)); add(box(w + .004, h * .76, 1.1, .0), P('pag%d' % i, '#efe8d6', .9), (.03, z + h / 2, .035), ('z', t)); z += h
        add(box(1.15, .08, .9, .01), P('des', '#c9572f', .5), (.15, z + .32, .1), ('n', 24)); add(box(1.1, .07, .86, .0), P('pagd', '#f7f1e2', .9), (.17, z + .30, .13), ('n', 24))
    if name == 'valiza':
        m = P('plastic', '#d9633a', .32, coat=.4); add(box(1.25, 1.75, .55, .14), m, (-.1, 1.02, 0)); [add(box(.035, 1.5, .03, .01), P('cant', '#b84d29', .4), (-.1 + x, 1.02, .275)) for x in np.linspace(-.48, .48, 7)]; k = P('gri', '#2b2b2e', .4); [add(lathe([(0, -.05), (.09, -.05), (.09, .05), (0, .05)], 20), k, (x, .08, n), ('n', 90)) for x in (-.55, .35) for n in (-.15, .18)]; add(tube([(-.4, 1.85, -.1), (-.4, 2.32, -.1), (.2, 2.32, -.1), (.2, 1.85, -.1)], .03, 10), k); s = P('palarie', '#e5cf9b', .9, bump=.3, noise=('#d8bd80', 30.)); add(lathe([(0, .30), (.24, .29), (.30, .22), (.33, .02), (.62, -.02), (.64, .0), (.35, .05), (0, .33)], 48), s, (.75, .38, .5), ('u', 62)); add(lathe([(.335, .03), (.325, .11)], 48), P('panglica', '#38506e', .7), (.75, .38, .5), ('u', 62))
def _render_goods(k, out):
    K.clear(); sc = bpy.context.scene
    for i, n in enumerate(GOODS[k]): _goods(n, ((i % 3 - 1) * 3.2, 3.0 * (1 - i // 3) - 2.7))
    c = bpy.data.cameras.new('C'); c.type = 'ORTHO'; c.ortho_scale = 9.6; o = bpy.data.objects.new('C', c); o.location = (0, -20, 3.2); o.rotation_euler = (math.radians(81), 0, 0); sc.collection.objects.link(o); sc.camera = o
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (1, .98, .95, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .75
    for loc, e, s, col in (((-9, -9, 9), 1400, 5, (1, .95, .88)), ((10, -6, 3), 500, 6, (.85, .92, 1)), ((2, 8, 8), 900, 4, (1, 1, 1))): l = bpy.data.lights.new('L', 'AREA'); l.energy = e; l.size = s; l.color = col; q = bpy.data.objects.new('L', l); q.location = loc; q.rotation_euler = (-K.Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(q)
    if 'cycles' not in bpy.context.preferences.addons: bpy.ops.preferences.addon_enable(module='cycles')
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    r = sc.render; r.engine = 'CYCLES'; y = sc.cycles; y.device = 'GPU'; y.samples = 64; y.use_denoising = True; y.time_limit = 15; r.resolution_x, r.resolution_y = 1600, 1000; r.film_transparent = True; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .5; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'; r.filepath = out; bpy.ops.render.render(write_still=True)
def _cut():
    """The product pictures as cut-outs, trimmed: name -> RGBA."""
    R = {}
    for k in (0, 1):
        im = _read(T('goods_%d' % k, 'png')); H, W = im.shape[:2]
        for i, n in enumerate(GOODS[k]): q = im[(i // 3) * H // 2:(i // 3 + 1) * H // 2, (i % 3) * W // 3:(i % 3 + 1) * W // 3].copy(); g = q[..., :3].mean(-1, keepdims=True); q[..., :3] = np.clip(g + (q[..., :3] - g) * 1.55, 0, 1) ** 1.35; a = q[..., 3] > .02; ys, xs = np.where(a.any(1))[0], np.where(a.any(0))[0]; R[n] = q[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
    R['corn'][..., :3] *= A([.88, .84, .50]); R['portocale'][..., :3] *= A([.97, .92, .45])                  # the picture tone curve turns orange into pink; put it back
    return R

# =================================================================== 4. AGE: dirt that follows the shapes above it
# Wall colours in sRGB as they are when clean, worked out from the photos in refs (white window frames and air conditioners in the same light served as the white point; see the guide).
TONES = dict(taupe=(.690, .625, .535), greige=(.705, .668, .600), travertine=(.735, .690, .605), ochre=(.700, .625, .510), concrete=(.660, .625, .555), grey=(.640, .620, .580), white=(.780, .765, .735))
PAINTS = [(.79, .775, .755), (.74, .70, .62), (.70, .60, .46), (.70, .70, .69), (.62, .57, .50)]          # what owners put on their own piece of wall
RUSTY = ('Zinc', 'Iron', 'IronRust', 'Steel', 'Rail', 'ACBracket')
_CUR = None
def age(name, tone=None, soot=1., runs=1., pale=1., rust=1., splash=1., patches=1., flats=1., bleach=1., repaint=.04, cells=None, **bake):
    """Weather a finish() that already exists. tone: a name in TONES, an sRGB colour of the clean wall, or None to keep the tint and only take out half of its yellow.
    All other numbers are strengths, 1 = as in the photos of Magheru; repaint = share of flats painted in another colour. cells = own list [(u0, z0, u1, z1, colour or None)].
    Extra keywords go to the kit's own bake settings, for example plinth=1.2."""
    d = K.MATS[name]
    if not d.get('bake'): raise ValueError('%s is not a finish(): call K.finish(%r, ...) first, or use L.grime() for plain materials' % (name, name))
    if tone is None: t = A(d['tint'] or (.75, .72, .66)); g = t.mean(); d['tint'] = tuple(g + (t - g) * [.62, .8, .62])
    else: d['tint'] = TONES[tone] if isinstance(tone, str) else tuple(tone)
    b = d['bake']; b.update(soot=b['soot'] * .40, streaks=b['streaks'] * .40, patches=0., damp=b['damp'] * .6, dirt=(.235, .215, .185)); b.update(bake); b['life'] = dict(soot=soot, runs=runs, pale=pale, rust=rust, splash=splash, patches=patches, flats=flats, bleach=bleach, repaint=repaint, cells=cells); return name
def age_all(tones=None, **kw):
    """age() for every finish defined so far, with tones = {finish: tone}, and grime() for the plain materials. Call it once, after the finishes and materials and before export."""
    for n, d in list(K.MATS.items()):
        if d.get('bake') and 'life' not in d['bake']: age(n, (tones or {}).get(n), **kw)
    return grime()
CLEAN = ('Room', 'Lamp', 'Dark', 'Glass', 'Curtain', 'Shop light', 'Window lit', 'Sign light', 'Ink', 'Life', 'Cable')
def grime(names=None, k=1.):
    """Dust, runs and scratches on plain coloured materials (frames, sheet metal, plastic, signs). Default: all of them except glass, rooms, lamps and ink."""
    for n in names or [n for n, d in K.MATS.items() if d['color'] is not None and not d.get('bake') and d['alpha'] is None and not n.startswith(CLEAN)]:
        d = K.MATS[n]
        if not d.get('life') and d['color'] is not None: d['life'] = dict(kind='grime', k=k); d['tile'] = 1.7
    return True
def picture(name, sheet, mask=False, rough=.5, two=None, tint=None, metal=0.):
    """Material that shows one of the life_* sheets; mask = holes from the picture's alpha (stays opaque for Nanite)."""
    K.MATS[name] = dict(tex=None, tint=None, color=(1, 1, 1), rough=rough, metal=metal, alpha=None, res=0, nk=1., two=mask if two is None else two, tile=1., bake=None, life=dict(kind='img', sheet=sheet, mask=mask, tint=tint)); return name

def _local(f, P):
    """World points of a building -> (u, z, n) of a facade frame, also for curved ones."""
    if f.R is None: d = P[:, :2] - f.o; return d @ f.d, P[:, 2], d @ f.nrm
    q = P[:, :2] - (f.o - f.nrm * f.R); r = np.hypot(q[:, 0], q[:, 1]) * (1 if f.R > 0 else -1); v = q / np.where(np.abs(r) < 1e-6, 1e-6, r)[:, None]; return np.arctan2(f.nrm[0] * v[:, 1] - f.nrm[1] * v[:, 0], v @ f.nrm) * f.R, P[:, 2], r - f.R
def _survey(G):
    """Points all over the building and a list of every level top surface: what shelters a wall and what drips on it."""
    t0 = time.time(); r = np.random.default_rng(5); frs = []; P, M, FR, TOP, RU = [], [], [], [], []; names = [n for n in K.MATS]
    for c in G.C:
        if c['mat'].startswith(('Glass', 'Room', 'Curtain', 'Life', 'Shop light')): continue
        if not any(c['fr'] is x for x in frs): frs.append(c['fr'])
        fi = [i for i, x in enumerate(frs) if x is c['fr']][0]; mi = names.index(c['mat']); ru = c['mat'].startswith(RUSTY); V = c['V']
        for f in c['F']:
            a, b, d = V[f[:, 0]], V[f[:, 1]], V[f[:, 2]]; e = V[f[:, -1]]; n = np.cross(b - a, d - a) if f.shape[1] == 3 else np.cross(d - a, e - b); l = np.linalg.norm(n, axis=1) + 1e-12; ar = l / 2; k = np.minimum((ar * (2500 if ru else 170) + r.random(len(ar))).astype(int), 400000); i = np.repeat(np.arange(len(f)), k)
            if len(i): s, t = r.random((2, len(i), 1)); w = (s + t > 1) & (f.shape[1] == 3); s, t = np.where(w, 1 - s, s), np.where(w, 1 - t, t); q = a[i] + (b - a)[i] * s + (e - a)[i] * t if f.shape[1] == 3 else (a[i] * (1 - s) + b[i] * s) * (1 - t) + (e[i] * (1 - s) + d[i] * s) * t; P.append(q.astype(np.float32)); M.append(np.full(len(i), mi, np.int16)); FR.append(np.full(len(i), fi, np.int16)); RU.append(np.full(len(i), ru))
            up = (n[:, 2] / l > .8) & (ar > 2e-4)
            if up.any(): TOP.append(np.stack([a, b, d, e], 1)[up].astype(np.float32))
    print('life: %d points, %d level surfaces, %.1f s' % (sum(map(len, P)), sum(map(len, TOP)), time.time() - t0), flush=True)
    return dict(P=np.concatenate(P), M=np.concatenate(M), FR=np.concatenate(FR), RU=np.concatenate(RU), TOP=np.concatenate(TOP), frs=frs, names=names, thin=[i for i, x in enumerate(names) if x.startswith(('Rail', 'Iron', 'Steel', 'Cable', 'Zinc', 'LifeAlu', 'Sheet'))])        # rails and brackets give no shelter
def _grid(u, z, n, u0, z0, W, H, g):
    """Highest value per cell, nan where nothing falls."""
    i, j = ((u - u0) / g).astype(int), ((z - z0) / g).astype(int); ok = (i >= 0) & (j >= 0) & (i < W) & (j < H) & (u >= u0) & (z >= z0); i, j, n = i[ok], j[ok], n[ok]; o = np.argsort(n, kind='stable'); m = np.full((H, W), np.nan, np.float32); m[j[o], i[o]] = n[o]; return m
def _close(m, it=1):
    for _ in range(it):
        p = np.pad(m, 1, constant_values=np.nan); s = np.stack([p[1:-1, 1:-1], p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]]); m = np.where(np.isnan(m), np.where(np.isnan(s).all(0), np.nan, np.nanmax(np.where(np.isnan(s), -99, s), 0)), m)
    return m
def _even(key, n, beta, lo, hi, seed, **kw):
    """Noise whose values are spread evenly over 0..1, so that a threshold is a share of the area."""
    k = 'life_' + key
    if k not in K._NZ: a = fnoise(n, beta, lo, hi, seed, **kw); o = np.empty(a.size, np.float32); o[np.argsort(a, None)] = np.linspace(0, 1, a.size, dtype=np.float32); K._NZ[k] = o.reshape(a.shape)
    return K._NZ[k]
def cells(fr, seed=1):
    """Pieces of wall that belong to one flat, read off the windows of the facade: [(u0, z0, u1, z1)]."""
    ops = getattr(fr, 'ops', []); R = []; r = _rng('cells', seed, len(ops)); ops = [o for o in ops if .5 < o[2] < 3.6 and .7 < o[3] < 2.9]
    if not ops: return []
    ops.sort(key=lambda o: o[1] + o[3] / 2); rows = [[ops[0]]]
    for o in ops[1:]: rows.append([o]) if o[1] + o[3] / 2 - np.mean([q[1] + q[3] / 2 for q in rows[-1]]) > 1.2 else rows[-1].append(o)
    z = [min(q[1] for q in w) for w in rows]; t = [max(q[1] + q[3] for q in w) for w in rows]; lo = [z[0] - .8] + [b - min(.62, max(.1, (b - a) * .55)) for a, b in zip(t, z[1:])]; hi = lo[1:] + [t[-1] + .5]
    for w, a, b in zip(rows, lo, hi):
        w = sorted(w); i = 0; x0 = w[0][0] - 1.6
        while i < len(w): k = int(r.integers(1, 4)); j = min(i + k, len(w)); x1 = (w[j - 1][0] + w[j][0]) / 2 if j < len(w) else w[-1][0] + 1.6; R.append((x0, a, x1, b)); x0 = x1; i = j
    return R
def _aged(d, fr, a0, b0, W, H, ppm, seed, name, C, S):
    """Second coat over the kit's colour C (sRGB, row 0 at the bottom): the causes are worked out on an 8 cm grid and as water running down column by column."""
    q = d['bake']['life']; C = lin(C).astype(np.float32) if W * H < 4e6 else np.concatenate([lin(x).astype(np.float32) for x in np.array_split(C, 8)]); a = (a0 + (np.arange(W) + .5) / ppm).astype(np.float32); b = (b0 + (np.arange(H) + .5) / ppm).astype(np.float32); g = .08; w, h = int(W / ppm / g) + 2, int(H / ppm / g) + 2; r = np.random.default_rng(seed + 77); o = lambda k: (seed * 5.13 + k * 7.7) % 47
    P = S['P']; u, z, n = _local(fr, P); near = (u > a0 - .6) & (u < a[-1] + .6) & (n > -4) & (n < 2.6); me = next((i for i, x in enumerate(S['frs']) if x is fr), -1); mine = near & (S['FR'] == me) & (S['M'] == S['names'].index(name)); Pw = _close(_grid(u[mine], z[mine], n[mine], a0, b0, w, h, g), 1); wall = ~np.isnan(Pw); solid = near & ~np.isin(S['M'], S['thin']); Pa = _grid(u[solid], z[solid], n[solid], a0, b0, w, h, g)
    own = np.where(wall, Pw, np.nan); med = float(np.nanmedian(own)) if wall.any() else 0.; own = np.where(wall, own, med); Pa = np.where(np.isnan(Pa), own, np.maximum(Pa, own)); sh, un = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32); s, e = np.full(w, -9., np.float32), np.zeros(w, np.float32)
    for j in range(h - 1, -1, -1):                      # from the top down: s = how far something above still reaches out against slanting rain, e = soot in the lee right under a ledge
        sh[j] = s - own[j]; un[j] = e; ov = np.clip((Pa[j] - own[j] - .035) * 4, 0, 1); s = np.maximum(s - g * .9, Pa[j]); e = np.maximum(e * math.exp(-g / .30), ov)
    sh = smooth(sh, .03, .55); conc = smooth(_soft(own, 3) - own, .003, .05) + .8 * smooth(_soft(np.minimum(Pa, own + .5), 3) - own, .02, .30); edge = np.clip(_soft(np.where(wall, 0., 1.).astype(np.float32), 2) * 1.6, 0, 1) * wall
    ui, vi = np.clip((a - a0) / g - .5, 0, w - 1.001), np.clip((b - b0) / g - .5, 0, h - 1.001); i, j = ui.astype(int), vi.astype(int); fu, fv = (ui - i).astype(np.float32), (vi - j).astype(np.float32)[:, None]
    def up(m): m = m.astype(np.float32); x = m[:, i] * (1 - fu) + m[:, i + 1] * fu; return x[j] * (1 - fv) + x[j + 1] * fv
    # ---- water: every level surface is a source; it carries dirt over its front edge and down the wall
    T_ = S['TOP']; tu, tz, tn = (x.reshape(-1, 4) for x in _local(fr, T_.reshape(-1, 3))); u0, u1, n0, n1, zt = tu.min(1), tu.max(1), tn.min(1), tn.max(1), tz.max(1); ok = (u1 > a0) & (u0 < a[-1]) & (zt > b0 + .02) & (zt < b[-1]) & (u1 - u0 > .025) & (n1 < 2.6) & (n0 > -3); u0, u1, n0, n1, zt = (x[ok] for x in (u0, u1, n0, n1, zt))
    ci, cj = np.clip(((u0 + u1) / 2 - a0) / g, 0, w - 1).astype(int), np.clip((zt - .06 - b0) / g, 0, h - 1).astype(int); bel = own[np.maximum(cj - 1, 0), ci]; dp = n1 - bel; ok = (dp > .006) & (n0 < bel + .14) & (dp < 2); u0, u1, zt, dp, bel, ci, cj = (x[ok] for x in (u0, u1, zt, dp, bel, ci, cj)); st = np.clip(.40 + 2.6 * dp, 0, .95) * np.where(dp > .75, .12, np.where(dp > .32, .35, 1)) * (1 - .55 * sh[np.maximum(cj - 1, 0), ci])
    Q = [(u0, u1, zt, st * .9, st * np.clip(dp * 7, .10, .8))]; deep = dp > .32
    for s_, e_ in ((u0 - .16, u0 + .06), (u1 - .06, u1 + .16)): Q.append((s_[deep], e_[deep], zt[deep], np.full(deep.sum(), .75), np.full(deep.sum(), .85)))
    if fr.drips: D_ = A(fr.drips); Q.append((D_[:, 0], D_[:, 1], D_[:, 2], np.clip(D_[:, 4], 0, .9), np.clip(D_[:, 4] * D_[:, 3] * .8, 0, .95)))
    def paint(k): x0, x1, zz, v = (np.concatenate([y[c] for y in Q]) for c in (0, 1, 2, k)); jj = ((zz - b0) * ppm - .5).astype(int); i0, i1 = np.clip(((x0 - a0) * ppm).astype(int), 0, W), np.clip(((x1 - a0) * ppm).astype(int) + 1, 0, W); ok = (jj >= 0) & (jj < H) & (i1 > i0); m = np.zeros((H, W + 1), np.float32); np.add.at(m, (jj[ok], i0[ok]), v[ok]); np.add.at(m, (jj[ok], i1[ok]), -v[ok]); return np.clip(np.cumsum(m, 1)[:, :W], 0, 1)
    S1, S2 = paint(3), paint(4); gate = up(wall.astype(np.float32)) > .5; c1 = K._samp(_even('col', 1024, 1.6, 4, 300, 911), a, b[:1], 9.7, ox=o(1))[0]; c2 = K._samp(_even('col', 1024, 1.6, 4, 300, 911), a, b[:1], 5.1, ox=o(2), oy=3)[0]; d1, d2 = np.exp(-1 / ((.05 + .24 * c1 ** 1.6) * ppm)), np.exp(-1 / ((.35 + 2.0 * c2 ** 2) * ppm)); x1, x2 = np.zeros(W, np.float32), np.zeros(W, np.float32)
    for jj in range(H - 1, -1, -1): x1 = np.maximum(x1 * d1, S1[jj]) * gate[jj]; x2 = np.maximum(x2 * d2, S2[jj]) * np.where(gate[jj], 1, .97); S1[jj] = x1; S2[jj] = x2
    V1 = K._samp(_even('run', 2048, 1.15, 5, 700, 921, ax=.012), a, b, 3.1, 11., ox=o(3), oy=o(4)); V2 = K._samp(_even('run', 2048, 1.15, 5, 700, 921, ax=.012), a, b, 4.7, 17., ox=o(5), oy=o(6)); B1 = K._samp(K._nz('m2', 1024, 2.2, 1, 200, 302), a, b, 4.1, ox=o(7), oy=o(8)); B2 = K._samp(_even('blot', 1024, 2.6, 1, 60, 931), a, b, 8.3, ox=o(9), oy=o(10)); fine = K._samp(K._nz('life_f', 1024, .7, 40, None, 941), a, b, 1.3, ox=o(11), oy=o(12))
    fringe = smooth(S1 * 1.08 - V1 * .92, 0, .20) * np.clip(S1 * 1.4, 0, 1); dark = smooth(S2 * 1.05 - V2 * .95, 0, .30) * np.clip(S2 * 1.5, 0, 1); wash = smooth(S2 * 1.15 - .55 - .55 * (1 - V1), 0, .10) * smooth(B2, .30, .62); del S1, S2
    SH = up(sh); D = q['runs'] * (.40 * fringe + .50 * dark); D = 1 - (1 - np.clip(D, 0, .9)) * (1 - np.clip(q['soot'] * (.55 * up(un) * (.55 + .45 * V1) + .24 * up(np.clip(conc, 0, 1)) * (.7 + .3 * B2) + .20 * up(edge) + .16 * SH * B2 + .10 * smooth(B2, .45, 1.)), 0, .8)); D *= 1 + .10 * fine
    # ---- pale zones: open wall between the runs is washed and bleached, more so high up and towards the sun
    hz = np.clip((b - 2) / 22, 0, 1)[:, None]; south = .5 - .5 * (fr.nrm + (fr.d_end @ A([[0, -1], [1, 0]]) if fr.R else fr.nrm))[1] / 2; op = (1 - SH) * (1 - np.clip(D * 1.6, 0, 1)); bl = q['bleach'] * op * (.07 + .10 * hz * (.4 + .6 * south)) * (.55 + .9 * B2); lum = C.mean(-1, keepdims=True)
    # ---- one flat, one colour: small differences everywhere, now and then a repainted piece
    if q['flats']:
        for *c, col in ([tuple(c[:4]) + (c[4] if len(c) > 4 else None,) for c in q['cells']] if q['cells'] else [(*c, None) for c in cells(fr, seed)]):
            i0, i1 = np.searchsorted(a, [c[0], c[2]]); j0, j1 = np.searchsorted(b, [c[1], c[3]]); rr = r.random(5); own_ = col is not None or rr[0] < q['repaint']
            if i1 - i0 < 3 or j1 - j0 < 3: continue
            X = C[j0:j1, i0:i1]
            if own_: t = lin(col if col is not None else PAINTS[int(rr[1] * len(PAINTS)) % len(PAINTS)]).astype(np.float32); m = np.minimum(np.minimum(np.arange(i1 - i0), np.arange(i1 - i0)[::-1])[None], np.minimum(np.arange(j1 - j0), np.arange(j1 - j0)[::-1])[:, None]) / ppm; m = smooth(m + .012 * B1[j0:j1, i0:i1], .0, .015)[..., None] * .92; X[:] = X * (1 - m) + t * (X.mean(-1, keepdims=True) / max(float(X.mean()), 1e-3)) ** .8 * m; D[j0:j1, i0:i1] *= 1 - .55 * m[..., 0] * rr[2]
            else: X *= (1 + q['flats'] * (.085 * (rr[1] - .5) + np.array([.030, .0, -.035]) * (rr[2] - .5) * 1.6)).astype(np.float32)
    # ---- repairs: smooth new mortar in another tone, with a trowelled rim
    for _ in range(r.poisson(q['patches'] * W * H / ppm ** 2 / 100 * .55)):
        pw, ph = r.uniform(.25, 1.3), r.uniform(.2, 1.1); cu, cz = r.uniform(a[0], a[-1]), r.uniform(b[0] + .5, max(b[-1], b[0] + .6)); i0, i1 = np.searchsorted(a, [cu - pw * .7, cu + pw * .7]); j0, j1 = np.searchsorted(b, [cz - ph * .7, cz + ph * .7])
        if i1 - i0 < 6 or j1 - j0 < 6: continue
        e_ = np.maximum(np.abs(a[None, i0:i1] - cu) / (pw / 2), np.abs(b[j0:j1, None] - cz) / (ph / 2)) + .11 * B1[j0:j1, i0:i1]; m = smooth(1 - e_, 0, .05)[..., None]; rim = np.exp(-((1 - e_) / .05) ** 2)[..., None]; X = C[j0:j1, i0:i1]; t = X.mean((0, 1)); t = (t * .45 + t.mean() * .55) * r.uniform(.80, 1.12); m = m * r.uniform(.45, .9); X[:] = (X * (1 - m) + t * (1 + .03 * fine[j0:j1, i0:i1, None]) * m) * (1 - .16 * rim * m.max()); D[j0:j1, i0:i1] *= 1 - .5 * m[..., 0]
    C = C * (1 - bl[..., None]) + (lum * .35 + .62) * bl[..., None]; lum = np.clip(C.mean(-1, keepdims=True) / max(float(C[::9, ::9].mean()), 1e-3), .3, 1.6); D = np.clip(D, 0, .88)
    if q['pale']: k = (q['pale'] * .60 * wash)[..., None]; D *= 1 - .75 * k[..., 0]; C = C * (1 - .45 * k) + np.array(lin((.80, .77, .71)), np.float32) * .45 * k
    if q['splash'] and b0 < 1.6:                                                                    # rain bounces off the pavement: dirt up to knee height, then single drops
        jm = np.searchsorted(b, 1.7); t = (.42 + .30 * c1)[None] * q['splash']; zz = np.maximum(b[:jm, None], 0); s_ = smooth(1 - zz / (t * 1.5), 0, 1); D[:jm] = 1 - (1 - D[:jm]) * (1 - np.clip(.62 * s_ ** 1.4 * (.75 + .25 * B2[:jm]) + .35 * (fine[:jm] > 2.0) * np.clip(1.15 - zz / 1.3, 0, 1), 0, .85))
    dc = lin((.225, .205, .175)).astype(np.float32); D = D[..., None]; C = C * (1 - D) + (dc * .62 + C * np.array([.27, .255, .235], np.float32)) * (.55 + .45 * lum) * D
    if q['rust']:                                                                                   # brackets, rails, hooks that touch the wall bleed a little
        rm = near & S['RU']; ru, rz, rn = u[rm], z[rm], n[rm]; gi, gj = np.clip(((ru - a0) / g).astype(int), 0, w - 1), np.clip(((rz - b0) / g).astype(int), 0, h - 1); t_ = np.abs(rn - own[gj, gi]) < .05; ru, rz = ru[t_], rz[t_]; i_, j_ = ((ru - a0) * ppm).astype(int), ((rz - b0) * ppm).astype(int); ok = (i_ >= 0) & (j_ >= 0) & (i_ < W) & (j_ < H); m = np.zeros((H, W), np.float32); m[j_[ok], i_[ok]] = 1; m *= (B2 > .55); dr = np.exp(-1 / ((.06 + .45 * c2 ** 2) * ppm)); x1 = np.zeros(W, np.float32)
        if ok.any():
            for jj in range(H - 1, -1, -1): x1 = np.maximum(x1 * dr, m[jj]) * gate[jj]; m[jj] = x1
            m = (q['rust'] * .55 * m * (.4 + .6 * V1))[..., None]; C = C * (1 - m) + lin((.45, .29, .17)).astype(np.float32) * (.6 + .4 * lum) * m
    return np.concatenate([srgb(x).astype(np.float32) for x in np.array_split(C, 8)])
_KP, _KB, _KM, _KG, _KW, _KR, _KN = K._paint, K._build, K._bmat, K._group, K.Geo.wall, K.Geo.room, K.Geo.window
def _paint(d, fr, a0, b0, W, H, ppm, seed, name='Wall'):
    C, nm = _KP(d, fr, a0, b0, W, H, ppm, seed, name)
    if d['bake'].get('life') and _CUR is not None and W > 30 and H > 30: C = _aged(d, fr, a0, b0, W, H, ppm, seed, name, C, _CUR)
    return C, nm
def _build(G):
    global _CUR; _finish(G); used = {c['mat'] for c in G.C}; _CUR = _survey(G) if any(K.MATS[m].get('bake') and K.MATS[m]['bake'].get('life') for m in used) else None
    try: return _KB(G)
    finally: _CUR = None
def _finish(G): pass
def _bmat(name, atlas=None):
    d = K.MATS[name]; q = d.get('life')
    if not q or atlas: return _KM(name, atlas)
    m = bpy.data.materials.get(name); bpy.data.materials.remove(m) if m else None; m = bpy.data.materials.new(name); m.use_nodes = True; N, Lk = m.node_tree.nodes, m.node_tree.links; b = N['Principled BSDF']; m.use_backface_culling = not d['two']; b.inputs['Metallic'].default_value = d['metal']; b.inputs['Roughness'].default_value = d['rough'] if d['rough'] is not None else .5
    t = N.new('ShaderNodeTexImage'); t.image = K._image(T('grime_color') if q['kind'] == 'grime' else T(q['sheet'], 'png' if q['mask'] else 'jpg'), False); uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'; Lk.new(uv.outputs[0], t.inputs[0]); c = d['color'] if q['kind'] == 'grime' else q.get('tint')
    if c is not None: x = N.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = 1; Lk.new(t.outputs[0], x.inputs[6]); x.inputs[7].default_value = (*np.minimum(lin(c) * (1.12 if q['kind'] == 'grime' else 1), 1), 1); Lk.new(x.outputs[2], b.inputs['Base Color'])
    else: Lk.new(t.outputs[0], b.inputs['Base Color'])
    if q['kind'] == 'grime': e = N.new('ShaderNodeTexImage'); e.image = K._image(T('grime_rough', 'png'), True); Lk.new(uv.outputs[0], e.inputs[0]); s = N.new('ShaderNodeSeparateColor'); Lk.new(e.outputs[0], s.inputs[0]); Lk.new(s.outputs[1], b.inputs['Roughness'])
    if q.get('mask'): e = N.new('ShaderNodeMath'); e.operation = 'ROUND'; Lk.new(t.outputs[1], e.inputs[0]); Lk.new(e.outputs[0], b.inputs['Alpha'])
    return m
def _group(m):
    d = K.MATS[m]; return 'glass' if d['alpha'] is not None and d['alpha'] < 1 else _KG(m)            # anything see-through keeps out of the opaque meshes, whatever its name
def _wall(s, shape, ops=(), *a, **k):
    if s.F.name != 'world': s.F.ops = getattr(s.F, 'ops', []) + [(o.u, o.z, o.w, o.h) for o in ops]
    return _KW(s, shape, ops, *a, **k)
def install(): K._paint, K._build, K._bmat, K._group, K.Geo.build, K.Geo.wall = _paint, _build, _bmat, _group, _build, _wall
install()

# =================================================================== 5. the sheets: adverts, signs, papers (all names and slogans are invented)
def _ico(c, kind, x, y, s, col, bg):
    """Small signs inside a circle of radius s round (x, y), one colour on a ground colour."""
    L, D, R, P = c.line, c.disc, c.rect, c.poly; w = s * .16; an = lambda a0, a1, r, k=16, q=1.: [(x + r * math.cos(math.radians(a)), y + r * q * math.sin(math.radians(a))) for a in np.linspace(a0, a1, k)]
    if kind == 'cross': R(x - s * .28, y - s * .85, s * .56, s * 1.7, col); R(x - s * .85, y - s * .28, s * 1.7, s * .56, col)
    if kind == 'bread': D(x, y, s * .95, col, ry=s * .5, rot=-.35); [L([(x + d * s - s * .1, y - s * .30 - d * s * .33), (x + d * s + s * .14, y + s * .18 - d * s * .33)], w * .8, bg) for d in (-.45, -.05, .35)]
    if kind == 'euro': c.ring(x, y, s * .85, w, col); c.text(x, y + s * .42, '€', s * 1.15, 'bold', col, 'c')
    if kind == 'bank': P([(x - s, y - s * .35), (x, y - s * .95), (x + s, y - s * .35)], col); [R(x + d * s - s * .12, y - s * .22, s * .24, s * .8, col) for d in (-.66, -.22, .22, .66)]; R(x - s, y + s * .66, s * 2, s * .22, col)
    if kind == 'phone': R(x - s * .5, y - s * .95, s, s * 1.9, col, r=s * .18); R(x - s * .38, y - s * .72, s * .76, s * 1.3, bg); D(x, y + s * .76, s * .1, bg)
    if kind == 'cup': P([(x - s * .7, y - s * .25), (x + s * .5, y - s * .25), (x + s * .32, y + s * .6), (x - s * .5, y + s * .6)], col); c.ring(x + s * .55, y + s * .05, s * .24, w * .7, col); R(x - s * .85, y + s * .72, s * 1.5, s * .13, col, r=4); [L([(x + d * s, y - s * .42), (x + d * s + s * .1, y - s * .62), (x + d * s - s * .04, y - s * .8), (x + d * s + s * .06, y - s * .98)], w * .5, col) for d in (-.35, -.05, .25)]
    if kind == 'book': P([(x, y - s * .55), (x - s, y - s * .75), (x - s, y + s * .5), (x, y + s * .75)], col); P([(x + w * .4, y - s * .55), (x + s, y - s * .75), (x + s, y + s * .5), (x + w * .4, y + s * .75)], col)
    if kind == 'glasses': [c.ring(x + d * s * .5, y, s * .38, w, col) for d in (-1, 1)]; L(an(200, 340, s * .16), w * .8, col); [L([(x + d * s * .88, y - s * .1), (x + d * s, y - s * .4)], w * .8, col) for d in (-1, 1)]
    if kind == 'pretzel': k = [(-.42, .62), (-.12, .28), (.22, -.12), (.62, -.45), (.86, -.12), (.72, .34), (.36, .66), (0, .74), (-.36, .66), (-.72, .34), (-.86, -.12), (-.62, -.45), (-.22, -.12), (.12, .28), (.42, .62)]; k = np.array(k); t = np.linspace(0, len(k) - 1, 90); k = np.c_[np.interp(t, range(len(k)), k[:, 0]), np.interp(t, range(len(k)), k[:, 1])]; e = np.pad(k, ((4, 4), (0, 0)), 'edge'); k = sum(e[i:i + len(k)] for i in range(9)) / 9; L([(x + s * a, y - s * b) for a, b in k * 1.08], w * 1.5, col)
    if kind == 'flower': [D(x + s * .52 * math.cos(q), y + s * .52 * math.sin(q), s * .40, col) for q in np.arange(6) * TAU / 6]; D(x, y, s * .26, bg)
    if kind == 'shoe': P([(x - s, y - s * .3), (x - s * .4, y - s * .2), (x + s * .1, y + s * .15), (x + s * .75, y + s * .25), (x + s, y + s * .5), (x + s, y + s * .62), (x - s, y + s * .62)], col); R(x - s, y + s * .68, s * 2, s * .13, col)
    if kind == 'clock': c.ring(x, y, s * .8, w, col); L([(x, y - s * .5), (x, y), (x + s * .36, y + s * .2)], w * .8, col)
    if kind == 'paper': R(x - s * .75, y - s * .85, s * 1.5, s * 1.7, col); [R(x - s * .58, y - s * .62 + i * s * .3, s * (1.16 if i else .7), s * .12, bg) for i in range(5)]
    if kind == 'bottle': R(x - s * .4, y - s * .35, s * .8, s * 1.25, col, r=s * .12); R(x - s * .16, y - s * .75, s * .32, s * .45, col); R(x - s * .3, y - s * .95, s * .6, s * .22, col)
    if kind == 'copy': R(x - s * .8, y - s * .8, s * 1.1, s * 1.3, col); R(x - s * .45, y - s * .5, s * 1.2, s * 1.4, bg); R(x - s * .35, y - s * .4, s * 1.1, s * 1.3, col)
    if kind == 'seal': [P([(x + s * .95 * math.cos(q - .13), y + s * .95 * math.sin(q - .13)), (x + s * 1.0 * math.cos(q + .13), y + s * 1.0 * math.sin(q + .13)), (x, y)], col) for q in np.arange(16) * TAU / 16]; c.ring(x, y, s * .6, w * .5, bg)
    if kind == 'plane': P([(x + s, y - s * .55), (x + s * .2, y + s * .05), (x + s * .35, y + s * .8), (x + s * .15, y + s * .85), (x - s * .2, y + s * .3), (x - s * .6, y + s * .55), (x - s * .75, y + s * .45), (x - s * .5, y + s * .12), (x - s, y - s * .12), (x - s * .9, y - s * .28), (x - s * .35, y - s * .2), (x + s * .2, y - s * .55), (x + s * .75, y - s * .8)], col)
    if kind == 'hanger': L([(x - s, y + s * .5), (x, y - s * .1), (x + s, y + s * .5), (x - s, y + s * .5)], w, col); L([(x, y - s * .1), (x, y - s * .3)] + an(150, -80, s * .22)[:0] + [(x + s * .2, y - s * .5), (x + s * .1, y - s * .75), (x - s * .15, y - s * .7)], w, col)
    if kind == 'scissors': L([(x - s * .75, y - s * .8), (x + s * .4, y + s * .5)], w, col); L([(x + s * .75, y - s * .8), (x - s * .4, y + s * .5)], w, col); c.ring(x + s * .5, y + s * .65, s * .26, w * .8, col); c.ring(x - s * .5, y + s * .65, s * .26, w * .8, col)
    if kind == 'gem': P([(x - s * .9, y - s * .2), (x - s * .5, y - s * .7), (x + s * .5, y - s * .7), (x + s * .9, y - s * .2), (x, y + s * .85)], col); L([(x - s * .9, y - s * .2), (x + s * .9, y - s * .2)], w * .4, bg); L([(x - s * .3, y - s * .2), (x, y + s * .8), (x + s * .3, y - s * .2)], w * .4, bg)
    if kind == 'ham': D(x, y, s * .9, col, ry=s * .62, rot=.4); D(x + s * .15, y + s * .05, s * .3, bg, ry=s * .22, rot=.4)
    if kind == 'hammer': c.line([(x - s * .7, y + s * .8), (x + s * .35, y - s * .35)], w * 1.4, col); P([(x - s * .1, y - s * .8), (x + s * .9, y + s * .1), (x + s * .65, y + s * .35), (x - s * .35, y - s * .55)], col)
    if kind == 'needle': L([(x - s * .8, y + s * .8), (x + s * .7, y - s * .7)], w * .8, col); c.ring(x + s * .68, y - s * .68, s * .16, w * .6, col); t = np.linspace(0, 1, 30); L([(x + s * (.68 - 1.3 * q), y - s * (.68 - .5 * math.sin(q * 9))) for q in t], w * .35, col)
    if kind == 'sun': c.edges(_edges(_cw([(x + s * .5 * math.cos(q), y + s * .2 - s * .5 * math.sin(q)) for q in np.linspace(0, math.pi, 24)])), col); [L([(x + s * .66 * math.cos(q), y + s * .2 - s * .66 * math.sin(q)), (x + s * math.cos(q), y + s * .2 - s * math.sin(q))], w * .8, col) for q in np.linspace(.12, math.pi - .12, 7)]; R(x - s, y + s * .34, s * 2, s * .14, col, r=4)
    if kind == 'tree': [D(x + dx * s, y + dy * s, r_ * s, col) for dx, dy, r_ in ((0, -.5, .42), (-.42, -.2, .36), (.42, -.2, .36), (-.15, -.1, .4), (.2, -.05, .36))]; P([(x - s * .1, y), (x + s * .1, y), (x + s * .2, y + s * .9), (x - s * .2, y + s * .9)], col)
    if kind == 'thread': t = np.linspace(0, 1, 90); L([(x + s * (-1 + 2 * q), y + s * .55 * math.sin(q * 12.5) * (1 - abs(2 * q - 1) * .6)) for q in t], w * 1.1, col); D(x + s, y, s * .17, col)
    if kind == 'house': P([(x - s, y - s * .05), (x, y - s * .9), (x + s, y - s * .05), (x + s * .72, y - s * .05), (x + s * .72, y + s * .8), (x - s * .72, y + s * .8), (x - s * .72, y - s * .05)], col); [R(x + d * s * .22 - s * .05, y - s * .05, s * .1, s * .28, bg) for d in (-1, 1)]; R(x - s * .36, y + s * .2, s * .72, s * .26, bg, r=6); R(x - s * .05, y + s * .4, s * .1, s * .4, bg)
    if kind == 'heart': [D(x + d * s * .4, y - s * .25, s * .48, col) for d in (-1, 1)]; P([(x - s * .82, y - s * .02), (x + s * .82, y - s * .02), (x, y + s * .9)], col)
def _bubbles(c, x, y, w, h, col, n, seed, r=(10, 60), op=.18): q = np.random.default_rng(seed); [c.disc(x + q.random() * w, y + q.random() * h, q.uniform(*r), col, op * q.uniform(.4, 1)) for _ in range(n)]
def _bands(c, P):
    """The long bands and the roof boards. Each is one repeat: left and right edges match."""
    W = 4096; X = lambda n, *a, **k: c.img(P[n], *a, **k) if n in P else None
    y = AT['band_net'][2]; c.grad(0, y, W, 400, '#17706a', '#0c4a47'); t = np.linspace(0, 1, 260)
    for k in range(5): c.line(np.c_[t * W, y + 205 + (60 + 34 * k) * np.sin(t * TAU * 2 + k * .5) * np.cos(t * TAU)], 5 + 2 * k, '#d9e14c', .16)
    c.text(330, y + 180, 'Internet cât pentru tot blocul.', 158, 'bold'); c.text(336, y + 300, 'Fibră în 24 de ore, fără contract pe doi ani', 84, 'sans', '#e6f0d9'); X('telefon', 2560, y + 392, 360, shadow=.4); c.rect(2780, y + 118, 470, 164, '#d9e14c', r=82); c.text(3015, y + 228, '39 lei / lună', 78, 'bold', '#0c4a47', 'c', fit=420); _ico(c, 'thread', 3440, y + 200, 82, '#d9e14c', '#0c4a47'); c.text(3570, y + 236, 'firicel', 124, 'boldit', '#ffffff')
    y = AT['band_banca'][2]; c.grad(0, y, W, 400, '#27405f', '#182b44'); c.poly([(2500, y), (3000, y), (2760, y + 400), (2260, y + 400)], '#e6a43d'); c.poly([(3030, y), (3090, y), (2850, y + 400), (2790, y + 400)], '#e6a43d', .5); c.text(250, y + 190, 'Știi din prima zi cât plătești.', 150, 'serif', '#ffffff'); c.text(256, y + 305, 'Credit de nevoi personale cu dobândă fixă', 80, 'sans', '#f0d9ae'); c.text(2632, y + 215, '6,9%', 170, 'black', '#182b44', 'c'); c.text(2600, y + 300, 'dobândă fixă', 58, 'semi', '#182b44', 'c'); _ico(c, 'tree', 3240, y + 200, 120, '#e6a43d', '#182b44'); c.text(3400, y + 240, 'Banca Ulmul', 108, 'serif', '#ffffff', fit=620)
    y = AT['band_casnica'][2]; c.rect(0, y, W, 400, '#b8452f'); [c.poly([(k * 256 - 60, y + 400), (k * 256 + 68, y + 400), (k * 256 + 268, y), (k * 256 + 140, y)], '#a83c29') for k in range(16)]; c.rect(0, y + 362, W, 38, '#f2e3c6'); c.text(280, y + 180, 'Le ducem noi până la etajul zece.', 142, 'black', '#fff6e4'); c.text(286, y + 298, 'Frigidere · Aragaze · Mașini de spălat · Livrare gratuită în București', 74, 'semi', '#f7d9a8', fit=2300)
    for i, x in enumerate((2700, 2900, 3100)):                                   # fridge, washing machine, cooker
        h = (320, 210, 215)[i]; c.rect(x, y + 372 - h, 165, h, '#f4f1ea', r=10); c.rect(x + 140, y + 372 - h, 25, h, '#cfcac0', r=8)
        if i == 0: c.rect(x + 6, y + 168, 134, 4, '#a9a59c'); c.rect(x + 14, y + 90, 9, 60, '#8a8780'); c.rect(x + 14, y + 190, 9, 90, '#8a8780')
        if i == 1: c.disc(x + 72, y + 275, 58, '#a9b4ba'); c.disc(x + 72, y + 275, 44, '#33424c'); c.disc(x + 58, y + 262, 16, '#7d93a0', .7); c.rect(x + 12, y + 176, 60, 18, '#cfcac0'); c.disc(x + 120, y + 186, 10, '#8a8780')
        if i == 2: c.rect(x + 12, y + 235, 118, 92, '#2f3437', r=6); c.rect(x + 22, y + 214, 98, 8, '#8a8780'); [c.disc(x + 24 + 24 * k, y + 180, 8, '#55524c') for k in range(5)]
    _ico(c, 'house', 3440, y + 185, 105, '#fff6e4', '#b8452f'); c.text(3580, y + 230, 'Casnica', 122, 'bold', '#fff6e4', fit=470)
    y = AT['band_cafea'][2]; c.grad(0, y, W, 400, '#4a2c1c', '#2a170e'); c.glow(2500, y + 200, 900, '#c9803c', .55); c.glow(700, y + 260, 900, '#8a5227', .35); X('cafea', 2500, y + 372, 330, shadow=.4); X('corn', 3020, y + 385, 300, shadow=.4); c.text(300, y + 215, 'Dimineața începe cu Zori.', 172, 'serifit', '#f7e6cb'); c.text(306, y + 318, 'Cafea proaspăt prăjită în Obor, din 1994 încoace', 72, 'sans', '#d9b588'); _ico(c, 'sun', 3420, y + 190, 100, '#f0b45a', '#2a170e'); c.text(3560, y + 238, 'Zori', 170, 'serif', '#f7e6cb')
    y = AT['band_soc'][2]; c.grad(0, y, W, 400, '#e9e6a0', '#b9cf6a'); _bubbles(c, 0, y + 40, W, 320, '#ffffff', 90, 5, (6, 46), .5); X('soc', 2420, y + 392, 370, shadow=.25); X('portocale', 2850, y + 388, 250, shadow=.25); c.text(300, y + 210, 'Vara are gust de soc.', 176, 'black', '#2f6b34'); c.text(308, y + 318, 'Băutură din flori de soc și lămâi, la rece', 78, 'semi', '#3f7a3a'); _ico(c, 'flower', 3290, y + 200, 92, '#2f6b34', '#f3e27a'); c.text(3410, y + 238, 'Florisoc', 140, 'boldit', '#2f6b34', fit=580)
    y = AT['roof_soc'][2]; c.grad(0, y, W, 512, '#3f8a45', '#246030'); _bubbles(c, 0, y + 60, W, 400, '#d8ec8c', 60, 8, (20, 90), .16); [_ico(c, 'flower', x, y + yy, s, '#f6f3cf', '#eccf4c') for x, yy, s in ((180, 170, 70), (420, 360, 110), (690, 160, 95), (3420, 180, 80), (3660, 370, 115), (3920, 190, 90))]; X('soc', 1020, y + 500, 470, shadow=.3); c.text(1280, y + 290, 'Florisoc', 300, 'boldit', '#ffffff', shadow=8); c.text(1300, y + 420, 'Vara are gust de soc.', 118, 'bold', '#f2ec9a'); X('portocale', 3080, y + 490, 330, shadow=.3)
    y = AT['roof_cafea'][2]; c.grad(0, y, W, 512, '#d9973f', '#a85a22'); up = c.a[:y].copy(); [c.poly([(2048, y + 600), (2048 + 3000 * math.cos(q - .05), y + 600 - 3000 * math.sin(q - .05)), (2048 + 3000 * math.cos(q + .05), y + 600 - 3000 * math.sin(q + .05))], '#f3c877', .35) for q in np.arange(.1, 3.1, .2)]; c.a[:y] = up; c.a[y + 512:] = hexc('#8a8680'); X('cafea', 620, y + 480, 400, shadow=.4); c.text(1150, y + 285, 'Cafea Zori', 280, 'serif', '#3a1f10'); c.text(1160, y + 420, 'Bucureștiul se trezește cu noi.', 128, 'serifit', '#fff3da'); X('cafea', 3480, y + 480, 400, shadow=.4)
_SG = {  # name: ground, letters, second colour, font, main words, small words, icon, style
    'farmacie': ('#1f7a46', '#ffffff', '#bfe6c8', 'bold', 'FARMACIA TEIULUI', 'Rețete compensate și gratuite', 'cross', 0), 'brutarie': ('#5b3420', '#f5dfb5', '#e0a95a', 'serifit', 'Brutăria din Colț', 'pâine caldă · plăcinte · cozonac', 'bread', 0), 'schimb': ('#f1c933', '#1c1c1c', '#a81f1f', 'black', 'SCHIMB VALUTAR', 'EXCHANGE · COMISION 0%', 'euro', 1), 'banca': ('#20364f', '#ffffff', '#e6a43d', 'serif', 'Banca Ulmul', 'Agenția Piața Romană', 'tree', 0),
    'telefoane': ('#1b1d22', '#ffffff', '#ef6b2d', 'bold', 'TELEFOANE & HUSE', 'Service GSM · Folii · Încărcătoare', 'phone', 1), 'cafenea': ('#2d3a35', '#f1e7d3', '#c99a5b', 'serifit', 'La Trei Cești', 'cafea de specialitate', 'cup', 2), 'librarie': ('#7a2632', '#f6ead2', '#e0bf86', 'serif', 'LIBRĂRIA FOȘNET', 'carte veche și nouă', 'book', 0), 'optica': ('#f3f4f2', '#24506b', '#3a8fb0', 'bold', 'OPTICĂ MEDICALĂ', 'Consultații · Rame · Lentile', 'glasses', 1),
    'covrigi': ('#c8761f', '#fff4d8', '#5a2c0c', 'black', 'COVRIGI CALZI', 'cu sare · cu mac · cu susan', 'pretzel', 0), 'florarie': ('#e9e4d6', '#4c6b3c', '#c65a78', 'script', 'Florăria Maricica', 'BUCHETE · COROANE · GHIVECE', 'flower', 2), 'incaltaminte': ('#8f2d26', '#ffffff', '#f2c9a0', 'bold', 'ÎNCĂLȚĂMINTE', 'piele naturală · mărimi 35–47', 'shoe', 1), 'ceasuri': ('#17201d', '#d9b566', '#d9b566', 'serif', 'CEASURI & BIJUTERII', 'reparații pe loc', 'clock', 2),
    'chiosc': ('#e8edf0', '#1f3f66', '#c23a2e', 'bold', 'PRESĂ · TUTUN · RĂCORITOARE', 'bilete de autobuz', 'paper', 1), 'parfumerie': ('#30242e', '#eed3c6', '#cfa27e', 'serifit', 'Parfumeria Iasomia', 'arome alese', 'bottle', 2), 'copiere': ('#2f5fa0', '#ffffff', '#ffd84a', 'bold', 'COPIERE · TIPĂRIRE', 'legătorie, plotare, ștampile', 'copy', 1), 'notar': ('#e6e0d0', '#3a3026', '#8a6a3a', 'serif', 'BIROU NOTARIAL', 'etajul 1, interfon 02', 'seal', 2),
    'turism': ('#2b8a9b', '#ffffff', '#ffe08a', 'boldit', 'Vânt din Larg', 'agenție de turism · bilete de avion', 'plane', 0), 'traduceri': ('#f5f2ea', '#8a2b2b', '#444444', 'bold', 'TRADUCERI LEGALIZATE', 'apostile · supralegalizări · 40 de limbi', 'paper', 1), 'curatatorie': ('#dfe9ea', '#2a6a78', '#2a6a78', 'semi', 'CURĂȚĂTORIE CHIMICĂ', 'haine · covoare · perdele, în 24 de ore', 'hanger', 1), 'coafor': ('#3b2a4a', '#f3dcea', '#d98fb5', 'serifit', 'Salon Bucla', 'coafor · frizerie · manichiură', 'scissors', 2),
    'amanet': ('#d9b22a', '#14110a', '#7a1717', 'black', 'AMANET', 'aur · ceasuri · electronice', 'gem', 1), 'mezeluri': ('#f0e4cc', '#8c2a22', '#5c4a2c', 'bold', 'MEZELURI ȘI BRÂNZETURI', 'de la producători din Sibiu', 'ham', 0), 'croitorie': ('#c9c2b4', '#2f2c28', '#a0402c', 'serifit', 'Croitorie de cartier', 'retușuri · fermoare · tivuri', 'needle', 0), 'bricolaj': ('#2f4a2c', '#f2c437', '#ffffff', 'black', 'FIERĂRIE & VOPSELE', 'chei, yale, becuri, scule', 'hammer', 1)}
def _signs(c):
    for i, n in enumerate(SIGNS):
        _, x, y, w, h = AT[n]; bg, fg, c2, font, main, sub, ic, st = _SG[n]; q = hexc(bg); c.grad(x, y, w, h, np.clip(q * 1.10, 0, 1), q * .88); u = x + 96
        if st == 1: c.rect(x, y + h - 18, w, 18, c2); c.rect(x, y, 178, h, c2, .92); _ico(c, ic, x + 89, y + h / 2 - 6, 56, bg if hexc(c2).mean() > .55 or q.mean() > .6 else '#ffffff', c2); u = x + 210
        elif st == 2: c.edges(np.concatenate([_edges(_cw([(x + a, y + a), (x + w - a, y + a), (x + w - a, y + h - a), (x + a, y + h - a)]))[::k_] if k_ > 0 else _edges(_cw([(x + a, y + a), (x + w - a, y + a), (x + w - a, y + h - a), (x + a, y + h - a)])[::-1]) for a, k_ in ((10, 1), (14, -1))]), c2, .9); _ico(c, ic, x + 100, y + h / 2, 50, c2, bg); u = x + 190
        else: _ico(c, ic, x + 100, y + h / 2, 58, c2, bg); u = x + 190
        E, tw = typeset(main, 88, font); k = min(1, (x + w - 40 - u) / tw); c.text(u, y + (98 if sub else 122), main, 88 * k, font, fg); c.text(u + 3, y + 146, sub, 38, 'semi' if st != 2 else 'sans', c2 if (st != 1 or q.mean() < .5) and abs(hexc(c2).mean() - q.mean()) > .12 else fg, fit=x + w - 40 - u)
def _tall(c, P):
    def X(n, *a, **k):
        if n in P: q = c.a[:2048].copy(); c.img(P[n], *a, **k); q[:, x:x + 420] = c.a[:2048, x:x + 420]; c.a[:2048] = q
    x, y = AT['tall_cafea'][1:3]; c.grad(x, y, 420, 2048, '#e0a24a', '#5a2c14'); c.glow(x + 210, y + 1250, 210, '#ffd58a', .6); [c.line([(x + 210 + 46 * math.sin(q * 6 + k) + 40 * (k - 1), y + 1255 - q * 560) for q in np.linspace(0, 1, 40)], np.linspace(26, 4, 40), '#fff1d6', .20) for k in range(3)]; X('cafea', x + 210, y + 1480, 218, shadow=.35); [c.text(x + 210, y + 210 + 112 * i, t, 104, 'serifit', '#3a1c0c', 'c', fit=370) for i, t in enumerate(('Bucureștiul', 'se trezește', 'cu noi.'))]; X('corn', x + 210, y + 1735, 210, shadow=.35); _ico(c, 'sun', x + 210, y + 1840, 62, '#f7dca4', '#5a2c14'); c.text(x + 210, y + 1995, 'Cafea Zori', 74, 'serif', '#f7e6cb', 'c')
    x, y = AT['tall_parfum'][1:3]; c.grad(x, y, 420, 2048, '#2b2036', '#6a3b4c'); c.glow(x + 210, y + 1150, 210, '#e6b9a4', .55); X('crema', x + 210, y + 1420, 390, shadow=.4); c.text(x + 210, y + 330, 'Iasomia', 112, 'script', '#f2d9c8', 'c', fit=360); c.line([(x + 110, y + 400), (x + 310, y + 400)], 3, '#cfa27e'); [c.text(x + 210, y + 500 + 78 * i, t, 58, 'serif', '#f2d9c8', 'c', track=.02, fit=360) for i, t in enumerate(('Frumusețea', 'își ia', 'timp.'))]; c.text(x + 210, y + 1880, 'creme · parfumuri · uleiuri', 34, 'sans', '#e3c2b2', 'c', fit=360); c.text(x + 210, y + 1945, 'PARFUMERIA IASOMIA', 34, 'semi', '#e3c2b2', 'c', fit=370, track=.05)
    x, y = AT['tall_mare'][1:3]; c.grad(x, y, 420, 1230, '#5fb4cf', '#cfeaf0'); c.grad(x, y + 1000, 420, 560, '#1f7f98', '#4fb7b9'); c.grad(x, y + 1540, 420, 508, '#ecd39c', '#d9b877'); c.disc(x + 300, y + 780, 74, '#fff3c4'); t = np.linspace(0, 1, 60)
    for k in range(7): c.line(np.c_[x + t * 420, y + 1060 + k * 70 + (6 + 2 * k) * np.sin(t * (16 - k) + k * 2)], 3 + k, '#e9fbfb', .28 + .05 * k)
    c.poly(np.r_[np.c_[x + t * 420, y + 1548 + 14 * np.sin(t * 7)], [(x + 420, y + 1590), (x, y + 1590)]], '#ffffff', .6); c.poly([(x + 96, y + 1010), (x + 210, y + 1010), (x + 190, y + 1048), (x + 118, y + 1048)], '#f6f1e4'); c.poly([(x + 150, y + 1000), (x + 150, y + 830), (x + 232, y + 995)], '#ffffff'); c.poly([(x + 142, y + 1000), (x + 142, y + 860), (x + 92, y + 995)], '#e2653c'); X('valiza', x + 225, y + 1830, 330, shadow=.3); [c.text(x + 210, y + 240 + 122 * i, t_, 116, 'black', '#ffffff', 'c', fit=370, shadow=5) for i, t_ in enumerate(('Marea', 'te așteaptă'))]; c.text(x + 210, y + 470, '7 nopți de la 890 lei', 46, 'bold', '#0f5266', 'c', fit=370); c.rect(x, y + 1900, 420, 148, '#1f6f83'); _ico(c, 'plane', x + 66, y + 1974, 36, '#ffe08a', '#1f6f83'); c.text(x + 118, y + 1990, 'Vânt din Larg', 46, 'boldit', '#ffffff')
    x, y = AT['tall_inghetata'][1:3]; c.rect(x, y, 420, 2048, '#f3b7bd'); [c.poly([(x, y + k * 256), (x + 420, y + k * 256 - 160), (x + 420, y + k * 256 - 32), (x, y + k * 256 + 128)], '#f7ced1') for k in range(10)]; X('inghetata', x + 210, y + 1640, 800, shadow=.25); [c.text(x + 210, y + 210 + 130 * i, t_, 128, 'black', '#a02c4a', 'c', fit=360) for i, t_ in enumerate(('Trei', 'cupe,', 'un cornet'))]; c.rect(x + 40, y + 1740, 340, 110, '#a02c4a', r=55); c.text(x + 210, y + 1816, '15 lei', 74, 'bold', '#ffffff', 'c'); c.text(x + 210, y + 1960, 'Gelateria Pinguinul', 50, 'boldit', '#a02c4a', 'c', fit=370)
    x, y = AT['tall_vin'][1:3]; c.grad(x, y, 420, 2048, '#efe3cb', '#d9c39a'); c.rect(x, y + 1610, 420, 438, '#5e1626'); X('vin', x + 210, y + 1700, 560, shadow=.35); c.text(x + 210, y + 230, 'Podgoria', 88, 'serifit', '#5e1626', 'c', fit=360); c.text(x + 210, y + 330, 'Dealul Lung', 88, 'serifit', '#5e1626', 'c', fit=360); c.line([(x + 90, y + 380), (x + 330, y + 380)], 3, '#b08a3e'); [c.text(x + 210, y + 460 + 56 * i, t_, 42, 'sans', '#5c4a2c', 'c') for i, t_ in enumerate(('Vin roșu sec,', 'cules la timp.'))]; c.text(x + 210, y + 1850, 'Bun la masă,', 62, 'serif', '#efe3cb', 'c'); c.text(x + 210, y + 1925, 'mai bun în doi.', 62, 'serif', '#efe3cb', 'c', fit=370); c.text(x + 210, y + 2010, 'Consumul excesiv de alcool dăunează sănătății.', 20, 'sans', '#e8d6b4', 'c', fit=390)
    x, y = AT['tall_casti'][1:3]; c.grad(x, y, 420, 2048, '#23424e', '#101f28'); le, ri = c.a[:, x - 200:x].copy(), c.a[:, x + 420:x + 620].copy(); [c.ring(x + 210, y + 1080, 120 + 62 * k, 5, '#e39a3c', .55 - .08 * k) for k in range(5)]; c.a[:, x - 200:x] = le; c.a[:, x + 420:x + 620] = ri; X('casti', x + 210, y + 1270, 360, shadow=.4); [c.text(x + 40, y + 250 + 122 * i, t_, 116, 'black', '#ffffff' if i < 2 else '#e39a3c', fit=350) for i, t_ in enumerate(('Lasă', 'orașul', 'afară.'))]; c.text(x + 40, y + 1620, 'Căști fără fir, 40 de ore', 40, 'semi', '#cfe0e2', fit=340); c.text(x + 40, y + 1672, 'cu o singură încărcare', 40, 'semi', '#cfe0e2', fit=340); c.rect(x + 40, y + 1760, 240, 84, '#e39a3c', r=42); c.text(x + 160, y + 1818, '349 lei', 54, 'bold', '#101f28', 'c'); c.text(x + 40, y + 1960, 'Electro Grivița', 50, 'boldit', '#ffffff', fit=340)
def _posters(c, P):
    X = lambda n, *a, **k: c.img(P[n], *a, **k) if n in P else None; Q = lambda n: AT[n][1:3]; Tt = c.text
    x, y = Q('p_teatru'); c.rect(x, y, 384, 576, '#d8c9a6'); c.disc(x + 192, y + 230, 150, '#b23a2a'); c.poly([(x + 60, y + 420), (x + 150, y + 150), (x + 200, y + 300), (x + 250, y + 120), (x + 330, y + 420)], '#1d1a18'); [c.disc(x + 192 + d * 42, y + 330, 13, '#d8c9a6', ry=8) for d in (-1, 1)]; Tt(x + 192, y + 474, 'Noaptea din', 46, 'serifit', '#1d1a18', 'c'); Tt(x + 192, y + 518, 'strada Teilor', 46, 'serifit', '#1d1a18', 'c'); Tt(x + 192, y + 552, 'Teatrul Mic de Cartier · din 14 martie', 19, 'semi', '#1d1a18', 'c', fit=350); Tt(x + 192, y + 42, 'PREMIERĂ', 28, 'bold', '#b23a2a', 'c', track=.2)
    x, y = Q('p_concert'); c.grad(x, y, 384, 576, '#171a3a', '#5a2a5e'); [c.line([(x + 40, y + 200 + 14 * i), (x + 344, y + 170 + 14 * i)], 2.5, '#f2d16b', .9) for i in range(5)]; [(c.disc(x + 80 + 56 * i, y + 236 - (i * 37) % 60, 12, '#f2d16b', ry=9, rot=-.4), c.line([(x + 90 + 56 * i, y + 234 - (i * 37) % 60), (x + 90 + 56 * i, y + 170 - (i * 37) % 60)], 3.5, '#f2d16b')) for i in range(5)]; Tt(x + 30, y + 360, 'Cvartetul', 60, 'serif', '#ffffff'); Tt(x + 30, y + 418, 'Dunărea', 72, 'serif', '#f2d16b'); Tt(x + 30, y + 470, 'Enescu · Haydn · Bartók', 25, 'sans', '#e7dff0'); Tt(x + 30, y + 536, 'Joi, 22 mai, ora 19', 30, 'bold', '#ffffff')
    x, y = Q('p_carte'); c.rect(x, y, 384, 576, '#2f6d63'); X('carti', x + 192, y + 470, 210, shadow=.35); Tt(x + 192, y + 96, 'TÂRG', 92, 'black', '#f6e7c1', 'c'); Tt(x + 192, y + 176, 'DE CARTE', 72, 'black', '#f6e7c1', 'c', fit=340); Tt(x + 192, y + 226, 'trei zile, o sută de edituri', 26, 'semi', '#bfe0d0', 'c'); Tt(x + 192, y + 532, '6–8 iunie · intrarea liberă', 28, 'bold', '#f6e7c1', 'c')
    x, y = Q('p_reduceri'); c.rect(x, y, 384, 576, '#c22a2a'); Tt(x + 192, y + 110, 'REDUCERI', 84, 'black', '#ffffff', 'c', fit=344); Tt(x + 192, y + 340, '-50%', 210, 'black', '#ffe14a', 'c', fit=350); Tt(x + 192, y + 430, 'la toată colecția de iarnă', 28, 'semi', '#ffffff', 'c', fit=340); c.rect(x + 30, y + 470, 324, 66, '#ffffff'); Tt(x + 192, y + 516, 'ultimele mărimi', 38, 'bold', '#c22a2a', 'c')
    x, y = Q('p_germana'); c.rect(x, y, 384, 576, '#f4efe3'); c.rect(x, y, 384, 210, '#e8b430'); Tt(x + 30, y + 90, 'Vorbești', 66, 'bold', '#222222'); Tt(x + 30, y + 160, 'germană?', 66, 'bold', '#222222'); [Tt(x + 30, y + 270 + 44 * i, t, 30, 'semi', '#333333', fit=324) for i, t in enumerate(('Cursuri de seară, A1–C1', 'Grupe de șase persoane', 'Prima lecție este gratuită'))]; c.rect(x + 30, y + 420, 200, 54, '#222222', r=27); Tt(x + 130, y + 457, 'Înscrie-te', 28, 'bold', '#ffffff', 'c'); Tt(x + 30, y + 540, 'Școala de limbi Punte', 26, 'boldit', '#a05a1a')
    x, y = Q('p_sange'); c.rect(x, y, 384, 576, '#f7f3ee'); c.poly([(x + 192, y + 60)] + [(x + 192 + 105 * math.cos(q), y + 250 + 105 * math.sin(q)) for q in np.linspace(-.45, math.pi + .45, 24)], '#b3202a'); c.disc(x + 150, y + 270, 20, '#d9606a', ry=34, rot=.4); Tt(x + 192, y + 430, 'Donează sânge.', 48, 'bold', '#b3202a', 'c', fit=350); Tt(x + 192, y + 476, 'O jumătate de oră, trei vieți.', 25, 'semi', '#333333', 'c', fit=350); Tt(x + 192, y + 540, 'luni–vineri, 7:30–13:00', 24, 'sans', '#333333', 'c')
    x, y = Q('p_film'); c.grad(x, y, 384, 576, '#0f2c33', '#d97b3a'); c.disc(x + 270, y + 330, 62, '#ffd79a'); [c.rect(x + 14 + i * 46, y + 380 - (i * 53) % 90, 40, 200 + (i * 53) % 90, '#0b1a1f') for i in range(8)]; [c.rect(x + 22 + i * 23, y + 410 + (i * 31) % 60, 7, 9, '#ffcf6a') for i in range(15)]; Tt(x + 28, y + 100, 'Ultimul', 70, 'boldit', '#ffffff'); Tt(x + 28, y + 166, 'troleibuz', 70, 'boldit', '#ffffff'); Tt(x + 28, y + 210, 'un film de familie', 26, 'sans', '#d9e4e4'); Tt(x + 28, y + 552, 'ÎN CINEMATOGRAFE DIN 3 OCTOMBRIE', 19, 'bold', '#ffffff', fit=328)
    x, y = Q('p_meniu'); c.rect(x, y, 384, 576, '#23302b'); c.rect(x + 14, y + 14, 356, 548, '#2b3a34'); Tt(x + 192, y + 78, 'Meniul zilei', 58, 'serifit', '#f3e3bd', 'c'); c.line([(x + 60, y + 100), (x + 324, y + 100)], 2, '#f3e3bd'); [(Tt(x + 34, y + 160 + 52 * i, t, 27, 'semi', '#f5f1e6', fit=240), Tt(x + 350, y + 160 + 52 * i, p, 27, 'bold', '#f3c44a', 'r')) for i, (t, p) in enumerate((('Ciorbă de văcuță', '18'), ('Sarmale cu mămăligă', '29'), ('Șnițel cu piure', '31'), ('Zacuscă și pâine', '16'), ('Papanași', '22')))]; Tt(x + 192, y + 480, 'Felul zilei + supă', 30, 'semi', '#f5f1e6', 'c'); Tt(x + 192, y + 534, '35 lei', 52, 'black', '#f3c44a', 'c')
    x, y = Q('p_ochelari'); c.rect(x, y, 384, 576, '#d7e6ea'); c.disc(x + 192, y + 280, 165, '#ffffff', .8); _ico(c, 'glasses', x + 192, y + 290, 140, '#1f3e4d', '#ffffff'); Tt(x + 192, y + 84, 'Vezi orașul clar.', 48, 'bold', '#1f3e4d', 'c', fit=350); Tt(x + 192, y + 500, 'A doua pereche: 1 leu', 34, 'bold', '#c2552f', 'c', fit=350); Tt(x + 192, y + 545, 'Optica Ochi Senin', 28, 'boldit', '#1f3e4d', 'c')
    x, y = Q('p_telefon'); c.grad(x, y, 384, 576, '#f3f1ec', '#cfd8d6'); X('telefon', x + 200, y + 490, 330, shadow=.3); Tt(x + 28, y + 80, 'Schimbi', 58, 'black', '#15504c'); Tt(x + 28, y + 136, 'telefonul?', 58, 'black', '#15504c'); Tt(x + 28, y + 545, 'Îți luăm vechiul în contul lui.', 26, 'semi', '#15504c', fit=330)
    x, y = Q('p_paine'); c.grad(x, y, 384, 576, '#f0d7a6', '#c98c45'); X('corn', x + 192, y + 430, 270, shadow=.35); Tt(x + 192, y + 90, 'Scoasă', 70, 'serifit', '#5b2f14', 'c'); Tt(x + 192, y + 150, 'din cuptor acum.', 46, 'serifit', '#5b2f14', 'c', fit=350); Tt(x + 192, y + 520, 'Croissant + cafea: 14 lei', 32, 'bold', '#5b2f14', 'c', fit=350)
    x, y = Q('p_expo'); c.rect(x, y, 384, 576, '#e8e2d2'); [c.rect(x + a, y + b, w, h, k) for a, b, w, h, k in ((40, 60, 190, 230, '#c6452b'), (150, 150, 190, 190, '#23364f'), (70, 250, 130, 120, '#e3b23c'))]; c.disc(x + 260, y + 120, 60, '#e8e2d2'); Tt(x + 40, y + 440, 'Forme și linii', 48, 'bold', '#23364f', fit=310); Tt(x + 40, y + 484, 'grafică românească 1960–1980', 24, 'sans', '#23364f', fit=310); Tt(x + 40, y + 540, 'Galeria Pasaj', 28, 'boldit', '#c6452b')
    x, y = Q('c_covrigi'); c.rect(x, y, 384, 300, '#e8a93a'); _ico(c, 'pretzel', x + 100, y + 150, 78, '#7a3d12', '#e8a93a'); Tt(x + 200, y + 120, 'Covrigi', 50, 'black', '#5a2c0c', fit=170); Tt(x + 200, y + 172, 'calzi', 50, 'black', '#5a2c0c'); Tt(x + 200, y + 240, '3 lei', 52, 'black', '#ffffff')
    x, y = Q('c_cafea'); c.grad(x, y, 384, 300, '#3b2417', '#6e4526'); X('cafea', x + 262, y + 230, 125, shadow=.4); Tt(x + 24, y + 80, 'Cafea la pachet', 42, 'serifit', '#f4e2c4', fit=330); Tt(x + 24, y + 250, '9 lei', 62, 'black', '#f0b45a')
    x, y = Q('c_credit'); c.rect(x, y, 384, 300, '#20364f'); c.rect(x, y + 230, 384, 70, '#e6a43d'); Tt(x + 24, y + 80, 'Prima casă,', 50, 'serif', '#ffffff'); Tt(x + 24, y + 136, 'prima rată mică.', 42, 'serif', '#ffffff', fit=336); Tt(x + 24, y + 278, 'Banca Ulmul', 38, 'serif', '#20364f')
    x, y = Q('c_livrare'); c.rect(x, y, 384, 300, '#f4f1ea'); c.rect(x, y, 384, 64, '#b8452f'); Tt(x + 192, y + 46, 'LIVRĂM ACASĂ', 36, 'black', '#ffffff', 'c'); _ico(c, 'house', x + 90, y + 180, 70, '#b8452f', '#f4f1ea'); Tt(x + 185, y + 170, 'în toate', 40, 'bold', '#333333'); Tt(x + 185, y + 214, 'sectoarele', 40, 'bold', '#333333', fit=180); Tt(x + 185, y + 262, 'azi, până la 20', 24, 'semi', '#b8452f')
    x, y = Q('b_net'); c.grad(x, y, 766, 766, '#17706a', '#0b4340'); t = np.linspace(0, 1, 120); [c.line(np.c_[x + t * 766, y + 480 + (50 + 30 * k) * np.sin(t * 7 + k * .5)], 5 + k, '#d9e14c', .22) for k in range(6)]; X('telefon', x + 565, y + 735, 430, shadow=.4); Tt(x + 50, y + 130, 'Tot blocul', 104, 'black', '#ffffff'); Tt(x + 50, y + 236, 'online.', 104, 'black', '#d9e14c'); Tt(x + 50, y + 296, 'Fibră de la 39 lei pe lună', 40, 'semi', '#e6f0d9'); _ico(c, 'thread', x + 100, y + 680, 48, '#d9e14c', '#0b4340'); Tt(x + 170, y + 702, 'firicel', 74, 'boldit', '#ffffff')
    x, y = Q('b_canapea'); c.grad(x, y, 766, 766, '#e9dfcc', '#cbb894'); c.rect(x, y + 560, 766, 206, '#8a6a48'); c.a[y + 560:y + 566, x:x + 766] *= .8; X('canapea', x + 383, y + 660, 300, shadow=.35); Tt(x + 383, y + 120, 'Stai jos.', 120, 'serifit', '#3d2c1c', 'c'); Tt(x + 383, y + 196, 'Canapele făcute la Codlea, livrate în zece zile', 34, 'semi', '#5c4630', 'c', fit=680); Tt(x + 383, y + 730, 'Mobila Buciumul', 50, 'serif', '#f3e6cd', 'c')
    x, y = Q('b_portocale'); c.grad(x, y, 766, 766, '#f7e9b8', '#f0b84a'); X('portocale', x + 400, y + 640, 400, shadow=.3); Tt(x + 50, y + 130, 'Fresh stors', 104, 'black', '#c2541a', fit=660); Tt(x + 50, y + 214, 'pe loc, sub ochii tăi', 56, 'boldit', '#7a3a12', fit=660); Tt(x + 716, y + 726, '12 lei', 84, 'black', '#ffffff', 'r', shadow=5)
    x, y = Q('b_carti'); c.rect(x, y, 766, 766, '#8c2f2a'); X('carti', x + 383, y + 640, 330, shadow=.4); Tt(x + 383, y + 130, 'Citește', 120, 'serif', '#f6ead2', 'c'); Tt(x + 383, y + 216, 'măcar în tramvai.', 74, 'serifit', '#f6ead2', 'c'); Tt(x + 383, y + 722, 'Librăria Foșnet', 54, 'serif', '#e0bf86', 'c')
    x, y = Q('x_sezon'); c.grad(x, y, 510, 766, '#f2ede2', '#d6c6a8'); X('valiza', x + 255, y + 610, 400, shadow=.3); Tt(x + 255, y + 100, 'Pleacă ușor.', 76, 'serifit', '#38506e', 'c', fit=450); c.rect(x, y + 650, 510, 116, '#38506e'); Tt(x + 255, y + 722, 'Valize de cabină, 199 lei', 40, 'bold', '#ffffff', 'c', fit=460)
    x, y = Q('x_cosmetice'); c.grad(x, y, 510, 766, '#eef2ea', '#b9ccb8'); X('crema', x + 255, y + 610, 380, shadow=.3); Tt(x + 255, y + 100, 'Pielea ta', 76, 'serif', '#3d5a48', 'c'); Tt(x + 255, y + 166, 'știe diferența.', 56, 'serifit', '#3d5a48', 'c'); Tt(x + 255, y + 720, 'Laboratorul Verbina', 44, 'serif', '#3d5a48', 'c', fit=460)
def _papers(c):
    """Notes, notices and price tickets for doors, windows and walls, then round and square stickers."""
    big = dict(inchis=('ÎNCHIS', '#b8262a', '#ffffff'), deschis=('DESCHIS', '#2a7a45', '#ffffff'), inchiriez=('ÎNCHIRIEZ|SPAȚIU|COMERCIAL|60 mp', '#f0c52e', '#141414'), vanzare=('DE VÂNZARE|apartament|3 camere', '#e8762c', '#ffffff'), tencuiala=('ATENȚIE!|CADE|TENCUIALA', '#ffffff', '#c0201c'), fumatul=('FUMATUL|INTERZIS', '#ffffff', '#c0201c'), revin=('Revin în|10 minute', '#fbf6d8', '#1d3a8a'), angajam=('ANGAJĂM|lucrător|comercial', '#2f5fa0', '#ffffff'), impinge=('ÎMPINGE', '#222222', '#ffffff'), trage=('TRAGE', '#222222', '#ffffff'), camere=('SPAȚIU|SUPRAVEGHEAT|VIDEO', '#f0c52e', '#141414'), nou=('NOU!|am deschis', '#c2286a', '#ffffff'), lichidare=('LICHIDARE|DE STOC', '#d9281f', '#ffe95a'), chirie=('CAUT|CHIRIE|2 camere, zonă', '#ffffff', '#222222'), plata=('Plata și|cu cardul', '#e6eef2', '#1f4a66'), livrare=('LIVRARE|la domiciliu', '#3a8a4a', '#ffffff'), oferta=('OFERTA|SĂPTĂMÂNII', '#e23b2a', '#ffffff'), reducere=('-30%', '#ffe34a', '#c0201c'), numar1=('9', '#1f3f86', '#ffffff'), numar9=('Sc. B|et. 1–8', '#1f3f86', '#ffffff'))
    note = dict(program=('Program', 'luni – vineri  8–20|sâmbătă  9–17|duminică  închis'), cursuri=('Meditații', 'matematică, română|clasele V–XII|la domiciliul elevului'), meditatii=('Chitară', 'lecții pentru începători|seara și în weekend'), pisica=('PIERDUT PISICĂ', 'tigrată, coadă scurtă|răspunde la Mița|recompensă'), curatenie=('Curățenie', 'scări de bloc, geamuri|birouri, după zugrăvit'), concert2=('SEARĂ FOLK', 'vineri, ora 20|subsolul de la nr. 6'), meniu2=('Azi', 'supă de linte 14|musaca 27|plăcintă cu mere 12'), caine=('Proprietari', 'vă rugăm să strângeți|după căței!|Mulțumim. Comitetul'), interfon=('Interfon', '01 Popa|02 Notar|03 Cabinet|04 Ionescu'), orar2=('Orar', 'consultații 9–13|recoltări 7–10'), cupon=('Cupon', '1 cafea gratis|la zece cumpărate'), anunt1=('ANUNȚ', 'Miercuri se oprește|apa caldă, 9–16.|Administrația'), anunt2=('AVIZ', 'Lucrări la fațadă|etapa II'), anunt3=('Întreținere', 'afișat 15 ale lunii|plata la casierie'))
    r = _rng('papers')
    for n in PAPERS:
        _, x, y, w, h = AT[n]; ink = '#222222'
        if n in big:
            t, bg, fg = big[n]; ls = t.split('|'); c.rect(x, y, w, h, bg); c.edges(np.concatenate([_edges(_cw(urect(x + 9, y + 9, x + w - 9, y + h - 9))), _edges(_cw(urect(x + 14, y + 14, x + w - 14, y + h - 14))[::-1])]), fg, .8); m = len(ls); s = [min(118 if m < 3 else 78, 205 / max(typeset(l, 1, 'black')[1], .01)) for l in ls]; gap = 14; H = sum(q * .74 for q in s) + gap * (m - 1); yy = y + (h - H) / 2
            for l, q in zip(ls, s): c.text(x + w / 2, yy + q * .72, l, q, 'black' if q > 40 else 'bold', fg, 'c'); yy += q * .74 + gap
        elif n in note:
            ti, body = note[n]; c.rect(x, y, w, h, r.choice(['#fbfaf4', '#f6f0d8', '#eef2f4', '#f7e7a0'])); hand = r.random() < .5; col = str(r.choice(['#1c1c1c', '#1d3a8a', '#7a1f1f'])); c.text(x + w / 2, y + 64, ti, 46, 'bold', col, 'c', fit=220); c.line([(x + 40, y + 82), (x + w - 40, y + 82)], 2, col, .7); [c.text(x + w / 2, y + 128 + 40 * i, l, 28, 'boldit' if hand else 'semi', ink, 'c', fit=226) for i, l in enumerate(body.split('|'))]
            if n in ('cursuri', 'meditatii', 'curatenie', 'pisica'): [(c.line([(x + 6 + k * 27, y + h - 74), (x + 6 + k * 27, y + h)], 1.5, '#777777'), [c.line([(x + 13 + k * 27 + 8 * j, y + h - 64), (x + 13 + k * 27 + 8 * j, y + h - 14)], 2, '#888888', .7) for j in range(2)]) for k in range(9)]
        elif n.startswith('ziar'):                                                # old newspaper pasted inside a closed shop: grey columns, no readable text
            c.rect(x, y, w, h, '#d9d2bd'); c.text(x + w / 2, y + 38, ('GAZETA DE SEARĂ', 'ȘTIREA', 'CURIER', 'SPORT')[int(n[-1]) - 1], 36, 'serif', '#3a352b', 'c', fit=230); [c.line([(x + 10 + 60 * k, y + 58 + 9 * j), (x + 10 + 60 * k + (50 if (j * 7 + k) % 6 else 28), y + 58 + 9 * j)], 3, '#6e6656', .7) for k in range(4) for j in range(30) if not (n[-1] in '13' and 6 < j < 17 and k in (1, 2))]
            if n[-1] in '13': c.grad(x + 68, y + 118, 112, 96, '#8a8272', '#b9b19c')
        elif n.startswith('hartie'): c.rect(x, y, w, h, '#cdb48a' if n[-1] == '1' else '#e9e6dc'); [c.line([(x + r.random() * w, y + r.random() * h), (x + r.random() * w, y + r.random() * h)], 2.5, '#000000', .06) for _ in range(9)]
        elif n.startswith('pret'): c.rect(x, y, w, h, ('#ffe34a', '#ffffff', '#ff8a3a')[int(n[-1]) % 3]); c.text(x + w / 2, y + 70, ('Mere', 'Brânză', 'Huse', 'Pâine', 'Roșii', 'Căști')[int(n[-1]) - 1], 50, 'bold', ink, 'c'); c.text(x + w / 2, y + 210, ('4,99', '32,50', '25', '3,50', '7,90', '59')[int(n[-1]) - 1], 104, 'black', '#c0201c', 'c', fit=225); c.text(x + w / 2, y + 290, 'lei', 54, 'bold', ink, 'c')
        elif n.startswith('curs'):
            c.rect(x, y, w, h, '#12161c'); c.text(x + w / 2, y + 34, 'CUMPĂRĂM   VINDEM', 20, 'bold', '#e8e8e8', 'c'); [(c.text(x + 12, y + 78 + 40 * i, a, 30, 'mono', '#e8e8e8'), c.text(x + 160, y + 78 + 40 * i, b, 30, 'mono', '#ff5a2a' if n[-1] == '1' else '#5ae07a', 'r'), c.text(x + 246, y + 78 + 40 * i, d, 30, 'mono', '#ff5a2a' if n[-1] == '1' else '#5ae07a', 'r')) for i, (a, b, d) in enumerate((('EUR', '4,95', '5,03'), ('USD', '4,51', '4,62'), ('GBP', '5,74', '5,90'), ('CHF', '5,20', '5,36'), ('HUF', '1,21', '1,30'), ('SEK', '0,44', '0,48'), ('PLN', '1,12', '1,20')))]
    spec = dict(s_farm=('#1f8a4a', '#ffffff', 'cross', ''), s_card=('#20364f', '#ffffff', None, 'CARD|DA'), s_wifi=('#ffffff', '#1f6f83', None, 'Wi-Fi|gratuit'), s_video=('#f0c52e', '#141414', None, 'VIDEO|24h'), s_nefum=('#ffffff', '#c0201c', None, 'FĂRĂ|FUMAT'), s_trage=('#e8e8e4', '#222222', None, 'TRAGE'), s_imp=('#e8e8e4', '#222222', None, 'ÎMPINGE'), s_cafea=('#5a2f1a', '#f3dcb4', 'cup', ''), s_pct=('#d9281f', '#ffffff', None, '-20%'), s_nou=('#ffe34a', '#c0201c', None, 'NOU'), s_oras=('#8a5aa0', '#ffffff', 'house', ''), s_bio=('#6a9a3a', '#ffffff', 'tree', ''), s_24=('#17201d', '#5ae07a', None, 'NON|STOP'), s_scut=('#2f5fa0', '#ffffff', None, 'PAZĂ'), s_inima=('#ffffff', '#c22a4a', 'heart', ''), s_floare=('#f3b7bd', '#a02c4a', 'flower', ''))
    for n in STICK:
        _, x, y, w, h = AT[n]; bg, fg, ic, t = spec[n]; c.rect(x, y, w, h, bg)
        if ic: _ico(c, ic, x + w / 2, y + h / 2, 86, fg, bg)
        else: ls = t.split('|'); [c.text(x + w / 2, y + h / 2 + 32 + (i - (len(ls) - 1) / 2) * 84, l, 86, 'black', fg, 'c', fit=216) for i, l in enumerate(ls)]
def make_ads():
    t = time.time(); P = _cut() if os.path.exists(T('goods_1', 'png')) else {}
    if not P: print('note: run "-- props" first; the adverts are drawn without product pictures')
    for sheet, fs in (('ads_a', (lambda c: _bands(c, P), _signs)), ('ads_b', (lambda c: _tall(c, P), lambda c: _posters(c, P), _papers))):
        c = Cv(4096, 4096, '#8a8680')
        for f in fs: f(c)
        for i, (n, (s, x, y, w, h)) in enumerate(AT.items()):
            if s != sheet: continue
            q = Cv(1, 1); q.w, q.h, q.a = w, h, c.a[y:y + h, x:x + w].copy(); wear(q, .55 if n in PAPERS + STICK else .8 if n in POSTERS + SIGNS else 1., 100 + i, fold={'band': 14, 'roof': 11}.get(n[:4], 0), fade=.13); c.a[y:y + h, x:x + w] = q.a
        _write(T(sheet), c.a, q=90)
    print('adverts: %.0f s' % (time.time() - t), flush=True)

# =================================================================== 6. the sheets: things in windows and shops, wall decals, grime tile
def _shelves(c, n, r):
    _, x, y, w, h = AT[n]; back = dict(sh_farm='#dfe5e2', sh_food='#b9ab93', sh_books='#5b4432', sh_boxes='#cfd2d2')[n]; c.rect(x, y, w, h, back); rows = dict(sh_farm=6, sh_food=5, sh_books=5, sh_boxes=5)[n]; H = h / rows
    pal = dict(sh_farm=['#f4f6f5', '#2f8f63', '#e9eef4', '#3c7fb5', '#d8462f', '#f2c14a', '#ffffff', '#7fb8a0', '#e88aa0'], sh_food=['#b5402c', '#d9a13a', '#4f7a3a', '#efe4c8', '#7a4a2a', '#d96b2a', '#2f5f7a', '#c9b48a', '#6d2a36'], sh_books=['#7a2a2a', '#2c4a5e', '#d8c79a', '#3f5a3a', '#a0662c', '#1f2430', '#b8a888', '#5a3a5e', '#c45a35', '#e6dfcc'], sh_boxes=['#22262c', '#e8eaec', '#ef6b2d', '#2f6fa8', '#f0f0ee', '#4a4f55', '#d43f3f', '#58b0a0'])[n]
    for k in range(rows):
        yb = y + H * (k + 1) - 8; c.grad(x, y + H * k, w, H * .45, '#000000', back, op=.28); q = x + 4 + r.uniform(0, 6)
        while q < x + w - 14:
            if n == 'sh_books':
                bw = r.uniform(7, 19); bh = H * r.uniform(.58, .86); col = hexc(str(r.choice(pal))) * r.uniform(.75, 1.05)
                if r.random() < .07: q += r.uniform(10, 34); continue
                bw = min(bw, x + w - 4 - q); c.rect(q, yb - bh, bw, bh, col); c.rect(q, yb - bh, 1.6, bh, '#000000', .3); c.rect(q + 2, yb - bh * .85, bw - 4, 3, '#e8d9a8', .6); c.rect(q + bw * .35, yb - bh * .7, bw * .3, bh * .4, '#efe6cc', .5); q += bw + .8
            elif n == 'sh_boxes':
                bw, bh = r.uniform(26, 40), H * r.uniform(.60, .74); bw = min(bw, x + w - 4 - q); col = str(r.choice(pal)); c.rect(q, yb - bh, bw, bh, '#f2f2ef'); c.rect(q, yb - bh, bw, bh * .3, col); c.rect(q + bw * .22, yb - bh * .62, bw * .56, bh * .52, str(r.choice(['#22262c', '#3a4048', '#d8dadc'])), r=5); c.disc(q + bw / 2, yb - bh * .92, 2.5, back); q += bw + 4
            else:
                m = int(r.integers(1, 5)); bw = r.uniform(15, 34) if n == 'sh_farm' else r.uniform(17, 30); bh = H * r.uniform(.34, .80); a, b = str(r.choice(pal)), str(r.choice(pal)); jar = n == 'sh_food' and r.random() < .5
                for _ in range(m):
                    if q + bw > x + w - 3: break
                    if jar: c.rect(q, yb - bh * .86, bw, bh * .86, a, r=4); c.rect(q + bw * .2, yb - bh, bw * .6, bh * .16, '#c9c2b0'); c.rect(q, yb - bh * .6, bw, bh * .34, '#efe6d0'); c.rect(q + 2, yb - bh * .84, 3, bh * .8, '#ffffff', .35)
                    else: c.rect(q, yb - bh, bw, bh, a); c.rect(q, yb - bh * .72, bw, bh * .3, b); c.rect(q + 3, yb - bh * .92, bw * .6, 4, '#ffffff', .7); c.rect(q, yb - bh, 1.5, bh, '#000000', .25)
                    q += bw + 1.5
                q += r.uniform(0, 7)
        c.rect(x, yb, w, 8, '#e6e4de' if n != 'sh_books' else '#8a6544'); c.rect(x, yb + 6, w, 2, '#000000', .35)
        if n in ('sh_farm', 'sh_food'): [c.rect(x + 12 + 62 * i, yb, 26, 7, '#ffe34a' if n == 'sh_food' else '#ffffff') for i in range(8)]
def _fabric(c, n, r):
    _, x, y, w, h = AT[n]; base = dict(f_net='#e9e6dc', f_beige='#cdbb9a', f_flori='#e6ddc8', f_dungi='#d9d2c2', f_verde='#6f8267', f_albastru='#5f7d96', f_carouri='#dcd6c6', f_vin='#7a3a40')[n]; c.rect(x, y, w, h, base)
    if n == 'f_net': [c.disc(x + (i % 8) * 32 + 16 * ((i // 8) % 2) + 8, y + (i // 8) * 32 + 16, 9, '#ffffff', .55) for i in range(128)]; [c.ring(x + i * 32 + 16, y + h - 26, 14, 3, '#ffffff', .8) for i in range(8)]
    if n == 'f_flori': [[c.disc(q[0] + 6 * math.cos(a), q[1] + 6 * math.sin(a), 5, k, .85) for a in np.arange(5) * TAU / 5] + [c.disc(q[0], q[1], 3, '#f0d060'), c.disc(q[0] + 13, q[1] + 9, 6, '#6d8a5a', .7, ry=3, rot=.6)] for i in range(60) for q, k in [((x + 14 + (i % 6) * 40 + 20 * ((i // 6) % 2), y + 16 + (i // 6) * 50), ('#b5545a', '#c98a4a', '#6f7fa8')[i % 3])]]
    if n == 'f_dungi': [c.rect(x + i * 32, y, 11, h, '#a5563f' if i % 2 else '#5a7480', .8) for i in range(8)]
    if n == 'f_carouri': [c.rect(x + i * 32, y, 14, h, '#8a3a34', .35) for i in range(8)]; [c.rect(x, y + i * 32, w, 14, '#8a3a34', .35) for i in range(16)]
    u = np.arange(w) / w * TAU; f = .5 + .5 * np.sin(u * 7 + .7 * np.sin(u * 2)); f2 = .5 + .5 * np.sin(u * 13 + 1.2 * np.sin(u * 3)); s = .70 + .30 * f * .75 + .075 * f2; q = c.a[y:y + h, x:x + w]; q *= s[None, :, None]; t = np.linspace(0, 1, h)[:, None, None]; q *= 1.04 - .14 * t
def _props(c, r):
    R, D, L, Tt = c.rect, c.disc, c.line, c.text; [_shelves(c, n, r) for n in SHELF]; [_fabric(c, n, r) for n in FAB]
    for i in range(4):                                                              # fronts of air conditioners
        _, x, y, w, h = AT['ac%d' % (i + 1)]; b = ['#dedcd3', '#d2cdbd', '#e2e1db', '#c5bfae'][i]; R(x, y, w, h, b); c.grad(x, y, w, h, '#ffffff', '#6a6354', op=.16); cx, cy, q = x + w * .36, y + h * .5, h * .43; D(cx, cy, q, '#25282a'); [c.poly([(cx, cy)] + [(cx + q * .86 * math.cos(a + t), cy + q * .86 * math.sin(a + t)) for t in np.linspace(0, .8, 6)], '#4a4e50') for a in np.arange(3 + i % 2) * TAU / (3 + i % 2) + i]; [c.ring(cx, cy, q * k, 2.4, '#b9b6ab') for k in np.linspace(.18, 1, 10)]; [L([(cx, cy), (cx + q * math.cos(a), cy + q * math.sin(a))], 2.5, '#b9b6ab') for a in np.arange(8) * TAU / 8]; D(cx, cy, q * .16, b); R(x + w * .70, y + 8, 2, h - 16, '#000000', .35); [R(x + w * .75, y + h * .18 + 9 * k, w * .19, 3, '#000000', .28) for k in range(7)]; R(x + w * .75, y + h * .74, w * .13, 9, ('#3f6f8a', '#8a3a3a', '#555555', '#3f8a6a')[i], .8); R(x + 2, y + 2, w - 4, h - 4, '#000000', .0)
        [R(x + r.uniform(0, w), y + r.uniform(0, h * .4), r.uniform(1.5, 5), h, '#5a4a34', r.uniform(.05, .16)) for _ in range(12 + 6 * i)]; R(x, y + h - 14, w, 14, '#4a3f2e', .25); c.a[y:y + 3, x:x + w] *= .75; c.a[y + h - 3:y + h, x:x + w] *= .6; c.a[y:y + h, x:x + 3] *= .75; c.a[y:y + h, x + w - 3:x + w] *= .7
        if i in (1, 3): [R(x + w * .12 + r.uniform(0, w * .8), y + h * .8, 3, h * .2, '#8a4a22', .5) for _ in range(6)]
    _, x, y, w, h = AT['atm']; R(x, y, w, h, '#20364f'); R(x + 8, y + 8, w - 16, 34, '#e6a43d'); Tt(x + w / 2, y + 34, 'BANCOMAT', 25, 'black', '#20364f', 'c', fit=w - 26); R(x + 14, y + 52, w - 28, 74, '#0c1216'); R(x + 24, y + 60, w - 48, 58, '#3f8fb5'); Tt(x + w / 2, y + 86, 'Bun venit!', 16, 'bold', '#ffffff', 'c'); Tt(x + w / 2, y + 106, 'Introduceți cardul', 11, 'semi', '#ffffff', 'c'); R(x + 18, y + 138, 70, 66, '#aab0b4'); [R(x + 23 + 16 * (k % 4), y + 144 + 15 * (k // 4), 12, 11, '#e9ecee') for k in range(16)]; R(x + 100, y + 142, 54, 10, '#101418'); R(x + 100, y + 164, 54, 8, '#101418'); D(x + 128, y + 192, 9, '#5ad07a'); R(x + 14, y + 216, w - 28, 26, '#0c1216'); R(x + 22, y + 224, w - 44, 8, '#8a9094')
    _, x, y, w, h = AT['zebra']; R(x, y, w, h, '#ded8c8'); [(R(x, y + k * 20.2, w, 11, '#a59c88'), R(x, y + k * 20.2, w, 1.5, '#6a6354', .5)) for k in range(13)]
    _, x, y, w, h = AT['venet']; R(x, y, w, h, '#4c4a45'); [(c.grad(x, y + k * 7.3, w, 5.6, '#efece2', '#b0aa9c')) for k in range(36)]; [R(x + w * t, y, 2, h, '#e8e4d8') for t in (.18, .82)]
    _, x, y, w, h = AT['meter']; R(x, y, w, h, '#b9bbb2'); R(x + 8, y + 8, w - 16, h - 16, '#c9cac0'); [R(x + 40, y + 28 + 10 * k, w - 80, 4, '#6f716a') for k in range(5)]; c.poly([(x + 127, y + 98), (x + 162, y + 156), (x + 92, y + 156)], '#f0c52e'); L([(x + 131, y + 110), (x + 121, y + 132), (x + 132, y + 131), (x + 123, y + 151)], 4, '#141414'); D(x + w - 32, y + 120, 8, '#6a6c66'); Tt(x + w / 2, y + 190, 'PERICOL', 28, 'black', '#a02020', 'c'); [R(x + r.uniform(10, w - 10), y + r.uniform(20, 160), 3, r.uniform(30, 90), '#7a4a26', .25) for _ in range(12)]
    _, x, y, w, h = AT['jbox']; R(x, y, w, h, '#a9a89f'); R(x + 14, y + 14, w - 28, h - 28, '#b9b8af', r=10); [(D(x + a, y + b, 8, '#77766f'), L([(x + a - 5, y + b), (x + a + 5, y + b)], 2, '#3a3a36')) for a in (32, w - 32) for b in (32, h - 32)]; [R(x + r.uniform(10, w - 10), y + r.uniform(20, 160), 4, r.uniform(30, 90), '#4a4334', .2) for _ in range(9)]
    _, x, y, w, h = AT['ventface']; R(x, y, w, h, '#9b9a92'); R(x + 16, y + 16, w - 32, h - 32, '#1c1d1c'); [c.grad(x + 16, y + 22 + 26 * k, w - 32, 16, '#c4c3ba', '#6c6b64') for k in range(8)]; [R(x + r.uniform(20, w - 20), y + r.uniform(20, 160), 5, r.uniform(40, 90), '#3a2f20', .3) for _ in range(10)]
    _, x, y, w, h = AT['bell']; R(x, y, w, h, '#a7a9aa'); c.grad(x, y, w, h, '#ffffff', '#5a5c5e', op=.2); [L([(x + 40 + 9 * i, y + 24 + 9 * j), (x + 41 + 9 * i, y + 24 + 9 * j)], 4, '#26282a') for i in range(8) for j in range(6)]; [(R(x + 24, y + 92 + 24 * k, 150, 17, '#f1efe4' if (k * 7) % 5 else '#d8d2b0'), Tt(x + 30, y + 106 + 24 * k, '%02d  %s' % (k + 1, ('Popa', 'Cab. notar', 'Stan', 'Ionescu', 'Radu', 'Dinu')[k]), 14, 'semi', '#222222'), D(x + 204, y + 100 + 24 * k, 8, '#3a3c3e')) for k in range(6)]; D(x + 190, y + 46, 15, '#101214'); D(x + 190, y + 46, 7, '#2f4a6a')
    _, x, y, w, h = AT['curs']; R(x, y, w, h, '#0c0f12'); Tt(x + w / 2, y + 30, 'CURS VALUTAR', 24, 'black', '#ffd84a', 'c'); [(Tt(x + 12, y + 68 + 34 * i, a, 30, 'mono', '#ffffff'), Tt(x + 164, y + 68 + 34 * i, b, 30, 'mono', '#ff4a26', 'r'), Tt(x + 246, y + 68 + 34 * i, d, 30, 'mono', '#ff4a26', 'r')) for i, (a, b, d) in enumerate((('EUR', '4,95', '5,03'), ('USD', '4,51', '4,62'), ('GBP', '5,74', '5,90'), ('CHF', '5,20', '5,36'), ('HUF', '1,21', '1,30'), ('PLN', '1,12', '1,20')))]
    _, x, y, w, h = AT['tabla']; R(x, y, w, h, '#6d4a2c'); R(x + 12, y + 12, w - 24, h - 24, '#26302b'); Tt(x + w / 2, y + 56, 'Azi', 44, 'script', '#f4efe0', 'c'); [Tt(x + w / 2, y + 96 + 32 * i, t, 25, 'boldit', k, 'c', fit=216) for i, (t, k) in enumerate((('limonadă  12', '#f3e27a'), ('ciorbă  18', '#ffffff'), ('tartă  16', '#f0b0b8'), ('cafea  9', '#ffffff')))]
    _, x, y, w, h = AT['pult']; R(x, y, w, h, '#a37b4e'); [R(x + k * 42, y, 2, h, '#4a3018', .5) for k in range(7)]; [R(x + r.uniform(0, w), y, 2, h, '#5a3a1c', .15) for _ in range(40)]; R(x, y, w, 16, '#d8d4c8'); R(x, y + h - 22, w, 22, '#3a3530')
    _, x, y, w, h = AT['cutii']; R(x, y, w, h, '#4a4640'); [(R(x + a, y + b, q, z, k), R(x + a, y + b + z * .45, q, 9, '#cdbb93'), R(x + a, y + b, 3, z, '#000000', .25), c.grad(x + a, y + b, q, z, '#ffffff', '#000000', op=.12)) for a, b, q, z, k in ((0, 120, 128, 124, '#a8834f'), (130, 104, 124, 140, '#b8935c'), (20, 24, 118, 94, '#b08a55'), (150, 40, 90, 62, '#9c7743'))]
    # displays behind the glass
    _, x, y, w, h = AT['d_haine']; c.grad(x, y, w, h, '#e6e0d4', '#a89d8a'); R(x, y + 70, w, 5, '#55504a')
    for i in range(17): q = x + 10 + i * 29.5; k = hexc(str(r.choice(['#2c3a4e', '#8c2f3a', '#d9cdb4', '#4a5a44', '#1e1e22', '#c98a4a', '#7a8fa3', '#e9e6de']))); z = r.uniform(190, 330); c.poly([(q + 4, y + 86), (q + 20, y + 86), (q + 27, y + 104), (q + 25, y + 86 + z), (q - 1, y + 86 + z), (q - 3, y + 104)], k); [L([(q + t, y + 104), (q + t + r.uniform(-2, 2), y + 80 + z)], 1.6, '#000000', .22) for t in (6, 13, 19)]; L([(q + 12, y + 86), (q + 12, y + 74)], 2.4, '#777777')
    R(x, y + 440, w, 70, '#8a6f50'); [(c.rect(x + 14 + 72 * i, y + 400 + (i % 2) * 8, 56, 40, str(r.choice(['#5b3a28', '#22242a', '#b0522f', '#d8c8a8'])), r=8)) for i in range(7)]
    _, x, y, w, h = AT['d_telefoane']; c.grad(x, y, w, h, '#2a2d33', '#14161a')
    for j in range(4): R(x + 10, y + 114 + 124 * j, w - 20, 8, '#d9dcde'); [(R(x + 18 + 49 * i, y + 34 + 124 * j, 38, 80, str(r.choice(['#0c0e10', '#e4e6e8', '#3c4a5a'])), r=7), c.grad(x + 21 + 49 * i, y + 40 + 124 * j, 32, 62, str(r.choice(['#e4572e', '#3f8fb5', '#f4c542', '#7a4a9a', '#2f8f63'])), '#16202c'), R(x + 24 + 49 * i, y + 123 + 124 * j, 28, 12, '#ffe34a')) for i in range(10) if r.random() < .9]
    _, x, y, w, h = AT['d_paine']; c.grad(x, y, w, h, '#efd9a8', '#b98d50')
    for j in range(4):
        R(x + 6, y + 112 + 126 * j, w - 12, 12, '#7a5230'); q = x + 16
        while q < x + w - 50: k = int(r.integers(3)); s = r.uniform(26, 40); col = str(r.choice(['#b8702e', '#c98a42', '#9c5a24', '#d9a05a'])); (D(q + s, y + 112 + 126 * j - s * .5, s, col, ry=s * .56), [L([(q + s * t, y + 112 + 126 * j - s * .85), (q + s * (t + .3), y + 112 + 126 * j - s * .25)], 4, '#f0d09a', .7) for t in (.5, .9, 1.3)], D(q + s * .8, y + 112 + 126 * j - s * .75, s * .5, '#ffffff', .14)); q += s * 1.9
        [R(x + 30 + 120 * i, y + 114 + 126 * j, 46, 18, '#fffbe8') for i in range(4)]
    _, x, y, w, h = AT['d_flori']; c.grad(x, y, w, h, '#4d5a48', '#2b332a'); P = [('#d94f6a', 14), ('#f2c84a', 12), ('#ffffff', 11), ('#e88aa8', 15), ('#c23a2e', 13), ('#9a6ac0', 11), ('#f08a3a', 12)]
    for j in range(2):
        for i in range(5): q, z = x + 52 + 101 * i, y + 230 + 262 * j; k, s = P[int(r.integers(len(P)))]; [L([(q + t * .3, z - 70), (q + t, z - 130 - r.uniform(0, 40))], 3, '#5f8a4a') for t in np.linspace(-34, 34, 9)]; [D(q + r.normal(0, 24), z - 140 + r.normal(0, 24), 15, str(r.choice(['#3f6a38', '#567f42'])), ry=8, rot=r.uniform(0, 3)) for _ in range(16)]; [(D(a, b, s, k), D(a, b, s * .62, hexc(k) * .82), D(a, b, s * .3, '#f3d98a')) for a, b in [(q + r.normal(0, 24), z - 150 + r.normal(0, 26)) for _ in range(17)]]; c.poly([(q - 34, z - 78), (q + 34, z - 78), (q + 25, z + 14), (q - 25, z + 14)], str(r.choice(['#2f3a44', '#c9c5b8', '#7a4a2c'])))
        R(x, y + 246 + 262 * j, w, 10, '#8a7250')
def make_props():
    c = Cv(2048, 2048, '#808080'); _props(c, _rng('props')); c.noise(.02, 1., 77); _write(T('props'), c.a, q=90)
def _decals(c, r):
    ink = ['#15161c', '#15161c', '#1c2f5e', '#7a1c22', '#1f5a5c', '#b9bbbd', '#15161c', '#3a2350']
    def ground(n, col): _, x, y, w, h = AT[n]; c.a[y:y + h, x:x + w] = hexc(col); return x, y, w, h
    for i, n in enumerate(TAGS):                                                    # sprayed scrawls that spell nothing
        x, y, w, h = ground(n, ink[i])
        for q in range(1 + i % 2):
            m = int(r.integers(4, 7)); t = np.linspace(0, 1, 30 * m); j = np.interp(t, np.linspace(0, 1, m + 1), r.uniform(.45, 1., m + 1)); ph = r.random(4) * 6.3; X = (t - .5) * .74 + .16 / m * 3 * np.sin(TAU * m * t + ph[0]) * .9; Y = .34 * j * np.sin(TAU * m * t * .5 + ph[1]) + .09 * np.sin(TAU * m * t * 1.5 + ph[2]); wd = (15 if i in (0, 3, 5) else 9) * np.interp(t, [0, .06, .85, 1], [.6, 1, 1, .4]); c.line(np.c_[x + w / 2 + np.clip(X, -.47, .47) * w, y + h * .47 + np.clip(Y, -.42, .42) * h], wd, ink[i], 1.)
            for _ in range(int(r.integers(1, 5))): k = r.integers(len(t)); a, b = x + w / 2 + X[k] * w, y + h * .47 + Y[k] * h; l = r.uniform(15, 60); c.line([(a, b), (a, min(b + l, y + h - 6))], [4, 2.5], ink[i], .95)
        if i % 3 == 0: c.line([(x + 40, y + h * .86), (x + w - 50, y + h * .80)], [10, 4], ink[i])
        if i == 4: [c.poly([(x + w - 70 + 26 * math.cos(a), y + 50 + 26 * math.sin(a)), (x + w - 70 + 10 * math.cos(a + .63), y + 50 + 10 * math.sin(a + .63)), (x + w - 70, y + 50), (x + w - 70 + 10 * math.cos(a - .63), y + 50 + 10 * math.sin(a - .63))], ink[i]) for a in np.arange(5) * TAU / 5 - 1.57]
    ads = _read(T('ads_b')) if os.path.exists(T('ads_b')) else None
    for i, n in enumerate(TORN):                                                    # poster remains: pieces of our own posters, layers, white torn edges
        x, y, w, h = ground(n, '#cfc8ba'); t = np.linspace(0, TAU, 90)[:-1]
        for q in range(3):
            rr = r.normal(0, 1, 90)[:-1]; k = np.convolve(np.r_[rr, rr, rr], np.ones(5) / 5, 'same')[89:178]; sup = (np.abs(np.cos(t)) ** 5 + np.abs(np.sin(t)) ** 5) ** (-1 / 5); f = (.40 - .05 * q) * (1 + .16 * k + .10 * np.sin(t * 2 + i + q)); cx, cy = x + w * (.5 + r.uniform(-.05, .05) * q), y + h * (.5 + r.uniform(-.1, .1) * q); P = np.c_[cx + np.clip(w * f * sup * np.cos(t), x - cx + 4, x + w - cx - 4), cy + np.clip(h * f * sup * np.sin(t), y - cy + 4, y + h - cy - 4)]; c.poly(P, ('#d8d0c0', '#efeae0', '#c2b8a4')[q]); P2 = (P - [cx, cy]) * (1 - .035 * (1 + np.abs(k))[:, None]) + [cx, cy]
            if ads is not None and q != 2: _, ax, ay, aw, ah = AT[POSTERS[(i * 2 + q * 5) % 12]]; im = ads[ay:ay + ah, ax:ax + aw, :3]; x0, y0, m = _ras(_edges(_cw(P2))); jj, ii = np.arange(m.shape[0]) + y0 - y, np.arange(m.shape[1]) + x0 - x; c.mask(x0, y0, m, np.asarray(im[np.clip(jj * ah // h, 0, ah - 1)][:, np.clip(ii * aw // w, 0, aw - 1)] * .82 + .10, np.float32), .92)
            [c.line([(a, b), (a + r.uniform(-40, 40), b + r.uniform(20, 120))], [r.uniform(2, 14), 1], '#d9d2c2', .8) for a, b in zip(r.uniform(x + w * .25, x + w * .7, 4), r.uniform(y + h * .2, y + h * .6, 4))]
    lc = dict(l_iedera=['#3f5a2c', '#4f7034', '#2f4a26', '#6a8242'], l_muscata=['#4d6f36', '#5f8240', '#3f5f30'], l_tufa=['#4a6438', '#5f7a48', '#3a522c'], l_iarba=['#7a8a4a', '#94985a', '#5f7a3a'])
    for n in LEAF:
        x, y, w, h = ground(n, lc[n][0])
        if n == 'l_iedera':
            for k in range(26): a = x + r.uniform(20, w - 20); z = y + 4; L_ = r.uniform(.4, .97) * h; t = np.linspace(0, 1, 16); P = np.c_[a + 18 * np.sin(t * 5 + k) * t, z + t * L_]; P[:, 0] = np.clip(P[:, 0], x + 12, x + w - 12); c.line(P, 3, '#54452e'); [c.poly([(q[0] + s * a_, q[1] + s * b_) for a_, b_ in ((0, 1.2), (-.5, .5), (-1.1, .3), (-.7, -.3), (-.5, -.9), (0, -.6), (.5, -.9), (.7, -.3), (1.1, .3), (.5, .5))], hexc(str(r.choice(lc[n]))) * r.uniform(.75, 1.15)) for q in P[1:] + r.normal(0, 7, (15, 2)) for s in [r.uniform(6, 11)] if x + 14 < q[0] < x + w - 14 and y + 12 < q[1] < y + h - 14]
        if n == 'l_muscata':
            for k in range(230): a, b = x + r.uniform(16, w - 16), y + h - 6 - abs(r.normal(0, .30)) * h * .9; b = max(b, y + 60); c.disc(a, b, r.uniform(12, 20), hexc(str(r.choice(lc[n]))) * r.uniform(.7, 1.15), ry=r.uniform(9, 14), rot=r.uniform(0, 3))
            for k in range(26): a, b = x + r.uniform(30, w - 30), y + r.uniform(40, h * .62); c.line([(a, b), (a + r.uniform(-8, 8), y + h * .7)], 3, '#5f7a3a'); col = ('#d2303a', '#e2607a', '#d2303a', '#f0eee8')[k % 4]; [c.disc(a + r.normal(0, 10), b + r.normal(0, 8), 7.5, hexc(col) * r.uniform(.8, 1.05)) for _ in range(14)]
        if n == 'l_tufa': [c.disc(a, b, r.uniform(9, 17), hexc(str(r.choice(lc[n]))) * r.uniform(.6, 1.25), ry=r.uniform(5, 9), rot=r.uniform(0, 3)) for a, b in [(x + w / 2 + q * w * .43 * math.cos(t), y + h * .46 + q * h * .43 * math.sin(t)) for q, t in zip(np.sqrt(r.random(620)), r.random(620) * TAU)]]; c.line([(x + w / 2, y + h * .8), (x + w / 2, y + h - 3)], 10, '#5a4630')
        if n == 'l_iarba': [c.line([(a, y + h - 2), (a + s * .4, y + h - H_ * .6), (a + s, y + h - H_)], [5, 4, 1.5], hexc(str(r.choice(lc[n]))) * r.uniform(.7, 1.1)) for a, s, H_ in zip(r.uniform(x + 60, x + w - 60, 110), r.normal(0, 26, 110), r.uniform(60, h * .9, 110))]
    def shade(x, y, w, h, k=6): q = c.a[y:y + h, x:x + w]; u = np.arange(w) / w * TAU; q *= (.90 + .10 * np.sin(u * k + 1.3 * np.sin(u * 2)))[None, :, None]
    for i, n in enumerate(WASH):
        x, y, w, h = ground(n, ['#d8d4c8', '#3f5672', '#e8e6e0', '#b5545a', '#c9c5bc', '#c98a9a', '#a9bccb', '#7a5a3a'][i]); g = c.a[y, x].copy()
        if n in ('w_tricou', 'w_camasa'): c.poly([(x + 80, y + 14), (x + 174, y + 14), (x + 244, y + 62), (x + 216, y + 104), (x + 188, y + 88), (x + 190, y + 240), (x + 64, y + 240), (x + 66, y + 88), (x + 38, y + 104), (x + 10, y + 62)], g); c.disc(x + 127, y + 14, 22, g * .75, ry=12); [c.rect(x + 126, y + 30, 2, 205, g * .6)] + [c.disc(x + 127, y + 46 + 34 * k, 3, '#ffffff') for k in range(6)] if n == 'w_camasa' else c.disc(x + 127, y + 120, 26, '#b5545a')
        if n == 'w_pantaloni': c.poly([(x + 70, y + 10), (x + 184, y + 10), (x + 204, y + 244), (x + 142, y + 244), (x + 127, y + 90), (x + 112, y + 244), (x + 50, y + 244)], g); c.line([(x + 127, y + 14), (x + 127, y + 88)], 2.5, g * .6)
        if n in ('w_cearsaf', 'w_prosop', 'w_pled'): c.rect(x + (4 if n != 'w_prosop' else 60), y + 8, w - (8 if n != 'w_prosop' else 120), h - 16, g); [c.rect(x + (4 if n != 'w_prosop' else 60), y + 30 + 60 * k, w - (8 if n != 'w_prosop' else 120), 14, hexc(['#8fa8bc', '#f0e6d8', '#d9b888'][('w_cearsaf', 'w_prosop', 'w_pled').index(n)]), .7) for k in range(4)]
        if n == 'w_rochie': c.poly([(x + 94, y + 12), (x + 160, y + 12), (x + 156, y + 96), (x + 216, y + 242), (x + 38, y + 242), (x + 98, y + 96)], g); [c.disc(x + 60 + r.uniform(0, 130), y + 120 + r.uniform(0, 115), 5, '#ffffff', .0) for _ in range(3)]
        if n == 'w_sosete': [(c.line([(x + 22 + 42 * k, y + 14), (x + 22 + 42 * k, y + 92), (x + 34 + 42 * k, y + 108)], 17, ('#c9c5bc', '#2f3540', '#8c3f46')[k // 2])) for k in range(6)]
        shade(x, y, w, h)
    x, y, w, h = ground('lace', '#8f8f86'); [c.line([(x + 2, y + 6 + 12.2 * k + 2 * math.sin(k)), (x + w - 2, y + 6 + 12.2 * k + 2 * math.sin(k * 1.7))], 3.4, '#8f8f86') for k in range(20)]; [c.line([(x + 5 + 12.2 * k + 2 * math.sin(k * 2.1), y + 2), (x + 5 + 12.2 * k + 2 * math.sin(k), y + h - 3)], 3.4, '#9a9a90') for k in range(20)]
    x, y, w, h = ground('spikes', '#a9acae'); c.rect(x, y + h - 14, w, 12, '#8f9294'); [c.line([(x + 6 + 9.5 * k, y + h - 12), (x + 6 + 9.5 * k + (-1) ** k * 26 * (k % 3) / 2, y + 20 + 14 * (k % 2))], 5, '#b4b7b9') for k in range(26) if x + 6 + 9.5 * k + 26 < x + w]
    x, y, w, h = ground('rusty', '#6e4426'); [c.line([(a, y + 4), (a + r.uniform(-4, 4), y + z)], [r.uniform(5, 14), 1], '#7a4a28') for a, z in zip(r.uniform(x + 90, x + 165, 9), r.uniform(60, 240, 9))]; c.disc(x + 127, y + 16, 34, '#5e3a20', ry=12)
    x, y, w, h = ground('splat', '#2e2a24'); [c.disc(x + 127 + r.normal(0, 46), y + 125 + r.normal(0, 46), abs(r.normal(0, 8)) + 1.5, '#2e2a24') for _ in range(60)]; c.disc(x + 127, y + 125, 34, '#2e2a24', ry=27)
    for i in range(4):                                                              # half-scraped stickers
        x, y, w, h = ground('st%d' % (i + 1), '#d9d5ca'); k = ('#e8e4d8', '#2f6fa8', '#e2a52c', '#22262c')[i]; (c.rect(x + 20, y + 40, 214, 160, k, r=8) if i % 2 else c.disc(x + 127, y + 125, 105, k)); c.text(x + 127, y + 146, ('ORAȘ', 'viu', 'NU', '#7')[i] if i < 3 else 'zgomot', 62, 'black', '#22262c' if i in (0, 2) else '#ffffff', 'c', fit=180); m = c.m[y:y + h, x:x + w]; e = fnoise(256, 2., 1, 60, 50 + i)[:h, :w]; q = smooth(e, .35, .55); c.a[y:y + h, x:x + w] = c.a[y:y + h, x:x + w] * (1 - q[..., None]) + np.array([.82, .80, .74], np.float32) * q[..., None]; m *= 1 - smooth(e, .9, 1.0)
def make_decals():
    c = Cv(2048, 2048, '#6a675f', alpha=True); _decals(c, _rng('decals')); n = fnoise(2048, 1.2, 4, 600, 87); c.a *= (1 + .05 * n)[..., None]
    for _ in range(3):                                                              # carry colour outwards, so that small sizes show no rim
        m = _soft(np.minimum(c.m, 1), 2)[..., None]; b = np.stack([_soft(c.a[..., k] * c.m, 2) for k in range(3)], -1) / np.maximum(m, 1e-3); q = c.m[..., None] + (1 - c.m[..., None]) * np.clip(m * 40, 0, 1); c.a = np.where(c.m[..., None] > .6, c.a, b * np.clip(m * 40, 0, 1) + c.a * (1 - np.clip(m * 40, 0, 1))).astype(np.float32); break
    _write(T('decals', 'png'), c.a, c.m)
def make_grime():
    """White tile that multiplies plain colours: dust, thin upright runs, scratches; plus a matching roughness (green channel)."""
    n = 1024; a = _even('g1', n, 2.4, 1, 60, 961); s = _even('g2', n, 1.2, 4, 400, 962, ax=.014); f = fnoise(n, .9, 20, None, 963); d = .30 * smooth(a, .45, 1.) + .34 * smooth(s, .72, 1.) * smooth(a, .15, .8) + .05 * (f > 2.3); d = np.clip(d, 0, .7); w = np.array([1, 1, 1], np.float32) * (.965 + .012 * f)[..., None]; c = w * (1 - d[..., None]) + np.array([.42, .37, .29], np.float32) * d[..., None]
    sc = Cv(n, n, '#000000'); r = _rng('scr'); [sc.line([(x, y), (x + r.normal(0, 60), y + r.normal(0, 60))], r.uniform(.7, 1.6), '#ffffff', r.uniform(.05, .22)) for x, y in r.uniform(40, n - 40, (60, 2))]; c = c * (1 - .35 * sc.a[..., :1]); _write(T('grime_color'), srgb(np.clip(lin(c), 0, 1)).astype(np.float32), q=90)
    ro = np.clip(.42 + .40 * d + .05 * f * .4 + .1 * (a - .5), .2, .95).astype(np.float32); sm = lambda q: q.reshape(n // 2, 2, n // 2, 2).mean((1, 3)); ro = sm(ro); _write(T('grime_rough', 'png'), np.stack([np.zeros_like(ro), ro, np.zeros_like(ro)], -1))

# =================================================================== 7. placing pictures, and the common small shapes
SHEETMAT = dict(ads_a='Life_Ads', ads_b='Life_Print', props='Life_Props', decals='Life_Decals')
def _mats():
    """Defines what this file needs; K.default_materials() clears the table, so every builder calls this first."""
    M = K.MATS; m = lambda n, *a, **k: K.material(n, *a, **k) if n not in M else None
    if 'Life_Ads' not in M: picture('Life_Ads', 'ads_a', rough=.42)
    if 'Life_Print' not in M: picture('Life_Print', 'ads_b', rough=.55)
    if 'Life_Props' not in M: picture('Life_Props', 'props', rough=.6)
    if 'Life_Decals' not in M: picture('Life_Decals', 'decals', True, rough=.7)
    if 'Life_LightBox' not in M: picture('Life_LightBox', 'ads_b', rough=.25)
    if 'Life_SignLit' not in M: picture('Life_SignLit', 'ads_a', rough=.25)
    m('Shop light 0', color=(.96, .91, .78), rough=.6); m('Shop light 1', color=(.90, .94, .97), rough=.6); m('Shop light 2', color=(.97, .85, .66), rough=.6); m('RoomFloor', color=(.52, .49, .44), rough=.45); m('RoomFloorDark', color=(.27, .24, .21), rough=.5); m('RoomPale', color=(.80, .78, .73), rough=.9); m('RoomWarm', color=(.66, .53, .38), rough=.9); m('RoomGreen', color=(.44, .52, .43), rough=.9); m('RoomBlue', color=(.45, .52, .58), rough=.9)
    m('LifeAlu', color=(.70, .71, .71), rough=.38, metal=.6); m('LifeWhite', color=(.84, .83, .80), rough=.45); m('LifeBlack', color=(.085, .085, .09), rough=.45); m('LifeWood', color=(.46, .32, .20), rough=.65); m('LifeBrown', color=(.25, .17, .12), rough=.5); m('LifeRed', color=(.52, .15, .12), rough=.5); m('LifeBlue', color=(.18, .30, .45), rough=.5); m('LifeGreen', color=(.17, .33, .22), rough=.55); m('LifeClay', color=(.56, .31, .20), rough=.85); m('LifeYellow', color=(.74, .58, .18), rough=.5); m('LifeTape', color=(.50, .47, .42), rough=.6); m('LifeFilm', color=(.72, .76, .76), rough=.35)
def _both(G, V, F, mat, uv=None):
    """Faces seen from both sides; the back gets its own points, unless the material is two-sided anyway."""
    V, F = A(V), np.asarray(F)
    if K.MATS[mat]['two']: return G.add(V, [F], mat, [uv] if uv is not None else None)
    return G.add(np.r_[V, V], [F, F[:, ::-1] + len(V)], mat, [uv, uv[:, ::-1]] if uv is not None else None)
def _quad(G, P, name, mat=None, both=False, px=(0., 1.), pz=(0., 1.)):
    """Picture on any four corners: bottom left, bottom right, top right, top left, as seen by the viewer."""
    _mats(); a = uvrect(name); x0, x1 = a[0] + (a[2] - a[0]) * A(px); z0, z1 = a[1] + (a[3] - a[1]) * A(pz); q = A([[(x0, z0), (x1, z0), (x1, z1), (x0, z1)]]); F = np.array([[0, 1, 2, 3]]); mat = mat or SHEETMAT[AT[name][0]]
    return _both(G, P, F, mat, q) if both else G.add(P, [F], mat, [q])
def pic(G, name, u0, z0, u1, z1, n, mat=None, px=(0., 1.), pz=(0., 1.), lean=0.):
    """Picture `name` (see AT) flat on the facade, following its curve. px, pz = part of the picture to show; lean = how far the top leans out."""
    _mats(); us = G._us(u0, u1, .45); k = len(us); a = uvrect(name); t = (us - u0) / (u1 - u0); U = a[0] + (a[2] - a[0]) * (px[0] + (px[1] - px[0]) * t); W = a[1] + (a[3] - a[1]) * A(pz); V = np.r_[np.c_[us, np.full(k, z0), np.full(k, n)], np.c_[us, np.full(k, z1), np.full(k, n + lean)]]; i = np.arange(k - 1); F = np.c_[i, i + 1, i + 1 + k, i + k]; uv = np.r_[np.c_[U, np.full(k, W[0])], np.c_[U, np.full(k, W[1])]]
    return G.add(V, [F], mat or SHEETMAT[AT[name][0]], [uv[F]])
def _slab(G, u0, z0, u1, z1, n0, n1, mat, back=False):
    """Plain box without bevel and, unless back=True, without the hidden rear face: 10 triangles."""
    if G.F.R and u1 - u0 > .7 and len(G.M) == 1: return G.bar(u0, z0, u1, z1, n0, n1, mat, 0)
    V = A([(u0, z0, n0), (u1, z0, n0), (u1, z1, n0), (u0, z1, n0), (u0, z0, n1), (u1, z0, n1), (u1, z1, n1), (u0, z1, n1)]); F = [[4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [0, 4, 7, 3], [1, 2, 6, 5]] + ([[1, 0, 3, 2]] if back else []); return G.add(V, [F], mat)
def _pick(r, d): k = list(d); p = A([d[x] for x in k], ); return k[int(r.choice(len(k), p=p / p.sum()))]
def ac(G, u, z, n=0., seed=None, w=.80, hose=True, drip=True):
    """Air conditioner with a drawn front on brackets; hose into the wall and a wet streak below. About 70 triangles."""
    _mats(); r = _rng('ac', seed, round(u, 2), round(z, 2)); w = w * r.uniform(.94, 1.06); h, d = w * .69, w * .35; c = n + .10; k = 'ac%d' % r.integers(1, 5); _slab(G, u - w / 2, z, u + w / 2, z + h, c, c + d, 'ACWhite', True); pic(G, k, u - w / 2 + .004, z + .004, u + w / 2 - .004, z + h - .004, c + d + .003)
    for x in (u - w * .34, u + w * .34): _slab(G, x - .018, z - .035, x + .018, z, n, c + d - .02, 'Zinc'); _slab(G, x - .015, z - .26, x + .015, z, n, n + .025, 'Zinc')
    if hose: sg = 1 if r.random() < .6 else -1; x = u + sg * (w / 2 + r.uniform(.08, .16)); t = z + h + r.uniform(.05, .45); G.tube([(u + sg * w / 2, z + h * .3, c + d * .5), (x, z + h * .25, c + d * .3), (x + sg * .02, z + h * .6, n + .045), (x, t, n + .04), (x - sg * .03, t + .05, n - .01)], .021, str(r.choice(['ACWhite', 'LifeTape', 'Cable'])), 5)
    if hose and r.random() < .6: x = u + w * r.uniform(-.3, .3); L_ = r.uniform(.35, 1.1); G.tube([(x, z, c + d * .4), (x + .02, z - .15, n + .05), (x + r.uniform(-.06, .06), z - L_, n + .02)], .007, 'ACWhite', 4)
    if drip and G.F.name != 'world': G.F.drip(u - .12, u + .22, z - .04, r.uniform(1., 2.2), r.uniform(.6, .95))
    return G
def dish(G, u, z, n=.45, r=.38, turn=20, mat='LifeWhite'):
    """Satellite dish on a wall arm reaching n out."""
    _mats(); t = np.linspace(0, 1, 4); p = [(r * x, .11 * x * x) for x in t] + [(r * x, .11 * x * x - .012) for x in t[::-1]]
    with G.at(u, z, n, ('z', turn)), G.at(0, 0, 0, ('u', 72)): G.put(lathe(p, 16), mat); G.tube([(0, .05, r * .8), (0, .40, 0)], .009, 'Zinc', 4); G.put(box(.05, .09, .05), 'LifeBlack', (0, .40, 0))
    G.tube([(u, z - .30, 0), (u, z - .30, n - .06), (u, z, n - .04)], .018, 'Zinc', 5); G.tube([(u + .02, z - .28, .02), (u + .10, z - .8, .02), (u + .06, z - 1.5, .015)], .005, 'Cable', 4); return G

# =================================================================== 8. FLATS
FLAT = dict(none=.10, sides=.20, net=.20, half=.10, blind=.13, venet=.07, zebra=.08, uneven=.09, paper=.03)          # what hangs in a window
def flats(G, seed=1, open_share=.10, lit=.08, sill=.30):
    """Call right after K.Geo(...): from now on every G.window / G.room gets its own curtains, room colour and things on the sill.
    The choice depends only on seed and place, so a rebuilt facade looks the same."""
    _mats(); G.life = dict(seed=seed, open=open_share, lit=lit, sill=sill); G.wins = []; return G
def _spot(s, op): R, t = s.M[-1]; p = R @ A([op.u, op.z + op.h / 2, 0]) + t; return s.F.name, tuple(np.round(s.F.o, 1)), round(p[0], 1), round(p[1], 1), round(p[2], 1)
def _cloth(G, name, u0, u1, z0, z1, n, r, amp=.022, k=None, tilt=0.):
    """Hanging cloth with drawn folds and a few real ones."""
    a = uvrect(name, 2.); k = k or max(4, int((u1 - u0) / .075)); k = min(k, 26); t = np.linspace(0, 1, k + 1); u = u0 + (u1 - u0) * t; w = n + amp * np.sin(t * (u1 - u0) * 38 + r.random() * 6) * r.uniform(.6, 1.2, k + 1); fx = min(1., (u1 - u0) / 1.1); fz = min(1., (z1 - z0) / 2.2); s = r.uniform(0, 1 - fx); U = a[0] + (a[2] - a[0]) * (s + fx * t); V = np.r_[np.c_[u, z0 + tilt * t, w * 1. + .4 * (w - n)], np.c_[u, np.full(k + 1, z1), n + .35 * (w - n)]]; i = np.arange(k); F = np.c_[i, i + 1, i + 2 + k, i + 1 + k]; uv = np.r_[np.c_[U, np.full(k + 1, a[3] - (a[3] - a[1]) * fz)], np.c_[U, np.full(k + 1, a[3])]]; G.add(V, [F], 'Life_Props', [uv[F]])
CLOTH = dict(f_beige=.26, f_flori=.10, f_dungi=.10, f_verde=.10, f_albastru=.10, f_carouri=.08, f_vin=.10, f_net=.16)
def _room(s, op, lit=False, depth=1.3, curtain='auto', n=None):
    q = getattr(s, 'life', None)
    if q is None: return _KR(s, op, lit, depth, curtain, n)
    _mats(); r = _rng('flat', q['seed'], *_spot(s, op)); nb = -op.reveal if n is None else n; a, b = op.poly.min(0) - .02, op.poly.max(0) + .02; w, h = b - a; d = nb - depth; lit = bool(lit or r.random() < q['lit']); V = A([(a[0], a[1], nb), (b[0], a[1], nb), (b[0], b[1], nb), (a[0], b[1], nb), (a[0], a[1], d), (b[0], a[1], d), (b[0], b[1], d), (a[0], b[1], d)]); m = 'RoomLit' if lit else str(r.choice(['Room', 'RoomPale', 'RoomWarm', 'RoomGreen', 'RoomBlue', 'Room'])); s.add(V, [[[4, 5, 6, 7], [2, 3, 7, 6], [0, 4, 7, 3], [1, 2, 6, 5]]], m); s.add(V[[0, 1, 5, 4]], [[[0, 1, 2, 3]]], 'RoomFloorDark')
    if w < .75 or h < .75: return s
    if r.random() < .55: x = a[0] + w * r.uniform(.05, .55); k = min(w * .4, .9); z = a[1] + h * r.uniform(.45, .9); (pic(s, 'sh_books', x, a[1], x + k, z, d + .06, px=(0, .6)) if r.random() < .45 else _slab(s, x, a[1], x + k, z, d, d + .4, str(r.choice(['LifeWood', 'LifeBrown', 'RoomPale']))))
    elif r.random() < .5: x = a[0] + w * r.uniform(.15, .6); pic(s, str(r.choice(['p_expo', 'p_carte', 'b_canapea', 'p_concert'])), x, a[1] + h * .55, x + .34, a[1] + h * .55 + .45, d + .02)
    if r.random() < .5: x, z = a[0] + w * r.uniform(.35, .65), b[1] - min(.35, h * .2); s.tube([(x, b[1], d + .5), (x, z + .1, d + .5)], .008, 'Cable', 3); s.put(lathe([(.14, 0), (.10, .10), (.03, .14)], 8), 'Shop light 0' if lit else 'RoomPale', (x, z, d + .5))
    k = curtain if curtain == 'none' and depth > 2 else _pick(r, FLAT); nc = nb - .10; fab = _pick(r, CLOTH); lo = a[1] + (.02 if h < 1.9 else .10); C = lambda f, u0, u1, z0, z1, off=0., **kw: _cloth(s, f, u0, u1, z0, z1, nc - off, r, **kw); g = r.uniform(.15, .34, 2)
    if k in ('sides', 'uneven'): g = [r.uniform(.45, .72), r.uniform(.05, .16)][::int(r.choice([1, -1]))] if k == 'uneven' else g; C(fab, a[0], a[0] + w * g[0], lo, b[1]); C(fab, b[0] - w * g[1], b[0], lo, b[1])
    if k == 'net' or k == 'sides' and r.random() < .35: C('f_net', a[0], b[0], lo + r.uniform(0, .08), b[1], .05 if k == 'sides' else 0, amp=.016)
    if k == 'half': C(str(r.choice(['f_net', 'f_carouri', 'f_flori', 'f_net'])), a[0], b[0], a[1], a[1] + h * r.uniform(.40, .62), amp=.012); s.tube([(a[0], a[1] + h * .62, nc), (b[0], a[1] + h * .62, nc)], .006, 'Zinc', 3) if r.random() < .5 else None
    if k in ('blind', 'venet', 'zebra'):
        L_ = int(max(1, round(w / .8))); us = np.linspace(a[0] + .03, b[0] - .03, L_ + 1)
        for u0, u1 in zip(us, us[1:]):
            z = b[1] - h * min(.97, r.beta(1.6, 1.3) + .12); f = {'blind': str(r.choice(['f_beige', 'f_net', 'f_dungi'])), 'venet': 'venet', 'zebra': 'zebra'}[k]; t = r.uniform(-.03, .03) if r.random() < .2 else 0.
            _quad(s, [(u0, z, nb - .035), (u1 - .015, z + t, nb - .035), (u1 - .015, b[1], nb - .035), (u0, b[1], nb - .035)], f, pz=(0, min(1, (b[1] - z) / 1.35))); _slab(s, u0, z - .025, u1 - .015, z, nb - .045, nb - .03, 'LifeWhite') if not t else None
    if k == 'paper': [pic(s, str(r.choice(['ziar1', 'ziar2', 'ziar3', 'hartie1', 'hartie2'])), x, a[1] + .02 + j * h / 3, min(x + .42, b[0]), a[1] + (j + 1) * h / 3, nb - .012 - .002 * j) for j in range(3) for x in np.arange(a[0], b[0] - .1, .40) if r.random() < .85]
    if h < 1.9 and r.random() < q['sill']:                                          # things that stand on the inner sill
        for _ in range(int(r.integers(1, 4))):
            x = r.uniform(a[0] + .15, b[0] - .15); t = r.random()
            if t < .6: s.put(lathe([(.045, 0), (.065, .11), (0, .11)], 7), 'LifeClay' if r.random() < .6 else 'LifeWhite', (x, a[1] + .02, nb - .05)); z = a[1] + .11; e = r.uniform(.16, .26); f = str(r.choice(['l_tufa', 'l_muscata', 'l_iarba'])); _quad(s, [(x - e / 2, z, nb - .05), (x + e / 2, z, nb - .05), (x + e / 2, z + e, nb - .05), (x - e / 2, z + e, nb - .05)], f, both=True, pz=(.1, 1))
            else: _slab(s, x - .05, a[1] + .02, x + .05, a[1] + r.uniform(.14, .30), nb - .10, nb - .03, str(r.choice(['LifeBlue', 'LifeWhite', 'LifeRed', 'LifeYellow', 'LifeWood'])))
    return s
def _window(s, op, *a, **k):
    q = getattr(s, 'life', None)
    if q is not None:
        r = _rng('open', q['seed'], *_spot(s, op)); lv = k.get('leaves', a[2] if len(a) > 2 else 2)
        if not np.any(k.get('open', 0)) and r.random() < q['open']: e = [0.] * lv; e[int(r.integers(lv))] = float(r.uniform(12, 65)); k['open'] = e
        s.wins.append((s.F, op, s.M[-1]))
    return _KN(s, op, *a, **k)
K.Geo.room, K.Geo.window = _room, _window
def dress(G, seed=1, ac_share=.45, dish_share=.05, box=.08, awning=.03, wash=.04, rail=.0, n_max=1.2):
    """Things outside the windows made since flats(): air conditioners, dishes, flower boxes, small awnings, washing. Keeps clear of other windows. Call it after the last wall, once per building."""
    _mats(); W = [(f, o, m) for f, o, m in G.wins if o.h < 2.0 and o.w > .7]; used = []; cnt = {}
    def rc(f, o, m): p = m[0] @ A([o.u, o.z + o.h / 2, 0]) + m[1]; return p
    B = [(id(f), rc(f, o, m), o) for f, o, m in G.wins]
    def free(f, c, w, h): return 0.2 < c[0] < (f.L or 1e9) - .2 and all(k != id(f) or abs(p[2] - c[2]) > .8 or abs(p[0] - c[0]) > (o.w + w) / 2 + .06 or abs(p[1] - c[1]) > (o.h + h) / 2 + .06 for k, p, o in B) and all(k != id(f) or abs(p[2] - c[2]) > .8 or abs(p[0] - c[0]) > (v + w) / 2 + .05 or abs(p[1] - c[1]) > (y + h) / 2 + .05 for k, p, v, y in used)
    keep = G.F
    for f, o, (R, t) in W:
        if abs(R[0, 0]) < .99 or f.name == 'world': continue
        G.use(f); r = _rng('dress', seed, f.name, round(o.u, 1), round(o.z, 1)); T = lambda: G.at(*t)
        if r.random() < ac_share:
            for c in [((o.u + s_ * r.uniform(0, .25), o.z - .66)) for s_ in (0, 1)] + [(o.u + s_ * (o.w / 2 + .55), o.z + .2) for s_ in (1, -1)]:
                g = A([c[0], c[1] + .28, 0]) + t
                if free(f, g, .95, .62): used.append((id(f), g, .95, .62)); T().__enter__(); ac(G, c[0], c[1], 0, seed); G.M.pop(); cnt['ac'] = cnt.get('ac', 0) + 1; break
        elif r.random() < box: T().__enter__(); flowerbox(G, o.u, o.z - .02, o.w * .85, .02, seed); G.M.pop(); cnt['box'] = cnt.get('box', 0) + 1
        elif r.random() < wash: T().__enter__(); laundry(G, o.u - o.w / 2, o.u + o.w / 2, o.z - .12, .40, seed, arms=True); G.M.pop(); cnt['wash'] = cnt.get('wash', 0) + 1
        elif r.random() < awning: T().__enter__(); awn(G, o.u - o.w / 2 - .08, o.u + o.w / 2 + .08, o.z + o.h + .12, .55, .75, _pick(r, dict(f_dungi=1, f_verde=1, f_vin=1)), valance=.14); G.M.pop(); cnt['awning'] = cnt.get('awning', 0) + 1
        if r.random() < dish_share:
            c = A([o.u + o.w / 2 + .5, o.z + .9, 0]) + t
            if free(f, c, .8, .8): used.append((id(f), c, .8, .8)); T().__enter__(); dish(G, c[0] - t[0], c[1] - t[1], .45, r.uniform(.32, .42), r.uniform(-10, 40)); G.M.pop(); cnt['dish'] = cnt.get('dish', 0) + 1
    G.use(keep); print('dress:', cnt); return G
# ---- things for balconies, all standing on the slab at height z between u0 and u1, n0 (wall) and n1 (rail)
def laundry(G, u0, u1, z, n, seed=1, arms=False, lines=2):
    """Washing on lines; z = height of the line. arms = folding arms from the wall."""
    _mats(); r = _rng('wash', seed, round(u0, 2), round(z, 2)); G.tube([(u0, z, n + .02), (u1, z, n + .02)], .004, 'LifeWhite', 3); lines = 1 if u1 - u0 < 1 else lines
    if arms: [G.tube([(x, z - .02, 0), (x, z, n + .05)], .009, 'Zinc', 4) for x in (u0, u1)]
    for j in range(lines):
        x = u0 + r.uniform(.03, .2); m = n - .13 * j
        if j: G.tube([(u0, z, m), (u1, z, m)], .004, 'LifeWhite', 3)
        while x < u1 - .25:
            k = str(r.choice(WASH)); w = {'w_sosete': .42, 'w_prosop': .75, 'w_cearsaf': 1.0, 'w_pled': .9}.get(k, .62) * r.uniform(.85, 1.05); w = min(w, u1 - x); h = w * (1.05 if k != 'w_cearsaf' else .95)
            if r.random() < .85: s = r.normal(0, .03, 2); _quad(G, [(x, z - h, m + s[0]), (x + w, z - h, m + s[1]), (x + w, z + .01, m), (x, z + .01, m)], k, both=True)
            x += w * (.86 if k not in ('w_cearsaf', 'w_pled') else 1.) + r.uniform(0, .15)
    return G
def flowerbox(G, u, z, w=.9, n=.0, seed=1, plant=None, h=.18, d=.18):
    """Planter with two crossed layers of leaves and flowers; z = foot, n = wall side."""
    _mats(); r = _rng('fb', seed, round(u, 2), round(z, 2)); plant = plant or str(r.choice(['l_muscata', 'l_muscata', 'l_iedera', 'l_tufa'])); _slab(G, u - w / 2, z, u + w / 2, z + h, n, n + d, str(r.choice(['LifeClay', 'LifeBrown', 'LifeGreen', 'LifeWhite'])), True); hang = plant == 'l_iedera'; e = r.uniform(.30, .45)
    for i, m in enumerate((n + d * .7, n + d * .25)):
        for x in np.arange(u - w / 2, u + w / 2 - .02, .46):
            x1 = min(x + .48, u + w / 2 + .02); f = (x1 - x) / .48
            if hang and not i: _quad(G, [(x, z + h - e * 1.5, n + d + .05), (x1, z + h - e * 1.5, n + d + .05), (x1, z + h + .03, n + d * .9), (x, z + h + .03, n + d * .9)], plant, both=True, px=(0, f))
            else: q = 'l_tufa' if hang else plant; _quad(G, [(x, z + h * .7, m), (x1, z + h * .7, m), (x1, z + h * .7 + e, m + .09 - .15 * i), (x, z + h * .7 + e, m + .09 - .15 * i)], q, both=True, px=(0, f) if i else (1 - f, 1), pz=(.0, 1))
    return G
def pot(G, u, z, n, size=.9, seed=1):
    """Plant in a pot, two crossed pictures."""
    _mats(); r = _rng('pot', seed, round(u, 2), round(z, 2)); k = size * .28; G.put(lathe([(k * .32, 0), (k * .5, k * .85), (k * .42, k * .85), (0, k * .75)], 9), str(r.choice(['LifeClay', 'LifeClay', 'LifeWhite', 'LifeBrown'])), (u, z, n)); w = size * .42; z0 = z + k * .7; f = str(r.choice(['l_tufa', 'l_tufa', 'l_iarba', 'l_muscata']))
    for a in (20, 110): c, s = math.cos(math.radians(a)) * w, math.sin(math.radians(a)) * w; _quad(G, [(u - c, z0, n - s), (u + c, z0, n + s), (u + c, z0 + size * .82, n + s), (u - c, z0 + size * .82, n - s)], f, both=True)
    return G
def parasol(G, u, z, n, r=1.05, h=2.05, fabric='f_beige', tilt=8):
    _mats(); G.tube([(u, z, n), (u, z + h + .1, n)], .018, 'LifeWhite', 6); G.put(lathe([(.02, 0), (.22, 0), (.22, .06), (.02, .08)], 10), 'Concrete', (u, z, n)); k = 8; a = uvrect(fabric, 3.); t = np.arange(k + 1) / k * TAU
    with G.at(u, z + h, n, ('n', tilt)):
        for i in range(k): P = [(r * math.sin(t[i]), -.30, r * math.cos(t[i])), (r * math.sin(t[i + 1]), -.30, r * math.cos(t[i + 1])), (0, .08, 0), (0, .08, 0)]; q = A([[(a[0] + (a[2] - a[0]) * i / k, a[1]), (a[0] + (a[2] - a[0]) * (i + 1) / k, a[1]), (a[0] + (a[2] - a[0]) * (i + .5) / k, a[3])]]); F = np.array([[0, 1, 2]]); _both(G, P[:3], F, 'Life_Props', q); P[2], P[3] = (P[1][0], -.43, P[1][2]), (P[0][0], -.43, P[0][2]); _both(G, [P[3], P[2], P[1], P[0]], [[0, 1, 2, 3]], 'Life_Props', np.repeat(A([[(a[0] + .002, a[1] + .01)]]), 4, 1))
    return G
def chair(G, u, z, n, turn=0, mat='LifeWhite'):
    with G.at(u, z, n, ('z', turn)): _slab(G, -.21, .42, .21, .46, -.2, .2, mat, True); _slab(G, -.21, .46, .21, .88, -.21, -.18, mat, True); [_slab(G, x, 0, x + .03, .42, y, y + .03, mat, True) for x in (-.21, .18) for y in (-.2, .17)]
    return G
def storage(G, u0, u1, z, n0, n1, seed=1):
    """What ends up on balconies: cupboard, boxes, ladder, buckets, folded table, skis."""
    _mats(); r = _rng('store', seed, round(u0, 2), round(z, 2)); x = u0
    while x < u1 - .25:
        k = _pick(r, dict(cup=.2, boxes=.28, ladder=.12, buckets=.16, planks=.12, table=.12)); w = min(r.uniform(.35, .8), u1 - x); d = min(.42, n1 - n0)
        if k == 'cup': _slab(G, x, z, x + w, z + r.uniform(.9, 1.7), n0, n0 + d, str(r.choice(['LifeWood', 'LifeWhite', 'LifeBrown', 'ACWhite'])), True)
        if k == 'boxes': _slab(G, x, z, x + w, z + w * .96, n0, n0 + d, 'LifeWood', True); pic(G, 'cutii', x, z, x + w, z + w * .96, n0 + d + .003)
        if k == 'ladder': [G.tube([(x + q, z, n0 + .30), (x + q + .04, z + 1.7, n0 + .04)], .016, 'LifeAlu', 4) for q in (0, .34)]; [G.tube([(x + .01 + .04 * j / 6, z + .25 * j, n0 + .30 - .038 * j), (x + .35 + .04 * j / 6, z + .25 * j, n0 + .30 - .038 * j)], .011, 'LifeAlu', 4) for j in range(1, 7)]
        if k == 'buckets': [G.put(lathe([(.10, 0), (.14, .26), (.125, .26), (.09, .02), (0, .02)], 10), str(r.choice(['LifeBlue', 'LifeRed', 'LifeWhite', 'LifeGreen'])), (x + .15 + .3 * j, z, n0 + r.uniform(.15, .35))) for j in range(max(1, int(w / .3)))]
        if k == 'planks': [G.tube([(x + .06 * j, z, n0 + .25), (x + .06 * j + r.uniform(-.1, .1), z + r.uniform(1.2, 1.9), n0 + .03)], 0, str(r.choice(['LifeWood', 'LifeBrown'])), wh=(.09, .02)) for j in range(int(r.integers(2, 6)))]
        if k == 'table': _slab(G, x, z + .05, x + w, z + .85, n0 + .10, n0 + .14, 'LifeWhite', True)
        x += w + r.uniform(.05, .4)
    return G
def awn(G, u0, u1, z, drop=.5, proj=1.1, fabric='f_dungi', valance=.22, arms=True, n=0.):
    """Awning in one of the FAB cloths, from the wall at height z."""
    _mats(); a = uvrect(fabric, 3.); m = max(1, round((u1 - u0) / 1.6)); us = np.linspace(u0, u1, 1 + m * 4)
    for i, (p, q) in enumerate(zip(us, us[1:])):
        s = [.030 * math.sin(math.pi * (j % 4) / 4) for j in (i, i + 1)]; fx = [((i % 4) + e) / 4 for e in (0, 1)]; P = [(p, z - drop, n + proj), (q, z - drop, n + proj), (q, z - drop * .5 - s[1], n + proj * .5), (p, z - drop * .5 - s[0], n + proj * .5), (q, z, n + .05), (p, z, n + .05)]; _quad(G, [P[0], P[1], P[2], P[3]], fabric, both=True, px=fx, pz=(.2, .6)); _quad(G, [P[3], P[2], P[4], P[5]], fabric, both=True, px=fx, pz=(.6, 1))
        if valance: w = .012 * math.sin(i * 2.1); _quad(G, [(p, z - drop - valance, n + proj + w), (q, z - drop - valance, n + proj - w), P[1], P[0]], fabric, both=True, px=fx, pz=(0, .2))
    _slab(G, u0, z - .05, u1, z + .06, n, n + .11, 'LifeAlu', True); G.tube([(u0, z - drop, n + proj - .015), (u1, z - drop, n + proj - .015)], .018, 'LifeAlu', 6)
    if arms: [G.tube([(x, z - .32, n + .02), (x, z - drop - .02, n + proj - .03)], .013, 'LifeAlu', 5) for x in (u0 + .12, u1 - .12)]
    return G
KINDS = dict(empty=.10, plants=.20, laundry=.18, storage=.16, sitting=.12, parasol=.05, net=.05, reed=.07, curtain=.07)
def balcony(G, u0, u1, z, d, h=2.55, seed=1, kind=None, n0=0., rail=.93):
    """Fills an open balcony or loggia: slab top at z, wall at n0, rail at d and `rail` metres high, h to the slab above. kind = one of KINDS, or None to let the seed choose. Returns the kind."""
    _mats(); r = _rng('bal', seed, G.F.name, round(u0, 1), round(z, 1)); kind = kind or _pick(r, KINDS); w = u1 - u0; e = d - .12
    if kind == 'plants':
        for x in np.arange(u0 + .5, u1 - .3, 1.0): flowerbox(G, x, z + rail - .20, .9, e - .10 if r.random() < .5 else d + .01, seed) if r.random() < .8 else None
        [pot(G, r.uniform(u0 + .2, u1 - .2), z, r.uniform(n0 + .25, max(e - .15, n0 + .3)), r.uniform(.6, 1.5), seed + i) for i in range(int(r.integers(1, 4)))]
    if kind == 'laundry': laundry(G, u0 + .06, u1 - .06, z + min(h - .35, 1.95), e - .05, seed); r.random() < .4 and storage(G, u0 + .1, u0 + .8, z, n0 + .02, e, seed)
    if kind == 'storage': storage(G, u0 + .08, u1 - .5 * w * r.random() - .1, z, n0 + .02, e, seed)
    if kind in ('sitting', 'parasol'):
        c = (u0 + u1) / 2 + r.uniform(-.3, .3); t = (n0 + e) / 2; m = str(r.choice(['LifeWhite', 'LifeBrown', 'LifeGreen'])); chair(G, c - .55, z, t, 70, m); chair(G, c + .55, z, t, -80, m); G.put(lathe([(.03, 0), (.03, .66), (.30, .66), (.30, .69), (0, .69)], 14), m, (c, z, t)); pot(G, u1 - .3, z, t, 1.1, seed)
        if kind == 'parasol': parasol(G, c, z, e - .15, min(1.05, w * .42), min(2.0, h - .3), str(r.choice(['f_beige', 'f_dungi', 'f_verde', 'f_vin'])), r.uniform(-12, 12))
    if kind == 'net': lace(G, u0, u1, z + rail, z + h - .05, e); r.random() < .5 and storage(G, u0 + .1, u1 - .8, z, n0 + .02, e, seed)
    if kind == 'reed':                                                              # mat, sheet or old banner tied behind the rail
        m = str(r.choice(['LifeWood', 'f_verde', 'f_dungi', 'f_beige'])); (G.bar(u0 + .04, z + .06, u1 - .04, z + rail - .04, e + .02, e + .03, m, 0) if m == 'LifeWood' else _cloth(G, m, u0 + .04, u1 - .04, z + .06, z + rail - .03, e + .03, r, .010)); pot(G, u0 + .4, z, n0 + .4, 1.4, seed)
    if kind == 'curtain': f = _pick(r, dict(f_beige=1, f_dungi=1, f_verde=1, f_albastru=1)); q = r.uniform(.3, .7); _cloth(G, f, u0 + .03, u0 + w * q, z + rail * r.uniform(.3, 1), z + h - .04, e - .02, r, .04); _cloth(G, f, u1 - w * .18, u1 - .03, z + rail * .6, z + h - .04, e - .02, r, .04)
    if r.random() < .10: dish(G, u1 - .3, z + rail + .25, d + .25, .36, r.uniform(-20, 40))
    return kind
def lace(G, u0, u1, z0, z1, n):
    """Pigeon or fly net between slab and rail."""
    for x in np.linspace(u0, u1, max(2, round((u1 - u0) / 1.3) + 1))[:-1]: _quad(G, [(x, z0, n), (x + (u1 - u0) / max(1, round((u1 - u0) / 1.3)), z0, n), (x + (u1 - u0) / max(1, round((u1 - u0) / 1.3)), z1, n), (x, z1, n)], 'lace', both=True)
    return G
CLOSED = dict(pvc=.34, brown=.14, iron=.18, alu=.16, board=.10, half=.08)
def enclosure(G, u0, u1, z0, z1, d, style=None, seed=1, n0=0., low=None, sides=True):
    """Balcony closed in by its owner between z0 (top of the rail or the slab) and z1. low = height of a solid lower part. style = one of CLOSED or by seed. Panes, uneven curtains and stored things included."""
    _mats(); r = _rng('enc', seed, G.F.name, round(u0, 1), round(z0, 1)); style = style or _pick(r, CLOSED); m = dict(pvc='PVC', brown='LifeBrown', iron=str(r.choice(['LifeGreen', 'LifeWhite', 'LifeBlack'])), alu='LifeAlu', board='LifeWood', half='LifeWhite')[style]; b = dict(iron=.035, alu=.04).get(style, .06); w = u1 - u0; k = max(2, round(w / dict(iron=.52, alu=.95, pvc=.75).get(style, .7))); low = {'iron': .0, 'board': .85, 'pvc': 0.}.get(style, 0.) if low is None else low; lm = str(r.choice([m, 'LifeWhite', 'LifeFilm']))
    def face(L, k, main):
        us = np.linspace(0, L, k + 1); [_slab(G, 0, p, L, q, -b, 0, m, True) for p, q in ((z0, z0 + b), (z1 - b, z1))]; [_slab(G, min(max(x, b / 2), L - b / 2) - b / 2, z0, min(max(x, b / 2), L - b / 2) + b / 2, z1, -b, .003, m, True) for x in us]; zl = z0 + low; zt = z0 + low + (z1 - z0 - low) * (.70 if style in ('iron', 'pvc') else 2)
        if low: _slab(G, 0, z0, L, zl, -b * .7, -.01, lm)
        if zt < z1: _slab(G, 0, zt - b / 2, L, zt + b / 2, -b, .004, m)
        for i, (p, q) in enumerate(zip(us, us[1:])):
            t = r.random(); g = 'Glass_Dirty' if t < .35 else 'Glass'; o = main and t > .90
            if style == 'half' and main and i == k // 2: continue
            if t > .955 and style != 'pvc': _slab(G, p, zl, q, z1, -b * .6, -b * .5, str(r.choice(['LifeWood', 'LifeFilm', 'LifeWhite']))); continue
            if o:
                with G.at(p + b / 2, 0, -b / 2, ('z', r.uniform(15, 50))): v = q - p - b; zz = min(zt, z1) - b / 2; [_slab(G, *c, -.03, .0, m, True) for c in ((0, zl + b, v, zl + b + .04), (0, zz - .04, v, zz), (0, zl + b, .04, zz), (v - .04, zl + b, v, zz))]; G._pane(urect(.04, zl + b + .04, v - .04, zz - .04), -.015, g)
                if zt < z1: G._pane(urect(p + b / 2, zt + b / 2, q - b / 2, z1 - b), -b * .5, g)
            else: G._pane(urect(p + b / 2, zl + (b if not low else 0), q - b / 2, z1 - b), -b * .5, g)
            if main and r.random() < .5: _cloth(G, _pick(r, CLOTH), p + b / 2, q - b / 2, zl + (z1 - zl) * r.choice([0, 0, .35, .5]), z1 - b, -b - .07, r, .015, k=6)
    with G.at(u0, 0, d): face(w, k, True)
    if sides:
        with G.at(u0, 0, n0, ('z', -90)): face(d - n0, max(1, round((d - n0) / .7)), False)
        with G.at(u1, 0, d, ('z', 90)): face(d - n0, max(1, round((d - n0) / .7)), False)
    if r.random() < .6: storage(G, u0 + .1, u1 - .3, z0 - (.0 if low else .55), n0 + .05, min(d - .2, n0 + .5), seed)
    if G.F.name != 'world': G.F.drip(u0 - .05, u0 + .1, z0, 1.4, .8); G.F.drip(u1 - .1, u1 + .05, z0, 1.4, .8)
    return style

# =================================================================== 9. SHOPS
# kind: sign, back wall, what stands in the window, light (0 warm white, 1 cool, 2 amber), frame, posters likely on the glass
SHOPS = dict(farmacie=('farmacie', 'sh_farm', 'boxes', 1, 'LifeWhite', ['p_sange', 'p_ochelari']), brutarie=('brutarie', 'd_paine', 'bread', 2, 'LifeBrown', ['p_paine', 'c_covrigi']), covrigi=('covrigi', 'd_paine', 'hatch', 2, 'LifeAlu', ['c_covrigi']), telefoane=('telefoane', 'sh_boxes', 'phones', 1, 'LifeAlu', ['p_telefon', 'p_reduceri', 'pret3']), cafenea=('cafenea', 'sh_food', 'cafe', 2, 'LifeBlack', ['p_meniu', 'c_cafea', 'p_concert']), banca=('banca', 'x_cosmetice', 'bank', 1, 'LifeAlu', ['c_credit', 'c_credit']), schimb=('schimb', 'pult', 'exchange', 1, 'LifeAlu', ['curs1', 'curs2']),
             librarie=('librarie', 'sh_books', 'books', 2, 'LifeBrown', ['p_carte', 'p_expo', 'p_teatru']), florarie=('florarie', 'd_flori', 'flowers', 0, 'LifeGreen', ['s_floare']), haine=('incaltaminte', 'd_haine', 'clothes', 0, 'LifeBlack', ['p_reduceri', 'lichidare']), optica=('optica', 'sh_boxes', 'boxes', 1, 'LifeWhite', ['p_ochelari']), mezeluri=('mezeluri', 'sh_food', 'boxes', 0, 'LifeWhite', ['pret1', 'pret2', 'pret5', 'oferta']), copiere=('copiere', 'sh_boxes', 'office', 1, 'LifeAlu', ['angajam', 'p_germana']), parfumerie=('parfumerie', 'sh_farm', 'boxes', 0, 'LifeBlack', ['x_cosmetice']), ceasuri=('ceasuri', 'sh_boxes', 'boxes', 2, 'LifeBrown', ['reducere']), amanet=('amanet', 'pult', 'boxes', 1, 'LifeBlack', ['camere']), turism=('turism', 'b_canapea', 'office', 1, 'LifeAlu', ['tall_mare', 'x_sezon']), alimentara=('chiosc', 'sh_food', 'boxes', 1, 'LifeAlu', ['oferta', 'pret4', 'pret1', 'plata']))
def sign(G, u0, u1, z0, z1, name, n=0., d=.10, lit=False, lamps=False, seed=1):
    """Shop sign (one of SIGNS) as a shallow box from u0 to u1. The picture keeps its proportions; what is left over is a plain panel in the sign's colour. lit = translucent box that may glow at night."""
    _mats(); r = _rng('sign', seed, name, round(u0, 2)); h = z1 - z0; w = u1 - u0; asp = AT[name][3] / AT[name][4]; k = w / (h * asp); mat = 'Life_SignLit' if lit else 'Life_Ads'; _slab(G, u0, z0, u1, z1, n, n + d, 'LifeAlu' if not lit else 'LifeWhite', True); e = .018; a, b, p, q = u0 + e, u1 - e, z0 + e, z1 - e
    if k > 1.18: c = (a + b) / 2; g = h * asp * 1.08 / 2; pic(G, name, a, p, c - g, q, n + d + .004, mat, px=(.965, .985)); pic(G, name, c + g, p, b, q, n + d + .004, mat, px=(.965, .985)); pic(G, name, c - g, p, c + g, q, n + d + .004, mat)
    elif k < .62: pic(G, name, a, p, b, q, n + d + .004, mat, px=(0, min(1, k / .8)))
    else: pic(G, name, a, p, b, q, n + d + .004, mat)
    if lamps: spots(G, u0 + .3, u1 - .3, z1 + .04, n + d * .5, max(2, round(w / 1.5)), .42)
    if G.F.name != 'world': G.F.drip(u0, u0 + .1, z0, .5, .6); G.F.drip(u1 - .1, u1, z0, .5, .6)
    return G
def spots(G, u0, u1, z, n, count, reach=.6, size=.09):
    """Lamps on bent arms that light a sign from above."""
    _mats()
    for u in np.linspace(u0, u1, count): G.tube([(u, z, n), (u, z + .16, n + reach * .3), (u, z + .17, n + reach * .8), (u, z + .09, n + reach)], .011, 'LifeBlack', 4); G.put(lathe([(size * .5, .06), (size, 0), (size * .92, 0), (0, .02)], 9), 'LifeBlack', (u, z + .02, n + reach), ('u', -24)); G.put(box(size * 1.2, .008, size * 1.2), 'Lamp', (u, z + .018, n + reach - .012), ('u', -24))
    return G
def _things(G, kind, a, b, z, n0, n1, r):
    """Goods on a low stage right behind the glass: a..b along the wall, n0 (deep) to n1 (near the glass)."""
    pal = dict(farmacie=['LifeWhite', 'LifeGreen', 'LifeBlue', 'RoomPale']).get(kind, ['LifeRed', 'LifeBlue', 'LifeWhite', 'LifeYellow', 'LifeGreen', 'LifeWood', 'RoomPale']); S = lambda x, zz, w, h, d, m, n: _slab(G, x, zz, x + w, zz + h, n - d, n, m)
    if kind == 'boxes':
        for zz, n in ((z, n1 - .08), (z + .34, n0 + .28)):
            S(a, zz - .02, b - a, .02, .22, 'LifeWhite', n); x = a + .05
            while x < b - .2:
                m = str(r.choice(pal)); w, h = r.uniform(.07, .16), r.uniform(.12, .30)
                for _ in range(int(r.integers(1, 5))):
                    if x + w < b: S(x, zz, w * .94, h, .10, m, n - r.uniform(.0, .02)); x += w
                x += r.uniform(.05, .28)
    if kind == 'bread':
        for zz, n in ((z + .05, n1 - .06), (z + .42, n0 + .25)):
            S(a, zz - .03, b - a, .03, .34, 'LifeWood', n); pts = [(x, zz + .05, n - r.uniform(.10, .24)) for x in np.arange(a + .1, b - .08, .15) if r.random() < .85]
            if pts: G.put(lathe([(0, -.05), (.055, -.03), (.062, .01), (.035, .045), (0, .05)], 7), 'LifeClay', pts, scale=(1.35, 1, 1.0)); pic(G, 'd_paine', a, zz - .15, b, zz - .03, n + .003, pz=(.30, .42))
    if kind in ('phones', 'office'): S(a, z, b - a, .55, .35, 'LifeWhite', n0 + .40); [S(x, z + .55, .20, .015, .09, 'LifeBlack', n0 + .32) for x in np.arange(a + .1, b - .2, .30)]; pic(G, 'd_telefoane' if kind == 'phones' else 'sh_boxes', a + .02, z + .02, b - .02, z + .53, n0 + .404, pz=(0, .5))
    if kind == 'books':
        for x in np.arange(a + .12, b - .22, .34): m = str(r.choice(pal)); h = r.uniform(.22, .32); n = n1 - .15; _quad(G, [(x, z, n), (x + .2, z, n), (x + .2, z + h, n - .10), (x, z + h, n - .10)], str(r.choice(['p_expo', 'p_teatru', 'p_film', 'p_carte', 'p_concert', 'b_carti'])), both=True); [S(x + .02, z + .035 * j, .19, .033, .26, str(r.choice(pal)), n0 + .35) for j in range(int(r.integers(2, 9)))]
    if kind == 'flowers': [pot(G, x, z - .3, r.uniform(n0 + .15, n1 - .15), r.uniform(.6, 1.1), int(1000 * x)) for x in np.arange(a + .2, b - .1, .38)]
    if kind == 'clothes':
        for x in np.arange(a + .38, b - .25, .85):
            m = str(r.choice(['LifeRed', 'LifeBlue', 'LifeBlack', 'RoomPale', 'LifeGreen', 'LifeWood'])); m2 = str(r.choice(['LifeBlack', 'LifeBlue', 'RoomPale'])); n = (n0 + n1) / 2 + r.uniform(-.08, .08); t = r.uniform(-25, 25)
            with G.at(x, z, n, ('z', t)): G.put(lathe([(0, 1.62), (.055, 1.60), (.085, 1.52), (.07, 1.44), (.045, 1.40), (.05, 1.34)][::-1], 10), 'RoomPale'); G.put(lathe([(.13, .80), (.155, .86), (.125, 1.05), (.16, 1.25), (.13, 1.35), (.04, 1.38)], 12), m, scale=(1.18, 1, .72)); G.put(lathe([(.075, .02), (.105, .5), (.135, .82), (0, .84)], 10) if r.random() < .5 else lathe([(.26, .38), (.14, .84), (0, .85)], 12), m2, scale=(1.1, 1, .8)); [G.tube([(q * .17, 1.30, 0), (q * .24, 1.05, .02), (q * .21, .80, .06)], .036, m, 6) for q in (-1, 1)]; G.put(lathe([(.16, 0), (.16, .02), (0, .02)], 12), 'LifeAlu')
    if kind == 'cafe':
        for x in np.arange(a + .45, b - .3, 1.15): n = (n0 + n1) / 2 - .1; G.put(lathe([(.18, 0), (.18, .02), (.025, .04), (.025, .71), (.29, .72), (.29, .75), (0, .75)], 14), 'LifeBrown', (x, z, n)); chair(G, x - .48, z, n, 80, 'LifeWood'); chair(G, x + .48, z, n, -80, 'LifeWood') if x + .75 < b else None; G.put(lathe([(.03, 0), (.045, .07), (.03, .07), (0, .02)], 8), 'LifeWhite', (x + .1, z + .75, n + .05))
def shop(G, u0, u1, z1, kind=None, n=0., seed=1, name=None, z0=.02, depth=3.4, awning=None, shutter=0., sign_h=.62, lit_sign=None, door=None, lamps=False):
    """A shop bay in the plane n between u0 and u1, pavement to z1: sign on top, glazed front with a door, goods in the window, counter, shelves, ceiling lights, papers on the glass.
    kind: one of SHOPS, or 'inchis' (closed for good, paper on the glass), 'lichidare', 'oblon' (shutter down), 'panou' (boarded up), None = by seed.
    name = other sign from SIGNS, '' = no sign. shutter = 0..1 lowered share. depth = room behind the glass (3 to 6 m)."""
    _mats(); r = _rng('shop', seed, round(u0, 1), kind); w = u1 - u0; kind = kind or str(r.choice(list(SHOPS))); dead = kind in ('inchis', 'lichidare', 'oblon', 'panou'); base = 'haine' if dead else kind; sg, back, disp, li, fm, posters = SHOPS[base]; sg = name if name is not None else (sg if not dead or r.random() < .4 else ''); zs = z1 - (sign_h if sg else 0); rec = .06; lt = 'Shop light %d' % li; on = not dead
    with G.at(0, 0, n):
        if sg: sign(G, u0 + .02, u1 - .02, zs + .02, z1 - .02, sg, 0, .10, bool(r.random() < .5) if lit_sign is None else lit_sign, lamps, seed)
        if kind == 'panou':
            for x in np.arange(u0, u1 - .01, 1.22): _slab(G, x + .003, z0, min(x + 1.217, u1), zs, -.05, -.02 + .004 * r.integers(3), 'LifeWood')
            with G.at(0, 0, -.004): torn(G, u0 + w * .25, 1.3, .5, seed); torn(G, u0 + w * .6, 1.5, .55, seed + 1); tag(G, u0 + w * .5, .9, min(1.6, w * .7), seed); pic(G, 'inchiriez', u0 + w * .4, 1.7, u0 + w * .4 + .45, 2.3, 0)
            return G
        # ---- frame
        k = max(2, round(w / 1.25)); us = np.linspace(u0, u1, k + 1); b = .05; di = int(r.integers(k)) if door is None else door; zt = min(2.25, zs - .35) if zs > 2.75 else None; ris = 0. if base in ('haine', 'telefoane', 'cafenea', 'turism') and not dead else r.choice([.12, .35, .5]); F = lambda a, p, c, q, m0=-rec - .06, m1=-rec, m=fm: _slab(G, a, p, c, q, m0, m1, m, True)
        [F(min(max(x, u0 + b / 2), u1 - b / 2) - b / 2, z0, min(max(x, u0 + b / 2), u1 - b / 2) + b / 2, zs) for x in us]; F(u0, zs - b, u1, zs); F(u0, z0, u1, z0 + .07)
        if zt: F(u0, zt - .03, u1, zt + .03)
        top = zt - .03 if zt else zs - b; ng = -rec - .03
        for i in range(k):
            a, c = us[i] + b / 2, us[i + 1] - b / 2; gl = 'Glass_Dirty' if dead and r.random() < .6 else 'Glass'
            if zt: G._pane(urect(a, zt + .03, c, zs - b), ng, gl)
            if i == di:
                open_ = on and r.random() < .25
                with G.at(a, 0, ng, ('z', 62 if open_ else 0)): L = c - a; [_slab(G, *q, -.025, .025, fm, True) for q in ((0, z0 + .07, L, z0 + .22), (0, top - .07, L, top), (0, z0 + .22, .07, top - .07), (L - .07, z0 + .22, L, top - .07))]; G._pane(urect(.07, z0 + .22, L - .07, top - .07), 0, gl); G.tube([(L - .12, .85, .03), (L - .12, .87, .07), (L - .12, 1.38, .07), (L - .12, 1.40, .03)], .012, 'LifeAlu', 5); t = 's_imp' if r.random() < .5 else 's_trage'; pic(G, t, L * .5 - .06, 1.22, L * .5 + .06, 1.34, .004); r.random() < .6 and pic(G, 'program', L * .5 - .10, 1.42, L * .5 + .10, 1.69, .004); r.random() < .5 and pic(G, 's_card', .10, 1.02, .20, 1.12, .004)
                if kind == 'inchis':
                    with G.at(a, 0, ng): L = c - a; [pic(G, str(r.choice(['ziar1', 'ziar2', 'ziar3', 'hartie1', 'hartie2'])), x, zz, min(x + .42, L - .07), min(zz + .55, top - .07), -.008 - .002 * (j % 2)) for x in np.arange(.07, L - .12, .40) for j, zz in enumerate(np.arange(z0 + .22, top - .2, .53))]
                _slab(G, a - .05, 0, c + .05, z0 + .012, -.10, .30, 'Concrete')
                continue
            if ris: F(a, z0 + .07, c, z0 + ris, -rec - .05, -rec - .008, 'LifeAlu' if r.random() < .6 else fm)
            G._pane(urect(a, z0 + max(ris, .07), c, top), ng, gl)
        # ---- papers and stickers on the inside of the glass
        ni = ng - .006; shown = []
        for i in range(k):
            a, c = us[i] + .08, us[i + 1] - .08
            if i == di: continue
            if kind == 'inchis':
                for x in np.arange(a, c - .03, .40):
                    for j, zz in enumerate(np.arange(z0 + ris, top - .1, .53)):
                        if r.random() < .93: s = r.normal(0, .012, 2); pic(G, str(r.choice(['ziar1', 'ziar2', 'ziar3', 'ziar4', 'hartie1', 'hartie1', 'hartie2'])), x + s[0], zz + s[1], min(x + .41, c), min(zz + .54, top) + s[1], ni - .002 * (j % 3))
                continue
            if kind == 'lichidare': pic(G, 'lichidare', (a + c) / 2 - .35, 1.0, (a + c) / 2 + .35, 1.93, ni)
            if on:
                x = a + .03
                for _ in range(int(r.integers(0, 3)) if base != 'banca' else 1):
                    left = [q for q in posters if q not in shown] or (['c_credit'] if base == 'banca' else [])
                    if not left: break
                    p = str(r.choice(left)); shown.append(p); _, _, _, pw, ph = AT[p]; W = min({'s': .14, 'c': .62, 'p': .5, 't': .44, 'x': .7}.get(p[0], .3) * r.uniform(.8, 1.1), c - x - .05); W = .21 if p in PAPERS else W; H = W * ph / pw
                    if W < .12 or H > top - z0 - ris - .15: continue
                    zz = r.uniform(z0 + ris + .1, max(z0 + ris + .12, min(1.75, top - H - .05))); pic(G, p, x, zz, x + W, zz + H, ni); x += W + r.uniform(.08, .45)
                if r.random() < .5: q = r.uniform(.07, .12); xx = r.uniform(a, c - q); zz = r.uniform(1.2, 1.7); pic(G, str(r.choice(STICK)), xx, zz, xx + q, zz + q, ni - .001)
        if kind == 'inchis': x = us[(di + 1) % k] + .25; pic(G, 'inchiriez', x, 1.15, x + .62, 1.98, -rec + .004); pic(G, 'inchis', us[di] + .3, 1.5, us[di] + .55, 1.83, -rec + .004)
        if kind == 'banca': G.bar(u0 + .06, z0 + max(ris, .1), us[di] - .05 if di > 0 else u0 + .07, 1.35, ni - .004, ni - .002, 'LifeFilm', 0) if di > 0 else None
        # ---- the room
        if depth:
            nb, d = -rec - .06, -depth; a, c = u0, u1; wall = str(r.choice(['RoomPale', 'RoomPale', 'RoomWarm', 'RoomGreen', 'RoomBlue'])) if on else 'Room'; zc = min(zs, 3.1); V = A([(a, 0, nb), (c, 0, nb), (c, zc, nb), (a, zc, nb), (a, 0, d), (c, 0, d), (c, zc, d), (a, zc, d)]); G.add(V, [[[4, 5, 6, 7], [0, 4, 7, 3], [1, 2, 6, 5]]], wall); G.add(V, [[[0, 1, 5, 4]]], 'RoomFloor' if on else 'RoomFloorDark'); G.add(V, [[[2, 3, 7, 6]]], 'RoomPale' if on else 'Room')
            if zc < zs: _slab(G, a, zc, c, zs, nb - .1, nb - .02, fm)
            if on:
                for m in np.arange(d + .6, nb - .35, .95):                                 # rows of lamps
                    for x in np.arange(a + .35, c - .5, 1.5): _both(G, [(x, zc - .015, m), (min(x + 1.15, c - .1), zc - .015, m), (min(x + 1.15, c - .1), zc - .015, m + .22), (x, zc - .015, m + .22)], [[0, 1, 2, 3]], lt)
                h = min(2.35, zc - .15); m = max(1, round(w / 2.4))
                for i in range(m): x0, x1 = a + w * i / m, a + w * (i + 1) / m; pic(G, back, x0, .12, x1 - .02, h, d + .32); _slab(G, x0, .0, x1, .12, d, d + .32, 'LifeWood')
                _slab(G, a, h, c, h + .04, d, d + .34, fm)
                for sd, x, t in (('l', a + .02, 90), ('r', c - .02, -90)):
                    if r.random() < .75:
                        P = [(x, .1, d + .4), (x, .1, nb - .7), (x, h * .92, nb - .7), (x, h * .92, d + .4)] if sd == 'l' else [(x, .1, nb - .7), (x, .1, d + .4), (x, h * .92, d + .4), (x, h * .92, nb - .7)]; _quad(G, P, back if back[:3] == 'sh_' else str(r.choice(['sh_boxes', 'sh_food'])))
                cu0, cu1 = a + w * .12, a + w * .12 + min(2.4, w * .6); _slab(G, cu0, 0, cu1, 1.02, d + 1.15, d + 1.6, 'LifeWhite', True); pic(G, 'pult', cu0, 0, cu1, 1.0, d + 1.605, px=(0, 1)); _slab(G, cu0 + .2, 1.02, cu0 + .55, 1.32, d + 1.3, d + 1.36, 'LifeBlack', True)
                if r.random() < .8: person(G, cu0 + w * r.uniform(.15, .4), d + .95, r)
                if r.random() < .5 and disp not in ('cafe', 'clothes'): person(G, a + w * r.uniform(.5, .85), d + 1.95, r, back=True)
                dk = {'bank': None, 'exchange': None, 'hatch': 'bread'}.get(disp, disp); st = 0. if disp in ('clothes', 'cafe', 'phones', 'office', 'flowers') else max(ris, .45) - .02
                for i in range(k):
                    if i == di or dk is None: continue
                    x0, x1 = us[i] + .06, us[i + 1] - .06
                    if st: _slab(G, x0, z0, x1, st, nb - .62, nb - .04, 'LifeWhite' if r.random() < .5 else 'LifeWood')
                    if dk == 'clothes': _slab(G, x0, z0, x1, .14, nb - .75, nb - .06, 'LifeWhite')
                    _things(G, dk, x0, x1, st + .01 if st else (.15 if dk == 'clothes' else .02), nb - .62 if dk != 'cafe' else nb - 1.1, nb - .06, r)
            elif kind != 'inchis': _slab(G, a + .3, 0, a + .9, .7, d + .5, d + 1., 'LifeWood', True); pic(G, 'cutii', a + w * .5, 0, a + w * .5 + .9, .8, d + .8); _slab(G, a + w * .5, 0, a + w * .5 + .9, .8, d + .3, d + .79, 'LifeWood')
        # ---- special parts
        if disp == 'exchange' and on: x = us[(di + 1) % k] + .12; _slab(G, x, 1.15, x + .92, 2.05, -.05, .03, 'LifeBlack', True); pic(G, 'curs', x + .02, 1.17, x + .90, 2.03, .034, 'Life_Props')
        if disp == 'bank' and on: x = us[(di + 1) % k] + .22; _slab(G, x, .55, x + .78, 1.78, -.08, .05, 'LifeAlu', True); pic(G, 'atm', x + .02, .57, x + .76, 1.76, .054); _slab(G, x - .02, 1.78, x + .80, 1.98, -.06, .16, 'LifeYellow', True)
        if disp == 'hatch' and on: x = us[(di + 1) % k] + .08; _slab(G, x, .98, x + 1.0, 1.03, -.08, .28, 'LifeAlu', True); pic(G, 'tabla', x + .1, 1.6, x + .5, 2.0, .01)
        if kind == 'farmacie': cross(G, u1 - .25 if di else u0 + .25, z1 + .45, .12)
        if kind == 'cafenea' and on: x = us[di] + .1; aframe(G, x, .75, seed)
        if kind == 'florarie' and on: [pot(G, x, 0, .28 + .12 * (i % 2), r.uniform(.55, 1.0), seed + i) for i, x in enumerate(np.arange(u0 + .25, us[di] - .1, .34) if di else np.arange(us[1] + .25, u1 - .15, .34))]
        if shutter or kind == 'oblon':
            s = 1. if kind == 'oblon' else shutter; rolling(G, u0 + .03, u1 - .03, z0, zs, s, seed)
            if s > .8: tag(G, (u0 + u1) / 2, .85, min(1.9, w * .7), seed + 3, n=.022); w > 2.2 and r.random() < .6 and torn(G, u0 + w * .22, 1.35, .45, seed, n=.021)
        if awning if awning is not None else (on and base in ('brutarie', 'cafenea', 'florarie', 'mezeluri') and r.random() < .7): awn(G, u0 + .05, u1 - .05, zs - .02, .55, 1.15, {'brutarie': 'f_dungi', 'cafenea': 'f_verde', 'florarie': 'f_verde', 'mezeluri': 'f_carouri'}.get(base, 'f_vin'), n=.10)
    return G
def person(G, u, n, r, back=False):
    """Dark, simple figure deep inside a shop; only meant to be seen through the glass."""
    m = str(r.choice(['LifeBlue', 'LifeRed', 'LifeWhite', 'LifeGreen', 'LifeBlack'])); s = r.uniform(.93, 1.05)
    with G.at(u, 0, n, ('z', r.uniform(-30, 30))): G.put(lathe([(.11, .0), (.12, .5), (.165, .88), (.15, .92)], 8), 'LifeBlack', scale=(1.1 * s, s, .75)); G.put(lathe([(.16, .86), (.15, 1.05), (.20, 1.38), (.12, 1.46), (.045, 1.48), (.045, 1.52)], 9), m, scale=(1.12 * s, s, .66)); G.put(lathe([(0, 1.50), (.075, 1.54), (.092, 1.63), (.075, 1.72), (0, 1.75)], 9), 'LifeBrown' if back else 'LifeClay', scale=(s, s, s)); [G.tube([(q * .19, 1.38 * s, 0), (q * .25, 1.12 * s, .03), (q * .18, .95 * s, .16)], .042, m, 5) for q in (-1, 1)]
def rolling(G, u0, u1, z0, z1, closed=1., seed=1, mat='Shutter'):
    """Slatted steel shutter with guides and box; 12 triangles per metre of height instead of the kit's 24."""
    case = .24; zc = z1 - case; zb = z0 + (zc - z0) * (1 - closed); p = .085; k = max(1, int((zc - zb) / p)); Z = np.concatenate([[zb + p * i, zb + p * (i + .5)] for i in range(k)] + [[zc]]); N = np.tile([.0, .014], k + 1)[:len(Z)]; us = G._us(u0, u1, .6); m = len(us); V = np.stack([np.tile(us, len(Z)), np.repeat(Z, m), np.repeat(N, m)], -1); i, j = np.meshgrid(np.arange(m - 1), np.arange(len(Z) - 1)); i, j = i.ravel(), j.ravel(); f = j * m + i; closed > 0 and G.add(V, [np.c_[f, f + 1, f + 1 + m, f + m]], mat)
    [_slab(G, a, z0, a + .06, zc, -.01, .035, mat, True) for a in (u0 - .03, u1 - .03)]; closed > 0 and _slab(G, u0, zb - .03, u1, zb + .04, 0, .03, mat, True); _slab(G, u0 - .03, zc, u1 + .03, z1, -.02, .22, mat, True); return G
def cross(G, u, z, n=.12, s=.36):
    """Double-sided green pharmacy cross on an arm, square to the wall."""
    _mats(); K.MATS.get('Life_Cross') or K.material('Life_Cross', color=(.10, .55, .28), rough=.3); q = s * .34; P = [(-q, -s), (q, -s), (q, -q), (s, -q), (s, q), (q, q), (q, s), (-q, s), (-q, q), (-s, q), (-s, -q), (-q, -q)]
    with G.at(u, z, n + s + .05, ('z', 90)): G.plate(P, -.07, .07, 'LifeWhite'); I = K.inset(P, .03); [G.plate(I, a, b, 'Life_Cross') for a, b in ((-.078, -.069), (.069, .078))]
    [G.tube([(u, z + q_, 0), (u, z + q_, n + .1)], .018, 'LifeAlu', 5) for q_ in (-.08, .08)]; return G
def aframe(G, u, n, seed=1, name='tabla'):
    """Folding board on the pavement, u along the wall, n in front of it."""
    _mats(); t = _rng('af', seed).uniform(-25, 25)
    with G.at(u, 0, n, ('z', t)): [_quad(G, [(-s * .28, .06, s * .22), (s * .28, .06, s * .22), (s * .28, .95, s * .02), (-s * .28, .95, s * .02)], name, both=True) for s in (1, -1)]
    return G
def kiosk(G, u, n, seed=1, w=2.4, d=1.7, h=2.45, name='chiosc', turn=0):
    """Free-standing newspaper kiosk; u, n = middle of its foot. Front looks out from the wall."""
    _mats(); r = _rng('kiosk', seed); m = str(r.choice(['LifeBlue', 'LifeGreen', 'LifeWhite']))
    with G.at(u, 0, n, ('z', turn)):
        _slab(G, -w / 2, 0, w / 2, .95, -d / 2, d / 2, m, True); [_slab(G, x, .95, x + .07, h, y, y + .07, m, True) for x in (-w / 2, w / 2 - .07) for y in (-d / 2, d / 2 - .07)]; _slab(G, -w / 2, .95, w / 2, h, -d / 2, -d / 2 + .05, m, True); _slab(G, -w / 2 - .22, h, w / 2 + .22, h + .10, -d / 2 - .12, d / 2 + .45, m, True); sign(G, -w / 2 - .1, w / 2 + .1, h + .10, h + .10 + (w + .2) / AT[name][3] * AT[name][4], name, d / 2 + .30, .08, seed=seed)
        _both(G, [(-w / 2, h - .02, -d / 2), (w / 2, h - .02, -d / 2), (w / 2, h - .02, d / 2), (-w / 2, h - .02, d / 2)], [[0, 1, 2, 3]], 'Shop light 1'); pic(G, 'sh_food', -w / 2 + .07, .95, w / 2 - .07, h - .05, -d / 2 + .06); _slab(G, -w / 2 - .02, .95, w / 2 + .02, 1.0, d / 2 - .25, d / 2 + .22, 'LifeAlu', True)
        for x in np.arange(-w / 2 + .10, w / 2 - .35, .34):
            if abs(x + .15) > .32: G._pane(urect(x, 1.0, x + .32, h - .05), d / 2 - .03, 'Glass'); [pic(G, str(r.choice(PAPERS[:4] + ['ziar1', 'ziar2', 'ziar3', 'ziar4', 'p_film', 'p_expo', 'c_cafea', 'curs1', 'pret4'])), x + .03, 1.05 + .42 * j, x + .29, 1.05 + .42 * j + .36, d / 2 - .045) for j in range(3)]
        [pic(G, str(r.choice(['ziar1', 'ziar2', 'ziar3', 'ziar4', 'p_teatru', 'p_reduceri'])), x, .45, x + .27, .85, d / 2 + .012) for x in np.arange(-w / 2 + .08, w / 2 - .3, .31)]
        for s_, a in ((-1, -90), (1, 90)):
            with G.at(s_ * w / 2, 0, 0, ('z', a)): pic(G, str(r.choice(['p_film', 'p_concert', 'p_reduceri', 'x_sezon'])), -.42, .98, .42, 2.24, .012); _slab(G, -d / 2 + .07, .95, d / 2 - .07, h, -.03, .008, m)
    return G

# =================================================================== 10. ADVERTS
SHORT = dict(band_net=((150, 2130), (3270, 3960)), band_banca=((120, 1720), (3080, 3960)), band_casnica=((130, 2120), (3260, 4000)), band_cafea=((140, 1740), (3230, 3960)), band_soc=((140, 1810), (3130, 3960)), roof_soc=((900, 3200),), roof_cafea=((250, 3760),))      # slogan and brand only
def band(G, u0, u1, z0, z1, ad='band_net', n=.30, d=.14, lamps=True, frame=True, repeat=None, brackets=True, seed=1):
    """Fascia band along the front, also on curves. The slogan is repeated as often as the length asks for; letters are stretched by a quarter at most.
    ad: one of BANDS or ROOFS. n = plane of its back in front of the wall, d = thickness. Returns (number of repeats, stretch)."""
    _mats(); L, h = u1 - u0, z1 - z0; e = .06 if frame else 0.; H = AT[ad][4]; W = AT[ad][3]; full, short = ((0, W),), SHORT[ad]; best = None
    for seg in (full, short):
        asp = sum(b - a for a, b in seg) / H; k = repeat or max(1, round((L - 2 * e) / ((h - 2 * e) * asp)))
        for q in {k, max(1, k - 1) if not repeat else k}:
            s = (L - 2 * e) / q / ((h - 2 * e) * asp); c = abs(math.log(s)) - (.10 if seg is full else 0)
            if best is None or c < best[0]: best = (c, seg, q, s)
    _, seg, k, s = best
    if not .72 < s < 1.38 and not repeat: seg, k = ((SHORT[ad][-1]),), 1; asp = sum(b - a for a, b in seg) / H; s = (L - 2 * e) / ((h - 2 * e) * asp)
    if s > 1.38: r_ = (L - 2 * e) / 1.25 / ((h - 2 * e)) / asp                                        # still too long: plain ends in the ground colour
    tot = sum(b - a for a, b in seg); x = u0 + e; end = u1 - e; k1 = (L - 2 * e) / k / tot; pad = 0.
    if s > 1.38: pad = (L - 2 * e) * (1 - 1.25 / s) / 2; pic(G, ad, x, z0 + e, x + pad, z1 - e, n + d + .004, px=(.002, .012)); pic(G, ad, end - pad, z0 + e, end, z1 - e, n + d + .004, px=(.988, .998)); x += pad; k1 = (L - 2 * e - 2 * pad) / k / tot; s = 1.25
    for _ in range(k):
        for a, b in seg: pic(G, ad, x, z0 + e, x + (b - a) * k1, z1 - e, n + d + .004, px=(a / W, b / W)); x += (b - a) * k1
    _slab(G, u0, z0, u1, z1, n, n + d, 'LifeAlu', True)
    if frame: [_slab(G, u0, p, u1, p + e, n, n + d + .025, 'LifeAlu') for p in (z0, z1 - e)]; [_slab(G, x, z0, x + e, z1, n, n + d + .027, 'LifeAlu') for x in (u0, u1 - e)]
    for x in np.linspace(u0, u1, max(2, round(L / 3.05) + 1))[1:-1]: _slab(G, x - .006, z0 + e, x + .006, z1 - e, n + d, n + d + .0065, 'LifeAlu')              # panel joints
    if brackets: X = np.arange(u0 + .5, u1 - .2, 1.6); [G.put(box(.045, .045, n + .02), 'Zinc', [(x, z, n / 2) for x in X]) for z in (z0 + .18, z1 - .18)]
    if lamps: spots(G, u0 + .7, u1 - .7, z1 + .02, n + d * .5, max(2, round(L / 2.6)), .75, .11)
    if G.F.name != 'world': [G.F.drip(x, x + .12, z0 + .1, .9, .6) for x in np.arange(u0 + .5, u1 - .2, 1.6)]
    return k, round(s, 2)
def roof_ad(G, u0, u1, z0, z1, ad='roof_soc', n=0., depth=1.8, lamps=True, legs=None):
    """Advert on the roof: panels in front of a steel lattice of its own; z0 = lower edge of the picture, legs = height of the roof the lattice stands on."""
    zl = z0 if legs is None else legs; q = band(G, u0, u1, z0, z1, ad, n, .10, False, False, brackets=False); S = lambda a, b, t=.032: G.tube([a, b], t, 'Zinc', 4)
    X = np.linspace(u0 + .15, u1 - .15, max(2, round((u1 - u0) / 2.6) + 1)); H = z1 - zl
    for x in X: S((x, zl, n - .06), (x, z1, n - .06), .045); S((x, zl, n - depth), (x, z1 - H * .12, n - .10)); S((x, zl + .05, n - depth), (x, zl + .05, n)); S((x, zl + H * .45, n - .06), (x, zl + H * .45, n - depth * .5), .024); S((x, zl + H * .45, n - .06), (x, zl + .05, n - depth * .55), .024)
    for t in (.02, .45, .85): S((X[0], zl + H * t, n - .05), (X[-1], zl + H * t, n - .05), .028); S((X[0], zl + H * t, n - depth * max(.06, 1 - t * 1.13)), (X[-1], zl + H * t, n - depth * max(.06, 1 - t * 1.13)), .024)
    for a, b in zip(X[:-1], X[1:]): S((a, zl, n - .07), (b, z1, n - .07), .02)
    if lamps: [(S((x, z0 - .05, n), (x, z0 - .28, n + .9), .018), G.put(box(.30, .16, .10), 'LifeBlack', (x, z0 - .24, n + .95), ('u', 40)), G.put(box(.26, .13, .01), 'Lamp', (x, z0 - .20, n + .91), ('u', 40))) for x in np.linspace(u0 + 1, u1 - 1, max(2, round((u1 - u0) / 4)))]
    return q
def banner(G, u, z0, z1, ad='tall_mare', w=None, n=.05, tube_=True):
    """Tall printed cloth on a frame of tubes, laced at the edges; z0..z1 = its height, width follows from the picture."""
    _mats(); h = z1 - z0; _, _, _, pw, ph = AT[ad]; w = w or h * pw / ph; k = 8; t = np.linspace(0, 1, k + 1); a = uvrect(ad); m = .018 * np.sin(t * math.pi * 3) * np.sin(t * math.pi) + .01; V = np.r_[np.c_[np.full(k + 1, u - w / 2), z0 + h * t, n + m], np.c_[np.full(k + 1, u + w / 2), z0 + h * t, n + m * .6]]; i = np.arange(k); F = np.c_[i, i + k + 1, i + k + 2, i + 1]; uv = np.r_[np.c_[np.full(k + 1, a[0]), a[1] + (a[3] - a[1]) * t], np.c_[np.full(k + 1, a[2]), a[1] + (a[3] - a[1]) * t]]; _both(G, V, F, 'Life_Print', uv[F])
    if tube_:
        e = .09; Q = [(u - w / 2 - e, z0 - e, n), (u + w / 2 + e, z0 - e, n), (u + w / 2 + e, z1 + e, n), (u - w / 2 - e, z1 + e, n)]; G.tube(Q, .022, 'LifeAlu', 5, closed=True); X = [(u + s * (w / 2 + e / 2), z, n) for s in (-1, 1) for z in np.arange(z0 + .15, z1, .45)] + []; G.put(box(e, .012, .006), 'LifeWhite', X); X = [(x, z1 + e / 2, n) for x in np.arange(u - w / 2 + .1, u + w / 2, .3)]; G.put(box(.012, e, .006), 'LifeWhite', X); G.put(box(.04, .04, max(n, .03)), 'Zinc', [(u + s * (w / 2 + e), z, n / 2) for s in (-1, 1) for z in np.linspace(z0, z1, max(2, round(h / 1.6)))])
    if G.F.name != 'world': [G.F.drip(u + s * w / 2 - .06, u + s * w / 2 + .06, z0, .9, .6) for s in (-1, 1)]
    return G
def poster(G, u, z, w=.62, ad='p_teatru', n=.004, frame=False, seed=None):
    """Poster with its lower edge at z; frame = glazed case with a lit head."""
    _mats(); _, _, _, pw, ph = AT[ad]; h = w * ph / pw
    if frame: _slab(G, u - w / 2 - .06, z - .06, u + w / 2 + .06, z + h + .06, 0, .055, 'LifeAlu'); pic(G, ad, u - w / 2, z, u + w / 2, z + h, .058)
    else: t = 0. if seed is None else float(_rng('po', seed).normal(0, .8)); G.at(u, z + h / 2, 0, ('n', t)).__enter__(); pic(G, ad, -w / 2, -h / 2, w / 2, h / 2, n); G.M.pop()
    return G
def lightbox(G, u, z, w=.75, ad='x_sezon', n=.12, d=.16, blade=True):
    """Light box. blade = double-sided and square to the wall, else flat on it. Its material Life_LightBox is separate, so the game may light it."""
    _mats(); _, _, _, pw, ph = AT[ad]; h = w * ph / pw
    if blade:
        for s, a in ((1, 90), (-1, -90)):
            with G.at(u, z, n + w / 2 + .03, ('z', a)): _slab(G, -w / 2 - .03, -.03, w / 2 + .03, h + .03, -.0, d / 2, 'LifeAlu'); pic(G, ad, -w / 2, 0, w / 2, h, d / 2 + .003, 'Life_LightBox')
        [G.tube([(u, z + q, 0), (u, z + q, n + .04)], .02, 'Zinc', 5) for q in (.12, h - .12)]
    else: _slab(G, u - w / 2 - .03, z - .03, u + w / 2 + .03, z + h + .03, 0, d, 'LifeAlu'); pic(G, ad, u - w / 2, z, u + w / 2, z + h, d + .003, 'Life_LightBox')
    return G
def board(G, u, z, w, ad='b_net', n=.30, d=.08):
    """Board of any picture on wall brackets, lower edge at z."""
    _mats(); _, _, _, pw, ph = AT[ad]; h = w * ph / pw; _slab(G, u - w / 2 - .05, z - .05, u + w / 2 + .05, z + h + .05, n, n + d, 'LifeAlu', True); pic(G, ad, u - w / 2, z, u + w / 2, z + h, n + d + .003); G.put(box(.045, .045, n + .02), 'Zinc', [(u + s * w * .36, z + q, n / 2) for s in (-1, 1) for q in (h * .15, h * .85)]); return G

# =================================================================== 11. CLUTTER
def tag(G, u, z, w=1., seed=1, n=.004, which=None, turn=None):
    """Sprayed scrawl that spells nothing; u = middle, z = lower edge."""
    _mats(); r = _rng('tag', seed, round(u, 2)); k = which if which is not None else int(r.integers(8)); h = w / 2
    with G.at(u, z + h / 2, 0, ('n', r.uniform(-9, 9) if turn is None else turn)): pic(G, 'tag%d' % k, -w / 2, -h / 2, w / 2, h / 2, n)
    return G
def torn(G, u, z, w=.5, seed=1, n=.005):
    """Rest of a torn-off poster."""
    _mats(); r = _rng('torn', seed, round(u, 2)); h = w * 1.5
    with G.at(u, z + h / 2, 0, ('n', r.uniform(-3, 3))): pic(G, 'torn%d' % r.integers(6), -w / 2, -h / 2, w / 2, h / 2, n)
    return G
def cables(G, pts, seed=1, count=3, r=.0055, clips=.8, mat='Cable'):
    """Bundle of cables along points (u, z) on the wall, with small sags and clips. Wall plane n = .012."""
    _mats(); g = _rng('cab', seed, len(pts)); P = A(pts)
    for i in range(count):
        o = (i - (count - 1) / 2) * r * 2.6; Q = []
        for a, b in zip(P, P[1:]):
            L = np.hypot(*(b - a)); m = max(1, int(L / clips)); dn = A([-(b - a)[1], (b - a)[0]]) / max(L, 1e-6)
            for j in range(m): p, q = a + (b - a) * j / m, a + (b - a) * (j + 1) / m; s = g.uniform(.0, .035) * abs((b - a)[0]) / L; Q += [(*(p + dn * o), .012), (*((p + q) / 2 + dn * o - [0, s] + g.normal(0, .004, 2)), .016)]
        Q.append((*(P[-1] + dn * o), .012)); G.tube(Q, r * g.uniform(.8, 1.3), mat if g.random() < .75 else 'LifeWhite', 4)
    C = [(*(a + (b - a) * j / max(1, int(np.hypot(*(b - a)) / clips))), .012) for a, b in zip(P, P[1:]) for j in range(1, max(1, int(np.hypot(*(b - a)) / clips)))]
    if C: G.put(box(.03, .03, .03), 'LifeWhite', C)
    return G
def _plate(G, u, z, w, h, d, name, side, n=0.): _mats(); _slab(G, u - w / 2, z, u + w / 2, z + h, n, n + d, side); return pic(G, name, u - w / 2, z, u + w / 2, z + h, n + d + .002)
def junction_box(G, u, z, w=.24, n=0.): return _plate(G, u, z, w, w * .96, .09, 'jbox', 'LifeTape', n)
def meter_box(G, u, z, w=.55, n=0.): return _plate(G, u, z, w, w * .96, .20, 'meter', 'LifeTape', n)
def vent(G, u, z, w=.30, n=0.): _plate(G, u, z, w, w * .96, .03, 'ventface', 'LifeTape', n); G.F.name != 'world' and G.F.drip(u - w / 2, u + w / 2, z, .7, .8); return G
def intercom(G, u, z=1.25, w=.26, n=0.): return _plate(G, u, z, w, w * .96, .035, 'bell', 'LifeAlu', n)
def camera(G, u, z, n=0., turn=35):
    _mats(); G.put(box(.09, .09, .03), 'LifeWhite', (u, z, n + .015)); G.tube([(u, z, n + .02), (u, z - .03, n + .13)], .012, 'LifeWhite', 5)
    with G.at(u, z - .06, n + .17, ('z', turn)): G.put(box(.075, .075, .20, .012), 'LifeWhite', rot=('u', 14)); G.put(box(.06, .06, .01), 'LifeBlack', (0, -.026, .099), ('u', 14))
    G.tube([(u, z + .03, n + .01), (u + .02, z + .5, n + .01)], .005, 'Cable', 3); return G
def pipe_repair(G, u, z, n=.10, r=.055, seed=1):
    """Mended downpipe: new plastic sleeve, tape, wire. u, n, r = axis and radius of the pipe that is there."""
    _mats(); g = _rng('pipe', seed, round(z, 1)); L = g.uniform(.5, 1.2); c = lambda q, z0, z1, m: G.put(lathe([(q, z0), (q, z1)], 10), m, (u, 0, n)); c(r + .010, z, z + L, str(g.choice(['LifeClay', 'LifeTape', 'LifeWhite']))); c(r + .016, z - .05, z + .06, 'LifeBlack'); c(r + .016, z + L - .06, z + L + .05, 'LifeTape'); G.F.name != 'world' and G.F.drip(u - .12, u + .12, z + .1, 1.3, .8); return G
def spikes(G, u0, u1, z, n=.04):
    """Pigeon spikes on a ledge; z = top of the ledge, n = middle of the strip."""
    _mats(); [(_quad(G, [(x, z, n), (min(x + .5, u1), z, n), (min(x + .5, u1), z + .12, n + .03), (x, z + .12, n + .03)], 'spikes', both=True, px=(0, min(1, (u1 - x) / .5)))) for x in np.arange(u0, u1 - .05, .5)]; return G
def rust(G, u, z, w=.18, n=.004): _mats(); return pic(G, 'rusty', u - w / 2, z - w * 2.2, u + w / 2, z, n)
def clutter(G, u0, u1, z0=.2, z1=3., seed=1, n=0., k=1.):
    """Scatters small things over a free piece of wall or pier at street level: scrawls, poster rests, stickers, boxes, cables, vents, cameras. k = how much."""
    _mats(); r = _rng('clut', seed, G.F.name, round(u0, 1)); w, h = u1 - u0, z1 - z0; used = []
    def spot(a, b, lo, hi):
        for _ in range(12):
            if w < a + .03: return None
            u, z = r.uniform(u0 + a / 2, u1 - a / 2), r.uniform(lo, max(lo, min(hi, z1 - b)))
            if all(abs(u - x) > (a + c) / 2 or z > y + d or z + b < y for x, y, c, d in used): used.append((u, z, a, b)); return u, z
    with G.at(0, 0, n):
        A_ = w * h * k; P = lambda f: r.random() < min(1, f * A_ / 2)
        if P(.35): q = min(w * .9, .28); s = spot(q, q, .9, 1.7); s and intercom(G, s[0], s[1], q) if P(.25) else s and junction_box(G, s[0], s[1], q * .8)
        for _ in range(int(r.poisson(.55 * A_ / 2))): q = min(r.uniform(.28, .5), w * .92); s = spot(q, q * 1.5, max(z0, .8), 1.7); s and torn(G, s[0], s[1], q, int(r.integers(999)))
        for _ in range(int(r.poisson(.30 * A_ / 2))): q = min(.30, w * .8); s = spot(q, q * 1.5, max(z0, 1.), 1.6); s and poster(G, s[0], s[1], q, str(r.choice(POSTERS)), seed=int(r.integers(999)))
        for _ in range(int(r.poisson(.55 * A_ / 2))): q = min(.16, w * .5); s = spot(q, q * 1.33, max(z0, 1.), 1.75); s and poster(G, s[0], s[1], q, str(r.choice(['cursuri', 'meditatii', 'chirie', 'pisica', 'curatenie', 'anunt1', 'anunt2', 'vanzare', 'concert2'])), seed=int(r.integers(999)))
        for _ in range(int(r.poisson(1.0 * A_ / 2))): q = min(r.uniform(.35, 1.3), w * .95); s = (r.uniform(u0 + q / 2, u1 - q / 2 + 1e-6), r.uniform(max(z0, .5), max(z0, min(1.7, z1 - q / 2)))); tag(G, *s, q, int(r.integers(999)), n=.007)
        for _ in range(int(r.poisson(.9 * A_ / 2))): q = min(r.uniform(.07, .13), w * .4); s = spot(q, q, 1., 1.9); s and pic(G, 'st%d' % r.integers(1, 5), s[0] - q / 2, s[1], s[0] + q / 2, s[1] + q, .006)
        if P(.14) and h > 1.5: x = r.uniform(u0 + .04, u1 - .04); cables(G, [(x, z0), (x, z1)], int(r.integers(99)), int(r.integers(1, 4)))
        if P(.12): s = spot(.2, .2, 2.2, z1); s and camera(G, s[0], s[1] + .1, 0, r.uniform(-40, 40))
        if P(.10): s = spot(.3, .3, .3, z1); s and vent(G, s[0], s[1], .28)
    return G
#MAIN
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if a[:1] == ['props']:
        for k in (0, 1): out = T('goods_%d' % k, 'png'); subprocess.run(([K.LOCK] if os.path.exists(K.LOCK) else []) + [bpy.app.binary_path, '-b', '-t', '4', '-P', os.path.abspath(__file__), '--', 'props1', str(k), out], stdout=subprocess.DEVNULL); print(out, os.path.exists(out))
    elif a[:1] == ['props1']: _render_goods(int(a[1]), a[2])
    elif a[:1] == ['textures']:
        for n in a[1:] or ('ads',): globals()['make_' + n]()
