// Steering servo and the DRV8874 brushed ESC.
//
// The ESC behaves like a hobby car ESC, which is what the wheel controller expects (it sends "brake, then
// reverse" for the R gear): forward; pulling back while going forward brakes; back to neutral, then pulling
// back again reverses. Neutral coasts.
//
// DRV8874 in PWM mode (PMODE high): IN1 IN2 = 10 forward, 01 reverse, 11 brake, 00 coast. Driving uses slow
// decay at 20 kHz: forward holds IN1 high and PWMs IN2, so each off-time brakes instead of coasting. That
// keeps the speed close to linear in the throttle at the low end, which a drift car needs.
//
// Safety: no channels for LINK_TIMEOUT_US (or none yet) -> coast and centre the steering. Battery under the
// cut-off -> no throttle. The loop feeds the RTC watchdog: if it stops for RTC_WDT_MS (the chip hung, as a
// motor start once made it do), the whole chip resets and the motor pins fall back to coast. The LEDC would
// otherwise keep driving the motor at the last duty for as long as the hang lasts.
//
// Bench test (`spin` on the console): the motor runs forward for a few seconds with no radio, so a board without
// a receiver can be tested. It ramps up at the wheel controller's rate (3 /s) to look like a real throttle
// press, stops on its own, and the battery cut-off still applies. It overrides the link's throttle while it runs.
#include "car.h"
#include "settings.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#include "driver/ledc.h"
#include "esp_adc/adc_oneshot.h"
#include "hal/wdt_hal.h"
#include "soc/rtc.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "drive";

#define SERVO_TIMER LEDC_TIMER_0
#define SERVO_CH LEDC_CHANNEL_0
#define SERVO_HZ 50
#define SERVO_BITS LEDC_TIMER_14_BIT
#define MOTOR_TIMER LEDC_TIMER_1
#define MOTOR_CH1 LEDC_CHANNEL_1
#define MOTOR_CH2 LEDC_CHANNEL_2
#define ESC_CH LEDC_CHANNEL_3   // external ESC: a servo-style pulse on the servo's 50 Hz timer
#define ESC_SPAN_US 500.0f      // 1000..2000 us, 1500 neutral
#define MOTOR_HZ 20000
#define MOTOR_BITS LEDC_TIMER_10_BIT
#define MOTOR_FULL (1 << 10)
#ifdef CAR_STOCK_STEER
#define STEER_TIMER LEDC_TIMER_2
#define STEER_CH_A LEDC_CHANNEL_4
#define STEER_CH_B LEDC_CHANNEL_5
#define STEER_HZ 20000
#define STEER_BITS LEDC_TIMER_10_BIT
#define STEER_FULL (1 << 10)
#define STEER_DEADBAND_STOP_MV 15
#define STEER_DEADBAND_START_MV 25
#define STEER_KP 0.0045f
#define STEER_KD 0.012f
#define STEER_MIN_DUTY 0.22f
#define STEER_MAX_DUTY 0.90f
#define STEER_STALL_MS 400
#define STEER_STALL_MOVE_MV 20
#define STEER_CAL_DUTY 0.40f
#define STEER_CAL_MAX_MS 900
#define STEER_CAL_STOP_MS 150
#define STEER_CAL_STOP_MV 12
#endif
#define DEADBAND 0.04f
#define REVERSE_ARM_MS 100  // neutral this long after a brake arms reverse
#define LOOP_MS 5
#define RTC_WDT_MS 600
#define BENCH_RAMP_PER_S 3.0f

// A bench request from the console task, picked up by the drive loop. ms is written before pct.
static volatile int bench_req_pct = -1;
static volatile int bench_req_ms;

void drive_bench(int pct, int ms)
{
    bench_req_ms = ms;
    bench_req_pct = pct;
}

static float ch_norm(uint16_t v)
{
    // 172..1811 -> -1..1, 992 = 0
    float x = ((float)v - 992.0f) / 819.0f;
    return x < -1 ? -1 : x > 1 ? 1 : x;
}

