# MIHRAB — Development Status

_Last updated: 2026-12-16 (session 2 — takeover from the interrupted OpenCode run)_

This file is the hand-off document for future sessions. Read it first, then
`README.md` and `docs/UPDATES.md`.

---

## 1. Project snapshot

| Item | Value |
| --- | --- |
| App | مِحراب \| Mihrab — Arabic-first Windows desktop app (prayer times, Adhan, countdown, Hijri calendar, Tasbeeh & Azkar) |
| Version | `1.1.0` (`app/core/paths.py` → `APP_VERSION`) |
| Runtime | Python 3.11 x64, PySide6 6.12 (Qt 6 WebEngine + QWebChannel), SQLite (WAL), stdlib `zoneinfo` |
| Third-party | `hijridate==2.3.0` (Hijri), `cryptography>=42` (Ed25519), `winrt-*` (Windows Location Services, optional) |
| Packaging | PyInstaller 6 (one-folder, windowed) + Inno Setup 6 (per-user installer, Arabic + English wizard) |
| Release | GitHub Actions `.github/workflows/release.yml` on `v*` tags → GitHub Releases |
| UI language | Arabic (RTL) by default; English optional toggle; dark / light / system themes |
| Entry point | `app/main.py` (also the PyInstaller entry script) |

At takeover the folder was **not** a git repository. A repository was
initialised at the end of this session (see §7).

---

## 2. Architecture

```
app/
  main.py                  process entry: logging, single instance (QLocalServer + named mutex),
                           service wiring, tray, widget, scheduler, updater, daily backup, cleanup
  core/
    paths.py               APP_VERSION, resource + user data paths (MIHRAB_HOME override)
    db.py                  SQLite + versioned migrations (v1 → v2) with pre-migration safety backup
    settings.py            typed JSON settings persisted in SQLite, Signals
    prayer/
      methods.py           calculation methods (EGYPT default, MWL, ISNA, KARACHI, UMM_AL_QURA, …)
      engine.py            dependency-free astronomical engine (solar position, high-lat rules, tz-aware)
      service.py           schedule / next-prayer / month models, settings → engine cache
    hijri.py               Hijri calendar (hijridate), occasions, month grid, ±3 day adjustment
    azkar.py               6 azkar categories (Hisn al-Muslim data), daily progress
    tasbeeh.py             tasbeeh sessions, presets, daily totals
    audio.py               adhan library (built-ins + imports), QMediaPlayer playback, volumes
    scheduler.py           5 s tick: adhan, pre-reminder, azkar reminders, unique log per (date, prayer, kind)
    notify.py              tray toast notifications
    location.py            Windows Location Services via winrt (no GPS assumption), Arabic errors
    cities.py              offline city search (GeoNames pack), nearest-city lookup
    backup.py              portable ZIP backup / validate / restore with safety copy
    startup.py             HKCU Run autostart (per-user, no admin)
    updates.py             GitHub Releases updater: SHA-256 + fail-closed Ed25519, deferred install
  ui/
    window.py              QMainWindow hosting QWebEngineView, QWebChannel, freeze when hidden
    bridge.py              single JSON request slot + pushed events between JS and Python
    tray.py                system tray icon, 1 s countdown tooltip/menu, explicit quit
    widget.py              optional frameless, always-on-top, draggable countdown widget
    web/                   index.html, css/app.css, js/{api,app,components,i18n,icons,utils}.js,
                           js/pages/{dashboard,prayer,hijri,azkar,tasbeeh,settings}.js, fonts/
  data/                    cities.json, countries.json, azkar/azkar.json
  assets/                  fonts, icons, built-in adhan audio; update-repo.txt & update-public-key.txt
                           are generated at build time (gitignored)
installer/                 mihrab.iss + bundled Arabic.isl
packaging/version_info.txt
mihrab.spec                PyInstaller definition (datas: app/ui/web, app/assets, app/data)
build.ps1                  tests → PyInstaller → Inno Setup → root MIHRAB-Setup.exe + dist-public/ → SHA-256 (+ optional Ed25519 .sig)
tests/test_core.py         37 unittest tests, no GUI needed
tools/                     build_data.py, make_icons.py, sign_release.py, ui_flow.py,
                           capture_docs.py, validate_prayer.py, audio_check.py
docs/UPDATES.md            release & signing guide; docs/screenshots/*.png
```

