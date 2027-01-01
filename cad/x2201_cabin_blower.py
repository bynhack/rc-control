"""The X2201's cabin pod with a side-blowing fan: x2201_cabin_pod.py's part (the floor plate, its rails,
feet and webs, the camera's arms) with the pod itself drawn again round a 20 x 20 x 6 blower.

The user, 2026-11-30: the blower has come. It draws in through its top face (the face its drawing
shows) and blows out of one edge. It lies flat where the old fan was, its mouth towards the VTX, and
the VTX is set lower so the air goes over its top (the user: "A"), not under it as before.

Across the car, from the left (v positive) to the right:
  - the blower's bay: a floor, the front and back walls, a tab over each corner the walls reach. The
    blower is pushed in from the left, up to a step in the floor at its mouth. Its leads leave its
    front edge near the outer end: the front wall stops short of there;
  - under the roof's boss (which only stands here, as in x2201_cabin_pod.py: nothing of the part is
    anywhere near it) the floor comes up from the mouth's lower lip to the VTX's top;
  - the VTX, dropped in from above on a frame, open under its middle, between the two walls: a tab
    over each of its corners towards the middle, as the blower's. The air leaves over its outer edge;
    a low lip there keeps it from sliding out.
No lid over the VTX: the roof is the channel's ceiling, VTX_TOP under it.

Taken, not measured (say so to the user): the mouth is the blower's whole edge, about MOUTH from each
face; how far the VTX goes down (VTX_TOP: the mouth's lower lip just over its top).

Coordinates: the pod's (u forward, v to the left, z up, the roof boss's root at the origin).

Run:  python x2201_cabin_blower.py     -> out/x2201_cabin_blower.stl, out/x2201_cabin_blower.png
      python x2201_cabin_blower.py 10  -> out/x2201_cabin_blower_back10.stl, .png: the bay 10 further back
      python x2201_cabin_blower.py 10 holes -> out/x2201_cabin_blower_back10_holes.stl, .png: no front slots, two holes
      python x2201_cabin_blower.py 10 tongue -> out/x2201_cabin_blower_back10_tongue.stl, .png: the plate wide, a tongue in front
      python x2201_cabin_blower.py cut -> out/x2201_cabin_blower_cut.stl, .png: the rails' outer edges cut in towards the back
"""

import os

import numpy as np
import trimesh
from manifold3d import Manifold

import x2201_cabin_pod as cab
import x2201_fpv_testplate as tp
import x2201_roof_pod as pod
from cad import OUT, box, cyl, preview
from x2201_roof_mount import BOSS_D, BOSS_L
from x2201_roof_vtx import VTX_H, VTX_W

