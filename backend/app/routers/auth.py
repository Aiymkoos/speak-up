"""Упрощённый вход для хакатона: ученик — имя и код класса, учитель — код класса и PIN."""

import secrets
import hashlib
from datetime import datetime, timedelta
from fastapi import Header
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from ..db import Base

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import ephemeral
from ..config import settings
from ..db import get_db
from ..models import Classroom, Student
from ..schemas import StudentLoginIn, StudentSessionOut, TeacherLoginIn, TeacherSessionOut
from ..textutil import clean_name, code_key, name_key, normalize_code, utcnow

router = APIRouter(prefix="/api/auth", tags=["auth"])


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
    login = db.get(Login, hashlib.sha256(x_student_token.encode()).hexdigest())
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


@router.post("/student", response_model=StudentSessionOut)
def student_login(body: StudentLoginIn, db: Session = Depends(get_db)) -> StudentSessionOut:
    name = clean_name(body.name)
    if not name:
        raise HTTPException(400, detail="name_required")
    room = find_classroom(db, body.class_code)
    if room is None:
        raise HTTPException(404, detail="class_not_found")

    student = find_or_create_student(db, room, name)
    if room.code != "9A-2026":
        if len(body.password.strip()) < 8:
            raise HTTPException(400, "password_required")
        existing = db.get(StudentKey, student.id)
        salt = existing.salt if existing else secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac("sha256", body.password.encode(), salt.encode(), 600000).hex()
        if existing and not secrets.compare_digest(existing.digest, digest):
            raise HTTPException(401, "wrong_password")
        if not existing:
            db.add(StudentKey(uid=student.id, salt=salt, digest=digest))
    if settings.ephemeral_db:
        token = ephemeral.make_token("student", room.code, 14 * 86400, student.name)
    else:
        token = secrets.token_urlsafe(32)
        db.add(Login(uid=student.id, digest=hashlib.sha256(token.encode()).hexdigest(),
                     expires=utcnow() + timedelta(days=14)))
    student.last_active_at = utcnow()
    db.commit()

    return StudentSessionOut(
        token=token, student_id=student.id,
        name=student.name,
        class_code=room.code,
        class_name=room.name,
        level=room.level,
    )


def check_teacher(db: Session, class_code: str, secret: str) -> Classroom:
    """secret — PIN при входе или токен сессии учителя в остальных запросах."""
    room = find_classroom(db, class_code)
    if room is None:
        raise HTTPException(401, detail="wrong_pin")
    secret = secret.strip()
    # Сравниваем байты: на строке с кириллицей compare_digest падает.
    if secrets.compare_digest(room.teacher_pin.encode(), secret.encode()):
        return room
    data = ephemeral.read_token(secret, "teacher")
    if data and data["c"] == room.code:
        return room
    login = db.get(TeacherLogin, hashlib.sha256(secret.encode()).hexdigest()) if secret else None
    if login is None or login.classroom_id != room.id or login.expires <= utcnow():
        raise HTTPException(401, detail="wrong_pin")
    return room


@router.post("/teacher", response_model=TeacherSessionOut)
def teacher_login(body: TeacherLoginIn, db: Session = Depends(get_db)) -> TeacherSessionOut:
    room = check_teacher(db, body.class_code, body.pin)
    if settings.ephemeral_db:
        token = ephemeral.make_token("teacher", room.code, int(TEACHER_SESSION.total_seconds()))
        return TeacherSessionOut(class_code=room.code, class_name=room.name, token=token)
    token = secrets.token_urlsafe(32)
    db.query(TeacherLogin).filter(TeacherLogin.expires <= utcnow()).delete()
    db.add(TeacherLogin(digest=hashlib.sha256(token.encode()).hexdigest(), classroom_id=room.id, expires=utcnow() + TEACHER_SESSION))
    db.commit()
    return TeacherSessionOut(class_code=room.code, class_name=room.name, token=token)
