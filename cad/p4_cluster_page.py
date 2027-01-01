"""Step-by-step 3D assembly page of p4_cluster.py, one file that works offline.

Run:  python p4_cluster_page.py   -> out/p4_cluster_assembly.html (from p4_cluster_viewer.html)
"""

import base64
import gzip
import json
import os

import numpy as np
from manifold3d import Manifold

import kids_dock as k
import p4_cluster as c
from cad import OUT, cyl
from p4_case import HOLE_X, HOLE_Y, pin12_plugs
from p4_cluster import BOT, C, FLOOR, S, SPLIT, XC, add, on_face, prism

HERE = os.path.dirname(os.path.abspath(__file__))
N = np.array([0.0, -S, C])  # out of the screen, towards the driver


def tris_b64(m):
    """Triangles as int16 hundredths of a millimetre."""
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3][np.asarray(mesh.tri_verts)]
    return base64.b64encode(np.round(v * 100).astype("<i2").tobytes()).decode("ascii")


def packed(text):
    return base64.b64encode(gzip.compress(text.encode("utf-8"), 9, mtime=0)).decode("ascii")


def out(t, dz=0.0):
    return (N * t + [0, 0, dz]).tolist()


def cap(length, head_r, head_h, r):
    """Socket head screw pointing down, its seat at z = 0."""
    return Manifold.cylinder(head_h, head_r) - cyl(0, 0, head_h - 1.2, head_h + 1, r * 0.8) + cyl(0, 0, -length, 0.01, r)


