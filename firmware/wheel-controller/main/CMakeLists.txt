set(srcs "main.c" "wheel.c" "control.c" "crsf.c" "multi.c" "radio.c" "ffb.c"
         "display_p4.c" "dash_p4.c" "sound.c" "remote.c" "net.c" "ota.c" "diag.c"
         # The 7" dashboard's fonts (fonts/gen_fonts.sh) and images
         # (design/render/build_assets.py).
         "fonts/cjk_14.c" "fonts/cjk_16.c" "fonts/cjk_20.c" "fonts/cjk_24.c" "fonts/cjk_32.c"
         "fonts/saira_thin_132.c" "fonts/saira_xl_30.c" "fonts/saira_l_30.c" "fonts/saira_l_15.c"
         "fonts/barlow_58.c" "fonts/barlow_64.c" "fonts/barlow_28.c")
set(embed "assets/a_bg.bin" "assets/a_arc.bin" "assets/a_tip.bin"
          "assets/b_bg.bin" "assets/b_needle.bin" "assets/b_wheel.bin")

idf_component_register(SRCS ${srcs}
                       INCLUDE_DIRS "."
                       EMBED_FILES ${embed}
                       PRIV_REQUIRES usb_host_hid esp_timer esp_lcd driver esp_driver_uart esp_driver_gpio esp_driver_rmt nvs_flash app_update
                                    esp_wifi esp_netif esp_event mqtt json esp_app_format esp_http_client mbedtls)

# diag.c keeps the essentials of a crash for the next start: it runs first, then the real handler.
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_panic_handler")
