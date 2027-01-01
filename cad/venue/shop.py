"""Everything in the shop but the sand tables: structure, pipes, furniture, pods."""
import math
import random

import cars
import furniture as fu
from kit import *
from plan import *

R = random.Random(3)

# ---- materials -------------------------------------------------------------------------------
mat("floor", (0.165, 0.160, 0.152), photo="floor", tile=2.6, macro=0.7, nk=0.6, rk=0.72)
mat("street", (0.085, 0.087, 0.09), photo="street", tile=2.4, macro=0.8)
mat("concrete", (0.36, 0.352, 0.338), photo="wall", tile=2.4, macro=0.5, nk=1.0)
mat("plaster", (0.16, 0.158, 0.154), photo="cast", tile=2.8, macro=0.4)
mat("panel", (0.045, 0.046, 0.049), photo="coat", tile=0.8, rk=1.1)
mat("black", (0.018, 0.0185, 0.020), metal=0.2, photo="coat", tile=0.6, rk=0.9)
mat("steel", (0.36, 0.365, 0.375), metal=1.0, photo="brushed", tile=0.4, nk=0.4)
mat("galv", (0.40, 0.41, 0.42), metal=0.9, photo="zinc", tile=0.7)
mat("redpipe", (0.40, 0.020, 0.013), photo="coat", tile=0.5, rk=0.8)
mat("mesh", (0.05, 0.052, 0.055), metal=0.6, rough=0.5, tex="mesh.png", tile=0.12, double=True)
mat("glass", (0.55, 0.62, 0.65), rough=0.03, alpha=0.10, double=True)
mat("blueglass", (0.05, 0.22, 0.45), rough=0.06, alpha=0.42, double=True)
mat("cap", (0.085, 0.082, 0.078), glow=1)
mat("line", (0.72, 0.72, 0.70), rough=0.7)
mat("lamp", (1.0, 0.80, 0.58), glow=14)
mat("warm", (1.0, 0.52, 0.17), glow=9)
mat("sign", (1.0, 0.97, 0.92), glow=5)
mat("ice", (0.55, 0.78, 1.0), glow=5)
mat("yellow", (0.80, 0.40, 0.014), photo="coat", tile=0.4, rk=0.8)
mat("orange", (0.78, 0.17, 0.013), photo="coat", tile=0.4, rk=0.8)
mat("green", (0.006, 0.085, 0.045), rough=0.75, nor="ph_coat_n.png", tile=0.3, nk=0.5, rk=1.4)
mat("wood", (0.42, 0.275, 0.155), photo="wood", tile=1.1, rk=0.9)
mat("rubber", (0.022, 0.022, 0.023), photo="rubber", tile=0.6)
mat("white", (0.72, 0.73, 0.74), rough=0.32)
mat("china", (0.80, 0.80, 0.78), rough=0.2)
mat("bottle", (0.35, 0.16, 0.05), rough=0.1)
mat("leaf", (0.045, 0.155, 0.025), rough=0.5, double=True)
mat("leaf2", (0.075, 0.22, 0.035), rough=0.5, double=True)
mat("soil", (0.045, 0.03, 0.02), rough=1)
mat("petal", (0.85, 0.80, 0.80), rough=0.6, double=True)
mat("tv_race", (1, 1, 1), rough=0.2, glow=1.5, tex="tv_race.jpg")
mat("tv_drift", (1, 1, 1), rough=0.2, glow=1.5, tex="tv_drift.jpg")
for _z in TVS:  # the race screen of the operations system, see board.py
    mat("tv_rank_" + _z, (1, 1, 1), rough=0.2, glow=1.5, tex=f"tv_rank_{_z}.jpg")
mat("peg", (0.10, 0.103, 0.108), rough=0.6, tex="peg.jpg", tile=0.12)
mat("carred", (0.60, 0.012, 0.010), rough=0.25)
mat("carblue", (0.012, 0.09, 0.42), rough=0.25)
mat("kraft", (0.40, 0.26, 0.14), rough=0.85, nor="ph_coat_n.png", tile=0.25, nk=0.4, rk=1.5)


def between(y0, y1, cols=COL_Y):
    """The clear stretches of y0..y1 between columns."""
    out, y = [], y0
    for c in cols:
        a, b = c - COL / 2, c + COL / 2
        if b <= y0 or a >= y1:
            continue
        if a > y:
            out.append((y, a))
        y = max(y, b)
    if y < y1:
        out.append((y, y1))
    return out


