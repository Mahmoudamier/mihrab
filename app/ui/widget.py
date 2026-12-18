"""Optional floating widget (always-on-top, draggable).

Shows any combination of: the next prayer countdown, today's Hijri date and a
live countdown to an important Islamic event (e.g. the arrival of Ramadan).
Each block can be toggled from the widget's context menu or from
Settings → Floating widget.
"""
from __future__ import annotations

import logging
from datetime import date as Date
from datetime import datetime, time

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMenu, QVBoxLayout, QWidget,
)

from ..core.hijri import HijriService
from ..core.prayer.methods import PRAYER_AR, PRAYER_EN

logger = logging.getLogger(__name__)

WIDGET_WIDTH = 236
DISPLAY_KEYS = (
    "floating_show_prayer",
    "floating_show_hijri",
    "floating_show_event",
    "floating_event",
)


def _hms(seconds: int) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"


def days_label(days: int, lang: str = "ar") -> str:
    """Human label for an event that is ``days`` calendar days away."""
    days = max(0, int(days))
    if lang == "ar":
        if days == 0:
            return "اليوم"
        if days == 1:
            return "غدًا"
        if days == 2:
            return "بعد يومين"
        if 3 <= days <= 10:
            return f"بعد {days} أيام"
        return f"بعد {days} يومًا"
    if days == 0:
        return "Today"
    if days == 1:
        return "Tomorrow"
    return f"in {days} days"


def remaining_days_label(days: int, lang: str = "ar") -> str:
    """Label for the whole days part of a continuous countdown (>= 1)."""
    days = max(1, int(days))
    if lang == "ar":
        if days == 1:
            return "بعد يوم"
        if days == 2:
            return "بعد يومين"
        if 3 <= days <= 10:
            return f"بعد {days} أيام"
        return f"بعد {days} يومًا"
    return "in 1 day" if days == 1 else f"in {days} days"


