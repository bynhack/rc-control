"""Packs build/web/ (from export.py) with viewer.html and viewer.js into venue.html, one file that works offline. Needs bun."""
import base64
import gzip
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
J = lambda *p: os.path.join(HERE, *p)
R = lambda *p: open(J(*p), "rb").read()
b64 = lambda b: base64.b64encode(b).decode("ascii")
head, Z = json.loads(R("build", "web", "geo.json")), np.load(J("build", "web", "geo.npz"))
blob, meshes = bytearray(), []
SCALE = 6.0  # brightest light a vertex can carry


ABC = "".join(chr(c) for c in range(33, 127) if chr(c) not in "<&-")  # 91 signs that mean nothing to HTML


def as_text(b):
    """13 bits in two signs: 8 % shorter than base64 and just as safe in a page."""
    bits = np.unpackbits(np.frombuffer(b, np.uint8))
    bits = np.pad(bits, (0, -len(bits) % 13)).reshape(-1, 13)
    v = bits.astype(np.int32) @ (1 << np.arange(12, -1, -1))
    t = np.frombuffer(ABC.encode(), np.uint8)
    return np.stack([t[v // 91], t[v % 91]], 1).tobytes().decode("ascii")


def pack(a, wide):
    """a: vertices x components, whole numbers. Kept as steps from vertex to vertex, low bytes then high bytes: gzip likes that."""
    a = np.asarray(a).astype(np.int64)
    d = np.diff(a, axis=0, prepend=np.zeros((1, a.shape[1]), np.int64)).T.ravel() & (0xFFFF if wide else 0xFF)
    at = len(blob)
    blob.extend((d & 255).astype(np.uint8).tobytes())
    if wide:
        blob.extend((d >> 8).astype(np.uint8).tobytes())
    return [at, int(a.size), int(wide)]


def pack_index(ix):
    """ix counts vertices in the order they are first met; kept as the distance below the next new one, three bytes."""
    seen = np.maximum.accumulate(np.r_[-1, ix[:-1]]) + 1
    c = seen - ix
    at = len(blob)
    for q in (0, 8, 16):
        blob.extend(((c >> q) & 255).astype(np.uint8).tobytes())
    return [at, int(ix.size), 3]


def spread(p, least=0.0):
    lo = p.min(0)
    return lo, max(float(max((p.max(0) - lo).max(), 1e-4)) / 65535, least)


# Ends that are buried in another part were measured as black: they take the light of the nearest place that faces the same way.
L = {k: Z[f"{k}_l"].copy() for k, m in enumerate(head["meshes"]) if "l" in m["has"]}
for kinds in (("vertex",), ("pod",)):
    ks = [k for k in L if head["meshes"][k]["kind"] in kinds]
    where = np.concatenate([np.c_[Z[f"{k}_p"], Z[f"{k}_n"] * 0.06] for k in ks])
    val = np.concatenate([L[k] for k in ks])
    bad = val.mean(1) < 0.004
    if bad.any():
        d, at = cKDTree(where[~bad]).query(where[bad], k=4)
        w = 1 / (d + 1e-3)
        val[bad] = (val[~bad][at] * w[..., None]).sum(1) / w.sum(1)[:, None]
        print("relit", int(bad.sum()), "of", len(bad))
    a = 0
    for k in ks:
        L[k], a = val[a:a + len(L[k])], a + len(L[k])
for k in L:
    if head["meshes"][k]["kind"] == "inst":
        q = L[k].mean(1)
        dark = q < 0.03
        if dark.any() and not dark.all():
            L[k][dark] = np.median(q[~dark]) * 0.6
        least = {"crew": 0.45, "fan": 0.35, "tyre": 0.7}.get(head["meshes"][k]["part"].split("_")[0])  # small rooms get light off their walls, which the one measured copy did not see
        if least:
            q = L[k].mean(1)
            low = np.median(q) * least
            L[k] += np.clip(low - q, 0, None)[:, None]

for k in L:  # plain pale surfaces show every grain of the measured light as a streak: mean over 5 cm of what faces the same way
    if head["meshes"][k]["kind"] == "vertex" and head["meshes"][k]["mat"] in ("ashlar", "rockpier", "rockwall", "trim", "hazard", "paint"):
        X = np.c_[Z[f"{k}_p"], Z[f"{k}_n"] * 0.10]
        t = cKDTree(X)
        for wide in (0.05, 0.03):
            d, at = t.query(X, k=min(40, len(X)), distance_upper_bound=2 * wide, workers=4)
            w = np.where(np.isfinite(d), np.exp(-(np.minimum(d, 1) / wide) ** 2), 0)
            L[k] = (np.r_[L[k], np.zeros((1, 3))][at] * w[..., None]).sum(1) / w.sum(1)[:, None]

for p, a in head["inst"].items():  # the same for each copy: a lamp-lit pit box or a full stand is dim, not black
    least = {"crew": 0.6, "fan": 0.42, "tyre": 0.45, "seat": 0.3}.get(p.split("_")[0], 0)
    a["l"] = [[round(v + max(0, least - sum(l) / 3), 3) for v in l] for l in a["l"]]

for k, m in enumerate(head["meshes"]):
    ix = Z[f"{k}_i"].ravel()
    _, first, inv = np.unique(ix, return_index=True, return_inverse=True)
    order = np.argsort(first)
    rank = np.empty(len(order), np.int64)
    rank[order] = np.arange(len(order))
    ix, use = rank[inv.ravel()], np.unique(ix)[order]
    p = Z[f"{k}_p"][use]
    lo, sc = spread(p, 4e-5)  # 0.04 mm is fine enough
    h = {q: m[q] for q in ("mat", "show", "zone", "page", "kind", "part") if q in m}
    h.update(lo=[round(float(v), 5) for v in lo], sc=sc, p=pack(np.round((p - lo) / sc), 1), n=pack(np.round(Z[f"{k}_n"][use] * 127 / 3) * 3, 0))
    if head["mats"][m["mat"]]["tex"] or head["mats"][m["mat"]].get("nor") or m["mat"] in ("track", "dash"):
        uv = Z[f"{k}_uv"][use]
        a, b = spread(uv)
        h.update(uv=pack(np.round((uv - a) / b), 1), ulo=[round(float(v), 5) for v in a], usc=b)
    if "uv2" in m["has"]:
        h["uv2"] = pack(np.clip(np.round(Z[f"{k}_uv2"][use] * 65535), 0, 65535), 1)
    if "l" in m["has"]:
        l = np.round(np.sqrt(np.clip(L[k][use] / (1.5 if m["kind"] == "inst" else SCALE), 0, 1)) * 85).astype(int) * 3
        step = np.where(l[:, 1] < 150, 3, 6)  # in the dark a coarse tint would show as stripes
        tint = lambda c: np.clip(np.round((l[:, c] - l[:, 1]) * np.where(l[:, 1] < 90, .5, 1) / step).astype(int) * step, -l[:, 1], 255 - l[:, 1])
        h["l"] = pack(np.c_[tint(0), l[:, 1], tint(2)], 0)  # colour as the difference from green: smaller
    h["i"] = pack_index(ix)
    meshes.append(h)
head["meshes"], head["lightScale"], head["pages"] = meshes, SCALE, {}


def webp(im, q=84, lossless=False):
    b = io.BytesIO()
    im.save(b, "WEBP", quality=q, method=6, lossless=lossless, exact=im.mode == "RGBA", alpha_quality=60)
    return b.getvalue()


PHOTO = {"floor": 1024, "ashlar": 640, "pier": 960, "rockwall": (2560, 640), "asphalt": 1024, "grass": 896, "coat": 512, "brushed": 512, "zinc": 512, "rubber": 512, "leather": 512, "metal": 512, "bark": 512, "bark2": 512}  # others 768
pics = {}
srgb = lambda x: np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - 0.055)
for f in sorted(os.listdir(J("build", "web"))):
    if f.startswith("lm_"):
        a = np.nan_to_num(np.load(J("build", "web", f)).astype(np.float32))
        top = float(np.percentile(a, 99.95)) or 1
        head["pages"][f[3:-4]] = round(top, 4)
        pics[f[:-4]] = webp(Image.fromarray(np.round(srgb(np.clip(a / top, 0, 1)) * 255).astype("uint8")), 76)
    if f.startswith("env") and f.endswith(".npy"):
        a = np.roll(np.load(J("build", "web", f)), -128, axis=1)
        a = np.log2(1 + 32 * np.clip(a, 0, 40)) / np.log2(1 + 32 * 40)
        pics[f[:-4]] = webp(Image.fromarray(np.round(a * 255).astype("uint8")), 90)
for t in {m[k] for m in head["mats"].values() for k in ("tex", "relief", "nor", "mtex") if m.get(k)}:
    if t not in pics and not t.startswith("tv_"):
        im = Image.open(J("tex", t))
        if t.endswith("_relief.png"):
            im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
        elif t.startswith("car_"):
            im = im.resize((im.width * 3 // 5, im.height * 3 // 5), Image.LANCZOS)
        elif t == "foliage.png":
            im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
        elif t.startswith("scan"):
            im = im.convert("RGB") if t != "scanleaf.png" else im
            im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS) if t != "scan_m.png" else im
        elif t.startswith("ph_"):
            n = PHOTO.get(t[3:].split(".")[0].removesuffix("_n"), 768)
            im = im.convert("RGB").resize(n if isinstance(n, tuple) else (n, n), Image.LANCZOS)
        pics[t] = webp(im, (48 if t.endswith("_n.png") else 72) if t.startswith(("ph_", "scan", "fol")) else 80, lossless=t == "pal.png")
pics["dash"] = webp(Image.open(J("..", "sim_rig", "data", "dash.png")).convert("RGB"), 88)
bun = shutil.which("bun") or os.path.expanduser("~/Library/Application Support/reflex/bun/bin/bun")
with tempfile.TemporaryDirectory() as tmp:
    lib = lambda f: json.dumps(os.path.abspath(J("..", "vendor", "three", f)))
    orbit = R("..", "vendor", "three", "OrbitControls.js").decode().replace("from 'three'", f"from {lib('three.module.min.js')}").replace('from "three"', f"from {lib('three.module.min.js')}")
    open(os.path.join(tmp, "orbit.js"), "w").write(orbit)
    src = R("viewer.js").decode().replace('from "three"', f"from {lib('three.module.min.js')}").replace('from "orbit"', 'from "./orbit.js"').replace('from "board"', f"from {json.dumps(os.path.abspath(J('board.js')))}")
    open(os.path.join(tmp, "viewer.js"), "w").write(src)
    subprocess.run([bun, "build", os.path.join(tmp, "viewer.js"), "--minify", "--outfile", os.path.join(tmp, "out.js")], check=True, stdout=subprocess.DEVNULL)
    js = open(os.path.join(tmp, "out.js"), encoding="utf-8").read().replace("</script", "<\\/script")
page = R("viewer.html").decode()
FONTS = lambda n: b64(R("..", "..", "server", "internal", "web", "static", "fonts", f"BarlowCondensed-{n}Italic.woff2"))  # OFL, the ones of the operations system
geo, store = gzip.compress(bytes(blob), 9, mtime=0), bytearray()
head["pics"] = {}
for k, v in pics.items():
    head["pics"][k] = [len(store), len(v)]
    store.extend(v)
head["geo"] = [len(store), len(geo)]
h_ = gzip.compress(json.dumps(head).encode(), 9, mtime=0)
data = len(h_).to_bytes(4, "little") + h_ + bytes(store) + geo
for tag, text in (("NUM8", FONTS("ExtraBold")), ("NUM6", FONTS("SemiBold")), ("DATA", f"{len(data)} " + as_text(data)), ("SHOW", js)):
    page = page.replace(f"/*{tag}*/", text, 1)
open(J("venue.html"), "w", encoding="utf-8").write(page)
print("venue.html", round(len(page.encode()) / 1e6, 1), "MB | geometry", round(len(blob) / 1e6, 1), "MB raw | pictures", round(sum(map(len, pics.values())) / 1e6, 1), "MB | meshes", round(len(geo) / 1e6, 1), "MB | list", round(len(h_) / 1e6, 2), "MB")
