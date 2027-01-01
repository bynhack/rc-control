"""Turns the scanned surfaces of assets/textures (Poly Haven, CC0) into the sheets the scene uses.

tex/ph_NAME.jpg    colour
tex/ph_NAME_n.png  red and green: slope of the surface, blue: roughness
tex/ph.json        mean colour of each, so that a material can say how bright it should be

Run: ../.venv/bin/python photos.py          (stone: only the masonry and the rock stickers of the tracks;
                                          print: the stickers for the printer, stickers/)"""
import json
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
T = lambda *p: os.path.join(HERE, "tex", *p)
N = 2048
lin = lambda x: np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
srgb = lambda x: np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - 0.055)
blur = lambda a, s: gaussian_filter(a, (s, s, 0) if a.ndim == 3 else s, mode="wrap")
rng = np.random.default_rng(3)
mean = {}


def load(name, k):
    f = os.path.join(HERE, "assets", "textures", name, k + ".jpg")
    if not os.path.exists(f):
        return None
    im = Image.open(f)
    if k in ("Rough", "Displacement"):
        a = np.asarray(im).astype(np.float32)
        a = a / (65535 if a.max() > 255 else 255)
        return a if a.ndim == 2 else a[..., 0]
    return np.asarray(im.convert("RGB").resize((N, N), Image.LANCZOS)).astype(np.float32) / 255


def save(name, rgb, nor, rough, n=N):
    """rgb linear, nor (h, w, 3) 0..1, rough 0..1."""
    mean[name] = [round(float(v), 4) for v in rgb.reshape(-1, 3).mean(0)]
    Image.fromarray((np.clip(srgb(rgb), 0, 1) * 255).round().astype("uint8")).resize((n, n), Image.LANCZOS).save(T(f"ph_{name}.jpg"), quality=91)
    a = np.dstack([nor[..., 0], nor[..., 1], rough])
    Image.fromarray((np.clip(a, 0, 1) * 255).round().astype("uint8")).resize((n, n), Image.LANCZOS).save(T(f"ph_{name}_n.png"))


def slope(h, k):
    """Height -> tangent normal, 0..1."""
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.dstack([-dx, dy, np.ones_like(h)])
    return n / np.linalg.norm(n, axis=2)[..., None] * 0.5 + 0.5


def noise(lo, hi, p=1.0, n=N):
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(n, 1 / n), np.fft.fftfreq(n, 1 / n)))
    x = np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * np.where((f >= lo) & (f <= hi), 1 / np.maximum(f, 1) ** p, 0)).real
    return (x / x.std()).astype(np.float32)


def photo(name, out, flat=0.75, contrast=1.0, sat=1.0):
    """flat: how much of the broad light and dark is taken out, so that the repeat doesn't show."""
    c, n, r = lin(load(name, "Diffuse")), load(name, "nor_gl"), load(name, "Rough")
    m = c.mean((0, 1))
    c = c / (blur(c, 200) / m) ** flat
    c = m * (c / m).clip(0.02) ** contrast
    g = c.mean(2, keepdims=True)
    save(out, g + (c - g) * sat, n, r if r is not None else np.full((N, N), .8, np.float32))
    return c, n, r


