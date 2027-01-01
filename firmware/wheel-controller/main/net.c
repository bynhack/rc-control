// The wheel controller on the venue network. Settings come over the console (the server's /provision page) and
// live in NVS namespace "net". Topics, the same as the cars' (server/internal/fleet):
//
//   rc/dev/{id}/hello  -> on connect: kind "wheel", firmware, reset reason
//   rc/dev/{id}/state  -> every second: active car, radio, ELRS module and link, wheel, engine
//   rc/dev/{id}/event  -> command progress: {ack, ok, done, msg}
//   rc/dev/{id}/cmd    <- {id, cmd: set | reboot | tx_uid | rx_wifi | ota, ...}
//
// tx_uid writes a new UID into the ELRS module (a Nano flashed as "RX as TX"): the module is told to start its
// own hotspot through its CRSF menu ("Enable WiFi"), the P4 joins it, overrides the UID in /options.json and
// restarts it. rx_wifi tells the bound receiver to start its hotspot ("Enable Rx WiFi"), so a car can be paired
// to another station without being powered off.
//
// The WiFi network can also be picked on the screen (display_p4.c: net_scan / net_join). The server login comes
// either from /provision over USB or by joining: with no login, once on the WiFi the P4 broadcasts "rc-venue?" to
// UDP 41883, the server answers with its ports (server/internal/discover), and the P4 asks to join with
// POST /api/enroll {id, kind, fw, nonce}, every 3 s. The fleet page lists it with a 4-digit code, which the screen
// shows too; once staff accept it, the answer carries the broker login, saved here like a USB one. If the broker
// later refuses the login (the P4 was deleted on the fleet page), it is dropped and the P4 asks again. With a login
// but no broker for 30 s, it looks for the server again, in case its address changed.
//
// Everything here runs on core 0 at low priority: the CRSF sender on core 1 must never wait for it.
#include <stdio.h>
#include <string.h>

#include "cJSON.h"
#include "esp_app_desc.h"
#include "esp_event.h"
#include "esp_http_client.h"
#include "diag.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_random.h"
#include "esp_netif.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "lwip/sockets.h"
#include "mqtt_client.h"
#include "mbedtls/md5.h"
#include "nvs.h"

#include "control.h"
#include "crsf.h"
#include "net.h"
#include "ota.h"
#include "radio.h"

static const char *TAG = "net";

#define GOT_IP BIT0
#define MQTT_UP BIT1
#define ASSOC BIT2 // associated with an access point (the module's hotspot uses a fixed address, no DHCP)

typedef struct {
    char ssid[33];
    char pass[65];
    char server[64]; // host:port of the broker
    char user[32];
    char key[64];
} netcfg_t;

static netcfg_t s_cfg;
static char s_id[13];
static EventGroupHandle_t s_ev;
static esp_netif_t *s_netif;
static esp_mqtt_client_handle_t s_mqtt;
static esp_timer_handle_t s_retry;
static QueueHandle_t s_cmds;
static bool s_wifi_ok;      // the C6 came up
static bool s_wifi_tried;   // wifi_start() has run
static volatile net_wifi_t s_wifi = NET_WIFI_OFF;
static volatile int s_reason;
// For the server's log: how often the WiFi link and the server connection were lost since the start, and the last
// crash (diag.c), read once at the start and sent with every hello of this run.
static volatile uint32_t s_wifi_drops, s_mqtt_drops;
static char s_crash[320];

// Screen requests, done by net_task so the UI never waits on the C6.
typedef struct {
    enum { REQ_SCAN, REQ_JOIN, REQ_SERVER, REQ_PHRASE } kind;
    char ssid[33];
    char pass[65];
} net_req_t;
static QueueHandle_t s_reqs;
static portMUX_TYPE s_scan_lock = portMUX_INITIALIZER_UNLOCKED;
static net_ap_t s_aps[NET_MAX_APS];
static int s_ap_count;
static volatile bool s_scanning;
static volatile bool s_hold; // a scan is running: no reconnect attempts, or the C6 refuses to scan
static volatile bool s_lent; // the radio is on the ELRS module's hotspot (tx_uid)
static uint8_t s_tx_uid[6];  // the module's UID as last read from it
static bool s_have_tx_uid;

// joining the venue (no login yet), and finding the server again
#define DISCOVER_PORT 41883
#define WEB_PORT 8080 // the server's web port when its address is typed in
static char s_nonce[33];          // this boot's join request
static char s_manual[40];         // the server's address typed on the screen (NVS "manual"), "" = discover
static char s_host[40];           // the server's address, once known
static int s_web_port;            // its web port (enroll)
static volatile net_srv_t s_srv = NET_SRV_WAIT_WIFI;
static char s_code[8];
static int s_misses;              // discovery attempts with no answer
static int64_t s_mqtt_down_since; // with a login: broker down since (us), 0 = up
static int64_t s_next_find;
static volatile int s_auth_refused; // the broker refused the login this many times in a row
static char s_pend_phrase[65];      // typed while off the server: written locally, sent to the server once back
static void send_phrase(const char *phrase);
static void save_pending_phrase(void);
static void on_info(const char *data, int len);

static bool server_set(void) { return s_cfg.server[0] && s_cfg.user[0]; }

// ---- NVS ----

static void load(void) {
    nvs_handle_t h;
    memset(&s_cfg, 0, sizeof s_cfg);
    if (nvs_open("net", NVS_READONLY, &h) != ESP_OK) {
        return;
    }
    size_t n;
    n = sizeof s_cfg.ssid, nvs_get_str(h, "ssid", s_cfg.ssid, &n);
    n = sizeof s_cfg.pass, nvs_get_str(h, "pass", s_cfg.pass, &n);
    n = sizeof s_cfg.server, nvs_get_str(h, "server", s_cfg.server, &n);
    n = sizeof s_cfg.user, nvs_get_str(h, "user", s_cfg.user, &n);
    n = sizeof s_cfg.key, nvs_get_str(h, "key", s_cfg.key, &n);
    n = sizeof s_manual, nvs_get_str(h, "manual", s_manual, &n);
    n = sizeof s_pend_phrase, nvs_get_str(h, "phrase", s_pend_phrase, &n);
    n = 6;
    s_have_tx_uid = nvs_get_blob(h, "txuid", s_tx_uid, &n) == ESP_OK && n == 6;
    nvs_close(h);
}

static void save(void) {
    nvs_handle_t h;
    if (nvs_open("net", NVS_READWRITE, &h) != ESP_OK) {
        return;
    }
    nvs_set_str(h, "ssid", s_cfg.ssid);
    nvs_set_str(h, "pass", s_cfg.pass);
    nvs_set_str(h, "server", s_cfg.server);
    nvs_set_str(h, "user", s_cfg.user);
    nvs_set_str(h, "key", s_cfg.key);
    nvs_set_str(h, "manual", s_manual);
    nvs_commit(h);
    nvs_close(h);
}

// ---- WiFi ----

static void connect_venue(void) {
    if (!s_cfg.ssid[0]) {
        return;
    }
    s_wifi = NET_WIFI_CONNECTING;
    wifi_config_t wc = {0};
    strlcpy((char *)wc.sta.ssid, s_cfg.ssid, sizeof wc.sta.ssid);
    strlcpy((char *)wc.sta.password, s_cfg.pass, sizeof wc.sta.password);
    wc.sta.threshold.authmode = s_cfg.pass[0] ? WIFI_AUTH_WPA_PSK : WIFI_AUTH_OPEN;
    wc.sta.scan_method = WIFI_ALL_CHANNEL_SCAN;
    wc.sta.sort_method = WIFI_CONNECT_AP_BY_SIGNAL;
    esp_wifi_set_config(WIFI_IF_STA, &wc);
    esp_wifi_connect();
}

