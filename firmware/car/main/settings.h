// Per-car settings in NVS. Set from the console now; from the venue server later (docs/platform-plan.md).
#pragma once

#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint8_t car_no;        // IR car number, 1..15
    uint8_t speed_limit;   // max throttle, % (the venue's second line; the wheel is the first)
    uint8_t gyro_gain;     // steering assist, % (0 = off)
    bool gyro_rev;         // flip the gyro's sign (depends on how the board sits)
    bool motor_rev;        // swap the motor's direction
    bool steer_rev;        // reverse the servo
    bool ir_on;            // send the lap transponder frames
    bool vtx_on;           // power the VTX
    uint16_t cutoff_mv;    // battery cut-off, mV for the pack (2S)
    // New fields go at the end: settings_init() reads an older, shorter blob and keeps the defaults for the rest
    bool esc_ext;          // throttle to an external ESC on IO1 (J3 pin 3) instead of the on-board DRV8874
    uint8_t gyro_drift;    // steering assist in the wheel's DRIFT mode, % (gyro_gain is RACE's)
    // Servo centre offset, us, + = right (after steer_rev): this car's own straight-ahead, so it drives straight
    // with any station. A P4's per-car trim adds on top.
    int16_t steer_trim;
    // Stock 5-wire steering servo calibration (CAR_STOCK_STEER): pot voltage in mV, 0 = uncalibrated
    uint16_t steer_pot_min;
    uint16_t steer_pot_max;
    uint16_t steer_pot_mid;
    bool steer_pot_inv;       // true if INA=1/INB=0 decreases pot mV instead of increasing it
} settings_t;

#define STEER_TRIM_MAX 200

extern settings_t g_set;

void settings_init(void);
void settings_save(void);
