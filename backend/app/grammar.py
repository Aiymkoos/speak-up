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
    "sandwich", "cheeseburger", "burger", "hamburger", "hotdog", "cookie", "croissant",
    "donut", "ticket", "seat", "bag", "suitcase", "dog", "cat", "book", "pen", "pencil", "phone", "table",
    "map", "gift", "present", "t-shirt", "shirt", "hoodie", "cap", "jacket", "dress", "student",
    "teacher", "doctor", "brother", "sister", "question", "problem", "window", "room", "passport",
    "apple", "orange", "umbrella", "friend", "bike", "car", "camera", "backpack", "kitten", "puppy", "hat",
} | PLACES
ARTICLE_TRIGGERS = {"have", "has", "want", "need", "buy", "take", "order", "get", "see", "is", "am", "are",
                    "was", "i'm", "it's", "he's", "she's", "for", "with", "to", "at", "in", "find", "eat", "near", "by", "sell", "bring", "found",
                    "bought", "got", "had", "ate"}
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


# ---------- формы глаголов и служебные слова ----------

# Так дети строят прошедшее время по общему правилу.
WRONG_PAST = {
    "sleeped": "slept", "goed": "went", "wented": "went", "doed": "did", "buyed": "bought", "eated": "ate", "comed": "came", "runned": "ran",
    "writed": "wrote", "taked": "took", "maked": "made", "getted": "got", "speaked": "spoke", "losed": "lost", "forgeted": "forgot",
    "forgetted": "forgot", "breaked": "broke", "falled": "fell", "drinked": "drank", "swimmed": "swam", "thinked": "thought", "teached": "taught",
    "catched": "caught", "bringed": "brought", "leaved": "left", "finded": "found", "gived": "gave", "sayed": "said", "knowed": "knew",
    "meeted": "met", "sended": "sent", "spended": "spent", "winned": "won", "feeled": "felt", "keeped": "kept", "weared": "wore", "telled": "told",
    "selled": "sold", "singed": "sang", "drived": "drove", "rided": "rode", "flied": "flew", "payed": "paid", "haved": "had", "hurted": "hurt",
    "cutted": "cut", "putted": "put", "readed": "read", "beginned": "began", "waked": "woke", "drawed": "drew",
}
PAST_BASE = {past: base for base, past in PAST.items() if base not in ("am", "is", "are") and _base_form(base) == base and past != base}
PAST_BASE |= {"broke": "break", "fell": "fall", "spoke": "speak", "knew": "know", "brought": "bring", "sent": "send", "won": "win", "paid": "pay",
              "heard": "hear", "understood": "understand", "wore": "wear", "drew": "draw", "drove": "drive", "began": "begin", "caught": "catch",
              "taught": "teach", "called": "call", "finished": "finish", "opened": "open", "listened": "listen", "cooked": "cook"}
VERBS = BASE_VERBS | set(PAST_BASE.values()) | {
    "sit", "stand", "pay", "order", "see", "visit", "try", "ask", "learn", "become", "travel", "meet", "find", "draw", "sing", "dance", "call", "wait",
    "start", "stay", "use", "open", "close", "send", "tell", "give", "listen", "return", "cook", "ride", "fly", "drive", "leave", "forget", "lose",
    "repeat", "understand", "relax", "invite", "choose", "book", "check", "wash", "clean"}
# После want, need и like эти слова чаще существительные: I want help, I need work.
NOUN_TOO = {"help", "work", "love", "sleep", "walk", "look", "run", "call", "order", "visit", "try", "start", "stay", "use", "book", "check", "study", "return",
            "travel", "dance", "wash", "like", "drive", "ride", "cook"}
MODALS = {"can", "could", "will", "would", "should", "must", "may", "might", "can't", "couldn't", "won't", "wouldn't", "shouldn't", "mustn't"}
STATIVE = {"like", "want", "know", "have", "play", "live", "go", "speak", "need", "love", "eat", "study", "read", "watch", "drink", "understand", "come", "get", "do"}
RIDES = {"bus", "train", "taxi", "plane", "bike", "car"}
CITIES = {"almaty", "astana", "shymkent", "karaganda", "aktobe", "kazakhstan", "london", "russia", "moscow", "turkey", "istanbul", "dubai", "china", "england",
          "america", "taraz", "pavlodar", "semey", "atyrau", "aktau", "kostanay", "turkistan", "paris", "germany"}
