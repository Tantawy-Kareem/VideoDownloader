"""
Theme management: dark, light, and system themes using QSS stylesheets.
"""
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPalette, QColor
from PySide6.QtCore import Qt


DARK_QSS = """
/* ── Global ─────────────────────────────────────────── */
QWidget {
    background-color: #1E1E2E;
    color: #CDD6F4;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9pt;
}

/* ── Main Window ────────────────────────────────────── */
QMainWindow {
    background-color: #181825;
}

/* ── Menu Bar ───────────────────────────────────────── */
QMenuBar {
    background-color: #181825;
    border-bottom: 1px solid #313244;
    padding: 2px 4px;
}
QMenuBar::item:selected { background-color: #313244; border-radius: 4px; }
QMenu {
    background-color: #1E1E2E;
    border: 1px solid #45475A;
    border-radius: 6px;
    padding: 4px;
}
QMenu::item { padding: 6px 20px; border-radius: 4px; }
QMenu::item:selected { background-color: #313244; }

/* ── Tool Bar ───────────────────────────────────────── */
QToolBar {
    background-color: #181825;
    border-bottom: 1px solid #313244;
    spacing: 4px;
    padding: 4px;
}
QToolButton {
    background-color: transparent;
    border: none;
    border-radius: 6px;
    padding: 6px 10px;
    color: #CDD6F4;
}
QToolButton:hover { background-color: #313244; }
QToolButton:pressed { background-color: #45475A; }

/* ── Tab Widget ─────────────────────────────────────── */
QTabWidget::pane {
    border: 1px solid #313244;
    border-radius: 8px;
    background-color: #1E1E2E;
}
QTabBar::tab {
    background-color: #181825;
    color: #888;
    padding: 8px 20px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
}
QTabBar::tab:selected { background-color: #1E1E2E; color: #CDD6F4; border-bottom: 2px solid #89B4FA; }
QTabBar::tab:hover { background-color: #313244; color: #CDD6F4; }

/* ── Buttons ────────────────────────────────────────── */
QPushButton {
    background-color: #313244;
    color: #CDD6F4;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    min-width: 80px;
    font-weight: 500;
}
QPushButton:hover { background-color: #45475A; }
QPushButton:pressed { background-color: #585B70; }
QPushButton:disabled { background-color: #1E1E2E; color: #585B70; }

QPushButton#btn_primary {
    background-color: #89B4FA;
    color: #1E1E2E;
    font-weight: 600;
}
QPushButton#btn_primary:hover { background-color: #74C7EC; }
QPushButton#btn_primary:pressed { background-color: #89DCEB; }

QPushButton#btn_danger {
    background-color: #F38BA8;
    color: #1E1E2E;
}
QPushButton#btn_danger:hover { background-color: #EBA0AC; }

QPushButton#btn_success {
    background-color: #A6E3A1;
    color: #1E1E2E;
}
QPushButton#btn_success:hover { background-color: #94E2D5; }

/* ── Line Edits ─────────────────────────────────────── */
QLineEdit {
    background-color: #313244;
    color: #CDD6F4;
    border: 1px solid #45475A;
    border-radius: 6px;
    padding: 8px 12px;
    selection-background-color: #89B4FA;
}
QLineEdit:focus { border-color: #89B4FA; }
QLineEdit:disabled { background-color: #1E1E2E; color: #585B70; }

/* ── Combo Box ──────────────────────────────────────── */
QComboBox {
    background-color: #313244;
    color: #CDD6F4;
    border: 1px solid #45475A;
    border-radius: 6px;
    padding: 6px 12px;
    min-width: 120px;
}
QComboBox:focus { border-color: #89B4FA; }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView {
    background-color: #1E1E2E;
    border: 1px solid #45475A;
    border-radius: 6px;
    selection-background-color: #313244;
    color: #CDD6F4;
}

/* ── Spin Box ───────────────────────────────────────── */
QSpinBox {
    background-color: #313244;
    color: #CDD6F4;
    border: 1px solid #45475A;
    border-radius: 6px;
    padding: 6px 10px;
}
QSpinBox:focus { border-color: #89B4FA; }
QSpinBox::up-button, QSpinBox::down-button {
    background-color: #45475A;
    border-radius: 3px;
    width: 18px;
}

/* ── Progress Bar ───────────────────────────────────── */
QProgressBar {
    background-color: #313244;
    border: none;
    border-radius: 4px;
    height: 6px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #89B4FA, stop:1 #74C7EC);
    border-radius: 4px;
}

/* ── Scroll Bar ─────────────────────────────────────── */
QScrollBar:vertical {
    background-color: #1E1E2E;
    width: 8px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background-color: #45475A;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover { background-color: #585B70; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal {
    background-color: #1E1E2E;
    height: 8px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal {
    background-color: #45475A;
    border-radius: 4px;
    min-width: 20px;
}

/* ── Table / List ───────────────────────────────────── */
QTableWidget, QListWidget {
    background-color: #1E1E2E;
    border: 1px solid #313244;
    border-radius: 8px;
    gridline-color: #313244;
    alternate-background-color: #181825;
}
QHeaderView::section {
    background-color: #313244;
    color: #BAC2DE;
    padding: 8px;
    border: none;
    font-weight: 600;
}
QTableWidget::item, QListWidget::item { padding: 6px; border-radius: 4px; }
QTableWidget::item:selected, QListWidget::item:selected {
    background-color: #313244;
    color: #CDD6F4;
}

/* ── Group Box ──────────────────────────────────────── */
QGroupBox {
    border: 1px solid #313244;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 8px;
    font-weight: 600;
    color: #BAC2DE;
}
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; }

/* ── Check Box / Radio ──────────────────────────────── */
QCheckBox, QRadioButton { spacing: 8px; }
QCheckBox::indicator, QRadioButton::indicator {
    width: 16px; height: 16px;
}
QCheckBox::indicator:unchecked {
    background-color: #313244;
    border: 2px solid #45475A;
    border-radius: 3px;
}
QCheckBox::indicator:checked {
    background-color: #89B4FA;
    border: 2px solid #89B4FA;
    border-radius: 3px;
}
QRadioButton::indicator:unchecked {
    background-color: #313244;
    border: 2px solid #45475A;
    border-radius: 8px;
}
QRadioButton::indicator:checked {
    background-color: #89B4FA;
    border: 2px solid #89B4FA;
    border-radius: 8px;
}

/* ── Status Bar ─────────────────────────────────────── */
QStatusBar {
    background-color: #181825;
    border-top: 1px solid #313244;
    color: #BAC2DE;
    padding: 2px 8px;
}

/* ── Splitter ───────────────────────────────────────── */
QSplitter::handle { background-color: #313244; }

/* ── Tooltip ────────────────────────────────────────── */
QToolTip {
    background-color: #313244;
    color: #CDD6F4;
    border: 1px solid #45475A;
    border-radius: 4px;
    padding: 4px 8px;
}

/* ── Text Edit ──────────────────────────────────────── */
QTextEdit, QPlainTextEdit {
    background-color: #181825;
    color: #CDD6F4;
    border: 1px solid #313244;
    border-radius: 6px;
    padding: 6px;
    selection-background-color: #313244;
}

/* ── Label ──────────────────────────────────────────── */
QLabel#label_title { font-size: 13pt; font-weight: 700; color: #CDD6F4; }
QLabel#label_subtitle { font-size: 9pt; color: #BAC2DE; }
QLabel#label_error { color: #F38BA8; font-size: 9pt; }
QLabel#label_success { color: #A6E3A1; font-size: 9pt; }
QLabel#label_accent { color: #89B4FA; }
"""

