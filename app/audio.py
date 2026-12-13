"""Захват исходящего (системного) звука через WASAPI loopback + детектор речи."""
import io
import threading
import time
import wave

import numpy as np

try:
    import pyaudiowpatch as pyaudio  # Windows: pip install PyAudioWPatch
except Exception:  # pragma: no cover
    pyaudio = None

TARGET_SR = 16000


class Vad:
    """Детектор речи: режет звук на фразы по паузам.
    Подстраивается под фоновый шум/музыку и ищет паузу относительно громкости
    самой речи — поэтому фраза отправляется сразу, как человек замолчал."""

    def __init__(self):
        self.enabled = True
        self.sensitivity = 0.55     # 0..1
        self.silence_sec = 0.7      # пауза, после которой фраза считается законченной
        self.min_speech = 0.4       # минимум «громкого» звука в фразе, сек
        self.max_seg = 15.0         # принудительно режем длинные фрагменты
        self.preroll = 0.3
        self.tail = 0.2             # сколько тишины оставить в конце фразы
        self.reset(48000)

    def reset(self, sr):
        self.sr = sr
        self.in_speech = False
        self.start = 0
        self.speech = 0
        self.silence = 0
        self.noise = 0.001          # уровень фона
        self.voice = 0.0            # типичная громкость текущей речи

    @property
    def threshold(self):
        base = 0.002 + (1.0 - self.sensitivity) * 0.03
        return max(base, self.noise * 3.0)

    def _track_noise(self, rms):
        # фон: быстро опускается, медленно поднимается (постоянный гул/музыка
        # через несколько секунд перестаёт считаться речью)
        if rms < self.noise:
            self.noise = 0.6 * self.noise + 0.4 * rms
        else:
            self.noise = min(rms, self.noise * 1.015 + 1e-6)
        self.noise = max(self.noise, 0.0003)

    def feed(self, rms, n, pos_end):
        self._track_noise(rms)
        if not self.enabled:
            self.in_speech = False
            return None
        pos_start = pos_end - n
        thr = self.threshold
        if not self.in_speech:
            if rms > thr:
                self.in_speech = True
                self.start = max(0, pos_start - int(self.preroll * self.sr))
                self.speech = n
                self.silence = 0
                self.voice = rms
            return None
        # во время речи «тихо» = заметно тише самой речи, даже если фон не нулевой
        quiet = rms < max(thr, self.voice * 0.25)
        if quiet:
            self.silence += n
        else:
            self.speech += n
            self.silence = 0
            self.voice = 0.85 * self.voice + 0.15 * rms
        if self.silence >= self.silence_sec * self.sr or (pos_end - self.start) >= self.max_seg * self.sr:
            self.in_speech = False
            if self.speech >= self.min_speech * self.sr:
                # хвост тишины не отправляем — меньше аудио, быстрее ответ
                end = pos_end - max(0, self.silence - int(self.tail * self.sr))
                return (self.start, end)
        return None

    def speech_seconds(self, pos_end):
        return (pos_end - self.start) / self.sr if self.in_speech else 0.0

    def force(self, pos_end):
        if self.in_speech:
            self.in_speech = False
            return (self.start, pos_end)
        return None


