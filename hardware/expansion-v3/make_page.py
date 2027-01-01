"""Builds preview.html: one page with the V1 / V3 size comparison, both V3 boards' faces with their parts numbered,
and the stacked renders. Run after ../core-v3/gen_pcb.py and gen_pcb.py:  python3 make_page.py   (needs Pillow)"""
import base64
import io
import os
import subprocess
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.dirname(HERE)
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
TMP = tempfile.mkdtemp()


def face(pcb, side, w_mm, h_mm, px):
    """A board's face, cropped to the board itself (a plug hanging past the edge is cut off), as a data URI."""
    png = os.path.join(TMP, "f.png")
    subprocess.run([CLI, "pcb", "render", "--side", side, "--width", "1400", "--height", "1400", "--zoom", "0.85", "-o", png, pcb],
                   check=True, capture_output=True)
    im = Image.open(png)
    k = 0.85 * 1349.4 / max(w_mm, h_mm)          # px per mm of this render: 28.675 on a 40 mm board (measured)
    cx, cy = im.width / 2, im.height / 2 + 0.5
    im = im.crop((round(cx - w_mm * k / 2), round(cy - h_mm * k / 2), round(cx + w_mm * k / 2), round(cy + h_mm * k / 2)))
    im = im.resize((px, round(px * h_mm / w_mm)), Image.LANCZOS)
    return uri(im)


def uri(im):
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def shot(name, px):
    im = Image.open(os.path.join(HERE, name))
    im = im.crop(im.getbbox())
    return uri(im.resize((px, round(px * im.height / im.width)), Image.LANCZOS))


CORE, EXP, V1 = (os.path.join(HW, p) for p in ("core-v3/core-v3.kicad_pcb", "expansion-v3/expansion-v3.kicad_pcb",
                                               "x2201-mainboard/x2201-mainboard.kicad_pcb"))
IMG = {"v1": face(V1, "top", 40, 40, 640), "v3": face(EXP, "top", 40, 40, 640), "v3b": face(EXP, "bottom", 40, 40, 640),
       "ct": face(CORE, "top", 20, 25, 480), "cb": face(CORE, "bottom", 20, 25, 480),
       "s1": shot("expansion-v3_stack.png", 900), "s2": shot("expansion-v3_stack_rear.png", 900),
       "s3": shot("expansion-v3_stack_side.png", 900)}

# the numbered parts: (x, y in the board's own mm, seen from the top; text). A bottom face is drawn mirrored
CORE_TOP = [(10, 9, "主控模组 ESP32-S3-MINI-1U（15.4 × 15.4 mm，图上是方块）"), (4.7, 1.8, "天线座（三代小座），接外置天线"),
            (4.5, 18.45, "BOOT 键（按住它再上电，进烧录模式）。没有复位键"),
            (10, 18.45, "陀螺仪 LSM6DSV16X（焊盘在芯片底下，所以放正面，和模组一起用加热台焊）"), (15.5, 18.45, "RGB 状态灯，2 × 2 mm（5V 经一颗二极管供电）"),
            (7.5, 23.3, "EP2 的 4 个焊孔：−、+、T、R。没焊 EP2 时也是烧录口"), (15.1, 23.3, "计圈 IR LED 的 2 个焊孔（3 mm 直插）"),
            (1.1, 12, "排针，1.27 mm，左右各 19 针，针朝下焊到扩展板")]
CORE_BOT = [(5.2, 2.8, "3.3V 稳压 AP2112K（底面最高的零件，约 1.45 mm）"), (9.3, 2.8, "稳压输入的 1 µF 和 5V 入口的 10 µF"),
            (12.1, 2.9, "RGB 灯供电的二极管（5V 降到约 4.3V）"), (15.0, 3.0, "EN 脚的上拉和延时"),
            (5.8, 7.6, "模组 3.3V 的电容：100 nF、稳压输出的 1 µF、22 µF，从上往下"),
            (5.8, 13.7, "电池电压分压（100k / 22k）和滤波电容"),
            (14.5, 9.5, "计圈 IR LED 的驱动管"), (14.5, 12.2, "驱动管的下拉电阻"), (14.3, 14.2, "IR LED 的限流电阻"),
            (5, 19.55, "两颗 1 kΩ：让 EP2 的孔兼做烧录口"), (11.3, 20.6, "陀螺仪的两颗电容（各挨着一个电源脚的过孔）"),
            (15, 18.3, "上面一颗是 RGB 灯的电容，下面两颗是 I2C 的上拉电阻")]
