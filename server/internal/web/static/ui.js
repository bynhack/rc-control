// The staff pages' frame and shared pieces: side bar, dialogs, menu, toasts,
// and morph(), which updates a part of the page in place so a live refresh
// never takes away the focus, an open list or what someone is typing.
'use strict';

const UI = {
  $: id => document.getElementById(id),
  esc: s => RC.esc(s == null ? '' : s),

  ICON: {
    flag: '<path d="M5 21V4M5 4c5-3 9 3 14 0v10c-5 3-9-3-14 0"/>',
    car: '<path d="M4 16v-3l2-1 2-4h7l3 4 2 1v3H4z"/><circle cx="8" cy="16.500" r="1.800"/><circle cx="16.500" cy="16.500" r="1.800"/>',
    wheel: '<circle cx="12" cy="12" r="8.500"/><circle cx="12" cy="12" r="2"/><path d="M3.800 10.500 10 12m10.200-1.500L14 12m-2 2v6.500"/>',
    find: '<circle cx="11" cy="11" r="6.500"/><path d="m16 16 4.500 4.500M11 8.500v5M8.500 11h5"/>',
    usb: '<path d="M8 3h8v6H8zM6 9h12v5a6 6 0 0 1-12 0zM12 20v2"/>',
    more: '<path d="M5 12h.01M12 12h.01M19 12h.01" stroke-width="2.800"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    chev: '<path d="m9 6 6 6-6 6"/>',
    out: '<path d="M9 6H5v13h13v-4M13 5h6v6M19 5l-8 8"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
  },
  icon: (k, cls) => `<svg class="i ${cls || ''}" viewBox="0 0 24 24" aria-hidden="true">${UI.ICON[k]}</svg>`,

  // Puts <main> in the frame; `here` is the page's key.
  shell(here) {
    const a = ([k, href, icon, name]) => `<a href="${href}" ${k === here ? 'class="on" aria-current="page"' : ''}>${UI.icon(icon)}<span>${name}</span>${k === 'discover' ? '<span class="badge" id="pendN" hidden></span>' : ''}</a>`;
    const page = document.createElement('div');
    page.className = 'page';
    page.innerHTML = '<div class="cut" id="cut" role="alert" hidden>和服务器断开了，正在重连。页面上的数据可能已经过时。</div>';
    page.append(document.querySelector('main'));
    document.body.className = 'app';
    document.body.prepend(page);
    document.body.insertAdjacentHTML('afterbegin', `<aside class="side">
      <div class="brand"><i>RC</i>场馆管理</div>
      <nav aria-label="运营">${a(['ops', '/ops', 'flag', '场次'])}</nav>
      <div class="grp">车队</div>
      <nav aria-label="车队">${[['cars', '/fleet', 'car', '车辆'], ['stations', '/fleet/stations', 'wheel', '驾驶台<span class="long">和拱门</span>'], ['discover', '/fleet/discover', 'find', '发现<span class="long">设备</span>'], ['usb', '/provision', 'usb', 'USB<span class="long"> 布建</span>']].map(a).join('')}</nav>
      <div class="conn" id="conn">连接中</div>
    </aside>`);
  },

  // The live connection. A short drop reconnects by itself; only a longer one gets the banner.
  conn(ok) {
    const c = UI.$('conn');
    c.textContent = ok ? '实时更新' : '重连中';
    c.className = 'conn ' + (ok ? 'ok' : 'bad');
    clearTimeout(UI._cut);
    if (ok) UI.$('cut').hidden = true;
    else UI._cut = setTimeout(() => { UI.$('cut').hidden = false; }, 2500);
  },

  pending(n) { const b = UI.$('pendN'); b.hidden = !n; b.textContent = n; },

  // ---- live updates ----

  // Makes el's content equal to html, keeping the nodes that are already there.
  // data-key: match by key, not by place. data-keep: never touch the inside.
  morph(el, html) {
    if (el._html === html) return;
    el._html = html;
    const t = el.cloneNode(false);
    t.innerHTML = html;
    UI._kids(el, t);
  },
  _kids(a, b) {
    const keyed = new Map();
    for (const c of a.children) if (c.dataset.key) keyed.set(c.dataset.key, c);
    let cur = a.firstChild;
    for (const n of [...b.childNodes]) {
      const key = n.nodeType === 1 ? n.dataset.key : '';
      let m = null;
      if (key) m = keyed.get(key);
      else if (cur && cur.nodeName === n.nodeName && !(cur.nodeType === 1 && cur.dataset.key)) m = cur;
      if (!m) { a.insertBefore(n, cur); continue; }
      if (m === cur) cur = cur.nextSibling; else a.insertBefore(m, cur);
      UI._node(m, n);
    }
    while (cur) { const next = cur.nextSibling; cur.remove(); cur = next; }
  },
  _node(m, n) {
    if (m.nodeType !== 1) { if (m.data !== n.data) m.data = n.data; return; }
    const open = m.nodeName === 'DETAILS';
    for (const { name } of [...m.attributes]) if (!n.hasAttribute(name) && !(open && name === 'open')) m.removeAttribute(name);
    for (const { name, value } of n.attributes) if (m.getAttribute(name) !== value) m.setAttribute(name, value);
    if ('keep' in n.dataset) return;
    UI._kids(m, n);
    if (m.nodeName === 'SELECT' && n.dataset.value != null && m !== document.activeElement) m.value = n.dataset.value;
  },

  // ---- messages ----

  toast(msg, bad) {
    let box = UI.$('toasts');
    if (!box) {
      document.body.insertAdjacentHTML('beforeend', '<div class="toasts" id="toasts" popover="manual" role="status"></div>');
      box = UI.$('toasts');
    }
    const t = document.createElement('div');
    t.className = 'toast' + (bad ? ' bad' : '');
    t.textContent = msg;
    box.append(t);
    if (box.matches(':popover-open')) box.hidePopover(); // shown again: above any dialog opened since
    box.showPopover();
    setTimeout(() => { t.remove(); if (!box.children.length) box.hidePopover(); }, bad ? 7000 : 3500);
  },

  // Runs a request; says what went wrong. Returns whether it worked.
  async run(fn, done) {
    try { await fn(); if (done) UI.toast(done); return true; } catch (e) { UI.toast(UI.zh(e), true); return false; }
  },

  // The server's errors, in the staff's words.
  zh(e) {
    const s = String((e && e.message) || e);
    if (e instanceof TypeError && /fetch|load failed|network/i.test(s)) return '连不上服务器，请稍后再试';
    for (const [re, out] of UI.ERR) { const m = s.match(re); if (m) return out.replace('$1', m[1]); }
    return s;
  },
  ERR: [
    [/^device (?:is|went) offline/, '设备离线了'],
    [/^device is busy/, '设备正在执行上一个指令，请等它完成'],
    [/^not an ESP32 app image/, '这不是固件文件（车选 car.bin，P4 选 wheel-controller.bin）'],
    [/^the image names no board/, '这个固件太旧，不支持无线升级'],
    [/^the image is for another board: it is for (\S+),/, '固件是给 $1 的，和这台不是同一种板'],
    [/^the image is bigger/, '固件太大，超过板子上的分区'],
    [/^the device's firmware can't update over WiFi/, '它现在的固件还不支持无线升级，要先用 USB 刷一次'],
    [/^the car is in a running session/, '车正在场次中，结束后再升级'],
    [/^the P4's engine is on/, 'P4 的引擎还开着，先熄火再升级'],
    [/^the device already runs this build/, '已经是这个固件了'],
    [/^the car's firmware can't change WiFi/, '这台车的固件还不支持无线更换 WiFi，先升级固件'],
    [/^the WiFi name must be/, 'WiFi 名称要 1 到 32 个字节'],
    [/^the WiFi password must be/, 'WiFi 密码要 8 到 64 位；没有密码的网络留空'],
    [/^no such firmware/, '找不到这个固件，请重新上传'],
    [/^the track already has a session/, '这条赛道的上一场还没结束'],
    [/^the session can't do that/, '场次状态已经变了，现在不能这样操作'],
    [/^a race needs a time or a lap limit/, '正赛要设时间或圈数'],
    [/^no cars: add entries/, '名单里还没有车：选至少一台，或勾选「名单外的车也计时」'],
    [/^car (\d+) entered twice/, '同一台车选了两次'],
    [/^car number \d+ out of range/, '车号要在 1 到 255 之间'],
    [/^duration and laps can't be negative/, '时间和圈数不能是负数'],
    [/^all 15 lap transponder codes/, '15 个计圈码都用完了，请先删除一台车'],
    [/^bad binding phrase/, '这个绑定短语不能用'],
    [/^station (.+) has no binding phrase/, '$1 还没设绑定短语'],
    [/^limit must be/, '限速要在 0 到 100 之间'],
    [/^name is required/, '请填名称'],
    [/^no request from this device/, '这台设备已经不在申请加入了，请确认它开着并连上 WiFi'],
    [/^no such session/, '找不到这场'], [/^no such track/, '没有这条赛道'], [/^no track for the arch/, '还没有赛道可以放这个拱门'],
    [/^the P4's engine is on/, 'P4 的引擎开着，请先熄火'],
    [/^this station has no P4/, '这个驾驶台没有 P4'],
    [/^too many devices waiting/, '等待加入的设备太多了'],
    [/not found$/, '找不到，可能已经被删除'],
  ],

  // ---- dialogs ----

  // A dialog with a form. body: html. submit(form): runs on OK; if it throws, the dialog stays and shows why.
  // Resolves with submit's result (or true), or null when cancelled.
  ask({ title, body = '', ok = '确定', cancel = '取消', danger, wide, submit, init }) {
    return new Promise(resolve => {
      const d = document.createElement('dialog');
      d.className = 'ask' + (wide ? ' wide' : '');
      d.innerHTML = `<form><h2>${UI.esc(title)}</h2><div class="bd">${body}</div>
        <div class="ft"><span class="err" role="alert"></span><button type="button" data-no>${cancel}</button><button class="${danger ? 'kill' : 'primary'}" data-ok>${ok}</button></div></form>`;
      document.body.append(d);
      const f = d.querySelector('form');
      let out = null;
      // not left to the close event alone: a browser holds that back while the page is hidden
      const end = () => { d.close(); d.remove(); resolve(out); };
      d.querySelector('[data-no]').onclick = end;
      d.addEventListener('close', end); // Esc
      f.addEventListener('submit', async e => {
        e.preventDefault();
        const b = f.querySelector('[data-ok]'), err = f.querySelector('.err');
        err.textContent = '';
        b.disabled = true;
        try { const r = submit ? await submit(f) : true; out = r == null ? true : r; end(); }
        catch (x) { err.textContent = UI.zh(x); b.disabled = false; }
      });
      if (init) init(f);
      d.setAttribute('aria-label', title);
      d.showModal();
      const first = f.querySelector('[autofocus]') || (danger && f.querySelector('[data-no]'));
      if (first) { first.focus(); if (first.select) first.select(); }
    });
  },

  rename(what, name, save) {
    return UI.ask({
      title: `${what}改名`, ok: '保存',
      body: `<div class="flds"><label class="fld">名称<input name="name" value="${UI.esc(name)}" autocomplete="off" autofocus></label></div>`,
      submit: f => save(f.elements.name.value.trim()),
    });
  },

  // A small menu at a button. items: [label, fn, {danger, off}] or null for a line.
  menu(at, items) {
    const open = document.querySelector('.menu');
    if (open) { open.remove(); if (open._at === at) return; }
    const m = document.createElement('div');
    m.className = 'menu';
    m.popover = 'auto';
    m._at = at;
    for (const it of items) {
      if (!it) { m.append(document.createElement('hr')); continue; }
      const b = document.createElement('button');
      b.textContent = it[0];
      if (it[2] && it[2].danger) b.className = 'danger';
      b.disabled = !!(it[2] && it[2].off);
      b.onclick = () => { m.hidePopover(); it[1](); };
      m.append(b);
    }
    (at.closest('dialog') || document.body).append(m);
    m.addEventListener('toggle', e => { if (e.newState === 'closed') setTimeout(() => m.remove(), 150); });
    m.showPopover();
    const r = at.getBoundingClientRect(), h = m.offsetHeight;
    m.style.left = Math.max(8, Math.min(r.right - m.offsetWidth, innerWidth - m.offsetWidth - 8)) + 'px';
    m.style.top = (r.bottom + 6 + h > innerHeight ? Math.max(8, r.top - h - 6) : r.bottom + 6) + 'px';
  },

  dot: cls => `<span class="dot ${cls || ''}"></span>`,
  tag: (text, cls) => `<span class="tag ${cls || ''}">${text}</span>`,
  meter: (frac, cls) => `<span class="meter ${cls || ''}"><i style="width:${Math.round(Math.max(0, Math.min(1, frac)) * 100)}%"></i></span>`,
};
