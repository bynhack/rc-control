"""The core board (stage 2 in ../ROADMAP.md, the spec in README.md).

Placed and fully routed: KiCad's DRC finds nothing unconnected and no errors. Everything but the battery and the
motor leaves by one 30-way 0.5 mm FFC socket on the bottom (J2, CABLE) to a breakout board. The battery's and the
motor's paths are poured and stitched over their tracks (pour_power). 2S only: Q2's gate. Before ordering: the
socket's part, part numbers. gen_sch.py writes the schematic and the netlist. See README.md.

  24 x 36, 6 layers, parts on both sides:
    F.Cu   parts, signals, the battery's and the motor's pours
    In1    ground, solid
    In2    signals; the battery's and the motor's pours again
    In3    the power plane, split: 5 V (PLANE_5V) and 3V3 (PLANE_3V3)
    In4    ground, solid
    B.Cu   parts, signals, the battery's and the motor's pours
  Y = 0 is the antenna end; the USB-C is on the other end. The cable's socket is on the bottom, down the
  left side, its mouth to the edge.
  Top:    the module, the DRV8874 and its caps, the inductor, the bulk caps, Q1, the 3V3 regulator, the USB-C.
  Bottom: the cable's socket; the buck, the gyro, the small FETs, the diodes, the passives; the battery's
          and the motor's solder pads at the USB-C's end.

How it is routed:
  1. PRE: a few tracks and vias laid by hand where a pad would otherwise be walled in (see the list by PRE).
  2. plane_plan: ground, 5 V and 3V3 have a plane inside. A via in each thermal pad and beside every pad of
     theirs, inside the net's own part of In3; a pad with no room beside it gets the nearest via that fits and a
     short track to it (Maps.route, what is left of the grid router this board was routed with as four layers).
  3. freeroute: every other net, by Freerouting on F, In2 and B. It gets steps 1 and 2 as protected copper.
  4. The pours (ground on F, In2 and B; pour_power), widen, stitch, islands, prune.

THE ROUTING IS KEPT in core.ses and read back from there; REROUTE=1 runs Freerouting again (needed after any change
to the placement, the nets or PRE).

Run with KiCad's Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen_pcb.py
  PLACE=1    placed and checked for overlaps only
  REROUTE=1  route again with Freerouting (../tools, Java 17) instead of reading core.ses
  UNROUTED=<file>   also save the board as the router gets it (hand-laid copper and the planes' vias only)
  ROUTES_JSON=<file> OUT_PCB=<file>   build a trial board from another router's tracks (see the code) instead;
             with NO_EXTRA_VIAS=1 it adds no power or stitching vias of its own
  FAB=1      Gerbers, BOM, CPL
"""

import os
import subprocess
import sys

if os.environ.get("PYTHONHASHSEED") != "0":      # sets of strings iterate in a different order every run otherwise,
    os.environ["PYTHONHASHSEED"] = "0"           # and the router's result changes with it
    os.execv(sys.executable, [sys.executable] + sys.argv)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pcbnew  # noqa: E402
import pcbgen  # noqa: E402
from pcbgen import fab, keepout, outline, place, save, text, zone, mm  # noqa: E402

OUT = os.environ.get("OUT_PCB") or os.path.join(HERE, "core.kicad_pcb")   # OUT_PCB: a trial board somewhere else
W, H = 24.0, 36.0
ANT = 6.0          # no copper from the antenna end to here
EDGE = 0.3         # parts keep this far from the long sides
PADS_Y = 28.8      # nothing on the bottom beyond this: the battery's and the motor's pads start at 31.0, and
                   # are soldered by hand
USB_HOLES = []                   # the USB-C's legs and pegs come through: nothing on the bottom on them (filled in check())

pcbgen.layers(6)   # F.Cu / In1 ground / In2 signals / In3 5 V and 3V3 / In4 ground / B.Cu
pcbgen.VIA_D = 0.5  # every via 0.5 / 0.3, the router's too

C0402, R0402, C0603, C0805, C1206 = ("C_0402_1005Metric", "R_0402_1005Metric", "C_0603_1608Metric", "C_0805_2012Metric",
                                     "C_1206_3216Metric")
SOT, SOD = "SOT-23", "D_SOD-323"
# The cable to the breakout board: a 30-way 0.5 mm FFC (Hirose FH12-30S-0.5SH or its like, 0.5 A a contact), pin 1
# at the USB end. The signals from the module's left column come first, in the column's order; 5 V and the VTX's
# supply come after them. The last six pins lie under the DRV8874's ground pad, where only a ground
# via fits: they are ground and what arrives on the bottom anyway (the VTX's supply, the IR LED). README.md has what each is for.
CABLE = ["GND", "3V3", "WHEEL_IN", "SERVO", "AUX", "ESC_PWM", "ESC_TLM_IN", "GND", "CRSF_RX", "CRSF_TX", "LED", "GND",
         "SDA", "SCL", "IO_B", "", "BTN", "BTN_A", "GND", "5V", "5V", "5V", "5V", "5V", "IR_A", "IR_K", "GND", "VTX", "VTX",
         "GND"][::-1]   # listed from the antenna end; the socket's pin 1 is at the other end
pcbgen.LCSC[("DMN3008SFG-7", "Diodes_PowerDI3333-8")] = "C384563"
pcbgen.LCSC[("DRV8874PWPR", "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm")] = "C1855818"
pcbgen.LCSC[("22nF", C0402)] = "C1532"
pcbgen.LCSC[("LSM6DSV16X", "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y")] = "C5267406"
pcbgen.LCSC[("4.7k", R0402)] = "C25900"
pcbgen.LCSC[("2.2k", R0402)] = "C25879"
# The cable's socket: Hirose FH12S-30S-0.5SH(55), bottom contact, gold. Its footprint in JLC's library lies on KiCad's
# FH12-30S-0.5SH pad for pad (all 32 within 0.01 mm)
pcbgen.LCSC[("FH12S-30S-0.5SH(55)", "Hirose_FH12-30S-0.5SH_1x30-1MP_P0.50mm_Horizontal")] = "C3169607"
pcbgen.LCSC[("red", "LED_0603_1608Metric")] = "C2286"            # KT-0603R, a JLC basic part
pcbgen.LCSC[("74AHCT1G125", "SOT-353_SC-70-5")] = "C20617900"    # UMW's, SC-70-5
pcbgen.LCSC[("1.1A PTC", "Fuse_0805_2012Metric")] = "C7472578"   # 0805L110/12AR: holds 1.1 A, trips 2.2 A, 12 V


def c(ref, val, x, y, rot, a, b, fp=C0402, side="B"):
    return place("Capacitor_SMD", fp, ref, val, x, y, rot, {"1": a, "2": b}, side=side)


def r(ref, val, x, y, rot, a, b, fp=R0402, side="B"):
    return place("Resistor_SMD", fp, ref, val, x, y, rot, {"1": a, "2": b}, side=side)


def q(ref, val, x, y, g, s, d_, rot=0, side="B"):
    return place("Package_TO_SOT_SMD", SOT, ref, val, x, y, rot, {"1": g, "2": s, "3": d_}, side=side)


def d(ref, val, x, y, k, a, rot=0, side="B"):
    return place("Diode_SMD", SOD, ref, val, x, y, rot, {"1": k, "2": a}, side=side)


class Copper:
    """What is on the board, for dropping ground vias where they clear everything else."""

    def __init__(self):
        self.pads, self.segs, self.vias = [], [], []
        for m in pcbgen.board.GetFootprints():
            for p in m.Pads():
                b = p.GetBoundingBox()
                box = tuple(pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
                f, k = p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu)
                self.pads.append((p.GetNetname(), box, f or not k, k or not f, m.GetReference(), p.GetNumber(),
                                  p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD))
                # a signal pin's way out, as in Maps: ground's vias and tracks keep off it
                w_, h_ = box[2] - box[0], box[3] - box[1]
                if p.GetNetname() not in ("", "GND") and m.GetPadCount() >= 5 and max(w_, h_) > 1.3 * min(w_, h_):
                    g_ = 1.0
                    ext = ((box[0] - g_, box[1], box[2] + g_, box[3]) if w_ > h_ else (box[0], box[1] - g_, box[2], box[3] + g_))
                    self.pads.append((p.GetNetname(), ext, f or not k, k or not f, m.GetReference() + "~", p.GetNumber(), True))
        for t in pcbgen.board.GetTracks():
            if isinstance(t, pcbnew.PCB_VIA):
                self.vias.append((t.GetNetname(), pcbnew.ToMM(t.GetPosition().x), pcbnew.ToMM(t.GetPosition().y), 0.3))
            else:
                a_, b_ = t.GetStart(), t.GetEnd()
                self.segs.append((t.GetNetname(), t.GetLayer() == pcbnew.F_Cu, pcbnew.ToMM(a_.x), pcbnew.ToMM(a_.y),
                                  pcbnew.ToMM(b_.x), pcbnew.ToMM(b_.y), pcbnew.ToMM(t.GetWidth()) / 2))

    @staticmethod
    def seg_d(px, py, x0, y0, x1, y1):
        import math
        dx, dy = x1 - x0, y1 - y0
        L = dx * dx + dy * dy
        t_ = 0 if L == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L))
        return math.hypot(px - x0 - t_ * dx, py - y0 - t_ * dy)

    def room(self, x, y):
        return ANT + 0.7 < y < H - 0.7 and 0.8 < x < W - 0.8

    def clear(self, x, y, r, top=None, own=None, in_pad=False, net="GND"):
        """A round of copper, radius r, at x, y on the top / the bottom / every layer (a via): True if it clears
        every other net. Unless in_pad, a via stays off ground pads too (it would wick their solder away)."""
        import math
        for net_, (x0, y0, x1, y1), f, k, ref, num, smd in self.pads:
            if top is not None and not (f if top else k):
                continue
            if (ref, num) == own or (in_pad and (num == "" or ref.endswith("~"))):
                continue
            g = r + (0.2 if net_ != net else (-10 if (in_pad or top is not None) else 0.1))
            if x0 - g < x < x1 + g and y0 - g < y < y1 + g:
                return False
        for net_, f, x0, y0, x1, y1, hw in self.segs:
            if net_ != net and (top is None or top == f) and self.seg_d(x, y, x0, y0, x1, y1) < hw + r + 0.2:
                return False
        for net_, vx, vy, vr in self.vias:
            d_ = math.hypot(x - vx, y - vy)
            if top is None and d_ < vr + r + 0.25:
                return False
            if top is not None and net_ != net and d_ < vr + r + 0.2:
                return False
        return True

    def via(self, x, y, net="GND"):
        pcbgen.via(x, y, net)
        self.vias.append((net, x, y, 0.3))


MISSED = {}   # (net, ref, pad) -> (x, y, layer): the plane nets' pads with no via of their own yet


def _inside(pts, x, y):
    n, c_ = len(pts), False
    for k in range(n):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c_ = not c_
    return c_


