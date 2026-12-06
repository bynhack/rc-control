# 專案筆記

開發過程中累積的硬體事實、實測結果、決策原因，以及目前進度。操作說明見 `docs/` 下各語言文件，X2201 的硬體方案見 [hardware/PLAN.md](../hardware/PLAN.md)。

## 目前進度和待辦（2026-11-18）

- **方向盤控制器**（`firmware/wheel-controller`）：可以用，三種發射方式都通過。
- **X2201 主板**：2026-11-17 在 JLC 下單（commit `a1125d9`），標準型 PCBA，D6 由 JLC 插件焊接。JLC 加的四邊工藝邊，左右兩條是 V 割接在有側插插座的板邊上，拆的時候往背面掰，拆完檢查插座。
- **場館伺服器**（`server/`，Go）：第 1 階段完成，有計圈、場次、大螢幕和營運頁，用 `-sim` 模擬兩條賽道測過，還沒接真的拱門。第 3 階段（車隊管理、配對、發現、P4 連網）2026-11-26 實測通過，見下面「場館網路」一節。整體計畫見 [platform-plan.md](platform-plan.md)。
- **車上韌體**（`firmware/car`）：2026-11-19 寫好第一版，已燒進 SuperMini 單板測試（開機、只有 USB 時的判斷、串口指令、設定存檔正常）。主板上的部分要等板子回來。
- **拱門**（`firmware/lap-arch`）：程式可以編譯、主機測試通過，零件已買（TSOP38238 × 8、ESP32-C3 SuperMini、100Ω、4 × 7 mm 10µF），還沒做出來。

待辦：

1. 板子到貨：拆工藝邊；先不焊 SuperMini，只接電池（先確認正負極），量 5V 和各插座電壓；再焊 SuperMini（排針墊高約 2.5 mm）和 EP2（J8 或 J2）。步驟在 [主板 README](../hardware/x2201-mainboard/README.md)。
2. 寫主板韌體，要點見 PLAN.md 的「韌體要做的事」。
3. 改線材：圖傳改壓 ZH1.5 4P，舵機換 ZH1.5 3P，電池用 XH2.54 3P 對插線（只接兩邊的線），馬達用 PH2.0 2P。
4. 做拱門，建議 6 顆接收頭各接一支 GPIO，並排過線才不會漏記。
5. 待決定：用 S3 模擬 MSP DisplayPort 給 Ascent 畫 OSD；圈速從拱門 → P4 → ELRS AUX 通道 → S3 的連線。

工具：KiCad 10（`/Applications/KiCad/`）、Java 17 + `hardware/tools/freerouting-1.9.0.jar`、ESP-IDF v5.5（`~/esp/esp-idf`）、3D 件用 `cad/.venv`（`pip install manifold3d numpy trimesh matplotlib scipy`）、應答器用 ch32fun + WCH-LinkE。主板重新產生的指令見主板 README。

## 專案概況

用賽車方向盤遙控 RC 車，不需要電腦。

- **地面端**：ESP32-P4 主機讀方向盤，透過無線模組控制車，並顯示儀表。
- **車端**：X2201 車上的控制板，還有 FPV 圖傳和計圈發射器。

最早的版本跑在 ESP32-S3-N16R8 開發板上（MOZA R5 + 單線 CRSF + GC9A01 圓形螢幕），端到端驗證過，之後依使用者決定只保留 P4（commit a9272ba）。

P4 是預設目標，在 `firmware/wheel-controller` 直接 `idf.py build`。程式碼授權 GPL-3.0。

2026-11-18 刪除了 Rust 電腦版（ELRS 高頻頭控制、OpenIPC 圖傳接收）、`elrs-bench` 和不再使用的 3D 件，需要時從 git 找回（commit `a1125d9`）。

## 地面端（Waveshare ESP32-P4-WIFI6-Touch-LCD-7B）

選它的原因：一塊板就有 USB-A OTG（接方向盤）、獨立 USB-UART（燒錄）、PH2.0 UART 和 1024×600 螢幕。S3 7C 螢幕板沒有空閒 GPIO 給 CRSF，自製 PCB 當時也被否決。

