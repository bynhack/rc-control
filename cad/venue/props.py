"""Scenery for the sand tables, 1:21 like the cars: plants, rocks, people, grandstand, pits, houses, trackside things.

"#name" as a material is a flat colour of foliage.PAL. Things that repeat are built once, in protos(), and placed with inst()."""
import math
import random

import numpy as np
from mathutils import Vector, noise

from kit import *

R = random.Random(21)
mat("crag", (0.30, 0.285, 0.26), photo="rock", tile=0.16)
mat("bark", (0.15, 0.105, 0.072), photo="bark", tile=0.07)
mat("shingle", (0.17, 0.034, 0.021), photo="paint", tile=0.25, rk=1.4)
mat("kawara", (0.075, 0.083, 0.095), photo="paint", tile=0.25)
mat("pane", (0.03, 0.045, 0.06), rough=0.08)
mat("tar", (0.010, 0.010, 0.011), rough=0.35, coat=0.3)
mat("smoke", (0.10, 0.13, 0.15), rough=0.04, alpha=0.30, double=True)
mat("skid", (0.008, 0.008, 0.009), rough=0.6, alpha=0.30)
FANS, CREW = 10, 5


# ---- plants ----------------------------------------------------------------------------------------------
def limb(p, q, r0, r1, wob=0.0, n=6, k=4, rnd=R):
    P = [Vector(p).lerp(Vector(q), i / k) + (Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-.4, .4))) * wob if 0 < i < k else Vector()) for i in range(k + 1)]
    tube("bark", P, [r0 + (r1 - r0) * i / k for i in range(k + 1)], n)
    return P


def broadleaf(name, cells, h, seed, clumps=10, wide=0.24, per=26):
    q = random.Random(seed)
    part(name, proto="tree", lm=None, heart=(0, 0, h * 0.60))
    tr = [(0, 0, -0.02), (0.002, 0.001, 0.012), (0.007, 0.002, h * .2), (-0.002, 0.007, h * .42), (0.004, 0.002, h * .62), (0, 0, h * .8)]
    tube("bark", tr, [0.019, 0.0125, 0.0098, 0.0078, 0.005, 0.002], 9)
    for k in range(5):  # roots
        a = k * 1.2566 + .3
        tube("bark", [(0.008 * math.cos(a), 0.008 * math.sin(a), 0.012), (0.019 * math.cos(a), 0.019 * math.sin(a), 0.002), (0.030 * math.cos(a), 0.030 * math.sin(a), -0.006)], [0.006, 0.0045, 0.002], 5)
    for k in range(clumps):
        a = k * 2.39996 + q.uniform(-.25, .25)
        f = (k + .5) / clumps
        z = h * (0.46 + 0.42 * f)
        out = h * wide * math.sin(math.pi * (0.22 + 0.72 * f)) * q.uniform(.85, 1.1)
        c = Vector((out * math.cos(a), out * math.sin(a), z)) if k < clumps - 1 else Vector((0, 0, h * .86))
        s = Vector((0, 0, h * (0.30 + 0.38 * f)))
        limb(s, c, 0.0055 * (1.2 - .6 * f), 0.0018, h * .012, 5, 4, q)
        r = h * q.uniform(.175, .225)
        for i in range(per):
            u = q.uniform(-.55, 1)
            t = i * 2.39996 + q.uniform(-.3, .3)
            e = Vector((math.sqrt(1 - u * u) * math.cos(t), math.sqrt(1 - u * u) * math.sin(t), u * .85))
            o = c + e * r * q.uniform(.05, .62)  # small sprays all through the crown, pointing every way but mostly out and up
            e = (e + Vector((q.gauss(0, .55), q.gauss(0, .55), q.gauss(.25, .45)))).normalized()
            side = e.cross(Vector((q.uniform(-1, 1), q.uniform(-1, 1), q.uniform(-.6, .6)))).normalized()
            l = r * q.uniform(.62, .92)
            card(cells[(i + k) % len(cells)], o - e * l * .35, e * l, side * l * .52, Vector((0, 0, -l * .10)))


def conifer(name, cell, h, seed, layers=17, wide=0.235):
    q = random.Random(seed)
    part(name, proto="tree", lm=None, heart=(0, 0, h * .32))
    tube("bark", [(0, 0, -0.02), (0, 0, 0.01), (0.002, 0, h * .5), (0, 0, h * .97)], [0.015, 0.0105, 0.006, 0.0012], 8)
    for l in range(layers):
        f = l / (layers - 1)
        z, r = h * (.13 + .80 * f ** .92), h * wide * (1 - f) ** .78 + h * .022
        n = 8 if f < .5 else 7 if f < .8 else 5
        for j in range(n):
            a = 2 * math.pi * (j + .5 * (l % 2)) / n + q.uniform(-.16, .16)
            rr = r * q.uniform(.84, 1.12)
            up = -.10 + .62 * f + q.uniform(-.08, .08)
            d = Vector((math.cos(a), math.sin(a), up)).normalized()
            flat = Vector((-math.sin(a), math.cos(a), 0))
            for roll in (-.42, .42):
                w = flat * math.cos(roll) + d.cross(flat) * math.sin(roll)
                card(cell, (0, 0, z), d * rr, w * rr * .47, (0, 0, -rr * (.30 - .22 * f)))
    for j in range(9):  # the young shoots at the top
        a, up = j * 2.4, 1.0 + .25 * j
        d = Vector((math.cos(a), math.sin(a), up)).normalized() * h * (.075 - .004 * j)
        card(cell, (0, 0, h * (.86 + .012 * j)), d, Vector((-math.sin(a), math.cos(a), 0)) * h * .017, seg=1)


def clump(name, cells, n, r, h, w, lean=.55, seed=1, heart=0.0, seg=2):
    q = random.Random(seed)
    part(name, proto="small", lm=None, heart=(0, 0, heart))
    for k in range(n):
        a = k * 2.39996
        o = r * math.sqrt(k / n)
        e = Vector((math.cos(a) * lean * (o / r if r else 0), math.sin(a) * lean * (o / r if r else 0), 1)).normalized()
        t = q.uniform(0, 3.14)
        side = e.cross(Vector((math.cos(t), math.sin(t), 0.01))).normalized()
        card(cells[k % len(cells)], (o * math.cos(a), o * math.sin(a), -.003), e * h * q.uniform(.75, 1.1), side * w * q.uniform(.85, 1.1), e * 0 + Vector((math.cos(a), math.sin(a), 0)) * h * .12, seg)


def rock(name, scan_, s, turn=0):
    part(name, proto="small", lm=None, sharp=60)
    with at(0, 0, -.004, turn, s):
        scan(scan_)


def crowd():
    for n in [f"fan_{i}" for i in range(FANS)] + [f"crew_{i}" for i in range(CREW)]:
        part(n, proto="small", lm=None, sharp=80)
        with at(scale=1 / 21):
            scan(n)
            if n == "crew_3":  # the marshal's flag
                cyl("#white", (.40, -.24, 1.62), (.58, -.56, 2.36), .012, n=6)
                V = [(.58 + .75 * i / 9, -.56 + .09 * math.sin(i * .8), 2.36 - z + .05 * math.sin(i * .6)) for i in range(10) for z in (0, .5)]
                put("#yellow", V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(9)])