def in_plane(net, x, y, m=0.5):
    """A via of this net at x, y lands well inside its own part of the split power plane (In3)? Ground: anywhere."""
    pts = {"5V": PLANE_5V, "3V3": PLANE_3V3}.get(net)
    return pts is None or all(_inside(pts, x + dx, y + dy) for dx in (-m, 0, m) for dy in (-m, 0, m))


def plane_plan(hand, net="GND", twice=()):
    """Every pad of a net that has a plane (ground on In1, 5 V on In2) to it, planned while there is room: a via in
    the big thermal pads, a via beside each small pad and a short track to it; two for the pads in `twice`.
    Returns the vias and the tracks."""
    import math
    cu = Copper()
    vias, tracks, missed = [], [], []
    for x, y in hand:
        if cu.clear(x, y, 0.3, in_pad=True, net=net):
            cu.vias.append((net, x, y, 0.3))
            vias.append((x, y))
    for net_, (x0, y0, x1, y1), f, k, ref, num, smd in list(cu.pads):
        if net_ != net or not smd or ref in ("JL", "JR") or ref.endswith("~") or (ref == "U1" and int(num) > 43):
            continue
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if any(v[0] == net and x0 - 0.3 <= v[1] <= x1 + 0.3 and y0 - 0.3 <= v[2] <= y1 + 0.3 for v in cu.vias):
            continue
        want = 2 if ref in twice else 1

        def path_ok(vx, vy):
            steps = max(2, int(math.hypot(vx - cx, vy - cy) / 0.1))
            return all(cu.clear(cx + (vx - cx) * i / steps, cy + (vy - cy) * i / steps, 0.125, top=f, own=(ref, num), net=net)
                       for i in range(steps + 1))

        spot = next(((v[1], v[2]) for v in cu.vias if v[0] == net and math.hypot(v[1] - cx, v[2] - cy) < 1.6 and path_ok(v[1], v[2])), None) if want == 1 else None
        got = 1 if spot else 0
        if spot:
            tracks.append((f, cx, cy, *spot))
            cu.segs.append((net, f, cx, cy, *spot, 0.125))
        for rr in [0.6 + 0.1 * i for i in range(16)]:
            for a_ in range(24):
                if got >= want:
                    break
                vx, vy = cx + rr * math.cos(a_ * math.pi / 12), cy + rr * math.sin(a_ * math.pi / 12)
                if cu.room(vx, vy) and in_plane(net, vx, vy) and cu.clear(vx, vy, 0.3, net=net) and path_ok(vx, vy):
                    cu.vias.append((net, vx, vy, 0.3))
                    vias.append((vx, vy))
                    tracks.append((f, cx, cy, vx, vy))
                    cu.segs.append((net, f, cx, cy, vx, vy, 0.125))
                    got += 1
        if not got:
            missed.append(ref + "." + num)
            MISSED[(net, ref, num)] = (cx, cy, "F" if f else "B")
        else:
            MISSED.pop((net, ref, num), None)
    print(f"{net}: {len(vias)} vias, {len(tracks)} pad tracks; pads left without: {missed}")
    return vias, tracks


def widen():
    """The power nets' tracks, as wide as each has room for: the router laid them at 0.4 or necked down to get
    through. A via is still one 0.3 hole."""
    import math
    want = {"VBAT": 1.2, "BAT_N": 1.2, "MOT_A": 1.2, "MOT_B": 1.2, "SW": 0.8, "5V": 0.6, "VTX": 0.6, "3V3": 0.4, "VLDO": 0.4,
            "VBUS": 0.4, "GND": 0.3}
    cu = Copper()
    trs = [t_ for t_ in pcbgen.board.GetTracks() if not isinstance(t_, pcbnew.PCB_VIA)]
    geo = [(t_.GetNetname(), LAYER_KEY[t_.GetLayer()], pcbnew.ToMM(t_.GetStart().x), pcbnew.ToMM(t_.GetStart().y),
            pcbnew.ToMM(t_.GetEnd().x), pcbnew.ToMM(t_.GetEnd().y)) for t_ in trs]
    wid = [pcbnew.ToMM(t_.GetWidth()) for t_ in trs]

    def fits(i, w):
        n, l_, x0, y0, x1, y1 = geo[i]
        steps = max(1, int(math.hypot(x1 - x0, y1 - y0) / 0.05))
        pts = [(x0 + (x1 - x0) * k / steps, y0 + (y1 - y0) * k / steps) for k in range(steps + 1)]
        for x, y in pts:
            if not (0.3 + w / 2 < x < W - 0.3 - w / 2 and ANT + w / 2 < y < H - 0.3 - w / 2):
                return False
        for net_, (bx0, by0, bx1, by1), f, k, ref, num, smd in cu.pads:
            if net_ == n or ref.endswith("~") or (l_ == "F" and not f) or (l_ == "B" and not k) or (l_ == "I" and smd):
                continue
            g = w / 2 + (0.3 if not smd and net_ == "" else CLR) + 0.01
            for x, y in pts:
                if bx0 - g < x < bx1 + g and by0 - g < y < by1 + g:
                    return False
        for j, (n2, l2, a0, b0, a1, b1) in enumerate(geo):
            if j != i and n2 != n and l2 == l_ and _seg_seg((x0, y0), (x1, y1), (a0, b0), (a1, b1)) < w / 2 + wid[j] / 2 + CLR + 0.01:
                return False
        for n2, vx, vy, vr in cu.vias:
            if n2 != n and _seg_seg((x0, y0), (x1, y1), (vx, vy), (vx, vy)) < w / 2 + VIA_R + CLR + 0.01:
                return False
        return True

    grew = {}
    for i, t_ in enumerate(trs):
        n = geo[i][0]
        if n not in want:
            continue
        for w in (1.2, 1.0, 0.8, 0.6, 0.5, 0.4, 0.3, 0.25):
            if w <= want[n] and w > wid[i] + 0.01 and fits(i, w):
                wid[i] = w
                t_.SetWidth(mm(w))
                grew[n] = grew.get(n, 0) + 1
                break
    thin = {}
    for i in range(len(trs)):
        n = geo[i][0]
        if n in want and n != "GND":
            L = math.hypot(geo[i][4] - geo[i][2], geo[i][5] - geo[i][3])
            thin.setdefault(n, {}).setdefault(round(wid[i], 2), 0.0)
            thin[n][round(wid[i], 2)] += L
    print("widened:", grew)
    for n in sorted(thin):
        print("   ", n, {w: round(L, 1) for w, L in sorted(thin[n].items())}, "(width: mm of track)")


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# The battery's and the motor's current: copper poured over the routed tracks wherever there is room, and vias in
# rows where two layers of it overlap. The tracks stay under it, so nothing depends on a pour holding together.
# In2 is the 5 V plane: these only take the middle of it, where no 5 V copper reaches anyway.
_VB = [(12.0, 23.6), (19.9, 23.6), (19.9, 35.6), (13.3, 35.6), (13.3, 25.3), (12.0, 25.3)]
POURS = [("MOT_A", "B", _rect(1.7, 25.8, 6.2, 35.6)), ("MOT_A", "F", _rect(1.7, 25.8, 6.2, 35.6)),
         ("MOT_B", "B", _rect(9.6, 25.5, 12.9, 35.6)),
         ("MOT_B", "F", _rect(11.3, 25.55, 13.0, 27.4)),
         ("VBAT", "B", _VB),
         ("VBAT", "F", [(11.4, 24.0), (17.3, 24.0), (17.3, 27.3), (13.2, 27.3), (13.2, 25.45), (11.4, 25.45)]),
         ("BAT_N", "B", _rect(20.6, 30.6, 23.3, 35.6)), ("BAT_N", "F", _rect(20.0, 30.6, 23.3, 35.6)),
         # the same again inside, on In2, round whatever signals pass there
         ("VBAT", "I", _VB),
         # the buck's output: the inductor's 5 V end, poured on the top and stitched down to the 5 V plane ("P")
         ("5V", "F", _rect(17.0, 21.0, 23.3, 23.3)), ("5V", "P", None)]
# In3 is the power plane, split: 5 V down the right side (the buck, its caps, U6) with an arm across to the cable's
# 5 V pins; 3V3 has the rest, in one piece round it
PLANE_5V = [(16.6, 12.0), (23.7, 12.0), (23.7, 31.0), (16.6, 31.0), (16.6, 22.6), (8.1, 22.6), (8.1, 19.0), (16.6, 19.0)]
PLANE_3V3 = [(0.3, 0.3), (23.7, 0.3), (23.7, 11.7), (16.3, 11.7), (16.3, 18.7), (7.8, 18.7), (7.8, 22.9), (16.3, 22.9),
             (16.3, 31.3), (23.7, 31.3), (23.7, 35.7), (0.3, 35.7)]
PLANE_Z = {}                     # net -> its zone on In3
POWER_VIAS = set()


def pour_power():
    import math
    lay_ = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I": pcbnew.In2_Cu, "P": pcbnew.In3_Cu}
    zs = []
    for net_, l_, pts in POURS:
        if l_ == "P":                                # the plane is there already
            zs.append((net_, lay_[l_], PLANE_Z[net_], PLANE_5V))
            continue
        z = pcbnew.ZONE(pcbgen.board)
        z.SetLayer(lay_[l_])
        z.SetNet(pcbgen.net(net_))
        z.SetAssignedPriority(3)                     # over the ground pours and the 5 V plane
        o = z.Outline()
        o.NewOutline()
        for x, y in pts:
            o.Append(mm(x), mm(y))
        z.SetLocalClearance(mm(POUR_CLEAR))
        z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)   # until the vias are in: they are what joins the pieces
        pcbgen.board.Add(z)
        zs.append((net_, lay_[l_], z, pts))
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    cu = Copper()
    ring = [(0.3 * math.cos(a * math.pi / 4), 0.3 * math.sin(a * math.pi / 4)) for a in range(8)]
    n = {}
    for net_ in sorted({p[0] for p in POURS}):
        mine = [(l_, z) for n_, l_, z, _ in zs if n_ == net_]
        xs = [q_[0] for n_, _, _, pts in zs if n_ == net_ for q_ in pts]
        ys = [q_[1] for n_, _, _, pts in zs if n_ == net_ for q_ in pts]
        y = min(ys) + 0.3
        while y < max(ys):
            x = min(xs) + 0.3
            while x < max(xs):
                # the hole's ring on the net's own copper on two layers or more, and clear of everything else
                on = sum(1 for l_, z in mine if all(z.HitTestFilledArea(l_, pcbgen.pt(x + dx, y + dy), 0) for dx, dy in ring))
                if (on >= 2 and not os.environ.get("NO_EXTRA_VIAS") and 0.8 < x < W - 0.8 and y < H - 0.7 and cu.clear(x, y, 0.25, in_pad=True, net=net_)
                        # under Q1's tab fewer, further apart: every hole there takes solder from its joint
                        and all(math.hypot(x - v[1], y - v[2]) > (1.15 if net_ == "BAT_N" else 0.7) for v in cu.vias)
                        # not under the USB-C's shell: only solder mask between a via and the shell there
                        and not (7.4 < x < 16.6 and y > 28.9)
                        # in the battery's - pad, Q1's tab above it and the inductor's pad, but in no other pad: it
                        # would take the solder (W1 and W4 have the USB-C's shell or Q1's gate right above them)
                        and not any(n_ == net_ and ref not in ("W2", "L1") and (ref, num) != ("Q1", "5") and num != ""
                                    and b_[0] - 0.35 < x < b_[2] + 0.35 and b_[1] - 0.35 < y < b_[3] + 0.35
                                    for n_, b_, f, k, ref, num, smd in cu.pads)):
                    cu.via(x, y, net_)
                    POWER_VIAS.add((round(x, 3), round(y, 3)))
                    n[net_] = n.get(net_, 0) + 1
                x += 0.2
            y += 0.2
    for _, _, z, _ in zs:
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    print("power pours, mm2:", {f"{n_} {pcbgen.board.GetLayerName(l_)}": round(z.GetFilledArea() / 1e12, 1) for n_, l_, z, _ in zs if l_ != pcbnew.In3_Cu})
    print("power vias added:", n)


