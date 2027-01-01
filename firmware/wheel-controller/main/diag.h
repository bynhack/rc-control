#pragma once
// What went wrong last time, kept across a crash: where the program died
// and which task it was in. The server logs it with the next hello.
#include <stdbool.h>
#include <stddef.h>

// Writes the last crash as one line of text ("" when there was none since
// the last power-on or since it was reported). Returns whether there was one.
bool diag_crash(char *out, size_t size);
// The server has it: forget it, so one crash is reported once.
void diag_crash_reported(void);
// Bench: crashes on purpose ("abort" or "fault"), to check the record.
void diag_crash_now(const char *how);
