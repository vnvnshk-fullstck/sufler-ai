import sys
import time

from PySide6.QtCore import Qt, QTimer, QRectF, QPoint, QUrl, Signal
from PySide6.QtGui import QPainter, QPainterPath, QColor, QDesktopServices
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLayout, QLineEdit,
                               QPushButton, QStackedWidget, QScrollArea, QSizePolicy,
                               QPlainTextEdit, QApplication)

from . import __version__, icons, screen
from .i18n import tr, options
from .ai import ValidateWorker
from .config import config_dir
from .system import set_blur, set_capture_hidden
from .theme import T
from .widgets import (GlassFrame, IconLabel, IconButton, ToggleSwitch, MicOrb, WaveBars,
                      MiniWave, AnswerBubble, SelectCard, NavRow, Separator, HotkeyButton,
                      SliderBlock, make_slider, make_row, label, AA, AttachChip)

AI_STUDIO = "https://aistudio.google.com/apikey"


# ================================================================ base window
class GlassWindow(QWidget):
    SHADOW = 18

    def __init__(self, width, radius=20, tool=False):
        super().__init__(None)
        self._tool = tool
        self._on_top = False
        self.setWindowFlags(self._flags())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._radius = radius
        self._margin = None
        self._outer = QVBoxLayout(self)
        self._outer.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self.frame = GlassFrame(self, radius)
        self.frame.setFixedWidth(width)
        self._outer.addWidget(self.frame)
        self.body = QVBoxLayout(self.frame)
        self.body.setContentsMargins(18, 14, 18, 16)
        self.body.setSpacing(12)
        self._apply_margins()

    def _flags(self):
        f = Qt.WindowType.FramelessWindowHint
        # Tool-окно не показывается на панели задач и в Alt+Tab
        f |= Qt.WindowType.Tool if (self._tool or T.stealth) else Qt.WindowType.Window
        if self._on_top:
            f |= Qt.WindowType.WindowStaysOnTopHint
        return f

    def update_flags(self):
        if self.windowFlags() == self._flags():
            return
        vis, pos = self.isVisible(), self.pos()
        self.setWindowFlags(self._flags())
        if vis:
            self.move(pos)
            self.show()

    def margin(self):
        return 0 if T.blur_active() else self.SHADOW

    def _apply_margins(self):
        m = self.margin()
        if self._margin is not None and m != self._margin and self.isVisible():
            d = self._margin - m
            self.move(self.pos() + QPoint(d, d))   # панель остаётся на месте
        self._margin = m
        self._outer.setContentsMargins(m, m, m, m)
        self.frame.radius = 10 if T.blur_active() else self._radius

    def apply_effects(self):
        self._apply_margins()
        if sys.platform == "win32" and self.isVisible():
            hwnd = int(self.winId())
            set_blur(hwnd, T.blur_active())
            set_capture_hidden(hwnd, T.stealth)
        self.update()

    def showEvent(self, e):
        # скрываем от захвата ДО первого кадра на экране
        if sys.platform == "win32":
            set_capture_hidden(int(self.winId()), T.stealth)
        super().showEvent(e)
        QTimer.singleShot(0, self.apply_effects)

    def set_on_top(self, on):
        self._on_top = on
        self.update_flags()

    def frame_rect_global(self):
        m = self.margin()
        g = self.geometry()
        return g.adjusted(m, m, -m, -m)

    def paintEvent(self, e):
        m = self.margin()
        if m == 0:
            return
        p = QPainter(self)
        p.setRenderHint(AA)
        fr = QRectF(self.frame.geometry())
        r = self.frame.radius
        panel = QPainterPath()
        panel.addRoundedRect(fr, r, r)
        outer = QPainterPath()
        outer.addRect(QRectF(self.rect()))
        p.setClipPath(outer.subtracted(panel))
        p.setPen(Qt.PenStyle.NoPen)
        strength = 9 if T.dark else 5
        for i in range(m, 0, -2):
            a = int(strength * (1 - i / m) ** 1.5) + 1
            p.setBrush(QColor(0, 0, 0, a))
            rr = fr.adjusted(-i, -i + 4, i, i + 4)
            p.drawRoundedRect(rr, r + i, r + i)