MANY = {"two", "three", "four", "five", "six", "seven", "eight", "nine", "many", "few"} | NUMBER_WORDS
AFTER_NOUN = {"and", "or", "please", "for", "in", "at", "on", "to", "with", "from", "but", "because", "today", "now", "here", "there", "is", "are", "too", "yesterday"}
SINGULAR = (THINGS | FAMILY | {"size", "age", "colour", "color", "hobby", "number", "favourite", "hair", "city", "bus", "train", "weather"}) - {"family"}
# «orange juice» — это сок, а не один апельсин.
MASS = {"juice", "soup", "milk", "tea", "sauce", "food", "water", "jam", "rice", "coffee", "cream"}
MASS_FOOD = MASS | {"bread", "meat", "homework", "money", "music", "pizza", "pasta", "help", "advice"}


def _plural(noun: str) -> str:
    odd = {"man": "men", "woman": "women", "child": "children", "fish": "fish", "sheep": "sheep"}
    if noun in odd:
        return odd[noun]
    if re.search(r"[^aeiou]y$", noun):
        return noun[:-1] + "ies"
    return noun + ("es" if re.search(r"(ch|sh|ss|x|s)$", noun) else "s")


def wrong_forms(tokens: list[str]):
    low = _low(tokens)
    for i, word in enumerate(low):
        if word in WRONG_PAST:
            right = WRONG_PAST[word]
            return tokens[:i] + [right] + tokens[i + 1:], Found(
                "tense", f"Этот глагол неправильный, окончание -ed ему не подходит: {right}, а не {word}.")
    for i in range(len(low) - 1):
        if low[i] in ("a", "an") and low[i + 1] == "one":
            return tokens[:i] + tokens[i + 1:], Found("articles", "Или артикль a, или число one, вместе они не ставятся.")
    return None


def set_phrases(tokens: list[str]):
    """Обороты, которые дети переводят слово в слово."""
    low = _low(tokens)
    for i in range(len(low) - 1):
        a, b, c = low[i], low[i + 1], low[i + 2] if i + 2 < len(low) else ""
        if a in ("do", "does", "did") and b in SUBJECT_PRONOUNS and c == "can":
            return tokens[:i] + ["can"] + tokens[i + 1: i + 2] + tokens[i + 3:], Found(
                "question_form", f"Вопрос с can начинается с самого can: can {b}…?")
        if a in ("do", "does") and b in BE_FOR and c.endswith("ing") and _base_form(c[:-3]) in VERBS:
            return tokens[:i] + [BE_FOR[b]] + tokens[i + 1:], Found("question_form", f"Действие идёт сейчас: {BE_FOR[b]} {b} {c}?")
        if a in ("is", "are") and b in BE_FOR and a != BE_FOR[b] and (i == 0 or low[i - 1] in ("where", "how", "who", "what", "why", ",")):
            return tokens[:i] + [BE_FOR[b]] + tokens[i + 1:], Found("other", f"С {b} говорим {BE_FOR[b]}, а не {a}.")
        if a == "how" and b == "old" and c in BE_FOR and i + 3 >= len([t for t in low if t[0].isalnum()]):
            return tokens[: i + 2] + [BE_FOR[c]] + tokens[i + 2:], Found("missing_be", f"В вопросе нужна связка: How old {BE_FOR[c]} {c}?")
        if a == "are" and b == "your" and not c.isalpha():
            return tokens[: i + 1] + ["you"] + tokens[i + 2:], Found("vocabulary", "Your — «твой», а «ты» — you.")
        if a in ("am", "i'm", "is", "are") and b == "interesting" and c in ("in", "about"):
            return tokens[: i + 1] + ["interested", "in"] + tokens[i + 3:], Found("vocabulary", "Мне интересно — I am interested in. Interesting — это «интересный».")
        if a == "more" and b in {"taller", "bigger", "smaller", "older", "younger", "better", "faster", "stronger", "worse", "easier", "cheaper"}:
            return tokens[:i] + tokens[i + 1:], Found("other", f"{b.capitalize()} уже значит «более», поэтому more не нужен.")
        if a == "feel" and b in ("myself", "me") and c.isalpha():
            return tokens[: i + 1] + tokens[i + 2:], Found("literal_translation", f"«Чувствую себя» — просто I feel: I feel {c}.")
        if a in ("thank", "thanks") and b == "for" and (a == "thank" or c == "help"):
            rest = ["your", "help"] + tokens[i + 3:] if c == "help" else tokens[i + 2:]
            return tokens[:i] + (["thank", "you"] if a == "thank" else ["thanks"]) + ["for"] + rest, Found("other", "Благодарим так: Thank you for your help.")
        if a in ("speak", "speaks") and b == "on" and c in ("english", "russian", "kazakh"):
            return tokens[: i + 1] + tokens[i + 2:], Found("prepositions", f"Говорить на языке — без предлога: speak {c.capitalize()}.")
        if a in ("speak", "speaks", "play", "plays", "sing", "sings", "dance", "dances", "swim", "swims") and (b == "good" or c == "good" and b not in ("a", "the", "with")) \
                and (i + (2 if b == "good" else 3) >= len(low) or not low[i + (2 if b == "good" else 3)][0].isalpha()):
            k = i + 1 if b == "good" else i + 2
            return tokens[:k] + ["well"] + tokens[k + 1:], Found("vocabulary", "«Хорошо» делает что-то — well. Good — это «хороший».")
        if a in ("have", "has") and b == "much" and re.search(r"(friends|books|games|dogs|cats|brothers|sisters|toys|bags|lessons|clothes)$", c):
            return tokens[: i + 1] + ["many"] + tokens[i + 2:], Found("vocabulary", f"То, что можно посчитать, — many: many {c}.")
        if b == "person" and a in MANY:
            return tokens[: i + 1] + ["people"] + tokens[i + 2:], Found("other", f"Один — person, а много — people: {a} people.")
        if a == "a" and (b in MANY - {"few"} or b.isdigit()) and c.endswith("s"):
            return tokens[:i] + tokens[i + 1:], Found("articles", "Артикль a — это один предмет, рядом с числом он не нужен.")
        if a in POSSESSIVES and b in FAMILY and c in ("she", "he") and low[i + 3: i + 4] and low[i + 3] != "said":
            return tokens[: i + 2] + tokens[i + 3:], Found("other", f"Кто — называем один раз: {a} {b}, без {c}.")
        if a in ("like", "love") and b == "it" and c == "very" and (i + 3 >= len(low) or not low[i + 3][0].isalpha()):
            return tokens[: i + 3] + ["much"] + tokens[i + 3:], Found("other", "«Очень нравится» — very much: I like it very much.")
        if a == "want" and b == "to" and c in PAST_BASE:
            return tokens[: i + 2] + [PAST_BASE[c]] + tokens[i + 3:], Found("tense", f"После to глагол стоит в простой форме: to {PAST_BASE[c]}.")
        if a == "must" and b.endswith("ing") and _base_form(b[:-3]) in VERBS and b[:-3] in VERBS:
            return tokens[: i + 1] + [b[:-3]] + tokens[i + 2:], Found("other", f"После must глагол стоит в простой форме: must {b[:-3]}.")
        if a in ("he", "she", "it") and b == "is" and c in ("have", "has"):
            return tokens[: i + 1] + ["has"] + tokens[i + 3:], Found("literal_translation", f"«Есть» у кого-то — просто has: {tokens[i]} has.")
        if a == "it" and b == "is" and c == "not" and low[i + 3: i + 4] == ["work"]:
            return tokens[: i + 1] + ["doesn't"] + tokens[i + 3:], Found("literal_translation", "Для отрицания нужен помощник: it doesn't work.")
    return None


