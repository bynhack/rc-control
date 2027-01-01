"""Instrument cluster for the P4 display, screwed to the top of a MOZA wheel
base, behind the steering wheel. Grown from kids_dock.py: the board is held the
way it is there, and so is the speaker: under the screen, nearly flat, its face
down and forward.

  p4_cluster_front.stl  the kids' screen shell and the front frame in one: the
                        board drops in from the front and is screwed from the
                        back through its own standoffs; the bottom edge closes
                        the flex notches from the front; the hood grows out of
                        it towards the driver. Prints on its back, hood up.
  p4_cluster_body.stl   housing behind the screen and the foot under it, one
                        piece: the foot is as narrow as the old stand where it
                        sits on the MOZA and flares at 45 degrees to the full
                        width. Speaker (100 x 45 x 21) in the foot, grille in
                        its front. Prints upright.

Order: board into the front (4x M2.5 countersunk from its back); body onto the
MOZA (2x M3 x 6 and washers, through the open front), speaker onto its fins
(2x M2.5 x 8 self-tapping + washers at its ends); wires; front against the body
(4x M2.5 x 12 socket heads from the front).

Coordinates as in kids_dock.py: x right, y back, z up, u along the face from
z = 0, d behind it. The MOZA's top is at z = BOT, LIFT below.

Run:  python p4_cluster.py   -> out/p4_cluster_*.stl, out/p4_cluster_preview.png
"""

import math
import os

import numpy as np
from manifold3d import CrossSection, FillRule, JoinType, Manifold, OpType

import kids_dock as k
from cad import OUT, box, cyl, preview, rbox, to_trimesh
from kids_dock import C, P, S, XC, X_HALF, Y0, SHELL_H, face_box, on_face, prism
from p4_case import (BUTTONS_Y, PCB_DY, PCB_H, FIT, FPC_DEEP, FPC_OUT, FPC_SIDE, FPC_X, GH, GW, HOLE_X, HOLE_Y, PH_WIN, PIN12_WIN, SMA_HOLE,
                     STANDOFF_HEAD, STANDOFF_HOLE, SWITCH_Y, TF_SIDE, TF_X, UART_C_Y, USB_A_Y, USB_C_Y, USBC_PLUG, board, ccw, keep,
                     pin12_plugs)

# ---- face ----------------------------------------------------------------------
POCKET_U = 9.6  # the kids' shell would start here: as low as the 12-pin plugs behind the board allow
PF = 0.25
SIDE, TOP = 6.1, 1.0  # frame beside and above where that shell ends
SPLIT = k.tray_top  # front / body joint: the board's back plate sits on the body
LIP_T = 2.4  # the frame stands this far in front of the old shell's edge
HOOD = 18.0  # hood in front of the glass, at the top
HOOD_U = 30.0  # it starts growing here
HOOD_T = 2.4
CORNER_R, EDGE_R = 14.0, 4.0
WALL, PLATE, FLOOR, CAP = 2.4, 3.0, 3.0, 3.0
TOP_DEPTH = 24.0
LEAN = 0.0948

pocket_hw = X_HALF + PF
pocket_h = SHELL_H + 2 * PF
HW = pocket_hw + SIDE
L = POCKET_U + pocket_h + TOP
shell_u = POCKET_U + PF
top_rear = P(L, TOP_DEPTH)

SPK_SLOT = (48.0, 37.0)  # the SPK socket with room to spare, from the frame's edge
RING_X = pocket_hw + 1.2
RING_US = (POCKET_U + 7.0, shell_u - Y0 + 67.5)  # clear of the ports on the left
PILOT = 1.05  # M2.5 self-tapping
CLEAR = 1.45
HEAD_R = 2.5  # M2.5 socket head

# ---- foot ------------------------------------------------------------------------
LIFT = 32.0  # the screen this much higher: the speaker passes under the 12-pin plugs
BOT = -LIFT
FOOT_HW = 55.0  # half width on the MOZA, as the old stand
NECK_Y = SPLIT / S  # the foot's front, where the front's back edge comes down
SCREW_X = 35.0  # the MOZA's M3 holes, 70 apart
SCREW_Y = NECK_Y + 23.0  # as far behind the front as in the old stand

