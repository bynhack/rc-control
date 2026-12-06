"""The standard expansion board for the core V3, on the X2201: placement, circuit (values and nets), routing, DRC
(the spec and where every value came from: README.md). The core's 38 pins take their nets from ../core-v3's board.

  X runs across the car, Y along it: Y = 0 is the front edge, seen from above (as the X2201 main board V1).
  The M2 hole and the locating post are the main board V1's; the board is V1's 40 x 40 widened to the right.
  The core V3 (../core-v3) is soldered on its two rows of 1.27 mm pins, in the left rear corner, GAP above the top.

Run with KiCad's Python, after ../core-v3/gen_pcb.py (it writes the core's 3D model, core-v3.wrl):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen_pcb.py
REROUTE=1 routes again (else the routing is read back from expansion-v3.ses); PLACE=1 placement only; DUMP=1 prints
every pad's net; FAB=1 writes expansion-v3-gerber.zip, bom.csv and cpl.csv for JLCPCB.
"""

import math
import os
import subprocess
import sys

if os.environ.get("PYTHONHASHSEED") != "0":      # sets of strings iterate in a different order every run otherwise,
    os.environ["PYTHONHASHSEED"] = "0"           # and the router's result changes with it (as the core)
    os.execv(sys.executable, [sys.executable] + sys.argv)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pcbnew  # noqa: E402
import pcbgen  # noqa: E402
from pcbgen import mm, outline, place, save, text  # noqa: E402

OUT = os.path.join(HERE, "expansion-v3.kicad_pcb")
# Parts on both sides, the board V1's 40 x 40 (everything on the top took 52 x 40: tried 2026-12-05, see git)
W, H = float(os.environ.get("W", 40.0)), 40.0
M2_HOLE = (22.28, 29.71)      # as the main board V1: M2 clearance 2.4, the screw's head 4.0 across
POST_HOLE = (28.71, 7.68)     # as the main board V1: the post's 3.5 tip, hole 3.6
KEEP = {"MH1": (M2_HOLE, 2.4), "MH2": (POST_HOLE, 2.1)}
KEEP_B = 2.7                  # underneath: the boss (4.95 across) and the post (5.0)
EDGE = 0.25

# ---- the core: 20 x 20.5, its own (x, y) lands at (CX0 + x, CY0 + y) here -------------------------------------
CORE_W, CORE_H, PITCH = 20.0, 25.0, 1.27
CORE_T = 1.6                  # the core's board as drawn (its thickness is not decided)
GAP = float(os.environ.get("GAP", 2.5))   # between the boards: the pin header's plastic (2.5 is a height on sale)
CX0, CY0 = 0.0, H - CORE_H
ROW_X = (CORE_W - 14 * PITCH) / 2
CORE_PINS = ([(ROW_X, 0.9 + k * PITCH) for k in range(19)]
             + [(CORE_W - ROW_X, 0.9 + k * PITCH) for k in reversed(range(19))])

R04, C04, C08, C12 = "R_0402_1005Metric", "C_0402_1005Metric", "C_0805_2012Metric", "C_1206_3216Metric"
SOT, SOD = "SOT-23", "D_SOD-323"
PH2S = "JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal"
PH4S = "JST_PH_S4B-PH-SM4-TB_1x04-1MP_P2.00mm_Horizontal"
SH4S = "JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal"
SH6S = "XUNPU_WAFER-SH1.0-6PWB_1x06-1MP_P1.00mm_Horizontal"
PICO5 = "Molex_PicoBlade_53261-0571_1x05-1MP_P1.25mm_Horizontal"
HDR = "Connector_PinHeader_2.54mm"
FACE = pcbgen.FACE["F"]
PH_H = 5.5                    # a PH side plug's height as drawn: from memory, to be checked on JST's drawing
PH_IN = 4.9                   # a PH side plug's origin from the edge its mouth is on (as the breakout v4)


def r(ref, x, y, rot=0, fp=R04, side="F"):
    return place("Resistor_SMD", fp, ref, "", x, y, rot, side=side)


def c(ref, x, y, rot=0, fp=C04, side="F"):
    return place("Capacitor_SMD", fp, ref, "", x, y, rot, side=side)


def q(ref, x, y, rot=0, fp=SOT, side="F"):
    return place("Package_TO_SOT_SMD", fp, ref, "", x, y, rot, side=side)


def block(m, height, rgb=(0.85, 0.83, 0.74)):
    """KiCad's model of this part is not installed here: a plain block instead, its plan the footprint's F.Fab
    drawing, its height given (see README.md: the heights are from memory, not from the datasheets)."""
    fp = pcbnew.FootprintLoad(FPDIR[m.GetReference()][0], FPDIR[m.GetReference()][1])
    bs = [g.GetBoundingBox() for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.F_Fab and g.GetClass() == "PCB_SHAPE"]
    x0, y0 = (pcbnew.ToMM(min(f(b) for b in bs)) for f in (lambda b: b.GetLeft(), lambda b: b.GetTop()))
    x1, y1 = (pcbnew.ToMM(max(f(b) for b in bs)) for f in (lambda b: b.GetRight(), lambda b: b.GetBottom()))
    print("  block %-4s %.2f x %.2f x %.2f" % (m.GetReference(), x1 - x0, y1 - y0, height))
    name = "block_%s.wrl" % m.GetReference()
    pcbgen.wrl_boxes(os.path.join(HERE, "models", name), [(x0, -y1, 0.0, x1, -y0, height, rgb)])
    pcbgen.model(m, "${KIPRJMOD}/models/" + name)


FPDIR = {}
_place = place


def place(lib, name, ref, value, x, y, rot=0.0, pads=None, side="F"):   # noqa: F811
    local = os.path.join(pcbgen.LIB, lib + ".pretty")
    FPDIR[ref] = (local if os.path.isdir(local) else pcbgen.FP + lib + ".pretty", name)
    return _place(lib, name, ref, value, x, y, rot, pads, side)


def npth(ref, xy, d):
    m = pcbnew.FOOTPRINT(pcbgen.board)
    m.SetReference(ref)
    m.SetPosition(pcbgen.pt(*xy))
    p = pcbnew.PAD(m)
    p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(pcbnew.VECTOR2I(mm(d), mm(d)))
    p.SetDrillSize(pcbnew.VECTOR2I(mm(d), mm(d)))
    p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
    p.SetPosition(pcbgen.pt(*xy))
    m.Add(p)
    m.Reference().SetVisible(False)
    pcbgen.board.Add(m)


def core_socket(ref):
    """The core's 38 holes (0.65 drill, as KiCad's 1.27 mm header), its outline on the silk, and the core itself as
    the footprint's 3D model, GAP above the board."""
    m = pcbnew.FOOTPRINT(pcbgen.board)
    m.SetReference(ref)
    m.SetValue("core V3")
    m.SetPosition(pcbgen.pt(CX0, CY0))
    pcbgen.board.Add(m)
    for k, (x, y) in enumerate(CORE_PINS):
        p = pcbnew.PAD(m)
        p.SetNumber(str(k + 1))
        p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetShape(pcbnew.PAD_SHAPE_RECTANGLE if k == 0 else pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.VECTOR2I(mm(1.0), mm(1.0)))
        p.SetDrillSize(pcbnew.VECTOR2I(mm(0.65), mm(0.65)))
        p.SetLayerSet(pcbnew.PAD.PTHMask())
        p.SetPosition(pcbgen.pt(CX0 + x, CY0 + y))
        m.Add(p)
    x0, y0, x1, y1 = CX0, CY0, CX0 + CORE_W, CY0 + CORE_H
    for a_, b_ in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        sh = pcbnew.PCB_SHAPE(m)
        sh.SetShape(pcbnew.SHAPE_T_SEGMENT)
        sh.SetStart(pcbgen.pt(*a_))
        sh.SetEnd(pcbgen.pt(*b_))
        sh.SetLayer(pcbnew.F_SilkS)
        sh.SetWidth(mm(0.15))
        m.Add(sh)
    if not os.environ.get("BARE"):
        # core-v3.wrl: origin the core's centre, mid-board; the model's offset is from the footprint's origin, y up
        pcbgen.model(m, "${KIPRJMOD}/../core-v3/core-v3.wrl", (CORE_W / 2, -CORE_H / 2, GAP + CORE_T / 2), mm_units=False)   # exported in 0.1 inch, VRML's unit in KiCad
    m.Reference().SetVisible(False)
    m.Value().SetVisible(False)
    return m


