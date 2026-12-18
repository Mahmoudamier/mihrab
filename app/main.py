"""Mihrab — application entry point."""
from __future__ import annotations

import argparse
import ctypes
import logging
import os
import sys
from datetime import date
from logging.handlers import RotatingFileHandler
from pathlib import Path

if not getattr(sys, "frozen", False):
    # Allow `python app/main.py` from the project root (dev runs, autostart
    # entries and relaunch after restore) to import the `app` package.
    _ROOT = str(Path(__file__).resolve().parents[1])
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)

from PySide6.QtCore import QCoreApplication, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from app.core.audio import AudioService
from app.core.azkar import AzkarService
from app.core.backup import BackupService
from app.core.db import Database
from app.core.notify import NotifyService
from app.core.paths import (
    APP_NAME, APP_VERSION, DB_PATH, FONTS_DIR, ICON_PATH, LOG_PATH, USER_HOME,
    ensure_dirs,
)
from app.core.prayer.service import PrayerService
from app.core.scheduler import Scheduler
from app.core.settings import Settings
from app.core.tasbeeh import TasbeehService
from app.core.updates import UpdateService
from app.ui.bridge import Bridge
from app.ui.tray import Tray
from app.ui.widget import FloatingWidget
from app.ui.window import MainWindow

logger = logging.getLogger(__name__)


def setup_logging() -> None:
    ensure_dirs()
    handler = RotatingFileHandler(str(LOG_PATH), maxBytes=1_500_000, backupCount=3, encoding="utf-8")
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    handler.setFormatter(formatter)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    if sys.stderr:
        console = logging.StreamHandler()
        console.setFormatter(formatter)
        root.addHandler(console)


def set_windows_app_id() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Mihrab.Prayer.Desktop.1")
    except Exception:
        pass


# Kept alive for the lifetime of the process. The installer's AppMutex entry
# uses the same name so a manual install/update can detect the running app.
_INSTANCE_MUTEX = None


def hold_instance_mutex() -> None:
    global _INSTANCE_MUTEX
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        _INSTANCE_MUTEX = kernel32.CreateMutexW(None, False, "Mihrab.App.SingleInstance")
    except Exception:
        logger.exception("Could not create the single-instance mutex")


def already_running() -> bool:
    socket = QLocalSocket()
    socket.connectToServer("Mihrab.SingleInstance")
    if socket.waitForConnected(250):
        socket.write(b"show")
        socket.flush()
        socket.waitForBytesWritten(200)
        socket.disconnectFromServer()
        return True
    return False


def start_single_instance_server(on_show) -> QLocalServer:
    QLocalServer.removeServer("Mihrab.SingleInstance")
    server = QLocalServer()
    server.listen("Mihrab.SingleInstance")

    def _new_connection():
        while server.hasPendingConnections():
            conn = server.nextPendingConnection()
            conn.readyRead.connect(lambda: (conn.readAll(), on_show()))
            conn.disconnected.connect(conn.deleteLater)

    server.newConnection.connect(_new_connection)
    return server