def extra_words(tokens: list[str]):
    """Дословные «я нет хочу», «я ищу подарок», «Me is»."""
    low = _low(tokens)
    for i in range(len(low) - 2):
        word, verb = low[i], low[i + 2]
        if word in SUBJECT_PRONOUNS and low[i + 1] in ("no", "not") and verb in VERBS and _is_subject_position(low, i):
            helper = "doesn't" if word in THIRD else "don't"
            return tokens[: i + 1] + [helper] + tokens[i + 2:], Found(
                "literal_translation", f"Для отрицания нужен помощник: {tokens[i]} {helper} {verb}.")
        if low[i + 1] == "not" and verb in VERBS and word in CAUSES | FAMILY | {"dog", "cat", "teacher"}:
            helper = "didn't" if set(low) & {"late", "yesterday", "was", "were", "because"} else "doesn't"
            return tokens[: i + 1] + [helper] + tokens[i + 2:], Found(
                "literal_translation", f"Для отрицания нужен помощник: {tokens[i]} {helper} {verb}.")
    for i in range(len(low) - 1):
        if low[i] in ("search", "searching") and low[i + 1] != "for" and low[i + 1].isalpha():
            if i and low[i - 1] in ("i", "we", "they", "you", "am", "i'm", "are", "we're"):
                be = [BE_FOR[low[i - 1]]] if low[i - 1] in BE_FOR else []
                return tokens[:i] + be + ["looking", "for"] + tokens[i + 1:], Found(
                    "vocabulary", "«Искать вещь» — look for: I am looking for a gift.")
        if low[i] == "looking" and low[i + 1] in {"a", "an", "the", "my", "some"} and low[i + 2: i + 3] not in (["bit"], ["little"]):
            return tokens[: i + 1] + ["for"] + tokens[i + 1:], Found(
                "prepositions", "«Искать» — look for: I am looking for a gift.")
    return None


