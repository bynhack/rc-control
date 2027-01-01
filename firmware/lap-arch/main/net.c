// The arch on the venue network (docs/platform-plan.md). Settings come over USB from the server's /provision page
// and live in NVS namespace "net"; joining without a login, and finding the server again, work as on the car
// (firmware/car/main/net.c, which this is cut down from).
//
//   rc/arch/{id}/pass  -> a crossing: {boot_id, seq, car, t_ms, frames, span_ms, sent_ms}
//   rc/dev/{id}/hello  -> on connect: kind, firmware, reset reason
//   rc/dev/{id}/state  -> every second: the arch's clock, receivers, crossings waiting
//   rc/dev/{id}/event  -> {ack, ok, done, msg}
//   rc/dev/{id}/cmd    <- {id, cmd: reboot}
//
// No crossing is lost to the network: each waits in RAM until the broker has acknowledged it, and goes again if it
// hasn't. The server drops repeats by boot_id + seq, and takes lap times from t_ms, so a late one counts the same.
#include <stdio.h>
#include <string.h>
#include "cJSON.h"
#include "esp_app_desc.h"
#include "esp_event.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_random.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "lwip/sockets.h"
#include "mqtt_client.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "net.h"

static const char *TAG = "net";

#define GOT_IP BIT0
#define MQTT_UP BIT1

typedef struct {
	char ssid[33];
	char pass[65];
	char server[64];  // host:port of the broker
	char user[32];
	char key[64];
} netcfg_t;

static netcfg_t s_cfg;
static char s_id[13];
static EventGroupHandle_t s_ev;
static esp_netif_t *s_netif;
static esp_mqtt_client_handle_t s_mqtt;
static esp_timer_handle_t s_retry;

static bool configured(void) { return s_cfg.ssid[0]; }                      // the venue WiFi is set
static bool login_set(void) { return s_cfg.server[0] && s_cfg.user[0]; }  // and the broker login

// joining (no login), and finding the server again
#define DISCOVER_PORT 41883
static char s_nonce[33];
static char s_host[40];  // the server's address while joining
static int s_web_port;
static char s_code[8];
static const char *s_join = "-";  // what joining is doing, for the console
static int64_t s_mqtt_down_since, s_next_find;
static volatile int s_auth_refused;

// ---- crossings waiting to be sent ----

typedef struct {
	uint32_t seq;
	int car, frames;
	int64_t t_ms, span_ms;
} pass_t;

#define PASSES 256           // several minutes of a busy track
#define RESEND_US 3000000LL  // no acknowledgement for this long: send it again

static QueueHandle_t s_passes;
static char s_boot[17];
static uint32_t s_seq;                // the last crossing's number
static volatile uint32_t s_dropped;   // the queue was full
static volatile int s_acked = -1;     // MQTT message id the broker acknowledged last
static volatile bool s_reboot;        // asked to by the server
static TaskHandle_t s_sender;
static net_stats_fn s_stats;

void net_pass(int car, int64_t t_ms, int frames, int64_t span_ms)
{
	if (!s_passes)
		return;
	pass_t p = {.seq = ++s_seq, .car = car, .frames = frames, .t_ms = t_ms, .span_ms = span_ms};
	while (xQueueSend(s_passes, &p, 0) != pdTRUE) {  // full: the oldest goes
		pass_t old;
		if (xQueueReceive(s_passes, &old, 0) == pdTRUE)
			s_dropped++;
	}
}

bool net_online(void) { return s_ev && (xEventGroupGetBits(s_ev) & MQTT_UP); }
bool net_wanted(void) { return configured(); }

// ---- NVS ----

static void load(void)
{
	nvs_handle_t h;
	memset(&s_cfg, 0, sizeof s_cfg);
	if (nvs_open("net", NVS_READONLY, &h) != ESP_OK)
		return;
	size_t n;
	n = sizeof s_cfg.ssid, nvs_get_str(h, "ssid", s_cfg.ssid, &n);
	n = sizeof s_cfg.pass, nvs_get_str(h, "pass", s_cfg.pass, &n);
	n = sizeof s_cfg.server, nvs_get_str(h, "server", s_cfg.server, &n);
	n = sizeof s_cfg.user, nvs_get_str(h, "user", s_cfg.user, &n);
	n = sizeof s_cfg.key, nvs_get_str(h, "key", s_cfg.key, &n);
	nvs_close(h);
}

