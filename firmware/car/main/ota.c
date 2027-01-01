#include "ota.h"
#include "car.h"
#include "net.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "esp_app_desc.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "mbedtls/sha256.h"

static const char *TAG = "ota";

#if CONFIG_CAR_BOARD_MAINBOARD_V4
#define HW "mainboard-v4"
#elif CONFIG_CAR_BOARD_CORE_V2
#define HW "core-v2"
#else
#define HW "mainboard-v1"
#endif

// The three boards share this project and differ only in their pins, so an image for another board would boot,
// reach the server and never roll back, with the motor and servo on the wrong pins. Every image carries this tag
// (the server reads it from an uploaded file too), and the car takes only an image that has its own.
// Keep "RCCAR-HW:" out of every other string in the firmware: the tag must be its only occurrence.
static const char s_tag[] __attribute__((used)) = "RCCAR-HW:" HW;
#define TAG_PREFIX_LEN 9

const char *ota_hw(void) { return s_tag + TAG_PREFIX_LEN; }

// esp_app_get_elf_sha256() gives only CONFIG_APP_RETRIEVE_LEN_ELF_SHA (9) digits: read the image's own copy.
void ota_build(char out[17])
{
    const uint8_t *h = esp_app_get_description()->app_elf_sha256;
    for (int i = 0; i < 8; i++)
        snprintf(out + 2 * i, 3, "%02x", h[i]);
}

#define CHUNK 4096

static bool has_tag(const uint8_t *p, int n)
{
    for (int i = 0; i + (int)sizeof s_tag <= n; i++)
        if (p[i] == s_tag[0] && !memcmp(p + i, s_tag, sizeof s_tag))  // with its NUL: "mainboard-v4" isn't "mainboard-v40"
            return true;
    return false;
}

