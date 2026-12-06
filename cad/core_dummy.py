"""A 1:1 dummy of the core board (hardware/core), the FFC version as
ordered (2026-11-25): to try in the car on the X2201 breakout board and its
case (cad/x2201_core_case.py) before the real one arrives. The
places come from core.kicad_pcb; the ordered EasyEDA board has the same
placement but for R9 and R10 (0402s, left out here anyway).

What it shows: the 24 x 36 x 1.6 board with its 1.0 corners, and every
part that matters for the envelope as a plain block at its real place and
real height, on both faces. Nothing is retyped: the places come from
hardware/core/core.kicad_pcb through core_dummy_dump.py (which runs under
KiCad's Python and writes core_dummy_parts.json; this script calls it
when the board is newer than the JSON). A block's outline is the
footprint's Fab-layer box, which for these footprints is the body; its
height comes from HEIGHT below, by footprint.

Printing: the board has parts on both faces, so it cannot lie flat in one
piece. It is split at the board's mid-plane into two halves, each lying
on its cut face with its parts up:
  out/core_dummy_top.stl      0.8 of board + the top's parts,    4.0 high
  out/core_dummy_bottom.stl   0.8 of board + the bottom's parts, 1.9 high
Print both as they are (cut face on the bed), no supports, 0.2 mm layers
or finer (0.12 if the printer does it: the smallest blocks are 0.8 wide
and 0.5 high), 0.4 nozzle. Glue them back to back with a drop of CA, the
outlines flush; the bottom half is already turned over, so it goes on
like a page turned about the board's long axis. The USB-C's block hangs
0.15 over the board's end: that needs no support.
  out/core_dummy.stl is the two together, as the board really is: for
looking at, or for a resin printer; FDM would need supports under it.

Left out, on purpose:
  - the 0402 parts (1.0 x 0.5 x 0.5): one extrusion wide, they print as
    hairs and say nothing about the size. INCLUDE_0402 puts them back.
  - the battery's and motor's solder pads, the test point: flat copper.
  - the USB-C's legs through the board (they stick out of the bottom
    about 1 mm with solder).
  (The draft v0 board had 24 castellated edge pads; EDGE_PADS still marks
  them if a board has them. The FFC version has none.)

Assumed (the rest is from the datasheets' body sizes):
  - the module is its 15.4 x 20.5 outline, 2.4 high over the shield can
    and 0.8 (its own bare PCB) over the antenna end, the can being the
    15.4 x 15.4 box the footprint draws on Fab. MODULE_STEP = False makes
    it one 2.4 block instead.
  - the module's antenna end is 0.4 in from the board's end, as placed.
  - 0603 capacitor and LED 0.8 high, SOT-353 1.0, SOD-323 as its Fab box
    (1.8 x 1.4, a little over the 1.7 x 1.25 body).
  - the inductor is drawn 4.2 x 3.9 on Fab; its 4.2 x 4.2 body is used.
  - the cable socket J2 (Hirose FH12S-30S-0.5SH(55), on the bottom) 2.4
    high, as hardware/core/README.md has it; KiCad's model of the FH12 is
    2.0. 2.4 is the worse case for the stack on the breakout.
  - the PTC fuse F1 (0805) 0.9 high.

Coordinates: KiCad's Y runs down, so (X, Y) with z up would be mirrored.
Here x = X, y = H - Y: looking down on the top with the antenna away from
you, the DRV8874 is on the left, as in hardware/core/top.png. z = 0 is the
board's bottom face.

Run:  python core_dummy.py  -> out/core_dummy_top.stl, core_dummy_bottom.stl,
      core_dummy.stl, core_dummy_preview.png
"""

import json
import os
import subprocess

from manifold3d import Manifold

from cad import OUT, box, cyl, rbox, render, to_trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS_JSON = os.path.join(HERE, "core_dummy_parts.json")
BOARD_PCB = os.path.normpath(os.path.join(HERE, "../hardware/core/core.kicad_pcb"))
KICAD_PY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"

T = 1.6  # the board's thickness
CORNER_R = 1.0
SPLIT = T / 2  # where the two printed halves part

