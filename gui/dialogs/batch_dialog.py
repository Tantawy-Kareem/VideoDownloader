"""
Batch download dialog: import URLs from text/CSV files or paste a list.
"""
import os
from typing import List

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPlainTextEdit,
    QPushButton, QLabel, QFileDialog, QDialogButtonBox, QMessageBox
)
from PySide6.QtCore import Qt


class BatchDownloadDialog(QDialog):
    """
    Lets the user paste or import a list of URLs for batch downloading.
    Returns the list of valid URLs via .get_urls().
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Batch Download — Import URLs")
        self.setMinimumSize(560, 400)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        layout.addWidget(QLabel("Paste URLs (one per line) or import a .txt / .csv file:"))

        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText(
            "https://www.youtube.com/watch?v=...\nhttps://vimeo.com/...\n..."
        )
        layout.addWidget(self.text_edit, 1)

        # Buttons row
        btn_row = QHBoxLayout()

        import_btn = QPushButton("📁 Import from File")
        import_btn.clicked.connect(self._import_file)
        btn_row.addWidget(import_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.text_edit.clear)
        btn_row.addWidget(clear_btn)

        btn_row.addStretch()

        self.lbl_count = QLabel("0 URLs")
        self.lbl_count.setObjectName("label_subtitle")
        btn_row.addWidget(self.lbl_count)

        layout.addLayout(btn_row)

        self.text_edit.textChanged.connect(self._update_count)

        # Dialog buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Download All")
        buttons.button(QDialogButtonBox.Ok).setObjectName("btn_primary")
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _import_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import URL List", "",
            "Text Files (*.txt *.csv);;All Files (*)"
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            existing = self.text_edit.toPlainText().strip()
            if existing:
                content = existing + "\n" + content
            self.text_edit.setPlainText(content)
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Could not read file:\n{e}")

    def _update_count(self) -> None:
        n = len(self.get_urls())
        self.lbl_count.setText(f"{n} URL{'s' if n != 1 else ''}")

    def _on_accept(self) -> None:
        urls = self.get_urls()
        if not urls:
            QMessageBox.warning(self, "No URLs", "Please enter at least one valid URL.")
            return
        self.accept()

    def get_urls(self) -> List[str]:
        """Return list of non-empty, HTTP(S) lines from the text area."""
        lines = self.text_edit.toPlainText().splitlines()
        urls = []
        for line in lines:
            line = line.strip()
            # Strip outer quotes first, then take first CSV column, strip again
            line = line.strip('"').strip("'")
            line = line.split(",")[0].strip().strip('"').strip("'")
            if line.startswith(("http://", "https://")):
                urls.append(line)
        return list(dict.fromkeys(urls))  # deduplicate preserving order
