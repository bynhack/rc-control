# 方向盘控制器

[English](../en/wheel-controller.md) | [繁體中文](../zh-TW/wheel-controller.md) | **简体中文**

这一篇讲独立控制器的硬件、接线，以及固件的编译和烧录。方向盘和踏板用 USB 接到 ESP32-P4，板子跑驾驶模型和那台车的操控设置，再用你给那台车选的发射方式发出去。7 寸触控屏显示仪表盘和设置，喇叭放引擎声浪，方向盘底座有力回馈。全程不用电脑。

固件在 [`firmware/wheel-controller`](../../firmware/wheel-controller)。

## 硬件

| 部件 | 型号 | 说明 |
|---|---|---|
| 主控和仪表盘 | 微雪 ESP32-P4-WIFI6-Touch-LCD-7B | USB-A（OTG）口接方向盘；USB-C“USB TO UART”口用来烧录和看日志；7 寸 1024×600 触控屏 |
| 方向盘底座 | MOZA R5（USB `346e:0004`）或 Thrustmaster T300RS（`044f:b66e`） | MOZA：在 Pit House 里把方向盘角度设成 900°。T300：底座开关拨到 PS3（PC）模式，900° 由固件自己设 |
| ELRS 发射 | 刷成“RX as TX”的 CYCLONE Nano RX2400（双线），或 BETAFPV 高频头（单线） | 见[发射方式](radios.md#expresslrs) |
| 四合一（可选） | iRangeX IRX4+ 裸板 | 见[发射方式](radios.md#四合一-multi) |
| 遥控器主板（可选） | MCP4728 四路 I2C DAC 模块 | 见[改装玩具遥控器](toy-remote.md) |
| 喇叭（可选） | 8 Ω 3 W，PH2.0 插头 | 插板子的喇叭座（板载 NS4150B 功放） |

把板子固定在 MOZA 底座上的支架，里面留了 Nano、四合一和喇叭的位置，见[硬件](hardware.md)。

## 接线

| 用途 | P4 引脚 | 说明 |
|---|---|---|
| ELRS，Nano（双线） | GPIO28 → Nano RX，GPIO30 ← Nano TX | P3 端子；Nano 的 5V 接 CAN／RS485 端子第 1 脚 |
| ELRS，BETAFPV（单线） | GPIO28 → CRSF | 半双工，400000 baud |
| ELRS 换一组引脚 | GPIO2 代替 GPIO28，GPIO3 代替 GPIO30 | 编译时打开 `CONFIG_WHEEL_ELRS_PINS_2_3=y`（`idf.py menuconfig` → Wheel controller）。默认关闭 |
| 四合一，PPM 或串口 | GPIO29 → 模块的 PPM 脚 | 模块 VIN 接 5V |
| MCP4728 | I2C 端子的 SCL／SDA／GND（GPIO8／GPIO7，跟触控共用） | **VCC 接 12 PIN 排针的 3V3**，不要接 I2C 端子。见[改装玩具遥控器](toy-remote.md#dac-接线) |

> [!WARNING]
> 板子 I2C PH2.0 端子的 VCC 是 **5 V**。3.3 V 的 I2C 模块从这里取电，会把总线拉到 5 V，整条总线卡死，触控也跟着失灵。

UART 端子（H8）跟烧录口共用 UART0，不能拿来接发射模块。

## 编译和烧录

需要 [ESP-IDF v5.5](https://docs.espressif.com/projects/esp-idf/zh_CN/v5.5/esp32p4/get-started/)，默认目标就是 ESP32-P4：

```bash
cd firmware/wheel-controller
. ~/esp/esp-idf/export.sh
idf.py build
idf.py -p /dev/cu.usbmodemXXXX flash
```

第一次编译时，ESP-IDF 组件管理器会下载 LVGL 和微雪 BSP。看日志要接“USB TO UART”口，115200 baud（`idf.py -p … monitor`）。

> [!NOTE]
> 如果[调试页面](development.md#调试页面)连着，页面会占住串口，烧录会失败。先在页面上按“斷開”。

## 第一次使用

1. 把方向盘底座插到 USB-A 口。板子认到后，仪表盘上会显示方向盘。T300 刚插上是基本模式，板子会把它切换过去，屏幕会短暂显示“切换模式中”。
   - “驾驶设置”标签页的“方向盘型号”选用哪个底座：“自动”插上哪个用哪个；选 MOZA R5 或 T300RS 就只用那一种。插着别的底座不会动，状态标签页会显示你选的是哪个。
2. 点屏幕右上角的 ⚙。在“车辆”选一台车，在“发射设置”选那台车的发射方式。
3. 照[发射方式](radios.md)里对应的说明，给接收机对频。
4. 挂 N 挡，两个踏板都放开，按 **Start** 点火，就可以[开车](driving.md)了。

## 场馆 WiFi

板上的 ESP32-C6 负责 WiFi，让这台控制器出现在场馆服务器的车队管理页上，当作一个驾驶台。开车不靠 WiFi：WiFi 或服务器断了，照样能开。

- **第一次**：不用接电脑。在屏幕上连好场馆 WiFi，P4 会自己找到服务器（UDP 广播），WiFi 栏显示“到车队管理页接受这台 P4，代码 1234”。到车队管理页的“等待加入的 P4”核对代码一样，按“接受”，它就上线成为一个驾驶台。也可以照旧经 USB 布建（`/provision`，见 [server/README.md](../../server/README.md)）。
- **找不到服务器**（网络挡广播，或 Mac 的防火墙挡 UDP 41883）：“WiFi 设置”→“服务器地址”，输入 Mac 的 IP。留空白就回到自动寻找。
- 在车队管理页删掉这台 P4，它的登录就失效，会自己重新要求加入。
- **换 WiFi**：在屏幕上操作。⚙ →“状态信息”最下面的 WiFi 栏 →“WiFi 设置”，选一个网络，用屏幕键盘输入密码。只能连 2.4 GHz。
- WiFi 栏会显示 WiFi 和场馆服务器有没有连上。
- **改发射端的绑定短语**：在车队管理页的驾驶台那一行按“写入发射端”。P4 经 ELRS 参数协议（和遥控器 Lua 菜单同一套）叫模块开 WiFi，暂时离开场馆 WiFi 连过去，写入 UID、叫模块重启，再连一次读它实际在用的 UID 核对，约 30 秒。引擎要先关。
- **无线升级固件**：在驾驶台那张卡片上按 ⋯ →“升级 P4 固件”，上传编译出来的 `wheel-controller.bin`，或选一个上传过的。约 1 分半钟（服务器压缩后再传，P4 边下载边解压），引擎要先关；下载中开引擎会取消。新固件 90 秒内连不上服务器会自动退回旧版。设置都会保留。
  - 固件分两种，看 ELRS 模块接哪两个脚：`p4-io28`（GPIO28/30，默认）和 `p4-io2`（GPIO2/3，`CONFIG_WHEEL_ELRS_PINS_2_3`）。不是同一种的会被拒绝。
  - 2026-12-27 之前的固件只有一个程序区，要先用 USB 刷一次（`idf.py flash`，设置会保留），之后才能无线升级。
- 换车时，P4 也会被服务器叫去对车的接收机下 Enable Rx WiFi，车就不用重新上电。
- C6 的固件是出厂的 esp-hosted，所以主机端固定用 esp_hosted 1.4.* 和 esp_wifi_remote 1.2.5（和 Waveshare 自己的示例一样）。换成新版会出现“major version mismatch”，WiFi 连不上。
