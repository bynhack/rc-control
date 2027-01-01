"""Blender: builds the whole venue. Run: Blender -b --factory-startup -P build.py -- [draft names...]"""
import math
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
from kit import *
import plan as P
import shop

S = bpy.context.scene
for z in ("race", "drift"):  # the screens show out/fpv_*.jpg; render those once more after a change to the tracks
    f = B("out", f"fpv_{z}.jpg")
    if os.path.exists(f):
        shutil.copy(f, B("tex", f"tv_{z}.jpg"))
    elif not os.path.exists(B("tex", f"tv_{z}.jpg")):
        shutil.copy(B("..", "sim_rig", "data", "track.jpg"), B("tex", f"tv_{z}.jpg"))
shop.shop()
finish("Shop")

# ---- the user's own rig, eight times -----------------------------------------------------------
with bpy.data.libraries.load(B("..", "sim_rig", "sim_rig.blend")) as (src, dst):
    dst.collections = [c for c in src.collections if c in ("Base and stand", "Wheel", "P4 cluster", "Monitor bar", "Monitor 32")]
rig = bpy.data.collections.new("Rig")
S.collection.children.link(rig)
dg = bpy.context.evaluated_depsgraph_get()
objs = [o for c in dst.collections for o in c.objects if o.type == "MESH"]
tmp = bpy.data.collections.new("tmp")
S.collection.children.link(tmp)
for c in dst.collections:
    c.hide_viewport = c.hide_render = False
    tmp.children.link(c)
bpy.context.view_layer.update()
FLOOR = 0.691 - 0.0 # wheel centre above the floor, see ../sim_rig/dims.py
import json
FLOOR = -json.load(open(B("..", "sim_rig", "build", "web.json")))["floor"] / 1000
rigs = []
for o in objs:
    me = o.data.copy()
    me.transform(Matrix.Translation((0, 0, FLOOR)) @ o.matrix_world)
    n = bpy.data.objects.new("rig_" + o.name, me)
    n["part"], n["proto"] = "rig", "pod"
    rig.objects.link(n)
    rigs.append(n)
