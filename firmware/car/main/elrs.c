// The ELRS receiver's web interface, over its own WiFi hotspot. Written against ELRS 3.x (tested on 3.6.2, a
// BETAFPV Lite RX): GET /config returns {options, config}; POST /config replaces the whole RX config, so every
// field is copied from what GET returned; GET /reboot restarts it. The radio is borrowed from net.c and given
// back afterwards.
#include <stdio.h>
#include <string.h>
#include "cJSON.h"
#include "esp_http_client.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "elrs.h"
#include "net.h"

#define RX_SSID "ExpressLRS RX"
#define RX_PASS "expresslrs"
#define RX_HOST "http://10.0.0.1"
#define RX_MIN_RSSI -70  // ours sits centimetres away (about -43 dBm); a weaker one is another car's

// rx_config_pwm_t: failsafe:10 | inputChannel:4 | inverted:1 | mode:4 | ...; mode 9 = somSerial.
// A pin's "features" bit 0 = it is U0TXD, bit 1 = U0RXD.
#define PWM_MODE_SHIFT 15
#define PWM_MODE_MASK (0xFu << PWM_MODE_SHIFT)
#define SOM_SERIAL 9u
#define PROTO_CRSF 0

static SemaphoreHandle_t s_lock;

static void lock(void)
{
    if (!s_lock)
        s_lock = xSemaphoreCreateMutex();
    xSemaphoreTake(s_lock, portMAX_DELAY);
}

static void unlock(void) { xSemaphoreGive(s_lock); }

static void print_ap(const wifi_ap_record_t *a)
{
    printf("  %-24s %02x:%02x:%02x:%02x:%02x:%02x  ch %2u  %4d dBm\n", (const char *)a->ssid, a->bssid[0],
           a->bssid[1], a->bssid[2], a->bssid[3], a->bssid[4], a->bssid[5], a->primary, a->rssi);
}

bool elrs_find(wifi_ap_record_t *best, bool print_all)
{
    best->rssi = -128;
    if (net_wifi_up() != ESP_OK)
        return false;
    wifi_scan_config_t sc = {.show_hidden = false};
    esp_err_t err = esp_wifi_scan_start(&sc, true);
    if (err != ESP_OK) {  // e.g. while the venue WiFi is still connecting
        if (print_all)
            printf("elrs: scan failed (%s)\n", esp_err_to_name(err));
        return false;
    }
    uint16_t n = 30;
    static wifi_ap_record_t ap[30];
    esp_wifi_scan_get_ap_records(&n, ap);
    for (int i = 0; i < n; i++) {
        if (print_all)
            print_ap(&ap[i]);
        if (!strcmp((char *)ap[i].ssid, RX_SSID) && ap[i].rssi > best->rssi)
            *best = ap[i];
    }
    if (print_all)
        printf("elrs: %u APs\n", n);
    return best->rssi >= RX_MIN_RSSI;
}

static bool join(const wifi_ap_record_t *ap)
{
    net_lend_wifi(true);
    wifi_config_t wc = {0};
    strcpy((char *)wc.sta.ssid, RX_SSID);
    strcpy((char *)wc.sta.password, RX_PASS);
    memcpy(wc.sta.bssid, ap->bssid, 6);  // every receiver's hotspot has the same name: lock to this one
    wc.sta.bssid_set = true;
    wc.sta.channel = ap->primary;
    wc.sta.threshold.authmode = WIFI_AUTH_WPA2_PSK;
    esp_wifi_set_config(WIFI_IF_STA, &wc);
    printf("elrs: joining %02x:%02x:%02x:%02x:%02x:%02x (%d dBm)\n", ap->bssid[0], ap->bssid[1], ap->bssid[2],
           ap->bssid[3], ap->bssid[4], ap->bssid[5], ap->rssi);
    // the receiver sometimes refuses the first try (reason 5, too many stations: it still counts an old one)
    for (int tries = 0; tries < 3; tries++) {
        esp_wifi_connect();
        if (net_wait_ip(15000)) {
            printf("elrs: joined\n");
            return true;
        }
        printf("elrs: could not join (reason %d)%s\n", net_last_reason(), tries < 2 ? ", trying again" : "");
        esp_wifi_disconnect();
        vTaskDelay(pdMS_TO_TICKS(3000));
    }
    return false;
}

