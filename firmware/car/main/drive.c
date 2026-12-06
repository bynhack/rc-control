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

#include "driver/ledc.h"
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

static void servo_us(float us)
{
    uint32_t duty = (uint32_t)(us * (1 << 14) / (1000000.0f / SERVO_HZ));
    ledc_set_duty(LEDC_LOW_SPEED_MODE, SERVO_CH, duty);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, SERVO_CH);
}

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
        // 988..2012 us, the CRSF range, around this car's own centre (kept on a link loss: centred is straight)
        float us = 1500.0f + g_set.steer_trim + steer * 512.0f;
        // The wheel's mode on CH_MODE. DRIFT turns the gyro up: it catches the tail and counter-steers faster
        // than a hand can. Kept through a link loss (the steering is centred then anyway).
        if (ok)
            g_car.drift = g_car.ch[CH_MODE] > 1400;
        uint8_t gain = g_car.drift ? g_set.gyro_drift : g_set.gyro_gain;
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
