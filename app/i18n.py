"""Локализация интерфейса. Без тяжёлых зависимостей — используется и загрузчиком."""

_LANG = "en"


def set_lang(lang):
    global _LANG
    _LANG = lang if lang in STR else "en"


def get_lang():
    return _LANG


def tr(key, **kw):
    s = STR.get(_LANG, {}).get(key)
    if s is None:
        s = STR["en"].get(key, key)
    return s.format(**kw) if kw else s


def options(group):
    """Локализованный список вариантов для выпадающих списков настроек."""
    return [(val,) + tuple(tr(f"{group}.{val}.{part}") for part in parts)
            for val, parts in OPTION_GROUPS[group]]


OPTION_GROUPS = {
    "mode": [("auto", ("title", "sub")), ("manual", ("title", "sub"))],
    "theme": [("dark", ("title",)), ("light", ("title",))],
    "answer_lang": [("auto", ("title",)), ("ru", ("title",)), ("uk", ("title",)), ("en", ("title",))],
    "length": [("short", ("title",)), ("long", ("title",))],
    "ui_lang": [("en", ("title",)), ("ru", ("title",))],
}


STR = {
    "en": {
        # options
        "mode.auto.title": "Automatic", "mode.auto.sub": "(listen and answer)",
        "mode.manual.title": "On hotkey", "mode.manual.sub": "(answer when pressed)",
        "theme.dark.title": "Dark", "theme.light.title": "Light",
        "answer_lang.auto.title": "Match the question", "answer_lang.ru.title": "Русский",
        "answer_lang.uk.title": "Українська", "answer_lang.en.title": "English",
        "length.short.title": "Short", "length.long.title": "Detailed",
        "ui_lang.en.title": "English", "ui_lang.ru.title": "Русский",
        # main window
        "status.listening": "Listening…",
        "tip.settings": "Settings", "tip.minimize": "Minimize", "tip.ontop": "Always on top",
        "tip.close": "Close", "tip.attach": "Attach files", "tip.send": "Send",
        "answer_btn": "Answer  ·  {combo}",
        "input.placeholder": "Ask something or attach a file…",
        "input.placeholder_files": "Ask about the files or screen…",
        "tip.hide_toggle": "Hide (show again: {combo})",
        "greeting": "Sure! How can I help?",
        # settings
        "settings": "Settings", "advanced": "Advanced", "about": "About", "back": "Back",
        "sec.model": "AI model", "sec.mode": "Mode",
        "row.listen": "Listen to system audio", "row.voice": "Spoken answer",
        "row.see_screen": "See the screen",
        "tip.see_screen": "Takes a screenshot when a question is asked and answers\n"
                          "using what's on it (code, text, a task, an image).\n"
                          "The Sufler AI window is never in the screenshot.",
        "row.opacity": "Window opacity", "row.theme": "Theme",
        "row.hide_capture": "Hide from screen share",
        "tip.hide_capture": "The window is invisible in Zoom, Teams, Meet, Discord, OBS\n"
                            "and in screenshots, but stays visible to you.",
        "row.hotkey_answer": "Answer now", "row.hotkey_toggle": "Show / hide",
        "sec.answer_lang": "Answer language", "sec.length": "Answer length",
        "sec.audio_src": "Audio source", "audio.default": "Default system output",
        "sec.screen_pick": "Which screen the AI sees", "row.frames": "Screen frames per request",
        "mon.primary": "Primary monitor", "mon.all": "All monitors", "mon.n": "Monitor {i} ({w}×{h})",
        "tip.frames": "How many recent screenshots to send to the AI.\n"
                      "More frames show what changed, but use more of your quota.",
        "row.fast": "Fast answers", "row.blur": "Background blur",
        "tip.blur": "Frosted-glass effect (Windows 10/11)",
        "row.sensitivity": "Sensitivity", "row.silence": "Pause before answering",
        "row.buffer": "Recording for hotkey answer",
        "sec.ui_lang": "Interface language",
        "sec.custom_prompt": "Custom instructions for the AI",
        "custom_prompt.ph": "e.g. answer like a physics teacher, with formulas",
        "btn.change_key": "  Change API key", "btn.clear_history": "  Clear conversation history",
        "sec.sens_unit": "{x}%", "unit.sec": "{x} s", "unit.sec1": "{x} s",
        "fmt.silence": "{x} s", "fmt.frames": "{x}",
        # about
        "version": "Version {ver}",
        "about.text": "Listens to the sound your computer plays (calls, videos, lectures) "
                      "and answers the questions it hears, using Gemini.\n\n"
                      "• Click the mic — turn listening on/off\n"
                      "• {hotkey} — answer right now\n"
                      "• {toggle} — show / hide the window\n"
                      "• Drag the window by any empty area",
        "about.storage": "Settings and key are stored locally:\n{path}",
        "about.get_key": "Get an API key in Google AI Studio →",
        "restart_note": "The interface language will change after restart.",
        # api key window
        "key.title": "Sufler AI — API key",
        "key.subtitle": "Enter your Gemini API key to start",
        "key.show": "Show key", "key.remember": "Remember the key on this computer",
        "key.continue": "Continue", "key.checking": "Checking the key…",
        "key.empty": "Paste your API key.",
        "key.get_free": "Get a free key in Google AI Studio →",
        # controller notifications / statuses
        "note.win_only": "⚠️ System-audio capture works only on Windows "
                         "(the **PyAudioWPatch** package is required).",
        "note.win_only2": "⚠️ System-audio capture is available only on Windows "
                          "(install the **PyAudioWPatch** package).",
        "note.capture_fail": "⚠️ Could not start audio capture: {e}",
        "status.off": "Listening is off", "status.speaking": "Speaking the answer…",
        "status.hear_speech": "Hearing speech · {sec:.0f} s — I'll answer after a pause",
        "status.listening_hint": "Listening · {hotkey} — answer",
        "note.nothing": "Type a question, attach a file, or turn on listening.",
        "note.silence": "Silence so far — nothing to send.",
        "note.read_fail": "{name}: could not read",
        "note.not_added": "⚠️ Not added:",
        "note.attached": "Attached {n} file(s). Ask something about them, or just wait for a question.",
        "busy.think": "Thinking", "busy.answer": "Answering",
        "note.listening_thinking": "_Listening to the recording and thinking…_",
        "meta.answer": "⚡ {first:.1f} s to answer · {total:.1f} s total · {model}",
        "note.history_cleared": "Conversation history cleared.",
        "note.hotkey_busy": "⚠️ Could not bind **{keys}** — the combo is taken. "
                            "Choose another one in settings.",
        "note.screen_deps": "⚠️ Seeing the screen needs the **mss** and **Pillow** packages "
                            "(reinstall dependencies).",
        "widget.copy": "Copy answer", "widget.remove": "Remove", "hotkey.press": "Press…",
        "err.key": "Invalid Gemini API key.",
        "err.quota": "Gemini request limit exceeded. Wait a bit and try again.",
        "err.denied": "Access denied: check the key and that the Gemini API is available in your region.",
        "err.model": "This model isn't available for your key — pick another one in settings.",
        "err.network": "No connection to Gemini servers. Check your internet.",
        "answer.no_question": "No question was heard in the recording.",
        # files
        "file.unavailable": "file is unavailable", "file.empty": "file is empty",
        "file.too_big": "too big ({mb} MB, limit 18 MB)",
        "file.office": "Office format isn't supported yet — save it as PDF",
        "file.unsupported": "unsupported file type",
        "file.dialog": "Attach files",
        "file.filter": ("Supported files (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.pdf *.txt *.md "
                        "*.csv *.json *.py *.js *.ts *.html *.css *.c *.cpp *.cs *.java *.go *.rs "
                        "*.sql *.xml *.yaml);;Images (*.png *.jpg *.jpeg *.webp *.gif *.bmp);;"
                        "PDF (*.pdf);;All files (*.*)"),
        # loader
        "load.prep": "Preparing…", "load.creating": "Creating environment…",
        "load.creating_sub": "this takes a few seconds",
        "load.downloading": "Downloading components…", "load.downloading_sub": "PySide6, Gemini SDK, NumPy",
        "load.almost": "Almost done…", "load.almost_sub": "optional audio compression",
        "load.done": "Done! Launching…", "load.installing": "Installing…",
        "load.installing_sub": "unpacking packages",
        "load.err_env": "could not create the Python environment",
        "load.err_deps": "could not install dependencies — check your internet",
        "load.err_title": "Installation error", "load.retry": "Retry", "load.open_log": "Open log",
        "load.hint": "First run: installing the required components",
        "load.launch_fail": "could not launch: {e}",
    },
    "ru": {
        "mode.auto.title": "Автоматически", "mode.auto.sub": "(слушать звук и отвечать)",
        "mode.manual.title": "По горячей клавише", "mode.manual.sub": "(отвечать по нажатию)",
        "theme.dark.title": "Тёмная", "theme.light.title": "Светлая",
        "answer_lang.auto.title": "Как в вопросе", "answer_lang.ru.title": "Русский",
        "answer_lang.uk.title": "Українська", "answer_lang.en.title": "English",
        "length.short.title": "Кратко", "length.long.title": "Развёрнуто",
        "ui_lang.en.title": "English", "ui_lang.ru.title": "Русский",
        "status.listening": "Слушаю звук…",
        "tip.settings": "Настройки", "tip.minimize": "Свернуть", "tip.ontop": "Поверх всех окон",
        "tip.close": "Закрыть", "tip.attach": "Прикрепить файлы", "tip.send": "Отправить",
        "answer_btn": "Ответить  ·  {combo}",
        "input.placeholder": "Спросите или прикрепите файл…",
        "input.placeholder_files": "Спросите по файлам или экрану…",
        "tip.hide_toggle": "Скрыть (вернуть: {combo})",
        "greeting": "Конечно! Чем могу помочь?",
        "settings": "Настройки", "advanced": "Дополнительно", "about": "О программе", "back": "Назад",
        "sec.model": "Модель ИИ", "sec.mode": "Режим работы",
        "row.listen": "Слушать исходящий звук", "row.voice": "Голосовой ответ",
        "row.see_screen": "Видеть экран",
        "tip.see_screen": "В момент вопроса делает снимок экрана и отвечает,\n"
                          "опираясь на то, что на нём (код, текст, задача, картинка).\n"
                          "Окно Sufler AI в снимок не попадает.",
        "row.opacity": "Прозрачность окна", "row.theme": "Тема",
        "row.hide_capture": "Скрыть от демонстрации",
        "tip.hide_capture": "Окно не видно в Zoom, Teams, Meet, Discord, OBS и на скриншотах,\n"
                            "но видно вам на экране.",
        "row.hotkey_answer": "Ответить сейчас", "row.hotkey_toggle": "Показать / скрыть",
        "sec.answer_lang": "Язык ответа", "sec.length": "Длина ответа",
        "sec.audio_src": "Источник звука", "audio.default": "Системный вывод по умолчанию",
        "sec.screen_pick": "Какой экран показывать ИИ", "row.frames": "Кадров экрана в запросе",
        "mon.primary": "Основной монитор", "mon.all": "Все мониторы", "mon.n": "Монитор {i} ({w}×{h})",
        "tip.frames": "Сколько последних снимков экрана отправлять ИИ.\n"
                      "Больше кадров — виднее, что менялось, но выше расход лимита.",
        "row.fast": "Быстрые ответы", "row.blur": "Размытие фона",
        "tip.blur": "Эффект матового стекла (Windows 10/11)",
        "row.sensitivity": "Чувствительность", "row.silence": "Пауза перед ответом",
        "row.buffer": "Запись для ответа по клавише",
        "sec.ui_lang": "Язык интерфейса",
        "sec.custom_prompt": "Свои инструкции для ИИ",
        "custom_prompt.ph": "Например: отвечай как преподаватель физики, с формулами",
        "btn.change_key": "  Сменить API‑ключ", "btn.clear_history": "  Очистить историю диалога",
        "sec.sens_unit": "{x}%", "unit.sec": "{x} с", "unit.sec1": "{x} с",
        "fmt.silence": "{x} с", "fmt.frames": "{x}",
        "version": "Версия {ver}",
        "about.text": "Слушает звук, который воспроизводит компьютер (созвоны, видео, лекции), "
                      "и отвечает на прозвучавшие вопросы с помощью Gemini.\n\n"
                      "• Нажмите на микрофон — включить/выключить прослушивание\n"
                      "• {hotkey} — ответить прямо сейчас\n"
                      "• {toggle} — показать / скрыть окно\n"
                      "• Окно можно перетаскивать за любое пустое место",
        "about.storage": "Настройки и ключ хранятся локально:\n{path}",
        "about.get_key": "Получить API‑ключ в Google AI Studio →",
        "restart_note": "Язык интерфейса сменится после перезапуска.",
        "key.title": "Sufler AI — API‑ключ",
        "key.subtitle": "Введите API‑ключ Gemini, чтобы начать",
        "key.show": "Показать ключ", "key.remember": "Запомнить ключ на этом компьютере",
        "key.continue": "Продолжить", "key.checking": "Проверяю ключ…",
        "key.empty": "Вставьте API‑ключ.",
        "key.get_free": "Получить ключ бесплатно в Google AI Studio →",
        "note.win_only": "⚠️ Захват системного звука работает только в Windows "
                         "(нужен пакет **PyAudioWPatch**).",
        "note.win_only2": "⚠️ Захват системного звука доступен только в Windows "
                          "(установите пакет **PyAudioWPatch**).",
        "note.capture_fail": "⚠️ Не удалось включить захват звука: {e}",
        "status.off": "Прослушивание выключено", "status.speaking": "Озвучиваю ответ…",
        "status.hear_speech": "Слышу речь · {sec:.0f} с — отвечу после паузы",
        "status.listening_hint": "Слушаю звук · {hotkey} — ответить",
        "note.nothing": "Напишите вопрос, прикрепите файл или включите прослушивание.",
        "note.silence": "Пока тишина — нечего отправлять.",
        "note.read_fail": "{name}: не удалось прочитать",
        "note.not_added": "⚠️ Не добавлено:",
        "note.attached": "Прикреплено файлов: {n}. Спросите что‑нибудь по ним или просто ждите вопрос.",
        "busy.think": "Думаю", "busy.answer": "Отвечаю",
        "note.listening_thinking": "_Слушаю запись и думаю…_",
        "meta.answer": "⚡ {first:.1f} с до ответа · {total:.1f} с всего · {model}",
        "note.history_cleared": "История диалога очищена.",
        "note.hotkey_busy": "⚠️ Не удалось назначить **{keys}** — сочетание занято. "
                            "Выберите другое в настройках.",
        "note.screen_deps": "⚠️ Для просмотра экрана нужны пакеты **mss** и **Pillow** "
                            "(переустановите зависимости).",
        "widget.copy": "Скопировать ответ", "widget.remove": "Убрать", "hotkey.press": "Нажмите…",
        "err.key": "Неверный API‑ключ Gemini.",
        "err.quota": "Превышен лимит запросов Gemini. Подождите немного и попробуйте снова.",
        "err.denied": "Доступ запрещён: проверьте ключ и доступность Gemini API в вашем регионе.",
        "err.model": "Эта модель недоступна для вашего ключа — выберите другую в настройках.",
        "err.network": "Нет соединения с серверами Gemini. Проверьте интернет.",
        "answer.no_question": "В записи не прозвучало вопроса.",
        "file.unavailable": "файл недоступен", "file.empty": "файл пустой",
        "file.too_big": "слишком большой ({mb} МБ, лимит 18 МБ)",
        "file.office": "формат Office пока не поддержан — сохраните в PDF",
        "file.unsupported": "неподдерживаемый тип файла",
        "file.dialog": "Прикрепить файлы",
        "file.filter": ("Поддерживаемые файлы (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.pdf *.txt *.md "
                        "*.csv *.json *.py *.js *.ts *.html *.css *.c *.cpp *.cs *.java *.go *.rs "
                        "*.sql *.xml *.yaml);;Изображения (*.png *.jpg *.jpeg *.webp *.gif *.bmp);;"
                        "PDF (*.pdf);;Все файлы (*.*)"),
        "load.prep": "Подготовка…", "load.creating": "Создаю окружение…",
        "load.creating_sub": "это займёт несколько секунд",
        "load.downloading": "Загружаю компоненты…", "load.downloading_sub": "PySide6, Gemini SDK, NumPy",
        "load.almost": "Почти готово…", "load.almost_sub": "дополнительное сжатие звука",
        "load.done": "Готово! Запускаю…", "load.installing": "Устанавливаю…",
        "load.installing_sub": "распаковка пакетов",
        "load.err_env": "не удалось создать окружение Python",
        "load.err_deps": "не удалось установить зависимости — проверьте интернет",
        "load.err_title": "Ошибка установки", "load.retry": "Повторить", "load.open_log": "Открыть лог",
        "load.hint": "Первый запуск: устанавливаю нужные компоненты",
        "load.launch_fail": "не удалось запустить: {e}",
    },
}
