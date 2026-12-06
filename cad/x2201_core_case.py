"""The X2201 core board's case (hardware/core, the 24 x 36 V2 board), for the layout where
the core no longer stacks on the breakout: the core lies MODULE UP on the car's left, in
this case glued to the chassis' flat, and one FFC runs from it to the breakout v4
(hardware/x2201-breakout/README.md). Chosen 2026-12-02 after a trial with the printed
dummies (the user's photo): module up keeps the antenna and the USB-C on top and the gyro
the way the firmware expects it.

The cable: the core's J2 is on its underside, near its left edge, its mouth facing left
(outboard). The FFC leaves it leftward, conductors up, bends down through 180 deg past the
board's left edge (a U, no crease), and runs back right along the case's floor, under the
board; near the core's right edge it climbs, out of a slot in the right wall, over the breakout's
left edge and level across its top into J1, which is on the breakout's TOP (2026-12-03, the
user: every part of the breakout on its top, for one hot plate). A type A (same-side) FFC,
J1 pin k = core pin 31 - k (hardware/x2201-breakout/ffc_map.csv).

Two printed pieces:
  tray  floor, walls, and the blocks the board sits on: across its front end and at its
        two long edges behind the cable (the only places on its underside with no parts
        and no cable). GAP_UNDER of air under the board for J2, the U and the wires. The
        left wall stands off the board by U_ROOM for the U; two blocks at the left edge,
        before and behind the cable, put the board in place there. Glued down by its
        flat floor (double-sided foam tape or CA).
  lid   a plate with a lip inside the walls (a push fit), and ribs pressing the board down
        along its two long edges (the only strips of its top with no parts). The gyro is
        on the core: the board must not move. If the push fit is loose, a drop of glue or
        a strip of tape.

Openings:
  right wall  a slot from the floor up to the board's underside: the cable climbs through it.
  rear        under the board, open across the width (but the corners) for the battery
              and motor wires: their pads W1-W4 are on the underside at the rear, so
              solder them before the board goes in. Above the board, the wall and the lid
              are cut round the USB-C for the plug's body.
  front       nothing: the antenna is behind plain plastic.
The BOOT test point TP1 (top side) is under the lid.

Coordinates: the breakout's (hardware/x2201-breakout/gen_pcb.py): x = its KiCad X, y = 40 - Y
(the car's front at +y). The core keeps the place gen_pcb.py gives it (X -28..-4,
Y 0.35..36.35), now not turned over: its KiCad (x, y) at breakout (X, Y) = (-28 + x, 0.35 + y).
z = 0 is the chassis' flat the case is glued to. How high the breakout sits over that flat
(on the M2 boss) is not known: BREAKOUT_Z is a guess, for the pictures only.

Printing: PETG or PLA, 0.2 layers, 0.4 nozzle, no supports: the tray as it stands (floor
on the bed; the rear wall bridges ~7 over the wire opening, the right wall 16.5 over the
cable slot, at the board's underside), the lid upside down (its plate on the bed). The outputs are already turned
that way.

Run:  python x2201_core_case.py  -> out/x2201_core_case_tray.stl, x2201_core_case_lid.stl,
      x2201_core_fit.stl (case + core dummy + cable + breakout dummy, for looking at),
      x2201_core_case_preview.png
"""

import math
import os

from manifold3d import Manifold, OpType

import core_dummy
import x2201_breakout_dummy as bd
from cad import OUT, box, rbox, render, to_trimesh

# ---- the core's place: as hardware/x2201-breakout/gen_pcb.py (CORE_X0, CORE_Y0), the breakout 40 long
CORE_X0, CORE_Y0, BO_H = -28.0, 0.35, 40.0
W, H, T = 24.0, 36.0, 1.6           # the core

# ---- the cable at the core's J2 (in the core's KiCad x; z from the board's underside)
J2_MOUTH_X = 1.05          # J2's mouth, just in from the board's left edge (gen_pcb.py: CORE_MOUTH)
J2_INSERT = 3.5            # how far the cable goes into J2
STIFF_OUT = 3.5            # MEASURE: the stiffener's length past the mouth (the photo's cable: ~7 long, 3.5 in)
MOUTH_DZ = 0.8             # the cable's centre under the board's underside, in J2 (FH12, bottom contact)
FFC_T = 0.3                # at the stiffener; the plain cable is ~0.1
J2_Y = (9.65, 24.15)       # the core's J2, pin 30 .. pin 1
FFC_W = 15.5               # 30 ways at 0.5
FFC_Y = ((J2_Y[0] + J2_Y[1] - FFC_W) / 2, (J2_Y[0] + J2_Y[1] + FFC_W) / 2)
CABLE_Y = (FFC_Y[0] - 0.6, FFC_Y[1] + 0.6)     # kept clear for it under the board

