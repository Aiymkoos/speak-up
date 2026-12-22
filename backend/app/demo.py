"""Демо-класс не должен стареть: через месяц после запуска в нём «никто не заходил» и пустые недели.

Перед показом сдвигаем историю выдуманных учеников так, чтобы она заканчивалась сегодня.
"""

from datetime import timedelta

from sqlalchemy import DateTime, func, select, type_coerce, update
from sqlalchemy.orm import Session

from . import activity
from .models import ClassOwner, Dialog, ErrorRecord, PhraseAttempt, Student
from .textutil import name_key


def _shift(db: Session, column, days: int):
    if db.get_bind().dialect.name == "sqlite":
        return type_coerce(func.datetime(column, f"+{days} days"), DateTime)
    return column + timedelta(days=days)


def refresh(db: Session, classroom_id: int) -> None:
    from seed import HISTORY_DAYS, STUDENTS, STUDENTS_B

    if db.get(ClassOwner, classroom_id):
        return
    names = [name_key(row[0]) for row in STUDENTS + STUDENTS_B]
    rows = db.execute(select(Student.id, Student.created_at).where(
        Student.classroom_id == classroom_id, Student.name_key.in_(names))).all()
    # seed.py ставит created_at на HISTORY_DAYS + 1 день раньше запуска: по нему видно, на сколько история отстала.
    if not rows:
        return
    created = min(at for _, at in rows)
    ids = [sid for sid, at in rows if at == created]
    days = (activity.today() - activity.local_day(created)).days - (HISTORY_DAYS + 1)
    if days < 1:
        return
    # Условие на старую дату не даёт двум запросам сразу сдвинуть историю дважды.
    moved = db.execute(update(Student).where(Student.id.in_(ids), Student.created_at == created).values(
        created_at=created + timedelta(days=days), last_active_at=_shift(db, Student.last_active_at, days))
        .execution_options(synchronize_session=False)).rowcount
    if moved:
        for table, columns in ((PhraseAttempt, ["created_at"]), (Dialog, ["started_at", "finished_at"]), (ErrorRecord, ["created_at"])):
            db.execute(update(table).where(table.student_id.in_(ids)).values(
                {name: _shift(db, getattr(table, name), days) for name in columns}).execution_options(synchronize_session=False))
    db.commit()
