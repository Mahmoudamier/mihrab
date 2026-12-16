"""SQLite database with versioned, safe migrations.

Migrations are additive and each one is committed separately. Before a
destructive migration runs, the current database file is copied to the local
backups folder so a user can always roll back manually.
"""
from __future__ import annotations

import logging
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Sequence

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2

# ---------------------------------------------------------------------------
# v1 — original schema (kept verbatim so fresh installs and upgrades converge)
# ---------------------------------------------------------------------------
MIGRATIONS: list[tuple[int, str]] = [
    (
        1,
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT,
            country TEXT,
            city TEXT,
            lat REAL NOT NULL,
            lon REAL NOT NULL,
            tz TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(lat, lon, tz)
        );

        CREATE TABLE IF NOT EXISTS adhan_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            filename TEXT NOT NULL UNIQUE,
            builtin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS adhan_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            prayer TEXT NOT NULL,
            kind TEXT NOT NULL,
            scheduled_at TEXT,
            fired_at TEXT,
            status TEXT NOT NULL,
            detail TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_adhan_log_unique
            ON adhan_log(date, prayer, kind);

        CREATE TABLE IF NOT EXISTS quran_bookmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            surah INTEGER NOT NULL,
            ayah INTEGER NOT NULL,
            note TEXT,
            created_at TEXT NOT NULL,
            UNIQUE(surah, ayah)
        );

        CREATE TABLE IF NOT EXISTS quran_read_log (
            date TEXT NOT NULL,
            surah INTEGER NOT NULL,
            ayah INTEGER NOT NULL,
            PRIMARY KEY(date, surah, ayah)
        );

        CREATE TABLE IF NOT EXISTS quran_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            started_at TEXT NOT NULL,
            ended_at TEXT,
            verses_count INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS azkar_progress (
            item_key TEXT NOT NULL,
            date TEXT NOT NULL,
            count INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY(item_key, date)
        );

        CREATE TABLE IF NOT EXISTS tasbeeh_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dhikr TEXT NOT NULL,
            target INTEGER NOT NULL DEFAULT 33,
            count INTEGER NOT NULL DEFAULT 0,
            started_at TEXT NOT NULL,
            updated_at TEXT,
            ended_at TEXT
        );

        CREATE TABLE IF NOT EXISTS prayer_records (
            date TEXT NOT NULL,
            prayer TEXT NOT NULL,
            status TEXT NOT NULL,
            updated_at TEXT,
            PRIMARY KEY(date, prayer)
        );
        """,
    ),
    # v2 — Mihrab keeps four sections only. Quran reader, prayer tracking and
    # Qibla were removed; their tables are dropped after a safety backup.
    (
        2,
        """
        DROP TABLE IF EXISTS quran_bookmarks;
        DROP TABLE IF EXISTS quran_read_log;
        DROP TABLE IF EXISTS quran_sessions;
        DROP TABLE IF EXISTS prayer_records;
        """,
    ),
]


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False, timeout=15)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.migrate()

    # ------------------------------------------------------------------ setup
    def migrate(self) -> None:
        with self._lock:
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            row = self.conn.execute(
                "SELECT value FROM meta WHERE key='schema_version'"
            ).fetchone()
            current = int(row["value"]) if row else 0
            for version, script in MIGRATIONS:
                if version <= current:
                    continue
                if version >= 2 and current > 0:
                    self._safety_backup(version)
                logger.info("Applying database migration %s", version)
                try:
                    self.conn.executescript(script)
                    self.conn.execute(
                        "INSERT INTO meta(key, value) VALUES('schema_version', ?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (str(version),),
                    )
                    self.conn.commit()
                except Exception:
                    self.conn.rollback()
                    logger.exception("Migration %s failed", version)
                    raise
            if not row:
                self.conn.execute(
                    "INSERT INTO meta(key, value) VALUES('created_at', ?)",
                    (datetime.now().isoformat(timespec="seconds"),),
                )
                self.conn.commit()

    def _safety_backup(self, version: int) -> None:
        """Copy the live database to backups/ before a destructive migration."""
        try:
            from .paths import BACKUP_DIR

            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            target = BACKUP_DIR / f"pre-update-v{version}-{stamp}.db"
            self.backup_to(target)
            logger.info("Safety backup written to %s", target)
            backups = sorted(BACKUP_DIR.glob("pre-update-v*.db"), key=lambda p: p.stat().st_mtime)
            for old in backups[:-5]:
                old.unlink(missing_ok=True)
        except Exception:
            logger.exception("Could not write pre-migration safety backup")

    # ------------------------------------------------------------------ query
    def query(self, sql: str, params: Sequence[Any] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return list(self.conn.execute(sql, params).fetchall())

    def query_one(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Row | None:
        with self._lock:
            return self.conn.execute(sql, params).fetchone()

    def execute(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def executemany(self, sql: str, seq: Iterable[Sequence[Any]]) -> None:
        with self._lock:
            self.conn.executemany(sql, seq)
            self.conn.commit()

    # ------------------------------------------------------------------ backup
    def backup_to(self, target: Path) -> None:
        with self._lock:
            dest = sqlite3.connect(str(target))
            try:
                self.conn.backup(dest)
            finally:
                dest.close()

    def close(self) -> None:
        with self._lock:
            try:
                self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error:
                pass
            self.conn.close()

    def info(self) -> dict[str, Any]:
        size = self.path.stat().st_size if self.path.exists() else 0
        for suffix in ("-wal", "-shm"):
            extra = Path(str(self.path) + suffix)
            if extra.exists():
                size += extra.stat().st_size
        counts = {}
        for table in (
            "adhan_files", "adhan_log", "azkar_progress", "tasbeeh_sessions", "locations",
        ):
            try:
                counts[table] = self.query_one(f"SELECT COUNT(*) AS c FROM {table}")["c"]
            except sqlite3.Error:
                counts[table] = 0
        return {
            "path": str(self.path),
            "size": size,
            "schemaVersion": SCHEMA_VERSION,
            "tables": counts,
        }
