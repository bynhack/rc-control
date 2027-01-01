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

SEED = os.environ.get("SEED", "0")              # the router's result depends on it; this one routes everything
if os.environ.get("PYTHONHASHSEED") != SEED:     # sets of strings iterate in a different order every run otherwise,
    os.environ["PYTHONHASHSEED"] = SEED          # and the router's result changes with it (as the core)
    os.execv(sys.executable, [sys.executable] + sys.argv)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import shutil  # noqa: E402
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

R08, C08, C12, R12_ = "R_0805_2012Metric", "C_0805_2012Metric", "C_1206_3216Metric", "R_1206_3216Metric"   # 0805 at the smallest (the user, 2026-12-07)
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


def r(ref, x, y, rot=0, fp=R08, side="F"):
    return place("Resistor_SMD", fp, ref, "", x, y, rot, side=side)


def c(ref, x, y, rot=0, fp=C08, side="F"):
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


# the outline: four corners R2 as V1 (2026-12-10, the user: the UWB plug J9 is gone, and with it the rear right
# corner's R0.5, which was there only for J9's tab)
CORNER_R = {}                      # {(right, rear): radius}; the others 2.0


def outline_r(x0, y0, x1, y1, rr):
    r_ = {(i, j): rr.get((i, j), 2.0) for i in (0, 1) for j in (0, 1)}
    xs, ys = (x0, x1), (y0, y1)
    for a, b in (((0, 0), (1, 0)), ((1, 0), (1, 1)), ((1, 1), (0, 1)), ((0, 1), (0, 0))):
        (i0, j0), (i1, j1) = a, b
        dx, dy = (i1 - i0), (j1 - j0)
        p0 = (xs[i0] + dx * r_[a], ys[j0] + dy * r_[a])
        p1 = (xs[i1] - dx * r_[b], ys[j1] - dy * r_[b])
        sg = pcbnew.PCB_SHAPE(pcbgen.board)
        sg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        sg.SetStart(pcbgen.pt(*p0))
        sg.SetEnd(pcbgen.pt(*p1))
        sg.SetLayer(pcbnew.Edge_Cuts)
        sg.SetWidth(mm(0.1))
        pcbgen.board.Add(sg)
    for (i, j), rc in r_.items():
        cx, cy = xs[i] + (rc if i == 0 else -rc), ys[j] + (rc if j == 0 else -rc)
        sx, sy = (-1 if i == 0 else 1), (-1 if j == 0 else 1)
        arc = pcbnew.PCB_SHAPE(pcbgen.board)
        arc.SetShape(pcbnew.SHAPE_T_ARC)
        arc.SetArcGeometry(pcbgen.pt(cx + sx * rc, cy), pcbgen.pt(cx + sx * rc * 0.7071, cy + sy * rc * 0.7071), pcbgen.pt(cx, cy + sy * rc))
        arc.SetLayer(pcbnew.Edge_Cuts)
        arc.SetWidth(mm(0.1))
        pcbgen.board.Add(arc)


outline_r(0, 0, W, H, CORNER_R)
npth("MH1", M2_HOLE, 2.4)
npth("MH2", POST_HOLE, 3.6)
core_socket("U1")


WIRE = "SolderWire-1sqmm_1x01_D1.4mm_OD2.7mm"
ESOP = "SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm"
USBC = "USB_C_Receptacle_HRO_TYPE-C-31-M-12"
THT = ("W1", "W2", "W3", "W4", "W5", "W6", "W7", "J1", "U5")     # these take room on both sides (U5: its pad's hole, soldered from underneath)


def esop_with_hole(m, drill=1.2, ring=1.9):
    """SA8336E's exposed pad (ESOP-8, its drawing: 3.302 x 2.413) with a plated hole: the pad on the top for the
    chip, the same pad underneath for an iron, which melts the solder through to the chip's pad. The hole itself is
    a round pad of its own (all numbered 9), so the inner layers see only its ring: In2's VSW passes beside it."""
    for p in list(m.Pads()):
        if p.GetNumber() == "9":
            q = pcbnew.PAD(m)                      # the hole
            q.SetNumber("9")
            q.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            q.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
            q.SetSize(pcbnew.VECTOR2I(mm(ring), mm(ring)))
            q.SetDrillSize(pcbnew.VECTOR2I(mm(drill), mm(drill)))
            q.SetLayerSet(pcbnew.PAD.PTHMask())
            q.SetFPRelativePosition(p.GetFPRelativePosition())
            m.Add(q)
            u = pcbnew.PAD(p)                      # the same pad underneath, for the iron
            ls = pcbnew.LSET()
            for l in (pcbnew.B_Cu, pcbnew.B_Mask):
                ls.AddLayer(l)
            u.SetLayerSet(ls)
            m.Add(u)
            ls = pcbnew.LSET()                     # the chip's pad: top copper and mask, no paste over the hole
            for l in (pcbnew.F_Cu, pcbnew.F_Mask):
                ls.AddLayer(l)
            p.SetLayerSet(ls)
        elif p.GetNumber() == "":
            m.Remove(p)                            # the paste-only windows: no paste over a hole
    return m


# the 78M05s' ground copper underneath (2026-12-10): U2's under the core between its rows, behind its legs; U3's
# from the core's right row to the 220 uF, the motor driver's hole pad (ground too) at its front left
# (routing round) the bottom's tracks kept out of a box round each tab (0.8 past the pad), its ground vias inside
HEAT = {"U2": [(8.7, 18.9), (15.7, 18.9), (15.7, 26.6), (8.7, 26.6)],
        "U3": [(21.2, 11.6), (28.2, 11.6), (28.2, 18.9), (21.2, 18.9)]}
# the tabs' ground vias to In1: a 1.0 grid over each tab, kept wherever every layer has room (heat_vias()); U3's only
# right of x 23 (In2's VSW strip runs under its left edge to the core's front)
HEAT_TABS = {"U2": (9.5, 19.66, 15.3, 26.06), "U3": (23.0, 12.04, 27.5, 18.44)}

