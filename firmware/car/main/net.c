// The car on the venue network (docs/platform-plan.md, stage 3). Settings come over USB from the server's
// /provision page and live in NVS namespace "net". Once set, the car keeps a WiFi station connection to the venue
// and an MQTT session to the server's broker. A car that has the WiFi but no login (or whose login the broker
// refuses: it was deleted on the fleet page) finds the server by itself and asks to join, the same way as the P4
// (server/internal/discover, POST /api/enroll); it shows up on the fleet page's 发现 list until staff add it.
//
//   rc/dev/{id}/hello  -> on connect: kind, firmware, reset reason
//   rc/dev/{id}/state  -> every second: battery, link, settings, the receiver's UID
//   rc/dev/{id}/event  -> command progress: {ack, ok, done, msg}
//   rc/dev/{id}/cmd    <- {id, cmd: set | pair | reboot, ...}
//
// Pairing borrows the radio: the car leaves the venue WiFi, joins its receiver's hotspot (elrs.c), writes the
// station's UID, and comes back. Driving never depends on any of this: CRSF runs on its own.
#include <stdio.h>
#include <string.h>
#include "cJSON.h"
#include "esp_app_desc.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "esp_http_client.h"
#include "esp_random.h"
#include "lwip/sockets.h"
#include "mqtt_client.h"
#include "nvs.h"
#include "car.h"
#include "elrs.h"
#include "net.h"
#include "ota.h"
#include "settings.h"

static const char *TAG = "net";

#define GOT_IP BIT0
#define LOST BIT1
#define MQTT_UP BIT2

typedef struct {
    char ssid[33];
    char pass[65];
    char server[64];  // host:port of the broker
    char user[32];
    char key[64];
} netcfg_t;

static netcfg_t s_cfg;

// A WiFi the server sent ("wifi" command) is on trial until the car has reached the server through it: s_cfg
// then holds it in RAM only, and the one that worked stays in NVS. No server within TRIAL_S: back to that one.
// The new one is kept in NVS as "nssid"/"npass" meanwhile, so a car switched off halfway tries it once more.
#define TRIAL_S 90
static char s_new_ssid[33], s_new_pass[65];
static volatile bool s_trial;
static int64_t s_trial_until;
static char s_trial_ack[16];  // the command to answer
static bool s_trial_failed;   // went back: say so once the server is there again
static char s_id[13];
static EventGroupHandle_t s_ev;
static esp_netif_t *s_netif;
static bool s_init, s_started;
static volatile bool s_lent;  // elrs.c has the radio
static volatile int s_reason;
static esp_mqtt_client_handle_t s_mqtt;
static esp_timer_handle_t s_retry;
static uint8_t s_rx_uid[6];
static bool s_have_rx_uid;
static QueueHandle_t s_cmds;
// The receiver shares the car's power, so it boots with the car. ELRS 3.x opens its hotspot by itself only if it
// has not had a link since it booted; once it has, only a reboot or "Enable WiFi" from the handset does.
static volatile bool s_rx_linked;

static bool configured(void) { return s_cfg.ssid[0]; }                      // the venue WiFi is set
static bool login_set(void) { return s_cfg.server[0] && s_cfg.user[0]; }  // and the broker login

// joining (no login), and finding the server again
#define DISCOVER_PORT 41883
static char s_nonce[33];
static char s_host[40];  // the server's address while joining
static int s_web_port;
static char s_code[8];
static const char *s_join = "-";  // what joining is doing, for the console
static int64_t s_mqtt_down_since, s_next_find;
static volatile int s_auth_refused;

// ---- NVS ----

static void load(void)
{
    nvs_handle_t h;
    memset(&s_cfg, 0, sizeof s_cfg);
    if (nvs_open("net", NVS_READONLY, &h) != ESP_OK)
        return;
    size_t n;
    n = sizeof s_cfg.ssid, nvs_get_str(h, "ssid", s_cfg.ssid, &n);
    n = sizeof s_cfg.pass, nvs_get_str(h, "pass", s_cfg.pass, &n);
    n = sizeof s_cfg.server, nvs_get_str(h, "server", s_cfg.server, &n);
    n = sizeof s_cfg.user, nvs_get_str(h, "user", s_cfg.user, &n);
    n = sizeof s_cfg.key, nvs_get_str(h, "key", s_cfg.key, &n);
    s_new_ssid[0] = s_new_pass[0] = 0;
    n = sizeof s_new_ssid, nvs_get_str(h, "nssid", s_new_ssid, &n);
    n = sizeof s_new_pass, nvs_get_str(h, "npass", s_new_pass, &n);
    n = 6;
    s_have_rx_uid = nvs_get_blob(h, "rxuid", s_rx_uid, &n) == ESP_OK && n == 6;
    nvs_close(h);
}

static void save(void)
{
    nvs_handle_t h;
    if (s_trial)  // s_cfg is the WiFi on trial: what is in NVS is the one that worked
        return;
    if (nvs_open("net", NVS_READWRITE, &h) != ESP_OK)
        return;
    nvs_set_str(h, "ssid", s_cfg.ssid);
    nvs_set_str(h, "pass", s_cfg.pass);
    nvs_set_str(h, "server", s_cfg.server);
    nvs_set_str(h, "user", s_cfg.user);
    nvs_set_str(h, "key", s_cfg.key);
    nvs_commit(h);
    nvs_close(h);
}

