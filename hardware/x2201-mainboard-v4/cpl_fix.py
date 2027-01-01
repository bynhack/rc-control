"""Turns cpl.csv from KiCad's angles to the ones JLC's part models need. gen_pcb.py runs it after every export; it also
runs by itself (KiCad's python), always from the board, so running it twice is harmless. Only for parts on the top.

TURN is by footprint, 2026-12-16, from each part's own footprint in JLC's library (EasyEDA, by LCSC number) against
KiCad's, pad by pad. Only the SOT-23s (C15127, C20917) are the other way round. The B5819W (C8598), the 1N4148WS (C2128),
the red (C84256) and green (C2297) LEDs - cathode to cathode, the green's pad NUMBERS are the other way round - and the
BOOT key (C720477) need no turn. Everything else JLC places is a two-ended resistor or capacitor.
"""
import csv
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
TURN = {"SOT-23": 180}
TURN_VALUE = {}
CENTRE = set()                                       # footprints whose origin is not the middle of their pads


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
