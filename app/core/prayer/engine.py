"""Astronomical prayer-time engine (PrayTimes-compatible, dependency-free).

Times are computed from the actual solar position for the given date and
geographic coordinates, converted to the location's IANA timezone, so
daylight-saving transitions are handled by the platform tz database.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date as Date
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from .methods import ALL_KEYS, DEFAULT_METHOD, METHODS, OBLIGATORY, Method

DEG = math.pi / 180.0


def _sin(d: float) -> float:
    return math.sin(d * DEG)


def _cos(d: float) -> float:
    return math.cos(d * DEG)


def _tan(d: float) -> float:
    return math.tan(d * DEG)


def _arcsin(x: float) -> float:
    return math.degrees(math.asin(max(-1.0, min(1.0, x))))


def _arccos(x: float) -> float:
    return math.degrees(math.acos(max(-1.0, min(1.0, x))))


def _arctan2(y: float, x: float) -> float:
    return math.degrees(math.atan2(y, x))


def _arccot(x: float) -> float:
    if x == 0:
        return 90.0
    return math.degrees(math.atan(1.0 / x))


def _fix_angle(a: float) -> float:
    return a - 360.0 * math.floor(a / 360.0)


def _fix_hour(a: float) -> float:
    return a - 24.0 * math.floor(a / 24.0)


def julian_date(year: int, month: int, day: int) -> float:
    if month <= 2:
        year -= 1
        month += 12
    a = year // 100
    b = 2 - a + a // 4
    return (
        math.floor(365.25 * (year + 4716))
        + math.floor(30.6001 * (month + 1))
        + day
        + b
        - 1524.5
    )


def sun_position(jd: float) -> tuple[float, float]:
    """Return (declination, equation of time in hours)."""
    d = jd - 2451545.0
    g = _fix_angle(357.529 + 0.98560028 * d)
    q = _fix_angle(280.459 + 0.98564736 * d)
    l = _fix_angle(q + 1.915 * _sin(g) + 0.020 * _sin(2 * g))
    e = 23.439 - 0.00000036 * d
    ra = _fix_hour(_arctan2(_cos(e) * _sin(l), _cos(l)) / 15.0)
    decl = _arcsin(_sin(e) * _sin(l))
    eqt = q / 15.0 - ra
    if eqt > 12:
        eqt -= 24
    elif eqt < -12:
        eqt += 24
    return decl, eqt


@dataclass
class CalcParams:
    method: str = DEFAULT_METHOD
    asr: str = "standard"
    high_lat: str = "middle"
    fajr_angle: float | None = None
    isha_angle: float | None = None
    isha_interval: int | None = None
    adjustments: dict[str, int] = field(default_factory=dict)
    elevation: float = 0.0
    ramadan: bool = False


@dataclass
class DayTimes:
    date: Date
    times: dict[str, datetime]
    params: CalcParams
    tz: str
    method: Method
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "times": {k: v.isoformat() for k, v in self.times.items()},
            "tz": self.tz,
            "method": self.method.id,
            "warnings": self.warnings,
        }


class PrayerEngine:
    """Computes prayer times for a location and date."""

    def __init__(self, lat: float, lon: float, tz: str):
        self.lat = float(lat)
        self.lon = float(lon)
        self.tz = tz
        self.zone = ZoneInfo(tz)

    # ------------------------------------------------------------- primitive
    def _sun_angle_time(self, angle: float, jd: float, direction: str = "ccw") -> float:
        decl, eqt = sun_position(jd)
        noon = 12.0 - eqt - self.lon / 15.0
        cos_val = (-_sin(angle) - _sin(decl) * _sin(self.lat)) / (
            _cos(decl) * _cos(self.lat)
        )
        if cos_val > 1.0 or cos_val < -1.0:
            return float("nan")
        t = _arccos(cos_val) / 15.0
        return noon - t if direction == "ccw" else noon + t

    def _asr_time(self, factor: float, jd: float) -> float:
        decl, _ = sun_position(jd)
        angle = -_arccot(factor + _tan(abs(self.lat - decl)))
        return self._sun_angle_time(angle, jd, "cw")

    def _time_diff(self, a: float, b: float) -> float:
        return _fix_hour(a - b)

    def _adjust_hl(self, t: float, base: float, night: float, portion: float, ccw: bool) -> float:
        if math.isnan(t):
            return base - night * portion if ccw else base + night * portion
        # Distance from the reference (sunrise for Fajr, sunset for Isha)
        # travelling in the given direction around the 24h clock.
        distance = self._time_diff(base, t) if ccw else self._time_diff(t, base)
        if distance > night * portion:
            return base - night * portion if ccw else base + night * portion
        return t

    # ---------------------------------------------------------------- public
    def method_params(self) -> tuple[float, float | None, int | None]:
        method = METHODS.get(self.params.method, METHODS[DEFAULT_METHOD])
        fajr = self.params.fajr_angle if self.params.fajr_angle is not None else method.fajr
        isha_angle = self.params.isha_angle if self.params.isha_angle is not None else method.isha
        interval = self.params.isha_interval
        if interval is None:
            interval = method.isha_interval
            if method.ramadan_interval and self.params.ramadan:
                interval = method.ramadan_interval
        return float(fajr), (float(isha_angle) if isha_angle is not None else None), interval

    def times(self, day: Date, params: CalcParams | None = None) -> DayTimes:
        self.params = params or CalcParams()
        p = self.params
        method = METHODS.get(p.method, METHODS[DEFAULT_METHOD])
        fajr_angle, isha_angle, isha_interval = self.method_params()

        jd0 = julian_date(day.year, day.month, day.day)
        # Refine solar position around local solar noon.
        decl, eqt = sun_position(jd0)
        noon_utc = 12.0 - self.lon / 15.0 - eqt
        decl, eqt = sun_position(jd0 + noon_utc / 24.0)
        noon_utc = 12.0 - self.lon / 15.0 - eqt

        horizon = 0.833 + 0.0347 * math.sqrt(max(0.0, p.elevation))
        sunrise_utc = self._sun_angle_time(horizon, jd0 + noon_utc / 24.0)
        sunset_utc = self._sun_angle_time(horizon, jd0 + noon_utc / 24.0, "cw")
        fajr_utc = self._sun_angle_time(fajr_angle, jd0 + noon_utc / 24.0)
        asr_factor = 1.0 if p.asr == "standard" else 2.0
        asr_utc = self._asr_time(asr_factor, jd0 + noon_utc / 24.0)
        if isha_interval is not None:
            isha_utc = sunset_utc + isha_interval / 60.0
        elif isha_angle is not None:
            isha_utc = self._sun_angle_time(isha_angle, jd0 + noon_utc / 24.0, "cw")
        else:
            isha_utc = sunset_utc + 1.5

        warnings: list[str] = []

        # High latitude adjustment
        if p.high_lat in ("middle", "seventh", "angle"):
            night = self._time_diff(sunrise_utc, sunset_utc)
            if p.high_lat == "middle":
                f_part = i_part = 0.5
            elif p.high_lat == "seventh":
                f_part = i_part = 1.0 / 7.0
            else:
                f_part = fajr_angle / 60.0
                i_part = (isha_angle or 18.0) / 60.0
            fajr_utc = self._adjust_hl(fajr_utc, sunrise_utc, night, f_part, True)
            isha_utc = self._adjust_hl(isha_utc, sunset_utc, night, i_part, False)

        raw = {
            "fajr": fajr_utc,
            "sunrise": sunrise_utc,
            "dhuhr": noon_utc,
            "asr": asr_utc,
            "maghrib": sunset_utc,
            "isha": isha_utc,
        }

        midnight = datetime.combine(day, time(0, 0), tzinfo=timezone.utc)
        times: dict[str, datetime] = {}
        for key, hours in raw.items():
            if hours is None or math.isnan(hours):
                if key in OBLIGATORY:
                    warnings.append(f"{key}: تعذّر حساب الوقت في هذا التاريخ")
                continue
            dt = (midnight + timedelta(hours=hours)).astimezone(self.zone)
            adj = int(p.adjustments.get(key, 0) or 0)
            dt = dt + timedelta(minutes=adj)
            # Round to nearest minute (half up) in UTC for stability.
            utc_dt = dt.astimezone(timezone.utc)
            rounded = utc_dt.replace(second=0, microsecond=0)
            if utc_dt.second >= 30 or utc_dt.microsecond >= 500000:
                rounded += timedelta(minutes=1)
            dt = rounded.astimezone(self.zone)
            times[key] = dt

        # Ensure chronological order; if Maghrib >= Isha due to extreme latitude
        # or manual offset, keep user values but report.
        if "maghrib" in times and "isha" in times and times["isha"] <= times["maghrib"]:
            warnings.append("isha_after_maghrib")

        return DayTimes(day, times, p, self.tz, method, warnings)

    # ------------------------------------------------------------- helpers
    def is_ramadan(self, day: Date) -> bool:
        try:
            from hijridate import Gregorian

            return Gregorian(day.year, day.month, day.day).to_hijri().month == 9
        except Exception:
            return False

