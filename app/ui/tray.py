"""System tray icon with a live countdown tooltip and explicit exit."""
from __future__ import annotations

import logging
from datetime import datetime

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ..core.paths import ICON_PATH, TRAY_ICON_PATH
from ..core.prayer.methods import PRAYER_AR, PRAYER_EN

logger = logging.getLogger(__name__)


class Tray(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.ctx = window.ctx
        self.settings = window.ctx["settings"]
        self.prayer = window.ctx["prayer"]
        icon = QIcon(str(ICON_PATH)) if ICON_PATH.exists() else QIcon(str(TRAY_ICON_PATH))
        self.tray = QSystemTrayIcon(icon, window)
        self.tray.setToolTip("مِحراب — Mihrab")
        self.menu = QMenu()
        self.act_open = QAction("فتح مِحراب", self.menu)
        self.act_open.triggered.connect(self.open_app)
        self.act_next = QAction("—", self.menu)
        self.act_next.setEnabled(False)
        self.act_widget = QAction("إظهار العد التنازلي", self.menu)
        self.act_widget.setCheckable(True)
        self.act_widget.triggered.connect(self.toggle_widget)
        self.act_stop = QAction("إيقاف الأذان", self.menu)
        self.act_stop.setEnabled(False)
        self.act_stop.triggered.connect(self.stop_adhan)
        self.act_settings = QAction("الإعدادات", self.menu)
        self.act_settings.triggered.connect(self.open_settings)
        self.act_quit = QAction("خروج من البرنامج", self.menu)
        self.act_quit.triggered.connect(self.window.quit_app)
        self.menu.addAction(self.act_open)
        self.menu.addSeparator()
        self.menu.addAction(self.act_next)
        self.menu.addAction(self.act_widget)
        self.menu.addAction(self.act_stop)
        self.menu.addSeparator()
        self.menu.addAction(self.act_settings)
        self.menu.addSeparator()
        self.menu.addAction(self.act_quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._activated)
        self.tray.show()
        self.window.ctx["tray"] = self
        self._scheduler = None
        self._last_tooltip = ""
        self.settings.changed.connect(self._retranslate)
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.update_countdown)
        self.timer.start()
        self.update_countdown()

    # ------------------------------------------------------------------ wiring
    def bind(self, scheduler, audio) -> None:
        self._scheduler = scheduler
        scheduler.adhan_started.connect(lambda *_: self.act_stop.setEnabled(True))
        scheduler.adhan_finished.connect(lambda: self.act_stop.setEnabled(False))
        audio.playing_changed.connect(self.act_stop.setEnabled)
        audio.failed.connect(lambda *_: self.act_stop.setEnabled(False))

    # --------------------------------------------------------------- countdown
    def update_countdown(self) -> None:
        try:
            nxt = self.prayer.next_prayer()
        except Exception:
            logger.exception("Tray countdown failed")
            return
        ar = self.settings.get("language") == "ar"
        names = PRAYER_AR if ar else PRAYER_EN
        widget = self.ctx.get("widget")
        if widget is not None:
            self.act_widget.setChecked(widget.isVisible())
        if not nxt:
            self.tray.setToolTip("مِحراب" if ar else "Mihrab")
            self.act_next.setText("لا توجد مواقيت" if ar else "No prayer times")
            return
        try:
            at = datetime.fromisoformat(nxt["at"])
            seconds = max(0, int((at - self.prayer.now()).total_seconds()))
            clock = at.strftime("%H:%M")
        except Exception:
            seconds = int(nxt.get("remaining") or 0)
            clock = "--:--"
        name = names.get(nxt.get("key"), nxt.get("key", ""))
        count = _hms(seconds)
        if ar:
            tooltip = f"الصلاة القادمة: {name}\nمتبقي: {count}"
            self.act_next.setText(f"الصلاة القادمة: {name} · {count}")
        else:
            tooltip = f"Next prayer: {name}\nRemaining: {count}"
            self.act_next.setText(f"Next prayer: {name} · {count}")
        if tooltip != self._last_tooltip:
            self._last_tooltip = tooltip
            self.tray.setToolTip(tooltip)

    def _retranslate(self, key: str) -> None:
        if key not in ("*", "language"):
            return
        ar = self.settings.get("language") == "ar"
        self.act_open.setText("فتح مِحراب" if ar else "Open Mihrab")
        self.act_widget.setText("إظهار العد التنازلي" if ar else "Show countdown widget")
        self.act_stop.setText("إيقاف الأذان" if ar else "Stop Adhan")
        self.act_settings.setText("الإعدادات" if ar else "Settings")
        self.act_quit.setText("خروج من البرنامج" if ar else "Quit Mihrab")
        self.update_countdown()

    # ----------------------------------------------------------------- actions
    def _activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.open_app()

    def open_app(self) -> None:
        self.window.show_window()

    def open_settings(self) -> None:
        self.window.show_window()
        bridge = self.window.bridge
        if bridge:
            QTimer.singleShot(120, lambda: bridge.push("navigate", {"page": "settings"}))

    def stop_adhan(self) -> None:
        self.ctx["audio"].stop()
        self.act_stop.setEnabled(False)

    def toggle_widget(self) -> None:
        widget = self.ctx.get("widget")
        if widget is None:
            return
        show = self.act_widget.isChecked()
        self.settings.set("floating_widget", show)
        if show:
            widget.show_widget()
        else:
            widget.hide()

    def show(self) -> None:
        self.tray.show()

    def showMessage(self, title: str, body: str, ms: int = 5000) -> None:
        if not body:
            return
        try:
            self.tray.showMessage(title, body, QSystemTrayIcon.MessageIcon.Information, ms)
        except Exception:
            logger.exception("Tray message failed")


def _hms(seconds: int) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"
