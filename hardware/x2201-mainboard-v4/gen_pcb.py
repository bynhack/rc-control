"""The X2201 main board V4: one board again (V1's 40 x 40, its holes and its plugs' places), with V2's circuit
(the bench-tested one) and an ESP32-S3-WROOM-1U-N16R8 soldered on. 4 layers. PLACEMENT ONLY so far: no nets, no
routing (the user confirms the placement first).

Decided by the user, 2026-12-15: one board on V1's outline; plugs as V1 and where V1 had them, but: the EP2's ZH
socket (V1's J2) is gone (its four solder holes stay), the VTX keeps V1's ZH1.5 4P, the main motor as V1 (DRV8874,
PH2.0 plug); the steering is a three-wire servo on V1's ZH1.5 3P plug (the eight cars already have one); 5 V from
the LMR51430 buck; V2's discrete power switch; CJQ4406A reverse guard; 4 layers; the USB-C at the rear between the
module and the EP2's holes (the WROOM is too long to leave V1's USB place behind it), so the IR LED moves right.

One side, as V1: JLC places everything on the top (0402 passives); the user solders the module, the through-hole
parts and the wires. No lights. Two 0805 capacitors underneath (the module's decoupling), by hand.

  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen_pcb.py
"""

import math
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pcbnew  # noqa: E402
import pcbgen  # noqa: E402
from pcbgen import mm, outline, place, save  # noqa: E402

OUT = os.path.join(HERE, "x2201-mainboard-v4.kicad_pcb")
W, H, CORNER = 40.0, 40.0, 2.0
M2_HOLE = (22.28, 29.71)      # as V1: M2 clearance 2.4, the screw's head 4.0 across
POST_HOLE = (28.71, 7.68)     # as V1: the post's 3.5 tip, hole 3.6
KEEP = {"MH1": (M2_HOLE, 2.4), "MH2": (POST_HOLE, 2.1)}    # on the top: the screw's head; the post's tip
KEEP_B = 2.7                  # underneath: the boss (4.95 across) and the post (5.0)
EDGE = 0.25
B = "B"

R08, C08, C12 = "R_0805_2012Metric", "C_0805_2012Metric", "C_1206_3216Metric"
R04, C04 = "R_0402_1005Metric", "C_0402_1005Metric"   # JLC places these (the user, 2026-12-15)
SOT, SOD = "SOT-23", "D_SOD-323"
R06, S123, BOOT = "R_0603_1608Metric", "D_SOD-123", "SW_SPST_TS-1088-xR020"
PH2T = "JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal"
ESOP = "SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm"
ZH4S = "JST_ZH_S4B-ZR-SM4A-TF_1x04-1MP_P1.50mm_Horizontal"
ZH2S = "JST_ZH_S2B-ZR-SM4A-TF_1x02-1MP_P1.50mm_Horizontal"
PH2S = "JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal"
ZH3S = "JST_ZH_S3B-ZR-SM4A-TF_1x03-1MP_P1.50mm_Horizontal"
USBC = "USB_C_Receptacle_HRO_TYPE-C-31-M-12"
HTSSOP = "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm"
WIRE = "SolderWire-0.5sqmm_1x01_D0.9mm_OD2.1mm"   # 20 AWG, as V1
HDR = "Connector_PinHeader_2.54mm"
NOTE = {}                     # ref: what it is, for the drawing


def P(lib, fp, ref, what, x, y, rot=0, side="F"):
    NOTE[ref] = what
    return place(lib, fp, ref, what, x, y, rot, side=side)


def r(ref, what, x, y, rot=0, fp=None, side="F"):
    return P("Resistor_SMD", fp or R04, ref, what, x, y, rot, side)


def c(ref, what, x, y, rot=0, fp=None, side="F"):
    return P("Capacitor_SMD", fp or C04, ref, what, x, y, rot, side)


def q(ref, what, x, y, rot=0, side="F"):
    return P("Package_TO_SOT_SMD", SOT, ref, what, x, y, rot, side)


def d(ref, what, x, y, rot=0, side="F", fp=None):
    return P("Diode_SMD", fp or SOD, ref, what, x, y, rot, side)


def npth(ref, xy, dia):
    m = pcbnew.FOOTPRINT(pcbgen.board)
    m.SetReference(ref)
    m.SetPosition(pcbgen.pt(*xy))
    p = pcbnew.PAD(m)
    p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(pcbnew.VECTOR2I(mm(dia), mm(dia)))
    p.SetDrillSize(pcbnew.VECTOR2I(mm(dia), mm(dia)))
    p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
    p.SetPosition(pcbgen.pt(*xy))
    m.Add(p)
    m.Reference().SetVisible(False)
    pcbgen.board.Add(m)


npth("MH1", M2_HOLE, 2.4)
npth("MH2", POST_HOLE, 3.6)

# ---- footprints KiCad does not have -----------------------------------------------------------------------------------
def zh_tht(ref, what, n, x, y, rot):
    """A through-hole right-angle ZH1.5 plug, HCTL HC-ZH1.5-nAW (its drawing): 0.7 holes at 1.5, the body 1.5n + 1.5
    wide, the mouth 4.8 in front of the pins, 1.2 behind them (JST S*B-ZR: 4.6 / 1.4). (x, y) is the middle of the
    pins; turned as KiCad's side-entry plugs (0: the mouth toward +y, pin 1 on the left), as the SMD ones were."""
    NOTE[ref] = what
    m = pcbnew.FOOTPRINT(pcbgen.board)
    m.SetFPID(pcbnew.LIB_ID("x2201", "HC-ZH1.5-%dAW_Horizontal" % n))
    m.SetReference(ref)
    m.SetValue(what)
    m.SetAttributes(pcbnew.FP_THROUGH_HOLE)
    for k in range(n):
        q_ = pcbnew.PAD(m)
        q_.SetNumber(str(k + 1))
        q_.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        q_.SetShape(pcbnew.PAD_SHAPE_RECTANGLE if k == 0 else pcbnew.PAD_SHAPE_OVAL)
        q_.SetSize(pcbnew.VECTOR2I(mm(1.1), mm(1.7)))
        q_.SetDrillSize(pcbnew.VECTOR2I(mm(0.75), mm(0.75)))
        q_.SetLayerSet(pcbnew.PAD.PTHMask())
        q_.SetFPRelativePosition(pcbgen.pt((k - (n - 1) / 2) * 1.5, 0))
        m.Add(q_)
    hw = (1.5 * n + 1.5) / 2
    for layer, g, w in ((pcbnew.F_Fab, 0, 0.1), (pcbnew.F_SilkS, 0.11, 0.12), (pcbnew.F_CrtYd, 0.25, 0.05)):
        sh = pcbnew.PCB_SHAPE(m, pcbnew.SHAPE_T_RECT)
        sh.SetStart(pcbgen.pt(-hw - g, -1.2 - g))
        sh.SetEnd(pcbgen.pt(hw + g, 4.8 + g))
        sh.SetLayer(layer)
        sh.SetWidth(mm(w))
        m.Add(sh)
    m.SetPosition(pcbgen.pt(x, y))
    pcbgen.board.Add(m)
    m.SetOrientationDegrees(rot)
    m.Reference().SetVisible(False)
    m.Value().SetVisible(False)
    m.BuildCourtyardCaches()
    return m


def micro_usb(ref, what, x, y):
    """The USB Micro-B socket, SHOU HAN MicroXNJ (C404969; its drawing), mouth toward -y. (x, y): its middle, on the
    drawing's "PCB layout" line (the board's edge there). Seen from above with the mouth up, pin 1 (VBUS) is on the
    right. The signal pads are 0.4 shorter at the back than the drawing's (its tails end 5.13 behind the line; these
    pads at 5.6), to clear the post. The two small pads under the shell's front are left out: past the edge."""
    NOTE[ref] = what
    m = pcbnew.FOOTPRINT(pcbgen.board)
    m.SetFPID(pcbnew.LIB_ID("x2201", "USB_Micro-B_SHOUHAN_MicroXNJ"))
    m.SetReference(ref)
    m.SetValue(what)
    m.SetAttributes(pcbnew.FP_THROUGH_HOLE)

    def pad_(n, px, py, w, h, dw=0, dh=0):
        q_ = pcbnew.PAD(m)
        q_.SetNumber(n)
        q_.SetSize(pcbnew.VECTOR2I(mm(w), mm(h)))
        if dw:
            q_.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            q_.SetShape(pcbnew.PAD_SHAPE_OVAL)
            if dw != dh:
                q_.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG)
            q_.SetDrillSize(pcbnew.VECTOR2I(mm(dw), mm(dh)))
            q_.SetLayerSet(pcbnew.PAD.PTHMask())
        else:
            q_.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            q_.SetShape(pcbnew.PAD_SHAPE_RECTANGLE)
            q_.SetLayerSet(pcbnew.PAD.SMDMask())
        q_.SetFPRelativePosition(pcbgen.pt(px, py))
        m.Add(q_)
    for k in range(5):
        pad_(str(k + 1), 1.3 - 0.65 * k, (4.37 + 5.6) / 2, 0.4, 5.6 - 4.37)
    for sx in (-1, 1):
        pad_("SH", sx * 3.625, 1.97, 1.25, 1.6, 0.7, 1.1)
        pad_("SH", sx * 2.425, 4.65, 1.25, 1.25, 0.7, 0.7)
    for layer, x0, y0, x1, y1, w in ((pcbnew.F_Fab, -3.75, -0.84, 3.75, 4.9, 0.1), (pcbnew.F_CrtYd, -4.4, -1.0, 4.4, 5.75, 0.05)):
        sh = pcbnew.PCB_SHAPE(m, pcbnew.SHAPE_T_RECT)
        sh.SetStart(pcbgen.pt(x0, y0))
        sh.SetEnd(pcbgen.pt(x1, y1))
        sh.SetLayer(layer)
        sh.SetWidth(mm(w))
        m.Add(sh)
    m.SetPosition(pcbgen.pt(x, y))
    pcbgen.board.Add(m)
    m.Reference().SetVisible(False)
    m.Value().SetVisible(False)
    m.BuildCourtyardCaches()
    return m


