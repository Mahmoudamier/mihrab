"""Desktop notifications through the system tray."""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QSystemTrayIcon

logger = logging.getLogger(__name__)


class NotifyService(QObject):
    clicked = Signal()

    def __init__(self, tray: QSystemTrayIcon, settings):
        super().__init__()
        self.tray = tray
        self.settings = settings
        self.tray.messageClicked.connect(self.clicked)

    def toast(self, title: str, body: str, msecs: int = 7000) -> bool:
        if not self.settings.get("show_tray_notifications"):
            return False
        if not QSystemTrayIcon.supportsMessages():
            logger.warning("System tray messages are not supported")
            return False
        try:
            self.tray.showMessage(title, body, QSystemTrayIcon.MessageIcon.Information, msecs)
            return True
        except Exception:
            logger.exception("Failed to show tray notification")
            return False
