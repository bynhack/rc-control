"""Lap-timing arch, fully printed: two legs, a two-piece U-channel beam with
lids, a closed black box per receiver inside the beam, and a box for the
Waveshare ESP32-S3-Zero.
See docs/en/lap-arch.md for the electronics.

Coordinates: x across the track (along the beam), y along the track (the
direction the cars drive), z up from the track surface; x = y = 0 under the
middle of the beam.

Layout (defaults below):
  - track 380 mm wide, legs' inner faces 420 apart (+-210)
  - receivers at x = +-50, +-150 (4); spare positions at +-100 (2 more).
    Every position has a floor window (8 x 10) and two screw holes (x +-16)
    in the beam, so a spare is just another TSOP, box and lid.
  - each TSOP38238 lies lens-down on the 1 mm floor of a black box over its
    window, the lens poking through into the beam's window, its tip 2 mm
    above the beam's underside: the window is the aperture (+-68 deg along
    the track, +-63 across; thicker RX_SEAT_T narrows it). Its leads are
    bent flat like a T (OUT to -x, VS + 100 R to +x, GND to +y, the 10 uF
    between GND and VS), soldered to the 3-core bus cable, which runs through
    every box on the +y side. No external shrouds.
  - nothing hangs below the beam but screw heads (159.5) and, at the
    S3-Zero end, one screw tip (155.7); beam underside at 162.
  - the controller, a Waveshare ESP32-S3-Zero (23.5 x 18 mm, no mounting
    holes), wrapped in heat-shrink with a ZH pigtail from its far end, lies
    in a box that fills the channel at one end, bolted through the beam's
    floor hole 29.1 mm from the end wall (no tape), under a flat lid on two
    M2 self-tappers; the wires leave on the +y side. Its USB-C faces out
    through the opening in the beam's end wall and the leg. Both ends have
    the opening, so either side works.

Parts (out/lap_arch_*.stl, each already in its print orientation):
  part          qty  orientation                       material
  beam            2  floor down, open side up           any PLA/PETG
  lid             2  flat, ribs up                      any (black best)
  leg             2  inner face down, ribs and foot up  any PLA/PETG
  rx_box          4  flat, open side up (+2 spares)     black PLA, matte
  rx_lid          4  plate down, boss up (+2 spares)    black PLA
  s3zero_sled     1  flat, open side up                 any
  s3zero_clamp    1  flat (the box's lid)               any (light colour: LED window)
(shroud() and tsop_holder() are kept in the code but retired.)
The two beam halves are the same part (one is turned round): each has an
alignment key on one side of its joint face and a pocket for the other
half's key on the other. The legs and lids are likewise the same part twice.
No supports anywhere. 3 walls, 15-20 % infill is plenty.

Fasteners: M2.5 x 12 screws with nuts (what the user has).
  4  beam half <-> beam half    through both end walls (4 + 4 = 8 mm grip)
  8  beam <-> legs, 4 per leg   end wall + leg web (4 + 4 = 8 mm grip)
  1  S3-Zero box                head on the bay floor, down through the box
                                floor and the beam floor (2.7 + 3), nut under the beam
  8  receiver boxes, 2 each     head under the beam, up through the floor and
                                1.5 of box floor, nut dropped into a hex
                                shaft in the box (4.5 + nut, 5.5 to spare;
                                the tip passes a hole in the lid)
  = 21 (+4 for the spares). Short of screws? 2 per leg (diagonal) and 1 per
  receiver box still hold it: 15.
  M2 x 8 self-tappers: 2 per receiver lid (4.5 mm in, pilot 4.8 deep),
  2 for the S3-Zero lid (5.5 in, pilot 7.5) = 10 (+4). M2 x 10 bottoms out.
Plus: double-sided foam tape for the feet, a dab of hot glue under the
S3-Zero (and optionally on each TSOP's back).

Assembly:
  1. Bend each TSOP38238's leads flat like a T and solder: OUT to -x onto
     yellow, VS to +x through the 100 R onto red, GND to +y onto black, the
     10 uF between GND and VS close to the body; heat-shrink the joints.
     The red/black/yellow bus runs on from one receiver to the next.
  2. Bolt the two beam halves together (keys into pockets), heads in one
     half, nuts in the other.
  3. Put a receiver box over each window, drop a nut into each hex shaft,
     and screw it down from below (heads under the beam). Lay the TSOP in
     lens-down (lens through the floor), its leads, R, C and joints in the
     bay, the bus cable in the end notches on the +y side; screw the lid on
     (its boss presses the TSOP down, the plate the cable into the notches).
  4. Put the S3-Zero box in at one end, front on the end wall, and screw it
     down: head on the bay floor, nut under the beam. Cut the shrink over
     the RGB LED and trim it flush with the USB-C front; a dab of hot glue
     in the box's recess, the wrapped board in the pocket, USB-C against
     the end wall, the ZH wires through the bay, over the screw head, out
     of the +y notch; screw the lid on (5.4 over the board's seat: snug on
     the 5.33 block; it closes the notch, so a pull on the wires stops
     there). The cable runs on along the +y side, through the receiver
     boxes, and passes the middle joint through the notch at the top of the
     end walls.
  5. Bolt the legs on (heads outside, nuts inside the channel), put the lids
     on, tape or weight the feet.

Run:  .venv/bin/python lap_arch.py  -> out/lap_arch_*.stl, out/lap_arch_preview.png
"""

import os
import sys

import numpy as np
from manifold3d import CrossSection, Error, Manifold

from cad import OUT, box, cyl, extrude_xz, preview, to_trimesh

# ---- layout ---------------------------------------------------------------------
TRACK_W = 380.0
INNER_W = 420.0  # between the legs' inner faces
BEAM_Z0 = 162.0  # beam underside above the track (fixed: the beam may be printed already)
RX_POS = (-150.0, -50.0, 50.0, 150.0)
RX_SPARE = (-100.0, 100.0)  # windows and holes only; add a board + shroud later
BED = 256.0
LED_Z = 45.0  # car's IR LED above the track (about 120 mm under the lenses)

# ---- bought parts ---------------------------------------------------------------
# TSOP38238 (Vishay 82491 rev 2.1), lying dome-down in its holder, legs along +y.
# Measured on the user's parts (smaller than the Vishay drawing: a clone).
TSOP_W = 5.8  # measured: body width, across the legs
TSOP_L = 6.8  # measured: body length, leg exit to top
TSOP_T = 5.0  # measured: front to back including the lens dome (body 3.0)
TSOP_DOME = 2.0  # measured: dome height past the front face
TSOP_LENS = (4.9, 6.2)  # measured: lens bump footprint, width x length; a tombstone (rectangle + semicircle r = width/2)
LENS_FLAT_TO_LEADS = True  # confirmed (photo): flat end toward the lead exit (+y), arc toward the far end; lens centred on the body
TSOP_PITCH = 2.54
FLOOR_WINDOW = (8.0, 10.0)  # x, y: the beam's window per receiver (fixed, as printed)
M25_HOLE = 2.8  # clearance, vertical holes
M25_HOLE_H = 2.9  # clearance, holes printed sideways
NUT_AF, NUT_T, SCREW_L, HEAD_D = 5.0, 2.0, 12.0, 4.5

