"""Blender: bakes the light and writes build/web/ for page.py.

Run: Blender -b --factory-startup -P export.py -- [geo] [page names...]
geo: geometry, and light per vertex. Page names: light maps to bake (see PAGES); 'maps' = all. 'env' = surroundings for reflections.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import numpy as np

import build
from build import P, S, track, shop
from kit import *

args = sys.argv[sys.argv.index("--") + 1:]
OUT = lambda *p: B("build", "web", *p)
os.makedirs(OUT(), exist_ok=True)
PAGES = {"floor_mod": (512, 1024), "floor_race": (1024, 1024), "floor_sale": (1024, 1024), "floor_drift": (1024, 1024), "floor_arena": (2048, 1024),
         "street": (1024, 1024), "walls": (2048, 1024), "columns": (1024, 1024), "ceiling": (1024, 512), "beams": (1024, 512),
         "race_turf": (2048, 1365), "drift_turf": (2048, 1365), "big_turf": (2048, 1024), "race_road": (2048, 512), "drift_road": (2048, 512), "big_road": (2048, 512)}
page_of = {k: k for k in PAGES} | {"inner_road": "big_road", "wallpanels": "walls"}
FLAT = {k for k in PAGES if k.startswith("floor") or k.endswith("turf") or k == "street"}
GLOW = {k for k, d in MATS.items() if d["e"]}
ZONE = [("mod", 0, 4), ("race", 4, 12), ("sale", 12, 20), ("drift", 20, 28), ("arena", 28, 48)]


def zone_at(x):
    return next((i for i, z in enumerate(ZONE) if x < z[2]), 4)


# ---- the scene as the page has it: no parked cars, one pod for real ------------------------------
for o in [o for o in bpy.data.objects if o.get("show") == "car"]:
    bpy.data.objects.remove(o)
bpy.context.view_layer.layer_collection.children["Rig"].exclude = True
POD = (P.PODS["race"][1], P.POD_Y)
for e in bpy.data.collections["Pods"].objects[:]:
    if abs(e.location.x - POD[0]) < 0.01:
        bpy.data.objects.remove(e)
real = bpy.data.collections.new("RealPod")
S.collection.children.link(real)
for o in bpy.data.collections["Rig"].objects:
    n = o.copy()
    n.data = o.data.copy()
    n.location = (*POD, 0)
    n["part"], n["proto"] = "pod", "pod"
    real.objects.link(n)
    k = len(n.data.polygons)
    if k > 700 and o.get("part") == "rig" and "geo" in args:  # eight of them on a phone: thin out what is dense
        bpy.context.view_layer.update()
        d = n.modifiers.new("d", "DECIMATE")
        d.ratio = max(0.10, min(1, 1800 / k))
        me = bpy.data.meshes.new_from_object(n.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        n.modifiers.clear()
        n.data = me
bpy.context.view_layer.update()

shop_objs = [o for c in ("Shop", "Tracks", "RealPod") for o in bpy.data.collections[c].objects if o.type == "MESH"]
static = [o for o in shop_objs if "inst" not in o]
gids, info = {}, []
for o in static:
    m = o.data.materials[0].name
    show = o.get("show", "always")
    pod = o.get("proto") == "pod"
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    z = zone_at(sum(v.x for v in bb) / 8)
    pg = page_of.get(o["part"], "")
    if o["part"].startswith("beams") or o["part"] == "ceiling" or o["part"] in ("walls", "columns"):
        pg = page_of.get(o["part"], "")
    if m in ("panel", "black") and o["part"] != "wallpanels":
        pg = ""
    key = (m, show, "pod" if pod else z, pg)
    if key not in gids:
        gids[key] = len(info)
        info.append(dict(mat=m, show=show, zone=-1 if pod else z, page=pg, pod=pod))
    if o.data.users > 1:
        o.data = o.data.copy()
    a = o.data.attributes.new("gid", "INT", "FACE")
    a.data.foreach_set("value", np.full(len(o.data.polygons), gids[key], np.int32))
    o["gid"] = gids[key]


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o


joined = {}
for pg in PAGES:
    objs = [o for o in static if info[o["gid"]]["page"] == pg]
    if objs:
        joined[pg] = objs
lit = [o for o in static if not info[o["gid"]]["page"] and info[o["gid"]]["mat"] not in GLOW]
rest = [o for o in static if not info[o["gid"]]["page"] and info[o["gid"]]["mat"] in GLOW | {"track", "dash"}]
lit = [o for o in lit if o not in rest]
for pg in joined:
    joined[pg] = join(joined[pg], "page_" + pg)
for o in lit:  # big flat faces need points in the middle to carry light
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for _ in range(2):
        long = [e for e in bm.edges if e.calc_length() > 0.55]
        if not long:
            break
        by = {}
        for e in long:
            by.setdefault(min(12, int(e.calc_length() / 0.4)), []).append(e)
        for cuts, es in by.items():
            bmesh.ops.subdivide_edges(bm, edges=[e for e in es if e.is_valid], cuts=cuts, use_grid_fill=True)
    bm.to_mesh(o.data)
    bm.free()
painted = [o for o in lit if o["part"].endswith("_paint") or o["part"] == "marks"]
lit = join([o for o in lit if o not in painted], "lit")
lines = join(painted, "lines")
lines.visible_shadow = lines.visible_diffuse = False  # paint must not darken what it lies on
rest = join(rest, "rest")
print("lit", len(lit.data.polygons), "faces", len(lit.data.loops), "corners")

S.cycles.use_denoising = False
bk = S.render.bake
bk.use_pass_direct, bk.use_pass_indirect, bk.use_pass_color = True, True, False


def only(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def light_uv(o, pg):
    me = o.data
    uv0 = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers["UVMap"].data.foreach_get("uv", uv0)
    uv0 = uv0.reshape(-1, 2)
    l = me.uv_layers.new(name="Light")
    me.uv_layers.active = l
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    if pg in FLAT:
        p = co[vi][:, :2]
        lo, hi = p.min(0), p.max(0)
        uv = 0.004 + 0.992 * (p - lo) / (hi - lo)
        l.data.foreach_set("uv", uv.astype(np.float32).ravel())
    elif pg.endswith("road"):  # roads unrolled into rows
        ls = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_start", ls)
        tile = np.array([MATS[me.materials[q.material_index].name]["tile"] for q in me.polygons])
        a = uv0.reshape(-1, 4, 2) * tile[:, None, None]
        # two roads on one page: the narrower one goes after the other
        g = np.empty(len(me.polygons), np.int32)
        half = a[..., 1].max()
        c = co[vi].reshape(-1, 4, 3)
        wd = np.linalg.norm(c[:, 0, :2] - c[:, 1, :2], axis=1)
        inner = (wd < 0.25) & (pg == "big_road")
        L0 = a[~inner][..., 0].max()
        a[inner, :, 0] += L0 + 0.5
        # both halves across start at 0: tell them apart by the running distance, which continues over the crown
        L = a[..., 0].max()
        rows = {"race_road": 5, "drift_road": 7, "big_road": 5}[pg]
        rl = L / rows * 1.0001
        r = np.floor(a[..., 0].min(1) / rl).astype(int)
        u = (a[..., 0] - r[:, None] * rl) / (rl * 1.02) + 0.005
        v = (r[:, None] + 0.05 + 0.9 * a[..., 1] / half) / rows
        l.data.foreach_set("uv", np.stack([u, v], -1).astype(np.float32).ravel())
    else:
        only(o)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")


for pg, o in joined.items():
    light_uv(o, pg)
used = {m for o in joined.values() for m in o.data.materials}
for pg in PAGES:
    if pg not in joined or not (pg in args or "maps" in args):
        continue
    o = joined[pg]
    im = bpy.data.images.new("bake_" + pg, *PAGES[pg], float_buffer=True, alpha=False)
    im.colorspace_settings.name = "Non-Color"
    for m in o.data.materials:
        nt = m.node_tree
        t = nt.nodes.get("BAKE") or nt.nodes.new("ShaderNodeTexImage")
        t.name, t.image = "BAKE", im
        nt.nodes.active = t
    S.cycles.samples = 384
    bk.target, bk.margin = "IMAGE_TEXTURES", 6
    only(o)
    bpy.ops.object.bake(type="DIFFUSE")
    px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(px)
    np.save(OUT(f"lm_{pg}.npy"), px.reshape(im.size[1], im.size[0], 4)[::-1, :, :3].astype(np.float16))
    print("BAKED", pg, float(px.max()), flush=True)

if "env" in args:
    S.render.engine = "CYCLES"
    S.cycles.samples, S.cycles.use_denoising = 128, True
    S.view_settings.view_transform = "Raw"
    S.render.image_settings.file_format = "OPEN_EXR"
    S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 512, 256, 100
    for i, (x, y, z) in enumerate(((2.6, 3.4, 1.5), (8.2, 3.5, 1.5), (16, 4.0, 1.7), (24.1, 3.5, 1.5), (38.3, 4.0, 1.7), (24, -9, 3))):
        c = build.camera(f"env{i}", (x, y, z), (x, y + 1, z), 60)
        c.data.type = "PANO"
        c.data.panorama_type = "EQUIRECTANGULAR"
        S.camera = c
        S.render.filepath = OUT(f"env{i}.exr")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(OUT(f"env{i}.exr"))
        im.colorspace_settings.name = "Non-Color"
        px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(px)
        np.save(OUT(f"env{i}.npy"), px.reshape(im.size[1], im.size[0], 4)[::-1, :, :3])
        print("ENV", i, flush=True)

if "geo" in args:
    # leaves are measured at the corners of their cards, where the picture is see-through: solid for the measuring ray only
    for m in bpy.data.materials:
        if m.node_tree and "CUT" in m.node_tree.nodes:
            nt = m.node_tree
            c, lp, mx = nt.nodes["CUT"], nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMath")
            mx.operation = "MAXIMUM"
            to = [l.to_socket for l in c.outputs[0].links]
            nt.links.new(c.outputs[0], mx.inputs[0]), nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[1])
            for t in to:
                nt.links.new(mx.outputs[0], t)
    # ---- light at every vertex, at every copy of a tree, and along the roads for the cars
    copies = {}
    REPEATED = [o for c in ("Shop", "Tracks") for o in bpy.data.collections[c].objects if "inst" in o]
    for o in shop_objs[:]:
        try:
            if "inst" in o:
                copies.setdefault(o["part"], {}).setdefault(o["inst"], o)
        except ReferenceError:
            pass
    probes, where = [], []
    top = {p: max(max(v.co.z for v in o.data.vertices) for o in shop_objs_of) for p, shop_objs_of in
           {p: [o for o in REPEATED if o.get("part") == p and o.get("inst") == 0] for p in copies}.items()}
    for p, d in copies.items():
        for k in sorted(d):
            M = d[k].matrix_world
            # on the shelves the light is measured just in front of a thing, not in the gap above it
            q = M @ (Vector((0.37, 0, 0.10)) if p == "tyre" else Vector((0, 0, top[p])) if p != "carton" and not p.startswith("sold_") else Vector((0, -0.10, 0.12)) if p == "carton" else Vector((0.15, 0, 0.05)))
            where.append((p, k))
            probes.append((q.x, q.y, q.z + 0.012))
    nr = len(probes)
    stations = {}
    for z, rds in track.ROADS.items():
        o = Vector((*(P.SMALL[z] if z in P.SMALL else P.BIG), P.TABLE_H))
        for j, rd in enumerate(rds):
            stations[f"{z}{j}"] = (len(probes), len(range(0, rd.n, 8)))
            for i in range(0, rd.n, 8):
                probes.append((rd.P[i, 0] + o.x, rd.P[i, 1] + o.y, rd.P[i, 2] + o.z + 0.06))
    V, F = [], []
    for x, y, z in probes:
        a = len(V)
        V += [(x - .008, y - .008, z), (x + .008, y - .008, z), (x + .008, y + .008, z), (x - .008, y + .008, z)]
        F.append((a, a + 1, a + 2, a + 3))
    me = bpy.data.meshes.new("probe")
    me.from_pydata(V, [], F)
    me.materials.append(bl_material("white"))
    pr = bpy.data.objects.new("probe", me)
    S.collection.objects.link(pr)
    pr.visible_shadow = pr.visible_diffuse = pr.visible_glossy = False
    S.cycles.samples = 160
    bk.target = "VERTEX_COLORS"
    for o in (lit, lines, pr):
        c = o.data.color_attributes.new("light", "FLOAT_COLOR", "CORNER")
        o.data.color_attributes.active_color = c
        only(o)
        bpy.ops.object.bake(type="DIFFUSE")
        print("VERTEX", o.name, flush=True)

    def corners(o, name):
        a = np.empty(len(o.data.loops) * 4, np.float32)
        o.data.color_attributes[name].data.foreach_get("color", a)
        return a.reshape(-1, 4)[:, :3]
    pl = corners(pr, "light").reshape(-1, 4, 3).mean(1)

    # one copy of everything that is repeated gets its own light, as a share of what falls on it from above
    share, a = {}, 0
    for p, d in copies.items():
        ks = sorted(d)
        q = pl[a:a + len(ks)].mean(1)
        a += len(ks)
        b = int(np.argsort(q)[int(len(q) * 0.8)])
        share[p] = (ks[b], float(q[b]))
    models, pid = [], []
    for o in [o for o in REPEATED if o.get("part") in share and o.get("inst") == share[o["part"]][0]]:
        n = o.copy()
        n.data = o.data.copy()
        n.data.attributes.new("pid", "INT", "FACE").data.foreach_set("value", np.full(len(n.data.polygons), len(pid), np.int32))
        pid.append((o["part"], o.data.materials[0].name, np.array(o.matrix_world)))
        S.collection.objects.link(n)
        o.hide_render = True
        models.append(n)
    models = join(models, "models")
    c = models.data.color_attributes.new("light", "FLOAT_COLOR", "CORNER")
    models.data.color_attributes.active_color = c
    only(models)
    bpy.ops.object.bake(type="DIFFUSE")
    print("VERTEX models", flush=True)

    # ---- meshes
    head, arrays = [], {}

    def grab(o, extra, sel=None, light=None, uv2=False, origin=(0, 0, 0), back_to=None):
        me = o.data
        me.calc_loop_triangles()
        nl = len(me.loops)
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        vi = np.empty(nl, np.int32)
        me.loops.foreach_get("vertex_index", vi)
        nrm = np.empty(nl * 3, np.float32)
        me.corner_normals.foreach_get("vector", nrm)
        uv = np.empty(nl * 2, np.float32)
        ul = me.uv_layers.get("UVMap") or me.uv_layers[0]
        ul.data.foreach_get("uv", uv)
        tri = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("loops", tri)
        tri = tri.reshape(-1, 3)
        pol = np.empty(len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get("polygon_index", pol)
        if sel is not None:
            tri = tri[sel[pol]]
        if not len(tri):
            return
        use = np.unique(tri)
        cols = [co.reshape(-1, 3)[vi[use]] - np.array(origin, np.float32), nrm.reshape(-1, 3)[use], uv.reshape(-1, 2)[use]]
        if back_to is not None:
            I = np.linalg.inv(back_to)
            cols[0] = (cols[0] @ I[:3, :3].T + I[:3, 3]).astype(np.float32)
            w = cols[1] @ back_to[:3, :3]
            cols[1] = (w / np.linalg.norm(w, axis=1)[:, None]).astype(np.float32)
        keyc = [np.round(cols[0] * 5000), np.round(cols[1] * 60), np.round(cols[2] * 2000)]
        if uv2:
            w = np.empty(nl * 2, np.float32)
            me.uv_layers["Light"].data.foreach_get("uv", w)
            cols.append(w.reshape(-1, 2)[use])
            keyc.append(np.round(cols[-1] * 16000))
        K = np.concatenate(keyc, 1).astype(np.int64)
        _, first, inv = np.unique(K, axis=0, return_index=True, return_inverse=True)
        inv = inv.ravel()
        if light is not None:  # corners that end up as one vertex share the mean light
            s = np.zeros((len(first), 3))
            np.add.at(s, inv, light[use])
            cols.append((s / np.bincount(inv)[:, None]).astype(np.float32)[inv])
        back = np.zeros(nl, np.int32)
        back[use] = inv
        k = len(head)
        names = ["p", "n", "uv"] + (["uv2"] if uv2 else []) + (["l"] if light is not None else [])
        for nm, c in zip(names, cols):
            arrays[f"{k}_{nm}"] = c[first]
        arrays[f"{k}_i"] = back[tri].astype(np.int32)
        head.append(dict(extra, has=names))

    def gid_of(o):
        g = np.empty(len(o.data.polygons), np.int32)
        o.data.attributes["gid"].data.foreach_get("value", g)
        return g
    for o in (lit, lines):
        g, L = gid_of(o), corners(o, "light")
        for k in np.unique(g):
            grab(o, dict(info[k], kind="pod" if info[k]["pod"] else "vertex"), g == k, L, origin=(*POD, 0) if info[k]["pod"] else (0, 0, 0))
    g = gid_of(rest)
    for k in np.unique(g):
        grab(rest, dict(info[k], kind="pod" if info[k]["pod"] else "glow"), g == k, origin=(*POD, 0) if info[k]["pod"] else (0, 0, 0))
    for pg, o in joined.items():
        g = gid_of(o)
        for k in np.unique(g):
            grab(o, dict(info[k], kind="map"), g == k, uv2=True)
    inst_out, at_ = {}, 0
    for p, d in copies.items():
        ks = sorted(d)
        inst_out[p] = dict(m=[[round(v, 5) for r in d[k].matrix_world.transposed() for v in r[:3]] for k in ks], l=np.round(pl[at_:at_ + len(ks)], 4).tolist())
        at_ += len(ks)
    g, L = np.empty(len(models.data.polygons), np.int32), corners(models, "light").mean(1)
    models.data.attributes["pid"].data.foreach_get("value", g)
    for k, (p, m, M) in enumerate(pid):
        L1 = np.clip(L / max(share[p][1], 1e-3), 0, 1.5)
        grab(models, dict(kind="inst", part=p, mat=m, show="always", zone=0, page=""), g == k, np.repeat(L1[:, None], 3, 1), back_to=M)
    import cars
    for c in cars.NAMES:
        part("car_" + c)
        cars.car(c, wheels=False)
    part("car_wheel")
    with at(scale=0.001):
        cars.wheel()
    for o in finish("CarProtos"):
        grab(o, dict(kind="car", part=o["part"], mat=o.data.materials[0].name, show="always", zone=0, page=""))
    roads = {k: dict(p=np.round(track.ROADS[k[:-1]][int(k[-1])].P, 4).tolist(), l=np.round(pl[a:a + n], 4).tolist()) for k, (a, n) in stations.items()}
    rigmats = {}
    for m in {h["mat"] for h in head} - set(MATS):
        b = bpy.data.materials[m].node_tree.nodes["Principled BSDF"].inputs
        rigmats[m] = dict(c=list(b["Base Color"].default_value)[:3], m=b["Metallic"].default_value, r=b["Roughness"].default_value, e=b["Emission Strength"].default_value, tex=None, tile=1, a=1, bump=0)
    np.savez(OUT("geo.npz"), **arrays)
    json.dump(dict(meshes=head, inst=inst_out, roads=roads, mats={**MATS, **rigmats}, pods=[[x, P.POD_Y] for xs in P.PODS.values() for x in xs],
                   wheels=[[(x - cars.L / 2) / 1000, s * cars.WHEEL_Y / 1000, cars.WZ / 1000] for x in cars.WHEELS for s in (1, -1)], tables={**{k: [*v, P.TABLE_H] for k, v in P.SMALL.items()}, "big": [*P.BIG, P.TABLE_H]}), open(OUT("geo.json"), "w"))
    print("GEO", len(head), "meshes", sum(len(v) for k, v in arrays.items() if k.endswith("_i")), "triangles")
