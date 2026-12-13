import math
import random

from PySide6.QtCore import (Qt, QRectF, QPointF, QPoint, Signal, Property,
                            QPropertyAnimation, QEasingCurve)
from PySide6.QtGui import (QPainter, QColor, QPainterPath, QLinearGradient, QBrush,
                           QRadialGradient, QConicalGradient, QPen, QKeySequence)
from PySide6.QtWidgets import (QWidget, QAbstractButton, QFrame, QLabel, QHBoxLayout,
                               QVBoxLayout, QTextBrowser, QMenu, QPushButton,
                               QSizePolicy, QApplication, QSlider)

from .theme import T
from . import icons
from .i18n import tr
from .system import set_capture_hidden

AA = QPainter.RenderHint.Antialiasing
HAND = Qt.CursorShape.PointingHandCursor
TRANSPARENT_MOUSE = Qt.WidgetAttribute.WA_TransparentForMouseEvents


# ---------------------------------------------------------------- helpers
def mix(a, b, t, alpha=None):
    t = max(0.0, min(1.0, t))
    c = QColor(int(a.red() + (b.red() - a.red()) * t),
               int(a.green() + (b.green() - a.green()) * t),
               int(a.blue() + (b.blue() - a.blue()) * t))
    if alpha is not None:
        c.setAlpha(max(0, min(255, int(alpha))))
    return c


def with_alpha(c, a):
    c = QColor(c)
    c.setAlpha(max(0, min(255, int(a))))
    return c


def paint_card(p, rect, radius, hover=False):
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    p.fillPath(path, T.hover if hover else T.card)
    p.setPen(QPen(T.card_border, 1))
    p.drawPath(path)


def label(text, role=None, wrap=False):
    lb = QLabel(text)
    if role:
        lb.setProperty("role", role)
    lb.setWordWrap(wrap)
    return lb


# ---------------------------------------------------------------- glass panel
class GlassFrame(QFrame):
    """Полупрозрачная «стеклянная» панель. Перетаскивается мышью."""

    def __init__(self, parent=None, radius=20):
        super().__init__(parent)
        self.radius = radius

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, self.radius, self.radius)
        bg = QColor(T.bg)
        bg.setAlphaF(max(0.08, min(1.0, T.opacity)))
        p.fillPath(path, bg)
        # мягкий блик сверху — эффект стекла
        g = QLinearGradient(0, 0, 0, r.height())
        g.setColorAt(0, QColor(255, 255, 255, 18 if T.dark else 70))
        g.setColorAt(0.35, QColor(255, 255, 255, 0))
        p.fillPath(path, g)
        p.setPen(QPen(T.border, 1))
        p.drawPath(path)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            h = self.window().windowHandle()
            if h is not None:
                h.startSystemMove()
        e.accept()


# ---------------------------------------------------------------- icons
class IconLabel(QWidget):
    def __init__(self, name, size=20, color_key="icon", parent=None):
        super().__init__(parent)
        self.name = name
        self.color_key = color_key
        self.setFixedSize(size, size)
        self.setAttribute(TRANSPARENT_MOUSE)

    def set_icon(self, name):
        self.name = name
        self.update()

    def paintEvent(self, e):
        if not self.name:
            return
        p = QPainter(self)
        p.setRenderHint(AA)
        icons.draw(p, self.name, QRectF(self.rect()), getattr(T, self.color_key, T.icon))


class IconButton(QAbstractButton):
    def __init__(self, name, tip="", size=30, icon_size=18, checkable=False, parent=None):
        super().__init__(parent)
        self.name = name
        self.icon_size = icon_size
        self.setFixedSize(size, size)
        self.setCursor(HAND)
        self.setToolTip(tip)
        self.setCheckable(checkable)

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.underMouse() or self.isDown():
            path = QPainterPath()
            path.addRoundedRect(r, 8, 8)
            p.fillPath(path, T.hover)
        color = T.a1 if (self.isCheckable() and self.isChecked()) else T.icon
        s = self.icon_size
        icons.draw(p, self.name, QRectF((self.width() - s) / 2, (self.height() - s) / 2, s, s), color)


