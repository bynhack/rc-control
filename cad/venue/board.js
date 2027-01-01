// The ranking screen on the wall: the race screen of the operations system (server/internal/web/static/screen.html),
// drawn on a canvas with the laps of the cars that drive in the scene. Sizes are that page's, on its 1920 x 1080 stage.
const C = { text: "#f4f6fa", dim: "#8b95a7", faint: "#4a5466", red: "#e10600", green: "#1fd65f", purple: "#a855f7", yellow: "#ffd400" };
const CARS = ["#ff3b5c", "#ffb020", "#2ecc71", "#2fa8ff", "#b46bff", "#ff7ad9", "#00d1c1", "#e8e8e8"], colour = n => CARS[(n - 1) % CARS.length];
const NUM = '"RC Num", "Avenir Next Condensed", "Arial Narrow", sans-serif', CJK = '"PingFang SC", "Noto Sans SC", "Microsoft YaHei", sans-serif';
const lap = ms => { if (!ms) return "—"; const s = ms / 1000, m = Math.floor(s / 60); return m ? m + ":" + (s - m * 60).toFixed(3).padStart(6, "0") : s.toFixed(3); };

// One race after another. cross() is the arch: a car went over the line at t (seconds).
export class Race {
  constructor(name, entries, laps) { this.name = name; this.entries = entries; this.laps = laps; this.start(); }
  start() { this.cars = this.entries.map(e => ({ ...e, laps: [], at: [], best: 0, finished: false })); this.best = 0; this.feed = []; this.state = "running"; this.toast = null; }
  cross(n, t) {
    const c = this.cars.find(c => c.n === n); if (!c || c.finished || this.state === "finished") return;
    if (c.at.length) {
      const ms = Math.round((t - c.at[c.at.length - 1]) * 1000), pb = !c.best || ms < c.best, sb = !this.best || ms < this.best;
      c.laps.push(ms); if (pb) { c.best = ms; c.bestLap = c.laps.length; } if (sb) this.best = ms;
      this.feed.unshift({ c, lap: c.laps.length, ms, pb, sb }); this.feed.length = Math.min(this.feed.length, 9);
      if (sb && c.laps.length > 1) this.toast = { t, c, k: "全场最快圈", en: "FASTEST LAP", ms };
      if (c.laps.length >= this.laps || this.state === "checkered") {
        c.finished = true;
        if (this.state === "running") { this.state = "checkered"; this.toast = { t, c, k: "冠军", en: "WINNER", ms: c.laps.reduce((a, b) => a + b, 0), win: true }; }
        if (this.cars.every(c => c.finished)) { this.state = "finished"; this.over = t; }
      }
    }
    c.at.push(t);
  }
  step(t) { if (this.state === "finished" && t - this.over > 20) this.start(); }
  order() { return [...this.cars].sort((a, b) => !!b.at.length - !!a.at.length || b.laps.length - a.laps.length || (a.at.length ? a.at[a.laps.length] - b.at[b.laps.length] : 0)); }
}

