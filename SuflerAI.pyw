"""Запуск Sufler AI без консоли.

Первый запуск: показывает окно загрузки и тихо ставит зависимости в .venv.
Следующие запуски: сразу открывает приложение.
"""
import hashlib
import os
import queue
import re
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import config as _config, i18n
from app.i18n import tr

ROOT = os.path.dirname(os.path.abspath(__file__))
VENV = os.path.join(ROOT, ".venv")
PY = os.path.join(VENV, "Scripts", "python.exe")
PYW = os.path.join(VENV, "Scripts", "pythonw.exe")
REQ = os.path.join(ROOT, "requirements.txt")
STAMP = os.path.join(VENV, ".installed")
LOG = os.path.join(ROOT, "install.log")
ASSETS = os.path.join(ROOT, "app", "assets")
NO_WINDOW = 0x08000000 if os.name == "nt" else 0

BG = "#121218"
PANEL = "#16161E"
BORDER = "#2A2A36"
TEXT = "#EDEDF3"
SUB = "#9C9CAB"
TRACK = "#262632"
A1 = (79, 123, 255)
A2 = (168, 85, 247)
KEY = "#010203"   # цвет-«дырка» для скруглённых углов


def req_hash():
    try:
        with open(REQ, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def is_ready():
    if not os.path.exists(PYW):
        return False
    try:
        with open(STAMP, "r", encoding="utf-8") as f:
            return f.read().strip() == req_hash()
    except OSError:
        return False


def launch_app():
    exe = PYW if os.path.exists(PYW) else PY
    subprocess.Popen([exe, os.path.join(ROOT, "main.py")], cwd=ROOT,
                     creationflags=NO_WINDOW | 0x00000008)  # DETACHED_PROCESS


def base_python():
    """python.exe рядом с pythonw.exe, которым нас запустили."""
    d = os.path.dirname(sys.executable)
    for name in ("python.exe", "python"):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return sys.executable


# ====================================================================== installer
class Installer(threading.Thread):
    """Ставит зависимости, отправляя в очередь (прогресс 0..1, статус, деталь)."""

    EXPECTED = 28   # примерное число пакетов (для полоски прогресса)

    def __init__(self, q):
        super().__init__(daemon=True)
        self.q = q

    def post(self, p, status=None, detail=None):
        self.q.put(("progress", p, status, detail))

    def run(self):
        log = open(LOG, "w", encoding="utf-8", errors="replace")
        try:
            if not os.path.exists(PY):
                self.post(0.03, tr("load.creating"), tr("load.creating_sub"))
                r = subprocess.run([base_python(), "-m", "venv", VENV], stdout=log,
                                   stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
                if r.returncode != 0 or not os.path.exists(PY):
                    raise RuntimeError(tr("load.err_env"))
            self.post(0.10, tr("load.downloading"), tr("load.downloading_sub"))
            self._pip(["-r", REQ], 0.10, 0.93, log, required=True)
            self.post(0.94, tr("load.almost"), tr("load.almost_sub"))
            self._pip(["lameenc"], 0.94, 0.98, log, required=False)
            with open(STAMP, "w", encoding="utf-8") as f:
                f.write(req_hash())
            self.post(1.0, tr("load.done"), "")
            self.q.put(("done",))
        except Exception as e:
            self.q.put(("error", str(e)))
        finally:
            log.close()

    def _pip(self, args, p0, p1, log, required):
        cmd = [PY, "-m", "pip", "install", "--disable-pip-version-check",
               "--no-input", "--progress-bar", "off"] + args
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                creationflags=NO_WINDOW, text=True, encoding="utf-8",
                                errors="replace", bufsize=1)
        seen = 0
        for line in proc.stdout:
            log.write(line)
            log.flush()
            s = line.strip()
            m = re.match(r"(Collecting|Downloading|Using cached)\s+([A-Za-z0-9_.\-]+)", s)
            if m and m.group(1) == "Collecting":
                seen += 1
                name = re.split(r"[<>=!~\[;(]", m.group(2))[0]
                frac = min(1.0, seen / self.EXPECTED) * 0.8
                self.post(p0 + (p1 - p0) * frac, tr("load.downloading"), name)
            elif m and m.group(1) == "Downloading":
                size = re.search(r"\(([\d.]+ [kMG]B)\)", s)
                name = m.group(2).split("-")[0]
                self.post(None, None, f"{name}  {size.group(1) if size else ''}".strip())
            elif s.startswith("Installing collected packages"):
                self.post(p0 + (p1 - p0) * 0.85, tr("load.installing"), tr("load.installing_sub"))
            elif s.startswith("Successfully installed"):
                self.post(p1, None, None)
        proc.wait()
        if proc.returncode != 0 and required:
            raise RuntimeError(tr("load.err_deps"))


# ====================================================================== window
def run_window():
    import tkinter as tk

    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SuflerAI.Setup")
        except Exception:
            pass

    root = tk.Tk()
    S = max(1.0, root.winfo_fpixels("1i") / 96.0)
    W, H = int(440 * S), int(290 * S)
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg=KEY)
    rounded = False
    if os.name == "nt":
        try:
            root.attributes("-transparentcolor", KEY)
            rounded = True
        except Exception:
            pass
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"{W}x{H}+{(sw - W) // 2}+{(sh - H) // 2}")
    try:
        root.iconbitmap(os.path.join(ASSETS, "logo.ico"))
    except Exception:
        pass

    cv = tk.Canvas(root, width=W, height=H, bg=KEY if rounded else PANEL,
                   highlightthickness=0, bd=0)
    cv.pack(fill="both", expand=True)

    def rrect(x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return cv.create_polygon(pts, smooth=True, splinesteps=24, **kw)

    rrect(1, 1, W - 2, H - 2, int(22 * S), fill=PANEL, outline=BORDER)

    # логотип
    size = min((64, 80, 96, 128), key=lambda s: abs(s - 72 * S))
    try:
        logo = tk.PhotoImage(file=os.path.join(ASSETS, f"logo_{size}.png"))
        cv.create_image(W // 2, int(78 * S), image=logo)
        root._logo = logo
    except Exception:
        pass

    font = "Segoe UI" if os.name == "nt" else "DejaVu Sans"
    cv.create_text(W // 2, int(140 * S), text="Sufler AI", fill=TEXT,
                   font=(font, 16, "bold"))
    status = cv.create_text(W // 2, int(172 * S), text=tr("load.prep"), fill=SUB,
                            font=(font, 10))
    bx1, bx2, by = int(48 * S), W - int(48 * S), int(206 * S)
    bh = max(4, int(5 * S))
    cv.create_line(bx1, by, bx2, by, fill=TRACK, width=bh, capstyle="round")
    detail = cv.create_text(W // 2, int(234 * S), text="", fill="#6E6E7D", font=(font, 9))
    pct = cv.create_text(bx2, int(234 * S), text="", fill="#6E6E7D", font=(font, 9), anchor="e")
    hint = cv.create_text(W // 2, int(264 * S),
                          text=tr("load.hint"),
                          fill="#55556A", font=(font, 8))

    # перетаскивание окна
    drag = {}
    cv.bind("<ButtonPress-1>", lambda e: drag.update(x=e.x, y=e.y))
    cv.bind("<B1-Motion>", lambda e: root.geometry(
        f"+{root.winfo_x() + e.x - drag['x']}+{root.winfo_y() + e.y - drag['y']}"))

    state = {"target": 0.0, "shown": 0.0, "t0": time.time(), "done": False, "error": False}

    def color(t):
        return "#%02x%02x%02x" % tuple(int(a + (b - a) * t) for a, b in zip(A1, A2))

    def draw_bar(frac):
        cv.delete("bar")
        x_end = bx1 + (bx2 - bx1) * frac
        if x_end <= bx1 + 1:
            return
        steps = 40
        seg = (x_end - bx1) / steps
        for i in range(steps):
            xa = bx1 + seg * i
            cv.create_line(xa, by, xa + seg + 1, by, fill=color(i / steps * frac + 0.0),
                           width=bh, capstyle="round" if i in (0, steps - 1) else "butt", tags="bar")
        # блик, бегущий по полоске
        if not state["done"]:
            t = (time.time() * 0.6) % 1.0
            x = bx1 + (x_end - bx1) * t
            cv.create_line(max(bx1, x - 18 * S), by, min(x_end, x + 18 * S), by,
                           fill="#C9B8FF", width=max(2, bh - 2), tags="bar")

    q = queue.Queue()

    def show_error(msg):
        state["error"] = True
        cv.itemconfig(status, text=tr("load.err_title"), fill="#FF6E6E")
        cv.itemconfig(detail, text=msg)
        cv.itemconfig(pct, text="")
        cv.itemconfig(hint, text="")
        mk_button(tr("load.retry"), W // 2 - int(80 * S), retry)
        mk_button(tr("load.open_log"), W // 2 + int(80 * S),
                  lambda: os.startfile(LOG) if os.name == "nt" else None)
        mk_button("✕", W - int(24 * S), root.destroy, small=True, y=int(24 * S))

    def mk_button(text, x, cmd, small=False, y=None):
        y = y or int(264 * S)
        w = int((14 if small else 64) * S)
        h = int((12 if small else 14) * S)
        tag = f"btn_{text}"
        rrect(x - w, y - h, x + w, y + h, int(10 * S), fill="#22222C", outline=BORDER, tags=(tag, "btn"))
        cv.create_text(x, y, text=text, fill=TEXT, font=(font, 9), tags=(tag, "btn"))
        cv.tag_bind(tag, "<Button-1>", lambda e: cmd())
        cv.tag_bind(tag, "<Enter>", lambda e: cv.config(cursor="hand2"))
        cv.tag_bind(tag, "<Leave>", lambda e: cv.config(cursor=""))

    def retry():
        cv.delete("btn")
        state.update(error=False, target=0.0, shown=0.0)
        cv.itemconfig(status, text=tr("load.prep"), fill=SUB)
        cv.itemconfig(hint, text=tr("load.hint"))
        Installer(q).start()

    def tick():
        try:
            while True:
                msg = q.get_nowait()
                if msg[0] == "progress":
                    _, p, st, de = msg
                    if p is not None:
                        state["target"] = max(state["target"], p)
                    if st:
                        cv.itemconfig(status, text=st)
                    if de is not None:
                        cv.itemconfig(detail, text=de)
                elif msg[0] == "done":
                    state["done"] = True
                    state["target"] = 1.0
                    root.after(700, finish)
                elif msg[0] == "error":
                    show_error(msg[1])
        except queue.Empty:
            pass
        if not state["error"]:
            # плавно догоняем цель и потихоньку «ползём» во время долгих загрузок
            if not state["done"] and state["shown"] >= state["target"] - 0.005:
                state["target"] = min(state["target"] + 0.0004, 0.97)
            state["shown"] += (state["target"] - state["shown"]) * 0.12
            draw_bar(state["shown"])
            cv.itemconfig(pct, text=f"{int(state['shown'] * 100)}%")
        root.after(33, tick)

    def finish():
        try:
            launch_app()
        except Exception as e:
            show_error(tr("load.launch_fail", e=e))
            return
        root.after(400, root.destroy)

    Installer(q).start()
    tick()
    root.mainloop()


def main():
    os.chdir(ROOT)
    try:
        i18n.set_lang(_config.load().get("ui_lang", "en"))
    except Exception:
        pass
    if is_ready():
        launch_app()
        return
    run_window()


if __name__ == "__main__":
    main()
