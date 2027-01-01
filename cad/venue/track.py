"""The three sand tables with their roads and scenery.

race, drift: the client's model at 1:1, from data/tracks.json (trace.py) - roads, solid walls, piers, portals and cars stand where it has them.
Walls beside the road have a white top and are striped yellow and black towards the road, as in the client's picture.
The piers are plain cylinders. On the drift track all that carries the road - piers, solid walls, portals - wears a sticker of grey
rock, which the client is going to have made; the solid walls of the others are cut sandstone (SKIN). The walls beside the road stay white outside.
big: traced from the drawing."""
import json
import math
import random

import numpy as np
from mathutils import geometry

from kit import *
from plan import *
from props import *
from props import protos


R = random.Random(11)
mat("turf", (0.098, 0.122, 0.034), photo="grass", tile=0.50, macro=1.0, rk=1.0)
mat("asphalt", (0.070, 0.071, 0.074), photo="asphalt", tile=0.46, macro=0.6)
mat("deck", (0.38, 0.365, 0.335), photo="cast", tile=0.55, macro=0.4)
mat("paint", (0.68, 0.675, 0.65), photo="paint", tile=0.55)
mat("red", (0.52, 0.022, 0.015), photo="paint", tile=0.55)
STONE = 0.42  # metres per picture of tex/ph_ashlar: twelve courses
mat("ashlar", (0.40, 0.285, 0.175), photo="ashlar", tile=STONE, macro=0.35)
WRAP = 0.62832  # metres round a pier, and per picture of tex/ph_pier: the sticker at full size
mat("rockpier", (1, 1, 1), rough=0.55, tex="ph_pier.jpg")
WALL = (1.68, 0.42)  # metres per picture of tex/ph_rockwall: the same rock for long walls
mat("rockwall", (1, 1, 1), rough=0.55, tex="ph_rockwall.jpg")
SKIN = {"race": "ashlar", "drift": "rock", "big": "ashlar", "inner": "ashlar"}  # what the solid walls under each road wear: cut sandstone, or the stickers of grey rock
mat("trim", (0.60, 0.50, 0.365), photo="cast", tile=0.55, macro=0.4)
mat("hazard", (1, 1, 1), rough=0.55, tex="hazard.jpg")
mat("stone", (0.25, 0.235, 0.21), photo="rock", tile=0.42)
mat("sand", (0.30, 0.235, 0.155), photo="ground", tile=0.5)
mat("water", (0.012, 0.055, 0.06), rough=0.04)
mat("glow", (1.0, 0.62, 0.28), glow=7)
mat("window", (1.0, 0.66, 0.34), glow=1.1)
mat("roofred", (0.33, 0.045, 0.022), photo="paint", tile=0.4)
mat("timber", (0.20, 0.115, 0.06), photo="wood", tile=0.28)


class Road:
    def __init__(s, P):
        s.P = P = np.asarray(P, float)
        s.n = len(P)
        t = np.roll(P[:, :2], -1, 0) - np.roll(P[:, :2], 1, 0)
        s.T = t / np.hypot(*t.T)[:, None]
        s.N = np.c_[-s.T[:, 1], s.T[:, 0]]  # to the left
        d = np.hypot(*(np.roll(P[:, :2], -1, 0) - P[:, :2]).T)
        s.L = d.sum()
        s.s = np.r_[0, np.cumsum(d)[:-1]]
        h = np.unwrap(np.arctan2(s.T[:, 1], s.T[:, 0]))
        dh = (np.roll(h, -1) - np.roll(h, 1) + math.pi) % (2 * math.pi) - math.pi
        s.k = smooth(dh / (2 * s.L / s.n), 5)  # + = bends left
        s.z, s.w = P[:, 2], P[:, 3]

    def near(s, x, y, z=None):
        d = (s.P[:, 0] - x) ** 2 + (s.P[:, 1] - y) ** 2
        if z is not None:
            d = d + 4 * (s.z - z) ** 2
        return int(np.argmin(d))


def smooth(a, sig):
    n = len(a)
    f = np.fft.fftfreq(n)
    g = np.exp(-2 * (np.pi * f * sig) ** 2)
    return np.fft.ifft(np.fft.fft(a, axis=0) * (g if a.ndim == 1 else g[:, None]), axis=0).real


def spline(ctrl, ds=0.03, sig=4):
    """Closed smooth curve through the control points, evenly spaced."""
    C = np.asarray(ctrl, float)
    n = len(C)
    out = []
    for i in range(n):
        p0, p1, p2, p3 = (C[(i + k) % n] for k in (-1, 0, 1, 2))
        t0, t1 = 0, np.linalg.norm(p1 - p0) ** 0.5
        t2 = t1 + np.linalg.norm(p2 - p1) ** 0.5
        t3 = t2 + np.linalg.norm(p3 - p2) ** 0.5
        for t in np.linspace(t1, t2, 24, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out = np.array(out)
    for _ in range(2):
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(np.r_[out, out[:1]], axis=0).T))]
        m = int(L[-1] / ds)
        s = np.arange(m) * L[-1] / m
        out = np.c_[[np.interp(s, L, np.r_[out[:, j], out[0, j]]) for j in (0, 1)]].T
        out = smooth(out, sig)
    return out


def sweep(m, rd, prof, keep=None, uv=None):
    """Runs a cross-section along the road. prof: (offset to the left, height), each a number or one per station;
    listed from left to right over the top. m: a material, or station -> material.
    uv: (pictures round the whole road, height in the picture of each point of prof, each a number or one per station)."""
    n = rd.n
    k = len(prof)
    O = [np.broadcast_to(np.asarray(p[0], float), n) for p in prof]
    Z = [np.broadcast_to(np.asarray(p[1], float), n) for p in prof]
    keep = np.ones(n, bool) if keep is None else keep
    H = uv and [np.broadcast_to(np.asarray(h, float), n) for h in uv[1]]
    groups = {}
    for i in np.flatnonzero(keep):
        groups.setdefault(m(i) if callable(m) else m, []).append(i)
    for mm, ii in groups.items():
        V, F, U = [], [], []
        idx = {}

        def row(i, wrap):
            key = (i, wrap)
            if key not in idx:
                idx[key] = len(V)
                for o, z in zip(O, Z):
                    V.append((rd.P[i, 0] + rd.N[i, 0] * o[i], rd.P[i, 1] + rd.N[i, 1] * o[i], z[i]))
            return idx[key]
        for i in ii:
            j = (i + 1) % n
            a, b = row(i, False), row(j, j == 0)
            s0, s1 = rd.s[i], rd.s[i] + rd.L / n
            c = 0.0
            for q in range(k - 1):
                step = math.hypot(O[q + 1][i] - O[q][i], Z[q + 1][i] - Z[q][i])
                F.append((a + q, a + q + 1, b + q + 1, b + q))
                if uv:
                    u0, u1 = s0 / rd.L * uv[0], s1 / rd.L * uv[0]
                    U.append([(u0, H[q][i]), (u0, H[q + 1][i]), (u1, H[q + 1][j]), (u1, H[q][j])])
                    continue
                T = MATS[mm]["tile"]
                U.append([(s0 / T, c / T), (s0 / T, (c + step) / T), (s1 / T, (c + step) / T), (s1 / T, c / T)])
                c += step
        put(mm, V, F, U)


