from collections import Counter, defaultdict
from datetime import date, datetime
from ..intent import fits
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import JSON, ForeignKey, UniqueConstraint, select
from sqlalchemy.orm import Session, Mapped, mapped_column
from pydantic import BaseModel, Field
from .. import activity
from ..db import Base, get_db
from ..models import Dialog, ErrorRecord, PhraseAttempt, Student
from ..exercises import from_bank
from ..construct import speech_tokens
from ..schemas import ErrorCategory
from ..textutil import utcnow
from .auth import check_teacher, current_student
from .teacher import ClassHeader, PinHeader

router = APIRouter(prefix="/api/practice")


class Set(Base):
    __tablename__ = "practice_sets"
    id: Mapped[int] = mapped_column(primary_key=True)
    room: Mapped[int] = mapped_column(ForeignKey("classrooms.id"), index=True)
    owner: Mapped[int | None] = mapped_column(ForeignKey("students.id"), index=True)
    published: Mapped[bool] = mapped_column(default=False)
    checkpoint: Mapped[int]
    tasks: Mapped[list] = mapped_column(JSON)


class Result(Base):
    __tablename__ = "practice_results"
    __table_args__ = (UniqueConstraint("student_id", "set_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    set_id: Mapped[int] = mapped_column(ForeignKey("practice_sets.id"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    correct: Mapped[int]
    answers: Mapped[list] = mapped_column(JSON)


# Новые сведения о задании лежат в своих таблицах: create_all не добавляет колонки в уже существующие.
class HomeworkInfo(Base):
    __tablename__ = "homework_info"
    set_id: Mapped[int] = mapped_column(ForeignKey("practice_sets.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    due: Mapped[date | None]


class HomeworkTarget(Base):
    """Кому выдано задание. Если строк нет, оно для всего класса."""
    __tablename__ = "homework_targets"
    set_id: Mapped[int] = mapped_column(ForeignKey("practice_sets.id"), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), primary_key=True)


class ResultTime(Base):
    __tablename__ = "practice_result_times"
    result_id: Mapped[int] = mapped_column(ForeignKey("practice_results.id"), primary_key=True)
    at: Mapped[datetime] = mapped_column(default=utcnow)


def targets_of(db, set_ids):
    """Номер задания → кому оно выдано. Нет в словаре — всему классу."""
    out = defaultdict(set)
    if set_ids:
        for sid, uid in db.execute(select(HomeworkTarget.set_id, HomeworkTarget.student_id).where(HomeworkTarget.set_id.in_(set_ids))):
            out[sid].add(uid)
    return dict(out)


def build(records, level, personal=False, only=None):
    topics = Counter(r.category for r in records)
    # Сначала темы языка, «ответ по ситуации» — только если других ошибок мало.
    order = sorted(topics.items(), key=lambda row: (row[0] == "context", -row[1]))
    ranked = [only] if only else [c for c, n in order if n >= (3 if personal else 1)][:1 if personal else 2]
    tasks = []
    for c in ranked:
        for ex in from_bank(c, level, 3 if len(ranked) == 2 else 5).exercises:
            tasks.append(dict(category=c, **ex.model_dump()))
    return tasks


def accepts(task, answer):
    tokens = speech_tokens(answer)
    if tokens == speech_tokens(task["answer"]):
        return True
    if task["category"] != "context":
        return False
    checks = {
        "Water, please.": ("cafe",1,"water"),
        "To go, please.": ("cafe",2,"go|takeaway|away"),
        "How much is it?": ("cafe",3,""),
        "Thank you for your help!": ("directions",3,""),
        "Can you repeat, please?": ("school",3,"again|repeat"),
        "Medium, please.": ("shop",1,""),
        "A window seat, please.": ("airport",3,"window"),
        "By card, thank you.": ("cafe",4,"card"),
        "I am from Kazakhstan.": ("intro",2,"kazakhstan"),
        "Where is the train station?": ("directions",0,"station"),
    }
    if task["answer"] not in checks:
        return False
    scene,index,required = checks[task["answer"]]
    return fits(scene,index,answer,"") and (not required or bool(set(required.split("|")) & set(tokens)))


def view(sheet, result=None, teacher=False, due=None):
    return dict(id=sheet.id, due=due.isoformat() if due else None,
                late=bool(due and not result and activity.today() > due), personal=bool(sheet.owner), published=sheet.published,
                correct=result.correct if result else None,
                answers=result.answers if result else [],
                marks=[accepts(t,a) for t,a in zip(sheet.tasks,result.answers)] if result else [],
                tasks=sheet.tasks if teacher or result else [
                    {k:v for k,v in task.items() if k != "answer"} for task in sheet.tasks])


def homework_status(db: Session, room) -> list[dict]:
    """Выданные классу задания: кто сдал, кто опоздал, кто ещё не сдал."""
    sheets = db.scalars(select(Set).filter_by(room=room.id, owner=None, published=True).order_by(Set.id.desc())).all()
    ids = [s.id for s in sheets]
    names = dict(db.execute(select(Student.id, Student.name).where(Student.classroom_id == room.id).order_by(Student.name)).all())
    targets = targets_of(db, ids)
    info = {i.set_id: i for i in db.scalars(select(HomeworkInfo).where(HomeworkInfo.set_id.in_(ids)))} if ids else {}
    done = defaultdict(dict)
    if ids:
        for set_id, uid, correct, at in db.execute(
                select(Result.set_id, Result.student_id, Result.correct, ResultTime.at)
                .outerjoin(ResultTime, ResultTime.result_id == Result.id).where(Result.set_id.in_(ids))):
            done[set_id][uid] = (correct, at)
    out = []
    for s in sheets:
        due = info[s.id].due if s.id in info else None
        wanted = [uid for uid in names if uid in targets[s.id]] if s.id in targets else list(names)
        rows = [dict(id=uid, name=names[uid], correct=c, late=bool(due and at and activity.local_day(at) > due))
                for uid, (c, at) in done[s.id].items() if uid in names]
        out.append(dict(
            id=s.id, total=len(s.tasks), topics=list(dict.fromkeys(t.get("category") for t in s.tasks if t.get("category"))),
            due=due.isoformat() if due else None, overdue=bool(due and activity.today() > due),
            created=info[s.id].created_at if s.id in info else None,
            for_all=s.id not in targets, assigned=len(wanted), results=sorted(rows, key=lambda r: r["name"]),
            waiting=[dict(id=uid, name=names[uid]) for uid in wanted if uid not in done[s.id]]))
    return out


@router.get("/teacher")
def reports(x_class_code: ClassHeader, x_teacher_pin: PinHeader, db: Session = Depends(get_db)):
    return homework_status(db, check_teacher(db, x_class_code, x_teacher_pin))


class DraftIn(BaseModel):
    category: ErrorCategory | None = None
    student_ids: list[int] = Field(default_factory=list, max_length=60)


class PublishIn(BaseModel):
    due: date | None = None
    student_ids: list[int] = Field(default_factory=list, max_length=60)


def _members(db: Session, room, ids: list[int]) -> set[int]:
    found = set(db.scalars(select(Student.id).where(Student.classroom_id == room.id, Student.id.in_(ids)))) if ids else set()
    if found != set(ids):
        raise HTTPException(404, "student_not_found")
    return found


@router.post("/draft")
def draft(x_class_code: ClassHeader, x_teacher_pin: PinHeader, body: DraftIn | None = None, db: Session = Depends(get_db)):
    room = check_teacher(db, x_class_code, x_teacher_pin)
    body = body or DraftIn()
    query = select(ErrorRecord).join(Student).where(Student.classroom_id == room.id)
    if body.student_ids:
        query = query.where(Student.id.in_(_members(db, room, body.student_ids)))
    errors = db.scalars(query.order_by(ErrorRecord.id.desc()).limit(200)).all()
    # Тему учитель может выбрать сам, даже если ошибок ещё нет.
    if not errors and not body.category:
        raise HTTPException(409, "no_errors")
    sheet = Set(room=room.id, tasks=build(errors, room.level, only=body.category), checkpoint=errors[0].id if errors else 0)
    db.add(sheet)
    db.commit()
    return view(sheet, teacher=True)


@router.post("/{sid}/publish")
def publish(sid: int, x_class_code: ClassHeader, x_teacher_pin: PinHeader, body: PublishIn | None = None, db: Session = Depends(get_db)):
    room = check_teacher(db, x_class_code, x_teacher_pin)
    body = body or PublishIn()
    sheet = db.scalar(select(Set).filter_by(room=room.id, id=sid, owner=None))
    if not sheet:
        raise HTTPException(404)
    if body.due and body.due < activity.today():
        raise HTTPException(400, "due_in_past")
    if not sheet.published:
        for uid in _members(db, room, body.student_ids):
            db.add(HomeworkTarget(set_id=sheet.id, student_id=uid))
        db.add(HomeworkInfo(set_id=sheet.id, due=body.due))
        sheet.published = True
        db.commit()
    return view(sheet, teacher=True, due=body.due)


@router.get("/mine")
def mine(student: Student = Depends(current_student), db: Session = Depends(get_db)):
    uid = student.id
    db.scalar(select(Student.id).where(Student.id==uid).with_for_update())
    last = db.scalar(select(Set).filter_by(owner=uid).order_by(Set.id.desc()))
    done = {r.set_id:r for r in db.scalars(select(Result).filter_by(student_id=uid))}
    if not last or last.id in done:
        errors = db.scalars(select(ErrorRecord).filter_by(student_id=uid)
                            .where(ErrorRecord.id > (last.checkpoint if last else 0))
                            .order_by(ErrorRecord.id.desc())).all()
        tasks = build(errors, student.classroom.level, True)
        if tasks:
            db.add(Set(room=student.classroom_id, owner=uid, published=True, tasks=tasks, checkpoint=errors[0].id))
            db.commit()
    sets = db.scalars(select(Set).filter_by(room=student.classroom_id, published=True)
                      .where((Set.owner == uid) | Set.owner.is_(None)).order_by(Set.id.desc())).all()
    targets = targets_of(db, [s.id for s in sets])
    sets = [s for s in sets if s.id not in targets or uid in targets[s.id]]
    due = dict(db.execute(select(HomeworkInfo.set_id, HomeworkInfo.due).where(HomeworkInfo.set_id.in_([s.id for s in sets]))).all())
    return dict(sets=[view(s, done.get(s.id), due=due.get(s.id)) for s in sets],
                phrases=list(db.scalars(select(PhraseAttempt.id).filter_by(student_id=uid, ok=True))),
                dialogs=list(db.scalars(select(Dialog.id).filter_by(student_id=uid, completed=True))))


class Submission(BaseModel):
    answers: list[str] = Field(min_length=1, max_length=10)


@router.post("/{sid}/submit")
def submit(sid: int, body: Submission, student: Student = Depends(current_student), db: Session = Depends(get_db)):
    sheet = db.scalar(select(Set).filter_by(room=student.classroom_id, id=sid, published=True))
    targets = targets_of(db, [sid])
    if not sheet or sheet.owner not in (None, student.id) or sid in targets and student.id not in targets[sid]:
        raise HTTPException(404)
    result = db.scalar(select(Result).filter_by(set_id=sid, student_id=student.id))
    if not result:
        if len(body.answers) != len(sheet.tasks) or any(not a.strip() or len(a)>300 for a in body.answers):
            raise HTTPException(422)
        correct = sum(accepts(t,a) for a,t in zip(body.answers,sheet.tasks))
        result = Result(set_id=sid, student_id=student.id, correct=correct, answers=body.answers)
        db.add(result)
        db.flush()
        db.add(ResultTime(result_id=result.id))
        db.commit()
    return view(sheet, result)
