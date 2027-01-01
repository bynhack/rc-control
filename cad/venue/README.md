# 赛车体验馆 3D 场景

- `venue.html`：双击就能看，单文件、不用联网，可以看全景、看各区、走进店里、坐进车里。
  - 电脑：拖动旋转，滚轮缩放；走路用 W A S D 或点地面。
  - 手机、平板：竖屏横屏都行。单指旋转，双指缩放；走路用左下摇杆，拖动画面转头，点地面会走过去；车里也能拖动转头。
  - 手机上要用网址打开（放到网站或店内服务器上）。微信、文件 App 里直接点开文件，多半显示不出 3D。
  - 画面跟不上时会自动降低清晰度。
- `venue.blend`：Blender 源场景。
- `out/`：渲染图。

## 尺寸来源

都写在 `plan.py`，每个数后面有标记：`[D]` 图纸标注，`[S]` 按图纸比例量的，`[M]` 从赛道模型量的，`[A]` 我假设的。

- 竞速区、漂移区的赛道按 `FPV赛道1(1)-XXL` 模型 1:1 做，桌面 6×4 m。**简单的那条是竞速赛道（一圈 24 m），多层的那条是漂移赛道（一圈 40 m）**，这是客户确认的。
- 护栏朝路面的两侧是黄黑斜条（一黄一黑 66 mm），外侧和顶面是白色。支撑照模型做：竞速赛道高处全是实心墙；漂移赛道是 5 段实心墙、17 根直径 200 mm 的直圆柱、3 个门架。墙的起止点在 `track.py` 的 `solid` 里。
- 圆柱是直筒，没有墩子和顶托。漂移赛道的圆柱、支撑墙和门架贴灰色岩石贴纸（客户要实际做成贴纸贴上去，纹理是客户选的）；护栏不贴，外侧和顶面是白色。
  - `tex/ph_pier.jpg`：绕柱一圈，628×628 mm，柱子只用最下面 300 mm，左右接得上。
  - `tex/ph_rockwall.jpg`：长墙用，1680×420 mm，左右接得上，同一条裂纹不会每 420 mm 重复。
  - 贴纸是平的，所以明暗画在图里，没有凹凸。素材是 2K 照片（420 mm 宽），按实际尺寸约 124 dpi，想更清晰要换更高清的原图。
  - 印刷文件和尺寸清单在 `stickers/`，用 `../.venv/bin/python photos.py print` 生成，再用 `../.venv/bin/python sticker_svg.py` 转成 SVG。
- 竞速赛道的支撑墙、下沉段两壁目前是暖色砂岩砌石，墙顶一条浅色石线。想换成同样的灰岩石，改 `track.py` 的 `SKIN`。
- 只重做这些贴图：`../.venv/bin/python photos.py stone`。
- 大沙盘没有模型，护栏和桥墩用了和漂移赛道同样的样式。
- 两张小沙盘不贴墙：后面留 1.1 m 站人，前面到座舱约 0.9 m。为此座舱往玻璃一侧挪了，和平面图不同。
- 座舱是开放式的，只有 `../sim_rig` 那套支架、座椅和显示器，没有外壳。
- 遥控车按商品图做，220×90×65 mm。M 车身照尺寸图的侧面和正面描；B、F、G 只有斜视图，轮廓是目测的。车身上看不清的小字用虚构词代替。
- 三张沙盘和货架上都是同一款 22 cm 的车，1:1 大小，车底没有灯。
- 沙盘上的树、看台、维修站、房子、小人都按 1:21 做，和车同一比例。样式是我配的。街灯约按 1:13 缩，比真实比例高一点。
- 大沙盘没有模型，走向是照平面图描的，10×5 m。图纸写 10000×8000，但店面进深一共只有 8 m。
- 竞速区、漂移区墙上各两台电视：左边是比赛排名，右边是车载实时画面。排名就是运营系统的大屏页（`server/internal/web/static/screen.html`）。网页里按场景里的车过拱门的时间实时计圈，车手名字是示例，没有连运营系统的服务器。
- 层高 4.2 m、门高、灯、管线、家具款式是假设的。插座、开关、消火栓、报警按钮、安全出口灯、摄像头、喇叭、配电箱、沙盘上的急停盒只是示意，位置和数量不能当施工或消防依据。
- 窗外的街道、路灯和对面的楼是配景，不是店铺的真实周边。

