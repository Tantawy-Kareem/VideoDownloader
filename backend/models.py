"""
Data models for download items and video information.
"""
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import List, Optional, Dict, Any
import uuid


class DownloadStatus(Enum):
    QUEUED = auto()
    ANALYZING = auto()
    DOWNLOADING = auto()
    PAUSED = auto()
    MERGING = auto()
    CONVERTING = auto()
    COMPLETED = auto()
    FAILED = auto()
    CANCELLED = auto()

    @property
    def label(self) -> str:
        return {
            DownloadStatus.QUEUED: "Queued",
            DownloadStatus.ANALYZING: "Analyzing...",
            DownloadStatus.DOWNLOADING: "Downloading",
            DownloadStatus.PAUSED: "Paused",
            DownloadStatus.MERGING: "Merging",
            DownloadStatus.CONVERTING: "Converting",
            DownloadStatus.COMPLETED: "Completed",
            DownloadStatus.FAILED: "Failed",
            DownloadStatus.CANCELLED: "Cancelled",
        }[self]

    @property
    def color(self) -> str:
        return {
            DownloadStatus.QUEUED: "#888888",
            DownloadStatus.ANALYZING: "#FFA500",
            DownloadStatus.DOWNLOADING: "#4FC3F7",
            DownloadStatus.PAUSED: "#FFD700",
            DownloadStatus.MERGING: "#BA68C8",
            DownloadStatus.CONVERTING: "#BA68C8",
            DownloadStatus.COMPLETED: "#81C784",
            DownloadStatus.FAILED: "#E57373",
            DownloadStatus.CANCELLED: "#888888",
        }[self]


@dataclass
class FormatInfo:
    """Represents a single downloadable format."""
    format_id: str = ""
    ext: str = ""
    resolution: str = ""
    fps: Optional[float] = None
    vcodec: str = ""
    acodec: str = ""
    filesize: Optional[int] = None
    filesize_approx: Optional[int] = None
    tbr: Optional[float] = None  # total bitrate
    vbr: Optional[float] = None  # video bitrate
    abr: Optional[float] = None  # audio bitrate
    format_note: str = ""
    is_video_only: bool = False
    is_audio_only: bool = False

    @property
    def filesize_display(self) -> str:
        size = self.filesize or self.filesize_approx
        if not size:
            return "~"
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"

    @property
    def display_name(self) -> str:
        parts = []
        if self.resolution and self.resolution != "audio only":
            parts.append(self.resolution)
        if self.fps:
            parts.append(f"{int(self.fps)}fps")
        if self.ext:
            parts.append(self.ext.upper())
        if self.format_note:
            parts.append(f"({self.format_note})")
        parts.append(f"[{self.filesize_display}]")
        return " ".join(parts)


@dataclass
class VideoInfo:
    """Complete information about a video fetched from yt-dlp."""
    url: str = ""
    title: str = ""
    thumbnail: str = ""
    duration: Optional[int] = None
    uploader: str = ""
    upload_date: str = ""
    description: str = ""
    view_count: Optional[int] = None
    like_count: Optional[int] = None
    webpage_url: str = ""
    extractor: str = ""
    is_playlist: bool = False
    playlist_count: Optional[int] = None
    playlist_title: str = ""
    formats: List[FormatInfo] = field(default_factory=list)
    subtitles: Dict[str, Any] = field(default_factory=dict)
    chapters: List[Dict] = field(default_factory=list)

    @property
    def duration_display(self) -> str:
        if self.duration is None:
            return "Unknown"
        h, rem = divmod(self.duration, 3600)
        m, s = divmod(rem, 60)
        if h:
            return f"{h}:{m:02d}:{s:02d}"
        return f"{m}:{s:02d}"

    @property
    def video_formats(self) -> List[FormatInfo]:
        return [f for f in self.formats if not f.is_audio_only]

    @property
    def audio_formats(self) -> List[FormatInfo]:
        return [f for f in self.formats if f.is_audio_only]


@dataclass
class DownloadOptions:
    """User-selected download options."""
    url: str = ""
    output_folder: str = ""
    filename_template: str = "%(title)s.%(ext)s"
    # Type
    download_type: str = "video+audio"  # video+audio | video | audio | playlist
    format_id: str = "bestvideo+bestaudio"
    # Audio
    audio_format: str = "mp3"
    audio_bitrate: str = "192"
    # Subtitles
    write_subtitles: bool = False
    subtitle_langs: str = "en"
    # Extras
    embed_thumbnail: bool = False
    embed_metadata: bool = False
    embed_chapters: bool = False
    write_thumbnail: bool = False
    # Playlist
    playlist_start: Optional[int] = None
    playlist_end: Optional[int] = None
    playlist_items: Optional[str] = None
    # Auth
    cookies_file: str = ""
    browser_cookies: str = ""
    username: str = ""
    password: str = ""
    # Advanced
    proxy: str = ""
    rate_limit: str = ""
    retry_count: int = 3
    custom_args: str = ""
    ffmpeg_path: str = ""


@dataclass
class DownloadItem:
    """Represents a single item in the download queue."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    url: str = ""
    title: str = ""
    thumbnail_url: str = ""
    status: DownloadStatus = DownloadStatus.QUEUED
    options: DownloadOptions = field(default_factory=DownloadOptions)
    progress: float = 0.0        # 0–100
    speed: str = ""
    eta: str = ""
    downloaded_bytes: int = 0
    total_bytes: int = 0
    file_path: str = ""
    error_message: str = ""
    history_id: int = 0

    @property
    def size_display(self) -> str:
        def fmt(b):
            for unit in ("B", "KB", "MB", "GB"):
                if b < 1024:
                    return f"{b:.1f} {unit}"
                b /= 1024
            return f"{b:.1f} TB"

        if self.total_bytes:
            return f"{fmt(self.downloaded_bytes)} / {fmt(self.total_bytes)}"
        if self.downloaded_bytes:
            return fmt(self.downloaded_bytes)
        return ""
