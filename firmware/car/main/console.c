// Console on the SuperMini's USB (USB-Serial/JTAG), one command per line. `help` lists them.
#include "car.h"
#include "settings.h"
#include "elrs.h"
#include "net.h"
#include "ota.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "driver/gpio.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "esp_app_desc.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static void status(void)
{
    int64_t age = g_car.ch_us ? (esp_timer_get_time() - g_car.ch_us) / 1000 : -1;
    printf("battery  %.2f V%s%s\n", g_car.vbat, g_car.battery ? "" : " (none: USB only)", g_car.low ? " LOW" : "");
    printf("link     %s, LQ %u%%, RSSI %d dBm, %lu frames, %lu bad, last %lld ms ago\n", car_link_ok() ? "up" : "down",
           g_car.lq, g_car.rssi, (unsigned long)g_car.frames, (unsigned long)g_car.bad_frames, age);
    printf("channels %u %u %u %u %u %u %u %u\n", g_car.ch[0], g_car.ch[1], g_car.ch[2], g_car.ch[3], g_car.ch[4],
           g_car.ch[5], g_car.ch[6], g_car.ch[7]);
    printf("out      steer %+.2f, throttle %+.2f\n", g_car.steer_out, g_car.throttle_out);
#ifdef CAR_STOCK_STEER
    drive_steer_status();
#endif
    printf("gyro     %s, yaw %+.1f deg/s, zero %+.2f%s\n", g_car.imu_ok ? "ok" : "none", g_car.yaw_dps,
           g_car.gyro_bias, g_car.gyro_zeroed ? "" : " (not yet: let the car sit still)");
    printf("mode     %s (wheel's CH6), gyro %u%% now\n", g_car.drift ? "DRIFT" : "RACE",
           g_car.drift ? g_set.gyro_drift : g_set.gyro_gain);
    printf("settings car %u, limit %u%%, gyro %u%% / drift %u%%%s, motor%s, steer%s trim %+d us, IR %s, VTX %s, cut-off %u mV, %s\n",
           g_set.car_no, g_set.speed_limit, g_set.gyro_gain, g_set.gyro_drift, g_set.gyro_rev ? " rev" : "",
           g_set.motor_rev ? " rev" : "", g_set.steer_rev ? " rev" : "", g_set.steer_trim, g_set.ir_on ? "on" : "off",
           g_set.vtx_on ? "on" : "off", g_set.cutoff_mv, g_set.esc_ext ? "external ESC (IO1)" : "on-board ESC");
}

static void help(void)
{
    printf("status | watch [s] | car <1-15> | limit <0-100> | gyro <0-100> | gyrodrift <0-100> | gyrorev <0|1> | motorrev <0|1>\n"
           "steerrev <0|1> | trim <-200..200 us, + = right> | ir <0|1> | vtx <0|1> | cutoff <mV> | esc <0|1> | off | reboot | version\n"
           "spin <0-100> [1-10 s]  (bench test: motor forward, no radio needed; spin 0 stops)\n"
#ifdef CAR_STOCK_STEER
           "steer [jog <-80..80> [ms] | cal | set <-100..100> | free]  (5-wire steering servo)\n"
#endif
           "diag (link and loop timing since the last diag) | raw <ms> (gyro + accel dump) | i2c (bus pin levels + scan)\n"
           "id | net [ssid|pass|server|user|key <value> | save | clear]\n"
           "elrs scan | elrs get [/path] | elrs crsf | elrs uid <a,b,c,d,e,f>\n");
}

