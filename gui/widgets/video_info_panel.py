"""
Video information panel: shows thumbnail, metadata, format selection, and download options.

Format selection strategy:
- "Best Quality" → NO -f flag passed to yt-dlp at all. yt-dlp default is always the
  true best quality (bestvideo+bestaudio merged). This is identical to running
  `yt-dlp URL` on the command line.
- Resolution presets (1080p, 720p, …) → read the video's ACTUAL available format IDs
  returned by the analyzer, pick the best video stream at/below that height plus the
  best audio stream, and pass the combined real IDs like "137+140".
- Individual format rows → use the real format_id from the video directly.
"""
import re
from typing import Optional, List, Tuple
import urllib.request
import threading

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QGroupBox, QFormLayout, QCheckBox, QLineEdit,
    QRadioButton, QButtonGroup, QSizePolicy, QFrame,
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QPixmap, QFont

from backend.models import VideoInfo, DownloadOptions, FormatInfo

# Sentinel stored as combo item data when "Best Quality" is selected.
# The download worker treats this as "don't pass -f at all".
BEST_QUALITY_SENTINEL = "__BEST__"


class ThumbnailWidget(QLabel):
    """Loads and displays a video thumbnail asynchronously."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(240, 135)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet(
            "background-color: #181825; border-radius: 6px; color: #585B70;"
        )
        self.setText("No thumbnail")
        self._current_url = ""

    def load_url(self, url: str) -> None:
        if url == self._current_url:
            return
        self._current_url = url
        if not url:
            self.setText("No thumbnail")
            return
        self.setText("Loading...")
        threading.Thread(target=self._fetch, args=(url,), daemon=True).start()

    def _fetch(self, url: str) -> None:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = resp.read()
            pixmap = QPixmap()
            pixmap.loadFromData(data)
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    240, 135, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
                self.setPixmap(scaled)
        except Exception:
            self.setText("No thumbnail")


class VideoInfoPanel(QWidget):
    """
    Displays fetched video metadata and download configuration options.
    Emits download_requested with a fully populated DownloadOptions.
    """
    download_requested = Signal(object)  # DownloadOptions

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._video_info: Optional[VideoInfo] = None
        self._build_ui()
        self.setVisible(False)

    # ── UI Construction ────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 8, 0, 0)
        main_layout.setSpacing(12)

        # Thumbnail + metadata row
        top = QHBoxLayout()
        top.setSpacing(16)

        self.thumbnail = ThumbnailWidget()
        top.addWidget(self.thumbnail, 0, Qt.AlignTop)

        meta_layout = QVBoxLayout()
        meta_layout.setSpacing(4)

        self.lbl_title = QLabel()
        self.lbl_title.setObjectName("label_title")
        self.lbl_title.setWordWrap(True)
        bold = QFont()
        bold.setPointSize(12)
        bold.setBold(True)
        self.lbl_title.setFont(bold)
        meta_layout.addWidget(self.lbl_title)

        self.lbl_uploader = QLabel()
        self.lbl_uploader.setObjectName("label_subtitle")
        meta_layout.addWidget(self.lbl_uploader)

        self.lbl_duration = QLabel()
        self.lbl_duration.setObjectName("label_subtitle")
        meta_layout.addWidget(self.lbl_duration)

        self.lbl_date = QLabel()
        self.lbl_date.setObjectName("label_subtitle")
        meta_layout.addWidget(self.lbl_date)

        self.lbl_extractor = QLabel()
        self.lbl_extractor.setObjectName("label_accent")
        meta_layout.addWidget(self.lbl_extractor)

        meta_layout.addStretch()
        top.addLayout(meta_layout, 1)
        main_layout.addLayout(top)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color: #313244;")
        main_layout.addWidget(sep)

        # Options row
        opts_layout = QHBoxLayout()
        opts_layout.setSpacing(16)

        # Download type
        left_group = QGroupBox("Download Type")
        left_v = QVBoxLayout(left_group)
        left_v.setSpacing(8)

        self.radio_va = QRadioButton("Video + Audio  (merged)")
        self.radio_v  = QRadioButton("Video Only")
        self.radio_a  = QRadioButton("Audio Only")
        self.radio_pl = QRadioButton("Playlist / Channel")
        self.radio_va.setChecked(True)

        self._type_group = QButtonGroup(self)
        for rb in (self.radio_va, self.radio_v, self.radio_a, self.radio_pl):
            self._type_group.addButton(rb)
            left_v.addWidget(rb)

        self._type_group.buttonToggled.connect(self._on_type_changed)
        opts_layout.addWidget(left_group, 1)

        # Quality / format
        center_group = QGroupBox("Quality / Format")
        center_form = QFormLayout(center_group)
        center_form.setSpacing(8)
        center_form.setLabelAlignment(Qt.AlignRight)

        self.combo_format = QComboBox()
        self.combo_format.setMinimumWidth(220)
        center_form.addRow("Quality:", self.combo_format)

        self.combo_audio_fmt = QComboBox()
        for fmt in ("mp3", "m4a", "aac", "flac", "wav", "ogg", "opus"):
            self.combo_audio_fmt.addItem(fmt.upper(), fmt)
        self.combo_audio_fmt.setCurrentText("MP3")
        center_form.addRow("Audio Format:", self.combo_audio_fmt)

        self.combo_audio_br = QComboBox()
        for br in ("64", "96", "128", "160", "192", "256", "320"):
            self.combo_audio_br.addItem(f"{br} kbps", br)
        self.combo_audio_br.setCurrentText("192 kbps")
        center_form.addRow("Audio Bitrate:", self.combo_audio_br)

        self.combo_audio_fmt.setVisible(False)
        self.combo_audio_br.setVisible(False)

        opts_layout.addWidget(center_group, 1)

        # Extra options
        right_group = QGroupBox("Options")
        right_v = QVBoxLayout(right_group)
        right_v.setSpacing(6)

        self.chk_subs       = QCheckBox("Download Subtitles")
        self.chk_thumb      = QCheckBox("Save Thumbnail")
        self.chk_meta       = QCheckBox("Embed Metadata")
        self.chk_chapters   = QCheckBox("Embed Chapters")
        self.chk_embed_thumb = QCheckBox("Embed Thumbnail")
        for chk in (self.chk_subs, self.chk_thumb, self.chk_meta,
                    self.chk_chapters, self.chk_embed_thumb):
            right_v.addWidget(chk)

        opts_layout.addWidget(right_group, 1)
        main_layout.addLayout(opts_layout)

        # Output folder row
        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Save to:"))

        self.edit_output = QLineEdit()
        self.edit_output.setPlaceholderText("Select output folder...")
        self.edit_output.setText(self._settings.get("download_folder", ""))
        out_row.addWidget(self.edit_output, 1)

        self.btn_browse = QPushButton("Browse")
        self.btn_browse.setFixedWidth(70)
        self.btn_browse.clicked.connect(self._on_browse)
        out_row.addWidget(self.btn_browse)

        main_layout.addLayout(out_row)

        # Download button
        self.btn_download = QPushButton("⬇  Add to Download Queue")
        self.btn_download.setObjectName("btn_success")
        self.btn_download.setMinimumHeight(44)
        btn_font = QFont()
        btn_font.setPointSize(10)
        btn_font.setBold(True)
        self.btn_download.setFont(btn_font)
        self.btn_download.clicked.connect(self._on_download_clicked)
        main_layout.addWidget(self.btn_download)

    # ── Public API ─────────────────────────────────────────────────────────────

    def display(self, info: VideoInfo) -> None:
        self._video_info = info
        self.lbl_title.setText(info.title)
        self.lbl_uploader.setText(f"👤 {info.uploader}" if info.uploader else "")
        self.lbl_duration.setText(f"⏱ {info.duration_display}" if info.duration else "")
        self.lbl_date.setText(f"📅 {info.upload_date}" if info.upload_date else "")
        self.lbl_extractor.setText(f"🌐 {info.extractor}" if info.extractor else "")
        self.thumbnail.load_url(info.thumbnail)
        self._populate_formats(info)
        self.setVisible(True)

    def clear(self) -> None:
        self._video_info = None
        self.setVisible(False)

    # ── Format population ──────────────────────────────────────────────────────

    def _populate_formats(self, info: VideoInfo) -> None:
        """
        Build the quality combo from the video's ACTUAL available format IDs.

        For Video+Audio mode:
          • "Best Quality" stores BEST_QUALITY_SENTINEL → worker skips -f entirely
            (identical to running `yt-dlp URL` with no flags = always best quality)
          • Resolution presets look up real format IDs from info.formats and build
            "video_id+audio_id" strings (e.g. "137+140") — no generic filter strings
          • Raw format rows list every available stream with its real format_id
        """
        self.combo_format.clear()

        if self.radio_a.isChecked():
            self.combo_format.addItem(
                "Best Audio Quality  (auto)", BEST_QUALITY_SENTINEL
            )
            for f in self._sorted_audio(info):
                label = f"{f.ext.upper()}  {_abr(f)}  [{f.filesize_display}]"
                self.combo_format.addItem(label, f.format_id)

        elif self.radio_v.isChecked():
            self.combo_format.addItem(
                "Best Video Quality  (auto)", BEST_QUALITY_SENTINEL
            )
            for f in self._sorted_video(info):
                self.combo_format.addItem(f.display_name, f.format_id)

        elif self.radio_pl.isChecked():
            # For playlists we don't have per-video format IDs up front,
            # so use yt-dlp's own best-quality default.
            self.combo_format.addItem(
                "Best Quality  (auto)", BEST_QUALITY_SENTINEL
            )
            # Generic height filters still work reasonably for playlists
            for label, filt in [
                ("1080p max", "bestvideo[height<=1080]+bestaudio/best"),
                ("720p max",  "bestvideo[height<=720]+bestaudio/best"),
                ("480p max",  "bestvideo[height<=480]+bestaudio/best"),
                ("360p max",  "bestvideo[height<=360]+bestaudio/best"),
            ]:
                self.combo_format.addItem(label, filt)

        else:
            # ── Video + Audio (most important case) ────────────────────────
            # Row 0: sentinel → no -f flag → yt-dlp picks the absolute best
            self.combo_format.addItem(
                "Best Quality  (auto — recommended)", BEST_QUALITY_SENTINEL
            )

            # Find best audio stream from this video's actual formats
            best_audio_id = self._best_audio_id(info)

            # Resolution presets — built from REAL format IDs
            for height, label in [
                (4320, "8K  (4320p)"),
                (2160, "4K  (2160p)"),
                (1440, "1440p"),
                (1080, "1080p"),
                (720,  "720p"),
                (480,  "480p"),
                (360,  "360p"),
                (240,  "240p"),
                (144,  "144p"),
            ]:
                fmt_id, actual_h = self._video_id_for_height(info, height)
                if fmt_id:
                    suffix = f"  (actual {actual_h}p)" if actual_h != height else ""
                    if best_audio_id:
                        combined = f"{fmt_id}+{best_audio_id}"
                    else:
                        # No separate audio stream — use the video stream alone
                        combined = fmt_id
                    self.combo_format.addItem(f"{label}{suffix}", combined)

            # Separator then every raw stream
            self.combo_format.insertSeparator(self.combo_format.count())

            for f in self._sorted_video(info):
                self.combo_format.addItem(
                    f"[stream] {f.display_name}", f.format_id
                )

    # ── Format helpers ─────────────────────────────────────────────────────────

    @staticmethod
    def _best_audio_id(info: VideoInfo) -> str:
        """Return the format_id of the highest-bitrate audio-only stream."""
        candidates = [f for f in info.formats if f.is_audio_only]
        if not candidates:
            return ""
        candidates.sort(key=lambda f: f.abr or 0, reverse=True)
        return candidates[0].format_id

    @staticmethod
    def _video_id_for_height(
        info: VideoInfo, target_height: int
    ) -> Tuple[str, int]:
        """
        Find the best video-only (or muxed) stream at or below target_height.
        Returns (format_id, actual_height) or ("", 0) if none found.

        Preference order:
          1. Video-only streams (vcodec != none, acodec == none) — these pair
             with a separate audio stream for best quality
          2. Muxed streams (both vcodec and acodec present)
        Both filtered to height <= target_height, sorted by height desc then
        bitrate desc so we get the best quality within the cap.
        """
        video_only = []
        muxed = []

        for f in info.formats:
            h = _parse_height(f.resolution)
            if h <= 0 or h > target_height:
                continue
            if f.is_audio_only:
                continue
            if f.is_video_only:
                video_only.append((h, f.vbr or f.tbr or 0, f))
            elif f.vcodec not in ("", "none"):
                muxed.append((h, f.vbr or f.tbr or 0, f))

        pool = video_only or muxed  # prefer video-only; fall back to muxed
        if not pool:
            return "", 0

        pool.sort(key=lambda x: (x[0], x[1]), reverse=True)
        _, _, best = pool[0]
        return best.format_id, _parse_height(best.resolution)

    @staticmethod
    def _sorted_video(info: VideoInfo) -> List[FormatInfo]:
        """All non-audio streams sorted best-first."""
        streams = [f for f in info.formats if not f.is_audio_only]
        streams.sort(
            key=lambda f: (_parse_height(f.resolution), f.vbr or f.tbr or 0),
            reverse=True,
        )
        return streams

    @staticmethod
    def _sorted_audio(info: VideoInfo) -> List[FormatInfo]:
        """All audio-only streams sorted best-first."""
        streams = [f for f in info.formats if f.is_audio_only]
        streams.sort(key=lambda f: f.abr or 0, reverse=True)
        return streams

    # ── Slots ──────────────────────────────────────────────────────────────────

    def _on_type_changed(self) -> None:
        is_audio = self.radio_a.isChecked()
        self.combo_audio_fmt.setVisible(is_audio)
        self.combo_audio_br.setVisible(is_audio)
        if self._video_info:
            self._populate_formats(self._video_info)

    def _on_browse(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        folder = QFileDialog.getExistingDirectory(
            self, "Select Output Folder", self.edit_output.text() or ""
        )
        if folder:
            self.edit_output.setText(folder)
            self._settings.set("download_folder", folder)

    def _on_download_clicked(self) -> None:
        if not self._video_info:
            return

        raw_fmt = self.combo_format.currentData() or BEST_QUALITY_SENTINEL

        opts = DownloadOptions()
        opts.url             = self._video_info.webpage_url or self._video_info.url
        opts.output_folder   = self.edit_output.text().strip()
        opts.filename_template = self._settings.get(
            "filename_template", "%(title)s.%(ext)s"
        )
        # Pass the raw value — the worker decides what to do with the sentinel
        opts.format_id       = raw_fmt
        opts.ffmpeg_path     = self._settings.get("ffmpeg_path", "")
        opts.proxy           = self._settings.get("proxy", "")
        opts.rate_limit      = self._settings.get("rate_limit", "")
        opts.retry_count     = int(self._settings.get("retry_count", 3))
        opts.cookies_file    = self._settings.get("cookies_file", "")
        opts.browser_cookies = self._settings.get("browser_cookies", "")
        opts.username        = self._settings.get("username", "")
        opts.password        = self._settings.get("password", "")
        opts.custom_args     = self._settings.get("custom_yt_dlp_args", "")
        opts.write_subtitles = self.chk_subs.isChecked()
        opts.write_thumbnail = self.chk_thumb.isChecked()
        opts.embed_metadata  = self.chk_meta.isChecked()
        opts.embed_chapters  = self.chk_chapters.isChecked()
        opts.embed_thumbnail = self.chk_embed_thumb.isChecked()
        opts.audio_format    = self.combo_audio_fmt.currentData() or "mp3"
        opts.audio_bitrate   = self.combo_audio_br.currentData() or "192"

        if self.radio_a.isChecked():
            opts.download_type = "audio"
        elif self.radio_v.isChecked():
            opts.download_type = "video"
        elif self.radio_pl.isChecked():
            opts.download_type = "playlist"
        else:
            opts.download_type = "video+audio"

        self.download_requested.emit(opts)


# ── Module-level helpers ───────────────────────────────────────────────────────

def _parse_height(resolution: str) -> int:
    """
    Extract the pixel height from a resolution string.
    Handles '1920x1080', '1080p', 'audio only', etc.
    Returns 0 if no height can be parsed.
    """
    if not resolution or resolution.lower() in ("audio only", "none", ""):
        return 0
    # '1920x1080' or '1280x720'
    if "x" in resolution:
        try:
            return int(resolution.split("x")[1])
        except (ValueError, IndexError):
            pass
    # '1080p', '720p'
    m = re.search(r"(\d+)p", resolution)
    if m:
        return int(m.group(1))
    # bare number like '1080'
    try:
        return int(resolution)
    except ValueError:
        return 0


def _abr(f: FormatInfo) -> str:
    """Format audio bitrate for display."""
    if f.abr:
        return f"{int(f.abr)}kbps"
    if f.tbr:
        return f"{int(f.tbr)}kbps"
    return ""
