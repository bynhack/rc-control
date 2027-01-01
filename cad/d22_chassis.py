"""D22: 3D-printed RWD drift chassis, the X2201's size, no body shell (first version).

What it has to do (2026-12-27, agreed with the user):
  - the X2201's footprint: wheelbase ~127, 220 x 90, so a shell can be shared later
  - 55 deg of steering or more on both front wheels
  - the venue's drift track: 19 % climbs, a 0.26 m road, 0.30 m bends, so weight on the rear axle
  - the 40 x 40 board (V1, V4, expansion V3: the same outline and the same two holes)

How it is laid out, rear to front:
  ballast box and TPU bumper - 260 motor BEHIND the axle - locked straight axle in a pod - flex plate -
  battery across, right in front of the axle - board over the servo - slide rack - front axle - TPU bumper

Steering: the servo lies flat, shaft forward, horn up. A pin on the horn runs in a slot in the slide rack; the rack
runs on a dovetail rail across the car; one adjustable tie rod to each knuckle. link_angle() solves the linkage.

Coordinates (mm): x forward, 0 = rear axle; y the car's left; z up, 0 = the ground.

Numbers marked MEASURE are not measured yet: guesses, or read off a product picture. Fix them before printing.

Run:  .venv/bin/python d22_chassis.py          checks, STLs, pictures
      .venv/bin/python d22_chassis.py check    checks only
Out:  out/d22_*.stl (each lying as it prints), out/d22_assembly.png, out/d22_front.png,
      out/d22_labels.png, out/d22_measure.png
"""

import logging
import math
import os
import sys

from manifold3d import CrossSection, JoinType, Manifold

from cad import OUT, box, cyl, extrude_xz, preview, rbox, render, to_trimesh

# ==== 1. dimensions ===================================================================

# ---- the car ----
WB = 127.0                  # MEASURE: the X2201's wheelbase, 127.3 off the client's dimensioned picture
TIRE_D, TIRE_W = 33.0, 11.0  # our own printed wheels; the X2201's are 33.2 off the same picture
AXLE_Z = TIRE_D / 2         # 16.5
GAP = 5.5                   # the kingpin to the wheel's inner face: the arms never meet the wheel, at any angle
KP_Y = 28.0                 # the kingpin's y; the wheel spans KP_Y + 5.5 .. + 16.5 = 33.5 .. 44.5
WHEEL_Y0, WHEEL_Y1 = KP_Y + GAP, KP_Y + GAP + TIRE_W

# ---- screws ----
M2_PILOT, M2_CLEAR = 1.7, 2.3
M25_PILOT, M25_CLEAR, M25_HEAD = 2.1, 2.8, 5.0  # countersunk heads from below
M3_CLEAR = 3.2

# ---- servo, "17 g" (MEASURE all: out/d22_measure.png says which is which) ----
SV_A = 29.0                 # body length, along y
SV_B = 13.5                 # body thickness, along z as it lies
SV_C = 29.0                 # body depth, from the bottom to the face the shaft comes out of
SV_D = 33.0                 # between the two ears' holes
SV_E = 8.0                  # from the shaft's face back to the ears' front
SV_EAR_T = 2.5
SV_F = 7.0                  # the shaft's centre off the body's middle = the sheet's F - A / 2
SV_X1 = 103.0               # the shaft's face
SHAFT_Z = 8.0 + SV_B / 2
HORN = 13.0                 # the shaft to the horn's hole that takes the pin
HORN_X0, HORN_X1 = 104.5, 107.0
FORK_X = (109.5, 112.3)      # the rack's fork: 0.5 in front of the horn's own screw
PIN_D = 3.0                 # M2 screw with a 2 x 3 mm brass sleeve

# ---- steering linkage (scratch search 2026-12-27: both wheels 60 deg together, 30 deg off dead centre) ----
ARM_R = 10.0                # kingpin to the tie rod's ball, on the knuckle
ARM_OUT = 11.0              # deg: the arm's tip points this far outward
RACK_X = WB - 11.4          # the rack's two balls: their cups pass in front of the fork
RACK_Y = 6.0
BALL_H = 3.0                # a ball's centre over the face its stud screws into. MEASURE when the balls are bought
CUP_D, CUP_H = 5.5, 5.0     # the plastic cup over a ball. MEASURE
TRAVEL = 9.0                # rack, each way, for 60 deg

# ---- front axle ----
CASTER = 5.0
PIN = 3.0                   # kingpin: 3 x 20 steel dowel
KP_LO, KP_HI = 7.3, 27.4    # its ends, along the tilted axis (z)
ARM_LO_TOP, ARM_HI_BOT = 10.6, 24.6
KN_H = 8.4                  # the knuckle on the pin; leaves 5.6: 1.7 below (droop), 3.9 above (spring, bump)
BUMP, DROOP = 2.5, 1.2
NOSE = 13.5                 # half width where the front wheels swing
X_NOSE = 140.0
PILLAR_X0 = 124.5
UP_T = 4.0

# ---- bearings ----
FB_OD, FB_ID, FB_W = 7.0, 3.0, 3.0   # 683ZZ 3 x 7 x 3, two in each front wheel, on an M3 x 10
RB_OD, RB_ID, RB_W = 9.0, 4.0, 4.0   # 684ZZ 4 x 9 x 4, in the pod
PRESS = 0.12                          # on the diameter

# ---- rear drive ----
MOD, PINION, SPUR = 0.5, 12, 48
CD = MOD * (PINION + SPUR) / 2        # 15.0; the can (12.1) clears the 4 mm axle by 0.9
SPUR_OD, SPUR_Y, SPUR_W = MOD * (SPUR + 2), 16.5, 5.0
MOT_D, MOT_L = 24.2, 27.0             # MEASURE (260, round can as P22 had it)
MOT_HOLES, MOT_BOSS = 16.0, 6.5       # MEASURE
MOT_Z = 23.6
MOT_X = -math.sqrt(CD ** 2 - (MOT_Z - AXLE_Z) ** 2)  # behind the axle
MOT_Y1 = 9.5                          # its mounting face; the shaft points +y
POD_W, POD_WALL = 54.0, 4.5
POD_X0, POD_X1 = -29.0, 14.0

