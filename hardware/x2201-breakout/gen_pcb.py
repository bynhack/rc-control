"""The X2201 breakout board: stage 2 in ../ROADMAP.md, the README.md here says what and why.

Plugs, their decoupling and the steering servo's H-bridge (U1, the user's own part). Everything comes from the core board (../core) through its 30-way
0.5 mm FFC socket J2; the battery and the motor are soldered to the core board itself and do not come here.

v4 (2026-11-30): the core no longer sits on this board. The stack (v2/v3: the core 6 mm over this board on a printed
frame, ~10.8 mm tall) does not fit in the car. Now the core lies on its own beside this board, on the car's left, in a
printed or CNC case glued to the chassis' flat; this board drops onto the chassis' M2 boss and locating post as the
main board did, and is only what is right of the core:

  32 x 40, 2 layers, 1.6 mm. X across the car (0 = this board's left edge), Y along it (0 = the front), seen from
  above, as in ../x2201-mainboard (V1); the main board's X is this board's X + LEFT (20): its left 20 mm are gone
  (the core is there) and it is 12 mm wider on the right (the most the user allows, 2026-11-26). The two holes where
  the main board had them, on the chassis' M2 boss and locating post.

  The core: module UP (2026-12-02, after a trial fit with printed dummies; it was to be turned over), antenna at the
  front, USB-C at the rear, in its case (../../cad/x2201_core_case.py). Its place is CORE_X0 / CORE_Y0 (its outline,
  in this board's coordinates). Its cable socket J2 is on its underside at its left edge, mouth outboard: the cable
  leaves it leftward, bends down through a U past the core's left edge, runs back right along the case's floor
  under the core, climbs right of the core to this board's top and goes in level into J1, on this board's TOP at
  its left edge, mouth to the left (2026-12-03 every SMD part on the top, so one hot plate solders the board, the
  user a beginner; 2026-12-04 J1 from the middle to the left edge, the cable no longer crossing the board). The U
  turns the cable's conductors from up (at the core's J2, a bottom-contact socket upside down) to down; J1 the right
  way up wants them down: a SAME-side (type A) cable, and J1's pin k is the core's pin 31 - k. J1's nets are read
  from the core's J2 pad by pad and matched by Y (a pin keeps its Y all the way along the cable), so J1's Y follows
  the core's (CORE_Y0); the script stops if anything does not line up.

  Plugs (the user, 2026-12-02/03): JST PH2.0 for everything wired by hand, so the harnesses are easy to make: on the
  right edge the power switch (2P) and the lights and fan (4P); the car's own steering servo's PicoBlade 5P at the
  front edge, its H-bridge U1 (SA8301S) right behind it; an outside ESC on two solder holes at the front-left. The
  VTX on an SH1.0 6P on the right edge, its own lead plugging straight in. The EP2 is soldered on, no socket: its
  four holes at the rear edge where the main board had them, beside the IR LED. Spare signals (3V3, SDA, SCL, GND)
  on bare pads on the bottom, soldered by hand after the hot plate.

Run with KiCad's Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen_pcb.py
  places, labels and checks the parts and saves breakout.kicad_pcb (PLACE=1, as the README writes it, is accepted
  and changes nothing). It does not route: the board is routed in EasyEDA (README.md; project rc-breakout-v4u-0805), and
  eda_to_kicad.py brings that routing back for KiCad's DRC and the production files.
"""

import json
import math
import os
import sys

if os.environ.get("PYTHONHASHSEED") != "0":      # same order every run, so the router's result is the same
    os.environ["PYTHONHASHSEED"] = "0"
    os.execv(sys.executable, [sys.executable] + sys.argv)

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.dirname(HERE)
sys.path.insert(0, HW)
sys.path.insert(0, os.path.join(HW, "core"))
import pcbnew  # noqa: E402
import pcbgen  # noqa: E402
from pcbgen import keepout, outline, place, save, text, mm  # noqa: E402

# The small R and C: 0805 (2026-12-03, the user's choice for ordering; the 1206 version, the same places, is gone)
R_FP, C_FP = "R_0805_2012Metric", "C_0805_2012Metric"
OUT = os.path.join(HERE, "breakout.kicad_pcb")
CORE_PCB = os.path.join(HW, "core", "core.kicad_pcb")
CORE_PINS = os.path.join(HW, "core", "jlceda", "pin_nets.json")   # the ordered (EasyEDA) board's J2, cross-check

LEFT = 20.0                 # the main board's X of our left edge: just left of the M2 hole (1.08 of board round it)
RIGHT = 12.0                # past the main board's right edge, the most the user allows
W, H = 40.0 - LEFT + RIGHT, 40.0
CORNER = 2.0
M2_HOLE = (22.28 - LEFT, 29.71)     # as the main board: M2 screw into the boss (4.95 across), the only fixing
POST_HOLE = (28.71 - LEFT, 7.68)    # as the main board: the post's 3.5 tip goes in
HOLE_KEEP = 2.7                     # as the main board: no copper within 2.7 of either hole's centre
ALLOW_OVERLAP = set()               # pairs whose courtyards may overlap (none now)
POST_TOP_KEEP = 2.1                 # but the top over the post: only the hole (3.6) and 0.3 to its edge
M2_TOP_KEEP = 2.4                   # and the top round the M2 screw: its head (an M2 pan head, 4.0 across at most) and 0.4
FFC_POST_CLEAR = 0.3                # the cable and J1 (under the board) to the boss and the post

