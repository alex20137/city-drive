# Base surfaces: real CC0 scans of asphalt, damaged road and paving are in import/textures/scans (see its README.md). Build on them.
"""Road surface pictures, made from nothing so there is nothing to license.
python3 road_textures.py <texture folder>   (any Python with numpy; Blender's works: Blender -b -P road_textures.py -- <folder>)

road_detail_*  1 m of asphalt at 0.5 mm: stones 5 to 11 mm in dark binder. Used as a multiplier, so its colour averages mid grey.
road_wear_*    12 m of road at 6 mm: cracks, tar over old cracks, repair patches, worn and oily areas."""
import os, struct, sys, zlib
import numpy as np

OUT = sys.argv[-1]
N = 2048


def save(name, a):
    a = (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, -1)
    h, w, _ = a.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), a.reshape(h, -1)], 1).tobytes()
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(os.path.join(OUT, name + ".png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 6)) + part(b"IEND", b""))


def noise(octaves, seed, fall=.55, n=N):
    r, out, amp = np.random.default_rng(seed), np.zeros((n, n), np.float32), 1.0
    for o in octaves:
        g = r.random((o, o)).astype(np.float32)
        x = np.arange(n) * o / n
        i = x.astype(int)
        f = (x - i).astype(np.float32)
        f = f * f * (3 - 2 * f)
        j = (i + 1) % o
        top = g[np.ix_(i, i)] * (1 - f) + g[np.ix_(i, j)] * f
        low = g[np.ix_(j, i)] * (1 - f) + g[np.ix_(j, j)] * f
        out += amp * (top * (1 - f[:, None]) + low * f[:, None])
        amp *= fall
    return (out - out.min()) / (out.max() - out.min())


def cells(k, seed, px, py):
    """Distance to the nearest and second nearest point of a jittered k x k grid that repeats, and which point it was."""
    r = np.random.default_rng(seed)
    jx, jy = r.random((k, k)).astype(np.float32), r.random((k, k)).astype(np.float32)
    gx, gy = np.floor(px * k).astype(int), np.floor(py * k).astype(int)
    one = np.full(px.shape, 9, np.float32)
    two, who = one.copy(), np.zeros(px.shape, np.int32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx, cy = gx + dx, gy + dy
            wx, wy = cx % k, cy % k
            d = np.hypot(cx + jx[wy, wx] - px * k, cy + jy[wy, wx] - py * k).astype(np.float32)
            closer = d < one
            two = np.where(closer, one, np.minimum(two, d))
            who = np.where(closer, wy * k + wx, who)
            one = np.where(closer, d, one)
    return one, two, who


def normal(height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    size = np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([-dx / size * .5 + .5, -dy / size * .5 + .5, .5 / size + .5], -1)


y, x = np.mgrid[0:N, 0:N].astype(np.float32) / N
os.makedirs(OUT, exist_ok=True)

# ---- stones
wob = .0035
near, second, who = cells(112, 1, x + wob * (noise([64, 128], 2) - .5), y + wob * (noise([64, 128], 3) - .5))
pick = np.random.default_rng(4)
size, shade, deep = (pick.random(112 * 112).astype(np.float32)[who] for _ in range(3))
stone = np.clip((second - near) * (1.3 + 1.6 * size) - .10, 0, 1)
stone = np.where(deep < .22, 0, stone)  # some stones lie under the binder, and some have come out
top = np.clip(stone * 2.4, 0, 1)
grit = noise([256, 512, 1024], 5, .9)
height = top ** .5 * (.65 + .35 * size) + .22 * grit
colour = np.where(top > 0, .40 + top * (.08 + .22 * (shade - .35)), .34) + .16 * (grit - .5)
colour *= .5 / colour.mean()
warm = (np.random.default_rng(6).random(112 * 112).astype(np.float32)[who] - .5) * top
save("road_detail_color", np.stack([colour * (1 + .05 * warm), colour, colour * (1 - .06 * warm)], -1))
save("road_detail_normal", normal(height, 2.6))
save("road_detail_rough", np.stack([np.ones_like(grit), np.clip(.92 - .26 * top + .12 * (grit - .5), 0, 1), np.zeros_like(grit)], -1))

# ---- wear
bend = .05
bx, by = x + bend * (noise([5, 11, 23, 47, 95], 7, .6) - .5), y + bend * (noise([5, 11, 23, 47, 95], 8, .6) - .5)
near, second, _ = cells(5, 9, bx, by)
gap = second - near
where = noise([3, 6, 12], 10)
crack = np.clip(1 - gap / .004, 0, 1)
crack = np.clip(crack - 1 + np.clip((where - .62) * 14, 0, 1), 0, 1)  # thins out towards its ends
near, second, _ = cells(26, 11, bx, by)
web = np.clip(1 - (second - near) / .05, 0, 1) * (noise([3, 7, 14], 12) > .84)  # crocodile cracking
tar = np.clip(1.5 * np.clip((.22 - where) * 14, 0, 1) - gap / .010, 0, 1)  # cracks that were sealed
broad, mid = noise([2, 4, 8, 16], 13), noise([24, 48, 96, 192], 14, .7)
base = .155 + .075 * (broad - .5) + .045 * (mid - .5)
rough = .86 - .10 * broad + .05 * (mid - .5)
rise = .15 * mid
pick = np.random.default_rng(15)
for _ in range(5):  # repairs: straight saw cuts filled with darker, smoother asphalt
    cx, cy, a, b = *pick.random(2), .05 + .11 * pick.random(), .04 + .06 * pick.random()
    px, py = np.abs((x - cx + .5) % 1 - .5), np.abs((y - cy + .5) % 1 - .5)
    edge = np.maximum(px - a, py - b) + .0012 * (mid - .5)
    inside, seam = edge < 0, np.clip(1 - np.abs(edge) / .0035, 0, 1)
    tone = .82 + .30 * pick.random()
    base = np.where(inside, base * tone, base) * (1 - .25 * seam)
    rise = np.where(inside, rise + .25, rise)
    rough = np.where(seam > .3, .45, rough)
    crack, web = crack * ~inside, web * ~inside
oil = np.clip((noise([9, 18, 36], 16) - .80) * 8, 0, 1)
base = base * (1 - .30 * oil) * (1 - .75 * crack) * (1 - .55 * web)
base = base * (1 - tar) + .10 * tar
rough = np.clip(rough * (1 - .22 * oil) * (1 - tar) + .42 * tar, 0, 1)
rise = rise - 1.4 * crack - .9 * web + .5 * tar
linear = base[..., None] * np.array([.97, 1, 1.04], np.float32)
save("road_wear_color", np.where(linear < .0031308, linear * 12.92, 1.055 * np.maximum(linear, 1e-6) ** (1 / 2.4) - .055))
save("road_wear_normal", normal(rise, 1.6))
save("road_wear_rough", np.stack([np.ones_like(rough), rough, np.zeros_like(rough)], -1))
print("mean linear colour of the road", round(float(base.mean()), 3))