FIT = 0.3
BL_W, BL_T = 20.0, 6.0          # the blower
MOUTH = 0.75                    # its mouth: this far in from each face (taken)
INTAKE = 2.5                    # over the blower, under the roof: its intake (as the old fan's)
BOSS_GAP = 0.75                 # the blower's mouth from the roof boss
FLOOR = 1.2
VTX_OVER = 0.75                 # the VTX's top over the mouth's lower lip
# The user, 2026-11-30: what is in the way underneath is the motor's plug (ZH 2.0) on the main board,
# under the middle: a way for it, as high as the face the VTX lies on, is enough
PLUG = (10.0, 8.0)              # that way: wide (about the car's middle), long: back from the front of the bay set
PLUG_AT = 10.0                  # this far back (the user: the version 10 back is the one to go by; the plug is where it is)
SEAT = 1.5                      # the frame the VTX lies on: this wide under its edges
LIP = (1.2, 1.5)                # at the VTX's outer edge: thick, high
SLOT_UNDER = 2.6                # the lead slots' sills under the VTX's top (as x2201_cabin_pod.py's came out)
TAB = (5.0, 1.5)                # over the blower's corners: legs, thick
LEADS = 8.0                     # the front wall stops this short of the blower's outer end: its leads
WALL_TOP = 0.75                 # the walls beside the channel: this far over the mouth's upper lip
# The user, 2026-11-30, from the first print ("fits, on the whole"): the walls beside the VTX's outer half
# and the front wall beside the blower need not be that high (the highest of it was x2201_roof_pod.py's
# arms' root, a 1 mm fin right across the front up to the roof: only the arms themselves are kept now);
# lower, and sloped into what stays high. Then, from the picture of that: the ends round, not cut at an
# angle; nothing on the walls' top edges; the blower's front wall as the camera's, one height.
LOW = 1.6                       # the low walls over the VTX's top: its tabs' tops
END = 3.0                       # the walls' ends: rounded over, this radius
RUN = 4.0                       # a wall's top from one height to another: over this much
KNEE = 4.0                      # where the blower's strut turns down into its web: rounded, this radius (the user)
ROUND = 1.2                     # the walls' upright outer corners
# The user, 2026-11-30: a further version of the short one, each side cut off at an angle: from a point
# on the rail's outer edge (marked on a picture: about this far behind the rail's front end, read off
# the picture, not measured) straight back to the outer end of the VTX's back wall; the other side likewise
CUT_FROM = 4.6
# The user, 2026-12-25, of the printed one: "it catches a little in front: 1-2 mm narrower in front is enough,
# the angle less". So the cut starts at the rail's very front end, already this far in on each side (2 mm in
# all), and runs to the same place at the back
CUT_FRONT = 1.0
# The user, 2026-11-30: a further version of the one 10 back: no front slots; two round holes instead,
# 5.5, no allowance. Given for the left one: its inner side 12.77 from the plate's side on the same line
# across, its back 29.12 from the plate's back edge on the same line along
POST_HOLE = 5.5
POST_IN, POST_BACK = 12.77, 29.12
POST_MOVE = 2.0                 # then (the user, 2026-12-01, arrows on a picture): the centres this far forward and inward, at 45 degrees
# The user, 2026-12-01: another version of the one 10 back, the plate like the character for "convex":
# as wide as it is at the back all the way forward to where the slots ended, no slots, and in front
# of that only a tongue in the middle with the front hole (its width read off a box on a picture)
TONGUE = 25.0
SHOULDER_BACK = 5.0             # the tongue version: the body ends this much further back than the old slot bottoms (the user)
# and on it (the user, 2026-12-01) a wall across, 4 high, bowed forward: its line given as distances forward
# from the plate's back edge (where the openings behind it begin): 31.84 at the plate's sides, 40.20 in the
# middle, and three more "from the side": 35.43, 36.15, 37.45, where across not said. Then: "work out a
# smooth one yourself; it is the lower edge of the car's windscreen": so one circular arc through the sides
# and the middle (the three then lie on it 6.9, 10.7 and 20.1 in from the side). The line is TAKEN as the
# wall's front face; its thickness is mine
WALL_H, WALL_T = 4.0, 1.5
WALL_SIDE, WALL_MID = 31.84, 40.20
SLOT_MORE = 4.0                 # the plate's two front slots (the shell's posts): this much further back, in the version cut at the sides only (the user, 2026-11-30)

half_u, pk, vc = pod.half_u, pod.pk, pod.vc
bl_in = BOSS_D / 2 + BOSS_GAP   # the blower's mouth, v
bl_out = bl_in + BL_W
bl_half = BL_W / 2 + FIT
bl_top = float(pod.top(np.array([BL_W / 2, -BL_W / 2]), bl_out).min()) - INTAKE
bl_bot = bl_top - BL_T
mouth_lo, mouth_hi = bl_bot + MOUTH, bl_top - MOUTH
vtx_top = mouth_lo + VTX_OVER
vtx_bot = vtx_top - VTX_H
vtx_in, vtx_out = -pod.win_in, -pod.win_out   # the VTX's window, v
z_low = vtx_bot - FLOOR         # the part's underside under the VTX
wall_top = mouth_hi + WALL_TOP
out = tp.W / 2 + cab.SIDE_EXT
z_top, z_bed, du = cab.z_top, cab.z_bed, cab.du


