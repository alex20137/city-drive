"""Surfaces of the kit. Scans (CC0, Poly Haven) are brought to one brightness so that the house's own colour can be laid over them; clinker and mosaic
are drawn here with the grain of a scan. Also the curtains. <python with numpy> kit_textures.py <import/textures folder> <out folder>; needs ffmpeg."""
import sys, os, subprocess, json, math
sys.dont_write_bytecode = True
import numpy as np
from kit_build import png, noise
N = 1024
def read(p, n=N, fmt='rgb24'): b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-vf', f'scale={n}:{n}:flags=area', '-f', 'rawvideo', '-pix_fmt', fmt, '-'], capture_output=True, check=True).stdout; return np.frombuffer(b, np.uint8).reshape(n, n, 3).astype(np.float32) / 255
def lin(c): return np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92)
def srgb(c): c = np.clip(c, 0, 1); return np.where(c > .0031308, 1.055 * c ** (1 / 2.4) - .055, c * 12.92)
def height(nrm):
    """Height from a normal map (green up), by adding up the slopes in frequency space; metres are not kept, the result runs from 0 to 1."""
    v = nrm * 2 - 1; z = np.maximum(v[..., 2], .2); gx, gy = -v[..., 0] / z, v[..., 1] / z; n = gx.shape[0]; fx, fy = np.fft.fftfreq(n)[None], np.fft.fftfreq(n)[:, None]; d = (2j * np.pi * fx) ** 2 + (2j * np.pi * fy) ** 2; d[0, 0] = 1
    h = np.fft.ifft2((2j * np.pi * fx * np.fft.fft2(gx) + 2j * np.pi * fy * np.fft.fft2(gy)) / d).real; h -= h.mean(); s = np.percentile(np.abs(h), 99.5); return np.clip(h / s * .5 + .5, 0, 1)
def even(c, keep=.5, wide=24):
    """Detail only: divides by the mean, takes back large blotches (they would repeat) and part of the colour casts."""
    l = lin(c); m = l.mean((0, 1)); g = l / m; f = np.hypot(np.fft.fftfreq(N)[:, None] * N, np.fft.fftfreq(N)[None] * N); k = np.exp(-(f / (N / wide / 6)) ** 2)[..., None]; low = np.fft.ifft2(np.fft.fft2(g, axes=(0, 1)) * k, axes=(0, 1)).real; g = g / np.maximum(low, .2) * (1 + (low - 1) * keep); y = g.mean(-1, keepdims=True); return y + (g - y) * .6
