"""Разбор коротких детских фраз без LLM: слова и формы из словаря → английские блоки с ловушками.

Главное правило: каждое слово ученика должно быть понято. Если хоть одно слово лишнее или связь
непонятна, возвращаем None, а не «примерный» перевод.
"""

import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from functools import lru_cache

from .content import lexicon as lx

FOLD = str.maketrans("әғқңөұүһіё", "агкноууhие")
SUBJ = ["I", "you", "he", "we", "you", "they"]
POSS = ["my", "your", "his", "our", "your", "their"]
BE = ["am", "are", "is", "are", "are", "are"]
BE_PAST = ["was", "were", "was", "were", "were", "were"]
PAST = {"go": "went", "come": "came", "read": "read", "write": "wrote", "eat": "ate", "drink": "drank", "do": "did",
        "buy": "bought", "see": "saw", "know": "knew", "understand": "understood", "sleep": "slept", "swim": "swam",
        "run": "ran", "sing": "sang", "draw": "drew", "speak": "spoke", "get": "got", "have": "had", "meet": "met",
        "lose": "lost", "find": "found", "forget": "forgot", "win": "won", "ride": "rode", "learn": "learned", "give": "gave",
        "show": "showed", "send": "sent", "tell": "told", "bring": "brought", "take": "took", "sit": "sat", "wear": "wore",
        "break": "broke", "drive": "drove", "think": "thought", "oversleep": "overslept", "fall": "fell", "grow": "grew", "put": "put", "fight": "fought", "let": "let", "leave": "left", "make": "made", "fly": "flew", "stay": "stayed", "ski": "skied", "play": "played", "drop": "dropped", "stop": "stopped", "plan": "planned",
        "pass": "passed"}
# Третья форма: I have already eaten.
DONE = {"go": "gone", "come": "come", "read": "read", "write": "written", "eat": "eaten", "drink": "drunk", "do": "done", "see": "seen",
        "know": "known", "swim": "swum", "run": "run", "sing": "sung", "draw": "drawn", "speak": "spoken", "get": "got",
        "forget": "forgotten", "ride": "ridden", "give": "given", "show": "shown", "take": "taken", "wear": "worn", "break": "broken",
        "fly": "flown", "be": "been"}
NUM_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
RU_NUM = {"один": 1, "одна": 1, "одно": 1, "одну": 1, "два": 2, "две": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6,
          "семь": 7, "восемь": 8, "девять": 9, "десять": 10, "одиннадцать": 11, "двенадцать": 12, "тринадцать": 13,
          "четырнадцать": 14, "пятнадцать": 15, "шестнадцать": 16, "семнадцать": 17, "восемнадцать": 18, "девятнадцать": 19,
          "двадцать": 20, "двадцать пять": 25, "тридцать": 30}
KK_NUM = {"бір": 1, "екі": 2, "үш": 3, "төрт": 4, "бес": 5, "алты": 6, "жеті": 7, "сегіз": 8, "тоғыз": 9, "он": 10,
          "жиырма": 20, "жиырма бес": 25, "отыз": 30, "он бір": 11, "он екі": 12, "он үш": 13, "он төрт": 14, "он бес": 15, "он алты": 16, "он жеті": 17}


def fold(text: str) -> str:
    return text.casefold().translate(FOLD)


def normalize(text: str) -> str:
    text = re.sub(r"(\d+)\s*-?\s*(те|де|та|да)\b", r"\1 \2", text.casefold().replace("ё", "е"))
    return " ".join(re.sub(r"[^\w\s]", " ", text).replace("_", " ").split())


# ---------- казахские формы ----------

_FRONT, _BACK = "еәөүіэ", "аоұыуяёю"
_VOICELESS = "пкқтсшщчцхфһ"


def _harmony(word: str) -> list[bool]:
    """[True] — мягкие окончания, [False] — твёрдые. В заимствованиях бывает по-разному: пробуем оба."""
    vowels = [c for c in word if c in _FRONT + _BACK + "и"]
    if not vowels:
        return [True, False]
    if vowels[-1] in "и" or (vowels[-1] == "у"):
        return [False, True]
    return [vowels[-1] in _FRONT]


def _is_vowel(ch: str) -> bool:
    return ch in _FRONT + _BACK + "и"


def _join(stem: str, options: tuple[str, str]) -> list[str]:
    """Оба ряда: в заимствованных словах дети пишут и «паркке», и «паркқа»."""
    return [stem + options[0], stem + options[1]]


def kk_plural(stem: str) -> list[str]:
    last = stem[-1]
    if last in _VOICELESS + "бвгд":
        return _join(stem, ("тер", "тар"))
    if last in "лмнңзж":
        return _join(stem, ("дер", "дар"))
    return _join(stem, ("лер", "лар"))


def kk_case(stem: str, case: str, possessed3: bool = False) -> list[str]:
    last = stem[-1]
    voiceless = last in _VOICELESS + "бвгд"
    if case == "acc":
        if possessed3:
            return _join(stem, ("н", "н"))
        if _is_vowel(last):
            return _join(stem, ("ні", "ны"))
        return _join(stem, ("ті", "ты") if voiceless else ("ді", "ды"))
    if case == "dat":
        if possessed3:
            return _join(stem, ("не", "на"))
        return _join(stem, ("ке", "қа") if voiceless else ("ге", "ға"))
    if case == "loc":
        if possessed3:
            return _join(stem, ("нде", "нда"))
        return _join(stem, ("те", "та") if voiceless else ("де", "да"))
    if case == "abl":
        if possessed3 or last in "мнң":
            return _join(stem, ("нен", "нан"))
        return _join(stem, ("тен", "тан") if voiceless else ("ден", "дан"))
    if case == "gen":
        if _is_vowel(last) or last in "мнң":
            return _join(stem, ("нің", "ның"))
        return _join(stem, ("тің", "тың") if voiceless else ("дің", "дың"))
    if case == "ins":
        return [stem + ("пен" if voiceless else "бен" if last in "зж" else "мен")]
    raise KeyError(case)


def _voiced(stem: str) -> str:
    return stem[:-1] + {"п": "б", "к": "г", "қ": "ғ"}.get(stem[-1], stem[-1])


def kk_possessed(stem: str, person: int) -> list[str]:
    vowel = _is_vowel(stem[-1]) and stem[-1] != "у"
    if person == 2:
        return _join(stem, ("сі", "сы")) if vowel else _join(_voiced(stem), ("і", "ы"))
    ends = {0: ("м", "ім", "ым"), 1: ("ң", "ің", "ың"), 3: ("міз", "іміз", "ымыз"), 4: ("ңіз", "іңіз", "ыңыз")}[person]
    if vowel:
        if person in (0, 1):
            return [stem + ends[0]]
        return _join(stem, (ends[0], ends[0].replace("і", "ы")))
    return _join(_voiced(stem), (ends[1], ends[2]))


_PRES_END = {True: ["мін", "сің", "ді", "міз", "сіз", "ді"], False: ["мын", "сың", "ды", "мыз", "сыз", "ды"]}
_SHORT_END = {True: ["мін", "сің", "", "міз", "сіз", ""], False: ["мын", "сың", "", "мыз", "сыз", ""]}


def _kk_converb(stem: str, front: bool) -> str:
    if stem.endswith("ы") or stem.endswith("і"):
        return stem[:-1] + "и"
    if _is_vowel(stem[-1]):
        return stem + "й"
    if stem.endswith("й"):
        return stem[:-1] + ("йе" if front else "я")
    return stem + ("е" if front else "а")


def kk_verb(stem: str):
    """Формы казахского глагола: (текст, время, лицо, отрицание, модальность)."""
    head, _, core = stem.rpartition(" ")
    head = head + " " if head else ""
    last = core[-1]
    voiceless = last in _VOICELESS
    for front in _harmony(core):
        i, a = ("і", "е") if front else ("ы", "а")
        conv = _kk_converb(core, front)
        neg = core + ("п" if voiceless else "б" if last in "зжмнң" else "м") + a
        past, negpast = core + ("т" if voiceless else "д") + i, neg + "д" + i
        pconv = core + ("п" if _is_vowel(last) else i + "п")
        if last == "п":
            pconv = core[:-1] + "у" + i + "п"
        for p in range(6):
            yield head + conv + _PRES_END[front][p], "pres", p, False, None
            yield head + neg + "й" + _PRES_END[front][p], "pres", p, True, None
            tail = ["м", "ң", "", "к" if front else "қ", "ң" + i + "з", ""][p]
            yield head + past + tail, "past", p, False, None
            yield head + negpast + tail, "past", p, True, None
            for aux, af in (("отыр", False), ("тұр", False), ("жүр", True), ("жатыр", False)):
                yield head + pconv + " " + aux + _SHORT_END[af][p], "prog", p, False, None
            yield head + conv + " жатыр" + _SHORT_END[False][p], "prog", p, False, None
            yield head + conv + " ала" + _PRES_END[False][p], "pres", p, False, "can"
            yield head + conv + " алмай" + _PRES_END[False][p], "pres", p, True, "can"
            want = core + (("к" if front else "қ") if voiceless else ("г" if front else "ғ")) + i
            poss = ["м", "ң", "с" + i, "м" + i + "з", "ң" + i + "з", "с" + i][p]
            yield head + want + poss + " келеді", "pres", p, False, "want"
            yield head + want + poss + " келмейді", "pres", p, True, "want"
        yield head + core + ("й" if _is_vowel(last) else a + "й") + ("ік" if front else "ық"), "lets", 3, False, None
        gan = ("к" if front else "қ") if voiceless else ("г" if front else "ғ")
        # «ойнағанды жақсы көремін», «ойнауды жақсы көремін», «ойнауым керек»
        yield head + core + gan + a + "нд" + i, "inf", None, False, None
        u = (core[:-1] if last in "ыі" else core) + "у"
        yield head + u + "д" + i, "inf", None, False, None
        yield head + u + "ге", "inf", None, False, None
        yield head + u + "ға", "inf", None, False, None
        yield head + u + ("ге" if front else "ға") + " бола", "pres", 0, False, "may"
        for p, tail in enumerate(["м", "ң"]):
            yield head + u + i + tail + " керек", "pres", p, False, "have to"


# ---------- словарь форм ----------


@dataclass(frozen=True)
class Item:
    kind: str
    en: str = ""
    case: frozenset = frozenset()
    num: str = "sg"
    det: str = ""
    owner: int | None = None  # чей предмет: «менің итім»
    person: tuple = ()
    tense: str = ""
    neg: bool = False
    modal: str | None = None
    flags: frozenset = frozenset()
    alt: str = ""
    pl: str = ""


@dataclass
class Lexicon:
    forms: dict = field(default_factory=lambda: defaultdict(list))
    words: set = field(default_factory=set)
    longest: int = 1

    def add(self, text: str, item: Item) -> None:
        key = tuple(fold(text.replace("_", " ")).split())
        if not key:
            return
        known = self.forms[key]
        if not known or item not in known:
            known.append(item)
        self.words.update(key)
        self.longest = max(self.longest, len(key))


def _lines(block: str):
    for line in block.strip().splitlines():
        yield [part.strip() for part in line.split("|")]


def _split(text: str) -> list[str]:
    return [t.strip() for t in text.split(",") if t.strip()]


_PLURALS = {"child": "children", "wolf": "wolves", "sheep": "sheep", "businessman": "businessmen", "potatoes": "potatoes", "story": "stories", "series": "series", "baby": "babies"}


def plural(noun: str) -> str:
    if noun in _PLURALS:
        return _PLURALS[noun]
    if re.search(r"(s|sh|ch|x)$", noun):
        return noun + "es"
    if re.search(r"[^aeiou]y$", noun):
        return noun[:-1] + "ies"
    return noun + "s"


RU_CASES = ["nom", "acc", "gen", "dat", "ins"]


def _ru_adjective(base: str) -> list[str]:
    stem, end = base[:-2], base[-2:]
    soft = end == "ий" and stem[-1] not in "кгхшжчщ"
    y = "и" if stem[-1] in "кгхшжчщ" or soft else "ы"
    e = "е" if stem[-1] in "шжчщ" and end != "ой" or soft else "о"
    return [base, stem + ("яя" if soft else "ая"), stem + ("юю" if soft else "ую"), stem + e + "е", stem + y + "е",
            stem + e + "го", stem + e + "му", stem + e + "й", stem + y + "х", stem + y + "м", stem + y + "ми"]


def _variant(item: Item, **changes) -> Item:
    """То же, что dataclasses.replace, но в несколько раз быстрее: при загрузке словаря таких копий десятки тысяч."""
    copy = object.__new__(Item)
    copy.__dict__.update(item.__dict__, **changes)
    return copy


def _add_nouns(ru: Lexicon, kk: Lexicon) -> None:
    for en, kind, sg, pl, stems in _lines(lx.NOUNS):
        count = kind in ("a", "kin")
        en_pl = plural(en) if count and en not in ("parents", "friends") else en
        groups = [(sg, "sg", en), (pl, "pl", en_pl)]
        for group, num, text in groups:
            by_word = defaultdict(set)
            for case, word in zip(RU_CASES, group.split()):
                by_word[word].add(case)
            if num == "pl" and kind == "own":
                text = en
            only_pl = en in ("parents", "friends") or kind == "pl" or (en == "shoes")
            number = "pl" if num == "pl" and (count or only_pl) else ("pl" if only_pl else "sg")
            for word, cases in by_word.items():
                ru.add(word, Item("noun", text, frozenset(cases), number, kind, flags=frozenset(
                    {"person"} if kind == "kin" or en in _PEOPLE else set()), alt=en, pl=en_pl))
        for stem in _split(stems.replace("_", " ")):
            flags = frozenset({"person"} if kind == "kin" or en in _PEOPLE else set())
            only_pl = kind == "pl" or en in ("parents", "friends")
            bases = [(stem, "pl" if only_pl else "sg", en)]
            if not only_pl and count:
                bases += [(s, "pl", en_pl) for s in kk_plural(stem)]
            for base, num, text in bases:
                item = Item("noun", text, frozenset({"nom", "acc", "bare"}), num, kind, flags=flags, alt=en, pl=en_pl)
                kk.add(base, item)
                for case in ("acc", "dat", "ins", "abl"):
                    for form in kk_case(base, case, base.endswith(("сы", "тілі"))):
                        kk.add(form, _variant(item, case=frozenset({case})))
                for owner in (0, 1, 2, 3, 4):
                    for form in kk_possessed(base, owner):
                        kk.add(form, _variant(item, owner=owner, case=frozenset({"nom"})))
                        for case in ("acc", "dat", "ins", "gen", "abl"):
                            own_dative = case == "dat" and owner in (0, 1)
                            for oblique in _join(form, ("е", "а")) if own_dative else kk_case(form, case, owner == 2):
                                kk.add(oblique, _variant(item, owner=owner, case=frozenset({case})))


_PEOPLE = {"student", "doctor", "engineer", "driver", "programmer", "singer", "cook", "nurse", "football player",
           "pilot", "artist", "police officer", "seller", "boy", "girl", "accountant", "builder", "lawyer",
           "businessman", "hairdresser", "farmer", "soldier", "blogger", "child"}


