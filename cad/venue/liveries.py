"""Paints the eight liveries of cars.py as picture sheets: tex/car_*.jpg, and the sales box tex/carton.jpg.

Run: ../.venv/bin/python liveries.py [M1 ...]     Layout of a sheet: see cars.uv_of(). Units mm, as in cars.py.
The pictures' small print is illegible; short made-up words stand in for it.
"""
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import cars
from cars import BODY, L, PLAIN, SH, SW, WHEEL_AT, WING_AT, curve

S = 18  # px per mm while painting; saved at half
F = {"impact": ("/System/Library/Fonts/Supplemental/Impact.ttf", 0), "black": ("/System/Library/Fonts/Supplemental/Arial Black.ttf", 0),
     "din": ("/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf", 0), "heavy": ("/System/Library/Fonts/Avenir Next.ttc", 8)}
BLACK, GLASS, WHITE, RED = (13, 13, 15), (17, 18, 21), (240, 241, 243), (214, 22, 32)
SEAL, GAP, MESH, RIVET, CHROME = (9, 9, 10), (5, 5, 6), (36, 37, 41), (120, 122, 128), (168, 172, 180)  # colours that relief() knows


class Sheet:
    def __init__(s, base):
        size = dict(L=(222, 66), R=(222, 66), top=(222, 92), front=(92, 66), rear=(92, 66))
        s.im = {k: Image.new("RGB", (w * S, h * S), base) for k, (w, h) in size.items()}
        s.at = dict(L=(0, 0), R=(0, 66), top=(0, 132), front=(0, 224), rear=(92, 224))
        s.map = dict(L=lambda x, z: (1 + L - x, 65.5 - z), R=lambda x, z: (1 + x, 65.5 - z), top=lambda x, y: (1 + x, 46 - y), front=lambda y, z: (46 + y, 65 - z), rear=lambda y, z: (46 - y, 65 - z))

    def views(s, v):
        return ("L", "R") if v == "side" else (v,)

    def poly(s, v, pts, col):
        for k in s.views(v):
            ImageDraw.Draw(s.im[k]).polygon([(a * S, b * S) for a, b in (s.map[k](*p) for p in pts)], fill=col)

    def both(s, v, pts, col):  # mirrored left and right, in the views across the car
        s.poly(v, pts, col)
        s.poly(v, [(x, -y) for x, y in pts] if v == "top" else [(-y, z) for y, z in pts], col)

    def line(s, v, pts, col, w):
        for k in s.views(v):
            ImageDraw.Draw(s.im[k]).line([(a * S, b * S) for a, b in (s.map[k](*p) for p in pts)], fill=col, width=max(1, int(w * S)), joint="curve")

    def dot(s, v, p, r, col, ry=None):
        for k in s.views(v):
            a, b = s.map[k](*p)
            ry_ = ry or r
            ImageDraw.Draw(s.im[k]).ellipse([(a - r) * S, (b - ry_) * S, (a + r) * S, (b + ry_) * S], fill=col)

    def ring(s, v, p, r, col, w):
        for k in s.views(v):
            a, b = s.map[k](*p)
            ImageDraw.Draw(s.im[k]).ellipse([(a - r) * S, (b - r) * S, (a + r) * S, (b + r) * S], outline=col, width=max(1, int(w * S)))

    def mesh(s, v, pts, step=1.25, w=0.34, col=MESH):  # honeycomb wire over an opening
        for k in s.views(v):
            q = [(a * S, b * S) for a, b in (s.map[k](*p) for p in pts)]
            m = Image.new("L", s.im[k].size)
            ImageDraw.Draw(m).polygon(q, fill=255)
            g = Image.new("L", m.size)
            d = ImageDraw.Draw(g)
            (x0, y0), (x1, y1) = np.min(q, 0), np.max(q, 0)
            R_, W_ = step * S / math.sqrt(3), max(1, int(w * S))
            for j in range(int((y1 - y0) / (1.5 * R_)) + 3):
                for i in range(int((x1 - x0) / (step * S)) + 3):
                    cx, cy = x0 + (i + 0.5 * (j % 2)) * step * S, y0 + j * 1.5 * R_
                    h = [(cx + R_ * math.sin(t * math.pi / 3), cy + R_ * math.cos(t * math.pi / 3)) for t in range(7)]
                    d.line(h[:4], fill=255, width=W_)
            s.im[k].paste(col, (0, 0), Image.fromarray(np.minimum(np.asarray(m), np.asarray(g))))

    def text(s, v, t, p, h, col, font="impact", slant=0.0, turn=0, wide=1.0, edge=None):
        """h: height of the capitals. On top it reads from the front of the car, unless turned."""
        f = ImageFont.truetype(F[font][0], int(h * S * 1.4), index=F[font][1])
        b = f.getbbox(t)
        m = Image.new("L", (b[2] - b[0] + 8, b[3] - b[1] + 8))
        ImageDraw.Draw(m).text((4 - b[0], 4 - b[1]), t, font=f, fill=255)
        hh = int(h * S * m.height / max(1, m.height - 8))
        m = m.resize((max(2, int(m.width * hh / m.height * wide)), hh), Image.LANCZOS)
        if slant:
            e = int(abs(slant) * m.height)
            w = Image.new("L", (m.width + e, m.height))
            w.paste(m, (e if slant < 0 else 0, 0))
            m = w.transform(w.size, Image.AFFINE, (1, slant, -(e if slant < 0 else 0) * 0, 0, 1, 0), Image.BICUBIC)
        if v == "top":
            turn = turn + 90
        m = m.rotate(turn, expand=True, resample=Image.BICUBIC) if turn else m
        for k in s.views(v):
            a, c = s.map[k](*p)
            q = (int(a * S - m.width / 2), int(c * S - m.height / 2))
            if edge:
                e = int(0.35 * S)
                for dx in (-e, 0, e):
                    for dy in (-e, 0, e):
                        s.im[k].paste(edge, (q[0] + dx, q[1] + dy), m)
            s.im[k].paste(col, q, m)

    def rect(s, v, x, y, w, h, col):  # w along the writing, on top across the car
        if v == "top":
            w, h = h, w
        s.poly(v, [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)], col)

    def label(s, v, t, x, y, w, h, bg, fg, font="impact", part=0.68):
        s.rect(v, x, y, w, h, bg)
        f = ImageFont.truetype(F[font][0], 200, index=F[font][1])
        b = f.getbbox(t)
        k = (b[2] - b[0]) / (b[3] - b[1])
        s.text(v, t, (x, y), h * part, fg, font, wide=min(1.25, w * 0.9 / (h * part * k)))

    def chips(s, v, spots, seed, h=2.3):  # sponsors' small stickers
        r = random.Random(seed)
        words = "ABLE,RAVEN,GRIT,NOVA,TORQ,APEX,DELTA,VOLT,KIRO,ZENO,OPUS,MERC,LUMA,AXON".split(",")
        for x, y in spots:
            t = r.choice(words)
            bg, fg = r.choice([((20, 40, 130), WHITE), (RED, WHITE), ((245, 200, 20), BLACK), (WHITE, (20, 40, 130)), (BLACK, WHITE), ((30, 150, 70), WHITE), ((40, 160, 225), WHITE)])
            s.label(v, t, x, y, h * 2.9, h, bg, fg, "heavy", 0.58)

    def shards(s, v, box, n, cols, seed, size=(6, 22), lean=0.9):  # slashes that lean one way
        r = random.Random(seed)
        for _ in range(n):
            x, y = r.uniform(box[0], box[1]), r.uniform(box[2], box[3])
            l, w = r.uniform(*size), r.uniform(0.5, 2.6)
            a = lean + r.uniform(-0.12, 0.12)
            c, d = math.cos(a), math.sin(a)
            s.poly(v, [(x, y), (x + l * 0.45 * c - w * d, y + l * 0.45 * d + w * c), (x + l * c, y + l * d), (x + l * 0.55 * c + w * d * 0.5, y + l * 0.55 * d - w * c * 0.5)], r.choice(cols))

    def noise(s, v, a, seed):  # soft blotches, multiplied
        for k in s.views(v):
            im = s.im[k]
            r = np.random.default_rng(seed)
            m = Image.fromarray(r.integers(0, 255, (9, 26), np.uint8)).resize(im.size, Image.BICUBIC)
            g = 1 + a * (np.asarray(m, np.float32) / 127 - 1)
            s.im[k] = Image.fromarray(np.clip(np.asarray(im, np.float32) * g[..., None], 0, 255).astype("uint8"))

    def blend(s, v, f):  # colour from a function of the view's two coordinates (arrays)
        for k in s.views(v):
            im = s.im[k]
            X, Y = np.meshgrid(np.arange(im.width) / S, np.arange(im.height) / S)
            p = {"L": lambda: (1 + L - X, 65.5 - Y), "R": lambda: (X - 1, 65.5 - Y), "top": lambda: (X - 1, 46 - Y), "front": lambda: (X - 46, 65 - Y), "rear": lambda: (46 - X, 65 - Y)}[k]()
            s.im[k] = Image.fromarray(np.clip(f(*p), 0, 255).astype("uint8"))


