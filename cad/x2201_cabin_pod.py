"""The X2201's roof pod held from the cabin floor: x2201_roof_pod.py's pod and x2201_fpv_testplate.py's
plate (the chassis' two M2 bosses and its post) as one part.

The user, 2026-11-25: the roof pod as it stands is settled as the roof-fixed part. This one is fixed
in the car instead, on the floor plate's holes, and not screwed to the roof: the roof's boss only
stands in a slot in the pod's spine, long fore and aft (BOSS_SLOT), so an error in where the plate's
holes are against the roof cannot keep the part from going in.

Where the plate is against the pod: its bosses are on the roof boss's fore-and-aft line; the camera's
side holes, moved across onto that line, are about CAM_TO_REAR from the plate's rear boss (the user,
by measure), behind it.

How high: PLATE_GAP, the plate's top under the pod's underside (the user, by measure).

The solid (the user, 2026-11-25, with photos of the plate and the pod in the car): the pod hangs behind
the plate, over the main board, so nothing may come down under it. The plate's two sides are carried
back as rails, outside the main board, each up to SIDE_EXT wider than the plate (the user: 4 at most);
on each rail's outermost edge (the user) a web stands, as high as the pod's underside, falling to the
plate in front of the pod, and from the webs' tops shoulders reach in to the pod:
  - on the fan's side one along the pod's wall, up it to the fan's underside;
  - on the VTX's side one under each end of the pod's edge and up its end walls; between the two it
    is open: the air's way out, and the VTX's leads.
Nothing outside the pod stands higher than its underside but those slopes: the shell narrows above.
After the first print (the user, 2026-11-25): the pod POD_FWD further forward, the gap 4.5 less, and the
rails behind the plate FOOT deeper than the plate, down onto the car's flat there.
Printed feet down: the plate is FOOT over the bed, the pod's underside and the arms higher: support under them.
The rear boss's screw is under the camera's nose: in before the camera.

Coordinates: the pod's (u forward, v to the left, z up, the roof boss's root at the origin).

Run:  python x2201_cabin_pod.py  -> out/x2201_cabin_pod.stl, out/x2201_cabin_pod.png
"""

import os

import numpy as np
import trimesh
from manifold3d import Manifold

import x2201_fpv_testplate as tp
import x2201_roof_pod as pod
from cad import OUT, box, cyl, preview
from x2201_roof_vtx import z_bot

SLOT_FWD = 3.0                  # the slot's middle forward of where the boss is taken to be (the user, from the print)
BOSS_SLOT = 8.0                 # the roof boss's slot: this much longer than the boss, fore and aft (+-4)
CAM_TO_REAR = 8.0               # the camera's side holes to the plate's rear boss (the user: "about 8"),
CAM_AHEAD = False               # the camera's behind it (the user, 2026-11-25)
PLATE_GAP = 5.5                 # the plate's top under the pod's underside: 10 by measure, 4.5 less after the first print (the user)
POD_FWD = 10.0                  # the pod forward of where CAM_TO_REAR puts it (the user, after the first print)
FOOT_GAP = 8.0                  # the feet's fronts this far behind the plate's rear edge: the servo's lead goes under there (the user)
FOOT = 3.1                      # the rails behind the plate: this far down under it, onto the car's flat (the user)
SIDE_EXT = 3.0                  # the rails outside the plate's sides (the user: 4 at most)
WEB = 2.5                       # the webs
SHOULDER = 2.5                  # the shoulders from the webs in to the pod: this deep under the pod's underside
SHOULDER_IN = 7.0               # the VTX's side's two: from here to the pod's ends
VTX_DROP = 1.0                  # the VTX's seat (the ledges it lies on), its walls' tops and their lead slots: this much lower
                                # than the roof pod's (the user: the VTX's top, level with the walls', bears on the roof)
WALL_CH = None                  # (in, down); not wanted after all (the user). Was (4.0, 3.0)
#            # the pod's end walls' outer top corners on the VTX's side, cut off aslant: in, down (the user)
FAN_TAB = (8.0, 1.5)            # the fan, no bolts (the user: bolted it bears on the roof): pushed in from the side under the
                                # spine's lip and a tab over each inner corner: the tab's legs, its thickness
