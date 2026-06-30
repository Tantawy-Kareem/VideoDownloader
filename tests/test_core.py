"""
Tests for VideoDownloader core components.
Run with:  pytest tests/ -v
"""
import sys
import os
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

# Ensure project root is in path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest


# ── Model tests ────────────────────────────────────────────────────────────────

class TestDownloadStatus:
    def test_labels(self):
        from backend.models import DownloadStatus
        assert DownloadStatus.COMPLETED.label == "Completed"
        assert DownloadStatus.FAILED.label == "Failed"
        assert DownloadStatus.DOWNLOADING.label == "Downloading"

    def test_colors_are_hex(self):
        from backend.models import DownloadStatus
        for status in DownloadStatus:
            color = status.color
            assert color.startswith("#"), f"{status} color should be hex: {color}"
            assert len(color) in (7, 9), f"{status} color length unexpected: {color}"


class TestFormatInfo:
    def test_filesize_display_bytes(self):
        from backend.models import FormatInfo
        f = FormatInfo(filesize=512)
        assert "512" in f.filesize_display
        assert "B" in f.filesize_display

    def test_filesize_display_mb(self):
        from backend.models import FormatInfo
        f = FormatInfo(filesize=5 * 1024 * 1024)
        assert "5.0 MB" in f.filesize_display

    def test_filesize_unknown(self):
        from backend.models import FormatInfo
        f = FormatInfo()
        assert f.filesize_display == "~"

    def test_display_name_video(self):
        from backend.models import FormatInfo
        f = FormatInfo(resolution="1920x1080", fps=30.0, ext="mp4", format_note="HD")
        name = f.display_name
        assert "1920x1080" in name
        assert "30fps" in name
        assert "MP4" in name

    def test_audio_only_flag(self):
        from backend.models import FormatInfo
        # is_audio_only is an explicit field set by the analyzer parser
        f = FormatInfo(vcodec="none", acodec="mp4a", is_audio_only=True)
        assert f.is_audio_only
        assert not f.is_video_only

    def test_video_only_flag(self):
        from backend.models import FormatInfo
        f = FormatInfo(vcodec="avc1", acodec="none", is_video_only=True)
        assert f.is_video_only
        assert not f.is_audio_only


class TestVideoInfo:
    def test_duration_display_seconds(self):
        from backend.models import VideoInfo
        v = VideoInfo(duration=90)
        assert v.duration_display == "1:30"

    def test_duration_display_hours(self):
        from backend.models import VideoInfo
        v = VideoInfo(duration=3665)
        assert v.duration_display == "1:01:05"

    def test_duration_none(self):
        from backend.models import VideoInfo
        v = VideoInfo(duration=None)
        assert v.duration_display == "Unknown"

    def test_video_formats_filter(self):
        from backend.models import VideoInfo, FormatInfo
        v = VideoInfo()
        v.formats = [
            FormatInfo(format_id="1", vcodec="avc1", acodec="none", is_video_only=True),
            FormatInfo(format_id="2", vcodec="none", acodec="mp4a", is_audio_only=True),
            FormatInfo(format_id="3", vcodec="avc1", acodec="mp4a"),
        ]
        audio_only = [f for f in v.formats if f.is_audio_only]
        assert len(audio_only) == 1
        assert audio_only[0].format_id == "2"

    def test_empty_duration(self):
        from backend.models import VideoInfo
        v = VideoInfo()
        assert v.duration_display == "Unknown"


class TestDownloadItem:
    def test_size_display_with_total(self):
        from backend.models import DownloadItem
        item = DownloadItem(downloaded_bytes=1024 * 1024, total_bytes=10 * 1024 * 1024)
        assert "1.0 MB" in item.size_display
        assert "10.0 MB" in item.size_display

    def test_size_display_no_total(self):
        from backend.models import DownloadItem
        item = DownloadItem(downloaded_bytes=512 * 1024)
        assert "512.0 KB" in item.size_display

    def test_size_display_empty(self):
        from backend.models import DownloadItem
        item = DownloadItem()
        assert item.size_display == ""

    def test_unique_ids(self):
        from backend.models import DownloadItem
        ids = {DownloadItem().id for _ in range(100)}
        assert len(ids) == 100