def along_v(pts, v0, v1):
    """A (u, z) outline from v0 to v1."""
    return Manifold.extrude(pod.poly(pts), v1 - v0).rotate([90, 0, 0]).translate([0, v1, 0])


def wall(u0, u1, top, z0):
    """A wall from u0 to u1, its top the (v, z) line given."""
    u0, u1 = sorted((u0, u1))
    return pod.across(list(top) + [(top[-1][0], z0), (top[0][0], z0)], u0, u1)


def round_end(v, z, sv, r, n=12):
    """A wall's end at v rounded over, its top at z: the quarter circle, from the end inwards (towards sv)."""
    return [(v + sv * r * (1 - np.cos(t)), z - r * (1 - np.sin(t))) for t in np.linspace(0, np.pi / 2, n + 1)]


def slope(v0, z0, v1, z1, n=12):
    """A wall's top from one height to another, eased."""
    return [(v0 + (v1 - v0) * t, z0 + (z1 - z0) * float(pod.ease(t))) for t in np.linspace(0, 1, n + 1)]


def upright_round(u, v, su, sv, z0, z1, r=ROUND):
    """What comes off an upright outer corner at (u, v), the part towards (-su, -sv), to round it."""
    (ua, ub), (va, vb) = sorted((u, u - su * r)), sorted((v, v - sv * r))
    return box(ua, va, z0, ub, vb, z1) - cyl(u - su * r, v - sv * r, z0 - 1, z1 + 1, r)


def ghosts(back=0.0):
    vtx = box(-VTX_W / 2, -vc - VTX_W / 2, vtx_bot, VTX_W / 2, -vc + VTX_W / 2, vtx_top).translate([-back, 0, 0])
    fan = box(-BL_W / 2, bl_in, bl_bot, BL_W / 2, bl_out, bl_top).translate([-back, 0, 0])
    # the roof's boss, anywhere the slot of x2201_cabin_pod.py let it be
    boss = Manifold.batch_hull([cyl(s * cab.BOSS_SLOT / 2 + cab.SLOT_FWD, 0, -BOSS_L - 0.5, 0, BOSS_D / 2 + FIT) for s in (1, -1)])
    return vtx, fan, boss