def be_form(tokens: list[str]):
    low = _low(tokens)
    for i in range(len(low) - 2):
        if low[i] == "there" and low[i + 1] in ("is", "was") and (low[i + 2] in MANY or low[i + 2].isdigit() and int(low[i + 2]) > 1):
            right = "are" if low[i + 1] == "is" else "were"
            return tokens[: i + 1] + [right] + tokens[i + 2:], Found("other", f"Предметов несколько, поэтому there {right}.")
        if low[i] in BE_FOR and low[i + 1] == BE_FOR[low[i]] and low[i + 2] == "born":
            right = "were" if low[i] in ("you", "we", "they") else "was"
            return tokens[: i + 1] + [right] + tokens[i + 2:], Found("tense", f"Родиться — это уже прошлое: {tokens[i]} {right} born.")
        if low[i] in ("is", "are") and low[i + 1] == "you" and low[i + 2] in FAMILY | {"favourite", "favorite", "hobby"}:
            return tokens[: i + 1] + ["your"] + tokens[i + 2:], Found("vocabulary", f"You — «ты», your — «твой»: your {low[i + 2]}.")
        if low[i] in BE_FOR and low[i + 1] == BE_FOR[low[i]] and low[i + 2] == "not" and low[i + 3: i + 4] and low[i + 3] in STATIVE \
                and not (low[i + 3] == "like" and low[i + 4: i + 5] and low[i + 4] in POSSESSIVES | {"me", "you", "him", "her", "them", "a"}):
            helper = "doesn't" if low[i] in THIRD else "don't"
            return tokens[: i + 1] + [helper] + tokens[i + 3:], Found(
                "literal_translation", f"Для отрицания нужен помощник: {tokens[i]} {helper} {low[i + 3]}.")
    if len(low) > 1 and low[0] == "me" and low[1] in ("is", "am"):
        return ["I", "am"] + tokens[2:], Found("other", "«Я» в начале фразы — I, а не me: I am.")
    for i in range(len(low) - 1):
        word, be = low[i], low[i + 1]
        if i and low[i - 1] in ("and", "if", "wish") or i and low[i - 1] in AUX:
            continue
        right = None
        if word in BE_FOR and be in ("am", "is", "are") and be != BE_FOR[word]:
            right = BE_FOR[word]
        elif word in BE_FOR and be in ("was", "were") and be != ("were" if word in ("you", "we", "they") else "was"):
            right = "were" if word in ("you", "we", "they") else "was"
        elif be == "are" and i and low[i - 1] in POSSESSIVES and word in SINGULAR and not (i > 1 and low[i - 2] == "and"):
            right, word = "is", f"{low[i - 1]} {word}"
        if right:
            return tokens[: i + 1] + [right] + tokens[i + 2:], Found("other", f"С {'I' if word == 'i' else word} говорим {right}, а не {be}.")
    for i in range(len(low) - 2):
        if low[i] in ("am", "i'm", "is", "are") and (low[i + 1].isdigit() or low[i + 1] in NUMBER_WORDS) and low[i + 2] == "years" and low[i + 3: i + 4] != ["old"]:
            return tokens[: i + 3] + ["old"] + tokens[i + 3:], Found("other", "Возраст: либо I am 12, либо I am 12 years old.")
    for i in range(len(low) - 2):
        # I am forget, I am go
        if low[i] in SUBJECT_PRONOUNS and low[i + 1] in ("am", "is", "are") and low[i + 2] in VERBS - NOUN_TOO - {"open", "close", "clean", "have"} \
                and low[i + 1] == BE_FOR[low[i]] and _is_subject_position(low, i):
            verb = low[i + 2]
            form = PAST[verb] if verb in ("forget", "lose", "miss") else _s_form(verb) if low[i] in THIRD else verb
            return tokens[: i + 1] + [form] + tokens[i + 3:], Found(
                "literal_translation", f"Рядом с глаголом {low[i + 1]} не нужен: {tokens[i]} {form}.")
    return None