def stitch():
    """Ground vias on a grid wherever there is still room after the routing: they tie the outer pours down."""
    import math
    cu = Copper()
    n = 0
    y = ANT + 0.8
    while y < H - 0.8:
        x = 1.0
        while x < W - 0.9:
            if any(min(q_[0] for q_ in pts) - 0.3 < x < max(q_[0] for q_ in pts) + 0.3
                   and min(q_[1] for q_ in pts) - 0.3 < y < max(q_[1] for q_ in pts) + 0.3 for _, l_, pts in POURS if l_ in "FB"):
                pass                                 # not through the battery's and the motor's copper
            elif cu.clear(x, y, 0.3) and all(math.hypot(x - v[1], y - v[2]) > 0.9 for v in cu.vias):
                cu.via(x, y)
                n += 1
            x += 0.5
        y += 0.5
    print("stitching vias:", n)


def solder_pad(ref, name, x, y, w, h):
    """A bare pad on the bottom for a wire: the battery, the motor."""
    m = pcbnew.FOOTPRINT(pcbgen.board)
    m.SetReference(ref)
    m.SetValue(name)
    m.SetFPID(pcbnew.LIB_ID("core", ref))
    m.SetPosition(pcbgen.pt(x, y))
    p = pcbnew.PAD(m)
    p.SetNumber("1")
    p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    p.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT)
    p.SetSize(pcbnew.VECTOR2I(mm(w), mm(h)))
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.B_Cu)
    ls.AddLayer(pcbnew.B_Mask)
    p.SetLayerSet(ls)
    p.SetPosition(pcbgen.pt(x, y))
    p.SetNet(pcbgen.net(name))
    m.Add(p)
    m.Reference().SetVisible(False)
    m.Value().SetVisible(False)
    pcbgen.board.Add(m)
    BOXES[ref] = ("B", (x - w / 2 - 0.2, y - h / 2 - 0.2, x + w / 2 + 0.2, y + h / 2 + 0.2))
    return m


BOXES = {}   # the hand-made footprints' room: ref -> (side, box)

# ---- top: the module, antenna end flush with the board's end -------------------------------------------
# ESP32-S3-MINI-1 (datasheet table 3): 4 IO0, 5-15 IO1-IO11 down the left, 16-25 IO12-IO21 along the bottom
# (23 / 24 are IO19 / IO20, the USB's D- / D+), 30 IO48, then up the right: 31 IO35, 34 IO38, 35 IO39, 36 IO40,
# 37 IO41, 39 TXD0 (IO43), 40 RXD0 (IO44), 45 EN.
# The GPIOs are NOT the main board's: each function is on the pin nearest where it goes, so the tracks do not
# cross (with the main board's numbers the board would not route). The firmware gets a pin table per board.
GPIO = {3: "3V3", 4: "BOOT",
        # left column, IO1-IO11: the cable's signals first, in the socket's order (it is right under them), then
        # the two analogue inputs (ADC1 is IO1-IO10 only) and the motor driver's pins, which are just below
        5: "WHEEL", 6: "SERVO", 7: "AUX", 8: "ESC_PWM", 9: "ESC_TLM", 10: "CRSF_RX", 11: "CRSF_TX", 12: "VBAT_ADC",
        13: "IPROPI", 14: "NFAULT", 15: "M_REV",
        # bottom row, IO12-IO21: the motor driver's first pin right below, the gyro under the module
        16: "M_FWD", 18: "IO_B", 20: "IMU_INT", 21: "SDA", 22: "SCL", 23: "USB_DM", 24: "USB_DP",
        # right column: what stays on the right. IO35 is free on the N8 module only (no PSRAM)
        31: "IR", 32: "STAT", 34: "LED_D", 35: "BTN_SENSE", 38: "VTX_EN", 39: "HOLD", 45: "EN"}
U1_NETS = {str(k): v for k, v in GPIO.items()}
for n in (1, 2, 42, 43, *range(46, 66)):
    U1_NETS[str(n)] = "GND"
place("Espressif", "ESP32-S3-MINI-1", "U1", "ESP32-S3-MINI-1-N8", W / 2, 13.21, 0, U1_NETS)
# beside the module: its decoupling by the 3V3 pin on the left, EN's pull-up and delay and the status LED on the right
c("C21", "10uF", 2.3, 7.4, 180, "3V3", "GND", C0603, side="F")   # 3V3 towards the module's pin, ground outward
c("C22", "100nF", 2.3, 8.8, 180, "3V3", "GND", side="F")
r("R30", "10k", 21.9, 7.0, 0, "3V3", "EN", side="F")
c("C23", "1uF", 21.9, 8.2, 0, "EN", "GND", side="F")
# red: about 1.9 V, 1.4 mA from 3.3 V through R31 (the green one first fitted here needs 3.3 V and stayed dark)
place("LED_SMD", "LED_0603_1608Metric", "D7", "red", 21.9, 20.4, 0, {"1": "GND", "2": "STAT_A"})
r("R31", "1k", 21.9, 18.85, 0, "STAT", "STAT_A", side="F")

# ---- top, behind the module: the motor driver, the buck ----------------------------------------------
# DRV8874, PWM mode, as on the main board (../PLAN.md); here nFAULT (4) and IPROPI (6) reach the S3 too.
# ITRIP = 3.3 V / (450 uA/A x 2.2k) = 3.3 A
DX, DY = 8.2, 24.2   # the inputs on the left, under the module's left column and its first bottom pin; VM and the
                     # charge pump on the right, their caps beside them
place("Package_SO", "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm", "U5", "DRV8874PWPR", DX, DY, 0, {
    "1": "M_FWD", "2": "M_REV", "3": "3V3", "4": "NFAULT", "5": "3V3", "6": "IPROPI", "7": "GND", "8": "MOT_A",
    "9": "GND", "10": "MOT_B", "11": "VBAT", "12": "VCP", "13": "CPH", "14": "CPL", "15": "GND", "16": "3V3",
    "17": "GND"})
# LMR51430: 1 GND, 2 SW, 3 VIN, 4 FB, 5 EN, 6 CB; 5.0 V = 0.6 V x (1 + 22k / 3k)
place("Package_TO_SOT_SMD", "SOT-23-6", "U4", "LMR51430XDDCR", 19.2, 24.3, 0,
      {"1": "GND", "2": "SW", "3": "VBAT", "4": "FB", "5": "EN_SW", "6": "CB"}, side="B")   # under its inductor
c("C1", "10uF", 15.05, 24.3, 270, "VBAT", "GND", C0805)   # each end facing its pin of U4: VIN (3), GND (1)
c("C27", "100nF", 16.6, 24.3, 270, "VBAT", "GND")        # the high-frequency one the datasheet asks for, nearest the pins
# with the buck off for want of a battery (USB only), HOLD would lift EN above VIN: clamped to VIN. A 1N4148, not a
# Schottky: a Schottky's leakage from the battery into R16 (100k) could switch the buck on by itself when hot
d("D8", "1N4148WS", 22.4, 24.3, "VBAT", "EN_SW", 90)
place("Inductor_SMD", "L_Changjiang_FXL0420", "L1", "4.7uH", 19.8, 24.4, 90, {"1": "SW", "2": "5V"})
c("C5", "100nF", 19.2, 26.75, 180, "CB", "SW")
r("R5", "3k", 20.5, 21.9, 0, "FB", "GND")
r("R3", "22k", 18.4, 21.9, 0, "5V", "FB")
# either side of the USB-C: the motor driver's caps and the regulator on the left, the 5 V caps and Q1 on the right
place("Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "J1", "USB-C", W / 2, 32.5, 0, {
    "A1": "GND", "B12": "GND", "B1": "GND", "A12": "GND", "B4": "VBUS", "A9": "VBUS", "A4": "VBUS", "B9": "VBUS",
    "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM", "SH": "GND"})
c("C15", "22uF 25V", 16.2, 23.85, 90, "VBAT", "GND", C1206, side="F")
c("C16", "100nF", 13.9, 26.4, 180, "VBAT", "GND", side="F")   # on VM; 2S only, 8.4 V
c("C18", "100nF", 14.3, 24.85, 90, "VBAT", "VCP", side="F")
c("C19", "22nF", 13.0, 23.4, 90, "CPH", "CPL", side="F")
r("R26", "2.2k", 3.3, 25.66, 90, "GND", "IPROPI", side="F")
# 3V3 from the board's 5 V or the USB's VBUS, a diode each (D1, D2 on the bottom): USB alone runs the S3
place("Package_TO_SOT_SMD", "SOT-23-5", "U3", "AP2112K-3.3", 4.5, 34.05, 0, {"1": "VLDO", "2": "GND", "3": "VLDO", "5": "3V3"})
c("C3", "22uF", 18.5, 29.15, 90, "5V", "GND", C0805, side="F")
c("C4", "22uF", 20.6, 29.15, 90, "5V", "GND", C0805, side="F")
# the reverse guard, as on the main board: drain to the battery's negative, source to ground, R1 from the battery to
# its gate. 2S only (the gate takes 20 V), so no clamp on the gate
place("Package_SON", "Diodes_PowerDI3333-8", "Q1", "DMN3008SFG-7", 20.0, 33.2, 0,
      {"1": "GND", "2": "GND", "3": "GND", "4": "Q1G", "5": "BAT_N"})

