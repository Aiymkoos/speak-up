"""Пароли, случайные коды и защита входа от перебора."""

import hashlib
import os
import secrets
from datetime import timedelta

from fastapi import HTTPException, Request
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import AuthAttempt
from .textutil import utcnow

# Без похожих знаков: 0/O, 1/I/L. Дети переписывают код с карточки.
ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
CODE_LENGTH = 6
WINDOW = timedelta(minutes=15)


def random_code(length: int = CODE_LENGTH) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600_000).hex()


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def client_ip(request: Request) -> str:
    # На Vercel адрес клиента ставит сама платформа. В других местах заголовок мог бы подделать кто угодно.
    if os.getenv("VERCEL"):
        return request.headers.get("x-real-ip", "") or "unknown"
    return request.client.host if request.client else "unknown"


class Attempts:
    """Попытку записываем до проверки секрета, иначе пачка параллельных запросов обойдёт лимит.

    per_ip — сколько раз можно ошибиться с одного адреса, total — со всех адресов вместе.
    Вся школа часто выходит в сеть под одним адресом, поэтому для учеников per_ip щедрый.
    """

    def __init__(self, db: Session, request: Request, kind: str, target: str, per_ip: int, total: int):
        target = hashlib.sha256(target.encode()).hexdigest()[:32]  # почту в журнале попыток не держим
        self.db = db
        self.limits = {f"{kind}:{target}:{client_ip(request)}"[:200]: per_ip, f"{kind}:{target}": total}
        self.blocked = False

    def start(self) -> "Attempts":
        now = utcnow()
        self.db.execute(delete(AuthAttempt).where(AuthAttempt.since < now - WINDOW))
        for key, limit in self.limits.items():
            bump = update(AuthAttempt).where(AuthAttempt.key == key).values(count=AuthAttempt.count + 1)
            if not self.db.execute(bump).rowcount:
                try:
                    with self.db.begin_nested():
                        self.db.add(AuthAttempt(key=key, count=1, since=now))
                except IntegrityError:  # счётчик одновременно создал другой запрос
                    self.db.execute(bump)
            count = self.db.scalar(select(AuthAttempt.count).where(AuthAttempt.key == key)) or 0
            self.blocked = self.blocked or count > limit
        self.db.commit()
        return self

    def check(self) -> "Attempts":
        self.start()
        if self.blocked:
            raise HTTPException(429, "too_many_attempts", headers={"Retry-After": str(int(WINDOW.total_seconds()))})
        return self

    def success(self) -> None:
        """Верный вход не считается попыткой подбора."""
        for key in self.limits:
            self.db.execute(update(AuthAttempt).where(AuthAttempt.key == key, AuthAttempt.count > 0).values(count=AuthAttempt.count - 1))
