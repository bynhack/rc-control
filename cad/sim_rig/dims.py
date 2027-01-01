"""Every dimension of the sim-rig scene, mm. World = cad/p4_cluster.py's coordinates:
x right, y away from the driver, z up, the MOZA's top face at z = -32.

Where a figure comes from:
  [M] printed in the MOZA R5 Pro manual (R5 Pro套装.pdf)       [m] scaled off that manual's drawings, +-0.5
  [W] published on the web (see README.md)                     [P] fitted from the user's photo
  [A] assumed                                                   [U] drawing given by the user
"""

# ---- MOZA R5 Pro -------------------------------------------------------------
TOP_Z = -32.0  # the cluster's foot stands here
HOLE_PITCH = 70.0  # [M] two M3 on the top
HOLE_BACK = 22.4  # [m] behind the body's front face
BASE_W, BASE_H, BASE_L = 126.9, 122.4, 105.7  # [m] over the side fins, [M], [m] without the quick release
QR_OUT = 54.0  # [M] 159.7 overall, less the body
FRONT_PITCH = 65.0  # [M] front holes
CONTACT_Y = 60.4  # the foot's back edge on the body: the top rises 1.2 mm from front to back, it touches here first
AXIS_BELOW_TOP = 60.95  # [m] shaft below the top face at that point

# ---- wheel: ES Lite with the 280 mm formula rim ----------------------------------
RIM_W = 280.0  # [W] outline traced from the maker's front picture; its 6 holes then fall on 55.0 mm, as MOZA's drawing says
RIM_AHEAD = 127.0  # [m][P] rim plate in front of the body's front face
GRIP_T = 34.0  # [m] as the round rim's
PLATE_T = 4.0  # [W]

# ---- stand and seat: [U] the seller's dimension drawing, from the user ------------------------------
TUBE_R = 25.0  # [A] 50 mm tube: not on the drawing, its proportions agree
RIG_LEN, RIG_OUT = 1420.0, 540.0  # [U] floor length; over the side tubes, monitor hoop too
HOOP_TOP = 1200.0  # [U] monitor hoop above the floor
DECK = 630.0  # [U] wheel plate above the floor
KNOBS = (865.0, 1065.0)  # [U] range of the monitor plate's bolts
SEAT_TOP, SEAT_BACK = 1120.0, 920.0  # [U] seat's top above the floor; height of the back
SHOULDER_W, BACK_W, PAN_W = 560.0, 510.0, 560.0  # [U] widths of the seat
PAN_TOP, SEAT_BASE = 320.0, 180.0  # [U] cushion and seat mount above the floor
SHIFT_Z, SHIFT_L, SHIFT_W = 400.0, 165.0, 125.0  # [U] gear-lever plate
PEDAL_W, PEDAL_L, PEDAL_Z, PEDAL_DEG = 450.0, 370.0, 175.0, 10.0  # [U] pedal plate; far edge at its lowest, 10 degrees
AXIS_FLOOR = DECK + BASE_H / 2  # wheel centre above the floor

# ---- driver [A] --------------------------------------------------------------------
EYE_UP = 330.0  # above the wheel's centre: seated eye height 0.78 m, a little slouched, over the 320 mm cushion
EYE_BACK = 620.0  # behind the rim

# ---- monitors: name: (width, height, visible width, visible height, curve radius or 0) -------
MONITORS = {
    "24": (540.0, 321.0, 527.0, 296.5, 0),  # [A] 23.8" panel with slim borders
    "27": (612.1, 363.0, 596.7, 335.7, 0),  # [W] AOC 27G2
    "32": (709.9, 425.5, 697.4, 392.3, 1500),  # [W] AOC CQ32G2SE
    "34": (808.3, 367.5, 797.2, 333.7, 1500),  # [W] AOC CU34G2
    "49": (1147.6, 363.5, 1140.0, 335.3, 1000),  # [W] Samsung Odyssey G9
}
MONITOR = "32"
MONITOR_Y = 330.0  # [A] its face, in the middle
MONITOR_Z = 212.0  # [A] its centre