outline(0, 0, W, H, 2.0)
npth("MH1", M2_HOLE, 2.4)
npth("MH2", POST_HOLE, 3.6)
core_socket("U1")


WIRE = "SolderWire-1sqmm_1x01_D1.4mm_OD2.7mm"
HTSSOP = "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm"
THT = ("W1", "W2")     # these take room on both sides
if True:
    B = "B"
    # ---- TOP: the plugs, the holes, the buttons, the DRV8874 (its heat goes up) ----------------------------------
    # front edge: the battery pads, the motor's plug
    place("Connector_Wire", WIRE, "W2", "BAT-", 9.0, 2.2, 0)
    place("Connector_Wire", WIRE, "W1", "BAT+", 14.0, 2.2, 0)
    place("Package_SON", "Diodes_PowerDI3333-8", "Q1", "", 11.5, 6.1, 180)
    block(place("Connector_JST", PH2S, "J7", "motor", 21.0, 5.14, FACE["-y"]), PH_H)
    place("Package_SO", HTSSOP, "U5", "DRV8874", 24.0, 13.1, 180)
    # left edge: the stock steering servo's plug
    place("Connector_Molex", PICO5, "J2", "stock servo", 2.35, 8.3, FACE["-x"])
    # (no receiver-style ports here: this board is the standard version only, the user 2026-12-05. A car with an
    # outboard ESC, receiver or 3-wire servo gets its own expansion board)
    # right edge: the lights and fan, the power switch
    block(place("Connector_JST", PH4S, "J4", "lights fan", W - PH_IN, 16.55, FACE["+x"]), PH_H)
    block(place("Connector_JST", PH2S, "J6", "power switch", W - PH_IN, 27.95, FACE["+x"]), PH_H)
    # (the two buttons and the flashing port are on the core)
    # rear edge: the UWB tag's plug, the VTX's plug
    place("Connector_JST", SH4S, "J9", "UWB", 24.3, H - 3.3, FACE["+y"])
    block(place("XUNPU", SH6S, "J5", "VTX", 34.25, H - 3.4, FACE["+y"]), 2.95)   # (the EP2 is on the core)

    # ---- BOTTOM, under the core: the 5 V buck, the steering H bridge and its reservoir ----------------------------
    # The buck as V1's (its spacing and hand routes, ../x2201-mainboard), mirrored left-right: it is underneath. VIN
    # faces the front, where the battery's plane comes from; the inductor and the 5 V caps face the rear
    UX, UY = 6.0, 21.6
    place("Package_TO_SOT_SMD", "SOT-23-6", "U4", "LMR51430", UX, UY, 0, side=B)
    c("C1", UX - 0.5, UY - 2.8, 0, C08, B)              # 10 uF on VIN
    c("C6", UX - 2.8, UY - 1.95, 90, side=B)            # 100 nF on VIN (its datasheet, 9.2.2.6), beside the 10 uF
    r("R5", UX + 2.65, UY - 1.65, 90, side=B)          # the feedback divider, by FB (4)
    r("R3", UX + 2.65, UY + 0.35, 90, side=B)
    c("C5", UX + 0.7, UY + 2.35, 180, side=B)           # CB
    place("Inductor_SMD", "L_Changjiang_FXL0420", "L1", "4.7uH", UX - 0.1, UY + 5.25, 180, side=B)
    c("C3", UX + 0.5, UY + 9.4, 0, C08, B)
    c("C4", UX + 0.5, UY + 11.5, 0, C08, B)
    # the steering servo's H bridge and its capacitors
    place("Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm", "U6", "SA8301S", 13.5, 23.5, 90, side=B)
    place("Capacitor_Tantalum_SMD", "CP_EIA-7343-31_Kemet-D", "C10", "220uF", 14.6, 32.2, 90, side=B)
    c("C11", 10.9, 32.5, 90, C12, B)
    c("C2", 11.0, 28.0, side=B)
    c("C9", 9.5, 36.9, 0, C08, B)
    c("C12", 6.3, 10.17, 90, side=B)                     # across the servo's motor, under its plug
    # the pot's wiper to ADC_SPARE, by that pin (J2.14 of the core)
    r("R9", 2.9, 33.9, 90, side=B)
    c("C13", 2.9, 35.9, 90, side=B)
    # ---- the DRV8874's capacitors: on the top beside its pins (VM 11, VCP 12, CPH 13, CPL 14), the bulk one too ------
    c("C15", 15.6, 12.65, 270, C12)
    c("C16", 18.5, 11.3, 180)
    c("C18", 18.0, 12.88, 0)
    c("C19", 19.5, 13.95, 270)
    r("R26", 28.9, 11.2, 0, side="B")                    # IPROPI (6) to ground, underneath
    r("R1", 14.9, 6.1, 90, side=B)
    # the light's buffer
    q("U7", 30.6, 17.8, 0, "SOT-353_SC-70-5", B)
    c("C14", 33.0, 18.9, 90, side=B)
    r("R10", 28.0, 17.8, 90, side=B)
    # the power button's circuit, beside the core's right row (PWR_HOLD, BTN) and on the way to its plug
    place("Diode_SMD", SOD, "D5", "", 21.9, 20.6, 90, side=B)
    place("Diode_SMD", SOD, "D4", "", 26.8, 23.4, 90, side=B)
    q("Q6", 22.8, 24.8, 180, side=B)
    r("R28", 25.3, 23.4, 90, side=B)
    r("R16", 25.0, 20.6, 90, side=B)
    c("C20", 26.4, 20.6, 90, side=B)
    # the VTX's switch, under the power switch's plug
    q("Q2", 32.4, 29.27, side=B)
    q("Q3", 36.6, 29.27, side=B)
    r("R7", 32.0, 32.0, side=B)
    r("R8", 34.0, 32.0, side=B)
    r("R4", 36.0, 32.0, side=B)
    c("C8", 38.0, 32.0, side=B)
    c("C7", 37.0, 34.0, 0, C08, B)
    for s, x, y in (("UWB", 24.3, 32.9),):
        text(s, x, y, 0.8)

# ==== THE CIRCUIT (2026-12-05): values and nets. README.md, 「电路」, says where each came from ====================
# The parts the review asked for, and the ones the circuit needs that the trial placement had no room drawn for
if True:
    B = "B"
    r("R2", 29.6, 26.6, 180, side=B)            # the power switch's feed, 2.2k from the battery (V2's R33)
    r("R6", 23.5, 20.6, 90, side=B)            # PWR_HOLD's diode to EN through 22k (V1's to-do list, V2's R34)
    r("R11", 33.0, 16.4, 90, side=B)       # the light's data out, 100 (V2's R32)
    r("R12", 28.9, 15.3, 180, side="B")           # MOT_FAULT's pull-up, 10k (V2's R37; the review)
    r("R13", 30.0, 36.6, side=B)           # SER_RX from the VTX's TX, 4.7k (V2's R38)
    r("R14", 30.0, 37.8, side=B)           # SER_TX to the VTX's RX, 1k (V1's R19)
    r("R15", 26.6, 36.6, side=B)           # POS_RX from the UWB tag's TX, 4.7k
    r("R17", 26.6, 37.8, side=B)           # POS_TX to the UWB tag's RX, 1k
    r("R18", 2.75, 22.3, 90, side=B)           # AUX1's pull-down, 100k: the H bridge's inputs float in reset
    r("R19", 4.3, 37.5, 0, side=B)           # AUX2's pull-down, 100k

