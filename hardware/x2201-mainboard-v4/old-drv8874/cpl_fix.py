"""Turns cpl.csv from KiCad's angles to the ones JLC's part models need. gen_pcb.py runs it after every export; it also
runs by itself (KiCad's python), always from the board, so running it twice is harmless. Only for parts on the top.

TURN is by footprint. Each one was worked out on 2026-12-16 from the part's own footprint in JLC's library (EasyEDA
Pro, by LCSC number) laid over KiCad's pad by pad; SOT-23, SOT-23-5, SOT-23-6, HTSSOP and the ZH 4P plug came out as
in V1's and V2's tables, which were seen in JLC's preview. The diodes are V2's: same LCSC numbers.
"""
import csv
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
TURN = {"SOT-23": 180, "D_SOD-323": 180, "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm": 270,
        "SOT-23-6": 270, "SOT-23-5": 270, "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y": 180,
        "SOIC-8_3.9x4.9mm_P1.27mm": 270, "JST_ZH_S4B-ZR-SM4A-TF_1x04-1MP_P1.50mm_Horizontal": 180}
TURN_VALUE = {"1N4148WS": 0}                         # its model is the other way round from the B5819WS's
CENTRE = {"USB_C_Receptacle_HRO_TYPE-C-31-M-12"}     # JLC's origin is the middle of the pads, not KiCad's (as V2)


def cpl_fix(board, path):
    mods = {m.GetReference(): m for m in board.GetFootprints()}
    rows = list(csv.reader(open(path)))
    for row in rows[1:]:
        m = mods[row[0]]
        assert not m.IsFlipped(), row[0]
        fp = m.GetFPID().GetLibItemName().wx_str()
        row[4] = str((round(m.GetOrientationDegrees()) + TURN_VALUE.get(m.GetValue(), TURN.get(fp, 0))) % 360)
        x, y = pcbnew.ToMM(m.GetPosition().x), pcbnew.ToMM(m.GetPosition().y)
        if fp in CENTRE:
            bs = [q.GetBoundingBox() for q in m.Pads()]
            x = pcbnew.ToMM(min(b.GetLeft() for b in bs) + max(b.GetRight() for b in bs)) / 2
            y = pcbnew.ToMM(min(b.GetTop() for b in bs) + max(b.GetBottom() for b in bs)) / 2
        row[1], row[2] = f"{x:.3f}mm", f"{-y:.3f}mm"
    with open(path, "w", newline="") as f:
        csv.writer(f).writerows(rows)


if __name__ == "__main__":
    cpl_fix(pcbnew.LoadBoard(os.path.join(HERE, "x2201-mainboard-v4.kicad_pcb")), os.path.join(HERE, "cpl.csv"))
