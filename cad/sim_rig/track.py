"""The picture on the monitor: a race track from a cockpit camera. -> data/track.jpg
Run:  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P track.py
"""
import math
import os
import random

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
random.seed(4)


def mat(name, rgb, rough=0.8, noise=0.0, scale=50):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if noise:
        n = m.node_tree.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        r = m.node_tree.nodes.new("ShaderNodeValToRGB")
        r.color_ramp.elements[0].color = (*[c * (1 - noise) for c in rgb], 1)
        r.color_ramp.elements[1].color = (*[min(1, c * (1 + noise)) for c in rgb], 1)
        m.node_tree.links.new(n.outputs[0], r.inputs[0])
        m.node_tree.links.new(r.outputs[0], b.inputs["Base Color"])
    return m


def mesh(name, v, f, m):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    o = bpy.data.objects.new(name, me)
    o.data.materials.append(m)
    S.collection.objects.link(o)
    return o


N = 260
line = []
for i in range(N):
    s = i * 2.0 - 20
    bend = 0 if s < 60 else (s - 60) ** 2 * 0.0011
    line.append((-bend if s < 260 else -(44 + (s - 260) * 0.44), s, 2.6 * math.sin(max(0, s - 30) / 130) if s > 30 else 0))


def strip(name, a, b, dz, m, pick=lambda i: True, z2=None):
    v, f = [], []
    for i, (x, y, z) in enumerate(line):
        j = min(i, N - 2)
        dx, dy = line[j + 1][0] - line[j][0], line[j + 1][1] - line[j][1]
        l = math.hypot(dx, dy)
        nx, ny = dy / l, -dx / l
        v += [(x + nx * a, y + ny * a, z + dz), (x + nx * b, y + ny * b, z + (dz if z2 is None else z2))]
        if i and pick(i):
            f.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    return mesh(name, v, f, m)


red, white = mat("red", (0.6, 0.02, 0.02)), mat("white", (0.8, 0.8, 0.8))
strip("grass", -400, 400, -0.06, mat("grass", (0.06, 0.16, 0.025), 1, 0.5, 400))
strip("road", -6, 6, 0, mat("road", (0.09, 0.09, 0.095), 0.75, 0.25, 900))
for s in (-1, 1):
    strip("edge", s * 5.5, s * 5.7, 0.01, white)
    strip("k1", s * 6, s * 7.2, 0.0, red, lambda i: i % 2, 0.06)
    strip("k2", s * 6, s * 7.2, 0.0, white, lambda i: not i % 2, 0.06)
    strip("gravel", s * 9, s * 17, -0.03, mat("gravel", (0.42, 0.34, 0.22), 1, 0.25, 900))
    strip("rail", s * 20, s * 20.1, 0.1, mat("rail", (0.5, 0.52, 0.55), 0.4), z2=1.1)
    strip("ad", s * 20.4, s * 20.5, 1.0, mat("ad", [(0.02, 0.12, 0.5), (0.6, 0.05, 0.03)][s > 0]), lambda i: i % 9 < 6, 2.0)
leaf = [mat(f"leaf{i}", c, 1, 0.5, 9) for i, c in enumerate(((0.03, 0.09, 0.02), (0.05, 0.13, 0.03), (0.04, 0.08, 0.03)))]
proto = []
for m in leaf:
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1)
    o = bpy.context.object
    for v in o.data.vertices:
        v.co *= 1 + random.uniform(-0.16, 0.16)
    o.data.materials.append(m)
    proto.append(o.data)
    bpy.data.objects.remove(o)
for k in range(900):
    x, y, z = line[random.randrange(15, N)]
    r = random.uniform(2.5, 6)
    o = bpy.data.objects.new("tree", random.choice(proto))
    o.location = (x + random.choice((-1, 1)) * random.uniform(34, 130), y + random.uniform(-8, 60), z + r * 0.9)
    o.scale = (r * 0.8, r * 0.8, r * 1.3)
    S.collection.objects.link(o)
car_m, dark = mat("car", (0.75, 0.2, 0.01), 0.2), mat("dark", (0.01, 0.01, 0.012), 0.3)
glow = mat("glow", (1, 0.02, 0.01))
glow.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1, 0.02, 0.01, 1)
glow.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 4


def cube(c, d, m, bev=0.08):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object
    o.scale = d
    bpy.ops.object.transform_apply(location=False)
    o.data.materials.append(m)
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments = bev, 3
    return o


cx, cy = -2.2, 34
for c, d, m in (((0, 0, .55), (1.95, 4.4, .55), car_m), ((0, -.1, 1.0), (1.5, 2.2, .5), dark), ((0, -2.1, 1.35), (1.8, .3, .05), dark), ((0, -2.2, .3), (1.8, .2, .25), dark),
                ((-.7, -2.22, .65), (.4, .06, .12), glow), ((.7, -2.22, .65), (.4, .06, .12), glow), ((-.85, -1.5, .33), (.3, .66, .66), dark), ((.85, -1.5, .33), (.3, .66, .66), dark)):
    cube((cx + c[0], cy + c[1], c[2] + 0.05), d, m)
hood = cube((0.0, 1.55, 0.62), (1.9, 1.7, 0.25), mat("hood", (0.02, 0.06, 0.3), 0.15), 0.12)
w = bpy.data.worlds.new("w")
S.world = w
w.use_nodes = True
nt = w.node_tree
bg = nt.nodes["Background"]
g, r, t = nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB"), nt.nodes.new("ShaderNodeTexCoord")
nt.links.new(t.outputs["Generated"], g.inputs[0])
nt.links.new(g.outputs[2], r.inputs[0])
r.color_ramp.elements[0].color = (0.75, 0.85, 0.95, 1)
r.color_ramp.elements[1].color = (0.10, 0.28, 0.65, 1)
r.color_ramp.elements[1].position = 0.45
nt.links.new(r.outputs[0], bg.inputs[0])
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle, sun.rotation_euler = 4, 0.01, (0.9, 0.2, 0.6)
S.collection.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.location, cam.rotation_euler = (0.2, 0.2, 1.25), (math.radians(88), 0, math.radians(2))
cam.data.sensor_width, cam.data.lens = 36, 24
S.collection.objects.link(cam)
S.camera = cam
S.render.engine = "CYCLES"
S.cycles.samples, S.cycles.use_denoising = 48, True
S.view_settings.view_transform = "AgX"
S.render.resolution_x, S.render.resolution_y = 1600, 900
S.render.image_settings.file_format, S.render.image_settings.quality = "JPEG", 80
S.render.filepath = os.path.join(HERE, "data", "track.jpg")
bpy.ops.render.render(write_still=True)
