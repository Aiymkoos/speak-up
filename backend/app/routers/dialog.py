from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import dialog as logic
from ..content.scenarios import SCENARIOS_BY_ID
from ..db import get_db
from ..models import Dialog, ErrorRecord, Student
from ..schemas import (
    DialogHintIn,
    DialogHintOut,
    DialogReviewIn,
    DialogReviewOut,
    DialogStartIn,
    DialogStartOut,
    DialogTurnIn,
    DialogTurnOut,
    ErrorItem,
    ScenarioOut,
)
from ..textutil import utcnow

router = APIRouter(prefix="/api/dialog", tags=["dialog"])

MOVE_ON = "OK, let's go on."


def _scenario(scenario_id: str) -> dict:
    scenario = SCENARIOS_BY_ID.get(scenario_id)
    if scenario is None:
        raise HTTPException(404, detail="scenario_not_found")
    return scenario


def _dialog(db: Session, dialog_id: int) -> tuple[Dialog, Student, dict]:
    dialog = db.get(Dialog, dialog_id)
    if dialog is None:
        raise HTTPException(404, detail="dialog_not_found")
    student = db.get(Student, dialog.student_id)
    return dialog, student, _scenario(dialog.scenario_id)


@router.post("/start", response_model=DialogStartOut)
def start(body: DialogStartIn, db: Session = Depends(get_db)) -> DialogStartOut:
    student = db.get(Student, body.student_id)
    if student is None:
        raise HTTPException(404, detail="student_not_found")
    scenario = _scenario(body.scenario_id)

    dialog = Dialog(student_id=student.id, scenario_id=scenario["id"], level=body.level)
    db.add(dialog)
    student.last_active_at = utcnow()
    db.commit()

    first = scenario["steps"][0]
    return DialogStartOut(
        dialog_id=dialog.id,
        scenario=ScenarioOut(**{k: scenario[k] for k in ScenarioOut.model_fields}),
        total_steps=logic.step_count(scenario),
        step_index=0,
        ai_line=logic.personalize(first["ai"], student.name),
        step_goal=first["goal"],
    )


@router.post("/turn", response_model=DialogTurnOut)
def turn(body: DialogTurnIn, db: Session = Depends(get_db)) -> DialogTurnOut:
    dialog, student, scenario = _dialog(db, body.dialog_id)
    steps = scenario["steps"]
    if body.step_index >= len(steps):
        raise HTTPException(400, detail="dialog_finished")

    result = logic.evaluate_turn(scenario, body.step_index, body.student_text, body.level, body.history, student.name)

    # Ошибки сохраняем для разбора и панели учителя (одинаковые в одном диалоге — один раз).
    for error in result.errors:
        exists = db.scalar(
            select(ErrorRecord.id).where(
                ErrorRecord.dialog_id == dialog.id,
                ErrorRecord.category == error.category,
                ErrorRecord.student_text == error.student_text,
            )
        )
        if not exists:
            db.add(
                ErrorRecord(
                    student_id=student.id,
                    source="dialog",
                    dialog_id=dialog.id,
                    category=error.category,
                    student_text=error.student_text,
                    corrected=error.corrected,
                    natural=error.natural,
                    explanation=error.explanation_native,
                )
            )

    dialog.turns += 1
    student.last_active_at = utcnow()

    # Ответ не по теме: персонаж переспрашивает. Со второй попытки идём дальше, чтобы не застревать.
    advance = result.fits or body.misses >= 1
    reaction = result.reaction if result.fits else MOVE_ON
    if not advance:
        db.commit()
        return DialogTurnOut(
            reply=result.reaction,
            fits=False,
            errors=result.errors,
            step_index=body.step_index,
            step_goal=steps[body.step_index]["goal"],
            done=False,
        )

    next_index = body.step_index + 1
    if next_index >= len(steps):
        dialog.completed = True
        dialog.finished_at = utcnow()
        db.commit()
        return DialogTurnOut(
            reply=f"{reaction} {logic.personalize(scenario['outro'], student.name)}",
            fits=result.fits,
            errors=result.errors,
            step_index=next_index,
            step_goal=None,
            done=True,
        )

    db.commit()
    nxt = steps[next_index]
    return DialogTurnOut(
        reply=f"{reaction} {logic.personalize(nxt['ai'], student.name)}",
        fits=result.fits,
        errors=result.errors,
        step_index=next_index,
        step_goal=nxt["goal"],
        done=False,
    )


@router.post("/hint", response_model=DialogHintOut)
def hint(body: DialogHintIn, db: Session = Depends(get_db)) -> DialogHintOut:
    dialog, student, scenario = _dialog(db, body.dialog_id)
    if body.step_index >= logic.step_count(scenario):
        raise HTTPException(400, detail="dialog_finished")
    dialog.hints_used += 1
    db.commit()
    return logic.build_hint(scenario, body.step_index, body.hint_level, student.name)


@router.post("/review", response_model=DialogReviewOut)
def review(body: DialogReviewIn, db: Session = Depends(get_db)) -> DialogReviewOut:
    dialog, _, _ = _dialog(db, body.dialog_id)
    records = db.scalars(
        select(ErrorRecord).where(ErrorRecord.dialog_id == dialog.id).order_by(ErrorRecord.id)
    ).all()
    errors = [
        ErrorItem(
            category=r.category,
            student_text=r.student_text,
            corrected=r.corrected,
            natural=r.natural,
            explanation_native=r.explanation,
        )
        for r in records
    ]
    if not dialog.finished_at:
        dialog.finished_at = utcnow()
        db.commit()
    return DialogReviewOut(
        top_errors=logic.pick_top_errors(errors),
        total_errors=len(errors),
        turns=dialog.turns,
        hints_used=dialog.hints_used,
    )
