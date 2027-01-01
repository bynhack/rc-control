#include "ota.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "control.h"
#include "esp_app_desc.h"
#include "esp_heap_caps.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "mbedtls/sha256.h"
#include "miniz.h"
#include "net.h"
#include "sdkconfig.h"

static const char *TAG = "ota";

// The ELRS module's pins (crsf.c). With the wrong ones the P4 still boots and reaches the server, so it would
// never roll back, but it could not drive a car: the two are different boards to the updater.
#if CONFIG_WHEEL_ELRS_PINS_2_3
#define HW "p4-io2"
#else
#define HW "p4-io28"
#endif

// Every image carries this tag, the cars' too; the server reads it from an uploaded file, and the P4 takes only an
// image that has its own. Keep "RCCAR-HW:" out of every other string: the tag must be its only occurrence.
static const char s_tag[] __attribute__((used)) = "RCCAR-HW:" HW;
#define TAG_PREFIX_LEN 9

const char *ota_hw(void) { return s_tag + TAG_PREFIX_LEN; }

// esp_app_get_elf_sha256() gives only CONFIG_APP_RETRIEVE_LEN_ELF_SHA (9) digits: read the image's own copy.
void ota_build(char out[17]) {
    const uint8_t *h = esp_app_get_description()->app_elf_sha256;
    for (int i = 0; i < 8; i++) {
        snprintf(out + 2 * i, 3, "%02x", h[i]);
    }
}

// Over CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL, so the buffers go to PSRAM: internal RAM is short (net.c).
#define CHUNK 8192
#define PIECE 4096

#define DMA_RAM (MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA)

static bool engine_on(void) { return control_view(esp_timer_get_time()).engine; }

static bool has_tag(const uint8_t *p, int n) {
    for (int i = 0; i + (int)sizeof s_tag <= n; i++) {
        if (p[i] == s_tag[0] && !memcmp(p + i, s_tag, sizeof s_tag)) { // with its NUL: "p4-io2" isn't "p4-io28"
            return true;
        }
    }
    return false;
}

// The image on its way into the slot.
typedef struct {
    esp_ota_handle_t h;
    mbedtls_sha256_context sha;
    int size, total;
    bool tagged;
    uint8_t tail[sizeof s_tag - 1]; // the last bytes so far: the tag may straddle two pieces
    int ntail;
    int step; // tenths reported
    const char *ack;
    ota_report_t report;
    int64_t write_us;
} image_t;

// Takes the next n bytes of the image. Returns NULL, else why it stops here.
static const char *put(image_t *im, const uint8_t *p, int n) {
    if (n > im->size - im->total) {
        return "文件比说好的大";
    }
    if (engine_on()) { // someone wants to drive: that comes first, and the reboot must not cut them off
        return "升级中引擎开了：已取消";
    }
    int64_t t = esp_timer_get_time();
    mbedtls_sha256_update(&im->sha, p, n);
    // The chip stands still while flash is written, and packets pile up in the C6; esp_hosted then asks for one
    // buffer that holds the whole pile. Small pieces with a pause let it keep up.
    for (int at = 0; at < n; at += PIECE) {
        if (esp_ota_write(im->h, p + at, n - at < PIECE ? n - at : PIECE) != ESP_OK) {
            return "写入失败";
        }
        vTaskDelay(1);
    }
    im->write_us += esp_timer_get_time() - t;
    im->total += n;

    const int keep = sizeof im->tail;
    uint8_t seam[2 * sizeof im->tail];
    int head = n < keep ? n : keep, ns = im->ntail + head;
    memcpy(seam, im->tail, im->ntail);
    memcpy(seam + im->ntail, p, head);
    im->tagged = im->tagged || has_tag(seam, ns) || has_tag(p, n);
    if (n >= keep) {
        memcpy(im->tail, p + n - keep, keep);
        im->ntail = keep;
    } else {
        im->ntail = ns < keep ? ns : keep;
        memcpy(im->tail, seam + ns - im->ntail, im->ntail);
    }

    int now = (int)((int64_t)im->total * 10 / im->size);
    if (now > im->step && now < 10) {
        im->step = now;
        char msg[32];
        snprintf(msg, sizeof msg, "下载 %d%%", now * 10);
        im->report(im->ack, true, false, msg);
    }
    return NULL;
}

// Unpacks a zlib stream as it arrives, with the chip's ROM inflate.
typedef struct {
    tinfl_decompressor d;
    uint8_t dict[TINFL_LZ_DICT_SIZE]; // the output, and the window it refers back to
    size_t at;
    bool done;
} unpack_t;