# ---- shroud (black) ------------------------------------------------------------------
SHROUD_DEPTH = 20.0  # lens to mouth (sets the tube length below the beam)
SHROUD_ALONG = 40.0  # opening along the track (y): +-45 deg
SHROUD_ACROSS = 18.0  # opening across (x): +-24 deg
SHROUD_WALL = 1.6
FLANGE_T = 3.0
FLANGE_X = 20.0  # half-length of the flange along the beam
FLANGE_SCREW = 16.0  # screw offset from the receiver

# ---- beam -----------------------------------------------------------------------
BEAM_W, BEAM_H = 50.0, 30.0
WALL, FLOOR, END_T = 3.0, 3.0, 4.0
KEY = (3.0, 13.0, 10.0, 4.0)  # alignment key: y0, y1, height, length
FIT = 0.2
JOINT_SCREWS = ((-17.0, 7.5), (17.0, 7.5), (-17.0, 20.0), (17.0, 20.0))  # (y, z above the beam's underside)
WIRE_NOTCH = (12.0, 16.0)  # width, depth from the top of the middle end walls
LID_T, LID_RIB, LID_RIB_T = 2.0, 5.0, 1.6

# ---- leg ------------------------------------------------------------------------
LEG_FOOT_Y = 80.0  # half-length of the foot along the track
LEG_TOP_Y = 30.0
LEG_WEB, LEG_DEPTH, LEG_RIB = 4.0, 14.0, 6.0  # web, rib depth (incl. web), rib width
FOOT_OUT, FOOT_T = 55.0, 5.0  # foot flange: outward from the inner face, thickness
GUSSET_Y, GUSSET_T, GUSSET_H = (-50.0, 0.0, 50.0), 4.0, 50.0
WINDOW_Z0 = 55.0  # web is solid below this (gussets) and above the crossbar
TAPE_RECESS = 0.8

# ---- Waveshare ESP32-S3-Zero, the controller ------------------------------------
ZERO_L, ZERO_W = 23.5, 18.0  # PCB, USB-C on one short end
ZERO_T = 1.0  # PCB thickness
USB_H = 3.2  # USB-C receptacle height above the PCB
USB_OVER = 1.0  # receptacle front past the PCB edge
# Wrapped in red heat-shrink, a 3-wire ZH pigtail from the middle of the far
# short end. The shrink must stop flush with the USB-C front.
WRAP_L, WRAP_W = 24.0, 18.4  # measured: wrapped block, length from the USB-C front, width (SuperMini S3 footprint)
WRAP_H = 5.33  # measured: thickest, with the USB-C
BOX_H = 5.4  # box walls above the board's seat: the lid lies on them, snug on the 5.33 block, no pad on BOOT/RESET
WRAP_UNDER = 0.3  # MEASURE: shrink thickness under the PCB (sets the USB-C height)
LED_X = 12.0  # MEASURE: RGB LED (GPIO21) centre from the PCB's USB end, on the centre line
BUNDLE = (3.0, 1.5)  # MEASURE: ZH wire bundle, width x height
WIRE_SQUEEZE = 0.2  # clamp onto the wire bundle
BOX_WALL = 1.6  # outer walls round the screw / wire bay, and between the board and the bay
BOX_GAP = 1.0  # box ends this far short of the first receiver box
EXIT_Y = 15.6  # wire exit notch centre (+y side: the receiver cable's side, clear of the holders and TSOP legs)
SLED_SCREW_X = 29.1  # MEASURE: end wall's inner face to the floor hole's centre (as printed, from the old C3 sled)
HEAD_H = 2.5  # M2.5 head height (socket cap; pan heads are lower)
M2_PILOT, M2_HOLE, M2_L, M2_HEAD = 1.6, 2.4, 8.0, (4.0, 1.6)  # self-tapper: pilot, clearance, length, head d x h
CLAMP_T, LED_WIN = 2.5, 6.0  # lid plate, LED window

# ---- receiver box (black): one per receiver, inside the beam over its window ------
# The floor window is the aperture: the view angle is atan(window/2 / RX_H).
RX_SEAT_T = 1.0  # box floor under the TSOP; the lens pokes through it into the beam's window
RXBOX_X = 20.5  # half-length along the beam (the floor screws are at +-FLANGE_SCREW)
RXBOX_Y0 = -14.0  # -y edge; the +y edge is wall to wall
RX_POCKET_FIT = 0.1  # per side round the TSOP body (0.2 in all): it can shift only +-0.1
RX_PRESS = 0.15  # lid boss onto the TSOP's back
RX_LID_T = 3.5  # receiver lid plate (M2 x 8: 4.5 into the box)
RX_CLEAR = 0.3  # lid plate above the tallest part in the bay
RX_NUT_BASE = 1.5  # box floor under the floor screws' nuts
RX_BAY_FLOOR = 0.8  # lead bay floor above the beam floor
RX_WALL_Y = BOX_WALL  # +y wall of the receiver box (as printed)
RX_M2 = (10.0, -9.0)  # lid screws at x +-10, y -9 (in the solid -y half)
# T-bent leads, in the plane LEAD_Z above the front face: OUT to -x, VS (+ R) to +x, GND (+ C) to +y.
LEAD_Z = 1.5  # MEASURE: lead plane above the TSOP's front face (mid-body)
LEAD_BEND = 3.0  # body to the 90 deg bend: the leads have a stand-off shoulder to about 3 mm (photo)
LEAD_OUT, LEAD_VS, LEAD_GND = 8.0, 2.0, 7.5  # MEASURE: lead lengths after the bend (VS: to the resistor; GND trimmed to 7.5 so its joint fits the bay)
R_BODY = (6.3, 5.68)  # MEASURE: 100 R body length; 5.68 = the user's part at its thickest, lying on the bay floor (pokes up through the lid)
C_BODY = (7.0, 4.0)  # MEASURE: 10 uF body length, diameter, lying between the GND and VS leads
JOINT = (6.0, 3.0)  # MEASURE: solder joint + heat-shrink length, diameter
WIRE_D = 1.2  # MEASURE: one wire's outer diameter

# ---- TSOP holder (black, retired: the receiver box replaces it) ---------------------
HOLDER_T = 3.0  # plate under the nuts: flange 3 + floor 3 + 3 + nut 2 = 11 of the 12 mm screw
HOLDER_LIP = 1.0  # ledge the body rests on, over the floor window
HOLDER_X = 20.0  # half-length along the beam, like the shroud flange
HOLDER_Y = (-10.0, 7.5)  # across the beam; the leg side (+y) ends just past the pocket
HOLDER_WALL, HOLDER_WALL_H = 1.6, 5.0  # pocket walls, height above the floor
HOLDER_SIGHT = (5.0, 6.5)  # x, y: hole in the ledge under the dome
HOLDER_SLOT = 7.0  # leg slot width (3 legs at 2.54 plus the heat-shrink)

