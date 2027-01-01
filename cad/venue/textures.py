"""Tileable surface pictures for tex/, made from filtered noise."""
import os

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(5)


def noise(n, lo, hi, p=1.0):
    """Repeating noise with features between n/hi and n/lo pixels; 0 mean, 1 deviation."""
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(n, 1 / n), np.fft.fftfreq(n, 1 / n)))
    a = np.where((f >= lo) & (f <= hi), 1 / np.maximum(f, 1) ** p, 0)
    x = np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * a).real
    return x / x.std()


def save(name, rgb, q=88):
    Image.fromarray(np.clip(rgb * 255, 0, 255).astype("uint8")).save(os.path.join(HERE, "tex", name), quality=q)


def grey(g, tint=(1, 1, 1)):
    return np.clip(g, 0, 1)[..., None] * np.array(tint)


N = 1024
# polished floor: clouds, fine grain, a few hairline cracks
g = 0.78 + 0.055 * noise(N, 1, 12, 1.2) + 0.03 * noise(N, 8, 60, 1) + 0.018 * noise(N, 100, 500, 0.3)
c = np.abs(noise(N, 2, 40, 1.7))
g -= 0.10 * np.exp(-(c / 0.012) ** 2) * (noise(N, 1, 5) > 0.5)
save("concrete_floor.jpg", grey(g, (1, 0.985, 0.96)))
# wall and columns: board-cast, with air holes
g = 0.80 + 0.05 * noise(N, 1, 10, 1.2) + 0.03 * noise(N, 10, 90, 0.8) + 0.015 * noise(N, 150, 500, 0.2)
im = Image.fromarray(np.clip(g * 255, 0, 255).astype("uint8"))
d = ImageDraw.Draw(im)
for _ in range(420):
    x, y, r = *rng.uniform(0, N, 2), rng.uniform(0.6, 2.4)
    d.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.uniform(95, 150)))
save("concrete_wall.jpg", grey(np.asarray(im) / 255.0, (1, 0.99, 0.97)))
# asphalt
g = 0.72 + 0.05 * noise(N, 1, 14, 1) + 0.13 * noise(N, 120, 500, 0)
save("asphalt.jpg", grey(g))
# turf: clumps, blades, dry patches
a, b, e = noise(N, 2, 20, 1), noise(N, 40, 160, 0.4), noise(N, 200, 512, 0)
v = 0.62 + 0.09 * a + 0.12 * b + 0.13 * e
save("turf.jpg", np.clip(np.stack([v * (0.93 + 0.07 * a), v, v * (0.62 - 0.05 * a)], -1), 0, 1))
# rock
g = 0.7 + 0.12 * noise(512, 2, 60, 1) + 0.07 * noise(512, 60, 250, 0.2)
save("rock.jpg", grey(g, (1, 0.97, 0.92)))
# end-grain tabletops
yy, xx = np.mgrid[0:512, 0:512] / 512
w = noise(512, 1, 8, 1) * 0.02
g = 0.8 + 0.09 * np.sin((xx + w * 3) * 2 * np.pi * 9 + noise(512, 1, 6, 1) * 1.1) * 0.6 + 0.05 * noise(512, 60, 250, 0)
save("wood.jpg", np.clip(grey(g, (1, 0.9, 0.76)), 0, 1))
# welded mesh, see-through; pegboard
n = 256
im = Image.new("RGBA", (n, n), (255, 255, 255, 0))
d = ImageDraw.Draw(im)
for k in range(5):
    t = k * n / 4
    d.line((t - n, 0, t + n * 0, n), fill=(255, 255, 255, 255), width=9)
    d.line((t, 0, t + n, n), fill=(255, 255, 255, 255), width=9)
    d.line((t, 0, t - n, n), fill=(255, 255, 255, 255), width=9)
    d.line((t + n, 0, t, n), fill=(255, 255, 255, 255), width=9)
im.save(os.path.join(HERE, "tex", "mesh.png"))
im = Image.new("RGB", (256, 256), (235, 235, 235))
d = ImageDraw.Draw(im)
for i in range(4):
    for j in range(4):
        d.ellipse((i * 64 + 24, j * 64 + 24, i * 64 + 40, j * 64 + 40), fill=(30, 30, 30))
im.save(os.path.join(HERE, "tex", "peg.jpg"), quality=90)
print(sorted(os.listdir(os.path.join(HERE, "tex"))))