# The core, 24 x 36, module up: its KiCad (x, y) lands at (CORE_X0 + x, CORE_Y0 + y). Its right edge 4 mm left of
# ours (its case's wall and some air between), so it is 3.5 mm left of where it was under the stacked design, and
# 2 mm further forward than there, so that the cable (15.5 wide on J1's middle, under this board) clears the M2 boss
# (4.95 across) it would otherwise run into. Its USB-C's face then at Y 38.0, 2 mm in from our rear edge.
CORE_W, CORE_H = 24.0, 36.0
CORE_X1 = -4.0
CORE_X0 = CORE_X1 - CORE_W
CORE_Y0 = 0.35            # 2026-12-03 (the user): 1.5 mm forward, so J1 at our left edge clears the M2 screw's head
HDR = "Connector_PinHeader_2.54mm"

PH2S = "JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal"
PICO5 = "Molex_PicoBlade_53261-0571_1x05-1MP_P1.25mm_Horizontal"
SOIC8 = "SOIC-8_3.9x4.9mm_P1.27mm"
TANT_D = "CP_EIA-7343-31_Kemet-D"
PH3S = "JST_PH_S3B-PH-SM4-TB_1x03-1MP_P2.00mm_Horizontal"
PH4S = "JST_PH_S4B-PH-SM4-TB_1x04-1MP_P2.00mm_Horizontal"
SH6S = "XUNPU_WAFER-SH1.0-6PWB_1x06-1MP_P1.00mm_Horizontal"   # ../lib/XUNPU.pretty
FH12 = "JUSHUO_AFC01-S30FCA-00_1x30-1MP_P0.50mm_Horizontal"   # ../lib/JUSHUO.pretty (the core keeps Hirose's FH12S)
FACE = pcbgen.FACE["F"]
# LCSC numbers: the plugs as on the X2201 main board (assembled by JLC and working, 2026-11-24); the socket J1 see
# below; the capacitors as v3
# The PH2.0 side-entry plugs and the SH1.0 6P (2026-12-02): JST's own, all in JLC's stock that day (5.6k-15k); each
# JLC footprint's signal pads land on KiCad's to 0.00 mm, the fixing tabs within 0.2 (jlceda-v4 in README.md)
pcbgen.LCSC[("PH2.0 3P side (servo)", PH3S)] = "C265101"               # S3B-PH-SM4-TB(LF)(SN)
pcbgen.LCSC[("PH2.0 4P side (lights fan)", PH4S)] = "C3029442"  # XUNPU WAFER-PH2.0-4PWB (2026-12-03, the user: JST's S4B-PH-SM4-TB C265102 had 195 in stock); its pads match this footprint
pcbgen.LCSC[("PH2.0 2P side (power switch)", PH2S)] = "C3029440"  # XUNPU WAFER-PH2.0-2PWB (2026-12-03, the user, as J4; was JST S2B-PH-SM4-TB C295747)
# J5 (2026-12-03, the user): XUNPU WAFER-SH1.0-6PWB (C3029345, ~0.1 USD against JST SM06B-SRSS-TB C160405 ~0.73).
# Its pads are not JST's: rows 3.4 apart (JST 3.875), pads 0.5 x 1.7, fixing pads 1.2 x 2.5 at +-3.6, so its own
# footprint (../lib/XUNPU.pretty) as JLC's, origin the same; its mouth 2.887 past the origin
pcbgen.LCSC[("SH1.0 6P side (VTX)", SH6S)] = "C3029345"
# J1 (2026-12-03, the user): JUSHUO AFC01-S30FCA-00 (C262671, reel), ~0.7 yuan against Hirose's 7.37. The same kind as
# the core's FH12S: 0.5 mm, 30 contacts, bottom contact, flip lock, 0.3 mm FFC, so the same cable; 2.0 high, not 2.4.
# Its own footprint (../lib/JUSHUO.pretty), pads and origin as JLC's FPC-SMD_AFC01-S30FCA-00: its rows 2.68 apart, not
# Hirose's 3.25, and its fixing pads at +-8.95, so Hirose's footprint will not do
pcbgen.LCSC[("AFC01-S30FCA-00", FH12)] = "C262671"
pcbgen.LCSC[("IR 940nm 3mm", "LED_D3.0mm")] = "C60099"   # Everlight IR204/H60, as the main board's D6
# The 5 V reservoir. 2026-12-03 (a review): the MnO2 tantalum C8024 (ESR ~0.5 ohm) gave the servo next to nothing on a
# current step, so a polymer, Panasonic 10TPE220MIL (C347538). Then the same day (the user: 7.61 yuan, an extended
# part): two 100 uF 1206 MLCCs. Then (the user, with the SA8301S: "as its datasheet"): C1 is the datasheet's C0, the
# 220 uF polymer again (below), and one 100 uF MLCC, C11, stays right at U1's VDD for the fast edge: Samsung
# CL31A107MQHNNNE (C15008, JLC basic, ~0.5 yuan), X5R 6.3 V, ~30 uF left at 5 V, a few milliohms
C_RES = "C_1206_3216Metric"
pcbgen.LCSC[("100uF 6.3V X5R", C_RES)] = "C15008"
pcbgen.LCSC[("PicoBlade 5P side (steering servo)", PICO5)] = "C17256390"   # Molex 532610571, 41.9k in stock 2026-12-03
# U1, the SA8301S, has no LCSC number: not in JLC's stock, the user buys and solders it (eda_to_kicad.py leaves it out
# of the BOM and the CPL)
# C1, the SA8301S datasheet's C0 (100-220 uF across the supply, 220 recommended): back to a polymer (the user,
# 2026-12-03: not a 6.3 mm electrolytic, not a MnO2 tantalum). First the POSCAP 10TPE220MIL (C347538, 2.8 high), then
# (the user, the same day, cheaper) Panasonic 10TPB220M (C242173): 220 uF 10 V conductive-polymer tantalum, 40 mohm,
# 3 A ripple, case D4 7.3 x 4.3, 3.8 high. Now (the user, 2026-12-04) TA6R3M220AR18 (C49332975): 220 uF 6.3 V conductive-polymer tantalum, 18 mohm,
# 5.1 A ripple, 7.3 x 4.3, 1.9 high. The same 7343 pads, pad 1 (+) the same end
pcbgen.LCSC[("220uF 6.3V polymer", TANT_D)] = "C49332975"
pcbgen.LCSC[("1k", "R_0805_2012Metric")] = "C17513"     # 0805W8F1001T5E, basic
pcbgen.LCSC[("220", "R_0805_2012Metric")] = "C17557"    # 0805W8F2200T5E, basic
pcbgen.LCSC[("100nF", "C_0805_2012Metric")] = "C49678"  # Yageo CC0805KRX7R9BB104, basic
pcbgen.LCSC[("10uF", "C_0805_2012Metric")] = "C15850"   # Samsung CL21A106KAYNNNE 25 V, basic


