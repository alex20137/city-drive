"""Made-up number plates. Column 0-1 of the picture: Romanian pattern with Q, which the register there never issues. Column 2-3: Italian pattern with I, O, Q or U, which are never issued either."""
import numpy as np, math, os
import lib as t
from lib import ss, stamp, lettering, fit_width, grain, blur
IT = ['GQ 482 KU', 'FU 317 QB', 'EO 905 XI', 'GI 140 QR', 'FQ 663 IT', 'DU 208 OV', 'GO 751 UN', 'EQ 036 IJ', 'FI 594 OC', 'GU 827 QZ', 'CQ 419 UD', 'EU 370 IW', 'FO 688 QA', 'GQ 053 OM', 'DI 946 UH', 'EQ 215 QP']
RO = ['B 47 QRA', 'B 118 QLT', 'IF 26 QDN', 'B 93 QVE', 'B 204 QMS', 'PH 15 QTR', 'B 161 QBC', 'B 72 QNP', 'CT 09 QAL', 'B 139 QXG', 'B 58 QHU', 'AG 31 QSE', 'B 226 QFK', 'IF 84 QZB', 'B 17 QJD', 'B 175 QWN']
def long(texts, land, fields, right):
    """16 plates, 2 x 8. Every group of characters stands in a fixed field and the grime is the same on all, so that the material may take each group from a different plate (import_vehicles.plate knows the gaps)."""
    H, W = 128, 512; C, Z = np.zeros((1024, 1024, 3)), np.zeros((1024, 1024)); white, ink, blue = (.66, .66, .64), (.012, .012, .013), (.004, .032, .27); Y, X = np.mgrid[0:H, 0:W] + .5
    e = np.minimum(np.minimum(X, W - X), np.minimum(Y, H - Y)); n1, n2 = grain(H, W, 3, 3), grain(H, W, 24, 4); film = np.clip(.08 + .5 * ss(.45, .8, n1) * n2 + .4 * (Y / H) ** 3 * n2, 0, .6)[..., None] * .55
    for k, s in enumerate(texts):
        a = np.ones((H, W, 3)) * white; line = ss(1.4, .4, np.abs(e - 5)); a = a * (1 - line[..., None]) + np.array(ink) * line[..., None]; z = line * .6
        for lo, hi in ((7, 50),) + (((W - 48, W - 7),) if right else ()): a[(X > lo) & (X < hi) & (Y > 7) & (Y < H - 7)] = blue
        for i in range(12): u = i * math.tau / 12; a[np.hypot(X - 28.5 - 12.5 * math.cos(u), Y - 40 - 12.5 * math.sin(u)) < 2.5] = (.62, .47, .02)
        stamp(a, lettering(land, 24), 28.5, 94, white); w = s.split(' '); groups = w if len(fields) == 3 else [w[0] + ' ' + w[1], w[2]]
        for g, (lo, hi) in zip(groups, fields):
            p = fit_width(lettering(g, 82, gap=1.05), hi - lo); stamp(a, p, (lo + hi) / 2, 64, ink); m = np.zeros((H, W, 3)); stamp(m, p, (lo + hi) / 2, 64, (1, 1, 1)); z += m[..., 0]
        a = a * (1 - film) + np.array((.15, .125, .10)) * film; y0, x0 = k // 2 * H, k % 2 * W; C[y0:y0 + H, x0:x0 + W] = a; Z[y0:y0 + H, x0:x0 + W] = blur(z, 1)
    gx, gy = (np.roll(Z, -1, 1) - np.roll(Z, 1, 1)) * .55, (np.roll(Z, -1, 0) - np.roll(Z, 1, 0)) * .55; n = np.stack([-gx, gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); return C, n * .5 + .5
def square(pairs, land):
    n = 256; C = np.zeros((2 * n, 2 * n, 3)); Y, X = np.mgrid[0:n, 0:n] + .5
    for k, (a, b) in enumerate(pairs):
        p = np.ones((n, n, 3)) * (.66, .66, .635); e = np.minimum(np.minimum(X, n - X), np.minimum(Y, n - Y)); m = ss(2, .6, np.abs(e - 7))[..., None]; p = p * (1 - m) + .012 * m; p[(X > 11) & (X < 50) & (Y > 11) & (Y < 122)] = (.004, .028, .26); stamp(p, lettering(land, 20), 31, 98, (.66, .66, .635))
        for i in range(12): u = i * math.tau / 12; p[np.hypot(X - 31 - 13 * math.cos(u), Y - 45 - 13 * math.sin(u)) < 2.6] = (.62, .47, .02)
        stamp(p, fit_width(lettering(a, 84), 180), 150, 70, (.012,) * 3); stamp(p, fit_width(lettering(b, 92), 220), 128, 184, (.012,) * 3); g = np.clip(.12 + .6 * grain(n, n, 5, 1) * grain(n, n, 40, 9) + .3 * (Y / n) ** 3, 0, .6)[..., None]; C[k // 2 * n:k // 2 * n + n, k % 2 * n:k % 2 * n + n] = p * (1 - g) + np.array((.15, .125, .10)) * g
    return C
def pictures():
    t.TMP = os.path.join(t.HERE, 'tex'); a, na = long(RO, 'RO', ((62, 288), (310, 496)), False); b, nb = long(IT, 'I', ((60, 164), (180, 320), (336, 456)), True); t.picture('veh_plates_color', np.concatenate([a, b], 1)); t.picture('veh_plates_normal', np.concatenate([na, nb], 1), True)
    ro = square((('B 47', 'QRA'), ('B 118', 'QLT'), ('B 93', 'QVE'), ('IF 26', 'QDN')), 'RO'); it = square((('EQ', '48217'), ('FU', '30964'), ('GO', '71580'), ('EI', '05633')), 'I'); t.picture('veh_plates_square', np.concatenate([ro, it], 1))
    # signs: rows of 128 px: taxi, bus line A, bus line B, plain
    S = np.zeros((512, 1024, 3)); 
    x = np.ones((128, 1024, 3)) * (.62, .50, .10); stamp(x, lettering('TAXI', 78, gap=1.3), 512, 64, (.012,) * 3); S[:128] = x
    w = np.ones((128, 1024, 3)) * (.60, .60, .58); stamp(w, lettering('TAXI', 78, gap=1.3), 512, 64, (.012,) * 3); S[384:] = w
    for r, rows in enumerate(((('52', .11), ('CENTRU', .60)), (('63', .11), ('CENTRO', .60)))):
        old = np.zeros((22, 128)); base, glow = t.dots([(rows[0][0], .115, 15, 0), (rows[1][0], .60, 13, 0)], 1.6, .20, 20); g = glow; h, w = g.shape[:2]; yi = (np.arange(128) + .5) / 128 * h; xi = (np.arange(1024) + .5) / 1024 * w; S[128 * (r + 1):128 * (r + 2)] = g[yi.astype(int)][:, xi.astype(int)]
    t.picture('veh_signs', S); n = 512; tile = lambda s, f: (lambda a: (a + np.roll(a, n // 2, 0) + np.roll(a, n // 2, 1) + np.roll(a, (n // 2, n // 2), (0, 1))) / 4)(grain(n, n, f, s, 5)); fade = lambda a: np.clip((a - a.mean()) / a.std() * .22 + .5, 0, 1); t.picture('veh_grain', np.stack([fade(tile(1, 4)), fade(tile(2, 20)), fade(tile(3, 60))], -1), True)