# ---- levels: the front module and the flex plate hang under the deck, so every part is flat on the bed ----
Z_FRONT = 5.0                         # the front module's floor: 5 .. 8
Z_DECK = 8.0                          # deck and pod floor: 8 .. 11
T_DECK, T_FLEX = 3.0, 1.6
DECK_X0, DECK_X1, DECK_HW = 17.5, 72.0, 33.0
FRONT_X0 = 54.0                       # the front module reaches this far back under the deck
FRONT_HW = 22.5
LAP = [(59.0, -13.0), (59.0, 13.0), (68.0, -13.0), (68.0, 13.0)]
FLEX_POD = [(-4.0, -7.5), (-4.0, 7.5), (10.0, -7.5), (10.0, 7.5)]
FLEX_DECK = [(23.0, -9.0), (23.0, 9.0), (31.0, -9.0), (31.0, 9.0)]

# ---- battery, across (MEASURE: the X2201's 2S 500 mAh; the bay is P22's) ----
BAT_X0, BAT_X1, BAT_HW, BAT_H = 20.0, 51.5, 31.0, 18.0

# ---- board: hardware/x2201-mainboard-v4/gen_pcb.py M2_HOLE, POST_HOLE (X from its left edge, Y from its front edge) ----
BOARD = 40.0
BOARD_X1 = 96.0                       # its front edge
M2_HOLE, POST_HOLE = (22.28, 29.71), (28.71, 7.68)
RESTS = [(3.0, 28.0), (36.5, 20.5)]   # bare spots on V4's back, so the board can't rock on its one screw
TRAY_Z, TRAY_T, STAND = 24.0, 2.5, 4.0  # V4's back carries C28, 3.1 high
TRAY_REAR = [(58.0, -27.0), (58.0, 27.0)]
SV_POST_X = (84.5, SV_X1 - SV_E - SV_EAR_T)
TRAY_FRONT = [(88.0, -17.6), (88.0, 17.6)]


# ==== 2. helpers ======================================================================

def cyl_x(x0, x1, y, z, r):
    return Manifold.cylinder(x1 - x0, r, r).rotate([0, 90, 0]).translate([x0, y, z])


def cyl_y(x, y0, y1, z, r):
    y0, y1 = sorted((y0, y1))
    return Manifold.cylinder(y1 - y0, r, r).rotate([-90, 0, 0]).translate([x, y0, z])


def plate(points, z0, t, r=2.0):
    """A flat plate from an outline, its corners rounded inside and out."""
    cs = CrossSection([points])
    if cs.area() < 0 or cs.is_empty():
        cs = CrossSection([points[::-1]])
    return Manifold.extrude(cs.offset(-r, JoinType.Round).offset(2 * r, JoinType.Round).offset(-r, JoinType.Round), t).translate([0, 0, z0])


def sym(pts):
    """The +y half of an outline, front to back or back to front -> the whole."""
    return pts + [(x, -y) for x, y in reversed(pts)]


def csk(x, y, z0, z1):
    """An M2.5 countersunk screw's hole, the head flush with z0."""
    return cyl(x, y, z0 - 0.5, z1 + 0.5, M25_CLEAR / 2) + cyl(x, y, z0 - 0.01, z0 + 1.4, M25_HEAD / 2, M25_CLEAR / 2)


def board_xy(p):
    return BOARD_X1 - p[1], BOARD / 2 - p[0]


def mirror(m):
    return m.mirror([0, 1, 0])


def on_kingpin(m, side=1, steer=0.0, lift=0.0):
    """A part drawn round the kingpin (origin: the pin at the axle's height, z along the pin, y out, left wheel) -> the car.
    steer in deg, + = the front of the wheel turns to the car's left. lift: along the pin."""
    if side < 0:
        m = mirror(m)
    return m.rotate([0, 0, steer]).translate([0, 0, lift]).rotate([0, -CASTER, 0]).translate([WB, side * KP_Y, AXLE_Z])


# ==== 3. steering linkage =============================================================

ROD = math.hypot(-ARM_R * math.cos(math.radians(ARM_OUT)) - (RACK_X - WB), KP_Y + ARM_R * math.sin(math.radians(ARM_OUT)) - RACK_Y)


def link_angle(t):
    """The left wheel's steer (deg, + = left) with the rack t to the left, and the rod's angle off dead centre."""
    px, py, base = RACK_X - WB, RACK_Y + t - KP_Y, math.pi - math.radians(ARM_OUT)
    d = math.hypot(px, py)
    a = (ARM_R ** 2 - ROD ** 2 + d * d) / (2 * d)
    h = math.sqrt(max(ARM_R ** 2 - a * a, 0.0))
    ux, uy = px / d, py / d
    best = None
    for s in (-1, 1):
        x, y = a * ux - s * h * uy, a * uy + s * h * ux
        turn = (math.atan2(y, x) - base + math.pi) % (2 * math.pi) - math.pi
        cross = abs((x - px) * y - (y - py) * x) / (ROD * ARM_R)
        if best is None or abs(turn + t / ARM_R) < abs(best[0] + t / ARM_R):
            best = (turn, math.degrees(math.asin(min(1.0, cross))))
    return math.degrees(best[0]), best[1]


def steer(t):
    """(left wheel, right wheel) in deg, + = left, with the rack t to the left."""
    return link_angle(t)[0], -link_angle(-t)[0]


# ==== 4. printed parts ================================================================

