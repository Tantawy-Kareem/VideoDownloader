"""
Download history tab: searchable table of completed downloads.
"""
import os
import subprocess
import platform
from typing import List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLineEdit, QLabel, QHeaderView, QAbstractItemView,
    QMenu, QMessageBox
)
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor

from backend.history import DownloadHistory, HistoryEntry


COL_DATE = 0
COL_TITLE = 1
COL_SIZE = 2
COL_STATUS = 3
COL_PATH = 4
COLUMNS = ["Date", "Title", "Size", "Status", "File Path"]

STATUS_COLORS = {
    "completed": "#A6E3A1",
    "failed": "#F38BA8",
    "queued": "#888888",
    "cancelled": "#888888",
}


class HistoryWidget(QWidget):
    """Displays and manages download history."""

    def __init__(self, history: DownloadHistory, parent=None):
        super().__init__(parent)
        self._history = history
        self._search_timer = QTimer()
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self._do_search)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # ── Toolbar ────────────────────────────────────────────────────────
        toolbar = QHBoxLayout()

        lbl = QLabel("Download History")
        lbl.setStyleSheet("font-weight: 700; font-size: 11pt;")
        toolbar.addWidget(lbl)

        self.lbl_count = QLabel()
        self.lbl_count.setObjectName("label_subtitle")
        toolbar.addWidget(self.lbl_count)

        toolbar.addStretch()

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search history...")
        self.search_edit.setFixedWidth(220)
        self.search_edit.textChanged.connect(self._on_search_changed)
        toolbar.addWidget(self.search_edit)

        self.btn_refresh = QPushButton("↻ Refresh")
        self.btn_refresh.clicked.connect(self.refresh)
        toolbar.addWidget(self.btn_refresh)

        self.btn_clear = QPushButton("🗑 Clear All")
        self.btn_clear.setObjectName("btn_danger")
        self.btn_clear.clicked.connect(self._on_clear_all)
        toolbar.addWidget(self.btn_clear)

        layout.addLayout(toolbar)

        # ── Table ──────────────────────────────────────────────────────────
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setDefaultSectionSize(36)

        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(COL_TITLE, QHeaderView.Stretch)
        hh.setSectionResizeMode(COL_PATH, QHeaderView.Stretch)
        for col, w in [(COL_DATE, 140), (COL_SIZE, 90), (COL_STATUS, 90)]:
            hh.setSectionResizeMode(col, QHeaderView.Fixed)
            self.table.setColumnWidth(col, w)

        layout.addWidget(self.table, 1)

    def refresh(self) -> None:
        self._load_history(self._history.get_all())

    def _load_history(self, entries: List[HistoryEntry]) -> None:
        self.table.setRowCount(0)
        for entry in entries:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, COL_DATE, QTableWidgetItem(
                entry.download_date[:16].replace("T", " ") if entry.download_date else ""
            ))
            title_item = QTableWidgetItem(entry.title or entry.url)
            title_item.setData(Qt.UserRole, entry.id)
            title_item.setToolTip(entry.url)
            self.table.setItem(row, COL_TITLE, title_item)
            self.table.setItem(row, COL_SIZE, QTableWidgetItem(entry.file_size_human))

            status_item = QTableWidgetItem(entry.status.capitalize())
            color = STATUS_COLORS.get(entry.status, "#888888")
            status_item.setForeground(QColor(color))
            self.table.setItem(row, COL_STATUS, status_item)

            self.table.setItem(row, COL_PATH, QTableWidgetItem(entry.file_path))

        n = self.table.rowCount()
        self.lbl_count.setText(f"{n} record{'s' if n != 1 else ''}")

    def _on_search_changed(self, text: str) -> None:
        self._search_timer.start(300)

    def _do_search(self) -> None:
        query = self.search_edit.text().strip()
        entries = self._history.search(query)
        self._load_history(entries)

    def _on_clear_all(self) -> None:
        reply = QMessageBox.question(
            self, "Clear History",
            "Clear all download history?\nThis cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self._history.clear_all()
            self.refresh()

    def _show_context_menu(self, pos) -> None:
        row = self.table.rowAt(pos.y())
        if row < 0:
            return

        title_cell = self.table.item(row, COL_TITLE)
        entry_id = title_cell.data(Qt.UserRole) if title_cell else None
        file_path = self.table.item(row, COL_PATH)
        fp = file_path.text() if file_path else ""

        menu = QMenu(self)

        if fp and os.path.exists(fp):
            menu.addAction("Open File", lambda: self._open_file(fp))
            menu.addAction("Open Containing Folder", lambda: self._open_folder(fp))
            menu.addSeparator()

        if entry_id:
            menu.addAction("Delete Record", lambda: self._delete_entry(entry_id))

        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _open_file(self, path: str) -> None:
        if platform.system() == "Windows":
            os.startfile(path)
        elif platform.system() == "Darwin":
            subprocess.run(["open", path])
        else:
            subprocess.run(["xdg-open", path])

    def _open_folder(self, path: str) -> None:
        folder = os.path.dirname(path)
        if platform.system() == "Windows":
            subprocess.run(["explorer", "/select,", os.path.normpath(path)])
        elif platform.system() == "Darwin":
            subprocess.run(["open", "-R", path])
        else:
            subprocess.run(["xdg-open", folder])

    def _delete_entry(self, entry_id: int) -> None:
        self._history.delete(entry_id)
        self.refresh()
