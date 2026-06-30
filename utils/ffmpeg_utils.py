"""
FFmpeg detection, installation, and path management.
"""
import os
import sys
import shutil
import zipfile
import platform
import subprocess
import urllib.request
from pathlib import Path
from typing import Optional

from utils.logger import get_logger

logger = get_logger("VideoDownloader.ffmpeg")

FFMPEG_DOWNLOAD_URL = (
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
    "ffmpeg-master-latest-win64-gpl.zip"
)


def get_ffmpeg_dir() -> Path:
    """Return the bundled ffmpeg directory."""
    base = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return base / "ffmpeg"


def verify_ffmpeg_for_merge(ffmpeg_path: str = "") -> tuple:
    """
    The authoritative check: does yt-dlp ITSELF consider ffmpeg usable for
    merging separate video+audio streams?

    A file existing on disk (what find_ffmpeg checks) is NOT the same thing.
    yt-dlp runs its own internal probe (FFmpegMergerPP.available / .can_merge())
    before deciding its default format string. If that probe fails, yt-dlp
    silently downgrades from "bestvideo*+bestaudio/best" (true best quality)
    to "best/bestvideo+bestaudio" (prefers a low-quality pre-muxed file first).

    This function reproduces that exact probe so the app can detect — and warn
    about — the precise condition that causes silent quality downgrades,
    instead of letting it happen invisibly.

    Returns (is_usable: bool, detail: str)
    """
    try:
        import yt_dlp
        from yt_dlp.postprocessor import FFmpegMergerPP

        ydl_opts = {"quiet": True, "no_warnings": True}
        if ffmpeg_path:
            ydl_opts["ffmpeg_location"] = ffmpeg_path

        ydl = yt_dlp.YoutubeDL(ydl_opts)
        merger = FFmpegMergerPP(ydl)

        if not merger.available:
            return False, (
                "yt-dlp cannot find a working ffmpeg/ffprobe pair. "
                "Either ffmpeg.exe is missing, not on PATH, or ffprobe.exe "
                "is missing alongside it (both are required, not just ffmpeg.exe)."
            )

        if not merger.can_merge():
            return False, (
                "ffmpeg was found but yt-dlp's merge capability check failed. "
                "Your ffmpeg build may be too old or missing required codecs."
            )

        return True, "ffmpeg is fully usable for merging best-quality streams."

    except Exception as e:
        logger.warning(f"verify_ffmpeg_for_merge failed: {e}")
        return False, f"Could not verify ffmpeg: {e}"


def find_ffmpeg(custom_path: str = "") -> Optional[str]:
    """
    Find ffmpeg binary. Search order:
    1. Custom path from settings
    2. Bundled ffmpeg directory
    3. System PATH
    """
    if custom_path and Path(custom_path).is_file():
        return custom_path

    # Check bundled location
    ffmpeg_dir = get_ffmpeg_dir()
    bundled = ffmpeg_dir / ("ffmpeg.exe" if platform.system() == "Windows" else "ffmpeg")
    if bundled.is_file():
        return str(bundled)

    # Check system PATH
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg

    return None


def get_ffmpeg_version(ffmpeg_path: str) -> Optional[str]:
    """Get the version string of the given ffmpeg binary."""
    try:
        result = subprocess.run(
            [ffmpeg_path, "-version"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW if platform.system() == "Windows" else 0,
        )
        first_line = result.stdout.splitlines()[0] if result.stdout else ""
        return first_line
    except Exception as e:
        logger.warning(f"Could not get ffmpeg version: {e}")
        return None


def download_ffmpeg(progress_callback=None) -> bool:
    """
    Download and extract FFmpeg into the bundled ffmpeg directory.
    Returns True on success, False on failure.
    """
    ffmpeg_dir = get_ffmpeg_dir()
    ffmpeg_dir.mkdir(parents=True, exist_ok=True)

    zip_path = ffmpeg_dir / "ffmpeg.zip"

    try:
        logger.info("Downloading FFmpeg...")

        def _report(block_num, block_size, total_size):
            if progress_callback and total_size > 0:
                downloaded = block_num * block_size
                pct = min(100, int(downloaded * 100 / total_size))
                progress_callback(pct)

        urllib.request.urlretrieve(FFMPEG_DOWNLOAD_URL, zip_path, reporthook=_report)

        logger.info("Extracting FFmpeg...")
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                if member.endswith("/bin/ffmpeg.exe") or member.endswith("/bin/ffprobe.exe"):
                    filename = Path(member).name
                    with zf.open(member) as src, open(ffmpeg_dir / filename, "wb") as dst:
                        dst.write(src.read())

        zip_path.unlink(missing_ok=True)
        logger.info("FFmpeg downloaded and extracted successfully.")
        return True

    except Exception as e:
        logger.error(f"Failed to download FFmpeg: {e}")
        zip_path.unlink(missing_ok=True)
        return False
