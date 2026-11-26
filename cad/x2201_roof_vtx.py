"""Roof bracket for the X2201's VTX and its fan: x2201_roof_mount.py's base, widened to the roof's
sides, the VTX in a window on the right of the boss, the fan on the left, a duct under the boss
between them.

The user's layout (2026-11-24): the base sits over the roof's screw boss as before (its pocket fits the
boss, an M2.5 up into it). Seen from above with the nose up:

  - right of the boss, a window the VTX goes up into: its inner side is the boss pocket's own edge, so
    the VTX touches the boss; its outer side is open, where the VTX touches the roof's side. The boss
    and the roof's side hold it; one screw holds the part. The VTX's top is flush with the part's top
    (a thermal pad to the roof); it sits on ledges along the window's front and back;
  - the antenna's and the camera's leads: a slot through the window's front and back walls, the
    VTX's middle, top to floor; the outer side is open too;
  - left of the boss, the fan (the user: under the VTX there's not the height for it), level, FAN_GAP
    under the roof for its intake (open at the outer side, front and back). It blows down into a duct:
    a floor under all of it, the room under the fan, under the boss and under the VTX one space. Under
    the fan the floor curves up to the fan's outer edge (the user: a flat floor doesn't steer the air),
    turning the air towards the boss, the duct deepening as it gathers it; under the VTX the floor rises
    VTX_RISE to the outer side, keeping the air on the VTX's underside, out at the right (and the slots). Flip the fan to
    draw the other way if wanted: in at the right, out under the roof;
  - the fan: the two outer holes bolted (M2.5 x 12 pan heads up from the part's bottom, their heads
    sunk in pillars, washer and nut on the fan's top), its inner edge under a lip on the boss's side:
    the inner holes' pillars would choke the duct where it goes under the boss. Put the fan in from
    above at a slant, inner edge under the lip first;
  - the top: roof_mount's fit fore and aft, carried on straight past +-FIT_U, and from the middle out
    to the sides a slight fall, SLOPE (the user: very small). The VTX leans with it;
  - the boss's screw from below, up a tube through the duct, its head in a counterbore.

Hardware:
  1x M2.5 x 6              up into the boss (2 of floor, 4 into it)
  2x M2.5 x 12 pan head (4.2 x 1.6) + washer + nut   pillars -> fan: 2.5 of pillar over the head, 7 of
                           fan, 2.5 for the washer and the nut. The fan's holes may want opening to 2.6.
  thermal pad              VTX top -> roof

Printed floor down: no support (the duct's roof under the boss bridges 24).

Coordinates: u forward, v to the left, z up, the boss's root at the origin.

Run:  python x2201_roof_vtx.py  -> out/x2201_roof_vtx.stl, out/x2201_roof_vtx.png, out/x2201_roof_vtx_sections.png
"""

import os

import numpy as np

from cad import OUT, box, cyl, preview
from x2201_liner import heightfield
from x2201_roof_mount import (BOSS_D, BOSS_L, CELL, FIT, FLOOR, POCKET_D, POCKET_DEPTH, ROOF_U, ROOF_UU,
                              SCREW_CLEAR)

from x2201_shell import ROOF_OVER_STRIPS, roof_filled

# ---- parts -----------------------------------------------------------------------------------
VTX_W, VTX_H = 23.5, 8.0
FAN_W, FAN_T, FAN_HOLES = 25.0, 7.0, 20.0
# ---- bracket ---------------------------------------------------------------------------------
WALL = 2.0                      # front and back of the VTX's window
SLOPE = np.tan(np.radians(1.0))  # the top's fall from the middle out to the sides (the user: very small)
FIT_U = 10.0                    # roof_mount's fit holds to here; straight on beyond
LEDGE = 1.5                     # the VTX sits on these, along the window's front and back
LEAD_SLOT = 14.0                # the antenna's and the camera's leads, through the front and back walls
FAN_GAP = 2.5                   # over the fan, under the roof: its intake, and the nuts (washer 0.5 + nut 2)
DUCT = 3.5                      # under the fan, over the floor
DUCT_FLOOR = 1.2
DUCT_WALL = 1.2                 # round the duct under the fan
VTX_RISE = 2.5                  # the duct's floor under the VTX rises this much to its outer side
SCOOP_N = 24                    # steps along the duct floors' curves
LIP, LIP_T, LIP_L = 1.0, 1.2, 16.0   # over the fan's inner edge
HEAD_SINK_D = 4.2 + 0.4         # the fan bolts' pan heads
FAN_BOLT = 2.8                  # M2.5 clearance
PILLAR_R = 2.8
BOLT_L, NUT_STACK = 12.0, 0.5 + 2.0
HEAD_D = 5.0                    # the boss screw's counterbore
TUBE_WALL = 0.8                 # round it, through the duct