static void run(char *line)
{
    // `net <key> <value>`: the value is the rest of the line (a WiFi name may have spaces)
    if (!strncmp(line, "net", 3) && (line[3] == 0 || line[3] == ' ')) {
        char *sub = line[3] ? line + 4 : NULL;
        char *rest = sub ? strchr(sub, ' ') : NULL;
        if (rest)
            *rest++ = 0;
        net_console(sub && *sub ? sub : NULL, rest);
        return;
    }
    if (!strcmp(line, "id")) {
        net_print_id();
        return;
    }
    char *cmd = strtok(line, " \t");
    if (!cmd)
        return;
    char *arg = strtok(NULL, " \t");
    int v = arg ? atoi(arg) : -1;
    bool save = true;
    if (!strcmp(cmd, "status"))
        status(), save = false;
    else if (!strcmp(cmd, "diag")) {
        // since the last `diag`: channel frame rate and gaps, drive loop jitter, memory
        int64_t now = esp_timer_get_time();
        float s = (now - g_diag.since_us) / 1e6f;
        uint32_t fr = g_car.frames - g_diag.frames0;
        printf("diag     %.1f s: %.1f frames/s, longest gap %.1f ms, %lu gaps > 10 ms, %lu bad total\n", s,
               s > 0 ? fr / s : 0, g_diag.ch_gap_max_us / 1000.0f, (unsigned long)g_diag.ch_gaps_10ms,
               (unsigned long)g_car.bad_frames);
        printf("loop     longest %.2f ms (nominal 5)\n", g_diag.loop_max_us / 1000.0f);
        printf("vbat     lowest reading %.2f V\n", g_diag.vbat_min);
        g_diag.vbat_min = 0;
        printf("heap     %u free, %u lowest\n", (unsigned)esp_get_free_heap_size(),
               (unsigned)esp_get_minimum_free_heap_size());
        g_diag.since_us = now, g_diag.frames0 = g_car.frames, g_diag.ch_gap_max_us = 0, g_diag.ch_gaps_10ms = 0,
        g_diag.loop_max_us = 0;
        save = false;
    } else if (!strcmp(cmd, "pwm") && v >= 1000 && v <= 50000) {
        drive_pwm_hz(v);
        printf("motor PWM %d Hz (not saved)\n", v);
        save = false;
    } else if (!strcmp(cmd, "decay") && v >= 0) {
        drive_fast_decay(v == 0);
        printf("%s decay (not saved)\n", v ? "slow" : "fast");
        save = false;
    } else if (!strcmp(cmd, "imu") && v >= 0) {
        extern volatile bool imu_paused;
        imu_paused = !v;
        printf("gyro reads %s (not saved)\n", v ? "on" : "paused");
        save = false;
    } else if (!strcmp(cmd, "i2c")) {
        imu_bus_check();
        save = false;
    } else if (!strcmp(cmd, "wifi") && v >= 0) {
        net_radio(v);
        save = false;
    } else if (!strcmp(cmd, "raw") && v > 0 && v <= 3000) {
        imu_capture(v);
        save = false;
    } else if (!strcmp(cmd, "watch")) {
        int s = v > 0 ? v : 5;
        for (int i = 0; i < s * 5; i++) {
            printf("%5.2fV %s LQ%3u st %4u th %4u -> %+.2f %+.2f yaw %+6.1f\n", g_car.vbat,
                   car_link_ok() ? "up  " : "down", g_car.lq, g_car.ch[CH_STEER], g_car.ch[CH_THROTTLE],
                   g_car.steer_out, g_car.throttle_out, g_car.yaw_dps);
            vTaskDelay(pdMS_TO_TICKS(200));
        }
        save = false;
    } else if (!strcmp(cmd, "spin") && v >= 0 && v <= 100) {
        char *a2 = strtok(NULL, " \t");
        int s = a2 ? atoi(a2) : 3;
        s = s < 1 ? 1 : s > 10 ? 10 : s;
        if (v && !g_car.battery)
            printf("no battery: the motor has no power\n");
        drive_bench(v, s * 1000);
        printf(v ? "spin %d %% for %d s\n" : "spin stopped\n", v, s);
        save = false;
#ifdef CAR_STOCK_STEER
    } else if (!strcmp(cmd, "steer")) {
        if (!arg) {
            drive_steer_status();
        } else if (!strcmp(arg, "cal")) {
            drive_steer_cal();
        } else if (!strcmp(arg, "free") || !strcmp(arg, "off")) {
            drive_steer_set(999);
        } else if (!strcmp(arg, "set")) {
            char *a2 = strtok(NULL, " \t");
            if (a2)
                drive_steer_set(atoi(a2));
            else
                printf("usage: steer set <-100..100>\n");
        } else if (!strcmp(arg, "jog")) {
            char *a2 = strtok(NULL, " \t");
            char *a3 = strtok(NULL, " \t");
            if (a2)
                drive_steer_jog(atoi(a2), a3 ? atoi(a3) : 120);
            else
                printf("usage: steer jog <-80..80> [ms]\n");
        } else {
            printf("usage: steer [jog <-80..80> [ms] | cal | set <-100..100> | free]\n");
        }
        save = false;
#endif
    } else if (!strcmp(cmd, "car") && v >= 1 && v <= 15)
        g_set.car_no = v;
    else if (!strcmp(cmd, "limit") && v >= 0 && v <= 100)
        g_set.speed_limit = v;
    else if (!strcmp(cmd, "gyro") && v >= 0 && v <= 100)
        g_set.gyro_gain = v;
    else if (!strcmp(cmd, "gyrodrift") && v >= 0 && v <= 100)
        g_set.gyro_drift = v;
    else if (!strcmp(cmd, "gyrorev") && v >= 0)
        g_set.gyro_rev = v;
    else if (!strcmp(cmd, "esc") && v >= 0) {
        // the output pin is set up at boot: save, then restart
        g_set.esc_ext = v;
        settings_save();
        printf("%s: rebooting\n", v ? "external ESC on IO1 (J3 pin 3)" : "on-board DRV8874");
        vTaskDelay(pdMS_TO_TICKS(100));
        esp_restart();
    } else if (!strcmp(cmd, "motorrev") && v >= 0)
        g_set.motor_rev = v;
    else if (!strcmp(cmd, "steerrev") && v >= 0)
        g_set.steer_rev = v;
    else if (!strcmp(cmd, "trim") && arg && atoi(arg) >= -STEER_TRIM_MAX && atoi(arg) <= STEER_TRIM_MAX)
        g_set.steer_trim = atoi(arg);
    else if (!strcmp(cmd, "ir") && v >= 0)
        g_set.ir_on = v;
    else if (!strcmp(cmd, "vtx") && v >= 0) {
        g_set.vtx_on = v;
        gpio_set_level(PIN_VTX_EN, v && g_car.battery);
    } else if (!strcmp(cmd, "cutoff") && v >= 5000 && v <= 8000)
        g_set.cutoff_mv = v;
    else if (!strcmp(cmd, "off"))
        power_off();
    else if (!strcmp(cmd, "reboot"))
        esp_restart();
    else if (!strcmp(cmd, "elrs"))
        elrs_cmd(arg, strtok(NULL, " \t")), save = false;
    else if (!strcmp(cmd, "ota"))
        ota_print(), save = false;
    else if (!strcmp(cmd, "version"))
        printf("%s %s\n", esp_app_get_description()->project_name, esp_app_get_description()->version), save = false;
    else {
        help();
        return;
    }
    if (save) {
        settings_save();
        printf("ok\n");
    }
}

static void console_task(void *arg)
{
    char line[200];
    int n = 0;
    for (;;) {
        uint8_t c;
        if (usb_serial_jtag_read_bytes(&c, 1, portMAX_DELAY) != 1)
            continue;
        if (c == '\r' || c == '\n') {
            if (n) {
                line[n] = 0;
                run(line);
                n = 0;
            }
        } else if (n < (int)sizeof line - 1)
            line[n++] = c;
    }
}

void console_task_start(void)
{
    usb_serial_jtag_driver_config_t cfg = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
    if (usb_serial_jtag_driver_install(&cfg) != ESP_OK)
        return;
    usb_serial_jtag_vfs_use_driver();
    setvbuf(stdout, NULL, _IONBF, 0);
    xTaskCreatePinnedToCore(console_task, "console", 8192, NULL, 1, NULL, 0);
}
