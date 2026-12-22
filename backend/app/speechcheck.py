"""Чем сказанная фраза отличается от образца: артикли, to be, время, предлоги — а не только «похоже / не похоже»."""

import re
from difflib import SequenceMatcher

from .construct import speech_tokens
from .grammar import PAST, _s_form
from .phrasegen import PAST as PAST_EXTRA
from .schemas import ErrorItem

ARTICLES = {"a", "an", "the"}
BE = {"am", "is", "are", "was", "were"}
AUX = {"do", "does", "did", "will", "can"}
PREPOSITIONS = {"to", "in", "at", "on", "with", "from", "for", "by", "of"}
POSSESSIVE = {"my", "your", "his", "her", "our", "their"}


def _past(verb: str) -> str:
    known = PAST_EXTRA.get(verb) or PAST.get(verb)
    if known:
        return known
    if verb.endswith("e"):
        return verb + "d"
    return verb[:-1] + "ied" if re.search(r"[^aeiou]y$", verb) else verb + "ed"


def _verb_change(right: str, said: str) -> tuple[str, str] | None:
    if right in BE and said in BE:
        past = {"was", "were"}
        if (right in past) != (said in past):
            return "tense", f"Здесь другое время: нужно «{right}», а не «{said}»."
        return "other", f"Здесь нужна форма «{right}», а не «{said}»."
    if _past(said) == right:
        return "tense", f"Это уже произошло, поэтому «{said}» превращается в «{right}»."
    if _past(right) == said:
        return "tense", f"Здесь не прошедшее время: нужно «{right}», а не «{said}»."
    if _s_form(said) == right:
        return "third_person_s", f"Говорим про he, she или it, поэтому глагол с -s: «{right}»."
    if _s_form(right) == said:
        return "third_person_s", f"Здесь окончание -s не нужно: «{right}»."
    return None


def _missing(word: str, after: str) -> tuple[str, str] | None:
    if word in ARTICLES:
        return "articles", f"Пропущен артикль «{word}»: {word} {after}.".replace(" .", ".")
    if word in BE:
        return "missing_be", f"Пропущена связка «{word}». В русском и казахском её нет, а в английском без неё нельзя."
    if word in AUX:
        return "question_form", f"Пропущен помощник «{word}»."
    if word in PREPOSITIONS:
        return "prepositions", f"Пропущен предлог «{word}»: {word} {after}.".replace(" .", ".")
    if word in POSSESSIVE:
        return "articles", f"Скажи, чей это предмет: {word} {after}.".replace(" .", ".")
    return None


def grammar_slips(target: str, heard: str) -> list[ErrorItem]:
    """Ошибки в служебных словах и формах глагола. Другие слова не разбираем: их видно в списке пропущенных."""
    right, said = speech_tokens(target), speech_tokens(heard)
    # Порядок «Yesterday I went» тоже верный: пропуски считаем по словам, а не по месту.
    found: list[tuple[str, str]] = []
    if sorted(right) == sorted(said):
        return []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, right, said, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        lost, extra = right[i1:i2], said[j1:j2]
        for k, word in enumerate(lost):
            if said.count(word) >= right.count(word):
                continue
            after = right[i1 + k + 1] if i1 + k + 1 < len(right) else ""
            change = next((c for c in (_verb_change(word, e) for e in extra) if c), None)
            if change is None and word in ARTICLES and extra and extra[0] in ARTICLES:
                change = "articles", f"Здесь другой артикль: «{word}», а не «{extra[0]}»."
            if change is None and word in PREPOSITIONS and extra and extra[0] in PREPOSITIONS:
                change = "prepositions", f"Здесь другой предлог: «{word}», а не «{extra[0]}»."
            change = change or _missing(word, after)
            if change and change not in found:
                found.append(change)
        if not lost and tag == "insert" and extra[0] in ARTICLES | PREPOSITIONS and said.count(extra[0]) > right.count(extra[0]):
            found.append(("articles" if extra[0] in ARTICLES else "prepositions", f"Лишнее слово «{extra[0]}»."))
    return [ErrorItem(category=c, student_text=heard, corrected=target, explanation_native=why) for c, why in found[:2]]
