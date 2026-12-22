"""Кабинет учителя: регистрация, свои классы, список учеников и их личные коды."""

import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import (
    ClassOwner, ClassPlan, Classroom, CustomScenario, Dialog, ErrorRecord, PairMessage, PairRoom, PhraseAttempt,
    RapidAttempt, Student, StudentCode, StudentLevel, Teacher, TeacherSession,
)
from ..schemas import AccountLoginIn, ClassIn, NamesIn, NewClassIn, PasswordChangeIn, RegisterIn, RenameIn
from ..security import Attempts, hash_password, random_code, token_digest
from ..textutil import clean_name, name_key, utcnow
from .auth import Login, StudentKey, TeacherLogin
from .practice import HomeworkInfo, HomeworkTarget, Result, ResultTime, Set

router = APIRouter(prefix="/api/account", tags=["account"])

SESSION = timedelta(days=7)
MAX_CLASSES = 20
MAX_STUDENTS = 60


def current_teacher(x_teacher_pin: str = Header(""), db: Session = Depends(get_db)) -> Teacher:
    session = db.get(TeacherSession, token_digest(x_teacher_pin.strip()))
    if session is None or session.expires <= utcnow():
        raise HTTPException(401, "teacher_session")
    return db.get(Teacher, session.teacher_id)


def own_class(db: Session, teacher: Teacher, code: str) -> Classroom:
    room = db.scalar(select(Classroom).join(ClassOwner, ClassOwner.classroom_id == Classroom.id)
                     .where(Classroom.code == code, ClassOwner.teacher_id == teacher.id))
    if room is None:
        raise HTTPException(404, "class_not_found")
    return room


def own_student(db: Session, teacher: Teacher, student_id: int) -> Student:
    student = db.scalar(select(Student).join(ClassOwner, ClassOwner.classroom_id == Student.classroom_id)
                        .where(Student.id == student_id, ClassOwner.teacher_id == teacher.id))
    if student is None:
        raise HTTPException(404, "student_not_found")
    return student


# --- учитель ---


def _account(db: Session, teacher: Teacher) -> dict:
    size = select(Student.classroom_id, func.count().label("n")).group_by(Student.classroom_id).subquery()
    rows = db.execute(select(Classroom, size.c.n).join(ClassOwner, ClassOwner.classroom_id == Classroom.id)
                      .outerjoin(size, size.c.classroom_id == Classroom.id)
                      .where(ClassOwner.teacher_id == teacher.id).order_by(Classroom.name))
    return dict(name=teacher.name, email=teacher.email,
                classes=[dict(class_code=c.code, class_name=c.name, level=c.level, students=n or 0) for c, n in rows])


def _open_session(db: Session, teacher: Teacher) -> dict:
    token = secrets.token_urlsafe(32)
    db.execute(delete(TeacherSession).where(TeacherSession.expires <= utcnow()))
    db.add(TeacherSession(digest=token_digest(token), teacher_id=teacher.id, expires=utcnow() + SESSION))
    db.commit()
    return dict(token=token, **_account(db, teacher))


def _need_database() -> None:
    # Без общей базы аккаунт исчез бы вместе с экземпляром сервера.
    if settings.ephemeral_db:
        raise HTTPException(503, "no_database")


@router.post("/register")
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)) -> dict:
    _need_database()
    Attempts(db, request, "register", "all", per_ip=20, total=300).check()
    email, name = body.email.strip().lower(), " ".join(body.name.split())
    if not name:
        raise HTTPException(400, "name_required")
    if db.scalar(select(Teacher.id).where(Teacher.email == email)):
        raise HTTPException(409, "email_taken")
    salt = secrets.token_hex(16)
    teacher = Teacher(email=email, name=name, salt=salt, digest=hash_password(body.password, salt))
    db.add(teacher)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "email_taken") from None
    return _open_session(db, teacher)


@router.post("/login")
def login(body: AccountLoginIn, request: Request, db: Session = Depends(get_db)) -> dict:
    _need_database()
    email = body.email.strip().lower()
    attempts = Attempts(db, request, "login", email, per_ip=10, total=60).check()
    teacher = db.scalar(select(Teacher).where(Teacher.email == email))
    # Считаем хеш и для незнакомой почты, чтобы по времени ответа нельзя было узнать, есть ли она.
    digest = hash_password(body.password, teacher.salt if teacher else "-")
    if teacher is None or not secrets.compare_digest(teacher.digest, digest):
        raise HTTPException(401, "wrong_login")
    attempts.success()
    return _open_session(db, teacher)