# ---- speaker: the kids' one, lying as it does there --------------------------------
SPK_L, SPK_W, SPK_D = k.SPK_L, k.SPK_W, k.SPK_D
a_w, a_d = np.array(k.a_w), np.array(k.a_d)  # its face front to back; from the face to its back
SPK_A = np.array((NECK_Y + 9.0, BOT + FLOOR + 3.0 + SPK_W * math.sin(k.SPK_TILT)))  # front edge of its face
SPK_SCREW = (SPK_L / 2 + 3.6, 24.0)  # x, and along its width
SMA_X, SMA_Z = 72.0, 74.0

to_u = lambda y: shell_u + y - Y0


def add(parts):
    return Manifold.batch_boolean(parts, OpType.Add)


def rear_y(z, inset=0.0):
    return top_rear[0] + (top_rear[1] - z) * LEAN - inset * math.hypot(1, LEAN)


def outline(inset=0.0):
    r, t, h = CORNER_R - inset, L - CORNER_R, HW - CORNER_R
    parts = [CrossSection.circle(r).translate([x, t]) for x in (-h, h)]
    parts += [CrossSection.circle(0.05).translate([x, -90]) for x in (-(HW - inset), HW - inset)]
    return Manifold.extrude(CrossSection.batch_hull(parts), 300).translate([0, 0, -200])


def outer():
    """The whole outside; in front it runs on past the hood."""
    prof = ccw([P(-90, -60), P(L, -60), top_rear, (rear_y(-60), -60)])
    inner = CrossSection([prof], FillRule.NonZero).offset(-EDGE_R, JoinType.Miter)
    balls = []
    for poly in inner.to_polygons():
        for y, z in np.asarray(poly):
            balls += [Manifold.sphere(EDGE_R, 48).translate([x, float(y), float(z)]) for x in (-(HW - EDGE_R), HW - EDGE_R)]
    return Manifold.batch_hull(balls) ^ on_face(outline()) ^ flare()


def flare(inset=0.0):
    """The foot's sides: 45 degrees out from FOOT_HW at the MOZA."""
    w = FOOT_HW - inset * math.sqrt(2)
    tri = CrossSection([ccw([(-w - 250, BOT + 250), (-w, BOT), (w, BOT), (w + 250, BOT + 250)])])
    return Manifold.extrude(tri, 800).rotate([90, 0, 0]).translate([0, 400, 0])


def slab(d0, d1):
    return face_box(-300, 300, -100, 300, d0, d1)


def ring_screws():
    return [(s * RING_X, u) for s in (-1, 1) for u in RING_US]