def helpers(tokens: list[str]):
    """Что идёт после can, will, do, did."""
    low = _low(tokens)
    for i in range(len(low) - 1):
        if low[i] in ("don't", "doesn't") and low[i + 1] == "can":
            return tokens[:i] + ["can't"] + tokens[i + 2:], Found("other", "Can отрицаем без don't: I can't swim.")
        k = i + 1 + (low[i + 1] in SUBJECT_PRONOUNS)
        if low[i] in MODALS and k < len(low):
            if k > i + 1 and low[k] == "to" and low[k + 1: k + 2] and low[k + 1] in VERBS:
                return tokens[:k] + tokens[k + 1:], Found("other", f"После {low[i]} глагол идёт без to: {low[i]} {low[i + 1]} {low[k + 1]}.")
            base = PAST_BASE.get(low[k]) or (_base_form(low[k]) if low[k] not in VERBS and _base_form(low[k]) in VERBS else None)
            if base and low[k] != "saw":
                return tokens[:k] + [base] + tokens[k + 1:], Found("other", f"После {low[i]} глагол стоит в простой форме: {base}, а не {low[k]}.")
        if low[i] in MODALS and low[i + 1] == "to" and low[i + 2: i + 3] and low[i + 2] in VERBS | {"be"}:
            return tokens[: i + 1] + tokens[i + 2:], Found("other", f"После {low[i]} глагол идёт без to: {low[i]} {low[i + 2]}.")
        if low[i] in ("will", "i'll", "we'll") and low[i + 1] in ("a", "an", "some") and low[i + 2: i + 3]:
            return tokens[: i + 1] + ["have"] + tokens[i + 1:], Found("other", f"После will нужен глагол: I will have {low[i + 1]} {low[i + 2]}.")
    for i in range(len(low) - 1):
        # помощник и глагол после него: did … went, don't did, does … likes
        if low[i] not in ("do", "does", "did", "don't", "doesn't", "didn't"):
            continue
        k = i + 1
        while k < len(low) and k <= i + 2 and (low[k] in SUBJECT_PRONOUNS or low[k] in ("not", "really")):
            k += 1
        if k >= len(low):
            continue
        verb, negative = low[k], low[i].endswith("n't") or low[i + 1] == "not"
        if k == i + 1 and not negative:
            continue  # «I did played» редко, а «I do went» двусмысленно
        if verb in PAST_BASE:
            base = PAST_BASE[verb]
            helper = low[i]
            if negative and helper in ("don't", "doesn't", "do", "does"):
                helper = "didn't" if helper.endswith("n't") else "did"
            return tokens[:i] + [helper] + tokens[i + 1: k] + [base] + tokens[k + 1:], Found(
                "tense", f"Прошлое уже показал did, поэтому глагол простой: {base}, а не {verb}.")
        if verb not in VERBS and _base_form(verb) in VERBS and _s_form(_base_form(verb)) == verb:
            base = _base_form(verb)
            return tokens[:k] + [base] + tokens[k + 1:], Found("third_person_s", f"После {low[i]} глагол идёт без -s: {base}.")
    for i in range(len(low) - 2):
        # Are you like pizza?
        if low[i] in ("are", "is") and low[i + 1] in BE_FOR and low[i + 2] in STATIVE and _is_subject_position(low, i) \
                and not (low[i + 2] == "like" and low[i + 3: i + 4] and low[i + 3] in POSSESSIVES | {"me", "him", "her", "a"}):
            aux = "does" if low[i + 1] in THIRD else "do"
            return tokens[:i] + [aux] + tokens[i + 1:], Found(
                "question_form", f"Спрашиваем о действии, поэтому помощник {aux}: {aux.capitalize()} {low[i + 1]} {low[i + 2]}…?")
    return None


def two_verbs(tokens: list[str]):
    low = _low(tokens)
    for i in range(1, len(low) - 1):
        word, verb = low[i], low[i + 1]
        if verb == "be" and word in ("want", "wants", "need"):
            return tokens[: i + 1] + ["to"] + tokens[i + 1:], Found("other", f"Между двумя глаголами нужен to: {word} to be.")
        if verb not in VERBS or low[i - 1] == "to" and word != "like":
            continue
        would = low[i - 1] in ("i'd", "we'd", "would") or low[i - 1] in SUBJECT_PRONOUNS and low[i - 2: i - 1] == ["would"]
        wish = word in ("want", "wants") or word == "like" and would or word in ("need", "needs") and low[i - 1] in SUBJECT_PRONOUNS
        alone = i + 2 >= len(low) or low[i + 2] in AFTER_NOUN - {"to"} or not low[i + 2].isalpha()
        thing_next = low[i + 2: i + 3] and low[i + 2] in {"a", "an", "the", "some", "my"}
        if wish and not (verb in NOUN_TOO and not thing_next or verb == "drink" and alone):
            return tokens[: i + 1] + ["to"] + tokens[i + 1:], Found("other", f"Между двумя глаголами нужен to: {word} to {verb}.")
        if word in ("like", "love", "likes", "loves") and not would and verb in VERBS - NOUN_TOO - {"drink", "have", "do"} \
                and low[i - 1] in SUBJECT_PRONOUNS | {"really"} and low[i - 2: i - 1] != ["would"]:
            return tokens[: i + 1] + ["to"] + tokens[i + 1:], Found("other", f"Между двумя глаголами нужен to: {word} to {verb}.")
    for i, word in enumerate(low[:-1]):
        verb = low[i + 1]
        if word in ("i", "you", "we", "they") and _is_subject_position(low, i) and verb not in VERBS and _base_form(verb) in VERBS - {"do", "have"} \
                and _s_form(_base_form(verb)) == verb:
            base = _base_form(verb)
            return tokens[: i + 1] + [base] + tokens[i + 2:], Found(
                "third_person_s", f"Окончание -s нужно только с he, she, it. С {tokens[i]}: {base}.")
    return None


