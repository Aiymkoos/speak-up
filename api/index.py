"""Точка входа для Vercel: все запросы /api/* попадают сюда и обрабатываются FastAPI."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.config import settings  # noqa: E402
from app.db import init_db  # noqa: E402
from app.main import _seed_if_empty, app  # noqa: E402, F401

# На Vercel события запуска FastAPI могут не вызываться, поэтому готовим базу при импорте.
init_db()
if settings.seed_demo:
    _seed_if_empty()
