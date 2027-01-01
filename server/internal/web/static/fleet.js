// Shared by the fleet pages (/fleet, /fleet/stations, /fleet/discover): the
// live snapshot (GET /api/fleet/stream) and what a device's numbers mean.
'use strict';

const F = {
  snap: null,

  // Follows the fleet; render(snap) on every change and every 5 s (for "seconds ago").
  follow(render) {
    RC.live('/api/fleet/stream', snap => {
      F.snap = snap;
      F.snap.skew = F.snap.now_ms - Date.now();
      UI.pending((F.snap.pending || []).length);
      render(F.snap);
    }, UI.conn);
    setInterval(() => F.snap && render(F.snap), 5000);
  },

  ago(ms) {
    if (!ms) return '从未上线';
    const s = Math.max(0, Math.round((Date.now() + (F.snap ? F.snap.skew : 0) - ms) / 1000));
    if (s < 60) return s + ' 秒前';
    if (s < 3600) return Math.round(s / 60) + ' 分钟前';
    if (s < 86400) return Math.round(s / 3600) + ' 小时前';
    return Math.round(s / 86400) + ' 天前';
  },

  dur(s) {
    if (s < 60) return s + ' 秒';
    if (s < 3600) return Math.floor(s / 60) + ' 分钟';
    return Math.floor(s / 3600) + ' 小时 ' + Math.floor(s % 3600 / 60) + ' 分';
  },

  station(id) { return F.snap && F.snap.stations.find(s => s.id === id); },
  device(id) { return F.snap && F.snap.devices.find(d => d.id === id); },
  name(d) { return d ? (d.name || '未命名') : ''; },
  dbm(v) { return v ? '−' + Math.abs(v) + ' dBm' : '—'; },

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

  // Steering or throttle, -1..1, from the middle.
  cbar(v) {
    v = Math.max(-1, Math.min(1, v || 0));
    const w = Math.abs(v) * 50;
    return `<span class="cbar"><i style="left:${v < 0 ? 50 - w : 50}%;width:${w}%"></i></span>`;
  },

  // A device that dropped off a few seconds ago is most likely reconnecting (WiFi hiccup): don't show it as gone.
  reconnecting(d) { return !!d && !d.online && d.offline_ms > 0 && d.offline_ms < 20000; },

  running(c) { return !!c && (c.state === 'sent' || c.state === 'working'); },
  busy(c) { return F.running(c) && (c.cmd === 'pair' || c.cmd === 'tx_uid' || c.cmd === 'ota' || c.cmd === 'wifi'); },

  // The last command, as a line: "配对到 驾驶台 1：进行中".
  cmd(c) {
    if (!c) return '';
    const name = { pair: '配对', set: '更改设置', reboot: '重启', ota: '升级固件', wifi: '更换 WiFi', tx_uid: '写入发射端', rx_wifi: '叫接收机开 WiFi' }[c.cmd] || c.cmd;
    const cls = { ok: 'ok', failed: 'bad', sent: 'warn', working: 'warn' }[c.state];
    const label = { ok: '完成', failed: '失败', sent: '已送出', working: '进行中' }[c.state];
    const to = c.station && F.station(c.station) ? '到 ' + UI.esc(F.station(c.station).name) : '';
    return `<div class="cmd">${UI.tag(label, cls)}<div>${name}${to}${c.msg ? `<div class="muted">${UI.esc(UI.zh(c.msg))}</div>` : ''}</div></div>`;
  },

  // Online, reconnecting or offline, for any device.
  presence(d) {
    if (d.online) return ['ok', '在线'];
    if (F.reconnecting(d)) return ['warn', '重连中'];
    return ['', d.last_seen_ms ? '离线，' + F.ago(d.last_seen_ms) : '从未上线'];
  },
  // Update a car or a P4 over WiFi: pick an uploaded image for its board, or upload a new one.
  async upgrade(d) {
    const esc = UI.esc, h = d.hello || {}, p4 = d.kind === 'wheel', st = p4 && F.snap.stations.find(s => s.wheel === d.id);
    const what = p4 ? 'P4' : '车', bin = p4 ? 'wheel-controller.bin' : 'car.bin';
    if (!h.ota) { UI.toast(`这台${what}的固件还不支持无线升级，要先用 USB 刷一次`, true); return; }
    let list = [];
    const opts = () => list.filter(f => f.hw === h.hw).map(f =>
      `<option value="${f.sha}" ${f.build === h.build ? 'disabled' : ''}>${esc(f.version)} · ${esc(f.build.slice(0, 8))} · ${esc(f.built)}${f.build === h.build ? '（现在用的）' : ''}</option>`).join('');
    const fill = (f, pick) => {
      const sel = f.elements.sha, o = opts();
      sel.innerHTML = o || '<option value="">还没有适合这块板的固件</option>';
      if (pick) sel.value = pick; else { const first = [...sel.options].find(x => !x.disabled && x.value); if (first) sel.value = first.value; }
    };
    await UI.ask({
      title: `升级${p4 ? (st ? st.name : '') + '的 P4 ' : F.name(d) + '的'}固件`, ok: '升级',
      body: `<p>${what}现在是 <span class="mono">${esc(h.fw || '—')} · ${esc((h.build || '').slice(0, 8))}</span>，板型 <span class="mono">${esc(h.hw || '—')}</span>。</p>
        <div class="flds"><label class="fld">固件<select name="sha"></select></label>
        <label class="fld">上传新的固件文件（${bin}）<input type="file" name="file" accept=".bin"></label></div>
        <p class="muted">${p4 ? '升级约需 1 分半钟，要先熄火；下载时开引擎会取消升级。' : '升级约需 30 秒，车要停着不动；下载时不要开车。'}新固件连不上服务器会自动退回旧版。</p>`,
      init: async f => {
        try { list = await RC.api('GET', '/api/firmware'); } catch (e) { list = []; }
        fill(f);
        f.elements.file.onchange = async () => {
          const file = f.elements.file.files[0];
          if (!file) return;
          const err = f.querySelector('.err');
          err.textContent = '';
          try {
            const r = await fetch('/api/firmware', { method: 'POST', body: file });
            const fw = await r.json().catch(() => ({}));
            if (!r.ok) throw new Error(fw.error || r.statusText);
            list = await RC.api('GET', '/api/firmware');
            fill(f, fw.hw === h.hw && fw.build !== h.build ? fw.sha : '');
            if (fw.hw !== h.hw) err.textContent = `已上传，但它是给 ${fw.hw} 的，这台${what}是 ${h.hw}`;
          } catch (x) { err.textContent = UI.zh(x); }
          f.elements.file.value = '';
        };
      },
      submit: f => {
        if (!f.elements.sha.value) throw new Error('请先选一个固件，或上传一个');
        return RC.api('POST', `/api/devices/${d.id}/ota`, { sha: f.elements.sha.value });
      },
    });
  },
};
