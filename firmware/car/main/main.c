// X2201 car main board (hardware/x2201-mainboard), ESP32-S3 SuperMini.
// CRSF from the EP2 drives the servo and the DRV8874; the IR LED sends the car number to the lap arch; the
// battery comes back to the wheel over CRSF. WiFi + MQTT to the venue server in net.c, firmware updates from
// it in ota.c (docs/platform-plan.md, stage 3, 4).
#include "car.h"
#include "settings.h"
#include "net.h"
#include "ota.h"

#include "driver/gpio.h"
#include "esp_app_desc.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "car";

volatile car_state_t g_car;
volatile car_diag_t g_diag;

void app_main(void)
{
    power_init();  // hold the power before anything else
    settings_init();
    battery_init();

    // No battery: USB only. Release the hold at once (see power_release_for_usb)
    float v = battery_read_now();
    g_car.vbat = v;
    g_car.battery = v > 4.0f;
    if (!g_car.battery)
        power_release_for_usb();

    gpio_reset_pin(PIN_VTX_EN);
    gpio_set_direction(PIN_VTX_EN, GPIO_MODE_OUTPUT);
    gpio_set_level(PIN_VTX_EN, g_set.vtx_on && g_car.battery);  // never without a battery: VBAT would be 0

    drive_init();  // servo centred, motor coasting
    led_init();
    crsf_init();
    imu_init();
    ir_init();

    drive_task_start();
    battery_task_start();
    power_task_start();
    led_task_start();
    console_task_start();
    net_start();  // venue WiFi + MQTT, once provisioned

    const esp_app_desc_t *d = esp_app_get_description();
    ESP_LOGI(TAG, "%s %s, car %d, battery %.2f V", d->project_name, d->version, g_set.car_no, v);

    ota_confirm_task_start();  // an image that came over the air is kept once it has reached the server
}
