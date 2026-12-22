"""Поиск типичных ошибок по правилам — запасной вариант, когда LLM недоступен.

Ловит именно ошибки, которые идут от казахского и русского: пропуск to be, артикли,
-s в 3-м лице, вопросы без do/does, дословный перевод, предлоги, времена с yesterday.
Правила намеренно осторожные: лучше пропустить ошибку, чем «исправить» верную фразу.
"""

import re
from dataclasses import dataclass

TOKEN_RE = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*|\d+|[^\sA-Za-z\d]")
MAX_ERRORS = 2
# Дни, месяцы, языки и города пишем с большой буквы и в исправленной фразе.
PROPER_RE = re.compile(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|april|june|july|august|"
                       r"september|october|november|december|english|russian|kazakh|kazakhstan|almaty|astana|shymkent|london)\b")


@dataclass
class Found:
    category: str
    explanation: str


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.replace("’", "'"))


def detokenize(tokens: list[str]) -> str:
    out = ""
    for token in tokens:
        if out and not re.fullmatch(r"[.,!?;:)]", token):
            out += " "
        out += token
    out = re.sub(r"\bi\b", "I", out)
    out = PROPER_RE.sub(lambda m: m[0].capitalize(), out)
    return out[:1].upper() + out[1:]


def _low(tokens: list[str]) -> list[str]:
    return [t.lower() for t in tokens]


SUBJECT_PRONOUNS = {"i", "you", "we", "they", "he", "she", "it"}
THIRD = {"he", "she", "it"}
BE_FOR = {"i": "am", "you": "are", "we": "are", "they": "are", "he": "is", "she": "is", "it": "is"}
CLAUSE_START = {",", ".", "!", "?", "and", "but", "because", "so", "yes", "no", "sorry", "well", "oh",
                "ok", "okay", "then", "now", "today", "yesterday", "tomorrow", "please", "hi", "hello"}
ADVERBS = {"always", "never", "usually", "often", "sometimes", "also", "still", "just"}
NUMBER_WORDS = {"ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen"}
COMPLEMENTS = {
    "a", "an", "the", "from", "very", "so", "too", "happy", "sad", "hungry", "thirsty", "ready", "late",
    "tired", "fine", "good", "great", "ok", "okay", "sorry", "busy", "new", "here", "there", "at", "in",
    "student", "pupil", "teacher", "cold", "hot", "bored", "glad", "sure", "lost", "sick", "ill", "free",
    "tall", "nice", "tasty", "delicious", "beautiful", "interesting", "clear", "right",
} | NUMBER_WORDS
FAMILY = {"mother", "father", "mum", "mom", "dad", "sister", "brother", "friend", "teacher", "name"}
POSSESSIVES = {"my", "your", "his", "her", "our", "their"}
AUX = {"do", "does", "did", "is", "are", "am", "was", "were", "can", "could", "will", "would",
       "should", "have", "has", "may", "must", "'s", "'re", "'m", "don't", "doesn't", "didn't"}
BEFORE_BASE = {"does", "did", "do", "can", "could", "will", "would", "should", "must", "to", "let",
               "make", "help", "didn't", "don't", "doesn't", "not"}