# ---- structure ----------------------------------------------------------------------------------
def structure():
    for z, (x0, x1) in ZONES.items():
        part("floor_" + z, lm="floor_" + z)
        a, b = x0 - (WALL if x0 == 0 else 0), x1 + (WALL if x1 == W else 0)
        n = max(1, round((b - a) / 2))
        for k in range(n):
            quad("floor", (a + (b - a) * k / n, -0.12, 0), (a + (b - a) * (k + 1) / n, -0.12, 0), (a + (b - a) * (k + 1) / n, D + WALL, 0), (a + (b - a) * k / n, D + WALL, 0), uv=None)
    part("street", lm="street")
    quad("street", (-40, -50, -0.151), (88, -50, -0.151), (88, 60, -0.151), (-40, 60, -0.151), uv=None)
    part("plinth", lm="props_a")
    box("concrete", -WALL, W + WALL, -0.16, -0.121, -0.15, -0.001)
    part("walls", lm="walls")
    box("concrete", -WALL, W + WALL, D, D + WALL, 0, CEIL)
    box("concrete", -WALL, 0, -0.12, D, 0, CEIL)
    box("concrete", W, W + WALL, -0.12, D, 0, CEIL)
    part("columns", lm="columns")
    lines = [(0, COL_Y), (4, COL_Y), (12, COL_Y), (20, COL_Y), (28, COL_Y), (36, COL_Y[2:]), (48, COL_Y)]
    for x, ys in lines:
        for y in ys:
            box("concrete", x - COL / 2, x + COL / 2, y - COL / 2, y + COL / 2, 0, CEIL - 0.45, 0.012)
    part("beams", lm="props_b", show="roof")
    for x, ys in lines:
        box("concrete", x - 0.15, x + 0.15, 0, D, CEIL - 0.4, CEIL)
        for y in ys:  # the top of each column goes away with the beams
            box("concrete", x - COL / 2, x + COL / 2, y - COL / 2, y + COL / 2, CEIL - 0.45, CEIL)
    for y in (0.0, 4.75):
        box("concrete", 0, W, y - 0.12, y + 0.12, CEIL - 0.45, CEIL)
    part("ceiling", lm="ceiling", show="roof")
    box("plaster", -WALL, W + WALL, -0.16, D + WALL, CEIL, CEIL + 0.18)
    part("caps", lm=None)  # what the cutaway shows where walls and columns are cut
    for x, ys in lines:
        for y in ys:
            box("cap", x - COL / 2, x + COL / 2, y - COL / 2, y + COL / 2, CEIL - 0.449, CEIL - 0.445)
    box("cap", -WALL, W + WALL, D, D + WALL, CEIL + 0.001, CEIL + 0.005)
    for x in (-WALL, W):
        box("cap", x, x + WALL, -0.12, D, CEIL + 0.001, CEIL + 0.005)
    # sconces: light up and down each column
    part("sconces", lm=None)
    for x, ys in lines:
        for y in ys:
            if y == D or y == 0:
                continue
            for s in (-1, 1):
                if (x == 0 and s < 0) or (x == W and s > 0):
                    continue
                X = x + s * (COL / 2 + 0.05)
                box("black", X - 0.05, X + 0.05, y - 0.05, y + 0.05, 2.05, 2.3, 0.008)
                box("lamp", X - 0.035, X + 0.035, y - 0.035, y + 0.035, 2.043, 2.05)
                box("lamp", X - 0.035, X + 0.035, y - 0.035, y + 0.035, 2.3, 2.307)
    for x in (0, 4, 12, 20, 28, 48):  # at the front, on the inside
        box("black", x - 0.05, x + 0.05, COL / 2, COL / 2 + 0.1, 2.05, 2.3, 0.008)
        box("lamp", x - 0.035, x + 0.035, COL / 2 + 0.015, COL / 2 + 0.085, 2.043, 2.05)
        box("lamp", x - 0.035, x + 0.035, -COL / 2 - 0.085, -COL / 2 - 0.015, 0.843, 0.85)
        box("black", x - 0.05, x + 0.05, -COL / 2 - 0.1, -COL / 2, 0.85, 0.95, 0.008)
    fittings.wallpanels()
    fittings.columns(lines)


