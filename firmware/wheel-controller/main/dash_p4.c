#include "dash_p4.h"

#include "sdkconfig.h"


#include <stdio.h>

#include "esp_log.h"
#include "crsf.h"
#include "esp_timer.h"
#include "net.h"
#include "radio.h"
#include "ui_p4.h"

static const char *TAG = "dash";

#define DASHES 2
#define TOAST_US 1500000
#define PI_F 3.14159265f

static const char *const GEAR_NAMES[5] = {"R", "N", "1", "2", "3"};

// ---- images (design/render/build_assets.py) ---------------------------------

#define EMBED(name) \
    extern const uint8_t _binary_##name##_bin_start[]; \
    extern const uint8_t _binary_##name##_bin_end[]
EMBED(a_bg);
EMBED(a_arc);
EMBED(a_tip);
EMBED(b_bg);
EMBED(b_needle);
EMBED(b_wheel);

static lv_image_dsc_t image(const uint8_t *start, const uint8_t *end, int w, int h, lv_color_format_t cf) {
    int bpp = cf == LV_COLOR_FORMAT_RGB565 ? 2 : 4;
    return (lv_image_dsc_t){
        .header = {.magic = LV_IMAGE_HEADER_MAGIC, .cf = cf, .w = w, .h = h, .stride = w * bpp},
        .data_size = (uint32_t)(end - start),
        .data = start,
    };
}

#define IMAGE(name, w, h, cf) image(_binary_##name##_bin_start, _binary_##name##_bin_end, w, h, cf)

static lv_image_dsc_t s_a_bg, s_a_arc, s_a_tip, s_b_bg, s_b_needle, s_b_wheel;

// ---- helpers -----------------------------------------------------------------

typedef struct {
    lv_obj_t *root;
    void (*show)(const dash_values_t *v);
} dash_t;

static dash_t s_dash[DASHES];
static int s_cur;
static lv_obj_t *s_dot[DASHES], *s_toast;
static int64_t s_toast_at = -1;

static int pct(float v) {
    return (int)lroundf(fabsf(v) * 100.0f);
}

static int kmh(const dash_values_t *v) {
    return (int)lroundf(fminf(fabsf(v->speed), 1.0f) * v->top_kmh);
}

// Concept angles: degrees clockwise from 12 o'clock.
static void polar(int cx, int cy, float r, float deg, float *x, float *y) {
    float a = (deg - 90.0f) * PI_F / 180.0f;
    *x = cx + r * cosf(a);
    *y = cy + r * sinf(a);
}

