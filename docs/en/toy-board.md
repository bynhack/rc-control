# Reading a toy car's receiver board

**English** | [繁體中文](../zh-TW/toy-board.md) | [简体中文](../zh-CN/toy-board.md)

Another route: keep the car's stock board and replace only the remote's commands with our own. The stock board drives the motor and the 5-wire servo reliably; all we need is the point where commands enter its MCU. This page records the JC-122R-2.4G receiver board (paired with the JC-02T-2.4G remote), measured with a logic analyzer on 2026-12-02.

## The board

| Where | Chip | Job |
|---|---|---|
| 10-pin chip by ANT, marked BO22410, crystal beside it | RF receiver | Receives the remote and sends the decoded data to the MCU on pin 5 |
| 16-pin chip in the middle, unmarked | MCU | Drives the motor, the 5-wire servo (it reads the servo's pot and closes the loop) and the lights |
| 78M05, 7533-1 | Regulators | 5 V and 3.3 V. The RF chip and the MCU run at **3.3 V** |
| 4406A and others | Power | The 4406A by B− is probably reverse-polarity protection: with the battery out, B− and board ground are not connected |
| Edge pads G / V / C / D | Programming port | Leave alone, so the stock firmware isn't erased |

## RF chip pins

![RF chip pins](../img/jc122r-rf-pins.jpg)

The dot is at the bottom left; pin 1 is closest to ANT. Bottom row 1–5 left to right, top row 6–10 right to left.

| Pin | Measured | Job |
|---|---|---|
| 1 | 0 V, continuous with ANT | Antenna |
| 2 | 0 V | Ground |
| 3 | 3.3 V | Supply |
| 4, 6, 8 | about 3.2 V, no edges recorded | Unknown, always high |
| **5** | 1.5 V average, toggling | **Data line to the MCU** |
| 7 | 1.76 V, no edges recorded | Analog voltage, not data |
| 9, 10 | 0.63 V | Crystal |

## Pin 5 data format

One wire, 3.3 V, idles high.

**Bits**: about 521 µs each, low then high; the high time carries the bit:

| Bit | Low | High |
|---|---|---|
| 1 | 156 µs | 365 µs |
| 0 | 469 µs | 52 µs |

**Frame**: 48 bits (6 bytes, MSB first), then a closing 469 µs low, then high until the next frame. A frame takes about 25.5 ms and repeats about every 36 ms (the gap jitters, 7–15 ms).

**Bytes** (in the order received):

| Byte | Content |
|---|---|
| 1 | High nibble: `8` = normal, `2` = no signal. Low nibble: check, so the 12 nibbles of the frame XOR to 0 |
| 2 | Flags: `80` forward, `40` reverse, `20` left, `10` trim A on its negative side, `04` light button held, `01` speed mode |
| 3 | Throttle, **bit-reversed** (LSB first), 0–200, same scale forward and reverse |
| 4 | Steering, bit-reversed, 0–250. Flag `20` means left, no flag means right |
| 5 | Trim knob A, bit-reversed, 0–63; with flag `10`, −63 to +63 |
| 6 | Trim knob B, bit-reversed, 0 to about 60, unsigned |

Bit-reversed means reading the byte's 8 bits backwards: `13` (00010011) received is `C8` = 200.

**What each control does, as measured:**

| Control | Result |
|---|---|
| Remote off | A burst of 4 frames `22 00 00 00 00 00` about every 0.5 s |
| Remote on and linked | Goes straight from "no signal" to normal frames; the MCU never sees the pairing |
| Full throttle | Rises to 200 within about 0.4 s and holds |
| Half throttle | 95–110, following the hand smoothly |
| Full reverse | 200, with the reverse flag |
| Full left / right | 250; left carries `20`, right carries nothing |
| Light button | `04` while held, about 0.15 s; the MCU itself steps through the light colours |
| SPEED button | Each press toggles `01`, which then stays in every frame |
| Knob A | 63 at one end → 0 in the middle → 63 at the other end (with `10`) |
| Knob B | 0 → about 60 |

Examples: `8C 01 00 00 FC E8` is "linked, nothing moving"; `89 81 13 00 FC 18` is "throttle forward 200".

## Taking over

Lift the RF chip's pin 5 (or cut its trace) and wire the pad, which goes to the MCU, to an ESP32 GPIO (both 3.3 V), with the ESP32's ground on B−. The ESP32 sends a frame in this format every 36 ms; the MCU works as before, keeping the servo loop and the lights. On link loss it sends "no signal" frames or zero throttle. To restore the car, solder pin 5 back.

## Tools

- Record: `sigrok-cli -d fx2lafw --config samplerate=2m --time 15s -o x.sr` (analyzer GND on B−, pin 5 on CH1)
- Decode: `python3 tools/jc122r_decode.py x.sr --channel 1 --changes`

This analyzer reads an unconnected channel as high, so "always high" may just mean no contact. Self-test first by tapping a spare channel's loose wire on B−.
