"""Roof pod for the X2201: the VTX, its fan and the camera under the roof, drawn as one part round the
air's way. Where each thing sits is x2201_roof_vtx.py's (settled with the user, 2026-11-24) and is
read from it; the solid is new.

Settled, not touched here:
  - the roof's boss at the origin, an M2.5 x 6 up into it from below;
  - the VTX (Walksnail Ascent Lite+, 23.5 x 23.5 x 8, a finned metal body, its plugs all in its sides)
    right of the boss, its top on the roof (thermal pad), against the boss and the roof's side;
  - the fan (25 x 25 x 7) left of the boss, level, FAN_GAP under the roof, blowing down, two bolts
    through its outer holes, its inner edge under a lip;
  - the camera 14 between cheeks; its side holes were 4.7 in front of the front face and 12 under the
    boss's root, moved after the first print (CAM_FWD, CAM_UP below).

The air's way (the user: a real air path, not just air that gets there). One channel of about one
section from the fan to the far edge of the VTX, nothing square in it:
  - under the fan a bowl, round under the rotor (not a square tray: no dead corners), its floor a wedge
    deepening towards the throat as it gathers the air, FLOOR thin there for depth: that section, at
    the fan's inner edge, is the narrowest of the old part's way and the first thing widened;
  - under the boss the throat: the ceiling runs straight from the fan's underside to the VTX's, the
    walls close in from the bowl's width to between the VTX's ledges, and the boss's screw sits in a
    teardrop, round to the air, its tail under the VTX (the old part had a round tube across the flow
    and a step up into the bar);
  - under the VTX a closed channel: the leads' slots are 4 deep in the walls' tops, well over the
    VTX's underside, so no air is lost through the front and back walls; the floor rises, the gap
    closing to EXIT_GAP, all the air along the whole underside and out at the outer edge;
  - the floor meets the walls in a round, all the way.

The camera: two arms out of the front wall, each tall at the wall (the roof down to the bed) and
tapering to a round eye at the side hole (its underside up to the eye at 45 degrees), flared into
the wall on the outside. The wall between them
stands full height: the arms' root. The front lead slot stops at the right arm's outer face. The
floor's end under the VTX's outer edge is rounded over: the air turns down the shell's side.

The outside: front and back walls one rail the whole width (beside the fan to the fan's top, curving up
to the spine and down to the corner); the boss's bar a spine the whole length, its edge over the fan
the fan's lip; the fan's bolts in the bowl's corners; corners rounded, the bed's edge chamfered.

Hardware:
  1x M2.5 x 6              up into the boss
  2x M2.5 x 12 pan head + washer + nut   the fan's outer holes, heads sunk in the part's bottom
  2x M2 x 4                the arms -> the camera's side holes
  thermal pad              VTX top -> roof

Printed floor down, no support: the throat's ceiling bridges from wall to wall over the teardrop.

Coordinates: u forward, v to the left, z up, the boss's root at the origin.

Run:  python x2201_roof_pod.py
      -> out/x2201_roof_pod.stl, out/x2201_roof_pod.png, out/x2201_roof_pod_air.png, out/x2201_roof_pod_compare.png
"""

import os

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold

import x2201_roof_vtx as old
from cad import OUT, box, cyl, preview, render
from x2201_liner import heightfield
from x2201_roof_mount import CELL, FIT, POCKET_D, POCKET_DEPTH, SCREW_CLEAR
from x2201_roof_vtx import (CAM_SCREW, CHEEK_T, CO, DUCT_WALL, FAN_BOLT, FAN_HOLES, HEAD_D, HEAD_SINK_D, LEAD_SLOT,
                            LEDGE, LIP, M, PILLAR_R, ROOF_CLEAR, TUBE_WALL, VTX_H, across, cheek_v, fan_bot, fan_out,
                            fan_top, fc, half_u, head_sink, pf, pk, plane_z, top, vc, win_in,
                            win_out, z_bot)