static void retry_cb(void *arg) {
    if (s_cfg.ssid[0] && !s_hold && !s_lent) {
        esp_wifi_connect();
    }
}

static void on_wifi(void *arg, esp_event_base_t base, int32_t id, void *data) {
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        connect_venue();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_CONNECTED) {
        xEventGroupSetBits(s_ev, ASSOC);
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        s_wifi = NET_WIFI_UP;
        xEventGroupSetBits(s_ev, GOT_IP);
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        s_reason = ((wifi_event_sta_disconnected_t *)data)->reason;
        if (xEventGroupGetBits(s_ev) & GOT_IP) { // a link that was up went down: failed tries to join do not count
            s_wifi_drops++;
        }
        xEventGroupClearBits(s_ev, GOT_IP | ASSOC);
        if (s_cfg.ssid[0] && !s_lent) {
            s_wifi = NET_WIFI_FAILED;
            esp_timer_stop(s_retry);
            esp_timer_start_once(s_retry, 3000 * 1000); // try again in 3 s
        }
    }
}

static bool wifi_start(void) {
    if (s_wifi_tried) {
        return s_wifi_ok;
    }
    s_wifi_tried = true;
    esp_log_level_set("wifi", ESP_LOG_WARN);
    esp_log_level_set("mqtt_client", ESP_LOG_ERROR);
    esp_log_level_set("transport_base", ESP_LOG_ERROR);
    if (esp_netif_init() != ESP_OK) {
        return false;
    }
    esp_err_t err = esp_event_loop_create_default();
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        return false;
    }
    s_netif = esp_netif_create_default_wifi_sta();
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    // esp_hosted brings up the C6 over SDIO here; a board without one (or a C6 without the hosted firmware) fails
    if ((err = esp_wifi_init(&cfg)) != ESP_OK) {
        ESP_LOGE(TAG, "WiFi (ESP32-C6) init failed: %s", esp_err_to_name(err));
        return false;
    }
    esp_wifi_set_storage(WIFI_STORAGE_RAM);
    esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_wifi, NULL);
    esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_wifi, NULL);
    esp_timer_create_args_t ta = {.callback = retry_cb, .name = "wifi_retry"};
    esp_timer_create(&ta, &s_retry);
    esp_wifi_set_mode(WIFI_MODE_STA);
    if (esp_wifi_start() != ESP_OK) {
        return false;
    }
    esp_wifi_set_ps(WIFI_PS_NONE); // mains powered: no modem sleep, which made the broker drop it now and then
    // Set here, not only by net_start(): on a board with no WiFi saved, the first start is the screen's scan, and
    // without this the join after it saw "not ok" and the screen said the C6 did not answer.
    s_wifi_ok = true;
    return true;
}

// ---- MQTT ----

static void publish(const char *kind, const char *json) {
    char t[48];
    snprintf(t, sizeof t, "rc/dev/%s/%s", s_id, kind);
    if (s_mqtt && (xEventGroupGetBits(s_ev) & MQTT_UP)) {
        esp_mqtt_client_publish(s_mqtt, t, json, 0, 1, 0);
    }
}

static void event_step(const char *ack, bool ok, bool done, const char *msg) {
    cJSON *o = cJSON_CreateObject();
    cJSON_AddStringToObject(o, "ack", ack);
    cJSON_AddBoolToObject(o, "ok", ok);
    cJSON_AddBoolToObject(o, "done", done);
    cJSON_AddStringToObject(o, "msg", msg);
    char *s = cJSON_PrintUnformatted(o);
    publish("event", s);
    cJSON_free(s);
    cJSON_Delete(o);
}

static void event(const char *ack, bool ok, const char *msg) { event_step(ack, ok, true, msg); }

static const char *reset_reason(void) {
    switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return "power-on";
    case ESP_RST_SW: return "software";
    case ESP_RST_PANIC: return "panic";
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT: return "watchdog";
    case ESP_RST_BROWNOUT: return "brownout";
    default: return "other";
    }
}

static void hello(void) {
    // "build" tells two builds of the same git version apart: it is how the server sees that an update took
    const esp_app_desc_t *d = esp_app_get_description();
    static char s[760]; // only the MQTT task says hello
    char build[17];
    ota_build(build);
    int n = snprintf(s, sizeof s,
             "{\"kind\":\"wheel\",\"fw\":\"%s\",\"hw\":\"%s\",\"build\":\"%s\",\"built\":\"%s %s\",\"ota\":1,\"ota_enc\":\"zlib\",\"up_s\":%lld,"
             "\"reset\":\"%s\",\"idf\":\"%s\",\"wifi_drops\":%lu,\"wifi_reason\":%d,\"mqtt_drops\":%lu",
             d->version, ota_hw(), build, d->date, d->time, esp_timer_get_time() / 1000000, reset_reason(),
             esp_get_idf_version(), (unsigned long)s_wifi_drops, s_reason, (unsigned long)s_mqtt_drops);
    if (s_crash[0]) { // where the run before this one died
        n += snprintf(s + n, sizeof s - n, ",\"crash\":\"%s\"", s_crash);
    }
    snprintf(s + n, sizeof s - n, "}");
    publish("hello", s);
}

static void state(void) {
    // only on the server: before that the C6 may still be starting, and esp_wifi_* must not race its init
    if (!s_mqtt || !(xEventGroupGetBits(s_ev) & MQTT_UP)) {
        return;
    }
    int64_t now = esp_timer_get_time();
    crsf_status_t cs = crsf_status();
    control_view_t v = control_view(now);
    int active = car_active();
    car_t car = car_get(active);
    wifi_ap_record_t ap;
    int wrssi = esp_wifi_sta_get_ap_info(&ap) == ESP_OK ? ap.rssi : 0;
    cJSON *o = cJSON_CreateObject();
    cJSON_AddNumberToObject(o, "car", active + 1);
    cJSON_AddStringToObject(o, "car_name", car.name);
    cJSON_AddStringToObject(o, "radio", radio_kind_name(car.radio.kind));
    cJSON_AddBoolToObject(o, "module", car.radio.kind == RADIO_ELRS && cs.module);
    cJSON_AddBoolToObject(o, "link", car.radio.kind == RADIO_ELRS && cs.link);
    cJSON_AddNumberToObject(o, "lq", cs.link ? cs.lq : 0);
    cJSON_AddNumberToObject(o, "rssi", cs.link ? cs.rssi : 0);
    cJSON_AddBoolToObject(o, "wheel", wheel_attached());
    cJSON_AddBoolToObject(o, "engine", v.engine);
    cJSON_AddNumberToObject(o, "up_s", (double)(now / 1000000));
    cJSON_AddNumberToObject(o, "wifi_rssi", wrssi);
    cJSON_AddNumberToObject(o, "wifi_ch", wrssi ? ap.primary : 0);
    cJSON_AddNumberToObject(o, "wifi_drops", s_wifi_drops);
    cJSON_AddNumberToObject(o, "wifi_reason", s_reason);
    cJSON_AddNumberToObject(o, "mqtt_drops", s_mqtt_drops);
    // esp_hosted takes its packet buffers from this pool and stops the program when it is empty
    cJSON_AddNumberToObject(o, "dma_min", heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA));
    if (s_have_tx_uid) {
        int u[6];
        for (int i = 0; i < 6; i++) {
            u[i] = s_tx_uid[i];
        }
        cJSON_AddItemToObject(o, "tx_uid", cJSON_CreateIntArray(u, 6));
    }
    char *s = cJSON_PrintUnformatted(o);
    publish("state", s);
    cJSON_free(s);
    cJSON_Delete(o);
}

