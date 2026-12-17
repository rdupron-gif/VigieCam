"""Thème visuel (sombre) de VigieCam : palette et feuille de style."""

from __future__ import annotations

BG = "#0a0d13"
PANEL = "#111620"
CARD = "#151b26"
CARD_ALT = "#1a2130"
BORDER = "#242c3a"
BORDER_LIGHT = "#2f3949"
TEXT = "#e8ecf4"
MUTED = "#8b95a7"
ACCENT = "#4f8cff"
ACCENT_HOVER = "#6ba0ff"
LIVE = "#22c55e"
WARN = "#f59e0b"
ERROR = "#ef4444"

STATUS_COLORS = {
    "playing": LIVE,
    "connecting": WARN,
    "error": ERROR,
    "off": MUTED,
}

FONT_FAMILY = "Segoe UI"


def stylesheet() -> str:
    return f"""
* {{
    font-family: "{FONT_FAMILY}";
    font-size: 9.5pt;
    color: {TEXT};
}}
QWidget {{
    background: transparent;
}}
QMainWindow, QDialog {{
    background: {BG};
}}
QToolTip {{
    background: {CARD_ALT};
    color: {TEXT};
    border: 1px solid {BORDER_LIGHT};
    padding: 5px 7px;
    border-radius: 5px;
}}

/* ---------- barres ---------- */
QWidget#Header {{
    background: {PANEL};
    border-bottom: 1px solid {BORDER};
}}
QWidget#Footer {{
    background: {PANEL};
    border-top: 1px solid {BORDER};
}}
QLabel#Brand {{
    font-size: 11pt;
    font-weight: 600;
    letter-spacing: 0.4px;
}}
QLabel#BrandSub {{
    color: {MUTED};
    font-size: 8.5pt;
}}
QLabel#FooterText {{
    color: {MUTED};
    font-size: 8.5pt;
}}
QFrame#Separator {{
    background: {BORDER};
    max-width: 1px;
    min-width: 1px;
}}

/* ---------- boutons ---------- */
QToolButton {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 5px;
}}
QToolButton:hover {{
    background: {CARD_ALT};
    border-color: {BORDER_LIGHT};
}}
QToolButton:pressed {{
    background: {BORDER};
}}
QToolButton:checked {{
    background: rgba(79, 140, 255, 0.18);
    border-color: {ACCENT};
}}
QToolButton:disabled {{
    color: {MUTED};
}}
QToolButton#TileButton {{
    padding: 2px;
    border-radius: 5px;
}}
QToolButton#TileButton:hover {{
    background: rgba(255, 255, 255, 0.09);
}}

QPushButton {{
    background: {CARD_ALT};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 7px;
    padding: 7px 14px;
    min-height: 16px;
}}
QPushButton:hover {{
    background: {BORDER};
}}
QPushButton:disabled {{
    color: {MUTED};
    background: {CARD};
}}
QPushButton[variant="primary"] {{
    background: {ACCENT};
    border-color: {ACCENT};
    color: #ffffff;
    font-weight: 600;
}}
QPushButton[variant="primary"]:hover {{
    background: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}
QPushButton[variant="danger"] {{
    color: {ERROR};
}}

/* ---------- champs ---------- */
QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{
    background: {CARD};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 7px;
    padding: 6px 8px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border-color: {ACCENT};
}}
QLineEdit:read-only {{
    color: {MUTED};
}}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{
    color: {MUTED};
    background: {PANEL};
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox QAbstractItemView {{
    background: {CARD_ALT};
    border: 1px solid {BORDER_LIGHT};
    selection-background-color: {ACCENT};
    outline: none;
    padding: 2px;
}}
QSpinBox::up-button, QSpinBox::down-button {{
    width: 16px;
    background: {BORDER};
    border-radius: 3px;
    margin: 2px;
}}

/* ---------- listes / tables ---------- */
QListWidget, QTableWidget, QTreeWidget {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 9px;
    outline: none;
}}
QListWidget::item, QTableWidget::item {{
    padding: 6px;
    border: none;
}}
QListWidget::item:selected, QTableWidget::item:selected {{
    background: rgba(79, 140, 255, 0.22);
}}
QHeaderView::section {{
    background: {PANEL};
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 6px;
    font-size: 8.5pt;
}}
QTableWidget {{
    gridline-color: {BORDER};
}}

/* ---------- divers ---------- */
QCheckBox {{
    spacing: 8px;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {BORDER_LIGHT};
    border-radius: 4px;
    background: {CARD};
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_LIGHT};
    border-radius: 5px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {MUTED};
}}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    background: none;
    height: 0;
    width: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {BORDER_LIGHT};
    border-radius: 5px;
    min-width: 24px;
}}
QMenu {{
    background: {CARD_ALT};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 8px;
    padding: 5px;
}}
QMenu::item {{
    padding: 6px 22px 6px 14px;
    border-radius: 5px;
}}
QMenu::item:selected {{
    background: {ACCENT};
    color: #ffffff;
}}
QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 4px 8px;
}}
QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 9px;
    margin-top: 14px;
    padding: 12px 12px 10px 12px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
    color: {MUTED};
    font-size: 8.5pt;
    text-transform: uppercase;
}}
QProgressBar, QSlider {{
    border: none;
}}
QDialogButtonBox QPushButton {{
    min-width: 90px;
}}
QLabel[role="hint"] {{
    color: {MUTED};
    font-size: 8.5pt;
}}
QLabel[role="title"] {{
    font-size: 12pt;
    font-weight: 600;
}}
QLabel[role="error"] {{
    color: {ERROR};
}}
QLabel[role="ok"] {{
    color: {LIVE};
}}

/* ---------- mosaïque redimensionnable ---------- */
QSplitter#MosaicSplitter::handle {{
    background: transparent;
}}
QSplitter#MosaicSplitter::handle:hover, QSplitter#MosaicSplitter::handle:pressed {{
    background: {ACCENT};
    border-radius: 4px;
}}
QSplitter#MosaicSplitter::handle:horizontal {{
    width: 10px;
}}
QSplitter#MosaicSplitter::handle:vertical {{
    height: 10px;
}}
"""
