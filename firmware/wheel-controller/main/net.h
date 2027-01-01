// The wheel controller on the venue network (docs/platform-plan.md, stage 3): WiFi through the board's ESP32-C6
// (esp_hosted over SDIO), MQTT to the venue server, so the fleet page shows this driver station. Set up over the
// console by the server's /provision page, or with no USB at all: on the venue WiFi the P4 finds the server by
// itself (a UDP broadcast) and asks to join; staff accept it on the fleet page, checking the code on the screen.
// Driving never depends on it: the radios run on their own.
#pragma once

#include <stdbool.h>

void net_start(void);  // after radio_init (NVS); does nothing until the WiFi and server are set
// Console lines starting with "id", "net" or "ota". Returns false for any other line.
bool net_console_line(const char *line);

// ---- for the screen (display_p4.c) ----
typedef enum { NET_WIFI_OFF, NET_WIFI_CONNECTING, NET_WIFI_UP, NET_WIFI_FAILED, NET_WIFI_NO_C6 } net_wifi_t;
typedef enum {
    NET_SRV_WAIT_WIFI, // no login yet: looks for the server once on the WiFi
    NET_SRV_FINDING,
    NET_SRV_NOT_FOUND, // nothing answered: the address can be typed in (net_set_server)
    NET_SRV_PENDING,   // asked to join: waiting for staff to accept it on the fleet page
    NET_SRV_DOWN,      // has a login, not connected
    NET_SRV_UP,
} net_srv_t;
typedef struct {
    net_wifi_t wifi;
    int reason;      // the last disconnect reason, while FAILED
    char ssid[33];   // "" = none set
    char ip[16];     // "" until connected
    bool server_set; // has a server login (from /provision, or accepted on the fleet page)
    bool mqtt_up;
    net_srv_t srv;
    char code[8];    // NET_SRV_PENDING: the code the fleet page shows next to this P4
    char host[40];   // the server's address, "" until known
} net_status_t;
net_status_t net_status(void);

#define NET_MAX_APS 10
typedef struct {
    char ssid[33];
    int rssi;
    bool secure;
} net_ap_t;
void net_scan(void);                                   // starts a scan in the background
int net_scan_get(net_ap_t *out, int max, bool *busy);  // the last scan's networks, strongest first
void net_join(const char *ssid, const char *pass);     // save the network and connect (in the background)
void net_set_server(const char *host);                 // the server's address typed in ("" = find it by itself)

// What the server says about this driver station (rc/dev/{id}/info), for the screen.
typedef enum { NET_TX_UNKNOWN, NET_TX_OK, NET_TX_OLD } net_tx_t;
typedef struct {
    bool valid;            // from the server, recently
    char station[33];      // the station's name
    char phrase[65];       // its binding phrase
    net_tx_t tx;           // whether the ELRS module holds it
    char job_state[10];    // writing the module: "working" | "ok" | "failed" | ""
    char job_msg[128];
    char local_state[10];  // a phrase typed here while off the server (or being sent): the same states
    char local_msg[160];
    bool has_car;          // the car whose receiver holds the station's phrase
    char car_name[33];
    int car_no;
    bool car_online;
    bool has_race;         // its laps in the track's current session
    char session[33];
    char race_state[12];
    int laps, pos, of, last_ms, best_ms, best_all_ms;
} net_info_t;
net_info_t net_info(void);
// The start lights: when the green flag is due, on esp_timer's clock, while the
// car's session counts down to it; 0 when it doesn't. The throttle is held
// until then (control_hold_until). Cheap: the dashboard asks every frame.
int64_t net_go_us(void);
void net_set_phrase(const char *phrase); // to the server (which writes the module), or written here when off it

// main.c: a wheel base is attached.
bool wheel_attached(void);
