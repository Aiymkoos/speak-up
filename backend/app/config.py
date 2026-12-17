import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


class Settings:
    def __init__(self) -> None:
        default_db = f"sqlite:///{(BASE_DIR / 'speakup.db').as_posix()}"
        if os.getenv("SPEAKUP_TEMP_DEMO") == "1":
            default_db = "sqlite:////tmp/studio.db"
        self.database_url = os.getenv("DATABASE_URL", "").strip() or default_db
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.llm_model = os.getenv("LLM_MODEL", "").strip() or "gemini-2.5-flash"
        self.llm_timeout = float(os.getenv("LLM_TIMEOUT", "20") or 20)
        # Без ключа всегда мок-режим: демо не ломается из-за отсутствия LLM.
        self.llm_mock = _bool("LLM_MOCK") or not self.gemini_api_key
        self.seed_demo = _bool("SEED_DEMO", True)
        origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        self.cors_origins = [o.strip() for o in origins.split(",") if o.strip()]


settings = Settings()