#ifdef CAR_STOCK_STEER
// Bench / calibration commands from the console, consumed by drive_task
static volatile int steer_jog_pct;
static volatile int steer_jog_ms;
static volatile bool steer_jog_req;
static volatile bool steer_cal_req;
static volatile bool steer_test_active;
static volatile float steer_test_cmd;

static bool steer_calibrated(void)
{
    return g_set.steer_pot_min > 0 && g_set.steer_pot_max > g_set.steer_pot_min + 100;
}

static void steer_pins(uint32_t da, uint32_t db)
{
    ledc_set_duty(LEDC_LOW_SPEED_MODE, STEER_CH_A, da);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, STEER_CH_A);
    ledc_set_duty(LEDC_LOW_SPEED_MODE, STEER_CH_B, db);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, STEER_CH_B);
}

// SA8301S: 00 coast/standby, 10 forward (OUTA H / OUTB L), 01 reverse, 11 brake.
// Slow decay while driving; 00 coast when idle so U1 stays cool.
static void steer_motor(float d)
{
    if (d > 1.0f)
        d = 1.0f;
    else if (d < -1.0f)
        d = -1.0f;
    if (fabsf(d) < 0.01f) {
        steer_pins(0, 0);
        return;
    }
    uint32_t on = (uint32_t)(fabsf(d) * STEER_FULL + 0.5f);
    if (on > STEER_FULL)
        on = STEER_FULL;
    if (d > 0)
        steer_pins(STEER_FULL, STEER_FULL - on);
    else
        steer_pins(STEER_FULL - on, STEER_FULL);
}

void drive_steer_status(void)
{
    int mv = battery_adc_read_mv(PIN_STEER_POT_ADC_CH, 8);
    g_car.steer_pot_mv = (uint16_t)mv;
    if (steer_calibrated()) {
        int mid = g_set.steer_pot_mid ? g_set.steer_pot_mid : (g_set.steer_pot_min + g_set.steer_pot_max) / 2;
        printf("steer    pot %d mV, cal min %u / mid %d / max %u mV, inv %d, out %+.2f%s%s\n",
               mv, g_set.steer_pot_min, mid, g_set.steer_pot_max, g_set.steer_pot_inv ? 1 : 0,
               g_car.steer_out, g_car.steer_stalled ? " STALLED" : "",
               steer_test_active ? " [bench hold]" : "");
    } else {
        printf("steer    pot %d mV, UNCALIBRATED (motor idle; run `steer jog` or `steer cal`)\n", mv);
    }
}

void drive_steer_jog(int pct, int ms)
{
    if (!g_car.battery) {
        printf("steer    no battery: U1 has no 5V power\n");
        return;
    }
    if (pct < -80)
        pct = -80;
    if (pct > 80)
        pct = 80;
    if (ms < 20)
        ms = 20;
    if (ms > 500)
        ms = 500;
    steer_test_active = false;
    steer_jog_pct = pct;
    steer_jog_ms = ms;
    steer_jog_req = true;
}

void drive_steer_cal(void)
{
    if (!g_car.battery) {
        printf("steer    no battery: U1 has no 5V power\n");
        return;
    }
    steer_test_active = false;
    steer_cal_req = true;
}

void drive_steer_set(int pct)
{
    if (pct == 999) {
        steer_test_active = false;
        printf("steer    released to radio\n");
        return;
    }
    if (!steer_calibrated()) {
        printf("steer    uncalibrated: run `steer cal` first\n");
        return;
    }
    if (!g_car.battery) {
        printf("steer    no battery: U1 has no 5V power\n");
        return;
    }
    if (pct < -100)
        pct = -100;
    if (pct > 100)
        pct = 100;
    steer_test_cmd = pct / 100.0f;
    steer_test_active = true;
    printf("steer    set %d%%\n", pct);
}
#else
static void servo_us(float us)
{
    uint32_t duty = (uint32_t)(us * (1 << 14) / (1000000.0f / SERVO_HZ));
    ledc_set_duty(LEDC_LOW_SPEED_MODE, SERVO_CH, duty);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, SERVO_CH);
}
#endif

