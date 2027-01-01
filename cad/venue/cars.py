"""The eight RC cars on sale, from the client's pictures: 220 x 90 x 65 mm, four bodies, eight liveries.

  ../.venv/bin/python liveries.py    paints tex/car_*.jpg and tex/carton.jpg
  import cars; cars.car("M1")        in Blender: puts one at the current place, nose to +x, wheels on z = 0

Shapes are in mm: x from the wing's rear edge (0) to the splitter (220), y to the car's left, z up from the ground.
Body M is traced from the side view with dimensions; B, F and G only have a three-quarter picture, so their profiles are by eye.
"""
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
L, WHEELS, WR, WZ = 220.0, (56.7, 184.0), 16.6, 16.6
NAMES = ("M1", "M2", "B1", "B2", "F1", "F2", "G1", "G2")

# top: centre line. sh: shoulder. xw..xt: foot and top of the windscreen, top and foot of the rear window. w: half width
BODY = {
    "M": dict(top=[(10, 34), (12, 41), (15, 44.7), (30.7, 46.9), (46.6, 53.4), (63.9, 58.4), (82.6, 61.4), (102.8, 62.4), (121.6, 60.3), (133, 55.5), (151, 45.2), (169, 43.8), (192, 41), (204, 36.8), (212.4, 31.5), (217, 27)],
              sh=[(10, 33), (14, 42), (30, 45), (57, 45.4), (90, 43.6), (140, 43), (165, 43), (184, 41.6), (198, 38), (210, 31.5), (217, 26)],
              w=[(10, 35), (14, 39), (25, 41.5), (57, 43.5), (82, 41), (115, 40.2), (155, 41.2), (184, 43.5), (200, 42.2), (212, 39), (217, 34)], xw=151, xr0=124, xr1=80, xt=36, roof=25),
    "B": dict(top=[(10, 31), (12, 38), (17, 42.5), (30, 46.8), (46, 53), (62, 58.2), (78, 61.5), (92, 62.4), (108, 60.6), (120, 55.8), (139, 45.8), (160, 44.8), (185, 42.2), (202, 38), (212, 32), (217, 27)],
              sh=[(10, 30), (14, 38), (28, 43.4), (57, 45.2), (90, 42.6), (135, 42.6), (165, 43), (186, 41.4), (200, 37.2), (211, 31), (217, 26)],
              w=[(10, 33), (14, 38), (25, 41.5), (57, 43.8), (82, 40.6), (115, 39.8), (155, 41.4), (184, 43.6), (200, 41.4), (212, 36.5), (217, 31)], xw=139, xr0=111, xr1=74, xt=30, roof=24),
    "F": dict(top=[(10, 35), (12, 43), (16, 47), (28, 47.4), (42, 52), (60, 58.4), (78, 61.8), (94, 62.4), (112, 60.4), (124, 55.6), (143, 45.4), (165, 44.2), (188, 40.4), (202, 35.6), (212, 30), (217, 25.5)],
              sh=[(10, 34), (14, 42.5), (30, 46.4), (57, 47.2), (88, 42.8), (135, 42.2), (165, 43.2), (184, 41.8), (198, 36.8), (210, 30), (217, 25)],
              w=[(10, 34), (14, 38.5), (25, 42), (57, 44), (86, 39.4), (115, 39.2), (155, 41.2), (184, 43.6), (200, 41), (212, 35.5), (217, 29)], xw=143, xr0=115, xr1=76, xt=34, roof=23.5),
    "G": dict(top=[(10, 36), (12, 43.5), (15, 46.6), (34, 47.6), (50, 54.5), (64, 59.4), (80, 61.9), (100, 62.4), (118, 60.6), (130, 55.8), (149, 46.2), (170, 44.8), (194, 42), (206, 38.4), (213, 33), (217, 29)],
              sh=[(10, 35), (14, 43.6), (30, 46), (57, 46.2), (90, 44.6), (140, 44), (165, 44), (184, 42.8), (200, 39.6), (211, 33.6), (217, 28)],
              w=[(10, 36.5), (14, 40), (25, 42), (57, 43.8), (82, 41.4), (115, 40.8), (155, 41.8), (184, 43.8), (202, 42.8), (213, 40), (217, 36)], xw=149, xr0=121, xr1=74, xt=40, roof=25.5)}


def curve(pts):
    """Monotone cubic through the points."""
    x, y = np.array(pts, float).T
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros(len(x))
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])

    def f(q):
        q = np.clip(q, x[0], x[-1])
        i = np.clip(np.searchsorted(x, q) - 1, 0, len(h) - 1)
        t = (q - x[i]) / h[i]
        return y[i] * (1 + 2 * t) * (1 - t) ** 2 + m[i] * h[i] * t * (1 - t) ** 2 + y[i + 1] * t * t * (3 - 2 * t) + m[i + 1] * h[i] * t * t * (t - 1)
    return f


def section(b, fine):
    """x -> points (y, z) from the left sill over the roof to the right sill."""
    d = BODY[b]
    top, sh, w = curve(d["top"]), curve(d["sh"]), curve(d["w"])
    xw, xr0, xr1, xt, r = d["xw"], d["xr0"], d["xr1"], d["xt"], d["roof"]
    wr = curve([(10, 20), (xt - 6, 24), (xt + 14, r - 3), (xr1, r), (xr0, r + 1.2), (xw - 3, 29.5), (xw + 8, 25), (200, 23), (217, 17)])
    cab = curve([(10, 0), (xt - 4, 0), (xt + 14, 1), (xw - 12, 1), (xw + 1, 0), (217, 0)])  # 1 where there is a cabin above the shoulder

    def at(x):
        t, s, W, c = float(top(x)), float(sh(x)), float(w(x)), float(cab(x))
        t = max(t, s)
        g = W - 6.0 - 1.5 * c  # foot of the side windows, or the valley beside the bonnet
        R = min(float(wr(x)), g - 1.5)
        zg = s + 0.4 * c + (1 - c) * 0.35 * (t - s)
        zr = t - 1.0 - 1.6 * c
        zr = max(zr, zg + 0.1)
        P = [(W - 1.8, 8.5), (W - 0.6, 12), (W, 20), (W - 0.5, 29 if s > 34 else 0.7 * s + 4), (W - 1.8, s - 3.2), (W - 3.6, s - 0.2), (g, zg), (g - (g - R) * 0.42, zg + (zr - zg) * 0.52), (R, zr), (R * 0.72, zr + (t - zr) * 0.72), (0, t + (t - zr) * 0.10)]
        P = np.array(P + [(-y, z) for y, z in P[-2::-1]])
        for _ in range(2 if fine else 1):  # corner cutting rounds the outline
            a, q = P[:-1], P[1:]
            P = np.concatenate([P[:1], np.stack([a * 0.75 + q * 0.25, a * 0.25 + q * 0.75], 1).reshape(-1, 2)[1:-1], P[-1:]])
        return P
    return at


