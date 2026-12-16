"""Compare our engine with the Aladhan API for several cities/dates (dev only)."""
import json
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.prayer.engine import CalcParams, PrayerEngine

CASES = [
    ("Cairo", 30.0444, 31.2357, "Africa/Cairo", 5),
    ("Alexandria", 31.2001, 29.9187, "Africa/Cairo", 5),
    ("Riyadh", 24.7136, 46.6753, "Asia/Riyadh", 4),
    ("Makkah", 21.4225, 39.8262, "Asia/Riyadh", 4),
    ("London", 51.5074, -0.1278, "Europe/London", 3),
    ("New York", 40.7128, -74.0060, "America/New_York", 2),
    ("Istanbul", 41.0082, 28.9784, "Europe/Istanbul", 13),
    ("Jakarta", -6.2088, 106.8456, "Asia/Jakarta", 20),
]
DATES = [date(2026, 12, 14), date(2026, 6, 15), date(2026, 3, 29), date(2026, 10, 29)]
KEYS = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]


def to_min(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)

MAP = {"Fajr": "fajr", "Sunrise": "sunrise", "Dhuhr": "dhuhr", "Asr": "asr",
       "Maghrib": "maghrib", "Isha": "isha"}

import requests

worst = 0
for name, lat, lon, tz, method in CASES:
    eng = PrayerEngine(lat, lon, tz)
    for d in DATES:
        params = CalcParams(method={
            5: "EGYPT", 4: "UMM_AL_QURA", 3: "MWL", 2: "ISNA",
            13: "TURKEY", 20: "SINGAPORE",
        }[method])
        ours = eng.times(d, params)
        r = requests.get(
            "https://api.aladhan.com/v1/timings/%s" % d.strftime("%d-%m-%Y"),
            params={"latitude": lat, "longitude": lon, "method": method},
            timeout=30,
        )
        data = r.json()["data"]["timings"]
        diffs = []
        for k in KEYS:
            api = data[k].split(" ")[0]
            local = ours.times[MAP[k]].strftime("%H:%M")
            am, ap = to_min(api), to_min(local)
            diff = abs(am - ap)
            diff = min(diff, 1440 - diff)
            diffs.append((k, local, api, diff))
            worst = max(worst, diff)
        bad = [x for x in diffs if x[3] > 2]
        flag = "  <-- check" if bad else ""
        print(f"{name:12s} {d} {params.method:12s} max={max(x[3] for x in diffs)}m{flag}")
        if bad:
            for x in bad:
                print("    ", x)
print("worst diff (minutes):", worst)