static void esc_us(float us)
{
    ledc_set_duty(LEDC_LOW_SPEED_MODE, ESC_CH, (uint32_t)(us * (1 << 14) / (1000000.0f / SERVO_HZ)));
    ledc_update_duty(LEDC_LOW_SPEED_MODE, ESC_CH);
}

// External ESC: -1..1 -> 1000..2000 us. The ESC does its own forward / brake / reverse (the P4 sends the brake,
// neutral, reverse handshake), so negative values go out as they are.
static void esc(float d)
{
    esc_us(1500.0f + (d < -1 ? -1 : d > 1 ? 1 : d) * ESC_SPAN_US);
}

static void motor_pins(uint32_t d1, uint32_t d2)
{
    ledc_set_duty(LEDC_LOW_SPEED_MODE, MOTOR_CH1, d1);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, MOTOR_CH1);
    ledc_set_duty(LEDC_LOW_SPEED_MODE, MOTOR_CH2, d2);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, MOTOR_CH2);
}

// Bench experiments (console `pwm`, `decay`), not saved: fast decay coasts in the off-time instead of braking
static volatile bool fast_decay;

void drive_pwm_hz(int hz)
{
    ledc_set_freq(LEDC_LOW_SPEED_MODE, MOTOR_TIMER, hz);
}

void drive_fast_decay(bool on)
{
    fast_decay = on;
}

// d: -1..1 drive (negative = reverse), brake: 0..1 (used when d == 0)
static void motor(float d, float brake)
{
    if (g_set.motor_rev)
        d = -d;
    uint32_t on = (uint32_t)(fabsf(d) * MOTOR_FULL + 0.5f);
    if (fast_decay && d > 0)
        motor_pins(on, 0);  // IN1 PWM, IN2 low: coast during the off-time
    else if (fast_decay && d < 0)
        motor_pins(0, on);
    else if (d > 0)
        motor_pins(MOTOR_FULL, MOTOR_FULL - on);  // IN1 high, IN2 high = brake during the off-time
    else if (d < 0)
        motor_pins(MOTOR_FULL - on, MOTOR_FULL);
    else if (brake > 0) {
        uint32_t b = (uint32_t)(brake * MOTOR_FULL + 0.5f);
        motor_pins(b, b);  // both high = brake, both low = coast
    } else
        motor_pins(0, 0);
}

static wdt_hal_context_t rtc_wdt = RWDT_HAL_CONTEXT_DEFAULT();

// The RTC watchdog runs on its own slow clock, so it fires even when the CPUs or the flash are stuck.
static void rtc_wdt_start(void)
{
    wdt_hal_init(&rtc_wdt, WDT_RWDT, 0, false);
    uint32_t ticks = (uint32_t)((uint64_t)RTC_WDT_MS * rtc_clk_slow_freq_get_hz() / 1000);
    wdt_hal_write_protect_disable(&rtc_wdt);
    wdt_hal_config_stage(&rtc_wdt, WDT_STAGE0, ticks, WDT_STAGE_ACTION_RESET_SYSTEM);
    wdt_hal_enable(&rtc_wdt);
    wdt_hal_write_protect_enable(&rtc_wdt);
}

static void rtc_wdt_feed(void)
{
    wdt_hal_write_protect_disable(&rtc_wdt);
    wdt_hal_feed(&rtc_wdt);
    wdt_hal_write_protect_enable(&rtc_wdt);
}