static void on_mqtt(void *arg, esp_event_base_t base, int32_t id, void *data) {
    esp_mqtt_event_handle_t e = data;
    switch ((esp_mqtt_event_id_t)id) {
    case MQTT_EVENT_CONNECTED: {
        s_auth_refused = 0;
        xEventGroupSetBits(s_ev, MQTT_UP);
        char t[48];
        snprintf(t, sizeof t, "rc/dev/%s/cmd", s_id);
        esp_mqtt_client_subscribe(s_mqtt, t, 1);
        snprintf(t, sizeof t, "rc/dev/%s/info", s_id);
        esp_mqtt_client_subscribe(s_mqtt, t, 0);
        hello();
        if (s_pend_phrase[0]) { // set on the screen while off the server
            send_phrase(s_pend_phrase);
            s_pend_phrase[0] = 0;
            save_pending_phrase();
        }
        ESP_LOGI(TAG, "on the server");
        break;
    }
    case MQTT_EVENT_DISCONNECTED:
        if (xEventGroupGetBits(s_ev) & MQTT_UP) {
            s_mqtt_drops++;
        }
        xEventGroupClearBits(s_ev, MQTT_UP);
        break;
    case MQTT_EVENT_ERROR:
        if (e->error_handle && e->error_handle->error_type == MQTT_ERROR_TYPE_CONNECTION_REFUSED &&
            (e->error_handle->connect_return_code == MQTT_CONNECTION_REFUSE_NOT_AUTHORIZED ||
             e->error_handle->connect_return_code == MQTT_CONNECTION_REFUSE_BAD_USERNAME)) {
            s_auth_refused++;
        }
        break;
    case MQTT_EVENT_DATA:
        if (e->topic_len > 5 && !memcmp(e->topic + e->topic_len - 5, "/info", 5)) {
            if (e->current_data_offset == 0 && e->data_len == e->total_data_len) {
                on_info(e->data, e->data_len);
            }
            break;
        }
        if (e->current_data_offset == 0 && e->data_len == e->total_data_len && e->data_len < 512) {
            char *s = malloc(e->data_len + 1);
            if (s) {
                memcpy(s, e->data, e->data_len);
                s[e->data_len] = 0;
                if (xQueueSend(s_cmds, &s, 0) != pdTRUE) {
                    free(s);
                }
            }
        }
        break;
    default:
        break;
    }
}

static void mqtt_start(void) {
    if (s_mqtt || !server_set()) {
        return;
    }
    static char uri[80];
    snprintf(uri, sizeof uri, "mqtt://%s", s_cfg.server);
    esp_mqtt_client_config_t mc = {
        .broker.address.uri = uri,
        .credentials.client_id = s_cfg.user,
        .credentials.username = s_cfg.user,
        .credentials.authentication.password = s_cfg.key,
        .session.keepalive = 10, // the server sees it gone within about 15 s; 5 s dropped every few minutes
        .network.reconnect_timeout_ms = 3000,
        .task.stack_size = 6144,
        .task.priority = 3,
    };
    s_mqtt = esp_mqtt_client_init(&mc);
    esp_mqtt_client_register_event(s_mqtt, ESP_EVENT_ANY_ID, on_mqtt, NULL);
    esp_mqtt_client_start(s_mqtt);
}

static void mqtt_stop(void) {
    if (s_mqtt) {
        esp_mqtt_client_destroy(s_mqtt);
        s_mqtt = NULL;
    }
    xEventGroupClearBits(s_ev, MQTT_UP);
}

// ---- commands ----

static void do_scan(void) {
    if (!wifi_start()) {
        s_scanning = false;
        return;
    }
    // The C6 refuses to scan while it is connecting: stop the retries (a wrong password retries forever),
    // let a connect attempt in progress end, and scan; try a few times.
    bool up = xEventGroupGetBits(s_ev) & GOT_IP;
    s_hold = true;
    esp_timer_stop(s_retry);
    if (!up) {
        esp_wifi_disconnect();
        vTaskDelay(pdMS_TO_TICKS(300));
    }
    wifi_scan_config_t sc = {.show_hidden = false};
    int n = 0;
    static wifi_ap_record_t recs[24];
    for (int tries = 0; tries < 4; tries++) {
        esp_err_t err = esp_wifi_scan_start(&sc, true);
        if (err == ESP_OK) {
            uint16_t got = sizeof recs / sizeof recs[0];
            esp_wifi_scan_get_ap_records(&got, recs);
            n = got;
            break;
        }
        ESP_LOGW(TAG, "scan refused (%s), trying again", esp_err_to_name(err));
        vTaskDelay(pdMS_TO_TICKS(700));
    }
    s_hold = false;
    if (!up && s_cfg.ssid[0]) {
        esp_wifi_connect(); // back to trying the saved network
    }
    // strongest first (the C6 sorts already), one entry per name
    net_ap_t out[NET_MAX_APS];
    int k = 0;
    for (int i = 0; i < n && k < NET_MAX_APS; i++) {
        if (!recs[i].ssid[0]) {
            continue;
        }
        bool dup = false;
        for (int j = 0; j < k && !dup; j++) {
            dup = !strcmp(out[j].ssid, (const char *)recs[i].ssid);
        }
        if (dup) {
            continue;
        }
        strlcpy(out[k].ssid, (const char *)recs[i].ssid, sizeof out[k].ssid);
        out[k].rssi = recs[i].rssi;
        out[k].secure = recs[i].authmode != WIFI_AUTH_OPEN;
        k++;
    }
    taskENTER_CRITICAL(&s_scan_lock);
    memcpy(s_aps, out, sizeof(net_ap_t) * k);
    s_ap_count = k;
    taskEXIT_CRITICAL(&s_scan_lock);
    s_scanning = false;
    ESP_LOGI(TAG, "scan: %d networks", k);
}

static void do_join(const net_req_t *r) {
    strlcpy(s_cfg.ssid, r->ssid, sizeof s_cfg.ssid);
    strlcpy(s_cfg.pass, r->pass, sizeof s_cfg.pass);
    save();
    ESP_LOGI(TAG, "WiFi set on the screen: \"%s\"", s_cfg.ssid);
    if (!wifi_start()) {
        return;
    }
    esp_timer_stop(s_retry);
    esp_wifi_disconnect();
    vTaskDelay(pdMS_TO_TICKS(200));
    connect_venue();
    mqtt_start(); // no-op unless the server login is set; esp-mqtt reconnects by itself otherwise
}

// ---- the ELRS module's own WiFi ----

#define TX_SSID "ExpressLRS TX"
#define TX_PASS "expresslrs"
#define TX_HOST "http://10.0.0.1"

static void save_tx_uid(const uint8_t u[6]) {
    memcpy(s_tx_uid, u, 6);
    s_have_tx_uid = true;
    nvs_handle_t h;
    if (nvs_open("net", NVS_READWRITE, &h) == ESP_OK) {
        nvs_set_blob(h, "txuid", s_tx_uid, 6);
        nvs_commit(h);
        nvs_close(h);
    }
}