pk = VTX_W / 2 + FIT            # the VTX's window, half, fore and aft
pf = FAN_W / 2 + FIT            # the fan's room, half
win_in = POCKET_D / 2           # the windows' inner sides: the boss pocket's edge
win_out = win_in + VTX_W + 2 * FIT   # the VTX's outer side (right, v negative)
fan_out = win_in + FAN_W + 2 * FIT   # the fan's outer side (left)
vc = (win_in + win_out) / 2     # the VTX's centre, |v|
fc = (win_in + fan_out) / 2     # the fan's centre, v
half_u = pk + WALL
pocket_bot = -POCKET_DEPTH - FLOOR

# ---- the camera (Walksnail, as x2201_fpv_mount.py), hung in front between two cheeks -----------
CAM_W, CAM_H, CAM_L = 14.0, 12.0, 12.0   # body: across the cheeks, height, depth behind the lens
LENS_D, LENS_L = 10.0, 6.0
CAM_HOLE = 4.7                  # the user (2026-11-24): the bracket's front face to the side holes' axis
CAM_PIVOT_BACK = CAM_HOLE - FIT  # side holes to the body's back, taken as: its back on the face
CHEEK_T, CHEEK_L = 2.0, 11.0
CAM_SCREW = 2.2                 # M2 x 4 through the cheeks into the camera's side holes
ROOF_CLEAR = 0.3                # the cheeks' tops under the scanned roof (it falls faster than the fit here)
TILT = (-15, 15)                # checked, nose down .. up
pivot_u = half_u + CAM_HOLE
pivot_z = -12.0                 # the user (2026-11-24): the side holes / lens axis 12 under the boss root
cheek_v = CAM_W / 2 + FIT       # the cheeks' inner faces


def cheeks():
    """Two plates down from the roof either side of the camera, round at the bottom about the pivot."""
    from scipy.interpolate import RegularGridInterpolator
    u0, u1 = half_u - 0.5, pivot_u + CHEEK_L / 2
    xs = np.arange(u0 - 1, u1 + 1 + CELL / 2, CELL)
    ys = np.arange(-cheek_v - CHEEK_T - 1, cheek_v + CHEEK_T + 1 + CELL / 2, CELL)
    U, V = np.meshgrid(xs, ys, indexing="ij")
    ru, rv, rh = roof_filled()
    scan = RegularGridInterpolator((ru, rv), rh, bounds_error=False, fill_value=None)(np.c_[U.ravel(), V.ravel()]).reshape(U.shape)
    t = np.minimum(top(U, V), scan - ROOF_CLEAR)
    under = heightfield(xs, ys, (t + 40).astype(np.float32)).translate([0, 0, -40])
    out = None
    for s in (1, -1):
        v0, v1 = sorted((s * cheek_v, s * (cheek_v + CHEEK_T)))
        c = (box(u0, v0, pivot_z, u1, v1, 5) ^ under) + cyl(0, 0, 0, CHEEK_T, CHEEK_L / 2).rotate([-90, 0, 0]).translate([pivot_u, v0, pivot_z])
        out = c if out is None else out + c
    out -= cyl(0, 0, -50, 50, CAM_SCREW / 2).rotate([-90, 0, 0]).translate([pivot_u, 0, pivot_z])
    return out ^ box(-100, -100, z_bot, 100, 100, 50)  # cut flat at the floor's level: the bed


def camera(tilt=0.0):
    """The camera, tilt in degrees, nose up positive, about its side holes."""
    body = box(-CAM_PIVOT_BACK, -CAM_W / 2, -CAM_H / 2, CAM_L - CAM_PIVOT_BACK, CAM_W / 2, CAM_H / 2)
    lens = cyl(0, 0, 0, LENS_L, LENS_D / 2).rotate([0, 90, 0]).translate([CAM_L - CAM_PIVOT_BACK, 0, 0])
    return (body + lens).rotate([0, -tilt, 0]).translate([pivot_u, 0, pivot_z])