static const char *unpack(unpack_t *z, image_t *im, const uint8_t *p, size_t n) {
    while (!z->done) {
        size_t in = n, out = sizeof z->dict - z->at;
        tinfl_status st = tinfl_decompress(&z->d, p, &in, z->dict, z->dict + z->at, &out,
                                           TINFL_FLAG_PARSE_ZLIB_HEADER | TINFL_FLAG_HAS_MORE_INPUT);
        p += in;
        n -= in;
        if (out) {
            const char *why = put(im, z->dict + z->at, out);
            if (why) {
                return why;
            }
            z->at = (z->at + out) % sizeof z->dict;
        }
        if (st < 0) {
            return "压缩文件坏了";
        }
        z->done = st == TINFL_STATUS_DONE;
        if (st == TINFL_STATUS_NEEDS_MORE_INPUT) {
            return NULL;
        }
    }
    return n ? "压缩文件坏了" : NULL; // something after its end
}

// Downloads url, a zlib stream, into part, unpacking it on the way. size and want are the image's own, unpacked.
// Returns NULL when the image is there and checked, else why not.
static const char *fetch(const char *url, const esp_partition_t *part, int size, const char *want,
                         const char *ack, ota_report_t report) {
    const char *why = "下载失败";
    uint8_t *buf = malloc(CHUNK);
    unpack_t *z = malloc(sizeof *z);
    esp_http_client_config_t hc = {.url = url, .timeout_ms = 10000, .buffer_size = CHUNK};
    esp_http_client_handle_t c = esp_http_client_init(&hc);
    image_t im = {.size = size, .ack = ack, .report = report};
    bool begun = false;
    int got = 0;
    mbedtls_sha256_init(&im.sha);
    mbedtls_sha256_starts(&im.sha, 0);
    if (!buf || !z || !c) {
        why = "内存不够";
        goto out;
    }
    tinfl_init(&z->d);
    z->at = 0;
    z->done = false;
    // Erase the whole slot before asking for the file (about 12 s): erasing between writes is several times slower,
    // and packets pile up meanwhile.
    int64_t t0 = esp_timer_get_time();
    if (esp_ota_begin(part, size, &im.h) != ESP_OK) {
        why = "写不了备用分区";
        goto out;
    }
    begun = true;
    int64_t t1 = esp_timer_get_time();
    ESP_LOGI(TAG, "%s erased: internal DMA heap %u free, at worst %u", part->label,
             (unsigned)heap_caps_get_free_size(DMA_RAM), (unsigned)heap_caps_get_minimum_free_size(DMA_RAM));
    if (esp_http_client_open(c, 0) != ESP_OK) {
        goto out;
    }
    esp_http_client_fetch_headers(c);
    if (esp_http_client_get_status_code(c) != 200) {
        why = "服务器上没有这个固件";
        goto out;
    }
    for (;;) {
        int n = esp_http_client_read(c, (char *)buf, CHUNK);
        if (n < 0 || (n == 0 && !esp_http_client_is_complete_data_received(c))) {
            goto out;
        }
        if (n == 0) {
            break;
        }
        got += n;
        const char *bad = unpack(z, &im, buf, n);
        if (bad) {
            why = bad;
            goto out;
        }
    }
    ESP_LOGI(TAG, "%s: erased in %d ms, %d bytes fetched and written in %d ms (%d ms of it writing)", part->label,
             (int)((t1 - t0) / 1000), got, (int)((esp_timer_get_time() - t1) / 1000), (int)(im.write_us / 1000));
    uint8_t dig[32];
    char hex[65];
    mbedtls_sha256_finish(&im.sha, dig);
    for (int i = 0; i < 32; i++) {
        snprintf(hex + 2 * i, 3, "%02x", dig[i]);
    }
    if (im.total != size || strcasecmp(hex, want)) {
        why = "校验不对：文件在传输中坏了";
        goto out;
    }
    if (!im.tagged) {
        why = "固件不是给这块板的";
        goto out;
    }
    begun = false; // esp_ota_end frees the handle either way
    if (esp_ota_end(im.h) != ESP_OK) { // the image's own header, segments and checksum
        why = "固件文件无效";
        goto out;
    }
    if (engine_on()) {
        why = "升级中引擎开了：已取消";
        goto out;
    }
    if (esp_ota_set_boot_partition(part) != ESP_OK) {
        why = "切换分区失败";
        goto out;
    }
    why = NULL;
out:
    if (begun) {
        esp_ota_abort(im.h);
    }
    mbedtls_sha256_free(&im.sha);
    if (c) {
        esp_http_client_close(c);
        esp_http_client_cleanup(c);
    }
    free(z);
    free(buf);
    if (why) {
        ESP_LOGW(TAG, "%s: %s (%d of %d bytes)", url, why, im.total, size);
    }
    return why;
}

