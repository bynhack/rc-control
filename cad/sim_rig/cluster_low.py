"""The cluster, low: the screen hangs in front of the MOZA, just over its quick release, and the housing steps
back onto the MOZA's top, where the same two M3 hold it. Front frame, board and screws are p4_cluster.py's, unchanged;
only the housing is new. Coordinates as there; the MOZA's front face is at y = FACE_Y, its top at z = TOP.

Run:  ../.venv/bin/python cluster_low.py   -> print/*.stl (to print), build/low_*.stl (in place), out/cluster_low.png
"""
import math
import os
import sys

import numpy as np
from manifold3d import Manifold

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import p4_cluster as pc
from cad import box, cyl, preview, to_trimesh
from dims import AXIS_BELOW_TOP, HOLE_BACK, HOLE_PITCH

FACE_Y = 49.0  # behind the board's 12-pin plugs and a wall
HUB_R, HUB_GAP = 36.0, 10.0  # the wheel's quick-release collar, and the air over it
TOP = 0.4 - HUB_GAP - HUB_R + AXIS_BELOW_TOP
WALL, PLATE, FLOOR = 2.4, 3.0, 5.0  # the floor: 3.1 left under the sunk M3 heads
BACK_Y = FACE_Y - 1.8  # the part in front of the MOZA ends here
REAR_Y = FACE_Y + 52.0  # end of the foot
SCREW_Y = FACE_Y + HOLE_BACK
SPK = (42.0, TOP + FLOOR)  # speaker: flat, face up, taped to the floor; its front edge and underside. 2 mm clear of the back
SINK = 1.7  # M3 countersunk heads, flush in the floor
RX = (17.5, 11.0, 4.0, 1.6)  # ELRS nano receiver, bare (17 x 10.5 x 3) on foam tape: a low rim on the inside of the right wall, upright,
RX_AT = (57.0, 47.0)  # IPEX end down, within reach of the 5 cm lead from the SMA jack; long, wide, the rim's height and thickness; its centre's y and z
SMA_AT = (62.0, 73.0)  # the SMA jack, x and z, in the sloping back
add = pc.add


def hull(i):
    """The whole housing, i mm inside its surface, without the step for the MOZA."""
    r = 8.0 - i
    section = pc.outer() if i == 0 else pc.on_face(pc.outline(i)) ^ pc.flare(i)
    seed = section ^ pc.slab(pc.SPLIT, pc.SPLIT + 4) ^ box(-300, -300, 0.4 + i * 0.83, 300, 300, 300)
    low = box(-(84 - i), 30, -2.5 + i * 0.83, 84 - i, BACK_Y - i, 4)
    balls = [Manifold.sphere(r, 40).translate([s * x, y, z]) for s in (-1, 1) for x, y, z in ((56, REAR_Y - 8, TOP + 6), (72, 62.5, 91.5))]
    return Manifold.batch_hull([seed, low] + balls) ^ pc.slab(pc.SPLIT, 300)


def step(i):
    return box(-300, BACK_Y - i, -100, 300, 300, TOP + (FLOOR if i else 0))


def rear_at(x, z):
    """The sloping back: y at height z."""
    hit = hull(0) ^ box(x - .05, -100, z - .05, x + .05, 300, z + .05)
    return hit.bounding_box()[4]


def wall_in(y, z):
    """The right wall's inside: x at y, z."""
    return (hull(WALL) ^ box(0, y - .05, z - .05, 300, y + .05, z + .05)).bounding_box()[3]


def rx_frame():
    """Where the receiver lies on the right wall: 3 x 4, columns its length (up), its width (to the back), into the room, its centre."""
    y, z = RX_AT
    o = np.array([wall_in(y, z), y, z])
    dy = np.array([wall_in(y + 6, z) - wall_in(y - 6, z), 12.0, 0.0])
    dz = np.array([wall_in(y, z + 6) - wall_in(y, z - 6), 0.0, 12.0])
    n = np.cross(dy, dz)
    n = n / np.linalg.norm(n) * (-1 if n[0] > 0 else 1)
    a = np.array([0.0, 0.0, 1.0])
    a = a - n * (a @ n)
    a /= np.linalg.norm(a)
    return np.c_[a, np.cross(n, a), n, o].tolist()


