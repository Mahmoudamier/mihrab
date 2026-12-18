"""Adhan audio library and playback (Qt Multimedia).

Output routing note: Windows switches the default playback device when
headphones are plugged in or removed, and Qt's QAudioOutput can stay bound to
the device it was created with. To avoid Adhan playing on the wrong device,
this service tracks the system default output device (event + short poll) and
re-binds the media player (and notification chime) whenever it changes, right
before playback starts and even in the middle of an Adhan. Users can also pin
a specific output device in Settings.
"""
from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer, QSoundEffect

from .db import Database
from .paths import AUDIO_DIR, BUILTIN_AUDIO_DIR
from .settings import Settings

logger = logging.getLogger(__name__)

ALLOWED = {".mp3", ".wav", ".ogg", ".oga", ".m4a", ".aac", ".flac", ".opus", ".wma"}
BUILTINS = [
    ("الأذان — تأذين هادئ", "adhan-default.mp3"),
    ("الأذان — صوت جميل", "adhan-beautiful.mp3"),
]
DEVICE_POLL_MS = 1500


def device_key(device: Any) -> str:
    """Stable string id for a QAudioDevice (empty for null/missing devices)."""
    if device is None:
        return ""
    try:
        if device.isNull():
            return ""
    except Exception:
        pass
    try:
        raw = device.id()
        if raw is None:
            return ""
        if isinstance(raw, (bytes, bytearray)):
            return bytes(raw).decode("utf-8", "replace")
        return bytes(raw).decode("utf-8", "replace")
    except Exception:
        return ""


def choose_output_device(devices: Any, preferred_id: str | None, default_device: Any = None) -> Any:
    """Choose which output device to use.

    Order of preference: an explicitly pinned device (if still connected), the
    system default output device, a device flagged as default, or the first
    available device. Returns ``None`` when there are no outputs at all.
    """
    devices = list(devices or [])
    preferred = str(preferred_id or "default").strip()
    if preferred not in ("", "default", "auto"):
        for dev in devices:
            if device_key(dev) == preferred:
                return dev
    if default_device is not None and device_key(default_device):
        return default_device
    for dev in devices:
        try:
            if dev.isDefault():
                return dev
        except Exception:
            continue
    return devices[0] if devices else None


