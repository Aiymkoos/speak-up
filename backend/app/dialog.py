"""Логика ролевого диалога: оценка реплики, лестница подсказок, разбор.

Диалог идёт по сценарию. LLM (если доступен) только оценивает реплику ученика и пишет
короткую реакцию персонажа; следующий вопрос берётся из сценария. Без LLM работают
правила: ключевые слова шага и поиск типичных ошибок (grammar.py).
"""

import random
import re
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher

from pydantic import BaseModel, Field

from . import grammar, intent
from .config import settings
from .llm import LLMError, generate_json
from .schemas import ERROR_CATEGORIES, DialogHintOut, ErrorItem, HintChunk, HintTrap, HistoryItem

MAX_TOP_ERRORS = 3


_LATIN = dict(zip("абвгдеёзийклмнопрстуфыэәіңғүұқөһ", "a b v g d e yo z i i k l m n o p r s t u f y e a i n g u u k o h".split()))
_LATIN |= {"ж": "zh", "ш": "sh", "ч": "ch", "щ": "sh", "х": "kh", "ц": "ts", "ю": "yu", "я": "ya", "ь": "", "ъ": ""}


def english_name(name: str) -> str:
    """«Аружан Т.» → «Aruzhan»: в английской реплике имя латиницей и без первой буквы фамилии."""
    words = [w for w in name.split() if not re.fullmatch(r"\w\.*", w)] or name.split()
    word = " ".join(words)
    if not re.search("[а-яёәіңғүұқөһ]", word.lower()):
        return word
    return " ".join("".join(_LATIN.get(c, c) for c in w.lower()).capitalize() for w in words)


def personalize(text: str, name: str) -> str:
    return text.replace("{name}", english_name(name))


_AGE = r"\b(?:\d{1,2}|ten|eleven|twelve|(?:thir|four|fif|six|seven|eigh|nine)teen)\b"


def _own_age(sample: str, text: str) -> str:
    """Ученику 12, а в образце fifteen: в образец ставим его возраст."""
    age = re.search(_AGE, text.lower())
    return re.sub(_AGE, age[0], sample) if age else sample


def step_count(scenario: dict) -> int:
    return len(scenario["steps"])


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9'?\s]", " ", text.lower().replace("’", "'")).split())


@dataclass
class TurnResult:
    fits: bool
    reaction: str
    errors: list[ErrorItem]
    aside: bool = False  # не по задаче, но к месту: персонаж ответил, ошибки нет


class _LLMTurn(BaseModel):
    fits_step: bool
    reaction: str = Field(min_length=1, max_length=200)
    errors: list[ErrorItem] = Field(default_factory=list, max_length=3)


TURN_SYSTEM = """You are {character}, {ai_role}. You are in a role-play with a school student from Kazakhstan who is learning English (CEFR level {level}). Stay in role, be warm, use simple words.

Scene: {title}. The student's current task (in Russian): {goal}. You just said: "{ai_line}". Good example answers: {samples}.

Analyze the student's last message and return JSON:
- fits_step: true only if the student performs ALL requested actions (mentioning keywords is insufficient), even with grammar mistakes or in a different way. false if it is off-topic, empty or not in English.
- reaction: your reply in role, in English, at most 12 words, level {level}. If fits_step is true, react briefly to what the student said and do NOT ask the next question (it is added automatically). If false, kindly ask again in a simpler way.
- errors: up to 2 real grammar or word-choice mistakes. Ignore capital letters, punctuation, contractions and a missing final period: the text may come from speech recognition. Focus on typical mistakes of Kazakh and Russian speakers. For each: category (one of: {categories}), student_text (the student's sentence), corrected (the same sentence with minimal corrections), natural (how a native speaker would say it in this situation), explanation_native (one short sentence in Russian for a 14-year-old). No mistakes -> empty list."""