def rx_board():
    l, w = 17.0, 10.5
    return box(-l / 2, -w / 2, 0.1, l / 2, w / 2, 4.0)


def rx_rim(base=0.8):
    """A low rim round three sides of the receiver, open at its pads (up); z = 0 is the wall, +x up, +y to the back."""
    l, w, h, t = RX
    return box(-l / 2 - t, -w / 2 - t, -base, l / 2, w / 2 + t, h) - box(-l / 2, -w / 2, 0, l / 2 + 1, w / 2, h + 1)


def body():
    whole = hull(0) - step(0)
    plate_back = pc.SPLIT + PLATE
    room = (hull(WALL) - step(WALL)) ^ pc.slab(plate_back, 300)
    out = whole - room
    hw = pc.pocket_hw - 3.0
    out -= pc.face_box(-hw, hw, pc.POCKET_U + 3.0, pc.L - pc.CAP, pc.SPLIT - 1, plate_back + 0.1)
    inside = []
    for x, u in pc.ring_screws():
        boss = pc.on_face(cyl(x, u, -pc.SPLIT - 12.0, -pc.SPLIT, 3.6))
        y, z = pc.P(u, pc.SPLIT)
        sx = math.copysign(pc.HW - 1.0, x)
        inside.append(Manifold.batch_hull([boss, pc.on_face(box(sx - 0.5, u - 4, -pc.SPLIT - 12, sx + 0.5, u + 4, -pc.SPLIT))]))
    y0, z0 = SPK
    # Speaker: foam tape on the flat floor, nothing else. The floor is carried forward under its front edge.
    inside.append(box(-pc.SPK_L / 2 - 2, y0 - 1, TOP, pc.SPK_L / 2 + 2, BACK_Y, TOP + FLOOR))
    out += add(inside) ^ whole
    out += rx_rim().transform(rx_frame()) ^ whole
    cuts = [pc.on_face(cyl(x, u, -pc.SPLIT - 9.5, 1, pc.PILOT)) for x, u in pc.ring_screws()]
    for s in (-1, 1):
        cuts.append(cyl(s * HOLE_PITCH / 2, SCREW_Y, TOP - 1, TOP + 5, 1.7))
        cuts.append(cyl(s * HOLE_PITCH / 2, SCREW_Y, TOP + 8, 200, 3.2))  # the hex key comes down through the back
        cuts.append(Manifold.cylinder(SINK + 0.5, 1.7 - 0.2, 1.7 + SINK + 0.3, 48).translate([s * HOLE_PITCH / 2, SCREW_Y, TOP + FLOOR - SINK - 0.2]))  # head
    # Sound and warm air leave through the sloping back.
    for i, z in enumerate(np.arange(TOP + 24, 94, 6.0)):
        for j in range(-6, 7):
            x = j * 8.0 + (4.0 if i % 2 else 0)
            if abs(x) > 49 or abs(abs(x) - HOLE_PITCH / 2) < 7 and abs(rear_at(0, z) - SCREW_Y) < 8:
                continue
            cuts.append(Manifold.cylinder(14, 1.6, 1.6, 10).rotate([-90 + 23, 0, 0]).translate([x, rear_at(0, z) - 9, z - 4]))
    cuts.append(Manifold.cylinder(24, pc.SMA_HOLE / 2, pc.SMA_HOLE / 2, 24).rotate([-67, 0, 0]).translate([SMA_AT[0], rear_at(SMA_AT[0], SMA_AT[1] + 5) - 12, SMA_AT[1]]))
    return out - add(cuts)


def speaker():
    return box(-pc.SPK_L / 2, SPK[0], SPK[1], pc.SPK_L / 2, SPK[0] + pc.SPK_W, SPK[1] + pc.SPK_D)


def build():
    heads = add([Manifold.cylinder(SINK, 1.5, 1.5 + SINK, 32).translate([s * HOLE_PITCH / 2, SCREW_Y, TOP + FLOOR - SINK]) for s in (-1, 1)])
    return {"front": pc.front(), "body": body(), "screen": pc.placed_board(), "speaker": speaker(), "m3": heads,
            "plugs": pc.dock(pc.pin12_plugs(20.0).translate([-pc.XC, 0, 0]))}