def terrain(rds, L, W, r, hill, lake=None):
    """The turf: a triangle net with a slot where a road runs below the surface."""
    A = np.concatenate([np.c_[rd.P[:, :2], rd.z, rd.w / 2] for rd in rds])
    grid = 0.055 if L < 8 else 0.085

    def away(p):  # distance to the nearest road edge, and that road's height
        d = np.sqrt(((A[None, :, :2] - p[:, None]) ** 2).sum(-1)) - A[None, :, 3]
        i = d.argmin(1)
        return d[np.arange(len(p)), i], A[i, 2]
    pts = [Vector(q) for q in rrect(0, 0, L, W, r, 8)]
    edges = []
    for rd in rds:
        low = rd.z < 0.002  # a little before the walls begin, or grass lies on the road
        if low.any():
            i0 = next(i for i in range(rd.n) if low[i] and not low[i - 1])
            run = []
            while low[i0 % rd.n]:
                run.append(i0 % rd.n)
                i0 += 1
            loop = [rd.P[i, :2] + rd.N[i] * (rd.w[i] / 2) for i in run[::2]] + [rd.P[i, :2] - rd.N[i] * (rd.w[i] / 2) for i in run[::2][::-1]]
            a = len(pts)
            pts += [Vector(q) for q in loop]
            edges += [(a + k, a + (k + 1) % len(loop)) for k in range(len(loop))]
    hard = len(pts)
    nx, ny = int(L / grid), int(W / grid)
    g = np.array([((i + 0.5 * (j % 2)) / nx * L - L / 2, j / ny * W - W / 2) for i in range(nx) for j in range(1, ny)]) + np.random.default_rng(2).uniform(-.008, .008, ((ny - 1) * nx, 2))
    g = g[(np.abs(g[:, 0]) < L / 2 - 0.03) & (np.abs(g[:, 1]) < W / 2 - 0.03)]
    H = np.array(pts)
    dd = np.sqrt(((g[:, None] - H[None]) ** 2).sum(-1)).min(1)
    pts += [Vector(q) for q in g[dd > 0.028]]
    V, _, F, *_ = geometry.delaunay_2d_cdt(pts, edges, [], 0, 1e-5)
    P = np.array([tuple(v) for v in V])
    F = np.array([tuple(f) for f in F])
    d, _ = away(P)
    e = np.minimum(L / 2 - np.abs(P[:, 0]), W / 2 - np.abs(P[:, 1]))
    sm = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
    z = hill(P[:, 0], P[:, 1]) * sm((d - 0.02) / 0.22) * sm((e - 0.03) / 0.22)
    if lake is not None:
        z = np.where(lake(P[:, 0], P[:, 1]) < 1.35, z * sm((lake(P[:, 0], P[:, 1]) - 1) / 0.35) - 0.05 * sm((1.12 - lake(P[:, 0], P[:, 1])) / 0.3), z)
    c = P[F].mean(1)
    keep = np.ones(len(F), bool)
    for rd in rds:
        if (rd.z < 0.002).any():
            dd = np.sqrt(((c[:, None] - rd.P[None, :, :2]) ** 2).sum(-1))
            q = np.where(rd.z[None] < 0.002, dd, 9)
            i = q.argmin(1)
            keep &= ~(q[np.arange(len(c)), i] < rd.w[i] / 2 - 0.001)
    F = F[keep]
    X = np.c_[P, z]
    n = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])[:, 2]
    F[n < 0] = F[n < 0][:, ::-1]
    wet = np.zeros(len(F), bool) if lake is None else (lake(*P[F].mean(1).T) < 1.10)
    for m, s in (("turf", ~wet), ("sand", wet)):
        if s.any():
            f = F[s]
            t = MATS[m]["tile"]
            put(m, [tuple(q) for q in X], [tuple(int(i) for i in q) for q in f], [[(X[i, 0] / t, X[i, 1] / t) for i in q] for q in f])

    def height(x, y):
        i = np.argmin((X[:, 0] - x) ** 2 + (X[:, 1] - y) ** 2)
        return X[i, 2]
    return height, away


def table(name, L, W, r, label, page):
    part(name + "_table", lm=page)
    T = -TABLE_H
    out, inn = rrect(0, 0, L + 0.06, W + 0.06, r + 0.03, 8), rrect(0, 0, L, W, r, 8)
    prism("black", out, -0.36, 0.022, inside=inn)
    prism("panel", rrect(0, 0, L - 0.02, W - 0.02, r, 8), -0.36, -0.34, top=False)
    prism("panel", rrect(0, 0, L - 0.3, W - 0.3, r, 8), T, -0.36, top=False, bottom=False)
    for x in np.linspace(-L / 2 + 0.6, L / 2 - 0.6, 5 if L < 8 else 8):
        for y in (-W / 2 - 0.031, ):
            box("panel", x - 0.003, x + 0.003, y - 0.002, y, -0.34, 0.0)
    part(name + "_glow", lm=None)
    prism("warm", rrect(0, 0, L + 0.066, W + 0.066, r + 0.033, 8), -0.352, -0.340, top=False, bottom=False)
    prism("warm", rrect(0, 0, L - 0.2, W - 0.2, r, 8), T + 0.012, T + 0.03, top=False, bottom=False)
    if label:
        box("panel", -0.62, 0.62, -W / 2 - 0.055, -W / 2 - 0.03, -0.29, 0.0, 0.006)
        text("sign", label, (0, -W / 2 - 0.058, -0.145), 0.2, "cn", "S", 0.008, bold=0.006)
    import fittings
    fittings.table_bits(name, L, W, r)


