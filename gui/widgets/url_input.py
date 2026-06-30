"""
URL input bar with paste, validate, and analyze functionality.
"""
import re
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QLineEdit, QPushButton, QLabel, QSizePolicy
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QKeySequence, QShortcut


YOUTUBE_DOMAINS = {"youtube.com", "youtu.be", "www.youtube.com"}
URL_REGEX = re.compile(r"https?://[^\s/$.?#].[^\s]*", re.IGNORECASE)


class UrlInputWidget(QWidget):
    """
    Top-of-screen URL input bar.
    Emits analyze_requested when the user clicks Analyze or presses Enter.
    """
    analyze_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._connect_signals()

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText(
            "Paste video URL here... (YouTube, Vimeo, Twitter, TikTok, and 1000+ more)"
        )
        self.url_edit.setMinimumHeight(42)
        self.url_edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.paste_btn = QPushButton("Paste")
        self.paste_btn.setFixedHeight(42)
        self.paste_btn.setFixedWidth(70)
        self.paste_btn.setToolTip("Paste URL from clipboard (Ctrl+V)")

        self.clear_btn = QPushButton("✕")
        self.clear_btn.setFixedHeight(42)
        self.clear_btn.setFixedWidth(36)
        self.clear_btn.setToolTip("Clear URL")
        self.clear_btn.setVisible(False)

        self.analyze_btn = QPushButton("Analyze")
        self.analyze_btn.setObjectName("btn_primary")
        self.analyze_btn.setFixedHeight(42)
        self.analyze_btn.setFixedWidth(90)
        self.analyze_btn.setToolTip("Fetch video information (Enter)")

        layout.addWidget(self.url_edit)
        layout.addWidget(self.paste_btn)
        layout.addWidget(self.clear_btn)
        layout.addWidget(self.analyze_btn)

    def _connect_signals(self) -> None:
        self.analyze_btn.clicked.connect(self._on_analyze)
        self.paste_btn.clicked.connect(self._on_paste)
        self.clear_btn.clicked.connect(self._on_clear)
        self.url_edit.returnPressed.connect(self._on_analyze)
        self.url_edit.textChanged.connect(self._on_text_changed)

    def _on_text_changed(self, text: str) -> None:
        self.clear_btn.setVisible(bool(text))

    def _on_paste(self) -> None:
        clipboard = self.url_edit.createStandardContextMenu().parent()
        from PySide6.QtGui import QClipboard
        from PySide6.QtWidgets import QApplication
        text = QApplication.clipboard().text().strip()
        if text:
            self.url_edit.setText(text)
            self.url_edit.setFocus()

    def _on_clear(self) -> None:
        self.url_edit.clear()
        self.url_edit.setFocus()

    def _on_analyze(self) -> None:
        url = self.url_edit.text().strip()
        if not url:
            return

        if not URL_REGEX.match(url):
            self._show_error("Please enter a valid URL starting with http:// or https://")
            return

        self._clear_error()
        self.analyze_requested.emit(url)

    def _show_error(self, msg: str) -> None:
        self.url_edit.setStyleSheet("border-color: #F38BA8;")
        self.url_edit.setToolTip(msg)

    def _clear_error(self) -> None:
        self.url_edit.setStyleSheet("")
        self.url_edit.setToolTip("")

    def set_url(self, url: str) -> None:
        self.url_edit.setText(url)

    def get_url(self) -> str:
        return self.url_edit.text().strip()

    def set_analyzing(self, analyzing: bool) -> None:
        self.analyze_btn.setEnabled(not analyzing)
        self.analyze_btn.setText("Analyzing..." if analyzing else "Analyze")
        self.url_edit.setEnabled(not analyzing)