_KIN = ("mother|father|brother|sister|grandmother|grandfather|friend|teacher|uncle|aunt|cousin|coach|parents|boy|girl|student|classmate").split("|")
_BECOME = {"врачом": "doctor", "доктором": "doctor", "учителем": "teacher", "учительницей": "teacher", "инженером": "engineer",
           "программистом": "programmer", "певцом": "singer", "певицей": "singer", "поваром": "cook", "летчиком": "pilot",
           "футболистом": "football player", "художником": "artist", "художницей": "artist", "полицейским": "police officer",
           "водителем": "driver", "медсестрой": "nurse", "продавцом": "seller", "бухгалтером": "accountant", "строителем": "builder",
           "юристом": "lawyer", "бизнесменом": "businessman", "парикмахером": "hairdresser", "фермером": "farmer", "военным": "soldier",
           "блогером": "blogger", "актером": "actor", "актрисой": "actress", "спортсменом": "athlete", "стоматологом": "dentist",
           "ветеринаром": "vet", "космонавтом": "astronaut", "дизайнером": "designer"}


def own_place(en: str, owner: str) -> str | None:
    """at the library + our → at our library."""
    found = re.fullmatch(r"(to|at|in|by|on|under) (?:(?:the|a|an) )?([a-z][a-z ]*)", en)
    if en in ("home", "at home"):
        return ("to " if en == "home" else "at ") + owner + " house"
    if found and found[2] == "classroom":
        return f"{found[1]} {owner} class"
    if not found or found[2].startswith(("my ", "your ", "big ", "small ")) or found[2] in ("work", "hospital", "training"):
        return None
    return f"{'at' if found[2] == 'school' and found[1] != 'to' else found[1]} {owner} {found[2]}"


def _add_own_place(ru: Lexicon, to: str, at: str, ru_to: list[str], ru_at: list[str]) -> None:
    """«в моей школе», «в наш парк»."""
    for texts, en, kind, forms in (
        (ru_to, to, "to", (("мою", "мой", "мое"), ("твою", "твой", "твое"), ("нашу", "наш", "наше"), ("вашу", "ваш", "ваше"))),
        (ru_at, at, "at", (("моей", "моем"), ("твоей", "твоем"), ("нашей", "нашем"), ("вашей", "вашем"))),
    ):
        for text in texts:
            words = text.split()
            if len(words) != 2 or words[0] not in ("в", "на"):
                continue
            for owner, options in zip(("my", "your", "our", "your"), forms):
                if mine := own_place(en, owner):
                    for form in options:
                        ru.add(f"{words[0]} {form} {words[1]}", Item(kind, mine))


def _add_names(ru: Lexicon, kk: Lexicon) -> None:
    for name in lx.NAMES.split():
        en, low = latin_name(name), name.casefold()
        if low.endswith(("а", "я")):
            soft = low.endswith("я")
            stem = low[:-1]
            i = "и" if soft or stem[-1] in "кгхжшщч" else "ы"
            dative = stem + ("и" if low.endswith("ия") else "е")
            forms = [low, stem + ("ю" if soft else "у"), stem + i, dative, stem + ("ей" if soft else "ой")]
        elif low[-1] in "еиу" or name in ("Айгерим", "Аружан", "Айым", "Томирис", "Меруерт", "Аяулым", "Асель", "Анель"):
            forms = [low]
        else:
            soft = low.endswith(("ь", "й"))
            stem = low[:-1] if soft else low
            forms = [low, stem + ("я" if soft else "а"), stem + ("я" if soft else "а"), stem + ("ю" if soft else "у"),
                     stem + ("ем" if soft else "ом")]
        by_word = defaultdict(set)
        for i, case in enumerate(RU_CASES):
            by_word[forms[i] if len(forms) > 1 else low].add(case)
        item = Item("noun", en, num="sg", det="name", flags=frozenset({"person"}), alt=en, pl=en)
        for word, cases in by_word.items():
            ru.add(word, replace(item, case=frozenset(cases)))
        kk.add(low, replace(item, case=frozenset({"nom"})))
        for case in ("acc", "dat", "ins", "gen", "abl"):
            for form in kk_case(low, case):
                kk.add(form, replace(item, case=frozenset({case})))


def _add_models(ru: Lexicon, kk: Lexicon) -> None:
    """Слова для целых моделей: сравнение, «сегодня понедельник», «сколько стоит», «можно», «давай»."""
    for _, en, r in _lines(lx.COMPARATIVES):
        for text in _split(r):
            ru.add(text, Item("cmp", en))
    ru.add("чем", Item("than"))
    for en, kind, r, k in _lines(lx.DAYS):
        for lex, texts in ((ru, r), (kk, k)):
            for text in _split(texts):
                lex.add(text, Item("day", en, det=kind))
    ru.add("день рождения", Item("day", "birthday", det="birthday"))
    for text, owner in (("туған күнім", 0), ("туған күнің", 1), ("туған күні", 2)):
        kk.add(text, Item("day", "birthday", det="birthday", owner=owner))
    for block, kind in ((lx.WITHS, "extra"), (lx.BY_SUBJECT, "subj"), (lx.IT_IS, "itis")):
        for en, r, k in _lines(block):
            for lex, texts in ((ru, r), (kk, k)):
                for text in _split(texts):
                    lex.add(text, Item(kind, en))
    for text in ("сколько стоит", "сколько стоят"):
        ru.add(text, Item("price"))
    for text in ("қанша тұрады", "неше теңге", "қанша теңге"):
        kk.add(text, Item("price"))
    for text in ("можно", "можно мне", "а можно", "можно я", "мне можно"):
        ru.add(text, Item("modal", "can", person=(0,), flags=frozenset({"ask"})))
    for text in ("можно нам",):
        ru.add(text, Item("modal", "can", person=(3,), flags=frozenset({"ask"})))
    for text in ("давай", "давайте"):
        ru.add(text, Item("lets"))
    for text in ("дай мне", "дайте мне", "дай", "дайте"):
        ru.add(text, Item("giveme"))
    for text in ("берші", "маған берші", "беріңізші", "маған беріңізші"):
        kk.add(text, Item("giveme"))
    for text in ("пожалуйста", "пожалуйста мне"):
        ru.add(text, Item("please"))
    kk.add("өтінемін", Item("please"))
    for text in ("погода", "на улице погода"):
        ru.add(text, Item("sky", "the weather"))
    kk.add("ауа райы", Item("sky", "the weather"))
    # «на столе лежит книга»: по-английски there is
    for text in ("лежит", "лежат", "стоит", "стоят", "висит", "висят", "находится", "находятся", "живет", "живут"):
        ru.add(text, Item("ex"))
    for text in ("где находится", "где находятся", "где лежит", "где лежат", "где стоит"):
        ru.add(text, Item("wh", "where"))
    kk.add("қай жерде", Item("wh", "where"))
    for text in ("какой", "какая", "какое", "какие"):
        ru.add(text, Item("wh", "what"))
    ru.add("кем", Item("wh", "what", flags=frozenset({"be"})))
    kk.add("кім", Item("wh", "what", flags=frozenset({"be"})))
    kk.add("қандай", Item("wh", "what"))
    ru.add("с кем", Item("wh", "who with"))
    kk.add("кіммен", Item("wh", "who with"))
    ru.add("сколько", Item("howmany"))
    kk.add("қанша", Item("howmany"))
    kk.add("неше", Item("howmany"))
    for text in ("самый лучший", "самая лучшая", "самое лучшее", "самые лучшие", "лучше всех"):
        ru.add(text, Item("state", "the best"))
    kk.add("ең жақсы", Item("state", "the best"))
    ru.add("это", Item("object", "it"))
    kk.add("мұны", Item("object", "it"))
    for who, text in enumerate(("отырмын", "отырсың", "отыр", "отырмыз", "отырсыз")):
        kk.add(text, Item("stay", person=(2, 5) if who == 2 else (who,)))
    for text in ("во сколько", "в какое время"):
        ru.add(text, Item("wh", "what time"))
    for text in ("сағат нешеде", "нешеде"):
        kk.add(text, Item("wh", "what time"))
    for en, r, k in _lines(lx.ORDERS):
        for lex, texts in ((ru, r), (kk, k)):
            for text in _split(texts):
                lex.add(text, Item("order", en))
    ordinals = ("первом", "втором", "третьем", "четвертом", "пятом", "шестом", "седьмом", "восьмом", "девятом", "десятом", "одиннадцатом")
    kk_ordinals = ("бірінші", "екінші", "үшінші", "төртінші", "бесінші", "алтыншы", "жетінші", "сегізінші", "тоғызыншы", "оныншы", "он бірінші")
    for n, (r, k) in enumerate(zip(ordinals, kk_ordinals), 1):
        for text in (f"в {r} классе", f"в {n} классе"):
            ru.add(text, Item("at", f"in grade {n}"))
        for text in (f"{k} сыныпта", f"{n} сыныпта"):
            kk.add(text, Item("at", f"in grade {n}"))
    # «урок начинается», «закончится»
    for en, words in (("start", "начинается начинаются"), ("finish", "заканчивается заканчиваются кончается")):
        for word in words.split():
            ru.add(word, Item("verb", en, person=(5,) if word.endswith("ются") or word.endswith("аются") else (2,), tense="pres", flags=frozenset({"thing", "at"})))
    for en, words in (("start", "начнется начнутся"), ("finish", "закончится закончатся")):
        for word in words.split():
            ru.add(word, Item("verb", en, person=(2, 5), tense="fut", flags=frozenset({"thing", "at"})))
    for p, end in enumerate(("емеспін", "емессің", "емес", "емеспіз", "емессіз")):
        kk.add("болған " + end, Item("was", person=(2, 5) if p == 2 else (p,), neg=True))
    for text in ("этот", "эта", "эти", "эту", "этого", "этой", "этих"):
        ru.add(text, Item("poss", "this"))
    for text in ("много", "очень много"):
        ru.add(text, Item("num", "a lot of"))
    kk.add("көп", Item("num", "a lot of"))
    ru.add("несколько", Item("num", "a few"))
    ru.add("мало", Item("num", "not many"))
    kk.add("бұл", Item("poss", "this"))
    kk.add("мына", Item("poss", "this"))


def _add_places(ru: Lexicon, kk: Lexicon) -> None:
    for to, at, ru_to, ru_at, stems in _lines(lx.PLACES):
        for text in _split(ru_to):
            ru.add(text, Item("to", to))
        for text in _split(ru_at):
            ru.add(text, Item("at", at))
        _add_own_place(ru, to, at, _split(ru_to), _split(ru_at))
        for stem in _split(stems.replace("_", " ")):
            own = stem.endswith(("залы", "бағы", "күн", "үсті", "асты", "мектебі"))
            for form in kk_case(stem, "dat", own):
                kk.add(form, Item("to", to))
            if not own and stem[-1] != "ы":  # «мектебімізде», «қаламызда»
                for p in (0, 1, 3, 4):
                    for owned in kk_possessed(stem, p):
                        for case, kind, en in (("dat", "to", to), ("loc", "at", at)):
                            if mine := own_place(en, POSS[p]):
                                for form in kk_case(owned, case) + ([owned + "е", owned + "а"] if case == "dat" else []):
                                    kk.add(form, Item(kind, mine, owner=p))
            for form in kk_case(stem, "loc", own):
                kk.add(form, Item("at", at))
                for p in (0, 1, 3, 4):
                    kk.add(form + _SHORT_END[form.endswith("е")][p], Item("at", at, person=(p,)))
        away = re.sub(r"^to ", "from ", to)
        for stem in _split(stems.replace("_", " ")):
            for form in kk_case(stem, "abl", stem.endswith(("залы", "бағы", "күн", "үсті", "асты", "мектебі"))) if away != to else []:
                kk.add(form, Item("from", away))
    kk.add("далаға", Item("to", "outside"))
    for text, item in (("әжеме", "to my grandmother's"), ("досыма", "to my friend's house")):
        kk.add(text, Item("to", item))
    for en, ru_from, stems in _lines(lx.FROM):
        for text in _split(ru_from):
            ru.add(text, Item("from", en))
        for stem in _split(stems):
            for form in kk_case(stem, "abl"):
                kk.add(form, Item("from", en))
                front = form.endswith("ен")
                for p in range(6):
                    if _SHORT_END[front][p]:
                        kk.add(form + _SHORT_END[front][p], Item("from", en, person=(p,)))


def _add_verbs(ru: Lexicon, kk: Lexicon) -> None:
    for en, kind, pres, past, fut, inf, stems in _lines(lx.VERBS):
        flags = frozenset(kind.split())
        for tense, words in (("now" if "now" in flags else "pres", pres.split()), ("fut", fut.split())):
            for i, word in enumerate(words):
                ru.add(word, Item("verb", en, person=(i % 6,), tense=tense, flags=flags))
        for word in past.split():
            many = word.split("_")[0].endswith(("ли", "лись"))
            ru.add(word, Item("verb", en, person=(3, 4, 5, 1) if many else (0, 1, 2), tense="past", flags=flags))
        for word in inf.split():
            ru.add(word, Item("inf", en, flags=flags))
        for stem in _split(stems.replace("_", " ")):
            for text, tense, person, neg, modal in kk_verb(stem):
                if tense == "inf":
                    kk.add(text, Item("inf", en, flags=flags))
                else:
                    who = (2, 5) if person in (2, 5) else (person,)
                    kk.add(text, Item("verb", en, person=who, tense=tense, neg=neg, modal=modal, flags=flags | {"kk_go"} if en == "go" else flags))


