"""Отчёт по классу за период: для СОР/СОЧ и итогов четверти. Отдаётся как JSON (печать в PDF) и как .xlsx."""

from collections import Counter, defaultdict
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import activity
from .models import Classroom, Dialog, ErrorRecord, PairRoom, PhraseAttempt, RapidAttempt, Student
from .textutil import utcnow
from .xlsx import workbook

CATEGORY_LABELS = {
    "word_order": "Порядок слов",
    "missing_be": "Пропуск to be",
    "articles": "Артикли",
    "tense": "Времена",
    "third_person_s": "-s в 3-м лице",
    "question_form": "Вопросы без do/does",
    "literal_translation": "Дословный перевод",
    "prepositions": "Предлоги",
    "vocabulary": "Выбор слова",
    "context": "Ответ по ситуации",
    "other": "Другое",
}

PERIODS = {7: "последние 7 дней", 30: "последние 30 дней", 70: "четверть (10 недель)", 0: "всё время"}
ISSUE_THRESHOLD = 3


def _pct(part: int, whole: int) -> int | None:
    return round(100 * part / whole) if whole else None


def most_common(errors: Counter) -> tuple[str, int] | None:
    """Самая частая тема. Ответ не по ситуации — не грамматика: называем его, только если других ошибок нет."""
    language = Counter({cat: n for cat, n in errors.items() if cat != "context"})
    return next(iter((language or errors).most_common(1)), None)


def build(db: Session, room: Classroom, days: int) -> dict:
    from .routers.practice import Result, Set, targets_of  # таблицы ДЗ объявлены в роутере

    now = utcnow()
    since = now - timedelta(days=days) if days else None
    students = db.scalars(select(Student).where(Student.classroom_id == room.id).order_by(Student.name)).all()
    ids = [s.id for s in students]

    def counted(column_student, column_time, *conditions):
        query = select(column_student, func.count()).where(column_student.in_(ids), *conditions)
        if since is not None:
            query = query.where(column_time >= since)
        return dict(db.execute(query.group_by(column_student)).all())

    phrases = counted(PhraseAttempt.student_id, PhraseAttempt.created_at)
    phrases_ok = counted(PhraseAttempt.student_id, PhraseAttempt.created_at, PhraseAttempt.ok.is_(True))
    # Точность — доля фраз, собранных верно с первого раза: исправленная ошибка её не поднимает.
    first_try = counted(PhraseAttempt.student_id, PhraseAttempt.created_at, activity.first_try(ids))
    dialogs = counted(Dialog.student_id, Dialog.started_at, Dialog.completed.is_(True))
    rapid = counted(RapidAttempt.student_id, RapidAttempt.created_at)
    rapid_ok = counted(RapidAttempt.student_id, RapidAttempt.created_at,
                       RapidAttempt.ok.is_(True), RapidAttempt.in_time.is_(True))

    pairs: Counter = Counter()
    query = select(PairRoom.host_id, PairRoom.guest_id).where(
        PairRoom.classroom_id == room.id, PairRoom.status == "done", PairRoom.finished_at.is_not(None))
    if since is not None:
        query = query.where(PairRoom.finished_at >= since)
    for host, guest in db.execute(query):
        pairs[host] += 1
        if guest:
            pairs[guest] += 1

    query = select(ErrorRecord.student_id, ErrorRecord.category).where(ErrorRecord.student_id.in_(ids))
    if since is not None:
        query = query.where(ErrorRecord.created_at >= since)
    per_student: dict[int, Counter] = defaultdict(Counter)
    for sid, cat in db.execute(query):
        per_student[sid][cat] += 1

    # Домашние задания класса: у результатов нет даты, поэтому в отчёт входят все выданные задания.
    sheets = db.scalars(select(Set).filter_by(room=room.id, owner=None, published=True).order_by(Set.id)).all()
    results = defaultdict(dict)
    if sheets:
        for set_id, sid, correct in db.execute(
            select(Result.set_id, Result.student_id, Result.correct).where(Result.set_id.in_([s.id for s in sheets]))
        ):
            results[sid][set_id] = correct
    targets = targets_of(db, [s.id for s in sheets])
    totals_by_set = {s.id: len(s.tasks) for s in sheets}

    xp = activity.xp_by_student(activity.events(db, ids, since))

    rows = []
    for s in students:
        errors = per_student[s.id]
        done = results.get(s.id, {})
        hw_pct = _pct(sum(done.values()), sum(totals_by_set[k] for k in done)) if done else None
        top = most_common(errors)
        rows.append(dict(
            id=s.id,
            name=s.name,
            phrases=phrases.get(s.id, 0),
            phrases_ok=phrases_ok.get(s.id, 0),
            accuracy=_pct(first_try.get(s.id, 0), phrases.get(s.id, 0)),
            dialogs=dialogs.get(s.id, 0),
            rapid=rapid.get(s.id, 0),
            rapid_ok=rapid_ok.get(s.id, 0),
            pairs=pairs.get(s.id, 0),
            errors=sum(errors.values()),
            top_error=CATEGORY_LABELS.get(top[0], top[0]) if top else None,
            homework_done=len(done),
            homework_total=sum(1 for h in sheets if h.id not in targets or s.id in targets[h.id]),
            homework_pct=hw_pct,
            xp=xp.get(s.id, 0),
            last_active=s.last_active_at.isoformat() if s.last_active_at else None,
        ))

    class_errors: Counter = Counter()
    affected: Counter = Counter()
    for counter in per_student.values():
        class_errors.update(counter)
        for cat, n in counter.items():
            if n >= ISSUE_THRESHOLD:
                affected[cat] += 1
    categories = [
        dict(category=cat, label=CATEGORY_LABELS.get(cat, cat), errors=n,
             students_affected=affected[cat], share_students=_pct(affected[cat], len(students)))
        for cat, n in sorted(class_errors.items(), key=lambda kv: (kv[0] != "context", affected[kv[0]], kv[1]), reverse=True)
    ]
    homework = [
        dict(id=s.id, tasks=len(s.tasks),
             title=" + ".join(CATEGORY_LABELS.get(c, c) for c in dict.fromkeys(t.get("category") for t in s.tasks if t.get("category"))),
             assigned=len(targets.get(s.id, ids)),
             submitted=sum(1 for r in results.values() if s.id in r),
             average_pct=_pct(sum(r[s.id] for r in results.values() if s.id in r),
                              len(s.tasks) * sum(1 for r in results.values() if s.id in r)))
        for s in sheets
    ]
    active = sum(1 for r in rows if r["phrases"] or r["dialogs"] or r["rapid"] or r["pairs"])
    local_now = now + activity.SCHOOL_TZ
    return dict(
        class_code=room.code,
        class_name=room.name,
        level=room.level,
        days=days,
        period=PERIODS.get(days, f"последние {days} дней"),
        generated_at=local_now.strftime("%d.%m.%Y %H:%M"),
        totals=dict(
            students=len(students),
            active=active,
            phrases=sum(phrases.values()),
            phrases_ok=sum(phrases_ok.values()),
            accuracy=_pct(sum(first_try.values()), sum(phrases.values())),
            dialogs=sum(dialogs.values()),
            rapid=sum(rapid.values()),
            pairs=sum(pairs.values()) // 2,
            errors=sum(class_errors.values()),
        ),
        students=rows,
        categories=categories,
        homework=homework,
    )