VALUES = {
    "W1": "BAT+", "W2": "BAT-", "Q1": "DMN3008SFG-7", "R1": "10k",
    "U5": "DRV8874PWPR", "C15": "22uF 25V", "C16": "100nF", "C18": "100nF", "C19": "22nF", "R26": "2.2k", "R12": "10k",
    "J7": "PH2.0 2P side (motor)",
    "U4": "LMR51430XDDCR", "C1": "10uF", "C6": "100nF", "R3": "22k", "R5": "3k", "C5": "100nF", "L1": "4.7uH",
    "C3": "22uF", "C4": "22uF",
    "U6": "SA8301S", "C10": "220uF 6.3V polymer", "C11": "100uF 6.3V X5R", "C2": "100nF", "C9": "10uF", "C12": "100nF",
    "R9": "1k", "C13": "100nF", "R18": "100k", "R19": "100k", "J2": "PicoBlade 5P side (steering servo)",
    "U7": "74AHCT1G125", "C14": "100nF", "R10": "100k", "R11": "100", "J4": "PH2.0 4P side (lights fan)",
    "D4": "1N4148WS", "D5": "B5819WS", "Q6": "AO3400", "R28": "10k", "R16": "100k", "C20": "100nF", "R2": "2.2k",
    "R6": "22k", "J6": "PH2.0 2P side (power switch)",
    "Q2": "AO3401", "Q3": "AO3400", "R8": "100k", "R7": "100k", "R4": "1k", "C8": "100nF", "C7": "10uF",
    "J5": "SH1.0 6P (VTX)", "R13": "4.7k", "R14": "1k", "J9": "SH1.0 4P (UWB)", "R15": "4.7k", "R17": "1k",
}
NETLIST = {
    # the battery and the reverse guard, as V1: low side, drain to BAT-, sources the board's ground, R1 lifts the gate
    # (DMN3008SFG-7: 1-3 source, 4 gate, 5 the tab, drain)
    "W1": {"1": "VBAT"}, "W2": {"1": "BAT_N"},
    "Q1": {"1": "GND", "2": "GND", "3": "GND", "4": "Q1G", "5": "BAT_N"}, "R1": {"1": "VBAT", "2": "Q1G"},
    # the brushed ESC, DRV8874 as V1 (datasheet SLVSF66A, pin functions): PMODE (16) high = PWM mode; IMODE (7) to
    # ground = fixed off-time, automatic retry; nSLEEP (3) and VREF (5) on 3V3. ITRIP = 3.3 V / (450 uA/A x 2.2k) =
    # 3.3 A (V2's 2.2k, V1's to-do). nFAULT (4) is open-drain: R12 pulls it up. IPROPI (6) is ISENSE on the core
    "U5": {"1": "MOT_IN1", "2": "MOT_IN2", "3": "3V3", "4": "MOT_FAULT", "5": "3V3", "6": "ISENSE", "7": "GND",
           "8": "MOT_A", "9": "GND", "10": "MOT_B", "11": "VBAT", "12": "VCP", "13": "CPH", "14": "CPL", "15": "GND",
           "16": "3V3", "17": "GND"},
    "C15": {"1": "VBAT", "2": "GND"}, "C16": {"1": "VBAT", "2": "GND"}, "C18": {"1": "VBAT", "2": "VCP"},
    "C19": {"1": "CPH", "2": "CPL"}, "R26": {"1": "ISENSE", "2": "GND"}, "R12": {"1": "MOT_FAULT", "2": "3V3"},
    "J7": {"1": "MOT_A", "2": "MOT_B", "MP": "GND"},
    # the 5 V buck, LMR51430 as V1 (datasheet SLUSEF4A table 6-1: 1 GND, 2 SW, 3 VIN, 4 FB, 5 EN, 6 CB):
    # 0.6 V x (1 + 22k / 3k) = 5.0 V; CB 100 nF; 10 uF + 100 nF in, 2 x 22 uF out
    "U4": {"1": "GND", "2": "SW", "3": "VBAT", "4": "FB", "5": "EN_SW", "6": "CB"},
    "C1": {"1": "VBAT", "2": "GND"}, "C6": {"1": "VBAT", "2": "GND"}, "R3": {"1": "5V", "2": "FB"},
    "R5": {"1": "FB", "2": "GND"}, "C5": {"1": "CB", "2": "SW"}, "L1": {"1": "SW", "2": "5V"},
    "C3": {"1": "5V", "2": "GND"}, "C4": {"1": "5V", "2": "GND"},
    # the stock steering servo, as the breakout v4: J2 1 the pot's end (GND), 2 its wiper, 3 its other end (3V3), 4 / 5
    # the motor. SA8301S (SOIC-8: 1 NC, 2 INA, 3 INB, 4 VDD, 5 OUTB, 6 AGND, 7 PGND, 8 OUTA), INA on AUX2, INB on
    # AUX1, 5 V; 220 uF across its supply (its datasheet's C0, per the breakout v4), 100 uF + 10 uF + 100 nF at VDD,
    # 100 nF across the motor. The wiper to ADC_SPARE (GPIO10) through 1k, 100 nF to ground
    "J2": {"1": "GND", "2": "POT_W", "3": "3V3", "4": "STEER_A", "5": "STEER_B", "MP": "GND"},
    "U6": {"2": "AUX2", "3": "AUX1", "4": "5V", "5": "STEER_A", "6": "GND", "7": "GND", "8": "STEER_B"},
    "C10": {"1": "5V", "2": "GND"}, "C11": {"1": "5V", "2": "GND"}, "C2": {"1": "5V", "2": "GND"},
    "C9": {"1": "5V", "2": "GND"}, "C12": {"1": "STEER_A", "2": "STEER_B"},
    "R9": {"1": "POT_W", "2": "ADC_SPARE"}, "C13": {"1": "ADC_SPARE", "2": "GND"},
    "R18": {"1": "AUX1", "2": "GND"}, "R19": {"1": "AUX2", "2": "GND"},
    # the lights: 74AHCT1G125 (1 /OE, 2 A, 3 GND, 4 Y, 5 VCC; TI SN74AHCT1G125 table 4-1), 5 V out; R10 holds its
    # input low while the S3 is in reset (the review); R11 100 in series (V2). J4: 1 data, 2 5V, 3 GND, 4 5V (the fan)
    "U7": {"1": "GND", "2": "LED", "3": "GND", "4": "LIGHT_Y", "5": "5V"}, "C14": {"1": "5V", "2": "GND"},
    "R10": {"1": "LED", "2": "GND"}, "R11": {"1": "LIGHT_Y", "2": "LIGHT"},
    "J4": {"1": "LIGHT", "2": "5V", "3": "GND", "4": "5V", "MP": "GND"},
    # the power switch, as V1 with V2's two resistors: the button puts the battery (through R2) on PWR_KEY, D4 lifts
    # EN_SW, the buck starts, the S3 holds EN_SW through D5 and R6 from PWR_HOLD. Q6 turns a press into a low on BTN
    # (the S3's internal pull-up). R6 keeps EN under VIN when the board is fed 5 V with no battery (LMR51430: EN no
    # more than VIN + 0.3 V)
    "J6": {"1": "BTN_A", "2": "PWR_KEY", "MP": "GND"}, "R2": {"1": "VBAT", "2": "BTN_A"},
    "D4": {"1": "EN_SW", "2": "PWR_KEY"}, "R28": {"1": "PWR_KEY", "2": "GND"},
    "Q6": {"1": "PWR_KEY", "2": "GND", "3": "BTN"},
    "D5": {"1": "EN_HOLD", "2": "PWR_HOLD"}, "R6": {"1": "EN_HOLD", "2": "EN_SW"},
    "R16": {"1": "EN_SW", "2": "GND"}, "C20": {"1": "EN_SW", "2": "GND"},
    # the VTX's switch, as V1: VTX_EN high turns Q3 on, Q3 pulls Q2's gate down, Q2 passes the battery. R7 (through R4)
    # holds VTX_EN low in reset. 10 uF + 100 nF at its plug (breakout v4). J5: 1 VTX, 2 GND, 3 its RX, 4 its TX
    "Q2": {"1": "Q2G", "2": "VBAT", "3": "VTX"}, "Q3": {"1": "Q3G", "2": "GND", "3": "Q2G"},
    "R8": {"1": "Q2G", "2": "VBAT"}, "R7": {"1": "Q3G", "2": "GND"}, "R4": {"1": "VTX_EN", "2": "Q3G"},
    "C8": {"1": "VTX", "2": "GND"}, "C7": {"1": "VTX", "2": "GND"},
    "J5": {"1": "VTX", "2": "GND", "3": "VTX_RX", "4": "VTX_TX", "MP": "GND"},
    "R13": {"1": "VTX_TX", "2": "SER_RX"}, "R14": {"1": "SER_TX", "2": "VTX_RX"},
    # the UWB tag (not chosen yet): 1 5V, 2 GND, 3 its RX, 4 its TX
    "J9": {"1": "5V", "2": "GND", "3": "UWB_RX", "4": "UWB_TX", "MP": "GND"},
    "R15": {"1": "UWB_TX", "2": "POS_RX"}, "R17": {"1": "POS_TX", "2": "UWB_RX"},
}