# ---- the core's J2, from its board ------------------------------------------------------------------------
def core_xy(x, y):
    """A point of the core (its own KiCad mm) -> this board's, the core module up as it lies here."""
    return CORE_X0 + x, CORE_Y0 + y


def core_socket():
    """{pin: (x, y, net)} of the core's J2, in this board's coordinates, and the socket's mouth X here."""
    b = pcbnew.LoadBoard(CORE_PCB)
    m = b.FindFootprintByReference("J2")
    if not m.IsFlipped():
        raise SystemExit("core J2 is expected on the core's bottom (its underside, module up)")
    out = {}
    for p in m.Pads():
        if p.GetNumber() in ("", "MP"):
            continue
        out[int(p.GetNumber())] = (*core_xy(*pcbnew.ToMM(p.GetPosition())), p.GetNetname())
    ordered = json.load(open(CORE_PINS))["J2"]["pins"]     # the ordered board's own list: must say the same
    for k, (_, _, n) in out.items():
        if ordered[str(k)] != n:
            raise SystemExit(f"core J2 pin {k}: KiCad says {n!r}, the ordered board {ordered[str(k)]!r}")
    # the mouth: the body's outer edge on the core's left (lowest core x), facing outboard
    bb = m.GetCourtyard(pcbnew.B_CrtYd).BBox()
    return out, core_xy(pcbnew.ToMM(bb.GetLeft()) + 0.5, 0)[0]


CORE_J2, CORE_MOUTH = core_socket()
J2_MID = (CORE_J2[1][1] + CORE_J2[30][1]) / 2

# ---- J1, the cable's socket here: on the TOP at our left edge, mouth to the left, toward the core's case -------
# J1 on the top, mouth to -X, the mouth 4.35 left of its origin, its courtyard 0.5 past the mouth. Its Y is the core's
# J2's (a straight cable), so CORE_Y0 places it: far enough forward that its rear end (Y 27.0) keeps 0.5 off the M2
# screw's head and its fixing pad M2_TOP_KEEP off the hole (checked). Its courtyard's front-right corner reaches over
# the post's hole edge (KiCad's DRC says so); nothing of J1 is there, its nearest pad ~1 mm off the hole.
MOUTH_X = 0.5      # 2026-12-03 (the user): at our left edge, the cable straight in from the core's case
J1_X = MOUTH_X + 4.35
J1 = place("JUSHUO", FH12, "J1", "AFC01-S30FCA-00", J1_X, J2_MID, FACE["-x"])
FFC = {}                       # this board's pin -> (the core's pin, net)
for p in J1.Pads():
    if p.GetNumber() == "MP":
        p.SetNet(pcbgen.net("GND"))
        continue
    x, y = pcbnew.ToMM(p.GetPosition())
    hit = [k for k, (_, cy, _) in CORE_J2.items() if abs(cy - y) < 0.01]
    if len(hit) != 1:
        raise SystemExit(f"J1 pin {p.GetNumber()} at y {y:.3f} lines up with no core pin")
    k = hit[0]
    n = CORE_J2[k][2]
    FFC[int(p.GetNumber())] = (k, n)
    # the I2C is the gyro's bus on the core: brought out to two bare pads on the bottom (2026-12-03, the user: the
    # spare GPIOs too), nothing fitted; keep what hangs on them short. Pin 15 is unused on the core.
    if n:
        p.SetNet(pcbgen.net(n))
assert all(FFC[k][0] == 31 - k for k in FFC), "on the top, J1's pin k should meet the core's pin 31 - k"
_jb = J1.GetCourtyard(pcbnew.F_CrtYd).BBox()
assert abs(pcbnew.ToMM(_jb.GetLeft()) + 0.5 - MOUTH_X) < 0.05, "J1's mouth is not at MOUTH_X, facing left"
FFC_SPAN = MOUTH_X - CORE_MOUTH          # mouth to mouth, across (the cable is longer: the U, cad/x2201_core_case.py)
FFC_Y = (J2_MID - 7.75, J2_MID + 7.75)   # the cable's own width, 15.5

