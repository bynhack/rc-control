"""Schematic for the core board, read from the board so the nets are the same, and a netlist to check by eye.

  python3 gen_sch.py   (after gen_pcb.py), with KiCad's Python
  -> core.kicad_sch, core.pdf, core-netlist.txt

The schematic is labels on pins, no wires (schgen.py): it is for reading and for KiCad's ERC, not a drawing.
core-netlist.txt lists every net with the pins on it, each IC pin with the name KiCad's symbol gives it: that
is what the nets were checked against (README.md, the review).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pcbnew  # noqa: E402
from schgen import block, lib_symbol, write  # noqa: E402

BOARD = os.path.join(HERE, "core.kicad_pcb")
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
MOS = {"1": "G", "2": "S", "3": "D"}
SYMBOL = {
    "U1": ("RF_Module:ESP32-S3-MINI-1", None),
    "U2": ("Sensor_Motion:LSM6DS3", None),            # LSM6DSV16X: the same package and pins
    "U3": ("Regulator_Linear:AP2204K-1.5", None),     # AP2112K-3.3: the same pins
    "U4": ("Regulator_Switching:LMR51430", None),
    "U5": ("rc_control:DRV8874", None),
    "U6": ("74xGxx:74LVC1G125", None),                # 74AHCT1G125: the same pins
    "J1": ("Connector:USB_C_Receptacle_USB2.0_16P", None),
    "J2": ("Connector_Generic:Conn_01x30", None),
    "TP": ("Connector:TestPoint", None),
    "D7": ("Device:LED", None), "D4": ("Device:D", None), "D8": ("Device:D", None),
    "F": ("Device:Polyfuse", None),
    "D": ("Device:D_Schottky", None),
    "Q2": ("Device:Q_PMOS", MOS),
    "Q1": ("Device:Q_NMOS", {"1": "S", "2": "S", "3": "S", "4": "G", "5": "D"}),
    "Q": ("Device:Q_NMOS", MOS),
    "W": ("Connector_Generic:Conn_01x01", None),
    "R": ("Device:R", None), "C": ("Device:C", None), "L": ("Device:L", None),
}
NOTES = {
    "W1": "battery +, a solder pad on the bottom", "W2": "battery -, a solder pad on the bottom",
    "W3": "motor, OUT1, a solder pad on the bottom", "W4": "motor, OUT2, a solder pad on the bottom",
    "J2": "the cable to the breakout board: 30-way 0.5 mm FFC, pin 1 at the USB end; 5 V on 7-11, the VTX's supply (battery voltage) on 2-3",
    "Q1": "reverse guard in the battery's negative lead, drain to BAT-, source to GND; 2S only",
    "U4": "5 V buck, about 2-2.5 A: 0.6 V x (1 + 22k / 3k). EN from the button (D4) or the S3's TX (D5, R34), held off by R16",
    "U5": "brushed ESC, PWM mode (PMODE high): IN1 / IN2 = IO12 / IO11. ITRIP = 3.3 V / (450 uA/A x 2.2k) = 3.3 A. "
          "nFAULT to IO8 (R37 pulls it up), IPROPI to IO7",
    "U3": "3V3 from the board's 5 V (D1) or the USB's VBUS (D2)",
    "U6": "the lights' data, 3.3 V in, 5 V out; /OE low",
    "U2": "gyro LSM6DSV16X, I2C 0x6A (SA0 low, CS high), INT1 to IO16",
    "Q2": "VTX power, on when IO42 is high (Q3); off at reset. Vgs is the battery's voltage: 2S only as it is (AO3401: 12 V)",
    "D4": "1N4148WS, not a Schottky (leakage through R28, as on the main board)",
    "D8": "clamps EN to the battery: on USB alone (VIN = 0) HOLD would lift EN past its limit. 1N4148WS, not a Schottky (leakage into R16)",
    "F1": "resettable fuse ahead of the VTX switch: holds 1.1 A, trips 2.2 A. The button's feed (R33) hangs on it too",
    "R40": "U6's input floats while the S3 is in reset",
    "C27": "100 nF at the buck's VIN and GND pins",
    "R28": "with R33: BTN = 0.82 x VBAT",
    "R33": "in series with the power button's battery end: a short to ground there is a few mA",
    "U1": "ESP32-S3-MINI-1-N8. The GPIOs are this board's own (README.md), not the main board's",
}


def pin_names(lib_id):
    body, _ = lib_symbol(lib_id)
    out = {}
    for p in re.finditer(r"\(pin \w+ \w+", body):
        pb = block(body, p.start())
        nu, na = re.search(r'\(number "([^"]*)"', pb), re.search(r'\(name "([^"]*)"', pb)
        if nu:
            out[nu.group(1)] = na.group(1) if na else ""
    return out


def symbol(ref):
    return SYMBOL[ref] if ref in SYMBOL else SYMBOL["TP" if ref.startswith("TP") else ref[0]]


def parts(board):
    out, col = [], {}
    mods = sorted(board.GetFootprints(), key=lambda m: (m.GetReference()[0], len(m.GetReference()), m.GetReference()))
    for m in mods:
        ref = m.GetReference()
        sym, pm = symbol(ref)
        nets = {}
        for p in m.Pads():
            if p.GetNumber() == "":
                continue
            nets.setdefault(p.GetNumber(), p.GetNetname() or "NC")
        _, pins = lib_symbol(sym)
        if pm:
            nets = {pm[k]: v for k, v in nets.items()}
        for k in pins:                               # what the footprint has no pad for, or leaves open
            nets.setdefault(k, "NC")
        nets = {k: v for k, v in nets.items() if k in pins}
        kind = "J" if ref[0] in "JW" else ("C" if ref[0] == "L" else (ref[0] if ref[0] in "UT" else ("DQ" if ref[0] in "DQF" else ref[0])))
        x0, dx, dy, rows = {"U": (60, 95, 95, 3), "T": (100, 20, 0, 1), "J": (250, 40, 45, 6), "DQ": (340, 22, 26, 9), "R": (395, 17, 21, 12),
                            "C": (470, 17, 21, 12)}[kind]
        i = col.setdefault(kind, [0])
        x, y = x0 + dx * (i[0] // rows), 45 + dy * (i[0] % rows)
        i[0] += 1
        out.append((ref, sym, m.GetValue(), "", (x, y), nets, NOTES.get(ref, "")))
    flags = ["5V", "GND", "VBAT", "BAT_N", "VBUS", "VLDO", "VTX"]
    out += [(f"#FLG{i + 1:02d}", "power:PWR_FLAG", "PWR_FLAG", "", (60 + 15 * i, 330), {"1": n}, "") for i, n in enumerate(flags)]
    return out


def netlist(board, path):
    names = {}
    nets = {}
    for m in board.GetFootprints():
        ref = m.GetReference()
        sym, pm = symbol(ref)
        if ref[0] == "U" or ref == "J1":
            names.setdefault(sym, pin_names(sym))
        seen = set()
        for p in m.Pads():
            k = (p.GetNumber(), p.GetNetname())
            if p.GetNumber() == "" or k in seen:
                continue
            seen.add(k)
            nm = names.get(sym, {}).get(p.GetNumber(), "")
            if pm:
                nm = pm.get(p.GetNumber(), "")
            val = f" [{m.GetValue()}]" if ref[0] in "RCDLQ" else ""
            nets.setdefault(p.GetNetname() or "(not connected)", []).append(f"{ref}.{p.GetNumber()}" + (f" ({nm})" if nm else "") + val)
    with open(path, "w") as f:
        f.write("Core board: every net and the pins on it, read from core.kicad_pcb.\n"
                "IC pins carry the name KiCad's symbol gives that pin number; FETs G / S / D; diodes: pin 1 is the cathode.\n\n")
        for n in sorted(nets):
            f.write(n + "\n")
            for item in sorted(nets[n], key=lambda s: (s[0], len(s.split(".")[0]), s)):
                f.write("    " + item + "\n")
    print("wrote", path)


if __name__ == "__main__":
    b = pcbnew.LoadBoard(BOARD)
    sch = os.path.join(HERE, "core.kicad_sch")
    write(sch, "core", "Core board", "0", "24 x 36 core board, FFC to a breakout board: ESP32-S3-MINI-1, DRV8874, 5 V buck, gyro, USB-C. Experimental",
          parts(b), "6b1d3c1e-2201-4a00-9000-000000000020", paper="A1")
    netlist(b, os.path.join(HERE, "core-netlist.txt"))
    subprocess.run([CLI, "sch", "export", "pdf", "-o", os.path.join(HERE, "core.pdf"), sch], capture_output=True)
    rpt = os.path.join(HERE, "core-erc.rpt")
    subprocess.run([CLI, "sch", "erc", "--severity-all", "-o", rpt, sch], capture_output=True)
    lines = open(rpt).read().splitlines()
    os.remove(rpt)
    kinds = {}
    for l in lines:
        if l.startswith("["):
            kinds[l.split("]")[0][1:]] = kinds.get(l.split("]")[0][1:], 0) + 1
    print("ERC:", kinds or "clean")
    for i, l in enumerate(lines):
        if l.startswith("[") and not l.startswith(("[lib_symbol", "[footprint", "[no_connect_connected", "[endpoint_off_grid")):
            print("  ", l[:110], "|", " ".join(x.strip() for x in lines[i + 1:i + 4])[:160])