def top(u, v):
    """The part's top: roof_mount's fit fore and aft, straight on past +-FIT_U; falling SLOPE to the sides."""
    uc = np.clip(u, -FIT_U, FIT_U)
    f = ROOF_U * uc + ROOF_UU * uc ** 2
    f = f + (ROOF_U + 2 * ROOF_UU * uc) * (u - uc)  # the slope at the ends, carried on
    return f - SLOPE * np.abs(v)


def vtx_plane():
    """The VTX's top (on the right): a plane z = a + b u + c v with the top's fall to the side, at the
    lowest of the part's top over its four corners (the roof bows up over its middle a little: the
    thermal pad's job)."""
    c = SLOPE  # v negative: the top falls as v does
    cu = np.array([1, 1, -1, -1]) * VTX_W / 2
    cv = -(vc + np.array([1, -1, 1, -1]) * VTX_W / 2)
    return np.array([(top(cu, cv) - c * cv).min(), 0.0, c])


def plane_z(co, u, v):
    return co[0] + co[1] * u + co[2] * v


def vtx_frame(co):
    """3x4: the VTX's frame (x' along u, y' along v, z' square to its top, origin its top's centre)."""
    n = np.array([-co[1], -co[2], 1.0])
    n /= np.linalg.norm(n)
    e1 = np.array([1.0, 0, co[1]])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    return np.c_[e1, e2, n, [0.0, -vc, plane_z(co, 0.0, -vc)]]


CO = vtx_plane()
M = vtx_frame(CO)
fan_top = top(np.array([pf, -pf]), fan_out).min() - FAN_GAP
fan_bot = fan_top - FAN_T
floor_top = fan_bot - DUCT
z_bot = floor_top - DUCT_FLOOR
pillar = fan_bot - z_bot
head_sink = pillar - (BOLT_L - FAN_T - NUT_STACK)  # the bolt just reaches through the nut


def across(pts, u0, u1):
    """A solid of the (v, z) outline pts, from u0 to u1 fore and aft."""
    from manifold3d import CrossSection, Manifold
    P = np.array(pts, float)
    if np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]) < 0:
        P = P[::-1]  # clockwise outlines fill to nothing
    cs = CrossSection([P])
    # extrude's (x, y, z) -> (v, z, u): a cyclic swap of the axes, no mirror
    return Manifold.extrude(cs, u1 - u0).transform(np.array([[0, 0, 1, u0], [1, 0, 0, 0], [0, 1, 0, 0]], float))


def scoop():
    """The floor under the fan, curved up to the fan's outer edge: the air the fan blows down is turned
    towards the boss and the VTX, and the duct deepens as it gathers more of it."""
    v0, v1 = win_in - 0.5, fan_out - DUCT_WALL
    x = np.linspace(0, 1, SCOOP_N + 1)
    curve = [(win_in + (v1 - win_in) * t, floor_top + DUCT * t ** 2) for t in x]
    return across([(v0, floor_top - 0.5), (v0, floor_top)] + curve + [(v1 + 0.5, fan_bot), (v1 + 0.5, floor_top - 0.5)],
                  -pk - 0.5, pk + 0.5)


def vtx_ramp():
    """The floor under the VTX, rising to its outer side: the duct narrows, the air kept on the VTX's
    underside."""
    va, vb = -win_in, -win_out
    x = np.linspace(0, 1, SCOOP_N + 1)
    curve = [(va + (vb - va) * t, floor_top + VTX_RISE * t) for t in x]
    return across([(va + 0.5, floor_top - 0.5), (va + 0.5, floor_top)] + curve + [(vb, floor_top - 0.5)],
                  -pk - 0.5, pk + 0.5)


def body():
    xs = np.arange(-half_u - 1, half_u + 1 + CELL / 2, CELL)
    ys = np.arange(-win_out - 1, fan_out + 1 + CELL / 2, CELL)
    U, V = np.meshgrid(xs, ys, indexing="ij")
    under = heightfield(xs, ys, (top(U, V) + 40).astype(np.float32)).translate([0, 0, -40])
    return under ^ box(-half_u, -win_out, z_bot, half_u, fan_out, 5)