def plate(s, v, x, y, k, no, head="", foot="", bg=WHITE, fg=BLACK, hb=None, fb=None, hf=WHITE, ff=WHITE):
    """Start number, 13 k wide and 15 k high."""
    s.rect(v, x, y, 13.6 * k, 15.6 * k, BLACK)
    s.rect(v, x, y, 13 * k, 15 * k, bg)
    up = (lambda d: (x - d * k, y)) if v == "top" else (lambda d: (x, y + d * k))
    for t, d, b, f in ((head, 5.7, hb, hf), (foot, -5.7, fb, ff)):
        if t:
            p = up(d)
            s.rect(v, *p, 13 * k, 3.6 * k, b or bg)
            s.text(v, t, p, 2.1 * k, f if b else fg, "heavy", wide=min(1, 5.0 / len(t)))
    s.text(v, no, (x, y), (7.0 if head or foot else 9.5) * k, fg, "impact", wide=1.0 if len(no) < 3 else 0.8)


def structure(s, b, banner, bcol, roofline=None):
    """What all cars of a body share: glass, lamps, grilles, black trim."""
    d = BODY[b]
    top, sh = curve(d["top"]), curve(d["sh"])
    xw, xr0, xr1, xt = d["xw"], d["xr0"], d["xr1"], d["xt"]
    s.poly("side", [(76, 7), (166, 7), (166, 13), (76, 15.5)], BLACK)
    s.poly("side", [(8, 7), (40, 7), (40, 13.5), (16, 19), (8, 19)], BLACK)
    s.poly("side", [(202, 7), (221, 7), (221, 11.5), (202, 10.5)], BLACK)
    # side windows, with a dark seal around them
    back, pil = {"M": (60, 87), "B": (50, 77), "F": (57, 80), "G": (60, 85)}[b]
    for grow, col in ((0.9, SEAL), (0, GLASS)):
        for x0, x1 in ((back, pil - 1.4), (pil + 1.4, xw - 8)):
            q = np.linspace(x0 - grow, x1 + grow, 26)
            hi, lo = top(q) - 3.6 + grow, sh(q) + 1.7 - grow
            if x0 == back:
                hi = np.minimum(hi, lo + 1.5 + (q - x0 + grow) * 0.75)
            hi = np.maximum(hi, lo + 0.1)
            s.poly("side", list(zip(q, lo)) + list(zip(q, hi))[::-1], col)
    zs = lambda x: float(sh(x))
    s.line("side", [(pil - 0.6, zs(pil) + 1), (pil + 0.4, 36), (pil + 1.4, 26), (pil + 1.0, 18), (pil + 3.5, 15.2), (xw - 6, 14.4), (xw - 2.5, 16.5), (xw - 0.4, 24), (xw - 1.6, 34), (xw - 7, zs(xw - 7) + 0.8)], GAP, 0.36)  # door
    s.dot("side", (pil + 7.5, 37.8), 4.2, SEAL, 1.15)  # recess of the handle
    s.line("side", [(200.6, zs(200.6) - 0.6), (202.6, 30), (203.6, 22)], GAP, 0.34)  # front bumper
    s.line("side", [(38.6, 24.5), (33.5, 29.2), (24, 30.3), (11, 30.8)], GAP, 0.34)  # rear bumper
    s.ring("side", (39.5, 39.8), 3.1, GAP, 0.30), s.dot("side", (37.6, 39.8), 0.45, RIVET)  # fuel flap
    for x, z in ((203.4, 33), (205.2, 27), (205.4, 22), (30, 28.6), (22, 28.9), (14, 29.2), (82, 17.6), (100, 17.2), (120, 16.8), (138, 16.4)):  # quick fasteners
        s.dot("side", (x, z), 0.42, RIVET)
    s.poly("side", [(76, 37), (79, 37), (83, 22), (79, 22)], BLACK), s.mesh("side", [(76, 37), (79, 37), (83, 22), (79, 22)], 0.9, 0.22)  # intake ahead of the rear wheel
    s.poly("side", [(157, 41), (165, 41.5), (163, 38.5), (157, 38)], BLACK)
    # windscreen, rear window
    s.poly("top", [(xw + 1.5, 0), (xw, 15), (xw - 5, 26), (xw - 9, 29.5), (xr0 + 0.5, 22.5), (xr0 - 1.5, 12), (xr0 - 2, 0)] + [(xr0 - 1.5, -12), (xr0 + 0.5, -22.5), (xw - 9, -29.5), (xw - 5, -26), (xw, -15)], SEAL)
    s.poly("top", [(xw - 1, 0), (xw - 2.5, 15), (xw - 7, 25), (xw - 9.5, 27.5), (xr0 + 6, 22), (xr0 + 5, 0), (xr0 + 6, -22), (xw - 9.5, -27.5), (xw - 7, -25), (xw - 2.5, -15)], (24, 25, 29))
    s.text("top", banner, (xr0 + 2.2, 0), 3.3, bcol, "heavy", wide=1.2)
    s.poly("top", [(xr1 - 3, 20), (xt + 9, 18.5), (xt + 5, 12), (xt + 4, 0), (xt + 5, -12), (xt + 9, -18.5), (xr1 - 3, -20), (xr1 - 5, 0)], GLASS)
    for k in range(4):
        s.line("top", [(xt + 14 + 6 * k, -16), (xt + 14 + 6 * k, 16)], (38, 39, 44), 0.7)
    # bonnet vents
    if b in "MB":
        for k in range(5):
            s.both("top", [(xw + 13 + 3 * k, 22), (xw + 14.4 + 3 * k, 22), (xw + 16.4 + 3 * k, 31 - k), (xw + 15 + 3 * k, 31 - k)], BLACK)
    if b == "G":
        s.both("top", [(xw + 12, 9), (xw + 14, 13), (xw + 26, 10), (xw + 24, 8)], BLACK)
        s.both("top", [(xw + 14, 27), (xw + 17, 32), (xw + 30, 29), (xw + 27, 27)], BLACK)
    if b == "F":
        s.both("top", [(xw + 9, 18), (xw + 11, 27), (xw + 16, 27), (xw + 13, 18)], BLACK)
    hood = [(xw + 1, 32.5), (xw + 14, 32.2), (190, 30.5), (200, 27), (206.5, 19), (208.6, 9), (209, 0)]
    s.line("top", hood + [(x, -y) for x, y in hood[-2::-1]], GAP, 0.36)  # bonnet
    s.line("top", [(xw + 1, -32.5), (xw + 4.4, -18), (xw + 5, 0), (xw + 4.4, 18), (xw + 1, 32.5)], GAP, 0.30)
    s.poly("top", [(xw + 1.6, -15), (xw + 2.2, 0), (xw + 1.6, 15), (xw + 3.6, 15), (xw + 4.2, 0), (xw + 3.6, -15)], BLACK), s.mesh("top", [(xw + 1.6, -15), (xw + 2.2, 0), (xw + 1.6, 15), (xw + 3.6, 15), (xw + 4.2, 0), (xw + 3.6, -15)], 0.8, 0.2)
    boot = [(xt + 2, 20), (xt - 1, 26), (xt - 8, 28), (11, 28)]
    s.line("top", boot[::-1] + [(xt + 1.5, 0)] + [(x, -y) for x, y in boot], GAP, 0.34)
    for q in (-1, 1):
        for x, y in ((xw + 8, 30.3), (170, 29.6), (186, 28.8), (xt - 6, 26.2), (18, 26.2)):
            s.dot("top", (x, q * y), 0.42, RIVET)
    s.poly("top", [(xr0 - 9, -5), (xr0 - 9, 5), (xr0 - 14, 4), (xr0 - 14, -4)], SEAL), s.mesh("top", [(xr0 - 9.6, -4.4), (xr0 - 9.6, 4.4), (xr0 - 13.4, 3.5), (xr0 - 13.4, -3.5)], 0.8, 0.2)  # air for the driver
    lamp, lens = (22, 23, 26), (95, 100, 108)

    def lamps(front, side, topv):
        s.both("front", front, lamp)
        cy, cz = np.mean(front, 0)
        for q in (-1, 1):  # reflector cells, two projectors
            for e, rr in ((0, 2.3), (4.6, 1.8)):
                c = (q * (cy + e), cz + e * 0.16)
                s.dot("front", c, rr, CHROME), s.dot("front", c, rr * 0.84, (30, 31, 35)), s.dot("front", c, rr * 0.60, lens), s.dot("front", c, rr * 0.30, (225, 230, 238))
            for k in range(4):
                if cy - 4.6 - k < min(p[0] for p in front) + 2.5:  # not past the edge of the lamp
                    break
                s.line("front", [(q * (cy - 3.6 - k * 1.0), cz - 1.5), (q * (cy - 4.2 - k * 1.0), cz + 1.4)], (92, 96, 104), 0.30)
    if b == "M":
        lamps([(16.5, 28), (22, 26.5), (31, 27), (38, 31), (41, 36), (30, 34)], [(200, 37), (205, 35.5), (215, 29.5), (216, 26.5), (209, 28)], [(201, 39), (206, 38), (214, 26), (217, 17), (212, 20)])
        for q in (-1, 1):  # the two tall kidneys
            g = [(q * 1.4, 32), (q * 12, 32), (q * 15, 28), (q * 14.5, 21), (q * 10.5, 11), (q * 1.4, 11)]
            s.poly("front", g, BLACK)
            s.poly("front", [(q * 1.4, 20.6), (q * 14.4, 20.6), (q * 13.4, 18.4), (q * 1.4, 18.4)], (150, 152, 156))
        s.both("front", [(27, 25.5), (37, 25), (38.5, 15), (36, 14.5), (34.5, 21), (27, 22)], BLACK)
        s.both("front", [(14, 18), (22, 18), (27, 10), (12, 10)], BLACK)
        for q in (-1, 1):
            s.mesh("front", [(q * 14.6, 17.4), (q * 21.6, 17.4), (q * 26, 10.6), (q * 12.8, 10.6)])
        s.dot("front", (0, 33.4), 1.9, BLACK), s.dot("front", (0, 33.4), 1.3, (200, 205, 212))
    if b == "B":
        lamps([(20, 27), (27, 24.5), (36, 27), (39, 33), (33, 33.5)], [(198, 36.5), (204, 35), (213, 29), (214, 26), (207, 27.5)], [(199, 37), (204, 36), (213, 25), (215, 19), (210, 21)])
        g = [(-19, 26), (-16, 29), (0, 30), (16, 29), (19, 26), (15, 14), (0, 13), (-15, 14)]
        s.poly("front", g, BLACK)
        for k in range(-7, 8):
            s.line("front", [(k * 2.2, 14.6), (k * 2.45, 28)], (92, 95, 102), 0.45)
        s.dot("front", (0, 21.5), 3.1, (40, 40, 45)), s.dot("front", (0, 21.5), 2.5, RED), s.text("front", "R", (0, 21.5), 2.4, WHITE, "heavy")
        s.both("front", [(23, 19.5), (35, 21), (37, 14), (24, 12)], BLACK)
        for q in (-1, 1):
            s.mesh("front", [(q * 23.6, 18.9), (q * 34.4, 20.3), (q * 36.2, 14.4), (q * 24.6, 12.6)])
    if b == "F":
        lamps([(15, 27), (24, 25), (33, 27.5), (38, 33), (28, 31.5)], [(196, 35.5), (203, 34), (212, 28), (213, 25), (205, 26.5)], [(198, 36), (204, 34), (212, 23), (215, 15), (209, 17)])
        s.poly("front", [(-12, 19), (12, 19), (15, 10), (-15, 10)], BLACK)
        s.both("front", [(15.5, 21), (28, 20), (33, 10), (18.5, 10)], BLACK)
        s.both("front", [(34, 23), (37, 23), (37, 14), (35.5, 14)], BLACK)
        s.mesh("front", [(-11.4, 18.4), (11.4, 18.4), (14.2, 10.6), (-14.2, 10.6)])
        for q in (-1, 1):
            s.mesh("front", [(q * 16.1, 20.4), (q * 27.4, 19.4), (q * 32, 10.6), (q * 19, 10.6)])
        s.dot("front", (0, 26), 2.3, BLACK, 1.8), s.dot("front", (0, 26), 1.6, (190, 194, 200), 1.2)
    if b == "G":
        lamps([(23, 30), (28, 27.5), (36, 29), (40, 35.5), (31, 34.5)], [(199, 39.5), (207, 37), (214, 31), (214.5, 28), (207, 30)], [(200, 39), (207, 37), (214, 27), (216, 22), (209, 25)])
        s.poly("front", [(-21, 30), (21, 30), (25, 23), (22, 10), (-22, 10), (-25, 23)], BLACK)
        s.poly("front", [(-17, 27), (17, 27), (20, 22), (18, 13), (-18, 13), (-20, 22)], (32, 33, 37))
        s.mesh("front", [(-17, 27), (17, 27), (20, 22), (18, 13), (-18, 13), (-20, 22)], 1.6, 0.3, (58, 60, 66))
        s.poly("front", [(-3.6, 27.6), (3.6, 27.6), (3, 24.6), (-3, 24.6)], (70, 72, 78))
        s.both("front", [(29, 22), (36, 23), (36.5, 11), (31, 11)], BLACK)
    s.poly("front", [(-46, 10.5), (46, 10.5), (46, 0), (-46, 0)], BLACK)
    # rear
    s.poly("rear", [(-46, 17), (-30, 19), (30, 19), (46, 17), (46, 0), (-46, 0)], BLACK)
    s.line("rear", [(-29, 46), (-28, 27), (-25, 21.6), (25, 21.6), (28, 27), (29, 46)], GAP, 0.36)  # boot lid
    s.line("rear", [(-46, 29.5), (-28.4, 29.5)], GAP, 0.32), s.line("rear", [(46, 29.5), (28.4, 29.5)], GAP, 0.32)
    s.poly("rear", [(-12, 28.4), (12, 28.4), (11, 22.8), (-11, 22.8)], SEAL), s.poly("rear", [(-9.6, 27.6), (9.6, 27.6), (9.6, 23.6), (-9.6, 23.6)], (214, 216, 220))
    s.text("rear", "FPV 026", (0, 25.6), 2.5, (24, 26, 34), "din", wide=1.15)
    for q in (-1, 1):
        w = [(q * 31, 26.4), (q * 40, 26), (q * 40.6, 20.4), (q * 32.4, 20.6)]
        s.poly("rear", w, BLACK), s.mesh("rear", w), s.mesh("rear", [(q * 18, 16.6), (q * 40, 15.8), (q * 40, 10), (q * 18, 10)])
        s.poly("rear", [(q * 30, 19.2), (q * 39, 18.6), (q * 39, 17.6), (q * 30, 18.2)], (120, 8, 14))
        for y, z in ((44, 24), (26.4, 24.4), (26.8, 40)):
            s.dot("rear", (q * y, z), 0.45, RIVET)
    red, hot = (120, 8, 14), (235, 30, 36)
    if b == "G":
        for q in (-1, 1):
            for y in (20.5, 31):
                s.dot("rear", (q * y, 33.5), 4.2, BLACK), s.dot("rear", (q * y, 33.5), 3.3, hot), s.dot("rear", (q * y, 33.5), 1.7, red)
    else:
        z = {"M": 33, "B": 31.5, "F": 34}[b]
        s.both("rear", [(15, z), (17, z + 3.4), (39, z + 3), (39, z - 2.6), (28, z - 1.2)], red)
        s.both("rear", [(17, z + 0.8), (18, z + 2.3), (38, z + 1.8), (38, z + 0.4)], hot)
        s.poly("side", [(8, z + 3), (19, z + 3.4), (24, z + 0.8), (14, z - 1.8), (8, z - 2)], red)
    s.both("rear", [(9, 15), (15, 15), (15, 10), (9, 10)], (70, 72, 78))
    for q in (-1, 1) if b == "M" else ():  # bonnet catches
        s.dot("top", (203, q * 11), 1.5, BLACK), s.dot("top", (203, q * 11), 0.8, RED)


