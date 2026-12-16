/* Tasbeeh counter (sub-view of the combined Azkar & Tasbeeh section) */
(function () {
  const M = (window.Mihrab = window.Mihrab || {});
  M.pages = M.pages || {};
  M.subpages = M.subpages || {};

  const page = {
    data: null,
    inflight: 0,
    _doneNotified: false,
    _audio: null,
    _newTarget: 33,

    mount(root) {
      this.data = M.state.tasbeeh;
      this.inflight = 0;
      root.innerHTML = `<div class="tasbeeh-wrap">
        <div class="card tasbeeh-stage">
          <div class="dhikr-text" id="tasbeehDhikr"></div>
          <button class="tap-btn" id="tasbeehTap">
            <span class="tap-ring" id="tasbeehRing"></span>
            <span class="tap-inner">
              <span class="tap-count" id="tasbeehCount">0</span>
              <span class="tap-target" id="tasbeehTarget"></span>
              <span class="tap-hint">${M.t('tasbeeh.tapHint')}</span>
            </span>
          </button>
          <div class="tap-controls">
            <button class="control-btn" id="tasbeehUndo">${M.icon('undo', 15)} ${M.t('tasbeeh.undo')}</button>
            <button class="control-btn" id="tasbeehReset">${M.icon('rotate', 15)} ${M.t('tasbeeh.reset')}</button>
            <button class="control-btn" id="tasbeehNew">${M.icon('plus', 15)} ${M.t('tasbeeh.new')}</button>
          </div>
        </div>
        <aside style="display:flex;flex-direction:column;gap:14px">
          <div class="card" id="tasbeehSide"></div>
          <div class="card" id="tasbeehHistory"></div>
        </aside>
      </div>`;

      M.qs('#tasbeehTap').addEventListener('click', () => this.tap());
      M.qs('#tasbeehUndo').addEventListener('click', () => this.undo());
      M.qs('#tasbeehReset').addEventListener('click', () => this.reset());
      M.qs('#tasbeehNew').addEventListener('click', () => this.newSessionModal());
      this.updateStage();
      this.renderSide();
      this.renderHistory();
      this.bindKeys();
    },

    bindKeys() {
      if (this._keyHandler) document.removeEventListener('keydown', this._keyHandler);
      this._keyHandler = (e) => {
        if (M.state.route !== 'azkar' || M.state.azkarTab !== 'tasbeeh') return;
        if (e.code === 'Space' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName) && !M.qs('.modal-overlay')) {
          e.preventDefault();
          this.tap();
        }
      };
      document.addEventListener('keydown', this._keyHandler);
    },

    session() {
      return (this.data && this.data.session) || { dhikr: '', target: 33, count: 0, remaining: 33, progress: 0, completed: false };
    },

    updateStage() {
      const s = this.session();
      const dhikr = M.qs('#tasbeehDhikr');
      const count = M.qs('#tasbeehCount');
      const target = M.qs('#tasbeehTarget');
      const ring = M.qs('#tasbeehRing');
      if (dhikr) dhikr.textContent = s.dhikr;
      if (count) count.textContent = s.count;
      if (target) target.textContent = M.t('tasbeeh.target', { n: s.target });
      if (ring) ring.innerHTML = M.ring(s.progress, 290, { stroke: 3, track: 'rgba(255,255,255,.13)', color: 'rgba(226,201,143,.85)' });
      if (s.completed && !this._doneNotified) {
        this._doneNotified = true;
        M.toast(M.t('tasbeeh.completed'));
      }
      if (!s.completed) this._doneNotified = false;
    },

    renderSide() {
      const el = M.qs('#tasbeehSide');
      if (!el) return;
      const s = this.session();
      const presets = (this.data && this.data.presets) || [];
      const targets = (this.data && this.data.targets) || [33, 100, 500, 1000];
      const sound = !!(this.data && this.data.sound);
      el.innerHTML = `<div class="row between"><h2 class="section-title" style="font-size:14px">${M.t('tasbeeh.session')}</h2>
        <span class="badge gold">${M.t('tasbeeh.todayTotal')}: ${M.fmtNum((this.data && this.data.today) || 0)}</span></div>
        <div class="tiny muted" style="margin:8px 0 6px">${M.t('tasbeeh.chooseDhikr')}</div>
        <div class="dhikr-presets">${presets.map((p, i) => `<button class="dhikr-preset" data-preset="${i}">${M.escape(M.lang() === 'ar' ? p.text : p.en || p.text)}</button>`).join('')}</div>
        <div class="divider"></div>
        <div class="tiny muted" style="margin-bottom:6px">${M.t('tasbeeh.targetLabel')}</div>
        <div class="target-grid">${targets.map((t) => `<button class="target-btn${Number(t) === Number(s.target) ? ' active' : ''}" data-target="${t}">${t}</button>`).join('')}</div>
        <div class="divider"></div>
        <div class="row between"><div><div class="s-label" style="font-size:12.5px">${M.t('tasbeeh.sound')}</div>
          <div class="s-desc">${M.t('tasbeeh.soundDesc')}</div></div>
          <label class="switch"><input type="checkbox" id="tasbeehSound" ${sound ? 'checked' : ''}/><span></span></label></div>`;

      el.querySelectorAll('[data-preset]').forEach((b) => b.addEventListener('click', () => {
        const p = presets[Number(b.getAttribute('data-preset'))];
        this.startSession(p.text, p.target);
      }));
      el.querySelectorAll('[data-target]').forEach((b) => b.addEventListener('click', () => {
        this.startSession(this.session().dhikr, Number(b.getAttribute('data-target')));
      }));
      const soundEl = M.qs('#tasbeehSound', el);
      if (soundEl) soundEl.addEventListener('change', async () => {
        try {
          await M.request('set_setting', { key: 'tasbeeh_sound', value: soundEl.checked });
          M.state.settings.tasbeeh_sound = soundEl.checked;
          if (this.data) this.data.sound = soundEl.checked;
          M.toast(M.t('toast.savedOne'));
        } catch (e) { M.toast(e.message, 'error'); }
      });
    },

    renderHistory() {
      const el = M.qs('#tasbeehHistory');
      if (!el) return;
      const hist = (this.data && this.data.history) || [];
      el.innerHTML = `<div class="row between"><h2 class="section-title" style="font-size:14px">${M.t('tasbeeh.history')}</h2>
        <span class="tiny muted">${M.t('tasbeeh.todayTotal')}: ${M.fmtNum((this.data && this.data.today) || 0)}</span></div>
        <div class="session-list" style="margin-top:10px">${hist.length ? hist.map((h) => {
          const when = (h.startedAt || '').replace('T', ' ').slice(0, 16);
          return `<div class="session-item"><div class="grow"><div class="sc" style="margin:0;font-size:12px;font-weight:500">${M.escape(h.dhikr.length > 38 ? h.dhikr.slice(0, 38) + '…' : h.dhikr)}</div>
            <div class="sd">${M.escape(when)}</div></div>
            <span class="sc" dir="ltr">${h.count} / ${h.target}</span></div>`;
        }).join('') : M.empty(M.t('tasbeeh.noHistory'), 'beads')}</div>`;
    },

    tap() {
      const s = this.session();
      if (!this.data || s.count >= s.target) return;
      s.count += 1;
      s.remaining = Math.max(0, s.target - s.count);
      s.progress = Math.min(1, s.count / s.target);
      s.completed = s.count >= s.target;
      this.updateStage();
      this.playClick();
      this.inflight += 1;
      M.request('tasbeeh_increment', {})
        .then((st) => {
          this.inflight = Math.max(0, this.inflight - 1);
          const beforeToday = (this.data && this.data.today) || 0;
          this.data = st;
          M.state.tasbeeh = st;
          if (this.inflight === 0) {
            this.updateStage();
            this.renderSide();
            this.renderHistory();
          } else {
            const tot = M.qs('#tasbeehTodayMini');
            if (tot) tot.textContent = M.fmtNum((this.data.today || 0));
          }
          if (st.session.completed && !this._doneNotified) {
            this._doneNotified = true;
            M.toast(M.t('tasbeeh.completed'));
          }
          this._lastToday = st.today;
        })
        .catch((e) => {
          this.inflight = Math.max(0, this.inflight - 1);
          M.toast(e.message, 'error');
        });
    },

    async undo() {
      try {
        const st = await M.request('tasbeeh_undo');
        this.data = st; M.state.tasbeeh = st;
        this._doneNotified = false;
        this.updateStage(); this.renderSide(); this.renderHistory();
      } catch (e) { M.toast(e.message, 'error'); }
    },

    async reset() {
      const s = this.session();
      if (s.count > 0) {
        const ok = await M.confirm({
          title: M.t('tasbeeh.reset'),
          body: M.t('tasbeeh.reset') + '؟',
          confirmLabel: M.t('common.reset'),
        });
        if (!ok) return;
      }
      try {
        const st = await M.request('tasbeeh_reset');
        this.data = st; M.state.tasbeeh = st;
        this._doneNotified = false;
        this.updateStage(); this.renderSide(); this.renderHistory();
      } catch (e) { M.toast(e.message, 'error'); }
    },

    async startSession(dhikr, target) {
      try {
        const st = await M.request('tasbeeh_new', { dhikr, target });
        this.data = st; M.state.tasbeeh = st;
        this._doneNotified = false;
        this.updateStage(); this.renderSide(); this.renderHistory();
        M.toast(M.t('tasbeeh.started'));
      } catch (e) { M.toast(e.message, 'error'); }
    },

    newSessionModal() {
      const presets = (this.data && this.data.presets) || [];
      const targets = (this.data && this.data.targets) || [33, 100, 500, 1000];
      this._newTarget = this.session().target || 33;
      const body = `<div class="field"><label>${M.t('tasbeeh.chooseDhikr')}</label>
          <div class="dhikr-presets" id="newPresets">${presets.map((p, i) =>
            `<button class="dhikr-preset" data-np="${i}">${M.escape(M.lang() === 'ar' ? p.text : p.en || p.text)}</button>`).join('')}</div></div>
        <div class="field" style="margin-top:12px"><label>${M.t('tasbeeh.customDhikr')}</label>
          <input class="input" id="newDhikrInput" placeholder="${M.t('tasbeeh.dhikrPh')}" value="${M.escape(this.session().dhikr)}" /></div>
        <div class="field" style="margin-top:12px"><label>${M.t('tasbeeh.targetLabel')}</label>
          <div class="target-grid" id="newTargets">${targets.map((t) =>
            `<button class="target-btn${t === this._newTarget ? ' active' : ''}" data-nt="${t}">${t}</button>`).join('')}</div>
          <input class="input" id="newTargetInput" type="number" min="1" max="100000" value="${this._newTarget}" style="margin-top:8px" /></div>`;
      const box = M.modal({
        title: M.t('tasbeeh.new'),
        body,
        actions: [
          { label: M.t('common.cancel'), kind: 'ghost' },
          { label: M.t('common.apply'), kind: 'gold', onClick: () => this.applyNewSession(box) },
        ],
      });
      const input = box.querySelector('#newDhikrInput');
      const targetInput = box.querySelector('#newTargetInput');
      box.querySelectorAll('[data-np]').forEach((b) => b.addEventListener('click', () => {
        const p = presets[Number(b.getAttribute('data-np'))];
        input.value = p.text;
        targetInput.value = p.target;
        box.querySelectorAll('.dhikr-preset').forEach((x) => x.classList.toggle('active', x === b));
        box.querySelectorAll('[data-nt]').forEach((x) => x.classList.toggle('active', Number(x.getAttribute('data-nt')) === Number(p.target)));
      }));
      box.querySelectorAll('[data-nt]').forEach((b) => b.addEventListener('click', () => {
        targetInput.value = b.getAttribute('data-nt');
        box.querySelectorAll('[data-nt]').forEach((x) => x.classList.toggle('active', x === b));
      }));
    },

    applyNewSession(box) {
      const dhikr = (box.querySelector('#newDhikrInput').value || '').trim();
      const target = Math.max(1, Math.min(100000, Number(box.querySelector('#newTargetInput').value) || 33));
      if (!dhikr) {
        M.toast(M.t('tasbeeh.dhikrPh'), 'error');
        return false;
      }
      this.startSession(dhikr, target);
      return true;
    },

    playClick() {
      if (!(this.data && this.data.sound)) return;
      try {
        if (!this._audio) this._audio = new (window.AudioContext || window.webkitAudioContext)();
        const ctx = this._audio;
        if (ctx.state === 'suspended') ctx.resume();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.value = 760;
        gain.gain.setValueAtTime(0.0001, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.045, ctx.currentTime + 0.004);
        gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.07);
        osc.connect(gain).connect(ctx.destination);
        osc.start();
        osc.stop(ctx.currentTime + 0.08);
      } catch (e) { /* audio optional */ }
    },
  };

  M.subpages.tasbeeh = page;
})();
