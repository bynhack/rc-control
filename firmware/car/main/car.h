// X2201 car main board: pins and the shared state. Pin map and circuit: hardware/PLAN.md.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "sdkconfig.h"

#ifdef CONFIG_CAR_BOARD_CORE_V2
// ---- pins (ESP32-S3-MINI-1-N8 on hardware/core, V2 core board) ----
#define PIN_HOLD 43      // TX: high holds the buck's EN through D5, low lets the board turn off
#define PIN_BTN 39       // power button through Q6, low while pressed (internal pull-up)
#define PIN_CRSF_RX 6    // from the EP2's TX
#define PIN_CRSF_TX 7    // to the EP2's RX
#define PIN_SDA 17       // gyro, LSM6DSV16X at 0x6A
#define PIN_SCL 18
#define PIN_VBAT 8       // battery x 22 / 122, ADC1 channel 7
#define PIN_VBAT_ADC_CH ADC_CHANNEL_7
#define PIN_SERVO 2
#define CAR_STOCK_STEER 1
#define PIN_STEER_POT_ADC_CH ADC_CHANNEL_1  // GPIO2 = ADC1_CH1, stock servo pot wiper via R5 (1k)
#define PIN_STEER_INA 14                    // IO_B -> U1 (SA8301S) INA -> OUTA (STEER_B)
#define PIN_STEER_INB 3                     // AUX  -> U1 (SA8301S) INB -> OUTB (STEER_A)
#define PIN_IN1 12       // DRV8874 IN1 (forward), PWM mode: 10 forward, 01 reverse, 11 brake, 00 coast
#define PIN_VTX_EN 42    // high powers the VTX (Q3 -> Q2)
#define PIN_IR 35        // the IR LED through Q4: high = lit
#define PIN_IN2 11       // DRV8874 IN2 (reverse)
#define PIN_IMU_INT 16
#define PIN_STAT_LED 36  // on-board red LED D7 through R31 (1k), active high
#define PIN_ESC 4        // external ESC throttle (setting esc_ext)
#elif defined(CONFIG_CAR_BOARD_MAINBOARD_V4)
// ---- pins (ESP32-S3-WROOM-1U-N16R8 on hardware/x2201-mainboard-v4, V4 main board) ----
// GPIO35..37 belong to the module's PSRAM. The gyro's interrupt pins aren't connected.
#define PIN_HOLD 43      // TX: high holds the buck's EN through D5, low lets the board turn off
#define PIN_BTN 10       // power button through Q6, low while pressed (internal pull-up)
#define PIN_CRSF_RX 2    // from the EP2's TX
#define PIN_CRSF_TX 1    // to the EP2's RX
#define PIN_SDA 5        // gyro, LSM6DS3TR-C at 0x6A
#define PIN_SCL 6
#define PIN_VBAT 9       // battery x 22 / 122, ADC1 channel 8
#define PIN_VBAT_ADC_CH ADC_CHANNEL_8
#define PIN_SERVO 8      // 3-wire servo, as V1
// Forward is INA (IO14): with the board's M_FWD (IO13, INB) both boards built so far ran the stock motor plug
// backwards (2026-12-25), so the two are swapped here. Same truth table as the DRV8874: 10 forward, 01 reverse,
// 11 brake, 00 coast
#define PIN_IN1 14       // SA8336E INA (net M_REV)
#define PIN_IN2 13       // SA8336E INB (net M_FWD)
#define PIN_VTX_EN 17    // high powers the VTX (Q3 -> Q2)
#define PIN_IR 4         // the IR LED through Q4: high = lit
#define PIN_LED_R 7      // red status LED D7, active high
#define PIN_LED_G 15     // green status LED D9, active high
#define PIN_ESC 16       // external ESC throttle (setting esc_ext): the VTX connector's UART pin the firmware doesn't use
#else
// ---- pins (ESP32-S3 SuperMini on hardware/x2201-mainboard, V1 main board) ----
#define PIN_HOLD 43      // TX: high holds the buck's EN through D5, low lets the board turn off
#define PIN_BTN 44       // RX: the power button through Q6, low while pressed (internal pull-up)
#define PIN_CRSF_RX 13   // from the EP2's TX
#define PIN_CRSF_TX 12   // to the EP2's RX
#define PIN_SDA 11       // gyro, LSM6DSV16X at 0x6A
#define PIN_SCL 10
#define PIN_VBAT 9       // battery x 22 / 122, ADC1 channel 8
#define PIN_VBAT_ADC_CH ADC_CHANNEL_8
#define PIN_SERVO 8
#define PIN_IN1 7        // DRV8874 IN1 (forward), PWM mode: 10 forward, 01 reverse, 11 brake, 00 coast
#define PIN_VTX_EN 6     // high powers the VTX (Q3 -> Q2)
#define PIN_IR 5         // the IR LED through Q4: high = lit
#define PIN_IN2 4        // DRV8874 IN2 (reverse)
#define PIN_IMU_INT 3
#define PIN_RGB 48       // the SuperMini's own WS2812
#define PIN_ESC 1        // external ESC throttle (setting esc_ext): J3 pin 3, the VTX UART pin the firmware doesn't use
#endif

