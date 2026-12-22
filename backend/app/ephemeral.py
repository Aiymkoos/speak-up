"""Работа без общей базы: на Vercel без DATABASE_URL у каждого экземпляра функции своя SQLite в /tmp.

Токен сессии и id диалога здесь самодостаточны: любой экземпляр проверит подпись и восстановит
ученика или диалог у себя, поэтому вход не сбрасывается. Статистику между экземплярами это
не переносит, для неё нужен Postgres. С настоящей базой этот модуль не используется.
"""

import base64
import hashlib
import hmac
import json
import secrets
import time

from .config import settings
from .content.scenarios import SCENARIOS

# Запасной ключ открыт в репозитории. Это допустимо только здесь: во временной базе есть лишь
# демо-классы, вход в которые и так открыт (без пароля, PIN указан в README).
_KEY = (settings.session_secret or "speak-up-public-demo").encode()
_SCENARIO_IDS = [s["id"] for s in SCENARIOS]


def _sign(payload: str) -> str:
    return hmac.new(_KEY, payload.encode(), hashlib.sha256).hexdigest()


def make_token(kind: str, class_code: str, seconds: int, name: str = "") -> str:
    data = dict(k=kind, c=class_code, n=name, e=int(time.time()) + seconds, r=secrets.token_hex(4))
    payload = base64.urlsafe_b64encode(json.dumps(data, ensure_ascii=False).encode()).decode().rstrip("=")
    return f"{payload}.{_sign(payload)}"


def read_token(token: str, kind: str) -> dict | None:
    payload, _, signature = token.partition(".")
    if not settings.ephemeral_db or not hmac.compare_digest(_sign(payload).encode(), signature.encode()):
        return None
    data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    return data if data["k"] == kind and data["e"] > time.time() else None


def student_id(class_code: str, name_key: str) -> int:
    """Одинаковый id ученика на всех экземплярах (номера демо-учеников меньше тысячи)."""
    digest = hashlib.sha256(f"{class_code}:{name_key}".encode()).digest()
    return 1000 + int.from_bytes(digest[:6], "big")


def new_dialog_id(scenario_id: str) -> int:
    """В id диалога зашит номер ситуации. 0 — своя тема: её данные есть только на одном экземпляре."""
    index = _SCENARIO_IDS.index(scenario_id) + 1 if scenario_id in _SCENARIO_IDS else 0
    return (secrets.randbelow(2 ** 40) + 1000) * 16 + index


def scenario_of(dialog_id: int) -> str | None:
    index = dialog_id % 16
    return _SCENARIO_IDS[index - 1] if dialog_id >= 16000 and 1 <= index <= len(_SCENARIO_IDS) else None