def bracket():
    b = body()
    # the fan's room: all of the left over the fan's underside but the boss's bar
    b -= box(-50, win_in, fan_bot, 50, 60, 20)
    # the duct: under the fan (walled round), under the boss's bar (up to the pocket's floor), and the
    # VTX's window, straight down from the roof to the floor
    b -= box(-pk, win_in - 0.5, floor_top, pk, fan_out - DUCT_WALL, fan_bot + 0.5)
    b -= box(-pk, -win_in - 0.5, floor_top, pk, win_in + 0.5, pocket_bot)
    b -= box(-pk, -win_out - 1, floor_top, pk, -win_in, 20)
    # the VTX's ledges, up to its underside (leaning with it)
    under_vtx = box(-100, -100, -100, 100, 100, -VTX_H).transform(M)
    for su in (1, -1):
        uu = sorted((su * (pk - LEDGE), su * (pk + 0.5)))
        b += box(uu[0], -win_out, floor_top - 0.5, uu[1], -win_in + 0.5, 0) ^ under_vtx
    # the leads' slots, front and back, top to floor
    b -= box(-half_u - 1, -vc - LEAD_SLOT / 2, floor_top, half_u + 1, -vc + LEAD_SLOT / 2, 20)
    # the duct's floors: curved up under the fan, rising under the VTX (after the slots: they stay whole)
    b += scoop() + vtx_ramp()
    # the fan: a lip over its inner edge, pillars under its outer holes
    b += box(-LIP_L / 2, win_in - 0.5, fan_top + 0.1, LIP_L / 2, win_in + FIT + LIP, fan_top + 0.1 + LIP_T)
    for su in (1, -1):
        hu, hv = su * FAN_HOLES / 2, fc + FAN_HOLES / 2
        b += cyl(hu, hv, z_bot, fan_bot, PILLAR_R)
        b -= cyl(hu, hv, z_bot - 1, fan_bot + 1, FAN_BOLT / 2)
        b -= cyl(hu, hv, z_bot - 1, z_bot + head_sink, HEAD_SINK_D / 2)
    # the boss: its pocket, the screw, a tube up through the duct for the screwdriver
    # (above the fan's underside the tube's kept between the windows: the VTX and the fan reach the bar)
    tube = cyl(0, 0, z_bot, pocket_bot + 0.5, HEAD_D / 2 + TUBE_WALL)
    b += tube ^ (box(-50, -win_in, z_bot - 1, 50, win_in, 0) + box(-50, -50, z_bot - 1, 50, 50, fan_bot))
    b -= cyl(0, 0, -POCKET_DEPTH, 5, POCKET_D / 2)
    b -= cyl(0, 0, z_bot - 1, 0, SCREW_CLEAR / 2)
    b -= cyl(0, 0, z_bot - 1, pocket_bot, HEAD_D / 2)
    b += cheeks()
    return max(b.decompose(), key=lambda m: m.volume())  # zero-volume slivers off the cuts dropped


def ghosts():
    vtx = box(-VTX_W / 2, -VTX_W / 2, -VTX_H, VTX_W / 2, VTX_W / 2, 0).transform(M)
    fan = box(-FAN_W / 2, fc - FAN_W / 2, fan_bot, FAN_W / 2, fc + FAN_W / 2, fan_top)
    boss = cyl(0, 0, -BOSS_L, 0, BOSS_D / 2)
    return vtx, fan, boss