@router.post("/logout")
def logout(x_teacher_pin: str = Header(""), db: Session = Depends(get_db)) -> dict:
    digest = token_digest(x_teacher_pin.strip())
    db.execute(delete(TeacherSession).where(TeacherSession.digest == digest))
    db.execute(delete(TeacherLogin).where(TeacherLogin.digest == digest))
    db.commit()
    return dict(ok=True)


@router.get("/me")
def me(teacher: Teacher = Depends(current_teacher), db: Session = Depends(get_db)) -> dict:
    return _account(db, teacher)


@router.post("/password")
def change_password(body: PasswordChangeIn, request: Request, teacher: Teacher = Depends(current_teacher),
                    db: Session = Depends(get_db)) -> dict:
    attempts = Attempts(db, request, "login", teacher.email, per_ip=10, total=60).check()
    if not secrets.compare_digest(teacher.digest, hash_password(body.old, teacher.salt)):
        raise HTTPException(400, "wrong_old_password")
    attempts.success()
    teacher.salt = secrets.token_hex(16)
    teacher.digest = hash_password(body.new, teacher.salt)
    db.execute(delete(TeacherSession).where(TeacherSession.teacher_id == teacher.id))  # остальные устройства выходят
    return _open_session(db, teacher)


# --- классы ---


def _add_students(db: Session, room: Classroom, names: list[str]) -> dict:
    taken = set(db.scalars(select(Student.name_key).where(Student.classroom_id == room.id)))
    codes = set(db.scalars(select(StudentCode.code).where(StudentCode.classroom_id == room.id)))
    added, skipped = 0, []
    for name in map(clean_name, names):
        if not name:
            continue
        key = name_key(name)
        if key in taken:
            skipped.append(name)
            continue
        if len(taken) >= MAX_STUDENTS:
            raise HTTPException(400, "class_full")
        while (code := random_code()) in codes:
            pass
        student = Student(classroom_id=room.id, name=name, name_key=key)
        db.add(student)
        db.flush()
        db.add(StudentCode(student_id=student.id, classroom_id=room.id, code=code))
        taken.add(key)
        codes.add(code)
        added += 1
    return dict(added=added, skipped=skipped)


def _roster(db: Session, room: Classroom) -> list[dict]:
    rows = db.execute(select(Student, StudentCode.code).outerjoin(StudentCode, StudentCode.student_id == Student.id)
                      .where(Student.classroom_id == room.id).order_by(Student.name))
    return [dict(id=s.id, name=s.name, code=code, last_active=s.last_active_at) for s, code in rows]


@router.post("/classes")
def create_class(body: NewClassIn, teacher: Teacher = Depends(current_teacher), db: Session = Depends(get_db)) -> dict:
    name = " ".join(body.name.split())
    if not name:
        raise HTTPException(400, "name_required")
    if (db.scalar(select(func.count()).where(ClassOwner.teacher_id == teacher.id)) or 0) >= MAX_CLASSES:
        raise HTTPException(400, "too_many_classes")
    while db.scalar(select(Classroom.id).where(Classroom.code == (code := random_code()))):
        pass
    # PIN у такого класса не работает (см. teacher_login), но колонка обязательная: кладём случайное значение.
    room = Classroom(code=code, name=name, teacher_pin=secrets.token_hex(8), level=body.level)
    db.add(room)
    db.flush()
    db.add(ClassOwner(classroom_id=room.id, teacher_id=teacher.id))
    result = _add_students(db, room, body.students)
    db.commit()
    return dict(class_code=room.code, class_name=room.name, level=room.level, students=_roster(db, room), **result)


@router.patch("/classes/{code}")
def edit_class(code: str, body: ClassIn, teacher: Teacher = Depends(current_teacher), db: Session = Depends(get_db)) -> dict:
    room = own_class(db, teacher, code)
    name = " ".join(body.name.split())
    if not name:
        raise HTTPException(400, "name_required")
    room.name, room.level = name, body.level
    db.commit()
    return dict(class_code=room.code, class_name=room.name, level=room.level)