### MOZA R5

- USB ID `346e:0004`。
- 按鍵：Start=36、右撥片 14、左撥片 13、P=32（緊急停止）、N=19（綁定）、20=WIP。
- 踏板：Z（byte 5）油門（右踏板）、Rz（byte 11）煞車。

### 駕駛模型（control.c）

- Start 是點火。撥片是檔位 R N 1 2 3，上限 40/33/67/100%。
- 有滑行；煞車只負責煞車；只有在 R 檔且靜止時才能倒車，並走電調的「煞車－空檔－倒車」流程。

### 力回饋（ffb.c）

- 一開始以為有效，其實回中是底座（Pit House）自己的力。真正要做到兩件事，缺一不可：
  1. 輸出報告要走 HID interrupt OUT 端點 0x03。R5 對 control pipe 的 SET_REPORT 會回 ACK 但不理會，因此 `usb_host_hid` 是 vendored 版本。
  2. Set Effect 要開啟 direction 並設 9000（90°），否則 spring/damper 不動作。
- 用無人手扶的自動測試驗證：回中點 ±0.5 時，方向盤移動到 ±0.50。
- 效果有回中彈簧（隨速度變化）、阻尼、steer_deg 處的端點限位。Pit House 固定 900°，回中彈簧依 900/steer_deg 縮放（上限 2.5）。

### 每台車的設定

- 共 6 台（NVS blob `cars`），包含無線設定、最高時速、音效。
- 操控頁：轉向角度、expo、左右端點、油門起步點、轉向死區、微調。
- 無線類型只負責把 −1..1 轉成訊號；操控處理全部共用，在 radio.c。
- 調校由使用者實際開車給回饋。起步點是為了避免檔位上限把電調死區一起拉伸。

### 儀表、語言、音效

- 兩套圖片式儀表「曜石」「碳纖」，滑動切換。靜態圖層由 `design/render/dash_render.html` 用 headless Chrome 渲染。
- 使用者否決過手繪的 LVGL 儀表，認為沒有設計感：**先用 HTML 設計，再移植**。
- 介面中文，預設簡體，可切繁體。
- 引擎聲（sound.c）由駕駛模型即時合成，不用取樣：普通轎車、拉力賽車、寶馬 M4。轉速要做變化率限制，否則油門變化聽起來像爆音。

## 無線

### ELRS

- 預設單線接 BETAFPV 高頻頭。P4 另有雙線 Nano 選項（NVS `elrs2`）。
- CYCLONE Nano RX2400 當 RX-as-TX，ELRS 3.6.2，target `betafpv.rx_2400.nano`，用 release 的 `flasher.pyz --rx-as-tx internal` 經 WiFi 燒錄。
- 接線：Nano RX → GPIO28、Nano TX → GPIO30、5V 取自 CAN/RS485 第 1 腳。執行時 Nano 的 TX LED 不亮是正常的。
- ESP8285 接收機可從 Mac 連上它的 WiFi，用 curl 對 `10.0.0.1` 設定（`/config`、`/hardware.json`、`/options.json`、`/reboot`）。
- 接收機改 PWM：`hardware.json` 加 `pwm_outputs [1,3]`，TX 焊盤 = CH1 轉向，RX 焊盤 = CH2 油門，50 Hz，失控保護 1500。
- 綁定短語和接收機設定不記錄在此公開文件。

### MULTI（iRangeX IRX4+）

- 串口必須**不反相**（反相時紅燈閃）。P4 上的 PPM 腳是 GPIO29。
- 撥碼只在上電時讀取，改了要重新上電。
- FlySky FS-GT2E + MXO RXC42-AG（AFHDS 2A）在 PPM 和串口模式都能開。綁定順序：TX 先綁定，再按住 RX 鍵約 2 秒。
- MULTI 不支援：Sanwa FH3/4/5、Futaba T-FHSS/F4G、FlySky AFHDS3、Radiolink、MJX Hyper Go 14303。
- 這塊模組重焊後看起來壞了（上電閃兩下就滅），已擱置。

### 玩具遙控器（JC-02T-2.4G）

