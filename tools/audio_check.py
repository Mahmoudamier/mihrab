"""Quick playback-transition check (dev only)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from app.core.audio import AudioService
from app.core.db import Database
from app.core.paths import DB_PATH, ensure_dirs
from app.core.settings import Settings

ensure_dirs()
app = QApplication(sys.argv[:1])
db = Database(DB_PATH)
settings = Settings(db)
audio = AudioService(db, settings)
fid = settings.get("adhan_default_id")
print("default id", fid, "playing", audio.is_playing(), "state", audio.player.playbackState())
print("play", audio.play_adhan("fajr"))
steps = []


def check(label):
    print(label, "is_playing", audio.is_playing(), "state", audio.player.playbackState(), "mode", audio.mode)


def later():
    check("after 1s")
    audio.stop()
    check("right after stop")
    QTimer.singleShot(1200, final)


def final():
    check("1.2s after stop")
    audio.stop()
    db.close()
    app.quit()


QTimer.singleShot(1000, later)
sys.exit(app.exec())
