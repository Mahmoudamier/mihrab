"""Main application window hosting the web UI."""
from __future__ import annotations

import logging
import os
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget

from ..core.paths import APP_NAME_AR, ICON_PATH, USER_HOME, WEB_DIR

logger = logging.getLogger(__name__)


class _DevPage(QWebEnginePage):
    """Page subclass used only for local UI smoke tests: forwards JS console."""

    def javaScriptConsoleMessage(self, level, message, line, source):  # noqa: N802
        logger.warning("JS[%s] %s:%s %s", level, source, line, message)


class MainWindow(QMainWindow):
    def __init__(self, ctx: dict):
        super().__init__()
        self.ctx = ctx
        self.view: QWebEngineView | None = None
        self.bridge = None
        self._quitting = False
        self._tray_hint_shown = False
        self.setWindowTitle(f"{APP_NAME_AR} | Mihrab")
        if ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.resize(1320, 860)
        self.setMinimumSize(1000, 680)
        self.setStyleSheet("background-color: #081b16;")
        self._placeholder = self._make_placeholder()
        self.setCentralWidget(self._placeholder)
        self._freeze_timer = QTimer(self)
        self._freeze_timer.setSingleShot(True)
        self._freeze_timer.setInterval(45000)
        self._freeze_timer.timeout.connect(self._freeze)

    def _make_placeholder(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background-color: #081b16;")
        lay = QVBoxLayout(w)
        lay.setAlignment(Qt.AlignCenter)
        label = QLabel("مِحراب")
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("color: #c9a86a; font-size: 46px; font-weight: 600;")
        sub = QLabel("جارٍ التحضير…")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("color: #7fa892; font-size: 15px;")
        lay.addWidget(label)
        lay.addWidget(sub)
        return w

    # ------------------------------------------------------------------- web
    def attach(self, bridge) -> None:
        self.bridge = bridge
        self.ctx["bridge"] = bridge

    def ensure_web(self) -> None:
        if self.view is not None:
            return
        logger.info("Creating web view")
        profile = QWebEngineProfile.defaultProfile()
        try:
            profile.setSpellCheckEnabled(False)
            profile.setHttpCacheMaximumSize(0)
        except Exception:
            pass
        self.view = QWebEngineView(self)
        try:
            self.view.setBackgroundColor(QColor("#0a231d"))
        except Exception:
            pass
        settings = self.view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.ShowScrollBars, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.ErrorPageEnabled, False)
        self.setCentralWidget(self.view)
        if os.environ.get("MIHRAB_DEV") == "1":
            page = _DevPage(profile, self.view)
            self.view.setPage(page)
        else:
            page = self.view.page()
        self.channel = QWebChannel(page)
        self.channel.registerObject("api", self.bridge)
        page.setWebChannel(self.channel)
        self.view.loadFinished.connect(self._on_load)
        index = WEB_DIR / "index.html"
        if not index.exists():
            logger.error("Web UI missing at %s", index)
            return
        self.view.load(QUrl.fromLocalFile(str(index)))

    def _on_load(self, ok: bool) -> None:
        if not ok:
            logger.error("Web UI failed to load")
        else:
            logger.info("Web UI loaded")

    # ---------------------------------------------------------------- window
    def show_window(self) -> None:
        self.ensure_web()
        self._unfreeze()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def hide_to_tray(self) -> None:
        self.hide()
        self._freeze_timer.start()
        if not self._tray_hint_shown:
            self._tray_hint_shown = True
            tray = self.ctx.get("tray")
            if tray:
                tray.showMessage(
                    "مِحراب",
                    "التطبيق يعمل في الخلفية، وستستمر تذكيرات الصلاة والأذان." if
                    (self.ctx["settings"].get("language") == "ar") else
                    "Mihrab is still running; prayer reminders and Adhan continue.",
                    5000,
                )

    def _freeze(self) -> None:
        if self.view is None or self.isVisible():
            return
        try:
            self.view.page().setLifecycleState(QWebEnginePage.LifecycleState.Frozen)
            logger.debug("Web UI frozen to save resources")
        except Exception:
            pass

    def _unfreeze(self) -> None:
        if self.view is None:
            return
        try:
            self.view.page().setLifecycleState(QWebEnginePage.LifecycleState.Active)
        except Exception:
            pass
        self._freeze_timer.stop()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == event.Type.WindowStateChange and self.isMinimized():
            if self.ctx["settings"].get("minimize_to_tray"):
                QTimer.singleShot(50, self.hide_to_tray)

    def closeEvent(self, event) -> None:
        if self._quitting:
            event.accept()
            return
        # The window always hides to the tray; quitting is an explicit action.
        event.ignore()
        self.hide_to_tray()

    # ---------------------------------------------------------------- actions
    def hide_to_tray_quiet(self) -> None:
        self.hide()
        self._freeze_timer.start()

    def quit_app(self) -> None:
        self._quitting = True
        QApplication.instance().quit()

    def relaunch(self, after: str = "") -> None:
        """Restart the application (used after restore)."""
        from PySide6.QtCore import QProcess
        import sys

        self._quitting = True
        scheduler = self.ctx.get("scheduler")
        if scheduler:
            scheduler.stop()
        if getattr(sys, "frozen", False):
            program, args = sys.executable, []
        else:
            program = sys.executable
            args = [str(Path(__file__).resolve().parents[1] / "main.py")]
        QProcess.startDetached(program, args, str(USER_HOME))
        QApplication.instance().quit()

    def reset_and_relaunch(self) -> None:
        """Delete local data and restart into a clean state."""
        import shutil
        import sys

        db = self.ctx["db"]
        try:
            db.close()
        except Exception:
            pass
        for suffix in ("", "-wal", "-shm"):
            try:
                Path(str(USER_HOME / "mihrab.db") + suffix).unlink(missing_ok=True)
            except OSError:
                pass
        for folder in (USER_HOME / "audio", USER_HOME / "backups", USER_HOME / "restore-staging"):
            shutil.rmtree(folder, ignore_errors=True)
        self._quitting = True
        scheduler = self.ctx.get("scheduler")
        if scheduler:
            scheduler.stop()
        from PySide6.QtCore import QProcess

        if getattr(sys, "frozen", False):
            program, args = sys.executable, []
        else:
            program = sys.executable
            args = [str(Path(__file__).resolve().parents[1] / "main.py")]
        QProcess.startDetached(program, args, str(USER_HOME))
        QApplication.instance().quit()
