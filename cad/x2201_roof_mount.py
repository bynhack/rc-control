"""Roof mount for the X2201's FPV parts, test piece: the base only.

The shell (no liner: it stays out) has one screw boss on the inside of its roof, on the centre line:
5.1 across, about 5.5 long (the first print's pocket, 4.2, was 1.5 short), a 2 mm hole, an M2.5 screw in the stock car (the user, 2026-11-24). The base slips
over the boss and its top face lies against the roof round it; an M2.5 screw from underneath through
the base's floor into the boss holds it. The VTX board, the camera and the fan hang off this base later,
each on its own.

The roof's curve: the shell's own scan from the inside (Revopoint, "Mesh 1124_1 (1).ply", 2026-11-24;
not in the repo, 12 MB). The boss shows in it as a 5.2 hole in the roof's surface, its wall going 4 down.
Round it, over the base and a little more, the roof is fitted by a smooth surface: 5377 points, rms
0.03 mm. A low dome: 0.6 down at 10 mm fore and aft, 0.2 down at 7 mm to the sides. The fit's
across-the-car tilt (2.6 deg) is the scan's frame, not the car's, which is symmetric: dropped.
(The liner's scan gave much the same, within 0.5 mm.)

Printed floor down, the pocket up: no support.

Hardware:  1x M2.5 x 6 (2 of floor, 4 into the boss's 5.5)

Coordinates: x forward, y to the left, z up, the boss's root on the roof at the origin.

Run:  python x2201_roof_mount.py  -> out/x2201_roof_mount.stl, out/x2201_roof_mount.png
"""

import os

import numpy as np
from manifold3d import Manifold

from cad import OUT, box, cyl, preview, to_trimesh
from x2201_liner import heightfield

FIT = 0.3
BOSS_D, BOSS_L = 5.1, 5.5        # 4 by calipers; the first print (2026-11-24) needed its pocket 1.5 deeper
POCKET_D = BOSS_D + FIT
POCKET_DEPTH = BOSS_L + 0.2   # the base's face reaches the roof before the boss's end reaches the floor
FLOOR = 2.0
SCREW_CLEAR = 2.9             # M2.5
LEN, WID = 20.0, 14.0         # along, across; the roof is near flat over this
CELL = 0.5


# roof height relative to the boss's root, u forward, v to the left (the shell scan's fit, see above)
ROOF_U, ROOF_UU, ROOF_VV, ROOF_UV = 0.0028, -0.0063, -0.0045, 0.0002


def roof_fit():
    return lambda u, v: ROOF_U * u + ROOF_UU * u ** 2 + ROOF_VV * v ** 2 + ROOF_UV * u * v


def base():
    f = roof_fit()
    xs = np.arange(-LEN / 2 - 1, LEN / 2 + 1 + CELL / 2, CELL)
    ys = np.arange(-WID / 2 - 1, WID / 2 + 1 + CELL / 2, CELL)
    U, V = np.meshgrid(xs, ys, indexing="ij")
    # heightfield's floor is fixed at -5: build it 20 up, then bring it down
    under_roof = heightfield(xs, ys, (f(U, V) + 20).astype(np.float32)).translate([0, 0, -20])
    bottom = -(POCKET_DEPTH + FLOOR)
    b = under_roof ^ box(-LEN / 2, -WID / 2, bottom, LEN / 2, WID / 2, 5)
    b -= cyl(0, 0, -POCKET_DEPTH, 5, POCKET_D / 2)
    b -= cyl(0, 0, bottom - 1, 0, SCREW_CLEAR / 2)
    # the front: a notch in the front end's middle
    b -= box(LEN / 2 - 1.2, -1.5, bottom - 1, LEN / 2 + 1, 1.5, 5)
    return b


if __name__ == "__main__":
    m = base()
    tm = to_trimesh(m)
    tm.export(os.path.join(OUT, "x2201_roof_mount.stl"))
    grey = (0.62, 0.66, 0.72)
    flip = m.rotate([180, 0, 0])
    preview([("roof side up (front to the right)", [(m, grey)], 30, -60),
             ("from the side, roof up", [(m, grey)], 0, -90),
             ("floor side (screw goes in here)", [(flip, grey)], 30, -60),
             ("from above", [(m, grey)], 90, -90)],
            os.path.join(OUT, "x2201_roof_mount.png"))
    (a, b) = tm.bounds
    print("size %.1f x %.1f x %.1f mm, watertight %s" % (*(b - a), tm.is_watertight))
    f = roof_fit()
    print("roof over the base, relative to the boss root: %.2f .. %.2f mm" %
          (min(f(u, v) for u in (-10, 10) for v in (-7, 0, 7)), max(f(u, v) for u in (-10, 0, 10) for v in (-7, 0, 7))))
