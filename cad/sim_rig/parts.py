"""Solids of the sim-rig scene -> build/parts.npz (read by scene.py in Blender).

Run:  ../.venv/bin/python parts.py      then: see README.md
"""

import json
import math
import os
import sys

import numpy as np
from manifold3d import CrossSection, FillRule, Manifold, OpType
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import cluster_low as low
import p4_cluster as pc  # read only: where its screws and its screen are
from dims import *

FRONT_Y = pc.SCREW_Y - HOLE_BACK  # the body's front face
AX = TOP_Z - AXIS_BELOW_TOP  # the shaft's height
RIM_Y = FRONT_Y - RIM_AHEAD
FLOOR = AX - AXIS_FLOOR
PARTS = []


def put(name, m, mat, group="fixed", smooth=30):
    """group: fixed, wheel, cluster, or a monitor's name."""
    if isinstance(m, (list, tuple)):
        m = union(m)
    assert not m.is_empty(), name
    PARTS.append((name, m, mat, group, smooth))
    return m


def union(ms):
    return Manifold.batch_boolean(list(ms), OpType.Add)


def box(x0, y0, z0, x1, y1, z1):
    return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def sect(pts):
    return CrossSection([[(float(a), float(b)) for a, b in pts]], FillRule.NonZero)


def along_y(cs, y0, y1):
    """Section in (x, z), pulled from y0 to y1."""
    return Manifold.extrude(cs, y1 - y0).rotate([90, 0, 0]).translate([0, y1, 0])


def along_x(cs, x0, x1):
    """Section in (y, z)."""
    return Manifold.extrude(cs, x1 - x0).transform([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0]])


def lathe(prof, seg=64):
    """(distance in front of the body, radius) round the shaft."""
    pts = [(0.0, prof[0][0])] + [(r, d) for d, r in prof] + [(0.0, prof[-1][0])]
    cs = CrossSection([pts], FillRule.NonZero) if 0 else sect(pts)
    return Manifold.revolve(cs, seg).rotate([90, 0, 0]).translate([0, FRONT_Y, AX])


def disc(x, z, r, d0, d1, r1=None, seg=32):
    """Cylinder parallel to the shaft, between distances d0 and d1 in front of the body."""
    return Manifold.cylinder(d1 - d0, r, r if r1 is None else r1, seg).rotate([90, 0, 0]).translate([x, FRONT_Y - d0, AX + z])


def face(cs, d0, d1):
    """Section in the wheel's plane (x, z from the shaft)."""
    return along_y(cs, FRONT_Y - d1, FRONT_Y - d0).translate([0, 0, AX])


def mirror(pts):
    return list(pts) + [(-x, z) for x, z in reversed(pts) if x]


def pillow(*pts):
    return Manifold.batch_hull([Manifold.sphere(r, 20).translate([x, y, z]) for x, y, z, r in pts])



# ---- R5 Pro: the manual's front, side and top outlines, pulled through each other ------------
def base():
    L = BASE_L
    q = [(0, 59), (23.8, 59), (26.8, 61.3), (45.3, 61.3), (60.1, 46.9), (60.1, 45), (50.9, 32.7), (63.5, 24.9)]
    outline = q + [(x, -z) for x, z in reversed(q)]
    outline = outline + [(-x, z) for x, z in reversed(outline) if x]
    body = along_y(sect(outline), 0, L)
    side = [(0, 52.4), (13.3, 60.0), (78.7, 61.2), (101.4, 60.0), (L, 56.6)]
    body ^= along_x(sect(side + [(y, -z) for y, z in reversed(side)]), -100, 100)
    top = [(0, 53.1), (10, 62), (17, 63.45), (78.7, 63.45), (95.8, 62.6), (L, 54)]
    body ^= Manifold.extrude(sect([(x, y) for y, x in top] + [(-x, y) for y, x in reversed(top)]), 200).translate([0, 0, -100])
    body ^= Manifold.cylinder(L, 53, 53 + 0.95 * L, 96).rotate([-90, 0, 0])
    body ^= Manifold.cylinder(L, 62.6 + 0.98 * L, 62.6, 96).rotate([-90, 0, 0])
    # The channel between the pads falls away to the front, top and bottom.
    ramp = []
    for y, pts in ((-1, [(11.3, 48.5), (16.9, 52.7), (27.5, 62)]), (21, [(22.0, 59.0), (23.8, 59.01), (26.8, 62)])):
        ramp.append(along_y(sect(mirror(pts)[::-1]), y, y + 0.01))
    ramp = Manifold.batch_hull(ramp)
    body -= ramp + ramp.mirror([0, 0, 1])
    ribs = [(-16.9, -13.4, -9.0, -8.8), (-6.0, -5.8, -1.7, -1.5), (1.5, 1.7, 5.8, 6.0), (8.8, 9.0, 13.4, 16.9)]
    fins = union([along_y(sect([(a, 48), (d, 48), (c, 61.1), (b, 61.1)]), 1.5, 99) for a, b, c, d in ribs])
    gaps = union([box(a, 1, 50.8, b, 99, 70) for a, b in ((-8.9, -5.9), (-1.6, 1.6), (5.9, 8.9))])
    body = (body - gaps) + (fins ^ along_x(sect([(0, 40), (0, 56), (3, 60.4)] + side[2:] + [(L, 40)]), -30, 30))
    cut = [box(s * 61.25 - 2.3, 6, z - 2.35, s * 61.25 + 2.3, 104, z + 2.35) for s in (-1, 1) for z in (-14.6, -7.2, 0, 7.2, 14.6)]
    cut += [Manifold.cylinder(14, 3, 3, 24).rotate([-90, 0, 0]).translate([x, -1, z]) for x in (-32.5, 32.5) for z in (-32.5, 32.5)]
    cut += [Manifold.cylinder(20, 1.5, 1.5, 20).translate([s * HOLE_PITCH / 2, HOLE_BACK, 50]) for s in (-1, 1)]
    # The round seam of the front cover, and the one near the back.
    cut.append(Manifold.cylinder(1.4, 37.4, 37.4, 72).rotate([-90, 0, 0]).translate([0, -0.6, 0]) - Manifold.cylinder(9, 36.6, 36.6, 72).rotate([-90, 0, 0]).translate([0, -4, 0]))
    body -= union(cut)
    seam = along_y(sect(outline).offset(5) - sect(outline).offset(-0.5), 78.5, 78.9)
    return (body - seam).translate([0, FRONT_Y, AX])