static void save(void)
{
	nvs_handle_t h;
	if (nvs_open("net", NVS_READWRITE, &h) != ESP_OK)
		return;
	nvs_set_str(h, "ssid", s_cfg.ssid);
	nvs_set_str(h, "pass", s_cfg.pass);
	nvs_set_str(h, "server", s_cfg.server);
	nvs_set_str(h, "user", s_cfg.user);
	nvs_set_str(h, "key", s_cfg.key);
	nvs_commit(h);
	nvs_close(h);
}

// ---- WiFi ----

static void venue_connect(void *arg)
{
	wifi_config_t wc = {0};
	strlcpy((char *)wc.sta.ssid, s_cfg.ssid, sizeof wc.sta.ssid);
	strlcpy((char *)wc.sta.password, s_cfg.pass, sizeof wc.sta.password);
	wc.sta.threshold.authmode = s_cfg.pass[0] ? WIFI_AUTH_WPA_PSK : WIFI_AUTH_OPEN;
	wc.sta.scan_method = WIFI_ALL_CHANNEL_SCAN;
	wc.sta.sort_method = WIFI_CONNECT_AP_BY_SIGNAL;
	esp_wifi_set_config(WIFI_IF_STA, &wc);
	esp_wifi_connect();
}

static void on_wifi(void *arg, esp_event_base_t base, int32_t id, void *data)
{
	if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
		xEventGroupSetBits(s_ev, GOT_IP);
	} else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
		wifi_event_sta_disconnected_t *d = data;
		ESP_LOGW(TAG, "WiFi lost: reason %d, rssi %d", d->reason, d->rssi);
		xEventGroupClearBits(s_ev, GOT_IP);
		esp_timer_start_once(s_retry, 3000 * 1000);  // again in 3 s
	}
}

static void wifi_up(void)
{
	esp_log_level_set("wifi", ESP_LOG_ERROR);
	esp_log_level_set("wifi_init", ESP_LOG_ERROR);
	esp_log_level_set("phy_init", ESP_LOG_ERROR);
	esp_log_level_set("mqtt_client", ESP_LOG_ERROR);
	esp_log_level_set("transport_base", ESP_LOG_ERROR);
	ESP_ERROR_CHECK(esp_netif_init());
	ESP_ERROR_CHECK(esp_event_loop_create_default());
	s_netif = esp_netif_create_default_wifi_sta();
	wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
	ESP_ERROR_CHECK(esp_wifi_init(&cfg));
	ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
	ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, WIFI_EVENT_STA_DISCONNECTED, on_wifi, NULL));
	ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_wifi, NULL));
	ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
	esp_timer_create_args_t ta = {.callback = venue_connect, .name = "wifi_retry"};
	ESP_ERROR_CHECK(esp_timer_create(&ta, &s_retry));
	ESP_ERROR_CHECK(esp_wifi_start());
	esp_wifi_set_ps(WIFI_PS_NONE);  // as on the car: with modem sleep the broker dropped it now and then
	venue_connect(NULL);
}

// ---- MQTT ----

static void publish(const char *kind, const char *json)
{
	char t[48];
	snprintf(t, sizeof t, "rc/dev/%s/%s", s_id, kind);
	if (s_mqtt && net_online())
		esp_mqtt_client_publish(s_mqtt, t, json, 0, 0, 0);
}

static void event(const char *ack, bool ok, const char *msg)
{
	char s[160];
	snprintf(s, sizeof s, "{\"ack\":\"%s\",\"ok\":%s,\"done\":true,\"msg\":\"%s\"}", ack, ok ? "true" : "false", msg);
	publish("event", s);
}

static const char *reset_reason(void)
{
	switch (esp_reset_reason()) {
	case ESP_RST_POWERON: return "power-on";
	case ESP_RST_SW: return "software";
	case ESP_RST_PANIC: return "panic";
	case ESP_RST_INT_WDT:
	case ESP_RST_TASK_WDT:
	case ESP_RST_WDT: return "watchdog";
	case ESP_RST_BROWNOUT: return "brownout";
	case ESP_RST_USB: return "usb";
	default: return "other";
	}
}

