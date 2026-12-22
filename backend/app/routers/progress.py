"""Мотивация: очки, уровни персонажа, серии, цель дня, награды и лиги классов."""

from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import activity
from ..db import get_db
from ..models import Classroom, ClassOwner, Student, StudentLevel
from ..schemas import LevelIn
from .auth import check_teacher, current_student
from .teacher import ClassHeader, PinHeader

router = APIRouter(prefix="/api", tags=["progress"])

DAILY_GOAL = {"phrases": 5, "dialogs": 1}
WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

# Уровни персонажа: (порог очков, название, эмодзи).
LEVELS = [
    (0, "Новичок", "🐣"),
    (100, "Смельчак", "🐥"),
    (250, "Болтун", "🦜"),
    (500, "Собеседник", "🦊"),
    (900, "Знаток", "🦉"),
    (1400, "Оратор", "🦁"),
    (2100, "Полиглот", "🐉"),
    (3000, "Легенда", "👑"),
]

CHALLENGE_PER_STUDENT = 2  # командный челлендж недели: по 2 разговора на ученика


def level_for(xp: int) -> dict:
    index = max(i for i, (threshold, *_) in enumerate(LEVELS) if xp >= threshold)
    threshold, title, emoji = LEVELS[index]
    nxt = LEVELS[index + 1] if index + 1 < len(LEVELS) else None
    return dict(n=index + 1, title=title, emoji=emoji, start=threshold,
                next=nxt[0] if nxt else None, next_title=nxt[1] if nxt else None)


def goal_done(day_counts: dict[str, int]) -> bool:
    return (day_counts.get("phrase", 0) >= DAILY_GOAL["phrases"]
            and day_counts.get("dialog", 0) + day_counts.get("pair", 0) >= DAILY_GOAL["dialogs"])


