"""DC resistance of the battery's and the motor's paths, pad to pad, from res_dump.py's grid. Any Python with
numpy and scipy:

  python3 res_solve.py /tmp/cu.json

An estimate: 1 oz outside, 0.5 oz inside, a via 20 um of plating; pads are taken as their bounding boxes.
"""
import json, sys, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sla
d = json.load(open(sys.argv[1])); G, X0, Y0 = d["G"], d["X0"], d["Y0"]
RS = {"F": 0.49e-3, "B": 0.49e-3, "I": 0.98e-3, "P": 0.98e-3}   # ohm per square: 1 oz outside, 0.5 oz inside
# a 0.3 mm via, 20 um of plating (0.9 mOhm a mm), in JLC's 1.6 mm six-layer stack: F to In2 0.65 mm, In2 to In3
# 0.11 mm, In3 to B 0.65 mm
RV = {("F", "I"): 0.6e-3, ("I", "P"): 0.1e-3, ("P", "B"): 0.6e-3}
PATHS = {"VBAT": ("W1.1", "U5.11"), "MOT_A": ("U5.8", "W3.1"), "MOT_B": ("U5.10", "W4.1"), "BAT_N": ("W2.1", "Q1.5"),
         "5V": ("C3.1", "J2.9"), "VTX": ("Q2.3", "J2.2")}
for net, (a, b_) in PATHS.items():
    if net not in d["nets"]:
        continue
    n = d["nets"][net]; g = {k: np.array([[c == "1" for c in r] for r in v]) for k, v in n["grid"].items()}
    ny, nx = g["F"].shape; idx = {}; N = 0
    for k in "FIPB":
        ii = -np.ones((ny, nx), int); m = g[k]; ii[m] = np.arange(N, N + m.sum()); N += m.sum(); idx[k] = ii
    rows, cols, vals = [], [], []
    def link(p, q, c):
        rows.extend([p, q, p, q]); cols.extend([p, q, q, p]); vals.extend([c, c, -c, -c])
    for k in "FIPB":
        ii = idx[k]; c = 1 / RS[k]
        for A, B in ((ii[:, :-1], ii[:, 1:]), (ii[:-1, :], ii[1:, :])):
            m = (A >= 0) & (B >= 0); p, q = A[m], B[m]
            rows += list(p) + list(q) + list(p) + list(q); cols += list(p) + list(q) + list(q) + list(p); vals += [c] * (2 * len(p)) + [-c] * (2 * len(p))
    for x, y in n["vias"]:
        i, j = int((x - X0) / G), int((y - Y0) / G)
        if not (0 <= i < nx and 0 <= j < ny): continue
        for (k1, k2), r in RV.items():
            if idx[k1][j, i] >= 0 and idx[k2][j, i] >= 0: link(idx[k1][j, i], idx[k2][j, i], 1 / r)
    def cells(pad):
        ks, (x0, y0, x1, y1) = n["pads"][pad]; out = []
        for k in ks:
            sub = idx[k][max(0, int((y0 - Y0) / G)):int((y1 - Y0) / G) + 1, max(0, int((x0 - X0) / G)):int((x1 - X0) / G) + 1]; out += list(sub[sub >= 0])
        return np.array(out)
    A = sp.csr_matrix((vals, (rows, cols)), shape=(N, N)); src, snk = cells(a), cells(b_)
    fixed = np.zeros(N, bool); fixed[src] = True; fixed[snk] = True; v = np.zeros(N); v[src] = 1
    free = ~fixed
    # drop copper that floats (not joined to either end) so the system is not singular
    ncomp, lab = sp.csgraph.connected_components(A != 0); good = np.zeros(N, bool)
    for c in set(lab[src]) | set(lab[snk]): good |= lab == c
    if lab[src[0]] != lab[snk[0]]: print(net, "NOT JOINED in the window"); continue
    fr = free & good
    v[fr] = sla.spsolve(A[fr][:, fr].tocsc(), -A[fr][:, fixed] @ v[fixed])
    I = (A[src] @ v).sum()
    amps = {"5V": 2.0, "VTX": 0.45}.get(net, 3.3)
    print(f"{net}: {a} -> {b_}: {1e3 / I:.1f} mOhm, {amps**2 / I * 1e3:.0f} mW at {amps} A")