def to_xlsx(report: dict) -> bytes:
    t = report["totals"]
    summary = [
        ["Отчёт Speak Up", ""],
        ["Класс", report["class_name"]],
        ["Код класса", report["class_code"]],
        ["Уровень", report["level"]],
        ["Период", report["period"]],
        ["Сформирован", report["generated_at"]],
        ["", ""],
        ["Показатель", "Значение"],
        ["Учеников", t["students"]],
        ["Занимались в период", t["active"]],
        ["Попыток собрать фразу", t["phrases"]],
        ["Фраз собрано верно", t["phrases_ok"]],
        ["Собрано с первого раза, %", t["accuracy"] if t["accuracy"] is not None else "—"],
        ["Диалогов завершено", t["dialogs"]],
        ["Быстрых ответов", t["rapid"]],
        ["Диалогов в парах", t["pairs"]],
        ["Ошибок найдено", t["errors"]],
    ]
    students = [["Ученик", "Попыток фраз", "Фраз верно", "С первого раза, %", "Диалоги", "Быстрые ответы",
                 "Вовремя и по теме", "Диалоги в парах", "Ошибки", "Частая ошибка",
                 "ДЗ сдано", "ДЗ выдано", "ДЗ, % верных", "Очки за период", "Последний вход"]]
    for r in report["students"]:
        students.append([
            r["name"], r["phrases"], r["phrases_ok"], r["accuracy"] if r["accuracy"] is not None else "—",
            r["dialogs"], r["rapid"], r["rapid_ok"], r["pairs"], r["errors"], r["top_error"] or "—",
            r["homework_done"], r["homework_total"], r["homework_pct"] if r["homework_pct"] is not None else "—",
            r["xp"], (r["last_active"] or "—").replace("T", " ")[:16],
        ])
    errors = [["Тема ошибки", "Ошибок", "Учеников с частой ошибкой", "Доля класса, %"]]
    errors += [[c["label"], c["errors"], c["students_affected"], c["share_students"] or 0] for c in report["categories"]]
    homework = [["Задание", "Заданий в наборе", "Сдали", "Средний результат, %"]]
    homework += [[f"ДЗ: {h['title']}" if h.get("title") else f"ДЗ №{h['id']}", h["tasks"], h["submitted"],
                  h["average_pct"] if h["average_pct"] is not None else "—"] for h in report["homework"]]
    return workbook([
        dict(name="Сводка", rows=summary, widths=[30, 28], header_rows={0, 7}),
        dict(name="Ученики", rows=students, widths=[22] + [13] * 13 + [18]),
        dict(name="Ошибки", rows=errors, widths=[26, 10, 26, 16]),
        dict(name="Домашние задания", rows=homework, widths=[34, 18, 10, 22]),
    ])
