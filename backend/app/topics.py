"""«Своя тема»: ученик пишет тему разговора, приложение собирает из неё ролевой диалог.

С ключом Gemini сценарий пишет ИИ по той же схеме, что и готовые ситуации. Без ключа или при сбое
берётся готовый набор по ключевым словам темы (content/topic_packs.py), а если тема незнакомая,
то общий разговор о ней.
"""

import copy
import re

from pydantic import BaseModel, Field

from .config import settings
from .content.topic_packs import CITIES, GENERIC, PACKS
from .llm import LLMError, generate_json
from .schemas import ErrorCategory

CUSTOM_PREFIX = "custom-"
_WORD_START = r"(?<![a-zа-яёәғқңөұүһі])"


def _pattern(word: str) -> str:
    """Начало слова; пробел в конце ключа означает «слово целиком» («кот », но не «который»)."""
    end = r"(?![a-zа-яёәғқңөұүһі])" if word.endswith(" ") else ""
    return _WORD_START + re.escape(word.strip()) + end


def pick_pack(topic: str) -> str | None:
    text = topic.lower()
    best, best_hits = None, 0
    for key, pack in PACKS.items():
        hits = sum(1 for word in pack["match"] if re.search(_pattern(word), text + " "))
        if hits > best_hits:
            best, best_hits = key, hits
    return best


def _city(topic: str) -> str:
    text = topic.lower()
    return next((en for ru, en in CITIES.items() if ru in text), "Astana")


def city_for(topic: str) -> str:
    return _city(topic)


def _fill(value, replacements: dict):
    if isinstance(value, str):
        for key, new in replacements.items():
            value = value.replace("{" + key + "}", new)
        return value
    if isinstance(value, list):
        return [_fill(v, replacements) for v in value]
    if isinstance(value, tuple):
        return tuple(_fill(v, replacements) for v in value)
    if isinstance(value, dict):
        return {k: _fill(v, replacements) for k, v in value.items()}
    return value


def from_pack(topic: str, pack_key: str | None = None) -> dict:
    key = pack_key if pack_key in PACKS else None if pack_key == "generic" else pick_pack(topic)
    base = PACKS[key] if key else GENERIC
    city = _city(topic)
    # {name} остаётся: его подставляет диалог. Город в проверках — в нижнем регистре.
    data = _fill(copy.deepcopy(base), {"city": city, "topic": topic.strip()})
    for step in data["steps"]:
        step["check"] = [p.replace(city, city.lower()) for p in step["check"]]
        step["trap"] = list(step["trap"])
        step.setdefault("keywords", [])
    data.pop("match", None)
    data["pack"] = key or "generic"
    data["topic"] = topic.strip()
    return data


class _LLMTrap(BaseModel):
    text: str = Field(min_length=1, max_length=40)
    category: ErrorCategory
    replaces: str = Field(max_length=60)
    explanation_ru: str = Field(min_length=1, max_length=200)


class _LLMStep(BaseModel):
    ai: str = Field(min_length=1, max_length=120)
    goal_ru: str = Field(min_length=1, max_length=120)
    samples: list[str] = Field(min_length=2, max_length=3)
    start: str = Field(min_length=1, max_length=40)
    template: str = Field(min_length=1, max_length=80)
    chunks: list[str] = Field(min_length=2, max_length=5)
    trap: _LLMTrap
    reactions: list[str] = Field(min_length=1, max_length=3)
    reprompt: str = Field(min_length=1, max_length=100)


class _LLMScenario(BaseModel):
    title_ru: str = Field(min_length=1, max_length=40)
    emoji: str = Field(default="💬", max_length=4)
    goal_ru: str = Field(min_length=1, max_length=140)
    character: str = Field(min_length=1, max_length=20)
    ai_role_ru: str = Field(min_length=1, max_length=60)
    ai_role_en: str = Field(min_length=1, max_length=80)
    outro: str = Field(min_length=1, max_length=100)
    steps: list[_LLMStep] = Field(min_length=4, max_length=5)


SYSTEM = """You write short role-play dialogues for school students in Kazakhstan learning English (CEFR {level}).
The student chose the topic (in Russian or Kazakh): "{topic}". Create a role-play with a friendly character.
Rules: 4 steps. In each step the character says one short line in English (max 12 words) and the student has one clear task.
goal_ru: the student's task in Russian. samples: 2 short model answers (max 10 words, level {level}); samples[0] is the best one.
start: the beginning of samples[0]; template: samples[0] with one gap ___; chunks: samples[0] split into 2-4 chunks in the correct order (without final punctuation);
trap: a typical mistake of Russian/Kazakh speakers for one chunk (replaces = the exact text of that chunk), with a Russian explanation for a 13-year-old.
reactions: short in-role reactions; reprompt: how the character asks again. Use {{name}} for the student's name in lines if needed. No unsafe or adult content."""


def from_llm(topic: str, level: str, words: list[str] | None = None) -> dict:
    system = SYSTEM.format(level=level, topic=topic.strip())
    if words:
        system += "\nThis is the current school unit. Use these vocabulary words in the lines and model answers where natural: " + ", ".join(words) + "."
    result = generate_json(_LLMScenario, system=system, prompt=f"Topic: {topic.strip()}", mock=lambda: {}, temperature=0.7)
    steps = []
    for s in result.steps:
        chunks = s.chunks
        replaces = s.trap.replaces if s.trap.replaces in chunks else chunks[0]
        steps.append(dict(
            ai=s.ai, goal=s.goal_ru, samples=s.samples, start=s.start, template=s.template, chunks=chunks,
            trap=[s.trap.text, s.trap.category, replaces, s.trap.explanation_ru], full=s.samples[0],
            reactions=s.reactions, reprompt=s.reprompt, keywords=[],
            check=[r"[a-z']+ [a-z']+"],  # запасная проверка, если ИИ во время диалога недоступен
        ))
    return dict(title=result.title_ru, emoji=result.emoji, goal=result.goal_ru, character=result.character,
                ai_role=result.ai_role_ru, ai_role_en=result.ai_role_en, outro=result.outro, steps=steps,
                pack="llm", topic=topic.strip())


def build(topic: str, level: str, pack_key: str | None = None, words: list[str] | None = None) -> tuple[str, dict]:
    """Вернуть (источник, сценарий без id).

    pack_key: None — подобрать набор по словам темы, "generic" — общий разговор, иначе ключ набора.
    words: лексика раздела программы, которую ИИ вставит в диалог.
    """
    if not settings.llm_mock:
        try:
            return "llm", from_llm(topic, level, words)
        except LLMError:
            pass
    return "pack", from_pack(topic, pack_key)


def scenario_from_row(row) -> dict:
    data = dict(row.data)
    data["id"] = f"{CUSTOM_PREFIX}{row.id}"
    return data
