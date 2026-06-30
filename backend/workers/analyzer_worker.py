"""
QThread worker for analyzing video URLs using yt-dlp.
"""
from PySide6.QtCore import QThread, Signal

import re
import yt_dlp

from backend.models import VideoInfo, FormatInfo
from utils.logger import get_logger

logger = get_logger("VideoDownloader.analyzer")

_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(text: str) -> str:
    return _ANSI_ESCAPE.sub("", text)


class AnalyzerWorker(QThread):
    """
    Fetches video metadata in a background thread.
    Emits signals for results and errors.
    """
    info_ready = Signal(object)     # VideoInfo
    error = Signal(str)
    progress = Signal(str)          # status message

    def __init__(self, url: str, cookies_file: str = "", browser_cookies: str = "",
                 proxy: str = "", username: str = "", password: str = ""):
        super().__init__()
        self.url = url
        self.cookies_file = cookies_file
        self.browser_cookies = browser_cookies
        self.proxy = proxy
        self.username = username
        self.password = password
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        self.progress.emit("Fetching video information...")

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "no_color": True,          # Prevent ANSI codes in error strings
            "extract_flat": False,
            "skip_download": True,
            "noplaylist": False,
        }

        if self.cookies_file:
            ydl_opts["cookiefile"] = self.cookies_file
        if self.browser_cookies:
            ydl_opts["cookiesfrombrowser"] = (self.browser_cookies,)
        if self.proxy:
            ydl_opts["proxy"] = self.proxy
        if self.username:
            ydl_opts["username"] = self.username
        if self.password:
            ydl_opts["password"] = self.password

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)

            if self._cancelled:
                return

            video_info = self._parse_info(info)
            self.info_ready.emit(video_info)

        except yt_dlp.utils.DownloadError as e:
            msg = _strip_ansi(str(e))
            logger.error(f"yt-dlp error for {self.url}: {msg}")
            self.error.emit(self._friendly_error(msg))
        except Exception as e:
            logger.exception(f"Unexpected error analyzing {self.url}")
            self.error.emit(f"Unexpected error: {e}")

    def _parse_info(self, info: dict) -> VideoInfo:
        """Convert yt-dlp info dict to VideoInfo model."""
        is_playlist = info.get("_type") == "playlist"

        video_info = VideoInfo(
            url=self.url,
            title=info.get("title", "Unknown"),
            thumbnail=info.get("thumbnail", ""),
            duration=info.get("duration"),
            uploader=info.get("uploader") or info.get("channel", ""),
            upload_date=self._format_date(info.get("upload_date", "")),
            description=info.get("description", ""),
            view_count=info.get("view_count"),
            like_count=info.get("like_count"),
            webpage_url=info.get("webpage_url", self.url),
            extractor=info.get("extractor", ""),
            is_playlist=is_playlist,
            playlist_count=info.get("playlist_count"),
            playlist_title=info.get("title", "") if is_playlist else "",
            subtitles=info.get("subtitles", {}),
            chapters=info.get("chapters", []) or [],
        )

        # Parse formats
        formats_raw = info.get("formats") or []
        video_info.formats = [self._parse_format(f) for f in formats_raw]

        return video_info

    def _parse_format(self, f: dict) -> FormatInfo:
        vcodec = f.get("vcodec", "none")
        acodec = f.get("acodec", "none")
        resolution = f.get("resolution") or (
            f"{f['width']}x{f['height']}" if f.get("width") and f.get("height") else "audio only"
        )
        return FormatInfo(
            format_id=f.get("format_id", ""),
            ext=f.get("ext", ""),
            resolution=resolution,
            fps=f.get("fps"),
            vcodec=vcodec,
            acodec=acodec,
            filesize=f.get("filesize"),
            filesize_approx=f.get("filesize_approx"),
            tbr=f.get("tbr"),
            vbr=f.get("vbr"),
            abr=f.get("abr"),
            format_note=f.get("format_note", ""),
            is_video_only=(vcodec != "none" and acodec == "none"),
            is_audio_only=(vcodec == "none" and acodec != "none"),
        )

    @staticmethod
    def _format_date(raw: str) -> str:
        if len(raw) == 8:
            return f"{raw[:4]}-{raw[4:6]}-{raw[6:]}"
        return raw

    @staticmethod
    def _friendly_error(msg: str) -> str:
        if "Requested format is not available" in msg:
            return (
                "Requested format is not available for this video.\n"
                "Please select a different quality or use 'Best Quality'."
            )
        if "Unsupported URL" in msg:
            return "This URL is not supported. Please check the URL and try again."
        if "HTTP Error 403" in msg:
            return "Access denied (403). Try adding cookies or logging in."
        if "HTTP Error 404" in msg:
            return "Video not found (404). The video may have been deleted."
        if "Private video" in msg:
            return "This video is private. Please provide authentication credentials."
        if "Sign in" in msg:
            return "This video requires sign-in. Please provide cookies or credentials."
        return msg.replace("ERROR: ", "").strip()
