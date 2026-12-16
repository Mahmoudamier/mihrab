"""Local UI smoke-test harness: loads the real app, screenshots each page.

Usage:
    set MIHRAB_HOME=%TEMP%\mihrab-dev
    set MIHRAB_DEV=1
    python tools/capture_ui.py [out_dir]
"""
from __future__ import annotations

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

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,
)

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "tools" / "shots")
OUT.mkdir(parents=True, exist_ok=True)

ensure_dirs()
app = QApplication(sys.argv)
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

ctx = {
    "db": db, "settings": settings, "prayer": prayer, "quran": quran,
    "azkar": azkar, "tasbeeh": tasbeeh, "tracker": tracker,
    "audio": audio, "backup": backup,
}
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

window.show_window()

STEPS = [
    ("dashboard", "Mihrab.navigate('dashboard')", 1600),
    ("prayer", "Mihrab.navigate('prayer')", 1800),
    ("quran", "Mihrab.navigate('quran')", 2600),
    ("azkar", "Mihrab.navigate('azkar')", 2000),
    ("tasbeeh", "Mihrab.navigate('tasbeeh')", 1400),
    ("tracker", "Mihrab.navigate('tracker')", 2000),
    ("qibla", "Mihrab.navigate('qibla')", 1600),
    ("hijri", "Mihrab.navigate('hijri')", 1800),
    ("settings", "Mihrab.navigate('settings')", 1800),
    ("settings-adhan", "Mihrab.navigate('settings', {section:'adhan'})", 2000),
]

ready = {"ok": False}
attempts = {"n": 0}
index = {"i": 0}
failures: list[str] = []


def capture(name: str) -> None:
    pix = window.grab()
    path = OUT / f"{name}.png"
    if pix.isNull():
        print(f"[warn] null pixmap for {name}")
    pix.save(str(path))
    print(f"[shot] {path} {pix.width()}x{pix.height()}")


def next_step() -> None:
    if index["i"] >= len(STEPS):
        print("[done] screenshots complete")
        QTimer.singleShot(300, app.quit)
        return
    name, js, delay = STEPS[index["i"]]
    index["i"] += 1

    def shot() -> None:
        capture(name)
        QTimer.singleShot(150, next_step)

    window.view.page().runJavaScript(js)
    QTimer.singleShot(delay, shot)


def poll_ready() -> None:
    attempts["n"] += 1

    def done(value) -> None:
        if value:
            print("[ready] UI bootstrapped")
            QTimer.singleShot(800, next_step)
            return
        if attempts["n"] > 60:
            print("[error] UI did not bootstrap in time; capturing current state")
            capture("boot-error")
            QTimer.singleShot(300, app.quit)
            return
        QTimer.singleShot(500, poll_ready)

    try:
        window.view.page().runJavaScript("!!(window.Mihrab && Mihrab.state && Mihrab.state.app && Mihrab.state.app.version)", done)
    except Exception as exc:  # page may still be loading
        print(f"[warn] poll failed: {exc}")
        QTimer.singleShot(500, poll_ready)


QTimer.singleShot(1200, poll_ready)
sys.exit(app.exec())
