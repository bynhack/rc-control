"""A 1:1 dummy of the X2201 breakout v4 (hardware/x2201-breakout): screw it onto the car's
M2 boss and drop it over the locating post, as the real board will go, to see that it and
the core's case (x2201_core_case.py) fit before the board is routed and ordered.

What it is: the 32 x 40 x 1.6 board with its 2.0 corners, its two holes (MH1 2.4 for the
M2 screw, MH2 3.6 over the post) and every part as a plain block at its real place and
real size. Nothing is retyped:
  - the places and the holes come from breakout.kicad_pcb (the version ordered) through
    x2201_breakout_dummy_dump.py (KiCad's Python; called by itself when the board is newer
    than x2201_breakout_dummy_parts.json);
  - each block is the box round that footprint's own KiCad 3D model, as kicad-cli exports
    it (GLB), cut to the footprint's courtyard. KiCad 10 has no model of the JST PH
    side-entry sockets (J2 servo, J4 lights/fan/button, J6 ESC): those are their
    footprint's Fab box (the body, its mouth flush with the board's edge), NO_MODEL high.
Every part is on the top (2026-12-03): the bottom is plain but for the THT legs, left out.

Left out: the IR LED's legs under the board, and J8 (the EP2's four solder holes at the
rear edge: KiCad draws a pin header there, but the EP2 is soldered on and sits off the edge). The plugs that go into the sockets are not
part of the dummy: put the real plugs next to it (they push in along -X at the right
edge, and along +Y at the front edge for the ESC's J6).

Coordinates: x = the breakout's KiCad X, y = 40 - Y (KiCad's Y runs down, i.e. toward the
car's rear): seen from above with the car's front away from you, as the board is drawn.
z = 0 is the board's bottom face.

Printing: one piece, the board on the bed (its plain bottom down), no
supports, 0.2 layers, 0.4 nozzle.

Run:  python x2201_breakout_dummy.py  -> out/x2201_breakout_dummy.stl, x2201_breakout_dummy_preview.png
"""

import json
import os
import subprocess
import tempfile

import numpy as np

from cad import OUT, box, cyl, rbox, render, to_trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS_JSON = os.path.join(HERE, "x2201_breakout_dummy_parts.json")
BOARD_PCB = os.path.normpath(os.path.join(HERE, "../hardware/x2201-breakout/breakout.kicad_pcb"))
KICAD = "/Applications/KiCad/KiCad.app/Contents"
KICAD_PY = KICAD + "/Frameworks/Python.framework/Versions/Current/bin/python3"
KICAD_CLI = KICAD + "/MacOS/kicad-cli"
MODELS_NPZ = os.path.join(HERE, "x2201_breakout_dummy_models.npz")   # the 3D models' vertices, cached

T = 1.6
CORNER = 2.0
SKIP = ("J8", "J6")  # the EP2's and the outside ESC's solder holes: nothing stands there
ROUND = ("D1",)     # a cylinder, not a box: the 3 mm LED
# KiCad 10 has no 3D model of these: the footprint's Fab box (the body), this high.
# JST ZH side entry (S#B-ZR-SM4A-TF): 3.7, as the distributors' listings give the 4-way
# (Arrow: 9 x 3.7 x 6.5). JST PH side entry (S#B-PH-SM4-TB): 5.5, as JLC's library gives it (the PH
# plug's housing is 4.5 high); not read off JST's drawing: measure a real one.
# XUNPU WAFER-SH1.0-6PWB (J5, 2026-12-03): 2.9, as JST's SM06B-SRSS-TB it replaces; not read off XUNPU's drawing.
# JUSHUO AFC01-S30FCA-00 (J1, on the top since 2026-12-03): 2.0, JLC's listing.
NO_MODEL = {"JST_ZH_S": 3.7, "JST_PH_S": 5.5, "XUNPU_WAFER-SH1.0": 2.9, "JUSHUO_AFC01": 2.0}
# The part on the board is not as high as the footprint's KiCad model: C1 is TA6R3M220AR18 (C49332975), 1.9 high,
# on KiCad's 7343-31 footprint (the same pads; its model is 3.1)
HEIGHT = {"C1": 1.9}

GREEN, DARK, CREAM, TAN = (0.16, 0.42, 0.26), (0.25, 0.25, 0.27), (0.92, 0.9, 0.82), (0.75, 0.55, 0.2)


