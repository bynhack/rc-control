"""The X2201 core board's open-top slide-in cradle (hardware/core, the 24 x 36 V2 board).

Simple, single-piece, support-free design:
  - Front (antenna end): two C-shaped slide-in pockets over the bare PCB corners left and right of the
    antenna (x 0..3.4 and x 20.6..24.0, y 0..5.2), with a 1.75 mm vertical slot gripping the 1.6 mm PCB.
    The antenna window (x 3.4..20.6) stays completely open.
  - Sides: continuous solid side walls with zero relief slits. The 30-pin FFC exit slot on the right
    wall (y 8.55..25.25) bridges cleanly between solid 10 mm front and 12 mm rear wall piers, with a
    full 2.25 mm tall solid beam above it — prints reliably with no supports.
  - Rear (pad / USB-C end): fully open across the entire board width (no rear clips or corner stops) so
    the board slides straight into the front pockets like a card, and the floor under W1-W4 (y 30.5..36)
    is completely cut out so thick battery and motor wires exit freely on the pad side.

Run:  python x2201_core_case.py  -> out/x2201_core_case_tray.stl,
      x2201_core_fit.stl (cradle + core dummy + cable + breakout dummy),
      x2201_core_case_preview.png
"""

import math
import os

from manifold3d import CrossSection, Manifold, OpType

import core_dummy
import x2201_breakout_dummy as bd
from cad import OUT, box, rbox, render, to_trimesh

# ---- the core's place: as hardware/x2201-breakout/gen_pcb.py (CORE_X0, CORE_Y0), the breakout 40 long
CORE_X0, CORE_Y0, BO_H = -28.0, 0.35, 40.0
W, H, T = 24.0, 36.0, 1.6           # the core

# ---- the cable at the core's J2 (in the core's KiCad x; z from the board's underside)
J2_MOUTH_X = 1.05          # J2's mouth, just in from the board's left edge
J2_INSERT = 3.5            # how far the cable goes into J2
STIFF_OUT = 3.5            # stiffener length past the mouth
MOUTH_DZ = 0.8             # cable centre under the board's underside, in J2
FFC_T = 0.3                # at the stiffener; plain cable is ~0.1
J2_Y = (9.65, 24.15)       # core J2, pin 30 .. pin 1
FFC_W = 15.5               # 30 ways at 0.5
FFC_Y = ((J2_Y[0] + J2_Y[1] - FFC_W) / 2, (J2_Y[0] + J2_Y[1] + FFC_W) / 2)
CABLE_Y = (FFC_Y[0] - 0.6, FFC_Y[1] + 0.6)     # kept clear for it under the board

# ---- the open-top slide-in cradle (minimal height)
GAP = 0.2                  # board edge to wall
WALL = 1.3
R_OUT = 2.5
FLOOR = 0.6
GAP_UNDER = 2.75           # tightest clearance for J2 (2.4 conservative / 2.0 real) + FFC (0.3 / 0.1)
ZB = FLOOR + GAP_UNDER     # board underside (3.35 mm)
ZT = ZB + T                # board top (4.95 mm)
WALL_Z = ZT + 0.65         # continuous side wall (5.60 mm -> 2.25 mm solid bridge beam over FFC slot)

# Front slide-in triangular bridge pockets (left & right of the antenna):
# Hypotenuse connects front wall directly to side wall (~7.4 mm clean linear bridge, zero overhang corners, zero supports).
POCKET_Y = 6.0             # depth along side wall (C21 starts at y 7.0, R30 at y 6.73)
POCKET_L_X = 4.0           # left pocket reaches x 0..4.0 along front wall (U1 starts at 4.3)
POCKET_R_X = 20.0          # right pocket reaches x 20.0..24.0 along front wall (U1 ends at 19.7)
POCKET_GAP = 0.15          # vertical clearance above board top (slot height = 1.75 mm for 1.6 mm PCB)
POCKET_T = 1.2             # top lip thickness
POCKET_Z = ZT + POCKET_GAP + POCKET_T   # 6.30 mm max cradle height

# Right-edge self-supporting retaining rail (runs along the bare right edge y = 0..30.5, D7 ends at x 22.70)
RIGHT_RAIL_OVER = 0.90     # overlaps board right edge by 0.90 mm (reaches x = 23.10, 0.40 mm clear of D7)
RIGHT_RAIL_DZ = 0.75       # 55 deg chamfer (~0.28 mm step per 0.2 mm layer: crisp support-free print, tighter hold)