User data lives in `%APPDATA%\Mihrab` (override with `MIHRAB_HOME`): `mihrab.db`,
`audio/`, `backups/`, `logs/`, `updates/`. Installer/uninstaller never touches it.

### Distribution layout (after `build.ps1`)

```
MIHRAB-Setup.exe        end-user installer, project root (stable name, gitignored)
dist-public/            clean folder uploaded to GitHub Releases (gitignored):
  MIHRAB-Setup.exe
  MIHRAB-Setup.exe.sha256
  SHA256SUMS.txt
  MIHRAB-Setup.exe.sig  (only when MIHRAB_SIGN_KEY_B64 is set)
release/                versioned build artifacts: Mihrab-Setup-<version>.exe + checksums
dist/Mihrab/            PyInstaller one-folder app (build output)
build/                  PyInstaller work directory (temporary)
```

The updater accepts the unversioned `MIHRAB-Setup.exe` asset (it matches any
`.exe` asset whose name contains `setup`), resolves `MIHRAB-Setup.exe.sha256`
and `MIHRAB-Setup.exe.sig`, and the direct download URL is
`https://github.com/<owner>/<repo>/releases/latest/download/MIHRAB-Setup.exe`.

---

## 3. Completed features

Requirements from the brief, with current status:

| Requirement | Status | Where |
| --- | --- | --- |
| Only four sections: الرئيسية، مواقيت الصلاة، التقويم الهجري، المسبحة والأذكار | Done | `components.js` `M.NAV`, `pages/*` |
| No Quran reader, Qibla, prayer tracking, صليت/قضاء, counters, history, stats | Done (tables dropped in migration v2, RPC methods removed) | `db.py`, `bridge.py`, `tests.test_section_removals_are_gone` |
| Egyptian General Authority default method | Done (`EGYPT`, 19.5° / 17.5°) | `prayer/methods.py` |
| Accurate local prayer calculation from coordinates | Done (Cairo 2026-12-15 verified in tests) | `prayer/engine.py` |
| Egypt DST | Done (`Africa/Cairo`, DST transitions tested) | `engine.py`, tests |
| Auto location via Windows Location Services (no fake GPS) | Done; graceful Arabic error when service disabled | `location.py`, `bridge.detect_location` |
| Manual city search + custom coordinates/timezone | Done | settings → location |
| Custom adhan audio import/rename/delete/preview | Done | `audio.py` |
| Per-prayer adhan file, enable/disable, global + per-prayer volume | Done | settings → adhan |
| Adhan output follows active Windows device (headphones/speakers), optional pinned device | Done | `audio.py`, settings → adhan |
| Background adhan when minimized/closed to tray | Done | `main.py`, `scheduler.py`, `tray.py` |
| Windows system tray + live next-prayer countdown (1 s) | Done | `tray.py` |
| Optional floating widget: next prayer, Hijri date, Islamic event countdown; configurable content (drag, on-top, remembers position) | Done | `widget.py`, `hijri.next_event`, settings → widget |
| Next-prayer countdown updated every second in UI | Done | `app.js` clock, `pages/dashboard.js` |
| GitHub Releases auto-update (manual + 24 h), notes, progress, postpone, confirm | Done | `updates.py`, settings → updates |
| Secure update signatures | Done — SHA-256 mandatory; Ed25519 fail-closed when a public key is bundled | `updates.py`, `tools/sign_release.py` |
| Local data persistence | Done | `db.py`, `settings.py` |
| Low CPU/RAM | Web view frozen 45 s after hiding; scheduler 5 s tick; widget/tray only when needed | `window.py`, `scheduler.py` |
| Professional Windows installer, no Python/Node required | Done (Inno Setup, per-user, Arabic wizard) | `installer/mihrab.iss`, `build.ps1` |
| Backup/restore + daily local backup | Done | `backup.py`, `main.py` |
| Arabic RTL UI | Done (English optional) | `index.html`, `i18n.js` |