// ---- CRSF channels, as the wheel controller sends them (firmware/wheel-controller/main/crsf.c) ----
#define CH_STEER 0  // channel 1
#define CH_THROTTLE 1  // channel 2
#define CH_MODE 5      // channel 6: low RACE, high DRIFT (the wheel's driving mode)

// ---- the car's state, written by one task each, read by the rest ----
typedef struct {
    // CRSF, written by crsf.c
    uint16_t ch[16];          // 172..1811, 992 centre
    int64_t ch_us;            // esp_timer time of the last channels frame, 0 = never
    uint32_t frames;          // channel frames received
    uint32_t bad_frames;      // CRC errors
    uint8_t lq;               // uplink link quality, %
    int8_t rssi;              // uplink RSSI, dBm
    int64_t link_us;          // time of the last link statistics frame
    // battery.c
    float vbat;               // volts, filtered; 0 until the first reading
    bool battery;             // a battery is connected (vbat > 4 V)
    bool low;                 // under the cut-off: no throttle
    // imu.c
    bool imu_ok;
    float yaw_dps;            // z rate, zero removed; 0 until a zero is known
    float gyro_bias;          // the zero rate in use, deg/s
    bool gyro_zeroed;         // a zero is known (from NVS, or the car has sat still once)
    // drive.c
    float throttle_out;       // -1..1 after the ESC logic (negative = reverse, braking reads 0)
    float steer_out;          // -1..1 sent to the servo, gyro included
    bool drift;               // the wheel says DRIFT (CH_MODE): the gyro uses gyro_drift
#ifdef CAR_STOCK_STEER
    uint16_t steer_pot_mv;    // stock servo pot wiper voltage, mV
    bool steer_stalled;       // stall protection tripped
#endif
} car_state_t;

extern volatile car_state_t g_car;

// Timing counters for the `diag` console command (reset by it)
typedef struct {
    int64_t since_us;         // when the counters were last reset
    uint32_t frames0;         // g_car.frames at that time
    uint32_t ch_gap_max_us;   // longest gap between two channel frames
    uint32_t ch_gaps_10ms;    // gaps over 10 ms (2+ frames missed at 250 Hz)
    uint32_t loop_max_us;     // longest drive loop period (nominal 5 ms)
    float vbat_min;           // lowest single battery reading (unfiltered)
} car_diag_t;
extern volatile car_diag_t g_diag;

// Link considered alive while channels keep coming
#define LINK_TIMEOUT_US (300 * 1000)
bool car_link_ok(void);

// ---- modules ----
void settings_init(void);
void power_init(void);          // the very first thing: hold the power
void power_task_start(void);
void power_off(void);           // never returns
void power_release_for_usb(void);
void crsf_init(void);
void crsf_send_battery(float volts, uint8_t percent);
void drive_init(void);
void drive_task_start(void);
void drive_bench(int pct, int ms);
void drive_pwm_hz(int hz);         // bench experiments, not saved
void drive_fast_decay(bool on);  // bench test: run the motor forward at pct % for ms, no link needed; 0 stops
#ifdef CAR_STOCK_STEER
void drive_steer_status(void);
void drive_steer_jog(int pct, int ms);
void drive_steer_cal(void);
void drive_steer_set(int pct);   // -100..100 bench hold; 999 releases to radio
#endif
void battery_init(void);
void battery_adc_add_ch(int ch);
int battery_adc_read_mv(int ch, int samples);
float battery_read_now(void);   // one raw reading, volts
uint8_t battery_percent(float v);  // charge estimate, also sent to the handset (CRSF battery telemetry)
void battery_task_start(void);
void ir_init(void);
void imu_init(void);
void imu_bus_check(void);     // bench: bus pin levels and an address scan on the console
void imu_capture(int ms);     // bench: raw gyro + accel dump on the console
void led_init(void);
void led_task_start(void);
void console_task_start(void);