def road(rd, name, page, rail_w, rail_h, thick=0.010, dash=(0.09, 0.075), ledge=None, walls=(), bank=False, bend=1 / 1.1, deck=None, start=None):
    """Surface, lines, walls beside it, what carries it. rail_h is above the road's surface.
    ledge: the raised road stands on solid walls all along, which stick out this far under it.
    walls: it does so only from (left, right) to (left, right), in stations. bank: turf slopes under its low ends."""
    part(name + "_road", lm=page)
    w2, z = rd.w / 2, rd.z
    up = z > thick + 0.002
    surf = (lambda i: "deck" if deck is not None and deck[i] else "asphalt")
    sweep(surf, rd, [(w2, z), (0, z), (-w2, z)])
    ln = 0.010 if rd.w.mean() < 0.35 else 0.018
    ds = rd.L / rd.n
    part(name + "_paint", lm=None)
    for s in (1, -1):
        a, b = (w2 - ln * 0.3, w2 - ln * 1.2) if s > 0 else (-(w2 - ln * 1.2), -(w2 - ln * 0.3))
        sweep("paint", rd, [(a, z + 0.0012), (b, z + 0.0012)])
    per = rd.L / round(rd.L / sum(dash))
    for q in np.arange(0, rd.L - per / 2, per):  # the dashed line, each piece at its true length
        u = np.unique(np.r_[q, np.arange(math.ceil(q / ds), (q + dash[0]) / ds) * ds, q + dash[0]]) / ds
        i, f = u.astype(int) % rd.n, (u % 1)[:, None]
        j = (i + 1) % rd.n
        p, n_ = rd.P[i, :3] * (1 - f) + rd.P[j, :3] * f, rd.N[i] * (1 - f) + rd.N[j] * f
        V = [(*(a[:2] + b * o), a[2] + 0.0012) for a, b in zip(p, n_) for o in (ln / 2.4, -ln / 2.4)]
        put("paint", V, [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(u) - 1)])
    part(name + "_rails", lm=page)
    gone = z < 0.004 - rail_h  # the road has sunk so far that the ground is higher than the walls
    base = np.where(up, z - thick, 0.0)
    top, c = z + rail_h, min(0.003, rail_w * 0.3)
    tiles = round(rd.L / 0.528)  # eight stripes to a picture, 66 mm each
    e = w2 + rail_w
    rock, rolls = SKIN[name] == "rock", round(rd.L / WALL[0])
    up_ = lambda h: (h + 0.02) / WALL[1]  # height in the picture of rock
    sweep("paint", rd, [(e, base), (e, top - c), (e - c, top), (w2 + c, top), (w2, top - c)], ~gone)  # the walls themselves are plain white outside and on top
    sweep("hazard", rd, [(w2, top - c), (w2, z)], ~gone, (tiles, (1, 0)))
    sweep("hazard", rd, [(-w2, z), (-w2, top - c)], ~gone, (-tiles, (0, 1)))
    sweep("paint", rd, [(-w2, top - c), (-w2 - c, top), (-e + c, top), (-e, top - c), (-e, base)], ~gone)
    part(name + "_paint")
    for s in (1, -1):  # joints between the wall pieces, one every 300 mm, seen from outside: the gap, a steel strap with two bolts
        for i in range(0, rd.n, max(1, int(0.30 / ds))):
            if gone[i]:
                continue
            t, n_, at0, o = Vector((*rd.T[i], 0)), Vector((*rd.N[i], 0)) * s, Vector((rd.P[i, 0], rd.P[i, 1], 0)), e[i]
            P = [(o + 0.0002, base[i] + 0.001), (o + 0.0002, top[i] - c), (o - c, top[i] + 0.0002), (w2[i] + c, top[i] + 0.0002)]
            V = [tuple(at0 + n_ * a + Vector((0, 0, h)) + t * g) for a, h in P for g in (-0.0006, 0.0006)]
            put("black", V, [((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) if s < 0 else (2 * k + 2, 2 * k + 3, 2 * k + 1, 2 * k)) for k in range(3)])
            h = (max(base[i], 0.004) + top[i]) / 2
            q = [at0 + n_ * (o + d) + Vector((0, 0, h + b)) + t * a for d in (-0.001, 0.0010) for a, b in ((-0.0075, -0.0030), (0.0075, -0.0030), (0.0075, 0.0030), (-0.0075, 0.0030))]
            put("steel", [tuple(v) for v in q], [f if s < 0 else f[::-1] for f in ((4, 5, 6, 7), (0, 4, 7, 3), (1, 2, 6, 5), (3, 7, 6, 2), (0, 1, 5, 4))])
            for a in (-0.0048, 0.0048):
                p = at0 + n_ * (o + 0.0009) + Vector((0, 0, h)) + t * a
                cyl("#dark", p, p + n_ * 0.0012, 0.0013, n=6)
    part(name + "_paint")
    line = smooth(np.clip(rd.k / (np.abs(rd.k).max() + 1e-6) * 2.2, -1, 1), int(0.30 / ds)) * (w2 - 0.085 if w2.min() > 0.12 else w2 * 0.35)
    for o in (-0.036, 0.036):  # rubber laid down on the racing line
        for wd, zz in ((0.013, 0.0007), (0.006, 0.0010)):
            sweep("skid", rd, [(line + o + wd, z + zz), (line + o - wd, z + zz)], None if wd > 0.01 else smooth(np.abs(rd.k), 8) > bend * 0.6)
    # tar over the cracks, gullies at the edge, reflectors along the edge line
    rr = random.Random(name)

    def crack(i0, a, h0, length, wide=0.0008, twig=True):
        """A thin sealed crack from place i0, a off the middle, heading h0 (0 = along the road), with twigs."""
        n = max(3, int(length / 0.008))
        u, h, V = 0.0, h0, []
        for q in range(n + 1):
            i = int(i0 + u / ds) % rd.n
            j, f = (i + 1) % rd.n, (i0 + u / ds) % 1
            mid = lambda A: A[i] * (1 - f) + A[j] * f
            P_, N_, T_, zz = mid(rd.P), mid(rd.N), mid(rd.T), float(mid(z))
            g = wide * (min(q, n - q) / n * 4 + 0.15 if min(q, n - q) < n * 0.2 else 1) * rr.uniform(0.75, 1.3)
            for s_ in (-g, g):
                V.append((P_[0] + N_[0] * (a + s_ * math.cos(h)) - T_[0] * s_ * math.sin(h), P_[1] + N_[1] * (a + s_ * math.cos(h)) - T_[1] * s_ * math.sin(h), zz + 0.0010))
            if twig and 2 < q < n - 4 and rr.random() < 0.09:
                crack((i0 + u / ds) % rd.n, a, h + rr.choice((-1, 1)) * rr.uniform(0.6, 1.2), length * rr.uniform(0.10, 0.28), wide * 0.7, False)
            h += (h0 - h) * 0.35 + rr.gauss(0, 0.42)
            u, a = u + 0.008 * math.cos(h), a + 0.008 * math.sin(h)
            if abs(a) > w2[i] * 0.93:
                V = V if q > 1 else []
                break
        m = len(V) // 2 - 1
        if m > 0:
            put("tar", V, [(2 * q, 2 * q + 1, 2 * q + 3, 2 * q + 2)[::-1] for q in range(m)])
    for _ in range(int(rd.L / 0.75)):
        i0 = rr.randrange(rd.n)
        if rr.random() < 0.55:  # along the road
            crack(i0, rr.uniform(-0.8, 0.8) * w2[i0], rr.uniform(-0.12, 0.12), rr.uniform(0.14, 0.50))
        else:  # across it
            sd = rr.choice((-1, 1))
            crack(i0, -sd * 0.9 * w2[i0], sd * rr.uniform(1.3, 1.8), 2 * w2[i0] * rr.uniform(0.6, 1.2))
    for i in range(int(0.4 / ds), rd.n, int(1.15 / ds)):
        if z[i] < -0.004 or (deck is not None and deck[i]):
            continue
        for s in (1, -1):
            with at(rd.P[i, 0] + rd.N[i, 0] * s * (w2[i] - ln * 0.42), rd.P[i, 1] + rd.N[i, 1] * s * (w2[i] - ln * 0.42), z[i], math.degrees(math.atan2(rd.T[i, 1], rd.T[i, 0]))):
                g = ln * 0.36
                box("steel", -0.015, 0.015, -g, g, -0.001, 0.0012)
                for q in range(7):
                    quad("black", (-0.0128 + 0.0038 * q, -g * 0.8, 0.00135), (-0.0108 + 0.0038 * q, -g * 0.8, 0.00135), (-0.0108 + 0.0038 * q, g * 0.8, 0.00135), (-0.0128 + 0.0038 * q, g * 0.8, 0.00135))
    # what carries a raised road
    part(name + "_under", lm=page)
    tall = (0.0, 0.10, 0.35, 0.7, 1.0)  # points up the wall, for the light

    def wall(s, o, zt, keep):
        h = [-0.01 + (zt + 0.01) * f for f in tall]  # the courses stay level while the road climbs
        q, v = [(s * o, a) for a in h], [up_(a) if rock else a / STONE for a in h]
        sweep("rockwall" if rock else "ashlar", rd, q if s > 0 else q[::-1], keep, (s * (rolls if rock else round(rd.L / STONE)), v if s > 0 else v[::-1]))

    def band(s, o, zt, keep, out=0.003, high=0.007):  # a course of pale stone where the wall ends and the road begins
        if rock:  # stickers have no such course: the wall just stands back a little under the road
            return
        q = [(s * o, zt - high), (s * (o + out), zt - high), (s * (o + out), zt + 0.001), (s * o, zt + 0.001)]
        sweep("trim", rd, q if s > 0 else q[::-1], keep)
    if ledge:
        for s in (1, -1):
            q = [(s * (e + ledge), z - thick), (s * (e - 0.002), z - thick)]
            sweep("trim", rd, q if s > 0 else q[::-1], up)
            wall(s, e + ledge, z - thick, up)
            band(s, e + ledge, z - thick, z > 0.025)
    elif bank:
        lowish = up & (z < 0.085)
        for s in (1, -1):
            q = [(s * e, z - thick), (s * (e + 0.04 + z * 0.7), -0.004 + 0 * z)]
            sweep("turf", rd, q[::-1] if s > 0 else q, lowish)
        sweep("deck", rd, [(-e, z - thick * 2.2), (e, z - thick * 2.2)], up & ~lowish)
        for s in (1, -1):
            q = [(s * e, z - thick), (s * e, z - thick * 2.2)]
            sweep("deck", rd, q[::-1] if s > 0 else q, up & ~lowish)
    else:
        sweep("deck", rd, [(-e, z - thick), (e, z - thick)], up)
        for s in (1, -1):
            band(s, e, z - thick + 0.003, z > 0.025)
        ii = np.arange(rd.n)
        for q0, q1 in walls:
            for s, a, b in ((1, q0[0], q1[0]), (-1, q0[1], q1[1])):
                wall(s, e - 0.003, z - thick, (ii >= a) & (ii < b))
            for (l, r), f in ((q0, 1), (q1, -1)):  # flat ends
                p = [Vector((*(rd.P[i, :2] + rd.N[i] * s * (e[i] - 0.003)), 0)) for i, s in ((l, 1), (r, -1))]
                V = [tuple(p[0].lerp(p[1], u) + Vector((0, 0, -0.01 + (z[l] * (1 - u) + z[r] * u - thick + 0.01) * h))) for h in tall for u in (0, 0.5, 1)]
                Q = [((3 * k + m, 3 * k + m + 1, 3 * k + m + 4, 3 * k + m + 3))[::f] for k in range(len(tall) - 1) for m in (0, 1)]
                wd = (p[1] - p[0]).length / (WALL[0] if rock else STONE)
                put("rockwall" if rock else "ashlar", V, Q, [[(f * (k % 3) / 2 * wd, up_(V[k][2]) if rock else V[k][2] / STONE) for k in q] for q in Q])
    cut = z < 0
    if cut.any():  # a cutting: smooth concrete walls, level with the ground
        q = [(w2, z), (w2, z * 0.5), (w2, 0 * z + 0.003), (e, 0 * z + 0.003), (e, 0 * z - 0.01)]
        for s, k in ((1, q[::-1]), (-1, [(-o, h) for o, h in q])):
            low, high = (k[2:], k[:3]) if s > 0 else (k[:3], k[2:])
            sweep("rockwall" if rock else "ashlar", rd, low, gone, (-s * (rolls if rock else round(rd.L / STONE)), [(h + 0.2) / WALL[1] if rock else h / STONE for _, h in low]))
            sweep("trim", rd, high, gone)
    if start is not None:
        part(name + "_paint")
        i = start
        n = 14
        for a in range(2):
            for b in range(n):
                x0, x1 = -w2[i] + 2 * w2[i] * b / n, -w2[i] + 2 * w2[i] * (b + 1) / n
                c = 2 * w2[i] / n
                p = lambda o, t: (rd.P[i, 0] + rd.N[i, 0] * o + rd.T[i, 0] * t, rd.P[i, 1] + rd.N[i, 1] * o + rd.T[i, 1] * t, z[i] + 0.002)
                quad("paint" if (a + b) % 2 else "black", p(x1, a * c), p(x0, a * c), p(x0, (a + 1) * c), p(x1, (a + 1) * c))
        for k in range(4 if w2[i] < 0.2 else 8):  # grid places, left and right in turn
            j, o = (i - int((0.10 + 0.20 * k) / ds)) % rd.n, (1 if k % 2 else -1) * w2[i] * 0.42
            if abs(rd.k[j]) < 0.5:
                with at(rd.P[j, 0] + rd.N[j, 0] * o, rd.P[j, 1] + rd.N[j, 1] * o, z[j] + 0.0015, math.degrees(math.atan2(rd.T[j, 1], rd.T[j, 0]))):
                    h = min(0.052, w2[i] * 0.30)
                    for x0, x1, y0, y1 in ((-0.003, 0.003, -h, h), (-0.045, 0, -h, -h + 0.005), (-0.045, 0, h - 0.005, h)):
                        quad("paint", (x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0))


