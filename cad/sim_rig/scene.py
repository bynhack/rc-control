"""The sim-rig scene in Blender, from build/parts.npz: sim_rig.blend, pictures in out/, and build/web.bin for page.py.

Run:  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P scene.py [-- norender]
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
B = lambda *p: os.path.join(HERE, *p)
info = json.load(open(B("build", "info.json")))
data = np.load(B("build", "parts.npz"))
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.unit_settings.length_unit = "MILLIMETERS"
MM = 0.001

# colour (linear), metal, roughness, glow
MATS = {
    "print": ((0.012, 0.012, 0.013), 0, 0.62, 0), "glass": ((0.004, 0.004, 0.005), 0, 0.12, 0), "screw": ((0.35, 0.35, 0.36), 1, 0.35, 0),
    "base": ((0.016, 0.0165, 0.018), 0.25, 0.5, 0), "qr": ((0.01, 0.01, 0.011), 0.7, 0.28, 0), "rim": ((0.010, 0.010, 0.011), 0.5, 0.42, 0),
    "rubber": ((0.017, 0.017, 0.018), 0, 0.6, 0), "plastic": ((0.009, 0.009, 0.010), 0, 0.45, 0), "gloss": ((0.006, 0.006, 0.007), 0, 0.15, 0),
    "white": ((0.75, 0.77, 0.8), 0, 0.6, 0.45), "led_green": ((0.02, 0.5, 0.08), 0, 0.4, 1.6), "led_yellow": ((0.8, 0.5, 0.02), 0, 0.4, 1.6), "led_red": ((0.12, 0.01, 0.01), 0, 0.4, 0),
    "tube": ((0.022, 0.023, 0.025), 0.35, 0.36, 0), "steel": ((0.03, 0.031, 0.033), 0.4, 0.45, 0), "pad": ((0.45, 0.46, 0.48), 0.9, 0.38, 0),
    "leather": ((0.016, 0.016, 0.017), 0, 0.5, 0), "thread": ((0.2, 0.2, 0.21), 0, 0.7, 0),
}


def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    rgb, metal, rough, glow = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rough
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*rgb, 1), glow
    m.diffuse_color = (*rgb, 1)
    return m


def picture(name, path, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path)
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0, 0, 0, 1), 0.25
    nt.links.new(t.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength
    return m


cols = {}


def coll(name):
    if name not in cols:
        cols[name] = bpy.data.collections.new(name)
        S.collection.children.link(cols[name])
    return cols[name]


GROUPS = {"fixed": "Base and stand", "wheel": "Wheel", "cluster": "P4 cluster", "monbar": "Monitor bar"}
pivot = bpy.data.objects.new("wheel_pivot", None)
pivot.empty_display_size = 0.08
pivot.location = Vector(info["axis"]) * MM
coll("Wheel").objects.link(pivot)


def add(name, me, mat, group):
    ob = bpy.data.objects.new(name, me)
    me.materials.append(mat)
    c = coll(GROUPS.get(group, "Monitor " + group[3:]))
    c.objects.link(ob)
    if group == "wheel":  # turn the wheel with wheel_pivot's Y rotation
        ob.parent = pivot
        ob.matrix_parent_inverse = Matrix.Translation(-pivot.location)
    ob["group"] = group
    return ob


for i, p in enumerate(info["parts"]):
    me = bpy.data.meshes.new(p["name"])
    me.from_pydata((data[f"v{i}"] * MM).tolist(), [], data[f"f{i}"].tolist())
    me.validate()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(p["smooth"]))
    add(p["name"], me, material(p["mat"]), p["group"])

# Lettering.
ax, rim_y, axz = info["axis"][0], info["axis"][1], info["axis"][2]
for k, (text, x, z, size, d) in enumerate(info["labels"]):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = text, size * 1.35 * MM, "CENTER", "CENTER", 2
    cu.offset = size * 0.012 * MM
    if text == "MOZA":
        cu.space_character = 1.1
    to = bpy.data.objects.new("t", cu)
    S.collection.objects.link(to)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(to.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(to)
    if d is None:  # on the base: its front above the shaft, leaning with the channel
        y = info["front_y"] - 0.3
        M = Matrix.Translation(Vector((x, y, axz + z - 4.4)) * MM) @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Diagonal((1.35, 1, 1, 1))
    else:
        M = Matrix.Translation(Vector((x, info["front_y"] - d, axz + z)) * MM) @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Diagonal((1.35 if text == "MOZA" else 1, 1, 1, 1))
    me.transform(M)
    add(f"label_{k}_{text.replace(' ', '')}", me, material("white"), "fixed" if d is None else "wheel")

# Pictures on the screens.
track = picture("track", B("data", "track.jpg"), 1.1)


def textured(name, v, f, uv, mat, group):
    me = bpy.data.meshes.new(name)
    me.from_pydata([[c * MM for c in q] for q in v], [], f)
    l = me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        l.data[loop.index].uv = uv[loop.vertex_index]
    return add(name, me, mat, group)


for s in info["screens"]:
    textured(s["name"], s["v"], s["f"], s["uv"], track, s["group"])
o, u, w = (np.array(q) for q in info["lcd"])
textured("cluster_lcd", [o, o + u, o + u + w, o + w], [(0, 1, 2), (0, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], picture("dash", B("data", "dash.png"), 1.3), "cluster")
for n in cols:
    if n.startswith("Monitor ") and n not in ("Monitor bar", "Monitor " + info["monitor"]):
        cols[n].hide_viewport = cols[n].hide_render = True

# ---- what the page needs ----------------------------------------------------------------------
head, blob = [], bytearray()


def pack(a, t):
    while len(blob) % 4:
        blob.append(0)
    at = len(blob)
    blob.extend(a.astype(t).tobytes())
    return [at, int(a.size)]


for ob in [o for c in cols.values() for o in c.objects if o.type == "MESH"]:
    me = ob.data
    me.calc_loop_triangles()
    nl = len(me.loops)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3) / MM
    vi = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", vi)
    nrm = np.empty(nl * 3, np.float32)
    me.corner_normals.foreach_get("vector", nrm)
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", tri)
    lo, hi = co.min(0), co.max(0)
    sc = max(float((hi - lo).max()), 1) / 65534
    P = np.round((co - lo) / sc - 32767).astype(np.int32)[vi]
    Q = np.round(nrm.reshape(-1, 3) * 63).astype(np.int32) * 2
    key = np.c_[P, Q]
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    tri = inv.reshape(-1)[tri]
    order = np.full(len(uniq), -1)  # in the order of use: packs tighter
    first = np.unique(tri, return_index=True)
    seq = first[0][np.argsort(first[1])]
    order[seq] = np.arange(len(seq))
    uniq, tri = uniq[seq], order[tri]
    h = dict(name=ob.name, mat=me.materials[0].name, group=ob["group"], lo=[round(float(x), 4) for x in lo], sc=sc, n=len(uniq),
             p=pack(np.diff(uniq[:, :3], axis=0, prepend=0).T, "<i2"), q=pack(uniq[:, 3:].T, "i1"), i=pack(np.diff(tri, prepend=0), "<i4"))
    if me.uv_layers and not ob.name.startswith("label"):  # lettering has UVs too, unused
        uv = np.empty(nl * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", uv)
        by = {tuple(k): uv[2 * j:2 * j + 2] for j, k in enumerate(key)}
        h["uv"] = [round(float(x), 5) for k in uniq for x in by[tuple(k)]]
    head.append(h)
open(B("build", "web.bin"), "wb").write(bytes(blob))
keep = {k: info[k] for k in ("lcd", "lcd_n", "axis", "front_y", "floor", "eye", "monitor", "monitor_c", "rim_ahead")}
json.dump(dict(meshes=head, mats={k: dict(c=v[0], m=v[1], r=v[2], e=v[3]) for k, v in MATS.items()}, **keep), open(B("build", "web.json"), "w"))
print("web", len(head), "meshes", sum(h["i"][1] // 3 for h in head), "triangles", len(blob), "bytes")

# ---- room, light, cameras -------------------------------------------------------------------------
room = coll("Room")


def plane(name, v, rgb, rough):
    me = bpy.data.meshes.new(name)
    me.from_pydata([[c * MM for c in q] for q in v], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new(name, me)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*rgb, 1), rough
    me.materials.append(m)
    room.objects.link(ob)


F = info["floor"]
plane("floor", [(-4000, -4000, F), (4000, -4000, F), (4000, 1400, F), (-4000, 1400, F)], (0.22, 0.2, 0.18), 0.5)
plane("wall", [(-4000, 1400, F), (4000, 1400, F), (4000, 1400, F + 3000), (-4000, 1400, F + 3000)], (0.42, 0.44, 0.46), 0.9)


def area(name, at, to, size, power, rgb=(1, 1, 1)):
    l = bpy.data.lights.new(name, "AREA")
    l.size, l.energy, l.color = size, power, rgb
    ob = bpy.data.objects.new(name, l)
    ob.location = Vector(at) * MM
    ob.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    room.objects.link(ob)


area("key", (-1500, -1200, 1500), (0, 0, 0), 1.2, 90)
area("top", (600, 200, 1700), (0, 0, 0), 1.6, 70, (1, 0.96, 0.9))
area("side", (1900, -300, 500), (0, 0, -100), 0.8, 30, (0.85, 0.92, 1))
S.world = bpy.data.worlds.new("w")
S.world.use_nodes = True
S.world.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.55, 0.6, 1)
S.world.node_tree.nodes["Background"].inputs[1].default_value = 0.35


def camera(name, at, to, fov):
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    c.data.sensor_fit, c.data.angle = "HORIZONTAL", math.radians(fov)
    c.data.clip_start = 0.01
    c.location = Vector(at) * MM
    c.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    room.objects.link(c)
    return c


eye = info["eye"]
cams = dict(driver=camera("Driver's eye", eye, (0, 60, 60), 62), orbit=camera("Outside", (-1700, -1650, 750), (0, -150, -260), 46), close=camera("Cluster close", (-330, -420, 190), (0, 20, 10), 46))
S.camera = cams["driver"]
S.render.engine = "CYCLES"
S.cycles.samples, S.cycles.use_denoising = 64, True
S.render.resolution_x, S.render.resolution_y = 1280, 800
bpy.ops.wm.save_as_mainfile(filepath=B("sim_rig.blend"), compress=True)
if "norender" not in sys.argv:
    S.render.image_settings.file_format = "JPEG"
    S.render.image_settings.quality = 88
    for n, cam, deg in (("driver_0", "driver", 0), ("driver_45", "driver", 45), ("driver_90", "driver", 90), ("outside", "orbit", 0), ("close", "close", 0)):
        pivot.rotation_euler = (0, math.radians(deg), 0)
        S.camera = cams[cam]
        S.render.filepath = B("out", f"blender_{n}.jpg")
        bpy.ops.render.render(write_still=True)
