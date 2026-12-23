import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import activity
from .. import construct as logic
from ..care import needs_care
from ..speechcheck import grammar_slips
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
def construct_examples(level: Level = "A2", lang: Literal["ru", "kk"] = "ru") -> ExamplesOut:
    # В казахском интерфейсе показываем только казахские мысли, в русском чередуем оба языка.
    return ExamplesOut(examples=logic.examples(level, only_kk=lang == "kk"))


@router.post("/construct", response_model=ConstructOut)
def construct(body: ConstructIn) -> ConstructOut:
    if needs_care(body.native_text):
        return ConstructOut(found=False, care=True)
    # Сначала банк и правила: мгновенно и бесплатно. LLM нужен только для незнакомых слов.
    phrase, lang, unknown = logic.find_phrase(body.native_text)
    if phrase:
        return ConstructOut(found=True, phrase=logic.sign(phrase))

    if not any(c.isalpha() for c in body.native_text):  # «123», «???»: разбирать нечего
        suggestions, related = logic.similar(body.native_text, lang, body.level)
        return ConstructOut(found=False, suggestions=suggestions, related=related, notice="no_words")

    notice = None
    try:
        phrase = logic.generate_phrase(body.native_text, body.level)
    except LLMUnavailable:
        notice = "llm_unavailable"
    except LLMError as exc:
        log.warning("construct: %s", exc)
        notice = exc.code
    if phrase:
        return ConstructOut(found=True, phrase=logic.sign(phrase))
    suggestions, related = logic.similar(body.native_text, lang, body.level)
    return ConstructOut(found=False, suggestions=suggestions, related=related, notice=notice, unknown=unknown[:3])


@router.post("/construct/check", response_model=CheckOut)
def construct_check(body: CheckIn, user: Student = Depends(current_student), db: Session = Depends(get_db)) -> CheckOut:
    student = user
    # Кто ученик, решает токен: student_id в теле мог устареть после повторного входа.

    phrase = body.phrase
    if not logic.signed(phrase):
        raise HTTPException(400, detail="phrase_unknown")
    attempt = db.get(PhraseAttempt, body.attempt_id) if body.attempt_id else None
    if attempt is None or attempt.student_id != student.id or attempt.target != phrase.target:
        attempt = PhraseAttempt(
            student_id=student.id, native_text=phrase.native_text, target=phrase.target, ok=False
        )
        db.add(attempt)
        db.flush()

    result = logic.diagnose(phrase, body.assembled)
    attempt.assembled = result.sentence
    xp = 0
    if result.ok and not attempt.ok:
        done_today = db.scalar(select(func.count()).where(
            PhraseAttempt.student_id == student.id, PhraseAttempt.target == phrase.target, PhraseAttempt.ok.is_(True),
            PhraseAttempt.created_at >= activity.day_start_utc(activity.local_day(attempt.created_at or utcnow()))))
        xp = 0 if done_today else activity.XP["phrase"]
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
    return CheckOut(ok=result.ok, attempt_id=attempt.id, sentence=result.sentence, hint=hint, xp=xp)


@router.post("/check-sentence", response_model=SpeechCheckOut)
def check_sentence(body: SpeechCheckIn, user: Student = Depends(current_student), db: Session = Depends(get_db)) -> SpeechCheckOut:
    candidates = [c for c in [body.spoken, *body.alternatives] if c.strip()]
    result = logic.score_speech(body.target, candidates)
    errors = grammar_slips(body.target, result.heard) if result.score >= SPEECH_ALMOST else []
    if result.score >= SPEECH_GREAT and not errors:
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
        # Микрофон может не расслышать «a», поэтому в статистику идёт только набранный текст.
        if body.typed and attempt and attempt.student_id == user.id:
            seen = set(db.scalars(select(ErrorRecord.category).where(ErrorRecord.phrase_attempt_id == attempt.id)))
            for e in errors:
                if e.category not in seen:
                    seen.add(e.category)
                    db.add(ErrorRecord(student_id=user.id, source="typed", phrase_attempt_id=attempt.id, category=e.category,
                                       student_text=e.student_text, corrected=e.corrected, explanation=e.explanation_native))
            db.commit()

    return SpeechCheckOut(
        ok=feedback == "great",
        score=result.score,
        feedback=feedback,
        heard=result.heard,
        missing_words=result.missing,
        errors=errors,
    )