def front_module():
    """Servo mounts, the rack's rail, the lower arms and the pillar, in one piece on a flat floor."""
    zf, z1 = Z_FRONT, Z_FRONT + 3.0
    m = plate(sym([(FRONT_X0, FRONT_HW), (98.0, FRONT_HW), (106.5, NOSE), (X_NOSE, NOSE)]), zf, 3.0)
    m -= rbox(76.0, -9.0, zf - 1, 22.0, 18.0, 5.0, 3.0)                      # under the servo: weight, and air
    # servo mounts: the servo drops in from above, its ears in front of the posts, screws from the front
    for s in (-1, 1):
        y0, y1 = sorted((s * (SV_A / 2 + 0.3), s * 21.5))
        m += box(SV_POST_X[0], y0, z1 - 0.1, SV_POST_X[1], y1, TRAY_Z)
        m -= cyl_x(SV_POST_X[1] - 7.0, SV_POST_X[1] + 1, s * SV_D / 2, SHAFT_Z, M2_PILOT / 2)
    for x, y in TRAY_FRONT:
        m -= cyl(x, y, TRAY_Z - 6.5, TRAY_Z + 1, M2_PILOT / 2)
    # the rack's rail: a dovetail across the car
    m += rail(0.0)
    # pillar and lower arms (flat on the bed)
    m += box(PILLAR_X0, -NOSE, z1 - 0.1, X_NOSE, NOSE, ARM_HI_BOT)
    x_lo = WB + (AXLE_Z - 9.0) * math.tan(math.radians(CASTER))
    for s in (-1, 1):
        y0, y1 = sorted((s * (NOSE - 1), s * KP_Y))
        m += box(x_lo - 4.0, y0, zf, x_lo + 4.0, y1, ARM_LO_TOP) + cyl(x_lo, s * KP_Y, zf, ARM_LO_TOP, 4.4)
        m -= on_kingpin(cyl(0, 0, KP_LO - AXLE_Z, 5.0, (PIN + 0.05) / 2), s)
    for x in (128.0, 136.0):                                                  # the upper arms' screws
        for y in (-8.5, 8.5):
            m -= cyl(x, y, ARM_HI_BOT - 9, ARM_HI_BOT + 1, M25_PILOT / 2)
    m -= cyl_x(PILLAR_X0 - 1, X_NOSE - 9, 0, 17.0, 5.0)                       # weight; blind towards the bumper
    for y in (-8.0, 8.0):                                                     # the bumper's screws
        m -= cyl_x(X_NOSE - 8.5, X_NOSE + 1, y, 12.0, M25_PILOT / 2)
    for x, y in LAP:
        m -= csk(x, y, zf, z1)
    return m


RAIL = (119.2, 1.2, 2.2, 3.0)  # x of its middle, half width at the foot and at the top, height


def rail(grow, length=2 * NOSE):
    x, a, b, h = RAIL
    z = Z_FRONT + 3.0
    pts = [(x - a - grow, z - 0.05), (x + a + grow, z - 0.05), (x + b + grow, z + h + grow), (x - b - grow, z + h + grow)]
    return extrude_xz(pts, -length / 2, length / 2)


RACK_TOP = AXLE_Z - 1.2 + BALL_H - 0.9 - BALL_H  # the balls level with the knuckles' balls (0.9: the caster tips the arms down)


def slide_rack():
    """Runs on the rail; the horn's pin works in the slot of its fork. Slides on from the side."""
    z0 = Z_FRONT + 3.2
    x0, x1 = FORK_X
    m = box(x0, -NOSE, z0, 123.2, NOSE, RACK_TOP) - rail(0.17, 60)
    m += box(x0, SV_F - 6.5, z0, x1, SV_F + 6.5, 32.0)
    slot = (PIN_D + 0.15) / 2
    z_lo, z_hi = SHAFT_Z + HORN * math.cos(math.asin(TRAVEL / HORN)) - 0.7, SHAFT_Z + HORN + 0.5
    m -= box(x0 - 1, SV_F - slot, z_lo, x1 + 1, SV_F + slot, z_hi) + cyl_x(x0 - 1, x1 + 1, SV_F, z_lo, slot) + cyl_x(x0 - 1, x1 + 1, SV_F, z_hi, slot)
    for y in (-RACK_Y, RACK_Y):
        m -= cyl(RACK_X, y, z0 + 1.2, RACK_TOP + 1, M2_PILOT / 2)
    return m


def upper_arms():
    """One flat piece on the pillar: takes the kingpins' tops. Reprint it with another CASTER to change the caster."""
    x_hi = WB - (26.6 - AXLE_Z) * math.tan(math.radians(CASTER))
    m = rbox(PILLAR_X0, -NOSE, ARM_HI_BOT, X_NOSE - PILLAR_X0, 2 * NOSE, UP_T, 2.0)
    for s in (-1, 1):
        y0, y1 = sorted((s * (NOSE - 3), s * KP_Y))
        m += box(x_hi - 4.0, y0, ARM_HI_BOT, x_hi + 4.0, y1, ARM_HI_BOT + UP_T) + cyl(x_hi, s * KP_Y, ARM_HI_BOT, ARM_HI_BOT + UP_T, 4.4)
        m -= on_kingpin(cyl(0, 0, 4.0, KP_HI - AXLE_Z, (PIN + 0.15) / 2), s)
    for x in (128.0, 136.0):
        for y in (-8.5, 8.5):
            m -= cyl(x, y, ARM_HI_BOT - 1, ARM_HI_BOT + UP_T + 1, M25_CLEAR / 2)
    return m


def knuckle_local():
    """The left knuckle round its kingpin (see on_kingpin). The wheel's M3 x 10 goes into a nut trapped in the boss."""
    h = KN_H / 2
    m = cyl(0, 0, -h, h, 4.2) + box(-4.5, 0, -h, 4.5, GAP + 0.8, h)
    m += cyl_y(0, GAP + 0.7, GAP + 1.8, 0, 2.35)                              # touches the bearing's inner ring only
    a = math.radians(ARM_OUT)
    tip = (-ARM_R * math.cos(a), ARM_R * math.sin(a))
    m += (cyl(-1.5, 0, -h, -h + 3.0, 3.0) + cyl(tip[0], tip[1], -h, -h + 3.0, 2.6)).hull()
    m -= cyl(tip[0], tip[1], -h - 1, h + 1, M2_PILOT / 2)
    m -= cyl(0, 0, -h - 1, h + 1, (PIN + 0.2) / 2)
    m -= cyl_y(0, 2.0, GAP + 3, 0, M3_CLEAR / 2)
    m -= box(-2.85, 2.85, -3.2, 2.85, 5.35, h + 1)                            # the nut, dropped in from above
    return m


def front_wheel():
    """Left front wheel, in place. Two 683ZZ go in from outside; the lip inside holds the wheel on. The tread is the tyre."""
    y0, y1 = WHEEL_Y0, WHEEL_Y1
    r = TIRE_D / 2
    m = tread(y0, y1)
    y_lip = KP_Y + GAP + 1.0
    hub = cyl_y(0, y_lip, y1, 0, 6.2) - cyl_y(0, y_lip + 0.8, y1 + 1, 0, (FB_OD + PRESS) / 2) - cyl_y(0, y0 - 1, y1, 0, 2.9)
    m += spokes(y0, y1, r) - cyl_y(0, y0 - 1, y1 + 1, 0, 6.0)
    return (m + hub).translate([WB, 0, AXLE_Z])


