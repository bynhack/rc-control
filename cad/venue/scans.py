"""Blender: turns the scanned things of assets/models (Poly Haven, CC0) into light meshes on common picture sheets.

data/scans.npz            name|material|V, F, U: metres, standing on z = 0 (wall tools hang from z = 0, their back at y = 0)
tex/scan.jpg, scan_n.png, scan_m.png      colour; slope + roughness; metal
tex/scanleaf.png          leaves and things with holes, see-through

Run: Blender -b --factory-startup -Y -P scans.py          Use: kit.scan("drill")"""
import glob
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(HERE, "assets", "models")
X90, Y90, Z90 = (Matrix.Rotation(math.pi / 2, 4, a) for a in "XYZ")
I = Matrix()
# name: (file, objects, triangles, rotation, "wall" or "base")
ITEMS = {
    "drill": ("Drill_01", "Drill_01", 1800, I, "wall"), "adjwrench": ("adjustable_wrench", "adjustable_wrench*", 900, I, "wall"), "vise": ("bench_vice_01", "bench_vice*", 2600, I, "base"),
    "box": ("cardboard_box_01", "cardboard_box_01", 500, I, "base"), "wrench": ("combination_wrench", "combination_wrench", 600, X90, "wall"), "hammer": ("cross_pein_hammer", "cross_pein_hammer", 600, I, "wall"),
    "driver_f": ("flathead_screwdriver", "flathead_screwdriver", 500, I, "wall"), "driver": ("screwdriver", "screwdriver", 600, I, "wall"), "extinguisher": ("korean_fire_extinguisher_01", "korean_fire_extinguisher_01", 3000, I, "base"),
    "oil": ("lubricant_spray", "lubricant*", 900, I, "base"), "tape": ("measuring_tape_01", "measuring_tape_01", 700, I, "base"), "stool_a": ("metal_stool_01", "metal_stool_01", 3000, I, "base"), "stool_b": ("metal_stool_02", "metal_stool_02", 2400, I, "base"),
    "chest": ("metal_tool_chest", "metal_tool_chest*", 5000, I, "base"), "toolbox": ("metal_toolbox", "metal_toolbox*", 4000, I, "base"), "pipewrench": ("pipe_wrench", "pipe_wrench", 800, I, "wall"), "crate": ("plastic_crate_02", "plastic_crate_02", 1200, I, "base"),
    "pliers": ("pliers", "pliers*", 800, I, "wall"), "pliers_g": ("tongue_groove_pliers", "tongue*", 800, X90, "wall"), "ratchet": ("ratchet_wrench", "ratchet_wrench", 700, I, "wall"), "meter": ("retro_multimeter", "retro*", 2600, I, "base"),
    "spray_a": ("spray_paint_bottles_02", "spray_paint_bottles_02", 900, I, "base"), "spray_b": ("spray_paint_bottles_02", "spray_paint_bottles_02_dented", 900, I, "base"), "cart": ("tool_cart", "tool_cart", 6000, I, "base"),
    "wine_a": ("wine_bottles_01", "wine_bottles_01_champagne", 600, I, "base"), "wine_b": ("wine_bottles_01", "wine_bottles_01_burgundy", 600, I, "base"), "wine_c": ("wine_bottles_01", "wine_bottles_01_bordeaux", 600, I, "base"), "wine_d": ("wine_bottles_01", "wine_bottles_01_alsace", 600, I, "base"),
    "tyre": ("old_tyre", "old_tyre", 1500, X90, "base"), "lamp": ("street_lamp_01", "street_lamp_01", 1000, I, "base"), "stump": ("tree_stump_01", "tree_stump_01", 500, I, "base"),
    "rock_a": ("rock_moss_set_01", "rock_moss_set_01_rock01", 420, I, "base"), "rock_b": ("rock_moss_set_01", "rock_moss_set_01_rock04", 420, I, "base"), "rock_c": ("rock_moss_set_01", "rock_moss_set_01_rock05", 420, I, "base"), "rock_d": ("namaqualand_boulder_05", "namaqualand_boulder_05_LOD0", 420, I, "base"),
    "plant_a": ("potted_plant_01", "potted_plant_01*", 9000, I, "base"), "plant_b": ("potted_plant_02", "potted_plant_02*", 9000, I, "base"), "plant_c": ("potted_plant_04", "potted_plant_04*", 2600, I, "base")}
