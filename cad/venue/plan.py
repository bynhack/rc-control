"""Dimensions of the shop, metres. x east from axis 1, y north from axis B, z up from the floor.

[D] printed on the drawing   [S] scaled off the drawing, about +-0.2   [A] assumed: the drawing doesn't say
"""
AXES = {"1": 0.0, "2": 12.0, "3": 20.0, "4": 28.0, "5": 36.0, "6": 48.0}  # [D]
W, D = 48.0, 8.0  # [D] axis 1-6, axis A-B
MOD_W = 4.0  # [S] workshop | racing, inside bay 1-2
CEIL = 4.2  # [A]
WALL = 0.2  # [A]
COL = 0.45  # [S]
COL_Y = (0.0, 3.0, 6.5, 8.0)  # [S] rows of columns; on axis 5 only the two at the back
GAP = (3.25, 4.6)  # [S] walk-through in every partition, between the pods and the small tables
DOORS = (16.0, 38.3)  # [S] centres of entrance 1 and 2
DOOR_W, DOOR_H = 2.0, 2.5  # [S], [A]
CUT = 1.1  # the front is drawn cut off at this height

ZONES = {  # x from, x to
    "mod": (0.0, 4.0), "race": (4.0, 12.0), "sale": (12.0, 20.0), "drift": (20.0, 28.0), "arena": (28.0, 48.0)}

TV = (2.4, 1.36)  # [S]
TVS = {"race": (6.7, 9.9), "drift": (22.4, 25.6)}  # [S] centres
PODS = {"race": (5.45, 7.3, 9.15, 11.0), "drift": (21.4, 23.2, 25.0, 26.8)}  # [S] centres
POD_Y = 1.10  # middle of the open cockpits; their seats stand 0.25 off the glass
TABLE_H = 0.465  # [M] top of the turf above the floor. [M]: measured in the client's track model
SMALL = {"race": (8.2, 4.9), "drift": (24.1, 4.9)}  # x [S]; y leaves 1.1 m behind the table to stand in, 0.9 m in front to the cockpits
SMALL_L, SMALL_W = 6.0, 4.0  # [M]
BIG = (38.3, 3.62)  # [S]
BIG_L, BIG_W = 10.0, 5.0  # [D] length. The drawing says 8000 deep, which is the whole room; drawn it is about 5