# ---- the air's way ---------------------------------------------------------------------------
FLOOR = 0.8                     # under the bowl and the throat (4 layers): depth for the air
BOWL_R = 2.5                    # the floor's round into the walls
WEDGE = 1.5                     # the bowl's floor: depth ~ 1 - t^WEDGE, t from the throat out
EXIT_GAP = 4.0                  # under the VTX at its outer edge: the section there about the bowl's mouth's
EXIT_R = 1.6                    # the floor's end rounded over: the air turns down the shell's side, not into it
TAIL = 11.0                     # the teardrop's tail, downstream of the screw
STEPS = 24                      # along the curves
# ---- the outside -----------------------------------------------------------------------------
CORNER_FAN = 4.0                # the outline's corners on the fan's side, about the bolts
CORNER_VTX = 1.5                # on the VTX's side: the posts there are 2 thick
BED_CHAMFER = 0.45
RAIL_RUN = 4.0                  # the rails' curves beside the fan, each end
SLOT_R = 1.5                    # the lead slots' bottom corners
ARM_FLARE = 2.2                 # the arms into the wall, outside (short of the M2's head at the eye)
# the lead slots (the user, 2026-11-25): both about the middle of the VTX's edge, open at the top
CAM_SLOT = 11.0                 # the front one, the camera's lead: this wide,
CAM_DEPTH = 4.0                 # this deep from the wall's top
ANT_SLOT = 2.5                  # the back one, the antenna's: this wide,
ANT_DEPTH = 4.0                 # this deep from the wall's top (the socket is at the VTX's top)
# ---- the camera, after the first print (the user's photo, 2026-11-25: it did not go in) ----------
CAM_FWD = 6.0                   # the side holes further forward than x2201_roof_vtx's 4.7 (the user, 2026-11-25,
                                # against the first print): room behind the board for its plug and lead
CAM_UP = 4.0                    # and higher (the user, the same)
CAM_BACK = 5.3                  # side holes to the board's back (the photo)
EYE_R = 3.7                     # the arms' eyes
pivot_u = old.pivot_u + CAM_FWD
pivot_z = old.pivot_z + CAM_UP

f0 = z_bot + FLOOR              # the channel's floor at its deepest
vo = fan_out - DUCT_WALL        # the bowl's outer edge
lw = pk - LEDGE                 # the channel's half width under the VTX, between its ledges
lip_face = win_in + FIT + LIP   # the spine's side over the fan's inner edge
cheek_out = cheek_v + CHEEK_T   # the arms' outer faces, |v|
eye_r = EYE_R
tear_r = HEAD_D / 2 + TUBE_WALL


def vtx_under(v):
    """The VTX's underside over v (it leans with the roof)."""
    return plane_z(CO, 0.0, v) - VTX_H


z_exit = vtx_under(-win_out) - EXIT_GAP
ceil_in = vtx_under(-win_in)    # the throat's ceiling where it meets the VTX


def poly(pts):
    P = np.array(pts, float)
    if np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]) < 0:
        P = P[::-1]
    return CrossSection([P])


def ease(t):
    return t * t * (3 - 2 * t)


def under_top(u0, u1, v0, v1, scan=False):
    """Everything under the part's top over this patch (scan: and ROOF_CLEAR under the scanned roof,
    which falls faster than the fit in front)."""
    xs = np.arange(u0 - 1, u1 + 1 + CELL / 2, CELL)
    ys = np.arange(v0 - 1, v1 + 1 + CELL / 2, CELL)
    U, V = np.meshgrid(xs, ys, indexing="ij")
    t = top(U, V)
    if scan:
        from scipy.interpolate import RegularGridInterpolator

        from x2201_shell import roof_filled
        ru, rv, rh = roof_filled()
        s = RegularGridInterpolator((ru, rv), rh, bounds_error=False, fill_value=None)(np.c_[U.ravel(), V.ravel()])
        t = np.minimum(t, s.reshape(U.shape) - ROOF_CLEAR)
    return heightfield(xs, ys, (t + 40).astype(np.float32)).translate([0, 0, -40])


# ---- the outline -----------------------------------------------------------------------------
def rounded(u0, v0, u1, v1, r):
    return CrossSection.square([u1 - u0 - 2 * r, v1 - v0 - 2 * r]).translate([u0 + r, v0 + r]).offset(r, JoinType.Round)