EXP_TOP = [(10, 28, "核心板（在扩展板上方 2.5 mm，它正下方的正面不放零件）"), (9.5, 2.2, "电池焊线焊盘：左 B−、右 B+"), (9.5, 6.1, "防反接管（紧挨电池焊盘）"),
           (19.55, 2.2, "电机焊线焊盘 MA / MB，车头板边"), (19.55, 10.2, "有刷驱动 SA8336E：输出脚正对电机焊盘（散热焊盘随正面在加热台上焊；中间的孔是备用，没焊透时从底面用烙铁补锡）"),
           (19.55, 5.4, "电机两端的 100 nF，跨在两块电机铜皮之间"), (24.5, 11.4, "SA8336E 的 VM 电容：100 nF、22 µF，紧挨 VM 脚"),
           (31.0, 2.3, "原车 5 线舵机座 PicoBlade 5P"), (34.5, 12.0, "灯的电平缓冲 74AHCT1G125 和它的电容、下拉，紧挨灯焊盘"),
           (27.6, 37.4, "Type-C（车尾，伸出板边 1.1 mm）：烧录、看日志，也能单独供 5V"), (2.1, 9.3, "风扇焊盘 FAN：+ / -"), (37.9, 12.0, "灯焊盘 LED：5V / D / G"), (37.9, 20.9, "电源键焊盘 SW：1 脚 BTN_A（经 R2 1k 接电池）、2 脚 PWR_KEY"),
           (36.6, 30.5, "图传座 SH1.0 6P（右板边，口朝右）"), (22.28, 29.71, "M2 固定孔（和 V1 同位置）"),
           (28.71, 7.68, "定位柱孔（和 V1 同位置）"), (28.0, 19.5, "开关机（分立，照 V1 / V2）：R2、Q6、R28 在电源键旁，D4 / D5 把按键和核心板 PWR_HOLD 并到 EN_SW，Q7 拉低 P 管栅极。按住开机，固件拉高 PWR_HOLD 后松手；长按由固件关"),
           (29.0, 25.4, "P 管 AO3401：整车电源开关，漏极（VSW）就近接图传和底面的两颗稳压"), (28.2, 29.0, "P 管栅极的阻容 R22 / R21 / C23（一行）")]
EXP_BOT = [(12.4, 22.9, "U2 稳压 CJ7805（5V：核心板、灯、风扇、Type-C 那一路）：散热片下面整片地铜，22 个过孔接内层地"),
           (24.6, 15.2, "U3 稳压 CJ7805（5V_STEER：只给转向 H 桥）：散热片下面整片地铜，8 个过孔"),
           (12.0, 13.5, "U2 的输入、输出电容 C1 / C3，前面是保护二极管 D2（阴极接 VSW，阳极接 5V）"),
           (26.2, 25.6, "U3 的输入、输出电容 C4 / C5，后面是保护二极管 D3（阴极接 VSW，阳极接 5V_STEER）"),
           (35.7, 3.05, "转向 H 桥 SA8301S，在舵机座正下方，贴右边让开定位柱"), (33.64, 15.0, "220 µF 储能电容 C10 的位置：不贴（CJ7805 规格书：输出电容超过 20 µF 要在输入串电阻，这里没有），焊盘留着备用"),
           (29.7, 1.55, "转向 H 桥 VDD 的 100 nF，挨着它的 VDD 脚"), (34.4, 7.35, "转向电机两端的 100 nF"),
           (19.55, 10.2, "SA8336E 散热焊盘的孔（备用）：正面加热台没焊透时，烙铁从这里补锡（周围不放零件）"),
           (5.0, 28.0, "核心板左排脚旁边的电阻电容：KILL 上拉、AUX1 / AUX2 下拉、电位器滤波"),
           (27.6, 37.8, "Type-C 的 CC 电阻（一对，两个定位销中间）"), (30.0, 31.3, "Type-C 的 VBUS 二极管"),
           (36.2, 30.1, "图传串口电阻和电容（一列，在图传座下面）"), (10.0, 9.8, "防反接管的栅极电阻"), (1.11, 16.5, "核心板的两排焊点，从这里一直到板尾")]