def pier(rd, x, y, zt, under, r=0.100, n=40):
    """A plain round column up to the underside of the road that is about zt high there, with a sticker of grey rock round it."""
    k = np.flatnonzero(np.abs(rd.z - under - zt) < 0.07)
    P = [(x + r * math.cos(t), y + r * math.sin(t)) for t in (2 * math.pi * i / n for i in range(n))]
    H = [rd.z[k[np.argmin((rd.P[k, 0] - a) ** 2 + (rd.P[k, 1] - b) ** 2)]] - under + 0.001 for a, b in P]
    H = [(H[i - 1] + 2 * H[i] + H[(i + 1) % n]) / 4 for i in range(n)]
    f = (0.0, 0.10, 0.35, 0.7, 1.0)
    V = [(a, b, -0.02 + (h + 0.02) * g) for g in f for (a, b), h in zip(P, H)]
    F, U, turn = [], [], (x * 7.3 + y * 3.1) % 1  # the same sticker on each, begun elsewhere
    for j in range(len(f) - 1):
        for i in range(n):
            q = (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
            F.append(q)
            U.append([((i + d) / n + turn, (V[c][2] + 0.02) / WRAP) for c, d in zip(q, (0, 1, 1, 0))])
    put("rockpier", V, F, U)


def block(m, x0, x1, y0, y1, z0, z1):
    """A box with level courses on its sides, or with the sticker of rock."""
    su, sv = WALL if m == "rockwall" else (STONE, STONE)
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    V = [(*p, z) for z in (z0, z0 + (z1 - z0) / 3, z0 + (z1 - z0) * 2 / 3, z1) for p in P]
    L = np.r_[0, np.cumsum([x1 - x0, y1 - y0, x1 - x0, y1 - y0])] / su + abs(x0) * 1.7
    F, U = [], []
    for j in range(3):
        for i in range(4):
            q = (j * 4 + i, j * 4 + (i + 1) % 4, j * 4 + 4 + (i + 1) % 4, j * 4 + 4 + i)
            F.append(q), U.append([(L[i], V[q[0]][2] / sv), (L[i + 1], V[q[1]][2] / sv), (L[i + 1], V[q[2]][2] / sv), (L[i], V[q[3]][2] / sv)])
    for q in ((3, 2, 1, 0), (12, 13, 14, 15)):
        F.append(q), U.append([(V[k][0] / su, V[k][1] / sv) for k in q])
    put(m, V, F, U)


def crash(x, y, r, n=10):  # rocks heaped into an outcrop
    for k in range(n):
        a, q = R.uniform(0, 6.28), r * R.random() ** 0.7
        yield x + q * math.cos(a), y + q * math.sin(a), 1 - 0.55 * q / r


class Scatter:
    def __init__(s, L, W, away, height, taken=()):
        s.L, s.W, s.away, s.h, s.t = L, W, away, height, list(taken)

    def free(s, x, y, r, gap):
        if abs(x) > s.L / 2 - r * 0.6 - 0.02 or abs(y) > s.W / 2 - r * 0.6 - 0.02:
            return False
        if s.away(np.array([[x, y]]))[0][0] < gap:
            return False
        return all((x - a) ** 2 + (y - b) ** 2 > (r + q) ** 2 for a, b, q in s.t)

    def put(s, names, n, r, gap, size=(0.8, 1.2), where=None, claim=True, sink=0.004):
        k = tries = 0
        while k < n and tries < n * 60:
            tries += 1
            x, y = R.uniform(-s.L / 2, s.L / 2), R.uniform(-s.W / 2, s.W / 2)
            if where and R.random() > where(x, y):
                continue
            if s.free(x, y, r, gap):
                q = R.uniform(*size)
                inst(R.choice(names), x, y, s.h(x, y) - sink, R.uniform(0, 6.28), q, q * R.uniform(0.9, 1.15))
                if claim:
                    s.t.append((x, y, r))
                k += 1
        return k


def site(sc, w, d, at_, gap=0.05, k=1.0):
    """The free place for a w x d building (front edge on local y=0, facing south) nearest to at_. Returns x, y of its front middle."""
    best = None
    pts = [(a, b) for a in np.linspace(-w / 2, w / 2, max(3, int(w / 0.08))) for b in np.linspace(0, d, max(3, int(d / 0.08)))]
    for x in np.arange(-sc.L / 2 + w / 2 + 0.05, sc.L / 2 - w / 2 - 0.05, 0.04):
        for y in np.arange(-sc.W / 2 + 0.05, sc.W / 2 - d - 0.05, 0.04):
            q = (x - at_[0]) ** 2 + (y - at_[1]) ** 2
            if best and q >= best[0]:
                continue
            P = np.array(pts) + (x, y)
            if all(np.all((P[:, 0] - a) ** 2 + (P[:, 1] - b) ** 2 > r * r) for a, b, r in sc.t):
                if sc.away(P)[0].min() > gap:
                    best = (q, x, y)
    if best is None:
        print("no room for", w, d, at_)
        return None
    _, x, y = best
    n = max(2, int(w / d) + 1)
    sc.t += [(x + a, y + d / 2, d * 0.62) for a in np.linspace(-w / 2 + d / 2, w / 2 - d / 2, n)]
    return x, y


def level(sc, x, y, w, d):
    return max(sc.h(x + a, y + b) for a in (-w / 2, 0, w / 2) for b in (0, d))


def bumps(spec):
    def f(x, y):
        z = 0.006 * np.sin(x * 5.1 + 1) * np.sin(y * 4.3) + 0.006
        for cx, cy, r, h in spec:
            z = z + h * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (r * r))
        return z
    return f


