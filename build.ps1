# Build Mihrab for Windows (one-folder app + Inno Setup installer).
# Usage:
#   powershell -ExecutionPolicy Bypass -File build.ps1
#   powershell -ExecutionPolicy Bypass -File build.ps1 -SkipInstaller
#   powershell -ExecutionPolicy Bypass -File build.ps1 -InstallDeps
#
# Requirements:
#   Python 3.11 x64, dependencies from requirements-dev.txt,
#   Inno Setup 6 (ISCC.exe) for the installer step.
param(
    [switch]$SkipInstaller,
    [switch]$InstallDeps,
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$version = (Select-String -Path "app\core\paths.py" -Pattern 'APP_VERSION = "([^"]+)"').Matches[0].Groups[1].Value
Write-Host "Building Mihrab $version" -ForegroundColor Cyan

if ($InstallDeps) {
    python -m pip install --upgrade pip
    python -m pip install -r requirements-dev.txt
}

if (-not $SkipTests) {
    $env:PYTHONIOENCODING = "utf-8"
    python -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw "Tests failed; aborting build." }
}

Write-Host "Cleaning previous output" -ForegroundColor Cyan
Remove-Item -Recurse -Force build, dist, release -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force release | Out-Null

Write-Host "Running PyInstaller" -ForegroundColor Cyan
python -m PyInstaller --clean --noconfirm mihrab.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$exe = "dist\Mihrab\Mihrab.exe"
if (-not (Test-Path $exe)) { throw "Expected $exe was not produced." }

if (-not $SkipInstaller) {
    $iscc = $null
    $candidates = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    )
    foreach ($c in $candidates) { if (Test-Path $c) { $iscc = $c; break } }
    if (-not $iscc) {
        $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
        if ($cmd) { $iscc = $cmd.Source }
    }
    if ($iscc) {
        Write-Host "Compiling installer with $iscc" -ForegroundColor Cyan
        & $iscc "/DAppVersion=$version" "installer\mihrab.iss"
        if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed." }
    } else {
        Write-Warning "ISCC.exe not found. The app folder is ready in dist\Mihrab but no installer was produced."
        Write-Warning "Install Inno Setup 6 from https://jrsoftware.org/isdl.php and run this script again."
    }
}

$installer = Get-ChildItem release -Filter "Mihrab-Setup-*.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
$targets = @()
if ($installer) { $targets += $installer.FullName }

$hashes = @()
foreach ($file in $targets) {
    $hash = (Get-FileHash -Algorithm SHA256 $file).Hash.ToLower()
    $hashes += "$hash  $(Split-Path -Leaf $file)"
    Set-Content -Path "$file.sha256" -Value "$hash  $(Split-Path -Leaf $file)" -Encoding ascii
}
if ($hashes.Count -gt 0) {
    Set-Content -Path "release\SHA256SUMS.txt" -Value ($hashes -join "`n") -Encoding ascii
}

# Optional detached Ed25519 signature (used by the in-app updater when a public
# key is bundled). Set MIHRAB_SIGN_KEY_B64 to a base64-encoded private key.
if ($installer -and $env:MIHRAB_SIGN_KEY_B64) {
    Write-Host "Signing installer (Ed25519)" -ForegroundColor Cyan
    python tools\sign_release.py $installer.FullName
    if ($LASTEXITCODE -ne 0) { throw "Signing failed." }
}

Write-Host ""
Write-Host "Done. Output:" -ForegroundColor Green
Write-Host "  App folder : dist\Mihrab"
if ($installer) { Write-Host "  Installer  : $($installer.FullName)" }
Get-ChildItem release | ForEach-Object { Write-Host "  release\$($_.Name)" }