export function draw(g, r, t) {
  const list = r.order(), done = r.state === "finished";
  const put = (s, x, y, size, { f = "n", w = 800, c = C.text, a = "left", sp = 0, it = f !== "p", max } = {}) => { // y: middle of the line
    g.font = `${it ? "italic " : ""}${w} ${size}px ${f === "n" || f === "e" ? NUM : CJK}`; g.letterSpacing = sp + "px"; g.fillStyle = c; g.textAlign = a; g.textBaseline = "middle";
    s = String(s); if (max) while (s.length > 1 && g.measureText(s).width > max) s = s.slice(0, -1);
    if (f === "n") { // figures all as wide as each other, as on the page: times do not jitter
      const w = [...s].map(ch => /\d/.test(ch) ? size * .5 : g.measureText(ch).width + size * .01), wd = w.reduce((a, b) => a + b, 0); let q = x - (a === "right" ? wd : a === "center" ? wd / 2 : 0);
      g.textAlign = "center"; [...s].forEach((ch, i) => { g.fillText(ch, q + w[i] / 2, y); q += w[i]; }); return wd;
    }
    g.fillText(s, x, y); const wd = g.measureText(s).width; g.letterSpacing = "0px"; return wd;
  };
  const en = (s, x, y, size, c, a) => put(s.toUpperCase(), x, y, size, { f: "e", w: 600, c, a, sp: size * .14 });
  const poly = (c, ...p) => { g.fillStyle = c; g.beginPath(); p.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.closePath(); g.fill(); };
  const box = (c, x, y, w, h) => { g.fillStyle = c; g.fillRect(x, y, w, h); };
  const lin = (x0, y0, x1, y1, ...s) => { const q = g.createLinearGradient(x0, y0, x1, y1); s.forEach(([k, c]) => q.addColorStop(k, c)); return q; };
  const chess = (x, y, w, h, k) => { box("#000", x, y, w, h); g.fillStyle = "#fff"; for (let j = 0; j * k < h; j++) for (let i = j % 2; i * k < w; i += 2) g.fillRect(x + i * k, y + j * k, Math.min(k, w - i * k), Math.min(k, h - j * k)); };
  const skew = (x, y, w, h, c) => { const d = h * .106; poly(c, [x + d, y], [x + w + d, y], [x + w - d, y + h], [x - d, y + h]); };
  const tag = (n, x, y, w, h, size) => { skew(x, y - h / 2, w, h, colour(n)); put(n, x + w / 2, y + 1, size, { c: "#000", a: "center" }); };

  // ---- ground and header
  box("#05070b", 0, 0, 1920, 1080);
  const glow = g.createRadialGradient(1440, -108, 0, 1440, -108, 800); glow.addColorStop(0, "rgba(225,6,0,.12)"); glow.addColorStop(1, "rgba(225,6,0,0)"); box(glow, 0, 0, 1920, 600);
  g.strokeStyle = "rgba(255,255,255,.018)"; g.lineWidth = 2; g.beginPath(); for (let x = -1080; x < 1920; x += 12.7) { g.moveTo(x, 1080); g.lineTo(x + 1080, 0); } g.stroke();
  g.font = `italic 900 54px ${CJK}`; g.letterSpacing = "3.2px"; const nameW = g.measureText(r.name).width, bw = 48 + nameW + 26 + 66 + 70;
  poly(lin(0, 0, bw, 0, [0, C.red], [1, "#b00500"]), [0, 0], [bw, 0], [bw - 46, 118], [0, 118]);
  put(r.name, 48, 60, 54, { f: "c", w: 900, sp: 3.2 }); put("正赛", 74 + nameW, 47, 30, { f: "c" }); en("Race", 74 + nameW, 79, 17, "rgba(255,255,255,.8)");
  const cx = 1560; poly("#131922", [cx + 46, 0], [1920, 0], [1920, 118], [cx, 118]);
  const lead = list[0], fin = r.state === "checkered", now = new Date();
  if (done) { const w = put("现在时间", 1872 - 118, 26, 20, { f: "p", w: 700, c: C.dim, a: "right" }); en("Local time", 1872, 27, 16, C.faint, "right"); put(now.toTimeString().slice(0, 5), 1872, 77, 88, { a: "right" }); }
  else if (fin) { put("冲线即完成", 1872 - 100, 26, 20, { f: "p", w: 700, c: C.dim, a: "right" }); en("Final lap", 1872, 27, 16, C.faint, "right"); put("最后一圈", 1872, 76, 56, { f: "p", w: 900, a: "right" }); }
  else { put("圈数", 1872 - 48, 26, 20, { f: "p", w: 700, c: C.dim, a: "right" }); en("Lap", 1872, 27, 16, C.faint, "right"); put(Math.min(lead.laps.length + 1, r.laps) + "/" + r.laps, 1872, 77, 88, { a: "right" }); }
  const [zh, eng, fc] = done ? ["已结束", "FINAL", C.dim] : fin ? ["方格旗", "CHEQUERED", "#fff"] : ["绿旗", "GREEN FLAG", C.green], fw = done ? 268 : fin ? 296 : 290, fx = cx - 34 - fw;
  if (fin) { g.save(); g.beginPath(); g.moveTo(fx + 7, 27); g.lineTo(fx + fw + 7, 27); g.lineTo(fx + fw - 7, 91); g.lineTo(fx - 7, 91); g.clip(); chess(fx - 7, 27, fw + 14, 64, 14); g.restore(); box("#000", fx + 28, 40, 112, 38); box("#000", fx + 150, 44, 122, 30); }
  g.strokeStyle = done ? C.faint : fc; g.lineWidth = 3; g.beginPath(); g.moveTo(fx + 7, 28); g.lineTo(fx + fw + 7, 28); g.lineTo(fx + fw - 7, 90); g.lineTo(fx - 7, 90); g.closePath(); g.stroke();
  if (!fin) { g.fillStyle = fc; g.shadowColor = fc; g.shadowBlur = 18; g.beginPath(); g.arc(fx + 43, 59, 9, 0, 7); g.fill(); g.shadowBlur = 0; }
  const zw = put(zh, fx + (fin ? 38 : 68), 60, 30, { f: "c", w: 900, c: fc }); en(eng, fx + (fin ? 158 : 84 + zw), 60, 20, fc);
  if (fin) chess(0, 118, 1920, 16, 8); else box(done ? C.faint : C.green, 0, 118, 1920, 8);

  const X0 = 48, W = 1268, AX = X0 + W + 36, AW = 520;
  const card = (y, h, title, eng, purple) => { box(purple ? lin(AX, y, AX + AW, y + h, [0, "#3b1670"], [.7, "#1c0e33"]) : "#0e1218", AX, y, AW, h); g.strokeStyle = purple ? "#5b2aa0" : "#222a36"; g.lineWidth = 1; g.strokeRect(AX + .5, y + .5, AW - 1, h - 1); const w = put(title, AX + 23, y + 31, 20, { f: "p", c: purple ? "#e2ccff" : C.text }); en(eng, AX + 35 + w, y + 32, 15, purple ? "#b993f5" : C.faint); };
  const best = r.best && list.find(c => c.best === r.best);
  const fastest = title => {
    card(150, 151, title, "Fastest lap", true);
    if (!best) return put("还没有完整的一圈", AX + 23, 226, 24, { f: "p", w: 400, c: "#a68bd0" });
    tag(best.n, AX + 25, 238, 52, 38, 26); put(best.driver, AX + 95, 226, 30, { f: "c", max: 200 }); put(`第 ${best.bestLap} 圈`, AX + 95, 258, 17, { f: "p", w: 400, c: "#c9b0ef" }); put(lap(best.best), AX + AW - 23, 240, 76, { a: "right", c: "#fff" });
  };

  if (done) { // ---- results
    const w = put("最终成绩", X0, 178, 44, { f: "c", w: 900 }); en("Classification", X0 + w + 18, 184, 22, C.faint);
    [1, 0, 2].forEach((i, k) => {
      const c = list[i]; if (!c) return; const w = (W - 52) / 3, x = X0 + k * (w + 26), h = 520 * [1, .82, .68][i], y = 742 - h;
      box(lin(0, y, 0, y + h, [0, "#1a212c"], [1, "#0f141b"]), x, y, w, h); box(colour(c.n), x, y, w, 8);
      put("P" + (i + 1), x + w - 22, 742 - 78, 170, { a: "right", c: i ? "rgba(255,255,255,.08)" : "rgba(255,212,0,.2)" });
      skew(x + 32, y + 34, 100, 38, i ? "#f4f6fa" : C.yellow); put(`第 ${i + 1} 名`, x + 82, y + 54, 22, { f: "p", w: 900, c: "#000", a: "center" }); tag(c.n, x + 154, y + 53, 52, 38, 26);
      put(c.driver, x + 28, y + 118, 44, { f: "c", w: 900, max: w - 50 });
      put("圈数", x + 28, y + 172, 18, { f: "p", w: 400, c: C.dim }); put(c.laps.length, x + 28, y + 208, 44); put("最快圈", x + 104, y + 172, 18, { f: "p", w: 400, c: C.dim }); put(lap(c.best), x + 104, y + 208, 44, { c: c.best === r.best ? C.purple : C.text });
    });
    list.slice(3).forEach((c, i) => { const x = X0 + (i % 2) * 647, y = 768 + (i >> 1) * 68; box("#10151d", x, y, 621, 58); put("P" + (i + 4), x + 20, y + 30, 30, { c: C.dim }); tag(c.n, x + 90, y + 29, 52, 38, 26); put(c.driver, x + 162, y + 30, 24, { f: "c" }); put(lap(c.best), x + 601, y + 30, 30, { a: "right" }); put(c.laps.length + " 圈", x + 500, y + 30, 18, { f: "p", w: 400, c: C.dim, a: "right" }); });
    fastest("本场最快圈"); card(323, 62 + 46 * list.length + 14, "今日最快", "Today's best");
    [...list].sort((a, b) => a.best - b.best).forEach((c, i) => row(i + 1, c, 377 + 46 * i, c.best, c.best === r.best ? C.purple : C.text, i));
  } else { // ---- live timing
    const cols = [104, 16, 92, 0, 170, 170, 170, 150]; cols[3] = W - 42 - cols.reduce((a, b) => a + b); const cs = cols.map((_, i) => X0 + 12 + cols.slice(0, i).reduce((a, b) => a + b, 0));
    const th = (s, e, x, right) => { let q = x; if (e) { g.font = `italic 600 14px ${NUM}`; g.letterSpacing = "1.7px"; const w = g.measureText(e.toUpperCase()).width; g.letterSpacing = "0px"; if (right) { put(e.toUpperCase(), x, 169, 14, { f: "e", w: 600, c: C.faint, a: "right", sp: 1.7 }); q = x - w - 8; } } const w = put(s, q, 168, 18, { f: "p", w: 700, c: C.faint, a: right ? "right" : "left" }); if (e && !right) put(e.toUpperCase(), q + w + 8, 169, 14, { f: "e", w: 600, c: C.faint, sp: 1.7 }); };
    put("名次", cs[0] + 52, 168, 18, { f: "p", w: 700, c: C.faint, a: "center" }); th("车号", "", cs[2] + 16); th("车手", "", cs[3] + 16); th("近况", "Trend", cs[4] + 16); th("上一圈", "Last", cs[5] + 154, 1); th("最快圈", "Best", cs[6] + 154, 1); th("间隔", "Int", cs[7] + 134, 1);
    const n = list.length, H = Math.max(64, Math.min(124, Math.floor((640 - 10 * (n - 1)) / n))), F = H * .36;
    list.forEach((c, i) => {
      c.y = c.y === undefined || c.yt === undefined ? i : c.y + (i - c.y) * Math.min(1, (t - c.yt) * 4); c.yt = t;
      const y = 186 + c.y * (H + 10), m = y + H / 2, last = c.laps[c.laps.length - 1], on = c.at.length > 0;
      poly(lin(X0, 0, X0 + W, 0, [0, "#171d27"], [.7, "#10151d"], [1, "#0d1118"]), [X0 + 14, y], [X0 + W, y], [X0 + W - 14, y + H], [X0, y + H]);
      const sl = (x, w, d, col) => poly(col, [x + d, y + 12], [x + w, y + 12], [x + w - d, y + H - 12], [x, y + H - 12]);
      sl(cs[0], 104, 12, i ? "#f4f6fa" : C.yellow); put(i + 1, cs[0] + 52, m + 2, F * 1.45, { c: "#05070b", a: "center" }); sl(cs[1] + 8, 8, 6, colour(c.n)); put(c.n, cs[2] + 46, m + 2, F * 1.15, { c: colour(c.n), a: "center" });
      const dw = put(c.driver, cs[3] + 8, m - F * .32, F, { f: "c", max: cols[3] - 60 }); if (c.finished) chess(cs[3] + 22 + dw, m - F * .66, F * 1.05, F * .72, F * .12);
      const M = F * .48, my = m + F * .62; let x = cs[3] + 8;
      if (c.finished) put("已完成", x, my, M, { f: "p", w: 600, c: C.dim }); else if (!on) put("尚未过线", x, my, M, { f: "p", w: 600, c: C.dim });
      else { x += put("已跑", x, my, M, { f: "p", w: 600, c: C.dim }) + 4; x += put(c.laps.length, x, my, M * 1.2) + 4; put(`圈 / ${r.laps}`, x, my, M, { f: "p", w: 600, c: C.dim }); }
      const s = c.laps.slice(-8), b = r.best; s.forEach((ms, k) => { const h = Math.max(8, Math.min(100, 100 - (ms - b) / (b * .3) * 85)) / 100 * H / 2, bx = cs[5] - 16 - (s.length - k) * 17 + 5; box(ms === b ? C.purple : ms === c.best ? C.green : "#3a4558", bx, m + H / 4 - h, 12, h); });
      put(lap(last), cs[5] + 154, m + 2, F * 1.05, { a: "right", c: last && last === r.best ? C.purple : last && last === c.best ? C.green : C.text }); put(lap(c.best), cs[6] + 154, m + 2, F * 1.05, { a: "right", c: c.best && c.best === r.best ? C.purple : C.text });
      const R = cs[7] + 150, chip = (s, col, bg, size, font) => { g.font = `${font === "n" ? "italic 800" : "900"} ${size}px ${font === "n" ? NUM : CJK}`; const w = (font === "n" ? [...s].reduce((a, ch) => a + (/\d/.test(ch) ? size * .5 : g.measureText(ch).width), 0) : g.measureText(s).width) + size * (font === "n" ? .9 : 1.6), h = size * (font === "n" ? 1.36 : 1.7); if (bg) skew(R - w - 4, m - h / 2, w, h, bg); put(s, R - w / 2 - 4, m + 1, size, { f: font, w: font === "n" ? 800 : 900, c: col, a: "center" }); };
      if (!on) chip("等待过线", C.faint, "", F * .48, "p"); else if (!i) chip("领先", "#000", C.yellow, F * .56, "p");
      else { const p = list[i - 1], k = c.laps.length, d = p.laps.length - k; chip(d ? `+${d} 圈` : "+" + Math.max(0, c.at[k] - p.at[k]).toFixed(3), C.text, "#1d2430", F * .78, "n"); }
    });
    // where the cars are, estimated from their last lap as on the page
    box(lin(0, 866, 0, 1016, [0, "#0e1218"], [1, "rgba(14,18,24,.4)"]), X0, 866, W, 150); box("#222a36", X0, 866, W, 2);
    const w = put("赛道位置", X0 + 30, 892, 18, { f: "p", w: 700, c: C.dim }); en("Track position", X0 + 42 + w, 893, 14, C.faint); put("按圈速推算", X0 + 159 + w, 893, 15, { f: "p", w: 600, c: C.faint });
    const lx = X0 + 80, lw = W - 140; box("#232b38", lx, 954, lw, 10); chess(lx - 26, 932, 18, 54, 4.5);
    for (const c of [...list].reverse()) if (c.at.length) { const f = c.finished ? 0 : Math.min(.985, (t - c.at[c.at.length - 1]) / ((c.laps[c.laps.length - 1] || 12000) / 1000)), q = lx + f * lw, k = c.finished ? "#fff" : colour(c.n); g.fillStyle = k; g.beginPath(); g.arc(q, 959, 25, 0, 7); g.fill(); g.strokeStyle = "#05070b"; g.lineWidth = 3; g.beginPath(); g.arc(q, 959, 21.5, 0, 7); g.stroke(); put(c.n, q, 960, 26, { c: "#000", a: "center" }); }
    fastest("全场最快圈"); card(323, 693, "最新圈速", "Latest laps");
    if (!r.feed.length) put("等待第一圈…", AX + 23, 394, 20, { f: "p", w: 400, c: C.faint });
    r.feed.forEach((e, i) => row(e.lap, e.c, 377 + 46 * i, e.ms, e.sb ? C.purple : e.pb ? C.green : C.text, i));
    if (r.toast && t - r.toast.t < 5) { const q = r.toast, k = Math.min(1, (t - q.t) / .4, (5 - t + q.t) / .4), x = X0 - (1 - k) * 1000, c = q.win ? "#05070b" : "#fff"; g.save(); g.beginPath(); g.rect(X0, 700, W, 160); g.clip(); poly(q.win ? "#f4f6fa" : lin(x, 0, x + 720, 0, [0, "#7c2ae8"], [1, "#4c1596"]), [x, 738], [x + 720, 738], [x + 680, 830], [x, 830]); put(q.k, x + 34, 772, 30, { f: "c", w: 900, c }); en(q.en, x + 34, 803, 16, c); tag(q.c.n, x + 214, 784, 52, 38, 26); put(q.c.driver, x + 292, 785, 40, { f: "c", w: 900, c, max: 160 }); put(lap(q.ms), x + 660, 786, 64, { a: "right", c }); g.restore(); }
  }
  function row(k, c, y, ms, col, i) { if (i) box("#1a212b", AX + 23, y, AW - 46, 1); put(k, AX + 40, y + 24, 24, { a: "center", c: C.faint }); tag(c.n, AX + 76, y + 23, 44, 30, 21); put(c.driver, AX + 139, y + 24, 22, { f: "p", w: 700, max: 190 }); put(lap(ms), AX + AW - 23, y + 24, 30, { a: "right", c: col }); }

  // ---- foot
  box("#222a36", 48, 1027, 1824, 1); let x = 48;
  for (const [c, s] of [[C.purple, "全场最快"], [C.green, "个人最快"], [C.yellow, "领先"]]) { box(c, x, 1047, 14, 14); x += 22 + put(s, x + 22, 1055, 18, { f: "p", w: 400, c: C.faint }) + 22; }
  put("已连接", 1872, 1055, 18, { f: "p", w: 400, c: C.faint, a: "right" }); g.fillStyle = C.green; g.beginPath(); g.arc(1795, 1055, 5, 0, 7); g.fill(); put(now.toTimeString().slice(0, 8), 1762, 1055, 22, { c: C.dim, a: "right" });
}