for c in dst.collections:
    for o in list(c.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(c)
bpy.data.collections.remove(tmp)
lo = min((v.co.y for o in rigs for v in o.data.vertices))
hi = max((v.co.y for o in rigs for v in o.data.vertices))
print("rig y", lo, hi, "floor", FLOOR)
bpy.data.materials["track"].node_tree.nodes["Image Texture"].image = bpy.data.images.load(B("tex", "tv_race.jpg"), check_existing=True)
for o in rigs:
    o.data.transform(Matrix.Translation((0, -(lo + hi) / 2 - 0.0, 0.007)))
    rigcol = o
shell = [o for o in bpy.data.collections["Shop"].objects if o.get("proto") == "pod"]
for o in shell:
    bpy.data.collections["Shop"].objects.unlink(o)
    rig.objects.link(o)
lc = bpy.context.view_layer.layer_collection.children["Rig"]
lc.exclude = True
pods = bpy.data.collections.new("Pods")
S.collection.children.link(pods)
for xs in P.PODS.values():
    for x in xs:
        e = bpy.data.objects.new("pod", None)
        e.instance_type, e.instance_collection = "COLLECTION", rig
        e.location = (x, P.POD_Y, 0)
        pods.objects.link(e)

if os.path.exists(B("track.py")):
    import track
    track.tracks()
    finish("Tracks")
    if hasattr(track, "after"):
        track.after()

# ---- light -------------------------------------------------------------------------------------
L = bpy.data.collections.new("Lights")
S.collection.children.link(L)
WARM, NEUTRAL = (1.0, 0.72, 0.46), (1.0, 0.88, 0.74)


def spot(x, y, z, tx, ty, tz, power, deg=60, rgb=WARM, r=0.12, blend=0.6):
    l = bpy.data.lights.new("spot", "SPOT")
    l.energy, l.color, l.spot_size, l.spot_blend, l.shadow_soft_size = power, rgb, math.radians(deg), blend, r
    o = bpy.data.objects.new("spot", l)
    o.location = (x, y, z)
    o.rotation_euler = (Vector((tx, ty, tz)) - Vector((x, y, z))).to_track_quat("-Z", "Y").to_euler()
    L.objects.link(o)


def strip(x0, x1, y, z, power, rgb=NEUTRAL):
    l = bpy.data.lights.new("strip", "AREA")
    l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", x1 - x0, 0.06, power, rgb
    o = bpy.data.objects.new("strip", l)
    o.location = ((x0 + x1) / 2, y, z)
    L.objects.link(o)


for x0, x1, y, w in ((0.6, 3.6, 4.2, 55), (4.6, 11.4, 4.0, 75), (12.7, 19.3, 5.4, 70), (12.7, 19.3, 2.6, 70), (20.6, 27.4, 4.0, 75), (28.8, 47.4, 6.9, 110), (28.8, 47.4, 1.4, 110)):
    strip(x0, x1, y, 3.04, w * 2.6)
for x in (0, 4, 12, 20, 28, 48):  # the columns' own light
    for y in (0.0, 3.0, 6.5):
        for s in (-1, 1):
            X = x + s * (P.COL / 2 + 0.05)
            if 0 < X < 48 and y:
                spot(X, y, 2.04, X, y, 0, 9, 80, r=0.03)
                spot(X, y, 2.32, X, y, 4, 9, 80, r=0.03)
        if y == 0:
            spot(x, P.COL / 2 + 0.05, 2.04, x, P.COL / 2 + 0.05, 0, 9, 80, r=0.03)
            spot(x, -P.COL / 2 - 0.05, 0.84, x, -P.COL / 2 - 0.35, -0.2, 14, 100, r=0.03)
for x, y in P.SMALL.values():
    for dx in (-2, 0, 2):
        for dy in (-1.0, 0.9):
            spot(x + dx, y + dy - 0.7, 3.1, x + dx, y + dy, 0.5, 125, 60, NEUTRAL, 0.06)
for x in (34.3, 36.3, 38.3, 40.3, 42.3):
    for y in (2.3, 4.6):
        spot(x, y - 0.6, 3.15, x, y, 0.5, 150, 62, NEUTRAL, 0.06)
for x in (31.4, 45.6):
    for y in (0.75, 7.35):
        spot(x, y, 3.1, x, y, 0, 45, 60)
spot(38.3, 7.0, 3.1, 38.3, 7.2, 0.7, 45, 50)
for x in (14.8, 16, 17.2):
    spot(x, 4.6, 3.1, x, 5.6, 1.0, 40, 50)
    spot(x, 6.6, 3.1, x, 7.8, 1.6, 30, 70)
spot(16, 2.4, 3.1, 16, 2.9, 0.9, 60, 50)
for x in P.PODS["race"] + P.PODS["drift"]:
    spot(x, 0.45, 3.0, x, P.POD_Y, 0.7, 38, 54, NEUTRAL)
for x0, x1, w in ((0.2, 3.8, 60), (4.2, 11.8, 135), (12.2, 19.8, 115), (20.2, 27.8, 135), (28.2, 47.8, 270)):  # soft fill, standing in for the many small lamps
    for y, tilt in ((2.0, 25), (6.2, -20)):
        l = bpy.data.lights.new("fill", "AREA")
        l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", x1 - x0, 3.0, w, (1.0, 0.86, 0.72)
        o = bpy.data.objects.new("fill", l)
        o.location, o.rotation_euler = ((x0 + x1) / 2, y, 3.0), (math.radians(tilt), 0, 0)
        o.visible_camera = o.visible_glossy = False
        L.objects.link(o)
S.world = bpy.data.worlds.new("w")
S.world.use_nodes = True
S.world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.30, 0.45, 1)
S.world.node_tree.nodes["Background"].inputs[1].default_value = 0.12