def build():
    to_back = -k.tray_top  # the shell's back, along n
    sunk = Manifold.cylinder(1.1, 2.3, 1.25) + cyl(0, 0, 0, 6.0, 1.25)  # M2.5 countersunk, pointing at the screen
    board_screws = on_face(add([sunk.translate([x - XC, c.to_u(y), to_back]) for x in HOLE_X for y in HOLE_Y]))
    ring_screws = on_face(add([cap(12, 2.25, 2.5, 1.25).translate([x, u, -SPLIT + 5.0]) for x, u in c.ring_screws()]))
    m3 = add([cap(6, 2.75, 3, 1.5).translate([s * c.SCREW_X, c.SCREW_Y, BOT + FLOOR + 0.5]) + cyl(s * c.SCREW_X, c.SCREW_Y, BOT + FLOOR, BOT + FLOOR + 0.5, 3.5)
              for s in (-1, 1)])
    q = c.SPK_A + c.a_w * c.SPK_SCREW[1] + c.a_d * c.SPK_D
    spk_screws = add([cap(8, 2.25, 2.5, 1.25).translate([s * c.SPK_SCREW[0], q[0], q[1] + 0.8]) + cyl(s * c.SPK_SCREW[0], q[0], q[1] + 0.3, q[1] + 0.8, 3.5)
                      for s in (-1, 1)])
    moza = prism([(16, BOT), (94, BOT), (100, BOT - 8), (100, BOT - 70), (-22, BOT - 70), (-22, BOT - 22)], -62, 62)
    plugs = c.dock(pin12_plugs(20.0).translate([-XC, 0, 0]))

    off = [out(150, 10)]  # the front with the board in it, before it goes on
    end = 99
    P = lambda name, m, color, show, moves, explode, **kw: dict(name=name, tris=tris_b64(m), color=color, show=show, moves=moves, explode=explode, **kw)
    bench, later = [0, 2], [6, end]
    speaker_in = [[0, -190, 110], [0, -50, 60], [0, -24, 50], [0, -12, 35], [0, -4, 20], [0, -2, 10], [0, 0, 3]]
    pivot = list(c.P(13.65, 6.5))  # the flex tails: they go in under the chin first, then the top edge down
    parts = [
        P("front", c.front(), 0x2b2f34, [bench, later], [[7, off]], out(75), shell=True),
        P("board", c.placed_board(), 0x14171b, [bench, later], [[0, [out(90)]], [7, off]], out(165), tilt=[0, 18, pivot]),
        P("board_screws", board_screws, 0xe8b400, [[1, 2], later], [[1, [out(-45)]], [7, off]], out(45), metal=True),
        P("moza", moza, 0x3b4046, [[2, end]], [], [0, 0, -45]),
        P("body", c.body(), 0x6d7883, [[2, end]], [[2, [[0, 0, 110]]]], [0, 0, 0], shell=True),
        P("m3", m3, 0xe8b400, [[3, end]], [[3, [[0, 0, 170]]]], [0, 0, -25], metal=True),
        P("speaker", c.speaker(), 0xd98a2b, [[4, end]], [[4, speaker_in]], [0, 70, 130]),
        P("spk_screws", spk_screws, 0xe8b400, [[5, end]], [[5, [[0, 0, 130]]]], [0, 70, 165], metal=True),
        P("plugs", plugs, 0x2f7fd1, [[6, end]], [[6, [out(-45)]], [7, off]], out(40)),
        P("ring_screws", ring_screws, 0xe8b400, [[8, end]], [[8, [out(75)]]], out(215), metal=True),
    ]
    mid = np.array([0.0, 30.0, 50.0])
    unit = (mid + np.array(off[0])).tolist()  # the screen unit on its own
    at = lambda o, v: [(np.array(o) + v).tolist(), list(o)]
    front, low = [0.0, 30.0, 35.0], [0.0, 40.0, 5.0]
    A, B, D_ = "一、屏幕装进前框", "二、后壳装到方向盘底座", "三、合起来"
    steps = [
        dict(group=A, short="P4 放进前框", title="P4 放进前框", text="从正面放。下沿带着排线先进去，再把上沿按平。排线就藏在前框的下边里面。", parts=["board"], cam=at(unit, [-330, -400, 150])),
        dict(group=A, short="背面锁 4 颗沉头", title="翻到背面，锁 4 颗沉头螺丝", text="从前框的背面拧进主板四角的铜柱，和 kid 版一模一样。", kit="M2.5 沉头 × 4", parts=["board_screws"], cam=at(unit, [230, 430, 130])),
        dict(group=B, short="后壳放到 MOZA 上", title="后壳放到 MOZA 顶面", text="底座的两个孔对准 MOZA 顶面的两个螺丝孔（相距 70 mm）。", parts=["body"], cam=at(low, [-300, -450, 230])),
        dict(group=B, short="锁到 MOZA", title="从前面的开口伸进去，锁到 MOZA", text="要先锁这两颗，再装喇叭。喇叭放进去以后会盖住它们。", kit="M3 × 6 加垫片 × 2", parts=["m3"], see=["body"], cam=at(low, [-170, -420, 330])),
        dict(group=B, short="放喇叭", title="喇叭从开口放进底座", text="喇叭面朝下，平放到两条托筋上。声音从前面的小孔出来。", parts=["speaker"], see=["body"], cam=at(low, [-330, -390, 220])),
        dict(group=B, short="压住喇叭", title="喇叭两端各锁一颗", text="垫片压住喇叭的边，力回馈震动时不会松。", kit="M2.5 × 8 自攻加垫片 × 2", parts=["spk_screws"], see=["body"], cam=at(low, [-190, -330, 300])),
        dict(group=D_, short="背面接线", title="屏幕背面接线", text="插好排针和喇叭线，再合上去。", parts=["plugs"], cam=at((np.array(unit) + [0, 40, -10]).tolist(), [360, 420, 190])),
        dict(group=D_, short="前框靠到后壳", title="前框带着屏幕，靠到后壳上", text="屏幕已经锁在前框上了，整块一起装。", parts=["front", "board", "board_screws", "plugs"], cam=at(front, [-420, -420, 170])),
        dict(group=D_, short="正面锁 4 颗", title="正面锁 4 颗，前框固定到后壳", text="以后要拆，也是拧这 4 颗，前框带着屏幕一起下来。", kit="M2.5 × 12 内六角 × 4", parts=["ring_screws"], cam=at(front, [-260, -470, 130])),
    ]
    done = dict(group=D_, short="装好了", title="装好了", text="点“播放”从头看一遍。拖动“拆开”，可以看每层的前后关系。", cam=at([0.0, 34.0, 25.0], [-290, -470, 160]), spread=at([0.0, -50.0, 50.0], [-900, -420, 260]))
    z = k.tray_top + 0.35 - k.tray_top
    o = np.array(c.P(c.to_u(8), -z - 0.1))
    v = np.array([C, S]) * 86.5
    lcd = [[-77, *o], [154, 0, 0], [0, *v]]
    return dict(parts=parts, steps=steps, done=done, lcd=lcd)


if __name__ == "__main__":
    read = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()
    page = read("p4_cluster_viewer.html")
    for tag, f in (("/*CORE*/", "three.core.min.js"), ("/*MAIN*/", "three.module.min.js"), ("/*ORBIT*/", "OrbitControls.js")):
        page = page.replace(tag, packed(read("vendor", "three", f)), 1)
    page = page.replace("/*DATA*/", packed(json.dumps(build(), ensure_ascii=False)), 1)
    path = os.path.join(OUT, "p4_cluster_assembly.html")
    open(path, "w", encoding="utf-8").write(page)
    print(path, round(len(page) / 1e6, 1), "MB")