EDGE_PADS = "mark"  # "mark": 1.2 x 0.4 square nicks; "notch": the true half-holes; None: plain edges
MARK_W, MARK_D = 1.2, 0.4
INCLUDE_0402 = False
MODULE_STEP = True  # the module's antenna end at its PCB's height, not the can's
MODULE = (15.4, 20.5)  # ESP32-S3-MINI-1's outline
MODULE_PCB_T = 0.8

# Height above the board, by footprint (startswith). None = no body, not modelled.
HEIGHT = {
    "ESP32-S3-MINI-1": 2.4,
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12": 3.2,
    "HTSSOP-16": 1.2,
    "L_Changjiang_FXL0420": 2.0,
    "SOT-23": 1.1,  # also SOT-23-5, SOT-23-6
    "SOT-353": 1.0,
    "C_1206": 1.6,
    "C_0805": 1.25,
    "C_0603": 0.8,
    "LED_0603": 0.8,
    "Diodes_PowerDI3333": 0.8,
    "D_SOD-323": 1.0,
    "LGA-14_3x2.5mm": 0.86,
    "Hirose_FH12": 2.4,
    "Fuse_0805": 0.9,
    "R_0805": 0.5,
    "C_0402": 0.5,
    "R_0402": 0.5,
}
BODY = {"L_Changjiang_FXL0420": (4.2, 4.2)}  # where the Fab box is not the body: centred on the footprint
SKIP = ("JL", "JR", "W1", "W2", "W3", "W4", "TP1")  # pads only

GREEN, DARK, SILVER = (0.16, 0.42, 0.26), (0.25, 0.25, 0.27), (0.75, 0.76, 0.78)


def load():
    """The board's data, refreshed from the .kicad_pcb when that is newer."""
    dump = os.path.join(HERE, "core_dummy_dump.py")
    stale = not os.path.exists(PARTS_JSON) or max(map(os.path.getmtime, (BOARD_PCB, dump))) > os.path.getmtime(PARTS_JSON)
    if stale and os.path.exists(KICAD_PY):
        subprocess.run([KICAD_PY, dump], check=True, stderr=subprocess.DEVNULL)
    elif stale:
        print("core_dummy_parts.json is older than the board and KiCad's Python is not here: using it as it is")
    with open(PARTS_JSON) as fh:
        return json.load(fh)


def height(fp):
    for k, h in HEIGHT.items():
        if fp.startswith(k):
            return h
    raise KeyError(f"no height for footprint {fp}: add it to HEIGHT or SKIP")


def build(data):
    """-> (board, [(ref, block, colour)]) as the board really is: z 0..T, top parts above, bottom parts below."""
    W, H = data["board"]
    board = rbox(0, 0, 0, W, H, T, CORNER_R)
    for X, Y, d in data["edge_holes"] if EDGE_PADS else []:
        y = H - Y
        if EDGE_PADS == "notch":
            board -= cyl(X, y, -1, T + 1, d / 2)
        else:
            board -= box(X - MARK_D, y - MARK_W / 2, -1, X + MARK_D, y + MARK_W / 2, T + 1)

    blocks = []
    for p in data["parts"]:
        fp, ref = p["footprint"], p["ref"]
        if ref in SKIP or (not INCLUDE_0402 and "_0402_" in fp):
            continue
        h = height(fp)
        x0, Y0, x1, Y1 = p["body"]
        for k, (bx, by) in BODY.items():
            if fp.startswith(k):
                x0, Y0, x1, Y1 = p["x"] - bx / 2, p["y"] - by / 2, p["x"] + bx / 2, p["y"] + by / 2
        y0, y1 = H - Y1, H - Y0  # the Y flip
        up = p["side"] == "F"

        def block(x0, y0, x1, y1, h):
            return box(x0, y0, T, x1, y1, T + h) if up else box(x0, y0, -h, x1, y1, 0)

        if fp.startswith("ESP32-S3-MINI-1"):
            # Fab draws the can; the module's PCB runs on from the can's far end to the antenna end
            cx = (x0 + x1) / 2
            mx0, mx1, my1 = cx - MODULE[0] / 2, cx + MODULE[0] / 2, y0 + MODULE[1]
            if MODULE_STEP:
                blocks.append((ref, block(mx0, y0, mx1, my1, MODULE_PCB_T), GREEN))
                blocks.append((ref, block(x0, y0, x1, y1, h), SILVER))
            else:
                blocks.append((ref, block(mx0, y0, mx1, my1, h), SILVER))
            continue
        blocks.append((ref, block(x0, y0, x1, y1, h), SILVER if fp.startswith("USB_C") else DARK))
    return board, blocks


