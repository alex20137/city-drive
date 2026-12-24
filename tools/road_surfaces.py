"""Pictures for Content/Python/road_look.py, made from nothing, so there is nothing to license (the asphalt and the pavers themselves are CC0 scans in import/textures/scans).
/Applications/Blender.app/Contents/Resources/4.3/python/bin/python3.11 road_surfaces.py <texture folder>   (any Python with numpy; about a minute)

ground_noise   64 m, four soft noises that have nothing to do with each other: where things are, how strong, and how far a line wanders
ground_marks   16 m of road: R cracks sealed with bitumen, G open and crazed cracks, B drips, stains and trodden gum, A dark tyre marks in curves
setts_*        3.2 m of stone blocks laid in courses across the street (v runs along it); alpha of the colour: a number per stone
kerb_long_*    4 m of kerb in stones of 1 m; v = 0 to .47 up the face, then over the top"""
import os, struct, sys, zlib
import numpy as np

OUT = sys.argv[-1]
F = np.float32


def save(name, a):
    a = (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
    h, w, c = a.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), a.reshape(h, -1)], 1).tobytes()
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(os.path.join(OUT, name + ".png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, {3: 2, 4: 6}[c], 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 6)) + part(b"IEND", b""))


def noise(octaves, seed, fall=.55, h=2048, w=None, across=1):
    """Soft noise that repeats; `across`: so many times as many cells along x as along y."""
    w = w or h
    r, out, amp = np.random.default_rng(seed), np.zeros((h, w), F), 1.0
    for o in octaves:
        g = r.random((o, int(o * across))).astype(F)
        def axis(n, k):
            x = np.arange(n) * k / n
            i = x.astype(int)
            f = (x - i).astype(F)
            return i, (i + 1) % k, f * f * (3 - 2 * f)
        i, j, f = axis(h, o)
        k, l, e = axis(w, g.shape[1])
        out += amp * ((g[np.ix_(i, k)] * (1 - e) + g[np.ix_(i, l)] * e) * (1 - f[:, None]) + (g[np.ix_(j, k)] * (1 - e) + g[np.ix_(j, l)] * e) * f[:, None])
        amp *= fall
    return (out - out.min()) / (out.max() - out.min())


def cells(k, seed, px, py):
    """Distance to the nearest and second nearest point of a jittered k x k grid that repeats."""
    r = np.random.default_rng(seed)
    jx, jy = r.random((k, k)).astype(F), r.random((k, k)).astype(F)
    gx, gy = np.floor(px * k).astype(int), np.floor(py * k).astype(int)
    one = np.full(px.shape, 9, F)
    two = one.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx, cy = gx + dx, gy + dy
            d = np.hypot(cx + jx[cy % k, cx % k] - px * k, cy + jy[cy % k, cx % k] - py * k).astype(F)
            two = np.where(d < one, one, np.minimum(two, d))
            one = np.minimum(one, d)
    return one, two


def normal(height, dx, dy):
    """height in metres, dx and dy metres per pixel; green looks down the picture, as Unreal wants it."""
    a = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * dx)
    b = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * dy)
    s = np.sqrt(a * a + b * b + 1)
    return np.stack([-a / s * .5 + .5, -b / s * .5 + .5, .5 / s + .5], -1)


def srgb(l):
    return np.where(l < .0031308, l * 12.92, 1.055 * np.maximum(l, 1e-6) ** (1 / 2.4) - .055)


def even(a):   # the same share of every value, so that a threshold means a share of the ground
    r = np.empty(a.size, F)
    r[np.argsort(a, None)] = np.linspace(0, 1, a.size, dtype=F)
    return r.reshape(a.shape)


# ---- soft noises
save("ground_noise", np.stack([even(noise([4, 8, 16, 32], 1, .5, 512)), even(noise([11, 23, 47], 2, .5, 512)), even(noise([64, 128, 256], 3, .7, 512)), even(noise([5, 9, 18], 4, .45, 512))], -1))

# ---- marks, 16 m
N, SIZE = 2048, 16.0
y, x = np.mgrid[0:N, 0:N].astype(F) / N
r = np.random.default_rng(21)


