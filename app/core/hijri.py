"""Hijri calendar service built on the Umm al-Qura dataset (hijridate)."""
from __future__ import annotations

from datetime import date as Date
from datetime import timedelta
from typing import Any

from hijridate import Gregorian, Hijri

MONTHS_AR = [
    "محرم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى", "جمادى الآخرة",
    "رجب", "شعبان", "رمضان", "شوال", "ذو القعدة", "ذو الحجة",
]
MONTHS_EN = [
    "Muharram", "Safar", "Rabi' al-Awwal", "Rabi' al-Thani", "Jumada al-Ula",
    "Jumada al-Akhirah", "Rajab", "Sha'ban", "Ramadan", "Shawwal",
    "Dhu al-Qi'dah", "Dhu al-Hijjah",
]
WEEKDAYS_AR = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
WEEKDAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# Key Islamic dates used by the floating widget's event countdown. These are
# shown as calendar dates only (no religious rulings or formulas are implied).
EVENTS: list[dict[str, Any]] = [
    {"key": "hijri_new_year", "month": 1, "day": 1, "ar": "بداية السنة الهجرية", "en": "Hijri New Year"},
    {"key": "ashura", "month": 1, "day": 10, "ar": "يوم عاشوراء", "en": "Day of Ashura"},
    {"key": "mawlid", "month": 3, "day": 12, "ar": "المولد النبوي", "en": "Mawlid"},
    {"key": "isra_miraj", "month": 7, "day": 27, "ar": "الإسراء والمعراج", "en": "Isra and Mi'raj"},
    {"key": "ramadan", "month": 9, "day": 1, "ar": "شهر رمضان", "en": "Ramadan"},
    {"key": "laylat_qadr", "month": 9, "day": 27, "ar": "ليلة القدر (مرجّحة)", "en": "Laylat al-Qadr (likely)"},
    {"key": "eid_fitr", "month": 10, "day": 1, "ar": "عيد الفطر", "en": "Eid al-Fitr"},
    {"key": "arafah", "month": 12, "day": 9, "ar": "يوم عرفة", "en": "Day of Arafah"},
    {"key": "eid_adha", "month": 12, "day": 10, "ar": "عيد الأضحى", "en": "Eid al-Adha"},
]
EVENT_KEYS = tuple(e["key"] for e in EVENTS)

OCCASIONS: dict[tuple[int, int], dict[str, Any]] = {
    (1, 1): {"ar": "بداية السنة الهجرية", "en": "Hijri New Year", "kind": "occasion"},
    (1, 10): {"ar": "يوم عاشوراء", "en": "Day of Ashura", "kind": "occasion"},
    (3, 12): {"ar": "المولد النبوي (تاريخ فقط)", "en": "Mawlid (date only)",
              "kind": "date", "noteAr": "يُعرض كتاريخ فقط دون افتراض حكم أو صيغة احتفال.",
              "noteEn": "Shown as a calendar date only, without assuming any ruling or practice."},
    (7, 27): {"ar": "الإسراء والمعراج", "en": "Isra and Mi'raj", "kind": "occasion"},
    (9, 1): {"ar": "بداية شهر رمضان", "en": "Beginning of Ramadan", "kind": "occasion"},
    (9, 27): {"ar": "ليلة القدر (مرجّحة)", "en": "Laylat al-Qadr (likely)",
              "kind": "occasion", "noteAr": "تُلتمس في العشر الأواخر، والليلة السابعة والعشرون أرجى.",
              "noteEn": "Sought in the last ten nights; the 27th is the most likely."},
    (10, 1): {"ar": "عيد الفطر", "en": "Eid al-Fitr", "kind": "eid"},
    (12, 1): {"ar": "بداية ذي الحجة", "en": "Beginning of Dhu al-Hijjah", "kind": "occasion"},
    (12, 9): {"ar": "يوم عرفة", "en": "Day of Arafah", "kind": "occasion"},
    (12, 10): {"ar": "عيد الأضحى", "en": "Eid al-Adha", "kind": "eid"},
    (12, 11): {"ar": "أيام التشريق", "en": "Days of Tashreeq", "kind": "info"},
    (12, 12): {"ar": "أيام التشريق", "en": "Days of Tashreeq", "kind": "info"},
    (12, 13): {"ar": "أيام التشريق", "en": "Days of Tashreeq", "kind": "info"},
}