def protos():
    broadleaf("tree_a", ("leaf", "leaf", "leaf2"), 0.42, 1, 11)
    broadleaf("tree_b", ("leaf2", "leaf"), 0.36, 2, 10, .27)
    broadleaf("tree_red", ("autumn",), 0.34, 3, 10, .26)
    broadleaf("tree_pink", ("sakura",), 0.36, 4, 12, .31, 34)
    conifer("pine_a", "spruce", 0.47, 5), conifer("pine_b", "pine", 0.35, 6, 14, .27)
    clump("bush", ("bush", "bush", "leaf2"), 13, 0.024, 0.054, 0.032, .95, 3, -.02)
    clump("herb", ("herb",), 5, 0.012, 0.055, 0.026, .35, 8, -.05)
    clump("tuft", ("grass",), 4, 0.010, 0.040, 0.021, .5, 4, -.10, 1)
    clump("tuft_f", ("flowers", "grass"), 5, 0.014, 0.042, 0.021, .4, 5, -.10, 1)
    clump("reeds", ("reeds", "grass"), 7, 0.030, 0.105, 0.045, .25, 6, -.10, 1)
    clump("fern", ("fern",), 5, 0.006, 0.048, 0.026, .9, 7, -.02)
    for k, (n, f, t) in enumerate((("rock_a", .040, 0), ("rock_b", .050, 40), ("rock_c", .043, 200), ("rock_d", .088, 90))):
        rock(f"rock_{k}", n, f, t)
    rock("stump", "stump", .030)
    crowd()
    part("tyres", proto="small", lm=None)
    for k in range(3):
        for z in (0, 1):
            c, x = ["#tyre", "#red", "#white"][k] if z else "#tyre", 0.043 * (k - 1)
            if c == "#tyre":
                with at(x, 0, .0008 + .0145 * z, 40 * k + 70 * z, 0.0215 / .3):
                    scan("tyre")
                continue
            lathe(c, [(0.0125, -.003), (0.0135, -.007), (0.019, -.007), (0.021, -.004), (0.021, .004), (0.019, .007), (0.0135, .007), (0.0125, .003)], (x, 0, 0.008 + 0.0145 * z), 14)
    part("lamp_post", proto="small", lm=None)
    with at(0, 0, 0, 0, 1 / 13):
        scan("lamp")
    part("lamp_mast", proto="small", lm=None)
    tube("black", [(0, 0, 0), (0, 0, 0.12), (0, 0, 0.262), (0.006, 0, 0.282), (0.024, 0, 0.292), (0.06, 0, 0.294)], [0.0042, 0.0034, 0.0027, 0.0024, 0.0022, 0.002], 9)
    lathe("black", [(0, 0), (0.010, 0), (0.010, 0.004), (0.006, 0.007), (0.0052, 0.024), (0.0036, 0.027)], n=12)
    prism("black", [(0.046, -.007), (0.082, -.009), (0.088, 0), (0.082, .009), (0.046, .007)], 0.2905, 0.2955)
    prism("glow", [(0.050, -.005), (0.080, -.006), (0.084, 0), (0.080, .006), (0.050, .005)], 0.2895, 0.2905)
    part("cone", proto="small", lm=None)
    box("#black", -0.0115, 0.0115, -0.0115, 0.0115, 0, 0.002, .0006)
    lathe("#orange", [(0.0085, 0.002), (0.0070, 0.009)], n=14), lathe("#white", [(0.0070, 0.009), (0.0052, 0.017)], n=14), lathe("#orange", [(0.0052, 0.017), (0.0022, 0.030), (0, 0.0305)], n=14)
    part("seat", proto="small", lm=None)
    for c in ("#blue",):
        box(c, -.0105, .0105, .000, .017, .0085, .0105, .0008), box(c, -.0105, .0105, .0155, .0180, .010, .029, .0009)
        box("steel", -.002, .002, .008, .012, 0, .0085)
    part("fence", proto="small", lm=None)  # a bay of catch fence, 200 mm along x
    for x in (-.1, .1):
        tube("#alu", [(x, 0, -.01), (x, 0, .10), (x, -.018, .125)], .0022, 7)
    for z in (.012, .055, .098):
        cyl("#alu", (-.1, 0, z), (.1, 0, z), .0009, n=5, caps=False)
    for k in range(9):
        x = -.1 + .2 * (k + .5) / 9
        cyl("#grey", (x, 0, .004), (x, 0, .10), .0005, n=3, caps=False)


# ---- buildings ----------------------------------------------------------------------------------------------
def words_on(m, s, p, size, face="S"):
    text(m, s, p, size, "en", face, 0.001, slant=0.18, bold=0.012)


def stand(x, y, z, turn, k=1.0, n=22, rows=6):
    """Grandstand with a crowd, facing local south."""
    with at(x, y, z, turn, k):
        w, dy, dz = n * 0.028, 0.038, 0.024
        d = rows * dy + 0.022
        aisle = {n // 3, n - 1 - n // 3}
        for r in range(rows):
            y0, h = r * dy, (r + 1) * dz
            box("deck", -w / 2, w / 2, y0, y0 + dy + .002, h - .008, h, .0008)
            box("deck", -w / 2, w / 2, y0, y0 + .003, h - dz, h - .008)
            box("#yellow", -w / 2, w / 2, y0 - .0003, y0 + .002, h, h + .0006)
            for j in range(n):
                sx = -w / 2 + .014 + j * .028
                if j in aisle:
                    box("deck", sx - .012, sx + .012, y0 - .010, y0 + .004, h - dz, h - dz / 2, .0006)
                    continue
                inst("seat", sx, y0 + .014, h)
                if R.random() < .74:
                    inst(f"fan_{R.randrange(FANS)}", sx, y0 + .024, h + .0065, R.uniform(-.25, .25), R.uniform(.92, 1.04))
        for s in (-1, 1):  # closed sides, stepped rail
            put("#dark", [(s * w / 2, 0, 0), (s * w / 2, d, 0), (s * w / 2, d, rows * dz + .02), (s * w / 2, 0, dz)], [(0, 1, 2, 3)])
            tube("#alu", [(s * w / 2, 0, dz + .040), (s * w / 2, d - .01, rows * dz + .042)], .0013, 6)
            for r in range(rows + 1):
                yy = min(d - .008, r * dy + .004)
                cyl("#alu", (s * w / 2, yy, (r + .6) * dz), (s * w / 2, yy, dz + .040 + (rows - 1) * dz * yy / d), .001, n=5)
        tube("#alu", [(-w / 2, -.004, dz + .036), (w / 2, -.004, dz + .036)], .0013, 6), tube("#alu", [(-w / 2, -.004, dz + .018), (w / 2, -.004, dz + .018)], .0009, 5)
        for j in range(9):
            xx = -w / 2 + w * j / 8
            cyl("#alu", (xx, -.004, 0), (xx, -.004, dz + .036), .0011, n=5)
        box("#dark", -w / 2, w / 2, d - .004, d, 0, rows * dz + .075)
        for j in range(int(w / .02)):  # ribbed back wall
            box("#slate", -w / 2 + .02 * j + .004, -w / 2 + .02 * j + .012, d, d + .003, 0, rows * dz + .075)
        for j in range(5):  # boards along the front, loudspeakers and floodlights under the roof
            xx, bw = -w / 2 + w * (j + .5) / 5, w / 5 - .006
            c = ("#red", "#dark", "#blue", "#yellow", "#teal")[j]
            box(c, xx - bw / 2, xx + bw / 2, -.0075, -.0055, .002, .022, .0004), words_on("#dark" if j == 3 else "#white", ("FPV RACING", "SPEED LAB", "RC DRIFT", "CRAWLER", "GRID 1")[j], (xx, -.0077, .012), .0105)
        for j in aisle:  # hand rail beside the steps
            sx = -w / 2 + .014 + j * .028 + .013
            tube("#alu", [(sx, .004, dz), (sx, .004, dz + .026), (sx, (rows - 1) * dy, rows * dz + .026), (sx, (rows - 1) * dy, rows * dz)], .0010, 6)
            for r in range(1, rows - 1):
                cyl("#alu", (sx, r * dy, (r + 1) * dz), (sx, r * dy, dz + .026 + (rows - 1) * dz * (r * dy - .004) / ((rows - 1) * dy - .004)), .0008, n=5)
        top = rows * dz + .150
        for j in range(4):
            xx = -w / 2 + w * (j + .5) / 4
            with at(M=Matrix.Translation((xx, -.012, top + .010)) @ Matrix.Rotation(-.5, 4, "X")):
                box("#dark", -.010, .010, -.003, .003, -.006, .006, .0008), box("glow", -.0085, .0085, -.0036, -.003, -.0045, .0045)
            box("#black", xx + .028, xx + .038, d - .030, d - .022, top - .030, top - .010, .001), cyl("#slate", (xx + .033, d - .0304, top - .016), (xx + .033, d - .030, top - .016), .0034, n=12), cyl("#slate", (xx + .033, d - .0304, top - .0245), (xx + .033, d - .030, top - .0245), .0034, n=12)
        for q in range(5):  # purlins
            yy = d + .008 - (d + .036) * q / 4
            cyl("#alu", (-w / 2 - .010, yy, top + .0065 + .024 * q / 4), (w / 2 + .010, yy, top + .0065 + .024 * q / 4), .0014, n=6)
        m = 5
        for j in range(m):  # lattice girders carry the roof
            xx = -w / 2 + .008 + (w - .016) * j / (m - 1)
            cyl("#alu", (xx, d - .010, 0), (xx, d - .010, top), .0036, n=8)
            a, b = Vector((xx, d + .012, top + .006)), Vector((xx, -.030, top + .030))
            c, e = Vector((xx, d - .010, top - .028)), Vector((xx, -.026, top + .022))
            cyl("#alu", a, b, .0018, n=6), cyl("#alu", c, e, .0014, n=5)
            for i in range(8):
                p, q = c.lerp(e, i / 8), a.lerp(b, (i + .5) / 8)
                cyl("#alu", p, q, .0008, n=4, caps=False), cyl("#alu", q, c.lerp(e, (i + 1) / 8), .0008, n=4, caps=False)
        V, F = [], []  # roof of trapezoid sheet
        cols = int((w + .03) / .008)
        for j in range(cols + 1):
            xx, u = -w / 2 - .015 + (w + .03) * j / cols, .0025 * (j % 4 in (1, 2))
            V += [(xx, d + .018, top + .008 + u), (xx, -.036, top + .032 + u)]
            if j:
                F.append((2 * j - 2, 2 * j - 1, 2 * j + 1, 2 * j))
        put("#white", V, F)
        box("#red", -w / 2 - .016, w / 2 + .016, -.041, -.036, top + .018, top + .048, .001)
        words_on("#white", "FPV RACING", (0, -.0415, top + .033), .023)
        for s in (-1, 0, 1):
            xx = s * (w / 2 - .01)
            cyl("#alu", (xx, d, top), (xx, d, top + .11), .0011, n=6)
            c = ["#red", "#yellow", "#blue"][s + 1]
            V = [(xx + .042 * i / 6, d + .004 * math.sin(i * 1.3), top + .108 - v + .002 * math.sin(i)) for i in range(7) for v in (0, .026)]
            put(c, V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(6)])