def _add_small_words(ru: Lexicon, kk: Lexicon) -> None:
    for word, en in _BECOME.items():
        ru.add(word, Item("noun", en, frozenset({"prof"}), "sg", "a", flags=frozenset({"person"}), alt=en, pl=plural(en)))
    become = frozenset({"prof"})
    for word in ("быть", "стать"):
        ru.add(word, Item("inf", "be", flags=become))
    for i, word in enumerate("буду будешь будет будем будете будут стану станешь станет станем станете станут".split()):
        ru.add(word, Item("verb", "be", person=(i % 6,), tense="fut", flags=become))
    for text, tense, person, neg, modal in kk_verb("бол"):
        if tense == "pres":
            kk.add(text, Item("verb", "be", person=(2, 5) if person in (2, 5) else (person,), tense="fut" if not modal else "pres",
                              neg=neg, modal=modal, flags=become))
    for en, tense, r, k in _lines(lx.TIMES):
        for lex, texts in ((ru, r), (kk, k)):
            for text in _split(texts):
                lex.add(text, Item("time", en, tense="" if tense == "-" else tense))
    for block, kind in ((lx.PRE_ADVERBS, "pre"), (lx.HOWS, "how")):
        for en, r, k in _lines(block):
            for lex, texts in ((ru, r), (kk, k)):
                for text in _split(texts):
                    lex.add(text, Item(kind, en))
    for en, r, k in _lines(lx.ACTIVITIES):
        for lex, texts in ((ru, r), (kk, k)):
            for text in _split(texts):
                lex.add(text, Item("activity", en))
    for en, r, k in _lines(lx.LANGS):
        for lex, texts in ((ru, r), (kk, k)):
            for text in _split(texts):
                lex.add(text, Item("lang", en))
    for en, r, k in _lines(lx.ADJECTIVES):
        for form in _ru_adjective(r) if r else []:
            ru.add(form, Item("adj", en))
        for text in _split(k):
            kk.add(text, Item("adj", en))
            for p in (0, 1, 3, 4):
                for front in _harmony(text):
                    kk.add(text + _SHORT_END[front][p], Item("state", en, person=(p,)))
    for en, r, k in _lines(lx.STATES):
        for text in _split(r):
            ru.add(text, Item("state", en))
        for text in _split(k):
            kk.add(text, Item("state", en, person=(0,)))
    for block, kind in ((lx.FEELINGS, "feeling"), (lx.WEATHER, "weather")):
        for en, r, k in _lines(block):
            for lex, texts in ((ru, r), (kk, k)):
                for text in _split(texts):
                    lex.add(text, Item(kind, en))
    for word in ("казах", "казашка"):
        ru.add(word, Item("state", "Kazakh"))
    for word, p in (("қазақпын", 0), ("қазақсың", 1), ("қазақпыз", 3)):
        kk.add(word, Item("state", "Kazakh", person=(p,)))
    kk.add("оқушымын", Item("noun", "student", frozenset({"nom"}), "sg", "a", person=(0,), flags=frozenset({"person"})))
    kk.add("оқушысың", Item("noun", "student", frozenset({"nom"}), "sg", "a", person=(1,), flags=frozenset({"person"})))

    for i, (nom, u, dat, acc, ins) in enumerate([
        ("я", "у меня", "мне", "меня", "со мной"), ("ты", "у тебя", "тебе", "тебя", "с тобой"),
        ("он", "у него", "ему", "его", "с ним"), ("мы", "у нас", "нам", "нас", "с нами"),
        ("вы", "у вас", "вам", "вас", "с вами"), ("они", "у них", "им", "их", "с ними"),
    ]):
        ru.add(nom, Item("pron", SUBJ[i], person=(i,)))
        ru.add(u, Item("owner", SUBJ[i], person=(i,)))
        ru.add(dat, Item("dative", SUBJ[i], person=(i,)))
        ru.add(acc, Item("object", ["me", "you", "him", "us", "you", "them"][i]))
        ru.add(dat, Item("object", ["me", "you", "him", "us", "you", "them"][i], case=frozenset({"dat"})))
        ru.add(ins, Item("how", "with " + ["me", "you", "him", "us", "you", "them"][i]))
        if dat != "им":
            ru.add("к " + dat if i else "ко мне", Item("to", f"to {POSS[i]} house"))
    for text, kind, en in (("она", "pron", "she"), ("у нее", "owner", "she"), ("ей", "dative", "she")):
        ru.add(text, Item(kind, en, person=(2,)))
    ru.add("ее", Item("object", "her"))
    ru.add("ей", Item("object", "her", case=frozenset({"dat"})))
    for i, (nom, gen, loc, dat, acc, ins) in enumerate([
        ("мен", "менің", "менде", "маған", "мені", "менімен"), ("сен", "сенің", "сенде", "саған", "сені", "сенімен"),
        ("ол", "оның", "онда", "оған", "оны", "онымен"), ("біз", "біздің", "бізде", "бізге", "бізді", "бізбен"),
        ("сіз", "сіздің", "сізде", "сізге", "сізді", "сізбен"), ("олар", "олардың", "оларда", "оларға", "оларды", "олармен"),
    ]):
        kk.add(nom, Item("pron", SUBJ[i], person=(i,)))
        kk.add(gen, Item("poss", POSS[i], owner=i))
        kk.add(loc, Item("owner", SUBJ[i], person=(i,)))
        kk.add(dat, Item("dative", SUBJ[i], person=(i,)))
        kk.add(dat, Item("object", ["me", "you", "him", "us", "you", "them"][i], case=frozenset({"dat"})))
        kk.add(acc, Item("object", ["me", "you", "him", "us", "you", "them"][i]))
        kk.add(ins, Item("how", "with " + ["me", "you", "him", "us", "you", "them"][i]))
        abl = ("менен", "сенен", "одан", "бізден", "сізден", "олардан")[i]
        kk.add(abl, Item("object", ["me", "you", "him", "us", "you", "them"][i], case=frozenset({"abl"})))

    for i, forms in ((0, "мой моя мое мои мою моего моей моему моих моим моими"),
                     (1, "твой твоя твое твои твою твоего твоей твоему твоих твоим твоими"),
                     (3, "наш наша наше наши нашу нашего нашей нашему наших нашим нашими"),
                     (4, "ваш ваша ваше ваши вашу вашего вашей вашему ваших вашим вашими"),
                     (2, "его"), (5, "их"), (-1, "свой своя свое свои свою своего своей своему своих своим своими")):
        for form in forms.split():
            ru.add(form, Item("poss", POSS[i] if i >= 0 else "own", owner=i))
    ru.add("ее", Item("poss", "her", owner=2))
    kk.add("өз", Item("poss", "own", owner=-1))
    kk.add("өзімнің", Item("poss", "my", owner=0))

    for words, lex in ((RU_NUM, ru), (KK_NUM, kk)):
        for text, n in words.items():
            lex.add(text, Item("num", str(n)))
    for lex, pairs in ((ru, [
        ("не", "neg"), ("есть", "ex"), ("нет", "nex"), ("с", "with"), ("со", "with"), ("у", "at_owner"), ("и", "and"),
        ("лет", "years"), ("год", "years"), ("года", "years"), ("ли", "yesno"), ("это", "this"),
    ]), (kk, [
        ("бар", "ex"), ("жоқ", "nex"), ("емес", "neg"), ("және", "and"), ("жас", "years"), ("жаста", "years"), ("бұл", "this"),
    ])):
        for text, kind in pairs:
            lex.add(text, Item(kind))
    for text in ("ма", "ме", "ба", "бе", "па", "пе"):
        kk.add(text, Item("yesno"))
    for p, text in enumerate(("жастамын", "жастасың", "", "жастамыз")):
        kk.add(text, Item("years", person=(p,)))
    for text, p in (("была", None), ("был", None), ("было", None), ("были", None)):
        ru.add(text, Item("was", person=(3, 4, 5, 1) if text == "были" else (0, 1, 2)))
    for p, text in enumerate(("болдым", "болдың", "болды", "болдық", "болдыңыз")):
        kk.add(text, Item("was", person=(2, 5) if p == 2 else (p,)))
    for i, text in enumerate("буду будешь будет будем будете будут".split()):
        ru.add(text, Item("will", person=(i,)))
    for i, text in enumerate("могу можешь может можем можете могут умею умеешь умеет умеем умеете умеют".split()):
        ru.add(text, Item("modal", "can", person=(i % 6,)))
    for text, who in (("должен", (0, 1, 2)), ("должна", (0, 1, 2)), ("должны", (3, 4, 5))):
        ru.add(text, Item("modal", "have to", person=who))
    for text in ("нужно", "надо"):
        ru.add(text, Item("need", "have to"))
    for text in ("нравится", "нравятся"):
        ru.add(text, Item("likes"))
    ru.add("понравился", Item("likes", tense="past"))
    ru.add("понравилась", Item("likes", tense="past"))
    ru.add("понравилось", Item("likes", tense="past"))
    kk.add("ұнайды", Item("likes"))
    kk.add("ұнамайды", Item("likes", neg=True))
    kk.add("ұнады", Item("likes", tense="past"))
    for en, r, k in (("where", "где", "қайда"), ("where", "куда", "қайда"), ("what", "что", "не"), ("when", "когда", "қашан"),
                     ("why", "почему", "неге"), ("who", "кто", "кім"), ("who", "кого", "кімді"), ("how", "как", "қалай")):
        ru.add(r, Item("wh", en))
        kk.add(k, Item("wh", en))
    kk.add("нені", Item("wh", "what"))


@lru_cache(maxsize=1)
def lexicons() -> dict[str, Lexicon]:
    ru, kk = Lexicon(), Lexicon()
    _add_nouns(ru, kk)
    _add_places(ru, kk)
    _add_verbs(ru, kk)
    _add_small_words(ru, kk)
    _add_names(ru, kk)
    _add_models(ru, kk)
    return {"ru": ru, "kk": kk}


# ---------- разбор ----------


@dataclass
class Part:
    kind: str
    en: str
    src: list[int]  # номера слов ученика
    item: Item | None = None
    num: str = "sg"
    case: frozenset = frozenset()
    person: int = 2
    bare: str = ""  # без артикля: для ловушки
    det: str = ""
    owner: int | None = None


@dataclass
class Result:
    en: list[tuple[str, str]]
    traps: list[tuple[str, str, int | None, str]]
    native: list[tuple[str, str]]
    end: str
    joined: bool = False  # две части: «…, потому что …»


class _No(Exception):
    """Фраза не сложилась."""


_CLOCK_WORDS = {fold(k): v for k, v in {**RU_NUM, **KK_NUM, "жетіде": 7, "сегізде": 8, "алтыда": 6, "тоғызда": 9, "онда": 10}.items()}


def _clock(tokens: list[str], i: int) -> tuple[int, Item] | None:
    """«в 7 часов утра», «сағат 7 де»: at 7 o'clock."""
    rest = tokens[i + 1:i + 4]
    if tokens[i] not in ("в", "сагат") or not rest:
        return None
    hour = int(rest[0]) if rest[0].isdigit() else _CLOCK_WORDS.get(rest[0])
    if not hour or hour > 12:
        return None
    size, part = 2, ""
    if tokens[i] == "в":
        if len(rest) > 1 and rest[1] in ("час", "часа", "часов"):
            size, rest = 3, [rest[0], *tokens[i + 3:i + 4]]
        if len(rest) > 1 and rest[1] in ("утра", "вечера"):
            size, part = size + 1, " in the morning" if rest[1] == "утра" else " in the evening"
        if size == 2:
            return None
    elif len(rest) > 1 and rest[1] in ("де", "те", "да", "та"):
        size = 3
    return size, Item("time", f"at {hour} o'clock{part}")


def _segments(tokens: list[str], lex: Lexicon, limit: int = 3000):
    n, count = len(tokens), 0

    def walk(i: int, acc: list):
        nonlocal count
        if count >= limit:
            return
        if i == n:
            count += 1
            yield list(acc)
            return
        options = []
        for size in range(min(lex.longest, n - i), 0, -1):
            for item in lex.forms.get(tuple(tokens[i:i + size]), ()):
                options.append((size, item))
        clock = _clock(tokens, i)
        if clock:
            options.append(clock)
        if tokens[i].isdigit() and int(tokens[i]) < 1000:
            options.append((1, Item("num", tokens[i])))
        for size, item in options:
            acc.append((item, list(range(i, i + size))))
            yield from walk(i + size, acc)
            acc.pop()

    yield from walk(0, [])


def _a(noun: str) -> str:
    return ("an " if noun[0].lower() in "aeio" else "a ") + noun


def number_of(noun: Item, num: Item | None) -> str:
    return noun.num if num is None else "sg" if num.en == "1" else "pl"


def _noun_phrase(poss: Item | None, num: Item | None, adjs: list[Item], noun: Item, src: list[int], subject: int | None) -> Part:
    words = [a.en for a in adjs]
    owner = noun.owner if noun.owner is not None else (poss.owner if poss else None)
    if poss and noun.owner is not None and poss.owner not in (-1, noun.owner) and not (poss.owner == 5 and noun.owner == 2):
        raise _No
    if poss and poss.owner is None:
        if noun.owner is not None:
            raise _No
        det = "these" if number_of(noun, num) == "pl" else "this"
    elif poss and poss.owner is not None and poss.owner >= 0:
        det = poss.en
    elif (poss and poss.owner == -1) or noun.det == "own" and noun.owner is None:
        det = "{own}"
    elif noun.owner is not None:
        det = POSS[noun.owner]
    elif noun.det == "kin":
        det = "my" if noun.en not in ("friends", "classmates") else ""
    else:
        det = ""
    text, number = noun.en, noun.num
    if num and not num.en.isdigit():  # «много друзей», «много снега»
        if poss and noun.owner is None or adjs and "best" in words or noun.det not in ("a", "kin", "u", "pl", "hair", "own") or num.en == "a few" and noun.det == "u":
            raise _No
        count = noun.det in ("a", "kin", "pl")
        text = noun.pl if noun.det in ("a", "kin") else noun.en
        amount = num.en if count or num.en != "not many" else "not much"
        if amount.startswith("not"):
            raise _No
        en = " ".join([amount, *words, text])
        return Part("np", en, src, noun, "pl" if count else "sg", noun.case | {"nom", "acc"}, 5 if count else 2, "", "many", owner)
    if num:
        n = int(num.en)
        if noun.det not in ("a", "kin"):
            raise _No
        text, number = (noun.alt, "sg") if n == 1 else (noun.pl, "pl")
        det = " ".join(x for x in (det if poss else "", NUM_WORDS[n] if n <= 10 else str(n)) if x)
    if "best" in words and not det:
        det = "my"
    if "favourite" in words and not det:
        det = "my"
    core = " ".join([*words, text])
    bare = ""
    if det:
        en = f"{det} {core}"
        if noun.det == "own":
            bare = core
    elif noun.det == "the":
        en, bare = "the " + core, core
    elif noun.det in ("a", "kin") and number == "sg":
        en, bare = _a(core), core
    else:
        en = core
    return Part("np", en, src, noun, number, noun.case | {"nom", "acc"} if num and int(num.en) > 1 else noun.case, 5 if number == "pl" else 2, bare, noun.det, owner)


_BY_SUBJECT = {"homework", "test", "lesson", "lessons", "exam", "teacher", "textbook", "mark", "book", "five", "four", "three", "two"}


def _fits_extra(thing: Part, extra: Part) -> bool:
    noun = thing.item.alt if thing.item else ""
    return noun in _BY_SUBJECT if extra.kind == "subj" else noun in (_FOOD | _DRINKS if not extra.en.startswith("to ") else {"allergy"})


def _with_extra(thing: Part, extra: Part) -> Part:
    src = sorted(thing.src + extra.src)
    if extra.kind == "extra":
        return replace(thing, en=f"{thing.en} {extra.en}", bare=f"{thing.bare} {extra.en}" if thing.bare else "", src=src)
    noun = thing.item.pl if thing.num == "pl" else thing.item.alt
    if noun in ("five", "four", "three", "two"):  # «пятёрка по математике» — a five in maths
        return replace(thing, en=f"{thing.en} in {extra.en}", bare=f"{thing.bare} in {extra.en}" if thing.bare else "", src=src)
    full = lambda text: re.sub(rf"\b(?:an? )?{noun}$", lambda m: _a(f"{extra.en} {noun}") if m[0].startswith("a") else f"{extra.en} {noun}", text)
    return replace(thing, en=full(thing.en), bare=full(thing.bare), src=src)


