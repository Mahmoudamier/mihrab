/* Prayer times: day and month views */
(function () {
  const M = (window.Mihrab = window.Mihrab || {});
  M.pages = M.pages || {};

  const page = {
    mode: 'day',
    dateISO: null,
    year: null,
    month: null,
    _token: 0,
    _data: null,

    render(root) {
      if (!this.dateISO) this.dateISO = M.todayISO();
      const now = M.locationNow();
      if (!this.year) {
        this.year = M.utcParts(now).y;
        this.month = M.utcParts(now).mo + 1;
      }
      root.innerHTML = this.shell() + `<div id="prayerBody">${M.empty(M.t('common.loading'), 'clock')}</div>`;
      this.bindShell(root);
      if (this.mode === 'day') this.loadDay(root);
      else this.loadMonth(root);
    },

    shell() {
      return `<div class="page-toolbar">
        <div class="seg">
          <button data-mode="day" class="${this.mode === 'day' ? 'active' : ''}">${M.t('prayer.day')}</button>
          <button data-mode="month" class="${this.mode === 'month' ? 'active' : ''}">${M.t('prayer.month')}</button>
        </div>
        <div class="grow"></div>
        <button class="btn ghost small" data-go-settings>${M.icon('settings', 14)} ${M.t('prayer.openSettings')}</button>
      </div>`;
    },

    bindShell(root) {
      root.querySelectorAll('[data-mode]').forEach((b) => {
        b.addEventListener('click', () => {
          this.mode = b.getAttribute('data-mode');
          M.refreshPage();
        });
      });
      const s = root.querySelector('[data-go-settings]');
      if (s) s.addEventListener('click', () => M.navigate('settings', { section: 'calculation' }));
    },

    async loadDay(root) {
      const token = ++this._token;
      let data;
      try {
        if (this.dateISO === M.todayISO() && M.state.prayer && M.state.prayer.schedule) {
          data = M.state.prayer.schedule;
        } else {
          data = await M.request('prayer_times', { date: this.dateISO });
        }
      } catch (e) {
        if (token === this._token) M.qs('#prayerBody', root).innerHTML = M.empty(e.message, 'alert');
        return;
      }
      if (token !== this._token) return;
      this._data = data;
      const body = M.qs('#prayerBody', root);
      if (!body) return;
      const isToday = this.dateISO === M.todayISO();
      const nextKey = isToday && data.next ? data.next.key : null;
      const entries = data.entries || [];
      const cards = entries.map((e) => {
        const isNext = nextKey === e.key;
        return `<div class="time-tile${isNext ? ' next' : ''}">
          <div class="t-name">${M.prayerIcon(e.key)}${M.escape(M.prayerName(e.key))}</div>
          <div class="t-val">${M.clock(e.at)}</div>
          <div class="tiny muted">${isNext && data.next ? `<span>${M.t('prayer.nextAt')} · </span><span id="prayerNextCount">${M.humanSpan(Math.max(0, (Date.parse(e.at) - Date.now()) / 1000))}</span>` : e.key === 'sunrise' ? M.t('prayer.sunriseNote') : ''}</div>
        </div>`;
      }).join('');

      const adj = M.state.settings.adjustments || {};
      const adjChips = Object.keys(M.PRAYER_AR)
        .filter((k) => Number(adj[k]))
        .map((k) => `<span class="chip">${M.escape(M.prayerName(k))} ${adj[k] > 0 ? '+' : ''}${adj[k]}</span>`)
        .join('');

      body.innerHTML = `
        <div class="card" style="padding:18px 20px;margin-bottom:14px">
          <div class="row wrap" style="gap:10px">
            <button class="icon-btn" id="prevDay" title="${M.t('prayer.prevDay')}">${M.icon('chevron-right', 17)}</button>
            <div class="grow" style="text-align:center">
              <div style="font-size:17px;font-weight:600">${M.escape(M.dayLabel(M.dateFromISO(this.dateISO)))}</div>
              <div class="tiny muted">${M.escape(data.methodName || '')} · ${M.escape(data.tz || '')}</div>
            </div>
            <button class="icon-btn" id="nextDay" title="${M.t('prayer.nextDay')}">${M.icon('chevron-left', 17)}</button>
            <button class="btn ghost small" id="todayBtn">${M.t('common.today')}</button>
          </div>
        </div>
        <div class="times-hero">${cards}</div>
        ${(data.warnings && data.warnings.length) ? `<div class="notice warn" style="margin-top:14px">${M.icon('alert', 16)}<div><b>${M.t('prayer.warnings')}:</b> ${data.warnings.map(M.escape).join('، ')}</div></div>` : ''}
        <div class="grid cols-2" style="margin-top:16px">
          <div class="card">
            <h2 class="section-title" style="font-size:14px;margin-bottom:10px">${M.t('prayer.method')}</h2>
            <div class="kv"><span class="k">${M.t('prayer.method')}</span><span class="v">${M.escape(data.methodName || '')}</span></div>
            <div class="kv"><span class="k">${M.t('prayer.tz')}</span><span class="v">${M.escape(data.tz || '')}</span></div>
            <div class="kv"><span class="k">${M.t('set.asr')}</span><span class="v">${M.escape((M.state.asrLabels && M.state.asrLabels[M.state.settings.asr_method]) || M.state.settings.asr_method || '')}</span></div>
            <div class="kv"><span class="k">${M.t('set.highLat')}</span><span class="v">${M.escape((M.state.highLatLabels && M.state.highLatLabels[M.state.settings.high_lat]) || M.state.settings.high_lat || '')}</span></div>
            <div class="kv"><span class="k">${M.t('dash.locMethod')}</span><span class="v">${M.escape(cityName())}</span></div>
          </div>
          <div class="card">
            <div class="row between" style="margin-bottom:8px">
              <h2 class="section-title" style="font-size:14px">${M.t('prayer.adjust')}</h2>
              <span class="tiny muted">${M.t('prayer.adjustHint')}</span>
            </div>
            <div class="chip-row">${adjChips || `<span class="tiny muted">${M.t('common.none')}</span>`}</div>
            <div class="notice" style="margin-top:12px">${M.icon('info', 16)}<div>${M.t('prayer.sunriseNote')}</div></div>
          </div>
        </div>`;
      const prev = M.qs('#prevDay', body);
      const next = M.qs('#nextDay', body);
      const today = M.qs('#todayBtn', body);
      if (prev) prev.addEventListener('click', () => { this.dateISO = M.addDays(this.dateISO, -1); M.refreshPage(); });
      if (next) next.addEventListener('click', () => { this.dateISO = M.addDays(this.dateISO, 1); M.refreshPage(); });
      if (today) today.addEventListener('click', () => { this.dateISO = M.todayISO(); M.refreshPage(); });
    },

    async loadMonth(root) {
      const token = ++this._token;
      let days;
      try {
        days = await M.request('prayer_month', { year: this.year, month: this.month });
      } catch (e) {
        if (token === this._token) M.qs('#prayerBody', root).innerHTML = M.empty(e.message, 'alert');
        return;
      }
      if (token !== this._token) return;
      const body = M.qs('#prayerBody', root);
      if (!body) return;
      const today = M.todayISO();
      const rows = days.map((d) => `<tr${d.date === today ? ' style="background:var(--active)"' : ''}>
        <td>${M.escape(M.shortDate(d.date))}</td>
        ${['fajr', 'sunrise', 'dhuhr', 'asr', 'maghrib', 'isha'].map((k) => `<td>${M.clockHM(d[k])}</td>`).join('')}
      </tr>`).join('');
      body.innerHTML = `
        <div class="card" style="padding:14px 18px;margin-bottom:14px">
          <div class="row" style="gap:10px">
            <button class="icon-btn" id="prevMonth">${M.icon('chevron-right', 17)}</button>
            <div class="grow" style="text-align:center;font-size:16px;font-weight:600">${M.escape(M.gregMonth(this.year, this.month))}</div>
            <button class="icon-btn" id="nextMonth">${M.icon('chevron-left', 17)}</button>
            <button class="btn ghost small" id="thisMonth">${M.t('common.today')}</button>
          </div>
        </div>
        <div class="month-table-wrap"><table class="month-table">
          <thead><tr><th>${M.t('prayer.date')}</th><th>${M.prayerName('fajr')}</th><th>${M.prayerName('sunrise')}</th>
          <th>${M.prayerName('dhuhr')}</th><th>${M.prayerName('asr')}</th><th>${M.prayerName('maghrib')}</th><th>${M.prayerName('isha')}</th></tr></thead>
          <tbody>${rows}</tbody>
        </table></div>
        <div class="notice" style="margin-top:12px">${M.icon('info', 16)}<div>${M.t('prayer.adjustHint')} ${M.t('prayer.sunriseNote')}</div></div>`;
      const step = (n) => {
        let m = this.month + n;
        let y = this.year;
        if (m < 1) { m = 12; y -= 1; }
        if (m > 12) { m = 1; y += 1; }
        this.month = m; this.year = y;
        M.refreshPage();
      };
      M.qs('#prevMonth', body).addEventListener('click', () => step(-1));
      M.qs('#nextMonth', body).addEventListener('click', () => step(1));
      M.qs('#thisMonth', body).addEventListener('click', () => {
        const n = M.locationNow();
        this.year = M.utcParts(n).y;
        this.month = M.utcParts(n).mo + 1;
        M.refreshPage();
      });
    },

    onSecond() {
      if (this.mode !== 'day') return;
      const next = M.state.nextPrayer;
      const el = M.qs('#prayerNextCount');
      if (!el || !next) return;
      el.textContent = M.humanSpan(Math.max(0, (Date.parse(next.at) - Date.now()) / 1000));
    },
  };

  function cityName() {
    const loc = M.state.prayer && M.state.prayer.location;
    if (!loc) return '';
    return M.lang() === 'ar' ? loc.city || '' : loc.cityEn || loc.city || '';
  }

  M.pages.prayer = page;
})();