// Keeps (or forgets) the WiFi on trial across a power cycle.
static void pending_store(bool keep)
{
    nvs_handle_t h;
    if (nvs_open("net", NVS_READWRITE, &h) != ESP_OK)
        return;
    if (keep) {
        nvs_set_str(h, "nssid", s_new_ssid);
        nvs_set_str(h, "npass", s_new_pass);
    } else {
        nvs_erase_key(h, "nssid");
        nvs_erase_key(h, "npass");
    }
    nvs_commit(h);
    nvs_close(h);
}

static void trial_begin(void)
{
    strlcpy(s_cfg.ssid, s_new_ssid, sizeof s_cfg.ssid);
    strlcpy(s_cfg.pass, s_new_pass, sizeof s_cfg.pass);
    s_trial_until = esp_timer_get_time() + TRIAL_S * 1000000LL;
    s_trial = true;
    ESP_LOGW(TAG, "trying WiFi \"%s\" for %d s", s_cfg.ssid, TRIAL_S);
}

void net_rx_rebooted(void) { s_rx_linked = false; }

void net_set_rx_uid(const uint8_t uid[6])
{
    if (s_have_rx_uid && !memcmp(uid, s_rx_uid, 6))
        return;
    memcpy(s_rx_uid, uid, 6);
    s_have_rx_uid = true;
    nvs_handle_t h;
    if (nvs_open("net", NVS_READWRITE, &h) == ESP_OK) {
        nvs_set_blob(h, "rxuid", s_rx_uid, 6);
        nvs_commit(h);
        nvs_close(h);
    }
}

// ---- WiFi ----

static void venue_connect(void)
{
    if (s_lent || !configured())
        return;
    wifi_config_t wc = {0};
    strlcpy((char *)wc.sta.ssid, s_cfg.ssid, sizeof wc.sta.ssid);
    strlcpy((char *)wc.sta.password, s_cfg.pass, sizeof wc.sta.password);
    wc.sta.threshold.authmode = s_cfg.pass[0] ? WIFI_AUTH_WPA_PSK : WIFI_AUTH_OPEN;
    wc.sta.scan_method = WIFI_ALL_CHANNEL_SCAN;
    wc.sta.sort_method = WIFI_CONNECT_AP_BY_SIGNAL;
    esp_wifi_set_config(WIFI_IF_STA, &wc);
    esp_wifi_connect();
}

static void retry_cb(void *arg) { venue_connect(); }

static void on_wifi(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        xEventGroupSetBits(s_ev, GOT_IP);
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        wifi_event_sta_disconnected_t *d = data;
        s_reason = d->reason;
        ESP_LOGW(TAG, "WiFi lost: reason %d, rssi %d", d->reason, d->rssi);
        xEventGroupClearBits(s_ev, GOT_IP);
        xEventGroupSetBits(s_ev, LOST);
        if (!s_lent && configured())
            esp_timer_start_once(s_retry, 3000 * 1000);  // try the venue again in 3 s
    }
}

esp_err_t net_wifi_up(void)
{
    if (!s_init) {
        esp_log_level_set("wifi", ESP_LOG_ERROR);
        esp_log_level_set("wifi_init", ESP_LOG_ERROR);
        esp_log_level_set("phy_init", ESP_LOG_ERROR);
        esp_log_level_set("mqtt_client", ESP_LOG_ERROR);
        esp_log_level_set("transport_base", ESP_LOG_ERROR);
        ESP_ERROR_CHECK(esp_netif_init());
        esp_err_t err = esp_event_loop_create_default();
        if (err != ESP_OK && err != ESP_ERR_INVALID_STATE)
            return err;
        s_netif = esp_netif_create_default_wifi_sta();
        wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
        ESP_ERROR_CHECK(esp_wifi_init(&cfg));
        ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
        ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, WIFI_EVENT_STA_DISCONNECTED, on_wifi, NULL));
        ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_wifi, NULL));
        ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
        esp_timer_create_args_t ta = {.callback = retry_cb, .name = "wifi_retry"};
        esp_timer_create(&ta, &s_retry);
        s_init = true;
    }
    if (!s_started) {
        esp_err_t err = esp_wifi_start();
        if (err != ESP_OK)
            return err;
        // No modem sleep: with it the broker sometimes heard nothing for over 7 s and dropped the car (2026-11-26)
        esp_wifi_set_ps(WIFI_PS_NONE);
        s_started = true;
        venue_connect();
    }
    return ESP_OK;
}

bool net_wait_ip(int ms)
{
    EventBits_t b = xEventGroupWaitBits(s_ev, GOT_IP | LOST, pdFALSE, pdFALSE, pdMS_TO_TICKS(ms));
    return b & GOT_IP;
}

int net_last_reason(void) { return s_reason; }

