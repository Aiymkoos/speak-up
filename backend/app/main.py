from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .db import init_db
from .llm import LLMError, LLMUnavailable, llm_mode
from .routers import sounds, practice, auth, construct, dialog, scenarios, teacher, rapid, progress, curriculum, pairs


def _seed_if_empty() -> None:
    """На свежей базе (например, Postgres на Vercel) сразу создаём демо-класс, чтобы панель учителя была живой."""
    from sqlalchemy import func, select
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
    init_db()
    if settings.seed_demo:
        _seed_if_empty()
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


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "llm_mode": llm_mode(), "model": settings.llm_model}


app.include_router(auth.router)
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
