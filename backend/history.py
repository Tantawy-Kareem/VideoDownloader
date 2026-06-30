"""
SQLite-based download history management.
"""
import sqlite3
import os
from pathlib import Path
from datetime import datetime
from typing import List, Optional
from dataclasses import dataclass, field

from utils.logger import get_logger

logger = get_logger("VideoDownloader.history")


@dataclass
class HistoryEntry:
    id: int = 0
    url: str = ""
    title: str = ""
    file_path: str = ""
    file_size: int = 0
    status: str = "completed"
    download_date: str = ""
    thumbnail_url: str = ""
    duration: str = ""
    resolution: str = ""

    @property
    def file_size_human(self) -> str:
        """Human-readable file size."""
        size = self.file_size
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"


def get_db_path() -> Path:
    base = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    db_dir = base / "data"
    db_dir.mkdir(parents=True, exist_ok=True)
    return db_dir / "history.db"


class DownloadHistory:
    """Manages the download history database."""

    def __init__(self):
        self._db_path = get_db_path()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL,
                    title TEXT DEFAULT '',
                    file_path TEXT DEFAULT '',
                    file_size INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'completed',
                    download_date TEXT DEFAULT '',
                    thumbnail_url TEXT DEFAULT '',
                    duration TEXT DEFAULT '',
                    resolution TEXT DEFAULT ''
                )
            """)
            conn.commit()

    def add(self, entry: HistoryEntry) -> int:
        """Add a new history entry, return its ID."""
        with self._connect() as conn:
            cursor = conn.execute(
                """INSERT INTO history
                   (url, title, file_path, file_size, status, download_date,
                    thumbnail_url, duration, resolution)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    entry.url, entry.title, entry.file_path, entry.file_size,
                    entry.status, entry.download_date or datetime.now().isoformat(),
                    entry.thumbnail_url, entry.duration, entry.resolution,
                ),
            )
            conn.commit()
            return cursor.lastrowid

    def update_status(self, entry_id: int, status: str, file_path: str = "", file_size: int = 0) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE history SET status=?, file_path=?, file_size=? WHERE id=?",
                (status, file_path, file_size, entry_id),
            )
            conn.commit()

    def delete(self, entry_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM history WHERE id=?", (entry_id,))
            conn.commit()

    def clear_all(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM history")
            conn.commit()

    def search(self, query: str = "") -> List[HistoryEntry]:
        with self._connect() as conn:
            if query:
                rows = conn.execute(
                    "SELECT * FROM history WHERE title LIKE ? OR url LIKE ? ORDER BY id DESC",
                    (f"%{query}%", f"%{query}%"),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM history ORDER BY id DESC").fetchall()

        return [self._row_to_entry(r) for r in rows]

    def get_all(self) -> List[HistoryEntry]:
        return self.search()

    @staticmethod
    def _row_to_entry(row: sqlite3.Row) -> HistoryEntry:
        return HistoryEntry(
            id=row["id"],
            url=row["url"],
            title=row["title"],
            file_path=row["file_path"],
            file_size=row["file_size"],
            status=row["status"],
            download_date=row["download_date"],
            thumbnail_url=row["thumbnail_url"],
            duration=row["duration"],
            resolution=row["resolution"],
        )