if __name__ == "__main__":
    import trimesh

    b = bracket()
    vtx, fan, boss = ghosts()
    print(f"VTX: top at its corners {', '.join('%.2f' % plane_z(CO, su * VTX_W / 2, -(vc + sv * VTX_W / 2)) for su in (1, -1) for sv in (1, -1))}; "
          f"leans {np.degrees(np.arctan(CO[2])):.1f} deg to the outside")
    U, V = np.meshgrid(np.linspace(-VTX_W / 2, VTX_W / 2, 25), -(vc + np.linspace(-VTX_W / 2, VTX_W / 2, 25)), indexing="ij")
    g = top(U, V) - plane_z(CO, U, V)
    print(f"part's top over the VTX's top: {g.min():.2f} .. {g.max():.2f} (the roof bowing up over its middle)")
    print(f"VTX into the bracket {(b ^ vtx).volume():.2f} mm3, into the boss {(vtx ^ boss).volume():.2f} mm3; "
          f"fan into the bracket {(b ^ fan).volume():.2f} mm3")
    vtx_under = min(plane_z(CO, su * VTX_W / 2, -(vc + sv * VTX_W / 2)) for su in (1, -1) for sv in (1, -1)) - VTX_H
    print(f"fan top {fan_top:.2f}, bottom {fan_bot:.2f}; duct floor {floor_top:.2f}; VTX underside lowest {vtx_under:.2f} "
          f"(air under it {vtx_under - floor_top:.1f}); under the boss's bar {pocket_bot - floor_top:.1f}")
    print(f"fan bolts: pillar {pillar:.1f}, head sunk {head_sink:.1f}")
    cam = camera()
    tilts = [t for t in range(TILT[0], TILT[1] + 1) if (b ^ camera(t)).volume() < 0.01]
    print(f"camera: side holes {pivot_u:.1f} forward of the boss, {pivot_z:.1f} under its root; body {pivot_z - CAM_H / 2:.1f} .. "
          f"{pivot_z + CAM_H / 2:.1f}; into the bracket level {(b ^ cam).volume():.2f} mm3; tilts clear: "
          + (f"{tilts[0]} .. {tilts[-1]} deg" if tilts else "none"))
    mesh = b.translate([0, 0, -z_bot]).to_mesh()
    tm = trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=False)
    tm.export(os.path.join(OUT, "x2201_roof_vtx.stl"))
    grey, dark, blue, red = (0.62, 0.66, 0.72), (0.15, 0.16, 0.18), (0.3, 0.45, 0.8), (0.8, 0.3, 0.3)
    preview([("from above (nose to the right)", [(b, grey)], 90, -90),
             ("as printed", [(b, grey)], 35, -60),
             ("VTX right, fan left, camera, boss", [(b, grey), (vtx, dark), (fan, blue), (cam, dark), (boss, red)], 35, -60),
             ("from the side (nose to the right)", [(b, grey), (vtx, dark), (fan, blue), (cam, dark)], 0, -90)],
            os.path.join(OUT, "x2201_roof_vtx.png"))
    # sections: the 3-D preview's renderer draws the open windows poorly
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 4, figsize=(20, 5.5))
    for a, (z, what) in zip(ax, ((floor_top + 1, "the duct"), (fan_bot + 1, "the fan"), (-7.0, "the VTX's middle"),
                                 (-2.0, "by the roof"))):
        for poly in b.slice(z).to_polygons():
            P = np.vstack([poly, poly[:1]])
            a.fill(-P[:, 1], P[:, 0], color=grey, ec="k")
        a.set_aspect("equal")
        a.set_title(f"{what}, {z:.1f} under the boss's root\n(from above, nose up)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "x2201_roof_vtx_sections.png"), dpi=70)
    # a cut across the car through the middle of the windows, off the boss: the air's way
    fig, a = plt.subplots(figsize=(10, 4))
    for m, col in ((b, grey), (vtx, dark), (fan, blue)):
        sec = (m ^ box(5.95, -100, -100, 6.05, 100, 100))
        mm = sec.to_mesh()
        P = np.asarray(mm.vert_properties)[:, :3]
        for t in np.asarray(mm.tri_verts):
            a.fill(-P[t, 1], P[t, 2], color=col, ec=col, lw=0.3)
    a.set_aspect("equal")
    a.set_title("across the car at 6 mm forward of the boss (from the front: right of the car on the right)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "x2201_roof_vtx_cut.png"), dpi=80)
    print(f"part {2 * half_u:.1f} long x {win_out + fan_out:.1f} wide (VTX side {win_out:.1f}, fan side {fan_out:.1f}); "
          f"bottom {z_bot:.1f} under the boss's root ({ROOF_OVER_STRIPS + z_bot:.1f} over the chassis' strips)")
    print(f"printed {' x '.join('%.1f' % e for e in tm.extents)} mm, watertight {tm.is_watertight}, "
          f"{len(b.decompose())} piece(s), {b.volume() / 1000:.1f} cm3")
