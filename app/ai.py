"""Работа с Gemini API (google-genai)."""
import re

from PySide6.QtCore import QThread, Signal

from .i18n import tr

try:
    from google import genai
    from google.genai import types
except Exception:  # pragma: no cover
    genai = None
    types = None

PREFERRED = [
    "gemini-3.5-flash", "gemini-3-flash-preview", "gemini-2.5-flash",
    "gemini-3.5-flash-lite", "gemini-2.5-flash-lite",
]

FALLBACK_MODELS = [
    ("gemini-2.5-flash", "Gemini 2.5 Flash"),
    ("gemini-2.5-flash-lite", "Gemini 2.5 Flash-Lite"),
    ("gemini-2.5-pro", "Gemini 2.5 Pro"),
    ("gemini-3.5-flash", "Gemini 3.5 Flash"),
    ("gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite"),
    ("gemini-3.1-pro-preview", "Gemini 3.1 Pro Preview"),
]

SKIP = ("tts", "image", "embedding", "live", "native-audio", "aqa", "imagen", "veo",
        "robotics", "omni", "learnlm", "computer-use", "transcribe", "translate", "dialog")

NOQ = "NO_QUESTION"

BASE_SYSTEM = """You are Sufler AI, an assistant that runs on top of the screen. You receive a \
recording of the computer's system audio (a call, a video, a lecture, a podcast, etc.). \
Your job is to catch the question that was asked and immediately give a useful, accurate answer.
{screen}
Answer strictly in this format:
Q: <the question that was asked, one short line>
---
<answer in Markdown>

{length}
{language}"""

LENGTHS = {

    "short": "Answer briefly and to the point: 1-5 sentences or a short list. No preamble.",
    "long": "Answer thoroughly and in a structured way (bullets, examples), but without filler.",
}
LANGS = {
    "auto": "Answer in the same language the question was asked in.",
    "ru": "Answer in Russian.",
    "uk": "Answer in Ukrainian (українською).",
    "en": "Answer in English.",
}

AUTO_INSTR = ("Analyze the audio (and the screenshot, if present). If there is no question or request "
              "worth answering (music, noise, ordinary talk with no question), "
              "reply with a single word: NO_QUESTION")
TEXT_INSTR = ("Answer the user's request below. Use the attached files and screenshots if they are "
              "relevant to the request. In the Q: line restate the request briefly.")
MANUAL_INSTR = ("The user explicitly asked for an answer. Find the last question in the audio and answer it. "
                "If there is no clear question, in the Q: line briefly describe the topic and give useful info.")


SCREEN_NOTE = ("\nAlong with the audio you receive the user's recent screenshots "
               "(in order; the last one is the most recent, taken when the question was asked). "
               "If the question is about what is on screen (code, text, a window, a task in the image, "
               "what is here, solve this, translate, what changed), answer using the screenshots. "
               "If it is not about the screen, just ignore them.\n")


FILES_NOTE = ("\nThe user attached files to the request. If the question is about them "
              "(what is in this file, check, translate, explain the code, fix), "
              "rely on their contents.\n")


def build_system(cfg, has_screen=False, has_files=False):
    s = BASE_SYSTEM.format(length=LENGTHS.get(cfg.get("length"), LENGTHS["short"]),
                           language=LANGS.get(cfg.get("language"), LANGS["auto"]),
                           screen=(SCREEN_NOTE if has_screen else "") + (FILES_NOTE if has_files else ""))
    extra = (cfg.get("system_prompt") or "").strip()
    if extra:
        s += "\n\nAdditional user instructions:\n" + extra
    return s


def friendly_error(e):
    s = str(e)
    low = s.lower()
    if "api_key_invalid" in low or "api key not valid" in low or "invalid api key" in low:
        return tr("err.key")
    if "resource_exhausted" in low or "429" in s:
        return tr("err.quota")
    if "permission_denied" in low or "403" in s:
        return tr("err.denied")
    if "not_found" in low or "404" in s:
        return tr("err.model")
    if any(k in low for k in ("getaddrinfo", "connection", "timed out", "timeout", "ssl")):
        return tr("err.network")
    return s[:300]


def _rank(name):
    if name in PREFERRED:
        return (0, PREFERRED.index(name), "")
    return (1, 0, "".join(chr(255 - ord(ch)) if ord(ch) < 255 else ch for ch in name))


_clients = {}


def get_client(api_key):
    """Один клиент на ключ: HTTPS-соединение переиспользуется — минус 0.2–0.5 с на каждый ответ."""
    c = _clients.get(api_key)
    if c is None:
        try:
            c = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=30000))
        except Exception:
            c = genai.Client(api_key=api_key)
        _clients.clear()
        _clients[api_key] = c
    return c


def list_models(api_key):
    if genai is None:
        raise RuntimeError("google-genai package is not installed")
    client = get_client(api_key)
    out, seen = [], set()
    for m in client.models.list():
        name = (m.name or "").split("/")[-1]
        if not name.startswith("gemini") or name in seen:
            continue
        actions = getattr(m, "supported_actions", None) or []
        if actions and "generateContent" not in actions:
            continue
        if any(k in name for k in SKIP):
            continue
        seen.add(name)
        out.append((name, m.display_name or name))
    out.sort(key=lambda x: _rank(x[0]))
    return out


def _thinking(model, mode):
    """mode: 'min' — минимум размышлений (быстрее всего), 'low' — запасной вариант."""
    if types is None or mode is None:
        return None
    m = model.lower()
    levels = getattr(types, "ThinkingLevel", None)
    try:
        if "2.5" in m:
            return types.ThinkingConfig(thinking_budget=128 if "pro" in m else 0)
        if re.search(r"gemini-[3-9]", m):
            name = "MINIMAL" if (mode == "min" and "pro" not in m) else "LOW"
            level = getattr(levels, name, name.lower()) if levels else name.lower()
            return types.ThinkingConfig(thinking_level=level)
    except Exception:
        return None
    return None