def tyre_rows(rd, sc, k=1.0, hot=1 / 0.7, every=0.14):
    """Tyre stacks outside the tight ground-level bends."""
    last = -9
    for i in range(rd.n):
        if abs(rd.k[i]) > hot and abs(rd.z[i]) < 0.03 and rd.s[i] - last > every * k:
            side = -1 if rd.k[i] > 0 else 1
            o = side * (rd.w[i] / 2 + 0.055 * k)
            x, y = rd.P[i, 0] + rd.N[i, 0] * o, rd.P[i, 1] + rd.N[i, 1] * o
            if abs(x) < sc.L / 2 - 0.03 and abs(y) < sc.W / 2 - 0.03 and sc.away(np.array([[x, y]]))[0][0] > 0.03 * k and all((x - a) ** 2 + (y - b) ** 2 > (0.03 + q) ** 2 for a, b, q in sc.t):
                inst("tyres", x, y, sc.h(x, y), math.atan2(rd.T[i, 1], rd.T[i, 0]), k)
                sc.t.append((x, y, 0.05 * k))
                last = rd.s[i]


CARS = []  # x, y, z, heading, pitch, colour, size


def car(rd, i, c, size, off=0.0):
    j, k = (i + 3) % rd.n, (i - 3) % rd.n
    pitch = math.atan2(rd.z[j] - rd.z[k], np.hypot(*(rd.P[j, :2] - rd.P[k, :2])))
    T = Matrix.Translation((rd.P[i, 0] + rd.N[i, 0] * off, rd.P[i, 1] + rd.N[i, 1] * off, rd.z[i] + 0.001)) @ Matrix.Rotation(math.atan2(rd.T[i, 1], rd.T[i, 0]), 4, "Z") @ Matrix.Rotation(-pitch, 4, "Y")
    part("cars", lm=None, show="car")
    import cars
    with at(M=T):
        cars.car(c, size)


ROADS = {}


