from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import dialog as logic
from .. import ephemeral
from ..care import needs_care
from .. import topics
from .. import translate as translator
from ..config import settings
from ..content.scenarios import SCENARIOS_BY_ID
from ..content.topic_packs import PACKS
from ..db import get_db
from .auth import current_student
from ..models import CustomScenario, Dialog, ErrorRecord, Student
from ..schemas import (
    TranslateIn,
    TranslateOut,
    TopicPreviewIn,
    TopicPreviewOut,
    CustomTopicIn,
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




def _scenario(scenario_id: str, db: Session | None = None, student_id: int | None = None) -> dict:
    if scenario_id.startswith(topics.CUSTOM_PREFIX) and db is not None:
        suffix = scenario_id[len(topics.CUSTOM_PREFIX):]
        row = db.get(CustomScenario, int(suffix)) if suffix.isdigit() else None
        if row is None or row.student_id != student_id:
            raise HTTPException(404, detail="scenario_not_found")
        return topics.scenario_from_row(row)
    scenario = SCENARIOS_BY_ID.get(scenario_id)
    if scenario is None:
        raise HTTPException(404, detail="scenario_not_found")
    return scenario


def _dialog(db: Session, dialog_id: int, user: Student) -> tuple[Dialog, Student, dict]:
    dialog = db.get(Dialog, dialog_id)
    if dialog is None and settings.ephemeral_db and ephemeral.scenario_of(dialog_id):
        # Временная база: разговор начат на другом экземпляре сервера, продолжаем его здесь.
        dialog = Dialog(id=dialog_id, student_id=user.id, scenario_id=ephemeral.scenario_of(dialog_id))
        db.add(dialog)
        try:
            db.commit()
        except IntegrityError:  # его уже завёл параллельный запрос
            db.rollback()
            dialog = db.get(Dialog, dialog_id)
    if dialog is None:
        raise HTTPException(404, detail="dialog_not_found")
    student = db.get(Student, dialog.student_id)
    return dialog, student, _scenario(dialog.scenario_id, db, dialog.student_id)


def _save_errors(db: Session, dialog: Dialog, errors: list[ErrorItem]) -> None:
    for error in errors:
        exists = db.scalar(
            select(ErrorRecord.id).where(
                ErrorRecord.dialog_id == dialog.id,
                ErrorRecord.category == error.category,
                # Несколько неудачных ответов на одну реплику — одна ошибка «не по ситуации».
                ErrorRecord.corrected == error.corrected if error.category == "context"
                else ErrorRecord.student_text == error.student_text,
            )
        )
        if not exists:
            db.add(
                ErrorRecord(
                    student_id=dialog.student_id,
                    source="dialog",
                    dialog_id=dialog.id,
                    category=error.category,
                    student_text=error.student_text,
                    corrected=error.corrected,
                    natural=error.natural,
                    explanation=error.explanation_native,
                )
            )


def _scenario_out(scenario: dict) -> ScenarioOut:
    return ScenarioOut(**{k: scenario.get(k) for k in ScenarioOut.model_fields})


def create_custom(db: Session, student: Student, topic: str, level: str, pack_key: str | None = None,
                  words: list[str] | None = None, title: str | None = None) -> ScenarioOut:
    source, data = topics.build(topic, level, pack_key, words)
    if title:
        data["title"] = title
    row = CustomScenario(student_id=student.id, topic=topic.strip()[:120], source=source, data=data)
    db.add(row)
    db.commit()
    return _scenario_out(topics.scenario_from_row(row))


@router.post("/custom/preview", response_model=TopicPreviewOut)
def custom_preview(body: TopicPreviewIn, user: Student = Depends(current_student)) -> TopicPreviewOut:
    """Показать заранее, что получится из темы, чтобы не подменять её молча."""
    if needs_care(body.topic):
        return TopicPreviewOut(source="care")
    if not settings.llm_mock:
        return TopicPreviewOut(source="llm")
    key = topics.pick_pack(body.topic)
    if key is None:
        return TopicPreviewOut(source="generic", pack="generic")
    pack = PACKS[key]
    return TopicPreviewOut(source="pack", pack=key, title=pack["title"], emoji=pack["emoji"], goal=pack["goal"])


@router.post("/custom", response_model=ScenarioOut)
def custom(body: CustomTopicIn, user: Student = Depends(current_student), db: Session = Depends(get_db)) -> ScenarioOut:
    """Своя тема: собрать ролевой диалог по теме, которую написал ученик."""
    if body.pack is not None and body.pack != "generic" and body.pack not in PACKS:
        raise HTTPException(422, detail="validation")
    return create_custom(db, user, body.topic, body.level, pack_key=body.pack)


@router.get("/custom", response_model=list[ScenarioOut])
def my_custom(user: Student = Depends(current_student), db: Session = Depends(get_db)) -> list[ScenarioOut]:
    rows = db.scalars(select(CustomScenario).where(CustomScenario.student_id == user.id)
                      .order_by(CustomScenario.id.desc()).limit(6)).all()
    return [_scenario_out(topics.scenario_from_row(r)) for r in rows]


@router.post("/start", response_model=DialogStartOut)
def start(body: DialogStartIn, user: Student = Depends(current_student), db: Session = Depends(get_db)) -> DialogStartOut:
    student = user
    # Кто ученик, решает токен: student_id в теле мог устареть после повторного входа.
    scenario = _scenario(body.scenario_id, db, student.id)

    dialog = Dialog(student_id=student.id, scenario_id=scenario["id"], level=body.level)
    if settings.ephemeral_db:
        dialog.id = ephemeral.new_dialog_id(scenario["id"])
    db.add(dialog)
    student.last_active_at = utcnow()
    db.commit()

    first = scenario["steps"][0]
    return DialogStartOut(
        dialog_id=dialog.id,
        scenario=_scenario_out(scenario),
        total_steps=logic.step_count(scenario),
        step_index=0,
        ai_line=logic.personalize(first["ai"], student.name),
        step_goal=first["goal"],
    )


@router.post("/turn", response_model=DialogTurnOut)
def turn(body: DialogTurnIn, user: Student = Depends(current_student), db: Session = Depends(get_db)) -> DialogTurnOut:
    dialog, student, scenario = _dialog(db, body.dialog_id, user)
    if dialog.student_id != user.id:
        raise HTTPException(404, "dialog_not_found")
    steps = scenario["steps"]
    if dialog.completed or body.step_index >= len(steps):
        raise HTTPException(400, detail="dialog_finished")

    if needs_care(body.student_text):
        return DialogTurnOut(reply="I am worried about you. Please talk to an adult you trust.", fits=False, errors=[],
                             step_index=body.step_index, step_goal=steps[body.step_index]["goal"], done=False, care=True)

    result = logic.evaluate_turn(scenario, body.step_index, body.student_text, body.level, body.history, student.name)

    if not result.fits and not result.aside:
        step = steps[body.step_index]
        example = logic.personalize(step["full"], student.name)
        result.errors.insert(0, ErrorItem(category="context", student_text=body.student_text,
            corrected=example, natural=example,
            explanation_native=f"Задача шага — {step['goal'].lower()}. Попробуй ответить по образцу."))
    # Ошибки сохраняем для разбора и панели учителя (одинаковые в одном диалоге — один раз).
    _save_errors(db, dialog, result.errors)

    dialog.turns += 1
    student.last_active_at = utcnow()

    reaction = result.reaction
    if not result.fits:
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
def hint(body: DialogHintIn, user: Student = Depends(current_student), db: Session = Depends(get_db)) -> DialogHintOut:
    dialog, student, scenario = _dialog(db, body.dialog_id, user)
    if dialog.student_id != user.id:
        raise HTTPException(404, "dialog_not_found")
    if body.step_index >= logic.step_count(scenario):
        raise HTTPException(400, detail="dialog_finished")
    dialog.hints_used += 1
    db.commit()
    return logic.build_hint(scenario, body.step_index, body.hint_level, student.name)


@router.post("/review", response_model=DialogReviewOut)
def review(body: DialogReviewIn, user: Student = Depends(current_student), db: Session = Depends(get_db)) -> DialogReviewOut:
    dialog, _, _ = _dialog(db, body.dialog_id, user)
    if dialog.student_id != user.id:
        raise HTTPException(404, "dialog_not_found")
    if settings.ephemeral_db:
        _save_errors(db, dialog, body.errors)
        dialog.turns = max(dialog.turns, body.turns)
        dialog.hints_used = max(dialog.hints_used, body.hints_used)
        db.commit()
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


@router.post("/translate", response_model=TranslateOut)
def translate(body: TranslateIn, user: Student = Depends(current_student), db: Session = Depends(get_db)) -> TranslateOut:
    """Перевод реплики персонажа на язык интерфейса."""
    dialog, student, scenario = _dialog(db, body.dialog_id, user)
    if student.id != user.id:
        raise HTTPException(404, detail="dialog_not_found")
    city = topics.city_for(scenario.get("topic", "")) if scenario.get("topic") else None
    text, complete = translator.translate(body.text, logic.english_name(student.name), city, body.lang)
    return TranslateOut(text=text, complete=complete)
