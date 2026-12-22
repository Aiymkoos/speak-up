import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.exc import DataError, SQLAlchemyError

from .config import settings
from .db import engine, prepare
from .llm import LLMError, LLMUnavailable, llm_mode
from .routers import sounds, practice, auth, accounts, construct, dialog, scenarios, teacher, rapid, progress, curriculum, pairs

log = logging.getLogger("speakup")


def _seed_if_empty() -> None:
    """На свежей базе (например, Postgres на Vercel) сразу создаём демо-класс, чтобы панель учителя была живой."""
    from sqlalchemy.exc import IntegrityError

    from .db import SessionLocal
    from .models import Classroom

    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Classroom)):
            return
    try:
        from seed import seed  # backend/seed.py

        seed(drop=False)
    except IntegrityError:
        pass  # параллельный запуск уже засеял базу


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        prepare()
    except SQLAlchemyError:
        log.exception("База недоступна при запуске, повторим при первом запросе")
    yield


app = FastAPI(title="Speak Up API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(LLMError)
async def llm_error_handler(_: Request, exc: LLMError) -> JSONResponse:
    status = 503 if isinstance(exc, LLMUnavailable) else 502
    return JSONResponse(status_code=status, content={"detail": exc.code})


@app.exception_handler(SQLAlchemyError)
async def db_error_handler(_: Request, exc: SQLAlchemyError) -> JSONResponse:
    log.error("Ошибка базы", exc_info=exc)
    return JSONResponse(status_code=503, content={"detail": "server"})


@app.exception_handler(DataError)
@app.exception_handler(OverflowError)
async def bad_value_handler(_: Request, exc: Exception) -> JSONResponse:
    # Например, номер диалога больше, чем помещается в колонку.
    return JSONResponse(status_code=422, content={"detail": "validation"})


@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/health")
def health() -> dict:
    """Быстрая диагностика без секретов. persistent=false: данные живут только до смены экземпляра."""
    from .db import SessionLocal
    from .models import Classroom

    seeded = db_ok = False
    try:
        prepare()
        with SessionLocal() as db:
            seeded = bool(db.scalar(select(func.count()).select_from(Classroom)))
        db_ok = True
    except SQLAlchemyError:
        log.exception("health: база недоступна")
    return {
        "ok": db_ok, "db_dialect": engine.dialect.name, "persistent": not settings.ephemeral_db, "seeded": seeded,
        "llm_configured": bool(settings.gemini_api_key), "llm_mode": llm_mode(), "model": settings.llm_model,
    }


app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(practice.router)
app.include_router(sounds.router)
app.include_router(construct.router)
app.include_router(dialog.router)
app.include_router(scenarios.router)
app.include_router(teacher.router)
app.include_router(rapid.router)
app.include_router(progress.router)
app.include_router(curriculum.router)
app.include_router(pairs.router)