def front():
    """The kids' shell (kids_dock.shell) and the frame round it, in one piece."""
    whole = outer()
    out = whole ^ slab(-LIP_T, SPLIT)
    # Hood: the outline's wall, its front edge an ease-in curve up the sides.
    us = np.linspace(HOOD_U, L + 1, 40)
    f = (us - HOOD_U) / (L + 1 - HOOD_U)
    edge = [(float(u), float(LIP_T + (HOOD - LIP_T) * (3 * t * t - 2 * t**3))) for u, t in zip(us, f)]
    prof = [P(HOOD_U, -LIP_T + 0.5)] + [P(u, -n) for u, n in edge] + [P(L + 1, -LIP_T + 0.5)]
    out += (whole ^ prism(prof, -HW - 1, HW + 1)) - on_face(outline(HOOD_T))

    # The rest in board coordinates, x centred, z from the back plate's outside.
    z0, z1, zb = k.PLATE, k.tray_top, k.pcb_back
    cuts = [rbox(-XC - FIT, -FIT, z0, GW + 2 * FIT, GH + 2 * FIT, 60, 1.0)]  # the glass, open to the front
    # Back plate: open in the middle, windows for the sockets along the edges, the standoffs' screws.
    bx0, by0, bx1, by1 = k.BACK_OPEN
    cuts.append(box(bx0 - XC, by0, -1, bx1 - XC, by1, z0 + 1))
    x0, y0, x1, y1 = PH_WIN
    cuts.append(box(x0 - XC, y0, -1, x1 - XC, y1, z0 + 1))
    for x0, x1 in PIN12_WIN:
        cuts.append(box(x0 - XC, 1.5, -1, x1 - XC, 13.0, z0 + 1))
    sink = STANDOFF_HEAD / 2 - STANDOFF_HOLE / 2
    for x in HOLE_X:
        for y in HOLE_Y:
            cuts.append(cyl(x - XC, y, -1, z0 + 1, STANDOFF_HOLE / 2))
            cuts.append(cyl(x - XC, y, -1, sink, STANDOFF_HOLE / 2 + sink + 1, STANDOFF_HOLE / 2))
    # Flex notches, closed from the front; the TF slot, out under the chin in front of the foot.
    for x0, x1 in FPC_X:
        cuts.append(box(x0 - FPC_SIDE - XC, -FIT - FPC_OUT - FPC_DEEP, zb - 1, x1 + FPC_SIDE - XC, 1, z1 - k.FPC_COVER_T))
    cuts.append(box(TF_X[0] - TF_SIDE - XC, -40, z0 + 1, TF_X[1] + TF_SIDE - XC, 1, zb + 0.3))
    # SPK socket on the board's back, at its top edge: a window in the plate like the 12-pin ones, as far from the board's
    # edge. Measured on the printed frame, from its right edge as the driver sees it.
    x0, x1 = (HW - d for d in SPK_SLOT)
    cuts.append(box(x0, by1 - 1, -1, x1, PCB_DY + PCB_H - 0.5, z0 + 1))
    # RESET / BOOT on the right: reached from behind with the front off.
    cuts.append(box(XC - 1, BUTTONS_Y[0], -1, X_HALF - 0.5, BUTTONS_Y[1], zb + 1))
    # Ports on the left: the sockets' windows inside, rounded openings outside.
    w, h = USBC_PLUG
    for y in (UART_C_Y, USB_C_Y):
        cuts.append(box(-X_HALF, y - w / 2, k.USBC_Z - h / 2, -XC + 1, y + w / 2, k.USBC_Z + h / 2))
    for y, h in ((USB_A_Y, 15.5), (SWITCH_Y, 10.0)):
        cuts.append(box(-X_HALF, y - h / 2, z0, -XC + 1, y + h / 2, zb + 1))

    def pill(y0, y1, za, zc):
        r = (zc - za) / 2
        rod = Manifold.cylinder(HW - XC + 1, r, r, 48).rotate([0, 90, 0])
        return Manifold.batch_hull([rod.translate([-HW - 1, y, (za + zc) / 2]) for y in (y0 + r, y1 - r)])

    cuts.append(pill(UART_C_Y - 6.75, USB_A_Y + 8.25, z0 - 0.4, zb + 3.2))
    cuts.append(pill(SWITCH_Y - 5.5, SWITCH_Y + 5.5, z0 - 0.4, zb + 1.4))
    out -= dock(add(cuts))
    for x, u in ring_screws():
        out -= on_face(cyl(x, u, -SPLIT - 1, 60, CLEAR) + cyl(x, u, -SPLIT + 5.0, 60, HEAD_R))
    return out ^ box(-300, -300, 0.4, 300, 300, 300)


def spk_box(x0, x1, w0, w1, t0, t1):
    """Box in the speaker's frame: w along its width, front to back, t up from its face."""
    return prism([tuple(SPK_A + a_w * w + a_d * t) for w, t in ((w0, t0), (w1, t0), (w1, t1), (w0, t1))], x0, x1)


def speaker():
    return spk_box(-SPK_L / 2, SPK_L / 2, 0, SPK_W, 0, SPK_D)


def rear_hole(x, z, r):
    return Manifold.cylinder(12, r, r, 24).rotate([-90, 0, 0]).translate([x, rear_y(z) - 8, z])