def wheel(im, d, white=True):
    cx, cy, r = WHEEL_AT
    D = lambda q, c: d.ellipse([(cx - q) * S, (cy - q) * S, (cx + q) * S, (cy + q) * S], fill=c)
    D(r + 1, (12, 12, 13)), D(r * 0.90, (235, 236, 238)), D(r * 0.865, (12, 12, 13))
    for a in (90, 270):  # gaps in the white line where the maker's name stands
        d.pieslice([(cx - r * 0.93) * S, (cy - r * 0.93) * S, (cx + r * 0.93) * S, (cy + r * 0.93) * S], a - 24, a + 24, fill=(12, 12, 13))
    D(r * 0.76, (52, 54, 58)), D(r * 0.72, (4, 4, 5))
    for k in range(12):
        for o in (-0.085, 0.085):
            a = 2 * math.pi * k / 12
            p = [(0.13 * r, a + o * 2.2), (0.72 * r, a + o)]
            d.line([((cx + q * math.cos(t)) * S, (cy + q * math.sin(t)) * S) for q, t in p], fill=(62, 64, 70), width=int(0.75 * S))
    D(r * 0.24, (46, 48, 53)), D(r * 0.13, (14, 14, 16))
    f = ImageFont.truetype(F["heavy"][0], int(1.9 * S), index=8)
    for base, word in ((-90, "RACING"), (90, "RACING")):
        for i, ch in enumerate(word):
            t = (i - 2.5) * 7.5
            a = math.radians(base + t)
            g = Image.new("L", (int(3 * S), int(3 * S)))
            ImageDraw.Draw(g).text((g.width / 2, g.height / 2), ch, font=f, fill=255, anchor="mm")
            g = g.rotate(-(base + 90 + t), resample=Image.BICUBIC)
            im.paste((235, 236, 238), (int((cx + r * 0.875 * math.cos(a)) * S - g.width / 2), int((cy + r * 0.875 * math.sin(a)) * S - g.height / 2)), g)