BASE_VERBS = {
    "go", "like", "want", "work", "live", "play", "have", "do", "eat", "cost", "need", "know", "speak",
    "study", "read", "watch", "come", "take", "wear", "love", "get", "make", "say", "think", "look",
    "teach", "help", "drink", "sleep", "swim", "run", "walk", "write", "buy",
}
PAST = {
    "go": "went", "goes": "went", "eat": "ate", "see": "saw", "buy": "bought", "come": "came", "do": "did",
    "play": "played", "watch": "watched", "am": "was", "is": "was", "are": "were", "take": "took",
    "get": "got", "visit": "visited", "meet": "met", "have": "had", "miss": "missed", "lose": "lost",
    "forget": "forgot", "leave": "left", "wake": "woke", "sleep": "slept", "drink": "drank",
    "write": "wrote", "make": "made", "find": "found", "give": "gave", "say": "said", "tell": "told",
    "think": "thought", "run": "ran", "swim": "swam", "fly": "flew", "live": "lived", "like": "liked",
    "want": "wanted", "help": "helped", "walk": "walked", "arrive": "arrived", "study": "studied",
    "work": "worked", "forgets": "forgot", "misses": "missed",
}
PARTICIPLE_TO_PAST = {"seen": "saw", "been": "was", "done": "did", "gone": "went", "eaten": "ate",
                      "bought": "bought", "visited": "visited", "lost": "lost", "forgotten": "forgot"}
PLACES = {"shop", "station", "park", "cinema", "airport", "hospital", "bank", "museum", "library",
          "supermarket", "market", "cafe", "gym", "pool"}
OWN = {"passport", "ticket", "boarding"}
COUNTABLE = {
    "sandwich", "cheeseburger", "burger", "hamburger", "hotdog", "salad", "cake", "cookie", "croissant",
    "donut", "ticket", "seat", "bag", "suitcase", "dog", "cat", "book", "pen", "pencil", "phone", "table",
    "map", "gift", "present", "t-shirt", "shirt", "hoodie", "cap", "jacket", "dress", "student",
    "teacher", "doctor", "brother", "sister", "question", "problem", "window", "room", "passport",
    "apple", "orange", "umbrella",
} | PLACES
ARTICLE_TRIGGERS = {"have", "has", "want", "need", "buy", "take", "order", "get", "see", "is", "am", "are",
                    "was", "i'm", "it's", "he's", "she's", "for", "with", "to", "at", "in", "find"}
ADJECTIVES = {"big", "small", "good", "bad", "new", "old", "nice", "beautiful", "interesting", "great", "young", "little",
              "large", "cool", "famous", "kind", "smart", "tall", "funny", "long", "short", "difficult", "easy"}
# После прилагательного эти слова в единственном числе не бывают без артикля: it is a big city.
THINGS = {"city", "town", "village", "girl", "boy", "game", "school", "film", "movie", "song", "house", "car", "country", "family",
          "friend", "day", "place", "story", "job", "player", "singer", "team", "lesson", "idea", "man", "woman"} | COUNTABLE
# «Когда тренировка?» — речь о конкретной, нужен the.
KNOWN_EVENTS = {"training", "station", "concert", "cinema", "toilet", "library", "film", "party", "match", "museum", "airport",
                "bank", "hospital", "supermarket", "shop"}
CAUSES = {"bus", "train", "traffic", "rain", "snow", "weather", "car", "alarm"}
# Слова на -ing, которые не форма глагола.
NOT_ING = {"morning", "evening", "thing", "nothing", "something", "anything", "everything", "king", "ring", "bring", "sing", "string",
           "spring", "during", "interesting", "boring", "wing", "swing", "ping", "building", "exciting", "amazing"}
WEEKDAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}


def _is_subject_position(low: list[str], i: int) -> bool:
    return i == 0 or low[i - 1] in CLAUSE_START


def _s_form(verb: str) -> str:
    special = {"go": "goes", "do": "does", "have": "has"}
    if verb in special:
        return special[verb]
    if re.search(r"(ch|sh|ss|x|o)$", verb):
        return verb + "es"
    if re.search(r"[^aeiou]y$", verb):
        return verb[:-1] + "ies"
    return verb + "s"


def _base_form(verb: str) -> str:
    special = {"goes": "go", "does": "do", "has": "have"}
    if verb in special:
        return special[verb]
    if verb.endswith("ies"):
        return verb[:-3] + "y"
    if re.search(r"(ch|sh|ss|x|o)es$", verb):
        return verb[:-2]
    if verb.endswith("s") and not verb.endswith("ss"):
        return verb[:-1]
    return verb