void ota_run(const char *ack, const char *host, cJSON *cmd, ota_report_t report) {
    const char *path = cJSON_GetStringValue(cJSON_GetObjectItem(cmd, "path"));
    const char *want = cJSON_GetStringValue(cJSON_GetObjectItem(cmd, "sha256"));
    const char *hw = cJSON_GetStringValue(cJSON_GetObjectItem(cmd, "hw"));
    const char *ver = cJSON_GetStringValue(cJSON_GetObjectItem(cmd, "version"));
    const char *enc = cJSON_GetStringValue(cJSON_GetObjectItem(cmd, "enc"));
    cJSON *jport = cJSON_GetObjectItem(cmd, "port"), *jsize = cJSON_GetObjectItem(cmd, "size");
    int port = cJSON_IsNumber(jport) ? jport->valueint : 0;
    int size = cJSON_IsNumber(jsize) ? jsize->valueint : 0;
    char msg[96];
    if (!path || path[0] != '/' || !want || strlen(want) != 64 || port <= 0 || size <= 0 || !host[0]) {
        report(ack, false, true, "升级指令不完整");
        return;
    }
    if (!enc || strcmp(enc, "zlib")) { // uncompressed is 3.4 times the packets, and esp_hosted ran out of memory on it
        report(ack, false, true, "服务器没有压缩固件：先更新服务器");
        return;
    }
    if (hw && strcmp(hw, ota_hw())) {
        snprintf(msg, sizeof msg, "固件是给 %s 的，这台是 %s", hw, ota_hw());
        report(ack, false, true, msg);
        return;
    }
    if (engine_on()) {
        report(ack, false, true, "引擎还开着：先熄火再升级");
        return;
    }
    const esp_partition_t *part = esp_ota_get_next_update_partition(NULL);
    if (!part || size > (int)part->size) {
        report(ack, false, true, "固件比分区大");
        return;
    }

    char url[160];
    snprintf(url, sizeof url, "http://%s:%d%s", host, port, path);
    snprintf(msg, sizeof msg, "开始下载 %s", ver ? ver : "");
    report(ack, true, false, msg);
    int64_t t0 = esp_timer_get_time();
    ESP_LOGI(TAG, "internal DMA heap %u free, at worst %u since boot", (unsigned)heap_caps_get_free_size(DMA_RAM),
             (unsigned)heap_caps_get_minimum_free_size(DMA_RAM));
    heap_caps_monitor_local_minimum_free_size_start(); // from here on, the lowest of this download
    const char *why = fetch(url, part, size, want, ack, report);
    // the download is what comes closest to running esp_hosted out of DMA memory, and then it asserts
    ESP_LOGI(TAG, "%s in %d ms: internal DMA heap at worst %u free, stack left %u", why ? "failed" : "downloaded",
             (int)((esp_timer_get_time() - t0) / 1000),
             (unsigned)heap_caps_get_minimum_free_size(DMA_RAM),
             (unsigned)uxTaskGetStackHighWaterMark(NULL));
    heap_caps_monitor_local_minimum_free_size_stop();
    if (why) {
        report(ack, false, true, why);
        return;
    }
    snprintf(msg, sizeof msg, "已写入 %s，重启中", part->label); // the server looks for "已写入" (otaHello)
    report(ack, true, false, msg); // not done: the server waits for the new version's hello
    vTaskDelay(pdMS_TO_TICKS(800));
    esp_restart();
}

// A new image boots "pending verify". What it has to prove is that it can be updated again: it reached the server.
// A P4 without a server login can't have been updated over the air, but if it somehow is pending, having run this
// long is all there is to check. A crash or a power cut before that also goes back to the old image.
static void confirm_task(void *arg) {
    esp_ota_img_states_t st;
    if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) != ESP_OK ||
        st != ESP_OTA_IMG_PENDING_VERIFY) {
        vTaskDelete(NULL);
        return;
    }
    ESP_LOGW(TAG, "new image: waiting for the server before keeping it");
    // never reboot under someone driving: past the time, wait for the engine to be off
    for (int s = 0; s < 90 || engine_on(); s++) {
        vTaskDelay(pdMS_TO_TICKS(1000));
        net_status_t n = net_status();
        if (n.mqtt_up || (!n.server_set && s >= 5)) {
            esp_ota_mark_app_valid_cancel_rollback();
            ESP_LOGW(TAG, "new image kept");
            vTaskDelete(NULL);
            return;
        }
    }
    ESP_LOGE(TAG, "new image never reached the server: going back to the old one");
    esp_ota_mark_app_invalid_rollback_and_reboot();
    vTaskDelete(NULL);
}

void ota_confirm_task_start(void) { xTaskCreatePinnedToCore(confirm_task, "ota_ok", 4096, NULL, 1, NULL, 0); }

void ota_print(void) {
    const esp_partition_t *run = esp_ota_get_running_partition(), *next = esp_ota_get_next_update_partition(NULL);
    esp_ota_img_states_t st = ESP_OTA_IMG_UNDEFINED;
    esp_ota_get_state_partition(run, &st);
    char build[17];
    ota_build(build);
    printf("ota board %s, version %s, build %s, running %s (%s), next update goes to %s\n", ota_hw(),
           esp_app_get_description()->version, build, run ? run->label : "?",
           st == ESP_OTA_IMG_PENDING_VERIFY ? "pending verify" : st == ESP_OTA_IMG_VALID ? "valid" : "as flashed",
           next ? next->label : "none");
}