if True:
    B = "B"
    # ---- TOP: the plugs, the holes, the motor driver (its heat goes up), the power switch's P-FET ----------------
    # front edge (2026-12-08, the user): the motor's plug in the middle, the steering servo's to its right, the battery
    # pads and the reverse guard to its left
    place("Connector_Wire", WIRE, "W2", "BAT-", 7.0, 2.2, 0)
    place("Connector_Wire", WIRE, "W1", "BAT+", 12.0, 2.2, 0)
    # the reverse guard (2026-12-10, the user: "Q1 换成和原车一样的 CJQ4406A"): SOP-8, 1-3 S, 4 G, 5-8 D. On the top
    # (the hot plate; the battery's copper on the top as before): its drains (5-8) on the left, straight behind BAT-'s
    # pad, the sources (1-3) on the right to ground vias, the gate (4) at the front right corner
    place("Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm", "Q1", "CJQ4406A", 9.5, 7.6, 180)
    # the motor's leads soldered on, as the battery's (2026-12-08, the user): two pads in the middle, OUTA's on the left
    # (2026-12-08, the user: on the front edge, in line with the battery's; a little left of the middle, so the
    # servo plug's four lines can step back behind them between W4 and J2, in front of the post)
    place("Connector_Wire", WIRE, "W3", "MA", 17.4, 2.2, 0)
    place("Connector_Wire", WIRE, "W4", "MB", 21.7, 2.2, 0)
    j2_ = place("Connector_Molex", PICO5, "J2", "stock servo", 31.0, 2.32, FACE["-y"])   # its back near the post: see check()
    for g_ in j2_.GraphicalItems():       # its courtyard's back 0.25 past the pads (the library's 0.5): clear of the post's hole
        if g_.GetLayer() == pcbnew.F_CrtYd:
            for get_, set_ in ((g_.GetStart, g_.SetStart), (g_.GetEnd, g_.SetEnd)):
                v_ = get_()
                if abs(pcbnew.ToMM(v_.y) - (2.32 + 3.7)) < 0.1:   # (its back still 1.88 from the post's centre: see check())
                    set_(pcbnew.VECTOR2I(v_.x, mm(2.32 + 3.45)))
    # right edge (2026-12-08, the user: the VTX's plug on the right), front to rear: the lights' pads, the power
    # button's, the VTX's plug (mouth out to the right, by the P-FET whose drain feeds it). The fan's pads to the left
    # edge in front of the core, where the VTX's plug was. Pads: 2.54 mm through-hole (1.0 hole, 1.7 pad), labelled
    place(HDR, "PinHeader_1x03_P2.54mm_Vertical", "W6", "LED", 37.9, 9.5)
    # (2026-12-10, no UWB: the rear right corner free) the button's pads 1.0 back, level with the old U8 (its BTN pin) and
    # 3.3 clear of the lights' pads; the VTX plug 2.5 back, 3.3 clear of the button's, into the room J9 left
    place(HDR, "PinHeader_1x02_P2.54mm_Vertical", "W5", "SW", 37.9, 19.6)
    block(place("XUNPU", SH6S, "J5", "VTX", W - 3.4, 30.5, FACE["+x"]), 2.95)
    place(HDR, "PinHeader_1x02_P2.54mm_Vertical", "W7", "FAN", 2.1, 8.0)
    # rear edge, right of the core: USB-C (its mouth 1.05 out: its back clears the M2 screw's head). 2026-12-10: 0.7
    # right (the UWB plug gone), its shell 2.8 from the core's edge, as far as 0.5 from the VTX plug allows
    place("Connector_USB", USBC, "J1", "USB-C", 27.6, H - 2.55, FACE["+y"])
    # the main motor's H bridge, SA8336E: its outputs (8, 7 OUTA; 6, 5 OUTB) face the plug, OUTA under pin 1;
    # VM (4) and GND (3) at the far side, the 22 uF and 100 nF right beside them; 100 nF across the outputs
    # (2026-12-08, placed from scratch: straight behind the motor's pads, OUTA's pins (8, 7) right behind W3, OUTB's
    # (6, 5) behind W4, 3 mm of copper between; in front of the core; VM (4) at the back right, its capacitors beside it)
    MX_, MY_ = W / 2 - 0.45, 10.2
    esop_with_hole(place("Package_SO", ESOP, "U5", "SA8336E", MX_, MY_, 90))
    c("C16", 23.4, 11.4, 90)
    c("C15", 25.65, 11.4, 90, C12)
    c("C24", MX_, 5.4, 0)                              # on top, between the motor pads and the outputs, across the two pours                     # underneath, between the plug and the outputs (the 5V link runs at y 12.7)
    # the power switch: LTC2950-2 and the P-FET it drives
    # the power switch (2026-12-08, from scratch): the LTC2950 by the button's pads, the P-FET behind it by the VTX plug
    # (its drain, VSW, feeds the VTX and the buck just underneath); VBAT comes on In2
    q("Q4", 29.0, 25.4, 180)                   # its source on In2's VBAT, which comes down to it
    r("R21", 28.2, 29.0, 90)           # gate to source, underneath right of it (USB-C's legs and D- below)
    c("C23", 30.4, 29.0, 90)
    r("R22", 26.0, 29.0, 90)              # EN to the gate, underneath beside the LTC2950
    # (2026-12-15, the user: the LTC2950 gone, too dear; the V1 / V2 discrete switch back, V2 bench-tested 2026-12-11)
    # all on the top where U8, C21, C22 were, between the core's right row and the button's pads. By the button: R2
    # (battery to its pad 1), Q6 (the button's level to the core's BTN), R28 (pull-down). Beside the core: the OR of
    # the button and the core's hold (D4, D5) into EN_SW, held by R16 / C20, driving Q7, which pulls PS_EN (R22) low
    r("R2", 34.0, 16.8, 0)                      # VBAT (1, left) to BTN_A (2), on to W5's pad 1 right of it
    q("Q6", 33.9, 19.85, 180)                   # G (1) and S (2) right, by R28 and W5; D (3) left, to the core's BTN
    r("R28", 34.0, 22.9, 180)                   # PWR_KEY (1) right, by W5's pad 2; GND (2) left
    place("Diode_SMD", SOD, "D5", "", 22.0, 21.2, 180)   # A (2) left, at the core's PWR_HOLD pin; K (1) right
    place("Diode_SMD", SOD, "D4", "", 28.4, 21.2, 0)     # K (1) left, to EN_SW; A (2) right, from PWR_KEY
    r("R16", 23.0, 17.9, 0)                     # EN_SW's pull-down, 100k (routing round 7: 0.5 forward, clear of SER_RX's via)
    c("C20", 27.0, 18.4, 0)                     # and its 100 nF
    q("Q7", 24.8, 25.1, 270)                    # G (1) and S (2) up, G to EN_SW; D (3) down, PS_EN to R22 (routing round 7: 0.5 back, for a third lane above it)
    # (routing round 7) the two diodes' names on the assembly drawing (F.Fab; the silk carries no names on this board)
    # sat 1 mm off their bodies, over C20 and Q7: centred on the body and 0.5 high, as the 0805s'
    for ref_ in ("D4", "D5"):
        m_ = pcbgen.board.FindFootprintByReference(ref_)
        for g_ in m_.GraphicalItems():
            if isinstance(g_, pcbnew.PCB_TEXT) and g_.GetText() == "${REFERENCE}":
                g_.SetPosition(m_.GetPosition())
                g_.SetTextSize(pcbnew.VECTOR2I(mm(0.5), mm(0.5)))
                g_.SetTextThickness(mm(0.08))
    # ---- BOTTOM (2026-12-09, round 4: spread out; the core's underside used, its two rows of pins kept clear for the
    # iron) --------------------------------------------------------------------------------------------------------
    # under the core, left column (x 5): the helpers on the core's left-row signals, each level with its pin
    r("R18", 5.0, 23.52, 0, side=B)           # AUX1's pull-down, 100k: the H bridge's inputs float in reset
    r("R9", 5.0, 32.41, 0, side=B)            # POT_W to ADC_SPARE, 1k, by the ADC pin
    c("C13", 5.0, 34.95, 0, side=B)            # its 100 nF
    r("R19", 5.0, 37.7, 0, side=B)           # AUX2's pull-down, 100k
    # 5 V (2026-12-10, the user: "照原车改成两颗 78M05"): no buck; two 78M05 (TO-252-2; CJ7805 since the routing round: 1 IN, 2 / tab GND,
    # 3 OUT), as the stock car, each fed from VSW with a 10 uF in and a 100 nF out. Underneath both: the top has no
    # room for a 6.6 x 10 part (the core over its left half at 2.5 mm, the right half full); their tabs on the bottom's
    # ground pour, a patch of it kept clear round each (HEAT below) with vias to In1.
    # U2, the logic's (the core's 5V pin, the light's buffer and pads, the fan, USB's diode): under the core where the
    # buck was, its leads to the front, where VSW crosses in front of the core on In2; its caps in front of its legs
    UX, UY = 12.4, 21.6
    place("Package_TO_SOT_SMD", "TO-252-2", "U2", "CJ7805", UX, UY, 270, side=B)
    c("C1", UX - 2.6, 13.5, 180, side=B)                # VSW pads at the legs
    c("C3", UX + 2.6, 13.5, 0, side=B)
    # (2026-12-10, routing round: CJ7805, 1.5 A, the user) each regulator's protection diode, B5819WS from OUT (anode)
    # back to IN (cathode), as CJ7805's datasheet 9.1: U2's in front of its caps (0.5 clear of R1 and of the caps)
    place("Diode_SMD", SOD, "D2", "", 13.2, 10.95, 0, side=B)      # K (1) left, to C1's VSW; A (2) right, to C3's 5V
    # U3, the steering's alone (5V_STEER: SA8301S's VDD, C2, C10): right of the core's right row, behind the motor
    # driver, under the P-FET, 3 mm left of the 220 uF; its leads to the rear (VSW from the P-FET's drain), caps behind
    SX, SY = 24.6, 16.5                                  # (its left 0.5 from the motor driver's hole pad)
    place("Package_TO_SOT_SMD", "TO-252-2", "U3", "CJ7805", SX, SY, 90, side=B)     # IN (1) on the right, OUT (3) on the left
    c("C4", SX + 2.6, 24.6, 0, side=B)
    c("C5", SX - 2.6, 24.6, 180, side=B)
    # U3's behind its caps (0.5 clear of them), its courtyard 2.7 clear of the M2 boss (the room underneath)
    place("Diode_SMD", SOD, "D3", "", 26.2, 27.2, 180, side=B)     # K (1) right, to C4's VSW; A (2) left, to C5's 5V_STEER
    # their heat: the bottom's ground pour kept whole round each tab (no tracks; ground vias to In1 through it), the
    # rest of the board's pours on top of that. Drawn on Dwgs.User for the placement pictures; the router keeps out.
    for k_, pts_ in HEAT.items():
        for a_, b_ in zip(pts_, pts_[1:] + pts_[:1]):
            sh_ = pcbnew.PCB_SHAPE(pcbgen.board)
            sh_.SetShape(pcbnew.SHAPE_T_SEGMENT)
            sh_.SetStart(pcbgen.pt(*a_))
            sh_.SetEnd(pcbgen.pt(*b_))
            sh_.SetLayer(pcbnew.Dwgs_User)
            sh_.SetWidth(mm(0.15))
            pcbgen.board.Add(sh_)
    # front right: the steering servo's H bridge right under its plug, VDD's 100 nF in front of its pin 4 (left of
    # it, clear of the lines leaving its inputs), the 100 nF across the motor behind it, the 220 uF behind that
    place("Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm", "U6", "SA8301S", 35.7, 3.05, 0, side=B)   # (round 4: by the right edge, its pads 1.6 past the post's keep-out, 0.3 in from the front right corner's arc: 2026-12-09)
    c("C2", 29.7, 1.55, 180, side=B)
    c("C12", 34.4, 7.35, 0, side=B)
    place("Capacitor_Tantalum_SMD", "CP_EIA-7343-31_Kemet-D", "C10", "220uF", 33.64, 15.0, 90, side=B)
    r("R1", 10.0, 9.8, 90, side=B)            # the reverse guard's gate, behind it
    # the light's buffer
    q("U7", 34.6, 12.04, 0, "SOT-353_SC-70-5")     # by the light's pads, on top
    c("C14", 34.3, 9.65, 0)
    r("R10", 34.3, 14.5, 0)
    # USB-C: CC pull-downs under the plug's body, between its pegs, 2 mm clear of the shell's slots; VBUS's diode
    r("R23", 26.3, 37.8, 270, side=B)
    r("R24", 28.9, 37.8, 270, side=B)
    place("Diode_SMD", SOD, "D1", "", 30.0, 31.3, 0, side=B)   # in front of the plug's pads, beside VBUS's via
    # the VTX plug's: one column under it, 2.6 apart
    r("R13", 36.2, 26.2, 0, side=B)           # SER_RX from the VTX's TX, 4.7k (V2's R38)
    r("R14", 36.2, 28.8, 0, side=B)           # SER_TX to the VTX's RX, 1k (V1's R19)
    c("C7", 36.2, 31.4, 0, side=B)
    c("C8", 36.2, 34.0, 0, side=B)
    for s, x, y, z in (("B-", 4.5, 2.2, 1.0), ("B+", 13.0, 4.35, 1.0), ("MA", 16.0, 4.6, 1.0),
                       ("MB", 23.1, 4.6, 1.0), ("FAN", 2.1, 5.9, 0.8), ("+", 4.0, 8.0, 0.9), ("-", 4.0, 10.54, 0.9),
                       ("LED", 37.9, 7.3, 0.8),
                       ("SW", 37.9, 17.6, 0.8), ("VTX", 32.7, 30.5, 0.8)):
        text(s, x, y, z)
    # the LED pads' names underneath, beside the pads (2026-12-09): on the top they sat on U7 / C14 / R10's pads, and
    # the 1.1 between those and the pads holds the header's own outline
    for s, y in (("5V", 9.5), ("D", 12.04), ("G", 14.58)):
        text(s, 36.3, y, 0.8, layer=pcbnew.B_SilkS, rot=90 if len(s) > 1 else 0)

