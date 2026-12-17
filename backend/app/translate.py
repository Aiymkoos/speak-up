"""Перевод реплик персонажа на русский для кнопки «Перевод».

Реплики из сценариев и наборов тем переводятся по готовому словарю. Если в реплике
осталось что-то непереведённое (её придумал ИИ) и ИИ доступен, переводит ИИ.
"""

import re

from pydantic import BaseModel, Field

from .config import settings
from .content.translations import TRANSLATIONS
from .llm import LLMError, generate_json

_LATIN = re.compile(r"[A-Za-z]{2,}")


class _Translation(BaseModel):
    ru: str = Field(min_length=1, max_length=400)


def _fill(text: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text


def by_dictionary(text: str, name: str, city: str | None = None) -> tuple[str, bool]:
    """(перевод, полный ли он). Длинные реплики заменяются первыми."""
    values = {"name": name, "city": city or "Astana"}
    pairs = sorted(((_fill(en, values), _fill(ru, values)) for en, ru in TRANSLATIONS.items()),
                   key=lambda pair: len(pair[0]), reverse=True)
    result = text
    for en, ru in pairs:
        if en in result:
            result = result.replace(en, ru)
    rest = result
    for keep in (name, values["city"]):
        rest = rest.replace(keep, "")
    return result, not _LATIN.search(rest)


def translate(text: str, name: str, city: str | None = None) -> tuple[str, bool]:
    result, complete = by_dictionary(text, name, city)
    if complete or settings.llm_mock:
        return result, complete
    try:
        answer = generate_json(
            _Translation,
            "Ты переводчик для школьников. Переводи с английского на русский просто и естественно.",
            f"Переведи реплику собеседника на русский. Имена не переводи.\n\n{text}",
            mock=lambda: {"ru": result},
            temperature=0.2,
        )
        return answer.ru, True
    except LLMError:
        return result, False