# ---- the plugs (2026-12-02): PH2.0 for everything wired by hand, the VTX on its own SH1.0, the EP2 soldered ----------
# right edge, mouths out, front to back: the lights/fan/button, the VTX. PH side entry: the Fab body ends
# 4.45 past the origin, its fixing tabs' pads 4.6: PH_IN puts those pads 0.3 inside the edge (JLC's board-edge
# clearance), so the mouth is 0.45 in from the edge.
PH_IN = 4.6 + 0.3
# The car's own steering servo (2026-12-03): 5 wires, a brushed motor and a pot, the loop closed by our S3 (the
# stock board's SA8301 H-bridge and MCU did it). Its own plug goes straight in: Molex PicoBlade (1.25 mm) 5P, side
# entry, at the front-left corner (the user's choice), mouth forward. Measured on the servo's lead (the user,
# 2026-12-03; hardware/x2201-breakout/stock_servo_pinout.jpg): 1 brown / 3 white the pot's ends (5.19k), 2 yellow its
# wiper, 4 red / 5 black the motor (4.25 ohm). If the plug went in the other way round nothing would burn: the motor
# would sit between GND and the wiper's 1k, the pot across the H-bridge.
# It replaces the PH 3P hobby-servo plug: the SERVO line now reads the pot (GPIO2, ADC1_CH1).
# 2026-12-03 (the user): moved to the middle of the front edge, its driver right behind it.
SERVO_X = 15.0
# (Was at the front-left: its pad 1 was 2.15 from the post hole's centre: the post stands under the board, so on the top only the hole's edge
# matters (POST_TOP_KEEP); the bottom keeps HOLE_KEEP.)
place("Connector_Molex", PICO5, "J2", "PicoBlade 5P side (steering servo)", SERVO_X, 2.35, FACE["-y"],
      {"1": "GND", "2": "POT_W", "3": "3V3", "4": "STEER_A", "5": "STEER_B", "MP": "GND"})
# the servo's motor (2026-12-03, the user): the stock board's own H-bridge, SA8301S (SiTa; 2.0-7.0 V, 1.2 A continuous,
# 2.0 A peak, 600 mohm HS+LS, over-temperature and undervoltage lock-out), plain SOP-8, the user's own part. Was a TI
# DRV8251A (450 mohm, current limit and IPROPI feedback). Pins (datasheet): 1 NC, 2 INA, 3 INB, 4 VDD, 5 OUTB, 6 AGND,
# 7 PGND, 8 OUTA. INA on AUX (GPIO3), INB on IO_B (GPIO14); as its kind (TC8301): both low = off (the stock board's
# 3.3 V MCU drives it, so 3.3 V logic will do), one high = drive, both high = brake. No current limit: the firmware
# stops on a stalled pot. As its datasheet: C0 (C1, 220 uF) across the supply, 100 nF across the motor (C12, here
# beside U1, on OUTA / OUTB), and 10 uF + 100 nF at VDD (C9, C2); C11 (100 uF MLCC) beside VDD where R4 was.
# 2026-12-03 (the user): J1 on the top, so U1 and its capacitors go behind J1, at the rear right
# 2026-12-03 (the user): J1 to our left edge, so U1 and its capacitors into the middle it left, right behind J2
U1_X, U1_Y = 14.5, 13.0
# (2026-12-04, the user: not in a heap) C2 at VDD on U1's right, C11 and C9 one above the other behind U1, 5 V pads
# on their left toward C1's
C11_XY, C2_XY, C9_XY = (16.4, 19.0), (18.6, 13.5), (16.4, 22.8)
place("Package_SO", SOIC8, "U1", "SA8301S", U1_X, U1_Y, 90,
      {"2": "IO_B", "3": "AUX", "4": "5V", "5": "STEER_A", "6": "GND", "7": "GND", "8": "STEER_B"})
# (2026-12-03: its two halves swapped, INA/OUTA on IO_B/STEER_B, INB/OUTB on AUX/STEER_A: the same drive, IO_B high
# still takes STEER_B high, but its outputs now line up with J2's pins, STEER_B on the left, and the motor's lines
# do not cross)
place("Capacitor_SMD", C_RES, "C11", "100uF 6.3V X5R", *C11_XY, 180, {"1": "GND", "2": "5V"})
# the motor's 104, on the top (2026-12-03, the user: every part on the top, one hot plate), in the strip between J2
# and J1, beside the pot's 1k + 100 nF
place("Capacitor_SMD", C_FP, "C12", "100nF", 12.8, 7.18, 0, {"1": "STEER_B", "2": "STEER_A"})   # right behind J2's motor pins
place("Capacitor_SMD", C_FP, "C2", "100nF", *C2_XY, 90, {"1": "5V", "2": "GND"})      # U1's VDD
place("Capacitor_SMD", C_FP, "C9", "10uF", *C9_XY, 0, {"1": "5V", "2": "GND"})       # U1's VDD
# the pot's wiper to the S3's ADC through 1k + 100 nF (the motor's noise; the ADC's sampling cap)
place("Resistor_SMD", R_FP, "R5", "1k", 16.3, 7.18, 0, {"1": "POT_W", "2": "SERVO"})
place("Capacitor_SMD", C_FP, "C10", "100nF", 19.85, 7.18, 0, {"1": "SERVO", "2": "GND"})
# the lights and the fan on one PH 4P (the user's own harness): the lights first (data, 5 V, GND), the fan on its own
# 5 V (4) sharing the lights' GND (3: splice its black wire there). (Was a 6P with the button too, until 2026-12-03.)
place("Connector_JST", PH4S, "J4", "PH2.0 4P side (lights fan)", W - PH_IN, 20.25, FACE["+x"],
      {"1": "LED", "2": "5V", "3": "GND", "4": "5V", "MP": "GND"})