class HijriService:
    def __init__(self, adjust_provider):
        self.adjust_provider = adjust_provider

    @property
    def adjust(self) -> int:
        try:
            return int(self.adjust_provider() or 0)
        except Exception:
            return 0

    def from_gregorian(self, d: Date) -> Hijri:
        return Gregorian(d.year, d.month, d.day).to_hijri()

    def today(self, d: Date | None = None) -> dict[str, Any]:
        d = d or Date.today()
        h = self.from_gregorian(d + timedelta(days=self.adjust))
        nxt = self.from_gregorian(d + timedelta(days=self.adjust + 1))
        return {
            "date": d.isoformat(),
            "day": h.day,
            "month": h.month,
            "year": h.year,
            "monthAr": MONTHS_AR[h.month - 1],
            "monthEn": MONTHS_EN[h.month - 1],
            "weekdayAr": WEEKDAYS_AR[d.weekday()],
            "weekdayEn": WEEKDAYS_EN[d.weekday()],
            "formattedAr": f"{h.day} {MONTHS_AR[h.month - 1]} {h.year} هـ",
            "formattedEn": f"{h.day} {MONTHS_EN[h.month - 1]} {h.year} AH",
            "adjust": self.adjust,
            "tomorrowAr": f"{nxt.day} {MONTHS_AR[nxt.month - 1]}",
        }

    def month_length(self, hy: int, hm: int) -> int:
        return Hijri(hy, hm, 1).month_length()

    def month(self, hy: int, hm: int, lang: str = "ar") -> dict[str, Any]:
        adjust = self.adjust
        start_raw = Hijri(hy, hm, 1).to_gregorian()
        start = Date(start_raw.year, start_raw.month, start_raw.day) - timedelta(days=adjust)
        length = self.month_length(hy, hm)
        today = Date.today()
        days = []
        for i in range(length):
            g = start + timedelta(days=i)
            hd = i + 1
            occ = OCCASIONS.get((hm, hd))
            days.append({
                "hijriDay": hd,
                "gregorian": g.isoformat(),
                "gDay": g.day,
                "gMonth": g.month,
                "weekday": g.weekday(),
                "isToday": g == today,
                "isFriday": g.weekday() == 4,
                "occasion": (occ["ar"] if lang == "ar" else occ["en"]) if occ else None,
                "kind": occ["kind"] if occ else None,
            })
        # leading blanks for weekday alignment (Arabic week starts Monday)
        leading = start.weekday()
        prev_len = self.month_length(hy - 1, 12) if hm == 1 else self.month_length(hy, hm - 1)
        prev_start = (Hijri(hy - 1, 12, 1) if hm == 1 else Hijri(hy, hm - 1, 1)).to_gregorian()
        prev_start_d = Date(prev_start.year, prev_start.month, prev_start.day) - timedelta(days=adjust)
        trailing = (7 - (leading + length) % 7) % 7
        back = []
        for k in range(leading):
            g = start - timedelta(days=leading - k)
            hd = prev_len - leading + k + 1
            back.append({"hijriDay": hd, "gregorian": g.isoformat(), "gDay": g.day,
                         "weekday": g.weekday(), "outside": True, "isToday": g == today})
        fwd = []
        for k in range(trailing):
            g = start + timedelta(days=length + k)
            fwd.append({"hijriDay": k + 1, "gregorian": g.isoformat(), "gDay": g.day,
                        "weekday": g.weekday(), "outside": True, "isToday": g == today})
        occasions = self.occasions(hy, hm, start, length, lang)
        return {
            "year": hy,
            "month": hm,
            "monthAr": MONTHS_AR[hm - 1],
            "monthEn": MONTHS_EN[hm - 1],
            "length": length,
            "start": start.isoformat(),
            "days": days,
            "leading": back,
            "trailing": fwd,
            "occasions": occasions,
            "weekdays": WEEKDAYS_AR if lang == "ar" else WEEKDAYS_EN,
            "today": self.today(),
            "adjust": adjust,
        }

    def occasions(self, hy, hm, start, length, lang="ar") -> list[dict[str, Any]]:
        out = []
        for (m, d), occ in OCCASIONS.items():
            if m != hm or d > length:
                continue
            g = start + timedelta(days=d - 1)
            out.append({
                "day": d,
                "gregorian": g.isoformat(),
                "ar": occ["ar"], "en": occ["en"],
                "kind": occ["kind"],
                "noteAr": occ.get("noteAr"), "noteEn": occ.get("noteEn"),
            })
        return out

    def year_months(self, hy: int) -> list[dict[str, Any]]:
        out = []
        for m in range(1, 13):
            start_raw = Hijri(hy, m, 1).to_gregorian()
            out.append({
                "month": m,
                "ar": MONTHS_AR[m - 1], "en": MONTHS_EN[m - 1],
                "start": start_raw.isoformat(),
                "length": self.month_length(hy, m),
            })
        return out

    # ----------------------------------------------------------------- events
    def events(self) -> list[dict[str, Any]]:
        """Catalog of key Islamic dates that can be shown in the widget."""
        return [{"key": e["key"], "ar": e["ar"], "en": e["en"]} for e in EVENTS]

    def _event_date(self, event: dict[str, Any], hy: int) -> Date | None:
        """Gregorian date on which ``event`` falls in Hijri year ``hy``.

        The Hijri adjustment setting shifts displayed Hijri dates forward by N
        days, so the corresponding Gregorian date moves backwards by N days.
        """
        try:
            if event["day"] > self.month_length(hy, event["month"]):
                return None
            g = Hijri(hy, event["month"], event["day"]).to_gregorian()
            return Date(g.year, g.month, g.day) - timedelta(days=self.adjust)
        except Exception:
            return None

    def next_event(self, key: str | None = "auto", today: Date | None = None) -> dict[str, Any]:
        """Return the next occurrence of an Islamic event.

        ``key`` is an event key from :data:`EVENTS` or ``"auto"`` for whichever
        event comes first. Occurrences on ``today`` count as the next event
        (``days == 0`` / ``isToday == True``). Returns ``{}`` when unavailable.
        """
        today = today or Date.today()
        wanted = (key or "auto").strip()
        catalog = EVENTS if wanted in ("", "auto") else [e for e in EVENTS if e["key"] == wanted]
        if not catalog:
            catalog = EVENTS
        try:
            h = self.from_gregorian(today + timedelta(days=self.adjust))
        except Exception:
            return {}
        best: tuple[Date, dict[str, Any], int] | None = None
        for event in catalog:
            for hy in (h.year, h.year + 1, h.year + 2):
                d = self._event_date(event, hy)
                if d is None or d < today:
                    continue
                if best is None or d < best[0]:
                    best = (d, event, hy)
                break
        if best is None:
            return {}
        d, event, hy = best
        info = self.today(d)
        days = (d - today).days
        return {
            "key": event["key"],
            "ar": event["ar"],
            "en": event["en"],
            "date": d.isoformat(),
            "days": days,
            "isToday": days == 0,
            "hijriYear": hy,
            "hijri": info,
            "selected": wanted or "auto",
        }
