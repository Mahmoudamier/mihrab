"""Azkar categories, counters and daily completion (Hisn al-Muslim)."""
from __future__ import annotations

import json
from datetime import date as Date
from typing import Any

from ..core.db import Database
from ..core.paths import DATA_DIR

CATEGORIES = [
    {"id": "morning", "chapter": 27, "ar": "أذكار الصباح", "en": "Morning Azkar",
     "descAr": "تُقال بعد الفجر إلى الضحى", "descEn": "Recited after Fajr until mid-morning",
     "icon": "sunrise"},
    {"id": "evening", "chapter": 27, "ar": "أذكار المساء", "en": "Evening Azkar",
     "descAr": "تُقال بعد العصر إلى المغرب", "descEn": "Recited after Asr until Maghrib",
     "icon": "sunset"},
    {"id": "after_prayer", "chapter": 25, "ar": "أذكار بعد الصلاة", "en": "After Prayer",
     "descAr": "الأذكار عقب السلام من الصلاة المكتوبة", "descEn": "Remembrance after obligatory prayers",
     "icon": "check"},
    {"id": "sleep", "chapter": 28, "ar": "أذكار النوم", "en": "Before Sleep",
     "descAr": "ما يُقال عند إرادة النوم", "descEn": "Recited when going to sleep",
     "icon": "moon"},
    {"id": "waking", "chapter": 1, "ar": "أذكار الاستيقاظ", "en": "Upon Waking",
     "descAr": "ما يُقال عند الاستيقاظ من النوم", "descEn": "Recited upon waking",
     "icon": "sun"},
    {"id": "misc", "chapter": 0, "ar": "أذكار متنوعة", "en": "Other Azkar",
     "descAr": "المنزل والمسجد والهم والسفر", "descEn": "Home, mosque, distress and travel",
     "icon": "sparkles"},
]
MISC_CHAPTERS = (10, 11, 12, 13, 14, 26, 34, 35)


class AzkarService:
    def __init__(self, db: Database, settings):
        self.db = db
        self.settings = settings
        with open(DATA_DIR / "azkar" / "azkar.json", encoding="utf-8") as f:
            data = json.load(f)
        self.chapters = {int(k): v for k, v in data["chapters"].items()}
        self.items = data["items"]

    def categories(self, lang: str = "ar") -> list[dict[str, Any]]:
        out = []
        for c in CATEGORIES:
            items = self._items_for(c)
            out.append({
                "id": c["id"], "ar": c["ar"], "en": c["en"],
                "descAr": c["descAr"], "descEn": c["descEn"],
                "icon": c["icon"], "count": len(items),
            })
        return out

    def _items_for(self, cat: dict) -> list[dict]:
        if cat["id"] in ("morning", "evening"):
            return [i for i in self.items if i["chapter"] == 27]
        if cat["id"] == "misc":
            return [i for i in self.items if i["chapter"] in MISC_CHAPTERS]
        return [i for i in self.items if i["chapter"] == cat["chapter"]]

    def items_for(self, category: str, lang: str = "ar") -> dict[str, Any]:
        cat = next((c for c in CATEGORIES if c["id"] == category), None)
        if not cat:
            raise ValueError("قسم غير موجود")
        items = self._items_for(cat)
        today = Date.today().isoformat()
        rows = self.db.query(
            "SELECT item_key, count FROM azkar_progress WHERE date=? AND item_key LIKE ?",
            (today, f"{category}:%"),
        )
        counts = {r["item_key"]: r["count"] for r in rows}
        out_items = []
        completed = 0
        for it in items:
            key = f"{category}:{it['id']}"
            count = counts.get(key, 0)
            if count >= it["repeat"]:
                completed += 1
            chapter = self.chapters.get(it["chapter"], {})
            out_items.append({
                "key": key, "id": it["id"], "text": it["text"],
                "repeat": it["repeat"], "count": count,
                "remaining": max(0, it["repeat"] - count),
                "completed": count >= it["repeat"],
                "reference": it["reference"],
                "chapterAr": chapter.get("title", ""),
                "chapter": it["chapter"],
            })
        return {
            "category": cat["id"],
            "titleAr": cat["ar"], "titleEn": cat["en"],
            "descAr": cat["descAr"], "descEn": cat["descEn"],
            "items": out_items,
            "completed": completed,
            "total": len(out_items),
            "percent": completed / len(out_items) if out_items else 0,
            "date": today,
        }

    def increment(self, key: str) -> dict[str, Any]:
        if ":" not in key:
            raise ValueError("مفتاح غير صحيح")
        category, item_id = key.split(":", 1)
        cat = next((c for c in CATEGORIES if c["id"] == category), None)
        if not cat:
            raise ValueError("قسم غير موجود")
        item = next((i for i in self._items_for(cat) if i["id"] == item_id), None)
        if not item:
            raise ValueError("ذكر غير موجود")
        today = Date.today().isoformat()
        row = self.db.query_one(
            "SELECT count FROM azkar_progress WHERE item_key=? AND date=?", (key, today)
        )
        current = row["count"] if row else 0
        new = min(item["repeat"], current + 1)
        self.db.execute(
            "INSERT INTO azkar_progress(item_key, date, count, updated_at) VALUES(?,?,?,datetime('now')) "
            "ON CONFLICT(item_key,date) DO UPDATE SET count=excluded.count, updated_at=excluded.updated_at",
            (key, today, new),
        )
        return {"count": new, "repeat": item["repeat"], "completed": new >= item["repeat"],
                "remaining": item["repeat"] - new}

    def reset_item(self, key: str) -> dict[str, Any]:
        self.db.execute(
            "INSERT INTO azkar_progress(item_key, date, count, updated_at) VALUES(?,?,0,datetime('now')) "
            "ON CONFLICT(item_key,date) DO UPDATE SET count=0, updated_at=excluded.updated_at",
            (key, Date.today().isoformat()),
        )
        return {"count": 0}

    def reset_category(self, category: str) -> dict[str, Any]:
        cat = next((c for c in CATEGORIES if c["id"] == category), None)
        if not cat:
            raise ValueError("قسم غير موجود")
        self.db.execute(
            "DELETE FROM azkar_progress WHERE date=? AND item_key LIKE ?",
            (Date.today().isoformat(), f"{category}:%"),
        )
        return {"ok": True}

    def summary(self) -> dict[str, Any]:
        today = Date.today().isoformat()
        rows = self.db.query(
            "SELECT item_key, count FROM azkar_progress WHERE date=?", (today,)
        )
        counts = {r["item_key"]: r["count"] for r in rows}
        cats = []
        total_done = total_items = 0
        for c in CATEGORIES:
            items = self._items_for(c)
            done = sum(1 for it in items if counts.get(f"{c['id']}:{it['id']}", 0) >= it["repeat"])
            total_done += done
            total_items += len(items)
            cats.append({"id": c["id"], "ar": c["ar"], "en": c["en"],
                         "done": done, "total": len(items)})
        return {
            "categories": cats,
            "done": total_done,
            "total": total_items,
            "percent": (total_done / total_items) if total_items else 0,
            "morningDone": any(c["id"] == "morning" and c["done"] > 0 for c in cats),
            "eveningDone": any(c["id"] == "evening" and c["done"] > 0 for c in cats),
            "date": today,
        }
