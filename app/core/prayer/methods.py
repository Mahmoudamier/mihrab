"""Prayer calculation methods and their parameters."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Method:
    id: str
    ar: str
    en: str
    fajr: float
    isha: float | None = None
    isha_interval: int | None = None
    ramadan_interval: int | None = None


METHODS: dict[str, Method] = {
    "EGYPT": Method(
        "EGYPT", "الهيئة المصرية العامة للمساحة", "Egyptian General Authority of Survey",
        19.5, 17.5,
    ),
    "MWL": Method(
        "MWL", "رابطة العالم الإسلامي", "Muslim World League", 18.0, 17.0,
    ),
    "ISNA": Method(
        "ISNA", "الجمعية الإسلامية لأمريكا الشمالية", "Islamic Society of North America",
        15.0, 15.0,
    ),
    "KARACHI": Method(
        "KARACHI", "جامعة العلوم الإسلامية بكراتشي", "University of Islamic Sciences, Karachi",
        18.0, 18.0,
    ),
    "UMM_AL_QURA": Method(
        "UMM_AL_QURA", "أم القرى — مكة المكرمة", "Umm al-Qura, Makkah",
        18.5, None, isha_interval=90, ramadan_interval=120,
    ),
    "DUBAI": Method("DUBAI", "دبي", "Dubai", 18.2, 18.2),
    "KUWAIT": Method("KUWAIT", "الكويت", "Kuwait", 18.0, 17.5),
    "QATAR": Method("QATAR", "قطر", "Qatar", 18.0, 18.0),
    "SINGAPORE": Method("SINGAPORE", "سنغافورة", "Singapore", 20.0, 18.0),
    "TURKEY": Method("TURKEY", "تركيا — ديانت", "Turkey (Diyanet)", 18.0, 17.0),
    "FRANCE": Method("FRANCE", "فرنسا", "France (UOIF)", 12.0, 12.0),
    "CUSTOM": Method("CUSTOM", "مخصص", "Custom", 18.0, 17.0),
}

DEFAULT_METHOD = "EGYPT"

HIGH_LAT_AR = {
    "none": "بدون تعديل",
    "middle": "منتصف الليل",
    "seventh": "سُبع الليل",
    "angle": "بناءً على الزاوية",
}

ASR_AR = {"standard": "الجمهور (الظل مثله)", "hanafi": "الحنفي (الظل مثليه)"}

PRAYER_AR = {
    "fajr": "الفجر",
    "sunrise": "الشروق",
    "dhuhr": "الظهر",
    "asr": "العصر",
    "maghrib": "المغرب",
    "isha": "العشاء",
}
PRAYER_EN = {
    "fajr": "Fajr",
    "sunrise": "Sunrise",
    "dhuhr": "Dhuhr",
    "asr": "Asr",
    "maghrib": "Maghrib",
    "isha": "Isha",
}
OBLIGATORY = ("fajr", "dhuhr", "asr", "maghrib", "isha")
ALL_KEYS = ("fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha")
