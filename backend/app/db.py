from collections.abc import Iterator
from threading import Lock

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


def _normalize_url(url: str) -> str:
    # Neon и другие хостинги отдают postgres:// или postgresql://,
    # SQLAlchemy нужен явный драйвер psycopg (ставится только для деплоя).
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    if not url.startswith("postgresql"):
        return url
    # Параметры для Prisma, которых драйвер не знает: с ними подключение падает.
    base, _, query = url.partition("?")
    known = [p for p in query.split("&") if p and p.split("=")[0] not in ("pgbouncer", "connection_limit", "pool_timeout", "schema")]
    return base + ("?" + "&".join(known) if known else "")


DATABASE_URL = _normalize_url(settings.database_url)
if DATABASE_URL.startswith("sqlite"):
    _options: dict = {"connect_args": {"check_same_thread": False, "timeout": 15}}
else:
    # Neon закрывает простаивающие соединения и обычно работает через пулер PgBouncer:
    # держим мало соединений, часто их обновляем и не используем подготовленные запросы.
    _options = {
        "connect_args": {"connect_timeout": 10, "prepare_threshold": None},
        "pool_size": 5, "max_overflow": 5, "pool_recycle": 240, "pool_timeout": 10,
    }

engine = create_engine(DATABASE_URL, pool_pre_ping=True, **_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


_ready = False
_ready_lock = Lock()


def prepare() -> None:
    """Один раз на процесс создать таблицы и, если база пустая, демо-класс. Данные не стираются."""
    global _ready
    if _ready:
        return
    with _ready_lock:
        if _ready:
            return
        if engine.dialect.name == "postgresql":
            # Два экземпляра могут стартовать одновременно: второй ждёт, пока первый всё создаст.
            with engine.connect() as conn:
                conn.execute(text("SELECT pg_advisory_lock(20260917)"))
                try:
                    _create_and_seed()
                finally:
                    conn.execute(text("SELECT pg_advisory_unlock(20260917)"))
        else:
            _create_and_seed()
        _ready = True


def _create_and_seed() -> None:
    from .main import _seed_if_empty

    init_db()
    if settings.seed_demo:
        _seed_if_empty()
    _fix_rude_name()


def _fix_rude_name(student_id: int = 41) -> None:
    """Разовая правка: ученик 41 вошёл в открытый демо-класс с грубым именем. Меняем только имя, прогресс остаётся."""
    from .models import Classroom, Student
    from .names import is_rude
    from .textutil import name_key

    new = "Бека"
    try:
        with SessionLocal() as db:
            student = db.get(Student, student_id)
            if student is None or not is_rude(student.name) or db.get(Classroom, student.classroom_id).code != "9A-2026":
                return
            if db.query(Student).filter_by(classroom_id=student.classroom_id, name_key=name_key(new)).first():
                return
            student.name, student.name_key = new, name_key(new)
            db.commit()
    except SQLAlchemyError:
        pass  # из-за одного имени сайт не должен перестать открываться


def get_db() -> Iterator[Session]:
    prepare()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401  регистрирует таблицы

    Base.metadata.create_all(engine)
