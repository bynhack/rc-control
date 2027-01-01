// The arch on the venue WiFi: sends its crossings to the server over MQTT.

#ifndef NET_H
#define NET_H

#include <stdbool.h>
#include <stdint.h>

typedef struct {
	uint32_t edges, frames, bad;
} net_stats_t;
typedef void (*net_stats_fn)(net_stats_t *out);

void net_start(net_stats_fn stats);  // does nothing more until a WiFi is set
void net_pass(int car, int64_t t_ms, int frames, int64_t span_ms);  // a crossing: never blocks
bool net_wanted(void);  // a venue WiFi is set
bool net_online(void);  // logged in to the server's broker

void net_print_id(void);
void net_console(const char *sub, const char *rest);  // the "net" command

#endif