# ---- the case
GAP = 0.2                  # board edge to wall
WALL = 1.3
R_OUT = 2.5
FLOOR = 0.8
GAP_UNDER = 3.6            # floor to the board's underside: J2 (2.4) and the cable under it, the U, the wires
ZB = FLOOR + GAP_UNDER     # the board's underside
ZT = ZB + T                # its top (the module side)
TOP_CLEAR = 3.2 + 0.2      # the USB-C is 3.2 high, the module 2.4
LID_Z = ZT + TOP_CLEAR     # the lid's underside = the walls' top
LID_T = 1.2
LIP_H, LIP_W, LIP_FIT = 1.0, 0.8, 0.15
RIB_W = 0.8
U_R = (ZB - MOUTH_DZ - FLOOR - FFC_T / 2) / 2          # the U's radius, to the cable's middle
U_OUT = J2_MOUTH_X - STIFF_OUT - U_R - FFC_T / 2       # the U's outermost point (core x)
U_ROOM = -U_OUT + 0.6      # board's left edge to the left wall: the U and 0.6 to spare
SLOT_TOP = ZB              # the cable's slot in the right wall: floor to the board's underside (it climbs there)
CLIMB_X = 22.0             # core x where the cable leaves the floor and climbs to the breakout's top
USB_X = (12.0 - 6.5, 12.0 + 6.5)          # the USB-C at x 12: room for a 13 wide plug body
USB_Z = ZT + 1.6                           # its centre
USB_PLUG_H = 7.0
PADS_Y0 = 31.0             # the wire pads W1-W4 (underside) run y 31.0..35.6

# the board's free strips (core_dummy_parts.json, 0402s included)
#  underside: nothing at x < 1.0 (J2 from 1.1), x > 23.35 (F1 to 23.3), y < 7.25 (Q3)
#  top:       nothing at x < 0.6 (D1 from 0.7), x > 22.8 (D7 to 22.7)
UNDER_FREE = dict(left=1.0, right=23.35, front=7.0)
TOP_FREE = dict(left=0.6, right=22.8)

BREAKOUT_Z = 3.0           # the breakout's underside over the flat: ~3 (the user, 2026-12-02; measure exactly)
J1_MOUTH_X = 0.5          # the breakout's J1, on its TOP, mouth to -X (gen_pcb.py: MOUTH_X)
J1_DZ = 0.8                # MEASURE: the cable's centre over the breakout's top, in J1 (JUSHUO AFC01, 2.0 high)


def cbox(x0, y0, x1, y1, z0, z1):
    """A box given in the core's KiCad (x, y), placed where the core lies (y flipped)."""
    return box(CORE_X0 + x0, BO_H - CORE_Y0 - y1, z0, CORE_X0 + x1, BO_H - CORE_Y0 - y0, z1)


def cavity(grow, z0, z1, r):
    """The inside of the case (the board's outline, U_ROOM more on the left) grown by grow."""
    x0, y0 = -U_ROOM - grow, -GAP - grow
    w, d = W + GAP + U_ROOM + 2 * grow, H + 2 * GAP + 2 * grow
    return rbox(CORE_X0 + x0, BO_H - CORE_Y0 - H + y0, z0, w, d, z1 - z0, max(r, 0.01))


def tray():
    m = cavity(WALL, 0, LID_Z, R_OUT) - cavity(0, FLOOR, LID_Z + 1, 1.2)
    e = 0.01
    # the board sits on these (floor to its underside)
    m += cbox(-U_ROOM - e, -GAP - e, W + GAP + e, UNDER_FREE["front"], 0, ZB)                 # the front end
    for y0, y1 in ((CABLE_Y[1], PADS_Y0 - 0.3), (H - 0.6, H + GAP + e)):                      # behind the cable
        m += cbox(-U_ROOM - e, y0, UNDER_FREE["left"], y1, 0, ZB)
        m += cbox(UNDER_FREE["right"], y0, W + GAP + e, y1, 0, ZB)
    # on the left, the wall is U_ROOM off: these put the board's edge in place (up to its top)
    for y0, y1 in ((-GAP - e, UNDER_FREE["front"]), (CABLE_Y[1], PADS_Y0 - 0.3)):
        m += cbox(-U_ROOM - e, y0, -GAP, y1, 0, ZT)
    m = m ^ cavity(WALL, 0, LID_Z, R_OUT)
    big = 5
    m -= cbox(UNDER_FREE["left"] + 0.5, H - 0.01, UNDER_FREE["right"] - 0.5, H + big, FLOOR, ZB)   # wires out
    m -= cbox(USB_X[0], H - 0.01, USB_X[1], H + big, USB_Z - USB_PLUG_H / 2, LID_Z + 1)            # USB-C plug
    m -= cbox(W - 0.01, CABLE_Y[0], W + big, CABLE_Y[1], FLOOR - 0.01, SLOT_TOP)                 # the cable
    return m


def lid():
    m = cavity(WALL, LID_Z, LID_Z + LID_T, R_OUT)
    m += cavity(-LIP_FIT, LID_Z - LIP_H, LID_Z + 0.01, 1.0) - cavity(-LIP_FIT - LIP_W, LID_Z - LIP_H - 1, LID_Z + 1, 0.3)
    for x0, x1 in ((-0.1, TOP_FREE["left"]), (TOP_FREE["right"] + 0.1, W + GAP - 0.05)):
        m += cbox(x0, 0.5, x1, H - 0.5, ZT, LID_Z + 0.01)
    m -= cbox(USB_X[0], H - 0.01, USB_X[1], H + 5, 0, 99)                                       # the USB-C plug
    m -= cbox(USB_X[0], H - 1.5, USB_X[1], H + 5, 0, LID_Z)                                     # no lip over the USB-C
    return m