def load():
    """The board's data and its 3D models' vertices, refreshed from the .kicad_pcb when that is newer."""
    dump = os.path.join(HERE, "x2201_breakout_dummy_dump.py")
    newest = max(map(os.path.getmtime, (BOARD_PCB, dump)))
    if (not os.path.exists(PARTS_JSON) or newest > os.path.getmtime(PARTS_JSON)) and os.path.exists(KICAD_PY):
        subprocess.run([KICAD_PY, dump], check=True, stderr=subprocess.DEVNULL)
    if (not os.path.exists(MODELS_NPZ) or newest > os.path.getmtime(MODELS_NPZ)) and os.path.exists(KICAD_CLI):
        import trimesh

        with tempfile.TemporaryDirectory() as tmp:
            glb = os.path.join(tmp, "b.glb")
            subprocess.run([KICAD_CLI, "pcb", "export", "glb", "--subst-models", "-f", "-o", glb, BOARD_PCB],
                           check=True, capture_output=True)
            scene = trimesh.load(glb)
            v = np.asarray(scene.to_geometry().vertices) * 1000.0
        # GLB is y-up: (x, y, z) = (KiCad X, height over the board's bottom, KiCad Y)
        np.savez_compressed(MODELS_NPZ, v=v[:, [0, 2, 1]])
    with open(PARTS_JSON) as fh:
        data = json.load(fh)
    return data, np.load(MODELS_NPZ)["v"]


def build(data, verts):
    """-> (board, [(ref, block, colour)]) in this file's coordinates (y = H - Y, z = 0 the bottom face)."""
    X0, Y0, W, H = data["board"]
    assert (X0, Y0) == (0, 0), "the breakout's outline no longer starts at (0, 0)"
    board = rbox(0, 0, 0, W, H, T, CORNER)
    for x, Y, d, _ in data["holes"]:
        board -= cyl(x, H - Y, -1, T + 1, d / 2)
    up = verts[verts[:, 2] > T + 0.05]          # above the board's top: the top parts' models
    down = verts[verts[:, 2] < -0.05]           # under its bottom: the bottom parts'
    blocks = []
    for p in data["parts"]:
        if p["courtyard"] is None or p["ref"] in SKIP:
            continue
        bottom = p["side"] == "B"
        if p["model"]:
            cx0, cY0, cx1, cY1 = p["courtyard"]
            src = down if bottom else up
            v = src[(src[:, 0] > cx0) & (src[:, 0] < cx1) & (src[:, 1] > cY0) & (src[:, 1] < cY1)]
            if len(v) == 0:
                raise SystemExit(f"{p['ref']}: no 3D model inside its courtyard")
            (x0, Ym, lo), (x1, YM, hi) = v.min(0), v.max(0)
            z0, z1 = (lo, 0) if bottom else (T, hi)
            if p["ref"] in HEIGHT:
                z0, z1 = (-HEIGHT[p["ref"]], 0) if bottom else (T, T + HEIGHT[p["ref"]])
        else:
            k = next(k for k in NO_MODEL if p["footprint"].startswith(k))
            x0, Ym, x1, YM = p["fab"]
            z0, z1 = (-NO_MODEL[k], 0) if bottom else (T, T + NO_MODEL[k])
        y0, y1 = H - YM, H - Ym
        if p["ref"] in ROUND:
            r = max(x1 - x0, y1 - y0) / 2
            b = cyl((x0 + x1) / 2, (y0 + y1) / 2, z0, z1, r)
        else:
            b = box(x0, y0, z0, x1, y1, z1)
        colour = CREAM if p["footprint"].startswith(("JST", "Hirose")) else TAN if p["ref"] == "C1" else DARK
        blocks.append((p["ref"], b, colour))
    return board, blocks


def solid(board, blocks):
    m = board
    for _, b, _ in blocks:
        m += b
    return m


def main():
    data, verts = load()
    board, blocks = build(data, verts)
    whole = solid(board, blocks)
    tm = to_trimesh(whole)
    if len(whole.decompose()) != 1 or not tm.is_watertight:
        raise SystemExit("the breakout dummy is not one watertight solid")
    lo, hi = whole.bounding_box()[:3], whole.bounding_box()[3:]
    print(f"x2201_breakout_dummy: one watertight solid, x {lo[0]:.2f}..{hi[0]:.2f}, y {lo[1]:.2f}..{hi[1]:.2f}, "
          f"z {lo[2]:.2f}..{hi[2]:.2f}")
    for ref, b, _ in blocks:
        bb = b.bounding_box()
        h = bb[5] - T if bb[5] > T else -bb[2]
        print(f"  {ref:3s} x {bb[0]:6.2f}..{bb[3]:6.2f}  y {bb[1]:6.2f}..{bb[4]:6.2f}  {h:4.2f} high "
              f"{'(bottom)' if bb[2] < 0 else ''}")
    os.makedirs(OUT, exist_ok=True)
    tm.export(os.path.join(OUT, "x2201_breakout_dummy.stl"))
    if lo[2] < 0:
        raise SystemExit("a part hangs under the board: the dummy no longer prints flat")

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    scene = [(board, GREEN)] + [(b, c) for _, b, c in blocks]
    fig, axes = plt.subplots(1, 3, figsize=(18, 7), dpi=100)
    for ax, (title, el, az) in zip(axes, (("top, car's front up", 89.9, -90), ("from the right rear", 35, -30),
                                          ("from below", -40, -30))):
        ax.imshow(render(scene, el, az, size=(560, 640)))
        ax.set_title(title)
        ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "x2201_breakout_dummy_preview.png"))


if __name__ == "__main__":
    main()
