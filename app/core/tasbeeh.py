"""Digital Tasbeeh sessions and history."""
from __future__ import annotations

from datetime import date as Date
from datetime import datetime
from typing import Any

from ..core.db import Database
from ..core.settings import Settings

PRESETS = [
    {"text": "سُبْحَانَ اللَّهِ", "en": "Subhan Allah", "target": 33},
    {"text": "الْحَمْدُ لِلَّهِ", "en": "Alhamdulillah", "target": 33},
    {"text": "اللَّهُ أَكْبَرُ", "en": "Allahu Akbar", "target": 34},
    {"text": "أَسْتَغْفِرُ اللَّهَ", "en": "Astaghfirullah", "target": 100},
    {"text": "اللَّهُمَّ صَلِّ وَسَلِّمْ عَلَى نَبِيِّنَا مُحَمَّدٍ", "en": "Salawat", "target": 100},
    {"text": "لَا إِلَهَ إِلَّا اللَّهُ", "en": "La ilaha illa Allah", "target": 100},
]
TARGETS = [33, 100, 500, 1000]


class TasbeehService:
    def __init__(self, db: Database, settings: Settings):
        self.db = db
        self.settings = settings

    def _active(self) -> dict[str, Any] | None:
        row = self.db.query_one(
            "SELECT * FROM tasbeeh_sessions WHERE ended_at IS NULL ORDER BY id DESC LIMIT 1"
        )
        return dict(row) if row else None

    def _create(self, dhikr: str, target: int) -> dict[str, Any]:
        now = datetime.now().isoformat(timespec="seconds")
        cur = self.db.execute(
            "INSERT INTO tasbeeh_sessions(dhikr, target, count, started_at, updated_at) VALUES(?,?,0,?,?)",
            (dhikr, int(target), now, now),
        )
        self.settings.set("tasbeeh_last_dhikr", dhikr, emit=False)
        return dict(self.db.query_one("SELECT * FROM tasbeeh_sessions WHERE id=?", (cur.lastrowid,)))

    def state(self) -> dict[str, Any]:
        session = self._active()
        if not session:
            session = self._create(
                self.settings.get("tasbeeh_last_dhikr") or PRESETS[0]["text"],
                int(self.settings.get("tasbeeh_target") or 33),
            )
        today = Date.today().isoformat()
        row = self.db.query_one(
            "SELECT COALESCE(SUM(count),0) AS total FROM tasbeeh_sessions "
            "WHERE substr(started_at,1,10)=?",
            (today,),
        )
        hist = self.db.query(
            "SELECT id, dhikr, target, count, started_at, ended_at FROM tasbeeh_sessions "
            "WHERE count > 0 ORDER BY id DESC LIMIT 20"
        )
        return {
            "session": self._serialize(session),
            "today": row["total"] if row else 0,
            "presets": PRESETS,
            "targets": TARGETS,
            "history": [self._serialize(dict(h)) for h in hist],
            "sound": bool(self.settings.get("tasbeeh_sound")),
        }

    def _serialize(self, s: dict) -> dict[str, Any]:
        count = int(s["count"])
        target = int(s["target"] or 33)
        return {
            "id": s["id"], "dhikr": s["dhikr"], "target": target, "count": count,
            "remaining": max(0, target - count),
            "progress": min(1.0, count / target) if target else 0,
            "startedAt": s.get("started_at"), "endedAt": s.get("ended_at"),
            "completed": count >= target,
        }

    def increment(self, step: int = 1) -> dict[str, Any]:
        session = self._active() or self._create(PRESETS[0]["text"], 33)
        new = max(0, int(session["count"]) + int(step))
        self.db.execute(
            "UPDATE tasbeeh_sessions SET count=?, updated_at=? WHERE id=?",
            (new, datetime.now().isoformat(timespec="seconds"), session["id"]),
        )
        session["count"] = new
        st = self.state()
        return st

    def undo(self) -> dict[str, Any]:
        return self.increment(-1)

    def reset(self) -> dict[str, Any]:
        session = self._active()
        if session:
            self.db.execute(
                "UPDATE tasbeeh_sessions SET count=0, updated_at=? WHERE id=?",
                (datetime.now().isoformat(timespec="seconds"), session["id"]),
            )
        return self.state()

    def new_session(self, dhikr: str, target: int) -> dict[str, Any]:
        dhikr = (dhikr or "").strip() or PRESETS[0]["text"]
        target = max(1, int(target or 33))
        now = datetime.now().isoformat(timespec="seconds")
        active = self._active()
        if active:
            self.db.execute("UPDATE tasbeeh_sessions SET ended_at=? WHERE id=?", (now, active["id"]))
        self._create(dhikr, target)
        self.settings.set("tasbeeh_target", target, emit=False)
        return self.state()

    def daily(self, days: int = 14) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT substr(started_at,1,10) AS d, SUM(count) AS total FROM tasbeeh_sessions "
            "GROUP BY d ORDER BY d DESC LIMIT ?",
            (days,),
        )
        return [{"date": r["d"], "count": r["total"]} for r in rows]
