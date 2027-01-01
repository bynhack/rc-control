"""The things that hold a building together: joints, hangers, sockets, signs, closers, the street outside. Called by shop.py."""
import math
import random

from kit import *
from plan import *
import furniture as fu
import shop

mat("facade_a", (0.0125, 0.0140, 0.0175), glow=1), mat("facade_b", (0.0190, 0.0185, 0.0195), glow=1), mat("facade_c", (0.0065, 0.0075, 0.0100), glow=1), mat("facade_d", (0.0270, 0.0235, 0.0215), glow=1)
mat("dim", (0.0125, 0.0145, 0.0180), glow=1), mat("rooms", (1, 1, 1), rough=.5, glow=.75, tex="rooms.jpg"), mat("exit", (0.010, 0.42, 0.14), glow=1.1)
Q = random.Random(12)
ZX = [("mod", 0.0, 4.0), ("race", 4.0, 12.0), ("sale", 12.0, 20.0), ("drift", 20.0, 28.0), ("arena", 28.0, 48.0)]


def here(x, kind, **k):
    """Fine parts are kept room by room, so that each takes the light and the reflections of its own room."""
    z = next((n for n, a, b in ZX if x < b), "arena")
    part(f"fit_{kind}_{z}", lm=None, **k)


def socket(n=1):
    """Facing -y, back at y = 0."""
    for i in range(n):
        x = .088 * (i - (n - 1) / 2)
        box("#white", x - .043, x + .043, -.009, 0, -.043, .043, .003), box("#cream", x - .031, x + .031, -.0104, -.009, -.031, .031, .001)
        for a, b, t in ((0, .014, 0), (-.010, .004, 1), (.010, .004, -1), (-.007, -.016, 0), (.007, -.016, 0)):
            box("#black", x + a - (.0012 if a or b < 0 else .0012), x + a + .0012, -.0108, -.0104, b - .004, b + .004)


def screw(x, y, z, r=.006, m="steel"):
    cyl(m, (x, y, z), (x, y - .002, z), r, n=8)


def screens():
    """Wall screens: thin panel on a bracket, bezel, lip with a lamp, cables in a duct, sound bar with a cloth front."""
    for z, xs in TVS.items():
        for x, show in zip(xs, ("tv_rank_", "tv_")):  # left: the ranking, right: the picture from a car
            w, h = TV
            y, zc = D - 0.115, 1.95
            part("tv", lm=None)
            quad(show + z, (x - w / 2, y - .0065, zc - h / 2), (x + w / 2, y - .0065, zc - h / 2), (x + w / 2, y - .0065, zc + h / 2), (x - w / 2, y - .0065, zc + h / 2))
            box("black", x - w / 2 - .004, x + w / 2 + .004, y - .006, y + .012, zc - h / 2 - .004, zc + h / 2 + .004)
            for a, b, c, d in ((-w / 2 - .011, -w / 2, -h / 2 - .011, h / 2 + .011), (w / 2, w / 2 + .011, -h / 2 - .011, h / 2 + .011), (-w / 2, w / 2, h / 2, h / 2 + .011), (-w / 2, w / 2, -h / 2 - .022, -h / 2)):
                box("alloy" if d < 0 else "black", x + a, x + b, y - .010, y + .014, zc + c, zc + d, .002)
            box("black", x - .62, x + .62, y + .012, y + .040, zc - .60, zc + .10, .008)  # electronics behind the glass
            for k in range(14):
                box("#black", x - .56 + .08 * k, x - .52 + .08 * k, y + .018, y + .030, zc - .604, zc - .600)
            box("#dark", x - .035, x + .035, y - .0108, y - .010, zc - h / 2 - .016, zc - h / 2 - .007), box("ledred", x + w / 2 - .10, x + w / 2 - .094, y - .0106, y - .010, zc - h / 2 - .014, zc - h / 2 - .008)
            for s in (-1, 1):  # bracket arms and wall rail
                box("steel", x + s * .30 - .02, x + s * .30 + .02, y + .036, D - .052, zc - .24, zc + .24, .002)
            box("steel", x - .42, x + .42, D - .060, D - .051, zc + .12, zc + .18, .001), box("steel", x - .42, x + .42, D - .060, D - .051, zc - .18, zc - .12, .001)
            box("ice", x - w / 2 + .05, x + w / 2 - .05, y + .013, y + .019, zc - h / 2 + .02, zc - h / 2 + .03)
            zb = zc - h / 2 - .17
            prism_ = [(x - .60, zb), (x + .60, zb)]
            box("#black", prism_[0][0], prism_[1][0], y - .030, y + .050, zb, zb + .068, .012)
            for k in range(56):  # cloth of the sound bar as fine ribs
                a = x - .575 + 1.15 * k / 56
                box("#dark", a, a + .013, y - .0325, y - .030, zb + .008, zb + .060)
            for s in (-1, 1):
                box("alloy", x + s * .606 - .006, x + s * .606 + .006, y - .031, y + .051, zb - .001, zb + .069, .004), box("steel", x + s * .4 - .015, x + s * .4 + .015, y + .050, D - .052, zb + .01, zb + .05)
            box("ledgreen", x - .003, x + .003, y - .0332, y - .0325, zb + .030, zb + .036)
            box("black", x - .03, x + .03, D - .072, D - .050, .36, zb, .003)  # duct down to the sockets
            for q in (.55, .95):
                box("#dark", x - .032, x + .032, D - .0735, D - .072, q, q + .012)
            with at(x, D - .050, .30):
                socket(3)
        x = xs[0] - 1.58
        with at(x, D - .050, 1.35):  # thermostat and switches at the end of the panels
            box("#white", -.055, .055, -.016, 0, -.055, .055, .004), box("screen", -.034, .034, -.0168, -.016, -.010, .038), box("#cream", -.012, .012, -.018, -.016, -.040, -.026, .001)
        with at(x, D - .050, 1.18):
            box("#white", -.043, .043, -.009, 0, -.043, .043, .003)
            for k in (-1, 0, 1):
                box("#cream", .024 * k - .011, .024 * k + .011, -.0125, -.009, -.032, .032, .002)


