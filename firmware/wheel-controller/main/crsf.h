// CRSF to an ExpressLRS TX module: one wire (half duplex) for a BETAFPV
// module, or two (full duplex) for a Nano receiver flashed as a TX.
//
// Wiring (P4 7B, terminal P3): one wire: module CRSF pin -> GPIO28; two
// wires: GPIO28 -> Nano RX, GPIO30 <- Nano TX. GND -> GND. 400000 baud,
// BETAFPV DIP switches 3 and 4 ON.
// With CONFIG_WHEEL_ELRS_PINS_2_3: GPIO2 in place of GPIO28, GPIO3 in place of GPIO30.
//
// Channel 1 = steering, channel 2 = throttle, the rest centred.
#pragma once

#include <stdbool.h>
#include <stdint.h>

typedef struct {
    bool module;     // the module answered recently (TX alive)
    bool link;       // link statistics recently, i.e. a receiver is bound
    int rssi;        // uplink RSSI in dBm, valid when link
    int lq;          // uplink link quality 0..100, valid when link
    uint32_t frames; // RC frames sent
    bool batt;       // the car's battery telemetry came recently (the car sends it about once a second)
    float vbat;      // its voltage, valid when batt
    int bat_pct;     // its charge estimate 0..100, valid when batt
} crsf_status_t;

// Starts the 250 Hz sender task. Reads control_output() for every frame.
void crsf_start(void);

crsf_status_t crsf_status(void);
// Bench: the longest gap between two frames sent (us) and how many came more than 2 ms late, since the last reset.
void crsf_timing(int *gap_max_us, uint32_t *late, bool reset);

// Runs one of the ELRS module's menu commands by name, as the handset's Lua
// screen does: "Enable WiFi" (the module's own hotspot) or "Enable Rx WiFi"
// (the bound receiver's). Finds the item by reading the menu, clicks it and
// confirms if asked. Blocks the caller (never the sender) up to timeout_ms.
bool crsf_module_command(const char *name, int timeout_ms, char *msg, int msglen);