// One HTTP request to the module; the body to out (cut at outsz). Returns the status, -1 if it didn't get through.
static int http_url(esp_http_client_method_t method, const char *url, const char *body, char *out, int outsz) {
    esp_http_client_config_t hc = {.url = url, .method = method, .timeout_ms = 5000};
    esp_http_client_handle_t c = esp_http_client_init(&hc);
    int blen = body ? strlen(body) : 0;
    if (body) {
        esp_http_client_set_header(c, "Content-Type", "application/json");
    }
    if (esp_http_client_open(c, blen) != ESP_OK || (blen && esp_http_client_write(c, body, blen) != blen)) {
        esp_http_client_cleanup(c);
        return -1;
    }
    esp_http_client_fetch_headers(c);
    int status = esp_http_client_get_status_code(c);
    int total = 0, n;
    char tmp[256];
    while ((n = esp_http_client_read(c, tmp, sizeof tmp)) > 0) {
        if (out) {
            int k = outsz - 1 - total < n ? outsz - 1 - total : n;
            if (k > 0) {
                memcpy(out + total, tmp, k);
                total += k;
            }
        }
    }
    if (out) {
        out[total] = 0;
    }
    esp_http_client_close(c);
    esp_http_client_cleanup(c);
    ESP_LOGI(TAG, "%s %s -> HTTP %d", method == HTTP_METHOD_POST ? "POST" : "GET", url, status);
    return status;
}

static int http(esp_http_client_method_t method, const char *path, const char *body, char *out, int outsz) {
    char url[64];
    snprintf(url, sizeof url, TX_HOST "%s", path);
    return http_url(method, url, body, out, outsz);
}

static bool find_ap(const char *ssid, wifi_ap_record_t *best) {
    wifi_scan_config_t sc = {.show_hidden = false};
    best->rssi = -128;
    s_hold = true;
    esp_err_t err = esp_wifi_scan_start(&sc, true);
    s_hold = false;
    if (err != ESP_OK) {
        return false;
    }
    static wifi_ap_record_t recs[24];
    uint16_t n = sizeof recs / sizeof recs[0];
    esp_wifi_scan_get_ap_records(&n, recs);
    for (int i = 0; i < n; i++) {
        if (!strcmp((const char *)recs[i].ssid, ssid) && recs[i].rssi > best->rssi) {
            *best = recs[i];
        }
    }
    return best->rssi > -128;
}

// Leave the venue WiFi for `ap`; false if it can't be joined.
static bool lend(const wifi_ap_record_t *ap) {
    s_lent = true;
    esp_timer_stop(s_retry);
    if (s_mqtt) {
        esp_mqtt_client_stop(s_mqtt);
    }
    xEventGroupClearBits(s_ev, MQTT_UP);
    esp_wifi_disconnect();
    vTaskDelay(pdMS_TO_TICKS(500));
    xEventGroupClearBits(s_ev, GOT_IP | ASSOC);
    // A fixed address on the module's network (ELRS: 10.0.0.1/24): its DHCP often gave none (seen twice in a row)
    esp_netif_dhcpc_stop(s_netif);
    esp_netif_ip_info_t ip = {0};
    ip.ip.addr = ESP_IP4TOADDR(10, 0, 0, 77);
    ip.netmask.addr = ESP_IP4TOADDR(255, 255, 255, 0);
    ip.gw.addr = ESP_IP4TOADDR(10, 0, 0, 1);
    esp_netif_set_ip_info(s_netif, &ip);
    wifi_config_t wc = {0};
    strlcpy((char *)wc.sta.ssid, TX_SSID, sizeof wc.sta.ssid);
    strlcpy((char *)wc.sta.password, TX_PASS, sizeof wc.sta.password);
    memcpy(wc.sta.bssid, ap->bssid, 6);
    wc.sta.bssid_set = true;
    wc.sta.channel = ap->primary;
    wc.sta.threshold.authmode = WIFI_AUTH_WPA2_PSK;
    esp_wifi_set_config(WIFI_IF_STA, &wc);
    for (int tries = 0; tries < 3; tries++) {
        esp_wifi_connect();
        if (xEventGroupWaitBits(s_ev, ASSOC, pdFALSE, pdFALSE, pdMS_TO_TICKS(15000)) & ASSOC) {
            vTaskDelay(pdMS_TO_TICKS(500));
            return true;
        }
        esp_wifi_disconnect();
        vTaskDelay(pdMS_TO_TICKS(2000));
    }
    return false;
}

static void give_back(void) {
    esp_wifi_disconnect();
    vTaskDelay(pdMS_TO_TICKS(300));
    s_lent = false;
    xEventGroupClearBits(s_ev, GOT_IP | ASSOC);
    esp_netif_dhcpc_start(s_netif); // back to DHCP for the venue
    connect_venue();
    if (s_mqtt) {
        esp_mqtt_client_start(s_mqtt);
    }
}

// Read the module's options and write them back with the new UID (customised, so ELRS keeps the file over the
// UID built into its firmware), then restart the module. GET /options.json would only return what was loaded at
// boot, so the check is done after the restart, on the UID in use (read_uid).
static bool write_options(const int uid[6], char *msg, int msglen) {
    static char page[2048];
    if (http(HTTP_METHOD_GET, "/config", NULL, page, sizeof page) != 200) {
        snprintf(msg, msglen, "读不到发射端设置");
        return false;
    }
    cJSON *root = cJSON_Parse(page);
    cJSON *opts = cJSON_GetObjectItem(root, "options");
    if (!cJSON_IsObject(opts) || !cJSON_GetObjectItem(opts, "flash-discriminator")) {
        cJSON_Delete(root);
        snprintf(msg, msglen, "发射端设置的格式不对（不是 ELRS 3.x？）");
        return false;
    }
    cJSON_DeleteItemFromObject(opts, "uid");
    cJSON_AddItemToObject(opts, "uid", cJSON_CreateIntArray(uid, 6));
    cJSON_DeleteItemFromObject(opts, "customised");
    cJSON_AddBoolToObject(opts, "customised", true);
    char *body = cJSON_PrintUnformatted(opts);
    cJSON_Delete(root);
    int st = http(HTTP_METHOD_POST, "/options.json", body, NULL, 0);
    cJSON_free(body);
    if (st != 200) {
        snprintf(msg, msglen, "发射端拒绝了新设置（HTTP %d）", st);
        return false;
    }
    http(HTTP_METHOD_GET, "/reboot", NULL, NULL, 0);
    return true;
}

// The UID the module is using now (GET /config), on its hotspot.
static bool read_uid(uint8_t got[6]) {
    static char page[2048];
    if (http(HTTP_METHOD_GET, "/config", NULL, page, sizeof page) != 200) {
        return false;
    }
    cJSON *root = cJSON_Parse(page);
    cJSON *u = cJSON_GetObjectItem(cJSON_GetObjectItem(root, "config"), "uid");
    bool ok = cJSON_GetArraySize(u) == 6;
    for (int i = 0; ok && i < 6; i++) {
        got[i] = (uint8_t)cJSON_GetNumberValue(cJSON_GetArrayItem(u, i));
    }
    cJSON_Delete(root);
    return ok;
}

// Tells the module to start its hotspot (CRSF menu) and finds it.
static bool module_wifi(wifi_ap_record_t *ap, char *msg, int msglen) {
    char m[120];
    if (!crsf_module_command("Enable WiFi", 20000, m, sizeof m)) {
        snprintf(msg, msglen, "发射端没有开 WiFi：%s", m);
        return false;
    }
    for (int i = 0; i < 10; i++) {
        if (find_ap(TX_SSID, ap)) {
            return true;
        }
        vTaskDelay(pdMS_TO_TICKS(1500));
    }
    snprintf(msg, msglen, "找不到发射端的 WiFi（" TX_SSID "）");
    return false;
}

// After a restart the module is back once the P4 hears it on CRSF again.
static bool module_back(int timeout_ms) {
    vTaskDelay(pdMS_TO_TICKS(3000)); // it is still reported present for a moment after it went down
    for (int t = 0; t < timeout_ms; t += 250) {
        if (crsf_status().module) {
            vTaskDelay(pdMS_TO_TICKS(1500)); // let its menu come up
            return true;
        }
        vTaskDelay(pdMS_TO_TICKS(250));
    }
    return false;
}