def union(board, blocks):
    m = board
    for _, b, _ in blocks:
        m += b
    return m


def check(name, m):
    tm = to_trimesh(m)
    if m.is_empty() or len(m.decompose()) != 1 or not tm.is_watertight:
        raise SystemExit(f"{name}: not one watertight solid")
    lo, hi = m.bounding_box()[:3], m.bounding_box()[3:]
    print(f"{name}: one watertight solid, {hi[0]-lo[0]:.2f} x {hi[1]-lo[1]:.2f} x {hi[2]-lo[2]:.2f} mm, "
          f"x {lo[0]:.2f}..{hi[0]:.2f}, y {lo[1]:.2f}..{hi[1]:.2f}, z {lo[2]:.2f}..{hi[2]:.2f}")
    return tm


def save_preview(scenes, path):
    """Like cad.preview, but portrait tiles in one row: the board is taller than wide."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, len(scenes), figsize=(5.2 * len(scenes), 7.6), dpi=100)
    for ax, (title, parts, elev, azim) in zip(axes, scenes):
        ax.imshow(render(parts, elev, azim, size=(520, 720)))
        ax.set_title(title, fontsize=12)
        ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(path)


def main():
    data = load()
    W, H = data["board"]
    board, blocks = build(data)
    whole = union(board, blocks)

    big = 100
    top = (whole ^ box(-big, -big, SPLIT, big, big, big)).translate([0, 0, -SPLIT])
    # the bottom half turned over about the board's long axis, back onto x 0..W
    bottom = (whole ^ box(-big, -big, -big, big, big, SPLIT)).rotate([0, 180, 0]).translate([W, 0, SPLIT])

    os.makedirs(OUT, exist_ok=True)
    for name, m in (("core_dummy_top", top), ("core_dummy_bottom", bottom), ("core_dummy", whole)):
        check(name, m).export(os.path.join(OUT, name + ".stl"))

    # which way round: the antenna and the USB-C at opposite ends, the DRV8874 on the left seen from the top
    at = {p["ref"]: (p["x"], H - p["y"]) for p in data["parts"]}
    assert at["J1"][1] < H / 2 < at["U1"][1] and at["U5"][0] < W / 2, "the model is mirrored or turned"
    n_top = len({r for r, b, _ in blocks if b.bounding_box()[5] > T})
    n_bot = len({r for r, b, _ in blocks if b.bounding_box()[2] < 0})
    left = sorted(p["ref"] for p in data["parts"] if p["ref"] not in SKIP and p["ref"] not in {r for r, _, _ in blocks})
    print(f"blocks: {n_top} parts on top, {n_bot} on the bottom; left out: {len(left)} ({' '.join(left)})")
    if data["edge_holes"]:
        print(f"edge pads: {len(data['edge_holes'])} as {EDGE_PADS}, y from the antenna end "
              f"{min(h[1] for h in data['edge_holes']):.2f} .. {max(h[1] for h in data['edge_holes']):.2f}")
    else:
        print("edge pads: none (the FFC version)")

    scene = [(board, GREEN)] + [(b, c) for _, b, c in blocks]
    save_preview(
        [
            ("top, antenna away (as top.png)", scene, 89.9, -90),
            ("bottom, antenna away (as bottom.png)", scene, -89.9, 90),
            ("the board as it is", scene, 35, -60),
            ("from below", scene, -35, -120),
            ("as printed: top half, bottom half", [(top, GREEN), (bottom.translate([W + 6, 0, 0]), GREEN)], 40, -70),
        ],
        os.path.join(OUT, "core_dummy_preview.png"),
    )


if __name__ == "__main__":
    main()
