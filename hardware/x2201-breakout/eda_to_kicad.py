"""Copies the routing in the EasyEDA Pro project (rc-breakout-v4u-0805; made by route_board.py, 2026-12-04) back onto the KiCad placement, for
KiCad's own DRC and the renders: breakout.kicad_pcb (gen_pcb.py) + route.json -> breakout_routed.kicad_pcb.

route.json is what EasyEDA's API gives for the board (tracks, vias, the two comb fills at J1 and the GND patch under U1, every part's place),
in mm, Y down as KiCad. The parts' places must be the same in both: the script stops if one differs by > 0.01 mm.
The GND pours are drawn again here, as in EasyEDA (both layers, the outline's corners cut), and filled by KiCad.

The design of record for ordering is the EasyEDA project; this copy is a check, not a second source.

FAB=1 also writes the production files from this copy into this folder (bom.csv, cpl.csv, breakout-v4-gerber.zip): Gerbers and drill (zipped), bom.csv and
cpl.csv for JLC's assembly. The CPL goes through ../core/cpl_fix.py (the angle and origin corrections checked in JLC's
previews for the main board and the core board), plus this board's own: JLC's footprints of the PH 3P and 6P side
plugs (and the 4P) are drawn turned 180 degrees from KiCad's (their pads compared one by one, 2026-12-02); the PH 2P and the SH 6P
are drawn the same way round. Assembled, all on the top: every C and R, D1 (through-hole), J1, J2, J4, J5, J7; not U1 (the SA8301S, the user solders it), J6
(the ESC's holes) or J8 (the EP2's holes).

Run with KiCad's Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 eda_to_kicad.py
"""

import json
import os
import shutil
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
# The board (0805 R and C; the 1206 version is gone, 2026-12-03) is routed in EasyEDA project rc-breakout-v4u-0805;
# its route, fab files and renders live in this folder, no subfolders (the user, 2026-12-03).
VDIR = HERE
SRC = os.path.join(HERE, "breakout.kicad_pcb")
OUT = os.path.join(HERE, "breakout_routed.kicad_pcb")
ROUTE = json.load(open(os.path.join(VDIR, "route.json")))
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
W, H = 32.0, 40.0
MIL = 0.0254


def pt(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


b = pcbnew.LoadBoard(SRC)
nets = b.GetNetsByName()
layer = {1: pcbnew.F_Cu, 2: pcbnew.B_Cu}

for c in ROUTE["comps"]:
    m = b.FindFootprintByReference(c["ref"])
    x, y = (pcbnew.ToMM(v) for v in (m.GetPosition().x, m.GetPosition().y))
    if abs(x - c["x"]) > 0.01 or abs(y - c["y"]) > 0.01:
        raise SystemExit(f"{c['ref']}: KiCad ({x:.3f}, {y:.3f}), EasyEDA ({c['x']:.3f}, {c['y']:.3f})")

for t in ROUTE["lines"]:
    s = pcbnew.PCB_TRACK(b)
    s.SetStart(pt(t["x1"], t["y1"]))
    s.SetEnd(pt(t["x2"], t["y2"]))
    s.SetWidth(pcbnew.FromMM(t["w"]))
    s.SetLayer(layer[t["layer"]])
    s.SetNet(nets[t["net"]])
    b.Add(s)
for v in ROUTE["vias"]:
    s = pcbnew.PCB_VIA(b)
    s.SetPosition(pt(v["x"], v["y"]))
    s.SetWidth(pcbnew.FromMM(round(v["d"], 2)))
    s.SetDrill(pcbnew.FromMM(round(v["drill"], 2)))   # EasyEDA works in mil: 0.3 comes back 0.2997
    s.SetNet(nets[v["net"]])
    s.SetFrontTentingMode(pcbnew.TENTING_MODE_TENTED)
    s.SetBackTentingMode(pcbnew.TENTING_MODE_TENTED)
    b.Add(s)
for f in ROUTE["fills"]:                     # the combs: EasyEDA polygons in mil, Y up
    src = [v for v in f["poly"] if v != "L"]
    sh = pcbnew.PCB_SHAPE(b)
    sh.SetShape(pcbnew.SHAPE_T_POLY)
    sh.SetFilled(True)
    sh.SetWidth(0)
    sh.SetLayer(layer[f["layer"]])
    sh.SetNet(nets[f["net"]])
    sh.SetPolyPoints([pt(src[i] * MIL, -src[i + 1] * MIL) for i in range(0, len(src) - 2, 2)])
    b.Add(sh)
for l in (pcbnew.F_Cu, pcbnew.B_Cu):           # GND on both sides, as in EasyEDA
    z = pcbnew.ZONE(b)
    z.SetLayer(l)
    z.SetNet(nets["GND"])
    o = z.Outline()
    o.NewOutline()
    for x, y in ((0.3, 1.3), (1.3, 0.3), (W - 1.3, 0.3), (W - 0.3, 1.3),
                 (W - 0.3, H - 1.3), (W - 1.3, H - 0.3), (1.3, H - 0.3), (0.3, H - 1.3)):
        o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    z.SetLocalClearance(pcbnew.FromMM(0.26))
    z.SetMinThickness(pcbnew.FromMM(0.2))
    # Thermal spokes on every pad (2026-12-04 review: the 0805s' GND ends were wrapped in copper, the other ends not,
    # a tombstoning risk; J6/J8's GND holes too hard to hand-solder), but U1's GND pins 6/7: full, they carry the
    # steering motor's current and its heat.
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(pcbnew.FromMM(0.3))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z)
for pad in b.FindFootprintByReference("U1").Pads():
    if pad.GetNumber() in ("6", "7"):
        pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(OUT, b)
