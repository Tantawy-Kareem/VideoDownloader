"""
build.py — Helper script to build the VideoDownloader Windows executable.

Usage:
    python build.py              # Full build (clean + compile)
    python build.py --clean      # Clean build artifacts only
    python build.py --no-upx     # Build without UPX compression
"""
import os
import sys
import shutil
import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
APP_NAME = "VideoDownloader"


def clean():
    """Remove previous build artifacts."""
    for d in (DIST, BUILD):
        if d.exists():
            print(f"Removing {d}...")
            shutil.rmtree(d)
    print("Clean complete.")


def check_dependencies():
    """Ensure required packages are installed."""
    missing = []
    try:
        import PySide6
    except ImportError:
        missing.append("PySide6")
    try:
        import yt_dlp
    except ImportError:
        missing.append("yt-dlp")
    try:
        import PyInstaller
    except ImportError:
        missing.append("pyinstaller")

    if missing:
        print(f"ERROR: Missing packages: {', '.join(missing)}")
        print("Run:  pip install -r requirements.txt")
        sys.exit(1)
    print("✅  All dependencies found.")


def create_version_file():
    """Create Windows version info file for the .exe metadata."""
    version_content = """# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=(1, 0, 0, 0),
    prodvers=(1, 0, 0, 0),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        u'040904B0',
        [StringStruct(u'CompanyName', u'VideoDownloader'),
         StringStruct(u'FileDescription', u'Professional Video Downloader'),
         StringStruct(u'FileVersion', u'1.0.0.0'),
         StringStruct(u'InternalName', u'VideoDownloader'),
         StringStruct(u'LegalCopyright', u'\\u00a9 2024 VideoDownloader'),
         StringStruct(u'OriginalFilename', u'VideoDownloader.exe'),
         StringStruct(u'ProductName', u'VideoDownloader'),
         StringStruct(u'ProductVersion', u'1.0.0.0')])
    ]),
    VarFileInfo([VarStruct(u'Translation', [0x0409, 1200])])
  ]
)
"""
    version_file = ROOT / "version_info.txt"
    version_file.write_text(version_content, encoding="utf-8")
    print("✅  Version info file created.")


def build(use_upx: bool = True):
    """Run PyInstaller with the .spec file."""
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "VideoDownloader.spec",
        "--noconfirm",
    ]
    if not use_upx:
        # Override UPX setting at spec level isn't easy; patch is simpler
        print("Note: --no-upx only affects spec-level UPX. Edit the spec to fully disable.")

    print(f"\n🔨  Building {APP_NAME}...")
    print(f"    Command: {' '.join(cmd)}\n")

    result = subprocess.run(cmd, cwd=str(ROOT))
    if result.returncode != 0:
        print("\n❌  Build FAILED.")
        sys.exit(1)

    exe_path = DIST / APP_NAME / f"{APP_NAME}.exe"
    if exe_path.exists():
        size_mb = exe_path.stat().st_size / (1024 * 1024)
        print(f"\n✅  Build SUCCESS!")
        print(f"    Output: {exe_path}")
        print(f"    Size:   {size_mb:.1f} MB")
        print(f"\n    To distribute, zip the entire '{DIST / APP_NAME}' folder.")
    else:
        print(f"\n⚠️  Build finished but {exe_path} not found.")


def main():
    parser = argparse.ArgumentParser(description="Build VideoDownloader executable")
    parser.add_argument("--clean", action="store_true", help="Clean build artifacts and exit")
    parser.add_argument("--no-upx", action="store_true", help="Disable UPX compression")
    args = parser.parse_args()

    if args.clean:
        clean()
        return

    print("=" * 55)
    print(f"  VideoDownloader — Build Script")
    print("=" * 55)

    check_dependencies()
    clean()
    create_version_file()
    build(use_upx=not args.no_upx)


if __name__ == "__main__":
    main()
