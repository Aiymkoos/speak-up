"""Логика режима «Мысль → фраза»: поиск фразы, генерация через LLM, проверка сборки и речи."""

import hashlib
import hmac
import random
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .config import settings
from .content.phrases import PHRASES
from .patterns import PATTERNS
from .llm import generate_json
from .phrasegen import parse
from .schemas import (
    ERROR_CATEGORIES,
    Chunk,
    Distractor,
    ErrorCategory,
    Hint,
    NativeChunk,
    Phrase,
    Role,
)

LEVEL_ORDER = {"A1": 1, "A2": 2, "B1": 3}
BANK_MATCH_THRESHOLD = 0.85


# ---------- общие помощники ----------


def norm_native(text: str) -> str:
    text = text.casefold().replace("ё", "е")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def capitalize_first(text: str) -> str:
    return text[:1].upper() + text[1:]


def join_chunks(texts: list[str], end: str) -> str:
    return capitalize_first(" ".join(texts)) + end


def allows_time_front(chunks: list[Chunk], end: str) -> bool:
    # «I went to the shop yesterday» и «Yesterday I went to the shop» — оба варианта верны.
    return end == "." and len(chunks) > 2 and chunks[-1].role == "when" and any(c.role == "who" for c in chunks)


def make_phrase(
    *,
    source: Literal["bank", "llm"],
    native_text: str,
    native_lang: str,
    end: str,
    en: list[tuple[str, str]],
    traps: list[tuple[str, str, int | None, str]],
    native: list[tuple[str, str]],
    joined: bool = False,
) -> Phrase:
    """traps: (текст, категория, индекс изображаемого блока или None, объяснение)."""
    chunks = [Chunk(id=f"c{i}", text=text, role=role) for i, (text, role) in enumerate(en)]
    distractors = [
        Distractor(
            id=f"d{i}",
            text=text,
            category=category,
            replaces=f"c{index}" if index is not None else None,
            explanation_native=explanation,
        )
        for i, (text, category, index, explanation) in enumerate(traps)
    ]
    return Phrase(
        source=source,
        native_text=native_text,
        native_lang=native_lang,
        end=end,
        target=join_chunks([c.text for c in chunks], end),
        chunks=chunks,
        distractors=distractors,
        native_chunks=[NativeChunk(text=t, role=r) for t, r in native],
        allow_time_front=not joined and allows_time_front(chunks, end),
    )


# ---------- банк фраз ----------


def _bank_phrase(entry: dict, lang: str, native_text: str, native: list[tuple[str, str]]) -> Phrase:
    en_texts = [text for text, _ in entry["en"]]
    traps = [
        (text, category, en_texts.index(replaces) if replaces is not None else None, explanation)
        for text, category, replaces, explanation in entry["traps"]
    ]
    return make_phrase(
        source="bank",
        native_text=native_text,
        native_lang=lang,
        end=entry["end"],
        en=entry["en"],
        traps=traps,
        native=native,
    )


def _reorder_to_student(native: list[tuple[str, str]], tokens: list[str]) -> list[tuple[str, str]]:
    """Расставить родные блоки в том порядке, в каком их написал ученик (русский порядок свободный)."""
    used: set[int] = set()

    def position(chunk_text: str) -> int:
        first = norm_native(chunk_text).split()[0]
        for i, token in enumerate(tokens):
            if token == first and i not in used:
                used.add(i)
                return i
        return len(tokens)

    return sorted(native, key=lambda item: position(item[0]))


# «дукенге» вместо «дүкенге»: на многих клавиатурах нет казахской раскладки.
_KAZAKH_FOLD = str.maketrans("әғқңөұүһі", "агкноуухи")


