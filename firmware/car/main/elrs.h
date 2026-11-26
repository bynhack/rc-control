// The ELRS receiver's own WiFi (the "ExpressLRS RX" hotspot it opens after about 60 s without a transmitter):
// read its settings and write the UID (pairing, docs/platform-plan.md section 4) and the CRSF output pins.
#pragma once

#include <stdbool.h>
#include "esp_wifi_types.h"

void elrs_cmd(const char *sub, const char *arg);  // `elrs ...` console commands

// Strongest receiver hotspot in range (ours is centimetres away). False if none.
bool elrs_find(wifi_ap_record_t *best, bool print_all);
// Borrow the radio, join `ap`, set both UART pins to serial CRSF, write `uid` (6 bytes; NULL keeps the UID),
// read it back, reboot the receiver, give the radio back. msg gets a one-line result.
bool elrs_configure(const wifi_ap_record_t *ap, const int *uid, char *msg, int msglen, bool *no_join);  // no_join: could not join its hotspot (may be NULL)
