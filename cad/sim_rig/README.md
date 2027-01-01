# 赛车座舱 3D 仿真

真实比例（mm），坐标和 `../p4_cluster.py` 一致：x 向右，y 离开驾驶员，z 向上，底座顶面 z = -32。

表盘现在用前探低位版 `cluster_low.py`：前框、屏幕、螺丝沿用 `../p4_cluster.py`，只换后壳；单独跑它会查装配并导出打印文件 `print/cluster_low_front.stl`、`print/cluster_low_body.stl`（位置已由用户确认，还没试印）。

成品：`h5/index.html`（发给别人看的手机版，全屏无按钮，源文件 `show.js` + `show.html`，打包要有 bun），`sim_rig.html`（带调节的离线网页），`sim_rig.blend`，`out/` 里是 Blender 渲染图。

## 重新生成

`../p4_cluster.py`、`cluster_low.py` 或 `dims.py` 改了以后，在本目录按顺序跑：

```
../.venv/bin/python check.py     # 建零件，查碰撞和遮挡（约 2 分钟；只建零件用 parts.py）
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P scene.py
../.venv/bin/python page.py
```

`track.py` 只负责生成显示器里的赛道画面，平时不用跑。转方向盘：在 Blender 里改 `wheel_pivot` 的 Y 旋转。

## 尺寸和来源

| 项目 | 数值 mm | 来源 | 性质 |
|---|---|---|---|
| R5 Pro 顶面两孔中心距 | 70 | 说明书 PDF 第 3 页（印刷页码 1）俯视图标注 | 官方标注 |
| R5 Pro 高 / 含快拆总长 | 122.4 / 159.7 | 同上，侧视图标注 | 官方标注 |
| 正面四孔 | 65 × 65 | 同上，正视图标注 | 官方标注 |
| 机身宽 / 机身长 | 126.9 / 105.7 | 同一图按比例量 | 量图 ±0.5 |
| 孔线到机身前端面 | 22.4 | 同一图按比例量 | 量图 ±0.5 |
| 顶面两条平台 | 离中线 27–46，前后约 14–101（外侧 27–91） | 同一图按比例量 | 量图 ±1 |
| 顶面起伏 | 中后部（离前端约 79）比前沿高约 1.2 | 同一图侧视轮廓 | 量图 ±0.3 |
| 顶面孔螺纹、深度 | M3 为沿用原设计；深度未知 | 说明书没写 | 未知 |
| 盘圈宽 / 铝板厚 | 280 / 4 | kjell.com、mozaracing.com 商品页 | 公开 |
| 盘圈轮廓 | 描图 | 官方正面图；按 280 缩放后六孔分布圆 55.0，与 MOZA 支持页图纸一致 | 描图 |
| 盘面到机身前端面 | 127 | 说明书第 5 页装配图量圆盘中心 129；用户照片反算约 130 | 估计 ±10 |
| 显示器 27 / 32 / 34 / 49 寸外形 | 612×363 / 710×425.5 / 808×367.5 / 1148×363.5 | AOC 27G2、CQ32G2SE、CU34G2，三星 G9 规格页 | 公开 |
| 显示器 24 寸外形 | 540×321 | 按 23.8 寸面板估 | 假设 |
| 支架 | 落地总长 1420，外宽 540，显示器架高 1200，方向盘板离地 630，显示器板孔 865–1065 | 用户给的卖家尺寸图 | 官方标注 |
| 座椅 | 总高 1120，靠背高 920，肩宽 560，靠背宽 510，坐垫宽 560，坐面高 320，座位安装面 180 | 同上（坐垫宽首位数字模糊，按比例读作 56 cm） | 官方标注 |
| 踏板板 / 换挡板 | 450 × 370，前缘高 175（10° 时） / 165 × 125，高 400 | 同上 | 官方标注 |
| 圆管直径 | 50 | 图上没标，按比例吻合 | 估计 |
| 踏板 | 长 330 | 说明书第 6 页外形，比例为假设 | 假设 |
| 眼睛 | 高出方向盘中心 330，离盘面 620 | 坐面 320 + 坐姿眼高约 700 推算 | 假设 |
| 显示器位置 | 屏幕面在 y = 330，中心 z = 212（离地约 996），默认 32 寸曲面 | 无 | 假设 |
| 方向盘中心离地 | 691 | 方向盘板 630 + 底座半高 | 推算 |

来源网址：
- 说明书：`R5 Pro套装.pdf`（用户提供）
- https://mozaracing.com/pages/r5-pro-bundle
- https://support.mozaracing.com/en/support/solutions/articles/70000635191-product-dimensions-installation-diagram
- https://www.kjell.com/se/produkter/tv-spel-gaming/ratt-och-pedaler/moza-racing-es-formula-wheel-rim-mod-p66718
- https://www.aoc.com/mt/gaming/monitors/27g2_bk ，https://www.aoc.com/uk/gaming/monitors/cq32g2se ，https://aoc.com/uk/gaming/products/monitors/cu34g2-bk
- https://image-us.samsung.com/SamsungUS/home/computing/monitors/gaming/ls49cg954enxza/G95CSpecSheetVF.pdf

## 前探低位表盘

| | 原来 | 现在 |
|---|---|---|
| 画面下边缘高出底座顶面 | 53.6 | 6.2 |
| 画面上边缘高出底座顶面 | 133.8 | 86.4 |
| 外壳比底座前端面靠前 | -（在底座上方） | 51.4 |

- 外壳底边离快拆套环 10；离换挡拨片 32；离握把 59。方向盘转一圈（每 5°）不碰。
- 再往下就会顶到快拆套环，这是居中放的最低位置。
- 方向盘回正时画面挡住 0%（眼睛高出中心 100–400 都是）。转 45° / 90° 挡住：高 200 时 24% / 61%，高 300 时 15% / 48%。
