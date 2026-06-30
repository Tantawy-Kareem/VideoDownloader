"""
GitHub release update checker worker thread.
"""
import json
import urllib.request
from PySide6.QtCore import QThread, Signal

GITHUB_RELEASES_URL = (
    "https://api.github.com/repos/your-username/VideoDownloader/releases/latest"
)
CURRENT_VERSION = "1.0.0"


class UpdateCheckerWorker(QThread):
    """Checks GitHub for a newer release in the background."""
    update_available = Signal(str, str)   # version, release_url
    no_update = Signal()
    check_failed = Signal(str)

    def run(self) -> None:
        try:
            req = urllib.request.Request(
                GITHUB_RELEASES_URL,
                headers={"Accept": "application/vnd.github.v3+json",
                         "User-Agent": "VideoDownloader/1.0"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())

            latest = data.get("tag_name", "").lstrip("v")
            url = data.get("html_url", "")

            if self._is_newer(latest, CURRENT_VERSION):
                self.update_available.emit(latest, url)
            else:
                self.no_update.emit()

        except Exception as e:
            self.check_failed.emit(str(e))

    @staticmethod
    def _is_newer(latest: str, current: str) -> bool:
        try:
            def parse(v):
                return tuple(int(x) for x in v.split("."))
            return parse(latest) > parse(current)
        except Exception:
            return False