def outline():
    """From above: the body, its corners rounded, the two arms flared into its front."""
    fan = rounded(-half_u, -win_out, half_u, fan_out, CORNER_FAN) ^ CrossSection.square([100, 100]).translate([-50, 0])
    vtx = rounded(-half_u, -win_out, half_u, fan_out, CORNER_VTX) ^ CrossSection.square([100, 100]).translate([-50, -100])
    tip = pivot_u + eye_r
    bay = CrossSection.square([tip + 5 - half_u, 2 * cheek_v]).translate([half_u, -cheek_v])
    o = fan + vtx + CrossSection.square([tip - half_u + 1, 2 * cheek_out]).translate([half_u - 1, -cheek_out])
    o = o.offset(ARM_FLARE, JoinType.Round).offset(-ARM_FLARE, JoinType.Round)  # the concave corners filled
    return o - bay


def mold():
    """The outline, upright, its bed edge chamfered: the finished part is cut to this."""
    o, n = outline(), 3
    m = Manifold.extrude(o, 60).translate([0, 0, z_bot + BED_CHAMFER])
    for k in range(n):
        step = o.offset(-BED_CHAMFER * (1 - k / n), JoinType.Miter)
        m += Manifold.extrude(step, BED_CHAMFER / n + 0.01).translate([0, 0, z_bot + BED_CHAMFER * k / n])
    return m


# ---- the air ---------------------------------------------------------------------------------
def air_plan():
    """The channel from above: round under the rotor, straight to the throat, closing in to between
    the VTX's ledges."""
    bowl = CrossSection.circle(pk, 128).translate([0, vo - pk])
    run = CrossSection.square([2 * pk, vo - pk - win_in + 0.5]).translate([-pk, win_in - 0.5])
    neck = poly([(-pk, win_in), (pk, win_in), (lw, -win_in), (lw, -win_out - 8), (-lw, -win_out - 8), (-lw, -win_in)])
    return bowl + run + neck


def air_profile():
    """The channel across the car, (v, z): the bowl's wedge, the throat's straight ceiling, the floor
    rising under the VTX."""
    vi = win_in + 1.0
    wedge = [(vi + (vo - vi) * t, f0 + (fan_bot - f0) * t ** WEDGE) for t in np.linspace(1, 0, STEPS + 1)]
    v_rise = -tear_r
    v_end = -win_out + EXIT_R
    rise = [(v_rise + (v_end - v_rise) * t, f0 + (z_exit - f0) * ease(t)) for t in np.linspace(0, 1, STEPS + 1)]
    over = [(v_end + EXIT_R * np.cos(a), z_exit - EXIT_R + EXIT_R * np.sin(a)) for a in np.linspace(np.pi / 2, np.pi, 9)[1:]]
    return [(vo, fan_bot + 0.5)] + wedge + rise + over + [(-win_out - 8, z_exit - EXIT_R), (-win_out - 8, 20), (-win_in, 20),
                                                    (-win_in, ceil_in), (win_in, fan_bot), (win_in, fan_bot + 0.5)]


def air():
    plan, n = air_plan(), 8
    a = Manifold.extrude(plan, 40).translate([0, 0, f0 + BOWL_R])
    for k in range(n):
        h = BOWL_R * (k + 0.5) / n
        inset = BOWL_R - np.sqrt(BOWL_R ** 2 - (BOWL_R - h) ** 2)
        a += Manifold.extrude(plan.offset(-inset, JoinType.Round), BOWL_R / n + 0.01).translate([0, 0, f0 + BOWL_R * k / n])
    return a ^ across(air_profile(), -50, 50)


def teardrop(r=tear_r):
    """Round the boss's screw, through the throat: round to the air, a tail under the VTX. (Without
    the screw, r small: a fin, still the throat's ceiling's prop in the print.)"""
    plan = (CrossSection.circle(r, 64) + CrossSection.circle(0.5, 16).translate([0, -TAIL])).hull()
    keep = across([(10, z_bot - 1), (10, fan_bot), (win_in, fan_bot), (win_in, -POCKET_DEPTH - 1.0), (-win_in, -POCKET_DEPTH - 1.0), (-win_in, ceil_in - 0.4),
                   (-30, vtx_under(-30) - 0.4), (-30, z_bot - 1)], -10, 10)
    return Manifold.extrude(plan, 30).translate([0, 0, z_bot]) ^ keep


