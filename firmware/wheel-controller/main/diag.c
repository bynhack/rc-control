#include "diag.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "esp_attr.h"
#include "esp_memory_utils.h"
#include "esp_private/panic_internal.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "riscv/rvruntime-frames.h"

// The panic handler prints the crash on the serial port and restarts; at the
// venue nobody is reading that port. So the essentials go into memory that a
// restart leaves alone (not a power cut), and net.c sends them with the next
// hello. There is no core dump partition: the partition table cannot change
// over the air.
#define MAGIC 0x43524153u // "CRAS"
#define WORDS 20

typedef struct {
    uint32_t magic;
    uint32_t kind;  // panic_exception_t
    uint32_t cause; // mcause
    uint32_t pc, ra, sp, tval;
    char task[16];
    char why[40];
    uint32_t n;
    uint32_t code[WORDS]; // return addresses found on the stack, nearest first
} crash_t;

static RTC_NOINIT_ATTR crash_t s_crash;

void __real_esp_panic_handler(panic_info_t *info);
extern bool g_panic_abort; // esp_system: this panic is an abort() or a failed assert
extern int _text_start, _text_end, _iram_text_start, _iram_text_end;

// Program code, in flash or in RAM. (esp_ptr_executable() also takes the
// stack's own addresses on this chip, where code and data share the RAM.)
static bool in_code(uint32_t a) {
    return (a >= (uint32_t)(uintptr_t)&_text_start && a < (uint32_t)(uintptr_t)&_text_end) ||
           (a >= (uint32_t)(uintptr_t)&_iram_text_start && a < (uint32_t)(uintptr_t)&_iram_text_end);
}

// Linked in place of esp_panic_handler (CMakeLists.txt: --wrap). Runs with the
// system already broken: no heap, no locks, no printf.
void __wrap_esp_panic_handler(panic_info_t *info) {
    crash_t *c = &s_crash;
    const RvExcFrame *f = info->frame;
    c->kind = (uint32_t)info->exception;
    c->cause = c->pc = c->ra = c->sp = c->tval = c->n = 0;
    c->task[0] = c->why[0] = 0;
    if (f) {
        c->cause = f->mcause;
        c->pc = f->mepc;
        c->ra = f->ra;
        c->sp = f->sp;
        c->tval = f->mtval;
    }
    if (g_panic_abort) {
        // the frame is of the trap abort() raises on purpose; who called it is the first address on the stack
        c->kind = PANIC_EXCEPTION_ABORT;
        strlcpy(c->why, "abort or assert", sizeof c->why);
    } else if (info->reason) {
        strlcpy(c->why, info->reason, sizeof c->why);
    }
    TaskHandle_t t = xTaskGetCurrentTaskHandle();
    if (t) {
        strlcpy(c->task, pcTaskGetName(t), sizeof c->task);
    }
    // No frame pointers on RISC-V: take every word on the stack that points
    // into code. Some are stale, but the real call chain is among them.
    const uint32_t *sp = (const uint32_t *)(uintptr_t)c->sp;
    if (sp && esp_ptr_in_dram(sp) && ((uintptr_t)sp & 3) == 0) {
        for (int i = 0; i < 400 && c->n < WORDS && esp_ptr_in_dram(sp + i); i++) {
            if (in_code(sp[i])) {
                c->code[c->n++] = sp[i];
            }
        }
    }
    c->magic = MAGIC;
    __real_esp_panic_handler(info);
}

bool diag_crash(char *out, size_t size) {
    out[0] = 0;
    const crash_t *c = &s_crash;
    if (c->magic != MAGIC || c->n > WORDS) {
        return false;
    }
    static const char *const kinds[] = {"debug", "int-wdt", "task-wdt", "abort", "fault"};
    char task[sizeof c->task], why[sizeof c->why];
    memcpy(task, c->task, sizeof task);
    memcpy(why, c->why, sizeof why);
    task[sizeof task - 1] = why[sizeof why - 1] = 0;
    for (char *p = task; *p; p++) { // into JSON as it is: nothing that needs escaping
        if (*p < 0x20 || *p > 0x7e || *p == '"' || *p == '\\') {
            *p = '?';
        }
    }
    for (char *p = why; *p; p++) {
        if (*p < 0x20 || *p > 0x7e || *p == '"' || *p == '\\') {
            *p = '?';
        }
    }
    int n = snprintf(out, size, "%s task=%s cause=%lu pc=%08lx ra=%08lx tval=%08lx why=%s bt=",
                     c->kind < 5 ? kinds[c->kind] : "?", task, (unsigned long)c->cause, (unsigned long)c->pc,
                     (unsigned long)c->ra, (unsigned long)c->tval, why);
    for (uint32_t i = 0; i < c->n && n > 0 && (size_t)n + 10 < size; i++) {
        n += snprintf(out + n, size - n, "%s%08lx", i ? "," : "", (unsigned long)c->code[i]);
    }
    return true;
}

void diag_crash_reported(void) {
    s_crash.magic = 0;
}

void diag_crash_now(const char *how) {
    if (!strcmp(how, "fault")) {
        volatile uintptr_t nowhere = 4; // not a constant, or the compiler refuses the write
        *(volatile int *)nowhere = 1;
    }
    abort();
}
