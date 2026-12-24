"""Dark, high-contrast visual theme for the toolkit."""

ACCENT = "#2f81f7"
ACCENT_HOVER = "#4b95ff"
BG = "#0d1117"
PANEL = "#161b22"
PANEL_ALT = "#1c232c"
BORDER = "#2d333b"
TEXT = "#e6edf3"
MUTED = "#8b949e"
DANGER = "#f85149"
SUCCESS = "#3fb950"
WARNING = "#d29922"

QSS = f"""
* {{
    font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif;
    font-size: 13px;
    color: {TEXT};
}}
QMainWindow, QWidget#root {{
    background: {BG};
}}
QWidget#sidebar {{
    background: {PANEL};
    border-right: 1px solid {BORDER};
}}
QLabel#brand {{
    font-size: 17px;
    font-weight: 700;
    padding: 18px 16px 4px 16px;
    color: {TEXT};
}}
QLabel#brandSub {{
    font-size: 11px;
    color: {MUTED};
    padding: 0 16px 14px 16px;
}}
QPushButton#navButton {{
    text-align: left;
    padding: 11px 16px;
    border: none;
    border-left: 3px solid transparent;
    background: transparent;
    color: {MUTED};
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#navButton:hover {{
    background: {PANEL_ALT};
    color: {TEXT};
}}
QPushButton#navButton:checked {{
    background: {PANEL_ALT};
    color: {TEXT};
    border-left: 3px solid {ACCENT};
}}
QLabel#pageTitle {{
    font-size: 21px;
    font-weight: 700;
    padding: 4px 0 2px 0;
}}
QLabel#pageSubtitle {{
    color: {MUTED};
    font-size: 12px;
}}
QFrame#card {{
    background: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QPushButton {{
    background: {PANEL_ALT};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
}}
QPushButton:hover {{ border-color: {ACCENT}; background: #222b36; }}
QPushButton:disabled {{ color: {MUTED}; background: {PANEL}; }}
QPushButton#primary {{
    background: {ACCENT};
    border: 1px solid {ACCENT};
    color: white;
}}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#danger {{
    background: transparent;
    border: 1px solid {DANGER};
    color: {DANGER};
}}
QPushButton#danger:hover {{ background: rgba(248, 81, 73, 0.15); }}
QLineEdit, QSpinBox, QComboBox, QPlainTextEdit {{
    background: {BG};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 7px 9px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border-color: {ACCENT};
}}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {PANEL};
    border: 1px solid {BORDER};
    selection-background-color: {ACCENT};
}}
QTableWidget {{
    background: {PANEL};
    alternate-background-color: {PANEL_ALT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    gridline-color: {BORDER};
    selection-background-color: rgba(47, 129, 247, 0.25);
}}
QHeaderView::section {{
    background: {PANEL_ALT};
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 8px;
    font-weight: 700;
    font-size: 11px;
    text-transform: uppercase;
}}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 8px; background: {PANEL}; }}
QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 8px 14px;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QProgressBar {{
    background: {BG};
    border: 1px solid {BORDER};
    border-radius: 6px;
    text-align: center;
    height: 16px;
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 5px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QToolTip {{
    background: {PANEL_ALT};
    border: 1px solid {BORDER};
    padding: 5px;
}}
"""


def status_color(status: str) -> str:
    return {
        "live": SUCCESS,
        "connecting": WARNING,
        "offline": DANGER,
        "stopped": MUTED,
    }.get(status, MUTED)
