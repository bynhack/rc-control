"""Turns cpl.csv from KiCad's angles to the ones JLC's part models need. gen_pcb.py runs it after FAB=1; it also runs
by itself (KiCad's python) and always starts from the board, so running it twice is harmless.

JLC's models sit turned from KiCad's footprints. TURN is that turn for a part on the top, by footprint:
  SOT-23, SOD-323, HTSSOP-16, SOT-23-6, PowerDI3333: from the X2201 main board, which was assembled and works.
  SOT-23-5, SOT-353: from JLC's preview of this board (2026-11-25), a quarter turn off like the SOT-23-6.
  The 1N4148WS's model is the other way round from the B5819WS's, in the same footprint (TURN_VALUE).

On the bottom JLC shows the part as it looks from below, not mirrored, and this board's bottom footprints are
flipped top over bottom, so the angle is TURN + 180 - KiCad's. Checked in the same preview with the SOT-23s and the
diodes (half turns). The LGA came out right as it was (BOTTOM_AS_IS). The two quarter-turn parts on the bottom, U4 and
U6, assume JLC counts the angle anticlockwise seen from below: both came out right in the second preview (U6 with
another part than the one now in the BOM: see TURN).
"""
import csv
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
# 2026-11-25, a second source: each part's own footprint in JLC's library (EasyEDA Pro, by LCSC number), laid over
# KiCad's pad by pad. The turn that brings its pad numbers onto KiCad's (plus a half turn for a diode whose pad 1
# is the anode there and the cathode in KiCad) came out the same as every turn seen in a preview: SOT-23 180,
# SOT-23-5 / SOT-23-6 / HTSSOP / PowerDI 270, B5819WS 180, 1N4148WS 0, the LED 0 (KT-0603R: pad 1 is the anode and
# on the other side), the module and the USB-C 0. Two differ from what was here:
#   SOT-353: 180 for the 74AHCT1G125 now in the BOM (C20617900, UMW). The 270 seen right in the preview was with whatever part was
#            picked by hand on JLC's page before the BOM had a number (not recorded which). NOT yet seen in a preview.
#   LGA-14:  180 on the top, which on the bottom is the "as it is" the preview showed.
TURN = {"SOT-23": 180, "D_SOD-323": 180, "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm": 270,
        "SOT-23-6": 270, "SOT-23-5": 270, "SOT-353_SC-70-5": 180, "Diodes_PowerDI3333-8": 270,
        "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y": 180}
TURN_VALUE = {"1N4148WS": 0}
BOTTOM_AS_IS = set()
# JLC's footprint has its origin off KiCad's: mm toward the footprint's pins 1-4 (its -X at 0 degrees). 0.53 from the
# two footprints' pads (0.58 was read off a preview)
SHIFT = {"Diodes_PowerDI3333-8": 0.53}
# JLC's model has its origin in the middle of the pads, KiCad's footprint elsewhere. The USB socket came out 1.4 mm
# toward the board's end in the preview of 2026-11-25 (its two locating pegs measured against their holes): the
# middle of its pads is 1.46 mm from KiCad's origin.
CENTRE = {"USB_C_Receptacle_HRO_TYPE-C-31-M-12"}
# JLC's footprint has its origin nearer the pins than KiCad's: mm from KiCad's origin toward the middle of these two
# pads. The FH12S-30S-0.5SH(55) (C3169607): 0.225, from the two footprints' pads
TOWARD = {"Hirose_FH12-30S-0.5SH_1x30-1MP_P0.50mm_Horizontal": ("1", "30", 0.225)}


def cpl_fix(board, path):
    mods = {m.GetReference(): m for m in board.GetFootprints()}
    rows = list(csv.reader(open(path)))
    for row in rows[1:]:
        m = mods[row[0]]
        fp = m.GetFPID().GetLibItemName().wx_str()
        r = round(m.GetOrientationDegrees())
        turn = TURN_VALUE.get(m.GetValue(), TURN.get(fp, 0))
        if not m.IsFlipped():
            a = r + turn
        elif fp in BOTTOM_AS_IS:
            a = r
        else:
            a = turn + 180 - r
        row[4] = str(a % 360)
        p = m.GetPosition()
        x, y = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
        if fp in CENTRE:
            bs = [q.GetBoundingBox() for q in m.Pads()]
            x = pcbnew.ToMM(min(b.GetLeft() for b in bs) + max(b.GetRight() for b in bs)) / 2
            y = pcbnew.ToMM(min(b.GetTop() for b in bs) + max(b.GetBottom() for b in bs)) / 2
        if fp in TOWARD:
            a, b_, dist = TOWARD[fp]
            ps = {q.GetNumber(): q.GetPosition() for q in m.Pads()}
            mx, my = pcbnew.ToMM(ps[a].x + ps[b_].x) / 2, pcbnew.ToMM(ps[a].y + ps[b_].y) / 2
            L = math.hypot(mx - x, my - y)
            x, y = x + (mx - x) * dist / L, y + (my - y) * dist / L
        if fp in SHIFT:
            t = math.radians(r)
            x -= SHIFT[fp] * math.cos(t)
            y += SHIFT[fp] * math.sin(t) * (-1 if m.IsFlipped() else 1)
        row[1], row[2] = f"{x:.3f}mm", f"{-y:.3f}mm"
    with open(path, "w", newline="") as f:
        csv.writer(f).writerows(rows)


if __name__ == "__main__":
    cpl_fix(pcbnew.LoadBoard(os.path.join(HERE, "core.kicad_pcb")), os.path.join(HERE, "cpl.csv"))
    sys.stdout.write(open(os.path.join(HERE, "cpl.csv")).read())
