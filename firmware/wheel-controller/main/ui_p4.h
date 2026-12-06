// Shared by the P4 dashboard files: palette, fonts, text ids and small
// LVGL helpers.
#pragma once

#include <math.h>
#include <string.h>

#include "lvgl.h"

// Chinese subsets of Noto Sans SC (Simplified and Traditional), falling back to Montserrat
// for Latin, digits and symbols. Regenerate with fonts/gen_fonts.sh after
// changing any Chinese text in display_p4.c or dash_p4.c.
LV_FONT_DECLARE(cjk_14);
LV_FONT_DECLARE(cjk_16);
LV_FONT_DECLARE(cjk_20);
LV_FONT_DECLARE(cjk_24);
LV_FONT_DECLARE(cjk_32);
LV_FONT_DECLARE(saira_thin_132);
LV_FONT_DECLARE(saira_xl_30);
LV_FONT_DECLARE(saira_l_30);
LV_FONT_DECLARE(saira_l_15);
LV_FONT_DECLARE(barlow_58);
LV_FONT_DECLARE(barlow_64);
LV_FONT_DECLARE(barlow_28);

// ---- palette ------------------------------------------------------------------
#define C_BG 0x070a0f
#define C_PANEL 0x0d1219
#define C_EDGE 0x1d2633
#define C_TRACK 0x18202c
#define C_TEXT 0xe8eef6
#define C_DIM 0x7c899a
#define C_FAINT 0x424d5c
#define C_CYAN 0x00d4ff
#define C_BLUE 0x4c6cff
#define C_AMBER 0xffb224
#define C_RED 0xff3a34
#define C_GREEN 0x2ee88a

