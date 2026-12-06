"""RC-P22: 3D-printed 1:22 / 1:20 RWD pan-car chassis for rc-control.

Designed for indoor venue racing with steering-wheel FPV control:
  - 2WD straight rear axle (4 mm steel shaft, 684ZZ bearings, M0.5 12T/52T gears, 260 brushed motor)
  - Flexible PETG T-plate rear suspension (pitch + roll) with center pitch spring
  - Kingpin-coil independent front suspension (5 deg caster, built-in Ackermann, 17g lay-down servo)
  - Quick-swap transverse 2S 500-1000 mAh LiPo battery bay (slides out right side)
  - Rigid mid-deck for Stage 2 Core board (24x36) + Breakout board (up to 52x40, gyro aligned to chassis)
  - Open-air FPV roll cage for Walksnail Avatar Ascent Lite+ VTX + 2507 fan + 14x12 camera + top 940 nm IR LED
  - TPU 95A front/rear bumpers & side nerf bars for venue crash survival

Coordinate system (assembly space, mm):
  x  forward (0 = rear axle centreline, +WHEELBASE = front axle centreline)
  y  across (+y = car's LEFT, -y = car's RIGHT, symmetric about 0)
  z  up from the ground plane (z = 0; axle centrelines at z = TIRE_D / 2)

Printing (0.4 mm nozzle, 0.2 mm layers, all STLs exported flat in print orientation):
  p22_chassis_deck.stl    PETG / PLA+, 4 walls, 35% gyroid, flat on bed (no supports)
  p22_t_plate.stl         PETG, 100% infill (1.6 mm thick flex plate; print spares!)
  p22_rear_pod.stl        PETG, 4 walls, 40%, flat bottom down (minimal support under motor slot)
  p22_front_bulkhead.stl  PETG, 4 walls, 50%, flat bottom down
  p22_front_knuckle_l.stl PETG, 4 walls, 100% (ream kingpin bore with 3.0 mm bit)
  p22_front_knuckle_r.stl PETG, 4 walls, 100%
  p22_elec_deck.stl       PETG, 3 walls, 30%, flat on bed (supports Core + Breakout rigidly)
  p22_fpv_cage.stl        PETG, 3 walls, 25%, flat on bed (light supports under camera cradle)
  p22_bumpers_tpu.stl     TPU 95A, 3 walls, 20% (front bumper, rear bumper, L/R nerf bars)

Run:
  .venv/bin/python p22_chassis.py
Outputs:
  out/p22_*.stl
  out/p22_assembly_preview.png
  out/p22_parts_preview.png
"""

import math
import os

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold

from cad import OUT, box, cyl, extrude_xz, preview, rbox, rrect, to_trimesh

# ==============================================================================
# 1. PARAMETRIC DIMENSIONS (all in mm)
# ==============================================================================

# Overall vehicle geometry
WHEELBASE = 126.0          # rear axle (x=0) to front axle (x=126)
TRACK_REAR = 86.0          # centre-to-centre rear tires
TRACK_FRONT = 84.0         # centre-to-centre front tires
TIRE_D = 36.0              # 1:18 touring/rally tire OD (7 mm hex)
TIRE_W = 15.0              # tire width
AXLE_Z = TIRE_D / 2.0      # 18.0 mm
RIDE_H = 5.0               # main chassis ground clearance
DECK_T = 3.0               # main chassis deck thickness (z = 5.0 .. 8.0)

# Hardware & tolerances
FIT = 0.20                 # general clearance per side
USE_INSERTS = False        # True = M2.5 heat-set inserts (3.5 mm), False = self-tapping (2.2 mm)
M2_PILOT = 1.7
M2_CLEAR = 2.3
M25_PILOT = 3.5 if USE_INSERTS else 2.2
M25_CLEAR = 2.8
M3_CLEAR = 3.2

# Bearings: 684ZZ (4x9x4 mm)
BRG_OD = 9.0 + 0.15        # light press fit
BRG_ID = 4.0
BRG_W = 4.0
AXLE_D = 4.0

# 260 brushed motor & M0.5 drivetrain (12T pinion + 52T spur -> 16.0 mm centre distance)
MOT_D = 24.2               # motor can OD
MOT_L = 27.0               # motor body length
MOT_BOSS_D = 6.5           # front locating boss clearance
MOT_HOLE_PITCH = 16.0      # M2.5 mounting hole spacing
GEAR_MOD = 0.5
PINION_T = 12
SPUR_T = 52
GEAR_CD = GEAR_MOD * (PINION_T + SPUR_T) / 2.0  # 16.0 mm
SPUR_OD = GEAR_MOD * (SPUR_T + 2)               # 27.0 mm
SPUR_W = 5.0
MOT_Z = 22.0               # motor centreline Z
MOT_X = math.sqrt(GEAR_CD ** 2 - (MOT_Z - AXLE_Z) ** 2)  # 15.49 mm ahead of rear axle
MOT_MOUNT_Y = 12.5         # motor mounting face Y (shaft extends +y into spur at y=+16.5)
SPUR_Y = 16.5

# Rear motor pod
POD_W = 54.0               # outer width (y = -27 .. +27)
POD_WALL = 4.5             # side bulkhead thickness (holds 4 mm wide 684ZZ)
POD_FLOOR_T = 2.5          # z = 5.0 .. 7.5
POD_X0 = -14.0             # rear face of pod
POD_X1 = 30.0              # front face of pod (clears motor front 15.5 + 12.1 = 27.6)
POD_TOP_Z = 35.0           # bottom of top bridge (clears motor top 22.0 + 12.1 = 34.1)
POD_BRIDGE_T = 3.0         # top bridge z = 35.0 .. 38.0

# T-plate rear flex suspension
TPLATE_T = 1.6             # PETG flex thickness
TPLATE_NECK_W = 12.0       # waist width for pitch + roll flex
TPLATE_X0 = 6.0            # rear bar under pod
TPLATE_X1 = 50.0           # front tongue recessed into main deck
DECK_X0 = 34.0             # main deck rear edge (4 mm flex gap to pod front at x=30)
DECK_X1 = 138.0            # main deck front edge
DECK_W = 72.0              # mid-section width (y = -36 .. +36)
NOSE_W = 34.0              # front nose width (clears 35 deg steering lock)

# Battery bay (transverse 2S 500-1000 mAh LiPo, quick-swap from right side -y)
BAT_X0 = 44.0
BAT_X1 = 75.5              # 31.5 mm along X (fits 30 mm wide pack)
BAT_L = 62.0               # along Y (-31 .. +31, fits 55-60 mm long packs)
BAT_H = 18.0               # z = 8.0 .. 26.0 (fits 15-18 mm thick packs)

