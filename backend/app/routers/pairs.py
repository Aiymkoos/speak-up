"""Диалог в паре: два ученика одного класса говорят по ролям, ИИ-модератор помогает.

Модератор (на правилах, без LLM): подсказывает фразу, если пауза затянулась, напоминает писать по-английски,
отмечает ошибки (grammar.py) и в конце мягко разбирает их для каждого ученика.
Связь — через опрос сервера раз в 1,5 секунды: так работает и на Vercel, без WebSocket.
"""

import random
import re
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import grammar, intent
from ..content.pair_cards import PAIR_CARDS, PAIR_CARDS_BY_ID, PAIR_CHECKS
from ..db import get_db
from ..dialog import pick_top_errors
from ..models import ErrorRecord, PairMessage, PairRoom, Student
from ..schemas import ErrorItem
from ..textutil import utcnow
from .auth import current_student

router = APIRouter(prefix="/api/pairs", tags=["pairs"])

PAUSE_HINT_SECONDS = 20
WAIT_MINUTES = 30
ENGLISH = re.compile(r"[A-Za-z']+")
CYRILLIC = re.compile(r"[А-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]")


class CreateIn(BaseModel):
    card: str = Field(max_length=32)
    role: int = Field(default=0, ge=0, le=1)


class JoinIn(BaseModel):
    code: str = Field(min_length=4, max_length=8)


class SayIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)


def _card(room: PairRoom) -> dict:
    return PAIR_CARDS_BY_ID[room.card]


def _role_of(room: PairRoom, student_id: int) -> int:
    if student_id == room.host_id:
        return room.host_role
    if student_id == room.guest_id:
        return 1 - room.host_role
    raise HTTPException(404, detail="pair_not_found")


def _student_for_role(room: PairRoom, role: int) -> int | None:
    return room.host_id if role == room.host_role else room.guest_id


def _accepted(db: Session, room: PairRoom) -> int:
    return len(db.scalars(select(PairMessage.id).where(
        PairMessage.room_id == room.id, PairMessage.student_id.is_not(None), PairMessage.ok.is_(True))).all())


def _moderate(db: Session, room: PairRoom, text: str) -> None:
    db.add(PairMessage(room_id=room.id, student_id=None, text=text, ok=True, errors=[]))


def _get_room(db: Session, room_id: int, student: Student) -> PairRoom:
    room = db.get(PairRoom, room_id)
    if room is None or room.classroom_id != student.classroom_id or student.id not in (room.host_id, room.guest_id):
        raise HTTPException(404, detail="pair_not_found")
    return room


@router.get("/cards")
def cards() -> list[dict]:
    return [dict(id=c["id"], emoji=c["emoji"], title=c["title"], text=c["text"], roles=c["roles"]) for c in PAIR_CARDS]


@router.post("")
def create(body: CreateIn, student: Student = Depends(current_student), db: Session = Depends(get_db)) -> dict:
    if body.card not in PAIR_CARDS_BY_ID:
        raise HTTPException(404, detail="pair_not_found")
    since = utcnow() - timedelta(minutes=WAIT_MINUTES)
    busy = set(db.scalars(select(PairRoom.code).where(
        PairRoom.classroom_id == student.classroom_id, PairRoom.status != "done", PairRoom.created_at >= since)))
    code = next(c for c in (f"{random.randint(1000, 9999)}" for _ in range(200)) if c not in busy)
    room = PairRoom(classroom_id=student.classroom_id, code=code, card=body.card, host_id=student.id, host_role=body.role)
    db.add(room)
    db.commit()
    return state(room.id, student, db)


@router.post("/join")
def join(body: JoinIn, student: Student = Depends(current_student), db: Session = Depends(get_db)) -> dict:
    since = utcnow() - timedelta(minutes=WAIT_MINUTES)
    room = db.scalar(select(PairRoom).where(
        PairRoom.classroom_id == student.classroom_id, PairRoom.code == body.code.strip(),
        PairRoom.status == "waiting", PairRoom.created_at >= since).order_by(PairRoom.id.desc()))
    if room is None:
        raise HTTPException(404, detail="pair_code_not_found")
    if room.host_id == student.id:
        raise HTTPException(409, detail="pair_own_room")
    room.guest_id = student.id
    room.status = "active"
    host = db.get(Student, room.host_id)
    card = _card(room)
    first = card["turns"][0][0]
    first_name = host.name if first == room.host_role else student.name
    _moderate(db, room, f"Привет, {host.name} и {student.name}! Я модератор. Говорите только по-английски, по очереди. "
                        f"Начинает {first_name}. Если не знаете, что сказать, подождите: я подскажу.")
    db.commit()
    return state(room.id, student, db)


