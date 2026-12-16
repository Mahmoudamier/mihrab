"""Build the offline data packs for Mihrab (Arabic azkar + cities/countries).

Sources:
  - Azkar: Hisn al-Muslim (hisnmuslim.com public API)
  - Cities: GeoNames cities15000 (CC BY 4.0)
  - Countries: restcountries.com (Arabic translations)

The Quran reader was removed in Mihrab 1.1, so no Quran data is downloaded.

Inputs not committed to git (download before running):
  - tools/cities15000.zip  (GeoNames dump: https://download.geonames.org/export/dump/cities15000.zip)
  - tools/countries.json   (restcountries v3.1 "all" response)
"""
import json
import os
import re
import time
import zipfile

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "app", "data")
TOOLS = os.path.join(ROOT, "tools")
HEADERS = {"User-Agent": "MihrabDataBuilder/1.0"}

ARAB_COUNTRIES = {
    "EG", "SA", "AE", "KW", "QA", "BH", "OM", "YE", "JO", "LB", "SY", "IQ",
    "PS", "LY", "TN", "DZ", "MA", "SD", "MR", "SO", "DJ", "KM",
}
ARABIC_RE = re.compile(r"[\u0600-\u06FF]")


# ---------------- Azkar ----------------

AZKAR_CHAPTERS = {
    27: ("morning_evening", "حصن المسلم — باب أذكار الصباح والمساء"),
    28: ("sleep", "حصن المسلم — باب أذكار النوم"),
    1: ("waking", "حصن المسلم — باب أذكار الاستيقاظ من النوم"),
    25: ("after_prayer", "حصن المسلم — باب الأذكار بعد السلام من الصلاة"),
    10: ("misc", "حصن المسلم — الذكر عند الخروج من المنزل"),
    11: ("misc", "حصن المسلم — الذكر عند دخول المنزل"),
    12: ("misc", "حصن المسلم — دعاء الذهاب إلى المسجد"),
    13: ("misc", "حصن المسلم — دعاء دخول المسجد"),
    14: ("misc", "حصن المسلم — دعاء الخروج من المسجد"),
    34: ("misc", "حصن المسلم — دعاء الهم والحزن"),
    35: ("misc", "حصن المسلم — دعاء الكرب"),
    26: ("misc", "حصن المسلم — دعاء صلاة الاستخارة"),
}

# Curated takhrij for well-known items (only where firmly established).
REFS = {
    75: "القرآن الكريم — سورة البقرة، الآية ٢٥٥ (آية الكرسي)",
    76: "القرآن الكريم — سور الإخلاص والفلق والناس",
    77: "رواه مسلم",
    79: "رواه البخاري (سيد الاستغفار)",
    82: "رواه أبو داود والترمذي",
    86: "رواه أبو داود والترمذي",
    87: "رواه أبو داود والترمذي",
    90: "رواه أحمد",
    91: "رواه مسلم",
    94: "رواه مسلم",
    95: "رواه ابن ماجه",
    97: "رواه مسلم",
}


def build_azkar():
    items = []
    chapters = {}
    for cid, (group, source) in AZKAR_CHAPTERS.items():
        url = f"https://www.hisnmuslim.com/api/ar/{cid}.json"
        raw = requests.get(url, timeout=40, headers=HEADERS).content.decode("utf-8-sig")
        data = json.loads(raw)
        title = next(iter(data))
        chapters[cid] = {"title": title, "group": group, "source": source}
        for it in data[title]:
            items.append({
                "id": f"{cid}-{it['ID']}",
                "chapter": cid,
                "text": it["ARABIC_TEXT"].strip(),
                "repeat": int(it.get("REPEAT") or 1),
                "reference": REFS.get(it["ID"], source),
                "group": group,
            })
        time.sleep(0.1)
    out = {"chapters": chapters, "items": items}
    path = os.path.join(DATA_DIR, "azkar", "azkar.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("azkar.json", os.path.getsize(path), "items", len(items))


# ---------------- Cities ----------------

def build_cities():
    zpath = os.path.join(TOOLS, "cities15000.zip")
    cities = []
    with zipfile.ZipFile(zpath) as z:
        with z.open("cities15000.txt") as f:
            for line in f:
                p = line.decode("utf-8").split("\t")
                if len(p) < 18:
                    continue
                gid, name, ascii_name, alternates = p[0], p[1], p[2], p[3]
                try:
                    lat, lon = float(p[4]), float(p[5])
                    pop = int(p[14] or 0)
                except ValueError:
                    continue
                cc = p[8]
                tz = p[17]
                if not tz:
                    continue
                is_arab = cc in ARAB_COUNTRIES
                if pop < 100000 and not is_arab and p[7] != "PPLC":
                    continue
                ar_name = ""
                best = None
                for alt in alternates.split(","):
                    if ARABIC_RE.search(alt):
                        if best is None or len(alt) < len(best):
                            best = alt
                if best:
                    ar_name = best
                cities.append({
                    "id": int(gid), "ar": ar_name, "en": ascii_name or name,
                    "cc": cc, "lat": round(lat, 4), "lon": round(lon, 4),
                    "tz": tz, "pop": pop,
                })
    # dedupe by (cc,en) keeping largest
    seen = {}
    for c in cities:
        key = (c["cc"], c["en"].lower())
        if key not in seen or c["pop"] > seen[key]["pop"]:
            seen[key] = c
    cities = sorted(seen.values(), key=lambda c: -c["pop"])
    path = os.path.join(DATA_DIR, "cities.json")
    json.dump(cities, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("cities.json", os.path.getsize(path), "count", len(cities))

    # countries
    data = json.load(open(os.path.join(TOOLS, "countries.json"), encoding="utf-8"))
    countries = {}
    for c in data:
        cc = c.get("cca2")
        if not cc:
            continue
        tr = (c.get("translations") or {}).get("ara") or {}
        countries[cc] = {
            "ar": tr.get("common") or c["name"]["common"],
            "en": c["name"]["common"],
        }
    cpath = os.path.join(DATA_DIR, "countries.json")
    json.dump(countries, open(cpath, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("countries.json", os.path.getsize(cpath), "count", len(countries))


if __name__ == "__main__":
    if not os.path.exists(os.path.join(DATA_DIR, "azkar", "azkar.json")):
        build_azkar()
    if not os.path.exists(os.path.join(DATA_DIR, "cities.json")):
        build_cities()
    print("done")