def long_pads(m, out=0.55):
    """The gyro (LGA-14, soldered by the user): each pad 0.55 longer outward, so the solder shows and an iron can touch
    it; its courtyard grows with them."""
    for q_ in m.Pads():
        o, z = q_.GetFPRelativePosition(), q_.GetSize()
        ox, oy = pcbnew.ToMM(o.x), pcbnew.ToMM(o.y)
        sx, sy = pcbnew.ToMM(z.x), pcbnew.ToMM(z.y)
        if sx > sy:
            q_.SetSize(pcbnew.VECTOR2I(mm(sx + out), mm(sy)))
            q_.SetFPRelativePosition(pcbgen.pt(ox + math.copysign(out / 2, ox), oy))
        else:
            q_.SetSize(pcbnew.VECTOR2I(mm(sx), mm(sy + out)))
            q_.SetFPRelativePosition(pcbgen.pt(ox, oy + math.copysign(out / 2, oy)))
    for g in list(m.GraphicalItems()):
        if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.F_SilkS):
            m.Remove(g)
    a_ = m.GetOrientationDegrees()
    sh = pcbnew.PCB_SHAPE(m, pcbnew.SHAPE_T_RECT)
    wx, wy = (2.25, 2.0) if a_ % 180 == 0 else (2.0, 2.25)
    c_ = m.GetPosition()
    sh.SetStart(pcbnew.VECTOR2I(c_.x - mm(wx), c_.y - mm(wy)))
    sh.SetEnd(pcbnew.VECTOR2I(c_.x + mm(wx), c_.y + mm(wy)))
    sh.SetLayer(pcbnew.F_CrtYd)
    sh.SetWidth(mm(0.05))
    m.Add(sh)
    m.BuildCourtyardCaches()
    return m


def esop_with_hole(m, drill=1.2, ring=1.9):
    """SA8336E's exposed pad with a plated hole and the same pad underneath, as the V3 expansion board: an iron from
    underneath melts solder through to the chip."""
    for q_ in list(m.Pads()):
        if q_.GetNumber() == "9":
            h_ = pcbnew.PAD(m)
            h_.SetNumber("9")
            h_.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            h_.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
            h_.SetSize(pcbnew.VECTOR2I(mm(ring), mm(ring)))
            h_.SetDrillSize(pcbnew.VECTOR2I(mm(drill), mm(drill)))
            h_.SetLayerSet(pcbnew.PAD.PTHMask())
            h_.SetFPRelativePosition(q_.GetFPRelativePosition())
            m.Add(h_)
            u_ = pcbnew.PAD(q_)
            for pad_, ls_ in ((u_, (pcbnew.B_Cu, pcbnew.B_Mask)), (q_, (pcbnew.F_Cu, pcbnew.F_Mask))):
                ls = pcbnew.LSET()
                for l_ in ls_:
                    ls.AddLayer(l_)
                pad_.SetLayerSet(ls)
            m.Add(u_)
        elif q_.GetNumber() == "":
            m.Remove(q_)
    return m


def iron_pads(m, gap=2.2, span=6.6):
    """The inductor (FXL0530, 5.4 x 5.2, its terminals fold up its two ends; the user's choice, 2026-12-16, soldered with
    an iron): the maker's land (2.2 between, 6.0 over both, 2.5 high) made 6.6 over both, so 0.6 shows at each end."""
    for p_ in m.Pads():
        o = p_.GetFPRelativePosition()
        p_.SetSize(pcbnew.VECTOR2I(mm((span - gap) / 2), mm(2.5)))
        p_.SetFPRelativePosition(pcbgen.pt(math.copysign((span + gap) / 4, pcbnew.ToMM(o.x)), 0))
    old = [g for g in m.GraphicalItems() if g.GetLayer() == pcbnew.F_CrtYd]
    sh = pcbnew.PCB_SHAPE(m, pcbnew.SHAPE_T_RECT)
    c_ = m.GetPosition()
    sh.SetStart(pcbnew.VECTOR2I(c_.x - mm(3.48), c_.y - mm(2.78)))
    sh.SetEnd(pcbnew.VECTOR2I(c_.x + mm(3.48), c_.y + mm(2.78)))
    sh.SetLayer(pcbnew.F_CrtYd)
    sh.SetWidth(mm(0.05))
    m.Add(sh)
    for g in old:
        m.Remove(g)
    REMOVED.extend(old)
    m.BuildCourtyardCaches()
    return m


REMOVED = []


