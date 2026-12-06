"""Reads the core board (hardware/core/core.kicad_pcb) and writes what
core_dummy.py needs to core_dummy_parts.json: the board's size and, for
every footprint, its reference, footprint name, side, position, rotation
and the box of its Fab-layer outline (the part's body as the footprint
draws it), plus the edge pads' half-holes (x, y, drill), all in KiCad's
own coordinates (mm, Y down).

Runs under KiCad's Python, not the cad venv (which has no pcbnew);
core_dummy.py calls it by itself when the board is newer than the JSON:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 core_dummy_dump.py
"""

import json
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.normpath(os.path.join(HERE, "../hardware/core/core.kicad_pcb"))
OUT = os.path.join(HERE, "core_dummy_parts.json")

mm = pcbnew.ToMM
board = pcbnew.LoadBoard(PCB)
edge = board.GetBoardEdgesBoundingBox()  # includes the outline's line width, on every side
lw = min(mm(d.GetWidth()) for d in board.GetDrawings() if d.GetLayerName() == "Edge.Cuts")
parts = []
for f in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
    side = "B" if f.IsFlipped() else "F"
    xs, ys = [], []
    for g in f.GraphicalItems():
        if g.GetClass() == "PCB_SHAPE" and g.GetLayerName() == side + ".Fab":
            r, half = g.GetBoundingBox(), g.GetWidth() // 2  # the box is to the line's outside: take it to its centre
            xs += [r.GetLeft() + half, r.GetRight() - half]
            ys += [r.GetTop() + half, r.GetBottom() - half]
    parts.append(
        {
            "ref": f.GetReference(),
            "value": f.GetValue(),
            "footprint": f.GetFPID().GetLibItemName().wx_str(),
            "side": side,
            "x": round(mm(f.GetPosition().x), 3),
            "y": round(mm(f.GetPosition().y), 3),
            "rot": f.GetOrientationDegrees(),
            "body": [round(mm(v), 3) for v in (min(xs), min(ys), max(xs), max(ys))] if xs else None,
        }
    )

# the castellated half-holes: the drilled pads whose centre is on a long edge
W = mm(edge.GetWidth()) - lw
x0 = mm(edge.GetX()) + lw / 2
holes = sorted(
    [round(mm(p.GetPosition().x), 3), round(mm(p.GetPosition().y), 3), round(mm(p.GetDrillSize().x), 3)]
    for f in board.GetFootprints()
    for p in f.Pads()
    if p.GetDrillSize().x > 0 and min(abs(mm(p.GetPosition().x) - x0), abs(mm(p.GetPosition().x) - x0 - W)) < 0.01
)

data = {
    "source": os.path.relpath(PCB, HERE),
    "board": [round(mm(edge.GetWidth()) - lw, 3), round(mm(edge.GetHeight()) - lw, 3)],
    "edge_holes": holes,
    "parts": parts,
}
with open(OUT, "w") as fh:
    json.dump(data, fh, indent=1)
print(f"{OUT}: board {data['board']}, {len(parts)} footprints, {len(holes)} edge holes")