if __name__ == "__main__":
    m = build()
    names = list(m)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = (m[a] ^ m[b]).volume()
            if v > 0.05:
                print(f"CLASH {a} x {b}: {v:.1f} mm3")
    off = np.array([0, pc.S, -pc.C])
    for t in (5, 20, 40):
        print("front off", t, round(((m["front"] + m["screen"]).translate((-off * t).tolist()) ^ m["body"]).volume(), 1))
    for dy, dz in ((0, 0.2), (-5, 0.5), (-20, 0.5), (-45, 0.5), (-90, 0.5)):
        print("speaker in", dy, dz, round((m["speaker"].translate([0, dy, dz]) ^ m["body"]).volume(), 1))
    b = (m["front"] + m["body"]).bounding_box()
    print("size", [round(b[i + 3] - b[i], 1) for i in range(3)], "y", round(b[1], 1), round(b[4], 1), "top over the MOZA", round(b[5] - TOP, 1))
    lo, hi = pc.P(pc.to_u(8), 0), pc.P(pc.to_u(94.5), 0)
    print("picture over the MOZA's top: %.1f .. %.1f (was %.1f .. %.1f)" % (lo[1] - TOP, hi[1] - TOP, lo[1] + 32, hi[1] + 32))
    print("in front of the MOZA's face: %.1f" % (FACE_Y - b[1]))
    bd = m["body"]
    print("body pieces", len(bd.decompose()), "volume cm3", round(bd.volume() / 1000))
    t = to_trimesh(pc.unface(bd).rotate([180, 0, 0]))  # printed with its open side on the bed
    nz, z = t.face_normals[:, 2], t.triangles_center[:, 2] - t.bounds[0][2]
    print("printed open side down: steep undersides %.0f mm2" % t.area_faces[(nz < -math.sin(math.radians(46))) & (z > .3)].sum())
    os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
    for n in names:
        to_trimesh(m[n]).export(os.path.join(HERE, "build", f"low_{n}.stl"))
    os.makedirs(os.path.join(HERE, "print"), exist_ok=True)
    # A quick trial of the MOZA's holes, the M3's length and the step over its front edge: the real floor and 12 mm of the wall.
    trial = bd ^ (box(-46, BACK_Y - WALL, TOP - 12, 46, SCREW_Y + 10, TOP + FLOOR))
    rx_test = rx_rim(1.2)  # the receiver's rim alone, lying flat, to try the receiver in
    for n, q in (("rx_test", rx_test), ("trial", trial.rotate([180, 0, 0])), ("front", pc.unface(m["front"])), ("body", pc.unface(bd).rotate([180, 0, 0]))):
        q = to_trimesh(pc.flat_on(q))
        q.export(os.path.join(HERE, "print", f"cluster_low_{n}.stl"))
        print("print", n, np.round(q.extents, 1), "cm3", round(q.volume / 1000), "pieces", q.body_count, "watertight", q.is_watertight, "on the bed %.0f mm2" % q.area_faces[(q.face_normals[:, 2] < -.999) & (q.triangles_center[:, 2] < .01)].sum())
    d, g, k, o = (.25, .26, .28), (.5, .53, .57), (.08, .09, .11), (.9, .6, .2)
    allp = [(m["front"], d), (bd, g), (m["screen"], k)]
    sec = allp + [(m["speaker"], o), (m["plugs"], (.2, .6, .9)), (m["m3"], (.8, .15, .15)), (box(-60, FACE_Y, TOP - 60, 60, FACE_Y + 100, TOP - .1), (.3, .3, .35))]
    preview([("front left", allp, 22, -125), ("back right", allp, 25, 55), ("section x = -35", [(q ^ box(-35.01, -300, -100, 300, 300, 300), c) for q, c in sec], 0, 180),
             ("body, from the front", [(bd, g), (m["speaker"], o)], 35, -90), ("from below", allp, -35, 60), ("side", allp, 0, 180)], os.path.join(HERE, "out", "cluster_low.png"))