static lv_obj_t *root(lv_obj_t *scr, const lv_image_dsc_t *bg) {
    lv_obj_t *r = lv_image_create(scr);
    lv_image_set_src(r, bg);
    lv_obj_set_pos(r, 0, 0);
    // Not clickable, so a swipe anywhere reaches the screen's gesture.
    lv_obj_remove_flag(r, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_remove_flag(r, LV_OBJ_FLAG_SCROLLABLE);
    return r;
}

static lv_obj_t *box(lv_obj_t *par, int x, int y, int w, int h, int radius, uint32_t color) {
    lv_obj_t *o = lv_obj_create(par);
    lv_obj_remove_style_all(o);
    lv_obj_set_pos(o, x, y);
    lv_obj_set_size(o, w, h);
    lv_obj_set_style_radius(o, radius, 0);
    lv_obj_set_style_bg_color(o, hex(color), 0);
    lv_obj_set_style_bg_opa(o, LV_OPA_COVER, 0);
    lv_obj_remove_flag(o, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_remove_flag(o, LV_OBJ_FLAG_SCROLLABLE);
    return o;
}

// A label whose text baseline sits at y, like SVG text: centred on cx, or
// left-aligned from x when align is LV_TEXT_ALIGN_LEFT.
static lv_obj_t *text_at(lv_obj_t *par, const lv_font_t *font, uint32_t color, int x, int baseline, int w,
                         lv_text_align_t align) {
    lv_obj_t *l = label(par, font, color, "");
    lv_obj_set_width(l, w);
    lv_obj_set_style_text_align(l, align, 0);
    int top = baseline - (font->line_height - font->base_line);
    lv_obj_set_pos(l, align == LV_TEXT_ALIGN_CENTER ? x - w / 2 : x, top);
    return l;
}

static void set_number(lv_obj_t *l, int n) {
    char buf[12];
    snprintf(buf, sizeof(buf), "%d", n);
    set_text(l, buf);
}

static lv_obj_t *line(lv_obj_t *par, int width, uint32_t color, lv_opa_t opa) {
    lv_obj_t *l = lv_line_create(par);
    lv_obj_set_pos(l, 0, 0);
    lv_obj_set_style_line_width(l, width, 0);
    lv_obj_set_style_line_color(l, hex(color), 0);
    lv_obj_set_style_line_opa(l, opa, 0);
    lv_obj_set_style_line_rounded(l, true, 0);
    lv_obj_remove_flag(l, LV_OBJ_FLAG_CLICKABLE);
    return l;
}

static void visible(lv_obj_t *o, bool on) {
    if (on) {
        lv_obj_remove_flag(o, LV_OBJ_FLAG_HIDDEN);
    } else {
        lv_obj_add_flag(o, LV_OBJ_FLAG_HIDDEN);
    }
}

// ---- A: obsidian -------------------------------------------------------------
// One speed dial, a slim power bar, a gear column and a top-down car whose
// front wheels and predicted path follow the steering.

#define A_CX 512
#define A_CY 318
#define A_R 222
#define A_GX 920
#define A_GY0 170
#define A_GSTEP 64
#define A_CAR_Y 532
#define A_PATH_PTS 9
#define A_PATH_SEGS 4

static struct {
    lv_obj_t *arc, *tip, *speed, *caption, *msg, *bar, *cap, *power, *pill, *gear[5], *wheel[2], *tick[11];
    int top_kmh;
    lv_obj_t *path[2][A_PATH_SEGS];
    lv_point_precise_t pts[2][A_PATH_PTS];
    int gi;
    bool rev;
} s_a = {.gi = -1};

static void a_build(lv_obj_t *r) {
    // The lit arc: the pre-rendered gradient and glow as the indicator's
    // texture, revealed up to the speed. The track is in the background.
    lv_obj_t *a = lv_arc_create(r);
    lv_obj_set_size(a, 476, 476);
    lv_obj_set_pos(a, A_CX - 238, A_CY - 238);
    lv_arc_set_bg_angles(a, 135, 45);
    lv_arc_set_range(a, 0, 1000);
    lv_arc_set_value(a, 0);
    lv_obj_remove_style(a, NULL, LV_PART_KNOB);
    lv_obj_remove_flag(a, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_arc_opa(a, LV_OPA_TRANSP, LV_PART_MAIN);
    lv_obj_set_style_arc_width(a, 32, LV_PART_INDICATOR);
    lv_obj_set_style_arc_rounded(a, false, LV_PART_INDICATOR);
    lv_obj_set_style_arc_image_src(a, &s_a_arc, LV_PART_INDICATOR);
    s_a.arc = a;
    s_a.tip = lv_image_create(r);
    lv_image_set_src(s_a.tip, &s_a_tip);

    // The dial's numbers in km/h, from the car's top speed.
    for (int i = 0; i <= 10; i++) {
        float x, y;
        polar(A_CX, A_CY, A_R + 56, -135.0f + i * 27.0f, &x, &y);
        s_a.tick[i] = text_at(r, &saira_l_15, 0x5f7184, (int)lroundf(x), (int)lroundf(y) + 5, 60, LV_TEXT_ALIGN_CENTER);
    }
    s_a.speed = text_at(r, &saira_thin_132, 0xf2f6fa, A_CX, A_CY + 38, 420, LV_TEXT_ALIGN_CENTER);
    // Under the number: its caption, or a notice while driving.
    s_a.caption = text_at(r, &cjk_20, 0x56697d, A_CX, A_CY + 80, 400, LV_TEXT_ALIGN_CENTER);
    lv_obj_set_style_text_letter_space(s_a.caption, 4, 0);
    // With the engine off the notice takes the number's place.
    s_a.msg = text_at(r, &cjk_32, C_DIM, A_CX, A_CY + 12, 400, LV_TEXT_ALIGN_CENTER);

    lv_obj_t *pc = ui_track(text_at(r, &cjk_14, 0x56697d, 92, 140, 80, LV_TEXT_ALIGN_LEFT), T_CAP_POWER);
    lv_obj_set_style_text_letter_space(pc, 4, 0);
    s_a.bar = lv_bar_create(r);
    lv_obj_set_pos(s_a.bar, 96, 160);
    lv_obj_set_size(s_a.bar, 8, 300);
    lv_bar_set_range(s_a.bar, 0, 100);
    lv_obj_set_style_bg_opa(s_a.bar, LV_OPA_TRANSP, LV_PART_MAIN);
    lv_obj_set_style_radius(s_a.bar, 4, LV_PART_INDICATOR);
    lv_obj_set_style_bg_color(s_a.bar, hex(0xff3d5a), LV_PART_INDICATOR);
    lv_obj_set_style_bg_grad_color(s_a.bar, hex(0xff9a3c), LV_PART_INDICATOR);
    lv_obj_set_style_bg_grad_dir(s_a.bar, LV_GRAD_DIR_VER, LV_PART_INDICATOR);
    lv_obj_set_style_shadow_width(s_a.bar, 14, LV_PART_INDICATOR);
    lv_obj_set_style_shadow_color(s_a.bar, hex(0xff5a4a), LV_PART_INDICATOR);
    lv_obj_set_style_shadow_opa(s_a.bar, LV_OPA_50, LV_PART_INDICATOR);
    lv_obj_remove_flag(s_a.bar, LV_OBJ_FLAG_CLICKABLE);
    s_a.cap = box(r, 88, 0, 24, 2, 0, 0xff3d5a);
    s_a.power = text_at(r, &saira_xl_30, 0xe8edf2, 100, 500, 100, LV_TEXT_ALIGN_CENTER);

    s_a.pill = box(r, A_GX - 34, A_GY0 - 26, 68, 52, 26, 0x0f2233);
    lv_obj_set_style_border_width(s_a.pill, 2, 0);
    lv_obj_set_style_shadow_width(s_a.pill, 18, 0);
    lv_obj_set_style_shadow_opa(s_a.pill, LV_OPA_50, 0);
    for (int i = 0; i < 5; i++) {
        s_a.gear[i] = text_at(r, &saira_l_30, 0x2f3c4a, A_GX, A_GY0 + i * A_GSTEP + 12, 60, LV_TEXT_ALIGN_CENTER);
        lv_label_set_text(s_a.gear[i], GEAR_NAMES[i]);
    }

    // The path: each side a few segments fading out ahead of the car.
    static const lv_opa_t fade[A_PATH_SEGS] = {230, 160, 100, 45};
    for (int side = 0; side < 2; side++) {
        for (int k = 0; k < A_PATH_SEGS; k++) {
            s_a.path[side][k] = line(r, 3, 0x29d3ff, fade[k]);
        }
    }
    for (int side = 0; side < 2; side++) {
        lv_obj_t *w = box(r, A_CX + (side ? 21 : -21) - 3, A_CAR_Y - 18 - 8, 7, 16, 3, 0x9fb4c8);
        lv_obj_set_style_transform_pivot_x(w, 3, 0);
        lv_obj_set_style_transform_pivot_y(w, 8, 0);
        s_a.wheel[side] = w;
    }
}

static void a_show(const dash_values_t *v) {
    if (v->top_kmh != s_a.top_kmh) {
        s_a.top_kmh = v->top_kmh;
        for (int i = 0; i <= 10; i++) {
            set_number(s_a.tick[i], (int)lroundf(v->top_kmh * i / 10.0f));
        }
    }
    int sp = v->on ? kmh(v) : 0;
    float sf = v->on ? fminf(fabsf(v->speed), 1.0f) : 0.0f;
    lv_arc_set_value(s_a.arc, (int)lroundf(sf * 1000.0f));
    visible(s_a.arc, sf > 0.003f);
    float tx, ty;
    polar(A_CX, A_CY, A_R, -135.0f + 270.0f * sf, &tx, &ty);
    lv_obj_set_pos(s_a.tip, (int)lroundf(tx) - 24, (int)lroundf(ty) - 24);
    visible(s_a.tip, v->on);
    set_number(s_a.speed, sp);
    lv_obj_set_style_text_color(s_a.speed, hex(v->speed < 0 ? 0x7fdcff : 0xf2f6fa), 0);
    bool big = !v->on && v->notice;
    visible(s_a.speed, !big);
    visible(s_a.msg, big);
    if (big) {
        set_text(s_a.msg, v->notice);
        lv_obj_set_style_text_color(s_a.msg, hex(v->notice_color == C_DIM ? 0x8fa3b8 : v->notice_color), 0);
    }
    bool small = v->on && v->notice;
    set_text(s_a.caption, small ? v->notice : (big ? "" : ui_tr(T_CAP_SPEED)));
    lv_obj_set_style_text_color(s_a.caption, hex(small ? v->notice_color : 0x56697d), 0);

    int pw = v->on ? pct(v->power) : 0;
    lv_bar_set_value(s_a.bar, pw, LV_ANIM_OFF);
    set_number(s_a.power, pw);
    bool cap_on = v->on && v->cap > 0.0f && v->cap < 0.999f;
    visible(s_a.cap, cap_on);
    lv_obj_set_y(s_a.cap, 460 - (int)lroundf(300.0f * v->cap) - 1);

    int gi = (int)v->gear - GEAR_R;
    bool rev = v->gear == GEAR_R;
    if (gi != s_a.gi || rev != s_a.rev) { // the pill's glow is costly to redraw
        s_a.gi = gi;
        s_a.rev = rev;
        lv_obj_set_y(s_a.pill, A_GY0 + gi * A_GSTEP - 26);
        uint32_t c = rev ? 0xffb23c : 0x29d3ff;
        lv_obj_set_style_border_color(s_a.pill, hex(c), 0);
        lv_obj_set_style_shadow_color(s_a.pill, hex(c), 0);
        for (int i = 0; i < 5; i++) {
            lv_obj_set_style_text_color(s_a.gear[i], hex(i == gi ? (rev ? 0xffd08a : 0xeafcff) : 0x2f3c4a), 0);
        }
    }

    float st = v->steer;
    for (int side = 0; side < 2; side++) {
        lv_obj_set_style_transform_rotation(s_a.wheel[side], (int)lroundf(st * 320.0f), 0);
        lv_obj_set_style_opa(s_a.wheel[side], v->on ? LV_OPA_COVER : LV_OPA_40, 0);
        // Quadratic curve from the car's front corner, bending with steering.
        float x0 = A_CX + (side ? 17 : -17), y0 = A_CAR_Y - 32, len = 74;
        float ex = x0 + st * 58.0f, ey = y0 - len + fabsf(st) * 14.0f, qy = y0 - len * 0.6f;
        for (int i = 0; i < A_PATH_PTS; i++) {
            float t = (float)i / (A_PATH_PTS - 1), u = 1.0f - t;
            s_a.pts[side][i].x = u * u * x0 + 2 * u * t * x0 + t * t * ex;
            s_a.pts[side][i].y = u * u * y0 + 2 * u * t * qy + t * t * ey;
        }
        for (int k = 0; k < A_PATH_SEGS; k++) {
            int n = (A_PATH_PTS - 1) / A_PATH_SEGS;
            lv_line_set_points(s_a.path[side][k], &s_a.pts[side][k * n], n + 1);
            visible(s_a.path[side][k], v->on);
        }
    }
}

// ---- B: carbon ---------------------------------------------------------------
// A big power dial with a needle and the gear's red zone, speed in digits,
// shift lights, and steering on the two wings plus a turning wheel icon.

#define B_CX 512
#define B_CY 280
#define B_R 236
#define B_LEDS 12
#define B_WHEEL_X 120
#define B_WHEEL_Y 530

static struct {
    lv_obj_t *red, *needle, *gear, *speed, *msg, *led[B_LEDS], *wing[2][2], *wheel, *angle;
    lv_point_precise_t wing_pts[2][3];
    int lit;
} s_b = {.lit = -1};

// The wings from the middle outward: (290,430) (250,470) (0,470) and mirrored.
static const float WING[3][2] = {{290, 430}, {250, 470}, {0, 470}};
#define WING_LEN (56.57f + 250.0f)

static uint32_t led_color(int i) {
    return i < 6 ? 0x2ee86b : (i < 10 ? 0xffcc1e : 0xff1e2d);
}

static void b_build(lv_obj_t *r) {
    // The gear's unusable span: a red band just inside the ticks.
    lv_obj_t *a = lv_arc_create(r);
    lv_obj_set_size(a, 2 * (B_R - 9), 2 * (B_R - 9));
    lv_obj_set_pos(a, B_CX - (B_R - 9), B_CY - (B_R - 9));
    lv_obj_remove_style(a, NULL, LV_PART_KNOB);
    lv_obj_remove_flag(a, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_arc_width(a, 18, LV_PART_MAIN);
    lv_obj_set_style_arc_color(a, hex(0xff1e2d), LV_PART_MAIN);
    lv_obj_set_style_arc_opa(a, 217, LV_PART_MAIN);
    lv_obj_set_style_arc_rounded(a, false, LV_PART_MAIN);
    lv_obj_set_style_arc_opa(a, LV_OPA_TRANSP, LV_PART_INDICATOR);
    s_b.red = a;

    ui_track(text_at(r, &cjk_14, 0x7b7f86, B_CX, B_CY - 92, 200, LV_TEXT_ALIGN_CENTER), T_CAP_POWER10);
    s_b.needle = lv_image_create(r);
    lv_image_set_src(s_b.needle, &s_b_needle);
    lv_obj_set_pos(s_b.needle, B_CX - 20, B_CY - 221);
    lv_image_set_pivot(s_b.needle, 20, 221);
    lv_obj_t *hub = box(r, B_CX - 44, B_CY - 44, 88, 88, LV_RADIUS_CIRCLE, 0x0b0b0c);
    lv_obj_set_style_border_color(hub, hex(0x2c2f34), 0);
    lv_obj_set_style_border_width(hub, 3, 0);
    s_b.gear = text_at(r, &barlow_58, 0xffffff, B_CX, B_CY + 20, 120, LV_TEXT_ALIGN_CENTER);
    s_b.speed = text_at(r, &barlow_64, 0xffffff, B_CX, B_CY + 140, 200, LV_TEXT_ALIGN_CENTER);
    lv_obj_t *cap = ui_track(text_at(r, &cjk_14, 0x7b7f86, B_CX, B_CY + 166, 200, LV_TEXT_ALIGN_CENTER), T_CAP_SPEED);
    lv_obj_set_style_text_letter_space(cap, 4, 0);

    for (int i = 0; i < B_LEDS; i++) {
        lv_obj_t *l = box(r, B_CX - 6 * 34 + i * 34 + 17 - 9, 22 - 9, 18, 18, LV_RADIUS_CIRCLE, led_color(i));
        lv_obj_set_style_shadow_width(l, 14, 0);
        lv_obj_set_style_shadow_color(l, hex(led_color(i)), 0);
        lv_obj_set_style_shadow_opa(l, LV_OPA_70, 0);
        lv_obj_add_flag(l, LV_OBJ_FLAG_HIDDEN);
        s_b.led[i] = l;
    }
    for (int side = 0; side < 2; side++) {
        s_b.wing[side][0] = line(r, 10, 0xff1e2d, LV_OPA_30); // glow
        s_b.wing[side][1] = line(r, 4, 0xff1e2d, LV_OPA_COVER);
        lv_obj_set_style_line_rounded(s_b.wing[side][0], false, 0);
        lv_obj_set_style_line_rounded(s_b.wing[side][1], false, 0);
    }
    s_b.wheel = lv_image_create(r);
    lv_image_set_src(s_b.wheel, &s_b_wheel);
    lv_obj_set_pos(s_b.wheel, B_WHEEL_X - 40, B_WHEEL_Y - 40);
    lv_image_set_pivot(s_b.wheel, 40, 40);
    s_b.angle = text_at(r, &barlow_28, 0xd8d9db, B_WHEEL_X + 48, B_WHEEL_Y + 10, 120, LV_TEXT_ALIGN_LEFT);
    s_b.msg = text_at(r, &cjk_24, C_DIM, B_CX, 562, 500, LV_TEXT_ALIGN_CENTER);
}

// The first len pixels of a wing as a polyline; returns the point count.
static int wing_points(int side, float len, lv_point_precise_t *out) {
    float seg1 = 56.57f;
    int n = 0;
    for (int i = 0; i < 3; i++) {
        float x = WING[i][0], y = WING[i][1];
        if (i == 1 && len < seg1) {
            float t = len / seg1;
            x = WING[0][0] + (WING[1][0] - WING[0][0]) * t;
            y = WING[0][1] + (WING[1][1] - WING[0][1]) * t;
        } else if (i == 2) {
            if (len <= seg1) {
                break;
            }
            x = WING[1][0] - (len - seg1);
        }
        out[n].x = side ? 1024.0f - x : x;
        out[n].y = y;
        n++;
        if (i == 1 && len < seg1) {
            break;
        }
    }
    return n;
}

static void b_show(const dash_values_t *v) {
    float pw = v->on ? fminf(v->power, 1.0f) : 0.0f;
    lv_image_set_rotation(s_b.needle, (int)lroundf((-120.0f + 240.0f * pw) * 10.0f));
    bool cap_on = v->on && v->cap > 0.0f && v->cap < 0.999f;
    visible(s_b.red, cap_on);
    if (cap_on) {
        int start = (int)lroundf(-210.0f + 240.0f * v->cap);
        lv_arc_set_bg_angles(s_b.red, (start + 360) % 360, 30);
    }
    set_text(s_b.gear, GEAR_NAMES[(int)v->gear - GEAR_R]);
    lv_obj_set_style_text_color(s_b.gear, hex(!v->on ? 0x3a3c40 : (v->gear == GEAR_R ? 0xffb23c : 0xffffff)), 0);
    set_number(s_b.speed, v->on ? kmh(v) : 0);
    lv_obj_set_style_text_color(s_b.speed, hex(v->on ? 0xffffff : 0x3a3c40), 0);
    set_text(s_b.msg, v->notice ? v->notice : "");
    lv_obj_set_style_text_color(s_b.msg, hex(v->notice_color == C_DIM ? 0x9a9ea5 : v->notice_color), 0);

    int lit = (int)lroundf(pw * B_LEDS);
    if (lit != s_b.lit) {
        s_b.lit = lit;
        for (int i = 0; i < B_LEDS; i++) {
            visible(s_b.led[i], i < lit);
        }
    }

    float st = v->on ? v->steer : 0.0f;
    for (int side = 0; side < 2; side++) {
        bool active = side ? st > 0.0f : st < 0.0f;
        float len = active ? fabsf(st) * WING_LEN : 0.0f;
        int n = len > 1.0f ? wing_points(side, len, s_b.wing_pts[side]) : 0;
        for (int k = 0; k < 2; k++) {
            lv_line_set_points(s_b.wing[side][k], s_b.wing_pts[side], n);
            visible(s_b.wing[side][k], n >= 2);
        }
    }
    lv_image_set_rotation(s_b.wheel, (int)lroundf(v->steer * 1350.0f));
    char buf[24];
    int deg = (int)lroundf(v->steer * 135.0f);
    if (deg == 0) {
        snprintf(buf, sizeof(buf), "0°");
    } else {
        snprintf(buf, sizeof(buf), "%s %d°", deg < 0 ? "L" : "R", deg < 0 ? -deg : deg);
    }
    set_text(s_b.angle, buf);
}

// ---- over both: the car's battery and its laps (top left) ------------------
// The battery comes from the car through the ELRS link (CRSF battery telemetry), so it shows without WiFi; the
// laps come from the venue server (net_info).

static struct {
    lv_obj_t *batt, *batt_fill, *batt_nub, *batt_pct, *batt_v, *lap, *times;
    lv_obj_t *mode_icon[MODE_COUNT], *mode_txt; // the driving mode, after the battery
    int64_t at;
} s_ov;

// The driving mode's icon (radio.h car_mode), switched in the setup's car tab: a chequered flag for RACE, a
// curved arrow for DRIFT. Each is a 28 x 28 group at x, y.
#define MODE_X 236
#define MODE_Y 19
#define C_MODE_RACE 0x00d4ff
#define C_MODE_DRIFT 0xffb224

static lv_obj_t *icon_group(lv_obj_t *scr) {
    lv_obj_t *g = lv_obj_create(scr);
    lv_obj_remove_style_all(g);
    lv_obj_set_pos(g, MODE_X, MODE_Y);
    lv_obj_set_size(g, 28, 28);
    lv_obj_remove_flag(g, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_remove_flag(g, LV_OBJ_FLAG_SCROLLABLE);
    return g;
}

static lv_obj_t *race_icon(lv_obj_t *scr) {
    lv_obj_t *g = icon_group(scr);
    box(g, 3, 1, 2, 26, 1, C_MODE_RACE); // the pole
    for (int r = 0; r < 3; r++) {
        for (int c = 0; c < 4; c++) {
            box(g, 5 + c * 5, 2 + r * 5, 5, 5, 0, (r + c) % 2 ? 0x1d2633 : C_MODE_RACE);
        }
    }
    return g;
}

static lv_obj_t *drift_icon(lv_obj_t *scr) {
    lv_obj_t *g = icon_group(scr);
    // Three quarters of a circle, clockwise from lower left round to lower right, and the arrowhead at its end
    lv_obj_t *a = lv_arc_create(g);
    lv_obj_set_pos(a, 1, 1);
    lv_obj_set_size(a, 26, 26);
    lv_obj_remove_style(a, NULL, LV_PART_KNOB);
    lv_obj_remove_flag(a, LV_OBJ_FLAG_CLICKABLE);
    lv_arc_set_bg_angles(a, 150, 50);
    lv_obj_set_style_arc_width(a, 3, LV_PART_MAIN);
    lv_obj_set_style_arc_color(a, hex(C_MODE_DRIFT), LV_PART_MAIN);
    lv_obj_set_style_arc_rounded(a, true, LV_PART_MAIN);
    lv_obj_set_style_arc_opa(a, LV_OPA_TRANSP, LV_PART_INDICATOR);
    lv_obj_set_style_pad_all(a, 0, 0);
    static lv_point_precise_t head[3] = {{25, 25}, {18, 25}, {20, 19}};
    lv_obj_t *l = lv_line_create(g);
    lv_line_set_points(l, head, 3);
    lv_obj_set_style_line_width(l, 3, 0);
    lv_obj_set_style_line_color(l, hex(C_MODE_DRIFT), 0);
    lv_obj_set_style_line_rounded(l, true, 0);
    return g;
}

static void lap_text(char *out, size_t n, int ms) {
    if (ms <= 0) {
        snprintf(out, n, "--");
    } else if (ms < 60000) {
        snprintf(out, n, "%d.%03d", ms / 1000, ms % 1000);
    } else {
        snprintf(out, n, "%d:%02d.%03d", ms / 60000, ms / 1000 % 60, ms % 1000);
    }
}

static void ov_build(lv_obj_t *scr) {
    lv_obj_t *b = box(scr, 24, 22, 44, 22, 4, 0x000000);
    lv_obj_set_style_bg_opa(b, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_width(b, 2, 0);
    lv_obj_set_style_border_color(b, hex(0x8fa3b8), 0);
    s_ov.batt = b;
    s_ov.batt_nub = box(scr, 68, 29, 4, 8, 1, 0x8fa3b8);
    s_ov.batt_fill = box(scr, 28, 26, 36, 14, 2, 0x2ee88a);
    s_ov.batt_pct = text_at(scr, &cjk_24, 0xe8edf2, 84, 42, 80, LV_TEXT_ALIGN_LEFT);
    s_ov.batt_v = text_at(scr, &cjk_16, 0x8fa3b8, 150, 40, 80, LV_TEXT_ALIGN_LEFT);
    s_ov.mode_icon[MODE_RACE] = race_icon(scr);
    s_ov.mode_icon[MODE_DRIFT] = drift_icon(scr);
    s_ov.mode_txt = text_at(scr, &cjk_16, C_MODE_RACE, MODE_X + 34, 40, 80, LV_TEXT_ALIGN_LEFT);
    s_ov.lap = text_at(scr, &cjk_20, 0xe8edf2, 24, 82, 280, LV_TEXT_ALIGN_LEFT);
    s_ov.times = text_at(scr, &cjk_16, 0x8fa3b8, 24, 108, 280, LV_TEXT_ALIGN_LEFT);
}

static void ov_show(void) {
    int64_t now = esp_timer_get_time();
    if (now - s_ov.at < 250000) {
        return;
    }
    s_ov.at = now;
    crsf_status_t cs = crsf_status();
    bool bon = cs.batt && cs.vbat > 0.5f;
    visible(s_ov.batt, bon);
    visible(s_ov.batt_nub, bon);
    visible(s_ov.batt_fill, bon);
    visible(s_ov.batt_pct, bon);
    visible(s_ov.batt_v, bon);
    if (bon) {
        int p = cs.bat_pct < 0 ? 0 : cs.bat_pct > 100 ? 100 : cs.bat_pct;
        uint32_t c = p < 15 ? 0xff3a34 : p < 30 ? 0xffb224 : 0x2ee88a;
        lv_obj_set_width(s_ov.batt_fill, p * 36 / 100 < 2 ? 2 : p * 36 / 100);
        lv_obj_set_style_bg_color(s_ov.batt_fill, hex(c), 0);
        char buf[24];
        snprintf(buf, sizeof buf, "%d%%", p);
        set_text(s_ov.batt_pct, buf);
        lv_obj_set_style_text_color(s_ov.batt_pct, hex(p < 15 ? 0xff3a34 : 0xe8edf2), 0);
        snprintf(buf, sizeof buf, "%.1fV", cs.vbat);
        set_text(s_ov.batt_v, buf);
    }
    drive_mode_t m = car_mode();
    for (int i = 0; i < MODE_COUNT; i++) {
        visible(s_ov.mode_icon[i], m == (drive_mode_t)i);
    }
    set_text(s_ov.mode_txt, car_mode_name(m));
    lv_obj_set_style_text_color(s_ov.mode_txt, hex(m == MODE_DRIFT ? C_MODE_DRIFT : C_MODE_RACE), 0);
    net_info_t in = net_info();
    bool lon = in.valid && in.has_race;
    visible(s_ov.lap, lon);
    visible(s_ov.times, lon);
    if (lon) {
        char buf[96], last[16], best[16];
        int k = snprintf(buf, sizeof buf, ui_tr(T_LAP_FMT), in.laps);
        if (in.pos > 0) {
            snprintf(buf + k, sizeof buf - k, "   ");
            k += 3;
            snprintf(buf + k, sizeof buf - k, ui_tr(T_POS_FMT), in.pos, in.of);
        }
        set_text(s_ov.lap, buf);
        lap_text(last, sizeof last, in.last_ms);
        lap_text(best, sizeof best, in.best_ms);
        snprintf(buf, sizeof buf, "%s %s   %s %s", ui_tr(T_LAST), last, ui_tr(T_BEST), best);
        set_text(s_ov.times, buf);
        // the session's best lap is this car's: purple, as on the big screen
        lv_obj_set_style_text_color(s_ov.times, hex(in.best_ms && in.best_ms == in.best_all_ms ? 0xb98cff : 0x8fa3b8), 0);
    }
}

// ---- the start lights (centre, over both) --------------------------------------
// While the car's session counts down to the green flag (net_go_us), five lamps
// come on one by one and the seconds left stand under them; the throttle is held
// all the while (control_hold_until). At the green flag the lamps turn green for
// a moment. The time is the P4's own, from when the server's countdown arrived.

#define LAMPS 5
#define LAMP_D 64
#define LAMP_GAP 24
#define LAMP_OFF 0x1b222c
#define LAMP_RED 0xff2a22
#define LAMP_GREEN 0x2ee88a
#define GO_SHOWN_US 1200000

static struct {
    lv_obj_t *panel, *lamp[LAMPS], *num, *go;
    int64_t green_us; // the green flag these lights count to, 0 = none
    int64_t from_us;  // when they came on, for the lamps' pace
    int state;        // what is drawn: -1 hidden, else lit * 100 + seconds, 999 = GO
} s_lights = {.state = -1};

static void lights_build(lv_obj_t *scr) {
    int w = LAMPS * LAMP_D + (LAMPS - 1) * LAMP_GAP + 2 * 40;
    lv_obj_t *p = box(scr, 512 - w / 2, 150, w, 316, 28, 0x05070b);
    lv_obj_set_style_bg_opa(p, LV_OPA_90, 0);
    lv_obj_set_style_border_width(p, 2, 0);
    lv_obj_set_style_border_color(p, hex(0x2a3442), 0);
    s_lights.panel = p;
    for (int i = 0; i < LAMPS; i++) {
        s_lights.lamp[i] = box(p, 40 + i * (LAMP_D + LAMP_GAP), 36, LAMP_D, LAMP_D, LV_RADIUS_CIRCLE, LAMP_OFF);
    }
    s_lights.num = text_at(p, &saira_thin_132, 0xe8edf2, w / 2, 262, 240, LV_TEXT_ALIGN_CENTER);
    s_lights.go = text_at(p, &cjk_32, LAMP_GREEN, w / 2, 222, 240, LV_TEXT_ALIGN_CENTER);
    set_text(s_lights.go, "GO");
    visible(p, false);
}

static void lights_show(void) {
    int64_t now = esp_timer_get_time(), go = net_go_us();
    if (go > now) {
        if (!s_lights.green_us) {
            s_lights.from_us = now;
        }
        s_lights.green_us = go;
    } else if (s_lights.green_us > now) {
        s_lights.green_us = 0; // the start was called off
    } else if (s_lights.green_us && now - s_lights.green_us > GO_SHOWN_US) {
        s_lights.green_us = 0;
    }
    int state = -1;
    if (s_lights.green_us > now) {
        int64_t total = s_lights.green_us - s_lights.from_us, left = s_lights.green_us - now;
        int lit = total > 0 ? (int)((total - left) * LAMPS / total) + 1 : LAMPS;
        state = (lit > LAMPS ? LAMPS : lit) * 100 + (int)((left + 999999) / 1000000);
    } else if (s_lights.green_us) {
        state = 999;
    }
    if (state == s_lights.state) {
        return;
    }
    s_lights.state = state;
    visible(s_lights.panel, state >= 0);
    if (state < 0) {
        return;
    }
    bool green = state == 999;
    for (int i = 0; i < LAMPS; i++) {
        lv_obj_set_style_bg_color(s_lights.lamp[i], hex(green ? LAMP_GREEN : i < state / 100 ? LAMP_RED : LAMP_OFF), 0);
    }
    visible(s_lights.num, !green);
    visible(s_lights.go, green);
    if (!green) {
        set_number(s_lights.num, state % 100);
    }
}

// ---- switching ---------------------------------------------------------------

static const int DASH_NAMES[DASHES] = {T_DASH_A, T_DASH_B};

static void select_dash(int i, bool toast) {
    s_cur = (i % DASHES + DASHES) % DASHES;
    for (int n = 0; n < DASHES; n++) {
        visible(s_dash[n].root, n == s_cur);
        lv_obj_set_style_bg_color(s_dot[n], hex(n == s_cur ? C_TEXT : C_FAINT), 0);
    }
    if (toast) {
        set_text(s_toast, ui_tr(DASH_NAMES[s_cur]));
        visible(s_toast, true);
        s_toast_at = esp_timer_get_time();
    }
}

static void on_gesture(lv_event_t *e) {
    lv_dir_t dir = lv_indev_get_gesture_dir(lv_indev_active());
    if (dir == LV_DIR_LEFT || dir == LV_DIR_RIGHT) {
        select_dash(s_cur + (dir == LV_DIR_LEFT ? 1 : -1), true);
        ui_dash_set(s_cur);
        ESP_LOGI(TAG, "dashboard %d", s_cur);
    }
}

void dash_build(lv_obj_t *scr) {
    s_a_bg = IMAGE(a_bg, 1024, 600, LV_COLOR_FORMAT_RGB565);
    s_a_arc = IMAGE(a_arc, 476, 476, LV_COLOR_FORMAT_ARGB8888);
    s_a_tip = IMAGE(a_tip, 48, 48, LV_COLOR_FORMAT_ARGB8888);
    s_b_bg = IMAGE(b_bg, 1024, 600, LV_COLOR_FORMAT_RGB565);
    s_b_needle = IMAGE(b_needle, 40, 262, LV_COLOR_FORMAT_ARGB8888);
    s_b_wheel = IMAGE(b_wheel, 80, 80, LV_COLOR_FORMAT_ARGB8888);

    s_dash[0] = (dash_t){.root = root(scr, &s_a_bg), .show = a_show};
    a_build(s_dash[0].root);
    s_dash[1] = (dash_t){.root = root(scr, &s_b_bg), .show = b_show};
    b_build(s_dash[1].root);

    for (int i = 0; i < DASHES; i++) {
        lv_obj_t *d = box(scr, 512 - DASHES * 10 + i * 20 + 5, 586, 8, 8, LV_RADIUS_CIRCLE, C_FAINT);
        s_dot[i] = d;
    }
    ov_build(scr);
    lights_build(scr);
    s_toast = text_at(scr, &cjk_32, C_TEXT, 512, 120, 300, LV_TEXT_ALIGN_CENTER);
    visible(s_toast, false);
    lv_obj_add_event_cb(scr, on_gesture, LV_EVENT_GESTURE, NULL);
    select_dash(ui_dash_get(), false);
}

void dash_show(const dash_values_t *v) {
    s_dash[s_cur].show(v);
    ov_show();
    lights_show();
    if (s_toast_at >= 0 && esp_timer_get_time() - s_toast_at > TOAST_US) {
        visible(s_toast, false);
        s_toast_at = -1;
    }
}