def tread(y0, y1):
    r = TIRE_D / 2
    c = 0.8
    outer = cyl_y(0, y0 + c, y1 - c, 0, r)
    for a, b, r0, r1 in ((y0, y0 + c, r - c, r), (y1 - c, y1, r, r - c)):
        outer += Manifold.cylinder(b - a, r0, r1).rotate([-90, 0, 0]).translate([0, a, 0])
    return outer - cyl_y(0, y0 - 1, y1 + 1, 0, r - 2.4)


def spokes(y0, y1, r):
    m = Manifold()
    for k in range(5):
        m += box(-2.0, y1 - 5.0, 0, 2.0, y1, r - 1.5).rotate([0, 72 * k, 0])
    return m


def rear_wheel():
    """Left rear wheel, in place: a split collar inside it clamps the 4 mm axle with an M2.5 x 10 and a nut."""
    y0, y1 = WHEEL_Y0, WHEEL_Y1
    c0 = POD_W / 2 + 0.6
    m = tread(y0, y1) + spokes(y0, y1, TIRE_D / 2) + cyl_y(0, c0 + 0.4, y1, 0, 6.2) + cyl_y(0, c0, y1, 0, 3.0)
    m += box(-2.5, c0 + 0.4, 0, 2.5 + 2.5, y0 + 3.0, 10.5)
    m -= cyl_y(0, c0 - 1, y1 + 1, 0, 2.05)
    m -= box(-0.5, c0 - 1, 0, 0.5, y0 + 3.5, 12.0)                            # the split
    zc, yc = 7.2, (c0 + 0.4 + y0) / 2 + 0.1
    m -= cyl_x(-6, 9, yc, zc, M25_CLEAR / 2)
    return m.translate([0, 0, AXLE_Z])


def deck():
    z0, z1 = Z_DECK, Z_DECK + T_DECK
    m = plate(sym([(DECK_X0, DECK_HW), (DECK_X1, DECK_HW)]), z0, T_DECK)
    m += box(DECK_X0, -26, z1 - 0.1, BAT_X0, 26, z1 + 6) + box(BAT_X1, -22, z1 - 0.1, BAT_X1 + 2.5, 22, z1 + 6)
    m += box(DECK_X0, BAT_HW, z1 - 0.1, BAT_X1 + 2.5, DECK_HW, z1 + 9)        # the battery's left stop; it slides in from the right
    for x, y in TRAY_REAR:
        m += cyl(x, y, z1 - 0.1, TRAY_Z, 3.6) - cyl(x, y, TRAY_Z - 8, TRAY_Z + 1, M25_PILOT / 2)
    for x, y in LAP:                                                          # threads for the front module's screws
        m += cyl(x, y, z1 - 0.1, z1 + 3.5, 3.2)
        m -= cyl(x, y, z0 - 1, z1 + 4, M25_PILOT / 2)
    for x, y in FLEX_DECK:
        m -= cyl(x, y, z0 - 1, z1 + 1, M25_PILOT / 2)
    for x in (38.0, 45.0):                                                    # battery strap
        for y in (-24.0, 24.0):
            m -= rbox(x, y - 7, z0 - 1, 2.6, 14, 6, 1.0)
    m -= rbox(36.5, -14, z0 - 1, 12, 28, 6, 3.0)
    return m


def flex_plate():
    """Joins the pod to the deck and is the rear spring. 100 % infill, flat; print spares."""
    z0 = Z_DECK - T_FLEX
    cs = (CrossSection.square([21, 22]).translate([-8, -11]) + CrossSection.square([14, 12]).translate([10, -6])
          + CrossSection.square([15, 25]).translate([19.5, -12.5])).offset(2.4, JoinType.Round).offset(-2.4, JoinType.Round)
    m = Manifold.extrude(cs, T_FLEX).translate([0, 0, z0])
    for x, y in FLEX_POD + FLEX_DECK:
        m -= csk(x, y, z0, z0 + T_FLEX)
    return m


def rear_pod():
    """Axle bearings, the motor on a slotted plate behind the axle, the ballast box, the bumper's screws. No supports."""
    z0, zf = Z_DECK, Z_DECK + 2.8
    w, wi = POD_W / 2, POD_W / 2 - POD_WALL
    m = rbox(POD_X0, -w, z0, POD_X1 - POD_X0, POD_W, 2.8, 2.0)
    for s in (-1, 1):                                                         # bearing walls
        y0, y1 = sorted((s * wi, s * w))
        m += extrude_xz([(POD_X0, z0), (POD_X1, z0), (POD_X1, z0 + 6), (6.5, 24.5), (-6.5, 24.5), (POD_X0, 24.5)], y0, y1)
        m -= cyl_y(0, s * (w - RB_W - 0.1), s * (w + 1), AXLE_Z, (RB_OD + PRESS) / 2)
        m -= cyl_y(0, s * (wi - 1), s * (w + 1), AXLE_Z, 3.4)
    m += box(POD_X0, -w, z0, POD_X0 + 2.8, w, 24.5)                           # rear wall
    # motor plate, its rear edge tied into the rear wall
    pl = extrude_xz([(POD_X0, z0), (-2.8, z0), (-2.8, 30.0), (-6.0, 36.5), (-22.0, 36.5), (POD_X0, 26.0)], MOT_Y1, MOT_Y1 + 3.0)
    ux, uz = MOT_X / CD, (MOT_Z - AXLE_Z) / CD                                # along the mesh: slots, +-1
    def slot(ox, oz, r):
        a, b = [(MOT_X + ox + k * ux, MOT_Z + oz + k * uz) for k in (-1.0, 1.0)]
        return (cyl_y(a[0], MOT_Y1 - 1, MOT_Y1 + 4, a[1], r) + cyl_y(b[0], MOT_Y1 - 1, MOT_Y1 + 4, b[1], r)).hull()
    pl -= slot(0, 0, MOT_BOSS / 2)
    for s in (-1, 1):
        pl -= slot(-s * uz * MOT_HOLES / 2, s * ux * MOT_HOLES / 2, M25_CLEAR / 2)
    m += pl
    m -= box(-13.6, SPUR_Y - 3.6, z0 - 1, 13.6, SPUR_Y + 3.6, zf + 0.01)      # the spur gear hangs through the floor
    m -= rbox(-23.5, -18, z0 - 1, 13, 24, 6, 3)                               # under the motor
    for x, y in FLEX_POD:
        m += cyl(x, y, zf - 0.1, zf + 1.7, 3.0)
        m -= cyl(x, y, z0 - 1, zf + 2.2, M25_PILOT / 2)
    # ballast box: four 5 g stick-on weights, more if need be
    b = box(-44.0, -20, z0, POD_X0 + 0.1, 20, 19.0) - box(-42.0, -18.2, z0 + 1.6, POD_X0 - 0.2, 18.2, 20)
    for y in (-13.0, 13.0):
        b += box(-42.1, y - 3.5, z0, -37.0, y + 3.5, 17.0)
        b -= cyl_x(-45, -36.5, y, 13.0, M25_PILOT / 2)
    return m + b


