"""Test plate for the FPV mount's new fixing: the chassis' second boss and post pair.

The pair sits on the same level as the main board's (x2201_datum.py) and has the same parts: an M2
screw boss (4.95 across) and a locating post (5.0 across, 3.5 pin on top). Measured 2026-11-24, from
above with the nose forward: the screw boss at the back right, the post at the front left. Calipers
over the outsides of the two (boss 4.95, post 5.0 across: 4.98 of radii): 16.8 front to back, 11.8
across, so the centres are 11.82 and 6.82 apart, 13.65 straight (measured 13.6).

The second version (2026-11-25, the user): flat, nothing on top. From the first plate (the FPV mount's
footprint, 52 wide, 43.1 long, the pair in its middle): 7 off the back, 25 more to the front, 63 wide.
A second screw boss further forward, on the same fore and aft line as the first.

The third (2026-11-25, the user): the two screw bosses are on the car's centre line, 45 between
centres, and the plate goes by them: its middle on their line. The post's hole is left out (the user
drills it by hand); the bosses first, the rest round them later.

The fourth (2026-11-25, the user, from the third's print): the front boss 1 further forward (46), and
the post's hole back in: 6.8 off the bosses' line, to the left (as the first measurement: 6.82), 20
from the plate's back edge (11.9 forward of the back boss; the first measurement gave 11.82).

The fifth (2026-11-25, the user, from the fourth's print): through the front hole, its front edge is
1.72 ahead of the front edge of the boss's own bore. Lined up it would be 1.4 - 0.8 = 0.6 (a 1.6 bore
taken for M2): the hole is 1.1 too far forward. The user, looking at it: 1.6 at least. 46 - 1.6 = 44.4.

The sixth (2026-11-25, the user): the front end an arc, from 12 back from the front edge: half an
ellipse, the plate's width across and 12 deep, so it leaves the sides straight on.

The seventh (2026-11-25, the user, from the sixth's print): the front hole a little forward again:
0.5, to 44.9 (what the fifth's sum gave).

The eighth (2026-11-25, the user, from the plate in the car with the shell's two front posts cut round
by hand): a slot for each post, open to the front. The posts are 5.4 across; the left one's right side
is 12.5 from the plate's left edge; the slots are 11 deep (taken from the front edge where the slot
is, to the slot's round end). The right one is taken as the left one's mirror.

Run:  python x2201_fpv_testplate.py  -> out/x2201_fpv_testplate.stl, out/x2201_fpv_testplate.png
"""

import os

import numpy as np
from manifold3d import CrossSection, Manifold

from cad import OUT, box, cyl, preview, to_trimesh

T = 1.6                      # as thick as the main board
W, LEN = 63.0, 61.1
BOSSES = 44.9                # the two screw bosses, centres, on the car's centre line (45 measured; see the fifth)
BACK = 8.1                   # the back boss from the plate's back edge (as the second version)
NOSE = 12.0                  # the front's arc starts this far back from the front edge
CORNER = 2.5                 # the back corners
M2_HOLE = 2.8                # 0.4 roomier than the main board's: the bosses' places are not sure yet
POST = (20.0, 6.8)           # the post: from the plate's back edge, left of the bosses' line
PIN_HOLE = 3.6               # its 3.5 pin
SHELL_POST = 5.4             # the shell's two front posts,
SHELL_POST_IN = 12.5         # their inner sides from the plate's sides
SLOT_W = 6.0                 # their slots: 0.3 a side
SLOT_DEEP = 11.0             # from the front edge at the slot's middle to its round end

# x forward, y to the left, the back boss at the origin
x0 = -BACK
holes = ((0.0, 0.0, M2_HOLE), (BOSSES, 0.0, M2_HOLE), (x0 + POST[0], POST[1], PIN_HOLE))


def plate():
    x1 = x0 + LEN
    a = np.linspace(-np.pi / 2, np.pi / 2, 73)  # the front: half an ellipse, right side round to the left
    pts = [(x1 - NOSE + NOSE * np.cos(t), W / 2 * np.sin(t)) for t in a]
    for cy, a0 in ((W / 2 - CORNER, np.pi / 2), (-W / 2 + CORNER, np.pi)):  # the back corners, left then right
        pts += [(x0 + CORNER + CORNER * np.cos(t), cy + CORNER * np.sin(t)) for t in np.linspace(a0, a0 + np.pi / 2, 9)]
    p = Manifold.extrude(CrossSection([pts]), T)
    for x, y, d in holes:
        p -= cyl(x, y, -1, T + 1, d / 2)
    yc = W / 2 - SHELL_POST_IN + SHELL_POST / 2
    xe = x1 - NOSE + NOSE * np.sqrt(1 - (yc / (W / 2)) ** 2) - SLOT_DEEP + SLOT_W / 2   # the round end's centre
    for y in (yc, -yc):
        p -= cyl(xe, y, -1, T + 1, SLOT_W / 2) + box(xe, y - SLOT_W / 2, -1, x1 + 1, y + SLOT_W / 2, T + 1)
    return p


if __name__ == "__main__":
    m = plate()
    tm = to_trimesh(m)
    tm.export(os.path.join(OUT, "x2201_fpv_testplate.stl"))
    grey = (0.62, 0.66, 0.72)
    preview([("from above (nose to the right)", [(m, grey)], 90, -90), ("3/4", [(m, grey)], 35, -60)],
            os.path.join(OUT, "x2201_fpv_testplate.png"))
    (a, b) = tm.bounds
    print("holes from the back edge: %.1f, %.1f; from each side: %.1f; front hole to the front edge: %.1f" % (BACK, BACK + BOSSES, W / 2, LEN - BACK - BOSSES))
    print("size %.1f x %.1f x %.1f mm, volume %.2f cm3, watertight %s" % (*(b - a), m.volume() / 1000, tm.is_watertight))
