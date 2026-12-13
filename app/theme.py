import sys

from PySide6.QtGui import QColor


def C(r, g, b, a=255):
    return QColor(r, g, b, a)


PALETTES = {
    "dark": dict(
        dark=True,
        bg=C(16, 16, 22), border=C(255, 255, 255, 34),
        text=C(238, 238, 243), sub=C(156, 156, 171), muted=C(110, 110, 125),
        card=C(255, 255, 255, 13), card_border=C(255, 255, 255, 26),
        hover=C(255, 255, 255, 24), icon=C(205, 205, 215), menu=C(30, 30, 38),
        track=C(255, 255, 255, 46), disk_a=C(46, 48, 70), disk_b=C(14, 14, 22),
        mic=C(242, 242, 250), error=C(255, 110, 110),
    ),
    "light": dict(
        dark=False,
        bg=C(248, 248, 252), border=C(0, 0, 0, 30),
        text=C(22, 22, 29), sub=C(92, 92, 108), muted=C(140, 140, 155),
        card=C(0, 0, 0, 9), card_border=C(0, 0, 0, 22),
        hover=C(0, 0, 0, 16), icon=C(58, 58, 72), menu=C(255, 255, 255),
        track=C(0, 0, 0, 40), disk_a=C(255, 255, 255), disk_b=C(226, 228, 242),
        mic=C(40, 40, 62), error=C(214, 48, 48),
    ),
}

ACCENT_1 = QColor(79, 123, 255)    # синий
ACCENT_2 = QColor(168, 85, 247)    # фиолетовый


class _Theme:
    def __init__(self):
        self.opacity = 0.7
        self.blur = False
        self.stealth = False   # скрывать окна из демонстрации экрана
        self.a1 = ACCENT_1
        self.a2 = ACCENT_2
        self.set("dark")

    def set(self, name):
        self.name = name if name in PALETTES else "dark"
        self.__dict__.update(PALETTES[self.name])

    def blur_active(self):
        return bool(self.blur) and sys.platform == "win32"


T = _Theme()


def css(c):
    return f"rgba({c.red()},{c.green()},{c.blue()},{c.alpha()})"


def build_qss():
    t = T
    a1, a2 = t.a1.name(), t.a2.name()
    return f"""
QWidget {{ color: {css(t.text)}; font-size: 13px; }}
QLabel {{ background: transparent; }}
QLabel[role="status"] {{ color: {css(t.sub)}; font-size: 13px; }}
QLabel[role="title"] {{ font-size: 15px; font-weight: 600; }}
QLabel[role="hero"] {{ font-size: 21px; font-weight: 600; }}
QLabel[role="section"] {{ color: {css(t.sub)}; font-size: 12px; }}
QLabel[role="row"] {{ font-size: 13px; }}
QLabel[role="card_title"] {{ font-size: 14px; }}
QLabel[role="card_sub"] {{ color: {css(t.sub)}; font-size: 12px; }}
QLabel[role="small"] {{ color: {css(t.sub)}; font-size: 12px; }}
QLabel[role="value"] {{ color: {css(t.sub)}; font-size: 12px; }}
QLabel[role="q"] {{ color: {css(t.sub)}; font-size: 12px; }}
QLabel[role="error"] {{ color: {css(t.error)}; font-size: 12px; }}

QToolTip {{
    background: {css(t.menu)}; color: {css(t.text)};
    border: 1px solid {css(t.card_border)}; padding: 4px 8px; border-radius: 6px;
}}

QMenu {{
    background: {css(t.menu)}; border: 1px solid {css(t.card_border)};
    border-radius: 10px; padding: 6px;
}}
QMenu::item {{ padding: 8px 26px 8px 12px; border-radius: 6px; color: {css(t.text)}; }}
QMenu::item:selected {{ background: {css(t.hover)}; }}

QSlider {{ background: transparent; }}
QSlider::groove:horizontal {{ height: 4px; background: {css(t.track)}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {a1}, stop:1 {a2});
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 12px; height: 12px; margin: -5px 0; border-radius: 7px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {a1}, stop:1 {a2});
    border: 2px solid rgba(255,255,255,230);
}}

QLineEdit, QPlainTextEdit {{
    background: {css(t.card)}; border: 1px solid {css(t.card_border)};
    border-radius: 10px; padding: 9px 12px; color: {css(t.text)};
    selection-background-color: {a1}; font-size: 13px;
}}
QLineEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {a1}; }}

QTextBrowser {{ background: transparent; border: none; color: {css(t.text)}; font-size: 14px; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ width: 6px; background: transparent; margin: 2px 0; }}
QScrollBar::handle:vertical {{ background: {css(t.track)}; border-radius: 3px; min-height: 24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
QScrollBar:horizontal {{ height: 0; }}

QPushButton[kind="primary"] {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {a1}, stop:1 {a2});
    color: white; border: none; border-radius: 11px; padding: 11px; font-size: 14px; font-weight: 600;
}}
QPushButton[kind="primary"]:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6A90FF, stop:1 #B672F9);
}}
QPushButton[kind="primary"]:disabled {{ background: {css(t.track)}; color: {css(t.sub)}; }}
QPushButton[kind="ghost"] {{
    background: {css(t.card)}; border: 1px solid {css(t.card_border)};
    border-radius: 10px; padding: 8px 12px; color: {css(t.text)};
}}
QPushButton[kind="ghost"]:hover {{ background: {css(t.hover)}; }}
QPushButton[kind="pill"] {{
    background: {css(t.card)}; border: 1px solid {css(t.card_border)};
    border-radius: 14px; padding: 6px 16px; color: {css(t.text)}; font-size: 12px;
}}
QPushButton[kind="pill"]:hover {{ background: {css(t.hover)}; }}
QPushButton[kind="link"] {{ background: transparent; border: none; color: {a1}; font-size: 12px; }}
QPushButton[kind="link"]:hover {{ color: {a2}; }}
"""