def board_tray():
    """Over the servo: the board on the X2201's boss and post, plus two rests. Holes at the corners for a camera mount later."""
    z0, z1 = TRAY_Z, TRAY_Z + TRAY_T
    m = plate(sym([(54.0, 31.0), (68.0, 31.0), (78.0, 21.8), (94.0, 21.8)]), z0, TRAY_T, 2.5)
    m -= rbox(70.0, -1.0, z0 - 1, 15.0, 16.0, 5, 3.0)
    for x, y in TRAY_REAR:
        m -= cyl(x, y, z0 - 1, z1 + 1, M25_CLEAR / 2)
    for x, y in TRAY_FRONT:
        m -= cyl(x, y, z0 - 1, z1 + 1, M2_CLEAR / 2)
    x, y = board_xy(M2_HOLE)
    m += cyl(x, y, z1 - 0.1, z1 + STAND, 2.5)
    m -= cyl(x, y, z0 - 1, z1 + STAND + 1, M2_PILOT / 2)
    x, y = board_xy(POST_HOLE)
    m += cyl(x, y, z1 - 0.1, z1 + STAND, 2.5) + cyl(x, y, z1, z1 + STAND + 1.4, 1.7)
    for p in RESTS:
        x, y = board_xy(p)
        m += cyl(x, y, z1 - 0.1, z1 + STAND, 1.6)
    for y in (-28.0, 28.0):
        m -= cyl(66.0, y, z0 - 1, z1 + 1, M2_PILOT / 2)
    return m


def bumpers():
    """TPU. The front one stays narrow until it is past the turned wheels."""
    f = plate(sym([(X_NOSE, 11.5), (152.0, 11.5), (152.5, 40.0), (157.0, 40.0), (162.5, 26.0)]), 6.0, 11.0)
    f -= rbox(144.0, -7.0, 5, 6.0, 14.0, 13, 1.5)
    r = plate(sym([(-44.0, 18.0), (-47.0, 18.0), (-47.5, 40.0), (-51.0, 40.0), (-55.0, 28.0)]), 8.5, 10.0)
    for y in (-8.0, 8.0):
        f -= cyl_x(139, 164, y, 12.0, M25_CLEAR / 2) + cyl_x(145, 164, y, 12.0, 2.6)
    for y in (-13.0, 13.0):
        r -= cyl_x(-56, -43, y, 13.0, M25_CLEAR / 2) + cyl_x(-56, -47, y, 13.0, 2.6)
    return f, r


# ==== 5. bought parts, as blocks ======================================================

def servo():
    x0, x1 = SV_X1 - SV_C, SV_X1
    m = box(x0, -SV_A / 2, Z_FRONT + 3, x1, SV_A / 2, Z_FRONT + 3 + SV_B)
    e = SV_X1 - SV_E
    m += box(e - SV_EAR_T, -SV_D / 2 - 2.5, Z_FRONT + 3.5, e, SV_D / 2 + 2.5, Z_FRONT + 2.5 + SV_B)
    return m + cyl_x(x1, HORN_X0, SV_F, SHAFT_Z, 3.0)


def horn(t=0.0):
    a = math.asin(t / HORN)
    y, z = SV_F + t, SHAFT_Z + HORN * math.cos(a)
    m = (cyl_x(HORN_X0, HORN_X1, SV_F, SHAFT_Z, 4.0) + cyl_x(HORN_X0, HORN_X1, y, z, 2.6)).hull()
    return m + cyl_x(HORN_X1, HORN_X1 + 2.0, SV_F, SHAFT_Z, 2.4) + cyl_x(HORN_X1, FORK_X[1] + 0.5, y, z, PIN_D / 2)


def ball_rack(side, t):
    return RACK_X, side * RACK_Y + t, RACK_TOP + BALL_H


def ball_knuckle(side, t, lift=0.0):
    a = math.radians(ARM_OUT)
    p = Manifold.sphere(0.5, 12).translate([-ARM_R * math.cos(a), ARM_R * math.sin(a), -KN_H / 2 + 3.0 + BALL_H])
    b = on_kingpin(p, side, steer(t)[0 if side > 0 else 1], lift).bounding_box()
    return tuple((b[i] + b[i + 3]) / 2 for i in range(3))


def tie_rod(side, t, lift=0.0):
    a, b = ball_rack(side, t), ball_knuckle(side, t, lift)
    cup = lambda p: cyl(p[0], p[1], p[2] - CUP_H / 2, p[2] + CUP_H / 2, CUP_D / 2)
    s = lambda p: Manifold.sphere(1.6, 16).translate(p)
    return cup(a) + cup(b) + (s(a) + s(b)).hull()


