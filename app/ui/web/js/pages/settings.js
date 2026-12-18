/* Settings: general, location, calculation, adhan, widget, updates, data, about */
(function () {
  const M = (window.Mihrab = window.Mihrab || {});
  M.pages = M.pages || {};

  const SECTIONS = [
    { id: 'general', label: 'set.general', icon: 'settings' },
    { id: 'location', label: 'set.location', icon: 'map-pin' },
    { id: 'calculation', label: 'set.calculation', icon: 'compass' },
    { id: 'adhan', label: 'set.adhan', icon: 'volume' },
    { id: 'widget', label: 'set.widget', icon: 'monitor' },
    { id: 'updates', label: 'set.updates', icon: 'download' },
    { id: 'data', label: 'set.data', icon: 'database' },
    { id: 'about', label: 'set.about', icon: 'info' },
  ];

  const page = {
    section: 'general',
    adhanLogs: null,
    dbInfo: null,
    _locResults: null,
    _token: 0,
    _locBusy: false,

    render(root) {
      if (M.state.settingsSection && SECTIONS.some((x) => x.id === M.state.settingsSection)) {
        this.section = M.state.settingsSection;
      }
      root.innerHTML = `<div class="settings-layout">
        <aside class="settings-nav">
          ${SECTIONS.map((x) => `<button data-section="${x.id}" class="${x.id === this.section ? 'active' : ''}">${M.icon(x.icon, 15)}<span>${M.t(x.label)}</span></button>`).join('')}
        </aside>
        <div class="settings-panel" id="settingsPanel"></div>
      </div>`;
      root.querySelectorAll('[data-section]').forEach((b) => b.addEventListener('click', () => {
        this.section = b.getAttribute('data-section');
        M.state.settingsSection = this.section;
        root.querySelectorAll('[data-section]').forEach((x) => x.classList.toggle('active', x === b));
        this.renderPanel();
      }));
      this.renderPanel();
    },

    renderPanel() {
      const panel = M.qs('#settingsPanel');
      if (!panel) return;
      const map = {
        general: () => this.general(),
        location: () => this.location(),
        calculation: () => this.calculation(),
        adhan: () => this.adhan(),
        widget: () => this.widget(),
        updates: () => this.updates(),
        data: () => this.data(),
        about: () => this.about(),
      };
      panel.innerHTML = (map[this.section] || map.general)();
      M.bindSettingInputs(panel);
      const binder = this['bind_' + this.section];
      if (binder) binder.call(this, panel);
    },

    /* ------------------------------------------------------------ general */
    general() {
      const s = M.state.settings;
      const langOptions = [
        { value: 'ar', label: 'العربية' },
        { value: 'en', label: 'English' },
      ];
      return `${card(M.t('set.general'), M.t('settings.sub'), `
          ${M.settingRow(M.t('set.language'), M.t('set.languageDesc'), M.select('language', s.language || 'ar', langOptions))}
          ${M.settingRow(M.t('set.theme'), M.t('set.themeDesc'), `<div class="seg" id="themeSeg">
            ${['system', 'light', 'dark'].map((x) => `<button data-theme-choice="${x}" class="${(s.theme || 'system') === x ? 'active' : ''}">${M.t('set.theme' + x.charAt(0).toUpperCase() + x.slice(1))}</button>`).join('')}
          </div>`)}
        `)}
        ${card(M.t('set.startup'), '', `
          ${M.switchRow('start_with_windows', M.t('set.startup'), M.t('set.startupDesc'), !!(M.state.app && M.state.app.startupEnabled))}
          ${M.switchRow('start_minimized', M.t('set.startMinimized'), M.t('set.startMinimizedDesc'), !!s.start_minimized)}
          ${M.switchRow('minimize_to_tray', M.t('set.minimize'), M.t('set.minimizeDesc'), !!s.minimize_to_tray)}
          <div class="notice" style="margin-top:10px">${M.icon('info', 16)}<div>${M.t('set.closeToTrayNote')}</div></div>
        `)}
        ${card(M.t('set.notifications'), '', `
          ${M.switchRow('notifications_enabled', M.t('set.notifications'), M.t('set.notificationsDesc'), !!s.notifications_enabled)}
          ${M.settingRow(M.t('set.notifyBefore'), M.t('set.notifyBeforeDesc'), `<input class="input" type="number" min="0" max="60" value="${Number(s.notify_before_minutes) || 0}" data-setting="notify_before_minutes" data-type="number" style="width:90px" />`)}
          ${M.switchRow('notification_sound', M.t('set.notifSound'), M.t('set.notifSoundDesc'), !!s.notification_sound)}
          ${M.switchRow('show_tray_notifications', M.t('set.trayNotif'), M.t('set.trayNotifDesc'), !!s.show_tray_notifications)}
          ${M.switchRow('azkar_reminders', M.t('set.azkarReminders'), M.t('set.azkarRemindersDesc'), !!s.azkar_reminders)}
          <div class="row" style="margin-top:12px"><button class="btn ghost small" id="testNotif">${M.icon('bell', 14)} ${M.t('set.testNotif')}</button></div>
        `)}`;
    },

    bind_general(panel) {
      panel.querySelectorAll('[data-theme-choice]').forEach((b) => b.addEventListener('click', async () => {
        const value = b.getAttribute('data-theme-choice');
        panel.querySelectorAll('[data-theme-choice]').forEach((x) => x.classList.toggle('active', x === b));
        await M.setSetting('theme', value, { silent: true });
        M.toast(M.t('toast.savedOne'));
      }));
      const test = M.qs('#testNotif', panel);
      if (test) test.addEventListener('click', async () => {
        try { await M.request('test_notification', {}); } catch (e) { M.toast(e.message, 'error'); }
      });
    },

    /* ----------------------------------------------------------- location */
    location() {
      const loc = M.state.location || {};
      const countries = M.state.countries || [];
      const city = M.lang() === 'ar' ? loc.city : loc.cityEn || loc.city;
      const country = M.lang() === 'ar' ? loc.country : loc.countryEn || loc.country;
      const results = this._locResults || [];
      const source = loc.source === 'auto' ? M.t('set.locSourceAuto') : M.t('set.locSourceManual');
      const accuracy = loc.source === 'auto' && loc.accuracy ? ` · ±${Math.round(Number(loc.accuracy))} ${M.t('set.locMeters')}` : '';
      return `${card(M.t('set.locAuto'), M.t('set.locAutoDesc'), `
          <div class="row wrap" style="gap:12px;align-items:center">
            <button class="btn gold" id="detectLocation" ${this._locBusy ? 'disabled' : ''}>
              ${M.icon('map-pin', 15)} ${this._locBusy ? M.t('set.locDetecting') : M.t('set.locAutoButton')}</button>
            <span class="tiny muted" id="locDetectStatus">${M.escape(source + accuracy)}</span>
          </div>
          <div class="notice" style="margin-top:12px">${M.icon('shield', 16)}<div>${M.t('set.locPrivacy')}</div></div>
        `)}
        ${card(M.t('set.locCurrent'), M.t('set.locHint'), `
          <div class="row wrap" style="gap:18px">
            <div class="row" style="gap:10px"><span class="stat-ico">${M.icon('map-pin', 18)}</span>
              <div><div class="s-label" style="font-size:14px">${M.escape(city || '—')}</div>
              <div class="s-desc">${M.escape(country || '')} · ${Number(loc.lat || 0).toFixed(3)}, ${Number(loc.lon || 0).toFixed(3)}</div>
              <div class="s-desc">${M.escape(loc.tz || '')} · ${M.escape(source)}</div></div></div>
          </div>
          <div class="divider"></div>
          <div class="setting-grid">
            <div class="field"><label>${M.t('set.locSearchCountry')}</label>
              <select class="input" id="locCountry"><option value="">${M.t('set.locSearchCountry')} — ${M.t('common.none')}</option>
                ${countries.map((c) => `<option value="${c.cc}" ${c.cc === loc.cc ? 'selected' : ''}>${M.escape(c.name)}</option>`).join('')}
              </select></div>
            <div class="field"><label>${M.t('set.locSearchCity')}</label>
              <div class="search-box">${M.icon('search', 15)}<input id="locCityInput" placeholder="${M.t('set.locSearchCity')}" autocomplete="off" /></div></div>
          </div>
          <div id="locResults" style="margin-top:10px">${results.length ? results.map((c, i) => `<button class="adhan-file" style="width:100%;text-align:start" data-city="${i}">
            <span class="grow"><span class="af-name">${M.escape(M.lang() === 'ar' ? c.ar : c.en)}</span>
            <span class="af-meta">${M.escape(M.lang() === 'ar' ? c.countryAr : c.countryEn)} · ${M.escape(c.tz)}</span></span>
            <span class="badge">${Number(c.lat).toFixed(2)}, ${Number(c.lon).toFixed(2)}</span></button>`).join('') : `<div class="tiny muted">${M.t('set.locNoResults')}</div>`}</div>
        `)}
        ${card(M.t('set.locCustom'), M.t('set.locHint'), `
          <div class="setting-grid three">
            <div class="field"><label>${M.t('set.locCityName')}</label><input class="input" id="customCity" value="${M.escape(city || '')}" /></div>
            <div class="field"><label>${M.t('set.locLat')}</label><input class="input" id="customLat" type="number" step="0.0001" value="${loc.lat !== undefined ? loc.lat : ''}" /></div>
            <div class="field"><label>${M.t('set.locLon')}</label><input class="input" id="customLon" type="number" step="0.0001" value="${loc.lon !== undefined ? loc.lon : ''}" /></div>
          </div>
          <div class="field" style="margin-top:12px"><label>${M.t('set.locTz')}</label>
            <input class="input" id="customTz" list="tzList" value="${M.escape(loc.tz || '')}" />
            <datalist id="tzList">${(M.state.timezones || []).map((z) => `<option value="${z}"></option>`).join('')}</datalist></div>
          <div class="row" style="margin-top:14px"><button class="btn gold" id="applyCustom">${M.icon('check', 15)} ${M.t('set.locApply')}</button></div>
        `)}`;
    },

    bind_location(panel) {
      const detect = M.qs('#detectLocation', panel);
      if (detect) detect.addEventListener('click', async () => {
        this._locBusy = true;
        detect.disabled = true;
        detect.innerHTML = `${M.icon('map-pin', 15)} ${M.t('set.locDetecting')}`;
        const status = M.qs('#locDetectStatus', panel);
        if (status) status.textContent = M.t('set.locDetecting');
        try {
          const res = await M.request('detect_location', {});
          if (res && res.started === false) M.toast(res.message || M.t('set.locDetecting'), 'info');
        } catch (e) {
          this._locBusy = false;
          M.toast(e.message, 'error');
          this.renderPanel();
        }
      });
      const country = M.qs('#locCountry', panel);
      const input = M.qs('#locCityInput', panel);
      const run = async () => {
        try {
          const res = await M.request('search_cities', { q: (input && input.value.trim()) || '', cc: (country && country.value) || '', limit: 40 });
          this._locResults = res;
          this.renderSectionResults(panel, res);
        } catch (e) { M.toast(e.message, 'error'); }
      };
      if (country) country.addEventListener('change', run);
      if (input) {
        input.addEventListener('input', M.debounce(run, 300));
        input.addEventListener('focus', () => { if (!this._locResults) run(); });
      }
      this.bindLocationResults(panel);
      const apply = M.qs('#applyCustom', panel);
      if (apply) apply.addEventListener('click', async () => {
        const name = M.qs('#customCity', panel).value.trim();
        const lat = Number(M.qs('#customLat', panel).value);
        const lon = Number(M.qs('#customLon', panel).value);
        const tz = M.qs('#customTz', panel).value.trim();
        if (!name || !isFinite(lat) || !isFinite(lon) || !tz) {
          M.toast(M.t('set.locInvalid'), 'error');
          return;
        }
        try {
          const res = await M.request('set_location', { city: name, cityEn: name, lat, lon, tz });
          await this.afterLocation(res);
          this._locResults = null;
          M.toast(M.t('set.locUpdated'));
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      });
    },

    renderSectionResults(panel, res) {
      const el = M.qs('#locResults', panel);
      if (!el) return;
      el.innerHTML = res.length ? res.map((c, i) => `<button class="adhan-file" style="width:100%;text-align:start" data-city="${i}">
        <span class="grow"><span class="af-name">${M.escape(M.lang() === 'ar' ? c.ar : c.en)}</span>
        <span class="af-meta">${M.escape(M.lang() === 'ar' ? c.countryAr : c.countryEn)} · ${M.escape(c.tz)}</span></span>
        <span class="badge">${Number(c.lat).toFixed(2)}, ${Number(c.lon).toFixed(2)}</span></button>`).join('') : `<div class="tiny muted">${M.t('set.locNoResults')}</div>`;
      this.bindLocationResults(panel);
    },

    bindLocationResults(panel) {
      const res = this._locResults || [];
      panel.querySelectorAll('[data-city]').forEach((b) => b.addEventListener('click', async () => {
        const c = res[Number(b.getAttribute('data-city'))];
        if (!c) return;
        try {
          const out = await M.request('set_city', { id: c.id });
          await this.afterLocation(out);
          this._locResults = null;
          M.toast(M.t('set.locUpdated'));
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      }));
    },

    async afterLocation(res) {
      M.state.location = res.location;
      M.state.settings.location = res.location;
      M.applyPrayer(res.prayer);
      try {
        const h = await M.request('hijri_today', {});
        M.state.hijri = h;
      } catch (e) { /* ignore */ }
      M.updateMini();
    },

    /* -------------------------------------------------------- calculation */
    calculation() {
      const s = M.state.settings;
      const methods = M.state.methods || [];
      const adj = s.adjustments || {};
      const methodOptions = methods.map((m) => ({ value: m.id, label: M.methodLabel(m) }));
      const highLat = M.state.highLatLabels || {};
      return `${card(M.t('set.calculation'), M.t('set.methodDesc'), `
          ${M.settingRow(M.t('set.method'), M.t('set.methodDesc'), M.select('calc_method', s.calc_method, methodOptions))}
          ${M.settingRow(M.t('set.asr'), M.t('set.asrDesc'), `<div class="seg" id="asrSeg">
            ${Object.keys(M.state.asrLabels || {}).map((k) => `<button data-asr="${k}" class="${s.asr_method === k ? 'active' : ''}">${M.escape(M.state.asrLabels[k])}</button>`).join('')}
          </div>`)}
          ${M.settingRow(M.t('set.highLat'), M.t('set.highLatDesc'), M.select('high_lat', s.high_lat, Object.keys(highLat).map((k) => ({ value: k, label: highLat[k] }))))}
          ${M.settingRow(M.t('set.timeFormat'), '', `<div class="seg" id="timeSeg">
            <button data-timefmt="12" class="${s.time_format !== '24' ? 'active' : ''}">${M.t('set.format12')}</button>
            <button data-timefmt="24" class="${s.time_format === '24' ? 'active' : ''}">${M.t('set.format24')}</button>
          </div>`)}
        `)}
        ${card(M.t('set.customAngles'), M.t('set.customAnglesDesc'), `
          <div class="setting-grid three">
            <div class="field"><label>${M.t('set.fajrAngle')}</label><input class="input" type="number" step="0.1" min="0" max="30" placeholder="18" value="${s.fajr_angle !== null && s.fajr_angle !== undefined ? s.fajr_angle : ''}" data-setting="fajr_angle" data-type="number-or-null" /></div>
            <div class="field"><label>${M.t('set.ishaAngle')}</label><input class="input" type="number" step="0.1" min="0" max="30" placeholder="17" value="${s.isha_angle !== null && s.isha_angle !== undefined ? s.isha_angle : ''}" data-setting="isha_angle" data-type="number-or-null" /></div>
            <div class="field"><label>${M.t('set.ishaInterval')}</label><input class="input" type="number" step="1" min="0" max="180" placeholder="90" value="${s.isha_interval !== null && s.isha_interval !== undefined ? s.isha_interval : ''}" data-setting="isha_interval" data-type="number-or-null" /></div>
          </div>
          <div class="notice" style="margin-top:12px">${M.icon('info', 16)}<div>${M.t('set.customAnglesDesc')}</div></div>
        `)}
        ${card(M.t('set.adjustments'), M.t('set.adjustmentsDesc'), `
          <div class="adj-grid">
            ${['fajr', 'sunrise', 'dhuhr', 'asr', 'maghrib', 'isha'].map((k) => `<div class="adj-item">
              <label>${M.escape(M.prayerName(k))}</label>
              <button class="status-btn" data-adj-step="${k}" data-step="-1">−</button>
              <input type="number" min="-60" max="60" value="${Number(adj[k]) || 0}" data-adjust="${k}" />
              <button class="status-btn" data-adj-step="${k}" data-step="1">+</button>
            </div>`).join('')}
          </div>
        `)}`;
    },

    bind_calculation(panel) {
      panel.querySelectorAll('[data-asr]').forEach((b) => b.addEventListener('click', async () => {
        const value = b.getAttribute('data-asr');
        panel.querySelectorAll('[data-asr]').forEach((x) => x.classList.toggle('active', x === b));
        await M.setSetting('asr_method', value, { silent: true });
        M.toast(M.t('toast.savedOne'));
      }));
      panel.querySelectorAll('[data-timefmt]').forEach((b) => b.addEventListener('click', async () => {
        const value = b.getAttribute('data-timefmt');
        panel.querySelectorAll('[data-timefmt]').forEach((x) => x.classList.toggle('active', x === b));
        await M.setSetting('time_format', value, { silent: true });
        M.toast(M.t('toast.savedOne'));
      }));
      const saveAdj = async (key, value) => {
        const adj = Object.assign({}, M.state.settings.adjustments || {});
        adj[key] = value;
        await M.setSetting('adjustments', adj, { silent: true });
        M.toast(M.t('toast.savedOne'));
      };
      panel.querySelectorAll('[data-adjust]').forEach((input) => {
        input.addEventListener('change', () => {
          const v = Math.max(-60, Math.min(60, Number(input.value) || 0));
          input.value = v;
          saveAdj(input.getAttribute('data-adjust'), v);
        });
      });
      panel.querySelectorAll('[data-adj-step]').forEach((b) => b.addEventListener('click', () => {
        const key = b.getAttribute('data-adj-step');
        const input = panel.querySelector(`[data-adjust="${key}"]`);
        if (!input) return;
        const v = Math.max(-60, Math.min(60, (Number(input.value) || 0) + Number(b.getAttribute('data-step'))));
        input.value = v;
        saveAdj(key, v);
      }));
    },

    /* ------------------------------------------------------------- adhan */
    adhan() {
      const s = M.state.settings;
      const files = (M.state.adhan && M.state.adhan.files) || [];
      const amap = s.adhan_map || {};
      const aprayers = s.adhan_prayers || {};
      const vols = s.adhan_volume_by_prayer || {};
      const rows = ['fajr', 'dhuhr', 'asr', 'maghrib', 'isha'].map((p) => `<div class="adhan-file" style="flex-wrap:wrap;gap:10px">
          <div style="min-width:84px"><div class="af-name">${M.escape(M.prayerName(p))}</div></div>
          <label class="switch"><input type="checkbox" data-adhan-prayer="${p}" ${aprayers[p] !== false ? 'checked' : ''}/><span></span></label>
          <select class="input" style="width:190px" data-adhan-file="${p}">
            <option value="default" ${(!amap[p] || amap[p] === 'default') ? 'selected' : ''}>${M.t('set.adhanDefault')}</option>
            <option value="none" ${amap[p] === 'none' ? 'selected' : ''}>${M.t('set.adhanNone')}</option>
            ${files.map((f) => `<option value="${f.id}" ${String(amap[p]) === String(f.id) ? 'selected' : ''}>${M.escape(f.name)}</option>`).join('')}
          </select>
          <div class="row" style="gap:6px"><input type="number" min="0" max="100" value="${Number(vols[p] !== undefined ? vols[p] : (s.adhan_volume || 80))}" data-adhan-volume="${p}" style="width:64px;height:34px;text-align:center;border-radius:8px;border:1px solid var(--border);background:var(--input)" /><span class="tiny muted">%</span></div>
        </div>`).join('');

      const lib = files.map((f) => `<div class="adhan-file">
          <div class="grow"><div class="af-name">${M.escape(f.name)} ${f.builtin ? M.badge(M.t('set.builtin')) : ''} ${f.isDefault ? M.badge(M.t('set.adhanDefault'), 'gold') : ''}</div>
          <div class="af-meta">${M.escape(f.filename)} · ${M.formatBytes(f.size)} ${f.exists ? '' : '· ⚠︎'}</div></div>
          <div class="af-actions">
            <button class="tool-btn" data-preview="${f.id}" title="${M.t('set.preview')}">${M.icon('play', 14)}</button>
            <button class="tool-btn" data-stop title="${M.t('set.stopPreview')}">${M.icon('square', 14)}</button>
            <button class="tool-btn" data-rename="${f.id}" title="${M.t('common.rename')}">${M.icon('pencil', 14)}</button>
            ${f.builtin ? '' : `<button class="tool-btn" data-delete="${f.id}" title="${M.t('common.delete')}">${M.icon('trash', 14)}</button>`}
          </div></div>`).join('');

      const devices = M.state.audioDevices || [];
      const selectedDev = s.audio_output_device || 'default';
      const activeDev = (devices.find((d) => d.isActive) || {}).name || '';
      const devOptions = `<option value="default" ${selectedDev === 'default' ? 'selected' : ''}>${M.t('set.audioOutputDefault')}</option>` +
        devices.map((d) => `<option value="${M.escape(d.id)}" ${selectedDev === d.id ? 'selected' : ''}>${M.escape(d.name)}${d.isDefault ? ' — ' + M.t('set.adhanDefault') : ''}</option>`).join('');
      const activeNote = activeDev ? ` · ${M.t('set.audioOutputActive')}: ${activeDev}` : '';

      return `${card(M.t('set.adhan'), M.t('set.adhanEnabledDesc'), `
          ${M.switchRow('adhan_enabled', M.t('set.adhanEnabled'), M.t('set.adhanEnabledDesc'), !!s.adhan_enabled)}
          ${M.settingRow(M.t('set.audioOutput'), M.t('set.audioOutputDesc') + activeNote, `<div class="row" style="gap:6px;flex-wrap:wrap;justify-content:flex-end">
            <select class="input" style="width:320px;max-width:46vw" data-setting="audio_output_device">${devOptions}</select>
            <button class="btn ghost small" id="refreshAudioDevices" title="${M.t('set.audioOutputRefresh')}">${M.icon('rotate', 14)}</button>
          </div>`)}
          <div class="setting-row"><div><div class="s-label">${M.t('set.adhanVolume')}</div>
            <div class="s-desc">${M.t('set.adhanVolumeDesc')}</div></div>
            <div class="s-control"><div class="range-row" style="width:220px">
              <input class="range" type="range" min="0" max="100" step="5" value="${Number(s.adhan_volume) || 0}" data-range-for="adhan_volume" data-setting="adhan_volume" />
              <span class="range-val">${Number(s.adhan_volume) || 0}%</span></div></div></div>
          <div class="divider"></div>
          <div class="row between" style="margin-bottom:8px"><div class="s-label">${M.t('set.perPrayer')}</div><span class="tiny muted">${M.t('set.perPrayerDesc')}</span></div>
          ${rows}
          <div class="row" style="margin-top:12px;gap:8px;flex-wrap:wrap">
            <button class="btn ghost small" id="testAdhan">${M.icon('play', 14)} ${M.t('set.testAdhan')}</button>
            <button class="btn ghost small" id="stopAdhanTest">${M.icon('square', 14)} ${M.t('set.stopPreview')}</button>
            <span class="tiny muted">${M.t('set.adhanVolumeDesc')}</span>
          </div>
        `)}
        ${card(M.t('set.library'), M.t('set.libraryDesc'), `
          <div class="row" style="margin-bottom:10px"><button class="btn gold small" id="importAdhan">${M.icon('upload', 14)} ${M.t('set.import')}</button></div>
          ${lib || M.empty(M.t('common.none'), 'music')}
        `)}
        ${card(M.t('set.logs'), M.t('set.logsDesc'), `<div id="adhanLogs">${M.empty(M.t('common.loading'), 'clock')}</div>`)}`;
    },

    bind_adhan(panel) {
      const savePrayers = async () => {
        const map = {};
        panel.querySelectorAll('[data-adhan-prayer]').forEach((el) => { map[el.getAttribute('data-adhan-prayer')] = el.checked; });
        await M.setSetting('adhan_prayers', map, { silent: true });
      };
      panel.querySelectorAll('[data-adhan-prayer]').forEach((el) => el.addEventListener('change', savePrayers));
      panel.querySelectorAll('[data-adhan-file]').forEach((el) => el.addEventListener('change', async () => {
        try {
          const prayer = el.getAttribute('data-adhan-file');
          const res = await M.request('adhan_assign', { prayer, value: el.value });
          M.state.settings.adhan_map = res.adhan_map;
          M.toast(M.t('toast.savedOne'));
        } catch (e) { M.toast(e.message, 'error'); }
      }));
      panel.querySelectorAll('[data-adhan-volume]').forEach((el) => el.addEventListener('change', async () => {
        const prayer = el.getAttribute('data-adhan-volume');
        const value = Math.max(0, Math.min(100, Number(el.value) || 0));
        el.value = value;
        const map = Object.assign({}, M.state.settings.adhan_volume_by_prayer || {});
        map[prayer] = value;
        await M.setSetting('adhan_volume_by_prayer', map, { silent: true });
        M.toast(M.t('toast.savedOne'));
      }));

      const importBtn = M.qs('#importAdhan', panel);
      if (importBtn) importBtn.addEventListener('click', async () => {
        try {
          const res = await M.request('adhan_import', {});
          if (res.cancelled) return;
          M.state.adhan.files = res.files;
          M.toast(M.t('toast.import'));
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      });

      panel.querySelectorAll('[data-preview]').forEach((b) => b.addEventListener('click', async () => {
        try {
          await M.request('adhan_preview', { id: Number(b.getAttribute('data-preview')) });
          M.toast(M.t('toast.preview'));
        } catch (e) { M.toast(e.message, 'error'); }
      }));
      const stop = M.qs('[data-stop]', panel);
      if (stop) stop.addEventListener('click', async () => {
        try { await M.request('adhan_stop', {}); M.toast(M.t('toast.adhanStopped')); } catch (e) { /* ignore */ }
      });
      panel.querySelectorAll('[data-rename]').forEach((b) => b.addEventListener('click', async () => {
        const id = Number(b.getAttribute('data-rename'));
        const file = (M.state.adhan.files || []).find((f) => f.id === id);
        const name = await M.prompt({ title: M.t('common.rename'), label: M.t('set.renamePrompt'), value: file ? file.name : '' });
        if (!name) return;
        try {
          const res = await M.request('adhan_rename', { id, name });
          M.state.adhan.files = res.files;
          M.toast(M.t('toast.savedOne'));
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      }));
      panel.querySelectorAll('[data-delete]').forEach((b) => b.addEventListener('click', async () => {
        const id = Number(b.getAttribute('data-delete'));
        const ok = await M.confirm({ title: M.t('common.delete'), body: M.t('set.deleteConfirm'), confirmLabel: M.t('common.delete'), danger: true });
        if (!ok) return;
        try {
          const res = await M.request('adhan_delete', { id });
          M.state.adhan.files = res.files;
          M.toast(M.t('toast.savedOne'));
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      }));

      const test = M.qs('#testAdhan', panel);
      if (test) test.addEventListener('click', async () => {
        try {
          const res = await M.request('adhan_test', { prayer: 'fajr' });
          M.toast(res.started ? M.t('toast.adhanTest') : M.t('toast.noAudio'), res.started ? '' : 'error');
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const refreshDev = M.qs('#refreshAudioDevices', panel);
      if (refreshDev) refreshDev.addEventListener('click', async () => {
        try {
          const res = await M.request('audio_devices', {});
          M.state.audioDevices = res.devices || [];
          M.toast(M.t('toast.savedOne'));
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const devSelect = panel.querySelector('[data-setting="audio_output_device"]');
      if (devSelect) devSelect.addEventListener('change', () => {
        // Re-render after M.setSetting has persisted the choice and the audio
        // service has re-routed, so the "active output" label stays in sync.
        setTimeout(() => { if (this.section === 'adhan') this.renderPanel(); }, 350);
      });
      // Refresh the device list whenever the Adhan page opens so newly
      // connected headphones/speakers show up without restarting Mihrab.
      M.request('audio_devices', {}).then((res) => {
        const fresh = res.devices || [];
        const sig = (list) => JSON.stringify(list.map((d) => [d.id, d.name, !!d.isDefault]));
        const before = sig(M.state.audioDevices || []);
        M.state.audioDevices = fresh;
        if (fresh.length && sig(fresh) !== before && this.section === 'adhan') this.renderPanel();
      }).catch(() => {});
      const stopTest = M.qs('#stopAdhanTest', panel);
      if (stopTest) stopTest.addEventListener('click', async () => {
        try { await M.request('adhan_stop', {}); M.toast(M.t('toast.adhanStopped')); } catch (e) { /* ignore */ }
      });

      const logsEl = M.qs('#adhanLogs', panel);
      if (logsEl) {
        M.request('adhan_logs', { limit: 14 }).then((logs) => {
          this.adhanLogs = logs;
          if (logsEl.isConnected) logsEl.innerHTML = logs.length ? logs.map((l) => M.logRow(l)).join('') : M.empty(M.t('set.noLogs'), 'clock');
        }).catch(() => {});
      }
    },

    /* ------------------------------------------------------------ widget */
    widget() {
      const s = M.state.settings;
      const st = M.state.widget || {};
      const shown = !!st.shown;
      const showEvent = s.floating_show_event !== false;
      const lang = M.lang();
      const events = M.state.events || [];
      const eventOptions = [{ value: 'auto', label: M.t('set.widgetEventAuto') }]
        .concat(events.map((e) => ({ value: e.key, label: lang === 'ar' ? (e.ar || e.en) : (e.en || e.ar) })));
      return `${card(M.t('set.widget'), M.t('set.widgetDesc'), `
          ${M.switchRow('floating_widget', M.t('set.widgetShow'), M.t('set.widgetShowDesc'), !!s.floating_widget)}
          ${M.switchRow('floating_always_on_top', M.t('set.widgetTop'), M.t('set.widgetTopDesc'), s.floating_always_on_top !== false)}
          <div class="row" style="margin-top:12px;gap:8px;flex-wrap:wrap">
            <button class="btn gold small" id="widgetShow" ${shown ? 'disabled' : ''}>${M.icon('monitor', 14)} ${M.t('set.widgetShowNow')}</button>
            <button class="btn ghost small" id="widgetHide" ${shown ? '' : 'disabled'}>${M.icon('eye-off', 14)} ${M.t('set.widgetHideNow')}</button>
          </div>
          <div class="notice" style="margin-top:12px">${M.icon('info', 16)}<div>${M.t('set.widgetHint')}</div></div>
        `)}
        ${card(M.t('set.widgetContent'), M.t('set.widgetContentDesc'), `
          ${M.switchRow('floating_show_prayer', M.t('set.widgetPrayer'), M.t('set.widgetPrayerDesc'), s.floating_show_prayer !== false)}
          ${M.switchRow('floating_show_hijri', M.t('set.widgetHijri'), M.t('set.widgetHijriDesc'), s.floating_show_hijri !== false)}
          ${M.switchRow('floating_show_event', M.t('set.widgetEvent'), M.t('set.widgetEventDesc'), showEvent)}
          <div id="widgetEventWrap" style="${showEvent ? '' : 'opacity:.5;pointer-events:none'}">
            ${M.settingRow(M.t('set.widgetEventPick'), showEvent ? M.t('set.widgetEventPickDesc') : M.t('set.widgetEventOffHint'), M.select('floating_event', s.floating_event || 'auto', eventOptions, 'wide-select'))}
          </div>
        `)}`;
    },

    bind_widget(panel) {
      const show = M.qs('#widgetShow', panel);
      if (show) show.addEventListener('click', async () => {
        try {
          const st = await M.request('widget_toggle', { show: true });
          M.state.widget = st;
          M.state.settings.floating_widget = true;
          M.toast(M.t('set.widgetShown'));
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const hide = M.qs('#widgetHide', panel);
      if (hide) hide.addEventListener('click', async () => {
        try {
          const st = await M.request('widget_toggle', { show: false });
          M.state.widget = st;
          M.state.settings.floating_widget = false;
          M.toast(M.t('set.widgetHidden'));
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const evSwitch = panel.querySelector('[data-setting="floating_show_event"]');
      const evWrap = M.qs('#widgetEventWrap', panel);
      if (evSwitch && evWrap) evSwitch.addEventListener('change', () => {
        const on = evSwitch.checked;
        evWrap.style.opacity = on ? '' : '.5';
        evWrap.style.pointerEvents = on ? '' : 'none';
      });
    },

    /* ----------------------------------------------------------- updates */
    updates() {
      const u = M.state.update || {};
      const pct = Math.max(0, Math.min(100, Number(M.state.updateProgress) || 0));
      const ready = !!u.ready;
      const available = !!u.available;
      const newer = !!u.newer;
      const configured = u.configured !== false;
      const notes = u.notes ? `<div class="upd-notes" dir="auto">${M.escape(u.notes)}</div>` : `<div class="tiny muted">${M.t('set.updateNoNotes')}</div>`;
      const verified = u.verified === 'signature' ? M.t('set.updateVerifiedSig')
        : (u.verified === 'digest' || u.verified === 'checksum') ? M.t('set.updateVerifiedHash') : '';
      return `${card(M.t('set.updates'), M.t('set.updateIntro'), `
          <div class="db-grid">
            <div class="db-item"><b dir="ltr">${M.escape(u.current || (M.state.app && M.state.app.version) || '')}</b><span>${M.t('set.updateCurrent')}</span></div>
            <div class="db-item"><b dir="ltr">${M.escape(u.available || '—')}</b><span>${M.t('set.updateLatest')}</span></div>
            <div class="db-item"><b dir="ltr">${M.escape(u.lastCheck ? String(u.lastCheck).replace('T', ' ').slice(0, 16) : '—')}</b><span>${M.t('set.updateLastCheck')}</span></div>
          </div>
          <div class="row wrap" style="margin-top:12px;gap:8px">
            <button class="btn ghost small" id="updCheck" ${u.checking || u.downloading ? 'disabled' : ''}>${M.icon('rotate', 14)} ${u.checking ? M.t('set.updateChecking') : M.t('set.updateCheck')}</button>
            ${available ? `<button class="btn ghost small" id="updPage">${M.icon('external-link', 14)} ${M.t('set.updatePage')}</button>` : ''}
          </div>
          ${M.switchRow('update_check_auto', M.t('set.updateAuto'), M.t('set.updateAutoDesc'), u.autoCheck !== false)}
          <div class="notice" style="margin-top:12px">${M.icon('shield', 16)}<div>${M.t('set.updateInstalledNote')}</div></div>
        `)}
        ${!configured ? `<div class="card settings-section"><div class="notice">${M.icon('info', 16)}<div>${M.t('set.updateNotConfigured')}</div></div></div>` : ''}
        ${configured && available ? `<div class="card settings-section">
          <div class="row between" style="align-items:flex-start;gap:10px">
            <div><h3 style="margin:0">${newer ? M.t('set.updateAvailable') : M.t('set.updateUpToDate')}</h3>
              <div class="tiny muted" style="margin-top:4px">${M.escape(u.assetName || '')} ${u.assetSize ? '· ' + M.formatBytes(u.assetSize) : ''} ${verified ? '· ' + M.escape(verified) : ''}</div></div>
            <span class="badge ${newer ? 'gold' : 'green'}">${M.escape(u.available || '')}</span>
          </div>
          ${newer ? `<div class="divider"></div><div class="tiny muted" style="margin-bottom:6px">${M.t('set.updateNotes')}</div>${notes}` : ''}
          ${newer ? `<div class="row wrap" style="margin-top:14px;gap:8px">
            ${ready
              ? `<button class="btn gold small" id="updInstall">${M.icon('download', 14)} ${M.t('set.updateInstall')}</button>`
              : `<button class="btn gold small" id="updDownload" ${u.downloading ? 'disabled' : ''}>${M.icon('download', 14)} ${u.downloading ? M.t('set.updateDownloading') : M.t('set.updateDownload')}</button>`}
            ${ready ? '' : `<button class="btn ghost small" id="updPostpone">${M.t('set.updatePostpone')}</button>`}
          </div>` : ''}
          ${u.downloading || (ready && pct > 0) ? `<div style="margin-top:12px">
            <div class="progress-line gold" id="updBar"><i style="width:${pct}%"></i></div>
            <div class="row between" style="margin-top:4px"><span class="tiny muted" id="updPercent" dir="ltr">${pct}%</span>${ready ? `<span class="tiny" style="color:var(--gold-text)">${M.t('set.updateReady')}</span>` : ''}</div>
          </div>` : ''}
        </div>` : ''}
        ${u.error ? `<div class="card settings-section"><div class="notice" style="border-color:var(--danger,#a44)">${M.icon('alert', 16)}<div>${M.escape(u.error)}</div></div></div>` : ''}
        ${u.postponed && u.postponed === u.available ? `<div class="card settings-section"><div class="notice">${M.icon('info', 16)}<div>${M.t('set.updatePostponed')}</div></div></div>` : ''}`;
    },

    bind_updates(panel) {
      const setState = (snap) => {
        if (snap && typeof snap === 'object' && snap.current !== undefined) {
          M.state.update = snap;
          M.renderUpdateChip();
        }
      };
      const check = M.qs('#updCheck', panel);
      if (check) check.addEventListener('click', async () => {
        try {
          const snap = await M.request('update_check', {});
          setState(snap);
          M.toast(M.t('set.updateChecking'), 'info');
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const download = M.qs('#updDownload', panel);
      if (download) download.addEventListener('click', async () => {
        try {
          const snap = await M.request('update_download', {});
          setState(snap);
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const install = M.qs('#updInstall', panel);
      if (install) install.addEventListener('click', async () => {
        const ok = await M.confirm({
          title: M.t('set.updateInstall'),
          body: M.t('set.updateInstallConfirm'),
          confirmLabel: M.t('set.updateInstall'),
          danger: true,
        });
        if (!ok) return;
        try {
          const res = await M.request('update_install', {});
          if (res && res.ok === false) M.toast(res.error || M.t('common.error'), 'error');
          else M.toast(M.t('set.updateInstalling'), 'info');
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const postpone = M.qs('#updPostpone', panel);
      if (postpone) postpone.addEventListener('click', async () => {
        try {
          const snap = await M.request('update_postpone', {});
          setState(snap);
          M.toast(M.t('set.updatePostponed'));
          this.renderPanel();
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const page = M.qs('#updPage', panel);
      if (page) page.addEventListener('click', async () => {
        try { await M.request('update_open', {}); } catch (e) { M.toast(e.message, 'error'); }
      });
    },

    /* -------------------------------------------------------------- data */
    data() {
      return `${card(M.t('set.backup'), M.t('set.backupDesc'), `
          <div class="row wrap" style="gap:8px">
            <button class="btn gold small" id="exportBackup">${M.icon('download', 14)} ${M.t('set.export')}</button>
            <button class="btn ghost small" id="restoreBackup">${M.icon('upload', 14)} ${M.t('set.restore')}</button>
            <button class="btn ghost small" id="openFolder">${M.icon('external-link', 14)} ${M.t('set.openFolder')}</button>
          </div>
          <div class="notice" style="margin-top:12px">${M.icon('shield', 16)}<div>${M.t('set.restoreDesc')}</div></div>
        `)}
        ${card(M.t('set.dbInfo'), '', `<div id="dbInfoBox">${M.empty(M.t('common.loading'), 'database')}</div>`)}
        ${card(M.t('set.reset'), M.t('set.resetDesc'), `
          <button class="btn danger" id="resetAll">${M.icon('trash', 14)} ${M.t('set.reset')}</button>
        `)}`;
    },

    bind_data(panel) {
      const exportBtn = M.qs('#exportBackup', panel);
      if (exportBtn) exportBtn.addEventListener('click', async () => {
        try {
          const res = await M.request('backup_export', {});
          if (res.cancelled) return;
          M.toast(M.t('toast.backup') + ' — ' + M.formatBytes(res.size));
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const restore = M.qs('#restoreBackup', panel);
      if (restore) restore.addEventListener('click', async () => {
        try {
          const picked = await M.request('backup_pick', {});
          if (picked.cancelled) return;
          const mf = picked.manifest || {};
          const ok = await M.confirm({
            title: M.t('set.restore'),
            body: `${M.t('set.restoreDesc')}<br><br><span class="tiny muted">${M.escape(mf.createdAt || '')} · ${M.escape(mf.version || '')} · ${mf.audioFiles || 0} audio</span>`,
            confirmLabel: M.t('set.restore'),
            danger: true,
          });
          if (!ok) return;
          await M.request('backup_restore', { path: picked.path });
          M.toast(M.t('toast.restore'));
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const open = M.qs('#openFolder', panel);
      if (open) open.addEventListener('click', async () => { try { await M.request('open_data_folder', {}); } catch (e) { /* ignore */ } });

      const reset = M.qs('#resetAll', panel);
      if (reset) reset.addEventListener('click', async () => {
        const ok = await M.confirm({ title: M.t('set.resetTitle'), body: M.t('set.resetBody'), confirmLabel: M.t('common.confirm'), danger: true });
        if (!ok) return;
        const word = await M.prompt({ title: M.t('set.resetTitle'), desc: M.t('set.resetFinal'), label: M.t('common.confirm'), placeholder: M.t('set.resetWord') });
        if (word === null) return;
        if (word.trim() !== M.t('set.resetWord')) {
          M.toast(M.t('set.resetFinal'), 'error');
          return;
        }
        try {
          await M.request('reset_data', {});
          M.toast(M.t('toast.reset'));
        } catch (e) { M.toast(e.message, 'error'); }
      });

      const box = M.qs('#dbInfoBox', panel);
      if (box) {
        M.request('db_info', {}).then((info) => {
          this.dbInfo = info;
          if (!box.isConnected) return;
          const tables = info.tables || {};
          box.innerHTML = `<div class="db-grid">
            <div class="db-item"><b>${M.formatBytes(info.size)}</b><span>${M.t('set.dbSize')}</span></div>
            <div class="db-item"><b>${info.schemaVersion || 1}</b><span>${M.t('set.dbSchema')}</span></div>
            <div class="db-item"><b>${(info.audioFiles || 0)}</b><span>${M.t('set.adhan')}</span></div>
          </div>
          <div class="divider"></div>
          ${Object.keys(tables).map((k) => `<div class="kv"><span class="k">${M.escape(k)}</span><span class="v">${tables[k]}</span></div>`).join('')}
          <div class="kv"><span class="k">${M.t('set.aboutPath')}</span><span class="v tiny" style="direction:ltr">${M.escape(info.dataPath || '')}</span></div>`;
        }).catch((e) => { if (box.isConnected) box.innerHTML = M.empty(e.message, 'alert'); });
      }
    },

    /* ------------------------------------------------------------- about */
    about() {
      const app = M.state.app || {};
      return `<div class="card settings-section" style="text-align:center">
          <img src="../../assets/logo.png" alt="Mihrab" style="width:128px;height:128px;border-radius:26px;box-shadow:var(--shadow)" />
          <div style="font-size:24px;font-weight:600;margin-top:12px">${M.t('app.name')}</div>
          <div class="tiny muted" style="letter-spacing:2px">MIHRAB</div>
          <div class="s-desc" style="margin-top:6px">${M.t('app.tagline')}</div>
          <div class="chip-row" style="justify-content:center;margin-top:14px">
            <span class="chip active">${M.t('set.aboutVersion')} ${M.escape(app.version || '')}</span>
            <span class="chip">${M.platformLabel ? M.platformLabel(app.platform) : 'Windows'}</span>
          </div>
        </div>
        ${card(M.t('set.privacyTitle'), '', `<div class="notice" style="border:0;background:transparent;padding:0">${M.icon('shield', 18)}<div>${M.t('set.privacyBody')}</div></div>`)}
        ${card(M.t('set.sources'), '', `<div style="display:flex;flex-direction:column;gap:9px;font-size:12px;color:var(--text-soft)">
            <div>${M.icon('sparkles', 14)} ${M.t('set.sourceAzkar')}</div>
            <div>${M.icon('globe', 14)} ${M.t('set.sourceGeo')}</div>
            <div>${M.icon('moon-star', 14)} ${M.t('set.sourceHijri')}</div>
            <div>${M.icon('compass', 14)} ${M.t('set.sourceCalc')}</div>
          </div>`)}
        <div class="tiny muted" style="text-align:center;margin-top:8px">${M.t('set.credits')}</div>`;
    },

    /* ------------------------------------------------------------- events */
    onEvent(name, data) {
      if (name === 'location_result') {
        this._locBusy = false;
        if (data && data.ok) {
          M.state.location = data.location;
          M.state.settings.location = data.location;
          M.applyPrayer(data.prayer);
          if (this.section === 'location') {
            this.renderPanel();
            const status = M.qs('#locDetectStatus');
            if (status) status.textContent = (data.message || M.t('set.locAutoOk')) +
              (data.distanceKm ? ` · ${data.distanceKm} km` : '');
          }
          M.toast(M.t('set.locAutoOk'));
        } else {
          M.toast((data && data.error) || M.t('set.locAutoFail'), 'error');
          if (this.section === 'location') this.renderPanel();
        }
        return;
      }
      if (name === 'update_state') {
        M.state.update = data || {};
        if (this.section === 'updates') this.renderPanel();
        return;
      }
      if (name === 'update_progress') {
        const pct = Math.max(0, Math.min(100, Number(data && data.percent) || 0));
        M.state.updateProgress = pct;
        const bar = M.qs('#updBar i');
        if (bar) bar.style.width = pct + '%';
        const out = M.qs('#updPercent');
        if (out) out.textContent = pct + '%' + (data && data.detail ? ' · ' + data.detail : '');
        return;
      }
      if (name === 'setting_changed' && data) {
        const key = data.key;
        if (this.section === 'widget' && (key === 'floating_widget' || key === 'floating_always_on_top')) {
          this.renderPanel();
        }
      }
      if (name === 'audio_device' && data) {
        (M.state.audioDevices || []).forEach((d) => { d.isActive = d.id === data.id; });
      }
    },
  };

  function card(title, desc, body) {
    return `<div class="card settings-section"><h3>${M.escape(title)}</h3>
      ${desc ? `<div class="desc">${M.escape(desc)}</div>` : ''}${body}</div>`;
  }

  M.pages.settings = page;
})();