# ---- bottom: everything low ---------------------------------------------------------------------------
# the VTX's switch and the IR driver, behind the antenna
# F1: a resettable fuse ahead of Q2. The VTX's two pins on the cable lie between ground pins at 0.5 mm; without it a
# skewed cable or a solder bridge is the battery shorted through Q2. R33 (the button's feed) hangs on it too
place("Fuse", "Fuse_0805_2012Metric", "F1", "1.1A PTC", 22.7, 15.83, 90, {"1": "VBAT", "2": "VTX_F"}, side="B")
q("Q2", "AO3401", 11.1, 23.35, "Q2G", "VTX_F", "VTX")
q("Q3", "AO3400", 19.4, 8.7, "Q3G", "GND", "Q2G", 180)   # its drain inward, towards Q2
r("R2", "100k", 13.65, 21.55, 90, "Q2G", "VTX_F")
r("R7", "100k", 22.5, 9.3, 0, "Q3G", "GND")
r("R4", "1k", 22.5, 8.1, 180, "VTX_EN", "Q3G")
r("R8", "100k", 17.0, 18.4, 0, "IR", "GND")
r("R6", "33", 16.3, 20.2, 0, "IR_A", "5V", "R_0805_2012Metric")
q("Q4", "AO3400", 20.2, 19.3, "IR", "GND", "IR_K")
# the gyro, in the middle of the board, away from the motor driver and the buck; pins as on the main board
place("Package_LGA", "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "U2", "LSM6DSV16X", 13.1, 13.2, 0, {
    "1": "GND", "2": "GND", "3": "GND", "4": "IMU_INT", "5": "3V3", "6": "GND", "7": "GND", "8": "3V3",
    "12": "3V3", "13": "SCL", "14": "SDA"}, side="B")
# its two caps at its supply pins: C12 above VDDIO (5), C13 beside VDD (8); the pull-ups on the other side
c("C12", "100nF", 12.9, 10.9, 0, "3V3", "GND")
c("C13", "100nF", 15.9, 12.45, 0, "3V3", "GND")
# In the EasyEDA version (jlceda/) these two sit below C13 instead, at (15.6, 14.3) and (16.6, 14.3): here on the left
# they did not get in Freerouting's way, there they walled the cable's pins in. JLC_R9R10=1 puts them there, for
# building a trial board from that version's tracks (ROUTES_JSON)
if os.environ.get("JLC_R9R10"):
    r("R9", "4.7k", 15.58, 14.3, 270, "3V3", "SCL")
    r("R10", "4.7k", 16.62, 14.3, 270, "3V3", "SDA")
else:
    r("R9", "4.7k", 9.9, 12.6, 0, "3V3", "SCL")        # the pull-ups on the left, where the caps were
    r("R10", "4.7k", 9.9, 13.8, 0, "3V3", "SDA")        # SDA's the lower one: its pin (14) is the nearer
# the lights' level shifter (74AHCT1G125: 1 /OE, 2 A, 3 GND, 4 Y, 5 VCC), 5 V logic out from the S3's 3.3 V
place("Package_TO_SOT_SMD", "SOT-353_SC-70-5", "U6", "74AHCT1G125", 20.2, 15.6, 180,
      {"1": "GND", "2": "LED_D", "3": "GND", "4": "LED_Y", "5": "5V"}, side="B")
c("C24", "100nF", 20.0, 13.6, 0, "5V", "GND")
r("R32", "100", 17.4, 16.2, 180, "LED_Y", "LED")
r("R40", "100k", 22.6, 13.45, 0, "LED_D", "GND")   # U6's input floats while the S3 is in reset
# inputs from outside, which may swing to 5 V: a resistor each into the S3's pin; nFAULT's pull-up; BOOT's pad
r("R37", "10k", 2.3, 19.2, 0, "3V3", "NFAULT", side="F")
r("R38", "4.7k", 2.3, 14.0, 0, "ESC_TLM_IN", "ESC_TLM", side="F")   # 4.7k: 0.3 mA into the pin's clamp at 5 V
r("R39", "4.7k", 2.3, 10.6, 180, "WHEEL", "WHEEL_IN", side="F")   # WHEEL towards the module's pin
place("TestPoint", "TestPoint_Pad_1.0x1.0mm", "TP1", "BOOT", 2.3, 12.3, 0, {"1": "BOOT"})
# the power button, as on the main board, plus R33 at the battery end and R34 between D5 and EN
q("Q6", "AO3400", 13.0, 17.4, "BTN", "GND", "BTN_SENSE")
d("D4", "1N4148WS", 10.6, 20.2, "EN_SW", "BTN")
d("D5", "B5819WS", 21.8, 11.8, "EN_HOLD", "HOLD")
r("R28", "10k", 13.4, 19.9, 180, "BTN", "GND")   # as on the main board; with R33: BTN = 0.82 x VBAT
r("R16", "100k", 21.2, 26.75, 0, "EN_SW", "GND")
c("C20", "100nF", 21.2, 27.95, 0, "EN_SW", "GND")
r("R33", "2.2k", 10.0, 18.5, 180, "VTX_F", "BTN_A")   # its BTN_A end straight in from the cable's pin
r("R34", "22k", 18.4, 11.8, 0, "EN_HOLD", "EN_SW")
# the battery divider, as on the main board: x 22 / 122, 1.51 V at 8.4 V; Q1's gate
r("R14", "100k", 2.3, 15.5, 0, "VBAT", "VBAT_ADC", side="F")
r("R15", "22k", 2.3, 16.7, 180, "VBAT_ADC", "GND", side="F")   # ground outward: a via fits by the edge
c("C11", "100nF", 2.3, 17.9, 180, "VBAT_ADC", "GND", side="F")
r("R1", "10k", 14.3, 28.2, 0, "VBAT", "Q1G")   # at the edge of the battery's pour; its gate line stays off Q1's tab
# 5 V and the USB's VBUS into the regulator, the USB's CC resistors, the regulator's caps
d("D1", "B5819WS", 1.4, 29.2, "VLDO", "5V", 90, side="F")
d("D2", "B5819WS", 3.55, 29.2, "VLDO", "VBUS", 90, side="F")
r("R35", "5.1k", 5.6, 29.3, 180, "CC1", "GND", side="F")   # on the top beside the USB-C, not in the battery pour's way
r("R36", "5.1k", 5.6, 30.4, 180, "CC2", "GND", side="F")
c("C25", "1uF", 1.6, 31.6, 0, "VLDO", "GND", side="F")
c("C26", "1uF", 5.4, 31.6, 0, "3V3", "GND", side="F")
# under the motor driver: left bare for its thermal vias and the ground pour
# the battery and the motor, either side of the USB-C's legs
solder_pad("W3", "MOT_A", 2.75, 33.3, 2.1, 4.6)
solder_pad("W4", "MOT_B", 11.2, 33.3, 2.1, 4.6)   # between the USB-C's legs: OUT2 is on the driver's right
# the battery's two 1.4 mm apart (they were 0.4: a solder bridge there is a dead short), W1 1.0 from the USB-C's leg
solder_pad("W1", "VBAT", 18.8, 33.3, 2.0, 4.6)
solder_pad("W2", "BAT_N", 22.2, 33.3, 2.0, 4.6)

JROT = int(os.environ.get('JROT', 90))
JX, JY = 1.0, 16.9   # the cable's socket on the bottom, its mouth to the left edge, its pins under the module
place("Connector_FFC-FPC", "Hirose_FH12-30S-0.5SH_1x30-1MP_P0.50mm_Horizontal", "J2", "FH12S-30S-0.5SH(55)", JX + 4.5, JY, JROT,
      {**{str(k + 1): n for k, n in enumerate(CABLE) if n}, "MP": "GND"}, side="B")


def boxes():
    out = dict(BOXES)
    for m in pcbgen.board.GetFootprints():
        ref = m.GetReference()
        if ref in out:
            continue
        side = "B" if m.IsFlipped() else "F"
        b = m.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd).BBox()
        out[ref] = (side, tuple(pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())))
    return out


def hit(a, b):
    return a[0] < b[2] - 0.01 and b[0] < a[2] - 0.01 and a[1] < b[3] - 0.01 and b[1] < a[3] - 0.01


def check():
    for m in pcbgen.board.GetFootprints():
        if m.GetReference() == "J1" and not USB_HOLES:
            for p in m.Pads():
                if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                    b = p.GetBoundingBox()
                    USB_HOLES.append((pcbnew.ToMM(b.GetLeft()) - 0.4, pcbnew.ToMM(b.GetTop()) - 0.4,
                                      pcbnew.ToMM(b.GetRight()) + 0.4, pcbnew.ToMM(b.GetBottom()) + 0.4))
    bb = boxes()
    bad = []
    refs = sorted(bb)
    for i, a in enumerate(refs):
        sa, A = bb[a]
        for b in refs[i + 1:]:
            sb, B = bb[b]
            if sa == sb and hit(A, B):
                bad.append(f"{a} over {b} ({sa})")
        if a == "U1":
            continue                              # the module's antenna end is meant to sit in the antenna's room
        if A[0] < EDGE - 0.01 or A[2] > W - EDGE + 0.01:
            bad.append(f"{a} off the side: x {A[0]:.2f}..{A[2]:.2f}")
        if A[1] < ANT - 0.01:
            bad.append(f"{a} in the antenna's room: y {A[1]:.2f}")
        if A[3] > H + 0.01 and a != "J1":
            bad.append(f"{a} off the end: y {A[3]:.2f}")
        if sa == "B" and a[0] != "W" and A[3] > PADS_Y - 0.01:
            bad.append(f"{a} by the wires' pads: y {A[3]:.2f}")
        if sa == "B" and any(hit(A, h_) for h_ in USB_HOLES):
            bad.append(f"{a} on the USB-C's legs")
    area = {"F": 0.0, "B": 0.0}
    for ref, (s, A) in bb.items():
        area[s] += (A[2] - A[0]) * (min(A[3], H) - A[1])
    print(f"{len(bb)} parts; courtyards: top {area['F']:.0f} mm2, bottom {area['B']:.0f} mm2; board {W:g} x {H:g} = {W * H:.0f} mm2")
    print("\n".join(bad) if bad else "no overlaps")
    if os.environ.get("BOXES"):
        for ref in os.environ["BOXES"].split(","):
            print("  ", ref, bb[ref][0], [round(v, 2) for v in bb[ref][1]])
    return not bad


# 0.4 is as wide as the DRV8874's 0.65 pitch pins take; a real layout widens the power tracks away from the pins
# Clearances are JLC's own rule deck as EasyEDA Pro ships it ("JLCPCB Capability (Multiple Layers Board)"): 6 mil
# (0.1524) between tracks, pads and vias, 10 mil (0.254) from a pour to anything else. Checked there 2026-11-25.
CLEAR = 0.155
POUR_CLEAR = 0.26
CLASSES = [("PWR", 0.4, CLEAR, ["VBAT", "BAT_N", "SW", "5V", "MOT_A", "MOT_B", "VTX", "VTX_F"]),
           ("LOGIC_PWR", 0.25, CLEAR, ["3V3", "VLDO", "VBUS", "IR_A", "IR_K"])]


# ---- the finisher: what the autorouter leaves, routed on a grid ---------------------------------------------
GRID = 0.05
PLANES = ("GND", "5V", "3V3")    # these have a plane inside: their pads get vias to it, the router leaves them alone
CLR = 0.16                       # the grid router's, on a 0.05 grid: at least CLEAR
WIDTH = {n: w for _, w, _, nets in [("PWR", 0.4, 0, ["VBAT", "BAT_N", "SW", "5V", "MOT_A", "MOT_B", "VTX", "VTX_F"]),
                                    ("LOGIC_PWR", 0.25, 0, ["3V3", "VLDO", "VBUS", "IR_A", "IR_K"])] for n in nets}