# ---- lit windows of the houses across the street: 8 flats (128 x 192) over 4 shops (256 x 192) --------------
def rooms():
    from PIL import ImageFilter
    r = np.random.default_rng(41)
    im = Image.new("RGB", (1024, 384))
    for k in range(12):
        shop = k >= 8
        w, h = (256, 192) if shop else (128, 192)
        s = 3
        W_, H_ = w * s, h * s
        warm = np.array([(255, 196, 128), (255, 214, 160), (238, 226, 205), (255, 182, 108)][k % 4], float) * (.78 if shop else r.uniform(.45, .85))
        yy, xx = np.mgrid[0:H_, 0:W_]
        cx, cy = W_ * r.uniform(.3, .7), H_ * .12
        g = .34 + .66 * np.exp(-(((xx - cx) / (W_ * .55)) ** 2 + ((yy - cy) / (H_ * .55)) ** 2))
        g = np.where(yy > H_ * .80, g * .62, g)
        c = Image.fromarray(np.clip(g[..., None] * warm, 0, 255).astype("uint8"))
        d = ImageDraw.Draw(c)
        tone = lambda f: tuple(int(v * f) for v in warm)
        if shop:
            for q in range(3):  # racks with goods, a counter, people as shadows
                y = H_ * (.30 + .17 * q)
                d.rectangle((W_ * .05, y, W_ * .95, y + 5), fill=tone(.30))
                x = W_ * .06
                while x < W_ * .93:
                    b, t = r.uniform(12, 40), r.uniform(18, 64)
                    if r.random() < .82:
                        d.rectangle((x, y - t, x + b, y), fill=tuple(int(v) for v in np.array([(150, 60, 40), (60, 90, 120), (170, 150, 110), (60, 60, 60), (190, 120, 50), (90, 110, 70)][r.integers(6)]) * r.uniform(.5, 1.0)))
                    x += b + r.uniform(2, 12)
            d.rectangle((W_ * .55, H_ * .66, W_ * .92, H_ * .90), fill=tone(.22)), d.rectangle((W_ * .53, H_ * .64, W_ * .94, H_ * .665), fill=tone(.55))
            for _ in range(r.integers(1, 4)):
                x, t = W_ * r.uniform(.1, .85), H_ * r.uniform(.36, .42)
                d.ellipse((x - 15, t - 20, x + 15, t + 16), fill=tone(.10)), d.rounded_rectangle((x - 34, t + 18, x + 34, H_ * .74), 22, fill=tone(.09)), d.rectangle((x - 24, H_ * .70, x + 24, H_ * .96), fill=tone(.07))
            for q in range(5):
                x = W_ * (.1 + .2 * q)
                d.ellipse((x - 13, H_ * .035, x + 13, H_ * .075), fill=(255, 248, 230))
        else:
            if k % 3 == 0:
                d.rectangle((W_ * .15, H_ * .62, W_ * .85, H_ * .82), fill=tone(.26)), d.rounded_rectangle((W_ * .10, H_ * .52, W_ * .60, H_ * .74), 16, fill=tone(.34))
            if k % 3 == 1:
                d.rectangle((W_ * .56, H_ * .18, W_ * .88, H_ * .84), fill=tone(.30))
                for q in range(5):
                    d.rectangle((W_ * .59, H_ * (.21 + .125 * q), W_ * .85, H_ * (.30 + .125 * q)), fill=tone(.52))
            if k % 3 == 2:
                d.line((W_ * .42, 0, W_ * .42, H_ * .28), fill=tone(.25), width=4), d.polygon([(W_ * .32, H_ * .36), (W_ * .52, H_ * .36), (W_ * .46, H_ * .27), (W_ * .38, H_ * .27)], fill=(255, 240, 205))
                d.rectangle((W_ * .66, H_ * .30, W_ * .86, H_ * .46), fill=tone(.45))
            q = np.asarray(c, float)
            e = r.uniform(.16, .46) if k != 5 else .52  # curtains with folds
            m = (xx < W_ * e) | (xx > W_ * (1 - e * r.uniform(.3, 1)))
            q[m] = (q[m] * .25 + warm * .52) * (.72 + .28 * np.sin(xx[m] / W_ * 90 + 2 * np.sin(yy[m] / H_ * 3)))[:, None]
            c = Image.fromarray(np.clip(q, 0, 255).astype("uint8"))
        c = c.filter(ImageFilter.GaussianBlur(3)).resize((w, h), 3)
        im.paste(c, ((k - 8) * 256 if shop else k * 128, 192 if shop else 0))
    im.save(os.path.join(HERE, "tex", "rooms.jpg"), quality=80)


rooms()


def hazard():
    """The strip on the road side of the walls: eight yellow and eight black stripes, 528 x 40 mm, printed and a little used."""
    r = np.random.default_rng(8)
    w, h, k = 2048, 160, 2
    x, y = np.meshgrid((np.arange(w * k) + .5) / k, (np.arange(h * k) + .5) / k)
    on = ((x - y * 0.80) / (w / 8)) % 1 < 0.5  # leaning like \\ seen from the road
    a = np.where(on[..., None], (250, 198, 8), (27, 25, 23)).astype(float)
    a = a.reshape(h, k, w, k, 3).mean((1, 3))
    x, y = np.meshgrid(np.arange(w), np.arange(h))
    slow = np.zeros((h, w))
    for f, g in ((3, .5), (9, .3), (31, .2)):
        slow += g * np.sin(2 * np.pi * f * x / w + r.uniform(0, 6)) * np.sin(y / h * f * .4 + r.uniform(0, 6))
    a *= (1 + .05 * slow + .015 * r.normal(size=(h, w)))[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype("uint8"))
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(26):  # scuffs of bumpers, low on the wall
        x0, y0, n = r.uniform(0, w), h * r.uniform(.35, .92), r.uniform(30, 190)
        d.line((x0, y0, x0 + n, y0 + r.uniform(-4, 4)), fill=((70, 66, 60) if r.random() < .6 else (190, 184, 170)) + (int(r.uniform(30, 90)),), width=int(r.integers(1, 4)))
    a = np.asarray(im, float)
    dirt = (np.clip((y / h - .72) / .28, 0, 1) ** 1.5 * (.42 + .16 * slow))[..., None]
    im = Image.fromarray(np.clip(a * (1 - dirt) + np.array((74, 68, 58)) * dirt, 0, 255).astype("uint8"))
    im.save(os.path.join(HERE, "tex", "hazard.jpg"), quality=88)


hazard()