def _is_typo(typed: str, word: str) -> bool:
    """Одна опечатка в середине слова. Окончания не трогаем: «бардым» и «бардың» — разные мысли."""
    if min(len(typed), len(word)) < 5 or typed[0] != word[0] or typed[-1] != word[-1] or abs(len(typed) - len(word)) > 1:
        return False
    i = next((k for k, (a, b) in enumerate(zip(typed, word)) if a != b), min(len(typed), len(word)))
    return typed[i + 1:] == word[i:] or typed[i:] == word[i + 1:] or typed[i + 1:] == word[i + 1:]


def _fix_tokens(tokens: list[str], candidate: list[str]) -> list[str] | None:
    """Слова ученика в написании банка или None, если это другая фраза."""
    if len(tokens) != len(candidate):
        return None
    rest = list(candidate)
    out: list[str | None] = []
    for token in tokens:
        folded = token.translate(_KAZAKH_FOLD)
        word = next((w for w in rest if w == token), None) or next(
            (w for w in rest if w.translate(_KAZAKH_FOLD) == folded), None)
        if word:
            rest.remove(word)
        out.append(word)
    if len(rest) == 1 and _is_typo(tokens[out.index(None)].translate(_KAZAKH_FOLD), rest[0].translate(_KAZAKH_FOLD)):
        out[out.index(None)] = rest.pop()
    return None if rest else out


def match_bank(text: str) -> Phrase | None:
    query = norm_native(text)
    if not query:
        return None
    tokens = query.split()
    best: tuple[float, dict, str, list] | None = None
    for entry in PATTERNS + PHRASES:
        for lang in ("kk", "ru"):
            native = entry.get(lang)
            if not native:
                continue
            candidate = norm_native(" ".join(t for t, _ in native))
            if sorted(candidate.split()) == sorted(tokens):
                score = 1.0
                native = _reorder_to_student(native, tokens)
            else:
                fixed = _fix_tokens(tokens, candidate.split())
                if fixed is None:
                    continue
                score = 0.9
                native = _reorder_to_student(native, fixed)
            if best is None or score > best[0]:
                best = (score, entry, lang, native)
    if best is None or best[0] < BANK_MATCH_THRESHOLD:
        return None
    _, entry, lang, native = best
    return _bank_phrase(entry, lang, text.strip(), native)


def build_phrase(text: str) -> tuple[Phrase | None, str, list[str]]:
    """Фраза по словарю и правилам: (фраза, язык ученика, незнакомые слова)."""
    result, lang, unknown = parse(text)
    if result is None:
        return None, lang, unknown
    phrase = make_phrase(
        source="bank", native_text=text.strip(), native_lang=lang, end=result.end,
        en=result.en, traps=result.traps, native=result.native, joined=result.joined,
    )
    return phrase, lang, []


def find_phrase(text: str) -> tuple[Phrase | None, str, list[str]]:
    """Банк проверен учителем, поэтому он первый; фразу без ловушек собираем по правилам."""
    ready = match_bank(text)
    if ready and ready.distractors:
        return ready, ready.native_lang, []
    built, lang, unknown = build_phrase(text)
    return (built or ready), lang, unknown


# Подпись фразы: проверяем и начисляем очки только за фразы, которые выдал сам сервер.
_SIGN_KEY = (settings.session_secret or settings.database_url).encode()


def _signature(phrase: Phrase) -> str:
    return hmac.new(_SIGN_KEY, phrase.model_dump_json(exclude={"sig"}).encode(), hashlib.sha256).hexdigest()


def sign(phrase: Phrase) -> Phrase:
    return phrase.model_copy(update={"sig": _signature(phrase)})


def signed(phrase: Phrase) -> bool:
    return hmac.compare_digest(_signature(phrase).encode(), phrase.sig.encode())


# Слова, которые есть почти в любой фразе: по ним мысли не похожи друг на друга.
_COMMON = set("меня тебя мной тебе тобой него нее очень тоже хочу хочет хотим можно нужно надо буду будет было была когда потом потому "
              "чтобы если этот эта этого свой свою своего моего моей мною каждый сегодня завтра вчера люблю любит нравится "
              "менің маған мені сенің саған біздің бізге өзім өзімнің және үшін бірақ бүгін ертең кеше әрқашан болады болды керек "
              "жақсы көремін ұнайды келеді".split())


