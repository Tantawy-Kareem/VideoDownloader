"""
VideoDownloader - Professional Video Downloader Application
Main entry point
"""
import sys
import os
from pathlib import Path

# Ensure the app directory is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QSettings
from PySide6.QtGui import QIcon, QFont

from gui.main_window import MainWindow
from settings.app_settings import AppSettings
from utils.logger import setup_logger


def main():
    # Enable high-DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("VideoDownloader")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("VideoDownloader")

    icon_path = Path(__file__).resolve().parent / "icons" / "app.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    app.setOrganizationDomain("videodownloader.app")

    # Setup logger
    logger = setup_logger()
    logger.info("Application starting...")

    # Load settings
    settings = AppSettings()

    # Apply theme
    theme = settings.get("theme", "dark")
    from gui.styles.theme_manager import ThemeManager
    ThemeManager.apply_theme(app, theme)

    # Set font
    font = QFont("Segoe UI", 9)
    app.setFont(font)

    # Create and show main window
    window = MainWindow(settings)
    window.show()

    logger.info("Application started successfully")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
