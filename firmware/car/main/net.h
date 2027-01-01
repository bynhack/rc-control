// The car's link to the venue server (docs/platform-plan.md, stage 3): WiFi station on the venue network, MQTT to
// the server's broker, commands from the fleet page. Set up over USB by the server's /provision page.
#pragma once

#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

void net_start(void);  // after settings_init; does nothing until the WiFi and server are set
void net_console(const char *sub, const char *rest);  // `net ...` console commands
void net_print_id(void);                              // `id`: "id <mac> car <version>"

// The radio is shared with elrs.c, which borrows it to join the receiver's own hotspot.
esp_err_t net_wifi_up(void);   // driver started (venue or not)
void net_radio(bool on);       // bench: WiFi radio off / on
void net_lend_wifi(bool lend); // true: pause MQTT and the venue WiFi; false: go back to the venue
bool net_wait_ip(int ms);      // after esp_wifi_connect(): got an address
int net_last_reason(void);     // the last WiFi disconnect reason
void net_rx_rebooted(void);  // elrs.c rebooted the receiver: it may open its hotspot by itself again
void net_set_rx_uid(const uint8_t uid[6]);  // the receiver's UID as last read from it (reported to the server)
bool net_mqtt_up(void);     // logged in to the server's broker right now
bool net_has_login(void);   // the venue WiFi and the broker login are both set