LIGHT_QSS = """
QWidget {
    background-color: #F5F5F5;
    color: #1A1A2E;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9pt;
}
QMainWindow { background-color: #EFEFEF; }
QMenuBar { background-color: #E8E8E8; border-bottom: 1px solid #D0D0D0; }
QMenuBar::item:selected { background-color: #D8D8D8; border-radius: 4px; }
QMenu { background-color: #F5F5F5; border: 1px solid #C0C0C0; border-radius: 6px; padding: 4px; }
QMenu::item { padding: 6px 20px; border-radius: 4px; }
QMenu::item:selected { background-color: #E0E0E0; }
QToolBar { background-color: #E8E8E8; border-bottom: 1px solid #D0D0D0; spacing: 4px; padding: 4px; }
QToolButton { background-color: transparent; border: none; border-radius: 6px; padding: 6px 10px; }
QToolButton:hover { background-color: #D8D8D8; }
QTabWidget::pane { border: 1px solid #D0D0D0; border-radius: 8px; background-color: #F5F5F5; }
QTabBar::tab { background-color: #E0E0E0; color: #666; padding: 8px 20px; border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px; }
QTabBar::tab:selected { background-color: #F5F5F5; color: #1A1A2E; border-bottom: 2px solid #1565C0; }
QPushButton { background-color: #E0E0E0; color: #1A1A2E; border: none; border-radius: 6px; padding: 8px 16px; min-width: 80px; }
QPushButton:hover { background-color: #D0D0D0; }
QPushButton#btn_primary { background-color: #1565C0; color: white; font-weight: 600; }
QPushButton#btn_primary:hover { background-color: #1976D2; }
QPushButton#btn_danger { background-color: #C62828; color: white; }
QPushButton#btn_success { background-color: #2E7D32; color: white; }
QLineEdit { background-color: white; color: #1A1A2E; border: 1px solid #C0C0C0; border-radius: 6px; padding: 8px 12px; }
QLineEdit:focus { border-color: #1565C0; }
QComboBox { background-color: white; color: #1A1A2E; border: 1px solid #C0C0C0; border-radius: 6px; padding: 6px 12px; }
QComboBox QAbstractItemView { background-color: white; border: 1px solid #C0C0C0; border-radius: 6px; selection-background-color: #E3F2FD; }
QProgressBar { background-color: #E0E0E0; border: none; border-radius: 4px; height: 6px; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #1565C0, stop:1 #1976D2); border-radius: 4px; }
QScrollBar:vertical { background-color: #F0F0F0; width: 8px; border-radius: 4px; }
QScrollBar::handle:vertical { background-color: #C0C0C0; border-radius: 4px; min-height: 20px; }
QTableWidget, QListWidget { background-color: white; border: 1px solid #D0D0D0; border-radius: 8px; }
QHeaderView::section { background-color: #E8E8E8; color: #444; padding: 8px; border: none; font-weight: 600; }
QGroupBox { border: 1px solid #D0D0D0; border-radius: 8px; margin-top: 12px; padding-top: 8px; font-weight: 600; }
QStatusBar { background-color: #E8E8E8; border-top: 1px solid #D0D0D0; color: #555; }
QToolTip { background-color: #424242; color: white; border: none; border-radius: 4px; padding: 4px 8px; }
QLabel#label_error { color: #C62828; }
QLabel#label_success { color: #2E7D32; }
QLabel#label_accent { color: #1565C0; }
"""


class ThemeManager:
    @staticmethod
    def apply_theme(app: QApplication, theme: str) -> None:
        if theme == "dark":
            app.setStyleSheet(DARK_QSS)
        elif theme == "light":
            app.setStyleSheet(LIGHT_QSS)
        else:
            # System theme — use minimal overrides only
            app.setStyleSheet("")

    @staticmethod
    def get_themes() -> list:
        return ["dark", "light", "system"]
