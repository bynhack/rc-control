// On any panic (crash, watchdog) the motor goes to coast before anything else. The LEDC keeps putting out the
// last duty on its own while the CPUs are stopped, and the panic handler can take seconds (core dump to flash,
// and output to a USB console nobody reads): the car would keep driving all that time.
// Linked in place of esp_panic_handler with -Wl,--wrap (main/CMakeLists.txt).
#include "car.h"

#include "esp_attr.h"
#include "esp_rom_gpio.h"
#include "soc/gpio_reg.h"
#include "soc/gpio_sig_map.h"
#include "soc/soc.h"

void __real_esp_panic_handler(void *info);

void IRAM_ATTR __wrap_esp_panic_handler(void *info)
{
    // Take the motor pins (and the IR LED, which must not stay lit) off the LEDC / RMT and drive them low:
    // IN1 IN2 = 00 is coast.
    // An external ESC on PIN_ESC gets no more pulses: its own signal-loss failsafe stops the motor.
    const int pins[] = {
        PIN_IN1, PIN_IN2, PIN_IR, PIN_ESC,
#ifdef CAR_STOCK_STEER
        PIN_STEER_INA, PIN_STEER_INB,
#endif
    };
    for (int i = 0; i < (int)(sizeof(pins) / sizeof(pins[0])); i++) {
        int p = pins[i];
        if (p < 32)
            REG_WRITE(GPIO_OUT_W1TC_REG, 1u << p);
        else
            REG_WRITE(GPIO_OUT1_W1TC_REG, 1u << (p - 32));
        esp_rom_gpio_connect_out_signal(p, SIG_GPIO_OUT_IDX, false, false);
    }
    __real_esp_panic_handler(info);
}