# ---- derived --------------------------------------------------------------------
xi = INNER_W / 2  # leg inner face
z0 = BEAM_Z0
z_floor = z0 + FLOOR
z_top = z0 + BEAM_H
hw, iw = BEAM_W / 2, BEAM_W / 2 - WALL
z_tsop = z_floor + RX_SEAT_T  # TSOP front face (lens down) on the box's thin floor
LENS_Z = z_tsop - TSOP_DOME  # lens tip, in the beam's floor window
RX_H = LENS_Z - z0  # lens above the beam's underside: sets the view angles
z_tback = z_tsop + TSOP_T - TSOP_DOME  # TSOP back
RX_BOSS_CUT = 0.25  # boss shortened by this: 1.0 mm tall (1.25 pressed too hard on the printed parts, 0.25 was too little)
z_rboss = z_tback - RX_PRESS + RX_BOSS_CUT  # lid boss underside
z_lead = z_tsop + LEAD_Z
z_parts = max(z_floor + RX_BAY_FLOOR + max(C_BODY[1], JOINT[1]), z_tback)  # tallest thing under the lid plate (the resistor pokes through its opening)
z_rlid = z_parts + RX_CLEAR  # receiver box top = lid plate underside
z_rpocket = z_floor + RX_BAY_FLOOR + R_BODY[1] + 0.3  # lid's underside pocket over the bay: tallest part + 0.3
RX_ROOF_MIN = 1.2
z_rlid_top = max(z_rlid + RX_LID_T, z_rpocket + RX_ROOF_MIN)
y_bend = TSOP_L / 2 + LEAD_BEND  # where the leads are bent 90 deg
z_bus = z_rlid - (BUNDLE[1] - WIRE_SQUEEZE)  # bus cable through the receiver boxes' end notches
mouth = LENS_Z - SHROUD_DEPTH  # retired shroud
RX_LENS_FIT = 0.1  # per side round the lens bump in its recess (= the body's play in the pocket)
RX_BAY_GAP = 1.2  # solid between the lens recess's +y end and the low part of the lead bay
cross_z = z0 - 15.0  # leg crossbar centre, just under the beam
usb_z = z_floor + 5.6  # centre of the USB-C opening in the end wall and leg
USB_HOLE = (15.0, 10.0)  # y x z, room for the plug's overmould
zero_x0 = -xi + END_T + USB_OVER  # PCB edge at the USB end (left end): USB-C front on the end wall
sled_screw_x = -xi + END_T + SLED_SCREW_X  # the beam's floor hole for the sled (both halves have it)
z_pcb = usb_z - USB_H / 2 - ZERO_T  # PCB underside
wx0, wz0 = zero_x0 - USB_OVER, z_pcb - WRAP_UNDER  # wrapped block: USB-C end, underside (= pocket floor)
wx1 = wx0 + WRAP_L
z_clamp = wz0 + BOX_H  # box wall tops = the lid's underside
z_clamp_top = z_clamp + CLAMP_T
bx0, sled_x1 = -xi + END_T, min(RX_POS) - RXBOX_X - BOX_GAP  # box: end wall to just short of the -150 receiver box
by = iw - FIT / 2  # box half-width, wall to wall
py, px1 = WRAP_W / 2 + FIT, wx1 + FIT  # board pocket half-width, far end
bay_x0, bay_x1 = px1 + BOX_WALL, sled_x1 - BOX_WALL  # screw / wire bay past the board
bay_y0, bay_y1 = -py, by - BOX_WALL
boss_x, boss_y = (bx0 + sled_x1) / 2, (py + by) / 2  # lid screws, into the solid sides of the box
z_slot = z_clamp - (BUNDLE[1] - WIRE_SQUEEZE)  # exit notch floor
z_wire = (z_floor + (wz0 - z_floor) + HEAD_H + 0.3, z_floor + (wz0 - z_floor) + HEAD_H + 0.3 + BUNDLE[1])  # wires in the bay, over the screw head



def extrude_yz(cs, x0, x1):
    """Prism from a cross-section in the y-z plane, spanning x0..x1."""
    m = Manifold.extrude(cs, x1 - x0)
    return m.transform(np.array([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0]], dtype=float))


def rect(y0, z0_, y1, z1):
    return CrossSection.square([y1 - y0, z1 - z0_]).translate([y0, z0_])


def xcyl(x0, x1, y, z, r):
    return Manifold.cylinder(x1 - x0, r).rotate([0, 90, 0]).translate([x0, y, z])


def ycyl(y0, y1, x, z, r):
    return Manifold.cylinder(y1 - y0, r).rotate([-90, 0, 0]).translate([x, y0, z])


def rx_all():
    return sorted(RX_POS + RX_SPARE)


# ---- parts (all built in place, left-hand copies) ---------------------------------
def beam_half():
    """x from -xi to 0, plus the key past x = 0."""
    b = box(-xi, -hw, z0, 0, hw, z_top)
    b -= box(-xi - 1, -iw, z_floor, 1, iw, z_top + 1)
    b += box(-xi, -iw, z0, -xi + END_T, iw, z_top)  # leg end wall
    b += box(-END_T, -iw, z0, 0, iw, z_top)  # joint end wall
    ky0, ky1, kh, kl = KEY
    b += box(0, ky0, z0, kl, ky1, z0 + kh)
    b -= box(-kl - FIT, -ky1 - FIT, z0 - 1, 1, -ky0 + FIT, z0 + kh + FIT)  # pocket for the other half's key
    b -= box(-END_T - 1, -WIRE_NOTCH[0] / 2, z_top - WIRE_NOTCH[1], 1, WIRE_NOTCH[0] / 2, z_top + 1)
    for y, dz in JOINT_SCREWS:
        b -= xcyl(-END_T - 1, 1, y, z0 + dz, M25_HOLE_H / 2)
        b -= xcyl(-xi - 1, -xi + END_T + 1, y, z0 + dz, M25_HOLE_H / 2)
    uy, uz = USB_HOLE
    b -= box(-xi - 1, -uy / 2, usb_z - uz / 2, -xi + END_T + 1, uy / 2, usb_z + uz / 2)
    for x in rx_all():
        if x < 0:
            wx, wy = FLOOR_WINDOW
            b -= box(x - wx / 2, -wy / 2, z0 - 1, x + wx / 2, wy / 2, z_floor + 1)
            for s in (-1, 1):
                b -= cyl(x + s * FLANGE_SCREW, 0, z0 - 1, z_floor + 1, M25_HOLE / 2)
    b -= cyl(sled_screw_x, 0, z0 - 1, z_floor + 1, M25_HOLE / 2)  # sled screw (made for the old C3 sled; printed beams have it)
    return b


def lid():
    l = box(-xi + 0.2, -hw, z_top, -0.2, hw, z_top + LID_T)
    for s in (-1, 1):
        y0, y1 = sorted((s * (iw - 0.25), s * (iw - 0.25 - LID_RIB_T)))
        l += box(-xi + END_T + 3, y0, z_top - LID_RIB, -END_T - 3, y1, z_top + 0.01)
    return l


def leg_profile():
    return CrossSection([[(-LEG_FOOT_Y, 0), (LEG_FOOT_Y, 0), (LEG_TOP_Y, z_top), (-LEG_TOP_Y, z_top)]])


