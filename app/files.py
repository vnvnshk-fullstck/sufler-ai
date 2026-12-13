"""Чтение прикреплённых файлов для отправки в Gemini."""
import os

from .i18n import tr

MAX_BYTES = 18 * 1024 * 1024   # предел на один файл (инлайн-лимит запроса ~20 МБ)

IMAGE = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
         "webp": "image/webp", "gif": "image/gif", "bmp": "image/bmp", "heic": "image/heic"}
DIRECT = {"pdf": "application/pdf"}
TEXT_EXT = {
    "txt", "md", "markdown", "csv", "tsv", "log", "json", "xml", "yaml", "yml", "ini",
    "cfg", "conf", "toml", "html", "htm", "css", "py", "pyw", "js", "ts", "jsx", "tsx",
    "c", "h", "cpp", "hpp", "cc", "cs", "java", "kt", "go", "rs", "rb", "php", "swift",
    "sh", "bat", "ps1", "sql", "r", "m", "lua", "pl", "vue", "svelte", "env", "gitignore",
}

# Расширения, которые требуют распаковки/парсинга и инлайном не уходят
OFFICE = {"docx", "xlsx", "pptx", "doc", "xls", "ppt", "odt", "ods", "rtf"}

def dialog_filter():
    return tr("file.filter")


def ext_of(path):
    return os.path.splitext(path)[1].lower().lstrip(".")


def read_file(path):
    """Возвращает dict(key, name, ext, data, mime) или бросает ValueError с причиной."""
    name = os.path.basename(path)
    ext = ext_of(path)
    try:
        size = os.path.getsize(path)
    except OSError:
        raise ValueError(tr("file.unavailable"))
    if size == 0:
        raise ValueError(tr("file.empty"))
    if size > MAX_BYTES:
        raise ValueError(tr("file.too_big", mb=size // (1024 * 1024)))

    if ext in IMAGE:
        mime = IMAGE[ext]
    elif ext in DIRECT:
        mime = DIRECT[ext]
    elif ext in TEXT_EXT:
        mime = "text/plain"
    elif ext in OFFICE:
        raise ValueError(tr("file.office"))
    else:
        mime = None

    with open(path, "rb") as f:
        data = f.read()

    if mime is None:   # неизвестный тип — пробуем как текст
        try:
            data.decode("utf-8")
            mime = "text/plain"
        except UnicodeDecodeError:
            raise ValueError(tr("file.unsupported"))

    return {"key": os.path.abspath(path), "name": name, "ext": ext, "data": data, "mime": mime}
