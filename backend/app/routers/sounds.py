"""Compare unconstrained acoustic phone recognition with the reference dictionary.

Ударение: для слов из двух и более слогов эталонный ударный слог берётся из словаря CMU
(content/stress.txt.gz). В записи ударный гласный ищется по громкости и длительности:
ударный слог в английском обычно громче и длиннее остальных. Оценка приблизительная.
"""
import gzip
import os
import re
from array import array
from difflib import SequenceMatcher
from functools import lru_cache
from math import sqrt
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from .auth import current_student

router = APIRouter(prefix="/api/sounds")
_lock = Lock()
_engine = None
PHONE_GROUPS = ("AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW", "P B", "T D", "K G",
                "F V", "S Z", "TH DH", "SH ZH", "CH JH", "M N NG", "R L", "W Y")
GROUP = {p:i for i,g in enumerate(PHONE_GROUPS) for p in g.split()}
VOWEL = 0
SAMPLES_PER_FRAME = 160  # 16 кГц, кадр распознавателя 10 мс
STRESS_MARGIN = 0.8  # ошибкой считаем, только если другой слог заметно сильнее
STRESS_FILE = Path(__file__).resolve().parent.parent / "content" / "stress.txt.gz"


@lru_cache(maxsize=1)
def stress_table() -> dict[str, int]:
    """Слово -> номер ударного слога (с нуля). Только слова из двух и более слогов."""
    table = {}
    with gzip.open(STRESS_FILE, "rt", encoding="utf8") as f:
        for line in f:
            word, _, index = line.partition(" ")
            table[word] = int(index)
    return table


_DIGRAPHS = ("ch", "sh", "th", "ph", "wh", "ck", "ng", "gh", "qu")


def _consonant_units(text: str) -> list[str]:
    units, i = [], 0
    while i < len(text):
        pair = text[i:i + 2]
        units.append(pair if pair in _DIGRAPHS else text[i])
        i += len(units[-1])
    return units


def spell_syllables(word: str, count: int) -> list[str] | None:
    """Разбить написание на слоги для подсказки (com-PU-ter). None, если число групп гласных не совпало."""
    groups = [m.span() for m in re.finditer(r"[aeiou]+|(?<=[^aeiou])y(?![aeiou])|(?<=[^aeiou])y$", word)]
    if word.endswith("le") and len(word) > 3 and word[-3] not in "aeiou":
        groups = groups[:-1] + [(len(word) - 2, len(word))]  # table, apple: le — отдельный слог
    elif len(groups) == count + 1 and word.endswith("e") and groups[-1] == (len(word) - 1, len(word)):
        groups = groups[:-1]  # немая e: like, cake
    if len(groups) != count or count < 2:
        return None
    cuts = []
    for (_, end), (start, _) in zip(groups, groups[1:]):
        units = _consonant_units(word[end:start])
        if start == len(word) - 2 and word.endswith("le"):
            units = units[:-1] if units else units  # согласная перед le уходит в последний слог
            cuts.append(start - 1 if word[start - 1] not in "aeiou" else start)
            continue
        # Одна согласная уходит в следующий слог, из нескольких — первая остаётся.
        keep = 0 if len(units) <= 1 else len(units[0])
        cuts.append(end + keep)
    parts, last = [], 0
    for cut in cuts:
        parts.append(word[last:cut])
        last = cut
    parts.append(word[last:])
    return parts if all(parts) else None


def engine():
    global _engine
    if _engine is None:
        from pocketsphinx import Decoder, get_model_path
        base = Path(get_model_path()) / "en-us"
        if os.name == "nt" and base.drive == Path.cwd().drive:
            base = Path(os.path.relpath(base))
        _engine = Decoder(hmm=str(base/"en-us"), dict=str(base/"cmudict-en-us.dict"),
                          allphone=str(base/"en-us-phone.lm.bin"), lm=None, allphone_ci=False, lw=2.0,
                          beam=1e-8, pbeam=1e-8, loglevel="ERROR")
    return _engine