---

## 4. Latest modifications (this session)

1. **Critical fix — the real entry point was broken.** `app/main.py` imported
   `QLocalServer`/`QLocalSocket` from `PySide6.QtCore`, but in Qt 6 they live in
   `PySide6.QtNetwork`. Both `python app/main.py` and the frozen `Mihrab.exe`
   crashed with "Unhandled exception in script" before creating the window.
   The previous harness (`tools/ui_flow.py`) constructs the services itself and
   never imports `main.py`, so this went unnoticed. Fixed; a regression test now
   imports `app.main`.
2. **Critical fix — dev entry point import path.** `python app/main.py` could
   not import the `app` package (project root not on `sys.path`). Added a
   non-frozen `sys.path` bootstrap in `main.py` (also fixes the dev autostart
   command in `startup.py` and dev relaunch after restore).
3. **`requirements.txt` was missing `hijridate==2.3.0`** (imported by
   `hijri.py`), which broke clean installs and the CI test job. Added.
4. Fixed mojibake Arabic warning text in `app/core/prayer/engine.py`.
5. Installer hardening: bundled `installer/Arabic.isl` (official Inno Setup
   6.7.x, Unicode code page 0) and reference it relatively; added
   `AppMutex=Mihrab.App.SingleInstance` (the app now creates that named mutex);
   added a `[Run]` entry with `Check: WizardSilent` so a silent update reopens
   Mihrab automatically.
6. Updater hardening:
   - Fail-closed Ed25519: if a public key is bundled **or** a `.sig` asset is
     published, both must be present and valid, otherwise the download is
     deleted and the update is aborted.
   - Installer is now spawned from the quit handler (`queue_install()` →
     `launch_pending()` in `aboutToQuit`) after the window and database are
     closed, so no files are locked during the update.
7. CI workflow: fails early unless **both** signing secrets are set (or
   neither), and verifies the installer, `SHA256SUMS.txt` and `.sig` exist
   before creating the release.
8. Frontend: `start_with_windows` now updates `M.state.app.startupEnabled`;
   failed boolean settings revert their checkbox; floating widget 12-hour clock
   uses AM/PM in English.
9. `db.py`: skip the pre-migration safety backup for a brand-new database.
10. Tests: 28 → 35 (entry-point import, fail-closed signature, real Ed25519
    roundtrip, deferred install, mojibake scan, requirements check, installer
    assertions).
11. Docs/assets: real screenshots generated into `docs/screenshots/`
    (`tools/capture_docs.py`), README and `docs/UPDATES.md` updated,
    `DEVELOPMENT_STATUS.md` created.

### Session 2 follow-up — simplified distribution