def core_nets():
    """The socket's 38 holes take their nets from the core itself (../core-v3/core-v3.kicad_pcb, its J2 and J3): each
    hole matched by position to the core's pad above it, none copied by hand. The core lies face up on this board, its
    pins down, unturned and unmirrored: its (x, y) is ours less (CX0, CY0). Anything that does not match stops the run."""
    core = pcbnew.LoadBoard(os.path.join(os.path.dirname(HERE), "core-v3", "core-v3.kicad_pcb"))
    cp = {}
    for m in core.GetFootprints():
        if m.GetReference() in ("J2", "J3"):
            for p_ in m.Pads():
                cp[(round(pcbnew.ToMM(p_.GetPosition().x), 2), round(pcbnew.ToMM(p_.GetPosition().y), 2))] = (
                    m.GetReference() + "." + p_.GetNumber(), p_.GetNetname())
    sock = pcbgen.board.FindFootprintByReference("U1")
    used, out = set(), {}
    if len(cp) != 38 or len(list(sock.Pads())) != 38:
        raise SystemExit("core socket: %d core pins, %d holes, not 38" % (len(cp), len(list(sock.Pads()))))
    for p_ in sock.Pads():
        x, y = pcbnew.ToMM(p_.GetPosition().x) - CX0, pcbnew.ToMM(p_.GetPosition().y) - CY0
        hit_ = [k for k in cp if abs(k[0] - x) < 0.005 and abs(k[1] - y) < 0.005]
        if len(hit_) != 1 or hit_[0] in used or not cp[hit_[0]][1]:
            raise SystemExit("core socket: hole %s at (%.2f, %.2f) of the core has no single core pin over it" % (p_.GetNumber(), x, y))
        used.add(hit_[0])
        out[p_.GetNumber()] = cp[hit_[0]][1]
        CORE_PIN_OF[p_.GetNumber()] = cp[hit_[0]][0]
    return out


CORE_PIN_OF = {}
NETLIST["U1"] = core_nets()
_core = set(NETLIST["U1"].values())
_mine = {n for r_, d in NETLIST.items() if r_ != "U1" for n in d.values()}
for n_ in ("5V", "GND", "3V3", "VBAT", "ISENSE", "ADC_SPARE", "MOT_IN1", "MOT_IN2", "MOT_FAULT", "AUX1", "AUX2", "SER_RX",
           "SER_TX", "POS_RX", "POS_TX", "BTN", "LED", "PWR_HOLD", "VTX_EN"):
    if n_ not in _core or n_ not in _mine:
        raise SystemExit("net %s: on the core's pins %s, used here %s" % (n_, n_ in _core, n_ in _mine))
for m_ in pcbgen.board.GetFootprints():
    ref_ = m_.GetReference()
    if ref_ in VALUES:
        m_.SetValue(VALUES[ref_])
    for p_ in m_.Pads():
        n_ = NETLIST.get(ref_, {}).get(p_.GetNumber())
        if n_:
            p_.SetNet(pcbgen.net(n_))
print("core socket: 38 holes matched to the core's J2 / J3 by position;",
      ", ".join("%s=%s" % (CORE_PIN_OF[k], NETLIST["U1"][k]) for k in ("1", "19", "20", "38")))
if os.environ.get("DUMP"):
    for m_ in sorted(pcbgen.board.GetFootprints(), key=lambda m: m.GetReference()):
        print(m_.GetReference(), "B" if m_.IsFlipped() else "F", " ".join(
            "%s:%s@%.2f,%.2f" % (p_.GetNumber(), p_.GetNetname(), pcbnew.ToMM(p_.GetPosition().x), pcbnew.ToMM(p_.GetPosition().y))
            for p_ in m_.Pads() if p_.GetNumber()))
    sys.exit()


def boxes():
    """{ref or ref.b: (side, box)}: courtyards; a through-hole part's pads on the other side; the core's on the top
    is its whole outline (nothing under it on the top), underneath only its two rows of pads."""
    out = {"U1": ("F", (CX0, CY0, CX0 + CORE_W, CY0 + CORE_H))}
    px, py = [CX0 + x for x, _ in CORE_PINS], [CY0 + y for _, y in CORE_PINS]
    for k, (a, b) in enumerate(((0, 19), (19, 38))):
        out["U1.b%d" % k] = ("B", (min(px[a:b]) - 0.7, min(py[a:b]) - 0.7, max(px[a:b]) + 0.7, max(py[a:b]) + 0.7))
    for m in pcbgen.board.GetFootprints():
        ref = m.GetReference()
        if ref in ("U1", "MH1", "MH2"):
            continue
        side = "B" if m.IsFlipped() else "F"
        b = m.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd).BBox()
        out[ref] = (side, tuple(pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())))
        if ref in THT:
            pb = [p.GetBoundingBox() for p in m.Pads()]
            out[ref + ".b"] = ("B", (min(pcbnew.ToMM(p.GetLeft()) for p in pb) - 0.2, min(pcbnew.ToMM(p.GetTop()) for p in pb) - 0.2,
                                     max(pcbnew.ToMM(p.GetRight()) for p in pb) + 0.2, max(pcbnew.ToMM(p.GetBottom()) for p in pb) + 0.2))
    return out


def hit(a, b):
    return a[0] < b[2] - 0.01 and b[0] < a[2] - 0.01 and a[1] < b[3] - 0.01 and b[1] < a[3] - 0.01


def near(box, xy, rad):
    dx = max(box[0] - xy[0], 0, xy[0] - box[2])
    dy = max(box[1] - xy[1], 0, xy[1] - box[3])
    return math.hypot(dx, dy) < rad - 0.01


def check():
    bb = boxes()
    bad = []
    refs = sorted(bb)
    plugs = ("J2", "J4", "J5", "J6", "J7", "J9")      # a plug's courtyard passes the edge its mouth is on
    for i, a in enumerate(refs):
        sa, A = bb[a]
        for b in refs[i + 1:]:
            sb, Bx = bb[b]
            if sa == sb and hit(A, Bx) and a.split(".")[0] != b.split(".")[0] and not (a[0] == "P" and b[0] == "P"):
                bad.append(f"{a} over {b} ({sa})")
        for k, (xy, rad) in KEEP.items():
            if near(A, xy, KEEP_B if sa == "B" else 2.0 if a == "U1" else rad):   # the core is GAP up: only the screw's head
                bad.append(f"{a} in {k}'s room ({sa})")
        if a.split(".")[0] not in plugs and not a.startswith("U1") and (
                A[0] < EDGE - 0.01 or A[1] < EDGE - 0.01 or A[2] > W - EDGE + 0.01 or A[3] > H - EDGE + 0.01):
            bad.append(f"{a} off the board: {A}")
    for ref in plugs:
        print("  %-4s x %.2f..%.2f  y %.2f..%.2f" % (ref, bb[ref][1][0], bb[ref][1][2], bb[ref][1][1], bb[ref][1][3]))
    for line in bad:
        print("  BAD:", line)
    n = {s: len([1 for k, v in bb.items() if v[0] == s and "." not in k]) for s in "FB"}
    print("board %.1f x %.1f = %.0f mm2; %d parts on the top, %d underneath; %d overlaps or misfits"
          % (W, H, W * H, n["F"], n["B"], len(bad)))
    return not bad