def race():
    """The client's simple track: up on solid walls in the east, through a cutting under itself in the middle."""
    rd = Road(json.load(open(B("data", "tracks.json")))["race"])
    ROADS["race"] = [rd]
    with at(SMALL["race"][0], SMALL["race"][1], TABLE_H):
        table("race", 6.0, 4.0, 0.06, "竞速区", "race_b")
        part("race_turf", lm="race_a")
        h, away = terrain([rd], 6.0, 4.0, 0.06, bumps([(-1.55, 0.95, .45, .13), (0.9, 0.05, .55, .10), (-2.7, 0.0, .35, .15), (1.6, 1.0, .35, .09), (1.5, -1.0, .35, .10), (-1.4, -.85, .3, .12), (2.85, -1.8, .25, .1), (2.85, 1.85, .25, .1)]))
        s0 = rd.near(2.52, 0.0)
        road(rd, "race", "race_b", 0.020, 0.040, ledge=0.030, bend=1 / 1.3, start=s0)
        sc = Scatter(6.0, 4.0, away, h)
        part("race_props", lm=None)
        gantry(rd, s0 + 8)
        for f, w, d, want, k, a in ((stand, 0.62, 0.25, (-0.9, -1.0), 0.95, (22,)), (pits, 0.60, 0.27, (0.8, 0.0), 0.9, (4,)), (house, 0.24, 0.20, (-1.2, 0.9), 0.9, ()), (tent, 0.15, 0.15, (1.4, -1.0), 1.0, ("red",)), (tent, 0.15, 0.15, (1.6, -1.0), 1.0, ("blue",)), (marshal, 0.11, 0.10, (-1.0, -1.2), 1.0, ()), (marshal, 0.11, 0.10, (1.5, 0.9), 1.0, ())):
            p = site(sc, w, d, want)
            if p:
                oy = {house: 0.10, tent: 0.075, marshal: 0.045, pits: 0.07}.get(f, 0)
                f(p[0], p[1] + oy, level(sc, *p, w, d) - 0.004, 0, k, *a)
        tyre_rows(rd, sc, hot=1 / 1.0)
        for x, y, r in ((-1.55, .95, .2), (-2.72, 0.05, .15), (1.55, 1.05, .2)):
            for a, b, q in crash(x, y, r, 9):
                if sc.free(a, b, 0.05, 0.05):
                    inst(f"rock_{R.randrange(4)}", a, b, h(a, b), R.uniform(0, 6), 1.4 * q + 0.35, 1.7 * q + 0.35)
                    sc.t.append((a, b, 0.045))
        clear = lambda a, b: sc.away(np.array([[a, b]]))[0][0] > 0.03 and abs(a) < 2.96 and abs(b) < 1.96
        for a, b, sd in ((-0.75, 1.49, -1), (-2.2, -1.4, -1)):
            boards(rd, rd.near(a, b, 0.0), 6, sd, 0.8, 0.055, clear)
        sc.put(["pine_a", "pine_b", "pine_a", "tree_red"], 76, 0.085, 0.085, (0.7, 1.15))
        sc.put(["bush"], 160, 0.03, 0.045, (0.55, 1.2))
        sc.put(["rock_0", "rock_1", "rock_2", "rock_3"], 60, 0.03, 0.03, (0.25, 0.7))
        sc.put(["tuft", "tuft", "tuft", "tuft_f"], 2300, 0.004, 0.034, (0.45, 1.05), claim=False)
        sc.put(["fern", "fern", "herb"], 150, 0.02, 0.040, (0.7, 1.2), claim=False)
        sc.put(["stump"], 7, 0.03, 0.05, (0.8, 1.2))
        # the client's two cars, and three more
        car(rd, rd.near(0.279, 0.452, -0.25), "M1", 1.0)
        car(rd, rd.near(0.417, -0.571, 0.01), "B2", 1.0)
        for f, c, off in ((0.05, "G1", 0.02), (0.10, "G2", -0.03), (0.70, "F1", 0.0)):
            car(rd, int(f * rd.n), c, 1.0, off)


def drift():
    """The client's track on several levels, partly on solid walls, partly on piers and portals."""
    rd = Road(json.load(open(B("data", "tracks.json")))["drift"])
    ROADS["drift"] = [rd]
    with at(SMALL["drift"][0], SMALL["drift"][1], TABLE_H):
        table("drift", 6.0, 4.0, 0.06, "漂移区", "drift_b")
        part("drift_turf", lm="drift_a")
        h, away = terrain([rd], 6.0, 4.0, 0.06, bumps([(-1.7, 0.1, .30, .10), (0.55, .45, .32, .10), (-2.75, 1.8, .3, .10), (1.3, -.95, .5, .12), (2.75, -1.75, .3, .12), (-.4, 1.0, .3, .06), (2.0, 0.55, .3, .08), (-0.2, -1.0, .4, .12)]), None)
        s0 = rd.near(0.4, -1.75)
        # where the client's road stands on solid walls: (left, right) end to (left, right) end; the first one grows out of the ramp
        solid = (((880, 880), (1001, 1004)), ((1016, 1017), (1163, 1156)), ((1185, 1184), (1219, 1219)), ((1253, 1253), (1298, 1298)), ((1316, 1314), (1360, 1359)))
        road(rd, "drift", "drift_b", 0.010, 0.050, walls=solid, bend=1 / 0.9, start=s0)
        sc = Scatter(6.0, 4.0, away, h)
        part("drift_piers", lm="drift_b")
        # the client's piers: round, 200 mm; and its three portals over the lower road
        for x, z, top in ((-2746, 7089, 265), (-2697, 7443, 267), (-2603, 6735, 263), (-2446, 7663, 268), (-2302, 6453, 261), (-2011, 7730, 269), (-1572, 7734, 264), (-1297, 6711, 211), (-1160, 7730, 236), (-946, 6884, 145),
                          (-720, 7739, 187), (-239, 7739, 123), (1616, 4552, 268), (2092, 5681, 147), (2314, 5338, 231), (2496, 4320, 268), (2747, 4745, 267)):
            x, y = x / 1000, -(z - 6000) / 1000
            pier(rd, x, y, top / 1000, 0.010)
            sc.t.append((x, y, 0.12))
        for x, z, top, turn in ((-1932, 6306, 259, 90), (2021, 4310, 253, 90), (-1605.5, 6535.5, 236, 54.6)):
            x, y, t = x / 1000, -(z - 6000) / 1000, top / 1000
            with at(x, y, 0, turn):
                for s in (-1, 1):
                    block("rockwall", *sorted((s * 0.30, s * 0.251)), -0.05, 0.05, -0.02, t - 0.05)
                block("rockwall", -0.30, 0.30, -0.05, 0.05, t - 0.05, t)
            sc.t.append((x, y, 0.3))
        piers = list(sc.t)
        part("drift_props", lm=None)
        gantry(rd, s0 + 8, 1.0, "TOUGE")
        for f, w, d, want, k, a in ((stand, 0.60, 0.25, (0.6, -0.9), 0.95, (21,)), (house, 0.31, 0.24, (1.0, 1.0), 1.15, ("paint", "kawara")), (house, 0.25, 0.20, (-2.0, 1.3), 0.95, ("timber", "kawara")), (torii, 0.36, 0.1, (0.9, 0.3), 1.1, ()), (tent, 0.15, 0.15, (-1.2, 1.2), 1.0, ("purple",)), (marshal, 0.11, 0.10, (2.0, -1.0), 1.0, ()), (marshal, 0.11, 0.10, (-1.5, -1.0), 1.0, ())):
            p = site(sc, w, d, want)
            if p:
                f(p[0], p[1] + {house: 0.12, torii: 0.05, tent: 0.075, marshal: 0.045}.get(f, 0), level(sc, *p, w, d) - 0.004, 0, k, *a)
        tyre_rows(rd, sc)
        for x, y, r in ((0.6, .42, .22), (1.35, -.95, .22), (-0.42, 1.0, .14)):
            for a, b, q in crash(x, y, r):
                if sc.free(a, b, 0.05, 0.05):
                    inst(f"rock_{R.randrange(4)}", a, b, h(a, b), R.uniform(0, 6), 1.5 * q + 0.35, 1.9 * q + 0.35)
                    sc.t.append((a, b, 0.045))
        for k in range(int(rd.L / 0.95)):  # street lamps along the lower road
            i = int(k * 0.95 / rd.L * rd.n)
            if abs(rd.z[i]) > 0.03:
                continue
            o = (1 if k % 2 else -1) * (rd.w[i] / 2 + 0.05)
            x, y = rd.P[i, :2] + rd.N[i] * o
            if sc.free(x, y, 0.01, 0.028):
                inst("lamp_post", x, y, h(x, y), math.atan2(*(-rd.N[i] * o)[::-1]))
                sc.t.append((x, y, 0.02))
        clear = lambda a, b: sc.away(np.array([[a, b]]))[0][0] > 0.03 and abs(a) < 2.96 and abs(b) < 1.96 and all((a - x) ** 2 + (b - y) ** 2 > q * q for x, y, q in piers)
        for a, b, sd in ((0.9, -1.75, -1), (-1.6, 1.74, -1)):
            boards(rd, rd.near(a, b, 0.0), 6, sd, 0.8, 0.045, clear)
        sc.put(["tree_pink", "tree_pink", "tree_pink", "tree_b", "pine_b"], 70, 0.09, 0.075, (0.70, 1.10))
        sc.put(["bush"], 150, 0.03, 0.045, (0.55, 1.2))
        sc.put(["rock_0", "rock_1", "rock_2", "rock_3"], 50, 0.03, 0.03, (0.25, 0.7))
        sc.put(["tuft", "tuft", "tuft", "tuft_f"], 2300, 0.004, 0.026, (0.45, 1.05), claim=False)
        sc.put(["fern", "fern", "herb"], 150, 0.02, 0.035, (0.7, 1.2), claim=False)
        sc.put(["stump"], 7, 0.03, 0.05, (0.8, 1.2))
        # the client's two cars, and two more
        car(rd, rd.near(0.426, -0.895, 0.0), "F2", 1.0)
        car(rd, rd.near(-1.549, -0.725, 0.08), "M2", 1.0)
        for f, c in ((0.02, "B1"), (0.62, "M1")):
            car(rd, int(f * rd.n), c, 1.0)