# Openings that are really cut into the shell, as liveries.py paints them. lamps, ducts: front view (y, z); louvre: top (x, y);
# rear: rear view (y, z). One side each, the other mirrors it, but for "mid", which spans the middle.
LAMP = {"M": [(16.5, 28), (22, 26.5), (31, 27), (38, 31), (41, 36), (30, 34)], "B": [(20, 27), (27, 24.5), (36, 27), (39, 33), (33, 33.5)],
        "F": [(15, 27), (24, 25), (33, 27.5), (38, 33), (28, 31.5)], "G": [(23, 30), (28, 27.5), (36, 29), (40, 35.5), (31, 34.5)]}
DUCT = {"M": [[(1.4, 32), (12, 32), (15, 28), (14.5, 21), (10.5, 11), (1.4, 11)], [(14.6, 17.6), (21.8, 17.6), (26.4, 10.6), (12.8, 10.6)], [(27.4, 25), (36.6, 24.6), (37.8, 15.4), (36.4, 15), (34.4, 21.4), (27.4, 22.2)]],
        "B": [[(23.4, 19.2), (34.7, 20.6), (36.6, 14.2), (24.3, 12.3)]], "F": [[(15.9, 20.6), (27.7, 19.6), (32.5, 10.6), (18.8, 10.6)]], "G": [[(29.4, 21.7), (35.7, 22.6), (36.2, 11.4), (31.3, 11.4)]]}
MID = {"M": None, "B": [(-19, 26), (-16, 29), (0, 30), (16, 29), (19, 26), (15, 14), (0, 13), (-15, 14)], "F": [(-12, 19), (12, 19), (15, 10.5), (-15, 10.5)], "G": [(-21, 30), (21, 30), (25, 23), (22, 10.6), (-22, 10.6), (-25, 23)]}
SIDE_IN = [(76.3, 36.6), (78.7, 36.6), (82.6, 22.4), (79.3, 22.4)]
REAR_IN = [(31.4, 26), (39.6, 25.7), (40.2, 20.8), (32.7, 21)]
PANES = {"M": (60, 87), "B": (50, 77), "F": (57, 80), "G": (60, 85)}  # rear end of the side windows, middle of the pillar


def louvre(b):
    """Vent in the bonnet, (x, y) of the left side."""
    x = BODY[b]["xw"]
    return {"M": [(x + 12.4, 21.6), (x + 27.4, 21.6), (x + 29, 27.2), (x + 15.8, 31.2)], "B": [(x + 12.4, 21.6), (x + 27.4, 21.6), (x + 29, 27.2), (x + 15.8, 31.2)], "G": [(x + 14, 27), (x + 27, 27), (x + 30, 29), (x + 17, 31.6)], "F": [(x + 9, 18), (x + 13, 18), (x + 16, 27), (x + 11, 27)]}[b]


def windows(b):
    """Outlines of the panes: ("side", (x, z)) and ("top", (x, y))."""
    d = BODY[b]
    top, sh = curve(d["top"]), curve(d["sh"])
    xw, xr0, xr1, xt = d["xw"], d["xr0"], d["xr1"], d["xt"]
    back, pil = PANES[b]
    o = []
    for x0, x1 in ((back, pil - 1.4), (pil + 1.4, xw - 8)):
        q = np.linspace(x0, x1, 14)
        hi, lo = top(q) - 3.6, sh(q) + 1.7
        if x0 == back:
            hi = np.minimum(hi, lo + 1.5 + (q - x0) * 0.75)
        hi = np.maximum(hi, lo + 0.1)
        o.append(("side", list(zip(q, lo)) + list(zip(q, hi))[::-1]))
    f = [(xw - 1, 0), (xw - 2.5, 15), (xw - 7, 25), (xw - 9.5, 27.5), (xr0 + 0.5, 21.6), (xr0 - 0.8, 12), (xr0 - 1.2, 0)]
    g = [(xr1 - 5, 0), (xr1 - 3, 19.4), (xt + 9, 18.2), (xt + 5, 12), (xt + 4, 0)]
    return o + [("top", f + [(x, -y) for x, y in f[-2:0:-1]]), ("top", g + [(x, -y) for x, y in g[-2:0:-1]])]


# ---- the picture sheet, mm: 222 x 290. left side, right side, top, then front, rear, wheel, wing, plain colours ----
SW, SH = 222.0, 290.0
WHEEL_Y = 35.2  # middle of a wheel from the car's middle
WHEEL_AT, WING_AT = (203.0, 243.5, 18.0), (185.0, 264.0, 36.0, 8.0)
PLAIN = {"black": (189, 280), "dark": (197, 280), "mirror": (205, 280), "end": (214, 280)}


def uv_of(p, n, up):
    """Sheet position, mm from its top left corner, of a body point; n and up decide the view it is painted in."""
    x, y, z = p
    if n[0] > 0.52 and x > 196 and n[0] > abs(n[1]) * 0.9:
        return 46 + y, 224 + 65 - z
    if n[0] < -0.6 and x < 30:
        return 92 + 46 - y, 224 + 65 - z
    if up:
        return 1 + x, 132 + 46 - y
    if n[1] > 0:
        return 1 + (L - x), 65.5 - z
    return 1 + x, 66 + 65.5 - z