def leg():
    """Left leg: inner face at x = -xi, ribs and foot outward (-x)."""
    p = leg_profile()
    inner = p.offset(-LEG_RIB)
    big = 500.0
    cross = rect(-big, cross_z - LEG_RIB / 2, big, cross_z + LEG_RIB / 2)
    centre = rect(-LEG_RIB / 2, 0, LEG_RIB / 2, cross_z)
    ribs = (p - inner) + (p ^ cross) + (p ^ centre)
    # Windows stop 0.5 short of the ribs so no edges coincide.
    windows = (p.offset(-LEG_RIB - 0.5) ^ rect(-big, WINDOW_Z0, big, cross_z - LEG_RIB / 2 - 0.5)) - rect(-LEG_RIB / 2 - 0.5, 0, LEG_RIB / 2 + 0.5, big)
    web = p - windows
    x_out = -xi - LEG_DEPTH
    l = extrude_yz(ribs, x_out, -xi) + extrude_yz(web, -xi - LEG_WEB, -xi)
    # Foot flange outward, gussets from the web down to it.
    l += box(-xi - FOOT_OUT, -LEG_FOOT_Y, 0, -xi, LEG_FOOT_Y, FOOT_T)
    tri = [(-xi - LEG_WEB + 0.5, FOOT_T - 0.5), (-xi - LEG_WEB + 0.5, GUSSET_H), (-xi - FOOT_OUT + 2, FOOT_T - 0.5)]
    for y in GUSSET_Y:
        l += extrude_xz(tri, y - GUSSET_T / 2, y + GUSSET_T / 2)
    # Shallow recess under the flange for foam tape.
    l -= box(-xi - FOOT_OUT + 3, -LEG_FOOT_Y + 3, -1, x_out - 2, LEG_FOOT_Y - 3, TAPE_RECESS)
    # Screws to the beam's end wall, USB-C opening.
    for y, dz in JOINT_SCREWS:
        l -= xcyl(-xi - LEG_WEB - 1, -xi + 1, y, z0 + dz, M25_HOLE / 2)
    uy, uz = USB_HOLE
    l -= box(-xi - LEG_WEB - 1, -uy / 2, usb_z - uz / 2, -xi + 1, uy / 2, usb_z + uz / 2)
    return l


def shroud(x=0.0):
    ax, ay = SHROUD_ACROSS / 2, SHROUD_ALONG / 2
    ox, oy = ax + SHROUD_WALL, ay + SHROUD_WALL
    s = box(x - ox, -oy, mouth, x + ox, oy, z0)
    s += box(x - FLANGE_X, -oy, z0 - FLANGE_T, x + FLANGE_X, oy, z0)
    s -= box(x - ax, -ay, mouth - 1, x + ax, ay, z0 + 1)
    for sx in (-1, 1):
        s -= cyl(x + sx * FLANGE_SCREW, 0, z0 - FLANGE_T - 1, z0 + 1, M25_HOLE / 2)
    return s


def tsop_holder(x=0.0):
    """Sits on the channel floor over a window, clamped by the shroud screws.
    The TSOP lies dome-down on a ledge, the dome over a sight hole; its legs
    leave through a slot on the +y side into the channel."""
    y0, y1 = HOLDER_Y
    px, py = TSOP_W / 2 + FIT + 0.05, TSOP_L / 2 + FIT + 0.05  # pocket half-sizes
    h = box(x - HOLDER_X, y0, z_floor, x + HOLDER_X, y1, z_floor + HOLDER_T)
    h += box(x - px - HOLDER_WALL, -py - HOLDER_WALL, z_floor, x + px + HOLDER_WALL, py + HOLDER_WALL, z_floor + HOLDER_WALL_H)
    h -= box(x - px, -py, z_tsop, x + px, py, z_floor + HOLDER_WALL_H + 1)  # pocket
    sx, sy = HOLDER_SIGHT
    h -= box(x - sx / 2, -sy / 2, z_floor - 1, x + sx / 2, sy / 2, z_tsop + 1)  # sight hole
    h -= box(x - HOLDER_SLOT / 2, 0, z_tsop, x + HOLDER_SLOT / 2, y1 + 1, z_floor + HOLDER_WALL_H + 1)  # leg slot
    for s in (-1, 1):
        h -= cyl(x + s * FLANGE_SCREW, 0, z_floor - 1, z_floor + HOLDER_T + 1, M25_HOLE / 2)
    return h


def s3zero_sled():
    """A box filling the channel at the left end, front on the end wall
    (stepped back at the corners for the leg screws' nuts), ending just
    short of the -150 holder. Solid under and beside the board; its walls
    stand BOX_H above the board's seat, and the lid lies on them. Past the
    board, a bay holds the floor screw (head on the bay floor, nut under
    the beam: screwed down before the board goes in) and the wires, which
    turn to +y and leave through a notch in the far wall that the lid
    closes."""
    s = box(bx0, -by, z_floor, sled_x1, by, z_clamp)
    for sy in (-1, 1):  # clear of the leg screws' lower nuts
        y0, y1 = sorted((sy * (py + 3.0), sy * (by + 1)))
        s -= box(bx0 - 1, y0, z_floor - 1, bx0 + NUT_T + 0.5, y1, z_clamp + 1)
    s -= box(bx0 - 1, -py, wz0, px1, py, z_clamp + 1)  # board pocket, open to the end wall
    s -= box(wx0 + 3, -WRAP_W / 2 + 2, wz0 - 1, wx1 - 3, WRAP_W / 2 - 2, wz0 + 0.01)  # glue recess
    s -= box(bay_x0, bay_y0, wz0, bay_x1, bay_y1, z_clamp + 1)  # bay
    s -= box(px1 - 1, -2.5, wz0 + 1.0, bay_x0 + 1, 2.5, z_clamp + 1)  # wires out of the pocket
    s -= box(bay_x1 - 1, EXIT_Y - BUNDLE[0] / 2 - 0.1, z_slot, sled_x1 + 1, EXIT_Y + BUNDLE[0] / 2 + 0.1, z_clamp + 1)  # exit notch
    s -= cyl(sled_screw_x, 0, z_floor - 1, wz0 + 1, M25_HOLE / 2)  # floor screw
    for sy in (-1, 1):
        s -= cyl(boss_x, sy * boss_y, z_floor + 0.6, z_clamp + 1, M2_PILOT / 2)
    return s


def s3zero_clamp():
    """The box's flat lid: two M2 self-tappers into the box's solid sides,
    a window over the RGB LED. It closes the exit notch on the wires."""
    c = box(bx0, -by, z_clamp, sled_x1, by, z_clamp_top)
    for sy in (-1, 1):
        c -= cyl(boss_x, sy * boss_y, z_clamp - 1, z_clamp_top + 1, M2_HOLE / 2)
    lx = zero_x0 + LED_X
    c -= box(lx - LED_WIN / 2, -LED_WIN / 2, z_clamp - 1, lx + LED_WIN / 2, LED_WIN / 2, z_clamp_top + 1)
    return c