// Writes a UID into the ELRS module and checks it after a restart (about 30 s, off the venue WiFi meanwhile).
// step() reports progress. The caller has checked the engine is off.
static bool write_tx(const int uid[6], char *msg, int msglen, void (*step)(const char *)) {
    if (car_get(car_active()).radio.kind != RADIO_ELRS) {
        snprintf(msg, msglen, "现在选的车不是用 ELRS 发射");
        return false;
    }
    step("叫发射端开 WiFi");
    wifi_ap_record_t ap;
    if (!module_wifi(&ap, msg, msglen)) {
        return false;
    }
    step("连上发射端的 WiFi，写入后重启它再核对（P4 会离线约 30 秒）");
    // 1. write and restart the module
    bool ok = lend(&ap);
    if (!ok) {
        snprintf(msg, msglen, "连不上发射端的 WiFi");
    } else if (!(ok = write_options(uid, msg, msglen))) {
        http(HTTP_METHOD_GET, "/reboot", NULL, NULL, 0); // leave WiFi mode: it sends no RC in it
    }
    // 2. once it is back, open its hotspot again and read the UID it uses now; restart it again to leave WiFi mode
    if (ok && !module_back(15000)) {
        ok = false;
        snprintf(msg, msglen, "已写入，但发射端重启后没有回应");
    }
    if (ok && !module_wifi(&ap, msg, msglen)) {
        ok = false;
    }
    if (ok) {
        ok = lend(&ap);
        uint8_t got[6];
        bool lent = ok;
        if (!ok) {
            snprintf(msg, msglen, "已写入，但重启后连不上发射端的 WiFi 核对");
        } else if (!read_uid(got)) {
            ok = false;
            snprintf(msg, msglen, "已写入，但重启后读不到发射端设置");
        } else {
            for (int i = 0; i < 6 && ok; i++) {
                ok = got[i] == uid[i];
            }
            save_tx_uid(got); // what it really uses
            if (ok) {
                snprintf(msg, msglen, "发射端 UID 已改成 %d,%d,%d,%d,%d,%d（重启后核对过）", uid[0], uid[1], uid[2],
                         uid[3], uid[4], uid[5]);
            } else {
                snprintf(msg, msglen, "重启后发射端用的 UID 是 %d,%d,%d,%d,%d,%d，不是写入的", got[0], got[1], got[2],
                         got[3], got[4], got[5]);
            }
        }
        if (lent) {
            http(HTTP_METHOD_GET, "/reboot", NULL, NULL, 0); // leave WiFi mode: it sends no RC in it
        }
    }
    give_back();
    return ok;
}

static const char *s_step_ack;
static void step_event(const char *m) { event_step(s_step_ack, false, false, m); }

static void tx_uid_cmd(const char *ack, cJSON *j) {
    int uid[6];
    cJSON *u = cJSON_GetObjectItem(j, "uid");
    if (cJSON_GetArraySize(u) != 6) {
        event(ack, false, "指令里的 UID 不对");
        return;
    }
    for (int i = 0; i < 6; i++) {
        uid[i] = (int)cJSON_GetNumberValue(cJSON_GetArrayItem(u, i));
    }
    if (control_view(esp_timer_get_time()).engine) {
        event(ack, false, "引擎还开着：先熄火");
        return;
    }
    char msg[160];
    s_step_ack = ack;
    bool ok = write_tx(uid, msg, sizeof msg, step_event);
    xEventGroupWaitBits(s_ev, MQTT_UP, pdFALSE, pdFALSE, pdMS_TO_TICKS(40000));
    event(ack, ok, msg);
}

// ---- the binding phrase, set on the screen ----

// The UID ELRS makes from a binding phrase: the first 6 bytes of MD5("-DMY_BINDING_PHRASE=\"phrase\""). Six numbers
// "a,b,c,d,e,f" are a UID as they are (server/internal/fleet: UID).
static bool phrase_uid(const char *phrase, int uid[6]) {
    if (sscanf(phrase, "%d,%d,%d,%d,%d,%d", &uid[0], &uid[1], &uid[2], &uid[3], &uid[4], &uid[5]) == 6) {
        for (int i = 0; i < 6; i++) {
            if (uid[i] < 0 || uid[i] > 255) {
                return false;
            }
        }
        return true;
    }
    if (!phrase[0]) {
        return false;
    }
    char in[128];
    snprintf(in, sizeof in, "-DMY_BINDING_PHRASE=\"%s\"", phrase);
    unsigned char md[16];
    mbedtls_md5((const unsigned char *)in, strlen(in), md);
    for (int i = 0; i < 6; i++) {
        uid[i] = md[i];
    }
    return true;
}

static portMUX_TYPE s_info_lock = portMUX_INITIALIZER_UNLOCKED;
static net_info_t s_info;
static int64_t s_info_at = -1;
// The start lights (net_go_us). GO_MAX_MS is past the server's longest countdown:
// a wrong number can't hold a car for longer.
#define GO_MAX_MS 35000
static int64_t s_go_us; // under s_info_lock: 64 bits are not one write on this CPU

int64_t net_go_us(void) {
    taskENTER_CRITICAL(&s_info_lock);
    int64_t go = s_go_us;
    taskEXIT_CRITICAL(&s_info_lock);
    return go;
}

static void local_job(const char *state, const char *msg) {
    taskENTER_CRITICAL(&s_info_lock);
    strlcpy(s_info.local_state, state, sizeof s_info.local_state);
    strlcpy(s_info.local_msg, msg, sizeof s_info.local_msg);
    taskEXIT_CRITICAL(&s_info_lock);
}
static void local_step(const char *m) { local_job("working", m); }

static void save_pending_phrase(void) {
    nvs_handle_t h;
    if (nvs_open("net", NVS_READWRITE, &h) == ESP_OK) {
        nvs_set_str(h, "phrase", s_pend_phrase);
        nvs_commit(h);
        nvs_close(h);
    }
}

static void send_phrase(const char *phrase) {
    cJSON *o = cJSON_CreateObject();
    cJSON_AddStringToObject(o, "phrase", phrase);
    char *s = cJSON_PrintUnformatted(o);
    publish("req", s);
    cJSON_free(s);
    cJSON_Delete(o);
}

// On the server: it saves the phrase for the station and runs the write (moving a linked car first). Off it: write
// the module here, and tell the server when back.
static void do_set_phrase(const char *phrase) {
    int uid[6];
    if (!phrase_uid(phrase, uid)) {
        local_job("failed", "短语不能用");
        return;
    }
    if (xEventGroupGetBits(s_ev) & MQTT_UP) {
        local_job("", "");
        send_phrase(phrase);
        ESP_LOGI(TAG, "binding phrase set on the screen: sent to the server");
        return;
    }
    if (control_view(esp_timer_get_time()).engine) {
        local_job("failed", "引擎还开着：先熄火");
        return;
    }
    ESP_LOGI(TAG, "binding phrase set on the screen, no server: writing the module here");
    char msg[160];
    bool ok = write_tx(uid, msg, sizeof msg, local_step);
    local_job(ok ? "ok" : "failed", msg);
    if (ok) {
        strlcpy(s_pend_phrase, phrase, sizeof s_pend_phrase);
        save_pending_phrase();
        taskENTER_CRITICAL(&s_info_lock);
        strlcpy(s_info.phrase, phrase, sizeof s_info.phrase);
        taskEXIT_CRITICAL(&s_info_lock);
    }
}

