"""The copper of the high-current nets as a 0.05 mm grid per layer, for res_solve.py. KiCad's Python (no numpy):

  python3 res_dump.py core.kicad_pcb /tmp/cu.json VBAT MOT_A MOT_B BAT_N 5V VTX
"""
import pcbnew, sys, json, math
b = pcbnew.LoadBoard(sys.argv[1]); MM = pcbnew.ToMM; mm = pcbnew.FromMM
G = 0.05; X0, Y0, X1, Y1 = 0.0, 6.0, 24.0, 36.0
nx, ny = int((X1 - X0) / G), int((Y1 - Y0) / G)
LAY = {"F": pcbnew.F_Cu, "I": pcbnew.In2_Cu, "P": pcbnew.In3_Cu, "B": pcbnew.B_Cu}   # In1, In4: ground only
out = {}
for net in sys.argv[3:]:
    grid = {k: [bytearray(nx) for _ in range(ny)] for k in LAY}
    def box(k, x0, y0, x1, y1):
        for j in range(max(0, int((y0 - Y0) / G)), min(ny, int((y1 - Y0) / G) + 1)):
            for i in range(max(0, int((x0 - X0) / G)), min(nx, int((x1 - X0) / G) + 1)):
                grid[k][j][i] = 1
    pads = {}
    for m in b.GetFootprints():
        for p in m.Pads():
            if p.GetNetname() == net and p.GetNumber():
                bb = p.GetBoundingBox(); r = [MM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]
                ks = [k for k, l in LAY.items() if p.IsOnLayer(l)]
                for k in ks: box(k, *r)
                pads[m.GetReference() + "." + p.GetNumber()] = (ks, r)
    vias = []
    for t in b.GetTracks():
        if t.GetNetname() != net: continue
        if t.GetClass() == "PCB_VIA":
            x, y = MM(t.GetPosition().x), MM(t.GetPosition().y); vias.append((x, y))
            for k in LAY: box(k, x - 0.2, y - 0.2, x + 0.2, y + 0.2)
        else:
            k = [k for k, l in LAY.items() if l == t.GetLayer()]
            if not k: continue
            x0, y0, x1, y1, hw = MM(t.GetStart().x), MM(t.GetStart().y), MM(t.GetEnd().x), MM(t.GetEnd().y), MM(t.GetWidth()) / 2
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / G))
            for s in range(n + 1):
                x, y = x0 + (x1 - x0) * s / n, y0 + (y1 - y0) * s / n
                for j in range(int((y - hw - Y0) / G), int((y + hw - Y0) / G) + 1):
                    for i in range(int((x - hw - X0) / G), int((x + hw - X0) / G) + 1):
                        if 0 <= i < nx and 0 <= j < ny and math.hypot(X0 + (i + .5) * G - x, Y0 + (j + .5) * G - y) <= hw: grid[k[0]][j][i] = 1
    for z in b.Zones():
        if z.GetNetname() != net or z.GetIsRuleArea(): continue
        k = [k for k, l in LAY.items() if l == z.GetLayer()]
        if not k: continue
        bb = z.GetBoundingBox(); l = z.GetLayer()
        for j in range(max(0, int((MM(bb.GetTop()) - Y0) / G)), min(ny, int((MM(bb.GetBottom()) - Y0) / G) + 1)):
            for i in range(max(0, int((MM(bb.GetLeft()) - X0) / G)), min(nx, int((MM(bb.GetRight()) - X0) / G) + 1)):
                if not grid[k[0]][j][i] and z.HitTestFilledArea(l, pcbnew.VECTOR2I(mm(X0 + (i + .5) * G), mm(Y0 + (j + .5) * G)), 0): grid[k[0]][j][i] = 1
    out[net] = {"grid": {k: ["".join(map(str, r)) for r in v] for k, v in grid.items()}, "vias": vias, "pads": pads}
json.dump({"G": G, "X0": X0, "Y0": Y0, "nets": out}, open(sys.argv[2], "w"))