# ---- the camera's arms -----------------------------------------------------------------------
def arm_top(u0, u1):
    """The arms' tops, (u, z): one smooth curve ROOF_CLEAR or more under the scanned roof over the arms'
    width (cut to the scan itself the tops came out as rough as the scan: the user, 2026-11-25). The
    scan ends about 23 forward; the curve carries on falling beyond."""
    from scipy.interpolate import RegularGridInterpolator

    from x2201_shell import roof_filled
    ru, rv, rh = roof_filled()
    f = RegularGridInterpolator((ru, rv), rh, bounds_error=False, fill_value=None)
    us = np.arange(half_u - 2, 22.01, 0.5)
    vs = np.arange(-cheek_out - ARM_FLARE, cheek_out + ARM_FLARE + 0.01, 0.5)
    U, V = np.meshgrid(us, vs, indexing="ij")
    lim = np.minimum(f(np.c_[U.ravel(), V.ravel()]).reshape(U.shape) - ROOF_CLEAR, top(U, V)).min(axis=1)
    c = np.polyfit(us, lim, 2)
    c[2] -= max(0.0, float((np.polyval(c, us) - lim).max()))
    return [(u, float(np.polyval(c, u))) for u in np.linspace(u0, u1, 4 * STEPS + 1)]


def arms():
    tip = pivot_u + eye_r
    root_top = float(top(half_u, cheek_out))
    # the eye is off the bed: the arm's underside comes up to it at 45 degrees, no support
    k = eye_r * np.sqrt(0.5)
    foot = pivot_u + k - (pivot_z - k - z_bot)
    prof = (CrossSection.square([1.0, root_top - z_bot]).translate([half_u - 1, z_bot])
            + CrossSection.circle(eye_r, 96).translate([pivot_u, pivot_z])
            + CrossSection.circle(0.05, 8).translate([max(foot, half_u), z_bot + 0.05])).hull()
    prof ^= poly([(half_u - 2, z_bot - 1)] + arm_top(half_u - 2, tip + 1) + [(tip + 1, z_bot - 1)])
    side = Manifold.extrude(prof, 60).rotate([90, 0, 0]).translate([0, 30, 0])  # (u, z) outline, along v
    plan = outline() ^ CrossSection.square([tip - half_u + 2, 60]).translate([half_u - 1, -30])
    a = Manifold.extrude(plan, 40).translate([0, 0, z_bot]) ^ side
    return a - cyl(0, 0, -50, 50, CAM_SCREW / 2).rotate([-90, 0, 0]).translate([pivot_u, 0, pivot_z])


def camera(tilt=0.0):
    """The camera at this part's side holes, tilt in degrees, nose up positive."""
    body = box(-CAM_BACK, -old.CAM_W / 2, -old.CAM_H / 2, old.CAM_L - CAM_BACK, old.CAM_W / 2, old.CAM_H / 2)
    lens = cyl(0, 0, 0, old.LENS_L, old.LENS_D / 2).rotate([0, 90, 0]).translate([old.CAM_L - CAM_BACK, 0, 0])
    return (body + lens).rotate([0, -tilt, 0]).translate([pivot_u, 0, pivot_z])


# ---- the part --------------------------------------------------------------------------------
def rail_cut(v0, u0, u1):
    """What comes off a wall beside the fan: above a curve down from the spine to the fan's top, along
    it, and down to the fan's underside before the corner."""
    end = fan_out - CORNER_FAN
    t = np.linspace(0, 1, STEPS + 1)
    down = [(v0 + RAIL_RUN * x, fan_top + RAIL_RUN * (1 - ease(x))) for x in t]
    off = [(end - RAIL_RUN * (1 - x), fan_top - (fan_top - fan_bot) * ease(x)) for x in t]
    return across([(v0, 20)] + down + off + [(60, fan_bot), (60, 20)], u0, u1)


def slot(v0, v1, u0, u1, sill):
    """A lead slot: open at the top, down to sill, its bottom corners round."""
    a = np.linspace(0, np.pi / 2, 9)
    lo, hi = sorted((v0, v1))
    r = min(SLOT_R, (hi - lo) / 2)
    left = [(lo + r * (1 - np.sin(x)), sill + r * (1 - np.cos(x))) for x in a[::-1]]
    right = [(hi - r * (1 - np.sin(x)), sill + r * (1 - np.cos(x))) for x in a]
    return across([(lo, 20)] + left + right + [(hi, 20)], u0, u1)


