# Mihrab update & release guide

## How the in-app updater works

1. Every 24 hours (and whenever the user presses **Check for updates**) the app calls:

   `GET https://api.github.com/repos/<owner>/<repo>/releases/latest`

2. It selects the release asset ending in `.exe` whose name contains `Setup`.
3. It compares the release tag with `APP_VERSION` (`app/core/paths.py`).
4. When a newer version exists the app shows **يتوفر تحديث جديد لتطبيق مِحراب**, the release notes, size and version.
5. Downloading is explicit. Progress is reported to the Settings page.
6. Before anything is executed the file must pass verification:
   - the SHA-256 digest published in the GitHub API (`digest: "sha256:..."`), or
   - a `*.sha256` companion asset, or
   - both, when available.
7. When a public key is bundled (or the release publishes a `Setup-*.exe.sig` asset), the Ed25519 signature is mandatory: both sides must be present and valid, otherwise the file is deleted and the update is aborted. This is fail-closed, so a keyless or unsigned build can never be installed over a signed one.
8. Installation only starts after the user confirms. The app exits and launches the installer with Inno Setup silent flags, then the installer reopens Mihrab.
9. There is no forced restart. **Postpone** hides the prompt for that version; the user can still install later from Settings → Updates.

Offline or blocked-network conditions produce a quiet Arabic message and never block startup. A missing release, a rate-limit response or a missing hash is reported and nothing is installed.

## Repository configuration

The updater only trusts one repository slug. It is resolved in this order:

1. `MIHRAB_UPDATE_REPO` environment variable (useful for local tests).
2. `app/assets/update-repo.txt` written at build time.
3. The documented placeholder `OWNER/mihrab`.

The release workflow writes `${{ github.repository }}` into `app/assets/update-repo.txt` before building, so published installers point at the right repository automatically. That file is gitignored to avoid stale values.

Local test example:

```powershell
$env:MIHRAB_UPDATE_REPO="my-user/mihrab"
$env:MIHRAB_HOME="$env:TEMP\mihrab-update-test"
python app\main.py
```

## Release checklist

1. Bump `APP_VERSION` in `app/core/paths.py` and `packaging/version_info.txt`.
2. Update `README.md` / release notes if behaviour changed.
3. Commit and push.
4. Create and push a tag:

   ```powershell
   git tag v1.1.0
   git push origin v1.1.0
   ```

5. `.github/workflows/release.yml` runs the tests, builds the one-folder app with PyInstaller, compiles the Inno Setup installer, copies it to `MIHRAB-Setup.exe` in the project root and to the clean `dist-public\` folder, writes `.sha256` files, optionally signs the installer, and attaches `MIHRAB-Setup.exe`, its checksum and signature from `dist-public\` to the GitHub release. The direct download link is `https://github.com/<owner>/<repo>/releases/latest/download/MIHRAB-Setup.exe`.
6. Verify the published assets and notes on the release page.
7. Install the published build once and run **Settings → Updates → Check for updates** to confirm the round trip.

## Signing (recommended)

Unsigned EXEs work, but Windows SmartScreen will warn until the publisher builds reputation. Two independent layers are supported:

- **SHA-256 digest** — always required by the updater. GitHub populates asset digests automatically; the workflow also publishes `.sha256` files as a fallback.
- **Ed25519 detached signature** — optional, verified locally before execution. It proves the file was produced by the project's CI.

Generate a key pair once:

```powershell
python tools/sign_release.py --keygen
```

- Store the printed private value as the repository secret `MIHRAB_SIGN_KEY_B64`.
- Store the printed public value as the repository secret `MIHRAB_UPDATE_PUBKEY`. The workflow embeds it as `app/assets/update-public-key.txt`; a local build can also supply it through the `MIHRAB_UPDATE_PUBKEY` environment variable.
- Set **both** secrets or neither. The workflow refuses to build when only one is present, because a bundled public key makes the updater reject unsigned releases.
- Never commit the private key. Rotate it by publishing a new build with a new public key if it leaks.

Authenticode code signing is not configured in this repository. If you have a certificate, sign `Mihrab.exe` and the installer in CI before publishing; the in-app updater does not depend on Authenticode, but Windows reputation and SmartScreen do.

## Inno Setup flags used by the updater

```
/SILENT /SUPPRESSMSGBOXES /CLOSEAPPLICATIONS /NORESTART /RESTARTAPPLICATIONS
```

The installer is per-user (`%LOCALAPPDATA%\Programs\Mihrab`) and never touches `%APPDATA%\Mihrab`, so settings, azkar progress, tasbeeh history and imported adhan files survive upgrades.

## Troubleshooting

| Symptom | Meaning / action |
| --- | --- |
| «لم يُضبط رابط مستودع التحديثات بعد» | Build without `update-repo.txt`; set `MIHRAB_UPDATE_REPO` for a portable test build. |
| «لا يوجد إصدار منشور بعد» | The repository has no published (non-draft, non-prerelease) release. |
| «تعذّر التحقق من سلامة ملف التحديث» | The release has no SHA-256 digest and no `.sha256` asset. Add one before publishing. |
| «توقيع التحديث غير صالح» | The signature does not match the public key; the download was deleted. Re-sign and republish. |
| «التحديث غير موقّع رقميًا» | The build embeds a public key but the release has no `.sig` asset. Publish the signature or rebuild without the key. |
| «التحديث موقّع لكن مفتاح التحقق غير مضمّن» | The release has a `.sig` asset but the build has no public key. Set `MIHRAB_UPDATE_PUBKEY` and rebuild. |
| No update toast | The installed version is already current, the update was postponed, or the 24-hour window has not elapsed. |

## Removing the feature

If you fork Mihrab without GitHub Releases, set `update_check_auto` to `false` (Settings → Updates) or leave the repository unconfigured; the updater then stays dormant and never contacts the network.