static void hello(void)
{
	char s[160];
	snprintf(s, sizeof s, "{\"kind\":\"arch\",\"fw\":\"%s\",\"reset\":\"%s\",\"idf\":\"%s\"}",
			 esp_app_get_description()->version, reset_reason(), esp_get_idf_version());
	publish("hello", s);
}

static void state(void)
{
	if (!net_online())
		return;
	wifi_ap_record_t ap;
	net_stats_t st = {0};
	s_stats(&st);
	char s[300];
	snprintf(s, sizeof s,
			 "{\"boot_id\":\"%s\",\"t_ms\":%lld,\"up_s\":%lld,\"wifi_rssi\":%d,\"seq\":%lu,\"queue\":%u,"
			 "\"dropped\":%lu,\"edges\":%lu,\"frames\":%lu,\"bad\":%lu}",
			 s_boot, esp_timer_get_time() / 1000, esp_timer_get_time() / 1000000,
			 esp_wifi_sta_get_ap_info(&ap) == ESP_OK ? ap.rssi : 0, (unsigned long)s_seq,
			 (unsigned)uxQueueMessagesWaiting(s_passes), (unsigned long)s_dropped, (unsigned long)st.edges,
			 (unsigned long)st.frames, (unsigned long)st.bad);
	publish("state", s);
}

// Sends the oldest waiting crossing and takes it off the queue only once the broker has it.
static void sender_task(void *arg)
{
	char topic[40];
	snprintf(topic, sizeof topic, "rc/arch/%s/pass", s_id);
	pass_t p;
	for (;;) {
		xQueuePeek(s_passes, &p, portMAX_DELAY);
		if (!(xEventGroupWaitBits(s_ev, MQTT_UP, pdFALSE, pdFALSE, portMAX_DELAY) & MQTT_UP) || !s_mqtt)
			continue;
		char s[200];
		snprintf(s, sizeof s,
				 "{\"boot_id\":\"%s\",\"seq\":%lu,\"car\":%d,\"t_ms\":%lld,\"frames\":%d,\"span_ms\":%lld,\"sent_ms\":%lld}",
				 s_boot, (unsigned long)p.seq, p.car, p.t_ms, p.frames, p.span_ms, esp_timer_get_time() / 1000);
		s_acked = -1;
		int id = esp_mqtt_client_publish(s_mqtt, topic, s, 0, 1, 0);
		if (id < 0) {
			vTaskDelay(pdMS_TO_TICKS(200));
			continue;
		}
		bool ok = false;
		for (int64_t t0 = esp_timer_get_time(); !ok && esp_timer_get_time() - t0 < RESEND_US && net_online();) {
			ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(50));
			ok = s_acked == id;
		}
		pass_t head;
		if (ok && xQueuePeek(s_passes, &head, 0) == pdTRUE && head.seq == p.seq)  // (a full queue may have dropped it)
			xQueueReceive(s_passes, &head, 0);
	}
}

static void on_cmd(const char *data, int len)
{
	cJSON *j = cJSON_ParseWithLength(data, len);
	const char *ack = cJSON_GetStringValue(cJSON_GetObjectItem(j, "id"));
	const char *cmd = cJSON_GetStringValue(cJSON_GetObjectItem(j, "cmd"));
	if (ack && cmd) {
		if (!strcmp(cmd, "reboot")) {
			event(ack, true, "重启中");
			s_reboot = true;
		} else
			event(ack, false, "不认识的指令");
	}
	cJSON_Delete(j);
}

static void on_mqtt(void *arg, esp_event_base_t base, int32_t id, void *data)
{
	esp_mqtt_event_handle_t e = data;
	switch ((esp_mqtt_event_id_t)id) {
	case MQTT_EVENT_CONNECTED: {
		ESP_LOGW(TAG, "MQTT up");
		s_auth_refused = 0;
		xEventGroupSetBits(s_ev, MQTT_UP);
		char t[48];
		snprintf(t, sizeof t, "rc/dev/%s/cmd", s_id);
		esp_mqtt_client_subscribe(e->client, t, 1);
		hello();
		break;
	}
	case MQTT_EVENT_DISCONNECTED:
		if (net_online())
			ESP_LOGW(TAG, "MQTT down");
		xEventGroupClearBits(s_ev, MQTT_UP);
		break;
	case MQTT_EVENT_PUBLISHED:
		s_acked = e->msg_id;
		if (s_sender)
			xTaskNotifyGive(s_sender);
		break;
	case MQTT_EVENT_ERROR:
		if (e->error_handle && e->error_handle->error_type == MQTT_ERROR_TYPE_CONNECTION_REFUSED &&
			(e->error_handle->connect_return_code == MQTT_CONNECTION_REFUSE_NOT_AUTHORIZED ||
			 e->error_handle->connect_return_code == MQTT_CONNECTION_REFUSE_BAD_USERNAME))
			s_auth_refused++;
		break;
	case MQTT_EVENT_DATA:
		if (e->current_data_offset == 0 && e->data_len == e->total_data_len)
			on_cmd(e->data, e->data_len);
		break;
	default:
		break;
	}
}