ok = check()

# ==== THE ROUTING (2026-12-05) =========================================================================================
# Four layers (README.md, 「层数」):
#   F.Cu   the plugs, the DRV8874 and its capacitors; the battery's + from its pad to the DRV8874 (a 1.2 mm bus), the
#          motor's two lines, BAT- to the reverse guard's tab (a pour); a ground pour over the rest
#   In1    ground, solid: every return, the DRV8874's thermal pad, the buck's
#   In2    two planes: VBAT (the battery after the guard) along the front, down a tongue to the buck's input under the
#          core, down a strip along the core's left row to its VBAT pin, and down the right side to the VTX's switch;
#          5 V over the rest (the servo's H bridge, the lights, the UWB plug; the core's 5V pin by a track underneath)
#   B.Cu   the small parts, signals; a ground pour
# As the core (../core-v3/gen_pcb.py): (1) PRE, copper laid by hand: the power, the motor, the buck's switching node,
# its feedback, the charge pump; (2) a via beside every ground / 5 V / VBAT pad of a part into its plane (plane_plan);
# (3) Freerouting on F and B for the rest, 1 and 2 protected; (4) the pours, stitching vias, stubs pruned. THE ROUTING
# IS KEPT in expansion-v3.ses and read back; REROUTE=1 routes again (after any change to the placement, the nets or
# PRE). PLACE=1: placement only. Rules: JLCPCB 4-layer, tracks 0.2 and up, 0.2 apart, vias 0.5 / 0.3 (0.6 / 0.3 on
# the power class), copper 0.3 from the edge.
mm = pcbgen.mm
CLEAR = 0.2                    # every net: Freerouting keeps only an item's own class clearance, so all the same
POUR_CLEAR = 0.25
CLASSES = [("PWR", 0.5, 0.2, ["VBAT", "BAT_N", "MOT_A", "MOT_B", "SW", "5V", "VTX", "STEER_A", "STEER_B"]),
           ("LOGIC_PWR", 0.3, CLEAR, ["3V3", "LIGHT", "LIGHT_Y"])]
P_VBAT = [(0.3, 0.3), (39.7, 0.3), (39.7, 33.4), (30.8, 33.4), (30.8, 20.4), (34.0, 20.4), (34.0, 9.8), (10.15, 9.8),
          (10.15, 21.3), (2.6, 21.3), (2.6, 30.9), (0.3, 30.9)]
P_5V = [(0.3, 31.2), (2.9, 31.2), (2.9, 21.6), (10.45, 21.6), (10.45, 10.1), (33.7, 10.1), (33.7, 20.1), (30.5, 20.1),
        (30.5, 33.7), (39.7, 33.7), (39.7, 39.7), (0.3, 39.7)]
SES = os.path.join(HERE, "expansion-v3.ses")
FR = os.path.join(os.path.dirname(HERE), "tools", "freerouting-1.9.0.jar")
LAYER = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}


def P(ref, n):
    return pcbgen.pad(pcbgen.board.FindFootprintByReference(ref), n)


class Copper:
    """What is on the board, for dropping vias where they clear everything else (the core's)."""

    def __init__(self):
        self.pads, self.segs, self.vias = [], [], []
        for m in pcbgen.board.GetFootprints():
            for p in m.Pads():
                b = p.GetBoundingBox()
                box = tuple(pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
                f, k = p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu)
                self.pads.append((p.GetNetname(), box, f or not k, k or not f, m.GetReference(), p.GetNumber(),
                                  p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD))
        for t in pcbgen.board.GetTracks():
            if isinstance(t, pcbnew.PCB_VIA):
                self.vias.append((t.GetNetname(), pcbnew.ToMM(t.GetPosition().x), pcbnew.ToMM(t.GetPosition().y),
                                  pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2))
            else:
                a_, b_ = t.GetStart(), t.GetEnd()
                self.segs.append((t.GetNetname(), {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B"}.get(t.GetLayer(), "I"),
                                  pcbnew.ToMM(a_.x), pcbnew.ToMM(a_.y), pcbnew.ToMM(b_.x), pcbnew.ToMM(b_.y),
                                  pcbnew.ToMM(t.GetWidth()) / 2))

    @staticmethod
    def seg_d(px, py, x0, y0, x1, y1):
        dx, dy = x1 - x0, y1 - y0
        L = dx * dx + dy * dy
        t_ = 0 if L == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L))
        return math.hypot(px - x0 - t_ * dx, py - y0 - t_ * dy)

    @staticmethod
    def room(x, y):
        if not (0.85 < y < H - 0.85 and 0.85 < x < W - 0.85):
            return False
        return all(math.hypot(x - hx, y - hy) > 3.3 for hx, hy in (M2_HOLE, POST_HOLE)) and not any(
            a <= x <= c_ and b <= y <= d for a, b, c_, d in NO_VIA)

    def clear(self, x, y, r, top=None, own=None, net="GND"):
        """A round of copper, radius r, at x, y on the top / the bottom / every layer (a via, top None): True if it
        clears every other net by 0.2 (and a via stays off pads of its own net too, and off every via)."""
        for net_, (x0, y0, x1, y1), f, k, ref, num, smd in self.pads:
            if top is not None and not (f if top else k):
                continue
            if (ref, num) == own:
                continue
            g = r + (0.2 if net_ != net else (-10 if top is not None else 0.1))
            if not smd and net_ != net and top is None:
                g = r + 0.3                       # a hole: hole to hole
            if x0 - g < x < x1 + g and y0 - g < y < y1 + g:
                return False
        for net_, l_, x0, y0, x1, y1, hw in self.segs:
            if net_ != net and (top is None or l_ == ("F" if top else "B")) and self.seg_d(x, y, x0, y0, x1, y1) < hw + r + 0.2:
                return False
        for net_, vx, vy, vr in self.vias:
            d_ = math.hypot(x - vx, y - vy)
            if top is None and d_ < vr + r + 0.3:
                return False
            if top is not None and net_ != net and d_ < vr + r + 0.2:
                return False
        return True


def _inside(pts, x, y):
    n, c_ = len(pts), False
    for k in range(n):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c_ = not c_
    return c_


def in_plane(net, x, y, m=0.5):
    pts = {"5V": P_5V, "VBAT": P_VBAT}.get(net)
    return pts is None or all(_inside(pts, x + dx, y + dy) for dx in (-m, 0, m) for dy in (-m, 0, m))


LAID = set()
VR = pcbgen.VIA_D / 2
# no via here: In2's VBAT strip down the left row of the core's pins (it reaches the core's VBAT pin) is narrow; a
# via in it would cut the pin off the plane
NO_VIA = [(0.0, 9.8, 2.9, 31.0)]


def lay(r_):
    for l_, pts in r_.get("runs", []):
        pcbgen.track(pts, r_["net"], r_["w"], LAYER[l_])
    for v in r_.get("vias", []):
        x, y = v[:2]
        if (round(x, 3), round(y, 3)) not in LAID:
            LAID.add((round(x, 3), round(y, 3)))
            pcbgen.via(x, y, r_["net"])