def wallpanels():
    """Dark panels with open joints, a top rail and bolts."""
    part("wallpanels", lm="walls")
    for a, b, h in ((0.3, 3.7, 3.0), (4.4, 11.6, 3.0), (12.35, 19.65, 3.3), (20.4, 27.6, 3.0)):
        n = round((b - a) / 1.2)
        box("#black", a, b, D - .034, D, .0, h - .02)
        for k in range(n):
            x0, x1 = a + (b - a) * k / n + .004, a + (b - a) * (k + 1) / n - .004
            box("panel", x0, x1, D - .050, D - .032, .105, h - .028, .0025)
        box("panel", a, b, D - .056, D, 0, .100, .003), box("black", a, b, D - .058, D, h - .022, h, .003)
        here((a + b) / 2, "panels")
        for k in range(n):
            x0, x1 = a + (b - a) * k / n + .004, a + (b - a) * (k + 1) / n - .004
            for x in (x0 + .05, x1 - .05):
                for z in (.17, h * .5, h - .09):
                    screw(x, D - .050, z, .007)
        part("wallpanels")
    for k in range(int(7.3 / 0.1)):  # slats behind the shop's name
        x = 12.4 + k * 0.1
        box("black", x, x + 0.05, D - 0.085, D - 0.05, 2.35, 3.272, .004)


def columns(lines):
    """Steel angles on the free corners, tie holes and pour lines of the shuttering."""
    for x, ys in lines:
        for y in ys:
            here(x + (.3 if x < 28 else -.3), "col")
            c = COL / 2
            for sx in (-1, 1):
                for sy in (-1, 1):
                    X, Y = x + sx * c, y + sy * c
                    if not (.02 < X < W - .02 and -.3 < Y < D - .02) or (y == 0 and sy < 0):
                        continue
                    for _ in (0,):
                        box("#heather", X - (.045 if sx > 0 else .003), X + (.003 if sx > 0 else .045), Y - (.003 if sy < 0 else 0), Y + (.003 if sy > 0 else 0), .0, 1.15, .0008)
                        box("#heather", X - (.003 if sx < 0 else 0), X + (.003 if sx > 0 else 0), Y - (.045 if sy > 0 else .003), Y + (.003 if sy > 0 else .045), .0, 1.15, .0008)
                        for z in (.12, .60, 1.05):
                            cyl("steel", (X - sx * .024, Y + sy * .003, z), (X - sx * .024, Y + sy * .0052, z), .006, n=8), cyl("steel", (X + sx * .003, Y - sy * .024, z), (X + sx * .0052, Y - sy * .024, z), .006, n=8)
            for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                fx, fy = x + nx * c, y + ny * c
                if not (.02 < fx < W - .02 and .1 < fy < D - .02):
                    continue
                for z in (.45, 1.55, 2.65, 3.55):
                    for o in (-.11, .11):
                        p = (fx + ny * o, fy + nx * o, z)
                        cyl("#dark", p, (p[0] + nx * .0008, p[1] + ny * .0008, z), .0115, n=12), cyl("concrete", (p[0] + nx * .0002, p[1] + ny * .0002, z), (p[0] + nx * .0014, p[1] + ny * .0014, z), .0085, n=10)
                for z in (1.28, 2.56):
                    a, b = Vector((fx + ny * c * .99, fy + nx * c * .99, z)), Vector((fx - ny * c * .99, fy - nx * c * .99, z))
                    q = [(a.x + nx * .0008, a.y + ny * .0008, z), (b.x + nx * .0008, b.y + ny * .0008, z), (b.x + nx * .0008, b.y + ny * .0008, z + .0035), (a.x + nx * .0008, a.y + ny * .0008, z + .0035)]
                    put("#grey", q, [(0, 1, 2, 3) if (nx or -ny) * 1 < 0 and nx or ny > 0 else (3, 2, 1, 0)])