def pits(x, y, z, turn, k=1.0, n=5):
    """Garages with a glazed lounge on top, facing local south."""
    with at(x, y, z, turn, k):
        b, dp, h = .16, .20, .098
        w = n * b
        box("deck", -w / 2 - .012, w / 2 + .012, -.075, dp, -.05, .003, .001)
        for j in range(n + 1):  # slot drain and expansion joints of the apron
            xx = -w / 2 + j * b
            box("#dark", xx - .0006, xx + .0006, -.075, -.004, .003, .0033)
        box("#dark", -w / 2, w / 2, -.0100, -.0072, .003, .0034)
        for q in range(int(w / .006)):
            box("steel", -w / 2 + .006 * q + .0012, -w / 2 + .006 * q + .0032, -.0100, -.0072, .0033, .0039)
        team = ["red", "yellow", "blue", "orange", "green", "teal", "purple", "sky"]
        for j in range(n + 1):
            xx = -w / 2 + j * b
            box("#white", xx - .005, xx + .005, 0, dp, .003, h, .001), box("#grey", xx - .0055, xx + .0055, -.0012, .003, .003, .022)
            for q in range(4):  # black and yellow guard on the corner
                box("#yellow" if q % 2 else "#dark", xx - .0057, xx + .0057, -.0014, .0032, .004 + .0045 * q, .0085 + .0045 * q)
            cyl("#grey", (xx, -.0030, .022), (xx, -.0030, h - .016), .0011, n=6), box("lamp", xx - .0035, xx + .0035, -.0040, -.0004, h - .034, h - .026, .0004)
        box("#white", -w / 2, w / 2, dp - .006, dp, .003, h)
        for s in (-1, 1):  # outside: panel joints, a door with its lamp, a ladder to the roof
            xx = s * (w / 2 + .0052)
            for q in range(1, 5):
                box("#grey", xx - .0002, xx + .0002, dp * q / 5 - .0004, dp * q / 5 + .0004, .004, h)
        for q in range(1, n * 2):
            box("#grey", -w / 2 + b / 2 * q - .0004, -w / 2 + b / 2 * q + .0004, dp - .0001, dp + .0003, .004, h)
        for j in range(n):  # back doors, vents, down pipes
            xx = -w / 2 + b * (j + .5)
            box("#grey", xx - .024, xx + .002, dp - .0002, dp + .0010, .003, .062), box("#alu", xx - .0215, xx - .0195, dp + .001, dp + .0030, .030, .034), box("lamp", xx - .015, xx - .007, dp, dp + .004, .068, .072)
            for q in range(5):
                box("#dark", xx + .020, xx + .046, dp - .0002, dp + .0008, .066 + .004 * q, .0685 + .004 * q)
            cyl("#alu", (xx + .066, dp + .003, .003), (xx + .066, dp + .003, h + .008), .0021, n=8)
        for j in range(n):
            a, c = -w / 2 + j * b + .005, "#" + team[j % 8]
            r, e = a + b - .010, a + b / 2 - .005
            box("#slate", a, r, dp - .010, dp - .006, .003, .060), box("paint", a, r, .005, dp - .01, .0030, .0036)
            for q in range(6):  # chequered floor along the front
                for i in range(2):
                    if (q + i) % 2:
                        box("#dark", a + (b - .010) * q / 6, a + (b - .010) * (q + 1) / 6, .006 + .025 * i, .031 + .025 * i, .0036, .0038)
            up = .0036 if j % 2 else .0018
            for q in range(8):  # roller door, half up
                cyl("#alu", (a, .006, h - .003 - q * up), (r, .006, h - .003 - q * up), .0021, n=6, caps=False)
            box("#dark", a, r, .0035, .0085, h - .0055 - 8 * up, h - .003 - 8 * up)
            for q in (a, r):
                box("#alu", q - .0012, q + .0012, .003, .009, .003, h)
            box(c, a, r, -.006, -.001, h - .014, h + .004, .0008), words_on("#white", f"{j + 1:02d}", (a + .014, -.0065, h - .005), .014), words_on("#white", ("FPV RACING", "SPEED LAB", "TEAM APEX", "GRID ONE", "TORQUE", "DELTA RC", "NITRO", "VOLT")[j % 8], (e + .010, -.0065, h - .005), .0085)
            for yy in (.045, .095, .145):  # light tubes in their trays
                box("#white", a + .018, r - .018, yy - .0035, yy + .0035, h - .0035, h - .0005), box("glow", a + .020, r - .020, yy - .0015, yy + .0015, h - .0050, h - .0035)
            box(c, a, r, dp - .0106, dp - .010, .044, .049)
            for q in range(4):  # tool chest
                box(c, a + .010, a + .044, dp - .034, dp - .012, .006 + q * .010, .0150 + q * .010, .0008), box("#alu", a + .014, a + .040, dp - .0352, dp - .034, .0125 + q * .010, .0138 + q * .010)
            for q in (.014, .040):
                cyl("#black", (a + q - .001, dp - .030, .0045), (a + q + .001, dp - .030, .0045), .0022, n=8)
            box("#black", a + .012, a + .030, dp - .020, dp - .018, .047, .060, .0006), box("screen", a + .0132, a + .0288, dp - .0205, dp - .020, .0482, .0588)
            for q in range(3):  # shelves
                box("#alu", r - .050, r - .006, dp - .030, dp - .010, .022 + .022 * q, .0235 + .022 * q)
                for i in range(3):
                    t = R.uniform(.006, .015)
                    box(["#tan", "#blue", "#red", "#black", "#yellow"][(i + q + j) % 5], r - .047 + .014 * i, r - .036 + .014 * i, dp - .027, dp - .014, .0235 + .022 * q, .0235 + .022 * q + t, .0005)
            for q in (r - .0495, r - .0065):
                box("#alu", q - .0008, q + .0008, dp - .030, dp - .0284, .0035, .070), box("#alu", q - .0008, q + .0008, dp - .0116, dp - .010, .0035, .070)
            for i in (0, 1):
                for q in range(3 if i else 4):
                    lathe("#tyre", [(.007, -.0045), (.0125, -.0055), (.0140, -.003), (.0140, .003), (.0125, .0055), (.007, .0045), (.007, -.0045)], (a + .062 + .031 * i, dp - .028, .0085 + .0112 * q), 14), lathe("#alu", [(.0070, .0035), (.0062, .0010), (.0020, .0014), (0, .0022)], (a + .062 + .031 * i, dp - .028, .0085 + .0112 * q), 12)
            if j % 3 != 1:  # a car on the stands
                inst(f"sold_{('M1', 'G2', 'B1', 'F1', 'M2', 'B2', 'F2', 'G1')[j % 8]}", e, .080, .0085, -math.pi / 2, .60 / k)
                for i in (.038, .118):
                    box("#red", e - .014, e + .014, i - .003, i + .003, .0036, .0105, .0006)
                inst("crew_1", a + .020, .050, .003, R.uniform(4.4, 5.0)), inst(f"crew_{j % 3}", r - .022, .092, .003, R.uniform(1, 2.0))
            else:
                box("#alu", e - .022, e + .022, .060, .090, .026, .0275), box("#black", e - .010, e + .006, .070, .080, .0275, .0290, .0004)
                for i in (-.020, .020):
                    for q in (.062, .088):
                        cyl("#alu", (e + i, q, .003), (e + i, q, .026), .0010, n=5)
                inst("crew_0", a + .035, .034, .003, R.uniform(-.6, .6)), inst("crew_2", e + .02, -.028, .003, R.uniform(-.5, .5))
            box("#white", a + .004, a + .006, -.072, -.012, .003, .0036), box("#white", r - .006, r - .004, -.072, -.012, .003, .0036), box("#yellow", a + .004, r - .004, -.074, -.072, .003, .0036)
        for j in range(n // 2):  # cones and a jack on the apron
            inst("cone", -w / 2 + b * (2 * j + 1), -.060, .003, 0, .62)
        box("#white", -w / 2 - .014, w / 2 + .014, -.030, dp + .006, h + .004, h + .012, .0015)  # terrace
        t = h + .012
        for j in range(int((w + .02) / .030)):  # its boards
            box("#tan", -w / 2 - .010 + .030 * j, -w / 2 + .0188 + .030 * j, -.026, .036, t, t + .0008)
        # the lounge: one room behind smoked glass, with people, screens and a bar
        x0, x1, y0, y1 = -w / 2 + .03, w / 2 - .03, .040, dp - .012
        box("#cream", x0, x1, y1 - .003, y1, t, t + .094), box("#slate", x0, x1, y0, y1, t, t + .0012)
        for q in (x0, x1 - .003):
            box("#white", q, q + .003, y0, y1, t, t + .094)
        for j in range(n):
            xx = x0 + (x1 - x0) * (j + .5) / n
            box("glow", xx - .040, xx + .040, .088, .091, t + .0915, t + .0935), box("glow", xx - .040, xx + .040, .138, .141, t + .0915, t + .0935)
            if j % 3 == 0:
                box("#black", xx - .034, xx + .034, y1 - .006, y1 - .003, t + .026, t + .056, .0008), box("screen", xx - .032, xx + .032, y1 - .0066, y1 - .006, t + .028, t + .054)
                for q in (-.026, .010):
                    box("#blue", xx + q, xx + q + .024, .105, .122, t + .001, t + .010, .002), box("#blue", xx + q, xx + q + .024, .102, .107, t + .001, t + .022, .002)
            elif j % 3 == 1:
                box("#wood", xx - .040, xx + .040, .110, .126, t + .001, t + .024, .001), box("#white", xx - .042, xx + .042, .106, .128, t + .024, t + .026, .0006)
                for q in range(9):
                    cyl("#" + ("green", "gold", "red", "white")[q % 4], (xx - .034 + .0085 * q, y1 - .010, t + .036), (xx - .034 + .0085 * q, y1 - .010, t + .044), .0016, .0009, 6)
                box("#wood", xx - .040, xx + .040, y1 - .015, y1 - .003, t + .034, t + .036)
            else:
                cyl("#white", (xx, .085, t + .017), (xx, .085, t + .0185), .013, n=16), cyl("#alu", (xx, .085, t), (xx, .085, t + .017), .0014, n=6)
                for q in (-1, 1):
                    box("#red", xx + q * .022 - .005, xx + q * .022 + .005, .080, .090, t + .009, t + .011, .0006), cyl("#alu", (xx + q * .022, .085, t), (xx + q * .022, .085, t + .009), .001, n=5)
            inst(f"crew_{(j * 2) % 3}", xx + .030, .070, t + .001, R.uniform(-.8, .8))
        m = n * 3
        for j in range(m):  # glazing: posts, a rail at half height, rubber, every fourth a door
            a, g = x0 + (x1 - x0) * j / m, (x1 - x0) / m
            box("smoke", a + .0012, a + g - .0012, .0390, .0396, t + .003, t + .090)
            box("#alu", a - .0011, a + .0011, .0365, .040, t, t + .094), box("#alu", a, a + g, .0370, .040, t, t + .004), box("#alu", a, a + g, .0370, .040, t + .0885, t + .094)
            if j % 4 == 2:
                box("#alu", a + .0022, a + .0040, .0372, .0402, t + .003, t + .090), box("#alu", a + g - .0040, a + g - .0022, .0372, .0402, t + .003, t + .090), cyl("#dark", (a + .0062, .0350, t + .018), (a + .0062, .0350, t + .038), .0007, n=6)
            else:
                box("#alu", a, a + g, .0378, .0400, t + .017, t + .0185)
        t2 = t + .094  # roof: parapet, gravel, gutter, plant, aerial
        box("#white", x0 - .018, x1 + .018, .004, dp - .002, t2, t2 + .004, .001)
        for p in ((x0 - .018, x1 + .018, .004, .008), (x0 - .018, x1 + .018, dp - .006, dp - .002), (x0 - .018, x0 - .014, .004, dp - .002), (x1 + .014, x1 + .018, .004, dp - .002)):
            box("#white", *p, t2 + .003, t2 + .010, .0006)
        box("deck", x0 - .014, x1 + .014, .008, dp - .006, t2 + .004, t2 + .0052)
        box("#alu", x0 - .0185, x1 + .0185, .0032, .0042, t2 + .008, t2 + .0105)
        for j in range(3):
            a = -w / 2 + .10 + j * (w - .2) / 2
            box("#grey", a - .022, a + .022, .10, .135, t2 + .009, t2 + .031, .0015), lathe("#dark", [(.0135, 0), (.0135, .0022), (.0118, .0026), (.0112, .0008), (0, .0008)], (a, .1175, t2 + .031), 18)
            for q in range(6):
                box("#dark", a - .018, a + .018, .0992, .1, t2 + .012 + .003 * q, t2 + .0134 + .003 * q)
            for q in range(4):
                with at(a, .1175, t2 + .0335, 45 * q):
                    box("#alu", -.012, .012, -.0004, .0004, 0, .0005)
            for q in (-.018, .018):
                box("#dark", a + q - .002, a + q + .002, .102, .133, t2 + .005, t2 + .009)
            tube("#alu", [(a + .022, .120, t2 + .016), (a + .050, .120, t2 + .016), (a + .050, .150, t2 + .016), (a + .050, .150, t2 + .005)], .0026, 8)
        a = x0 + (x1 - x0) * .30
        cyl("#alu", (a, .15, t2 + .005), (a, .15, t2 + .085), .0011, .0007, 6)
        for q in range(4):
            cyl("#alu", (a - .010 + .002 * q, .15, t2 + .050 + .008 * q), (a + .010 - .002 * q, .15, t2 + .050 + .008 * q), .0005, n=4)
        with at(M=Matrix.Translation((a + .05, .06, t2 + .020)) @ Matrix.Rotation(.9, 4, "X")):
            lathe("#white", [(0, 0), (.006, .0008), (.011, .0032), (.0112, .0036), (.006, .0014), (0, .0006)], n=18), cyl("#alu", (0, 0, 0), (0, 0, .010), .0005, n=4)
        cyl("#alu", (a + .05, .064, t2 + .004), (a + .05, .064, t2 + .020), .0011, n=6)
        for zz in (.010, .020, .030):
            cyl("#alu", (-w / 2 - .012, -.027, t + zz), (w / 2 + .012, -.027, t + zz), .0008 if zz < .03 else .0013, n=6)
            for s in (-1, 1):
                cyl("#alu", (s * (w / 2 + .012), -.027, t + zz), (s * (w / 2 + .012), dp, t + zz), .0008 if zz < .03 else .0013, n=6)
        for j in range(n * 3 + 1):
            xx = -w / 2 - .012 + (w + .024) * j / (n * 3)
            cyl("#alu", (xx, -.027, t), (xx, -.027, t + .030), .0009, n=5)
        for j in range(1, 6):
            for s in (-1, 1):
                cyl("#alu", (s * (w / 2 + .012), -.027 + (dp + .027) * j / 5, t), (s * (w / 2 + .012), -.027 + (dp + .027) * j / 5, t + .030), .0009, n=5)
        for j in range(4):
            inst(f"crew_{(j * 2) % 3}", -w / 2 + .08 + j * (w - .16) / 3, -.006, t + .0008, R.uniform(-.5, .5))
        L = w * .56
        box("#red", -w * .28, w * .28, .001, .004, t2 + .007, t2 + .034, .001), words_on("#white", "PIT  LANE", (0, .0005, t2 + .0205), .022)
        for q in (-.24, -.08, .08, .24):
            cyl("#alu", (w * q, .004, t2 + .030), (w * q, .030, t2 + .005), .0009, n=5)
        for q in range(8):  # chequered band at both ends
            for i in range(2):
                for s in (-1, 1):
                    if (q + i) % 2:
                        xx = s * (L / 2 - .004 - .0062 * q)
                        box("#white", xx - .0031, xx + .0031, .0005, .0012, t2 + .0143 + .0062 * i, t2 + .0205 + .0062 * i)


def windows(xs, y, z0, z1, w, frame="#white"):
    for a in xs:
        box("window", a, a + w, y, y + .0012, z0, z1)
        for p in ((a - .002, a + w + .002, z0 - .003, z0), (a - .002, a + w + .002, z1, z1 + .002), (a - .002, a, z0, z1), (a + w, a + w + .002, z0, z1), (a + w / 2 - .0006, a + w / 2 + .0006, z0, z1), (a, a + w, (z0 + z1) / 2 - .0006, (z0 + z1) / 2 + .0006)):
            box(frame, p[0], p[1], y - .0022, y + .001, p[2], p[3])


def roof(m, L, W, z0, z1, over=.014, rib=.010, edge="#cream"):
    """Gable roof along x, tiled in ribs."""
    n = int((L + 2 * over) / rib * 4)
    for s in (-1, 1):
        V, F = [], []
        for j in range(n + 1):
            xx, u = -L / 2 - over + (L + 2 * over) * j / n, .0022 * abs(math.sin(math.pi * j / 4))
            for i in range(7):
                t = i / 6
                V.append((xx, s * (W / 2 + over) * (1 - t), z0 + (z1 - z0) * t + u + .0016 * (1 - (i % 2))))
        for j in range(n):
            for i in range(6):
                a = j * 7 + i
                F.append((a, a + 7, a + 8, a + 1) if s < 0 else (a, a + 1, a + 8, a + 7))
        put(m, V, F)
        for e in (-1, 1):  # barge boards
            xx = e * (L / 2 + over)
            put(edge, [(xx, s * (W / 2 + over), z0 - .006), (xx, 0, z1 - .006), (xx, 0, z1 + .003), (xx, s * (W / 2 + over), z0 + .003)], [(0, 1, 2, 3)])
        tube("#dark", [(-L / 2 - over, s * (W / 2 + over + .002), z0 - .001), (L / 2 + over, s * (W / 2 + over + .002), z0 - .001)], .0026, 7)
        cyl("#dark", (L / 2 - .003, s * (W / 2 + .003), 0), (L / 2 - .003, s * (W / 2 + .003), z0 - .002), .0017, n=6)
    tube(m, [(-L / 2 - over, 0, z1 + .002), (L / 2 + over, 0, z1 + .002)], .0045, 8)
    for e in (-1, 1):
        put("paint" if edge == "#cream" else "#cream", [(e * L / 2, -W / 2, z0), (e * L / 2, W / 2, z0), (e * L / 2, 0, z1 - .002)], [(0, 1, 2)])


def house(x, y, z, turn, k=1.0, wall="paint", roof_="shingle"):
    with at(x, y, z, turn, k):
        jp = roof_ == "kawara"
        box("stone", -.114, .114, -.074, .074, -.02, .008), box(wall, -.11, .11, -.07, .07, .006, .10)
        roof(roof_, .22, .14, .096, .162 if not jp else .150, .016 if not jp else .024)
        if jp or wall == "timber":
            for a in np.linspace(-.11, .11, 7):
                box("#darkwood", a - .0025, a + .0025, -.0722, -.0690, .006, .098), box("#darkwood", a - .0025, a + .0025, .0690, .0722, .006, .098)
            for zz in (.012, .092):
                box("#darkwood", -.112, .112, -.0724, -.0690, zz - .003, zz + .003)
        windows((-.084, .036), -.0752, .036, .076, .044, "#darkwood" if jp else "#white")
        with at(0, 0, 0, 180):
            windows((-.0915, -.0180, .0555), -.0752, .036, .076, .036, "#darkwood" if jp else "#white")
        box("#darkwood", -.022, .022, -.0735, -.0700, .008, .076), box("pane", -.014, .014, -.0742, -.0735, .046, .068), ball("#gold", (.017, -.0745, .040), .0018, 7)
        box("deck", -.034, .034, -.100, -.072, -.01, .004), box("deck", -.028, .028, -.090, -.072, .003, .008)
        box("#" + ("darkwood" if jp else "red"), -.036, .036, -.104, -.070, .082, .086, .001)
        for s in (-1, 1):
            cyl("#cream", (s * .032, -.100, .003), (s * .032, -.100, .083), .0022, n=8)
        for q, c in ((-.060, "red"), (.056, "yellow")):  # flower boxes
            box("#wood", q - .024, q + .024, -.083, -.0735, .024, .032)
            for i in range(9):
                ball("#" + (c if i % 3 else "green"), (q - .021 + .0052 * i, -.078, .0345), .0036, 6)
        if not jp:
            box("#brick", .052, .076, .014, .038, .10, .182), box("#cream", .049, .079, .011, .041, .182, .186), cyl("#brick", (.064, .026, .186), (.064, .026, .196), .006, n=10)
        else:
            for s in (-1, 1):  # paper lanterns
                lathe("glow", [(0, -.011), (.006, -.009), (.0085, 0), (.006, .009), (0, .011)], (s * .030, -.106, .068), 12)


def torii(x, y, z, turn, k=1.0):
    with at(x, y, z, turn, k):
        for s in (-1, 1):
            tube("red", [(s * .092, 0, -.01), (s * .088, 0, .10), (s * .083, 0, .205)], [.0098, .0088, .0078], 18)
            lathe("black", [(.0135, -.01), (.0135, .016), (.0115, .020), (.0095, .021)], (s * .0905, 0, 0), 18)
        box("red", -.112, .112, -.0055, .0055, .150, .164, .001), box("red", -.007, .007, -.005, .005, .164, .197, .0008), box("#gold", -.0095, .0095, -.0062, -.005, .170, .192)
        n = 16
        for m, z0, h, w, o in (("red", .199, .010, .0085, .128), ("black", .209, .008, .0115, .140)):
            V, F = [], []
            for i in range(n + 1):
                t = 2 * i / n - 1
                up = .013 * abs(t) ** 2.4
                V += [(t * o, -w, z0 + up), (t * o, w, z0 + up), (t * o * 1.012, w * 1.08, z0 + h + up), (t * o * 1.012, -w * 1.08, z0 + h + up)]
            for i in range(n):
                F += [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j)[::-1] for j in range(4)]
            put(m, V, F + [(0, 1, 2, 3), (4 * n + 3, 4 * n + 2, 4 * n + 1, 4 * n)])
        P = [(-.082 + .164 * i / 14, -.0075, .150 - .013 * math.sin(math.pi * i / 14)) for i in range(15)]
        tube("#tan", P, .0034, 8)
        for i in (3, 7, 11):
            a = P[i]
            for q in range(3):
                put("#white", [(a[0] - .004 + .002 * q, a[1] - .003, a[2] - .008 * q), (a[0] + .004 + .002 * q, a[1] - .003, a[2] - .008 * q), (a[0] + .005 + .002 * q, a[1] - .003, a[2] - .008 * q - .009), (a[0] - .003 + .002 * q, a[1] - .003, a[2] - .008 * q - .009)], [(0, 1, 2, 3)])
        for s in (-1, 1):  # stone lanterns
            with at(s * .15, -.03):
                for r, a, b in ((.016, -.01, .006), (.006, .006, .040), (.013, .040, .046), (.009, .046, .062), (.018, .062, .068), (.010, .068, .076), (.003, .076, .086)):
                    cyl("crag", (0, 0, a), (0, 0, b), r, r * .86, 6)
                box("window", -.0045, .0045, -.0082, -.0072, .050, .059)