def check(s, v, x, y, n, m, a, col, keep=0.55, seed=1):
    r = random.Random(seed)
    for i in range(n):
        for j in range(m):
            if r.random() < keep:
                s.poly(v, [(x + i * a, y + j * a), (x + i * a + a, y + j * a), (x + i * a + a, y + j * a + a), (x + i * a, y + j * a + a)], col)


def M1():
    navy, sky, red = (38, 32, 118), (28, 140, 214), (212, 34, 42)
    s = Sheet(WHITE)
    s.poly("side", [(25, 47), (38, 48), (76, 41), (80, 33), (54, 33), (48, 37), (31, 45)], red)
    s.poly("side", [(76, 41), (97, 31), (97, 27.5), (116, 27.5), (128, 17), (109, 17), (84, 31)], navy)
    s.poly("side", [(128, 13), (149, 28), (165, 17), (165, 13)], sky), s.poly("side", [(116, 27.5), (149, 28), (128, 15)], sky)
    s.poly("side", [(98, 45), (108, 45), (124, 39.5), (112, 40)], red), s.poly("side", [(108, 45), (114, 45), (126, 39.5), (120, 39.5)], navy), s.poly("side", [(114, 45), (118, 45), (128, 39.5), (125, 39.5)], sky)
    s.label("side", "MONTH", 110.5, 32.5, 27.5, 7.6, red, WHITE)
    s.text("side", "88", (119, 23), 7, (28, 28, 32), "din", edge=(200, 190, 120))
    plate(s, "side", 135.5, 28.2, 1.22, "26", "COOL RACE", "", bg=red, fg=WHITE, hb=WHITE, hf=navy)
    s.poly("side", [(204, 40), (221, 40), (221, 20), (213, 27)], sky)
    s.poly("top", [(72, -26), (72, 26), (128, 26), (128, -26)], BLACK)
    for x, y in ((112, 14), (88, -13)):
        s.label("top", "MONTH", x, y, 21, 6, red, WHITE)
    s.poly("top", [(20, 46), (44, 46), (62, 22), (54, 22)], red), s.poly("top", [(20, -46), (44, -46), (62, -22), (54, -22)], red)
    s.poly("top", [(217, -21), (217, -3), (188, -3), (188, -9), (180, -9), (180, -25), (196, -25), (196, -21)], sky)
    s.poly("top", [(188, -3), (164, -3), (164, -14), (170, -14), (170, -25), (180, -25), (180, -9), (188, -9)], navy)
    s.label("top", "MONTH", 162, -23, 20, 7, red, WHITE)
    s.poly("top", [(158, -3), (158, 12), (172, 9), (196, -3)], BLACK)
    plate(s, "top", 164, 19, 0.85, "26", "COOL", "", bg=red, fg=WHITE, hb=WHITE, hf=navy)
    s.poly("front", [(-21, 40), (-3, 40), (-3, 18), (-16, 18), (-19, 24)], sky)
    s.chips("side", [(82, 21), (28, 31), (36, 26), (158, 32), (157, 27), (92, 11), (106, 11), (120, 11), (150, 11), (80, 40)], 3)
    for q in (-1, 1):
        s.dot("front", (q * 32, 13), 3, (240, 190, 20), 2), s.dot("front", (q * 32, 13), 1.6, (190, 30, 40), 1)
    structure(s, "M", "SPEED PAGEANT", WHITE)
    return s, "MONTH", red, RED


