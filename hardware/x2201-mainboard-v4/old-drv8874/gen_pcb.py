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


def d(ref, what, x, y, rot=0, side="F"):
    return P("Diode_SMD", SOD, ref, what, x, y, rot, side)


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

# ================================ TOP: everything JLC places, and the module ==========================================
# (2026-12-15, the user: JLC places the small parts, 0402 allowed, one side only as V1; he solders the module, the
# through-hole parts and the wires himself; no lights.)
# ---- the module, where V1's SuperMini was: left rear, turned 180: its antenna (IPEX) end at the rear edge, its
# bottom row of pins to the front, its 3V3 / EN pins at the right rear. Hand-soldered: nothing tall beside its pads
MX, MY = 10.04, 29.86
P("RF_Module", "ESP32-S3-WROOM-1U", "U1", "ESP32-S3-WROOM-1U-N16R8（自己焊）", MX, MY, 180, "F")
# ---- in front of the module: the BOOT key, the gyro (away from the motor driver's heat), the status LED
P("Button_Switch_SMD", "SW_SPST_CK_KXT3", "SW1", "BOOT 键", 3.0, 17.8, 0, "F")
P("Package_LGA", "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "U2", "陀螺仪 LSM6DSV16X", 9.0, 17.8, 180, "F")
c("C12", "100nF 陀螺仪", 11.8, 17.3)
c("C13", "100nF 陀螺仪", 6.35, 17.6, 90)
r("R9", "4.7k SCL", 13.8, 17.3, 0)
r("R10", "4.7k SDA", 13.8, 18.4, 0)
P("LED_SMD", "LED_WS2812B-2020_PLCC4_2.0x2.0mm", "D7", "状态灯 RGB", 16.5, 17.8, 0, "F")
c("C31", "100nF 状态灯", 18.6, 17.8, 90)

# ---- front edge, as V1: the battery's pads, the reverse guard behind them, the motor's plug
P("Connector_Wire", WIRE, "W2", "电池 −（自己焊）", 9.5, 2.0, 0, "F")
P("Connector_Wire", WIRE, "W1", "电池 +（自己焊）", 14.5, 2.0, 0, "F")
P("Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm", "Q1", "防反接 CJQ4406A", 11.9, 6.6, 180, "F")
r("R1", "10k 防反接栅极", 12.5, 11.6, 90)
P("Connector_JST", PH2S, "J7", "主电机 PH2.0 2P", 21.0, 5.14, 180, "F")
# ---- the main motor's driver, where V1 had it: straight behind the motor's plug
P("Package_SO", HTSSOP, "U5", "主电机驱动 DRV8874", 21.0, 13.5, 180, "F")
c("C15", "22µF 25V 电机电源", 14.2, 12.5, 90, C12)
c("C16", "100nF 电机电源", 15.9, 10.9, 90)
c("C18", "100nF 电荷泵", 15.9, 12.85, 90)
c("C19", "22nF 电荷泵", 15.9, 14.8, 90)
r("R26", "2.2k 限流 3.3A", 25.8, 12.1, 90)
c("C24", "100nF 电机两端", 21.0, 10.2, 0)

# ---- left edge, as V1: the fan, the power button; behind the reverse guard, the button's sense and the battery's divider
P("Connector_JST", ZH2S, "J4", "风扇 ZH1.5 2P", 4.0, 4.5, 270, "F")
P("Connector_JST", ZH2S, "J6", "电源键 ZH1.5 2P", 4.0, 12.3, 270, "F")
c("C32", "100nF 风扇", 8.5, 9.9, 0)
q("Q6", "按键检测 AO3400", 10.0, 12.2)
r("R28", "10k 按键下拉", 10.45, 9.9, 0)
r("R33", "2.2k 按键限流", 9.2, 14.5, 0)
r("R14", "100k 电量分压", 9.2, 15.6)
r("R15", "22k 电量分压", 11.4, 15.6)
c("C11", "100nF 电量", 11.4, 14.5, 0)

# ---- right edge: the servo's plug exactly as V1 (three-wire servo: the user, 2026-12-15, the eight cars this board
# is for already have one) with 100 uF + 100 nF behind it; the VTX's plug exactly as V1. No lights (the user)
P("Connector_JST", ZH3S, "P2", "舵机 ZH1.5 3P", 36.0, 4.8, 90, "F")
c("C10", "100µF 舵机储能", 37.3, 11.2, 0, C12)
c("C2", "100nF 舵机", 33.9, 9.9)
P("Connector_JST", ZH4S, "J3", "图传 ZH1.5 4P", 36.0, 26.3, 90, "F")

# ---- the 5 V buck, right of the motor driver, behind the post
P("Package_TO_SOT_SMD", "SOT-23-6", "U4", "5V 降压 LMR51430", 28.4, 12.9, 180, "F")
c("C1", "10µF 降压输入", 32.0, 12.9, 90, C08)
c("C27", "100nF 降压输入", 33.55, 12.9, 90)
c("C5", "100nF 自举", 27.0, 15.15)
r("R3", "22k 反馈", 30.7, 10.6, 0)
r("R5", "3k 反馈", 28.6, 10.6, 0)
P("Inductor_SMD", "L_Changjiang_FXL0420", "L1", "电感 4.7µH", 28.2, 18.1, 0, "F")
c("C3", "22µF 5V 输出", 32.9, 17.75, 0, C08)
c("C4", "22µF 5V 输出", 32.9, 19.85, 0, C08)

# ---- the VTX's switch, in front of its plug
c("C7", "10µF 图传", 32.9, 15.7, 0, C08)
q("Q2", "图传开关 AO3401", 37.7, 14.6)
q("Q3", "图传开关驱动 AO3400", 37.7, 18.4)
r("R2", "100k 图传栅极", 35.2, 13.6, 90)
r("R4", "1k 图传开关", 35.2, 15.6, 90)
r("R7", "100k 图传下拉", 35.2, 17.6, 90)
c("C8", "100nF 图传", 35.2, 19.6, 90)
P("Fuse", "Fuse_0805_2012Metric", "F1", "保险丝 1.1A 图传", 27.3, 21.9, 0, "F")
r("R38", "4.7k 图传串口", 30.2, 21.4)
r("R39", "4.7k 图传串口", 30.2, 22.5)

# ---- 3.3 V and the module's EN, between the motor driver and the M2 screw, beside the module's right row
P("Package_TO_SOT_SMD", "SOT-23-5", "U3", "3.3V 稳压 AP2112K", 23.2, 18.4, 0, "F")
c("C25", "1µF 稳压输入", 22.2, 20.8)
r("R30", "10k EN 上拉", 24.3, 20.8)
c("C26", "22µF 3.3V", 23.3, 22.4, 0, C08)
c("C23", "1µF EN", 22.2, 24.0)
r("R34", "22k 保持串联", 24.3, 24.0)
r("R16", "100k 开机下拉", 22.2, 25.1)
c("C20", "100nF 开机", 24.3, 25.1)
r("R37", "10k 驱动故障上拉", 22.2, 26.2)
# ---- the two 5 V diodes into the regulator, the power switch's diodes, the IR LED's resistor
d("D1", "USB 5V 二极管", 27.4, 24.0)
d("D2", "板上 5V 二极管", 30.8, 24.0)
d("D4", "按键 → 开机", 27.4, 26.1)
d("D5", "主控保持 → 开机", 30.8, 26.1)
d("D8", "降压 EN 钳位", 27.3, 28.2)
r("R6", "33Ω 红外限流", 30.7, 28.2, 0, R08)
c("C29", "10µF EP2", 28.5, 30.5, 0, C08)

# ---- rear edge: USB-C between the module and the EP2's holes (its back clears the M2 screw's head, so its mouth is
# 1.1 past the edge, as on the V3 expansion board); the EP2's four holes 1.5 right of V1's; the IR LED in front of them
P("Connector_USB", USBC, "J1", "USB-C", 24.85, H - 2.55, 0, "F")
r("R35", "5.1k USB CC", 30.4, 33.0, 90)
r("R36", "5.1k USB CC", 30.4, 35.0, 90)
P(HDR, "PinHeader_1x04_P2.54mm_Vertical", "J8", "EP2 焊孔 −/+/T/R（自己焊）", 31.0, 38.4, 90, "F")
P("LED_THT", "LED_D3.0mm", "D6", "计圈红外灯（自己焊）", 35.04, 33.9, 180, "F")   # the same two holes, its cathode to Q4
q("Q4", "红外驱动 AO3400", 38.0, 34.0, 90)
r("R8", "100k 红外下拉", 33.0, 36.75)
c("C30", "100nF EP2", 35.2, 36.75)

# ================================ BOTTOM: two parts, soldered by hand =================================================
# the module's own decoupling, straight under its 3V3 pin: no room beside that pin on the top (the USB-C is there)
c("C21", "10µF 模组 3.3V（自己焊）", 16.6, 34.7, 0, C08, B)
c("C22", "100nF 模组 3.3V（自己焊）", 16.6, 37.0, 0, C08, B)

THT = ("W1", "W2", "J8", "D6", "J1")
PLUGS = ("J1", "P2", "J3", "J4", "J6", "J7")      # a plug's courtyard passes the edge its mouth is on
PADS_ONLY = ("J8",)                               # solder holes: their pads, not the pin header's courtyard
# courtyards that may touch: the motor's 100 nF sits right across its plug's two legs (same nets); C16's corner is
# 0.05 inside the plug's courtyard, 3 mm from its nearest leg
TOUCH = {("C24", "J7"), ("C16", "J7")}
METAL = ("U1", "J1")                              # side by side at the rear, 0.5 between their pads: judged by their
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
             "正面（嘉立创贴片；模组、直插件、焊线自己焊）" if not flip else "底面（只有两颗电容，自己焊；翻过来看，左右对调）", "左边 ← → 右边" if not flip else "右边 ← → 左边"),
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
        col = "#bbb" if hole else "#cfe2ff" if ref[0] in "JWP" else "#ffd9c7" if ref[0] in "UQ" else "#f4f4f4"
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
    rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (
        ref, NOTE[ref], "底面" if fp(ref).IsFlipped() else "正面") for ref in sorted(NOTE, key=lambda s: (s.rstrip("0123456789"), int("".join(ch for ch in s if ch.isdigit()) or 0))))
    html = ("<!doctype html><meta charset='utf-8'><title>X2201 主板 V4 摆位</title>"
            "<body style='font-family:sans-serif;max-width:1900px;margin:16px'>"
            "<h2>X2201 主板 V4 摆位（第三稿：单面，只摆位，没有布线）</h2>"
            "<p>40 × 40 mm，4 层。蓝色是插座和焊盘，橙色是芯片，灰色是正面直插件在底面露出的焊脚，黄色虚线圈是螺丝和定位柱周围不能放件的范围。</p>"
            "<div style='display:flex;gap:12px;flex-wrap:wrap'>%s%s</div>"
            "<h3>零件清单</h3><table border='1' cellspacing='0' cellpadding='4' style='border-collapse:collapse;font-size:13px'>"
            "<tr><th>位号</th><th>是什么</th><th>哪一面</th></tr>%s</table></body>" % (drawing("F"), drawing("B"), rows))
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
    9: (16, "M_FWD"), 10: (17, "M_REV"), 11: (18, "NFAULT"), 12: (8, "IPROPI"),      # ADC1: IO1-IO10 only
    13: (19, "USB_DM"), 14: (20, "USB_DP"), 15: (3, "RGB_DIN"), 17: (9, "VBAT_ADC"),
    20: (12, "SDA"), 21: (13, "SCL"), 24: (47, "BTN_SENSE"), 27: (0, "BOOT"),
    31: (38, "SERVO"), 32: (39, "VTX_EN"), 33: (40, "MSP_TX"), 34: (41, "MSP_RX"), 35: (42, "IR"),
    37: (43, "HOLD"),                                                                 # TX, as V1 and V2
    38: (2, "CRSF_RX"), 39: (1, "CRSF_TX")}
