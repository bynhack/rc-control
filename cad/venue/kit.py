"""Mesh and material helpers. Shapes pile up in one mesh per (part, material); finish() makes the Blender objects."""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

import foliage

HERE = os.path.dirname(os.path.abspath(__file__))
B = lambda *p: os.path.join(HERE, *p)
FONT = {"cn": "/System/Library/Fonts/Hiragino Sans GB.ttc", "en": "/System/Library/Fonts/Avenir Next.ttc"}

# colour (linear), metal, roughness, glow, texture, metres per tile, opacity
MATS = {}
_parts, _tags, _soft, _nor = {}, {}, {}, {}
_M = [Matrix.Identity(4)]
part_name = ["misc"]


_mean = json.load(open(B("tex", "ph.json"))) if os.path.exists(B("tex", "ph.json")) else {}


def mat(name, rgb, metal=0.0, rough=0.6, glow=0.0, tex=None, tile=1.0, alpha=1.0, bump=0.0, double=False, coat=0.0, relief=None, leaf=False, photo=None, nk=1.0, rk=1.0, macro=0.0, nor=None, mtex=None):
    """coat: clear lacquer. relief: picture with height in red and roughness in green. leaf: see-through picture that lets light pass.
    photo: a surface of photos.py; rgb is then what it looks like on average, nk scales its relief, rk its roughness,
    macro how much slow light and dark is laid over it so that the repeat doesn't show. nor: such a slope + roughness sheet alone."""
    if photo:
        tex, nor = f"ph_{photo}.jpg", f"ph_{photo}_n.png"
        rgb = tuple(c / m for c, m in zip(rgb, _mean[photo]))
    MATS[name] = dict(c=rgb, m=metal, r=rough, e=glow, tex=tex, tile=tile, a=alpha, bump=bump, double=double, coat=coat, relief=relief, leaf=leaf, nor=nor, mtex=mtex, nk=nk, rk=rk, macro=macro, avg=_mean.get(photo, [1, 1, 1]))


mat("pal", (1, 1, 1), rough=0.55, tex="pal.png")  # "#name" as a material: that flat colour of foliage.PAL
mat("foliage", (1, 1, 1), rough=0.6, tex="foliage.png", double=True, leaf=True)
mat("scan", (1, 1, 1), tex="scan.jpg", nor="scan_n.png", mtex="scan_m.png")  # things of scans.py
mat("scanleaf", (1, 1, 1), tex="scanleaf.png", nor="scanleaf_n.png", double=True, leaf=True)
mat("wine_g", (0.012, 0.030, 0.010), rough=0.08, coat=1.0)
mat("wine_r", (0.045, 0.006, 0.008), rough=0.08, coat=1.0)
mat("wine_y", (0.42, 0.28, 0.05), rough=0.08, coat=1.0)
BEVEL = [0.0]  # boxes get this edge unless they ask for another


def part(name, **tags):
    """Following shapes go to this part. Tags: lm (lightmap page), show (when the viewer shows it), sharp (degrees)."""
    part_name[0] = name
    if tags or name not in _tags:
        _tags.setdefault(name, {}).update(tags)


class at:
    """with at(x, y, z, turn): local coordinates."""

    def __init__(s, x=0, y=0, z=0, turn=0, scale=1, M=None):
        s.M = M if M is not None else Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Scale(scale, 4)

    def __enter__(s):
        _M.append(_M[-1] @ s.M)

    def __exit__(s, *a):
        _M.pop()