def part(back=0.0, cut=False, posts=False, tongue=False, v2=False):
    """back: the VTX's and the blower's bay this much further back (the user, 2026-11-30: a second
    version, 10 back; the feet and the plate where they are; then: the camera's arms back with it). The
    webs reach back under it; the roof's boss, which then stands over the bay's front wall, has its room
    cut out of that."""
    under = pod.under_top(-half_u - back, half_u, -out, out)
    lip_v = vtx_out - LIP[0]
    reach = pod.cheek_out + pod.ARM_FLARE
    b = Manifold()
    # the front and back walls. Beside the VTX's outer half low, level with the VTX's tabs, their outer ends
    # rounded over down to the lip; from there on one height, the blower's tabs', the front one the same
    # from the camera's slot to short of the blower's leads (the user: as the camera's wall, no steps)
    low, tab_top = vtx_top + LOW, bl_top + 0.15 + TAB[1]
    cam_in = -vc + pod.CAM_SLOT / 2
    v_end = bl_out - LEADS
    for s in (1, -1):
        rise = (cam_in - RUN - 1, cam_in - 1) if s > 0 else (vtx_in - 1.5 - RUN, vtx_in - 1.5)   # the front one's: in the camera's slot
        top = round_end(lip_v, low, 1, END) + slope(rise[0], low, rise[1], tab_top) + [(bl_in, tab_top)]
        b += wall(s * pk, s * half_u, top, z_low)
    for s in (1, -1):   # the back one as the front one (the user, 2026-11-30): nothing beside the blower's outer end
        b += wall(s * bl_half, s * half_u, [(bl_in, tab_top)] + round_end(v_end, tab_top, -1, END)[::-1], bl_bot - FLOOR)
    b += box(pk, bl_in, z_low, half_u, pod.cheek_out + pod.ARM_FLARE, bl_bot)  # the arms' root, down to their feet
    # the blower's floor; the step at its mouth and the floor on up to the VTX's top
    b += box(-half_u, bl_in, bl_bot - FLOOR, half_u, bl_out, bl_bot)
    # and a strut down and out to the web, which stands no higher than x2201_cabin_pod.py's did: the shell narrows above
    zw = pod.z_bot
    # (the user, 2026-11-30: the webs up from the rails' inner edges, not their outer ones)
    wf = pod.fan_out + cab.WEB
    b += pod.across([(wf, zw), (bl_out, bl_bot), (bl_out - 3, bl_bot), (bl_out - 3, bl_bot - FLOOR), (wf - cab.WEB, zw - 2.0), (wf, zw - 2.0)], -half_u, half_u)
    b += pod.across([(bl_in, mouth_lo), (vtx_in, vtx_top), (vtx_in, vtx_top - FLOOR), (bl_in, bl_bot - FLOOR)], -half_u, half_u)
    b += box(-half_u, vtx_in, z_low, half_u, vtx_in + FLOOR, vtx_top)
    # the VTX's frame, out to the web, open under its middle; the lip at its outer edge
    b += box(-half_u, lip_v, z_low, half_u, vtx_in + FLOOR, vtx_bot)
    b -= box(-pk + SEAT, vtx_out + SEAT, z_low - 1, pk - SEAT, vtx_in - SEAT, vtx_bot + 1)
    # (no lip now: the user, 2026-11-30: the car's shell is right there, outside the VTX)
    # over the VTX's top a tab at each corner towards the middle, as the blower's (the user, 2026-11-30:
    # held as the blower is, and only near the middle): it goes in inner edge first, under them, and
    # down behind the lip. Each stands on the wall beside it and on the inner wall's top
    leg, th = TAB[0], LOW - 0.15
    for su in (1, -1):
        u0, u1 = sorted((su * (pk + 0.5), su * (pk - leg)))
        b += box(u0, vtx_in, vtx_top - 0.1, u1, vtx_in + FLOOR, vtx_top + 0.2)
        b += box(u0, vtx_in - leg, vtx_top + 0.15, u1, vtx_in + FLOOR, vtx_top + 0.15 + th)   # square, not the blower's triangle: more of it on the VTX (the user)
    # the tabs over the blower's corners
    # over its two inner corners: the back one a triangle as before, the front one square (the user)
    leg, th = TAB
    tab = pod.poly([(-bl_half - 0.5, bl_in), (-bl_half + leg, bl_in), (-bl_half - 0.5, bl_in + leg + 0.5)])
    b += Manifold.extrude(tab, th).translate([0, 0, bl_top + 0.15])
    b += box(bl_half - leg, bl_in, bl_top + 0.15, bl_half + 0.5, bl_in + leg, bl_top + 0.15 + th)
    for su in (1, -1):
        b -= upright_round(su * half_u, lip_v, su, -1, vtx_bot, 10)
    b -= upright_round(-half_u, v_end, -1, 1, bl_bot, 10) + upright_round(half_u, v_end, 1, 1, bl_bot, 10)
    # the lead slots: the camera's in front, the antenna's behind
    sill = vtx_top - SLOT_UNDER
    cam_slot = pod.slot(-vc - pod.CAM_SLOT / 2, -vc + pod.CAM_SLOT / 2, pk - 0.1 - back, half_u + 8, sill)
    b = b.translate([-back, 0, 0]) ^ under
    b -= cam_slot + pod.slot(-vc - pod.ANT_SLOT / 2, -vc + pod.ANT_SLOT / 2, -half_u - 1 - back, -pk + 0.1 - back, sill)
    # The user, 2026-12-01: the VTX is slid in from outside with its antenna and the camera's ribbon on it,
    # and those two slots were for them: so both walls, from their slots out to their ends, no higher than the slots' sills
    b -= box(-half_u - 1 - back, lip_v - 1, sill, half_u + 1 - back, -vc, 100)
    # the arms, and no more of x2201_roof_pod.py's front wall than they stand on
    # (their root, in the wall, no higher than the wall: it stood 0.1 over it; the user: level)
    arms = (pod.arms() ^ box(0, -reach, -100, 100, reach, 100)) - box(0, -reach - 1, tab_top, half_u, reach + 1, 100)
    if back:   # the roof's boss stays where it is: its room out of the bay's front wall and the arms' root
        arms = arms.translate([-back, 0, 0]) ^ pod.under_top(-half_u - back, pod.pivot_u + pod.eye_r, -reach, reach, scan=True)
        room = Manifold.batch_hull([cyl(s * cab.BOSS_SLOT / 2 + cab.SLOT_FWD, 0, -BOSS_L - 1.0, 10, BOSS_D / 2 + FIT + 0.3) for s in (1, -1)])
        b, arms = b - room, arms - room
    b += arms - cam_slot
    b -= box(half_u - PLUG_AT - PLUG[1], -PLUG[0] / 2, z_low - 1, half_u - PLUG_AT + 0.5, PLUG[0] / 2, vtx_bot)   # the plug's way: where the plug is, back or not

    # the plate, its rails and feet, and a web up from each rail's outermost edge to the floors
    front = du + tp.x0 + 3
    yc = tp.W / 2 - tp.SHELL_POST_IN + tp.SHELL_POST / 2
    xe = du + tp.x0 + tp.LEN - tp.NOSE + tp.NOSE * np.sqrt(1 - (yc / (tp.W / 2)) ** 2) - tp.SLOT_DEEP + tp.SLOT_W / 2   # the slots' round ends' centres
    if tongue:
        us, w, r = xe - tp.SLOT_W / 2 - SHOULDER_BACK, TONGUE / 2, 2.0
        full = tp.plate().hull().translate([du, 0, z_bed])
        b += full ^ box(us - 1, -w, -100, 200, w, 100)
        b += Manifold.extrude(pod.rounded(du + tp.x0, -out, us, out, r), tp.T).translate([0, 0, z_bed])
        for sv in (1, -1):   # the tongue's root, filleted
            va, vb = sorted((sv * w, sv * (w + r)))
            b += (box(us - 0.01, va, z_bed, us + r, vb, z_top) - cyl(us + r, sv * (w + r), z_bed - 1, z_top + 1, r)) ^ full
        sag = WALL_MID - WALL_SIDE
        R = (out ** 2 + sag ** 2) / (2 * sag)
        vs = np.linspace(-out, out, 121)
        us_ = du + tp.x0 + WALL_MID - R + np.sqrt(R ** 2 - vs ** 2)
        b += Manifold.extrude(pod.poly(list(zip(us_, vs)) + list(zip(us_[::-1] - WALL_T, vs[::-1]))), WALL_H + 0.1).translate([0, 0, z_top - 0.1])
    else:
        b += (tp.plate().hull() if posts else tp.plate()).translate([du, 0, z_bed])   # its hull: no slots (its holes are cut again below)
    for (v0, v1), (r0, r1), zt in (((pod.fan_out, wf), (pod.fan_out, out), pod.z_bot),
                                   ((lip_v, lip_v + cab.WEB), (-out, vtx_out + cab.WEB), vtx_bot)):
        # the second generation's (the user, 2026-12-15): the feet forward by their own length, and nothing under
        # the bay behind them (cut below, once the webs are on)
        f0 = du + tp.x0 - cab.FOOT_GAP if v2 else -half_u
        b += Manifold.extrude(pod.rounded(f0, r0, du + tp.x0 + cab.RAIL_ON, r1, 2.0), tp.T).translate([0, 0, z_bed])
        b += Manifold.extrude(pod.rounded(f0, r0, f0 + du + tp.x0 - cab.FOOT_GAP + half_u, r1, 2.0), cab.FOOT + 0.1).translate([0, 0, z_bed - cab.FOOT])
        # nothing of a web hangs (the user, 2026-11-30): under it the rail and the foot are square at the back,
        # not rounded away from under its corner; and the VTX's web is under the frame's very edge
        for u1, z0, z1 in () if v2 else ((du + tp.x0 + cab.RAIL_ON, z_bed, z_bed + tp.T), (du + tp.x0 - cab.FOOT_GAP, z_bed - cab.FOOT, z_bed + 0.1)):
            b += box(-half_u, v0 if v0 < 0 else r0, z0, u1 - 2.0, r1 if v0 < 0 else v1, z1)
        rib = zt - 1.5   # behind the feet the web is a bracket: up at 45 degrees, then a rib under the bay
        behind = [(-half_u - min(back, rib - z_bed), rib), (-half_u - back, rib), (-half_u - back, zt)] if back else [(-half_u, zt)]
        b += along_v([(-half_u, z_bed)] + behind + [(half_u, zt), (front, z_top), (front, z_bed)], v0, v1)
    if v2:   # all of it under the bay, behind the feet: only what is no lower than the bay's own underside stays
        b -= box(-200, -200, -100, du + tp.x0 - cab.FOOT_GAP, 200, z_low)
    if v2 and back:   # (not back, the bay still stands on the webs, over the feet)
        # and so the bay hung by two thin ribs: the user, 2026-12-15: "the joint may stand higher". Each web
        # up in front of the bay to the bay's front wall: on the VTX's side as high as that wall's lowered
        # end
        ua, uf = pk - back, half_u - back
        b += along_v([(ua, z_low), (ua, sill), (uf, sill), (half_u, vtx_bot), (half_u, z_low)], lip_v, lip_v + cab.WEB)
        # the blower's side not a wall stood on the strut (the user: out of keeping), but the strut itself run on
        # forward, leaning as it leans, and narrowing down to the web's top
        strut = [(wf, zw), (bl_out, bl_bot), (bl_out - 3, bl_bot), (bl_out - 3, bl_bot - FLOOR), (wf - cab.WEB, zw - 2.0), (wf, zw - 2.0)]
        b += Manifold.batch_hull([pod.across(strut, uf - 0.5, uf), box(half_u - 0.5, wf - cab.WEB, zw - 2.0, half_u, wf, zw)])
        b -= box(-200, -200, -100, du + tp.x0 - cab.FOOT_GAP, 200, z_low)   # again: the strut run forward hung 0.45 under it
    # the strut's knee, outside
    P, d1 = np.array([wf, zw]), np.array([0.0, -1.0])
    d2 = np.array([bl_out - wf, bl_bot - zw]) / np.hypot(bl_out - wf, bl_bot - zw)
    half = np.arccos(d1 @ d2) / 2
    t, bis = KNEE / np.tan(half), (d1 + d2) / np.linalg.norm(d1 + d2)
    c = P + bis * KNEE / np.sin(half)
    a1, a2 = (np.arctan2(*(P + t * d - c)[::-1]) for d in (d1, d2))
    arc = [tuple(c + KNEE * np.array([np.cos(a), np.sin(a)])) for a in np.linspace(a1, a2, 17)]
    b -= pod.across([tuple(P + 0.01 * (d1 + d2) * -1)] + arc, -half_u - back - 1, half_u + 0.01)
    if cut:   # each side: the rail and the foot, from the rail's outer edge in to the web's outer face at the back
        us = du + tp.x0 + cab.RAIL_ON + 0.1
        for sv, ve in ((-1, -wf), (1, wf)):   # the VTX's side at the blower's angle (the user: it was cut more)
            pts = [(us, sv * (out - CUT_FRONT)), (-half_u, ve), (-half_u - 5, ve), (-half_u - 5, sv * (out + 5)), (us, sv * (out + 5))]
            b -= Manifold.extrude(pod.poly(pts[::-sv]), 60).translate([0, 0, -40])
    b ^= box(-200, -out, -100, 200, out, 100)
    for y in (yc, -yc) if cut else ():   # (that version only) the slots of x2201_fpv_testplate.py, their round ends further back
        b -= cyl(xe - SLOT_MORE, y, z_bed - 1, z_top + 1, tp.SLOT_W / 2) + box(xe - SLOT_MORE, y - tp.SLOT_W / 2, z_bed - 1, xe + 1, y + tp.SLOT_W / 2, z_top + 1)
    if posts:
        for sv in (1, -1):
            m = POST_MOVE / np.sqrt(2)
            b -= cyl(du + tp.x0 + POST_BACK + POST_HOLE / 2 + m, sv * (tp.W / 2 - POST_IN + POST_HOLE / 2 - m), z_bed - 1, z_top + 1, POST_HOLE / 2)
    for (u, v), d in cab.holes():
        b -= cyl(u, v, z_bed - 1, z_top + 1, d / 2)
    return b