U_R = (ZB - MOUTH_DZ - FLOOR - FFC_T / 2) / 2
U_OUT = J2_MOUTH_X - STIFF_OUT - U_R - FFC_T / 2
U_ROOM = -U_OUT + 0.6
SLOT_TOP = ZB
CLIMB_X = 24.0
PADS_Y0 = 31.0             # W1-W4 pads run y 31.0..35.6

# Free strips on the core's underside
UNDER_FREE = dict(left=1.0, right=23.35, front=6.8)

BREAKOUT_Z = 3.0
J1_MOUTH_X = 0.5
J1_DZ = 0.8


def cbox(x0, y0, x1, y1, z0, z1):
    """A box given in the core's KiCad (x, y), placed where the core lies (y flipped)."""
    return box(CORE_X0 + x0, BO_H - CORE_Y0 - y1, z0, CORE_X0 + x1, BO_H - CORE_Y0 - y0, z1)


def cavity(grow, z0, z1, r):
    """The inside of the cradle (board outline + U_ROOM on the left) grown by grow."""
    x0, y0 = -U_ROOM - grow, -GAP - grow
    w, d = W + GAP + U_ROOM + 2 * grow, H + 2 * GAP + 2 * grow
    return rbox(CORE_X0 + x0, BO_H - CORE_Y0 - H + y0, z0, w, d, z1 - z0, max(r, 0.01))


def cpoly(pts_xy, z0, z1):
    """Extrude a 2D polygon given in core KiCad (x, y) coordinates from z0 to z1 (y flipped to world)."""
    world_pts = [(CORE_X0 + x, BO_H - CORE_Y0 - y) for x, y in pts_xy]
    # Ensure counter-clockwise winding in world XY so CrossSection produces a positive solid
    area2 = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(world_pts, world_pts[1:] + world_pts[:1]))
    if area2 < 0:
        world_pts.reverse()
    return Manifold.extrude(CrossSection([world_pts]), z1 - z0).translate([0, 0, z0])