def plane_plan(net, skip=(), n_per=None):
    """Every SMD pad of a plane net (not the refs in skip) gets a via beside it and a short track, unless a via of its
    net is on it or within reach already (the core's). Returns what it could not place."""
    cu = Copper()
    missed = []
    for net_, (x0, y0, x1, y1), f, k, ref, num, smd in list(cu.pads):
        if net_ != net or not smd or ref in skip or ref == "U1":
            continue
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if any(v[0] == net and x0 - 0.35 <= v[1] <= x1 + 0.35 and y0 - 0.35 <= v[2] <= y1 + 0.35 for v in cu.vias):
            continue
        if any(s_[0] == net and s_[1] == ("F" if f else "B") and (cu.seg_d(cx, cy, *s_[2:6]) < 0.05) for s_ in cu.segs):
            continue                               # a hand-laid track of its net starts on it

        def path_ok(vx, vy):
            steps = max(2, int(math.hypot(vx - cx, vy - cy) / 0.1))
            return all(cu.clear(cx + (vx - cx) * i / steps, cy + (vy - cy) * i / steps, 0.125, top=f, own=(ref, num), net=net)
                       for i in range(steps + 1))
        got = False
        for rr in [0.5 + 0.05 * i for i in range(34)]:
            for a_ in range(24):
                vx, vy = cx + rr * math.cos(a_ * math.pi / 12), cy + rr * math.sin(a_ * math.pi / 12)
                if cu.room(vx, vy) and in_plane(net, vx, vy) and cu.clear(vx, vy, VR, net=net) and path_ok(vx, vy):
                    cu.vias.append((net, vx, vy, VR))
                    cu.segs.append((net, "F" if f else "B", cx, cy, vx, vy, 0.125))
                    LAID.add((round(vx, 3), round(vy, 3)))
                    pcbgen.via(vx, vy, net)
                    pcbgen.track([(cx, cy), (vx, vy)], net, 0.25, pcbnew.F_Cu if f else pcbnew.B_Cu)
                    got = True
                    break
            if got:
                break
        if not got:
            missed.append(ref + "." + num)
    print(f"   {net}: pads left without a via: {missed}")
    return missed