if __name__ == "__main__":
    import sys

    args = sys.argv[1:]
    cut, posts, tongue, v2 = "cut" in args, "holes" in args, "tongue" in args, "v2" in args
    back = float(next((a for a in args if a not in ("cut", "holes", "tongue", "v2")), 0))
    name = "x2201_cabin_blower" + (f"_back{back:g}" if back else "") + ("_cut" if cut else "") + ("_holes" if posts else "") + ("_tongue" if tongue else "") + ("_v2" if v2 else "")
    b = part(back, cut, posts, tongue, v2)
    vtx, fan, boss = ghosts(back)
    cam = pod.camera().translate([-back, 0, 0])
    print(f"VTX into the part {(b ^ vtx).volume():.2f} mm3, blower {(b ^ fan).volume():.2f}, camera {(b ^ cam).volume():.2f}, "
          f"the boss's room {(b ^ boss).volume():.2f}")
    tilts = [t for t in range(-15, 16) if (b ^ pod.camera(t).translate([-back, 0, 0])).volume() < 0.01]
    print(f"camera tilts clear: {tilts[0]} .. {tilts[-1]} deg")
    print(f"blower {bl_bot:.2f} .. {bl_top:.2f}, its mouth {mouth_lo:.2f} .. {mouth_hi:.2f}, at v {bl_in:.2f}; VTX {vtx_bot:.2f} .. {vtx_top:.2f} "
          f"({-0.5 - vtx_top:.1f} under the roof); underside {z_low:.2f} (the old pod's {pod.z_bot:.2f}), {z_low - z_top:.1f} over the plate's top")
    uu, vv = np.meshgrid(np.linspace(-BL_W / 2, BL_W / 2, 9) - back, np.linspace(bl_in, bl_out, 9))
    over = pod.top(uu, vv) - bl_top
    uu, vv = np.meshgrid(np.linspace(-VTX_W / 2, VTX_W / 2, 9) - back, -vc + np.linspace(-VTX_W / 2, VTX_W / 2, 9))
    print(f"the roof's limit over the blower {over.min():.2f} .. {over.max():.2f} (INTAKE {INTAKE}), over the VTX {(pod.top(uu, vv) - vtx_top).min():.2f} at the least")
    mesh = b.translate([0, 0, cab.FOOT - z_bed]).to_mesh()
    tm = trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=False)
    tm.export(os.path.join(OUT, name + ".stl"))
    print(f"printed {' x '.join('%.1f' % e for e in tm.extents)} mm, watertight {tm.is_watertight}, "
          f"{len(b.decompose())} piece(s), {b.volume() / 1000:.1f} cm3")
    grey, dark, blue, red = (0.62, 0.66, 0.72), (0.15, 0.16, 0.18), (0.3, 0.45, 0.8), (0.8, 0.3, 0.3)
    full = [(b, grey), (vtx, dark), (fan, blue), (cam, dark), (boss, red)]
    slab = box(-3 - back, -100, -100, 3 - back, 100, 100)
    preview([("from the front left", [(b, grey)], 35, -60),
             ("from the back right", [(b, grey)], 35, 120),
             ("from above (nose to the right)", [(b, grey)], 90, -90),
             ("with the VTX, blower, camera, the boss's room", full, 35, -60),
             ("from the side, with them", full, 0, -90),
             ("cut across the car, from the back", [(b ^ slab, grey), (vtx ^ slab, dark), (fan ^ slab, blue)], 0, 180)],
            os.path.join(OUT, name + ".png"))
