"""Точка входа для Vercel: все запросы /api/* попадают сюда и обрабатываются FastAPI."""

import os
import sys
from pathlib import Path

from fastapi.staticfiles import StaticFiles

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

if os.getenv("VERCEL_PROJECT_ID") == "prj_4pLpsU2BH3WZOqpQo7mdMIf0Rvdw":
    os.environ["SPEAKUP_TEMP_DEMO"] = "1"

from app.config import settings  # noqa: E402
from app.db import init_db  # noqa: E402
from app.main import _seed_if_empty, app  # noqa: E402, F401

# На Vercel события запуска FastAPI могут не вызываться, поэтому готовим базу при импорте.
init_db()
if settings.seed_demo:
    _seed_if_empty()

# Маршруты API зарегистрированы выше, поэтому статический интерфейс не перехватывает их.
app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend" / "dist", html=True), name="frontend")
