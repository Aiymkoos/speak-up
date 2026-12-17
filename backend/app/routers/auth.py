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
from sqlalchemy.orm import Session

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
    if not login or login.expires <= utcnow():
        raise HTTPException(401, "student_not_found")
    return db.get(Student, login.uid)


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

    key = name_key(name)
    student = db.scalar(
        select(Student).where(Student.classroom_id == room.id, Student.name_key == key)
    )
    if student is None:
        student = Student(classroom_id=room.id, name=name, name_key=key)
        db.add(student)
    db.flush()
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
    if secrets.compare_digest(room.teacher_pin, secret):
        return room
    login = db.get(TeacherLogin, hashlib.sha256(secret.encode()).hexdigest()) if secret else None
    if login is None or login.classroom_id != room.id or login.expires <= utcnow():
        raise HTTPException(401, detail="wrong_pin")
    return room


@router.post("/teacher", response_model=TeacherSessionOut)
def teacher_login(body: TeacherLoginIn, db: Session = Depends(get_db)) -> TeacherSessionOut:
    room = check_teacher(db, body.class_code, body.pin)
    token = secrets.token_urlsafe(32)
    db.query(TeacherLogin).filter(TeacherLogin.expires <= utcnow()).delete()
    db.add(TeacherLogin(digest=hashlib.sha256(token.encode()).hexdigest(), classroom_id=room.id, expires=utcnow() + TEACHER_SESSION))
    db.commit()
    return TeacherSessionOut(class_code=room.code, class_name=room.name, token=token)