# ---- wheel -----------------------------------------------------------------------------
def traced():
    polys = [np.array(p) for p in json.load(open(os.path.join(HERE, "data", "rim_outline.json")))]
    area = lambda p: 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))
    polys.sort(key=lambda p: -abs(area(p)))
    ccw = lambda p: p if area(p) > 0 else p[::-1]
    solid = sect(ccw(polys[0]))
    windows = [sect(ccw(p)) for p in polys[1:]]
    return solid, windows


def grips(solid, windows):
    """Rubber over the plate: the traced outline blown up to GRIP_T, round at the edges."""
    px = lambda pts: sect([((x - 701) * 0.2201, -(y - 374) * 0.2201) for x, y in pts][::-1])
    region = px([(0, 60), (158, 95), (243, 157), (262, 290), (325, 302), (318, 440), (232, 452), (228, 688), (314, 690), (308, 840), (0, 840)])
    rim = solid
    for w in windows:
        rim -= w
    left = rim ^ region
    s, x0, z0 = 0.5, -150.0, -100.0
    nx, nz = 190, 400
    from PIL import Image, ImageDraw
    im = Image.new("1", (nx, nz))
    for p in left.to_polygons():
        ImageDraw.Draw(im).polygon([((x - x0) / s, (z - z0) / s) for x, z in np.asarray(p)], fill=1)
    a = np.asarray(im)
    d = (ndimage.distance_transform_edt(a) - ndimage.distance_transform_edt(~a)) * s
    d = ndimage.gaussian_filter(d, 1.5)
    W, H = 14.5, GRIP_T / 2

    def f(x, y, z):  # z is the grip's thickness here
        i, j = min(max((y - z0) / s, 0), nz - 1.001), min(max((x - x0) / s, 0), nx - 1.001)
        a, b = int(i), int(j)
        u, v = i - a, j - b
        e = (d[a, b] * (1 - v) + d[a, b + 1] * v) * (1 - u) + (d[a + 1, b] * (1 - v) + d[a + 1, b + 1] * v) * u
        return W - math.hypot(W - min(e, W), z * W / H)

    g = Manifold.level_set(f, [-145, -97, -19, -70, 75, 19], 2.4).simplify(0.06)
    g = g.rotate([90, 0, 0]).translate([0, RIM_Y, AX])
    return g + g.mirror([1, 0, 0])