# ---------------------------------------------------------------- toggle
class ToggleSwitch(QAbstractButton):
    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(40, 22)
        self.setCursor(HAND)
        self._k = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def _get(self):
        return self._k

    def _set(self, v):
        self._k = v
        self.update()

    knob = Property(float, _get, _set)

    def _animate(self, on):
        self._anim.stop()
        self._anim.setStartValue(self._k)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def set_checked_silent(self, on):
        self.blockSignals(True)
        self.setChecked(on)
        self.blockSignals(False)
        self._anim.stop()
        self._k = 1.0 if on else 0.0
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        rad = r.height() / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(T.track)
        p.drawRoundedRect(r, rad, rad)
        if self._k > 0.001:
            g = QLinearGradient(r.topLeft(), r.topRight())
            g.setColorAt(0, with_alpha(T.a1, 255 * self._k))
            g.setColorAt(1, with_alpha(T.a2, 255 * self._k))
            p.setBrush(g)
            p.drawRoundedRect(r, rad, rad)
        d = r.height() - 6
        x = r.left() + 3 + self._k * (r.width() - d - 6)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))


# ---------------------------------------------------------------- mic orb
class MicOrb(QWidget):
    clicked = Signal()

    def __init__(self, size=150, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setMouseTracking(True)
        self.level = 0.0
        self.state = "off"      # off | listen | think
        self.angle = 0.0
        self.t = 0.0
        self._hover = False
        self._pressed = False

    def _rr(self):
        return self.width() * 0.5 * 0.56

    def tick(self, level, dt):
        self.level += (level - self.level) * min(1.0, dt * 10)
        speed = {"off": 8, "listen": 45, "think": 240}.get(self.state, 45)
        self.angle = (self.angle + speed * dt) % 360
        self.t += dt
        self.update()

    def _inside(self, pos):
        c = QPointF(self.width() / 2, self.height() / 2)
        return math.hypot(pos.x() - c.x(), pos.y() - c.y()) <= self._rr() + 8

    def mouseMoveEvent(self, e):
        h = self._inside(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(HAND if h else Qt.CursorShape.ArrowCursor)
            self.update()
        e.ignore()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self._inside(e.position()):
            self._pressed = True
            e.accept()
        else:
            e.ignore()

    def mouseReleaseEvent(self, e):
        if self._pressed and self._inside(e.position()):
            self.clicked.emit()
        self._pressed = False

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        w = self.width()
        c = QPointF(w / 2, w / 2)
        R = w / 2
        rr = self._rr()
        active = self.state != "off"
        lvl = self.level

        if self.state == "think":
            glow = 0.55 + 0.25 * math.sin(self.t * 5)
        elif active:
            glow = 0.32 + 0.68 * min(1.0, lvl * 1.2)
        else:
            glow = 0.0

        if glow > 0:
            k = rr / R
            g = QRadialGradient(c, R)
            g.setColorAt(0, with_alpha(T.a2, 0))
            g.setColorAt(k * 0.86, with_alpha(T.a2, 70 * glow))
            g.setColorAt(min(0.98, k + 0.06), with_alpha(T.a1, 95 * glow))
            g.setColorAt(min(0.99, k + 0.28 + 0.12 * lvl), with_alpha(T.a1, 0))
            g.setColorAt(1, with_alpha(T.a1, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(c, R, R)

        halo = rr + 9 + 6 * lvl
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(with_alpha(T.text, 24 if active else 12), 1))
        p.drawEllipse(c, halo, halo)

        dg = QRadialGradient(QPointF(c.x(), c.y() - rr * 0.55), rr * 1.6)
        dg.setColorAt(0, T.disk_a)
        dg.setColorAt(1, T.disk_b)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(dg)
        p.drawEllipse(c, rr, rr)

        if active:
            stops = [(0, T.a1), (0.25, T.a2), (0.5, QColor(99, 102, 241)), (0.75, T.a2), (1, T.a1)]
            soft = QConicalGradient(c, self.angle)
            sharp = QConicalGradient(c, self.angle)
            for s, col in stops:
                soft.setColorAt(s, with_alpha(col, 80))
                sharp.setColorAt(s, col)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QBrush(soft), 8))
            p.drawEllipse(c, rr, rr)
            p.setPen(QPen(QBrush(sharp), 2.6))
            p.drawEllipse(c, rr, rr)
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(T.sub if self._hover else T.card_border, 1.6))
            p.drawEllipse(c, rr, rr)

        s = rr * 0.8
        icons.draw(p, "mic" if active else "mic_off",
                   QRectF(c.x() - s / 2, c.y() - s / 2, s, s),
                   T.mic if active else T.sub, width=1.6)