// rc/dev/{id}/info from the server (server/internal/fleet/info.go), on the MQTT task.
static void on_info(const char *data, int len) {
    cJSON *j = cJSON_ParseWithLength(data, len);
    if (!j) {
        return;
    }
    net_info_t in;
    taskENTER_CRITICAL(&s_info_lock);
    in = s_info;
    taskEXIT_CRITICAL(&s_info_lock);
    cJSON *st = cJSON_GetObjectItem(j, "station"), *job = cJSON_GetObjectItem(j, "job"),
          *car = cJSON_GetObjectItem(j, "car"), *race = cJSON_GetObjectItem(j, "race");
#define STR(dst, o, k) strlcpy(dst, cJSON_GetStringValue(cJSON_GetObjectItem(o, k)) ?: "", sizeof dst)
#define NUM(o, k) ((int64_t)cJSON_GetNumberValue(cJSON_GetObjectItem(o, k)))
    STR(in.station, st, "name");
    STR(in.phrase, st, "phrase");
    const char *tx = cJSON_GetStringValue(cJSON_GetObjectItem(j, "tx"));
    in.tx = tx && !strcmp(tx, "ok") ? NET_TX_OK : tx && !strcmp(tx, "old") ? NET_TX_OLD : NET_TX_UNKNOWN;
    STR(in.job_state, job, "state");
    STR(in.job_msg, job, "msg");
    in.has_car = cJSON_IsObject(car);
    STR(in.car_name, car, "name");
    in.car_no = in.has_car ? (int)NUM(car, "no") : 0;
    in.car_online = cJSON_IsTrue(cJSON_GetObjectItem(car, "online"));
    in.has_race = cJSON_IsObject(race);
    STR(in.session, race, "session");
    STR(in.race_state, race, "state");
    // The start lights: race.go_in_ms is how long after the server sent this the
    // green flag comes. Counted from now, on this clock: no wall clock needed.
    // The server says it again every second; of those the earliest wins, since
    // a message can only arrive late, never early.
    int64_t go = 0;
    if (in.has_race && !strcmp(in.race_state, "countdown")) {
        int64_t ms = NUM(race, "go_in_ms"), now = esp_timer_get_time();
        if (ms > 0) {
            go = now + (ms > GO_MAX_MS ? GO_MAX_MS : ms) * 1000;
            int64_t was = net_go_us();
            if (was > now && was < go) {
                go = was;
            }
        }
    }
    taskENTER_CRITICAL(&s_info_lock);
    s_go_us = go;
    taskEXIT_CRITICAL(&s_info_lock);
    control_hold_until(go);
    if (in.has_race) {
        in.laps = (int)NUM(race, "laps"), in.pos = (int)NUM(race, "pos"), in.of = (int)NUM(race, "of");
        in.last_ms = (int)NUM(race, "last_ms"), in.best_ms = (int)NUM(race, "best_ms");
        in.best_all_ms = (int)NUM(race, "best_all_ms");
    }
#undef STR
#undef NUM
    cJSON_Delete(j);
    taskENTER_CRITICAL(&s_info_lock);
    in.local_state[0] = 0; // the server's view takes over
    s_info = in;
    s_info_at = esp_timer_get_time();
    taskEXIT_CRITICAL(&s_info_lock);
}

static void rx_wifi_cmd(const char *ack) {
    if (control_view(esp_timer_get_time()).engine) {
        event(ack, false, "引擎还开着：先熄火");
        return;
    }
    if (!crsf_status().link) {
        event(ack, false, "没连上车：叫不了接收机开 WiFi");
        return;
    }
    event_step(ack, false, false, "叫接收机开 WiFi"); // answer at once: the server fails commands left unanswered
    char msg[120];
    bool ok = crsf_module_command("Enable Rx WiFi", 10000, msg, sizeof msg);
    event(ack, ok, ok ? "已叫接收机开 WiFi" : msg);
}

// ---- finding the server and joining ----

// Broadcasts "rc-venue?" and takes the first answer: the server's address and ports.
static bool discover(char *host, int hostsz, int *web, int *mqtt) {
    int sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (sock < 0) {
        return false;
    }
    int on = 1;
    setsockopt(sock, SOL_SOCKET, SO_BROADCAST, &on, sizeof on);
    struct timeval tv = {.tv_sec = 1};
    setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);
    uint32_t dst[2] = {0xFFFFFFFF, 0};
    esp_netif_ip_info_t info;
    if (esp_netif_get_ip_info(s_netif, &info) == ESP_OK) {
        dst[1] = info.ip.addr | ~info.netmask.addr; // the subnet's broadcast address
    }
    bool ok = false;
    for (int tries = 0; tries < 2 && !ok; tries++) {
        for (int i = 0; i < 2; i++) {
            if (!dst[i]) {
                continue;
            }
            struct sockaddr_in to = {.sin_family = AF_INET, .sin_port = htons(DISCOVER_PORT), .sin_addr.s_addr = dst[i]};
            sendto(sock, "rc-venue?", 9, 0, (struct sockaddr *)&to, sizeof to);
        }
        char buf[128];
        struct sockaddr_in from;
        socklen_t fl = sizeof from;
        int n = recvfrom(sock, buf, sizeof buf - 1, 0, (struct sockaddr *)&from, &fl);
        if (n <= 0) {
            continue;
        }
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

// "host[:port]" -> host and port (def when none)
static void split_host(const char *in, char *host, int hostsz, int *port, int def) {
    strlcpy(host, in, hostsz);
    char *c = strchr(host, ':');
    *port = def;
    if (c) {
        *c = 0;
        *port = atoi(c + 1) > 0 ? atoi(c + 1) : def;
    }
}

// One join request (or poll). Returns true once the login came.
static bool enroll(void) {
    char url[96], body[160], out[256];
    snprintf(url, sizeof url, "http://%s:%d/api/enroll", s_host, s_web_port);
    snprintf(body, sizeof body, "{\"id\":\"%s\",\"kind\":\"wheel\",\"fw\":\"%s\",\"nonce\":\"%s\"}", s_id,
             esp_app_get_description()->version, s_nonce);
    int st = http_url(HTTP_METHOD_POST, url, body, out, sizeof out);
    if (st != 200) {
        s_host[0] = 0; // find it again
        s_srv = NET_SRV_FINDING;
        return false;
    }
    cJSON *j = cJSON_Parse(out);
    const char *state = cJSON_GetStringValue(cJSON_GetObjectItem(j, "state"));
    bool done = false;
    if (state && !strcmp(state, "pending")) {
        const char *code = cJSON_GetStringValue(cJSON_GetObjectItem(j, "code"));
        strlcpy(s_code, code ? code : "", sizeof s_code);
        s_srv = NET_SRV_PENDING;
    } else if (state && !strcmp(state, "ok")) {
        const char *user = cJSON_GetStringValue(cJSON_GetObjectItem(j, "user"));
        const char *key = cJSON_GetStringValue(cJSON_GetObjectItem(j, "key"));
        int mq = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(j, "mqtt"));
        if (user && key && mq > 0) {
            snprintf(s_cfg.server, sizeof s_cfg.server, "%s:%d", s_host, mq);
            strlcpy(s_cfg.user, user, sizeof s_cfg.user);
            strlcpy(s_cfg.key, key, sizeof s_cfg.key);
            save();
            ESP_LOGI(TAG, "accepted by the server at %s", s_cfg.server);
            s_srv = NET_SRV_DOWN;
            done = true;
        }
    }
    cJSON_Delete(j);
    return done;
}