# ---- pictures ----------------------------------------------------------------------------------
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "METAL"
S.render.engine, S.cycles.device = "CYCLES", "GPU"
S.cycles.use_denoising = True
S.cycles.sample_clamp_indirect = 4
S.cycles.max_bounces, S.cycles.transparent_max_bounces = 6, 40
S.view_settings.view_transform = "AgX"
S.view_settings.look = "AgX - Medium High Contrast"
S.view_settings.exposure = 0.35


def camera(name, at_, to, fov, ortho=None, f=None):
    """f: aperture, for pictures with a depth of field; sharp at `to`."""
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    c.data.sensor_fit, c.data.angle, c.data.clip_start = "HORIZONTAL", math.radians(fov), 0.05
    if ortho:
        c.data.type, c.data.ortho_scale = "ORTHO", ortho
    if f:
        c.data.dof.use_dof, c.data.dof.aperture_fstop, c.data.dof.focus_distance = True, f, (Vector(to) - Vector(at_)).length
    c.location = at_
    c.rotation_euler = (Vector(to) - Vector(at_)).to_track_quat("-Z", "Y").to_euler()
    L.objects.link(c)
    return c


CAMS = {  # name: camera, cut open, size
    "plan": (camera("plan", (24, -34, 36), (24, 3.0, 0.4), 60, 51), True, (2000, 640)),
    "bird_w": (camera("bird_w", (6, -9.5, 10.5), (10, 4.4, 0.5), 58), True, (1600, 1000)),
    "bird_e": (camera("bird_e", (38, -9.5, 10), (38, 4.2, 0.3), 74), True, (1600, 1000)),
    "sale": (camera("sale", (16.2, 0.4, 1.65), (15.9, 8, 1.35), 84), False, (1600, 1000)),
    "race": (camera("race", (4.5, 0.6, 2.1), (9.2, 5.0, 0.8), 82), False, (1600, 1000)),
    "mod": (camera("mod", (3.7, 0.5, 1.7), (1.0, 5.0, 1.1), 80), False, (1600, 1000)),
    "arena": (camera("arena", (28.6, 0.9, 2.2), (38.5, 4.9, 0.6), 80), False, (1600, 1000)),
    "t_race": (camera("t_race", (8.2, 0.76, 3.6), (8.2, 4.76, 0.35), 74), True, (1600, 1000)),
    "t_drift": (camera("t_drift", (24.1, 0.76, 3.6), (24.1, 4.76, 0.35), 74), True, (1600, 1000)),
    "t_big": (camera("t_big", (38.3, -2.4, 5.6), (38.3, 3.5, 0.3), 74), True, (1600, 1000)),
    "fpv_race": (None, False, (1280, 724)),
    "fpv_drift": (None, False, (1280, 724)),
    "c_race": (camera("c_race", (5.9, 2.56, 1.15), (7.6, 4.0, 0.75), 62, f=2.8), False, (1600, 1000)),
    "c_drift": (camera("c_drift", (26.4, 2.51, 1.2), (25.0, 3.8, 0.75), 62, f=2.8), False, (1600, 1000)),
    "c_shelf": (camera("c_shelf", (14.3, 3.1, 1.75), (12.3, 1.55, 1.35), 58, f=2.8), False, (1600, 1000)),
    "c_pods": (camera("c_pods", (11.75, 2.75, 1.9), (7.6, 0.9, 0.55), 74), False, (1600, 1000)),
    "c_back": (camera("c_back", (4.5, 7.35, 1.75), (9.6, 5.4, 0.7), 80), False, (1600, 1000)),
    "c_big": (camera("c_big", (34.2, 0.75, 1.35), (36.4, 2.6, 0.6), 66, f=2.8), False, (1600, 1000)),
    "c_bench": (camera("c_bench", (2.6, 2.6, 1.65), (0.6, 3.9, 1.0), 62, f=2.8), False, (1600, 1000)),
    "c_buggy": (camera("c_buggy", (17.4, 1.55, 1.5), (16.1, 2.75, 1.0), 48, f=2.8), False, (1600, 1000)),
    "c_shop": (camera("c_shop", (14.0, 5.6, 1.6), (17.2, -1.0, 1.35), 80), False, (1600, 1000)),
    "c_counter": (camera("c_counter", (16.45, 4.50, 1.45), (15.62, 5.55, 1.10), 58, f=8), False, (1600, 1000)),
    "c_pit": (camera("c_pit", (35.35, 1.35, 1.0), (35.3, 2.45, 0.6), 60, f=2.8), False, (1600, 1000)),
    "c_tv": (camera("c_tv", (8.3, 3.0, 1.62), (8.3, 8.0, 1.80), 66), False, (1600, 1000)),
    "c_torii": (camera("c_torii", (25.66, 4.62, 0.96), (25.02, 5.32, 0.72), 52, f=4), False, (1600, 1000)),
    "c_stand": (camera("c_stand", (7.10, 3.43, 0.90), (7.26, 3.96, 0.77), 58, f=8), False, (1600, 1000)),
    "street": (camera("street", (9, -8.2, 1.7), (19, 2, 1.7), 82), False, (1600, 1000)),
}
for z, f in (("race", 0.60), ("drift", 0.045)):  # the picture from a car, for the screens
    r = track.ROADS[z][0]
    i = int(f * r.n)
    p, q = r.P[i], r.P[(i + 28) % r.n]
    o = Vector((*P.SMALL[z], P.TABLE_H))
    CAMS["fpv_" + z] = (camera("fpv_" + z, o + Vector((p[0], p[1], p[2] + 0.085)), o + Vector((q[0], q[1], q[2] + 0.03)), 100), False, (1280, 724))
