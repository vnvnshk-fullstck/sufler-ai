import math
import os
import time

import numpy as np
from PySide6.QtCore import QObject, QTimer, Signal, QPoint
from PySide6.QtWidgets import QWidget, QApplication, QFileDialog

from . import config, screen, files as filemod
from .i18n import tr, set_lang
from .ai import AnswerWorker, FALLBACK_MODELS, PREFERRED, build_system
from .audio import LoopbackRecorder, encode_audio
from .system import HotkeyManager, Speaker, IS_WIN, exclude_from_screenshot
from .theme import T, build_qss
from .windows import MainWindow, SettingsWindow, ApiKeyWindow, center_on_screen


class Controller(QObject):
    level_sig = Signal(float)
    segment_sig = Signal(object, object)

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.cfg = config.load()
        set_lang(self.cfg.get("ui_lang", "en"))
        T.set(self.cfg["theme"])
        T.opacity = self.cfg["opacity"] / 100
        T.blur = self.cfg["blur"]
        T.stealth = bool(self.cfg["hide_capture"])
        app.setStyleSheet(build_qss())

        self.api_key = ""
        self.models = []
        self.history = []
        self.attachments = []   # [dict(key,name,ext,data,mime)]
        self.worker = None
        self.pending = None
        self._busy = ""
        self._t_req = 0.0
        self.main = None
        self.settings = None

        self.watcher = screen.ScreenWatcher()
        self.watcher.monitor = self.cfg.get("screen_monitor", 1)
        self.watcher.max_frames = self.cfg.get("screen_frames", 3)
        self.watcher.keep_hidden = bool(self.cfg["hide_capture"])
        if screen.available():
            self.watcher.start()

        self.rec = LoopbackRecorder()
        self.rec.on_level = self.level_sig.emit
        self.rec.on_segment = lambda a, b: self.segment_sig.emit(a, b)
        self.level_sig.connect(self._on_level)
        self.segment_sig.connect(self._on_segment)
        self._apply_vad()

        self.hotkeys = HotkeyManager(app)
        self.hotkeys.triggered.connect(self._on_hotkey)

        self.speaker = Speaker()
        self.speaker.started.connect(self._tts_start)
        self.speaker.finished.connect(self._tts_end)

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(lambda: config.save(self.cfg))

        # При запуске — всегда спрашиваем API‑ключ (поле заполнено, если он сохранён)
        self.keywin = ApiKeyWindow(self.cfg.get("api_key", ""), self.cfg.get("remember_key", True))
        self.keywin.accepted_key.connect(self._on_key)
        self.keywin.cancelled.connect(self._on_key_cancel)
        center_on_screen(self.keywin)
        self.keywin.show()
        self.keywin.edit.setFocus()

    # ------------------------------------------------------------ key / ui
    def _save(self):
        self._save_timer.start()

    def _on_key_cancel(self):
        if self.main is None:
            self.quit()
        else:
            self.keywin.hide()

    def _on_key(self, key, models, remember):
        self.api_key = key
        self.cfg["remember_key"] = remember
        self.cfg["api_key"] = key if remember else ""
        self.models = models or list(FALLBACK_MODELS)
        ids = [m[0] for m in self.models]
        if self.cfg["model"] not in ids:
            self.cfg["model"] = next((p for p in PREFERRED if p in ids), ids[0])
        self._save()
        self.keywin.hide()
        if self.main is None:
            self._build_ui()
        else:
            self.settings.set_models(self.models, self.cfg["model"])
        self.main.showNormal()
        self.main.raise_()
        self.main.activateWindow()

    def _build_ui(self):
        self.main = MainWindow()
        m = self.main
        m.toggle_listen.connect(self.toggle_listen)
        m.open_settings.connect(self.toggle_settings)
        m.answer_now.connect(self.answer_now)
        m.pin_changed.connect(self._on_pin)
        m.quit_requested.connect(self.quit)
        m.send_text.connect(self._on_send)
        m.attach_clicked.connect(self._pick_files)
        m.attach_removed.connect(self._remove_file)
        m.set_mode(self.cfg["mode"])
        m.set_hotkey_text(self.cfg["hotkey"])
        m.set_toggle_hotkey_text(self.cfg["hotkey_toggle"])
        m.set_pinned(self.cfg["pinned"])
        m.notify(tr("greeting"))

        self._build_settings()

        self._place_main()
        self._register_hotkey()
        if not LoopbackRecorder.available():
            m.notify(tr("note.win_only"))
        if self.cfg["listen"]:
            QTimer.singleShot(250, self.start_listen)
        else:
            self._set_listen_ui(False)

    def _build_settings(self):
        self.settings = SettingsWindow(self.cfg, self.models, LoopbackRecorder.list_devices())
        s = self.settings
        s.changed.connect(self._on_setting)
        s.change_key.connect(self._ask_key)
        s.clear_history.connect(self._clear_history)
        s.hotkey_recording.connect(lambda on: self.hotkeys.unregister() if on else self._register_hotkey())
        s.set_on_top(self.cfg["pinned"])
        return s

    def _relang(self):
        """Переключение языка интерфейса на лету."""
        set_lang(self.cfg.get("ui_lang", "en"))
        self.main.retranslate()
        self._update_status()
        was_visible = self.settings.isVisible()
        pos = self.settings.pos()
        self.settings.deleteLater()
        self._build_settings()
        if was_visible:
            self.settings.show()
            self.settings.move(pos)
            self.settings.raise_()

    def _place_main(self):
        self.main.adjustSize()
        pos = self.cfg.get("pos")
        if pos:
            for scr in QApplication.screens():
                if scr.availableGeometry().contains(QPoint(pos[0] + 60, pos[1] + 60)):
                    self.main.move(pos[0], pos[1])
                    return
        center_on_screen(self.main, top=30)

    def _ask_key(self):
        self.keywin.edit.setText(self.api_key)
        center_on_screen(self.keywin)
        self.keywin.show()
        self.keywin.raise_()
        self.keywin.activateWindow()

    def toggle_settings(self):
        s = self.settings
        if s.isVisible():
            s.hide()
            return
        s.adjustSize()
        mr = self.main.frame_rect_global()
        sm = s.margin()
        scr = self.main.screen().availableGeometry()
        x = mr.right() + 12 - sm
        if x + s.width() - sm > scr.right():
            x = mr.left() - 12 - (s.width() - sm)
        y = max(scr.top(), min(mr.top() - sm, scr.bottom() - s.height()))
        s.move(x, y)
        s.show()
        s.raise_()

    # ------------------------------------------------------------ listening
    def toggle_listen(self):
        if self.rec.running:
            self.stop_listen()
        else:
            self.start_listen()

    def start_listen(self):
        if not LoopbackRecorder.available():
            self.main.notify(tr("note.win_only2"))
            self._set_listen_ui(False)
            return
        try:
            self.rec.start(self.cfg.get("device"))
        except Exception as e:
            self.main.notify(tr("note.capture_fail", e=e))
            self._set_listen_ui(False)
            return
        self._set_listen_ui(True)

    def stop_listen(self):
        self.rec.stop()
        self._set_listen_ui(False)

    def _set_listen_ui(self, on):
        self.cfg["listen"] = on
        self._save()
        self._update_watcher()
        if self.settings:
            self.settings.t_listen.set_checked_silent(on)
        self._update_status()

    def _apply_vad(self):
        v = self.rec.vad
        v.enabled = self.cfg["mode"] == "auto"
        v.sensitivity = self.cfg["sensitivity"] / 100
        v.silence_sec = self.cfg["silence"] / 10

    def _update_status(self):
        if self.main is None:
            return
        busy = self.worker is not None and self.worker.isRunning()
        if busy:
            self.main.set_state("think")
            self.main.set_status(f"{self._busy or tr('busy.think')} · {time.perf_counter() - self._t_req:.1f} s")
            return
        if not self.rec.running:
            self.main.set_state("off")
            self.main.set_status(tr("status.off"))
            return
        self.main.set_state("listen")
        if self.speaker.speaking:
            self.main.set_status(tr("status.speaking"))
        elif self.cfg["mode"] == "auto":
            if self.rec.vad.in_speech:
                sec = self.rec.vad.speech_seconds(self.rec.total)
                self.main.set_status(tr("status.hear_speech", sec=sec))
            else:
                self.main.set_status(tr("status.listening"))
        else:
            self.main.set_status(tr("status.listening_hint", hotkey=self.cfg["hotkey"]))

    def _on_level(self, rms):
        if self.main is not None:
            self.main.set_level(min(1.0, math.sqrt(max(rms, 0.0)) * 2.4))
            self._update_status()

    def _on_segment(self, a, b):
        if self.cfg["mode"] != "auto" or not self.api_key or self.main is None:
            return
        # в запрос идёт не больше 20 с — меньше аудио, быстрее ответ
        a = max(a, b - int(20 * (self.rec.sr or 16000)))
        self._request(self.rec.get_range(a, b), manual=False)

    def _on_send(self, text):
        text = (text or "").strip()
        if not text:
            self.answer_now()
            return
        if self.main is None:
            return
        self._request(None, manual=True, user_text=text)

    def answer_now(self):
        if self.main is None:
            return
        if not self.rec.running:
            if self.attachments:
                self._request(None, manual=True)   # работать по файлам без звука
            else:
                self.main.notify(tr("note.nothing"))
            return
        if self.cfg["mode"] == "auto":
            seg = self.rec.force_segment()
            audio = self.rec.get_range(*seg) if seg else self.rec.get_last(min(20, self.cfg["buffer"]))
        else:
            audio = self.rec.get_last(self.cfg["buffer"])
        if audio is None or len(audio) == 0 or float(np.max(np.abs(audio))) < 1e-4:
            if self.attachments:
                self._request(None, manual=True)
            else:
                self.main.notify(tr("note.silence"))
            return
        self._request(audio, manual=True)

    # ------------------------------------------------------------ attachments
    def _pick_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self.main, tr("file.dialog"), "", filemod.dialog_filter())
        if not paths:
            return
        added, errors = 0, []
        have = {a["key"] for a in self.attachments}
        for path in paths:
            try:
                info = filemod.read_file(path)
            except ValueError as e:
                errors.append(f"{os.path.basename(path)}: {e}")
                continue
            except Exception:
                errors.append(tr("note.read_fail", name=os.path.basename(path)))
                continue
            if info["key"] in have:
                continue
            self.attachments.append(info)
            have.add(info["key"])
            added += 1
        self._refresh_attachments()
        if errors:
            self.main.notify(tr("note.not_added") + "\n" + "\n".join("• " + e for e in errors[:5]))
        elif added:
            self.main.notify(tr("note.attached", n=added))

    def _remove_file(self, key):
        self.attachments = [a for a in self.attachments if a["key"] != key]
        self._refresh_attachments()

    def _refresh_attachments(self):
        self.main.set_attachments([(a["key"], a["name"], a["ext"]) for a in self.attachments])

    def _file_parts(self):
        return [(a["data"], a["mime"], a["name"]) for a in self.attachments]

    # ------------------------------------------------------------ gemini
    def _update_watcher(self):
        if IS_WIN:
            wins = [w for w in (self.main, self.settings, self.keywin) if w is not None]
            self.watcher.hwnds = [int(w.winId()) for w in wins]
        self.watcher.keep_hidden = bool(self.cfg["hide_capture"])
        self.watcher.monitor = self.cfg.get("screen_monitor", 1)
        self.watcher.max_frames = self.cfg.get("screen_frames", 3)
        self.watcher.set_enabled(bool(self.cfg.get("see_screen")) and self.rec.running)

    def _capture_screen(self):
        if not self.cfg.get("see_screen") or not screen.available():
            return []
        return self.watcher.recent()

    def _request(self, audio, manual, user_text=""):
        if audio is not None and len(audio) == 0:
            audio = None
        if audio is None and not user_text and not self.attachments:
            return
        if self.worker is not None and self.worker.isRunning():
            if manual or self.pending is None or not self.pending[1]:
                self.pending = (audio, manual, user_text)
            return
        images = self._capture_screen()
        file_parts = self._file_parts()
        if audio is not None:
            data, mime = encode_audio(audio, self.rec.sr)
        else:
            data, mime = None, "audio/wav"
        w = AnswerWorker(self.api_key, self.cfg["model"], data, mime,
                         build_system(self.cfg, has_screen=bool(images), has_files=bool(file_parts)),
                         list(self.history[-4:]), self.cfg["fast"], manual,
                         images=images, user_text=user_text, files=file_parts)
        self.worker = w
        self._got = False
        self._busy = tr("busy.think")
        self._t_req = time.perf_counter()
        w.progress.connect(self._on_progress)
        w.done.connect(self._on_done)
        w.skipped.connect(self._update_status)
        w.failed.connect(lambda msg: self.main.notify(f"⚠️ {msg}"))
        w.finished.connect(lambda: self._on_finished(w))
        if manual:
            self.main.notify(tr("note.listening_thinking"))
        w.start()
        self._update_status()

    def _on_progress(self, q, md):
        self._busy = tr("busy.answer")
        self.main.bubble.set_content(q, md or "…", copyable=False)
        self._update_status()

    def _on_done(self, q, md, t_first):
        total = time.perf_counter() - self._t_req
        meta = tr("meta.answer", first=t_first, total=total, model=self.cfg["model"])
        self.main.bubble.set_content(q, md, meta=meta)
        if q or md:
            self.history.append((q or "—", md))
            self.history = self.history[-8:]
        if self.cfg["voice"] and md:
            self.speaker.speak(md)

    def _on_finished(self, w):
        if self.worker is w:
            self.worker = None
        w.deleteLater()
        self._busy = ""
        if self.pending is not None:
            audio, manual, utext = self.pending
            self.pending = None
            self._request(audio, manual, utext)
        self._update_status()

    def _clear_history(self):
        self.history.clear()
        self.main.notify(tr("note.history_cleared"))

    # ------------------------------------------------------------ tts
    def _tts_start(self):
        self.rec.paused = True   # чтобы озвучка не попадала обратно в запись
        self._update_status()

    def _tts_end(self):
        QTimer.singleShot(350, self._unpause)

    def _unpause(self):
        if not self.speaker.speaking:
            self.rec.paused = False
        self._update_status()

    # ------------------------------------------------------------ settings
    def _register_hotkey(self):
        if not IS_WIN:
            return
        bad = [self.cfg[k] for n, k in (("answer", "hotkey"), ("toggle", "hotkey_toggle"))
               if not self.hotkeys.register(n, self.cfg[k])]
        if bad and self.main:
            self.main.notify(tr("note.hotkey_busy", keys=", ".join(bad)))

    def _on_hotkey(self, name):
        if name == "toggle":
            self.toggle_visibility()
        else:
            self.answer_now()

    def toggle_visibility(self):
        if self.main is None:
            return
        if self.main.isVisible() and not self.main.isMinimized():
            self.main.hide()
            self.settings.hide()
        else:
            self.main.showNormal()
            self.main.raise_()

    def _on_pin(self, on):
        self.cfg["pinned"] = on
        self._save()
        self.main.set_on_top(on)
        self.settings.set_on_top(on)

    def _repaint(self):
        for w in (self.main, self.settings, self.keywin):
            if w is None:
                continue
            w.apply_effects()
            for c in w.findChildren(QWidget):
                c.update()

    def _on_setting(self, key, val):
        self.cfg[key] = val
        self._save()
        if key == "listen":
            self.start_listen() if val else self.stop_listen()
        elif key == "mode":
            self.main.set_mode(val)
            self._apply_vad()
            self._update_status()
        elif key == "voice" and not val:
            self.speaker.stop()
        elif key == "opacity":
            T.opacity = val / 100
            self._repaint()
        elif key == "theme":
            T.set(val)
            self.app.setStyleSheet(build_qss())
            self._repaint()
        elif key == "blur":
            T.blur = val
            self._repaint()
        elif key == "hotkey":
            self.main.set_hotkey_text(val)
            self.settings.set_about(val, self.cfg["hotkey_toggle"])
            self._register_hotkey()
            self._update_status()
        elif key == "hotkey_toggle":
            self.main.set_toggle_hotkey_text(val)
            self.settings.set_about(self.cfg["hotkey"], val)
            self._register_hotkey()
        elif key == "hide_capture":
            T.stealth = bool(val)
            for w in (self.main, self.settings, self.keywin):
                w.update_flags()
            self.main.set_toggle_hotkey_text(self.cfg["hotkey_toggle"])
            self._repaint()
            self._update_watcher()
        elif key in ("sensitivity", "silence"):
            self._apply_vad()
        elif key == "ui_lang":
            self._relang()
        elif key in ("see_screen", "screen_monitor", "screen_frames"):
            if key == "see_screen" and val and not screen.available():
                self.main.notify(tr("note.screen_deps"))
            self._update_watcher()
        elif key == "device" and self.rec.running:
            self.start_listen()

    # ------------------------------------------------------------ quit
    def quit(self):
        if self.main is not None:
            self.cfg["pos"] = [self.main.x(), self.main.y()]
        config.save(self.cfg)
        self.speaker.stop()
        self.watcher.stop()
        self.rec.stop()
        self.hotkeys.unregister()
        self.app.quit()