def _group(seq: list) -> list[Part]:
    """Склеить «мой старший брат», «две кошки», «с другом», «мама и папа»."""
    parts: list[Part] = []
    i = 0
    while i < len(seq):
        j, poss, num, adjs, src = i, None, None, [], []
        while j < len(seq) and seq[j][0].kind in ("poss", "num", "adj", "ex"):
            item, idx = seq[j]
            if item.kind == "poss" and poss is None and not adjs:
                poss = item
            elif item.kind == "num" and num is None:
                num = item
            elif item.kind == "adj":
                adjs.append(item)
            else:
                break
            src += idx
            j += 1
        if j < len(seq) and seq[j][0].kind == "noun":
            noun, idx = seq[j]
            parts.append(_noun_phrase(poss, num, adjs, noun, src + idx, None))
            i = j + 1
            continue
        item, idx = seq[i]
        if item.kind == "poss" and i + 1 < len(seq) and seq[i + 1][0].det == "birthday" and item.owner in range(6):
            day, more = seq[i + 1]
            if day.owner is not None and day.owner != item.owner:
                raise _No
            parts.append(Part("day", day.en, idx + more, replace(day, owner=item.owner, alt=item.en)))
            i += 2
            continue
        if item.kind == "poss" and item.owner in range(6) and parts and parts[-1].kind == "than":  # «лучше чем твой»
            mine = {"my": "mine", "your": "yours", "his": "his", "her": "hers", "our": "ours", "their": "theirs"}[item.en]
            parts.append(Part("pron", mine, list(idx), item))
            i += 1
            continue
        if item.kind == "poss" and item.owner is not None and item.owner >= 0 and i + 1 < len(seq):
            place, more = seq[i + 1]  # «біздің қалада»: чей — отдельным словом
            mine = own_place(place.en, item.en) if place.kind in ("at", "to") and place.owner is None else place.en if place.owner == item.owner else None
            if mine and place.kind in ("at", "to"):
                parts.append(Part(place.kind, mine, idx + more, place))
                i += 2
                continue
        if item.kind == "poss":
            raise _No
        if item.kind == "inf" and parts and parts[-1].kind in ("inf", "verb") and parts[-1].en == "learn" and "inf" in parts[-1].item.flags:
            first = parts[-1]  # «научиться плавать» — learn to swim
            parts[-1] = Part(first.kind, f"learn to {item.en}", first.src + idx, replace(first.item, en=f"learn to {item.en}", flags=item.flags - {"st"}))
            i += 1
            continue
        part = Part(item.kind, item.en, list(idx), item, case=item.case)
        if item.person:
            part.person = item.person[0]
        parts.append(part)
        i += 1
    out: list[Part] = []
    for part in parts:
        prev = out[-1] if out else None
        # «чай с молоком», «домашка по математике»: уточнение приклеивается к предмету слева или справа.
        if part.kind in ("extra", "subj") and prev and prev.kind == "np" and _fits_extra(prev, part):
            out[-1] = _with_extra(prev, part)
            continue
        if prev and prev.kind in ("extra", "subj") and part.kind == "np" and _fits_extra(part, prev):
            out[-1] = _with_extra(part, prev)
            continue
        if prev and prev.kind == "with" and part.kind == "np":
            if "ins" not in part.case:
                raise _No
            if len(out) > 1 and out[-2].kind == "pron" and out[-2].en == "we" and part.num == "sg":  # «мы с другом»
                we = out[-2]
                out[-2:] = [Part("pron", f"{part.en} and I", we.src + prev.src + part.src, we.item, "pl", person=3)]
                continue
            text = part.en if part.det != "a" or not part.bare else part.en
            out[-1] = Part("how", "with " + (text if part.num == "sg" or part.owner is not None else "my " + part.en.replace("my ", "")), prev.src + part.src)
        elif prev and prev.kind == "at_owner" and part.kind == "np":
            if "gen" not in part.case:
                raise _No
            out[-1] = Part("owner", part.en, prev.src + part.src, person=part.person)
        elif prev and prev.kind == "and" and part.kind == "np" and len(out) > 1 and out[-2].kind == "np":
            first = out[-2]
            out[-2:] = [Part("np", f"{first.en} and {part.en}", first.src + prev.src + part.src, part.item, "pl",
                             first.case & part.case, 5, "", "", part.owner)]
        elif part.kind == "np" and part.case == frozenset({"ins"}):
            if part.item and "person" in part.item.flags:  # казахское «досыммен»
                text = part.en if part.num == "sg" or part.owner is not None else "my " + part.en
                out.append(Part("how", "with " + text, part.src))
            else:
                raise _No
        else:
            out.append(part)
    if any(p.kind in ("with", "and", "at_owner") for p in out):
        raise _No
    return out


def _s(verb: str) -> str:
    head, _, rest = verb.partition(" ")
    if head == "be":
        form = "is"
    elif head == "have":
        form = "has"
    elif re.search(r"(ch|sh|ss|x|o)$", head):
        form = head + "es"
    elif re.search(r"[^aeiou]y$", head):
        form = head[:-1] + "ies"
    else:
        form = head + "s"
    return " ".join(x for x in (form, rest) if x)


def _past(verb: str) -> str:
    head, _, rest = verb.partition(" ")
    if head in PAST:
        form = PAST[head]
    elif head.endswith("e"):
        form = head + "d"
    elif re.search(r"[^aeiou]y$", head):
        form = head[:-1] + "ied"
    else:
        form = head + "ed"
    return " ".join(x for x in (form, rest) if x)


def _done(verb: str) -> str:
    head, _, rest = verb.partition(" ")
    return " ".join(x for x in (DONE.get(head) or _past(head), rest) if x)


def _ing(verb: str) -> str:
    head, _, rest = verb.partition(" ")
    if head in ("run", "swim", "get", "win", "forget", "sit", "drop", "stop", "plan", "put", "let"):
        form = head + head[-1] + "ing"
    elif head.endswith("e") and head != "see":
        form = head[:-1] + "ing"
    else:
        form = head + "ing"
    return " ".join(x for x in (form, rest) if x)


# Что с чем сочетается: «пью пиццу» и «читаю футбол» — скорее опечатка, чем мысль.
_READ = {"book", "letter", "story", "fairy tale", "poem", "notebook"}
_DRINKS = {"tea", "coffee", "milk", "water", "juice"}
_FOOD = {"fish", "pizza", "bread", "meat", "soup", "rice", "apple", "banana", "ice cream", "chocolate", "sweets", "fruit",
         "vegetables", "burger", "sandwich", "cake", "porridge", "beshbarmak", "breakfast", "lunch", "dinner", "food"}
_SUBJECTS = {"maths", "English", "Kazakh", "Russian", "history", "geography", "biology", "physics", "chemistry", "literature",
             "computer science", "poem", "song"}
SENSE = {
    "read": _READ, "drink": _DRINKS, "eat": _FOOD, "cook": _FOOD,
    "write": {"letter", "story", "fairy tale", "poem", "book", "test", "exam", "song"},
    "watch": {"film", "cartoon", "series", "video", "TV", "football", "basketball", "volleyball", "tennis", "hockey", "sport", "game"},
    "listen to": {"music", "song", "teacher", "story", "fairy tale", "mother", "father", "parents", "grandmother", "grandfather"},
    "learn": _SUBJECTS, "sing": {"song"}, "draw": {"picture", "house", "dog", "cat", "flowers", "nature", "horse", "animal", "animals"},
    "wash": {"dishes", "car", "dog", "clothes", "fruit", "vegetables"}, "clean": {"room", "house", "flat", "clothes"},
}

ROLE = {"time": "when", "to": "where", "at": "where", "from": "where", "how": "how", "pre": "how"}


_ANIMALS = {"monkey", "wolf", "bear", "lion", "snake", "spider", "tortoise", "cow", "sheep", "dog", "cat", "kitten", "puppy", "hamster", "parrot", "rabbit", "horse", "bird", "animal"}


class _Sentence:
    def __init__(self, end: str) -> None:
        self.en: list[tuple[str, str]] = []
        self.traps: list[tuple[str, str, int | None, str]] = []
        self.roles: dict[int, str] = {}
        self.end = end
        self.penalty = 0  # «оқимын» без дополнения — скорее учусь, чем читаю

    def put(self, text: str, role: str, part: "Part | list[Part] | None" = None) -> int:
        self.en.append((text, role))
        for p in part if isinstance(part, list) else [part] if part else []:
            for i in p.src:
                self.roles[i] = role
        return len(self.en) - 1

    def trap(self, text: str, category: str, index: int | None, why: str) -> None:
        used = {t.casefold() for t, _ in self.en} | {t[0].casefold() for t in self.traps}
        if text.casefold() not in used:
            self.traps.append((text, category, index, why))


def _place_trap(s: _Sentence, index: int, place: str, kind: str) -> None:
    words = place.split()
    if len(words) > 2 and words[1] in ("the", "a"):
        s.trap(" ".join([words[0], *words[2:]]), "articles", index,
               f"Перед местом нужен артикль: {place}. В русском и казахском артиклей нет.")
    elif kind == "to" and words[0] == "to":
        s.trap("in " + " ".join(words[1:]), "prepositions", index,
               f"Куда? — это движение, поэтому to: {place}. In отвечает на вопрос «где?».")
    elif kind == "at" and words[0] == "in":
        s.trap("on " + " ".join(words[1:]), "prepositions", index, f"Где? Для города и страны нужен in: {place}.")
    elif place == "home":
        s.trap("to home", "prepositions", index, "С home предлог to не нужен: go home.")
    elif place == "at home":
        s.trap("in home", "prepositions", index, "«Дома» по-английски — at home.")


def _object_trap(s: _Sentence, index: int, part: Part) -> None:
    if part.bare:
        if part.en.startswith(("a ", "an ")):
            why = f"Один предмет, поэтому нужен артикль: {part.en}. В русском и казахском артиклей нет."
        else:
            why = f"По-английски уточняют, чей или какой это предмет: {s.en[index][0]}."
        s.trap(part.bare, "articles", index, why)
    elif part.kind == "np" and part.num == "sg" and part.det == "u" and part.owner is None and not part.en.startswith(("my", "your")):
        s.trap("the " + part.en, "articles", index, f"Когда говорим о {part.en} вообще, артикль the не нужен.")
    elif part.kind == "np" and part.num == "pl" and part.det == "a" and part.owner is None and part.item and part.item.pl == part.en:
        s.trap(part.item.alt, "articles", index, f"Говорим обо всех сразу, поэтому множественное число: {part.en}.")
    elif part.kind == "lang":
        s.trap("on " + part.en, "prepositions", index, f"«По-английски» — без предлога: speak {part.en}.")
    elif part.kind == "activity" and not part.en.startswith(("the ", "a ", "games", "with")):
        s.trap("in " + part.en, "prepositions", index, f"По-русски «играть в», а по-английски без предлога: play {part.en}.")
    elif part.kind == "activity" and part.en.startswith("a "):
        s.trap("on " + part.en, "prepositions", index, f"После ride предлог не нужен: ride {part.en}.")
    elif part.kind == "activity" and part.en.startswith("the "):
        s.trap("on " + part.en[4:], "prepositions", index, f"По-английски без предлога, но с артиклем: play {part.en}.")


def _own(text: str, person: int, subject: str) -> str:
    owner = "her" if subject == "she" or re.search(r"\b(mother|sister|grandmother|aunt|girl)$", subject) else POSS[person]
    return text.replace("{own}", owner)


def _take(parts: list[Part], kind: str) -> Part | None:
    found = [p for p in parts if p.kind == kind]
    if len(found) > 1:
        raise _No
    if found:
        parts.remove(found[0])
        return found[0]
    return None


def _finish(s: _Sentence, parts: list[Part], subject: str = "", person: int = 2) -> None:
    """Где → как → когда. Любой непристроенный блок означает, что фразу мы не поняли."""
    for kinds in (("to", "at", "from"), ("how",), ("time",)):
        group = [p for p in parts if p.kind in kinds]
        if len(group) > 2:
            raise _No
        if kinds == ("time",):  # «вчера вечером»: сначала точное время, потом день
            group.sort(key=lambda p: p.en not in ("early", "late") and p.en in ("in the morning", "in the evening", "at night") or p.en in ("today", "yesterday", "tomorrow", "now") or p.en.startswith(("every", "on ")))
        for p in group:
            parts.remove(p)
            index = s.put(_own(p.en, person, subject), ROLE[p.kind], p)
            if p.kind in ("to", "at"):
                _place_trap(s, index, p.en, p.kind)
    if parts:
        raise _No


def _subject(parts: list[Part], persons: tuple | None, things: bool = False) -> tuple[str, int, Part | None]:
    pron = _take(parts, "pron")
    if pron:
        if persons and pron.person not in persons:
            raise _No
        return pron.en, pron.person, pron
    people = [p for p in parts if p.kind == "np" and "nom" in p.case and (not persons or p.person in persons)]
    people.sort(key=lambda p: (not (p.item and "person" in p.item.flags), p.src[0]))
    if people and (not persons or 2 in persons or 5 in persons):
        first = people[0]
        # «люблю собак»: неодушевлённое в начале без лица — дополнение, а не тот, кто действует.
        if things or (first.item and "person" in first.item.flags) or "acc" not in first.case or len(people) > 1:
            parts.remove(first)
            if first.det == "a" and first.bare:
                if not things and first.item and "person" not in first.item.flags and first.item.en not in _ANIMALS:
                    raise _No
                first.en = "the " + first.bare
            first.en = first.en.replace("{own}", "my")
            return first.en, first.person, first
    if persons and len(persons) == 1 and persons[0] != 2:
        return SUBJ[persons[0]], persons[0], None
    if persons and persons[0] == 0:
        return "I", 0, None
    if persons and persons[0] == 3:
        return "we", 3, None
    raise _No


def _be_sentence(s: _Sentence, subject: str, person: int, sp: Part | None, past: "Part | bool | None", neg: bool, question: bool,
                 wh: Part | None = None) -> int:
    was = past if isinstance(past, Part) else None
    be = (BE_PAST if past else BE)[person]
    if neg:
        be += " not"
    if question:
        if wh:
            s.put(wh.en, "where" if wh.en == "where" else "what" if wh.en in ("what", "who") else "how", wh)
        index = s.put(be, "be", was)
        s.put(subject, "who", sp)
    else:
        s.put(subject, "who", sp)
        index = s.put(be, "be", was)
    wrong = {"am": "is", "is": "are", "are": "is", "was": "were", "were": "was"}[be.split()[0]]
    s.trap(wrong + (" not" if neg else ""), "other", index, f"С {subject} говорим {be.split()[0]}, а не {wrong}.")
    return index


