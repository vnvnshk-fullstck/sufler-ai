"""Windows-специфичное: размытие фона, глобальная горячая клавиша, озвучка."""
import base64
import re
import subprocess
import sys
import threading

from PySide6.QtCore import QObject, Signal, QAbstractNativeEventFilter

IS_WIN = sys.platform == "win32"
if IS_WIN:
    import ctypes
    from ctypes import wintypes


# ---------------------------------------------------------------- blur behind
def set_blur(hwnd, enable):
    if not IS_WIN:
        return

    class ACCENT(ctypes.Structure):
        _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                    ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]

    class WCAD(ctypes.Structure):
        _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p),
                    ("SizeOfData", ctypes.c_size_t)]

    try:
        accent = ACCENT(3 if enable else 0, 0, 0, 0)   # 3 = ACCENT_ENABLE_BLURBEHIND
        data = WCAD(19, ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p), ctypes.sizeof(accent))
        ctypes.windll.user32.SetWindowCompositionAttribute(wintypes.HWND(hwnd), ctypes.byref(data))
        pref = ctypes.c_int(2 if enable else 1)          # DWMWCP_ROUND / DONOTROUND (Win 11)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), 33, ctypes.byref(pref), 4)
    except Exception:
        pass


# ---------------------------------------------------------------- hide from capture
WDA_NONE, WDA_MONITOR, WDA_EXCLUDEFROMCAPTURE = 0x0, 0x1, 0x11


def set_capture_hidden(hwnd, hidden):
    """Скрывает окно из демонстрации/записи экрана (Windows 10 2004+).
    На экране пользователя окно остаётся видимым."""
    if not IS_WIN:
        return False
    try:
        u = ctypes.windll.user32
        u.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
        if not hidden:
            return bool(u.SetWindowDisplayAffinity(hwnd, WDA_NONE))
        if u.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE):
            return True
        # старые версии Windows: в записи будет чёрный прямоугольник вместо окна
        return bool(u.SetWindowDisplayAffinity(hwnd, WDA_MONITOR))
    except Exception:
        return False


import contextlib
import time as _time


@contextlib.contextmanager
def exclude_from_screenshot(hwnds, keep_hidden):
    """На время снимка прячет окна приложения от захвата, потом возвращает как было."""
    if not IS_WIN or not hwnds:
        yield
        return
    for h in hwnds:
        set_capture_hidden(h, True)
    _time.sleep(0.05)   # дать DWM применить изменение до снимка
    try:
        yield
    finally:
        for h in hwnds:
            set_capture_hidden(h, keep_hidden)


# ---------------------------------------------------------------- hotkey
MODS = {"ctrl": 0x2, "alt": 0x1, "shift": 0x4, "win": 0x8}
NAMED_VK = {
    "space": 0x20, "return": 0x0D, "enter": 0x0D, "tab": 0x09, "ins": 0x2D, "insert": 0x2D,
    "del": 0x2E, "delete": 0x2E, "home": 0x24, "end": 0x23, "pgup": 0x21, "pgdown": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "backspace": 0x08,
    "`": 0xC0, "-": 0xBD, "=": 0xBB, "[": 0xDB, "]": 0xDD, ";": 0xBA, "'": 0xDE,
    ",": 0xBC, ".": 0xBE, "/": 0xBF, "\\": 0xDC, "pause": 0x13, "print": 0x2C,
}


def parse_hotkey(text):
    mods, vk = 0, None
    for tok in [t.strip() for t in (text or "").split("+") if t.strip()]:
        low = tok.lower()
        if low in MODS:
            mods |= MODS[low]
        elif len(tok) == 1 and tok.isalnum() and tok.isascii():
            vk = ord(tok.upper())
        elif re.fullmatch(r"f\d{1,2}", low) and 1 <= int(low[1:]) <= 24:
            vk = 0x6F + int(low[1:])
        elif low in NAMED_VK:
            vk = NAMED_VK[low]
    return mods, vk


class _Filter(QAbstractNativeEventFilter):
    def __init__(self, cb, ids):
        super().__init__()
        self.cb = cb
        self.ids = ids

    def nativeEventFilter(self, event_type, message):
        try:
            et = bytes(event_type.data()) if hasattr(event_type, "data") else bytes(event_type)
            if et == b"windows_generic_MSG":
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x0312 and msg.wParam in self.ids:   # WM_HOTKEY
                    self.cb(self.ids[msg.wParam])
                    return True, 0
        except Exception:
            pass
        return False, 0


class HotkeyManager(QObject):
    """Глобальные горячие клавиши через WinAPI RegisterHotKey (работают в любой раскладке)."""
    triggered = Signal(str)
    IDS = {"answer": 0xB00B, "toggle": 0xB00C}

    def __init__(self, app):
        super().__init__()
        self.registered = set()
        if IS_WIN:
            self._filter = _Filter(self.triggered.emit, {v: k for k, v in self.IDS.items()})
            app.installNativeEventFilter(self._filter)

    def register(self, name, combo):
        self.unregister(name)
        if not IS_WIN:
            return False
        mods, vk = parse_hotkey(combo)
        if vk is None:
            return False
        if ctypes.windll.user32.RegisterHotKey(None, self.IDS[name], mods | 0x4000, vk):
            self.registered.add(name)
            return True
        return False

    def unregister(self, name=None):
        for n in ([name] if name else list(self.registered)):
            if IS_WIN and n in self.registered:
                ctypes.windll.user32.UnregisterHotKey(None, self.IDS[n])
            self.registered.discard(n)


# ---------------------------------------------------------------- TTS
def strip_md(t):
    t = re.sub(r"```.*?```", " ", t, flags=re.S)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"[*_`#>|]+", "", t)
    t = re.sub(r"^\s*[-+]\s+", "", t, flags=re.M)
    return re.sub(r"\s+", " ", t).strip()


PS = r"""
Add-Type -AssemblyName System.Speech
$t = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{B64}'))
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object {{ $_.Enabled -and $_.VoiceInfo.Culture.Name -like '{LANG}*' }} | Select-Object -First 1
if ($v) {{ $s.SelectVoice($v.VoiceInfo.Name) }}
$s.Rate = 1
$s.Speak($t)
"""


class Speaker(QObject):
    """Озвучка ответа встроенным синтезатором Windows (без доп. библиотек)."""
    started = Signal()
    finished = Signal()

    def __init__(self):
        super().__init__()
        self.proc = None
        self.speaking = False

    def speak(self, md):
        if not IS_WIN:
            return
        self.stop()
        text = strip_md(md)[:1500]
        if not text:
            return
        if re.search(r"[іїєґІЇЄҐ]", text):
            lang = "uk"
        elif re.search(r"[а-яА-ЯёЁ]", text):
            lang = "ru"
        else:
            lang = "en"
        script = PS.format(B64=base64.b64encode(text.encode("utf-8")).decode(), LANG=lang)
        enc = base64.b64encode(script.encode("utf-16-le")).decode()
        try:
            proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                 "-EncodedCommand", enc], creationflags=0x08000000)
        except Exception:
            return
        self.proc = proc
        self.speaking = True
        self.started.emit()

        def wait():
            proc.wait()
            if self.proc is proc:
                self.proc = None
                self.speaking = False
                self.finished.emit()

        threading.Thread(target=wait, daemon=True).start()

    def stop(self):
        proc, self.proc = self.proc, None
        if proc and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        if self.speaking:
            self.speaking = False
            self.finished.emit()