def _from_ing(verb: str) -> str:
    stem = verb[:-3]
    if stem[-1:] == stem[-2:-1] and stem[-1:] in "mnptg":  # swimming, running
        return stem[:-1]
    if stem in {"liv", "danc", "writ", "rid", "tak", "mak", "com", "hav", "us", "driv", "lov", "practis", "practic", "smil", "clos"}:
        return stem + "e"
    return stem


# ---------- правила ----------


def literal_translation(tokens: list[str]):
    low = _low(tokens)
    for i in range(len(low) - 3):
        # I have 15 years -> I am 15 years old
        if low[i] == "i" and low[i + 1] == "have" and (low[i + 2].isdigit() or low[i + 2] in NUMBER_WORDS) \
                and low[i + 3] == "years":
            new = tokens[: i + 1] + ["am"] + tokens[i + 2: i + 4]
            rest = tokens[i + 4:]
            if not rest or rest[0].lower() != "old":
                new.append("old")
            return new + rest, Found("literal_translation",
                                     "Возраст называем через am: I am 15 years old. "
                                     "I have 15 years — дословный перевод, так не говорят.")
    for i in range(len(low) - 1):
        if low[i] in ("am", "is", "are", "'m", "i'm") and low[i + 1] == "agree":
            new = tokens[:i] + (["I"] if low[i] == "i'm" else []) + tokens[i + 1:]
            return new, Found("literal_translation", "Agree — уже глагол «соглашаться», am перед ним не нужен.")
        if low[i] == "very" and low[i + 1] in ("like", "love", "want"):
            return tokens[:i] + ["really"] + tokens[i + 1:], Found(
                "literal_translation", "«Очень нравится» дословно не переводится. Скажи I really like.")
        if low[i] == "make" and (low[i + 1] == "homework" or (i + 2 < len(low) and low[i + 2] == "homework")):
            return tokens[:i] + ["do"] + tokens[i + 1:], Found(
                "literal_translation", "С homework говорят do, а не make: do my homework.")
    if len(low) >= 3 and low[0] in ("i", "me") and low[1] == "name":
        return ["My"] + tokens[1:], Found("literal_translation", "«Моё имя» — my name: My name is … Слово I значит «я».")
    for i in range(len(low) - 3):
        if low[i: i + 4] == ["how", "is", "your", "name"]:
            return tokens[:i] + ["what"] + tokens[i + 1:], Found(
                "literal_translation", "По-английски спрашивают «что твоё имя»: What is your name?")
    if len(low) >= 2 and low[0] == "give" and low[1] == "me":
        new = ["can", "I", "have"] + tokens[2:]
        new = [t for t in new if t not in (".", "!")]
        if "please" not in low:
            new += [",", "please"]
        if new[-1] != "?":
            new.append("?")
        return new, Found("literal_translation", "Give me звучит грубо. Вежливая просьба — Can I have…, please?")
    return None