def bought():
    b = {"servo": servo(), "horn": horn(0.0)}
    b["battery"] = box(BAT_X0 + 0.7, -30, Z_DECK + T_DECK, BAT_X1 - 0.8, 30, Z_DECK + T_DECK + 16)
    b["motor"] = cyl_y(MOT_X, MOT_Y1 - MOT_L, MOT_Y1, MOT_Z, MOT_D / 2)
    b["axle"] = cyl_y(0, -43, 43, AXLE_Z, 2.0)
    b["gears"] = cyl_y(0, SPUR_Y - SPUR_W / 2, SPUR_Y + SPUR_W / 2, AXLE_Z, SPUR_OD / 2) + cyl_y(
        MOT_X, SPUR_Y - SPUR_W / 2, SPUR_Y + SPUR_W / 2, MOT_Z, MOD * PINION / 2 - 0.6)
    zb = TRAY_Z + TRAY_T + STAND
    x0 = BOARD_X1 - BOARD
    pcb = box(x0, -20, zb, BOARD_X1, 20, zb + 1.6)
    for p, r in ((M2_HOLE, 1.2), (POST_HOLE, 1.8)):
        pcb -= cyl(*board_xy(p), zb - 1, zb + 3, r)
    c28 = board_xy((37.15, 12.5))
    b["board"] = pcb + box(x0 + 1, -1, zb + 1.6, x0 + 22, 19, zb + 5) + box(BOARD_X1 - 8, -4, zb + 1.6, BOARD_X1, 2, zb + 7) + box(
        c28[0] - 4, c28[1] - 2.2, zb - 3.1, c28[0] + 4, c28[1] + 2.2, zb)
    led = board_xy((22.25, 36.3))
    b["ir_led"] = cyl(led[0], led[1], zb + 1.6, zb + 8, 1.5)
    usb = board_xy((28.95, 0.0))
    b["usb_plug"] = box(BOARD_X1, usb[1] - 5.5, zb + 0.5, BOARD_X1 + 24, usb[1] + 5.5, zb + 7.5)
    b["pins"] = on_kingpin(cyl(0, 0, KP_LO + 0.05 - AXLE_Z, KP_HI - 0.05 - AXLE_Z, 1.5), 1) + on_kingpin(cyl(0, 0, KP_LO + 0.05 - AXLE_Z, KP_HI - 0.05 - AXLE_Z, 1.5), -1)
    return b


# ==== 6. checks =======================================================================

def overlap(a, b):
    return (a ^ b).volume()


def static_checks(P, B):
    """Every pair that must not touch. Screws' threads aren't drawn, so 0.05 mm3 is the limit throughout."""
    fw, rw = P["front_wheel"] + mirror(P["front_wheel"]), P["rear_wheel"] + mirror(P["rear_wheel"])
    printed = {k: P[k] for k in ("front_module", "slide_rack", "upper_arms", "deck", "flex_plate", "rear_pod", "board_tray", "bumper_f", "bumper_r")}
    printed["knuckles"] = on_kingpin(knuckle_local(), 1) + on_kingpin(knuckle_local(), -1)
    printed["front_wheels"], printed["rear_wheels"] = fw, rw
    rods = tie_rod(1, 0) + tie_rod(-1, 0)
    things = {**printed, **B, "tie_rods": rods}
    skip = {("gears", "axle"), ("axle", "gears"), ("motor", "gears"), ("gears", "motor"), ("servo", "horn"), ("board", "ir_led"), ("board", "usb_plug")}
    bad, names = [], list(things)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if (a, b) in skip or (b, a) in skip:
                continue
            v = overlap(things[a], things[b])
            if v > 0.05:
                bad.append((a, b, round(v, 2)))
    return bad


def steering_checks(P, B, step=0.5):
    """The whole linkage through its travel, at rest, in bump and in droop: the first touch each way."""
    fixed = {k: P[k] for k in ("front_module", "upper_arms", "deck", "board_tray", "bumper_f")}
    fixed["servo"], fixed["battery"] = B["servo"], B["battery"]
    kn, wh = knuckle_local(), P["front_wheel"].translate([-WB, -KP_Y, -AXLE_Z])
    rows, touch = [], []
    n = int(round(TRAVEL / step))
    for k in range(-n, n + 1):
        t = k * step
        ang = steer(t)
        rack, hn = P["slide_rack"].translate([0, t, 0]), horn(t)
        rows.append((t, ang[0], ang[1], min(link_angle(t)[1], link_angle(-t)[1])))
        for lift in (0.0, BUMP, -DROOP):
            moving = {"rack": rack, "horn": hn}
            for s, name in ((1, "L"), (-1, "R")):
                a = ang[0 if s > 0 else 1]
                moving["knuckle" + name], moving["wheel" + name] = on_kingpin(kn, s, a, lift), on_kingpin(wh, s, a, lift)
                moving["rod" + name] = tie_rod(s, t, lift)
            names = list(moving)
            for i, m in enumerate(names):
                for f in fixed:
                    v = overlap(moving[m], fixed[f])
                    if v > 0.05:
                        touch.append((t, lift, m, f, round(v, 1)))
                for q in names[i + 1:]:
                    if {m[:3], q[:3]} == {"rod", "rac"} or {m[:3], q[:3]} == {"rod", "knu"} or m[-1] == q[-1] and {m[:3], q[:3]} == {"knu", "whe"}:
                        continue
                    v = overlap(moving[m], moving[q])
                    if v > 0.05:
                        touch.append((t, lift, m, q, round(v, 1)))
    return rows, touch


# grams. Printed: volume x 1.27 (PETG) x how full it prints. Bought: my estimates until someone weighs them.
FULL = {"front_module": 0.8, "slide_rack": 1, "upper_arms": 0.95, "deck": 0.85, "flex_plate": 1, "rear_pod": 0.85, "board_tray": 0.9, "bumper_f": 0.6, "bumper_r": 0.6}
BOUGHT_G = [("motor", MOT_X, 28), ("axle, gears, bearings", 0, 14), ("battery", 35.8, 32), ("servo", 89, 17), ("board, receiver", 74, 16),
            ("video sender, fan", 36, 16), ("camera", 98, 3), ("front pins, rods, screws", 124, 6), ("wires, screws", 40, 18)]


def weights(P, ballast=0.0):
    rows = []
    for k, f in FULL.items():
        rows.append((k, to_trimesh(P[k]).center_mass[0], P[k].volume() / 1000 * 1.27 * f))
    rows.append(("knuckles", WB, 2 * knuckle_local().volume() / 1000 * 1.27))
    rows.append(("front wheels", WB, 2 * P["front_wheel"].volume() / 1000 * 1.24))
    rows.append(("rear wheels", 0, 2 * P["rear_wheel"].volume() / 1000 * 1.24))
    rows += BOUGHT_G
    if ballast:
        rows.append(("ballast", -36, ballast))
    M = sum(r[2] for r in rows)
    x = sum(r[1] * r[2] for r in rows) / M
    return rows, M, 1 - x / WB


# ==== 7. output =======================================================================

def bed(m):
    b = m.bounding_box()
    return m.translate([-b[0], -b[1], -b[2]])