# ---- Blender -------------------------------------------------------------------------------------------------
_made = {}


def template(b, fine, cut=True):
    """Faces of one body: [(vertices, faces, uvs)], metres, middle of the wheelbase at the origin. cut=False: without lamp wells and vents."""
    cut = cut and fine
    if (b, fine, cut) in _made:
        return _made[b, fine, cut]
    import bpy
    from mathutils import Matrix, Vector
    at = section(b, fine)
    d = BODY[b]
    xs = np.unique(np.concatenate([np.linspace(10, 26, 7 if fine else 4), np.linspace(26, 196, 44 if fine else 20), np.linspace(196, 217, 11 if fine else 6), [d["xw"], d["xt"]]]))
    S = [at(x) for x in xs]
    n = len(S[0])
    V = [(x, y, z) for x, s in zip(xs, S) for y, z in s]
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(xs) - 1) for j in range(n)]
    F += [tuple(range(n))[::-1], tuple(range((len(xs) - 1) * n, len(xs) * n))]
    # the seam between the side views and the view from above follows two lengthwise edges: roof edge, else shoulder
    ks, kr = (17, 31) if fine else (9, 16)
    seam_s, seam_r = np.array([s[ks][0] for s in S]), np.array([s[kr][0] for s in S])
    cabin = (d["xt"] + 10, d["xw"] - 7)

    def above(c):
        i = min(np.searchsorted(xs, c[0]), len(xs) - 1)
        return abs(c[1]) < np.interp(c[0], xs, seam_r if xs[max(i - 1, 0)] >= cabin[0] and xs[i] <= cabin[1] else seam_s)
    me = bpy.data.meshes.new("b")
    me.from_pydata(V, [], F)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new("paint_"))
    ob = bpy.data.objects.new("b", me)
    bpy.context.scene.collection.objects.link(ob)
    cutm = bpy.data.materials.new("arch_")
    tmp = [ob]
    for k, x in enumerate(WHEELS):
        for s in (-1, 1):
            m = bpy.data.meshes.new("c")
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=40 if fine else 22, radius1=WR + 2.3, radius2=WR + 2.3, depth=30)
            bm.transform(Matrix.Translation((x, s * 45, WZ + 0.6)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
            bm.to_mesh(m)
            bm.free()
            m.materials.append(cutm)
            c = bpy.data.objects.new("c", m)
            bpy.context.scene.collection.objects.link(c)
            tmp.append(c)
            mod = ob.modifiers.new("x", "BOOLEAN")
            mod.object, mod.operation, mod.solver, mod.material_mode = c, "DIFFERENCE", "EXACT", "TRANSFER"
    if cut:
        hit, V, F = skin(b), [], []

        def well(o, view, depth):
            """A prism that goes `depth` under the deepest point of the outline."""
            if len(o) < 3:
                return
            P, D = {"front": (lambda p, q: (260, p, q), (-1, 0, 0)), "rear": (lambda p, q: (-40, p, q), (1, 0, 0)), "side": (lambda p, q: (p, 80, q), (0, -1, 0)), "right": (lambda p, q: (p, -80, q), (0, 1, 0)), "top": (lambda p, q: (p, q, 90), (0, 0, -1))}[view]
            ax = [abs(c) for c in D].index(1)
            h = [hit(P(*p), D)[0] for p in o]
            h = [q[ax] for q in h if q]
            low = (min(h) if D[ax] < 0 else max(h)) + depth * D[ax]
            far = P(0, 0)[ax]
            n, a = len(V), len(o)
            for e in (low, far):
                for p in o:
                    c = list(P(*p))
                    c[ax] = e
                    V.append(tuple(c))
            F.extend([tuple(range(n, n + a)), tuple(range(n + 2 * a - 1, n + a - 1, -1))] + [(n + i, n + a + i, n + a + (i + 1) % a, n + (i + 1) % a) for i in range(a)])
        m2 = lambda o: [(-y, z) for y, z in o]
        for o, z in [(LAMP[b], 2.6)] + [(o, 2.0) for o in DUCT[b]]:
            well(o, "front", z), well(m2(o), "front", z)
        if MID[b]:
            well(MID[b], "front", 2.6)
        well(SIDE_IN, "side", 2.0), well(SIDE_IN, "right", 2.0), well(REAR_IN, "rear", 1.6), well(m2(REAR_IN), "rear", 1.6)
        well(louvre(b), "top", 1.6), well([(x, -y) for x, y in louvre(b)], "top", 1.6)
        m = bpy.data.meshes.new("c")
        m.from_pydata(V, [], F)
        bm = bmesh.new()
        bm.from_mesh(m)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(m)
        bm.free()
        m.materials.append(cutm)
        c = bpy.data.objects.new("c", m)
        bpy.context.scene.collection.objects.link(c)
        tmp.append(c)
        mod = ob.modifiers.new("x", "BOOLEAN")
        mod.object, mod.operation, mod.solver, mod.material_mode = c, "DIFFERENCE", "EXACT", "TRANSFER"
    bpy.context.view_layer.update()
    r = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    arch = {i for i, m in enumerate(r.materials) if m and m.name.startswith("arch_")}
    V = [tuple(v.co) for v in r.vertices]
    F, U = [], []
    for p in r.polygons:
        q = tuple(p.vertices)
        F.append(q)
        if p.material_index in arch or p.normal.z < -0.7:
            U.append([PLAIN["black"]] * len(q))
        else:
            u = above(p.center)
            U.append([uv_of(V[i], p.normal, u) for i in q])
    for o in tmp:
        m = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(m)
    _made[b, fine, cut] = (V, F, U)
    return _made[b, fine, cut]


_skin = {}


def skin(b):
    """Finds points on a body: hit((x, y, z), direction) -> point and normal, in mm."""
    if b not in _skin:
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        V, F, _ = template(b, True, False)
        t = BVHTree.FromPolygons(V, F)

        def hit(p, d):
            q, n, *_ = t.ray_cast(Vector(p), Vector(d))
            return (q, n if n.dot(Vector(d)) < 0 else -n) if q else (None, None)
        _skin[b] = hit
    return _skin[b]


def materials(name=None):
    import kit
    if "car_trim" not in kit.MATS:
        kit.mat("car_trim", (0.012, 0.0125, 0.014), rough=0.42)
        kit.mat("car_rubber", (0.014, 0.014, 0.015), rough=0.8)
        kit.mat("car_rim", (0.030, 0.031, 0.035), metal=0.75, rough=0.32)
        kit.mat("car_disc", (0.40, 0.41, 0.43), metal=1.0, rough=0.3)
        kit.mat("car_lens", (0.85, 0.88, 0.92), rough=0.08, coat=1.0)
        kit.mat("car_chrome", (0.72, 0.73, 0.75), metal=1.0, rough=0.10)
        kit.mat("car_clear", (0.60, 0.64, 0.68), rough=0.03, alpha=0.16, double=True)
        kit.mat("car_tail", (0.55, 0.008, 0.010), rough=0.10, coat=1.0)
        kit.mat("car_red", (0.60, 0.015, 0.02), rough=0.35, coat=0.6)
        kit.mat("car_wheel", (1, 1, 1), rough=0.75, tex="car_M1.jpg")
    if name and "car_" + name not in kit.MATS:
        kit.mat("car_" + name, (1, 1, 1), rough=0.30, tex=f"car_{name}.jpg", coat=0.85, relief=f"car_{name[0]}_relief.png")
        kit.mat("car_glass_" + name, (1, 1, 1), rough=0.035, tex=f"car_{name}.jpg", coat=1.0)


def wheel(fine=True):
    """One wheel, mm, middle at the origin, its face to +y (the car's left)."""
    import kit
    materials()
    k = 48 if fine else 16
    P = lambda r, a, y: (r * math.cos(a), y, r * math.sin(a))
    T = lambda j: 2 * math.pi * j / k

    def turn(m, prof, uv=False):
        V = [P(r, T(j), y) for r, y in prof for j in range(k)]
        F = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(len(prof) - 1) for j in range(k)]
        F = [f[::-1] for f in F]
        cx, cy, cr = WHEEL_AT
        kit.put(m, V, F, [[((cx - V[v][0] / WR * cr) / SW, 1 - (cy - V[v][2] / WR * cr) / SH) for v in f] for f in F] if uv else None)
    turn("car_rubber", [(WR - 5, -7.4), (WR - 1.2, -7.4), (WR - 0.2, -6.6), (WR, -5.4), (WR, 5.4), (WR - 0.2, 6.4)])
    turn("car_wheel", [(WR - 0.2, 6.4), (WR - 1.0, 7.3), (WR - 2.4, 7.75), (WR - 3.7, 7.6), (WR - 4.2, 6.6)], True)
    rim = WR - 4.1
    turn("car_rim", [(rim + 0.1, 6.5), (rim, 7.1), (rim - 0.7, 7.1), (rim - 1.0, 6.2), (rim - 1.3, 1.0), (rim - 1.5, -6.8)])
    if not fine:
        turn("car_trim", [(rim - 0.8, 5.2), (0.01, 5.2)])
        n, w = 6, 0.20
    else:
        turn("car_trim", [(rim - 1.4, -2.5), (0.01, -2.5)])
        turn("car_disc", [(8.6, -1.6), (8.8, 0.2), (8.6, 0.5), (4.0, 0.5)])
        for y in (-3.4, 0, 3.4):  # grooves round the tread
            turn("car_trim", [(WR + 0.04, y - 0.45), (WR + 0.05, y + 0.45)])
        A = [math.radians(200 + q * 8) for q in range(7)]  # caliper
        V = [P(r, a, y) for a in A for r, y in ((5.6, 1.6), (9.6, 1.6), (9.6, -2.0), (5.6, -2.0))]
        F = [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(6) for j in range(4)] + [(3, 2, 1, 0), (24, 25, 26, 27)]
        kit.put("car_red", V, F)
        n, w = 10, 0.085
    for i in range(n):  # spokes in pairs, thicker at the hub and dished
        for o in ((-0.115, 0.115) if fine else (0,)):
            a = 2 * math.pi * i / n
            R = [(2.2, 6.4, 0.62), (6.0, 5.4, 0.50), (rim - 0.6, 6.5, 0.62)] if fine else [(2, 6.2, 1.1), (rim - 0.6, 6.4, 1.3)]
            V = []
            for r, y, h in R:
                c = (r * math.cos(a + o * (0.7 + 0.5 * r / rim)), r * math.sin(a + o * (0.7 + 0.5 * r / rim)))
                t = (-math.sin(a), math.cos(a))
                V += [(c[0] + t[0] * h, y - 1.5, c[1] + t[1] * h), (c[0] + t[0] * h * 0.55, y, c[1] + t[1] * h * 0.55), (c[0] - t[0] * h * 0.55, y, c[1] - t[1] * h * 0.55), (c[0] - t[0] * h, y - 1.5, c[1] - t[1] * h)]
            kit.put("car_rim", V, [(q * 4 + j, q * 4 + j + 1, q * 4 + 5 + j, q * 4 + 4 + j)[::-1] for q in range(len(R) - 1) for j in range(3)])
    turn("car_rim", [(3.1, 5.0), (3.0, 6.8), (2.5, 7.2), (1.7, 7.2)])
    turn("car_trim", [(1.75, 7.0), (1.6, 7.6), (0.9, 7.9), (0.01, 7.9)])
    if fine:
        for i in range(5):
            a = 2 * math.pi * i / 5 + 0.3
            kit.cyl("car_disc", P(2.4, a, 6.9), P(2.4, a, 7.5), 0.32, n=6)


def car(name, size=1.0, fine=True, wheels=True):
    """size 1 = the real 220 mm. fine=False is for the many on the shelves."""
    from mathutils import Matrix, Vector
    import kit
    b, m, d = name[0], "car_" + name, BODY[name[0]]
    materials(name)
    top, sh = curve(d["top"]), curve(d["sh"])
    put_uv = lambda V, F, U, mm=m: kit.put(mm, V, F, [[(u / SW, 1 - v / SH) for u, v in q] for q in U])

    def slab(outline, z0, z1, c="car_trim"):  # flat plate with a small edge, outline (x, y)
        n = len(outline)
        a = sum(outline[k][0] * outline[(k + 1) % n][1] - outline[(k + 1) % n][0] * outline[k][1] for k in range(n))
        kit.prism(c, outline if a > 0 else outline[::-1], z0, z1)

    def hull(o, y0, y1, c="car_trim"):  # plate standing along x, outline (x, z)
        n = len(o)
        a = sum(o[k][0] * o[(k + 1) % n][1] - o[(k + 1) % n][0] * o[k][1] for k in range(n))
        o = o if a > 0 else o[::-1]
        V = [(x, y0, z) for x, z in o] + [(x, y1, z) for x, z in o]
        F = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)]
        put_uv(V, F, [[PLAIN[c]] * len(q) for q in F]) if c in PLAIN else kit.put(c, V, F)

    hit = skin(b)

    def lay(points, view, off=0.3):
        """Drops outline points onto the body. view: front/rear (y, z), side (x, z) of the left side, top (x, y)."""
        o = []
        for p, q in points:
            P, D = {"front": ((260, p, q), (-1, 0, 0)), "rear": ((-40, p, q), (1, 0, 0)), "side": ((p, 80, q), (0, -1, 0)), "top": ((p, q, 90), (0, 0, -1))}[view]
            r, n = hit(P, D)
            if r is not None:
                o.append(r + n * off)
        return o

    def dense(points, step=2.0, closed=False):
        P = [Vector(p) for p in points]
        o = []
        for a, c in zip(P, P[1:] + (P[:1] if closed else [])):
            n = max(1, int((c - a).length / step))
            o += [tuple(a + (c - a) * t / n) for t in range(n)]
        return o if closed else o + [tuple(P[-1])]

    def bead(points, view, r, c="car_trim", closed=False, off=None, n=5):
        q = lay(dense(points, closed=closed), view, r * 0.4 if off is None else off)
        if len(q) > 2:
            kit.tube(c, q, r, n, closed)
    flip = lambda pts, v: [(p, -q) for p, q in pts] if v == "top" else [(-p, q) for p, q in pts]

    def bar(a, e, view, rad, c, back, n=4):
        """A straight-looking slat between two outline points, `back` mm behind the skin."""
        q = lay([a, ((a[0] + e[0]) / 2, (a[1] + e[1]) / 2), e], view, 0)
        if len(q) == 3:
            D = Vector({"front": (1, 0, 0), "rear": (-1, 0, 0), "top": (0, 0, 1)}[view]) * back
            u, v, w = (p - D for p in q)
            m_ = v * 2 - (u + w) / 2
            kit.tube(c, [u * (1 - t) ** 2 + m_ * 2 * t * (1 - t) + w * t * t for t in (0, .25, .5, .75, 1)], rad, n)

    def pane(points, view, off, c, sheet=False, step=3.0):
        """A sheet that follows the body at a distance, filling an outline."""
        from mathutils.geometry import delaunay_2d_cdt
        o = [q[:2] for q in dense([(x, y, 0) for x, y in points], step, True)]
        x0, x1, y0, y1 = min(p[0] for p in o), max(p[0] for p in o), min(p[1] for p in o), max(p[1] for p in o)
        near = lambda x, y: min((x - a) ** 2 + (y - e) ** 2 for a, e in o) > (step * 0.55) ** 2
        g = [(x, y) for x in np.arange(x0 + step / 2, x1, step) for y in np.arange(y0 + step / 2, y1, step) if near(x, y)]
        P, _, T, *_ = delaunay_2d_cdt([Vector(p) for p in o + g], [], [tuple(range(len(o)))], 1, 1e-5)
        dirs = {"front": lambda p: ((260, p[0], p[1]), (-1, 0, 0)), "rear": lambda p: ((-40, p[0], p[1]), (1, 0, 0)), "side": lambda p: ((p[0], 80, p[1]), (0, -1, 0)), "right": lambda p: ((p[0], -80, p[1]), (0, 1, 0)), "top": lambda p: ((p[0], p[1], 90), (0, 0, -1))}[view]
        H = [hit(*dirs(p)) for p in P]
        V = [tuple(h + n * off) if h else (0, 0, 0) for h, n in H]
        F, U, look = [], [], Vector(dirs((0, 0))[1])
        for t in T:
            if all(H[i][0] is not None for i in t):
                a, e, f = (Vector(V[i]) for i in t[:3])
                n = (e - a).cross(f - a)
                t = tuple(t) if n.dot(look) < 0 else tuple(t)[::-1]
                F.append(t)
                U.append([((1 + L - V[i][0]) if view == "side" else 1 + V[i][0], (65.5 if view == "side" else 131.5) - V[i][2]) if view in ("side", "right") else (1 + V[i][0], 178 - V[i][1]) if view == "top" else (46 + V[i][1], 289 - V[i][2]) if view == "front" else (138 - V[i][1], 289 - V[i][2]) for i in t])
        if sheet:
            put_uv(V, F, U, c)
        else:
            kit.put(c, V, F)

    def pair(points, view, r, c="car_trim", closed=False, off=None):
        bead(points, view, r, c, closed, off), bead(flip(points, view), view, r, c, closed, off)

    with kit.at(M=Matrix.Scale(size / 1000, 4) @ Matrix.Translation((-L / 2, 0, 0))):
        put_uv(*template(b, fine))
        # floor, splitter with its lip, side skirts with winglets, diffuser
        nose = [(196, -44), (207, -44.5), (214, -41.5), (218.5, -34), (220, -20), (220, 20), (218.5, 34), (214, 41.5), (207, 44.5), (196, 44)]
        slab(nose, 7.4, 8.5)
        slab([(x - 1.2, y * 0.985) for x, y in nose], 8.5, 9.3)
        slab([(24, -33), (200, -33), (200, 33), (24, 33)], 7.6, 8.6)
        for q in (-1, 1):
            slab([(76, q * 33), (165, q * 33), (165, q * 42.6), (160, q * 44), (82, q * 44), (76, q * 42.6)], 7.0, 8.4)
            hull([(76, 7), (92, 7), (84, 13.5), (76, 15)], q * 43.4 - 0.5, q * 43.4 + 0.5)
        slab([(6, -37), (26, -37), (26, 37), (6, 37)], 8, 9.4)
        if fine:
            for y in (-30, -20, -10, 0, 10, 20, 30):
                hull([(5, 7.2), (24, 7.2), (24, 15), (10, 15), (5, 11)], y - 0.5, y + 0.5)
            for q in (-1, 1):
                for z, e in ((14.5, 0), (20.5, -2)):  # dive planes
                    P = lay([(x, z + (208 - x) * 0.16) for x in np.linspace(197, 211 + e, 6)], "side", -0.5)
                    V = [(p.x, q * p.y, p.z + h) for p in P for h in (0, 0.7)] + [(p.x, q * (p.y + 4.2 * math.sin(math.pi * (0.15 + 0.75 * i / 5))), p.z + h) for i, p in enumerate(P) for h in (0, 0.7)]
                    n = len(P)
                    F = [(2 * i + h, 2 * i + 2 + h, 2 * n + 2 * i + 2 + h, 2 * n + 2 * i + h) for i in range(n - 1) for h in (0, 1)] + [(2 * n + 2 * i, 2 * n + 2 * i + 2, 2 * n + 2 * i + 3, 2 * n + 2 * i + 1) for i in range(n - 1)]
                    kit.put("car_trim", V, F)
                for y in (10, 14.6):  # twin exhausts
                    kit.tube("car_disc", [(26, q * y, 12.4), (6.4, q * y, 12.4)], 2.0, 14)
                    kit.cyl("car_trim", (6.6, q * y, 12.4), (6.1, q * y, 12.4), 1.5, n=14)
        # wing: a cambered blade with a lip, end plates, swan-neck struts
        n = 7 if fine else 4
        t = np.linspace(0, 1, n)
        up = [(2 + 17 * a, 59.7 + 1.5 * math.sin(math.pi * a * 0.9) + 0.6 * a) for a in t]
        lo = [(2 + 17 * a, 58.7 + 0.3 * math.sin(math.pi * a) + 0.9 * a) for a in t[::-1]]
        prof = up + lo
        k = len(prof)
        V = [(x, y, z) for y in (-37.2, 37.2) for x, z in prof]
        F = [(j, (j + 1) % k, k + (j + 1) % k, k + j)[::-1] for j in range(k)]
        ux, uy, uw, uh = WING_AT
        U = [[(ux + uw * (V[i][1] + 37.2) / 74.4, uy + uh * min(1, max(0, (V[i][0] - 2) / 17))) if j < n - 1 else PLAIN["black"] for i in q] for j, q in enumerate(F)]
        a = sum(prof[j][0] * prof[(j + 1) % k][1] - prof[(j + 1) % k][0] * prof[j][1] for j in range(k))
        put_uv(V, F if a > 0 else [f[::-1] for f in F], U if a > 0 else [u[::-1] for u in U])
        kit.box("car_trim", 1.6, 2.3, -37.2, 37.2, 58.7, 61.6)
        for q in (-1, 1):
            hull([(0.2, 53), (3, 50.6), (13, 51.4), (19.6, 55), (20.2, 61), (17, 63.4), (4, 63.4), (0.2, 61.6)], q * 37.6 - 0.55, q * 37.6 + 0.55, "end")
            base = lay([(30, 21), (37, 21)], "top", -1)
            zb = min(p.z for p in base) if len(base) else 45
            c = [(25, zb), (24, 53), (21.6, 60), (18.4, 63.2), (13.4, 63.8), (10.4, 62.2), (10.6, 61), (13.6, 61.4), (17, 60.4), (19.6, 57), (22, 50.4), (30, 47.8), (36.5, zb - 0.4)][::-1]
            hull(c, q * 21 - 0.8, q * 21 + 0.8)
        # mirrors: arm, shell, glass
        xm = d["xw"] - 13
        for q in (-1, 1):
            foot = lay([(xm + 1, 44.2)], "side", -0.5)
            y0 = foot[0].y if foot else 36
            k = 14 if fine else 8
            R = [(0.0, 0.05), (0.7, 0.62), (2.2, 0.95), (4.6, 1.0), (6.4, 0.86), (7.6, 0.5), (8.0, 0.05)]
            V = [(xm - 0.6 + (3.4 if math.cos(2 * math.pi * j / k) > 0 else 1.5) * f * math.cos(2 * math.pi * j / k), q * (y0 + 1.8 + e), 48.0 + 2.5 * f * math.sin(2 * math.pi * j / k)) for e, f in R for j in range(k)]
            F = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(len(R) - 1) for j in range(k)]
            put_uv(V, F if q < 0 else [f[::-1] for f in F], [[PLAIN["mirror"]] * 4 for _ in F])
            kit.tube("car_trim", [(xm + 1.5, q * (y0 - 1.5), 44), (xm + 0.8, q * (y0 + 1.6), 45.2), (xm, q * (y0 + 3.4), 46.6)], 0.8, 6)
            if fine:
                kit.quad("car_disc", *[(xm - 2.15, q * (y0 + 1.8 + a), z) for a, z in ((1.4, 46.5), (6.4, 46.7), (6.6, 49.3), (1.8, 49.7))][::q])
        if fine:
            g = PANES[b]
            # lips round the wheel arches, in the colour of the body
            for x in WHEELS:
                for q in (-1, 1):
                    V, F, U = [], [], []
                    A = np.linspace(-0.10, math.pi + 0.10, 30)
                    for a in A:
                        for r, o in ((WR + 5.6, -0.15), (WR + 4.0, 0.95), (WR + 2.4, 0.95), (WR + 2.1, -1.2)):
                            px, pz = x + r * math.cos(a), WZ + 0.6 + r * math.sin(a)
                            h, _ = hit((x + (WR + 5.8) * math.cos(a), 80, max(9, WZ + 0.6 + (WR + 5.8) * math.sin(a))), (0, -1, 0))
                            V.append((px, q * ((h.y if h else 42) + o), max(7.4, pz)))
                    for i in range(len(A) - 1):
                        for j in range(3):
                            f = (i * 4 + j, i * 4 + j + 1, i * 4 + 5 + j, i * 4 + 4 + j)
                            f = f if q > 0 else f[::-1]
                            F.append(f), U.append([PLAIN["black"]] * 4 if j == 2 else [((1 + L - V[v][0]) if q > 0 else 1 + V[v][0], (65.5 if q > 0 else 131.5) - V[v][2]) for v in f])
                    put_uv(V, F, U)
            # seals round the glass, wipers, aerial, catches, tow straps
            xw, xr0, xr1, xt = d["xw"], d["xr0"], d["xr1"], d["xt"]
            for q in (-1, 1):
                s = lambda p: [(x, q * y) for x, y in p]
                bead(s([(xw + 5, 3 if q > 0 else 24), (xw + 2.6, 12 if q > 0 else 16), (xw - 8, 21 if q > 0 else 4)]), "top", 0.42, off=1.0)
                bead(s([(xw - 1, 15 if q > 0 else 14), (xw - 14, 22 if q > 0 else 3)]), "top", 0.34, off=0.55)
            r = lay([(xr1 + 8, 0)], "top", 0)
            if r:
                kit.tube("car_trim", [tuple(r[0]), (r[0].x - 3, 0, r[0].z + 2.0), (r[0].x - 8, 0, r[0].z + 2.6)], [0.9, 0.6, 0.25], 6)
            f = lay([(-26, 13)], "front", 0.4)
            if f:
                kit.tube("car_red", [tuple(f[0]), (f[0].x + 3.2, -26, 12.6), (f[0].x + 3.4, -26, 10.6), (f[0].x + 0.4, -26, 10)], 0.7, 6)
            # panes of real glass in rubber, over the painted ones
            for v, o in windows(b):
                for q in (1, -1) if v == "side" else (1,):
                    view = v if q > 0 else "right"
                    pane(o, view, 0.22, "car_glass_" + name, True, 4.0)
                    if v == "side" and q < 0:
                        kit.tube("car_trim", [(p.x, -p.y, p.z) for p in lay(dense(o, 3.0, True), "side", 0.16)], 0.42, 4, True)
                    else:
                        kit.tube("car_trim", lay(dense(o, 3.0, True), v, 0.16), 0.42, 4, True)
            # behind the openings: mesh with the painted pattern, slats in the bonnet
            for q in (-1, 1):
                for o in DUCT[b][1 if b == "M" else 0:]:
                    pane([(q * y, z) for y, z in o], "front", -1.3, m, True)
                    bead([(q * y, z) for y, z in o], "front", 0.26, closed=True, off=0.05)
                pane([(q * y, z) for y, z in REAR_IN], "rear", -1.0, m, True)
                (ax, ay), (bx, by), (cx, cy), (dx, dy) = louvre(b)
                for k in range(1, 5):
                    t = k / 5
                    bar((ax + (bx - ax) * t, q * (ay + (by - ay) * t + 0.3)), (dx + (cx - dx) * t, q * (dy + (cy - dy) * t - 0.3)), "top", 0.45, "car_trim", 0.5)
            for q in (-1, 1):  # catches on the bonnet and the boot
                for x, y in ((202, 13), (xt - 14, 24)):
                    p = lay([(x, q * y)], "top", 0)
                    if p:
                        kit.cyl("car_disc", p[0], p[0] + Vector((0, 0, 0.55)), 0.95, 0.8, 12)
                h, _ = hit((g[1] + 8, 80, 37.8), (0, -1, 0))
                if h:  # door handles
                    kit.tube("car_trim", [(g[1] + 4, q * (h.y + 0.1), 37.8), (g[1] + 5, q * (h.y + 0.9), 37.8), (g[1] + 10, q * (h.y + 0.9), 37.8), (g[1] + 11, q * (h.y + 0.1), 37.8)], 0.5, 6)
            # emblem on the grille of B, the towing eye at the back, the rain light
            if b == "B":
                p, no = hit((260, 0, 21.5), (-1, 0, 0))
                kit.cyl("car_trim", p - Vector((1.5, 0, 0)), p + Vector((0.3, 0, 0)), 3.1, n=20), pane([(2.5 * math.cos(a), 21.5 + 2.5 * math.sin(a)) for a in np.linspace(0, 6.283, 16, endpoint=False)], "front", 0.45, m, True)
            f = lay([(26, 15.5)], "rear", 0.2)
            if f:
                kit.tube("car_red", [tuple(f[0]), (f[0].x - 3.0, 26, 14.6), (f[0].x - 3.2, 26, 12.4), (f[0].x - 0.2, 26, 11.6)], 0.7, 6)
            kit.box("car_trim", 5.2, 9, -5.4, 5.4, 11.2, 15.2, 0.4), kit.box("car_tail", 4.7, 5.6, -4.6, 4.6, 11.9, 14.5, 0.3)
            # lamps: daylight line, projector; grilles: frames and bars; tail lamps
            lamp = {"M": ([(17.5, 27.6), (22, 26.6), (30, 27.2), (37, 30.6), (40, 34.6)], (28, 30)), "B": ([(21, 26.4), (27, 25), (35, 27.6), (38, 32)], (30, 28.6)),
                    "F": ([(16, 26.6), (24, 25.4), (32, 27.8), (37, 32)], (26, 28.4)), "G": ([(24, 29.6), (28, 28.2), (35, 29.6), (39, 34.6)], (31.5, 31.4))}[b]
            pair(lamp[0], "front", 0.42, "car_lens", off=-0.5)
            for q in (-1, 1):
                o = LAMP[b]
                pane([(q * y, z) for y, z in o], "front", -2.4, "car_trim")
                cy, cz = lamp[1]
                for e, rr in ((0, 2.35), (4.9, 1.9)):  # two bowls, each with its lens
                    p, _ = hit((260, q * (cy + e), cz + e * 0.16), (-1, 0, 0))
                    if p:
                        with kit.at(M=Matrix.Translation(p - Vector((2.7, 0, 0))) @ Matrix.Rotation(math.pi / 2, 4, "Y")):
                            kit.lathe("car_chrome", [(rr * 0.45, 0), (rr * 0.72, 0.5), (rr * 0.92, 1.3), (rr, 2.2), (rr * 1.10, 2.2), (rr * 1.10, 0)], n=16)
                            kit.lathe("car_lens", [(rr * 0.58, 0.5), (rr * 0.52, 1.1), (rr * 0.30, 1.5), (0, 1.65)], n=14)
                y0 = min(y for y, _ in o)
                for k in range(4):  # ribs beside them
                    y = cy - 3.5 - k * 1.15
                    if y > y0 + 2.2:
                        bead([(q * y, cz - 1.7), (q * (y - 0.5), cz + 1.4)], "front", 0.26, "car_chrome", off=-1.5, n=4)
                pane([(q * y, z) for y, z in o], "front", 0.10, "car_clear", step=2.4)
                bead([(q * y, z) for y, z in o], "front", 0.30, closed=True, off=0.05)
            if b == "M":
                for q in (-1, 1):
                    e = [(q * 1.4, 32), (q * 12, 32), (q * 15, 28), (q * 14.5, 21), (q * 10.5, 11), (q * 1.4, 11)]
                    bead(e, "front", 0.55, closed=True)
                    for k in range(5):
                        bar((q * (2.5 + 2.4 * k), 31.4 - (k == 4) * 1.4), (q * (2.3 + 1.6 * k), 11.8), "front", 0.38, "car_disc" if k % 2 else "car_trim", 0.9)
            if b == "B":
                bead([(-19, 26), (-16, 29), (0, 30), (16, 29), (19, 26), (15, 14), (0, 13), (-15, 14)], "front", 0.6, closed=True)
                for k in range(-7, 8):
                    bar((k * 2.05, 14.2 + abs(k) * 0.10), (k * 2.35, 28.9 - abs(k) * 0.14), "front", 0.46, "car_disc", 0.7)
            if b == "F":
                bead([(-12, 19), (12, 19), (15, 10.5), (-15, 10.5)], "front", 0.45, closed=True)
                for z in (12.6, 14.8, 17):
                    bead([(-14.6 + (z - 10.5) * 0.35, z), (14.6 - (z - 10.5) * 0.35, z)], "front", 0.34, off=-0.7)
            if b == "G":
                bead([(-21, 30), (21, 30), (25, 23), (22, 10.6), (-22, 10.6), (-25, 23)], "front", 0.65, closed=True)
                for z in (14, 16.6, 19.2, 21.8, 24.4):
                    bead([(-22 - (z - 10.6) * 0.22, z), (22 + (z - 10.6) * 0.22, z)], "front", 0.36, off=-0.8)
                bead([(-22.6, 26.4), (22.6, 26.4)], "front", 0.36, off=-0.8)
                for k in range(-4, 5):
                    bar((k * 4.8, 11), (k * 4.8, 29.6), "front", 0.26, "car_trim", 1.2)
            if b == "G":
                for q in (-1, 1):
                    for y in (20.5, 31):
                        p, no = hit((-40, q * y, 33.5), (1, 0, 0))
                        if p:
                            kit.tube("car_trim", [p + Vector((-0.3, 4.1 * math.cos(a), 4.1 * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)], 0.55, 6, True)
                            kit.cyl("car_tail", p + Vector((0.5, 0, 0)), p + Vector((-0.7, 0, 0)), 3.4, 2.7, 22)
            else:
                z = {"M": 33, "B": 31.5, "F": 34}[b]
                pair([(17, z + 1.6), (27, z + 1.8), (38, z + 1.2)], "rear", 0.75, "car_tail", off=0.2)
                pair([(15, z), (17, z + 3.4), (39, z + 3), (39, z - 2.6), (28, z - 1.2)], "rear", 0.32, closed=True)
        if wheels:
            for x in WHEELS:
                for q in (-1, 1):
                    with kit.at(x, q * WHEEL_Y, WZ, 0 if q > 0 else 180):
                        wheel(fine)


def carton(size=1.0):
    """The box it is sold in, 250 x 125 x 130 mm, long side to the south, standing on z = 0."""
    import kit
    if "carton" not in kit.MATS:
        kit.mat("carton", (1, 1, 1), rough=0.45, tex="carton.jpg")
    x, y, z = 0.125, 0.0625, 0.13
    q = lambda u0, v0, u1, v1: ((u0, 1 - v1), (u1, 1 - v1), (u1, 1 - v0), (u0, 1 - v0))
    front, top, end = q(0, 0, 250 / 375, 130 / 255), q(0, 130 / 255, 250 / 375, 1), q(250 / 375, 0, 1, 130 / 255)
    with kit.at(scale=size):
        kit.quad("carton", (-x, -y, 0), (x, -y, 0), (x, -y, z), (-x, -y, z), front)
        kit.quad("carton", (x, y, 0), (-x, y, 0), (-x, y, z), (x, y, z), front)
        kit.quad("carton", (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z), top)
        kit.quad("carton", (x, -y, 0), (x, y, 0), (x, y, z), (x, -y, z), end)
        kit.quad("carton", (-x, y, 0), (-x, -y, 0), (-x, -y, z), (-x, y, z), end)