def question_form(tokens: list[str]):
    low = _low(tokens)
    start = 0
    while start < len(low) and low[start] in {"excuse", "me", "sorry", "and", "so", "ok", "okay", "please", ","}:
        start += 1
    for wh in (("how", "much"), ("how", "many"), ("how", "long"), ("how", "old"),
               ("where",), ("what",), ("when",), ("why",), ("how",)):
        if tuple(low[start: start + len(wh)]) != wh:
            continue
        k = start + len(wh)
        if k + 1 >= len(low) or low[k] not in SUBJECT_PRONOUNS:
            return None
        subject, verb = low[k], low[k + 1]
        wh_text = " ".join(wh)
        if verb in ("is", "are", "am"):
            new = tokens[:k] + [tokens[k + 1], tokens[k]] + tokens[k + 2:]
            return new, Found("question_form", f"В вопросе {verb} ставим перед {subject}: {wh_text} {verb} {subject}…")
        if verb not in AUX and verb.isalpha():
            aux = "does" if subject in THIRD else "do"
            base = _base_form(verb) if subject in THIRD else verb
            new = tokens[:k] + [aux, tokens[k], base] + tokens[k + 2:]
            return new, Found("question_form",
                              f"В вопросе после {wh_text} нужен помощник {aux}: {wh_text} {aux} {subject} {base}…")
        return None
    # Вопрос «да/нет» без do: You like pizza?
    if tokens and tokens[-1] == "?" and start + 1 < len(low) and low[start] in {"you", "he", "she", "we", "they"} \
            and low[start + 1] not in AUX and low[start + 1].isalpha():
        subject = low[start]
        aux = "does" if subject in THIRD else "do"
        verb = _base_form(low[start + 1]) if subject in THIRD else tokens[start + 1]
        new = tokens[:start] + [aux, tokens[start].lower(), verb] + tokens[start + 2:]
        return new, Found("question_form", f"Вопрос начинается с помощника {aux}: {aux.capitalize()} {subject} …? "
                                           "Одной интонации, как в русском, мало.")
    return None


def missing_be(tokens: list[str]):
    low = _low(tokens)
    for i, word in enumerate(low):
        if word in BE_FOR and (word == "i" or _is_subject_position(low, i)):
            j = i + 1
            while j < len(low) and low[j] in ADVERBS:
                j += 1
            if j < len(low) and (low[j] in COMPLEMENTS or low[j].isdigit()):
                be = BE_FOR[word]
                new = tokens[: i + 1] + [be] + tokens[i + 1:]
                return new, Found("missing_be",
                                  f"Не хватает «{be}». Между «{tokens[i]}» и тем, какой ты или где ты, "
                                  "нужна связка to be. В русском и казахском её нет, поэтому её легко пропустить.")
    # I playing football every day -> I play…; I playing now -> I am playing…
    for i, word in enumerate(low[:-1]):
        verb = low[i + 1]
        if word in BE_FOR and _is_subject_position(low, i) and verb.endswith("ing") and len(verb) > 4 and verb not in NOT_ING:
            if set(low) & {"every", "always", "usually", "often", "sometimes", "never"}:
                base = _from_ing(verb)
                form = _s_form(base) if word in THIRD else base
                return tokens[: i + 1] + [form] + tokens[i + 2:], Found(
                    "tense", f"Это происходит регулярно, поэтому простая форма: {tokens[i]} {form}, а не {tokens[i]} {verb}.")
            be = BE_FOR[word]
            return tokens[: i + 1] + [be] + tokens[i + 1:], Found(
                "missing_be", f"С глаголом на -ing нужна связка: {tokens[i]} {be} {verb}.")
    for i in range(len(low) - 2):
        if low[i] in POSSESSIVES and low[i + 1] in FAMILY and _is_subject_position(low, i):
            nxt = low[i + 2]
            is_name = low[i + 1] == "name" and tokens[i + 2][:1].isupper() and nxt not in AUX
            if is_name or nxt in COMPLEMENTS:
                new = tokens[: i + 2] + ["is"] + tokens[i + 2:]
                return new, Found("missing_be", f"Не хватает «is»: {low[i]} {low[i + 1]} is… "
                                                "В английском без связки to be так не говорят.")
    return None


def third_person_s(tokens: list[str]):
    low = _low(tokens)
    for i, word in enumerate(low[:-1]):
        nxt = low[i + 1]
        prev = low[i - 1] if i else ""
        if word in {"i", "you", "we", "they"} and nxt == "has" and prev not in BEFORE_BASE:
            return tokens[: i + 1] + ["have"] + tokens[i + 2:], Found(
                "third_person_s", f"Has — только с he, she, it. С {word} говорим have.")
        subject = None
        if word in THIRD and prev not in BEFORE_BASE:
            subject = word
        elif word in FAMILY and word != "name" and i and low[i - 1] in POSSESSIVES:
            subject = f"{low[i - 1]} {word}"
        if not subject:
            continue
        if nxt == "don't":
            return tokens[: i + 1] + ["doesn't"] + tokens[i + 2:], Found(
                "third_person_s", f"С {subject} отрицание — doesn't, а не don't.")
        if nxt in BASE_VERBS:
            verb = _s_form(nxt)
            return tokens[: i + 1] + [verb] + tokens[i + 2:], Found(
                "third_person_s", f"После {subject} глагол получает -s: {subject} {verb}.")
    return None


