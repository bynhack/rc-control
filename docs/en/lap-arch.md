# Lap-timing arch

**English** | [繁體中文](../zh-TW/lap-arch.md) | [简体中文](../zh-CN/lap-arch.md)

The arch over the finish line reads each car's IR transponder (see [Hardware](hardware.md#lap-timing-transponder)), works out every car's crossing time and lap time, sends the crossings to the venue server over WiFi, and prints them on its USB serial. The first version uses off-the-shelf parts wired by hand, no PCB. Firmware: [`firmware/lap-arch`](../../firmware/lap-arch).

> Status: running on the ESP32-S3-Zero; real car transponders are read reliably over USB. Sending over WiFi is new (2026-12-16) and has passed a simulated test against the server, not yet a run with real cars.

## How it works

- Each car sends its number from D6 on its main board (an IR204, 940 nm, pointing up): 38 kHz bursts at 1/3 duty, about 110 mA peak. 9–12 ms frames, a random 4–12 ms apart.
- Four TSOP38238 receivers on the arch's beam look down (room for two more). A car passing under is read a few times.
- **Crossing = the middle of the first and last frame read.** As long as the arch's view is about symmetric front to back, it doesn't depend on how wide that view is.
- A pass ends when that car hasn't been read for 200 ms; then the event goes out. A crossing under 2 s after the last one isn't a lap (a car stopped under the arch, or backing through).

## Dimensions

A 1:28 car is about 70–90 mm wide and 50–60 mm tall with the FPV camera; the X2201's IR LED is inside the shell, 40–50 mm off the ground, pointing up.

