"""
Main application window — assembles all panels, toolbar, menus, and status bar.
"""
import os
import subprocess
import platform
from pathlib import Path

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QStatusBar, QToolBar, QMessageBox, QTabWidget, QFrame,
    QSplitter, QApplication, QDialog
)
from PySide6.QtCore import Qt, QTimer, QSize, Signal
from PySide6.QtGui import QAction, QIcon, QKeySequence, QFont

from settings.app_settings import AppSettings
from backend.models import DownloadItem, DownloadOptions, DownloadStatus
from backend.download_queue import DownloadQueue
from backend.history import DownloadHistory
from backend.workers.analyzer_worker import AnalyzerWorker
from backend.workers.update_checker import UpdateCheckerWorker
from utils.ffmpeg_utils import find_ffmpeg, verify_ffmpeg_for_merge
from utils.logger import get_logger

from gui.widgets.url_input import UrlInputWidget
from gui.widgets.video_info_panel import VideoInfoPanel
from gui.widgets.download_queue_widget import DownloadQueueWidget
from gui.widgets.history_widget import HistoryWidget
from gui.dialogs.settings_dialog import SettingsDialog
from gui.dialogs.batch_dialog import BatchDownloadDialog
from gui.styles.theme_manager import ThemeManager

logger = get_logger("VideoDownloader.main_window")