def similar(text: str, lang: str, level: str, count: int = 4) -> tuple[list[str], bool]:
    """Готовые мысли на языке ученика: с его словами, а если таких нет — просто примеры (второе значение False)."""
    words = {w[:5] for w in norm_native(text).split() if len(w) > 3 and w not in _COMMON}
    pool = []
    for entry in PHRASES:
        native = entry.get(lang)
        if not native or LEVEL_ORDER[entry["level"]] > LEVEL_ORDER.get(level, 2):
            continue
        line = " ".join(t for t, _ in native)
        shared = len(words & {w[:5] for w in norm_native(line).split()})
        pool.append((-shared, random.random(), capitalize_first(line) + entry["end"]))
    close = [row for row in pool if row[0]]
    return [line for _, _, line in sorted(close or pool)[:count]], bool(close)


def examples(level: str, count: int = 6, only_kk: bool = False) -> list[str]:
    limit = LEVEL_ORDER.get(level, 2)
    pool = []
    for entry in PHRASES:
        if LEVEL_ORDER[entry["level"]] > limit:
            continue
        if only_kk and not entry.get("kk"):
            continue
        lang = "kk" if entry.get("kk") and (only_kk or random.random() < 0.5) else "ru"
        native = entry[lang]
        pool.append(capitalize_first(" ".join(t for t, _ in native)) + entry["end"])
    random.shuffle(pool)
    return pool[:count]


# ---------- генерация через LLM ----------


class _LLMChunk(BaseModel):
    text: str = Field(min_length=1, max_length=60)
    role: Role


class _LLMDistractor(BaseModel):
    text: str = Field(min_length=1, max_length=60)
    category: ErrorCategory
    replaces: int = -1
    explanation: str = Field(min_length=1, max_length=300)


class _LLMConstruct(BaseModel):
    understood: bool
    native_lang: Literal["ru", "kk", "other"] = "other"
    end: Literal[".", "?", "!"] = "."
    chunks: list[_LLMChunk] = []
    native_chunks: list[_LLMChunk] = []
    distractors: list[_LLMDistractor] = []

    @model_validator(mode="after")
    def _check(self) -> "_LLMConstruct":
        if not self.understood:
            return self
        if not 2 <= len(self.chunks) <= 7:
            raise ValueError("chunks: нужно от 2 до 7 блоков")
        if not self.native_chunks:
            raise ValueError("native_chunks пуст")
        if not 1 <= len(self.distractors) <= 2:
            raise ValueError("distractors: нужно 1-2 ловушки")
        texts = {c.text.strip(" .?!").casefold() for c in self.chunks}
        for d in self.distractors:
            if d.text.strip(" .?!").casefold() in texts:
                raise ValueError("ловушка совпадает с правильным блоком")
            if not -1 <= d.replaces < len(self.chunks):
                raise ValueError("replaces вне диапазона")
        return self


CONSTRUCT_SYSTEM = """You are an English teacher for school students in Kazakhstan whose native language is Kazakh or Russian.
The student writes a thought in Kazakh or Russian. Do NOT just translate it: prepare a sentence-building exercise.

Rules:
1. Write ONE natural English sentence that expresses the thought at CEFR level {level}. Simple, common words, at most 10 words.
2. Split it into 3-6 chunks in the correct English order. A chunk is a meaningful group: keep articles and prepositions with their nouns ("a dog", "to the shop"), keep verb groups together ("am going", "have lived"). Put the linking verb am/is/are/was/were in its own chunk with role "be". In questions put do/does/did/can in their own chunk with role "aux" (am/is/are get role "be").
3. Chunks are lowercase except "I" and proper names. No punctuation inside chunks; put the final mark into "end".
4. Roles: who (subject), action (main verb group), be (linking verb), aux (question helper), what (object or complement), where (place or direction), when (time), how (manner, companion, frequency, anything else).
5. native_chunks: split the student's ORIGINAL text into chunks, keeping the student's words and order, and give each chunk the role of the matching English chunk.
6. distractors: 1-2 wrong chunks that copy a typical mistake of Kazakh or Russian speakers in THIS sentence (missing article, wrong tense, missing -s, literal translation, wrong preposition). Each has: category (one of: {categories}), replaces (index of the correct chunk it imitates, or -1 if it is an extra word), explanation (one short sentence in Russian for a 14-year-old: why it is wrong).
7. native_lang: "kk" for Kazakh, "ru" for Russian.
8. If the text is not a meaningful thought (random letters, one unrelated word), return understood=false and empty lists."""


