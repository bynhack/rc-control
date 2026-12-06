// Status LED on the board's WS2812 (see led.c for the colours).

#ifndef LED_H
#define LED_H

void led_init(int gpio);  // -1: no LED
void led_frame(void);     // a frame was decoded
void led_edge(void);      // the receivers' line moved

#endif
