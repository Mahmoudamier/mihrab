"""Boot the real app headlessly-ish and evaluate a JS snippet (dev only).

Usage:
    python tools/ui_eval.py "Mihrab.state.route" [--wait 2500] [--shot out.png]
"""
from __future__ import annotations

import json
import logging
import os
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
from app.core.quran import QuranService  # noqa: E402
from app.core.scheduler import Scheduler  # noqa: E402
from app.core.settings import Settings  # noqa: E402
from app.core.tasbeeh import TasbeehService  # noqa: E402
from app.core.tracker import TrackerService  # noqa: E402
from app.ui.bridge import Bridge  # noqa: E402
from app.ui.tray import Tray  # noqa: E402
from app.ui.window import MainWindow  # noqa: E402

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s", stream=sys.stdout)

args = sys.argv[1:]
js = args[0] if args and not args[0].startswith("--") else "1"
wait = 2200
shot = None
route = None
if "--wait" in args:
    wait = int(args[args.index("--wait") + 1])
if "--shot" in args:
    shot = args[args.index("--shot") + 1]
if "--route" in args:
    route = args[args.index("--route") + 1]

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
quran = QuranService(db, settings)
azkar = AzkarService(db, settings)
tasbeeh = TasbeehService(db, settings)
tracker = TrackerService(db, settings)
audio = AudioService(db, settings)
backup = BackupService(db)
ctx = {"db": db, "settings": settings, "prayer": prayer, "quran": quran, "azkar": azkar,
       "tasbeeh": tasbeeh, "tracker": tracker, "audio": audio, "backup": backup}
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
window.show_window()

attempts = {"n": 0}


def finish(value):
    print("RESULT:", json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value)
    def snap():
        if shot:
            window.grab().save(shot)
        QTimer.singleShot(150, app.quit)
    QTimer.singleShot(400, snap)


def poll():
    attempts["n"] += 1

    def done(value):
        if value:
            QTimer.singleShot(wait, run_js)
        elif attempts["n"] > 60:
            print("ERROR: not ready")
            app.quit()
        else:
            QTimer.singleShot(500, poll)

    window.view.page().runJavaScript("!!(window.Mihrab && Mihrab.state && Mihrab.state.app)", done)


def run_js():
    try:
        if route:
            window.view.page().runJavaScript(f"Mihrab.navigate('{route}')")
            QTimer.singleShot(wait, eval_js)
        else:
            eval_js()
    except Exception as exc:
        print("ERROR:", exc)
        app.quit()


def eval_js():
    try:
        wrapper = (
            "window.__evalFlow='PENDING';(async()=>{try{window.__evalFlow=await (" + js +
            ");}catch(e){window.__evalFlow={error:String((e&&e.stack)||e)};}})();"
        )
        window.view.page().runJavaScript(wrapper)
        QTimer.singleShot(200, poll_eval)
    except Exception as exc:
        print("ERROR:", exc)
        app.quit()


def poll_eval():
    def got(raw):
        if raw is None:
            QTimer.singleShot(250, poll_eval)
            return
        try:
            value = json.loads(raw) if raw not in (None, "") else raw
        except Exception:
            value = raw
        if value == "PENDING":
            QTimer.singleShot(250, poll_eval)
            return
        finish(value)

    window.view.page().runJavaScript(
        "JSON.stringify(window.__evalFlow === undefined ? null : window.__evalFlow)", got
    )


QTimer.singleShot(1000, poll)
sys.exit(app.exec())
