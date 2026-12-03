from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base
from .textutil import utcnow


class Classroom(Base):
    __tablename__ = "classrooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    teacher_pin: Mapped[str] = mapped_column(String(16))
    level: Mapped[str] = mapped_column(String(4), default="A2")

    students: Mapped[list["Student"]] = relationship(back_populates="classroom")


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("classroom_id", "name_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    name_key: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    classroom: Mapped[Classroom] = relationship(back_populates="students")


class PhraseAttempt(Base):
    """Одна попытка в режиме «Мысль → фраза»."""

    __tablename__ = "phrase_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    native_text: Mapped[str] = mapped_column(Text)
    target: Mapped[str] = mapped_column(Text)
    assembled: Mapped[str | None] = mapped_column(Text, nullable=True)
    ok: Mapped[bool] = mapped_column(Boolean, default=False)
    spoken: Mapped[str | None] = mapped_column(Text, nullable=True)
    speech_score: Mapped[float | None] = mapped_column(Float, nullable=True)


class Dialog(Base):
    """Один ролевой диалог."""

    __tablename__ = "dialogs"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    scenario_id: Mapped[str] = mapped_column(String(32))
    level: Mapped[str] = mapped_column(String(4), default="A2")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    turns: Mapped[int] = mapped_column(Integer, default=0)
    hints_used: Mapped[int] = mapped_column(Integer, default=0)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)


class ErrorRecord(Base):
    """Ошибка ученика. Одна таблица для конструктора и диалогов: из неё строится статистика."""

    __tablename__ = "error_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    source: Mapped[str] = mapped_column(String(16))  # "phrase" | "dialog"
    phrase_attempt_id: Mapped[int | None] = mapped_column(ForeignKey("phrase_attempts.id"), nullable=True)
    dialog_id: Mapped[int | None] = mapped_column(ForeignKey("dialogs.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(32), index=True)
    student_text: Mapped[str] = mapped_column(Text)
    corrected: Mapped[str] = mapped_column(Text)
    natural: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str] = mapped_column(Text)