def _compose(parts: list[Part], question: bool) -> _Sentence:
    if _take(parts, "yesno"):
        question = True
    wh = _take(parts, "wh")
    question = question or bool(wh)
    s = _Sentence("?" if question else ".")
    neg = bool(_take(parts, "neg"))
    pre = [p for p in parts if p.kind == "pre"]
    for p in pre:
        parts.remove(p)
    if len(pre) > 1:
        raise _No
    pre_word = pre[0] if pre else None
    if pre_word and pre_word.en == "never" and any(p.item and p.item.neg for p in parts):
        parts[:] = [Part(p.kind, p.en, p.src, replace(p.item, neg=False), p.num, p.case, p.person, p.bare, p.det, p.owner)
                    if p.item and p.item.neg else p for p in parts]
    time_tense = next((p.item.tense for p in parts if p.kind == "time" and p.item and p.item.tense), "")
    please = _take(parts, "please")
    for kind, build in (("order", _order), ("lets", _lets), ("giveme", _give_me), ("price", _price), ("sky", _weather), ("day", _day)):
        if any(p.kind == kind for p in parts):
            if pre_word or neg or please and kind not in ("giveme", "order"):
                raise _No
            return build(s, parts, wh, please)
    if please:
        raise _No
    if any(p.kind == "verb" and p.item.tense == "lets" for p in parts):
        if neg or pre_word or wh:
            raise _No
        return _lets(s, parts, wh, None)
    if any(p.kind == "cmp" for p in parts) or any("abl" in p.case for p in parts if p.kind in ("object", "np")) and any(
            p.kind in ("adj", "state") for p in parts):
        return _compare(s, parts, question, wh, neg or bool(pre_word))
    if any(p.kind == "itis" for p in parts):
        return _it_is(s, parts, question, wh, neg, pre_word)
    if any(p.kind == "verb" and p.item.en == "study" for p in parts) and any(p.kind == "at" and p.en.startswith("in grade") for p in parts):
        verb = _take(parts, "verb")  # «учится в 5 классе» — is in grade 5
        if neg or pre_word or wh or verb.item.neg:
            raise _No
        if verb.item.tense == "past":
            parts.append(Part("was", "", verb.src, Item("was", person=verb.item.person)))
        else:
            place = next(p for p in parts if p.kind == "at")
            place.src += verb.src
            place.item = replace(place.item, person=verb.item.person)
        return _state(s, parts, question, wh, neg, pre_word)
    stay = _take(parts, "stay")
    if stay:  # «мен үйде отырмын»
        place = next((p for p in parts if p.kind == "at"), None)
        if not place or neg or pre_word or any(p.kind == "verb" for p in parts):
            raise _No
        place.src += stay.src
        place.item = replace(place.item, person=stay.item.person)
        return _state(s, parts, question, wh, neg, pre_word)
    many = _take(parts, "howmany")
    if many:
        return _how_many(s, parts, many, wh or neg or pre_word)
    if wh and "be" in (wh.item.flags if wh.item else ()) and not any(p.kind in ("verb", "inf") and "prof" in p.item.flags for p in parts):
        raise _No
    if wh and wh.en == "what" and any(p.kind == "np" and "nom" in p.case for p in parts) and not any(p.kind in ("verb", "modal", "will") for p in parts) \
            or wh and wh.en == "who" and any(p.kind == "np" and "nom" in p.case for p in parts) and len(parts) == 1:
        thing = _take(parts, "np")
        if parts or neg or pre_word or thing.owner is None and wh.en == "what":
            raise _No
        index = _be_sentence(s, _the(thing), thing.person, thing, False, False, True, wh)
        s.trap("which is" if wh.en == "what" else "what", "vocabulary", 0, f"Здесь спрашиваем {wh.en}: {wh.en} {s.en[index][0]} …?")
        return s
    if any(p.kind == "modal" and "ask" in p.item.flags for p in parts):
        s.end = "?"
        for k, p in enumerate(parts):  # «можно я пойду домой?»
            if p.kind == "verb" and 0 in p.item.person and p.item.tense == "fut":
                parts[k] = Part("inf", p.en, p.src, replace(p.item, kind="inf"))
        if any(p.kind == "to" for p in parts) and not any(p.kind == "inf" for p in parts):  # «можно в туалет?»
            parts.append(Part("inf", "go", [], Item("inf", "go", flags=frozenset({"to"}))))
        return _action(s, parts, True, wh, neg, pre_word, time_tense)
    if pre_word and pre_word.en == "never" and any(p.kind == "was" for p in parts) and any(p.kind == "at" for p in parts):
        return _never_been(s, parts, question or bool(wh), pre_word)
    if any(p.kind == "at" for p in parts) and not any(p.kind in ("owner", "pron", "verb", "was", "will") for p in parts) and (
            any(p.kind in ("ex", "nex") for p in parts) or any(p.kind == "np" and re.match(r"(two|three|four|five|six|seven|eight|nine|ten|\d+) ", p.en) for p in parts)):
        return _there(s, parts, question, wh, neg or bool(pre_word))
    years = _take(parts, "years")
    if years:
        return _age(s, parts, years, question, wh, neg or bool(pre_word))
    verbs = [p for p in parts if p.kind == "verb"]
    if len(verbs) > 1:
        raise _No
    if any(p.kind == "will" for p in parts) and not any(p.kind in ("inf", "verb", "owner") for p in parts):
        return _will_be(s, parts, question, wh, neg, pre_word)
    things = [p for p in parts if p.kind == "np"]
    if len(things) == 1 and all(p.kind in ("np", "time") for p in parts) and time_tense == "fut" and things[0].item and (
            things[0].item.alt in _EVENTS and things[0].owner is None):  # «завтра контрольная»
        parts.append(Part("owner", "we", [], person=3))
    if any(p.kind in ("ex", "nex", "owner") for p in parts):
        return _have(s, parts, question, wh, neg, pre_word)
    if any(p.kind in ("likes", "need", "feeling") for p in parts) and any(p.kind in ("dative", "np") for p in parts):
        return _impersonal(s, parts, question, wh, neg, pre_word, time_tense)
    if verbs or any(p.kind in ("modal", "will") for p in parts):
        return _action(s, parts, question, wh, neg, pre_word, time_tense)
    return _state(s, parts, question, wh, neg, pre_word)


def _age(s, parts, years, question, wh, bad) -> _Sentence:
    if bad or wh:
        raise _No
    num = _take(parts, "num")
    if not num:
        raise _No
    sp = _take(parts, "dative") or _take(parts, "pron")
    if sp is None:
        who = [p for p in parts if p.kind == "np" and p.case & {"dat", "nom"}]
        if len(who) == 1:
            sp = who[0]
            parts.remove(sp)
    if sp:
        subject, person = sp.en, sp.person
    elif years.item and years.item.person:
        subject, person = SUBJ[years.item.person[0]], years.item.person[0]
    else:
        raise _No
    index = _be_sentence(s, subject, person, sp, False, False, question)
    s.traps.clear()
    have = "has" if person == 2 else "have"
    s.trap(have, "literal_translation", index if not question else None,
           f"Возраст называем через to be: {subject} {BE[person]} … years old. С have это дословный перевод.")
    n = int(num.en)
    s.put(f"{n} year{'s' if n != 1 else ''} old", "what", [num, years])
    s.trap(f"{n} years" if n != 1 else "1 year", "vocabulary", len(s.en) - 1, "В полном ответе про возраст говорим years old.")
    _finish(s, parts)
    return s


def _have(s, parts, question, wh, neg, pre) -> _Sentence:
    if wh or pre:
        raise _No
    owner, exists, missing, was, will = (_take(parts, k) for k in ("owner", "ex", "nex", "was", "will"))
    be = next((p for p in parts if p.kind == "verb" and p.item.en == "be" and p.item.tense == "fut"), None)
    if be and not will:  # «бізде бақылау болады»
        parts.remove(be)
        will = be
        neg = neg or be.item.neg
    if exists and missing or ((was or will) and not owner) or was and will or will and (exists or missing):
        raise _No
    fut = will or any(p.kind == "time" and p.item.tense == "fut" for p in parts)
    neg = neg or bool(missing)
    things = [p for p in parts if p.kind == "np"]
    if len(things) == 2 and not owner:  # «досымның иті бар»
        holder = next((p for p in things if p.case == frozenset({"gen"})), None)
        if holder:
            parts.remove(holder)
            things.remove(holder)
            owner = Part("owner", holder.en, holder.src, person=holder.person)
    if len(things) != 1:
        raise _No
    thing = things[0]
    if not thing.case & ({"gen"} if neg and "bare" not in thing.case and thing.owner is None else {"nom"}):
        raise _No
    parts.remove(thing)
    if owner:
        subject, person = owner.en, owner.person
    elif thing.owner is not None:  # «менің итім бар»: чей — в окончании
        subject, person = SUBJ[thing.owner], thing.owner
    else:
        raise _No
    en = thing.en
    if thing.owner is not None or thing.det == "kin" or " and " in en:
        nouns = [re.sub(r"^(my|your|his|our|their|her) ", "", n) for n in en.split(" and ")]
        many = thing.num == "pl" and len(nouns) == 1
        en = nouns[0] if many else " and ".join(
            n if re.match(r"(?:one|two|three|four|five|six|seven|eight|nine|ten|a|an|\d+) ", n) else _a(n) for n in nouns)
        en = re.sub(r"\bone (\w)", lambda m: _a(m[1]), en)
        thing = replace(thing, en=en, bare="" if many else " and ".join(nouns))
    if thing.item and thing.item.alt in ("money", "hair") and thing.bare == "" and en.startswith("{own}"):
        en = en.replace("{own} ", "")
    if thing.num == "sg" and thing.det in ("u", "own"):
        en = en.replace("{own} ", "")
        thing = replace(thing, en=en, bare="")
    sources = [p for p in (exists, missing, was, will) if p]
    if question:
        aux = "will" if fut else "did" if was else "does" if person == 2 else "do"
        s.put(aux, "aux")
        s.put(subject, "who", owner)
        s.put("have", "action", sources)
    else:
        s.put(subject, "who", owner)
        if neg:
            aux = "won't" if fut else "didn't" if was else "doesn't" if person == 2 else "don't"
            index = s.put(f"{aux} have", "action", sources)
            s.trap("not have", "literal_translation", index, f"Для отрицания нужен помощник: {aux} have.")
        else:
            verb = "will have" if fut else "had" if was else "has" if person == 2 else "have"
            index = s.put(verb, "action", sources)
            if verb == "has":
                s.trap("have", "third_person_s", index, f"С {subject} говорим has, а не have.")
            if verb == "will have":
                s.trap("have", "tense", index, "Это ещё впереди, поэтому нужен will: will have.")
            if verb == "had":
                s.trap("have", "tense", index, "Это было раньше: have превращается в had.")
    index = s.put(en, "what", thing)
    _object_trap(s, index, thing)
    if len(s.traps) < 2 and not question and not neg and subject == "I":
        s.trap("me", "literal_translation", 0, "«У меня» по-английски — I have. Начинаем с I.")
    if len(s.traps) > 1 and s.traps[0][2] == s.traps[1][2]:
        s.traps.pop()
    _finish(s, parts)
    return s


_EVENTS = {"test", "exam", "training", "concert", "match", "competition", "party", "lesson"}


def _how_many(s, parts, many, bad) -> _Sentence:
    """«Сколько у тебя братьев?» → How many brothers do you have?"""
    owner, exists = _take(parts, "owner"), _take(parts, "ex")
    things = [p for p in parts if p.kind == "np"]
    if bad or len(parts) != 1 or len(things) != 1:
        raise _No
    thing = things[0]
    if thing.det not in ("a", "kin") or not thing.item or not (thing.num == "pl" and "gen" in thing.case or thing.owner is not None):
        raise _No
    if owner is None and thing.owner is None:
        raise _No
    subject, person = (owner.en, owner.person) if owner else (SUBJ[thing.owner], thing.owner)
    aux = "does" if person == 2 else "do"
    s.end = "?"
    index = s.put(f"how many {thing.item.pl}", "what", [many, thing])
    s.trap(f"how much {thing.item.pl}", "vocabulary", index, "Считаем предметы или людей — how many. How much — о цене и о том, что не посчитать.")
    index = s.put(aux, "aux")
    s.trap("is" if aux == "does" else "are", "question_form", index, f"В вопросе с have нужен помощник {aux}.")
    s.put(subject, "who", owner)
    s.put("have", "action", exists)
    return s


def _will_be(s, parts, question, wh, neg, pre) -> _Sentence:
    """«Завтра я буду дома», «я буду готов»."""
    will = _take(parts, "will")
    if wh or pre or any(p.kind == "time" and p.item.tense == "past" for p in parts):
        raise _No
    weather = _take(parts, "weather")
    if weather:
        subject, person, sp = "it", 2, None
    else:
        subject, person, sp = _subject(parts, will.item.person)
    word = weather or _take(parts, "state") or _take(parts, "adj")
    if not word and not any(p.kind == "at" for p in parts):
        raise _No
    if question:
        s.put("will", "aux", will)
        s.put(subject, "who", sp)
        index = s.put("be", "be", will)
    else:
        s.put(subject, "who", sp)
        index = s.put("won't be" if neg else "will be", "be", will)
    s.trap("will", "missing_be", index, "После will здесь нужен be: will be. Связка to be в английском не пропадает.")
    s.trap(BE[person] if not question else "do", "tense", index, "Это ещё впереди, поэтому will be.")
    if word:
        s.put(word.en, "what", word)
    _finish(s, parts, subject, person)
    return s


def _the(part: Part) -> str:
    return "the " + part.bare if part.det == "a" and part.bare else _own(part.en, 0, "I")


def _lets(s, parts, wh, _please) -> _Sentence:
    """«Давай поиграем», «ойнайық» → Let's play."""
    word = _take(parts, "lets")
    verb = _take(parts, "verb") or _take(parts, "inf")
    if wh or verb is None or verb.kind == "verb" and (3 not in verb.item.person or verb.item.tense not in ("fut", "lets", "now", "pres")):
        raise _No
    s.end = "."
    s.put("let's", "aux", word)
    s.trap("we", "literal_translation", 0, "Когда предлагаем что-то сделать вместе, начинаем с let's.")
    index = s.put(verb.en, "action", verb)
    s.trap("to " + verb.en, "other", index, f"После let's глагол идёт без to: let's {verb.en}.")
    things = [p for p in parts if p.kind in ("np", "activity", "lang")]
    if len(things) > 1:
        raise _No
    for thing in things:
        parts.remove(thing)
        flags, noun = verb.item.flags, thing.item.alt if thing.item else ""
        if thing.kind == "activity" and "act" not in flags or thing.kind == "np" and not (
                "obj" in flags and "acc" in thing.case or "act" in flags and "bare" in thing.case and thing.det in ("u", "pl")):
            raise _No
        if thing.kind == "np" and verb.en in SENSE and noun not in SENSE[verb.en]:
            raise _No
        s.put(_own(thing.en, 3, "we"), "what", thing)
    if any(p.kind == "to" for p in parts) and "to" not in verb.item.flags:
        raise _No
    _finish(s, parts, "we", 3)
    return s


def _order(s, parts, wh, please) -> _Sentence:
    """«Открой окно, пожалуйста», «помоги мне»."""
    word = _take(parts, "order")
    if wh or len(parts) > 2:
        raise _No
    s.end = "."
    index = s.put(word.en, "action", word)
    s.trap("you " + word.en, "other", index, f"Просьба начинается сразу с глагола: {word.en}…")
    s.trap("to " + word.en, "other", index, f"Просьба начинается сразу с глагола, без to: {word.en}…")
    whom = _take(parts, "object")
    thing = _take(parts, "np")
    single = word.en in ("wait", "look", "listen", "sit down", "come", "speak slowly", "be quiet", "repeat")
    needs = word.en in ("open", "close", "wait for", "listen to", "help", "call", "show", "bring", "read", "write")
    if parts or single and (whom or thing) or needs and not (whom or thing) or word.en in ("help", "wait for", "call") and whom and thing:
        raise _No
    if thing and (not thing.case & {"acc", "bare"} and not (word.en in ("help", "call") and "dat" in thing.case) or word.en in SENSE and thing.item.alt not in SENSE[word.en]):
        raise _No
    if whom:
        s.put(whom.en, "what", whom)
    if thing:
        s.put(_the(thing) if word.en in ("open", "close", "read") else _own(thing.en, 1, "you"), "what", thing)
    if please:
        s.put("please", "how", please)
    if len(s.en) < 2:
        s.put("please", "how")
    return s


def _give_me(s, parts, wh, please) -> _Sentence:
    """«Дай мне ручку» → Can I have a pen, please?"""
    word = _take(parts, "giveme")
    if wh or len(parts) != 1 or parts[0].kind != "np" or not parts[0].case & {"acc", "gen"} or parts[0].item and "person" in parts[0].item.flags:
        raise _No
    thing = parts[0]
    s.end = "?"
    s.put("can", "aux")
    s.put("I", "who")
    index = s.put("have", "action", word)
    s.trap("give me", "literal_translation", index, "Give me звучит как приказ. Вежливо просим так: Can I have…?")
    index = s.put(_own(thing.en, 1, "you"), "what", thing)
    _object_trap(s, index, thing)
    s.put("please", "how", please)
    return s