static void drive_task(void *arg)
{
    bool reverse_ok = true;  // from a standstill at power-on, pulling back reverses
    bool braked = false;
    int neutral_ms = 0;
    bool was_ok = false;
    int bench_left_ms = 0;
    float bench_duty = 0, bench_out = 0;
    int64_t last_us = 0;
#ifdef CAR_STOCK_STEER
    int prev_pot_mv = battery_adc_read_mv(PIN_STEER_POT_ADC_CH, 4);
    g_car.steer_pot_mv = (uint16_t)prev_pot_mv;
    bool steer_moving = false;
    int stall_ms = 0;
    int stall_ref_mv = prev_pot_mv;
    int stall_target_mv = prev_pot_mv;
    // Jog state
    int jog_left_ms = 0;
    int jog_start_mv = 0;
    int jog_done_wait_ms = 0;
    int jog_last_pct = 0;
    int jog_last_ms = 0;
    // Calibration state: 0 idle, 1 drive +CAL_DUTY, 2 pause, 3 drive -CAL_DUTY
    int cal_stage = 0;
    int cal_ms = 0;
    int cal_still_ms = 0;
    int cal_ref_mv = 0;
    int cal_pos_mv = 0;
    int cal_neg_mv = 0;
#endif
    TickType_t wake = xTaskGetTickCount();
    rtc_wdt_start();
    for (;;) {
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(LOOP_MS));
        rtc_wdt_feed();
        int64_t now = esp_timer_get_time();
        if (last_us && now - last_us > g_diag.loop_max_us)
            g_diag.loop_max_us = (uint32_t)(now - last_us);
        last_us = now;
        bool ok = car_link_ok();
        if (ok != was_ok) {
            ESP_LOGW(TAG, "%s", ok ? "link up" : "link lost: coast, steering centred");
            was_ok = ok;
        }

        // ---- steering ----
        float steer = ok ? ch_norm(g_car.ch[CH_STEER]) : 0.0f;
        if (g_set.steer_rev)
            steer = -steer;
        // The wheel's mode on CH_MODE. DRIFT turns the gyro up: it catches the tail and counter-steers faster
        // than a hand can. Kept through a link loss (the steering is centred then anyway).
        if (ok)
            g_car.drift = g_car.ch[CH_MODE] > 1400;
        uint8_t gain = g_car.drift ? g_set.gyro_drift : g_set.gyro_gain;
#ifdef CAR_STOCK_STEER
        int pot_mv = battery_adc_read_mv(PIN_STEER_POT_ADC_CH, 4);
        g_car.steer_pot_mv = (uint16_t)pot_mv;
        int d_pot = pot_mv - prev_pot_mv;
        prev_pot_mv = pot_mv;

        if (steer_cal_req) {
            steer_cal_req = false;
            jog_left_ms = 0;
            jog_done_wait_ms = 0;
            cal_stage = 1;
            cal_ms = 0;
            cal_still_ms = 0;
            cal_ref_mv = pot_mv;
            g_car.steer_stalled = false;
            printf("steer    calibrating (start pot %d mV)...\n", pot_mv);
        } else if (steer_jog_req) {
            steer_jog_req = false;
            cal_stage = 0;
            jog_start_mv = pot_mv;
            jog_last_pct = steer_jog_pct;
            jog_last_ms = steer_jog_ms;
            jog_left_ms = steer_jog_ms;
            jog_done_wait_ms = 0;
            g_car.steer_stalled = false;
        }

        if (cal_stage > 0) {
            if (!g_car.battery) {
                steer_motor(0);
                cal_stage = 0;
                printf("steer    cal aborted: no battery\n");
            } else if (cal_stage == 1 || cal_stage == 3) {
                steer_motor(cal_stage == 1 ? STEER_CAL_DUTY : -STEER_CAL_DUTY);
                cal_ms += LOOP_MS;
                if (abs(pot_mv - cal_ref_mv) >= STEER_CAL_STOP_MV) {
                    cal_ref_mv = pot_mv;
                    cal_still_ms = 0;
                } else {
                    cal_still_ms += LOOP_MS;
                }
                if (cal_still_ms >= STEER_CAL_STOP_MS || cal_ms >= STEER_CAL_MAX_MS) {
                    steer_motor(0);
                    if (cal_stage == 1) {
                        cal_pos_mv = pot_mv;
                        cal_stage = 2;
                        cal_ms = 0;
                    } else {
                        cal_neg_mv = pot_mv;
                        cal_stage = 0;
                        int span = abs(cal_pos_mv - cal_neg_mv);
                        if (span < 200) {
                            printf("steer    cal FAILED: span %d mV too small (+end %d, -end %d mV)\n",
                                   span, cal_pos_mv, cal_neg_mv);
                        } else {
                            bool inv = cal_pos_mv < cal_neg_mv;
                            int rmin = inv ? cal_pos_mv : cal_neg_mv;
                            int rmax = inv ? cal_neg_mv : cal_pos_mv;
                            int margin = span / 20;
                            if (margin < 30)
                                margin = 30;
                            if (margin * 2 >= span - 100)
                                margin = (span - 100) / 2;
                            g_set.steer_pot_min = (uint16_t)(rmin + margin);
                            g_set.steer_pot_max = (uint16_t)(rmax - margin);
                            g_set.steer_pot_mid = (uint16_t)((g_set.steer_pot_min + g_set.steer_pot_max) / 2);
                            g_set.steer_pot_inv = inv;
                            settings_save();
                            printf("steer    cal OK: raw %d..%d mV (span %d) -> saved %u..%u (mid %u), inv %d\n",
                                   rmin, rmax, span, g_set.steer_pot_min, g_set.steer_pot_max,
                                   g_set.steer_pot_mid, g_set.steer_pot_inv ? 1 : 0);
                        }
                    }
                }
            } else if (cal_stage == 2) {
                steer_motor(0);
                cal_ms += LOOP_MS;
                if (cal_ms >= 120) {
                    cal_stage = 3;
                    cal_ms = 0;
                    cal_still_ms = 0;
                    cal_ref_mv = pot_mv;
                }
            }
        } else if (jog_left_ms > 0) {
            if (!g_car.battery) {
                steer_motor(0);
                jog_left_ms = 0;
            } else {
                steer_motor(jog_last_pct / 100.0f);
                jog_left_ms -= LOOP_MS;
                if (jog_left_ms <= 0) {
                    steer_motor(0);
                    jog_done_wait_ms = 40;
                }
            }
        } else if (jog_done_wait_ms > 0) {
            steer_motor(0);
            jog_done_wait_ms -= LOOP_MS;
            if (jog_done_wait_ms <= 0) {
                printf("steer    jog %+d%% %dms: pot %d -> %d mV (delta %+d mV)\n",
                       jog_last_pct, jog_last_ms, jog_start_mv, pot_mv, pot_mv - jog_start_mv);
            }
        } else {
            float cmd = steer_test_active ? steer_test_cmd : (steer + g_set.steer_trim / 512.0f);
            if (!steer_test_active && ok && g_car.imu_ok && gain) {
                float yaw = g_set.gyro_rev ? -g_car.yaw_dps : g_car.yaw_dps;
                float corr = (-yaw * gain / 100.0f) / 512.0f;
                corr = corr < -0.78f ? -0.78f : corr > 0.78f ? 0.78f : corr;
                cmd += corr;
            }
            cmd = cmd < -1.0f ? -1.0f : cmd > 1.0f ? 1.0f : cmd;
            g_car.steer_out = cmd;

            if (!g_car.battery || !steer_calibrated()) {
                steer_motor(0);
                steer_moving = false;
                stall_ms = 0;
            } else {
                int smin = g_set.steer_pot_min;
                int smax = g_set.steer_pot_max;
                int smid = g_set.steer_pot_mid ? g_set.steer_pot_mid : (smin + smax) / 2;
                int target_mv = cmd >= 0 ? (int)(smid + cmd * (smax - smid) + 0.5f)
                                         : (int)(smid + cmd * (smid - smin) - 0.5f);
                if (target_mv < smin)
                    target_mv = smin;
                if (target_mv > smax)
                    target_mv = smax;

                if (g_car.steer_stalled && abs(target_mv - stall_target_mv) >= 40) {
                    g_car.steer_stalled = false;
                    stall_ms = 0;
                    stall_ref_mv = pot_mv;
                }

                int err = target_mv - pot_mv;
                int aerr = abs(err);
                if (g_car.steer_stalled) {
                    steer_motor(0);
                    steer_moving = false;
                } else if (aerr <= STEER_DEADBAND_STOP_MV || (!steer_moving && aerr < STEER_DEADBAND_START_MV)) {
                    steer_motor(0);
                    steer_moving = false;
                    stall_ms = 0;
                    stall_ref_mv = pot_mv;
                } else {
                    steer_moving = true;
                    float out = err * STEER_KP - d_pot * STEER_KD;
                    if (fabsf(out) < STEER_MIN_DUTY)
                        out = copysignf(STEER_MIN_DUTY, (float)err);
                    if (out > STEER_MAX_DUTY)
                        out = STEER_MAX_DUTY;
                    else if (out < -STEER_MAX_DUTY)
                        out = -STEER_MAX_DUTY;

                    if (abs(pot_mv - stall_ref_mv) >= STEER_STALL_MOVE_MV) {
                        stall_ref_mv = pot_mv;
                        stall_ms = 0;
                    } else {
                        stall_ms += LOOP_MS;
                        if (stall_ms >= STEER_STALL_MS) {
                            g_car.steer_stalled = true;
                            stall_target_mv = target_mv;
                            steer_motor(0);
                            steer_moving = false;
                            ESP_LOGW(TAG, "steer stall guard: pot %d mV, target %d mV", pot_mv, target_mv);
                            out = 0;
                        }
                    }
                    if (g_set.steer_pot_inv)
                        out = -out;
                    steer_motor(out);
                }
            }
        }
#else
        // 988..2012 us, the CRSF range, around this car's own centre (kept on a link loss: centred is straight)
        float us = 1500.0f + g_set.steer_trim + steer * 512.0f;
        if (ok && g_car.imu_ok && gain) {
            // Counter-steer against the yaw rate: at 100 %, 1 us per deg/s
            float yaw = g_set.gyro_rev ? -g_car.yaw_dps : g_car.yaw_dps;
            float corr = -yaw * gain / 100.0f;
            corr = corr < -400 ? -400 : corr > 400 ? 400 : corr;
            us += corr;
        }
        us = us < 900 ? 900 : us > 2100 ? 2100 : us;
        servo_us(us);
        g_car.steer_out = (us - 1500.0f) / 512.0f;
#endif

        // ---- bench test ----
        if (bench_req_pct >= 0) {
            int pct = bench_req_pct;
            bench_req_pct = -1;
            bench_duty = pct / 100.0f;
            bench_left_ms = pct ? bench_req_ms : 0;
            bench_out = 0;
            if (pct)
                ESP_LOGW(TAG, "bench: motor forward %d %% for %d ms", pct, bench_left_ms);
            else
                g_set.esc_ext ? esc(0) : motor(0, 0);
        }
        if (bench_left_ms > 0) {
            bench_left_ms -= LOOP_MS;
            if (g_car.low)
                bench_left_ms = 0;
            bench_out += BENCH_RAMP_PER_S * LOOP_MS / 1000.0f;
            if (bench_out > bench_duty)
                bench_out = bench_duty;
            if (bench_left_ms > 0) {
                if (g_set.esc_ext)
                    esc(bench_out);
                else
                    motor(bench_out, 0);
                g_car.throttle_out = bench_out;
                continue;
            }
            g_set.esc_ext ? esc(0) : motor(0, 0);
            g_car.throttle_out = 0;
            ESP_LOGW(TAG, "bench: done");
        }

        // ---- throttle ----
        float t = ok ? ch_norm(g_car.ch[CH_THROTTLE]) : 0.0f;
        if (fabsf(t) < DEADBAND)
            t = 0;
        else
            t = (t - copysignf(DEADBAND, t)) / (1.0f - DEADBAND);
        float limit = g_set.speed_limit / 100.0f;
        if (g_car.low)
            limit = 0;

        if (g_set.esc_ext) {
            // Forward is limited (speed limit, low battery); brake and reverse pass, as with the on-board ESC's brake.
            // No link: t is 0, neutral, and the ESC stops.
            float d = t > 0 ? t * limit : t;
            esc(d);
            g_car.throttle_out = d;
            continue;
        }

        if (t > 0) {
            reverse_ok = false;  // after going forward, pulling back brakes first
            braked = false;
            motor(t * limit, 0);
            g_car.throttle_out = t * limit;
        } else if (t < 0 && reverse_ok) {
            motor(t * limit, 0);
            g_car.throttle_out = t * limit;
        } else if (t < 0) {
            braked = true;
            neutral_ms = 0;
            motor(0, -t);  // braking works even with the throttle cut
            g_car.throttle_out = 0;
        } else {
            // Brake, then neutral long enough: the next pull back reverses
            if (braked) {
                neutral_ms += LOOP_MS;
                if (neutral_ms >= REVERSE_ARM_MS) {
                    reverse_ok = true;
                    braked = false;
                }
            }
            motor(0, 0);
            g_car.throttle_out = 0;
        }
    }
}