def module_holes(m):
    """The module's ground pad, soldered from underneath by hand (the user, 2026-12-16): its twelve 0.2 vias become a
    1.5 hole in the middle (an iron's tip, the solder) and four 1.0 ones round it, and the same 3.9 square is bare copper
    underneath. No paste windows: the holes would drink it."""
    big = [p_ for p_ in m.Pads() if p_.GetNumber() == "41" and p_.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    assert len(big) == 1
    old = [p_ for p_ in m.Pads() if p_.GetNumber() == "" or (
        p_.GetNumber() == "41" and p_.GetAttribute() == pcbnew.PAD_ATTRIB_PTH)]
    o = big[0].GetFPRelativePosition()
    ox, oy = pcbnew.ToMM(o.x), pcbnew.ToMM(o.y)
    for dx, dy, dia in ((0, 0, 1.5), (-1.25, -1.25, 1.0), (1.25, -1.25, 1.0), (-1.25, 1.25, 1.0), (1.25, 1.25, 1.0)):
        h_ = pcbnew.PAD(m)
        h_.SetNumber("41")
        h_.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        h_.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        h_.SetSize(pcbnew.VECTOR2I(mm(dia + 0.4), mm(dia + 0.4)))
        h_.SetDrillSize(pcbnew.VECTOR2I(mm(dia), mm(dia)))
        h_.SetLayerSet(pcbnew.PAD.PTHMask())
        h_.SetFPRelativePosition(pcbgen.pt(ox + dx, oy + dy))
        m.Add(h_)
    u_ = pcbnew.PAD(big[0])
    for pad_, ls_ in ((big[0], (pcbnew.F_Cu, pcbnew.F_Mask)), (u_, (pcbnew.B_Cu, pcbnew.B_Mask))):
        ls = pcbnew.LSET()
        for l_ in ls_:
            ls.AddLayer(l_)
        pad_.SetLayerSet(ls)
    m.Add(u_)
    for p_ in m.Pads():                           # spokes into the planes, or an iron cannot heat it
        if p_.GetNumber() == "41":
            p_.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    for p_ in old:                                # last, and kept referenced: pcbnew's Python breaks otherwise
        m.Remove(p_)
    REMOVED.extend(old)
    return m


# ================================ TOP ==================================================================================
# 2026-12-16, the user: JLC places only its basic-library parts; he solders everything else. Through-hole right-angle
# plugs; SA8336E (the stock car's and the V3's driver); LSM6DS3TR-C; a red and a green LED; the IR LED back where V1
# had it; the USB a Micro-B (C404969) on the FRONT edge between the motor's plug and the servo's (no Type-C with data
# pins fits there). The battery's pads and the motor's plug stay where V1 had them.
MX, MY = 10.04, 29.86
module_holes(P("RF_Module", "ESP32-S3-WROOM-1U", "U1", "ESP32-S3-WROOM-1U-N16R8", MX, MY, 180, "F"))

# ---- front edge, as V1: the battery's pads, the reverse guard behind them, the motor's plug; then the USB
P("Connector_Wire", WIRE, "W2", "电池 −", 9.5, 2.0, 0, "F")
P("Connector_Wire", WIRE, "W1", "电池 +", 14.5, 2.0, 0, "F")
P("Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm", "Q1", "防反接 CJQ4406A", 11.9, 6.6, 180, "F")
r("R1", "10k 防反接栅极", 12.5, 11.6, 90)
P("Connector_JST", PH2T, "J7", "主电机 PH2.0 2P 弯插", 22.0, 6.99, 180, "F")
micro_usb("J1", "Micro-USB C404969", 28.95, -0.4)

# ---- the motor's driver behind its plug, outputs toward it; its supply's capacitors at its VM pin
c("C24", "100nF 电机两端", 21.0, 9.4, 0)
esop_with_hole(P("Package_SO", ESOP, "U5", "主电机驱动 SA8336E", 19.6, 13.7, 90, "F"))
c("C16", "100nF 电机电源", 22.86, 15.9, 90)
c("C15", "22µF 25V 电机电源", 24.56, 13.35, 90, C12)

# ---- left edge, as V1: the fan, the power button and its sense, the battery's divider; the BOOT key behind them
zh_tht("J4", "风扇 ZH1.5 2P 弯插", 2, 4.8, 4.5, 270)
zh_tht("J6", "电源键 ZH1.5 2P 弯插", 2, 4.8, 12.3, 270)
c("C32", "100nF 风扇", 8.3, 9.9)
r("R28", "10k 按键下拉", 10.45, 9.9)
q("Q6", "按键检测 AO3400", 10.0, 12.2)
r("R33", "2.2k 按键限流", 9.2, 14.5)
r("R14", "100k 电量分压", 9.2, 15.6)
r("R15", "22k 电量分压", 11.4, 15.6)
c("C11", "100nF 电量", 11.4, 14.5)
P("Button_Switch_SMD", BOOT, "SW1", "BOOT 键", 3.5, 17.2, 0, "F")
d("D5", "主控保持 → 开机", 9.2, 17.8, fp=S123)

# ---- the 5 V buck, behind the post
P("Package_TO_SOT_SMD", "SOT-23-6", "U4", "5V 降压 LMR51430", 28.4, 12.9, 180, "F")
c("C1", "10µF 降压输入", 32.0, 12.91, 90, C08)
c("C27", "100nF 降压输入", 33.55, 12.95, 90)
c("C5", "100nF 自举", 27.0, 15.15)
r("R3", "22k 反馈", 30.7, 10.6, 0)
r("R5", "3k 反馈", 26.0, 10.23, 0, R06)
iron_pads(P("Inductor_SMD", "L_Changjiang_FXL0530", "L1", "电感 4.7µH FXL0530", 27.63, 18.51, 0, "F"))
c("C3", "22µF 5V 输出", 32.9, 17.75, 0, C08)
c("C4", "22µF 5V 输出", 32.9, 19.85, 0, C08)

# ---- right edge: the servo's plug and the VTX's, mouths and pins as V1; the servo's caps; the VTX's switch
zh_tht("P2", "舵机 ZH1.5 3P 弯插", 3, 35.2, 4.8, 90)
c("C10", "100µF 舵机储能", 37.3, 11.2, 0, C12)
c("C2", "100nF 舵机", 33.9, 9.9)
zh_tht("J3", "图传 ZH1.5 4P 弯插", 4, 35.2, 26.3, 90)
c("C7", "10µF 图传", 32.84, 15.7, 180, C08)
q("Q2", "图传开关 AO3401", 37.7, 14.6)
q("Q3", "图传开关驱动 AO3400", 37.7, 18.4)
r("R2", "100k 图传栅极", 35.28, 13.6, 90)
r("R4", "1k 图传开关", 35.28, 15.6, 90)
r("R7", "100k 图传下拉", 35.28, 17.6, 90)
c("C8", "100nF 图传", 35.28, 19.6, 90)
P("Fuse", "Fuse_1206_3216Metric", "F1", "保险丝 1.1A 图传", 28.0, 22.5, 0, "F")
r("R38", "4.7k 图传串口", 32.2, 21.5)
r("R39", "4.7k 图传串口", 32.2, 22.6)

# ---- 3.3 V, the module's EN and the power switch's parts, between the motor driver, the buck and the M2 screw
P("Package_TO_SOT_SMD", "SOT-23-5", "U3", "3.3V 稳压 AP2112K", 22.0, 19.7, 0, "F")
c("C25", "1µF 稳压输入", 21.3, 21.95)
r("R30", "10k EN 上拉", 23.5, 21.95)
c("C26", "22µF 3.3V", 22.4, 23.5, 0, C08)
c("C23", "1µF EN", 21.3, 25.05)
r("R34", "22k 保持串联", 23.5, 25.05)
r("R16", "100k 开机下拉", 21.3, 26.15)
c("C20", "100nF 开机", 23.5, 26.15)
d("D2", "板上 5V 二极管", 27.0, 25.0, fp=S123)
d("D1", "USB 5V 二极管", 27.0, 27.4, fp=S123)
d("D4", "按键 → 开机", 31.4, 24.7)
d("D8", "降压 EN 钳位", 31.4, 26.7)

# ---- rear edge: the IR LED and the EP2's holes where V1 had them; the gyro, far from the motor driver and the buck
P("LED_THT", "LED_D3.0mm", "D6", "计圈红外灯", 22.25, 36.3, 0, "F")
q("Q4", "红外驱动 AO3400", 28.3, 33.0, 180)
r("R6", "33Ω 红外限流", 28.1, 35.9, 0, R08)
r("R8", "100k 红外下拉", 28.1, 30.6)
P(HDR, "PinHeader_1x04_P2.54mm_Vertical", "J8", "EP2 焊孔 −/+/T/R", 29.5, 38.4, 90, "F")
c("C29", "10µF EP2", 32.4, 36.3, 0, C08)
c("C30", "100nF EP2", 35.2, 36.3)
long_pads(P("Package_LGA", "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "U2", "陀螺仪 LSM6DS3TR-C", 33.2, 32.9, 90, "F"))
c("C12", "100nF 陀螺仪", 35.74, 34.1, 90)
c("C13", "100nF 陀螺仪", 35.74, 31.9, 90)
r("R9", "4.7k SCL", 30.7, 29.05)
r("R10", "4.7k SDA", 30.7, 30.1)
# ---- the status LEDs
P("LED_SMD", "LED_0805_2012Metric", "D7", "状态灯 红", 37.97, 31.6, 0, "F")
r("R40", "1k 红灯", 38.05, 33.1)
P("LED_SMD", "LED_0805_2012Metric", "D9", "状态灯 绿", 37.97, 34.7, 0, "F")
r("R41", "220Ω 绿灯", 38.05, 36.2)

# ================================ BOTTOM: three parts, soldered by hand =================================================
c("C21", "10µF 模组 3.3V", 16.6, 34.7, 0, C08, B)
c("C22", "100nF 模组 3.3V", 16.6, 37.0, 0, C08, B)
# the V2 breakout's C1 (TA6R3M220AR18, C49332975, 7343, 1.9 high), left out of V4 by mistake and put back by the user,
# 2026-12-16: the servo's 5 V reservoir, right behind its plug
P("Capacitor_Tantalum_SMD", "CP_EIA-7343-31_Kemet-D", "C28", "220µF 舵机储能 C49332975", 37.15, 12.5, 270, B)

HAND = ("U1", "U2", "U3", "U4", "U5", "Q1", "L1", "F1", "J1", "J3", "J4", "J6", "J7", "P2", "J8", "D6", "W1", "W2", "C21", "C22", "C28")
THT = ("W1", "W2", "J8", "D6", "J1", "J3", "J4", "J6", "J7", "P2", "U5")
PLUGS = ("J1", "P2", "J3", "J4", "J6", "J7")      # a plug's courtyard passes the edge its mouth is on
PADS_ONLY = ("J8",)                               # solder holes: their pads, not the pin header's courtyard
# courtyards that may touch: the motor's 100 nF sits right across its plug's two legs (same nets); C16's corner is
# 0.05 inside the plug's courtyard, 3 mm from its nearest leg
TOUCH = set()
METAL = ()                              # side by side at the rear, 0.5 between their pads: judged by their
                                                  # pads' extent (J1's mouth end as its courtyard), not the courtyards
EPAD = (MX - 0.5, MY - 1.3, MX + 3.5, MY + 2.7)   # the module's ground pad: its vias come out underneath


def fp(ref):
    return pcbgen.board.FindFootprintByReference(ref)


def move(ref, x, y, rot=None):
    m = fp(ref)
    m.SetPosition(pcbgen.pt(x, y))
    if rot is not None:
        m.SetOrientationDegrees(rot)


def pad_boxes(m, only_th=False, grow=0.2):
    out = []
    for p in m.Pads():
        if only_th and p.GetAttribute() not in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            continue
        b = p.GetBoundingBox()
        out.append(tuple(pcbnew.ToMM(v) + s * grow for v, s in
                         ((b.GetLeft(), -1), (b.GetTop(), -1), (b.GetRight(), 1), (b.GetBottom(), 1))))
    return out




def boxes():
    """{name: (side, box, kind)}: courtyards; a through-hole part's pads on the other side too."""
    out = {}
    for m in pcbgen.board.GetFootprints():
        ref = m.GetReference()
        if ref in ("MH1", "MH2"):
            continue
        side = "B" if m.IsFlipped() else "F"
        if ref in PADS_ONLY:
            for k, bx in enumerate(pad_boxes(m)):
                out["%s.t%d" % (ref, k)] = ("F", bx)
        else:
            cy = m.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd).BBox()
            box = [pcbnew.ToMM(v) for v in (cy.GetLeft(), cy.GetTop(), cy.GetRight(), cy.GetBottom())]
            if ref in METAL:
                pb = pad_boxes(m)
                box[0], box[2] = min(b_[0] for b_ in pb), max(b_[2] for b_ in pb)
            out[ref] = (side, tuple(box))
        if ref in THT:
            for k, bx in enumerate(pad_boxes(m, only_th=True)):
                out["%s.b%d" % (ref, k)] = ("B", bx)
    out["U1.epad"] = ("B", EPAD)
    return out


def hit(a, b):
    return a[0] < b[2] - 0.01 and b[0] < a[2] - 0.01 and a[1] < b[3] - 0.01 and b[1] < a[3] - 0.01


def near(box, xy, rad):
    dx = max(box[0] - xy[0], 0, xy[0] - box[2])
    dy = max(box[1] - xy[1], 0, xy[1] - box[3])
    return math.hypot(dx, dy) < rad - 0.01


# courtyards (KiCad's margins, not copper) 0.07 into each other, to leave room for R4's via beside C7: pads 0.4 apart or more
TOUCH = {*TOUCH, ("C7", "L1"), ("C8", "Q3"), ("Q2", "R2"), ("Q2", "R4"), ("Q3", "R7")}


def check():
    bb = boxes()
    bad = []
    refs = sorted(bb)
    for i, a in enumerate(refs):
        sa, A = bb[a]
        for b in refs[i + 1:]:
            sb, Bx = bb[b]
            if sa == sb and hit(A, Bx) and a.split(".")[0] != b.split(".")[0] and (a, b) not in TOUCH:
                bad.append("%s over %s (%s)" % (a, b, sa))
        if a == "U1.epad":
            continue
        for k, (xy, rad) in KEEP.items():
            if near(A, xy, KEEP_B if sa == "B" else rad):
                bad.append("%s in %s's room (%s)" % (a, k, sa))
        if a.split(".")[0] not in PLUGS and (
                A[0] < EDGE - 0.01 or A[1] < EDGE - 0.01 or A[2] > W - EDGE + 0.01 or A[3] > H - EDGE + 0.01):
            bad.append("%s off the board: %s" % (a, [round(v, 2) for v in A]))
    for ref in PLUGS:
        print("  %-4s x %.2f..%.2f  y %.2f..%.2f" % (ref, bb[ref][1][0], bb[ref][1][2], bb[ref][1][1], bb[ref][1][3]))
    for line in bad:
        print("  BAD:", line)
    n = {s: len([1 for k, v in bb.items() if v[0] == s and "." not in k]) for s in "FB"}
    print("board %.0f x %.0f; %d parts on the top, %d underneath; %d overlaps or misfits" % (W, H, n["F"], n["B"], len(bad)))
    return not bad


def drawing(side):
    """A labelled plan of one side as SVG (seen from above for the top; the bottom as you see it turned over
    left to right)."""
    S = 22.0
    bb = boxes()
    flip = side == "B"

    def X(x):
        return ((W - x) if flip else x) * S + 20

    def Y(y):
        return y * S + 40

    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" font-family="sans-serif">' % (W * S + 40, H * S + 70),
         '<rect width="100%" height="100%" fill="#fff"/>',
         '<text x="20" y="24" font-size="16">%s　↑ 车头　%s</text>' % (
             "正面（蓝 = 嘉立创贴，橙 = 你自己焊）" if not flip else "底面（三颗电容，自己焊；翻过来看，左右对调）", "左边 ← → 右边" if not flip else "右边 ← → 左边"),
         '<rect x="20" y="40" width="%d" height="%d" rx="%d" fill="#e9f3e6" stroke="#333" stroke-width="2"/>' % (W * S, H * S, CORNER * S)]
    for name, (xy, rad) in KEEP.items():
        rr = KEEP_B if flip else rad
        o.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#fff3c4" stroke="#c9a400" stroke-dasharray="4 3"/>' % (X(xy[0]), Y(xy[1]), rr * S))
        o.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#fff" stroke="#333"/>' % (X(xy[0]), Y(xy[1]), (1.2 if name == "MH1" else 1.8) * S))
        o.append('<text x="%.1f" y="%.1f" font-size="9" text-anchor="middle">%s</text>' % (
            X(xy[0]), Y(xy[1]) + 3, "M2" if name == "MH1" else "定位柱"))
    if flip:
        x0, y0, x1, y1 = bb["U1"][1]
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" stroke="#999" stroke-dasharray="6 4"/>' % (
            X(x1), Y(y0), (x1 - x0) * S, (y1 - y0) * S))
        o.append('<text x="%.1f" y="%.1f" font-size="10" fill="#888">（正面的模组在这一块上面）</text>' % (X(x1) + 4, Y(y1) - 4))
    for k in sorted(bb):
        s, (x0, y0, x1, y1) = bb[k]
        if s != side:
            continue
        ref = k.split(".")[0]
        hole = "." in k
        xa, xb = sorted((X(x0), X(x1)))
        col = "#bbb" if hole else "#ffd9a8" if ref in HAND else "#d8ecff"
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="#445" stroke-width="1"/>' % (
            xa, Y(y0), xb - xa, (y1 - y0) * S, col))
        if hole:
            continue
        big = (xb - xa) > 80 and (y1 - y0) * S > 60
        cx, cy = (xa + xb) / 2, Y((y0 + y1) / 2)
        o.append('<text x="%.1f" y="%.1f" font-size="%d" font-weight="bold" text-anchor="middle">%s</text>' % (
            cx, cy - (4 if big else -3), 12 if big else 9, ref))
        if big:
            what = NOTE.get(ref, "")
            o.append('<text x="%.1f" y="%.1f" font-size="10" text-anchor="middle">%s</text>' % (cx, cy + 11, what))
    o.append("</svg>")
    return "\n".join(o)