# ---------------------------------------------------------------- waveforms
class WaveBars(QWidget):
    def __init__(self, side="left", n=24, spacing=7.0, height=96, parent=None):
        super().__init__(parent)
        self.side, self.n, self.spacing = side, n, spacing
        self.setFixedSize(int(n * spacing), height)
        self.setAttribute(TRANSPARENT_MOUSE)
        self.h = [0.0] * n
        self.tg = [0.0] * n
        self.acc = 0.0
        self.env = []
        for i in range(n):
            pos = i / (n - 1)
            if side == "right":
                pos = 1 - pos
            self.env.append(0.12 + 0.88 * math.exp(-((pos - 0.6) / 0.24) ** 2))

    def tick(self, level, dt, active):
        self.acc += dt
        if self.acc >= 0.07:
            self.acc = 0.0
            for i in range(self.n):
                self.tg[i] = level * self.env[i] * random.uniform(0.3, 1.0) if active else 0.0
        k = min(1.0, dt * 14)
        for i in range(self.n):
            self.h[i] += (self.tg[i] - self.h[i]) * k
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        H = self.height()
        mid = H / 2
        maxh = H * 0.95
        bw = 2.4
        for i in range(self.n):
            x = (i + 0.5) * self.spacing
            frac = i / (self.n - 1)
            t = frac if self.side == "left" else 1 - frac
            env = self.env[i]
            hh = max(bw, self.h[i] * maxh)
            alpha = (60 + 195 * env) if hh > bw + 0.5 else (35 + 110 * env)
            pen = QPen(mix(T.a1, T.a2, 0.2 + 0.65 * t, alpha), bw)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            if hh <= bw + 0.01:
                p.drawPoint(QPointF(x, mid))
            else:
                p.drawLine(QPointF(x, mid - (hh - bw) / 2), QPointF(x, mid + (hh - bw) / 2))


class MiniWave(QWidget):
    def __init__(self, n=13, spacing=5.0, height=16, parent=None):
        super().__init__(parent)
        self.n, self.spacing = n, spacing
        self.setFixedSize(int(n * spacing), height)
        self.setAttribute(TRANSPARENT_MOUSE)
        self.h = [0.0] * n
        self.tg = [0.0] * n
        self.acc = 0.0
        self.env = [0.25 + 0.75 * math.exp(-((i / (n - 1) - 0.5) / 0.25) ** 2) for i in range(n)]

    def tick(self, level, dt, active):
        self.acc += dt
        if self.acc >= 0.09:
            self.acc = 0.0
            for i in range(self.n):
                base = max(level, 0.12) if active else 0.05
                self.tg[i] = base * self.env[i] * random.uniform(0.4, 1.0)
        k = min(1.0, dt * 12)
        for i in range(self.n):
            self.h[i] += (self.tg[i] - self.h[i]) * k
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        H = self.height()
        bw = 2.2
        for i in range(self.n):
            x = (i + 0.5) * self.spacing
            hh = max(bw, self.h[i] * H)
            pen = QPen(mix(T.a1, T.a2, i / (self.n - 1), 110 + 145 * self.env[i]), bw)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(x, H - bw / 2), QPointF(x, H - hh + bw / 2))


# ---------------------------------------------------------------- answer bubble
class AnswerBubble(QFrame):
    def __init__(self, max_text_w=400, max_text_h=260, parent=None):
        super().__init__(parent)
        self.max_w, self.max_h = max_text_w, max_text_h
        self.raw = ""
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 9, 8, 9)
        lay.setSpacing(10)
        self.icon = IconLabel("logo_small", 30)
        lay.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)

        col = QVBoxLayout()
        col.setContentsMargins(0, 1, 0, 0)
        col.setSpacing(4)
        self.q = label("", "q", wrap=True)
        self.q.hide()
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        self.browser.setFrameShape(QFrame.Shape.NoFrame)
        self.browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.browser.document().setDocumentMargin(0)
        self.browser.document().setIndentWidth(14)
        self.browser.viewport().setAutoFillBackground(False)
        self.meta = label("", "small")
        self.meta.hide()
        col.addWidget(self.q)
        col.addWidget(self.browser)
        col.addWidget(self.meta)
        lay.addLayout(col)

        self.copy = IconButton("copy", tr("widget.copy"), size=26, icon_size=15)
        self.copy.clicked.connect(self._copy)
        self.copy.hide()
        lay.addWidget(self.copy, 0, Qt.AlignmentFlag.AlignTop)

    def _copy(self):
        QApplication.clipboard().setText(self.raw)
        self.copy.name = "check"
        self.copy.update()

    def set_content(self, question="", md="", copyable=True, meta=""):
        self.meta.setText(meta)
        self.meta.setVisible(bool(meta))
        self.q.setText(question)
        self.q.setVisible(bool(question))
        self.raw = md
        self.browser.setMarkdown(md)
        self.copy.name = "copy"
        self.copy.setVisible(bool(md.strip()) and copyable)
        self._relayout()

    def _relayout(self):
        self.browser.ensurePolished()
        self.q.ensurePolished()
        doc = self.browser.document()
        doc.setDefaultFont(self.browser.font())
        doc.setTextWidth(-1)
        natural = doc.idealWidth()
        qw = self.q.fontMetrics().horizontalAdvance(self.q.text()) if self.q.text() else 0
        w = int(min(self.max_w, max(150, natural + 6, qw + 4)))
        doc.setTextWidth(w)
        h = doc.size().height()
        if h > self.max_h:
            doc.setTextWidth(w - 10)
            h = doc.size().height()
        self.browser.setFixedSize(w, int(min(h, self.max_h)) + 2)
        if self.q.text():
            self.q.setFixedWidth(w)
        self.updateGeometry()

    def showEvent(self, e):
        super().showEvent(e)
        self._relayout()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (e.Type.StyleChange, e.Type.FontChange) and hasattr(self, "browser"):
            self._relayout()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        paint_card(p, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14)