def main() -> int:
    setup_logging()
    set_windows_app_id()
    logger.info("Starting Mihrab %s (frozen=%s)", APP_VERSION, getattr(sys, "frozen", False))

    parser = argparse.ArgumentParser()
    parser.add_argument("--minimized", action="store_true")
    parser.add_argument("--show", action="store_true")
    args, _ = parser.parse_known_args()

    QCoreApplication.setApplicationName(APP_NAME)
    QCoreApplication.setOrganizationName("Mihrab")
    QCoreApplication.setApplicationVersion(APP_VERSION)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(str(ICON_PATH)) if ICON_PATH.exists() else QIcon())

    for font_file in FONTS_DIR.glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font_file))
    app.setFont(QFont("IBM Plex Sans Arabic", 10))

    if already_running():
        logger.info("Another instance is running; asking it to show")
        return 0

    hold_instance_mutex()
    ensure_dirs()
    db = Database(DB_PATH)
    settings = Settings(db)
    prayer = PrayerService(settings)
    azkar = AzkarService(db, settings)
    tasbeeh = TasbeehService(db, settings)
    audio = AudioService(db, settings)
    backup = BackupService(db)
    updates = UpdateService(settings)

    ctx = {
        "db": db, "settings": settings, "prayer": prayer,
        "azkar": azkar, "tasbeeh": tasbeeh,
        "audio": audio, "backup": backup, "updates": updates,
    }
    window = MainWindow(ctx)
    ctx["window"] = window
    ctx["host"] = window
    tray = Tray(window)
    notify = NotifyService(tray.tray, settings)
    ctx["notify"] = notify
    scheduler = Scheduler(db, settings, prayer, audio, notify)
    ctx["scheduler"] = scheduler
    bridge = Bridge(ctx)
    window.attach(bridge)
    widget = FloatingWidget(ctx)
    ctx["widget"] = widget
    tray.bind(scheduler, audio)

    # ---- connect backend events to the UI
    scheduler.event.connect(bridge.event.emit)
    scheduler.adhan_started.connect(lambda p: bridge.push("adhan_started", {"prayer": p}))
    scheduler.adhan_finished.connect(lambda: bridge.push("adhan_finished", {}))
    scheduler.logs_changed.connect(lambda: bridge.push("logs_changed", {}))
    audio.playing_changed.connect(lambda playing: bridge.push("playing", {"playing": playing}))
    audio.failed.connect(lambda msg: bridge.push("audio_error", {"message": msg}))
    audio.preview_started.connect(lambda name: bridge.push("preview", {"playing": True, "file": name}))
    audio.preview_stopped.connect(lambda: bridge.push("preview", {"playing": False}))
    audio.device_changed.connect(lambda did, name: bridge.push("audio_device", {"id": did, "name": name}))
    settings.changed.connect(lambda key: bridge.push("setting_changed", {"key": key}))
    prayer.times_changed.connect(lambda: bridge.push("times_changed", {}))
    notify.clicked.connect(window.show_window)

    def on_update_message(title: str, body: str) -> None:
        if not body:
            return
        if settings.get("show_tray_notifications"):
            tray.showMessage(title, body, 8000)
        bridge.push("update_message", {"title": title, "body": body})

    updates.message.connect(on_update_message)

    server = start_single_instance_server(window.show_window)
    scheduler.start()

    minimized = args.minimized or bool(settings.get("start_minimized"))
    if args.show:
        minimized = False
    if not minimized:
        window.show_window()
    else:
        logger.info("Starting minimized to tray")
        tray.show()

    if settings.get("floating_widget"):
        QTimer.singleShot(600, widget.show_widget)

    # ---- daily automatic database backup (kept local, last 5)
    def daily_backup():
        try:
            backup_dir = USER_HOME / "backups"
            today = date.today().isoformat()
            existing = [p for p in backup_dir.glob("mihrab-backup-*.zip") if today in p.name]
            if not existing:
                backup.auto_backup()
        except Exception:
            logger.exception("Auto backup failed")

    QTimer.singleShot(8000, daily_backup)

    # ---- update checks (24h, quiet, offline safe)
    QTimer.singleShot(20000, updates.maybe_auto_check)
    update_timer = QTimer(app)
    update_timer.setInterval(30 * 60 * 1000)
    update_timer.timeout.connect(updates.maybe_auto_check)
    update_timer.start()

    def cleanup():
        logger.info("Shutting down")
        try:
            scheduler.stop()
            audio.stop()
        except Exception:
            pass
        try:
            db.close()
        except Exception:
            pass
        # An approved update is launched only now that the app has closed its
        # windows and database, so the installer can replace files safely.
        try:
            updates.launch_pending()
        except Exception:
            logger.exception("Could not launch the pending update installer")

    app.aboutToQuit.connect(cleanup)
    exit_code = app.exec()
    server.close()
    logger.info("Exit code %s", exit_code)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
