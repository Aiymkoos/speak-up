from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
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
    source: Mapped[str] = mapped_column(String(16))  # "phrase" | "typed" (фраза набрана по памяти) | "dialog" | "rapid" | "pair"
    phrase_attempt_id: Mapped[int | None] = mapped_column(ForeignKey("phrase_attempts.id"), nullable=True)
    dialog_id: Mapped[int | None] = mapped_column(ForeignKey("dialogs.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(32), index=True)
    student_text: Mapped[str] = mapped_column(Text)
    corrected: Mapped[str] = mapped_column(Text)
    natural: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str] = mapped_column(Text)


# --- Новые таблицы. Только новые таблицы: create_all добавит их и в уже существующую базу. ---


class RapidAttempt(Base):
    """Ответ в режиме «Без перевода в голове»: ситуация и несколько секунд на старт речи."""

    __tablename__ = "rapid_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    scenario_id: Mapped[str] = mapped_column(String(32))
    step_index: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text, default="")
    in_time: Mapped[bool] = mapped_column(Boolean, default=False)
    ok: Mapped[bool] = mapped_column(Boolean, default=False)
    reaction_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)


class CustomScenario(Base):
    """Ситуация, которую ученик придумал сам или которую собрали по теме урока."""

    __tablename__ = "custom_scenarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    topic: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(8))  # "llm" | "pack"
    data: Mapped[dict] = mapped_column(JSON)


class ClassPlan(Base):
    """Привязка класса к школьной программе: параллель и текущий раздел."""

    __tablename__ = "class_plans"

    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id"), primary_key=True)
    grade: Mapped[int] = mapped_column(Integer)
    unit: Mapped[str] = mapped_column(String(32))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PairRoom(Base):
    """Диалог двух учеников одного класса. ИИ-модератор подсказывает и разбирает ошибки."""

    __tablename__ = "pair_rooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id"), index=True)
    code: Mapped[str] = mapped_column(String(8), index=True)
    card: Mapped[str] = mapped_column(String(32))
    host_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    guest_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"), nullable=True)
    host_role: Mapped[int] = mapped_column(Integer, default=0)  # какую роль карточки взял создатель
    hinted_turn: Mapped[int] = mapped_column(Integer, default=-1)  # на какой реплике модератор уже подсказал
    status: Mapped[str] = mapped_column(String(8), default="waiting")  # waiting | active | done
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class PairMessage(Base):
    __tablename__ = "pair_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("pair_rooms.id"), index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"), nullable=True)  # None — модератор
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    text: Mapped[str] = mapped_column(Text)
    ok: Mapped[bool] = mapped_column(Boolean, default=True)  # принята ли реплика (по-английски, по очереди)
    errors: Mapped[list] = mapped_column(JSON, default=list)


# --- Настоящие классы: учитель с почтой и паролем, у каждого ученика свой код. ---


class Teacher(Base):
    __tablename__ = "teachers"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80))
    salt: Mapped[str] = mapped_column(String(32))
    digest: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TeacherSession(Base):
    __tablename__ = "teacher_sessions"

    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"), index=True)
    expires: Mapped[datetime] = mapped_column(DateTime)


class ClassOwner(Base):
    """Чей это класс. У демо-классов владельца нет: в них входят по PIN и состав менять нельзя."""

    __tablename__ = "class_owners"

    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id"), primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class StudentCode(Base):
    """Личный код ученика. Хранится открыто: учитель должен снова показать его тому, кто потерял карточку.
    Код случайный, поэтому, в отличие от пароля, ни к чему другому не подходит."""

    __tablename__ = "student_codes"
    __table_args__ = (UniqueConstraint("classroom_id", "code"),)

    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), primary_key=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id"), index=True)
    code: Mapped[str] = mapped_column(String(8))


class StudentLevel(Base):
    """Сложность, которую выбрал сам ученик: она должна совпадать на всех его устройствах."""

    __tablename__ = "student_levels"

    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), primary_key=True)
    level: Mapped[str] = mapped_column(String(4))


class AuthAttempt(Base):
    """Счётчик попыток входа: защита PIN, паролей и кодов от перебора."""

    __tablename__ = "auth_attempts"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
    since: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