// One HTTP request. The body goes to `out` (NUL-terminated, cut at outsz) or, if out is NULL, to the console.
// Returns the HTTP status, or -1 when the request didn't get through.
static int http(esp_http_client_method_t method, const char *path, const char *body, char *out, int outsz)
{
    char url[96];
    snprintf(url, sizeof url, RX_HOST "%s", path);
    esp_http_client_config_t hc = {.url = url, .method = method, .timeout_ms = 5000};
    esp_http_client_handle_t c = esp_http_client_init(&hc);
    int blen = body ? strlen(body) : 0;
    if (body)
        esp_http_client_set_header(c, "Content-Type", "application/json");
    if (esp_http_client_open(c, blen) != ESP_OK) {
        printf("elrs: %s failed to connect\n", path);
        esp_http_client_cleanup(c);
        return -1;
    }
    if (blen && esp_http_client_write(c, body, blen) != blen) {
        printf("elrs: %s: write failed\n", path);
        esp_http_client_cleanup(c);
        return -1;
    }
    esp_http_client_fetch_headers(c);
    int status = esp_http_client_get_status_code(c);
    static char buf[513];
    int n, total = 0;
    while ((n = esp_http_client_read(c, buf, sizeof buf - 1)) > 0) {
        if (out) {
            int k = outsz - 1 - total;
            if (k > n)
                k = n;
            if (k > 0)
                memcpy(out + total, buf, k);
        } else {
            buf[n] = 0;
            fputs(buf, stdout);
        }
        total += n;
    }
    if (out)
        out[total < outsz ? total : outsz - 1] = 0;
    else
        printf("\n");
    printf("elrs: %s %s -> HTTP %d, %d bytes\n", method == HTTP_METHOD_POST ? "POST" : "GET", path, status, total);
    esp_http_client_close(c);
    esp_http_client_cleanup(c);
    return status;
}

// GET /config, parsed. NULL if it isn't ELRS 3.x's shape.
static cJSON *get_config(cJSON **cfg)
{
    static char page[2048];
    if (http(HTTP_METHOD_GET, "/config", NULL, page, sizeof page) != 200)
        return NULL;
    cJSON *root = cJSON_Parse(page);
    *cfg = cJSON_GetObjectItem(root, "config");
    // "pwm" only on receivers with PWM outputs; one with a dedicated UART (an EP2-type) has none
    if (!cJSON_IsArray(cJSON_GetObjectItem(*cfg, "uid"))) {
        cJSON_Delete(root);
        return NULL;
    }
    return root;
}

static bool read_uid(cJSON *cfg, uint8_t uid[6])
{
    cJSON *u = cJSON_GetObjectItem(cfg, "uid");
    if (cJSON_GetArraySize(u) != 6)
        return false;
    for (int i = 0; i < 6; i++)
        uid[i] = (uint8_t)cJSON_GetNumberValue(cJSON_GetArrayItem(u, i));
    return true;
}

