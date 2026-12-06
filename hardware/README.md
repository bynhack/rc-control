# hardware

Boards for the cars (KiCad). 車上用的電路板 · 车上用的电路板

- [PLAN.md](PLAN.md): the X2201's confirmed hardware plan, the parts and the wiring. The board's shape can change to suit the car; the parts and wiring follow this.
- [ROADMAP.md](ROADMAP.md): where the boards are going.
- [`x2201-mainboard`](x2201-mainboard): the X2201 main board V1 (the first cars still run on it: kept for troubleshooting), 40 × 40 mm, on one M2 screw and a locating post. ESP32-S3 SuperMini, DRV8874 brushed ESC, 5 V buck (about 2–2.5 A), side-entry ZH plugs, push-button power, the IR LED on board. Ordered from JLC on 2026-11-17 (commit `a1125d9`).
- [`core`](core): the X2201 core board, 24 × 36 mm, 6 layers: ESP32-S3-MINI-1, gyro, DRV8874 brushed ESC, 5 V buck. Ordered from JLC on 2026-11-25, waiting to be tested.
- [`x2201-breakout`](x2201-breakout): the X2201 breakout board, 32 × 40 mm, plugs only, cabled to the core by a 30-way FFC; on the chassis' M2 boss and post. v4, routed in EasyEDA, not ordered.
- [`core-v3`](core-v3): the core board V3, a draft: 20 × 25 mm, the ESP32-S3-MINI-1U, the gyro, the lap IR LED, two buttons and the EP2's four holes (no USB-C: flashed through test hooks on the pins), on two rows of 1.27 mm pins. Placed on trial, no schematic yet.
- [`expansion-v3`](expansion-v3): the standard expansion board the core V3 is soldered onto, for the X2201, 40 × 40 mm, parts on both sides: the brushed ESC, the 5 V buck, the stock servo's driver, the plugs. Placed on trial, with the core stacked on it in the renders.
- [`transponder`](transponder): the lap-timing transponder on its own, for the other cars.

Earlier boards (v3 to v9) were removed on 2026-11-16; they're in git history up to commit `56bd000`. The no-ESP32 draft (`x2201-simple`) and the stacked breakout designs were removed on 2026-12-03.

Docs: [English](../docs/en/hardware.md#x2201-main-board-v1) · [繁體中文](../docs/zh-TW/hardware.md#x2201-主板v1) · [简体中文](../docs/zh-CN/hardware.md#x2201-主板v1)

`pcbgen.py` and `schgen.py` are the helpers the boards' `gen_pcb.py` / `gen_sch.py` share. `lib/` holds symbols KiCad doesn't ship. See [lib/README.md](lib/README.md).