NET = {
    "U1": {"1": "GND", "2": "3V3", "3": "EN", "40": "GND", "41": "GND", **{str(k): v[1] for k, v in GPIO.items()}},
    "SW1": {"1": "BOOT", "2": "GND"},
    # LSM6DSV16X, turned 180 so SDA / SCL / CS face the module: 1 SA0 (low: 0x6A), 2, 3 ground, 4 INT1 and 9 INT2
    # left open (the firmware polls it: PIN_IMU_INT is never read), 5 VDDIO, 6, 7 GND, 8 VDD, 12 CS (high: I2C)
    "U2": {"1": "GND", "2": "GND", "3": "GND", "5": "3V3", "6": "GND", "7": "GND", "8": "3V3", "12": "3V3",
           "13": "SCL", "14": "SDA"},
    "C12": {"1": "3V3", "2": "GND"}, "C13": {"1": "GND", "2": "3V3"},
    "R9": {"1": "3V3", "2": "SCL"}, "R10": {"1": "SDA", "2": "3V3"},
    # WS2812B-2020: 1 DOUT, 2 GND, 3 DIN, 4 VDD
    "D7": {"2": "GND", "3": "RGB_DIN", "4": "5V"}, "C31": {"1": "GND", "2": "5V"},
    "W1": {"1": "VBAT"}, "W2": {"1": "BAT_N"},
    # the reverse guard, low side: drains to the battery's minus, sources to ground, the gate to the battery's plus
    "Q1": {"1": "GND", "2": "GND", "3": "GND", "4": "Q1G", "5": "BAT_N", "6": "BAT_N", "7": "BAT_N", "8": "BAT_N"},
    "R1": {"1": "VBAT", "2": "Q1G"},
    "J7": {"1": "MOT_A", "2": "MOT_B", "MP": "GND"}, "C24": {"1": "MOT_B", "2": "MOT_A"},
    # DRV8874, PWM mode (PMODE high), ITRIP = 3.3 V / (450 uA/A x 2.2k) = 3.3 A
    "U5": {"1": "M_FWD", "2": "M_REV", "3": "3V3", "4": "NFAULT", "5": "3V3", "6": "IPROPI", "7": "GND", "8": "MOT_A",
           "9": "GND", "10": "MOT_B", "11": "VBAT", "12": "VCP", "13": "CPH", "14": "CPL", "15": "GND", "16": "3V3",
           "17": "GND"},
    "C15": {"1": "GND", "2": "VBAT"}, "C16": {"1": "VBAT", "2": "GND"}, "C18": {"1": "VCP", "2": "VBAT"},
    "C19": {"1": "CPL", "2": "CPH"}, "R26": {"1": "IPROPI", "2": "GND"}, "R37": {"1": "NFAULT", "2": "3V3"},
    "J4": {"1": "5V", "2": "GND", "MP": "GND"}, "C32": {"1": "5V", "2": "GND"},
    # the power button (V2's): the button between J6's two pins, fed from the battery through R33
    "J6": {"1": "BTN", "2": "BTN_A", "MP": "GND"}, "R33": {"1": "VBAT", "2": "BTN_A"},
    "Q6": {"1": "BTN", "2": "GND", "3": "BTN_SENSE"}, "R28": {"1": "GND", "2": "BTN"},
    "D4": {"1": "EN_SW", "2": "BTN"}, "D5": {"1": "EN_HOLD", "2": "HOLD"}, "D8": {"1": "VBAT", "2": "EN_SW"},
    "R34": {"1": "EN_SW", "2": "EN_HOLD"}, "R16": {"1": "GND", "2": "EN_SW"}, "C20": {"1": "EN_SW", "2": "GND"},
    "R14": {"1": "VBAT", "2": "VBAT_ADC"}, "R15": {"1": "VBAT_ADC", "2": "GND"}, "C11": {"1": "VBAT_ADC", "2": "GND"},
    "P2": {"1": "SERVO", "2": "5V", "3": "GND", "MP": "GND"}, "C10": {"1": "5V", "2": "GND"}, "C2": {"1": "GND", "2": "5V"},
    # the VTX's plug as V1: battery (switched), ground, the VTX's RX, the VTX's TX
    "J3": {"1": "VTX", "2": "GND", "3": "VTX_RX_P", "4": "VTX_TX_P", "MP": "GND"},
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
    "J1": {"A1": "GND", "B12": "GND", "B1": "GND", "A12": "GND", "B4": "VBUS", "A9": "VBUS", "A4": "VBUS", "B9": "VBUS",
           "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM", "SH": "GND"},
    "R35": {"1": "GND", "2": "CC1"}, "R36": {"1": "CC2", "2": "GND"},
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
    # the module's footprint has 0.2 holes in its ground pad: 0.3, JLC's standard drill
    for p in fp("U1").Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            p.SetDrillSize(pcbnew.VECTOR2I(mm(0.3), mm(0.3)))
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
CLASSES = [("PWR", 0.5, 0.2, ["VBAT", "BAT_N", "MOT_A", "MOT_B", "5V", "SW", "VBUS", "VTX", "VTX_F"]),
           ("LOGIC_PWR", 0.3, CLEAR, ["3V3", "VLDO", "IR_A", "IR_K"])]
P_VBAT = [(0.4, 0.4), (34.0, 0.4), (34.0, 9.75), (30.2, 9.75), (30.2, 11.45), (34.0, 11.45), (34.0, 12.9), (28.9, 12.9),
          (28.9, 29.0), (25.6, 29.0), (25.6, 22.7), (27.2, 22.7), (27.2, 11.3), (13.4, 11.3), (13.4, 16.2), (0.4, 16.2)]
P_5V = [(34.2, 0.4), (39.6, 0.4), (39.6, 39.6), (25.6, 39.6), (25.6, 29.2), (29.1, 29.2), (29.1, 13.1), (34.2, 13.1),
        (34.2, 11.25), (30.4, 11.25), (30.4, 9.95), (34.2, 9.95)]
P_3V3 = [(13.6, 11.5), (27.0, 11.5), (27.0, 22.5), (25.4, 22.5), (25.4, 39.6), (0.4, 39.6), (0.4, 16.4), (13.6, 16.4)]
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
# the motor driver's supply: the 22 uF's and the two 100 nF's battery pads, a finger to VM (11), R1's battery end
VM_PTS = [(13.2, 9.2), (15.25, 9.2), (15.25, 11.05), (16.3, 11.05), (16.3, 12.3), (18.0, 12.3), (18.0, 12.75),
          (15.45, 12.75), (15.45, 12.45), (12.15, 12.45), (12.15, 11.78), (13.2, 11.78)]
# the buck's output: the inductor's end and the two 22 uF
OUT_PTS = [(29.35, 16.9), (32.5, 16.9), (32.5, 20.6), (31.4, 20.6), (31.4, 19.3), (29.35, 19.3)]
TOP_POURS = (("BAT_N", BAT_N_PTS, POUR_CLEAR), ("GND", SRC_PTS, POUR_CLEAR), ("VBAT", VM_PTS, 0.2), ("5V", OUT_PTS, POUR_CLEAR))


def pre():
    """The copper laid by hand. Called after wire(): pad positions are read off the board."""
    j71, j72 = pp("J7", 1), pp("J7", 2)
    u = lambda n: pp("U5", n)
    c12 = pp("C1", 2), pp("C1", 1)
    return [
        # the motor: OUT1 (8) straight up to the plug's pin 1; OUT2 (10) out to the left, up and across to pin 2
        {"net": "MOT_A", "w": 0.8, "runs": [("F", [j71, (22.0, 10.2), (23.3, 10.45), (23.86, 10.95)])]},
        {"net": "MOT_A", "w": 0.4, "runs": [("F", [(23.86, 10.95), u(8)])]},
        {"net": "MOT_B", "w": 0.6, "runs": [("F", [j72, (20.0, 10.25), (17.35, 10.25), (16.95, 10.65)])]},
        {"net": "MOT_B", "w": 0.4, "runs": [("F", [(16.95, 10.65), (16.95, 11.88), u(10)])]},
        # the driver's grounds into its own pad (thermal vias underneath, into In1), R26's ground end
        {"net": "GND", "w": 0.3, "runs": [("F", [u(9), (19.6, 11.22)]), ("F", [u(15), (19.6, 15.12)]), ("F", [u(7), (22.4, 11.88)])],
         "vias": [(x, y) for x in (20.0, 21.0, 22.0) for y in (12.3, 13.3, 14.3, 15.3)]},
        {"net": "GND", "w": 0.25, "runs": [("F", [u(7), (24.95, 11.88), (25.45, 11.59), pp("R26", 2)])]},
        # its VREF (5), between two pins that go elsewhere: straight out, then a via into In2's 3.3 V
        # the driver's logic side (pins 1-6) faces the buck, 1.9 mm away: every pin straight out to a 0.5 via of its own,
        # staggered (the 0.6 vias and the router's own choice shut pins 2 and 4 in, 2026-12-16)
        {"net": "3V3", "w": 0.25, "runs": [("F", [u(5), (24.95, 13.18)]), ("F", [u(3), (24.95, 14.47)])]},
        {"net": "NFAULT", "w": 0.2, "runs": [("F", [u(4), (25.45, 13.82)])]},
        {"net": "M_REV", "w": 0.2, "runs": [("F", [u(2), (25.45, 15.12)])]},
        {"net": "IPROPI", "w": 0.2, "runs": [("F", [u(6), (25.07, 12.53), pp("R26", 1)])]},
        {"net": "EN_SW", "w": 0.2, "runs": [("F", [pp("U4", 5), (26.6, 13.0), (26.15, 13.35)])]},
        # the VTX's fuse: its switched end down to a via (the router could not get out of there)
        {"net": "VTX_F", "w": 0.4, "runs": [("F", [pp("F1", 1), (26.36, 23.0)])]},
        # USB's two VBUS pads: each back under the socket to a via, joined underneath
        {"net": "VBUS", "w": 0.25, "runs": [("F", [(22.4, 34.0), (22.85, 34.7)]), ("F", [(27.3, 34.0), (26.85, 34.7)]),
                                            ("B", [(22.85, 34.7), (26.85, 34.7)])]},
        # USB's diode: its VBUS end is shut in by the 3.3 V regulator's feed round it; out to a via of its own
        {"net": "VBUS", "w": 0.25, "runs": [("F", [pp("D1", 2), (28.6, 23.8), (28.95, 23.35)])]},
        # the gyro's VDDIO cap: its own via into In2's 3.3 V
        {"net": "3V3", "w": 0.2, "runs": [("F", [pp("C12", 1), (11.32, 17.7), (11.9, 18.2)])]},
        # the fan's 100 nF and the button's pull-down share a ground via
        {"net": "GND", "w": 0.25, "runs": [("F", [pp("C32", 2), (9.48, 9.36), pp("R28", 1)])], "vias": [(9.48, 9.36)]},
        # the charge pump
        {"net": "VCP", "w": 0.25, "runs": [("F", [u(12), (16.6, 13.18), (16.3, 13.33), pp("C18", 1)])]},
        {"net": "CPH", "w": 0.25, "runs": [("F", [u(13), (17.0, 13.82), (16.4, 14.32), pp("C19", 2)])]},
        {"net": "CPL", "w": 0.25, "runs": [("F", [u(14), (17.1, 14.47), (16.3, 15.28), pp("C19", 1)])]},
        # the battery into the driver's pour: three vias from In2 (the battery's hole is on In2 itself)
        {"net": "VBAT", "w": 0.5, "runs": [], "vias": [(13.6, 9.75), (14.4, 9.75), (15.0, 9.75)]},
        # the guard's sources into In1: under its body and down the strip beside it
        {"net": "GND", "w": 0.5, "runs": [],
         "vias": [(12.7, y) for y in (5.9, 6.8, 7.7, 8.6)] + [(16.15, y) for y in (4.3, 5.3, 6.3, 7.3, 8.3, 9.3)]},
        # the guard's gate: under its body, between the two pours, to R1
        {"net": "Q1G", "w": 0.25, "runs": [("F", [pp("Q1", 4), (11.7, 4.70), (11.7, 10.7), (12.1, 11.09), pp("R1", 2)])]},
        # the buck: its input capacitors straight into VIN (3) and GND (1); the switching node under its own body to
        # the bootstrap capacitor and the inductor; feedback along its front to the two resistors
        {"net": "VBAT", "w": 0.5, "runs": [("F", [c12[0], pp("U4", 3)])]},
        {"net": "VBAT", "w": 0.4, "runs": [("F", [pp("C27", 2), c12[0]])]},
        {"net": "GND", "w": 0.5, "runs": [("F", [c12[1], pp("U4", 1)])]},
        {"net": "GND", "w": 0.4, "runs": [("F", [pp("C27", 1), c12[1]])]},
        {"net": "SW", "w": 0.4, "runs": [("F", [pp("U4", 2), (28.4, 12.9), (28.4, 14.55), (27.9, 15.05), pp("C5", 2), (26.9, 16.1),
                                                (26.6, 17.2)])]},
        {"net": "CB", "w": 0.25, "runs": [("F", [pp("U4", 6), (26.52, 14.6), pp("C5", 1)])]},
        {"net": "FB", "w": 0.2, "runs": [("F", [pp("U4", 4), (27.26, 11.5), (27.4, 11.35), (29.4, 11.35), (29.65, 11.1), (29.65, 10.6)]),
                                         ("F", [pp("R5", 2), pp("R3", 1)])]},
        {"net": "GND", "w": 0.3, "runs": [("F", [pp("R5", 1), (27.3, 10.62)])], "vias": [(27.3, 10.62)]},
        # the buck's output into In2's 5 V
        {"net": "5V", "w": 0.5, "runs": [], "vias": [(31.12, 17.3), (31.12, 18.5), (31.12, 19.85)]},
        # 5 V underneath to the fan (front left) and the status LED: from the feedback resistor's via in In2's 5 V,
        # along the front of the motor driver; a branch down the driver's left to the LED
        {"net": "5V", "w": 0.3, "runs": [("F", [pp("R3", 2), (32.0, 10.6)]), ("F", [(7.6, 10.55), pp("C32", 1)])],
         "vias": [(32.0, 10.6), (7.6, 10.55), (7.6, 3.75), (18.95, 16.6)]},
        {"net": "5V", "w": 0.5, "runs": [("B", [(32.0, 10.6), (31.15, 11.45), (8.5, 11.45), (7.6, 10.55), (7.6, 3.75)]),
                                         ("F", [(7.6, 3.75), pp("J4", 1)])]},
        {"net": "5V", "w": 0.4, "runs": [("B", [(18.95, 11.45), (18.95, 16.6)])]},
        {"net": "5V", "w": 0.3, "runs": [("F", [(18.95, 16.6), (18.6, 17.0), pp("C31", 2), pp("D7", 4)])]},
        # the module's 3.3 V: a via beside its pin into In2 and to its two capacitors underneath
        {"net": "3V3", "w": 0.4, "runs": [("F", [pp("U1", 2), (17.95, 37.0), (17.5, 36.55), (17.5, 35.85)])], "vias": [(17.5, 35.85)]},
        {"net": "3V3", "w": 0.5, "runs": [("B", [pp("C21", 2), pp("C22", 2)])]},
        # the gyro: VDDIO out to C12, VDD to C13, its grounds out either side, CS high
        {"net": "3V3", "w": 0.2, "runs": [("F", [pp("U2", 5), (9.5, 16.6), (9.8, 16.3), (10.9, 16.3), (11.32, 16.75), pp("C12", 1)]),
                                          ("F", [pp("U2", 8), (7.3, 17.0), (6.35, 17.0)]),
                                          ("F", [pp("U2", 12), (8.35, 19.3)])]},
        {"net": "GND", "w": 0.2, "runs": [("F", [pp("U2", 6), (9.0, 16.6), (8.7, 16.3), (6.95, 16.3)]), ("F", [pp("U2", 7), (8.5, 16.3)]),
                                          ("F", [pp("U2", 3), pp("U2", 1)]), ("F", [pp("U2", 2), (10.7, 18.05), (11.1, 18.35)])],
         "vias": [(6.95, 16.3), (11.1, 18.35)]},
    ]


def link(name, a, b, w=0.3, cl=0.2, layer="B", box=(19.0, 21.0, 33.0, 37.0), g=0.05):
    """One connection the router gives up on, after it: the shortest free way from a to b on one layer (both ends
    are vias of this net), on a 0.05 grid, `cl` clear of every other net's copper, the holes and the keep-outs."""
    import collections
    L = pcbnew.B_Cu if layer == "B" else pcbnew.F_Cu
    x0, y0, x1, y1 = box
    nx, ny = int(round((x1 - x0) / g)) + 1, int(round((y1 - y0) / g)) + 1
    bad = bytearray(nx * ny)

    def disc(cx, cy, r_):
        for i in range(max(0, int((cx - r_ - x0) / g)), min(nx, int((cx + r_ - x0) / g) + 2)):
            for j in range(max(0, int((cy - r_ - y0) / g)), min(ny, int((cy + r_ - y0) / g) + 2)):
                if math.hypot(x0 + i * g - cx, y0 + j * g - cy) < r_:
                    bad[j * nx + i] = 1

    def seg(ax, ay, bx, by, r_):
        n = max(1, int(math.hypot(bx - ax, by - ay) / (g / 2)))
        for k in range(n + 1):
            disc(ax + (bx - ax) * k / n, ay + (by - ay) * k / n, r_)
    grow = cl + w / 2
    for t in pcbgen.board.GetTracks():
        if t.GetNetname() == name:
            continue
        p, q = t.GetStart(), t.GetEnd()
        if t.GetClass() == "PCB_VIA":
            disc(pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), 0.3 + grow)                # any via as a 0.6 one
        elif t.GetLayer() == L:
            seg(pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), pcbnew.ToMM(q.x), pcbnew.ToMM(q.y), pcbnew.ToMM(t.GetWidth()) / 2 + grow)
    for m in pcbgen.board.GetFootprints():
        for p in m.Pads():
            if p.GetNetname() == name or not (p.IsOnLayer(L) or p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)):
                continue
            c_, bb = p.GetPosition(), p.GetBoundingBox()
            hw, hh = pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2
            r_ = min(hw, hh)
            extra = 0.1 if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else 0.0     # a bare hole: 0.25 + the track
            cx, cy = pcbnew.ToMM(c_.x), pcbnew.ToMM(c_.y)
            seg(cx - (hw - r_), cy - (hh - r_), cx + (hw - r_), cy + (hh - r_), r_ * 1.42 + grow + extra)
    for z in pcbgen.board.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowTracks() and z.IsOnLayer(L):
            o = z.Outline()
            for i in range(nx):
                for j in range(ny):
                    if not bad[j * nx + i] and o.Contains(pcbgen.pt(x0 + i * g, y0 + j * g), -1, pcbgen.mm(w / 2)):
                        bad[j * nx + i] = 1
    cell = lambda p_: (int(round((p_[0] - x0) / g)), int(round((p_[1] - y0) / g)))
    s_, e_ = cell(a), cell(b)
    for cx, cy in (s_, e_):                               # the ends are this net's own vias
        for i in range(cx - 3, cx + 4):
            for j in range(cy - 3, cy + 4):
                if math.hypot(i - cx, j - cy) * g <= 0.15:
                    bad[j * nx + i] = 0
    prev = {s_: None}
    todo = collections.deque([s_])
    while todo and e_ not in prev:
        c_ = todo.popleft()
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            n_ = (c_[0] + d[0], c_[1] + d[1])
            if 0 <= n_[0] < nx and 0 <= n_[1] < ny and n_ not in prev and not bad[n_[1] * nx + n_[0]]:
                prev[n_] = c_
                todo.append(n_)
    if e_ not in prev:
        print("   link", name, ": no way on", layer)
        return False
    path = []
    c_ = e_
    while c_ is not None:
        path.append(c_)
        c_ = prev[c_]
    pts = [path[0]]
    for k in range(1, len(path) - 1):                     # the corners only
        if (path[k][0] - path[k - 1][0], path[k][1] - path[k - 1][1]) != (path[k + 1][0] - path[k][0], path[k + 1][1] - path[k][1]):
            pts.append(path[k])
    pts.append(path[-1])
    pts = [b] + [(round(x0 + i * g, 3), round(y0 + j * g, 3)) for i, j in pts[1:-1]] + [a]
    pcbgen.track(pts, name, w, layer=L)
    print("   link", name, "by hand on", layer, ":", len(pts) - 1, "pieces, %.1f mm" % sum(
        math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]) for k in range(len(pts) - 1)))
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
    rules()
    pcbgen.project(OUT, CLASSES, default=(0.2, CLEAR), rules={"min_copper_edge_clearance": 0.3})
    for r_ in pre():
        lay(r_)
    via5(8.35, 19.3, "3V3")                         # the gyro's CS, between its row of pads and the module's
    for x_, y_, n_ in ((24.95, 13.18, "3V3"), (24.95, 14.47, "3V3"), (25.45, 13.82, "NFAULT"), (25.45, 15.12, "M_REV"),
                       (25.07, 12.53, "IPROPI"), (26.15, 13.35, "EN_SW"), (26.36, 23.0, "VTX_F"), (22.85, 34.7, "VBUS"),
                       (26.85, 34.7, "VBUS"), (11.9, 18.2, "3V3"), (28.95, 23.35, "VBUS"),
                       (30.72, 12.15, "VBAT")):       # the last: the buck's input into In2's battery copper
        via5(x_, y_, n_)
    for p in fp("J8").Pads():                       # its ground hole, by the edge, gets one spoke only: solid instead
        if p.GetNumber() == "1":
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for net_, pts_, cl in TOP_POURS:
        zone(net_, pcbnew.F_Cu, pts_, clearance=cl, priority=2)
    plane_plan("GND", skip=("Q1", "C16"))
    pcbgen.track([pp("R35", 1), pp("R36", 2)], "GND", 0.25)      # R35's ground end has no room for a via: R36's is beside it
    plane_plan("5V", skip=("L1", "C3", "C4"))
    plane_plan("VBAT", skip=("C15", "C16", "C18", "U5", "R1"))
    plane_plan("3V3")
    zone("GND", pcbnew.In1_Cu, board_rect())
    for net_, polys in PLANES.items():
        for pts_ in polys:
            zone(net_, pcbnew.In2_Cu, pts_)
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
    if "VBUS" in unrouted():        # USB's 5 V from its socket to its diode: the router leaves it, three runs in three
        link("VBUS", (28.95, 23.35), (26.85, 34.7))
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
# values as V2's BOM (../core/bom.csv), LCSC numbers as V1's and V2's orders; new here: the 100 uF (C10), the RGB LED
# and the BOOT key (as the V3 core), the reverse guard (as the V3 expansion board)
_C100N = ("C2", "C5", "C8", "C11", "C12", "C13", "C16", "C18", "C20", "C24", "C27", "C30", "C31", "C32")
VAL = {"U1": "ESP32-S3-WROOM-1U-N16R8", "U2": "LSM6DSV16X", "U3": "AP2112K-3.3", "U4": "LMR51430XDDCR", "U5": "DRV8874PWPR",
       "Q1": "CJQ4406A", "Q2": "AO3401", "Q3": "AO3400", "Q4": "AO3400", "Q6": "AO3400",
       "D1": "B5819WS", "D2": "B5819WS", "D5": "B5819WS", "D4": "1N4148WS", "D8": "1N4148WS", "D6": "IR 940nm 3mm",
       "D7": "WS2812B-2020-V6", "F1": "1.1A PTC", "L1": "4.7uH", "SW1": "KXT331LHS",
       "J1": "USB-C", "J3": "ZH1.5 4P side (VTX)", "J4": "ZH1.5 2P side (fan)", "J6": "ZH1.5 2P side (button)",
       "J7": "PH2.0 2P side (motor)", "P2": "ZH1.5 3P side (servo)", "J8": "EP2 pads", "W1": "BAT+", "W2": "BAT-",
       "C1": "10uF", "C7": "10uF", "C29": "10uF", "C21": "10uF", "C22": "100nF", "C3": "22uF", "C4": "22uF", "C26": "22uF",
       "C15": "22uF 25V", "C10": "100uF", "C19": "22nF", "C23": "1uF", "C25": "1uF", **{k: "100nF" for k in _C100N},
       "R1": "10k", "R28": "10k", "R30": "10k", "R37": "10k", "R14": "100k", "R16": "100k", "R2": "100k", "R7": "100k",
       "R8": "100k", "R15": "22k", "R3": "22k", "R34": "22k", "R26": "2.2k", "R33": "2.2k", "R35": "5.1k", "R36": "5.1k",
       "R9": "4.7k", "R10": "4.7k", "R38": "4.7k", "R39": "4.7k", "R4": "1k", "R5": "3k", "R6": "33"}