void ota_run(const char *ack, const char *host, cJSON *cmd, ota_report_t report)
{
    const char *path = cJSON_GetStringValue(cJSON_GetObjectItem(cmd, "path"));
    const char *want = cJSON_GetStringValue(cJSON_GetObjectItem(cmd, "sha256"));
    const char *hw = cJSON_GetStringValue(cJSON_GetObjectItem(cmd, "hw"));
    const char *ver = cJSON_GetStringValue(cJSON_GetObjectItem(cmd, "version"));
    int port = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(cmd, "port"));
    int size = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(cmd, "size"));
    char msg[96];
    if (!path || path[0] != '/' || !want || strlen(want) != 64 || port <= 0 || size <= 0 || !host[0]) {
        report(ack, false, true, "升级指令不完整");
        return;
    }
    if (hw && strcmp(hw, ota_hw())) {
        snprintf(msg, sizeof msg, "固件是给 %s 的，这台是 %s", hw, ota_hw());
        report(ack, false, true, msg);
        return;
    }
    if (fabsf(g_car.throttle_out) > 0.02f) {
        report(ack, false, true, "车在动：停下来再升级");
        return;
    }
    if (g_car.battery && g_car.low) {
        report(ack, false, true, "电量太低：充电后再升级");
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

    const char *why = "下载失败";
    uint8_t *buf = malloc(CHUNK + sizeof s_tag);
    esp_http_client_config_t hc = {.url = url, .timeout_ms = 10000, .buffer_size = CHUNK};
    esp_http_client_handle_t c = esp_http_client_init(&hc);
    esp_ota_handle_t h = 0;
    bool begun = false, tagged = false, ok = false;
    mbedtls_sha256_context sha;
    mbedtls_sha256_init(&sha);
    mbedtls_sha256_starts(&sha, 0);
    int total = 0, carry = 0, step = 0;
    if (!buf || !c || esp_http_client_open(c, 0) != ESP_OK)
        goto out;
    esp_http_client_fetch_headers(c);
    if (esp_http_client_get_status_code(c) != 200) {
        why = "服务器上没有这个固件";
        goto out;
    }
    if (esp_ota_begin(part, OTA_WITH_SEQUENTIAL_WRITES, &h) != ESP_OK) {
        why = "写不了备用分区";
        goto out;
    }
    begun = true;
    for (;;) {
        int n = esp_http_client_read(c, (char *)buf + carry, CHUNK);
        if (n < 0)
            goto out;
        if (n == 0) {
            if (esp_http_client_is_complete_data_received(c))
                break;
            goto out;
        }
        if (total + n > size) {
            why = "文件比说好的大";
            goto out;
        }
        if (fabsf(g_car.throttle_out) > 0.02f) {  // someone drove off: the flash writes stall the CPU for tens of ms
            why = "升级中车动了：已取消";
            goto out;
        }
        mbedtls_sha256_update(&sha, buf + carry, n);
        if (esp_ota_write(h, buf + carry, n) != ESP_OK) {
            why = "写入失败";
            goto out;
        }
        total += n;
        // the tag may straddle two reads: keep the tail of this one in front of the next
        tagged = tagged || has_tag(buf, carry + n);
        int keep = carry + n < (int)sizeof s_tag - 1 ? carry + n : (int)sizeof s_tag - 1;
        memmove(buf, buf + carry + n - keep, keep);
        carry = keep;
        if (total * 4 / size > step) {  // 25, 50, 75 %
            step = total * 4 / size;
            if (step < 4) {
                snprintf(msg, sizeof msg, "下载 %d%%", step * 25);
                report(ack, true, false, msg);
            }
        }
    }
    uint8_t dig[32];
    char hex[65];
    mbedtls_sha256_finish(&sha, dig);
    for (int i = 0; i < 32; i++)
        snprintf(hex + 2 * i, 3, "%02x", dig[i]);
    if (total != size || strcasecmp(hex, want)) {
        why = "校验不对：文件在传输中坏了";
        goto out;
    }
    if (!tagged) {
        why = "固件不是给这块板的";
        goto out;
    }
    begun = false;  // esp_ota_end frees the handle either way
    if (esp_ota_end(h) != ESP_OK) {  // the image's own header, segments and checksum
        why = "固件文件无效";
        goto out;
    }
    if (esp_ota_set_boot_partition(part) != ESP_OK) {
        why = "切换分区失败";
        goto out;
    }
    ok = true;
out:
    if (begun)
        esp_ota_abort(h);
    mbedtls_sha256_free(&sha);
    if (c) {
        esp_http_client_close(c);
        esp_http_client_cleanup(c);
    }
    free(buf);
    if (!ok) {
        ESP_LOGW(TAG, "%s: %s (%d of %d bytes)", url, why, total, size);
        report(ack, false, true, why);
        return;
    }
    snprintf(msg, sizeof msg, "已写入 %s，重启中", part->label);
    report(ack, true, false, msg);  // not done: the server waits for the new version's hello
    vTaskDelay(pdMS_TO_TICKS(800));
    esp_restart();
}

// A new image boots "pending verify". What it has to prove is that it can be updated again: it reached the
// server. A car that was never set up for the venue can't have been updated over the air, but if it somehow is
// pending, having run this long is all there is to check.
static void confirm_task(void *arg)
{
    esp_ota_img_states_t st;
    if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) != ESP_OK || st != ESP_OTA_IMG_PENDING_VERIFY) {
        vTaskDelete(NULL);
        return;
    }
    ESP_LOGW(TAG, "new image: waiting for the server before keeping it");
    for (int s = 0; s < 90; s++) {
        vTaskDelay(pdMS_TO_TICKS(1000));
        if (net_mqtt_up() || (!net_has_login() && s >= 5)) {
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

void ota_confirm_task_start(void) { xTaskCreatePinnedToCore(confirm_task, "ota_ok", 3072, NULL, 1, NULL, 0); }

void ota_print(void)
{
    const esp_partition_t *run = esp_ota_get_running_partition(), *next = esp_ota_get_next_update_partition(NULL);
    esp_ota_img_states_t st = ESP_OTA_IMG_UNDEFINED;
    esp_ota_get_state_partition(run, &st);
    char build[17];
    ota_build(build);
    printf("ota      board %s, version %s, build %s, running %s (%s), next update goes to %s\n", ota_hw(),
           esp_app_get_description()->version, build, run ? run->label : "?",
           st == ESP_OTA_IMG_PENDING_VERIFY ? "pending verify" : st == ESP_OTA_IMG_VALID ? "valid" : "as flashed",
           next ? next->label : "none");
}