# the power button on its own PH 2P in the front-right corner, mouth out (the user, 2026-12-03). The only 2P on the
# board (the outside ESC has solder holes), so nothing else fits it. Its front tab clears the rounded corner at Y 6.3.
place("Connector_JST", PH2S, "J7", "PH2.0 2P side (power switch)", W - PH_IN, 6.3, FACE["+x"],
      {"1": "BTN_A", "2": "BTN", "MP": "GND"})
# the VTX: its supply (the battery, switched on the core: NOT 5 V) and its UART (MSP). An SH1.0 6P, the VTX's own
# plug (the user's VTX has a 6P SH lead, its last two pins empty): it plugs straight in, and nothing else on the
# board fits it. 1 power, 2 GND, 3 its RX, 4 its TX, 5-6 empty.
# The UART rides on two of the core's spare inputs, each 4.7k in series on the core (as the main board's 1k: an unpowered
# VTX is not fed through its RX): WHEEL_IN (GPIO1) is the S3's TX, ESC_TLM_IN (GPIO5) its RX.
# Its fixing tabs reach past the mouth (2.95 from the origin) and keep 0.45 off the edge (the rounded corner): the
# mouth 0.51 in from the edge
place("XUNPU", SH6S, "J5", "SH1.0 6P side (VTX)", W - 2.95 - 0.45, 33.9, FACE["+x"],
      {"1": "VTX", "2": "GND", "3": "WHEEL_IN", "4": "ESC_TLM_IN", "MP": "GND"})
# an outside ESC (2026-12-02): two 2.54 mm holes (2026-12-03, the user: not a plug), signal and GND. Its white
# and black wires solder straight in; its red (BEC, 5-6 V) wire is cut off: the core makes the 5 V. Bare holes stand
# no higher than the board and nothing can be plugged into them. Behind the front edge, between the steering servo's
# plug and the power switch's.
# 2026-12-03 (the user): the front-left corner. Through holes: nothing under them on the bottom there.
ESC_X = 3.0
ESC_Y = 3.2
place(HDR, "PinHeader_1x02_P2.54mm_Vertical", "J6", "ESC holes", ESC_X, ESC_Y, 90,
      {"1": "ESC_PWM_P", "2": "GND"})
# 2026-12-03 (a review): the core takes ESC_PWM straight from the S3's pin to the cable, no series resistor (core
# pin_nets.json: ESC_PWM = U1.8 - J2.25). A crushed ESC lead shorting it to 5 V or GND would take the GPIO with it:
# 220 R at the plug holds a short to 5 V to ~6 mA. (The servo's 220 R went with the PH servo plug.)
place("Resistor_SMD", R_FP, "R2", "220", 9.6, 12.5, 0, {"1": "ESC_PWM", "2": "ESC_PWM_P"})
# the lap IR LED, upright, where the main board's D6 was; 33 R and the FET are on the core. Pad 1 (square) the cathode
place("LED_THT", "LED_D3.0mm", "D1", "IR 940nm 3mm", 22.25 - LEFT, 36.3, 0, {"1": "IR_K", "2": "IR_A"})
# the EP2 soldered straight on (2026-12-02: no socket for it), as the main board's J8: four holes on 2.54 at the rear
# edge, the EP2 out past it, parts side up, its pads toward the board: GND, 5V, its TX, its RX from the left
J8_X = 29.5 - LEFT
place(HDR, "PinHeader_1x04_P2.54mm_Vertical", "J8", "EP2 pads", J8_X, 38.4, 90,
      {"1": "GND", "2": "5V", "3": "CRSF_RX", "4": "CRSF_TX"})

# ---- 5 V decoupling -------------------------------------------------------------------------------------------
# J1 is on the bottom, so the top over it is free. The reservoir C1 + C11 side by side in the middle of the open
# space, clear of the small parts round it, their 5 V pads (1) at the front;
# each plug's 100 nF (and 10 uF) right behind its pins
# 2026-12-03 (the user): C1 between J1's 5 V pins and U1's VDD, the motor's current pulses short both ways; its 5 V pad (1) toward U1, GND into the pour
place("Capacitor_Tantalum_SMD", TANT_D, "C1", "220uF 6.3V polymer", 11.0, 23.2, 270, {"1": "5V", "2": "GND"})
place("Capacitor_SMD", C_FP, "C3", "10uF", 8.6, 33.0, 0, {"1": "5V", "2": "GND"})       # EP2
place("Capacitor_SMD", C_FP, "C4", "100nF", 12.2, 33.0, 180, {"1": "5V", "2": "GND"})      # EP2: its 5 V pad by J8's pin 2
place("Capacitor_SMD", C_FP, "C5", "100nF", 20.47, 17.0, 90, {"1": "5V", "2": "GND"})     # J4
place("Capacitor_SMD", C_FP, "C6", "10uF", 20.47, 20.6, 90, {"1": "5V", "2": "GND"})      # J4
# 2026-12-03 (a review): nothing on the VTX net had any capacitance, neither here nor on the core, and the VTX (a
# switching load, up to 8.4 V) is 60 mm of cable away: 10 uF (25 V) + 100 nF at its plug's pin 1
place("Capacitor_SMD", C_FP, "C7", "10uF", 22.03, 36.35, 90, {"1": "VTX", "2": "GND"})     # VTX
place("Capacitor_SMD", C_FP, "C8", "100nF", 24.1, 36.35, 90, {"1": "VTX", "2": "GND"})    # VTX