def parts():
    f, r = bumpers()
    return {"front_module": front_module(), "slide_rack": slide_rack(), "upper_arms": upper_arms(), "front_wheel": front_wheel(),
            "rear_wheel": rear_wheel(), "deck": deck(), "flex_plate": flex_plate(), "rear_pod": rear_pod(), "board_tray": board_tray(),
            "bumper_f": f, "bumper_r": r}


def stls(P):
    """How each part lies on the bed."""
    kn = knuckle_local()
    wheel = lambda m: m.rotate([-90, 0, 0])  # the outer face down
    out = {"front_module": P["front_module"], "slide_rack": P["slide_rack"], "upper_arms": P["upper_arms"],
           "knuckles": bed(kn) + bed(mirror(kn)).translate([22, 0, 0]), "front_wheel_x2": wheel(P["front_wheel"]),
           "rear_wheel_x2": wheel(P["rear_wheel"]), "deck": P["deck"], "flex_plate": P["flex_plate"], "rear_pod": P["rear_pod"],
           "board_tray": P["board_tray"], "bumper_front_tpu": P["bumper_f"], "bumper_rear_tpu": P["bumper_r"]}
    for k, m in out.items():
        m = bed(m)
        b = m.bounding_box()
        to_trimesh(m).export(os.path.join(OUT, f"d22_{k}.stl"))
        print(f"  d22_{k + '.stl':26s} {b[3]:6.1f} x {b[4]:5.1f} x {b[5]:5.1f}  {m.volume() / 1000:5.1f} cm3  {len(m.decompose())} piece(s)")


DARK, BLUE, GREEN, RED, ORANGE = (0.27, 0.30, 0.36), (0.30, 0.47, 0.68), (0.32, 0.62, 0.47), (0.86, 0.34, 0.26), (0.93, 0.60, 0.18)
TYRE, STEEL, BATT, PCB, GREY = (0.14, 0.14, 0.15), (0.72, 0.74, 0.78), (0.20, 0.48, 0.85), (0.12, 0.55, 0.28), (0.45, 0.46, 0.50)


def scene(P, B, t=0.0, front_only=False):
    kn, wh = knuckle_local(), P["front_wheel"].translate([-WB, -KP_Y, -AXLE_Z])
    s = [(P["front_module"], GREEN), (P["slide_rack"].translate([0, t, 0]), ORANGE), (P["upper_arms"], BLUE), (B["servo"], GREY), (horn(t), STEEL), (B["pins"], STEEL)]
    for side in (1, -1):
        a = steer(t)[0 if side > 0 else 1]
        s += [(on_kingpin(kn, side, a), RED), (on_kingpin(wh, side, a), TYRE), (tie_rod(side, t), STEEL)]
    if not front_only:
        s += [(P["deck"], DARK), (P["flex_plate"], ORANGE), (P["rear_pod"], BLUE), (P["board_tray"], GREY), (P["bumper_f"], TYRE), (P["bumper_r"], TYRE),
              (P["rear_wheel"] + mirror(P["rear_wheel"]), TYRE), (B["battery"], BATT), (B["motor"], STEEL), (B["axle"] + B["gears"], STEEL), (B["board"], PCB), (B["ir_led"], RED)]
    return s


def chinese():
    import matplotlib

    matplotlib.use("Agg")
    matplotlib.rcParams["font.family"] = ["PingFang SC", "Hiragino Sans GB", "Arial Unicode MS", "sans-serif"]
    matplotlib.rcParams["axes.unicode_minus"] = False
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)


def labels(P, B):
    """The whole car from above-left with its parts named."""
    import matplotlib.pyplot as plt
    import numpy as np

    parts_, elev, azim, size = scene(P, B), 38, 60, (1500, 950)
    e, a = np.radians(elev), np.radians(azim)
    view = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
    right = np.cross([0, 0, 1], view)
    right /= np.linalg.norm(right)
    up = np.cross(view, right)
    pts = np.vstack([to_trimesh(m).vertices for m, _ in parts_])
    u, v = pts @ right, pts @ up
    k = 0.9 * min(size[0] / np.ptp(u), size[1] / np.ptp(v))                  # as cad.render frames it
    at = lambda p: (np.dot(p, right) * k - (u.max() + u.min()) / 2 * k + size[0] / 2, size[1] / 2 - (np.dot(p, up) - (v.max() + v.min()) / 2) * k)
    zb = TRAY_Z + TRAY_T + STAND
    tags = [("260 电机（在后轴后面）", (MOT_X, -6, MOT_Z + 12), (0.80, 0.05)), ("配重盒", (-36, 12, 19), (0.97, 0.20)), ("后轴座", (4, 25, 20), (0.97, 0.62)),
            ("电池，从右侧推入", (30, 5, 27), (0.60, 0.03)), ("主板", (75, 5, zb + 5), (0.40, 0.05)), ("主板座", (62, 29, 26), (0.80, 0.86)),
            ("底板", (68, 32, 10), (0.68, 0.93)), ("舵机（平放）", (100, 14, 20), (0.55, 0.97)), ("转向滑块", (111, 12, 30), (0.20, 0.09)), ("上摆臂", (132, -4, 28.6), (0.06, 0.12)),
            ("转向节", (126, -29, 20), (0.03, 0.27)), ("前桥座", (133, 13.5, 14), (0.28, 0.95)), ("前保险杠（TPU）", (157, 10, 17), (0.02, 0.90))]
    fig, ax = plt.subplots(figsize=(15, 9.5), dpi=100)
    ax.imshow(render(parts_, elev, azim, size))
    ax.set_axis_off()
    for text, p, (fx, fy) in tags:
        ha = "left" if fx < 0.1 else "right" if fx > 0.9 else "center"
        ax.annotate(text, at(p), (fx * size[0], fy * size[1]), fontsize=17, ha=ha, va="center", color="#111",
                    arrowprops=dict(arrowstyle="-|>", color="#c0392b", lw=1.6), bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#999"))
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "d22_labels.png"))