void drive_init(void)
{
    ledc_timer_config_t st = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .timer_num = SERVO_TIMER,
        .duty_resolution = SERVO_BITS,
        .freq_hz = SERVO_HZ,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ESP_ERROR_CHECK(ledc_timer_config(&st));
    ledc_timer_config_t mt = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .timer_num = MOTOR_TIMER,
        .duty_resolution = MOTOR_BITS,
        .freq_hz = MOTOR_HZ,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ESP_ERROR_CHECK(ledc_timer_config(&mt));
#ifdef CAR_STOCK_STEER
    battery_adc_add_ch(PIN_STEER_POT_ADC_CH);
    ledc_timer_config_t srt = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .timer_num = STEER_TIMER,
        .duty_resolution = STEER_BITS,
        .freq_hz = STEER_HZ,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ESP_ERROR_CHECK(ledc_timer_config(&srt));
    ledc_channel_config_t ch[] = {
        {.gpio_num = PIN_STEER_INA, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = STEER_CH_A, .timer_sel = STEER_TIMER,
         .duty = 0},
        {.gpio_num = PIN_STEER_INB, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = STEER_CH_B, .timer_sel = STEER_TIMER,
         .duty = 0},
        {.gpio_num = PIN_IN1, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = MOTOR_CH1, .timer_sel = MOTOR_TIMER,
         .duty = 0},
        {.gpio_num = PIN_IN2, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = MOTOR_CH2, .timer_sel = MOTOR_TIMER,
         .duty = 0},
    };
    for (int i = 0; i < 4; i++)
        ESP_ERROR_CHECK(ledc_channel_config(&ch[i]));
    steer_motor(0);
#else
    ledc_channel_config_t ch[] = {
        {.gpio_num = PIN_SERVO, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = SERVO_CH, .timer_sel = SERVO_TIMER,
         .duty = 0},
        {.gpio_num = PIN_IN1, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = MOTOR_CH1, .timer_sel = MOTOR_TIMER,
         .duty = 0},
        {.gpio_num = PIN_IN2, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = MOTOR_CH2, .timer_sel = MOTOR_TIMER,
         .duty = 0},
    };
    for (int i = 0; i < 3; i++)
        ESP_ERROR_CHECK(ledc_channel_config(&ch[i]));
    servo_us(1500 + g_set.steer_trim);
#endif
    motor(0, 0);  // with an external ESC the DRV8874 just stays coasting
    if (g_set.esc_ext) {
        // Neutral from the first pulse: ESCs learn their neutral at power-up and refuse to arm off it
        ledc_channel_config_t e = {.gpio_num = PIN_ESC, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = ESC_CH,
                                   .timer_sel = SERVO_TIMER, .duty = 0};
        ESP_ERROR_CHECK(ledc_channel_config(&e));
        esc(0);
        ESP_LOGI(TAG, "external ESC on IO%d", PIN_ESC);
    }
}

void drive_task_start(void)
{
    xTaskCreatePinnedToCore(drive_task, "drive", 4096, NULL, 9, NULL, 1);
}
