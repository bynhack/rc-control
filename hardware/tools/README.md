# 工具

`freerouting-1.9.0.jar`：[Freerouting](https://github.com/freerouting/freerouting) 1.9.0 官方發行檔，未經修改，授權為 GPL-3.0，原始碼見其 GitHub 的 v1.9.0 標籤。板子的 `gen_pcb.py` 用它自動佈線，需要 Java 17。

`kicad10_nets_to_v9.py`：把 KiCad 10 的 `.kicad_pcb` 裡的網路改寫成 KiCad 9 的寫法（編號的網路表），給還讀不了 v10 的匯入器用，例如嘉立創 EDA 專業版。只改網路和版本號，其餘原樣。