if __name__ == "__main__" and not {"scans", "stone", "print"} & set(__import__("sys").argv):
    photo("concrete_floor_worn_001", "floor", 0.55, 0.9)
    photo("concrete_wall_008", "wall", 0.5)
    photo("concrete_wall_006", "cast", 0.6)
    photo("clean_asphalt", "street", 0.7)
    photo("asphalt_track", "asphalt", 0.8, 1.1)
    photo("leafy_grass", "grass", 0.8)
    photo("forest_ground_04", "ground", 0.8)
    photo("rock_face_03", "rock", 0.6)
    photo("pine_bark", "bark", 0.5)
    photo("sakura_bark", "bark2", 0.5)
    photo("plywood", "wood", 0.6)
    photo("fabric_leather_02", "leather", 0.9)
    photo("metal_plate_02", "metal", 0.6, 0.8)
    photo("rubber_tiles", "rubber", 0.8)
    # painted barriers: chips down to the concrete, black streaks where tyres rubbed along, dust
    c, n, r = lin(load("concrete_wall_006", "Diffuse")), load("concrete_wall_006", "nor_gl"), load("concrete_wall_006", "Rough")
    h = c.mean(2)
    h = (h - blur(h, 60)) / h.std()
    chip = np.clip((h * -0.55 + 0.8 * noise(6, 60, 0.8) + 0.5 * noise(60, 400, 0.4) - 2.35) * 3, 0, 1)
    rub = np.zeros((N, N), np.float32)
    for _ in range(70):
        y, x, L, w, a = rng.integers(N), rng.integers(N), int(rng.uniform(200, 1500)), rng.uniform(1.5, 9), rng.uniform(.15, .7)
        t = np.arange(L)
        yy = (np.arange(-30, 31) + y) % N
        p = np.exp(-((np.arange(-30, 31)[:, None] - 5 * np.sin(t / L * 3 + x)) / w) ** 2) * np.sin(np.pi * t / L) ** 0.5 * a
        rub[np.ix_(yy, (t + x) % N)] = np.maximum(rub[np.ix_(yy, (t + x) % N)], p)
    rub *= np.clip(0.75 + 0.5 * noise(20, 500, 0.5), 0, 1)
    dust = np.clip(0.5 + 0.22 * noise(1, 12, 1.2), 0, 1)
    base = np.ones((N, N, 3), np.float32) * (0.90 - 0.10 * dust + 0.02 * noise(100, 700, 0.2))[..., None]
    base *= np.array([1, 1 - 0.0, 1.0]) * (1 - np.array([0.0, 0.03, 0.09]) * dust[..., None])
    base = base * (1 - rub[..., None]) + 0.05 * rub[..., None]
    base = base * (1 - chip[..., None]) + 0.40 * np.array([1, .96, .9]) * chip[..., None]
    lump = slope(0.35 * h + 2.0 * blur(chip, 1.0) * -1 + 0.6 * noise(150, 700, 0.3), 0.16)
    save("paint", base, lump, np.clip(0.42 + 0.35 * chip + 0.25 * rub + 0.12 * dust, 0, 1))
    # powder-coated steel: fine orange peel, handling marks along the edges of nothing in particular
    sc = np.zeros((N, N), np.float32)
    im = Image.new("L", (N, N))
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    for _ in range(260):
        x, y, a, L = *rng.uniform(0, N, 2), rng.uniform(0, 3.14), rng.exponential(70)
        d.line((x, y, x + L * np.cos(a), y + L * np.sin(a)), fill=int(rng.uniform(40, 170)), width=1)
    sc = np.asarray(im).astype(np.float32) / 255
    d1 = np.clip(0.5 + 0.25 * noise(1, 10, 1.1), 0, 1)
    peel = noise(150, 420, 0.2)
    save("coat", (0.93 + 0.05 * d1 + 0.35 * sc + 0.015 * peel)[..., None] * np.ones(3), slope(peel, 0.045), np.clip(0.40 + 0.22 * d1 + 0.05 * noise(30, 300, .5) - 0.1 * sc, 0, 1), 1024)
    # brushed and satin metal
    x = rng.normal(size=(N, N)).astype(np.float32)
    b = gaussian_filter(x, (0.5, 60), mode="wrap")
    b /= b.std()
    save("brushed", (0.92 + 0.035 * b + 0.03 * noise(1, 8, 1.2))[..., None] * np.ones(3), slope(b, 0.05), np.clip(0.30 + 0.04 * b + 0.015 * noise(1, 14, 1), 0.08, 1), 1024)
    # galvanised sheet: crystals
    from scipy.spatial import cKDTree
    p = rng.uniform(0, 1024, (900, 2))
    q = np.concatenate([p + (i * 1024, j * 1024) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    v = rng.uniform(0, 1, 900)
    yy, xx = np.mgrid[0:1024, 0:1024]
    _, k = cKDTree(q).query(np.c_[xx.ravel(), yy.ravel()])
    g = v[k % 900].reshape(1024, 1024).astype(np.float32)
    g = np.asarray(Image.fromarray(g).resize((N, N), Image.BICUBIC))
    save("zinc", (0.82 + 0.22 * g + 0.02 * noise(100, 500, .2))[..., None] * np.array([1, 1.01, 1.03]), slope(g, 0.25), 0.36 + 0.20 * g, 1024)
    json.dump(mean, open(T("ph.json"), "w"), indent=1)
    print(mean)


def masonry():
    """tex/ph_ashlar: courses of cut sandstone, 420 x 420 mm, twelve courses of 35 mm. Every block is another piece of the scanned rock."""
    r = np.random.default_rng(21)
    c, nr = lin(load("rock_face_03", "Diffuse")), load("rock_face_03", "nor_gl")
    g = c.mean(2)
    g = g / blur(g, 90)
    tint = c / c.mean(2, keepdims=True)
    tint = tint / tint.mean((0, 1))
    rows, mm = 12, N / 420
    hue = np.array([(0.42, 0.285, 0.155), (0.47, 0.335, 0.195), (0.36, 0.235, 0.125), (0.45, 0.30, 0.175), (0.40, 0.255, 0.150), (0.34, 0.245, 0.155), (0.50, 0.37, 0.235)])
    out, hgt, nor = np.zeros((N, N, 3), np.float32), np.zeros((N, N), np.float32), np.full((N, N, 3), 0.5, np.float32)
    mask = np.zeros((N, N), np.float32)
    wob = [noise(6, 60, 0.9) * 0.45 * mm, noise(6, 60, 0.9) * 0.45 * mm]  # edges are not ruler-straight
    y0 = 0
    for q in range(rows):
        y1 = round(N * (q + 1) / rows)
        w = r.uniform(42, 92, 40)
        w = w[:int(np.searchsorted(np.cumsum(w), 420 - 30)) + 1]
        x = np.round(np.r_[0, np.cumsum(w)] / w.sum() * N).astype(int)
        shift = int(r.integers(N))
        for a, b in zip(x[:-1], x[1:]):
            h, n = y1 - y0, b - a
            u, v = int(r.integers(N - h)), int(r.integers(N - n))
            f = 1 if r.random() < .5 else -1
            p, t, e = g[u:u + h, v:v + n][:, ::f], tint[u:u + h, v:v + n][:, ::f], nr[u:u + h, v:v + n][:, ::f].copy()
            if f < 0:
                e[..., 0] = 1 - e[..., 0]
            X = (np.arange(a, b) + shift) % N
            I = np.ix_(np.arange(y0, y1), X)
            yy, xx = np.mgrid[0:h, 0:n].astype(np.float32)
            xx, yy = xx + wob[0][I], yy + wob[1][I]
            d = np.minimum(np.minimum(xx, n - 1 - xx), np.minimum(yy, h - 1 - yy)) - 1.0 * mm
            corner = np.hypot(np.maximum(4 * mm - np.minimum(xx, n - 1 - xx), 0), np.maximum(4 * mm - np.minimum(yy, h - 1 - yy), 0))
            d = np.minimum(d, 4 * mm - corner - 0.6 * mm)
            on = np.clip(d / (0.35 * mm) + 0.5, 0, 1)
            col = hue[r.integers(len(hue))] * r.uniform(0.80, 1.16)
            out[I] = col * (p ** 0.85)[..., None] * (1 + 0.55 * (t - 1))
            hgt[I] = on * (1 - np.exp(-np.maximum(d, 0) / (1.6 * mm))) * mm * r.uniform(1.5, 2.3) + on * (p - 1) * mm * 1.1
            nor[I], mask[I] = e, on
        y0 = y1
    mortar = np.array([0.50, 0.44, 0.35]) * (0.80 + 0.10 * noise(30, 600, 0.4) + 0.06 * noise(2, 14, 1))[..., None]
    rgb = mortar * (1 - mask[..., None]) + out * mask[..., None]
    # what the page cannot compute from the relief: light from above on the edges, dirt in the joints, rain marks
    s_ = blur(hgt, 0.35 * mm)
    lit = np.clip((np.roll(s_, -int(0.8 * mm), 0) - np.roll(s_, int(0.8 * mm), 0)) / mm, -1.4, 1.4)
    deep = np.clip((blur(hgt, 1.6 * mm) - hgt) / mm, 0, 1.5)
    rain = np.clip(gaussian_filter(rng.normal(size=(N, N)).astype(np.float32), (160, 5), mode="wrap") / 0.010, -2.5, 2.5)
    grime = np.clip(0.5 + 0.28 * noise(1, 9, 1.2), 0, 1)
    rgb = rgb * (1 + 0.20 * lit - 0.34 * deep)[..., None] * (1 - 0.055 * np.clip(rain, 0, 3))[..., None] * (1 - 0.20 * grime[..., None] * np.array([0.8, 1.0, 1.1]))
    n1 = slope(blur(hgt, 1.2), 0.9)
    both = np.dstack([(n1[..., :2] - 0.5) + (nor[..., :2] - 0.5) * 0.7 * mask[..., None] + 0.5, n1[..., 2:]])
    save("ashlar", np.clip(rgb, 0.004, 1), both, np.clip(0.84 + 0.05 * noise(40, 500, .4) - 0.05 * mask, 0, 1))


def print_rock():
    """The rock of the stickers, 420 x 420 mm, linear: the piece of photo, the size and the grey of the first piers of the page, which the
    client picked - the leaning blue-black crack with the pale patch. A sticker is flat, so the light and shade of the rock is printed."""
    c, n, h = lin(load("rock_face_03", "Diffuse")), load("rock_face_03", "nor_gl"), load("rock_face_03", "Displacement")
    m = c.mean((0, 1))
    c = c / (blur(c, 200) / m) ** 0.6
    deep = np.clip((blur(h, 14) - h) / h.std(), -0.5, 1.5)
    c = c / m * np.clip(1 + 0.45 * (n[..., 1] - 0.5) * 2 - 0.10 * deep, 0.5, 1.5)[..., None]
    c = c / c.mean((0, 1)) * np.array([0.25, 0.235, 0.21])
    return np.roll(c, N - round(0.9405 * N), 0).astype(np.float32)  # its lowest line is 20 mm below the turf


def join_(a, b):
    """Two pictures of the same place, one over the other: a runs over into b along the line where they differ least."""
    h, o = a.shape[:2]
    e = blur(np.abs(a - b).mean(2), 2) + 1e-3
    cost = e.copy()
    for y in range(1, h):
        p = np.pad(cost[y - 1], 1, constant_values=1e9)
        cost[y] += np.minimum(np.minimum(p[:-2], p[1:-1]), p[2:])
    x = np.zeros(h, int)
    x[-1] = 20 + int(np.argmin(cost[-1, 20:-20]))
    for y in range(h - 2, -1, -1):
        q = np.arange(max(x[y + 1] - 1, 12), min(x[y + 1] + 2, o - 12))
        x[y] = q[np.argmin(cost[y, q])]
    k = np.clip((np.arange(o)[None] - x[:, None]) / 8 + 0.5, 0, 1)[..., None]
    return a * (1 - k) + b * k


def stickers():
    """Pixels as sharp as the photo, and pixels per mm. Pier: once round it (200 mm, so 628.3 mm round), square.
    Wall: 1680 x 420 mm, runs on for ever without showing the same crack every 420 mm."""
    c, mm = print_rock(), N / 420
    o = round(80 * mm)
    W = round(628.32 * mm)
    f = c[np.ix_((np.arange(W) - W) % N, (np.arange(W + o) + N // 2) % N)]
    pier = np.concatenate([join_(f[:, W:], f[:, :o]), f[:, o:W]], 1)
    L = 4 * N
    cuts = [0, 0.27, 0.49, 0.77, 1]
    piece = [(0.5, 0, 1), (0.15, 0.42, -1), (0.35, 0.68, 1), (0.6, 0.2, -1)]  # from where in the photo, how far up, mirrored
    P = []
    for a, b, (dx, dy, f) in zip(cuts[:-1], cuts[1:], piece):
        w = round((b - a) * L) + o
        P.append(np.roll(c, round(dy * N), 0)[:, (f * np.arange(w) + round(dx * N)) % N])
    wall = np.concatenate([np.concatenate([join_(P[q - 1][:, -o:], P[q][:, :o]), P[q][:, o:-o]], 1) for q in range(4)], 1)
    return pier, wall, mm


bytes_ = lambda a: Image.fromarray((np.clip(srgb(a), 0, 1) * 255).round().astype("uint8"))


def sticker_sheets():
    """tex/ph_pier.jpg and tex/ph_rockwall.jpg for the scene."""
    pier, wall, _ = stickers()
    bytes_(pier).resize((N, N), Image.LANCZOS).save(T("ph_pier.jpg"), quality=92)
    bytes_(wall).resize((4096, 1024), Image.LANCZOS).save(T("ph_rockwall.jpg"), quality=92)


BLEED, LAP, TALL = 3, 10, 300  # mm


def sticker_files():
    """stickers/: the same for the printer, at full size. Foot of the pier or wall = 3 mm above the lower edge; the right end runs on
    10 mm into the beginning, to be stuck over it."""
    os.makedirs(os.path.join(HERE, "stickers"), exist_ok=True)
    icc = open("/System/Library/ColorSync/Profiles/sRGB Profile.icc", "rb").read()
    pier, wall, mm = stickers()
    for a, name in ((pier, "柱子贴纸_628x300mm"), (wall, "墙面贴纸_1680x300mm")):
        h, w = a.shape[:2]
        cols = np.arange(-round(BLEED * mm), w + round((LAP + BLEED) * mm)) % w
        rows = np.arange(h - round((20 + TALL + BLEED) * mm), h - round((20 - BLEED) * mm))
        im = bytes_(a[np.ix_(rows, cols)])
        f = os.path.join(HERE, "stickers", name)
        im.save(f + ".tif", compression="tiff_lzw", dpi=(mm * 25.4,) * 2, icc_profile=icc)
        im.save(f + ".pdf", resolution=mm * 25.4, quality=96)
        print(name, im.size, [round(v / mm, 1) for v in im.size], "mm", round(mm * 25.4), "dpi")


if __name__ == "__main__" and "print" in __import__("sys").argv:
    sticker_files()


if __name__ == "__main__" and not {"scans", "print"} & set(__import__("sys").argv):
    if "stone" in __import__("sys").argv:
        mean = json.load(open(T("ph.json")))
    masonry()
    sticker_sheets()
    json.dump(mean, open(T("ph.json"), "w"), indent=1)


def scan_sheets():
    """build/scan_*.npz from scans.py -> tex/scan.jpg, scan_n.png, scan_m.png, scanleaf.png, scanleaf_n.png"""
    for f, name in (("scan_solid", "scan"), ("scan_leaf", "scanleaf")):
        z = np.load(os.path.join(HERE, "build", f + ".npz"))
        c, n, m = (z[k].astype(np.float32).clip(0, 1) for k in "cnm")
        u8 = lambda a: (a * 255).round().astype("uint8")
        if name == "scan":
            Image.fromarray(u8(c[..., :3])).save(T("scan.jpg"), quality=92)
            Image.fromarray(u8(m)).resize((m.shape[1] // 4, m.shape[0] // 4), Image.LANCZOS).save(T("scan_m.png"))
        else:  # leaf colour spreads into the empty parts, so that no rim shows at a distance
            a = c[..., 3]
            w = (a > 0.5).astype(np.float32)
            rgb = c[..., :3] * w[..., None]
            for s in (3, 12, 48):
                b, k = gaussian_filter(rgb, (s, s, 0)), gaussian_filter(w, s)[..., None]
                rgb = np.where(w[..., None] > 0, rgb, np.where(k > 1e-3, b / np.maximum(k, 1e-3), 0))
                w = np.maximum(w, (k[..., 0] > 1e-3).astype(np.float32))
            Image.fromarray(u8(np.dstack([rgb.clip(0, 1), a]))).save(T("scanleaf.png"))
        Image.fromarray(u8(n)).save(T(name + "_n.png"))


if __name__ == "__main__" and "scans" in __import__("sys").argv:
    scan_sheets()
