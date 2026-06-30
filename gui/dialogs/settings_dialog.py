"""
Settings dialog with tabs for all application preferences.
"""
import os
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QFormLayout, QLineEdit, QPushButton, QComboBox, QSpinBox,
    QCheckBox, QLabel, QFileDialog, QDialogButtonBox, QGroupBox,
    QPlainTextEdit, QMessageBox
)
from PySide6.QtCore import Qt, Signal

from settings.app_settings import AppSettings
from gui.styles.theme_manager import ThemeManager
from utils.ffmpeg_utils import (
    find_ffmpeg, download_ffmpeg, get_ffmpeg_version, verify_ffmpeg_for_merge
)


class SettingsDialog(QDialog):
    """Full settings dialog organized in tabs."""

    theme_changed = Signal(str)
    settings_saved = Signal()

    def __init__(self, settings: AppSettings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self.setWindowTitle("Settings")
        self.setMinimumSize(620, 500)
        self._build_ui()
        self._load_values()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        self.tabs.addTab(self._build_general_tab(), "General")
        self.tabs.addTab(self._build_download_tab(), "Download")
        self.tabs.addTab(self._build_ffmpeg_tab(), "FFmpeg")
        self.tabs.addTab(self._build_auth_tab(), "Authentication")
        self.tabs.addTab(self._build_network_tab(), "Network")
        self.tabs.addTab(self._build_advanced_tab(), "Advanced")

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setObjectName("btn_primary")
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ── Tab builders ───────────────────────────────────────────────────────────

    def _build_general_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(12)

        self.combo_theme = QComboBox()
        for t in ThemeManager.get_themes():
            self.combo_theme.addItem(t.capitalize(), t)
        form.addRow("Theme:", self.combo_theme)

        self.combo_lang = QComboBox()
        self.combo_lang.addItems(["English"])
        form.addRow("Language:", self.combo_lang)

        self.chk_auto_update = QCheckBox("Automatically check for updates on startup")
        form.addRow("Updates:", self.chk_auto_update)

        form.addRow(QLabel(""))  # spacer

        reset_btn = QPushButton("Reset All Settings to Defaults")
        reset_btn.setObjectName("btn_danger")
        reset_btn.clicked.connect(self._on_reset_all)
        form.addRow("", reset_btn)

        return w

    def _build_download_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(12)

        self.edit_folder = QLineEdit()
        browse = QPushButton("Browse")
        browse.setFixedWidth(70)
        browse.clicked.connect(lambda: self._browse_folder(self.edit_folder))
        row = QHBoxLayout()
        row.addWidget(self.edit_folder)
        row.addWidget(browse)
        form.addRow("Default Folder:", row)

        self.spin_concurrent = QSpinBox()
        self.spin_concurrent.setRange(1, 10)
        form.addRow("Max Simultaneous:", self.spin_concurrent)

        self.edit_template = QLineEdit()
        self.edit_template.setPlaceholderText("%(title)s.%(ext)s")
        form.addRow("Filename Template:", self.edit_template)

        self.spin_retry = QSpinBox()
        self.spin_retry.setRange(0, 20)
        form.addRow("Retry Count:", self.spin_retry)

        self.chk_playlist_folder = QCheckBox("Create subfolder for playlists")
        form.addRow("Playlists:", self.chk_playlist_folder)

        self.chk_channel_folder = QCheckBox("Create subfolder per channel")
        form.addRow("Channels:", self.chk_channel_folder)

        lbl = QLabel(
            "Template variables: %(title)s  %(uploader)s  %(upload_date)s\n"
            "%(playlist)s  %(resolution)s  %(ext)s  %(id)s"
        )
        lbl.setObjectName("label_subtitle")
        lbl.setWordWrap(True)
        form.addRow("", lbl)

        return w

    def _build_ffmpeg_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(12)

        form = QFormLayout()
        self.edit_ffmpeg = QLineEdit()
        self.edit_ffmpeg.setPlaceholderText("Auto-detected or leave blank")
        browse = QPushButton("Browse")
        browse.setFixedWidth(70)
        browse.clicked.connect(lambda: self._browse_file(self.edit_ffmpeg, "FFmpeg Binary"))
        row = QHBoxLayout()
        row.addWidget(self.edit_ffmpeg)
        row.addWidget(browse)
        form.addRow("FFmpeg Path:", row)
        layout.addLayout(form)

        self.lbl_ffmpeg_status = QLabel()
        self.lbl_ffmpeg_status.setWordWrap(True)
        layout.addWidget(self.lbl_ffmpeg_status)

        detect_btn = QPushButton("Auto-Detect FFmpeg")
        detect_btn.clicked.connect(self._on_detect_ffmpeg)
        layout.addWidget(detect_btn)

        self.btn_dl_ffmpeg = QPushButton("⬇  Download FFmpeg Automatically")
        self.btn_dl_ffmpeg.setObjectName("btn_primary")
        self.btn_dl_ffmpeg.clicked.connect(self._on_download_ffmpeg)
        layout.addWidget(self.btn_dl_ffmpeg)

        self.lbl_dl_progress = QLabel()
        layout.addWidget(self.lbl_dl_progress)

        layout.addStretch()
        self._on_detect_ffmpeg()
        return w

    def _build_auth_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(12)

        self.edit_cookies = QLineEdit()
        browse = QPushButton("Browse")
        browse.setFixedWidth(70)
        browse.clicked.connect(lambda: self._browse_file(self.edit_cookies, "Cookies File", "Text Files (*.txt);;All Files (*)"))
        row = QHBoxLayout()
        row.addWidget(self.edit_cookies)
        row.addWidget(browse)
        form.addRow("Cookies File:", row)

        self.combo_browser = QComboBox()
        self.combo_browser.addItem("None", "")
        for browser in ("chrome", "firefox", "edge", "safari", "brave", "opera"):
            self.combo_browser.addItem(browser.capitalize(), browser)
        form.addRow("Browser Cookies:", self.combo_browser)

        self.edit_username = QLineEdit()
        self.edit_username.setPlaceholderText("Username (optional)")
        form.addRow("Username:", self.edit_username)

        self.edit_password = QLineEdit()
        self.edit_password.setPlaceholderText("Password (optional)")
        self.edit_password.setEchoMode(QLineEdit.Password)
        form.addRow("Password:", self.edit_password)

        lbl = QLabel("Credentials are stored in local settings and never transmitted except to the target website.")
        lbl.setObjectName("label_subtitle")
        lbl.setWordWrap(True)
        form.addRow("", lbl)

        return w

    def _build_network_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(12)

        self.edit_proxy = QLineEdit()
        self.edit_proxy.setPlaceholderText("socks5://127.0.0.1:1080 or http://proxy:port")
        form.addRow("Proxy:", self.edit_proxy)

        self.edit_rate = QLineEdit()
        self.edit_rate.setPlaceholderText("e.g. 1M, 500K  (leave blank for unlimited)")
        form.addRow("Rate Limit:", self.edit_rate)

        return w

    def _build_advanced_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(10)

        layout.addWidget(QLabel("Custom yt-dlp Arguments (appended to every download):"))

        self.edit_custom = QPlainTextEdit()
        self.edit_custom.setPlaceholderText("--no-check-certificate --geo-bypass ...")
        self.edit_custom.setMaximumHeight(120)
        layout.addWidget(self.edit_custom)

        lbl = QLabel(
            "⚠  Custom arguments are passed directly to yt-dlp and may override other settings.\n"
            "Use only if you know what you're doing."
        )
        lbl.setWordWrap(True)
        lbl.setObjectName("label_subtitle")
        layout.addWidget(lbl)

        layout.addStretch()
        return w

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _browse_folder(self, edit: QLineEdit) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Folder", edit.text())
        if folder:
            edit.setText(folder)

    def _browse_file(self, edit: QLineEdit, caption: str, filter_str: str = "All Files (*)") -> None:
        path, _ = QFileDialog.getOpenFileName(self, caption, edit.text(), filter_str)
        if path:
            edit.setText(path)

    def _on_detect_ffmpeg(self) -> None:
        custom = self.edit_ffmpeg.text().strip() if hasattr(self, "edit_ffmpeg") else ""
        path = find_ffmpeg(custom)

        if not path:
            self.lbl_ffmpeg_status.setText(
                "❌  FFmpeg not found anywhere (custom path, bundled folder, or system PATH).\n"
                "Click 'Download FFmpeg' below to install it automatically."
            )
            self.lbl_ffmpeg_status.setObjectName("label_error")
            return

        # A file existing is not enough — verify yt-dlp itself can actually
        # use it to merge streams. This is the check that prevents silent
        # quality downgrades: a file can "exist" yet still be unusable
        # (missing ffprobe alongside it, wrong architecture, broken build).
        ffmpeg_dir = str(Path(path).parent)
        ok, detail = verify_ffmpeg_for_merge(ffmpeg_dir)
        ver = get_ffmpeg_version(path) or ""

        if ok:
            self.lbl_ffmpeg_status.setText(
                f"✅  Found and verified usable: {path}\n{ver}\n"
                f"yt-dlp confirms it can merge best-quality video+audio streams."
            )
            self.lbl_ffmpeg_status.setObjectName("label_success")
        else:
            self.lbl_ffmpeg_status.setText(
                f"⚠️  Found a file at {path}, but yt-dlp cannot actually use it:\n"
                f"{detail}\n\n"
                f"This is why downloads silently fall back to low quality —"
                f" make sure both ffmpeg.exe AND ffprobe.exe are present, then"
                f" click 'Download FFmpeg' below for a known-working build."
            )
            self.lbl_ffmpeg_status.setObjectName("label_error")

    def _on_download_ffmpeg(self) -> None:
        self.btn_dl_ffmpeg.setEnabled(False)
        self.lbl_dl_progress.setText("Downloading FFmpeg... 0%")

        def progress(pct):
            self.lbl_dl_progress.setText(f"Downloading FFmpeg... {pct}%")

        import threading

        def run():
            ok = download_ffmpeg(progress)
            if ok:
                self.lbl_dl_progress.setText("✅  FFmpeg downloaded successfully!")
                self._on_detect_ffmpeg()
            else:
                self.lbl_dl_progress.setText("❌  Download failed. Please install FFmpeg manually.")
            self.btn_dl_ffmpeg.setEnabled(True)

        threading.Thread(target=run, daemon=True).start()

    def _on_reset_all(self) -> None:
        reply = QMessageBox.question(
            self, "Reset Settings",
            "Reset ALL settings to defaults? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self._settings.reset_all()
            self._load_values()

    # ── Load / Save ────────────────────────────────────────────────────────────

    def _load_values(self) -> None:
        s = self._settings

        # General
        theme = s.get("theme", "dark")
        for i in range(self.combo_theme.count()):
            if self.combo_theme.itemData(i) == theme:
                self.combo_theme.setCurrentIndex(i)
                break
        self.chk_auto_update.setChecked(bool(s.get("auto_update", True)))

        # Download
        self.edit_folder.setText(s.get("download_folder", ""))
        self.spin_concurrent.setValue(int(s.get("max_concurrent_downloads", 3)))
        self.edit_template.setText(s.get("filename_template", "%(title)s.%(ext)s"))
        self.spin_retry.setValue(int(s.get("retry_count", 3)))
        self.chk_playlist_folder.setChecked(bool(s.get("create_playlist_folder", True)))
        self.chk_channel_folder.setChecked(bool(s.get("create_channel_folder", False)))

        # FFmpeg
        self.edit_ffmpeg.setText(s.get("ffmpeg_path", ""))

        # Auth
        self.edit_cookies.setText(s.get("cookies_file", ""))
        browser = s.get("browser_cookies", "")
        for i in range(self.combo_browser.count()):
            if self.combo_browser.itemData(i) == browser:
                self.combo_browser.setCurrentIndex(i)
                break
        self.edit_username.setText(s.get("username", ""))
        self.edit_password.setText(s.get("password", ""))

        # Network
        self.edit_proxy.setText(s.get("proxy", ""))
        self.edit_rate.setText(s.get("rate_limit", ""))

        # Advanced
        self.edit_custom.setPlainText(s.get("custom_yt_dlp_args", ""))

    def _on_save(self) -> None:
        s = self._settings
        old_theme = s.get("theme", "dark")

        s.set("theme", self.combo_theme.currentData())
        s.set("auto_update", self.chk_auto_update.isChecked())
        s.set("download_folder", self.edit_folder.text().strip())
        s.set("max_concurrent_downloads", self.spin_concurrent.value())
        s.set("filename_template", self.edit_template.text().strip() or "%(title)s.%(ext)s")
        s.set("retry_count", self.spin_retry.value())
        s.set("create_playlist_folder", self.chk_playlist_folder.isChecked())
        s.set("create_channel_folder", self.chk_channel_folder.isChecked())
        s.set("ffmpeg_path", self.edit_ffmpeg.text().strip())
        s.set("cookies_file", self.edit_cookies.text().strip())
        s.set("browser_cookies", self.combo_browser.currentData())
        s.set("username", self.edit_username.text().strip())
        s.set("password", self.edit_password.text())
        s.set("proxy", self.edit_proxy.text().strip())
        s.set("rate_limit", self.edit_rate.text().strip())
        s.set("custom_yt_dlp_args", self.edit_custom.toPlainText().strip())

        new_theme = s.get("theme", "dark")
        if new_theme != old_theme:
            self.theme_changed.emit(new_theme)

        self.settings_saved.emit()
        self.accept()