static void mqtt_start(void)
{
	if (s_mqtt || !login_set())
		return;
	static char uri[80];
	snprintf(uri, sizeof uri, "mqtt://%s", s_cfg.server);
	esp_mqtt_client_config_t mc = {
		.broker.address.uri = uri,
		.credentials.client_id = s_cfg.user,
		.credentials.username = s_cfg.user,
		.credentials.authentication.password = s_cfg.key,
		.session.keepalive = 10,  // the server sees the car gone within about 15 s; 5 s dropped every few minutes
		.network.reconnect_timeout_ms = 3000,
		.task.stack_size = 6144,
	};
	s_mqtt = esp_mqtt_client_init(&mc);
	esp_mqtt_client_register_event(s_mqtt, ESP_EVENT_ANY_ID, on_mqtt, NULL);
	esp_mqtt_client_start(s_mqtt);
}

// ---- finding the server and joining ----

// Broadcasts "rc-venue?" and takes the first answer: the server's address and ports.
static bool discover(char *host, int hostsz, int *web, int *mqtt)
{
	int sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
	if (sock < 0)
		return false;
	int on = 1;
	setsockopt(sock, SOL_SOCKET, SO_BROADCAST, &on, sizeof on);
	struct timeval tv = {.tv_sec = 1};
	setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);
	uint32_t dst[2] = {0xFFFFFFFF, 0};
	esp_netif_ip_info_t info;
	if (esp_netif_get_ip_info(s_netif, &info) == ESP_OK)
		dst[1] = info.ip.addr | ~info.netmask.addr;
	bool ok = false;
	for (int tries = 0; tries < 2 && !ok; tries++) {
		for (int i = 0; i < 2; i++) {
			if (!dst[i])
				continue;
			struct sockaddr_in to = {.sin_family = AF_INET, .sin_port = htons(DISCOVER_PORT), .sin_addr.s_addr = dst[i]};
			sendto(sock, "rc-venue?", 9, 0, (struct sockaddr *)&to, sizeof to);
		}
		char buf[128];
		struct sockaddr_in from;
		socklen_t fl = sizeof from;
		int n = recvfrom(sock, buf, sizeof buf - 1, 0, (struct sockaddr *)&from, &fl);
		if (n <= 0)
			continue;
		buf[n] = 0;
		cJSON *j = cJSON_Parse(buf);
		if (j && cJSON_GetNumberValue(cJSON_GetObjectItem(j, "rcvenue")) == 1) {
			*web = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(j, "http"));
			*mqtt = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(j, "mqtt"));
			inet_ntoa_r(from.sin_addr, host, hostsz);
			ok = *web > 0 && *mqtt > 0;
		}
		cJSON_Delete(j);
	}
	close(sock);
	return ok;
}

static void host_of(const char *in, char *host, int hostsz, int *port)
{
	strlcpy(host, in, hostsz);
	char *c = strchr(host, ':');
	*port = 1883;
	if (c) {
		*c = 0;
		*port = atoi(c + 1);
	}
}

