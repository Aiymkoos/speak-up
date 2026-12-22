"""Единая точка обращения к LLM (Gemini API).

Каждая функция приложения, которой нужен LLM, вызывает generate_json() и передаёт
свою мок-функцию. В мок-режиме (нет ключа или LLM_MOCK=true) вызывается мок.
Ответ модели всегда проверяется Pydantic-схемой: при невалидном JSON один повтор,
потом понятная ошибка.

Если лимит бесплатного тарифа исчерпан или сеть недоступна, бросается LLMUnavailable,
и вызывающий код переключается на запасной вариант (тот же мок или правила).
"""

import json
import logging
import time
from collections.abc import Callable
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from .config import settings

log = logging.getLogger("speakup.llm")

# После сбоя (лимит, ключ, сеть) минуту сразу работаем на правилах, чтобы каждая реплика не ждала таймаута.
PAUSE_SECONDS = 60
_paused_until = 0.0

T = TypeVar("T", bound=BaseModel)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class LLMError(Exception):
    """Ответ получить не удалось. code уходит на фронтенд, текст для человека — в словаре строк."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


class LLMUnavailable(LLMError):
    """Лимит, таймаут или нет сети: стоит переключиться на запасной вариант."""


def llm_mode() -> str:
    return "mock" if settings.llm_mock else "gemini"


def _call_gemini(system: str, prompt: str) -> str:
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
        },
    }
    global _paused_until
    if time.monotonic() < _paused_until:
        raise LLMUnavailable("llm_unavailable", "пауза после сбоя")
    try:
        resp = httpx.post(
            GEMINI_URL.format(model=settings.llm_model),
            json=body,
            headers={"x-goog-api-key": settings.gemini_api_key},
            timeout=settings.llm_timeout,
        )
    except Exception as exc:  # не только httpx.HTTPError: кривой ключ или адрес дают другие исключения
        _paused_until = time.monotonic() + PAUSE_SECONDS
        raise LLMUnavailable("llm_unavailable", str(exc)) from exc

    if resp.status_code >= 400:
        _paused_until = time.monotonic() + PAUSE_SECONDS
    if resp.status_code == 429 or resp.status_code >= 500:
        raise LLMUnavailable("llm_unavailable", f"HTTP {resp.status_code}: {resp.text[:300]}")
    if resp.status_code >= 400:
        raise LLMError("llm_request_failed", f"HTTP {resp.status_code}: {resp.text[:300]}")

    try:
        parts = resp.json()["candidates"][0]["content"]["parts"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise LLMError("llm_empty", resp.text[:300]) from exc
    # Части с thought=true — рассуждения модели, ответ в остальных.
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()


def generate_json(
    schema: type[T],
    system: str,
    prompt: str,
    mock: Callable[[], dict],
    temperature: float = 0.6,
) -> T:
    """Вернуть ответ LLM как объект schema (или мок в мок-режиме).

    temperature пока не передаём: новые модели Gemini параметры сэмплирования не принимают.
    """
    if settings.llm_mock:
        return schema.model_validate(mock())

    schema_hint = json.dumps(schema.model_json_schema(), ensure_ascii=False)
    full_prompt = (
        f"{prompt}\n\nОтветь только JSON-объектом по этой JSON-схеме, без пояснений:\n{schema_hint}"
    )

    last_error = ""
    for attempt in range(2):
        text = _call_gemini(system, full_prompt)
        try:
            return schema.model_validate_json(_strip_fences(text))
        except ValidationError as exc:
            last_error = str(exc)[:500]
            log.warning("LLM вернул невалидный JSON (попытка %s): %s", attempt + 1, last_error)
            full_prompt += (
                "\n\nПредыдущий ответ не прошёл проверку схемы. "
                "Верни строго один JSON-объект по схеме."
            )
    raise LLMError("llm_bad_json", last_error)