// ---- text ids (strings in display_p4.c, both scripts) -----------------------
enum {
    T_NO_WHEEL, T_ARMED, T_ESTOP, T_SAFE, T_DRIVE, T_THR_PCT, T_LEFT, T_RIGHT, T_STEER_FMT, T_STEER_ZERO,
    T_CONTROL, T_HINT, T_PEDALS, T_GAS, T_BRAKE, T_LINK, T_NO_TX, T_SETUP_BTN, T_SETUP_TITLE, T_DONE,
    T_OUTPUT, T_KIND_SERIAL, T_KIND_PPM, T_PROTO_TITLE, T_RX_NUM, T_FINE, T_REVERSE, T_REV_STEER, T_REV_THR,
    T_BIND, T_BINDING_FMT, T_UNKNOWN_FMT, T_PLUG, T_BUTTON_FMT, T_LIMIT_FMT, T_SUB_ELRS, T_SUB_MULTI_FMT,
    T_SUB_PPM, T_TX_SERIAL, T_TX_PPM, T_RX_FMT, T_DIAL, T_NO_TELEM, T_LINKED, T_CAR_OFF, T_CH_FMT,
    T_HINT_ELRS, T_HINT_SERIAL, T_HINT_PPM, T_LANG, T_POWER, T_SPEED, T_ENGINE_ON, T_ENGINE_OFF, T_PRESS_START,
    T_N_STOP, T_N_PEDALS, T_N_ENGINE, T_STATUS, T_WHEEL, T_NO_LINK, T_DASH_A, T_DASH_B, T_CAP_SPEED, T_CAP_POWER, T_CAP_POWER10, T_TAB_DRIVE, T_TOP_SPEED, T_TOP_HINT, T_FFB, T_FFB_HINT, T_FLIP, T_FLIP_BTN, T_FLIP_HINT, T_WIRE_ONE, T_WIRE_TWO, T_HINT_ELRS2, T_VOL, T_SOUND, T_SOUND_ROAD, T_SOUND_RALLY, T_SOUND_M4, T_TAB_CAR, T_CAR_PICK, T_CAR_FMT, T_RENAME, T_CAR_HINT, T_TRIM, T_TRIM_ZERO, T_TRIM_L_FMT, T_TRIM_R_FMT, T_TRIM_RESET, T_TRIM_SET, T_TRIM_SAVE, T_TRIM_CANCEL, T_TRIM_HINT, T_TRIM_HOW, T_TAB_HANDLE, T_RANGE, T_RANGE_HINT, T_EXPO, T_EXPO_HINT, T_ENDS, T_ENDS_FMT, T_ENDS_HINT, T_ENDS_HOW, T_ENDS_RESET, T_ENDS_SAVE_L, T_ENDS_SAVE_R, T_SIDE_L_FMT, T_SIDE_R_FMT, T_THR, T_THR_FMT, T_THR_SET, T_THR_HINT, T_THR_HOW, T_THR_LIVE_F, T_THR_LIVE_R, T_THR_LIVE_N, T_SAVED_FMT, T_KIND_REMOTE, T_SUB_REMOTE, T_TX_REMOTE, T_NO_DAC, T_HINT_REMOTE, T_STEER_DB, T_STEER_DB_FMT, T_STEER_DB_SET, T_STEER_DB_HINT, T_STEER_DB_HOW, T_WHEEL_PICK, T_WHEEL_AUTO, T_WHEEL_HINT, T_WHEEL_OTHER_FMT, T_T300_BOOT, T_WIFI_SET, T_WIFI_PICK, T_WIFI_SCAN, T_WIFI_SCANNING, T_WIFI_NONE, T_WIFI_PASS_FMT, T_CANCEL, T_WIFI_UNSET, T_WIFI_CONNECTING_FMT, T_WIFI_FAILED_FMT, T_WIFI_BADPASS_FMT, T_WIFI_NOAP_FMT, T_WIFI_UP_FMT, T_WIFI_NO_C6, T_SRV_UP, T_SRV_DOWN, T_SRV_UNSET, T_SRV_FINDING, T_SRV_NOTFOUND, T_SRV_PENDING_FMT, T_SRV_ADDR, T_SRV_ADDR_TITLE, T_BIND_OPEN, T_BIND_TITLE, T_BIND_CHANGE, T_BIND_INPUT, T_BIND_STATION_FMT, T_BIND_PHRASE_FMT, T_BIND_NONE, T_BIND_TX_OK, T_BIND_TX_OLD, T_BIND_TX_UNKNOWN, T_BIND_CAR_FMT, T_BIND_NOCAR, T_BIND_OFFLINE, T_BIND_WORKING_FMT, T_BIND_OK_FMT, T_BIND_FAIL_FMT, T_ONLINE, T_OFFLINE, T_BACK, T_LAP_FMT, T_POS_FMT, T_LAST, T_BEST, T_WIFI_HINT, T_DRIVE_MODE, T_COUNT
};

// The current language's string.
const char *ui_tr(int id);
// Sets a label to a text id and re-sets it when the language changes.
lv_obj_t *ui_track(lv_obj_t *l, int id);

// ---- helpers ---------------------------------------------------------------
static inline lv_color_t hex(uint32_t c) {
    return lv_color_hex(c);
}

static inline void set_text(lv_obj_t *l, const char *t) {
    if (strcmp(lv_label_get_text(l), t) != 0) {
        lv_label_set_text(l, t);
    }
}

static inline lv_obj_t *label(lv_obj_t *parent, const lv_font_t *font, uint32_t color, const char *text) {
    lv_obj_t *l = lv_label_create(parent);
    lv_obj_set_style_text_font(l, font, 0);
    lv_obj_set_style_text_color(l, hex(color), 0);
    lv_label_set_text(l, text);
    return l;
}

// Forward amber -> red, reverse cyan -> blue (theme::throttle_color).
static inline lv_color_t throttle_color(float v) {
    float t = fabsf(v);
    if (t > 1.0f) {
        t = 1.0f;
    }
    lv_opa_t mix = (lv_opa_t)(t * 255.0f);
    return v >= 0 ? lv_color_mix(hex(C_RED), hex(C_AMBER), mix) : lv_color_mix(hex(C_BLUE), hex(C_CYAN), mix);
}