def measure_sheet():
    """Which six numbers of the servo to measure."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Rectangle

    fig, (l, r) = plt.subplots(1, 2, figsize=(15, 8), dpi=100)
    A, C, D, E, F, W = SV_A, SV_C, SV_D, SV_E, SV_F, SV_B

    def dim(ax, a, b, letter, at=None):
        ax.annotate("", a, b, arrowprops=dict(arrowstyle="<|-|>", color="#c0392b", lw=2, shrinkA=0, shrinkB=0))
        x, y = at or ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        ax.text(x, y, letter, color="white", fontsize=17, ha="center", va="center", bbox=dict(boxstyle="circle,pad=0.25", fc="#c0392b", ec="none"))

    def ext(ax, *pts):
        ax.plot(*zip(*pts), color="#c0392b", lw=0.8, ls="--")

    l.add_patch(Rectangle((-A / 2, 0), A, C, fc="#b9bdc6", ec="#333", lw=2))
    ears = C - E - SV_EAR_T
    for s in (-1, 1):
        l.add_patch(Rectangle((A / 2 if s > 0 else -A / 2 - 4.5, ears), 4.5, SV_EAR_T, fc="#8d93a0", ec="#333", lw=2))
        ext(l, (s * A / 2, 0), (s * A / 2, -6)), ext(l, (s * D / 2, ears), (s * D / 2, C + 14))
    l.add_patch(Rectangle((F - 2.4, C), 4.8, 3.5, fc="#e0b050", ec="#333", lw=2))
    dim(l, (-A / 2, -5), (A / 2, -5), "A")
    dim(l, (-A / 2 - 10, 0), (-A / 2 - 10, C), "C")
    dim(l, (-D / 2, C + 13), (D / 2, C + 13), "D")
    dim(l, (A / 2 + 8, ears + SV_EAR_T), (A / 2 + 8, C), "E", (A / 2 + 11.5, C - E / 2))
    dim(l, (-A / 2, C + 6.5), (F, C + 6.5), "F")
    ext(l, (-A / 2 - 11, 0), (-A / 2, 0)), ext(l, (-A / 2 - 11, C), (-A / 2, C)), ext(l, (-A / 2, C), (-A / 2, C + 7.5))
    ext(l, (F, C), (F, C + 7.5)), ext(l, (A / 2, C), (A / 2 + 9, C)), ext(l, (A / 2 + 4.5, ears + SV_EAR_T), (A / 2 + 9, ears + SV_EAR_T))
    l.set_title("侧面，输出轴朝上", fontsize=18)
    l.set_xlim(-32, 32), l.set_ylim(-9, 47)
    r.add_patch(Rectangle((-A / 2 - 4.5, -W / 2 + 0.8), A + 9, W - 1.6, fc="#8d93a0", ec="#333", lw=2))
    r.add_patch(Rectangle((-A / 2, -W / 2), A, W, fc="#b9bdc6", ec="#333", lw=2))
    for s in (-1, 1):
        r.add_patch(Circle((s * D / 2, 0), 1.1, fc="white", ec="#333"))
    r.add_patch(Rectangle((F - 2.6, -2.6), 5.2, HORN + 5.2, fc="#f0f0f0", ec="#333", lw=2, alpha=0.95))
    r.add_patch(Circle((F, 0), 2.4, fc="#e0b050", ec="#333"))
    r.add_patch(Circle((F, HORN), 1.0, fc="white", ec="#333"))
    dim(r, (-A / 2 - 9, -W / 2), (-A / 2 - 9, W / 2), "B", (-A / 2 - 12.5, 0))
    dim(r, (F + 16, 0), (F + 16, HORN), "G", (F + 19.5, HORN / 2))
    ext(r, (F, HORN), (F + 17, HORN)), ext(r, (F, 0), (F + 17, 0)), ext(r, (-A / 2, W / 2), (-A / 2 - 10, W / 2)), ext(r, (-A / 2, -W / 2), (-A / 2 - 10, -W / 2))
    r.set_title("从输出轴这一面看，白色的是摇臂", fontsize=18)
    r.set_xlim(-32, 32), r.set_ylim(-26, 30)
    fig.text(0.5, 0.03, "A 机身长（不含耳朵）      B 机身厚      C 机身高（不含输出轴）      D 两个耳朵孔的中心距\n"
             "E 耳朵上表面到机身顶面      F 输出轴中心到较远那一头      G 摇臂上的孔到轴心，选最接近 13 mm 的孔",
             fontsize=16, ha="center", va="bottom", linespacing=1.8)
    for ax in (l, r):
        ax.set_aspect("equal"), ax.set_axis_off()
    fig.tight_layout(rect=(0, 0.13, 1, 1))
    fig.savefig(os.path.join(OUT, "d22_measure.png"))


def main():
    P, B = parts(), bought()
    bad = static_checks(P, B)
    print("static:", "nothing touches" if not bad else "")
    for q in bad:
        print("  TOUCH", *q)
    rows, touch = steering_checks(P, B)
    print("steering (rack mm, left deg, right deg, deg off dead centre):")
    for r in rows[:: 3]:
        print("  %5.1f  %6.1f  %6.1f  %5.1f" % r)
    print("sweep:", "nothing touches, at rest, bump %.1f, droop %.1f" % (BUMP, DROOP) if not touch else "")
    seen = {}
    for t, lift, a, b, v in touch:
        seen.setdefault((a, b), []).append((abs(t), t, lift, v))
    for k, v in seen.items():
        print("  TOUCH", *k, "first at rack %.1f lift %.1f; worst %.1f mm3" % (min(v)[1], min(v)[2], max(q[3] for q in v)))
    for g in (0, 20):
        w, M, share = weights(P, g)
        print(f"weight {M:.0f} g with {g} g ballast, {share * 100:.0f} % on the rear axle")
    for n, x, g in weights(P)[0]:
        print(f"    {n:26s} x {x:6.1f}  {g:5.1f} g")
    if len(sys.argv) > 1 and sys.argv[1] == "check":
        return
    os.makedirs(OUT, exist_ok=True)
    stls(P)
    chinese()
    preview([("左前方", scene(P, B), 26, 38), ("右后方", scene(P, B), 28, -140), ("右侧", scene(P, B), 0, -90),
             ("正上方，转向打满", scene(P, B, TRAVEL), 89.9, -90)], os.path.join(OUT, "d22_assembly.png"))
    preview([("前桥，直行", scene(P, B, 0, True), 30, 35), ("向左打满（60°）", scene(P, B, -TRAVEL, True), 30, 35),
             ("从后面看", scene(P, B, 0, True), 24, 205), ("正上方，打满", scene(P, B, TRAVEL, True), 89.9, -90)], os.path.join(OUT, "d22_front.png"))
    labels(P, B)
    measure_sheet()


if __name__ == "__main__":
    main()