// Every 3 s while on the venue WiFi: join if there is no login, find the server again if it went away.
static void server_tick(void) {
    int64_t now = esp_timer_get_time();
    if (s_auth_refused >= 2) { // deleted on the fleet page (or a stale login): drop it and ask to join again
        ESP_LOGW(TAG, "the server refused this P4's login: asking to join again");
        mqtt_stop();
        split_host(s_cfg.server, s_host, sizeof s_host, &s_web_port, 0);
        s_web_port = WEB_PORT;
        s_cfg.user[0] = s_cfg.key[0] = 0;
        save();
        s_auth_refused = 0;
    }
    if (server_set()) {
        if (xEventGroupGetBits(s_ev) & MQTT_UP) {
            s_srv = NET_SRV_UP;
            s_mqtt_down_since = 0;
            return;
        }
        s_srv = NET_SRV_DOWN;
        if (!s_mqtt_down_since) {
            s_mqtt_down_since = now;
        }
        if (now - s_mqtt_down_since < 30000000 || now < s_next_find || s_manual[0]) {
            return;
        }
        s_next_find = now + 30000000;
        char host[40], cur[40];
        int web, mq, port;
        split_host(s_cfg.server, cur, sizeof cur, &port, 1883);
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
        if (s_manual[0]) {
            split_host(s_manual, s_host, sizeof s_host, &s_web_port, WEB_PORT);
        } else {
            int mq;
            s_srv = NET_SRV_FINDING;
            if (!discover(s_host, sizeof s_host, &s_web_port, &mq)) {
                s_host[0] = 0;
                if (++s_misses >= 3) {
                    s_srv = NET_SRV_NOT_FOUND;
                }
                return;
            }
            s_misses = 0;
            ESP_LOGI(TAG, "found the server at %s (web %d)", s_host, s_web_port);
        }
    }
    if (enroll()) {
        mqtt_start();
    } else if (s_manual[0] && !s_host[0]) {
        s_srv = NET_SRV_NOT_FOUND; // the typed address doesn't answer
    }
}

static void do_set_server(const char *host) {
    strlcpy(s_manual, host, sizeof s_manual);
    if (server_set() && host[0]) { // move the login to the new address, same broker port
        char cur[40];
        int port;
        split_host(s_cfg.server, cur, sizeof cur, &port, 1883);
        char h[40];
        int web;
        split_host(host, h, sizeof h, &web, WEB_PORT);
        snprintf(s_cfg.server, sizeof s_cfg.server, "%s:%d", h, port);
        mqtt_stop();
        mqtt_start();
    }
    save();
    s_host[0] = 0;
    s_misses = 0;
    s_next_find = 0;
    ESP_LOGI(TAG, "server address set on the screen: \"%s\"", host);
}

static void net_task(void *arg) {
    int64_t next = 0, next_srv = 0;
    for (;;) {
        net_req_t req;
        if (xQueueReceive(s_reqs, &req, 0) == pdTRUE) {
            if (req.kind == REQ_SCAN) {
                do_scan();
            } else if (req.kind == REQ_PHRASE) {
                do_set_phrase(req.pass);
            } else if (req.kind == REQ_SERVER) {
                do_set_server(req.pass);
                next_srv = 0;
            } else {
                do_join(&req);
            }
        }
        char *s;
        if (xQueueReceive(s_cmds, &s, pdMS_TO_TICKS(200)) == pdTRUE) {
            cJSON *j = cJSON_Parse(s);
            free(s);
            const char *ack = cJSON_GetStringValue(cJSON_GetObjectItem(j, "id"));
            const char *cmd = cJSON_GetStringValue(cJSON_GetObjectItem(j, "cmd"));
            if (ack && cmd) {
                ESP_LOGI(TAG, "cmd %s %s", ack, cmd);
                if (!strcmp(cmd, "reboot")) {
                    event(ack, true, "重启中");
                    vTaskDelay(pdMS_TO_TICKS(500));
                    esp_restart();
                } else if (!strcmp(cmd, "tx_uid")) {
                    tx_uid_cmd(ack, j);
                } else if (!strcmp(cmd, "rx_wifi")) {
                    rx_wifi_cmd(ack);
                } else if (!strcmp(cmd, "ota")) {
                    char host[40];
                    int port;
                    split_host(s_cfg.server, host, sizeof host, &port, 1883);
                    ota_run(ack, host, j, event_step); // reboots if it worked
                } else if (!strcmp(cmd, "set") && cJSON_GetObjectItem(j, "car")) {
                    int n = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(j, "car"));
                    if (n < 1 || n > CAR_COUNT) {
                        event(ack, false, "没有这台车");
                    } else if (control_view(esp_timer_get_time()).engine) {
                        event(ack, false, "引擎还开着：先熄火再换车");
                    } else {
                        car_select(n - 1);
                        char m[48];
                        snprintf(m, sizeof m, "已选车 %d", n);
                        event(ack, true, m);
                    }
                } else {
                    event(ack, false, "不认识的指令");
                }
            }
            cJSON_Delete(j);
        }
        if (esp_timer_get_time() >= next) {
            next = esp_timer_get_time() + 1000000;
            state();
        }
        if (esp_timer_get_time() >= next_srv) {
            next_srv = esp_timer_get_time() + 3000000;
            if ((xEventGroupGetBits(s_ev) & GOT_IP) && !s_lent && !s_hold) {
                server_tick();
            } else if (!server_set()) {
                s_srv = NET_SRV_WAIT_WIFI;
            }
        }
    }
}

// ---- start and console ----

void net_start(void) {
    uint8_t mac[6];
    esp_efuse_mac_get_default(mac);
    snprintf(s_id, sizeof s_id, "%02x%02x%02x%02x%02x%02x", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    s_ev = xEventGroupCreate();
    s_cmds = xQueueCreate(4, sizeof(char *));
    s_reqs = xQueueCreate(2, sizeof(net_req_t));
    load();
    if (diag_crash(s_crash, sizeof s_crash)) {
        ESP_LOGW(TAG, "the run before this one crashed: %s", s_crash);
        diag_crash_reported();
    }
    uint8_t r[16];
    esp_fill_random(r, sizeof r);
    for (int i = 0; i < 16; i++) {
        snprintf(s_nonce + 2 * i, 3, "%02x", r[i]);
    }
    xTaskCreatePinnedToCore(net_task, "net", 6144, NULL, 2, NULL, 0);
    if (!s_cfg.ssid[0]) {
        ESP_LOGI(TAG, "no WiFi set: pick one on the screen, or use the server's /provision page (id %s)", s_id);
        return;
    }
    // esp_hosted needs internal DMA memory for every WiFi packet; the dashboard takes a lot of it
    ESP_LOGI(TAG, "internal DMA heap before WiFi: %u free, largest %u",
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA),
             (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA));
    s_wifi_ok = wifi_start();
    ESP_LOGI(TAG, "internal DMA heap after WiFi: %u free",
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA));
    if (!s_wifi_ok) {
        return;
    }
    mqtt_start();
    ESP_LOGI(TAG, "venue WiFi \"%s\", server %s, id %s", s_cfg.ssid, s_cfg.server[0] ? s_cfg.server : "-", s_id);
}

// ---- the screen's side ----

net_status_t net_status(void) {
    net_status_t st = {.wifi = s_wifi_tried && !s_wifi_ok ? NET_WIFI_NO_C6 : s_wifi, .reason = s_reason};
    strlcpy(st.ssid, s_cfg.ssid, sizeof st.ssid);
    EventBits_t b = s_ev ? xEventGroupGetBits(s_ev) : 0;
    esp_netif_ip_info_t info;
    if (s_netif && (b & GOT_IP) && esp_netif_get_ip_info(s_netif, &info) == ESP_OK) {
        snprintf(st.ip, sizeof st.ip, IPSTR, IP2STR(&info.ip));
    }
    st.server_set = server_set();
    st.mqtt_up = b & MQTT_UP;
    st.srv = s_srv;
    strlcpy(st.code, s_code, sizeof st.code);
    if (server_set()) {
        int port;
        split_host(s_cfg.server, st.host, sizeof st.host, &port, 0);
    } else {
        strlcpy(st.host, s_host[0] ? s_host : s_manual, sizeof st.host);
    }
    return st;
}