VIA_R = 0.25


LAYER_KEY = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B", pcbnew.In2_Cu: "I"}
KEY_LAYER = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I": pcbnew.In2_Cu}


class Maps:
    """Who may put copper where. One map per layer and track width, one for vias: a cell holds 0 (free), a net's
    number (only that net's copper is within reach, so only that net may pass) or -1 (nobody). Two sets: `hard`
    is the pads, the keepouts and the ground vias, which never move; `soft` is that plus the routes so far, which
    a route may push through at a cost (the pushed routes are then taken up and routed again). Plain lists:
    KiCad's Python has no numpy."""

    def __init__(self, fixed_all=False):
        """fixed_all: every track on the board never moves; otherwise only ground's (the rest come as routes)."""
        self.nx, self.ny = int(round(W / GRID)) + 1, int(round(H / GRID)) + 1
        self.ids = {}
        self.hws = (0.075, 0.125, 0.2)
        # three layers to route on: the top, the bottom, and In2 inside (the 5 V pour there fills round the tracks);
        # In1 stays all ground
        self.hard = {(l_, hw): [[0] * self.nx for _ in range(self.ny)] for l_ in "FBI" for hw in self.hws}
        self.hard["v"] = [[0] * self.nx for _ in range(self.ny)]
        self.discs = {}
        self.boxes = []                              # (net, box, on top, on bottom): a route may start anywhere in its pad
        e, ea, es = int(round(0.5 / GRID)), int(round((ANT + 0.3) / GRID)), int(round(0.5 / GRID))
        for key, m_ in self.hard.items():
            # the edge pads' strips: no vias; nothing on the bottom
            side = es if (key == "v" or key[0] != "F") else e
            for y in range(self.ny):
                row = m_[y]
                if y < ea or y >= self.ny - e:
                    row[:] = [-1] * self.nx
                else:
                    row[:side] = [-1] * side
                    row[-side:] = [-1] * side
        for m in pcbgen.board.GetFootprints():
            for p in m.Pads():
                b = p.GetBoundingBox()
                box = [pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())]
                f, k = p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu)
                if not f and not k:                  # an unplated hole
                    f = k = True
                if p.GetNumber() == "" and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                    continue                         # the paste windows inside a thermal pad: part of that pad
                ref = m.GetReference()
                self.pad(p.GetNetname(), box, f, k, hole=p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD,
                         npth=p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH,
                         own_via=ref[0] == "W" or (ref, p.GetNumber()) == ("Q1", "5"))
                # a pin's way out is its own: 0.6 mm past each end of a long pad of a many-pinned part, where
                # another net's track would otherwise run along the row and wall the pins in
                w_, h_ = box[2] - box[0], box[3] - box[1]
                if p.GetNetname() and p.GetNetname() != "GND" and m.GetPadCount() >= 5 and max(w_, h_) > 1.3 * min(w_, h_):
                    g_ = 0.6 if ref in ("U1", "J1") else 0.3
                    ext = [box[0] - g_, box[1], box[2] + g_, box[3]] if w_ > h_ else [box[0], box[1] - g_, box[2], box[3] + g_]
                    mid = [(ext[0] + ext[2]) / 2, (ext[1] + ext[3]) / 2]
                    thin = ([ext[0], mid[1] - 0.05, ext[2], mid[1] + 0.05] if w_ > h_ else [mid[0] - 0.05, ext[1], mid[0] + 0.05, ext[3]])
                    i_ = self.nid(p.GetNetname())
                    for hw in self.hws:
                        for l_, on in (("F", f), ("B", k)):
                            if on:
                                self._rect(self.hard[(l_, hw)], thin, CLR + hw + GRID / 2, i_)
        for t_ in pcbgen.board.GetTracks():          # what is on the board already: the ground vias and their tracks
            if not fixed_all and t_.GetNetname() not in PLANES:
                continue
            if isinstance(t_, pcbnew.PCB_VIA):
                self.via(self.hard, t_.GetNetname(), pcbnew.ToMM(t_.GetPosition().x), pcbnew.ToMM(t_.GetPosition().y))
            else:
                a_, b_ = t_.GetStart(), t_.GetEnd()
                self.seg(self.hard, t_.GetNetname(), LAYER_KEY[t_.GetLayer()], pcbnew.ToMM(a_.x), pcbnew.ToMM(a_.y),
                         pcbnew.ToMM(b_.x), pcbnew.ToMM(b_.y), pcbnew.ToMM(t_.GetWidth()) / 2)
        for r_ in PRE:
            for l_, pts in r_["runs"]:
                for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                    self.seg(self.hard, r_["net"], l_, x0, y0, x1, y1, r_["w"] / 2)
            for x, y in r_["vias"]:
                self.via(self.hard, r_["net"], x, y)
        self.reset([])

    def reset(self, routes):
        self.soft = {k: [row[:] for row in m_] for k, m_ in self.hard.items()}
        for r_ in routes:
            self.add(r_)

    def add(self, r_):
        for top, pts in r_["runs"]:
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                self.seg(self.soft, r_["net"], top, x0, y0, x1, y1, r_["w"] / 2)
        for x, y in r_["vias"]:
            self.via(self.soft, r_["net"], x, y)

    def nid(self, name):
        if not name:
            return -1
        return self.ids.setdefault(name, len(self.ids) + 1)

    def _span(self, arr, y, x0, x1, i):
        if y < 0 or y >= self.ny:
            return
        x0, x1 = max(0, x0), min(self.nx - 1, x1)
        row = arr[y]
        if i < 0:
            if x1 >= x0:
                row[x0:x1 + 1] = [-1] * (x1 - x0 + 1)
            return
        for x in range(x0, x1 + 1):
            c_ = row[x]
            if c_ == 0:
                row[x] = i
            elif c_ != i:
                row[x] = -1

    def _rect(self, arr, box, e, i):
        import math
        x0, y0 = int(math.ceil((box[0] - e) / GRID)), int(math.ceil((box[1] - e) / GRID))
        x1, y1 = int((box[2] + e) / GRID), int((box[3] + e) / GRID)
        for y in range(y0, y1 + 1):
            self._span(arr, y, x0, x1, i)

    def _disc(self, arr, x, y, r, i):
        import math
        key = round(r, 3)
        if key not in self.discs:
            n = int(r / GRID)
            self.discs[key] = [(dy, int(math.sqrt(r * r - (dy * GRID) ** 2) / GRID)) for dy in range(-n, n + 1)]
        cx, cy = int(round(x / GRID)), int(round(y / GRID))
        for dy, hx in self.discs[key]:
            self._span(arr, cy + dy, cx - hx, cx + hx, i)

    def pad(self, name, box, f, k, hole=False, npth=False, own_via=False):
        i = self.nid(name)
        if i > 0:
            self.boxes.append((i, box, f, k))
        for hw in self.hws:
            for l_, on in (("F", f), ("B", k), ("I", hole)):     # inside, only what goes through the board
                if on:
                    self._rect(self.hard[(l_, hw)], box, (0.3 if npth else CLR) + hw + GRID / 2, i)
        # a via stays off every pad, its own net's too (it would take the solder), and a hole's width off a hole;
        # but a wire's bare pad and Q1's tab take their own net's vias: that is how the current gets through
        if own_via:
            self._rect(self.hard["v"], box, VIA_R + CLR + GRID / 2, i)
        else:
            self._rect(self.hard["v"], box, VIA_R + (0.3 if hole else CLR) + GRID / 2, -1)

    def seg(self, maps, name, top, x0, y0, x1, y1, hw):
        import math
        i = self.nid(name)
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / (2 * GRID)))
        for s_ in range(n + 1):
            x, y = x0 + (x1 - x0) * s_ / n, y0 + (y1 - y0) * s_ / n
            for h2 in self.hws:
                self._disc(maps[(top, h2)], x, y, hw + CLR + h2 + GRID, i)
            self._disc(maps["v"], x, y, hw + CLR + VIA_R + GRID, i)

    def via(self, maps, name, x, y):
        i = self.nid(name)
        for h2 in self.hws:
            for l_ in "FBI":
                self._disc(maps[(l_, h2)], x, y, VIA_R + CLR + h2 + GRID / 2, i)
        self._disc(maps["v"], x, y, VIA_R + 0.3 + VIA_R + GRID / 2, -1)   # hole to hole

    def route(self, name, a, b, push=0.0, limit=400000, width=None, weight=None):
        """a, b: (x, y, layers), layers a string of F, B, I. push > 0: other routes may be crossed, at that cost
        a cell. Returns {net, runs: [(layer, [(x, y), ...])], vias, w}, or None."""
        import heapq
        i = self.nid(name)
        hw = (width or WIDTH.get(name, 0.15)) / 2
        hw = min(self.hws, key=lambda h: abs(h - hw))
        S = {l_: self.soft[(l_, hw)] for l_ in "FBI"}
        Hd = {l_: self.hard[(l_, hw)] for l_ in "FBI"}
        SV, HV = self.soft["v"], self.hard["v"]
        ax, ay, bx, by = (int(round(v / GRID)) for v in (a[0], a[1], b[0], b[1]))
        goals = {(bx, by, l_) for l_ in b[2]}
        starts = [(ax, ay, l_) for l_ in a[2]]
        free = goals | set(starts)                   # the ends are on the net's own copper,
        for x_, y_, ls in (a, b):                    # and so is the rest of the pad an end sits in
            for pi, bx_, f_, k_ in self.boxes:
                if pi == i and bx_[0] <= x_ <= bx_[2] and bx_[1] <= y_ <= bx_[3]:
                    for l_ in ls:
                        if (l_ == "F" and f_) or (l_ == "B" and k_) or (f_ and k_):
                            for yy in range(int((bx_[1] + hw) / GRID) + 1, int((bx_[3] - hw) / GRID) + 1):
                                for xx in range(int((bx_[0] + hw) / GRID) + 1, int((bx_[2] - hw) / GRID) + 1):
                                    free.add((xx, yy, l_))
        best, prev, heap = {}, {}, []
        for s_ in starts:
            best[s_] = 0.0
            heapq.heappush(heap, (0.0, 0.0, s_))
        D = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142))
        nx, ny = self.nx, self.ny
        done, n = None, 0
        while heap:
            f_, g_, cur = heapq.heappop(heap)
            if g_ > best.get(cur, 1e18):
                continue
            if cur in goals:
                done = cur
                break
            n += 1
            if n > limit:
                break
            x, y, top = cur
            o, oh = S[top], Hd[top]
            for dx, dy, c_ in D:
                X, Y = x + dx, y + dy
                if not (0 <= X < nx and 0 <= Y < ny):
                    continue
                c0 = o[Y][X]
                if c0 != 0 and c0 != i and (X, Y, top) not in free:
                    if not push:
                        continue
                    h0 = oh[Y][X]
                    if h0 != 0 and h0 != i:
                        continue
                    c_ += push * (weight.get(c0, 6.0) if weight else 1.0)   # dearer through a net that is costly to move
                if dx and dy:
                    m_ = oh if push else o
                    c1, c2 = m_[y][X], m_[Y][x]
                    if (c1 != 0 and c1 != i) or (c2 != 0 and c2 != i):
                        continue
                if top == "I":
                    c_ *= 3.5                        # dearer inside: every track there cuts the 5 V pour
                nxt, ng = (X, Y, top), g_ + c_
                if ng < best.get(nxt, 1e18):
                    best[nxt], prev[nxt] = ng, cur
                    ddx, ddy = abs(X - bx), abs(Y - by)
                    heapq.heappush(heap, (ng + 1.5 * (max(ddx, ddy) + 0.4142 * min(ddx, ddy)), ng, nxt))
            # a via goes through every layer, so it must clear all three wherever it is
            cost, cv = 40.0, SV[y][x]
            cs = [S[l_][y][x] for l_ in "FBI"]
            if not ((cv == 0 or cv == i) and all(c_ == 0 or c_ == i for c_ in cs)):
                if not push:
                    continue
                hv = HV[y][x]
                if not ((hv == 0 or hv == i) and all(Hd[l_][y][x] in (0, i) for l_ in "FBI")):
                    continue
                cost += 12 * push
            for l2 in "FBI":
                if l2 == top:
                    continue
                nxt, ng = (x, y, l2), g_ + cost
                if ng < best.get(nxt, 1e18):
                    best[nxt], prev[nxt] = ng, cur
                    ddx, ddy = abs(x - bx), abs(y - by)
                    heapq.heappush(heap, (ng + 1.5 * (max(ddx, ddy) + 0.4142 * min(ddx, ddy)), ng, nxt))
        self.last_n = n
        if not done:
            return None
        path = [done]
        while path[-1] in prev:
            path.append(prev[path[-1]])
        path.reverse()
        runs, vias, cur = [], [], [path[0]]
        for p_, q_ in zip(path, path[1:]):
            if p_[2] != q_[2]:
                runs.append((p_[2], cur))
                vias.append((p_[0] * GRID, p_[1] * GRID))
                cur = [q_]
            else:
                cur.append(q_)
        runs.append((path[-1][2], cur))
        out = []
        for top, cells in runs:
            pts = [cells[0]]
            for c0, c1, c2 in zip(cells, cells[1:], cells[2:]):
                if (c1[0] - c0[0], c1[1] - c0[1]) != (c2[0] - c1[0], c2[1] - c1[1]):
                    pts.append(c1)
            pts.append(cells[-1])
            if len(pts) > 1 and pts[0] != pts[-1]:
                out.append((top, [(x * GRID, y * GRID) for x, y, _ in pts]))
        return {"net": name, "runs": out, "vias": vias, "w": hw * 2}