class FloatingWidget(QWidget):
    def __init__(self, ctx: dict):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.ctx = ctx
        self.settings = ctx["settings"]
        self.prayer = ctx["prayer"]
        self.window = ctx.get("window")
        self.hijri = HijriService(lambda: self.settings.get("hijri_adjust") or 0)
        self._drag: QPoint | None = None
        self._drag_moved = False
        self._cache_key: tuple | None = None
        self._hijri_today: dict = {}
        self._event: dict = {}
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("مِحراب — العد التنازلي")
        self.setFixedWidth(WIDGET_WIDTH)
        self.setCursor(Qt.OpenHandCursor)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(0)

        # ---- next prayer -------------------------------------------------
        self.sec_prayer = QWidget(self)
        pray_lay = QVBoxLayout(self.sec_prayer)
        pray_lay.setContentsMargins(0, 0, 0, 0)
        pray_lay.setSpacing(0)

        self.lbl_caption = QLabel(self.sec_prayer)
        self.lbl_caption.setStyleSheet("color: #9dbfae; font-size: 11px;")
        self.lbl_caption.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        row = QHBoxLayout()
        row.setContentsMargins(0, 2, 0, 0)
        row.setSpacing(8)
        self.lbl_name = QLabel(self.sec_prayer)
        self.lbl_name.setStyleSheet("color: #e2c98f; font-size: 21px; font-weight: 600;")
        self.lbl_name.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_time = QLabel(self.sec_prayer)
        self.lbl_time.setStyleSheet("color: #f3efe4; font-size: 16px;")
        self.lbl_time.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.lbl_time.setLayoutDirection(Qt.LeftToRight)
        row.addWidget(self.lbl_name, 1)
        row.addWidget(self.lbl_time, 0)

        self.lbl_count = QLabel(self.sec_prayer)
        self.lbl_count.setStyleSheet("color: #cfe6d9; font-size: 20px; font-weight: 600;")
        self.lbl_count.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_count.setLayoutDirection(Qt.LeftToRight)

        pray_lay.addWidget(self.lbl_caption)
        pray_lay.addLayout(row)
        pray_lay.addWidget(self.lbl_count)
        outer.addWidget(self.sec_prayer)

        # ---- Hijri date --------------------------------------------------
        self.sec_hijri = QWidget(self)
        self.hijri_lay = hijri_lay = QVBoxLayout(self.sec_hijri)
        hijri_lay.setContentsMargins(0, 8, 0, 0)
        hijri_lay.setSpacing(1)
        self.div_hijri = self._divider(self.sec_hijri)
        hijri_lay.addWidget(self.div_hijri)
        self.lbl_hijri_caption = QLabel(self.sec_hijri)
        self.lbl_hijri_caption.setStyleSheet("color: #9dbfae; font-size: 11px;")
        self.lbl_hijri_caption.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_hijri_value = QLabel(self.sec_hijri)
        self.lbl_hijri_value.setStyleSheet("color: #f3efe4; font-size: 14px; font-weight: 500;")
        self.lbl_hijri_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        hijri_lay.addWidget(self.lbl_hijri_caption)
        hijri_lay.addWidget(self.lbl_hijri_value)
        outer.addWidget(self.sec_hijri)

        # ---- Islamic event countdown ------------------------------------
        self.sec_event = QWidget(self)
        self.event_lay = event_lay = QVBoxLayout(self.sec_event)
        event_lay.setContentsMargins(0, 8, 0, 0)
        event_lay.setSpacing(1)
        self.div_event = self._divider(self.sec_event)
        event_lay.addWidget(self.div_event)
        self.lbl_event_caption = QLabel(self.sec_event)
        self.lbl_event_caption.setStyleSheet("color: #9dbfae; font-size: 11px;")
        self.lbl_event_caption.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_event_count = QLabel(self.sec_event)
        self.lbl_event_count.setStyleSheet("color: #cfe6d9; font-size: 16px; font-weight: 600;")
        self.lbl_event_count.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        event_lay.addWidget(self.lbl_event_caption)
        event_lay.addWidget(self.lbl_event_count)
        outer.addWidget(self.sec_event)

        # ---- fallback when every block is hidden ------------------------
        self.lbl_empty = QLabel(self)
        self.lbl_empty.setStyleSheet("color: #9dbfae; font-size: 12px;")
        self.lbl_empty.setAlignment(Qt.AlignCenter)
        self.lbl_empty.setWordWrap(True)
        outer.addWidget(self.lbl_empty)

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.refresh)
        self.settings.changed.connect(self._on_setting)
        self._build_menu()
        self._apply_display()
        self._restore_position()
        self.retranslate()
        self.timer.start()
        self.refresh()

    @staticmethod
    def _divider(parent: QWidget) -> QFrame:
        line = QFrame(parent)
        line.setFrameShape(QFrame.NoFrame)
        line.setFixedHeight(1)
        line.setStyleSheet("background-color: rgba(226, 201, 143, 60); border: none;")
        return line

    # ----------------------------------------------------------------- visuals
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        path = QPainterPath()
        path.addRoundedRect(self.rect().adjusted(1, 1, -1, -1), 16, 16)
        painter.fillPath(path, QColor(10, 35, 29, 244))
        painter.setPen(QColor(226, 201, 143, 92))
        painter.drawPath(path)
        painter.end()

    def _build_menu(self) -> None:
        self.menu = QMenu(self)
        self.act_prayer = QAction("الصلاة القادمة", self.menu)
        self.act_prayer.setCheckable(True)
        self.act_prayer.triggered.connect(lambda: self._toggle_display("floating_show_prayer"))
        self.act_hijri = QAction("التاريخ الهجري", self.menu)
        self.act_hijri.setCheckable(True)
        self.act_hijri.triggered.connect(lambda: self._toggle_display("floating_show_hijri"))
        self.act_event = QAction("العد التنازلي لمناسبة", self.menu)
        self.act_event.setCheckable(True)
        self.act_event.triggered.connect(lambda: self._toggle_display("floating_show_event"))
        self.act_settings = QAction("إعدادات الأداة…", self.menu)
        self.act_settings.triggered.connect(self._open_settings)
        self.act_open = QAction("فتح مِحراب", self.menu)
        self.act_open.triggered.connect(self._open_app)
        self.act_hide = QAction("إخفاء الأداة", self.menu)
        self.act_hide.triggered.connect(self._hide_widget)
        self.act_quit = QAction("خروج من البرنامج", self.menu)
        self.act_quit.triggered.connect(self._quit)
        self.menu.addAction(self.act_prayer)
        self.menu.addAction(self.act_hijri)
        self.menu.addAction(self.act_event)
        self.menu.addSeparator()
        self.menu.addAction(self.act_settings)
        self.menu.addAction(self.act_open)
        self.menu.addAction(self.act_hide)
        self.menu.addSeparator()
        self.menu.addAction(self.act_quit)
        self.menu.aboutToShow.connect(self._sync_menu)
        self.retranslate()

    def _sync_menu(self) -> None:
        self.act_prayer.setChecked(bool(self.settings.get("floating_show_prayer", True)))
        self.act_hijri.setChecked(bool(self.settings.get("floating_show_hijri", True)))
        self.act_event.setChecked(bool(self.settings.get("floating_show_event", True)))

    def _toggle_display(self, key: str) -> None:
        self.settings.set(key, not bool(self.settings.get(key, True)))

    def retranslate(self) -> None:
        ar = (self.settings.get("language") or "ar") == "ar"
        self.act_prayer.setText("الصلاة القادمة" if ar else "Next prayer")
        self.act_hijri.setText("التاريخ الهجري" if ar else "Hijri date")
        self.act_event.setText("العد التنازلي لمناسبة" if ar else "Event countdown")
        self.act_settings.setText("إعدادات الأداة…" if ar else "Widget settings…")
        self.act_open.setText("فتح مِحراب" if ar else "Open Mihrab")
        self.act_hide.setText("إخفاء الأداة" if ar else "Hide widget")
        self.act_quit.setText("خروج من البرنامج" if ar else "Quit Mihrab")
        self.lbl_caption.setText("الصلاة القادمة" if ar else "Next prayer")
        self.lbl_hijri_caption.setText("التاريخ الهجري" if ar else "Hijri date")
        self.lbl_empty.setText(
            "اختر ما تُظهره الأداة من قائمتها أو من الإعدادات."
            if ar else "Choose what to show from the widget menu or Settings."
        )
        self.refresh()

    # ------------------------------------------------------------------ state
    def _on_setting(self, key: str) -> None:
        if key in DISPLAY_KEYS:
            self._apply_display()
            self.refresh()
            return
        if key in ("*", "language", "time_format", "hijri_adjust"):
            self._cache_key = None
            self.retranslate()

    def _apply_display(self) -> None:
        show_prayer = bool(self.settings.get("floating_show_prayer", True))
        show_hijri = bool(self.settings.get("floating_show_hijri", True))
        show_event = bool(self.settings.get("floating_show_event", True))
        self.sec_prayer.setVisible(show_prayer)
        self.sec_hijri.setVisible(show_hijri)
        self.sec_event.setVisible(show_event)
        self.lbl_empty.setVisible(not (show_prayer or show_hijri or show_event))
        # Only draw the separator above a block when another block is above it.
        self.div_hijri.setVisible(show_prayer)
        self.div_event.setVisible(show_prayer or show_hijri)
        self.hijri_lay.setContentsMargins(0, 8 if show_prayer else 0, 0, 0)
        self.event_lay.setContentsMargins(0, 8 if (show_prayer or show_hijri) else 0, 0, 0)
        self._relayout()

    def _relayout(self) -> None:
        self.setFixedWidth(WIDGET_WIDTH)
        self.layout().activate()
        height = self.layout().sizeHint().height()
        if height != self.height():
            self.setFixedHeight(height)
            if self.isVisible():
                self._clamp_position()

    def apply_flags(self) -> None:
        on_top = bool(self.settings.get("floating_always_on_top", True))
        flags = self.windowFlags()
        if on_top:
            flags |= Qt.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowStaysOnTopHint
        if flags != self.windowFlags():
            was_visible = self.isVisible()
            self.setWindowFlags(flags | Qt.FramelessWindowHint | Qt.Tool)
            if was_visible:
                self.show()

    def refresh(self) -> None:
        lang = self.settings.get("language") or "ar"
        today = self.prayer.today()
        show_prayer = bool(self.settings.get("floating_show_prayer", True))
        show_hijri = bool(self.settings.get("floating_show_hijri", True))
        show_event = bool(self.settings.get("floating_show_event", True))

        if show_prayer:
            self._refresh_prayer(lang)
        if show_hijri or show_event:
            self._refresh_hijri(lang, today, show_hijri, show_event)

    def _refresh_prayer(self, lang: str) -> None:
        try:
            nxt = self.prayer.next_prayer()
        except Exception:
            logger.exception("Floating widget refresh failed")
            nxt = {}
        if not nxt:
            self.lbl_name.setText("—")
            self.lbl_time.setText("")
            self.lbl_count.setText("--:--:--")
            return
        names = PRAYER_AR if lang == "ar" else PRAYER_EN
        key = nxt.get("key")
        self.lbl_name.setText(names.get(key, key or "—"))
        try:
            at = datetime.fromisoformat(nxt["at"])
            self.lbl_time.setText(self._clock(at))
            seconds = max(0, int((at - self.prayer.now()).total_seconds()))
        except Exception:
            seconds = int(nxt.get("remaining") or 0)
        self.lbl_count.setText(_hms(seconds))

    def _refresh_hijri(self, lang: str, today: Date, show_hijri: bool, show_event: bool) -> None:
        selected = self.settings.get("floating_event") or "auto"
        cache_key = (today.isoformat(), int(self.settings.get("hijri_adjust") or 0), selected)
        if cache_key != self._cache_key:
            self._cache_key = cache_key
            try:
                self._hijri_today = self.hijri.today(today)
            except Exception:
                logger.exception("Hijri date refresh failed")
                self._hijri_today = {}
            try:
                self._event = self.hijri.next_event(selected, today)
            except Exception:
                logger.exception("Event countdown refresh failed")
                self._event = {}

        if show_hijri:
            h = self._hijri_today
            if h:
                if lang == "ar":
                    text = f"{h.get('weekdayAr', '')} {h.get('formattedAr', '')}".strip()
                else:
                    text = f"{h.get('weekdayEn', '')}, {h.get('formattedEn', '')}".strip(", ")
                self.lbl_hijri_value.setText(text)
            else:
                self.lbl_hijri_value.setText("—")

        if show_event:
            ev = self._event
            if not ev:
                self.lbl_event_caption.setText(
                    "المناسبة القادمة" if lang == "ar" else "Next event"
                )
                self.lbl_event_count.setText("—")
                return
            name = ev.get("ar") if lang == "ar" else ev.get("en")
            self.lbl_event_caption.setText(name or ev.get("key", ""))
            days = int(ev.get("days") or 0)
            if days <= 0:
                self.lbl_event_count.setText(days_label(0, lang))
                return
            try:
                now = self.prayer.now()
                target = datetime.combine(
                    Date.fromisoformat(ev["date"]), time.min, tzinfo=now.tzinfo
                )
                remaining = max(0, int((target - now).total_seconds()))
            except Exception:
                remaining = 0
            whole_days = remaining // 86400
            if whole_days >= 1:
                label = remaining_days_label(whole_days, lang)
                clock = _hms(remaining % 86400)
            else:
                # Less than 24 hours left: the event is tomorrow.
                label = days_label(1, lang)
                clock = _hms(remaining)
            self.lbl_event_count.setText(f"{label} · {clock}")

    def _clock(self, at: datetime) -> str:
        if (self.settings.get("time_format") or "12") == "24":
            return at.strftime("%H:%M")
        hour = at.hour % 12 or 12
        if (self.settings.get("language") or "ar") == "ar":
            suffix = "ص" if at.hour < 12 else "م"
        else:
            suffix = "AM" if at.hour < 12 else "PM"
        return f"{hour}:{at.minute:02d} {suffix}"

    # ------------------------------------------------------------------ drag
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._drag_moved = False
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag)
            self._drag_moved = True
            event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._drag is not None:
            self._drag = None
            self.setCursor(Qt.OpenHandCursor)
            self._remember_position()
            event.accept()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._open_app()

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        self._sync_menu()
        self.menu.exec(event.globalPos())

    def _remember_position(self) -> None:
        pos = self.pos()
        self.settings.set("floating_pos", [pos.x(), pos.y()], emit=False)

    def _clamp_position(self) -> None:
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        pos = self.pos()
        max_x = max(area.left(), area.right() - self.width() + 1)
        max_y = max(area.top(), area.bottom() - self.height() + 1)
        x = min(max(pos.x(), area.left()), max_x)
        y = min(max(pos.y(), area.top()), max_y)
        if x != pos.x() or y != pos.y():
            self.move(x, y)

    def _restore_position(self) -> None:
        screen = QApplication.primaryScreen()
        area = screen.availableGeometry() if screen else None
        pos = self.settings.get("floating_pos")
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            point = QPoint(int(pos[0]), int(pos[1]))
            if area and not area.contains(point):
                point = None
        else:
            point = None
        if point is None:
            if area:
                point = QPoint(area.right() - self.width() - 28, area.top() + 28)
            else:
                point = QPoint(80, 80)
        self.move(point)
        if area:
            self._clamp_position()

    # --------------------------------------------------------------- actions
    def _open_app(self) -> None:
        if self.window:
            self.window.show_window()

    def _open_settings(self) -> None:
        if not self.window:
            return
        self.window.show_window()
        bridge = self.ctx.get("bridge")
        if bridge is not None:
            # Give the web view time to load on first open before navigating.
            QTimer.singleShot(
                900, lambda: bridge.push("navigate", {"page": "settings", "section": "widget"})
            )

    def _hide_widget(self) -> None:
        self.settings.set("floating_widget", False)
        self.hide()

    def _quit(self) -> None:
        if self.window:
            self.window.quit_app()
        else:
            QApplication.instance().quit()

    def show_widget(self) -> None:
        self.apply_flags()
        self._apply_display()
        self.show()
        self.raise_()
        self.refresh()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._remember_position()
        super().closeEvent(event)