def big():
    sx, sy = BIG_L / 1680, BIG_W / 805
    px = lambda q: [((x - 930) * sx, (482.5 - y) * sy) for x, y in q]
    main = spline(px([(720, 785), (900, 785), (1200, 785), (1480, 785), (1610, 730), (1668, 600), (1655, 420), (1580, 310), (1495, 285), (1420, 345), (1365, 430), (1285, 470), (1195, 420), (1070, 315), (940, 288), (800, 318), (650, 405), (520, 495), (430, 520), (362, 480), (358, 415), (398, 345), (375, 285), (315, 268), (240, 305), (185, 410), (175, 545), (225, 680), (330, 765), (450, 785)]))
    z = np.full(len(main), 0.014)
    rd = Road(np.c_[main, z, np.full(len(main), 0.56)])
    at_ = lambda x, y: rd.near(*px([(x, y)])[0])
    a, b, c, d = at_(425, 520), at_(655, 402), at_(1120, 355), at_(1290, 470)  # climbs from a to b, runs level to c, is down at d
    lo, hi = min(a, d), max(a, d)
    sm = lambda t: max(0, min(1, t)) ** 2 * (3 - 2 * max(0, min(1, t)))
    top = 0.33
    for i in range(rd.n):
        if d <= i <= a:
            z[i] = 0.014 + top * (sm((i - d) / (c - d)) if i < c else 1 if i < b else sm((a - i) / (a - b)))
    rd = Road(np.c_[main, smooth(z, 3), np.full(len(main), 0.56)])
    inner = spline(px([(700, 400), (735, 510), (810, 590), (930, 605), (1035, 545), (1075, 430), (1100, 300), (1080, 190), (985, 145), (850, 135), (725, 150), (672, 250)]))
    r2 = Road(np.c_[inner, np.full(len(inner), 0.013), np.full(len(inner), 0.38)])
    ROADS["big"] = [rd, r2]
    lake = lambda x, y: np.sqrt(((x - px([(1520, 0)])[0][0]) / 0.42) ** 2 + ((y - px([(0, 520)])[0][1]) / 0.62) ** 2) * (1 + 0.12 * np.sin(2 * np.arctan2(y, x - 3.4) + 1))
    with at(BIG[0], BIG[1], TABLE_H):
        table("big", BIG_L, BIG_W, 0.28, None, "big_b")
        part("big_label", lm=None)
        box("panel", -1.5, 1.5, -BIG_W / 2 - 0.055, -BIG_W / 2 - 0.03, -0.29, 0.0, 0.006)
        text("sign", "大型地面遥控车沙盘", (0, -BIG_W / 2 - 0.058, -0.145), 0.2, "cn", "S", 0.008, bold=0.006)
        part("big_turf", lm="big_a")
        q = px([(520, 270), (560, 640), (930, 460), (1330, 610), (1300, 190), (1630, 140), (270, 560), (140, 830), (1720, 830), (890, 210), (1160, 160)])
        flat = [(*px([(440, 690)])[0], 0.72, 0.24), (*px([(1130, 690)])[0], 0.56, 0.32)]  # level ground for the pits and the stand

        def ground(x, y, f=bumps([(*q[0], .5, .20), (*q[1], .55, .20), (*q[2], .45, .12), (*q[3], .55, .16), (*q[4], .6, .22), (*q[5], .5, .2), (*q[6], .3, .08), (*q[7], .4, .12), (*q[8], .4, .12), (*q[9], .3, .06), (*q[10], .4, .14)])):
            z = f(x, y)
            for a, b, w, d_ in flat:
                o = np.hypot(np.maximum(np.abs(x - a) - w, 0), np.maximum(np.abs(y - b - 0.06) - d_, 0))
                z = z * np.clip(o / 0.25, 0.02, 1)
            return z
        h, away = terrain([rd, r2], BIG_L, BIG_W, 0.28, ground, lake)
        part("big_water", lm=None)
        c0 = px([(1520, 520)])[0]
        quad("water", (c0[0] - 0.5, c0[1] - 0.75, -0.012), (c0[0] + 0.5, c0[1] - 0.75, -0.012), (c0[0] + 0.5, c0[1] + 0.75, -0.012), (c0[0] - 0.5, c0[1] + 0.75, -0.012))
        s0 = at_(720, 785)
        road(rd, "big", "big_b", 0.022, 0.035, thick=0.022, dash=(0.26, 0.2), bank=True, bend=1 / 1.5, deck=rd.z > 0.10, start=s0)
        road(r2, "inner", "big_b", 0.016, 0.028, thick=0.02, dash=(0.18, 0.16), bank=True, bend=1 / 1.2)
        sc = Scatter(BIG_L, BIG_W, away, h)
        lx, ly = c0
        sc.t += [(lx, ly + dy, 0.40) for dy in (-0.35, 0, 0.35)]
        part("big_piers", lm="big_b")
        # piers under the bridge, clear of the inner road
        for i in range(0, rd.n, 6):
            if rd.z[i] > 0.14 and i % 24 == 0:
                x, y = rd.P[i, :2]
                k = r2.near(x, y)
                if np.hypot(*(r2.P[k, :2] - (x, y))) < 0.19 + 0.16:
                    continue
                pier(rd, x, y, rd.z[i] - 0.047, 0.047)
                sc.t.append((x, y, 0.14))
        part("big_under", lm=None)
        bridge_parts(rd, rd.z > 0.10, 0.022)
        part("big_props", lm=None)
        P = lambda x, y: px([(x, y)])[0]
        gantry(rd, s0 + 12, 1.3)
        stand(*P(1130, 690), level(sc, *P(1130, 690), 1.06, 0.29) - 0.004, 0, 1.0, 38, 7)
        sc.t += [(*P(q, 660), 0.20) for q in range(1050, 1220, 28)]
        pits(*P(440, 690), level(sc, *P(440, 690), 1.4, 0.22) + 0.002, 0, 1.08, 8)
        sc.t += [(*P(q, 668), 0.20) for q in range(330, 560, 28)]
        clear = lambda a, b: sc.away(np.array([[a, b]]))[0][0] > 0.035 and abs(a) < BIG_L / 2 - 0.04 and abs(b) < BIG_W / 2 - 0.04
        boards(rd, at_(1230, 785), 14, -1, 1.0, 0.06, clear), boards(rd, at_(1080, 785), 9, 1, 1.0, 0.06, clear)
        for (a, b), t, k, st in (((1235, 215), 190, 1.15, ()), ((1300, 175), 165, 1.05, ("timber", "shingle")), ((1365, 215), 205, 1.1, ("paint", "kawara")), ((1240, 130), 175, 1.0, ("timber", "kawara"))):
            x, y = P(a, b)
            house(x, y, h(x, y) - 0.004, t, k, *st)
            sc.t.append((x, y, 0.20))
        for a, b, c_ in ((640, 700, "red"), (672, 700, "blue"), (704, 700, "yellow")):
            x, y = P(a, b)
            if sc.free(x, y, 0.08, 0.06):
                tent(x, y, h(x, y) - 0.002, 0, 1.0, c_)
                sc.t.append((x, y, 0.09))
        for a, b, t, c_ in ((800, 690, 8, "red"), (805, 655, 8, "blue")):
            x, y = P(a, b)
            truck(x, y, max(h(x + e, y) for e in (-.3, 0, .3)), t, 1.0, c_)
            sc.t += [(x + e, y, 0.12) for e in (-.24, -.08, .08, .24)]
        for a, b, t in ((1440, 640, 60), (200, 260, 200), (860, 520, 0), (1180, 250, 180)):
            x, y = P(a, b)
            if sc.free(x, y, 0.05, 0.05):
                marshal(x, y, h(x, y), t)
                sc.t.append((x, y, 0.07))
        tyre_rows(rd, sc, 1.0, 1 / 1.3)
        tyre_rows(r2, sc, 1.0, 1 / 0.9)
        for k in range(int(r2.L / 0.9)):  # lamps along the inner road
            i = int(k * 0.9 / r2.L * r2.n)
            o = (1 if k % 2 else -1) * (r2.w[i] / 2 + 0.05)
            x, y = r2.P[i, :2] + r2.N[i] * o
            if sc.free(x, y, 0.01, 0.028):
                inst("lamp_post", x, y, h(x, y), math.atan2(*(-r2.N[i] * o)[::-1]))
                sc.t.append((x, y, 0.02))
        for cx, cy, r in ((520, 250, .3), (600, 640, .3), (930, 450, .24), (1340, 625, .28), (285, 520, .16), (1560, 130, .3)):
            x, y = P(cx, cy)
            for a, b, q in crash(x, y, r, 18):
                if sc.free(a, b, 0.06, 0.06):
                    inst(f"rock_{R.randrange(4)}", a, b, h(a, b), R.uniform(0, 6), 1.9 * q + 0.4, 2.3 * q + 0.4)
                    sc.t.append((a, b, 0.06))
        k = tries = 0
        while k < 34 and tries < 4000:  # reeds round the lake
            tries += 1
            x, y = lx + R.uniform(-.75, .75), ly + R.uniform(-1.05, 1.05)
            if 0.80 < lake(x, y) < 1.12 and sc.away(np.array([[x, y]]))[0][0] > .05:
                inst("reeds", x, y, h(x, y), R.uniform(0, 6), R.uniform(.7, 1.15))
                k += 1
        sc.put(["tree_a", "tree_a", "tree_b", "pine_a", "pine_b", "tree_red"], 150, 0.12, 0.10, (0.8, 1.3))
        sc.put(["bush"], 260, 0.035, 0.05, (0.7, 1.5))
        sc.put(["rock_0", "rock_1", "rock_2", "rock_3"], 110, 0.04, 0.045, (0.3, 0.9))
        sc.put(["fern", "fern", "herb"], 230, 0.02, 0.04, (0.8, 1.4), claim=False)
        sc.put(["stump"], 12, 0.04, 0.05, (0.9, 1.4))
        sc.put(["tuft", "tuft", "tuft", "tuft_f"], 4600, 0.006, 0.032, (0.6, 1.35), claim=False)
        for f, c, off in ((0.03, "B1", 0.1), (0.055, "G1", -0.12), (0.075, "F1", 0.06), (0.34, "M1", 0.08), (0.36, "M2", -0.07), (0.62, "F2", 0.0), (0.83, "B2", -0.05)):
            car(rd, int(f * rd.n), c, 1.0, off)
        car(r2, int(0.42 * r2.n), "G2", 1.0)


def tracks():
    race(), drift(), big()
    protos()  # last: every copy is known by now
    out = {k: [np.round(r.P, 4).tolist() for r in v] for k, v in ROADS.items()}
    json.dump(out, open(B("build", "roads.json"), "w"))