LEAF = {"potted_plant_01_leaves", "potted_plant_02_leaves", "plastic_crate_02"}
SMALL = {"screwdriver", "measuring_tape", "ratchet_wrench", "paper", "vinea", "intertwine", "clearwater"}
SKIP = ("_wine_", "multimeter_glass", "extinguisher_01_glass", "street_lamp_01_glass")  # what is inside, or a clear pane in front
PLAIN = {"glass_green": "wine_g", "glass_clear": "wine_r", "glass_orange": "wine_r", "glass_yellow": "wine_y", "street_lamp_01_bulb": "glow"}  # plain materials of the kit
found, sheets = {}, {}


def pic(folder, m, kind):
    """The picture of one kind that belongs to a material."""
    fs = [f for f in glob.glob(os.path.join(A, folder, "textures", "*")) for k in kind if f"_{k}_1k" in f]
    key = m.lower().replace("korean_fire_extinguisher_01_", "").replace("wine_bottles_01_", "")
    best = [f for f in fs if m.lower() in os.path.basename(f).lower()] or [f for f in fs if key in os.path.basename(f).lower()] or [f for f in fs if os.path.basename(f).lower().startswith(folder.lower() + "_" + kind[0])]
    return min(best, key=len) if best else None


def pixels(f, n, colour):
    im = bpy.data.images.load(f, check_existing=False)
    im.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    if im.size[0] != n:
        im.scale(n, n)
    a = np.empty(n * n * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(n, n, 4)  # first row is the bottom one


out, todo = {}, []
for name, (folder, pat, tris, rot, how) in ITEMS.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(os.path.join(A, folder, folder + ".blend")) as (s, d):
        d.objects = [o for o in s.objects if o == pat or (pat.endswith("*") and o.startswith(pat[:-1]))]
    obs = [o for o in d.objects if o and o.type == "MESH" and not o.name.startswith("wdg") and len(o.data.polygons)]
    for o in obs:
        bpy.context.scene.collection.objects.link(o)
        for m in list(o.modifiers):
            if m.type in ("ARMATURE", "NODES", "MASK", "WEIGHTED_NORMAL", "DATA_TRANSFER", "SUBSURF"):
                o.modifiers.remove(m)
    bpy.context.view_layer.update()
    total = sum(len(o.data.polygons) for o in obs)
    P = []  # one entry per object and material: V, corner uv, triangles
    for o in obs:
        n = len(o.data.polygons)
        want = tris if len(obs) == 1 else tris * (n / total) ** 0.55 / sum((len(q.data.polygons) / total) ** 0.55 for q in obs)
        o.data.calc_loop_triangles()
        t = len(o.data.loop_triangles)
        if t > want:
            m = o.modifiers.new("d", "DECIMATE")
            m.ratio, m.use_collapse_triangulate = max(want / t, 0.002), True
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    base = None
    for o in obs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(rot @ o.matrix_world)
        me.calc_loop_triangles()
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        if o.name == "bench_vice_frame":
            base = co[:, 2].min()
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers.active.data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        T = len(me.loop_triangles)
        v, l, mi = np.empty(T * 3, np.int32), np.empty(T * 3, np.int32), np.empty(T, np.int32)
        me.loop_triangles.foreach_get("vertices", v), me.loop_triangles.foreach_get("loops", l), me.loop_triangles.foreach_get("material_index", mi)
        v, l = v.reshape(-1, 3), l.reshape(-1, 3)
        for k in np.unique(mi):
            m = me.materials[k].name.split(".")[0]
            if any(q in m for q in SKIP):
                continue
            P.append([m, co, v[mi == k], uv[l[mi == k]]])
    if name == "extinguisher":  # without its floor stand
        for p in P:
            p[2:] = (lambda keep: [p[2][keep], p[3][keep]])(p[1][p[2]][:, :, 2].min(1) > 0.108)
    Q = np.concatenate([p[1][p[2]].reshape(-1, 3) for p in P])
    lo, hi = Q.min(0), Q.max(0)
    o0 = np.array([(lo[0] + hi[0]) / 2, hi[1], hi[2]]) if how == "wall" else np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2] if base is None else base])
    for m in sorted({p[0] for p in P}):
        V, F, U, n = [], [], [], 0
        for p in P:
            if p[0] == m:
                use, inv = np.unique(p[2], return_inverse=True)
                V.append(p[1][use] - o0), F.append(inv.reshape(-1, 3) + n), U.append(p[3])
                n += len(use)
        U = np.concatenate(U)
        leaf = m in LEAF
        out[f"{name}|{m}"] = (np.concatenate(V), np.concatenate(F), U, leaf)
        if m not in found and not any(q in m for q in PLAIN):
            found[m] = (folder, leaf)
    print("SCAN", name, "size", np.round(hi - lo, 3), "tris", sum(len(p[2]) for p in P), sorted({p[0] for p in P}), flush=True)

