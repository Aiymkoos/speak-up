from collections import Counter
from ..intent import fits
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import JSON, ForeignKey, UniqueConstraint, select
from sqlalchemy.orm import Session, Mapped, mapped_column
from pydantic import BaseModel, Field
from ..db import Base, get_db
from ..models import Dialog, ErrorRecord, PhraseAttempt, Student
from ..exercises import from_bank
from ..construct import speech_tokens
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


def build(records, level, personal=False):
    topics = Counter(r.category for r in records)
    ranked = [c for c, n in topics.most_common(1 if personal else 2) if n >= (3 if personal else 1)]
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


def view(sheet, result=None, teacher=False):
    return dict(id=sheet.id, personal=bool(sheet.owner), published=sheet.published,
                correct=result.correct if result else None,
                answers=result.answers if result else [],
                marks=[accepts(t,a) for t,a in zip(sheet.tasks,result.answers)] if result else [],
                tasks=sheet.tasks if teacher or result else [
                    {k:v for k,v in task.items() if k != "answer"} for task in sheet.tasks])


@router.get("/teacher")
def reports(x_class_code: ClassHeader, x_teacher_pin: PinHeader, db: Session = Depends(get_db)):
    room = check_teacher(db, x_class_code, x_teacher_pin)
    sheets = db.scalars(select(Set).filter_by(room=room.id, owner=None, published=True).order_by(Set.id.desc()))
    return [dict(id=s.id, total=len(s.tasks), topics=list(dict.fromkeys(t.get("category") for t in s.tasks if t.get("category"))), results=[
        dict(name=name, correct=correct) for name, correct in db.execute(
            select(Student.name, Result.correct).join(Result, Result.student_id == Student.id)
            .where(Result.set_id == s.id))]) for s in sheets]


@router.post("/draft")
def draft(x_class_code: ClassHeader, x_teacher_pin: PinHeader, db: Session = Depends(get_db)):
    room = check_teacher(db, x_class_code, x_teacher_pin)
    errors = db.scalars(select(ErrorRecord).join(Student).where(Student.classroom_id == room.id)
                        .order_by(ErrorRecord.id.desc()).limit(200)).all()
    if not errors:
        raise HTTPException(409, "no_errors")
    sheet = Set(room=room.id, tasks=build(errors, room.level), checkpoint=errors[0].id)
    db.add(sheet)
    db.commit()
    return view(sheet, teacher=True)


@router.post("/{sid}/publish")
def publish(sid: int, x_class_code: ClassHeader, x_teacher_pin: PinHeader, db: Session = Depends(get_db)):
    room = check_teacher(db, x_class_code, x_teacher_pin)
    sheet = db.scalar(select(Set).filter_by(room=room.id, id=sid, owner=None))
    if not sheet:
        raise HTTPException(404)
    sheet.published = True
    db.commit()
    return view(sheet, teacher=True)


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
                      .where((Set.owner == uid) | Set.owner.is_(None)).order_by(Set.id.desc()))
    return dict(sets=[view(s, done.get(s.id)) for s in sets],
                phrases=list(db.scalars(select(PhraseAttempt.id).filter_by(student_id=uid, ok=True))),
                dialogs=list(db.scalars(select(Dialog.id).filter_by(student_id=uid, completed=True))))


class Submission(BaseModel):
    answers: list[str] = Field(min_length=1, max_length=10)


@router.post("/{sid}/submit")
def submit(sid: int, body: Submission, student: Student = Depends(current_student), db: Session = Depends(get_db)):
    sheet = db.scalar(select(Set).filter_by(room=student.classroom_id, id=sid, published=True))
    if not sheet or sheet.owner not in (None, student.id):
        raise HTTPException(404)
    result = db.scalar(select(Result).filter_by(set_id=sid, student_id=student.id))
    if not result:
        if len(body.answers) != len(sheet.tasks) or any(not a.strip() or len(a)>300 for a in body.answers):
            raise HTTPException(422)
        correct = sum(accepts(t,a) for a,t in zip(body.answers,sheet.tasks))
        result = Result(set_id=sid, student_id=student.id, correct=correct, answers=body.answers)
        db.add(result)
        db.commit()
    return view(sheet, result)
