import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import construct as logic
from ..db import get_db
from .auth import current_student
from ..llm import LLMError, LLMUnavailable
from ..models import ErrorRecord, PhraseAttempt, Student
from ..schemas import (
    CheckIn,
    CheckOut,
    ConstructIn,
    ConstructOut,
    ExamplesOut,
    Level,
    SpeechCheckIn,
    SpeechCheckOut,
)
from ..textutil import utcnow

router = APIRouter(prefix="/api", tags=["construct"])
log = logging.getLogger("speakup.construct")

SPEECH_GREAT = 0.8
SPEECH_ALMOST = 0.55


@router.get("/construct/examples", response_model=ExamplesOut)
def construct_examples(level: Level = "A2") -> ExamplesOut:
    return ExamplesOut(examples=logic.examples(level))


@router.post("/construct", response_model=ConstructOut)
def construct(body: ConstructIn) -> ConstructOut:
    # Сначала банк: мгновенно, бесплатно и проверено учителем.
    phrase = logic.match_bank(body.native_text)
    if phrase:
        return ConstructOut(found=True, phrase=phrase)

    notice = None
    try:
        phrase = logic.generate_phrase(body.native_text, body.level)
    except LLMUnavailable:
        notice = "llm_unavailable"
    except LLMError as exc:
        log.warning("construct: %s", exc)
        notice = exc.code
    if phrase:
        return ConstructOut(found=True, phrase=phrase)
    return ConstructOut(found=False, suggestions=logic.examples(body.level), notice=notice)


@router.post("/construct/check", response_model=CheckOut)
def construct_check(body: CheckIn, user: Student = Depends(current_student), db: Session = Depends(get_db)) -> CheckOut:
    student = user
    if student.id != body.student_id:
        raise HTTPException(404, detail="student_not_found")

    phrase = body.phrase
    attempt = db.get(PhraseAttempt, body.attempt_id) if body.attempt_id else None
    if attempt is None or attempt.student_id != student.id:
        attempt = PhraseAttempt(
            student_id=student.id, native_text=phrase.native_text, target=phrase.target, ok=False
        )
        db.add(attempt)
        db.flush()

    result = logic.diagnose(phrase, body.assembled)
    attempt.assembled = result.sentence
    if result.ok:
        attempt.ok = True

    hint = result.hint
    if hint and hint.category:
        # Одна и та же ошибка в одной попытке считается один раз.
        already = db.scalar(
            select(ErrorRecord.id).where(
                ErrorRecord.phrase_attempt_id == attempt.id, ErrorRecord.category == hint.category
            )
        )
        if not already:
            db.add(
                ErrorRecord(
                    student_id=student.id,
                    source="phrase",
                    phrase_attempt_id=attempt.id,
                    category=hint.category,
                    student_text=result.sentence,
                    corrected=phrase.target,
                    explanation=hint.explanation_native,
                )
            )

    student.last_active_at = utcnow()
    db.commit()
    return CheckOut(ok=result.ok, attempt_id=attempt.id, sentence=result.sentence, hint=hint)


@router.post("/check-sentence", response_model=SpeechCheckOut)
def check_sentence(body: SpeechCheckIn, user: Student = Depends(current_student), db: Session = Depends(get_db)) -> SpeechCheckOut:
    candidates = [c for c in [body.spoken, *body.alternatives] if c.strip()]
    result = logic.score_speech(body.target, candidates)
    if result.score >= SPEECH_GREAT:
        feedback = "great"
    elif result.score >= SPEECH_ALMOST:
        feedback = "almost"
    else:
        feedback = "retry"

    if body.attempt_id:
        attempt = db.get(PhraseAttempt, body.attempt_id)
        if attempt and attempt.student_id == user.id and result.score >= (attempt.speech_score or 0):
            attempt.spoken = result.heard
            attempt.speech_score = result.score
            db.commit()

    return SpeechCheckOut(
        ok=feedback == "great",
        score=result.score,
        feedback=feedback,
        heard=result.heard,
        missing_words=result.missing,
    )