def center_on_screen(w, top=None):
    w.adjustSize()
    scr = (w.screen() or QApplication.primaryScreen()).availableGeometry()
    x = scr.center().x() - w.width() // 2
    y = scr.top() + top if top is not None else scr.center().y() - w.height() // 2
    w.move(x, y)


# ================================================================ main overlay
class MainWindow(GlassWindow):
    toggle_listen = Signal()
    open_settings = Signal()
    answer_now = Signal()
    pin_changed = Signal(bool)
    quit_requested = Signal()
    send_text = Signal(str)
    attach_clicked = Signal()
    attach_removed = Signal(object)

    def __init__(self):
        super().__init__(540, radius=22)
        self.setWindowTitle("Sufler AI")
        self.body.setContentsMargins(18, 12, 12, 10)
        self.body.setSpacing(6)

        hdr = QHBoxLayout()
        hdr.setSpacing(2)
        hdr.addWidget(IconLabel("wave_g", 20))
        hdr.addSpacing(10)
        self.status = label(tr("status.listening"), "status")
        hdr.addWidget(self.status)
        hdr.addStretch(1)
        self.btn_settings = IconButton("settings", tr("tip.settings"))
        self.btn_min = IconButton("minus", tr("tip.minimize"))
        self.btn_pin = IconButton("pin", tr("tip.ontop"), checkable=True)
        self.btn_close = IconButton("x", tr("tip.close"))
        for b in (self.btn_settings, self.btn_min, self.btn_pin, self.btn_close):
            hdr.addWidget(b)
        self.body.addLayout(hdr)

        center = QHBoxLayout()
        center.setSpacing(0)
        center.addStretch(1)
        self.left = WaveBars("left")
        self.orb = MicOrb(150)
        self.right = WaveBars("right")
        center.addWidget(self.left, 0, Qt.AlignmentFlag.AlignVCenter)
        center.addWidget(self.orb)
        center.addWidget(self.right, 0, Qt.AlignmentFlag.AlignVCenter)
        center.addStretch(1)
        self.body.addLayout(center)

        row = QHBoxLayout()
        row.addStretch(1)
        self.bubble = AnswerBubble(400, 260)
        row.addWidget(self.bubble)
        row.addStretch(1)
        self.body.addLayout(row)

        self.answer_btn = QPushButton(tr("answer_btn", combo="Alt + G"))
        self.answer_btn.setProperty("kind", "pill")
        self.answer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.answer_btn.clicked.connect(self.answer_now.emit)
        arow = QHBoxLayout()
        arow.addStretch(1)
        arow.addWidget(self.answer_btn)
        arow.addStretch(1)
        self.body.addSpacing(4)
        self.body.addLayout(arow)

        mrow = QHBoxLayout()
        mrow.addStretch(1)
        self.mini = MiniWave()
        mrow.addWidget(self.mini)
        mrow.addStretch(1)
        self.body.addSpacing(4)
        self.body.addLayout(mrow)

        # --- строка ввода: текст + прикрепление файлов ---
        self.chips_box = QWidget()
        self.chips_lay = QHBoxLayout(self.chips_box)
        self.chips_lay.setContentsMargins(2, 2, 2, 0)
        self.chips_lay.setSpacing(6)
        self.chips_lay.addStretch(1)
        self.chips_box.hide()
        self.body.addWidget(self.chips_box)

        inp = QHBoxLayout()
        inp.setSpacing(6)
        self.btn_attach = IconButton("paperclip", tr("tip.attach"), size=34, icon_size=19)
        self.btn_attach.clicked.connect(self.attach_clicked.emit)
        self.input = QLineEdit()
        self.input.setPlaceholderText(tr("input.placeholder"))
        self.input.returnPressed.connect(self._send)
        self.btn_send = IconButton("send", tr("tip.send"), size=34, icon_size=18)
        self.btn_send.clicked.connect(self._send)
        inp.addWidget(self.btn_attach)
        inp.addWidget(self.input, 1)
        inp.addWidget(self.btn_send)
        self.body.addSpacing(2)
        self.body.addLayout(inp)

        self.orb.clicked.connect(self.toggle_listen.emit)
        self.btn_settings.clicked.connect(self.open_settings.emit)
        self.btn_min.clicked.connect(self._minimize)
        self._toggle_hk = "Alt + H"
        self.btn_pin.toggled.connect(self.pin_changed.emit)
        self.btn_close.clicked.connect(self.quit_requested.emit)

        self._level = 0.0
        self._last = time.perf_counter()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    # ---- state
    def set_level(self, v):
        self._level = max(self._level * 0.6, v)

    def set_status(self, text):
        if self.status.text() != text:
            self.status.setText(text)

    def set_state(self, state):
        self.orb.state = state

    def set_mode(self, mode):
        self.answer_btn.setVisible(mode == "manual")

    def set_hotkey_text(self, combo):
        self._answer_hk = combo
        self.answer_btn.setText(tr("answer_btn", combo=combo))

    def set_pinned(self, on):
        self.btn_pin.blockSignals(True)
        self.btn_pin.setChecked(on)
        self.btn_pin.blockSignals(False)
        self.set_on_top(on)

    def _send(self):
        text = self.input.text().strip()
        if text:
            self.input.clear()
        self.send_text.emit(text)

    def set_attachments(self, files):
        """files: список (key, name, ext)."""
        while self.chips_lay.count() > 1:
            w = self.chips_lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        for key, name, ext in files:
            chip = AttachChip(name, ext, key)
            chip.removed.connect(self.attach_removed.emit)
            self.chips_lay.insertWidget(self.chips_lay.count() - 1, chip)
        self.chips_box.setVisible(bool(files))
        self.input.setPlaceholderText(
            tr("input.placeholder_files") if files else tr("input.placeholder"))
        self.adjustSize()

    def retranslate(self):
        self.btn_settings.setToolTip(tr("tip.settings"))
        self.btn_pin.setToolTip(tr("tip.ontop"))
        self.btn_close.setToolTip(tr("tip.close"))
        self.btn_attach.setToolTip(tr("tip.attach"))
        self.btn_send.setToolTip(tr("tip.send"))
        has_files = self.chips_box.isVisible()
        self.input.setPlaceholderText(tr("input.placeholder_files") if has_files else tr("input.placeholder"))
        self.set_hotkey_text(self._answer_hk if hasattr(self, "_answer_hk") else "Alt + G")
        self.set_toggle_hotkey_text(self._toggle_hk)

    def set_toggle_hotkey_text(self, combo):
        self._toggle_hk = combo
        self.btn_min.setToolTip(tr("tip.hide_toggle", combo=combo) if T.stealth else tr("tip.minimize"))

    def _minimize(self):
        if T.stealth:   # нет кнопки на панели задач — прячем, возвращаем горячей клавишей
            self.hide()
        else:
            self.showMinimized()

    def notify(self, text):
        self.bubble.set_content("", text, copyable=False)

    def _tick(self):
        now = time.perf_counter()
        dt = min(0.1, now - self._last)
        self._last = now
        if self.isMinimized() or not self.isVisible():
            return
        active = self.orb.state != "off"
        lvl = self._level if active else 0.0
        self._level *= 0.92
        if self.orb.state == "think":
            lvl = max(lvl, 0.25)
        self.orb.tick(lvl, dt)
        self.left.tick(max(lvl, 0.04), dt, active)
        self.right.tick(max(lvl, 0.04), dt, active)
        self.mini.tick(lvl, dt, active)