def page():
    rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
        ref, NOTE[ref], "底面" if fp(ref).IsFlipped() else "正面", "你" if ref in HAND else "嘉立创") for ref in sorted(NOTE, key=lambda s: (s.rstrip("0123456789"), int("".join(ch for ch in s if ch.isdigit()) or 0))))
    html = ("<!doctype html><meta charset='utf-8'><title>X2201 主板 V4 摆位</title>"
            "<body style='font-family:sans-serif;max-width:1900px;margin:16px'>"
            "<h2>X2201 主板 V4 摆位（第五稿：USB 换成 Micro-USB 放车头，只摆位，没有布线）</h2>"
            "<p>40 × 40 mm，4 层。蓝色是嘉立创贴的（全部基础库），橙色是你自己焊的，灰色是正面直插件在底面露出的焊脚，黄色虚线圈是螺丝和定位柱周围不能放件的范围。</p>"
            "<div style='display:flex;gap:12px;flex-wrap:wrap'>%s%s</div>"
            "<h3>零件清单</h3><table border='1' cellspacing='0' cellpadding='4' style='border-collapse:collapse;font-size:13px'>"
            "<tr><th>位号</th><th>是什么</th><th>哪一面</th><th>谁焊</th></tr>%s</table></body>" % (drawing("F"), drawing("B"), rows))
    open(os.path.join(HERE, "placement.html"), "w").write(html)
    for s in "FB":
        open(os.path.join(HERE, "placement_%s.svg" % ("top" if s == "F" else "bottom")), "w").write(drawing(s))
    print("drew placement.html")


# ==== THE NETS (2026-12-15, after the user's 「位置定了」) ===============================================================
# V2's circuit (../core/gen_pcb.py), with: a three-wire servo (PWM, as V1); no lights; no ESC lines; an RGB status
# LED (WS2812B-2020, as the V3 core). The S3's pins are NOT V1's nor V2's: each function is on the module pin nearest
# where it goes (the firmware gets a pin table for this board, README.md).
# ESP32-S3-WROOM-1U (datasheet v1.8, table 3-1): 1 GND, 2 3V3, 3 EN, 4-7 IO4-IO7, 8 IO15, 9 IO16, 10 IO17, 11 IO18,
# 12 IO8, 13 IO19 (USB D-), 14 IO20 (USB D+), 15 IO3, 16 IO46, 17 IO9, 18 IO10, 19 IO11, 20 IO12, 21 IO13, 22 IO14,
# 23 IO21, 24 IO47, 25 IO48, 26 IO45, 27 IO0, 28-30 IO35-37 (not on the N16R8: its PSRAM), 31 IO38, 32 IO39, 33 IO40,
# 34 IO41, 35 IO42, 36 RXD0 (IO44), 37 TXD0 (IO43), 38 IO2, 39 IO1, 40 GND, 41 GND (the pad underneath).
GPIO = {  # module pin: (GPIO, net)
    4: (4, "IR"), 5: (5, "SDA"), 6: (6, "SCL"), 7: (7, "LED_R"), 8: (15, "LED_G"),
    13: (19, "USB_DM"), 14: (20, "USB_DP"), 17: (9, "VBAT_ADC"),                      # ADC1: IO1-IO10 only
    18: (10, "BTN_SENSE"), 21: (13, "M_FWD"), 22: (14, "M_REV"), 27: (0, "BOOT"),
    9: (16, "MSP_TX"), 10: (17, "VTX_EN"), 11: (18, "MSP_RX"), 12: (8, "SERVO"),
    37: (43, "HOLD"),                                                                 # TX, as V1 and V2
    38: (2, "CRSF_RX"), 39: (1, "CRSF_TX")}
NET = {
    "U1": {"1": "GND", "2": "3V3", "3": "EN", "40": "GND", "41": "GND", **{str(k): v[1] for k, v in GPIO.items()}},
    "SW1": {"1": "BOOT", "2": "GND"},
    # LSM6DS3TR-C (the LSM6DSV16X's pinout), turned so SDA / SCL / CS face the module: 1 SA0 (low: 0x6A), 2, 3 ground, 4 INT1 and 9 INT2
    # left open (the firmware polls it: PIN_IMU_INT is never read), 5 VDDIO, 6, 7 GND, 8 VDD, 12 CS (high: I2C)
    "U2": {"1": "GND", "2": "GND", "3": "GND", "5": "3V3", "6": "GND", "7": "GND", "8": "3V3", "12": "3V3",
           "13": "SCL", "14": "SDA"},
    "C12": {"1": "3V3", "2": "GND"}, "C13": {"1": "GND", "2": "3V3"},
    "R9": {"1": "3V3", "2": "SCL"}, "R10": {"1": "SDA", "2": "3V3"},
    # the LEDs: 3.3 V pin - resistor - LED - ground, lit when high
    "D7": {"1": "GND", "2": "LED_RA"}, "R40": {"1": "LED_R", "2": "LED_RA"},
    "D9": {"1": "GND", "2": "LED_GA"}, "R41": {"1": "LED_G", "2": "LED_GA"},
    "W1": {"1": "VBAT"}, "W2": {"1": "BAT_N"},
    # the reverse guard, low side: drains to the battery's minus, sources to ground, the gate to the battery's plus
    "Q1": {"1": "GND", "2": "GND", "3": "GND", "4": "Q1G", "5": "BAT_N", "6": "BAT_N", "7": "BAT_N", "8": "BAT_N"},
    "R1": {"1": "VBAT", "2": "Q1G"},
    "J7": {"1": "MOT_A", "2": "MOT_B"}, "C24": {"1": "MOT_B", "2": "MOT_A"},
    # SA8336E: 1 INA, 2 INB, 3 GND, 4 VM, 5 / 6 OUTB, 7 / 8 OUTA, the pad GND. OUTB is on the side of the plug's pin 1:
    # B is "forward", so M_FWD still makes pin 1 the plus, as V1 and V2
    "U5": {"1": "M_REV", "2": "M_FWD", "3": "GND", "4": "VBAT", "5": "MOT_A", "6": "MOT_A", "7": "MOT_B", "8": "MOT_B", "9": "GND"},
    "C15": {"1": "VBAT", "2": "GND"}, "C16": {"1": "VBAT", "2": "GND"},
    "J4": {"1": "5V", "2": "GND"}, "C32": {"1": "5V", "2": "GND"},
    # the power button (V2's): the button between J6's two pins, fed from the battery through R33
    "J6": {"1": "BTN", "2": "BTN_A"}, "R33": {"1": "VBAT", "2": "BTN_A"},
    "Q6": {"1": "BTN", "2": "GND", "3": "BTN_SENSE"}, "R28": {"1": "GND", "2": "BTN"},
    "D4": {"1": "EN_SW", "2": "BTN"}, "D5": {"1": "EN_HOLD", "2": "HOLD"}, "D8": {"1": "VBAT", "2": "EN_SW"},
    "R34": {"1": "EN_SW", "2": "EN_HOLD"}, "R16": {"1": "GND", "2": "EN_SW"}, "C20": {"1": "EN_SW", "2": "GND"},
    "R14": {"1": "VBAT", "2": "VBAT_ADC"}, "R15": {"1": "VBAT_ADC", "2": "GND"}, "C11": {"1": "VBAT_ADC", "2": "GND"},
    "P2": {"1": "SERVO", "2": "5V", "3": "GND"}, "C10": {"1": "5V", "2": "GND"}, "C2": {"1": "GND", "2": "5V"}, "C28": {"1": "5V", "2": "GND"},
    # the VTX's plug as V1: battery (switched), ground, the VTX's RX, the VTX's TX
    "J3": {"1": "VTX", "2": "GND", "3": "VTX_RX_P", "4": "VTX_TX_P"},
    "R38": {"1": "MSP_RX", "2": "VTX_TX_P"}, "R39": {"1": "MSP_TX", "2": "VTX_RX_P"},
    "F1": {"1": "VTX_F", "2": "VBAT"}, "Q2": {"1": "Q2G", "2": "VTX_F", "3": "VTX"}, "Q3": {"1": "Q3G", "2": "GND", "3": "Q2G"},
    "R2": {"1": "VTX_F", "2": "Q2G"}, "R4": {"1": "Q3G", "2": "VTX_EN"}, "R7": {"1": "GND", "2": "Q3G"},
    "C7": {"1": "VTX", "2": "GND"}, "C8": {"1": "VTX", "2": "GND"},
    # LMR51430: 1 GND, 2 SW, 3 VIN, 4 FB, 5 EN, 6 CB; 5.0 V = 0.6 V x (1 + 22k / 3k)
    "U4": {"1": "GND", "2": "SW", "3": "VBAT", "4": "FB", "5": "EN_SW", "6": "CB"},
    "C1": {"1": "GND", "2": "VBAT"}, "C27": {"1": "GND", "2": "VBAT"}, "C5": {"1": "CB", "2": "SW"},
    "R5": {"1": "GND", "2": "FB"}, "R3": {"1": "FB", "2": "5V"}, "L1": {"1": "SW", "2": "5V"},
    "C3": {"1": "5V", "2": "GND"}, "C4": {"1": "5V", "2": "GND"},
    # AP2112K-3.3 from the board's 5 V or the USB's, a diode each
    "U3": {"1": "VLDO", "2": "GND", "3": "VLDO", "5": "3V3"}, "C25": {"1": "GND", "2": "VLDO"}, "C26": {"1": "GND", "2": "3V3"},
    "D1": {"1": "VLDO", "2": "VBUS"}, "D2": {"1": "VLDO", "2": "5V"},
    "R30": {"1": "EN", "2": "3V3"}, "C23": {"1": "GND", "2": "EN"},
    "C21": {"1": "GND", "2": "3V3"}, "C22": {"1": "GND", "2": "3V3"},
    "J1": {"1": "VBUS", "2": "USB_DM", "3": "USB_DP", "5": "GND", "SH": "GND"},       # Micro-B; 4 (ID) open
    # the EP2's holes, as V1's J8: GND, 5 V, the EP2's TX, the EP2's RX
    "J8": {"1": "GND", "2": "5V", "3": "CRSF_RX", "4": "CRSF_TX"}, "C29": {"1": "GND", "2": "5V"}, "C30": {"1": "5V", "2": "GND"},
    # the IR LED: 5 V - R6 - LED - Q4
    "D6": {"1": "IR_K", "2": "IR_A"}, "R6": {"1": "5V", "2": "IR_A"}, "Q4": {"1": "IR", "2": "GND", "3": "IR_K"},
    "R8": {"1": "IR", "2": "GND"},
}


