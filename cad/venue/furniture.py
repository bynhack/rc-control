"""Things that stand, lie and hang in the shop. Metres. Each piece is drawn facing -y with its foot at z = 0."""
import math
import random

import numpy as np

from kit import *

R = random.Random(8)
TAU = 2 * math.pi
mat("chrome", (0.62, 0.63, 0.65), metal=1.0, rough=0.16)
mat("alloy", (0.44, 0.45, 0.47), metal=1.0, photo="brushed", tile=0.15, nk=0.4)
mat("screen", (0.03, 0.16, 0.30), glow=0.9)
mat("ledgreen", (0.1, 1.0, 0.25), glow=4)
mat("ledred", (1.0, 0.05, 0.03), glow=4)
mat("clear", (0.65, 0.72, 0.76), rough=0.08, alpha=0.28, double=True)
mat("visor", (0.02, 0.025, 0.035), rough=0.05, coat=1.0)
mat("gloss_y", (0.80, 0.39, 0.012), rough=0.25, coat=0.8, nor="ph_coat_n.png", tile=0.5, nk=0.3, rk=0.6)
mat("gloss_r", (0.58, 0.018, 0.013), rough=0.25, coat=0.8, nor="ph_coat_n.png", tile=0.5, nk=0.3, rk=0.6)
mat("gloss_w", (0.72, 0.73, 0.74), rough=0.25, coat=0.8)


def lying(x=0, y=0, z=0, axis="y"):
    """A frame whose z axis lies along y (or x)."""
    return at(M=Matrix.Translation((x, y, z)) @ (Matrix.Rotation(-math.pi / 2, 4, "X") if axis == "y" else Matrix.Rotation(math.pi / 2, 4, "Y")))


def ring(m, c, r, t, n=24, k=6):
    tube(m, [(c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2]) for a in (TAU * i / n for i in range(n))], t, k, True)


def spring(m, p, q, r, t, turns, n=9, k=5):
    p, q = Vector(p), Vector(q)
    d = (q - p).normalized()
    u = d.orthogonal().normalized()
    w = d.cross(u)
    N = int(turns * n)
    tube(m, [p + (q - p) * i / N + (u * math.cos(TAU * i / n) + w * math.sin(TAU * i / n)) * r for i in range(N + 1)], t, k)


def shock(p, q, c, r=.03):
    p, q = Vector(p), Vector(q)
    a, b = p.lerp(q, .48), p.lerp(q, .56)
    cyl("chrome", p, b, r * .28, n=10), cyl("#dark", a, q, r * .62, n=14)
    spring(c, p.lerp(q, .08), p.lerp(q, .86), r, r * .20, 7, 12)
    for e, s in ((p.lerp(q, .05), r * 1.15), (p.lerp(q, .88), r * 1.15)):
        d = (q - p).normalized() * r * .12
        cyl("alloy", e - d, e + d, s, n=16)
    for e in (p, q):
        ball("#dark", e, r * .42, 8)


def lugs(r, w, n=26, m="#tyre"):
    """Tread of a tyre lying round the z axis."""
    V, F = [], []
    for i in range(n):
        for s, o in ((-1, 0), (1, .5)):
            a0, a1 = TAU * (i + o) / n, TAU * (i + o + .60) / n
            z = (s * w * .03, s * w * .44)
            b = len(V)
            for rr in (r * .992, r * 1.028):
                for a, zz in ((a0, z[0]), (a1, z[0]), (a1 + .05, z[1]), (a0 + .05, z[1])):
                    V.append((rr * math.cos(a), rr * math.sin(a), zz))
            f = [(4, 5, 6, 7)] + [(j, (j + 1) % 4, 4 + (j + 1) % 4, 4 + j) for j in range(4)]
            F += [tuple(b + j for j in (q if s > 0 else q[::-1])) for q in f]
    put(m, V, F)


# ---- workshop --------------------------------------------------------------------------------------------
def cabinet(w, d=.64, h=.86, c="black", n=5):
    """Tool cabinet on feet, drawers with full-width pulls, slides and label frames."""
    box(c, -w / 2, w / 2, 0, d, .09, h, .006)
    for sx in (-1, 1):
        for y in (.07, d - .07):
            cyl("#dark", (sx * (w / 2 - .07), y, 0), (sx * (w / 2 - .07), y, .012), .030, n=16), cyl("steel", (sx * (w / 2 - .07), y, .012), (sx * (w / 2 - .07), y, .09), .012, n=10)
    H = [1.0, 1.0, 1.0, 1.5, 1.9][:n]
    z, t = h - .015, (h - .125) / sum(H)
    for k, a in enumerate(H):
        z0, z1 = z - a * t + .006, z
        z -= a * t
        box("panel", -w / 2 + .022, w / 2 - .022, -.020, .0, z0, z1, .003)
        box("alloy", -w / 2 + .05, w / 2 - .05, -.040, -.036, z1 - .030, z1 - .006, .001), box("alloy", -w / 2 + .05, w / 2 - .05, -.040, -.019, z1 - .008, z1 - .005, .001)
        box("line", -w / 2 + .06, -w / 2 + .15, -.0222, -.0198, z1 - .062, z1 - .040), box("#dark", -w / 2 + .066, -w / 2 + .12, -.0228, -.0220, z1 - .054, z1 - .049)
    cyl("chrome", (w / 2 - .035, -.012, h - .030), (w / 2 - .035, -.026, h - .030), .009, n=14)


def calipers():
    box("chrome", -.0075, .0075, -.002, .002, -.20, .03, .0006), box("#dark", -.018, .020, -.006, .003, -.055, -.015, .002), box("#cream", -.012, .013, -.0066, -.006, -.045, -.027)
    for z in (0, -.055):
        put("chrome", [(-.006, -.001, z + .015), (-.040, -.001, z + .013), (-.044, -.001, z + .005), (-.006, -.001, z - .008)], [(0, 1, 2, 3)])


def scissors(c):
    for s in (-1, 1):
        with lying(s * .018, 0, -.125):
            ring(c, (0, 0, 0), .015, .0042, 16, 6)
        tube(c, [(s * .013, 0, -.110), (s * .004, 0, -.085)], .0045, 6)
        put("chrome", [(-s * .004, -.001 * s, -.085), (s * .005, -.001 * s, -.085), (-s * .006, -.001 * s, 0)], [(0, 1, 2)])


# scanned tool, size, width it takes on the wall, how far below the hook
ROWS = ((("wrench", .50, .050), ("wrench", .58, .055), ("wrench", .66, .058), ("wrench", .75, .062), ("wrench", .85, .068), ("wrench", .95, .075), ("ratchet", .85, .070), ("ratchet", 1.0, .080)),
        (("driver", .78, .050), ("driver", .92, .052), ("driver", 1.05, .056), ("driver_f", .75, .052), ("driver_f", .88, .056), ("driver_f", 1.0, .060)),
        (("pliers", .85, .085), ("pliers", 1.0, .090), ("pliers_g", .85, .095), ("pliers_g", 1.0, .105)),
        (("hammer", .85, .125), ("hammer", 1.0, .140), ("adjwrench", .85, .105), ("adjwrench", 1.0, .115), ("pipewrench", .72, .115)))


def toolwall(w, z0, z1):
    """Scanned tools in groups on hooks, some places empty. The board is at y = 0."""
    names = ["red", "yellow", "blue", "orange", "green", "black"]
    for r, z in enumerate((z1 - .11, z1 - .47, z1 - .82)):
        x, g = -w / 2 + .09, r
        while x < w / 2 - .10:
            for n, s, d in ROWS[g % 4]:
                if x + d > w / 2 - .06 or z - z0 < .40 and n in ("pipewrench", "hammer"):
                    continue
                if R.random() > .12:
                    with at(x + d / 2, -.012, z, R.uniform(-4, 4), s):
                        scan(n)
                    for e in (-.012, .012) if g % 4 != 0 else (0,):
                        cyl("steel", (x + d / 2 + e, .004, z - .020), (x + d / 2 + e, -.034, z - .016), .0022, n=6)
                x += d
            x += .03
            if x < w / 2 - .30 and R.random() < .6:
                for k in range(2):  # rolls of tape
                    c = "#" + names[(g + k * 2 + r) % 6]
                    with at(x + .05, -.026, z - .02), lying(0, -.002, -.05):
                        lathe(c, [(.022, -.016), (.044, -.016), (.044, .016), (.022, .016), (.022, -.016)], n=26), lathe("#tan", [(.0215, -.017), (.024, -.017), (.024, .017), (.0215, .017)], n=22)
                    cyl("steel", (x + .05, .004, z - .048), (x + .05, -.058, z - .046), .003, n=6)
                    x += .100
                with at(x + .035, -.026, z):
                    calipers() if g % 2 else scissors("#" + names[g % 6])
                x += .10
            g += 1


def solder():
    box("#dark", -.06, .06, -.07, .07, 0, .095, .008), box("#blue", -.055, .055, -.0725, -.069, .008, .088, .002), box("screen", -.040, .012, -.0735, -.072, .050, .078)
    with lying(.034, -.074, .064):
        lathe("#black", [(0, -.014), (.012, -.013), (.014, 0), (0, 0)], n=18)
    ball("ledgreen", (.036, -.073, .028), .003, 6)
    with at(.14, 0, 0):  # stand with the iron, sponge tray
        box("#black", -.045, .045, -.07, .06, 0, .012, .003), box("#yellow", -.032, .032, -.062, -.020, .012, .019, .003)
        spring("chrome", (0, .010, .035), (0, .052, .105), .017, .0016, 11, 14, 5)
        tube("#blue", [(0, .060, .118), (0, .085, .160), (0, .100, .185)], [.009, .011, .008], 10), cyl("steel", (0, .02, .052), (0, .060, .118), .004, n=8)
        tube("#black", [(0, .100, .185), (.01, .13, .20), (.03, .15, .12), (-.02, .13, .02), (-.08, .06, .02)], .0032, 6)


