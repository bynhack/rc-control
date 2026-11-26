// Shared by the venue pages. No libraries: the venue runs offline.
'use strict';

const RC = {
  KIND: { practice: '练习', qualifying: '排位', race: '正赛' },
  STATE: { scheduled: '等待开始', running: '进行中', checkered: '方格旗', finished: '已结束', aborted: '已中止' },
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

  // Follows a track's snapshots; the browser reconnects by itself.
  follow(track, onSnap, onConn) {
    const es = new EventSource('/api/tracks/' + track + '/stream');
    es.onopen = () => onConn && onConn(true);
    es.onerror = () => onConn && onConn(false);
    es.onmessage = e => {
      const snap = JSON.parse(e.data);
      snap.clockSkew = snap.now_ms - Date.now(); // server time = Date.now() + skew
      onSnap(snap);
    };
    return es;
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