# ---- the sheets: squares of 1024 or 512, eight thousand wide
bpy.ops.wm.read_factory_settings(use_empty=True)
place = {}
for leaf, W, H in ((False, 8, 4), (True, 2, 2)):
    ms = [m for m in found if found[m][1] == leaf]
    big = [m for m in ms if not any(k in m for k in SMALL)]
    x = y = 0
    slots = [(i, j) for j in range(H) for i in range(W)]
    assert len(big) + math.ceil((len(ms) - len(big)) / 4) <= len(slots), (len(big), len(ms), len(slots))
    for m, (i, j) in zip(big, slots):
        place[m] = (i * 1024, j * 1024, 1024)
    for k, m in enumerate([m for m in ms if m not in big]):
        i, j = slots[len(big) + k // 4]
        place[m] = (i * 1024 + 512 * (k % 2), j * 1024 + 512 * (k % 4 // 2), 512)
    C, N, M = np.zeros((H * 1024, W * 1024, 4), np.float32), np.zeros((H * 1024, W * 1024, 3), np.float32), np.zeros((H * 1024, W * 1024), np.float32)
    N[:] = (0.5, 0.5, 0.6)
    C[..., 3] = 0 if leaf else 1
    for m in ms:
        f = found[m][0]
        x, y, n = place[m]
        q = (slice(y, y + n), slice(x, x + n))
        g = {k: pic(f, m, v) for k, v in dict(c=("diff",), a=("alpha", "opacity"), n=("nor_gl",), r=("rough", "roughness"), m=("metal", "metallic")).items()}
        print("PIC", m, {k: v and os.path.basename(v) for k, v in g.items()}, flush=True)
        if g["c"]:
            C[q][..., :3] = pixels(g["c"], n, True)[..., :3]
        if leaf and g["a"]:
            C[q][..., 3] = pixels(g["a"], n, False)[..., 0]
        if g["n"]:
            N[q][..., :2] = pixels(g["n"], n, False)[..., :2]
        if g["r"]:
            N[q][..., 2] = pixels(g["r"], n, False)[..., 0]
        if g["m"]:
            M[q] = pixels(g["m"], n, False)[..., 0]
    np.savez(os.path.join(HERE, "build", "scan_leaf.npz" if leaf else "scan_solid.npz"), c=C.astype(np.float16)[::-1], n=N.astype(np.float16)[::-1], m=M.astype(np.float16)[::-1])
    sheets[leaf] = (W * 1024, H * 1024)
save = {}
for k, (V, F, U, leaf) in out.items():
    m = k.split("|")[1]
    p = next((v for q, v in PLAIN.items() if q in m), None)
    if p:
        key = f"{k.split('|')[0]}|{p}|{m}"
        save[key + "|V"], save[key + "|F"], save[key + "|U"] = V.astype(np.float32), F.astype(np.int32), U.astype(np.float32)
        continue
    x, y, n = place[m]
    W, H = sheets[leaf]
    u = U - np.floor(U.mean(1, keepdims=True))
    u = np.clip(u, 0.001, 0.999) if (u.min() > -0.2 and u.max() < 1.2) else u % 1.0
    key = k.split("|")[0] + "|" + ("scanleaf" if leaf else "scan") + "|" + k.split("|")[1]
    save[key + "|V"], save[key + "|F"], save[key + "|U"] = V.astype(np.float32), F.astype(np.int32), ((u * n + (x, y)) / (W, H)).astype(np.float32)
np.savez_compressed(os.path.join(HERE, "data", "scans.npz"), **save)
print("SCANS", len(save) // 3, "meshes")