def bracket(boss_slot=None, slot_fwd=0.0):
    """boss_slot: None, the roof's screw holds the part (the boss's pocket, the screw up into it); a
    length, the part is held from below instead (x2201_cabin_pod.py) and the boss only stands in a
    slot this much longer than itself fore and aft, its middle slot_fwd forward of the boss, no screw."""
    under = under_top(-half_u, half_u, -win_out, fan_out)
    b = under ^ box(-half_u, -win_out, z_bot, half_u, fan_out, 5)

    # the fan's room between the rails; the rails (the front one full height across the arms' root)
    b -= box(-pf, win_in, fan_bot, pf, 60, 20)
    b -= rail_cut(lip_face, -50, 0) + rail_cut(cheek_out, 0, 50)
    # the spine over the fan's inner edge: the lip, its whole length
    b += box(-half_u, win_in - 0.5, fan_top + 0.1, half_u, lip_face, 5) ^ under

    # the VTX's window, down to its underside: what's left under it at the front and back are its ledges
    under_vtx = box(-100, -100, -100, 100, 100, -VTX_H).transform(M)
    b -= box(-pk, -win_out - 1, -30, pk, -win_in, 20) - under_vtx
    # the leads' slots: the camera's in front, the antenna's behind
    b -= slot(-vc - ANT_SLOT / 2, -vc + ANT_SLOT / 2, -half_u - 1, -pk + 0.1, float(top(-half_u, -vc)) - ANT_DEPTH)
    cam_slot = slot(-vc - CAM_SLOT / 2, -vc + CAM_SLOT / 2, pk - 0.1, half_u + 1, float(top(half_u, -vc)) - CAM_DEPTH)
    b -= cam_slot

    # the air's way, and the screw's teardrop in it
    b -= air()
    b += teardrop() if boss_slot is None else teardrop(1.2)

    # the fan's bolts, in the bowl's corners
    for su in (1, -1):
        hu, hv = su * FAN_HOLES / 2, fc + FAN_HOLES / 2
        b += cyl(hu, hv, z_bot, fan_bot, PILLAR_R)
        b -= cyl(hu, hv, z_bot - 1, fan_bot + 1, FAN_BOLT / 2)
        b -= cyl(hu, hv, z_bot - 1, z_bot + head_sink, HEAD_SINK_D / 2)

    # the boss: its pocket, the screw, its head up the teardrop
    if boss_slot is None:
        b -= cyl(0, 0, -POCKET_DEPTH, 5, POCKET_D / 2)
        b -= cyl(0, 0, z_bot - 1, 0, SCREW_CLEAR / 2)
        b -= cyl(0, 0, z_bot - 1, -POCKET_DEPTH - 2.0, HEAD_D / 2)
    else:
        ends = [CrossSection.circle(POCKET_D / 2, 64).translate([s * boss_slot / 2 + slot_fwd, 0]) for s in (1, -1)]
        b -= Manifold.extrude((ends[0] + ends[1]).hull(), POCKET_DEPTH + 5).translate([0, 0, -POCKET_DEPTH])

    b += arms() - rail_cut(cheek_out, 0, 50) - cam_slot  # the left arm's flare under the rail's curve
    b ^= mold()
    return max(b.decompose(), key=lambda m: m.volume())


def section_area(b, solids, v):
    """The channel's open section across the flow at v, mm2."""
    zc = fan_bot if v > win_in else (vtx_under(v) if v < -win_in else -POCKET_DEPTH - 2.0)
    r = box(-pk, v - 0.05, z_bot, pk, v + 0.05, zc) - b
    for s in solids:
        r -= s
    return r.volume() / 0.1