def tray():
    outer = cavity(WALL, 0, POCKET_Z, R_OUT)
    m = cavity(WALL, 0, WALL_Z, R_OUT) - cavity(0, FLOOR, WALL_Z + 1, 1.2)
    e = 0.01

    # ---- Board support ledges (floor to ZB) ----
    m += cbox(-U_ROOM - e, -GAP - e, W + GAP + e, UNDER_FREE["front"], 0, ZB)                 # front platform
    # Left rear support ledge moved all the way to the rear-left corner (y 31.5..36.2, x <= 0.90, 0.80 mm clear of MOT_A)
    # so y 25.25..31.5 on the left stays open for the FFC U-bend when setting the board down rearwards before sliding forward.
    m += cbox(-U_ROOM - e, 31.5, 0.90, H + GAP + e, 0, ZB)                                    # rear-left corner ledge
    m += cbox(UNDER_FREE["right"], CABLE_Y[1], W + GAP + e, PADS_Y0 - 0.5, 0, ZB)             # rear-right ledge (under FFC pier)

    # Left side lateral guides (keep board aligned in X across U_ROOM)
    m += cbox(-U_ROOM - e, -GAP - e, -GAP, UNDER_FREE["front"], 0, WALL_Z)
    m += cbox(-U_ROOM - e, 31.5, -GAP, H + GAP + e, 0, WALL_Z)                                # rear-left corner guide

    # ---- Front triangular bridge pockets (left & right of the antenna, zero supports) ----
    # Extrude each corner solid from z = 0..POCKET_Z, then carve the 1.75 mm PCB slot cleanly (zero tangent seams).
    lip_z0 = ZT + POCKET_GAP
    m += cpoly(
        [(-U_ROOM - WALL - 0.1, -GAP - WALL - 0.1), (POCKET_L_X, -GAP - WALL - 0.1), (POCKET_L_X, -GAP - 0.25), (-GAP - 0.25, POCKET_Y), (-U_ROOM - WALL - 0.1, POCKET_Y)],
        0, POCKET_Z + 0.1,
    )
    m += cpoly(
        [(POCKET_R_X, -GAP - WALL - 0.1), (W + GAP + WALL + 0.1, -GAP - WALL - 0.1), (W + GAP + WALL + 0.1, POCKET_Y), (W + GAP + 0.25, POCKET_Y), (POCKET_R_X, -GAP - 0.25)],
        0, POCKET_Z + 0.1,
    )
    # Carve the 1.75 mm slide-in board slot cleanly under both triangular lips
    m -= cbox(-GAP, -GAP, W + GAP, POCKET_Y + 0.5, ZB, lip_z0)

    # ---- Right-edge self-supporting retaining rail (y = 0..30.5) ----
    # Raises the right wall to POCKET_Z and steps inward cleanly (~0.28 mm/layer, zero supports)
    # from (W+GAP, ZT+0.05) to (W-RIGHT_RAIL_OVER, ZT+0.05+RIGHT_RAIL_DZ), holding the right edge down firmly.
    rx_in = W - RIGHT_RAIL_OVER
    rz_start = ZT + 0.05
    rz_top_chamfer = rz_start + RIGHT_RAIL_DZ
    rail_len = (PADS_Y0 - 0.5) - (-GAP - WALL - 0.1)
    # Build XZ profile in XY, extrude along +Z by rail_len, rotate +90 deg around X so profile Z->+Z and extrusion +Z->-Y (core +Y)
    prof_xz = [
        (CORE_X0 + W + GAP, ZT - 0.5),
        (CORE_X0 + W + GAP + WALL + 0.2, ZT - 0.5),
        (CORE_X0 + W + GAP + WALL + 0.2, POCKET_Z + 0.1),
        (CORE_X0 + rx_in, POCKET_Z + 0.1),
        (CORE_X0 + rx_in, rz_top_chamfer),
        (CORE_X0 + W + GAP, rz_start),
    ]
    right_rail = Manifold.extrude(CrossSection([prof_xz]), rail_len).rotate([90, 0, 0]).translate(
        [0, BO_H - CORE_Y0 - (-GAP - WALL - 0.1), 0]
    )
    m += right_rail

    # Clip to clean rounded outer envelope
    m = m ^ outer

    # ---- Openings: remove entire rear-right wall & wire floor + right FFC slot ----
    big = 5
    # Remove floor and right wall from y = PADS_Y0 - 0.5 (30.5 mm) to rear (keeps 5.25 mm solid right pier behind FFC slot).
    # Rear-left corner ledge & guide (x <= 0.90, y 31.5..36.2) stay intact; rear board entry stays open for slide-in.
    m -= cbox(0.95, PADS_Y0 - 0.5, W + big, H + big, -1, POCKET_Z + 1)
    m -= cbox(-GAP, H + GAP - 0.01, W + big, H + big, -1, POCKET_Z + 1)
    # Right wall FFC cable exit slot (clean 16.7 mm bridge between solid 10 mm front and 5.25 mm rear piers)
    m -= cbox(W - 0.01, CABLE_Y[0], W + big, CABLE_Y[1], FLOOR - 0.01, SLOT_TOP)

    return m


def core_placed():
    """The core dummy as it lies: module up, its underside at ZB."""
    board, blocks = core_dummy.build(core_dummy.load())
    return core_dummy.union(board, blocks).translate([CORE_X0, BO_H - CORE_Y0 - H, ZB])


def cable():
    """The FFC from inside J2, round the U, along the floor, climbing out of the right slot into J1."""
    zm = ZB - MOUTH_DZ
    zf = FLOOR + FFC_T / 2
    cx, cz = CORE_X0 + J2_MOUTH_X - STIFF_OUT, (zm + zf) / 2
    pts = [(CORE_X0 + J2_MOUTH_X + J2_INSERT, zm), (cx, zm)]
    pts += [(cx - U_R * math.sin(a), cz + U_R * math.cos(a)) for a in [math.pi * i / 16 for i in range(1, 16)]]
    zj = BREAKOUT_Z + 1.6 + J1_DZ
    pts += [(cx, zf), (CORE_X0 + CLIMB_X, zf), (-0.3, zj), (J1_MOUTH_X + J2_INSERT, zj)]
    m = Manifold()
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, z1 - z0)
        a = math.degrees(math.atan2(z1 - z0, x1 - x0))
        seg = box(0, -FFC_W / 2, -FFC_T / 2, L, FFC_W / 2, FFC_T / 2).rotate([0, -a, 0]).translate([x0, 0, z0])
        m += seg
    CABLE_PTS[:] = pts
    return m.translate([0, BO_H - CORE_Y0 - (FFC_Y[0] + FFC_Y[1]) / 2, 0])


CABLE_PTS = []