def wheel():
    solid, windows = traced()
    big = [w for w in windows if w.area() > 3000]
    plate = solid
    for w in windows:
        plate -= w
    d = RIM_AHEAD
    G = "wheel"
    put("rim_plate", face(plate, d - PLATE_T / 2, d + PLATE_T / 2), "rim", G)
    put("rim_grips", grips(solid, windows), "rubber", G, 180)
    put("wheel_hub", [lathe([(29, 30), (34, 30)]), lathe([(34, 35.2), (34.8, 36), (66.2, 36), (67, 35.2)]), lathe([(66.9, 33), (85.6, 33)]), lathe([(85.5, 42), (87, 44), (d - 13, 45)])], "plastic", G)
    half = [(0, 45.3), (27.1, 45.1), (33.6, 38.8), (57.0, 44.5), (73, 34), (75, 19.5), (71, 12), (74, -12), (78, -17.7), (77, -34), (66, -37.5), (56, -38), (50, -58), (35, -62), (20, -56), (0, -50)]
    shell = sect(mirror(half)[::-1])
    box_ = face(shell, d - 24, d - PLATE_T / 2 - 0.1)
    pods = union([face(shell.offset(-0.4) ^ w.offset(-0.7), d - 8, d + 1.5) for w in big])
    put("wheel_electronics", box_ + pods, "plastic", G)
    caps, ring = [], []
    buttons = dict(N=(-67.8, 26.3), WIP=(-53.2, 33.2), BOX=(53.2, 33.2), P=(67.8, 26.3), CAM=(-67.5, -29.4), R=(67.5, -29.4),
                   FL=(-31.9, 22.5), PL=(31.7, 22.5), Y=(58.3, 11.8), X=(47.9, 1.5), B=(68.7, 1.5), A=(58.3, -9.0))
    for x, z in buttons.values():
        caps.append(disc(x, z, 4.4, d - 6, d + 3.4) + disc(x, z, 4.4, d + 3.4, d + 4.2, 3.6))
    for x, z, w, h in ((-8, -40, 10, 6), (7.7, -40, 10, 6), (0, -52, 13, 6), (0, -64, 13, 6)):
        caps.append(face(CrossSection.square([w, h], True).offset(-1).offset(1).translate([x, z]), d - 6, d + 3.4))
    cross = (CrossSection.square([27, 7.4], True) + CrossSection.square([7.4, 27], True)).translate([-59.1, 1.2])
    caps.append(face(cross, d - 6, d + 3.6))
    badge = sect(mirror([(0, 15.5), (14.6, 15.5), (17.6, 3), (8, -15.6), (0, -15.6)])[::-1])
    caps.append(face(badge, d - 6, d + 3) + face(badge.offset(-1.4), d + 3, d + 3.8))
    for s in (-1, 1):
        caps.append(disc(s * 39.4, -46.8, 8.6, d, d + 9.5) + disc(s * 39.4, -46.8, 8.6, d + 9.5, d + 10.8, 6.5))
        ring.append(disc(s * 39.4, -46.8, 13.2, d - 10, d + 6, seg=48) + disc(s * 39.4, -46.8, 13.2, d + 6, d + 7, 12.2, 48))
    put("wheel_buttons", caps, "gloss", G)
    put("wheel_knobs", ring, "plastic", G)
    put("wheel_screws", [disc(27.5 * math.cos(a), 27.5 * math.sin(a), 4.6, d, d + 2.6) - disc(27.5 * math.cos(a), 27.5 * math.sin(a), 1.6, d + 1, d + 4, seg=6) for a in np.radians(range(0, 360, 60))], "gloss", G)
    paddles = []
    for s in (-1, 1):
        p = [(58, 44), (72, 55), (88, 56), (100, 40), (106, 15), (104, -12), (94, -33), (80, -40), (62, -30)]
        p = [(s * x, z) for x, z in p]
        paddles.append(face(sect(p if s < 0 else p[::-1]).offset(-3).offset(3), 83, 85))
        arm = [(58, 83), (60, 83), (74, 100), (72, 102)]
        a = Manifold.extrude(sect([(s * x, FRONT_Y - y) for x, y in (arm if s > 0 else arm[::-1])][::-1]), 30).translate([0, 0, AX - 15])
        paddles.append(a)
    put("wheel_paddles", paddles, "plastic", G)
    # Printed lines and the rev lights.
    for s in (-1, 1):
        x, z = np.array([77.4, 62, 48, 38, 30, 24, 20, 17.4]), np.array([-17.7, -19.6, -22.5, -27, -33.5, -42, -51, -59.9])
        n = np.c_[-np.gradient(z), np.gradient(x)]
        n /= np.linalg.norm(n, axis=1)[:, None]
        a, b = np.c_[x, z] + n * 0.9, np.c_[x, z] - n * 0.9
        pts = [(s * u, v) for u, v in np.r_[a, b[::-1]]]
        cs = sect(pts)
        line = face(cs if cs.area() > 1 else sect(pts[::-1]), d + 1.5, d + 1.75)
        put(f"wheel_line_{'LR'[s > 0]}", line - face(plate.offset(0.3), d - 9, d + 9), "white", G)
    led = [(-20.7 + 4.6 * i) for i in range(10)]
    for k, name in enumerate(("green", "yellow", "red")):
        idx = [[0, 1, 2, 3], [4, 5, 6], [7, 8, 9]][k]
        put("led_" + name, [face(CrossSection.square([4.0, 2.4], True).rotate(-led[i] * 0.22).translate([led[i], 41.6 - led[i] ** 2 / 260]), d + 1.4, d + 2.1) for i in idx], "led_" + name, G)
    labels = [(n, x, z, 2.6, d + 4.25) for n, (x, z) in buttons.items()]
    labels += [("RADIO", -39.4, -46.8, 3.2, d + 10.85), ("START", 39.4, -46.8, 3.2, d + 10.85), ("S1", -8, -40, 3, d + 3.45), ("S2", 7.7, -40, 3, d + 3.45),
               ("HOME", 0, -52, 2.9, d + 3.45), ("MENU", 0, -64, 2.9, d + 3.45), ("MOZA", 0, 2.6, 7.0, d + 3.85), ("R A C I N G", 0, -2.6, 2.6, d + 3.85)]
    return labels


