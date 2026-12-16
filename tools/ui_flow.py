"""Drive the real UI through a scripted interaction flow (dev/test only).

Usage:
    set MIHRAB_HOME=%TEMP%\mihrab-flow
    set MIHRAB_DEV=1
    python tools/ui_flow.py [screenshot_dir]
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase, QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.core.audio import AudioService  # noqa: E402
from app.core.azkar import AzkarService  # noqa: E402
from app.core.backup import BackupService  # noqa: E402
from app.core.db import Database  # noqa: E402
from app.core.notify import NotifyService  # noqa: E402
from app.core.paths import DB_PATH, FONTS_DIR, ICON_PATH, ensure_dirs  # noqa: E402
from app.core.prayer.service import PrayerService  # noqa: E402
from app.core.scheduler import Scheduler  # noqa: E402
from app.core.settings import Settings  # noqa: E402
from app.core.tasbeeh import TasbeehService  # noqa: E402
from app.core.updates import UpdateService  # noqa: E402
from app.ui.bridge import Bridge  # noqa: E402
from app.ui.tray import Tray  # noqa: E402
from app.ui.widget import FloatingWidget  # noqa: E402
from app.ui.window import MainWindow  # noqa: E402

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s", stream=sys.stdout)

SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if SHOTS:
    SHOTS.mkdir(parents=True, exist_ok=True)

ensure_dirs()
app = QApplication(sys.argv[:1])
app.setQuitOnLastWindowClosed(False)
if ICON_PATH.exists():
    app.setWindowIcon(QIcon(str(ICON_PATH)))
for font_file in FONTS_DIR.glob("*.ttf"):
    QFontDatabase.addApplicationFont(str(font_file))
app.setFont(QFont("IBM Plex Sans Arabic", 10))

db = Database(DB_PATH)
settings = Settings(db)
prayer = PrayerService(settings)
azkar = AzkarService(db, settings)
tasbeeh = TasbeehService(db, settings)
audio = AudioService(db, settings)
backup = BackupService(db)
updates = UpdateService(settings)
ctx = {"db": db, "settings": settings, "prayer": prayer, "azkar": azkar,
       "tasbeeh": tasbeeh, "audio": audio, "backup": backup, "updates": updates}
window = MainWindow(ctx)
window.ctx["host"] = window
ctx["window"] = window
tray = Tray(window)
ctx["tray"] = tray
notify = NotifyService(tray.tray, settings)
ctx["notify"] = notify
scheduler = Scheduler(db, settings, prayer, audio, notify)
ctx["scheduler"] = scheduler
bridge = Bridge(ctx)
window.attach(bridge)
widget = FloatingWidget(ctx)
ctx["widget"] = widget
tray.bind(scheduler, audio)
scheduler.event.connect(bridge.event.emit)
scheduler.adhan_started.connect(lambda p: bridge.push("adhan_started", {"prayer": p}))
scheduler.adhan_finished.connect(lambda: bridge.push("adhan_finished", {}))
scheduler.logs_changed.connect(lambda: bridge.push("logs_changed", {}))
audio.playing_changed.connect(lambda playing: bridge.push("playing", {"playing": playing}))
audio.failed.connect(lambda msg: bridge.push("audio_error", {"message": msg}))
audio.preview_started.connect(lambda name: bridge.push("preview", {"playing": True, "file": name}))
audio.preview_stopped.connect(lambda: bridge.push("preview", {"playing": False}))
settings.changed.connect(lambda key: bridge.push("setting_changed", {"key": key}))
prayer.times_changed.connect(lambda: bridge.push("times_changed", {}))
updates.state_changed.connect(lambda state: bridge.push("update_state", state))
updates.progress.connect(lambda percent, detail: bridge.push("update_progress", {"percent": percent, "detail": detail}))
updates.message.connect(lambda title, body: bridge.push("update_message", {"title": title, "body": body}))
scheduler.start()
window.show_window()

PRE = "window.__flow='PENDING';(async()=>{const M=window.Mihrab;const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));try{const v=await (async()=>{"
POST = "})();window.__flow=v;}catch(e){window.__flow={error:String((e&&e.stack)||e)};}})();"

STEPS: list[tuple[str, str, int]] = [
    ("bridge_smoke", r"""
      const out = {};
      const times = await M.request('prayer_times', { date: '2026-12-15' });
      const az = await M.request('azkar_items', { category: 'morning' });
      const tas = await M.request('tasbeeh_increment');
      const hj = await M.request('hijri_today');
      const dbi = await M.request('db_info');
      const t = await M.request('prayer_times', { date: '2026-01-15' });
      const loc = await M.request('set_city', { id: 360630 });
      const cairo = loc.location;
      const back = await M.request('set_location', {
        city: cairo.city, cityEn: cairo.cityEn, country: cairo.country,
        lat: cairo.lat, lon: cairo.lon, tz: cairo.tz,
      });
      const upd = await M.request('update_status');
      const wd = await M.request('widget_state');
      await M.request('tasbeeh_reset');
      const removed = ['quran_surah', 'quran_search', 'tracker_set', 'qibla'].map(async (m) => {
        try { await M.request(m, {}); return m + ':leaked'; } catch (e) { return m + ':gone'; }
      });
      const gone = await Promise.all(removed);
      return {
        times: times.entries.length,
        fajr: times.entries[0].time,
        azkar: az.total,
        tas: tas.session.count,
        hijri: hj.formattedAr,
        db: dbi.size,
        schema: dbi.schemaVersion,
        tables: Object.keys(dbi.tables || {}),
        jan: t.entries.length,
        locSource: loc.location.source,
        city: back.location.city,
        updateCurrent: upd.current,
        updateConfigured: upd.configured,
        widget: wd,
        removed: gone,
        route: M.state.route,
        dir: document.documentElement.dir,
      };
    """, 500),
    ("nav_sections", r"""
      const nav = [...document.querySelectorAll('.nav-item')].map((n) => n.textContent.trim());
      const ids = M.NAV.map((x) => x.id);
      M.navigate('prayer');
      await sleep(900);
      const prayerTitle = document.querySelector('#pageTitle').textContent.trim();
      M.navigate('hijri');
      await sleep(900);
      const hijriTitle = document.querySelector('#pageTitle').textContent.trim();
      document.querySelector('#settingsBtn').click();
      await sleep(900);
      const settingsOpen = M.state.route;
      const sections = [...document.querySelectorAll('[data-section]')].map((b) => b.getAttribute('data-section'));
      M.navigate('dashboard');
      await sleep(700);
      const quick = [...document.querySelectorAll('.quick')].map((q) => q.getAttribute('data-go') + ':' + (q.getAttribute('data-azkar-tab') || ''));
      return { nav, ids, prayerTitle, hijriTitle, settingsOpen, sections, quick };
    """, 300),
    ("events_stream", r"""
      const seen = [];
      const orig = M.handleEvent;
      M.onEvent = function (n, d) { if (seen.indexOf(n) < 0) seen.push(n); return orig.call(M, n, d); };
      const before = document.querySelector('#liveClock') ? document.querySelector('#liveClock').textContent : '';
      await sleep(3200);
      const after = document.querySelector('#liveClock') ? document.querySelector('#liveClock').textContent : '';
      const next = M.state.nextPrayer ? M.state.nextPrayer.key : '';
      return { seen, before, after, next, offset: M.state.offsetMs };
    """, 200),
    ("azkar_ui", r"""
      M.navigate('azkar', { tab: 'azkar' });
      await sleep(1800);
      document.querySelector('[data-cat="morning"]').click();
      await sleep(1200);
      const key = document.querySelector('.zikr').getAttribute('data-key');
      const el = () => document.querySelector('.zikr[data-key="' + key + '"]');
      el().click(); el().click(); el().click();
      await sleep(900);
      const pill = el().querySelector('.count-pill').textContent.trim();
      const summary = document.querySelector('.ac-ring') ? document.querySelector('.ac-ring').textContent.trim() : '';
      const firstCat = document.querySelector('.azkar-cat.active .ac-ring');
      return { key, pill, summary, catRing: firstCat ? firstCat.textContent.trim() : '', items: document.querySelectorAll('.zikr').length };
    """, 300),
    ("tasbeeh_tab", r"""
      document.querySelector('[data-atab="tasbeeh"]').click();
      await sleep(1400);
      const tabActive = document.querySelector('[data-atab="tasbeeh"]').classList.contains('active');
      const tap = document.querySelector('#tasbeehTap');
      for (let i = 0; i < 5; i++) { tap.click(); await sleep(120); }
      await sleep(900);
      const c5 = document.querySelector('#tasbeehCount').textContent;
      document.querySelector('#tasbeehUndo').click();
      await sleep(700);
      const c4 = document.querySelector('#tasbeehCount').textContent;
      document.querySelector('[data-target="100"]').click();
      await sleep(900);
      const target = document.querySelector('#tasbeehTarget').textContent;
      const c = document.querySelector('#tasbeehCount').textContent;
      document.querySelector('#tasbeehNew').click();
      await sleep(400);
      const modal = !!document.querySelector('.modal-overlay');
      if (modal) document.querySelector('.modal-actions .btn.ghost').click();
      await sleep(300);
      document.querySelector('[data-atab="azkar"]').click();
      await sleep(900);
      return { tabActive, c5, c4, target, c, modal, backToAzkar: M.state.azkarTab };
    """, 200),
    ("hijri_ui", r"""
      M.navigate('hijri');
      await sleep(1800);
      const t0 = document.querySelector('#hijriCard').textContent.replace(/\s+/g, ' ').trim().slice(0, 90);
      document.querySelector('#hjNext').click();
      await sleep(1000);
      const t1 = document.querySelector('#hijriCard').textContent.replace(/\s+/g, ' ').trim().slice(0, 60);
      document.querySelector('#hjToday').click();
      await sleep(800);
      document.querySelector('#hjPlus').click();
      await sleep(900);
      const adj = M.state.settings.hijri_adjust;
      const todayShift = M.state.hijri ? M.state.hijri.day : null;
      document.querySelector('#hjZero').click();
      await sleep(900);
      return { t0, t1, adj, todayShift, back: M.state.settings.hijri_adjust };
    """, 300),
    ("prayer_month", r"""
      M.navigate('prayer');
      await sleep(1600);
      document.querySelector('[data-mode="month"]').click();
      await sleep(1800);
      const rows = document.querySelectorAll('.month-table tbody tr').length;
      const label = document.querySelector('.month-table') ? document.querySelector('.month-table').parentElement.parentElement.textContent.replace(/\s+/g, ' ').slice(0, 40) : '';
      document.querySelector('#prevMonth').click();
      await sleep(1300);
      const rows2 = document.querySelectorAll('.month-table tbody tr').length;
      document.querySelector('[data-mode="day"]').click();
      await sleep(1500);
      const tiles = document.querySelectorAll('.times-hero .time-card, .times-hero > *').length;
      const heroVisible = !!document.querySelector('.times-hero');
      return { rows, label, rows2, tiles, heroVisible };
    """, 300),
    ("settings_location_calc", r"""
      M.navigate('settings', { section: 'location' });
      await sleep(1500);
      const input = document.querySelector('#locCityInput');
      input.value = 'الرياض';
      input.dispatchEvent(new Event('input', { bubbles: true }));
      await sleep(1800);
      const results = document.querySelectorAll('[data-city]').length;
      const beforeCity = M.state.location.city;
      if (results) document.querySelector('[data-city]').click();
      await sleep(1800);
      const afterCity = M.state.location.city;
      const tz = M.state.location.tz;
      const fajrRiyadh = M.state.prayer.schedule.entries[0].time;
      M.navigate('settings', { section: 'calculation' });
      await sleep(1400);
      const beforeMethod = M.state.settings.calc_method;
      const sel = document.querySelector('[data-setting="calc_method"]');
      sel.value = 'MWL';
      sel.dispatchEvent(new Event('change', { bubbles: true }));
      await sleep(1500);
      const afterMethod = M.state.settings.calc_method;
      const fajrMwl = M.state.prayer.schedule.entries[0].time;
      const sel2 = document.querySelector('[data-setting="calc_method"]');
      sel2.value = 'EGYPT';
      sel2.dispatchEvent(new Event('change', { bubbles: true }));
      await sleep(1400);
      const restored = M.state.settings.calc_method;
      const out = await M.request('set_city', { id: 360630 });
      M.applyPrayer(out.prayer);
      await sleep(400);
      return { results, beforeCity, afterCity, tz, fajrRiyadh, beforeMethod, afterMethod, fajrMwl, restored, cityBack: M.state.location.city };
    """, 300),
    ("location_privacy_ui", r"""
      M.navigate('settings', { section: 'location' });
      await sleep(1200);
      const hasDetect = !!document.querySelector('#detectLocation');
      const privacy = document.querySelector('.settings-panel') ? document.querySelector('.settings-panel').textContent.includes('لا يُرسل موقعك') : false;
      const custom = document.querySelectorAll('#customLat, #customLon, #customTz').length;
      const result = await new Promise((resolve) => {
        let settled = false;
        const finish = (v) => { if (!settled) { settled = true; resolve(v); } };
        M.events.push((n, d) => { if (n === 'location_result') finish(d); });
        setTimeout(() => finish({ timeout: true }), 20000);
        M.request('detect_location', {}).then((r) => { if (r && r.started === false) finish({ started: false, r }); })
          .catch((e) => finish({ error: String(e && e.message) }));
      });
      await sleep(800);
      return {
        hasDetect, privacy, custom,
        ok: !!result.ok,
        err: result.error || '',
        timeout: !!result.timeout,
        source: M.state.settings.location_source,
        city: M.state.location.city,
      };
    """, 400),
    ("widget_ui", r"""
      M.navigate('settings', { section: 'widget' });
      await sleep(1200);
      const showBtn = document.querySelector('#widgetShow');
      showBtn.click();
      await sleep(1200);
      const wd = await M.request('widget_state');
      const shownSetting = M.state.settings.floating_widget;
      const topSetting = M.state.settings.floating_always_on_top;
      const topSwitch = document.querySelector('[data-setting="floating_always_on_top"]');
      if (topSwitch) { topSwitch.checked = false; topSwitch.dispatchEvent(new Event('change', { bubbles: true })); }
      await sleep(900);
      const afterTop = M.state.settings.floating_always_on_top;
      document.querySelector('#widgetHide').click();
      await sleep(900);
      const wd2 = await M.request('widget_state');
      const hiddenSetting = M.state.settings.floating_widget;
      if (topSwitch) { topSwitch.checked = true; topSwitch.dispatchEvent(new Event('change', { bubbles: true })); }
      await sleep(400);
      return { shown: wd.shown, shownSetting, topSetting, afterTop, hidden: wd2.shown, hiddenSetting };
    """, 300),
    ("updates_ui", r"""
      M.navigate('settings', { section: 'updates' });
      await sleep(1400);
      const hasCheck = !!document.querySelector('#updCheck');
      const snap = await M.request('update_status');
      const deferred = await M.request('update_postpone');
      const text = document.querySelector('.settings-panel').textContent;
      const noteConfigured = text.includes('MIHRAB_UPDATE_REPO') || text.includes('لم يُضبط');
      const chipHidden = document.querySelector('#updateChip').hidden;
      return { hasCheck, current: snap.current, configured: snap.configured, downloading: snap.downloading,
               postponed: deferred.postponed, noteConfigured, chipHidden, verified: snap.verified };
    """, 300),
    ("settings_data_about", r"""
      M.navigate('settings', { section: 'data' });
      await sleep(2000);
      const dbBox = document.querySelector('#dbInfoBox');
      const dbItems = dbBox ? dbBox.querySelectorAll('.db-item').length : 0;
      const dbText = dbBox ? dbBox.textContent.replace(/\s+/g, ' ').trim().slice(0, 140) : '';
      M.navigate('settings', { section: 'about' });
      await sleep(1000);
      const aboutText = document.querySelector('#settingsPanel').textContent;
      const aboutVersion = aboutText.includes(M.state.app.version);
      return { dbItems, dbText, aboutVersion, tablesLeaked: /quran_bookmarks|prayer_records/.test(dbText) };
    """, 300),
    ("language_theme", r"""
      M.navigate('settings', { section: 'general' });
      await sleep(1200);
      await M.setSetting('language', 'en', { silent: true });
      await sleep(1600);
      const en = {
        dir: document.documentElement.dir,
        lang: document.documentElement.lang,
        title: document.querySelector('#pageTitle').textContent.trim(),
        nav: [...document.querySelectorAll('.nav-item')].slice(0, 4).map((n) => n.textContent.trim()),
        body: document.body.textContent.includes('Settings'),
      };
      await M.setSetting('theme', 'light', { silent: true });
      await sleep(500);
      const light = document.documentElement.getAttribute('data-theme');
      await M.setSetting('theme', 'dark', { silent: true });
      await sleep(500);
      const dark = document.documentElement.getAttribute('data-theme');
      await M.setSetting('language', 'ar', { silent: true });
      await sleep(1600);
      const ar = {
        dir: document.documentElement.dir,
        title: document.querySelector('#pageTitle').textContent.trim(),
        nav: [...document.querySelectorAll('.nav-item')].slice(0, 4).map((n) => n.textContent.trim()),
      };
      return { en, light, dark, ar };
    """, 300),
    ("adhan_preview_stop", r"""
      const files = await M.request('adhan_files');
      const id = files.files[0].id;
      const p = await M.request('adhan_preview', { id });
      await sleep(1200);
      const playing = (await M.request('adhan_files')).playing;
      await M.request('adhan_stop', {});
      await sleep(800);
      const stopped = (await M.request('adhan_files')).playing;
      return { files: files.files.length, started: p.started, playing, stopped };
    """, 300),
    ("tray_countdown", r"""
      return { next: (M.state.nextPrayer || {}).key };
    """, 200),
    ("final_screenshot", r"""
      M.navigate('dashboard');
      await sleep(1600);
      return { route: M.state.route, title: document.querySelector('#pageTitle').textContent.trim(), next: (M.state.nextPrayer || {}).key };
    """, 300),
]

index = {"i": 0, "attempts": 0, "timed_out": False}
ready_attempts = {"n": 0}


def run_step():
    if index["i"] >= len(STEPS):
        print("FLOW DONE")
        print("[tray]", json.dumps({
            "tooltip": tray.tray.toolTip(),
            "quit": tray.act_quit.text(),
            "widget": tray.act_widget.text(),
            "widgetVisible": widget.isVisible(),
        }, ensure_ascii=False))
        QTimer.singleShot(300, app.quit)
        return
    name, js, wait_ms = STEPS[index["i"]]
    index["attempts"] = 0
    full = PRE + js + POST
    window.view.page().runJavaScript(full)

    def read():
        index["attempts"] += 1
        if index["attempts"] == 1:
            QTimer.singleShot(wait_ms, read)
            return
        if index["attempts"] > 75:
            print(f"[{name}] TIMEOUT")
            index["i"] += 1
            run_step()
            return

        def got(raw):
            try:
                value = json.loads(raw) if raw not in (None, "") else raw
            except Exception:
                value = raw
            if value == "PENDING" or value is None:
                QTimer.singleShot(250, read)
                return
            print(f"[{name}]", json.dumps(value, ensure_ascii=False))
            if SHOTS:
                window.grab().save(str(SHOTS / f"{index['i'] + 1:02d}-{name}.png"))
            index["i"] += 1
            QTimer.singleShot(250, run_step)

        window.view.page().runJavaScript("JSON.stringify(window.__flow === undefined ? null : window.__flow)", got)

    QTimer.singleShot(wait_ms, read)


def poll_ready():
    ready_attempts["n"] += 1

    def done(value):
        if value:
            print("[ready]")
            QTimer.singleShot(600, run_step)
            return
        if ready_attempts["n"] > 80:
            print("[error] UI did not bootstrap")
            app.quit()
            return
        QTimer.singleShot(500, poll_ready)

    window.view.page().runJavaScript(
        "!!(window.Mihrab && Mihrab.state && Mihrab.state.app && Mihrab.state.app.version)", done
    )


QTimer.singleShot(1000, poll_ready)
sys.exit(app.exec())
