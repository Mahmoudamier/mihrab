"""Core service tests for Mihrab (no GUI).

Run:
    set MIHRAB_HOME=%TEMP%\mihrab-tests
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

# The data/user paths are resolved at import time, so isolate before importing.
TEST_HOME = Path(tempfile.mkdtemp(prefix="mihrab-tests-"))
os.environ["MIHRAB_HOME"] = str(TEST_HOME)

from app.core.azkar import AzkarService  # noqa: E402
from app.core.audio import choose_output_device, device_key  # noqa: E402
from app.core.backup import BackupService  # noqa: E402
from app.core.db import Database  # noqa: E402
from app.core.hijri import HijriService  # noqa: E402
from app.core.location import LocationError, _explain  # noqa: E402
from app.core.paths import APP_VERSION, BACKUP_DIR, DB_PATH  # noqa: E402
from app.core.prayer.service import PrayerService  # noqa: E402
from app.core.scheduler import Scheduler  # noqa: E402
from app.core.settings import Settings  # noqa: E402
from app.core.tasbeeh import TasbeehService  # noqa: E402
from app.core import updates as updates_mod  # noqa: E402
from app.core.updates import UpdateError, UpdateService, is_newer, parse_version  # noqa: E402
from app.ui.widget import days_label, remaining_days_label  # noqa: E402

from PySide6.QtCore import QObject, Signal  # noqa: E402


class FakeAudio(QObject):
    failed = Signal(str)
    finished = Signal()

    def __init__(self):
        super().__init__()
        self.mode = "idle"
        self.played: list[str] = []
        self.n = 0

    def is_playing(self):
        return False

    def play_adhan(self, prayer):
        self.n += 1
        self.played.append(prayer)
        return {"started": True, "file": f"{prayer}.mp3"}

    def stop(self):
        pass

    def chime_play(self):
        pass


class FakeNotify(QObject):
    def __init__(self):
        super().__init__()
        self.messages: list[tuple[str, str]] = []

    def toast(self, title, body):
        self.messages.append((title, body))


def make_services():
    db = Database(DB_PATH)
    settings = Settings(db)
    prayer = PrayerService(settings)
    azkar = AzkarService(db, settings)
    tasbeeh = TasbeehService(db, settings)
    backup = BackupService(db)
    return db, settings, prayer, azkar, tasbeeh, backup


class TestPrayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db, cls.settings, cls.prayer, *_ = make_services()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_cairo_known_times(self):
        day = self.prayer.day(date(2026, 12, 15))
        got = {k: v.strftime("%H:%M") for k, v in day.times.items()}
        self.assertEqual(got["fajr"], "05:11")
        self.assertEqual(got["sunrise"], "06:44")
        self.assertEqual(got["dhuhr"], "11:51")
        self.assertEqual(got["asr"], "14:38")
        self.assertEqual(got["maghrib"], "16:57")
        self.assertEqual(got["isha"], "18:20")

    def test_every_day_of_year_has_obligatory_times(self):
        from app.core.prayer.methods import OBLIGATORY

        d = date(2026, 1, 1)
        while d.year == 2026:
            day = self.prayer.day(d)
            for key in OBLIGATORY:
                self.assertIn(key, day.times, f"missing {key} on {d}")
            d += timedelta(days=17)

    def test_egypt_dst_offsets(self):
        tz = ZoneInfo("Africa/Cairo")
        self.assertEqual(datetime(2026, 4, 23, 12, tzinfo=tz).utcoffset(), timedelta(hours=2))
        self.assertEqual(datetime(2026, 4, 24, 12, tzinfo=tz).utcoffset(), timedelta(hours=3))
        self.assertEqual(datetime(2026, 10, 29, 12, tzinfo=tz).utcoffset(), timedelta(hours=3))
        self.assertEqual(datetime(2026, 10, 30, 12, tzinfo=tz).utcoffset(), timedelta(hours=2))
        before = self.prayer.day(date(2026, 4, 23)).times["dhuhr"]
        after = self.prayer.day(date(2026, 4, 24)).times["dhuhr"]
        mb = before.hour * 60 + before.minute
        ma = after.hour * 60 + after.minute
        self.assertEqual((ma - mb) % 1440, 60)

    def test_high_latitude(self):
        loc = self.settings.get("location")
        for city, lat, lon, tzname in [
            ("London", 51.5072, -0.1276, "Europe/London"),
            ("Oslo", 59.9139, 10.7522, "Europe/Oslo"),
        ]:
            self.settings.set("location", {**loc, "city": city, "lat": lat, "lon": lon, "tz": tzname})
            day = self.prayer.day(date(2026, 6, 21))
            for key in ("fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha"):
                self.assertIn(key, day.times, f"{city} missing {key}")
        self.settings.set("location", loc)

    def test_methods_and_adjustments(self):
        methods = {m["id"] for m in self.prayer.methods()}
        self.assertIn("EGYPT", methods)
        self.assertIn("MWL", methods)
        base = self.prayer.day(date(2026, 12, 15)).times["fajr"]
        self.settings.set("adjustments", {**self.settings.get("adjustments"), "fajr": 7})
        shifted = self.prayer.day(date(2026, 12, 15)).times["fajr"]
        self.assertEqual((shifted - base).total_seconds(), 7 * 60)
        self.settings.set("adjustments", {**self.settings.get("adjustments"), "fajr": 0})

    def test_next_prayer_payload(self):
        nxt = self.prayer.next_prayer()
        self.assertTrue(nxt)
        self.assertIn("at", nxt)
        self.assertIn("key", nxt)
        self.assertGreaterEqual(nxt["remaining"], 0)
        self.assertGreaterEqual(nxt["progress"], 0)

    def test_section_removals_are_gone(self):
        self.assertFalse(hasattr(self.prayer, "qibla"))
        for module in ("quran", "tracker", "qibla"):
            with self.assertRaises(ImportError):
                __import__(f"app.core.{module}")


class TestHijri(unittest.TestCase):
    def test_known_dates(self):
        h = HijriService(lambda: 0)
        got = h.today(date(2026, 12, 14))
        self.assertEqual((got["year"], got["month"], got["day"]), (1448, 7, 5))
        got = h.today(date(2026, 12, 15))
        self.assertEqual((got["year"], got["month"], got["day"]), (1448, 7, 6))
        self.assertEqual(got["monthAr"], "رجب")

    def test_month_grid_matches_today(self):
        h = HijriService(lambda: 0)
        month = h.month(1448, 7)
        self.assertEqual(month["length"], 30)
        today = [d for d in month["days"] if d["isToday"]]
        self.assertTrue(today)
        self.assertEqual(today[0]["gregorian"], date.today().isoformat())
        self.assertEqual(month["start"], "2026-12-10")

    def test_adjustment_and_occasions(self):
        adjust = {"v": 0}
        h = HijriService(lambda: adjust["v"])
        base = h.today(date(2026, 12, 15))["day"]
        adjust["v"] = 1
        self.assertEqual(h.today(date(2026, 12, 15))["day"], base + 1)
        adjust["v"] = 0
        month = h.month(1448, 7)
        occ = {o["day"]: o["ar"] for o in month["occasions"]}
        self.assertIn(27, occ)
        self.assertIn("الإسراء", occ[27])
        self.assertEqual(month["days"][26]["occasion"], occ[27])


class TestAzkarTasbeeh(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db, cls.settings, cls.prayer, cls.azkar, cls.tasbeeh, _ = make_services()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_azkar_categories_and_counts(self):
        cats = self.azkar.categories()
        self.assertEqual(len(cats), 6)
        self.assertEqual(sum(c["count"] for c in cats), 86)
        summary = self.azkar.summary()
        self.assertEqual(summary["total"], 86)

    def test_azkar_increment_and_reset(self):
        self.azkar.reset_category("morning")
        items = self.azkar.items_for("morning")
        first = items["items"][0]
        key, repeat = first["key"], first["repeat"]
        res = self.azkar.increment(key)
        self.assertEqual(res["count"], 1)
        for _ in range(repeat + 3):
            res = self.azkar.increment(key)
        self.assertEqual(res["count"], repeat)
        self.assertTrue(res["completed"])
        self.assertIn("morning", key)
        self.assertFalse(any(i["completed"] for i in self.azkar.items_for("evening")["items"]))
        self.azkar.reset_item(key)
        self.assertEqual(self.azkar.items_for("morning")["items"][0]["count"], 0)

    def test_tasbeeh(self):
        st = self.tasbeeh.new_session("سُبْحَانَ اللَّهِ", 33)
        self.assertEqual(st["session"]["count"], 0)
        st = self.tasbeeh.increment(3)
        self.assertEqual(st["session"]["count"], 3)
        st = self.tasbeeh.undo()
        self.assertEqual(st["session"]["count"], 2)
        st = self.tasbeeh.reset()
        self.assertEqual(st["session"]["count"], 0)
        for _ in range(5):
            st = self.tasbeeh.increment(1)
        self.assertEqual(st["session"]["count"], 5)
        self.assertGreaterEqual(st["today"], 5)
        st2 = self.tasbeeh.new_session("الْحَمْدُ لِلَّهِ", 100)
        self.assertEqual(st2["session"]["target"], 100)
        self.assertEqual(len(st2["history"]), 1)
        self.assertEqual(len(self.tasbeeh.daily()), 1)


class TestScheduler(unittest.TestCase):
    def setUp(self):
        self.db, self.settings, self.prayer, *_ = make_services()
        self.db.execute("DELETE FROM adhan_log")
        self.settings.set("notifications_enabled", False)
        self.settings.set("adhan_enabled", True)
        self.settings.set("adhan_prayers", {"fajr": True, "dhuhr": True, "asr": True,
                                            "maghrib": True, "isha": True})
        self.audio = FakeAudio()
        self.notify = FakeNotify()
        self.scheduler = Scheduler(self.db, self.settings, self.prayer, self.audio, self.notify)
        self.day = self.prayer.day(self.prayer.today())
        self.fajr = self.day.times["fajr"]

    def tearDown(self):
        self.db.close()

    def test_no_duplicate_adhan(self):
        self.prayer.now = lambda: self.fajr + timedelta(seconds=20)
        self.scheduler.tick()
        self.scheduler.tick()
        rows = self.db.query("SELECT * FROM adhan_log WHERE kind='adhan'")
        self.assertEqual(len(rows), 1)
        self.assertEqual(self.audio.n, 1)
        self.assertEqual(rows[0]["status"], "started")

    def test_resume_plays_missed_adhan_once(self):
        self.prayer.now = lambda: self.fajr + timedelta(seconds=300)
        self.scheduler._last_utc = datetime.now(ZoneInfo("UTC")) - timedelta(minutes=7)
        self.scheduler.tick()
        self.scheduler.tick()
        rows = self.db.query("SELECT * FROM adhan_log WHERE kind='adhan'")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "started")

    def test_disabled_prayer_logged_but_silent(self):
        self.settings.set("adhan_prayers", {"fajr": False})
        self.prayer.now = lambda: self.fajr + timedelta(seconds=20)
        self.scheduler.tick()
        rows = self.db.query("SELECT * FROM adhan_log WHERE kind='adhan'")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "disabled")
        self.assertEqual(self.audio.n, 0)

    def test_pre_notification_once(self):
        self.settings.set("notifications_enabled", True)
        self.settings.set("notify_before_minutes", 10)
        self.prayer.now = lambda: self.fajr - timedelta(minutes=5)
        self.scheduler.tick()
        self.scheduler.tick()
        pre = self.db.query("SELECT * FROM adhan_log WHERE kind='pre'")
        self.assertEqual(len(pre), 1)
        self.assertEqual(len(self.notify.messages), 1)
        self.assertIn("اقترب", self.notify.messages[0][0])

    def test_next_tooltip_has_prayer_name(self):
        text = self.scheduler.next_tooltip()
        self.assertTrue(any(name in text for name in ("الفجر", "الظهر", "العصر", "المغرب", "العشاء")))


class TestDatabaseMigration(unittest.TestCase):
    def setUp(self):
        self.path = TEST_HOME / "legacy" / "mihrab.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.path))
        conn.executescript("""
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            INSERT INTO meta(key,value) VALUES('schema_version','1');
            CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            INSERT INTO settings(key,value) VALUES('language','"ar"');
            CREATE TABLE quran_bookmarks (id INTEGER PRIMARY KEY, surah INTEGER, ayah INTEGER);
            CREATE TABLE quran_read_log (date TEXT, surah INTEGER, ayah INTEGER);
            CREATE TABLE quran_sessions (id INTEGER PRIMARY KEY);
            CREATE TABLE prayer_records (date TEXT, prayer TEXT, status TEXT);
            CREATE TABLE azkar_progress (item_key TEXT, date TEXT, count INTEGER);
            CREATE TABLE tasbeeh_sessions (id INTEGER PRIMARY KEY, dhikr TEXT);
            CREATE TABLE adhan_files (id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE adhan_log (id INTEGER PRIMARY KEY, date TEXT, prayer TEXT, kind TEXT);
            CREATE TABLE locations (id INTEGER PRIMARY KEY, lat REAL);
        """)
        conn.commit()
        conn.close()

    def test_v2_drops_legacy_tables_and_keeps_data(self):
        db = Database(self.path)
        try:
            names = {r[0] for r in db.query("SELECT name FROM sqlite_master WHERE type='table'")}
            for table in ("quran_bookmarks", "quran_read_log", "quran_sessions", "prayer_records"):
                self.assertNotIn(table, names)
            self.assertIn("azkar_progress", names)
            self.assertEqual(Settings(db).get("language"), "ar")
            self.assertEqual(db.info()["schemaVersion"], 2)
        finally:
            db.close()
        backups = list(BACKUP_DIR.glob("pre-update-v2-*.db"))
        self.assertTrue(backups, "expected a safety backup before destructive migration")


class TestBackupSettings(unittest.TestCase):
    def setUp(self):
        self.db, self.settings, self.prayer, self.azkar, self.tasbeeh, self.backup = make_services()

    def tearDown(self):
        try:
            self.db.close()
        except Exception:
            pass

    def test_settings_persist(self):
        self.settings.set("adhan_volume", 65)
        self.settings.set("hijri_adjust", 2)
        self.settings.set("floating_widget", True)
        self.settings.set("update_check_auto", False)
        path = DB_PATH
        self.db.close()
        db2 = Database(path)
        settings2 = Settings(db2)
        self.assertEqual(settings2.get("adhan_volume"), 65)
        self.assertEqual(settings2.get("hijri_adjust"), 2)
        self.assertTrue(settings2.get("floating_widget"))
        self.assertFalse(settings2.get("update_check_auto"))
        db2.close()
        self.db = Database(path)

    def test_backup_restore_keeps_azkar_and_tasbeeh(self):
        self.settings.set("adhan_volume", 55)
        self.azkar.reset_category("morning")
        key = self.azkar.items_for("morning")["items"][0]["key"]
        self.azkar.increment(key)
        self.tasbeeh.new_session("سُبْحَانَ اللَّهِ", 33)
        self.tasbeeh.increment(2)
        archive = TEST_HOME / "backup-test.mihrab.zip"
        info = self.backup.export(archive)
        self.assertTrue(archive.exists())
        self.assertGreater(info["size"], 0)
        manifest = self.backup.validate(archive)
        self.assertEqual(manifest["app"], "Mihrab")
        self.settings.set("adhan_volume", 10)
        self.azkar.reset_category("morning")
        self.backup.restore(archive)
        # The real app relaunches after a restore, so services are rebuilt on
        # the restored database rather than reusing closed connections.
        self.db, self.settings, self.prayer, self.azkar, self.tasbeeh, self.backup = make_services()
        restored = Settings(self.db)
        self.assertEqual(restored.get("adhan_volume"), 55)
        self.assertEqual(self.azkar.items_for("morning")["items"][0]["count"], 1)
        self.assertEqual(self.tasbeeh.state()["session"]["count"], 2)

    def test_invalid_backup_rejected(self):
        bogus = TEST_HOME / "bogus.zip"
        bogus.write_bytes(b"not a zip")
        with self.assertRaises(ValueError):
            self.backup.validate(bogus)


class TestUpdates(unittest.TestCase):
    def test_version_compare(self):
        self.assertTrue(is_newer("1.2.0", "1.1.9"))
        self.assertTrue(is_newer("v2.0", "1.9.9"))
        self.assertFalse(is_newer("1.0.0", "1.0.0"))
        self.assertFalse(is_newer("1.0.0", "1.1.0"))
        self.assertEqual(parse_version("v1.10.3-beta"), (1, 10, 3))
        self.assertEqual(parse_version("1.0"), (1, 0))

    def test_snapshot_defaults(self):
        db, settings, *_ = make_services()
        try:
            service = UpdateService(settings)
            snap = service.snapshot()
            self.assertEqual(snap["current"], updates_mod.APP_VERSION)
            self.assertIn("configured", snap)
            self.assertFalse(snap["downloading"])
            self.assertFalse(snap["ready"])
        finally:
            db.close()

    def test_hash_verification(self):
        db, settings, *_ = make_services()
        try:
            service = UpdateService(settings)
            target = TEST_HOME / "setup-test.exe"
            target.write_bytes(b"mihrab installer bytes")
            good = hashlib.sha256(target.read_bytes()).hexdigest()
            release = {"digest": "sha256:" + good}
            service._verify(target, release)  # must not raise
            self.assertTrue(target.exists())
            bad = {"digest": "sha256:" + ("0" * 64)}
            with self.assertRaises(UpdateError):
                service._verify(target, bad)
            self.assertFalse(target.exists())
        finally:
            db.close()

    def test_download_requires_published_hash(self):
        db, settings, *_ = make_services()
        try:
            service = UpdateService(settings)
            service._latest = {"version": "99.0.0", "assetUrl": "https://example.invalid/x.exe"}
            service.download()
            self.assertIn("SHA-256", service.snapshot()["error"])
        finally:
            db.close()

    def test_signature_fails_closed_when_public_key_is_bundled(self):
        db, settings, *_ = make_services()
        try:
            service = UpdateService(settings)
            target = TEST_HOME / "setup-sig.exe"
            target.write_bytes(b"mihrab installer bytes")
            digest = "sha256:" + hashlib.sha256(target.read_bytes()).hexdigest()
            pubkey = "A" * 43 + "="  # any non-empty key switches signing on
            with mock.patch.dict(os.environ, {"MIHRAB_UPDATE_PUBKEY": pubkey}):
                # 1) a newer release without a published signature is rejected
                with self.assertRaises(UpdateError):
                    service._verify(target, {"digest": digest})
                self.assertFalse(target.exists())

                # 2) an invalid signature is rejected and the file is deleted
                target.write_bytes(b"mihrab installer bytes")
                with mock.patch.object(service, "_verify_signature", side_effect=ValueError("bad")):
                    with self.assertRaises(UpdateError):
                        service._verify(target, {"digest": digest, "sigUrl": "https://example.invalid/x.sig"})
                self.assertFalse(target.exists())

                # 3) a valid signature is recorded
                target.write_bytes(b"mihrab installer bytes")
                release = {"digest": digest, "sigUrl": "https://example.invalid/x.sig"}
                with mock.patch.object(service, "_verify_signature", return_value=None):
                    service._verify(target, release)
                self.assertEqual(release["verified"], "signature")
                self.assertTrue(target.exists())

                # 4) a published signature without a bundled key is also rejected
                with mock.patch.object(updates_mod, "_load_public_key", return_value=""):
                    with self.assertRaises(UpdateError):
                        service._verify(target, {"digest": digest, "sigUrl": "https://example.invalid/x.sig"})
                self.assertFalse(target.exists())
        finally:
            db.close()

    def test_real_ed25519_signature_roundtrip(self):
        import base64

        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        private = Ed25519PrivateKey.generate()
        public_b64 = base64.b64encode(private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )).decode()
        target = TEST_HOME / "signed-setup.exe"
        target.write_bytes(b"signed installer payload")
        signature = private.sign(target.read_bytes())

        class _Response:
            def __init__(self, data):
                self._data = data

            def read(self):
                return self._data

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        db, settings, *_ = make_services()
        try:
            service = UpdateService(settings)
            with mock.patch.object(updates_mod.urllib.request, "urlopen", return_value=_Response(signature)):
                service._verify_signature(target, "https://example.invalid/x.sig", public_b64)
                target.write_bytes(b"tampered installer payload")
                with self.assertRaises(Exception):
                    service._verify_signature(target, "https://example.invalid/x.sig", public_b64)
        finally:
            db.close()

    def test_release_assets_select_root_installer_name(self):
        db, settings, *_ = make_services()
        try:
            service = UpdateService(settings)
            _parts = APP_VERSION.split(".")
            newer_version = f"{_parts[0]}.{int(_parts[1]) + 1}.0" if len(_parts) > 1 else f"{APP_VERSION}.1"
            payload = {
                "tag_name": f"v{newer_version}",
                "body": "Release notes",
                "html_url": f"https://github.com/example/mihrab/releases/tag/v{newer_version}",
                "published_at": "2026-12-16T00:00:00Z",
                "assets": [
                    {
                        "name": "MIHRAB-Setup.exe",
                        "size": 123456,
                        "browser_download_url": "https://example.invalid/MIHRAB-Setup.exe",
                        "digest": "sha256:" + "a" * 64,
                    },
                    {
                        "name": "MIHRAB-Setup.exe.sha256",
                        "size": 90,
                        "browser_download_url": "https://example.invalid/MIHRAB-Setup.exe.sha256",
                    },
                    {
                        "name": "MIHRAB-Setup.exe.sig",
                        "size": 64,
                        "browser_download_url": "https://example.invalid/MIHRAB-Setup.exe.sig",
                    },
                ],
            }
            with mock.patch.object(service, "_fetch_json", return_value=payload):
                release = service._fetch_latest()
            self.assertEqual(release["assetName"], "MIHRAB-Setup.exe")
            self.assertEqual(release["version"], newer_version)
            self.assertEqual(release["digest"], "a" * 64)
            self.assertTrue(release["sigUrl"].endswith("MIHRAB-Setup.exe.sig"))
            self.assertTrue(release["checksumUrl"].endswith("MIHRAB-Setup.exe.sha256"))
            self.assertTrue(is_newer(release["version"]))
        finally:
            db.close()

    def test_install_is_deferred_until_quit(self):
        db, settings, *_ = make_services()
        try:
            service = UpdateService(settings)
            target = TEST_HOME / "queued-setup.exe"
            target.write_bytes(b"x")
            service._downloaded = target
            spawned = []
            with mock.patch.object(updates_mod.subprocess, "Popen", side_effect=lambda *a, **k: spawned.append(a)):
                self.assertTrue(service.queue_install())
                self.assertEqual(spawned, [], "installer must not start while the app is still running")
                self.assertTrue(service.launch_pending())
                self.assertEqual(len(spawned), 1)
                self.assertFalse(service.launch_pending(), "pending installer is launched only once")
            service._downloaded = None
            self.assertFalse(service.queue_install())
        finally:
            db.close()


class TestHijriEvents(unittest.TestCase):
    def test_event_catalog(self):
        keys = [e["key"] for e in HijriService(lambda: 0).events()]
        for key in ("ramadan", "eid_fitr", "eid_adha", "arafah", "ashura", "hijri_new_year"):
            self.assertIn(key, keys)

    def test_next_ramadan(self):
        ev = HijriService(lambda: 0).next_event("ramadan", date(2026, 12, 18))
        self.assertEqual(ev["key"], "ramadan")
        self.assertEqual(ev["date"], "2027-02-08")
        self.assertEqual(ev["days"], 52)
        self.assertEqual(ev["hijri"]["day"], 1)
        self.assertEqual(ev["hijri"]["month"], 9)
        self.assertFalse(ev["isToday"])

    def test_auto_picks_earliest_event(self):
        h = HijriService(lambda: 0)
        today = date(2026, 12, 18)
        ev = h.next_event("auto", today)
        self.assertEqual(ev["key"], "isra_miraj")
        self.assertEqual(ev["date"], "2027-01-05")
        for e in h.events():
            other = h.next_event(e["key"], today)
            self.assertGreaterEqual(other["date"], ev["date"])

    def test_event_today_and_rollover(self):
        h = HijriService(lambda: 0)
        today = h.next_event("ramadan", date(2027, 2, 8))
        self.assertTrue(today["isToday"])
        self.assertEqual(today["days"], 0)
        after = h.next_event("ramadan", date(2027, 2, 9))
        self.assertEqual(after["hijriYear"], 1449)
        self.assertEqual(after["date"], "2028-01-28")
        self.assertEqual(after["days"], 353)

    def test_hijri_adjust_shifts_event(self):
        shifted = HijriService(lambda: 1).next_event("ramadan", date(2026, 12, 18))
        self.assertEqual(shifted["date"], "2027-02-07")
        self.assertEqual(shifted["days"], 51)

    def test_unknown_event_falls_back_to_auto(self):
        ev = HijriService(lambda: 0).next_event("does_not_exist", date(2026, 12, 18))
        self.assertEqual(ev["key"], "isra_miraj")


class TestWidgetHelpers(unittest.TestCase):
    def test_days_label_arabic(self):
        self.assertEqual(days_label(0, "ar"), "اليوم")
        self.assertEqual(days_label(1, "ar"), "غدًا")
        self.assertEqual(days_label(2, "ar"), "بعد يومين")
        self.assertEqual(days_label(5, "ar"), "بعد 5 أيام")
        self.assertEqual(days_label(11, "ar"), "بعد 11 يومًا")
        self.assertEqual(days_label(52, "ar"), "بعد 52 يومًا")

    def test_days_label_english(self):
        self.assertEqual(days_label(0, "en"), "Today")
        self.assertEqual(days_label(1, "en"), "Tomorrow")
        self.assertEqual(days_label(9, "en"), "in 9 days")

    def test_remaining_days_label(self):
        self.assertEqual(remaining_days_label(1, "ar"), "بعد يوم")
        self.assertEqual(remaining_days_label(2, "ar"), "بعد يومين")
        self.assertEqual(remaining_days_label(5, "ar"), "بعد 5 أيام")
        self.assertEqual(remaining_days_label(51, "ar"), "بعد 51 يومًا")
        self.assertEqual(remaining_days_label(1, "en"), "in 1 day")
        self.assertEqual(remaining_days_label(51, "en"), "in 51 days")

    def test_widget_and_audio_setting_defaults(self):
        db, settings, *_ = make_services()
        try:
            self.assertTrue(settings.get("floating_show_prayer"))
            self.assertTrue(settings.get("floating_show_hijri"))
            self.assertTrue(settings.get("floating_show_event"))
            self.assertEqual(settings.get("floating_event"), "auto")
            self.assertEqual(settings.get("audio_output_device"), "default")
        finally:
            db.close()


class _FakeDevice:
    def __init__(self, key, name="", default=False, null=False):
        self._key = key
        self._name = name
        self._default = default
        self._null = null

    def id(self):
        return self._key.encode()

    def description(self):
        return self._name

    def isDefault(self):
        return self._default

    def isNull(self):
        return self._null


class TestAudioRouting(unittest.TestCase):
    def test_choose_prefers_pinned_then_default_then_first(self):
        speakers = _FakeDevice("spk", "Speakers", default=True)
        headphones = _FakeDevice("hp", "Headphones")
        devices = [speakers, headphones]
        self.assertIs(choose_output_device(devices, "default", speakers), speakers)
        self.assertIs(choose_output_device(devices, "hp", speakers), headphones)
        # pinned device unplugged -> fall back to the active system default
        self.assertIs(choose_output_device([speakers], "hp", speakers), speakers)
        # no default reported -> first available
        self.assertIs(choose_output_device([headphones], "default", None), headphones)
        self.assertIsNone(choose_output_device([], "default", None))

    def test_null_default_is_ignored(self):
        headphones = _FakeDevice("hp", "Headphones", default=True)
        null = _FakeDevice("", "", null=True)
        self.assertIs(choose_output_device([headphones], "default", null), headphones)

    def test_device_key_handles_null_and_missing(self):
        self.assertEqual(device_key(_FakeDevice("abc")), "abc")
        self.assertEqual(device_key(None), "")
        self.assertEqual(device_key(_FakeDevice("x", null=True)), "")


class TestLocationErrors(unittest.TestCase):
    def test_service_disabled_message(self):
        exc = OSError("The service cannot be started")
        exc.winerror = -2147023838
        self.assertIn("خدمة الموقع", _explain(exc))

    def test_generic_error_is_wrapped(self):
        self.assertTrue(_explain(RuntimeError("boom")).startswith("تعذّر تحديد الموقع"))
        with self.assertRaises(LocationError):
            raise LocationError("x")


class TestSourceHygiene(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_entry_point_imports(self):
        # The UI flow harness builds the services itself, so main.py is only
        # covered here; this catches wrong Qt module imports (e.g. QLocalServer
        # lives in QtNetwork, not QtCore).
        import importlib

        module = importlib.import_module("app.main")
        self.assertTrue(callable(module.main))
        self.assertTrue(callable(module.hold_instance_mutex))

    def test_no_mojibake_in_user_facing_sources(self):
        markers = ("Ø", "Ù", "Ã")
        offenders = []
        paths = list((self.ROOT / "app").rglob("*.py")) + list((self.ROOT / "app" / "ui" / "web").rglob("*.js"))
        paths += list((self.ROOT / "app" / "ui" / "web").rglob("*.css"))
        paths += list((self.ROOT / "app" / "ui" / "web").rglob("*.html"))
        for path in paths:
            if "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for marker in markers:
                if marker in text:
                    offenders.append(f"{path.relative_to(self.ROOT)} ({marker})")
                    break
        self.assertEqual(offenders, [], f"mojibake text found in: {offenders}")

    def test_runtime_dependencies_are_declared(self):
        text = (self.ROOT / "requirements.txt").read_text(encoding="utf-8")
        for package in ("PySide6", "cryptography", "hijridate", "tzdata"):
            self.assertIn(package, text, f"{package} missing from requirements.txt")

    def test_build_script_publishes_root_installer(self):
        script = (self.ROOT / "build.ps1").read_text(encoding="utf-8")
        self.assertIn('Join-Path $root "MIHRAB-Setup.exe"', script)
        self.assertIn('Join-Path $root "dist-public"', script)
        self.assertIn("Copy-Item -Force $installer.FullName $rootInstaller", script)
        workflow = (self.ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("dist-public/MIHRAB-Setup.exe", workflow)
        self.assertNotIn("release/Mihrab-Setup-*.exe", workflow)

    def test_installer_bundles_its_language_file(self):
        iss = (self.ROOT / "installer" / "mihrab.iss").read_text(encoding="utf-8")
        self.assertIn('MessagesFile: "Arabic.isl"', iss)
        self.assertTrue((self.ROOT / "installer" / "Arabic.isl").exists())
        self.assertIn("AppMutex=Mihrab.App.SingleInstance", iss)
        self.assertIn("Check: WizardSilent", iss)


def tearDownModule():
    shutil.rmtree(TEST_HOME, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