def no_verb_question(tokens: list[str]):
    """«Where train station?», «What homework for tomorrow?» — вопрос без глагола."""
    low = _low(tokens)
    if low[:1] in (["what"], ["where"], ["how"]) and low[1:2] and low[1] in POSSESSIVES and not set(low) & (AUX | {"was", "were"}):
        return [tokens[0], "is"] + tokens[1:], Found("missing_be", f"В вопросе нужна связка is: {low[0].capitalize()} is {low[1]}…?")
    if not low or low[0] not in ("where", "what", "when") or set(low) & (AUX | VERBS | {"was", "about", "time", "what's", "where's"}):
        return None
    rest = low[2:] if low[1:2] == ["the"] else low[1:]
    heads = KNOWN_EVENTS | {"train", "bus", "homework", "price"}
    if not rest or rest[0] not in heads or low[0] == "what" and rest[0] not in ("homework", "price"):
        return None
    cut = len(low) - len(rest)
    return [tokens[0], "is", "the"] + tokens[cut:], Found("missing_be", f"В вопросе нужна связка is: {low[0].capitalize()} is the {rest[0]}…?")


def nouns(tokens: list[str]):
    low = _low(tokens)
    for i in range(len(low) - 1):
        word, noun = low[i], low[i + 1]
        if word in ("play", "plays", "played", "playing") and noun in ("in", "to", "at") and low[i + 2: i + 3] and low[i + 2] in {
                "football", "basketball", "volleyball", "tennis", "chess", "hockey", "games", "computer", "minecraft"}:
            return tokens[: i + 1] + tokens[i + 2:], Found("prepositions", f"Играть во что-то — без предлога: {word} {low[i + 2]}.")
        if word in ("go", "went", "come", "came", "goes", "going") and noun == "to" and low[i + 2: i + 3] == ["home"]:
            return tokens[: i + 1] + tokens[i + 2:], Found("prepositions", f"Домой — без to: {word} home.")
        if word == "by" and noun == "foot":
            return tokens[:i] + ["on"] + tokens[i + 1:], Found("prepositions", "Пешком — on foot.")
        if word == "in" and "class" in low[i + 2: i + 4]:
            at = low.index("class", i + 2)
            number = re.match(r"\d+", low[at - 1])
            if number:
                return tokens[: i + 1] + ["grade", number[0]] + tokens[at + 1:], Found("vocabulary", f"Номер класса — grade: in grade {number[0]}.")
        many = word in MANY or word.isdigit() and int(word) > 1
        end = i + 2 >= len(low) or not low[i + 2].isalpha() or low[i + 2] in AFTER_NOUN
        if many and noun in (THINGS | {"minute", "hour", "friend", "child"}) - {"country"} and end and not (i and low[i - 1] in ("size", "page", "exercise", "a", "number")):
            return tokens[: i + 1] + [_plural(noun)] + tokens[i + 2:], Found("other", f"Больше одного — множественное число: {word} {_plural(noun)}.")
        if word == "the" and noun in CITIES and (i + 2 >= len(low) or low[i + 2] in AFTER_NOUN or not low[i + 2].isalpha()):
            return tokens[:i] + tokens[i + 1:], Found("articles", f"С названиями городов и стран артикль не нужен: {tokens[i + 1].capitalize()}.")
        if word in ("on", "at") and noun in CITIES:
            return tokens[:i] + ["in"] + tokens[i + 1:], Found("prepositions", f"В городе или стране — in: in {tokens[i + 1].capitalize()}.")
        if word == "on" and noun in RIDES and i and low[i - 1] in {"go", "goes", "went", "come", "came", "travel", "get", "going"}:
            return tokens[:i] + ["by"] + tokens[i + 1:], Found("prepositions", f"На чём едем — by: by {noun}.")
    return None


# ---------- правила ----------