void net_lend_wifi(bool lend)
{
    if (lend) {
        s_lent = true;
        esp_timer_stop(s_retry);
        if (s_mqtt)
            esp_mqtt_client_stop(s_mqtt);
        xEventGroupClearBits(s_ev, MQTT_UP);
        bool was_up = xEventGroupGetBits(s_ev) & GOT_IP;
        xEventGroupClearBits(s_ev, LOST);
        esp_wifi_disconnect();
        if (was_up)  // let the disconnect event pass before anyone waits on the next connect
            xEventGroupWaitBits(s_ev, LOST, pdFALSE, pdFALSE, pdMS_TO_TICKS(1000));
        xEventGroupClearBits(s_ev, GOT_IP | LOST);
    } else {
        s_lent = false;
        xEventGroupClearBits(s_ev, GOT_IP | LOST);
        venue_connect();
        if (s_mqtt)
            esp_mqtt_client_start(s_mqtt);
    }
}

// Bench: radio off / back on (console `wifi 0|1`), to tell WiFi's current draw apart from other causes
void net_radio(bool on)
{
    if (!s_started) {
        printf("WiFi not started\n");
        return;
    }
    if (on) {
        esp_wifi_start();
        net_lend_wifi(false);
    } else {
        net_lend_wifi(true);
        esp_wifi_stop();
    }
    printf("WiFi %s\n", on ? "on" : "off");
}

// ---- MQTT ----

static void topic(char *out, size_t n, const char *kind) { snprintf(out, n, "rc/dev/%s/%s", s_id, kind); }

static void publish(const char *kind, const char *json)
{
    char t[48];
    topic(t, sizeof t, kind);
    if (s_mqtt && (xEventGroupGetBits(s_ev) & MQTT_UP)) {
        int64_t t0 = esp_timer_get_time();
        int id = esp_mqtt_client_publish(s_mqtt, t, json, 0, 1, 0);
        int ms = (int)((esp_timer_get_time() - t0) / 1000);
        // A send that blocks or fails is the first sign of a link going bad: log it (diagnosing drops)
        if (id < 0 || ms > 300)
            ESP_LOGW(TAG, "publish %s: id %d, took %d ms, outbox %d B", kind, id, ms,
                     esp_mqtt_client_get_outbox_size(s_mqtt));
    }
}

static void event(const char *ack, bool ok, bool done, const char *msg)
{
    cJSON *o = cJSON_CreateObject();
    cJSON_AddStringToObject(o, "ack", ack);
    cJSON_AddBoolToObject(o, "ok", ok);
    cJSON_AddBoolToObject(o, "done", done);
    cJSON_AddStringToObject(o, "msg", msg);
    char *s = cJSON_PrintUnformatted(o);
    publish("event", s);
    ESP_LOGI(TAG, "%s %s: %s", ack, done ? (ok ? "ok" : "failed") : "...", msg);
    cJSON_free(s);
    cJSON_Delete(o);
}

static const char *reset_reason(void)
{
    switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return "power-on";
    case ESP_RST_SW: return "software";
    case ESP_RST_PANIC: return "panic";
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT: return "watchdog";
    case ESP_RST_BROWNOUT: return "brownout";
    case ESP_RST_USB: return "usb";
    default: return "other";
    }
}

static void hello(void)
{
    // "build" tells two builds of the same git version apart (the first half of the ELF's SHA-256, which the
    // server also reads from an uploaded image): it is how the server sees that an update took.
    const esp_app_desc_t *d = esp_app_get_description();
    char s[300], build[17];
    ota_build(build);
    snprintf(s, sizeof s,
             "{\"kind\":\"car\",\"fw\":\"%s\",\"hw\":\"%s\",\"build\":\"%s\",\"built\":\"%s %s\",\"ota\":1,\"wifi_cmd\":2,"
             "\"up_s\":%lld,\"reset\":\"%s\",\"idf\":\"%s\"}",
             d->version, ota_hw(), build, d->date, d->time, esp_timer_get_time() / 1000000, reset_reason(),
             esp_get_idf_version());
    publish("hello", s);
}

static void state(void)
{
    wifi_ap_record_t ap;
    int wrssi = esp_wifi_sta_get_ap_info(&ap) == ESP_OK ? ap.rssi : 0;
    char uid[40] = "null";
    if (s_have_rx_uid)
        snprintf(uid, sizeof uid, "[%u,%u,%u,%u,%u,%u]", s_rx_uid[0], s_rx_uid[1], s_rx_uid[2], s_rx_uid[3],
                 s_rx_uid[4], s_rx_uid[5]);
    char s[420];
    snprintf(s, sizeof s,
             "{\"vbat\":%.2f,\"usb_only\":%s,\"low\":%s,\"link\":%s,\"lq\":%u,\"rssi\":%d,\"car\":%u,\"limit\":%u,"
             "\"up_s\":%lld,\"wifi_rssi\":%d,\"rx_uid\":%s,\"throttle\":%.2f,\"steer\":%.2f,\"yaw\":%.0f,\"imu\":%s,"
             "\"frames\":%lu,\"bad_frames\":%lu,\"pct\":%u}",
             g_car.vbat, g_car.battery ? "false" : "true", g_car.low ? "true" : "false",
             car_link_ok() ? "true" : "false", g_car.lq, g_car.rssi, g_set.car_no, g_set.speed_limit,
             esp_timer_get_time() / 1000000, wrssi, uid, g_car.throttle_out, g_car.steer_out, g_car.yaw_dps,
             g_car.imu_ok ? "true" : "false", (unsigned long)g_car.frames, (unsigned long)g_car.bad_frames,
             g_car.battery ? battery_percent(g_car.vbat) : 0);
    publish("state", s);
}