def slopes(h, tile, reach):
    """Normal's side parts from a height of 'reach' metres on a picture 'tile' metres wide; green up."""
    k = reach * h.shape[0] / tile / 2; x, y = -(np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; l = np.sqrt(x * x + y * y + 1); return np.stack([x / l, y / l], -1)
def save(out, name, detail, h, rough, info, tile, normal=None, reach=.002):
    """detail: linear, 1 = the mean; stored as value 0.4 of 1 so that lighter grains survive. alpha-free: colour picture, and one picture with height and roughness."""
    png(f'{out}/kit_{name}_color.png', (srgb(detail * .4) * 255 + .5).astype(np.uint8)); png(f'{out}/kit_{name}_hr.png', (np.stack([h, np.clip(rough, 0, 1), h * 0], -1) * 255 + .5).astype(np.uint8))
    q = normal if normal is not None else slopes(h, tile, reach); png(f'{out}/kit_{name}_nr.png', (np.clip(np.concatenate([q * .5 + .5, np.clip(rough, 0, 1)[..., None]], -1), 0, 1) * 255 + .5).astype(np.uint8)); info[name] = dict(tile=tile, scale=.4); print(name, detail.std().round(3))
def tiles(nx, ny, joint, shift, seed, tone, grain, jointtone, n=N):
    r = np.random.default_rng(seed); y, x = (np.mgrid[0:n, 0:n] + .5) / n; row = (y * ny).astype(int); xs = (x * nx + shift * (row % 2)) % nx; col = xs.astype(int); fx, fy = xs - col, y * ny - row; ax, ay = np.minimum(fx, 1 - fx) / nx, np.minimum(fy, 1 - fy) / ny
    wob = noise(n, n, 1.4, 6, 200, seed) * joint * .10; d = np.minimum(ax, ay) + wob; q = np.clip((d - joint / 2) / (joint * .35), 0, 1); t = (1 + tone[0] * (r.random((ny, nx)) - .5) * 2)[row, col]; warm = (tone[1] * (r.random((ny, nx)) - .5) * 2)[row, col]
    dark = np.where(r.random((ny, nx))[row, col] < tone[2], .72, 1); c = np.stack([t * (1 + warm), t, t * (1 - warm)], -1) * dark[..., None] * grain; j = np.array(jointtone) * (1 + .08 * noise(n, n, 1, 8, 300, seed + 1))[..., None]; tilt = ((r.random((ny, nx)) - .5)[row, col] * (fx - .5) + (r.random((ny, nx)) - .5)[row, col] * (fy - .5)) * .5; rgh = (.42 + .25 * r.random((ny, nx)))[row, col] * q + .9 * (1 - q)
    return c * q[..., None] + j * (1 - q[..., None]), np.clip(q * .8 + tilt * q * .25 + .1, 0, 1), rgh, q
def main(tex, out):
    os.makedirs(out, exist_ok=True); S = f'{tex}/scans/'; info = {}; size = {k: v['size_mm'][0] / 1000 for k, v in json.load(open(S + 'scans.json')).items()}
    for name, scan, keep, tile in (('smooth', 'painted_plaster_wall', .8, None), ('coarse', 'grey_plaster_02', .35, None), ('panel', 'concrete_wall_008', 1., None), ('stone', 'granite_tile_03', 1., None), ('grime', 'dirty_concrete', .9, None), ('bare', 'rough_plaster_broken', .8, None)):
        c, nr, arm = read(S + scan + '_color.jpg'), read(S + scan + '_normal_gl.jpg'), read(S + scan + '_arm.jpg'); save(out, name, even(c, keep) if name != 'bare' else lin(c) / lin(c).mean(), height(nr), arm[..., 1], info, size[scan], nr[..., :2] * 2 - 1)
    g = even(read(S + 'grey_plaster_02_color.jpg'), .3); g = (g.mean(-1, keepdims=True) - 1) * .35 + 1
    d, h, r, q = tiles(10, 34, .0032, .5, 4, (.16, .07, .10), g, (1.05, 1.02, .98)); save(out, 'clinker', d / d.mean(), h, r, info, 2.45)
    d, h, r, q = tiles(56, 56, .0026, 0, 8, (.30, .06, .06), g ** .5, (1.15, 1.13, 1.08)); save(out, 'mosaic', d / d.mean(), h, r, info, 1.26)
    # large rain marks and blotches, metres wide, the same for whole fronts
    A, B, C = noise(N, N, 2.4, 1, 60, 21), noise(N, N, 1.7, 3, 400, 22), noise(N, N, .8, 1, 300, 23)[7]; cols = np.clip(C * .5 + .5, 0, 1)[None] * np.ones((N, 1)); run = np.clip(cols * .6 + .25 * noise(N, N, 2, 1, 40, 24), 0, 1)
    png(f'{out}/kit_weather.png', (np.stack([np.clip(A * .22 + .5, 0, 1), np.clip(B * .22 + .5, 0, 1), run], -1) * 255).astype(np.uint8)); info['weather'] = dict(tile=11., channels='blotches, fine blotches, rain threads')
    curtains(out); json.dump(info, open(f'{out}/kit_surfaces.json', 'w'), indent=1)
def curtains(out):
    """4 x 2 pictures 256 wide, 256 high with alpha, drawn just behind the glass."""
    n = 256; W = np.zeros((2 * n, 4 * n, 4)); y, x = (np.mgrid[0:n, 0:n] + .5) / n; r = np.random.default_rng(2)
    def folds(k, seed): f = noise(8, n, 1.2, k / 3, k * 2.5, seed)[3]; return np.clip(.8 + .16 * f, .3, 1)[None] * (1 - .12 * y)
    def put(i, rgb, a): W[i // 4 * n:(i // 4 + 1) * n, i % 4 * n:(i % 4 + 1) * n] = np.concatenate([np.clip(rgb, 0, 1), np.clip(a, 0, 1)[..., None]], -1)
    white, cream, ochre = np.array([.86, .85, .81]), np.array([.78, .73, .62]), np.array([.52, .36, .24])
    put(0, np.zeros((n, n, 3)), np.zeros((n, n))); s = folds(16, 1); put(1, s[..., None] * white, .62 + .3 * (s - .7) * 2)
    s = folds(20, 2); side = np.maximum(np.clip((.27 + .04 * y - x) / .012, 0, 1), np.clip((x - .73 + .04 * y) / .012, 0, 1)); put(2, s[..., None] * cream, side * .97); z = np.clip((.52 - y) / .01, 0, 1); put(3, (.9 + .02 * noise(n, n, 1, 4, 90, 3))[..., None] * white, z * .97)
    b = (y * 34) % 1; put(4, (np.where(b < .7, .92, .45) * (.93 + .1 * b))[..., None] * white, np.where(b < .8, .97, .3)); s = folds(18, 5); put(5, s[..., None] * white, np.clip((.58 - x) / .02, 0, 1) * .75); s = folds(30, 6); lace = (np.sin(x * 260) * np.sin(y * 260) > -.2) * .5 + .4; put(6, s[..., None] * white, np.clip((y - .5) / .01, 0, 1) * lace); s = folds(13, 7); put(7, s[..., None] * ochre * 1.2, np.ones((n, n)) * .98)
    W[..., :3] = srgb(W[..., :3]); png(f'{out}/kit_curtains.png', (W * 255 + .5).astype(np.uint8))
if __name__ == '__main__': main(sys.argv[1], sys.argv[2])