def literal_translation(tokens: list[str]):
    low = _low(tokens)
    for i in range(len(low) - 3):
        # I have 15 years -> I am 15 years old
        who = low[i] if low[i] in BE_FOR else "he" if i and low[i - 1] in POSSESSIVES and low[i] in FAMILY else None
        after = low[i + 4: i + 5]
        if who and low[i + 1] in ("have", "has") and (not after or after[0] == "old" or not after[0][0].isalpha() or after[0] in ("and", "now", "but")) and (low[i + 2].isdigit() or low[i + 2] in NUMBER_WORDS) \
                and low[i + 3] == "years":
            new = tokens[: i + 1] + [BE_FOR[who]] + tokens[i + 2: i + 4]
            rest = tokens[i + 4:]
            if not rest or rest[0].lower() != "old":
                new.append("old")
            return new + rest, Found("literal_translation",
                                     "Возраст называем через to be: I am 15 years old. "
                                     "I have 15 years — дословный перевод, так не говорят.")
    for i in range(len(low) - 1):
        if low[i] in ("am", "is", "are", "'m", "i'm") and low[i + 1] == "agree":
            new = tokens[:i] + (["I"] if low[i] == "i'm" else []) + tokens[i + 1:]
            return new, Found("literal_translation", "Agree — уже глагол «соглашаться», am перед ним не нужен.")
        if low[i] == "very" and low[i + 1] in ("like", "love", "want") and i and low[i - 1] in SUBJECT_PRONOUNS:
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
    if len(low) >= 3 and low[0] == "give" and low[1] == "me" and low[2] not in (".", "!", "please", "five"):
        new = ["can", "I", "have"] + tokens[2:]
        new = [t for t in new if t not in (".", "!", ",") and t.lower() != "please"] + [",", "please"]
        if new[-1] != "?":
            new.append("?")
        return new, Found("literal_translation", "Give me звучит грубо. Вежливая просьба — Can I have…, please?")
    return None


def question_form(tokens: list[str]):
    low = _low(tokens)
    # Вопрос может идти после запятой: «Yes, I like it, how much is it?».
    starts = [0] + [i + 1 for i, word in enumerate(low[:-1]) if word == ","]
    start = next((i for i in starts if low[i: i + 1] and low[i] in ("how", "what", "where", "when", "why")), 0)
    while start < len(low) and low[start] in {"excuse", "me", "sorry", "and", "so", "ok", "okay", "please", "hi", "hello", ","}:
        start += 1
    if low[start: start + 2] == ["how", "many"] and low[start + 2: start + 3] and low[start + 2] in ("time", "it", "is", "money", "cost", "costs"):
        return tokens[: start + 1] + ["much"] + tokens[start + 2:], Found(
            "vocabulary", "О цене и времени спрашивают how much. How many — о том, что можно посчитать: how many apples.")
    for wh in (("how", "much", "time"), ("how", "much"), ("how", "many", "minutes"), ("how", "many"), ("how", "long"), ("how", "old"), ("how", "often"),
               ("what", "time"), ("what", "size"), ("what", "colour"), ("where",), ("what",), ("when",), ("why",), ("how",)):
        if tuple(low[start: start + len(wh)]) != wh:
            continue
        k = start + len(wh)
        wh_text = " ".join(wh)
        if wh == ("how", "much") and low[k: k + 2] in (["is", "cost"], ["is", "costs"]) and low[k + 2: k + 3]:
            tokens, low = tokens[:k] + tokens[k + 1:], low[:k] + low[k + 1:]  # How much is cost this?
        if wh == ("how", "much") and low[k: k + 1] and low[k] in ("cost", "costs") and k + 1 < len(low) and low[k + 1].isalpha():
            # How much cost it? How much cost the ticket?
            end = next((i for i in range(k + 1, len(low)) if not low[i].isalnum()), len(low))
            aux = "do" if low[k + 1] in ("they", "these", "those", "you") else "does"
            return tokens[:k] + [aux] + tokens[k + 1: end] + ["cost"] + tokens[end:], Found(
                "question_form", f"В вопросе после {wh_text} нужен помощник {aux}: {wh_text} {aux} {low[k + 1]}…")
        if k + 1 >= len(low) or low[k] not in SUBJECT_PRONOUNS:
            return None
        if wh == ("what",) and low[k + 2: k + 3] in (["is"], ["was"]):
            return None  # «What I like is music» — не вопрос
        if low[k + 1] in ("don't", "doesn't", "didn't"):
            return tokens[:k] + [tokens[k + 1], tokens[k]] + tokens[k + 2:], Found(
                "question_form", f"В вопросе {low[k + 1]} ставим перед {'I' if low[k] == 'i' else low[k]}: {wh_text} {low[k + 1]} {tokens[k]}…")
        if wh == ("when",) and tokens[-1] != "?":
            return None  # «When I play football, I am happy» — не вопрос
        subject, verb = low[k], low[k + 1]
        if verb in MODALS and low[k + 2: k + 3] != []:
            rest = tokens[k + 3:] if low[k + 2] == "to" else tokens[k + 2:]
            new = tokens[:k] + [verb, tokens[k]] + rest
            return new, Found("question_form", f"В вопросе {verb} ставим перед {'I' if subject == 'i' else subject}: {wh_text} {verb} {tokens[k]}…")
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
            if low[j: j + 1] == ["lost"] and j + 1 < len(low) and (low[j + 1] in ("at", "yesterday", "again") or low[j + 1][0].isalpha() and low[j + 1] not in AFTER_NOUN):
                continue  # I lost my keys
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
            is_name = low[i + 1] == "name" and nxt.isalpha() and nxt not in AUX | {"was", "and", "in"} and (
                tokens[i + 2][:1].isupper() or len([t for t in low[i + 2:] if t.isalpha()]) == 1)
            if is_name or nxt in COMPLEMENTS:
                name = [tokens[i + 2].capitalize()] if is_name else [tokens[i + 2]]
                new = tokens[: i + 2] + ["is"] + name + tokens[i + 3:]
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
        if word in THIRD and prev not in BEFORE_BASE | MODALS | {"and", "or", "is", "was", "watch", "see", "hear", "of", "for", "with", "about"}:
            subject = word
        elif word in FAMILY and word != "name" and i and low[i - 1] in POSSESSIVES and not (
                i > 1 and low[i - 2] in BEFORE_BASE | MODALS | {"and", "or", "see", "watch"}):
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
        if a in ("in", "on", "at") and b == "tomorrow" and "homework" in low[:i]:
            return tokens[:i] + ["for"] + tokens[i + 1:], Found("prepositions", "Задание на завтра — homework for tomorrow.")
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
        if prev == "to" and i > 1 and low[i - 2] in {"like", "love", "want", "going", "likes", "wants"} and word in {"shop", "book", "dress"}:
            continue  # to shop — глагол
        if not trigger or low[i + 1: i + 2] and low[i + 1] in MASS | {"and", "or"} - {"and", "or"}:
            continue
        if word == "friend" and prev in ("for", "with", "to"):
            return tokens[:i] + ["my"] + tokens[i:], Found("articles", f"Скажи, чей: {prev} my friend.")
        if word in OWN and not (word == "ticket" and prev not in ("is", "have", "find")):
            article = "my"
            why = f"Скажи, чей: my {word}."
        elif word in PLACES | {"window"} and not (i > 1 and low[i - 2] in ("work", "works", "worked")) and prev in ("to", "at", "in", "is", "find", "near", "by"):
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
        if low[i] == "because" and low[i + 1] in {"bus", "train"} and low[i + 2: i + 3] and low[i + 2][0].isalpha():
            return tokens[: i + 1] + ["the"] + tokens[i + 1:], Found("articles", f"Перед предметом в единственном числе нужен артикль: the {low[i + 1]}.")
        if low[i] == "because" and low[i + 1] in CAUSES and (i + 2 == len(low) or not low[i + 2][0].isalpha()):
            return tokens[: i + 1] + ["of", "the"] + tokens[i + 1:], Found(
                "prepositions", f"«Из-за чего-то» — because of: because of the {low[i + 1]}.")
    for i in range(len(low) - 1):
        if low[i] == "a" and low[i + 1][:1] in "aeio" and low[i + 1].isalpha() and low[i + 1] not in ("one", "once", "european"):
            return tokens[:i] + ["an"] + tokens[i + 1:], Found(
                "articles", f"Перед гласным звуком — an: an {low[i + 1]}.")
    return None