# ================================================================ settings
class SettingsWindow(GlassWindow):
    changed = Signal(str, object)
    change_key = Signal()
    clear_history = Signal()
    hotkey_recording = Signal(bool)

    def __init__(self, cfg, models, devices):
        super().__init__(344, radius=20, tool=True)
        self.setWindowTitle(tr("settings"))
        self.body.setContentsMargins(16, 14, 16, 12)
        self.body.setSpacing(10)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        self.back = IconButton("chevron_left", tr("back"), size=28)
        self.back.hide()
        self.back.clicked.connect(lambda: self._show_page(0))
        self.hdr_icon = IconLabel("settings", 22)
        self.title = label(tr("settings"), "title")
        hdr.addWidget(self.back)
        hdr.addWidget(self.hdr_icon)
        hdr.addWidget(self.title, 1)
        close = IconButton("x", tr("tip.close"), size=28)
        close.clicked.connect(self.hide)
        hdr.addWidget(close)
        self.body.addLayout(hdr)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._page_main(cfg, models))
        self.stack.addWidget(self._page_advanced(cfg, devices))
        self.stack.addWidget(self._page_about(cfg))
        self.body.addWidget(self.stack)
        self._show_page(0)

        self._prompt_timer = QTimer(self)
        self._prompt_timer.setSingleShot(True)
        self._prompt_timer.setInterval(600)
        self._prompt_timer.timeout.connect(
            lambda: self.changed.emit("system_prompt", self.prompt.toPlainText()))
        self.prompt.textChanged.connect(self._prompt_timer.start)

    # ---- pages
    def _page_main(self, cfg, models):
        p = QWidget()
        v = QVBoxLayout(p)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)

        v.addWidget(label(tr("sec.model"), "section"))
        self.model_sel = SelectCard(models, cfg["model"], icon="sparkle")
        self.model_sel.changed.connect(lambda x: self.changed.emit("model", x))
        v.addWidget(self.model_sel)
        v.addSpacing(6)

        v.addWidget(label(tr("sec.mode"), "section"))
        self.mode_sel = SelectCard(options("mode"), cfg["mode"], icon="wave")
        self.mode_sel.changed.connect(lambda x: self.changed.emit("mode", x))
        v.addWidget(self.mode_sel)
        v.addSpacing(8)

        self.t_listen = ToggleSwitch(cfg["listen"])
        self.t_listen.toggled.connect(lambda x: self.changed.emit("listen", x))
        v.addWidget(make_row("mic", tr("row.listen"), self.t_listen))

        self.t_voice = ToggleSwitch(cfg["voice"])
        self.t_voice.toggled.connect(lambda x: self.changed.emit("voice", x))
        v.addWidget(make_row("volume", tr("row.voice"), self.t_voice))

        self.t_screen = ToggleSwitch(cfg["see_screen"])
        self.t_screen.toggled.connect(lambda x: self.changed.emit("see_screen", x))
        sc = make_row("monitor", tr("row.see_screen"), self.t_screen)
        sc.setToolTip(tr("tip.see_screen"))
        v.addWidget(sc)

        op = QHBoxLayout()
        op.setSpacing(6)
        self.op_slider = make_slider(20, 100, cfg["opacity"], 5, width=78)
        self.op_val = label(f"{cfg['opacity']}%", "row")
        self.op_val.setFixedWidth(36)
        self.op_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.op_slider.valueChanged.connect(self._opacity)
        op.addWidget(self.op_slider)
        op.addWidget(self.op_val)
        v.addWidget(make_row("opacity", tr("row.opacity"), op))

        self.theme_sel = SelectCard(options("theme"), cfg["theme"], compact=True)
        self.theme_sel.setFixedWidth(124)
        self.theme_sel.changed.connect(lambda x: self.changed.emit("theme", x))
        v.addWidget(make_row("palette", tr("row.theme"), self.theme_sel))

        self.t_stealth = ToggleSwitch(cfg["hide_capture"])
        self.t_stealth.toggled.connect(lambda x: self.changed.emit("hide_capture", x))
        st = make_row("eye_off", tr("row.hide_capture"), self.t_stealth)
        st.setToolTip(tr("tip.hide_capture"))
        v.addWidget(st)

        self.hk = HotkeyButton(cfg["hotkey"])
        self.hk.changed.connect(lambda x: self.changed.emit("hotkey", x))
        self.hk.recording.connect(self.hotkey_recording.emit)
        v.addWidget(make_row("keyboard", tr("row.hotkey_answer"), self.hk))

        self.hk2 = HotkeyButton(cfg["hotkey_toggle"])
        self.hk2.changed.connect(lambda x: self.changed.emit("hotkey_toggle", x))
        self.hk2.recording.connect(self.hotkey_recording.emit)
        v.addWidget(make_row("eye", tr("row.hotkey_toggle"), self.hk2))

        v.addWidget(Separator())
        adv = NavRow("sliders", tr("advanced"))
        adv.clicked.connect(lambda: self._show_page(1))
        v.addWidget(adv)
        about = NavRow("info", tr("about"))
        about.clicked.connect(lambda: self._show_page(2))
        v.addWidget(about)
        return p

    def _page_advanced(self, cfg, devices):
        inner = QWidget()
        v = QVBoxLayout(inner)
        v.setContentsMargins(0, 0, 8, 4)
        v.setSpacing(6)

        v.addWidget(label(tr("sec.ui_lang"), "section"))
        self.ui_lang_sel = SelectCard(options("ui_lang"), cfg.get("ui_lang", "en"), icon="globe")
        self.ui_lang_sel.changed.connect(lambda x: self.changed.emit("ui_lang", x))
        v.addWidget(self.ui_lang_sel)
        v.addSpacing(4)

        v.addWidget(label(tr("sec.answer_lang"), "section"))
        self.lang_sel = SelectCard(options("answer_lang"), cfg["language"], icon="globe")
        self.lang_sel.changed.connect(lambda x: self.changed.emit("language", x))
        v.addWidget(self.lang_sel)
        v.addSpacing(4)

        v.addWidget(label(tr("sec.length"), "section"))
        self.len_sel = SelectCard(options("length"), cfg["length"], icon="text")
        self.len_sel.changed.connect(lambda x: self.changed.emit("length", x))
        v.addWidget(self.len_sel)
        v.addSpacing(4)

        v.addWidget(label(tr("sec.audio_src"), "section"))
        dev_opts = [(None, tr("audio.default"))] + list(devices)
        self.dev_sel = SelectCard(dev_opts, cfg.get("device"), icon="headphones")
        self.dev_sel.changed.connect(lambda x: self.changed.emit("device", x))
        v.addWidget(self.dev_sel)
        v.addSpacing(4)

        v.addWidget(label(tr("sec.screen_pick"), "section"))
        self.mon_sel = SelectCard(screen.list_monitors(), cfg.get("screen_monitor", 1), icon="scan")
        self.mon_sel.changed.connect(lambda x: self.changed.emit("screen_monitor", x))
        v.addWidget(self.mon_sel)
        v.addSpacing(2)

        frames = SliderBlock("monitor", tr("row.frames"), 1, 5,
                             cfg.get("screen_frames", 3), lambda x: tr("fmt.frames", x=x))
        frames.setToolTip(tr("tip.frames"))
        frames.valueChanged.connect(lambda x: self.changed.emit("screen_frames", x))
        v.addWidget(frames)
        v.addSpacing(6)

        self.t_fast = ToggleSwitch(cfg["fast"])
        self.t_fast.toggled.connect(lambda x: self.changed.emit("fast", x))
        v.addWidget(make_row("bolt", tr("row.fast"), self.t_fast))

        self.t_blur = ToggleSwitch(cfg["blur"])
        self.t_blur.toggled.connect(lambda x: self.changed.emit("blur", x))
        blur_row = make_row("droplet", tr("row.blur"), self.t_blur)
        blur_row.setToolTip(tr("tip.blur"))
        v.addWidget(blur_row)
        v.addSpacing(4)

        sens = SliderBlock("gauge", tr("row.sensitivity"), 0, 100, cfg["sensitivity"], lambda x: tr("sec.sens_unit", x=x))
        sens.valueChanged.connect(lambda x: self.changed.emit("sensitivity", x))
        v.addWidget(sens)
        sil = SliderBlock("timer", tr("row.silence"), 3, 30, cfg["silence"], lambda x: tr("fmt.silence", x=f"{x / 10:.1f}"))
        sil.valueChanged.connect(lambda x: self.changed.emit("silence", x))
        v.addWidget(sil)
        buf = SliderBlock("clock", tr("row.buffer"), 10, 120, cfg["buffer"], lambda x: tr("unit.sec", x=x), step=5)
        buf.valueChanged.connect(lambda x: self.changed.emit("buffer", x))
        v.addWidget(buf)
        v.addSpacing(4)

        v.addWidget(label(tr("sec.custom_prompt"), "section"))
        self.prompt = QPlainTextEdit(cfg.get("system_prompt", ""))
        self.prompt.setPlaceholderText(tr("custom_prompt.ph"))
        self.prompt.setFixedHeight(82)
        v.addWidget(self.prompt)
        v.addSpacing(4)

        b1 = QPushButton(tr("btn.change_key"))
        b1.setIcon(icons.icon("key", 16, T.icon))
        b1.setProperty("kind", "ghost")
        b1.clicked.connect(self.change_key.emit)
        b2 = QPushButton(tr("btn.clear_history"))
        b2.setIcon(icons.icon("trash", 16, T.icon))
        b2.setProperty("kind", "ghost")
        b2.clicked.connect(self.clear_history.emit)
        for b in (b1, b2):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            v.addWidget(b)
        v.addStretch(1)

        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sa.setWidget(inner)
        sa.setFixedHeight(470)
        sa.viewport().setAutoFillBackground(False)
        return sa

    def _page_about(self, cfg):
        p = QWidget()
        v = QVBoxLayout(p)
        v.setContentsMargins(4, 8, 4, 4)
        v.setSpacing(8)
        top = QHBoxLayout()
        top.addStretch(1)
        top.addWidget(IconLabel("logo", 64))
        top.addStretch(1)
        v.addLayout(top)
        t = label("Sufler AI", "hero")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(t)
        ver = label(tr("version", ver=__version__), "small")
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(ver)
        v.addSpacing(6)
        self.about_text = label("", "row", wrap=True)
        v.addWidget(self.about_text)
        self.set_about(cfg["hotkey"], cfg["hotkey_toggle"])
        info = label(tr("about.storage", path=config_dir()), "small", wrap=True)
        info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(info)
        link = QPushButton(tr("about.get_key"))
        link.setProperty("kind", "link")
        link.setCursor(Qt.CursorShape.PointingHandCursor)
        link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(AI_STUDIO)))
        v.addWidget(link, 0, Qt.AlignmentFlag.AlignLeft)
        v.addStretch(1)
        return p

    def set_about(self, hotkey, toggle="Alt + H"):
        self.about_text.setText(tr("about.text", hotkey=hotkey, toggle=toggle))

    # ---- helpers
    def _opacity(self, x):
        self.op_val.setText(f"{x}%")
        self.changed.emit("opacity", x)

    def _show_page(self, i):
        titles = [tr("settings"), tr("advanced"), tr("about")]
        for j in range(self.stack.count()):
            pol = QSizePolicy.Policy.Preferred if j == i else QSizePolicy.Policy.Ignored
            self.stack.widget(j).setSizePolicy(pol, pol)
        self.stack.setCurrentIndex(i)
        self.title.setText(titles[i])
        self.back.setVisible(i != 0)
        self.hdr_icon.setVisible(i == 0)
        self.stack.adjustSize()
        self.adjustSize()

    def set_models(self, models, value):
        self.model_sel.set_options(models, value)

    def hideEvent(self, e):
        self._show_page(0)
        super().hideEvent(e)