if __name__ == "__main__":
    import matplotlib
    import trimesh

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    b = bracket()
    was = old.bracket()
    vtx, fan, boss = old.ghosts()
    cam = camera()
    print(f"VTX into the part {(b ^ vtx).volume():.2f} mm3, fan {(b ^ fan).volume():.2f}, camera level "
          f"{(b ^ cam).volume():.2f}, boss {(b ^ boss).volume():.2f}")
    tilts = [t for t in range(old.TILT[0], old.TILT[1] + 1) if (b ^ camera(t)).volume() < 0.01]
    print("camera tilts clear: " + (f"{tilts[0]} .. {tilts[-1]} deg" if tilts else "none"))
    env = box(-half_u, -win_out, z_bot, old.pivot_u + old.CHEEK_L / 2, fan_out, 5)
    print(f"outside the old part's envelope (the longer arms): {(b - env).volume():.2f} mm3")
    print(f"camera: side holes {pivot_u - half_u:.1f} in front of the face, {-pivot_z:.1f} under the boss's root; board's back "
          f"{pivot_u - CAM_BACK - half_u:.1f} off the face; body's top {pivot_z + old.CAM_H / 2:.1f}, the arms' tips at {pivot_u + eye_r:.1f}")
    stations = [("bowl, mid", fc), ("bowl's mouth", win_in + 0.6), ("throat, at the screw", 0.0),
                ("VTX, inner edge", -win_in - 1.0), ("VTX, middle", -vc), ("VTX, outer edge", -win_out + 0.5)]
    print("the channel's section, mm2 (new / old):")
    for name, v in stations:
        print(f"  {name:22s} {section_area(b, (vtx, fan), v):6.1f} / {section_area(was, (vtx, fan), v):6.1f}")
    print(f"floor {f0:.2f}; throat ceiling {fan_bot:.2f} -> {ceil_in:.2f}; VTX underside {vtx_under(-win_in):.2f} .. "
          f"{vtx_under(-win_out):.2f}; exit floor {z_exit:.2f}")
    mesh = b.translate([0, 0, -z_bot]).to_mesh()
    tm = trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=False)
    tm.export(os.path.join(OUT, "x2201_roof_pod.stl"))
    print(f"printed {' x '.join('%.1f' % e for e in tm.extents)} mm, watertight {tm.is_watertight}, "
          f"{len(b.decompose())} piece(s), {b.volume() / 1000:.1f} cm3 (was {was.volume() / 1000:.1f})")

    grey, dark, blue, red = (0.62, 0.66, 0.72), (0.15, 0.16, 0.18), (0.3, 0.45, 0.8), (0.8, 0.3, 0.3)
    full = [(b, grey), (vtx, dark), (fan, blue), (cam, dark), (boss, red)]
    preview([("as printed, from the front left", [(b, grey)], 35, -60),
             ("as printed, from the back right", [(b, grey)], 35, 120),
             ("from above (nose to the right)", [(b, grey)], 90, -90),
             ("from the front", [(b, grey)], 0, 0),
             ("with the VTX, fan, camera, boss", full, 35, -60),
             ("from the side (nose to the right)", full, 0, -90)],
            os.path.join(OUT, "x2201_roof_pod.png"))

    views = (("from the front left", 35, -60), ("from the back right", 35, 120), ("from the front", 0, 0))
    fig, ax = plt.subplots(2, 3, figsize=(21, 10.5), dpi=80)
    for row, (name, m) in zip(ax, (("before (x2201_roof_vtx)", was), ("after (x2201_roof_pod)", b))):
        for a, (what, el, az) in zip(row, views):
            a.imshow(render([(m, grey)], el, az))
            a.set_title(f"{name}: {what}", fontsize=13)
            a.set_axis_off()
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "x2201_roof_pod_compare.png"))

    # the air's way: the channel from above, and cut across the car, old and new
    fig, ax = plt.subplots(2, 2, figsize=(17, 9.5), dpi=80, gridspec_kw={"width_ratios": [1, 1.5]})
    for row, (name, m) in zip(ax, (("before", was), ("after", b))):
        a = row[0]
        for p in m.slice(f0 + 2.6).to_polygons():
            P = np.vstack([p, p[:1]])
            a.fill(-P[:, 1], P[:, 0], color=grey, ec="k", lw=0.6)
        a.set_aspect("equal")
        a.set_title(f"{name}: the channel from above, {f0 + 2.6 - z_bot:.1f} over the bed (nose up, fan on the left)")
        a = row[1]
        for s, col in ((m, grey), (vtx, dark), (fan, blue)):
            mm = (s ^ box(5.95, -100, -100, 6.05, 100, 100)).to_mesh()
            P = np.asarray(mm.vert_properties)[:, :3]
            for t in np.asarray(mm.tri_verts):
                a.fill(-P[t, 1], P[t, 2], color=col, ec=col, lw=0.3)
        a.set_aspect("equal")
        a.set_title(f"{name}: across the car, 6 forward of the boss (from the front: fan on the left, VTX on the right)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "x2201_roof_pod_air.png"))
