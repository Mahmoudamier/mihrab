"""Offline city/country search."""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from typing import Any

from .paths import DATA_DIR

# Curated Arabic display names for major cities (GeoNames alternate names
# sometimes use Persian orthography). Keyed by "CC:ascii-name".
AR_OVERRIDES = {
    "EG:Cairo": "القاهرة", "EG:Alexandria": "الإسكندرية", "EG:Giza": "الجيزة",
    "EG:Shubra El Kheima": "شبرا الخيمة", "EG:Port Said": "بورسعيد", "EG:Suez": "السويس",
    "EG:Luxor": "الأقصر", "EG:Mansoura": "المنصورة", "EG:El Mahalla El Kubra": "المحلة الكبرى",
    "EG:Tanta": "طنطا", "EG:Asyut": "أسيوط", "EG:Ismailia": "الإسماعيلية", "EG:Faiyum": "الفيوم",
    "EG:Zagazig": "الزقازيق", "EG:Aswan": "أسوان", "EG:Damietta": "دمياط", "EG:Damanhur": "دمنهور",
    "EG:Minya": "المنيا", "EG:Beni Suef": "بني سويف", "EG:Qena": "قنا", "EG:Sohag": "سوهاج",
    "EG:Hurghada": "الغردقة", "EG:Sharm el-Sheikh": "شرم الشيخ", "EG:Arish": "العريش",
    "EG:Banha": "بنها", "EG:Kafr el-Sheikh": "كفر الشيخ", "EG:Marsa Matruh": "مرسى مطروح",
    "EG:New Cairo": "القاهرة الجديدة", "EG:6th of October City": "6 أكتوبر",
    "SA:Riyadh": "الرياض", "SA:Jeddah": "جدة", "SA:Mecca": "مكة المكرمة",
    "SA:Medina": "المدينة المنورة", "SA:Dammam": "الدمام", "SA:Ta'if": "الطائف",
    "SA:Tabuk": "تبوك", "SA:Buraydah": "بريدة", "SA:Khobar": "الخبر", "SA:Abha": "أبها",
    "SA:Najran": "نجران", "SA:Ha'il": "حائل", "SA:Jubail": "الجبيل", "SA:Yanbu": "ينبع",
    "SA:Al Hufuf": "الهفوف", "SA:Qatif": "القطيف",
    "AE:Dubai": "دبي", "AE:Abu Dhabi": "أبو ظبي", "AE:Sharjah": "الشارقة",
    "AE:Al Ain City": "العين", "AE:Ajman": "عجمان", "AE:Ras al-Khaimah": "رأس الخيمة",
    "AE:Fujairah": "الفجيرة", "AE:Umm al Qaywayn": "أم القيوين",
    "KW:Kuwait City": "مدينة الكويت", "KW:Al Ahmadi": "الأحمدي", "KW:Hawalli": "حولي",
    "KW:Salmiya": "السالمية", "KW:Al Jahra": "الجهراء",
    "QA:Doha": "الدوحة", "QA:Ar Rayyan": "الريان", "QA:Al Wakrah": "الوكرة",
    "QA:Al Khor": "الخور",
    "BH:Manama": "المنامة", "BH:Riffa": "الرفاع", "BH:Al Muharraq": "المحرق",
    "BH:Madinat Hamad": "مدينة حمد",
    "OM:Muscat": "مسقط", "OM:Seeb": "السيب", "OM:Salalah": "صلالة", "OM:Sohar": "صحار",
    "OM:Nizwa": "نزوى", "OM:Sur": "صور",
    "YE:Sanaa": "صنعاء", "YE:Aden": "عدن", "YE:Taiz": "تعز", "YE:Al Hudaydah": "الحديدة",
    "YE:Ibb": "إب", "YE:Al Mukalla": "المكلا",
    "JO:Amman": "عمّان", "JO:Zarqa": "الزرقاء", "JO:Irbid": "إربد", "JO:Aqaba": "العقبة",
    "JO:Madaba": "مادبا", "JO:As Salt": "السلط",
    "LB:Beirut": "بيروت", "LB:Tripoli": "طرابلس", "LB:Sidon": "صيدا", "LB:Tyre": "صور",
    "LB:Zahle": "زحلة", "LB:Jounieh": "جونية",
    "SY:Damascus": "دمشق", "SY:Aleppo": "حلب", "SY:Homs": "حمص", "SY:Hama": "حماة",
    "SY:Latakia": "اللاذقية", "SY:Tartus": "طرطوس", "SY:Raqqa": "الرقة",
    "SY:Deir ez-Zor": "دير الزور",
    "IQ:Baghdad": "بغداد", "IQ:Basra": "البصرة", "IQ:Mosul": "الموصل", "IQ:Erbil": "أربيل",
    "IQ:Najaf": "النجف", "IQ:Karbala": "كربلاء", "IQ:Kirkuk": "كركوك",
    "IQ:Sulaymaniyah": "السليمانية", "IQ:Nasiriyah": "الناصرية", "IQ:Amarah": "العمارة",
    "IQ:Ad Diwaniyah": "الديوانية", "IQ:Al Hillah": "الحلة", "IQ:Fallujah": "الفلوجة",
    "IQ:Ramadi": "الرمادي", "IQ:Samarra": "سامراء",
    "PS:Gaza": "غزة", "PS:Hebron": "الخليل", "PS:Nablus": "نابلس", "PS:Ramallah": "رام الله",
    "PS:Jenin": "جنين", "PS:Khan Yunis": "خان يونس", "PS:Rafah": "رفح",
    "PS:Bethlehem": "بيت لحم", "PS:Jericho": "أريحا",
    "LY:Tripoli": "طرابلس", "LY:Benghazi": "بنغازي", "LY:Misratah": "مصراتة",
    "LY:Al Bayda": "البيضاء", "LY:Az Zawiyah": "الزاوية", "LY:Sabha": "سبها",
    "LY:Tobruk": "طبرق",
    "TN:Tunis": "تونس", "TN:Sfax": "صفاقس", "TN:Sousse": "سوسة", "TN:Kairouan": "القيروان",
    "TN:Bizerte": "بنزرت", "TN:Gabes": "قابس", "TN:Ariana": "أريانة",
    "DZ:Algiers": "الجزائر", "DZ:Oran": "وهران", "DZ:Constantine": "قسنطينة",
    "DZ:Annaba": "عنابة", "DZ:Blida": "البليدة", "DZ:Batna": "باتنة", "DZ:Setif": "سطيف",
    "DZ:Tlemcen": "تلمسان",
    "MA:Casablanca": "الدار البيضاء", "MA:Rabat": "الرباط", "MA:Fes": "فاس",
    "MA:Marrakesh": "مراكش", "MA:Tangier": "طنجة", "MA:Agadir": "أكادير",
    "MA:Meknes": "مكناس", "MA:Oujda": "وجدة", "MA:Kenitra": "القنيطرة",
    "MA:Tetouan": "تطوان",
    "SD:Khartoum": "الخرطوم", "SD:Omdurman": "أم درمان", "SD:Port Sudan": "بورتسودان",
    "SD:Kassala": "كسلا", "SD:Nyala": "نيالا",
    "MR:Nouakchott": "نواكشوط", "SO:Mogadishu": "مقديشو", "SO:Hargeisa": "هرجيسا",
    "SO:Bosaso": "بوصاصو", "DJ:Djibouti": "جيبوتي", "KM:Moroni": "موروني",
    "TR:Istanbul": "إسطنبول", "TR:Ankara": "أنقرة", "TR:Izmir": "إزمير",
    "GB:London": "لندن", "FR:Paris": "باريس", "DE:Berlin": "برلين", "US:New York City": "نيويورك",
    "US:Washington": "واشنطن", "US:Chicago": "شيكاغو", "US:Los Angeles": "لوس أنجلوس",
    "CA:Toronto": "تورونتو", "CA:Montreal": "مونتريال", "AU:Sydney": "سيدني",
    "AU:Melbourne": "ملبورن", "ES:Madrid": "مدريد", "IT:Rome": "روما",
    "NL:Amsterdam": "أمستردام", "BE:Brussels": "بروكسل", "AT:Vienna": "فيينا",
    "SE:Stockholm": "ستوكهولم", "NO:Oslo": "أوسلو", "DK:Copenhagen": "كوبنهاغن",
    "FI:Helsinki": "هلسنكي", "GR:Athens": "أثينا", "PT:Lisbon": "لشبونة",
    "RU:Moscow": "موسكو", "CN:Beijing": "بكين", "JP:Tokyo": "طوكيو", "IN:New Delhi": "نيودلهي",
    "IN:Mumbai": "مومباي", "PK:Islamabad": "إسلام آباد", "PK:Karachi": "كراتشي",
    "BD:Dhaka": "دكا", "MY:Kuala Lumpur": "كوالالمبور", "ID:Jakarta": "جاكرتا",
    "SG:Singapore": "سنغافورة", "TH:Bangkok": "بانكوك", "IR:Tehran": "طهران",
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[\u064B-\u065F\u0670\u0640\u06D6-\u06ED]", "", text)
    text = (text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
                .replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و")
                .replace("ئ", "ي"))
    return text.lower().strip()


class CityService:
    def __init__(self):
        with open(DATA_DIR / "cities.json", encoding="utf-8") as f:
            raw = json.load(f)
        with open(DATA_DIR / "countries.json", encoding="utf-8") as f:
            self.countries = json.load(f)
        self.cities = []
        for c in raw:
            key = f"{c['cc']}:{c['en']}"
            ar = AR_OVERRIDES.get(key) or (c["ar"] if c.get("ar") else c["en"])
            c["nameAr"] = ar
            c["nameEn"] = c["en"]
            c["search"] = normalize(f"{ar} {c['en']} {self.countries.get(c['cc'], {}).get('ar', '')}")
            self.cities.append(c)
        self.by_id = {c["id"]: c for c in self.cities}
        self._countries = sorted(
            {c["cc"] for c in self.cities},
            key=lambda cc: normalize(self.countries.get(cc, {}).get("ar", cc)),
        )

    def country_name(self, cc: str, lang: str = "ar") -> str:
        c = self.countries.get(cc) or {}
        return c.get("ar" if lang == "ar" else "en") or cc

    def display(self, c: dict, lang: str = "ar") -> str:
        return c.get("nameAr") if lang == "ar" else c.get("nameEn")

    def serialize(self, c: dict, lang: str = "ar") -> dict[str, Any]:
        return {
            "id": c["id"],
            "ar": c["nameAr"],
            "en": c["nameEn"],
            "cc": c["cc"],
            "countryAr": self.country_name(c["cc"], "ar"),
            "countryEn": self.country_name(c["cc"], "en"),
            "lat": c["lat"], "lon": c["lon"], "tz": c["tz"],
            "_q": f"{c['nameAr']} {c['nameEn']} {c['cc']}".lower(),
        }

    def search(self, q: str, cc: str | None = None, limit: int = 40, lang: str = "ar") -> list[dict]:
        qn = normalize(q)
        if not qn:
            pool = [c for c in self.cities if not cc or c["cc"] == cc]
            pool.sort(key=lambda c: -c["pop"])
            return [self.serialize(c, lang) for c in pool[:limit]]
        prefix, contains = [], []
        for c in self.cities:
            if cc and c["cc"] != cc:
                continue
            if qn in c["search"]:
                (prefix if c["search"].startswith(qn) else contains).append(c)
        prefix.sort(key=lambda c: -c["pop"])
        contains.sort(key=lambda c: -c["pop"])
        return [self.serialize(c, lang) for c in (prefix + contains)[:limit]]

    def countries_list(self, lang: str = "ar") -> list[dict[str, str]]:
        return [
            {"cc": cc, "name": self.country_name(cc, lang)}
            for cc in self._countries
        ]

    def get(self, city_id: int) -> dict | None:
        c = self.by_id.get(city_id)
        return self.serialize(c) if c else None

    def nearest(self, lat: float, lon: float) -> dict | None:
        """Nearest bundled city (used only for display name and IANA timezone)."""
        import math

        best, best_d = None, float("inf")
        for c in self.cities:
            dlat = math.radians(float(c["lat"]) - lat)
            dlon = math.radians(float(c["lon"]) - lon)
            a = (math.sin(dlat / 2) ** 2
                 + math.cos(math.radians(lat)) * math.cos(math.radians(float(c["lat"])))
                 * math.sin(dlon / 2) ** 2)
            d = 2 * math.asin(min(1.0, math.sqrt(a)))
            if d < best_d:
                best, best_d = c, d
        if not best:
            return None
        out = self.serialize(best)
        out["distanceKm"] = round(best_d * 6371.0, 1)
        return out


@lru_cache(maxsize=1)
def city_service() -> CityService:
    return CityService()