def gantry(rd, i, k=1.0, words="FPV RACING"):
    with at(rd.P[i, 0], rd.P[i, 1], rd.z[i], math.degrees(math.atan2(rd.T[i, 1], rd.T[i, 0])) - 90):
        h, w, a = .24 * k, rd.w[i] / 2 + .060 * k, .013 * k
        for s in (-1, 1):
            box("deck", s * w - .026 * k, s * w + .026 * k, -.026 * k, .026 * k, -.03, .010 * k, .002 * k)
            box("steel", s * w - .020 * k, s * w + .020 * k, -.020 * k, .020 * k, .010 * k, .013 * k)
            P = [(s * w + p * a, q * a) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for x, y in P:
                cyl("#alu", (x, y, .010 * k), (x, y, h), .0024 * k, n=8)
            for j in range(8):
                z0, z1 = .013 * k + (h - .013 * k) * j / 8, .013 * k + (h - .013 * k) * (j + 1) / 8
                for e in range(4):
                    p, q = P[e], P[(e + 1) % 4]
                    cyl("#alu", (*(p if j % 2 else q), z0), (*(q if j % 2 else p), z1), .0012 * k, n=5, caps=False), cyl("#alu", (*p, z1), (*q, z1), .0012 * k, n=5, caps=False)
        for y in (-a, a):
            for z in (h, h + .066 * k):
                cyl("#alu", (-w - .016 * k, y, z), (w + .016 * k, y, z), .0024 * k, n=8)
        box("#black", -w - .010 * k, w + .010 * k, -.0135 * k, .0135 * k, h + .003 * k, h + .063 * k, .002 * k)
        for f in ("S", "N"):
            s = -1 if f == "S" else 1
            text("sign", words, (0, s * .0145 * k, h + .033 * k), .042 * k * min(1, w / (.19 * k)), "en", f, .001, slant=.2, bold=.012)
            for e in (-1, 1):  # chequered ends
                for c in range(12):
                    if (c % 3 + c // 3) % 2:
                        x0, z0 = e * (w - .012 * k) + (c % 3 - 1.5) * .011 * k, h + .008 * k + (c // 3) * .0125 * k
                        box("#white", x0, x0 + .011 * k, s * .0143 * k, s * .0136 * k, z0, z0 + .0125 * k)
        box("#black", -.080 * k, .080 * k, -.020 * k, -.008 * k, h - .030 * k, h - .002 * k, .002 * k)
        for j in range(5):
            c = Vector(((j - 2) * .030 * k, -.020 * k, h - .016 * k))
            cyl("glow" if j < 3 else "#red", c, c + Vector((0, -.0012 * k, 0)), .0085 * k, n=16)
            tube("#black", [c + Vector((.0095 * k * math.cos(t), -.004 * k * max(0, math.sin(t)) - .001 * k, .0095 * k * math.sin(t))) for t in np.linspace(0, 2 * math.pi, 14, endpoint=False)], .0014 * k, 5, True)
        for s in (-1, 1):
            c = Vector((s * w, -.016 * k, h + .080 * k))
            box("#black", c.x - .012 * k, c.x + .012 * k, c.y - .003 * k, c.y + .010 * k, c.z - .008 * k, c.z + .010 * k, .001 * k)
            box("glow", c.x - .010 * k, c.x + .010 * k, c.y - .0042 * k, c.y - .003 * k, c.z - .006 * k, c.z + .008 * k)


BOARDS = [("FPV RACING", "#dark", "paint"), ("RC DRIFT", "#red", "paint"), ("SPEED LAB", "#blue", "paint"), ("CRAWLER", "#yellow", "black"), ("GRID 1", "#white", "red"), ("TURN 3", "#teal", "paint")]


def boards(rd, i0, n, side, k=1.0, gap=0.05, ok=None):
    """A row of advertising boards along the road."""
    step = max(1, int(round(.262 * k / (rd.L / rd.n))))
    for j in range(n):
        i = (i0 + j * step) % rd.n
        o = side * (rd.w[i] / 2 + gap)
        x, y = rd.P[i, 0] + rd.N[i, 0] * o, rd.P[i, 1] + rd.N[i, 1] * o
        if ok and not ok(x, y):
            continue
        t = math.degrees(math.atan2(rd.T[i, 1], rd.T[i, 0]))
        with at(x, y, max(0, rd.z[i] - .01), t if side > 0 else t + 180, k):
            w, bg, fg = BOARDS[j % 6]
            box(bg, -.125, .125, 0, .004, .010, .068, .0012), text(fg, w, (0, -.0006, .039), .034, "en", "S", .001, slant=.15, bold=.01)
            for p in ((-.127, .127, .0665, .0700), (-.127, .127, .0080, .0115)):
                box("#alu", p[0], p[1], -.0010, .0050, p[2], p[3])
            for s in (-.127, 0, .125):
                box("#alu", s - .0010, s + .0018, -.0010 if s else .004, .0055, .008, .070)
            for s in (-.10, 0, .10):
                tube("#alu", [(s, .005, .058), (s, .030, 0)], .0014, 5), tube("#alu", [(s, .005, .010), (s, .030, 0)], .0012, 5), box("#black", s - .005, s + .005, .024, .036, -.004, .003)


def marshal(x, y, z, turn, k=1.0):
    """Marshal's post: orange block, roof, extinguisher, a marshal with a flag."""
    with at(x, y, z, turn, k):
        box("deck", -.045, .045, -.035, .035, -.02, .006, .001)
        for a, b in ((-.042, -.032), (.042, -.032), (-.042, .032), (.042, .032)):
            cyl("#alu", (a, b, .006), (a, b, .118), .0018, n=7)
        box("#orange", -.044, .044, -.036, -.032, .006, .050, .001), box("#white", -.044, .044, -.0365, -.036, .026, .034)
        for i in range(8):
            put("#orange" if i % 2 else "#white", [(-.05 + .0125 * i, -.042, .114), (-.0375 + .0125 * i, -.042, .114), (-.0375 + .0125 * i, 0, .134), (-.05 + .0125 * i, 0, .134), (-.0375 + .0125 * i, .042, .114), (-.05 + .0125 * i, .042, .114)], [(0, 1, 2, 3), (3, 2, 4, 5)])
        inst("crew_3", .004, .004, .006)
        cyl("#red", (-.030, .018, .006), (-.030, .018, .030), .005, n=12), cyl("#black", (-.030, .018, .030), (-.030, .018, .036), .0022, n=8)


def tent(x, y, z, turn, k=1.0, c="red"):
    """Paddock tent with a folding table and crates."""
    with at(x, y, z, turn, k):
        r, h = .062, .105
        P = [(-r, -r), (r, -r), (r, r), (-r, r)]
        for a, b in P:
            cyl("#alu", (a, b, -.01), (a, b, h), .0018, n=7)
        n = 8
        for e in range(4):  # canvas: four sagging sides, alternate colours
            (ax, ay), (bx, by) = P[e], P[(e + 1) % 4]
            V, F = [], []
            for i in range(n + 1):
                for j in range(6):
                    t, u = i / n, j / 5
                    q = (ax + (bx - ax) * t) * 1.08 * (1 - u), (ay + (by - ay) * t) * 1.08 * (1 - u)
                    V.append((*q, h + .058 * u ** 1.35 - .004 * math.sin(math.pi * t) * (1 - u)))
            for i in range(n):
                for j in range(5):
                    a = i * 6 + j
                    F.append((a, a + 6, a + 7, a + 1))
            put("#" + (c if e % 2 else "white"), V, F)
            V = []
            for i in range(9):  # scalloped valance
                t = i / 8
                V += [((ax + (bx - ax) * t) * 1.08, (ay + (by - ay) * t) * 1.08, h - .004 * math.sin(math.pi * t)), ((ax + (bx - ax) * t) * 1.085, (ay + (by - ay) * t) * 1.085, h - .014 - .004 * (i % 2))]
            put("#" + c, V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(8)])
        ball("#gold", (0, 0, h + .061), .004, 8)
        for e in range(4):  # folding lattice under the eaves, feet with weights
            (ax, ay), (bx, by) = P[e], P[(e + 1) % 4]
            for i in range(4):
                u, v = Vector((ax + (bx - ax) * i / 4, ay + (by - ay) * i / 4, 0)), Vector((ax + (bx - ax) * (i + 1) / 4, ay + (by - ay) * (i + 1) / 4, 0))
                cyl("#alu", u + Vector((0, 0, h - .020)), v + Vector((0, 0, h - .004)), .0008, n=4, caps=False), cyl("#alu", u + Vector((0, 0, h - .004)), v + Vector((0, 0, h - .020)), .0008, n=4, caps=False)
            box("#dark", ax - .007, ax + .007, ay - .007, ay + .007, 0, .005, .001), cyl("#alu", (ax, ay, h - .004), (0, 0, h + .052), .0009, n=5, caps=False)
        box("#white", -.040, .012, .012, .036, .033, .036)
        for a in (-.036, .008):
            for b in (.014, .034):
                cyl("#alu", (a, b, 0), (a, b, .033), .001, n=5)
        for i, q in enumerate(("blue", "yellow", "black")):
            box("#" + q, -.036 + .016 * i, -.024 + .016 * i, .018, .030, .036, .044 + .003 * i, .0008)
        box("#" + c, .026, .050, .010, .038, 0, .026, .001), inst("crew_0", -.014, -.016, 0, R.uniform(-.5, .5)), inst("crew_2", .030, -.020, 0, 1.2)


def truck(x, y, z, turn, k=1.0, c="red"):
    """Race transporter, nose to local +x, 0.62 long."""
    with at(x, y, z, turn, k):
        w = .060
        # trailer: ribbed walls between corner posts, rails, rear doors with their bars, lights
        box("#" + c, -.306, .156, -w + .0012, w - .0012, .060, .198, .002), box("#white", -.309, .159, -w - .0004, w + .0004, .098, .112)
        for a in (-.310, .152):
            for s in (-1, 1):
                box("#alu", a, a + .008, s * w - .004 * (s > 0), s * w + .004 * (s < 0), .058, .201, .0008)
        for zz in ((.054, .061), (.196, .202)):
            for s in (-1, 1):
                box("#alu", -.311, .161, s * (w - .002) - .003, s * (w - .002) + .003, *zz, .0008)
        box("#white", -.308, .158, -w + .002, w - .002, .198, .2005)
        for q in range(1, 12):  # roof bows, rivet lines
            xx = -.306 + .462 * q / 12
            box("#alu", xx - .0010, xx + .0010, -w + .002, w - .002, .2005, .2013)
            for s in (-1, 1):
                box("#" + c, xx - .0009, xx + .0009, s * (w - .0008) - .0007, s * (w - .0008) + .0007, .062, .097), box("#" + c, xx - .0009, xx + .0009, s * (w - .0008) - .0007, s * (w - .0008) + .0007, .113, .195)
        for q in range(12):  # side markers
            for s in (-1, 1):
                if q % 3 == 1:
                    box("#orange", -.300 + .040 * q, -.294 + .040 * q, s * (w + .001) - .0008, s * (w + .001) + .0008, .056, .059)
        box("#alu", -.3112, -.3092, -.0008, .0008, .060, .196)
        for s in (-1, 1):
            for a in (.012, .040):
                cyl("#alu", (-.3118, s * a, .062), (-.3118, s * a, .194), .0011, n=6), box("#dark", -.3130, -.3112, s * a - .0012, s * a + .010, .108, .111)
            for q in range(4):
                box("#alu", -.3115, -.3080, s * w - .003, s * w + .003, .076 + .034 * q, .082 + .034 * q)
            box("#red", -.314, -.310, s * .046 - .008, s * .046 + .008, .046, .052, .0005), box("#orange", -.3143, -.310, s * .030 - .003, s * .030 + .003, .046, .052, .0005)
        box("#dark", -.313, -.308, -w, w, .043, .054, .001), box("#white", -.3138, -.313, -.014, .014, .0445, .0525)
        for s, f in ((-1, "S"), (1, "N")):
            text("#white", "FPV RACING TEAM", (-.075, s * (w + .001), .158), .046, "en", f, .001, slant=.2, bold=.012), text("#white", "RC DRIFT  /  SPEED LAB  /  24H", (-.075, s * (w + .001), .080), .013, "en", f, .001, slant=.2)
            box("#dark", -.12, .10, s * .046 - .005, s * .046 + .005, .024, .054, .002)  # lockers, landing leg
            for q in range(1, 4):
                box("#black", -.12 + .055 * q - .0005, -.12 + .055 * q + .0005, s * .0512 - .0003, s * .0512 + .0003, .026, .052)
            cyl("#alu", (.128, s * .034, .006), (.128, s * .034, .056), .0032, n=8), box("#alu", .121, .135, s * .034 - .007, s * .034 + .007, .003, .006, .0006)
        for s in (-1, 1):
            box("#dark", -.30, .285, s * .018 - .003, s * .018 + .003, .040, .054)
        box("#dark", .165, .215, -.030, .030, .052, .056, .001)
        # tractor: a shell rounded at every corner, drawn as slices along the width
        P = [(.182, .034), (.300, .034), (.3125, .040), (.3155, .060), (.3150, .100), (.3125, .112), (.2960, .166), (.2860, .182), (.268, .1895), (.240, .1915), (.190, .1915), (.182, .188)]
        S = [(-w + .001, .930, .940), (-w + .003, .978, .982), (-w + .008, .998, .997), (-.02, 1.004, 1), (.02, 1.004, 1), (w - .008, .998, .997), (w - .003, .978, .982), (w - .001, .930, .940)]
        cx, cz, m = .235, .108, len(P)
        V = [(cx + (a - cx) * f, yy, cz + (b - cz) * g) for yy, f, g in S for a, b in P]
        put("gloss_w" if "gloss_w" in MATS else "#white", V, [(i * m + j, i * m + (j + 1) % m, i * m + m + (j + 1) % m, i * m + m + j)[::-1] for i in range(len(S) - 1) for j in range(m)] + [tuple(range(m)), tuple(range(len(V) - 1, len(V) - 1 - m, -1))])
        quad("#black", (.3158, -.052, .1105), (.3158, .052, .1105), (.2972, .0495, .1690), (.2972, -.0495, .1690)), quad("pane", (.3162, -.0495, .1130), (.3162, .0495, .1130), (.2982, .0470, .1668), (.2982, -.0470, .1668))
        for s in (-1, 1):
            tube("#black", [(.3172, s * .010, .1125), (.3120, s * .024, .1290), (.3085, s * .030, .1390)], .0007, 5)
            y = s * (w + .0002)
            for o, m_, e in (([(.224, .110), (.301, .110), (.285, .1635), (.224, .1635)], "#black", 0), ([(.2265, .1125), (.2975, .1125), (.2832, .1612), (.2265, .1612)], "pane", s * .0004)):
                q = [(a, y + e, b) for a, b in o]
                quad(m_, *(q if s < 0 else q[::-1]))
            for a in (((.221, .044), (.221, .1665)), ((.221, .1665), (.286, .1665)), ((.303, .1090), (.302, .060)), ((.302, .060), (.292, .044)), ((.292, .044), (.221, .044))):  # door gap
                cyl("#dark", (a[0][0], y, a[0][1]), (a[1][0], y, a[1][1]), .0005, n=4, caps=False)
            tube("#dark", [(.226, y, .102), (.227, y + s * .0018, .102), (.236, y + s * .0018, .102), (.237, y, .102)], .0009, 5), box("#" + c, .186, .3145, y - .0003, y + .0003, .078, .092)
            tube("#dark", [(.292, s * (w - .002), .160), (.301, s * (w + .009), .162), (.301, s * (w + .010), .118), (.294, s * (w - .001), .116)], .0009, 5), box("#black", .297, .303, s * (w + .010) - .0055, s * (w + .010) + .0055, .124, .156, .0015), box("#alu", .2962, .297, s * (w + .010) - .0045, s * (w + .010) + .0045, .126, .154)
            for q in range(2):  # steps
                box("#dark", .240, .268, s * (w - .004) - .005, s * (w - .004) + .005, .012 + .012 * q, .0145 + .012 * q, .0004)
            box("#dark", .312, .3172, s * .042 - .011, s * .042 + .011, .054, .070, .0015)  # lamps in their frames
            for q in (-.0052, .0052):
                with at(M=Matrix.Translation((.3172, s * .042 + q, .062)) @ Matrix.Rotation(math.pi / 2, 4, "Y")):
                    lathe("#alu", [(.0050, .0000), (.0050, .0008), (.0042, .0008), (.0036, -.0006)], n=14), lathe("lamp", [(.0036, .0002), (.0020, .0008), (0, .0010)], n=12)
            box("#orange", .3140, .3165, s * .0555 - .0025, s * .0555 + .0025, .055, .069, .0005), cyl("#alu", (.188, s * .046, .058), (.188, s * .046, .206), .0032, n=10), cyl("#dark", (.188, s * .046, .206), (.186, s * .046, .211), .0027, n=10)
            box("#grey", .186, .232, s * (w - .012) - .010, s * (w - .012) + .010, .020, .040, .004) if s > 0 else cyl("#alu", (.214, s * (w - .013), .028), (.236, s * (w - .013), .028), .0105, n=16)
            for q in range(5):
                box("glow", .262 - .0005, .2645, -.030 + .015 * q - .002, -.030 + .015 * q + .002, .1905, .1935) if s > 0 else None
            for q in (-.255, -.215, -.175, .200, .275):
                y0 = s * (w - .012)
                with at(M=Matrix.Translation((q, y0, .0225)) @ Matrix.Rotation(-s * math.pi / 2, 4, "X")):
                    lathe("#tyre", [(.0135, -.0105), (.0195, -.0115), (.0219, -.0095), (.0225, -.0070), (.0225, .0070), (.0219, .0095), (.0195, .0115), (.0135, .0105)], n=26)
                    for g in (-.0045, 0, .0045):
                        lathe("#black", [(.02262, g - .0007), (.02262, g + .0007)], n=26)
                    lathe("#alu", [(.0137, .0106), (.0128, .0112), (.0118, .0060), (.0075, .0035), (.0062, .0070), (.0052, .0098), (0, .0104)], n=20)
                    for g in range(8):
                        t = math.pi * g / 4
                        cyl("#dark", (.0092 * math.cos(t), .0092 * math.sin(t), .0040), (.0092 * math.cos(t), .0092 * math.sin(t), .0058), .0009, n=6)
                t0 = np.linspace(.25, math.pi - .25, 9)
                V = [(q + .0262 * math.cos(t), y0 + e, .0225 + .0262 * math.sin(t)) for t in t0 for e in (-.0125, .0125)]
                F = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(8)]
                put("#dark", V, F + [f[::-1] for f in F])
        box("#dark", .3145, .3172, -.030, .030, .072, .106, .0006)
        for q in range(6):
            box("#alu", .3170, .3180, -.028, .028, .0745 + .0052 * q, .0762 + .0052 * q)
        box("#dark", .304, .3185, -w + .001, w - .001, .022, .050, .003), box("#white", .3185, .3190, -.013, .013, .028, .035)
        for q in range(4):  # air lines behind the cab
            tube(("#red", "#yellow", "#blue", "#black")[q], [(.182, -.012 + .008 * q, .110), (.172, -.012 + .008 * q, .086), (.164, -.012 + .008 * q, .090), (.158, -.012 + .008 * q, .100)], .0012, 5)


def bridge_parts(rd, keep, rail_w):
    """Girders, cross ribs, joints and a handrail for the raised road on the big table."""
    w2 = rd.w / 2 + rail_w
    n = rd.n
    ds = rd.L / n
    for i in np.flatnonzero(keep):
        j = (i + 1) % n
        for o in (-.55, .55):
            p, q = [Vector((*(rd.P[a, :2] + rd.N[a] * (o * w2[a])), rd.z[a] - .066)) for a in (i, j)]
            s = Vector((*rd.N[i], 0)) * .012
            put("deck", [tuple(p - s), tuple(p + s), tuple(p + s + Vector((0, 0, .03))), tuple(p - s + Vector((0, 0, .03))), tuple(q - s), tuple(q + s), tuple(q + s + Vector((0, 0, .03))), tuple(q - s + Vector((0, 0, .03)))], [(0, 1, 5, 4)[::-1], (1, 2, 6, 5)[::-1], (3, 0, 4, 7)[::-1]])
    for i in range(0, n, max(1, int(.16 / ds))):
        if keep[i]:
            with at(*rd.P[i, :2], rd.z[i], math.degrees(math.atan2(rd.T[i, 1], rd.T[i, 0]))):
                box("deck", -.005, .005, -w2[i], w2[i], -.058, -.040)
    for s in (-1, 1):  # handrail on the parapet
        run = [i for i in range(n) if keep[i]]
        P = [Vector((*(rd.P[i, :2] + rd.N[i] * s * (rd.w[i] / 2 + rail_w / 2)), rd.z[i] + .035)) for i in run]
        tube("#alu", [p + Vector((0, 0, .022)) for p in P[::2]], .0022, 7), tube("#alu", [p + Vector((0, 0, .011)) for p in P[::2]], .0013, 5)
        for p in P[::max(1, int(.10 / ds))]:
            cyl("#alu", p, p + Vector((0, 0, .022)), .0017, n=6)