def _seg_seg(a0, a1, b0, b1):
    import math

    def pd(p, q0, q1):
        dx, dy = q1[0] - q0[0], q1[1] - q0[1]
        L = dx * dx + dy * dy
        t_ = 0 if L == 0 else max(0, min(1, ((p[0] - q0[0]) * dx + (p[1] - q0[1]) * dy) / L))
        return math.hypot(p[0] - q0[0] - t_ * dx, p[1] - q0[1] - t_ * dy)

    def side(p, q, r_):
        return (q[0] - p[0]) * (r_[1] - p[1]) - (q[1] - p[1]) * (r_[0] - p[0])

    if side(a0, a1, b0) * side(a0, a1, b1) < 0 and side(b0, b1, a0) * side(b0, b1, a1) < 0:
        return 0.0
    return min(pd(a0, b0, b1), pd(a1, b0, b1), pd(b0, a0, a1), pd(b1, a0, a1))


LAID = set()
# Laid by hand before the routing and never moved. The DRV8874's nSLEEP (3) and VREF (5) are both 3V3, with nFAULT
# (4) between them: a via straight out of each, so that nFAULT can leave between the two
PRE = [{"net": "3V3", "w": 0.2, "runs": [("F", [(DX - 3.3, DY + dy), (DX - 4.1, DY + dy)])], "vias": [(DX - 4.1, DY + dy)]}
       for dy in (-0.975, 0.325)]
# The USB-C's D+ and D- have two pads each, interleaved (B7 A6 A7 B6 = D- D+ D- D+, 0.5 apart, y 27.73 to 29.18):
# D-'s two joined round the top of A6, D+'s two round the bottom of A7
# ... and the two vias joined on the bottom, straight, so the join does not go round nFAULT's way out on the top
PRE += [{"net": "3V3", "w": 0.2, "vias": [], "runs": [("B", [(DX - 4.1, DY - 0.975), (DX - 4.1, DY + 0.325)])]}]
# U6's two ground pins (1, 3) have LED_D (2) between them and no room for a via on either side: joined under its body
PRE += [{"net": "GND", "w": 0.15, "vias": [], "runs": [("B", [(20.7, 14.95), (20.2, 14.95), (20.2, 16.25), (20.7, 16.25)])]}]
# ... its ground on to C24's ground pad just above (which has a via), and its 5 V pin to C24's other pad and a via
PRE += [{"net": "GND", "w": 0.15, "vias": [], "runs": [("B", [(20.95, 14.95), (20.95, 14.3), (20.55, 13.75)])]},
        {"net": "5V", "w": 0.2, "vias": [(19.95, 12.7)], "runs": [("B", [(19.36, 14.9), (19.36, 14.2), (19.52, 13.75)]),
                                                                  ("B", [(19.52, 13.5), (19.95, 12.7)])]}]
# LED_Y from U6 to R32
PRE += [{"net": "LED_Y", "w": 0.15, "vias": [], "runs": [("B", [(18.95, 16.25), (17.88, 16.25)])]}]
# R26's ground end has no room for a via: to the DRV8874's own ground pin (7, IMODE) beside it
PRE += [{"net": "GND", "w": 0.2, "vias": [], "runs": [("F", [(3.45, 26.14), (4.0, 25.825), (DX - 3.3, DY + 1.625)])]}]
# the module's corner ground pad by IO11 / IO12 (pad 63): boxed in by the two rows; a via just outside the corner
PRE += [{"net": "GND", "w": 0.2, "vias": [(4.3, 21.0)], "runs": [("F", [(5.0, 20.3), (4.3, 21.0)])]}]
# ... and the one at the other end of the bottom row (pad 64), the same way
PRE += [{"net": "GND", "w": 0.2, "vias": [(19.9, 21.0)], "runs": [("F", [(19.0, 20.3), (19.9, 21.0)])]}]
# The regulator U3: VIN (1) and EN (3) are both VLDO with GND (2) between them. They are joined round the outside,
# and ground leaves the other way, under the body, to a via there
PRE += [{"net": "VLDO", "w": 0.2, "vias": [], "runs": [("F", [(2.9, 33.1), (2.4, 33.1), (2.4, 35.0), (2.9, 35.0)])]},
        {"net": "GND", "w": 0.25, "vias": [(4.5, 34.05)], "runs": [("F", [(3.9, 34.05), (4.5, 34.05)])]}]
# The cable's socket: 0.5 mm pitch leaves no room for a via beside a pin. Each ground pin runs straight in to a via
# of its own; the five 5 V pins are joined across their inner ends and share two vias
JPX = JX + 6.35                                      # the pins' centre line; they reach 0.65 either side
JPIN = {k + 1: JY + 7.25 - 0.5 * k for k in range(30)}   # pin -> y
PRE += [{"net": "GND", "w": 0.2, "vias": [(JPX + 1.1, JPIN[k + 1])], "runs": [("B", [(JPX + 0.5, JPIN[k + 1]), (JPX + 1.1, JPIN[k + 1])])]}
        for k, n in enumerate(CABLE) if n == "GND"]
# 5 V: a bar across the five pins' ends, and out along the lowest of them to two vias in the gap between the
# module's bottom row and the DRV8874's pad (the only place on the top they clear)
_v5 = sorted(JPIN[k + 1] for k, n in enumerate(CABLE) if n == "5V")
PRE += [{"net": "5V", "w": 0.3, "vias": [], "runs": [("B", [(JPX + 0.5, _v5[0]), (JPX + 0.5, _v5[-1])])]},
        {"net": "5V", "w": 0.3, "vias": [(JPX + dx, _v5[-1]) for dx in (1.35, 2.05)],
         "runs": [("B", [(JPX + 0.5, _v5[-1]), (JPX + 2.05, _v5[-1])])]}]
# D1's 5 V (the regulator's feed, by the left edge) is outside the 5 V part of the plane: inside on In2 to the
# cable's 5 V vias
PRE += [{"net": "5V", "w": 0.3, "vias": [(2.1, 28.15)], "runs": [("I", [(2.1, 28.15), (2.1, 21.9), (7.95, 21.9), (JPX + 1.35, _v5[-1])])]}]
# The DRV8874's ground pins (7, 9, 15): straight in to its ground pad, which has the vias
PRE += [{"net": "GND", "w": 0.25, "vias": [], "runs": [("F", [(DX + sx * 2.86, DY + dy), (DX + sx * 1.4, DY + dy)])]}
        for sx, dy in ((-1, 1.625), (1, 2.275), (1, -1.625))]
# The DRV8874's supply pin (11, VM): straight across to C18's battery end, where the battery's pour is
PRE += [{"net": "VBAT", "w": 0.55, "vias": [], "runs": [("F", [(DX + 2.86, DY + 0.975), (13.6, DY + 0.975), (14.3, 25.33)])]}]
# The USB-C's left VBUS pad (A4 / B9): the two CC lines pass right above it on their way in from their resistors and
# wall it in. A via of its own just above it, laid first; it goes on from there inside
PRE += [{"net": "VBUS", "w": 0.3, "vias": [(9.55, 27.2)], "runs": [("F", [(9.55, 28.0), (9.55, 27.2)])]}]
# The buck's input loop: C1 straight across to U4's VIN (3) and GND (1), 2.5 mm each
PRE += [{"net": "VBAT", "w": 0.5, "vias": [], "runs": [("B", [(15.05, 23.35), (18.06, 23.35)]), ("B", [(16.6, 23.82), (16.6, 23.35)])]},
        {"net": "GND", "w": 0.5, "vias": [], "runs": [("B", [(15.05, 25.25), (18.06, 25.25)]), ("B", [(16.6, 24.78), (16.6, 25.25)])]}]
# ... and its switch node: from pin 2 in under U4's body, two vias there up to the top, and on to the inductor's pad;
# on the bottom on to the boot cap C5
PRE += [{"net": "SW", "w": 0.6, "vias": [(19.2, 24.3), (19.2, 25.0)],
         "runs": [("B", [(18.06, 24.3), (19.2, 24.3), (19.2, 25.0)]), ("F", [(19.2, 24.3), (19.2, 25.0), (19.8, 26.0)])]},
        {"net": "SW", "w": 0.4, "vias": [], "runs": [("B", [(19.2, 25.0), (19.2, 26.0), (18.72, 26.75)])]}]