def rx_box(xc=0.0):
    """Sits on the channel floor over a window, two M2.5 screws up through
    the beam's holes at +-FLANGE_SCREW (heads under the beam, nuts dropped
    into hex shafts in the box). The TSOP lies lens-down on a thin floor
    (RX_SEAT_T), the lens through a matching hole into the beam's window;
    its T-bent leads, R, C and solder joints lie in a bay on the +y side.
    The bus cable passes through notches in both end walls on the +y side,
    pressed by the lid."""
    b = box(xc - RXBOX_X, RXBOX_Y0, z_floor, xc + RXBOX_X, by, z_rlid)
    px, py_ = TSOP_W / 2 + RX_POCKET_FIT, TSOP_L / 2 + RX_POCKET_FIT
    b -= box(xc - px, -py_, z_tsop, xc + px, py_, z_rlid + 1)  # TSOP pocket
    b -= lens_shape(xc, z_floor - 1, z_tsop + 0.01, RX_LENS_FIT)  # lens hole through the thin floor
    bx = RXBOX_X - BOX_WALL
    b -= box(xc - bx, py_ - 0.01, z_tsop, xc + bx, by - RX_WALL_Y, z_rlid + 1)  # lead bay, upper part: the leads leave the pocket above the seat
    b -= box(xc - bx, py_ + RX_BAY_GAP, z_floor + RX_BAY_FLOOR, xc + bx, by - RX_WALL_Y, z_rlid + 1)  # lead bay, low part (C, joints)
    b -= box(xc - RXBOX_X - 1, EXIT_Y - BUNDLE[0] / 2 - 0.1, z_bus, xc + RXBOX_X + 1, EXIT_Y + BUNDLE[0] / 2 + 0.1, z_rlid + 1)  # bus notches
    hexa = Manifold.cylinder(z_rlid - z_floor, (NUT_AF + 0.3) / np.sqrt(3), circular_segments=6).rotate([0, 0, 30])  # flats facing +-x
    for s in (-1, 1):
        x = xc + s * FLANGE_SCREW
        b -= cyl(x, 0, z_floor - 1, z_floor + RX_NUT_BASE + 0.5, M25_HOLE / 2)
        b -= hexa.translate([x, 0, z_floor + RX_NUT_BASE])
        b -= cyl(xc + s * RX_M2[0], RX_M2[1], z_floor + 0.3, z_rlid + 1, M2_PILOT / 2)
    return b


def rx_lid(xc=0.0):
    """Flat lid on two M2 self-tappers. A boss on its underside reaches down
    into the TSOP pocket and presses the TSOP's back (RX_PRESS); the plate
    presses the bus cable into the end notches and stays RX_CLEAR above the
    leads, R, C and joints. Clearance holes for the floor screws' tips."""
    l = box(xc - RXBOX_X, RXBOX_Y0, z_rlid, xc + RXBOX_X, by, z_rlid_top)
    bxh, byh = TSOP_W / 2 - 0.2, TSOP_L / 2 - 0.3
    l += box(xc - bxh, -byh, z_rboss, xc + bxh, byh, z_rlid + 0.01)  # boss onto the TSOP
    px, py_ = TSOP_W / 2 + RX_POCKET_FIT, TSOP_L / 2 + RX_POCKET_FIT
    bx = RXBOX_X - BOX_WALL
    l -= box(xc - bx, py_, z_rlid - 1, xc + bx, by - RX_WALL_Y, z_rpocket)  # blind pocket over the lead bay for tall parts; the top stays closed
    for s in (-1, 1):
        l -= cyl(xc + s * RX_M2[0], RX_M2[1], z_rlid - 1, z_rlid_top + 1, M2_HOLE / 2)
        l -= cyl(xc + s * FLANGE_SCREW, 0, z_rlid - 1, z_rlid_top + 1, 1.7)
    return l


# ---- stand-ins --------------------------------------------------------------------
def lens_shape(x, z_a, z_b, grow=0.0):
    """The lens bump's tombstone footprint (grown by `grow`), extruded z_a..z_b."""
    w, l = TSOP_LENS
    r = w / 2 + grow
    s = 1 if LENS_FLAT_TO_LEADS else -1
    y_flat, y_arc = s * (l / 2 + grow), -s * (l / 2 + grow)
    yc = y_arc + s * r  # semicircle centre
    return cyl(x, yc, z_a, z_b, r) + box(x - r, min(yc, y_flat), z_a, x + r, max(yc, y_flat), z_b)


def tsop(x):
    """Body (pressed by the lid), dome, and the three leads to the bend."""
    body = box(x - TSOP_W / 2, -TSOP_L / 2, z_tsop, x + TSOP_W / 2, TSOP_L / 2, min(z_tback, z_rboss))
    body += lens_shape(x, LENS_Z, z_tsop + 0.01)
    for px in (-TSOP_PITCH, 0, TSOP_PITCH):
        body += box(x + px - 0.3, TSOP_L / 2 - 0.01, z_lead - 0.3, x + px + 0.3, y_bend + 0.3, z_lead + 0.3)
    return body


def rx_wiring(x):
    """T-bent leads, R, C, solder joints and the three wires to the bus, plus
    the bus itself through this box."""
    P, t = TSOP_PITCH, 0.3
    zl0, zl1 = z_lead - t, z_lead + t
    jl, jd = JOINT
    rl, rd = R_BODY
    cl, cd = C_BODY
    m = box(x - P - LEAD_OUT, y_bend - t, zl0, x - P + t, y_bend + t, zl1)  # OUT
    m += box(x + P - t, y_bend - t, zl0, x + P + LEAD_VS, y_bend + t, zl1)  # VS to R
    r0 = x + P + LEAD_VS
    m += xcyl(r0, r0 + rl, y_bend, max(z_lead, z_floor + RX_BAY_FLOOR + rd / 2), rd / 2)  # R (a fat one rests on the bay floor)
    xv = r0 + rl + 2.0
    m += box(r0 + rl - 0.01, y_bend - t, zl0, xv + t, y_bend + t, zl1)
    m += box(x - t, y_bend - t, zl0, x + t, y_bend + LEAD_GND, zl1)  # GND
    zb = z_floor + RX_BAY_FLOOR  # bay floor: C and the joints lie on it
    m += ycyl(y_bend + 0.5, y_bend + 0.5 + cl, x + 0.5 + cd / 2, zb + cd / 2, cd / 2)  # C, between GND and VS
    joints = [(x - P - LEAD_OUT, y_bend), (xv, y_bend), (x, y_bend + LEAD_GND)]
    w = WIRE_D / 2
    for jx, jy in joints:
        m += ycyl(jy, jy + jl, jx, zb + jd / 2, jd / 2)
        if jy + jl < EXIT_Y:
            m += box(jx - w, jy + jl - 0.01, zb + jd / 2 - w, jx + w, EXIT_Y, zb + jd / 2 + w)  # wire on to the bus
    return m


def bus():
    """The 3-core cable from the S3-Zero box past every receiver box, on the
    +y side, pressed into each box's end notches by its lid."""
    w = BUNDLE[0] / 2
    m = box(sled_x1 + 0.5, EXIT_Y - w, z_bus, -10.0, EXIT_Y + w, z_rlid)
    return m + box(10.0, EXIT_Y - w, z_bus, max(RX_POS) + RXBOX_X + 5, EXIT_Y + w, z_rlid)


def rx_screws(x):
    """Floor screws: heads under the beam, nuts in the box."""
    out = []
    for s in (-1, 1):
        xs = x + s * FLANGE_SCREW
        hexnut = Manifold.cylinder(NUT_T, NUT_AF / np.sqrt(3), circular_segments=6).rotate([0, 0, 30])
        out += [cyl(xs, 0, z0 - HEAD_H, z0, HEAD_D / 2), hexnut.translate([xs, 0, z_floor + RX_NUT_BASE])]
        out += [cyl(x + s * RX_M2[0], RX_M2[1], z_rlid_top, z_rlid_top + M2_HEAD[1], M2_HEAD[0] / 2)]
    return out


def nut(x, z):
    return Manifold.cylinder(NUT_T, NUT_AF / np.sqrt(3), circular_segments=6).translate([x, 0, z])


def s3zero():
    """The wrapped board, at its thickest."""
    return box(wx0, -WRAP_W / 2, wz0, wx1, WRAP_W / 2, wz0 + WRAP_H)