# 17g steering servo (lay-down, output shaft pointing UP)
SERVO_W = 28.5             # along Y
SERVO_L = 29.0             # along X (x = 81 .. 110)
SERVO_H = 13.5             # along Z (z = 8.0 .. 21.5)
SERVO_EAR_PITCH = 32.5     # mounting ears along Y
SERVO_X0 = 81.0
SERVO_SPLINE_X = 103.0

# Electronics mid-deck (rigidly bolted to main chassis, above battery & servo)
ELEC_Z0 = 27.5             # bottom of electronics deck (1.5 mm clearance over 18 mm battery)
ELEC_T = 2.5               # top at z = 30.0
ELEC_X0 = 37.5
ELEC_X1 = 95.0
ELEC_W = 68.0              # y = -34 .. +34 (bolted to side standoffs at y = +-32.5)
# Breakout board (supports x2201-breakout 52x40 mm or smaller dedicated breakout)
BRK_W = 52.0               # along Y
BRK_L = 40.0               # along X (x = 48 .. 88)
CORE_W = 24.0
CORE_L = 36.0

# Front kingpin-coil suspension
KINGPIN_D = 3.15           # 3.0 mm dowel / M3 shoulder screw
CASTER_DEG = 5.0           # backward tilt at top for straight-line stability
KP_Y = 27.5                # kingpin Y distance from centreline (27.5+4.8=32.3 < tire inner 34.5)
KP_Z0 = 9.0                # lower clevis Z
KP_Z1 = 26.0               # upper clevis Z
CLEVIS_T = 3.0

# FPV Roll Cage (Walksnail Avatar Ascent Lite+ VTX + 2507 fan + 14x12 camera)
VTX_W = 23.5
VTX_H = 8.0
FAN_W = 25.0
FAN_T = 7.0
FAN_HOLE_PITCH = 20.0
CAM_W = 14.0
CAM_H = 12.0
CAM_L = 12.0
VTX_Z0 = 46.5              # clears Core board top (~43.7 mm) with 1.3 mm under VTX lips
VTX_X = 68.0               # centre X of VTX + fan stack
CAM_X = 102.0              # camera pivot X (above servo, clear forward view)
CAM_Z = 42.0               # driver's-eye optical axis Z
CAGE_TOP_Z = 64.0


# ==============================================================================
# 2. GEOMETRY HELPERS
# ==============================================================================

def ccw(pts):
    """Ensure 2D polygon points are in counter-clockwise winding order."""
    area2 = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    return list(pts) if area2 > 0 else list(reversed(pts))


def sbox(x0, y0, z0, x1, y1, z1):
    """Axis-aligned box that automatically orders min/max coordinates."""
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return box(x0, y0, z0, x1, y1, z1)


def cyl_x(x0, x1, y, z, r):
    """Cylinder along the X axis from x0 to x1 at (y, z)."""
    x0, x1 = sorted((x0, x1))
    return Manifold.cylinder(x1 - x0, r, r).rotate([0, 90, 0]).translate([x0, y, z])


def cyl_y(x, y0, y1, z, r):
    """Cylinder along the Y axis from y0 to y1 at (x, z)."""
    y0, y1 = sorted((y0, y1))
    return Manifold.cylinder(y1 - y0, r, r).rotate([-90, 0, 0]).translate([x, y0, z])


def slot_x(x0, x1, y, z0, z1, r):
    """Vertical slot (capsule) along X from x0 to x1."""
    return cyl(x0, y, z0, z1, r) + cyl(x1, y, z0, z1, r) + box(x0, y - r, z0, x1, y + r, z1)


def slot_xz_y(p0, p1, y0, y1, r):
    """Horizontal slot along Y between two (x, z) points (for motor mesh adjustment)."""
    (x0, z0), (x1, z1) = p0, p1
    dx, dz = x1 - x0, z1 - z0
    length = math.hypot(dx, dz)
    ang = math.degrees(math.atan2(dz, dx))
    c0 = cyl_y(0, y0, y1, 0, r)
    c1 = cyl_y(length, y0, y1, 0, r)
    bar = box(0, y0, -r, length, y1, r)
    return (c0 + c1 + bar).rotate([0, -ang, 0]).translate([x0, 0, z0])


# ==============================================================================
# 3. PRINTABLE PARTS
# ==============================================================================

