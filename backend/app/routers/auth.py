"""Вход. Демо-класс: имя и код класса, у учителя PIN. Настоящий класс: у ученика личный код, у учителя почта и пароль
(регистрация и управление классами — в accounts.py)."""

import secrets
from datetime import datetime, timedelta
from fastapi import Header
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from ..db import Base

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import demo, ephemeral
from ..config import settings
from ..db import get_db
from ..models import Classroom, ClassOwner, Student, StudentCode, StudentLevel, TeacherSession
from ..names import is_rude
from ..schemas import ClassInfoOut, StudentCodeIn, StudentLoginIn, StudentSessionOut, TeacherLoginIn, TeacherSessionOut
from ..security import Attempts, hash_password, token_digest
from ..textutil import clean_name, code_key, name_key, normalize_code, utcnow

router = APIRouter(prefix="/api/auth", tags=["auth"])

DEMO_CODE = "9A-2026"  # открытый класс: вход по любому имени, PIN указан прямо на экране входа


class StudentKey(Base):
    __tablename__ = "student_keys"
    uid: Mapped[int] = mapped_column(ForeignKey("students.id"), primary_key=True)
    salt: Mapped[str]
    digest: Mapped[str]


class Login(Base):
    __tablename__ = "student_logins"
    digest: Mapped[str] = mapped_column(primary_key=True)
    uid: Mapped[int] = mapped_column(ForeignKey("students.id"))
    expires: Mapped[datetime]


def current_student(x_student_token: str = Header(""), db: Session = Depends(get_db)):
    login = db.get(Login, token_digest(x_student_token))
    if login and login.expires > utcnow():
        student = db.get(Student, login.uid)
    else:
        student = _restore_student(db, x_student_token)
    if student is None:
        raise HTTPException(401, "student_not_found")
    return student


def _restore_student(db: Session, token: str) -> Student | None:
    """Временная база: ученик вошёл на другом экземпляре сервера, заводим его здесь."""
    data = ephemeral.read_token(token, "student")
    room = find_classroom(db, data["c"]) if data else None
    return find_or_create_student(db, room, data["n"]) if room else None


def find_or_create_student(db: Session, room: Classroom, name: str) -> Student:
    key = name_key(name)
    query = select(Student).where(Student.classroom_id == room.id, Student.name_key == key)
    student = db.scalar(query)
    if student is None:
        student = Student(classroom_id=room.id, name=name, name_key=key)
        if settings.ephemeral_db:
            student.id = ephemeral.student_id(room.code, key)
        db.add(student)
        try:
            db.flush()
        except IntegrityError:  # тот же ученик вошёл параллельным запросом
            db.rollback()
            student = db.scalar(query)
        # Ученик нужен и другим запросам, даже если этот только читает.
        if settings.ephemeral_db:
            db.commit()
    return student


TEACHER_SESSION = timedelta(hours=12)