def check(name, m):
    tm = to_trimesh(m)
    if m.is_empty() or len(m.decompose()) != 1 or not tm.is_watertight:
        raise SystemExit(f"{name}: not one watertight solid (parts={len(m.decompose())}, watertight={tm.is_watertight})")
    bb = m.bounding_box()
    print(f"{name}: one watertight solid, x {bb[0]:.2f}..{bb[3]:.2f}, y {bb[1]:.2f}..{bb[4]:.2f}, "
          f"z {bb[2]:.2f}..{bb[5]:.2f}")
    return tm


def main():
    t = tray()
    core = core_placed()
    ffc = cable()
    bo_board, bo_blocks = bd.build(*bd.load())
    breakout = bd.solid(bo_board, bo_blocks).translate([0, 0, BREAKOUT_Z])

    for name, a, b in (("tray x core", t, core), ("cable x tray", ffc, t)):
        v = (a ^ b).volume()
        print(f"{name}: {v:.4f} mm3 shared")
        if v > 0.01:
            raise SystemExit(f"{name}: they run into each other")
    outside_j2 = box(-99, -99, -99, CORE_X0 + J2_MOUTH_X, 99, 99)
    v = ((ffc ^ outside_j2) ^ core).volume()
    print(f"cable x core (outside J2): {v:.4f} mm3")
    if v > 0.01:
        raise SystemExit("the cable runs into the core")
    outside_j1 = box(-99, -99, -99, J1_MOUTH_X, 99, 99)
    v = ((ffc ^ outside_j1) ^ breakout).volume()
    print(f"cable x breakout (outside J1): {v:.4f} mm3")
    if v > 0.01:
        raise SystemExit("the cable runs into the breakout")

    under = cbox(0, 0, W, H, ZB - 0.02, ZB) ^ t
    print(f"support area under the board: {under.volume() / 0.02:.1f} mm2")
    bb = t.bounding_box()
    print(f"cradle: x {bb[0]:.1f}..{bb[3]:.1f} ({bb[3] - bb[0]:.1f}) x y {bb[1]:.2f}..{bb[4]:.2f} ({bb[4] - bb[1]:.1f}), "
          f"cradle height {bb[5]:.2f} (board underside {ZB:.2f}, board top {ZT:.2f}, USB-C top {ZT + 3.2:.2f})")
    print(f"U: radius {U_R:.2f} to cable middle, wall {U_ROOM:.2f} off board left edge")
    run = sum(math.dist(a, b) for a, b in zip(CABLE_PTS, CABLE_PTS[1:]))
    print(f"cable length, both ends fully in: {run:.1f} mm")

    os.makedirs(OUT, exist_ok=True)
    check("x2201_core_case_tray", t).export(os.path.join(OUT, "x2201_core_case_tray.stl"))
    fit = Manifold.batch_boolean([t, core, ffc, breakout], OpType.Add)
    to_trimesh(fit).export(os.path.join(OUT, "x2201_core_fit.stl"))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    TRAY, CORE, BO, FFC = (0.85, 0.55, 0.25), (0.2, 0.5, 0.3), (0.3, 0.55, 0.35), (0.92, 0.92, 0.95)
    ymid = BO_H - CORE_Y0 - (FFC_Y[0] + FFC_Y[1]) / 2
    cut = box(-60, ymid - 1.0, -5, 60, ymid + 1.0, 30)
    scenes = [
        ("installed: slide-in pockets only, solid right FFC bridge", [(t, TRAY), (core, CORE), (ffc, FFC), (breakout, BO)], 35, -55),
        ("front-left angle: antenna completely open, twin pockets", [(t, TRAY), (core, CORE)], 35, 130),
        ("2 mm slice at FFC cable (from rear)", [(t ^ cut, TRAY), (core ^ cut, CORE), (ffc ^ cut, FFC), (breakout ^ cut, BO)], 0, -90),
        ("from rear: full width slide-in & open floor for W1-W4 wires", [(t, TRAY), (core, CORE)], 12, -90),
        ("cradle from above (front up): open wire window at rear", [(t, TRAY), (ffc, FFC)], 89.9, -90),
        ("as printed (single piece, solid bridge, zero supports)", [(t, TRAY)], 40, -55),
    ]
    fig, axes = plt.subplots(3, 2, figsize=(15, 17), dpi=100)
    for ax, (title, parts, el, az) in zip(axes.flat, scenes):
        ax.imshow(render(parts, el, az, size=(720, 520)))
        ax.set_title(title, fontsize=13)
        ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "x2201_core_case_preview.png"))


if __name__ == "__main__":
    main()