# ================================================================ API key
class ApiKeyWindow(GlassWindow):
    accepted_key = Signal(str, list, bool)
    cancelled = Signal()

    def __init__(self, key="", remember=True):
        super().__init__(400, radius=22)
        self.setWindowTitle(tr("key.title"))
        self.body.setContentsMargins(24, 12, 12, 24)
        self.body.setSpacing(10)
        self._worker = None

        top = QHBoxLayout()
        top.addStretch(1)
        close = IconButton("x", tr("tip.close"))
        close.clicked.connect(self.cancelled.emit)
        top.addWidget(close)
        self.body.addLayout(top)

        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 12, 0)
        content.setSpacing(10)
        logo = QHBoxLayout()
        logo.addStretch(1)
        logo.addWidget(IconLabel("logo", 72))
        logo.addStretch(1)
        content.addLayout(logo)
        content.addSpacing(4)
        t = label("Sufler AI", "hero")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content.addWidget(t)
        s = label(tr("key.subtitle"), "small")
        s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content.addWidget(s)
        content.addSpacing(10)

        self.edit = QLineEdit(key)
        self.edit.setPlaceholderText("AIza…")
        self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit.returnPressed.connect(self._submit)
        self._eye = self.edit.addAction(icons.icon("eye", 18, T.sub), QLineEdit.ActionPosition.TrailingPosition)
        self._eye.setToolTip(tr("key.show"))
        self._eye.triggered.connect(self._toggle_eye)
        content.addWidget(self.edit)

        self.remember = ToggleSwitch(remember)
        rr = QHBoxLayout()
        rr.addWidget(label(tr("key.remember"), "small"), 1)
        rr.addWidget(self.remember)
        content.addLayout(rr)

        self.err = label("", "error", wrap=True)
        self.err.hide()
        content.addWidget(self.err)
        content.addSpacing(4)

        self.btn = QPushButton(tr("key.continue"))
        self.btn.setProperty("kind", "primary")
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn.clicked.connect(self._submit)
        content.addWidget(self.btn)

        link = QPushButton(tr("key.get_free"))
        link.setProperty("kind", "link")
        link.setCursor(Qt.CursorShape.PointingHandCursor)
        link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(AI_STUDIO)))
        content.addWidget(link, 0, Qt.AlignmentFlag.AlignHCenter)
        self.body.addLayout(content)

    def _toggle_eye(self):
        hidden = self.edit.echoMode() == QLineEdit.EchoMode.Password
        self.edit.setEchoMode(QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password)
        self._eye.setIcon(icons.icon("eye_off" if hidden else "eye", 18, T.sub))

    def _set_busy(self, busy):
        self.btn.setEnabled(not busy)
        self.edit.setEnabled(not busy)
        self.btn.setText(tr("key.checking") if busy else tr("key.continue"))

    def _submit(self):
        key = self.edit.text().strip()
        if not key:
            self._error(tr("key.empty"))
            return
        if self._worker is not None and self._worker.isRunning():
            return
        self.err.hide()
        self._set_busy(True)
        self._worker = ValidateWorker(key)
        self._worker.ok.connect(lambda models: self._ok(key, models))
        self._worker.fail.connect(self._error)
        self._worker.finished.connect(lambda: self._set_busy(False))
        self._worker.start()

    def _ok(self, key, models):
        self.accepted_key.emit(key, models, self.remember.isChecked())

    def _error(self, msg):
        self.err.setText(msg)
        self.err.show()
        self.adjustSize()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
        else:
            super().keyPressEvent(e)