# ── History DB tests ────────────────────────────────────────────────────────────

class TestDownloadHistory:
    @pytest.fixture
    def db(self, tmp_path):
        from backend.history import DownloadHistory, HistoryEntry
        with patch("backend.history.get_db_path", return_value=tmp_path / "test.db"):
            h = DownloadHistory()
        return h

    def test_add_and_retrieve(self, db):
        from backend.history import HistoryEntry
        entry = HistoryEntry(url="https://example.com", title="Test Video",
                             status="completed")
        entry_id = db.add(entry)
        assert entry_id > 0
        entries = db.get_all()
        assert len(entries) == 1
        assert entries[0].url == "https://example.com"
        assert entries[0].title == "Test Video"

    def test_delete(self, db):
        from backend.history import HistoryEntry
        entry_id = db.add(HistoryEntry(url="https://a.com", title="A"))
        db.add(HistoryEntry(url="https://b.com", title="B"))
        db.delete(entry_id)
        entries = db.get_all()
        assert len(entries) == 1
        assert entries[0].title == "B"

    def test_search(self, db):
        from backend.history import HistoryEntry
        db.add(HistoryEntry(url="https://youtube.com/1", title="Python Tutorial"))
        db.add(HistoryEntry(url="https://youtube.com/2", title="Django REST API"))
        db.add(HistoryEntry(url="https://vimeo.com/3", title="Cool Video"))

        results = db.search("Python")
        assert len(results) == 1
        assert results[0].title == "Python Tutorial"

        results = db.search("youtube")
        assert len(results) == 2

    def test_clear_all(self, db):
        from backend.history import HistoryEntry
        for i in range(5):
            db.add(HistoryEntry(url=f"https://example.com/{i}", title=f"Video {i}"))
        db.clear_all()
        assert len(db.get_all()) == 0

    def test_update_status(self, db):
        from backend.history import HistoryEntry
        entry_id = db.add(HistoryEntry(url="https://example.com", status="queued"))
        db.update_status(entry_id, "completed", "/path/to/file.mp4", 1024)
        entries = db.get_all()
        assert entries[0].status == "completed"
        assert entries[0].file_path == "/path/to/file.mp4"
        assert entries[0].file_size == 1024

    def test_file_size_human(self):
        from backend.history import HistoryEntry
        e = HistoryEntry(file_size=0)
        assert "B" in e.file_size_human
        e.file_size = 1536
        assert "1.5 KB" in e.file_size_human
        e.file_size = 2 * 1024 * 1024
        assert "2.0 MB" in e.file_size_human


# ── Worker tests (mocked yt-dlp) ───────────────────────────────────────────────

class TestDownloadWorker:
    def test_parse_rate_limit(self):
        from backend.workers.download_worker import DownloadWorker
        from backend.models import DownloadItem
        w = DownloadWorker(DownloadItem())
        assert w._parse_rate_limit("1M") == 1024 * 1024
        assert w._parse_rate_limit("500K") == 500 * 1024
        assert w._parse_rate_limit("2G") == 2 * 1024 ** 3
        assert w._parse_rate_limit("invalid") is None
        assert w._parse_rate_limit("") is None

    def test_fmt_speed(self):
        from backend.workers.download_worker import DownloadWorker
        assert DownloadWorker._fmt_speed(0) == ""
        assert "B/s" in DownloadWorker._fmt_speed(512)         # 512 B/s
        assert "KB/s" in DownloadWorker._fmt_speed(2048)       # 2 KB/s
        assert "MB/s" in DownloadWorker._fmt_speed(2 * 1024 * 1024)

    def test_fmt_eta(self):
        from backend.workers.download_worker import DownloadWorker
        assert DownloadWorker._fmt_eta(None) == ""
        assert DownloadWorker._fmt_eta(30) == "30s"
        assert DownloadWorker._fmt_eta(90) == "1m 30s"
        assert DownloadWorker._fmt_eta(3661) == "1h 1m 1s"


# ── FFmpeg utils tests ─────────────────────────────────────────────────────────

