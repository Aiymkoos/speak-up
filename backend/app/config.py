import os
import re
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _database_url(value: str) -> str:
    """Адрес базы из переменной. Из Neon часто копируют целиком «psql 'postgresql://…'» — берём сам адрес."""
    value = value.strip().strip("\"'")
    if value.startswith("sqlite:"):
        return value
    found = re.search(r"postgres(?:ql)?(?:\+\w+)?://[^\s'\"]+", value)
    return found.group() if found else ""


def _seconds(value: str | None, default: float) -> float:
    try:
        return float(value) if value and float(value) > 0 else default
    except ValueError:
        return default


class Settings:
    def __init__(self) -> None:
        default_db = f"sqlite:///{(BASE_DIR / 'speakup.db').as_posix()}"
        # На Vercel проект лежит на диске только для чтения, писать можно лишь в /tmp.
        on_vercel = bool(os.getenv("VERCEL")) or os.getenv("SPEAKUP_TEMP_DEMO") == "1"
        if on_vercel:
            default_db = "sqlite:////tmp/studio.db"
        # Интеграции Neon/Vercel называют переменную по-разному.
        names = ("DATABASE_URL", "POSTGRES_URL", "NEON_DATABASE_URL", "POSTGRES_PRISMA_URL")
        self.database_url = next((v for v in (_database_url(os.getenv(n, "")) for n in names) if v), default_db)
        # У каждого экземпляра функции своя база в /tmp: вход и диалоги не должны зависеть от того,
        # какой экземпляр ответил (см. app/ephemeral.py).
        self.ephemeral_db = on_vercel and self.database_url == default_db
        self.session_secret = os.getenv("SESSION_SECRET", "").strip()
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.llm_model = os.getenv("LLM_MODEL", "").strip() or "gemini-3.5-flash-lite"
        self.llm_timeout = _seconds(os.getenv("LLM_TIMEOUT"), 6)
        # Без ключа всегда мок-режим: демо не ломается из-за отсутствия LLM.
        self.llm_mock = _bool("LLM_MOCK") or not self.gemini_api_key
        self.seed_demo = _bool("SEED_DEMO", True)
        origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        self.cors_origins = [o.strip() for o in origins.split(",") if o.strip()]


settings = Settings()