def streaks(active_days: set[date], today: date) -> tuple[int, int]:
    """Текущая серия (жива, если занимался сегодня или вчера) и лучшая серия."""
    best = run = 0
    previous = None
    for day in sorted(active_days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        best = max(best, run)
        previous = day
    current = 0
    day = today if today in active_days else today - timedelta(days=1)
    while day in active_days:
        current += 1
        day -= timedelta(days=1)
    return current, best


def homework_xp(db: Session, student_id: int) -> int:
    from .practice import Result

    return (db.scalar(select(func.sum(Result.correct)).where(Result.student_id == student_id)) or 0) * activity.XP_HOMEWORK_TASK


def student_progress(db: Session, student: Student) -> dict:
    items = activity.events(db, [student.id])
    by_day = activity.counts_by_day(items)
    today = activity.today()
    goal_days = {d for d, counts in by_day.items() if goal_done(counts)}
    totals: dict[str, int] = defaultdict(int)
    for _, kind, _ in items:
        totals[kind] += 1
    xp = sum(activity.XP[k] * n for k, n in totals.items()) + homework_xp(db, student.id) + activity.XP_DAILY_GOAL * len(goal_days)
    current, best = streaks(set(by_day), today)
    counts_today = by_day.get(today, {})
    monday = activity.week_start(today)
    week = [
        dict(day=(monday + timedelta(days=i)).isoformat(), label=WEEKDAYS[i],
             active=(monday + timedelta(days=i)) in by_day, goal=(monday + timedelta(days=i)) in goal_days,
             today=monday + timedelta(days=i) == today)
        for i in range(7)
    ]
    badges = [
        dict(id="first_dialog", emoji="💬", title="Первый разговор", hint="Заверши любой диалог", earned=totals["dialog"] + totals["pair"] >= 1),
        dict(id="phrases50", emoji="🧩", title="50 фраз", hint="Собери 50 фраз верно", earned=totals["phrase"] >= 50),
        dict(id="streak3", emoji="🔥", title="3 дня подряд", hint="Занимайся три дня подряд", earned=best >= 3),
        dict(id="streak7", emoji="🏅", title="Неделя без пропусков", hint="Занимайся семь дней подряд", earned=best >= 7),
        dict(id="goals5", emoji="🎯", title="5 целей дня", hint="Выполни цель дня пять раз", earned=len(goal_days) >= 5),
        dict(id="rapid10", emoji="⚡", title="Быстрая реакция", hint="10 быстрых ответов вовремя и по теме", earned=totals["rapid"] >= 10),
        dict(id="pair", emoji="🤝", title="Разговор с одноклассником", hint="Заверши диалог в паре", earned=totals["pair"] >= 1),
    ]
    return dict(
        xp=xp,
        level=level_for(xp),
        streak=current,
        best_streak=best,
        streak_today=today in by_day,
        today=dict(
            phrases=counts_today.get("phrase", 0),
            dialogs=counts_today.get("dialog", 0) + counts_today.get("pair", 0),
            rapid=counts_today.get("rapid", 0),
            goal=DAILY_GOAL,
            done=today in goal_days,
            bonus=activity.XP_DAILY_GOAL,
        ),
        totals=dict(phrases=totals["phrase"], dialogs=totals["dialog"], rapid=totals["rapid"], pairs=totals["pair"]),
        week=week,
        badges=badges,
    )


@router.get("/progress/me")
def my_progress(student: Student = Depends(current_student), db: Session = Depends(get_db)) -> dict:
    return student_progress(db, student)


@router.post("/progress/level")
def set_level(body: LevelIn, student: Student = Depends(current_student), db: Session = Depends(get_db)) -> dict:
    db.merge(StudentLevel(student_id=student.id, level=body.level))
    db.commit()
    return dict(level=body.level)


def league(db: Session, room: Classroom, show_names: bool = True) -> dict:
    """Лига недели: классы одного учителя (у демо-классов — демо-классы). Место — по очкам на одного ученика, чтобы маленький класс не проигрывал большому."""
    today = activity.today()
    monday = activity.week_start(today)
    since = activity.day_start_utc(monday)
    # Чужие классы не показываем: их названия и активность другого учителя не касаются.
    owner_row = db.get(ClassOwner, room.id)
    owned = select(ClassOwner.classroom_id)
    same = Classroom.id.in_(owned.where(ClassOwner.teacher_id == owner_row.teacher_id)) if owner_row else Classroom.id.not_in(owned)
    classes = db.scalars(select(Classroom).where(same).order_by(Classroom.name)).all()
    students = db.execute(select(Student.id, Student.classroom_id, Student.name)
                          .where(Student.classroom_id.in_([c.id for c in classes]))).all()
    members: dict[int, list[int]] = defaultdict(list)
    names = {}
    for sid, cid, name in students:
        members[cid].append(sid)
        names[sid] = name
    items = activity.events(db, list(names), since)
    owner = {sid: cid for sid, cid, _ in students}
    per_class: dict[int, dict] = defaultdict(lambda: dict(xp=0, phrases=0, dialogs=0, rapid=0, active=set()))
    per_student: dict[int, int] = defaultdict(int)
    for sid, kind, _ in items:
        row = per_class[owner[sid]]
        row["xp"] += activity.XP[kind]
        row["active"].add(sid)
        if kind == "phrase":
            row["phrases"] += 1
        elif kind in ("dialog", "pair"):
            row["dialogs"] += 1
        else:
            row["rapid"] += 1
        per_student[sid] += activity.XP[kind]

    table = []
    for c in classes:
        size = len(members[c.id])
        if not size:
            continue
        row = per_class[c.id]
        table.append(dict(
            class_code=c.code if c.id == room.id else None,
            class_name=c.name, mine=c.id == room.id, students=size, active=len(row["active"]),
            xp=row["xp"], xp_per_student=round(row["xp"] / size, 1),
            phrases=row["phrases"], dialogs=row["dialogs"], rapid=row["rapid"],
        ))
    table.sort(key=lambda r: (r["xp_per_student"], r["xp"]), reverse=True)
    for i, row in enumerate(table):  # при равном счёте место общее
        tie = i and round(table[i - 1]["xp_per_student"]) == round(row["xp_per_student"])
        row["place"] = table[i - 1]["place"] if tie else i + 1
    mine = next((r for r in table if r["mine"]), None)
    target = CHALLENGE_PER_STUDENT * len(members[room.id])
    top = sorted(members[room.id], key=lambda sid: per_student.get(sid, 0), reverse=True)[:5]
    return dict(
        week_start=monday.isoformat(),
        days_left=6 - today.weekday(),
        table=table[:10] if not mine or mine["place"] <= 10 else table[:9] + [mine],
        place=mine["place"] if mine else None,
        total_classes=len(table),
        challenge=dict(
            title="Неделя разговоров",
            per_student=CHALLENGE_PER_STUDENT,
            done=mine["dialogs"] if mine else 0,
            target=target,
        ),
        top=[dict(name=names[sid] if show_names else None, xp=per_student.get(sid, 0)) for sid in top if per_student.get(sid, 0)],
    )


@router.get("/league")
def student_league(student: Student = Depends(current_student), db: Session = Depends(get_db)) -> dict:
    return league(db, student.classroom)


@router.get("/teacher/league")
def teacher_league(x_class_code: ClassHeader, x_teacher_pin: PinHeader, db: Session = Depends(get_db)) -> dict:
    return league(db, check_teacher(db, x_class_code, x_teacher_pin))
