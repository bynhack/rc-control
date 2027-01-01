"""Pictures of the ranking screens for the renders: tex/tv_rank_race.jpg, tv_rank_drift.jpg.

The page is the real one of the operations system (server/internal/web/static/screen.html), with an example race in place
of the server. It is only read. Needs Chrome. In venue.html the same screen is drawn live by board.js.
Run: ../.venv/bin/python board.py
"""
import json
import os
import random
import re
import subprocess
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "..", "..", "server", "internal", "web", "static")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
NAMES = {"race": ("竞速区", [(1, "小明"), (2, "阿杰"), (3, "Lily"), (4, "老王")], 19100), "drift": ("漂移区", [(5, "小美"), (6, "大卫"), (7, "思思"), (8, "Kevin")], 40200)}
LAPS, DONE = 15, 8


def snapshot(z):
    name, cars, base = NAMES[z]
    rnd = random.Random(z)
    now = 1_800_000_000_000
    rows = []
    for k, (n, who) in enumerate(cars):
        laps = [round(base * (1 + 0.006 * k + abs(rnd.gauss(0, 0.012)))) for _ in range(DONE)]
        rows.append(dict(car=n, driver=who, laps_ms=laps, t0=round(base * 0.03 * k)))
    rows.sort(key=lambda r: r["t0"] + sum(r["laps_ms"]))
    first = rows[0]["t0"] + sum(rows[0]["laps_ms"])
    best = min(min(r["laps_ms"]) for r in rows)
    st, ev = [], []
    for i, r in enumerate(rows):
        L, end = r["laps_ms"], r["t0"] + sum(r["laps_ms"])
        ahead = rows[i - 1]["t0"] + sum(rows[i - 1]["laps_ms"]) if i else end
        st.append(dict(pos=i + 1, car=r["car"], driver=r["driver"], laps=DONE, last_ms=L[-1], best_ms=min(L), best_lap=L.index(min(L)) + 1, total_ms=sum(L),
                       gap_ms=end - first, gap_laps=0, int_ms=end - ahead, int_laps=0, last_cross_ms=now - round(base * 0.62) + end - first, finished=False, started=True,
                       laps_list=[dict(n=j + 1, ms=m) for j, m in enumerate(L)]))
        for j, m in enumerate(L):
            ev.append((r["t0"] + sum(L[:j + 1]), dict(kind="lap", car=r["car"], driver=r["driver"], lap=j + 1, ms=m, pb=m == min(L[:j + 1]))))
    ev.sort(key=lambda e: e[0])
    low = 1e9
    for _, e in ev:
        e["sb"] = e["ms"] < low
        low = min(low, e["ms"])
    return dict(track=dict(id=1, name=name), now_ms=now, best_ms=best, today=[], standings=st, events=[e for _, e in ev],
                session=dict(id=1, kind="race", name="正赛", state="running", laps=LAPS, entries=[], started_ms=now - first, deadline_ms=0))


page = open(os.path.join(STATIC, "screen.html"), encoding="utf-8").read()
common = open(os.path.join(STATIC, "common.js"), encoding="utf-8").read()
assert "RC.follow(trackId," in page and '<script src="/static/common.js"></script>' in page, "screen.html changed: adapt board.py"
page = page.replace("/static/fonts/", "file://" + os.path.realpath(os.path.join(STATIC, "fonts")) + "/")
with tempfile.TemporaryDirectory() as tmp:
    for z in NAMES:
        fake = "RC.follow = (_, f, on) => { const s = " + json.dumps(snapshot(z), ensure_ascii=False) + "; s.clockSkew = s.now_ms - Date.now(); on(true); f(s); $('wall').textContent = '20:18:36'; };"
        html = page.replace('<script src="/static/common.js"></script>', "<script>" + common + "</script>").replace("RC.follow(trackId,", fake + "\nRC.follow(trackId,", 1)
        html = re.sub(r"\$\('wall'\)\.textContent = new Date\(now\)[^;]*;", "", html)
        src, png = os.path.join(tmp, z + ".html"), os.path.join(tmp, z + ".png")
        open(src, "w", encoding="utf-8").write(html)
        subprocess.run([CHROME, "--headless", "--disable-background-networking", "--no-first-run", "--allow-file-access-from-files", "--hide-scrollbars", "--force-device-scale-factor=1",
                        "--user-data-dir=" + os.path.join(tmp, "chrome"), "--window-size=1920,1080", "--virtual-time-budget=1500", "--screenshot=" + png, "file://" + src],
                       check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        im = Image.open(png).convert("RGB")
        assert im.size == (1920, 1080), im.size
        im.save(os.path.join(HERE, "tex", f"tv_rank_{z}.jpg"), quality=93)
        print("tex/tv_rank_" + z + ".jpg")