RAIL_ON = 20.0                  # the rails' run along the plate's sides

# the plate's own frame -> the pod's: its rear boss on the roof boss's line
du = pod.pivot_u - (CAM_TO_REAR if CAM_AHEAD else -CAM_TO_REAR) - POD_FWD   # the plate's rear boss is its origin
z_top = z_bot - PLATE_GAP       # the plate's top
z_bed = z_top - tp.T


def holes():
    return [((x + du, y), d) for x, y, d in tp.holes]


def part():
    b = pod.bracket(boss_slot=BOSS_SLOT, slot_fwd=SLOT_FWD)
    front = du + tp.x0 + 3                      # the webs' feet, on the plate
    out = tp.W / 2 + SIDE_EXT
    b += tp.plate().translate([du, 0, z_bed])
    web = pod.poly([(-pod.half_u, z_bed), (-pod.half_u, z_bot), (pod.half_u, z_bot), (front, z_top), (front, z_bed)])
    for (v0, v1), (r0, r1) in (((out - WEB, out), (pod.fan_out, out)), ((-out, -out + WEB), (-out, -pod.win_out + WEB))):
        b += Manifold.extrude(pod.rounded(-pod.half_u, r0, du + tp.x0 + RAIL_ON, r1, 2.0), tp.T).translate([0, 0, z_bed])
        b += Manifold.extrude(pod.rounded(-pod.half_u, r0, du + tp.x0 - FOOT_GAP, r1, 2.0), FOOT + 0.1).translate([0, 0, z_bed - FOOT])
        b += Manifold.extrude(web, v1 - v0).rotate([90, 0, 0]).translate([0, v1, 0])
    # the webs' tops in to the pod. The fan's side: one shoulder along the pod's wall, up it to the fan's underside
    hl = pod.half_u - pod.CORNER_FAN
    b += pod.across([(pod.fan_out - 0.05, z_bot - SHOULDER), (out, z_bot - SHOULDER), (out, z_bot), (pod.fan_out - 0.05, pod.fan_bot)], -hl, hl)
    # the VTX's side: a shoulder under each end of the pod's edge and up its end walls; between them open, the air's way out
    for s in (1, -1):
        u0, u1 = sorted((s * SHOULDER_IN, s * pod.half_u))
        b += pod.across([(-out, z_bot - SHOULDER), (-pod.win_out + WEB, z_bot - SHOULDER), (-pod.win_out + WEB, z_bot + 0.4), (-out, z_bot)], u0, u1)
        u0, u1 = sorted((s * pod.lw, s * pod.half_u))
        b += pod.across([(-out, z_bot - 0.5), (-pod.win_out + 0.05, z_bot - 0.5), (-pod.win_out + 0.05, pod.vtx_under(-pod.win_out))], u0, u1)
    b ^= box(-200, -out, -100, 200, out, 100)
    # the VTX lower: its window, the walls' tops on its side and the lead slots, all down by VTX_DROP
    down = [0, 0, -VTX_DROP]
    b -= (box(-pod.pk, -pod.win_out - 1, -30, pod.pk, -pod.win_in, 20)
          - box(-100, -100, -100, 100, 100, -pod.VTX_H).transform(pod.M)).translate(down)
    b -= box(-pod.half_u, -pod.win_out - 0.5, z_bot + 1, pod.half_u, -pod.win_in, 50) - pod.under_top(-pod.half_u, pod.half_u, -pod.win_out, pod.fan_out).translate(down)
    vc = pod.vc
    b -= pod.slot(-vc - pod.ANT_SLOT / 2, -vc + pod.ANT_SLOT / 2, -pod.half_u - 1, -pod.pk + 0.1, float(pod.top(-pod.half_u, -vc)) - pod.ANT_DEPTH).translate(down)
    b -= pod.slot(-vc - pod.CAM_SLOT / 2, -vc + pod.CAM_SLOT / 2, pod.pk - 0.1, pod.half_u + 1, float(pod.top(pod.half_u, -vc)) - pod.CAM_DEPTH).translate(down)
    cv, cz = WALL_CH or (0, 0)
    for u0, u1 in () if WALL_CH is None else ((pod.pk - 0.1, pod.half_u + 1), (-pod.half_u - 1, -pod.pk + 0.1)):
        ue = np.clip((u0 + u1) / 2, -pod.half_u, pod.half_u)
        za, zb = float(pod.top(ue, -pod.win_out)) - cz - VTX_DROP, float(pod.top(ue, -pod.win_out + cv)) + 0.3 - VTX_DROP
        k = (zb - za) / cv
        b -= pod.across([(-pod.win_out - 1, za - k), (-pod.win_out - 1, 30), (-pod.win_out + cv + 1, 30), (-pod.win_out + cv + 1, zb + k)], u0, u1)
    # the fan: its bolts' holes and their heads' sinks filled, a tab over each inner corner
    leg, th = FAN_TAB
    for su in (1, -1):
        hu, hv = su * pod.FAN_HOLES / 2, pod.fc + pod.FAN_HOLES / 2
        b += cyl(hu, hv, z_bot, pod.fan_bot, pod.PILLAR_R) + cyl(hu, hv, z_bot, z_bot + pod.head_sink, pod.HEAD_SINK_D / 2 + 0.1)
        tab = pod.poly([(su * (pod.pf + 0.5), pod.win_in - 0.5), (su * (pod.pf - leg), pod.win_in - 0.5), (su * (pod.pf + 0.5), pod.win_in + leg)])
        b += (Manifold.extrude(tab, th).translate([0, 0, pod.fan_top + 0.15])
              ^ pod.under_top(-pod.half_u, pod.half_u, -pod.win_out, pod.fan_out) ^ box(-pod.half_u, 0, -50, pod.half_u, 50, 50))
    for (u, v), d in holes():
        b -= cyl(u, v, z_bed - 1, z_top + 1, d / 2)
    return b