def build_chassis_deck():
    """Main chassis deck: flat base, perimeter stiffening rails, battery stops,
    servo cradle, electronics standoffs, rear shock tower, and T-plate recess."""
    z0 = RIDE_H
    z1 = RIDE_H + DECK_T

    # 2D deck outline (symmetric in Y): wide mid-deck tapering to narrow front nose
    half_pts = [
        (DECK_X0, 0.0),
        (DECK_X0, DECK_W / 2.0),
        (96.0, DECK_W / 2.0),
        (106.0, NOSE_W / 2.0),
        (DECK_X1, NOSE_W / 2.0),
        (DECK_X1, 0.0),
    ]
    full_pts = (
        [(DECK_X0, -DECK_W / 2.0), (96.0, -DECK_W / 2.0), (106.0, -NOSE_W / 2.0), (DECK_X1, -NOSE_W / 2.0)]
        + list(reversed([(x, y) for x, y in half_pts[1:-1]]))
    )
    outline = CrossSection([full_pts]).offset(-2.0, JoinType.Round).offset(2.0, JoinType.Round)
    deck = Manifold.extrude(outline, DECK_T).translate([0, 0, z0])

    # Perimeter stiffening rails on mid-deck (z = 8 .. 12)
    rail_h = 4.0
    for s in (-1, 1):
        y_in = s * (DECK_W / 2.0 - 3.5)
        y_out = s * (DECK_W / 2.0)
        deck += box(DECK_X0 + 2.0, min(y_in, y_out), z1 - 0.1, 94.0, max(y_in, y_out), z1 + rail_h)

    # Front nose stiffening ribs
    for s in (-1, 1):
        deck += box(104.0, s * (NOSE_W / 2.0 - 2.5) - (1.25 if s > 0 else -1.25) * 0, z1 - 0.1,
                    136.0, s * (NOSE_W / 2.0), z1 + 2.5) if False else Manifold()
        y0, y1 = sorted((s * (NOSE_W / 2.0 - 2.5), s * (NOSE_W / 2.0)))
        deck += box(105.0, y0, z1 - 0.1, 116.0, y1, z1 + 3.0)

    # Battery bay retaining walls (front & rear low lips + left stop; right side open for quick swap!)
    bat_wall_h = 6.0
    # Rear battery stop (x = 41.5 .. 44.0)
    deck += box(BAT_X0 - 2.5, -26.0, z1 - 0.1, BAT_X0, 26.0, z1 + bat_wall_h)
    # Front battery stop (x = 75.5 .. 78.0)
    deck += box(BAT_X1, -26.0, z1 - 0.1, BAT_X1 + 2.5, 26.0, z1 + bat_wall_h)
    # Left battery end-stop (+y = +31.0 .. +33.0) so pack slides in from right (-y) and stops cleanly
    deck += box(BAT_X0 - 2.5, BAT_L / 2.0, z1 - 0.1, BAT_X1 + 2.5, BAT_L / 2.0 + 2.2, z1 + 10.0)

    # Velcro strap slots under battery bay (two 16x2.5 mm slots through deck)
    for sy in (-16.0, 16.0):
        deck -= box(BAT_X0 + 6.0, sy - 8.0, z0 - 1.0, BAT_X0 + 8.8, sy + 8.0, z1 + 1.0)
        deck -= box(BAT_X1 - 8.8, sy - 8.0, z0 - 1.0, BAT_X1 - 6.0, sy + 8.0, z1 + 1.0)

    # 17g Servo mounting blocks (ears at y = +-16.25, x = 86 .. 104, lay-down)
    for s in (-1, 1):
        y0, y1 = sorted((s * (SERVO_W / 2.0 + 0.2), s * (SERVO_W / 2.0 + 5.5)))
        deck += box(SERVO_X0 + 2.0, y0, z1 - 0.1, SERVO_X0 + 22.0, y1, z1 + SERVO_H)
        # M2 servo mounting pilot holes (horizontal or vertical - lay-down uses vertical screws through ears)
        deck -= cyl(SERVO_X0 + 12.0, s * (SERVO_EAR_PITCH / 2.0), z1 + 2.0, z1 + SERVO_H + 1.0, M2_PILOT / 2.0)

    # 4 rigid standoffs for electronics mid-deck (at x = 40, 92; y = +-32.5; strictly outside battery bay)
    standoff_coords = [(40.0, -32.5), (40.0, 32.5), (92.0, -32.5), (92.0, 32.5)]
    for sx, sy in standoff_coords:
        deck += cyl(sx, sy, z1 - 0.1, ELEC_Z0, 3.6)
        deck -= cyl(sx, sy, ELEC_Z0 - 7.0, ELEC_Z0 + 1.0, M25_PILOT / 2.0)

    # Rear pitch-spring tower (x = 35.5 .. 40.5, y = -8 .. +8, z = 8 .. 38)
    tower_pts = [
        (35.0, z1 - 0.1),
        (41.5, z1 - 0.1),
        (40.5, 38.5),
        (35.5, 38.5),
    ]
    deck += extrude_xz(tower_pts, -7.5, 7.5)
    # Gussets bracing tower to deck (staying behind rear battery wall at BAT_X0=44.0)
    for sy in (-7.5, 5.5):
        deck += extrude_xz([(35.0, z1), (43.5, z1), (40.5, 22.0), (35.5, 22.0)], sy, sy + 2.0)
    # Pitch shock / guide rod hole at z = 35.5
    deck -= cyl_x(34.0, 42.5, 0.0, 35.5, M3_CLEAR / 2.0)

    # Recessed pocket on underside for T-plate front tongue (flush bottom at z = 5.0!)
    deck -= box(DECK_X0 - 1.0, -14.5, z0 - 0.5, TPLATE_X1 + 0.5, 14.5, z0 + TPLATE_T + 0.1)
    # T-plate mounting holes (M2.5 through deck into nut or tapped boss)
    for sy in (-10.0, 10.0):
        deck -= cyl(43.0, sy, z0 - 1.0, z1 + 7.0, M25_CLEAR / 2.0)

    # Front bulkhead mounting holes (4x M2.5 at x = 119, 133; y = +-11.5)
    for fx in (119.0, 133.0):
        for fy in (-11.5, 11.5):
            deck -= cyl(fx, fy, z0 - 1.0, z1 + 1.0, M25_CLEAR / 2.0)

    # Side nerf bar mounting holes (3x M2.5 per side along outer rails)
    for nx in (48.0, 68.0, 88.0):
        for s in (-1, 1):
            deck -= cyl_y(nx, s * (DECK_W / 2.0 - 4.5), s * (DECK_W / 2.0 + 1.0), z0 + 4.5, M25_PILOT / 2.0)

    # Weight-reduction & cooling cutouts in non-critical deck zones
    deck -= rbox(46.0, -10.0, z0 - 1.0, 26.0, 20.0, DECK_T + 2.0, 3.0)

    return deck


def build_t_plate():
    """Flexible PETG T-plate connecting main chassis deck to rear motor pod."""
    z0 = RIDE_H
    # Crossbar under pod (x = 6 .. 20, y = -18 .. +18) + neck (x = 18 .. 38, w = 12) + front tongue (x = 36 .. 50, w = 28)
    rear_bar = CrossSection.square([14.0, 36.0]).translate([6.0, -18.0])
    neck = CrossSection.square([22.0, TPLATE_NECK_W]).translate([18.0, -TPLATE_NECK_W / 2.0])
    front_bar = CrossSection.square([14.0, 28.0]).translate([36.0, -14.0])
    # Round inner and outer corners for smooth flex stress distribution
    cs = (rear_bar + neck + front_bar).offset(2.5, JoinType.Round).offset(-2.5, JoinType.Round)
    tp = Manifold.extrude(cs, TPLATE_T).translate([0, 0, z0])

    # Rear pod mounting holes (x = 13, y = +-13)
    for sy in (-13.0, 13.0):
        tp -= cyl(13.0, sy, z0 - 1.0, z0 + TPLATE_T + 1.0, M25_CLEAR / 2.0)
    # Main deck mounting holes (x = 43, y = +-10)
    for sy in (-10.0, 10.0):
        tp -= cyl(43.0, sy, z0 - 1.0, z0 + TPLATE_T + 1.0, M25_CLEAR / 2.0)
    return tp


