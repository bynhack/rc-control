// Status LED: the S3-Zero's WS2812 (GPIO21), driven over RMT.
//
//   blue, at boot          the firmware is running
//   green flash            a frame was decoded
//   yellow flash           the receivers' line moved, but no frame came of it
//   faint blue blink, 3 s  idle heartbeat: on the server, or no WiFi set (USB only)
//   faint red blink, 3 s   a WiFi is set but the server is not reached

#include "led.h"
#include "net.h"

#include "driver/rmt_tx.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define BRIGHT 40  // of 255: a WS2812 at full power is dazzling

static rmt_channel_handle_t chan;
static rmt_encoder_handle_t enc;
static volatile int64_t last_frame, last_edge;

static void set(uint8_t r, uint8_t g, uint8_t b)
{
	uint8_t px[3] = {g, r, b};  // WS2812 takes green first
	rmt_transmit_config_t t = {0};
	if (rmt_transmit(chan, enc, px, sizeof px, &t) == ESP_OK)
		rmt_tx_wait_all_done(chan, 10);
}

void led_frame(void) { last_frame = esp_timer_get_time(); }
void led_edge(void) { last_edge = esp_timer_get_time(); }

static void led_task(void *arg)
{
	set(0, 0, BRIGHT);
	vTaskDelay(pdMS_TO_TICKS(600));
	int64_t shown = 0;
	for (;;) {
		int64_t now = esp_timer_get_time();
		if (now - last_frame < 60000) {
			set(0, BRIGHT, 0);
		} else if (now - last_edge < 60000 && now - last_frame > 300000) {
			set(BRIGHT, BRIGHT * 3 / 4, 0);  // edges with no frame for 0.3 s
		} else if (now - shown > 3000000) {
			shown = now;
			if (net_wanted() && !net_online())
				set(BRIGHT / 8, 0, 0);
			else
				set(0, 0, BRIGHT / 8);
		} else if (now - shown > 40000) {
			set(0, 0, 0);
		}
		vTaskDelay(pdMS_TO_TICKS(20));
	}
}

void led_init(int gpio)
{
	if (gpio < 0)
		return;
	rmt_tx_channel_config_t c = {
		.gpio_num = gpio,
		.clk_src = RMT_CLK_SRC_DEFAULT,
		.resolution_hz = 10000000,  // 0.1 us ticks
		.mem_block_symbols = 48,
		.trans_queue_depth = 2,
	};
	if (rmt_new_tx_channel(&c, &chan) != ESP_OK)
		return;
	rmt_bytes_encoder_config_t b = {
		.bit0 = {.level0 = 1, .duration0 = 3, .level1 = 0, .duration1 = 9},  // 0.3 us high, 0.9 low
		.bit1 = {.level0 = 1, .duration0 = 9, .level1 = 0, .duration1 = 3},
		.flags.msb_first = 1,
	};
	if (rmt_new_bytes_encoder(&b, &enc) != ESP_OK || rmt_enable(chan) != ESP_OK)
		return;
	xTaskCreate(led_task, "led", 2560, NULL, 1, NULL);
}
