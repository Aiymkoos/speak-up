"""Активность учеников: события практики, очки, дни занятий.

Из этих событий считаются серии и уровни ученика, лиги классов и отчёты учителя.
Дни считаются по времени Казахстана (UTC+5), чтобы урок в 23:30 не попадал в «завтра».
"""

from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.orm import Session

from .models import Dialog, ErrorRecord, PairRoom, PhraseAttempt, RapidAttempt
from .textutil import utcnow

SCHOOL_TZ = timedelta(hours=5)

# Очки за успешные действия. Ошибки очков не отнимают.
XP = {"phrase": 10, "dialog": 20, "rapid": 5, "pair": 25}
XP_HOMEWORK_TASK = 5
XP_DAILY_GOAL = 30


def local_day(moment: datetime) -> date:
    return (moment + SCHOOL_TZ).date()


def today() -> date:
    return local_day(utcnow())


def week_start(day: date | None = None) -> date:
    day = day or today()
    return day - timedelta(days=day.weekday())


def day_start_utc(day: date) -> datetime:
    """Полночь по Казахстану в UTC."""
    return datetime.combine(day, datetime.min.time()) - SCHOOL_TZ


def first_try(student_ids: list[int]) -> ColumnElement[bool]:
    """Условие «собрано верно с первого раза»: по нему считается точность. Исправленная ошибка — это успех, но не точность."""
    failed = select(ErrorRecord.phrase_attempt_id).where(
        ErrorRecord.student_id.in_(student_ids), ErrorRecord.source == "phrase", ErrorRecord.phrase_attempt_id.is_not(None))
    return PhraseAttempt.ok.is_(True) & PhraseAttempt.id.not_in(failed)


def events(db: Session, student_ids: list[int], since: datetime | None = None) -> list[tuple[int, str, datetime]]:
    """Успешные действия учеников: (student_id, вид, время в UTC)."""
    if not student_ids:
        return []
    out: list[tuple[int, str, datetime]] = []

    # Одна и та же фраза приносит очки один раз в день: повторять полезно, накручивать — нет.
    query = select(PhraseAttempt.student_id, PhraseAttempt.created_at, PhraseAttempt.target).where(
        PhraseAttempt.student_id.in_(student_ids), PhraseAttempt.ok.is_(True))
    if since:
        query = query.where(PhraseAttempt.created_at >= since)
    counted = set()
    for sid, when, target in db.execute(query.order_by(PhraseAttempt.created_at, PhraseAttempt.id)):
        key = (sid, local_day(when), target)
        if key not in counted:
            counted.add(key)
            out.append((sid, "phrase", when))

    out += talk_events(db, student_ids, since)

    query = select(RapidAttempt.student_id, RapidAttempt.created_at).where(
        RapidAttempt.student_id.in_(student_ids), RapidAttempt.ok.is_(True), RapidAttempt.in_time.is_(True))
    if since:
        query = query.where(RapidAttempt.created_at >= since)
    out += [(sid, "rapid", when) for sid, when in db.execute(query)]
    return out


def talk_events(db: Session, student_ids: list[int], since: datetime | None = None) -> list[tuple[int, str, datetime]]:
    """Диалоги учеников: только завершённые, с персонажем («dialog») и в паре («pair»). Время — когда закончили.

    Все экраны считают диалоги здесь, поэтому у ученика, учителя, в отчёте и в лиге числа сходятся.
    """
    if not student_ids:
        return []
    out: list[tuple[int, str, datetime]] = []
    query = select(Dialog.student_id, Dialog.finished_at, Dialog.started_at).where(
        Dialog.student_id.in_(student_ids), Dialog.completed.is_(True))
    for sid, finished, started in db.execute(query):
        when = finished or started
        if not since or when >= since:
            out.append((sid, "dialog", when))

    query = select(PairRoom.host_id, PairRoom.guest_id, PairRoom.finished_at).where(
        PairRoom.status == "done", PairRoom.finished_at.is_not(None),
        or_(PairRoom.host_id.in_(student_ids), PairRoom.guest_id.in_(student_ids)))
    if since:
        query = query.where(PairRoom.finished_at >= since)
    wanted = set(student_ids)
    for host, guest, when in db.execute(query):
        for sid in (host, guest):
            if sid in wanted:
                out.append((sid, "pair", when))
    return out


def xp_by_student(items: list[tuple[int, str, datetime]]) -> dict[int, int]:
    total: dict[int, int] = defaultdict(int)
    for sid, kind, _ in items:
        total[sid] += XP[kind]
    return total


def counts_by_day(items: list[tuple[int, str, datetime]]) -> dict[date, dict[str, int]]:
    days: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for _, kind, when in items:
        days[local_day(when)][kind] += 1
    return days
