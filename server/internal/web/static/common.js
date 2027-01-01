// Shared by the venue pages. No libraries: the venue runs offline.
'use strict';

const RC = {
  KIND: { practice: '练习', qualifying: '排位', race: '正赛' },
  STATE: { scheduled: '等待开始', countdown: '发车倒计时', running: '进行中', checkered: '方格旗', finished: '已结束', aborted: '已中止' },
  CAR_COLORS: ['#ff3b5c', '#ffb020', '#2ecc71', '#2fa8ff', '#b46bff', '#ff7ad9', '#00d1c1', '#e8e8e8'],

  carColor(n) { return RC.CAR_COLORS[(n - 1) % RC.CAR_COLORS.length]; },

  // 7834 -> "7.834", 62345 -> "1:02.345"
  lap(ms) {
    if (!ms) return '—';
    const s = ms / 1000;
    if (s < 60) return s.toFixed(3);
    const m = Math.floor(s / 60);
    return m + ':' + (s - m * 60).toFixed(3).padStart(6, '0');
  },

  clock(ms) {
    if (ms < 0) ms = 0;
    const s = Math.ceil(ms / 1000);
    return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  },

  gap(st, kind) {
    if (st.pos === 1) return kind === 'race' ? '领先' : '';
    if (st.gap_laps) return '+' + st.gap_laps + ' 圈';
    if (!st.gap_ms) return '';
    return '+' + (st.gap_ms / 1000).toFixed(3);
  },

  driver(st) { return st.driver || ('车 ' + st.car); },

  esc(s) {
    return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  },

  // Follows a .../stream address over a WebSocket, and connects again when it drops. Not an
  // EventSource: each of those holds one of the 6 connections a browser allows to one server
  // over all its tabs, so a few open pages kept the next one from loading.
  live(path, onData, onConn) {
    const open = () => {
      const ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + path);
      ws.onopen = () => onConn && onConn(true);
      ws.onmessage = e => onData(JSON.parse(e.data));
      ws.onclose = () => { if (onConn) onConn(false); setTimeout(open, 2000); };
    };
    open();
  },

  // Follows a track's snapshots.
  follow(track, onSnap, onConn) {
    RC.live('/api/tracks/' + track + '/stream', snap => {
      snap.clockSkew = snap.now_ms - Date.now(); // server time = Date.now() + skew
      onSnap(snap);
    }, onConn);
  },

  async api(method, path, body) {
    const r = await fetch(path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || r.statusText);
    return data;
  },
};

// Inside the desktop app (it opens the pages with ?app), a link meant for a
// new tab goes to the computer's own browser: the big screen belongs on the
// TV, full screen, not in the app's window.
if (new URLSearchParams(location.search).has('app')) sessionStorage.rcApp = '1';
document.addEventListener('click', e => {
  const a = e.target.closest && e.target.closest('a[target="_blank"]');
  if (!a || !sessionStorage.rcApp) return;
  e.preventDefault();
  fetch('/api/desktop/open', { method: 'POST', body: new URL(a.href).pathname });
});