def tense(tokens: list[str]):
    low = _low(tokens)
    marker = next((m for m in ("yesterday", "ago", "last") if m in low), None)
    if not marker:
        return None
    marker_text = {"yesterday": "Yesterday", "ago": "Ago", "last": "Last …"}[marker]
    for i in range(len(low) - 1):
        if low[i] in ("have", "has") and low[i + 1] in PARTICIPLE_TO_PAST:
            past = PARTICIPLE_TO_PAST[low[i + 1]]
            return tokens[:i] + [past] + tokens[i + 2:], Found(
                "tense", f"{marker_text} — это законченное прошлое, нужен Past Simple: {past}, а не have {low[i + 1]}.")
    for i, word in enumerate(low):
        if word in PAST and i and low[i - 1] in SUBJECT_PRONOUNS:
            past = PAST[word]
            return tokens[:i] + [past] + tokens[i + 1:], Found(
                "tense", f"{marker_text} — значит, это уже было: {word} → {past}.")
    return None


def prepositions(tokens: list[str]):
    low = _low(tokens)
    for i in range(len(low) - 1):
        a, b = low[i], low[i + 1]
        if a in ("depend", "depends") and b == "from":
            return tokens[: i + 1] + ["on"] + tokens[i + 2:], Found("prepositions", "Depend всегда с on: depends on.")
        if a in ("in", "at") and b in WEEKDAYS:
            return tokens[:i] + ["on"] + tokens[i + 1:], Found(
                "prepositions", "С днями недели — on: on Monday. In — для месяцев и лет.")
        if a in ("in", "on", "at") and b == "tomorrow":
            return tokens[:i] + tokens[i + 1:], Found("prepositions", "С tomorrow предлог не нужен: see you tomorrow.")
        if a in ("arrive", "arrived") and b == "to":
            return tokens[: i + 1] + ["in"] + tokens[i + 2:], Found(
                "prepositions", "Приехать в город — arrive in, а не to.")
        if a in ("listen", "listens") and b in ("music", "me", "him", "her", "it", "the", "this"):
            return tokens[: i + 1] + ["to"] + tokens[i + 1:], Found("prepositions", "После listen нужен to: listen to music.")
        if a in ("wait", "waiting") and b in ("you", "me", "him", "her", "them"):
            return tokens[: i + 1] + ["for"] + tokens[i + 1:], Found("prepositions", "После wait нужен for: wait for you.")
        if a == "in" and b == "home":
            return tokens[:i] + ["at"] + tokens[i + 1:], Found("prepositions", "«Дома» — at home.")
        if a == "with" and b in ("card", "cash") and i and low[i - 1] in ("pay", "paying"):
            fix = ["by"] if b == "card" else ["in"]
            return tokens[:i] + fix + tokens[i + 1:], Found(
                "prepositions", "Платить картой — pay by card, наличными — pay in cash.")
        if a in ("fly", "flying", "go", "going") and b == "in" and i + 2 < len(tokens) and tokens[i + 2][:1].isupper():
            return tokens[: i + 1] + ["to"] + tokens[i + 2:], Found(
                "prepositions", "Куда летишь или едешь — to: flying to London.")
    return None


