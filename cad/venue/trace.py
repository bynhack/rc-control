"""Follows both roads of the client's model: centre line, height and width every 10 mm -> data/tracks.json.
Then measures how far the client's road surface lies from the rebuilt one."""
import json
import os

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

d = np.load("build/track.npz")
V, F, G = d["V"].astype(float), d["F"], d["G"]
rng = np.random.default_rng(1)


def samples(g, per=6.0):
    T = V[F[G == g]]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    a = np.linalg.norm(n, axis=1)
    up = np.abs(n[:, 1]) > 0.7 * np.maximum(a, 1e-9)
    T, a = T[up], a[up] / 2
    k = rng.choice(len(T), int(a.sum() / per ** 2), p=a / a.sum())
    r1, r2 = rng.random((2, len(k)))
    q = np.sqrt(r1)[:, None]
    P = T[k, 0] * (1 - q) + T[k, 1] * q * (1 - r2[:, None]) + T[k, 2] * q * r2[:, None]
    return np.c_[P[:, 0], P[:, 2], P[:, 1]]  # x, z, height


def top_only(P):
    """Drops the slab's underside: a sample with another one 4-25 mm above it."""
    t = cKDTree(P[:, :2])
    out = np.ones(len(P), bool)
    nb = t.query_ball_point(P[:, :2], 9)
    for i, q in enumerate(nb):
        dz = P[q, 2] - P[i, 2]
        out[i] = not np.any((dz > 5) & (dz < 25))
    return P[out]


def follow(P, start, head, step=10.0, reach=230):
    t = cKDTree(P[:, :2])
    p, h = np.array(start, float), np.array(head, float) / np.hypot(*head)
    C = []
    for i in range(6000):
        s = np.array([-h[1], h[0]])
        q = P[t.query_ball_point(p[:2], reach)]
        r = q[:, :2] - p[:2]
        a, b = r @ h, r @ s
        k = (np.abs(a) < 14) & (np.abs(q[:, 2] - p[2]) < 28)
        o = np.argsort(b[k])
        bb, zz = b[k][o], q[k][o, 2]
        j = np.searchsorted(bb, 0)
        lo = hi = min(max(j, 0), len(bb) - 1)
        while lo > 0 and bb[lo] - bb[lo - 1] < 16:
            lo -= 1
        while hi < len(bb) - 1 and bb[hi + 1] - bb[hi] < 16:
            hi += 1
        mid, w = (bb[lo] + bb[hi]) / 2, (bb[hi] - bb[lo])
        z = np.median(zz[lo:hi + 1])
        c = p[:2] + s * np.clip(mid, -8, 8)
        C.append((*c, z, w))
        if i > 100 and np.hypot(*(c - C[0][:2])) < step * 0.8 and abs(z - C[0][2]) < 30:
            break
        k = min(12, len(C) - 1)
        if k >= 4:
            hh = c - np.array(C[-1 - k][:2])
            n = hh / np.hypot(*hh)
            if k >= 8:  # aim ahead by the turn so far
                m = np.array(C[-1 - k // 2][:2])
                h1, h2 = m - np.array(C[-1 - k][:2]), c - m
                turn = np.arctan2(h1[0] * h2[1] - h1[1] * h2[0], h1 @ h2)
                cs, sn = np.cos(turn), np.sin(turn)
                n = np.array([n[0] * cs - n[1] * sn, n[0] * sn + n[1] * cs])
            h = n
        slope = 0 if len(C) < 6 else (z - C[-6][2]) / 5
        p = np.array([*(c + h * step), z + slope])
    else:
        print("  did not close")
    return np.array(C)


def even(C, ds=20.0, smooth=1.6):
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(np.r_[C, C[:1]], axis=0)[:, :2].T))]
    n = int(round(L[-1] / ds))
    s = np.arange(n) * L[-1] / n
    E = np.c_[[np.interp(s, L, np.r_[C[:, j], C[0, j]]) for j in range(4)]].T
    E[:, :3] = gaussian_filter1d(E[:, :3], smooth, axis=0, mode="wrap")
    E[:, 3] = gaussian_filter1d(E[:, 3], 8, mode="wrap")
    return E, L[-1]


out = {}
for name, g, start, head in (("race", 0, (0, 1410, 0), (1, 0)), ("drift", 3, (0, 7745, 0), (1, 0))):  # the client: the simple one is for racing, the one on several levels for drifting
    P = top_only(samples(g))
    i = np.argmin(np.hypot(*(P[:, :2] - start[:2]).T))
    C = follow(P, (*start[:2], P[i, 2]), head)
    E, L = even(C)
    # the rebuilt surface against the client's
    k = 40
    X = []
    Q = np.r_[E, E[:1]]
    for a, b in zip(Q, Q[1:]):
        t = b[:2] - a[:2]
        t /= np.hypot(*t)
        for u in (0, 0.5):
            c = a + (b - a) * u
            for v in np.linspace(-0.5, 0.5, 31):
                X.append((c[0] - t[1] * v * c[3], c[1] + t[0] * v * c[3], c[2]))
    dist = cKDTree(np.array(X)).query(P)[0]
    dist = np.sqrt(np.maximum(dist ** 2 - 5 ** 2 * 0, 0))
    print(name, "steps", len(C), "length %.2f m" % (L / 1000), "width %.0f..%.0f" % (E[:, 3].min(), E[:, 3].max()), "height %.0f..%.0f" % (E[:, 2].min(), E[:, 2].max()),
          "| off by: median %.1f, 99%% %.1f, max %.1f mm; beyond 20 mm: %.2f%%" % (np.median(dist), np.percentile(dist, 99), dist.max(), (dist > 20).mean() * 100))
    z0 = 0 if name == "race" else 6000
    out[name] = [[round(float(x) / 1000, 4) for x in (e[0], -(e[1] - z0), e[2], e[3])] for e in E]  # x, y (north up), height, width: metres
os.makedirs("data", exist_ok=True)
json.dump(out, open("data/tracks.json", "w"))