def generate_phrase(native_text: str, level: str) -> Phrase | None:
    """Фраза от LLM. None — LLM не понял мысль (или мок-режим без такой фразы)."""
    result = generate_json(
        _LLMConstruct,
        system=CONSTRUCT_SYSTEM.format(level=level, categories=", ".join(ERROR_CATEGORIES)),
        prompt=f"Student level: {level}\nStudent text: {native_text}",
        mock=lambda: {"understood": False},
        temperature=0.4,
    )
    if not result.understood:
        return None
    return make_phrase(
        source="llm",
        native_text=native_text.strip(),
        native_lang=result.native_lang,
        end=result.end,
        en=[(c.text.strip(" .?!"), c.role) for c in result.chunks],
        traps=[
            (d.text.strip(" .?!"), d.category, d.replaces if d.replaces >= 0 else None, d.explanation)
            for d in result.distractors
        ],
        native=[(c.text, c.role) for c in result.native_chunks],
    )


# ---------- проверка сборки ----------


@dataclass
class Diagnosis:
    ok: bool
    sentence: str
    hint: Hint | None


def assembled_sentence(phrase: Phrase, ids: list[str]) -> str:
    texts = {c.id: c.text for c in phrase.chunks} | {d.id: d.text for d in phrase.distractors}
    return join_chunks([texts[i] for i in ids if i in texts], phrase.end)


def _hint(category: str | None, text: str, highlight: list[str] | None = None) -> Hint:
    return Hint(category=category, explanation_native=text, highlight=highlight or [])


