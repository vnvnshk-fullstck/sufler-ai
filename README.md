# Sufler AI

*[English](README.md) · [Русский](README.ru.md)*

**A minimalist on‑screen AI assistant for Windows.** Sufler AI listens to the sound your
computer plays — calls, videos, lectures, podcasts — and answers the questions it hears
with Google Gemini. It can also look at your screen and work with files you attach.

The interface is English by default and switches to Russian in one click.

> ⚠️ Sufler AI is an independent project. It is **not** an official Google product and is
> not affiliated with Google LLC. *Gemini* and *Google* are trademarks of Google LLC. The
> app uses the public Gemini API with an API key you provide yourself.

![Sufler AI](docs/screenshot.png)

---

## Features

- 🎧 **Hears your system audio** and answers spoken questions in 1–2 seconds.
- 👻 **Invisible on screen share** — optional. The window is hidden from Zoom, Teams, Meet,
  Discord, OBS and screenshots, but stays visible to you. (Off by default.)
- 🖥️ **Can see the screen** — sends the last few screenshots with your question, so you can
  ask about code, text, a task or an image on screen.
- 📎 **Text box and file attachments** — type a question or attach images, PDFs, text and
  code; the AI answers using their contents.
- 🤖 **Model picker** — the list is loaded from your own key, so only models available to
  you are shown.
- 🔊 **Spoken answers** via the built‑in Windows voice.
- 🎨 **Minimalist design** — dark/light themes, adjustable window opacity, optional blur.
- ⌨️ **Global hotkeys** — `Alt + G` to answer now, `Alt + H` to show/hide the window.
- 🌍 **English / Russian** interface.

---

## Requirements

- **Windows 10 (version 2004 or newer) or Windows 11.** System‑audio capture and the
  hide‑from‑capture feature are Windows‑only.
- **Python 3.10+** — only if you run from source. The packaged `.exe` needs nothing.
- A **free Gemini API key** from [Google AI Studio](https://aistudio.google.com/apikey).

---

## Installation

### Option A — run from source (recommended for developers)

```bash
git clone https://github.com/vnvnshk-fullstck/sufler-ai.git
cd sufler-ai
```

Then just double‑click **`SuflerAI.pyw`**. On the first run a small loading window appears
and installs the dependencies automatically (1–3 minutes). Later runs open the app
instantly, with no console window.

Prefer to do it manually?

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### Option B — build a single `.exe`

Run **`build_exe.bat`**. It creates `dist/SuflerAI.exe`, a standalone file you can share —
no Python required on the target machine.

### First launch

Paste your Gemini API key when asked. You can get one for free at
[aistudio.google.com/apikey](https://aistudio.google.com/apikey). The key is stored only on
your computer (in `%APPDATA%\SuflerAI`), and only if you tick “Remember the key”.

---

## Usage

| Action | How |
|---|---|
| Turn listening on/off | click the microphone in the centre |
| Answer right now | **Alt + G** |
| Show / hide the window | **Alt + H** |
| Ask by text | type in the box at the bottom and press Enter |
| Attach files | the paper‑clip button |
| Move the window | drag any empty area |
| Keep on top | the pin button 📌 |

### Two modes

- **Automatic** — the app detects the end of a phrase (by the pause) and answers if it
  contained a question. Music and small talk are skipped.
- **On hotkey** — the app sends the last N seconds of audio only when you press **Alt + G**.

### Working with files and the screen

- Type a question in the box and press Enter — it answers even without audio.
- Attach images, PDFs, text, code or CSV with the paper‑clip. Then ask “what’s in this
  file”, “explain the code”, “translate”, “find the bug”. Attachments stay as context until
  you remove them with the ✕.
- Turn on **See the screen** in settings to let the AI answer about what’s on your display.
  The Sufler AI window itself is never included in the screenshots.

---

## Settings

- **AI model**, **Spoken answer**, **theme**, **opacity**, **hotkeys**.
- **Hide from screen share** — invisible in Zoom/Teams/Discord/OBS and screenshots (off by
  default; needs Windows 10 2004+).
- **Advanced**: interface language, answer language and length, audio source, which monitor
  the AI sees, how many screen frames to send, sensitivity, pause before answering, and your
  own custom instructions for the AI.

Settings are stored in `%APPDATA%\SuflerAI\config.json`.

---

## Notes on cost and privacy

- The app runs on your personal Gemini API key and its free tier. Attaching several images,
  PDFs or many screen frames uses your quota faster — lower the frame count or pick a
  Flash‑Lite model if you hit limits (error 429).
- Office files (`.docx`, `.xlsx`, `.pptx`) aren’t supported inline yet — save them as PDF.
- Antivirus software sometimes flags single‑file PyInstaller `.exe` builds as suspicious.
  This is a common false positive; the source is open for inspection.

---

## Tech

Python · [PySide6](https://doc.qt.io/qtforpython/) (Qt) · [google‑genai](https://pypi.org/project/google-genai/)
· [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch) (WASAPI loopback) · [mss](https://github.com/BoboTiG/python-mss) · Pillow · NumPy

## License

[MIT](LICENSE). Not affiliated with Google. *Gemini* is a trademark of Google LLC.