for n, z, x, y, h, ahead, left, up in (("c_car", "drift", 0.426, -0.895, 0.0, 0.50, -0.09, 0.13), ("c_car2", "race", 0.417, -0.571, 0.01, 0.50, -0.10, 0.13)):  # cars on the road, close
    r = track.ROADS[z][0]
    i = r.near(x, y, h)
    o, t, s = Vector((*P.SMALL[z], P.TABLE_H)) + Vector(r.P[i][:3]), Vector((*r.T[i][:2], 0)), Vector((*r.N[i][:2], 0))
    CAMS[n] = (camera(n, o + t * ahead + s * left + Vector((0, 0, up)), o + t * 0.04 + Vector((0, 0, 0.03)), 38, f=8), False, (1600, 1000))
if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    k = float(next((a[2:] for a in args if a.startswith("k=")), 1))
    S.cycles.samples = int(next((a[2:] for a in args if a.startswith("s=")), 96))
    S.render.image_settings.file_format, S.render.image_settings.quality = "JPEG", 90
    S.camera = CAMS["plan"][0]
    if "save" in args:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=B("venue.blend"), compress=True)
    for a in args:  # look=name,x,y,z,to x,y,z,angle: any other picture, into build/
        if a.startswith("look="):
            n, *v = a[5:].split(",")
            v = [float(q) for q in v]
            CAMS[n] = (camera(n, v[:3], v[3:6], v[6]), False, (1600, 1000))
            args.append(n)
    for n in [a for a in args if a in CAMS]:
        cam, cut, size = CAMS[n]
        for o in bpy.data.objects:
            if o.get("show") in ("roof", "front"):
                o.visible_camera = not cut
            if o.get("show") == "doors":
                o.visible_camera = n != "t_big"  # they stand in front of the table
        S.camera = cam
        S.render.resolution_x, S.render.resolution_y = int(size[0] * k), int(size[1] * k)
        S.render.filepath = B("build" if any(a.startswith(f"look={n},") for a in args) else "out", n + ".jpg")
        bpy.ops.render.render(write_still=True)