def M2():
    pur, teal, grn = np.array((74, 60, 140.)), np.array((52, 128, 132.)), (22, 84, 52)
    s = Sheet((70, 70, 140))
    mix = lambda t: (pur + (teal - pur) * np.clip(t, 0, 1)[..., None])
    s.blend("side", lambda x, z: mix((x - 60) / 130 + (24 - z) / 50))
    s.blend("top", lambda x, y: mix((x - 120) / 120 + (np.abs(y) - 22) / 40))
    s.blend("front", lambda y, z: mix(0.35 + (26 - z) / 30 + np.abs(y) / 80))
    s.blend("rear", lambda y, z: mix((22 - z) / 40))
    for v, sd in (("side", 1), ("top", 2), ("front", 3)):
        s.noise(v, 0.22, sd)
    r = random.Random(4)
    for k in range(60):  # angular camouflage
        x, y = r.uniform(15, 210), r.uniform(-40, 40)
        c = tuple(int(q) for q in (pur + (teal - pur) * r.random()) * r.uniform(0.75, 1.2))
        s.poly("top", [(x, y), (x + r.uniform(4, 12), y + r.uniform(-3, 3)), (x + r.uniform(2, 9), y + r.uniform(3, 8))], c)
        z = r.uniform(14, 44)
        s.poly("side", [(x, z), (x + r.uniform(4, 13), z + r.uniform(-2, 2)), (x + r.uniform(2, 9), z + r.uniform(2, 7))], c)
    s.poly("side", [(26, 30), (44, 44), (62, 43), (52, 38), (60, 38), (40, 34)], grn)
    s.poly("side", [(118, 44), (127, 44), (118, 34), (126, 35), (110, 24), (114, 33), (108, 32)], grn)
    s.shards("side", (74, 160, 14, 26), 12, [(226, 238, 236), grn], 5, (8, 20), 0.75)
    s.shards("side", (196, 214, 12, 26), 5, [(226, 238, 236), grn], 6, (6, 12), 1.1)
    s.text("side", "BEAST TRAINING", (101, 31), 5.4, WHITE, "din", wide=1.05), s.text("side", "SOCK", (113, 24), 5.4, WHITE, "din")
    plate(s, "side", 140, 27, 1.2, "88", "NEALA", "FOAK", hb=(28, 140, 70), fb=(240, 200, 30), ff=BLACK)
    for q in (-1, 1):  # perforated bonnet panels
        for i in range(13):
            for j in range(8):
                if (i + j) % 2 == 0:
                    s.dot("top", (164 + i * 2.0, q * (8 + j * 2.0)), 0.75 - 0.03 * i, BLACK)
        s.poly("top", [(158, q * 4), (168, q * 9), (164, q * 12), (156, q * 7)], grn)
        s.poly("top", [(84, q * 6), (104, q * 12), (98, q * 17), (80, q * 11)], grn)
    s.line("top", [(172, -6), (180, -10), (188, -6), (188, 6), (180, 10), (172, 6), (172, -6)], (190, 190, 225), 0.5)
    s.line("top", [(78, -15), (90, -18), (112, -14), (112, 14), (90, 18), (78, 15)], (190, 190, 225), 0.5)
    s.text("top", "BEAST TRAINING SOCK", (200, 0), 3.6, WHITE, "din", wide=1.1)
    s.text("top", "BEAST TRAINING", (112, 0), 3, WHITE, "din")
    s.chips("side", [(159, 30), (159, 26), (159, 22), (28, 27), (77, 42), (122, 11), (98, 11)], 8), s.chips("front", [(-34, 12), (34, 12), (26, 14)], 8)
    structure(s, "M", "SPEED PAGEANT", WHITE)
    return s, "MONTH", (70, 60, 130), RED


def B1():
    s = Sheet(WHITE)
    s.poly("side", [(0, 0), (0, 66), (112, 66), (128, 44), (146, 14), (150, 0)], BLACK)
    s.shards("side", (60, 150, 14, 40), 40, [WHITE, (200, 202, 208), WHITE, (70, 72, 78)], 11, (14, 46), 0.55)
    s.shards("side", (12, 60, 24, 46), 12, [WHITE, (120, 122, 128)], 12, (8, 24), 0.35)
    s.poly("top", [(0, -46), (0, 46), (128, 46), (128, -46)], BLACK)
    s.shards("top", (20, 110, -34, 30), 30, [WHITE, (170, 172, 178)], 13, (10, 34), 0.15)
    s.poly("top", [(8, -6), (8, 4), (212, 8), (212, -2)], RED)
    s.line("top", [(8, 5.6), (212, 9.6)], RED, 0.8), s.line("top", [(8, -7.6), (212, -3.6)], RED, 0.8)
    s.poly("top", [(76, 8), (76, 24), (98, 26), (98, 10)], (242, 206, 24)), s.text("top", "103", (87, 17), 8, RED, "impact")
    s.text("top", "SRAEY", (100, -14), 5, WHITE, "impact", slant=0.25)
    for x, y, t, h, f in ((166, 19, "SEGO", 4.2, "impact"), (173, 19, "META", 3.8, "heavy"), (184, 21, "SRAEY", 4.2, "impact"), (201, -14, "NITROX", 4.4, "impact"), (192, -17, "GRIT", 2.6, "heavy")):
        s.text("top", t, (x, y), h, BLACK, f, slant=0.2)
    check(s, "top", 160, 12, 2, 8, 1.6, BLACK)
    s.text("side", "SRAEY", (110, 32), 7, RED, "impact", slant=0.25, edge=(20, 20, 22))
    plate(s, "side", 142, 28, 1.15, "103", "RACE", "OPR", fg=RED, hb=WHITE, hf=RED, fb=WHITE, ff=BLACK)
    s.chips("side", [(158, 34), (158, 30), (157, 20), (157, 16.5), (84, 19), (92, 22), (30, 36), (26, 30), (34, 41), (96, 11), (118, 11)], 5)
    s.chips("front", [(-31, 25), (31, 11.6), (-31, 11.6)], 5)
    structure(s, "B", "VANK RACE", RED)
    return s, "VANK", BLACK, RED


def B2():
    pur, yel = (76, 40, 136), (246, 196, 20)
    s = Sheet(pur)
    for v, sd in (("side", 21), ("top", 22), ("front", 23), ("rear", 24)):
        s.noise(v, 0.35, sd)
    s.shards("side", (20, 205, 12, 40), 34, [(106, 74, 176), (52, 28, 98)], 25, (12, 34), 0.8)
    s.poly("side", [(70, 13), (104, 13), (128, 40), (118, 43), (112, 36), (104, 36)], yel)
    s.shards("side", (74, 155, 12, 34), 22, [yel, yel, WHITE], 26, (8, 30), 0.85)
    s.shards("side", (12, 40, 18, 40), 10, [yel, WHITE], 27, (8, 20), 0.7)
    s.poly("side", [(203, 8), (221, 8), (221, 18), (212, 20), (203, 14)], yel)
    s.shards("top", (20, 212, -36, 30), 46, [yel, yel, WHITE, (106, 74, 176), (52, 28, 98)], 28, (10, 32), 0.45)
    s.poly("top", [(150, -30), (176, -14), (170, -10), (186, -4), (158, -8)], yel)
    s.rect("top", 199, 0, 50, 9, pur), s.text("top", "MIDNIGHT", (199, 0), 6.6, yel, "impact", slant=0.15, wide=1.1)
    s.text("top", "MIDNIGHT", (88, -8), 6, yel, "impact", slant=0.15), s.label("top", "NOVA", 104, 12, 14, 5, (110, 200, 60), WHITE)
    for v, x, y in (("top", 176, 14), ("side", 122, 34.5)):  # three rings
        for k in (-1, 0, 1):
            p = (x, y + k * 2.6) if v == "top" else (x + k * 2.6, y)
            for vv in s.views(v):
                a, c = s.map[vv](*p)
                ImageDraw.Draw(s.im[vv]).ellipse([(a - 3) * S, (c - 3) * S, (a + 3) * S, (c + 3) * S], outline=WHITE, width=int(0.8 * S))
    s.text("top", "SEGO", (161, 12), 4, yel, "impact"), s.label("top", "META", 167, 14, 13, 3.6, BLACK, WHITE)
    s.text("side", "MIDNIGHT", (92, 36.5), 8.2, yel, "impact", slant=0.15, wide=1.1, edge=pur)
    plate(s, "side", 142, 26, 1.15, "66", "COMPETITOR", "")
    s.poly("front", [(-46, 0), (46, 0), (46, 16), (30, 12), (14, 12), (-14, 12), (-30, 12), (-46, 16)], yel)
    s.chips("side", [(158, 33), (157, 17), (27, 32), (88, 19), (104, 18), (116, 11), (98, 11)], 6), s.chips("front", [(32, 24), (-32, 24), (30, 12)], 6)
    structure(s, "B", "VANK RACE", RED)
    return s, "VANK", BLACK, RED