def put(m, v, f, uv=None, soft=None, nor=None):
    """soft: pairs of corners whose edge is shaded round whatever its angle; nor: normals of the corners (0, 0, 0 = from the faces)."""
    if m[0] == "#":
        k = list(foliage.PAL).index(m[1:])
        uv, m = [[((k % 8 + 0.5) / 8, 1 - (k // 8 + 0.5) / 8)] * len(q) for q in f], "pal"
    V, F, U = _parts.setdefault((part_name[0], m), ([], [], []))
    n, T = len(V), _M[-1]
    if soft:
        _soft.setdefault((part_name[0], m), []).extend((n + a, n + b) for a, b in soft)
    V.extend(tuple(T @ Vector(q)) for q in v)
    if nor is not None:
        _nor.setdefault((part_name[0], m), []).append((n, np.asarray(nor, float) @ np.linalg.inv(np.array(T.to_3x3()))))
    flip = T.determinant() < 0
    for k, q in enumerate(f):
        q = [n + i for i in q]
        F.append(q[::-1] if flip else q)
        u = uv[k] if uv else None
        U.append(u[::-1] if (u and flip) else u)


_scans = {}


def scan(name, s=1.0, only=None, tint=None):
    """One of the scanned things of scans.py or the people of people.py, at the current place."""
    if not _scans:
        for f in ("scans.npz", "people.npz"):
            z = np.load(B("data", f))
            for k in z.files:
                n, m, p, a = k.split("|")
                _scans.setdefault(n, {}).setdefault((m, p), {})[a] = z[k]
    for (m, _), d in _scans[name].items():
        if only is None or m in only:
            put((tint or {}).get(m, m), (d["V"] * s).tolist(), d["F"].tolist(), d["U"].tolist() if "U" in d else None, None, d.get("N"))


def box(m, x0, x1, y0, y1, z0, z1, b=None):
    if b is None:
        b = min(BEVEL[0], 0.12 * min(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)))
        b = b if b > 4e-4 else 0
    lo, hi = np.minimum((x0, y0, z0), (x1, y1, z1)), np.maximum((x0, y0, z0), (x1, y1, z1))
    c = (lo + hi) / 2
    h = (hi - lo) / 2
    if b <= 0:
        s = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
        put(m, [tuple(c + h * np.array(q)) for q in s], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        return
    b = min(b, h.min() * 0.98)
    idx, V = {}, []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                for a in range(3):
                    e = h - b
                    e[a] = h[a]
                    idx[(sx, sy, sz), a] = len(V)
                    V.append(np.array((sx, sy, sz)) * e)
    F = []
    for a in range(3):
        i, j = [k for k in range(3) if k != a]
        for s in (-1, 1):
            q = []
            for u, w in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                t = [0, 0, 0]
                t[a], t[i], t[j] = s, u, w
                q.append(idx[tuple(t), a])
            F.append(q)
    for a, d, e in ((0, 1, 2), (0, 2, 1), (1, 2, 0)):
        for s in (-1, 1):
            for t in (-1, 1):
                k = [[0, 0, 0], [0, 0, 0]]
                for n, u in enumerate((-1, 1)):
                    k[n][a], k[n][d], k[n][e] = s, t, u
                F.append([idx[tuple(k[0]), a], idx[tuple(k[1]), a], idx[tuple(k[1]), d], idx[tuple(k[0]), d]])
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                F.append([idx[(sx, sy, sz), a] for a in range(3)])
    out = []
    for q in F:  # convex: outward is away from the middle
        p = [V[i] for i in q]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        out.append(q if n @ sum(p) > 0 else q[::-1])
    put(m, [tuple(c + v) for v in V], out)


def frame_of(d):
    d = Vector(d).normalized()
    a = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    u = a.cross(d).normalized()
    return u, d.cross(u)


def cyl(m, p, q, r, r2=None, n=16, caps=True, soft=True):
    """Cylinder or cone from p to q; soft=False keeps it a prism."""
    p, q = Vector(p), Vector(q)
    r2 = r if r2 is None else r2
    u, w = frame_of(q - p)
    V = []
    for c, rr in ((p, r), (q, r2)):
        V += [tuple(c + (u * math.cos(t) + w * math.sin(t)) * rr) for t in (2 * math.pi * k / n for k in range(n))]
    F = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    if caps:
        F += [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    put(m, V, F, soft=[(k, n + k) for k in range(n)] if soft and n < 12 else None)


def bend(pts, r=0.03, k=4, closed=False):
    """The same path with rounded corners."""
    P = [Vector(p) for p in pts]
    n, out = len(P), []
    for i, p in enumerate(P):
        if not closed and i in (0, n - 1):
            out.append(p)
            continue
        a, b = P[i - 1] - p, P[(i + 1) % n] - p
        e = min(r, a.length * 0.48, b.length * 0.48)
        a, b = p + a.normalized() * e, p + b.normalized() * e
        out += [a * (1 - t) ** 2 + p * 2 * t * (1 - t) + b * t * t for t in (j / k for j in range(k + 1))]
    return out


def tube(m, pts, r, n=10, closed=False):
    """r: one radius, or one per point."""
    P = [Vector(p) for p in pts]
    rr = r if hasattr(r, "__len__") else [r] * len(P)
    k = len(P)
    V, F = [], []
    u = None
    for i, p in enumerate(P):
        a, b = (P[(i - 1) % k], P[(i + 1) % k]) if closed else (P[max(i - 1, 0)], P[min(i + 1, k - 1)])
        d = (b - a).normalized()
        if u is None:
            u, w = frame_of(d)
        else:
            u = (u - d * u.dot(d)).normalized()
            w = d.cross(u)
        V += [tuple(p + (u * math.cos(t) + w * math.sin(t)) * rr[i]) for t in (2 * math.pi * j / n for j in range(n))]
    for i in range(k if closed else k - 1):
        for j in range(n):
            a, b = i * n, ((i + 1) % k) * n
            F.append((a + j, a + (j + 1) % n, b + (j + 1) % n, b + j))
    if not closed:
        F += [tuple(range(n))[::-1], tuple(range((k - 1) * n, k * n))]
    S = [(i * n + j, ((i + 1) % k) * n + j) for i in range(k if closed else k - 1) for j in range(n)] + [(i * n + j, i * n + (j + 1) % n) for i in range(0 if closed else 1, k if closed else k - 1) for j in range(n)]
    put(m, V, F, soft=S)


def loft(m, rings, caps=True, closed=True):
    """Skin over rings of the same number of points; closed=False leaves each ring open (a sheet)."""
    n = len(rings[0])
    V = [tuple(p) for r in rings for p in r]
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(rings) - 1) for j in range(n if closed else n - 1)]
    if caps and closed:
        F += [tuple(range(n))[::-1], tuple(range(len(V) - n, len(V)))]
    put(m, V, F)


def sheet(m, f, nu, nv, t=0.003):
    """A thin plate: f(u, v) gives points for u, v in 0..1; t is its thickness along the normal."""
    P = [[Vector(f(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
    V, B, k = [], [], nv + 1
    for i in range(nu + 1):
        for j in range(nv + 1):
            du, dv = P[min(i + 1, nu)][j] - P[max(i - 1, 0)][j], P[i][min(j + 1, nv)] - P[i][max(j - 1, 0)]
            V.append(tuple(P[i][j])), B.append(tuple(P[i][j] - du.cross(dv).normalized() * t))
    F = [(i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1) for i in range(nu) for j in range(nv)]
    n = len(V)
    rim = [i * k for i in range(nu + 1)] + [nu * k + j for j in range(1, k)] + [i * k + nv for i in range(nu - 1, -1, -1)] + [j for j in range(nv - 1, 0, -1)]
    put(m, V + B, F + [tuple(n + q for q in f_[::-1]) for f_ in F] + [(a, a + n, b + n, b) for a, b in zip(rim, rim[1:] + rim[:1])])


def ball(m, c, r, n=10, squash=1.0):
    k = max(4, n // 2 + 1)
    lathe(m, [(max(0.0, r * math.sin(math.pi * i / k)) if 0 < i < k else 0, -r * squash * math.cos(math.pi * i / k)) for i in range(k + 1)], c, n)


def capsule(m, p, q, r, r2=None, n=6):
    """A limb: a cone with round ends."""
    p, q, r2 = Vector(p), Vector(q), r if r2 is None else r2
    d = (q - p).normalized()
    tube(m, [p - d * r * 0.7, p, q, q + d * r2 * 0.7], [r * 0.55, r, r2, r2 * 0.55], n)


def card(cell, p, d, w, bend=(0, 0, 0), seg=2):
    """A picture of the foliage sheet standing on p: d up its middle, w half its width; its tip is moved by bend."""
    k = foliage.CELLS.index(cell)
    u0, v0, e = k % 4 / 4, 1 - (k // 4 + 1) / 3, 0.004
    p, d, w, bend = Vector(p), Vector(d), Vector(w), Vector(bend)
    V = []
    for i in range(seg + 1):
        t = i / seg
        c = p + d * t + bend * t * t
        V += [tuple(c - w), tuple(c + w)]
    U = lambda s, t: (u0 + e + (0.25 - 2 * e) * s, v0 + e + (1 / 3 - 2 * e) * t)
    put("foliage", V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(seg)], [[U(0, i / seg), U(1, i / seg), U(1, (i + 1) / seg), U(0, (i + 1) / seg)] for i in range(seg)])


def lathe(m, prof, c=(0, 0, 0), n=24):
    """prof: (radius, height), listed so that the outside is on the right when going up."""
    q = [(0, prof[0][1]), *prof, (0, prof[-1][1])]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, q[1:] + q[:1])) < -1e-9:  # listed from the top down: turn it, or its faces look inwards
        prof = prof[::-1]
    V, F = [], []
    k = len(prof)
    for j in range(n):
        t = 2 * math.pi * j / n
        V += [(c[0] + r * math.cos(t), c[1] + r * math.sin(t), c[2] + z) for r, z in prof]
    for j in range(n):
        a, b = j * k, ((j + 1) % n) * k
        for i in range(k - 1):
            if prof[i][0] < 1e-6 and prof[i + 1][0] < 1e-6:
                continue
            if prof[i][0] < 1e-6:
                F.append((a + i, b + i + 1, a + i + 1))
            elif prof[i + 1][0] < 1e-6:
                F.append((a + i, b + i, a + i + 1))
            else:
                F.append((a + i, b + i, b + i + 1, a + i + 1))
    put(m, V, F, soft=[(j * k + i, j * k + i + 1) for j in range(n) for i in range(k - 1)] if n < 12 else None)


def quad(m, a, b, c, d, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
    put(m, [a, b, c, d], [(0, 1, 2, 3)], [list(uv)] if uv else None)


def rrect(cx, cy, w, h, r, n=8):
    """Rounded rectangle outline, counterclockwise."""
    o = []
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(n + 1):
            t = math.pi / 2 * (k + i / n)
            o.append((cx + sx * (w / 2 - r) + r * math.cos(t), cy + sy * (h / 2 - r) + r * math.sin(t)))
    return o


def prism(m, outline, z0, z1, top=True, bottom=True, inside=None):
    """Upright walls on an outline; with `inside` (same count) a ring."""
    n = len(outline)
    V = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
    F = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    if inside is None:
        if top:
            F.append(tuple(range(n, 2 * n)))
        if bottom:
            F.append(tuple(range(n))[::-1])
    else:
        V += [(x, y, z0) for x, y in inside] + [(x, y, z1) for x, y in inside]
        for k in range(n):
            j = (k + 1) % n
            F.append((2 * n + j, 2 * n + k, 3 * n + k, 3 * n + j))
            if top:
                F.append((n + k, n + j, 3 * n + j, 3 * n + k))
            if bottom:
                F.append((j, k, 2 * n + k, 2 * n + j))
    put(m, V, F)


_glyphs = {}


def text(m, s, at_, size, face="cn", normal="S", depth=0.02, align="CENTER", slant=0.0, bold=0.0, gap=1.0):
    """Lettering. normal: the way it faces, S N E W or U (lying down, read from the south)."""
    key = (s, face, slant, align, bold, gap)
    if key not in _glyphs:
        cu = bpy.data.curves.new("t", "FONT")
        cu.font = bpy.data.fonts.load(FONT[face], check_existing=True)
        cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = s, 1, align, "CENTER", 3
        cu.shear, cu.offset, cu.space_character = slant, bold, gap
        cu.extrude = 0.5
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        _glyphs[key] = ([tuple(v.co) for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        bpy.data.objects.remove(ob)
    V, F = _glyphs[key]
    R = {"S": Matrix.Rotation(math.pi / 2, 4, "X"), "U": Matrix.Identity(4)}
    R["N"] = Matrix.Rotation(math.pi, 4, "Z") @ R["S"]
    R["E"] = Matrix.Rotation(math.pi / 2, 4, "Z") @ R["S"]
    R["W"] = Matrix.Rotation(-math.pi / 2, 4, "Z") @ R["S"]
    with at(M=Matrix.Translation(at_) @ R[normal] @ Matrix.Diagonal((size, size, depth, 1))):
        put(m, V, F)


def bl_material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    d = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*d["c"], 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = d["m"], d["r"]
    b.inputs["Alpha"].default_value = d["a"]
    if d["e"]:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*d["c"], 1), d["e"]
    if d["tex"]:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(B("tex", d["tex"]), check_existing=True)
        t.image.alpha_mode = "CHANNEL_PACKED"
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs["Factor"].default_value = 1
        mul.inputs[7].default_value = (*d["c"], 1)
        nt.links.new(t.outputs[0], mul.inputs[6])
        if d["e"]:
            b.inputs["Base Color"].default_value = (0, 0, 0, 1)
            nt.links.new(mul.outputs[2], b.inputs["Emission Color"])
        else:
            nt.links.new(mul.outputs[2], b.inputs["Base Color"])
        if d["tex"].endswith(".png"):
            nt.links.new(t.outputs[1], b.inputs["Alpha"])
        if d["bump"]:
            bu = nt.nodes.new("ShaderNodeBump")
            bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = d["bump"], 0.01
            nt.links.new(t.outputs[0], bu.inputs["Height"])
            nt.links.new(bu.outputs[0], b.inputs["Normal"])
    if d["macro"]:  # the same picture, much larger and turned, as slow light and dark
        co, mp, t3, bw, dv, mx3 = (nt.nodes.new("ShaderNode" + k) for k in ("TexCoord", "Mapping", "TexImage", "RGBToBW", "Math", "Mix"))
        t3.image = t.image
        mp.inputs["Scale"].default_value = (0.173, 0.173, 1)
        mp.inputs["Rotation"].default_value = (0, 0, 0.6)
        dv.operation = "DIVIDE"
        dv.inputs[1].default_value = float(np.dot(d["avg"], (0.2126, 0.7152, 0.0722)))
        nt.links.new(co.outputs["UV"], mp.inputs[0]), nt.links.new(mp.outputs[0], t3.inputs[0]), nt.links.new(t3.outputs[0], bw.inputs[0]), nt.links.new(bw.outputs[0], dv.inputs[0])
        mx3.data_type, mx3.blend_type = "RGBA", "MULTIPLY"
        mx3.inputs["Factor"].default_value = d["macro"]
        nt.links.new(mul.outputs[2], mx3.inputs[6]), nt.links.new(dv.outputs[0], mx3.inputs[7]), nt.links.new(mx3.outputs[2], b.inputs["Base Color"])
    if d["nor"]:
        t4, sp, cb, nm, rm = (nt.nodes.new("ShaderNode" + k) for k in ("TexImage", "SeparateColor", "CombineColor", "NormalMap", "Math"))
        t4.image = bpy.data.images.load(B("tex", d["nor"]), check_existing=True)
        t4.image.colorspace_settings.name = "Non-Color"
        t4.image.alpha_mode = "CHANNEL_PACKED"
        cb.inputs[2].default_value, nm.inputs["Strength"].default_value = 1, d["nk"]
        rm.operation, rm.use_clamp, rm.inputs[1].default_value = "MULTIPLY", True, d["rk"]
        nt.links.new(t4.outputs[0], sp.inputs[0]), nt.links.new(sp.outputs[0], cb.inputs[0]), nt.links.new(sp.outputs[1], cb.inputs[1])
        nt.links.new(cb.outputs[0], nm.inputs["Color"]), nt.links.new(nm.outputs[0], b.inputs["Normal"])
        nt.links.new(sp.outputs[2], rm.inputs[0]), nt.links.new(rm.outputs[0], b.inputs["Roughness"])
    if d["mtex"]:
        t5 = nt.nodes.new("ShaderNodeTexImage")
        t5.image = bpy.data.images.load(B("tex", d["mtex"]), check_existing=True)
        t5.image.colorspace_settings.name = "Non-Color"
        nt.links.new(t5.outputs[0], b.inputs["Metallic"])
    if name == "pal":
        co, ns, mr, mx4 = (nt.nodes.new("ShaderNode" + k) for k in ("TexCoord", "TexNoise", "MapRange", "Mix"))
        ns.inputs["Scale"].default_value, ns.inputs["Detail"].default_value, ns.inputs["Roughness"].default_value = 24, 5, 0.6
        mr.inputs[1].default_value, mr.inputs[2].default_value, mr.inputs[3].default_value, mr.inputs[4].default_value = 0.3, 0.7, 0.80, 1.10
        mx4.data_type, mx4.blend_type = "RGBA", "MULTIPLY"
        mx4.inputs["Factor"].default_value = 1
        rr = nt.nodes.new("ShaderNodeMapRange")
        rr.inputs[1].default_value, rr.inputs[2].default_value, rr.inputs[3].default_value, rr.inputs[4].default_value = 0.3, 0.7, 0.38, 0.72
        nt.links.new(co.outputs["Object"], ns.inputs["Vector"]), nt.links.new(ns.outputs[0], mr.inputs[0]), nt.links.new(ns.outputs[0], rr.inputs[0])
        nt.links.new(mul.outputs[2], mx4.inputs[6]), nt.links.new(mr.outputs[0], mx4.inputs[7]), nt.links.new(mx4.outputs[2], b.inputs["Base Color"]), nt.links.new(rr.outputs[0], b.inputs["Roughness"])
    if d["coat"]:
        b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value = d["coat"], 0.04
    if d["relief"]:
        t2 = nt.nodes.new("ShaderNodeTexImage")
        t2.image = bpy.data.images.load(B("tex", d["relief"]), check_existing=True)
        t2.image.colorspace_settings.name = "Non-Color"
        sep, bu = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeBump")
        bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 1.0, 0.0014
        nt.links.new(t2.outputs[0], sep.inputs[0]), nt.links.new(sep.outputs[0], bu.inputs["Height"])
        nt.links.new(sep.outputs[1], b.inputs["Roughness"]), nt.links.new(bu.outputs[0], b.inputs["Normal"])
    if d["leaf"]:  # light comes through; every copy has its own tint
        tr, mx, see, m2 = (nt.nodes.new("ShaderNode" + k) for k in ("BsdfTranslucent", "MixShader", "BsdfTransparent", "MixShader"))
        ob, hsv, ran = nt.nodes.new("ShaderNodeObjectInfo"), nt.nodes.new("ShaderNodeHueSaturation"), nt.nodes.new("ShaderNodeMapRange")
        ran.inputs["To Min"].default_value, ran.inputs["To Max"].default_value = 0.78, 1.18
        nt.links.new(ob.outputs["Random"], ran.inputs[0]), nt.links.new(ran.outputs[0], hsv.inputs["Value"])
        nt.links.new(mul.outputs[2], hsv.inputs["Color"])
        for l in list(b.inputs["Alpha"].links):
            nt.links.remove(l)
        b.inputs["Alpha"].default_value = 1
        nt.links.new(hsv.outputs[0], b.inputs["Base Color"]), nt.links.new(hsv.outputs[0], tr.inputs["Color"])
        mx.inputs[0].default_value = 0.35
        nt.links.new(b.outputs[0], mx.inputs[1]), nt.links.new(tr.outputs[0], mx.inputs[2])
        cut = nt.nodes.new("ShaderNodeMath")
        cut.name, cut.operation, cut.inputs[1].default_value = "CUT", "GREATER_THAN", 0.45
        nt.links.new(t.outputs[1], cut.inputs[0]), nt.links.new(cut.outputs[0], m2.inputs[0])
        nt.links.new(see.outputs[0], m2.inputs[1]), nt.links.new(mx.outputs[0], m2.inputs[2])
        nt.links.new(m2.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    m.use_backface_culling = False
    m.diffuse_color = (*d["c"], d["a"])
    return m


INST = {}  # prototype part -> where its copies stand


def inst(proto, x, y, z, turn=0.0, s=1.0, sz=None):
    INST.setdefault(proto, []).append(_M[-1] @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Diagonal((s, s, sz or s, 1)))


def finish(collection):
    """Turns the piled-up shapes into objects of one collection, and forgets them."""
    out = []
    c = bpy.data.collections.new(collection)
    bpy.context.scene.collection.children.link(c)
    for (p, m), (V, F, U) in _parts.items():
        me = bpy.data.meshes.new(f"{p}.{m}")
        me.from_pydata(V, [], F)
        d = MATS[m]
        uv = me.uv_layers.new(name="UVMap").data
        nor = np.empty(len(me.polygons) * 3, np.float32)
        me.polygons.foreach_get("normal", nor)
        nor = np.abs(nor.reshape(-1, 3))
        tile = d["tile"]
        for k, q in enumerate(me.polygons):
            u = U[k]
            if u:
                for li, w in zip(q.loop_indices, u):
                    uv[li].uv = w
            else:  # flat projection along the main direction, in metres
                a = int(np.argmax(nor[k]))
                i, j = ((1, 2), (0, 2), (0, 1))[a]
                for li, vi in zip(q.loop_indices, F[k]):
                    uv[li].uv = (V[vi][i] / tile, V[vi][j] / tile)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(_tags.get(p, {}).get("sharp", 35)))
        if (p, m) in _soft:
            e, sh = np.empty(len(me.edges) * 2, np.int32), np.empty(len(me.edges), bool)
            me.edges.foreach_get("vertices", e), me.edges.foreach_get("use_edge_sharp", sh)
            key = lambda q: np.sort(np.asarray(q, np.int64).reshape(-1, 2), 1) @ np.array([1 << 32, 1])
            sh[np.isin(key(e), key(_soft[p, m]))] = False
            me.edges.foreach_set("use_edge_sharp", sh)
        me.materials.append(bl_material(m))
        if d["leaf"]:  # a crown is lit as one round thing, not card by card
            a = np.asarray(V, float) - np.array(_tags.get(p, {}).get("heart", (0, 0, 0)))
            a = a / np.maximum(np.linalg.norm(a, axis=1), 1e-9)[:, None] + (0, 0, 0.35)
            a = (a / np.linalg.norm(a, axis=1)[:, None])[np.concatenate([np.asarray(f) for f in F])]
            me.normals_split_custom_set(a.tolist())
        if (p, m) in _nor:
            c0, vi = np.empty(len(me.loops) * 3, np.float32), np.empty(len(me.loops), np.int32)
            me.corner_normals.foreach_get("vector", c0), me.loops.foreach_get("vertex_index", vi)
            W = np.zeros((len(V), 3))
            for n, q in _nor[p, m]:
                W[n:n + len(q)] = q
            L = np.linalg.norm(W, axis=1)
            W /= np.maximum(L, 1e-9)[:, None]
            me.normals_split_custom_set(np.where((L > 1e-9)[vi][:, None], W[vi], c0.reshape(-1, 3)).tolist())
        for n, T in enumerate(INST.get(p, [None])):
            ob = bpy.data.objects.new(me.name, me)
            if T is not None:
                ob.matrix_world = T
                ob["inst"] = n
            c.objects.link(ob)
            for k, v in _tags.get(p, {}).items():
                if k != "heart":
                    ob[k] = v
            ob["part"] = p
            out.append(ob)
    _parts.clear(), _soft.clear(), _nor.clear()
    return out
