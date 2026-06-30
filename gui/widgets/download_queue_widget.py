"""
Download queue widget: table view of all downloads with progress, controls.
"""
import os
from typing import Dict, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QProgressBar, QLabel, QHeaderView, QMenu, QAbstractItemView,
    QSizePolicy, QToolBar
)
from PySide6.QtCore import Signal, Qt, QSize
from PySide6.QtGui import QAction, QColor

from backend.models import DownloadItem, DownloadStatus


# Column indices
COL_TITLE = 0
COL_STATUS = 1
COL_PROGRESS = 2
COL_SPEED = 3
COL_ETA = 4
COL_SIZE = 5
COL_ACTIONS = 6

COLUMNS = ["Title", "Status", "Progress", "Speed", "ETA", "Size", "Actions"]


class ProgressBarItem(QWidget):
    """Custom widget combining progress bar + percentage label."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(6)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)

        self.label = QLabel("0%")
        self.label.setFixedWidth(36)
        self.label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.label.setStyleSheet("font-size: 8pt; color: #BAC2DE;")

        layout.addWidget(self.bar, 1)
        layout.addWidget(self.label)

    def set_value(self, pct: float) -> None:
        self.bar.setValue(int(pct))
        self.label.setText(f"{pct:.0f}%")


class ActionWidget(QWidget):
    """Per-row action buttons: pause/resume, cancel, retry, open folder."""
    pause_clicked = Signal()
    resume_clicked = Signal()
    cancel_clicked = Signal()
    retry_clicked = Signal()
    open_folder_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 1, 2, 1)
        layout.setSpacing(3)

        self.btn_pause = QPushButton("⏸")
        self.btn_resume = QPushButton("▶")
        self.btn_cancel = QPushButton("✕")
        self.btn_retry = QPushButton("↺")
        self.btn_folder = QPushButton("📂")

        for btn in (self.btn_pause, self.btn_resume, self.btn_cancel,
                    self.btn_retry, self.btn_folder):
            btn.setFixedSize(28, 26)
            btn.setToolTip(btn.text())
            layout.addWidget(btn)

        self.btn_pause.clicked.connect(self.pause_clicked)
        self.btn_resume.clicked.connect(self.resume_clicked)
        self.btn_cancel.clicked.connect(self.cancel_clicked)
        self.btn_retry.clicked.connect(self.retry_clicked)
        self.btn_folder.clicked.connect(self.open_folder_clicked)

        self.set_status(DownloadStatus.QUEUED)

    def set_status(self, status: DownloadStatus) -> None:
        active = status == DownloadStatus.DOWNLOADING
        paused = status == DownloadStatus.PAUSED
        done = status in (DownloadStatus.COMPLETED, DownloadStatus.FAILED,
                          DownloadStatus.CANCELLED)

        self.btn_pause.setVisible(active)
        self.btn_resume.setVisible(paused or status == DownloadStatus.QUEUED)
        self.btn_cancel.setVisible(not done)
        self.btn_retry.setVisible(status in (DownloadStatus.FAILED, DownloadStatus.CANCELLED))
        self.btn_folder.setVisible(status == DownloadStatus.COMPLETED)


class DownloadQueueWidget(QWidget):
    """
    Full download queue table with toolbar and per-row controls.
    """
    pause_requested = Signal(str)
    resume_requested = Signal(str)
    cancel_requested = Signal(str)
    retry_requested = Signal(str)
    remove_requested = Signal(str)
    move_up_requested = Signal(str)
    move_down_requested = Signal(str)
    pause_all_requested = Signal()
    resume_all_requested = Signal()
    cancel_all_requested = Signal()
    open_folder_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: Dict[str, int] = {}  # item_id → row index
        self._items: Dict[str, DownloadItem] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # ── Toolbar ────────────────────────────────────────────────────────
        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)

        lbl = QLabel("Download Queue")
        lbl.setStyleSheet("font-weight: 700; font-size: 11pt;")
        toolbar.addWidget(lbl)

        self.lbl_count = QLabel("0 items")
        self.lbl_count.setObjectName("label_subtitle")
        toolbar.addWidget(self.lbl_count)

        toolbar.addStretch()

        self.btn_pause_all = QPushButton("⏸ Pause All")
        self.btn_resume_all = QPushButton("▶ Resume All")
        self.btn_cancel_all = QPushButton("✕ Cancel All")
        self.btn_cancel_all.setObjectName("btn_danger")

        self.btn_pause_all.clicked.connect(self.pause_all_requested)
        self.btn_resume_all.clicked.connect(self.resume_all_requested)
        self.btn_cancel_all.clicked.connect(self.cancel_all_requested)

        for btn in (self.btn_pause_all, self.btn_resume_all, self.btn_cancel_all):
            toolbar.addWidget(btn)

        layout.addLayout(toolbar)

        # ── Table ──────────────────────────────────────────────────────────
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)

        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(COL_TITLE, QHeaderView.Stretch)
        hh.setSectionResizeMode(COL_STATUS, QHeaderView.Fixed)
        hh.setSectionResizeMode(COL_PROGRESS, QHeaderView.Fixed)
        hh.setSectionResizeMode(COL_SPEED, QHeaderView.Fixed)
        hh.setSectionResizeMode(COL_ETA, QHeaderView.Fixed)
        hh.setSectionResizeMode(COL_SIZE, QHeaderView.Fixed)
        hh.setSectionResizeMode(COL_ACTIONS, QHeaderView.Fixed)

        self.table.setColumnWidth(COL_STATUS, 100)
        self.table.setColumnWidth(COL_PROGRESS, 160)
        self.table.setColumnWidth(COL_SPEED, 90)
        self.table.setColumnWidth(COL_ETA, 80)
        self.table.setColumnWidth(COL_SIZE, 120)
        self.table.setColumnWidth(COL_ACTIONS, 158)

        self.table.setRowHeight(0, 40)
        self.table.verticalHeader().setDefaultSectionSize(40)

        layout.addWidget(self.table, 1)

    # ── Public API ─────────────────────────────────────────────────────────────

    def add_item(self, item: DownloadItem) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setRowHeight(row, 40)
        self._rows[item.id] = row
        self._items[item.id] = item
        self._populate_row(row, item)
        self._update_count()

    def update_item(self, item: DownloadItem) -> None:
        row = self._rows.get(item.id)
        if row is None:
            return
        self._items[item.id] = item
        self._update_row(row, item)

    def remove_item(self, item_id: str) -> None:
        row = self._rows.pop(item_id, None)
        if row is not None:
            self.table.removeRow(row)
            self._items.pop(item_id, None)
            # Shift row indices
            self._rows = {k: (v if v < row else v - 1) for k, v in self._rows.items()}
        self._update_count()

    def clear(self) -> None:
        self.table.setRowCount(0)
        self._rows.clear()
        self._items.clear()
        self._update_count()

    # ── Private ────────────────────────────────────────────────────────────────

    def _populate_row(self, row: int, item: DownloadItem) -> None:
        # Title
        title_item = QTableWidgetItem(item.title or item.url)
        title_item.setData(Qt.UserRole, item.id)
        title_item.setToolTip(item.url)
        self.table.setItem(row, COL_TITLE, title_item)

        # Status
        status_item = QTableWidgetItem(item.status.label)
        status_item.setForeground(QColor(item.status.color))
        self.table.setItem(row, COL_STATUS, status_item)

        # Progress bar
        pb = ProgressBarItem()
        self.table.setCellWidget(row, COL_PROGRESS, pb)

        # Speed, ETA, Size
        self.table.setItem(row, COL_SPEED, QTableWidgetItem(""))
        self.table.setItem(row, COL_ETA, QTableWidgetItem(""))
        self.table.setItem(row, COL_SIZE, QTableWidgetItem(""))

        # Action buttons
        actions = ActionWidget()
        actions.pause_clicked.connect(lambda: self.pause_requested.emit(item.id))
        actions.resume_clicked.connect(lambda: self.resume_requested.emit(item.id))
        actions.cancel_clicked.connect(lambda: self.cancel_requested.emit(item.id))
        actions.retry_clicked.connect(lambda: self.retry_requested.emit(item.id))
        actions.open_folder_clicked.connect(lambda: self.open_folder_requested.emit(item.id))
        self.table.setCellWidget(row, COL_ACTIONS, actions)

    def _update_row(self, row: int, item: DownloadItem) -> None:
        # Status
        status_cell = self.table.item(row, COL_STATUS)
        if status_cell:
            status_cell.setText(item.status.label)
            status_cell.setForeground(QColor(item.status.color))

        # Progress
        pb = self.table.cellWidget(row, COL_PROGRESS)
        if isinstance(pb, ProgressBarItem):
            pb.set_value(item.progress)
            # Colour the bar for completed/failed
            if item.status == DownloadStatus.COMPLETED:
                pb.bar.setStyleSheet("QProgressBar::chunk { background: #A6E3A1; }")
            elif item.status == DownloadStatus.FAILED:
                pb.bar.setStyleSheet("QProgressBar::chunk { background: #F38BA8; }")

        # Speed / ETA / Size
        speed_cell = self.table.item(row, COL_SPEED)
        if speed_cell:
            speed_cell.setText(item.speed)
        eta_cell = self.table.item(row, COL_ETA)
        if eta_cell:
            eta_cell.setText(item.eta)
        size_cell = self.table.item(row, COL_SIZE)
        if size_cell:
            size_cell.setText(item.size_display)

        # Action buttons
        actions = self.table.cellWidget(row, COL_ACTIONS)
        if isinstance(actions, ActionWidget):
            actions.set_status(item.status)

        # Error tooltip
        title_cell = self.table.item(row, COL_TITLE)
        if title_cell and item.error_message:
            title_cell.setToolTip(f"Error: {item.error_message}")
            title_cell.setForeground(QColor("#F38BA8"))

    def _update_count(self) -> None:
        n = self.table.rowCount()
        self.lbl_count.setText(f"{n} item{'s' if n != 1 else ''}")

    def _get_item_id_at_row(self, row: int) -> Optional[str]:
        cell = self.table.item(row, COL_TITLE)
        return cell.data(Qt.UserRole) if cell else None

    def _show_context_menu(self, pos) -> None:
        row = self.table.rowAt(pos.y())
        if row < 0:
            return
        item_id = self._get_item_id_at_row(row)
        if not item_id:
            return
        item = self._items.get(item_id)
        if not item:
            return

        menu = QMenu(self)
        menu.addAction("Move Up", lambda: self.move_up_requested.emit(item_id))
        menu.addAction("Move Down", lambda: self.move_down_requested.emit(item_id))
        menu.addSeparator()

        if item.status == DownloadStatus.DOWNLOADING:
            menu.addAction("Pause", lambda: self.pause_requested.emit(item_id))
        elif item.status == DownloadStatus.PAUSED:
            menu.addAction("Resume", lambda: self.resume_requested.emit(item_id))

        if item.status not in (DownloadStatus.COMPLETED, DownloadStatus.CANCELLED):
            menu.addAction("Cancel", lambda: self.cancel_requested.emit(item_id))

        if item.status in (DownloadStatus.FAILED, DownloadStatus.CANCELLED):
            menu.addAction("Retry", lambda: self.retry_requested.emit(item_id))

        menu.addSeparator()
        menu.addAction("Remove from Queue", lambda: self.remove_requested.emit(item_id))

        if item.status == DownloadStatus.COMPLETED and item.file_path:
            menu.addSeparator()
            menu.addAction("Open Containing Folder",
                           lambda: self.open_folder_requested.emit(item_id))

        menu.exec(self.table.viewport().mapToGlobal(pos))
