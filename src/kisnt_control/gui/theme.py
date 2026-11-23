"""Dark theme with the KN85 Retro Beige accents (cream, warm grey, orange)."""

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

BG = "#16171a"
SURFACE = "#1f2125"
SURFACE_2 = "#272a2f"
BORDER = "#33363c"
TEXT = "#ece7de"
MUTED = "#9a978f"
ACCENT = "#e8772e"       # KN85 orange
ACCENT_HOVER = "#f08a45"
CREAM = "#ede3d1"
GREY_CAP = "#8e8b85"
DANGER = "#e05a4f"
OK = "#5cc28a"

QSS = f"""
* {{ font-size: 13px; }}
QWidget {{ background: {BG}; color: {TEXT}; }}
QToolTip {{ background: {SURFACE_2}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}

#Sidebar {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
#Brand {{ font-size: 17px; font-weight: 700; color: {TEXT}; padding: 18px 18px 4px 18px; background: transparent; }}
#BrandSub {{ color: {MUTED}; padding: 0 18px 14px 18px; background: transparent; }}
#NavButton {{
    text-align: left; padding: 10px 18px; border: none; border-radius: 8px;
    margin: 2px 10px; background: transparent; color: {MUTED}; font-weight: 600;
}}
#NavButton:hover {{ background: {SURFACE_2}; color: {TEXT}; }}
#NavButton:checked {{ background: {SURFACE_2}; color: {TEXT}; border-left: 3px solid {ACCENT}; }}

#StatusCard {{ background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 10px; margin: 10px; }}
#StatusCard QLabel {{ background: transparent; }}
#StatusDot {{ font-size: 18px; background: transparent; }}

#PageTitle {{ font-size: 22px; font-weight: 700; background: transparent; }}
#PageSub {{ color: {MUTED}; background: transparent; }}
#Card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}
#Card QLabel, #Card QStackedWidget, #Card QStackedWidget > QWidget,
#Card QCheckBox {{ background: transparent; }}
#SectionLabel {{ color: {MUTED}; font-size: 11px; font-weight: 700; letter-spacing: 1px; background: transparent; }}
#Hint {{ color: {MUTED}; background: transparent; }}

QPushButton {{
    background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 8px;
    padding: 7px 14px; color: {TEXT};
}}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:pressed {{ background: {BORDER}; }}
QPushButton:disabled {{ color: #5d5b57; border-color: {SURFACE_2}; }}
QPushButton#Primary {{ background: {ACCENT}; border-color: {ACCENT}; color: #1b1410; font-weight: 700; }}
QPushButton#Primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#Primary:disabled {{ background: #6b4a33; color: #2a211b; border-color: #6b4a33; }}
QPushButton#Danger {{ border-color: {DANGER}; color: {DANGER}; }}
QPushButton#Danger:hover {{ background: {DANGER}; color: #1b1410; }}
QPushButton#Chip {{ border-radius: 14px; padding: 5px 14px; font-weight: 700; }}
QPushButton#Chip:checked {{ background: {ACCENT}; border-color: {ACCENT}; color: #1b1410; font-weight: 700; }}

#EffectTile {{
    background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 10px;
    padding: 10px 6px; font-weight: 600; color: {TEXT};
}}
#EffectTile:hover {{ border-color: {ACCENT}; }}
#EffectTile:checked {{ border: 2px solid {ACCENT}; background: #2c241e; }}

QComboBox, QSpinBox, QLineEdit, QPlainTextEdit {{
    background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 7px; padding: 5px 8px;
    selection-background-color: {ACCENT}; selection-color: #1b1410;
}}
QComboBox:focus, QSpinBox:focus, QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {SURFACE_2}; border: 1px solid {BORDER}; selection-background-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}

QSlider::groove:horizontal {{ height: 6px; background: {SURFACE_2}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; background: {CREAM};
}}

QCheckBox {{ background: transparent; spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {BORDER}; background: {SURFACE_2}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QProgressBar {{ background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 6px; text-align: center; color: {TEXT}; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 5px; }}

QListWidget, QTreeWidget, QTableWidget {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; padding: 4px;
    alternate-background-color: {SURFACE_2};
}}
QListWidget::item {{ padding: 7px 8px; border-radius: 6px; }}
QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {{
    background: {ACCENT}; color: #1b1410;
}}
QHeaderView::section {{ background: {SURFACE}; color: {MUTED}; border: none; padding: 6px; font-weight: 700; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}

QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 8px 14px; font-weight: 600; }}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QTabWidget::pane {{ border: none; }}

#Toast {{ background: {SURFACE_2}; border: 1px solid {BORDER}; border-radius: 10px; padding: 10px 16px; }}
"""


def apply(app: QApplication) -> None:
    app.setStyle("Fusion")
    pal = QPalette()
    for role, col in [
        (QPalette.Window, BG), (QPalette.WindowText, TEXT), (QPalette.Base, SURFACE),
        (QPalette.AlternateBase, SURFACE_2), (QPalette.Text, TEXT), (QPalette.Button, SURFACE_2),
        (QPalette.ButtonText, TEXT), (QPalette.Highlight, ACCENT),
        (QPalette.HighlightedText, "#1b1410"), (QPalette.ToolTipBase, SURFACE_2),
        (QPalette.ToolTipText, TEXT), (QPalette.PlaceholderText, MUTED),
    ]:
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    f = QFont()
    f.setFamilies(["Inter", "Segoe UI", "SF Pro Text", "Helvetica Neue", "Noto Sans", "Sans Serif"])
    f.setPointSizeF(10.5)
    app.setFont(f)
    app.setStyleSheet(QSS)