| Item | Value |
|---|---|
| Track | 380 mm wide |
| Inside width (between the legs) | 420 mm |
| Clear height | 162 mm under the beam; only screw heads hang below (159.5 mm), and one screw tip at the S3-Zero end (155.7 mm) |
| Receivers | lenses about 164 mm above the track (2 mm above the beam's underside, poking into the floor window), 100 mm apart: ±50, ±150 mm |
| Number of receivers | 4 (8 bought); the beam also has windows at ±100 mm for 2 more |
| Beam | printed U channel 50 × 30 mm, two 210 mm halves bolted together in the middle, lids on top |
| Legs | printed, 192 mm tall, foot 160 mm along the track and 55 mm outward; taped down or weighted |
| Overall | 530 × 160 × 194 mm |

Across the track each receiver sees about ±240 mm at the LED's height, so neighbours overlap heavily and any one receiver covers most of the 380 mm track.

The LED is about 120 mm from the receivers. That's roughly 3–8 W/m² of irradiance: over ten thousand times the receivers' threshold (0.15 mW/m²), but under the datasheet's 30 W/m² maximum, so its pulse-width spec still holds. **The hard part isn't hearing the cars, it's not hearing them from too far**, so each receiver sits in a closed black box inside the beam:

- There are no external shrouds. The beam's 8 × 10 mm floor window is the aperture. Each TSOP lies lens-down on a 1 mm box floor (`RX_SEAT_T`), and its lens pokes through a matching hole about 1 mm into the window. The lens tip is then 2 mm above the beam's underside, so it sees about ±68° along the track (atan 5/2) and ±63° across (atan 4/2). The box walls enclose the TSOP down to the floor, so only light through the window reaches it. The TSOP38238's own half-sensitivity angle is ±45°, so the receiver itself, more than the window, sets the edge of the view.
- At the LED's height (about 120 mm below the lens) the view along the track is about 600 mm, or about 120 ms at 5 m/s. That is plenty of whole frames (the worst case needs 37 ms). **Trade-off:** compared with a lens 5 mm up (±45° / ±39°, 240 mm), the view is wider, the receivers see more ambient light, and the read zone is longer, so a lap is stamped less precisely in time. A thicker seat (`RX_SEAT_T`) raises the lens and narrows the view again.

## Printed parts

The whole arch is printed: [`cad/lap_arch.py`](../../cad/lap_arch.py) makes the STLs in `cad/out/lap_arch_*.stl` and a preview in `cad/out/lap_arch_preview.png`. Every part fits a 256 × 256 mm bed, each STL is already in its print orientation, and none needs supports (3 walls, 15–20 % infill).

| Part | Qty | Print orientation | Material | Size (mm) |
|---|---|---|---|---|
| `lap_arch_leg.stl` | 2 | inner face down, ribs and foot up | PLA or PETG | 192 × 160 × 55 |
| `lap_arch_beam.stl` | 2 | floor down, open side up | PLA or PETG | 214 × 50 × 30 |
| `lap_arch_lid.stl` | 2 | flat, ribs up | any (black best) | 210 × 50 × 7 |
| `lap_arch_rx_box.stl` | 4 (+2 for the spares) | flat, open side up | black PLA, matte | 41 × 36 × 5.1 |
| `lap_arch_rx_lid.stl` | 4 (+2 for the spares) | plate down, boss up | black PLA | 41 × 36 × 4.5 (3.5 plate + 1.0 boss; blind pocket over the lead bay) |
| `lap_arch_s3zero_sled.stl` | 1 | flat, open side up | any | 35 × 44 × 8 |
| `lap_arch_s3zero_clamp.stl` (the box's lid) | 1 | flat | any | 35 × 44 × 2.5 |

The two beam halves, the two legs and the two lids are each the same part twice; one of each pair is turned round. Each beam half has an alignment key on one side of its joint face and a pocket for the other half's key on the other.

### Controller: Waveshare ESP32-S3-Zero

The controller is a Waveshare ESP32-S3-Zero (an ESP32-S3-PICO-1, 8 MB flash, 8 MB PSRAM; 23.5 × 18 mm, castellated pads, no mounting holes, USB-C on one short end). It is wrapped in red heat-shrink, with a 3-wire ZH1.5 pigtail (red 3V3, black GND, yellow GPIO4, about 80 mm) soldered to the short end opposite the USB-C. It lies in a printed sled on the channel floor at one end of the beam, its USB-C facing out through the opening in the beam's end wall and the leg. Both ends of the beam have the opening, so either side works.

- The sled is a box that fills the channel: 43.8 mm wide, so the side walls locate it, with its front against the end wall. It is cut back at the front corners to clear the leg screws' nuts, and ends 1 mm short of the first receiver box. It needs no tape. The board's seat is solid. The walls stand 5.4 mm above it, and the box is solid beside the board.
- One M2.5 × 12 screw holds it down. It is in the bay past the board, where the board doesn't cover it. Its head sits on the bay floor, it goes down through the box floor and the beam floor, and the nut sits under the beam. Screw the box down first, then put the board in.
  - That hole is on the beam's centre line, 29.1 mm from the end wall's inner face, Ø2.8. Beam halves printed from the earlier design (the one for an ESP32-C3 sled) already have it, and the current beam keeps it. Both halves have it, since they are the same part.
  - Grip: 2.7 mm of box floor + 3 mm of beam floor + the 2 mm nut, leaving 4.3 mm to spare. The tip ends about 6 mm under the beam (155.7 mm above the track), the lowest point of the arch.
- The wrapped board sits in its pocket, USB-C front against the end wall, over a dab of hot glue.
- The lid is a flat plate on the wall tops, screwed into the box's solid sides with two M2 × 8 self-tappers. Its underside is 5.4 mm above the board's seat, so it closes snug on the 5.33 mm block without holding BOOT or RESET down.
- The lid has a window over the RGB LED (GPIO21). **Cut the shrink there too**, or the status colours won't show.
- The ZH wires come out of the board's far end into the bay, run over the screw head, turn to +y and leave through a notch at the far end on the +y side. The lid closes the notch with a 0.2 mm squeeze, so a pull on the wires stops there, not at the solder joints. Outside the box the wires lie on the +y side of the channel (y about 14–17 mm) and run on through the receiver boxes.
- Trim the shrink flush with the USB-C front, or the plug won't seat. The USB-C front sits against the end wall's inner face, so the plug goes in fully.
- The lid's screw heads end about 10 mm under the beam lid's ribs.

- The Zero's USB-C is the S3's own USB: power, flashing, and the firmware's log and lap events all go through it.
- The defaults fit the Zero (receivers on GPIO4, the fake car on GPIO10; its RGB LED is on GPIO21). For one input per receiver use GPIO4–7 (spares 8, 9); keep off 0, 3, 45, 46 (strapping), 19, 20 (USB) and 21 (the LED).

Fasteners, all M2.5 × 12 with nuts (21, +4 for the spare receivers):

- 4 join the beam halves, through both end walls (8 mm grip).
- 4 per leg, through the beam's end wall and the leg (8 mm grip).
- 1 for the S3-Zero box, head inside the box, down through the box floor and the beam floor (2.7 + 3 mm); the nut sits under the beam.
- 2 per receiver box, head under the beam, up through the beam floor and 1.5 mm of box floor. The nut drops into a hex shaft in the box. Grip 4.5 mm plus the nut, with 5.5 mm to spare; the tip passes through a hole in the box lid.

Short of screws? 2 per leg (diagonally) and 1 per receiver box still hold it: 15.

Plus M2 × 8 self-tapping screws for the box lids: 2 per receiver box and 2 for the S3-Zero box, 10 in all (+4 for the spares). They go 5.5 mm in, and the pilot holes are 6.9–7.5 mm deep. M2 × 6 also holds, but M2 × 10 would bottom out.

Assembly:

1. Wire each TSOP38238 directly: the 100 Ω on VS and the 10 µF across VS–GND, soldered on its legs and heat-shrunk. Join them along the 3-core cable, 100 mm apart.
2. Bolt the beam halves together (keys into pockets). Put a receiver box over each window, drop a nut into each of its hex shafts, and screw it down from below, heads under the beam. Lay the TSOP in dome-down, with its leads, R, C and joints in the bay on the +y side and the bus cable in the box's end notches. Screw the lid on: it presses the TSOP onto its seat and the cable into the notches. Put the S3-Zero box in at one end, its front against the end wall, and screw it down: head on the bay floor, nut under the beam. Then put a dab of hot glue in its recess and set the wrapped S3-Zero in the pocket, USB-C against the end wall. Run the ZH wires over the screw head and out of the +y notch, screw the lid on, and connect the 3-core cable to the pigtail.
3. The cable runs along the +y side of the channel, through every receiver box. It crosses the middle joint through the notch at the top of the end walls.
4. Bolt the legs on (heads outside, nuts inside the channel), put the lids on, and tape or weight the feet (the bays between the gussets take weights).

Measure first with calipers; the values marked `MEASURE` in the script are datasheet values or guesses:

- The TSOP38238, now measured (smaller than the Vishay drawing, probably a clone): 5.8 mm across the leads × 6.8 mm from the lead exit to the top, 3.0 mm thick, 5.0 mm with the dome, so the dome stands 2.0 mm proud. The lens bump is measured too: a tombstone 4.9 mm wide and 6.2 mm long, a rectangle with a semicircle on one end. Its flat end is toward the leads, as a photo confirmed. The lens goes through a hole in the 1 mm box floor that is the lens + 0.1 mm all round, and pokes about 1 mm into the beam's window. Even with the box shifted on its screws, the lens stays at least 1.2 mm clear of the window's edges. The pocket is the body + 0.2 mm, so the TSOP can shift only ±0.1 mm. A boss under the lid holds the TSOP down. It is 1.0 mm tall: 1.25 mm pressed too hard on the first print and 0.25 mm was too little. In the model it presses the TSOP's back by 0.1 mm; a dab of hot glue on the back is optional. Over the whole lead bay the lid has a blind pocket cut up into its underside, so tall parts fit while the top stays closed and flat. The user's resistor is 5.68 mm thick and its top is at 171.5 mm. The pocket goes 0.3 mm higher, leaving a 1.8 mm roof. The solid half of the lid carries the two M2 screws and the TSOP boss, and its ends still press the cable into the box's end notches.
- The bent receiver leads and parts: the lead plane's height above the TSOP's front face (1.5 assumed; the 90° bend is at 3.0 mm, after the leads' stand-off shoulder), the OUT, VS and GND lead lengths after the bend (8, 2, 7.5: the GND lead is modelled trimmed to 7.5 so its joint fits the bay), the resistor's length × thickness (6.3 × 5.68), the 10 µF's length × diameter (7 × 4), the heat-shrunk joints (6 × 3) and one wire's diameter (1.2). Everything must fit the box's bay: 37.8 mm along the beam, from the TSOP's end to 20.3 mm off the centre line (the +y wall is 1.6 mm, as printed); tall parts go up into the lid's underside pocket (up to 5.98 mm above the bay floor).
- The wrapped S3-Zero, now measured: 24.0 × 18.4 mm (the SuperMini S3's footprint) and 5.33 mm at its thickest, with the USB-C. Still to check:
  - the shrink thickness under the PCB (0.3 assumed), which sets the USB-C height in the opening;
  - where the RGB LED is (12 mm from the USB end assumed), for the lid's window;
  - the ZH bundle's width × height (3 × 1.5).
- The beam: the distance from the left end wall's inner face to the centre of the floor hole for the sled (29.1 mm in the model).

## Receiver vs. datasheet

The TSOP38238 is a TSOP382 (AGC2, for long-burst remotes). Against the Vishay datasheet (document 82491, rev 2.1):

| Datasheet | Transponder | Result |
|---|---|---|
| Supply 2.0–5.5 V | 3.3 V | runs straight off the S3's 3V3, no level shifting on OUT |
| Bursts at least 10 cycles | 1T = 400 µs = 15.2 cycles; the 4T header 61 cycles | OK |
| After a 10–70 cycle burst, a gap of at least 12 cycles | shortest gap 1T = 15.2 cycles; 2T = 30 cycles after the header | OK, only 3 cycles to spare on 1T |
| Bursts over 70 cycles need a gap over 5× | none over 70 cycles | n/a |
| At most 1700 short bursts a second | 10 bursts a frame, a frame every 13.2 ms at the fastest: at most ~760 a second | OK |
| Delay td 7–13 cycles, width ±5 cycles | the decoder reads burst start to start; the tests use a wider 7–15 and −5 to +6 | covered by the tests |
| Maximum irradiance 30 W/m² | about 3–8 W/m² | OK |

One thing not checked: the datasheet's Fig. 8, maximum envelope duty cycle vs. burst length, is a chart without numbers. The transponder's envelope duty is about 42–57% within a frame, 21–39% counting the gaps. If that's too much, the AGC turns the gain down; check with the fake car below at the real distance that every frame comes through.

## Parts

| Qty | Part | Notes |
|---|---|---|
| 1 | Waveshare ESP32-S3-Zero | the controller, in the beam |
| 4 (+2) | Vishay TSOP38238 | straight off 3.3 V; pins (facing the lens, left to right) 1 OUT, 2 GND, 3 VS |
| 4 (+2) | 100 Ω resistor | each receiver's supply filter (the datasheet's R1) |
| 4 (+2) | 10 µF capacitor (4 × 7 mm) | each receiver's supply filter (the datasheet's C1), across VS–GND |
| ~0.7 m | 3-core wire (servo lead or 26 AWG ribbon) | 3V3, GND and OUT along the beam through the receivers |
| 1 set | printed arch | see [Printed parts](#printed-parts) |
| 21 (+4) | M2.5 × 12 screws + nuts | |
| 10 (+4) | M2 × 8 self-tapping screws | the box lids: 2 per receiver, 2 for the S3-Zero |
| | double-sided foam tape, hot glue, heat-shrink | feet; under the S3-Zero (and optionally on each TSOP's back); the TSOP joints and the S3-Zero |
| 1 | USB-C cable | power and serial, to a computer or later the P4 |

For bench tests (not part of the arch):

| Qty | Part | For |
|---|---|---|
| 1 | 38 kHz IR receiver module (23.5 × 20.8 mm, OUT/VCC/GND) | a single-receiver bench test |
| 1 | 38 kHz IR transmitter module (DAT/VCC/GND) | a "fake car": the arch's `sim` command sends transponder frames from GPIO10 |

## Wiring

The TSOP38238's output is NPN open-collector with a built-in 30 kΩ pull-up to VS. The 4 OUTs tied together make a wired-AND: any receiver that sees the signal pulls the line low. Four 30 kΩ pull-ups in parallel are about 7.5 kΩ (six, 5 kΩ), so no external pull-up is needed, and with VS at 3.3 V the GPIO never sees more than 3.3 V.

```
 3-core wire along the beam, through RX1–RX4

 S3 3V3   ────┬──────────┬──────── … ──┬──
 S3 GND   ────┼──┬───────┼──┬───── … ──┼──┬──
 S3 GPIO4 ────┼──┼──┬────┼──┼──┬── … ──┼──┼──┬──
              └──┴──┴─   └──┴──┴─      └──┴──┴─
                RX1        RX2           RX4

 Each receiver, wired on its legs:
   3V3   ──[100 Ω]──┬── VS   (pin 3)
                    ═  10 µF
   GND   ───────────┴── GND  (pin 2)
   GPIO4 ────────────── OUT  (pin 1)

 Optional fake car: S3 GPIO10 ── transmitter module DAT; its VCC ── the Zero's 5V; GND ── GND
```

At each receiver, no board. The leads are bent flat like a T: OUT goes to −x onto the yellow wire, VS goes to +x through the 100 Ω onto the red wire, and GND goes to +y onto the black wire. The 10 µF sits between the GND and VS leads, close to the body, and every joint is heat-shrunk. The receiver lies dome-down in its printed box over the beam's floor window. The S3-Zero needs no board either: a ZH1.5 pigtail is soldered to its 3V3, GND and GPIO4 pads (red, black, yellow) and plugs into the cable.

### The receiver module (bench test)

The 23.5 × 20.8 mm receiver module is for trying things on the bench only; don't put it in parallel with the arch's receivers: its indicator LED and resistor hang off OUT, so in parallel they draw current and change the pull-up.

- On 3.3 V, OUT tops out at 3.3 V and can go straight to GPIO4 (check first that it receives at 3.3 V).
- On 5 V, OUT is pulled to 5 V: divide it first (e.g. 10 kΩ in series, 20 kΩ to ground, take the middle) before GPIO4.

### The fake car (transmitter module)

The transmitter module drives its LED straight from DAT and leaves the modulation to the program, so it needs the 38 kHz carrier, which is what `sim` sends. DAT to GPIO10, VCC to the Zero's 5V, GND to ground. Type `sim 3` and it sends car 3's frames in the transponder's format (T = 400 µs, 38 kHz, 1/3 duty, a random 4–12 ms between frames); `sim 0` stops. About 1.3 m range and 20°: point it at the arch's receivers.

### One input per receiver (if side-by-side crossings are missed)

The simulation shows that **when two cars cross side by side, the wired-AND arch misses both nearly every time**: their frames overlap and neither decodes. With each receiver's OUT on its own GPIO and its own decoder, the two cars are read by different receivers. The same parts, a wire per receiver (the simulation below used 6 receivers):

- ESP32-S3-Zero: OUT1–OUT4 → GPIO 4, 5, 6, 7, the spares on 8 and 9 (not 0, 3, 45, 46: strapping pins; not 19, 20: USB; not 21: the RGB LED; 10 stays for the fake car)
- Firmware: `idf.py menuconfig` → Lap arch → Receiver input GPIOs = `4,5,6,7` (with the spares `4,5,6,7,8,9`)

It relies on each receiver seeing a narrow strip across the track, so cars side by side land on different receivers. With the lens 2 mm above the window, each receiver sees about ±240 mm across, almost the whole track, so split GPIOs can't tell lanes apart; it is effectively the wired-AND arrangement. A thicker seat (`RX_SEAT_T`) narrows it again, at the cost of view along the track. Compared:

| 4 cars, 31 crossings each, 14 of them side by side | wired-AND (1 GPIO) | one per receiver (6 GPIOs) |
|---|---|---|
| 40 ms in view | 16 missed (12 side by side) | 1 missed |
| 60 ms in view | 15 missed (13 side by side) | 0 missed |
| 100 ms in view | 8 missed (8 side by side) | 2 missed (0 side by side) |

The arch's plan is wired-AND; whether to switch is for when it exists. The firmware does both.

## Firmware

ESP-IDF 5.x, ESP32-S3 by default (`sdkconfig.defaults`; flash set to 4 MB so any S3 board boots it). Build, then flash and watch over the Zero's USB-C:

```bash
cd firmware/lap-arch
. ~/esp/esp-idf/export.sh
idf.py build
idf.py -p /dev/cu.usbmodemXXXX flash monitor
```

Settings are in `idf.py menuconfig` → Lap arch: input GPIOs (default `4`), the fake car's GPIO (default 10), the pass gap (200 ms), the shortest lap (2000 ms).

The decoder and lap logic are plain C and test on the computer:

```bash
make -C firmware/lap-arch/test
```

The tests use a receiver model for 1–6 receivers wired-AND, noise, two cars in view at once, and 4 cars running 30 laps.

### WiFi

The arch sends its crossings to the [venue server](../../server/README.md) over WiFi (MQTT), so it only needs a USB charger for power. Set it up once over USB: open the server's `/provision` page, connect the arch, enter the venue WiFi (2.4 GHz). It then shows under 驾驶台和拱门 in the fleet pages, where its track is chosen.

- Each crossing is kept in memory (up to 256) until the server has confirmed it, so a WiFi drop or a server restart loses none. Repeats are dropped by `boot_id` + `seq`. If the arch itself loses power, unsent crossings are lost.
- Lap times come from the arch's clock, so a late crossing gives the same lap time.
- The LED blinks faint red every 3 s when a WiFi is set but the server isn't reached, faint blue when all is well.
- USB still prints everything below. Don't also give the server the same arch with `-arch id=track:port`: every crossing would count twice.

### Output

USB serial, one JSON object per line:

```
{"ev":"boot","inputs":[4],"pass_gap_ms":200,"min_lap_ms":2000}
{"ev":"start","car":3,"t_ms":12345,"frames":4,"span_ms":38}
{"ev":"lap","car":3,"lap":1,"t_ms":20579,"lap_ms":8234,"frames":3,"span_ms":30}
{"ev":"too_soon","car":3,"t_ms":21002,"after_ms":423,"frames":1}
```

- `start`: the car's first crossing since a reset, lap 0, no lap time.
- `lap`: `lap` is laps completed, `lap_ms` this lap's time.
- `too_soon`: under the shortest lap since the last crossing; not counted.
- `t_ms` is the arch's time since boot; `frames` how many frames were read in this pass, `span_ms` first to last.
- An event goes out 200 ms after the car leaves the view.

### Commands

Type a line on the serial port:

| Command | Does |
|---|---|
| `reset` | clear all laps (a new race) |
| `raw` | print every frame on/off (`{"ev":"frame",...}`), for checking each receiver's view |
| `stats` | frames decoded per input, and how many were rejected and why |
| `sim 3` | send car 3's frames from the fake car on GPIO10 (`sim 0` stops) |
| `id` / `net` | the board's id; WiFi and server status and settings (used by the `/provision` page) |

## Decoding

- The receivers stretch or shrink a burst by up to ~130 µs and their delay varies; wired-AND, a near receiver answers before a far one and the bursts grow longer still. A 1T gap can shrink below 100 µs.
- So a bit isn't read from its gap but from **burst start to the next burst start**: 2T is a 0, 3T a 1. Burst length only picks out the 4T header.
- Spikes under 40 µs are dropped, and dropouts under 40 µs inside a burst are bridged.
- Two cars in view at once garble each other's frames, and the number-plus-complement check lets about 1 in 16 garbled frames through. So a frame must also end in **3.4 ms of quiet** after its stop burst (the transponder waits at least 4 ms), which the other car's bursts break. In the simulation no frame ever decoded as the wrong car.

## Before racing

1. Just the receiver module (or one TSOP38238), the fake car on `sim 3` pointed at it: about 50 `raw` frames a second.
2. All the receivers: `stats` shows the count. With the fake car about 120 mm away, check that every frame comes through (the Fig. 8 item).
3. Push a car slowly under the arch with `raw` on: the span it's read over should be symmetric and about 600 mm. Too wide? Print the receiver boxes with a thicker seat (`RX_SEAT_T`): the lens sits higher above the window.
4. Race: `frames` should be at least 2, `span_ms` matching the speed.

## Later: lap times to the cars

The plan is arch → P4 → ELRS AUX channel → the car's S3 (see docs/project-notes.md); not in this version:

- Arch to P4: the arch's JSON already has what the P4 needs (car, lap, lap time). The P4's USB-A port has the wheel on it, so it's a UART, or ESP-NOW (the S3 has Wi-Fi).
- P4 to car: each car has its own ELRS link; the P4 puts that car's latest lap and lap time on an AUX channel. AUX channels have few bits, so the lap time goes in pieces, or only "lap count + new lap" and the car works out the rest.
- On the car: the S3 reads the AUX channel from CRSF and shows or announces it.