@router.get("/{room_id}")
def state(room_id: int, student: Student = Depends(current_student), db: Session = Depends(get_db)) -> dict:
    room = _get_room(db, room_id, student)
    card = _card(room)
    role = _role_of(room, student.id)
    turns = card["turns"]
    accepted = _accepted(db, room)
    messages = db.scalars(select(PairMessage).where(PairMessage.room_id == room.id).order_by(PairMessage.id)).all()

    # Пауза: модератор подсказывает тому, чья очередь, один раз за реплику.
    if room.status == "active" and accepted < len(turns) and room.hinted_turn < accepted:
        last = messages[-1].created_at if messages else room.created_at
        if utcnow() - last >= timedelta(seconds=PAUSE_HINT_SECONDS):
            speaker_role, goal, hints = turns[accepted]
            speaker = db.get(Student, _student_for_role(room, speaker_role))
            _moderate(db, room, f"{speaker.name}, твоя задача: {goal.lower()}. Можно сказать: «{hints[0]}»")
            room.hinted_turn = accepted
            db.commit()
            messages = db.scalars(select(PairMessage).where(PairMessage.room_id == room.id).order_by(PairMessage.id)).all()

    names = {sid: name for sid, name in db.execute(select(Student.id, Student.name).where(
        Student.id.in_([i for i in (room.host_id, room.guest_id) if i])))}
    partner_id = room.guest_id if student.id == room.host_id else room.host_id
    current = turns[accepted] if accepted < len(turns) else None
    my_turn = room.status == "active" and current is not None and current[0] == role

    view = dict(
        id=room.id, code=room.code, status=room.status,
        card=dict(id=card["id"], emoji=card["emoji"], title=card["title"], text=card["text"]),
        role=role, role_name=card["roles"][role], partner_role_name=card["roles"][1 - role],
        partner=names.get(partner_id), me=student.name,
        step=accepted, total=len(turns), my_turn=my_turn,
        goal=current[1] if my_turn else None,
        hints=current[2] if my_turn else [],
        waiting_for=names.get(_student_for_role(room, current[0])) if current and not my_turn and room.status == "active" else None,
        my_tasks=[dict(goal=g, done=i < accepted) for i, (r, g, _) in enumerate(turns) if r == role],
        messages=[dict(id=m.id, author=names.get(m.student_id) if m.student_id else "Модератор",
                       mine=m.student_id == student.id, moderator=m.student_id is None, text=m.text,
                       ok=m.ok, noted=bool(m.errors) and m.student_id == student.id) for m in messages],
    )
    if room.status == "done":
        view["review"] = _review(messages, student.id, names.get(partner_id))
    return view


def _review(messages: list[PairMessage], student_id: int, partner: str | None) -> dict:
    mine = [m for m in messages if m.student_id == student_id and m.ok]
    errors = [ErrorItem(**e) for m in mine for e in (m.errors or [])]
    top = pick_top_errors(errors)
    words = sum(len(ENGLISH.findall(m.text)) for m in mine)
    praise = ("Отличная работа: без ошибок!" if not errors else
              "Хороший разговор! Посмотри на пару моментов ниже, в следующий раз получится ещё лучше.")
    return dict(lines=len(mine), words=words, total_errors=len(errors),
                top_errors=[e.model_dump() for e in top], praise=praise, partner=partner)


def fits_turn(card_id: str, index: int, text: str) -> bool:
    """Реплика по смыслу подходит к своей задаче. Ошибки в грамматике здесь не мешают: о них скажет разбор."""
    value = intent.clean(text)
    words = value.split()
    if len(set(words)) < 2:  # «yes yes», «hello hello»
        return False
    check = PAIR_CHECKS[card_id][index]
    if check == "food":
        return intent.ordered(value, intent.FOOD)
    if check == "drink":
        return intent.ordered(value, intent.DRINK) or bool(re.match(r"no\b|nothing\b|just water", value))
    return re.search(rf"(?<![\w'])(?:{check})", value) is not None


@router.post("/{room_id}/say")
def say(room_id: int, body: SayIn, student: Student = Depends(current_student), db: Session = Depends(get_db)) -> dict:
    room = _get_room(db, room_id, student)
    if room.status != "active":
        raise HTTPException(409, detail="pair_not_active")
    turns = _card(room)["turns"]
    accepted = _accepted(db, room)
    role = _role_of(room, student.id)
    if accepted >= len(turns) or turns[accepted][0] != role:
        raise HTTPException(409, detail="pair_not_your_turn")
    text = body.text.strip()

    if CYRILLIC.search(text) or len(ENGLISH.findall(text)) < 2:
        db.add(PairMessage(room_id=room.id, student_id=student.id, text=text, ok=False, errors=[]))
        _moderate(db, room, f"{student.name}, скажи это по-английски, хотя бы два слова. Например: «{turns[accepted][2][0]}»")
        db.commit()
        return state(room.id, student, db)

    if not fits_turn(room.card, accepted, text):
        db.add(PairMessage(room_id=room.id, student_id=student.id, text=text, ok=False, errors=[]))
        _moderate(db, room, f"{student.name}, это не к месту. Задача: {turns[accepted][1]}. Например: «{turns[accepted][2][0]}»")
        db.commit()
        return state(room.id, student, db)

    corrected, found = grammar.analyze(text)
    errors = [ErrorItem(category=f.category, student_text=text, corrected=corrected,
                        natural=turns[accepted][2][0], explanation_native=f.explanation) for f in found]
    db.add(PairMessage(room_id=room.id, student_id=student.id, text=text, ok=True,
                       errors=[e.model_dump() for e in errors]))
    for e in errors:
        db.add(ErrorRecord(student_id=student.id, source="pair", category=e.category, student_text=e.student_text,
                           corrected=e.corrected, natural=e.natural, explanation=e.explanation_native))
    student.last_active_at = utcnow()
    if accepted + 1 >= len(turns):
        room.status = "done"
        room.finished_at = utcnow()
        _moderate(db, room, "Разговор окончен, молодцы! Откройте разбор: там ваши сильные стороны и пара подсказок.")
    db.commit()
    return state(room.id, student, db)


@router.post("/{room_id}/finish")
def finish(room_id: int, student: Student = Depends(current_student), db: Session = Depends(get_db)) -> dict:
    room = _get_room(db, room_id, student)
    if room.status == "waiting":
        room.status = "done"  # никто не пришёл: комната просто закрывается
        room.finished_at = None
    elif room.status == "active":
        room.status = "done"
        room.finished_at = utcnow() if _accepted(db, room) >= 4 else None  # засчитываем, если поговорили хотя бы 4 реплики
        _moderate(db, room, "Разговор завершён досрочно. Посмотрите разбор.")
    db.commit()
    return state(room.id, student, db)