def ducts():
    """Flanges with bolts, hangers, outlets with blades; clamps on the pipes."""
    for y, r in ((5.4, .19), (1.1, .15)):
        z = 3.55
        for k in range(48):
            x = .515 + k
            here(x, "duct", show="roof")
            if k % 2 == 0:
                for j in range(12):
                    a = math.tau * (j + .5) / 12
                    p = (y + (r + .006) * math.cos(a), z + (r + .006) * math.sin(a))
                    cyl("steel", (x - .021, *p), (x + .021, *p), .0045, n=6)
            if k % 3 == 1:  # strap and two rods up to the slab
                x += .5
                tube("galv", [(x, y + (r + .003) * math.cos(a), z + (r + .003) * math.sin(a)) for a in np.linspace(0, math.tau, 25)[:-1]], .0035, 4, True)
                for s in (-1, 1):
                    box("galv", x - .015, x + .015, y + s * (r + .018) - .018, y + s * (r + .018) + .018, z - .003, z + .003), cyl("steel", (x, y + s * (r + .022), z - .02), (x, y + s * (r + .022), CEIL), .004, n=6), box("galv", x - .02, x + .02, y + s * (r + .022) - .02, y + s * (r + .022) + .02, CEIL - .006, CEIL)
        for k in range(16):  # outlets: a frame, blades, a neck
            x = 1.8 + 3 * k
            here(x, "duct")
            zb = z - r - .050
            for a, b, c, d in ((-.215, .215, -.105, -.088), (-.215, .215, .088, .105), (-.215, -.198, -.105, .105), (.198, .215, -.105, .105)):
                box("black", x + a, x + b, y + c, y + d, zb - .006, zb + .010, .002)
            for j in range(7):
                with at(M=Matrix.Translation((x, y - .072 + .024 * j, zb)) @ Matrix.Rotation(.7, 4, "X")):
                    box("alloy", -.198, .198, -.010, .010, -.0008, .0008)
    for y, z, r in ((3.4, 3.62, .03), (3.5, 3.62, .03)):  # fire main: grooved couplings, clevis hangers
        for k in range(15):
            x = 1.6 + 3.2 * k
            here(x, "duct")
            cyl("#red", (x - .028, y, z), (x + .028, y, z), r + .009, n=14), box("#red", x - .016, x + .016, y - r - .026, y + r + .026, z - .010, z + .010, .002)
            for s in (-1, 1):
                cyl("steel", (x - .022, y + s * (r + .018), z), (x + .022, y + s * (r + .018), z), .005, n=6)
            cyl("steel", (x + .4, y, z + r), (x + .4, y, CEIL), .004, n=6), tube("galv", [(x + .4, y + (r + .003) * math.cos(a), z + (r + .003) * math.sin(a)) for a in np.linspace(0, math.tau, 15)[:-1]], .003, 4, True)
    for x0, x1, y in ((0.6, 3.6, 4.2), (4.6, 11.4, 4.0), (12.7, 19.3, 5.4), (12.7, 19.3, 2.6), (20.6, 27.4, 4.0), (28.8, 47.4, 6.9), (28.8, 47.4, 4.2), (28.8, 47.4, 1.4)):
        n = max(1, round((x1 - x0) / 3.2))
        for k in range(n):  # line lamps: end caps, cable grips, canopies, the feed
            a, b = x0 + (x1 - x0) * k / n + .25, x0 + (x1 - x0) * (k + 1) / n - .25
            here((a + b) / 2, "duct")
            for x in (a, b):
                box("alloy", x - .003, x + .003, y - .036, y + .036, 3.059, 3.121, .002)
            for x in (a + .3, b - .3):
                cyl("steel", (x, y, 3.12), (x, y, 3.142), .007, .004, 8), cyl("black", (x, y, CEIL - .02), (x, y, CEIL), .030, n=16)
            tube("#black", bend([(a + .34, y, 3.12), (a + .34, y, 3.17), (a + .305, y, 3.22), (a + .305, y, 4.15)], .03, 3), .0028, 5)