# ---- monitors ----------------------------------------------------------------------------
def monitor(name, spec):
    w, h, vw, vh, R = spec
    G = "mon" + name
    z0 = MONITOR_Z

    def sheet(w, z_lo, z_hi, t0, t1, n=1):
        """Slab between depths t0 and t1 behind the face, following the curve."""
        if not R:
            return box(-w / 2, MONITOR_Y + t0, z_lo, w / 2, MONITOR_Y + t1, z_hi)
        a = np.linspace(-1, 1, 33) * math.asin(min(1, w / 2 / R))
        c = MONITOR_Y - R
        p = [((R + t0) * math.sin(t), c + (R + t0) * math.cos(t)) for t in a]
        q = [((R + t1) * math.sin(t), c + (R + t1) * math.cos(t)) for t in a[::-1]]
        return Manifold.extrude(sect(p + q), z_hi - z_lo).translate([0, 0, z_lo])

    lo, hi = z0 - h / 2, z0 + h / 2
    chin = (h - vh) - 8
    v_lo = lo + chin
    back = MONITOR_Y + 14
    case = sheet(w, lo, hi, 0.6, 14) + pillow(*[(x, back + 6, z, 14) for x in (-w * 0.3, w * 0.3) for z in (lo + h * 0.2, hi - h * 0.25)]) + box(-60, back, z0 - 60, 60, MONITOR_Y + 46, z0 + 60)
    put(f"monitor{name}_case", case, "plastic", G)
    # The picture: a grid, so the curved ones stay curved.
    n = 33 if R else 2
    us = np.linspace(-0.5, 0.5, n)
    v, f, uv = [], [], []
    for i, u in enumerate(us):
        x = u * vw
        y = MONITOR_Y - 0.1 if not R else MONITOR_Y - R + math.sqrt(R * R - x * x) - 0.1
        for j, z in enumerate((v_lo, v_lo + vh)):
            v.append((x, y, z))
            uv.append((u + 0.5, float(j)))
        if i:
            a = 2 * i
            f += [(a - 2, a, a + 1), (a - 2, a + 1, a - 1)]
    return dict(name=f"monitor{name}_screen", group=G, v=v, f=f, uv=uv)