def F1():
    blue, red = (28, 62, 158), (212, 28, 38)
    s = Sheet(WHITE)
    s.poly("side", [(10, 22), (10, 46), (30, 48), (44, 47), (40, 36), (26, 30)], red)
    s.poly("side", [(66, 66), (150, 66), (150, 44), (160, 34), (152, 14), (126, 14), (140, 30), (134, 41), (84, 43)], red)
    s.poly("side", [(76, 15), (90, 15), (112, 38), (100, 38)], (24, 30, 60))
    for k in range(4):
        s.poly("side", [(84 + 5 * k, 20 + 4 * k), (98 + 5 * k, 20 + 4 * k), (101 + 5 * k, 23 + 4 * k), (87 + 5 * k, 23 + 4 * k)], blue)
    for v, x, y, sd in (("side", 80, 34, 1), ("side", 152, 32, 2), ("side", 20, 38, 3), ("top", 176, -34, 4), ("top", 192, 14, 5), ("top", 160, 22, 6)):
        check(s, v, x, y, 7, 5, 1.7, blue, 0.3, sd), check(s, v, x, y, 7, 5, 1.7, red, 0.22, sd + 9), check(s, v, x, y, 7, 5, 1.7, BLACK, 0.16, sd + 19)
    s.poly("top", [(70, -26), (70, 26), (118, 26), (118, -26)], BLACK)
    s.poly("top", [(60, 20), (60, 46), (150, 46), (146, 30), (118, 24), (76, 24)], red), s.poly("top", [(60, -20), (60, -46), (150, -46), (146, -30), (118, -24), (76, -24)], red)
    s.shards("top", (78, 108, -16, 16), 12, [WHITE, blue, red], 7, (8, 18), 0.1)
    s.rect("top", 158, 2, 22, 12, blue), s.text("top", "28", (158, 2), 9, WHITE, "impact", wide=1.3)
    s.poly("top", [(148, 20), (148, 36), (172, 30), (164, 20)], BLACK)
    s.text("top", "KNX", (170, -4), 4.4, BLACK, "impact"), s.text("top", "SWAELD", (185, 8), 5.4, blue, "heavy", slant=0.2), s.text("top", "MOTORSPORT", (191, 8), 2.6, BLACK, "heavy")
    s.line("top", [(150, -20), (214, -9)], blue, 1.3), s.line("top", [(150, 28), (208, 20)], blue, 1.3)
    s.text("side", "SWAELD", (156, 38), 3.2, blue, "heavy", slant=0.2)
    s.poly("side", [(107, 16), (133, 16), (133, 35), (107, 35)], WHITE), s.poly("side", [(108, 17), (132, 17), (132, 34), (108, 34)], blue)
    s.text("side", "28", (120, 25.5), 12.5, WHITE, "impact", wide=1.2)
    s.text("side", "SPEED", (207, 21), 3.0, BLACK, "impact")
    s.chips("side", [(145, 28), (145, 23), (150, 18), (142, 18), (96, 41), (30, 33), (24, 27), (96, 11), (112, 11), (128, 11)], 9), s.chips("front", [(-30, 24), (30, 24), (0, 22)], 9)
    structure(s, "F", "SPEED FEAST", WHITE)
    return s, "MOTORSPORT", BLACK, RED


def F2():
    yel = (240, 182, 22)
    s = Sheet(yel)
    s.poly("side", [(84, 44), (140, 44), (166, 38), (204, 38), (221, 30), (221, 0), (150, 0), (156, 20), (146, 34), (130, 40)], BLACK)
    s.poly("side", [(0, 0), (76, 0), (76, 20), (58, 24), (40, 34), (22, 32), (10, 44), (0, 44)], BLACK)
    s.shards("side", (76, 150, 14, 40), 20, [BLACK], 31, (12, 34), 0.7), s.shards("side", (20, 76, 28, 46), 12, [BLACK], 32, (10, 26), 0.5)
    s.shards("side", (150, 206, 16, 36), 9, [yel], 33, (10, 26), 0.35)
    s.poly("top", [(150, 46), (150, 28), (178, 24), (200, 32), (222, 14), (222, 46)], BLACK), s.poly("top", [(150, -46), (150, -28), (178, -24), (200, -32), (222, -14), (222, -46)], BLACK)
    s.poly("top", [(212, -20), (212, 20), (222, 20), (222, -20)], BLACK)
    s.poly("top", [(0, -46), (0, 46), (30, 46), (42, 10), (36, -10), (30, -46)], BLACK)
    for i in range(22):  # halftone
        for j in range(-9, 10):
            r = 1.15 * (1 - i / 22) + 0.1
            if (i + j) % 2 == 0:
                s.dot("top", (151 + i * 1.9, j * 2.0 - 3), r, BLACK)
                if i < 16:
                    s.dot("top", (78 + i * 1.9, j * 2.0), r, BLACK)
    s.shards("top", (152, 205, 12, 30), 12, [BLACK, yel], 34, (10, 26), 0.1), s.shards("top", (152, 205, -30, -14), 12, [BLACK, yel], 35, (10, 26), -0.1)
    s.text("top", "CR", (196, -8), 5, (205, 36, 24), "impact", slant=0.2), s.text("top", "RACING CREW", (201, 0), 2.6, BLACK, "heavy"), s.text("top", "SEGO", (189, -10), 3.2, BLACK, "impact")
    s.text("top", "STEED MOTORSPORT", (112, 0), 3, BLACK, "heavy")
    s.text("side", "STEED", (112, 31), 8.2, BLACK, "impact", slant=0.15, wide=1.25, edge=yel), s.text("side", "MOTORSPORT", (112, 23.4), 3.6, BLACK, "heavy", edge=yel)
    check(s, "side", 84, 20, 4, 6, 3, BLACK, 0.5, 8)
    plate(s, "side", 142, 27, 1.1, "6", "CAR", "RACE", bg=BLACK, fg=WHITE, hb=WHITE, hf=RED, fb=BLACK)
    s.poly("front", [(-46, 0), (46, 0), (46, 40), (-46, 40)], BLACK)
    s.both("front", [(12, 21), (15, 21), (20, 11), (17.5, 11)], yel), s.both("front", [(30, 24), (39, 26), (39, 24.6), (31, 22.6)], yel)
    s.poly("rear", [(-46, 0), (46, 0), (46, 40), (-46, 40)], BLACK), s.poly("rear", [(-20, 28), (20, 28), (17, 22), (-17, 22)], yel)
    s.chips("side", [(158, 32), (210, 24), (28, 30), (24, 36), (98, 11), (118, 11)], 10), s.chips("front", [(-28, 24), (28, 24)], 10)
    structure(s, "F", "SPEED FEAST", WHITE)
    return s, "MOTORSPORT", BLACK, RED


def G1():
    red, blue = (214, 24, 34), (36, 66, 170)
    s = Sheet(WHITE)
    s.poly("side", [(76, 10), (128, 10), (104, 26), (76, 21)], red)
    s.poly("side", [(132, 45), (150, 45), (204, 40), (221, 31), (221, 27), (200, 36), (160, 39)], red)
    s.poly("side", [(82, 66), (104, 66), (104, 42), (82, 42)], red), s.poly("side", [(104, 66), (134, 66), (138, 40), (122, 37), (104, 42)], BLACK), s.poly("side", [(120, 38), (134, 41), (136, 45), (120, 45)], red)
    s.poly("side", [(38, 62), (46, 62), (26, 40), (20, 40)], blue), s.poly("side", [(48, 62), (52, 62), (32, 38), (28, 38)], red)
    s.poly("side", [(8, 24), (28, 34), (22, 24)], blue), s.poly("side", [(8, 20), (26, 24), (22, 19)], red)
    s.poly("top", [(70, -46), (70, 46), (92, 46), (92, -46)], red), s.poly("top", [(56, -46), (56, 46), (70, 46), (70, -46)], BLACK)
    s.poly("top", [(148, -34), (148, -24), (218, -12), (218, -20), (190, -30)], red), s.poly("top", [(148, 34), (148, 24), (218, 12), (218, 20), (190, 30)], red)
    s.poly("top", [(20, -46), (20, -36), (52, -20), (52, -28)], blue), s.poly("top", [(20, 46), (20, 36), (52, 20), (52, 28)], blue)
    s.label("top", "CB", 108, -6, 13, 9, red, WHITE, "black"), s.text("top", "ENDURANCE", (118, 6), 2.8, BLACK, "heavy"), s.text("top", "LAGAT TEAM", (100, 12), 2.8, BLACK, "heavy")
    s.label("top", "CB", 194, -6, 13, 8, red, WHITE, "black"), s.text("top", "LAGAT RACING", (202, 0), 2.6, BLACK, "heavy"), s.text("top", "NOVA", (180, 14), 3.4, (90, 40, 140), "impact"), s.text("top", "AXON", (172, 0), 3, BLACK, "impact")
    plate(s, "side", 141, 26.5, 1.3, "30", "HIDDEN", "REALM", hb=BLACK, fb=BLACK)
    s.label("L", "C", 116.4, 33.5, 8.6, 10.5, BLACK, WHITE, "black"), s.label("L", "B", 107.8, 33.5, 8.6, 10.5, red, WHITE, "black")
    s.label("R", "C", 107.8, 33.5, 8.6, 10.5, BLACK, WHITE, "black"), s.label("R", "B", 116.4, 33.5, 8.6, 10.5, red, WHITE, "black")
    s.text("side", "LAGAT TRANSITION", (108, 25), 2.8, BLACK, "heavy"), s.text("side", "NATION", (106, 21), 2.8, BLACK, "heavy")
    s.text("side", "GLUTTON", (56, 41.3), 4.4, BLACK, "impact"), s.text("side", "HOTWHEEL CREW", (54, 37), 2.0, BLACK, "heavy")
    s.poly("side", [(158, 14), (166, 14), (160, 22)], BLACK)
    s.chips("side", [(158, 33), (24, 30), (33, 40), (158, 28), (210, 19), (96, 11), (116, 11)], 12), s.chips("front", [(32, 25.5), (-32, 25.5)], 12)
    s.poly("rear", [(-46, 26), (46, 26), (46, 22), (-46, 22)], red)
    structure(s, "G", "N-GESTANCE", RED)
    return s, "ENDURANCE", BLACK, RED