def zone(net_, layer, pts, clearance=POUR_CLEAR, priority=0):
    z = pcbnew.ZONE(pcbgen.board)
    z.SetLayer(layer)
    z.SetNet(pcbgen.net(net_))
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(mm(x), mm(y))
    z.SetLocalClearance(mm(clearance))
    z.SetMinThickness(mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(priority)
    pcbgen.board.Add(z)
    return z


def board_rect(inset=0.3, ch=1.2):
    x0, y0, x1, y1 = inset, inset, W - inset, H - inset
    return [(x0 + ch, y0), (x1 - ch, y0), (x1, y0 + ch), (x1, y1 - ch), (x1 - ch, y1), (x0 + ch, y1), (x0, y1 - ch), (x0, y0 + ch)]


def rules():
    """Net classes on the board itself: Freerouting gets its track widths from these."""
    ns = pcbgen.board.GetDesignSettings().m_NetSettings
    df = ns.GetDefaultNetclass()
    df.SetTrackWidth(mm(0.2))
    df.SetClearance(mm(CLEAR))
    df.SetViaDiameter(mm(0.5))
    df.SetViaDrill(mm(0.3))
    for name, w, cl, nets in CLASSES:
        nc = pcbnew.NETCLASS(name)
        nc.SetTrackWidth(mm(w))
        nc.SetClearance(mm(cl))
        nc.SetViaDiameter(mm(0.6 if w >= 0.4 else 0.5))
        nc.SetViaDrill(mm(0.3))
        ns.SetNetclass(name, nc)
        for n in nets:
            ns.SetNetclassPatternAssignment(n, name)
    pcbgen.board.SynchronizeNetsAndNetClasses(True)


FIXED = set()


def freeroute(passes=100):
    """The signals, by Freerouting: the hand-laid copper and the planes' vias protected; In1 and In2 are power layers
    in the DSN, so it routes on F and B only."""
    dsn = os.path.join(HERE, "route.dsn")
    pcbnew.ExportSpecctraDSN(pcbgen.board, dsn)
    t = open(dsn).read()
    for l_ in ("In1.Cu", "In2.Cu"):
        old = "(layer %s\n      (type signal)" % l_
        assert old in t, l_
        t = t.replace(old, "(layer %s\n      (type power)" % l_)
    lines = t.split("\n")
    mine = [k for k, ln in enumerate(lines) if "(type route)" in ln]
    if not FIXED:
        FIXED.update(lines[k].strip() for k in mine)
    kept = 0
    for k in mine:
        if lines[k].strip() in FIXED:
            lines[k] = lines[k].replace("(type route)", "(type protect)")
            kept += 1
    print(f"   to Freerouting: {kept} pieces protected, {len(mine) - kept} it may move")
    open(dsn, "w").write("\n".join(lines))
    subprocess.run(["java", "-jar", FR, "-de", dsn, "-do", SES, "-mp", str(passes), "-mt", "1"], check=True,
                   cwd=os.path.dirname(FR), capture_output=True)
    os.remove(dsn)


def import_ses():
    """KiCad stops reading a session at its placement block: strip it."""
    t = open(SES).read()
    a, b = t.find("  (placement"), t.find("  (routes")
    if a >= 0 and b > a:
        t = t[:a] + t[b:]
    tmp = SES + ".tmp"
    open(tmp, "w").write(t)
    ok_ = pcbnew.ImportSpecctraSES(pcbgen.board, tmp)
    os.remove(tmp)
    if not ok_:
        raise RuntimeError("SES import failed")


def drc_json():
    import json
    rpt = OUT + ".json"
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    pcbgen.board.Save(OUT)
    subprocess.run([pcbgen.CLI, "pcb", "drc", "--refill-zones", "--format", "json", "--severity-all", "-o", rpt, OUT],
                   capture_output=True)
    j = json.load(open(rpt))
    os.remove(rpt)
    return j


def unrouted():
    import re
    out = []
    for u in drc_json().get("unconnected_items", []):
        n = re.search(r"\[([^\]]+)\]", u["items"][0].get("description", ""))
        out.append(n.group(1) if n else "?")
    return out


def prune():
    """Stubs that lead nowhere (a via laid for the router that it did not use), as KiCad finds them."""
    n = 0
    for _ in range(6):
        dead = {i["uuid"] for v in drc_json()["violations"] if v["type"] in ("track_dangling", "via_dangling") for i in v["items"]}
        if not dead:
            break
        for t_ in list(pcbgen.board.GetTracks()):
            if t_.m_Uuid.AsString() in dead:
                pcbgen.board.Remove(t_)
                n += 1
    print("pruned", n, "dangling stubs")


def stitch():
    """Ground vias on a grid wherever there is still room after the routing: they tie the outer pours down."""
    cu = Copper()
    n = 0
    y = 1.2
    while y < H - 1.1:
        x = 1.2
        while x < W - 1.1:
            if cu.room(x, y) and cu.clear(x, y, VR) and all(math.hypot(x - v[1], y - v[2]) > 1.6 for v in cu.vias):
                pcbgen.via(x, y, "GND")
                cu.vias.append(("GND", x, y, VR))
                n += 1
            x += 0.4
        y += 0.4
    print("stitching vias:", n)


def islands():
    """Every separate piece of the outer ground pours tied to In1: a via in each piece that has none (the core's)."""
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    cu = Copper()
    holes = [(v[1], v[2]) for v in cu.vias if v[0] == "GND"]
    holes += [((b_[0] + b_[2]) / 2, (b_[1] + b_[3]) / 2) for n_, b_, f, k, ref, num, smd in cu.pads if n_ == "GND" and not smd]
    added, bare = 0, []
    for z in pcbgen.board.Zones():
        if z.GetIsRuleArea() or z.GetNetname() != "GND" or z.GetLayer() not in (pcbnew.F_Cu, pcbnew.B_Cu):
            continue
        poly = z.GetFilledPolysList(z.GetLayer())
        for i in range(poly.OutlineCount()):
            if any(poly.Contains(pcbgen.pt(x, y), i) for x, y in holes):
                continue
            bb = poly.Outline(i).BBox()
            x0, y0, x1, y1 = (pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
            spot = None
            y = y0 + 0.3
            while y < y1 and not spot:
                x = x0 + 0.3
                while x < x1:
                    if (cu.room(x, y)
                            and all(poly.Contains(pcbgen.pt(x + dx, y + dy), i) for dx, dy in ((0.3, 0), (-0.3, 0), (0, 0.3), (0, -0.3)))
                            and cu.clear(x, y, VR)):
                        spot = (x, y)
                        break
                    x += 0.05
                y += 0.05
            if spot:
                pcbgen.via(*spot, "GND")
                cu.vias.append(("GND", spot[0], spot[1], VR))
                holes.append(spot)
                added += 1
            else:
                bare.append((z.GetLayerName(), round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)))
    print("ground pour pieces given a via:", added, "| none fits in:", bare)


def tent():
    for t in pcbgen.board.GetTracks():
        if isinstance(t, pcbnew.PCB_VIA):
            t.SetFrontTentingMode(pcbnew.TENTING_MODE_TENTED)
            t.SetBackTentingMode(pcbnew.TENTING_MODE_TENTED)


def report():
    """DRC, by kind; every error and every unconnected item printed."""
    j = drc_json()
    kinds, shown = {}, []
    for v in j.get("violations", []):
        kinds[(v["type"], v["severity"])] = kinds.get((v["type"], v["severity"]), 0) + 1
        if v["severity"] == "error" or v["type"] not in ("silk_overlap", "silk_over_copper", "lib_footprint_mismatch",
                                                          "lib_footprint_issues", "silk_edge_clearance"):
            shown.append("   %s %s | %s" % (v["severity"], v["type"], " | ".join(
                "%s @%.2f,%.2f" % (i.get("description", "")[:60], i["pos"]["x"], i["pos"]["y"]) for i in v["items"])))
    for s_ in shown[:80]:
        print(s_)
    un = j.get("unconnected_items", [])
    for u in un:
        print("   open |", " | ".join(f'{i.get("description", "")[:50]} @{i["pos"]["x"]:.2f},{i["pos"]["y"]:.2f}' for i in u["items"]))
    print("DRC:", {f"{k[0]} ({k[1]})": n for k, n in sorted(kinds.items())}, "| unconnected:", len(un))
    return kinds, len(un)


# ---- PRE: the copper laid by hand ------------------------------------------------------------------------------
UXY = (UX, UY)
PRE = [
    # the battery's +: a 1.2 mm bus on the top from its pad down between the reverse guard and the motor's plug to the
    # DRV8874's bulk capacitor (C15), on to VM (11) past C16 and C18; vias into In2's VBAT on the way
    {"net": "VBAT", "w": 1.2, "runs": [("F", [(14.0, 2.2), (15.2, 3.4), (15.2, 11.18), (15.6, 11.18)])],
     "vias": [(15.2, 6.5), (15.2, 8.0), (15.2, 9.2)]},
    {"net": "VBAT", "w": 0.6, "runs": [("F", [(15.6, 11.18), (16.54, 12.12), (17.6, 12.12)])]},
    {"net": "VBAT", "w": 0.4, "runs": [("F", [(17.6, 12.12), (21.5, 12.12)]), ("F", [(17.52, 12.12), (17.52, 12.78)]),
                                       ("F", [(18.98, 11.3), (18.98, 12.12)])]},
    # R1 (the guard's gate resistor, underneath) to the bus; the gate leaves on a via, boxed in by the tab and sources
    {"net": "VBAT", "w": 0.3, "runs": [("B", [P("R1", 1), (15.2, 7.2)])], "vias": [(15.2, 7.2)]},
    {"net": "Q1G", "w": 0.25, "runs": [("F", [(13.3, P("Q1", 4)[1]), (13.95, 4.7)]), ("B", [(13.95, 4.7), P("R1", 2)])],
     "vias": [(13.95, 4.7)]},
    # the motor's return: the sources' vias down to In1
    {"net": "GND", "w": 0.3, "runs": [], "vias": [(13.95, 6.35), (13.95, 7.3)]},
    # the motor: OUT1 (8) up the right and across to the plug's pin 1, OUT2 (10) out to the left and up to its pin 2;
    # narrow at the pins, 0.8 after
    {"net": "MOT_A", "w": 0.4, "runs": [("F", [(26.4, P("U5", 8)[1]), (26.4, 10.15)])]},
    {"net": "MOT_A", "w": 0.8, "runs": [("F", [(26.4, 10.15), (25.45, 9.2), (P("J7", 1)[0], 9.2)])]},
    {"net": "MOT_B", "w": 0.4, "runs": [("F", [(21.6, P("U5", 10)[1]), (19.85, P("U5", 10)[1]), (19.85, 10.2)])]},
    {"net": "MOT_B", "w": 0.8, "runs": [("F", [(19.85, 10.2), (19.85, 9.3), (P("J7", 2)[0], 9.0)])]},
    # the charge pump: VCP (12) to C18, CPH (13) and CPL (14) to C19
    # the core's 5V pin (its whole supply) sits in In2's VBAT strip down the left row: underneath, straight across to
    # a via in the 5V plane
    {"net": "5V", "w": 0.5, "runs": [("B", [P("U1", 1), (11.2, P("U1", 1)[1])])], "vias": [(11.2, P("U1", 1)[1])]},
    # the light plug's 5V (2): no room for a via beside it inside the 5V plane, so along the top to a via by the
    # buffer, which feeds U7 (5) and C14 underneath
    {"net": "5V", "w": 0.3, "runs": [("F", [P("J4", 2), (30.2, P("J4", 2)[1]), (29.95, P("J4", 2)[1] + 0.25), (29.95, 19.9)]),
                                     ("B", [(29.95, 19.9), (30.7, 19.19), P("U7", 5)]),
                                     ("B", [(30.7, 19.19), (32.81, 19.19), P("C14", 1)])],
     "vias": [(29.95, 19.9)]},
    {"net": "VCP", "w": 0.2, "runs": [("F", [(21.6, P("U5", 12)[1]), P("C18", 2)])]},
    {"net": "CPH", "w": 0.2, "runs": [("F", [(21.6, P("U5", 13)[1]), (20.2, P("U5", 13)[1]), P("C19", 1)])]},
    {"net": "CPL", "w": 0.2, "runs": [("F", [(21.6, P("U5", 14)[1]), (20.2, P("U5", 14)[1]), P("C19", 2)])]},
    # its ground pins (7, 9, 15) straight into the thermal pad; six vias in the pad down to In1 and the bottom
    {"net": "GND", "w": 0.3, "runs": [("F", [(21.6, P("U5", 9)[1]), (22.6, P("U5", 9)[1])]),
                                      ("F", [(21.6, P("U5", 15)[1]), (22.6, P("U5", 15)[1])]),
                                      ("F", [(26.4, P("U5", 7)[1]), (25.4, P("U5", 7)[1])])],
     "vias": [(24.0 + dx, 13.1 + dy) for dx in (-0.75, 0.75) for dy in (-1.6, 0.0, 1.6)]},
    # nSLEEP (3) and VREF (5) on 3V3, nFAULT (4) between them: a via straight out of each 3V3 pin, joined underneath
    # and on to R12 (nFAULT's pull-up); nFAULT and IPROPI (6) out between the vias to their own, down to R12 and R26
    {"net": "3V3", "w": 0.25, "runs": [("F", [(27.3, P("U5", 3)[1]), (28.2, P("U5", 3)[1])]),
                                       ("F", [(27.3, P("U5", 5)[1]), (28.2, P("U5", 5)[1])]),
                                       ("B", [(28.2, P("U5", 5)[1]), (28.2, P("U5", 3)[1]), P("R12", 2)]),
                                       ("F", [(20.6, P("U5", 16)[1]), (20.0, 15.75)])],
     "vias": [(28.2, P("U5", 3)[1]), (28.2, P("U5", 5)[1]), (20.0, 15.75)]},
    {"net": "MOT_FAULT", "w": 0.2, "runs": [("F", [(27.3, P("U5", 4)[1]), (29.05, P("U5", 4)[1])]),
                                            ("B", [(29.05, P("U5", 4)[1]), (29.41, 14.4), P("R12", 1)])],
     "vias": [(29.05, P("U5", 4)[1])]},
    {"net": "ISENSE", "w": 0.2, "runs": [("F", [(27.3, P("U5", 6)[1]), (29.05, P("U5", 6)[1])]),
                                         ("B", [(29.05, P("U5", 6)[1]), P("R26", 1)])],
     "vias": [(29.05, P("U5", 6)[1])]},
    # the buck, V1's hand routes mirrored left-right (it is underneath here): GND (1) to a via under the body; SW (2)
    # out round the left and below to C5 and L1; CB (6) to C5; FB (4) joining R5 / R3; EN (5) on a via under the body;
    # VIN (3) to C1 and C6
    {"net": "GND", "w": 0.3, "runs": [("B", [(5.2, P("U4", 1)[1]), (5.9, 23.15)])], "vias": [(5.9, 23.15)]},
    {"net": "SW", "w": 0.4, "runs": [("B", [(4.5, P("U4", 2)[1]), (3.7, P("U4", 2)[1]), (3.7, 24.7), (P("L1", 1)[0], 24.7),
                                            (P("L1", 1)[0], 25.6)])]},
    {"net": "SW", "w": 0.3, "runs": [("B", [P("C5", 2), (P("C5", 2)[0], 24.7)])]},
    {"net": "CB", "w": 0.25, "runs": [("B", [(P("U4", 6)[0], 22.85), P("C5", 1)])]},
    {"net": "FB", "w": 0.2, "runs": [("B", [P("R5", 1), P("R3", 2)]), ("B", [(P("R5", 1)[0], P("U4", 4)[1]), P("U4", 4)])]},
    {"net": "EN_SW", "w": 0.25, "runs": [("B", [(6.8, P("U4", 5)[1]), (6.05, P("U4", 5)[1])])], "vias": [(6.05, P("U4", 5)[1])]},
    {"net": "VBAT", "w": 0.5, "runs": [("B", [(4.7, P("U4", 3)[1]), (P("C1", 1)[0], 20.1), P("C1", 1)])]},
    {"net": "VBAT", "w": 0.3, "runs": [("B", [P("C6", 1), (3.6, P("U4", 3)[1]), (4.5, P("U4", 3)[1])])]},
    # the inductor's 5 V pad: two vias beside it into In2's 5 V
    {"net": "5V", "w": 0.5, "runs": [("B", [(3.15, 26.3), (3.6, 26.3)]), ("B", [(3.15, 27.4), (3.6, 27.4)])],
     "vias": [(3.15, 26.3), (3.15, 27.4)]},
]


def route():
    for m in pcbgen.board.GetFootprints():          # the library's silkscreen lines are 0.12; JLC prints 0.15 and up
        for g_ in m.GraphicalItems():
            if g_.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and hasattr(g_, "SetWidth") and 0 < g_.GetWidth() < mm(0.15):
                g_.SetWidth(mm(0.15))
    pcbgen.board.GetDesignSettings().m_HoleClearance = mm(0.25)
    # nothing within 0.3 of the board's edge, nor in its rounded corners; no copper round the two holes (the M2 boss
    # and the post under the board, 2.7: as V1). The router does not know these rules otherwise
    for box in ((0, 0, W, 0.3), (0, H - 0.3, W, H), (0, 0, 0.3, H), (W - 0.3, 0, W, H)):
        pcbgen.keepout(*box)
    for cx, cy, sx, sy in ((0, 0, 1, 1), (W, 0, -1, 1), (0, H, 1, -1), (W, H, -1, -1)):
        pcbgen.keepout(0, 0, 0, 0, pts=[(cx, cy), (cx + sx * 1.2, cy), (cx, cy + sy * 1.2)])
    t_ = 2.7 * 0.4142
    for x, y in (M2_HOLE, POST_HOLE):
        pcbgen.keepout(0, 0, 0, 0, pts=[(x + dx, y + dy) for dx, dy in
                                        ((t_, -2.7), (2.7, -t_), (2.7, t_), (t_, 2.7), (-t_, 2.7), (-2.7, t_), (-2.7, -t_), (-t_, -2.7))])
    rules()
    pcbgen.project(OUT, CLASSES, default=(0.2, CLEAR), rules={"min_copper_edge_clearance": 0.3})
    for r_ in PRE:
        lay(r_)
    plane_plan("GND")
    plane_plan("5V")
    plane_plan("VBAT")
    zone("GND", pcbnew.In1_Cu, board_rect())
    zone("VBAT", pcbnew.In2_Cu, P_VBAT)
    zone("5V", pcbnew.In2_Cu, P_5V)
    # BAT- from its pad to the reverse guard's tab, on the top
    zone("BAT_N", pcbnew.F_Cu, [(6.7, 0.35), (12.25, 0.35), (12.25, 8.3), (6.7, 8.3)], priority=2)
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    before = len(pcbgen.board.GetTracks())
    if os.environ.get("REROUTE") or not os.path.exists(SES):
        for k in range(3):
            freeroute()
            import_ses()
            left = [n for n in unrouted() if n not in ("GND",)]
            print("   pass", k + 1, "left:", left)
            if not left:
                break
    else:
        import_ses()
    print("tracks and vias:", before, "before the router,", len(pcbgen.board.GetTracks()), "after")
    for l_ in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone("GND", l_, board_rect())
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    stitch()
    islands()
    prune()
    tent()
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())


