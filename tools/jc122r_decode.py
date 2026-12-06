#!/usr/bin/env python3
"""Decode the JC-122R-2.4G receiver's data line (RF chip pin 5 -> MCU).

Reads a sigrok capture (.sr) and prints one line per frame, or only the frames
that change with --changes. Protocol: docs/en/toy-board.md.

    python3 tools/jc122r_decode.py capture.sr --channel 1 --changes
"""
import argparse
import subprocess

import numpy as np


def rev(x):
    return int(f"{x:08b}"[::-1], 2)


def frames(path, channel):
    meta = subprocess.run(["sigrok-cli", "-i", path, "--show"], capture_output=True, text=True).stdout
    rate = 2e6
    for line in meta.splitlines():
        if "samplerate" in line.lower():
            v = line.split(":")[-1].strip().split()[0]
            unit = line.split(":")[-1].strip().split()[1].lower() if len(line.split(":")[-1].split()) > 1 else "hz"
            rate = float(v) * {"khz": 1e3, "mhz": 1e6}.get(unit, 1)
    raw = subprocess.run(["sigrok-cli", "-i", path, "-O", "binary"], capture_output=True).stdout
    b = (np.frombuffer(raw, dtype=np.uint8) >> channel) & 1
    edges = np.flatnonzero(np.diff(b))
    level = b[edges + 1]
    bits, start = [], None
    for i in range(len(edges) - 1):
        us = (edges[i + 1] - edges[i]) / rate * 1e6
        if level[i] == 1:  # data is in the high pulses: ~365 us = 1, ~52 us = 0
            if us > 2000:  # idle gap between frames
                if len(bits) == 48:
                    yield start, bytes(int("".join(map(str, bits[k:k + 8])), 2) for k in range(0, 48, 8))
                bits, start = [], None
            else:
                start = edges[i] / rate if start is None else start
                bits.append(1 if us > 200 else 0)


def describe(t, f):
    nibbles = [n for x in f for n in (x >> 4, x & 15)]
    ok = not np.bitwise_xor.reduce(nibbles)
    if f[0] >> 4 == 2:
        return f"{t:8.3f}s  no signal" + ("" if ok else "  BAD CHECK")
    fl = f[1]
    thr = ("fwd " if fl & 0x80 else "rev " if fl & 0x40 else "") + str(rev(f[2]))
    st = (("left " if fl & 0x20 else "right ") if rev(f[3]) else "") + str(rev(f[3]))
    trim_a = (-1 if fl & 0x10 else 1) * rev(f[4])
    extra = f"speed bit {fl & 1}" + ("  LIGHT" if fl & 0x04 else "")
    return (f"{t:8.3f}s  {f.hex(' ').upper()}  throttle {thr:>8}  steer {st:>9}  "
            f"trimA {trim_a:+3d}  trimB {rev(f[5]):2d}  {extra}" + ("" if ok else " BAD CHECK"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("capture")
    p.add_argument("--channel", type=int, default=1)
    p.add_argument("--changes", action="store_true", help="print only frames that differ from the previous one")
    a = p.parse_args()
    prev = None
    for t, f in frames(a.capture, a.channel):
        if a.changes and f == prev:
            continue
        print(describe(t, f))
        prev = f


if __name__ == "__main__":
    main()