@router.delete("/classes/{code}")
def delete_class(code: str, teacher: Teacher = Depends(current_teacher), db: Session = Depends(get_db)) -> dict:
    room = own_class(db, teacher, code)
    sets = select(Set.id).where(Set.room == room.id)
    _erase_students(db, list(db.scalars(select(Student.id).where(Student.classroom_id == room.id))))
    for table, column in ((HomeworkInfo, HomeworkInfo.set_id), (HomeworkTarget, HomeworkTarget.set_id)):
        db.execute(delete(table).where(column.in_(sets)))
    db.execute(delete(Set).where(Set.room == room.id))
    db.execute(delete(ClassPlan).where(ClassPlan.classroom_id == room.id))
    db.execute(delete(ClassOwner).where(ClassOwner.classroom_id == room.id))
    db.execute(delete(Classroom).where(Classroom.id == room.id))
    db.commit()
    return dict(ok=True)


# --- ученики ---


@router.get("/classes/{code}/students")
def students(code: str, teacher: Teacher = Depends(current_teacher), db: Session = Depends(get_db)) -> list[dict]:
    return _roster(db, own_class(db, teacher, code))


@router.post("/classes/{code}/students")
def add_students(code: str, body: NamesIn, teacher: Teacher = Depends(current_teacher), db: Session = Depends(get_db)) -> dict:
    room = own_class(db, teacher, code)
    result = _add_students(db, room, body.names)
    db.commit()
    return dict(students=_roster(db, room), **result)


@router.patch("/students/{student_id}")
def rename_student(student_id: int, body: RenameIn, teacher: Teacher = Depends(current_teacher), db: Session = Depends(get_db)) -> dict:
    student = own_student(db, teacher, student_id)
    name = clean_name(body.name)
    if not name:
        raise HTTPException(400, "name_required")
    key = name_key(name)
    if db.scalar(select(Student.id).where(Student.classroom_id == student.classroom_id, Student.name_key == key, Student.id != student.id)):
        raise HTTPException(409, "name_taken")
    student.name, student.name_key = name, key
    db.commit()
    return dict(id=student.id, name=student.name)


@router.post("/students/{student_id}/code")
def new_code(student_id: int, teacher: Teacher = Depends(current_teacher), db: Session = Depends(get_db)) -> dict:
    """Новый код вместо потерянного. Старый перестаёт работать, а открытые входы ученика закрываются."""
    student = own_student(db, teacher, student_id)
    codes = set(db.scalars(select(StudentCode.code).where(StudentCode.classroom_id == student.classroom_id)))
    while (code := random_code()) in codes:
        pass
    row = db.get(StudentCode, student.id)
    if row:
        row.code = code
    else:
        db.add(StudentCode(student_id=student.id, classroom_id=student.classroom_id, code=code))
    db.execute(delete(Login).where(Login.uid == student.id))
    db.commit()
    return dict(id=student.id, code=code)


@router.delete("/students/{student_id}")
def delete_student(student_id: int, teacher: Teacher = Depends(current_teacher), db: Session = Depends(get_db)) -> dict:
    _erase_students(db, [own_student(db, teacher, student_id).id])
    db.commit()
    return dict(ok=True)


def _erase_students(db: Session, ids: list[int]) -> None:
    """Ученик и всё, что он сделал. Порядок важен: Postgres проверяет внешние ключи."""
    if not ids:
        return
    rooms = select(PairRoom.id).where(or_(PairRoom.host_id.in_(ids), PairRoom.guest_id.in_(ids)))
    own_sets = select(Set.id).where(Set.owner.in_(ids))
    results = select(Result.id).where(or_(Result.student_id.in_(ids), Result.set_id.in_(own_sets)))
    for table, condition in (
        (PairMessage, PairMessage.room_id.in_(rooms)),
        (PairRoom, or_(PairRoom.host_id.in_(ids), PairRoom.guest_id.in_(ids))),
        (ResultTime, ResultTime.result_id.in_(results)),
        (Result, or_(Result.student_id.in_(ids), Result.set_id.in_(own_sets))),
        (HomeworkTarget, HomeworkTarget.student_id.in_(ids)),
        (Set, Set.owner.in_(ids)),
        (ErrorRecord, ErrorRecord.student_id.in_(ids)),
        (PhraseAttempt, PhraseAttempt.student_id.in_(ids)),
        (Dialog, Dialog.student_id.in_(ids)),
        (RapidAttempt, RapidAttempt.student_id.in_(ids)),
        (CustomScenario, CustomScenario.student_id.in_(ids)),
        (StudentCode, StudentCode.student_id.in_(ids)),
        (StudentLevel, StudentLevel.student_id.in_(ids)),
        (StudentKey, StudentKey.uid.in_(ids)),
        (Login, Login.uid.in_(ids)),
        (Student, Student.id.in_(ids)),
    ):
        db.execute(delete(table).where(condition).execution_options(synchronize_session=False))
