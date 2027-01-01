# 元器件规格书

2026-12-10 从用户的下载目录挪进来，文件名改成了「立创料号_厂商_型号」。查参数以这里的 PDF 为准，不要凭记忆。

| 文件 | 元器件 | 用在哪 |
|---|---|---|
| `SA8336-CN-V1.2.pdf` | 矽塔 SA8336，有刷电机驱动 | 扩展板 V3 的 U5（SA8336E）；原车主电机驱动（SA8336D） |
| `SA8301S.pdf` | 矽塔 SA8301S，小电流有刷电机驱动 | 扩展板 V3 的 U6；原车转向驱动 |
| `C7543671_CJ_CJQ4406A.pdf` | 长晶 CJQ4406A，N 沟道 MOS，SOP-8 | 扩展板 V3 的 Q1（防反接，2026-12-10 换）；原车电池负极那颗 |
| `C462646_ADI_LTC2950-2.pdf` | ADI LTC2950-2，按键开关机控制 | 扩展板 V3 的 U8 |
| `C683782_ADI_LTC2954-1.pdf` | ADI LTC2954-1，按键开关机控制 | 选型时对比过，没有用 |
| `C52917434_WS2812B-2020-V6.pdf` | WS2812B-2020-V6，RGB 灯珠 | 核心板 V3 的 D7 |
| `C965555_WS2812B-2020.pdf` | WS2812B-2020（老款） | 选型时对比过，没有用 |
| `C2765186_SHOUHAN_TYPE-C-16PIN-2MD(073).pdf` | 首韩 Type-C 16P 座 | 扩展板 V3 的 J1 的兼容料（BOM 里现在是 C165948） |
| `C668616_SHOUHAN_1.25-5P-WT.pdf` | 首韩 1.25 mm 5P 卧贴座 | 扩展板 V3 的 J2（舵机座） |
| `C3029389_XUNPU_WAFER-MX1.25-5PCB.pdf` | 讯普 MX1.25 5P 座 | 选舵机座时对比过，没有用 |
| `XUNPU_WAFER-PH2.0-NPWB.pdf` | 讯普 PH2.0 卧贴座系列 | 选型时看过；扩展板 V3 上已不用 PH2.0 |
| `KUANGTONG_0603_red_LED.pdf` | 匡通 0603 红光 LED | 2026-11-25 下载的，现在的 V3 板上没有用 |
| `CADDXFPV_ASCENT_Lite+_quick_start.pdf` | CADDXFPV ASCENT Lite+ 图传快速上手指南 | 图传模块（接扩展板的 J5） |
| `C9070_CJ_CJ78M05.pdf` | 长晶 CJ78M05，5V 线性稳压，TO-252-2L | 扩展板 V3 的 U2、U3（2026-12-10 换） |
| `C21706_CJ_CJ7805.pdf` | 长晶 CJ7805，5V 线性稳压，1.5 A，TO-252-2L（和 CJ78M05 同封装同脚位） | 候选：替换扩展板 V3 的 U2 / U3（2026-12-10 从立创下载，未定） |
| `C7420331_HJC_B5819WS.pdf` | 宏嘉诚 B5819WS，肖特基二极管，SOD-323 | 扩展板 V3 的 D1（和 BOM 料号一致） |
| `C20634975_FOSAN_AO3401.pdf` | 富信 AO3401，P 沟道 MOS，SOT-23 | 扩展板 V3 的 Q4；注意 BOM 里的料号是 C15127，不是这颗 |
| `C20628874_FOSAN_AO3400.pdf` | 富信 AO3400，N 沟道 MOS，SOT-23 | 核心板 V3 的 Q4；注意 BOM 里的料号是 C20917，不是这颗 |
| `C20617903_UMW_SN74AHCT1G125.pdf` | 友台 SN74AHCT1G125，电平缓冲 | 扩展板 V3 的 U7。**C20617903 是 DBVR = SOT-23-5，板上封装是 SC-70-5，装不上**；规格书里 SC-70-5 的型号是 DCKR |
| `C52140417_74AHCT1G125GV.pdf` | 74AHCT1G125GV，电平缓冲 | 同上。**GV = SOT23-5L，装不上**；SOT353（SC-70-5）的型号是 GW |
| `TI_SN74AHCT1G125.pdf` | TI SN74AHCT1G125 原厂规格书 | 同上，参考用（DCK = SC-70-5） |
| `C22365427_MSKSEMI_AP2112K-3.3.pdf` | 美森科 AP2112K-3.3（MS），3.3V 稳压，SOT-23-5 | 核心板 V3 的 U3；BOM 里的料号是 C51118（原厂 Diodes），脚位相同 |
| `C2980299_ESPRESSIF_ESP32-S3-MINI-1U-N8.pdf` | 乐鑫 ESP32-S3-MINI-1U-N8 模组 | 核心板 V3 的 U1（和 BOM 料号一致） |
| `C5267406_ST_LSM6DSV16X.pdf` | ST LSM6DSV16X，六轴陀螺仪 | 核心板 V3 的 U2（和 BOM 料号一致） |

还没有存规格书的料（在用，但这里没有 PDF）：KXT331LHS（BOOT 按键）。阻容不单独存。
