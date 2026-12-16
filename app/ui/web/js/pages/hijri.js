/* Hijri calendar with adjustments and occasions */
(function () {
  const M = (window.Mihrab = window.Mihrab || {});
  M.pages = M.pages || {};

  const page = {
    year: null,
    month: null,
    data: null,
    _token: 0,

    render(root) {
      const today = M.state.hijri;
      if (!this.year && today) { this.year = today.year; this.month = today.month; }
      root.innerHTML = `<div class="hijri-wrap">
        <div class="card" id="hijriCard">${M.empty(M.t('common.loading'), 'calendar')}</div>
        <div id="hijriSide"></div>
      </div>`;
      this.load(root);
      this.renderSide(root);
    },

    async load(root) {
      const token = ++this._token;
      try {
        const data = await M.request('hijri_month', { year: this.year, month: this.month });
        if (token !== this._token) return;
        this.data = data;
        this.renderMonth(root);
        this.renderSide(root);
      } catch (e) {
        const card = M.qs('#hijriCard', root);
        if (card) card.innerHTML = M.empty(e.message, 'alert');
      }
    },

    renderMonth(root) {
      const card = M.qs('#hijriCard', root);
      if (!card || !this.data) return;
      const d = this.data;
      const title = M.lang() === 'ar' ? `${d.monthAr} ${d.year} هـ` : `${d.monthEn} ${d.year} AH`;
      const cells = [];
      (d.leading || []).forEach((x) => {
        cells.push(`<div class="hijri-day outside"><div class="hd">${x.hijriDay}</div>
          <div class="gd">${x.gDay}</div></div>`);
      });
      (d.days || []).forEach((x) => {
        cells.push(`<div class="hijri-day${x.isToday ? ' today' : ''}${x.isFriday ? ' friday' : ''}${x.occasion ? ' occasion' : ''}" title="${M.escape(x.gregorian)}">
          <div class="hd">${x.hijriDay}</div>
          <div class="gd">${x.gDay}</div>
          ${x.occasion ? `<div class="occ">${M.escape(x.occasion)}</div>` : ''}
          ${x.occasion ? '<div class="evd"></div>' : ''}</div>`);
      });
      (d.trailing || []).forEach((x) => {
        cells.push(`<div class="hijri-day outside"><div class="hd">${x.hijriDay}</div>
          <div class="gd">${x.gDay}</div></div>`);
      });
      card.innerHTML = `<div class="hijri-head">
          <button class="icon-btn" id="hjPrev">${M.icon('chevron-right', 17)}</button>
          <div class="grow"><div class="hijri-title">${M.escape(title)}</div>
            <div class="hijri-sub">${M.escape(M.t('hijri.calendar'))} · ${d.length} ${M.lang() === 'ar' ? 'يوماً' : 'days'} · ${M.escape(d.start)}</div></div>
          <button class="icon-btn" id="hjNext">${M.icon('chevron-left', 17)}</button>
          <button class="btn ghost small" id="hjToday">${M.t('hijri.todayBtn')}</button>
        </div>
        <div class="hijri-grid">
          ${(d.weekdays || []).map((w) => `<div class="cal-head">${M.escape(w)}</div>`).join('')}
          ${cells.join('')}
        </div>
        <div class="notice" style="margin-top:16px">${M.icon('moon-star', 16)}<div>${M.t('hijri.moonNote')}</div></div>`;

      const step = (n) => {
        let m = this.month + n;
        let y = this.year;
        if (m < 1) { m = 12; y -= 1; }
        if (m > 12) { m = 1; y += 1; }
        this.year = y; this.month = m;
        M.refreshPage();
      };
      M.qs('#hjPrev', card).addEventListener('click', () => step(-1));
      M.qs('#hjNext', card).addEventListener('click', () => step(1));
      M.qs('#hjToday', card).addEventListener('click', () => {
        const h = M.state.hijri;
        if (h) { this.year = h.year; this.month = h.month; }
        M.refreshPage();
      });
    },

    renderSide(root) {
      const el = M.qs('#hijriSide', root);
      if (!el) return;
      const h = M.state.hijri || {};
      const d = this.data || {};
      const adjust = Number((M.state.settings || {}).hijri_adjust || 0);
      const occ = (d.occasions || []);
      const todayText = M.lang() === 'ar' ? h.formattedAr : h.formattedEn;
      el.innerHTML = `<div style="display:flex;flex-direction:column;gap:14px">
        <div class="card">
          <div class="row between"><h2 class="section-title" style="font-size:14px">${M.t('hijri.today')}</h2>
            ${M.badge((adjust > 0 ? '+' : '') + adjust + ' ' + (M.lang() === 'ar' ? 'يوم' : 'day'), adjust ? 'gold' : '')}</div>
          <div style="text-align:center;padding:14px 0 6px">
            <div style="font-size:44px;font-weight:600;line-height:1;color:var(--gold-text)">${h.day || '—'}</div>
            <div style="font-size:15px;font-weight:500;margin-top:6px">${M.escape(M.lang() === 'ar' ? h.monthAr || '' : h.monthEn || '')} ${h.year || ''}</div>
            <div class="tiny muted" style="margin-top:2px">${M.escape(todayText || '')}</div>
            <div class="tiny muted">${M.escape(M.lang() === 'ar' ? h.weekdayAr || '' : h.weekdayEn || '')} · ${M.escape(h.date || '')}</div>
          </div>
          <div class="divider"></div>
          <div class="row between" style="margin-bottom:6px"><span class="s-label" style="font-size:12px">${M.t('hijri.adjust')}</span>
            <div class="row" style="gap:5px">
              <button class="status-btn" id="hjMinus">−</button>
              <span class="numeric" style="min-width:38px;text-align:center;font-weight:600">${adjust > 0 ? '+' : ''}${adjust}</span>
              <button class="status-btn" id="hjPlus">+</button>
              <button class="status-btn" id="hjZero" title="${M.t('common.reset')}">0</button>
            </div></div>
          <div class="tiny muted">${M.t('hijri.adjustDesc')}</div>
        </div>
        <div class="card">
          <h2 class="section-title" style="font-size:14px;margin-bottom:6px">${M.t('hijri.occasions')}</h2>
          ${occ.length ? occ.map((o) => `<div class="occasion-item">
            <div class="occ-day">${o.day}</div>
            <div class="grow"><div class="occ-name">${M.escape(M.lang() === 'ar' ? o.ar : o.en)} ${o.kind === 'date' ? `<span class="badge">${M.t('hijri.dateOnly')}</span>` : ''}</div>
            <div class="occ-date">${M.escape(o.gregorian)}${(M.lang() === 'ar' ? o.noteAr : o.noteEn) ? ' · ' + M.escape(M.lang() === 'ar' ? o.noteAr : o.noteEn) : ''}</div></div>
          </div>`).join('') : M.empty(M.t('hijri.noOccasions'), 'moon')}
        </div>
      </div>`;

      const shift = async (delta) => {
        try {
          const res = await M.request('hijri_adjust', { delta });
          M.state.settings.hijri_adjust = res.adjust;
          M.state.hijri = res.today;
          M.toast(M.t('hijri.adjusted', { n: res.adjust }));
          M.refreshPage();
        } catch (e) { M.toast(e.message, 'error'); }
      };
      const minus = M.qs('#hjMinus', el);
      const plus = M.qs('#hjPlus', el);
      const zero = M.qs('#hjZero', el);
      if (minus) minus.addEventListener('click', () => shift(-1));
      if (plus) plus.addEventListener('click', () => shift(1));
      if (zero) zero.addEventListener('click', () => shift(-adjust));
    },
  };

  M.pages.hijri = page;
})();
