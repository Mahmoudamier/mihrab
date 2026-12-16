"""Application paths and constants."""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "Mihrab"
APP_NAME_AR = "مِحراب"
APP_VERSION = "1.1.0"
ORG_NAME = "Mihrab"

if getattr(sys, "frozen", False):
    RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
else:
    RESOURCE_ROOT = Path(__file__).resolve().parents[2]

BUNDLE_ROOT = RESOURCE_ROOT / "app"
WEB_DIR = BUNDLE_ROOT / "ui" / "web"
FONTS_DIR = BUNDLE_ROOT / "assets" / "fonts"
BUILTIN_AUDIO_DIR = BUNDLE_ROOT / "assets" / "audio"
ASSETS_DIR = BUNDLE_ROOT / "assets"
DATA_DIR = BUNDLE_ROOT / "data"
ICON_PATH = ASSETS_DIR / "icon.ico"
TRAY_ICON_PATH = ASSETS_DIR / "tray.png"


def user_home() -> Path:
    override = os.environ.get("MIHRAB_HOME")
    if override:
        return Path(override)
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / APP_NAME


USER_HOME = user_home()
DB_PATH = USER_HOME / "mihrab.db"
AUDIO_DIR = USER_HOME / "audio"
BACKUP_DIR = USER_HOME / "backups"
LOG_DIR = USER_HOME / "logs"
LOG_PATH = LOG_DIR / "mihrab.log"
LOCK_PATH = USER_HOME / "mihrab.lock"


def ensure_dirs() -> None:
    for p in (USER_HOME, AUDIO_DIR, BACKUP_DIR, LOG_DIR):
        p.mkdir(parents=True, exist_ok=True)


def resource(relative: str) -> Path:
    return BUNDLE_ROOT / relative