def _by_rules(step: dict, text: str, name: str, scenario_id: str, index: int) -> TurnResult:
    corrected, found = grammar.analyze(text)
    # «Как сказал бы носитель» — образец шага, если он про то же самое; иначе исправленная фраза ученика.
    natural = max(
        (personalize(s, name) for s in step["samples"]),
        key=lambda s: SequenceMatcher(None, _norm(s), _norm(corrected)).ratio(),
    )
    if SequenceMatcher(None, _norm(natural), _norm(corrected)).ratio() < 0.45:
        natural = corrected
    natural = _own_age(natural, corrected)
    errors = [
        ErrorItem(
            category=f.category,
            student_text=text.strip(),
            corrected=corrected,
            natural=natural,
            explanation_native=f.explanation,
        )
        for f in found
    ]
    if step.get("check"):
        fits = intent.fits_patterns(step["check"], text, step["ai"])  # своя тема или тема урока
    else:
        fits = intent.fits(scenario_id, index, text, english_name(name))
    reaction = step["reprompt"]
    if fits:
        reaction = intent.reply_to(step["ai"], text) or random.choice(step["reactions"])
    aside = None if fits else intent.side_reply(scenario_id, index, text)
    return TurnResult(fits, personalize(aside or reaction, name), errors, bool(aside))


def evaluate_turn(
    scenario: dict, step_index: int, text: str, level: str, history: list[HistoryItem], name: str
) -> TurnResult:
    step = scenario["steps"][step_index]
    if settings.llm_mock:
        return _by_rules(step, text, name, scenario['id'], step_index)

    system = TURN_SYSTEM.format(
        character=scenario["character"],
        ai_role=scenario["ai_role_en"],
        level=level,
        title=scenario["title"],
        goal=step["goal"],
        ai_line=personalize(step["ai"], name),
        samples=" | ".join(personalize(s, name) for s in step["samples"]),
        categories=", ".join(ERROR_CATEGORIES),
    )
    recent = "\n".join(
        f"{scenario['character'] if h.role == 'ai' else 'Student'}: {h.text}" for h in history[-6:]
    )
    prompt = f"Conversation so far:\n{recent}\n\nStudent's last message: {text}"
    try:
        result = generate_json(_LLMTurn, system=system, prompt=prompt, mock=lambda: {}, temperature=0.5)
    except LLMError:
        # Лимит бесплатного тарифа или сбой: диалог продолжается на правилах.
        return _by_rules(step, text, name, scenario['id'], step_index)

    natural = personalize(step["samples"][0], name)
    errors = [e if e.natural else e.model_copy(update={"natural": natural}) for e in result.errors[:2]]
    aside = not result.fits_step and bool(intent.side_reply(scenario["id"], step_index, text))
    return TurnResult(result.fits_step, result.reaction.strip(), errors, aside)


def build_hint(scenario: dict, step_index: int, hint_level: int, name: str) -> DialogHintOut:
    step = scenario["steps"][step_index]
    full = personalize(step["full"], name)
    end = full[-1] if full[-1] in ".?!" else "."
    if hint_level == 1:
        return DialogHintOut(hint_level=1, kind="start", text=personalize(step["start"], name))
    if hint_level == 2:
        return DialogHintOut(hint_level=2, kind="template", text=personalize(step["template"], name))
    if hint_level == 3:
        chunks = [HintChunk(id=f"c{i}", text=personalize(t, name)) for i, t in enumerate(step["chunks"])]
        trap_text, category, _, explanation = step["trap"]
        traps = [HintTrap(id="d0", category=category, explanation_native=explanation)]
        return DialogHintOut(
            hint_level=3,
            kind="chunks",
            chunks=[*chunks, HintChunk(id="d0", text=trap_text)],
            answer=[c.id for c in chunks],
            traps=traps,
            end=end,
            full=full,
        )
    return DialogHintOut(hint_level=4, kind="full", text=full, full=full)


def pick_top_errors(errors: list[ErrorItem]) -> list[ErrorItem]:
    """Не больше трёх главных ошибок: по одной на категорию, сначала самые частые."""
    counts = Counter(e.category for e in errors)
    first: dict[str, ErrorItem] = {}
    for e in errors:
        first.setdefault(e.category, e)
    ordered = sorted(first.values(), key=lambda e: -counts[e.category])
    return ordered[:MAX_TOP_ERRORS]
