idf_component_register(
    SRCS "main.c" "power.c" "crsf.c" "drive.c" "battery.c" "ir.c" "imu.c" "led.c" "settings.c" "console.c" "elrs.c" "net.c" "ota.c" "panic.c"
    INCLUDE_DIRS "."
    REQUIRES driver esp_adc esp_driver_rmt esp_driver_ledc esp_driver_uart esp_driver_i2c esp_driver_gpio
             esp_driver_usb_serial_jtag nvs_flash app_update esp_timer esp_wifi esp_netif esp_event esp_http_client json mqtt mbedtls)

# panic.c: the motor goes to coast before the panic handler runs
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_panic_handler")