def build_rear_pod():
    """Rear motor pod: 684ZZ axle bearing bulkheads, slotted 260 motor mount,
    spur gear cutout, top bridge with pitch-spring anchor, and rear bumper bosses."""
    z0 = RIDE_H
    z_floor = z0 + POD_FLOOR_T
    y_out = POD_W / 2.0
    y_in = y_out - POD_WALL

    # Bottom plate (with recess underneath for T-plate crossbar so bottom is flush)
    pod = rbox(POD_X0, -y_out, z0, POD_X1 - POD_X0, POD_W, POD_FLOOR_T, 2.5)
    # Spur gear clearance window in floor (spur at x=0, y=16.5, OD=27, W=5)
    pod -= box(-15.0, SPUR_Y - 4.5, z0 - 1.0, 15.0, SPUR_Y + 4.5, z_floor + 1.0)
    # T-plate recess under pod floor
    pod -= box(5.5, -18.5, z0 - 0.5, 20.5, 18.5, z0 + TPLATE_T + 0.1)

    # Left & Right side bulkheads
    wall_profile = [
        (POD_X0, z0 + 0.5),
        (POD_X1, z0 + 0.5),
        (POD_X1, POD_TOP_Z + POD_BRIDGE_T),
        (-6.0, POD_TOP_Z + POD_BRIDGE_T),
        (POD_X0, 26.0),
    ]
    pod += extrude_xz(wall_profile, y_in, y_out)       # Left bulkhead (+y)
    pod += extrude_xz(wall_profile, -y_out, -y_in)     # Right bulkhead (-y)

    # Mid-left motor mounting plate (at y = MOT_MOUNT_Y - 3.0 .. MOT_MOUNT_Y)
    mot_plate_profile = [
        (2.0, z0 + 0.5),
        (POD_X1, z0 + 0.5),
        (POD_X1, POD_TOP_Z + POD_BRIDGE_T),
        (4.0, POD_TOP_Z + POD_BRIDGE_T),
    ]
    pod += extrude_xz(mot_plate_profile, MOT_MOUNT_Y - 3.0, MOT_MOUNT_Y)

    # Top bridge tying left bulkhead, motor plate, and right bulkhead together (z = 35 .. 38)
    pod += box(4.0, -y_out, POD_TOP_Z, POD_X1, y_out, POD_TOP_Z + POD_BRIDGE_T)
    # Pitch-spring clevis tab on front of top bridge (x = 26 .. 32, z = 33.5 .. 38)
    pod += box(POD_X1 - 4.0, -6.0, POD_TOP_Z - 1.5, POD_X1 + 2.0, 6.0, POD_TOP_Z + POD_BRIDGE_T)
    pod -= cyl_x(POD_X1 - 5.0, POD_X1 + 3.0, 0.0, 35.5, M3_CLEAR / 2.0)

    # Rear bearing pockets (684ZZ: OD 9.15, W 4.0) + axle pass-through bore (6.0 mm)
    for s in (-1, 1):
        # Outer bearing pocket (4.0 mm deep from outside face)
        y_b0, y_b1 = sorted((s * (y_out - BRG_W), s * (y_out + 1.0)))
        pod -= cyl_y(0.0, y_b0, y_b1, AXLE_Z, BRG_OD / 2.0)
        # Inner bearing shoulder / axle clearance bore
        y_c0, y_c1 = sorted((s * (y_in - 1.0), s * (y_out + 1.0)))
        pod -= cyl_y(0.0, y_c0, y_c1, AXLE_Z, 3.2)

    # Motor shaft & boss clearance slot in motor plate (adjustable +-1.5 mm along mesh vector)
    # Mesh vector from axle (0, 18) to motor (MOT_X, MOT_Z):
    ux, uz = MOT_X / GEAR_CD, (MOT_Z - AXLE_Z) / GEAR_CD
    tx, tz = -uz, ux  # perpendicular vector for the two M2.5 mounting holes (16 mm apart)
    p_lo = (MOT_X - 1.5 * ux, MOT_Z - 1.5 * uz)
    p_hi = (MOT_X + 1.5 * ux, MOT_Z + 1.5 * uz)
    pod -= slot_xz_y(p_lo, p_hi, MOT_MOUNT_Y - 4.0, MOT_MOUNT_Y + 1.0, MOT_BOSS_D / 2.0)
    for side in (-1, 1):
        ox, oz = side * (MOT_HOLE_PITCH / 2.0) * tx, side * (MOT_HOLE_PITCH / 2.0) * tz
        pod -= slot_xz_y((p_lo[0] + ox, p_lo[1] + oz), (p_hi[0] + ox, p_hi[1] + oz),
                         MOT_MOUNT_Y - 4.0, MOT_MOUNT_Y + 1.0, M25_CLEAR / 2.0)

    # Motor can clearance cutout in rear of motor plate (not needed, motor sits on -y side of plate)
    # T-plate M2.5 pilot holes into pod floor (and boss pads above floor)
    for sy in (-13.0, 13.0):
        if sy < 0:
            # Right side has clear space under motor can
            pod += cyl(13.0, sy, z_floor - 0.1, z_floor + 2.0, 3.5)
        pod -= cyl(13.0, sy, z0 - 1.0, z_floor + 2.5, M25_PILOT / 2.0)

    # Rear TPU bumper mounting holes (at x = POD_X0, y = +-18, z = 11.0)
    for sy in (-18.0, 18.0):
        pod += box(POD_X0, sy - 3.5, z0, POD_X0 + 5.0, sy + 3.5, 16.0)
        pod -= cyl_x(POD_X0 - 1.0, POD_X0 + 6.0, sy, 11.0, M25_PILOT / 2.0)

    return pod


def build_front_bulkhead():
    """Fixed front kingpin-coil suspension bulkhead: bolts to front nose of main deck,
    carries lower & upper clevises with 5 deg caster kingpin bores, plus front bumper mounts."""
    z_deck_top = RIDE_H + DECK_T  # 8.0
    x_ctr = WHEELBASE             # 126.0

    # Central mounting block sitting on main deck nose (x = 115 .. 137, y = -16.5 .. +16.5, z = 8 .. 29)
    bh = rbox(115.0, -16.5, z_deck_top, 22.0, 33.0, 21.0, 2.0)
    # Hollow out centre weight-saving tunnel (also gives room for steering tie rods!)
    bh -= box(114.0, -11.0, z_deck_top + 4.0, 138.0, 11.0, z_deck_top + 16.0)

    # Lower & upper suspension arms reaching out to kingpins at y = +-KP_Y
    # Account for 5 deg caster: top clevis shifted backward by dx = (KP_Z1 - KP_Z0) * tan(5 deg)
    caster_dx = (KP_Z1 - KP_Z0) * math.tan(math.radians(CASTER_DEG))  # ~1.49 mm
    x_lo = x_ctr + caster_dx / 2.0
    x_hi = x_ctr - caster_dx / 2.0

    for s in (-1, 1):
        y_a0, y_a1 = sorted((s * 14.0, s * (KP_Y + 2.5)))
        # Lower arm (z = KP_Z0 .. KP_Z0 + CLEVIS_T)
        bh += box(x_lo - 4.8, y_a0, KP_Z0, x_lo + 4.8, y_a1, KP_Z0 + CLEVIS_T)
        bh += cyl(x_lo, s * KP_Y, KP_Z0, KP_Z0 + CLEVIS_T, 4.8)
        # Upper arm (z = KP_Z1 .. KP_Z1 + CLEVIS_T)
        bh += box(x_hi - 4.8, y_a0, KP_Z1, x_hi + 4.8, y_a1, KP_Z1 + CLEVIS_T)
        bh += cyl(x_hi, s * KP_Y, KP_Z1, KP_Z1 + CLEVIS_T, 4.8)

        # Tilted kingpin bore (3.15 mm) passing through both clevises
        kp_mid_z = (KP_Z0 + KP_Z1 + CLEVIS_T) / 2.0
        kp_bore = Manifold.cylinder(28.0, KINGPIN_D / 2.0, KINGPIN_D / 2.0).translate([0, 0, -14.0])
        kp_bore = kp_bore.rotate([0, -CASTER_DEG, 0]).translate([x_ctr, s * KP_Y, kp_mid_z])
        bh -= kp_bore

    # 4x M2.5 mounting holes from underneath main deck (x = 119, 133; y = +-11.5)
    for fx in (119.0, 133.0):
        for fy in (-11.5, 11.5):
            bh -= cyl(fx, fy, z_deck_top - 1.0, z_deck_top + 7.5, M25_PILOT / 2.0)

    # Front TPU bumper mounting holes on front face (x = 137, y = +-12.0, z = 12.0)
    for fy in (-12.0, 12.0):
        bh -= cyl_x(130.0, 139.0, fy, 12.0, M25_PILOT / 2.0)

    return bh