def body():
    whole = outer() ^ slab(SPLIT, 300) ^ box(-300, NECK_Y, BOT, 300, 300, 300)
    big = CrossSection.square([600, 600]).translate([-300, -300])
    plate_back = SPLIT + PLATE
    q = P(L - CAP, plate_back)
    room = (big ^ keep(P(0, plate_back), (S, -C)) ^ keep((0, BOT + FLOOR), (0, 1)) ^ keep((NECK_Y + WALL, 0), (1, 0)) ^ keep((rear_y(0, WALL), 0), (-1, -LEAN))
            ^ keep(P(L - CAP, 0), (-C, -S)) ^ keep(q, (-1, -1)))  # the last: a 45 degree ceiling, prints without support
    hollow = Manifold.extrude(room, 2 * (HW - WALL)).transform([[0, 0, 1, -(HW - WALL)], [1, 0, 0, 0], [0, 1, 0, 0]])
    out = whole - (hollow ^ on_face(outline(WALL)) ^ flare(WALL))
    hw = pocket_hw - 3.0
    out -= face_box(-hw, hw, POCKET_U + 3.0, L - CAP, SPLIT - 1, plate_back + 0.1)
    inside = []
    # Bosses for the front's screws.
    for x, u in ring_screws():
        boss = on_face(cyl(x, u, -SPLIT - 12.0, -SPLIT, 3.6))
        y, z = P(u, SPLIT + 12.0)  # its far end grows out of the side wall, nothing starts in mid-air
        sx = math.copysign(HW - 1.0, x)
        inside.append(Manifold.batch_hull([boss, box(sx - 0.5, y - 5, z - 16, sx + 0.5, y, z - 15)]))
    # Speaker: fins under its ends with a low stop in front and behind, posts beside it for the screws.
    for s in (-1, 1):
        fin = [SPK_A + a_w * w + a_d * t for w, t in ((-2.8, 4), (-0.4, 4), (-0.4, -0.1), (SPK_W + 0.4, -0.1), (SPK_W + 0.4, 10), (SPK_W + 2.8, 10))]
        fin = [tuple(q) for q in fin] + [(fin[-1][0], BOT), (fin[0][0], BOT)]
        x0, x1 = sorted((s * 45.5, s * 48.5))
        inside.append(prism(fin, x0, x1))
        q = SPK_A + a_w * SPK_SCREW[1] + a_d * (SPK_D - 0.3)
        x0, x1 = sorted((s * (SPK_L / 2 + 0.4), s * (SPK_L / 2 + 40)))
        inside.append(box(x0, q[0] - 4.5, BOT, x1, q[0] + 4.5, q[1]))
    out += add(inside) ^ whole
    cuts = []
    for x, u in ring_screws():
        cuts.append(on_face(cyl(x, u, -SPLIT - 9.5, 1, PILOT)))
    q = SPK_A + a_w * SPK_SCREW[1] + a_d * SPK_D
    for s in (-1, 1):
        cuts.append(cyl(s * SPK_SCREW[0], q[0], q[1] - 10, q[1] + 5, PILOT))
        cuts.append(cyl(s * SCREW_X, SCREW_Y, BOT - 1, BOT + FLOOR + 1, 1.7))
    # Grille in the foot's front: the sound comes out under the speaker.
    for i, z in enumerate(np.arange(BOT + 6.0, -4.0, 3.2)):
        n = 27 if i % 2 == 0 else 26
        cuts += [Manifold.cylinder(WALL + 2, 0.95, 0.95, 20).rotate([-90, 0, 0]).translate([(j - (n - 1) / 2) * 3.6, NECK_Y - 1, float(z)])
                 for j in range(n)]
    # Rear: vents, the antenna jack.
    for j in range(-7, 8):
        cuts.append(Manifold.batch_hull([rear_hole(j * 7.0, z, 1.3) for z in (48.0, 80.0)]))
    cuts.append(rear_hole(SMA_X, SMA_Z, SMA_HOLE / 2))
    return out - add(cuts)


def dock(m):
    """Board-coordinate part (x already centred) -> its place."""
    return on_face(m.translate([0, shell_u - Y0, -k.tray_top]))


def placed_board():
    return dock(board().translate([-XC, 0, -k.BACK_THIN]))


def flat_on(m):
    b = m.bounding_box()
    return m.translate([0, 0, -b[2]])


def unface(m):
    return m.transform([[1, 0, 0, 0], [0, C, S, 0], [0, -S, C, 0]])


