from collections import defaultdict
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import activity, insights, report
from ..db import get_db
from ..textutil import utcnow
from ..exercises import generate as generate_exercises
from ..models import Classroom, Dialog, ErrorRecord, PhraseAttempt, Student
from ..schemas import (
    CategoryStat,
    ClassStatsOut,
    ClassTotals,
    ErrorExample,
    ExercisesIn,
    ExercisesOut,
    StudentCategory,
    StudentDetailOut,
    StudentRow,
)
from .auth import check_teacher

router = APIRouter(prefix="/api/teacher", tags=["teacher"])

# Ошибка считается «частой» у ученика, если встретилась столько раз или больше.
ISSUE_THRESHOLD = 3
EXAMPLES_PER_CATEGORY = 3

PinHeader = Annotated[str, Header(alias="X-Teacher-Pin")]
ClassHeader = Annotated[str, Header(alias="X-Class-Code")]


def _count_by_student(db: Session, column, ids: list[int]) -> dict[int, int]:
    rows = db.execute(
        select(column, func.count()).where(column.in_(ids)).group_by(column)
    ).all()
    return {sid: n for sid, n in rows}


@router.get("/class/{code}/stats", response_model=ClassStatsOut)
def class_stats(code: str, x_teacher_pin: PinHeader, db: Session = Depends(get_db)) -> ClassStatsOut:
    room = check_teacher(db, code, x_teacher_pin)
    students = db.scalars(
        select(Student).where(Student.classroom_id == room.id).order_by(Student.name)
    ).all()
    ids = [s.id for s in students]

    phrases = _count_by_student(db, PhraseAttempt.student_id, ids)
    dialogs = _count_by_student(db, Dialog.student_id, ids)

    per_student_cat: dict[int, dict[str, int]] = defaultdict(dict)
    rows = db.execute(
        select(ErrorRecord.student_id, ErrorRecord.category, func.count())
        .where(ErrorRecord.student_id.in_(ids))
        .group_by(ErrorRecord.student_id, ErrorRecord.category)
    ).all()
    for sid, cat, n in rows:
        per_student_cat[sid][cat] = n

    total_errors = sum(n for cats in per_student_cat.values() for n in cats.values())
    cat_errors: dict[str, int] = defaultdict(int)
    cat_students: dict[str, int] = defaultdict(int)
    for cats in per_student_cat.values():
        for cat, n in cats.items():
            cat_errors[cat] += n
            if n >= ISSUE_THRESHOLD:
                cat_students[cat] += 1

    n_students = len(students)
    categories = [
        CategoryStat(
            category=cat,
            errors=n,
            share_errors=round(n / total_errors, 3) if total_errors else 0.0,
            students_affected=cat_students[cat],
            share_students=round(cat_students[cat] / n_students, 3) if n_students else 0.0,
        )
        for cat, n in cat_errors.items()
    ]
    # «Ответ по ситуации» — не тема грамматики, поэтому он не заслоняет остальные.
    categories.sort(key=lambda c: (c.category != "context", c.students_affected, c.errors), reverse=True)

    return ClassStatsOut(
        class_code=room.code,
        class_name=room.name,
        level=room.level,
        threshold=ISSUE_THRESHOLD,
        totals=ClassTotals(
            students=n_students,
            phrases=sum(phrases.values()),
            dialogs=sum(dialogs.values()),
            errors=total_errors,
        ),
        students=[
            StudentRow(
                id=s.id,
                name=s.name,
                phrases=phrases.get(s.id, 0),
                dialogs=dialogs.get(s.id, 0),
                errors=sum(per_student_cat[s.id].values()),
                last_active=s.last_active_at,
            )
            for s in students
        ],
        categories=categories,
    )


@router.post("/exercises", response_model=ExercisesOut)
def exercises(body: ExercisesIn, x_teacher_pin: PinHeader, x_class_code: ClassHeader, db: Session = Depends(get_db)) -> ExercisesOut:
    check_teacher(db, x_class_code, x_teacher_pin)
    return generate_exercises(body.category, body.level, body.count)


@router.get("/student/{student_id}", response_model=StudentDetailOut)
def student_detail(
    student_id: int, x_teacher_pin: PinHeader, db: Session = Depends(get_db)
) -> StudentDetailOut:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(404, detail="student_not_found")
    room: Classroom = student.classroom
    check_teacher(db, room.code, x_teacher_pin)

    records = db.scalars(
        select(ErrorRecord)
        .where(ErrorRecord.student_id == student.id)
        .order_by(ErrorRecord.created_at.desc())
    ).all()
    grouped: dict[str, list[ErrorRecord]] = defaultdict(list)
    for r in records:
        grouped[r.category].append(r)

    categories = [
        StudentCategory(
            category=cat,
            count=len(items),
            examples=[
                ErrorExample(
                    student_text=r.student_text,
                    corrected=r.corrected,
                    natural=r.natural,
                    explanation_native=r.explanation,
                    source=r.source,
                    created_at=r.created_at,
                )
                for r in items[:EXAMPLES_PER_CATEGORY]
            ],
        )
        for cat, items in grouped.items()
    ]
    categories.sort(key=lambda c: c.count, reverse=True)

    return StudentDetailOut(
        weeks=insights.weeks(db, [student.id]),
        id=student.id,
        name=student.name,
        phrases=db.scalar(select(func.count()).where(PhraseAttempt.student_id == student.id)) or 0,
        dialogs=db.scalar(select(func.count()).where(Dialog.student_id == student.id)) or 0,
        errors=len(records),
        last_active=student.last_active_at,
        categories=categories,
    )


@router.get("/class/{code}/insights")
def class_insights(code: str, x_teacher_pin: PinHeader, db: Session = Depends(get_db)) -> dict:
    """Кому помочь, кого похвалить и как класс меняется по неделям."""
    return insights.build(db, check_teacher(db, code, x_teacher_pin))


def _report_days(days: int) -> int:
    if days not in report.PERIODS:
        raise HTTPException(422, detail="validation")
    return days


@router.get("/class/{code}/report")
def class_report(code: str, x_teacher_pin: PinHeader, days: int = 30, db: Session = Depends(get_db)) -> dict:
    room = check_teacher(db, code, x_teacher_pin)
    return report.build(db, room, _report_days(days))


@router.get("/class/{code}/report.xlsx")
def class_report_xlsx(code: str, x_teacher_pin: PinHeader, days: int = 30, db: Session = Depends(get_db)) -> Response:
    room = check_teacher(db, code, x_teacher_pin)
    data = report.to_xlsx(report.build(db, room, _report_days(days)))
    stamp = (utcnow() + activity.SCHOOL_TZ).strftime("%Y-%m-%d")
    ascii_name = f"speak-up-{room.code}-{stamp}.xlsx"
    nice = quote(f"Speak Up {room.name} {stamp}.xlsx")
    return Response(
        data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{nice}"},
    )