def npth(ref, x, y, d, value):
    m = pcbnew.FOOTPRINT(pcbgen.board)
    m.SetReference(ref)
    m.SetValue(value)
    m.SetPosition(pcbgen.pt(x, y))
    p = pcbnew.PAD(m)
    p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(pcbnew.VECTOR2I(mm(d), mm(d)))
    p.SetDrillSize(pcbnew.VECTOR2I(mm(d), mm(d)))
    p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
    m.Add(p)
    m.Reference().SetVisible(False)
    m.Value().SetVisible(False)
    pcbgen.board.Add(m)


npth("MH1", *M2_HOLE, 2.4, "M2 hole")
npth("MH2", *POST_HOLE, 3.6, "post hole")

# ---- spare signals: bare pads on the TOP, nothing fitted -----------------------------------------------------
# 2026-12-03 (a review): they were on the bottom, right in the cable's path (bare 3V3 and GND rubbing the cable as the
# car shakes, and the cable in the way of soldering to them): now on the top, over the same spot
# 2026-12-03 (the user): back on the BOTTOM, with every other hand-soldered bare pad: the cable now runs over the top,
# so the bottom is free; bare pads take no paste, an iron after the hot plate. The I2C (SDA, SCL) is the only spare
# signal left on the cable (AUX and IO_B drive the steering H-bridge, WHEEL_IN / ESC_TLM_IN are the VTX's UART)
SPARE = [("GND", "GND"), ("3V3", "3V3"), ("SDA", "SDA"), ("SCL", "SCL"), ("GND", "GND")]
SPARE_X, SPARE_Y0, SPARE_DY = 3.0, 12.0, 3.3     # far apart, room to solder a wire to each


def bottom_pad(ref, x, y, net_):
    m = pcbnew.FOOTPRINT(pcbgen.board)
    m.SetReference(ref)
    m.SetValue("pad")
    m.SetPosition(pcbgen.pt(x, y))
    p = pcbnew.PAD(m)
    p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    p.SetShape(pcbnew.PAD_SHAPE_RECTANGLE)
    p.SetSize(pcbnew.VECTOR2I(mm(2.0), mm(2.0)))
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.B_Cu)
    ls.AddLayer(pcbnew.B_Mask)
    p.SetLayerSet(ls)
    p.SetNumber("1")
    p.SetPosition(pcbgen.pt(x, y))
    m.Add(p)
    p.SetNet(pcbgen.net(net_))
    m.Reference().SetVisible(False)
    m.Value().SetVisible(False)
    pcbgen.board.Add(m)


for i, (n, _) in enumerate(SPARE):
    bottom_pad(f"P{i + 1}", SPARE_X, SPARE_Y0 + SPARE_DY * i, n)


# ---- checks ----------------------------------------------------------------------------------------------
def rect_d(x, y, b):
    """Distance from a point to a box (0 inside)."""
    return math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3]))


