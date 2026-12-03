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
    return "".join(code.split()).upper().translate(_LOOKALIKES)


def clean_name(name: str) -> str:
    return " ".join(name.split())[:60]


def name_key(name: str) -> str:
    # SQLite lower() не понимает кириллицу, поэтому ключ для поиска храним отдельно.
    return clean_name(name).casefold()


def utcnow() -> datetime:
    """Текущее время в UTC без tzinfo (так его хранит и SQLite, и Postgres-колонка без tz)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
