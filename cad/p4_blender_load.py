"""Blender preview of p4_cluster.py: (re)loads out/p4_cluster_asm_*.stl and ref_*.stl
into the P4_cluster collection, keeping objects, materials, camera. Run inside Blender:
exec(open(".../cad/p4_blender_load.py").read(), {}). The design lives in p4_cluster.py."""

import bpy, numpy as np, os, math

OUT = "/Users/brian/Documents/Project/rc-control/cad/out"
PARTS = {  # name: (file, rgba, metallic, roughness, collection)
    "P4_front": ("p4_cluster_asm_front.stl", (0.06, 0.065, 0.075, 1), 0.0, 0.45, "P4_cluster"),
    "P4_body":  ("p4_cluster_asm_body.stl",  (0.32, 0.36, 0.42, 1), 0.0, 0.55, "P4_cluster"),
    "ref_screen":   ("p4_cluster_ref_screen.stl",   (0.01, 0.01, 0.012, 1), 0.0, 0.08, "P4_refs"),
    "ref_speaker":  ("p4_cluster_ref_speaker.stl",  (0.9, 0.5, 0.1, 1), 0.0, 0.5, "P4_refs"),
    "ref_plugs":    ("p4_cluster_ref_plugs.stl",    (0.15, 0.45, 0.9, 1), 0.0, 0.5, "P4_refs"),
    "ref_m3_heads": ("p4_cluster_ref_m3_heads.stl", (0.8, 0.8, 0.82, 1), 1.0, 0.3, "P4_refs"),
    "ref_sma":      ("p4_cluster_ref_sma.stl",      (0.85, 0.65, 0.2, 1), 1.0, 0.3, "P4_refs"),
}


def read_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    n = int.from_bytes(data[80:84], "little")
    if 84 + 50 * n == len(data):
        rec = np.frombuffer(data, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n, offset=84)
        tri = rec["v"].reshape(-1, 3)
    else:  # ascii
        tri = np.array([l.split()[1:4] for l in data.decode().splitlines() if l.strip().startswith("vertex")], dtype=np.float32)
    verts, inv = np.unique(np.round(tri.astype(np.float64), 5), axis=0, return_inverse=True)
    return verts, inv.reshape(-1, 3)


def coll(name, parent):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in [ch.name for ch in parent.children]:
        parent.children.link(c)
    return c


def material(name, rgba, metal, rough):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = rgba
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = rgba
    return m


def load():
    scene = bpy.context.scene
    top = coll("P4_cluster", scene.collection)
    refs = coll("P4_refs", top)
    got = {}
    for dropped in ("P4_cable", "P4_ring", "ref_shell"):  # parts no longer in the design
        gone = bpy.data.objects.get(dropped)
        if gone:
            bpy.data.objects.remove(gone, do_unlink=True)
    for name, (fn, rgba, metal, rough, cname) in PARTS.items():
        path = os.path.join(OUT, fn)
        if not os.path.exists(path):
            continue
        v, f = read_stl(path)
        old = bpy.data.objects.get(name)
        me = bpy.data.meshes.new(name + "_mesh")
        me.from_pydata((v * 0.001).tolist(), [], f.tolist())
        me.validate()
        me.update()
        for p in me.polygons:
            p.use_smooth = False
        if old:
            oldme = old.data
            old.data = me
            if oldme.users == 0:
                bpy.data.meshes.remove(oldme)
            ob = old
        else:
            ob = bpy.data.objects.new(name, me)
            (top if cname == "P4_cluster" else refs).objects.link(ob)
        ob.data.materials.clear()
        ob.data.materials.append(material("mat_" + name, rgba, metal, rough))
        got[name] = len(f)
    return got


result = load()
