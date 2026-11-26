"""The X2201's body shell, inside of its roof, from a scan: a height map round the roof's screw boss.

The scan (Revopoint, "Mesh 1124_1 (1).ply", 2026-11-24, 12 MB, not in the repo) is the shell from
below. build() puts it in the roof mount's frame and keeps the roof's inner surface, per 0.5 mm cell,
in x2201_shell_roof.npz (small, in this folder), which the roof parts read.

Frame (as x2201_roof_mount.py): u forward, v to the left, z up, the origin on the boss's root (where
the boss meets the roof). Steps:
  - principal axes: the long one along the car, the short one up;
  - the front is the scan's -x end: the windscreen's opening there is the longer of the two;
  - the boss: a 5.2 hole in the roof's surface near the middle (its wall shows, its end does not),
    found by a circle fit to the hole's edge, seeded at the scan's (20, -3.5);
  - the scan's frame leans 2.6 deg about the car's length (one side of the roof sits higher): with
    TILT taken off, the roof is symmetric about the boss to 0.1 mm at +-20 and +-28, so the boss is on
    the centre line and the lean is the scan's.

The boss's root sits about 23.7 above the chassis' strips (cage z, x2201_cage.py): the liner's top
there, which lies against the roof.

Run:  python x2201_shell.py <scan.ply>  -> x2201_shell_roof.npz
"""

import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
NPZ = os.path.join(HERE, "x2201_shell_roof.npz")
CELL = 0.5
SPAN_U, SPAN_V = 40.0, 42.0
TILT = 0.045                   # rad, the scan's lean about the car's length
BOSS_SEED = (20.0, -3.5)       # in the scan's principal axes
ROOF_OVER_STRIPS = 23.7        # the boss's root above the chassis' strips


def build(ply):
    import trimesh

    p = np.asarray(trimesh.load(ply).vertices, dtype=float)
    p -= p.mean(0)
    U = np.linalg.eigh(np.cov(p.T))[1][:, ::-1]
    if np.linalg.det(U) < 0:
        U[:, 2] *= -1
    p = p @ U
    c = np.array(BOSS_SEED)
    near = p[np.hypot(p[:, 0] - c[0], p[:, 1] - c[1]) < 8]
    if np.median(near[:, 2]) < 0:
        p[:, 1:] *= -1  # roof up (the scan's clutter under the shell can't flip this one)
        near = p[np.hypot(p[:, 0] - c[0], p[:, 1] - c[1]) < 8]
    top = np.percentile(near[:, 2], 98) - 1.5  # the roof's surface round the boss, not its wall
    for _ in range(3):
        s = p[(np.hypot(p[:, 0] - c[0], p[:, 1] - c[1]) < 4.5) & (p[:, 2] > top)]
        e = s[np.hypot(s[:, 0] - c[0], s[:, 1] - c[1]) < 3.0]
        A = np.c_[2 * e[:, 0], 2 * e[:, 1], np.ones(len(e))]
        sol = np.linalg.lstsq(A, e[:, 0] ** 2 + e[:, 1] ** 2, rcond=None)[0]
        c = sol[:2]
        r = np.sqrt(sol[2] + c @ c)
    d = np.hypot(p[:, 0] - c[0], p[:, 1] - c[1])
    z0 = np.median(p[(d > r) & (d < r + 1) & (p[:, 2] > top), 2])
    u, v = -(p[:, 0] - c[0]), -(p[:, 1] - c[1])  # front is -x: turned half round about z
    z = p[:, 2] - z0 + TILT * v
    keep = (np.abs(u) < SPAN_U) & (np.abs(v) < SPAN_V) & (z > -25)
    u, v, z = u[keep], v[keep], z[keep]
    gu = np.arange(-SPAN_U, SPAN_U + CELL / 2, CELL)
    gv = np.arange(-SPAN_V, SPAN_V + CELL / 2, CELL)
    H = np.full((len(gu), len(gv)), np.nan)
    iu = np.round((u - gu[0]) / CELL).astype(int)
    iv = np.round((v - gv[0]) / CELL).astype(int)
    o = np.lexsort((z, iv, iu))
    k = iu[o] * len(gv) + iv[o]
    last = np.r_[k[1:] != k[:-1], True]
    H.flat[k[last]] = z[o][last]  # the roof's surface: the highest point per cell
    np.savez_compressed(NPZ, u=gu, v=gv, h=H.astype(np.float32))
    print(f"boss: r {r:.2f}, roof at its root; map {len(gu)} x {len(gv)}, seen {100 * np.isfinite(H).mean():.0f}%")


def roof():
    """(u, v, h): the roof's height map, NaN where the scan saw nothing (the window openings)."""
    d = np.load(NPZ)
    return d["u"], d["v"], d["h"]


def roof_filled(drop=-8.0):
    """The height map with its gaps filled from the nearest cell, and nothing under `drop`: the solid
    under it is the room under the roof (the window frames' faces below `drop` left out)."""
    from scipy import ndimage

    u, v, h = roof()
    h = np.where(np.isnan(h) | (h < drop), np.nan, h)
    idx = ndimage.distance_transform_edt(np.isnan(h), return_distances=False, return_indices=True)
    return u, v, h[tuple(idx)]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    build(sys.argv[1])