def wire():
    for ref, pads in NET.items():
        m = fp(ref)
        seen = set()
        for p in m.Pads():
            if p.GetNumber() in pads:
                p.SetNet(pcbgen.net(pads[p.GetNumber()]))
                seen.add(p.GetNumber())
        assert seen == set(pads), (ref, set(pads) - seen)
    for m in pcbgen.board.GetFootprints():        # every fitted part is in NET
        assert m.GetReference() in NET or m.GetReference() in ("MH1", "MH2"), m.GetReference()
    # the EP2's holes are soldered by hand: thermal spokes into the planes, not solid copper
    for p in fp("J8").Pads():
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)


# ==== THE ROUTING ======================================================================================================
# Four layers:
#   F.Cu   every part but two; the battery's minus to the reverse guard and its sources' ground (pours), the motor
#          driver's supply (a pour) and its two outputs, the buck's loop; a ground pour over the rest
#   In1    ground, solid
#   In2    three planes: VBAT (from the battery's + hole back to the motor driver, across to the buck and down to the
#          VTX's fuse), 5 V (the right side and the rear right), 3.3 V (the module, the gyro, the driver's logic pins)
#   B.Cu   signals, the fan's and the status LED's 5 V; the module's two capacitors; a ground pour
# As the V3 expansion board (whose routines these are): (1) PRE, the copper laid by hand; (2) a via beside every
# ground / 5 V / VBAT / 3.3 V pad into its plane (plane_plan); (3) Freerouting on F and B for the rest, 1 and 2
# protected; (4) the pours, stitching vias, stubs pruned. THE ROUTING IS KEPT in x2201-mainboard-v4.ses and read
# back; REROUTE=1 routes again (after any change to the placement, the nets or PRE). PLACE=1: placement only.
# Rules: JLCPCB 4-layer, tracks 0.2 and up, 0.2 apart, vias 0.5 / 0.3 (0.6 / 0.3 laid by hand), copper 0.3 from the edge.
CLEAR = 0.15                   # the gyro's pads are 0.15 apart; JLC's 4-layer limit is 0.09
POUR_CLEAR = 0.25
CLASSES = [("PWR", 0.5, 0.2, ["VBAT", "BAT_N", "MOT_A", "MOT_B", "5V", "SW", "VTX", "VTX_F"]),
           ("LOGIC_PWR", 0.3, CLEAR, ["3V3", "VLDO", "VBUS", "IR_A", "IR_K"])]
P_VBAT = [(0.4, 0.4), (26.3, 0.4), (26.3, 9.9), (30.3, 9.9), (30.3, 11.25), (34.2, 11.25), (34.2, 13.1), (30.3, 13.1),
          (30.3, 27.9), (25.8, 27.9), (25.8, 16.9), (0.4, 16.9)]
P_5V = [(26.5, 0.4), (39.6, 0.4), (39.6, 39.6), (25.9, 39.6), (25.9, 35.6), (35.9, 35.6), (35.9, 33.6), (37.1, 33.6), (37.1, 27.9), (30.5, 27.9),
        (30.5, 13.3), (34.4, 13.3), (34.4, 11.05), (30.5, 11.05), (30.5, 5.0), (26.5, 5.0)]
P_3V3 = [(0.4, 17.1), (25.6, 17.1), (25.6, 28.1), (36.9, 28.1), (36.9, 33.4), (35.7, 33.4), (35.7, 35.4), (25.7, 35.4), (25.7, 39.6), (0.4, 39.6)]
PLANES = {"VBAT": (P_VBAT,), "5V": (P_5V,), "3V3": (P_3V3,)}
VIA_KEEP = ()
SES = os.path.join(HERE, "x2201-mainboard-v4.ses")
FR = os.path.join(os.path.dirname(HERE), "tools", "freerouting-1.9.0.jar")
LAYER = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "2": pcbnew.In2_Cu}