def charger(c="#red"):
    box("#dark", -.075, .075, -.055, .055, .004, .050, .005), box(c, -.077, .077, -.057, .057, .022, .030, .002), box("screen", -.045, .025, -.035, .020, .0495, .0508)
    for k in range(4):
        cyl("#grey", (.045 + .016 * (k % 2), -.030 + .022 * (k // 2), .050), (.045 + .016 * (k % 2), -.030 + .022 * (k // 2), .053), .0055, n=12)
    for s, cc in ((-1, "#red"), (1, "#black")):
        tube(cc, [(s * .015, -.055, .015), (s * .02, -.10, .010), (s * .012 + .04, -.13, .004), (s * .01 + .09, -.12, .010)], .003, 6)
    with at(.13, -.12, 0, 12):
        lipo()


def lipo(c="#blue"):
    box(c, -.030, .030, -.018, .018, 0, .028, .003), box("#white", -.022, .022, -.0185, -.0178, .008, .021), box("#black", -.030, -.022, -.0186, .0186, 0, .0284, .003)
    for s, cc in ((-1, "#red"), (1, "#black")):
        tube(cc, [(.030, s * .006, .014), (.050, s * .010, .016), (.070, s * .004, .008)], .0026, 6)
    box("#yellow", .068, .084, -.009, .009, .003, .013, .002)


def bin_(c, w=.10, d=.15, h=.075):
    """Open-fronted parts bin with bits in it."""
    V = [(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, d, 0), (-w / 2, d, 0), (-w / 2, -.018, h * .55), (w / 2, -.018, h * .55), (w / 2, d, h), (-w / 2, d, h), (-w / 2, d * .35, h), (w / 2, d * .35, h)]
    put(c, V, [(3, 2, 1, 0), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 8, 7, 3), (1, 2, 6, 9, 5)])
    V2 = [(x * .94, y * .97 + .002, z + .002) for x, y, z in V]
    put(c, V2, [(0, 1, 2, 3), (4, 5, 1, 0), (6, 7, 3, 2), (3, 7, 8, 4, 0), (5, 9, 6, 2, 1)])
    box("#white", -.026, .026, -.0165, -.0125, h * .22, h * .46)
    q = R.choice(["steel", "#gold", "#black", "#red", "#grey"])
    for _ in range(12):
        x, y, a = R.uniform(-w * .36, w * .36), R.uniform(.02, d * .85), R.uniform(0, 3)
        cyl(q, (x, y, .012), (x + .016 * math.cos(a), y + .016 * math.sin(a), .02 + R.uniform(0, .014)), .0042, n=6)


def magnifier():
    cyl("#dark", (0, 0, 0), (0, 0, .035), .022, n=16)
    P = [(0, 0, .03), (0, .03, .36), (0, -.22, .58), (0, -.27, .50)]
    for a, b in zip(P, P[1:]):
        for s in (-.012, .012):
            cyl("#cream", (a[0] + s, a[1], a[2]), (b[0] + s, b[1], b[2]), .005, n=8)
    for p in P[1:3]:
        cyl("#dark", (-.022, p[1], p[2]), (.022, p[1], p[2]), .012, n=12)
    spring("chrome", (0, .015, .10), (0, .028, .30), .006, .0012, 14, 8, 4)
    with at(M=Matrix.Translation((0, -.30, .47)) @ Matrix.Rotation(.35, 4, "X")):
        lathe("#cream", [(.062, -.016), (.098, -.016), (.104, 0), (.098, .016), (.062, .016), (.062, -.016)], n=32), lathe("lamp", [(.066, -.017), (.092, -.017)][::-1], n=32), lathe("clear", [(0, 0), (.062, 0)], n=28)


def workstool(c="#dark"):
    for t in range(5):
        a = t * TAU / 5 + .3
        d = Vector((math.cos(a), math.sin(a), 0))
        tube("alloy", [d * .02 + Vector((0, 0, .105)), d * .15 + Vector((0, 0, .090)), d * .27 + Vector((0, 0, .068))], [.020, .017, .012], 8)
        n = Vector((-d.y, d.x, 0))
        for s in (-1, 1):
            p = d * .275 + n * .012 * s + Vector((0, 0, .028))
            cyl("#black", p - n * .008, p + n * .008, .028, n=18)
        cyl("steel", d * .27 + Vector((0, 0, .035)), d * .27 + Vector((0, 0, .075)), .006, n=8)
    cyl("#black", (0, 0, .09), (0, 0, .36), .026, n=18), cyl("chrome", (0, 0, .36), (0, 0, .60), .015, n=16)
    ring("chrome", (0, 0, .27), .19, .009, 32, 8)
    for a in (0, 2.09, 4.19):
        cyl("chrome", (.02 * math.cos(a), .02 * math.sin(a), .27), (.19 * math.cos(a), .19 * math.sin(a), .27), .006, n=8)
    lathe("#black", [(0, .595), (.12, .595), (.165, .610), (.170, .618)], n=32)
    lathe(c, [(.170, .618), (.182, .632), (.183, .655), (.172, .674), (.150, .682), (.06, .676), (0, .674)], n=36), ring("#black", (0, 0, .632), .183, .0035, 36, 5)
    tube("steel", [(.02, 0, .58), (.10, -.02, .575), (.17, -.05, .56)], .005, 6)


def scissor_lift(L=1.2, W=.85, h=.78):
    box("black", -L / 2 + .05, L / 2 - .05, -W / 2 + .05, W / 2 - .05, .05, .09, .006)
    for x in (-L / 2 + .12, L / 2 - .12):
        for y in (-W / 2 + .08, W / 2 - .08):
            with lying(x, y, .045):
                lathe("#black", [(0, -.018), (.042, -.018), (.046, -.012), (.046, .012), (.042, .018), (0, .018)], n=22), cyl("alloy", (0, 0, -.021), (0, 0, .021), .020, n=14)
    for s in (-1, 1):
        y = s * (W / 2 - .13)
        for a, b, o in (((-L / 2 + .14, .11), (L / 2 - .14, h - .075), 0), ((L / 2 - .14, .11), (-L / 2 + .14, h - .075), .026)):
            p, q = Vector((a[0], y + o * s, a[1])), Vector((b[0], y + o * s, b[1]))
            u = Vector((-(q - p).z, 0, (q - p).x)).normalized() * .026
            e = Vector((0, .010, 0))
            V = [tuple(k + i * u + j * e) for k in (p, q) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            put("gloss_r", V, [(0, 1, 2, 3), (7, 6, 5, 4)] + [(i, 4 + i, 4 + (i + 1) % 4, (i + 1) % 4) for i in range(4)])
            for k in (p, q, p.lerp(q, .5)):
                cyl("chrome", (k.x, k.y - .022, k.z), (k.x, k.y + .022, k.z), .013, n=14)
    cyl("#dark", (-.25, 0, .14), (.05, 0, .34), .034, n=18), cyl("chrome", (.05, 0, .34), (.20, 0, .44), .018, n=16)
    box("black", -L / 2, L / 2, -W / 2, W / 2, h - .055, h - .018, .008), box("rubber", -L / 2 + .02, L / 2 - .02, -W / 2 + .02, W / 2 - .02, h - .018, h, .004)
    for y in range(9):
        box("#dark", -L / 2 + .03, L / 2 - .03, -W / 2 + .06 + y * (W - .12) / 8 - .004, -W / 2 + .06 + y * (W - .12) / 8 + .004, h, h + .0015)
    tube("alloy", [(-L / 2 + .02, -.25, .08), (-L / 2 - .10, -.25, .60), (-L / 2 - .12, -.25, .92), (-L / 2 - .12, .25, .92), (-L / 2 - .10, .25, .60), (-L / 2 + .02, .25, .08)], .014, 10), tube("#black", [(-L / 2 - .12, -.16, .92), (-L / 2 - .12, .16, .92)], .019, 12)


def chassis():
    """A car without its shell, real size, nose to +x."""
    import cars
    prism("#dark", [(-.095, -.022), (-.055, -.030), (.05, -.030), (.088, -.020), (.100, -.012), (.100, .012), (.088, .020), (.05, .030), (-.055, .030), (-.095, .022)], .010, .0125)
    for x, w in ((-.062, 1), (.062, 1)):
        box("#dark", x - .014, x + .014, -.013, .013, .012, .032, .003), cyl("alloy", (x, -.028, .0215), (x, .028, .0215), .0022, n=8)
        put("#black", [(x - .001, -.026, .050), (x - .001, .026, .050), (x - .001, .012, .030), (x - .001, -.012, .030)], [(0, 1, 2, 3)]), box("#black", x - .0015, x + .0015, -.024, .024, .040, .050, .0006)
        for s in (-1, 1):
            for e in (-.012, .012):
                cyl("#black", (x + e, s * .010, .016), (x, s * .029, .015), .0017, n=6)
            cyl("#red", (x + .003, s * .006, .036), (x + .003, s * .029, .030), .0013, n=6)
            shock((x - .004, s * .025, .017), (x - .004, s * .020, .047), "#red", .0052)
            with at(x, s * .0352, .0215, 0 if s > 0 else 180, .001):
                cars.wheel(True)
    with lying(-.030, -.014, .026):  # motor with fins
        for k in range(9):
            cyl("#blue" if k % 2 else "alloy", (0, 0, -.018 + .004 * k), (0, 0, -.014 + .004 * k), .0125 if k % 2 else .0112, n=20)
        cyl("steel", (0, 0, .018), (0, 0, .024), .0022, n=8)
    with lying(-.030, .012, .026):
        lathe("#grey", [(0, -.002), (.016, -.002), (.016, .002), (0, .002)], n=30)
    cyl("alloy", (-.05, .006, .0225), (.05, .006, .0225), .0022, n=8)
    with at(.016, -.015, .0125, 0, .72):
        lipo("#orange")
    box("#dark", -.006, .022, .011, .028, .0125, .024, .002)
    for k in range(6):
        box("#blue", -.004 + .0043 * k, -.0022 + .0043 * k, .012, .027, .024, .029)
    box("#black", .036, .050, .008, .026, .0125, .030, .002), box("#white", .037, .049, .0078, .0083, .018, .026), cyl("#cream", (.043, .017, .030), (.043, .017, .033), .0050, n=12), cyl("#red", (.043, .017, .0325), (.062, .004, .031), .0014, n=6)
    for c, y in (("#red", 0), ("#black", .003), ("#yellow", .006)):
        tube(c, [(-.004, .015 + y * .6, .022), (-.012, .006 + y, .034), (-.022, -.004 + y, .036), (-.026, -.006 + y, .034)], .0013, 5)
    prism("#black", [(.100, -.036), (.114, -.030), (.118, 0), (.114, .030), (.100, .036)], .008, .012), tube("#cream", [(-.02, .024, .013), (-.03, .025, .05), (-.05, .026, .085)], .0008, 5)


def boxshelf(w=1.24, d=.44, h=1.7, levels=(.15, .70, 1.25)):
    """Steel shelving with cartons, taped and labelled."""
    for x in (-w / 2, w / 2):
        for y in (.02, d - .02):
            box("#slate", x - .018, x + .018, y - .018, y + .018, 0, h, .002)
            for k in range(int(h / .06)):
                box("#black", x - .005, x + .005, y - .0188, y - .0178, .05 + .06 * k, .072 + .06 * k)
    for x in (-w / 2, w / 2):
        cyl("steel", (x, .03, .2), (x, d - .03, .68), .004, n=6), cyl("steel", (x, d - .03, .75), (x, .03, 1.22), .004, n=6)
    for z in (*levels, h - .04):
        box("steel", -w / 2, w / 2, 0, d, z + .012, z + .03, .002), box("gloss_y", -w / 2 + .02, w / 2 - .02, -.004, .006, z - .022, z + .03, .003)
    for z in levels:
        x = -w / 2 + .04
        while x < w / 2 - .20:
            b, t = R.uniform(.17, .30), R.uniform(.17, .38)
            b = min(b, w / 2 - .04 - x)
            c = R.choice(["kraft", "kraft", "kraft", "#dark", "#blue", "#white"])
            z0 = z + .03
            if c == "kraft":  # a scanned carton, pressed into shape
                with at(M=Matrix.Translation((x + b / 2, d / 2, z0)) @ Matrix.Diagonal((b / .388, (d - .10) / .513, t / .339, 1))):
                    scan("box")
            elif c == "#white":
                box(c, x, x + b, .05, d - .06, z0, z0 + t, .003), box("#tan", x + b / 2 - .022, x + b / 2 + .022, .0495, d - .0595, z0 + t - .05, z0 + t + .0006), box("#white", x + .02, x + .09, .0485, .050, z0 + .04, z0 + .09)
                for k in range(6):
                    box("#black", x + .026 + .009 * k, x + .030 + .009 * k + .002 * (k % 2), .0480, .0486, z0 + .048, z0 + .072)
            else:  # lidded tote with ribs
                box(c, x + .008, x + b - .008, .058, d - .068, z0, z0 + t - .03, .008), box("#grey", x, x + b, .05, d - .06, z0 + t - .035, z0 + t - .008, .004)
                for k in range(4):
                    box(c, x + b * (k + .7) / 4.4 - .004, x + b * (k + .7) / 4.4 + .004, .052, .060, z0 + .02, z0 + t - .04)
            x += b + .025


def compressor():
    with lying(0, 0, .26, "x"):
        lathe("gloss_r", [(0, -.31), (.07, -.305), (.115, -.28), (.13, -.25), (.13, .25), (.115, .28), (.07, .305), (0, .31)], n=32)
        for z in (-.2, .2):
            ring("#dark", (0, 0, z), .131, .003, 32, 5)
    for x in (-.2, .2):
        for y in (-.09, .09):
            box("#black", x - .012, x + .012, y - .012, y + .012, .03 if x > 0 else 0, .19, .002)
    for y in (-.14, .14):
        with lying(.22, y, .075):
            lathe("#black", [(.03, -.018), (.068, -.018), (.075, -.01), (.075, .01), (.068, .018), (.03, .018)], n=24), cyl("#grey", (0, 0, -.012), (0, 0, .012), .032, n=16)
    box("#dark", -.20, .02, -.075, .075, .40, .56, .02), box("alloy", .05, .15, -.05, .05, .39, .55, .006)
    for k in range(7):
        box("alloy", .035, .165, -.065, .065, .42 + .018 * k, .427 + .018 * k, .001)
    for k in range(6):
        box("#black", -.19 + .03 * k, -.176 + .03 * k, -.0765, -.074, .43, .53)
    for x in (.20, .25):
        with lying(x, -.10, .47):
            lathe("chrome", [(0, -.012), (.024, -.012), (.026, .010), (0, .010)], n=20), cyl("#white", (0, 0, -.0125), (0, 0, -.012), .021, n=20)
        box("#red", x - .0008, x + .0008, -.1136, -.1126, .47, .485)
    tube("alloy", [(.10, .05, .50), (.20, .09, .48), (.23, -.05, .44), (.23, -.05, .39)], .007, 8)
    tube("#black", [(-.31, 0, .40), (-.36, 0, .52), (-.36, 0, .62)], .012, 10), tube("#black", [(-.36, -.10, .62), (-.36, .10, .62)], .016, 10)
    spring("#blue", (.33, -.03, .24), (.33, .08, .24), .075, .006, 6, 24, 6)


def pedal_bin(c):
    lathe(c, [(.0, .02), (.155, .02), (.165, .03), (.175, .52), (.172, .53)], n=36), lathe("#black", [(.17, 0), (.172, .024), (.160, .026)], n=36)
    lathe("alloy", [(.178, .525), (.181, .535), (.180, .555), (.150, .590), (.08, .612), (0, .618)], n=36)
    box("#black", -.035, .035, -.215, -.14, .014, .026, .004), box("#white", -.05, .05, -.1765, -.160, .30, .36)


# ---- reception ------------------------------------------------------------------------------------------------
def till():
    prism("#dark", rrect(0, .03, .20, .16, .02, 4), 0, .010), tube("alloy", [(0, .06, .01), (0, .06, .12), (0, .03, .17)], .011, 10)
    with at(M=Matrix.Translation((0, 0, .20)) @ Matrix.Rotation(-.30, 4, "X")):
        box("#black", -.165, .165, -.008, .010, -.105, .115, .006), box("screen", -.150, .150, -.0094, -.008, -.092, .100)
        for i in range(4):
            for j in range(3):
                box(["#yellow", "#red", "#white", "#sky"][(i + j) % 4], -.138 + .046 * i, -.098 + .046 * i, -.0102, -.0094, -.080 + .046 * j, -.042 + .046 * j)
        box("#white", .060, .140, -.0102, -.0094, -.080, .090), box("#green", .066, .134, -.0108, -.0102, -.074, -.052)
    with at(.30, -.02, 0, -8):  # printer with a slip
        box("#dark", -.065, .065, -.07, .07, 0, .115, .010), box("#black", -.045, .045, -.045, .02, .1145, .1165), tube("#white", [(0, -.040, .113), (0, -.046, .15), (0, -.058, .18)], .001, 4)
        put("#white", [(-.036, -.040, .114), (.036, -.040, .114), (.036, -.050, .165), (-.036, -.050, .165), (.036, -.075, .195), (-.036, -.075, .195)], [(0, 1, 2, 3), (3, 2, 4, 5), (3, 2, 1, 0), (5, 4, 2, 3)]), ball("ledgreen", (.050, -.071, .09), .003, 6)
    with at(-.28, -.06, 0, 12):  # card reader
        box("#black", -.036, .036, -.075, .075, .004, .026, .006), box("screen", -.027, .027, .020, .062, .0258, .0268)
        for i in range(12):
            box("#grey", -.024 + .017 * (i % 3), -.011 + .017 * (i % 3), -.060 + .018 * (i // 3), -.048 + .018 * (i // 3), .0258, .0278, .001)


def bouquet(cells=("sakura", "leaf2", "sakura"), n=22, r=.17):
    lathe("china", [(0, 0), (.045, 0), (.055, .01), (.075, .07), (.066, .13), (.038, .19), (.046, .225), (.041, .225), (.033, .19), (0, .17)], n=28)
    for k in range(n):
        a, u = k * 2.4, .35 + .65 * (1 - k / n)
        d = Vector((math.cos(a) * (1.1 - u), math.sin(a) * (1.1 - u), .55 + u * .55)).normalized()
        t = d.cross(Vector((0, 0, 1))).normalized() if abs(d.z) < .995 else Vector((1, 0, 0))
        tube("#olive", [Vector((0, 0, .19)), Vector((0, 0, .21)) + d * .07], .0018, 5)
        card(cells[k % len(cells)], Vector((0, 0, .21)) + d * .04, d * r * R.uniform(1.0, 1.3), t * r * .48, (0, 0, -.02))


def oval(w, h, n=40, e=.5):
    """Rounded rectangle as points (x, y): e = 1 is an ellipse, smaller is squarer."""
    return [(w * abs(math.cos(t)) ** e * math.copysign(1, math.cos(t)), h * abs(math.sin(t)) ** e * math.copysign(1, math.sin(t))) for t in (TAU * (i + .5) / n for i in range(n))]


def strap(m, pts, h, t=.0022):
    """Flat band standing on its edge along pts."""
    R_ = []
    for i, p in enumerate(pts):
        d = Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])
        n = Vector((d.y, -d.x, 0)).normalized() * t / 2
        p, u = Vector(p), Vector((0, 0, h / 2))
        R_.append([p - n - u, p + n - u, p + n + u, p - n + u])
    loft(m, R_)


def goggles(c="#black"):
    """FPV goggles, looking to -y: moulded body, curved front glass, face foam, head band with buckle, two aerials."""
    W_, H_, z0 = .088, .043, .048
    bow = lambda x: .030 * abs(x / W_) ** 2.6
    ring_ = lambda y, k, q: [(x, y + bow(x), z0 + z) for x, z in oval(W_ * k, H_ * q)]
    loft(c, [ring_(*r) for r in ((-.0530, .885, .800), (-.0560, .925, .870), (-.0555, .965, .935), (-.0515, .990, .980), (-.0440, 1, 1), (-.0120, 1, 1), (-.0110, .985, .975), (-.0085, .985, .975), (-.0075, 1, 1), (.0040, .990, .985), (.0110, .950, .930))][::-1], False)
    o = oval(W_ * .885, H_ * .80)
    V = [(x, -.0530 + bow(x), z0 + z) for x, z in o] + [(x * .5, -.0545 + bow(x * .5), z0 + z * .5) for x, z in o] + [(0, -.0548, z0)]
    k = len(o)
    put("visor", V, [(i, (i + 1) % k, k + (i + 1) % k, k + i)[::-1] for i in range(k)] + [(k + i, k + (i + 1) % k, 2 * k)[::-1] for i in range(k)])
    foam = [[(x, y + bow(x) * .7, z0 + z) for x, z in oval(W_ * a, H_ * q)] for y, a, q in ((.010, .955, .935), (.022, .965, .95), (.032, .93, .90), (.036, .86, .80), (.030, .78, .68), (.010, .76, .64))]
    loft("#char", foam[::-1], False)
    band = bend([(.0870, .028, .050), (.0930, .055, .052), (.0900, .115, .056), (.0600, .165, .058), (.0, .182, .059), (-.0600, .165, .058), (-.0900, .115, .056), (-.0930, .055, .052), (-.0870, .028, .050)], .035, 4)
    strap("#dark", band, .034), strap(c if c != "#black" else "#red", [(x * 1.013, y * 1.004, z + .0) for x, y, z in band[4:-4]], .010, .0026)
    for s in (-1, 1):
        box("#black", s * .0915 - .0035, s * .0915 + .0035, .046, .060, .032, .072, .002)  # buckle
        for q in range(5):  # cooling slots
            box("#black", s * (.036 + .0085 * q) - .0022, s * (.036 + .0085 * q) + .0022, -.040, -.018, z0 + H_ * (1 - .0045 * q) - .0012, z0 + H_ + .0006 - .0004 * q, .0004)
        A_, B_ = Vector((s * .060, -.004, z0 + H_ - .003)), Vector((s * .073, .000, z0 + H_ + .042))
        d = (B_ - A_).normalized()
        cyl("gloss_y", A_, A_ + d * .008, .0050, n=6, soft=False), cyl("#black", A_ + d * .008, B_, .0024, .0020, 10)
        with at(M=Matrix.Translation(B_) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()):
            lathe("#black", [(0, -.001), (.0125, .000), (.0138, .003), (.0132, .008), (.0095, .0125), (.0045, .0145), (0, .0148)], n=22)
    for k, x in enumerate((-.012, 0, .012)):
        cyl("#grey" if k != 1 else "#red", (x, -.030, z0 + H_ - .001), (x, -.030, z0 + H_ + .0018), .0036, n=14)
    ball("ledgreen", (.024, -.030, z0 + H_ + .0003), .0014, 6)
    text("#white", "FPV", (0, -.0562, z0 - H_ * .885), .0085, "en", "S", .0012, slant=.2)


def radio(c="#blue"):
    """Pistol-grip transmitter, seen from its left: moulded foot, grip and head, trigger, foam wheel, screen."""
    slab = lambda z, a, b: [(x, y, z) for x, y in oval(a, b, 36, .42)]
    loft("#dark", [slab(*r) for r in ((0, .050, .040), (.0025, .0545, .0445), (.010, .0560, .0460), (.021, .0550, .0450), (.027, .0510, .0410), (.0300, .0430, .0330))])
    loft(c, [slab(.0118, .0563, .0463), slab(.0134, .0563, .0463)], False)
    G_ = ((.0, .026, .0235, .0205), (.002, .040, .0195, .0170), (.005, .062, .0178, .0160), (.008, .086, .0190, .0168), (.010, .108, .0215, .0180), (.010, .128, .0260, .0200))
    loft("#dark", [[(o + x, y, z) for x, y in oval(a, b, 24, .85)] for o, z, a, b in G_])
    for k in range(8):  # rubber ribs at the back of the grip
        z = .045 + .0078 * k
        o, a, b = (float(np.interp(z, [g[1] for g in G_], [g[i] for g in G_])) for i in (0, 2, 3))
        tube("#black", [(o + (a + .0004) * math.cos(t), (b + .0004) * math.sin(t), z) for t in np.linspace(-1.05, 1.05, 9)], .0017, 5)
    head = lambda y, k, q: [(-.002 + x, y, .1445 + z) for x, z in oval(.0585 * k, .0255 * q, 36, .45)]
    loft("#dark", [head(*r) for r in ((-.0310, .90, .80), (-.0335, .945, .88), (-.0325, .985, .965), (-.0280, 1, 1), (.0280, 1, 1), (.0325, .985, .965), (.0335, .945, .88), (.0310, .90, .80))][::-1])
    box("#black", -.0500, .0060, -.0350, -.0325, .1265, .1625, .002), box("screen", -.0470, .0030, -.0354, -.0350, .1295, .1595)
    for k, (a, b, z) in enumerate(((-.045, -.030, .1555), (-.045, -.012, .1480), (-.045, -.020, .1420), (-.045, -.006, .1360))):
        box("#white", a, b, -.03565, -.0354, z, z + (.0025 if k else .0030))
    box("ledgreen", -.008, .001, -.03565, -.0354, .1545, .1580), box("#yellow", -.006, .001, -.03565, -.0354, .1355, .1475)
    for x, z in ((.018, .155), (.030, .155), (.018, .143), (.030, .143)):
        cyl("#grey", (x, -.0330, z), (x, -.0358, z), .0038, .0034, 16)
    cyl("#black", (.024, -.0330, .1315), (.024, -.0350, .1315), .0062, n=20), cyl(c, (.024, -.0350, .1315), (.024, -.0400, .1315), .0028, .0040, 14)
    cyl("chrome", (.045, -.0325, .152), (.045, -.0350, .152), .0050, n=18), cyl("gloss_r", (.045, -.0350, .152), (.045, -.0362, .152), .0036, n=16)
    q = [(-.019, 0, .1185), (-.031, 0, .108), (-.036, 0, .094), (-.030, 0, .081)]  # trigger and its guard
    loft(c, [[(p[0] + a, b, p[2]) for a, b in ((-.0022, -.0065), (.0022, -.0055), (.0022, .0055), (-.0022, .0065))] for p in bend(q, .02, 4)][::-1])
    tube("#dark", bend([(-.012, 0, .121), (-.044, 0, .118), (-.050, 0, .092), (-.036, 0, .068), (-.013, 0, .066)], .012, 4), .0028, 8)
    with lying(.012, .052, .1445):
        n = 32
        lathe("rubber", [(.0195, -.0145), (.0285, -.0145), (.0312, -.0110), (.0318, 0), (.0312, .0110), (.0285, .0145), (.0195, .0145), (.0195, -.0145)], n=n)
        for k in range(24):
            t = TAU * k / 24
            box_ = [(r * math.cos(t + a), r * math.sin(t + a), z) for r, a in ((.0312, -.030), (.0329, 0), (.0312, .030)) for z in (-.0100, .0100)]
            put("rubber", box_, [(0, 2, 3, 1), (2, 4, 5, 3), (0, 4, 2), (1, 3, 5)])
        lathe("alloy", [(.0195, -.0125), (.0175, -.0125), (.0170, -.0060), (.0175, .0125), (.0195, .0125)], n=n), cyl("alloy", (0, 0, -.018), (0, 0, .0085), .0062, n=16)
        for k in range(5):
            t = TAU * k / 5
            u, w = Vector((math.cos(t), math.sin(t), 0)), Vector((-math.sin(t), math.cos(t), 0))
            loft("alloy", [[u * r - w * h + Vector((0, 0, -.0125)), u * r + w * h + Vector((0, 0, -.0125)), u * r + w * h + Vector((0, 0, -.0095)), u * r - w * h + Vector((0, 0, -.0095))] for r, h in ((.005, .0035), (.011, .0022), (.0178, .0032))])
        cyl(c, (0, 0, -.0205), (0, 0, -.018), .0045, n=16)
    cyl("#black", (.046, .010, .168), (.046, .020, .168), .0052, n=14), tube("#black", [(.046, .015, .168), (.040, .015, .200), (.030, .015, .250)], [.0042, .0036, .0030], 10)
    tube("chrome", [(-.040 + .0065 * math.cos(t), 0, .1745 + .0065 * math.sin(t)) for t in np.linspace(0, TAU, 17)[:-1]], .0011, 6, True)


def helmet(c="gloss_r"):
    """Full-face helmet, looking to -y: shell with a chin bar, eye port, visor on hinges, vents, spoiler, padding."""
    def skin(a, z, o=0.0):  # a: 0 looks forward, + to the left
        r = shell(z)
        f = max(0, math.cos(a))
        chin = .020 * f ** 3 * math.exp(-((z - .052) / .038) ** 2) - .006 * f ** 2 * math.exp(-((z - .138) / .035) ** 2)
        back = .008 * max(0, -math.cos(a)) ** 2 * math.exp(-((z - .13) / .08) ** 2)
        return (r + o + chin * 1.0) * math.sin(a) * .925, -(r + o + chin + back) * math.cos(a) * 1.075, z

    def shell(z):
        t = max(0.0, (z - .125) / .1370)
        return .1205 * math.sqrt(max(1e-6, 1 - t ** 2.35)) if t > 0 else .1205 - .030 * ((.125 - z) / .125) ** 2.4
    zs = lambda v: .004 + .258 * math.sin(v * math.pi / 2) ** .92
    port = lambda a, z: abs(a) < 1.20 and .098 < z < .176
    n, m = 60, 34
    G_ = [[(math.tau * i / n - math.pi, zs(j / m)) for i in range(n)] for j in range(m + 1)]
    V = [skin(a, z) for row in G_ for a, z in row]
    F = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(m) for i in range(n) if not port(math.tau * (i + .5) / n - math.pi, (zs(j / m) + zs((j + 1) / m)) / 2)]
    put(c, V, F)
    sheet("visor", lambda u, v: skin(-1.30 + 2.60 * u, .092 + .090 * v, .0022), 22, 5, -.0016)  # visor over the port, with its seal
    edge = [skin(a, .092, .0026) for a in np.linspace(-1.30, 1.30, 19)] + [skin(a, .182, .0026) for a in np.linspace(1.30, -1.30, 19)]
    tube("#black", edge, .0022, 5, True)
    for z0, z1, k in ((.190, .1965, "#white"), (.200, .203, "#white")):  # painted bands
        sheet(k, lambda u, v: skin(math.tau * u, z0 + (z1 - z0) * v, .0007), 48, 1, .0004)
    for s in (-1, 1):  # hinge, chin vents, crown vents
        p = Vector(skin(s * 1.42, .137, .001))
        q = Vector(skin(s * 1.42, .137, .010))
        cyl("#dark", p, q, .019, .016, 22), cyl("alloy", q, q + (q - p) * .12, .0070, n=14)
        for k in range(3):
            a, b = Vector(skin(s * (.30 + .10 * k), .052, .0004)), Vector(skin(s * (.30 + .10 * k), .052, .0016))
            tube("#black", [skin(s * (.27 + .11 * k), .040, .0004), skin(s * (.31 + .11 * k), .066, .0004)], .0028, 6)
        tube("#dark", [skin(s * .30, .214, .001), skin(s * .36, .228, .003), skin(s * .55, .241, .002)], [.003, .0065, .003], 8)
    tube("#black", [skin(-.13, .044, .0006), skin(.13, .044, .0006)], .0040, 6), tube("#black", [skin(-.13, .058, .0006), skin(.13, .058, .0006)], .0040, 6)
    sheet("#dark", lambda u, v: (lambda p: (p[0], p[1] + .020 * v, p[2] + .004 * v))(skin(math.pi - .75 + 1.5 * u, .196, .001)), 14, 2, .003)  # spoiler at the back
    e = [skin(a, .006, .000) for a in np.linspace(-math.pi, math.pi, 41)[:-1]]
    tube("#black", e, .0045, 7, True)  # rubber edge
    lathe("#dark", [(.090, .006), (.078, .010), (.072, .060), (.080, .110), (.092, .150)], n=30), lathe("#char", [(.092, .150), (.075, .200), (0, .225)], n=24)
    tube("#black", bend([(-.070, -.01, .012), (-.050, -.03, -.0), (.050, -.03, .0), (.070, -.01, .012)], .02, 3), .0040, 6)


def espresso(w=.66):
    box("chrome", -w / 2, w / 2, 0, .42, .05, .11, .012), box("#dark", -w / 2 + .03, w / 2 - .03, -.03, .20, .085, .112, .004)
    for k in range(18):
        box("chrome", -w / 2 + .045 + (w - .09) * k / 17 - .004, -w / 2 + .045 + (w - .09) * k / 17 + .004, -.026, .19, .112, .116)
    box("gloss_r", -w / 2, w / 2, .15, .42, .11, .40, .020), box("chrome", -w / 2, w / 2, -.01, .42, .295, .405, .022), box("#black", -w / 2 + .03, w / 2 - .03, -.0135, -.009, .325, .380, .003)
    for x in (-w / 2 + .05, w / 2 - .05):
        for y in (.04, .36):
            cyl("#black", (x, y, 0), (x, y, .055), .018, .022, 14)
    for s in (-1, 1):
        x = s * w * .20
        lathe("chrome", [(0, .295), (.040, .295), (.040, .262), (.034, .255), (.034, .243), (0, .243)][::-1], (x, .055, 0), 24)
        tube("#black", [(x, .02, .250), (x, -.05, .247), (x, -.125, .243)], [.009, .013, .015], 12), lathe("alloy", [(.036, .246), (.036, .228), (.012, .222), (0, .222)][::-1], (x, .055, 0), 20)
        for q in (-.010, .010):
            cyl("chrome", (x + q, .055, .222), (x + q, .055, .205), .005, n=8)
        cup(x, .055, .116)
        for k in range(4):
            cyl("alloy", (x - .045 + .03 * k, -.0135, .352), (x - .045 + .03 * k, -.0175, .352), .009, n=14)
            ball("ledgreen" if k == 1 else "ice", (x - .045 + .03 * k, -.0145, .334), .0022, 5)
        tube("chrome", [(s * w * .43, .0, .30), (s * w * .44, -.05, .285), (s * w * .44, -.075, .20), (s * w * .425, -.065, .125)], .005, 8), cyl("#black", (s * w * .43, -.012, .345), (s * w * .43, -.040, .345), .015, n=16)
    with lying(0, -.0135, .352):
        lathe("chrome", [(0, -.008), (.026, -.008), (.028, 0), (0, 0)], n=26), cyl("#cream", (0, 0, -.0085), (0, 0, -.008), .023, n=24)
    tube("chrome", [(-w / 2 + .03, .02, .405), (-w / 2 + .03, .02, .435), (w / 2 - .03, .02, .435), (w / 2 - .03, .02, .405)], .005, 8)
    for i in range(6):
        for j in range(3):
            cup(-w / 2 + .09 + .096 * i, .10 + .092 * j, .405, plate=False, flip=True)


def grinder():
    box("#dark", -.085, .085, -.12, .12, 0, .05, .012), box("#dark", -.070, .070, -.02, .11, .05, .30, .018), box("#dark", -.055, .055, -.10, .02, .22, .29, .012)
    lathe("clear", [(.055, .30), (.060, .33), (.095, .46), (.095, .48)], (0, .03, 0), 28), lathe("#black", [(.098, .478), (.098, .492), (0, .500)], (0, .03, 0), 28), lathe("#darkwood", [(0, .400), (.076, .400), (.055, .315), (0, .310)][::-1], (0, .03, 0), 24)
    lathe("alloy", [(.012, .160), (.034, .220)], (0, -.055, 0), 18), box("screen", -.030, .030, -.1015, -.0995, .240, .272), lathe("alloy", [(0, .052), (.030, .052), (.034, .11), (.031, .11)], (0, -.055, 0), 20)


def cup(x, y, z, r=.034, plate=True, flip=False, c="china"):
    with at(x, y, z):
        p = [(0, .003), (r * .55, .003), (r * .60, 0), (r * .68, .004), (r * .95, .030), (r, .055), (r * .94, .055), (r * .86, .030), (r * .55, .010), (0, .009)]
        if flip:
            p = [(a, .055 - b) for a, b in p][::-1]
        lathe(c, p, n=22)
        a = R.uniform(0, 6.28)
        d = Vector((math.cos(a), math.sin(a), 0))
        tube(c, [d * r * .90 + Vector((0, 0, .044)), d * r * 1.45 + Vector((0, 0, .046)), d * r * 1.55 + Vector((0, 0, .030)), d * r * 1.25 + Vector((0, 0, .016)), d * r * .80 + Vector((0, 0, .016))], .0034, 6)
        if plate:
            lathe(c, [(0, -.004), (r * 1.0, -.004), (r * 1.95, .008), (r * 1.98, .010), (r * 1.1, .001), (0, .001)], n=28)
            if not flip:
                lathe("#darkwood", [(0, .042), (r * .88, .042)], n=20)


def bottle(x, y, z, k):
    with at(x, y, z, 160 + 37 * k % 40):
        scan("wine_" + "abcd"[k % 4], .95)


def locker(w, h, no, accent):
    """One steel door, hinge left: gap, louvres, number, handle, lock."""
    box("panel", 0, w, -.020, 0, 0, h, .004)
    for z in (h - .13, .10):
        for k in range(4):
            box("#black", w * .24, w * .76, -.0208, -.0196, z + .017 * k, z + .006 + .017 * k), box("panel", w * .24, w * .76, -.0255, -.020, z + .006 + .017 * k, z + .008 + .017 * k)
    box("#black", w - .085, w - .045, -.0215, -.0195, h * .46, h * .46 + .13, .002), box(accent, w - .078, w - .052, -.040, -.036, h * .46 + .012, h * .46 + .118, .002)
    for z in (h * .46 + .02, h * .46 + .108):
        box(accent, w - .070, w - .060, -.038, -.020, z - .004, z + .004)
    cyl("chrome", (w - .065, -.020, h * .46 - .025), (w - .065, -.027, h * .46 - .025), .010, n=16)
    box("#dark", .045, .115, -.0225, -.0195, h * .70, h * .70 + .042, .002), text("#white", f"{no:02d}", (.080, -.0230, h * .70 + .021), .028, "en", "S", .0006)
    for z in (.10, h - .10):
        cyl("steel", (-.002, -.018, z - .028), (-.002, -.018, z + .028), .005, n=10)


def poster(w, h):
    for a in ((-w / 2 - .02, w / 2 + .02, -.02, 0), (-w / 2 - .02, w / 2 + .02, h, h + .02), (-w / 2 - .02, -w / 2, 0, h), (w / 2, w / 2 + .02, 0, h)):
        box("#black", a[0], a[1], -.022, 0, a[2], a[3], .002)
    box("#cream", -w / 2, w / 2, -.006, 0, 0, h)
    quad("#red", (-w / 2, -.0066, h * .30), (w / 2, -.0066, h * .46), (w / 2, -.0066, h * .84), (-w / 2, -.0066, h * .68)), quad("#dark", (-w / 2, -.0070, h * .26), (w / 2, -.0070, h * .42), (w / 2, -.0070, h * .45), (-w / 2, -.0070, h * .29))
    with lying(0, -.0085, h * .57):  # a wheel
        lathe("#dark", [(w * .20, .001), (w * .32, .0005), (w * .32, -.001), (w * .20, -.0015)][::-1], n=44)
        for k in range(10):
            a = TAU * k / 10
            cyl("#dark", (0, 0, 0), (w * .21 * math.cos(a), w * .21 * math.sin(a), 0), .006, n=5)
        lathe("#yellow", [(0, -.004), (w * .05, -.004), (w * .05, 0)], n=20)
    text("#dark", "DRIFT", (0, -.0075, h * .915), h * .10, "en", "S", .001, slant=.2, bold=.02), text("#dark", "KEEP IT SIDEWAYS", (0, -.0075, h * .15), h * .042, "en", "S", .001), text("#red", "FPV RACING", (0, -.0075, h * .07), h * .040, "en", "S", .001, slant=.2)


def offroad(r=.135, w=.110):
    """Wheel of the buggy round the z axis, face to +z: knobs in rows, side lugs, bead ring with bolts, spokes, disc."""
    lathe("rubber", [(r * .60, -w * .40), (r * .70, -w * .47), (r * .84, -w * .47), (r * .93, -w * .41), (r * .965, -w * .24), (r * .97, 0), (r * .965, w * .24), (r * .93, w * .41), (r * .84, w * .47), (r * .70, w * .47), (r * .60, w * .40)], n=44)
    for z in (-w * .474, w * .474):
        ring("#tyre", (0, 0, z), r * .77, .0016, 44, 4)
    n = 22

    def knob(a, z, da, dz, r0, r1, skew=0.0):
        V = []
        for rr, k in ((r0, 1.0), (r1, .80)):
            for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                t = a + u * da * k + v * skew
                V.append((rr * math.cos(t), rr * math.sin(t), z + v * dz * k))
        put("#tyre", V, [(4, 5, 6, 7)] + [(j, (j + 1) % 4, 4 + (j + 1) % 4, 4 + j) for j in range(4)])
    for i in range(n):
        a = TAU * i / n
        for s in (-1, 1):
            knob(a + s * TAU / n * .25, s * w * .115, .072, w * .085, r * .955, r * 1.035, -s * .035)
            knob(a - s * TAU / n * .25, s * w * .315, .060, w * .085, r * .94, r * 1.020, -s * .045)
            V = []  # lug that runs over the shoulder
            for rr, z, k in ((.955, .415, 1), (.890, .480, .9), (.815, .500, .7), (.945, .355, 1), (.87, .42, .9), (.80, .46, .7)):
                for u in (-1, 1):
                    t = a + u * .052 * k
                    V.append((r * (rr + (.045 if k == 1 and z > .4 else 0)) * math.cos(t), r * (rr + (.045 if k == 1 and z > .4 else 0)) * math.sin(t), s * w * z))
            F = [(0, 1, 3, 2), (2, 3, 5, 4), (0, 2, 8, 6), (1, 7, 9, 3), (2, 4, 10, 8), (3, 9, 11, 5), (0, 6, 7, 1), (4, 5, 11, 10)]
            put("#tyre", V, F if s < 0 else [f[::-1] for f in F])
    lathe("alloy", [(r * .60, -w * .42), (r * .585, -w * .42), (r * .55, -w * .30), (r * .53, 0), (r * .55, w * .26), (r * .585, w * .38)], n=36)
    lathe("gloss_r", [(r * .53, w * .36), (r * .545, w * .43), (r * .625, w * .43), (r * .635, w * .39), (r * .625, w * .36)], n=40)
    for k in range(14):
        a = TAU * k / 14
        cyl("chrome", (r * .585 * math.cos(a), r * .585 * math.sin(a), w * .42), (r * .585 * math.cos(a), r * .585 * math.sin(a), w * .455), .0034, n=6, soft=False)
    lathe("steel", [(r * .20, -w * .10), (r * .44, -w * .10), (r * .44, -w * .04), (r * .20, -w * .04)], n=32)
    for k in range(16):
        a = TAU * k / 16
        cyl("#black", (r * .36 * math.cos(a), r * .36 * math.sin(a), -w * .045), (r * .36 * math.cos(a), r * .36 * math.sin(a), -w * .036), .0032, n=6)
    for k in range(6):  # forked spokes, dished
        a = TAU * k / 6
        for o in (-1, 1):
            R_ = []
            for q, sp, z, h, t in ((.15, .06, .30, .0085, .010), (.30, .10, .27, .0070, .009), (.45, .20, .27, .0060, .008), (.565, .30, .31, .0075, .009)):
                b = a + o * sp * .62
                c, d = Vector((r * q * math.cos(b), r * q * math.sin(b), w * z)), Vector((-math.sin(b), math.cos(b), 0))
                R_.append([c - d * h - Vector((0, 0, t)), c + d * h - Vector((0, 0, t)), c + d * h * .55, c - d * h * .55])
            loft("alloy", R_, False)
    lathe("alloy", [(0, -w * .3), (.022, -w * .3), (.024, w * .22), (.030, w * .30), (.026, w * .345), (.018, w * .355)], n=24), lathe("gloss_r", [(.0165, w * .34), (.0165, w * .41), (.012, w * .44), (0, w * .44)], n=20)
    for k in range(6):
        a = TAU * (k + .5) / 6
        cyl("chrome", (.0235 * math.cos(a), .0235 * math.sin(a), w * .33), (.0235 * math.cos(a), .0235 * math.sin(a), w * .385), .0028, n=6, soft=False)


def buggy():
    """Show piece 1.6 m long: tube frame, long-travel suspension, bucket seat, motor. Wheels at z = 0.13."""
    y = "gloss_y"
    N = [0]

    def bar(p, r=.0125, m=y):
        tube(m, bend(p, .045, 4) if len(p) > 2 else p, r, 12)
        for q in (p[0], p[-1]):  # weld beads
            N[0] += 1

    def two(p, r=.0125, m=y):
        bar(p, r, m), bar([(a, -b, c) for a, b, c in p], r, m)

    def rose(p, r=.011):
        ball("chrome", p, r, 8)
    two([(-.62, .13, .17), (-.45, .17, .15), (.30, .17, .15), (.62, .11, .19), (.70, .09, .24)])
    two([(-.60, .13, .30), (-.40, .20, .33), (.05, .24, .335), (.36, .19, .34), (.62, .11, .29), (.70, .09, .24)])
    two([(-.40, .20, .33), (-.30, .175, .54), (-.24, .165, .565), (.02, .165, .575), (.09, .17, .555), (.36, .19, .34)])
    two([(-.24, .165, .565), (-.60, .13, .30)], .0105), two([(-.10, .166, .57), (-.12, .230, .335)], .011)
    for p in ((-.45, .17, .15), (.30, .17, .15), (-.40, .20, .33), (.36, .19, .34), (-.24, .165, .565), (.05, .166, .572), (.62, .11, .19), (.62, .11, .29), (-.60, .13, .30), (-.60, .13, .17), (.70, .09, .24)):
        bar([p, (p[0], -p[1], p[2])], .011)
    two([(-.45, .17, .15), (-.40, .20, .33)], .010), two([(.30, .17, .15), (.36, .19, .34)], .010), two([(-.45, .17, .15), (-.12, .230, .335)], .0095), two([(-.12, .230, .335), (.30, .17, .15)], .0095)
    bar([(-.24, .165, .565), (.05, -.166, .572)], .0095), bar([(-.24, -.165, .565), (.05, .166, .572)], .0095)
    for x, b, z in ((-.40, .20, .33), (.36, .19, .34), (-.12, .23, .335), (-.24, .165, .565), (.30, .17, .15), (-.45, .17, .15)):  # gussets at the joints
        for s in (-1, 1):
            ball(y, (x, s * b, z), .0145, 8)
    prism("alloy", [(-.60, -.115), (-.44, -.152), (.29, -.152), (.56, -.098), (.56, .098), (.29, .152), (-.44, .152), (-.60, .115)], .137, .1405)
    for x in np.linspace(-.40, .26, 12):
        box("alloy", x - .009, x + .009, -.120, .120, .1405, .1435, .001)
    # side panels stand outside the frame on quarter-turn fasteners; bonnet, nose and roof skins
    w = lambda x, z: .172 + (z - .15) / .185 * (.052 + .012 * math.cos((x + .05) * 4)) - .030 * max(0, abs(x + .06) - .22) / .2 + .0165
    for s in (-1, 1):
        def side(u, v):
            z0, z1 = .176 + .010 * u, .318 - .006 * u
            z = z0 + (z1 - z0) * v
            x = -.375 + u * (.655 + .060 * v)
            return x, s * (w(x, z) + .0045 * math.sin(math.pi * v)), z
        sheet("gloss_w", side if s < 0 else (lambda u, v: side(1 - u, v)), 12, 5, .003)
        for u in (.03, .35, .66, .97):
            for v in (.10, .90):
                p = Vector(side(u, v))
                cyl("chrome", p, p + Vector((0, s * .0022, 0)), .0058, n=12), box("#black", p.x - .0042, p.x + .0042, p.y + s * .0024 - .0003, p.y + s * .0024 + .0003, p.z - .0006, p.z + .0006)
        a, b = Vector(side(.47, .25)), Vector(side(.47, .75))  # lettering lies on the leaning panel
        up_ = (b - a).normalized()
        al = (Vector(side(.60, .5)) - Vector(side(.34, .5))).normalized() * -s
        up_ = (up_ - al * up_.dot(al)).normalized()
        n_ = al.cross(up_)
        with at(M=Matrix.Translation(Vector(side(.47, .5)) + n_ * .0012) @ Matrix((al, up_, n_)).transposed().to_4x4()):
            text("#red", "FPV RACING", (0, 0, 0), .058, "en", "U", .0016, slant=.2, bold=.012)
        for u0, u1, m in ((.03, .16, "#red"), (.17, .20, "#dark"), (.84, .87, "#dark"), (.88, .96, "#red")):  # slashes in the paint
            q = [side(u0 + .05 * v, v) for v in (.04, .35, .65, .96)] + [side(u1 + .05 * v, v) for v in (.96, .65, .35, .04)]
            q = [(a, b + s * .0030, c) for a, b, c in q]
            put(m, q, [(0, 1, 6, 7), (1, 2, 5, 6), (2, 3, 4, 5)] if s > 0 else [(7, 6, 1, 0), (6, 5, 2, 1), (5, 4, 3, 2)])
    hood = lambda u, v: (.335 + .275 * u, (v - .5) * 2 * (.163 - .066 * u), .3565 - .050 * u + .014 * math.cos((v - .5) * math.pi) * (1 - .4 * u))
    sheet("gloss_w", hood, 8, 10, .003)
    for a, b, m in ((.40, .60, "#red"), (.34, .365, "#dark"), (.635, .66, "#dark")):
        q = [(*hood(i / 6, v)[:2], hood(i / 6, v)[2] + .0008) for i in range(7) for v in (a, b)]
        put(m, q, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(6)])
    for s in (-1, 1):  # louvres, catches, mirrors on stalks
        for k in range(4):
            box("#black", .385 + .022 * k, .397 + .022 * k, s * .085 - .024, s * .085 + .024, .3595 - .004 * k, .3640 - .004 * k, .001)
        for u, v in ((.06, .06), (.94, .09)):
            p = hood(u, v if s > 0 else 1 - v)
            cyl("chrome", p, (p[0], p[1], p[2] + .004), .0065, n=14)
        tube("#black", [(.30, s * .185, .385), (.315, s * .225, .405), (.315, s * .245, .415)], .0045, 8)
        with at(.315, s * .262, .420, s * 8):
            loft("#dark", [[(e, .028 * k * math.cos(t), .018 * k * math.sin(t)) for t in np.linspace(0, TAU, 14, endpoint=False)] for e, k in ((.016, .25), (.012, .75), (.003, 1), (-.006, 1), (-.0075, .93))])
            put("chrome", [(-.0078, .0250 * math.cos(t), .0155 * math.sin(t)) for t in np.linspace(0, TAU, 14, endpoint=False)], [tuple(range(14))[::-1]])
    sheet("gloss_w", lambda u, v: (-.225 + .235 * u, (v - .5) * .300, .5835 + .006 * math.sin(math.pi * u) + .003 * math.cos((v - .5) * math.pi)), 5, 6, .003), text("#dark", "26", (-.105, 0, .5920), .15, "en", "U", .0050, bold=.012)
    # bucket seat: one shell, padding in ribs, belts through their slots
    P = [(.115, .186, .060), (.090, .200, .035), (.02, .193, -.02), (-.055, .192, .02), (-.108, .215, .45), (-.135, .270, .90), (-.158, .340, 1.18), (-.182, .410, 1.22), (-.200, .465, 1.22), (-.212, .505, 1.2), (-.226, .555, 1.2)]
    for m, o, wd in (("#black", -.010, 1.0), ("#slate", 0.0, .90)):
        rings = []
        for k, (x, z, tilt) in enumerate(P):
            t = Vector((-math.sin(tilt), 0, math.cos(tilt)))  # away from the shell, towards the driver
            t = Vector((t.z, 0, 0)) + Vector((0, 0, 0)) if False else Vector((math.sin(tilt), 0, math.cos(tilt)))
            half = (.080, .086, .090, .092, .092, .093, .096, .094, .074, .056, .050)[k] * wd
            lift = (.012, .030, .036, .042, .048, .046, .050, .046, .016, .022, .018)[k]
            rib = .004 * math.cos(k * math.pi) if m != "#black" else 0
            up_, dn_ = [], []
            for j in range(11):
                v = -1 + .2 * j
                h = lift * max(0, (abs(v) - .52) / .48) ** 1.6 + (rib + .006) * (abs(v) < .55) * (m != "#black")
                up_.append(Vector((x, v * half, z)) + t * (h + o))
                dn_.append(Vector((x, v * half * 1.02, z)) + t * (h + o - (.008 if m == "#black" else .004)))
            rings.append(up_ + dn_[::-1])
        loft(m, rings)
    for s in (-1, 1):
        for a, b in (([(-.222, s * .032, .470), (-.196, s * .036, .468), (-.150, s * .043, .385), (-.112, s * .036, .285), (-.080, s * .014, .238)], .019), ([(-.075, s * .096, .222), (-.066, s * .060, .232), (-.070, s * .016, .236)], .017)):
            q = bend(a, .03, 3)
            V = []
            for i, p in enumerate(q):
                d = (Vector(q[min(i + 1, len(q) - 1)]) - Vector(q[max(i - 1, 0)])).normalized()
                e = d.cross(Vector((1, 0, .7))).normalized() * b / 2
                V += [tuple(Vector(p) - e), tuple(Vector(p) + e)]
            F = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(q) - 1)]
            put("#red", V, F + [f[::-1] for f in F])
        box("#black", -.160, -.148, s * .043 - .013, s * .043 + .013, .372, .386, .001)
    cyl("chrome", (-.076, 0, .230), (-.066, 0, .247), .017, n=20), cyl("#red", (-.066, 0, .247), (-.063, 0, .251), .011, n=16)
    # dash with gauges, wheel, pedals, lever
    box("#dark", .205, .255, -.155, .155, .275, .325, .012), box("screen", .2025, .2045, -.045, .045, .285, .317), box("#black", .2035, .2055, -.049, .049, .281, .321, .001)
    for k, b in enumerate((-.120, -.080, .080, .120)):
        with at(M=Matrix.Translation((.205, b, .302)) @ Matrix.Rotation(-math.pi / 2, 4, "Y")):
            lathe("chrome", [(.0165, -.002), (.0165, .004), (.0140, .005), (.0135, .002)], n=20), lathe("#black", [(.0137, .002), (0, .002)], n=20), box("#red", -.0008, .0100, -.0007, .0007, .0021, .0028)
            for q in range(7):
                t = 2.4 - q * .8
                box("#white", .0110 * math.cos(t) - .0009, .0110 * math.cos(t) + .0009, .0110 * math.sin(t) - .0009, .0110 * math.sin(t) + .0009, .0021, .0024)
    for k in range(4):
        cyl("#red" if k == 0 else "chrome", (.205, .150 - .010 * k - .3 * (k > 9), .284), (.195, .150 - .010 * k, .286), .0028, n=8)
    with at(M=Matrix.Translation((.118, .0, .318)) @ Matrix.Rotation(-.95, 4, "Y")):
        q = [(.062 * math.cos(t), .062 * math.sin(t) if abs(math.sin(t)) < 2 else 0, .004 * math.cos(t)) for t in np.linspace(0, TAU, 32, endpoint=False)]
        tube("#black", q, .0080, 10, True), cyl("alloy", (0, 0, -.075), (0, 0, .002), .010, n=14), cyl("#dark", (0, 0, .002), (0, 0, .012), .015, .012, 18), cyl("#yellow", (0, 0, .012), (0, 0, .0126), .0085, n=16)
        for a in (0, 2.09, 4.19):
            e = Vector((math.cos(a), math.sin(a), 0))
            f = Vector((-math.sin(a), math.cos(a), 0))
            loft("alloy", [[e * r_ - f * h, e * r_ + f * h, e * r_ + f * h + Vector((0, 0, .004)), e * r_ - f * h + Vector((0, 0, .004))] for r_, h in ((.010, .010), (.030, .006), (.056, .008))])
            for r_ in (.024, .036):
                cyl("#black", e * r_ + Vector((0, 0, .0038)), e * r_ + Vector((0, 0, .0045)), .0028, n=8)
    for b in (-.035, .020, .055):
        tube("alloy", [(.42, b, .150), (.405, b, .200), (.392, b, .225)], .004, 6), box("rubber", .386, .392, b - .012, b + .012, .212, .238, .001)
    tube("alloy", [(.02, -.118, .145), (.015, -.120, .22), (.000, -.122, .285)], .005, 8), ball("#black", (.000, -.122, .292), .013, 10)
    # motor: ribbed case, head, pulleys, airbox, plug leads, battery, exhausts, radiator with fan
    box("alloy", -.425, -.27, -.085, .085, .155, .235, .012), box("alloy", -.40, -.29, -.070, .070, .235, .272, .006), box("gloss_r", -.395, -.295, -.066, .066, .272, .294, .010)
    for k in range(7):
        box("alloy", -.418 + .022 * k, -.411 + .022 * k, -.0885, .0885, .165, .228, .001)
    for k in range(4):
        b = -.045 + .030 * k
        cyl("#black", (-.345, b, .292), (-.345, b, .306), .0065, n=10), tube("#black", bend([(-.345, b, .304), (-.355, b, .325), (-.385, b * .5, .322), (-.41, b * .3, .28)], .02, 3), .0032, 6), cyl("chrome", (-.312, b, .294), (-.312, b, .299), .0045, n=6, soft=False)
    with lying(-.35, -.094, .205):
        lathe("steel", [(0, -.006), (.030, -.006), (.026, 0), (.030, .006), (0, .006)][::-1], n=26)
    with lying(-.30, -.094, .262):
        lathe("steel", [(0, -.006), (.018, -.006), (.015, 0), (.018, .006), (0, .006)][::-1], n=20)
    ring_ = [(-.35 + .031 * math.cos(t), -.094, .205 + .031 * math.sin(t)) for t in np.linspace(-2.6, .35, 9)] + [(-.30 + .019 * math.cos(t), -.094, .262 + .019 * math.sin(t)) for t in np.linspace(.35, 3.3, 7)]
    tube("#black", ring_, .0030, 5, True)
    lathe("#black", [(0, .300), (.046, .300), (.050, .306), (.050, .334), (.044, .342), (0, .344)], (-.262, .030, 0), 28)
    for k in range(20):
        a = TAU * k / 20
        box("#red", -.262 + .0505 * math.cos(a) - .0018, -.262 + .0505 * math.cos(a) + .0018, .030 + .0505 * math.sin(a) - .0018, .030 + .0505 * math.sin(a) + .0018, .308, .332)
    box("#black", -.22, -.165, .095, .145, .1365, .205, .004), box("#yellow", -.217, -.168, .0935, .0955, .155, .185)
    for b, c in ((.108, "#red"), (.132, "#black")):
        cyl("#grey", (-.192, b, .205), (-.192, b, .213), .005, n=10), tube(c, bend([(-.192, b, .212), (-.20, b, .235), (-.26, b - .03, .24), (-.30, .085, .20)], .02, 3), .0040, 6)
    for s in (-1, 1):
        for k in range(2):
            tube("chrome", bend([(-.37 + .045 * k, s * .070, .255), (-.37 + .045 * k, s * .105, .262), (-.44, s * .112, .245), (-.50, s * .100, .232)], .03, 4), .0095, 12)
        lathe_ = [(-.50, .012), (-.515, .024), (-.66, .024), (-.675, .015), (-.715, .015), (-.722, .017)]
        with at(0, s * .100, .230):
            loft("chrome", [[(a, q * math.cos(t), q * math.sin(t)) for t in np.linspace(0, TAU, 20, endpoint=False)] for a, q in lathe_], False), cyl("#black", (-.7215, 0, 0), (-.700, 0, 0), .0125, n=16)
        for a in (-.53, -.64):
            tube("steel", [(a, s * .100 + .0255 * math.cos(t), .230 + .0255 * math.sin(t)) for t in np.linspace(0, TAU, 18, endpoint=False)], .0018, 5, True)
    box("#black", -.558, -.532, -.095, .095, .325, .465, .005), box("alloy", -.552, -.538, -.088, .088, .465, .472, .002), cyl("chrome", (-.545, .06, .470), (-.545, .06, .482), .009, n=14)
    for k in range(16):
        box("alloy", -.5312, -.5300, -.084, .084, .334 + .0078 * k, .3368 + .0078 * k)
    for k in range(12):
        box("steel", -.5316, -.5308, -.080 + .0142 * k, -.0792 + .0142 * k, .334, .456)
    with at(M=Matrix.Translation((-.565, 0, .395)) @ Matrix.Rotation(-math.pi / 2, 4, "Y")):
        lathe("#dark", [(.052, -.006), (.056, 0), (.056, .008), (.050, .008), (.050, -.006)], n=30), cyl("#dark", (0, 0, -.002), (0, 0, .010), .014, n=16)
        for k in range(7):
            a = TAU * k / 7
            put("#black", [(.012 * math.cos(a), .012 * math.sin(a), 0), (.012 * math.cos(a + .5), .012 * math.sin(a + .5), .006), (.049 * math.cos(a + .42), .049 * math.sin(a + .42), .006), (.049 * math.cos(a), .049 * math.sin(a), 0)], [(0, 1, 2, 3), (3, 2, 1, 0)])
    for b, z in ((-.07, .34), (.07, .45)):
        tube("#black", bend([(-.532, b, z), (-.49, b, z), (-.45, b * .8, .29), (-.40, b * .8, .262)], .03, 4), .0095, 10)
    # light bar, head lamps with bowls
    box("#black", .055, .080, -.155, .155, .588, .616, .006)
    for k in range(12):
        box("#black", .049, .055, -.150 + .0265 * k, -.146 + .0265 * k, .590, .614)
    for k in range(6):
        with at(M=Matrix.Translation((.080, -.127 + .0508 * k, .602)) @ Matrix.Rotation(math.pi / 2, 4, "Y")):
            lathe("chrome", [(.0215, -.002), (.0225, .003), (.0215, .006), (.0195, .006), (.0150, -.001), (.004, -.004)], n=20), lathe("lamp" if k in (1, 4) else "#ice" if False else "gloss_w", [(.0045, -.0035), (.0040, .001), (0, .002)], n=12), lathe("clear", [(.0195, .0052), (.010, .0066), (0, .0070)], n=18)
    for s in (-1, 1):
        cyl("#black", (.068, s * .125, .574), (.068, s * .125, .590), .006, n=10)
        with at(M=Matrix.Translation((.612, s * .056, .255)) @ Matrix.Rotation(math.pi / 2, 4, "Y")):
            lathe("#black", [(0, -.050), (.018, -.046), (.034, -.026), (.040, 0), (.040, .010), (.037, .012), (.035, .008)], n=26), lathe("chrome", [(.035, .008), (.030, -.008), (.018, -.022), (.006, -.026)], n=24), lathe("lamp", [(.006, -.026), (.005, -.014), (0, -.012)], n=12), lathe("clear", [(.035, .009), (.020, .014), (0, .016)], n=22)
        tube("#black", [(.612, s * .056, .215), (.620, s * .056, .190)], .005, 6)
    # wing: a cambered plank between end plates, on braced posts
    prof = [(-.655, .618), (-.62, .628), (-.57, .632), (-.52, .627), (-.480, .614), (-.52, .617), (-.57, .620), (-.62, .616)]
    loft("#dark", [[(a, b, c) for a, c in prof] for b in np.linspace(-.255, .255, 5)][::-1]), box("#dark", -.662, -.655, -.255, .255, .612, .640, .001)
    for s in (-1, 1):
        o = bend([(-.675, .575), (-.675, .672), (-.60, .672), (-.465, .640), (-.450, .600), (-.50, .575)], .02, 3) if False else rrect(-.565, .622, .220, .100, .020, 5)
        sg = 1 if s > 0 else -1
        V = [(a, s * .255, c) for a, c in o] + [(a, s * .260, c) for a, c in o]
        k = len(o)
        F = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [(i, k + i, k + (i + 1) % k, (i + 1) % k) for i in range(k)]
        put("gloss_r", V, F if s > 0 else [f[::-1] for f in F]), text("#white", "26", (-.565, s * .2612, .622), .060, "en", "N" if s > 0 else "S", .0006, slant=.2, bold=.01)
        tube("alloy", bend([(-.55, s * .10, .618), (-.525, s * .12, .54), (-.468, s * .155, .400)], .03, 4), .0075, 10), tube("alloy", [(-.60, s * .10, .617), (-.505, s * .130, .490)], .0045, 8), cyl("chrome", (-.55, s * .10, .612), (-.55, s * .10, .636), .005, n=8)
    bar([(-.505, -.130, .490), (-.505, .130, .490)], .006, "alloy")
    # suspension: wishbones, uprights, drive and track rods, coil-overs with reservoirs; wheels
    for x in (-.50, .50):
        for s in (-1, 1):
            hub = Vector((x, s * .335, .135))
            for zz, k in ((.170, -.040), (.255, .055)):
                b = Vector((hub.x, s * .305, hub.z + k))
                for e in (-.090, .090):
                    a = Vector((x + e, s * .135, zz))
                    tube("gloss_r", [a, a.lerp(b, .5), b], [.0085, .0095, .0085], 10), rose(a, .0125), cyl("#dark", a - Vector((.014, 0, 0)), a + Vector((.014, 0, 0)), .006, n=8)
                a, c = Vector((x - .045, s * .218, (zz + b.z) / 2)), Vector((x + .045, s * .218, (zz + b.z) / 2))
                tube("gloss_r", [a, c], .006, 8), rose(b, .014)
            box("alloy", hub.x - .022, hub.x + .022, s * .318 - .014, s * .318 + .014, hub.z - .055, hub.z + .070, .005)
            cyl("#dark", (x, s * .10, .195), (x, s * .13, .190), .020, .015, 14), cyl("alloy", (x, s * .12, .19), (x, s * .34, .135), .008, n=12)
            for t in range(4):  # rubber boot
                p = Vector((x, s * .13, .190)).lerp(Vector((x, s * .34, .135)), .02 + .05 * t)
                q = Vector((x, s * .13, .190)).lerp(Vector((x, s * .34, .135)), .05 + .05 * t)
                cyl("#black", p, q, .021 - .003 * t, .017 - .003 * t, 14)
            cyl("chrome", (x + .06, s * .12, .22), (x + .045, s * .318, .165), .0055, n=8), rose((x + .06, s * .12, .22), .009), rose((x + .045, s * .318, .165), .009)
            p, q = Vector((x - .01, s * .262, .175)), Vector((x + (.04 if x > 0 else -.02), s * .155, .405 if x < 0 else .345))
            shock(p, q, "gloss_r", .027)
            d = (q - p).normalized()
            o = p.lerp(q, .78) + Vector((-.045, 0, 0))
            cyl("alloy", o - d * .045, o + d * .045, .0125, n=16), cyl("#dark", o + d * .045, o + d * .050, .0130, n=16), tube("#black", bend([tuple(o + d * .05), tuple(o + d * .075 + Vector((.01, 0, 0))), tuple(q + Vector((-.012, 0, .012)))], .015, 3), .0035, 6)
            tube("#black", bend([(x - .02, s * .14, .21), (x - .03, s * .22, .245), (x - .02, s * .30, .20), (x - .010, s * .345, .165)], .03, 3), .0032, 6), box("gloss_r", x - .050, x - .022, s * .352 - .012, s * .352 + .012, .120, .165, .004)
            with at(M=Matrix.Translation((x, s * .385, .135)) @ Matrix.Rotation(-s * math.pi / 2, 4, "X")):
                offroad()