if __name__ == "__main__":
    fr, bd = front(), body()
    scr, spk = placed_board(), speaker()
    plugs = dock(pin12_plugs(20.0).translate([-XC, 0, 0]))
    fl = BOT + FLOOR
    heads = add([cyl(s * SCREW_X, SCREW_Y, fl, fl + 3.5, 3.5) for s in (-1, 1)])
    keys = add([cyl(s * SCREW_X, SCREW_Y, fl, 150, 3.5) for s in (-1, 1)])
    q = SPK_A + a_w * SPK_SCREW[1] + a_d * SPK_D
    wash = add([cyl(s * SPK_SCREW[0], q[0], q[1] + 0.3, q[1] + 2.8, 3.5) for s in (-1, 1)])
    print("speaker screw access x body", round((add([cyl(s * SPK_SCREW[0], q[0], q[1] + 0.3, 150, 3.5) for s in (-1, 1)]) ^ bd).volume(), 2))
    sma = Manifold.cylinder(12, 4.7).rotate([90, 0, 0]).translate([SMA_X, rear_y(SMA_Z, WALL) - 0.5, SMA_Z])
    named = {"front": fr, "body": bd, "screen": scr, "speaker": spk, "plugs": plugs, "M3 heads": heads, "spk washers": wash, "SMA": sma}
    names = list(named)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = (named[a] ^ named[b]).volume()
            if v > 0.01:
                print(f"CLASH {a} x {b}: {v:.2f} mm3")
    print("hex key x body:", round((keys ^ bd).volume(), 2))
    out_dir = np.array([0, S, -C])
    for t in (2, 8, 16, 30):  # the front comes off forwards with the board, the board out of it
        off = (-out_dir * t).tolist()
        print("front off", t, round(((fr + scr).translate(off) ^ bd).volume(), 2), " board out", round((scr.translate(off) ^ fr).volume(), 2))
    # The speaker goes in: lowered from the opening, then down onto the fins.
    for dy, dz in ((0, 3), (-2, 10), (-4, 20), (-12, 35), (-24, 50), (-50, 60)):
        print("speaker in", dy, dz, round((speaker().translate([0, dy, dz]) ^ bd).volume(), 1))
    z = [P(to_u(y), 0)[1] for y in (0, GH)]
    bb = (fr + bd).bounding_box()
    print(f"glass over the MOZA {z[0]+LIFT:.1f}..{z[1]+LIFT:.1f}; w {bb[3]-bb[0]:.1f} d {bb[4]-bb[1]:.1f} (y {bb[1]:.1f}..{bb[4]:.1f}) h {bb[5]-BOT:.1f}")
    # Trial piece for the MOZA's holes: the body's lowest 5 mm, full floor thickness, so the M3 length is tried too.
    trial = bd ^ box(-300, -300, BOT - 1, 300, 300, BOT + 5.0)
    prints = {"front": flat_on(unface(fr)), "body": flat_on(bd), "trial": flat_on(trial)}
    for n, m in prints.items():
        tm = to_trimesh(m)
        nz, a, cz = tm.face_normals[:, 2], tm.area_faces, tm.triangles_center
        low = (nz < -math.sin(math.radians(46))) & (cz[:, 2] > 0.3)
        b = m.bounding_box()
        print(n, "size", [round(b[i + 3] - b[i], 1) for i in range(3)], f"{m.volume()/1000:.0f} cm3 pieces {len(m.decompose())} watertight {tm.is_watertight} overhang {a[low].sum():.0f} mm2")
        for z0 in range(0, 140, 10):
            q = low & (cz[:, 2] >= z0) & (cz[:, 2] < z0 + 10)
            if a[q].sum() > 30:
                print(f"   z{z0}: {a[q].sum():.0f} mm2 x {cz[q,0].min():.0f}..{cz[q,0].max():.0f} y {cz[q,1].min():.0f}..{cz[q,1].max():.0f}")
        tm.export(os.path.join(OUT, f"p4_cluster_{n}.stl"))
    # Reference parts, in assembly position, for the Blender preview (not printed).
    refs = {"screen": scr, "speaker": spk, "plugs": plugs, "m3_heads": heads, "sma": sma}
    for n, m in refs.items():
        to_trimesh(m).export(os.path.join(OUT, f"p4_cluster_ref_{n}.stl"))
    # Printed parts in assembly position too (the prints above are laid flat).
    for n, m in {"front": fr, "body": bd}.items():
        to_trimesh(m).export(os.path.join(OUT, f"p4_cluster_asm_{n}.stl"))
    dark, grey, red, blk = (.25, .26, .28), (.5, .53, .57), (.8, .15, .15), (.08, .09, .11)
    allp = [(fr, dark), (bd, grey), (scr, blk)]
    back = lambda m, t: m.translate((-out_dir * t).tolist())
    preview([
        ("driver's view", allp, 18, -90), ("front left", allp, 22, -125),
        ("back right", allp, 22, 55),
        ("exploded", [(back(fr, 60), dark), (back(scr, 120), blk), (bd, grey), (spk.translate([0, 0, 0]), (.9, .6, .2))], 25, -140),
        ("body, from the front", [(bd, grey), (spk, (.9, .6, .2)), (heads, red)], 40, -90),
        ("section x = -35", [(m ^ box(-35.01, -300, -100, 300, 300, 300), c) for m, c in allp + [(spk, (.9, .6, .2)), (plugs, (.2, .6, .9)), (heads, red)]], 0, 180),
    ], os.path.join(OUT, "p4_cluster_preview.png"))