- 用 MCP4728 DAC 取代搖桿電位器（VA 轉向、VB 油門）。
- **注意**：P4 的 I2C PH2.0 端子 VCC 是 5V，會把 DAC 板的上拉抬到 5V、卡死匯流排。DAC 的 VCC 要接 12 腳排針的 3V3。
- 輸出要限制在實測範圍內，否則遙控晶片會誤判。JC-02T 的代碼（0..4095 = 0..3.3V）：轉向 L 3320 / 中 2020 / R 660，油門 倒 1720 / 中 1507 / 進 1320。中位值存在 DAC 的 EEPROM，上電不會暴衝。
- 工具：UART0 序列埠指令（`remote.c`）、`tools/remote_tune.html`（Web Serial）。

### 原裝接收板 JC-122R-2.4G（2026-12-02）

- 新方向：保留車上原裝板子，只接管指令，接管成功後再考慮計圈。原因是 X2201 V1 主板在馬達負載下會重開。
- 射頻晶片（BO22410，10 腳）第 5 腳把解碼後的遙控資料送給主控，單線 PWM 編碼，48 位一幀、每 36 ms 一幀。遙控器所有按鍵和旋鈕都已對應清楚，見 [toy-board.md](zh-TW/toy-board.md)，解碼工具 `tools/jc122r_decode.py`。
- 舵機是 5 線（主控讀電位器做閉環），所以從第 5 腳接管比從驅動晶片接管好：主控的功能全部保留。
- 下一步：ESP32 照格式發幀，先用邏輯分析儀比對波形，再撬起第 5 腳接上主控。

## 車輛

| 車 | 說明 |
|---|---|
| X2201（極客者） | 1:22、四驅、260 有刷、2S 7.4V 500 mAh。主要開發對象 |
| K989 | 1:28，ELRS |
| 14303 | 1:14，ELRS（換過接收機） |
| XTS-S10 | ELRS |

有一次「油門沒反應、轉向抖動」，查到最後只是車用電池沒電。

### X2201 的電裝

- 電調 ZERO-Z 2S：內建陀螺儀、5V 1A BEC、燈光輸出、開關。接收機口 ZH1.5 4P：黃 S2、藍 S1、綠 GND、棕 5V（已對實物確認）。
- 舵機原來插在 ZERO-Z 上，由電調的陀螺儀控制。那顆 BEC 只有 1A，要設好端點避免舵機堵轉。階段 1 改由 S3 驅動舵機，5V 改吃主板的 BEC，端點限制照舊。
- 2026-11-13：階段 0 全部通過。ZERO-Z 不再使用。
- 2026-11-16：電調和 5V BEC 都做進主板（DRV8874、LMR51430，BEC 實際約 2–2.5A，受電感限制），電池只接主板。原本考慮的外接 RZ7886 電調已取消。見 [hardware/PLAN.md](../hardware/PLAN.md)。
- 電調要先看到轉向訊號才會解鎖油門。
- 接收機 CYCLONE EP2 2400RX：10×10×6 mm，陶瓷天線，ESP8285，網頁顯示「BETAFPV 2.4GHz Lite RX」，焊盤間距 2.54 mm（使用者確認）。元件面朝上、焊盤朝自己時，由左到右是 RX、TX、5V、GND。
- 圖傳 Walksnail Ascent Lite+：3.0–12.6V。插頭是 **JST1.0（SH）6P**，只有前 4 腳有線：1 紅電源、2 黑 GND、3 白 RX、4 灰 TX。舊文件寫的 4P 是錯的。
- 車殼是合金的，有開窗，天線和 WiFi 距離都要實測。

### EP2 上電卡死

- 現象：接上電調後，上電就卡住（LED 恆亮）。只接電源則正常。
- 原因：電調開機時把 EP2 的 TX 焊盤（ESP8285 GPIO1）拉低，此時開機會失敗。
- 2.7k 串聯電阻**無效**。
- EP2 的 5V 加開關，先開電調再開 EP2：**有效**（2026-11-04 實測）。
- v8 用 RC 延遲做同一件事，電路本身未實測。

## 車載控制板演進

