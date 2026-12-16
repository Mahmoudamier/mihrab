/* Combined section: Azkar + Tasbeeh */
(function () {
  const M = (window.Mihrab = window.Mihrab || {});
  M.pages = M.pages || {};

  const page = {
    cat: 'morning',
    data: null,
    _token: 0,

    render(root) {
      const tab = M.state.azkarTab || 'azkar';
      root.innerHTML = `<div class="page-toolbar">
        <div class="seg" id="azkarSeg">
          <button data-atab="azkar" class="${tab === 'azkar' ? 'active' : ''}">${M.icon('sparkles', 14)} ${M.t('azkar.tabAzkar')}</button>
          <button data-atab="tasbeeh" class="${tab === 'tasbeeh' ? 'active' : ''}">${M.icon('beads', 14)} ${M.t('azkar.tabTasbeeh')}</button>
        </div>
      </div>
      <div id="azkarPane"></div>`;
      root.querySelectorAll('[data-atab]').forEach((b) => b.addEventListener('click', () => {
        const next = b.getAttribute('data-atab');
        if (next === (M.state.azkarTab || 'azkar')) return;
        M.state.azkarTab = next;
        M.renderPage();
      }));
      const pane = M.qs('#azkarPane', root);
      if (tab === 'tasbeeh') {
        M.subpages.tasbeeh.mount(pane);
      } else {
        this.renderAzkar(pane);
      }
    },

    /* --------------------------------------------------------------- azkar */
    renderAzkar(root) {
      root.innerHTML = `<div class="azkar-cats" id="azkarCats"></div>
        <div class="azkar-layout">
          <div>
            <div class="card" style="padding:0;overflow:hidden">
              <div class="azkar-head">
                <div class="grow"><div id="azkarTitle" style="font-size:17px;font-weight:600"></div>
                  <div class="tiny muted" id="azkarDesc"></div></div>
                <div style="text-align:end"><div class="tiny muted" id="azkarCatCount"></div>
                  <div class="progress-line gold" id="azkarCatBar" style="width:130px;margin-top:6px"><i style="width:0%"></i></div></div>
                <button class="btn ghost small" id="azkarResetCat">${M.icon('rotate', 14)} ${M.t('azkar.resetCategory')}</button>
              </div>
              <div style="padding:16px" id="azkarList">${M.empty(M.t('common.loading'), 'sparkles')}</div>
            </div>
          </div>
          <aside class="azkar-side" id="azkarSide"></aside>
        </div>`;
      this.renderCats(root);
      this.renderSide(root);
      M.qs('#azkarResetCat').addEventListener('click', async () => {
        const ok = await M.confirm({
          title: M.t('azkar.resetCategory'),
          body: M.escape(M.t('azkar.resetCategory')) + '؟',
          confirmLabel: M.t('common.reset'),
        });
        if (!ok) return;
        try {
          await M.request('azkar_reset_category', { category: this.cat });
          M.toast(M.t('azkar.categoryReset'));
          this.load(root, this.cat);
          this.reloadSummary();
        } catch (e) { M.toast(e.message, 'error'); }
      });
      this.load(root, this.cat);
    },

    renderCats(root) {
      const el = M.qs('#azkarCats', root);
      if (!el) return;
      const cats = (M.state.azkar && M.state.azkar.categories) || [];
      const summary = (M.state.azkar && M.state.azkar.summary) || { categories: [] };
      const byId = {};
      (summary.categories || []).forEach((c) => { byId[c.id] = c; });
      el.innerHTML = cats.map((c) => {
        const p = byId[c.id] || { done: 0, total: c.count || 0 };
        const all = p.total > 0 && p.done >= p.total;
        return `<button class="azkar-cat${c.id === this.cat ? ' active' : ''}${all ? ' done' : ''}" data-cat="${c.id}">
          <span class="ac-ring" dir="ltr">${p.done}/${p.total}</span>
          <span class="ac-ico">${M.icon(c.icon || 'sparkles', 15)}</span>
          <div class="ac-name">${M.escape(M.lang() === 'ar' ? c.ar : c.en)}</div>
          <div class="ac-count">${M.escape(M.lang() === 'ar' ? c.descAr : c.descEn)}</div>
        </button>`;
      }).join('');
      el.querySelectorAll('[data-cat]').forEach((b) => b.addEventListener('click', () => {
        if (b.getAttribute('data-cat') === this.cat) return;
        this.cat = b.getAttribute('data-cat');
        el.querySelectorAll('[data-cat]').forEach((x) => x.classList.toggle('active', x === b));
        this.load(root, this.cat);
      }));
    },

    async load(root, cat) {
      const token = ++this._token;
      const list = M.qs('#azkarList', root);
      if (!list) return;
      list.innerHTML = M.empty(M.t('common.loading'), 'sparkles');
      try {
        const data = await M.request('azkar_items', { category: cat });
        if (token !== this._token) return;
        this.data = data;
        this.renderItems(root, data);
      } catch (e) {
        if (token === this._token) list.innerHTML = M.empty(e.message, 'alert');
      }
    },

    renderItems(root, data) {
      const list = M.qs('#azkarList', root);
      const title = M.qs('#azkarTitle', root);
      const desc = M.qs('#azkarDesc', root);
      if (title) title.textContent = M.lang() === 'ar' ? data.titleAr : data.titleEn;
      if (desc) desc.textContent = M.lang() === 'ar' ? data.descAr : data.descEn;
      if (!list) return;
      if (!data.items.length) {
        list.innerHTML = M.empty(M.t('azkar.none'), 'sparkles');
      } else {
        list.innerHTML = `<div class="azkar-list">${data.items.map((it) => this.itemHtml(it)).join('')}</div>`;
        list.querySelectorAll('[data-key]').forEach((el) => {
          el.addEventListener('click', () => this.increment(root, el.getAttribute('data-key')));
          const reset = el.querySelector('.zikr-reset');
          if (reset) reset.addEventListener('click', (e) => {
            e.stopPropagation();
            this.resetItem(root, el.getAttribute('data-key'));
          });
        });
      }
      this.updateCatHead(root);
    },

    itemHtml(it) {
      return `<div class="zikr${it.completed ? ' done' : ''}" data-key="${M.escape(it.key)}">
        <div class="zikr-text">${M.escape(it.text)}</div>
        <div class="zikr-foot">
          <span class="zikr-ref">${M.icon('book', 12)} ${M.escape(it.reference || it.chapterAr || '')}</span>
          <div class="zikr-count">
            <span class="zikr-hint">${it.completed ? M.t('azkar.done') : M.t('azkar.remaining', { n: it.remaining })}</span>
            <span class="count-pill" dir="ltr">${it.count} / ${it.repeat}</span>
            <button class="zikr-reset" title="${M.t('azkar.resetItem')}">${M.icon('rotate', 13)}</button>
          </div>
        </div>
      </div>`;
    },

    async increment(root, key) {
      if (!this.data) return;
      const item = this.data.items.find((x) => x.key === key);
      if (!item) return;
      if (item.completed) return;
      try {
        const res = await M.request('azkar_increment', { key });
        item.count = res.count;
        item.remaining = res.remaining;
        item.completed = res.completed;
        const el = M.qs(`[data-key="${key}"]`, root);
        if (el) {
          el.classList.toggle('done', res.completed);
          const pill = el.querySelector('.count-pill');
          if (pill) pill.textContent = `${res.count} / ${res.repeat}`;
          const hint = el.querySelector('.zikr-hint');
          if (hint) hint.textContent = res.completed ? M.t('azkar.done') : M.t('azkar.remaining', { n: res.remaining });
        }
        this.updateCatHead(root);
        this.updateSummaryLocal();
        this.renderSide(root);
        if (res.completed) {
          const allDone = this.data.items.every((x) => x.completed);
          if (allDone) M.toast(M.t('azkar.allDone'));
        }
      } catch (e) {
        M.toast(e.message, 'error');
      }
    },

    async resetItem(root, key) {
      try {
        await M.request('azkar_reset_item', { key });
        const item = this.data.items.find((x) => x.key === key);
        if (item) { item.count = 0; item.remaining = item.repeat; item.completed = false; }
        const el = M.qs(`[data-key="${key}"]`, root);
        if (el) {
          el.classList.remove('done');
          const pill = el.querySelector('.count-pill');
          if (pill) pill.textContent = `0 / ${item.repeat}`;
          const hint = el.querySelector('.zikr-hint');
          if (hint) hint.textContent = M.t('azkar.remaining', { n: item.repeat });
        }
        this.updateCatHead(root);
        this.updateSummaryLocal();
        this.renderSide(root);
      } catch (e) {
        M.toast(e.message, 'error');
      }
    },

    updateCatHead(root) {
      if (!this.data) return;
      const done = this.data.items.filter((x) => x.completed).length;
      const total = this.data.items.length;
      this.data.completed = done;
      const count = M.qs('#azkarCatCount', root);
      if (count) count.textContent = M.t('azkar.completedItems', { done, total });
      const bar = M.qs('#azkarCatBar', root);
      if (bar) bar.querySelector('i').style.width = M.pct(total ? done / total : 0) + '%';
      this.updateSummaryLocal();
    },

    updateSummaryLocal() {
      if (!this.data) return;
      const s = M.state.azkar.summary = M.state.azkar.summary || { categories: [], done: 0, total: 0 };
      const cats = s.categories || [];
      const c = cats.find((x) => x.id === this.cat);
      if (c) {
        c.done = this.data.items.filter((x) => x.completed).length;
        c.total = this.data.items.length;
      }
      s.done = cats.reduce((a, x) => a + (x.done || 0), 0);
      s.total = cats.reduce((a, x) => a + (x.total || 0), 0);
      s.percent = s.total ? s.done / s.total : 0;
      const catsEl = M.qs('#azkarCats');
      if (catsEl) {
        const activeId = this.cat;
        catsEl.querySelectorAll('[data-cat]').forEach((b) => {
          const info = cats.find((x) => x.id === b.getAttribute('data-cat')) || { done: 0, total: 0 };
          const ring = b.querySelector('.ac-ring');
          if (ring) ring.textContent = `${info.done}/${info.total}`;
          b.classList.toggle('done', info.total > 0 && info.done >= info.total);
          b.classList.toggle('active', b.getAttribute('data-cat') === activeId);
        });
      }
    },

    renderSide(root) {
      const el = M.qs('#azkarSide', root);
      if (!el) return;
      const s = (M.state.azkar && M.state.azkar.summary) || { done: 0, total: 0, percent: 0, categories: [] };
      const cats = s.categories || [];
      el.innerHTML = `<div class="card">
        <div class="row between"><h2 class="section-title" style="font-size:14px">${M.t('azkar.daily')}</h2>
          <span class="badge gold" dir="ltr">${s.done} / ${s.total}</span></div>
        <div class="daily-ring">${M.ring(s.percent, 132, { stroke: 8 })}
          <div class="ring-label"><b>${M.pct(s.percent).toFixed(0)}%</b><span>${M.t('azkar.daily')}</span></div></div>
        ${cats.map((c) => `<div class="side-cat${c.done >= c.total && c.total ? ' done' : ''}">
          <span class="dot"></span><span>${M.escape(M.lang() === 'ar' ? c.ar : c.en)}</span>
          <span class="n" dir="ltr">${c.done}/${c.total}</span></div>`).join('')}
        <div class="divider"></div>
        <div class="row" style="gap:8px">
          <button class="btn ghost small grow" data-side-reset>${M.icon('rotate', 14)} ${M.t('azkar.resetCategory')}</button>
          <button class="btn ghost small" data-side-go="tasbeeh">${M.icon('beads', 14)} ${M.t('azkar.tabTasbeeh')}</button>
        </div>
      </div>
      <div class="notice" style="margin-top:12px">${M.icon('info', 16)}<div>${M.t('azkar.tapHint')}</div></div>`;
      const reset = M.qs('[data-side-reset]', el);
      if (reset) reset.addEventListener('click', async () => {
        const ok = await M.confirm({ title: M.t('azkar.resetCategory'), body: M.t('azkar.resetCategory') + '؟', confirmLabel: M.t('common.reset') });
        if (!ok) return;
        try {
          await M.request('azkar_reset_category', { category: this.cat });
          this.load(root, this.cat);
          this.reloadSummary();
        } catch (e) { M.toast(e.message, 'error'); }
      });
      const go = M.qs('[data-side-go]', el);
      if (go) go.addEventListener('click', () => {
        M.state.azkarTab = 'tasbeeh';
        M.renderPage();
      });
    },

    async reloadSummary() {
      try {
        const s = await M.request('azkar_summary');
        M.state.azkar.summary = s;
        const root = M.qs('#azkarPane');
        if (!root) return;
        this.renderCats(root);
        this.renderSide(root);
      } catch (e) { /* ignore */ }
    },

    onEvent(name) {
      if (M.state.azkarTab === 'tasbeeh') {
        const sub = M.subpages.tasbeeh;
        if (sub && typeof sub.onEvent === 'function') sub.onEvent(name);
        return;
      }
      if (name === 'setting_changed' || name === 'date_changed') {
        const root = M.qs('#azkarPane');
        if (root) this.renderSide(root);
      }
    },
  };

  M.pages.azkar = page;
})();
