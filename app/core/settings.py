"""Typed application settings persisted as JSON in SQLite."""
from __future__ import annotations

import copy
import json
import logging
from typing import Any

from PySide6.QtCore import QObject, Signal

from .db import Database

logger = logging.getLogger(__name__)

PRAYERS = ("fajr", "dhuhr", "asr", "maghrib", "isha")

DEFAULTS: dict[str, Any] = {
    "language": "ar",
    "theme": "system",
    "start_with_windows": False,
    "minimize_to_tray": True,
    "start_minimized": False,
    "show_tray_notifications": True,
    "notifications_enabled": True,
    "notify_before_minutes": 10,
    "notification_sound": True,
    "location": {
        "id": 360630,
        "city": "القاهرة",
        "cityEn": "Cairo",
        "country": "مصر",
        "countryEn": "Egypt",
        "cc": "EG",
        "lat": 30.0444,
        "lon": 31.2357,
        "tz": "Africa/Cairo",
    },
    "calc_method": "EGYPT",
    "asr_method": "standard",
    "high_lat": "middle",
    "fajr_angle": None,
    "isha_angle": None,
    "isha_interval": None,
    "adjustments": {
        "fajr": 0, "sunrise": 0, "dhuhr": 0,
        "asr": 0, "maghrib": 0, "isha": 0,
    },
    "time_format": "12",
    "hijri_adjust": 0,
    "adhan_enabled": True,
    "adhan_prayers": {p: True for p in PRAYERS},
    "adhan_volume": 80,
    "adhan_volume_by_prayer": {p: 80 for p in PRAYERS},
    "adhan_default_id": None,
    "adhan_map": {p: "default" for p in PRAYERS},
    "location_source": "manual",
    "location_auto_at": None,
    "floating_widget": False,
    "floating_always_on_top": True,
    "floating_pos": None,
    "floating_show_prayer": True,
    "floating_show_hijri": True,
    "floating_show_event": True,
    "floating_event": "auto",
    "audio_output_device": "default",
    "update_check_auto": True,
    "update_last_check": None,
    "update_postponed": None,
    "tasbeeh_sound": True,
    "tasbeeh_target": 33,
    "tasbeeh_last_dhikr": "سُبْحَانَ اللَّهِ",
    "azkar_reminders": False,
    "first_run": True,
}


def _merge(base: Any, override: Any) -> Any:
    if isinstance(base, dict) and isinstance(override, dict):
        out = copy.deepcopy(base)
        for k, v in override.items():
            out[k] = _merge(base.get(k), v) if k in base else v
        return out
    return override


class Settings(QObject):
    changed = Signal(str)

    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self._cache: dict[str, Any] = copy.deepcopy(DEFAULTS)
        self._load()

    def _load(self) -> None:
        try:
            rows = self.db.query("SELECT key, value FROM settings")
        except Exception:
            logger.exception("Failed to load settings")
            return
        for row in rows:
            try:
                value = json.loads(row["value"])
            except (TypeError, json.JSONDecodeError):
                continue
            self._cache[row["key"]] = _merge(DEFAULTS.get(row["key"]), value)

    def get(self, key: str, default: Any = None) -> Any:
        return copy.deepcopy(self._cache.get(key, DEFAULTS.get(key, default)))

    def set(self, key: str, value: Any, *, emit: bool = True) -> None:
        self._cache[key] = value
        try:
            self.db.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value, ensure_ascii=False)),
            )
        except Exception:
            logger.exception("Failed to save setting %s", key)
        if emit:
            self.changed.emit(key)

    def update(self, values: dict[str, Any]) -> None:
        for k, v in values.items():
            self.set(k, v, emit=False)
        if values:
            self.changed.emit("*")

    def all(self) -> dict[str, Any]:
        return copy.deepcopy(self._cache)

    def reset(self) -> None:
        self.db.execute("DELETE FROM settings")
        self._cache = copy.deepcopy(DEFAULTS)
        self.changed.emit("*")

