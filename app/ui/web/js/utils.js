/* Shared helpers: formatting, dialogs, toasts. */
(function () {
  const M = (window.Mihrab = window.Mihrab || {});

  M.qs = (sel, root) => (root || document).querySelector(sel);
  M.qsa = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  M.escape = function (value) {
    return String(value === undefined || value === null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  };

  const GREG_AR = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
  const GREG_EN = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const WD_AR = ['الأحد', 'الإثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت'];
  const WD_EN = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  M.GREG_AR = GREG_AR;
  M.GREG_EN = GREG_EN;
  M.WD_AR = WD_AR;
  M.WD_EN = WD_EN;

  M.lang = () => (M.state && M.state.language) || 'ar';

  /* ------------------------------------------------------------- time math */
  function offsetMinutes(iso) {
    // ISO strings from Python carry an explicit offset; honour it.
    const m = /([+-])(\d{2}):(\d{2})$/.exec(iso || '');
    if (!m) return null;
    const sign = m[1] === '-' ? -1 : 1;
    return sign * (parseInt(m[2], 10) * 60 + parseInt(m[3], 10));
  }

  M.parseWall = function (iso) {
    if (!iso) return null;
    const d = new Date(iso);
    if (isNaN(d.getTime())) return null;
    const off = offsetMinutes(iso);
    if (off === null) return d;
    return new Date(d.getTime() + off * 60000);
  };

  M.locationNow = function () {
    const offset = (M.state && M.state.offsetMs) || 0;
    return new Date(Date.now() + offset);
  };

  M.utcParts = function (date) {
    return {
      y: date.getUTCFullYear(), mo: date.getUTCMonth(), d: date.getUTCDate(),
      h: date.getUTCHours(), mi: date.getUTCMinutes(), s: date.getUTCSeconds(),
      wd: date.getUTCDay(),
    };
  };

  M.clock = function (iso, format) {
    const d = M.parseWall(iso);
    if (!d) return '--:--';
    const p = M.utcParts(d);
    const fmt = format || (M.state && M.state.settings.time_format) || '12';
    if (fmt === '24') {
      return String(p.h).padStart(2, '0') + ':' + String(p.mi).padStart(2, '0');
    }
    let h = p.h % 12;
    if (h === 0) h = 12;
    const suffix = p.h < 12 ? (M.lang() === 'ar' ? 'ص' : 'AM') : (M.lang() === 'ar' ? 'م' : 'PM');
    return h + ':' + String(p.mi).padStart(2, '0') + ' ' + suffix;
  };

  M.clockHM = function (hm, format) {
    if (!hm || hm === '-') return hm || '--:--';
    const parts = String(hm).split(':');
    const h = parseInt(parts[0], 10);
    const mi = parseInt(parts[1] || '0', 10);
    const fmt = format || (M.state && M.state.settings.time_format) || '12';
    if (fmt === '24') return String(h).padStart(2, '0') + ':' + String(mi).padStart(2, '0');
    let hh = h % 12;
    if (hh === 0) hh = 12;
    const suffix = h < 12 ? (M.lang() === 'ar' ? 'ص' : 'AM') : (M.lang() === 'ar' ? 'م' : 'PM');
    return hh + ':' + String(mi).padStart(2, '0') + ' ' + suffix;
  };

  M.clockDate = function (date) {
    const p = M.utcParts(date);
    const fmt = (M.state && M.state.settings.time_format) || '12';
    if (fmt === '24') return String(p.h).padStart(2, '0') + ':' + String(p.mi).padStart(2, '0') + ':' + String(p.s).padStart(2, '0');
    let h = p.h % 12;
    if (h === 0) h = 12;
    const suffix = p.h < 12 ? (M.lang() === 'ar' ? 'ص' : 'AM') : (M.lang() === 'ar' ? 'م' : 'PM');
    return h + ':' + String(p.mi).padStart(2, '0') + ' ' + suffix;
  };

  M.dayLabel = function (date) {
    const p = M.utcParts(date);
    return (M.lang() === 'ar' ? WD_AR[p.wd] : WD_EN[p.wd]) + '، ' + p.d + ' ' +
      (M.lang() === 'ar' ? GREG_AR[p.mo] : GREG_EN[p.mo]) + ' ' + p.y;
  };

  M.shortDate = function (iso) {
    const d = M.parseWall(iso);
    if (!d) return '';
    const p = M.utcParts(d);
    return p.d + ' ' + (M.lang() === 'ar' ? GREG_AR[p.mo] : GREG_EN[p.mo]);
  };

  M.dateFromISO = function (iso) {
    if (!iso) return null;
    const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
    if (!y || !m || !d) return null;
    return new Date(Date.UTC(y, m - 1, d));
  };

  M.isoFromDate = function (date) {
    return date.getUTCFullYear() + '-' + String(date.getUTCMonth() + 1).padStart(2, '0') + '-' +
      String(date.getUTCDate()).padStart(2, '0');
  };

  M.addDays = function (iso, days) {
    const d = M.dateFromISO(iso);
    if (!d) return iso;
    d.setUTCDate(d.getUTCDate() + days);
    return M.isoFromDate(d);
  };

  M.todayISO = function () {
    const n = M.locationNow();
    if (!n) return new Date().toISOString().slice(0, 10);
    const p = M.utcParts(n);
    return p.y + '-' + String(p.mo + 1).padStart(2, '0') + '-' + String(p.d).padStart(2, '0');
  };

  M.gregLong = function (iso) {
    const d = M.dateFromISO(iso);
    if (!d) return '';
    const p = M.utcParts(d);
    return p.d + ' ' + (M.lang() === 'ar' ? GREG_AR[p.mo] : GREG_EN[p.mo]) + ' ' + p.y;
  };

  M.gregMonth = function (year, month) {
    return (M.lang() === 'ar' ? GREG_AR : GREG_EN)[month - 1] + ' ' + year;
  };

  M.clockSpan = function (seconds) {
    seconds = Math.max(0, Math.floor(seconds || 0));
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = seconds % 60;
    if (h > 0) return String(h).padStart(2, '0') + ':' + String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
    return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
  };

  M.humanSpan = function (seconds) {
    seconds = Math.max(0, Math.floor(seconds || 0));
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    if (h > 0) return M.lang() === 'ar' ? `${h} س ${m} د` : `${h}h ${m}m`;
    if (m > 0) return M.lang() === 'ar' ? `${m} ${M.t('common.minute')}` : `${m} min`;
    return M.lang() === 'ar' ? `${seconds} ث` : `${seconds}s`;
  };

  M.pct = function (value) {
    const v = Number(value) || 0;
    return Math.max(0, Math.min(100, v <= 1 ? v * 100 : v));
  };

  M.fmtNum = function (n) {
    return Number(n || 0).toLocaleString(M.lang() === 'ar' ? 'ar-EG' : 'en-US', { maximumFractionDigits: 0 });
  };

  M.formatBytes = function (bytes) {
    const b = Number(bytes) || 0;
    if (b < 1024) return b + ' B';
    if (b < 1024 * 1024) return (b / 1024).toFixed(1) + ' KB';
    if (b < 1024 * 1024 * 1024) return (b / 1024 / 1024).toFixed(1) + ' MB';
    return (b / 1024 / 1024 / 1024).toFixed(2) + ' GB';
  };

  /* -------------------------------------------------------------- visuals */
  M.ring = function (percent, size, opts) {
    const o = opts || {};
    const s = size || 120;
    const stroke = o.stroke || 6;
    const r = (s - stroke) / 2;
    const c = 2 * Math.PI * r;
    const p = M.pct(percent) / 100;
    const track = o.track || 'rgba(255,255,255,.14)';
    const color = o.color || 'var(--gold)';
    const id = 'g' + Math.random().toString(36).slice(2, 8);
    return `<svg width="${s}" height="${s}" viewBox="0 0 ${s} ${s}">
      <defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="${color}" stop-opacity=".95"/>
        <stop offset="100%" stop-color="${o.color2 || color}" stop-opacity=".65"/>
      </linearGradient></defs>
      <circle cx="${s / 2}" cy="${s / 2}" r="${r}" fill="none" stroke="${track}" stroke-width="${stroke}"/>
      <circle cx="${s / 2}" cy="${s / 2}" r="${r}" fill="none" stroke="url(#${id})" stroke-width="${stroke}"
        stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - p)}"
        style="transition: stroke-dashoffset .8s ease"/>
    </svg>`;
  };

  M.prayerIcon = function (key) {
    const map = { fajr: 'sunrise', sunrise: 'sun', dhuhr: 'sun', asr: 'sun', maghrib: 'sunset', isha: 'moon' };
    return M.icon(map[key] || 'clock', 16);
  };

  M.empty = function (text, icon) {
    return `<div class="empty">${M.icon(icon || 'sparkles', 30)}<div>${M.escape(text)}</div></div>`;
  };

  /* --------------------------------------------------------------- toasts */
  M.toast = function (message, type) {
    const root = M.qs('#toasts');
    if (!root) return;
    const el = document.createElement('div');
    el.className = 'toast' + (type === 'error' ? ' error' : '');
    el.innerHTML = M.icon(type === 'error' ? 'alert' : type === 'info' ? 'info' : 'check-circle', 15) +
      `<span>${M.escape(message)}</span>`;
    root.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transform = 'translateY(6px)';
      el.style.transition = 'all .25s ease';
      setTimeout(() => el.remove(), 260);
    }, type === 'error' ? 4600 : 3000);
  };

  /* --------------------------------------------------------------- modals */
  let modalOpen = null;

  M.closeModal = function () {
    const root = M.qs('#modalRoot');
    if (root) root.innerHTML = '';
    modalOpen = null;
    document.removeEventListener('keydown', onModalKey);
  };

  function onModalKey(e) {
    if (e.key === 'Escape') M.closeModal();
  }

  M.modal = function (opts) {
    M.closeModal();
    const root = M.qs('#modalRoot');
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    const box = document.createElement('div');
    box.className = 'modal' + (opts.wide ? ' wide' : '');
    box.innerHTML = `<h3>${M.escape(opts.title || '')}</h3>` +
      (opts.desc ? `<div class="m-desc">${opts.desc}</div>` : '') +
      `<div class="m-body"></div>` +
      `<div class="modal-actions"></div>`;
    const body = box.querySelector('.m-body');
    if (typeof opts.body === 'string') body.innerHTML = opts.body;
    else if (opts.body) body.appendChild(opts.body);
    const actions = box.querySelector('.modal-actions');
    (opts.actions || []).forEach((a) => {
      const b = document.createElement('button');
      b.className = 'btn ' + (a.kind || 'ghost') + (a.small ? ' small' : '');
      b.textContent = a.label;
      b.addEventListener('click', () => {
        if (!a.onClick || a.onClick(b) !== false) M.closeModal();
      });
      actions.appendChild(b);
    });
    overlay.appendChild(box);
    overlay.addEventListener('mousedown', (e) => {
      if (e.target === overlay) M.closeModal();
    });
    root.appendChild(overlay);
    document.addEventListener('keydown', onModalKey);
    modalOpen = box;
    const focusable = box.querySelector('input, textarea, select, button.btn');
    if (focusable) setTimeout(() => focusable.focus(), 60);
    return box;
  };

  M.confirm = function (opts) {
    return new Promise((resolve) => {
      let settled = false;
      const done = (v) => {
        if (settled) return;
        settled = true;
        M.closeModal();
        resolve(v);
      };
      M.modal({
        title: opts.title,
        desc: opts.body ? `<div>${opts.body}</div>` : '',
        actions: [
          { label: opts.cancelLabel || M.t('common.cancel'), kind: 'ghost', onClick: () => done(false) },
          { label: opts.confirmLabel || M.t('common.confirm'), kind: opts.danger ? 'danger' : 'gold', onClick: () => done(true) },
        ],
      });
      const box = modalOpen;
      if (box) {
        const closeBtn = box.querySelector('.modal-actions .btn.ghost');
        if (closeBtn) closeBtn.addEventListener('click', () => done(false), { once: true });
      }
    });
  };

  M.prompt = function (opts) {
    return new Promise((resolve) => {
      let settled = false;
      const done = (v) => {
        if (settled) return;
        settled = true;
        M.closeModal();
        resolve(v);
      };
      const box = M.modal({
        title: opts.title,
        desc: opts.desc,
        body: `<div class="field"><label>${M.escape(opts.label || '')}</label>
          <input class="input" id="promptInput" value="${M.escape(opts.value || '')}" placeholder="${M.escape(opts.placeholder || '')}" /></div>`,
        actions: [
          { label: M.t('common.cancel'), kind: 'ghost', onClick: () => done(null) },
          {
            label: opts.confirmLabel || M.t('common.save'), kind: 'gold',
            onClick: () => {
              const input = M.qs('#promptInput');
              done((input && input.value.trim()) || '');
            },
          },
        ],
      });
      const input = box && box.querySelector('#promptInput');
      if (input) {
        input.addEventListener('keydown', (e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            done(input.value.trim());
          }
        });
      }
    });
  };

  M.debounce = function (fn, wait) {
    let t = null;
    return function (...args) {
      clearTimeout(t);
      t = setTimeout(() => fn.apply(this, args), wait);
    };
  };

  M.throttleRAF = function (fn) {
    let pending = false;
    let lastArgs = null;
    return function (...args) {
      lastArgs = args;
      if (pending) return;
      pending = true;
      requestAnimationFrame(() => {
        pending = false;
        fn.apply(this, lastArgs);
      });
    };
  };

  M.copyText = async function (text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (e) {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      let ok = false;
      try { ok = document.execCommand('copy'); } catch (_) { ok = false; }
      ta.remove();
      return ok;
    }
  };

  M.statusLabel = function (status) {
    const map = {
      started: M.t('set.log.started'), failed: M.t('set.log.failed'),
      disabled: M.t('set.log.disabled'), missed: M.t('set.log.missed'),
      notified: M.t('set.log.notified'), reminder: M.t('set.log.reminder'),
    };
    return map[status] || status;
  };
})();
