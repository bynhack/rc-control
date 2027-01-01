"""Core board V3: a TRIAL PLACEMENT only (the spec is README.md). No nets, no routing.

It answers: do the parts fit, how big is the board, where do the two rows of pins, the EP2 and the USB-C go.
Everything is on the top; the bottom faces the expansion board and carries only the pin headers' plastic.

  Y = 0 is the antenna end; the USB-C is on the other end.
  ROWS=19,19 (default) pins in the left and the right row; H=<mm> the board's length; W=<mm> its width.

Run with KiCad's Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen_pcb.py
"""

import os
import subprocess
import sys

if os.environ.get("PYTHONHASHSEED") != "0":      # sets of strings iterate in a different order every run otherwise,
    os.environ["PYTHONHASHSEED"] = "0"           # and the router's result changes with it (as V2)
    os.execv(sys.executable, [sys.executable] + sys.argv)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pcbnew  # noqa: E402
import pcbgen  # noqa: E402
from pcbgen import keepout, outline, place, save, text  # noqa: E402

OUT = os.path.join(HERE, os.environ.get("NAME", "core-v3") + ".kicad_pcb")
W = float(os.environ.get("W", 20.0))
# MODULE: mini1 (PCB antenna, 15.4 x 20.5), mini1u (the same pads, no antenna: an IPEX socket, 15.4 x 15.4)
MODULE = os.environ.get("MODULE", "mini1u")
# SIDES=2 (default with the -1U): the small parts go on the bottom, under the module; SIDES=1 keeps the bottom empty
SIDES = int(os.environ.get("SIDES", 1 if MODULE == "mini1" else 2))
# EP2=0 (default with two sides): no holes for the EP2 on this board (it goes on the expansion board), SMD buttons and
# an SMD IR LED beside the USB-C: the smallest board. EP2=1: the four holes on the right edge, as tried before
EP2 = int(os.environ.get("EP2", 1 if SIDES == 1 else 0))
# USB=0: no USB-C, no buttons on this board (D+ / D-, EN and BOOT are on the pins: they go on the expansion board).
# The pins then set the length, so a third row of NB pins runs along the end
USB = int(os.environ.get("USB", 1 if (MODULE == "mini1" or SIDES == 1 or EP2) else 0))
# FLASH=1 (default now): no USB-C anywhere; the end of the board carries the EP2's four holes and the two buttons, and the pins are two straight rows of 19 again: 20 x 25. NB=10 gives the
# three-sided 20 x 20.5 tried before
FLASH = int(os.environ.get("FLASH", 0 if (USB or "NB" in os.environ) else 1))
NB = int(os.environ.get("NB", 0 if (USB or FLASH) else 10))
H = float(os.environ.get("H", 41.0 if MODULE == "mini1" else 36.0 if SIDES == 1 else 30.0 if EP2 else 25.0 if (USB or FLASH) else 20.5))
NL, NR = (int(v) for v in os.environ.get("ROWS", "23,15" if SIDES == 2 and EP2 else "19,19" if (USB or FLASH) else "14,14").split(","))
ANT = 6.0 if MODULE == "mini1" else 0.0   # the module's PCB antenna: no copper, no pins from that end to here
EDGE = 0.25
PITCH = 1.27
ROW_X = (W - 14 * PITCH) / 2      # the rows 17.78 apart (14 x 1.27), so the expansion board's holes sit on a 1.27 grid
YL = float(os.environ.get("YL", 6.8 if MODULE == "mini1" else 0.9))   # the first pin of the left row
YR = float(os.environ.get("YR", 6.8 if MODULE == "mini1" else 0.9))   # and of the right row
EP2_Y = float(os.environ.get("EP2_Y", H - 8.8))   # the EP2's first hole, on the right edge by the USB end

C0402, R0402, C0603 = "C_0402_1005Metric", "R_0402_1005Metric", "C_0603_1608Metric"


def c(ref, x, y, rot=0, fp=C0402, side="F"):
    return place("Capacitor_SMD", fp, ref, "", x, y, rot, side=side)


def r(ref, x, y, rot=0, fp=R0402, side="F"):
    return place("Resistor_SMD", fp, ref, "", x, y, rot, side=side)


if FLASH:
    pcbgen.layers(4)   # F.Cu / In1 ground / In2 3V3 and 5 V / B.Cu (the review, 2026-12-05: two layers will not do)
outline(0, 0, W, H, 1.0)
if ANT:
    keepout(0, 0, W, ANT)
MOD_END = 21.33 if MODULE == "mini1" else 15.9     # where the module's courtyard ends
S = MOD_END - 21.33                                # the small parts below it move up with it
_place = place


def place(lib, name, ref, value, x, y, rot=0.0, pads=None, side="F"):   # noqa: F811
    if ref not in ("U1", "J1", "J2", "J3", "J4", "J8", "J9", "SW1", "SW2", "R11", "R12", "C24"):   # those sit by the USB end
        y += S
    return _place(lib, name, ref, value, x, y, rot, pads, side)


MX = W / 2
U1 = place("Espressif", "ESP32-S3-MINI-1", "U1", "ESP32-S3-MINI-1" + ("-N8" if MODULE == "mini1" else "U-N8"), MX, MOD_END - 8.12, 0)
if MODULE != "mini1":
    # the library's model is not installed here: a plain block for the -1U (15.4 x 15.4 x 2.4: its board, the can, the
    # antenna socket), only so that the renders and the stack on the expansion board show its bulk
    pcbgen.wrl_boxes(os.path.join(HERE, "mini1u.wrl"), [
        (-7.7, -7.7, 0.0, 7.7, 7.7, 0.8, (0.08, 0.08, 0.08)),
        (-7.0, -7.2, 0.8, 7.0, 4.6, 2.4, (0.75, 0.75, 0.78)),
        (-6.6, 5.2, 0.8, -4.0, 7.4, 2.05, (0.85, 0.68, 0.25))])
    pcbgen.model(U1, "${KIPRJMOD}/mini1u.wrl", (0.0, -0.17, 0.0))
    # the -1U's own footprint: the MINI-1's pads (the same, checked against the datasheet's figure by the review), but
    # without the antenna's keep-out zone and with the courtyard of the 15.4 x 15.4 body, so that DRC is not misled
    for z_ in list(U1.Zones()):
        U1.Remove(z_)
    for g_ in list(U1.GraphicalItems()):
        if g_.GetLayer() == pcbnew.F_CrtYd:
            U1.Remove(g_)
    cy_ = pcbnew.PCB_SHAPE(U1, pcbnew.SHAPE_T_RECT)
    cy_.SetStart(pcbgen.pt(MX - 7.95, MOD_END - 15.9))
    cy_.SetEnd(pcbgen.pt(MX + 7.95, MOD_END))
    cy_.SetLayer(pcbnew.F_CrtYd)
    cy_.SetWidth(pcbnew.FromMM(0.05))
    U1.Add(cy_)
# the two rows, pins down: the plastic is under the board. Flipped, the row runs towards -y: place its far end
place("Connector_PinHeader_1.27mm", "PinHeader_1x%02d_P1.27mm_Vertical" % NL, "J2", "left row",
      ROW_X, YL + (NL - 1) * PITCH, 0, side="B")
place("Connector_PinHeader_1.27mm", "PinHeader_1x%02d_P1.27mm_Vertical" % NR, "J3", "right row",
      W - ROW_X, YR + (NR - 1) * PITCH, 0, side="B")
# the EP2's four holes on the right edge: the receiver is soldered flat and hangs out over the side
if EP2:
    place("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", "J8", "EP2", W - 1.15, EP2_Y, 0)