void net_scan(void) {
    if (s_scanning || !s_reqs) {
        return;
    }
    s_scanning = true;
    net_req_t r = {.kind = REQ_SCAN};
    if (xQueueSend(s_reqs, &r, 0) != pdTRUE) {
        s_scanning = false;
    }
}

int net_scan_get(net_ap_t *out, int max, bool *busy) {
    *busy = s_scanning;
    taskENTER_CRITICAL(&s_scan_lock);
    int n = s_ap_count < max ? s_ap_count : max;
    memcpy(out, s_aps, sizeof(net_ap_t) * n);
    taskEXIT_CRITICAL(&s_scan_lock);
    return n;
}

void net_join(const char *ssid, const char *pass) {
    if (!s_reqs) {
        return;
    }
    net_req_t r = {.kind = REQ_JOIN};
    strlcpy(r.ssid, ssid, sizeof r.ssid);
    strlcpy(r.pass, pass ? pass : "", sizeof r.pass);
    s_wifi = NET_WIFI_CONNECTING;
    xQueueSend(s_reqs, &r, 0);
}

void net_set_phrase(const char *phrase) {
    if (!s_reqs) {
        return;
    }
    net_req_t r = {.kind = REQ_PHRASE};
    strlcpy(r.pass, phrase ? phrase : "", sizeof r.pass);
    local_job("working", "发送中");
    xQueueSend(s_reqs, &r, 0);
}

net_info_t net_info(void) {
    net_info_t in;
    taskENTER_CRITICAL(&s_info_lock);
    in = s_info;
    int64_t at = s_info_at;
    taskEXIT_CRITICAL(&s_info_lock);
    in.valid = at > 0 && esp_timer_get_time() - at < 30000000 && s_ev && (xEventGroupGetBits(s_ev) & MQTT_UP);
    return in;
}

void net_set_server(const char *host) {
    if (!s_reqs) {
        return;
    }
    net_req_t r = {.kind = REQ_SERVER};
    strlcpy(r.pass, host ? host : "", sizeof r.pass);
    xQueueSend(s_reqs, &r, 0);
}

static void print_status(void) {
    EventBits_t b = s_ev ? xEventGroupGetBits(s_ev) : 0;
    char wifi[24];
    snprintf(wifi, sizeof wifi, "%s", !s_cfg.ssid[0] ? "unset" : (s_wifi_tried && !s_wifi_ok) ? "c6-failed"
                                       : (b & GOT_IP) ? "up" : "down");
    if (!(b & GOT_IP) && s_wifi == NET_WIFI_FAILED) {
        snprintf(wifi, sizeof wifi, "down(reason-%d)", s_reason);
    }
    const char *mqtt = !server_set() ? "unset" : (b & MQTT_UP) ? "up" : "down";
    char ip[16] = "-";
    esp_netif_ip_info_t info;
    if (s_netif && (b & GOT_IP) && esp_netif_get_ip_info(s_netif, &info) == ESP_OK) {
        snprintf(ip, sizeof ip, IPSTR, IP2STR(&info.ip));
    }
    static const char *const srv[] = {"wait-wifi", "finding", "not-found", "pending", "down", "up"};
    printf("net ssid \"%s\" wifi %s ip %s server %s user %s mqtt %s join %s%s%s\n", s_cfg.ssid, wifi, ip,
           s_cfg.server[0] ? s_cfg.server : "-", s_cfg.user[0] ? s_cfg.user : "-", mqtt, srv[s_srv],
           s_srv == NET_SRV_PENDING ? " code " : "", s_srv == NET_SRV_PENDING ? s_code : "");
}

bool net_console_line(const char *line) {
    if (!strncmp(line, "elrs ", 5) && line[5]) { // bench: run an ELRS module menu command, e.g. "elrs Enable Rx WiFi"
        char msg[120];
        bool ok = crsf_module_command(line + 5, 20000, msg, sizeof msg);
        printf("elrs %s: %s\n", ok ? "ok" : "failed", msg);
        return true;
    }
    if (!strcmp(line, "id")) {
        printf("id %s wheel %s\n", s_id, esp_app_get_description()->version);
        return true;
    }
    if (!strcmp(line, "ota")) {
        ota_print();
        return true;
    }
    if (!strncmp(line, "crash", 5)) { // bench: "crash" shows the last one, "crash abort" / "crash fault" make one
        if (line[5] == ' ') {
            diag_crash_now(line + 6);
        }
        printf("crash %s | wifi_drops %lu reason %d mqtt_drops %lu dma_min %u\n", s_crash[0] ? s_crash : "-",
               (unsigned long)s_wifi_drops, s_reason, (unsigned long)s_mqtt_drops,
               (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA));
        return true;
    }
    if (strncmp(line, "net", 3) || (line[3] && line[3] != ' ')) {
        return false;
    }
    const char *sub = line[3] ? line + 4 : "";
    const char *rest = strchr(sub, ' ');
    rest = rest ? rest + 1 : "";
    size_t sublen = strcspn(sub, " ");
#define IS(w) (sublen == strlen(w) && !strncmp(sub, w, sublen))
    if (!sublen) {
        print_status();
    } else if (IS("info")) { // what the server last said about this station (no phrase: it may be on a shared log)
        net_info_t in = net_info();
        printf("info valid %d station \"%s\" tx %d job %s car \"%s\" no %d online %d race %d laps %d pos %d/%d last %d best %d"
               " local %s \"%s\"\n", in.valid, in.station, in.tx, in.job_state[0] ? in.job_state : "-", in.car_name, in.car_no,
               in.car_online, in.has_race, in.laps, in.pos, in.of, in.last_ms, in.best_ms,
               in.local_state[0] ? in.local_state : "-", in.local_msg);
        crsf_status_t cs = crsf_status();
        printf("battery %d %.1fV %d%%\n", cs.batt, cs.vbat, cs.bat_pct);
    } else if (IS("timing")) { // bench: CRSF frame timing since the last "net timing"
        int gap;
        uint32_t late;
        crsf_timing(&gap, &late, true);
        printf("timing frames %lu gap_max_us %d late %lu\n", (unsigned long)crsf_status().frames, gap, (unsigned long)late);
    } else if (IS("ssid")) {
        strlcpy(s_cfg.ssid, rest, sizeof s_cfg.ssid), printf("ok\n");
    } else if (IS("pass")) {
        strlcpy(s_cfg.pass, rest, sizeof s_cfg.pass), printf("ok\n");
    } else if (IS("server")) {
        strlcpy(s_cfg.server, rest, sizeof s_cfg.server);
        if (s_cfg.server[0] && !strchr(s_cfg.server, ':')) {
            strlcat(s_cfg.server, ":1883", sizeof s_cfg.server);
        }
        printf("ok\n");
    } else if (IS("user")) {
        strlcpy(s_cfg.user, rest, sizeof s_cfg.user), printf("ok\n");
    } else if (IS("key")) {
        strlcpy(s_cfg.key, rest, sizeof s_cfg.key), printf("ok\n");
    } else if (IS("save") || IS("clear")) {
        if (IS("clear")) {
            memset(&s_cfg, 0, sizeof s_cfg);
            s_manual[0] = 0;
        }
        save();
        printf("ok saved, restarting to connect\n");
        vTaskDelay(pdMS_TO_TICKS(300));
        esp_restart();
    } else {
        printf("net | net ssid <name> | net pass <password> | net server <host[:port]> | net user <id> | "
               "net key <password> | net save | net clear\n");
    }
#undef IS
    return true;
}