class MainWindow(QMainWindow):
    """The application's primary window."""

    def __init__(self, settings: AppSettings):
        super().__init__()
        self._settings = settings
        self._history = DownloadHistory()
        self._queue = DownloadQueue(
            max_concurrent=int(settings.get("max_concurrent_downloads", 3)),
            history=self._history,
        )
        self._analyzer: AnalyzerWorker | None = None
        self._update_checker: UpdateCheckerWorker | None = None

        icon_path = Path(__file__).resolve().parents[1] / "icons" / "app.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.setWindowTitle("VideoDownloader  v1.0.0")
        self.setMinimumSize(960, 660)
        self._restore_geometry()

        self._build_menu()
        self._build_toolbar()
        self._build_central()
        self._build_status_bar()
        self._connect_queue_signals()

        # Check for FFmpeg on startup
        QTimer.singleShot(500, self._check_ffmpeg)

        # Check for updates
        if settings.get("auto_update", True):
            QTimer.singleShot(3000, self._check_for_updates)

    # ── Build UI ───────────────────────────────────────────────────────────────

    def _build_menu(self) -> None:
        mb = self.menuBar()

        # File
        file_menu = mb.addMenu("&File")
        act_batch = QAction("Batch Download...", self)
        act_batch.setShortcut(QKeySequence("Ctrl+B"))
        act_batch.triggered.connect(self._on_batch_download)
        file_menu.addAction(act_batch)

        file_menu.addSeparator()
        act_quit = QAction("&Quit", self)
        act_quit.setShortcut(QKeySequence("Ctrl+Q"))
        act_quit.triggered.connect(self.close)
        file_menu.addAction(act_quit)

        # Queue
        queue_menu = mb.addMenu("&Queue")
        queue_menu.addAction("Pause All",  self._queue.pause_all)
        queue_menu.addAction("Resume All", self._queue.resume_all)
        queue_menu.addAction("Cancel All", self._queue.cancel_all)
        queue_menu.addSeparator()
        queue_menu.addAction("Clear Completed", self._clear_completed)

        # Tools
        tools_menu = mb.addMenu("&Tools")
        tools_menu.addAction("Settings...", self._open_settings, QKeySequence("Ctrl+,"))
        tools_menu.addSeparator()
        tools_menu.addAction("Open Download Folder", self._open_download_folder)
        tools_menu.addAction("Open Logs Folder", self._open_logs_folder)

        # Help
        help_menu = mb.addMenu("&Help")
        help_menu.addAction("Check for Updates", self._check_for_updates)
        help_menu.addSeparator()
        help_menu.addAction("About", self._show_about)

    def _build_toolbar(self) -> None:
        tb = QToolBar("Main Toolbar", self)
        tb.setMovable(False)
        tb.setIconSize(QSize(18, 18))
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.addToolBar(Qt.TopToolBarArea, tb)

        self.act_batch = QAction("⚡ Batch", self)
        self.act_batch.setToolTip("Batch download from a URL list (Ctrl+B)")
        self.act_batch.triggered.connect(self._on_batch_download)
        tb.addAction(self.act_batch)

        tb.addSeparator()

        self.act_pause_all = QAction("⏸ Pause All", self)
        self.act_pause_all.triggered.connect(self._queue.pause_all)
        tb.addAction(self.act_pause_all)

        self.act_resume_all = QAction("▶ Resume All", self)
        self.act_resume_all.triggered.connect(self._queue.resume_all)
        tb.addAction(self.act_resume_all)

        tb.addSeparator()

        self.act_settings = QAction("⚙ Settings", self)
        self.act_settings.triggered.connect(self._open_settings)
        tb.addAction(self.act_settings)

    def _build_central(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 6, 10, 6)
        root.setSpacing(8)

        # ── URL input row ──────────────────────────────────────────────────
        self.url_input = UrlInputWidget()
        self.url_input.analyze_requested.connect(self._on_analyze)
        root.addWidget(self.url_input)

        # ── Status label ───────────────────────────────────────────────────
        self.lbl_analyze_status = QLabel()
        self.lbl_analyze_status.setObjectName("label_subtitle")
        self.lbl_analyze_status.setVisible(False)
        root.addWidget(self.lbl_analyze_status)

        # ── Separator ──────────────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color: #313244;")
        root.addWidget(sep)

        # ── Video info panel ───────────────────────────────────────────────
        self.info_panel = VideoInfoPanel(self._settings)
        self.info_panel.download_requested.connect(self._on_download_requested)
        root.addWidget(self.info_panel)

        # ── Tab widget: Queue / History ────────────────────────────────────
        self.tab_widget = QTabWidget()
        root.addWidget(self.tab_widget, 1)

        # Queue tab
        self.queue_widget = DownloadQueueWidget()
        self._wire_queue_widget()
        self.tab_widget.addTab(self.queue_widget, "📋  Download Queue")

        # History tab
        self.history_widget = HistoryWidget(self._history)
        self.tab_widget.addTab(self.history_widget, "🕐  History")

    def _build_status_bar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)

        self.lbl_status = QLabel("Ready")
        sb.addWidget(self.lbl_status, 1)

        self.lbl_active = QLabel("")
        sb.addPermanentWidget(self.lbl_active)

        self.lbl_ffmpeg = QLabel()
        sb.addPermanentWidget(self.lbl_ffmpeg)

    # ── Queue widget wiring ────────────────────────────────────────────────────

    def _wire_queue_widget(self) -> None:
        qw = self.queue_widget
        qw.pause_requested.connect(self._queue.pause)
        qw.resume_requested.connect(self._queue.resume)
        qw.cancel_requested.connect(self._queue.cancel)
        qw.retry_requested.connect(self._queue.retry)
        qw.remove_requested.connect(self._on_remove_item)
        qw.move_up_requested.connect(self._queue.move_up)
        qw.move_down_requested.connect(self._queue.move_down)
        qw.pause_all_requested.connect(self._queue.pause_all)
        qw.resume_all_requested.connect(self._queue.resume_all)
        qw.cancel_all_requested.connect(self._queue.cancel_all)
        qw.open_folder_requested.connect(self._on_open_folder)

    def _connect_queue_signals(self) -> None:
        self._queue.item_added.connect(self.queue_widget.add_item)
        self._queue.item_updated.connect(self._on_item_updated)
        self._queue.item_removed.connect(self.queue_widget.remove_item)
        self._queue.queue_changed.connect(self._update_status_bar)

    # ── Slots ──────────────────────────────────────────────────────────────────

    def _on_analyze(self, url: str) -> None:
        # Cancel previous analysis
        if self._analyzer and self._analyzer.isRunning():
            self._analyzer.cancel()
            self._analyzer.wait(1000)

        self.url_input.set_analyzing(True)
        self.info_panel.clear()
        self._show_analyze_status("⏳  Fetching video information...", error=False)

        self._analyzer = AnalyzerWorker(
            url=url,
            cookies_file=self._settings.get("cookies_file", ""),
            browser_cookies=self._settings.get("browser_cookies", ""),
            proxy=self._settings.get("proxy", ""),
            username=self._settings.get("username", ""),
            password=self._settings.get("password", ""),
        )
        self._analyzer.info_ready.connect(self._on_info_ready)
        self._analyzer.error.connect(self._on_analyze_error)
        self._analyzer.progress.connect(lambda msg: self._show_analyze_status(f"⏳  {msg}", False))
        self._analyzer.start()

    def _on_info_ready(self, info) -> None:
        self.url_input.set_analyzing(False)
        self._show_analyze_status("")
        self.info_panel.display(info)
        logger.info(f"Video info loaded: {info.title}")

    def _on_analyze_error(self, msg: str) -> None:
        self.url_input.set_analyzing(False)
        self._show_analyze_status(f"❌  {msg}", error=True)
        logger.error(f"Analysis error: {msg}")

    def _on_download_requested(self, opts: DownloadOptions) -> None:
        if not opts.output_folder:
            QMessageBox.warning(self, "No Output Folder",
                                "Please select an output folder before downloading.")
            return

        item = DownloadItem(
            url=opts.url,
            title=self.info_panel._video_info.title if self.info_panel._video_info else opts.url,
            thumbnail_url=self.info_panel._video_info.thumbnail if self.info_panel._video_info else "",
            options=opts,
        )
        self._queue.add(item)
        self.tab_widget.setCurrentIndex(0)  # Switch to queue tab
        self._show_status(f"Added to queue: {item.title}")

    def _on_item_updated(self, item: DownloadItem) -> None:
        self.queue_widget.update_item(item)
        self._update_status_bar()

        if item.status == DownloadStatus.COMPLETED:
            self._show_status(f"✅  Completed: {item.title}")
            self.history_widget.refresh()
        elif item.status == DownloadStatus.FAILED:
            self._show_status(f"❌  Failed: {item.title} — {item.error_message}")

    def _on_remove_item(self, item_id: str) -> None:
        self._queue.remove(item_id)

    def _on_open_folder(self, item_id: str) -> None:
        item = next((i for i in self._queue.items if i.id == item_id), None)
        if not item or not item.file_path:
            return
        fp = item.file_path
        folder = os.path.dirname(fp)
        if platform.system() == "Windows":
            subprocess.run(["explorer", "/select,", os.path.normpath(fp)])
        elif platform.system() == "Darwin":
            subprocess.run(["open", "-R", fp])
        else:
            subprocess.run(["xdg-open", folder])

    def _on_batch_download(self) -> None:
        dlg = BatchDownloadDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        urls = dlg.get_urls()
        if not urls:
            return

        out_folder = self._settings.get("download_folder", "")
        if not out_folder:
            QMessageBox.warning(self, "No Output Folder",
                                "Please set a default download folder in Settings first.")
            return

        added = 0
        for url in urls:
            opts = DownloadOptions(
                url=url,
                output_folder=out_folder,
                filename_template=self._settings.get("filename_template", "%(title)s.%(ext)s"),
                ffmpeg_path=self._settings.get("ffmpeg_path", ""),
                cookies_file=self._settings.get("cookies_file", ""),
                browser_cookies=self._settings.get("browser_cookies", ""),
                proxy=self._settings.get("proxy", ""),
                rate_limit=self._settings.get("rate_limit", ""),
                retry_count=int(self._settings.get("retry_count", 3)),
                custom_args=self._settings.get("custom_yt_dlp_args", ""),
            )
            item = DownloadItem(url=url, title=url, options=opts)
            self._queue.add(item)
            added += 1

        self.tab_widget.setCurrentIndex(0)
        self._show_status(f"Added {added} URLs to the download queue.")

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self._settings, self)
        dlg.theme_changed.connect(self._on_theme_changed)
        dlg.settings_saved.connect(self._on_settings_saved)
        dlg.exec()

    def _on_theme_changed(self, theme: str) -> None:
        ThemeManager.apply_theme(QApplication.instance(), theme)

    def _on_settings_saved(self) -> None:
        self._queue.set_max_concurrent(
            int(self._settings.get("max_concurrent_downloads", 3))
        )

    def _clear_completed(self) -> None:
        for item in list(self._queue.items):
            if item.status == DownloadStatus.COMPLETED:
                self._queue.remove(item.id)

    def _check_ffmpeg(self) -> None:
        path = find_ffmpeg(self._settings.get("ffmpeg_path", ""))

        if not path:
            self.lbl_ffmpeg.setText("  FFmpeg: ❌")
            self.lbl_ffmpeg.setToolTip(
                "FFmpeg not found anywhere. Video+audio merging will not work and\n"
                "downloads will silently fall back to low quality.\n"
                "Go to Settings → FFmpeg to install it."
            )
            self.lbl_ffmpeg.setStyleSheet("color: #F38BA8;")
            return

        # A file existing isn't the same as yt-dlp being able to use it.
        # This is the exact check that prevents the "quality looks fine in
        # Settings but downloads are still low quality" failure mode.
        from pathlib import Path
        ok, detail = verify_ffmpeg_for_merge(str(Path(path).parent))

        if ok:
            self.lbl_ffmpeg.setText("  FFmpeg: ✅")
            self.lbl_ffmpeg.setToolTip(f"FFmpeg found and verified usable: {path}")
        else:
            self.lbl_ffmpeg.setText("  FFmpeg: ⚠️")
            self.lbl_ffmpeg.setToolTip(
                f"FFmpeg file exists at {path} but yt-dlp cannot use it:\n{detail}\n\n"
                "This will silently cause low-quality downloads.\n"
                "Go to Settings → FFmpeg → Download FFmpeg Automatically."
            )
            self.lbl_ffmpeg.setStyleSheet("color: #FFA500;")

    def _check_for_updates(self) -> None:
        if self._update_checker and self._update_checker.isRunning():
            return
        self._update_checker = UpdateCheckerWorker()
        self._update_checker.update_available.connect(self._on_update_available)
        self._update_checker.start()

    def _on_update_available(self, version: str, url: str) -> None:
        reply = QMessageBox.information(
            self, "Update Available",
            f"A new version {version} is available.\n\nOpen the release page?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            import webbrowser
            webbrowser.open(url)

    def _open_download_folder(self) -> None:
        folder = self._settings.get("download_folder", str(Path.home() / "Downloads"))
        if platform.system() == "Windows":
            os.startfile(folder)
        elif platform.system() == "Darwin":
            subprocess.run(["open", folder])
        else:
            subprocess.run(["xdg-open", folder])

    def _open_logs_folder(self) -> None:
        log_dir = Path(__file__).parent.parent / "logs"
        log_dir.mkdir(exist_ok=True)
        if platform.system() == "Windows":
            os.startfile(str(log_dir))
        elif platform.system() == "Darwin":
            subprocess.run(["open", str(log_dir)])
        else:
            subprocess.run(["xdg-open", str(log_dir)])

    def _show_about(self) -> None:
        QMessageBox.about(
            self, "About VideoDownloader",
            "<h2>VideoDownloader v1.0.0</h2>"
            "<p>A professional video downloader powered by <b>yt-dlp</b>.</p>"
            "<p>Supports 1000+ websites including YouTube, Vimeo, TikTok,<br>"
            "Twitter, Instagram, Facebook, Twitch, and many more.</p>"
            "<p><b>Built with:</b> Python · PySide6 · yt-dlp · FFmpeg</p>"
        )

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _show_status(self, msg: str) -> None:
        self.lbl_status.setText(msg)

    def _show_analyze_status(self, msg: str, error: bool = False) -> None:
        self.lbl_analyze_status.setText(msg)
        self.lbl_analyze_status.setVisible(bool(msg))
        if error:
            self.lbl_analyze_status.setObjectName("label_error")
        else:
            self.lbl_analyze_status.setObjectName("label_subtitle")
        # Re-apply style
        style = self.lbl_analyze_status.styleSheet()
        self.lbl_analyze_status.setStyleSheet(style)

    def _update_status_bar(self) -> None:
        active = self._queue.active_count
        total = len(self._queue.items)
        if active:
            self.lbl_active.setText(f"  Active: {active}/{total} downloads  ")
        else:
            self.lbl_active.setText("")

    # ── Window lifecycle ───────────────────────────────────────────────────────

    def _restore_geometry(self) -> None:
        geom = self._settings.get("window_geometry")
        if geom:
            self.restoreGeometry(geom)
        else:
            self.resize(1100, 720)
            self._center_window()

    def _center_window(self) -> None:
        screen = QApplication.primaryScreen().availableGeometry()
        x = (screen.width() - self.width()) // 2
        y = (screen.height() - self.height()) // 2
        self.move(x, y)

    def closeEvent(self, event) -> None:
        self._settings.set("window_geometry", self.saveGeometry())

        active = self._queue.active_count
        if active > 0:
            reply = QMessageBox.question(
                self, "Downloads in Progress",
                f"{active} download(s) are still in progress.\nQuit anyway?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply == QMessageBox.No:
                event.ignore()
                return

        self._queue.cancel_all()
        if self._analyzer and self._analyzer.isRunning():
            self._analyzer.cancel()
            self._analyzer.wait(2000)

        event.accept()