def pp(ref, n):
    return pcbgen.pad(fp(ref), n)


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
        return all(math.hypot(x - hx, y - hy) > 3.25 for hx, hy in (M2_HOLE, POST_HOLE)) and not any(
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


LAID = set()
VR = pcbgen.VIA_D / 2
# no via here: In2's VBAT strip down the left row of the core's pins (it reaches the core's VBAT pin) is narrow; a
# via in it would cut the pin off the plane
NO_VIA = []


def lay(r_):
    for l_, pts in r_.get("runs", []):
        pcbgen.track(pts, r_["net"], r_["w"], LAYER[l_])
    for v in r_.get("v5", []):
        via5(v[0], v[1], r_["net"])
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
        if net_ != net or not smd or ref in skip or (ref == "U1" and num in ("41", "")):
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
    # Freerouting warns once per non-ASCII character (the parts' Chinese notes) and its window waits on that list:
    # the notes are not needed for routing, so they go to it as "?"
    open(dsn, "w").write("\n".join(lines).encode("ascii", "replace").decode("ascii"))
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



def in_plane(net, x, y, m=0.45):
    if net not in PLANES:
        return True
    return any(all(_inside(pts, x + dx, y + dy) for dx in (-m, 0, m) for dy in (-m, 0, m)) for pts in PLANES[net])


_in_plane = in_plane


def in_plane(net, x, y, m=0.45):      # and never in another net's pour on the top (no tracks across those)
    if any(n_ != net and _inside(pts, x + dx, y + dy) for n_, pts, _ in TOP_POURS for dx in (-m, 0, m) for dy in (-m, 0, m)):
        return False
    return _in_plane(net, x, y, m)


def via5(x, y, name):
    """A 0.5 / 0.3 via, where the 0.6 one does not fit."""
    v = pcbnew.PCB_VIA(pcbgen.board)
    v.SetPosition(pcbgen.pt(x, y))
    v.SetDrill(pcbgen.mm(0.3))
    v.SetWidth(pcbgen.mm(0.5))
    v.SetNet(pcbgen.net(name))
    pcbgen.board.Add(v)
    LAID.add((round(x, 3), round(y, 3)))


# ---- the pours on the top ---------------------------------------------------------------------------------------------
# the battery's minus: its hole and the reverse guard's four drains
BAT_N_PTS = [(8.1, 0.4), (11.35, 0.4), (11.35, 8.95), (8.1, 8.95)]
# the guard's three sources into ground: under its body and down the strip between it and the motor's plug
SRC_PTS = [(12.05, 5.4), (15.6, 5.4), (15.6, 3.5), (16.95, 3.5), (16.95, 9.95), (16.5, 9.95), (16.5, 10.75), (15.5, 10.75),
           (15.5, 9.0), (12.05, 9.0)]
# the motor: the driver's two output pairs to the plug's two pins, the 100 nF across them
MA_PTS = [(21.1, 6.0), (23.4, 6.0), (23.4, 10.6), (21.9, 12.3), (19.85, 12.3), (19.85, 10.25), (21.1, 10.0)]
MB_PTS = [(18.4, 6.0), (20.9, 6.0), (20.9, 9.8), (19.35, 10.15), (19.35, 12.3), (17.3, 12.3), (17.3, 8.0)]
# its supply: the 22 uF's and the 100 nF's battery pads, and VM (4)
VM_PTS = [(21.1, 15.9), (23.3, 15.9), (23.3, 14.15), (25.55, 14.15), (25.55, 16.75), (24.1, 16.75), (24.1, 17.2), (21.1, 17.2)]
# the buck's output: the inductor's end and the two 22 uF
OUT_PTS = [(28.7, 17.0), (33.1, 17.0), (33.1, 20.6), (31.0, 20.6), (31.0, 19.8), (28.7, 19.8)]
TOP_POURS = (("BAT_N", BAT_N_PTS, POUR_CLEAR), ("GND", SRC_PTS, POUR_CLEAR), ("VBAT", VM_PTS, 0.2), ("5V", OUT_PTS, POUR_CLEAR),
             ("MOT_A", MA_PTS, 0.2), ("MOT_B", MB_PTS, 0.2))


def pre():
    """The copper laid by hand. Called after wire(): pad positions are read off the board. "v5": 0.5 vias."""
    u = lambda n: pp("U5", n)
    vin, cgnd = pp("C1", 2), pp("C1", 1)
    return [
        # the driver's ground pin into its own pad; its supply's vias from In2
        {"net": "GND", "w": 0.5, "runs": [("F", [u(3), (20.23, 14.4)])]},
        {"net": "VBAT", "w": 0.5, "vias": [(23.7, 16.2), (24.45, 16.2), (25.2, 16.2), (23.7, 16.9)]},
        # the guard's sources into In1: under its body and down the strip beside it; its gate between the two pours, to R1
        {"net": "GND", "w": 0.5, "vias": [(12.7, y) for y in (5.9, 6.8, 7.7, 8.6)] + [(16.15, y) for y in (4.3, 5.3, 6.3, 7.3, 8.3, 9.3)]},
        {"net": "Q1G", "w": 0.25, "runs": [("F", [pp("Q1", 4), (11.7, 4.70), (11.7, 10.7), (12.1, 11.09), pp("R1", 2)])]},
        # the fan's 100 nF and the button's pull-down share a ground via
        {"net": "GND", "w": 0.25, "runs": [("F", [pp("C32", 2), (9.36, 9.36), pp("R28", 1)])], "vias": [(9.36, 9.36)]},
        # the buck: its input capacitors straight into VIN (3) and GND (1), each with its vias into In2 / In1; the switching
        # node under its own body to the bootstrap capacitor and the inductor; feedback along its front
        {"net": "VBAT", "w": 0.5, "runs": [("F", [vin, pp("U4", 3)]), ("F", [pp("C27", 2), vin])], "v5": [(30.74, 11.78), (30.74, 12.36)]},
        {"net": "VBAT", "w": 0.4, "runs": [("F", [(33.1, 11.7), (33.1, 12.3)])], "v5": [(33.1, 11.7)]},
        {"net": "GND", "w": 0.5, "runs": [("F", [cgnd, pp("U4", 1)]), ("F", [pp("C27", 1), cgnd]), ("F", [(30.74, 13.86), (30.74, 14.6)])],
         "v5": [(30.74, 13.86), (30.74, 14.6)]},
        {"net": "SW", "w": 0.5, "runs": [("F", [pp("U4", 2), (28.4, 12.9), (28.4, 14.55), (27.9, 15.05), pp("C5", 2)])]},
        {"net": "SW", "w": 0.6, "runs": [("F", [(27.5, 15.4), (26.1, 17.45), (26.1, 18.0)])]},
        {"net": "CB", "w": 0.25, "runs": [("F", [pp("U4", 6), (26.52, 14.6), pp("C5", 1)])]},
        {"net": "FB", "w": 0.2, "runs": [("F", [pp("U4", 4), (27.26, 11.5), (27.4, 11.35), (29.4, 11.35), pp("R3", 1)]),
                                         ("F", [(27.26, 11.5), (27.1, 10.9), pp("R5", 2)])]},
        {"net": "EN_SW", "w": 0.2, "runs": [("F", [pp("U4", 5), (26.6, 13.0), (26.15, 13.35)])], "v5": [(26.15, 13.35)]},
        # the buck's output into In2's 5 V
        {"net": "5V", "w": 0.5, "v5": [(31.19, 17.3), (31.19, 18.5), (31.19, 19.7), (32.85, 17.35), (32.85, 18.8), (32.85, 20.25)]},
        # 5 V underneath to the fan (front left), from the feedback resistor's via in In2's 5 V, past the post
        {"net": "5V", "w": 0.3, "runs": [("F", [pp("R3", 2), (32.0, 10.6)]), ("F", [(7.6, 10.55), pp("C32", 1)])],
         "vias": [(32.0, 10.6), (7.6, 10.55)]},
        {"net": "5V", "w": 0.4, "runs": [("B", [(32.0, 10.6), (31.85, 10.75), (7.8, 10.75), (7.6, 10.55), (7.6, 4.6), (6.75, 3.75), pp("J4", 1)])]},
        # the servo's reservoir underneath: both ends into the planes, three vias each
        {"net": "5V", "w": 0.6, "runs": [("B", [pp("C28", 1), (x, 7.8)]) for x in (36.6, 37.4, 38.2)], "vias": [(x, 7.8) for x in (36.6, 37.4, 38.2)]},
        {"net": "GND", "w": 0.6, "runs": [("B", [pp("C28", 2), xy]) for xy in ((37.95, 17.1), (38.65, 17.1))],
         "vias": [(37.95, 17.1), (38.65, 17.1)]},
        # the VTX switch's gate to its driver: round the right of the reservoir's ground end
        {"net": "Q2G", "w": 0.2, "runs": [("F", [pp("Q2", 1), (36.76, 12.9)]), ("B", [(36.76, 12.9), (39.0, 12.9), (39.3, 13.2), (39.3, 17.65)]),
                                          ("F", [(39.3, 17.65), (39.1, 17.85), pp("Q3", 3)])], "v5": [(36.76, 12.9), (39.3, 17.65)]},
        # USB's 5 V out under the shell; the regulator's two input pins and its capacitor; the 5 V diode's supply end
        {"net": "VBUS", "w": 0.3, "runs": [("F", [pp("J1", 1), (30.25, 2.8)])], "v5": [(30.25, 2.8)]},
        {"net": "VLDO", "w": 0.3, "runs": [("F", [pp("U3", 1), (22.0, 18.75), (22.0, 20.65), pp("U3", 3)]), ("F", [(22.0, 20.65), pp("C25", 2)])]},
        {"net": "5V", "w": 0.4, "runs": [("F", [pp("D2", 2), (29.35, 25.7), (31.1, 25.7)])], "vias": [(31.1, 25.7)]},
        # the VTX's supply underneath: from the fuse to its switch (Q2), and from the switch to its capacitors and plug
        {"net": "VTX_F", "w": 0.5, "runs": [("F", [pp("F1", 1), (26.9, 23.95)]), ("F", [(34.5, 14.1), pp("R2", 1)]),
                                            ("B", [(26.9, 23.95), (29.9, 20.95), (29.9, 16.9), (30.6, 16.2), (33.0, 13.8), (34.1, 13.8), (34.5, 14.1)])],
         "vias": [(26.9, 23.95), (34.5, 14.1)]},
        {"net": "VTX_F", "w": 0.3, "runs": [("F", [pp("R2", 1), (35.65, 14.11), (36.02, 14.48), (36.02, 15.3), pp("Q2", 2)])]},
        {"net": "VTX_EN", "w": 0.2, "runs": [("F", [(34.69, 14.9), pp("R4", 2)])], "v5": [(34.69, 14.9)]},
        {"net": "VTX", "w": 0.5, "runs": [("F", [pp("Q2", 3), (38.64, 13.6)]), ("F", [pp("C7", 1), (33.6, 14.55)]), ("F", [pp("C8", 1), (35.3, 20.9)]),
                                          ("B", [(38.64, 13.6), (35.6, 13.6), (35.4, 13.8), (35.4, 21.05), (36.8, 22.45), (36.8, 28.2), (36.45, 28.55), pp("J3", 1)]),
                                          ("B", [(33.6, 14.55), (33.6, 15.6), (33.95, 15.95), (35.4, 15.95)])],
         "vias": [(38.64, 13.6), (33.6, 14.55), (35.3, 20.9)]},
        # the module's 3.3 V: a via beside its pin into In2 and to its two capacitors underneath
        {"net": "3V3", "w": 0.4, "runs": [("F", [pp("U1", 2), (17.95, 37.0), (17.5, 36.55), (17.5, 35.85)])], "vias": [(17.5, 35.85)]},
        {"net": "3V3", "w": 0.5, "runs": [("B", [pp("C21", 2), pp("C22", 2)])]},
        # the gyro: VDDIO (5) to C12, VDD (8) to C13, its grounds out either side, CS (12) high
        {"net": "3V3", "w": 0.2, "runs": [("F", [pp("U2", 5), (35.15, 33.4), (35.15, 34.3), pp("C12", 1)]), ("F", [(35.15, 34.3), (35.1, 34.95)]),
                                          ("F", [pp("U2", 8), pp("C13", 2)]), ("F", [(34.9, 31.42), (34.9, 30.7)]),
                                          ("F", [pp("U2", 12), (31.35, 32.4), (30.95, 32.0)])],
         "v5": [(35.1, 34.95), (34.9, 30.7), (30.95, 32.0)]},
        {"net": "GND", "w": 0.2, "runs": [("F", [pp("U2", 7), pp("C13", 1)]), ("F", [pp("U2", 6), (36.3, 32.9)]),
                                          ("F", [pp("C13", 1), pp("C12", 2)]), ("F", [pp("U2", 3), pp("U2", 1), (32.45, 35.05), (32.2, 35.3)])],
         "v5": [(36.3, 32.9), (32.2, 35.3)]},
    ]


def link(name, a, b, w=0.2, cl=0.2, g=0.05, via_d=0.5, via_cost=40, costs=(1, 1, 3)):
    """One connection the router gives up on, after it: the cheapest free way from a to b over the top and the bottom,
    with vias, on a `g` grid, `cl` clear of every other net's copper and of the holes and keep-outs. a, b: points on
    this net's own copper, (x, y, layer 0 top / 1 bottom)."""
    import heapq
    nx, ny = int(round(W / g)) + 1, int(round(H / g)) + 1
    LS, COST = (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu), costs        # In2 for a short hop only
    bad = [bytearray(nx * ny) for _ in LS]             # a track's middle may not be here
    badv = bytearray(nx * ny)                                  # nor a via's
    T = pcbnew.ToMM

    def disc(m, cx, cy, r_):
        for j in range(max(0, int((cy - r_) / g)), min(ny, int((cy + r_) / g) + 2)):
            q = r_ * r_ - (j * g - cy) ** 2
            if q > 0:
                h = math.sqrt(q)
                i0, i1 = max(0, math.ceil((cx - h) / g)), min(nx - 1, int((cx + h) / g))
                if i1 >= i0:
                    m[j * nx + i0:j * nx + i1 + 1] = b"\x01" * (i1 - i0 + 1)

    def seg(m, p, q, r_):
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / (g * 1.5)))
        for k in range(n + 1):
            disc(m, p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n, r_)

    def rect(m, x0, y0, x1, y1, r_):
        for j in range(max(0, math.ceil((y0 - r_) / g)), min(ny - 1, int((y1 + r_) / g)) + 1):
            d = max(y0 - j * g, j * g - y1, 0)
            h = math.sqrt(max(0, r_ * r_ - d * d))
            i0, i1 = max(0, math.ceil((x0 - h) / g)), min(nx - 1, int((x1 + h) / g))
            if i1 >= i0:
                m[j * nx + i0:j * nx + i1 + 1] = b"\x01" * (i1 - i0 + 1)
    gt, gv = cl + w / 2, cl + via_d / 2
    for t in pcbgen.board.GetTracks():
        p, q = t.GetStart(), t.GetEnd()
        p, q = (T(p.x), T(p.y)), (T(q.x), T(q.y))
        if t.GetClass() == "PCB_VIA":
            disc(badv, *p, 0.3 + 0.25)                         # hole to hole, this net's own too
            if t.GetNetname() != name:
                r_ = T(t.GetWidth(pcbnew.F_Cu)) / 2
                for m in bad:
                    disc(m, *p, r_ + gt)
                disc(badv, *p, r_ + gv)
        elif t.GetNetname() != name:
            for k, l_ in enumerate(LS):
                if t.GetLayer() == l_:
                    seg(bad[k], p, q, T(t.GetWidth()) / 2 + gt)
                    seg(badv, p, q, T(t.GetWidth()) / 2 + gv)
    for m_ in pcbgen.board.GetFootprints():
        for p in m_.Pads():
            hole = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
            bb = p.GetBoundingBox()
            box = [T(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]
            rect(badv, *box, gv if p.GetNetname() != name else via_d / 2 + 0.05)          # no via in a pad, its own neither
            if p.GetNetname() != name:
                for k, l_ in enumerate(LS):
                    if hole or p.IsOnLayer(l_):
                        rect(bad[k], *box, gt + (0.1 if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else 0))
    for z in pcbgen.board.Zones():
        if z.GetIsRuleArea():
            bb, o = z.GetBoundingBox(), z.Outline()
            for j in range(max(0, int(T(bb.GetTop()) / g) - 6), min(ny, int(T(bb.GetBottom()) / g) + 7)):
                for i in range(max(0, int(T(bb.GetLeft()) / g) - 6), min(nx, int(T(bb.GetRight()) / g) + 7)):
                    for k, l_ in enumerate(LS):
                        if z.IsOnLayer(l_) and z.GetDoNotAllowTracks() and not bad[k][j * nx + i] and o.Contains(pcbgen.pt(i * g, j * g), -1, mm(w / 2)):
                            bad[k][j * nx + i] = 1
                    if z.GetDoNotAllowVias() and not badv[j * nx + i] and o.Contains(pcbgen.pt(i * g, j * g), -1, mm(via_d / 2)):
                        badv[j * nx + i] = 1
        elif z.IsOnLayer(pcbnew.F_Cu) and z.GetNetname() != name:      # the top's pours
            bb, o = z.GetBoundingBox(), z.Outline()
            for j in range(max(0, int(T(bb.GetTop()) / g) - 12), min(ny, int(T(bb.GetBottom()) / g) + 13)):
                for i in range(max(0, int(T(bb.GetLeft()) / g) - 12), min(nx, int(T(bb.GetRight()) / g) + 13)):
                    if not badv[j * nx + i] and o.Contains(pcbgen.pt(i * g, j * g), -1, mm(gv)):
                        badv[j * nx + i] = 1
                    if not bad[0][j * nx + i] and o.Contains(pcbgen.pt(i * g, j * g), -1, mm(gt)):
                        bad[0][j * nx + i] = 1
    s_ = (int(round(a[0] / g)), int(round(a[1] / g)), a[2])
    e_ = (int(round(b[0] / g)), int(round(b[1] / g)), b[2])
    est = lambda n: max(abs(n[0] - e_[0]), abs(n[1] - e_[1])) + 0.414 * min(abs(n[0] - e_[0]), abs(n[1] - e_[1]))
    prev, cost, todo = {s_: None}, {s_: 0}, [(est(s_), s_)]
    done = set()
    while todo:
        _, c_ = heapq.heappop(todo)
        if c_ in done:
            continue
        done.add(c_)
        if c_ == e_:
            break
        x, y, k = c_
        nxt = [((x + dx, y + dy, k), (1.4142 if dx and dy else 1) * COST[k]) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
        if not badv[y * nx + x]:
            nxt += [((x, y, o_), via_cost) for o_ in range(3) if o_ != k]
        for n_, d in nxt:
            if 0 <= n_[0] < nx and 0 <= n_[1] < ny and not bad[n_[2]][n_[1] * nx + n_[0]] and cost[c_] + d < cost.get(n_, 1e9):
                cost[n_] = cost[c_] + d
                prev[n_] = c_
                heapq.heappush(todo, (cost[n_] + est(n_), n_))
    if e_ not in done:
        xs = [(n[0] * g, n[1] * g, n[2]) for n in done]
        print("   link", name, ": no way; reached", len(xs), "cells, nearest", min(xs, key=lambda p: math.hypot(p[0] - b[0], p[1] - b[1])))
        return False
    path, c_ = [], e_
    while c_ is not None:
        path.append(c_)
        c_ = prev[c_]
    path.reverse()
    xy = lambda n: a[:2] if n is path[0] else b[:2] if n is path[-1] else (round(n[0] * g, 3), round(n[1] * g, 3))
    run, total, vias = [path[0]], 0, 0
    for k in range(1, len(path)):
        p, q = path[k - 1], path[k]
        if q[2] != p[2]:
            if len(run) and run[-1] is not p:
                run.append(p)
            if len(run) > 1:
                pcbgen.track([xy(n) for n in run], name, w, layer=LS[p[2]])
            via5(*xy(p), name)
            vias += 1
            run = [q]
        elif k + 1 == len(path):
            run.append(q)
            pcbgen.track([xy(n) for n in run], name, w, layer=LS[q[2]])
        else:
            n_ = path[k + 1]
            if (q[0] - p[0], q[1] - p[1]) != (n_[0] - q[0], n_[1] - q[1]) and n_[2] == q[2]:
                run.append(q)
    print("   link", name, "by hand: %d vias, %.1f mm of it on In2" % (vias, g * sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(path, path[1:]) if p[2] == q[2] == 2)))
    return True


def route():
    for m in pcbgen.board.GetFootprints():          # the library's silkscreen lines are 0.12; JLC prints 0.15 and up
        for g_ in m.GraphicalItems():
            if g_.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and hasattr(g_, "SetWidth") and 0 < g_.GetWidth() < mm(0.15):
                g_.SetWidth(mm(0.15))
    pcbgen.board.GetDesignSettings().m_HoleClearance = mm(0.25)
    # nothing within 0.3 of the board's edge, nor in its rounded corners; no copper round the two holes: the screw's
    # head on the top (2.4), the boss underneath (2.7); the post's tip (2.1), the post underneath (2.7)
    for box in ((0, 0, W, 0.3), (0, H - 0.3, W, H), (0, 0, 0.3, H), (W - 0.3, 0, W, H)):
        pcbgen.keepout(*box)
    for cx, cy, sx, sy in ((0, 0, 1, 1), (W, 0, -1, 1), (0, H, 1, -1), (W, H, -1, -1)):
        pcbgen.keepout(0, 0, 0, 0, pts=[(cx, cy), (cx + sx * 1.2, cy), (cx, cy + sy * 1.2)])

    def octagon(x, y, r_):
        t_ = r_ * 0.4142
        return [(x + dx, y + dy) for dx, dy in ((t_, -r_), (r_, -t_), (r_, t_), (t_, r_), (-t_, r_), (-r_, t_), (-r_, -t_), (-t_, -r_))]
    for hole, top in ((M2_HOLE, 2.4), (POST_HOLE, 2.1)):
        pcbgen.keepout(0, 0, 0, 0, pts=octagon(*hole, top))
        ko = pcbgen.keepout(0, 0, 0, 0, pts=octagon(*hole, KEEP_B))
        ls_ = pcbnew.LSET()
        ls_.AddLayer(pcbnew.B_Cu)
        ko.SetLayerSet(ls_)
    # the top's pours: no other net's tracks across them (vias and the pours themselves allowed)
    for _, pts_, _ in TOP_POURS:
        kt = pcbgen.keepout(0, 0, 0, 0, pts=pts_)
        kt.SetDoNotAllowVias(False)
        kt.SetDoNotAllowZoneFills(False)
        ls_ = pcbnew.LSET()
        ls_.AddLayer(pcbnew.F_Cu)
        kt.SetLayerSet(ls_)
    # what the user needs to see with the iron in hand
    T_, B_ = pcbnew.F_SilkS, pcbnew.B_SilkS
    for t_, x_, y_, l_, rot in (("-", 11.3, 2.0, T_, 0), ("+", 12.7, 2.0, T_, 0), ("FAN", 7.0, 4.5, T_, 90), ("KEY", 7.0, 12.8, T_, 90),
                                ("SERVO", 33.0, 4.9, T_, 90), ("VTX", 33.25, 29.5, T_, 90),
                                ("-", 11.3, 2.0, B_, 0), ("+", 12.7, 2.0, B_, 0), ("X2201 V4", 8.0, 22.5, B_, 0),
                                ("S", 33.4, 6.3, B_, 0), ("+", 33.4, 4.8, B_, 0), ("-", 33.4, 3.3, B_, 0), ("+", 34.2, 9.4, B_, 0),
                                ("+", 33.4, 28.55, B_, 0), ("-", 33.4, 27.05, B_, 0), ("RX", 33.0, 25.55, B_, 0), ("TX", 33.0, 24.05, B_, 0),
                                ("-", 29.5, 36.8, B_, 0), ("5V", 32.04, 36.8, B_, 0), ("TX", 34.58, 36.8, B_, 0), ("RX", 37.12, 36.8, B_, 0),
                                ("-", 22.25, 38.1, B_, 0), ("+", 24.79, 38.1, B_, 0)):
        pcbgen.text(t_, x_, y_, 1.0, l_, rot)
    rules()
    pcbgen.project(OUT, CLASSES, default=(0.2, CLEAR), rules={"min_copper_edge_clearance": 0.3})
    for r_ in pre():
        lay(r_)
    for p in fp("J8").Pads():                       # its ground hole, by the edge, gets one spoke only: solid instead
        if p.GetNumber() == "1":
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for net_, pts_, cl in TOP_POURS:
        zone(net_, pcbnew.F_Cu, pts_, clearance=cl, priority=2)
    plane_plan("GND", skip=("Q1",))
    plane_plan("5V", skip=("L1", "C3", "C4"))
    plane_plan("VBAT", skip=("C15", "C16", "U5"))
    plane_plan("3V3")
    zone("GND", pcbnew.In1_Cu, board_rect())
    for net_, polys in PLANES.items():
        for pts_ in polys:
            zone(net_, pcbnew.In2_Cu, pts_)
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    # the VTX switch's signal goes first, underneath: its last stretch is a narrow one between R4 and C7
    link("VTX_EN", (*pp("U1", 10), 0), (34.69, 14.9, 0), 0.2, costs=(1.5, 1, 4))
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
            if not left or left == locals().get("was"):      # the same ones again: another go will not help
                break
            was = left
    else:
        import_ses()
    if "3V3" in unrouted():                 # the regulator's output capacitor, and the EN pull-up with it, into In2
        pcbgen.track([pp("C26", 2), (24.35, 23.5)], "3V3", 0.4)
        via5(24.35, 23.5, "3V3")
        pcbgen.track([pp("R30", 2), (24.01, 22.8), pp("C26", 2)], "3V3", 0.3)
    for net_, a_, b_, w_ in (("VBUS", pp("D1", 2), (30.25, 2.8), 0.3), ("USB_DM", pp("U1", 13), pp("J1", 2), 0.2),
                             ("USB_DP", pp("U1", 14), pp("J1", 3), 0.2), ("SERVO", pp("U1", 12), pp("P2", 1), 0.2)):
        if net_ in unrouted():              # what the router left (twice the same ones): closed here
            link(net_, (*a_, 0), (*b_, 0), w_) or link(net_, (*a_, 0), (*b_, 0), 0.2, cl=0.16)
    print("tracks and vias:", before, "before the router,", len(pcbgen.board.GetTracks()), "after")
    for l_ in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone("GND", l_, board_rect())
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    stitch()
    islands()
    prune()
    tent()
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())