HAND = ("U1", "C21", "C22", "D6", "W1", "W2", "J8")     # the user solders these; JLC places the rest (the top, one side)


def outputs():
    import csv
    for m in pcbgen.board.GetFootprints():
        if m.GetReference() not in ("MH1", "MH2"):
            m.SetValue(VAL[m.GetReference()])
    pcbgen.LCSC.update({
        ("ZH1.5 2P side (fan)", ZH2S): "C265329", ("ZH1.5 2P side (button)", ZH2S): "C265329",       # as V1
        ("ZH1.5 4P side (VTX)", ZH4S): "C485354", ("ZH1.5 3P side (servo)", ZH3S): "C72591",          # as V1
        ("PH2.0 2P side (motor)", PH2S): "C295747",                                                    # as V1
        ("22nF", C04): "C1532", ("2.2k", R04): "C25879",                                               # as V2
        ("LSM6DSV16X", "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y"): "C5267406", ("DRV8874PWPR", HTSSOP): "C1855818",
        ("1.1A PTC", "Fuse_0805_2012Metric"): "C7472578",
        ("CJQ4406A", "SOIC-8_3.9x4.9mm_P1.27mm"): "C7543671",                                          # as the V3 expansion board
        ("WS2812B-2020-V6", "LED_WS2812B-2020_PLCC4_2.0x2.0mm"): "C52917434", ("KXT331LHS", "SW_SPST_CK_KXT3"): "C221822",
        ("100uF", C12): "C15008",                                  # Samsung CL31A107MQHNNNE, 6.3 V: NOT checked on LCSC yet
    })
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
            hand.append([val, ",".join(mine), fp_, len(mine)])
        if rest:
            out.append([val, ",".join(rest), fp_, len(rest), lcsc])
    csv.writer(open(os.path.join(d_, "bom.csv"), "w", newline="")).writerows(out)
    for ref in HAND:                                       # through-hole parts and wire pads are not in fab()'s list
        if not any(ref in h[1].split(",") for h in hand):
            m = fp(ref)
            hand.append([m.GetValue(), ref, m.GetFPID().GetLibItemName().wx_str(), 1])
    csv.writer(open(os.path.join(d_, "bom-hand.csv"), "w", newline="")).writerows([["Comment", "Designator", "Footprint", "Qty"]] + hand)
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