def _price(s, parts, wh, _please) -> _Sentence:
    word = _take(parts, "price")
    if wh or len(parts) != 1 or parts[0].kind != "np" or "nom" not in parts[0].case:
        raise _No
    thing = parts[0]
    be = "are" if thing.person == 5 else "is"
    s.end = "?"
    s.put("how much", "how", word)
    s.trap("how many", "vocabulary", 0, "О цене спрашиваем how much. How many — про количество предметов.")
    index = s.put(be, "be")
    s.trap("is" if be == "are" else "are", "other", index, f"Здесь нужен {be}.")
    s.put(_the(thing) if thing.det != "u" or thing.owner is not None or thing.en.startswith("this") else "the " + thing.en, "what", thing)
    return s


def _weather(s, parts, wh, _please) -> _Sentence:
    """«Погода хорошая», «ауа райы жақсы»."""
    sky, was = _take(parts, "sky"), _take(parts, "was")
    if wh and wh.en == "what" and not was and all(p.kind == "time" and not p.item.tense for p in parts):  # «какая сегодня погода?»
        s.end = "?"
        s.put("what", "what", wh)
        index = s.put("is", "be")
        s.put("the weather", "who", sky)
        s.put("like", "how")
        s.trap("how", "literal_translation", 0, "О погоде спрашиваем: what is the weather like? Либо how is the weather, но без like.")
        s.trap("does", "question_form", index, "Like здесь не глагол, поэтому вопрос с is.")
        _finish(s, parts)
        return s
    word = _take(parts, "adj") or _take(parts, "weather")
    past = was or any(p.kind == "time" and p.item.tense == "past" for p in parts)
    if wh or word is None or any(p.kind == "time" and p.item.tense == "fut" for p in parts):
        raise _No
    s.end = "?" if s.end == "?" else "."
    _be_sentence(s, "the weather", 2, sky, past, False, s.end == "?")
    s.trap("weather", "articles", 1 if s.end == "?" else 0, "Говорим о погоде здесь и сейчас, поэтому с the: the weather.")
    s.put(word.en, "what", word)
    _finish(s, parts)
    return s


