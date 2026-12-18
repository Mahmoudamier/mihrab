"""QWebChannel bridge: the single, JSON-based API between the UI and Python."""
from __future__ import annotations

import json
import logging
import sys
import threading
from datetime import date as Date
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from zoneinfo import available_timezones

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QFileDialog

from ..core import startup
from ..core.audio import AudioService
from ..core.azkar import AzkarService
from ..core.backup import BackupService
from ..core.cities import city_service
from ..core.db import Database
from ..core.hijri import HijriService
from ..core.location import LocationError, detect_location
from ..core.paths import APP_NAME_AR, APP_VERSION, USER_HOME
from ..core.prayer.methods import ASR_AR, HIGH_LAT_AR
from ..core.prayer.service import PrayerService
from ..core.scheduler import Scheduler
from ..core.settings import Settings
from ..core.tasbeeh import TasbeehService

logger = logging.getLogger(__name__)


class Bridge(QObject):
    event = Signal(str, str)

    def __init__(self, ctx: dict[str, Any]):
        super().__init__()
        self.ctx = ctx
        self.db: Database = ctx["db"]
        self.settings: Settings = ctx["settings"]
        self.prayer: PrayerService = ctx["prayer"]
        self.azkar: AzkarService = ctx["azkar"]
        self.tasbeeh: TasbeehService = ctx["tasbeeh"]
        self.audio: AudioService = ctx["audio"]
        self.scheduler: Scheduler = ctx["scheduler"]
        self.backup: BackupService = ctx["backup"]
        self.updates = ctx.get("updates")
        self.hijri = HijriService(lambda: self.settings.get("hijri_adjust") or 0)
        self.cities = city_service()
        self.host = ctx.get("host") or ctx.get("window")
        self._locating = False
        self._handlers: dict[str, Callable[[dict], Any]] = {
            "bootstrap": self.bootstrap,
            "refresh": self.refresh,
            "settings": self.get_settings,
            "set_setting": self.set_setting,
            "set_settings": self.set_settings,
            "app_info": self.app_info,
            "search_cities": self.search_cities,
            "countries": self.countries,
            "timezones": self.timezones,
            "set_city": self.set_city,
            "set_location": self.set_location,
            "detect_location": self.detect_location,
            "prayer_times": self.prayer_times,
            "prayer_month": self.prayer_month,
            "azkar_categories": self.azkar_categories,
            "azkar_items": self.azkar_items,
            "azkar_increment": self.azkar_increment,
            "azkar_reset_item": self.azkar_reset_item,
            "azkar_reset_category": self.azkar_reset_category,
            "azkar_summary": self.azkar_summary,
            "tasbeeh_state": self.tasbeeh_state,
            "tasbeeh_increment": self.tasbeeh_increment,
            "tasbeeh_undo": self.tasbeeh_undo,
            "tasbeeh_reset": self.tasbeeh_reset,
            "tasbeeh_new": self.tasbeeh_new,
            "tasbeeh_daily": self.tasbeeh_daily,
            "hijri_today": self.hijri_today,
            "hijri_month": self.hijri_month,
            "hijri_adjust": self.hijri_adjust,
            "adhan_files": self.adhan_files,
            "adhan_import": self.adhan_import,
            "adhan_rename": self.adhan_rename,
            "adhan_delete": self.adhan_delete,
            "adhan_preview": self.adhan_preview,
            "adhan_stop": self.adhan_stop,
            "adhan_test": self.adhan_test,
            "adhan_logs": self.adhan_logs,
            "adhan_assign": self.adhan_assign,
            "audio_devices": self.audio_devices,
            "test_notification": self.test_notification,
            "set_startup": self.set_startup,
            "backup_export": self.backup_export,
            "backup_pick": self.backup_pick,
            "backup_restore": self.backup_restore,
            "reset_data": self.reset_data,
            "db_info": self.db_info,
            "open_data_folder": self.open_data_folder,
            "minimize_to_tray": self.minimize_to_tray,
            "quit": self.quit,
            "open_external": self.open_external,
            "widget_toggle": self.widget_toggle,
            "widget_state": self.widget_state,
            "update_status": self.update_status,
            "update_check": self.update_check,
            "update_download": self.update_download,
            "update_postpone": self.update_postpone,
            "update_install": self.update_install,
            "update_open": self.update_open,
        }
        if self.updates is not None:
            self.updates.state_changed.connect(lambda state: self.push("update_state", state))
            self.updates.progress.connect(
                lambda percent, detail: self.push("update_progress", {"percent": percent, "detail": detail})
            )

    # ------------------------------------------------------------------ entry
    @Slot(str, result=str)
    def request(self, payload: str) -> str:
        try:
            data = json.loads(payload or "{}")
            method = data.get("method", "")
            args = data.get("args") or {}
            handler = self._handlers.get(method)
            if not handler:
                return json.dumps({"ok": False, "error": f"unknown method: {method}"}, ensure_ascii=False)
            result = handler(args)
            return json.dumps({"ok": True, "data": result}, ensure_ascii=False, default=str)
        except Exception as exc:  # surface a helpful message to the UI
            logger.exception("Bridge request failed: %s", payload[:300])
            return json.dumps({"ok": False, "error": str(exc) or exc.__class__.__name__},
                              ensure_ascii=False)

    def push(self, name: str, payload: Any = None) -> None:
        self.event.emit(name, json.dumps(payload or {}, ensure_ascii=False, default=str))

    # --------------------------------------------------------------- bootstrap
    def _location(self) -> dict:
        return self.settings.get("location")

    def _location_out(self) -> dict:
        loc = self._location()
        return {
            "city": loc.get("city", ""), "cityEn": loc.get("cityEn") or loc.get("city", ""),
            "country": loc.get("country", ""), "countryEn": loc.get("countryEn") or loc.get("country", ""),
            "cc": loc.get("cc", ""), "lat": loc.get("lat"), "lon": loc.get("lon"),
            "tz": loc.get("tz"), "source": loc.get("source") or self.settings.get("location_source") or "manual",
            "accuracy": loc.get("accuracy"),
        }

    def app_info(self, args: dict | None = None) -> dict:
        return {
            "version": APP_VERSION,
            "nameAr": APP_NAME_AR,
            "nameEn": "Mihrab",
            "dataPath": str(USER_HOME),
            "frozen": bool(getattr(sys, "frozen", False)),
            "startupEnabled": startup.is_enabled(),
            "platform": sys.platform,
            "python": sys.version.split()[0],
        }

    def widget_state(self, args: dict | None = None) -> dict:
        widget = self.ctx.get("widget")
        return {
            "shown": bool(widget and widget.isVisible()),
            "enabled": bool(self.settings.get("floating_widget")),
            "alwaysOnTop": bool(self.settings.get("floating_always_on_top", True)),
        }

    def update_status(self, args: dict | None = None) -> dict:
        if self.updates is None:
            return {"configured": False, "error": "خدمة التحديثات غير مهيأة"}
        return self.updates.snapshot()

    def bootstrap(self, args: dict | None = None) -> dict:
        lang = self.settings.get("language") or "ar"
        today = self.prayer.today()
        return {
            "app": self.app_info(),
            "settings": self.settings.all(),
            "location": self._location_out(),
            "methods": self.prayer.methods(),
            "asrLabels": ASR_AR,
            "highLatLabels": HIGH_LAT_AR,
            "prayer": self.prayer.dashboard(),
            "hijri": self.hijri.today(today),
            "events": self.hijri.events(),
            "audioDevices": self.audio.devices(),
            "azkar": {
                "categories": self.azkar.categories(lang),
                "summary": self.azkar.summary(),
            },
            "tasbeeh": self.tasbeeh.state(),
            "adhan": {
                "files": self.audio.files(),
                "logs": self.scheduler.logs(20),
            },
            "countries": self.cities.countries_list(lang),
            "timezones": sorted(available_timezones()),
            "db": self.db.info(),
            "update": self.update_status(),
            "widget": self.widget_state(),
        }

    def refresh(self, args: dict | None = None) -> dict:
        today = self.prayer.today()
        return {
            "prayer": self.prayer.dashboard(),
            "hijri": self.hijri.today(today),
            "azkarSummary": self.azkar.summary(),
            "tasbeeh": self.tasbeeh.state(),
            "logs": self.scheduler.logs(20),
            "update": self.update_status(),
        }

    # ---------------------------------------------------------------- settings
    def get_settings(self, args: dict | None = None) -> dict:
        return self.settings.all()

    def set_setting(self, args: dict) -> dict:
        key = args["key"]
        value = args.get("value")
        if key == "start_with_windows":
            ok = startup.set_enabled(bool(value))
            if not ok:
                raise RuntimeError("تعذّر تعديل إعداد بدء التشغيل مع ويندوز")
        self.settings.set(key, value)
        self._apply_side_effects(key, value)
        return {"ok": True}

    def set_settings(self, args: dict) -> dict:
        values = args.get("values") or {}
        if "start_with_windows" in values:
            startup.set_enabled(bool(values["start_with_windows"]))
        self.settings.update(values)
        for key, value in values.items():
            self._apply_side_effects(key, value)
        return {"ok": True}

    def _apply_side_effects(self, key: str, value: Any) -> None:
        if key == "audio_output_device":
            self.audio.apply_output_setting()
            return
        widget = self.ctx.get("widget")
        if widget is None:
            return
        if key == "floating_widget":
            if value:
                widget.show_widget()
            else:
                widget.hide()
        elif key == "floating_always_on_top":
            widget.apply_flags()
        elif key == "floating_pos":
            widget._restore_position()

    # ---------------------------------------------------------------- location
    def search_cities(self, args: dict) -> list[dict]:
        return self.cities.search(
            args.get("q", ""), args.get("cc") or None,
            int(args.get("limit") or 40), self.settings.get("language") or "ar",
        )

    def countries(self, args: dict | None = None) -> list[dict]:
        return self.cities.countries_list(self.settings.get("language") or "ar")

    def timezones(self, args: dict | None = None) -> list[str]:
        return sorted(available_timezones())

    def _save_location(self, loc: dict) -> None:
        self.settings.set("location", loc)
        self.settings.set("location_source", loc.get("source") or "manual", emit=False)
        try:
            self.db.execute(
                "INSERT OR IGNORE INTO locations(label, country, city, lat, lon, tz, created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (f"{loc['city']}, {loc.get('country', '')}", loc.get("country", ""), loc.get("city", ""),
                 loc.get("lat"), loc.get("lon"), loc.get("tz"),
                 datetime.now().isoformat(timespec="seconds")),
            )
        except Exception:
            logger.exception("Could not save location history")

    def set_city(self, args: dict) -> dict:
        city = self.cities.by_id.get(int(args["id"]))
        if not city:
            raise ValueError("المدينة غير موجودة")
        loc = {
            "id": city["id"], "city": city["nameAr"], "cityEn": city["nameEn"],
            "country": self.cities.country_name(city["cc"], "ar"),
            "countryEn": self.cities.country_name(city["cc"], "en"),
            "cc": city["cc"], "lat": city["lat"], "lon": city["lon"], "tz": city["tz"],
            "source": "manual",
        }
        self._save_location(loc)
        return {"location": self._location_out(), "prayer": self.prayer.dashboard()}

    def set_location(self, args: dict) -> dict:
        try:
            lat = float(args["lat"])
            lon = float(args["lon"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("إحداثيات غير صحيحة")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("الإحداثيات خارج النطاق المسموح")
        tz = args.get("tz") or self.settings.get("location", {}).get("tz") or "Africa/Cairo"
        try:
            from zoneinfo import ZoneInfo

            ZoneInfo(tz)
        except Exception:
            raise ValueError("المنطقة الزمنية غير صحيحة")
        loc = {
            "id": None,
            "city": (args.get("city") or "").strip() or "موقع مخصص",
            "cityEn": (args.get("cityEn") or args.get("city") or "").strip() or "Custom location",
            "country": (args.get("country") or "").strip(),
            "countryEn": (args.get("countryEn") or args.get("country") or "").strip(),
            "cc": args.get("cc") or "",
            "lat": lat, "lon": lon, "tz": tz,
            "source": "manual",
        }
        self._save_location(loc)
        return {"location": self._location_out(), "prayer": self.prayer.dashboard()}

    def detect_location(self, args: dict | None = None) -> dict:
        if self._locating:
            return {"started": False, "message": "جارٍ تحديد الموقع بالفعل"}
        self._locating = True

        def worker() -> None:
            try:
                pos = detect_location()
                nearest = self.cities.nearest(pos["lat"], pos["lon"]) or {}
                loc = {
                    "id": nearest.get("id"),
                    "city": nearest.get("ar") or "موقع تلقائي",
                    "cityEn": nearest.get("en") or "Detected location",
                    "country": nearest.get("countryAr") or "",
                    "countryEn": nearest.get("countryEn") or "",
                    "cc": nearest.get("cc") or "",
                    "lat": pos["lat"],
                    "lon": pos["lon"],
                    "tz": nearest.get("tz") or self._location().get("tz") or "Africa/Cairo",
                    "source": "auto",
                    "accuracy": round(float(pos.get("accuracy") or 0), 0),
                }
                self._save_location(loc)
                self.push("location_result", {
                    "ok": True,
                    "location": self._location_out(),
                    "prayer": self.prayer.dashboard(),
                    "distanceKm": nearest.get("distanceKm"),
                    "message": "تم تحديد الموقع تلقائيًا وحفظه على جهازك فقط.",
                })
            except LocationError as exc:
                self.push("location_result", {"ok": False, "error": str(exc)})
            except Exception as exc:
                logger.exception("Location detection failed")
                self.push("location_result", {"ok": False, "error": f"تعذّر تحديد الموقع: {exc}"})
            finally:
                self._locating = False

        threading.Thread(target=worker, name="mihrab-location", daemon=True).start()
        return {"started": True}

    # ------------------------------------------------------------------ prayer
    def prayer_times(self, args: dict) -> dict:
        day = args.get("date")
        d = Date.fromisoformat(day) if day else self.prayer.today()
        return self.prayer.schedule(d)

    def prayer_month(self, args: dict) -> list[dict]:
        return self.prayer.month(int(args["year"]), int(args["month"]))

    # ------------------------------------------------------------------- azkar
    def azkar_categories(self, args: dict | None = None) -> list[dict]:
        return self.azkar.categories(self.settings.get("language") or "ar")

    def azkar_items(self, args: dict) -> dict:
        return self.azkar.items_for(args["category"], self.settings.get("language") or "ar")

    def azkar_increment(self, args: dict) -> dict:
        return self.azkar.increment(args["key"])

    def azkar_reset_item(self, args: dict) -> dict:
        return self.azkar.reset_item(args["key"])

    def azkar_reset_category(self, args: dict) -> dict:
        return self.azkar.reset_category(args["category"])

    def azkar_summary(self, args: dict | None = None) -> dict:
        return self.azkar.summary()

    # ----------------------------------------------------------------- tasbeeh
    def tasbeeh_state(self, args: dict | None = None) -> dict:
        return self.tasbeeh.state()

    def tasbeeh_increment(self, args: dict | None = None) -> dict:
        return self.tasbeeh.increment(1)

    def tasbeeh_undo(self, args: dict | None = None) -> dict:
        return self.tasbeeh.undo()

    def tasbeeh_reset(self, args: dict | None = None) -> dict:
        return self.tasbeeh.reset()

    def tasbeeh_new(self, args: dict) -> dict:
        return self.tasbeeh.new_session(args.get("dhikr", ""), int(args.get("target") or 33))

    def tasbeeh_daily(self, args: dict | None = None) -> list[dict]:
        return self.tasbeeh.daily()

    # ------------------------------------------------------------------- hijri
    def hijri_today(self, args: dict | None = None) -> dict:
        return self.hijri.today()

    def hijri_month(self, args: dict) -> dict:
        today = self.hijri.today()
        hy = int(args.get("year") or today["year"])
        hm = int(args.get("month") or today["month"])
        return self.hijri.month(hy, hm, self.settings.get("language") or "ar")

    def hijri_adjust(self, args: dict) -> dict:
        delta = int(args.get("delta") or 0)
        current = int(self.settings.get("hijri_adjust") or 0)
        value = max(-3, min(3, current + delta))
        self.settings.set("hijri_adjust", value)
        return {"adjust": value, "today": self.hijri.today()}

    # ------------------------------------------------------------------- adhan
    def adhan_files(self, args: dict | None = None) -> dict:
        return {"files": self.audio.files(), "logs": self.scheduler.logs(40), "playing": self.audio.is_playing()}

    def adhan_import(self, args: dict) -> dict:
        path = args.get("path")
        if not path:
            path, _ = QFileDialog.getOpenFileName(
                self.host, "اختر ملف الأذان", str(Path.home()),
                "Audio (*.mp3 *.wav *.ogg *.oga *.m4a *.aac *.flac *.opus *.wma)",
            )
        if not path:
            return {"cancelled": True}
        result = self.audio.import_file(path, args.get("name"))
        return {"cancelled": False, "file": result, "files": self.audio.files()}

    def adhan_rename(self, args: dict) -> dict:
        self.audio.rename(int(args["id"]), args.get("name", ""))
        return {"files": self.audio.files()}

    def adhan_delete(self, args: dict) -> dict:
        self.audio.delete(int(args["id"]))
        return {"files": self.audio.files()}

    def adhan_preview(self, args: dict) -> dict:
        return self.audio.preview(int(args["id"]))

    def adhan_stop(self, args: dict | None = None) -> dict:
        self.audio.stop()
        return {"ok": True}

    def adhan_test(self, args: dict) -> dict:
        return self.scheduler.test_adhan(args.get("prayer") or "fajr")

    def adhan_logs(self, args: dict | None = None) -> list[dict]:
        return self.scheduler.logs(int((args or {}).get("limit") or 60))

    def adhan_assign(self, args: dict) -> dict:
        prayer = args.get("prayer")
        value = args.get("value")
        amap = self.settings.get("adhan_map") or {}
        if prayer == "all":
            amap = {p: value for p in amap}
        elif prayer:
            amap[prayer] = value
        self.settings.set("adhan_map", amap)
        return {"adhan_map": amap}

    def audio_devices(self, args: dict | None = None) -> dict:
        self.audio.refresh_devices()
        return {
            "devices": self.audio.devices(),
            "selected": self.settings.get("audio_output_device") or "default",
            "active": self.audio.active_device_name(),
        }

    def test_notification(self, args: dict | None = None) -> dict:
        lang = self.settings.get("language") or "ar"
        self.ctx["notify"].toast(
            "مِحراب" if lang == "ar" else "Mihrab",
            "هكذا ستظهر تذكيرات الصلاة والأذكار." if lang == "ar"
            else "This is how prayer and azkar reminders appear.",
        )
        return {"ok": True}

    # ------------------------------------------------------------------ system
    def set_startup(self, args: dict) -> dict:
        enabled = bool(args.get("enabled"))
        if not startup.set_enabled(enabled):
            raise RuntimeError("تعذّر تعديل إعداد بدء التشغيل")
        self.settings.set("start_with_windows", enabled, emit=False)
        return {"enabled": enabled}

    def backup_export(self, args: dict) -> dict:
        default = str(USER_HOME / "backups" / self.backup.default_name())
        path, _ = QFileDialog.getSaveFileName(
            self.host, "حفظ نسخة احتياطية", default, "Mihrab Backup (*.zip)"
        )
        if not path:
            return {"cancelled": True}
        result = self.backup.export(path)
        return {"cancelled": False, **result}

    def backup_pick(self, args: dict) -> dict:
        path, _ = QFileDialog.getOpenFileName(
            self.host, "اختر نسخة احتياطية", str(USER_HOME / "backups"),
            "Mihrab Backup (*.zip)",
        )
        if not path:
            return {"cancelled": True}
        return {"cancelled": False, "path": path, "manifest": self.backup.validate(path)}

    def backup_restore(self, args: dict) -> dict:
        path = args.get("path")
        if not path:
            raise ValueError("لم يتم اختيار نسخة احتياطية")
        self.scheduler.stop()
        self.backup.restore(path)
        self.host.relaunch(after="restore")
        return {"ok": True}

    def reset_data(self, args: dict) -> dict:
        self.scheduler.stop()
        self.audio.stop()
        self.host.reset_and_relaunch()
        return {"ok": True}

    def db_info(self, args: dict | None = None) -> dict:
        info = self.db.info()
        info["dataPath"] = str(USER_HOME)
        info["audioFiles"] = len(self.audio.files())
        info["backups"] = len(list((USER_HOME / "backups").glob("*.zip")))
        return info

    def open_data_folder(self, args: dict | None = None) -> dict:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(USER_HOME)))
        return {"ok": True}

    def open_external(self, args: dict) -> dict:
        url = args.get("url", "")
        if url.startswith(("http://", "https://")):
            QDesktopServices.openUrl(QUrl(url))
        return {"ok": True}

    def minimize_to_tray(self, args: dict | None = None) -> dict:
        self.host.hide_to_tray()
        return {"ok": True}

    def quit(self, args: dict | None = None) -> dict:
        self.host.quit_app()
        return {"ok": True}

    # -------------------------------------------------------------- floating
    def widget_toggle(self, args: dict) -> dict:
        widget = self.ctx.get("widget")
        if widget is None:
            raise RuntimeError("الأداة العائمة غير متاحة")
        show = bool(args.get("show"))
        self.settings.set("floating_widget", show)
        if show:
            widget.show_widget()
        else:
            widget.hide()
        return self.widget_state()

    # --------------------------------------------------------------- updates
    def update_check(self, args: dict | None = None) -> dict:
        if self.updates is None:
            raise RuntimeError("خدمة التحديثات غير مهيأة")
        self.updates.check(manual=True)
        return self.updates.snapshot()

    def update_download(self, args: dict | None = None) -> dict:
        if self.updates is None:
            raise RuntimeError("خدمة التحديثات غير مهيأة")
        self.updates.download()
        return self.updates.snapshot()

    def update_postpone(self, args: dict | None = None) -> dict:
        if self.updates is None:
            raise RuntimeError("خدمة التحديثات غير مهيأة")
        self.updates.postpone()
        return self.updates.snapshot()

    def update_install(self, args: dict | None = None) -> dict:
        if self.updates is None:
            raise RuntimeError("خدمة التحديثات غير مهيأة")
        if not self.updates.queue_install():
            return {"ok": False, "error": self.updates.snapshot().get("error")}
        from PySide6.QtCore import QTimer

        # The installer is launched from the quit handler, once the window and
        # database are closed, so no files are locked during the update.
        QTimer.singleShot(100, self.host.quit_app)
        return {"ok": True}

    def update_open(self, args: dict | None = None) -> dict:
        url = self.updates.open_page() if self.updates else ""
        if url.startswith(("http://", "https://")):
            QDesktopServices.openUrl(QUrl(url))
        return {"ok": True}