def curves(list_of_paths):
    """Distance in metres to the nearest of these lines (points in metres, 2 cm apart), and how far along it is, 0 to 1."""
    far, along, reach = np.full((N, N), 9, F), np.zeros((N, N), F), 40
    for path in list_of_paths:
        for q, (a, b) in enumerate(path):
            i, j = int(b / SIZE * N), int(a / SIZE * N)
            rows, cols = np.arange(i - reach, i + reach), np.arange(j - reach, j + reach)
            d = np.hypot((cols[None] + .5) * SIZE / N - a, (rows[:, None] + .5) * SIZE / N - b).astype(F)
            at = np.ix_(rows % N, cols % N)
            closer = d < far[at]
            far[at] = np.where(closer, d, far[at])
            along[at] = np.where(closer, q / len(path), along[at])
    return far, along


def wander(length, turn):
    a, spot, line = r.random() * 6.28, r.random(2) * SIZE, []
    bend = 0
    for _ in range(int(length / .02)):
        bend = bend * .99 + r.normal() * turn
        a += bend * .02
        spot = spot + .02 * np.array([np.cos(a), np.sin(a)])
        line.append(spot.copy())
    return line


mid, fine = noise([24, 48, 96, 192], 22, .7), noise([256, 512], 23, .8)
far, along = curves([wander(3 + 7 * r.random(), .07) for _ in range(8)])
wide = .022 + .022 * mid + .012 * (fine - .5)
sealed = np.clip((wide - far) / .008, 0, 1) * np.clip(along * 12, 0, 1) * np.clip((1 - along) * 12, 0, 1)
bend = .05
bx, by = x + bend * (noise([5, 11, 23, 47, 95, 190], 24, .62) - .5), y + bend * (noise([5, 11, 23, 47, 95, 190], 25, .62) - .5)
near, second = cells(5, 26, bx, by)
where = even(noise([3, 6, 12], 27))
crack = np.clip(1.25 - (second - near) / .0045, 0, 1) * np.clip((where - .55) * 8, 0, 1)
near, second = cells(44, 28, bx, by)
crazed = np.clip(1.2 - (second - near) / .075, 0, 1) * np.clip((even(noise([5, 11, 23], 29)) - .90) * 22, 0, 1)
drops = np.zeros((N, N), F)
for _ in range(520):   # drips, gum, tar spots
    a, b, big = r.random() * N, r.random() * N, (.012 + .05 * r.random() ** 4) / SIZE * N
    k = int(big * 3 + 3)
    rows, cols = np.arange(int(b) - k, int(b) + k), np.arange(int(a) - k, int(a) + k)
    d = np.hypot(cols[None] - a, (rows[:, None] - b) * (.7 + .6 * r.random()))
    at = np.ix_(rows % N, cols % N)
    drops[at] = np.maximum(drops[at], np.clip((big - d) / 2 + .5, 0, 1) * (.35 + .65 * r.random()))
stain = np.clip((even(noise([9, 18, 36, 72], 30)) - .86) * 6, 0, 1) * (.6 + .4 * mid)
arcs = []
for _ in range(4):
    c, big, from_, long = r.random(2) * SIZE, 7 + 8 * r.random(), r.random() * 6.28, 5 + 5 * r.random()
    for w in (0, 1.5):
        arcs.append([c + (big + w) * np.array([np.cos(from_ + s / big), np.sin(from_ + s / big)]) for s in np.arange(0, long, .02)])
far, along = curves([[q % SIZE for q in p] for p in arcs])
tyre = np.clip((.085 - far) / .05, 0, 1) * np.clip(np.sin(along * 3.14), 0, 1) * (.35 + .65 * mid)
save("ground_marks", np.stack([sealed, np.maximum(crack, .8 * crazed), np.maximum(drops, .7 * stain), tyre], -1))

# ---- stone blocks, 3.2 m
SIZE, ROWS = 3.2, 12
y, x = np.mgrid[0:N, 0:N].astype(F) / N * SIZE
r = np.random.default_rng(41)
wob = lambda s, a: a * (noise([16, 32, 64, 128], s, .6) - .5)
px, py = x + wob(42, .022), y + wob(43, .022)
edges = np.arange(ROWS + 1) * SIZE / ROWS + np.concatenate([[0], r.uniform(-.018, .018, ROWS - 1), [0]])
course = np.clip(np.searchsorted(edges, py % SIZE, "right") - 1, 0, ROWS - 1)
up, tall = (py % SIZE) - edges[course], (edges[1:] - edges[:-1])[course]
side, wide, stone = np.zeros_like(x), np.ones_like(x), np.zeros(x.shape, int)
count = 0
for c in range(ROWS):
    n = r.integers(6, 9)
    w = r.uniform(.7, 1.3, n)
    cuts = np.concatenate([[0], np.cumsum(w) / w.sum()]) * SIZE
    here = course == c
    q = (px[here] + r.random() * SIZE) % SIZE
    i = np.clip(np.searchsorted(cuts, q, "right") - 1, 0, n - 1)
    side[here], wide[here], stone[here] = q - cuts[i], (cuts[1:] - cuts[:-1])[i], count + i
    count += n