if __name__ == "__main__":
    b = part()
    vtx, fan, boss = pod.old.ghosts()
    cam = pod.camera()
    vtx = vtx.translate([0, 0, -VTX_DROP])
    print(f"VTX into the part {(b ^ vtx).volume():.2f} mm3, fan {(b ^ fan).volume():.2f}, camera {(b ^ cam).volume():.2f}, "
          f"boss {(b ^ boss).volume():.2f}")
    tilts = [t for t in range(-15, 16) if (b ^ pod.camera(t)).volume() < 0.01]
    print(f"camera tilts clear: {tilts[0]} .. {tilts[-1]} deg; its underside {pod.pivot_z - pod.old.CAM_H / 2 - z_top:.1f} over the plate")
    for name, ((u, v), d) in zip(("rear boss", "front boss", "post"), holes()):
        print(f"  {name}: {u:.1f} forward of the roof boss, {v:.1f} left, {d} hole")
    print(f"camera's side holes {pod.pivot_u:.1f} forward, {pod.pivot_z - z_top:.1f} over the plate's top; "
          f"the roof boss's root {-z_top:.1f} over the plate's top; plate {tp.x0 + du:.1f} .. {tp.x0 + tp.LEN + du:.1f}")
    mesh = b.translate([0, 0, FOOT - z_bed]).to_mesh()
    tm = trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=False)
    tm.export(os.path.join(OUT, "x2201_cabin_pod.stl"))
    print(f"printed {' x '.join('%.1f' % e for e in tm.extents)} mm, watertight {tm.is_watertight}, "
          f"{len(b.decompose())} piece(s), {b.volume() / 1000:.1f} cm3")
    grey, dark, blue, red = (0.62, 0.66, 0.72), (0.15, 0.16, 0.18), (0.3, 0.45, 0.8), (0.8, 0.3, 0.3)
    full = [(b, grey), (vtx, dark), (fan, blue), (cam, dark), (boss, red)]
    preview([("as printed, from the front left", [(b, grey)], 35, -60),
             ("as printed, from the back right", [(b, grey)], 35, 120),
             ("from above (nose to the right)", [(b, grey)], 90, -90),
             ("with the VTX, fan, camera, roof boss", full, 35, -60),
             ("from the side (nose to the right)", full, 0, -90),
             ("from underneath", [(b.rotate([180, 0, 0]), grey)], 60, -60)],
            os.path.join(OUT, "x2201_cabin_pod.png"))
