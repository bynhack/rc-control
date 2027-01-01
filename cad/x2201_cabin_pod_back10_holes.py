"""A stopgap (the user, 2026-12-25: out of side blowers, the 25 x 25 x 7 fans that blow down still to hand):
x2201_cabin_blower.py's "10 holes" version, its plate, rails, feet and two round holes, but the VTX and
the fan held as x2201_cabin_pod.py holds them, the fan lying flat and blowing down.

x2201_cabin_pod.py's part is taken whole; all of it over the plate's top (the pod, the arms, the webs
and their shoulders) goes BACK further back, as the blower's version went; the plate, rails and feet stay.
The roof's boss stays too: its slot is cut where it is. Nothing stands higher than the blower's version
(the user), nor than the roof's limit where the pod now is.

Run:  python x2201_cabin_pod_back10_holes.py  -> out/x2201_cabin_pod_back10_holes.stl, .png
"""

import os
import sys

import numpy as np
import trimesh
from manifold3d import Manifold

import x2201_cabin_blower as bl
import x2201_cabin_pod as cab
import x2201_fpv_testplate as tp
import x2201_roof_pod as pod
from cad import OUT, box, cyl, preview

BACK = 10.0
VTX_DROP = 1.5                  # the VTX's seat under the roof pod's: x2201_cabin_pod.py's 1.0 left it 7.6 mm3 through the roof's
                                # limit here, where the roof is lower; 1.5 clears it (and its top is under the blower's version's)
NAME = "x2201_cabin_pod_back10_holes"

half_u, out = pod.half_u, tp.W / 2 + cab.SIDE_EXT
z_top, z_bed, z_bot = cab.z_top, cab.z_bed, cab.z_bot
du = cab.du


def limit():
    """What the part may fill, where the pod now is: under the roof's limit, and no higher than the blower's version."""
    body = pod.under_top(-half_u - BACK, half_u, -out, out) ^ box(-200, -200, -100, half_u - BACK, 200, 100)
    reach = out
    front = pod.under_top(-half_u - BACK, pod.pivot_u + pod.eye_r, -reach, reach, scan=True) ^ box(half_u - BACK, -200, -100, 200, 200, 100)
    zmax = bl.part(BACK, False, True).bounding_box()[5]
    return (body + front) ^ box(-200, -200, -100, 200, 200, zmax), zmax


def room():
    """The roof boss's, where it is (x2201_cabin_blower.py's)."""
    return Manifold.batch_hull([cyl(s * cab.BOSS_SLOT / 2 + cab.SLOT_FWD0, 0, -bl.BOSS_L - 1.0, 10, bl.BOSS_D / 2 + bl.FIT + 0.3) for s in (1, -1)])


def part():
    cab.SLOT_FWD0 = getattr(cab, "SLOT_FWD0", cab.SLOT_FWD)
    cab.SLOT_FWD, cab.VTX_DROP = cab.SLOT_FWD0 + BACK, VTX_DROP     # the slot in the spine lands where the boss is
    whole = cab.part()
    lim, _ = limit()
    up = (whole ^ box(-200, -200, z_top + 0.01, 200, 200, 100)).translate([-BACK, 0, -0.02]) ^ lim
    up -= room()
    # the webs behind the rails' ends hang: a bracket, up at 45 degrees and then a rib (as the blower's)
    rib = z_bot - 1.5
    cut = pod.poly([(-half_u, z_top - 1), (-half_u, z_top), (-half_u - (rib - z_top), rib), (-half_u - BACK - 1, rib), (-half_u - BACK - 1, z_top - 1)])
    for v0, v1 in ((out - cab.WEB - 0.01, out + 1), (-out - 1, -out + cab.WEB + 0.01)):
        up -= Manifold.extrude(cut, v1 - v0).rotate([90, 0, 0]).translate([0, v1, 0])
    # the plate (no slots), the rails and the feet, where they were
    b = up + tp.plate().hull().translate([du, 0, z_bed])
    for r0, r1 in ((pod.fan_out, out), (-out, -pod.win_out + cab.WEB)):
        b += Manifold.extrude(pod.rounded(-half_u, r0, du + tp.x0 + cab.RAIL_ON, r1, 2.0), tp.T).translate([0, 0, z_bed])
        b += Manifold.extrude(pod.rounded(-half_u, r0, du + tp.x0 - cab.FOOT_GAP, r1, 2.0), cab.FOOT + 0.1).translate([0, 0, z_bed - cab.FOOT])
    b ^= box(-200, -out, -100, 200, out, 100)
    for sv in (1, -1):   # the two round holes of the blower's "holes" version
        m = bl.POST_MOVE / np.sqrt(2)
        b -= cyl(du + tp.x0 + bl.POST_BACK + bl.POST_HOLE / 2 + m, sv * (tp.W / 2 - bl.POST_IN + bl.POST_HOLE / 2 - m), z_bed - 1, z_top + 1, bl.POST_HOLE / 2)
    for (u, v), d in cab.holes():
        b -= cyl(u, v, z_bed - 1, z_top + 1, d / 2)
    return b


def ghosts():
    vtx, fan, boss = pod.old.ghosts()
    return vtx.translate([-BACK, 0, -VTX_DROP]), fan.translate([-BACK, 0, 0]), boss, pod.camera().translate([-BACK, 0, 0])


if __name__ == "__main__":
    b = part()
    vtx, fan, boss, cam = ghosts()
    lim, zmax = limit()
    roof = pod.under_top(-half_u - BACK, half_u, -out, out)
    print(f"VTX into the part {(b ^ vtx).volume():.2f} mm3, fan {(b ^ fan).volume():.2f}, camera {(b ^ cam).volume():.2f}, boss {(b ^ boss).volume():.2f}")
    print(f"over the roof's limit: the VTX {(vtx - roof).volume():.2f} mm3, the fan {(fan - roof).volume():.2f}")
    tilts = [t for t in range(-15, 16) if (b ^ pod.camera(t).translate([-BACK, 0, 0])).volume() < 0.01]
    print(f"camera tilts clear: {tilts[0]} .. {tilts[-1]} deg")
    uu, vv = np.meshgrid(np.linspace(-12.5, 12.5, 9) - BACK, np.linspace(pod.win_in, pod.fan_out, 9))
    over = pod.top(uu, vv) - pod.fan_top
    print(f"the roof's limit over the fan {over.min():.2f} .. {over.max():.2f}; the part's top {b.bounding_box()[5]:.2f}, the blower's version's {zmax:.2f}")
    mesh = b.translate([0, 0, cab.FOOT - z_bed]).to_mesh()
    tm = trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=False)
    tm.export(os.path.join(OUT, NAME + ".stl"))
    print(f"printed {' x '.join('%.1f' % e for e in tm.extents)} mm, watertight {tm.is_watertight}, "
          f"{len(b.decompose())} piece(s), {b.volume() / 1000:.1f} cm3")
    grey, dark, blue, red = (0.62, 0.66, 0.72), (0.15, 0.16, 0.18), (0.3, 0.45, 0.8), (0.8, 0.3, 0.3)
    full = [(b, grey), (vtx, dark), (fan, blue), (cam, dark), (boss, red)]
    preview([("from the front left", [(b, grey)], 35, -60),
             ("from the back right", [(b, grey)], 35, 120),
             ("from above (nose to the right)", [(b, grey)], 90, -90),
             ("with the VTX, fan, camera, roof boss", full, 35, -60),
             ("from the side, with them", full, 0, -90),
             ("from underneath", [(b.rotate([180, 0, 0]), grey)], 60, -60)],
            os.path.join(OUT, NAME + ".png"))