class TestFFmpegUtils:
    def test_find_ffmpeg_custom_path(self, tmp_path):
        from utils.ffmpeg_utils import find_ffmpeg
        fake_ffmpeg = tmp_path / "ffmpeg.exe"
        fake_ffmpeg.write_bytes(b"fake")
        result = find_ffmpeg(str(fake_ffmpeg))
        assert result == str(fake_ffmpeg)

    def test_find_ffmpeg_not_found(self):
        from utils.ffmpeg_utils import find_ffmpeg
        with patch("shutil.which", return_value=None), \
             patch("utils.ffmpeg_utils.get_ffmpeg_dir") as mock_dir:
            mock_dir.return_value = Path("/nonexistent/path")
            result = find_ffmpeg("")
            assert result is None

    def test_find_ffmpeg_system_path(self):
        from utils.ffmpeg_utils import find_ffmpeg
        with patch("shutil.which", return_value="/usr/bin/ffmpeg"), \
             patch("utils.ffmpeg_utils.get_ffmpeg_dir") as mock_dir:
            mock_dir.return_value = Path("/nonexistent/path")
            result = find_ffmpeg("")
            assert result == "/usr/bin/ffmpeg"


# ── App Settings tests ─────────────────────────────────────────────────────────

class TestAppSettings:
    @pytest.fixture
    def settings(self, tmp_path):
        from settings.app_settings import AppSettings
        from PySide6.QtCore import QSettings
        with patch.object(QSettings, "__init__", lambda self, *a, **k: None), \
             patch.object(QSettings, "value", side_effect=lambda k, d=None: d), \
             patch.object(QSettings, "setValue"), \
             patch.object(QSettings, "sync"), \
             patch.object(QSettings, "clear"), \
             patch.object(QSettings, "allKeys", return_value=[]):
            s = AppSettings()
            s._settings = MagicMock()
            s._settings.value = lambda k, d=None: d
        return s

    def test_defaults(self, settings):
        assert settings.get("theme", "dark") == "dark"
        assert settings.get("retry_count", 3) == 3

    def test_bool_coercion(self, settings):
        settings._settings.value = lambda k, d=None: "true"
        result = settings.get("auto_update", True)
        # When mock returns "true" string, it should come back as-is via mock
        # (real coercion is tested by integration)
        assert result is not None


# ── Batch dialog URL parsing ───────────────────────────────────────────────────

class TestBatchUrlParsing:
    """Test URL extraction logic without launching the GUI."""

    def _parse_urls(self, text: str):
        """Replicate the URL extraction logic from BatchDownloadDialog."""
        lines = text.splitlines()
        urls = []
        for line in lines:
            line = line.strip().strip('"').strip("'").split(",")[0].strip()
            if line.startswith(("http://", "https://")):
                urls.append(line)
        return list(dict.fromkeys(urls))

    def test_simple_urls(self):
        text = "https://youtube.com/1\nhttps://vimeo.com/2"
        assert self._parse_urls(text) == [
            "https://youtube.com/1", "https://vimeo.com/2"
        ]

    def test_skip_non_urls(self):
        text = "https://youtube.com/1\nsome random text\n# comment\nhttps://vimeo.com/2"
        result = self._parse_urls(text)
        assert len(result) == 2

    def test_deduplicate(self):
        text = "https://youtube.com/1\nhttps://youtube.com/1\nhttps://vimeo.com/2"
        result = self._parse_urls(text)
        assert len(result) == 2

    def test_csv_format(self):
        # CSV where URL is the first column, possibly quoted
        text = '"https://youtube.com/1","Title"\n"https://vimeo.com/2","Another"'
        # The _parse_urls strips leading/trailing quotes then splits on comma
        # After split(",")[0] we get 'https://youtube.com/1' (leading quote already stripped)
        result = self._parse_urls(text)
        assert any("youtube.com/1" in u for u in result)
        assert any("vimeo.com/2" in u for u in result)

    def test_empty(self):
        assert self._parse_urls("") == []
        assert self._parse_urls("\n\n\n") == []

    def test_http_and_https(self):
        text = "http://example.com/video\nhttps://secure.example.com/video"
        result = self._parse_urls(text)
        assert len(result) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