// One join request (or poll). Returns true once the login came.
static bool enroll(void)
{
	char url[96], body[160], out[256];
	snprintf(url, sizeof url, "http://%s:%d/api/enroll", s_host, s_web_port);
	snprintf(body, sizeof body, "{\"id\":\"%s\",\"kind\":\"arch\",\"fw\":\"%s\",\"nonce\":\"%s\"}", s_id,
			 esp_app_get_description()->version, s_nonce);
	esp_http_client_config_t hc = {.url = url, .method = HTTP_METHOD_POST, .timeout_ms = 5000};
	esp_http_client_handle_t c = esp_http_client_init(&hc);
	esp_http_client_set_header(c, "Content-Type", "application/json");
	int st = -1, total = 0;
	if (esp_http_client_open(c, strlen(body)) == ESP_OK && esp_http_client_write(c, body, strlen(body)) == (int)strlen(body)) {
		esp_http_client_fetch_headers(c);
		st = esp_http_client_get_status_code(c);
		int n;
		while ((n = esp_http_client_read(c, out + total, sizeof out - 1 - total)) > 0)
			total += n;
	}
	out[total] = 0;
	esp_http_client_close(c);
	esp_http_client_cleanup(c);
	if (st != 200) {
		s_host[0] = 0;  // find it again
		s_join = "finding";
		return false;
	}
	cJSON *j = cJSON_Parse(out);
	const char *state = cJSON_GetStringValue(cJSON_GetObjectItem(j, "state"));
	bool done = false;
	if (state && !strcmp(state, "pending")) {
		const char *code = cJSON_GetStringValue(cJSON_GetObjectItem(j, "code"));
		strlcpy(s_code, code ? code : "", sizeof s_code);
		s_join = "pending";
	} else if (state && !strcmp(state, "ok")) {
		const char *user = cJSON_GetStringValue(cJSON_GetObjectItem(j, "user"));
		const char *key = cJSON_GetStringValue(cJSON_GetObjectItem(j, "key"));
		int mq = (int)cJSON_GetNumberValue(cJSON_GetObjectItem(j, "mqtt"));
		if (user && key && mq > 0) {
			snprintf(s_cfg.server, sizeof s_cfg.server, "%s:%d", s_host, mq);
			strlcpy(s_cfg.user, user, sizeof s_cfg.user);
			strlcpy(s_cfg.key, key, sizeof s_cfg.key);
			save();
			ESP_LOGI(TAG, "added by the server at %s", s_cfg.server);
			s_join = "-";
			done = true;
		}
	}
	cJSON_Delete(j);
	return done;
}

static void mqtt_stop(void)
{
	if (s_mqtt) {
		esp_mqtt_client_destroy(s_mqtt);
		s_mqtt = NULL;
	}
	xEventGroupClearBits(s_ev, MQTT_UP);
}

// Every 3 s on the venue WiFi: join if there is no login, find the server again if it went away.
static void server_tick(void)
{
	int64_t now = esp_timer_get_time();
	if (s_auth_refused >= 2) {  // deleted on the fleet page: drop the login and ask to join again
		ESP_LOGW(TAG, "the server refused this arch's login: asking to join again");
		mqtt_stop();
		int port;
		host_of(s_cfg.server, s_host, sizeof s_host, &port);
		s_web_port = 8080;
		s_cfg.user[0] = s_cfg.key[0] = 0;
		save();
		s_auth_refused = 0;
	}
	if (login_set()) {
		if (xEventGroupGetBits(s_ev) & MQTT_UP) {
			s_mqtt_down_since = 0;
			return;
		}
		if (!s_mqtt_down_since)
			s_mqtt_down_since = now;
		if (now - s_mqtt_down_since < 30000000 || now < s_next_find)
			return;
		s_next_find = now + 30000000;
		char host[40], cur[40];
		int web, mq, port;
		host_of(s_cfg.server, cur, sizeof cur, &port);
		if (discover(host, sizeof host, &web, &mq) && (strcmp(host, cur) || mq != port)) {
			ESP_LOGI(TAG, "the server moved: %s:%d -> %s:%d", cur, port, host, mq);
			snprintf(s_cfg.server, sizeof s_cfg.server, "%s:%d", host, mq);
			save();
			mqtt_stop();
			mqtt_start();
		}
		return;
	}
	if (!s_host[0]) {
		int mq;
		s_join = "finding";
		if (!discover(s_host, sizeof s_host, &s_web_port, &mq)) {
			s_host[0] = 0;
			return;
		}
		ESP_LOGI(TAG, "found the server at %s", s_host);
	}
	if (enroll())
		mqtt_start();
}

static void state_task(void *arg)
{
	int n = 0;
	for (;;) {
		vTaskDelay(pdMS_TO_TICKS(1000));
		if (s_reboot)
			esp_restart();
		state();
		if (++n % 3 == 0 && (xEventGroupGetBits(s_ev) & GOT_IP))
			server_tick();
	}
}

// ---- start and console ----

