"""Blender: models the small people - body, clothes, hair and shoes each as one smooth skin - and keeps them in data/people.npz.

Full size in metres, facing -y, feet (or seat) at z = 0. props.py sets them up at 1:21.
Run: Blender -b --factory-startup -P people.py"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree, noise

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = Vector


def ell(c, r):
    """Points of an ellipsoid."""
    r = (r, r, r) if isinstance(r, (int, float)) else r
    return [V3((c[0] + r[0] * math.sin(p) * math.cos(t), c[1] + r[1] * math.sin(p) * math.sin(t), c[2] + r[2] * math.cos(p))) for p in np.linspace(0, math.pi, 9) for t in np.linspace(0, 2 * math.pi, 13)[:-1]]


def shade(V, me):
    """Normals of the fine surface me at the points V of its reduced copy, so that few triangles still look round."""
    t = kdtree.KDTree(len(me.vertices))
    for i, v in enumerate(me.vertices):
        t.insert(v.co, i)
    t.balance()
    out = []
    for p in V:
        q = V3((0, 0, 0))
        for _, i, d in t.find_n(V3(p), 5):
            q += me.vertices[i].normal / (d + 2e-4)
        out.append(q.normalized())
    return np.array(out, np.float32)


def cut(me, planes, keep, out, tris):
    """A patch of the fine surface me, cut clean along planes (point, normal); keep(p) picks the faces, out lifts it."""
    bm = bmesh.new()
    bm.from_mesh(me)
    for a, n in planes:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=a, plane_no=n, dist=1e-5)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f.calc_center_median())], context="FACES")
    bm.normal_update()
    N = {v: v.normal.copy() for v in bm.verts}
    for v, n in N.items():
        v.co += n * out
    q = bpy.data.meshes.new("c")
    bm.to_mesh(q)
    ob = bpy.data.objects.new("c", q)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio, m.use_collapse_triangulate = min(1, tris / sum(len(p.vertices) - 2 for p in q.polygons)), True
    bpy.context.view_layer.update()
    e = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    V = np.array([v.co for v in e.vertices], np.float32)
    t = V, np.array([p.vertices for p in e.polygons], np.int32), shade(V, q)
    bpy.data.objects.remove(ob)
    return t


def skin(hulls, tris, voxel=.012, smooth=6, folds=0.0, seed=0, fine=None):
    """Every hull is a list of balls under one tight skin; all of them melt into one shape."""
    bm = bmesh.new()
    for h in hulls:
        b = bmesh.new()
        for c, r in h:
            for p in ell(c, r):
                b.verts.new(p)
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-6)
        q = bmesh.ops.convex_hull(b, input=b.verts)
        bmesh.ops.delete(b, geom=list({g for g in q["geom_interior"] + q["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
        me = bpy.data.meshes.new("h")
        b.to_mesh(me)
        bm.from_mesh(me)
        b.free()
    me = bpy.data.meshes.new("s")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("s", me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("r", "REMESH")
    m.mode, m.voxel_size = "VOXEL", voxel
    m = ob.modifiers.new("s", "SMOOTH")
    m.factor, m.iterations = .5, smooth
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    if folds:  # creases of cloth
        me2.update()
        for v in me2.vertices:
            p = V3((v.co.x * 9, v.co.y * 9, v.co.z * 15 + 3 * v.co.x + seed * 7.1))
            v.co += v.normal * folds * (noise.noise(p) + .5 * (1 - abs(noise.noise(p * 2.1)) * 2))
    ob.modifiers.clear()
    ob.data = me2
    n = sum(len(p.vertices) - 2 for p in me2.polygons)
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio, m.use_collapse_triangulate = min(1, tris / n), True
    bpy.context.view_layer.update()
    me3 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    W = np.array([v.co for v in me3.vertices], np.float32)
    out = (W, np.array([p.vertices for p in me3.polygons], np.int32), shade(W, me2))
    if fine is not None:
        fine.append(me2)
    bpy.data.objects.remove(ob)
    return out


# ---- heads: a ball pushed into shape by a height map of the face -------------------------------------------
G = lambda v, w: np.exp(-(v / w) ** 2)


def relief(x, z, girl=False):
    """How far the face stands forward of the plain skull at (x, z), in metres from the middle of the head."""
    a = np.abs(x)
    nose = np.interp(z, [-.046, -.040, -.035, -.029, -.022, 0, .018, .032], [0, .003, .015, .0225, .0215, .0125, .0055, 0])
    f = nose * G(x, np.interp(z, [-.035, 0, .03], [.0098, .0072, .0085])) * (.88 if girl else 1)
    f += (.0025 if girl else .0050) * G(a - .028, .022) * G(z - .027, .0075) - .0135 * G(a - .031, .0150) * G(z - .008, .0105)
    f += .0065 * G(a - .0125, .0050) * G(z + .0315, .0060) + .0055 * G(a - .044, .016) * G(z + .012, .014) - .0030 * G(a - .044, .014) * G(z + .054, .016)
    f += .0060 * G(x, .026) * G(z + .062, .014) + .0032 * G(x, .017) * G(z + .0565, .0036) + .0038 * G(x, .0145) * G(z + .0690, .0042) - .0045 * G(x, .0210) * G(z + .0628, .0018)
    return f + (.0065 if girl else .0095) * G(x, .017) * G(z + .096, .012) - .0030 * G(x, .017) * G(z + .080, .006)


def skull(d, girl=False):
    """Unit directions (n x 3) -> points of the head without the face."""
    x, y, z = (d * (.0735, .094, .114)).T
    low = np.clip((-z - .005) / .105, 0, 1)
    x = x * (1 - (.34 if girl else .26) * low ** 1.4) * (1 - .05 * np.clip(z / .11, 0, 1))
    y = np.where(y < 0, -.090 * (np.abs(y) / .094) ** .80, y * (1 - .42 * low) * 1.03)
    return np.c_[x, y, z]


def ball(nu=96, nv=84):
    t, p = np.meshgrid(np.linspace(0, 2 * np.pi, nu, endpoint=False), np.linspace(0, np.pi, nv))
    d = np.c_[(np.sin(p) * np.sin(t)).ravel(), (-np.sin(p) * np.cos(t)).ravel(), np.cos(p).ravel()]
    return d, [(i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + (j + 1) % nu, (i + 1) * nu + j)[::-1] for i in range(nv - 1) for j in range(nu)]


def fewer(V, F, tris):
    me = bpy.data.meshes.new("d")
    me.from_pydata([tuple(v) for v in V], [], F)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("d", me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio, m.use_collapse_triangulate = min(1, tris / sum(len(p.vertices) - 2 for p in me.polygons)), True
    bpy.context.view_layer.update()
    lo = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    W = np.array([v.co for v in lo.vertices], np.float32)
    t = W, np.array([p.vertices for p in lo.polygons], np.int32), shade(W, me)
    bpy.data.objects.remove(ob)
    return t


def head(c, tilt, tone, hair, style, hat, girl, seed):
    """Head with eyes, lids, brows, lips, ears and hair; c is its middle, tilt how far it looks down."""
    rng, P = np.random.default_rng(seed), {}
    turn = Matrix.Translation(c) @ Matrix.Rotation(rng.uniform(-.30, .30), 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
    move = lambda V: np.array([turn @ V3(v) for v in np.asarray(V, float)], np.float32)
    d, F = ball()
    K = skull(d, girl)
    front = np.clip(-K[:, 1] / .045, 0, 1) ** .7
    V = K.copy()
    V[:, 1] -= relief(K[:, 0], K[:, 2], girl) * front
    parts = [fewer(V, F, 640)]

    def add(q, V, F, N=None):
        P.setdefault(q, []).append((np.asarray(V, np.float32), np.asarray(F, np.int32), N))
    face = lambda x, z, o=0.0: (x, float(-.090 * max(0, 1 - (z / .114) ** 2 - (x / (.0735 * (1 - (.34 if girl else .26) * max(0, (-z - .005) / .105) ** 1.4))) ** 2) ** .40 - relief(np.float64(x), np.float64(z), girl)) - o, z)
    skins = []
    for s in (-1, 1):
        e = np.array((s * .0305, face(s * .0305, .008)[1] + .0088, .008))  # eyeball, iris, lids
        n, m = 10, 6
        for q, r0, a0, a1, tl in (("#white", .0118, 0, math.pi / 2, 0), ("#hair1", .0121, 0, .50, 0), ("#black", .0123, 0, .24, 0)):
            A = [a0 + (a1 - a0) * i / (m if q == "#white" else 2) for i in range((m if q == "#white" else 2) + 1)]
            W = [e + r0 * np.array((math.sin(a) * math.cos(t), -math.cos(a), math.sin(a) * math.sin(t))) for a in A for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
            T = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(A) - 1) for j in range(n)]
            add(q, W, [(a, b, c_) for a, b, c_, _ in T] + [(a, c_, d_) for a, _, c_, d_ in T])
        for lo, hi in ((.36, 1.75), (-1.05, -.60)):  # upper and lower lid: strips of a slightly larger ball
            B, C = np.linspace(-1.12, 1.12, 8), np.linspace(lo, hi, 4)
            W = [e + (.0134 if lo > 0 else .0127) * np.array((math.sin(b) * math.cos(a_ * .9), -math.cos(b) * math.cos(a_), math.sin(a_))) for a_ in C * .85 for b in B]
            T = [(i * 8 + j, i * 8 + j + 1, i * 8 + 9 + j, i * 8 + 8 + j) for i in range(3) for j in range(7)]
            skins.append((W, [(a, b, c_) for a, b, c_, _ in T] + [(a, c_, d_) for a, _, c_, d_ in T], None))
        B = [face(s * x, z, .0016) for x, z in ((.014, .0245), (.022, .0285), (.032, .0300), (.041, .0275), (.047, .0225))]  # brow
        W = [np.add(p, (0, o, h * w)) for p, w in zip(B, (.8, 1, 1, .8, .3)) for o, h in ((0, .0026), (-.0012, 0), (0, -.0024))]
        T = [(i * 3 + j, i * 3 + j + 1, i * 3 + 4 + j, i * 3 + 3 + j) for i in range(4) for j in range(2)]
        add("#" + ("hair1" if hair == "hair1" else hair), W, [(a, b, c_) for a, b, c_, _ in T] + [(a, c_, d_) for a, _, c_, d_ in T])
        n = 10  # ear: rim, bowl
        W = [np.add((s * .0725, .006, -.010), (s * (o + .004 * math.cos(t)), .017 * k * math.cos(t) + .004 * math.sin(t), .0300 * k * math.sin(t) * (1.08 if math.sin(t) > 0 else .92))) for k, o in ((.62, -.004), (.96, .012), (1.0, .014), (.86, .015), (.55, .006), (.0, .004)) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
        T = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(5) for j in range(n)]
        skins.append((W, [(a, b, c_) for a, b, c_, _ in T] + [(a, c_, d_) for a, _, c_, d_ in T], None))
    X, Z = np.linspace(-1, 1, 9), (-.0535, -.0580, -.0622, -.0630, -.0680, -.0735)
    W = [face(x * .0215, -.0622 + (z + .0622) * (1 - x * x) ** .55, (.0012 if i not in (2, 3) else .0002) * (1 - x * x) - .0006 * x * x) for i, z in enumerate(Z) for x in X]
    T = [(i * 9 + j, i * 9 + j + 1, i * 9 + 10 + j, i * 9 + 9 + j) for i in range(5) for j in range(8)]
    add("#lips", W, [(a, b, c_) for a, b, c_, _ in T] + [(a, c_, d_) for a, _, c_, d_ in T])
    for W, T, N in [parts[0]] + skins:
        add("#" + tone, W, T, N)
    if style != "bald":  # hair grows from the skull above a hairline, combed in strands
        x, y, z = K.T
        line = np.interp(y, [-.09, -.075, -.045, -.010, .010, .04, .10], [.066, .064, .050, .012, -.020, -.058, -.072] if not girl else [.070, .067, .046, .004, -.030, -.075, -.090]) - (.012 * np.abs(x) / .07 if not girl else 0)
        line = line + np.array([noise.noise(V3((a * 90, b * 40, c_ * 20 + seed))) for a, b, c_ in K]) * .010
        m = np.clip((z - line) / .022, 0, 1)
        part_ = x - (.022 if seed % 2 else -.022)  # locks run from the parting to the back
        strand = np.array([noise.noise(V3((a * 62 + 9 * b, b * 13, c_ * 24 + seed))) for a, b, c_ in np.c_[part_, y, z]]) * .0105 + np.array([noise.noise(V3((a * 150, b * 22, c_ * 40 + seed))) for a, b, c_ in K]) * .0040
        if not hat:
            strand = strand - .0050 * G(part_, .0045) * (z > .05) * (y < .05)
        thick = (.0045 if hat else (.016 if not girl else .014)) * np.sqrt(m) * (1 + .35 * np.clip(z / .11, 0, 1)) + strand * m
        N = K / np.linalg.norm(K, axis=1)[:, None]
        H = K + N * np.maximum(thick, -.002)[:, None]
        H[:, 1] -= relief(x, z, girl) * front * (m < .5)
        keep = m > 0
        add("#" + hair + "|hair", *fewer(H, [f for f in F if keep[list(f)].any()], 130 if hat else 330))
        for q in tails(style, hair, seed):
            add("#" + hair + "|hair", *q)
    if hat:
        x, y, z = K.T
        m = np.clip((z - (.040 + .10 * np.clip(-y, -.1, .05) * .15)) / .012, 0, 1)
        N = K / np.linalg.norm(K, axis=1)[:, None]
        seam = .0012 * np.clip(np.cos(np.arctan2(x, y) * 6) * 12 - 10.8, 0, 1)
        H = K * (1, 1, 1.02) + N * (.0135 * np.sqrt(m) - seam)[:, None]
        add("#" + hat + "|hat", *fewer(H, [f for f in F if (m > 0)[list(f)].any()], 130))
        B, W = np.linspace(-1, 1, 9), []
        for o, dz in ((0, 0), (.5, .001), (1, -.004)):  # the peak, curved down at its sides
            W += [(.066 * b * (1 - .16 * o), -.090 * math.sqrt(max(0, 1 - (.80 * b) ** 2)) - .004 - .058 * o * math.sqrt(1 - .70 * b * b), .046 - .012 * b * b - .010 * o + dz) for b in B]
        W += [(a, b, c_ - .0028) for a, b, c_ in W]
        T = [(k * 9 + j, k * 9 + j + 1, k * 9 + 10 + j, k * 9 + 9 + j) for k in (0, 1) for j in range(8)]
        T = T + [tuple(v + 27 for v in f[::-1]) for f in T] + [(18 + j, 19 + j, 46 + j, 45 + j) for j in range(8)]
        add("#" + hat + "|hat", W, [(a, b, c_) for a, b, c_, _ in T] + [(a, c_, d_) for a, _, c_, d_ in T])
        add("#" + hat + "|hat", *fewer(np.array([(.006 * a, .006 * b, .1305 + .003 * c_) for a, b, c_ in ball(10, 6)[0]]), ball(10, 6)[1], 60))
    out = {}
    for q, L in P.items():
        n, A, B, C = 0, [], [], []
        for W, T, N in L:  # a normal of zero: work it out from the triangles
            A.append(move(W)), B.append(np.asarray(T, np.int32) + n), C.append(np.zeros((len(W), 3), np.float32) if N is None else np.array([turn.to_3x3() @ V3(v) for v in N], np.float32))
            n += len(W)
        out[q] = np.concatenate(A), np.concatenate(B), np.concatenate(C)
    return out


def tails(style, hair, seed):
    R = []
    if style == "long":
        R = [[(V3((0, .046, .0)), (.086, .060, .08)), (V3((0, .078, -.20)), (.082, .030, .06))], [(V3((-.070, .004, -.01)), (.016, .042, .06)), (V3((-.076, .028, -.16)), (.020, .032, .05))], [(V3((.070, .004, -.01)), (.016, .042, .06)), (V3((.076, .028, -.16)), (.020, .032, .05))]]
    if style == "bun":
        R = [[(V3((0, .098, .062)), (.036, .030, .036))], [(V3((0, .084, .050)), .022)]]
    if style == "tail":
        R = [[(V3((0, .094, .030)), .024), (V3((0, .132, -.04)), .026)], [(V3((0, .132, -.04)), .026), (V3((0, .128, -.17)), .012)]]
    if R:
        yield skin(R, 120, .008, 2, .0060, seed + 2)


HAND = .034
# joints: hip height, lean of the trunk (forward), knees, ankles, elbows, hands; left is -x
POSE = {
    "sit": dict(hip=.13, lean=.06, knee=((-.15, -.45, .17), (.15, -.45, .17)), ankle=((-.15, -.43, -.27), (.16, -.42, -.27)), elbow=((-.27, -.10, .42), (.27, -.10, .42)), hand=((-.15, -.34, .25), (.15, -.34, .25))),
    "watch": dict(hip=.13, lean=.20, knee=((-.17, -.45, .17), (.17, -.45, .17)), ankle=((-.16, -.40, -.27), (.17, -.46, -.27)), elbow=((-.22, -.34, .27), (.22, -.34, .27)), hand=((-.04, -.46, .40), (.03, -.47, .37))),
    "phone": dict(hip=.13, lean=.10, knee=((-.13, -.45, .17), (.14, -.45, .17)), ankle=((-.13, -.42, -.27), (.10, -.52, -.25)), elbow=((-.25, -.16, .36), (.25, -.16, .36)), hand=((-.05, -.38, .46), (.05, -.38, .46))),
    "cheer": dict(hip=.13, lean=.0, knee=((-.18, -.44, .17), (.17, -.45, .17)), ankle=((-.18, -.36, -.27), (.18, -.38, -.27)), elbow=((-.34, -.06, .82), (.33, -.08, .80)), hand=((-.27, -.10, 1.08), (.30, -.14, 1.05))),
    "clap": dict(hip=.13, lean=.04, knee=((-.15, -.45, .17), (.15, -.45, .17)), ankle=((-.14, -.42, -.27), (.15, -.41, -.27)), elbow=((-.28, -.17, .43), (.28, -.17, .43)), hand=((-.035, -.36, .56), (.035, -.36, .57))),
    "stand": dict(hip=.93, lean=.02, knee=((-.11, -.03, .50), (.13, -.05, .50)), ankle=((-.12, .02, .09), (.16, -.02, .09)), elbow=((-.27, .03, 1.15), (.28, -.02, 1.15)), hand=((-.25, -.10, .92), (.14, -.25, 1.10))),
    "arms": dict(hip=.93, lean=.0, knee=((-.12, -.03, .50), (.13, -.03, .50)), ankle=((-.15, .02, .09), (.16, .02, .09)), elbow=((-.26, -.09, 1.17), (.26, -.09, 1.17)), hand=((.10, -.21, 1.21), (-.10, -.19, 1.17))),
    "kneel": dict(hip=.50, lean=.24, knee=((-.13, -.34, .50), (.14, -.06, .06)), ankle=((-.14, -.30, .09), (.14, .36, .07)), elbow=((-.24, -.36, .66), (.23, -.38, .66)), hand=((-.10, -.60, .56), (.12, -.60, .52))),
    "flag": dict(hip=.93, lean=.02, knee=((-.13, -.03, .50), (.13, -.05, .50)), ankle=((-.17, .02, .09), (.17, -.02, .09)), elbow=((-.27, .02, 1.15), (.35, -.12, 1.47)), hand=((-.24, -.10, .92), (.40, -.26, 1.70)))}


def person(pose, top, legs, tone, hair, style="short", sleeve="short", hat=None, vest=None, girl=False, shoes="dark", seed=0, tall=1.0):
    q = POSE[pose]
    sit = q["hip"] < .3
    h, ln = q["hip"], q["lean"]
    up = lambda x, y, z: (x, y - ln * z / .5, h + z * math.cos(ln))  # a point of the trunk
    k = .92 if girl else 1.0
    P = {}
    # trousers
    L = [[(up(-.06, 0, .0), (.105 * k, .098, .09)), (up(.06, 0, .0), (.105 * k, .098, .09))], [(up(-.05, 0, 0), (.09, .09, .08)), (up(.05, 0, 0), (.09, .09, .08)), (up(-.04, 0, .11), (.10 * k, .085, .05)), (up(.04, 0, .11), (.10 * k, .085, .05))]]
    for s, kn, an in zip((-1, 1), q["knee"], q["ankle"]):
        L += [[(up(s * .078, 0, -.01), .086), (kn, .060)], [(kn, .060), (V3(kn).lerp(V3(an), .35), .057), (V3(an) + V3((0, 0, .03)), .047)]]
    P["#" + legs + "|legs"] = skin(L, 380, .011, 3, .0052, seed)
    # shirt or jacket, with collar
    w = .150 if girl else .172
    T = [[(up(-.05, 0, .06), (.105, .100, .05)), (up(.05, 0, .06), (.105, .100, .05)), (up(-.05, -.005, .30), (.105, .105, .06)), (up(.05, -.005, .30), (.105, .105, .06))],
         [(up(-.06, -.005, .28), (.10, .108, .07)), (up(.06, -.005, .28), (.10, .108, .07)), (up(-w, .005, .475), .058), (up(w, .005, .475), .058)], [(up(-w, .005, .475), .058), (up(w, .005, .475), .058), (up(0, .012, .545), (.062, .060, .03))]]
    if girl:
        T.append([(up(-.05, -.06, .345), .060), (up(.05, -.06, .345), .060)])
    A = []
    for s, e, d in zip((-1, 1), q["elbow"], q["hand"]):
        sh = up(s * (w + .010), .005, .470)
        T.append([(sh, .060), (V3(sh).lerp(V3(e), 1 if sleeve == "long" else .55), .050 if sleeve == "long" else .056)])
        wr = V3(e).lerp(V3(d), .86)
        if sleeve == "long":
            T.append([(e, .049), (wr, .037)])
        else:
            A += [[(V3(sh).lerp(V3(e), .4), .042), (e, .040)], [(e, .040), (wr, .026)]]
        dv = (V3(d) - V3(e)).normalized()
        ac = dv.cross(V3((0, 1, .35)))  # across the knuckles
        ac = (ac.normalized() if ac.length > .2 else V3((1, 0, 0)))
        dn = ac.cross(dv).normalized()
        A += [[(wr, .023), (V3(d) - dv * .012, (.026, .020, .026)), (V3(d) + ac * .022 + dv * .022, .013), (V3(d) - ac * .022 + dv * .022, .013)]]
        curl = .010 if pose in ("clap", "cheer", "stand") else .024
        for f, ln_ in zip((-1.5, -.5, .5, 1.5), (.040, .047, .045, .034)):  # fingers, a little bent
            a_ = V3(d) + ac * f * .0155 + dv * .026
            b_ = a_ + dv * ln_ * .6 + dn * curl * .3
            A += [[(a_, .0088), (b_, .0080)], [(b_, .0080), (b_ + dv * ln_ * .45 + dn * curl, .0068)]]
        A += [[(V3(d) - ac * s * .016, .011), (V3(d) - ac * s * .040 + dv * .024, .0088)], [(V3(d) - ac * s * .040 + dv * .024, .0088), (V3(d) - ac * s * .044 + dv * .046, .0072)]]
    fine = []
    P["#" + top] = skin(T, 460, .011, 3, .0056, seed + 1, fine)
    if vest:  # cut out of the shirt: open at the arms, a V at the neck, bands of reflecting tape
        z_ = lambda p: (p.z - h) / math.cos(ln)
        arm = [(V3((x, 0, 0)), V3((1, 0, 0))) for x in (-.158, .158)]
        neck = [(V3((s * .060, 0, h + .50)), V3((1, 0, -s * .46))) for s in (-1, 1)] + [(V3((0, 0, h + .455)), V3((0, 0, 1)))]
        inv = lambda p: abs(p.x) < .158 and z_(p) > .045 and not (z_(p) > .44 and p.y > 0 and abs(p.x) < .060) and not (p.y < 0 and abs(p.x) < .060 + .46 * (z_(p) - .50))
        P["#" + vest + "|vest"] = cut(fine[0], arm + neck + [(V3((0, 0, h + .047)), V3((0, 0, 1))), (V3((-.060, 0, 0)), V3((1, 0, 0))), (V3((.060, 0, 0)), V3((1, 0, 0)))], inv, .0090, 260)
        Z = (.105, .137, .225, .257)
        X = (.088, .118)
        P["#alu"] = cut(fine[0], arm + [(V3((0, 0, h + z * math.cos(ln))), V3((0, 0, 1))) for z in Z] + [(V3((s * x, 0, 0)), V3((1, 0, 0))) for s in (-1, 1) for x in X], lambda p: inv(p) and (Z[0] < z_(p) < Z[1] or Z[2] < z_(p) < Z[3] or (z_(p) > Z[3] and X[0] < abs(p.x) < X[1])), .0108, 260)
        P["#dark|zip"] = cut(fine[0], [(V3((x, 0, 0)), V3((1, 0, 0))) for x in (-.004, .004)], lambda p: inv(p) and abs(p.x) < .004 and p.y < -.02 and z_(p) < .36, .0116, 24)
    # head
    c = V3(up(0, -.030, .708))
    nod = .10 if pose in ("phone", "kneel") else .0
    down = {"phone": .42, "kneel": .30, "watch": .02, "cheer": -.12}.get(pose, .06)
    P["#" + tone + "|neck"] = skin([[(V3(up(0, .012, .53)), .050), (c + V3((0, .022, -.055)), .049)]], 60, .012, 2)
    P["#" + tone + "|arms"] = skin(A, 420, .0050, 1)
    P.update(head(c, down, tone, hair, style, hat, girl, seed + 3))
    ring = [V3(up(.057 * math.cos(t), .010 + .054 * math.sin(t), .545 - .012 * math.sin(t))) for t in np.linspace(0, 2 * math.pi, 13)[:-1]]
    P["#" + top + "|collar"] = skin([[(ring[i], .0095), (ring[(i + 1) % 12], .0095)] for i in range(12)], 110, .0075, 1)
    if not sit:
        P["#black|belt"] = skin([[(up(-.055, 0, .075), (.112 * k, .096, .015)), (up(.055, 0, .075), (.112 * k, .096, .015))]], 60, .010, 1)
    if pose in ("arms", "kneel"):  # ear defenders
        t = Matrix.Translation(c)
        P["#red|phones"] = skin([[(c + V3((q_ * .084, .004, -.008)), (.014, .027, .033))] for q_ in (-1, 1)] , 70, .008, 1)
        P["#black|band"] = skin([[(c + V3((.088 * math.cos(a_), .010, .02 + .118 * math.sin(a_))), .0075), (c + V3((.088 * math.cos(a_ + .32), .010, .02 + .118 * math.sin(a_ + .32))), .0075)] for a_ in np.linspace(.05, math.pi - .37, 9)], 70, .008, 1)
    F = []
    for s, an, kn in zip((-1, 1), q["ankle"], q["knee"]):
        a = V3(an)
        if pose == "kneel" and s > 0:
            F += [[(a + V3((0, .02, .02)), .045), (a + V3((.0, .09, -.03)), .038)]]
        else:
            F += [[(a + V3((0, .025, -.045)), (.040, .046, .040)), (a + V3((s * .012, -.115, -.058)), (.044, .050, .028))]]
    P["#" + shoes + "|shoes"] = skin(F, 90, .009, 2)
    if pose != "kneel":
        P["#cream|soles" if shoes == "dark" else "#red|soles"] = skin([[(V3((a[0], a[1] + .030, a[2] - .080)), (.043, .046, .010)), (V3((a[0] + s * .012, a[1] - .112, a[2] - .080)), (.047, .054, .010))] for s, a in zip((-1, 1), q["ankle"])], 50, .010, 1)
    if pose == "phone":
        m = (V3(q["hand"][0]) + V3(q["hand"][1])) / 2 + V3((0, -.02, .03))
        P["#black|phone"] = skin([[(m + V3((-.028, 0, -.05)), .007), (m + V3((.028, 0, -.05)), .007), (m + V3((-.028, -.03, .05)), .007), (m + V3((.028, -.03, .05)), .007)]], 30, .006, 0)
    return P


PEOPLE = {
    "fan_0": dict(pose="sit", top="maroon", legs="jeans", tone="skin1", hair="hair1"), "fan_1": dict(pose="watch", top="navy", legs="char", tone="skin2", hair="hair1", sleeve="long"),
    "fan_2": dict(pose="cheer", top="shirt", legs="jeans2", tone="skin1", hair="hair2", style="tail", girl=True, shoes="shirt"), "fan_3": dict(pose="phone", top="heather", legs="jeans", tone="skin1", hair="hair1", sleeve="long", shoes="shirt"),
    "fan_4": dict(pose="clap", top="mustard", legs="jeans2", tone="skin1", hair="hair1", style="long", girl=True), "fan_5": dict(pose="cheer", top="forest", legs="sand_c", tone="skin2", hair="hair1", hat="char"),
    "fan_6": dict(pose="watch", top="rust", legs="jeans", tone="skin3", hair="hair1", hat="navy", shoes="shirt"), "fan_7": dict(pose="sit", top="steelb", legs="char", tone="skin1", hair="hair3", style="bun", girl=True, sleeve="long"),
    "fan_8": dict(pose="clap", top="char", legs="sand_c", tone="skin1", hair="hair2", sleeve="long"), "fan_9": dict(pose="sit", top="shirt", legs="navy", tone="skin2", hair="hair1", style="long", girl=True),
    "crew_0": dict(pose="arms", top="char", legs="jeans2", tone="skin1", hair="hair1", hat="maroon", sleeve="long"), "crew_1": dict(pose="kneel", top="navy", legs="navy", tone="skin2", hair="hair1", sleeve="long", hat="shirt"),
    "crew_2": dict(pose="stand", top="shirt", legs="char", tone="skin1", hair="hair2", vest="hivis"), "crew_3": dict(pose="flag", top="rust", legs="char", tone="skin2", hair="hair1", sleeve="long", hat="rust"),
    "crew_4": dict(pose="stand", top="steelb", legs="jeans", tone="skin1", hair="hair2", style="tail", girl=True, shoes="shirt")}
bpy.ops.wm.read_factory_settings(use_empty=True)
save = {}
ONLY = [a[5:].split(",") for a in sys.argv if a.startswith("only=")]
for i, (n, d) in enumerate(PEOPLE.items()):
    if ONLY and n not in ONLY[0]:
        continue
    P = person(seed=i * 3, **d)
    for k, (V, F, N) in P.items():
        m, _, p = k.partition("|")
        save[f"{n}|{m}|{p or 'a'}|V"], save[f"{n}|{m}|{p or 'a'}|F"] = V, F
        save[f"{n}|{m}|{p or 'a'}|N"] = N
    print("PERSON", n, sum(len(f) for _, f, _ in P.values()), flush=True)
np.savez_compressed(os.path.join(HERE, "data", "people.npz"), **save)
