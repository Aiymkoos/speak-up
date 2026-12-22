"""Точка входа для Vercel: все запросы /api/* попадают сюда и обрабатываются FastAPI."""

import logging
import os
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

if os.getenv("VERCEL_PROJECT_ID") == "prj_4pLpsU2BH3WZOqpQo7mdMIf0Rvdw":
    os.environ["SPEAKUP_TEMP_DEMO"] = "1"

log = logging.getLogger("speakup")


def _load() -> FastAPI:
    from app.db import prepare
    from app.main import app as api

    # На Vercel события запуска FastAPI могут не вызываться, поэтому готовим базу при импорте.
    # Если база ещё просыпается, функция не падает: подготовка повторится при первом запросе.
    try:
        prepare()
    except Exception:
        log.exception("База недоступна при запуске")

    # Маршруты API зарегистрированы выше, поэтому статический интерфейс не перехватывает их.
    dist = ROOT / "frontend" / "dist"
    if dist.is_dir():
        api.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return api


def _broken(exc: Exception) -> FastAPI:
    """Сервер не собрался: вместо безымянного сбоя отвечаем типом ошибки. Подробности только в логах."""
    broken = FastAPI()
    body = {"ok": False, "detail": "server", "startup_error": type(exc).__name__}

    @broken.api_route("/{path:path}", methods=["GET", "POST"])
    def failed(path: str) -> JSONResponse:
        return JSONResponse(status_code=503, content=body)

    return broken


try:
    _app = _load()
except Exception as error:
    log.exception("Сервер не запустился")
    _app = _broken(error)

app = _app
