"""Background prayer/adhan scheduler.

Runs in the tray process, independent of window visibility. Prayer fires are
recorded in SQLite with a unique (date, prayer, kind) index so an adhan can
never be played twice for the same prayer, even across restarts.
"""
from __future__ import annotations

import json
import logging
from datetime import date as Date
from datetime import datetime, timedelta, timezone
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from .audio import AudioService
from .db import Database
from .notify import NotifyService
from .prayer.methods import OBLIGATORY, PRAYER_AR, PRAYER_EN
from .prayer.service import PrayerService
from .settings import Settings

logger = logging.getLogger(__name__)

TICK_MS = 5000
GRACE_SECONDS = 120
RESUME_GRACE_SECONDS = 600


class Scheduler(QObject):
    event = Signal(str, str)  # event name, JSON payload
    adhan_started = Signal(str)
    adhan_finished = Signal()
    logs_changed = Signal()

    def __init__(self, db: Database, settings: Settings, prayer: PrayerService,
                 audio: AudioService, notify: NotifyService):
        super().__init__()
        self.db = db
        self.settings = settings
        self.prayer = prayer
        self.audio = audio
        self.notify = notify
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self.tick)
        self._last_utc = datetime.now(timezone.utc)
        self._current_date: Date | None = None
        self._last_adhan_log_id: int | None = None
        self._last_adhan_prayer: str | None = None
        self.audio.failed.connect(self._on_audio_failed)
        self.audio.finished.connect(self._on_audio_finished)

    # ------------------------------------------------------------------ timer
    def start(self) -> None:
        self._current_date = self.prayer.today()
        self._last_utc = datetime.now(timezone.utc)
        self.timer.start()
        self.tick()
        logger.info("Scheduler started")

    def stop(self) -> None:
        self.timer.stop()

    def tick(self) -> None:
        try:
            self._tick()
        except Exception:
            logger.exception("Scheduler tick failed")

    def _tick(self) -> None:
        now_utc = datetime.now(timezone.utc)
        gap = (now_utc - self._last_utc).total_seconds()
        self._last_utc = now_utc
        resumed = gap > 120
        now = self.prayer.now()
        if resumed:
            logger.info("Resumed after %.0fs gap; recalculating schedule", gap)
            self.event.emit("resumed", json.dumps({"gap": gap}))

        if self._current_date != now.date():
            self._current_date = now.date()
            self.event.emit("date_changed", json.dumps({"date": now.date().isoformat()}))
            self._cleanup_old_logs()

        day = self.prayer.day(now.date())
        notifications = bool(self.settings.get("notifications_enabled"))
        before = int(self.settings.get("notify_before_minutes") or 0)
        lang = self.settings.get("language") or "ar"
        names = PRAYER_AR if lang == "ar" else PRAYER_EN

        for key in OBLIGATORY:
            at = day.times.get(key)
            if not at:
                continue
            late = (now - at).total_seconds()
            # ---- pre-prayer reminder
            if before > 0 and notifications and 0 <= (at - now).total_seconds() <= before * 60:
                if self._log_once(now.date(), key, "pre", at, "notified", f"{before} min"):
                    title = "اقترب موعد الصلاة" if lang == "ar" else "Prayer approaching"
                    body = (f"متبقٍ {before} دقيقة على صلاة {names[key]} — {at.strftime('%H:%M')}"
                            if lang == "ar" else
                            f"{before} minutes until {names[key]} — {at.strftime('%H:%M')}")
                    self.notify.toast(title, body)
                    self.audio.chime_play()
                    self.event.emit("pre_notification", json.dumps({"prayer": key, "at": at.isoformat()}))

            # ---- prayer time
            if late < 0:
                continue
            grace = RESUME_GRACE_SECONDS if resumed else GRACE_SECONDS
            if late <= grace:
                if self._already_logged(now.date(), key, "adhan"):
                    continue
                enabled = bool(self.settings.get("adhan_enabled")) and bool(
                    (self.settings.get("adhan_prayers") or {}).get(key, True)
                )
                if enabled:
                    if self.audio.mode == "preview" and self.audio.is_playing():
                        self.audio.stop()
                    result = self.audio.play_adhan(key)
                    if result.get("started"):
                        log_id = self._log(now.date(), key, "adhan", at, "started",
                                           result.get("file", ""))
                        self._last_adhan_log_id = log_id
                        self._last_adhan_prayer = key
                        self.adhan_started.emit(key)
                        self.event.emit("adhan_started", json.dumps({
                            "prayer": key, "name": names[key],
                            "file": result.get("file"), "at": at.isoformat(),
                        }))
                    else:
                        self._log(now.date(), key, "adhan", at, "failed",
                                  result.get("reason", "unknown"))
                        self.event.emit("adhan_failed", json.dumps({
                            "prayer": key, "reason": result.get("reason"),
                        }))
                else:
                    self._log(now.date(), key, "adhan", at, "disabled", "")
                if notifications:
                    title = "حان وقت الصلاة" if lang == "ar" else "Prayer time"
                    body = (f"حان الآن وقت صلاة {names[key]} — {at.strftime('%H:%M')}"
                            if lang == "ar" else
                            f"It is time for {names[key]} — {at.strftime('%H:%M')}")
                    self.notify.toast(title, body)
                    if not enabled:
                        self.audio.chime_play()
                self.logs_changed.emit()
            elif resumed and late <= 1800:
                if self._log_once(now.date(), key, "adhan", at, "missed",
                                  f"late {int(late)}s after resume"):
                    self.logs_changed.emit()

        # ---- azkar reminders
        self._azkar_reminders(day, now, lang, notifications)

        # ---- tray tooltip / ui tick
        nxt = self.prayer.next_prayer(now)
        if nxt:
            payload = dict(nxt)
            payload["nowIso"] = now.isoformat()
            self.event.emit("tick", json.dumps(payload))

    def _azkar_reminders(self, day, now: datetime, lang: str, notifications: bool) -> None:
        if not self.settings.get("azkar_reminders") or not notifications:
            return
        checks = [
            ("azkar_morning", day.times.get("fajr"), "أذكار الصباح", "Morning Azkar"),
            ("azkar_evening", day.times.get("asr"), "أذكار المساء", "Evening Azkar"),
        ]
        for kind, base, ar, en in checks:
            if not base:
                continue
            target = base + timedelta(minutes=30)
            if 0 <= (now - target).total_seconds() <= 120:
                if self._log_once(now.date(), kind, "reminder", target, "notified", ""):
                    self.notify.toast(
                        ar if lang == "ar" else en,
                        "حان وقت أذكارك اليومية" if lang == "ar" else "Time for your daily azkar",
                    )

    # ------------------------------------------------------------------- logs
    def _already_logged(self, day: Date, prayer: str, kind: str) -> bool:
        row = self.db.query_one(
            "SELECT id FROM adhan_log WHERE date=? AND prayer=? AND kind=?",
            (day.isoformat(), prayer, kind),
        )
        return row is not None

    def _log(self, day: Date, prayer: str, kind: str, at: datetime,
             status: str, detail: str = "") -> int:
        cur = self.db.execute(
            "INSERT OR IGNORE INTO adhan_log(date, prayer, kind, scheduled_at, fired_at, status, detail) "
            "VALUES(?,?,?,?,?,?,?)",
            (day.isoformat(), prayer, kind, at.isoformat(),
             datetime.now().isoformat(timespec="seconds"), status, detail),
        )
        return cur.lastrowid

    def _log_once(self, day: Date, prayer: str, kind: str, at: datetime,
                  status: str, detail: str = "") -> bool:
        cur = self.db.execute(
            "INSERT OR IGNORE INTO adhan_log(date, prayer, kind, scheduled_at, fired_at, status, detail) "
            "VALUES(?,?,?,?,?,?,?)",
            (day.isoformat(), prayer, kind, at.isoformat(),
             datetime.now().isoformat(timespec="seconds"), status, detail),
        )
        return cur.rowcount > 0

    def _cleanup_old_logs(self) -> None:
        cutoff = (Date.today() - timedelta(days=90)).isoformat()
        self.db.execute("DELETE FROM adhan_log WHERE date < ?", (cutoff,))

    def logs(self, limit: int = 60) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM adhan_log ORDER BY id DESC LIMIT ?", (limit,)
        )
        lang = self.settings.get("language") or "ar"
        return [{
            "id": r["id"], "date": r["date"], "prayer": r["prayer"],
            "prayerName": (PRAYER_AR if lang == "ar" else PRAYER_EN).get(r["prayer"], r["prayer"]),
            "kind": r["kind"], "scheduledAt": r["scheduled_at"],
            "firedAt": r["fired_at"], "status": r["status"], "detail": r["detail"],
        } for r in rows]

    # ------------------------------------------------------------------ audio
    def _on_audio_failed(self, message: str) -> None:
        if self._last_adhan_log_id:
            self.db.execute(
                "UPDATE adhan_log SET status='failed', detail=? WHERE id=?",
                (message[:300], self._last_adhan_log_id),
            )
            self.logs_changed.emit()
            self.event.emit("adhan_failed", json.dumps({"reason": message}))
        self._last_adhan_log_id = None

    def _on_audio_finished(self) -> None:
        self._last_adhan_log_id = None
        self.adhan_finished.emit()
        self.event.emit("adhan_finished", "{}")

    def test_adhan(self, prayer: str) -> dict[str, Any]:
        return self.audio.play_adhan(prayer)

    def stop_adhan(self) -> None:
        self.audio.stop()

    def next_tooltip(self) -> str:
        nxt = self.prayer.next_prayer()
        if not nxt:
            return "مِحراب"
        lang = self.settings.get("language") or "ar"
        names = PRAYER_AR if lang == "ar" else PRAYER_EN
        try:
            at = datetime.fromisoformat(nxt["at"])
            return f"{names[nxt['key']]} — {at.strftime('%H:%M')}"
        except Exception:
            return "مِحراب"