static void on_mqtt(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    esp_mqtt_event_handle_t e = data;
    switch ((esp_mqtt_event_id_t)id) {
    case MQTT_EVENT_CONNECTED: {
        ESP_LOGW(TAG, "MQTT up");
        s_auth_refused = 0;
        xEventGroupSetBits(s_ev, MQTT_UP);
        char t[48];
        topic(t, sizeof t, "cmd");
        esp_mqtt_client_subscribe(s_mqtt, t, 1);
        hello();
        break;
    }
    case MQTT_EVENT_DISCONNECTED: {
        wifi_ap_record_t ap;
        int rssi = esp_wifi_sta_get_ap_info(&ap) == ESP_OK ? ap.rssi : 0;
        ESP_LOGW(TAG, "MQTT down (WiFi rssi %d, outbox %d B)", rssi, esp_mqtt_client_get_outbox_size(s_mqtt));
        xEventGroupClearBits(s_ev, MQTT_UP);
        break;
    }
    case MQTT_EVENT_ERROR:
        if (e->error_handle)
            ESP_LOGW(TAG, "MQTT error: type %d, tls 0x%x, sock errno %d, refused %d", e->error_handle->error_type,
                     e->error_handle->esp_tls_last_esp_err, e->error_handle->esp_transport_sock_errno,
                     e->error_handle->connect_return_code);
        if (e->error_handle && e->error_handle->error_type == MQTT_ERROR_TYPE_CONNECTION_REFUSED &&
            (e->error_handle->connect_return_code == MQTT_CONNECTION_REFUSE_NOT_AUTHORIZED ||
             e->error_handle->connect_return_code == MQTT_CONNECTION_REFUSE_BAD_USERNAME))
            s_auth_refused++;
        break;
    case MQTT_EVENT_DATA:
        if (e->current_data_offset == 0 && e->data_len == e->total_data_len && e->data_len < 512) {
            char *s = malloc(e->data_len + 1);
            if (s) {
                memcpy(s, e->data, e->data_len);
                s[e->data_len] = 0;
                if (xQueueSend(s_cmds, &s, 0) != pdTRUE)
                    free(s);
            }
        }
        break;
    default:
        break;
    }
}

static void mqtt_start(void)
{
    if (s_mqtt || !login_set())
        return;
    static char uri[80];
    snprintf(uri, sizeof uri, "mqtt://%s", s_cfg.server);
    esp_mqtt_client_config_t mc = {
        .broker.address.uri = uri,
        .credentials.client_id = s_cfg.user,
        .credentials.username = s_cfg.user,
        .credentials.authentication.password = s_cfg.key,
        .session.keepalive = 10,  // the server sees the car gone within about 15 s; 5 s dropped every few minutes
        .network.reconnect_timeout_ms = 3000,
        .task.stack_size = 6144,
    };
    s_mqtt = esp_mqtt_client_init(&mc);
    esp_mqtt_client_register_event(s_mqtt, ESP_EVENT_ANY_ID, on_mqtt, NULL);
    esp_mqtt_client_start(s_mqtt);
}

// ---- commands from the server ----