def courtyards():
    """Courtyard overlaps, courtyards off the board (side-entry plugs may stick out 0.8 at their mouths), copper in
    the holes' keepouts, any courtyard over a hole, and anything tall where the cable crosses (X < J1's mouth)."""
    bad = []
    box = {}
    side = {}
    for m in pcbgen.board.GetFootprints():
        c = m.GetCourtyard(pcbnew.B_CrtYd if m.IsFlipped() else pcbnew.F_CrtYd)
        if c.OutlineCount() == 0:
            continue
        b = c.BBox()
        box[m.GetReference()] = [pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())]
        # a through-hole part is on both sides: its legs meet whatever is on the other side
        tht = any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in m.Pads())
        side[m.GetReference()] = "FB" if tht else ("B" if m.IsFlipped() else "F")
    if os.environ.get("BOXES"):                # BOXES=1: print each courtyard box, for placing by hand
        for r_ in sorted(box):
            print(r_, side[r_], " ".join(f"{v:.2f}" for v in box[r_]))
    # every pad at least 0.3 inside the board's edge (JLC's board-outline clearance; KiCad's DRC does not check it)
    for m in pcbgen.board.GetFootprints():
        for p in m.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                continue
            bb = p.GetBoundingBox()
            l, t, r, b = (pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
            # the outline's corners are rounded (CORNER): measure each corner of the pad's box to the rounded outline
            d = min(CORNER - math.hypot(max(0, abs(x - W / 2) - (W / 2 - CORNER)), max(0, abs(y - H / 2) - (H / 2 - CORNER)))
                    for x in (l, r) for y in (t, b))
            d = min(d, l, t, W - r, H - b)
            if d < 0.3 - 1e-3:
                bad.append(f"{m.GetReference()} pad {p.GetNumber()} {d:.2f} from the board's edge")
    for a in box:
        A = box[a]
        if A[0] < -0.8 or A[1] < -0.8 or A[2] > W + 0.8 or A[3] > H + 0.8:
            bad.append(f"{a} off the board {A}")
        for b in box:
            B = box[b]
            if (a, b) in ALLOW_OVERLAP:
                continue
            if a < b and set(side[a]) & set(side[b]) and A[0] < B[2] and B[0] < A[2] and A[1] < B[3] and B[1] < A[3]:
                bad.append(f"{a} / {b} courtyards overlap")
    for hx, hy, hd in ((*M2_HOLE, 2.4), (*POST_HOLE, 3.6)):
        for m in pcbgen.board.GetFootprints():
            if m.GetReference().startswith("MH"):
                continue
            for p in m.Pads():
                bb = p.GetBoundingBox()
                d = rect_d(hx, hy, [pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())])
                top_only = not p.IsOnLayer(pcbnew.B_Cu)
                keep = HOLE_KEEP if not top_only else POST_TOP_KEEP if (hx, hy) == POST_HOLE else M2_TOP_KEEP
                if d < keep:
                    bad.append(f"{m.GetReference()} pad {p.GetNumber()} {d:.2f} from the hole at {hx, hy}")
        # the post's tip may stand up through its hole: no part's body (Fab outline and pads) within 0.5 of a hole.
        # Courtyards may reach over it (J6's empty rear corner does)
        for m in pcbgen.board.GetFootprints():
            if m.GetReference().startswith(("MH", "P")):
                continue
            xs, ys = [], []
            for g in m.GraphicalItems():
                if g.GetClass() == "PCB_SHAPE" and g.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab):
                    r_ = g.GetBoundingBox()
                    xs += [r_.GetLeft(), r_.GetRight()]
                    ys += [r_.GetTop(), r_.GetBottom()]
            if xs and rect_d(hx, hy, [pcbnew.ToMM(v) for v in (min(xs), min(ys), max(xs), max(ys))]) < hd / 2 + 0.5:
                bad.append(f"{m.GetReference()}'s body over the hole at {hx, hy}")
    # the cable runs ~1 mm under this board from our left edge to J1's mouth, across Y FFC_Y: nothing on the bottom
    # there but flat pads (P1-P6)
    for ref, A in box.items():
        if ref != "J1" and "F" in side[ref] and A[0] < MOUTH_X and A[2] > 0 and A[1] < FFC_Y[1] and A[3] > FFC_Y[0]:
            bad.append(f"{ref} under the cable, on the top")
    for ref, A in box.items():
        if "B" in side[ref] and side[ref] != "FB" and not ref.startswith("P"):
            bad.append(f"{ref} on the bottom: every part on the top (2026-12-03, the user)")
    # under this board stand the M2 boss (4.95 across) and the post (5.0): the cable and J1 must miss them
    for (hx, hy), r in ((M2_HOLE, 4.95 / 2), (POST_HOLE, 5.0 / 2)):
        if rect_d(hx, hy, (0, FFC_Y[0], MOUTH_X, FFC_Y[1])) < r + FFC_POST_CLEAR:
            bad.append(f"the cable passes within {FFC_POST_CLEAR} of the boss / post at {hx, hy}")
    # the M2 screw's head (4.0 across at most) on the top: every top body 0.5 clear of it, room for the screwdriver
    for m in pcbgen.board.GetFootprints():
        if m.GetReference().startswith(("MH", "P")) or m.IsFlipped():
            continue
        xs, ys = [], []
        for g in m.GraphicalItems():
            if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == pcbnew.F_Fab:
                r_ = g.GetBoundingBox()
                xs += [r_.GetLeft(), r_.GetRight()]
                ys += [r_.GetTop(), r_.GetBottom()]
        if xs:
            d = rect_d(*M2_HOLE, [pcbnew.ToMM(v) for v in (min(xs), min(ys), max(xs), max(ys))])
            if d < 2.0 + 0.5:
                bad.append(f"{m.GetReference()}'s body {d - 2.0:.2f} from the M2 screw's head")
    return bad


CLASSES = [("POWER", 0.6, 0.1524, ["5V", "VTX"]),
           ("GROUND", 0.25, 0.1524, ["GND"]),
           ("IR", 0.25, 0.1524, ["IR_A", "IR_K"])]   # IR: 0.1 A pulses


def rules():
    ds = pcbgen.board.GetDesignSettings()
    ds.m_MinClearance = mm(0.1524)
    ns = ds.m_NetSettings
    d = ns.GetDefaultNetclass()
    d.SetTrackWidth(mm(0.2))
    d.SetClearance(mm(0.1524))
    d.SetViaDiameter(mm(0.5))
    d.SetViaDrill(mm(0.3))
    for name, w, cl, nets in CLASSES:
        nc = pcbnew.NETCLASS(name)
        nc.SetTrackWidth(mm(w))
        nc.SetClearance(mm(cl))
        nc.SetViaDiameter(mm(0.6 if w >= 0.5 else 0.5))
        nc.SetViaDrill(mm(0.3))
        ns.SetNetclass(name, nc)
        for n in nets:
            ns.SetNetclassPatternAssignment(n, name)
    pcbgen.board.SynchronizeNetsAndNetClasses(True)


def octagon(x, y, r):
    t = r * 0.4142
    return [(x + dx, y + dy) for dx, dy in ((t, -r), (r, -t), (r, t), (t, r), (-t, r), (-r, t), (-r, -t), (-t, -r))]


def silk_line(a, b, layer, w=0.15):
    s = pcbnew.PCB_SHAPE(pcbgen.board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbgen.pt(*a))
    s.SetEnd(pcbgen.pt(*b))
    s.SetLayer(layer)
    s.SetWidth(mm(w))
    pcbgen.board.Add(s)


