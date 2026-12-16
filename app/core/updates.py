"""GitHub Releases based updater for Mihrab.

Security model
--------------
* The release must come from ``MIHRAB_UPDATE_REPO`` (owner/name); nothing is
  fetched from any other host.
* The downloaded installer is verified against the SHA-256 digest published by
  the GitHub API (or a ``.sha256`` companion asset).
* If an Ed25519 detached signature (``*.sig``) is attached and a public key is
  available, the signature is verified as well. Private keys never ship.
* Installing only happens after an explicit user action.

The repository slug is a placeholder until the project is published; it can be
overridden with the ``MIHRAB_UPDATE_REPO`` environment variable for testing.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import ssl
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from .paths import APP_VERSION, ASSETS_DIR, USER_HOME
from .settings import Settings

logger = logging.getLogger(__name__)

# Replace OWNER/REPO before publishing a public release build, or write the
# slug to app/assets/update-repo.txt at build time (see .github/workflows).
DEFAULT_REPO = "OWNER/mihrab"


def _resolve_repo() -> str:
    env = (os.environ.get("MIHRAB_UPDATE_REPO") or "").strip()
    if env:
        return env
    candidate = ASSETS_DIR / "update-repo.txt"
    try:
        if candidate.exists():
            value = candidate.read_text(encoding="utf-8").strip()
            if value:
                return value
    except OSError:
        pass
    return DEFAULT_REPO


REPO = _resolve_repo()
USER_AGENT = f"Mihrab-Updater/{APP_VERSION} (Windows)"
CHECK_INTERVAL = timedelta(hours=24)
API_ROOT = "https://api.github.com/repos"
DOWNLOAD_DIR = USER_HOME / "updates"
MAX_NOTES = 6000


class UpdateError(RuntimeError):
    pass


def parse_version(text: str) -> tuple[int, ...]:
    numbers: list[int] = []
    for part in str(text or "").lstrip("vV").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        if not digits:
            break
        numbers.append(int(digits))
    return tuple(numbers) or (0,)


def is_newer(latest: str, current: str = APP_VERSION) -> bool:
    a, b = parse_version(latest), parse_version(current)
    length = max(len(a), len(b))
    return a + (0,) * (length - len(a)) > b + (0,) * (length - len(b))


def repo_configured() -> bool:
    return bool(REPO) and "/" in REPO and not REPO.lower().startswith("owner/")


def _asset_digest(asset: dict) -> str:
    digest = str(asset.get("digest") or "")
    if digest.startswith("sha256:"):
        return digest.split(":", 1)[1].lower()
    return ""


def _load_public_key() -> str:
    env = (os.environ.get("MIHRAB_UPDATE_PUBKEY") or "").strip()
    if env:
        return env
    candidate = ASSETS_DIR / "update-public-key.txt"
    try:
        if candidate.exists():
            return candidate.read_text(encoding="utf-8").strip()
    except OSError:
        pass
    return ""


class UpdateService(QObject):
    """Owns the update state machine; all network work runs off the UI thread."""

    state_changed = Signal(dict)
    progress = Signal(int, str)
    message = Signal(str, str)  # tray title, body

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self._lock = threading.Lock()
        self._checking = False
        self._downloading = False
        self._latest: dict[str, Any] | None = None
        self._downloaded: Path | None = None
        self._pending_install: Path | None = None
        self._error = ""
        self._notes: dict[str, str] = {}

    # ------------------------------------------------------------------ state
    def snapshot(self) -> dict[str, Any]:
        latest = self._latest or {}
        postponed = self.settings.get("update_postponed") or None
        available = latest.get("version") or ""
        return {
            "current": APP_VERSION,
            "configured": repo_configured(),
            "repo": REPO,
            "checking": self._checking,
            "downloading": self._downloading,
            "lastCheck": self.settings.get("update_last_check"),
            "autoCheck": bool(self.settings.get("update_check_auto", True)),
            "available": available,
            "newer": bool(available and is_newer(available)),
            "postponed": postponed,
            "notes": (latest.get("notes") or "")[:MAX_NOTES],
            "publishedAt": latest.get("publishedAt") or "",
            "pageUrl": latest.get("pageUrl") or "",
            "assetName": latest.get("assetName") or "",
            "assetSize": latest.get("assetSize") or 0,
            "verified": latest.get("verified") or "",
            "downloaded": str(self._downloaded) if self._downloaded and self._downloaded.exists() else "",
            "ready": bool(self._downloaded and self._downloaded.exists()),
            "error": self._error,
        }

    def _emit(self) -> None:
        self.state_changed.emit(self.snapshot())

    def _fail(self, message: str) -> None:
        self._error = message
        logger.warning("Update error: %s", message)
        self._emit()

    # ----------------------------------------------------------------- checks
    def maybe_auto_check(self) -> None:
        if not repo_configured() or not self.settings.get("update_check_auto", True):
            return
        if self._checking or self._downloading:
            return
        last = self.settings.get("update_last_check")
        if last:
            try:
                when = datetime.fromisoformat(last)
                if when.tzinfo is None:
                    when = when.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) - when < CHECK_INTERVAL:
                    return
            except ValueError:
                pass
        self.check(manual=False)

    def check(self, manual: bool = False) -> None:
        if not repo_configured():
            self._fail("لم يُضبط رابط مستودع التحديثات بعد. راجع دليل النشر في المشروع.")
            return
        if self._checking or self._downloading:
            return
        self._checking = True
        self._error = ""
        self._emit()

        def worker() -> None:
            try:
                release = self._fetch_latest()
                self._latest = release
                self.settings.set("update_last_check", datetime.now(timezone.utc).isoformat(timespec="seconds"))
                if release.get("version") and is_newer(release["version"]):
                    self.message.emit("يتوفر تحديث جديد لتطبيق مِحراب",
                                      f"الإصدار {release['version']} متاح الآن للتنزيل.")
                else:
                    self.message.emit("مِحراب", "أنت تستخدم أحدث إصدار." if manual else "")
            except Exception as exc:
                logger.info("Update check failed: %s", exc)
                self._error = str(exc)
            finally:
                self._checking = False
                self._emit()

        threading.Thread(target=worker, name="mihrab-update-check", daemon=True).start()

    def _api_headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": USER_AGENT,
        }
        token = os.environ.get("MIHRAB_UPDATE_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _fetch_json(self, url: str, timeout: float = 15.0) -> Any:
        request = urllib.request.Request(url, headers=self._api_headers())
        context = ssl.create_default_context()
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            return json.loads(response.read().decode("utf-8"))

    def _fetch_latest(self) -> dict[str, Any]:
        url = f"{API_ROOT}/{REPO}/releases/latest"
        try:
            payload = self._fetch_json(url)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise UpdateError("لا يوجد إصدار منشور بعد في مستودع التحديثات.") from exc
            if exc.code == 403:
                raise UpdateError("تم تجاوز حد طلبات GitHub مؤقتًا. حاول لاحقًا.") from exc
            raise UpdateError(f"تعذّر الوصول إلى خادم التحديثات (HTTP {exc.code}).") from exc
        except urllib.error.URLError as exc:
            raise UpdateError("لا يوجد اتصال بالإنترنت أو تعذّر الوصول إلى GitHub.") from exc

        assets = payload.get("assets") or []
        installer = next(
            (a for a in assets if str(a.get("name", "")).lower().endswith(".exe")
             and "setup" in str(a.get("name", "")).lower()), None
        ) or next((a for a in assets if str(a.get("name", "")).lower().endswith(".exe")), None)
        if not installer:
            raise UpdateError("الإصدار المنشور لا يحتوي على ملف تثبيت (.exe).")
        digest = _asset_digest(installer)
        signature = next(
            (a for a in assets if str(a.get("name", "")) == str(installer.get("name")) + ".sig"), None
        )
        checksum = next(
            (a for a in assets if str(a.get("name", "")).lower().endswith(".sha256")), None
        )
        return {
            "version": str(payload.get("tag_name") or payload.get("name") or "").lstrip("vV"),
            "notes": payload.get("body") or "",
            "pageUrl": payload.get("html_url") or f"https://github.com/{REPO}/releases",
            "publishedAt": payload.get("published_at") or "",
            "assetName": installer.get("name"),
            "assetSize": int(installer.get("size") or 0),
            "assetUrl": installer.get("browser_download_url"),
            "digest": digest,
            "sigUrl": (signature or {}).get("browser_download_url"),
            "checksumUrl": (checksum or {}).get("browser_download_url"),
            "verified": "",
        }

    # --------------------------------------------------------------- download
    def download(self) -> None:
        if self._downloading:
            return
        release = self._latest
        if not release or not is_newer(release.get("version", "")):
            self._fail("لا يوجد تحديث متاح للتنزيل.")
            return
        if not release.get("digest") and not release.get("checksumUrl"):
            self._fail("تعذّر التحقق من سلامة ملف التحديث: لا توجد بصمة SHA-256 منشورة.")
            return
        self._downloading = True
        self._error = ""
        self._emit()

        def worker() -> None:
            try:
                path = self._download_asset(release)
                self._verify(path, release)
                self._downloaded = path
            except Exception as exc:
                logger.exception("Update download failed")
                self._error = str(exc)
                self._downloaded = None
            finally:
                self._downloading = False
                self._emit()

        threading.Thread(target=worker, name="mihrab-update-download", daemon=True).start()

    def _download_asset(self, release: dict[str, Any]) -> Path:
        DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
        name = Path(str(release.get("assetName") or "Mihrab-Setup.exe")).name
        target = DOWNLOAD_DIR / name
        partial = target.with_suffix(target.suffix + ".part")
        request = urllib.request.Request(str(release["assetUrl"]), headers={"User-Agent": USER_AGENT})
        total = int(release.get("assetSize") or 0)
        hasher = hashlib.sha256()
        done = 0
        context = ssl.create_default_context()
        with urllib.request.urlopen(request, timeout=30, context=context) as response, \
                open(partial, "wb") as out:
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                hasher.update(chunk)
                done += len(chunk)
                percent = int(done * 100 / total) if total else 0
                self.progress.emit(percent, f"{done / 1048576:.1f} MB")
        if total and done != total:
            partial.unlink(missing_ok=True)
            raise UpdateError("اكتمل التنزيل بحجم غير مطابق. أعد المحاولة.")
        partial.replace(target)
        release["_sha256"] = hasher.hexdigest()
        self.progress.emit(100, f"{done / 1048576:.1f} MB")
        return target

    def _verify(self, path: Path, release: dict[str, Any]) -> None:
        expected = (release.get("digest") or "").lower()
        if not expected and release.get("checksumUrl"):
            try:
                text = self._fetch_text(str(release["checksumUrl"]))
                expected = (text.split() or [""])[0].lower()
            except Exception as exc:
                raise UpdateError("تعذّر تنزيل ملف البصمة للتحقق من التحديث.") from exc
        if not expected:
            raise UpdateError("لا توجد بصمة SHA-256 للتحقق من ملف التحديث.")
        actual = release.get("_sha256") or _sha256(path)
        if not _same_digest(expected, actual):
            path.unlink(missing_ok=True)
            raise UpdateError("فشل التحقق من بصمة ملف التحديث. تم حذف الملف.")
        release["verified"] = "digest" if release.get("digest") else "checksum"
        signature = release.get("sigUrl")
        public_key = _load_public_key()
        if signature or public_key:
            # Fail closed: once the build ships a signing key (or the release
            # publishes a signature) both sides must be present and valid.
            if not public_key:
                path.unlink(missing_ok=True)
                raise UpdateError("التحديث موقّع لكن مفتاح التحقق غير مضمّن في التطبيق. تم إلغاء التحديث.")
            if not signature:
                path.unlink(missing_ok=True)
                raise UpdateError("التحديث غير موقّع رقميًا. تم إلغاء التحديث.")
            try:
                self._verify_signature(path, str(signature), public_key)
                release["verified"] = "signature"
            except ImportError:
                path.unlink(missing_ok=True)
                raise UpdateError("يتطلب التحقق من توقيع التحديث حزمة cryptography.")
            except Exception as exc:
                path.unlink(missing_ok=True)
                raise UpdateError("توقيع التحديث غير صالح. تم إلغاء التحديث.") from exc

    def _fetch_text(self, url: str, timeout: float = 15.0) -> str:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=timeout,
                                    context=ssl.create_default_context()) as response:
            return response.read().decode("utf-8", "replace")

    def _verify_signature(self, path: Path, sig_url: str, public_key: str) -> None:
        import base64

        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        key_b64 = public_key.strip()
        if key_b64.startswith("-----"):
            from cryptography.hazmat.primitives import serialization

            key = serialization.load_pem_public_key(key_b64.encode())
        else:
            key = Ed25519PublicKey.from_public_bytes(base64.b64decode(key_b64))
        request = urllib.request.Request(sig_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=15,
                                    context=ssl.create_default_context()) as response:
            signature = response.read()
        key.verify(signature, path.read_bytes())

    # ------------------------------------------------------------------ user
    def postpone(self) -> None:
        version = (self._latest or {}).get("version")
        if version:
            self.settings.set("update_postponed", version)
            self._emit()

    def open_page(self) -> str:
        return (self._latest or {}).get("pageUrl") or f"https://github.com/{REPO}/releases"

    def queue_install(self) -> bool:
        """Validate the download and arm it to launch when the app exits.

        The installer is spawned from ``launch_pending`` after Mihrab has
        closed its windows and database, so the files are never in use.
        """
        path = self._downloaded
        if not path or not path.exists():
            self._fail("ملف التحديث غير موجود. أعد تنزيله.")
            return False
        self._pending_install = path
        return True

    def launch_pending(self) -> bool:
        if not self._pending_install:
            return False
        path, self._pending_install = self._pending_install, None
        return self._spawn_installer(path)

    def launch_installer(self) -> bool:
        path = self._downloaded
        if not path or not path.exists():
            self._fail("ملف التحديث غير موجود. أعد تنزيله.")
            return False
        return self._spawn_installer(path)

    def _spawn_installer(self, path: Path) -> bool:
        try:
            subprocess.Popen([
                str(path), "/SILENT", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS",
                "/NORESTART", "/RESTARTAPPLICATIONS",
            ], close_fds=True)
        except OSError as exc:
            self._fail(f"تعذّر تشغيل ملف التحديث: {exc}")
            return False
        return True


def _sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _same_digest(expected: str, actual: str) -> bool:
    expected = expected.split(":", 1)[-1].strip().lower()
    actual = actual.strip().lower()
    return len(expected) == 64 and expected == actual