static void pair(const char *ack, cJSON *j)
{
    int uid[6];
    cJSON *u = cJSON_GetObjectItem(j, "uid");
    if (cJSON_GetArraySize(u) != 6) {
        event(ack, false, true, "指令里的 UID 不对");
        return;
    }
    for (int i = 0; i < 6; i++)
        uid[i] = (int)cJSON_GetNumberValue(cJSON_GetArrayItem(u, i));

    // The receiver opens its hotspot only after ~60 s without a transmitter. Scan while still on the venue
    // WiFi, and say why it is taking long.
    event(ack, false, false, "等接收机开 WiFi：它要连不上遥控器约 60 秒才会开");
    int64_t t0 = esp_timer_get_time(), said = t0;
    wifi_ap_record_t ap;
    char msg[128];
    bool ok = false;
    // Joining its hotspot sometimes fails right after it appears (seen: reason 36, the next try fine): scan and try
    // again, within the same 180 s.
    for (int attempt = 1;; attempt++) {
        bool found = false;
        while (esp_timer_get_time() - t0 < 180 * 1000000LL) {
            if (elrs_find(&ap, false)) {
                found = true;
                break;
            }
            if (esp_timer_get_time() - said > 10 * 1000000LL) {
                char m[256];
                int s = (int)((esp_timer_get_time() - t0) / 1000000);
                if (car_link_ok())
                    snprintf(m, sizeof m, "接收机还连着遥控器（LQ %u%%）：请关掉原来那个驾驶台的遥控器。已等 %d 秒", g_car.lq, s);
                else if (s_rx_linked)
                    snprintf(m, sizeof m, "接收机这次上电后连过遥控器，不会自己开 WiFi：请把车重新上电（原来的遥控器保持关闭），"
                             "或在遥控器 ELRS 选单里对接收机选 Enable WiFi。已等 %d 秒", s);
                else
                    snprintf(m, sizeof m, "遥控信号已断，等接收机开 WiFi（断线约 60 秒后）。已等 %d 秒", s);
                event(ack, false, false, m);
                said = esp_timer_get_time();
            }
            vTaskDelay(pdMS_TO_TICKS(3000));
        }
        if (!found) {
            if (attempt > 1) {
                xEventGroupWaitBits(s_ev, MQTT_UP, pdFALSE, pdFALSE, pdMS_TO_TICKS(40000));
                event(ack, false, true, msg); // why the last join failed
                return;
            }
            event(ack, false, true, car_link_ok() ? "接收机一直连着遥控器，没开 WiFi。关掉原来的驾驶台再试一次"
                                    : s_rx_linked ? "接收机没开 WiFi：它这次上电后连过遥控器。把车重新上电后再按配对"
                                                  : "180 秒内没找到接收机的 WiFi");
            return;
        }
        event(ack, false, false, attempt == 1 ? "找到接收机的 WiFi，写入中（车会离线约 20 秒）"
                                              : "再试一次连接收机的 WiFi（车会离线约 20 秒）");
        bool no_join;
        ok = elrs_configure(&ap, uid, msg, sizeof msg, &no_join);
        // back on the venue WiFi: wait for the broker before reporting
        xEventGroupWaitBits(s_ev, MQTT_UP, pdFALSE, pdFALSE, pdMS_TO_TICKS(40000));
        if (ok || !no_join || attempt >= 4 || esp_timer_get_time() - t0 >= 180 * 1000000LL)
            break;
        char m[180];
        snprintf(m, sizeof m, "%s：重新扫描再试（第 %d 次）", msg, attempt + 1);
        event(ack, false, false, m);
        vTaskDelay(pdMS_TO_TICKS(2000));
    }
    event(ack, ok, true, msg);
}

static void host_of(const char *in, char *host, int hostsz, int *port);
static void mqtt_stop(void);
static void mqtt_start(void);

// "scan": the WiFi networks this car hears, strongest first, one line a name, on rc/dev/<id>/scan.
// Takes 2-3 s; the car stays on its WiFi (the radio leaves the channel for about 100 ms at a time).
static void wifi_scan(void)
{
    enum { MAX = 24, OUT = 15 };
    cJSON *o = cJSON_CreateObject(), *aps = cJSON_AddArrayToObject(o, "aps");
    cJSON_AddStringToObject(o, "cur", s_cfg.ssid);
    wifi_ap_record_t *r = calloc(MAX, sizeof *r);
    uint16_t n = MAX;
    esp_err_t err = (s_trial || s_lent || !r) ? ESP_ERR_INVALID_STATE : esp_wifi_scan_start(NULL, true);
    if (err == ESP_OK)
        err = esp_wifi_scan_get_ap_records(&n, r);  // strongest first
    if (err != ESP_OK) {
        cJSON_AddStringToObject(o, "error", esp_err_to_name(err));
        n = 0;
    }
    int out = 0;
    for (int i = 0; i < n && out < OUT; i++) {
        const char *ssid = (const char *)r[i].ssid;
        bool seen = !ssid[0];  // a hidden network has no name to offer
        for (int k = 0; k < i && !seen; k++)
            seen = !strcmp(ssid, (const char *)r[k].ssid);  // one line a name: its strongest access point
        if (seen)
            continue;
        cJSON *a = cJSON_CreateObject();
        cJSON_AddStringToObject(a, "ssid", ssid);
        cJSON_AddNumberToObject(a, "rssi", r[i].rssi);
        cJSON_AddNumberToObject(a, "lock", r[i].authmode != WIFI_AUTH_OPEN);
        cJSON_AddItemToArray(aps, a);
        out++;
    }
    free(r);
    char *s = cJSON_PrintUnformatted(o);
    publish("scan", s);
    ESP_LOGI(TAG, "scan: %d networks", out);
    cJSON_free(s);
    cJSON_Delete(o);
}

// "wifi" {ssid, pass}: move to another WiFi, and come back to this one if the server isn't reachable there.
static void wifi_cmd(const char *ack, cJSON *j)
{
    const char *ssid = cJSON_GetStringValue(cJSON_GetObjectItem(j, "ssid"));
    const char *pass = cJSON_GetStringValue(cJSON_GetObjectItem(j, "pass"));
    if (!pass)
        pass = "";
    size_t pl = strlen(pass);
    if (!ssid || !ssid[0] || strlen(ssid) > 32 || (pl && (pl < 8 || pl > 64))) {
        event(ack, false, true, "WiFi 名称或密码的长度不对");
        return;
    }
    if (s_trial) {
        event(ack, false, true, "上一次换 WiFi 还在进行");
        return;
    }
    if (!strcmp(ssid, s_cfg.ssid) && !strcmp(pass, s_cfg.pass)) {
        event(ack, true, true, "已经连着这个 WiFi");
        return;
    }
    strlcpy(s_new_ssid, ssid, sizeof s_new_ssid);
    strlcpy(s_new_pass, pass, sizeof s_new_pass);
    strlcpy(s_trial_ack, ack, sizeof s_trial_ack);
    pending_store(true);
    char m[160];
    snprintf(m, sizeof m, "正在换到 %s，连不上会回到 %s", s_new_ssid, s_cfg.ssid);
    event(ack, true, false, m);
    vTaskDelay(pdMS_TO_TICKS(700));  // let that out before the WiFi goes
    s_trial_failed = false;
    trial_begin();
    esp_wifi_disconnect();  // the disconnect brings venue_connect() in 3 s, with the new WiFi
}