shutil.copy(SRC.replace(".kicad_pcb", ".kicad_pro"), OUT.replace(".kicad_pcb", ".kicad_pro"))   # the same rules
print(f"{OUT}: {len(ROUTE['lines'])} tracks, {len(ROUTE['vias'])} vias, {len(ROUTE['fills'])} fills")

rpt = OUT.replace(".kicad_pcb", "-drc.rpt")
subprocess.run([CLI, "pcb", "drc", "--refill-zones", "-o", rpt, OUT], capture_output=True)
lines = open(rpt).read().splitlines()
os.remove(rpt)
print("\n".join(l for l in lines if l.startswith("** Found")))
for l in lines:
    if l.startswith("["):
        print(l)

if os.environ.get("FAB"):
    HW = os.path.dirname(HERE)
    sys.path.insert(0, HW)
    sys.path.insert(0, os.path.join(HW, "core"))
    import pcbgen  # noqa: E402
    import cpl_fix  # noqa: E402

    fabdir = HERE
    fp = os.path.join(fabdir, "breakout-v4.kicad_pcb")
    shutil.copy(OUT, fp)
    pcbgen.board = pcbnew.LoadBoard(fp)
    for m in pcbgen.board.GetFootprints():
        if m.HasField("LCSC"):
            pcbgen.LCSC[(m.GetValue(), m.GetFPID().GetLibItemName().wx_str())] = m.GetFieldText("LCSC")
    pcbgen.fab(fp, fitted="JDCR", tht=("D1",))   # not U1: the SA8301S is the user's to solder
    cpl_fix.TURN["JST_PH_S3B-PH-SM4-TB_1x03-1MP_P2.00mm_Horizontal"] = 180
    cpl_fix.TURN["JST_PH_S6B-PH-SM4-TB_1x06-1MP_P2.00mm_Horizontal"] = 180
    # the 4P (J4) is XunPu's WAFER-PH2.0-4PWB (C3029442): JLC draws it the same way round as KiCad (pads compared
    # 2026-12-03), so no turn; JST's S4B (C265102) was drawn turned 180 like the 3P and 6P.
    cpl_fix.TURN["LED_D3.0mm"] = 180                  # the main board: JLC's model has its anode where KiCad's pad 1 is
    cpl_fix.CENTRE.add("LED_D3.0mm")                  # and its origin at the body's centre
    cpl_fix.cpl_fix(pcbgen.board, os.path.join(fabdir, "cpl.csv"))
    os.remove(fp)
    for f in os.listdir(fabdir):
        if f.startswith("breakout-v4.") and not f.endswith(".zip"):
            os.remove(os.path.join(fabdir, f))
    shutil.rmtree(os.path.join(fabdir, "gerber"))   # pcbgen.fab's loose Gerbers: the zip holds the same files
    print(open(os.path.join(fabdir, "bom.csv")).read())
    print(open(os.path.join(fabdir, "cpl.csv")).read())