def core_placed():
    """The core dummy as it lies: module up, its underside at ZB."""
    board, blocks = core_dummy.build(core_dummy.load())
    return core_dummy.union(board, blocks).translate([CORE_X0, BO_H - CORE_Y0 - H, ZB])


def cable(x_wall):
    """The FFC from inside J2, round the U, along the floor, climbing from CLIMB_X out of the case's slot and
    over the breakout's left edge, level across its top into J1."""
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
        raise SystemExit(f"{name}: not one watertight solid")
    bb = m.bounding_box()
    print(f"{name}: one watertight solid, x {bb[0]:.2f}..{bb[3]:.2f}, y {bb[1]:.2f}..{bb[4]:.2f}, "
          f"z {bb[2]:.2f}..{bb[5]:.2f}")
    return tm


def main():
    t, l = tray(), lid()
    core = core_placed()
    case_x1 = t.bounding_box()[3]
    ffc = cable(case_x1)
    bo_board, bo_blocks = bd.build(*bd.load())
    breakout = bd.solid(bo_board, bo_blocks).translate([0, 0, BREAKOUT_Z])

    # the core touches the case only where it rests and where the ribs press: no volume shared
    for name, a, b in (("tray x core", t, core), ("lid x core", l, core), ("cable x tray", ffc, t), ("cable x lid", ffc, l)):
        v = (a ^ b).volume()
        print(f"{name}: {v:.4f} mm3 shared")
        if v > 0.01:
            raise SystemExit(f"{name}: they run into each other")
    # the cable inside J2 overlaps J2's block, as it should; outside J2 it must clear the core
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
    over = cbox(0, 0, W, H, ZT, ZT + 0.02) ^ l
    print(f"blocks under the board: {under.volume() / 0.02:.1f} mm2; ribs on it: {over.volume() / 0.02:.1f} mm2")
    bb = t.bounding_box()
    print(f"case: x {bb[0]:.1f}..{bb[3]:.1f} ({bb[3] - bb[0]:.1f}) x y {bb[1]:.2f}..{bb[4]:.2f} ({bb[4] - bb[1]:.1f}), "
          f"{LID_Z + LID_T:.1f} high; board underside z {ZB:.1f}, top {ZT:.1f}, lid {LID_Z:.1f}..{LID_Z + LID_T:.1f}")
    print(f"U: radius {U_R:.2f} to the cable's middle, its outside {-U_OUT:.2f} left of the board; wall {U_ROOM:.2f} off")
    run = sum(math.dist(a, b) for a, b in zip(CABLE_PTS, CABLE_PTS[1:]))
    print(f"cable length, both ends fully in: {run:.1f}")
    print(f"USB-C centre {USB_Z:.1f} over the flat")

    os.makedirs(OUT, exist_ok=True)
    check("x2201_core_case_tray", t).export(os.path.join(OUT, "x2201_core_case_tray.stl"))
    lp = l.rotate([180, 0, 0])
    lp = lp.translate([0, -lp.bounding_box()[1] + bb[1], -lp.bounding_box()[2]])
    check("x2201_core_case_lid", lp).export(os.path.join(OUT, "x2201_core_case_lid.stl"))
    fit = Manifold.batch_boolean([t, l, core, ffc, breakout], OpType.Add)
    to_trimesh(fit).export(os.path.join(OUT, "x2201_core_fit.stl"))

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    TRAY, LID, CORE, BO, FFC = (0.85, 0.55, 0.25), (0.55, 0.7, 0.9), (0.2, 0.5, 0.3), (0.3, 0.55, 0.35), (0.92, 0.92, 0.95)
    ymid = BO_H - CORE_Y0 - (FFC_Y[0] + FFC_Y[1]) / 2
    cut = box(-60, ymid - 1.0, -5, 60, ymid + 1.0, 30)   # a 2 mm slice through the cable's middle
    scenes = [
        ("all together (lid on), from the right rear", [(t, TRAY), (l, LID), (ffc, FFC), (breakout, BO)], 30, -55),
        ("lid off: core module up", [(t, TRAY), (core, CORE), (ffc, FFC), (breakout, BO)], 40, -55),
        ("2 mm slice at the cable, seen from the rear: the U on the left, J1 on the breakout's top", [(t ^ cut, TRAY), (l ^ cut, LID), (core ^ cut, CORE), (ffc ^ cut, FFC), (breakout ^ cut, BO)], 0, -90),
        ("from the rear: USB-C over the board, wires out under it", [(t, TRAY), (l, LID), (core, CORE)], 12, -90),
        ("tray from above, car's front up", [(t, TRAY), (ffc, FFC)], 89.9, -90),
        ("as printed: tray, lid", [(t, TRAY), (lp.translate([40, 0, 0]), LID)], 45, -60),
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
