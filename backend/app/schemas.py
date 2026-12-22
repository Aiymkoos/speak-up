from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Единые коды ошибок: разбор, статистика и упражнения используют только их.
ERROR_CATEGORIES: tuple[str, ...] = (
    "word_order",
    "missing_be",
    "articles",
    "tense",
    "third_person_s",
    "question_form",
    "literal_translation",
    "prepositions",
    "vocabulary",
    "context",
    "other",
)
ErrorCategory = Literal[
    "word_order",
    "missing_be",
    "articles",
    "tense",
    "third_person_s",
    "question_form",
    "literal_translation",
    "prepositions",
    "vocabulary",
    "context",
    "other",
]
Level = Literal["A1", "A2", "B1"]


class ErrorItem(BaseModel):
    category: ErrorCategory
    student_text: str
    corrected: str
    natural: str | None = None  # как сказал бы носитель
    explanation_native: str


# --- вход ---


class StudentLoginIn(BaseModel):
    password: str = Field(default="", max_length=128)
    name: str = Field(min_length=1, max_length=60)
    class_code: str = Field(min_length=1, max_length=32)


class StudentSessionOut(BaseModel):
    token: str
    student_id: int
    name: str
    class_code: str
    class_name: str
    level: Level
    new: bool = False  # сложность ещё не выбрана: показываем короткий тест


class StudentCodeIn(BaseModel):
    class_code: str = Field(min_length=1, max_length=32)
    code: str = Field(min_length=1, max_length=16)


class ClassInfoOut(BaseModel):
    class_code: str
    class_name: str
    kind: Literal["codes", "demo", "password"]


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=5, max_length=120, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    password: str = Field(min_length=8, max_length=128)


class AccountLoginIn(BaseModel):
    email: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class PasswordChangeIn(BaseModel):
    old: str = Field(min_length=1, max_length=128)
    new: str = Field(min_length=8, max_length=128)


class ClassIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    level: Level = "A2"


class NewClassIn(ClassIn):
    students: list[str] = Field(default_factory=list, max_length=60)


class NamesIn(BaseModel):
    names: list[str] = Field(min_length=1, max_length=60)


class LevelIn(BaseModel):
    level: Level


class RenameIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class TeacherLoginIn(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)  # PIN могут прислать числом

    class_code: str = Field(min_length=1, max_length=32)
    pin: str = Field(min_length=1, max_length=16)


class TeacherSessionOut(BaseModel):
    class_code: str
    class_name: str
    token: str


# --- режим 1: «Мысль → фраза» ---

# Роль блока во фразе: по ней раскрашивается карта порядка слов.
Role = Literal["who", "action", "be", "aux", "what", "where", "when", "how"]


class Chunk(BaseModel):
    id: str
    text: str
    role: Role


class NativeChunk(BaseModel):
    text: str
    role: Role


class Distractor(BaseModel):
    id: str
    text: str
    category: ErrorCategory
    replaces: str | None = None  # id блока, который ловушка изображает
    explanation_native: str


class Phrase(BaseModel):
    source: Literal["bank", "llm"]
    native_text: str
    native_lang: Literal["ru", "kk", "other"]
    end: Literal[".", "?", "!"]
    target: str
    chunks: list[Chunk]  # в правильном порядке
    distractors: list[Distractor]
    native_chunks: list[NativeChunk]
    allow_time_front: bool = False  # «Yesterday I went…» тоже верно
    sig: str = Field(default="", max_length=64)  # подпись сервера: проверяем только те фразы, что собрали сами


class ConstructIn(BaseModel):
    native_text: str = Field(min_length=1, max_length=200)
    level: Level = "A2"


class ConstructOut(BaseModel):
    found: bool
    phrase: Phrase | None = None
    suggestions: list[str] = []
    related: bool = False  # в предложенных мыслях есть слова ученика
    care: bool = False  # тревожные слова: вместо задания показываем, к кому обратиться
    unknown: list[str] = []  # слова, которых нет в словаре конструктора
    notice: str | None = None  # код для словаря строк, например llm_unavailable


class ExamplesOut(BaseModel):
    examples: list[str]


class CheckIn(BaseModel):
    student_id: int
    attempt_id: int | None = None
    phrase: Phrase
    assembled: list[str] = Field(min_length=1, max_length=12)


class Hint(BaseModel):
    category: ErrorCategory | None  # None — фраза просто не дособрана
    explanation_native: str
    highlight: list[str] = []


class CheckOut(BaseModel):
    ok: bool
    attempt_id: int
    sentence: str
    hint: Hint | None = None
    xp: int = 0  # очки за эту сборку; за повтор той же фразы в тот же день — ноль


class SpeechCheckIn(BaseModel):
    target: str = Field(min_length=1, max_length=300)
    spoken: str = Field(max_length=300)
    alternatives: list[str] = Field(default_factory=list, max_length=5)
    typed: bool = False  # набрано на клавиатуре, а не распознано с голоса
    attempt_id: int | None = None


class SpeechCheckOut(BaseModel):
    ok: bool
    score: float
    feedback: Literal["great", "almost", "retry"]
    heard: str
    missing_words: list[str]
    errors: list[ErrorItem] = []


