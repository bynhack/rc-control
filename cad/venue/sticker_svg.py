"""stickers/*.tif -> two SVGs each, at full size (viewBox in mm).

*_矢量.svg  nothing but filled shapes: the photo in 16 to 20 flat tones, each tone lying on the darker ones, so there are no gaps
*_照片.svg  the photo itself, embedded
Both carry the cutting line as an own layer, id CutContour. The lower edge of the sticker is the ground.

Run: ../.venv/bin/python sticker_svg.py      (after photos.py print)"""
import base64
import io
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from contourpy import FillType, contour_generator
from PIL import Image
from scipy.cluster.vq import kmeans2, vq
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(HERE, "stickers", n)
MM = 2048 / 420  # pixels per mm of the sheets
BLEED = 3
UNIT = 20  # steps per mm in the paths
MOST = 9.5e6  # bytes: many programs refuse an SVG over 10 MB
HOW = {"柱子贴纸_628x300mm": (20, 1.5, 16, 4), "墙面贴纸_1680x300mm": (15, 2.5, 50, 6)}  # tones, softness in px, smallest shape in px², every which point


def head(w, h, title):
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w:.2f}mm" height="{h:.2f}mm" viewBox="0 0 {w:.2f} {h:.2f}">\n<title>{title}</title>\n')


def cut(w, h):
    return (f'<g id="CutContour" fill="none" stroke="#ff00ff" stroke-width="0.1"><rect x="{BLEED}" y="{BLEED}" width="{w - 2 * BLEED:.2f}" height="{h - 2 * BLEED:.2f}"/></g>\n</svg>\n')


def tone(args):
    """One tone and all lighter ones, in 1/UNIT mm: pieces with their holes, gathered into paths of some 200 kB (one huge path chokes many programs)."""
    m, least, step = args
    z = np.pad(np.pad(gaussian_filter(m.astype(np.float32), 0.8), 2, mode="edge"), 1)  # shapes at the rim run out over it
    area = lambda q: abs(np.dot(q[:-1, 0], q[1:, 1]) - np.dot(q[:-1, 1], q[1:, 0])) / 2
    paths, now, size, shapes, count = [], [], 0, 0, 0
    for P, O in zip(*contour_generator(z=z, fill_type=FillType.OuterOffset).filled(0.5, 9.0)):
        for n, (a, b) in enumerate(zip(O[:-1], O[1:])):
            q = P[a:b]
            if len(q) < 7 or area(q) < least:
                if n == 0:
                    break
                continue
            p = np.round((q[:-1][:: step if len(q) > 10 * step else 2] - 3 + 0.5) / MM * UNIT).astype(int)
            d = np.diff(p, axis=0)
            d = d[(d != 0).any(1)]
            t = (f"M{p[0, 0]} {p[0, 1]}l" + " ".join(f"{u} {v}" for u, v in d.tolist()) + "z").replace(" -", "-")
            now.append(t)
            size, shapes, count = size + len(t), shapes + 1, count + len(d) + 1
        if size > 200_000:
            paths.append("".join(now))
            now, size = [], 0
    return paths + (["".join(now)] if now else []), shapes, count


def make(name):
    colours, soft, least, step = HOW[name]
    im = Image.open(F(name + ".tif")).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[0] / MM, a.shape[1] / MM
    icc = Image.open(F(name + ".tif")).info.get("icc_profile")
    for quality in range(98, 60, -1):
        b = io.BytesIO()
        im.save(b, "JPEG", quality=quality, subsampling=0, icc_profile=icc)
        if b.tell() * 4 / 3 < MOST:
            break
    print(name, "photo at quality", quality)
    open(F(name + "_照片.svg"), "w").write(head(w, h, name) + f'<g id="Artwork"><image width="{w:.2f}" height="{h:.2f}" preserveAspectRatio="none" xlink:href="data:image/jpeg;base64,{base64.b64encode(b.getvalue()).decode()}"/></g>\n' + cut(w, h))
    s = gaussian_filter(a, (soft, soft, 0))
    s = np.clip(s + 0.6 * (s - gaussian_filter(s, (3 * soft, 3 * soft, 0))), 0, 255)  # what the softening took from the cracks
    k = s.reshape(-1, 3) @ np.array([[0.7, 2.0, -1.5], [0.7, 0, 3.0], [0.7, -2.0, -1.5]], np.float32)  # light, brown against blue, green: hue counts for more than its size
    rng = np.random.default_rng(5)
    c, _ = kmeans2(k[rng.choice(len(k), 60000, replace=False)], colours, minit="++", seed=5, iter=30)
    c = c[np.argsort(c[:, 0])]
    i = vq(k, c)[0].reshape(a.shape[:2])
    rgb = np.array([a[i == q].mean(0) for q in range(colours)]).round().astype(int)
    with ProcessPoolExecutor(6) as ex:
        T = list(ex.map(tone, [(i >= q, least, step) for q in range(1, colours)]))
    hexa = ["#%02x%02x%02x" % tuple(v) for v in rgb]
    body = f'<g id="Artwork"><rect width="{w:.2f}" height="{h:.2f}" fill="{hexa[0]}"/>\n<g transform="scale({1 / UNIT:g})" fill-rule="evenodd">\n' + "\n".join(f'<g fill="{hexa[q + 1]}">' + "\n".join(f'<path d="{d}"/>' for d in t[0]) + "</g>" for q, t in enumerate(T)) + "\n</g></g>\n"
    open(F(name + "_矢量.svg"), "w").write(head(w, h, name) + body + cut(w, h))
    print(name, f"{w:.1f} x {h:.1f} mm", colours, "tones,", sum(t[1] for t in T), "shapes,", sum(t[2] for t in T), "points,", *(f"{k} {os.path.getsize(F(name + k)) / 1e6:.1f} MB" for k in ("_矢量.svg", "_照片.svg")))


if __name__ == "__main__":
    for n in sys.argv[1:] or HOW:
        make(n)
