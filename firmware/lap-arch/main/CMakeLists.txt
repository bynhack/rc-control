idf_component_register(SRCS "main.c" "ir_decode.c" "laps.c" "led.c" "net.c"
                       REQUIRES esp_driver_gpio esp_driver_ledc esp_driver_rmt esp_driver_usb_serial_jtag esp_timer
                                app_update nvs_flash esp_wifi esp_netif esp_event esp_http_client json mqtt)
