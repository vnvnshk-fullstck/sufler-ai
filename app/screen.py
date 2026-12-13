"""Снимок экрана для анализа Gemini.

ScreenWatcher в фоне периодически снимает экран и хранит последние кадры,
чтобы модель «видела», что происходило на экране последние секунды.
Окно приложения из снимков исключается, одинаковые кадры не дублируются.
"""
import io
import threading
import time
from collections import deque

try:
    import mss
except Exception:  # pragma: no cover
    mss = None

try:
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None

from .system import exclude_from_screenshot
from .i18n import tr


def available():
    return mss is not None and Image is not None


def list_monitors():
    """[(index, подпись)]. 1 — основной, 0 — все вместе, 2.. — остальные."""
    primary = [(1, tr("mon.primary"))]
    if mss is None:
        return primary
    try:
        with mss.mss() as s:
            mons = s.monitors
    except Exception:
        return primary
    out = list(primary)
    if len(mons) > 2:
        out.append((0, tr("mon.all")))
        for i in range(1, len(mons)):
            m = mons[i]
            out.append((i, tr("mon.n", i=i, w=m["width"], h=m["height"])))
    return out


def _capture(monitor, max_w=1366):
    with mss.mss() as s:
        mons = s.monitors
        idx = monitor if 0 <= monitor < len(mons) else 1
        shot = s.grab(mons[idx])
    img = Image.frombytes("RGB", shot.size, shot.rgb)
    if img.width > max_w:
        h = max(1, int(img.height * max_w / img.width))
        img = img.resize((max_w, h), Image.LANCZOS)
    return img


def _to_jpeg(img, quality=72):
    bio = io.BytesIO()
    img.convert("RGB").save(bio, "JPEG", quality=quality)
    return bio.getvalue()


def _signature(img):
    """Маленькая ч/б версия для сравнения кадров между собой."""
    small = img.convert("L").resize((48, 27), Image.BILINEAR)
    return bytes(small.tobytes())


def _diff(a, b):
    if a is None or b is None or len(a) != len(b):
        return 255.0
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def grab(monitor=1, max_w=1366, quality=72):
    """Разовый снимок (bytes, mime)."""
    if not available():
        raise RuntimeError("снимок экрана недоступен (нужны пакеты mss и Pillow)")
    return _to_jpeg(_capture(monitor, max_w), quality), "image/jpeg"


class ScreenWatcher:
    SAME_THRESHOLD = 2.5   # средняя разница кадров, ниже которой они считаются одинаковыми

    def __init__(self):
        self.enabled = False
        self.monitor = 1
        self.interval = 1.5
        self.max_frames = 3
        self.hwnds = []            # окна приложения, которые не должны попасть в кадр
        self.keep_hidden = False   # вернуть окнам режим «скрыто от захвата» после снимка
        self._frames = deque(maxlen=6)
        self._last_sig = None
        self._lock = threading.Lock()
        self._thread = None
        self._run = False

    def start(self):
        if not available() or self._run:
            return
        self._run = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._run = False
        self.clear()

    def clear(self):
        with self._lock:
            self._frames.clear()
        self._last_sig = None

    def set_enabled(self, on):
        if self.enabled and not on:
            self.clear()
        self.enabled = on

    def _loop(self):
        while self._run:
            t0 = time.monotonic()
            if self.enabled:
                try:
                    self._tick()
                except Exception:
                    pass
            time.sleep(max(0.25, self.interval - (time.monotonic() - t0)))

    def _tick(self):
        with exclude_from_screenshot(list(self.hwnds), self.keep_hidden):
            img = _capture(self.monitor)
        sig = _signature(img)
        if _diff(sig, self._last_sig) < self.SAME_THRESHOLD:
            return   # экран почти не изменился — не копим одинаковые кадры
        self._last_sig = sig
        with self._lock:
            self._frames.append(_to_jpeg(img))

    def recent(self, n=None):
        """Последние кадры (старые → свежие). Если буфер пуст — снимает один прямо сейчас."""
        n = n or self.max_frames
        with self._lock:
            frames = list(self._frames)[-n:]
        if frames:
            return frames
        if not self.enabled:
            return []
        try:
            with exclude_from_screenshot(list(self.hwnds), self.keep_hidden):
                img = _capture(self.monitor)
            jpeg = _to_jpeg(img)
            self._last_sig = _signature(img)
            with self._lock:
                self._frames.append(jpeg)
            return [jpeg]
        except Exception:
            return []