def _day(s, parts, wh, _please) -> _Sentence:
    """«Сегодня понедельник», «сейчас зима», «завтра мой день рождения»."""
    day, was, will, time = (_take(parts, k) for k in ("day", "was", "will", "time"))
    if wh and wh.en == "when" and day.item.det == "birthday" and not time and not was:
        owner = _take(parts, "owner")
        holder = next((p for p in parts if p.kind == "np" and p.case & {"gen"}), None)
        if owner:
            whose = ("her" if owner.en == "she" else POSS[owner.person]) if owner.en in (*SUBJ, "she") else owner.en + "'s"
        elif holder:
            parts.remove(holder)
            owner, whose = holder, holder.en + "'s"
        else:
            whose = day.item.alt or (POSS[day.item.owner] if day.item.owner in (0, 1) else "")
        if parts or not whose:
            raise _No
        s.end = "?"
        s.put("when", "when", wh)
        index = s.put("is", "be")
        s.trap("does", "question_form", index, "Глагола действия здесь нет, поэтому вопрос строим с is.")
        s.trap("are", "other", index, "Birthday — это it, поэтому is.")
        s.put(f"{whose} birthday", "who", [day, owner] if owner else day)
        return s
    if wh or time and not (day.item.det == "birthday" and time.en.startswith("in ")) and time.en not in ("today", "yesterday", "tomorrow", "now", "the day after tomorrow", *(
            f"on {d}" for d in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"))):
        raise _No
    past = time is not None and time.en == "yesterday" or bool(was)
    be = "was" if past else "is"
    kind = day.item.det
    if kind == "birthday":
        owner = _take(parts, "owner")
        holder = next((p for p in parts if p.kind == "np" and p.case & {"gen"}), None)
        if owner:
            whose = ("her" if owner.en == "she" else POSS[owner.person]) if owner.en in (*SUBJ, "she") else owner.en + "'s"
        elif holder:
            parts.remove(holder)
            owner, whose = holder, holder.en + "'s"
        elif day.item.alt or day.item.owner in (0, 1):
            whose = day.item.alt or POSS[day.item.owner]
        else:
            raise _No
        if parts or not time or time.en == "now":
            raise _No
        index = s.put(f"{whose} birthday", "who", [day, owner] if owner else day)
        s.trap("I have a birthday", "literal_translation", index, f"«День рождения» — это он, а не «у меня»: {whose} birthday is …")
        s.put(be, "be", was or will)
        s.put(time.en, "when", time)
        s.trap("are", "other", 1, f"Birthday — это it, поэтому {be}.")
        return s
    if parts or not time:
        raise _No
    if kind == "season":
        s.put("it", "who")
        s.put(be, "be", was)
        s.trap("has", "other", 1, f"О времени года говорим через it is: it {be} {day.en}.")
        index = s.put(day.en, "what", day)
        s.trap("in " + day.en, "prepositions", index, f"In {day.en} отвечает на вопрос «когда?», а здесь называем время года.")
        s.put(time.en, "when", time)
        return s
    if time.en == "now" or time.en.startswith("on "):
        raise _No
    s.put(time.en, "when", time)
    s.put(be, "be", was or will)
    s.trap("are", "other", 1, f"{time.en.capitalize()} — это один день, поэтому {be}.")
    index = s.put(day.en, "what", day)
    if day.en.startswith("a "):
        s.trap(day.en[2:], "articles", index, f"Нужен артикль: {day.en}.")
    else:
        s.trap("on " + day.en, "prepositions", index, f"On {day.en} отвечает на вопрос «когда?». Здесь просто называем день.")
    return s


_WHOM = {"I": "me", "you": "you", "he": "him", "she": "her", "we": "us", "they": "them"}


def _compare(s, parts, question, wh, bad) -> _Sentence:
    """«Мой брат старше меня», «ағам менен үлкен»."""
    word, than = _take(parts, "cmp") or _take(parts, "adj") or _take(parts, "state"), _take(parts, "than")
    if wh or bad or word is None:
        raise _No
    if than:
        after = [p for p in parts if p.src[0] > than.src[0] and p.kind in ("np", "pron")]
    else:
        after = [p for p in parts if p.kind == "object" and "dat" not in p.case or p.kind == "np" and p.case & {"gen", "abl"} and "nom" not in p.case]
    if len(after) != 1:
        raise _No
    other = after[0]
    parts.remove(other)
    persons = word.item.person or None
    subject, person, sp = _subject(parts, persons, True)
    text = word.en
    if word.kind != "cmp":
        human = sp is None or sp.kind == "pron" or sp.item and "person" in sp.item.flags
        text = {"big": "older", "small": "younger", "older": "older", "younger": "younger"}.get(word.en, "") if human else ""
        text = text or next((en for base, en, _ in _lines(lx.COMPARATIVES) if base == word.en), "")
        if not text:
            raise _No
    if text in ("smaller", "bigger") and sp and sp.item and "person" in sp.item.flags and sp.item.en not in _ANIMALS:
        text = "younger" if text == "smaller" else "older"
    _be_sentence(s, subject, person, sp, False, False, question)
    index = s.put(text, "what", word)
    if text.startswith("more "):
        s.trap(text[5:], "other", index, f"Для сравнения длинных слов нужен more: {text}.")
    else:
        s.trap("more " + text, "other", index, f"{text.capitalize()} уже сравнивает, more перед ним не нужен.")
    whom = _WHOM.get(other.en, _the(other) if other.det == "a" and other.num == "sg" else other.en)
    index = s.put("than " + whom, "what", [other, than] if than else other)
    s.trap("then " + whom, "vocabulary", index, "«Чем» — than. Then значит «потом».")
    s.traps = [t for t in s.traps if t[1] != "other" or t[0] not in ("is", "are", "am")]
    _finish(s, parts)
    return s


def _it_is(s, parts, question, wh, neg, pre) -> _Sentence:
    """«Это очень интересно», «учить английский» не разбираем."""
    word, this, was = _take(parts, "itis"), _take(parts, "this"), _take(parts, "was")
    if wh or not this or parts or pre and pre.en != "really":
        raise _No
    index = _be_sentence(s, "it", 2, this, was, neg, question)
    s.traps.clear()
    be = s.en[index][0]
    s.trap("it's is" if not neg and not question else "do", "missing_be", index, f"Нужна одна связка: it {be} {word.en}.")
    s.put(("very " if pre else "") + word.en, "what", [word] + ([pre] if pre else []))
    s.trap("interested" if word.en == "interesting" else word.en + "ly" if word.en in ("easy", "beautiful") else "a " + word.en, "vocabulary",
           len(s.en) - 1, f"Какое оно? — {word.en}.")
    return s


def _never_been(s, parts, bad, pre) -> _Sentence:
    """«Я никогда не был в Лондоне» → I have never been to London."""
    was, place = _take(parts, "was"), _take(parts, "at")
    if bad:
        raise _No
    subject, person, sp = _subject(parts, was.item.person)
    have = "has" if person == 2 else "have"
    s.put(subject, "who", sp)
    s.put(have, "aux", was)
    s.put("never", "how", pre)
    index = s.put("been", "action", was)
    s.trap("was", "tense", index, "За всю жизнь ни разу — это have never been, а не was.")
    where = re.sub(r"^(in|at|by) ", "to ", place.en)
    index = s.put(where, "where", place)
    if where != place.en:
        s.trap(place.en, "prepositions", index, f"После been говорим to: been {where}.")
    _finish(s, parts)
    return s


def _there(s, parts, question, wh, neg) -> _Sentence:
    """«В комнате есть стол», «на столе лежит книга»."""
    sources = [p for p in (_take(parts, "ex"), _take(parts, "nex")) if p]
    neg = neg or any(p.kind == "nex" for p in sources)
    things = [p for p in parts if p.kind == "np"]
    if wh or len(things) != 1:
        raise _No
    thing = things[0]
    if thing.owner is not None or not thing.case & ({"gen", "bare"} if neg else {"nom", "gen"} if re.match(r"\w+ ", thing.en) and thing.num == "pl" else {"nom"}):
        raise _No
    parts.remove(thing)
    en = thing.en.replace("{own} ", "a ")
    if thing.det == "kin" and thing.item:
        en = thing.item.pl if thing.num == "pl" and thing.en == thing.item.pl else thing.en.replace("my ", "", 1) if thing.num == "pl" else _a(thing.item.alt)
    be = "are" if thing.num == "pl" else "is"
    if question:
        s.put(f"{be} there", "be", sources)
        s.trap(f"there {be}", "question_form", 0, f"В вопросе {be} ставим вперёд: {be} there…?")
    else:
        s.put(f"there {be}" + (" no" if neg else ""), "be", sources)
        s.trap("it has", "literal_translation", 0, f"«Где-то что-то есть» — there {be}. It has значит «у него есть».")
        if neg:
            en = thing.bare or en
    index = s.put(en, "what", thing)
    if not neg:
        _object_trap(s, index, replace(thing, en=en, bare=en.split(" ", 1)[1] if en.startswith(("a ", "an ")) else ""))
    _finish(s, parts, "I", 0)
    return s


def _impersonal(s, parts, question, wh, neg, pre, time_tense) -> _Sentence:
    if wh:
        raise _No
    who = _take(parts, "dative")
    if who is None:
        named = [p for p in parts if p.kind == "np" and "dat" in p.case and "nom" not in p.case]
        if len(named) != 1:
            raise _No
        who = named[0]
        parts.remove(who)
    subject, person = who.en, who.person
    feeling = _take(parts, "feeling")
    if feeling:
        was = _take(parts, "was")
        if pre and pre.en != "really":
            raise _No
        _be_sentence(s, subject, person, who, was or time_tense == "past", neg, question)
        s.put(("very " if pre else "") + feeling.en, "how", [feeling] + ([pre] if pre else []))
        s.traps.insert(0, ("has" if person == 2 else "have", "literal_translation", None if question else 1,
                           f"«Мне {'…'}» по-английски — {subject} {BE[person]}, без have."))
        _finish(s, parts)
        return s
    likes, need = _take(parts, "likes"), _take(parts, "need")
    if likes:
        verb = Item("verb", "like", person=(person,), tense="past" if likes.item.tense == "past" else "pres",
                    neg=likes.item.neg, flags=frozenset({"obj", "inf", "st"}))
        source = likes
    elif need:
        verb = Item("verb", "", person=(person,), tense="pres", modal="have to", flags=frozenset({"inf"}))
        source = need
    else:
        raise _No
    parts.append(Part("verb", verb.en, source.src, verb))
    return _predicate(s, parts, question, None, neg, pre, "", subject, person, who)


SUBJ_OF = {"me": ("I", 0), "you": ("you", 1), "him": ("he", 2), "her": ("she", 2), "us": ("we", 3), "them": ("they", 5)}


def _nobody_named(parts, verb) -> bool:
    if not verb or verb.item.en not in ("give", "buy", "send", "bring") or verb.item.tense != "past" or 5 not in verb.item.person:
        return False
    if any(p.kind == "pron" or p.kind == "np" and "nom" in p.case and p.item and "person" in p.item.flags for p in parts):
        return False
    whom = [p for p in parts if p.kind == "object" and "dat" in p.case or p.kind == "np" and p.case and p.case <= {"dat"} and p.item and "person" in p.item.flags]
    return len(whom) == 1


def _action(s, parts, question, wh, neg, pre, time_tense) -> _Sentence:
    verb = next((p for p in parts if p.kind == "verb"), None)
    head = verb or next(p for p in parts if p.kind in ("modal", "will"))
    if wh and wh.en == "who" and not any(p.kind == "pron" for p in parts):
        raise _No
    if _nobody_named(parts, verb):  # «мне подарили котёнка»: кто подарил, не сказано
        whom = next(p for p in parts if p.case and p.case <= {"dat"} or p.kind == "object" and "dat" in p.case)
        parts.remove(whom)
        subject, person = SUBJ_OF.get(whom.en, (whom.en, whom.person))
        got = Part("verb", "get", verb.src, replace(verb.item, en="get", person=(person,), flags=frozenset({"obj"})))
        parts[:] = [got if p is verb else replace(p, en=p.en.replace("{own} ", ""), bare="") if p.kind == "np" and p.det == "own" and p.owner is None else p
                    for p in parts]
        s = _predicate(s, parts, question, wh, neg, pre, time_tense, subject.replace("{own}", "my"), person, whom)
        s.traps.insert(0, ("me" if subject == "I" else "was gave", "literal_translation", 0 if subject == "I" else None,
                           f"Кто подарил или купил, не сказано. По-английски говорим от того, кто получил: {subject.replace('{own}', 'my')} got…"))
        return s
    # «брат смотрит фильм»: казахское «ол» и русские 3-е лица
    subject, person, sp = _subject(parts, head.item.person if head.item else None, bool(verb and "thing" in verb.item.flags))
    if verb and "thing" in verb.item.flags and (not sp or not sp.item or sp.item.det == "own"):
        raise _No
    return _predicate(s, parts, question, wh, neg, pre, time_tense, subject, person, sp)


def final_work(inf: Part | None, item: Item) -> bool:
    return (inf.item.en if inf else item.en) == "work"


def _predicate(s, parts, question, wh, neg, pre, time_tense, subject, person, sp) -> _Sentence:
    verb, modal, will = (_take(parts, k) for k in ("verb", "modal", "will"))
    inf = _take(parts, "inf")
    sources = [p for p in (modal, will, verb, inf) if p]
    base = verb or inf
    if base is None or modal and verb or will and verb:
        raise _No
    item = verb.item if verb else replace(inf.item, tense="pres")
    neg = neg or item.neg
    modal_en = modal.en if modal else item.modal
    tense = {"now": "prog"}.get(item.tense, item.tense) or "pres"
    main, flags = item.en, item.flags
    if will:
        tense = "fut"
    if verb and inf:  # «люблю играть», «хочу пойти»
        if "inf" not in item.flags and item.en != "let":
            raise _No
        main = f"{item.en} to {inf.en}" if item.en else inf.en
        flags = inf.item.flags
    elif not verb and not modal and not will:
        raise _No
    if item.en == "tell" and inf and verb:  # «мама сказала мне убрать комнату»
        whom = next((p for p in parts if p.kind == "object" and "dat" in p.case), None)
        if not whom:
            raise _No
        parts.remove(whom)
        sources.append(whom)
        main = f"tell {whom.en} to {inf.en}"
        whose = {"me": "my", "him": "his", "us": "our", "them": "their"}.get(whom.en, "her" if whom.en == "her" else "your")
        parts[:] = [replace(p, en=p.en.replace("{own}", whose)) for p in parts]
    if item.en == "let" and verb:  # «мама не разрешает мне играть»
        whom = next((p for p in parts if p.kind == "object" and "dat" in p.case), None)
        if not whom or not inf:
            raise _No
        parts.remove(whom)
        sources.append(whom)
        main = f"let {whom.en} {inf.en}"
    if modal_en == "want":
        main = "want to " + main
        modal_en = None
        flags = flags | {"st"}
    if modal_en == "have to":
        main = "have to " + main
        modal_en = None
        flags = flags | {"st"}
    if wh and wh.en == "where" and "kk_go" in item.flags and tense == "pres" and time_tense != "pres":
        tense = "prog"  # «сен қайда барасың?» — куда идёшь сейчас
    if tense == "pres" and time_tense == "fut" and not modal_en and "st" not in item.flags:
        tense = "fut"
    if tense in ("pres",) and time_tense == "prog" and not modal_en and "st" not in item.flags | flags and not inf:
        tense = "prog"
    if time_tense == "past" and tense != "past" or time_tense in ("fut", "prog", "pres") and tense == "past":
        if not (time_tense == "pres" and tense == "past"):
            raise _No
    if tense == "pres" and any(p.kind == "time" and p.en == "today" for p in parts) and not modal_en and not inf and not pre and not (
            {"st"} & (set(item.flags) | set(flags))):
        tense = "prog"  # «мама сегодня не работает» — это про сейчас, а не про обычный день
    if main == "love" and neg or main.startswith("love to") and neg:
        main = main.replace("love", "like", 1)  # «не люблю» — don't like
    if pre and pre.en in ("already", "yet"):
        if pre.en == "yet":
            neg = True
        if tense == "past":
            tense = "perf"
        elif tense != "pres" or pre.en == "yet" and question:
            raise _No
    if main == "go out" and any(p.kind == "to" for p in parts):
        main = "go"  # «выйти на улицу» — go outside
    if main == "forget" and any(p.kind == "at" for p in parts):
        main = "leave"  # забыл дома — left at home
    if main == "live" and not any(p.kind in ("at", "how") for p in parts) and not wh:
        raise _No  # казахское «ерте тұрамын» — встаю, а не живу
    if main == "get up" and any(p.kind == "at" for p in parts):
        s.penalty += 1
    if pre and pre.en in ("always", "often", "sometimes", "usually", "never") and tense == "prog":
        tense = "pres"
    if tense == "prog" and "now" in item.flags and time_tense == "pres":
        tense = "pres"

    # --- кому: «подарила мне рюкзак» ---
    to_whom = None
    if "give" in flags:
        whom = [p for p in parts if p.kind == "object" and "dat" in p.case or p.kind == "np" and p.case and p.case <= {"dat"} and p.item
                and "person" in p.item.flags]
        if len(whom) == 1 and len([p for p in parts if p.kind == "np"]) >= 1 + (whom[0].kind == "np"):
            to_whom = whom[0]
            parts.remove(to_whom)
    if final_work(inf, item) and any(p.kind == "np" and p.case == {"prof"} for p in parts):  # «работает врачом»
        job = next(p for p in parts if p.kind == "np" and p.case == {"prof"})
        parts.remove(job)
        parts.append(Part("how", "as " + _a(job.item.en), job.src))
    # --- дополнение ---
    final_verb = inf.item.en if inf else item.en
    objects = [p for p in parts if p.kind in ("np", "object", "activity", "lang")]
    if len(objects) > 1:
        raise _No
    obj = objects[0] if objects else None
    if obj:
        parts.remove(obj)
        if obj.kind == "activity":
            if "act" not in flags or (inf.item.en if inf else item.en) == "ride" and not re.match(r"a (bike|horse|scooter)", obj.en):
                raise _No
            if (inf.item.en if inf else item.en) == "play" and obj.en.startswith(("a bike", "a horse", "a scooter")):
                raise _No
        elif obj.kind == "lang":
            if "lang" not in flags:
                raise _No
        else:
            wanted = "dat" if "dat" in flags else "gen" if "gen" in flags else "acc"
            if wanted == "gen" and "abl" in obj.case:  # казахское «иттен қорқамын»
                wanted = "abl"
            if "prof" in flags:
                if obj.kind != "np" or not obj.item or "person" not in obj.item.flags or not obj.case & {"prof", "bare"}:
                    raise _No
                obj = replace(obj, en=_a(obj.item.en), bare=obj.item.en, case=frozenset({"acc"}))
                flags = flags | {"obj"}
            if "act" in flags and obj.kind == "np" and "bare" in obj.case:  # казахское «футбол ойнаймын»
                if obj.en in ("guitar", "piano", "dombra") or obj.bare in ("guitar", "piano", "dombra"):
                    obj = replace(obj, en="the " + (obj.bare or obj.en), bare="", kind="activity")
                elif obj.det == "a":
                    raise _No
            elif "obj" not in flags:
                raise _No
            elif obj.case and wanted not in obj.case and not (
                    (neg or final_verb in ("eat", "drink")) and "gen" in obj.case) and not (
                    item.en == "like" and "nom" in obj.case):
                raise _No
            elif not obj.case and wanted == "dat":
                raise _No
    final = inf.item.en if inf else item.en
    if obj and obj.kind == "np" and obj.item and obj.det == "a" and obj.num == "sg" and obj.owner is None and (
            final in ("love", "like", "hate") and obj.bare or "bare" in obj.case and main.startswith(("love to", "like to"))):
        if "bare" in obj.case:
            obj = replace(obj, en=obj.en.split(" ", 1)[1].replace(obj.item.alt, obj.item.pl), num="pl", bare="")
        else:
            bare = obj.bare
            if bare:  # «этот фильм» уже с определением
                obj = replace(obj, en=("the " if final == "like" else "my ") + bare)
    if obj and obj.kind == "np" and obj.det == "a" and obj.owner is None and obj.bare and (final == "find" and neg or final in ("lose", "forget", "break", "leave", "drop") and obj.bare.split()[-1] not in ("match", "game")) or (
            obj and obj.kind == "np" and main in ("leave", "lose") and obj.owner is None and obj.num == "pl"):
        obj = replace(obj, en="my " + (obj.bare or obj.en) if person == 0 else "{own} " + (obj.bare or obj.en), bare=obj.bare or obj.en)  # потерял — свой
    if to_whom and obj and obj.det == "own" and obj.owner is None:
        obj = replace(obj, en=obj.en.replace("{own} ", ""), bare="")  # «дал нам домашку»
    if obj and obj.kind == "np" and obj.det == "a" and obj.owner is None and obj.bare and obj.num == "sg" and not (obj.item and obj.item.en != obj.bare) and final in (
            "understand", "know", "win", "lose", "solve", "repeat", "finish"):
        obj = replace(obj, en="the " + obj.bare)
    if obj and final in SENSE and (obj.kind == "object" and final != "listen to" or obj.kind == "np" and obj.item and obj.item.alt not in SENSE[final]):
        raise _No
    if final == "read" and not obj:
        s.penalty = 1
    if final == "do" and obj and obj.det != "own":
        raise _No
    if final in ("be", "love", "like", "hate", "see", "buy", "learn", "help", "meet", "clean", "wash", "lose", "find", "give", "show", "send", "bring",
                 "take", "open", "close", "wear", "break", "invite", "get", "wait for", "collect", "leave") and not obj and not (
            wh and wh.en in ("what", "who")):
        raise _No
    if final == "learn" and obj and obj.kind == "np" and obj.det in ("own",) and obj.en.endswith("homework"):
        raise _No
    if wh and wh.en in ("what", "who") and obj:
        raise _No
    if final == "learn" and obj and obj.item and obj.item.alt in ("dombra", "guitar", "piano"):
        main, obj = main + " to play", replace(obj, en="the " + obj.item.alt, bare="")
    if main in ("lose at", "win at") and not obj:
        main = main.split()[0]  # «мы проиграли» — we lost
    # --- куда или где ---
    for p in list(parts):
        if p.kind == "at" and "at" not in flags and any(q.kind == "to" and q.src == p.src for q in parts):
            parts.remove(p)
    if any(p.kind == "to" for p in parts) and "to" not in flags or any(p.kind == "at" for p in parts) and not flags & {"at", "obj"}:
        raise _No
    if final == "work" and subject == "I" and not parts and False:
        raise _No

    last = None
    if wh and wh.en == "who with":  # «с кем ты живёшь?» — who … with?
        wh, last = replace(wh, en="who"), wh
    # --- глагол ---
    yet = pre if pre and pre.en == "yet" else None
    third = person == 2
    be = BE[person]
    have = "has" if third else "have"
    aux = {"past": "did", "fut": "will", "prog": be, "perf": have}.get(tense) or ("does" if third else "do")
    if modal_en in ("can", "may"):
        aux = "could" if tense == "past" else "can"
    if question and main.startswith("be "):
        raise _No
    if wh and wh.en == "what" and main == "do" and tense == "pres" and time_tense != "pres":
        tense, aux = "prog", be  # «Что ты делаешь?» — прямо сейчас
    if question:
        if wh:
            s.put(wh.en, {"where": "where", "when": "when", "what time": "when", "what": "what", "who": "what"}.get(wh.en, "how"), wh)
        if neg:
            if pre and pre.en == "never" or aux not in ("do", "does", "did", "can", "will") or pre:
                raise _No
            aux = {"can": "can't", "will": "won't"}.get(aux, aux + "n't")
        aux_index = s.put(aux, "be" if tense == "prog" else "aux")
        s.put(subject, "who", sp)
        if pre:
            s.put(pre.en, "how", pre)
        index = s.put(_ing(main) if tense == "prog" else _done(main) if tense == "perf" else main, "action", sources)
        if tense == "perf":
            s.trap("did", "tense", aux_index, f"«Уже» — это {aux} и третья форма: {aux} {subject} already {_done(main)}.")
            s.trap(main, "tense", index, f"После {aux} нужна третья форма: {_done(main)}.")
        if tense == "prog":
            s.trap("do" if aux != "is" else "does", "question_form", aux_index, f"Действие идёт сейчас: {aux} {subject} … -ing?")
        if aux in ("do", "does"):
            other = "does" if aux == "do" else "do"
            s.trap(other, "question_form", aux_index, f"С {subject} вопрос начинаем с {aux}.")
        if aux in ("can", "could"):
            s.trap("may to" if subject == "I" else "do", "question_form", aux_index, f"Вопрос с can начинается с самого can: can {subject}…?")
            s.trap("to " + main, "other", index, f"После can глагол идёт без to: {main}.")
        if aux == "will":
            s.trap("do", "question_form", aux_index, "Спрашиваем о будущем, поэтому will.")
        if aux == "did":
            s.trap(_past(main), "tense", index, f"Прошлое уже показал did, поэтому глагол простой: {main}.")
        if aux == "does":
            s.trap(_s(main), "third_person_s", index, f"Окончание -s уже забрал does: {main}.")
    elif tense == "perf":
        s.put(subject, "who", sp)
        done = _done(main)
        aux_index = s.put(have + "n't" if neg else f"{have} already", "aux", None if neg else pre)
        index = s.put(done, "action", sources)
        wrong = _past(main) if _past(main) != done else main
        s.trap(wrong, "tense", index, f"После {have} нужна третья форма: {done}.")
        s.trap("didn't" if neg else "already", "tense", aux_index, f"{'«Ещё не»' if neg else '«Уже»'} — это {have} и третья форма: {done}.")
    else:
        s.put(subject, "who", sp)
        late, pre = (pre, None) if pre and pre.en == "yet" else (None, pre)
        frequency = pre and pre.en != "really"
        if pre and pre.en == "never":
            neg = False
        if pre and pre.en == "really" and main.split()[0] not in ("love", "like", "want"):
            raise _No
        if neg:
            text = {"prog": f"{be} not {_ing(main)}", "fut": f"won't {main}"}.get(tense) or f"{aux}n't {main}"
            if modal_en in ("can", "may"):
                text = "can't " + main if aux == "can" else "couldn't " + main
        elif modal_en in ("can", "may") or tense == "fut":
            text = f"{aux} {main}"
        elif tense == "prog":
            text = f"{be} {_ing(main)}"
        elif tense == "past":
            text = _past(main)
        else:
            text = _s(main) if third else main
        if main.startswith("be ") and tense in ("pres", "past", "prog"):
            be = (BE_PAST if tense == "past" else BE)[person]
            text = be + (" not" if neg else "") + main[2:]
        if pre and (frequency or not neg):
            if tense in ("fut", "prog") or modal_en:
                raise _No
            s.put(pre.en, "how", pre)
        elif pre:  # «очень не люблю»
            raise _No
        index = s.put(text, "action", sources)
        _verb_trap(s, index, text, main, tense, neg, third, subject, time_tense, modal_en)

    if to_whom:
        en = _own(to_whom.en, person, subject)
        index = s.put(en, "what", to_whom)
        s.trap("to " + en, "prepositions", index, f"Кому — сразу после глагола и без to: {_past(main) if tense == 'past' else main} {en}.")
        s.traps.sort(key=lambda t: t[1] != "prepositions")
    if obj:
        en = _own(obj.en, person, subject)
        index = s.put(en, "what", obj)
        obj.en = en
        _object_trap(s, index, obj)
        if final == "help":
            s.trap("to " + en, "prepositions", index, f"Помогать кому? — без to: help {en}.")
    _finish(s, parts, subject, person)
    if last:
        s.put("with", "how", last)
    if neg and yet and not question:
        s.put("yet", "when", yet)
    if not s.traps and tense == "pres" and not question and not neg:
        wrong = _s(main) if not third else main
        s.trap(wrong, "third_person_s", s.en.index((text, "action")), f"Окончание -s нужно только с he, she, it. С {subject}: {text}.")
    return s


def _verb_trap(s, index, text, main, tense, neg, third, subject, time_tense, modal) -> None:
    if main.startswith("be ") and tense != "fut":
        s.trap(main[3:], "missing_be", index, f"Нужна связка to be: {text}. По-русски её не слышно, поэтому её легко пропустить.")
    elif neg:
        s.trap("not " + main, "literal_translation", index,
               f"По-русски «не» ставят прямо перед глаголом, а в английском нужен помощник: {text}.")
    elif modal == "can":
        s.trap("can to " + main, "other", index, "После can глагол идёт сразу, без to.")
    elif tense == "past":
        why = "Вчера — значит прошлое" if time_tense == "past" else "Это уже произошло"
        s.trap(main, "tense", index, f"{why}: {main} превращается в {text}.")
    elif tense == "fut":
        s.trap(main, "tense", index, f"Это будущее, поэтому нужен will: {text}.")
    elif tense == "prog":
        s.trap(_ing(main), "missing_be", index, f"Действие идёт сейчас: перед глаголом с -ing нужен to be — {text}.")
    elif third:
        s.trap(main, "third_person_s", index, f"Кто? {subject[0].upper() + subject[1:]} — значит, глагол с -s: {text}.")
    elif " to " in main:
        s.trap(main.replace(" to ", " ", 1), "other", index, f"Между двумя глаголами нужен to: {main}.")


def _state(s, parts, question, wh, neg, pre) -> _Sentence:
    was = _take(parts, "was")
    weather = _take(parts, "weather")
    this = _take(parts, "this")
    if pre and pre.en != "really":
        raise _No
    if weather:
        outside = [p for p in parts if p.kind == "at" and p.en == "outside"]
        if wh or this:
            raise _No
        when_past = any(p.kind == "time" and p.item.tense == "past" for p in parts)
        _be_sentence(s, "it", 2, None, was or when_past, neg, question)
        s.traps.clear()
        s.put(("very " if pre else "") + weather.en, "how", [weather] + ([pre] if pre else []))
        be = s.en[0 if question else 1][0]
        s.trap("have", "missing_be", 0 if question else 1, f"О погоде говорим через it и to be: it {be} {weather.en}.")
        _finish(s, parts)
        if len(outside) > 1:
            raise _No
        return s
    if this:
        things = [p for p in parts if p.kind == "np" and "nom" in p.case]
        if len(things) != 1 or wh:
            raise _No
        thing = things[0]
        parts.remove(thing)
        subject, person = ("these", 5) if thing.num == "pl" else ("this", 2)
        _be_sentence(s, subject, person, this, was, neg, question)
        index = s.put(_own(thing.en, 0, "I"), "what", thing)
        _object_trap(s, index, thing)
        _finish(s, parts)
        return s

    if sum(p.kind == "np" and p.det == "a" and p.owner is None and not (p.item and "person" in p.item.flags) for p in parts) > 1:
        raise _No
    persons = next((p.item.person for p in parts if p.item and p.item.person and p.kind in ("state", "from", "at", "np")), None)
    if was and was.item.person:
        persons = persons or was.item.person
    subject, person, sp = _subject(parts, persons, bool(wh) or any(p.kind in ("state", "adj", "at") for p in parts))
    state = _take(parts, "state") or _take(parts, "adj")
    favourite = "favourite" in subject
    role = [p for p in parts if p.kind == "np" and "nom" in p.case and (
        p.det == "a" or favourite or p.item and p.item.en == "teacher"
        or sp and (sp.kind == "pron" or sp.det == "name") and p.item and "person" in p.item.flags and p.owner is not None
        or p.det == "name" and sp and sp.owner is not None)]
    if state and role or len(role) > 1:
        raise _No
    past = was or any(p.kind == "time" and p.item.tense == "past" for p in parts)
    if any(p.kind == "time" and p.item.tense == "fut" for p in parts):
        raise _No
    if wh:
        if wh.en != "where" or state or role or any(p.kind in ("to", "at", "from") for p in parts):
            raise _No
        _be_sentence(s, subject, person, sp, past, neg, True, wh)
        _finish(s, parts)
        return s
    if not state and not role and not any(p.kind in ("at", "from") for p in parts):
        raise _No
    if any(p.kind == "to" for p in parts):
        raise _No
    _be_sentence(s, subject, person, sp, past, neg, question)
    if state:
        s.put(("very " if pre else "") + state.en, "what", [state] + ([pre] if pre else []))
    elif pre:
        raise _No
    if role:
        thing = role[0]
        parts.remove(thing)
        if thing.num == "sg" and person in (3, 5):
            raise _No
        if not (thing.item and "person" in thing.item.flags) and (
                not sp or sp.kind == "pron" or sp.item and "person" in sp.item.flags):
            raise _No
        if thing.item and thing.item.en == "teacher" and thing.owner is None:
            thing = replace(thing, en="a teacher", bare="teacher")
        index = s.put(thing.en, "what", thing)
        _object_trap(s, index, thing)
        s.traps.reverse()
    _finish(s, parts)
    return s


def _native(tokens: list[str], roles: dict[int, str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for i, token in enumerate(tokens):
        after = next((roles[k] for k in range(i, len(tokens)) if k in roles), None)
        before = out[-1][1] if out else None
        # «не» относится к следующему слову, казахское «ба/бе» — к предыдущему.
        role = roles.get(i) or (after or before if token == "не" else before or after) or "how"
        if out and out[-1][1] == role:
            out[-1] = (out[-1][0] + " " + token, role)
        else:
            out.append((token, role))
    return out


def language(text: str) -> str:
    """Язык по буквам и по тому, чьих слов больше."""
    if re.search("[әғқңөұүһі]", text.casefold()):
        return "kk"
    tokens = [fold(t) for t in normalize(text).split()]
    lex = lexicons()
    return "kk" if sum(t in lex["kk"].words for t in tokens) > sum(t in lex["ru"].words for t in tokens) else "ru"


_PREFIXES = ("про", "по", "при", "пре", "пере", "под", "вы", "до", "за", "на", "раз", "рас", "с", "от")


def _typo(typed: str, words: set[str]) -> str | None:
    """Одна опечатка в середине длинного слова, если подходит ровно одно слово словаря."""
    if len(typed) < 6:  # «водит» и «видит» — разные слова, а не опечатка
        return None
    found = set()
    for word in words:
        if abs(len(word) - len(typed)) > 1 or word[0] != typed[0] or word[-1] != typed[-1] or len(word) < 6:
            continue
        i = next((k for k, (a, b) in enumerate(zip(typed, word)) if a != b), min(len(typed), len(word)))
        if typed[i + 1:] == word[i:] or typed[i:] == word[i + 1:] or typed[i + 1:] == word[i + 1:] or (
                typed[i:i + 2] == word[i:i + 2][::-1] and typed[i + 2:] == word[i + 2:]):
            if i > 2 or typed[0] in "аеёиоуыэюяәіөүұ" or not typed.startswith(_PREFIXES):
                found.add(word)  # «проиграли» — не «поиграли»: другая приставка — другая мысль
    return found.pop() if len(found) == 1 else None


_LATIN = dict(zip("абвгдезийклмнопрстуфхцыэәғқңөұүһі", "a b v g d e z i i k l m n o p r s t u f kh ts y e a g k n o u u h i".split()))
_LATIN |= {"ж": "zh", "ч": "ch", "ш": "sh", "щ": "sh", "ю": "yu", "я": "ya", "ё": "yo", "ь": "", "ъ": ""}


def latin_name(name: str) -> str:
    return "".join(_LATIN.get(c, c) for c in name.casefold()).capitalize()


def _name_phrase(text: str) -> tuple[Result, str] | None:
    """«Меня зовут Айым», «Менің атым Айым»: имя пишем латиницей."""
    words = re.sub(r"[^\w\s-]", " ", text).split()
    low = [fold(w) for w in words]
    for lang, start in (("ru", ["меня", "зовут"]), ("ru", ["мое", "имя"]), ("kk", ["менин", "атым"]), ("kk", ["менин", "есимим"])):
        if low[:2] == start and len(words) == 3 and words[2].replace("-", "").isalpha():
            name = latin_name(words[2])
            return Result(
                [("my name", "who"), ("is", "be"), (name, "what")],
                [("me", "literal_translation", 0, "«Меня зовут» по-английски — my name is: «моё имя есть…»."),
                 ("are", "other", 1, "My name — это it, поэтому is.")],
                [(" ".join(words[:2]).casefold(), "who"), (words[2], "what")], "."), lang
    return None


def _owner_name(tokens: list[str], lex: Lexicon, cases: set[str]) -> tuple[str, list[int]] | None:
    """«моего брата» → my brother's."""
    for seq in _segments(tokens, lex):
        if len(seq) == 1 and seq[0][0].kind in ("object", "poss") and seq[0][0].en in ("him", "her", "them", "his", "their"):
            return {"him": "his", "them": "their"}.get(seq[0][0].en, seq[0][0].en), seq[0][1]
        try:
            parts = _group(seq)
        except _No:
            continue
        if len(parts) == 1 and parts[0].kind == "np" and parts[0].num == "sg" and parts[0].case & cases and parts[0].item and (
                "person" in parts[0].item.flags or parts[0].item.en in _ANIMALS):
            part = parts[0]
            who = "my " + part.bare if part.det == "a" and part.owner is None and part.bare else part.en
            return who + "'s", part.src
    return None


def _call_phrase(text: str) -> tuple[Result, str] | None:
    """«Моего брата зовут Арман», «Как зовут твою сестру?», «Итімнің аты Ақтөс»."""
    words = normalize(text).split()
    low = [fold(w) for w in words]
    for lang, word, cases in (("ru", "зовут", {"acc", "gen"}), ("kk", "аты", {"gen"})):
        if low.count(word) != 1:
            continue
        i = low.index(word)
        asks = lang == "ru" and "как" in low or lang == "kk" and low[-1] in ("ким", "калай")
        rest = [k for k in range(len(low)) if k != i and low[k] not in ("как", "ким", "калай")]
        name = None
        if not asks:
            if i != len(low) - 2 or not words[-1].replace("-", "").isalpha():
                continue
            name = rest.pop()
        owner = _owner_name([low[k] for k in rest], lexicons()[lang], cases) if rest else None
        if not owner:
            continue
        who = f"{owner[0]} name"
        native = [(" ".join(words[k] for k in rest), "who"), (words[i], "who")]
        if asks:
            return Result([("what", "what"), ("is", "be"), (who, "who")],
                          [("how", "literal_translation", 0, "По-русски «как зовут», а по-английски спрашивают «что за имя»: what is … name?"),
                           ("are", "other", 1, "Имя одно, поэтому is.")],
                          [(" ".join(words), "what")], "?"), lang
        bare = who.replace("'s name", " name")
        return Result([(who, "who"), ("is", "be"), (latin_name(words[name]), "what")],
                      [(bare if bare != who else "he name", "other", 0, f"Чьё имя? Нужно окончание ’s: {who}." if bare != who else f"Чьё имя? — {who}."),
                       ("are", "other", 1, "Имя одно, поэтому is.")],
                      [*native, (words[name], "what")], "."), lang
    return None


# «…, потому что …»: союз в тексте ученика → английский
_JOINS = {"ru": [("потому что", "because"), ("поэтому", "so"), ("когда", "when"), ("но", "but"), ("а", "but"), ("и", "and")],
          "kk": [("себебі", "because"), ("өйткені", "because"), ("сондықтан", "so"), ("бірақ", "but"), ("ал", "but"), ("және", "and")]}


def _joined(text: str, lang: str) -> Result | None:
    if text.rstrip().endswith("?"):
        return None
    words = normalize(text).split()
    low = [fold(w) for w in words]
    for join, en in _JOINS[lang]:
        key = [fold(w) for w in join.split()]
        for i in range(2 if en == "and" else 1, len(low) - 1):
            if low[i:i + len(key)] != key:
                continue
            start, rest = words[:i], words[i + len(key):]
            if en == "when" and low[i - 1] in ("люблю", "любит", "нравится"):
                start = [*start, "это"]  # «люблю, когда идёт снег» — love it when
            first, second = (_simple(" ".join(part), lang)[0] for part in (start, rest))
            if not first or not second or "?" in (first.end, second.end):
                continue
            tail, shift = list(second.en), len(first.en)
            things = [t for t, role in first.en if role == "what"]
            about_thing = things and not re.search(r"\b(?:" + "|".join(_KIN) + r")s?\b", " ".join(things)) and "doctor" not in things[0]
            if about_thing and words[i + len(key)].casefold() in ("он", "она", "ол") and tail[0][0] in ("he", "she") and tail[1][0] == "is":
                tail[0] = ("it", tail[0][1])  # «люблю футбол, потому что он интересный»
            traps = [first.traps[0]] if first.traps else []
            drop = en == "and" and tail[0] == first.en[0] and len(tail) > 1  # «проснулся и позавтракал»
            if drop:
                tail = tail[1:]
            for text_, category, index, why in second.traps:
                index = None if index is None else index - drop
                if index is None or index > 0:
                    traps.append((text_, category, None if index is None else index + shift, why))
                    break
            tail[0] = (f"{en} {tail[0][0]}", tail[0][1])
            if len(first.en) + len(tail) > 10:
                continue
            link = " ".join(words[i:i + len(key)])
            native = [*first.native, (f"{link} {second.native[0][0]}", second.native[0][1]), *second.native[1:]]
            return Result([*first.en, *tail], traps[:2], native, ".", True)
    return None


def parse(text: str) -> tuple[Result | None, str, list[str]]:
    """(фраза или None, язык, незнакомые слова)."""
    named = _name_phrase(text) or _call_phrase(text)
    if named:
        return named[0], named[1], []
    lang = language(text)
    result, lang, unknown = _simple(text, lang)
    if result is None:
        joined = _joined(text, lang)
        if joined:
            return joined, lang, []
        links = {w for join, _ in _JOINS[lang] for w in join.split()}
        unknown = [w for w in unknown if w not in links]
    return result, lang, unknown


def _simple(text: str, lang: str) -> tuple[Result | None, str, list[str]]:
    lex = lexicons()[lang]
    shown = normalize(text).split()
    tokens = [fold(t) for t in shown]
    if not tokens or len(tokens) > 14:
        return None, lang, []
    unknown = []
    for i, token in enumerate(tokens):
        if token in lex.words or token.isdigit() or token in _CLOCK_WORDS or token in (
                "сагат", "час", "часа", "часов", "утра", "вечера", "де", "те", "да", "та", "в"):
            continue
        fixed = _typo(token, lex.words)
        if fixed:
            tokens[i] = fixed
        else:
            unknown.append(shown[i])
    if unknown:
        return None, lang, unknown
    question = text.rstrip().endswith("?")
    best: tuple[tuple, Result] | None = None
    for seq in _segments(tokens, lex):
        try:
            s = _compose(_group(seq), question)
        except _No:
            continue
        if not 2 <= len(s.en) <= 7:
            continue
        # Меньше кусков — точнее: «на велосипеде» целиком лучше, чем по словам.
        score = (len(seq), s.penalty, len(s.en))
        if best is None or score < best[0]:
            traps = []
            for trap in s.traps:
                if trap[2] not in [t[2] for t in traps]:
                    traps.append(trap)
            best = score, Result(s.en, traps[:2], _native(shown, s.roles), s.end)
    return (best[1] if best else None), lang, []