# ---- stand, pedals, seat ------------------------------------------------------------------
def tube(pts, r=TUBE_R, bend=90.0, seg=20):
    """Round tube along a path, its corners bent to the given radius."""
    from manifold3d import Mesh
    pts = [np.array(q, float) for q in pts]
    path = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        half = math.acos(max(-1, min(1, float(u @ v)))) / 2
        if half > 1.55:
            path.append(b)
            continue
        t = min(bend / math.tan(half), 0.48 * np.linalg.norm(a - b), 0.48 * np.linalg.norm(c - b))
        R = t * math.tan(half)
        m = (u + v) / np.linalg.norm(u + v)
        o = b + m * R / math.sin(half)
        p0, p1 = b + u * t - o, b + v * t - o
        w = math.pi - 2 * half
        n = max(2, math.ceil(w / math.radians(9)))
        path += [o + (math.sin(w * (1 - k / n)) * p0 + math.sin(w * k / n) * p1) / math.sin(w) for k in range(n + 1)]
    path.append(pts[-1])
    P = np.array(path)
    T = np.gradient(P, axis=0)
    d = np.diff(P, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    T[0], T[-1] = d[0], d[-1]
    T[1:-1] = d[:-1] + d[1:]
    T /= np.linalg.norm(T, axis=1)[:, None]
    e = np.cross(T[0], [0, 0, 1.0] if abs(T[0][2]) < 0.9 else [0, 1.0, 0])
    ring, ang = [], np.linspace(0, 2 * math.pi, seg, endpoint=False)
    for q, t in zip(P, T):
        e = e - (e @ t) * t
        e /= np.linalg.norm(e)
        ring.append(q + r * (np.cos(ang)[:, None] * e + np.sin(ang)[:, None] * np.cross(t, e)))
    n = len(P)
    f = []
    for i in range(n - 1):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            f += [(a, b, b + seg), (a, b + seg, a + seg)]
    f += [(0, k + 1, k) for k in range(1, seg - 1)] + [((n - 1) * seg, (n - 1) * seg + k, (n - 1) * seg + k + 1) for k in range(1, seg - 1)]
    return Manifold(Mesh(np.concatenate(ring).astype(np.float32), np.array(f, np.uint32)))


def both(m):
    return m + m.mirror([1, 0, 0])


def curve(pts):
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(*zip(*pts))


PANEL, QX, QT = 125.0, 50.0, 75.0  # the quilted middle: half width, and one diamond


def upholster(width, rows, front, rear, quilt, edge=(52.0, 60.0), nx=8, corner=70.0, round0=40.0):
    """A padded part as one smooth skin. rows: stations along it; width(t): half width; front(x, t), rear(t):
    heights over the middle plane; quilt: the diamonds' range of t. The mesh follows the diamonds' seams."""
    from manifold3d import Mesh
    t0, t1 = rows[0], rows[-1]
    phi = np.sin(np.linspace(0, math.pi / 2, 15))[1:]
    flat = np.linspace(-1, 1, 2 * int(PANEL / QX * nx) + 1)
    rnd = lambda e, r: np.sqrt(np.maximum(0, 1 - (1 - np.clip(e / r, 0, 1)) ** 2))
    V, H = [], []
    flat_w = width
    width = lambda t: flat_w(t) - corner * (1 - rnd(min(t - t0 + round0, t1 - t), corner))
    for t in rows:
        w = float(width(t))
        c = min(PANEL, 0.72 * w)
        x = np.r_[-(c + (w - c) * phi[::-1]), c * flat, c + (w - c) * phi]
        k = rnd(w - np.abs(x), edge[0]) * rnd(np.array(min(t - t0, t1 - t)), edge[1])
        u, v = x / QX, (t - quilt[0]) / QT
        dia = np.abs(np.sin(math.pi * (u + v)) * np.sin(math.pi * (u - v))) ** 0.45 * 8 - 8
        on = (np.abs(x) < PANEL - 0.1) & (quilt[0] - 0.1 < t < quilt[1] + 0.1)
        h = front(np.abs(x), t) + np.where(on, dia, 0)
        h = np.where(np.abs(np.abs(x) - c) < 0.1, h - 6, h)  # seams beside and across the panel
        if min(abs(t - quilt[0]), abs(t - quilt[1])) < 0.1:
            h = np.where(np.abs(x) < c, h - 5, h)
        V.append((x, np.full(len(x), t), h * k))
        H.append((x, np.full(len(x), t), -rear(t) * k))
    n, m = len(rows), len(V[0][0])
    top, bot = (np.array(q).transpose(0, 2, 1).reshape(-1, 3) for q in (V, H))
    vert = np.r_[top, bot]
    f = []
    for i in range(n - 1):
        for j in range(m - 1):
            a, b, c, d = i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j
            f += [(a, b, c), (a, c, d)] if vert[a][2] + vert[c][2] <= vert[b][2] + vert[d][2] else [(a, b, d), (b, c, d)]
            f += [(n * m + a, n * m + c, n * m + b), (n * m + a, n * m + d, n * m + c)]
    # The rim, where both skins meet in one line, is closed by joining equal points.
    uniq, inv = np.unique(np.round(vert, 3), axis=0, return_inverse=True)
    f = inv.reshape(-1)[np.array(f)]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    solid = Manifold(Mesh(uniq.astype(np.float32), f.astype(np.uint32)))
    assert solid.volume() > 0, solid.status()
    return solid, lambda x, t: float(front(np.array(abs(x)), t) * rnd(float(width(t)) - abs(x), edge[0]) * rnd(min(t - t0, t1 - t), edge[1]))


def stations(t1, quilt, seams=(), step=13.0, ends=60.0, nt=8):
    e = ends * (1 - np.cos(np.linspace(0, math.pi / 2, 11)))
    knots = [ends, *quilt, *seams, t1 - ends]
    r = list(e)
    for a, b in zip(sorted(knots), sorted(knots)[1:]):
        d = QT / 2 / nt if abs(a - quilt[0]) < 0.1 else step
        r += list(np.linspace(a, b, max(1, round((b - a) / d)) + 1)[1:])
    return np.array(r + list(t1 - e[::-1])[1:])


def stand():
    F = FLOOR
    X = RIG_OUT / 2 - TUBE_R
    # One tube a side: hoop under the wheel, down to the floor in front, back under the seat, round behind it.
    apex = (168.0, F + DECK - 30)
    rear, front = -917 + TUBE_R, 585.0  # the bend at the floor takes its corner off: 1420 over all
    side = tube([(0, *apex), (X, *apex), (X, front, F + 30), (X, -690, F + 150), (X - 10, rear, F + 45), (0, rear, F + 45)], bend=95)
    b = side.bounding_box()
    print("stand: length %.0f, width %.0f" % (b[4] - b[1], 2 * b[3]))
    put("stand_tubes", both(side), "tube", smooth=50)
    hoop = tube([(X, 285, F + 440), (X, 470, F + 480), (X, 470, F + HOOP_TOP - TUBE_R), (0, 470, F + HOOP_TOP - TUBE_R)], bend=95)
    put("stand_hoop", both(hoop), "tube", smooth=50)
    rail = lambda y: F + 30 + 120 * (front - y) / (front + 690)
    ring = lambda y, z: Manifold.cylinder(3, TUBE_R + 0.8, TUBE_R + 0.8, 40).rotate([-90, 0, 0]).translate([X, y, z])
    put("stand_joints", both(ring(40, rail(40)) + tube([(X, 250, F + DECK - 30 - 82 * 1.367), (X, 320, F + DECK - 30 - 152 * 1.367)], TUBE_R + 2.5)), "plastic")
    put("stand_feet", [Manifold.cylinder(18, 30, 26, 32).translate([s * x, y, F]) for s in (-1, 1) for x, y in ((X - 60, -900), (X, 390))], "plastic")
    deck = AX - BASE_H / 2
    plate = sect([(-100, 5), (100, 5), (100, 110), (70, 150), (-70, 150), (-100, 110)])
    slots = [CrossSection.square([26, 7], True).offset(-3.4).offset(3.4).rotate(a).translate([x, y]) for x, y, a in ((-70, 35, 0), (70, 35, 0), (-70, 60, 90), (70, 60, 90), (-30, 25, 0), (30, 25, 0), (-35, 120, 45), (35, 120, -45), (0, 135, 0))]
    for q in slots:
        plate -= q
    brk = along_x(sect([(40, deck - 8), (40, deck - 40), (95, deck - 56), (172, deck - 56), (172, deck - 20), (150, deck - 8)]), 52, 58)
    put("stand_deck", [Manifold.extrude(plate, 8).translate([0, 0, deck - 8]), both(brk), box(-62, 140, deck - 66, 62, 146, deck - 8)], "steel")
    put("stand_bolts", both(union([Manifold.cylinder(7, 8, 8, 6).rotate([0, 90, 0]).translate([58, y, z]) for y, z in ((75, deck - 30), (120, deck - 38), (160, deck - 48))])), "screw")
    gus = along_x(sect([(150, rail(150) - 5), (490, F + 42), (395, F + 225), (250, F + 125)]), X - 30, X - 25)
    put("stand_gussets", both(gus), "steel")
    # Monitor: a plate across the hoop, held by two knobs a side, two slides on it, the screen on those.
    M, lo = MONITOR_Z, F + KNOBS[0] + 55
    put("stand_crossplate", [box(-X, 440, lo, X, 444, lo + 145), box(-X, 440, lo, X, 456, lo + 4), box(-X, 440, lo + 141, X, 456, lo + 145)], "steel")
    put("stand_knobs", both(union([Manifold.cylinder(20, 13, 13, 24).rotate([0, 90, 0]).translate([X + TUBE_R - 2, 470, lo + z]) for z in (20, 125)])), "plastic")
    holes = [Manifold.cylinder(60, 4, 4, 12).rotate([0, 90, 0]).translate([X - 1, 470, F + z]) for z in np.linspace(KNOBS[0], KNOBS[1], 6)]
    n = [q[0] for q in PARTS].index("stand_hoop")
    PARTS[n] = (PARTS[n][0], PARTS[n][1] - both(union(holes)), *PARTS[n][2:])
    bars = union([box(x - 13, 426, M - 170, x + 13, 439, M + 150) for x in (-50, 50)])
    put("monitor_bar", [bars, box(-62, MONITOR_Y + 46, M - 60, 62, 426, M - 48), box(-62, MONITOR_Y + 46, M + 48, 62, 426, M + 60), box(-62, MONITOR_Y + 46, M - 60, 62, MONITOR_Y + 50, M + 60)], "steel", "monbar")

    # Pedals: side outlines from the manual's drawing.
    k, ox, oz = 0.255, 86, 1068  # [A] scale: 330 mm long
    q = lambda pts: sect([((x - ox) * k, (oz - z) * k) for x, z in pts][::-1])
    side = q([(86, 1050), (86, 950), (476, 940), (545, 940), (738, 812), (865, 830), (912, 890), (1030, 904), (1080, 945), (1105, 912), (1215, 925), (1270, 966), (1340, 938), (1380, 985), (1350, 1050)])
    arm = q([(560, 935), (975, 258), (1020, 290), (1022, 335), (823, 824), (740, 870)])
    pad = q([(789, 530), (1080, 70), (1088, 76), (798, 540)])
    tilt = lambda m: m.rotate([PEDAL_DEG, 0, 0]).translate([0, 235, F + PEDAL_Z - PEDAL_L * math.sin(math.radians(PEDAL_DEG))])
    body, pads = [box(-165, 0, 2, 165, 100, 32)], []
    for x in (-115, 0, 115):
        body += [along_x(side, x - 29, x - 26), along_x(side, x + 26, x + 29), along_x(arm, x - 22, x + 22) - along_x(arm.offset(-3) + arm.translate([8, -5]).offset(-1), x - 19, x + 19)]
        p = along_x(pad.offset(0.8), x - 36, x + 36)
        u = np.array([1080 - 789, 0, 530 - 70]) * k
        c0 = np.array([0, (789 - ox) * k, (oz - 530) * k])
        ang = math.degrees(math.atan2(u[2], u[0]))
        holes = [Manifold.cylinder(30, 4, 4, 16).translate([0, 0, -15]).rotate([ang, 0, 0]).translate([x + dx, c0[1] + u[0] * t, c0[2] + u[2] * t]) for dx in (-18, 0, 18) for t in (0.25, 0.42, 0.59, 0.76)]
        pads.append(p - union(holes))
    put("pedal_frames", tilt(union(body)), "steel")
    put("pedal_pads", tilt(union(pads)), "pad")
    w = PEDAL_W / 2
    tray = box(-w, 0, -25, w, PEDAL_L, 0) - box(-w + 3, 3, -30, w - 3, PEDAL_L - 3, -4)
    tray -= union([box(x - 4, y, -9, x + 4, y + 90, 9) for x in (-195, -70, 70, 195) for y in (30, 140, 250)])
    put("pedal_tray", tilt(tray), "steel")

    # Seat: the drawing's sizes; one smooth skin each for the back and the cushion, quilted in the middle.
    step = lambda v, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))
    lean = math.radians(17)
    c_, s_ = math.cos(lean), math.sin(lean)
    T = SEAT_BACK / c_
    yb, zb = -735.0, F + SEAT_TOP - SEAT_BACK
    quilt = (70.0, 70.0 + 5.5 * QT)
    wid = curve([(0, 205), (60, 236), (160, BACK_W / 2), (330, BACK_W / 2 - 3), (470, 236), (560, 258), (645, SHOULDER_W / 2), (710, 250), (785, 172), (850, 140), (920, 126), (T, 118)])
    bol = curve([(0, 40), (120, 66), (330, 66), (470, 40), (600, 22), (720, 14), (T, 6)])
    inner = curve([(0, 130), (400, 130), (560, 150), (700, 130), (800, 66), (T, 30)])  # the bolster rises from here to near the rim
    pad = curve([(0, 44), (500, 46), (700, 50), (800, 64), (T, 60)])
    back_top = lambda x, t: pad(t) + bol(t) * step(x, float(inner(t)), float(wid(t)) - 35)
    back, skin = upholster(wid, stations(T, quilt, (725.0,)), back_top, curve([(0, 45), (T, 52)]), quilt)
    hole = sect([(82, 520), (150, 512), (192, 560), (186, 618), (134, 648), (88, 632)]).offset(-14).offset(14, circular_segments=32)
    z1 = float(pad(580)) + 13
    cut = Manifold.extrude(hole, 300).translate([0, 0, -150])
    trim = Manifold.extrude(hole.offset(13, circular_segments=32), z1 + 57 - 3).translate([0, 0, -57]) + Manifold.extrude(hole.offset(10, circular_segments=32), z1 + 57).translate([0, 0, -57])
    stand_up = lambda m: m.transform([[-1, 0, 0, 0], [0, -s_, c_, yb], [0, c_, s_, zb]])
    back -= both(cut)
    put("seat_back", stand_up(back), "leather", smooth=60)
    put("seat_trim", stand_up(both(trim - cut)), "plastic", smooth=40)
    thread = [tube([(s * x, t, skin(x, t) + 0.6) for t in np.linspace(30, 500, 48) for x in [PANEL + 9]], 0.9, 1, 6) for s in (-1, 1)]
    put("seat_thread", stand_up(union(thread)), "thread", smooth=180)

    L = 530.0
    pq = (62.0, 62.0 + 3 * QT)
    pw = curve([(0, 205), (60, 232), (200, 262), (330, PAN_W / 2), (440, 276), (L, 262)])
    pb = curve([(0, 14), (150, 30), (320, 58), (440, 42), (L, 8)])
    pan_top = lambda x, t: 50 + pb(t) * step(x, 130, float(pw(t)) - 46)
    pan, skin = upholster(pw, stations(L, pq, (400.0,)), pan_top, lambda t: 62.0, pq, (52.0, 60.0))
    droop = lambda m: m.warp_batch(lambda v: np.c_[v[:, 0], v[:, 1], v[:, 2] - 34 * step(v[:, 1], 360, 560) ** 1.2])
    place = lambda m: droop(m).rotate([4, 0, 0]).translate([0, yb + 22, F + PAN_TOP - 50 - 300 * math.sin(math.radians(4))])
    put("seat_cushion", place(pan), "leather", smooth=60)
    thread = [tube([(s * x, t, skin(x, t) + 0.6) for t in np.linspace(60, 500, 45) for x in [PANEL + 9]], 0.9, 1, 6) for s in (-1, 1)]
    put("seat_thread_pan", place(union(thread)), "thread", smooth=180)
    B = F + SEAT_BASE
    cover = along_x(sect([(yb - 75, B + 5), (yb + 60, B), (yb + 120, B + 25), (yb + 95, B + 95), (yb + 25, B + 120), (yb - 5, B + 235), (yb - 50, B + 235), (yb - 70, B + 140)]).offset(-12).offset(12), 256, 280)
    put("seat_covers", both(cover), "plastic", smooth=40)
    put("seat_base", [box(-205, yb + 40, B + 8, 205, yb + 480, F + 226)] + [box(s * 190 - 18, yb - 10, B - 12, s * 190 + 18, yb + 440, B + 10) for s in (-1, 1)] + [box(-X, y, B - 20, X, y + 40, B - 12) for y in (yb + 20, yb + 370)], "steel")
    # Gear-lever plate on its own tube, at the driver's right.
    xs, ys = X + 92, -330.0
    put("shifter_arm", tube([(X + 46, -60, rail(-60)), (X + 46, -200, rail(-200)), (xs, ys, F + 170), (xs, ys, F + SHIFT_Z - 30)], 19, 70), "tube", smooth=50)
    clamps = [Manifold.batch_hull([Manifold.cylinder(26, r, r, 36).rotate([-90, 0, 0]).translate([x, y, rail(y)]) for x, r in ((X, 35), (X + 46, 29))]) for y in (-115, -185)]
    put("shifter_clamp", clamps, "plastic")
    sp = box(xs - SHIFT_W / 2, ys - SHIFT_L / 2, F + SHIFT_Z - 30, xs + SHIFT_W / 2, ys + SHIFT_L / 2, F + SHIFT_Z)
    sp -= union([box(xs + a - 10, ys + b - 4, F + SHIFT_Z - 8, xs + a + 10, ys + b + 4, F + SHIFT_Z + 9) for a in (-38, 38) for b in (-58, -20, 20, 58)])
    put("shifter_plate", sp, "steel")