def annotated(key, w, h, marks, mirror, px_mm, title):
    dots = "".join('<i style="left:%.1fpx;top:%.1fpx">%d</i>' % (((w - x) if mirror else x) * px_mm, y * px_mm, n + 1)
                   for n, (x, y, _) in enumerate(marks))
    items = "".join("<li>%s</li>" % s for _, _, s in marks)
    return ('<div class="ann"><div><h3>%s</h3><div class="pic" style="width:%dpx;height:%dpx"><img src="%s" alt="">%s</div></div>'
            '<ol>%s</ol></div>' % (title, w * px_mm, h * px_mm, IMG[key], dots, items))


HTML = r'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>X2201 V3 预览：核心板和扩展板</title>
<style>
*{box-sizing:border-box}
body{margin:0;font:15px/1.55 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif;background:#f4f5f3;color:#1d241f}
header{padding:16px 18px 8px}h1{font-size:20px;margin:0 0 2px}header p{margin:0;color:#5c665f;font-size:13px}
nav{position:sticky;top:0;z-index:6;background:#fffffff2;border-bottom:1px solid #d9ddd8;padding:8px 18px;display:flex;gap:16px;flex-wrap:wrap;font-size:14px}
nav a{color:#22432f;text-decoration:none;font-weight:600}
section{padding:6px 18px 22px;border-bottom:1px solid #d9ddd8}h2{font-size:17px;margin:16px 0 4px}h3{font-size:14px;margin:10px 0 6px}
.sub{color:#5c665f;font-size:13px;margin:0 0 10px;max-width:820px}
.bar{display:flex;flex-wrap:wrap;gap:10px 22px;align-items:center;margin:8px 0 4px}
.bar label{display:flex;align-items:center;gap:8px;font-size:13px}
.seg{display:inline-flex;border:1px solid #9aa59d;border-radius:8px;overflow:hidden}
.seg button{border:0;background:#fff;padding:6px 14px;font:inherit;font-size:13px;cursor:pointer;color:inherit}
.seg button.on{background:#22432f;color:#fff}
#stage{padding:14px 0;display:flex;flex-wrap:wrap;gap:26px;align-items:flex-start;overflow:auto}
figure{margin:0}figcaption{font-size:13px;margin-top:8px;max-width:340px}
.board{position:relative;background:repeating-conic-gradient(#e6e9e4 0 25%,#f4f5f3 0 50%) 0 0/16px 16px;outline:1px dashed #9aa59d}
.board img{position:absolute;left:0;top:0;width:100%;height:100%;display:block}
.rect{position:absolute;border:2px solid #c2410c;background:#c2410c1f;font-size:11px;color:#9a3412;display:flex;align-items:center;justify-content:center;text-align:center}
.dim{font-size:12px;color:#5c665f;margin-top:4px}
#overlay{display:none}
.ruler{height:14px;border:1px solid #1d241f;border-top:0;position:relative;font-size:11px;margin:4px 0 22px}
.ruler span{position:absolute;top:14px;left:0;white-space:nowrap}
#card{height:26px;background:#22432f;color:#fff;font-size:11px;display:none;align-items:center;justify-content:center;border-radius:3px;margin:6px 0}
table{border-collapse:collapse;font-size:13px;background:#fff;margin:6px 0}
td,th{border:1px solid #d9ddd8;padding:5px 10px;text-align:left;vertical-align:top}th{background:#eceeea}
.ann{display:flex;flex-wrap:wrap;gap:8px 26px;align-items:flex-start;margin-bottom:14px}
.pic{position:relative;outline:1px dashed #9aa59d;background:#fff}
.pic img{width:100%;height:100%;display:block}
.pic i{position:absolute;transform:translate(-50%,-50%);width:20px;height:20px;border-radius:50%;background:#c2410c;color:#fff;font:700 11px/20px -apple-system,sans-serif;text-align:center;font-style:normal;box-shadow:0 0 0 2px #fff}
.ann ol{margin:34px 0 0;padding-left:22px;font-size:13px;max-width:430px}.ann li{margin-bottom:4px}
.shots{display:flex;flex-wrap:wrap;gap:16px}.shots figure{max-width:560px}.shots img{width:100%;background:#fff;border:1px solid #d9ddd8}
.warn{background:#fff7ed;border-left:4px solid #c2410c;padding:8px 12px;font-size:13px;max-width:820px;margin:10px 0}
</style></head><body>
<header><h1>X2201 V3 预览：核心板和扩展板</h1>
<p>@DATE@。两块板都接了网络、4 层布通；扩展板按第五轮摆位（去掉 UWB）重新布线，DRC 0 错误、0 未连接（8 条丝印压板边的告警）。都没有打样、没有上电。图上的插座、按键、模组是方块，不是真实外形。</p></header>
<nav><a href="#size">大小对比</a><a href="#core">核心板</a><a href="#exp">扩展板</a><a href="#stack">叠在一起</a><a href="#flash">烧录</a><a href="#open">没验证的</a></nav>

<section id="size"><h2>大小对比：V1 和 V3</h2>
<p class="sub">同一个比例，从正上方看，上边是车头。</p>
<div class="bar">
 <span class="seg" id="mode"><button data-m="side" class="on">并排</button><button data-m="over">叠在一起</button></span>
 <label>大小 <input type="range" id="scale" min="3" max="16" step="0.1" value="7"><span id="sv"></span></label>
 <label id="opl" style="display:none">V3 透明度 <input type="range" id="op" min="0" max="100" value="55"></label>
 <label><input type="checkbox" id="cal"> 校准成实际大小</label>
</div>
<div id="card">把这条调到和一张银行卡的长边一样长（85.6 mm），图就是实际大小</div>
<div id="stage">
 <figure class="it"><div class="board" data-w="40" data-h="40"><img src="@v1@" alt="V1 主板">
   <div class="rect" data-x="0.5" data-y="16.5" data-w="18" data-h="23.5">SuperMini<br>18 × 23.5</div></div>
   <div class="dim">40 × 40 mm</div><figcaption><b>V1 主板</b><br>单片机、电调、降压、插座都在一块板上。橙色框是插在上面的 SuperMini。</figcaption></figure>
 <figure class="it"><div class="board" data-w="40" data-h="40"><img src="@v3@" alt="V3"></div>
   <div class="dim">40 × 40 mm</div><figcaption><b>V3：核心板焊在扩展板上</b><br>扩展板双面放零件，只做标准版。左下角是核心板。</figcaption></figure>
 <figure class="it"><div class="board" data-w="20" data-h="25"><img src="@ct@" alt="V3 核心板"></div>
   <div class="dim">20 × 25 mm</div><figcaption><b>V3 核心板</b><br>500 mm²。</figcaption></figure>
 <figure class="it"><div class="board" data-w="18" data-h="23.5"><div class="rect" data-x="0" data-y="0" data-w="18" data-h="23.5">SuperMini</div></div>
   <div class="dim">18 × 23.5 mm</div><figcaption><b>S3 SuperMini（V1 用的）</b><br>423 mm²，只画了外框。</figcaption></figure>
 <figure id="overlay"><div class="board" data-w="40" data-h="40"><img src="@v1@" alt=""><img id="ov3" src="@v3@" alt=""></div>
   <div class="dim">两块都是 40 × 40 mm，固定孔位置相同</div><figcaption><b>V1（底下）和 V3（上面，半透明）</b></figcaption></figure>
</div>
<div class="ruler" id="ruler"><span>10 mm</span></div>
<table>
<tr><th></th><th>V1</th><th>V2</th><th>V3</th></tr>
<tr><td>车上占的板面</td><td>40 × 40</td><td>核心板 24 × 36 + 接线板 32 × 40，分开放</td><td>40 × 40</td></tr>
<tr><td>单片机那块板</td><td>SuperMini 18 × 23.5</td><td>24 × 36</td><td>20 × 25</td></tr>
<tr><td>零件放哪面</td><td>正面</td><td>核心板双面</td><td>两块板都双面</td></tr>
<tr><td>比 V1 多的</td><td>—</td><td>陀螺仪上核心板、原车舵机驱动</td><td>陀螺仪、原车舵机驱动；核心板引出 34 个信号</td></tr>
</table></section>

<section id="core"><h2>核心板 V3：20 × 25 mm</h2>
<p class="sub">主控、陀螺仪、3.3V 稳压、电池电压分压、计圈 IR LED 的驱动、状态灯、一个 BOOT 键、EP2 的焊孔。只收 5V，没有 USB 口，没有大电流。</p>
<p class="sub"><b>手焊的分法：</b>正面的零件焊盘都在零件底下（模组、陀螺仪、RGB 灯、按键），上锡膏用加热台一次焊完；底面只有带脚的芯片和 0805 的阻容（最小 0805），共 22 颗，用烙铁焊。先焊正面，再焊底面，最后焊排针。</p>
@CORE_TOP@
@CORE_BOT@
</section>

<section id="exp"><h2>标准版扩展板：40 × 40 mm（X2201 用）</h2>
<p class="sub">只做标准版：板载有刷驱动 SA8336E、原车舵机驱动、两颗 5V 稳压（CJ7805）、开关机（分立电路 + P 管，照 V1 / V2）、Type-C、灯、图传。不接 UWB（2026-12-10 去掉：计圈改用顶部摄像头看车上的红外灯），核心板的 POS_RX / POS_TX 两针在扩展板上留空备用。没有外挂电调、三线舵机、外挂接收机的口。固定孔和 V1 主板同位置。</p>
<p class="sub"><b>外形：</b>40 × 40 mm，四个角都是 R2 圆角（上一版右后角 R0.5 只是为了 UWB 口，UWB 去掉后改回）。</p>
<p class="sub"><b>焊接：</b>正面上锡膏，放加热台一次焊完（SA8336E 的散热焊盘也在这一步焊上）；底面用烙铁焊（最小 0805）。两颗 CJ7805（TO-252）的散热片：先在焊盘上薄薄上一层锡，放上零件，先焊两只脚定位，再用大号刀头（380–400 °C，过孔会把热带走，可先把板子放加热台上预热到约 150 °C）从散热片侧边加锡，看到锡沿着整条边流进去为止；有热风枪也可以直接吹散热片。电池、电机、电源键、灯、风扇的焊线最后焊。SA8336E 散热焊盘中间的 1.2 mm 孔留着当备用：加热台没焊透时，从底面用烙铁往孔里补锡。</p>
@EXP_TOP@
@EXP_BOT@
</section>

<section id="stack"><h2>两块板叠在一起</h2>
<div class="shots">
 <figure><img src="@s1@" alt=""><figcaption>从车尾左侧看</figcaption></figure>
 <figure><img src="@s2@" alt=""><figcaption>从车头右侧看</figcaption></figure>
 <figure><img src="@s3@" alt=""><figcaption>侧面，左边是车头</figcaption></figure>
</div>
<table>
<tr><th>从扩展板正面往上</th><th>高度</th></tr>
<tr><td>排针塑料座（两块板的间距）</td><td>2.5 mm</td></tr>
<tr><td>核心板板厚</td><td>1.6 mm（没定，做 1.0 可以矮 0.6）</td></tr>
<tr><td>模组</td><td>2.4 mm</td></tr>
<tr><td><b>模组顶面</b></td><td><b>6.5 mm</b></td></tr>
<tr><td>焊线焊盘</td><td>电机、电源键、灯、风扇不用插座，线直接焊；右边三组在 3D 图上画成排针，实际不装</td></tr>
<tr><td>扩展板底面最高的零件</td><td>约 2.4 mm（CJ7805；220 µF 电容 C10 不贴）</td></tr>
</table>
<p class="sub">EP2 和 IR LED 焊在核心板板尾，图上没有画。EP2 从车尾伸出去，比在 V1 上高约 4 mm。</p></section>

<section id="flash"><h2>烧录</h2>
<table>
<tr><th>步骤</th><th>做什么</th></tr>
<tr><td>1</td><td>EP2 还没焊：USB 转串口模块的 4 根线接到核心板板尾 EP2 的 4 个孔（5V、GND、T、R）</td></tr>
<tr><td>2</td><td>按住 BOOT 再接上 5V（上电），松开，刷固件。板上没有复位键</td></tr>
<tr><td>3</td><td>刷完再焊 EP2。之后的升级走 WiFi</td></tr>
<tr><td>备用</td><td>WiFi 升级刷坏时，用测试钩夹排针上的 5V、GND、GPIO43、GPIO44</td></tr>
</table></section>

<section id="open"><h2>没验证的</h2>
<div class="warn">这几条都要在下单前确认。</div>
<table>
<tr><th>哪里</th><th>没验证什么</th></tr>
<tr><td>烧录</td><td>EP2 的孔兼做烧录口靠两颗 1 kΩ 电阻，没有实测；要在 V2 或面包板上试一次</td></tr>
<tr><td>RGB 状态灯</td><td>型号没选；3.3V 下够不够亮、认不认 3.3V 信号没有核对</td></tr>
<tr><td>扩展板底面</td><td>底面有约 2 mm 高的零件，车架下面放不放得下要打印假板试装</td></tr>
<tr><td>整叠高度</td><td>模组顶面离扩展板正面 6.5 mm，车里够不够要试装</td></tr>
<tr><td>EP2 和 IR LED</td><td>两者在板尾挨着，EP2 的实际宽度没有量</td></tr>
<tr><td>布线</td><td>两块板都布通了、DRC 无错误；都没有打样、没有上电</td></tr>
<tr><td>转向 H 桥 SA8301S</td><td>没找到规格书，脚位和外围电容全照接线板 v4；立创也没有这颗料，要自己买</td></tr>
<tr><td>立创料号</td><td>SA8336E、SA8301S 没查到料号，BOM 里空着；坐标文件的旋转角没在立创预览里对过</td></tr>
<tr><td>散热</td><td>SA8336E 散热焊盘中间一个 1.2 mm 孔加两个过孔到内层地；电机铜最窄截面约 1.9 mm（正面一层），温升没有算</td></tr>
<tr><td>POS_RX / POS_TX</td><td>核心板这两针在扩展板上留空备用，以后要用只能飞线</td></tr>
<tr><td>电池电压</td><td>零件按 2S 摆的，更高电压的范围没定</td></tr>
</table></section>
<script>
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
let k=+localStorage.getItem('pxmm')||7,mode='side';
function draw(){
  $('#sv').textContent=k.toFixed(1)+' 像素/mm';
  $$('.board').forEach(b=>{b.style.width=b.dataset.w*k+'px';b.style.height=b.dataset.h*k+'px';});
  $$('.rect').forEach(r=>{r.style.left=r.dataset.x*k+'px';r.style.top=r.dataset.y*k+'px';r.style.width=r.dataset.w*k+'px';r.style.height=r.dataset.h*k+'px';});
  $('#ruler').style.width=10*k+'px';$('#card').style.width=85.6*k+'px';
  $('#ov3').style.opacity=$('#op').value/100;
  $$('.it').forEach(e=>e.style.display=mode=='side'?'':'none');
  $('#overlay').style.display=mode=='over'?'block':'none';$('#opl').style.display=mode=='over'?'':'none';
  $('#card').style.display=$('#cal').checked?'flex':'none';
}
$('#scale').value=k;
$('#scale').oninput=e=>{k=+e.target.value;localStorage.setItem('pxmm',k);draw();};
$('#op').oninput=draw;$('#cal').onchange=draw;
$$('#mode button').forEach(b=>b.onclick=()=>{mode=b.dataset.m;$$('#mode button').forEach(x=>x.classList.toggle('on',x==b));draw();});
draw();
</script></body></html>'''

import datetime  # noqa: E402
out = HTML.replace("@DATE@", datetime.date.today().isoformat())
out = out.replace("@CORE_TOP@", annotated("ct", 20, 25, CORE_TOP, False, 18, "正面"))
out = out.replace("@CORE_BOT@", annotated("cb", 20, 25, CORE_BOT, True, 18, "底面（翻过来看，左右和正面相反）"))
out = out.replace("@EXP_TOP@", annotated("v3", 40, 40, EXP_TOP, False, 11, "正面"))
out = out.replace("@EXP_BOT@", annotated("v3b", 40, 40, EXP_BOT, True, 11, "底面（翻过来看，左右和正面相反）"))
for key, val in IMG.items():
    out = out.replace("@%s@" % key, val)
with open(os.path.join(HERE, "preview.html"), "w") as f:
    f.write(out)
print("wrote preview.html, %d KB" % (len(out) // 1024))