def wall_things():
    """Sockets, exit signs, call points, cameras, a hydrant cabinet, the main board."""
    for x in (29.6, 32.6, 34.9, 37.2, 39.6, 42.0, 44.4, 46.9):
        here(x, "wall")
        with at(x, D, .30):
            socket(2)
    for x in (30.2, 43.2):  # call point and sounder
        here(x, "wall")
        with at(x, D, 1.45):
            box("#red", -.045, .045, -.035, 0, -.045, .045, .005), box("#white", -.028, .028, -.0362, -.035, -.020, .020, .001), cyl("#black", (0, -.0362, 0), (0, -.038, 0), .009, n=14)
        with at(x, D, 2.35):
            box("#red", -.06, .06, -.05, 0, -.06, .06, .010), cyl("gloss_r", (0, -.05, 0), (0, -.075, 0), .030, .022, 18)
        cyl("galv", (x, D - .012, 1.50), (x, D - .012, 3.36), .010, n=8)
        for z in (1.62, 2.10, 2.60, 3.10):
            box("galv", x - .022, x + .022, D - .024, D, z, z + .014, .002)
    x = 40.75
    here(x, "wall")
    with at(x, D, .15):  # hydrant cabinet
        for a, b, c, d in ((-.38, .38, 0, .03), (-.38, .38, .97, 1.0), (-.38, -.35, .03, .97), (.35, .38, .03, .97)):
            box("gloss_r", a, b, -.17, 0, c, d, .004)
        box("#dark", -.35, .35, -.02, 0, .03, .97)
        for a, b, c, d in ((-.345, .345, .035, .10), (-.345, .345, .87, .965), (-.345, -.28, .10, .87), (.28, .345, .10, .87)):
            box("gloss_r", a, b, -.175, -.160, c, d, .003)
        box("clear", -.28, .28, -.168, -.164, .10, .87)
        for k in range(6):  # hose on its reel
            tube("#cream", [(.17 * (1 - k * .11) * math.cos(a), -.085 + .008 * math.sin(3 * a + k), .56 + .17 * (1 - k * .11) * math.sin(a)) for a in np.linspace(0, math.tau, 23)[:-1]], .013, 6, True)
        cyl("steel", (0, -.03, .56), (0, -.15, .56), .022, n=14), cyl("gloss_r", (-.22, -.09, .24), (.05, -.09, .24), .018, .030, 14), cyl("steel", (.20, -.02, .22), (.20, -.10, .22), .032, n=14), cyl("#red", (.20, -.10, .22), (.20, -.115, .22), .045, n=18)
        box("chrome", .295, .325, -.190, -.175, .46, .56, .004)
        text("#white", "消火栓", (0, -.1758, .917), .070, "cn", "S", .001)
        text("#white", "火警 119", (0, -.1758, .068), .038, "cn", "S", .001)
    for x in DOORS:  # exit sign, emergency lamp, camera over each entrance
        here(x, "front", show="front")
        box("alloy", x - .19, x + .19, .10, .125, 2.72, 2.88, .003), box("exit", x - .18, x + .18, .125, .1262, 2.73, 2.87)
        text("sign", "安全出口", (x + .045, .1268, 2.80), .070, "cn", "N", .001)
        man = [(0, .040, .012), (-.004, .012, .015), (.012, -.012, .010), (.020, -.036, .008), (-.016, -.016, .010), (-.030, -.030, .008), (.018, .014, .007), (-.020, .016, .007)]
        for a, b, r in man:
            cyl("sign", (x - .125 - a, .1262, 2.80 + b), (x - .125 - a, .1272, 2.80 + b), r, n=10)
        for s in (-1, 1):
            cyl("steel", (x + s * .15, .112, 2.88), (x + s * .15, .112, 3.3), .003, n=6)
        X = x + 1.35
        box("#white", X - .13, X + .13, .055, .110, 2.62, 2.74, .008)
        for s in (-1, 1):
            cyl("#white", (X + s * .075, .10, 2.79), (X + s * .075, .150, 2.775), .036, .042, 16), cyl("gloss_w", (X + s * .075, .150, 2.775), (X + s * .075, .153, 2.774), .036, n=16)
    for x, y in ((3.6, 3.4), (4.5, 6.9), (11.5, 1.0), (12.5, 4.6), (19.5, 4.6), (20.5, 6.9), (27.5, 1.0), (28.5, 5.6), (35.6, 5.6), (47.4, 4.0)):
        here(x, "cam", show="roof")  # cameras and radio boxes hang from the slab
        cyl("#white", (x, y, CEIL - .035), (x, y, CEIL), .062, n=22), cyl("#white", (x, y, 3.62), (x, y, CEIL), .014, n=10), cyl("#white", (x, y, 3.59), (x, y, 3.63), .058, .050, 22)
        lathe("visor", [(0, 3.535), (.018, 3.538), (.034, 3.549), (.045, 3.566), (.049, 3.590), (0, 3.590)], (x, y, 0), 20)
    for x, y in ((8.2, 5.95), (16.0, 4.0), (24.1, 5.95), (33.0, 3.0), (43.0, 3.0)):
        here(x, "cam", show="roof")
        prism("#white", rrect(x, y, .21, .21, .035, 5), 3.60, 3.636), cyl("#white", (x, y, 3.636), (x, y, CEIL), .010, n=8), box("ledgreen", x - .004, x + .004, y - .004, y + .004, 3.5992, 3.600)
        X = x + 1.1  # round loudspeaker
        cyl("black", (X, y, 3.40), (X, y, 3.56), .095, .060, 26), fu.ring("alloy", (X, y, 3.400), .094, .004, 26, 5), cyl("#dark", (X, y, 3.398), (X, y, 3.400), .088, n=26), cyl("black", (X, y, 3.56), (X, y, CEIL), .006, n=6)
    x = 0.0  # main board and a clock in the workshop
    here(1, "wall")
    with at(0.0, 1.05, 1.45, 90):
        box("panel", -.27, .27, -.075, 0, -.36, .36, .006), box("panel", -.255, .255, -.084, -.075, -.345, .345, .003), box("alloy", .215, .235, -.096, -.084, -.05, .05, .003)
        put("#yellow", [(-.035, -.0846, .20), (.035, -.0846, .20), (0, -.0846, .26)], [(0, 1, 2)]), box("#black", -.003, .003, -.0850, -.0846, .212, .240)
        text("#white", "配电箱", (0, -.0846, .15), .040, "cn", "S", .001)
        for s in (-.18, -.09, 0):
            cyl("galv", (s, -.035, .36), (s, -.035, 2.6), .013, n=8)
    with at(0.0, 4.08, 2.78, 90):
        cyl("black", (0, 0, 0), (0, -.035, 0), .17, n=36), cyl("#white", (0, -.035, 0), (0, -.0355, 0), .155, n=36)
        for k in range(12):
            a = math.tau * k / 12
            with at(M=Matrix.Translation((.135 * math.sin(a), -.036, .135 * math.cos(a))) @ Matrix.Rotation(a, 4, "Y")):
                box("#black", -.003, .003, -.0004, .0004, -.012, .012)
        for a, l, w in ((.30, .085, .005), (2.05, .125, .0035)):
            with at(M=Matrix.Translation((0, -.0372, 0)) @ Matrix.Rotation(a, 4, "Y")):
                box("#black", -w, w, -.0005, .0005, -.015, l)
        cyl("#red", (0, -.0372, 0), (0, -.0395, 0), .007, n=12)


