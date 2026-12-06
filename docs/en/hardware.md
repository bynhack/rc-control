# Hardware

**English** | [繁體中文](../zh-TW/hardware.md) | [简体中文](../zh-CN/hardware.md)

## 3D-printed parts

All models are parametric Python scripts (manifold3d) in [`cad`](../../cad). The STLs are in `cad/out/`. The `*_viewer.html` and `*_assembly.html` files are assembly previews you can open in a browser.

| Model | Parts |
|---|---|
| `p4_case.py` | A desk case for the P4 board: the screen tray `p4_tray.stl`; the stand on the MOZA base `p4_stand.stl`, with a slot for a 100 × 45 two-driver box speaker and room for the ELRS Nano; and `p4_multi_cover.stl`, which carries the 4-in-1 module on the stand's back wall |
| `x2201_cage.py` | Test cage for the Geeks X2201 cab: the room inside the shell, for a driver-view Ascent Lite+ camera |
| `x2201_liner.py` | Height map of the X2201 black inner liner from a 3D scan (point cloud), `x2201_liner.npz`; the mount checks against it; also a printable replica, `x2201_liner_replica.stl` |
| `x2201_datum.py` | X2201 reference points and how the coordinate systems map (car, chassis, the main board in KiCad). The other X2201 scripts take their numbers from here |
| `x2201_cabin_blower.py` | The X2201's in-car support: a floor plate with the VTX, a side blower and the camera's arms, one part; one script, four versions. Its dimensions come from `x2201_cabin_pod.py`, `x2201_roof_pod.py` and a few earlier scripts, which stay for that |
| `kids_dock.py` | An alternative P4 case: a kids' desk stand |

The comment at the top of each script says how to orient the print and which screws it takes. Parameters marked `MEASURE` should be measured on your own part with calipers before you print. The geometry and preview helpers they share are in `cad.py`.

```bash
cd cad
python3 -m venv .venv
.venv/bin/pip install manifold3d numpy trimesh matplotlib scipy
.venv/bin/python p4_case.py
```

## X2201 main board (V1)

The X2201's confirmed hardware plan, its parts and wiring, is in [hardware/PLAN.md](../../hardware/PLAN.md) (Traditional Chinese). The board drawn from it is [`hardware/x2201-mainboard`](../../hardware/x2201-mainboard): 40 × 40 mm, held by one M2 screw on a chassis boss and located by a post, inside the 40 × 60 mm room on the chassis.

- **One power input**: the 2S battery solders to the board, through a reverse guard (Q1).
- **ESC on the board**: a TI DRV8874 H-bridge drives the 260 motor through a ZH2.0 plug, current-limited to about 4.9 A.
- **5 V BEC on the board**: an LMR51430 buck, about 2–2.5 A, for the ESP32, the EP2, the servo, the fan and the IR LED.
- **Controller**: an ESP32-S3 SuperMini, hand-soldered on header pins, its USB-C off the board's end.
- **Plugs**: all side-entry ZH1.5 (EP2, VTX, servo, fan, power button), mouths facing out, so nothing stands up.
- **Power button**: momentary. Press to turn on (the S3 then holds the power with its TX pin); press again to turn off.

The board's shape can change to fit the car; the parts and wiring follow PLAN.md. Earlier boards (v3 to v9) were removed on 2026-11-16 and are in git history up to commit `56bd000`.

## X2201 boards (V2)

The later cars run on two boards joined by one 30-way 0.5 mm FFC (the first cars keep the V1 main board above):

- **Core board**, [`hardware/core`](../../hardware/core): 24 × 36 mm, 6 layers. ESP32-S3-MINI-1, the gyro, a DRV8874 brushed ESC, the 5 V buck and the battery's reverse guard; the battery and the motor solder to it. Ordered from JLC on 2026-11-25, waiting to be tested. It lies module up in a printed case on the chassis' left ([`cad/x2201_core_case.py`](../../cad/x2201_core_case.py)).
- **Breakout board**, [`hardware/x2201-breakout`](../../hardware/x2201-breakout): 32 × 40 mm, 2 layers, plugs only. Servo and outside-ESC plugs (PH2.0, each signal through 220 Ω), lights, fan and power button on one PH2.0 6P, the VTX on an SH1.0 6P, the EP2 soldered on, the IR LED. On the chassis' M2 boss and locating post. Placed in KiCad, routed in EasyEDA (v4), not ordered yet.

The parts and wiring follow [hardware/PLAN.md](../../hardware/PLAN.md) (Traditional Chinese).

## Lap-timing transponder

Each car carries a transponder that flashes its car number on a 940 nm IR LED, so the finish-line arch can tell the cars apart (up to 8). The X2201 has it built in: V1 has the IR LED at the main board's rear edge; V2 drives it from the core board, the LED standing at the breakout board's rear edge. The other cars use the small board in [`hardware/transponder`](../../hardware/transponder) (15 × 22 mm).

- **Circuit**: a CH32V003J4M6 makes 38 kHz bursts on PC4 (TIM1_CH4); an AO3400 drives the LED at about 110 mA through 33 Ω, about 10 mA on average.
- **Car number**: set when flashing, `make flash CAR=3` (1–15). Flashed without `CAR`, it falls back to the solder jumpers: 1 plus the closed ones (+1, +2, +4).
- **J1**: 5V, GND, SWIO (2.54 mm). Wire it to any servo plug's + and − on the car's receiver. The WCH-LinkE goes on the same pins for flashing.
- **LED**: a 3 mm 940 nm LED, in the board or on two wires. It must see up through a window or a thin plastic shell.
- **Frame**: header burst 4T, gap 2T, then 8 bits LSB first (burst 1T, gap 1T = 0 or 2T = 1): the car number and its complement, then a 1T stop burst. T = 400 µs. Frames repeat after a random 4–12 ms gap.
- **Firmware**: [`firmware/transponder`](../../firmware/transponder), built with [ch32fun](https://github.com/cnlohr/ch32fun) (`make`, `make flash CAR=n`).

```bash
cd hardware/transponder
python3 gen_sch.py
FAB=1 /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen_pcb.py
```

The board scripts share `hardware/pcbgen.py` (layout) and `hardware/schgen.py` (schematic).