def labels():
    F, B = pcbnew.F_SilkS, pcbnew.B_SilkS
    p1 = [pcbnew.ToMM(p.GetPosition()) for p in J1.Pads() if p.GetNumber() == "1"][0]
    text("FFC TYPE A", 11.2, 28.7, 0.8, F)
    text("1", p1[0] + 1.6, p1[1], 0.8, F)
    for s_, x, y, rot in [("LIGHT FAN", 22.0, 20.25, 90), ("VTX", 28.3, 28.0, 0), ("SW", 22.3, 9.2, 90),
                          ("IR", 4.6, 33.4, 0)]:
        text(s_, x, y, 0.8, F, rot)
    for layer in (F, B):    # the EP2's holes, named as on the EP2: GND, 5V, its TX, its RX (as the main board)
        for k, s_ in enumerate(("-", "+", "T", "R")):
            text(s_, J8_X + 2.54 * k, 36.3, 0.8, layer)   # between C3 and J8 (2026-12-03)
        text("EP2", J8_X + 6.0, 34.9, 0.8, layer)
        for x_, s_ in ((ESC_X, "S"), (ESC_X + 2.54, "-")):    # the ESC's holes: signal, GND, under them
            text(s_, x_, ESC_Y + 2.2, 0.9, layer)
        text("ESC", ESC_X + 1.27, ESC_Y + 3.8 if layer == B else ESC_Y - 2.0, 0.8, layer)   # top: J1 behind
    for s_, x, y in [("STEER", SERVO_X, 4.2), ("LIGHT FAN", W - 6.0, 20.25), ("VTX", W - 6.0, 30.5), ("SWITCH", W - 6.0, 10.5),
                     ("X2201", 14.0, 15.0), ("BREAKOUT v4", 14.0, 16.6), ("2026-12", 14.0, 18.2)]:
        text(s_, x, y, 0.8, B, 90 if s_.startswith("LIGHT") else 0)
    for i, (_, s_) in enumerate(SPARE):
        text(s_, SPARE_X + 2.6, SPARE_Y0 + SPARE_DY * i, 0.8, B)


def rect(x0, y0, x1, y1, layer, w=0.1):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        silk_line(a, b, layer, w)


def drawing():
    """Where the core and the cable go, off the board, on the drawing layers (not made): for the pictures and for
    whoever draws the core's case."""
    U = pcbnew.Dwgs_User
    rect(CORE_X0, CORE_Y0, CORE_X1, CORE_Y0 + CORE_H, U, 0.15)
    xs = [x for x, _, _ in CORE_J2.values()]
    rect(CORE_MOUTH, J2_MID - 10.6, max(xs) + 0.3, J2_MID + 10.6, U)          # the core's J2, roughly
    rect(CORE_MOUTH - 3.5, FFC_Y[0], MOUTH_X + 3.5, FFC_Y[1], pcbnew.Cmts_User)  # the cable, both ends in
    text("CORE (module up; J2 under it)", CORE_X0 + CORE_W / 2, CORE_Y0 + 14.0, 1.0, U)
    text("ANT ^", CORE_X0 + CORE_W / 2, CORE_Y0 + 3.0, 1.0, U)
    text("USB v", CORE_X0 + CORE_W / 2, CORE_Y0 + CORE_H - 2.0, 1.0, U)
    text("FFC type A: U at the core's left, back under the core, up and over this board", (CORE_MOUTH + MOUTH_X) / 2,
         FFC_Y[0] - 1.2, 0.8, pcbnew.Cmts_User)


def summary():
    print(f"core: X {CORE_X0:.2f}..{CORE_X1:.2f}, Y {CORE_Y0:.2f}..{CORE_Y0 + CORE_H:.2f} "
          f"(main board X {CORE_X0 + LEFT:.2f}..{CORE_X1 + LEFT:.2f})")
    print(f"cable: core mouth X {CORE_MOUTH:.2f} (facing left), J1 mouth X {MOUTH_X:.2f} (on the top, facing left); "
          f"across Y {FFC_Y[0]:.2f}..{FFC_Y[1]:.2f}; its length: cad/x2201_core_case.py")
    with open(os.path.join(HERE, "ffc_map.csv"), "w") as f:
        f.write("breakout_J1_pin,core_J2_pin,net\n")
        for k in sorted(FFC):
            f.write(f"{k},{FFC[k][0]},{FFC[k][1] or 'NC'}\n")


if __name__ == "__main__":
    outline(0, 0, W, H, CORNER)
    bad = courtyards()
    print("\n".join(bad) or "placement: no overlaps, keepouts clear")
    if bad:
        sys.exit(1)
    rules()
    pcbgen.project(OUT, CLASSES, default=(0.2, 0.1524),
                   rules={"min_clearance": 0.1524, "min_copper_edge_clearance": 0.3, "min_via_diameter": 0.5,
                          "min_hole_clearance": 0.25})
    for x, y in (M2_HOLE, POST_HOLE):          # the boss and the post: no copper round them (as the main board)
        top = POST_TOP_KEEP if (x, y) == POST_HOLE else M2_TOP_KEEP    # the top: only the hole / the screw's head
        for layer, r in ((pcbnew.B_Cu, HOLE_KEEP), (pcbnew.F_Cu, top)):
            z = keepout(0, 0, 0, 0, pts=octagon(x, y, r))
            ls = pcbnew.LSET()
            ls.AddLayer(layer)
            z.SetLayerSet(ls)
    for x0, y0, x1, y1 in ((0, 0, W, 0.45), (0, H - 0.45, W, H), (0, 0, 0.45, H), (W - 0.45, 0, W, H)):
        keepout(x0, y0, x1, y1)              # the router keeps 0.45 off the edges (JLC wants 0.3)
    labels()
    drawing()
    summary()
    for m in pcbgen.board.GetFootprints():     # the LCSC number on each part, for eda_to_kicad.py's BOM
        c = pcbgen.LCSC.get((m.GetValue(), m.GetFPID().GetLibItemName().wx_str()))
        if c:
            m.SetField("LCSC", c)
            m.GetField("LCSC").SetVisible(False)
    save(OUT)