def bundle():
    """ZH wires: out of the board's far end, over the floor screw's head in
    the bay, a turn to +y, out through the notch (pressed by the lid) and on
    along the channel beside the holders."""
    w, (za, zb) = BUNDLE[0] / 2, z_wire
    run = box(wx1, -w, za, bay_x1 - 2.0, w, zb)
    turn = box(bay_x1 - 2.0 - 2 * w, -w, za, bay_x1 - 2.0, EXIT_Y + w, zb)
    rise = box(bay_x1 - 2.0 - 2 * w, EXIT_Y - w, za, bay_x1 - 0.5, EXIT_Y + w, z_clamp)
    out = box(bay_x1 - 1.0, EXIT_Y - w, z_slot, sled_x1 + 0.5, EXIT_Y + w, z_clamp)
    return run + turn + rise + out


def m2_heads():
    d, h = M2_HEAD
    return [cyl(boss_x, sy * boss_y, z_clamp_top, z_clamp_top + h, d / 2) for sy in (-1, 1)]


def leg_nuts():
    """Nuts of the left leg's screws, inside the channel on the end wall."""
    hexa = Manifold.cylinder(NUT_T, NUT_AF / np.sqrt(3), circular_segments=6).rotate([0, 90, 0])
    return [hexa.translate([-xi + END_T, y, z0 + dz]) for y, dz in JOINT_SCREWS]


def sled_screw():
    """Head in the sled's counterbore, nut under the beam."""
    head = cyl(sled_screw_x, 0, wz0, wz0 + HEAD_H, HEAD_D / 2)
    return head, nut(sled_screw_x, z0 - NUT_T)


def usb_plug():
    """USB-C plug: shell 6.6 long, then a 12 x 7 overmould."""
    x = zero_x0 - USB_OVER
    shell = box(x - 6.6, -4.2, usb_z - 1.3, x, 4.2, usb_z + 1.3)
    return shell + box(x - 30, -6, usb_z - 3.5, x - 6.6, 6, usb_z + 3.5)


def track():
    return box(-TRACK_W / 2, -150, -3, TRACK_W / 2, 150, 0)


def assembly():
    rot = lambda m: m.rotate([0, 0, 180])
    parts = {
        "beam_l": beam_half(), "beam_r": rot(beam_half()), "lid_l": lid(), "lid_r": rot(lid()),
        "leg_l": leg(), "leg_r": rot(leg()), "sled": s3zero_sled(), "clamp": s3zero_clamp(),
    }
    for x in RX_POS:
        parts[f"rxbox_{x:+.0f}"] = rx_box(x)
        parts[f"rxlid_{x:+.0f}"] = rx_lid(x)
    return parts


# ---- print orientation --------------------------------------------------------------
def on_bed(m):
    lo = m.bounding_box()
    return m.translate([-(lo[0] + lo[3]) / 2, -(lo[1] + lo[4]) / 2, -lo[2]])


def print_parts():
    return {
        "beam": (on_bed(beam_half()), 2),
        "lid": (on_bed(lid().rotate([180, 0, 0])), 2),
        "leg": (on_bed(leg().rotate([0, 90, 0])), 2),  # inner face (+x) down
        "rx_box": (on_bed(rx_box()), len(RX_POS)),
        "rx_lid": (on_bed(rx_lid().rotate([180, 0, 0])), len(RX_POS)),  # plate down, boss up
        "s3zero_sled": (on_bed(s3zero_sled()), 1),
        "s3zero_clamp": (on_bed(s3zero_clamp().rotate([180, 0, 0])), 1),  # flat plate, either side down
    }


