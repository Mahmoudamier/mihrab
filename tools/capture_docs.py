"""Capture the four README screenshots from the real running UI.

Usage:
    set MIHRAB_HOME=%TEMP%\mihrab-docs-shots
    python tools/capture_docs.py
"""
from __future__ import annotations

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
from app.ui.window import MainWindow  # noqa: E402

OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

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
tray.bind(scheduler, audio)
scheduler.event.connect(bridge.event.emit)
settings.changed.connect(lambda key: bridge.push("setting_changed", {"key": key}))
prayer.times_changed.connect(lambda: bridge.push("times_changed", {}))
scheduler.start()
window.show_window()

PAGES = [
    ("home", "dashboard", ""),
    ("prayer", "prayer", ""),
    ("hijri", "hijri", ""),
    ("azkar", "azkar", ""),
]
state = {"i": 0, "stage": "wait"}


def step():
    if state["i"] >= len(PAGES):
        print("SHOTS DONE")
        QTimer.singleShot(200, app.quit)
        return
    name, route, _ = PAGES[state["i"]]
    if state["stage"] == "wait":
        state["stage"] = "shot"
        window.view.page().runJavaScript(f"Mihrab.navigate('{route}'); true;")
        QTimer.singleShot(1800, step)
        return
    path = OUT / f"{name}.png"
    window.grab().save(str(path))
    print("saved", path)
    state["i"] += 1
    state["stage"] = "wait"
    QTimer.singleShot(300, step)


def poll(n=0):
    def got(ok):
        if ok:
            QTimer.singleShot(900, step)
        elif n > 80:
            print("UI did not boot")
            app.quit()
        else:
            QTimer.singleShot(500, lambda: poll(n + 1))

    window.view.page().runJavaScript(
        "!!(window.Mihrab && Mihrab.state && Mihrab.state.app && Mihrab.state.app.version)", got
    )


QTimer.singleShot(1200, poll)
sys.exit(app.exec())