def front():
    def bar(x0, x1, y0, y1, z0, z1):  # split at the cutting height
        for nm, a, b in (("front_low", z0, min(z1, CUT)), ("front_high", max(z0, CUT), z1)):
            if b > a + 1e-6:
                part(nm, lm="props_a", show="always" if nm == "front_low" else "front")
                box("black", x0, x1, y0, y1, a, b)

    def pane(x0, x1, z0, z1):
        for nm, a, b in (("glass_low", z0, min(z1, CUT)), ("glass_high", max(z0, CUT), z1)):
            if b > a + 1e-6:
                part(nm, show="always" if nm == "glass_low" else "front")
                quad("glass", (x0, 0, a), (x1, 0, a), (x1, 0, b), (x0, 0, b))
    top, head = 3.3, DOOR_H + 0.06
    for x0, x1 in ((0, 4), (4, 12), (12, 20), (20, 28), (28, 48)):
        a, b = x0 + COL / 2, x1 - COL / 2
        door = next((d for d in DOORS if a < d < b), None)
        runs = [(a, b)] if door is None else [(a, door - DOOR_W / 2 - 0.05), (door + DOOR_W / 2 + 0.05, b)]
        for p, q in runs:
            n = max(1, round((q - p) / 1.25))
            for k in range(n + 1):
                x = p + (q - p) * k / n
                bar(x - 0.025, x + 0.025, -0.05, 0.05, 0, top)
            for z in (0.0, CUT - 0.05, head - 0.05, top - 0.05):
                bar(p, q, -0.03, 0.03, z, z + 0.05)
            pane(p, q, 0.05, top - 0.05)
        if door:
            for s in (-1, 1):
                e = door + s * (DOOR_W / 2 + 0.025)
                bar(e - 0.03, e + 0.03, -0.06, 0.06, 0, top)
            bar(door - DOOR_W / 2, door + DOOR_W / 2, -0.05, 0.05, DOOR_H, DOOR_H + 0.06)
            bar(door - DOOR_W / 2, door + DOOR_W / 2, -0.05, 0.05, top - 0.05, top)
            part("glass_high")
            quad("glass", (door - DOOR_W / 2, 0, DOOR_H + 0.06), (door + DOOR_W / 2, 0, DOOR_H + 0.06), (door + DOOR_W / 2, 0, top - 0.05), (door - DOOR_W / 2, 0, top - 0.05))
            for s in (-1, 1):  # two leaves with long handles, standing a little open
                part("doors", lm=None, show="doors")
                with at(door + s * (DOOR_W / 2 - 0.02), 0, 0.02, turn=(-22 if s > 0 else 180 + 22)):
                    w = DOOR_W / 2 - 0.03
                    for p, q in ((0, 0.05), (w - 0.05, w)):
                        box("black", -q, -p, -0.025, 0.025, 0, DOOR_H - 0.04)
                    for z in (0, DOOR_H - 0.12):
                        box("black", -w, 0, -0.025, 0.025, z, z + 0.08)
                    quad("glass", (-w, 0, 0.08), (0, 0, 0.08), (0, 0, DOOR_H - 0.1), (-w, 0, DOOR_H - 0.1))
                    for t in (-0.06, 0.06):
                        cyl("steel", (-w + 0.12, t, 0.75), (-w + 0.12, t, 1.55), 0.014, n=10)
                        for z in (0.85, 1.45):
                            cyl("steel", (-w + 0.12, 0, z), (-w + 0.12, t, z), 0.008, n=8)
            part("mats", lm=None)
            box("rubber", door - 0.9, door + 0.9, 0.35, 1.35, 0.001, 0.012, 0.004)
    # fascia above the glass, with the name in lights
    part("fascia", lm="props_b", show="front")
    for a, b in ((3.3, 3.325), (3.325, 3.36), (3.36, 3.42), (3.42, 3.55), (3.55, 3.8), (3.8, CEIL)):  # in strips, so that the light of the strip lamp fades as it should
        box("panel", -WALL, W + WALL, -0.16, 0.0, a, b)
    part("fascia_text", lm=None, show="front")
    text("sign", "/// FPV RACING", (16, -0.17, 3.74), 0.62, "en", "S", slant=0.22, bold=0.012)
    text("sign", "赛车体验馆", (38.3, -0.17, 3.74), 0.52, "cn", "S", bold=0.008)
    box("warm", 0, W, -0.165, -0.15, 3.31, 3.325)


def partitions():
    """Black frames with welded mesh between the columns; one walk-through in each."""
    names = {4: None, 12: "竞速区", 20: "漂移区", 28: "沙盘区"}
    top = 2.75
    for x, name in names.items():
        for y0, y1 in between(0.25, GAP[0]) + between(GAP[1], D):
            part("frames", lm="props_a")
            for y in (y0, y1 - 0.05):
                box("black", x - 0.025, x + 0.025, y, y + 0.05, 0, top)
            for z in (0.0, 1.0, top - 0.05):
                box("black", x - 0.02, x + 0.02, y0, y1, z, z + 0.05)
            part("meshes")
            quad("mesh", (x, y0, 0.05), (x, y1, 0.05), (x, y1, top - 0.05), (x, y0, top - 0.05), uv=None)
        part("frames")
        box("black", x - 0.05, x + 0.05, GAP[0] - 0.03, GAP[1] + 0.03, 2.4, top)
        # pipes that run along the top of every partition
        part("pipes_low", lm="props_b")
        for dx, z, r, m in ((-0.12, 2.95, 0.045, "galv"), (0.0, 2.95, 0.045, "galv"), (0.12, 2.95, 0.03, "redpipe")):
            for y0, y1 in between(0.2, D):
                cyl(m, (x + dx, y0, z), (x + dx, y1, z), r, n=12, caps=False)
        if name:
            part("blades", lm=None)
            y = GAP[1] + 0.12
            for s in (-1, 1):  # lit letters on both sides of a blade by the walk-through
                X = x + s * 0.28
                box("panel", X - 0.19, X + 0.19, y - 0.04, y + 0.04, 0.95, 2.35, 0.01)
                for f, yy in (("S", y - 0.045), ("N", y + 0.045)):
                    for k, ch in enumerate(name):
                        text("sign", ch, (X, yy, 2.08 - 0.43 * k), 0.30, "cn", f, 0.012)
                box("warm", X - 0.19, X + 0.19, y - 0.03, y + 0.03, 0.935, 0.95)