// Once a second while a WiFi is on trial: keep it when the server answers, give it up when the time is over.
static void trial_tick(void)
{
    bool up = xEventGroupGetBits(s_ev) & MQTT_UP;
    char m[160];
    if (s_trial_failed && up && !s_trial) {
        s_trial_failed = false;
        snprintf(m, sizeof m, "连不上新 WiFi，已回到 %s", s_cfg.ssid);
        if (s_trial_ack[0])
            event(s_trial_ack, false, true, m);
        return;
    }
    if (!s_trial)
        return;
    if (up) {
        s_trial = false;
        s_new_ssid[0] = s_new_pass[0] = 0;
        save();  // the new WiFi, and the server's address if it moved
        pending_store(false);
        ESP_LOGW(TAG, "WiFi \"%s\" kept", s_cfg.ssid);
        snprintf(m, sizeof m, "已换到 %s", s_cfg.ssid);
        if (s_trial_ack[0])
            event(s_trial_ack, true, true, m);
    } else if (esp_timer_get_time() > s_trial_until) {
        s_trial = false;
        pending_store(false);
        char tried[33];
        strlcpy(tried, s_cfg.ssid, sizeof tried);
        load();  // the WiFi and server that worked
        ESP_LOGE(TAG, "no server over WiFi \"%s\" in %d s: back to \"%s\"", tried, TRIAL_S, s_cfg.ssid);
        s_trial_failed = true;
        mqtt_stop();  // its address may have been changed while looking for the server
        esp_timer_stop(s_retry);
        esp_wifi_disconnect();
        esp_timer_start_once(s_retry, 500 * 1000);  // not connected: no disconnect event would bring it
        mqtt_start();
    }
}

static void cmd_task(void *arg)
{
    for (;;) {
        char *s;
        xQueueReceive(s_cmds, &s, portMAX_DELAY);
        cJSON *j = cJSON_Parse(s);
        free(s);
        const char *ack = cJSON_GetStringValue(cJSON_GetObjectItem(j, "id"));
        const char *cmd = cJSON_GetStringValue(cJSON_GetObjectItem(j, "cmd"));
        if (!ack || !cmd) {
            cJSON_Delete(j);
            continue;
        }
        ESP_LOGI(TAG, "cmd %s %s", ack, cmd);
        if (!strcmp(cmd, "set")) {
            cJSON *car = cJSON_GetObjectItem(j, "car"), *lim = cJSON_GetObjectItem(j, "limit");
            int c = car ? (int)cJSON_GetNumberValue(car) : -1, l = lim ? (int)cJSON_GetNumberValue(lim) : -1;
            if ((car && (c < 1 || c > 15)) || (lim && (l < 0 || l > 100)))
                event(ack, false, true, "数值超出范围");
            else {
                if (car)
                    g_set.car_no = c;
                if (lim)
                    g_set.speed_limit = l;
                settings_save();
                char m[64];
                snprintf(m, sizeof m, "车号 %u，限速 %u%%", g_set.car_no, g_set.speed_limit);
                event(ack, true, true, m);
                state();
            }
        } else if (!strcmp(cmd, "reboot")) {
            event(ack, true, true, "重启中");
            vTaskDelay(pdMS_TO_TICKS(500));
            esp_restart();
        } else if (!strcmp(cmd, "pair")) {
            pair(ack, j);
        } else if (!strcmp(cmd, "scan")) {
            wifi_scan();
        } else if (!strcmp(cmd, "wifi")) {
            wifi_cmd(ack, j);
        } else if (!strcmp(cmd, "ota")) {
            char host[40];
            int port;
            host_of(s_cfg.server, host, sizeof host, &port);
            ota_run(ack, host, j, event);  // reboots if it worked
        } else
            event(ack, false, true, "不认识的指令");
        cJSON_Delete(j);
    }
}

// ---- finding the server and joining ----