def _pitch(samples: array, start: int, end: int) -> float:
    """Частота основного тона в середине гласного (автокорреляция, 80–400 Гц). 0 — не определилась."""
    middle = (start + end + 1) * SAMPLES_PER_FRAME // 2
    x = samples[max(0, middle - 480):middle + 480]
    if len(x) < 400:
        return 0.0
    mean = sum(x) / len(x)
    x = [v - mean for v in x]
    energy = sum(v * v for v in x) or 1
    best, best_lag = 0.0, 0
    for lag in range(40, 200):
        c = sum(x[i] * x[i + lag] for i in range(0, len(x) - lag, 2)) / energy
        if c > best:
            best, best_lag = c, lag
    return 16000 / best_lag if best > 0.3 else 0.0


def _features(samples: array, start: int, end: int) -> tuple[float, int, float]:
    chunk = samples[start * SAMPLES_PER_FRAME:(end + 1) * SAMPLES_PER_FRAME]
    rms = sqrt(sum(x * x for x in chunk) / len(chunk)) if chunk else 0.0
    return rms, end - start + 1, _pitch(samples, start, end)


def _stress(word: str, phones: list[str], offset: int, matched_at: dict[int, int], segs, samples: array) -> dict | None:
    vowels = [offset + i for i, p in enumerate(phones) if GROUP.get(p) == VOWEL]
    expected = stress_table().get(word)
    if expected is None or len(vowels) < 2 or expected >= len(vowels):
        return None
    result = dict(expected=expected, syllables=len(vowels), heard=None, ok=None,
                  parts=spell_syllables(word, len(vowels)))
    heard_idx = {k: matched_at.get(v) for k, v in enumerate(vowels) if matched_at.get(v) is not None}
    if expected not in heard_idx or len(heard_idx) < 2:
        return result  # ударный гласный не распознан: не оцениваем
    feats = {k: _features(samples, segs[h][1], segs[h][2]) for k, h in heard_idx.items()}
    pitches = sorted(f[2] for f in feats.values() if f[2])
    fallback = pitches[len(pitches) // 2] if pitches else 1.0
    # Ударный слог громче, длиннее и выше по тону. Проверено на синтезированной речи, оценка приблизительная.
    scores = {k: rms * sqrt(dur) * (pitch or fallback) for k, (rms, dur, pitch) in feats.items()}
    heard = max(scores, key=scores.get)
    if heard != expected and scores[expected] >= STRESS_MARGIN * scores[heard]:
        result.update(heard=heard, ok=None)  # слоги почти равны: не ругаем, но и не хвалим
    else:
        result.update(heard=heard, ok=heard == expected)
    return result


def compare(target, pcm):
    samples = array("h", pcm)
    if len(pcm) < 6000 or len(pcm)%2 or max(map(abs, samples)) < 250:
        raise HTTPException(422, "quiet")
    with _lock:
        d = engine()
        d.start_utt()
        try:
            d.process_raw(pcm, False, True)
        finally:
            d.end_utt()
        segs = [(s.word, s.start_frame, s.end_frame) for s in (d.seg() or []) if s.word in GROUP or s.word == "HH"]
        heard = [w for w, _, _ in segs]
        words = re.findall("[a-z']+",target.lower().replace("’","'"))
        refs = [(word, (d.lookup_word(word) or "").split()) for word in words]
    if not heard or not words:
        raise HTTPException(422, "quiet")
    expected = [p for _,phones in refs for p in phones]
    # Match phone families first, then distinguish exact and approximate matches.
    def families(seq):
        return [GROUP.get(p,p) for p in seq]
    matched = {}
    matched_at = {}
    for i,j,n in SequenceMatcher(None, families(expected), families(heard), autojunk=False).get_matching_blocks():
        matched.update({i+k:heard[j+k] for k in range(n)})
        matched_at.update({i+k:j+k for k in range(n)})
    offset = 0
    results = []
    for word, phones in refs:
        matches = [matched.get(offset+i) for i in range(len(phones))]
        exact = sum(p==q for p,q in zip(phones,matches))
        results.append(dict(word=word, phones=phones, matches=matches, exact=exact,
                            stress=_stress(word, phones, offset, matched_at, segs, samples)))
        offset += len(phones)
    return {"words":results}


@router.post("")
async def sounds(request: Request, target: str, user=Depends(current_student)):
    if not 1 <= len(target) <= 300:
        raise HTTPException(422)
    buf = bytearray()
    async for chunk in request.stream():
        buf.extend(chunk)
        if len(buf) > 16000*2*10:
            raise HTTPException(413)
    return await run_in_threadpool(compare, target, bytes(buf))