# The module's 3V3 pin straight to its decoupling caps, and the regulator's output pin to its cap: the plane's via
# is on the cap, not between the cap and the pin
PRE += [{"net": "3V3", "w": 0.4, "vias": [], "runs": [("F", [(2.78, 8.8), (5.0, 8.96)])]},
        {"net": "3V3", "w": 0.3, "vias": [], "runs": [("F", [(4.92, 31.6), (5.64, 33.1)])]}]
# The gyro U2 (no via and no track under it): VDDIO (5) straight up to C12 and its ground pins 6, 7 to C12's other
# end; VDD (8) straight across to C13; ground pins 1-3 joined down their outer ends and out to one via on the left
PRE += [{"net": "3V3", "w": 0.2, "vias": [], "runs": [("B", [(12.6, 12.29), (12.6, 11.6), (12.42, 10.9)])]},
        {"net": "GND", "w": 0.2, "vias": [], "runs": [("B", [(13.1, 11.9), (13.6, 11.9)]), ("B", [(13.38, 11.9), (13.38, 10.9)])]},
        {"net": "3V3", "w": 0.25, "vias": [], "runs": [("B", [(14.26, 12.45), (15.42, 12.45)])]},
        {"net": "GND", "w": 0.2, "vias": [(11.15, 13.45)], "runs": [("B", [(11.8, 12.95), (11.8, 13.95)]), ("B", [(11.8, 13.45), (11.15, 13.45)])]}]
# ... and its SCL (13), between SDA and a 3V3 pin: straight out to a via of its own, clear of the module's ground
# pads on the top and of Q6 on the bottom
PRE += [{"net": "SCL", "w": 0.15, "vias": [(13.3, 15.95)], "runs": [("B", [(13.1, 14.11), (13.1, 15.0), (13.3, 15.5), (13.3, 15.95)])]}]
# The DRV8874's OUT2 (10): out to two vias down to the motor's copper on the bottom (the pour's own vias find no
# room here, and one via would carry the whole 3.3 A)
PRE += [{"net": "MOT_B", "w": 0.4, "vias": [(12.3, 26.05), (12.3, 26.8)],
         "runs": [("F", [(DX + 2.86, DY + 1.625), (12.3, DY + 1.625), (12.3, 26.8)])]}]
# ... and the same for its two CC pads (B5, A5), which the router otherwise leaves walled in on some runs
PRE += [{"net": "CC2", "w": 0.2, "vias": [(13.75, 27.2)], "runs": [("F", [(13.75, 28.0), (13.75, 27.2)])]},
        {"net": "CC1", "w": 0.2, "vias": [(10.75, 27.2)], "runs": [("F", [(10.75, 28.0), (10.75, 27.2)])]}]
# The inductor's 5 V end down to the 5 V plane: three vias off the end of its pad, where the bottom is clear beside
# R5 and D8 (the feedback divider is right under the pad; the pour's own search finds no room here)
PRE += [{"net": "5V", "w": 0.4, "vias": [(21.55, 22.65), (22.3, 22.0), (23.05, 22.3)],
         "runs": [("F", [(19.8, 22.55), (21.55, 22.65), (22.3, 22.0), (23.05, 22.3)])]}]
# ... and its SDA (14): out below the ground pins and straight to its pull-up R10
PRE += [{"net": "SDA", "w": 0.15, "vias": [], "runs": [("B", [(12.6, 14.11), (12.6, 14.75), (11.0, 14.75), (10.41, 14.2), (10.41, 13.8)])]}]
# C16 (100 nF on VM): its ground end is boxed in by OUT2's vias and the USB-C's pads. A via in the pad itself (the
# board is ordered with filled and capped vias), straight down to both ground planes
PRE += [{"net": "GND", "w": 0.25, "vias": [(13.42, 26.4)], "runs": []}]
# The battery's copper comes up from its pad on the bottom and In2; the top's (C15, C16, C18, the DRV8874's VM) needs
# vias down to it, and the pour's own search finds room for one or two only: three more, off the end of C15's pad
# and in C16's (clear of C1's ground pad and track on the bottom)
PRE += [{"net": "VBAT", "w": 0.5, "vias": [(14.38, 26.4), (16.1, 26.05), (16.9, 26.05)],
         "runs": [("F", [(16.1, 26.05), (16.2, 25.33), (16.9, 26.05)])]}]
# The charge pump's cap C18 to the DRV8874's VCP pin: straight across, under C19, before anything else takes the gap
PRE += [{"net": "VCP", "w": 0.2, "vias": [], "runs": [("F", [(DX + 2.86, DY + 0.325), (13.9, DY + 0.325), (14.3, 24.37)])]}]
# R33's battery end is boxed in by the cable's pins: down between D4's pads to Q2's source, which is the battery too
# ... with a via on the way (in the gap between the module's bottom row and the DRV8874, the only place the top
# is clear): the cable's pins wall these two in on the bottom, the battery reaches them from inside
PRE += [{"net": "VTX_F", "w": 0.3, "vias": [(10.6, 21.15)], "runs": [("B", [(10.51, 18.5), (10.6, 19.0), (10.6, 21.6), (10.3, 22.2)])]}]
# The VTX's supply: from Q2's drain straight back between its other two pads to the cable's pins 2 and 3
PRE += [{"net": "VTX", "w": 0.4, "vias": [], "runs": [("B", [(12.04, 23.35), (JPX - 0.1, 23.35)])]}]
# The module's two decoupling caps: their ground ends share a via between them, by the board's edge
PRE += [{"net": "GND", "w": 0.25, "vias": [(1.1, 8.2)], "runs": [("F", [(1.525, 7.4), (1.1, 8.2), (1.82, 8.8)])]}]
PRE += [{"net": "USB_DM", "w": 0.15, "vias": [], "runs": [("F", [(11.25, 27.9), (11.25, 27.38), (12.25, 27.38), (12.25, 27.9)])]},
        {"net": "USB_DP", "w": 0.15, "vias": [], "runs": [("F", [(11.75, 29.0), (11.75, 29.53), (12.75, 29.53), (12.75, 29.0)])]}]


def lay(r_):
    for top, pts in r_["runs"]:
        pcbgen.track(pts, r_["net"], r_["w"], KEY_LAYER[top])
    for x, y in r_["vias"]:
        if (round(x, 3), round(y, 3)) not in LAID:   # two routes of a net may share a via
            LAID.add((round(x, 3), round(y, 3)))
            pcbgen.via(x, y, r_["net"])


def ratsnest():
    """What KiCad still shows unconnected: [(net, (x, y, top, bottom), (x, y, top, bottom))], pours left out."""
    import json
    import re
    rpt = OUT + ".json"
    subprocess.run([pcbgen.CLI, "pcb", "drc", "--refill-zones", "--format", "json", "--severity-all", "-o", rpt, OUT],
                   capture_output=True)
    j = json.load(open(rpt))
    os.remove(rpt)
    out, zones = [], 0
    for u in j.get("unconnected_items", []):
        ends = []
        for it in u["items"]:
            d_ = it.get("description", "")
            if "區域" in d_ or "Zone" in d_:
                zones += 1
                ends = None
                break
            f, k = "F.Cu" in d_, "B.Cu" in d_
            n = re.search(r"\[([^\]]+)\]", d_)
            x, y = it["pos"]["x"], it["pos"]["y"]
            ends.append((n.group(1) if n else "", (x, y, "F" if f and not k else "B" if k and not f else "FBI")))
        if ends and len(ends) == 2 and ends[0][0]:
            out.append((ends[0][0], ends[0][1], ends[1][1]))
    return out, zones


def islands():
    """Every separate piece of the two outer ground pours tied to the plane: a via in each piece that has none."""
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
                    # well inside the piece, so the via's ring sits on its copper
                    if (cu.room(x, y) and all(poly.Contains(pcbgen.pt(x + dx, y + dy), i) for dx, dy in ((0.3, 0), (-0.3, 0), (0, 0.3), (0, -0.3)))
                            and cu.clear(x, y, 0.3)):
                        spot = (x, y)
                        break
                    x += 0.1
                y += 0.1
            if spot:
                cu.via(*spot)
                holes.append(spot)
                added += 1
            else:
                bare.append((z.GetLayerName(), round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)))
    print("ground pour pieces given a via:", added, "| none fits in:", bare)


def prune():
    """Stubs that lead nowhere (left where a route was taken up in pieces), as KiCad finds them."""
    import json
    rpt = OUT + ".json"
    n = 0
    for _ in range(8):
        pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
        pcbgen.board.Save(OUT)
        subprocess.run([pcbgen.CLI, "pcb", "drc", "--refill-zones", "--format", "json", "--severity-all", "-o", rpt, OUT],
                       capture_output=True)
        dead = {i["uuid"] for v in json.load(open(rpt))["violations"] if v["type"] in ("track_dangling", "via_dangling")
                for i in v["items"]}
        os.remove(rpt)
        if not dead:
            break
        for t_ in list(pcbgen.board.GetTracks()):
            if t_.m_Uuid.AsString() in dead and t_.GetNetname() not in PLANES:
                pcbgen.board.Remove(t_)
                n += 1
    print("pruned", n, "dangling stubs")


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
        nc.SetViaDiameter(mm(0.6 if w >= 0.5 else 0.5))
        nc.SetViaDrill(mm(0.3))
        ns.SetNetclass(name, nc)
        for n in nets:
            ns.SetNetclassPatternAssignment(n, name)
    pcbgen.board.SynchronizeNetsAndNetClasses(True)


def tent():
    for t in pcbgen.board.GetTracks():
        if isinstance(t, pcbnew.PCB_VIA):
            t.SetFrontTentingMode(pcbnew.TENTING_MODE_TENTED)
            t.SetBackTentingMode(pcbnew.TENTING_MODE_TENTED)


def report():
    """DRC, by kind."""
    import json
    rpt = OUT + ".json"
    subprocess.run([pcbgen.CLI, "pcb", "drc", "--refill-zones", "--format", "json", "--severity-all", "-o", rpt, OUT],
                   capture_output=True)
    j = json.load(open(rpt))
    os.remove(rpt)
    kinds, shown = {}, 0
    for v in j.get("violations", []):
        txt = " | ".join(i.get("description", "") for i in v["items"])
        kinds[v["type"]] = kinds.get(v["type"], 0) + 1
        if shown < 25 and v["type"] not in ("silk_overlap", "silk_over_copper", "lib_footprint_mismatch", "lib_footprint_issues"):
            print("  ", v["type"], "|", txt[:150])
            shown += 1
    un = j.get("unconnected_items", [])
    for u in un:
        print("   open |", " | ".join(f'{i.get("description", "")[:46]} @{i["pos"]["x"]:.2f},{i["pos"]["y"]:.2f}' for i in u["items"]))
    import re
    by = {}
    for u in un:
        n = re.search(r"\[([^\]]+)\]", u["items"][0].get("description", ""))
        by[n.group(1) if n else "?"] = by.get(n.group(1) if n else "?", 0) + 1
    print("   unconnected by net:", by)
    print("DRC:", kinds, "| unconnected:", len(un))
    return kinds, len(un)


