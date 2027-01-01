"""Reads the client's Rhino OBJ into build/track.npz: vertices, triangles, object and material of each."""
import sys, time
import numpy as np
t = time.time()
V, F, G, M, groups, mats = [], [], [], [], [], []
g = m = -1
gi, mi = {}, {}
quad = 0
buf = ""
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    if line.endswith("\\\n"):
        buf += line[:-2] + " "; continue
    line, buf = buf + line, ""
    k = line[:2]
    if k == "v ":
        V.append(line[2:].split()[:3])
    elif k == "f ":
        q = [int(s.split("/", 1)[0]) for s in line[2:].split()]
        for i in range(1, len(q) - 1):
            F.append((q[0], q[i], q[i + 1])); G.append(g); M.append(m)
    elif k in ("o ", "g "):
        n = line[2:].strip()
        g = len(groups); groups.append(n)
    elif k == "us":
        n = line[7:].strip()
        m = mi.setdefault(n, len(mi))
V = np.array(V, np.float64); F = np.array(F, np.int64)
F = np.where(F < 0, len(V) + F, F - 1)
np.savez_compressed("build/track.npz", V=V.astype(np.float32), F=F.astype(np.int32), G=np.array(G, np.int32), M=np.array(M, np.int8), groups=np.array(groups), mats=np.array(list(mi)))
print(len(V), "v", len(F), "f", len(groups), "groups", list(mi), round(time.time() - t, 1), "s")
print("bounds", V.min(0), V.max(0))