| 版本 | 內容 | 結果 |
|---|---|---|
| v3 `x2201-carrier` | 被動接線板，全插座，EP2 延遲上電 | 封存 |
| v4 | S3-MINI-1，EP2 → CRSF → S3 → PWM | 封存 |
| v5 | 自製 ELRS（C3 + SX1280 + AT2401C）+ C3 主控 | 封存 |
| v6 | S3 裸晶片 + 板載天線、陀螺儀、雙面貼片 | 放棄。一次整合太多，初版風險過高；另有 25 個過孔在焊盤上 |
| v7 | S3-Zero + EP2 手焊 | 被 v8 取代，圖傳插座是錯的 4P |
| v8 | S3-MINI-1 貼片，EP2 手焊，EP2 直接接電調 | 階段 0 驗證後不再需要 |
| v9 | 外接電調，板載 5V 3A 降壓 | 被取代；Q1 防反接的 drain、source 接反 |
| **主板**（原 v10） | SuperMini、板載 DRV8874 電調、板載 BEC、側插 ZH 插座、按鈕開關機、板上 IR LED、EP2 直焊孔 | 2026-11-17 在 JLC 下單，`hardware/x2201-mainboard`（commit `a1125d9`） |

2026-11-16 起，硬體方案寫在 [hardware/PLAN.md](../hardware/PLAN.md)，只保留一塊主板，v3～v9 已從目錄刪除（git commit `56bd000` 之前還找得到）。後續路徑見 [hardware/ROADMAP.md](../hardware/ROADMAP.md)。

以下是 v8 時的決定，已被取代，留作紀錄：v8 第一版盡量精簡，拿掉了車燈、溫度偵測、風扇調速、陀螺儀；EP2 以 PWM 直接接電調（方案 A），因為這條鏈路已經跑通，S3 當機也不影響開車。階段 0 驗證 S3 隔在中間不會讓 EP2 卡死之後，改回 EP2 → CRSF → S3。

## FPV 支架與外殼（`cad`）

- 駕駛視角：Walksnail 攝影機 + 圖傳 + 25 mm 風扇。
- 座艙實測：底部 84 長 × 68 寬，腰線 12，車頂最高 24（mm）。
- `x2201_liner.py` 把內襯掃描點雲轉成高度圖。第一次掃描有破洞，車頂邊緣下方缺資料，要噴顯像劑重掃。
- 待定：內襯開整片擋風玻璃還是鏡頭孔，天線從合金殼哪裡出來。
- repo 裡沒有 CAD 虛擬環境，在 `cad/` 建 `.venv`，見硬體文件。

## 場館網路、配對和車隊管理（2026-11-26）

車和 P4 經 WiFi + MQTT 接場館伺服器（`server/`），車隊頁 `/fleet`（車輛、駕駛台、發現）。流程見 [server/README.md](../server/README.md)、[platform-plan.md](platform-plan.md) 第 4 節。都已實測：USB 布建、免 USB 加入、換駕駛台（免重新上電 21–25 秒，靠接收機自己開熱點約 70 秒）、改短語後寫入 P4 的發射端（31 秒）、P4 顯示車的電量。

踩過的坑：