def services():
    """Exposed ducts, trays, fire main and lights under the slab. The back run stays visible in the cutaway."""
    part("pipes_back", lm="props_b")
    xs = [0, 4, 12, 20, 28, 36, 48]
    for a, b in zip(xs, xs[1:]):
        a, b = a + COL / 2, b - COL / 2
        for y, z, r, m in ((7.84, 3.86, 0.055, "redpipe"), (7.86, 3.66, 0.03, "redpipe"), (7.86, 3.52, 0.025, "galv"), (7.86, 3.45, 0.025, "galv"), (7.86, 3.38, 0.025, "galv")):
            cyl(m, (a, y, z), (b, y, z), r, n=12, caps=False)
        # ladder tray
        for y in (7.42, 7.72):
            box("galv", a, b, y - 0.012, y + 0.012, 3.55, 3.63)
        n = int((b - a) / 0.3)
        for k in range(n):
            x = a + (b - a) * (k + 0.5) / n
            box("galv", x - 0.012, x + 0.012, 7.42, 7.72, 3.56, 3.58)
        for k in range(3):
            cyl("rubber", (a, 7.48 + k * 0.08, 3.6), (b, 7.48 + k * 0.08, 3.6), 0.022, n=8, caps=False)
        for k in range(max(1, int((b - a) / 2.5))):  # drops: conduits to boxes, sprinklers
            x = a + (b - a) * (k + 0.5) / max(1, int((b - a) / 2.5))
            cyl("galv", (x, 7.86, 3.1), (x, 7.86, 3.4), 0.014, n=8)
            box("galv", x - 0.05, x + 0.05, 7.9, 7.96, 3.02, 3.12, 0.006)
            cyl("redpipe", (x + 0.7, 7.84, 3.86), (x + 0.7, 7.1, 3.86), 0.022, n=8)
            cyl("redpipe", (x + 0.7, 7.1, 3.7), (x + 0.7, 7.1, 3.88), 0.018, n=8)
            cyl("steel", (x + 0.7, 7.1, 3.67), (x + 0.7, 7.1, 3.7), 0.035, n=10)
    part("ducts", lm="props_b", show="roof")
    for y, z, r in ((5.4, 3.55, 0.19), (1.1, 3.55, 0.15)):
        cyl("galv", (0.3, y, z), (47.7, y, z), r, n=24)
        for k in range(48):
            cyl("galv", (0.5 + k, y, z), (0.53 + k, y, z), r + 0.012, n=24)
        for k in range(16):
            x = 1.8 + 3 * k
            box("black", x - 0.2, x + 0.2, y - 0.09, y + 0.09, z - r - 0.044, z - r + 0.03)
    for y in (3.4, 3.5):
        cyl("redpipe", (0.2, y, 3.62), (47.8, y, 3.62), 0.03, n=10)
    # track lights and linear lamps
    part("lamps", lm=None, show="roof")
    for x0, x1, y in ((0.6, 3.6, 4.2), (4.6, 11.4, 4.0), (12.7, 19.3, 5.4), (12.7, 19.3, 2.6), (20.6, 27.4, 4.0), (28.8, 47.4, 6.9), (28.8, 47.4, 4.2), (28.8, 47.4, 1.4)):
        n = max(1, round((x1 - x0) / 3.2))
        for k in range(n):
            a = x0 + (x1 - x0) * k / n + 0.25
            b = x0 + (x1 - x0) * (k + 1) / n - 0.25
            box("black", a, b, y - 0.035, y + 0.035, 3.06, 3.12, 0.006)
            box("lamp", a + 0.02, b - 0.02, y - 0.025, y + 0.025, 3.052, 3.06)
            for x in (a + 0.3, b - 0.3):
                cyl("black", (x, y, 3.12), (x, y, CEIL), 0.004, n=6)