if ok and not os.environ.get("PLACE"):
    pcbgen.layers(4)
    route()
save(OUT)
if ok and not os.environ.get("PLACE"):
    report()
VIEWS = [("top", ["--side", "top", "--zoom", "0.85"], 1500, 1300),
         ("bottom", ["--side", "bottom", "--zoom", "0.85"], 1500, 1300),
         ("stack", ["--side", "top", "--rotate", "-55,0,-30", "--perspective", "--zoom", "0.8"], 1800, 1300),
         ("stack_rear", ["--side", "top", "--rotate", "-60,0,150", "--perspective", "--zoom", "0.8"], 1800, 1300),
         ("stack_side", ["--side", "left", "--zoom", "2.6"], 1800, 600),
         ("stack_front", ["--side", "front", "--zoom", "2.6"], 1800, 600)]
for name, args, w, h in VIEWS:
    png = os.path.join(HERE, "expansion-v3_" + name + ".png")
    subprocess.run([pcbgen.CLI, "pcb", "render", *args, "--width", str(w), "--height", str(h), "-o", png, OUT],
                   check=True, capture_output=True)
    print("drew", png)
# FAB=1: Gerbers, BOM and placement file for JLCPCB (parts on both sides). LCSC numbers: the ones V1 / V2 / the
# breakout used, and the new ones looked up 2026-12-05 on lcsc.com; left blank where none was found (README)
if os.environ.get("FAB") and ok:
    PH2S = "JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal"
    pcbgen.LCSC.update({
        ("DRV8874PWPR", "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm"): "C1855818",   # as V1 / V2
        ("DMN3008SFG-7", "Diodes_PowerDI3333-8"): "C384563",                                       # as V1 / V2
        ("100uF 6.3V X5R", "C_1206_3216Metric"): "C15008",                                         # as the breakout
        ("PicoBlade 5P side (steering servo)", "Molex_PicoBlade_53261-0571_1x05-1MP_P1.25mm_Horizontal"): "C17256390",
        ("PH2.0 2P side (motor)", PH2S): "C295747",                                                # JST S2B-PH-SM4-TB, as V1
        ("PH2.0 2P side (power switch)", PH2S): "C295747",
        ("SH1.0 4P (UWB)", "JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal"): "C160404",          # JST SM04B-SRSS-TB
        ("SH1.0 6P (VTX)", "XUNPU_WAFER-SH1.0-6PWB_1x06-1MP_P1.00mm_Horizontal"): "C3029345",      # XUNPU, as the breakout
        ("220uF 6.3V polymer", "CP_EIA-7343-31_Kemet-D"): "C49332975",                             # TA6R3M220AR18
        ("74AHCT1G125", "SOT-353_SC-70-5"): "C20617900",                                           # UMW SN74AHCT1G125DCKR
        ("2.2k", "R_0402_1005Metric"): "C25879",                                                   # 0402WGF2201TCE
        ("22nF", "C_0402_1005Metric"): "C1532",                                                    # 50 V
        # none found: SA8301S (U6, the user buys it), JST S4B-PH-SM4-TB (J4)
    })
    pcbgen.fab(OUT, fitted="UQCRDJL")
sys.exit(0 if ok else 1)