_Q = r"(?:\*\*)?\s*(?:Q|Вопрос|Питання|Question)\s*(?:\*\*)?\s*[:：]\s*(?:\*\*)?"
HEAD_RE = re.compile(r"^\s*" + _Q + r"\s*(.*?)\s*\n\s*-{3,}\s*\n?(.*)$", re.S | re.I)
QSTART_RE = re.compile(r"^\s*" + _Q, re.I)


def parse(buf, final):
    s = buf.lstrip()
    if not s:
        return "wait", "", ""
    if s.upper().startswith(NOQ):
        return "skip", "", ""
    if not final and (len(s) < 4 or (len(s) < len(NOQ) and NOQ.startswith(s.upper()))):
        return "wait", "", ""
    m = HEAD_RE.match(s)
    if m:
        ans = m.group(2).lstrip()
        if ans.upper().startswith(NOQ):
            return "skip", "", ""
        return "ok", m.group(1).strip(), ans
    if QSTART_RE.match(s):
        first, _, rest = s.partition("\n")
        q = QSTART_RE.sub("", first).strip()
        if final:
            return "ok", q, rest.strip().lstrip("-").strip()
        return "q", q, ""
    return "ok", "", s


class ValidateWorker(QThread):
    ok = Signal(list)
    fail = Signal(str)

    def __init__(self, key):
        super().__init__()
        self.key = key

    def run(self):
        try:
            models = list_models(self.key)
            self.ok.emit(models or list(FALLBACK_MODELS))
        except Exception as e:
            self.fail.emit(friendly_error(e))


class AnswerWorker(QThread):
    progress = Signal(str, str)   # вопрос, ответ (частичный)
    done = Signal(str, str, float)  # вопрос, ответ, секунд до первых слов
    skipped = Signal()
    failed = Signal(str)

    def __init__(self, key, model, audio, mime, system, history, fast, manual,
                 images=None, image_mime="image/jpeg", user_text="", files=None):
        super().__init__()
        self.key, self.model, self.audio, self.mime = key, model, audio, mime
        self.images = images or []
        self.image_mime = image_mime
        self.user_text = (user_text or "").strip()
        self.files = files or []   # [(bytes, mime, name)]
        self.t_first = 0.0
        self.system, self.history = system, history
        self.fast, self.manual = fast, manual

    def run(self):
        import time
        self._t0 = time.perf_counter()
        modes = ["min", "low", None] if self.fast else [None]
        err = None
        for mode in modes:
            try:
                self._run(mode)
                return
            except Exception as e:
                err = e
                if "think" not in str(e).lower():
                    break
        self.failed.emit(friendly_error(err))

    def _run(self, mode):
        client = get_client(self.key)
        kw = dict(system_instruction=self.system, temperature=0.4)
        tc = _thinking(self.model, mode)
        if tc is not None:
            kw["thinking_config"] = tc
        config = types.GenerateContentConfig(**kw)

        contents = []
        for q, a in self.history:
            contents.append(types.Content(role="user", parts=[types.Part.from_text(text=f"(аудио) {q}")]))
            contents.append(types.Content(role="model", parts=[types.Part.from_text(text=f"Q: {q}\n---\n{a}")]))
        if self.user_text:
            instr = TEXT_INSTR
        elif self.manual:
            instr = MANUAL_INSTR
        else:
            instr = AUTO_INSTR
        parts = [types.Part.from_text(text=instr)]
        for data, fmime, fname in self.files:
            parts.append(types.Part.from_text(text=f"Файл «{fname}»:"))
            parts.append(types.Part.from_bytes(data=data, mime_type=fmime))
        for i, img in enumerate(self.images):
            if len(self.images) > 1:
                tag = "последний кадр (сейчас):" if i == len(self.images) - 1 else f"кадр {i + 1}:"
                parts.append(types.Part.from_text(text=tag))
            parts.append(types.Part.from_bytes(data=img, mime_type=self.image_mime))
        if self.audio is not None:
            parts.append(types.Part.from_bytes(data=self.audio, mime_type=self.mime))
        if self.user_text:
            parts.append(types.Part.from_text(text="Запрос пользователя: " + self.user_text))
        contents.append(types.Content(role="user", parts=parts))

        buf = ""
        for chunk in client.models.generate_content_stream(model=self.model, contents=contents, config=config):
            buf += self._text(chunk)
            state, q, ans = parse(buf, False)
            if state in ("ok", "q"):
                if not self.t_first:
                    import time
                    self.t_first = time.perf_counter() - self._t0
                self.progress.emit(q, ans)

        state, q, ans = parse(buf, True)
        if state == "skip" or not buf.strip():
            if self.user_text:
                self.done.emit(self.user_text, buf.strip() or "…", self.t_first)
            elif self.manual:
                self.done.emit("", tr("answer.no_question"), self.t_first)
            else:
                self.skipped.emit()
            return
        if not self.t_first:
            import time
            self.t_first = time.perf_counter() - self._t0
        self.done.emit(q, ans.strip(), self.t_first)

    @staticmethod
    def _text(chunk):
        t = ""
        try:
            cands = chunk.candidates or []
            if cands and cands[0].content and cands[0].content.parts:
                for part in cands[0].content.parts:
                    if getattr(part, "text", None) and not getattr(part, "thought", False):
                        t += part.text
                return t
        except Exception:
            pass
        try:
            return chunk.text or ""
        except Exception:
            return ""
