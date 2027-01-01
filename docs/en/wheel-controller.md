# Wheel controller

**English** | [繁體中文](../zh-TW/wheel-controller.md) | [简体中文](../zh-CN/wheel-controller.md)

This page covers the standalone controller: hardware, wiring, and building and flashing the firmware. The wheel and pedals plug into an ESP32-P4 over USB. The board runs the driving model and the car's handling, then transmits over the radio you picked for that car. The 7" touch screen shows the dashboard and the settings, the speaker plays the engine sound, and the wheel base gets force feedback. You don't need a PC.

The firmware is in [`firmware/wheel-controller`](../../firmware/wheel-controller).

## Hardware

| Part | Model | Notes |
|---|---|---|
| Controller and dashboard | Waveshare ESP32-P4-WIFI6-Touch-LCD-7B | The USB-A (OTG) port takes the wheel. The USB-C "USB TO UART" port is for flashing and the log. 7" 1024×600 touch screen |
| Wheel base | MOZA R5 (USB `346e:0004`) or Thrustmaster T300RS (`044f:b66e`) | MOZA: set the wheel angle to 900° in Pit House. T300: put the switch on the base in PS3 (PC) mode; the firmware sets 900° itself |
| ELRS transmitter | A CYCLONE Nano RX2400 flashed as "RX as TX" (two wires), or a BETAFPV module (one wire) | See [Radios](radios.md#expresslrs) |
| 4-in-1 module (optional) | iRangeX IRX4+ bare board | See [Radios](radios.md#multi-4-in-1) |
| Toy remote driver (optional) | MCP4728 4-channel I2C DAC board | See [Converting a toy remote](toy-remote.md) |
| Speaker (optional) | 8 Ω 3 W, PH2.0 plug | Plugs into the board's speaker socket (on-board NS4150B amplifier) |

A stand that holds the board on the MOZA base, with room for the Nano, the 4-in-1 module and the speaker, is in [Hardware](hardware.md).

## Wiring

| Use | P4 pins | Notes |
|---|---|---|
| ELRS, Nano (two wires) | GPIO28 → Nano RX, GPIO30 ← Nano TX | P3 terminal. Power the Nano's 5V from pin 1 of the CAN / RS485 terminal |
| ELRS, BETAFPV (one wire) | GPIO28 → CRSF | Half duplex, 400000 baud |
| ELRS on the other pin pair | GPIO2 in place of GPIO28, GPIO3 in place of GPIO30 | Build with `CONFIG_WHEEL_ELRS_PINS_2_3=y` (`idf.py menuconfig` → Wheel controller). Off by default |
| 4-in-1, PPM or serial | GPIO29 → the module's PPM pin | Module VIN to 5V |
| MCP4728 | I2C terminal SCL / SDA / GND (GPIO8 / GPIO7, shared with the touch panel) | **Take VCC from the 3V3 pin of the 12-pin header**, not from the I2C terminal. See [Converting a toy remote](toy-remote.md#wiring-the-dac) |

> [!WARNING]
> The VCC pin on the board's I2C PH2.0 terminal is **5 V**. A 3.3 V I2C module powered from it pulls the bus up to 5 V. The whole bus then hangs, and the touch panel stops with it.

The UART terminal (H8) shares UART0 with the flashing port, so don't use it for a radio.

## Build and flash

You need [ESP-IDF v5.5](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32p4/get-started/). The default target is the ESP32-P4.

```bash
cd firmware/wheel-controller
. ~/esp/esp-idf/export.sh
idf.py build
idf.py -p /dev/cu.usbmodemXXXX flash
```

The ESP-IDF component manager downloads LVGL and the Waveshare BSP on the first build. To read the log, connect to the "USB TO UART" port at 115200 baud (`idf.py -p … monitor`).

> [!NOTE]
> If the [tuning page](development.md#tuning-page) is connected, flashing fails because the page holds the serial port. Press Disconnect (斷開) on the page first.

## First run

1. Plug the wheel base into the USB-A port. When the board recognises it, the dashboard shows the wheel. A T300 first shows up in a basic mode, and the board switches it over. The screen shows "switching mode" (切换模式中) for a moment while it does.
   - **Wheel model** (方向盘型号) on the **Drive** (驾驶设置) tab picks the base: **Auto** (自动) uses whichever is plugged in, and MOZA R5 or T300RS uses only that one. If a different base is plugged in, it is left alone and the status tab says which one you picked.
2. Tap ⚙ at the top right of the screen. Under **Cars** (车辆), choose a car. Under **Radio** (发射设置), choose how that car is reached. The screen is in Chinese; the docs give each label in English with the Simplified Chinese on screen in brackets.
3. Bind the receiver as described for that radio in [Radios](radios.md).
4. Put the gearbox in N, release both pedals, and press **Start** to start the engine. Then [drive](driving.md).

## Venue WiFi

The board's ESP32-C6 does the WiFi, so the controller shows up on the venue server's fleet page as a driver station. Driving never depends on it: with the WiFi or the server down, the car still drives.

- **First time**: no computer needed. Join the venue WiFi on the screen; the P4 finds the server by itself (a UDP broadcast) and the WiFi panel shows 到车队管理页接受这台 P4，代码 1234. On the fleet page, under 等待加入的 P4, check the code matches and press 接受: it comes online as a driver station. USB provisioning still works too (`/provision`, see [server/README.md](../../server/README.md)).
- **Server not found** (the network blocks broadcast, or the Mac's firewall drops UDP 41883): WiFi 设置 → 服务器地址, type the Mac's IP. Leave it empty to go back to finding it by itself.
- Deleting the P4 on the fleet page voids its login; it then asks to join again.
- **Changing the WiFi**: on the screen. ⚙ → Status (状态信息), the WiFi panel at the bottom → WiFi 设置. Pick a network and type the password on the screen keyboard. 2.4 GHz only.
- The WiFi panel shows whether the WiFi and the venue server are connected.
- **Changing the transmitter's binding phrase**: press 写入发射端 on the station's row on the fleet page. Over the ELRS parameter protocol (the one the radio's Lua menu uses) the P4 tells the module to start its WiFi, leaves the venue WiFi to join it, writes the UID and restarts the module, then joins it again to check the UID it now uses: about 30 s. The engine must be off.
- **Updating the firmware over WiFi**: on the station's card, ⋯ → 升级 P4 固件. Upload the built `wheel-controller.bin` or pick one uploaded before. It takes about 1.5 minutes (sent compressed, unpacked as it arrives) with the engine off; starting the engine during the download cancels it. A new image that can't reach the server within 90 s rolls back. Settings are kept.
  - There are two kinds of image, by the pins the ELRS module is on: `p4-io28` (GPIO28/30, the default) and `p4-io2` (GPIO2/3, `CONFIG_WHEEL_ELRS_PINS_2_3`). The wrong kind is refused.
  - Firmware from before 2026-12-27 has a single app slot: flash it once over USB (`idf.py flash`, settings are kept) before it can update over WiFi.
- When a car changes station, the server may ask this P4 to send the car's receiver Enable Rx WiFi, so the car needs no power cycle.
- The C6 runs its factory esp-hosted firmware, so the host side is pinned to esp_hosted 1.4.* and esp_wifi_remote 1.2.5 (the same as Waveshare's own example). Newer versions report "major version mismatch" and the WiFi doesn't connect.
