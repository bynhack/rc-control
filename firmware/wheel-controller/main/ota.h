// Firmware update over the venue WiFi, the same as the cars' (firmware/car/main/ota.c): the server's "ota" command
// names a file it serves; the P4 writes it to the other app slot, checks it, and reboots into it. The new image
// stays "pending verify" until it has reached the server again; if it doesn't, the bootloader goes back to the
// old one.
#pragma once

#include <stdbool.h>

#include "cJSON.h"

typedef void (*ota_report_t)(const char *ack, bool ok, bool done, const char *msg);

const char *ota_hw(void);     // this build's board and ELRS pins: "p4-io28" or "p4-io2"
void ota_build(char out[17]); // this build's id: the first 16 hex digits of the ELF's SHA-256
// Runs the server's {"cmd":"ota","path","port","sha256","size","hw","version","enc"}; host is the server's
// address. The file at path is compressed, "enc":"zlib" (nothing else is taken); sha256 and size are the image's own.
// Reboots when it worked; returns after reporting when it didn't.
void ota_run(const char *ack, const char *host, cJSON *cmd, ota_report_t report);
void ota_confirm_task_start(void); // after net_start: keeps or rolls back an image that booted pending verify
void ota_print(void);              // console `ota`
