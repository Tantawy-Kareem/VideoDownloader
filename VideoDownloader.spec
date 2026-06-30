# -*- mode: python ; coding: utf-8 -*-
# VideoDownloader.spec
#
# Build command:
#   pyinstaller VideoDownloader.spec
#
# Or (simpler, using build.py):
#   python build.py

import sys
import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH)

# ── Collect yt-dlp extractors and data files ──────────────────────────────────
yt_dlp_datas = collect_data_files("yt_dlp")

# ── Hidden imports ─────────────────────────────────────────────────────────────
hidden_imports = (
    collect_submodules("yt_dlp")
    + collect_submodules("yt_dlp.extractor")
    + [
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
        "PySide6.QtNetwork",
        "sqlite3",
        "urllib.request",
        "urllib.parse",
        "threading",
        "pathlib",
        "logging",
        "logging.handlers",
        "json",
        "re",
        "subprocess",
        "zipfile",
        "uuid",
        "dataclasses",
        "enum",
        "typing",
    ]
)

# ── Extra data: icons, ffmpeg placeholder ─────────────────────────────────────
datas = (
    yt_dlp_datas
    + [
        (str(ROOT / "icons"),   "icons"),
        (str(ROOT / "assets"),  "assets"),
    ]
)

# ── Binaries (ffmpeg if bundled) ───────────────────────────────────────────────
binaries = []
ffmpeg_exe = ROOT / "ffmpeg" / "ffmpeg.exe"
ffprobe_exe = ROOT / "ffmpeg" / "ffprobe.exe"
if ffmpeg_exe.exists():
    binaries.append((str(ffmpeg_exe), "ffmpeg"))
if ffprobe_exe.exists():
    binaries.append((str(ffprobe_exe), "ffmpeg"))

# ── Analysis ───────────────────────────────────────────────────────────────────
a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "numpy",
        "scipy",
        "PIL",
        "cv2",
        "PyQt5",
        "PyQt6",
        "wx",
        "gtk",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VideoDownloader",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,          # No console window
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "icons" / "app.ico") if (ROOT / "icons" / "app.ico").exists() else None,
    version_file=str(ROOT / "version_info.txt") if (ROOT / "version_info.txt").exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="VideoDownloader",
)
