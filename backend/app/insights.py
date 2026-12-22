"""Что учителю важно увидеть первым: кому нужна помощь, кто вырос и как класс меняется по неделям."""

from collections import Counter, defaultdict
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import activity
from .models import Classroom, ErrorRecord, PhraseAttempt, Student
from .report import CATEGORY_LABELS, most_common

WEEKS = 5
SILENT_DAYS = 7  # не заходил столько дней — пора спросить
STUCK_ERRORS = 4  # столько одинаковых ошибок за две недели — тему стоит разобрать
MIN_PHRASES = 5  # меньше попыток за неделю — точность ещё ничего не значит
SHIFT = 15  # на сколько пунктов должна измениться точность, чтобы об этом говорить


def _pct(ok: int, total: int) -> int | None:
    return round(100 * ok / total) if total else None


def _phrases_by_week(db: Session, ids: list[int], first) -> dict[int, dict]:
    """Ученик → понедельник недели → [верно с первого раза, всего, верно в итоге]."""
    out: dict[int, dict] = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    query = select(PhraseAttempt.student_id, PhraseAttempt.created_at, PhraseAttempt.ok, activity.first_try(ids)).where(
        PhraseAttempt.student_id.in_(ids), PhraseAttempt.created_at >= activity.day_start_utc(first))
    for sid, when, ok, clean in db.execute(query):
        cell = out[sid][activity.week_start(activity.local_day(when))]
        cell[0] += bool(clean)
        cell[1] += 1
        cell[2] += bool(ok)
    return out


def weeks(db: Session, ids: list[int], phrases: dict | None = None) -> list[dict]:
    """Последние недели по порядку: сколько сделано и с какой точностью."""
    monday = activity.week_start()
    first = monday - timedelta(weeks=WEEKS - 1)
    phrases = _phrases_by_week(db, ids, first) if phrases is None else phrases
    talks: Counter = Counter()
    active = defaultdict(set)
    for sid, kind, when in activity.events(db, ids, activity.day_start_utc(first)):
        week = activity.week_start(activity.local_day(when))
        active[week].add(sid)
        if kind in ("dialog", "pair"):
            talks[week] += 1
    rows = []
    for i in range(WEEKS):
        week = first + timedelta(weeks=i)
        clean = sum(p[week][0] for p in phrases.values() if week in p)
        ok = sum(p[week][2] for p in phrases.values() if week in p)
        total = sum(p[week][1] for p in phrases.values() if week in p)
        rows.append(dict(start=week.isoformat(), current=week == monday, phrases=ok, tries=total,
                         accuracy=_pct(clean, total), dialogs=talks[week], active=len(active[week])))
    return rows


def build(db: Session, room: Classroom) -> dict:
    from .routers.practice import homework_status

    students = db.scalars(select(Student).where(Student.classroom_id == room.id).order_by(Student.name)).all()
    ids = [s.id for s in students]
    today = activity.today()
    monday = activity.week_start(today)
    phrases = _phrases_by_week(db, ids, monday - timedelta(weeks=WEEKS - 1))

    recent: dict[int, Counter] = defaultdict(Counter)
    since = activity.day_start_utc(today - timedelta(days=14))
    for sid, cat in db.execute(select(ErrorRecord.student_id, ErrorRecord.category).where(
            ErrorRecord.student_id.in_(ids), ErrorRecord.created_at >= since)):
        recent[sid][cat] += 1

    missed: Counter = Counter()
    for sheet in homework_status(db, room):
        if sheet["overdue"]:
            missed.update(row["id"] for row in sheet["waiting"])

    help_rows, praise, not_started = [], [], []
    for s in students:
        reasons = []
        seen = activity.local_day(s.last_active_at) if s.last_active_at else None
        silent = (today - seen).days if seen else None
        if silent is None:
            not_started.append(dict(id=s.id, name=s.name))
        elif silent >= SILENT_DAYS:
            reasons.append(dict(kind="silent", weight=3 + silent / 10, days=silent))
        if missed[s.id]:
            reasons.append(dict(kind="homework", weight=3 + missed[s.id], count=missed[s.id]))
        category, count = most_common(recent[s.id]) or (None, 0)
        if count >= STUCK_ERRORS:
            reasons.append(dict(kind="stuck", weight=1 + count / 4, count=count, category=category, label=CATEGORY_LABELS.get(category, category)))
        # Сравниваем две последние недели, в которых фраз достаточно для вывода.
        history = [(w, *phrases[s.id][w][:2]) for w in sorted(phrases[s.id]) if phrases[s.id][w][1] >= MIN_PHRASES] if s.id in phrases else []
        if len(history) >= 2 and history[-1][0] >= monday - timedelta(weeks=1):
            before, after = _pct(*history[-2][1:]), _pct(*history[-1][1:])
            if before - after >= SHIFT:
                reasons.append(dict(kind="drop", weight=2 + (before - after) / 20, before=before, after=after))
            elif after - before >= SHIFT:
                praise.append(dict(id=s.id, name=s.name, before=before, after=after))
        if reasons:
            reasons.sort(key=lambda r: -r["weight"])
            help_rows.append(dict(id=s.id, name=s.name, weight=sum(r["weight"] for r in reasons), reasons=reasons))
    help_rows.sort(key=lambda r: -r["weight"])
    praise.sort(key=lambda r: r["before"] - r["after"])
    return dict(help=help_rows, praise=praise[:5], not_started=not_started, weeks=weeks(db, ids, phrases), students=len(students))