void net_start(net_stats_fn stats)
{
	s_stats = stats;
	esp_err_t err = nvs_flash_init();
	if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
		ESP_ERROR_CHECK(nvs_flash_erase());
		err = nvs_flash_init();
	}
	ESP_ERROR_CHECK(err);
	uint8_t mac[6], r[24];
	esp_read_mac(mac, ESP_MAC_WIFI_STA);
	snprintf(s_id, sizeof s_id, "%02x%02x%02x%02x%02x%02x", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
	esp_fill_random(r, sizeof r);
	for (int i = 0; i < 16; i++)
		snprintf(s_nonce + 2 * i, 3, "%02x", r[i]);
	for (int i = 0; i < 8; i++)
		snprintf(s_boot + 2 * i, 3, "%02x", r[16 + i]);
	s_ev = xEventGroupCreate();
	load();
	if (!configured()) {
		ESP_LOGI(TAG, "no venue WiFi: use the server's /provision page");
		return;
	}
	s_passes = xQueueCreate(PASSES, sizeof(pass_t));
	wifi_up();
	mqtt_start();
	xTaskCreatePinnedToCore(sender_task, "net_send", 4096, NULL, 4, &s_sender, 0);
	xTaskCreatePinnedToCore(state_task, "net_state", 6144, NULL, 1, NULL, 0);
	ESP_LOGI(TAG, "venue WiFi \"%s\", server %s", s_cfg.ssid, s_cfg.server);
}

void net_print_id(void) { printf("id %s arch %s\n", s_id, esp_app_get_description()->version); }

static void print_status(void)
{
	const char *wifi = !configured() ? "unset" : (xEventGroupGetBits(s_ev) & GOT_IP) ? "up" : "down";
	const char *mqtt = !login_set() ? "unset" : (xEventGroupGetBits(s_ev) & MQTT_UP) ? "up" : "down";
	char ip[16] = "-";
	esp_netif_ip_info_t info;
	if (s_netif && (xEventGroupGetBits(s_ev) & GOT_IP) && esp_netif_get_ip_info(s_netif, &info) == ESP_OK)
		snprintf(ip, sizeof ip, IPSTR, IP2STR(&info.ip));
	printf("net ssid \"%s\" wifi %s ip %s server %s user %s mqtt %s join %s%s%s\n", s_cfg.ssid, wifi, ip,
		   s_cfg.server[0] ? s_cfg.server : "-", s_cfg.user[0] ? s_cfg.user : "-", mqtt, s_join,
		   !strcmp(s_join, "pending") ? " code " : "", !strcmp(s_join, "pending") ? s_code : "");
}

void net_console(const char *sub, const char *rest)
{
	rest = rest ? rest : "";
	if (!sub || !sub[0]) {
		print_status();
	} else if (!strcmp(sub, "ssid")) {
		strlcpy(s_cfg.ssid, rest, sizeof s_cfg.ssid), printf("ok\n");
	} else if (!strcmp(sub, "pass")) {
		strlcpy(s_cfg.pass, rest, sizeof s_cfg.pass), printf("ok\n");
	} else if (!strcmp(sub, "server")) {
		strlcpy(s_cfg.server, rest, sizeof s_cfg.server);
		if (s_cfg.server[0] && !strchr(s_cfg.server, ':'))
			strlcat(s_cfg.server, ":1883", sizeof s_cfg.server);
		printf("ok\n");
	} else if (!strcmp(sub, "user")) {
		strlcpy(s_cfg.user, rest, sizeof s_cfg.user), printf("ok\n");
	} else if (!strcmp(sub, "key")) {
		strlcpy(s_cfg.key, rest, sizeof s_cfg.key), printf("ok\n");
	} else if (!strcmp(sub, "save")) {
		save();
		printf("ok saved, restarting to connect\n");
		vTaskDelay(pdMS_TO_TICKS(300));
		esp_restart();  // simplest way to bring WiFi and MQTT up with the new settings
	} else if (!strcmp(sub, "clear")) {
		memset(&s_cfg, 0, sizeof s_cfg);
		save();
		printf("ok cleared, restarting\n");
		vTaskDelay(pdMS_TO_TICKS(300));
		esp_restart();
	} else
		printf("net | net ssid <name> | net pass <password> | net server <host[:port]> | net user <id> | "
			   "net key <password> | net save | net clear\n");
}