def G2():
    gold, lime = (232, 176, 28), (110, 214, 40)
    s = Sheet(WHITE)
    s.poly("side", [(10, 24), (10, 42), (40, 44), (82, 40), (130, 41), (120, 36), (134, 34), (112, 26), (122, 24), (92, 20), (76, 24), (60, 36), (36, 34)], gold)
    s.line("side", [(10, 42.6), (40, 44.6), (82, 40.6), (132, 41.6), (121, 36.4), (136, 34.2), (113, 26.2)], BLACK, 0.7)
    s.poly("side", [(160, 38), (188, 44), (178, 39), (212, 34), (190, 34), (198, 30), (166, 34)], gold), s.line("side", [(160, 38), (188, 44), (178, 39), (212, 34)], BLACK, 0.5)
    s.poly("top", [(54, -46), (54, 46), (124, 46), (124, -46)], BLACK)
    s.poly("top", [(54, 27), (54, 46), (124, 46), (124, 27)], WHITE), s.poly("top", [(54, -27), (54, -46), (124, -46), (124, -27)], WHITE)
    s.rect("top", 100, -6, 22, 12, lime), s.text("top", "16", (100, -6), 9, BLACK, "impact", wide=1.3), s.text("top", "NITROUS", (92, 13), 4, WHITE, "impact", slant=0.2), s.text("top", "X-FACTOR", (112, 6), 3.2, WHITE, "heavy")
    for q in (-1, 1):
        s.poly("top", [(150, q * 20), (168, q * 27), (162, q * 22), (190, q * 30), (208, q * 26), (184, q * 21), (190, q * 17), (166, q * 16)], gold)
        s.line("top", [(150, q * 20), (168, q * 27), (162, q * 22), (190, q * 30), (208, q * 26)], BLACK, 0.5)
    s.text("top", "FOLL", (192, 0), 7.5, BLACK, "black", slant=0.35, wide=1.2), s.text("top", "ZOOM DRIVE", (202, -2), 3.2, BLACK, "impact")
    s.text("top", "88", (164, -14), 5.5, BLACK, "impact"), s.text("top", "XX", (174, -2), 3.6, BLACK, "impact"), s.label("top", "TEAM", 168, 0, 9, 3, RED, WHITE)
    s.text("side", "88", (134, 29), 12, BLACK, "impact", edge=gold), s.text("side", "SCENTINU", (106, 29), 5.6, BLACK, "impact"), s.text("side", "SCENARIO", (152, 25), 4.0, BLACK, "impact", wide=0.7)
    s.text("side", "FOLL", (110, 19.6), 6.4, BLACK, "black", slant=0.35, wide=1.15), s.text("side", "XX", (103, 36), 4, RED, "impact"), s.label("side", "TEAM", 124, 38.5, 10, 4.4, RED, WHITE)
    s.text("side", "FALL", (80, 32), 3.4, BLACK, "impact"), s.text("side", "XP", (50, 47), 4, BLACK, "impact"), s.text("side", "GRIP", (30, 41), 3.6, (30, 150, 70), "impact")
    s.poly("front", [(28, 26), (33, 26), (30, 21), (35, 21), (27, 13), (29, 19), (25, 19)], gold)
    s.chips("side", [(158, 32), (27, 36), (158, 19), (92, 40), (82, 27), (96, 11), (118, 11), (210, 20)], 14), s.chips("front", [(-32, 25), (32, 28)], 14)
    structure(s, "G", "N-HERTANCE", RED)
    return s, "ENDURANCE", BLACK, RED