class TeacherLogin(Base):
    """Сессия учителя: в браузере хранится токен, а не PIN."""
    __tablename__ = "teacher_logins"
    digest: Mapped[str] = mapped_column(primary_key=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id"))
    expires: Mapped[datetime]


def find_classroom(db: Session, code: str) -> Classroom | None:
    room = db.scalar(select(Classroom).where(Classroom.code == normalize_code(code)))
    if room is not None:
        return room
    key = code_key(code)
    if not key:
        return None
    # Классов немного: сравниваем коды без дефисов и пробелов.
    return next((r for r in db.scalars(select(Classroom)) if code_key(r.code) == key), None)


def owner_of(db: Session, room: Classroom) -> ClassOwner | None:
    return db.get(ClassOwner, room.id)


@router.get("/class/{code}", response_model=ClassInfoOut)
def class_info(code: str, db: Session = Depends(get_db)) -> ClassInfoOut:
    """Что спросить у ученика дальше. Списка имён здесь нет: код класса знают многие."""
    room = find_classroom(db, code[:32])
    if room is None:
        raise HTTPException(404, detail="class_not_found")
    kind = "codes" if owner_of(db, room) else "demo" if room.code == DEMO_CODE else "password"
    return ClassInfoOut(class_code=room.code, class_name=room.name, kind=kind)


def open_student_session(db: Session, room: Classroom, student: Student) -> StudentSessionOut:
    if settings.ephemeral_db:
        token = ephemeral.make_token("student", room.code, 14 * 86400, student.name)
    else:
        token = secrets.token_urlsafe(32)
        db.add(Login(uid=student.id, digest=token_digest(token), expires=utcnow() + timedelta(days=14)))
    student.last_active_at = utcnow()
    own = db.get(StudentLevel, student.id)
    db.commit()
    return StudentSessionOut(token=token, student_id=student.id, name=student.name,
                             class_code=room.code, class_name=room.name, level=own.level if own else room.level, new=own is None)


@router.post("/code", response_model=StudentSessionOut)
def code_login(body: StudentCodeIn, request: Request, db: Session = Depends(get_db)) -> StudentSessionOut:
    """Вход в настоящий класс: код класса и личный код с карточки."""
    room = find_classroom(db, body.class_code)
    if room is None:
        raise HTTPException(404, detail="class_not_found")
    attempts = Attempts(db, request, "code", room.code, per_ip=60, total=300).check()
    found = db.scalar(select(StudentCode).where(StudentCode.classroom_id == room.id, StudentCode.code == code_key(body.code)))
    if found is None:
        raise HTTPException(401, detail="wrong_code")
    attempts.success()
    return open_student_session(db, room, db.get(Student, found.student_id))


@router.post("/student", response_model=StudentSessionOut)
def student_login(body: StudentLoginIn, request: Request, db: Session = Depends(get_db)) -> StudentSessionOut:
    name = clean_name(body.name)
    if not name:
        raise HTTPException(400, detail="name_required")
    room = find_classroom(db, body.class_code)
    if room is None:
        raise HTTPException(404, detail="class_not_found")

    if owner_of(db, room):
        raise HTTPException(400, detail="code_required")
    # Только новые имена: тот, кто уже занимается, не должен потерять свой прогресс.
    if is_rude(name) and not db.scalar(select(Student.id).where(Student.classroom_id == room.id, Student.name_key == name_key(name))):
        raise HTTPException(400, detail="name_rude")
    if room.code != DEMO_CODE:
        _check_password(db, request, room, name, body.password)
    return open_student_session(db, room, find_or_create_student(db, room, name))


def _check_password(db: Session, request: Request, room: Classroom, name: str, password: str) -> None:
    """Класс без владельца, но с паролями: кто первым занял новое имя, того и пароль."""
    if len(password.strip()) < 8:
        raise HTTPException(400, "password_required")
    attempts = Attempts(db, request, "password", f"{room.code}:{name_key(name)}", per_ip=10, total=60).check()
    known = db.scalar(select(Student).where(Student.classroom_id == room.id, Student.name_key == name_key(name)))
    existing = db.get(StudentKey, known.id) if known else None
    if known and not existing:  # запись завёл учитель или демо-данные: чужое имя занять нельзя
        raise HTTPException(401, "wrong_password")
    salt = existing.salt if existing else secrets.token_hex(16)
    digest = hash_password(password, salt)
    if existing and not secrets.compare_digest(existing.digest, digest):
        raise HTTPException(401, "wrong_password")
    attempts.success()
    if not existing:
        student = find_or_create_student(db, room, name)
        db.add(StudentKey(uid=student.id, salt=salt, digest=digest))


def check_teacher(db: Session, class_code: str, token: str) -> Classroom:
    """token — сессия учителя: по PIN (один демо-класс) или по почте (все его классы). Сам PIN здесь не принимается."""
    room = find_classroom(db, class_code)
    token = token.strip()
    if room is None or not token:
        raise HTTPException(401, detail="wrong_pin")
    data = ephemeral.read_token(token, "teacher")
    if data and data["c"] == room.code:
        return room
    digest = token_digest(token)
    owner = owner_of(db, room)
    if owner:
        session = db.get(TeacherSession, digest)
        if session and session.teacher_id == owner.teacher_id and session.expires > utcnow():
            return room
        raise HTTPException(401, detail="wrong_pin")
    login = db.get(TeacherLogin, digest)
    if login is None or login.classroom_id != room.id or login.expires <= utcnow():
        raise HTTPException(401, detail="wrong_pin")
    return room


@router.post("/teacher", response_model=TeacherSessionOut)
def teacher_login(body: TeacherLoginIn, request: Request, db: Session = Depends(get_db)) -> TeacherSessionOut:
    room = find_classroom(db, body.class_code)
    attempts = Attempts(db, request, "pin", room.code if room else "?", per_ip=10, total=60).start()
    # В открытый демо-класс верный PIN пускает всегда: его и так видно на экране, а чужие промахи не должны сорвать показ.
    if attempts.blocked and not (room and room.code == DEMO_CODE):
        raise HTTPException(429, detail="too_many_attempts")
    # Сравниваем байты: на строке с кириллицей compare_digest падает. У классов с владельцем PIN не действует.
    if room is None or owner_of(db, room) or not secrets.compare_digest(room.teacher_pin.encode(), body.pin.strip().encode()):
        raise HTTPException(429 if attempts.blocked else 401, detail="too_many_attempts" if attempts.blocked else "wrong_pin")
    attempts.success()
    for demo_room in db.scalars(select(Classroom.id).where(Classroom.id.not_in(select(ClassOwner.classroom_id)))).all():
        demo.refresh(db, demo_room)  # оба демо-класса: второй нужен для лиги
    if settings.ephemeral_db:
        db.commit()
        token = ephemeral.make_token("teacher", room.code, int(TEACHER_SESSION.total_seconds()))
        return TeacherSessionOut(class_code=room.code, class_name=room.name, token=token)
    token = secrets.token_urlsafe(32)
    db.query(TeacherLogin).filter(TeacherLogin.expires <= utcnow()).delete()
    db.add(TeacherLogin(digest=token_digest(token), classroom_id=room.id, expires=utcnow() + TEACHER_SESSION))
    db.commit()
    return TeacherSessionOut(class_code=room.code, class_name=room.name, token=token)
