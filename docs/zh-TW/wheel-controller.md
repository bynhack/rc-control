# 方向盤控制器

[English](../en/wheel-controller.md) | **繁體中文** | [简体中文](../zh-CN/wheel-controller.md)

這一篇講獨立控制器的硬體、接線，以及韌體的編譯和燒錄。方向盤和踏板用 USB 接到 ESP32-P4，板子跑駕駛模型和那台車的操控設定，再用你替那台車選的發射方式發出去。7 吋觸控螢幕顯示儀表盤和設定，喇叭放引擎聲浪，方向盤底座有力回饋。全程不用電腦。

韌體在 [`firmware/wheel-controller`](../../firmware/wheel-controller)。

## 硬體

| 部件 | 型號 | 說明 |
|---|---|---|
| 主控和儀表盤 | 微雪 ESP32-P4-WIFI6-Touch-LCD-7B | USB-A（OTG）口接方向盤；USB-C「USB TO UART」口用來燒錄和看 log；7 吋 1024×600 觸控螢幕 |
| 方向盤底座 | MOZA R5（USB `346e:0004`）或 Thrustmaster T300RS（`044f:b66e`） | MOZA：在 Pit House 裡把方向盤角度設成 900°。T300：底座開關撥到 PS3（PC）模式，900° 由韌體自己設 |
| ELRS 發射 | 刷成「RX as TX」的 CYCLONE Nano RX2400（雙線），或 BETAFPV 高頻頭（單線） | 見[發射方式](radios.md#expresslrs) |
| 四合一（可選） | iRangeX IRX4+ 裸板 | 見[發射方式](radios.md#四合一-multi) |
| 遙控器主板（可選） | MCP4728 四路 I2C DAC 模組 | 見[改裝玩具遙控器](toy-remote.md) |
| 喇叭（可選） | 8 Ω 3 W，PH2.0 插頭 | 插板子的喇叭座（板載 NS4150B 功放） |

把板子固定在 MOZA 底座上的支架，裡面留了 Nano、四合一和喇叭的位置，見[硬體](hardware.md)。

## 接線

| 用途 | P4 腳位 | 說明 |
|---|---|---|
| ELRS，Nano（雙線） | GPIO28 → Nano RX，GPIO30 ← Nano TX | P3 端子；Nano 的 5V 接 CAN／RS485 端子第 1 腳 |
| ELRS，BETAFPV（單線） | GPIO28 → CRSF | 半雙工，400000 baud |
| ELRS 換一組腳位 | GPIO2 代替 GPIO28，GPIO3 代替 GPIO30 | 編譯時打開 `CONFIG_WHEEL_ELRS_PINS_2_3=y`（`idf.py menuconfig` → Wheel controller）。預設關閉 |
| 四合一，PPM 或串口 | GPIO29 → 模組的 PPM 腳 | 模組 VIN 接 5V |
| MCP4728 | I2C 端子的 SCL／SDA／GND（GPIO8／GPIO7，跟觸控共用） | **VCC 接 12 PIN 排針的 3V3**，不要接 I2C 端子。見[改裝玩具遙控器](toy-remote.md#dac-接線) |

> [!WARNING]
> 板子 I2C PH2.0 端子的 VCC 是 **5 V**。3.3 V 的 I2C 模組從這裡取電，會把匯流排拉到 5 V，整條匯流排卡死，觸控也跟著失靈。

UART 端子（H8）跟燒錄口共用 UART0，不能拿來接發射模組。

## 編譯和燒錄

需要 [ESP-IDF v5.5](https://docs.espressif.com/projects/esp-idf/zh_CN/v5.5/esp32p4/get-started/)，預設目標就是 ESP32-P4：

```bash
cd firmware/wheel-controller
. ~/esp/esp-idf/export.sh
idf.py build
idf.py -p /dev/cu.usbmodemXXXX flash
```

第一次編譯時，ESP-IDF 元件管理器會下載 LVGL 和微雪 BSP。看 log 要接「USB TO UART」口，115200 baud（`idf.py -p … monitor`）。

> [!NOTE]
> 如果[調試頁面](development.md#調試頁面)連著，頁面會佔住串口，燒錄會失敗。先在頁面上按「斷開」。

## 第一次使用

1. 把方向盤底座插到 USB-A 口。板子認到後，儀表盤上會顯示方向盤。T300 剛插上是基本模式，板子會把它切換過去，螢幕會短暫顯示「切換模式中」。
   - 「駕駛設定」分頁的「方向盤型號」選用哪個底座：「自動」插上哪個用哪個；選 MOZA R5 或 T300RS 就只用那一種。插著別的底座不會動，狀態分頁會顯示你選的是哪個。
2. 點螢幕右上角的 ⚙。在「車輛」選一台車，在「發射設定」選那台車的發射方式。
3. 照[發射方式](radios.md)裡對應的說明，替接收機對頻。
4. 掛 N 檔，兩個踏板都放開，按 **Start** 點火，就可以[開車](driving.md)了。

## 場館 WiFi

板上的 ESP32-C6 負責 WiFi，讓這台控制器出現在場館伺服器的車隊管理頁上，當作一個駕駛台。開車不靠 WiFi：WiFi 或伺服器斷了，照樣能開。

- **第一次**：不用接電腦。在螢幕上連好場館 WiFi，P4 會自己找到伺服器（UDP 廣播），WiFi 欄顯示「到車隊管理頁接受這台 P4，代碼 1234」。到車隊管理頁的「等待加入的 P4」核對代碼一樣，按「接受」，它就上線成為一個駕駛台。也可以照舊經 USB 布建（`/provision`，見 [server/README.md](../../server/README.md)）。
- **找不到伺服器**（網路擋廣播，或 Mac 的防火牆擋 UDP 41883）：「WiFi 設定」→「伺服器地址」，輸入 Mac 的 IP。留空白就回到自動尋找。
- 在車隊管理頁刪掉這台 P4，它的登入就失效，會自己重新要求加入。
- **換 WiFi**：在螢幕上操作。⚙ →「狀態資訊」最下面的 WiFi 欄 →「WiFi 設定」，選一個網路，用螢幕鍵盤輸入密碼。只能連 2.4 GHz。
- WiFi 欄會顯示 WiFi 和場館伺服器有沒有連上。
- **改發射端的綁定短語**：在車隊管理頁的駕駛台那一行按「寫入發射端」。P4 經 ELRS 參數協議（和遙控器 Lua 選單同一套）叫模組開 WiFi，暫時離開場館 WiFi 連過去，寫入 UID、叫模組重開，再連一次讀它實際在用的 UID 核對，約 30 秒。引擎要先關。
- **無線升級韌體**：在駕駛台那張卡片上按 ⋯ →「升级 P4 固件」，上傳編譯出來的 `wheel-controller.bin`，或選一個上傳過的。約 1 分半鐘（伺服器壓縮後再傳，P4 邊下載邊解壓），引擎要先關；下載中開引擎會取消。新韌體 90 秒內連不上伺服器會自動退回舊版。設定都會保留。
  - 韌體分兩種，看 ELRS 模組接哪兩個腳：`p4-io28`（GPIO28/30，預設）和 `p4-io2`（GPIO2/3，`CONFIG_WHEEL_ELRS_PINS_2_3`）。不是同一種的會被拒絕。
  - 2026-12-27 之前的韌體只有一個程式區，要先用 USB 燒一次（`idf.py flash`，設定會保留），之後才能無線升級。
- 換車時，P4 也會被伺服器叫去對車的接收機下 Enable Rx WiFi，車就不用重新上電。
- C6 的韌體是出廠的 esp-hosted，所以主機端固定用 esp_hosted 1.4.* 和 esp_wifi_remote 1.2.5（和 Waveshare 自己的範例一樣）。換成新版會出現「major version mismatch」，WiFi 連不上。