def build_front_knuckle(side):
    """Steering knuckle (side = +1 for LEFT, -1 for RIGHT).
    Slides vertically on kingpin with coil spring, holds M4 stub axle and Ackermann steering arm."""
    x_ctr = WHEELBASE
    kp_h = 9.0                     # knuckle height along kingpin (leaves ~5 mm travel in 14 mm clevis span)
    z_mid = AXLE_Z                 # 18.0 mm

    # Kingpin barrel (tilted 5 deg caster to match bulkhead)
    barrel = Manifold.cylinder(kp_h, 4.8, 4.8).translate([0, 0, -kp_h / 2.0])
    barrel -= Manifold.cylinder(kp_h + 2.0, (KINGPIN_D + 0.1) / 2.0, (KINGPIN_D + 0.1) / 2.0).translate([0, 0, -(kp_h + 2.0) / 2.0])
    knuckle = barrel.rotate([0, -CASTER_DEG, 0]).translate([x_ctr, side * KP_Y, z_mid])

    # Stub axle boss (horizontal along Y, outward to |y| = 33.5)
    knuckle += cyl_y(x_ctr, side * KP_Y, side * 34.0, z_mid, 4.6)
    # M4 / 4 mm stub axle screw hole (passes through boss; use M4x16 screw + locknut)
    knuckle -= cyl_y(x_ctr, side * (KP_Y - 5.0), side * 36.0, z_mid, 2.15)

    # Ackermann steering arm extending rearward-inward to (x = 114.0, y = side * 24.0)
    arm_x = x_ctr - 12.0
    arm_y = side * (KP_Y - 3.5)
    p0 = (x_ctr - 1.5, side * KP_Y)
    p1 = (x_ctr + 2.5, side * KP_Y)
    p2 = (arm_x, arm_y)
    arm_cs = CrossSection([ccw([p0, p1, p2])]).offset(2.4, JoinType.Round)
    knuckle += Manifold.extrude(arm_cs, 3.5).translate([0, 0, z_mid - 1.75])
    # M2 tie-rod ball stud hole
    knuckle -= cyl(arm_x, arm_y, z_mid - 3.0, z_mid + 3.0, M2_PILOT / 2.0)

    return knuckle


def build_elec_deck():
    """Rigid mid-deck above battery & servo for Stage 2 Core + Breakout board.
    Bolts directly to the 4 main chassis standoffs so the gyro is rigidly coupled to the chassis."""
    z0 = ELEC_Z0
    z1 = z0 + ELEC_T

    deck = rbox(ELEC_X0, -ELEC_W / 2.0, z0, ELEC_X1 - ELEC_X0, ELEC_W, ELEC_T, 3.0)

    # 4 corner mounting holes matching main deck standoffs (x = 40, 92; y = +-32.5)
    for sx in (40.0, 92.0):
        for sy in (-32.5, 32.5):
            deck -= cyl(sx, sy, z0 - 1.0, z1 + 1.0, M25_CLEAR / 2.0)

    # 4 PCB standoffs (1.5 mm tall) supporting a 52x40 mm breakout board (or smaller custom breakout)
    # Centered at x = 68.0, y = 0.0 -> x = 48..88, y = -26..+26
    for px in (51.0, 85.0):
        for py in (-23.0, 23.0):
            deck += cyl(px, py, z1 - 0.1, z1 + 1.5, 2.5)
            deck -= cyl(px, py, z0 - 0.5, z1 + 2.0, M2_PILOT / 2.0)

    # Cable routing slots (rear for motor/battery leads, front for servo lead)
    deck -= rbox(42.5, -12.0, z0 - 1.0, 4.0, 24.0, ELEC_T + 2.0, 1.5)
    deck -= rbox(89.0, -10.0, z0 - 1.0, 4.0, 20.0, ELEC_T + 2.0, 1.5)

    # 4 mounting bosses on side edges for the FPV roll cage (x = 48, 88; y = +-31.0)
    for cx in (48.0, 88.0):
        for cy in (-31.0, 31.0):
            deck += cyl(cx, cy, z1 - 0.1, z1 + 2.0, 3.0)
            deck -= cyl(cx, cy, z0 - 0.5, z1 + 2.5, M2_PILOT / 2.0)

    return deck