// Broadcasts "rc-venue?" and takes the first answer: the server's address and ports.
static bool discover(char *host, int hostsz, int *web, int *mqtt)
{
    int sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (sock < 0)
        return false;
    int on = 1;
    setsockopt(sock, SOL_SOCKET, SO_BROADCAST, &on, sizeof on);
    struct timeval tv = {.tv_sec = 1};
    setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);
    uint32_t dst[2] = {0xFFFFFFFF, 0};
    esp_netif_ip_info_t info;
    if (esp_netif_get_ip_info(s_netif, &info) == ESP_OK)
        dst[1] = info.ip.addr | ~info.netmask.addr;
    bool ok = false;
    for (int tries = 0; tries < 2 && !ok; tries++) {
        for (int i = 0; i < 2; i++) {
            if (!dst[i])
                continue;
            struct sockaddr_in to = {.sin_family = AF_INET, .sin_port = htons(DISCOVER_PORT), .sin_addr.s_addr = dst[i]};
            sendto(sock, "rc-venue?", 9, 0, (struct sockaddr *)&to, sizeof to);
        }
        char buf[128];
        struct sockaddr_in from;
        socklen_t fl = sizeof from;
        int n = recvfrom(sock, buf, sizeof buf - 1, 0, (struct sockaddr *)&from, &fl);
        if (n <= 0)
            continue;
        buf[n] = 0;
        cJSON *j = cJSON_Parse(buf);
        if (j && cJSON_GetNumberValue(cJSON_GetObjectItem(j, "rcvenue")) == 1) {
            *web = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(j, "http"));
            *mqtt = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(j, "mqtt"));
            inet_ntoa_r(from.sin_addr, host, hostsz);
            ok = *web > 0 && *mqtt > 0;
        }
        cJSON_Delete(j);
    }
    close(sock);
    return ok;
}

static void host_of(const char *in, char *host, int hostsz, int *port)
{
    strlcpy(host, in, hostsz);
    char *c = strchr(host, ':');
    *port = 1883;
    if (c) {
        *c = 0;
        *port = atoi(c + 1);
    }
}

// One join request (or poll). Returns true once the login came.
static bool enroll(void)
{
    char url[96], body[200], out[256];
    snprintf(url, sizeof url, "http://%s:%d/api/enroll", s_host, s_web_port);
    snprintf(body, sizeof body, "{\"id\":\"%s\",\"kind\":\"car\",\"fw\":\"%s\",\"nonce\":\"%s\",\"car\":%u}", s_id,
             esp_app_get_description()->version, s_nonce, g_set.car_no);
    esp_http_client_config_t hc = {.url = url, .method = HTTP_METHOD_POST, .timeout_ms = 5000};
    esp_http_client_handle_t c = esp_http_client_init(&hc);
    esp_http_client_set_header(c, "Content-Type", "application/json");
    int st = -1, total = 0;
    if (esp_http_client_open(c, strlen(body)) == ESP_OK && esp_http_client_write(c, body, strlen(body)) == (int)strlen(body)) {
        esp_http_client_fetch_headers(c);
        st = esp_http_client_get_status_code(c);
        int n;
        while ((n = esp_http_client_read(c, out + total, sizeof out - 1 - total)) > 0)
            total += n;
    }
    out[total] = 0;
    esp_http_client_close(c);
    esp_http_client_cleanup(c);
    if (st != 200) {
        s_host[0] = 0;  // find it again
        s_join = "finding";
        return false;
    }
    cJSON *j = cJSON_Parse(out);
    const char *state = cJSON_GetStringValue(cJSON_GetObjectItem(j, "state"));
    bool done = false;
    if (state && !strcmp(state, "pending")) {
        const char *code = cJSON_GetStringValue(cJSON_GetObjectItem(j, "code"));
        strlcpy(s_code, code ? code : "", sizeof s_code);
        s_join = "pending";
    } else if (state && !strcmp(state, "ok")) {
        const char *user = cJSON_GetStringValue(cJSON_GetObjectItem(j, "user"));
        const char *key = cJSON_GetStringValue(cJSON_GetObjectItem(j, "key"));
        int mq = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(j, "mqtt"));
        if (user && key && mq > 0) {
            snprintf(s_cfg.server, sizeof s_cfg.server, "%s:%d", s_host, mq);
            strlcpy(s_cfg.user, user, sizeof s_cfg.user);
            strlcpy(s_cfg.key, key, sizeof s_cfg.key);
            save();
            ESP_LOGI(TAG, "added by the server at %s", s_cfg.server);
            s_join = "-";
            done = true;
        }
    }
    cJSON_Delete(j);
    return done;
}

static void mqtt_stop(void)
{
    if (s_mqtt) {
        esp_mqtt_client_destroy(s_mqtt);
        s_mqtt = NULL;
    }
    xEventGroupClearBits(s_ev, MQTT_UP);
}

// Every 3 s on the venue WiFi: join if there is no login, find the server again if it went away.
static void server_tick(void)
{
    int64_t now = esp_timer_get_time();
    if (s_auth_refused >= 2) {  // deleted on the fleet page: drop the login and ask to join again
        ESP_LOGW(TAG, "the server refused this car's login: asking to join again");
        mqtt_stop();
        int port;
        host_of(s_cfg.server, s_host, sizeof s_host, &port);
        s_web_port = 8080;
        s_cfg.user[0] = s_cfg.key[0] = 0;
        save();
        s_auth_refused = 0;
    }
    if (login_set()) {
        if (xEventGroupGetBits(s_ev) & MQTT_UP) {
            s_mqtt_down_since = 0;
            return;
        }
        if (!s_mqtt_down_since)
            s_mqtt_down_since = now;
        if (now - s_mqtt_down_since < (s_trial ? 10000000 : 30000000) || now < s_next_find)
            return;
        s_next_find = now + 30000000;
        char host[40], cur[40];
        int web, mq, port;
        host_of(s_cfg.server, cur, sizeof cur, &port);
        if (discover(host, sizeof host, &web, &mq) && (strcmp(host, cur) || mq != port)) {
            ESP_LOGI(TAG, "the server moved: %s:%d -> %s:%d", cur, port, host, mq);
            snprintf(s_cfg.server, sizeof s_cfg.server, "%s:%d", host, mq);
            save();
            mqtt_stop();
            mqtt_start();
        }
        return;
    }
    if (!s_host[0]) {
        int mq;
        s_join = "finding";
        if (!discover(s_host, sizeof s_host, &s_web_port, &mq)) {
            s_host[0] = 0;
            return;
        }
        ESP_LOGI(TAG, "found the server at %s", s_host);
    }
    if (enroll())
        mqtt_start();
}