def main():
    os.makedirs(OUT, exist_ok=True)
    ok = True

    print("part        qty   size on the bed (mm)      vol cm3  genus")
    for name, m in {"leads": rx_wiring(0), "tsop": tsop(0), "bus": bus(), "wires": bundle()}.items():
        if m.status() != Error.NoError or m.volume() <= 0:
            print(f"stand-in {name} is empty: {m.status()}")
            ok = False
    for name, (m, qty) in print_parts().items():
        b = m.bounding_box()
        size = [b[3] - b[0], b[4] - b[1], b[5] - b[2]]
        bodies = len(m.decompose())
        good = m.status() == Error.NoError and bodies == 1 and max(size) <= BED and to_trimesh(m).is_watertight
        ok &= good
        print(f"{name:10s} {qty:3d}   {size[0]:6.1f} x {size[1]:6.1f} x {size[2]:6.1f}   {m.volume() / 1000:6.1f}  {m.genus():4d}"
              f"  {'ok' if good else 'FAIL (bodies %d)' % bodies}")
        to_trimesh(m).export(os.path.join(OUT, f"lap_arch_{name}.stl"))

    # Assembled: no two parts overlap; the bought parts fit.
    a = assembly()
    extra = {"track": track(), "s3zero": s3zero(), "usb plug": usb_plug(), "wires": bundle(), "bus": bus()}
    for i, m in enumerate(m2_heads()):
        extra[f"m2 head {i}"] = m
    extra["sled screw head"], extra["sled nut"] = sled_screw()
    for i, m in enumerate(leg_nuts()):
        extra[f"leg nut {i}"] = m
    for x in RX_POS:
        extra[f"tsop {x:+.0f}"] = tsop(x)
        extra[f"leads {x:+.0f}"] = rx_wiring(x)
        for i, m in enumerate(rx_screws(x)):
            extra[f"rx screw {x:+.0f} {i}"] = m
    every = {**a, **extra}
    names = list(every)
    clash = []
    for i, n1 in enumerate(names):
        for n2 in names[i + 1:]:
            pair = {n1, n2}
            if n1 in extra and n2 in extra:
                linked = any(pair == {f"tsop {x:+.0f}", f"leads {x:+.0f}"} or pair == {f"leads {x:+.0f}", "bus"} for x in RX_POS)
                if pair in ({"s3zero", "usb plug"}, {"s3zero", "wires"}, {"wires", "bus"}) or linked:
                    continue  # parts that join each other
            elif n1 in extra or n2 in extra:
                pass
            if pair & {"track"} and not (pair & set(a)):
                continue
            v = (every[n1] ^ every[n2]).volume()
            if v > 0.01:
                clash.append((n1, n2, v))
    for n1, n2, v in clash:
        print(f"overlap {n1} x {n2}: {v:.2f} mm3")
    ok &= not clash

    # Screw grips: material clamped + nut must not exceed the screw.
    grips = {"beam joint": 2 * END_T, "beam-leg": END_T + LEG_WEB, "sled (head in the box, nut under the beam)": FLOOR + (wz0 - z_floor),
             "receiver box (head under the beam, nut in the box)": FLOOR + RX_NUT_BASE}
    for k, g in grips.items():
        spare = SCREW_L - g - NUT_T
        print(f"M2.5 x {SCREW_L:.0f} {k}: grip {g:.1f} + nut {NUT_T:.1f}, {spare:.1f} mm past the nut")
        ok &= spare >= 0

    # S3-Zero clamp: screw bite, lid clearance, USB-C seated.
    bite = M2_L - (z_clamp_top - z_clamp)
    pilot = z_clamp - (z_floor + 0.6)
    print(f"M2 x {M2_L:.0f} self-tapper: {bite:.1f} mm into the boss (pilot {pilot:.1f} deep)")
    ok &= 0 < bite <= pilot - 0.3
    head_top = z_clamp_top + M2_HEAD[1]
    print(f"clamp top {z_clamp_top:.1f}, screw heads {head_top:.1f}; lid underside {z_top:.0f}, lid ribs down to {z_top - LID_RIB:.0f} "
          f"at |y| >= {iw - 0.25 - LID_RIB_T:.1f}: {z_top - LID_RIB - head_top:.1f} mm clear")
    ok &= head_top < z_top - LID_RIB
    print(f"wrapped block {WRAP_L} x {WRAP_W} x {WRAP_H}; pocket {WRAP_L + FIT:.1f} x {WRAP_W + 2 * FIT:.1f}; box walls {BOX_H} over the seat ({BOX_H - WRAP_H:.2f} clear); "
          f"box x {bx0:.1f} .. {sled_x1:.1f}, first receiver box from {min(RX_POS) - RXBOX_X:.1f}")
    ok &= BOX_H >= WRAP_H
    print(f"USB-C centre {wz0 + WRAP_UNDER + ZERO_T + USB_H / 2:.1f}, opening centre {usb_z:.1f}; USB-C front at x = {wx0:.1f}, end wall inner face {-xi + END_T:.1f}; plug seated, no overlaps (checked above)")
    ok &= abs(wx0 - (-xi + END_T)) < 1e-6
    tip = wz0 - SCREW_L
    print(f"sled screw at x = {sled_screw_x:.1f} ({SLED_SCREW_X} from the end wall), y = 0, in the bay (x {bay_x0:.1f} .. {bay_x1:.1f}), "
          f"head down on the bay floor at {wz0:.1f}; tip {tip:.1f} (beam underside {z0:.0f})")
    ok &= bay_x0 < sled_screw_x - HEAD_D / 2 and sled_screw_x + HEAD_D / 2 < bay_x1
    print(f"bus cable at y = {EXIT_Y - BUNDLE[0] / 2:.1f} .. {EXIT_Y + BUNDLE[0] / 2:.1f}, z {z_bus:.2f} .. {z_rlid:.2f} through the receiver boxes")

    # Receiver boxes: optics, lens in the window, lid boss, lid screws, clearances.
    wx_, wy_ = FLOOR_WINDOW
    a_along, a_across = np.degrees(np.arctan(wy_ / 2 / RX_H)), np.degrees(np.arctan(wx_ / 2 / RX_H))
    led_d = LENS_Z - LED_Z
    print(f"lens tip {LENS_Z:.1f} = {RX_H:.1f} above the beam underside, {z_floor - LENS_Z:.1f} below the box: view +-{a_along:.1f} deg along the track, "
          f"+-{a_across:.1f} deg across; at the LED ({LED_Z:.0f} mm up, {led_d:.0f} below the lens) the zone is "
          f"{2 * led_d * wy_ / 2 / RX_H:.0f} mm along ({2 * led_d * wy_ / 2 / RX_H / 5:.0f} ms at 5 m/s) and +-{led_d * wx_ / 2 / RX_H:.0f} mm across")
    tol = M25_HOLE / 2 - 1.25 + RX_POCKET_FIT + RX_LENS_FIT  # box on its screws + TSOP in its pocket + lens in its hole
    mx, my = (wx_ - TSOP_LENS[0]) / 2, (wy_ - TSOP_LENS[1]) / 2
    print(f"lens {TSOP_LENS[0]} x {TSOP_LENS[1]} in the {wx_:.0f} x {wy_:.0f} window: margin {mx:.2f} / {my:.2f} per side, worst-case shift {tol:.2f}")
    ok &= mx > tol and my > tol and LENS_Z > z0
    print(f"TSOP {TSOP_W} x {TSOP_L} x {TSOP_T} on a {RX_SEAT_T} floor (front {z_tsop:.1f}, back {z_tback:.1f}); lid boss down to {z_rboss:.2f} (shortened {RX_BOSS_CUT}); "
          f"lid pocket to {z_rpocket:.2f}, roof {z_rlid_top - z_rpocket:.2f}; boss {z_rboss - z_tback:+.2f} from the TSOP back; resistor top {z_floor + RX_BAY_FLOOR + R_BODY[1]:.2f} (lid plate {z_rlid:.2f}, top {z_rlid_top:.2f}, beam lid ribs {z_top - LID_RIB:.0f}); "
          f"leads bent {LEAD_BEND} from the body; GND joint ends at y {y_bend + LEAD_GND + JOINT[0]:.1f}, bay wall {by - RX_WALL_Y:.1f}; "
          f"pocket {TSOP_W + 2 * RX_POCKET_FIT:.1f} x {TSOP_L + 2 * RX_POCKET_FIT:.1f} (shift +-{RX_POCKET_FIT}); tallest part {z_parts:.2f}, lid plate {z_rlid:.2f}")
    ok &= z_rlid_top - z_rpocket >= RX_ROOF_MIN
    rbite, rpilot = M2_L - (z_rlid_top - z_rlid), z_rlid - (z_floor + 0.3)
    print(f"receiver box {2 * RXBOX_X:.0f} x {by - RXBOX_Y0:.1f} x {z_rlid - z_floor:.2f}, lid {RX_LID_T} + boss {z_rlid - z_rboss:.2f}; M2 x 8 {rbite:.1f} into the box (pilot {rpilot:.1f}); "
          f"lid top {z_rlid_top:.2f}, heads {z_rlid_top + M2_HEAD[1]:.2f}, floor screw tips {z0 + SCREW_L:.1f} (lid clearance holes)")
    ok &= 0 < rbite <= rpilot - 0.3 and z_rlid_top + M2_HEAD[1] < z_top - LID_RIB and z_floor + RX_NUT_BASE + NUT_T <= z_rlid
    low = {"receiver screw heads": z0 - HEAD_H, "S3-Zero screw tip": wz0 - SCREW_L, "S3-Zero nut": z0 - NUT_T}
    print("lowest points under the beam: " + ", ".join(f"{k} {v:.1f}" for k, v in low.items()) + f"; clear height {min(low.values()):.1f}")

    whole = Manifold.batch_boolean(list(a.values()), __import__("manifold3d").OpType.Add)
    lo = whole.bounding_box()
    print(f"arch: {lo[3] - lo[0]:.0f} wide x {lo[4] - lo[1]:.0f} deep x {lo[5]:.0f} tall; inside width {INNER_W:.0f}, "
          f"track {TRACK_W:.0f}")
    print(f"lens {LENS_Z:.1f}, beam underside {z0:.0f}, beam top {z_top:.0f} mm above the track")
    print(f"receivers at {', '.join(f'{x:+.0f}' for x in RX_POS)}; spare positions {', '.join(f'{x:+.0f}' for x in RX_SPARE)}")
    n_screws = 4 + 8 + 1 + 2 * len(RX_POS)
    print(f"screws: {n_screws} x M2.5 x 12 + nuts (+{2 * len(RX_SPARE)} for the spare receivers); "
          f"{2 + 2 * len(RX_POS)} x M2 x 8 self-tappers (+{2 * len(RX_SPARE)})")

    grey, dark, blue, green = (0.70, 0.73, 0.78), (0.15, 0.15, 0.17), (0.35, 0.45, 0.70), (0.30, 0.55, 0.35)
    lid_c = (0.55, 0.58, 0.63)

    def colour(n):
        return dark if n.startswith(("rxbox", "rxlid")) else lid_c if n.startswith("lid") else blue if n in ("sled", "clamp") else grey

    built = [(m, colour(n)) for n, m in a.items()]
    inside = [(m, colour(n)) for n, m in a.items() if not n.startswith(("lid", "rxlid", "clamp"))]
    inside += [(tsop(x), (0.55, 0.3, 0.3)) for x in RX_POS] + [(rx_wiring(x), green) for x in RX_POS]
    inside += [(s3zero(), (0.75, 0.2, 0.2)), (bundle(), green), (bus(), green)]
    pp = print_parts()
    layout, x = [], 0.0
    for name in ("leg", "beam", "lid", "rx_box", "rx_lid", "s3zero_sled", "s3zero_clamp"):
        m = pp[name][0]
        b = m.bounding_box()
        layout.append((m.translate([x - b[0], 0, 0]), dark if name.startswith("rx") else grey))
        x += b[3] - b[0] + 15
    preview(
        [
            ("assembled", built + [(track(), (0.85, 0.85, 0.85))], 20, -70),
            ("from below: only the floor windows and screw heads", built, -35, -60),
            ("lids off: receiver boxes, S3-Zero box at the left end", inside, 55, -80),
            ("print orientation: leg, beam, lid, rx box, rx lid, S3 box, S3 lid", layout, 40, -70),
        ],
        os.path.join(OUT, "lap_arch_preview.png"),
    )
    # Close-up of the left end: the S3-Zero box, its lid, the wires and the first receiver.
    clip = box(-xi - 20, -40, 140, -125, 40, 200)
    head, sled_nut = sled_screw()
    red, wire_c, nut_c = (0.75, 0.2, 0.2), (0.95, 0.75, 0.1), (0.5, 0.5, 0.5)
    rx = min(RX_POS)
    common = [(s3zero(), red), (bundle(), wire_c), (bus(), wire_c), (head, nut_c), (sled_nut, nut_c), (rx_box(rx), dark), (tsop(rx), (0.55, 0.3, 0.3)),
              (rx_wiring(rx), wire_c)] + [(m, nut_c) for m in rx_screws(rx)] + [(m, nut_c) for m in leg_nuts()]
    beam_cut = beam_half() ^ clip
    beam_open = beam_cut - box(-xi - 20, -40, z_floor + 1, -125, -iw, 200)  # -y wall cut away to see in
    sled_c = (0.35, 0.45, 0.70)
    preview(
        [
            ("left end, beam lid off (-y wall cut away)", [(beam_open, grey), (s3zero_sled(), sled_c), (s3zero_clamp(), lid_c)] + common, 35, -60),
            ("box lid lifted 12 mm: board, bay, floor screw, wire exit", [(beam_open, grey), (s3zero_sled(), sled_c), (s3zero_clamp().translate([0, 0, 12]), lid_c)] + common, 55, -75),
            ("box open, from above", [(s3zero_sled(), sled_c)] + common, 80, -90),
            ("from below: floor screw nut, window", [(beam_cut, grey), (sled_nut, nut_c)] + [(m, nut_c) for m in rx_screws(rx)], -40, -60),
        ],
        os.path.join(OUT, "lap_arch_sled_closeup.png"),
    )
    # Close-up of one receiver box.
    xc = -50.0
    rclip = box(xc - 30, -40, 140, xc + 30, 40, 200)
    rbeam = beam_half() ^ rclip
    rbeam_open = rbeam - box(xc - 30, -40, z_floor + 1, xc + 30, -iw, 200)
    tsop_c, lead_c = (0.55, 0.3, 0.3), (0.85, 0.65, 0.2)
    rparts = [(tsop(xc), tsop_c), (rx_wiring(xc), lead_c), (bus() ^ rclip, wire_c)] + [(m, nut_c) for m in rx_screws(xc)]
    rb, rl = rx_box(xc), rx_lid(xc)
    preview(
        [
            ("receiver box, assembled (beam lid off, -y wall cut away)", [(rbeam_open, grey), (rb, dark), (rl, lid_c)] + rparts, 35, -60),
            ("exploded: lid up 15, TSOP and leads up 8", [(rbeam_open, grey), (rb, dark), (rl.translate([0, 0, 15]), lid_c)]
             + [(m.translate([0, 0, 8]), c) for m, c in rparts[:2]] + rparts[2:], 40, -60),
            ("lid off, from above: TSOP, T-bent leads, R, C, joints, bus", [(rb, dark)] + rparts, 89, -90),
            ("from below: the window is the aperture", [(rbeam, grey)] + [(m, nut_c) for m in rx_screws(xc)], -50, -60),
        ],
        os.path.join(OUT, "lap_arch_rx_closeup.png"),
    )
    # Sections through the TSOP centre.
    sec = [(rbeam, grey), (rb, dark), (rl, lid_c), (tsop(xc), tsop_c), (rx_wiring(xc), lead_c)] + [(m, nut_c) for m in rx_screws(xc)]
    zone = box(xc - 30, -40, 155, xc + 30, 40, 180)
    cut_yz = box(xc - 30, -40, 155, xc, 40, 180)  # keep x <= xc, look from +x
    cut_xz = box(xc - 30, 0, 155, xc + 30, 40, 180)  # keep y >= 0, look from -y
    preview(
        [("y-z section through the TSOP\n(lens through the 1 mm floor into the window; lid boss on its back)",
          [(m ^ cut_yz, c) for m, c in sec], 0, 0),
         ("x-z section through the TSOP\n(floor screws: heads under the beam, nuts in the box)", [(m ^ cut_xz, c) for m, c in sec], 0, -90)],
        os.path.join(OUT, "lap_arch_rx_section.png"),
    )
    rlx = rx_lid(0.0)
    preview(
        [("rx_lid from above: closed top, M2 holes, floor-screw tip holes", [(rlx, (0.35, 0.35, 0.38))], 90, -90),
         ("rx_lid as printed: plate down, pocket and boss up", [(rlx.rotate([180, 0, 0]), (0.35, 0.35, 0.38))], 50, -60)],
        os.path.join(OUT, "lap_arch_rx_lid_top.png"),
    )
    rbx = rx_box(0.0)
    levels = [z_floor, z_floor + RX_BAY_FLOOR, z_tsop, z_bus, z_rlid]
    shades = [(0.15, 0.25, 0.55), (0.25, 0.55, 0.35), (0.85, 0.65, 0.2), (0.6, 0.6, 0.62)]
    slabs = [(rbx ^ box(-50, -50, lo, 50, 50, hi), c) for lo, hi, c in zip(levels, levels[1:], shades)]
    preview(
        [(f"rx_box from above (no TSOP)\nblue: bay floor {levels[1]:.1f}, green: seat {levels[2]:.1f}, "
          f"amber: {levels[3]:.1f}, grey: top {levels[4]:.1f}, white: through", slabs, 90, -90),
         ("rx_box, angled", [(rbx, (0.35, 0.35, 0.38))], 50, -60)],
        os.path.join(OUT, "lap_arch_rx_box_top.png"),
    )
    if not ok:
        sys.exit("checks failed")
    print("all parts manifold, single bodies, inside the bed; no overlaps")


if __name__ == "__main__":
    main()