RULES = (wrong_forms, set_phrases, literal_translation, extra_words, be_form, question_form, helpers, no_verb_question, missing_be, two_verbs, third_person_s,
         tense, prepositions, vocabulary, nouns, articles)
MAX_FIXES = 8


def _fix(tokens: list[str]) -> tuple[list[str], list[Found]]:
    """Исправляем, пока правила что-то находят: ученик должен увидеть полностью верную фразу."""
    found: list[Found] = []
    while len(found) < MAX_FIXES:
        for rule in RULES:
            result = rule(tokens)
            if result and result[0] != tokens:
                break
        else:
            break
        capital = tokens[0][:1].isupper()
        tokens, item = result
        if capital:
            tokens = [tokens[0][:1].upper() + tokens[0][1:]] + tokens[1:]
        found.append(item)
    return tokens, found


def analyze(text: str) -> tuple[str, list[Found]]:
    """Вернуть полностью исправленную фразу и до двух объяснений."""
    out: list[str] = []
    found: list[Found] = []
    sentence: list[str] = []
    tokens = tokenize(text)
    for i, token in enumerate(tokens):
        sentence.append(token)
        if token in ".!?" and tokens[i + 1: i + 2] not in (["."], ["!"], ["?"]) or i + 1 == len(tokens):
            fixed, errors = _fix(sentence)
            out += fixed
            found += [e for e in errors if e.explanation not in {f.explanation for f in found}]
            sentence = []
    return detokenize(out), found[:MAX_ERRORS]