own = lambda a, b: r.uniform(a, b, count).astype(F)[stone]
dx, dy = np.minimum(side, wide - side), np.minimum(up, tall - up)
R = .035   # rounded corners
edge = R - np.hypot(np.maximum(R - dx, 0), np.maximum(R - dy, 0))
edge = np.where((dx < R) & (dy < R), edge, np.minimum(dx, dy))
grain, chip = noise([256, 512, 1024], 44, .85), noise([48, 96, 192, 384], 45, .65)
edge = edge - .006 - .012 * np.clip(chip - .62, 0, 1) * 2.6   # half the joint, and what has broken off
top = np.clip(edge / .016, 0, 1)
top = top * top * (3 - 2 * top)
tilt = own(-.012, .012) * (side / wide - .5) + own(-.012, .012) * (up / tall - .5)
crown = .004 * (1 - (2 * side / wide - 1) ** 2) * (1 - (2 * up / tall - 1) ** 2)
height = top * (.012 + own(-.0025, .0025) + tilt + crown + .0012 * (chip - .5)) + .0005 * grain
shade = own(.80, 1.20) * (1 + .24 * (chip - .5) + .22 * (grain - .5)) * (.90 + .10 * np.clip(edge / .05, 0, 1))
warm = own(-1, 1)
face = .185 * shade[..., None] * np.stack([1.05 + .035 * warm, np.ones_like(warm), .93 - .05 * warm], -1)
dirt = (.055 + .05 * noise([12, 24, 48], 46) + .03 * (grain - .5))[..., None] * np.array([1.08, 1, .86], F)
save("setts_color", np.concatenate([srgb(dirt * (1 - top[..., None]) + face * top[..., None]), own(0, 1)[..., None]], -1))
save("setts_normal", normal(height, SIZE / N, SIZE / N))
save("setts_mask", np.stack([top, np.clip(.62 + own(-.07, .07) + .16 * (grain - .5) + .30 * (1 - top), 0, 1), np.clip(.45 + .55 * np.clip(edge / .03 + .4, 0, 1), 0, 1)], -1))

# ---- kerb, 4 m of 1 m stones; .305 m over the face and the top
W, H = 2048, 256
y, x = np.mgrid[0:H, 0:W].astype(F)
x, v = x / W * 4, 1 - y / H   # the picture's lower edge is v = 0 in the model, its upper edge v = 1; Unreal counts from the top, see road_look.py
r = np.random.default_rng(61)
mid, grain = noise([4, 8, 16, 32], 62, .6, H, W, 8), noise([32, 64, 128], 63, .85, H, W, 8)
which = np.floor(x).astype(int) % 4
joint = np.minimum(x % 1, 1 - x % 1) + .010 * (mid - .5)
arris = np.abs(v - .47) * .305
broken = np.clip((mid - .66) * 9, 0, 1) * np.clip(1 - arris / .035, 0, 1)
gap = np.clip(1.4 - joint / .006, 0, 1)
shade = r.uniform(.84, 1.14, 4).astype(F)[which] * (1 + .22 * (mid - .5) + .30 * (grain - .5))
grime = np.clip(1 - v / .30, 0, 1) ** 1.3 * (.55 + .45 * mid)
scuff = np.clip((noise([3, 6, 12, 24], 64, .6, H, W, 3) - .60) * 6, 0, 1) * np.exp(-((v - .30) / .12) ** 2)
c = .225 * shade * (1 - .48 * grime) * (1 - .45 * scuff) * (1 + .28 * broken) * (1 - .70 * gap)
save("kerb_long_color", np.concatenate([srgb(c[..., None] * np.array([1.05, 1, .92], F)), np.clip(.80 - .12 * scuff + .1 * gap, 0, 1)[..., None]], -1))
height = -.008 * broken - .010 * gap + .0010 * grain + .002 * mid - .010 * np.clip(1 - arris / .012, 0, 1) ** 2 + r.uniform(-.003, .003, 4).astype(F)[which]
save("kerb_long_normal", normal(height, 4 / W, .305 / H))
print("mean linear: setts %.3f, kerb %.3f; share of road under seals %.4f, cracks %.4f" % (float((dirt * (1 - top[..., None]) + face * top[..., None]).mean()), float(c.mean()), float(sealed.mean()), float(np.maximum(crack, crazed).mean())))
