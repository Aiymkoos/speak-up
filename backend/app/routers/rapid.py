"""Режим «Без перевода в голове»: реплика собеседника и несколько секунд, чтобы начать отвечать."""

import random

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import grammar, intent
from ..activity import XP
from ..content.scenarios import SCENARIOS, SCENARIOS_BY_ID
from ..db import get_db
from ..dialog import english_name, personalize
from ..models import ErrorRecord, RapidAttempt, Student
from ..schemas import ErrorItem, Level
from ..care import needs_care
from ..textutil import utcnow
from .auth import current_student

router = APIRouter(prefix="/api/rapid", tags=["rapid"])

SECONDS = {"A1": 7, "A2": 6, "B1": 5}
ROUND_SIZE = 8


class RapidItem(BaseModel):
    scenario_id: str
    step_index: int
    title: str
    character: str
    line: str
    goal: str


class RapidRoundOut(BaseModel):
    seconds: int
    items: list[RapidItem]


class RapidAnswerIn(BaseModel):
    scenario_id: str = Field(max_length=32)
    step_index: int = Field(ge=0, le=20)
    text: str = Field(default="", max_length=300)
    reaction_ms: int | None = Field(default=None, ge=0, le=120000)
    seconds: int = Field(default=6, ge=3, le=10)


class RapidAnswerOut(BaseModel):
    ok: bool
    in_time: bool
    reaction_ms: int | None
    sample: str
    goal: str
    errors: list[ErrorItem]
    xp: int
    care: bool = False


def round_items(student: Student, scenario_ids: list[str] | None = None, count: int = ROUND_SIZE) -> list[RapidItem]:
    """Случайные шаги разных ситуаций. Если задана тема урока, её ситуации идут в приоритете."""
    pool = [(s, i) for s in SCENARIOS for i in range(len(s["steps"]))]
    random.shuffle(pool)
    if scenario_ids:
        pool.sort(key=lambda item: item[0]["id"] not in scenario_ids)
    picked, per_scene = [], {}
    for scenario, index in pool:
        # Не больше двух шагов одной ситуации в раунде, чтобы вопросы не повторялись по смыслу.
        if per_scene.get(scenario["id"], 0) >= 2:
            continue
        per_scene[scenario["id"]] = per_scene.get(scenario["id"], 0) + 1
        step = scenario["steps"][index]
        picked.append(RapidItem(
            scenario_id=scenario["id"], step_index=index, title=scenario["title"],
            character=scenario["character"], line=personalize(step["ai"], student.name), goal=step["goal"],
        ))
        if len(picked) == count:
            break
    return picked


@router.get("/round", response_model=RapidRoundOut)
def new_round(level: Level = "A2", student: Student = Depends(current_student), db: Session = Depends(get_db)) -> RapidRoundOut:
    from .curriculum import unit_for_room  # тема урока, если учитель её выбрал

    unit = unit_for_room(db, student.classroom_id)
    return RapidRoundOut(seconds=SECONDS[level], items=round_items(student, unit["scenarios"] if unit else None))


@router.post("/answer", response_model=RapidAnswerOut)
def answer(body: RapidAnswerIn, student: Student = Depends(current_student), db: Session = Depends(get_db)) -> RapidAnswerOut:
    scenario = SCENARIOS_BY_ID.get(body.scenario_id)
    if scenario is None or body.step_index >= len(scenario["steps"]):
        raise HTTPException(404, detail="scenario_not_found")
    step = scenario["steps"][body.step_index]
    text = body.text.strip()
    if needs_care(text):
        return RapidAnswerOut(ok=False, in_time=False, reaction_ms=None, sample=personalize(step["full"], student.name), goal=step["goal"],
                              errors=[], xp=0, care=True)
    in_time = body.reaction_ms is not None and body.reaction_ms <= body.seconds * 1000
    ok = bool(text) and intent.fits(scenario["id"], body.step_index, text, english_name(student.name), natural=True)

    errors: list[ErrorItem] = []
    if text:
        corrected, found = grammar.analyze(text)
        errors = [ErrorItem(category=f.category, student_text=text, corrected=corrected, natural=None,
                            explanation_native=f.explanation) for f in found]
    sample = personalize(step["full"], student.name)
    for error in errors:
        db.add(ErrorRecord(student_id=student.id, source="rapid", category=error.category,
                           student_text=error.student_text, corrected=error.corrected,
                           natural=sample, explanation=error.explanation_native))
    db.add(RapidAttempt(student_id=student.id, scenario_id=scenario["id"], step_index=body.step_index,
                        text=text, in_time=in_time, ok=ok, reaction_ms=body.reaction_ms))
    student.last_active_at = utcnow()
    db.commit()
    return RapidAnswerOut(ok=ok, in_time=in_time, reaction_ms=body.reaction_ms, sample=sample, goal=step["goal"],
                          errors=errors, xp=XP["rapid"] if ok and in_time else 0)
