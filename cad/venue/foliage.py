"""Puts the plant pictures of sprigs.py on one see-through sheet, tex/foliage.png (4 x 3), and tex/pal.png (flat colours for small things).

Run: ../.venv/bin/python foliage.py"""
import os

import numpy as np

try:
    from PIL import Image, ImageDraw
    from scipy.ndimage import gaussian_filter
except ImportError:  # inside Blender only the two lists below are read
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CELLS = ("leaf", "leaf2", "autumn", "sakura", "spruce", "grass", "flowers", "bush", "reeds", "herb", "pine", "fern")
PAL = {  # sRGB
    "skin1": (214, 162, 128), "skin2": (182, 126, 92), "skin3": (122, 80, 56), "hair1": (30, 24, 22), "hair2": (92, 58, 34), "hair3": (190, 150, 90),
    "white": (236, 236, 232), "black": (22, 22, 24), "grey": (120, 122, 126), "dark": (52, 54, 58), "red": (206, 28, 30), "blue": (28, 78, 178), "sky": (70, 160, 220),
    "yellow": (244, 186, 24), "orange": (240, 108, 20), "green": (34, 138, 70), "denim": (48, 66, 104), "khaki": (150, 130, 96), "pink": (232, 120, 150), "purple": (96, 60, 150),
    "wood": (150, 104, 62), "darkwood": (86, 56, 34), "cream": (232, 218, 190), "roof": (150, 58, 40), "slate": (70, 76, 86), "tan": (196, 160, 112), "olive": (92, 98, 52), "teal": (24, 122, 124),
    "tyre": (26, 26, 28), "alu": (178, 182, 188), "glass": (34, 46, 58), "lampglass": (250, 244, 226), "brick": (158, 84, 62), "copper": (184, 110, 64), "gold": (206, 164, 70), "lime": (150, 200, 40),
    "navy": (38, 48, 74), "maroon": (112, 34, 38), "char": (62, 64, 70), "heather": (142, 144, 148), "shirt": (214, 212, 204), "mustard": (184, 138, 48), "forest": (52, 82, 60), "rust": (138, 74, 52), "sand_c": (178, 164, 138), "steelb": (92, 118, 146), "jeans": (62, 82, 116), "jeans2": (40, 50, 72), "lips": (176, 96, 84), "hivis": (226, 214, 40)}
N = 1024


# what each picture should look like on average: brightness (linear), and a push of its colour
LOOK = {"leaf": (.170, (1.0, 1.0, .9)), "leaf2": (.165, (1.0, 1.0, .85)), "autumn": (.190, (1, 1, 1)), "sakura": (.66, (1.06, .93, .95)), "spruce": (.190, (.95, 1.0, .80)), "grass": (.200, (1.10, 1.0, .70)), "flowers": (.260, (1.05, 1.0, .85)),
        "bush": (.165, (.95, 1.0, .85)), "reeds": (.190, (1.10, 1.0, .75)), "herb": (.200, (.95, 1.0, .9)), "pine": (.150, (.98, 1.0, .75)), "fern": (.160, (1.0, 1.0, .9))}


def lin(a):
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)


def cell(name):
    """One picture of sprigs.py, in the right light, its colour spread into the empty parts, so that no rim shows at a distance."""
    a = np.asarray(Image.open(os.path.join(HERE, "build", f"sprig_{'leaf' if name == 'autumn' else name}.png")).convert("RGBA")).astype(np.float32) / 255
    al, c = a[..., 3], lin(a[..., :3])
    seen = al > .5
    if name == "autumn":  # the green leaves turn: every patch its own shade between yellow and dark red
        r = np.random.default_rng(3)
        t = gaussian_filter(r.standard_normal(al.shape), 11)
        t = np.clip(.5 + t / t.std() * .32, 0, 1)[..., None]
        turn = np.array([.30, .040, .014]) * (1 - t) + np.array([.56, .24, .030]) * t
        green = np.clip((c[..., 1] - c[..., 0] * .92) / np.maximum(c[..., 1], 1e-4) * 6, 0, 1)[..., None]
        c = c * (1 - green) + turn * (c[..., 1] / c[..., 1][seen].mean())[..., None] ** .8 * green
    L, push = LOOK[name]
    c = c * push
    c = c * L / (c[seen] @ (.2126, .7152, .0722)).mean()
    c = c / (1 + np.maximum(0, c - .6))
    w = seen.astype(np.float32)
    rgb = c * w[..., None]
    for s in (2, 8, 40):
        b, k = gaussian_filter(rgb, (s, s, 0)), gaussian_filter(w, s)[..., None]
        rgb = np.where(w[..., None] > 0, rgb, np.where(k > 1e-3, b / np.maximum(k, 1e-3), 0))
        w = np.maximum(w, (k[..., 0] > 1e-3).astype(np.float32))
    rgb = np.where(w[..., None] > 0, rgb, c[seen].mean(0))
    al = al.copy()
    al[:4], al[-4:], al[:, :4], al[:, -4:] = 0, 0, 0, 0
    return np.dstack([srgb(rgb), al])


if __name__ == "__main__":
    im = np.zeros((3 * N, 4 * N, 4), "uint8")
    for k, n in enumerate(CELLS):
        im[k // 4 * N:(k // 4 + 1) * N, k % 4 * N:(k % 4 + 1) * N] = (cell(n) * 255).round()
    Image.fromarray(im).save(os.path.join(HERE, "tex", "foliage.png"))
    p = Image.new("RGB", (256, 256))
    d = ImageDraw.Draw(p)
    for k, c in enumerate(PAL.values()):
        d.rectangle([k % 8 * 32, k // 8 * 32, k % 8 * 32 + 31, k // 8 * 32 + 31], fill=c)
    p.save(os.path.join(HERE, "tex", "pal.png"))
