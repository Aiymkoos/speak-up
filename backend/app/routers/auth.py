"""Упрощённый вход для хакатона: ученик — имя и код класса, учитель — код класса и PIN."""

import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Classroom, Student
from ..schemas import StudentLoginIn, StudentSessionOut, TeacherLoginIn, TeacherSessionOut
from ..textutil import clean_name, name_key, normalize_code, utcnow

router = APIRouter(prefix="/api/auth", tags=["auth"])


def find_classroom(db: Session, code: str) -> Classroom | None:
    return db.scalar(select(Classroom).where(Classroom.code == normalize_code(code)))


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
    student.last_active_at = utcnow()
    db.commit()

    return StudentSessionOut(
        student_id=student.id,
        name=student.name,
        class_code=room.code,
        class_name=room.name,
        level=room.level,
    )


def check_teacher(db: Session, class_code: str, pin: str) -> Classroom:
    room = find_classroom(db, class_code)
    if room is None or not secrets.compare_digest(room.teacher_pin, pin.strip()):
        raise HTTPException(401, detail="wrong_pin")
    return room


@router.post("/teacher", response_model=TeacherSessionOut)
def teacher_login(body: TeacherLoginIn, db: Session = Depends(get_db)) -> TeacherSessionOut:
    room = check_teacher(db, body.class_code, body.pin)
    return TeacherSessionOut(class_code=room.code, class_name=room.name)
