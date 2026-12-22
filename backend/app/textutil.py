from datetime import datetime, timezone

# Ученики часто набирают код класса русской раскладкой: «9А-2026» с кириллической «А».
_LOOKALIKES = str.maketrans(
    {
        "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O",
        "Р": "P", "С": "C", "Т": "T", "Х": "X", "У": "Y",
        "–": "-", "—": "-", "‐": "-",
    }
)


def normalize_code(code: str) -> str:
    return "".join(code.split()).replace("\x00", "").upper().translate(_LOOKALIKES)


def code_key(code: str) -> str:
    """Код без разделителей: «9а 2026», «9A2026» и «9A-2026» совпадают."""
    return "".join(ch for ch in normalize_code(code) if ch.isalnum())


def clean_name(name: str) -> str:
    return " ".join(name.replace("\x00", "").split())[:60]


def name_key(name: str) -> str:
    # SQLite lower() не понимает кириллицу, поэтому ключ для поиска храним отдельно.
    return clean_name(name).casefold()[:60]


def utcnow() -> datetime:
    """Текущее время в UTC без tzinfo (так его хранит и SQLite, и Postgres-колонка без tz)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
