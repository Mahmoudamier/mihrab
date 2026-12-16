"""Optional floating countdown widget (always-on-top, draggable)."""
from __future__ import annotations

import logging
from datetime import datetime

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QMenu, QVBoxLayout, QWidget

from ..core.paths import ICON_PATH
from ..core.prayer.methods import PRAYER_AR, PRAYER_EN

logger = logging.getLogger(__name__)


class FloatingWidget(QWidget):
    def __init__(self, ctx: dict):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.ctx = ctx
        self.settings = ctx["settings"]
        self.prayer = ctx["prayer"]
        self.window = ctx.get("window")
        self._drag: QPoint | None = None
        self._drag_moved = False
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("مِحراب — العد التنازلي")
        self.setFixedSize(214, 108)
        self.setCursor(Qt.OpenHandCursor)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(0)

        self.lbl_caption = QLabel(self)
        self.lbl_caption.setStyleSheet("color: #9dbfae; font-size: 11px;")
        self.lbl_caption.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        row = QHBoxLayout()
        row.setContentsMargins(0, 2, 0, 0)
        row.setSpacing(8)
        self.lbl_name = QLabel(self)
        self.lbl_name.setStyleSheet("color: #e2c98f; font-size: 21px; font-weight: 600;")
        self.lbl_name.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_time = QLabel(self)
        self.lbl_time.setStyleSheet("color: #f3efe4; font-size: 16px;")
        self.lbl_time.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.lbl_time.setLayoutDirection(Qt.LeftToRight)
        row.addWidget(self.lbl_name, 1)
        row.addWidget(self.lbl_time, 0)

        self.lbl_count = QLabel(self)
        self.lbl_count.setStyleSheet("color: #cfe6d9; font-size: 20px; font-weight: 600;")
        self.lbl_count.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_count.setLayoutDirection(Qt.LeftToRight)

        outer.addWidget(self.lbl_caption)
        outer.addLayout(row)
        outer.addWidget(self.lbl_count)

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.refresh)
        self.settings.changed.connect(self._on_setting)
        self._build_menu()
        self._restore_position()
        self.retranslate()
        self.timer.start()
        self.refresh()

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
        self.act_open = QAction("فتح مِحراب", self.menu)
        self.act_open.triggered.connect(self._open_app)
        self.act_hide = QAction("إخفاء الأداة", self.menu)
        self.act_hide.triggered.connect(self._hide_widget)
        self.act_quit = QAction("خروج من البرنامج", self.menu)
        self.act_quit.triggered.connect(self._quit)
        self.menu.addAction(self.act_open)
        self.menu.addAction(self.act_hide)
        self.menu.addSeparator()
        self.menu.addAction(self.act_quit)
        self.retranslate_menu = self.retranslate
        self.retranslate()

    def retranslate(self) -> None:
        ar = (self.settings.get("language") or "ar") == "ar"
        self.act_open.setText("فتح مِحراب" if ar else "Open Mihrab")
        self.act_hide.setText("إخفاء الأداة" if ar else "Hide widget")
        self.act_quit.setText("خروج من البرنامج" if ar else "Quit Mihrab")
        self.lbl_caption.setText("الصلاة القادمة" if ar else "Next prayer")
        self.refresh()

    # ------------------------------------------------------------------ state
    def _on_setting(self, key: str) -> None:
        if key not in ("*", "language", "time_format"):
            return
        self.retranslate()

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
        try:
            nxt = self.prayer.next_prayer()
        except Exception:
            logger.exception("Floating widget refresh failed")
            nxt = {}
        lang = self.settings.get("language") or "ar"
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
        self.menu.exec(event.globalPos())

    def _remember_position(self) -> None:
        pos = self.pos()
        self.settings.set("floating_pos", [pos.x(), pos.y()], emit=False)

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

    # --------------------------------------------------------------- actions
    def _open_app(self) -> None:
        if self.window:
            self.window.show_window()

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
        self.show()
        self.raise_()
        self.refresh()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._remember_position()
        super().closeEvent(event)


def _hms(seconds: int) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"