def render():
    for side in ("top", "bottom"):
        png = os.path.join(os.path.dirname(OUT), side + ".png")
        subprocess.run([pcbgen.CLI, "pcb", "render", "--side", side, "--width", "1200", "--height", "1600",
                        "-o", png, OUT], check=True, capture_output=True)
        print("drew", png)



def poly_zone(net_, layer, pts, clearance=0.26):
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
    pcbgen.board.Add(z)
    return z


SES = os.path.join(HERE, "core.ses")
FR = os.path.join(os.path.dirname(HERE), "tools", "freerouting-1.9.0.jar")


FIXED = set()                    # the DSN's lines for the copper laid before the router: it may not move these


def freeroute(passes=100):
    """The signals, by Freerouting. It gets the board with the planes' vias and the hand-laid copper in place and
    protected; In1, In3 and In4 are marked as power layers in the DSN so that it routes on F, In2 and B only. The
    nets with a plane it leaves alone. A second call carries on from the first one's routes, which it may move."""
    dsn = os.path.join(HERE, "route.dsn")
    pcbnew.ExportSpecctraDSN(pcbgen.board, dsn)
    t = open(dsn).read()
    for l_ in ("In1.Cu", "In3.Cu", "In4.Cu"):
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
    ok = pcbnew.ImportSpecctraSES(pcbgen.board, tmp)
    os.remove(tmp)
    if not ok:
        raise RuntimeError("SES import failed")


if __name__ == "__main__":
    import math
    outline(0, 0, W, H, 1.0)
    keepout(0, 0, W, ANT)
    # nothing within 0.3 of the board's edge (JLC routes to 0.2), nor in its rounded corners: the router does not
    # know the rule
    for box in ((0, ANT, 0.3, H), (W - 0.3, ANT, W, H), (0, H - 0.3, W, H)):
        keepout(*box)
    for cx, sx in ((0, 1), (W, -1)):
        keepout(0, 0, 0, 0, pts=[(cx, H), (cx + sx * 1.3, H), (cx, H - 1.3)])   # inside the pours' own chamfer
    pcbgen.board.GetDesignSettings().m_HoleClearance = mm(POUR_CLEAR)   # a pour to a hole or slot, as to anything
    for p in pcbgen.board.FindFootprintByReference("U2").Pads():        # the LGA's pads are 0.35 at 0.5 pitch: 0.15
        sz = p.GetSize()                                                 # apart. 0.344, for 6 mil between them
        p.SetSize(pcbnew.VECTOR2I(min(sz.x, mm(0.344)), sz.y) if sz.x < sz.y else pcbnew.VECTOR2I(sz.x, min(sz.y, mm(0.344))))
    for m in pcbgen.board.GetFootprints():           # the library's silkscreen lines are 0.12; JLC prints 0.15 and up
        for g_ in m.GraphicalItems():
            if g_.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and hasattr(g_, "SetWidth") and 0 < g_.GetWidth() < mm(0.15):
                g_.SetWidth(mm(0.15))
    if not check():
        sys.exit(1)
    if os.environ.get("PLACE"):
        save(OUT)
        render()
        sys.exit()
    rules()
    pcbgen.project(OUT, CLASSES, default=(0.15, CLEAR), rules={"min_copper_edge_clearance": 0.25})
    # 1. The planes' vias, while there is room: a via in the DRV8874's pad and in the module's nine centre pads, a
    # via and a short track beside every other ground, 5 V and 3V3 pad. The hand-laid copper first.
    hand = [(DX + dx, DY + dy) for dx in (-0.75, 0.75) for dy in (-1.6, 0.0, 1.6)]
    for m in pcbgen.board.GetFootprints():
        if m.GetReference() == "U1":
            for p in m.Pads():
                sz = p.GetSize()
                if p.GetNetname() == "GND" and pcbnew.ToMM(sz.x) > 1.0 and pcbnew.ToMM(sz.y) > 1.0:
                    hand.append((pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)))
    # ... but none of the module's that would come out in or against a pad on the bottom (the gyro is right under it)
    bpads = [b_ for n_, b_, f, k, ref, num, smd in Copper().pads if k and smd and not ref.endswith("~")]
    hand = [(x, y) for x, y in hand if not any(b_[0] - 0.45 < x < b_[2] + 0.45 and b_[1] - 0.45 < y < b_[3] + 0.45 for b_ in bpads)]
    for r_ in PRE:
        lay(r_)
    # beside Q1's sources, in the 1 mm between the USB-C's leg and the battery's + pad on the bottom: the whole
    # battery current comes back to Q1 through these
    hand += [(17.3, y) for y in (31.9, 32.8, 33.7, 34.6)]
    for net_, hand_, twice in (("GND", hand, ()), ("5V", [], ("C3", "C4")), ("3V3", [], ())):
        pvias, ptracks = plane_plan(hand_, net_, twice)
        for x, y in pvias:
            if (round(x, 3), round(y, 3)) not in LAID:
                LAID.add((round(x, 3), round(y, 3)))
                pcbgen.via(x, y, net_)
        for f, x0, y0, x1, y1 in ptracks:            # short, and thin: they pass between pins
            pcbgen.track([(x0, y0), (x1, y1)], net_, 0.15, pcbnew.F_Cu if f else pcbnew.B_Cu)
    # ... and the pads with no room for a via beside them: a track to one of the nearest vias of their net (the
    # inductor's 5 V end gets a pour instead)
    mp = Maps(fixed_all=True)
    cu = Copper()
    ring = sorted((math.hypot(dx, dy), dx * 0.2, dy * 0.2) for dx in range(-13, 14) for dy in range(-13, 14))
    for (net_, ref, num), (x, y, l_) in sorted(MISSED.items()):
        if ref == "L1" or (ref, net_) in (("U5", "GND"), ("J2", "5V")):   # joined by hand (PRE)
            continue
        got = None
        for d_, dx, dy in ring:                      # a new via as near as one fits, and a track to it on the pad's side
            d_, vx, vy = d_ * 0.2, x + dx, y + dy
            if not 0.5 < d_ <= 2.6 or not (cu.room(vx, vy) and in_plane(net_, vx, vy) and cu.clear(vx, vy, 0.3, net=net_)):
                continue
            r_ = mp.route(net_, (x, y, l_), (vx, vy, l_), width=0.15, limit=40000)
            if r_ and not r_["vias"] and sum(math.hypot(q1[0] - q0[0], q1[1] - q0[1]) for _, pts in r_["runs"]
                                             for q0, q1 in zip(pts, pts[1:])) < 1.5 * d_ + 0.4:
                r_["vias"] = [(vx, vy)]
                got = f"a new via {d_:.1f} mm away"
                break
        if not got:                                  # or one of the nearest vias the net has
            near = sorted(((math.hypot(pcbnew.ToMM(t_.GetPosition().x) - x, pcbnew.ToMM(t_.GetPosition().y) - y),
                            pcbnew.ToMM(t_.GetPosition().x), pcbnew.ToMM(t_.GetPosition().y))
                           for t_ in pcbgen.board.GetTracks() if isinstance(t_, pcbnew.PCB_VIA) and t_.GetNetname() == net_))[:12]
            for d_, vx, vy in near:
                r_ = mp.route(net_, (x, y, l_), (vx, vy, "FBI"), width=0.15, limit=800000)
                if r_:
                    got = f"an existing via {d_:.1f} mm away"
                    break
        if got:
            lay(r_)
            mp.add(r_)
            for vx, vy in r_["vias"]:
                cu.vias.append((net_, vx, vy, 0.3))
            for l2, pts in r_["runs"]:
                for q0, q1 in zip(pts, pts[1:]):
                    cu.segs.append((net_, l2 == "F", *q0, *q1, 0.075))
            print(f"   {net_} {ref}.{num}: {got}")
        else:
            print("   STILL NO VIA for", net_, ref + "." + num)
    # 2. The planes
    zone("GND", pcbnew.In1_Cu, 0.3, 0.3, W - 0.3, H - 0.3, chamfer=0.8)
    zone("GND", pcbnew.In4_Cu, 0.3, 0.3, W - 0.3, H - 0.3, chamfer=0.8)
    PLANE_Z["5V"] = poly_zone("5V", pcbnew.In3_Cu, PLANE_5V)
    PLANE_Z["3V3"] = poly_zone("3V3", pcbnew.In3_Cu, PLANE_3V3)
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    before = len(pcbgen.board.GetTracks())
    if os.environ.get("UNROUTED"):                   # the board as the router gets it, for trying another router
        pcbgen.board.Save(os.environ["UNROUTED"])
    # 3. The signals
    if os.environ.get("ROUTES_JSON"):                # another router's result: {"lines": [[net, layer, x0, y0, x1, y1, w]],
        import json                                  # "vias": [[net, x, y]]} in mm, layer F / I / B; it replaces all tracks
        for t_ in list(pcbgen.board.GetTracks()):
            pcbgen.board.Remove(t_)
        j_ = json.load(open(os.environ["ROUTES_JSON"]))
        for n_, l_, x0, y0, x1, y1, w_ in j_["lines"]:
            pcbgen.track([(x0, y0), (x1, y1)], n_, w_, KEY_LAYER[l_])
        for n_, x, y in j_["vias"]:
            pcbgen.via(x, y, n_)
    elif os.environ.get("REROUTE") or not os.path.exists(SES):
        for k in range(4):                           # again from what the last pass left: the last net or two
            freeroute()                              # often finds its way then
            import_ses()
            pcbgen.board.Save(OUT)
            left = [c_[0] for c_ in ratsnest()[0] if c_[0] not in PLANES]
            print("   pass", k + 1, "left:", left)
            if not left:
                break
    else:
        import_ses()
    print("tracks and vias:", before, "before the router,", len(pcbgen.board.GetTracks()), "after")
    # 4. The pours: ground on F, In2 and B round the routes; the battery's and the motor's copper over their tracks
    for l in (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        zone("GND", l, 0.3, 0.3, W - 0.3, H - 0.3, chamfer=0.8)
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    widen()
    pour_power()
    if not os.environ.get("NO_EXTRA_VIAS"):       # NO_EXTRA_VIAS: the trial board's vias are all in ROUTES_JSON already
        stitch()
        islands()
    prune()                                          # a via laid for the router that it did not use
    tent()
    pcbnew.ZONE_FILLER(pcbgen.board).Fill(pcbgen.board.Zones())
    save(OUT)
    report()
    render()
    if os.environ.get("FAB"):
        fab(OUT, fitted="QCRDJULF")
        import cpl_fix                              # JLC's angles, not KiCad's: see cpl_fix.py
        cpl_fix.cpl_fix(pcbgen.board, os.path.join(os.path.dirname(OUT), "cpl.csv"))
