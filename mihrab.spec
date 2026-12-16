# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build definition for Mihrab (Windows, one-folder, windowed)."""
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

block_cipher = None

hiddenimports = [
    "app",
    "app.core",
    "app.core.prayer",
    "app.ui",
]
hiddenimports += collect_submodules("winrt")
hiddenimports += [
    "cryptography.hazmat.primitives.asymmetric.ed25519",
    "cryptography.hazmat.primitives.serialization",
]

datas = [
    ("app/ui/web", "app/ui/web"),
    ("app/assets", "app/assets"),
    ("app/data", "app/data"),
]
# The winrt projections ship .pyd/.dll payloads that PyInstaller does not see.
datas += collect_data_files("winrt", include_py_files=True)
# IANA time-zone data for zoneinfo on Windows (tzdata package; see requirements.txt).
try:
    datas += collect_data_files("tzdata")
except Exception:
    pass

a = Analysis(
    ["app/main.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "pydoc", "pytest"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Mihrab",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="app/assets/icon.ico",
    version="packaging/version_info.txt",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Mihrab",
)
