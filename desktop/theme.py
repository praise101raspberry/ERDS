"""The look of the console, in the same colours as the responder phone app."""

from pathlib import Path

from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtSvg import QSvgRenderer

NAME = "Siyeza"
LOGO = Path(__file__).parent / "images" / "logo.svg"

SIDEBAR = "#0A0A0C"
BACKGROUND = "#121215"
SURFACE = "#1D1D22"
FIELD = "#2A2A31"
HOVER = "#3A3A43"
BORDER = "#3A3A43"
TEXT = "#F5F5F5"
MUTED = "#B5B5BD"

SELECTED = "#1F6391"
# For what is urgent, and the current page. Selected rows are blue, so that a red
# one is never mistaken for a critical incident
ALARM = "#D32F2F"
ALARM_HOVER = "#E54848"

PRIMARY = "#1E8449"
PRIMARY_HOVER = "#239B56"

BLUE = "#5DADE2"
GREEN = "#58D68D"
YELLOW = "#F4D03F"
ORANGE = "#F0A04B"
RED = "#FF8A7A"
GREY = "#9A9AA5"

# Background and text colour
PRIORITIES = {
    "Critical": (ALARM, "white"),
    "High": (ORANGE, "black"),
    "Medium": (YELLOW, "black"),
    "Low": ("#7DCEA0", "black"),
}

STATUSES = {
    "New": RED,
    "Assigned": YELLOW,
    "En Route": BLUE,
    "On Scene": GREEN,
    "Closed": GREY,
    "Available": GREEN,
    "Out of Service": GREY,
    "On duty": GREEN,
    "Off duty": GREY,
    "Active": GREEN,
    "Suspended": GREY,
}

STYLE = f"""
* {{ font-size: 14px; }}

#sidebar {{ background: {SIDEBAR}; }}
#brand {{ font-size: 24px; font-weight: bold; }}
#tagline {{ color: {MUTED}; font-size: 12px; }}

#navigation {{ background: transparent; border: none; outline: 0; }}
#navigation::item {{
    color: {MUTED};
    padding: 11px 12px;
    margin: 2px 0;
    border-left: 4px solid transparent;
}}
#navigation::item:hover {{ background: {SURFACE}; color: {TEXT}; }}
#navigation::item:selected {{
    background: {ALARM};
    color: white;
    border-left-color: white;
}}

#title {{ font-size: 24px; font-weight: bold; }}
#error {{ color: {RED}; font-weight: bold; }}

#card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
#card[alert="true"] {{ background: {ALARM}; border-color: {RED}; }}
#card[alert="true"] #cardTitle {{ color: white; }}
#cardTitle {{ color: {MUTED}; }}
#section {{ font-size: 16px; font-weight: bold; }}
#clock {{ color: {MUTED}; font-size: 18px; font-weight: bold; padding-right: 8px; }}
#cardValue {{ font-size: 30px; font-weight: bold; }}

QPushButton {{
    background: {FIELD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 8px 16px;
}}
QPushButton:hover {{ background: {HOVER}; }}
QPushButton:pressed {{ background: {SURFACE}; }}
QPushButton:focus {{ border-color: {BLUE}; }}
QPushButton:disabled {{ color: {GREY}; background: {SURFACE}; }}

QPushButton#primary {{
    background: {PRIMARY};
    border-color: {PRIMARY};
    color: white;
    font-weight: bold;
}}
QPushButton#primary:hover {{ background: {PRIMARY_HOVER}; }}
QPushButton#primary:focus {{ border-color: white; }}

QPushButton#alarm {{
    background: {ALARM};
    border-color: {ALARM};
    color: white;
    font-size: 16px;
    font-weight: bold;
    padding: 12px;
}}
QPushButton#alarm:hover {{ background: {ALARM_HOVER}; }}
QPushButton#alarm:focus {{ border-color: white; }}

#alarmBanner {{ background: {ALARM}; }}
#alarmBanner QLabel {{ color: white; font-size: 16px; font-weight: bold; }}
#alarmBanner QPushButton {{
    background: white;
    border-color: white;
    color: {ALARM};
    font-weight: bold;
}}
#alarmBanner QPushButton:hover {{ background: #FFE3E0; }}
#alarmBanner QPushButton:focus {{ border-color: black; }}

QLineEdit, QTextEdit {{
    background: {FIELD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 10px;
    selection-background-color: {SELECTED};
}}
QLineEdit:focus, QTextEdit:focus {{ border-color: {BLUE}; }}

QComboBox, QDateEdit {{ min-height: 32px; }}

QTableWidget {{
    background: {SURFACE};
    alternate-background-color: #232329;
    border: 1px solid {BORDER};
    border-radius: 8px;
    outline: 0;
}}
QTableWidget::item {{ padding: 0 5px; border: none; }}
QTableWidget::item:selected {{ background: {SELECTED}; color: white; }}
QHeaderView, QHeaderView::section {{ background: {SURFACE}; }}
QHeaderView::section {{
    color: {MUTED};
    font-weight: bold;
    padding: 10px 8px;
    border: none;
    border-bottom: 1px solid {BORDER};
}}

QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    color: {MUTED};
    padding: 9px 16px;
    border-bottom: 3px solid transparent;
}}
QTabBar::tab:hover {{ color: {TEXT}; }}
QTabBar::tab:selected {{ color: white; border-bottom-color: {BLUE}; }}

QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 10px;
    margin-top: 12px;
    padding: 14px 8px 8px 8px;
    font-weight: bold;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 14px; padding: 0 6px; }}

QMenuBar, QStatusBar {{ background: {SIDEBAR}; color: {MUTED}; }}
QMenuBar::item {{ padding: 6px 12px; background: transparent; }}
QMenuBar::item:selected {{ background: {SURFACE}; color: {TEXT}; }}
QStatusBar::item {{ border: none; }}
QStatusBar QLabel {{ color: {MUTED}; padding: 4px 8px; }}
"""


def picture(name, color, size=20):
    """One of the line icons, in the given colour."""

    svg = (LOGO.parent / "icons" / f"{name}.svg").read_text()
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg.replace("currentColor", color).encode())).render(painter)
    painter.end()

    # Drawn at twice the size, so it stays sharp on high resolution screens
    pixmap.setDevicePixelRatio(2)

    return pixmap


def icon(name, color=None):
    icon = QIcon(picture(name, color or TEXT))
    icon.addPixmap(picture(name, "white"), QIcon.Mode.Selected)

    return icon


def add_icon(button, name):
    button.setIcon(icon(name))
    # Qt puts the icon right against the text
    button.setText(f" {button.text().strip()}")


def logo(size):
    return QIcon(str(LOGO)).pixmap(size, size)


def apply(app):
    app.setWindowIcon(QIcon(str(LOGO)))

    # Fusion looks the same on every system, and follows the palette
    app.setStyle("Fusion")

    roles = QPalette.ColorRole
    palette = QPalette()

    for role, color in {
        roles.Window: BACKGROUND,
        roles.WindowText: TEXT,
        roles.Base: FIELD,
        roles.AlternateBase: SURFACE,
        roles.Text: TEXT,
        roles.PlaceholderText: GREY,
        roles.Button: FIELD,
        roles.ButtonText: TEXT,
        roles.ToolTipBase: SURFACE,
        roles.ToolTipText: TEXT,
        roles.Highlight: SELECTED,
        roles.HighlightedText: "#FFFFFF",
        roles.Link: BLUE,
    }.items():
        palette.setColor(role, QColor(color))

    for role in (roles.WindowText, roles.Text, roles.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(GREY))

    app.setPalette(palette)
    app.setStyleSheet(STYLE)
