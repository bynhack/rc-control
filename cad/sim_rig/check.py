"""Does anything touch, and how much of the cluster's screen does the wheel hide?  -> build/check.json

Run after parts.py:  ../.venv/bin/python check.py
"""
import json
import math
import os

import numpy as np
from manifold3d import Manifold, Mesh, OpType
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw

import parts as p
from dims import *

p.main()
G = {}
for name, m, mat, group, _ in p.PARTS:
    G.setdefault(group, []).append((name, m))
cluster = [m for n, m in G["cluster"]]
whole = Manifold.batch_boolean(cluster, OpType.Add)
shell = Manifold.batch_boolean(cluster[:2], OpType.Add)
wheel = Manifold.batch_boolean([m for n, m in G["wheel"]], OpType.Add)
base = Manifold.batch_boolean([m for n, m in G["fixed"] if n.startswith("base")], OpType.Add)
body = dict(G["fixed"])["base"]  # without the shaft, which belongs inside the wheel's hub
rest = Manifold.batch_boolean([m for n, m in G["fixed"] if not n.startswith("base")], OpType.Add)
c = [0, p.RIM_Y, p.AX]


def cloud(m):
    """Points every 3 mm over the surface."""
    return np.asarray(m.refine_to_length(3.0).to_mesh().vert_properties)[:, :3]


def gap(a, b):
    """Nearest distance, to about a millimetre."""
    return float(cKDTree(b).query(a)[0].min())


def turn(m, deg):
    return m.translate([-v for v in c]).rotate([0, deg, 0]).translate(c)


Cl, Wh = cloud(whole), cloud(wheel)
Re = cloud(rest ^ p.box(-400, -400, -400, 400, 200, 300))  # what the wheel could reach
over = whole ^ base
print("cluster in base: %.2f mm3" % over.volume(), "lowest", round(whole.bounding_box()[2], 2))
for name, other in [("stand and seat", rest)] + [("monitor " + g[3:], Manifold.batch_boolean([m for n, m in ms], OpType.Add)) for g, ms in G.items() if g.startswith("mon") and g != "monbar"] + [("monitor bar", G["monbar"][0][1])]:
    print(f"cluster - {name}: overlap {(whole ^ other).volume():.1f}, gap {gap(Cl, cloud(other)):.0f}")
gaps, rest_gap = [], []
for a in range(0, 360, 5):
    w = turn(wheel, a)
    s_, k_ = math.sin(math.radians(a)), math.cos(math.radians(a))
    q = Wh - c
    q = np.c_[q[:, 0] * k_ + q[:, 2] * s_, q[:, 1], -q[:, 0] * s_ + q[:, 2] * k_] + c
    gaps.append((gap(q, Cl), a))
    rest_gap.append(gap(q, Re))
    for n, o in (("cluster", whole), ("base", body), ("stand", rest)):
        v = (w ^ o).volume()
        if v > 0.01:
            print("TOUCH wheel at", a, n, round(v, 1))
print("wheel turned through 360 in steps of 5: overlaps listed above, none if none")
print("wheel - cluster, whole turn: nearest %.1f mm at %d deg" % min(gaps))
print("wheel - base nearest", round(gap(Wh, cloud(body)), 1), " wheel - stand nearest", round(min(rest_gap), 1))
for n, m in G["fixed"]:
    if n.startswith("stand"):
        print(n, "in base", round((m ^ base).volume(), 1), end="; ")
print()

info = json.load(open(os.path.join(p.HERE, "build", "info.json")))
o, u, v = (np.array(q) for q in info["lcd"])
n = np.cross(u, v)
n /= np.linalg.norm(n)
W, H = 1024, 600


def tris(m):
    me = m.to_mesh()
    return np.asarray(me.vert_properties)[:, :3][np.asarray(me.tri_verts)].astype(float)


def cover(eye, T, o=o, u=u, v=v, W=W, H=H):
    """Mask of the screen's pixels behind the triangles, seen from eye."""
    n = np.cross(u, v)
    n /= np.linalg.norm(n)
    d = T - eye
    dn = d @ n
    D = (o - eye) @ n
    t = np.full(dn.shape, 2.0)
    np.divide(D, dn, out=t, where=dn / D > 1e-6)
    front = (t > 1.0001).any(1) & (dn / D > 1e-6).all(1)  # nearer than the screen
    q = eye + d * t[..., None] - o
    a = np.stack([(q @ u) / (u @ u) * W, (1 - (q @ v) / (v @ v)) * H], -1)[front]
    hit = (a[..., 0].max(1) > 0) & (a[..., 0].min(1) < W) & (a[..., 1].max(1) > 0) & (a[..., 1].min(1) < H)
    im = Image.new("1", (W, H))
    dr = ImageDraw.Draw(im)
    for q in a[hit]:
        dr.polygon([tuple(map(float, r)) for r in q], fill=1)
    return np.asarray(im)


Tw = tris(wheel)
Tc = np.concatenate([tris(m) for m in cluster[:2]])


def turned(a):
    s, k = math.sin(math.radians(a)), math.cos(math.radians(a))
    q = Tw - c
    return np.stack([q[..., 0] * k + q[..., 2] * s, q[..., 1], -q[..., 0] * s + q[..., 2] * k], -1) + c


table = []
print("\nhidden % of the cluster's screen; by the wheel (and by its own hood)")
print("eye up/back | " + " ".join(f"{a:>5}" for a in (0, 30, 45, 60, 90, 135, 180)))
for up in (100, 150, 200, 250, 300, 350, 400):
    for bk in ((520, 620, 720) if up in (200, 300) else (620,)):
        eye = np.array([0, p.RIM_Y - bk, p.AX + up])
        hood = cover(eye, Tc)
        row = [float((cover(eye, turned(a)) & ~hood).mean() * 100) for a in (0, 30, 45, 60, 90, 135, 180)]
        table.append(dict(up=up, back=bk, hidden=row, hood=float(hood.mean() * 100)))
        print(f"{up:>4} / {bk} | " + " ".join(f"{x:5.1f}" for x in row) + f"  (hood {hood.mean() * 100:.1f})")
# The monitor behind the cluster.
eye = np.array(info["eye"])
Tall = np.concatenate([Tc, Tw])
for name, (w, h, vw, vh, R) in MONITORS.items():
    z0 = MONITOR_Z - h / 2 + (h - vh) - 8
    m = cover(eye, Tall, np.array([-vw / 2, MONITOR_Y, z0]), np.array([vw, 0, 0.0]), np.array([0, 0, vh]))
    print(f"monitor {name}: {m.mean() * 100:.1f}% of its picture is behind the cluster, up to {m.any(1)[::-1].argmin() / H * vh if not m.any(1).all() else vh:.0f} mm from its lower edge")
json.dump(dict(table=table, nearest=min(gaps)[0]), open(os.path.join(p.HERE, "build", "check.json"), "w"))
