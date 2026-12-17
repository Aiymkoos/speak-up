"""Привязка к школьной программе: учитель выбирает параллель и раздел, тренажёр подстраивает практику."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..content.curriculum import GRADES, UNITS
from ..db import get_db
from ..models import ClassPlan, Student
from ..schemas import Level, ScenarioOut
from ..textutil import utcnow
from .auth import check_teacher, current_student
from .teacher import ClassHeader, PinHeader

router = APIRouter(prefix="/api", tags=["curriculum"])


def unit_view(unit: dict) -> dict:
    return dict(id=unit["id"], grade=unit["grade"], title=unit["title"], scenarios=unit["scenarios"],
                pack=unit["pack"], words=[dict(en=en, ru=ru) for en, ru in unit["words"]])


def unit_for_room(db: Session, classroom_id: int) -> dict | None:
    plan = db.get(ClassPlan, classroom_id)
    unit = UNITS.get(plan.unit) if plan else None
    return unit_view(unit) if unit else None


@router.get("/curriculum")
def curriculum() -> list[dict]:
    return [dict(grade=g, units=[dict(id=u["id"], title=u["title"]) for u in units]) for g, units in GRADES.items()]


@router.get("/curriculum/mine")
def my_unit(student: Student = Depends(current_student), db: Session = Depends(get_db)) -> dict | None:
    return unit_for_room(db, student.classroom_id)


class LessonDialogIn(BaseModel):
    level: Level = "A2"


@router.post("/curriculum/dialog", response_model=ScenarioOut)
def lesson_dialog(body: LessonDialogIn, student: Student = Depends(current_student), db: Session = Depends(get_db)) -> ScenarioOut:
    """Диалог по теме урока: ИИ пишет его с лексикой раздела, без ИИ берётся набор темы."""
    from .dialog import create_custom

    unit = unit_for_room(db, student.classroom_id)
    if unit is None:
        raise HTTPException(404, detail="no_unit")
    words = [w["en"] for w in unit["words"]]
    return create_custom(db, student, unit["title"], body.level, unit["pack"] or "generic", words,
                         title=f"Урок: {unit['title']}")


class PlanIn(BaseModel):
    grade: int = Field(ge=5, le=9)
    unit: str = Field(max_length=32)


@router.get("/teacher/plan")
def get_plan(x_class_code: ClassHeader, x_teacher_pin: PinHeader, db: Session = Depends(get_db)) -> dict:
    room = check_teacher(db, x_class_code, x_teacher_pin)
    plan = db.get(ClassPlan, room.id)
    return dict(grade=plan.grade if plan else None, unit=unit_for_room(db, room.id))


@router.post("/teacher/plan")
def set_plan(body: PlanIn, x_class_code: ClassHeader, x_teacher_pin: PinHeader, db: Session = Depends(get_db)) -> dict:
    room = check_teacher(db, x_class_code, x_teacher_pin)
    unit = UNITS.get(body.unit)
    if unit is None or unit["grade"] != body.grade:
        raise HTTPException(422, detail="validation")
    plan = db.get(ClassPlan, room.id)
    if plan is None:
        plan = ClassPlan(classroom_id=room.id, grade=body.grade, unit=body.unit)
        db.add(plan)
    plan.grade, plan.unit, plan.updated_at = body.grade, body.unit, utcnow()
    db.commit()
    return dict(grade=plan.grade, unit=unit_view(unit))