class LoopbackRecorder:
    CHUNK_SEC = 0.05

    def __init__(self, max_seconds=150):
        self.max_seconds = max_seconds
        self.sr = None
        self.channels = 2
        self.buf = None
        self.total = 0
        self.lock = threading.RLock()
        self.pa = None
        self.stream = None
        self.running = False
        self.paused = False
        self.on_level = None
        self.on_segment = None
        self.vad = Vad()
        self._last = 0.0
        self.device_name = ""

    # ------------------------------------------------------------ devices
    @staticmethod
    def available():
        return pyaudio is not None

    @staticmethod
    def list_devices():
        if pyaudio is None:
            return []
        p = pyaudio.PyAudio()
        try:
            return [(d["index"], d["name"].replace(" [Loopback]", ""))
                    for d in p.get_loopback_device_info_generator()]
        except Exception:
            return []
        finally:
            p.terminate()

    def _find_device(self, index):
        if index is not None:
            try:
                d = self.pa.get_device_info_by_index(index)
                if d.get("isLoopbackDevice"):
                    return d
            except Exception:
                pass
        try:
            return self.pa.get_default_wasapi_loopback()
        except Exception:
            pass
        wasapi = self.pa.get_host_api_info_by_type(pyaudio.paWASAPI)
        spk = self.pa.get_device_info_by_index(wasapi["defaultOutputDevice"])
        if spk.get("isLoopbackDevice"):
            return spk
        for lb in self.pa.get_loopback_device_info_generator():
            if spk["name"] in lb["name"]:
                return lb
        raise RuntimeError("не найдено устройство вывода звука (WASAPI loopback)")

    # ------------------------------------------------------------ control
    def start(self, device_index=None):
        if pyaudio is None:
            raise RuntimeError("захват звука работает только в Windows (нужен пакет PyAudioWPatch)")
        self.stop()
        self.pa = pyaudio.PyAudio()
        try:
            dev = self._find_device(device_index)
            self.channels = max(1, int(dev["maxInputChannels"]))
            self.sr = int(dev["defaultSampleRate"])
            with self.lock:
                self.buf = np.zeros(self.sr * self.max_seconds, np.float32)
                self.total = 0
                self.vad.reset(self.sr)
            self.stream = self.pa.open(
                format=pyaudio.paInt16, channels=self.channels, rate=self.sr, input=True,
                input_device_index=dev["index"], frames_per_buffer=int(self.sr * self.CHUNK_SEC),
                stream_callback=self._cb)
        except Exception:
            self.stop()
            raise
        self.device_name = dev["name"].replace(" [Loopback]", "")
        self.running = True
        self._last = time.monotonic()
        threading.Thread(target=self._watchdog, daemon=True).start()
        return self.device_name

    def stop(self):
        self.running = False
        try:
            if self.stream is not None:
                self.stream.stop_stream()
                self.stream.close()
        except Exception:
            pass
        self.stream = None
        try:
            if self.pa is not None:
                self.pa.terminate()
        except Exception:
            pass
        self.pa = None
        if self.on_level:
            self.on_level(0.0)

    # ------------------------------------------------------------ data
    def _cb(self, in_data, frame_count, time_info, status):
        x = np.frombuffer(in_data, np.int16).astype(np.float32) / 32768.0
        if self.channels > 1:
            x = x[: (len(x) // self.channels) * self.channels].reshape(-1, self.channels).mean(axis=1)
        self._last = time.monotonic()
        self._push(x)
        return (None, pyaudio.paContinue)

    def _watchdog(self):
        # WASAPI loopback молчит, когда ничего не играет — досыпаем тишину,
        # чтобы детектор пауз срабатывал.
        while self.running:
            time.sleep(self.CHUNK_SEC)
            if self.running and time.monotonic() - self._last > 0.12:
                self._push(np.zeros(int(self.sr * self.CHUNK_SEC), np.float32))

    def _push(self, x):
        if self.paused:
            x = np.zeros_like(x)
        seg = None
        with self.lock:
            if self.buf is None:
                return
            N = len(self.buf)
            n = len(x)
            if n >= N:
                x, n = x[-N:], N
            s = self.total % N
            e = s + n
            if e <= N:
                self.buf[s:e] = x
            else:
                k = N - s
                self.buf[s:] = x[:k]
                self.buf[: n - k] = x[k:]
            self.total += n
            rms = float(np.sqrt(np.mean(x * x))) if n else 0.0
            seg = self.vad.feed(rms, n, self.total)
        if self.on_level:
            self.on_level(rms)
        if seg and self.on_segment:
            self.on_segment(*seg)

    def get_range(self, a, b):
        with self.lock:
            if self.buf is None:
                return np.zeros(0, np.float32)
            N = len(self.buf)
            a = max(a, self.total - N, 0)
            b = min(b, self.total)
            if b <= a:
                return np.zeros(0, np.float32)
            return self.buf[np.arange(a, b) % N].copy()

    def get_last(self, seconds):
        with self.lock:
            b = self.total
        return self.get_range(b - int(seconds * (self.sr or TARGET_SR)), b)

    def force_segment(self):
        with self.lock:
            return self.vad.force(self.total)


try:
    import lameenc  # необязательно: сжимает звук в ~8 раз → быстрее загрузка
except Exception:  # pragma: no cover
    lameenc = None


def encode_audio(samples, sr):
    """Возвращает (байты, mime). MP3, если доступен lameenc, иначе WAV."""
    wav = to_wav(samples, sr)
    if lameenc is not None:
        try:
            pcm = wav[44:]
            enc = lameenc.Encoder()
            enc.set_bit_rate(32)
            enc.set_in_sample_rate(TARGET_SR)
            enc.set_channels(1)
            enc.set_quality(7)
            return bytes(enc.encode(pcm) + enc.flush()), "audio/mp3"
        except Exception:
            pass
    return wav, "audio/wav"


def to_wav(samples, sr, target=TARGET_SR):
    x = np.asarray(samples, np.float32)
    if sr and sr != target and len(x) > 1:
        k = max(1, int(round(sr / target)))
        if k > 1:  # простой антиалиасинг
            x = np.convolve(x, np.ones(k, np.float32) / k, mode="same")
        n_out = max(1, int(len(x) * target / sr))
        x = np.interp(np.linspace(0, len(x) - 1, n_out), np.arange(len(x)), x).astype(np.float32)
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    if 0 < peak < 0.5:
        x = x * min(8.0, 0.9 / peak)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    bio = io.BytesIO()
    with wave.open(bio, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(target)
        w.writeframes(pcm.tobytes())
    return bio.getvalue()
