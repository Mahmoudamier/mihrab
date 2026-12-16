/* Home dashboard */
(function () {
  const M = (window.Mihrab = window.Mihrab || {});
  M.pages = M.pages || {};

  function city() {
    const loc = (M.state.prayer && M.state.prayer.location) || {};
    return M.lang() === 'ar' ? loc.city || '' : loc.cityEn || loc.city || '';
  }

  function greeting() {
    const h = M.utcParts(M.locationNow()).h;
    if (h >= 5 && h < 12) return M.t('greet.morning');
    if (h >= 12 && h < 17) return M.t('greet.afternoon');
    if (h >= 17 && h < 21) return M.t('greet.evening');
    return M.t('greet.night');
  }

  function heroHtml() {
    const nxt = M.state.nextPrayer;
    if (!nxt || !nxt.at) {
      return `<div class="hero"><div><div class="hero-label">${M.t('dash.nextPrayer')}</div>
        <div class="hero-name">—</div><div class="hero-foot">${M.t('prayer.noTimes')}</div></div></div>`;
    }
    const seconds = Math.max(0, (Date.parse(nxt.at) - Date.now()) / 1000);
    const ringPct = M.pct(nxt.progress || 0);
    return `<div class="hero">
      <div class="hero-main">
        <div class="hero-label">${M.t('dash.nextPrayer')}${nxt.isTomorrow ? ' · ' + M.t('common.tomorrow') : ''}</div>
        <div class="hero-name">${M.escape(M.prayerName(nxt.key))}</div>
        <div class="hero-time">${M.clock(nxt.at)}</div>
        <div class="hero-progress"><i id="heroBar" style="width:${ringPct}%"></i></div>
        <div class="hero-foot">
          <span>${M.icon('map-pin', 13)}${M.escape(city() || '—')}</span>
          <span>${M.icon('compass', 13)}${M.escape((M.state.prayer && M.state.prayer.schedule.methodName) || '')}</span>
          <span>${M.icon(M.state.settings.notifications_enabled ? 'bell' : 'bell', 13)}${M.escape(M.state.settings.notifications_enabled ? M.t('dash.notificationsOn') : M.t('dash.notificationsOff'))}</span>
        </div>
      </div>
      <div class="hero-ring" id="heroRing">
        ${M.ring(ringPct, 132, { stroke: 7, track: 'rgba(255,255,255,.14)', color: '#e2c98f' })}
        <div class="ring-label"><b id="heroRingCount">${M.clockSpan(seconds)}</b><span>${M.t('dash.remaining')}</span></div>
      </div>
    </div>`;
  }

  function prayerList() {
    const sched = (M.state.prayer && M.state.prayer.schedule) || {};
    const entries = sched.entries || [];
    if (!entries.length) return M.empty(M.t('prayer.noTimes'), 'clock');
    const now = Date.now();
    return entries.map((e) => {
      const at = Date.parse(e.at);
      const isNext = e.status === 'next';
      const minutes = (now - at) / 60000;
      const justNow = minutes >= 0 && minutes < 6;
      return `<div class="prayer-row${isNext ? ' next' : ''}${e.key === 'sunrise' ? ' sunrise' : ''}">
        <div class="prayer-ico">${M.prayerIcon(e.key)}</div>
        <div><div class="prayer-name">${M.escape(M.prayerName(e.key))}</div>
        <div class="prayer-sub">${e.key === 'sunrise' ? M.t('prayer.sunriseNote') : (isNext ? M.t('dash.nextPrayer') : '')}</div></div>
        <div class="prayer-time">${M.clock(e.at)}</div>
        <div class="prayer-status">${isNext ? M.t('dash.nextPrayer') : justNow ? M.t('dash.now') : at < now ? M.t('dash.passed') : ''}</div>
      </div>`;
    }).join('');
  }

  function statsHtml() {
    const a = (M.state.azkar && M.state.azkar.summary) || {};
    const t = (M.state.tasbeeh && M.state.tasbeeh.today) || 0;
    return `<div class="grid cols-2" style="gap:10px">
      <div class="card stat-card"><div class="stat-ico">${M.icon('sparkles', 18)}</div>
        <div><div class="stat-value" dir="ltr">${a.done || 0}<span class="muted" style="font-size:12px;font-weight:400"> / ${a.total || 0}</span></div>
        <div class="stat-label">${M.t('dash.azkarToday')}</div></div></div>
      <div class="card stat-card"><div class="stat-ico">${M.icon('beads', 18)}</div>
        <div><div class="stat-value">${M.fmtNum(t)}</div><div class="stat-label">${M.t('dash.tasbeehToday')}</div></div></div>
    </div>`;
  }

  function adhanCard() {
    const s = M.state.settings;
    return `<div class="card" style="margin-top:10px">
      <div class="row between" style="margin-bottom:6px">
        <h2 class="section-title" style="font-size:14px">${M.t('dash.adhanStatus')}</h2>
        ${M.badge(s.adhan_enabled ? M.t('common.enabled') : M.t('common.disabled'), s.adhan_enabled ? 'green' : '')}
      </div>
      <div class="setting-row" style="padding:9px 0">
        <div><div class="s-label">${M.t('dash.adhanOn')}</div>
        <div class="s-desc">${M.t('set.adhanVolume')}: ${s.adhan_volume || 0}%</div></div>
        <div class="s-control"><label class="switch"><input type="checkbox" data-setting="adhan_enabled" data-type="bool" ${s.adhan_enabled ? 'checked' : ''}/><span></span></label></div>
      </div>
      <div class="setting-row" style="padding:9px 0">
        <div><div class="s-label">${M.t('set.notifications')}</div>
        <div class="s-desc">${M.t('set.notifyBeforeDesc')}</div></div>
        <div class="s-control"><label class="switch"><input type="checkbox" data-setting="notifications_enabled" data-type="bool" ${s.notifications_enabled ? 'checked' : ''}/><span></span></label></div>
      </div>
      <button class="link" data-go="settings" style="margin-top:8px">${M.t('nav.settings')} ←</button>
    </div>`;
  }

  M.pages.dashboard = {
    render(root) {
      const hijri = M.state.hijri || {};
      const hijriText = M.lang() === 'ar' ? hijri.formattedAr : hijri.formattedEn;
      root.innerHTML = `
        <div class="greeting">
          <h2>${greeting()}</h2>
          <div class="sub">${M.t('dash.sub')}</div>
          <div class="greeting-meta">
            <span class="meta-pill">${M.icon('calendar', 14)}${M.escape(hijriText || '')}</span>
            <span class="meta-pill">${M.icon('sun', 14)}${M.escape(M.dayLabel(M.locationNow()))}</span>
            <span class="meta-pill">${M.icon('map-pin', 14)}${M.escape(city() || '—')}</span>
          </div>
        </div>
        <div class="grid dash">
          <div>
            ${heroHtml()}
            ${M.sectionHead(M.t('dash.quick'), '')}
            <div class="quick-grid">
              ${M.quickTile('prayer', 'clock', M.t('nav.prayer'))}
              ${M.quickTile('hijri', 'calendar', M.t('nav.hijri'))}
              <button class="quick" data-go="azkar" data-azkar-tab="azkar">
                <span class="q-ico">${M.icon('sparkles', 17)}</span>
                <span class="q-label">${M.t('azkar.tabAzkar')}</span></button>
              <button class="quick" data-go="azkar" data-azkar-tab="tasbeeh">
                <span class="q-ico">${M.icon('beads', 17)}</span>
                <span class="q-label">${M.t('azkar.tabTasbeeh')}</span></button>
            </div>
            ${M.sectionHead(M.t('prayer.title'), M.escape(schedMeta()), `<button class="link" data-go="prayer">${M.t('dash.viewAll')} ←</button>`)}
            <div class="card tight"><div class="prayer-list">${prayerList()}</div></div>
          </div>
          <div>
            ${statsHtml()}
            ${adhanCard()}
          </div>
        </div>`;
      root.querySelectorAll('[data-go]').forEach((el) => {
        el.addEventListener('click', () => M.navigate(el.getAttribute('data-go'), {
          tab: el.getAttribute('data-azkar-tab') || undefined,
        }));
      });
      M.bindSettingInputs(root);
    },

    onSecond() {
      const nxt = M.state.nextPrayer;
      if (!nxt || !nxt.at) return;
      const seconds = Math.max(0, (Date.parse(nxt.at) - Date.now()) / 1000);
      const c = M.qs('#heroCount');
      if (c) c.textContent = M.clockSpan(seconds);
      const rc = M.qs('#heroRingCount');
      if (rc) rc.textContent = M.clockSpan(seconds);
      const total = Math.max(1, (Date.parse(nxt.at) - Date.parse(nxt.prevAt)) / 1000);
      const p = Math.min(100, Math.max(0, (1 - seconds / total) * 100));
      const bar = M.qs('#heroBar');
      if (bar) bar.style.width = p + '%';
      const ring = M.qs('#heroRing');
      if (ring) {
        ring.innerHTML = M.ring(p, 132, { stroke: 7, track: 'rgba(255,255,255,.14)', color: '#e2c98f' }) +
          `<div class="ring-label"><b>${M.clockSpan(seconds)}</b><span>${M.t('dash.remaining')}</span></div>`;
      }
    },

    onTick() {
      const key = M.state.nextPrayer && M.state.nextPrayer.key;
      if (key !== this._lastKey) {
        this._lastKey = key;
        M.refreshPage();
      }
      this.onSecond();
    },
  };

  function schedMeta() {
    const sched = (M.state.prayer && M.state.prayer.schedule) || {};
    if (!sched.methodName) return '';
    return sched.methodName + (sched.tz ? ' · ' + sched.tz : '');
  }
})();