VALUES = {
    "W1": "BAT+", "W2": "BAT-", "W3": "MA", "W4": "MB", "W5": "SW", "W6": "LED", "W7": "FAN", "Q1": "CJQ4406A", "R1": "10k",
    "U5": "SA8336E", "C15": "22uF 25V", "C16": "100nF", "C24": "100nF", 
    "R2": "1k", "R28": "10k", "R16": "100k", "C20": "100nF", "D4": "B5819WS", "D5": "B5819WS", "Q6": "AO3400",
    "Q7": "AO3400", "Q4": "AO3401", "R21": "100k", "R22": "10k",
    "C23": "100nF",
    "U2": "CJ7805", "C1": "10uF", "C3": "100nF", "U3": "CJ7805", "C4": "10uF", "C5": "100nF", "D2": "B5819WS", "D3": "B5819WS",
    "U6": "SA8301S", "C10": "220uF 6.3V polymer", "C2": "100nF", "C12": "100nF",
    "R9": "1k", "C13": "100nF", "R18": "100k", "R19": "100k", "J2": "PicoBlade 5P side (steering servo)",
    "U7": "74AHCT1G125", "C14": "100nF", "R10": "100k",
    "J1": "USB-C", "R23": "5.1k", "R24": "5.1k", "D1": "B5819WS",
    "C8": "100nF", "C7": "10uF",
    "J5": "SH1.0 6P (VTX)", "R13": "4.7k", "R14": "1k",
}
DNP = ("C10",)         # (2026-12-11, user: C10 not fitted, pads and copper kept; CJ7805 datasheet 9.1 / 9.2: over 20 uF wants an input resistor, there is none)
NETLIST = {
    # the battery and the reverse guard, as V1: low side, drain to BAT-, sources the board's ground, R1 lifts the gate
    # (DMN3008SFG-7: 1-3 source, 4 gate, 5 the tab, drain). VBAT is the battery, always there
    "W1": {"1": "VBAT"}, "W2": {"1": "BAT_N"},
    "Q1": {"1": "GND", "2": "GND", "3": "GND", "4": "Q1G", "5": "BAT_N", "6": "BAT_N", "7": "BAT_N", "8": "BAT_N"},   # CJQ4406A
    "R1": {"1": "VBAT", "2": "Q1G"},
    # the main motor, SA8336E (SA8336-CN-V1.2: 1 INA, 2 INB, 3 GND, 4 VM, 5 / 6 OUTB, 7 / 8 OUTA, the pad GND; INA /
    # INB have 30-60k pull-downs inside, so the motor stands still while the S3 is in reset; INA = INB = low draws
    # 0.6 uA). VM on the battery itself: 22 uF + 100 nF at VM, 100 nF across the outputs (its notes 2-4)
    "U5": {"1": "MOT_IN1", "2": "MOT_IN2", "3": "GND", "4": "VBAT", "5": "MOT_B", "6": "MOT_B", "7": "MOT_A",
           "8": "MOT_A", "9": "GND"},
    "C15": {"1": "VBAT", "2": "GND"}, "C16": {"1": "VBAT", "2": "GND"}, "C24": {"1": "MOT_A", "2": "MOT_B"},
    "W3": {"1": "MOT_A"}, "W4": {"1": "MOT_B"},        # the motor's pads: OUTA's on the left, OUTB's on the right
    # (2026-12-15, the user) the LTC2950 gone: V1 / V2's discrete switch. The button joins BTN_A (the battery through
    # R2 1k, a limit should its wire touch ground) to PWR_KEY (R28 10k down). PWR_KEY or the core's PWR_HOLD (high =
    # stay on) through D4 / D5 into EN_SW (R16 100k, C20 100 nF down), the gate of Q7 (AO3400), which pulls PS_EN low:
    # through R22 the P-FET's gate. Q6 (AO3400) gives the core the button: BTN (GPIO39) low while pressed. No R6
    # (V2's 22k was for the buck's EN, gone). AO3400 SOT-23: 1 G, 2 S, 3 D
    "R2": {"1": "VBAT", "2": "BTN_A"}, "W5": {"1": "BTN_A", "2": "PWR_KEY"}, "R28": {"1": "PWR_KEY", "2": "GND"},
    "D4": {"1": "EN_SW", "2": "PWR_KEY"}, "D5": {"1": "EN_SW", "2": "PWR_HOLD"},
    "R16": {"1": "EN_SW", "2": "GND"}, "C20": {"1": "EN_SW", "2": "GND"},
    "Q7": {"1": "EN_SW", "2": "GND", "3": "PS_EN"}, "Q6": {"1": "PWR_KEY", "2": "GND", "3": "BTN"},
    # AO3401 (SOT-23: 1 G, 2 S, 3 D): source the battery, drain the switched battery VSW
    "Q4": {"1": "Q4G", "2": "VBAT", "3": "VSW"}, "R21": {"1": "Q4G", "2": "VBAT"}, "C23": {"1": "Q4G", "2": "VBAT"},
    "R22": {"1": "PS_EN", "2": "Q4G"},
    # 5 V (2026-12-10): two 78M05 as the stock car (CJ7805, JSCJ: 1 IN, 2 GND, the tab GND, 3 OUT). U2 the logic's
    # 5V; U3 the steering H bridge's own 5V_STEER (the stock car: one 78M05 for the SA8301 alone)
    "U2": {"1": "VSW", "2": "GND", "3": "5V"}, "C1": {"1": "VSW", "2": "GND"}, "C3": {"1": "5V", "2": "GND"},
    "U3": {"1": "VSW", "2": "GND", "3": "5V_STEER"}, "C4": {"1": "VSW", "2": "GND"}, "C5": {"1": "5V_STEER", "2": "GND"},
    # (2026-12-10) CJ7805 (C21706) for both; a B5819WS across each, cathode (1) to IN, anode (2) to OUT: CJ7805's
    # datasheet 9.1 (an input shorted with a big output capacitor, or the output above the input: USB on 5V, the 220 uF)
    "D2": {"1": "VSW", "2": "5V"}, "D3": {"1": "VSW", "2": "5V_STEER"},
    # the stock steering servo, as the breakout v4 (SA8301S, SOIC-8: 1 NC, 2 INA, 3 INB, 4 VDD, 5 OUTB, 6 AGND,
    # 7 PGND, 8 OUTA); 220 uF + 100 nF on its 5 V. The wiper to ADC_SPARE through 1k, 100 nF to ground
    "J2": {"1": "GND", "2": "POT_W", "3": "3V3", "4": "STEER_A", "5": "STEER_B", "MP": "GND"},
    "U6": {"2": "AUX2", "3": "AUX1", "4": "5V_STEER", "5": "STEER_A", "6": "GND", "7": "GND", "8": "STEER_B"},
    "C10": {"1": "5V_STEER", "2": "GND"}, "C2": {"1": "5V_STEER", "2": "GND"}, "C12": {"1": "STEER_A", "2": "STEER_B"},
    "R9": {"1": "POT_W", "2": "ADC_SPARE"}, "C13": {"1": "ADC_SPARE", "2": "GND"},
    "R18": {"1": "AUX1", "2": "GND"}, "R19": {"1": "AUX2", "2": "GND"},
    # the lights: 74AHCT1G125 (1 /OE, 2 A, 3 GND, 4 Y, 5 VCC), 5 V out straight to the pads. W6: 5V, data, GND;
    # W7: the fan, 5V and GND
    "U7": {"1": "GND", "2": "LED", "3": "GND", "4": "LIGHT", "5": "5V"}, "C14": {"1": "5V", "2": "GND"},
    "R10": {"1": "LED", "2": "GND"},
    "W6": {"1": "5V", "2": "LIGHT", "3": "GND"},       # the lights' pads: 5V, data, ground, front to back
    "W7": {"1": "5V", "2": "GND"},                     # the fan's pads: + front, - behind
    # USB-C (HRO TYPE-C-31-M-12): 5.1k on each CC (a sink); VBUS through a Schottky to the 5 V rail; D+ / D- of both
    # rows joined, to GPIO20 / GPIO19; SBU open; the shell to ground
    "J1": {**{p_: "VBUS" for p_ in ("A4", "A9", "B4", "B9")}, **{p_: "GND" for p_ in ("A1", "A12", "B1", "B12", "SH")},
           "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN"},
    "R23": {"1": "CC1", "2": "GND"}, "R24": {"1": "CC2", "2": "GND"}, "D1": {"1": "5V", "2": "VBUS"},
    # the VTX: on VSW (switched with the car), 10 uF + 100 nF at its plug. J5: 1 power, 2 GND, 3 its RX, 4 its TX
    "C8": {"1": "VSW", "2": "GND"}, "C7": {"1": "VSW", "2": "GND"},
    "J5": {"1": "VSW", "2": "GND", "3": "VTX_RX", "4": "VTX_TX", "MP": "GND"},
    "R13": {"1": "VTX_TX", "2": "SER_RX"}, "R14": {"1": "SER_TX", "2": "VTX_RX"},
    # no UWB (2026-12-10, the user: the laps are counted by a camera over the track, from the car's IR lamp): the
    # core's POS_RX / POS_TX pins are left open here, spare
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
# The core's VBAT pin feeds only its battery divider (../core-v3: R14 / R15 to IO8): here it gets the switched
# battery, so the divider draws nothing while the car is off (2026-12-08)
NETLIST["U1"] = {k: ("VSW" if n == "VBAT" else n) for k, n in NETLIST["U1"].items()}
# (2026-12-15) the core's PWR_KILL pin (J3.15, GPIO42) is PWR_HOLD here: high keeps the car on (the core's files unchanged)
NETLIST["U1"] = {k: ("PWR_HOLD" if n == "PWR_KILL" else n) for k, n in NETLIST["U1"].items()}
_core = set(NETLIST["U1"].values())
_mine = {n for r_, d in NETLIST.items() if r_ != "U1" for n in d.values()}
for n_ in ("5V", "GND", "3V3", "VSW", "ADC_SPARE", "MOT_IN1", "MOT_IN2", "AUX1", "AUX2", "SER_RX", "SER_TX",
           "BTN", "LED", "PWR_HOLD", "USB_DP", "USB_DN"):
    if n_ not in _core or n_ not in _mine:
        raise SystemExit("net %s: on the core's pins %s, used here %s" % (n_, n_ in _core, n_ in _mine))
# on the core's pins, nothing here: ISENSE (GPIO9), MOT_FAULT (GPIO13), TXD0 (GPIO43, flashing only), and the rest
print("core pins left open here:", sorted(n_ for n_ in _core - _mine))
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
            for k_, p in enumerate(p.GetBoundingBox() for p in m.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH):
                out[ref + ".b%d" % k_] = ("B", (pcbnew.ToMM(p.GetLeft()) - 0.2, pcbnew.ToMM(p.GetTop()) - 0.2,
                                                pcbnew.ToMM(p.GetRight()) + 0.2, pcbnew.ToMM(p.GetBottom()) + 0.2))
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
    plugs = ("J1", "J2", "J5")      # a plug's courtyard passes the edge its mouth is on
    for i, a in enumerate(refs):
        sa, A = bb[a]
        for b in refs[i + 1:]:
            sb, Bx = bb[b]
            if sa == sb and hit(A, Bx) and a.split(".")[0] != b.split(".")[0] and not (a[0] == "P" and b[0] == "P"):
                bad.append(f"{a} over {b} ({sa})")
        for k, (xy, rad) in KEEP.items():
            # J2 (the user's front edge, 2026-12-08): its courtyard's margin 0.5 into the post's room; its pads clear the
            # 2.1 copper keep-out by 0.08, its back the post's 3.5 tip by 0.43
            if near(A, xy, KEEP_B if sa == "B" else 2.0 if a == "U1" else rad - 0.5 if (a, k) == ("J2", "MH2") else rad):   # the core is GAP up: only the screw's head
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



def gaps(side="B", want=0.5):
    """Courtyard to courtyard on one side (the core's rows and the through-hole pads counted): pairs closer than want."""
    bb = {k: v for k, v in boxes().items() if v[0] == side}
    out = []
    ks = sorted(bb)
    for i, a in enumerate(ks):
        for b in ks[i + 1:]:
            if a.split(".")[0] == b.split(".")[0]:
                continue
            A, B_ = bb[a][1], bb[b][1]
            dx = max(A[0] - B_[2], B_[0] - A[2], 0)
            dy = max(A[1] - B_[3], B_[1] - A[3], 0)
            d = math.hypot(dx, dy)
            if d < want:
                out.append((d, a, b))
    for d, a, b in sorted(out):
        print("  gap %s: %-6s %-6s %.2f" % (side, a, b, d))
    return out


def hole_table():
    """Every bottom part's nearest hole: its pads' copper edge to the hole's edge (slots as their real shape)."""
    holes = []
    for m in pcbgen.board.GetFootprints():
        for p in m.Pads():
            d = p.GetDrillSize()
            if d.x <= 0:
                continue
            x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
            w, h = pcbnew.ToMM(d.x), pcbnew.ToMM(d.y)
            if p.GetOrientation().AsDegrees() % 180:
                w, h = h, w
            r_ = min(w, h) / 2
            hx, hy = (w - 2 * r_) / 2, (h - 2 * r_) / 2       # the slot's straight part
            name = {"U1": "core pin", "MH1": "M2", "MH2": "post"}.get(m.GetReference(), m.GetReference() + ("" if m.GetReference() != "J1" else (" slot" if w != h else " peg")))
            holes.append((name, x - hx, y - hy, x + hx, y + hy, r_))
    rows = []
    for m in pcbgen.board.GetFootprints():
        if not m.IsFlipped():
            continue
        best = (99, "")
        for p in m.Pads():
            if not p.IsOnLayer(pcbnew.B_Cu):
                continue
            b = p.GetBoundingBox()
            px0, py0, px1, py1 = (pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
            for name, x0, y0, x1, y1, r_ in holes:
                # rectangle to segment: sample the segment (it is short)
                dm = 99
                for k in range(11):
                    sx, sy = x0 + (x1 - x0) * k / 10, y0 + (y1 - y0) * k / 10
                    dm = min(dm, math.hypot(max(px0 - sx, 0, sx - px1), max(py0 - sy, 0, sy - py1)) - r_)
                if dm < best[0]:
                    best = (dm, name)
        rows.append((best[0], m.GetReference(), best[1]))
    for d, ref, name in sorted(rows):
        print("  hole %-4s %-9s %.2f%s" % (ref, name, d, "  < 1" if d < 1 else ""))
    return rows


ok = check()
if os.environ.get("PLACE"):
    gaps("B")
    gaps("F")
    hole_table()

# ==== THE ROUTING (2026-12-05) =========================================================================================
# Four layers (README.md, 「层数」):
#   F.Cu   the plugs, the DRV8874 and its capacitors; the battery's + from its pad to the DRV8874 (a 1.2 mm bus), the
#          motor's two lines, BAT- to the reverse guard's tab (a pour); a ground pour over the rest
#   In1    ground, solid: every return, the DRV8874's thermal pad, the buck's
#   In2    two planes: VBAT (the battery after the guard) along the front, down a tongue to the buck's input under the
#          core, down a strip along the core's left row to its VBAT pin, and down the right side to the VTX's switch;
#          5 V over the rest (the servo's H bridge, the lights; the core's 5V pin by a track underneath)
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
CLASSES = [("PWR", 0.5, 0.2, ["VBAT", "BAT_N", "MOT_A", "MOT_B", "5V", "5V_STEER", "VSW", "VBUS", "STEER_A", "STEER_B"]),
           ("LOGIC_PWR", 0.3, CLEAR, ["3V3", "LIGHT"])]
# In2, four regions (2026-12-09, the round-4 placement):
#   VBAT  the battery (always there): along the front from W1 (a through-hole pad, on it directly), in front of the
#         motor driver's pad hole and up its right to the VM vias, on down to the P-FET's source and the LTC2950
#   VSW   the switched battery: from the P-FET's drain left, up the strip between the core's right row and VBAT, across
#         in front of the core (behind the driver's pad hole: the narrowest part, no vias there) and into the core's
#         underside at the buck's input; and right from the drain to the VTX's plug
#   5V    two pieces: under the core and its front left (the buck's output, the core's 5V pin, the fan's pads), and
#         the right and the rear (the servo's H bridge, the lights, USB's diode); joined underneath by
#         a 1 mm track along y 13.3 (the core's rows of holes cut In2 like every layer)
P_VBAT = [(8.3, 0.3), (29.6, 0.3), (29.6, 2.9), (31.5, 2.9), (31.5, 12.9), (30.9, 12.9), (30.9, 18.9), (34.4, 18.9), (34.4, 24.9), (28.8, 24.9),
          (28.8, 18.9), (24.5, 18.9), (24.5, 12.9), (21.0, 12.9), (21.0, 11.6), (8.3, 11.6)]
P_VSW = [(7.0, 11.9), (20.7, 11.9), (20.7, 13.2), (24.2, 13.2), (24.2, 19.2), (28.5, 19.2), (28.5, 25.2), (35.7, 25.2),
         (35.7, 35.8), (33.5, 35.8), (33.5, 30.0), (19.7, 30.0), (19.7, 15.0), (17.5, 15.0), (17.5, 19.6), (7.0, 19.6)]
P_5VL = [(0.3, 0.3), (8.0, 0.3), (8.0, 11.6), (6.7, 11.6), (6.7, 19.9), (17.8, 19.9), (17.8, 39.7), (0.3, 39.7)]
P_5VR = [(36.0, 8.0), (39.7, 8.0), (39.7, 39.7), (19.7, 39.7), (19.7, 30.3), (33.2, 30.3), (33.2, 36.1), (36.0, 36.1)]
# (routing round) 5V_STEER: the front right, where the 5 V was (the servo's H bridge, its 100 nF, the 220 uF)
P_5VS = [(29.9, 0.3), (39.7, 0.3), (39.7, 7.7), (35.7, 7.7), (35.7, 18.6), (31.2, 18.6), (31.2, 13.2), (31.8, 13.2), (31.8, 2.6),
         (29.9, 2.6)]
# no vias in VSW's narrow band in front of the core's right row (behind the motor driver's pad hole)
VIA_KEEP = ((15.5, 11.9, 20.7, 15.2),)
SES = os.path.join(HERE, "expansion-v3.ses")
FR = os.path.join(os.path.dirname(HERE), "tools", "freerouting-1.9.0.jar")
LAYER = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "2": pcbnew.In2_Cu}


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
                if not (f or k) and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                    continue                       # a paste-only window (TO-252's), no copper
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
    if net not in ("5V", "VBAT", "VSW", "5V_STEER"):
        return True
    return any(all(_inside(pts, x + dx, y + dy) for dx in (-m, 0, m) for dy in (-m, 0, m))
               for pts in {"5V": (P_5VL, P_5VR), "VBAT": (P_VBAT,), "VSW": (P_VSW,), "5V_STEER": (P_5VS,)}[net])


LAID = set()
VR = pcbgen.VIA_D / 2
# no via here: In2's VBAT strip down the left row of the core's pins (it reaches the core's VBAT pin) is narrow; a
# via in it would cut the pin off the plane
NO_VIA = []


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

        def path_ok(vx, vy, hw):
            steps = max(2, int(math.hypot(vx - cx, vy - cy) / 0.1))
            return all(cu.clear(cx + (vx - cx) * i / steps, cy + (vy - cy) * i / steps, hw, top=f, own=(ref, num), net=net)
                       for i in range(steps + 1))
        got = False
        # (routing round) a power pad's stub as wide as the PWR class (0.6) where it fits, 0.25 only where it doesn't
        for hw in ((0.3, 0.125) if net != "GND" else (0.125,)):
            for rr in [0.5 + 0.05 * i for i in range(34)]:
                for a_ in range(24):
                    vx, vy = cx + rr * math.cos(a_ * math.pi / 12), cy + rr * math.sin(a_ * math.pi / 12)
                    if (cu.room(vx, vy) and in_plane(net, vx, vy) and cu.clear(vx, vy, VR, net=net) and path_ok(vx, vy, hw)
                            and not any(x0_ - VR - 0.1 < vx < x1_ + VR + 0.1 and y0_ - VR - 0.1 < vy < y1_ + VR + 0.1
                                        for x0_, y0_, x1_, y1_ in VIA_KEEP)):
                        cu.vias.append((net, vx, vy, VR))
                        cu.segs.append((net, "F" if f else "B", cx, cy, vx, vy, hw))
                        LAID.add((round(vx, 3), round(vy, 3)))
                        pcbgen.via(vx, vy, net)
                        pcbgen.track([(cx, cy), (vx, vy)], net, 2 * hw, pcbnew.F_Cu if f else pcbnew.B_Cu)
                        got = True
                        break
                if got:
                    break
            if got:
                break
        if not got:
            missed.append(ref + "." + num)
    print(f"   {net}: pads left without a via: {missed}")
    return missed


def heat_vias():
    """Ground vias on a 1.0 grid over each regulator's tab, wherever they clear every other net on every layer and
    stay out of the top's power pours (VM, the motor's, BAT-)."""
    cu = Copper()
    pours = (VM_PTS, MOT_A_PTS, MOT_B_PTS, [(4.9, 0.35), (9.4, 0.35), (9.4, 10.6), (4.9, 10.6)])
    got = {}
    for ref, (x0, y0, x1, y1) in HEAT_TABS.items():
        got[ref] = 0
        y = y0 + 0.5
        while y <= y1 - 0.45:
            x = x0 + 0.5
            while x <= x1 - 0.45:
                ok_ = (cu.room(x, y) and cu.clear(x, y, VR, top=True) and cu.clear(x, y, VR, top=False)
                       and not any(_inside(p_, x + dx, y + dy) for p_ in pours for dx in (-0.6, 0, 0.6) for dy in (-0.6, 0, 0.6))
                       and all(cu.seg_d(x, y, *sg[2:6]) >= sg[6] + VR + 0.2 for sg in cu.segs if sg[1] == "I")
                       and all(math.hypot(x - v[1], y - v[2]) >= v[3] + VR + 0.3 for v in cu.vias))
                if ok_:
                    pcbgen.via(x, y, "GND")
                    cu.vias.append(("GND", x, y, VR))
                    got[ref] += 1
                x += 1.0
            y += 1.0
    print("   the tabs' ground vias:", got)
    return got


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
    r_ = subprocess.run(["java", "-jar", FR, "-de", dsn, "-do", SES, "-mp", str(passes), "-mt", "1"], check=True,
                        cwd=os.path.dirname(FR), capture_output=True, text=True)
    if os.environ.get("FRLOG"):
        open(os.environ["FRLOG"], "a").write(r_.stdout + r_.stderr)
        shutil.copy(dsn, os.environ["FRLOG"] + ".dsn")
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
            kept = any(x0 - VR - 0.1 < x < x1 + VR + 0.1 and y0 - VR - 0.1 < y < y1 + VR + 0.1 for x0, y0, x1, y1 in VIA_KEEP)
            if not kept and cu.room(x, y) and cu.clear(x, y, VR) and all(math.hypot(x - v[1], y - v[2]) > 1.6 for v in cu.vias):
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
                            and not any(x0_ - VR - 0.1 < x < x1_ + VR + 0.1 and y0_ - VR - 0.1 < y < y1_ + VR + 0.1
                                        for x0_, y0_, x1_, y1_ in VIA_KEEP)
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
# the motor (2026-12-09): a pour each on the top, from its pad straight back to its two pins; C24 across them
MOT_A_PTS = [(15.6, 0.3), (19.3, 0.3), (19.3, 8.7), (15.6, 8.7)]
MOT_B_PTS = [(19.8, 0.3), (23.9, 0.3), (23.9, 8.7), (19.8, 8.7)]
# VM (4), the 22 uF's and the 100 nF's battery pads: a pour on the top behind the driver, seven vias into In2's VBAT
VM_PTS = [(20.95, 11.75), (28.6, 11.75), (28.6, 14.7), (20.95, 14.7)]
J2P = lambda n: P("J2", n)
PRE = [
    # (routing round: U3's tab under the VM pour now) VM's vias either side of the tab: one in U5's pin 4, four in a
    # column right of the tab
    {"net": "VBAT", "w": 0.6, "runs": [], "vias": [(21.15, 12.35), (28.3, 11.4), (28.3, 12.35), (28.3, 13.3), (28.3, 14.25)]},
    # the driver's GND pin (3) to its pad; ground vias either side of the pad (In1), besides its hole
    {"net": "GND", "w": 0.5, "runs": [("F", [P("U5", 3), (P("U5", 3)[0], 11.2)])],
     "vias": [(17.2, 9.7), (17.2, 10.7), (21.9, 9.8), (21.9, 10.8)]},
    # the reverse guard (CJQ4406A, top): its gate (4) left under the body to a via between the pad rows, underneath to
    # R1's gate end; R1's VBAT end to a via into In2's VBAT. Its sources (1-3) joined and out to three ground vias
    {"net": "Q1G", "w": 0.3, "runs": [("F", [P("Q1", 4), (10.3, 5.7)]), ("B", [(10.3, 5.7), (10.0, 6.3), P("R1", 2)])],
     "vias": [(10.3, 5.7)]},
    {"net": "VBAT", "w": 0.3, "runs": [("B", [P("R1", 1), (8.75, 11.0)])], "vias": [(8.75, 11.0)]},
    {"net": "GND", "w": 0.6, "runs": [("F", [P("Q1", 3), P("Q1", 1)]), ("F", [P("Q1", 3), (13.6, 6.7)]),
                                      ("F", [P("Q1", 2), (13.6, 7.8)]), ("F", [P("Q1", 1), (13.6, 8.9)])],
     "vias": [(13.6, 6.7), (13.6, 7.8), (13.6, 8.9)]},
    # the steering servo: J2's pins 4 / 5 down a via each just in front of them, across on In2 (under the plug) to
    # two vias between the H bridge's rows, out underneath to its pins 5 / 8. The bridge's ground pins (6, 7) to a via
    # between its rows, which J2's right tab (ground) sits on above
    {"net": "STEER_A", "w": 0.5, "runs": [("F", [J2P(4), (J2P(4)[0], 3.15)]), ("2", [(J2P(4)[0], 3.15), (34.5, 3.15), (35.3, 3.95)]),
                                          ("B", [(35.3, 3.95), (35.3, 1.6), (35.75, P("U6", 5)[1]), P("U6", 5)])],
     "vias": [(J2P(4)[0], 3.15), (35.3, 3.95)]},
    {"net": "STEER_B", "w": 0.5, "runs": [("F", [J2P(5), (J2P(5)[0], 3.15)]),
                                          ("2", [(J2P(5)[0], 3.15), (29.5, 4.15), (30.3, 4.95), (36.0, 4.95)]),
                                          ("B", [(36.0, 4.95), P("U6", 8)])],
     "vias": [(J2P(5)[0], 3.15), (36.0, 4.95)]},
    {"net": "GND", "w": 0.4, "runs": [("B", [P("U6", 6), (36.3, 3.0), P("U6", 7)])], "vias": [(36.3, 3.0)]},
    # the pot's two lines leave the crowded corner in front of the post another way each: 3V3 (J2's pin 3) forward
    # under the plug's body on the top, down a via left of it, underneath along the front edge and back behind the
    # motor's pads; POT_W (pin 2) on the top round behind the post, between it and the motor pour, down a via
    # left of it. Both on to the core's side by the router; AUX1 / AUX2 have the bottom lane to themselves
    {"net": "3V3", "w": 0.25, "runs": [("F", [J2P(3), (J2P(3)[0], 1.4), (27.6, 1.4)]),
                                       ("B", [(27.6, 1.4), (24.0, 1.4), (23.6, 1.8), (23.6, 4.2), (15.0, 4.2), (14.6, 4.6),
                                              (14.6, 9.3), (14.1, 9.8), (4.9, 9.8), (4.6, 10.1), (4.6, 16.0),
                                              ])],     # (2026-12-15: R20 gone; ends at (4.6, 16.0), the routing round finishes it)
     "vias": [(27.6, 1.4)]},
    # (2026-12-15) OFFT, PS_EN and PWR_KILL's hand routes went with the LTC2950: the routing round lays the new switch
    # (routing round: SER_RX's hand route of 12-09 ran across U3's tab: the router's now)
    # SER_TX to R14: on the top under the post's ring and between the USB-C plug's shell tabs, then underneath up the
    # VTX's caps, left of them (2026-12-10)
    {"net": "SER_TX", "w": 0.2, "runs": [("F", [P("U1", 25), (23.22, 36.74), (33.04, 36.74), (33.95, 35.7)]),
                                         ("B", [(33.95, 35.7), (33.95, 29.3), (34.45, 28.8), P("R14", 1)])], "vias": [(33.95, 35.7)]},
    # AUX2 leaves the core's last left pin (18) the only way out of the pin rows, under the core and over its front
    # edge: on the top under the motor inputs, down a via to step under them beside the 5 V buck's output, up again
    # right of the converter's VSW, and across the 5 V bar on the top to a via above it; the router on from there
    {"net": "AUX1", "w": 0.2, "runs": [("B", [P("U6", 3), (31.4, P("U6", 3)[1]), (30.4, 3.42), (29.9, 3.92), (27.3, 3.92), (23.6, 7.62),
                                              (17.48, 7.62), (15.32, 9.78), (15.32, 11.1)]),
                                       ("F", [(15.32, 11.1), (2.9, 23.52), P("U1", 7)])],
     "vias": [(15.32, 11.1)]},
    {"net": "AUX2", "w": 0.2, "runs": [("B", [P("U6", 2), (32.0, P("U6", 2)[1]), (31.3, 4.4), (27.6, 4.4), (23.9, 8.1),
                                              (17.9, 8.1), (16.3, 9.7), (16.3, 10.6)]),
                                       ("F", [(16.3, 10.6), (16.3, 12.0), (14.15, 14.15), (13.7, 14.6), (13.7, 17.9), (9.3, 22.3),
                                              (9.3, 32.3), (7.35, 32.3)]),
                                       ("B", [(7.35, 32.3), (7.35, 36.4)]),
                                       ("F", [(7.35, 36.4), (2.2, 36.4), P("U1", 18)])],
     "vias": [(16.3, 10.6), (7.35, 32.3), (7.35, 36.4)]},
    # (2026-12-10: the router's path of 12-09 laid by hand, it no longer finds it) on the top behind the post, past
    # the VM pour's back to a via at the core's front right corner, underneath round the buck to R9
    # (routing round) into the core's underside on the top, down the lane between the motor input MOT_IN2 and the
    # core's right row to a via behind U2's tab, underneath across to R9 (the bottom's lane beside the row is SER_RX's)
    {"net": "POT_W", "w": 0.2, "runs": [("F", [J2P(2), (J2P(2)[0], 10.3), (31.65, 10.9), (29.55, 10.9), (29.55, 14.22),
                                               (28.43, 15.33), (20.78, 15.33), (20.45, 15.05), (17.9, 15.05), (17.7, 15.25),
                                               (17.7, 28.3)]),
                                        ("B", [(17.7, 28.3), (8.6, 28.3), P("R9", 1)])],
     "vias": [(17.7, 28.3)]},
    # its VDD: C2 to pin 4 underneath, a via into In2's 5 V between them
    {"net": "5V_STEER", "w": 0.5, "runs": [("B", [P("C2", 1), (31.3, P("U6", 4)[1]), P("U6", 4)])], "vias": [(31.65, P("U6", 4)[1])]},
    # (2026-12-10: the 5 V link along y 13.3 from the 220 uF gone: C10 is on U3's 5V_STEER now; to be redone)
    # the P-FET (top): VSW from its drain, two vias left of it into In2's VSW; the source on In2's VBAT (a via, by
    # plane_plan) and on the top round its right to the gate network's VBAT row (R21, C23); the gate (pin 1) down a via
    # between that row's pads, underneath, back up behind them to R21 / C23's gate ends, and on to R22
    {"net": "VSW", "w": 0.8, "runs": [("F", [P("Q4", 3), (26.7, P("Q4", 3)[1])]), ("F", [(26.7, 25.0), (26.7, 25.8)])],
     "vias": [(26.7, 25.0), (26.7, 25.8)]},
    {"net": "VBAT", "w": 0.4, "runs": [("F", [(31.3, P("Q4", 2)[1]), (31.3, P("C23", 2)[1]), P("C23", 2), P("R21", 2)])]},
    # (routing round) the source carries the whole switched load: 0.6 to its via into In2's VBAT
    {"net": "VBAT", "w": 0.6, "runs": [("F", [P("Q4", 2), (32.2, P("Q4", 2)[1])])], "vias": [(32.2, P("Q4", 2)[1])]},
    # the motor driver's inputs from the core's left row (MOT_IN2 33.68 above MOT_IN1 34.95), on the top under the core;
    # its pins 1 (IN1), 2 (IN2) come the other way round, so IN1 steps under IN2 once, underneath, beside the inductor
    {"net": "MOT_IN1", "w": 0.2, "runs": [("F", [P("U5", 1), (16.9, P("U5", 1)[1]), (15.5, 14.0), (15.5, 29.0)]),
                                          ("B", [(15.5, 29.0), (16.2, 29.7), (17.4, 29.7)]),
                                          ("F", [(17.4, 29.7), (17.4, 34.3), (16.75, P("U1", 16)[1]), P("U1", 16)])],
     "vias": [(15.5, 29.0), (17.4, 29.7)]},     # (routing round: the step underneath behind POT_W, clear of U2's tab)
    {"net": "MOT_IN2", "w": 0.2, "runs": [("F", [P("U5", 2), (P("U5", 2)[0], 14.4), (16.8, 14.4), (16.8, 33.0), (16.1, P("U1", 15)[1]), P("U1", 15)])]},
    # (routing round) R22 joins the gate in front of the pad rows; the rear row (R21, C23) by a hop underneath to a
    # via behind C23, so PS_EN has the lane between the rows
    {"net": "Q4G", "w": 0.25, "runs": [("F", [P("Q4", 1), (29.42, 27.1)]), ("B", [(29.42, 27.1), (29.42, 30.4), (30.0, 31.0)]),
                                       ("F", [(30.0, 31.0), P("C23", 1)]), ("F", [P("R21", 1), P("C23", 1)]),
                                       ("F", [P("R22", 2), (P("R22", 2)[0], 27.15), (29.37, 27.15)])],
     "vias": [(29.42, 27.1), (30.0, 31.0)]},
    # USB-C on the rear edge: its pads face the M2 hole. D+ (A6, B6) joined in front of the pads, a via there (clear
    # of the M2 keep-out), underneath in front of the shell's left legs to the core's pin; D- (A7, B7) joined under
    # the body, a via, underneath between the left legs: side by side, neither crossing the other
    {"net": "USB_DP", "w": 0.2, "runs": [("F", [P("J1", "A6"), (P("J1", "A6")[0], 32.27), (P("J1", "B6")[0], 32.27), P("J1", "B6")]),
                                         ("F", [(P("J1", "A7")[0], 32.27), (P("J1", "A7")[0], 31.6)]),
                                         ("B", [(P("J1", "A7")[0], 31.6), (P("J1", "A7")[0] - 1.1, 32.7), (20.0, 32.7), P("U1", 24)])],
     "vias": [(P("J1", "A7")[0], 31.6)]},
    {"net": "USB_DN", "w": 0.2, "runs": [("F", [P("J1", "B7"), (P("J1", "B7")[0], 34.5), (P("J1", "A7")[0], 34.5), P("J1", "A7")]),
                                         ("F", [(P("J1", "A6")[0], 34.5), (P("J1", "A6")[0], 35.1)]),
                                         ("B", [(P("J1", "A6")[0], 35.1), (P("J1", "A6")[0] - 0.75, 35.85), (20.2, 35.85), P("U1", 23)])],
     "vias": [(P("J1", "A6")[0], 35.1)]},
    # (routing round) CC1: on the top under D- 's via to a via beside CC2's, underneath back to R23
    {"net": "CC1", "w": 0.2, "runs": [("F", [P("J1", "A5"), (P("J1", "A5")[0], 35.75), (28.1, 35.75), (28.3, 35.55)]),
                                      ("B", [(28.3, 35.55), (27.3, 36.55), P("R23", 1)])], "vias": [(28.3, 35.55)]},
    {"net": "CC2", "w": 0.2, "runs": [("F", [P("J1", "B5"), (P("J1", "B5")[0], 34.08), (P("J1", "B5")[0] - 0.25, 35.2)]),
                                      ("B", [(P("J1", "B5")[0] - 0.25, 35.2), P("R24", 1)])],
     "vias": [(P("J1", "B5")[0] - 0.25, 35.2)]},
    # VBUS from A9 / B4 forward, a via, D1 underneath (D1's 5 V end: the 5 V across, below, with its via into In2)
    {"net": "VBUS", "w": 0.3, "runs": [("F", [P("J1", "A9"), (P("J1", "A9")[0], 32.2), (30.3, 32.2)]), ("B", [(30.3, 32.2), P("D1", 2)])],
     "vias": [(30.3, 32.2)]},
    {"net": "VBUS", "w": 0.25, "runs": [("F", [P("J1", "A4"), (P("J1", "A4")[0], 34.08), (P("J1", "A4")[0] + 0.3, 34.4),
                                               (P("J1", "A4")[0] + 0.3, 36.3), (P("J1", "A9")[0] - 0.3, 36.3),
                                               (P("J1", "A9")[0] - 0.3, 34.45), (P("J1", "A9")[0], 34.08)])]},
    # the lights' 5 V on the top: C14 round the front of its ground pad, U7's VCC, W6's 5 V pad (into In2's 5 V there)
    {"net": "5V", "w": 0.4, "runs": [("F", [P("C14", 1), (33.35, 8.45), (36.2, 8.45), (36.5, 8.75), (36.5, 10.84), P("U7", 5)]),
                                     ("F", [(36.5, 9.5), P("W6", 1)])]},
    # (routing round) SER_RX, the core's left row to R13 on the far right, underneath: out of the pin, right under the
    # regulator's VSW via between U2's tab and POT_W, forward beside the core's right row, round its front pin and back
    # down beside it; over the 5 V across on the top, then underneath between U3's tab and legs, down right of the 5 V
    # across, behind PS_EN's via and up to R13
    {"net": "SER_RX", "w": 0.2, "runs": [("B", [P("U1", 9), (2.2, P("U1", 9)[1]), (3.2, 27.25), (17.1, 27.25), (17.1, 15.0),
                                                (19.85, 15.0), (19.85, 18.95), (19.95, 19.2)]),
                                         ("F", [(19.95, 19.2), (21.5, 19.15)]),
                                         ("B", [(21.5, 19.15), (30.3, 19.15), (30.3, 29.7), (33.2, 29.7), (33.2, 27.6),
                                                (33.35, 27.45), (37.11, 27.45), P("R13", 2)])],
     "vias": [(19.95, 19.2), (21.5, 19.15)]},
    # ---- the two CJ7805s (routing round, 2026-12-10) ----
    # U2 (the logic's 5 V): IN (1) to C1 and on along the left of its tab to a via, up to the core's VSW pin (12, its
    # battery divider) on the top; OUT (3) to C3, and right of the tab back to two vias into In2's 5 V under the core;
    # D2 from C3's 5 V (anode) to C1's VSW (cathode)
    {"net": "VSW", "w": 0.6, "runs": [("B", [P("U2", 1), P("C1", 1)]), ("B", [(9.6, 15.0), (10.5, 15.0)])],
     "vias": [(9.6, 15.0), (10.5, 15.0)]},      # into In2's VSW in front of the core
    {"net": "VSW", "w": 0.3, "runs": [("B", [P("U2", 1), (7.6, P("U2", 1)[1]), (7.6, 26.6)]),
                                      ("F", [(7.6, 26.6), (4.33, P("U1", 12)[1]), P("U1", 12)])], "vias": [(7.6, 26.6)]},
    {"net": "VSW", "w": 0.5, "runs": [("B", [P("D2", 1), (10.85, 12.25), P("C1", 1)])]},
    {"net": "5V", "w": 0.5, "runs": [("B", [P("D2", 2), P("C3", 1)])]},
    {"net": "5V", "w": 0.6, "runs": [("B", [P("U2", 3), P("C3", 1)]), ("B", [P("U2", 3), (16.15, P("U2", 3)[1]), (16.15, 21.5)])],
     "vias": [(16.15, 20.6), (16.15, 21.5)]},      # (the vias between MOT_IN1 and MOT_IN2 on the top)
    # the 5 V across (In2's two 5 V pieces, left and right of the core's pins): underneath from D2's line to C3 (U2's
    # OUT) right in front of C3, past the motor driver's hole, down between the row and U3, under U3's legs, down past C4 and Q4's gate hop to D1's 5 V end
    {"net": "5V", "w": 0.4, "runs": [("B", [(14.15, 12.2), (19.8, 12.2), (20.7, 13.1), (20.7, 19.85), (29.05, 19.85),
                                            (29.05, 25.6), (28.6, 26.05), (28.6, 31.1), P("D1", 1)])],
     "vias": [(28.6, 31.1)]},                      # (into In2's rear 5 V, just behind R21)
    # (routing round 7) the switch's corner, laid by hand together: three lanes on the top between the diodes' row
    # (D5, D4) and Q7 / Q4, from the diodes down: BTN (y 21.73), LED (22.14), 5V_STEER (22.75, 0.5 wide). BTN and LED
    # leave them at the core's right row on 45-degree lines straight into their pins (31, 30)
    # 5V_STEER: U3's OUT (3) back to C5, up a via beside C5's pad, along the lowest lane, down a via left of R28,
    # underneath round to the 220 uF's pad (not fitted: its pad only a junction), and a via in that pad into In2's
    # 5V_STEER, which takes it on to the H bridge
    {"net": "5V_STEER", "w": 0.6, "runs": [("B", [P("U3", 3), (P("U3", 3)[0], 23.25), (P("C5", 1)[0], 23.25), P("C5", 1)]),
                                           ("B", [(P("U3", 3)[0], 23.25), (22.6, 23.6)])]},
    {"net": "5V_STEER", "w": 0.5, "runs": [("F", [(22.6, 23.6), (23.45, 22.75), (31.9, 22.75)]),
                                           ("B", [(31.9, 22.75), (33.4, 22.75), (33.9, 22.25), (33.9, P("C10", 1)[1])])],
     "vias": [(22.6, 23.6), (31.9, 22.75), (33.0, 18.0)]},
    # EN_SW: the diodes' cathodes along their row; Q7's gate under the lanes: down a via above them, underneath
    # between U3's legs, up a via between Q7's pins. R16 / C20 by the router
    {"net": "EN_SW", "w": 0.25, "runs": [("F", [P("D5", 1), P("D4", 1)]), ("F", [(24.8, P("D5", 1)[1]), (24.8, 20.6)]),
                                         ("B", [(24.8, 20.6), (24.8, 23.75)]), ("F", [(24.8, 23.75), (P("Q7", 1)[0], 23.75), P("Q7", 1)])],
     "vias": [(24.8, 20.6), (24.8, 23.75)]},
    # BTN: Q6's drain west above PWR_KEY, down between D4's pads to the top lane, on to the core's pin 31
    {"net": "BTN", "w": 0.2, "runs": [("F", [P("Q6", 3), (32.5, 20.25), (28.4, 20.25), (28.4, 21.73), (21.95, 21.73), P("U1", 31)])]},
    # PWR_KEY: Q6's gate straight west to D4's anode (W5, R28 by the router)
    {"net": "PWR_KEY", "w": 0.2, "runs": [("F", [P("Q6", 1), (29.85, P("Q6", 1)[1]), P("D4", 2)])]},
    # LED: from the buffer's input (R10) down a via, underneath past the switch (between SER_RX and R2's VBAT via),
    # up a via into the middle lane, on to the core's pin 30
    {"net": "LED", "w": 0.2, "runs": [("F", [P("R10", 1), (32.3, 14.3)]), ("B", [(32.3, 14.3), (31.0, 15.6), (31.0, 21.9)]),
                                      ("F", [(31.0, 21.9), (30.76, 22.14), (22.82, 22.14), P("U1", 30)])],
     "vias": [(32.3, 14.3), (31.0, 21.9)]},
    # PS_EN: Q7's drain down a via beside it, underneath between D3's pads (the M2 screw's keep-out on the left), up a
    # via between R22 and R21 into R22's PS_EN pad
    {"net": "PS_EN", "w": 0.2, "runs": [("F", [P("Q7", 3), (25.51, 26.42)]), ("B", [(25.51, 26.42), (27.04, 27.96), (27.04, 29.06)]),
                                        ("F", [(27.04, 29.06), (26.86, 29.06), P("R22", 1)])], "vias": [(25.51, 26.42), (27.04, 29.06)]},
    # R2's battery end: In2's VBAT does not reach it; on the top back to a via just inside VBAT's rear box on In2
    {"net": "VBAT", "w": 0.3, "runs": [("F", [P("R2", 1), (32.3, P("R2", 1)[1]), (31.65, P("R2", 1)[1] + 0.65), (31.65, 19.55)])],
     "vias": [(31.65, 19.55)]},
    {"net": "5V_STEER", "w": 0.5, "runs": [("B", [P("D3", 2), (23.4, 25.45), P("C5", 1)])]},
    {"net": "VSW", "w": 0.5, "runs": [("B", [P("D3", 1), (26.4, 26.2), P("C4", 1)])]},
    # U3's IN straight to its input cap C4 (whose pad sits on Q4's drain vias into In2's VSW)
    {"net": "VSW", "w": 0.6, "runs": [("B", [P("U3", 1), (26.5, 23.2), P("C4", 1)])]},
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
        k_ = 1.2
        pcbgen.keepout(0, 0, 0, 0, pts=[(cx, cy), (cx + sx * k_, cy), (cx, cy + sy * k_)])
    def octagon(x, y, r_):
        t_ = r_ * 0.4142
        return [(x + dx, y + dy) for dx, dy in ((t_, -r_), (r_, -t_), (r_, t_), (t_, r_), (-t_, r_), (-r_, t_), (-r_, -t_), (-t_, -r_))]
    pcbgen.keepout(0, 0, 0, 0, pts=octagon(*M2_HOLE, 2.7))
    # the post: 2.7 underneath, where it stands (as V1); 2.1 on the other layers, where only its tip comes through
    # the 3.6 hole (2026-12-08: the USB-C's pads escape past it)
    pcbgen.keepout(0, 0, 0, 0, pts=octagon(*POST_HOLE, 2.1))
    ko = pcbgen.keepout(0, 0, 0, 0, pts=octagon(*POST_HOLE, 2.7))
    ls_ = pcbnew.LSET()
    ls_.AddLayer(pcbnew.B_Cu)
    ko.SetLayerSet(ls_)
    for pts_ in HEAT.values():                 # the tabs' ground copper underneath: no tracks (vias and the pour allowed)
        kh = pcbgen.keepout(0, 0, 0, 0, pts=pts_)
        kh.SetDoNotAllowVias(False)
        kh.SetDoNotAllowZoneFills(False)
        ls_ = pcbnew.LSET()
        ls_.AddLayer(pcbnew.B_Cu)
        kh.SetLayerSet(ls_)
    for box in VIA_KEEP:
        kv = pcbgen.keepout(*box)
        kv.SetDoNotAllowTracks(False)
        kv.SetDoNotAllowZoneFills(False)
    # the motor's pours (2026-12-08): no other net's tracks across them (the servo's lines, from the front right)
    for l_, polys in ((pcbnew.F_Cu, (MOT_A_PTS, MOT_B_PTS, VM_PTS)),):
        for pts_ in polys:
            kt = pcbgen.keepout(0, 0, 0, 0, pts=pts_)
            kt.SetDoNotAllowVias(False)
            kt.SetDoNotAllowZoneFills(False)
            ls_ = pcbnew.LSET()
            ls_.AddLayer(l_)
            kt.SetLayerSet(ls_)
    rules()
    pcbgen.project(OUT, CLASSES, default=(0.2, CLEAR), rules={"min_copper_edge_clearance": 0.3})
    for r_ in PRE:
        lay(r_)
    zone("MOT_A", pcbnew.F_Cu, MOT_A_PTS, priority=2)
    zone("MOT_B", pcbnew.F_Cu, MOT_B_PTS, priority=2)
    zone("VBAT", pcbnew.F_Cu, VM_PTS, priority=2)
    heat_vias()
    plane_plan("GND")
    plane_plan("5V")
    plane_plan("VBAT", skip=("C15", "C16", "U5"))
    plane_plan("VSW")
    plane_plan("5V_STEER")
    zone("GND", pcbnew.In1_Cu, board_rect())
    zone("VBAT", pcbnew.In2_Cu, P_VBAT)
    zone("VSW", pcbnew.In2_Cu, P_VSW)
    zone("5V", pcbnew.In2_Cu, P_5VL)
    zone("5V", pcbnew.In2_Cu, P_5VR)
    zone("5V_STEER", pcbnew.In2_Cu, P_5VS)
    # BAT- from its pad to the reverse guard's tab, on the top
    zone("BAT_N", pcbnew.F_Cu, [(4.9, 0.35), (9.4, 0.35), (9.4, 10.6), (4.9, 10.6)], priority=2)   # (CJQ4406A's drains, 2026-12-10)
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    if os.environ.get("PRECHECK"):              # the hand-laid copper and the planes' vias only, for a look
        return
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
        ("CJQ4406A", "SOIC-8_3.9x4.9mm_P1.27mm"): "C7543671",                                      # JSCJ, as the stock car (2026-12-10)
        ("CJ7805", "TO-252-2"): "C21706",                                                          # JSCJ CJ7805, 1.5 A (2026-12-10, the user)
        ("PicoBlade 5P side (steering servo)", "Molex_PicoBlade_53261-0571_1x05-1MP_P1.25mm_Horizontal"): "C668616",   # SHOU HAN 1.25-5P WT (2026-12-08): its drawing's land pattern is this footprint exactly (0.8 x 1.6 pads, 2.1 x 3 tabs); body 11.25 wide, 3.55 high
        ("SH1.0 6P (VTX)", "XUNPU_WAFER-SH1.0-6PWB_1x06-1MP_P1.00mm_Horizontal"): "C3029345",      # XUNPU, as the breakout
        ("220uF 6.3V polymer", "CP_EIA-7343-31_Kemet-D"): "C49332975",                             # TA6R3M220AR18
        ("AO3400", "SOT-23"): "C20628874",                                                         # (2026-12-15) Q6, Q7, this board only
        ("AO3401", "SOT-23"): "C20634975",                                                         # FOSAN AO3401 (2026-12-10), this board only; pcbgen keeps C15127 for the others
        ("74AHCT1G125", "SOT-353_SC-70-5"): "C20617900",                                           # UMW SN74AHCT1G125DCKR
        ("2.2k", "R_0805_2012Metric"): "C17520",                                                   # UNI-ROYAL 0805W8F2201T5E
        ("3k", "R_0805_2012Metric"): "C17661",                                                     # 0805W8F3001T5E
        ("4.7k", "R_0805_2012Metric"): "C17673",                                                   # 0805W8F4701T5E
        # 2026-12-08, checked on lcsc.com
        ("LTC2950CTS8-2", "TSOT-23-8"): "C462646",                                                 # ADI LTC2950CTS8-2#TRPBF
        ("5.1k", "R_0805_2012Metric"): "C27834",                                                   # UNI-ROYAL 0805W8F5101T5E
        ("0", "R_1206_3216Metric"): "C17888",                                                      # UNI-ROYAL 1206W4F0000T5E
        ("SS34", "D_SMA"): "C8678",                                                                # MDD SS34 (not fitted)
        # none found: SA8336E (U5) and SA8301S (U6), the user buys them
    })
    pcbgen.fab(OUT, fitted="UQCRDJL")
    import csv
    for fn, col in (("bom.csv", 1), ("cpl.csv", 0)):            # the parts not fitted (DNP) out of both files
        rows = list(csv.reader(open(os.path.join(HERE, fn))))
        out_ = [rows[0]]
        for row in rows[1:]:
            refs = [x for x in row[col].split(",") if x not in DNP]
            if refs:
                if fn == "bom.csv":
                    row[1], row[3] = ",".join(refs), str(len(refs))
                out_.append(row)
        csv.writer(open(os.path.join(HERE, fn), "w", newline="")).writerows(out_)
sys.exit(0 if ok else 1)
