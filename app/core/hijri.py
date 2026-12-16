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