# ---------------------------------------------------------------- settings controls
class SelectCard(QFrame):
    """Карточка-выпадающий список (как на макете)."""
    changed = Signal(object)

    def __init__(self, options, value=None, icon=None, compact=False, parent=None):
        super().__init__(parent)
        self._options = list(options)
        self._value = value
        self._hover = False
        self.compact = compact
        self.setCursor(HAND)
        v = 6 if compact else 10
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, v, 10, v)
        lay.setSpacing(10)
        self.icon = IconLabel(icon, 22) if icon else None
        if self.icon:
            lay.addWidget(self.icon)
        col = QVBoxLayout()
        col.setSpacing(1)
        self.title = label("", "row" if compact else "card_title")
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.sub = label("", "card_sub")
        self.sub.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        col.addWidget(self.title)
        col.addWidget(self.sub)
        lay.addLayout(col, 1)
        self.chev = IconLabel("chevron_down", 16, "sub")
        lay.addWidget(self.chev)
        self.setMinimumHeight(34 if compact else 46)
        self._refresh()

    def _opt(self, v):
        for o in self._options:
            if o[0] == v:
                return o
        return self._options[0] if self._options else (None, "—")

    def value(self):
        return self._value

    def set_options(self, options, value=None):
        self._options = list(options)
        if value is not None:
            self._value = value
        self._refresh()

    def set_value(self, v, emit=False):
        changed = v != self._value
        self._value = v
        self._refresh()
        if emit and changed:
            self.changed.emit(v)

    def _refresh(self):
        o = self._opt(self._value)
        self._full_title = o[1]
        sub = o[2] if len(o) > 2 else ""
        self.sub.setText(sub)
        self.sub.setVisible(bool(sub))
        self._elide()

    def _elide(self):
        avail = self.width() - (34 if self.icon else 0) - 12 - 10 - 16 - 12
        if avail < 40:
            self.title.setText(self._full_title)
            return
        fm = self.title.fontMetrics()
        self.title.setText(fm.elidedText(self._full_title, Qt.TextElideMode.ElideRight, avail))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        paint_card(p, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, self._hover)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._open_menu()
        e.accept()

    def _open_menu(self):
        m = QMenu(self)
        m.setWindowFlags(m.windowFlags() | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.NoDropShadowWindowHint)
        m.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        m.setMinimumWidth(self.width())
        if T.stealth:
            m.winId()
            set_capture_hidden(int(m.winId()), True)
        for o in self._options:
            text = o[1] + (f"   {o[2]}" if len(o) > 2 and o[2] and not self.compact else "")
            a = m.addAction(("✓  " if o[0] == self._value else "     ") + text)
            a.triggered.connect(lambda _=False, v=o[0]: self.set_value(v, emit=True))
        m.exec(self.mapToGlobal(QPoint(0, self.height() + 4)))


class NavRow(QFrame):
    clicked = Signal()

    def __init__(self, icon, text, parent=None):
        super().__init__(parent)
        self._hover = False
        self.setCursor(HAND)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 8, 4, 8)
        lay.setSpacing(12)
        lay.addWidget(IconLabel(icon, 20))
        lay.addWidget(label(text, "row"), 1)
        lay.addWidget(IconLabel("chevron_right", 16, "sub"))

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, e):
        if self._hover:
            p = QPainter(self)
            p.setRenderHint(AA)
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()).adjusted(-6, 0, 0, 0), 8, 8)
            p.fillPath(path, T.card)

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()