下面的命令都先要这一行：

```bash
BL=/Applications/Blender.app/Contents/MacOS/Blender
```

## 实拍素材

地面、墙、沥青、草地、树皮、木板等贴图，以及枝叶、草、岩石、盆栽、手工具、工具箱、轮胎、街灯等 44 个扫描模型，来自 [Poly Haven](https://polyhaven.com)，CC0 许可，可以商用，不用署名。原件约 620 MB，放在 `assets/`，不进 git；删掉后用 `python3 -I fetch.py assets` 能重新下载。

素材更新后按这个顺序重做（平时不用跑）：

```bash
../.venv/bin/python photos.py
```

```bash
$BL -b --factory-startup -Y -P scans.py && ../.venv/bin/python photos.py scans
```

```bash
$BL -b --factory-startup -Y -P sprigs.py && ../.venv/bin/python foliage.py
```

小人是自己建的模型，改姿势、衣服后跑：

```bash
$BL -b --factory-startup -P people.py
```

## 重新生成

出图并保存 `venue.blend`（可只写要的镜头名，`s=` 是采样数）：

```bash
$BL -b --factory-startup -P build.py -- s=128 save plan bird_w race
```

更新网页：改了形状先跑 `geo`，改了灯光或墙地面再跑 `maps`，最后打包。

```bash
$BL -b --factory-startup -P export.py -- geo
```

```bash
$BL -b --factory-startup -P export.py -- maps
```

```bash
../.venv/bin/python page.py
```

换赛道模型：用 `read_obj.py`、`trace.py` 重新提取 `data/tracks.json`，再走上面的步骤。

看任意一个角度（图存到 `build/`，六个数是相机位置和目标点，最后是视角）：

```bash
$BL -b --factory-startup -P build.py -- s=48 look=test,2.6,2.6,1.65,0.4,4.0,1.15,62
```

改车身涂装：改 `liveries.py`，跑它重画贴图，再出图或打包。

```bash
../.venv/bin/python liveries.py
```

运营系统的大屏页改了样式后，重新截图给效果图用（要装 Chrome），网页里的那份在 `board.js` 里改：

```bash
../.venv/bin/python board.py
```

## 文件

| 文件 | 内容 |
|---|---|
| `plan.py` | 全部尺寸 |
| `shop.py` | 店面、隔断、灯、管线，以及陈设的摆放 |
| `fittings.py` | 结构细节：墙板拼缝、风管吊杆、插座、标识、电视、座舱走线、沙盘包边、窗外街景 |
| `furniture.py` | 工具柜、工具、咖啡机、头盔、展示车等单件 |
| `cars.py` / `liveries.py` | 8 款遥控车的车身 / 涂装贴图和包装盒 |
| `track.py` | 三条赛道、地形，以及配景的摆放 |
| `props.py` | 树、石头、看台、维修站、房子等 |
| `people.py` | 观众和工作人员的模型 |
| `photos.py` / `scans.py` / `sprigs.py` / `foliage.py` | 实拍素材的处理：材质贴图 / 扫描模型减面 / 拍枝叶 / 拼成枝叶贴图和色板 |
| `build.py` | 组装、灯光、镜头 |
| `board.py` / `board.js` | 比赛排名屏：给效果图截图 / 网页里实时画 |
| `export.py` / `page.py` | 烘焙光照 / 打包网页 |
| `viewer.js` / `viewer.html` | 网页交互；观众、货架小车、小轮胎堆离远了自动换成简化模型 |
