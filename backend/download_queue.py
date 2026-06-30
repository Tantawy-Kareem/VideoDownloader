"""
Download queue manager: controls concurrency, ordering, and worker lifecycle.
"""
from typing import Dict, List, Optional
from PySide6.QtCore import QObject, Signal

from backend.models import DownloadItem, DownloadStatus, DownloadOptions
from backend.workers.download_worker import DownloadWorker
from backend.history import DownloadHistory, HistoryEntry
from utils.logger import get_logger
from datetime import datetime

logger = get_logger("VideoDownloader.queue")


class DownloadQueue(QObject):
    """
    Manages a queue of DownloadItems and their worker threads.
    Respects a max_concurrent_downloads limit.
    """
    item_added = Signal(object)             # DownloadItem
    item_updated = Signal(object)           # DownloadItem (updated state)
    item_removed = Signal(str)              # item id
    queue_changed = Signal()

    def __init__(self, max_concurrent: int = 3, history: Optional[DownloadHistory] = None):
        super().__init__()
        self._items: List[DownloadItem] = []
        self._workers: Dict[str, DownloadWorker] = {}
        self._max_concurrent = max_concurrent
        self._history = history or DownloadHistory()
        self._paused_all = False

    # ── Public API ─────────────────────────────────────────────────────────────

    def set_max_concurrent(self, n: int) -> None:
        self._max_concurrent = n

    def add(self, item: DownloadItem) -> None:
        """Add a new item to the queue and start downloading if slots are free."""
        # Create history entry
        entry = HistoryEntry(
            url=item.url,
            title=item.title,
            status="queued",
            download_date=datetime.now().isoformat(),
            thumbnail_url=item.thumbnail_url,
        )
        item.history_id = self._history.add(entry)

        self._items.append(item)
        self.item_added.emit(item)
        self.queue_changed.emit()
        self._schedule()

    def remove(self, item_id: str) -> None:
        """Cancel and remove an item from the queue."""
        self._cancel_worker(item_id)
        self._items = [i for i in self._items if i.id != item_id]
        self.item_removed.emit(item_id)
        self.queue_changed.emit()

    def pause(self, item_id: str) -> None:
        worker = self._workers.get(item_id)
        if worker and worker.isRunning():
            worker.pause()

    def resume(self, item_id: str) -> None:
        worker = self._workers.get(item_id)
        if worker:
            worker.resume()
        else:
            item = self._find(item_id)
            if item and item.status in (DownloadStatus.PAUSED, DownloadStatus.QUEUED):
                self._schedule()

    def cancel(self, item_id: str) -> None:
        self._cancel_worker(item_id)
        item = self._find(item_id)
        if item:
            item.status = DownloadStatus.CANCELLED
            self.item_updated.emit(item)

    def move_up(self, item_id: str) -> None:
        idx = self._index(item_id)
        if idx > 0:
            self._items[idx], self._items[idx - 1] = self._items[idx - 1], self._items[idx]
            self.queue_changed.emit()

    def move_down(self, item_id: str) -> None:
        idx = self._index(item_id)
        if idx < len(self._items) - 1:
            self._items[idx], self._items[idx + 1] = self._items[idx + 1], self._items[idx]
            self.queue_changed.emit()

    def pause_all(self) -> None:
        self._paused_all = True
        for item_id, worker in list(self._workers.items()):
            if worker.isRunning():
                worker.pause()

    def resume_all(self) -> None:
        self._paused_all = False
        for item_id, worker in list(self._workers.items()):
            if worker.isRunning():
                worker.resume()
        self._schedule()

    def cancel_all(self) -> None:
        for item_id in list(self._workers.keys()):
            self._cancel_worker(item_id)
        for item in self._items:
            if item.status not in (DownloadStatus.COMPLETED, DownloadStatus.FAILED):
                item.status = DownloadStatus.CANCELLED
                self.item_updated.emit(item)

    def retry(self, item_id: str) -> None:
        item = self._find(item_id)
        if item and item.status in (DownloadStatus.FAILED, DownloadStatus.CANCELLED):
            item.status = DownloadStatus.QUEUED
            item.progress = 0.0
            item.error_message = ""
            self.item_updated.emit(item)
            self._schedule()

    @property
    def items(self) -> List[DownloadItem]:
        return list(self._items)

    @property
    def active_count(self) -> int:
        return sum(1 for w in self._workers.values() if w.isRunning())

    # ── Internal ───────────────────────────────────────────────────────────────

    def _schedule(self) -> None:
        """Start queued downloads up to the concurrency limit."""
        if self._paused_all:
            return
        for item in self._items:
            if self.active_count >= self._max_concurrent:
                break
            if item.status == DownloadStatus.QUEUED and item.id not in self._workers:
                self._start_worker(item)

    def _start_worker(self, item: DownloadItem) -> None:
        worker = DownloadWorker(item)
        worker.progress_updated.connect(self._on_progress)
        worker.status_changed.connect(self._on_status_changed)
        worker.completed.connect(self._on_completed)
        worker.failed.connect(self._on_failed)
        worker.log_message.connect(self._on_log)
        self._workers[item.id] = worker
        worker.start()
        logger.info(f"Started download: {item.title} [{item.id}]")

    def _cancel_worker(self, item_id: str) -> None:
        worker = self._workers.pop(item_id, None)
        if worker:
            worker.cancel()
            worker.wait(2000)

    def _find(self, item_id: str) -> Optional[DownloadItem]:
        return next((i for i in self._items if i.id == item_id), None)

    def _index(self, item_id: str) -> int:
        return next((i for i, item in enumerate(self._items) if item.id == item_id), -1)

    # ── Slots ──────────────────────────────────────────────────────────────────

    def _on_progress(self, item_id: str, pct: float, speed: str, eta: str,
                     downloaded: int, total: int) -> None:
        item = self._find(item_id)
        if item:
            item.progress = pct
            item.speed = speed
            item.eta = eta
            item.downloaded_bytes = downloaded
            item.total_bytes = total
            self.item_updated.emit(item)

    def _on_status_changed(self, item_id: str, status: DownloadStatus) -> None:
        item = self._find(item_id)
        if item:
            item.status = status
            self.item_updated.emit(item)

    def _on_completed(self, item_id: str, file_path: str) -> None:
        item = self._find(item_id)
        if item:
            item.status = DownloadStatus.COMPLETED
            item.progress = 100.0
            item.file_path = file_path
            self._history.update_status(
                item.history_id, "completed", file_path,
                item.downloaded_bytes or item.total_bytes
            )
            self.item_updated.emit(item)
            logger.info(f"Completed: {item.title} → {file_path}")
        self._workers.pop(item_id, None)
        self._schedule()

    def _on_failed(self, item_id: str, error: str) -> None:
        item = self._find(item_id)
        if item:
            item.status = DownloadStatus.FAILED
            item.error_message = error
            self._history.update_status(item.history_id, "failed")
            self.item_updated.emit(item)
            logger.error(f"Failed: {item.title}: {error}")
        self._workers.pop(item_id, None)
        self._schedule()

    def _on_log(self, item_id: str, message: str) -> None:
        logger.debug(f"[{item_id}] {message}")