- **ELRS 接收機只在「這次上電後還沒連上過遙控器」時才自己開熱點**（斷線約 60 秒後；`wifi-on-interval` 可能被設得更長，一號測試車的接收機等了 4–5 分鐘）。連上過就要重新上電，或由連著的發射端下「Enable Rx WiFi」。接收機從 CRSF 串口這端只收綁定、燒錄、模型配對、裝置查詢，車不能自己叫它開 WiFi。
- **接收機在 WiFi 模式不輸出遙控**：寫完設定一定要 `/reboot`，「沒東西要改」時也一樣，否則車沒信號。
- **接收機存了家用 WiFi（options 的 `wifi-ssid`）**：進 WiFi 模式時會連那個網路當用戶端，不開自己的熱點，車找不到。LED 快閃、車掃不到 `ExpressLRS RX`、場館網路上卻出現 `elrs_rx_*` 時就是這個。現在車配對時會順手刪掉。
- **沒有 PWM 輸出的接收機**（獨立 UART 的那種）`/config` 裡沒有 `pwm` 陣列，舊韌體把它當成讀取失敗。
- 車連接收機熱點偶爾被拒（reason 36），馬上再試就好：同一次配對內會重新掃描再試，最多 4 次。
- **發射端（Nano RX-as-TX）**：P4 經 CRSF 參數協議（Lua 選單那套）執行「Enable WiFi」，自動確認，跟遙控器選單一樣不用等。寫 UID 要 POST `/options.json`（要帶相同的 `flash-discriminator`，`customised: true`）。**`GET /options.json` 回的是開機時載入的設定**，寫完讀回永遠是舊的：要重啟後再開一次 WiFi，讀 `/config` 的 `config.uid`（實際在用的）核對。
- **連發射端的熱點常拿不到 DHCP 位址**（連上了但一直沒有 IP，連續兩次），改用固定 IP 10.0.0.77/24、閘道 10.0.0.1，回場館 WiFi 時再開回 DHCP。
- **P4 的 WiFi（板上 C6，esp_hosted）**：要用 esp_hosted 1.4.* + esp_wifi_remote 1.2.5 配合 C6 出廠韌體，3.x 會報 major version mismatch。每個封包都要內部 DMA 記憶體：LVGL 繪圖緩衝降到 24 行、SDIO 佇列 10，WiFi 前約剩 65 KB。在 `esp_wifi_init` 之前呼叫 `esp_wifi_*` 會讓 tlsf 重複釋放、開機循環：state 只在 MQTT 連上後才送。這片 C6 用 reason 205 表示密碼錯；連線重試中掃描會被拒，要先暫停重試。
- **P4 接在 Mac 的 USB 口上會斷電重開**：螢幕、C6 開 WiFi 再加上 Nano 跟車連線發射，USB 口供不上，USB 串口（CH343）整個消失、開機原因是 power-on、沒有任何錯誤訊息。換獨立供電後正常。查的時候先看開機原因和有沒有 panic 輸出，不要先懷疑新程式。
- 開 CH343 串口可能會讓 P4 重開；串口被別的程式（瀏覽器的 Web Serial）佔著時燒錄會失敗。
- 事件處理函式（WiFi event）裡不要 printf：系統事件任務的堆疊會爆，`CONFIG_ESP_SYSTEM_EVENT_TASK_STACK_SIZE=4096`。
- **車隊頁上設備常常一下離線又上線**：MQTT keepalive 5 秒時，伺服器 7.5 秒沒收到東西就判離線，WiFi 稍卡一下就超過（車約每 2 分鐘一次，P4 也會）。改成 keepalive 10 秒、關掉 WiFi 省電（`WIFI_PS_NONE`），頁面上離線 20 秒內顯示「重連中」。代價：拔電池後約 15 秒才顯示離線。2.4 GHz 和 ELRS 同頻互擾是否也有影響，還沒證實。
- **指令剛好在設備重連時送出會遺失**（MQTT 是 clean session）：設備收到指令都要馬上回一聲，伺服器 10 秒沒收到就標失敗、讓人重按；以前會卡在「已送出」4 分鐘。
- 裝置在車隊頁被刪掉後，它原本的 MQTT 連線不會被踢掉，要等它重連時才被拒；被拒兩次就丟掉登入、重新要求加入（出現在「發現」）。
- macOS 送 `255.255.255.255` 廣播會 No route to host，要用子網廣播（例如 192.168.5.255）；裝置端兩個都送。
- 車由名稱和 MAC 識別，頁面上沒有車號。紅外計圈幀只能帶 1–15 的號碼（拱門靠它分車），這個號碼由伺服器在車加入時自動分配、不重複，車回報的不一樣就自動改回去（`server/internal/fleet/ir.go`）；營運頁建場次時按車名選車。一個場館最多 15 台車。
- **連網沒有拖慢遙控**（2026-11-26 實測）：車每秒收到 246.7 幀（ELRS 250 Hz 全收到），壞幀 0；P4 連著伺服器時，連續 60 秒 CRSF 每 4 ms 一幀，最長間隔 4.5 ms，沒有晚到 2 ms 以上的。要注意 esp_hosted（優先級 23）和 lwIP（18）的任務沒綁核心，比 CRSF 發送（10）高；目前量不到影響，之後網路流量變大要再量（`net timing`）。
- 中文字型是子集：介面加了新字要跑 `fonts/gen_fonts.sh` 重新產生，否則顯示成方塊。