12. `build.ps1` now copies the compiled installer from `release\Mihrab-Setup-<version>.exe`
    to `MIHRAB-Setup.exe` in the project root and builds a clean `dist-public\`
    folder (`MIHRAB-Setup.exe`, `MIHRAB-Setup.exe.sha256`, `SHA256SUMS.txt`,
    optional `MIHRAB-Setup.exe.sig`) on every production build. The Inno Setup
    output, versioned artifact and signing flow are unchanged.
13. `.github/workflows/release.yml` verifies the root and `dist-public\` copies
    are identical and match `SHA256SUMS.txt`, then publishes the
    `dist-public/` assets (`MIHRAB-Setup.exe` and companions).
14. `.gitignore` excludes `/MIHRAB-Setup.exe` and `/dist-public/`; README and
    `docs/UPDATES.md` describe the new layout and direct download link.
15. Tests 35 → 37 (updater selects `MIHRAB-Setup.exe` + checksum/signature
    assets; build script and workflow publish the root installer).

### Session 3 — widget content & Adhan audio routing

16. **Floating widget content**: added today's Hijri date line (weekday +
    formatted Hijri date, respecting `hijri_adjust`) and a live countdown to an
    important Islamic event (`HijriService.next_event`, events: Ramadan,
    Eid al-Fitr, Eid al-Adha, Arafah, Ashura, Hijri New Year, Mawlid,
    Isra & Mi'raj, Laylat al-Qadr). The countdown ticks every second and is
    continuous (`days · HH:MM:SS`), shows «اليوم» on the event day and picks
    the next occurrence automatically or a user-selected event.
17. **Widget settings**: new `floating_show_prayer`, `floating_show_hijri`,
    `floating_show_event`, `floating_event` settings; switches and event
    selector in Settings → Floating widget; checkable toggles and «إعدادات
    الأداة…» in the widget right-click menu; widget height adapts to the
    visible blocks and clamps itself on-screen.
18. **Adhan audio routing fix**: `AudioService` now tracks the active Windows
    output device (`QMediaDevices` `audioOutputsChanged` + 1.5 s poll, since
    PySide6 does not expose `defaultAudioOutputChanged`), re-binds
    `QAudioOutput` and the chime before each playback and mid-playback, and
    resumes from the same position without emitting a spurious `finished`.
    New `audio_output_device` setting (default = follow system) with a device
    picker and refresh button in Settings → Adhan; `audio_devices` bridge
    method; `audio_device` push event.
19. Tests 37 → 50 (Hijri event dates/adjust/rollover, widget labels, setting
    defaults, output-device selection helpers). Live device-switch check on
    this machine: playback continued across Realtek speakers ↔ USB speakers
    with no spurious finish; widget and settings verified in the real app.
20. Production build refreshed: `MIHRAB-Setup.exe` (root, `dist-public\`,
    `release\Mihrab-Setup-1.1.0.exe`) — 165,672,634 bytes, SHA-256
    `781e596189ecbc80c2c4a8f9db5a25078fc480371d3b208e3967bbf53e0c464f`;
    frozen smoke test and silent install/uninstall from the root installer
    passed (rc 0, 4047 files, auto-relaunch, user data preserved).

---

## 5. Current build status

Environment used: Windows, Python 3.11.9 (`%LOCALAPPDATA%\Programs\Python\Python311`),
PySide6 6.12.0, PyInstaller 6.22.3, Inno Setup 6.7.3 (`ISCC.exe` under
`%LOCALAPPDATA%\Programs\Inno Setup 6`). The sandbox's default `python` is
3.13 without project dependencies — always use Python 3.11.

| Check | Result |
| --- | --- |
| Unit tests | **50 / 50 passed** (`python -m unittest discover -s tests -v`) |
| UI flow harness (`tools/ui_flow.py`) | **All 16 steps passed** (see `tools/flow-shotsE/`) |
| Dev entry point (`python app/main.py`) | Boots, logs `Web UI loaded`, second instance exits 0 |
| Frozen app (`dist/Mihrab/Mihrab.exe`) | Boots, logs `Web UI loaded`; mutex present; second instance exits 0; ~252 MB RAM with window open |
| PyInstaller output | `dist/Mihrab/` — 612 MB (QtWebEngine) |
| User-facing installer | **`MIHRAB-Setup.exe` in the project root** — 165,672,634 bytes |
| Clean publish folder | `dist-public/` — `MIHRAB-Setup.exe`, `MIHRAB-Setup.exe.sha256`, `SHA256SUMS.txt` (all three installer copies byte-identical) |
| Installer SHA-256 | `781e596189ecbc80c2c4a8f9db5a25078fc480371d3b208e3967bbf53e0c464f` |
| Versioned build artifact | `release/Mihrab-Setup-1.1.0.exe` + `.exe.sha256` + `SHA256SUMS.txt` |
| Silent install from root | rc 0, 4047 files, `Mihrab.exe` + `unins000.exe` present, app auto-relaunched (`Web UI loaded`) |
| Silent uninstall test | rc 0, install dir removed, user data folder preserved |
| Update repo slug | Not set locally (expected) — CI writes `app/assets/update-repo.txt` from `github.repository` |
| Signing | No keys generated/committed; build unsigned (Ed25519 supported, see `docs/UPDATES.md`) |

Build command: `powershell -ExecutionPolicy Bypass -File build.ps1`
(add `-SkipInstaller` for app folder only). Every production build publishes
`MIHRAB-Setup.exe` to the project root and refreshes `dist-public/`.

Note: if Mihrab is already running, the installer's `AppMutex` blocks a silent
install (exit code 1) to avoid overwriting files in use; quit Mihrab from the
tray (or use the interactive installer, which asks to close it) before updating
manually.

---

## 6. Incomplete / pending for public distribution

- **GitHub repository** not created/pushed yet. Tagging `v1.1.0` after pushing
  triggers the release workflow (builds, tests, installer, hashes, optional
  signature, release page).
- **License** not chosen (no `LICENSE` file — all rights reserved by default).
  Owner decision.
- **Ed25519 signing keys** not generated. Recommended before public release:
  `python tools/sign_release.py --keygen`, then set both repository secrets
  `MIHRAB_SIGN_KEY_B64` and `MIHRAB_UPDATE_PUBKEY`.
- **Authenticode code signing** not configured (SmartScreen will warn until
  reputation builds). Optional.
- **Auto-location success path** could only be verified negatively on this
  machine (Windows Location Service disabled → correct Arabic error shown).
  Needs a machine with location enabled to confirm a successful fix.
- **Live Adhan firing in the frozen build** is covered by scheduler unit tests
  with a fake audio device, not by waiting for a real prayer time.
- **Update round trip** (publish 1.1.1, download, verify, silent install) must
  be tested once a real repository + release exist.

---

## 7. Known bugs / caveats

- None known in normal flows after this session's fixes.
- `python` on this machine may resolve to Python 3.13 (no PySide6); use the
  3.11 interpreter explicitly.
- Local dev builds without `app/assets/update-repo.txt` show «لم يُضبط رابط
  مستودع التحديثات بعد» in Settings → Updates. That is expected; set
  `MIHRAB_UPDATE_REPO=owner/repo` to test locally.
- Dev-only artifacts (`tools/shots*/`, `tools/flow-shots*/`, `build/`, `dist/`,
  `release/`, `dist-public/`, root `MIHRAB-Setup.exe`) are gitignored.
- The installer's `AppMutex` makes a silent install exit with code 1 while a
  Mihrab instance is running. Quit Mihrab from the tray before a manual silent
  install; the interactive installer and the in-app updater handle this.

---

## 8. Next development tasks (priority order)

1. Create the GitHub repository, push `main`, then push tag `v1.1.0` and verify
   the workflow publishes `MIHRAB-Setup.exe`, `.sha256`, `SHA256SUMS.txt` from
   `dist-public/` (direct link: `/releases/latest/download/MIHRAB-Setup.exe`).
2. (Recommended) Generate the Ed25519 key pair, add both repository secrets,
   re-run the release, and confirm `verified: "signature"` in the app.
3. Add `LICENSE` and repository metadata (description, topics, screenshots).
4. Smoke-test the update round trip with a `v1.1.1` build.
5. Optional polish: Authenticode certificate; measure idle CPU/RAM while hidden;
   add Inno Setup install step to developer docs.
