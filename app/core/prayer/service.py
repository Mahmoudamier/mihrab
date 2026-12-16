"""Prayer schedule service: settings -> engine -> display/next-prayer models."""
from __future__ import annotations

import logging
from datetime import date as Date
from datetime import datetime, timedelta
from typing import Any

from PySide6.QtCore import QObject, Signal

from ..settings import Settings
from .engine import CalcParams, DayTimes, PrayerEngine
from .methods import ALL_KEYS, METHODS, OBLIGATORY, PRAYER_AR, PRAYER_EN

logger = logging.getLogger(__name__)


class PrayerService(QObject):
    changed = Signal()
    times_changed = Signal()

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self._cache: dict[str, DayTimes] = {}
        settings.changed.connect(self._on_settings)

    # ----------------------------------------------------------------- setup
    def _on_settings(self, key: str) -> None:
        if key in (
            "*", "location", "calc_method", "asr_method", "high_lat",
            "fajr_angle", "isha_angle", "isha_interval", "adjustments",
            "time_format", "hijri_adjust",
        ):
            self._cache.clear()
            self.changed.emit()
            self.times_changed.emit()

    @property
    def location(self) -> dict[str, Any]:
        loc = self.settings.get("location")
        return {
            "lat": float(loc.get("lat", 30.0444)),
            "lon": float(loc.get("lon", 31.2357)),
            "tz": loc.get("tz") or "Africa/Cairo",
            "city": loc.get("city", ""),
            "country": loc.get("country", ""),
        }

    def engine(self) -> PrayerEngine:
        loc = self.location
        return PrayerEngine(loc["lat"], loc["lon"], loc["tz"])

    def params(self, day: Date) -> CalcParams:
        s = self.settings
        engine = self.engine()
        return CalcParams(
            method=s.get("calc_method") or "EGYPT",
            asr=s.get("asr_method") or "standard",
            high_lat=s.get("high_lat") or "none",
            fajr_angle=s.get("fajr_angle"),
            isha_angle=s.get("isha_angle"),
            isha_interval=s.get("isha_interval"),
            adjustments=s.get("adjustments") or {},
            ramadan=engine.is_ramadan(day),
        )

    # ------------------------------------------------------------------ core
    def day(self, day: Date | None = None) -> DayTimes:
        day = day or datetime.now(self._tz()).date()
        key = day.isoformat()
        cached = self._cache.get(key)
        if cached:
            return cached
        result = self.engine().times(day, self.params(day))
        self._cache = {k: v for k, v in self._cache.items() if k >= (day - timedelta(days=2)).isoformat()}
        self._cache[key] = result
        return result

    def _tz(self):
        from zoneinfo import ZoneInfo

        return ZoneInfo(self.location["tz"])

    def now(self) -> datetime:
        return datetime.now(self._tz())

    def today(self) -> Date:
        return self.now().date()

    def _prayer_name(self, key: str, lang: str) -> str:
        return (PRAYER_AR if lang == "ar" else PRAYER_EN).get(key, key)

    # -------------------------------------------------------------- schedule
    def next_prayer(self, now: datetime | None = None) -> dict[str, Any]:
        now = now or self.now()
        tz = self._tz()
        today = self.day(now.date())
        tomorrow = self.day(now.date() + timedelta(days=1))
        yesterday = self.day(now.date() - timedelta(days=1))

        candidates: list[tuple[str, datetime, datetime]] = []
        all_days = [today, tomorrow]
        # previous prayer for progress
        prev_candidates: list[tuple[str, datetime]] = []
        for d in [yesterday, today, tomorrow]:
            for key in OBLIGATORY:
                if key in d.times:
                    prev_candidates.append((key, d.times[key]))
        for d in all_days:
            for key in OBLIGATORY:
                if key not in d.times:
                    continue
                at = d.times[key]
                if at <= now:
                    prev_candidates.append((key, at))
                    continue
                prev_at = self._previous_before(prev_candidates + [(key, at)], at)
                candidates.append((key, at, prev_at))
        if not candidates:
            return {}
        key, at, prev_at = candidates[0]
        total = max(1.0, (at - prev_at).total_seconds())
        elapsed = max(0.0, (now - prev_at).total_seconds())
        return {
            "key": key,
            "name": self._prayer_name(key, self.settings.get("language") or "ar"),
            "at": at.isoformat(),
            "prevAt": prev_at.isoformat(),
            "remaining": max(0, int((at - now).total_seconds())),
            "progress": min(1.0, max(0.0, elapsed / total)),
            "isTomorrow": at.date() > now.date(),
        }

    @staticmethod
    def _previous_before(items: list[tuple[str, datetime]], at: datetime) -> datetime:
        valid = [t for _, t in items if t < at]
        if valid:
            return max(valid)
        return at - timedelta(hours=6)

    def schedule(self, day: Date | None = None, now: datetime | None = None) -> dict[str, Any]:
        d = self.day(day)
        now = now or self.now()
        lang = self.settings.get("language") or "ar"
        nxt = self.next_prayer(now)
        entries = []
        for idx, key in enumerate(ALL_KEYS):
            at = d.times.get(key)
            if not at:
                continue
            if key == "sunrise":
                status = "past" if at <= now else "upcoming"
            else:
                status = "past" if at <= now else "upcoming"
                if nxt and nxt.get("key") == key and at.date() == now.date():
                    status = "next"
                elif nxt and nxt.get("key") == key:
                    status = "next"
            entries.append({
                "key": key,
                "name": self._prayer_name(key, lang),
                "nameAr": PRAYER_AR[key],
                "nameEn": PRAYER_EN[key],
                "at": at.isoformat(),
                "time": at.strftime("%H:%M"),
                "status": status,
                "isPrayer": key != "sunrise",
            })
        return {
            "date": d.date.isoformat(),
            "tz": d.tz,
            "method": d.method.id,
            "methodName": d.method.ar if lang == "ar" else d.method.en,
            "entries": entries,
            "next": nxt,
            "warnings": d.warnings,
        }

    def dashboard(self, now: datetime | None = None) -> dict[str, Any]:
        now = now or self.now()
        sched = self.schedule(now.date(), now)
        return {
            "schedule": sched,
            "location": self.location,
            "now": now.isoformat(),
        }

    def month(self, year: int, month: int) -> list[dict[str, Any]]:
        import calendar

        days = []
        for day in range(1, calendar.monthrange(year, month)[1] + 1):
            d = Date(year, month, day)
            t = self.day(d)
            days.append({
                "date": d.isoformat(),
                "fajr": t.times.get("fajr").strftime("%H:%M") if t.times.get("fajr") else "-",
                "sunrise": t.times.get("sunrise").strftime("%H:%M") if t.times.get("sunrise") else "-",
                "dhuhr": t.times.get("dhuhr").strftime("%H:%M") if t.times.get("dhuhr") else "-",
                "asr": t.times.get("asr").strftime("%H:%M") if t.times.get("asr") else "-",
                "maghrib": t.times.get("maghrib").strftime("%H:%M") if t.times.get("maghrib") else "-",
                "isha": t.times.get("isha").strftime("%H:%M") if t.times.get("isha") else "-",
            })
        return days

    def methods(self) -> list[dict[str, Any]]:
        return [
            {"id": m.id, "ar": m.ar, "en": m.en, "fajr": m.fajr,
             "isha": m.isha, "interval": m.isha_interval}
            for m in METHODS.values()
        ]

    def status_for(self, key: str, at: datetime, now: datetime | None = None) -> str:
        now = now or self.now()
        return "past" if at <= now else "upcoming"