// The POST body: everything as it is, both UART pins as serial, protocol CRSF, and the new UID if given.
static cJSON *new_config(cJSON *cfg, const int *uid, bool *change)
{
    cJSON *post = cJSON_CreateObject();
    cJSON_AddNumberToObject(post, "serial-protocol", PROTO_CRSF);
    cJSON_AddNumberToObject(post, "sbus-failsafe", cJSON_GetNumberValue(cJSON_GetObjectItem(cfg, "sbus-failsafe")));
    cJSON_AddNumberToObject(post, "modelid", cJSON_GetNumberValue(cJSON_GetObjectItem(cfg, "modelid")));
    cJSON_AddBoolToObject(post, "force-tlm", cJSON_IsTrue(cJSON_GetObjectItem(cfg, "force-tlm")));
    cJSON_AddNumberToObject(post, "vbind", cJSON_GetNumberValue(cJSON_GetObjectItem(cfg, "vbind")));
    *change = cJSON_GetNumberValue(cJSON_GetObjectItem(cfg, "serial-protocol")) != PROTO_CRSF;
    uint8_t now[6];
    bool have = read_uid(cfg, now);
    if (uid) {
        cJSON_AddItemToObject(post, "uid", cJSON_CreateIntArray(uid, 6));
        for (int i = 0; i < 6; i++)
            *change |= !have || now[i] != uid[i];
    } else
        cJSON_AddItemToObject(post, "uid", cJSON_Duplicate(cJSON_GetObjectItem(cfg, "uid"), true));
    if (!cJSON_IsArray(cJSON_GetObjectItem(cfg, "pwm")))
        return post;  // a dedicated UART: nothing to switch
    cJSON *out = cJSON_AddArrayToObject(post, "pwm");
    bool tx = false, rx = false;
    cJSON *ch;
    int i = 0;
    cJSON_ArrayForEach(ch, cJSON_GetObjectItem(cfg, "pwm"))
    {
        uint32_t raw = (uint32_t)cJSON_GetNumberValue(cJSON_GetObjectItem(ch, "config"));
        int feat = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(ch, "features"));
        uint32_t v = raw;
        if (feat & 3) {
            v = (raw & ~PWM_MODE_MASK) | (SOM_SERIAL << PWM_MODE_SHIFT);
            tx |= (feat & 1) != 0;
            rx |= (feat & 2) != 0;
        }
        printf("  output %d (GPIO%d): mode %lu -> %lu\n", ++i, (int)cJSON_GetNumberValue(cJSON_GetObjectItem(ch, "pin")),
               (unsigned long)((raw & PWM_MODE_MASK) >> PWM_MODE_SHIFT),
               (unsigned long)((v & PWM_MODE_MASK) >> PWM_MODE_SHIFT));
        *change |= v != raw;
        cJSON_AddItemToArray(out, cJSON_CreateNumber(v));
    }
    if (!tx || !rx)  // a receiver with a dedicated UART (an EP2) has no PWM outputs to switch
        printf("elrs: no %s pin among the outputs; leaving the pins as they are\n", !tx ? "U0TXD" : "U0RXD");
    return post;
}

// A receiver with a home network saved ("wifi-ssid" in its options) joins that network in WiFi mode instead of
// opening its own hotspot, so the car could not find it next time: drop it (the options apply after the restart).
static void clear_home_wifi(cJSON *root)
{
    cJSON *opts = cJSON_GetObjectItem(root, "options");
    const char *ssid = cJSON_GetStringValue(cJSON_GetObjectItem(opts, "wifi-ssid"));
    if (!ssid || !ssid[0] || !cJSON_GetObjectItem(opts, "flash-discriminator"))
        return;
    cJSON *o = cJSON_Duplicate(opts, true);
    cJSON_DeleteItemFromObject(o, "wifi-ssid");
    cJSON_DeleteItemFromObject(o, "wifi-password");
    cJSON_DeleteItemFromObject(o, "customised");
    cJSON_AddBoolToObject(o, "customised", true);
    char *body = cJSON_PrintUnformatted(o);
    cJSON_Delete(o);
    int st = http(HTTP_METHOD_POST, "/options.json", body, NULL, 0);
    cJSON_free(body);
    printf("elrs: the receiver had a home WiFi saved: removed it (HTTP %d)\n", st);
}