static void state_task(void *arg)
{
    int n = 0;
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(1000));
        if (car_link_ok())
            s_rx_linked = true;
        state();
        trial_tick();
        if (++n % 3 == 0 && configured() && !s_lent && (xEventGroupGetBits(s_ev) & GOT_IP))
            server_tick();
    }
}

// ---- start and console ----

void net_start(void)
{
    uint8_t mac[6];
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    snprintf(s_id, sizeof s_id, "%02x%02x%02x%02x%02x%02x", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    s_ev = xEventGroupCreate();
    s_cmds = xQueueCreate(4, sizeof(char *));
    load();
    if (s_new_ssid[0] && configured())  // switched off while trying a new WiFi: once more
        trial_begin();
    xTaskCreatePinnedToCore(cmd_task, "net_cmd", 6144, NULL, 2, NULL, 0);
    uint8_t r[16];
    esp_fill_random(r, sizeof r);
    for (int i = 0; i < 16; i++)
        snprintf(s_nonce + 2 * i, 3, "%02x", r[i]);
    xTaskCreatePinnedToCore(state_task, "net_state", 6144, NULL, 1, NULL, 0);
    if (!configured()) {
        ESP_LOGI(TAG, "no venue WiFi: use the server's /provision page");
        return;
    }
    if (net_wifi_up() == ESP_OK)
        mqtt_start();
    ESP_LOGI(TAG, "venue WiFi \"%s\", server %s", s_cfg.ssid, s_cfg.server);
}

bool net_mqtt_up(void) { return s_ev && (xEventGroupGetBits(s_ev) & MQTT_UP); }
bool net_has_login(void) { return configured() && login_set(); }

void net_print_id(void) { printf("id %s car %s\n", s_id, esp_app_get_description()->version); }

static void print_status(void)
{
    const char *wifi = !configured() ? "unset" : s_lent ? "lent" : (xEventGroupGetBits(s_ev) & GOT_IP) ? "up" : "down";
    const char *mqtt = !login_set() ? "unset" : (xEventGroupGetBits(s_ev) & MQTT_UP) ? "up" : "down";
    char ip[16] = "-";
    esp_netif_ip_info_t info;
    if (s_netif && (xEventGroupGetBits(s_ev) & GOT_IP) && esp_netif_get_ip_info(s_netif, &info) == ESP_OK)
        snprintf(ip, sizeof ip, IPSTR, IP2STR(&info.ip));
    printf("net ssid \"%s\" wifi %s ip %s server %s user %s mqtt %s join %s%s%s\n", s_cfg.ssid, wifi, ip,
           s_cfg.server[0] ? s_cfg.server : "-", s_cfg.user[0] ? s_cfg.user : "-", mqtt, s_join,
           !strcmp(s_join, "pending") ? " code " : "", !strcmp(s_join, "pending") ? s_code : "");
}

void net_console(const char *sub, const char *rest)
{
    rest = rest ? rest : "";
    if (!sub) {
        print_status();
    } else if (!strcmp(sub, "ssid")) {
        strlcpy(s_cfg.ssid, rest, sizeof s_cfg.ssid), printf("ok\n");
    } else if (!strcmp(sub, "pass")) {
        strlcpy(s_cfg.pass, rest, sizeof s_cfg.pass), printf("ok\n");
    } else if (!strcmp(sub, "server")) {
        strlcpy(s_cfg.server, rest, sizeof s_cfg.server);
        if (s_cfg.server[0] && !strchr(s_cfg.server, ':'))
            strlcat(s_cfg.server, ":1883", sizeof s_cfg.server);
        printf("ok\n");
    } else if (!strcmp(sub, "user")) {
        strlcpy(s_cfg.user, rest, sizeof s_cfg.user), printf("ok\n");
    } else if (!strcmp(sub, "key")) {
        strlcpy(s_cfg.key, rest, sizeof s_cfg.key), printf("ok\n");
    } else if (!strcmp(sub, "save")) {
        save();
        printf("ok saved, restarting to connect\n");
        vTaskDelay(pdMS_TO_TICKS(300));
        esp_restart();  // simplest way to bring WiFi and MQTT up with the new settings
    } else if (!strcmp(sub, "clear")) {
        memset(&s_cfg, 0, sizeof s_cfg);
        save();
        printf("ok cleared, restarting\n");
        vTaskDelay(pdMS_TO_TICKS(300));
        esp_restart();
    } else
        printf("net | net ssid <name> | net pass <password> | net server <host[:port]> | net user <id> | "
               "net key <password> | net save | net clear\n");
}