class AudioService(QObject):
    playing_changed = Signal(bool)
    failed = Signal(str)
    finished = Signal()
    preview_started = Signal(str)
    preview_stopped = Signal()
    device_changed = Signal(str, str)  # device id, device name

    def __init__(self, db: Database, settings: Settings):
        super().__init__()
        self.db = db
        self.settings = settings
        self.player = QMediaPlayer(self)
        self.output = QAudioOutput(self)
        self.player.setAudioOutput(self.output)
        self.player.playbackStateChanged.connect(self._on_state)
        self.player.errorOccurred.connect(self._on_error)
        self.current_file: str | None = None
        self.mode: str | None = None  # 'adhan' | 'preview'
        self._last_error = ""
        self._switching = False
        self._active_device_id = ""

        self.chime = QSoundEffect(self)
        chime_path = BUILTIN_AUDIO_DIR / "notify.wav"
        if chime_path.exists():
            self.chime.setSource(QUrl.fromLocalFile(str(chime_path)))
            self.chime.setVolume(0.5)
        self._ensure_builtins()

        # Follow Windows' active output device (headphones, speakers, ...).
        self._media_devices = QMediaDevices(self)
        self._media_devices.audioOutputsChanged.connect(self._on_devices_changed)
        self._device_timer = QTimer(self)
        self._device_timer.setInterval(DEVICE_POLL_MS)
        self._device_timer.timeout.connect(self._follow_output_device)
        self._device_timer.start()
        self._follow_output_device(force=True)

    # ------------------------------------------------------------------ setup
    def _ensure_builtins(self) -> None:
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        for name, filename in BUILTINS:
            src = BUILTIN_AUDIO_DIR / filename
            if not src.exists():
                continue
            dest = AUDIO_DIR / filename
            if not dest.exists():
                shutil.copy2(src, dest)
            row = self.db.query_one("SELECT id FROM adhan_files WHERE filename=?", (filename,))
            if not row:
                cur = self.db.execute(
                    "INSERT INTO adhan_files(name, filename, builtin, created_at) VALUES(?,?,1,?)",
                    (name, filename, datetime.now().isoformat(timespec="seconds")),
                )
                file_id = cur.lastrowid
            else:
                file_id = row["id"]
            if not self.settings.get("adhan_default_id"):
                self.settings.set("adhan_default_id", file_id, emit=False)

    # ------------------------------------------------------------- audio output
    def devices(self) -> list[dict[str, Any]]:
        """Available output devices for the settings UI."""
        out: list[dict[str, Any]] = []
        try:
            devices = self._media_devices.audioOutputs()
            default = self._media_devices.defaultAudioOutput()
        except Exception:
            logger.exception("Could not enumerate audio output devices")
            return out
        default_id = device_key(default)
        active_id = self._active_device_id or device_key(self.output.device())
        for dev in devices:
            did = device_key(dev)
            if not did:
                continue
            try:
                is_default = did == default_id or bool(dev.isDefault())
                name = dev.description() or did
            except Exception:
                continue
            out.append({
                "id": did,
                "name": name,
                "isDefault": is_default,
                "isActive": did == active_id,
            })
        return out

    def active_device_name(self) -> str:
        try:
            dev = self.output.device()
            if dev is not None and not dev.isNull():
                return dev.description() or ""
        except Exception:
            pass
        return ""

    def active_device_id(self) -> str:
        return self._active_device_id

    def _desired_device(self):
        try:
            devices = self._media_devices.audioOutputs()
            default = self._media_devices.defaultAudioOutput()
        except Exception:
            logger.exception("Could not query audio output devices")
            return None
        preferred = self.settings.get("audio_output_device") or "default"
        return choose_output_device(devices, preferred, default)

    def _on_devices_changed(self, *args) -> None:
        # Let Qt finish updating the device list before re-binding.
        QTimer.singleShot(0, self._follow_output_device)

    def apply_output_setting(self) -> None:
        """Re-apply routing immediately after the user changes the setting."""
        self._follow_output_device(force=True)

    def refresh_devices(self) -> None:
        self._follow_output_device()

    def _follow_output_device(self, force: bool = False) -> None:
        device = self._desired_device()
        if device is None:
            return
        new_id = device_key(device)
        if not new_id:
            return
        current_id = self._active_device_id or device_key(self.output.device())
        if new_id == current_id:
            self._active_device_id = new_id
            if force:
                try:
                    self.chime.setAudioDevice(device)
                except Exception:
                    logger.debug("Could not route chime to output device", exc_info=True)
            return
        self._switch_output_device(device)

    def _switch_output_device(self, device) -> None:
        was_playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        pos = self.player.position() if was_playing else 0
        self._switching = True
        try:
            self.output.setDevice(device)
            self._active_device_id = device_key(device)
            try:
                self.chime.setAudioDevice(device)
            except Exception:
                logger.debug("Could not route chime to new output device", exc_info=True)
            name = device.description() or "unknown"
            logger.info("Audio output routed to: %s (%s)", name, self._active_device_id)
            self.device_changed.emit(self._active_device_id, name)
        except Exception:
            logger.exception("Could not switch audio output device")
            self._switching = False
            return

        if was_playing and self.mode in ("adhan", "preview"):
            # Some backends reset the player when the sink changes; resume
            # from the previous position on the new device.
            def resume() -> None:
                try:
                    if self.mode not in ("adhan", "preview"):
                        return
                    if self.player.position() < max(0, pos - 1500):
                        self.player.setPosition(pos)
                    if self.player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
                        self.player.play()
                except Exception:
                    logger.exception("Could not resume playback after switching audio device")
                finally:
                    self._switching = False

            QTimer.singleShot(200, resume)
        else:
            self._switching = False

    # ------------------------------------------------------------------ library
    def files(self) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM adhan_files ORDER BY builtin DESC, name")
        default_id = self.settings.get("adhan_default_id")
        out = []
        for r in rows:
            path = AUDIO_DIR / r["filename"]
            out.append({
                "id": r["id"], "name": r["name"], "filename": r["filename"],
                "builtin": bool(r["builtin"]), "exists": path.exists(),
                "size": path.stat().st_size if path.exists() else 0,
                "isDefault": r["id"] == default_id,
            })
        return out

    def file_path(self, file_id: int) -> Path | None:
        row = self.db.query_one("SELECT filename FROM adhan_files WHERE id=?", (file_id,))
        if not row:
            return None
        p = AUDIO_DIR / row["filename"]
        return p if p.exists() else None

    def import_file(self, source: str, name: str | None = None) -> dict[str, Any]:
        src = Path(source)
        if not src.exists() or not src.is_file():
            raise ValueError("الملف غير موجود")
        if src.suffix.lower() not in ALLOWED:
            raise ValueError("صيغة الملف غير مدعومة")
        if src.stat().st_size == 0:
            raise ValueError("الملف فارغ")
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        safe = "".join(ch for ch in src.stem if ch.isalnum() or ch in " -_()")[:60].strip() or "adhan"
        filename = f"{safe}-{int(datetime.now().timestamp())}{src.suffix.lower()}"
        dest = AUDIO_DIR / filename
        shutil.copy2(src, dest)
        display = (name or src.stem).strip()[:80] or src.stem
        cur = self.db.execute(
            "INSERT INTO adhan_files(name, filename, builtin, created_at) VALUES(?,?,0,?)",
            (display, filename, datetime.now().isoformat(timespec="seconds")),
        )
        return {"id": cur.lastrowid, "name": display, "filename": filename}

    def rename(self, file_id: int, name: str) -> dict[str, Any]:
        name = (name or "").strip()
        if not name:
            raise ValueError("الاسم مطلوب")
        self.db.execute("UPDATE adhan_files SET name=? WHERE id=?", (name[:80], file_id))
        return {"ok": True}

    def delete(self, file_id: int) -> dict[str, Any]:
        row = self.db.query_one("SELECT * FROM adhan_files WHERE id=?", (file_id,))
        if not row:
            raise ValueError("الملف غير موجود")
        if row["builtin"]:
            raise ValueError("لا يمكن حذف الملفات المدمجة")
        self.db.execute("DELETE FROM adhan_files WHERE id=?", (file_id,))
        try:
            (AUDIO_DIR / row["filename"]).unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not delete audio file %s", row["filename"])
        # clean assignments
        amap = self.settings.get("adhan_map") or {}
        changed = False
        for p, v in list(amap.items()):
            if str(v) == str(file_id):
                amap[p] = "default"
                changed = True
        if changed:
            self.settings.set("adhan_map", amap)
        if str(self.settings.get("adhan_default_id")) == str(file_id):
            first = self.db.query_one("SELECT id FROM adhan_files ORDER BY builtin DESC, id LIMIT 1")
            self.settings.set("adhan_default_id", first["id"] if first else None)
        return {"ok": True}

    def resolve_for_prayer(self, prayer: str) -> tuple[int | None, str]:
        amap = self.settings.get("adhan_map") or {}
        choice = str(amap.get(prayer, "default"))
        if choice == "none":
            return None, "none"
        if choice not in ("default", ""):
            try:
                fid = int(choice)
                if self.file_path(fid):
                    return fid, "custom"
            except (TypeError, ValueError):
                pass
        default = self.settings.get("adhan_default_id")
        if default and self.file_path(int(default)):
            return int(default), "default"
        row = self.db.query_one("SELECT id FROM adhan_files ORDER BY builtin DESC, id LIMIT 1")
        if row and self.file_path(row["id"]):
            return row["id"], "fallback"
        return None, "missing"

    # ------------------------------------------------------------------ playback
    def volume_for(self, prayer: str | None = None) -> int:
        if prayer:
            vols = self.settings.get("adhan_volume_by_prayer") or {}
            if prayer in vols:
                return int(vols[prayer])
        return int(self.settings.get("adhan_volume") or 80)

    def play_adhan(self, prayer: str) -> dict[str, Any]:
        # Route to the device that is active *now* (e.g. headphones just plugged in).
        self._follow_output_device()
        if self.player.playbackState() != QMediaPlayer.PlaybackState.StoppedState:
            self.player.stop()
        file_id, source = self.resolve_for_prayer(prayer)
        if not file_id:
            self.failed.emit("لا يوجد ملف أذان محدد")
            return {"started": False, "reason": "no_file", "source": source}
        path = self.file_path(file_id)
        if not path:
            self.failed.emit("ملف الأذان غير موجود على القرص")
            return {"started": False, "reason": "missing_file", "source": source}
        self.current_file = str(path)
        self.mode = "adhan"
        self._last_error = ""
        self.output.setVolume(max(0.0, min(1.0, self.volume_for(prayer) / 100.0)))
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.player.play()
        logger.info(
            "Adhan playback initiated for %s (%s) on %s",
            prayer, path.name, self.active_device_name() or "default output",
        )
        return {"started": True, "file": path.name, "fileId": file_id, "source": source}

    def preview(self, file_id: int) -> dict[str, Any]:
        path = self.file_path(file_id)
        if not path:
            raise ValueError("ملف الأذان غير موجود")
        self.stop()
        self._follow_output_device()
        self.current_file = str(path)
        self.mode = "preview"
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.output.setVolume(max(0.0, min(1.0, int(self.settings.get("adhan_volume") or 80) / 100.0)))
        self.player.play()
        self.preview_started.emit(path.name)
        return {"started": True, "file": path.name}

    def stop(self) -> None:
        was = self.player.playbackState() != QMediaPlayer.PlaybackState.StoppedState
        self.player.stop()
        self.mode = None
        if was:
            self.preview_stopped.emit()

    def chime_play(self) -> None:
        if self.settings.get("notification_sound"):
            try:
                self._follow_output_device()
                self.chime.play()
            except Exception:
                logger.exception("Chime failed")

    def is_playing(self) -> bool:
        return self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    # ------------------------------------------------------------------ events
    def _on_state(self, state) -> None:
        if self._switching and state == QMediaPlayer.PlaybackState.StoppedState:
            return
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.playing_changed.emit(playing)
        if state == QMediaPlayer.PlaybackState.StoppedState and self.current_file:
            self.finished.emit()

    def _on_error(self, error, message: str) -> None:
        if error == QMediaPlayer.Error.NoError:
            return
        self._last_error = message or str(error)
        logger.error("Audio error: %s", self._last_error)
        self.failed.emit(self._last_error)