def shopfront():
    """Sills, glazing beads, closers, locks, the dotted band that stops people walking into the glass."""
    for x0, x1 in ((0, 4), (4, 12), (12, 20), (20, 28), (28, 48)):
        a, b = x0 + COL / 2, x1 - COL / 2
        door = next((d for d in DOORS if a < d < b), None)
        for p, q in ([(a, b)] if door is None else [(a, door - DOOR_W / 2 - .05), (door + DOOR_W / 2 + .05, b)]):
            here((p + q) / 2, "sill")
            box("alloy", p, q, -.075, -.030, .000, .012, .002), box("alloy", p, q, .030, .058, .000, .010, .002)
            n = max(1, round((q - p) / 1.25))
            for k in range(n):
                u, v = p + (q - p) * k / n + .025, p + (q - p) * (k + 1) / n - .025
                for z0, z1, sh in ((.05, CUT - .05, None), (CUT, DOOR_H + .01, "front"), (DOOR_H + .06, 3.25, "front")):
                    here((u + v) / 2, "bead" + (sh or ""), **({"show": sh} if sh else {}))
                    for s in (-1, 1):  # rubber beads round every pane
                        for c, d, e, f in ((u, u + .007, z0, z1), (v - .007, v, z0, z1), (u, v, z0, z0 + .007), (u, v, z1 - .007, z1)):
                            box("#black", c, d, s * .012 - .004, s * .012 + .004, e, f)
    for door in DOORS:
        here(door, "door", show="doors")
        for s in (-1, 1):
            with at(door + s * (DOOR_W / 2 - .02), 0, .02, turn=(-22 if s > 0 else 180 + 22)):
                w = DOOR_W / 2 - .03
                q = 1 if s > 0 else -1
                box("alloy", -.34, -.06, q * .025, q * .070, DOOR_H - .115, DOOR_H - .060, .004), box("alloy", -.30, -.10, q * .070, q * .078, DOOR_H - .055, DOOR_H - .040, .002)  # closer
                for z in (.12, DOOR_H - .20, 1.2):
                    cyl("steel", (.004, 0, z), (.004, 0, z + .10), .010, n=10)
                for t in (-1, 1):
                    cyl("steel", (-w + .025, t * .025, .98), (-w + .025, t * .031, .98), .016, n=16), box("#black", -w + .0235, -w + .0265, t * .031 - .0004, t * .031 + .0004, .974, .986)
                    box("alloy", -w + .05, -.05, t * .025 - .001, t * .025 + .001, .004, .078, .0005)
                    with at(-w + .30, t * .0035, 1.22, 0 if t < 0 else 180):
                        box("gloss_r", -.05, .05, -.0012, 0, -.05, .05), text("#white", "推" if t < 0 else "拉", (0, -.0014, 0), .066, "cn", "S", .0008)
        here(door, "hours", show="front")
        with at(door - DOOR_W / 2 - .62, -.004, 1.72):
            box("#white", -.17, .17, -.0012, 0, -.115, .115), text("#dark", "营业时间", (0, -.0016, .062), .052, "cn", "S", .0006), text("#red", "10:00 – 22:00", (0, -.0016, -.012), .047, "en", "S", .0006), text("#grey", "FPV RACING", (0, -.0016, -.075), .028, "en", "S", .0006)


def frames():
    """Feet, bolts and corner brackets of the partitions."""
    for x in (4, 12, 20, 28):
        for y0, y1 in shop.between(.25, GAP[0]) + shop.between(GAP[1], D):
            here(x + .1, "frame")
            for y, s in ((y0 + .025, 1), (y1 - .025, -1)):
                box("black", x - .060, x + .060, y - .045, y + .045, 0, .008, .001)
                for a in (-.043, .043):
                    cyl("steel", (x + a, y + s * .010, .008), (x + a, y + s * .010, .018), .0085, n=6, soft=False), cyl("steel", (x + a, y + s * .010, .018), (x + a, y + s * .010, .026), .0045, n=8)
                for z, t in ((.05, 1), (1.05, 1), (1.0, -1), (2.70, -1)):  # gussets
                    for e in (-.004, .001):
                        V = [(x + e, y + s * .025, z), (x + e, y + s * .085, z), (x + e, y + s * .025, z + t * .060)]
                        put("black", V, [(0, 1, 2), (2, 1, 0)])
            m = max(1, int((y1 - y0) / .30))
            for k in range(m + 1):  # clips that hold the mesh
                y = y0 + .08 + (y1 - y0 - .16) * k / m
                for z in (.055, 1.055, .985, 2.685):
                    box("steel", x - .008, x + .008, y - .010, y + .010, z, z + .010, .001)


