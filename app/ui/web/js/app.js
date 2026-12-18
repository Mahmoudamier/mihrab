/* App bootstrap: state, router, live clock, backend events. */
(function () {
  const M = (window.Mihrab = window.Mihrab || {});

  M.state = {
    language: 'ar',
    route: 'dashboard',
    page: null,
    settings: {},
    settingsSection: null,
    azkarTab: 'azkar',
    update: null,
    updateProgress: 0,
    offsetMs: 0,
  };

  const OFFSET_RE = /([+-])(\d{2}):(\d{2})$/;

  function offsetOf(iso) {
    const m = OFFSET_RE.exec(iso || '');
    if (!m) return null;
    const sign = m[1] === '-' ? -1 : 1;
    return sign * (parseInt(m[2], 10) * 60 + parseInt(m[3], 10)) * 60000;
  }

  /* --------------------------------------------------------------- state */
  M.applyPrayer = function (prayer) {
    if (!prayer) return;
    M.state.prayer = prayer;
    M.state.nextPrayer = (prayer.schedule && prayer.schedule.next) || null;
    if (prayer.location) M.state.location = prayer.location;
    if (prayer.now) {
      const off = offsetOf(prayer.now);
      if (off !== null) M.state.offsetMs = off;
    }
    M.nextMini();
  };

  M.updateMini = function () {
    if (typeof M.nextMini === 'function') M.nextMini();
  };

  async function loadBootstrap() {
    const data = await M.request('bootstrap', {});
    M.state.settings = data.settings || {};
    M.state.language = M.state.settings.language || 'ar';
    M.state.location = data.location || {};
    M.state.methods = data.methods || [];
    M.state.asrLabels = data.asrLabels || {};
    M.state.highLatLabels = data.highLatLabels || {};
    M.state.hijri = data.hijri || {};
    M.state.events = data.events || [];
    M.state.audioDevices = data.audioDevices || [];
    M.state.azkar = data.azkar || {};
    M.state.tasbeeh = data.tasbeeh || {};
    M.state.adhan = data.adhan || { files: [], logs: [] };
    M.state.countries = data.countries || [];
    M.state.timezones = data.timezones || [];
    M.state.app = data.app || {};
    M.state.db = data.db || {};
    M.state.update = data.update || null;
    M.state.widget = data.widget || null;
    M.applyPrayer(data.prayer);
    M.renderUpdateChip();
    return data;
  }

  /* -------------------------------------------------------------- routing */
  M.navigate = function (route, opts) {
    if (!M.pages[route]) route = 'dashboard';
    const o = opts || {};
    if (o.section) M.state.settingsSection = o.section;
    if (o.tab) M.state.azkarTab = o.tab;
    const changed = M.state.route !== route;
    M.state.route = route;
    if (changed) M.state.settingsSection = o.section || (route === 'settings' ? M.state.settingsSection : null);
    if (typeof M.renderNav === 'function') M.renderNav();
    const meta = M.pageMeta(route);
    const title = M.qs('#pageTitle');
    const sub = M.qs('#pageSub');
    if (title) title.textContent = M.t(meta.title);
    if (sub) sub.textContent = M.t(meta.sub);
    M.renderPage();
    const page = M.qs('#page');
    if (page) page.scrollTop = 0;
    window.scrollTo(0, 0);
  };

  M.refreshPage = function () {
    if (M.state.page && typeof M.state.page.onLeave === 'function') {
      try { M.state.page.onLeave(); } catch (e) { console.error(e); }
    }
    M.renderPage();
  };

  M.renderPage = function () {
    const root = M.qs('#page');
    if (!root) return;
    const page = M.pages[M.state.route] || M.pages.dashboard;
    M.state.page = page;
    root.innerHTML = '';
    try {
      page.render(root);
    } catch (e) {
      console.error('Page render failed:', e);
      root.innerHTML = `<div class="card">${M.empty((e && e.message) || M.t('common.error'), 'alert')}</div>`;
    }
  };

  /* ------------------------------------------------------------ settings UI */
  M.bindSettingInputs = function (root) {
    const scope = root || document;
    if (typeof M.bindRanges === 'function') M.bindRanges(scope);
    scope.querySelectorAll('[data-setting]').forEach((el) => {
      if (el.getAttribute('data-range-for')) return;
      if (el._mihrabBound) return;
      el._mihrabBound = true;
      const key = el.getAttribute('data-setting');
      const type = el.getAttribute('data-type') || (el.type === 'checkbox' ? 'bool' : 'text');
      const commit = () => {
        let value;
        if (type === 'bool') value = !!el.checked;
        else if (type === 'number') value = Number(el.value) || 0;
        else if (type === 'number-or-null') value = String(el.value).trim() === '' ? null : Number(el.value);
        else value = el.value;
        M.setSetting(key, value).then((ok) => {
          if (!ok && type === 'bool') el.checked = !el.checked;
        });
      };
      if (el.type === 'checkbox' || el.tagName === 'SELECT') el.addEventListener('change', commit);
      else el.addEventListener('change', commit);
    });
  };

  /* -------------------------------------------------------------- language */
  M.changeLanguage = async function (lang) {
    if (!lang) return;
    M.state.language = lang;
    try {
      await loadBootstrap();
    } catch (e) {
      M.toast(e.message, 'error');
    }
    M.renderShellLabels();
    M.applyTheme(M.state.settings.theme);
    if (M.state.page && typeof M.state.page.onEvent === 'function') M.state.page.onEvent('language', {});
    M.refreshPage();
  };

  /* ---------------------------------------------------------------- events */
  const adhanChip = {
    show(name) {
      const chip = M.qs('#adhanChip');
      if (!chip) return;
      const label = chip.querySelector('[data-i18n="topbar.adhanPlaying"]');
      if (label) label.textContent = name ? `${M.t('topbar.adhanPlaying')} · ${name}` : M.t('topbar.adhanPlaying');
      chip.hidden = false;
    },
    hide() {
      const chip = M.qs('#adhanChip');
      if (chip) chip.hidden = true;
    },
  };

  M.renderUpdateChip = function () {
    const chip = M.qs('#updateChip');
    if (!chip) return;
    const u = M.state.update || {};
    const show = !!(u.newer && !u.downloading && u.postponed !== u.available);
    chip.hidden = !show;
    const label = chip.querySelector('span');
    if (label && show) {
      label.textContent = M.t('set.updateAvailableShort') + (u.available ? ' · ' + u.available : '');
    }
  };

  let refreshTimer = null;
  function scheduleRefresh(delay) {
    clearTimeout(refreshTimer);
    refreshTimer = setTimeout(async () => {
      try {
        const data = await M.request('refresh', {});
        if (data.prayer) M.applyPrayer(data.prayer);
        if (data.hijri) M.state.hijri = data.hijri;
        if (data.azkarSummary) M.state.azkar = Object.assign({}, M.state.azkar, { summary: data.azkarSummary });
        if (data.tasbeeh) M.state.tasbeeh = data.tasbeeh;
        if (data.update) { M.state.update = data.update; M.renderUpdateChip(); }
      } catch (e) {
        /* keep old data */
      }
      M.refreshPage();
    }, delay || 350);
  }

  M.handleEvent = function (name, data) {
    switch (name) {
      case 'tick': {
        if (data && data.key) {
          const prevKey = M.state.nextPrayer && M.state.nextPrayer.key;
          const prevDate = M.state.nextPrayer && M.state.nextPrayer.at;
          M.state.nextPrayer = data;
          if (M.state.prayer && M.state.prayer.schedule) {
            M.state.prayer.schedule.next = data;
          }
          if (data.nowIso) {
            const off = offsetOf(data.nowIso);
            if (off !== null) M.state.offsetMs = off;
          }
          M.nextMini();
          if (prevKey && (prevKey !== data.key || prevDate !== data.at)) scheduleRefresh(400);
        }
        if (M.state.page && typeof M.state.page.onTick === 'function') M.state.page.onTick();
        break;
      }
      case 'date_changed':
        scheduleRefresh(200);
        break;
      case 'times_changed':
        scheduleRefresh(250);
        break;
      case 'resumed':
        scheduleRefresh(250);
        break;
      case 'setting_changed':
        if (data && data.key === 'theme') M.applyTheme(M.state.settings.theme);
        break;
      case 'adhan_started': {
        const name = data && (data.name || M.prayerName(data.prayer));
        adhanChip.show(name);
        M.toast(`${M.t('toast.prayerTime')} — ${name}`);
        break;
      }
      case 'adhan_finished':
      case 'adhan_failed':
        adhanChip.hide();
        if (name === 'adhan_failed' && data && data.reason) M.toast(data.reason, 'error');
        break;
      case 'playing':
        if (data && data.playing === false) adhanChip.hide();
        break;
      case 'pre_notification':
        if (data && data.prayer) M.toast(`${M.t('toast.prePrayer')} — ${M.prayerName(data.prayer)}`, 'info');
        break;
      case 'audio_error':
        if (data && data.message) M.toast(data.message, 'error');
        break;
      case 'logs_changed':
        if (M.state.page && typeof M.state.page.onLogs === 'function') M.state.page.onLogs();
        break;
      case 'navigate':
        if (data && data.page) M.navigate(data.page, { section: data.section, tab: data.tab });
        break;
      case 'update_state': {
        const prev = M.state.update || {};
        M.state.update = data || {};
        if (!data || !data.downloading) M.state.updateProgress = data && data.ready ? 100 : (data && data.downloading ? M.state.updateProgress : 0);
        M.renderUpdateChip();
        if (data && data.available && data.newer && data.available !== prev.available) {
          M.toast(M.t('set.updateAvailableShort') + ' — ' + data.available, 'info');
        }
        break;
      }
      case 'update_progress':
        M.state.updateProgress = Math.max(0, Math.min(100, Number(data && data.percent) || 0));
        break;
      case 'update_message':
        if (data && (data.title || data.body)) M.toast([data.title, data.body].filter(Boolean).join(' — '));
        break;
      default:
        break;
    }
    if (M.state.page && typeof M.state.page.onEvent === 'function') {
      try { M.state.page.onEvent(name, data); } catch (e) { console.error(e); }
    }
  };
  M.onEvent = M.handleEvent;

  /* ------------------------------------------------------------- realtime */
  function tickClock() {
    const now = M.locationNow();
    const p = M.utcParts(now);
    const clock = M.qs('#liveClock');
    if (clock) clock.textContent = String(p.h).padStart(2, '0') + ':' + String(p.mi).padStart(2, '0') + ':' + String(p.s).padStart(2, '0');
    const date = M.qs('#liveDate');
    if (date) {
      date.textContent = (M.lang() === 'ar' ? M.WD_AR[p.wd] : M.WD_EN[p.wd]) + ' · ' + p.d + ' ' +
        (M.lang() === 'ar' ? M.GREG_AR[p.mo] : M.GREG_EN[p.mo]);
    }
    M.nextMini();
    if (M.state.page && typeof M.state.page.onSecond === 'function') {
      try { M.state.page.onSecond(); } catch (e) { /* keep clock alive */ }
    }
  }

  /* ---------------------------------------------------------------- shell */
  function bindShell() {
    const themeBtn = M.qs('#themeBtn');
    if (themeBtn && !themeBtn._bound) {
      themeBtn._bound = true;
      themeBtn.addEventListener('click', () => {
        const current = M.state.settings.theme || 'system';
        const effective = current === 'system'
          ? (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
          : current;
        M.setSetting('theme', effective === 'dark' ? 'light' : 'dark');
      });
    }
    const langBtn = M.qs('#langBtn');
    if (langBtn && !langBtn._bound) {
      langBtn._bound = true;
      langBtn.addEventListener('click', () => {
        M.setSetting('language', M.state.language === 'ar' ? 'en' : 'ar');
      });
    }
    const settingsBtn = M.qs('#settingsBtn');
    if (settingsBtn && !settingsBtn._bound) {
      settingsBtn._bound = true;
      settingsBtn.addEventListener('click', () => M.navigate('settings'));
    }
    const updateChip = M.qs('#updateChip');
    if (updateChip && !updateChip._bound) {
      updateChip._bound = true;
      updateChip.addEventListener('click', () => {
        M.state.settingsSection = 'updates';
        M.navigate('settings', { section: 'updates' });
      });
    }
    const stop = M.qs('#stopAdhan');
    if (stop && !stop._bound) {
      stop._bound = true;
      stop.addEventListener('click', async (e) => {
        e.stopPropagation();
        try { await M.request('adhan_stop', {}); } catch (err) { /* ignore */ }
        adhanChip.hide();
      });
    }
    const brand = M.qs('#brand');
    if (brand && !brand._bound) {
      brand._bound = true;
      brand.style.cursor = 'pointer';
      brand.addEventListener('click', () => M.navigate('dashboard'));
    }
    M.bindSettingInputs(document);
  }

  function startTimers() {
    if (M._clockTimer) return;
    M._clockTimer = setInterval(tickClock, 1000);
    tickClock();
  }

  /* ----------------------------------------------------------------- boot */
  let booting = false;

  function fatal(err) {
    const root = M.qs('#page');
    if (!root) return;
    root.innerHTML = `<div class="card" style="max-width:620px;margin:40px auto;text-align:center">
      <div class="empty">${M.icon('alert', 34)}
        <div>${M.escape((err && err.message) || M.t('common.error'))}</div>
        <button class="btn gold" id="retryBoot" style="margin-top:10px">${M.t('common.retry')}</button>
      </div></div>`;
    const retry = M.qs('#retryBoot');
    if (retry) retry.addEventListener('click', () => boot(true));
  }

  async function boot(retry) {
    if (booting) return;
    booting = true;
    if (retry) {
      const root = M.qs('#page');
      if (root) root.innerHTML = M.empty(M.t('common.loading'), 'clock');
    }
    try {
      await M.initChannel();
      await loadBootstrap();
      M.renderShellLabels();
      M.applyTheme(M.state.settings.theme || 'system');
      bindShell();
      startTimers();
      M.navigate('dashboard');
      if (M.state.settings.start_minimized && M.state.app && !M.state.app.startupEnabled) {
        /* still show the window; start_minimized only applies at launch */
      }
      console.log('Mihrab UI ready', M.state.app.version || '');
    } catch (e) {
      console.error('Bootstrap failed', e);
      fatal(e);
    } finally {
      booting = false;
    }
  }

  M.boot = boot;

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => boot(false));
  } else {
    boot(false);
  }
})();
