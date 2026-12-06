// Shared by the fleet pages (/fleet, /fleet/stations, /fleet/discover): the
// top bar, the live snapshot (GET /api/fleet/stream) and small helpers.
'use strict';

const F = {
  snap: null,
  $: id => document.getElementById(id),
  esc: s => RC.esc(s == null ? '' : s),

  // The bar on every fleet page; `here` is the page's key.
  nav(here) {
    const pages = [['cars', '/fleet', '车辆'], ['stations', '/fleet/stations', '驾驶台'], ['discover', '/fleet/discover', '发现']];
    document.body.insertAdjacentHTML('afterbegin', `<header class="top fl">
      <h1>车队管理</h1>
      <nav class="tabs">${pages.map(([k, href, name]) =>
        `<a href="${href}" class="${k === here ? 'on' : ''}">${name}${k === 'discover' ? '<span class="badge" id="pendN" hidden></span>' : ''}</a>`).join('')}</nav>
      <span class="sub" id="conn">连接中…</span>
      <nav class="links"><a href="/provision">USB 布建</a><a href="/ops">场次运营</a></nav>
    </header>`);
  },

  // Follows the fleet; render(snap) on every change and every 5 s (for "seconds ago").
  follow(render) {
    const es = new EventSource('/api/fleet/stream');
    es.onopen = () => { F.$('conn').textContent = '实时'; F.$('conn').className = 'sub live'; };
    es.onerror = () => { F.$('conn').textContent = '与服务器断线，重连中…'; F.$('conn').className = 'sub'; };
    es.onmessage = e => {
      F.snap = JSON.parse(e.data);
      F.snap.skew = F.snap.now_ms - Date.now();
      const n = (F.snap.pending || []).length;
      const b = F.$('pendN');
      b.hidden = !n;
      b.textContent = n;
      render(F.snap);
    };
    setInterval(() => F.snap && render(F.snap), 5000);
  },

  async api(method, path, body) { return RC.api(method, path, body); },

  ago(ms) {
    if (!ms) return '从未';
    const s = Math.max(0, Math.round((Date.now() + (F.snap ? F.snap.skew : 0) - ms) / 1000));
    if (s < 60) return s + ' 秒前';
    if (s < 3600) return Math.round(s / 60) + ' 分钟前';
    if (s < 86400) return Math.round(s / 3600) + ' 小时前';
    return Math.round(s / 86400) + ' 天前';
  },

  dur(s) {
    if (s < 60) return s + ' 秒';
    if (s < 3600) return Math.floor(s / 60) + ' 分';
    return Math.floor(s / 3600) + ' 时 ' + Math.floor(s % 3600 / 60) + ' 分';
  },

  station(id) { return F.snap && F.snap.stations.find(s => s.id === id); },
  device(id) { return F.snap && F.snap.devices.find(d => d.id === id); },
  name(d) { return d ? (d.name || d.id) : ''; },

  // A LiPo's charge from its voltage (rough, at rest): 1 cell under 4.5 V, else 2.
  battery(v) {
    if (!v) return null;
    const cells = v > 4.5 ? 2 : 1, c = v / cells;
    const pts = [[3.3, 0], [3.6, 8], [3.7, 25], [3.75, 40], [3.8, 55], [3.9, 70], [4.0, 82], [4.1, 92], [4.2, 100]];
    let pct = 0;
    if (c >= 4.2) pct = 100;
    else for (let i = 1; i < pts.length; i++) {
      if (c < pts[i][0]) { pct = c <= pts[0][0] ? 0 : pts[i - 1][1] + (c - pts[i - 1][0]) / (pts[i][0] - pts[i - 1][0]) * (pts[i][1] - pts[i - 1][1]); break; }
    }
    return { cells, pct: Math.round(pct) };
  },

  // A level bar: 0..1, with a colour class.
  bar(frac, cls) {
    return `<span class="bar ${cls || ''}"><i style="width:${Math.max(0, Math.min(1, frac)) * 100}%"></i></span>`;
  },

  // A centred bar for -1..1 (steering, throttle).
  cbar(v, cls) {
    v = Math.max(-1, Math.min(1, v || 0));
    const w = Math.abs(v) * 50, left = v < 0 ? 50 - w : 50;
    return `<span class="bar c ${cls || ''}"><i style="left:${left}%;width:${w}%"></i></span>`;
  },

  pill(text, cls) { return `<span class="pill ${cls || ''}">${text}</span>`; },

  cmd(c) {
    if (!c) return '';
    const name = { pair: '配对', set: '设置', reboot: '重启', tx_uid: '写入发射端', rx_wifi: '叫接收机开 WiFi' }[c.cmd] || c.cmd;
    const cls = { ok: 'ok', failed: 'bad', sent: 'work', working: 'work' }[c.state];
    const label = { ok: '完成', failed: '失败', sent: '已送出', working: '进行中' }[c.state];
    const to = c.station && F.station(c.station) ? ' → ' + F.esc(F.station(c.station).name) : '';
    return `<div class="cmd">${F.pill(name + to + '：' + label, cls)}${c.msg ? `<div class="msg">${F.esc(c.msg)}</div>` : ''}</div>`;
  },

  // A device that dropped off a few seconds ago is most likely reconnecting (WiFi hiccup): don't show it as gone.
  reconnecting(d) { return d && !d.online && d.offline_ms > 0 && d.offline_ms < 20000; },

  busy(c) { return c && (c.state === 'sent' || c.state === 'working') && (c.cmd === 'pair' || c.cmd === 'tx_uid'); },

  err(id, e) { F.$(id).textContent = e ? e.message || e : ''; },
};