## 計圈

四台車同場。車端：X2201 的 IR LED 在主板上（D6，IO5 經 AO3400），其他車用應答器小板。終點拱門：`firmware/lap-arch`，6 個 TSOP38238 接 ESP32-C3，見 [docs/zh-TW/lap-arch.md](zh-TW/lap-arch.md)，還沒實機測試。

- 發射器 CH32V003J4M6 + AO3400 + 940 nm LED，38 kHz（`firmware/transponder`，`hardware/transponder`），還沒上機驗證。
- 幀格式：4T 訊號、2T 間隔的起始，8 位元 LSB 先傳（1T 訊號，1T 或 2T 間隔），ID 加反碼，1T 停止位，T = 400 µs。幀間隨機 4–12 ms。
- 車號在燒錄時指定：`make flash CAR=n`，跳線為備用。
- 編譯用 ESP-IDF 的 riscv32 GCC，`make build PREFIX=riscv32-esp-elf`；需要 ch32fun、minichlink、WCH-LinkE。

## 電路板流程

- 產生器：`hardware/pcbgen.py`、`schgen.py`，各板的 `gen_pcb.py`、`gen_sch.py`，用 KiCad 內建的 Python 執行。
- 佈線用 Freerouting 1.9.0（`-mt 1`），同樣輸入結果相同，因此可重用 `.ses`。
- KiCad 匯入 SES 時會停在螺絲孔的 placement 區塊，之後的網路全部遺失，要先去掉該區塊。
- 用 `rules()` 設定網路類別要在匯出 DSN 之前，否則線寬全部變成 0.2 mm，DRC 也查不出來。
- 4 層板上，要把內層標成 power，Freerouting 才不會走訊號；每個 GND 焊盤先放過孔再佈線。
- 懸空走線要用 uuid 刪除；用座標比對會誤刪相鄰走線。
- **DRC 通過不等於電路正確**：要核對網路（曾把 IR 打成兩個網路）、線寬，以及 SMD 焊盤上有沒有過孔。
- 嘉立創規則：線寬、間距 0.15 mm，過孔最小 0.45 mm。
- 嘉立創的零件模型方向常和 KiCad 不同，每次都要看貼片預覽：每顆有方向的零件，粉紅色第 1 腳圓點要落在絲印三角形那一角。修正在 `gen_pcb.py`：`CPL_TURN` 依封裝、`CPL_TURN_VALUE` 依料號（同封裝不同料，模型可能差 180°，例如 1N4148WS 和 B5819WS）、`CPL_SHIFT` 修位置偏移、`CPL_CENTRE` 給直插 LED 用焊盤中點。**不要用位號當鍵**：位號換板就換了零件，舊表會轉錯零件。
- 只改零件數值時，用 `REUSE_SES=1 FAB=1` 重新產生，再逐層比對 Gerber 的幾何內容（KiCad 每次輸出的元素順序和光圈編號不同，直接 diff 沒有意義）。
- JLC 經濟型貼片不支援部分零件（例如 ST 的 LSM6DS 系列陀螺儀都只能用標準型，加約 200 元）；JLC 的貼片庫存和立創商城的庫存是分開的。
- 同型號不同品牌要看規格書：立創上「ICM-42688-P（Tokmas）」和 TDK 原廠的腳位、暫存器、雜訊都不同。
- 側插插座的塑膠本體會超出板邊約 0.1 mm：工藝邊要接在沒有插座的兩邊，拆邊條時往背面掰。

## 協作偏好

- 回覆一律使用繁體中文；程式碼、註解和 commit 訊息維持英文。
- 硬體方案改動要先討論，不要自己換掉已驗證的流程。
- 使用 brew 安裝前先詢問，不改全域 git 設定，commit 和 push 要使用者明確要求。
- 重新燒錄前說明原因。
