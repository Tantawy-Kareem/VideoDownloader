"""
QThread worker for downloading videos using yt-dlp.

Format selection rules (the core of quality correctness):
  - BEST_QUALITY_SENTINEL → do NOT pass -f to yt-dlp at all.
    yt-dlp's own default is always the highest quality available.
    This is exactly what `yt-dlp URL` does on the command line.
  - Real format string (e.g. "137+140", "22", "bestaudio") → pass directly.
    No fallback chains are appended that could silently downgrade quality.
  - Audio-only mode → always uses "bestaudio/best" regardless of format_id.
"""
import os
import re
import threading
from pathlib import Path
from typing import Optional

import yt_dlp
from PySide6.QtCore import QThread, Signal

from backend.models import DownloadItem, DownloadStatus, DownloadOptions
from utils.logger import get_logger
from utils.ffmpeg_utils import verify_ffmpeg_for_merge

logger = get_logger("VideoDownloader.downloader")

# Must match the sentinel in video_info_panel.py
BEST_QUALITY_SENTINEL = "__BEST__"

# Strips ANSI colour escape codes that yt-dlp may embed in error strings
_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(text: str) -> str:
    return _ANSI_ESCAPE.sub("", text)


class DownloadWorker(QThread):
    """Downloads a single DownloadItem in a background thread."""

    progress_updated = Signal(str, float, str, str, int, int)
    status_changed   = Signal(str, object)
    completed        = Signal(str, str)
    failed           = Signal(str, str)
    log_message      = Signal(str, str)

    def __init__(self, item: DownloadItem):
        super().__init__()
        self.item = item
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._cancel = False
        self._current_ydl: Optional[yt_dlp.YoutubeDL] = None

    def pause(self) -> None:
        self._pause_event.clear()
        self.status_changed.emit(self.item.id, DownloadStatus.PAUSED)

    def resume(self) -> None:
        self._pause_event.set()
        self.status_changed.emit(self.item.id, DownloadStatus.DOWNLOADING)

    def cancel(self) -> None:
        self._cancel = True
        self._pause_event.set()
        if self._current_ydl:
            self._current_ydl.params["nopart"] = True

    def run(self) -> None:
        item = self.item
        opts = item.options

        self.status_changed.emit(item.id, DownloadStatus.DOWNLOADING)

        output_dir = opts.output_folder or str(Path.home() / "Downloads")
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        # Resolve the ACTUAL ffmpeg location once. This same resolved value
        # is used both for the pre-flight verification below and for the
        # real download, so there is zero chance of a mismatch between
        # "what we checked" and "what yt-dlp actually uses".
        from utils.ffmpeg_utils import find_ffmpeg as _find_ffmpeg
        resolved_ffmpeg = _find_ffmpeg(opts.ffmpeg_path)
        ffmpeg_location = str(Path(resolved_ffmpeg).parent) if resolved_ffmpeg else ""

        # ── Pre-flight check: will this download actually need to merge ──────
        # separate video+audio streams? If so, verify ffmpeg is REALLY usable
        # by yt-dlp's own internal probe — not just "a file exists somewhere".
        # Without this, yt-dlp silently downgrades to a low-quality pre-muxed
        # file and gives no indication anything went wrong.
        needs_merge = (
            opts.download_type in ("video+audio", "video")
            and (
                not opts.format_id
                or opts.format_id == BEST_QUALITY_SENTINEL
                or "+" in opts.format_id
            )
        )
        if needs_merge:
            ok, detail = verify_ffmpeg_for_merge(ffmpeg_location)
            if not ok:
                logger.error(f"FFmpeg merge check failed [{item.id}]: {detail}")
                self.status_changed.emit(item.id, DownloadStatus.FAILED)
                self.failed.emit(
                    item.id,
                    "Cannot download true best quality — FFmpeg is not usable.\n\n"
                    f"{detail}\n\n"
                    "Fix: Go to Settings → FFmpeg → 'Download FFmpeg Automatically', "
                    "or manually place both ffmpeg.exe AND ffprobe.exe in the same "
                    "folder and set that path in Settings → FFmpeg.\n\n"
                    "Without this, yt-dlp (even from the command line) silently "
                    "falls back to a low-quality pre-muxed file."
                )
                return
            else:
                logger.info(f"FFmpeg merge check passed [{item.id}]: {detail}")

        outtmpl   = str(Path(output_dir) / opts.filename_template)
        ydl_opts  = self._build_ydl_opts(opts, outtmpl, ffmpeg_location)

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                self._current_ydl = ydl
                ydl.download([item.url])

            if self._cancel:
                self.status_changed.emit(item.id, DownloadStatus.CANCELLED)
                return

            file_path = self._find_output_file(output_dir)
            self.status_changed.emit(item.id, DownloadStatus.COMPLETED)
            self.completed.emit(item.id, file_path)

        except yt_dlp.utils.DownloadError as e:
            if self._cancel:
                self.status_changed.emit(item.id, DownloadStatus.CANCELLED)
            else:
                msg = _strip_ansi(str(e)).replace("ERROR: ", "").strip()
                logger.error(f"Download failed [{item.id}]: {msg}")
                self.status_changed.emit(item.id, DownloadStatus.FAILED)
                self.failed.emit(item.id, self._friendly_error(msg))

        except Exception as e:
            logger.exception(f"Unexpected download error [{item.id}]")
            self.status_changed.emit(item.id, DownloadStatus.FAILED)
            self.failed.emit(item.id, _strip_ansi(str(e)))

    # ── Options builder ────────────────────────────────────────────────────────

    def _build_ydl_opts(self, opts: DownloadOptions, outtmpl: str, ffmpeg_location: str = "") -> dict:
        """
        Build the yt-dlp options dict.

        Key rule: we set the "format" key ONLY when the user explicitly chose
        something. When they chose "Best Quality" (sentinel), we leave "format"
        unset so yt-dlp uses its own default — which is always the best available.
        """
        ydl_opts: dict = {
            "outtmpl":   outtmpl,
            "quiet":     True,
            "no_warnings": True,
            "no_color":  True,
            "retries":   opts.retry_count,
            "progress_hooks":     [self._progress_hook],
            "postprocessor_hooks":[self._pp_hook],
            "concurrent_fragment_downloads": 4,
        }

        is_best   = (not opts.format_id or opts.format_id == BEST_QUALITY_SENTINEL)
        dt        = opts.download_type

        if dt == "audio":
            # Audio extraction: always pick best audio source regardless of
            # format_id, then convert to the chosen codec.
            if not is_best and opts.format_id:
                ydl_opts["format"] = opts.format_id   # specific audio stream
            else:
                ydl_opts["format"] = "bestaudio/best"
            ydl_opts["postprocessors"] = [{
                "key":             "FFmpegExtractAudio",
                "preferredcodec":  opts.audio_format,
                "preferredquality": opts.audio_bitrate,
            }]

        elif dt == "video":
            if not is_best:
                # Exact format_id the user picked from the stream list
                ydl_opts["format"] = opts.format_id
            # else: no "format" key → yt-dlp default (best video)

        else:
            # Video + Audio (the most important path)
            if is_best:
                # Do NOT set "format" at all.
                # yt-dlp default = bestvideo+bestaudio merged = always best quality.
                pass
            else:
                # User picked a real combined ID like "137+140" or a specific stream.
                ydl_opts["format"] = opts.format_id
            # Always request mp4 container for the merged output
            ydl_opts["merge_output_format"] = "mp4"

        # FFmpeg location — uses the path already resolved + verified in run(),
        # ensuring the pre-flight check and the actual download agree exactly.
        if ffmpeg_location:
            ydl_opts["ffmpeg_location"] = ffmpeg_location

        # Post-processors (thumbnail embed, metadata, chapters)
        postprocessors = list(ydl_opts.get("postprocessors", []))
        if opts.embed_thumbnail and dt != "audio":
            postprocessors.append({"key": "EmbedThumbnail"})
        if opts.embed_metadata:
            postprocessors.append({"key": "FFmpegMetadata", "add_metadata": True})
        if opts.embed_chapters:
            postprocessors.append({"key": "FFmpegSplitChapters"})
        if postprocessors:
            ydl_opts["postprocessors"] = postprocessors

        # Subtitles
        if opts.write_subtitles:
            ydl_opts["writesubtitles"]  = True
            ydl_opts["subtitleslangs"]  = opts.subtitle_langs.split(",")
            ydl_opts["subtitlesformat"] = "srt"

        if opts.write_thumbnail:
            ydl_opts["writethumbnail"] = True

        # Authentication
        if opts.cookies_file:
            ydl_opts["cookiefile"] = opts.cookies_file
        if opts.browser_cookies:
            ydl_opts["cookiesfrombrowser"] = (opts.browser_cookies,)
        if opts.username:
            ydl_opts["username"] = opts.username
        if opts.password:
            ydl_opts["password"] = opts.password

        # Network
        if opts.proxy:
            ydl_opts["proxy"] = opts.proxy
        if opts.rate_limit:
            parsed = self._parse_rate_limit(opts.rate_limit)
            if parsed:
                ydl_opts["ratelimit"] = parsed

        # Playlist range
        if opts.playlist_start:
            ydl_opts["playliststart"] = opts.playlist_start
        if opts.playlist_end:
            ydl_opts["playlistend"] = opts.playlist_end
        if opts.playlist_items:
            ydl_opts["playlist_items"] = opts.playlist_items

        # Custom yt-dlp args
        if opts.custom_args:
            self._apply_custom_args(ydl_opts, opts.custom_args)

        return ydl_opts

    # ── Progress / post-processor hooks ───────────────────────────────────────

    def _progress_hook(self, d: dict) -> None:
        if self._cancel:
            raise yt_dlp.utils.DownloadError("Cancelled by user")
        self._pause_event.wait()

        status = d.get("status")
        if status == "downloading":
            downloaded = d.get("downloaded_bytes", 0) or 0
            total      = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            speed_raw  = d.get("speed") or 0
            eta_raw    = d.get("eta")
            pct        = (downloaded / total * 100) if total else 0
            self.progress_updated.emit(
                self.item.id, pct,
                self._fmt_speed(speed_raw),
                self._fmt_eta(eta_raw),
                downloaded, total,
            )
        elif status == "finished":
            self.log_message.emit(self.item.id, f"Finished: {d.get('filename', '')}")

    def _pp_hook(self, d: dict) -> None:
        if d.get("status") == "started":
            pp = d.get("postprocessor", "")
            if "Merge" in pp or "FFmpeg" in pp:
                self.status_changed.emit(self.item.id, DownloadStatus.MERGING)

    # ── Static helpers ─────────────────────────────────────────────────────────

    @staticmethod
    def _friendly_error(msg: str) -> str:
        if "Requested format is not available" in msg:
            return (
                "The selected format is not available for this video.\n"
                "Please select 'Best Quality (auto)' or choose a different quality."
            )
        if "Unsupported URL" in msg:
            return "This URL is not supported. Please check the link and try again."
        if "HTTP Error 403" in msg:
            return "Access denied (403). Try adding cookies or authentication credentials."
        if "HTTP Error 404" in msg:
            return "Video not found (404). It may have been deleted or made private."
        if "Private video" in msg:
            return "This video is private. Please provide authentication credentials in Settings."
        if "Sign in" in msg:
            return "Sign-in required. Please add browser cookies in Settings → Authentication."
        if "ffmpeg" in msg.lower() and (
            "not found" in msg.lower() or "unavailable" in msg.lower()
        ):
            return (
                "FFmpeg is required to merge video+audio but was not found.\n"
                "Go to Settings → FFmpeg → Download FFmpeg Automatically."
            )
        return msg

    @staticmethod
    def _fmt_speed(bps: float) -> str:
        if not bps:
            return ""
        for unit in ("B/s", "KB/s", "MB/s", "GB/s"):
            if bps < 1024:
                return f"{bps:.1f} {unit}"
            bps /= 1024
        return f"{bps:.1f} GB/s"

    @staticmethod
    def _fmt_eta(seconds) -> str:
        if seconds is None:
            return ""
        seconds = int(seconds)
        m, s = divmod(seconds, 60)
        h, m = divmod(m, 60)
        if h:
            return f"{h}h {m}m {s}s"
        if m:
            return f"{m}m {s}s"
        return f"{s}s"

    @staticmethod
    def _parse_rate_limit(rate: str) -> Optional[int]:
        rate = rate.strip().upper()
        m = re.match(r"^(\d+(?:\.\d+)?)\s*([KMGT]?)$", rate)
        if not m:
            return None
        val  = float(m.group(1))
        unit = m.group(2)
        multiplier = {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4}
        return int(val * multiplier.get(unit, 1))

    @staticmethod
    def _find_output_file(folder: str) -> str:
        folder_path = Path(folder)
        if not folder_path.exists():
            return ""
        files = sorted(
            folder_path.glob("*"),
            key=lambda f: f.stat().st_mtime,
            reverse=True,
        )
        for f in files:
            if f.is_file() and not f.name.endswith(".part"):
                return str(f)
        return ""

    @staticmethod
    def _apply_custom_args(ydl_opts: dict, custom_args: str) -> None:
        for part in custom_args.split():
            if "=" in part:
                k, v = part.split("=", 1)
                ydl_opts[k.strip("-").replace("-", "_")] = v