# ==== THE PARTS ========================================================================================================
# values as V2's BOM (../core/bom.csv). Every part JLC places is in its basic library (checked on szlcsc, 2026-12-16)
_C100N = ("C2", "C5", "C8", "C11", "C12", "C13", "C16", "C20", "C24", "C27", "C30", "C32")
VAL = {"U1": "ESP32-S3-WROOM-1U-N16R8", "U2": "LSM6DS3TR-C", "U3": "AP2112K-3.3", "U4": "LMR51430XDDCR", "U5": "SA8336E",
       "Q1": "CJQ4406A", "Q2": "AO3401", "Q3": "AO3400", "Q4": "AO3400", "Q6": "AO3400",
       "D1": "B5819W", "D2": "B5819W", "D5": "B5819W", "D4": "1N4148WS", "D8": "1N4148WS", "D6": "IR 940nm 3mm",
       "D7": "red", "D9": "green", "F1": "1.1A PTC", "L1": "4.7uH FXL0530", "SW1": "TS-1088-AR02016",
       "J1": "Micro-USB", "J3": "ZH1.5 4P THT (VTX)", "J4": "ZH1.5 2P THT (fan)", "J6": "ZH1.5 2P THT (button)",
       "J7": "PH2.0 2P THT (motor)", "P2": "ZH1.5 3P THT (servo)", "J8": "EP2 holes", "W1": "BAT+", "W2": "BAT-",
       "C1": "10uF", "C7": "10uF", "C29": "10uF", "C21": "10uF", "C22": "100nF", "C3": "22uF", "C4": "22uF", "C26": "22uF",
       "C15": "22uF 25V", "C10": "100uF", "C28": "220uF 6.3V polymer", "C23": "1uF", "C25": "1uF", **{k: "100nF" for k in _C100N},
       "R1": "10k", "R28": "10k", "R30": "10k", "R14": "100k", "R16": "100k", "R2": "100k", "R7": "100k",
       "R8": "100k", "R15": "22k", "R3": "22k", "R34": "22k", "R33": "2.2k", "R9": "4.7k", "R10": "4.7k", "R38": "4.7k",
       "R39": "4.7k", "R4": "1k", "R40": "1k", "R41": "220", "R5": "3k", "R6": "33"}
