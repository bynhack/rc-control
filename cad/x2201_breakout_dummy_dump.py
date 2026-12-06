"""Reads the X2201 breakout (hardware/x2201-breakout/breakout.kicad_pcb) and writes what
x2201_breakout_dummy.py needs to x2201_breakout_dummy_parts.json: the board's outline box,
its NPTH holes, and every footprint's reference, side, courtyard and Fab boxes and whether
KiCad has its 3D model, in KiCad's own
coordinates (mm, Y down).

Runs under KiCad's Python, not the cad venv (which has no pcbnew); x2201_breakout_dummy.py
calls it by itself when the board is newer than the JSON:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 x2201_breakout_dummy_dump.py
"""

import json
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.normpath(os.path.join(HERE, "../hardware/x2201-breakout/breakout.kicad_pcb"))
OUT = os.path.join(HERE, "x2201_breakout_dummy_parts.json")
MODELS = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels"

mm = pcbnew.ToMM
board = pcbnew.LoadBoard(PCB)
edge = board.GetBoardEdgesBoundingBox()
lw = min(mm(d.GetWidth()) for d in board.GetDrawings() if d.GetLayerName() == "Edge.Cuts")
parts, holes = [], []
for f in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
    side = "B" if f.IsFlipped() else "F"
    def layer_box(layer, centre=False):
        xs, ys = [], []
        for g in f.GraphicalItems():
            if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == layer:
                r, half = g.GetBoundingBox(), (g.GetWidth() // 2 if centre else 0)
                xs += [r.GetLeft() + half, r.GetRight() - half]
                ys += [r.GetTop() + half, r.GetBottom() - half]
        return [round(mm(v), 3) for v in (min(xs), min(ys), max(xs), max(ys))] if xs else None

    models = [m.m_Filename.replace("${KICAD10_3DMODEL_DIR}", MODELS) for m in f.Models() if m.m_Show]
    for p in f.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            holes.append([round(mm(p.GetPosition().x), 3), round(mm(p.GetPosition().y), 3),
                          round(mm(p.GetDrillSize().x), 3), f.GetReference()])
    parts.append({
        "ref": f.GetReference(),
        "footprint": f.GetFPID().GetLibItemName().wx_str(),
        "side": side,
        "x": round(mm(f.GetPosition().x), 3),
        "y": round(mm(f.GetPosition().y), 3),
        "courtyard": layer_box(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd),
        "fab": layer_box(pcbnew.B_Fab if side == "B" else pcbnew.F_Fab, centre=True),   # the body, as drawn
        "model": any(os.path.exists(m) for m in models),     # does KiCad have its 3D model?
    })

data = {
    "source": os.path.relpath(PCB, HERE),
    "board": [round(mm(edge.GetX()) + lw / 2, 3), round(mm(edge.GetY()) + lw / 2, 3),
              round(mm(edge.GetWidth()) - lw, 3), round(mm(edge.GetHeight()) - lw, 3)],
    "holes": holes,
    "parts": parts,
}
with open(OUT, "w") as fh:
    json.dump(data, fh, indent=1)
print(f"{OUT}: board {data['board']}, {len(parts)} footprints, {len(holes)} holes")