def diagnose(phrase: Phrase, ids: list[str]) -> Diagnosis:
    """Найти одну главную ошибку в собранной фразе."""
    sentence = assembled_sentence(phrase, ids)
    chunk_by_id = {c.id: c for c in phrase.chunks}
    distractor_by_id = {d.id: d for d in phrase.distractors}

    # 1. Взяты ловушки — объясняем первую и подсвечиваем все сразу.
    traps = [distractor_by_id[i] for i in ids if i in distractor_by_id]
    if traps:
        d = traps[0]
        text = d.explanation_native
        if len(traps) > 1:
            text += (" Во фразе есть ещё одна ловушка, она тоже подсвечена красным." if len(traps) == 2
                     else " Во фразе есть ещё ловушки, они тоже подсвечены красным.")
        return Diagnosis(False, sentence, _hint(d.category, text, [t.id for t in traps]))

    # 2. Не хватает блоков. Пропущенная связка или помощник вопроса — типичная ошибка.
    used = [i for i in ids if i in chunk_by_id]
    missing = [c for c in phrase.chunks if c.id not in used]
    if missing:
        be = next((c for c in missing if c.role == "be"), None)
        if be:
            return Diagnosis(False, sentence, _hint(
                "missing_be",
                f"Не хватает «{be.text}». В английском нужна связка to be (am, is, are). "
                "В русском и казахском её нет, поэтому её легко пропустить.",
            ))
        aux = next((c for c in missing if c.role == "aux"), None)
        if aux:
            return Diagnosis(False, sentence, _hint(
                "question_form",
                f"Не хватает «{aux.text}». Английский вопрос начинается с помощника, одной интонации мало.",
            ))
        return Diagnosis(False, sentence, _hint(None, "Фраза ещё не готова: использованы не все нужные блоки."))

    # 3. Все блоки на месте — проверяем порядок.
    order = [c.id for c in phrase.chunks]
    variants = [order]
    if phrase.allow_time_front:
        variants.append([order[-1], *order[:-1]])
    if used in variants:
        return Diagnosis(True, sentence, None)

    reference = variants[1] if len(variants) > 1 and used[0] == variants[1][0] else order
    first = chunk_by_id[reference[0]]
    if phrase.end == "?" and used[0] != reference[0]:
        return Diagnosis(False, sentence, _hint(
            "question_form",
            f"Английский вопрос начинается с «{first.text}»: {phrase.target}",
        ))

    who = next((c for c in phrase.chunks if c.role == "who"), None)
    verb = next((c for c in phrase.chunks if c.role in ("action", "be")), None)
    if verb and who and reference.index(verb.id) == reference.index(who.id) + 1:
        if used[-1] == verb.id:
            return Diagnosis(False, sentence, _hint(
                "word_order",
                f"«{verb.text}» оказался в конце — так строится фраза в казахском. "
                f"В английском глагол идёт сразу после того, кто действует: {who.text} {verb.text}.",
                [verb.id],
            ))
        if used.index(verb.id) != used.index(who.id) + 1:
            return Diagnosis(False, sentence, _hint(
                "word_order",
                f"«{verb.text}» ставим сразу после «{who.text}». "
                "Порядок английской фразы: кто → действие → что / где → когда.",
                [verb.id],
            ))
    return Diagnosis(False, sentence, _hint(
        "word_order",
        "Порядок слов в английском строгий: кто → действие → что / где → когда. Попробуй переставить блоки.",
    ))


# ---------- проверка произнесённой фразы ----------

_CONTRACTIONS = {
    "i'm": "i am", "you're": "you are", "he's": "he is", "she's": "she is", "it's": "it is",
    "we're": "we are", "they're": "they are", "i'd": "i would", "i've": "i have",
    "i'll": "i will", "don't": "do not", "doesn't": "does not", "didn't": "did not",
    "can't": "can not", "cannot": "can not", "isn't": "is not", "aren't": "are not",
    "wasn't": "was not", "won't": "will not", "what's": "what is", "where's": "where is",
    "that's": "that is", "let's": "let us", "there's": "there is",
}
_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
         "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _number_words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    tens, ones = divmod(n, 10)
    return _TENS[tens] + (f" {_ONES[ones]}" if ones else "")


def speech_tokens(text: str) -> list[str]:
    text = text.casefold().replace("’", "'")
    out: list[str] = []
    for token in re.findall(r"[a-z0-9']+", text):
        token = _CONTRACTIONS.get(token, token)
        if token.isdigit() and int(token) < 100:
            token = _number_words(int(token))
        out.extend(token.split())
    return out


@dataclass
class SpeechScore:
    score: float
    heard: str
    missing: list[str]


def score_speech(target: str, candidates: list[str]) -> SpeechScore:
    """Нечёткое сравнение по словам, без учёта регистра и пунктуации. Берём лучший вариант распознавания."""
    target_tokens = speech_tokens(target)
    best = SpeechScore(0.0, candidates[0] if candidates else "", list(target_tokens))
    for heard in candidates:
        tokens = speech_tokens(heard)
        matcher = SequenceMatcher(None, target_tokens, tokens, autojunk=False)
        ratio = matcher.ratio()
        if ratio > best.score or (ratio == best.score and heard == best.heard):
            missing = [
                word
                for tag, i1, i2, _, _ in matcher.get_opcodes()
                if tag in ("delete", "replace")
                for word in target_tokens[i1:i2]
            ]
            best = SpeechScore(round(ratio, 3), heard, missing)
    return best
