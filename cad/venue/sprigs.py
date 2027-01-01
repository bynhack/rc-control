"""Blender: photographs twigs, fronds and grass of the scanned plants (assets/models, Poly Haven, CC0) into build/sprig_NAME.png, 1024 x 1024 and see-through.
foliage.py puts them together to tex/foliage.png.

Run: Blender -b --factory-startup -Y -P sprigs.py [-- names]"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(HERE, "assets", "models")
only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
UP = {"top": Matrix(), "front": Matrix.Rotation(-math.pi / 2, 4, "X")}  # turns the plant so that it lies in the picture, foot down
_mesh = {}


def load(f, o, view="top", part=None):
    """The mesh with its foot at the origin and height 1 along +y, seen from +z."""
    key = (f, o, view, part)
    if key in _mesh:
        return _mesh[key]
    with bpy.data.libraries.load(os.path.join(A, f, f + ".blend")) as (s, d):
        d.objects = [o]
    ob = d.objects[0]
    if f.startswith("fir"):  # its needles are made by a modifier
        sc = bpy.context.scene.collection.objects
        sc.link(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        print("FIR", o, len(me.polygons), len(ob.data.polygons), [m.name for m in ob.data.materials], [m and m.name for m in me.materials])
        sc.unlink(ob)
    else:
        ob.modifiers.clear()
        me = ob.data
    if part is not None:  # one loose piece only: the part-th longest
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        seen, groups = set(), []
        for v in bm.verts:
            if v in seen:
                continue
            st, g = [v], []
            seen.add(v)
            while st:
                q = st.pop()
                g.append(q)
                for e in q.link_edges:
                    w = e.other_vert(q)
                    if w not in seen:
                        seen.add(w), st.append(w)
            groups.append(g)
        groups.sort(key=len, reverse=True)
        print("PIECES", o, [len(g) for g in groups[:8]])
        keep = set(groups[part])
        P = np.array([v.co for v in groups[part]])
        mid = np.array([v.co for v in bm.verts]).mean(0)
        c = P.mean(0)
        w, E = np.linalg.eigh(np.cov((P - c).T))
        y, z = E[:, 2], E[:, 0]
        if (c - mid) @ y < 0:
            y = -y
        if z[2] < 0:
            z = -z
        x = np.cross(y, z)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in keep], context="VERTS")
        me = bpy.data.meshes.new("piece")
        bm.to_mesh(me)
        me.materials.append(ob.data.materials[0])
        me.transform(Matrix(np.vstack([np.c_[np.array([x, y, z]), [0, 0, 0]], [0, 0, 0, 1]]).tolist()))
    else:
        me.transform(UP[view] @ ob.matrix_world)
    P = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", P)
    P = P.reshape(-1, 3)
    k = np.argsort(P[:, 1])[:max(3, len(P) // 400)]
    foot = P[k].mean(0)
    foot[1] = P[:, 1].min()
    me.transform(Matrix.Scale(1 / (P[:, 1].max() - P[:, 1].min()), 4) @ Matrix.Translation(-Vector(foot.tolist())))
    _mesh[key] = me
    return me


def flat(name, rgb):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*rgb, 1), 0.8
    return m


def add(me, x=0.5, y=0.0, a=0.0, s=1.0, z=0.0, roll=0.0, flip=1):
    ob = bpy.data.objects.new("s", me)
    ob.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(-a, 4, "Z") @ Matrix.Rotation(roll, 4, "Y") @ Matrix.Diagonal((s * flip, s, s, 1))
    bpy.context.scene.collection.objects.link(ob)
    return ob


def fan(items, n, spread, s0, s1, seed, foot=0.0, side=0.0, roll=.5):
    """n plants growing from the foot of the picture like the ribs of a fan; more of them start half way up."""
    r = random.Random(seed)
    for k in range(n):
        a = spread * ((k + .5) / n * 2 - 1)
        k2 = r.randrange(len(items))
        add(load(*items[k2]), .5 + side * math.sin(a), foot, a + r.uniform(-.06, .06), r.uniform(s0, s1) * (1 - .12 * abs(a)), (k * 7 % n) * .05, r.uniform(-roll, roll), r.choice((-1, 1)))


def tiers(items, seed, n=16, s=(.34, .50), spread=.95):
    """Twigs set along five main twigs: a full spray."""
    spread *= .9
    r = random.Random(seed)
    for k in range(n):
        b = (k % 5 - 2) * .33
        t = .10 + .56 * ((k // 5 + r.random()) / math.ceil(n / 5))
        add(load(*items[r.randrange(len(items))]), .5 + math.sin(b) * t, math.cos(b) * t, b + r.uniform(-spread, spread) * .8, r.uniform(*s), k * .04, r.uniform(-.6, .6), r.choice((-1, 1)))


def disc(c, u, v, r0, n, f):
    return [c + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r0 * f(i) for i in range(n)]


def blossoms(where, r, seed, petal, eye, n=5):
    """Flowers of five cupped petals each, as one mesh."""
    q = random.Random(seed)
    V, F, M = [], [], []
    for p in where:
        nrm = Vector((q.gauss(0, .55), q.gauss(0, .55), 1)).normalized()
        u = nrm.orthogonal().normalized()
        w = nrm.cross(u)
        t0, s = q.uniform(0, 6.28), r * q.uniform(.75, 1.1)
        for k in range(n):
            t = t0 + 2 * math.pi * k / n
            d, e = u * math.cos(t) + w * math.sin(t), w * math.cos(t) - u * math.sin(t)
            b = len(V)
            for along, wide, up in ((.10, 0, .02), (.45, -.32, .16), (.45, 0, .05), (.45, .32, .16), (.86, -.30, .26), (.80, 0, .20), (.86, .30, .26), (1.0, -.13, .30), (1.0, .13, .30)):
                V.append(p + (d * along + e * wide + nrm * up) * s)
            f = [(0, 1, 2), (0, 2, 3), (1, 4, 5, 2), (2, 5, 6, 3), (4, 7, 5), (5, 7, 8), (5, 8, 6)]
            F += [tuple(b + i for i in g) for g in f]
            M += [q.randrange(len(petal))] * len(f)
        b = len(V)
        V += disc(p + nrm * s * .10, u, w, s * .15, 6, lambda i: 1)
        F.append(tuple(b + i for i in range(6))), M.append(len(petal))
    me = bpy.data.meshes.new("b")
    me.from_pydata(V, [], F)
    for m in (*petal, eye):
        me.materials.append(m)
    me.polygons.foreach_set("material_index", M)
    me.polygons.foreach_set("use_smooth", [True] * len(F))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("b", me))


TS = [("tree_small_02", f"tree_small_02_leaves_{k}_LOD0", v) for k, v in (("c", "top"), ("d", "top"), ("c", "top"))]
IS = [("island_tree_02", f"island_tree_leaves_{k}_LOD0", v) for k, v in (("a", "front"), ("b", "front"), ("c", "front"))]
FIR = [("fir_sapling_medium", f"fir_sapling_medium_twigs_{k}_LOD0", "top") for k in "abc"]
GR = [("grass_medium_01", f"grass_medium_01_{k}_LOD0", "front") for k in ("large_a", "large_b", "large_c", "mid_a", "mid_b", "mid_c")]
TALL = [("grass_medium_01", f"grass_medium_01_tall_{k}_LOD0", "front") for k in "abc"]
S4 = [("shrub_04", f"shrub_04_{k}_LOD0", "front") for k in "abcd"]
S3 = [("shrub_03", f"shrub_03_{k}_LOD0", "front") for k in "abcd"]
BR = [("island_tree_02", f"island_tree_branches_{k}_LOD0", "front") for k in "abcd"]


def leaf():
    fan(BR[1:3], 3, .6, .55, .7, 1), tiers(TS, 1, 24, (.32, .46))


def leaf2():
    fan(BR[1:3], 3, .6, .55, .7, 2), tiers(IS, 2, 26, (.30, .44))


def sakura():
    fan(BR, 5, .85, .72, .92, 3, roll=.3)
    bpy.context.view_layer.update()
    q, P = random.Random(4), []
    for o in bpy.context.scene.collection.objects:
        if o.type == "MESH":
            vs = [o.matrix_world @ v.co for v in o.data.vertices]
            P += [v for v in vs if v.y > .22]
    W = []
    for _ in range(330):  # in bunches along the twigs
        c = q.choice(P)
        W += [c + Vector((q.gauss(0, .022), q.gauss(0, .022), q.uniform(-.02, .05))) for _ in range(q.randrange(2, 6))]
    blossoms(W, .021, 5, [flat("p1", (.88, .55, .64)), flat("p2", (.92, .70, .76)), flat("p3", (.84, .43, .55)), flat("p4", (.95, .82, .85))], flat("eye", (.55, .12, .16)))


def spruce():
    add(load(*FIR[0]), a=0, s=.97), add(load(*FIR[2]), .5, .02, -.30, .66, -.1), add(load(*FIR[1]), .5, .02, .30, .66, -.1), add(load(*FIR[1]), .5, .22, .10, .70, .1), add(load(*FIR[2]), .5, .16, -.12, .72, .15)


def pine():
    P = [("pine_sapling_small", f"pine_sapling_small_{k}", "front") for k in "abc"]
    add(load(*P[0]), s=.97), add(load(*P[0]), .5, .02, .06, .90, -.3, 1.6), add(load(*P[2]), .5, .10, -.10, .84, .3, .8), add(load(*P[1]), .5, .16, .12, .74, .4)


def grass():
    r = random.Random(6)
    for k in range(9):
        add(load(*GR[k % 6]), .5 + .034 * (k - 4), 0, .05 * (k - 4) + r.uniform(-.08, .08), r.uniform(.36, .50) + .26 * (1 - abs(k - 4) / 4), k * .03, 0, r.choice((-1, 1)))


def flowers():
    r = random.Random(7)
    for k in range(6):
        add(load(*GR[k % 6]), .5 + .05 * (k - 2.5), 0, .08 * (k - 2.5), r.uniform(.32, .46), k * .03, 0, r.choice((-1, 1)))
    st = flat("stem", (.10, .17, .04))
    kinds = [([flat("w1", (.85, .84, .78)), flat("w2", (.78, .77, .72))], flat("y", (.75, .42, .03)), 8), ([flat("g1", (.86, .56, .03)), flat("g2", (.80, .46, .02))], flat("o", (.42, .20, .02)), 6), ([flat("v1", (.36, .22, .62)), flat("v2", (.46, .30, .70))], flat("y2", (.7, .5, .1)), 5)]
    W = [[], [], []]
    for k in range(13):
        x, h, l = .5 + r.gauss(0, .13), r.uniform(.50, .90), r.uniform(-.12, .12)
        cu = bpy.data.curves.new("s", "CURVE")
        cu.dimensions, cu.bevel_depth = "3D", .0032
        sp = cu.splines.new("POLY")
        sp.points.add(5)
        for i in range(6):
            t = i / 5
            sp.points[i].co = (x + l * t * t, h * t, .1 + .01 * k, 1)
        cu.materials.append(st)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("s", cu))
        W[k % 3].append(Vector((x + l, h, .13 + .01 * k)))
    for w, (p, e, n) in zip(W, kinds):
        blossoms(w, .040, 8, p, e, n)


def bush():
    tiers(S4, 8, 30, (.36, .54), 1.1)


def herb():
    fan(S3, 7, .5, .6, .92, 9, side=.12)


def reeds():
    fan(TALL, 11, .22, .72, .98, 10, side=.55, roll=.8), fan(GR, 4, .15, .30, .42, 11, side=.6)


def fern():
    for k, (a, q, f) in enumerate(((-.62, .78, 1), (.62, .78, -1), (-.20, .88, -1), (.22, .92, 1))):
        add(load("fern_02", "fern_02_c", "top", 0), .5, 0, a, q, k * .1, 0, f)


CELLS = dict(leaf=leaf, leaf2=leaf2, sakura=sakura, spruce=spruce, grass=grass, flowers=flowers, bush=bush, reeds=reeds, herb=herb, pine=pine, fern=fern)
for name, f in CELLS.items():
    if only and name not in only:
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mesh.clear()
    S = bpy.context.scene
    f()
    bpy.context.view_layer.update()
    k = dict(leaf=.86, leaf2=.84, bush=.80, sakura=.88, reeds=.95, grass=.90, flowers=.95).get(name, 1)  # nothing may touch the edge of the picture
    for o in S.collection.objects:
        o.matrix_world = Matrix.Translation((.5, .004, 0)) @ Matrix.Scale(k, 4) @ Matrix.Translation((-.5, 0, 0)) @ o.matrix_world
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    S.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    S.collection.objects.link(c)
    S.camera = c
    c.data.type, c.data.ortho_scale, c.location, c.data.clip_end = "ORTHO", 1.0, (.5, .5, 8), 50
    S.render.engine, S.cycles.device, S.cycles.samples, S.cycles.transparent_max_bounces = "CYCLES", "GPU", 48, 64
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "METAL"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "METAL"
    S.view_settings.view_transform, S.render.film_transparent = "Standard", True
    S.render.resolution_x = S.render.resolution_y = 1024
    S.render.image_settings.file_format, S.render.image_settings.color_mode = "PNG", "RGBA"
    S.render.filepath = os.path.join(HERE, "build", f"sprig_{name}.png")
    bpy.ops.render.render(write_still=True)
    print("SPRIG", name, flush=True)