def main():
    move = (0, FRONT_Y - low.FACE_Y, AX + AXIS_BELOW_TOP + 0.1 - low.TOP)
    cl = low.build()
    for n, mat in (("front", "print"), ("body", "print"), ("screen", "glass"), ("m3", "screw")):
        put("cluster_" + n, cl[n].translate(move), mat, "cluster", 25)
    b = put("base", base(), "base")
    put("base_shaft", lathe([(-1, 26.8), (0, 26.8), (3.5, 23.4), (3.6, 20.6), (16.1, 21.2), (22.3, 25), (27.5, 25.1), (28.3, 20.7), (54, 20.5)]), "qr")
    print("base", np.round(np.array(b.bounding_box()) - [0, FRONT_Y, AX] * 2, 1))
    labels = wheel()
    labels += [("MOZA", 0, 50.3, 5.4, None)]
    screens = [monitor(n, s) for n, s in MONITORS.items()]
    stand()
    # The visible part of the cluster's screen, as p4_cluster_page.py places it.
    o = np.array(pc.P(pc.to_u(8), -0.45))
    lcd = [[-77.0, *(float(q + m) for q, m in zip(o, move[1:]))], [154.0, 0, 0], [0, float(pc.C * 86.5), float(pc.S * 86.5)]]
    n = np.array([0.0, -pc.S, pc.C])
    os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
    arrays, meta = {}, []
    for i, (name, m, mat, group, smooth) in enumerate(PARTS):
        me = m.to_mesh()
        arrays[f"v{i}"] = np.asarray(me.vert_properties)[:, :3].astype(np.float32)
        arrays[f"f{i}"] = np.asarray(me.tri_verts).astype(np.int32)
        meta.append(dict(name=name, mat=mat, group=group, smooth=smooth))
    info = dict(parts=meta, screens=screens, lcd=lcd, lcd_n=n.tolist(), labels=labels, axis=[0.0, RIM_Y, AX], front_y=FRONT_Y, floor=FLOOR,
                eye=[0.0, RIM_Y - EYE_BACK, AX + EYE_UP], monitor=MONITOR, monitor_c=[0, MONITOR_Y, MONITOR_Z], rim_ahead=RIM_AHEAD)
    np.savez_compressed(os.path.join(HERE, "build", "parts.npz"), **arrays)
    json.dump(info, open(os.path.join(HERE, "build", "info.json"), "w"), ensure_ascii=False)
    print(len(PARTS), "parts", sum(m.num_tri() for _, m, *_ in PARTS), "triangles; axis z", round(AX, 1), "front y", round(FRONT_Y, 1), "floor", round(FLOOR, 1), "eye", info["eye"])


if __name__ == "__main__":
    main()
