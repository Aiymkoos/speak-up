"""Упражнения по категории ошибки: Gemini, а без него — из банка типичных ошибок."""

import random

from pydantic import BaseModel, Field

from .content.error_examples import ERROR_EXAMPLES
from .llm import LLMError, generate_json
from .schemas import Exercise, ExercisesOut

CATEGORY_RU = {
    "word_order": "порядок слов",
    "missing_be": "пропуск to be",
    "articles": "артикли",
    "tense": "времена",
    "third_person_s": "-s в 3-м лице",
    "question_form": "вопросы с do/does",
    "literal_translation": "дословный перевод",
    "prepositions": "предлоги",
    "vocabulary": "выбор слова",
    "other": "разные ошибки",
}


def from_bank(category: str, level: str, count: int) -> ExercisesOut:
    items = ERROR_EXAMPLES.get(category) or ERROR_EXAMPLES["other"]
    order = random.sample(range(len(items)), len(items))
    shift = order[len(order) // 2:] + order[: len(order) // 2]
    # Чередуем «исправь» и «переведи»; во втором задании пары — другая фраза.
    mixed = []
    for a, b in zip(order, shift):
        native, wrong, corrected, _, _ = items[a]
        mixed.append(Exercise(kind="fix", prompt=wrong, answer=corrected))
        native, wrong, corrected, _, _ = items[b]
        mixed.append(Exercise(kind="translate", prompt=native, answer=corrected))
    return ExercisesOut(category=category, level=level, source="bank", exercises=mixed[:count])


class _LLMExercises(BaseModel):
    exercises: list[Exercise] = Field(min_length=3, max_length=20)


SYSTEM = """You are an English teacher in Kazakhstan. Write practice exercises for school students whose native language is Kazakh or Russian.
Topic: the typical mistake "{topic}" (category {category}). Level: CEFR {level}.
Make exactly {count} exercises, alternating two kinds:
- kind "fix": prompt is an English sentence with exactly one typical mistake of this category, answer is the corrected sentence.
- kind "translate": prompt is a short sentence in Russian or Kazakh (mix both), answer is the natural English translation that practises this topic.
Sentences are short (max 10 words), about school, family, hobbies, food, travel. No two exercises alike."""


def generate(category: str, level: str, count: int) -> ExercisesOut:
    try:
        result = generate_json(
            _LLMExercises,
            system=SYSTEM.format(topic=CATEGORY_RU[category], category=category, level=level, count=count),
            prompt=f"Write {count} exercises.",
            mock=lambda: from_bank(category, level, count).model_dump(include={"exercises"}),
            temperature=0.8,
        )
    except LLMError:
        return from_bank(category, level, count)
    from .config import settings

    source = "bank" if settings.llm_mock else "llm"
    return ExercisesOut(category=category, level=level, source=source, exercises=result.exercises[:count])