# --- сценарии ---


class ScenarioOut(BaseModel):
    id: str
    title: str
    goal: str
    ai_role: str
    character: str
    emoji: str | None = None


class CustomTopicIn(BaseModel):
    topic: str = Field(min_length=3, max_length=120)
    level: Level = "A2"
    # Ключ готового набора или "generic"; пусто — подобрать по словам темы.
    pack: str | None = Field(default=None, max_length=20)


class TranslateIn(BaseModel):
    dialog_id: int
    text: str = Field(min_length=1, max_length=400)
    lang: Literal["ru", "kk"] = "ru"


class TranslateOut(BaseModel):
    text: str
    complete: bool


class TopicPreviewIn(BaseModel):
    topic: str = Field(min_length=3, max_length=120)


class TopicPreviewOut(BaseModel):
    """Что получится из темы: диалог от ИИ, похожий готовый набор или общий разговор."""
    source: Literal["llm", "pack", "generic", "care"]
    pack: str | None = None
    title: str | None = None
    emoji: str | None = None
    goal: str | None = None


# --- режим 2: ролевой диалог ---


class DialogStartIn(BaseModel):
    student_id: int
    scenario_id: str
    level: Level = "A2"


class DialogStartOut(BaseModel):
    dialog_id: int
    scenario: ScenarioOut
    total_steps: int
    step_index: int
    ai_line: str
    step_goal: str


class HistoryItem(BaseModel):
    role: Literal["ai", "student"]
    text: str = Field(max_length=500)


class DialogTurnIn(BaseModel):
    dialog_id: int
    step_index: int = Field(ge=0)
    student_text: str = Field(min_length=1, max_length=300)
    level: Level = "A2"
    misses: int = Field(default=0, ge=0, le=20)  # сколько раз подряд ответ был не по теме
    history: list[HistoryItem] = Field(default_factory=list, max_length=40)


class DialogTurnOut(BaseModel):
    reply: str
    fits: bool
    errors: list[ErrorItem]
    step_index: int
    step_goal: str | None
    done: bool
    care: bool = False


class DialogHintIn(BaseModel):
    dialog_id: int
    step_index: int = Field(ge=0)
    hint_level: int = Field(ge=1, le=4)


class HintChunk(BaseModel):
    id: str
    text: str


class HintTrap(BaseModel):
    id: str
    category: ErrorCategory
    explanation_native: str


class DialogHintOut(BaseModel):
    hint_level: int
    kind: Literal["start", "template", "chunks", "full"]
    text: str | None = None
    chunks: list[HintChunk] = []  # для уровня 3: правильные блоки и ловушки
    answer: list[str] = []  # правильный порядок id
    traps: list[HintTrap] = []
    end: str = "."
    full: str | None = None


class DialogReviewIn(BaseModel):
    dialog_id: int
    # Что ученик видел в этом разговоре. Нужно только временной базе: реплики могли попасть
    # на разные экземпляры сервера. С общей базой эти поля не используются.
    errors: list[ErrorItem] = Field(default_factory=list, max_length=60)
    turns: int = Field(default=0, ge=0, le=500)
    hints_used: int = Field(default=0, ge=0, le=500)


class DialogReviewOut(BaseModel):
    top_errors: list[ErrorItem]
    total_errors: int
    turns: int
    hints_used: int


# --- панель учителя ---


class StudentRow(BaseModel):
    id: int
    name: str
    phrases: int
    dialogs: int
    errors: int
    last_active: datetime | None


class CategoryStat(BaseModel):
    category: ErrorCategory
    errors: int
    share_errors: float  # доля среди всех ошибок класса
    students_affected: int  # у скольких учеников это частая ошибка (>= threshold раз)
    share_students: float


class ClassTotals(BaseModel):
    students: int
    phrases: int
    dialogs: int
    errors: int


class ClassStatsOut(BaseModel):
    class_code: str
    class_name: str
    level: Level
    threshold: int
    totals: ClassTotals
    students: list[StudentRow]
    categories: list[CategoryStat]


class ErrorExample(BaseModel):
    student_text: str
    corrected: str
    natural: str | None
    explanation_native: str
    source: str
    created_at: datetime


class StudentCategory(BaseModel):
    category: ErrorCategory
    count: int
    examples: list[ErrorExample]


class ExercisesIn(BaseModel):
    category: ErrorCategory
    level: Level = "A2"
    count: int = Field(default=10, ge=1, le=20)


class Exercise(BaseModel):
    kind: Literal["fix", "translate"]  # исправь ошибку / переведи
    prompt: str = Field(min_length=1, max_length=300)
    answer: str = Field(min_length=1, max_length=300)


class ExercisesOut(BaseModel):
    category: ErrorCategory
    level: Level
    source: Literal["bank", "llm"]
    exercises: list[Exercise]


class StudentDetailOut(BaseModel):
    id: int
    name: str
    phrases: int
    dialogs: int
    errors: int
    last_active: datetime | None
    weeks: list[dict] = []  # работа и точность по неделям
    categories: list[StudentCategory]