def vocabulary(tokens: list[str]):
    low = _low(tokens)
    for i in range(len(low) - 1):
        if low[i] == "say" and low[i + 1] == "me":
            return tokens[:i] + ["tell"] + tokens[i + 1:], Found("vocabulary", "Say me не говорят. Правильно — tell me.")
        if low[i] == "make" and (low[i + 1] in ("photo", "photos", "picture")
                                 or (i + 2 < len(low) and low[i + 2] in ("photo", "picture"))):
            return tokens[:i] + ["take"] + tokens[i + 1:], Found(
                "vocabulary", "Фотографируют глаголом take: take a photo.")
        if low[i] in ("am", "i'm") and low[i + 1] == "boring":
            return tokens[: i + 1] + ["bored"] + tokens[i + 2:], Found(
                "vocabulary", "I am boring — «я скучный». Про своё состояние говорим bored.")
    return None


def articles(tokens: list[str]):
    low = _low(tokens)
    for i in range(1, len(low)):
        word, prev = low[i], low[i - 1]
        if word not in COUNTABLE:
            continue
        trigger = prev in ARTICLE_TRIGGERS or (prev == "like" and i > 1 and low[i - 2] in ("i'd", "would", "we'd"))
        if not trigger:
            continue
        if word in OWN:
            article = "my"
            why = f"Скажи, чей: my {word}."
        elif word in PLACES and prev in ("to", "at", "in", "is", "find"):
            article = "the"
            why = f"Конкретное место — the {word}."
        else:
            article = "an" if word[0] in "aeiou" else "a"
            why = f"Один предмет, о котором говоришь впервые, — {article} {word}. В русском и казахском артиклей нет."
        return tokens[:i] + [article] + tokens[i:], Found("articles", why)
    for i in range(1, len(low) - 1):
        # It is big city -> It is a big city
        if low[i] in ADJECTIVES and low[i + 1] in THINGS and low[i - 1] in {
                "is", "am", "was", "it's", "he's", "she's", "i'm", "have", "has", "had", "want", "very"}:
            at = i - 1 if low[i - 1] == "very" else i
            if at == 0 or low[at - 1] in {"a", "an", "the", "are", "were"} | POSSESSIVES:
                continue
            article = "an" if low[at][0] in "aeiou" else "a"
            return tokens[:at] + [article] + tokens[at:], Found(
                "articles", f"Перед предметом в единственном числе нужен артикль: {article} {' '.join(low[at: i + 2])}.")
    for i in range(len(low) - 2):
        if low[i] in ("when", "where") and low[i + 1] == "is" and low[i + 2] in KNOWN_EVENTS:
            return tokens[: i + 2] + ["the"] + tokens[i + 2:], Found(
                "articles", f"Вы оба знаете, о чём речь, поэтому the: {low[i]} is the {low[i + 2]}.")
    for i in range(len(low) - 1):
        if low[i] == "because" and low[i + 1] in CAUSES and (i + 2 == len(low) or not low[i + 2].isalpha()):
            return tokens[: i + 1] + ["of", "the"] + tokens[i + 1:], Found(
                "prepositions", f"«Из-за чего-то» — because of: because of the {low[i + 1]}.")
    for i in range(len(low) - 1):
        if low[i] == "a" and low[i + 1][:1] in "aeio" and low[i + 1].isalpha():
            return tokens[:i] + ["an"] + tokens[i + 1:], Found(
                "articles", f"Перед гласным звуком — an: an {low[i + 1]}.")
    return None


RULES = (literal_translation, question_form, missing_be, third_person_s, tense, prepositions, vocabulary, articles)


def analyze(text: str) -> tuple[str, list[Found]]:
    """Вернуть исправленную фразу и до двух найденных ошибок."""
    tokens = tokenize(text)
    found: list[Found] = []
    for rule in RULES:
        if len(found) >= MAX_ERRORS:
            break
        result = rule(tokens)
        if result:
            tokens, item = result
            found.append(item)
    return detokenize(tokens), found