# what the user buys and solders (by reference); the module, the driver (not on LCSC) and the bare pads have no number
HAND_LCSC = {"U2": "C967633", "U3": "C51118", "U4": "C5185863", "Q1": "C7543671", "L1": "C177246", "F1": "C2803346", "J1": "C404969",
             "J3": "C2845567", "J4": "C2845565", "J6": "C2845565", "J7": "C173752", "P2": "C2845566", "D6": "C60099", "C21": "C15850",
             "C22": "C49678", "C28": "C49332975"}


def outputs():
    import csv
    for m in pcbgen.board.GetFootprints():
        if m.GetReference() not in ("MH1", "MH2"):
            m.SetValue(VAL[m.GetReference()])
    pcbgen.LCSC.update({
        ("2.2k", R04): "C25879", ("100uF", C12): "C15008", ("red", "LED_0805_2012Metric"): "C84256",
        ("green", "LED_0805_2012Metric"): "C2297", ("TS-1088-AR02016", BOOT): "C720477", ("3k", R06): "C4211"})
    save(OUT)
    pcbgen.fab(OUT, fitted="QCRDJULFSP")
    # the hand-soldered parts out of JLC's two files, into a list of their own
    d_ = os.path.dirname(OUT)
    hand = []
    rows = list(csv.reader(open(os.path.join(d_, "bom.csv"))))
    out = [rows[0]]
    for val, refs, fp_, n, lcsc in rows[1:]:
        refs = refs.split(",")
        mine = [r_ for r_ in refs if r_ in HAND]
        rest = [r_ for r_ in refs if r_ not in HAND]
        if mine:
            hand.append([val, ",".join(mine), fp_, len(mine), HAND_LCSC.get(mine[0], "")])
        if rest:
            out.append([val, ",".join(rest), fp_, len(rest), lcsc])
    csv.writer(open(os.path.join(d_, "bom.csv"), "w", newline="")).writerows(out)
    for ref in HAND:                                       # through-hole parts are not in fab()'s list; bare holes (EP2, battery): nothing to buy
        if ref not in ("J8", "W1", "W2") and not any(ref in h[1].split(",") for h in hand):
            m = fp(ref)
            hand.append([m.GetValue(), ref, m.GetFPID().GetLibItemName().wx_str(), 1, HAND_LCSC.get(ref, "")])
    csv.writer(open(os.path.join(d_, "bom-hand.csv"), "w", newline="")).writerows([["Comment", "Designator", "Footprint", "Qty", "LCSC Part #"]] + hand)
    rows = list(csv.reader(open(os.path.join(d_, "cpl.csv"))))
    csv.writer(open(os.path.join(d_, "cpl.csv"), "w", newline="")).writerows([r_ for r_ in rows if r_[0] not in HAND])
    import cpl_fix                                         # JLC's angles, not KiCad's: see cpl_fix.py
    cpl_fix.cpl_fix(pcbgen.board, os.path.join(d_, "cpl.csv"))
    blank = [r_[1] for r_ in out[1:] if not r_[4]]
    print("BOM: %d lines for JLC (%d parts), no LCSC number: %s; by hand: %s" % (
        len(out) - 1, sum(int(r_[3]) for r_ in out[1:]), blank, [h[1] for h in hand]))


if __name__ == "__main__":
    outline(0, 0, W, H, CORNER)
    pcbgen.layers(4)
    if os.environ.get("PADS"):
        for ref in os.environ["PADS"].split(","):
            for bx in pad_boxes(fp(ref), grow=0):
                print(ref, [round(v, 2) for v in bx])
    ok = check()
    wire()
    if os.environ.get("PLACE") or not ok:
        save(OUT)
        page()
        sys.exit(0 if ok else 1)
    route()
    save(OUT)
    if not os.environ.get("PRECHECK"):
        report()
    else:
        j = drc_json()
        for v in j.get("violations", []):
            if v["severity"] == "error":
                print("   ", v["type"], "|", " | ".join("%s @%.2f,%.2f" % (i.get("description", "")[:60], i["pos"]["x"], i["pos"]["y"]) for i in v["items"]))
        print("unconnected:", len(j.get("unconnected_items", [])))
    if not os.environ.get("PRECHECK"):
        outputs()
    for name, args in (("top", ["--side", "top"]), ("bottom", ["--side", "bottom"])):
        png = os.path.join(HERE, "x2201-mainboard-v4_%s.png" % name)
        subprocess.run([pcbgen.CLI, "pcb", "render", *args, "--zoom", "0.85", "--width", "1400", "--height", "1300",
                        "-o", png, OUT], check=True, capture_output=True)
        print("drew", png)