def ground():
    """Cut joints of the slab, floor boxes and cable covers by the tables."""
    for x in (6.0, 10.0, 14.0, 18.0, 22.0, 26.0, 32.0, 36.0, 40.0, 44.0):
        here(x, "ground")
        box("#black", x - .002, x + .002, 0, D - .06, .0002, .0011)
    for k, (n, a, b) in enumerate(ZX):
        here((a + b) / 2, "ground")
        box("#black", a, b, 3.998, 4.002, .0002, .0011)
    for x, y in ((SMALL["race"][0], 7.45), (SMALL["drift"][0], 7.45), (BIG[0] + 2.2, 6.85), (BIG[0] - 2.2, 6.85)):
        here(x, "ground")
        prism("steel", rrect(x, y, .24, .24, .012, 3), 0, .004), prism("#dark", rrect(x, y, .17, .17, .008, 3), .004, .0045), box("steel", x - .03, x + .03, y - .10, y - .088, .004, .0065, .001)
        for a in (-.105, .105):
            for c in (-.105, .105):
                cyl("chrome", (x + a, y + c, .004), (x + a, y + c, .0052), .007, n=8)
        e = SMALL_W / 2 + SMALL["race"][1] if y > 7 else BIG[1] + BIG_W / 2
        V = [(x + a, c, z) for c in (e - .05, y - .115) for a, z in ((-.045, .0), (-.022, .013), (.022, .013), (.045, .0))]
        put("rubber", V, [(0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (0, 1, 2, 3), (7, 6, 5, 4)][0:3] + [(3, 2, 1, 0), (4, 5, 6, 7)])


def pod_bits():
    """Back of the screen, wiring, power strip, headset: added to the user's own rig without changing it."""
    y = .6065
    for r in range(2):
        for k in range(22):
            box("#black", -.27 + .025 * k, -.255 + .025 * k, y - .002, y + .0004, 1.135 - .028 * r, 1.150 - .028 * r)
    box("#dark", -.075, .075, y, y + .006, .925, 1.075, .002)
    for a in (-.05, .05):
        for b in (.95, 1.05):
            cyl("steel", (a, y + .006, b), (a, y + .010, b), .007, n=8)
    box("#cream", .16, .27, y, y + .0006, .90, .955)
    for k in range(4):
        box("#dark", .168, .255 - .012 * (k % 3), y + .0006, y + .0009, .910 + .010 * k, .914 + .010 * k)
    for k, (a, m) in enumerate(((-.16, "#black"), (-.13, "#black"), (-.19, "#dark"))):  # picture, power and data cable, tied to the hoop
        box("#dark", a - .009, a + .009, y - .001, y + .016, .822, .840, .002)
        tube(m, bend([(a, y + .016, .831), (a, y + .045, .826), (a - .03, y + .050, .70 - .02 * k), (-.262, .735 + .010 * k, .56), (-.285, .700 + .009 * k, .30), (-.300, .72, .06), (-.33, .74 + .02 * k, .014), (-.44, .76 + .03 * k, .012)], .04, 4), .0042, 6)
    for p in ((-.267, .737, .56), (-.286, .706, .32)):
        box("#black", p[0] - .020, p[0] + .020, p[1] - .018, p[1] + .018, p[2] - .004, p[2] + .004, .003)
    with at(-.47, .84, .007, 90):  # power strip
        box("#white", -.17, .17, -.030, .030, 0, .034, .006), box("#red", -.155, -.130, -.010, .010, .034, .038, .002)
        for k in range(4):
            cyl("#cream", (-.085 + .068 * k, 0, .034), (-.085 + .068 * k, 0, .0348), .024, n=18)
            for s in (-1, 1):
                box("#black", -.085 + .068 * k + s * .008 - .0014, -.085 + .068 * k + s * .008 + .0014, -.005, .005, .0348, .0352)
        for k in (0, 2):
            box("#black", -.103 + .068 * k, -.067 + .068 * k, -.017, .017, .0345, .062, .005)
    tube("#white", bend([(-.47, 1.01, .020), (-.47, 1.08, .010), (-.55, 1.10, .010)], .03, 3), .0042, 6)
    box("#dark", .36, .43, .80, .94, .007, .042, .006), tube("#black", bend([(.395, .80, .025), (.395, .74, .012), (.30, .72, .012), (.284, .70, .30), (.265, .735, .60), (.06, .36, .68)], .04, 3), .0038, 6)
    # headset on a hook at the hoop
    c = Vector((.318, .690, .905))
    tube("steel", [(.268, .705, 1.02), (.300, .700, 1.025), (.335, .694, 1.018), (.345, .692, 1.032)], .0045, 6)
    tube("#black", [(c.x, c.y + .070 * math.cos(a), c.z + .020 + .088 * math.sin(a)) for a in np.linspace(-.15, math.pi + .15, 15)], .0085, 7), tube("#red", [(c.x, c.y + .060 * math.cos(a), c.z + .017 + .080 * math.sin(a)) for a in np.linspace(.5, math.pi - .5, 9)], .0060, 6)
    for s in (-1, 1):
        cyl("#dark", (c.x, c.y + s * .040, c.z), (c.x, c.y + s * .066, c.z + .002), .034, .036, 18), cyl("#black", (c.x, c.y + s * .066, c.z + .002), (c.x, c.y + s * .076, c.z + .002), .034, .026, 18), cyl("#red", (c.x, c.y + s * .076, c.z + .002), (c.x, c.y + s * .078, c.z + .002), .014, n=14)
    tube("#black", [(c.x, c.y - .060, c.z - .02), (c.x + .018, c.y - .075, c.z - .055), (c.x + .025, c.y - .055, c.z - .085)], .0028, 5), ball("#black", (c.x + .025, c.y - .055, c.z - .087), .0065, 6)


def table_bits(name, L, W, r):
    """Round one sand table, with its middle at the origin: cover strips, screws, feet, plug, control box with the stop button."""
    part(name + "_bits", lm=None)
    nx, ny = (6 if L < 8 else 10), (4 if W < 4.5 else 5)
    a0, b0 = L / 2 + .030, W / 2 + .030
    for s in (-1, 1):
        for k in range(nx + 1):
            x = (L - 2 * r - .5) * (k / nx - .5)
            y = s * b0
            box("black", x - .016, x + .016, min(y, y + s * .004), max(y, y + s * .004), -.335, .012, .001)
            for z in (-.30, -.16, -.02):
                cyl("steel", (x, y + s * .004, z), (x, y + s * .0062, z), .0055, n=8)
        for k in range(ny + 1):
            y = (W - 2 * r - .5) * (k / ny - .5)
            x = s * a0
            box("black", min(x, x + s * .004), max(x, x + s * .004), y - .016, y + .016, -.335, .012, .001)
            for z in (-.30, -.16, -.02):
                cyl("steel", (x + s * .004, y, z), (x + s * .0062, y, z), .0055, n=8)
    o = rrect(0, 0, L + .068, W + .068, r + .034, 10)
    tube("alloy", [(x, y, .0165) for x, y in o], .0045, 6, True)
    with at(L / 2 - .75, -W / 2 - .031, -.150):  # race control
        box("panel", -.15, .15, -.050, 0, -.080, .080, .006), box("alloy", -.142, .142, -.0515, -.050, -.072, .072, .001)
        cyl("#yellow", (.090, -.0515, .012), (.090, -.058, .012), .034, n=24), cyl("#black", (.090, -.058, .012), (.090, -.072, .012), .016, n=16), cyl("gloss_r", (.090, -.072, .012), (.090, -.088, .012), .026, .023, 24)
        text("#dark", "急停", (.090, -.0518, -.045), .024, "cn", "S", .0005)
        for k, m in enumerate(("#red", "#yellow", "ledgreen")):
            cyl("chrome", (-.105 + .052 * k, -.0515, .030), (-.105 + .052 * k, -.055, .030), .0145, n=18), cyl(m, (-.105 + .052 * k, -.055, .030), (-.105 + .052 * k, -.0600, .030), .0110, .0095, 16)
        text("#dark", "准备  停止  发车", (-.053, -.0518, .000), .017, "cn", "S", .0005), box("screen", -.115, .010, -.0520, -.0515, -.055, -.018)
    for x in (-L / 4, L / 4):  # sockets and a grille on the long side
        with at(x, -W / 2 - .031, -.200):
            socket(2)
        for k in range(7):
            box("#black", x + .30, x + .52, -W / 2 - .0325, -W / 2 - .031, -.262 + .016 * k, -.254 + .016 * k)


def room(k, x0, x1, y, z0, z1):
    """One lit window from tex/rooms.jpg, looking north: 0-7 flats, 8-11 shops."""
    u0, u1, v0, v1 = (k / 8, (k + 1) / 8, .5, 1) if k < 8 else ((k - 8) / 4, (k - 7) / 4, 0, .5)
    quad("rooms", (x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1), ((u0 + .002, v0 + .004), (u1 - .002, v0 + .004), (u1 - .002, v1 - .004), (u0 + .002, v1 - .004)))


def street():
    """Pavement, kerb, road, lamps and the house fronts across the street; seen only through the windows and from outside."""
    part("out_ground", lm=None, show="front")
    z = -.150
    for y0, y1, h in ((-3.35, -3.20, .0), (-10.4, -10.25, .0)):  # kerb stones
        for k in range(45):
            x = -12 + 1.6 * k
            box("concrete", x, x + 1.592, y0, y1, z - .001, z + .012, .003)
    for x in np.arange(-11, 60, 1.2):  # joints of the paving
        box("#dark", x - .004, x + .004, -3.2, -.16, z, z + .0012)
    for y in (-.75, -1.35, -1.95, -2.55, -3.15):
        box("#dark", -12, 60, y - .004, y + .004, z, z + .0012)
    for k in range(18):
        x = -10 + 4 * k
        box("line", x, x + 2.0, -6.88, -6.76, z, z + .002)
    for y in (-3.55, -10.05):
        box("line", -12, 60, y - .05, y + .05, z, z + .002)
    for x in (2.0, 26.0, 44.0):  # gullies
        box("#black", x, x + .5, -3.52, -3.36, z, z + .003)
        for k in range(9):
            box("steel", x + .02 + .055 * k, x + .045 + .055 * k, -3.51, -3.37, z + .003, z + .008)
    for k, x in enumerate((-3.0, 10.0, 22.0, 34.0, 46.0, 58.0)):
        for y, s in ((-3.0, -1), (-10.7, 1)):
            X = x + (6 if s > 0 else 0)
            lathe("panel", [(.11, z), (.11, z + .30), (.07, z + .36), (.055, 1.2), (.045, 5.4), (0, 5.4)], (X, y, 0), 14)
            tube("panel", bend([(X, y, 5.2), (X, y, 5.75), (X, y + s * .5, 5.95), (X, y + s * 1.2, 5.98)], .3, 4), .035, 8)
            box("panel", X - .10, X + .10, min(y + s * 1.0, y + s * 1.65), max(y + s * 1.0, y + s * 1.65), 5.94, 6.02, .01), box("warm", X - .075, X + .075, min(y + s * 1.05, y + s * 1.6), max(y + s * 1.05, y + s * 1.6), 5.932, 5.94)
    for k in range(9):  # bollards along the kerb
        x = 1.0 + 5.8 * k
        lathe("panel", [(.055, z), (.055, .62), (.045, .66), (0, .665)], (x, -2.95, 0), 14), cyl("line", (x, -2.95, .50), (x, -2.95, .56), .0558, n=14, caps=False)
    part("out_houses", lm=None, show="front")
    x, i = -34.0, 0
    while x < 84:  # house fronts: set-back windows, ledges, balconies, coolers, roof edge, shop floor
        w, n = Q.choice((9.6, 11.2, 12.8, 14.4)), Q.randrange(4, 8)
        m, y = "facade_" + "abcd"[(i * 3 + Q.randrange(2)) % 4], -14.0 - Q.choice((0, 0, .6, 1.2))
        top = 4.2 + 3.1 * n
        box(m, x, x + w, y - 8, y, z, top), box("facade_c", x - .05, x + w + .05, y - .3, y + .18, top, top + .55), box("facade_b", x, x + w, y, y + .14, 3.95, 4.2)
        c = round(w / 1.6)
        for f in range(n):
            z0 = 4.2 + 3.1 * f + .85
            box("facade_c", x, x + w, y, y + .05, z0 - .92, z0 - .84)
            for k in range(c):
                u = x + w * (k + .5) / c
                t = Q.random()
                box("facade_c", u - .56, u + .56, y - .0, y + .03, z0 - .06, z0 + 1.56)
                if t < .34:
                    room(Q.randrange(8), u - .49, u + .49, y + .032, z0, z0 + 1.5)
                else:
                    box("dim", u - .49, u + .49, y + .030, y + .034, z0, z0 + 1.50)
                box("facade_c", u - .02, u + .02, y + .034, y + .06, z0, z0 + 1.5), box("facade_c", u - .49, u + .49, y + .034, y + .06, z0 + 1.02, z0 + 1.05), box("facade_b", u - .62, u + .62, y, y + .16, z0 - .12, z0 - .05)
                if Q.random() < .22:
                    box("facade_d", u + .60, u + .60 + .34, y, y + .30, z0 + .1, z0 + .62), box("facade_c", u + .63, u + .91, y + .30, y + .306, z0 + .14, z0 + .58)
        for k in range(max(2, round(w / 4))):  # shops at street level
            q = max(2, round(w / 4))
            a, b = x + w * k / q + .18, x + w * (k + 1) / q - .18
            t = Q.random()
            if t < .55:
                room(8 + Q.randrange(4), a, b, y + .03, .35, 2.75)
            else:
                box("dim", a, b, y + .02, y + .03, .35, 2.75)
            box("facade_c", a, b, y, y + .10, z, .35), box(Q.choice(("facade_c", "facade_d")), a - .05, b + .05, y, y + .22, 2.85, 3.55)
            if t < .55:
                box(Q.choice(("sign_a", "sign_b", "sign_c")), a + .35, b - .35, y + .22, y + .23, 3.06, 3.34)
            for e in np.linspace(a, b, 4):
                box("facade_c", e - .03, e + .03, y + .03, y + .07, .35, 2.75)
        x, i = x + w + Q.choice((0, 0, 0, 1.4)), i + 1


mat("sign_a", (0.80, 0.10, 0.05), glow=1.1), mat("sign_b", (0.12, 0.42, 0.62), glow=.9), mat("sign_c", (0.90, 0.66, 0.36), glow=1.1)