def marks():
    """Dashed lines on the floor."""
    part("marks", lm=None)

    def dash(pts, on=0.32, off=0.2, w=0.045):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            L = math.hypot(x1 - x0, y1 - y0)
            ux, uy = (x1 - x0) / L, (y1 - y0) / L
            s = 0.0
            while s < L - 0.05:
                e = min(s + on, L)
                a, b = (x0 + ux * s, y0 + uy * s), (x0 + ux * e, y0 + uy * e)
                nx, ny = -uy * w / 2, ux * w / 2
                quad("line", (a[0] + nx, a[1] + ny, 0.003), (a[0] - nx, a[1] - ny, 0.003), (b[0] - nx, b[1] - ny, 0.003), (b[0] + nx, b[1] + ny, 0.003))
                s += on + off
    ring = lambda x0, x1, y0, y1, r: (lambda o: o + o[:1])(rrect((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, r, 5))
    dash(ring(1.75, 3.2, 2.0, 6.2, 0.01))
    for z in ("race", "drift"):
        x, y = SMALL[z]
        dash(ring(x - 3.4, x + 3.4, y - 2.35, y + 2.4, 0.25))  # the walk round the table
        p = PODS[z]
        for a, b in zip(p, p[1:]):
            dash([((a + b) / 2, 0.35), ((a + b) / 2, 2.1)])
    dash(ring(BIG[0] - 5.75, BIG[0] + 5.75, 0.62, 6.62, 0.6))
    dash([(12.6, 2.9), (12.6, 0.8), (14.6, 0.8)])
    dash([(19.4, 2.9), (19.4, 0.8), (17.4, 0.8)])


# ---- furniture -------------------------------------------------------------------------------------
def small(name="bits"):
    """Fine things take their light from the probes, not from a baked sheet."""
    part(name, lm=None)


def tyre(c, r=0.30, w=0.2):
    inst("tyre", c[0], c[1], c[2] - w / 2, R.uniform(0, 6.28), r / 0.30, w / 0.165)


def stool(x, y, r=0.30, n=2, top="wood"):
    for k in range(n):
        tyre((x, y, 0.1 + 0.2 * k), r)
    h = 0.2 * n
    cyl("black", (x, y, h - 0.03), (x, y, h + 0.005), r * 0.8, n=28)
    if n > 2:  # high table: a wooden top with an edge band
        lathe(top, [(0, h + 0.005), (r * 0.98, h + 0.005), (r * 1.0, h + 0.012), (r * 1.0, h + 0.038), (r * 0.98, h + 0.045), (0, h + 0.045)], (x, y, 0), 40)
        p = part_name[0]
        small()
        fu.ring("steel", (x, y, h + 0.025), r * 1.003, 0.004, 40, 5)
        for k in range(R.randrange(1, 4)):
            a = R.uniform(0, 6.28)
            fu.cup(x + r * 0.55 * math.cos(a + k * 2), y + r * 0.55 * math.sin(a + k * 2), h + 0.050)
        part(p)
        return
    lathe("wood", [(0, h + 0.005), (r * 0.90, h + 0.005), (r * 0.90, h + 0.022), (0, h + 0.022)], (x, y, 0), 36)
    p = part_name[0]
    small()  # upholstered seat: piping, a button, stitched seams
    c = "#" + R.choice(["dark", "dark", "red", "orange"])
    lathe(c, [(r * 0.88, h + 0.022), (r * 0.93, h + 0.035), (r * 0.94, h + 0.055), (r * 0.89, h + 0.075), (r * 0.70, h + 0.086), (r * 0.30, h + 0.083), (0.02, h + 0.074), (0, h + 0.074)], (x, y, 0), 40)
    fu.ring("#black", (x, y, h + 0.030), r * 0.925, 0.005, 40, 6)
    cyl("steel", (x, y, h + 0.072), (x, y, h + 0.079), 0.014, n=14)
    for k in range(6):
        a = k * math.pi / 3
        q = [(x + r * f * math.cos(a), y + r * f * math.sin(a), h + z) for f, z in ((0.06, 0.0765), (0.30, 0.0845), (0.70, 0.0875), (0.88, 0.0765), (0.935, 0.056))]
        tube("#black", q, 0.0022, 5)
    part(p)


def plant(x, y, h=1.6):
    """Scanned pot plants: the tall one, or the low one with big leaves."""
    p = part_name[0]
    part(f"plant_{x:.0f}_{y:.0f}", lm=None, heart=(x, y, h * 0.45), sharp=70)
    with at(x, y, 0, (x * 47 + y * 90) % 360, h / (1.35 if h > 1.3 else 0.84)):
        scan("plant_a" if h > 1.3 else "plant_b")
    part(p)


def workshop():
    part("mod", lm="props_c")
    y0, y1 = 2.0, 6.15
    box("wood", 0.24, 0.98, y0, y1, 0.86, 0.90, 0.006)
    box("peg", 0.005, 0.03, y0, y1, 1.05, 2.25)
    box("black", 0.0, 0.24, y0, y1, 2.25, 2.29)
    box("lamp", 0.17, 0.21, y0 + 0.1, y1 - 0.1, 2.235, 2.25)
    BEVEL[0] = 0.003
    small("mod_bits")
    n = 5
    for k in range(n):  # tool cabinets under one long top
        with at(0.90, y0 + (y1 - y0) * (k + 0.5) / n, 0, 90):
            fu.cabinet((y1 - y0) / n - 0.012, c="black" if k % 2 == 0 else "gloss_r", n=5 if k % 2 == 0 else 4)
    for a, b in ((0.03, 1.05), (0.03, 2.245)):  # frame of the tool wall
        box("steel", 0.028, 0.036, y0, y1, b - 0.012, b + 0.012)
    for y in (y0, (y0 + y1) / 2, y1):
        box("steel", 0.028, 0.036, y - 0.012, y + 0.012, 1.05, 2.25)
    with at(0.032, (y0 + y1) / 2, 0, 90):
        fu.toolwall(y1 - y0 - 0.1, 1.05, 2.25)
    for a in (2.28, 4.28):  # cutting mats
        box("green", 0.32, 0.92, a, a + 1.55, 0.90, 0.904, 0.001)
        for k in range(1, 16):
            box("#white", 0.34, 0.90, a + k * 0.097 - 0.0007, a + k * 0.097 + 0.0007, 0.904, 0.9045)
        for k in range(1, 7):
            box("#white", 0.32 + k * 0.0857 - 0.0007, 0.32 + k * 0.0857 + 0.0007, a + 0.02, a + 1.53, 0.904, 0.9045)
    names = ["red", "yellow", "blue", "orange", "green"]
    for k in range(int((y1 - y0 - 0.1) / 0.118)):  # parts bins on the shelf
        with at(0.215, y0 + 0.11 + k * 0.118, 2.29, 90):
            fu.bin_("#" + names[k // 3 % 5], 0.108, 0.18, 0.085)
    for k in range(4):
        with at(0.40, y0 + 0.10 + 0.118 * k + 1.72, 0.90, 90):
            fu.bin_("#" + names[(k * 2) % 5], 0.108, 0.13, 0.075)
    with at(0.80, 2.12, 0.90, 90, 0.85):
        scan("vise")
    for n, x, y, z, a, k in (("chest", 0.32, 5.42, 0.905, 90, 0.80), ("toolbox", 0.50, 3.98, 0.905, 78, 0.95), ("meter", 0.40, 3.62, 0.905, 70, 0.80), ("drill", 0.70, 4.98, 0.93, 0, 1.0), ("tape", 0.82, 3.30, 0.905, 25, 0.8), ("oil", 0.36, 2.40, 0.90, 60, 1.0), ("spray_a", 0.30, 2.32, 0.90, 95, 1.0),
                              ("spray_b", 0.44, 2.33, 0.90, 130, 1.0), ("oil", 0.34, 4.70, 0.905, 110, 1.0), ("cart", 2.05, 6.55, 0, 180, 0.9), ("toolbox", 1.85, 6.50, 0.87, 170, 1.0), ("spray_a", 2.35, 6.62, 0.87, 100, 1.0), ("oil", 2.44, 6.52, 0.87, 60, 1.0), ("crate", 2.28, 6.55, 0.20, 8, 0.85), ("crate", 1.76, 6.55, 0.20, -5, 0.85),
                              ("extinguisher", 3.74, 5.45, 0, 270, 1.0), ("box", 0.35, 1.45, 0, 84, 1.0), ("box", 0.36, 1.42, 0.335, 101, 0.8)):
        with at(M=Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(a), 4, "Z") @ (Matrix.Translation((0, 0.09, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X") if n == "drill" else Matrix.Identity(4))):
            scan(n, k)
    with at(0.42, 2.62, 0.905, 90):
        fu.solder()
    with at(0.42, 3.12, 0.905, 90):
        fu.charger()
    with at(0.42, 5.72, 0.905, 90):
        fu.charger("#blue")
    with at(0.42, 4.34, 0.905, 90):
        fu.magnifier()
    with at(0.66, 4.55, 0.905, 82):
        fu.chassis()
    with at(0.66, 3.42, 0.905, 60):
        fu.chassis()
    with at(0.62, 2.95, 0.905, 70):
        cars.car("G1")
    with at(0.62, 5.25, 0.905, 100):
        cars.car("F1")
    for x, y, a, c in ((0.78, 3.72, 20, "#red"), (0.74, 3.80, 35, "#yellow"), (0.80, 4.95, -30, "#blue"), (0.76, 4.86, 10, "#orange")):  # drivers left on the mats
        with at(M=Matrix.Translation((x, y, 0.920)) @ Matrix.Rotation(math.radians(a), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")):
            scan("driver" if c in ("#red", "#blue") else "driver_f", 0.9)
    for x, y, a in ((0.60, 5.62, 0.3), (0.70, 5.66, 1.0), (0.80, 2.45, 2.0)):
        with at(x, y, 0.905, math.degrees(a)):
            fu.lipo("#orange" if a > 0.9 else "#blue")
    for y, n, k in ((3.0, "stool_a", 0.80), (5.0, "stool_a", 0.80), (1.75, "stool_b", 1.0)):
        with at(1.36 if n == "stool_a" else 2.9, y, 0, y * 40):
            scan(n, k)
    with at(2.475, 4.15, 0, 90):
        fu.scissor_lift()
    with at(2.475, 4.15, 0.78, 90):
        cars.car("M1")
    with at(2.62, 4.55, 0.78, 60, 0.9):
        fu.lipo()
    with at(0.9, 0.33, 0, 180):
        with at(0, -0.44):
            fu.boxshelf()
    with at(3.30, 0.70, 0, 90 + 180):
        fu.pedal_bin("#green")
    with at(3.30, 1.15, 0, 90 + 180):
        fu.pedal_bin("#dark")
    with at(3.05, 7.05, 0, 0):
        fu.compressor()
    BEVEL[0] = 0
    part("mod")
    tyre((3.3, 6.0, 0.12), 0.3), tyre((3.3, 6.0, 0.32), 0.3), tyre((3.3, 6.0, 0.52), 0.3)
    part("mod_sign", lm=None)
    text("sign", "改造区", (2.0, D - 0.075, 2.45), 0.52, "cn", "S", bold=0.006)


def reception():
    part("sale", lm="props_c")
    c = 16.0
    # counter: ribbed front, dark top, light under the lip
    x0, x1, y0, y1 = c - 1.5, c + 1.5, 5.2, 5.9
    box("panel", x0 + 0.05, x1 - 0.05, y0 + 0.05, y1, 0.0, 1.0)
    for k in range(38):
        x = x0 + 0.06 + k * (x1 - x0 - 0.12) / 37
        box("black", x - 0.022, x + 0.022, y0 + 0.02, y0 + 0.05, 0.06, 0.94, 0.006)
    box("black", x0, x1, y0 - 0.02, y1 + 0.02, 1.0, 1.06, 0.008)
    part("sale_glow", lm=None)
    box("warm", x0 + 0.06, x1 - 0.06, y0 + 0.012, y0 + 0.028, 0.965, 0.985)
    box("warm", x0 + 0.08, x1 - 0.08, y0 + 0.06, y0 + 0.08, 0.004, 0.02)
    part("sale")
    BEVEL[0] = 0.003
    small("sale_bits")
    with at(c + 0.75, 5.55, 1.06, 180):
        fu.till()
    with at(c - 1.18, 5.62, 1.06):
        fu.bouquet()
    with at(c - 0.68, 5.40, 1.06, 12):  # goggles and transmitters to try
        prism("#dark", rrect(0, 0.02, 0.26, 0.24, 0.02, 4), 0, 0.012), fu.goggles()
    with at(c - 0.30, 5.42, 1.06, 10):
        fu.goggles("#white")
    with at(c + 0.04, 5.42, 1.06, 200):
        fu.radio("#red")
    with at(c + 0.22, 5.48, 1.06, 160):
        fu.radio()
    for k in range(3):  # a stand with leaflets
        put(["#red", "#white", "#blue"][k], [(c + 1.18 + 0.10 * k - 0.045, 5.34, 1.075), (c + 1.18 + 0.10 * k + 0.045, 5.34, 1.075), (c + 1.18 + 0.10 * k + 0.045, 5.38, 1.225), (c + 1.18 + 0.10 * k - 0.045, 5.38, 1.225)], [(0, 1, 2, 3)])
    box("#dark", c + 1.12, c + 1.44, 5.325, 5.42, 1.06, 1.085)
    part("sale")
    # back bar: lockers left and right, coffee in the middle
    for s in (-1, 1):
        a, b = (12.45, 14.45) if s < 0 else (17.55, 19.55)
        box("black", a, b, 7.35, 7.9, 0, 2.2, 0.01)
        small("sale_bits")
        n = 4
        w = (b - a - 0.06) / n
        for i in range(n):
            for j in range(2):
                z = 0.09 + j * 1.05
                if j == 1 and i in ((2, 3) if s < 0 else (0, 1)):  # open bay with helmets
                    continue
                with at(a + 0.03 + i * w + 0.004, 7.35, z):
                    fu.locker(w - 0.008, 1.04, 1 + i + j * n + (8 if s > 0 else 0), "gloss_y" if (i + j) % 3 == 0 else "alloy")
        p = a + 0.03 + (2 if s < 0 else 0) * w
        q = p + 2 * w
        part("sale")
        for z in (1.14, 1.64):
            box("wood", p, q, 7.20, 7.349, z, z + 0.025)
        box("panel", p, q, 7.342, 7.349, 1.14, 2.18)
        box("lamp", p + 0.02, q - 0.02, 7.330, 7.342, 2.14, 2.152), box("lamp", p + 0.02, q - 0.02, 7.330, 7.342, 1.628, 1.638)
        for e in (p, q - 0.012):
            box("black", e, e + 0.012, 7.20, 7.349, 1.14, 2.18)
        small("sale_bits")
        for k, (dx, z) in enumerate(((0.24, 1.165), (0.24, 1.665), (0.68, 1.665))):
            with at(p + dx, 7.245, z, (-25, 20, -10)[k], 0.86):
                fu.helmet(("gloss_r", "gloss_w", "gloss_y")[(k + (s > 0)) % 3])
        with at(p + 0.68, 7.265, 1.165, 15):
            fu.goggles("#red" if s < 0 else "#dark")
        part("sale")
    for x in (13.5, 18.4):  # stools in front of the lockers
        stool(x, 6.95, 0.27)
    box("panel", 14.6, 17.4, 7.35, 7.9, 0, 0.9, 0.008)
    box("wood", 14.55, 17.45, 7.3, 7.92, 0.9, 0.94, 0.006)
    small("sale_bits")
    with at(14.98, 7.925, 1.02):
        fu.poster(0.72, 1.12)
    for k in range(4):  # cupboard doors under the bar
        x = 14.62 + 0.695 * k
        box("black", x, x + 0.685, 7.328, 7.350, 0.06, 0.88), box("gloss_y", x + 0.05, x + 0.635, 7.318, 7.330, 0.80, 0.812)
    part("sale")
    for z in (1.35, 1.75, 2.15):
        box("wood", 15.5, 17.4, 7.72, 7.93, z, z + 0.03)
        box("lamp", 15.55, 17.35, 7.9, 7.92, z - 0.012, z)
        if z < 2:
            small("sale_bits")
            for k in range(17):
                x = 15.60 + k * 0.108
                if (k // 3 + int(z * 10)) % 2 == 0:
                    fu.bottle(x, 7.82, z + 0.03, k + int(z * 7))
                else:
                    fu.cup(x, 7.82, z + 0.03, 0.036, c="china" if k % 2 else "#red")
            part("sale")
    small("sale_bits")
    with at(16.62, 7.44, 0.94):
        fu.espresso()
    with at(17.14, 7.52, 0.94):
        fu.grinder()
    for k in range(4):
        fu.cup(15.98 + 0.085 * (k % 2), 7.45 + 0.09 * (k // 2), 0.94, plate=False)
    for x in (14.80, 15.72, 15.52):
        with at(x, 7.62 if x != 15.52 else 7.50, 0.94, x * 70, 1.0 if x != 15.52 else 0.8):
            scan("plant_c")
    part("sale")
    # display cases along both partitions, with the cars at their real size
    place = 0
    for s in (-1, 1):
        for y0, y1 in ((0.75, 2.65), (4.95, 6.2)):
            x0 = 12.08 if s < 0 else 19.42
            box("black", x0, x0 + 0.5, y0, y1, 0, 0.55, 0.008)
            for y in (y0, y1 - 0.03):
                box("black", x0, x0 + 0.5, y, y + 0.03, 0.55, 2.1)
            back = x0 if s < 0 else x0 + 0.48
            box("panel", back, back + 0.02, y0, y1, 0.55, 2.1)
            for j, z in enumerate((0.55, 0.86, 1.17, 1.48, 1.79, 2.10)):
                box("black", x0, x0 + 0.5, y0, y1, z, z + 0.025)
                if j:
                    box("lamp", x0 + 0.06, x0 + 0.44, y0 + 0.05, y0 + 0.062, z - 0.006, z)
                    box("lamp", x0 + 0.2, x0 + 0.23, y0 + 0.08, y1 - 0.08, z - 0.006, z)
                if j < 5:
                    n = int((y1 - y0) / 0.31)
                    for k in range(n):  # every third place: two boxes, one on the other
                        y = y0 + (y1 - y0) * (k + 0.5) / n
                        if (k + j) % 3 == 2:
                            inst("carton", x0 + 0.25 - s * 0.10, y, z + 0.025, math.radians(-s * 90))
                        else:
                            inst("sold_" + cars.NAMES[place % 8], x0 + 0.25 - s * 0.09, y, z + 0.025, math.radians(90 + s * 40))
                            place += 1
    # centre piece: roll-cage frame on a plinth table
    with at(16.0, 2.9):
        box("black", -1.0, 1.0, -0.5, 0.5, 0.74, 0.80, 0.008)
        for x in (-0.94, 0.94):
            for y in (-0.44, 0.44):
                box("black", x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0, 0.74)
        box("black", -0.94, 0.94, -0.44, 0.44, 0.2, 0.23)
        for x, m in ((-0.55, "kraft"), (0.0, "yellow"), (0.5, "kraft")):
            if m == "kraft":
                with at(x, 0, 0.23, 90 + 8 * x, 0.78):
                    scan("box")
            else:
                with at(x, 0, 0.23, 4, 0.8):
                    scan("crate")
                    for k in range(4):
                        with at(-0.17 + 0.11 * k, 0.02 * (k % 2), 0.02, 40 * k):
                            scan(("oil", "spray_a", "spray_b", "oil")[k])
        prism("concrete", rrect(0, 0, 1.76, 0.92, 0.05, 5), 0.80, 0.815)
        small("sale_bits")
        with at(0, 0, 0.815):
            fu.buggy()
        for x in (-0.5, 0.5):  # stands that take its weight
            box("steel", x - 0.04, x + 0.04, -0.10, 0.10, 0.815, 0.955)
        with at(0.72, -0.40, 0.815, 0):
            box("#dark", -0.10, 0.10, -0.03, 0.03, 0, 0.006), box("#white", -0.09, 0.09, -0.006, -0.002, 0.004, 0.085), text("#dark", "1:3 BUGGY", (0, -0.0066, 0.046), 0.030, "en", "S", 0.0006, bold=0.01)
        part("sale")
    BEVEL[0] = 0
    plant(19.15, 0.42 + 0.1, 1.2), plant(12.85, 0.52, 1.2)
    for n in cars.NAMES:
        part("sold_" + n, lm=None)
        cars.car(n, fine=False)
    part("carton", lm=None)
    cars.carton()
    with at(0.006, 0.004, 0.13, 3):
        cars.carton()
    part("shop_name", lm=None)
    text("sign", "/// FPV RACING", (16.0, D - 0.11, 2.83), 0.56, "en", "S", slant=0.22, bold=0.012)


def lounge():
    part("arena", lm="props_d")
    for x in (31.4, 45.6):  # three-tyre groups in the corners: high table in the middle
        for y in (7.35, 0.75):
            stool(x, y, 0.38, 3)
            stool(x - 0.82, y - 0.05), stool(x + 0.82, y - 0.05)
    for x in (28.75, 47.25):  # rows along the sides
        for y, r, n in ((5.55, 0.3, 2), (4.65, 0.38, 3) if x > 40 else (2.55, 0.38, 3), (3.75, 0.3, 2) if x > 40 else (1.7, 0.3, 2)):
            stool(x, y, r, n)
    for dx, dy in ((-0.95, 0.12), (0.95, 0.12), (-0.62, -0.62), (0.62, -0.62)):
        stool(38.3 + dx, 7.2 + dy * 0.6, 0.27)
    cyl("black", (38.3, 7.2, 0), (38.3, 7.2, 0.03), 0.32, n=28)
    cyl("black", (38.3, 7.2, 0), (38.3, 7.2, 0.72), 0.045, n=14)
    lathe("white", [(0, 0.72), (0.56, 0.72), (0.6, 0.735), (0.6, 0.755), (0.59, 0.76), (0, 0.76)], (38.3, 7.2, 0), 40)
    small()
    fu.ring("steel", (38.3, 7.2, 0.747), 0.602, 0.004, 48, 5)
    for a in (0.4, 2.2, 4.0):
        fu.cup(38.3 + 0.35 * math.cos(a), 7.2 + 0.35 * math.sin(a), 0.765)
    with at(38.36, 7.22, 0.76, 200):
        fu.radio("#yellow")
    with at(38.12, 7.10, 0.76, 30):
        fu.goggles()
    part("arena")
    for x in (28.95, 47.1):
        plant(x, 7.0), plant(x, 0.75 if x > 40 else 0.72)


def pods():
    """Open cockpits: only the rig, on a thin mat. The rig itself comes from ../sim_rig, see build.py."""
    part("pod", lm=None, proto="pod")
    prism("rubber", rrect(0, 0.12, 1.24, 2.0, 0.06, 4), 0.0, 0.006)
    e = rrect(0, 0.12, 1.20, 1.96, 0.05, 4)
    fittings.pod_bits()
    prism("line", e, 0.006, 0.0072, inside=[(x * 0.975, 0.12 + (y - 0.12) * 0.985) for x, y in e])
    no = 0
    for z in ("race", "drift"):
        for x in PODS[z]:
            no += 1
            part("pod_numbers", lm=None)
            with at(x, POD_Y):
                text("sign", str(no), (0, 0.97, 0.009), 0.20, "en", "U", 0.002, bold=0.01)


def shop():
    global fittings
    import fittings
    part("tyre", lm=None, sharp=60)
    scan("tyre")
    structure(), front(), partitions(), services(), marks()
    workshop(), fittings.screens(), reception(), lounge(), pods()
    fittings.ducts(), fittings.wall_things(), fittings.shopfront(), fittings.frames(), fittings.ground(), fittings.street()
