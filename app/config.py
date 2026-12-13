import json
import os

DEFAULTS = {
    "api_key": "",
    "remember_key": True,
    "model": "gemini-2.5-flash",
    "mode": "auto",          # auto | manual
    "listen": True,
    "voice": False,
    "opacity": 70,           # 20..100 %
    "theme": "dark",         # dark | light
    "hotkey": "Alt + G",
    "hotkey_toggle": "Alt + H",
    "hide_capture": False,
    "language": "auto",      # язык ответа ИИ: auto | ru | uk | en
    "ui_lang": "en",         # язык интерфейса: en | ru
    "length": "short",       # short | long
    "sensitivity": 55,       # 0..100
    "silence": 7,            # x0.1 сек — пауза, после которой отправляем фразу
    "buffer": 30,            # сек (ручной режим)
    "blur": False,
    "fast": True,
    "see_screen": False,
    "screen_monitor": 1,
    "device": None,
    "system_prompt": "",
    "pinned": True,
    "pos": None,
}


def config_dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    path = os.path.join(base, "SuflerAI")
    old = os.path.join(base, "GeminiOverlay")   # перенос настроек со старого названия
    if not os.path.isdir(path) and os.path.isdir(old):
        try:
            os.rename(old, path)
        except OSError:
            pass
    os.makedirs(path, exist_ok=True)
    return path


def config_path():
    return os.path.join(config_dir(), "config.json")


def load():
    cfg = dict(DEFAULTS)
    try:
        with open(config_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
            # при каждом запуске окно видно в демонстрации; скрытие включается вручную
            cfg["hide_capture"] = False
            if data.get("v", 1) < 2 and cfg["silence"] == 12:   # миграция на более быстрый ответ
                cfg["silence"] = DEFAULTS["silence"]
    except Exception:
        pass
    return cfg


def save(cfg):
    cfg = dict(cfg, v=2)
    try:
        tmp = config_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(tmp, config_path())
    except Exception:
        pass
