"""Демо-данные: один класс, 12 учеников, около трёх недель истории.

ВНИМАНИЕ: скрипт пересоздаёт все таблицы, существующие данные удаляются.

Запуск из папки backend:  .venv/Scripts/python seed.py
"""

import random
from datetime import datetime, time, timedelta

from app.content.error_examples import ERROR_EXAMPLES
from app.content.scenarios import SCENARIOS
from app.db import Base, SessionLocal, engine
from app.models import Classroom, Dialog, ErrorRecord, PhraseAttempt, Student
from app.textutil import clean_name, name_key, normalize_code, utcnow

RNG = random.Random(2026)

CLASS = {"code": "9A-2026", "name": "9 «А»", "pin": "1234", "level": "A2"}
HISTORY_DAYS = 20
SCHOOL_TZ_OFFSET = timedelta(hours=5)  # Казахстан, UTC+5
PHRASE_SHARE_OF_ERRORS = 0.65  # остальные ошибки — из диалогов

# имя, фраз, диалогов, сколько дней назад был последний раз, ошибки по категориям.
# Сюжет для демо: пропуск to be — частая проблема у 75% класса,
# Айдар ставит глагол в конец фразы, Нурсултан давно не заходил.
STUDENTS = [
    ("Айдар", 46, 7, 0, {"word_order": 14, "missing_be": 5, "articles": 4, "tense": 2, "question_form": 1}),
    ("Аружан", 58, 9, 0, {"articles": 4, "tense": 2, "prepositions": 2, "missing_be": 1}),
    ("Данияр", 31, 5, 1, {"missing_be": 9, "tense": 6, "articles": 2, "word_order": 2}),
    ("Мадина", 39, 6, 0, {"third_person_s": 8, "missing_be": 4, "articles": 2, "question_form": 2}),
    ("Нурсултан", 14, 2, 9, {"missing_be": 6, "word_order": 6, "articles": 3, "literal_translation": 2}),
    ("Алия", 35, 6, 1, {"question_form": 7, "missing_be": 3, "articles": 4, "word_order": 2}),
    ("Ерасыл", 27, 4, 2, {"literal_translation": 7, "missing_be": 5, "word_order": 4, "prepositions": 1}),
    ("Дана", 42, 7, 0, {"articles": 9, "missing_be": 3, "third_person_s": 2, "vocabulary": 1}),
    ("Тимур", 33, 5, 1, {"tense": 8, "word_order": 3, "missing_be": 2, "articles": 2}),
    ("Камила", 37, 6, 0, {"prepositions": 6, "articles": 4, "missing_be": 3, "word_order": 3}),
    ("Арман", 18, 3, 4, {"missing_be": 7, "articles": 5, "word_order": 3, "third_person_s": 2, "other": 1}),
    ("София", 52, 8, 0, {"articles": 2, "prepositions": 2, "tense": 1, "vocabulary": 1}),
]

# Параллельный класс для лиги «9 А против 9 Б».
CLASS_B = {"code": "9B-2026", "name": "9 «Б»", "pin": "5678", "level": "A2"}
STUDENTS_B = [
    ("Асель", 44, 6, 0, {"articles": 5, "missing_be": 3, "tense": 2}),
    ("Бекзат", 29, 4, 0, {"word_order": 6, "missing_be": 4, "prepositions": 2}),
    ("Гульназ", 51, 8, 0, {"third_person_s": 4, "articles": 3, "question_form": 2}),
    ("Жанибек", 22, 3, 2, {"missing_be": 8, "tense": 4, "literal_translation": 3}),
    ("Инкар", 38, 6, 1, {"prepositions": 5, "articles": 4, "missing_be": 2}),
    ("Мирас", 33, 5, 0, {"tense": 6, "word_order": 3, "question_form": 2}),
    ("Томирис", 47, 7, 0, {"articles": 3, "vocabulary": 2, "missing_be": 2}),
    ("Ержан", 16, 2, 6, {"missing_be": 6, "word_order": 5, "articles": 2}),
    ("Айгерим", 40, 6, 1, {"question_form": 5, "articles": 3, "third_person_s": 2}),
    ("Рустем", 26, 4, 1, {"literal_translation": 5, "missing_be": 3, "prepositions": 2}),
]

# Фразы, которые ученики собрали правильно (родной язык -> английский).
CORRECT_PHRASES = [
    (native, corrected) for items in ERROR_EXAMPLES.values() for native, _, corrected, _, _ in items
]