def build_fpv_cage():
    """Open-air FPV roll cage & pod: holds Walksnail Avatar Ascent Lite+ VTX, 2507 fan,
    14x12 tilting camera, rear antenna mast, and unobstructed top 940 nm IR LED."""
    z_base = ELEC_Z0 + ELEC_T + 2.0  # 32.0 mm (sits on electronics deck cage bosses)

    # Side roll-cage hoops (left & right at y = +-31.0, leaning inward toward top at y = +-18.0)
    cage = Manifold()
    hoop_t = 3.5

    # Base rails at y = +-31.0, x = 44 .. 92
    for s in (-1, 1):
        y0, y1 = sorted((s * 28.0, s * 34.0))
        cage += box(44.0, y0, z_base, 92.0, y1, z_base + 2.5)
        for cx in (48.0, 88.0):
            cage -= cyl(cx, s * 31.0, z_base - 1.0, z_base + 3.5, M2_CLEAR / 2.0)

        # Rear A-pillar & front B-pillar rising to roof rails at y = +-16.5, z = CAGE_TOP_Z
        for (x_bot, x_top) in ((48.0, 51.5), (88.0, 88.0)):
            b0 = box(x_bot - 2.0, s * 31.0 - 2.0, z_base, x_bot + 2.0, s * 31.0 + 2.0, z_base + 2.5)
            b1 = box(x_top - 2.0, s * 16.5 - 2.0, CAGE_TOP_Z - 3.0, x_top + 2.0, s * 16.5 + 2.0, CAGE_TOP_Z)
            cage += (b0 + b1).hull()

        # Longitudinal roof rail (x = 49 .. 108 at y = +-16.5, sloping down slightly at nose)
        r0 = box(49.0, s * 16.5 - 2.0, CAGE_TOP_Z - 3.0, 90.0, s * 16.5 + 2.0, CAGE_TOP_Z)
        r1 = box(104.0, s * 12.0 - 2.0, CAM_Z + 6.0, 108.0, s * 12.0 + 2.0, CAM_Z + 9.0)
        cage += r0 + (box(86.0, s * 16.5 - 2.0, CAGE_TOP_Z - 3.0, 90.0, s * 16.5 + 2.0, CAGE_TOP_Z) + r1).hull()

    # Top crossbars (rear behind fan x = 49..54.5 with 940 nm IR LED hole, front over camera)
    cage += box(49.0, -18.5, CAGE_TOP_Z - 3.0, 54.5, 18.5, CAGE_TOP_Z)
    # 3.2 mm hole for 3 mm 940 nm IR LED pointing straight up on centreline!
    cage -= cyl(51.8, 0.0, CAGE_TOP_Z - 4.0, CAGE_TOP_Z + 1.0, 1.65)
    # Front brow crossbar over camera
    cage += box(103.0, -14.0, CAM_Z + 6.0, 108.0, 14.0, CAM_Z + 9.0)

    # Walksnail VTX cradle + 2507 fan deck (centred at x = VTX_X = 68.0, y = 0, z = VTX_Z0 = 46.5)
    vtx_half = VTX_W / 2.0 + FIT  # 11.95
    fan_half = FAN_W / 2.0 + FIT  # 12.70
    fan_z = VTX_Z0 + VTX_H + 2.0  # 56.5 (2 mm air gap over VTX, 7 mm fan sits 56.5..63.5)
    # Four corner posts strictly outside both VTX and 2507 fan footprints (x = VTX_X +- 14.5, y = +- 14.5)
    for sx in (-1, 1):
        for sy in (-1, 1):
            px = VTX_X + sx * (fan_half + 1.8)
            py = sy * (fan_half + 1.8)
            cage += box(px - 1.6, py - 1.6, VTX_Z0 - 1.5, px + 1.6, py + 1.6, CAGE_TOP_Z - 1.0)
            # Bottom retaining ledge under VTX corners (strictly below VTX_Z0 so zero interference)
            lx0, lx1 = sorted((px + sx * 1.6, VTX_X + sx * (vtx_half - 2.2)))
            ly0, ly1 = sorted((py + sy * 1.6, sy * (vtx_half - 2.2)))
            cage += box(lx0, ly0, VTX_Z0 - 1.5, lx1, ly1, VTX_Z0)
    # Tie VTX/fan posts into side roof rails outside the fan's X span (x = VTX_X +- 14.5)
    for sx in (-1, 1):
        px = VTX_X + sx * (fan_half + 1.8)
        cage += box(px - 1.6, -18.0, CAGE_TOP_Z - 3.5, px + 1.6, 18.0, CAGE_TOP_Z - 1.0)
    # Fan mounting plate with 22 mm centre airflow cutout & 4x M2 holes (20 mm pitch) strictly below fan_z
    cage += box(VTX_X - (fan_half + 1.8), -(fan_half + 1.8), fan_z - 1.5,
                VTX_X + (fan_half + 1.8), (fan_half + 1.8), fan_z)
    cage -= cyl(VTX_X, 0.0, fan_z - 2.5, fan_z + 1.0, 11.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cage -= cyl(VTX_X + sx * (FAN_HOLE_PITCH / 2.0), sy * (FAN_HOLE_PITCH / 2.0),
                        fan_z - 2.5, fan_z + 1.0, M2_PILOT / 2.0)

    # Camera cradle cheeks (at x = CAM_X = 102.0, z = CAM_Z = 42.0, inner width = CAM_W + 0.4 = 14.4)
    cam_in = CAM_W / 2.0 + 0.2
    for s in (-1, 1):
        y0, y1 = sorted((s * cam_in, s * (cam_in + 2.5)))
        cage += box(CAM_X - 6.0, y0, CAM_Z - 6.5, CAM_X + 6.0, y1, CAM_Z + 8.5)
        # Bridge cheek to front brow rail
        cage += box(CAM_X + 1.0, min(s * cam_in, s * 12.0), CAM_Z + 6.0, CAM_X + 6.0, max(s * cam_in, s * 12.0), CAM_Z + 9.0)
        # Diagonal front crash brace from base rail front (x=89..92, y=+-31, z=32) to camera cheek bottom
        br0 = box(89.0, s * 31.0 - 1.8, z_base, 92.0, s * 31.0 + 1.8, z_base + 2.5)
        br1 = box(CAM_X - 5.5, y0, CAM_Z - 6.5, CAM_X - 2.5, y1, CAM_Z - 3.5)
        cage += (br0 + br1).hull()
        # M2 camera pivot hole
        cage -= cyl_y(CAM_X, s * (cam_in - 1.0), s * (cam_in + 3.5), CAM_Z, M2_CLEAR / 2.0)

    # Rear antenna sleeve (C-clip for Walksnail 3.5 mm coax antenna at x = 51, y = +12, z = 52..62)
    cage += cyl(52.0, 12.0, 50.0, CAGE_TOP_Z, 3.0)
    cage -= cyl(52.0, 12.0, 49.0, CAGE_TOP_Z + 1.0, 1.85)
    cage -= box(48.0, 10.6, 49.0, 52.0, 13.4, CAGE_TOP_Z + 1.0)  # rear slit to snap antenna in

    return cage


def build_bumpers_tpu():
    """TPU 95A crash kit: front energy-absorbing bumper, rear bumper, and L/R side nerf bars."""
    # 1. Front bumper (x = 137 .. 159, y = -46 .. +46, z = 5.5 .. 15.5)
    fb_pts = ccw([
        (137.0, -18.0), (137.0, 18.0),
        (145.0, 46.0), (153.0, 46.0),
        (159.0, 32.0), (159.0, -32.0),
        (153.0, -46.0), (145.0, -46.0),
    ])
    fb_cs = CrossSection([fb_pts]).offset(-2.5, JoinType.Round).offset(2.5, JoinType.Round)
    fb = Manifold.extrude(fb_cs, 10.0).translate([0, 0, 5.5])
    # Crush-zone relief pockets inside front bumper so TPU compresses softly on impact
    for sy in (-26.0, 0.0, 26.0):
        fb -= rbox(144.0, sy - 9.0, 4.5, 9.0, 18.0, 12.0, 2.5)
    # Mounting holes matching front bulkhead (x = 137, y = +-12, z = 12)
    for fy in (-12.0, 12.0):
        fb -= cyl_x(136.0, 146.0, fy, 12.0, M25_CLEAR / 2.0)

    # 2. Rear bumper (x = -26 .. -14, y = -42 .. +42, z = 6.0 .. 15.0)
    rb_pts = ccw([
        (-14.0, -24.0), (-14.0, 24.0),
        (-20.0, 42.0), (-26.0, 36.0),
        (-26.0, -36.0), (-20.0, -42.0),
    ])
    rb_cs = CrossSection([rb_pts]).offset(-2.0, JoinType.Round).offset(2.0, JoinType.Round)
    rb = Manifold.extrude(rb_cs, 9.0).translate([0, 0, 6.0])
    rb -= rbox(-22.5, -14.0, 5.0, 5.0, 28.0, 11.0, 1.5)
    for sy in (-18.0, 18.0):
        rb -= cyl_x(-27.0, -13.0, sy, 11.0, M25_CLEAR / 2.0)

    # 3. Left & Right side nerf bars (x = 40 .. 94, |y| = 36 .. 48, z = 6 .. 13)
    nerfs = []
    for s in (-1, 1):
        nb_pts = ccw([
            (40.0, s * 36.0), (94.0, s * 36.0),
            (88.0, s * 48.0), (46.0, s * 48.0),
        ])
        nb_cs = CrossSection([nb_pts]).offset(-2.0, JoinType.Round).offset(2.0, JoinType.Round)
        nb = Manifold.extrude(nb_cs, 7.0).translate([0, 0, 6.0])
        # Crush cutout
        nb -= rbox(52.0, s * 42.0 - 2.5, 5.0, 30.0, 5.0, 9.0, 1.5)
        for nx in (48.0, 68.0, 88.0):
            nb -= cyl_y(nx, s * 35.0, s * 49.0, 9.5, M25_CLEAR / 2.0)
        nerfs.append(nb)

    return fb, rb, nerfs[0], nerfs[1]


# ==============================================================================
# 4. DUMMY HARDWARE STAND-INS (for visualization & automated clearance checks)
# ==============================================================================

def build_dummies():
    """Off-the-shelf hardware stand-ins: 4 tires, rear axle, gears, 260 motor,
    17g servo, 2S battery, Breakout + Core PCBs, Walksnail VTX + fan + camera."""
    items = {}

    # 4 Tires
    tires = Manifold()
    for x, trk in ((0.0, TRACK_REAR), (WHEELBASE, TRACK_FRONT)):
        for s in (-1, 1):
            y0 = s * trk / 2.0 - TIRE_W / 2.0
            tires += cyl_y(x, y0, y0 + TIRE_W, AXLE_Z, TIRE_D / 2.0)
    items["tires"] = tires

    # Rear axle + 52T spur + 12T pinion
    axle = cyl_y(0.0, -TRACK_REAR / 2.0 - 3.0, TRACK_REAR / 2.0 + 3.0, AXLE_Z, AXLE_D / 2.0)
    spur = cyl_y(0.0, SPUR_Y - SPUR_W / 2.0, SPUR_Y + SPUR_W / 2.0, AXLE_Z, SPUR_OD / 2.0)
    pinion = cyl_y(MOT_X, SPUR_Y - SPUR_W / 2.0, SPUR_Y + SPUR_W / 2.0, MOT_Z, GEAR_MOD * (PINION_T + 2) / 2.0)
    items["drivetrain"] = axle + spur + pinion

    # 260 Motor
    items["motor"] = cyl_y(MOT_X, MOT_MOUNT_Y - 3.0 - MOT_L, MOT_MOUNT_Y - 3.0, MOT_Z, MOT_D / 2.0)

    # 17g Servo
    items["servo"] = box(SERVO_X0, -SERVO_W / 2.0, RIDE_H + DECK_T, SERVO_X0 + SERVO_L, SERVO_W / 2.0, RIDE_H + DECK_T + SERVO_H)

    # 2S Battery (60x30x16 mm)
    items["battery"] = box(BAT_X0 + 0.5, -30.0, RIDE_H + DECK_T, BAT_X0 + 30.5, 30.0, RIDE_H + DECK_T + 16.0)

    # Breakout (52x40) + Core (24x36, 6 mm above breakout)
    z_brk = ELEC_Z0 + ELEC_T + 1.5
    brk = box(48.0, -BRK_W / 2.0, z_brk, 48.0 + BRK_L, BRK_W / 2.0, z_brk + 1.6)
    core = box(50.0, -CORE_W / 2.0, z_brk + 7.6, 50.0 + CORE_L, CORE_W / 2.0, z_brk + 9.2 + 3.0)
    items["pcbs"] = brk + core

    # Walksnail VTX + 2507 fan + 14x12 camera
    vtx = box(VTX_X - VTX_W / 2.0, -VTX_W / 2.0, VTX_Z0, VTX_X + VTX_W / 2.0, VTX_W / 2.0, VTX_Z0 + VTX_H)
    fan = box(VTX_X - FAN_W / 2.0, -FAN_W / 2.0, VTX_Z0 + VTX_H + 2.0, VTX_X + FAN_W / 2.0, FAN_W / 2.0, VTX_Z0 + VTX_H + 2.0 + FAN_T)
    cam = box(CAM_X - 6.0, -CAM_W / 2.0, CAM_Z - CAM_H / 2.0, CAM_X + 6.0, CAM_W / 2.0, CAM_Z + CAM_H / 2.0)
    cam += cyl_x(CAM_X + 6.0, CAM_X + 12.0, 0.0, CAM_Z, 5.0)
    items["fpv"] = vtx + fan + cam

    return items


# ==============================================================================
# 5. MAIN: INTERFERENCE CHECKS, STL EXPORT, AND PREVIEWS
# ==============================================================================

def check_clearances(printed, dummies):
    """Verify zero unexpected intersections between printed parts and hardware dummies."""
    checks = [
        ("deck vs rear_pod", printed["deck"], printed["pod"]),
        ("deck vs motor", printed["deck"], dummies["motor"]),
        ("deck vs battery", printed["deck"], dummies["battery"]),
        ("deck vs servo", printed["deck"], dummies["servo"]),
        ("deck vs tires", printed["deck"], dummies["tires"]),
        ("pod vs tires", printed["pod"], dummies["tires"]),
        ("pod vs motor", printed["pod"], dummies["motor"]),
        ("elec_deck vs battery", printed["elec_deck"], dummies["battery"]),
        ("elec_deck vs servo", printed["elec_deck"], dummies["servo"]),
        ("fpv_cage vs pcbs", printed["fpv_cage"], dummies["pcbs"]),
        ("fpv_cage vs fpv", printed["fpv_cage"], dummies["fpv"]),
        ("front_bh vs tires", printed["front_bh"], dummies["tires"]),
    ]
    ok = True
    print("--- Clearance Checks ---")
    for name, a, b in checks:
        vol = (a ^ b).volume()
        status = "OK" if vol < 0.05 else f"INTERFERENCE ({vol:.2f} mm^3)"
        if vol >= 0.05:
            ok = False
        print(f"  {name:24s}: {status}")
    return ok


def export_stl(manifold_obj, filename):
    path = os.path.join(OUT, filename)
    to_trimesh(manifold_obj).export(path)
    bb = manifold_obj.bounding_box()
    dims = (bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2])
    print(f"  wrote {filename:26s}  ({dims[0]:.1f} x {dims[1]:.1f} x {dims[2]:.1f} mm, {manifold_obj.volume()/1000:.2f} cm^3)")