if USB:
    place("Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "J1", "USB-C", MX, H - 3.65, 0)
if NB:
    place("Connector_PinHeader_1.27mm", "PinHeader_1x%02d_P1.27mm_Vertical" % NB, "J4", "end row",
          MX + (NB - 1) * PITCH / 2, H - ROW_X, 90, side="B")   # its shell ends level with the board's edge

if SIDES == 2:
    S = 0.0
    B = "B"
    if EP2:
        # TOP, below the module: the two buttons and the lap IR LED in one row; the status LED left of the USB-C,
        # its CC resistors on the right
        YB = MOD_END + 2.5
        place("Button_Switch_SMD", "SW_SPST_B3U-1000P", "SW1", "RESET", 4.45, YB, 0)
        place("Button_Switch_SMD", "SW_SPST_B3U-1000P", "SW2", "BOOT", 9.45, YB, 0)
        place("LED_THT", "LED_D3.0mm", "D6", "IR", 13.3, YB, 0)
        place("LED_SMD", "LED_0603_1608Metric", "D7", "red", 3.2, H - 6.6, 90)
        r("R31", 3.2, H - 3.6, 90)
        r("R11", 16.0, H - 7.5, 90)
        r("R12", 16.0, H - 5.4, 90)
    elif FLASH:
        ROW_Y = MOD_END + 2.55   # 0.8 further from the module (the review): its bottom row of 13 pins needs the gap for vias
        # TOP, below the module: the two buttons on the left, the IR LED and the status LED on the right; the EP2's four
        # 2.54 holes along the end (it is soldered flat and hangs out past the end, as on V1). Flashing is by test
        # hooks on the pins (5V, GND, TX, RX), the user 2026-12-05
        # a row of the two buttons and the status LED; along the end one row of six 2.54 holes: the EP2's four (it is
        # soldered flat and hangs out past the end, as on V1) and two for the 3 mm IR LED's legs (the user,
        # 2026-12-05: holes to solder it to, not a part laid on the board). Flashing is by test hooks on the pins
        # one button only, BOOT (the user, 2026-12-05: the row reads better with one less). No reset button: hold BOOT
        # and switch the power on; EN is on the pins. The row: BOOT, the gyro, the status LED, on one centre line
        place("Button_Switch_SMD", "SW_SPST_CK_KXT3", "SW2", "BOOT", 4.5, ROW_Y, 0)
        # the status LED an addressable RGB one, 2 x 2 mm (the user, 2026-12-05): one pin, its cap underneath
        place("LED_SMD", "LED_WS2812B-2020_PLCC4_2.0x2.0mm", "D7", "RGB", 15.5, ROW_Y, 0)
        for m_ in (place("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", "J9", "EP2", 3.65, H - 1.7, 90),
                   place("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", "D6", "IR LED legs", 13.81, H - 1.7, 90)):
            m_.Models().clear()
            # holes only, no header's plastic: the courtyard 0.25 round the pads, so that the two rows' courtyards
            # do not overlap (DRC)
            bb_ = [p_.GetBoundingBox() for p_ in m_.Pads()]
            for g_ in list(m_.GraphicalItems()):
                if g_.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
                    m_.Remove(g_)
                elif g_.GetLayer() == pcbnew.F_SilkS:   # their header outlines off the silk: the two touched
                    g_.SetLayer(pcbnew.F_Fab)
            cy_ = pcbnew.PCB_SHAPE(m_, pcbnew.SHAPE_T_RECT)
            cy_.SetStart(pcbnew.VECTOR2I(min(b_.GetLeft() for b_ in bb_) - pcbgen.mm(0.25), min(b_.GetTop() for b_ in bb_) - pcbgen.mm(0.25)))
            cy_.SetEnd(pcbnew.VECTOR2I(max(b_.GetRight() for b_ in bb_) + pcbgen.mm(0.25), max(b_.GetBottom() for b_ in bb_) + pcbgen.mm(0.25)))
            cy_.SetLayer(pcbnew.F_CrtYd)
            cy_.SetWidth(pcbgen.mm(0.05))
            m_.Add(cy_)
            m_.BuildCourtyardCaches()
        # the EP2's T and R holes double as the flashing port: each also reaches the module's own serial pin (IO44,
        # IO43) through a resistor, so nothing is bridged or cut to switch (README.md, "烧录")
        # the IR LED's legs: + the anode (5 V), K the cathode (IR_K)
        # one letter over each hole (2026-12-07: the old line ran "T R" into "IR"): the EP2's - + T R, the IR LED's
        # + and K; above each group its name, "EP2" and "IR"; "BOOT" above its button. Vias are kept off every label (NOVIA)
        LABELS = [("BOOT", 4.5, MOD_END + 0.7), ("EP2", 7.46, H - 4.45), ("IR", 15.08, H - 4.45), ("-", 3.65, H - 3.4),
                  ("+", 6.19, H - 3.4), ("T", 8.73, H - 3.4), ("R", 11.27, H - 3.4), ("+", 13.81, H - 3.4),
                  ("K", 16.35, H - 3.4)]
        for s_, x_, y_ in LABELS:
            text(s_, x_, y_, 0.8)   # 0.8: KiCad's (and JLC's) smallest text height
    elif not USB:
        # TOP: only the module and, below it, the IR LED and the status LED
        place("LED_SMD", "LED_0805_2012Metric", "D6", "IR 0805", 7.0, MOD_END + 1.15, 0)
        place("LED_SMD", "LED_0603_1608Metric", "D7", "red", 12.5, MOD_END + 1.15, 0)
        r("R31", 4.2, 14.2, side=B)
    else:
        # TOP: nothing between the module and the USB-C. Two 3 x 2 mm buttons (C&K KXT3's footprint) left of the
        # USB-C; an 0805 IR LED and the status LED on its right. The three resistors go underneath
        place("Button_Switch_SMD", "SW_SPST_CK_KXT3", "SW1", "RESET", 3.25, H - 6.7, 90)
        place("Button_Switch_SMD", "SW_SPST_CK_KXT3", "SW2", "BOOT", 3.25, H - 2.25, 90)
        place("LED_SMD", "LED_0805_2012Metric", "D6", "IR 0805", 16.75, H - 7.05, 90)
        place("LED_SMD", "LED_0603_1608Metric", "D7", "red", 16.75, H - 3.7, 90)
        r("R31", 4.2, 14.2, side=B)
        r("R11", 7.0, 14.0, side=B)
        r("R12", 14.6, 15.2, side=B)
    if FLASH:
        # Built by hand (the user, 2026-12-05): the top on a hot plate, the bottom with an iron. So every part whose
        # pads are underneath it is on the TOP (the module, the gyro, the RGB LED, the buttons), and the bottom has
        # only leaded parts and 0805 chips (0805 the smallest, the user 2026-12-07). No OR-ing diodes: the pins' 5 V is the only supply
        R06, C06 = "R_0805_2012Metric", "C_0805_2012Metric"
        place("Package_LGA", "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "U2", "LSM6DSV16X", 10.0, ROW_Y, 0)
        # THE BOTTOM (redone from nothing, 2026-12-07; the user: use the whole bottom, by function, laid out for the
        # iron). Every 0805 stands the same way (rot 90: its pads above each other), in columns 2.4 apart (0.95 between
        # pads) so that a track runs between columns; each group beside what it serves. (ref, footprint, x, y, rot,
        # value, nets): for a two-pad part the nets go top pad first
        BOT = [
            # 3V3: the regulator under the module's top-left corner, 5 V coming along the top edge from the pins'
            # first; its input cap (10 uF) on its right, on the same 5 V rail. Its output straight down to the module's
            # 3V3 pin's via (P3) and on to the two caps on 3V3: the 100 nF under the via, the 22 uF beside it
            # (2026-12-07, the user: C25 and C26, the two 1 uF, dropped)
            ("U3", "SOT-23-5", 4.95, 2.85, 270, "AP2112K-3.3", None),
            ("C28", C06, 7.75, 2.6, 90, "10uF", ("5V", "GND")),
            ("C22", C06, 3.95, 7.0, 90, "100nF", ("3V3", "GND")),
            ("C21", C06, 6.25, 7.0, 90, "22uF", ("3V3", "GND")),
            # EN: the 1 uF and the 10k up by the module's EN pin (45, the top right corner) and the pins' EN
            ("C23", C06, 13.6, 2.6, 90, "1uF", ("EN", "GND")),
            ("R30", R06, 16.0, 2.6, 90, "10k", ("EN", "3V3")),
            # the battery's divider by IO8 (12)
            ("R14", R06, 3.95, 11.6, 90, "100k", ("VBAT_ADC", "VBAT")),
            ("R15", R06, 6.25, 11.6, 90, "22k", ("VBAT_ADC", "GND")),
            ("C24", C06, 8.55, 11.6, 90, "100nF", ("VBAT_ADC", "GND")),
            # the I2C pull-ups below the module's SDA / SCL; the flashing resistors by the EP2's holes
            ("R9", R06, 3.95, 15.9, 90, "4.7k", ("SCL", "3V3")),
            ("R10", R06, 6.35, 15.9, 90, "4.7k", ("SDA", "3V3")),
            ("R32", R06, 3.95, 20.1, 90, "1k", ("RXD0", "CRSF_RX")),
            ("R33", R06, 6.35, 20.1, 90, "1k", ("TXD0", "CRSF_TX")),
            # the gyro's two caps under it: VDDIO (5) and VDD (8, with CS 12), each 3V3 pad beside its pin's via
            ("C12", C06, 9.4, 18.2, 90, "100nF", ("GND", "3V3")),
            ("C13", C06, 11.5, 18.2, 90, "100nF", ("GND", "3V3")),
            # the IR LED's driver: the FET and its gate's pull-down by IO35 (31); the LED's resistor above its holes
            ("Q4", "SOT-23", 13.5, 12.5, 90, "AO3400", None),
            ("R8", R06, 16.27, 12.0, 90, "100k", ("GND", "IR")),
            ("R6", R06, 15.5, 21.2, 0, "33", ("IR_D", "IR_K")),
            # the RGB LED's cap under it, its 5 V end under the LED's supply pin
            ("C27", C06, 15.5, 18.45, 0, "100nF", ("GND", "5V")),
        ]
        LIBS = {"SOT-23-5": "Package_TO_SOT_SMD", "SOT-23": "Package_TO_SOT_SMD", "D_SOD-323": "Diode_SMD",
                C06: "Capacitor_SMD", R06: "Resistor_SMD"}
        BOT_NETS = {}
        for ref_, fp_, x_, y_, rot_, val_, nets_ in BOT:
            m_ = place(LIBS[fp_], fp_, ref_, val_, x_, y_, rot_, side=B)
            if nets_:
                ps_ = sorted(m_.Pads(), key=lambda p_: (p_.GetPosition().y, p_.GetPosition().x) if rot_ % 180 else (p_.GetPosition().x, p_.GetPosition().y))
                BOT_NETS[ref_] = {ps_[0].GetNumber(): nets_[0], ps_[1].GetNumber(): nets_[1]}
        VALUES = {"SW2": "KXT331LHS", "D7": "WS2812B-2020-V6"}
        for m_ in pcbgen.board.GetFootprints():
            if m_.GetReference() in VALUES:
                m_.SetValue(VALUES[m_.GetReference()])
        # LCSC numbers looked up 2026-12-05 (lcsc.com / jlcpcb.com listings); the others are in pcbgen.LCSC
        pcbgen.LCSC.update({
            ("ESP32-S3-MINI-1U-N8", "ESP32-S3-MINI-1"): "C2980299",
            ("LSM6DSV16X", "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y"): "C5267406",
            ("WS2812B-2020-V6", "LED_WS2812B-2020_PLCC4_2.0x2.0mm"): "C52917434",   # the -V6, the user 2026-12-07 (was C965555)
            ("KXT331LHS", "SW_SPST_CK_KXT3"): "C221822",
            ("AO3400", "SOT-23"): "C20628874",              # FOSAN, the user 2026-12-10 (was AOS C20917); same SOT-23
            ("AP2112K-3.3", "SOT-23-5"): "C22365427",       # MSKSEMI AP2112K-3.3TRG1(MS), the user 2026-12-10 (was Diodes C51118); same pins
        })   # the 0805 passives' numbers are all in pcbgen.LCSC (4.7k and 1 uF added there 2026-12-07)
        # ---- the nets (2026-12-05). The circuit is README.md's; where it says nothing, V2's (../core/gen_pcb.py) ----
        # The module, ESP32-S3-MINI-1 & MINI-1U datasheet v1.7, table 3-1 (checked 2026-12-05 against the PDF, not
        # from memory): GND 1, 2, 42, 43, 46-65; 3V3 3; IO0 4; IO1-IO11 5-15; IO12-IO21 16-25; IO26 26; IO47 27;
        # IO33 28; IO34 29; IO48 30; IO35-IO42 31-38; TXD0 (IO43) 39; RXD0 (IO44) 40; IO45 41; IO46 44; EN 45.
        # The KiCad footprint (Espressif's) numbers its pads the same way: 1 top left, down the left, along the
        # bottom, up the right, back along the top; 61 the 3 x 3 centre pads.
        GPIO_NET = {0: "BOOT", 1: "WHEEL_A", 2: "SERVO", 3: "AUX1", 4: "ESC_PWM", 5: "SER_RX", 6: "CRSF_RX",
                    7: "CRSF_TX", 8: "VBAT_ADC", 9: "ISENSE", 10: "ADC_SPARE", 11: "MOT_IN2", 12: "MOT_IN1",
                    13: "MOT_FAULT", 14: "AUX2", 15: "WHEEL_B", 16: "IMU_INT", 17: "SDA", 18: "SCL", 19: "USB_DN",
                    20: "USB_DP", 21: "SER_TX", 33: "IO_C", 34: "IO_D", 47: "IO_E", 48: "IO_F", 35: "IR",
                    36: "RGB_DIN", 38: "LED", 39: "BTN", 40: "POS_RX", 41: "POS_TX", 42: "PWR_KILL", 43: "TXD0",
                    44: "RXD0"}   # not used: 26, 37, 45, 46 (README.md)
        PIN_GPIO = {4: 0, **{5 + k: 1 + k for k in range(11)}, **{16 + k: 12 + k for k in range(10)}, 26: 26, 27: 47,
                    28: 33, 29: 34, 30: 48, **{31 + k: 35 + k for k in range(8)}, 39: 43, 40: 44, 41: 45, 44: 46}
        NETLIST = {"U1": {"3": "3V3", "45": "EN", **{str(n): "GND" for n in (1, 2, 42, 43, *range(46, 66))},
                          **{str(p_): GPIO_NET[g_] for p_, g_ in PIN_GPIO.items() if g_ in GPIO_NET}}}
        # The two rows, from the antenna end. README.md's table says which side each signal leaves the module by;
        # the order along a row is the routing's (V2's lesson): the module's left pins go to the left row, its right
        # pins to the right one, its bottom row is split, its left end to the left row. 5 V, GND and 3V3 sit at the
        # top of the left row, beside the regulator and the module's 3V3 pin (3); EN and GND at the top of the
        # right row, beside EN (45). VBAT is the battery itself: the divider (R14 / R15) is on this board, its middle
        # goes to IO8. IR_K is the IR LED's cathode (README.md: the LED's resistor is on this board, in series with
        # the driver; its anode goes to any 5 V)
        LEFT = ["5V", "GND", "3V3", "BOOT", "WHEEL_A", "SERVO", "AUX1", "ESC_PWM", "SER_RX", "CRSF_RX", "CRSF_TX",
                "VBAT", "ISENSE", "ADC_SPARE", "MOT_IN2", "MOT_IN1", "MOT_FAULT", "AUX2", "WHEEL_B"]
        # (2026-12-07, the user: IO42 VTX_EN is PWR_KILL, IO43 PWR_HOLD is TXD0, flashing only; IO19 / IO20 are the
        # expansion board's USB, D- / D+. The pins did not move)
        RIGHT = ["EN", "GND", "RXD0", "TXD0", "PWR_KILL", "POS_TX", "POS_RX", "BTN", "LED", "IO_F", "IO_D", "IO_C",
                 "IO_E", "SER_TX", "USB_DP", "USB_DN", "SCL", "SDA", "IR_K"]
        assert len(LEFT) == NL and len(RIGHT) == NR
        NETLIST["J2"] = {str(NL - k): n for k, n in enumerate(LEFT)}    # pad 1 is at the far end (y 23.76)
        NETLIST["J3"] = {str(NR - k): n for k, n in enumerate(RIGHT)}
        NETLIST.update({
            # the regulator, AP2112K-3.3 (SOT-25: 1 VIN, 2 GND, 3 EN, 4 NC, 5 VOUT); EN tied to VIN, as V2
            "U3": {"1": "5V", "2": "GND", "3": "5V", "5": "3V3"},
            "C28": {"1": "5V", "2": "GND"}, "C21": {"1": "3V3", "2": "GND"}, "C22": {"1": "3V3", "2": "GND"},
            # EN: 10k up, 1 uF down (Espressif's values, as V2)
            "R30": {"1": "3V3", "2": "EN"}, "C23": {"1": "GND", "2": "EN"},
            # the battery: 100k / 22k, 100 nF across the 22k (as V1, V2)
            "R14": {"1": "VBAT", "2": "VBAT_ADC"}, "R15": {"1": "VBAT_ADC", "2": "GND"}, "C24": {"1": "VBAT_ADC", "2": "GND"},
            # the gyro, as V2 (the review): 1 SDO/SA0 to ground (0x6A), 2 SDx and 3 SCx to ground, 4 INT1 to IO16,
            # 5 VDDIO and 8 VDD 3V3, 6 and 7 ground, 9 INT2, 10, 11 open, 12 CS to 3V3 (I2C), 13 SCL, 14 SDA
            "U2": {"1": "GND", "2": "GND", "3": "GND", "4": "IMU_INT", "5": "3V3", "6": "GND", "7": "GND", "8": "3V3",
                   "12": "3V3", "13": "SCL", "14": "SDA"},
            "C12": {"1": "3V3", "2": "GND"}, "C13": {"1": "3V3", "2": "GND"},
            "R9": {"1": "3V3", "2": "SCL"}, "R10": {"1": "3V3", "2": "SDA"},
            # the IR LED: IO35 drives Q4's gate (R8 holds it off in reset); Q4 pulls the cathode down through R6.
            # D6's holes: 1 the anode, on 5 V; 2 the cathode, IR_K, which is also on the pins
            "Q4": {"1": "IR", "2": "GND", "3": "IR_D"}, "R8": {"1": "IR", "2": "GND"},
            "R6": {"1": "IR_D", "2": "IR_K"}, "D6": {"1": "5V", "2": "IR_K"},
            # the RGB LED, WS2812B-2020 (1 DOUT, 2 GND, 3 DIN, 4 VDD, as the KiCad footprint and the Worldsemi
            # sheet number them). The -V6 (C52917434, the user 2026-12-07): VDD 3.3-5.3 V, VIH 0.55 VDD = 2.75 V at 5 V,
            # so it runs on 5 V straight and takes the module's 3.3 V data: no diode. 100 nF across it; DOUT open
            "D7": {"2": "GND", "3": "RGB_DIN", "4": "5V"}, "C27": {"1": "GND", "2": "5V"},
            "SW2": {"1": "BOOT", "2": "GND"},
            # the EP2's four holes, left to right -, +, T, R (the silkscreen). T is the EP2's TX: straight to the
            # receiver's RX (IO6) and through R32 to RXD0 (IO44). R is the EP2's RX: straight to IO7 and through
            # R33 to TXD0 (IO43). README.md, 烧录
            "J9": {"1": "GND", "2": "5V", "3": "CRSF_RX", "4": "CRSF_TX"},
            "R32": {"1": "CRSF_RX", "2": "RXD0"}, "R33": {"1": "CRSF_TX", "2": "TXD0"},
        })
        NETLIST.update(BOT_NETS)       # the two-pad parts: as BOT has them, by position
        for m_ in pcbgen.board.GetFootprints():
            for p_ in m_.Pads():
                n_ = NETLIST.get(m_.GetReference(), {}).get(p_.GetNumber())
                if n_:
                    p_.SetNet(pcbgen.net(n_))
    else:
        # BOTTOM, under the module: the gyro in the middle with its caps and pull-ups
        place("Package_LGA", "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "U2", "LSM6DSV16X", MX, 8.0, 0, side=B)
        c("C12", 7.2, 7.4, side=B)
        c("C13", 12.8, 7.4, side=B)
        r("R9", 7.2, 8.6, side=B)
        r("R10", 12.8, 8.6, side=B)
        # 3V3: the regulator, its two diodes and caps
        place("Package_TO_SOT_SMD", "SOT-23-5", "U3", "AP2112K-3.3", 5.2, 3.0, 0, side=B)
        c("C26", 9.4, 2.2, 0, C0603, side=B)
        c("C25", 9.4, 3.9, 0, C0603, side=B)
        place("Diode_SMD", "D_SOD-323", "D1", "", 4.4, 6.2, 0, side=B)
        place("Diode_SMD", "D_SOD-323", "D2", "", 4.4, 8.4, 0, side=B)
        # the module's decoupling and EN's pull-up and delay
        c("C21", 13.5, 2.2, 0, C0603, side=B)
        c("C22", 16.0, 2.2, side=B)
        r("R30", 13.2, 3.7, side=B)
        c("C23", 15.2, 3.7, side=B)
        # the IR LED's driver; the battery's divider
        place("Package_TO_SOT_SMD", "SOT-23", "Q4", "AO3400", 15.0, 12.5, 0, side=B)
        r("R8", 11.5, 11.9, side=B)
        r("R6", 11.0, 13.7, 0, "R_0805_2012Metric", side=B)
        r("R14", 4.2, 11.5, side=B)
        r("R15", 4.2, 12.7, side=B)
        c("C24", 6.3, 11.5, side=B)
else:
    Y1 = 22.25   # the first row of small parts below the module
    # the module's own: 3V3 decoupling, EN's pull-up and delay
    c("C21", 3.5, Y1, 0, C0603)
    c("C22", 6.1, Y1)
    r("R30", 13.2, Y1)
    c("C23", 15.2, Y1)
    # the gyro in the middle, its two caps and pull-ups below it
    place("Package_LGA", "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "U2", "LSM6DSV16X", MX, 23.1, 0)
    c("C12", 9.0, 25.3)
    c("C13", 11.0, 25.3)
    r("R9", 9.0, 26.4)
    r("R10", 11.0, 26.4)
    # 3V3: the regulator, a diode from the pins' 5 V and one from the USB's, its caps
    place("Package_TO_SOT_SMD", "SOT-23-5", "U3", "AP2112K-3.3", 4.1, 24.85, 0)
    c("C26", 7.1, 24.9, 90, C0603)
    c("C25", 3.6, 27.5, 0, C0603)
    place("Diode_SMD", "D_SOD-323", "D1", "", 3.7, 29.4, 0)
    place("Diode_SMD", "D_SOD-323", "D2", "", 7.0, 29.4, 0)
    # the battery's divider and its filter
    r("R14", 5.6, 31.0)
    r("R15", 7.6, 31.0)
    c("C24", 16.0, H - 3.4, 90)
    # the lap IR LED, standing, and its driver; the status LED
    place("LED_THT", "LED_D3.0mm", "D6", "IR", 13.3, 29.3, 0)
    place("Package_TO_SOT_SMD", "SOT-23", "Q4", "AO3400", 16.1, 25.0, 0)
    r("R8", 17.15, Y1)
    r("R6", 13.0, 25.2, 90, "R_0805_2012Metric")
    place("LED_SMD", "LED_0603_1608Metric", "D7", "red", 10.3, 27.9, 0)
    r("R31", 10.3, 29.3)
    # the USB's two CC resistors on its right, the two buttons on its left
    r("R11", 16.0, H - 7.5, 90)
    r("R12", 16.0, H - 5.4, 90)
    place("Button_Switch_SMD", "SW_SPST_B3U-1000P", "SW1", "RESET", 2.4, H - 7.4, 90)
    place("Button_Switch_SMD", "SW_SPST_B3U-1000P", "SW2", "BOOT", 2.4, H - 2.5, 90)




def boxes():
    out = {}
    for m in pcbgen.board.GetFootprints():
        ref = m.GetReference()
        side = "B" if m.IsFlipped() else "F"
        b = m.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd).BBox()
        box = tuple(pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
        if ref == "U1" and MODULE != "mini1":        # the -1U has no antenna end: the footprint's courtyard still has it
            box = (box[0], 0.0, box[2], MOD_END)
        out[ref] = (side, box)
        if ref in ("J2", "J3", "J4", "J8", "J9") or (ref == "D6" and "LED_SMD" not in m.GetFPID().GetLibNickname().wx_str() and not m.IsFlipped() and len(list(m.Pads())) == 2 and m.Pads()[0].GetAttribute() == pcbnew.PAD_ATTRIB_PTH):   # through-hole: its pads take room on the other side too
            pb = [p.GetBoundingBox() for p in m.Pads()]
            g = 0.1 if (FLASH and ref in ("J9", "D6")) else 0.2   # the end row's holes: 0.64 from the pin rows' plastic itself
            pads = (min(pcbnew.ToMM(p.GetLeft()) for p in pb) - g, min(pcbnew.ToMM(p.GetTop()) for p in pb) - g,
                    max(pcbnew.ToMM(p.GetRight()) for p in pb) + g, max(pcbnew.ToMM(p.GetBottom()) for p in pb) + g)
            out[ref + ".pads"] = ("B" if side == "F" else "F", pads)
    return out


def hit(a, b):
    return a[0] < b[2] - 0.01 and b[0] < a[2] - 0.01 and a[1] < b[3] - 0.01 and b[1] < a[3] - 0.01


def check():
    bb = boxes()
    bad = []
    refs = sorted(bb)
    for i, a in enumerate(refs):
        sa, A = bb[a]
        for b in refs[i + 1:]:
            sb, B = bb[b]
            if sa == sb and hit(A, B) and a.split(".")[0] != b.split(".")[0] and {a, b} != {"J9", "D6"} and {a, b} != {"D6", "U2"}:   # one row of holes; the gyro is 1 mm from D6's pads
                bad.append(f"{a} over {b} ({sa})")
        if a == "U1":
            continue
        if a in ("J2", "J3", "J4", "J8", "J9") or (a == "D6" and FLASH):      # the plastic's courtyard may pass the edge: the pads are checked
            continue
        if a.endswith(".pads"):
            if A[0] < -0.01 or A[2] > W + 0.01 or A[3] > H + 0.01 or A[1] < ANT - 0.01:
                bad.append(f"{a} off the board or in the antenna's room: {A}")
            continue
        if A[0] < EDGE - 0.01 or A[2] > W - EDGE + 0.01:
            bad.append(f"{a} off the side: x {A[0]:.2f}..{A[2]:.2f}")
        if A[1] < ANT - 0.01:
            bad.append(f"{a} in the antenna's room: y {A[1]:.2f}")
        if A[3] > H + 0.01 and a != "J1":            # (J1's courtyard passes the edge it is level with)
            bad.append(f"{a} off the end: y {A[3]:.2f}")
    for ref in [k for k in ("U1", "J2", "J3", "SW1", "SW2", "D6", "D7", "D6.pads", "J9") if k in bb]:
        print("  %-8s %s  x %.2f..%.2f  y %.2f..%.2f" % (ref, bb[ref][0], bb[ref][1][0], bb[ref][1][2], bb[ref][1][1], bb[ref][1][3]))
    for line in bad:
        print("  BAD:", line)
    area = sum((B[2] - B[0]) * (B[3] - B[1]) for s, B in bb.values() if s == "F" and B[1] >= 0)
    print("board %.1f x %.1f = %.0f mm2; rows %d + %d (+ end row, see NB) pins; top courtyards %.0f mm2; %d overlaps or misfits"
          % (W, H, W * H, NL, NR, area, len(bad)))
    return not bad


ok = check()

# ==== THE ROUTING (FLASH=1 only, 2026-12-05) ===========================================================================
# Four layers:
#   F.Cu   the parts on the top, signals; under the module a ground pour that ties its ground pads together
#   In1    ground, solid
#   In2    3V3 over the board (PLANE_3V3), 5 V along the end (PLANE_5V: the EP2's + hole, the IR LED's anode)
#   B.Cu   the small parts, signals, a ground pour
# As V2 (../core/gen_pcb.py): (1) PRE, the copper laid by hand: the power, the decoupling, EN, the gyro; (2) the
# planes' vias: one in each of the module's nine centre pads, one beside every other ground or 3V3 pad of a part
# (plane_plan); (3) Freerouting, on F and B only, for the rest; it gets 1 and 2 as protected copper; (4) the pours on F
# and B, stitching vias, dangling stubs pruned. THE ROUTING IS KEPT in core-v3.ses and read back from there;
# REROUTE=1 routes again (needed after any change to the placement, the nets or PRE). PLACE=1: placement only.
# Rules: JLCPCB 4-layer, as V2: tracks 0.15 and up, 0.155 apart, vias 0.5 / 0.3 (0.6 / 0.3 on the power class).
import math  # noqa: E402

CLEAR = 0.155
POUR_CLEAR = 0.26
CLASSES = [("PWR", 0.4, CLEAR, ["5V"]), ("LOGIC_PWR", 0.25, CLEAR, ["3V3", "IR_K", "IR_D", "VBAT"])]
PLANES = ("GND", "3V3", "5V")
# In2, split in two (2026-12-07): 5 V down the left edge under the pins (the pins' first 5 V is in it), along the end
# (the EP2's + and the IR LED's anode) and up under the RGB LED (its supply); 3V3 over the rest
SPLIT = 20.85
X5 = 2.6                          # the 5 V strip's right edge, under the left pins
BUMP = (12.9, 15.6)                # the 5 V region's corner under the RGB LED
PLANE_5V = [(0.3, 0.3), (X5, 0.3), (X5, SPLIT + 0.15), (BUMP[0], SPLIT + 0.15), (BUMP[0], BUMP[1]), (W - 0.3, BUMP[1]),
            (W - 0.3, H - 0.3), (0.3, H - 0.3)]
PLANE_3V3 = [(X5 + 0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, BUMP[1] - 0.3), (BUMP[0] - 0.3, BUMP[1] - 0.3),
             (BUMP[0] - 0.3, SPLIT - 0.15), (X5 + 0.3, SPLIT - 0.15)]
SES = os.path.join(HERE, os.environ.get("NAME", "core-v3") + ".ses")
FR = os.path.join(os.path.dirname(HERE), "tools", "freerouting-1.9.0.jar")
DSN0 = os.path.join(HERE, "route0.dsn")
LAYER_KEY = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B", pcbnew.In2_Cu: "I"}
KEY_LAYER = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I": pcbnew.In2_Cu}
mm = pcbgen.mm
pcbgen.VIA_D = 0.5                 # every via 0.5 / 0.3, the router's too (as V2)


class Copper:
    """What is on the board, for dropping vias where they clear everything else (V2's)."""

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
                self.vias.append((t.GetNetname(), pcbnew.ToMM(t.GetPosition().x), pcbnew.ToMM(t.GetPosition().y), 0.25))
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

    def room(self, x, y):
        return 0.75 < y < H - 0.75 and 0.75 < x < W - 0.75 and not any(
            x0 - 0.25 < x < x1 + 0.25 and y0 - 0.25 < y < y1 + 0.25 for x0, y0, x1, y1 in NOVIA)

    def clear(self, x, y, r, top=None, own=None, net="GND"):
        """A round of copper, radius r, at x, y on the top / the bottom / every layer (a via, top None): True if it
        clears every other net by 0.2 (and a via stays off pads of its own net too, and off every via)."""
        for net_, (x0, y0, x1, y1), f, k, ref, num, smd in self.pads:
            if top is not None and not (f if top else k):
                continue
            if (ref, num) == own:
                continue
            g = r + (0.2 if net_ != net else (-10 if top is not None else 0.1))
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


def in_5v(x, y, m=0.6):
    """Within m of In2's 5 V region: no ground via there (it would cut the strip)."""
    return any(_inside(PLANE_5V, x + dx, y + dy) for dx in (-m, 0, m) for dy in (-m, 0, m))


def in_plane(net, x, y, m=0.5):
    pts = {"5V": PLANE_5V, "3V3": PLANE_3V3}.get(net)
    return pts is None or all(_inside(pts, x + dx, y + dy) for dx in (-m, 0, m) for dy in (-m, 0, m))


LAID = set()
NOVIA = [(0.0, 1.3, X5 + 0.1, H - 0.3)]    # In2's 5 V strip: no via in it; one at its edge narrows it to ~0.6 mm


def label_boxes():
    for d_ in pcbgen.board.Drawings():
        if isinstance(d_, pcbnew.PCB_TEXT) and d_.GetLayer() == pcbnew.F_SilkS:
            bb_ = d_.GetBoundingBox()            # its width; its height the letters' own (the box has a margin)
            y_ = pcbnew.ToMM(d_.GetPosition().y)
            NOVIA.append((pcbnew.ToMM(bb_.GetLeft()), y_ - 0.45, pcbnew.ToMM(bb_.GetRight()), y_ + 0.45))


def body_boxes():
    """No via of another net under a bottom part (the user, 2026-12-07): each one's body (its Fab outline) joins
    NOVIA. Not U3: its ground via under it is its own (pin 2's)."""
    for m_ in pcbgen.board.GetFootprints():
        if not m_.IsFlipped() or m_.GetReference() in ("U3", "J2", "J3"):
            continue
        bbs_ = [g_.GetBoundingBox() for g_ in m_.GraphicalItems() if g_.GetLayer() == pcbnew.B_Fab]
        if bbs_:
            NOVIA.append((min(pcbnew.ToMM(q_.GetLeft()) for q_ in bbs_), min(pcbnew.ToMM(q_.GetTop()) for q_ in bbs_),
                          max(pcbnew.ToMM(q_.GetRight()) for q_ in bbs_), max(pcbnew.ToMM(q_.GetBottom()) for q_ in bbs_)))


def no_via_areas():
    """Rule areas, vias only, so that Freerouting keeps its vias out of NOVIA too."""
    for x0, y0, x1, y1 in NOVIA:
        z = pcbnew.ZONE(pcbgen.board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowTracks(False)
        z.SetDoNotAllowZoneFills(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        for l in pcbgen.copper():
            ls.AddLayer(l)
        z.SetLayerSet(ls)
        o = z.Outline()
        o.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            o.Append(mm(x), mm(y))
        pcbgen.board.Add(z)


def lay(r_):
    for l_, pts in r_["runs"]:
        pcbgen.track(pts, r_["net"], r_["w"], KEY_LAYER[l_])
    for x, y in r_.get("vias", []):
        if (round(x, 3), round(y, 3)) not in LAID:
            LAID.add((round(x, 3), round(y, 3)))
            pcbgen.via(x, y, r_["net"])


def plane_plan(net, skip=()):
    """Every SMD pad of a plane net (not the module's, not the refs in skip) gets a via beside it and a short track,
    unless a via of its net is on it or within reach already (V2's, simplified). Returns what it could not place."""
    cu = Copper()
    missed = []
    for net_, (x0, y0, x1, y1), f, k, ref, num, smd in list(cu.pads):
        if net_ != net or not smd or ref == "U1" or ref in skip:
            continue
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if any(v[0] == net and x0 - 0.35 <= v[1] <= x1 + 0.35 and y0 - 0.35 <= v[2] <= y1 + 0.35 for v in cu.vias):
            continue
        if any(s_[0] == net and s_[1] == ("F" if f else "B") and (cu.seg_d(cx, cy, *s_[2:6]) < 0.05) for s_ in cu.segs):
            continue                               # a hand-laid track of its net starts on it

        def path_ok(vx, vy):
            steps = max(2, int(math.hypot(vx - cx, vy - cy) / 0.1))
            return all(cu.clear(cx + (vx - cx) * i / steps, cy + (vy - cy) * i / steps, 0.1, top=f, own=(ref, num), net=net)
                       for i in range(steps + 1))
        got = False
        for rr in [0.55 + 0.05 * i for i in range(30)]:
            for a_ in range(24):
                vx, vy = cx + rr * math.cos(a_ * math.pi / 12), cy + rr * math.sin(a_ * math.pi / 12)
                if cu.room(vx, vy) and in_plane(net, vx, vy) and cu.clear(vx, vy, 0.25, net=net) and path_ok(vx, vy):
                    cu.vias.append((net, vx, vy, 0.25))
                    cu.segs.append((net, "F" if f else "B", cx, cy, vx, vy, 0.1))
                    LAID.add((round(vx, 3), round(vy, 3)))
                    pcbgen.via(vx, vy, net)
                    pcbgen.track([(cx, cy), (vx, vy)], net, 0.2, pcbnew.F_Cu if f else pcbnew.B_Cu)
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


def board_rect(inset=0.3, ch=0.9):
    x0, y0, x1, y1 = inset, inset, W - inset, H - inset
    return [(x0 + ch, y0), (x1 - ch, y0), (x1, y0 + ch), (x1, y1 - ch), (x1 - ch, y1), (x0 + ch, y1), (x0, y1 - ch), (x0, y0 + ch)]


def rules():
    """Net classes on the board itself: Freerouting gets its track widths from these."""
    ns = pcbgen.board.GetDesignSettings().m_NetSettings
    df = ns.GetDefaultNetclass()
    df.SetTrackWidth(mm(0.15))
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




def freeroute(passes):
    """The signals, by Freerouting (V2's way): the hand-laid copper and the planes' vias protected; In1 and In2 are
    power layers in the DSN, so it routes on F and B only. Every try starts from the same board (DSN0)."""
    dsn = os.path.join(HERE, "route.dsn")
    if not os.path.exists(DSN0):
        pcbnew.ExportSpecctraDSN(pcbgen.board, DSN0)
        t = open(DSN0).read()
        for l_ in ("In1.Cu", "In2.Cu"):
            old = "(layer %s\n      (type signal)" % l_
            assert old in t, l_
            t = t.replace(old, "(layer %s\n      (type power)" % l_)
        t = t.replace("(type route)", "(type protect)")
        open(DSN0, "w").write(t)
    open(dsn, "w").write(open(DSN0).read())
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
    y = 1.0
    while y < H - 0.9:
        x = 1.0
        while x < W - 0.9:
            if (cu.room(x, y) and cu.clear(x, y, 0.25) and all(math.hypot(x - v[1], y - v[2]) > 2.0 for v in cu.vias)
                    and not in_5v(x, y)):          # none through In2's 5 V: its strip is narrow
                pcbgen.via(x, y, "GND")
                cu.vias.append(("GND", x, y, 0.25))
                n += 1
            x += 0.25
        y += 0.25
    print("stitching vias:", n)


def islands():
    """Every separate piece of the outer ground pours tied to In1: a via in each piece that has none (V2's)."""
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
                    if (cu.room(x, y) and not in_5v(x, y)
                            and all(poly.Contains(pcbgen.pt(x + dx, y + dy), i) for dx, dy in ((0.3, 0), (-0.3, 0), (0, 0.3), (0, -0.3)))
                            and cu.clear(x, y, 0.25)):
                        spot = (x, y)
                        break
                    x += 0.05
                y += 0.05
            if spot:
                pcbgen.via(*spot, "GND")
                cu.vias.append(("GND", spot[0], spot[1], 0.25))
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
    import re
    j = drc_json()
    kinds, shown = {}, []
    for v in j.get("violations", []):
        kinds[(v["type"], v["severity"])] = kinds.get((v["type"], v["severity"]), 0) + 1
        if v["severity"] == "error" or v["type"] not in ("silk_overlap", "silk_over_copper", "lib_footprint_mismatch",
                                                          "lib_footprint_issues", "silk_edge_clearance"):
            shown.append("   %s %s | %s" % (v["severity"], v["type"], " | ".join(i.get("description", "")[:70] for i in v["items"])))
    for s_ in shown[:60]:
        print(s_)
    un = j.get("unconnected_items", [])
    for u in un:
        print("   open |", " | ".join(f'{i.get("description", "")[:50]} @{i["pos"]["x"]:.2f},{i["pos"]["y"]:.2f}' for i in u["items"]))
    print("DRC:", {f"{k[0]} ({k[1]})": n for k, n in sorted(kinds.items())}, "| unconnected:", len(un))
    return kinds, len(un)


# ---- PRE: the copper laid by hand ------------------------------------------------------------------------------
# ---- PRE: the copper laid by hand: the power and the parts' own short links (2026-12-07, redone with the bottom) ----
CENTRE = [(x, y) for x in (8.35, 10.0, 11.65) for y in (6.13, 7.78, 9.43)]   # all nine: the bottom is clear under them
PRE = [
    # 5 V: the pins' first (J2, top left) along the top edge, under the regulator's top row: up into its input (1) and
    # EN (3), its input cap C28. (In2's 5 V strip under the left pins takes it to the end of the board)
    {"net": "5V", "w": 0.4, "runs": [("B", [(1.11, 0.9), (1.36, 0.65), (7.75, 0.65)]), ("B", [(4.0, 0.65), (4.0, 1.71)]),
                                     ("B", [(5.9, 0.65), (5.9, 1.71)]), ("B", [(7.75, 0.65), (7.75, 1.65)])]},
    # the regulator's ground (2) to a via under its body
    {"net": "GND", "w": 0.3, "runs": [("B", [(4.95, 1.71), (4.95, 2.85)])], "vias": [(4.95, 2.85)]},
    # 3V3: the regulator's output (5) down to P3, the module's 3V3 pin's via, and on along the row of its caps; on the
    # top P3 to the module's 3V3 pin (3), and that to the pins' 3V3 (J2, third from the top). P3 feeds In2
    {"net": "3V3", "w": 0.4, "runs": [("B", [(4.0, 3.99), (4.0, 4.6), (3.95, 5.1), (3.95, 6.05), (6.25, 6.05)]),
                                      ("F", [(3.0, 3.53), (3.7, 3.53), (3.95, 3.78), (3.95, 5.1)]),
                                      ("F", [(3.0, 3.53), (1.11, 3.44)])], "vias": [(3.95, 5.1)]},
    # EN (45) out to the pins' EN (J3, top right); under it along the top edge to the 10k up (R30) and the 1 uF (C23)
    {"net": "EN", "w": 0.25, "runs": [("F", [(17.0, 1.83), (18.0, 1.83), (18.89, 0.9)]),
                                      ("B", [(18.89, 0.9), (13.6, 0.9), (13.6, 1.65)]), ("B", [(16.0, 0.9), (16.0, 1.69)])]},
    # the module's ground pads round its edge, tied to the pour under it (GND_UNDER): the top row and its corners by
    # one bar, 1, 2, 42, 43 inwards; the bottom corners (63, 64) each to a via of its own
    {"net": "GND", "w": 0.3, "runs": [("F", [(3.0, 0.78), (17.0, 0.78)])] + [("F", [(x, 0.78), (x, 1.75)]) for x in (5.75, 10.0, 14.25)]
     + [("F", [(3.0, 0.78), (3.0, 2.68)]), ("F", [(3.0, 1.83), (4.6, 1.83)]), ("F", [(3.0, 2.68), (4.6, 2.68)]),
        ("F", [(17.0, 3.53), (15.4, 3.53)]), ("F", [(17.0, 4.38), (15.4, 4.38)]), ("F", [(17.0, 3.53), (17.0, 4.38)])]},
    # (63 straight down to a via just off the module's corner, between R9's pads on B; 64 out below it. 63 used to go
    # inwards on a diagonal, which walled IO11 (15) in: it then had no way out but the left channel, full)
    {"net": "GND", "w": 0.2, "runs": [("F", [(3.0, 14.78), (2.98, 15.9)]), ("F", [(17.0, 14.78), (16.7, 15.65)])],
     "vias": [(2.98, 15.9), (16.7, 15.65)]},
    # the left channel between the module's 13-14 and J2 holds two tracks, not three: IO9 (13) ISENSE outermost to
    # J2.7, IO10 (14) ADC_SPARE inside it to J2.6, both on F, fixed (Freerouting never fitted ISENSE, 2026-12-07);
    # IO11 (15) goes inwards to a via, the router's
    {"net": "ISENSE", "w": 0.15, "runs": [("F", [(3.0, 12.03), (1.845, 12.03), (1.845, 16.14), (1.11, 16.14)])]},
    {"net": "ADC_SPARE", "w": 0.15, "runs": [("F", [(3.0, 12.88), (2.45, 12.88), (2.165, 13.165), (2.165, 17.41),
                                                      (1.11, 17.41)])]},
    # the battery's divider: IO8 (12) to a via between R14 and R15, along their top pads to C24
    {"net": "VBAT_ADC", "w": 0.2, "runs": [("F", [(3.0, 11.18), (3.6, 11.18), (4.1, 10.69), (5.1, 10.69)]),
                                           ("B", [(3.95, 10.69), (8.55, 10.69)])], "vias": [(5.1, 10.69)]},
    # the gyro (F). Ground: 1-3 joined along their edge and to a via on their left (over C12's ground pad), 6 and 7
    # to a via below them. 3V3: VDDIO (5) to a via below it, onto C12; CS (12) round the right to VDD (8) and a via
    # below it, onto C13
    {"net": "GND", "w": 0.25, "runs": [("F", [(8.838, 17.7), (8.838, 18.7)]), ("F", [(8.838, 18.2), (8.1, 18.2)]),
                                       ("B", [(8.1, 18.2), (8.68, 17.6), (9.4, 17.25)])], "vias": [(8.1, 18.2)]},
    {"net": "GND", "w": 0.25, "runs": [("F", [(10.0, 19.36), (10.5, 19.36)]), ("F", [(10.25, 19.36), (10.25, 20.1)])],
     "vias": [(10.25, 20.1)]},
    {"net": "3V3", "w": 0.25, "runs": [("F", [(9.5, 19.36), (9.45, 20.1)]), ("B", [(9.45, 20.1), (9.4, 19.15)]),
                                       ("F", [(10.5, 17.54), (10.5, 17.0), (11.85, 17.0), (11.85, 20.15)]),
                                       ("F", [(11.162, 19.2), (11.85, 19.2)]), ("B", [(11.85, 20.15), (11.5, 19.15)])],
     "vias": [(9.45, 20.1), (11.85, 20.15)]},
    # the RGB LED: its supply (4) to a via above it, into In2's 5 V and onto C27 underneath; its ground (2) to a via
    # below-left of it (clear of the "IR" label), onto C27's other end
    {"net": "5V", "w": 0.4, "runs": [("F", [(16.41, 17.9), (16.41, 17.05)]), ("B", [(16.41, 17.05), (16.45, 18.45)])],
     "vias": [(16.41, 17.05)]},
    {"net": "GND", "w": 0.25, "runs": [("F", [(14.59, 19.0), (13.9, 19.6)]), ("B", [(13.9, 19.6), (14.55, 18.45)])],
     "vias": [(13.9, 19.6)]},
    # C27's ground its own via too, straight above its pad (the user: R8, C27 and D7 pin 2 each a ground via)
    {"net": "GND", "w": 0.25, "runs": [("B", [(14.55, 18.45), (14.55, 16.95)])], "vias": [(14.55, 16.95)]},
]


def route():
    for p_ in pcbgen.board.FindFootprintByReference("U2").Pads():   # the LGA's pads are 0.35 at 0.5 pitch: 0.344,
        sz = p_.GetSize()                                           # for 6 mil between them (as V2)
        p_.SetSize(pcbnew.VECTOR2I(min(sz.x, mm(0.344)), sz.y) if sz.x < sz.y else pcbnew.VECTOR2I(sz.x, min(sz.y, mm(0.344))))
    for m in pcbgen.board.GetFootprints():          # silkscreen off the board: the MINI-1's antenna end, the pin
        for g_ in list(m.GraphicalItems()):          # rows' outline on the bottom (under their plastic anyway)
            if g_.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and (m.GetReference() in ("J2", "J3") or (
                    m.GetReference() == "U1" and pcbnew.ToMM(g_.GetBoundingBox().GetTop()) < 0.2)):
                m.Remove(g_)
    for m in pcbgen.board.GetFootprints():          # the library's silkscreen lines are 0.12; JLC prints 0.15 and up
        for g_ in m.GraphicalItems():
            if g_.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and hasattr(g_, "SetWidth") and 0 < g_.GetWidth() < mm(0.15):
                g_.SetWidth(mm(0.15))
    pcbgen.board.GetDesignSettings().m_HoleClearance = mm(0.25)
    # nothing within 0.3 of the board's edge (copper to edge, as V2), nor in its rounded corners: the router does
    # not know the rule
    for box in ((0, 0, W, 0.3), (0, H - 0.3, W, H), (0, 0, 0.3, H), (W - 0.3, 0, W, H)):
        keepout(*box)
    for cx, cy, sx, sy in ((0, 0, 1, 1), (W, 0, -1, 1), (0, H, 1, -1), (W, H, -1, -1)):
        keepout(0, 0, 0, 0, pts=[(cx, cy), (cx + sx * 1.0, cy), (cx, cy + sy * 1.0)])
    label_boxes()
    body_boxes()
    no_via_areas()
    rules()
    pcbgen.project(OUT, CLASSES, default=(0.15, CLEAR), rules={"min_copper_edge_clearance": 0.3})
    for r_ in PRE:
        lay(r_)
    # the module's centre pads: a via in each (tented); the bottom is clear under them
    for x, y in CENTRE:
        lay({"net": "GND", "w": 0.2, "runs": [], "vias": [(x, y)]})
    plane_plan("GND")
    plane_plan("3V3")
    plane_plan("5V")
    # the planes; and the pour under the module on the top, inside its pads, which ties its ground pads together
    zone("GND", pcbnew.In1_Cu, board_rect())
    zone("3V3", pcbnew.In2_Cu, PLANE_3V3)
    zone("5V", pcbnew.In2_Cu, PLANE_5V)
    under = zone("GND", pcbnew.F_Cu, [(4.3, 1.4), (15.7, 1.4), (15.7, 14.2), (4.3, 14.2)], priority=1)
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    before = len(pcbgen.board.GetTracks())
    if os.environ.get("REROUTE") or not os.path.exists(SES):
        # Freerouting's result swings with the pass limit: try a few, keep the first that routes everything
        if os.path.exists(DSN0):
            os.remove(DSN0)
        for passes in [int(v) for v in os.environ.get("PASSES", "400,300,500,250,600,350,450").split(",")]:
            freeroute(passes)
            import_ses()
            left = [n for n in unrouted() if n not in ("GND",)]
            print("   %d passes, left:" % passes, left)
            if not left:
                break
        os.remove(DSN0)
    else:
        import_ses()
    print("tracks and vias:", before, "before the router,", len(pcbgen.board.GetTracks()), "after")
    pcbgen.board.Remove(under)                   # the whole top's pour covers it now
    for l_ in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone("GND", l_, board_rect())
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    stitch()
    islands()
    prune()
    tent()
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())


if FLASH and ok and not os.environ.get("PLACE"):
    route()
save(OUT)
if FLASH and ok and not os.environ.get("PLACE"):
    report()
for side in ("top", "bottom"):
    png = os.path.join(HERE, os.environ.get("NAME", "core-v3") + "_" + side + ".png")
    subprocess.run([pcbgen.CLI, "pcb", "render", "--side", side, "--width", str(int(1300 * max(1.0, 1.75 * W / H))), "--height", "1300", "--zoom", "0.85", "-o", png, OUT],
                   check=True, capture_output=True)
    print("drew", png)
# the whole board as one model, for the expansion board's renders (../expansion-v3): origin the board's centre
if not os.environ.get("NAME"):
    subprocess.run([pcbgen.CLI, "pcb", "export", "vrml", "--units", "tenths", "-f", "-o", os.path.join(HERE, "core-v3.wrl"), OUT],
                   check=True, capture_output=True)
# FAB=1: Gerbers, BOM and placement file for JLCPCB, to look at the parts on its preview. NOT a board to order: there
# are no nets and no tracks yet. The pin rows, the EP2's and the IR LED's holes are not fitted
if os.environ.get("FAB"):
    pcbgen.fab(OUT, fitted="UQCRDS")
sys.exit(0 if ok else 1)
