/* Shell building blocks shared by all pages. */
(function () {
  const M = (window.Mihrab = window.Mihrab || {});

  M.NAV = [
    { id: 'dashboard', label: 'nav.dashboard', icon: 'home' },
    { id: 'prayer', label: 'nav.prayer', icon: 'clock' },
    { id: 'hijri', label: 'nav.hijri', icon: 'calendar' },
    { id: 'azkar', label: 'nav.azkar', icon: 'beads' },
  ];

  M.PRAYER_AR = { fajr: 'الفجر', sunrise: 'الشروق', dhuhr: 'الظهر', asr: 'العصر', maghrib: 'المغرب', isha: 'العشاء' };
  M.PRAYER_EN = { fajr: 'Fajr', sunrise: 'Sunrise', dhuhr: 'Dhuhr', asr: 'Asr', maghrib: 'Maghrib', isha: 'Isha' };

  M.prayerName = function (key) {
    return (M.lang() === 'ar' ? M.PRAYER_AR : M.PRAYER_EN)[key] || key;
  };

  M.renderNav = function () {
    const nav = M.qs('#nav');
    if (!nav) return;
    nav.innerHTML = M.NAV.map(
      (item) => `<button class="nav-item${M.state.route === item.id ? ' active' : ''}" data-page="${item.id}">
        ${M.icon(item.icon, 19)}<span>${M.t(item.label)}</span></button>`
    ).join('');
    nav.querySelectorAll('[data-page]').forEach((btn) => {
      btn.addEventListener('click', () => M.navigate(btn.getAttribute('data-page')));
    });
  };

  M.pageMeta = function (page) {
    const map = {
      dashboard: { title: 'nav.dashboard', sub: 'app.tagline' },
      prayer: { title: 'prayer.title', sub: 'prayer.sub' },
      hijri: { title: 'hijri.title', sub: 'hijri.sub' },
      azkar: { title: 'azkar.title', sub: 'azkar.sub' },
      settings: { title: 'settings.title', sub: 'settings.sub' },
    };
    return map[page] || map.dashboard;
  };

  M.sectionHead = function (title, hint, action) {
    return `<div class="section-head"><h2 class="section-title">${M.escape(title)}</h2>
      ${hint ? `<span class="hint">${hint}</span>` : ''}${action || ''}</div>`;
  };

  M.statCard = function (icon, value, label, side) {
    return `<div class="card stat-card">${M.icon(icon, 18, '')}
      <div class="stat-card-txt"><div class="stat-value">${M.escape(value)}</div>
      <div class="stat-label">${M.escape(label)}</div></div>${side ? `<div class="stat-side">${side}</div>` : ''}</div>`;
  };

  M.switchRow = function (key, label, desc, checked, extra) {
    return `<div class="setting-row">
      <div><div class="s-label">${M.escape(label)}</div>${desc ? `<div class="s-desc">${M.escape(desc)}</div>` : ''}</div>
      <div class="s-control">
        ${extra || ''}
        <label class="switch"><input type="checkbox" data-setting="${key}" data-type="bool" ${checked ? 'checked' : ''}/><span></span></label>
      </div></div>`;
  };

  M.settingRow = function (label, desc, control) {
    return `<div class="setting-row">
      <div><div class="s-label">${M.escape(label)}</div>${desc ? `<div class="s-desc">${M.escape(desc)}</div>` : ''}</div>
      <div class="s-control">${control}</div></div>`;
  };

  M.select = function (key, value, options, extraClass) {
    const html = options
      .map((o) => `<option value="${M.escape(o.value)}" ${String(o.value) === String(value) ? 'selected' : ''}>${M.escape(o.label)}</option>`)
      .join('');
    return `<select class="input ${extraClass || ''}" data-setting="${key}">${html}</select>`;
  };

  M.optionLabel = function (obj, arKey, enKey) {
    if (!obj) return '';
    return M.lang() === 'ar' ? obj[arKey] || obj[enKey] || '' : obj[enKey] || obj[arKey] || '';
  };

  M.methodLabel = function (m) {
    return M.lang() === 'ar' ? m.ar : m.en;
  };

  M.badge = function (text, kind) {
    return `<span class="badge ${kind || ''}">${M.escape(text)}</span>`;
  };

  M.rangeVal = function (key, value, min, max, step, unit) {
    return `<div class="range-row">
      <input class="range" type="range" min="${min}" max="${max}" step="${step || 1}" value="${value}"
        data-range-for="${key}" />
      <span class="range-val" id="rangeVal-${key}">${value}${unit || ''}</span>
    </div>`;
  };

  M.bindRanges = function (root) {
    (root || document).querySelectorAll('[data-range-for]').forEach((input) => {
      if (input._mihrabRangeBound) return;
      input._mihrabRangeBound = true;
      const key = input.getAttribute('data-range-for');
      const out = (root || document).querySelector('#rangeVal-' + key);
      input.addEventListener('input', () => {
        if (out) out.textContent = input.value + (input.getAttribute('data-unit') || '');
        const settingKey = input.getAttribute('data-setting');
        if (!settingKey) return;
        if (key === 'adhan_volume' || key === 'adhan_volume_by_prayer') {
          const player = M.qs('#adhanVolumePreview');
          if (player) player.textContent = input.value + '%';
        }
      });
      input.addEventListener('change', () => {
        const settingKey = input.getAttribute('data-setting');
        if (!settingKey) return;
        M.setSetting(settingKey, Number(input.value));
      });
    });
  };

  M.logStatusKind = function (status) {
    if (status === 'failed' || status === 'missed') return 'red';
    if (status === 'started') return 'green';
    if (status === 'disabled') return '';
    return 'gold';
  };

  M.logRow = function (log) {
    const kindLabel = M.t('log.kind.' + log.kind) || log.kind;
    const when = log.firedAt ? String(log.firedAt).replace('T', ' ').slice(0, 16) : '';
    return `<div class="adhan-file" style="margin-bottom:6px">
      <div class="grow"><div class="af-name">${M.escape(log.prayerName)} — ${M.escape(kindLabel)}</div>
      <div class="af-meta">${M.escape(log.date)} · ${M.statusLabel(log.status)} ${log.detail ? '· ' + M.escape(log.detail) : ''}</div></div>
      <div class="af-actions">${M.badge(M.statusLabel(log.status), M.logStatusKind(log.status))}</div>
    </div>`;
  };

  /* ----------------------------------------------------- settings plumbing */
  M.setSetting = async function (key, value, opts) {
    const o = opts || {};
    try {
      if (key === 'start_with_windows') {
        const res = await M.request('set_startup', { enabled: !!value });
        M.state.settings[key] = !!res.enabled;
        if (M.state.app) M.state.app.startupEnabled = !!res.enabled;
      } else {
        await M.request('set_setting', { key, value });
        M.state.settings[key] = value;
      }
      if (key === 'theme') M.applyTheme(value);
      if (key === 'language') await M.changeLanguage(value);
      if (!o.silent) M.toast(M.t('toast.savedOne'));
      if (o.refresh) M.refreshPage();
      if (o.after) o.after();
      return true;
    } catch (e) {
      M.toast(e.message || M.t('toast.error'), 'error');
      return false;
    }
  };

  M.applyTheme = function (theme) {
    let value = theme || 'system';
    if (value === 'system') {
      const mq = window.matchMedia('(prefers-color-scheme: dark)');
      value = mq.matches ? 'dark' : 'light';
      if (!M._systemThemeBound) {
        M._systemThemeBound = true;
        mq.addEventListener('change', () => {
          if ((M.state.settings.theme || 'system') === 'system') {
            document.documentElement.setAttribute('data-theme', mq.matches ? 'dark' : 'light');
          }
        });
      }
    }
    document.documentElement.setAttribute('data-theme', value);
    const icon = M.qs('#themeIcon');
    if (icon) icon.innerHTML = M.icon(value === 'dark' ? 'moon' : 'sun', 17);
  };

  M.renderShellLabels = function () {
    document.documentElement.lang = M.lang();
    document.documentElement.dir = M.lang() === 'ar' ? 'rtl' : 'ltr';
    M.applyI18n(document);
    M.renderNav();
    const meta = M.pageMeta(M.state.route);
    M.qs('#pageTitle').textContent = M.t(meta.title);
    M.qs('#pageSub').textContent = M.t(meta.sub);
    M.qs('#langBtn').textContent = M.lang() === 'ar' ? 'EN' : 'ع';
    const theme = (M.state.settings && M.state.settings.theme) || 'system';
    const icon = M.qs('#themeIcon');
    const effective = theme === 'system' ? (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : theme;
    if (icon) icon.innerHTML = M.icon(effective === 'dark' ? 'moon' : 'sun', 17);
    const sIcon = M.qs('#settingsIcon');
    if (sIcon) sIcon.innerHTML = M.icon('settings', 17);
    if (typeof M.renderUpdateChip === 'function') M.renderUpdateChip();
    const ver = M.qs('#version');
    if (ver && M.state.app) ver.textContent = 'v' + M.state.app.version;
  };

  M.nextMini = function () {
    const nxt = M.state.nextPrayer;
    const nameEl = M.qs('#miniName');
    const timeEl = M.qs('#miniTime');
    const countEl = M.qs('#miniCount');
    if (!nameEl) return;
    if (!nxt || !nxt.at) {
      nameEl.textContent = '—';
      timeEl.textContent = '—';
      countEl.textContent = '';
      return;
    }
    nameEl.textContent = M.prayerName(nxt.key);
    timeEl.textContent = M.clock(nxt.at);
    const seconds = (Date.parse(nxt.at) - Date.now()) / 1000;
    countEl.textContent = seconds > 0 ? M.t('dash.remaining') + ' ' + M.humanSpan(seconds) : '';
  };

  M.quickTile = function (page, icon, label) {
    return `<button class="quick" data-go="${page}">
      <span class="q-ico">${M.icon(icon, 17)}</span>
      <span class="q-label">${M.escape(label)}</span></button>`;
  };

  M.progress = function (value, gold) {
    return `<div class="progress-line${gold ? ' gold' : ''}"><i style="width:${M.pct(value)}%"></i></div>`;
  };

  M.adhanBadge = function (log) {
    return M.badge(M.statusLabel(log.status), M.logStatusKind(log.status));
  };
})();