class Separator(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(9)
        self.setAttribute(TRANSPARENT_MOUSE)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(QPen(T.card_border, 1))
        p.drawLine(0, 4, self.width(), 4)


class HotkeyButton(QPushButton):
    changed = Signal(str)
    recording = Signal(bool)

    MOD_KEYS = {Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_Shift,
                Qt.Key.Key_Meta, Qt.Key.Key_AltGr}

    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setProperty("kind", "ghost")
        self.setCursor(HAND)
        self.setFixedWidth(96)
        self._rec = False
        self._old = text
        self.clicked.connect(self._start)

    def _start(self):
        if self._rec:
            return
        self._rec = True
        self._old = self.text()
        self.setText(tr("hotkey.press"))
        self.recording.emit(True)
        self.grabKeyboard()

    def _finish(self, combo):
        self.releaseKeyboard()
        self._rec = False
        if combo:
            self.setText(combo)
        else:
            self.setText(self._old)
        self.recording.emit(False)
        if combo and combo != self._old:
            self.changed.emit(combo)

    def keyPressEvent(self, e):
        if not self._rec:
            return super().keyPressEvent(e)
        k = e.key()
        if k in self.MOD_KEYS:
            return
        m = e.modifiers()
        mods = []
        if m & Qt.KeyboardModifier.ControlModifier:
            mods.append("Ctrl")
        if m & Qt.KeyboardModifier.AltModifier:
            mods.append("Alt")
        if m & Qt.KeyboardModifier.ShiftModifier:
            mods.append("Shift")
        if m & Qt.KeyboardModifier.MetaModifier:
            mods.append("Win")
        if k == Qt.Key.Key_Escape and not mods:
            return self._finish(None)
        name = QKeySequence(k).toString()
        if not name:
            return
        if not mods and not (name.startswith("F") and name[1:].isdigit()):
            return  # нужен модификатор (кроме F1–F24)
        self._finish(" + ".join(mods + [name]))

    def focusOutEvent(self, e):
        if self._rec:
            self._finish(None)
        super().focusOutEvent(e)


def make_slider(lo, hi, value, step=1, width=None):
    s = QSlider(Qt.Orientation.Horizontal)
    s.setRange(lo, hi)
    s.setSingleStep(step)
    s.setPageStep(step * 5)
    s.setValue(int(value))
    s.setFixedHeight(20)
    s.setCursor(HAND)
    if width:
        s.setFixedWidth(width)
    return s


def make_row(icon, text, right):
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 3, 0, 3)
    lay.setSpacing(12)
    lay.addWidget(IconLabel(icon, 20))
    lay.addWidget(label(text, "row"), 1)
    if isinstance(right, QWidget):
        lay.addWidget(right)
    else:
        lay.addLayout(right)
    return w


class SliderBlock(QWidget):
    """Иконка + подпись + значение, ниже — слайдер на всю ширину."""
    valueChanged = Signal(int)

    def __init__(self, icon, text, lo, hi, value, fmt, step=1, parent=None):
        super().__init__(parent)
        self.fmt = fmt
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 2, 0, 2)
        v.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(IconLabel(icon, 20))
        top.addWidget(label(text, "row"), 1)
        self.val = label(fmt(value), "value")
        top.addWidget(self.val)
        v.addLayout(top)
        self.slider = make_slider(lo, hi, value, step)
        self.slider.valueChanged.connect(self._changed)
        v.addWidget(self.slider)

    def _changed(self, x):
        self.val.setText(self.fmt(x))
        self.valueChanged.emit(x)


class AttachChip(QFrame):
    """Плашка прикреплённого файла с кнопкой удаления."""
    removed = Signal(object)

    def __init__(self, name, ext="", key=None, parent=None):
        super().__init__(parent)
        self.key = key if key is not None else name
        icon = "file_image" if ext.lower().lstrip(".") in ("png", "jpg", "jpeg", "webp", "gif", "bmp") else "file"
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 4, 4, 4)
        lay.setSpacing(6)
        lay.addWidget(IconLabel(icon, 15, "sub"))
        lb = QLabel(self.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, 150))
        lb.setProperty("role", "card_sub")
        lb.setToolTip(name)
        lay.addWidget(lb)
        x = IconButton("x", tr("widget.remove"), size=18, icon_size=11)
        x.clicked.connect(lambda: self.removed.emit(self.key))
        lay.addWidget(x)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        paint_card(p, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 9)