def main():
    os.makedirs(OUT, exist_ok=True)

    deck = build_chassis_deck()
    t_plate = build_t_plate()
    pod = build_rear_pod()
    front_bh = build_front_bulkhead()
    knuckle_l = build_front_knuckle(+1)
    knuckle_r = build_front_knuckle(-1)
    elec_deck = build_elec_deck()
    fpv_cage = build_fpv_cage()
    fb, rb, nb_r, nb_l = build_bumpers_tpu()
    bumpers = fb + rb + nb_r + nb_l

    printed = {
        "deck": deck,
        "t_plate": t_plate,
        "pod": pod,
        "front_bh": front_bh,
        "knuckle_l": knuckle_l,
        "knuckle_r": knuckle_r,
        "elec_deck": elec_deck,
        "fpv_cage": fpv_cage,
        "bumpers": bumpers,
    }
    dummies = build_dummies()

    check_clearances(printed, dummies)

    # Export STLs (each zeroed to z=0 for print bed)
    print("\n--- Exporting STLs ---")
    def bed(m):
        bb = m.bounding_box()
        return m.translate([-bb[0], -bb[1], -bb[2]])

    export_stl(bed(deck), "p22_chassis_deck.stl")
    export_stl(bed(t_plate), "p22_t_plate.stl")
    export_stl(bed(pod), "p22_rear_pod.stl")
    export_stl(bed(front_bh), "p22_front_bulkhead.stl")
    export_stl(bed(knuckle_l), "p22_front_knuckle_l.stl")
    export_stl(bed(knuckle_r), "p22_front_knuckle_r.stl")
    export_stl(bed(elec_deck), "p22_elec_deck.stl")
    export_stl(bed(fpv_cage), "p22_fpv_cage.stl")
    # Arrange TPU parts neatly on one print plate
    tpu_plate = (
        bed(fb)
        + bed(rb).translate([28.0, 0.0, 0.0])
        + bed(nb_l).translate([46.0, 0.0, 0.0])
        + bed(nb_r).translate([46.0, 20.0, 0.0])
    )
    export_stl(tpu_plate, "p22_bumpers_tpu.stl")

    # Render full assembly preview
    C_DECK = (0.22, 0.25, 0.30)
    C_POD = (0.28, 0.45, 0.65)
    C_TP = (0.90, 0.55, 0.15)
    C_FRONT = (0.30, 0.60, 0.45)
    C_KNUCKLE = (0.85, 0.35, 0.25)
    C_ELEC = (0.35, 0.38, 0.44)
    C_CAGE = (0.88, 0.22, 0.22)
    C_TPU = (0.15, 0.15, 0.17)
    C_TIRE = (0.12, 0.12, 0.13)
    C_METAL = (0.72, 0.74, 0.78)
    C_BAT = (0.18, 0.48, 0.85)
    C_PCB = (0.12, 0.55, 0.28)
    C_FPV = (0.55, 0.55, 0.60)

    asm_full = [
        (deck, C_DECK),
        (t_plate, C_TP),
        (pod, C_POD),
        (front_bh, C_FRONT),
        (knuckle_l, C_KNUCKLE),
        (knuckle_r, C_KNUCKLE),
        (elec_deck, C_ELEC),
        (fpv_cage, C_CAGE),
        (bumpers, C_TPU),
        (dummies["tires"], C_TIRE),
        (dummies["drivetrain"], C_METAL),
        (dummies["motor"], C_METAL),
        (dummies["servo"], (0.20, 0.20, 0.22)),
        (dummies["battery"], C_BAT),
        (dummies["pcbs"], C_PCB),
        (dummies["fpv"], C_FPV),
    ]
    asm_printed_only = [
        (deck, C_DECK),
        (t_plate, C_TP),
        (pod, C_POD),
        (front_bh, C_FRONT),
        (knuckle_l, C_KNUCKLE),
        (knuckle_r, C_KNUCKLE),
        (elec_deck, C_ELEC),
        (fpv_cage, C_CAGE),
        (bumpers, C_TPU),
    ]

    preview(
        [
            ("Full Assembly (Iso Front-Left)", asm_full, 24, 38),
            ("Full Assembly (Iso Rear-Right)", asm_full, 24, -142),
            ("Side Profile (Right)", asm_full, 0, -90),
            ("Printed Chassis Only (Top-Iso)", asm_printed_only, 36, 45),
        ],
        os.path.join(OUT, "p22_assembly_preview.png"),
    )

    # Exploded vertical view of printed modules
    exploded = [
        (deck, C_DECK),
        (t_plate.translate([0, 0, -14]), C_TP),
        (pod.translate([-18, 0, 0]), C_POD),
        (front_bh.translate([18, 0, 0]), C_FRONT),
        (knuckle_l.translate([18, 12, 0]), C_KNUCKLE),
        (knuckle_r.translate([18, -12, 0]), C_KNUCKLE),
        (elec_deck.translate([0, 0, 22]), C_ELEC),
        (fpv_cage.translate([0, 0, 48]), C_CAGE),
        (fb.translate([36, 0, 0]), C_TPU),
        (rb.translate([-36, 0, 0]), C_TPU),
        (nb_l.translate([0, 16, 0]), C_TPU),
        (nb_r.translate([0, -16, 0]), C_TPU),
    ]
    preview(
        [
            ("Exploded Modules (Iso Front)", exploded, 24, 38),
            ("Exploded Modules (Iso Rear)", exploded, 24, -142),
            ("Rear Pod Close-up", [(pod, C_POD), (dummies["motor"], C_METAL), (dummies["drivetrain"], C_TP)], 22, 42),
            ("Front Suspension Close-up", [(front_bh, C_FRONT), (knuckle_l, C_KNUCKLE), (knuckle_r, C_KNUCKLE)], 20, 35),
        ],
        os.path.join(OUT, "p22_parts_preview.png"),
    )
    print("\nRendered out/p22_assembly_preview.png and out/p22_parts_preview.png")


if __name__ == "__main__":
    main()