def random_time(min_days_ago: int, max_days_ago: int, now: datetime) -> datetime:
    """Случайное время урока или вечера по местному времени, сохранённое в UTC."""
    while True:
        days_ago = RNG.randint(min_days_ago, max_days_ago)
        day = (now + SCHOOL_TZ_OFFSET - timedelta(days=days_ago)).date()
        if day.weekday() == 6 and RNG.random() < 0.7:  # в воскресенье занимаются реже
            continue
        local = datetime.combine(day, time(RNG.randint(9, 20), RNG.randint(0, 59), RNG.randint(0, 59)))
        moment = local - SCHOOL_TZ_OFFSET
        if moment <= now:
            return moment


def add_error(db, student_id: int, category: str, when: datetime, source: str, **links) -> None:
    native, wrong, corrected, natural, explanation = RNG.choice(ERROR_EXAMPLES[category])
    db.add(
        ErrorRecord(
            student_id=student_id,
            created_at=when,
            source=source,
            category=category,
            student_text=wrong,
            corrected=corrected,
            natural=natural,
            explanation=explanation,
            **links,
        )
    )


def seed(drop: bool = True) -> None:
    """drop=False — только дописать демо-класс в пустую базу (так делает сервер при первом запуске)."""
    import app.main  # noqa: F401  регистрирует и таблицы роутеров (входы, задания): иначе drop_all падает на Postgres

    now = utcnow()
    if drop:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    with SessionLocal() as db:
        _seed_class(db, CLASS, STUDENTS, now)
        _seed_class(db, CLASS_B, STUDENTS_B, now)
        db.commit()

    total_errors = sum(sum(e.values()) for *_, e in STUDENTS)
    print(
        f"Готово: класс {CLASS['code']} (PIN {CLASS['pin']}), учеников: {len(STUDENTS)}, "
        f"фраз: {sum(s[1] for s in STUDENTS)}, диалогов: {sum(s[2] for s in STUDENTS)}, "
        f"ошибок: {total_errors}. Для лиги: {CLASS_B['code']} (PIN {CLASS_B['pin']})."
    )


def _seed_class(db, cls: dict, students: list, now: datetime) -> None:
    room = Classroom(
        code=normalize_code(cls["code"]),
        name=cls["name"],
        teacher_pin=cls["pin"],
        level=cls["level"],
    )
    db.add(room)
    db.flush()

    for name, n_phrases, n_dialogs, last_seen, errors in students:
        student = Student(
            classroom_id=room.id,
            name=clean_name(name),
            name_key=name_key(name),
            created_at=now - timedelta(days=HISTORY_DAYS + 1),
        )
        db.add(student)
        db.flush()
        moments: list[datetime] = []

        def when() -> datetime:
            t = random_time(last_seen, HISTORY_DAYS, now)
            moments.append(t)
            return t

        all_errors = [cat for cat, n in errors.items() for _ in range(n)]
        RNG.shuffle(all_errors)
        n_phrase_errors = min(round(len(all_errors) * PHRASE_SHARE_OF_ERRORS), n_phrases)
        phrase_errors = all_errors[:n_phrase_errors]
        dialog_errors = all_errors[n_phrase_errors:]

        # Конструктор: сначала попытки с ошибками, остальные — удачные.
        for i in range(n_phrases):
            t = when()
            if i < len(phrase_errors):
                category = phrase_errors[i]
                native, wrong, corrected, _, _ = RNG.choice(ERROR_EXAMPLES[category])
                attempt = PhraseAttempt(
                    student_id=student.id, created_at=t, native_text=native,
                    target=corrected, assembled=wrong, ok=False,
                )
                db.add(attempt)
                db.flush()
                add_error(db, student.id, category, t, "phrase", phrase_attempt_id=attempt.id)
            else:
                native, target = RNG.choice(CORRECT_PHRASES)
                db.add(
                    PhraseAttempt(
                        student_id=student.id, created_at=t, native_text=native,
                        target=target, assembled=target, ok=True, spoken=target,
                        speech_score=round(RNG.uniform(0.78, 1.0), 2),
                    )
                )

        # Диалоги: ошибки раскладываем по случайным диалогам ученика.
        dialogs = []
        for _ in range(n_dialogs):
            t = when()
            completed = RNG.random() < 0.85
            dialog = Dialog(
                student_id=student.id,
                scenario_id=RNG.choice(SCENARIOS)["id"],
                level=room.level,
                started_at=t,
                finished_at=t + timedelta(minutes=RNG.randint(3, 8)) if completed else None,
                turns=RNG.randint(4, 9),
                hints_used=RNG.randint(0, 4),
                completed=completed,
            )
            db.add(dialog)
            dialogs.append(dialog)
        db.flush()
        for category in dialog_errors:
            dialog = RNG.choice(dialogs)
            t = dialog.started_at + timedelta(minutes=RNG.randint(0, 3))
            add_error(db, student.id, category, t, "dialog", dialog_id=dialog.id)

        student.last_active_at = max(moments)


if __name__ == "__main__":
    seed()
