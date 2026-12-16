"""Local backup / restore as a single portable ZIP archive."""
from __future__ import annotations

import json
import logging
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from .db import Database
from .paths import APP_VERSION, AUDIO_DIR, BACKUP_DIR, DB_PATH, USER_HOME

logger = logging.getLogger(__name__)


class BackupService:
    def __init__(self, db: Database):
        self.db = db

    def default_name(self) -> str:
        return f"mihrab-backup-{datetime.now().strftime('%Y%m%d-%H%M')}.mihrab.zip"

    def export(self, target: str | Path) -> dict[str, Any]:
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.suffix.lower() != ".zip":
            target = target.with_suffix(".zip")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_db = Path(tmp) / "mihrab.db"
            self.db.backup_to(tmp_db)
            manifest = {
                "app": "Mihrab",
                "version": APP_VERSION,
                "createdAt": datetime.now().isoformat(timespec="seconds"),
                "schemaVersion": self.db.query_one(
                    "SELECT value FROM meta WHERE key='schema_version'"
                )["value"],
                "hasAudio": (AUDIO_DIR.exists() and any(AUDIO_DIR.iterdir())),
            }
            with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
                z.write(tmp_db, "mihrab.db")
                z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
                if AUDIO_DIR.exists():
                    for f in AUDIO_DIR.iterdir():
                        if f.is_file() and f.suffix.lower() in (
                            ".mp3", ".wav", ".ogg", ".oga", ".m4a", ".aac", ".flac", ".opus", ".wma"
                        ):
                            z.write(f, f"audio/{f.name}")
        return {"path": str(target), "size": target.stat().st_size}

    def validate(self, source: str | Path) -> dict[str, Any]:
        source = Path(source)
        if not source.exists():
            raise ValueError("ملف النسخة الاحتياطية غير موجود")
        try:
            with zipfile.ZipFile(source) as z:
                names = set(z.namelist())
                if "mihrab.db" not in names or "manifest.json" not in names:
                    raise ValueError("ملف النسخة الاحتياطية غير صالح")
                manifest = json.loads(z.read("manifest.json").decode("utf-8"))
                if manifest.get("app") != "Mihrab":
                    raise ValueError("النسخة لا تخص تطبيق مِحراب")
                with tempfile.TemporaryDirectory() as tmp:
                    db_path = Path(tmp) / "check.db"
                    with open(db_path, "wb") as f:
                        f.write(z.read("mihrab.db"))
                    conn = sqlite3.connect(str(db_path))
                    try:
                        tables = {r[0] for r in conn.execute(
                            "SELECT name FROM sqlite_master WHERE type='table'"
                        )}
                        required = {"settings", "azkar_progress", "adhan_log"}
                        if not required.issubset(tables):
                            raise ValueError("قاعدة البيانات داخل النسخة غير مكتملة")
                        version = conn.execute(
                            "SELECT value FROM meta WHERE key='schema_version'"
                        ).fetchone()
                        manifest["detectedSchema"] = version[0] if version else None
                    finally:
                        conn.close()
                manifest["audioFiles"] = sum(1 for n in names if n.startswith("audio/"))
                manifest["size"] = source.stat().st_size
                return manifest
        except zipfile.BadZipFile:
            raise ValueError("الملف ليس أرشيف ZIP صالحًا")

    def restore(self, source: str | Path) -> None:
        """Restore targets. The caller must close the DB and restart the app."""
        source = Path(source)
        self.validate(source)
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        safety = BACKUP_DIR / f"pre-restore-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"
        self.db.backup_to(safety)
        staging = USER_HOME / "restore-staging"
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(source) as z:
            z.extract("mihrab.db", staging)
            audio_files = [n for n in z.namelist() if n.startswith("audio/") and not n.endswith("/")]
            for name in audio_files:
                z.extract(name, staging)
        self.db.close()
        try:
            for suffix in ("-wal", "-shm"):
                Path(str(DB_PATH) + suffix).unlink(missing_ok=True)
            shutil.copy2(staging / "mihrab.db", DB_PATH)
            if audio_files:
                AUDIO_DIR.mkdir(parents=True, exist_ok=True)
                for f in (staging / "audio").iterdir():
                    if f.is_file():
                        shutil.copy2(f, AUDIO_DIR / f.name)
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def auto_backup(self) -> Path | None:
        try:
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            target = BACKUP_DIR / self.default_name()
            self.export(target)
            backups = sorted(BACKUP_DIR.glob("mihrab-backup-*.zip"), key=lambda p: p.stat().st_mtime)
            for old in backups[:-5]:
                old.unlink(missing_ok=True)
            return target
        except Exception:
            logger.exception("Automatic backup failed")
            return None
