"""
Application settings manager using QSettings for persistence.
"""
from PySide6.QtCore import QSettings
from typing import Any


class AppSettings:
    """Manages persistent application settings."""

    DEFAULTS = {
        "theme": "dark",
        "download_folder": "",
        "max_concurrent_downloads": 3,
        "proxy": "",
        "rate_limit": "",
        "retry_count": 3,
        "filename_template": "%(title)s.%(ext)s",
        "auto_update": True,
        "language": "en",
        "ffmpeg_path": "",
        "cookies_file": "",
        "browser_cookies": "",
        "username": "",
        "password": "",
        "custom_yt_dlp_args": "",
        "create_playlist_folder": True,
        "create_channel_folder": False,
        "embed_thumbnail": False,
        "embed_metadata": False,
        "embed_chapters": False,
        "write_subtitles": False,
        "subtitle_langs": "en",
        "audio_format": "mp3",
        "audio_bitrate": "192",
        "prefer_format": "bestvideo+bestaudio",
        "window_geometry": None,
        "window_state": None,
    }

    def __init__(self):
        self._settings = QSettings("VideoDownloader", "VideoDownloader")

    def get(self, key: str, default: Any = None) -> Any:
        """Get a setting value."""
        if default is None:
            default = self.DEFAULTS.get(key)
        value = self._settings.value(key, default)
        # QSettings stores booleans as strings sometimes
        if isinstance(default, bool) and isinstance(value, str):
            return value.lower() == "true"
        if isinstance(default, int) and isinstance(value, str):
            try:
                return int(value)
            except ValueError:
                return default
        return value

    def set(self, key: str, value: Any) -> None:
        """Set a setting value."""
        self._settings.setValue(key, value)
        self._settings.sync()

    def reset(self, key: str) -> None:
        """Reset a setting to its default value."""
        if key in self.DEFAULTS:
            self._settings.setValue(key, self.DEFAULTS[key])
            self._settings.sync()

    def reset_all(self) -> None:
        """Reset all settings to defaults."""
        self._settings.clear()
        self._settings.sync()

    def get_all(self) -> dict:
        """Get all settings as a dictionary."""
        result = {}
        for key, default in self.DEFAULTS.items():
            result[key] = self.get(key, default)
        return result