def paint(n):
    s, wing, mirror, end = globals()[n]()
    rng = np.random.default_rng(sum(map(ord, n)))
    for k in s.im:  # road dust low down and behind the wheels, light wear everywhere
        a = np.asarray(s.im[k], np.float32)
        H, W = a.shape[:2]
        soft = lambda q, z: np.asarray(Image.fromarray(rng.integers(0, 255, q, np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255 * z
        fine = 0.6 * soft((40, 90), 1) + 0.4 * soft((160, 400), 1)
        if k in "LR" or k in ("front", "rear"):
            z = 65.5 - np.arange(H)[:, None] / S
            low = np.clip((25 - z) / 17, 0, 1) ** 1.5 * (0.5 if k in "LR" else 0.35)
            if k in "LR":
                x = np.arange(W)[None] / S
                x = 1 + L - x if k == "L" else x - 1
                for wx in cars.WHEELS:
                    low = np.maximum(low, 0.55 * np.exp(-((x - wx + 23) / 9) ** 2) * np.clip((34 - z) / 22, 0, 1))
        else:
            low = np.zeros((H, W), np.float32) + 0.05
        m = np.clip(low * (0.35 + 1.1 * fine) + 0.05 * fine, 0, 0.5)[..., None]
        s.im[k] = Image.fromarray(np.clip(a * (1 - m) + np.array([112, 100, 84], np.float32) * m, 0, 255).astype("uint8"))
    im = Image.new("RGB", (int(SW * S), int(SH * S)), BLACK)
    for k, (x, y) in s.at.items():
        im.paste(s.im[k], (x * S, y * S))
    d = ImageDraw.Draw(im)
    for k, c in (("black", (18, 18, 20)), ("dark", (24, 24, 26)), ("mirror", mirror if n[0] == "M" else BLACK), ("end", end if n == "M1" else BLACK)):
        x, y = PLAIN[k]
        d.rectangle([(x - 4) * S, (y - 5) * S, (x + 4) * S, (y + 5) * S], fill=c)
    if n == "M1":
        x, y = PLAIN["mirror"]
        d.rectangle([(x - 4) * S, (y - 5) * S, (x + 4) * S, (y + 5) * S], fill=RED)
    d.rectangle([184 * S, 224 * S, SW * S, 263 * S], fill=(12, 12, 13))
    wheel(im, d)
    x, y, w, h = WING_AT
    d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], fill=(20, 20, 22))
    f = ImageFont.truetype(F["heavy"][0], int((3.6 if len(wing) < 8 else 2.5) * S), index=8)
    g = Image.new("L", (int(w * S), int(h * S)))
    ImageDraw.Draw(g).text((g.width / 2, g.height / 2), wing, font=f, fill=255, anchor="mm")
    im.paste((226, 228, 232), (int(x * S), int(y * S)), g)  # reads from the front
    im.resize((int(SW * 9), int(SH * 9)), Image.LANCZOS).save(os.path.join(cars.HERE, "tex", f"car_{n}.jpg"), quality=92)


def hump(u, w):
    """A rounded ridge that ends at a distance w: a long tail would show as contour lines in eight bits."""
    return np.where(np.abs(u) < w, (0.5 + 0.5 * np.cos(np.pi * np.clip(u / w, -1, 1))) ** 1.5, 0)


def relief(b):
    """tex/car_<body>_relief.png: red = height (grilles, gaps and seals lie deeper; creases of the sheet metal), green = roughness (glass and lamps are glossy)."""
    s = Sheet((255, 255, 255))
    structure(s, b, "", WHITE)
    size = (int(SW * S), int(SH * S))
    im = Image.new("RGB", size, (255, 255, 255))
    for k, (x, y) in s.at.items():
        im.paste(s.im[k], (x * S, y * S))
    a = np.asarray(im).astype(int)
    h, r = np.full(a.shape[:2], 0.80, np.float32), np.full(a.shape[:2], 0.24, np.float32)
    for c, hh, rr in ((BLACK, 0.40, 0.60), (MESH, 0.62, 0.45), ((58, 60, 66), 0.62, 0.4), ((92, 95, 102), 0.70, 0.3), (SEAL, 0.70, 0.50), (GAP, 0.35, 0.7), (RIVET, 0.95, 0.35), (CHROME, 0.72, 0.10), (GLASS, 0.74, 0.04), ((24, 25, 29), 0.74, 0.04), ((38, 39, 44), 0.76, 0.06),
                      ((22, 23, 26), 0.72, 0.05), ((30, 31, 35), 0.72, 0.05), ((95, 100, 108), 0.76, 0.05), ((225, 230, 238), 0.78, 0.05), ((92, 96, 104), 0.76, 0.10), ((120, 8, 14), 0.74, 0.08), ((235, 30, 36), 0.76, 0.08), ((214, 216, 220), 0.76, 0.35)):
        m = np.abs(a - np.array(c)).sum(-1) < 3
        h[m], r[m] = hh, rr
    im = Image.fromarray(np.dstack([h, r, 0 * h]).__mul__(255).astype("uint8")).resize((int(SW * 9), int(SH * 9)), Image.LANCZOS)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.7)), np.float32) / 255
    h = a[..., 0]
    d = BODY[b]
    sh = curve(d["sh"])
    for y0, sgn in ((0, -1), (66, 1)):  # creases along the flank: a ridge under the shoulder, a scoop above the sill
        X = np.arange(222 * 9) / 9
        x = 1 + L - X if sgn < 0 else X - 1
        z = 65.5 - np.arange(66 * 9)[:, None] / 9
        fade = np.clip((x - 24) / 20, 0, 1) * np.clip((203 - x) / 20, 0, 1)
        u, v = z - (np.array([float(sh(q)) for q in x]) - 7.2), z - (20.5 + 0.045 * (150 - x))
        bend = 0.16 * hump(u, np.where(u > 0, 1.8, 3.8)) - 0.13 * hump(v, 3.4)
        h[y0 * 9:(y0 + 66) * 9, :222 * 9] += bend * fade
    X, Y = np.arange(222 * 9) / 9 - 1, np.abs(46 - np.arange(92 * 9)[:, None] / 9)  # two power bulges on the bonnet
    u = Y - (18.5 - 0.07 * (X - d["xw"]))
    h[132 * 9:224 * 9, :222 * 9] += 0.17 * hump(u, np.where(u > 0, 1.7, 3.6)) * np.clip((X - d["xw"] - 8) / 10, 0, 1) * np.clip((204 - X) / 10, 0, 1)
    h[:] = np.clip(h, 0, 1)
    a[..., 0] += np.random.default_rng(1).uniform(-0.5, 0.5, h.shape) / 255
    Image.fromarray((np.clip(a, 0, 1) * 255).round().astype("uint8")).save(os.path.join(cars.HERE, "tex", f"car_{b}_relief.png"))


def carton():
    k = 4
    im = Image.new("RGB", (375 * k, 255 * k), (232, 233, 235))
    d = ImageDraw.Draw(im)
    f = lambda h, n="heavy": ImageFont.truetype(F[n][0], int(h * k), index=F[n][1])
    t = lambda x, y, s, h, c=BLACK, n="heavy": d.text((x * k, y * k), s, font=f(h, n), fill=c, anchor="mm")
    t(125, 46, "Drift Racing", 26, n="black")
    for x, a, b in ((60, "2.4GHz", "RADIO CONTROL"), (105, "14+", "AGES"), (145, "4WD", "4-WHEEL DRIVE"), (190, "16", "MINS PLAY TIME")):
        t(x, 74, a, 10), t(x, 83, b, 4.6)
    t(125, 106, "ALLOY BODY SHELL", 8)
    d.rectangle([188 * k, 8 * k, 242 * k, 26 * k], fill=(236, 214, 30)), t(215, 17, "WARNING", 8)
    d.rectangle([0, 130 * k, 250 * k, 255 * k], fill=(26, 24, 44))
    for i in range(125):  # night street on the lid
        d.line([(0, (130 + i) * k), (250 * k, (130 + i) * k)], fill=(26 + i // 4, 24 + i // 8, 44 + i // 3), width=k)
    r = random.Random(2)
    for _ in range(60):
        x, y, q = r.uniform(0, 250), r.uniform(140, 190), r.uniform(1, 4)
        d.ellipse([(x - q) * k, (y - q) * k, (x + q) * k, (y + q) * k], fill=r.choice([(150, 90, 60), (90, 60, 120), (60, 80, 130), (190, 140, 80)]))
    d.rectangle([0, 130 * k, 250 * k, 152 * k], fill=(232, 233, 235)), t(80, 141, "Drift Racing", 17, n="black")
    t(66, 238, "ALLOY BODY SHELL", 9, WHITE)
    for n, x, y, w in (("M2", 178, 190, 120), ("G2", 78, 200, 126)):  # side views from the sheets
        a = Image.open(os.path.join(cars.HERE, "tex", f"car_{n}.jpg")).crop((0, 6 * 9, 222 * 9, 66 * 9))
        m = Image.new("L", a.size)
        b = BODY[n[0]]
        q = np.linspace(10, 217, 80)
        p = [((1 + L - x) * 9, (65.5 - z) * 9 - 54) for x, z in list(zip(q, curve(b["top"])(q))) + [(217, 9), (10, 9)]]
        ImageDraw.Draw(m).polygon(p, fill=255)
        for wx in cars.WHEELS:
            c = Image.open(os.path.join(cars.HERE, "tex", f"car_{n}.jpg")).crop((185 * 9, 225 * 9, 221 * 9, 262 * 9)).resize((300, 300))
            wm = Image.new("L", (300, 300))
            ImageDraw.Draw(wm).ellipse([0, 0, 299, 299], fill=255)
            q0 = (int((1 + L - wx) * 9 - 150), int((65.5 - 16.6) * 9 - 54 - 150))
            a2 = Image.new("RGB", (a.width, a.height + 60)); a2.paste(a, (0, 0)); m2 = Image.new("L", a2.size); m2.paste(m, (0, 0))
            a2.paste(c, q0, wm), m2.paste(255, q0, wm)
            a, m = a2, m2
        s = (w * k, int(w * k * a.height / a.width))
        im.paste(a.resize(s, Image.LANCZOS), (int((x - w / 2) * k), int(y * k - s[1] / 2)), m.resize(s, Image.LANCZOS))
    d.rectangle([250 * k, 0, 375 * k, 130 * k], fill=(224, 225, 228)), t(312, 14, "Drift Racing", 14, n="black")
    for i, n in enumerate(("B2", "M2", "M1", "F2")):
        a = Image.open(os.path.join(cars.HERE, "tex", f"car_{n}.jpg")).crop((60 * 9, 8 * 9, 142 * 9, 60 * 9)).resize((50 * k, 42 * k))
        im.paste(a, ((260 + 55 * (i % 2)) * k, (24 + 46 * (i // 2)) * k))
    t(312, 121, "4WD DRIFT RACE R/C CAR", 6)
    im.save(os.path.join(cars.HERE, "tex", "carton.jpg"), quality=90)


if __name__ == "__main__":
    todo = [a for a in sys.argv[1:] if a in cars.NAMES] or cars.NAMES
    with ProcessPoolExecutor(8) as ex:
        list(ex.map(paint, todo))
        list(ex.map(relief, "MBFG"))
    carton()