bool elrs_configure(const wifi_ap_record_t *ap, const int *uid, char *msg, int msglen, bool *no_join)
{
    lock();
    if (no_join)
        *no_join = false;
    bool ok = false, change = false;
    cJSON *cfg, *root, *post = NULL;
    uint8_t got[6];
    if (!join(ap)) {
        if (no_join)
            *no_join = true;
        snprintf(msg, msglen, "连不上接收机的 WiFi（reason %d）", net_last_reason());
        goto out;
    }
    if (!(root = get_config(&cfg))) {
        snprintf(msg, msglen, "读不到接收机设置（不是 ELRS 3.x？）");
        goto out;
    }
    clear_home_wifi(root);
    post = new_config(cfg, uid, &change);
    if (!change) {
        ok = read_uid(cfg, got);
        cJSON_Delete(root);
        if (ok)
            net_set_rx_uid(got);
        printf("elrs: nothing to change\n");
        snprintf(msg, msglen, "接收机已经是这个 UID，输出也已经是 CRSF，不用改；接收机重启中");
        // still reboot it: a receiver in WiFi mode takes no RC until it restarts
        http(HTTP_METHOD_GET, "/reboot", NULL, NULL, 0);
        net_rx_rebooted();
        goto out;
    }
    cJSON_Delete(root);
    char *body = cJSON_PrintUnformatted(post);
    printf("elrs: POST /config %s\n", body);
    int st = http(HTTP_METHOD_POST, "/config", body, NULL, 0);
    cJSON_free(body);
    if (st != 200) {
        snprintf(msg, msglen, "接收机拒绝了新设置（HTTP %d）", st);
        goto out;
    }
    if (!(root = get_config(&cfg))) {
        snprintf(msg, msglen, "写入后读不回接收机设置");
        goto out;
    }
    ok = read_uid(cfg, got);
    cJSON_Delete(root);
    for (int i = 0; ok && uid && i < 6; i++)
        ok = got[i] == uid[i];
    if (!ok) {
        snprintf(msg, msglen, "读回的 UID 和写入的不一样");
        goto out;
    }
    net_set_rx_uid(got);
    snprintf(msg, msglen, "已写入接收机 UID %u,%u,%u,%u,%u,%u，接收机重启中", got[0], got[1], got[2], got[3], got[4],
             got[5]);
    printf("elrs: rebooting the receiver\n");
    http(HTTP_METHOD_GET, "/reboot", NULL, NULL, 0);
    net_rx_rebooted();
out:
    cJSON_Delete(post);
    esp_wifi_disconnect();
    net_lend_wifi(false);
    unlock();
    return ok;
}

static bool parse_uid(const char *s, int uid[6])
{
    if (!s || sscanf(s, "%d,%d,%d,%d,%d,%d", &uid[0], &uid[1], &uid[2], &uid[3], &uid[4], &uid[5]) != 6)
        return false;
    for (int i = 0; i < 6; i++)
        if (uid[i] < 0 || uid[i] > 255)
            return false;
    return true;
}

void elrs_cmd(const char *sub, const char *arg)
{
    const char *usage = "elrs scan | elrs get [/path] | elrs crsf | elrs uid <a,b,c,d,e,f>\n";
    wifi_ap_record_t ap;
    int uid[6];
    if (!sub || (strcmp(sub, "scan") && strcmp(sub, "get") && strcmp(sub, "crsf") && strcmp(sub, "uid"))) {
        printf("%s", usage);
        return;
    }
    if (!strcmp(sub, "scan")) {
        elrs_find(&ap, true);
        return;
    }
    if (!strcmp(sub, "uid") && !parse_uid(arg, uid)) {
        printf("elrs uid: want 6 numbers 0-255, e.g. elrs uid 160,104,198,254,63,64\n");
        return;
    }
    if (!elrs_find(&ap, false)) {
        printf("elrs: no \"%s\" in range (is the receiver in WiFi mode?)\n", RX_SSID);
        return;
    }
    if (!strcmp(sub, "get")) {
        lock();
        if (join(&ap))
            http(HTTP_METHOD_GET, arg && arg[0] == '/' ? arg : "/config", NULL, NULL, 0);
        esp_wifi_disconnect();
        net_lend_wifi(false);
        unlock();
        return;
    }
    char msg[128];
    bool ok = elrs_configure(&ap, !strcmp(sub, "uid") ? uid : NULL, msg, sizeof msg, NULL);
    printf("elrs: %s: %s\n", ok ? "ok" : "failed", msg);
}
