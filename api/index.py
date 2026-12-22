"""Точка входа для Vercel: все запросы /api/* попадают сюда и обрабатываются FastAPI."""

import os
import sys
from pathlib import Path

from fastapi.staticfiles import StaticFiles

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

if os.getenv("VERCEL_PROJECT_ID") == "prj_4pLpsU2BH3WZOqpQo7mdMIf0Rvdw":
    os.environ["SPEAKUP_TEMP_DEMO"] = "1"

from sqlalchemy.exc import SQLAlchemyError  # noqa: E402

from app.db import prepare  # noqa: E402
from app.main import app, log  # noqa: E402

# На Vercel события запуска FastAPI могут не вызываться, поэтому готовим базу при импорте.
# Если база ещё просыпается, функция не падает: подготовка повторится при первом запросе.
try:
    prepare()
except SQLAlchemyError:
    log.exception("База недоступна при запуске")

# Маршруты API зарегистрированы выше, поэтому статический интерфейс не перехватывает их.
dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
