"""Подходит ли ответ ученика к шагу диалога — без ИИ, по правилам.

TASKS: у шага несколько групп, нужна каждая; варианты внутри группы через |.
Поверх ключевых слов проверяется вид ответа: на «Кто твой любимый игрок?» нужно имя, а не причина,
на «Спроси меня» нужен вопрос, а не рассказ о себе.
"""
import re

CITIES = (r"kazakhstan|almaty|astana|shymkent|karaganda|aktobe|aktau|atyrau|taraz|pavlodar|semey|oral|uralsk|kostanay|"
          r"kyzylorda|turkistan|taldykorgan|kokshetau|petropavl\w*|oskemen|zhezkazgan|ekibastuz")
PRICE = r"how much|what.+(?:price|cost|total)|how expensive|(?:bill|check|price) please"
TASKS = {
    "intro": [
        (r"(?:(?:my|i) name(?:'s| is)?|call me|i am|i'm) \S+",),
        (r"(?:\d{1,2}|ten|eleven|twelve|\w+teen|twenty)(?: (?:years?|old|and|but|now|from|i|i'm|soon)\b.*)?$",),
        (rf"from \w+|live in \w+|{CITIES}",),
        (r"(?:do|are|have|can|would|is|does|what|where|how|why|when|who) .+",),
        (r"bye|goodbye|see you|see ya|tomorrow|later|yes|sure|ok|okay|of course|friends?",),
    ],
    "cafe": [
        (r"(?:(?:can|could|may) i (?:have|get|order)|(?:give|bring) me|i(?:'d like| would like| want| will have|'ll have|'ll take)) .+|(?:^|^yes )(?:a |an |some |two |one )?(?:chicken |cheese )?(?:pizza|sandwich|burger|cheeseburger|soup|fries|salad|pasta|cake|rice|fish|steak|sushi|hot dog)(?: please)?$",),
        (r"^(?:(?:yes|sure|just|and|please|ok|i'd like|i would like|i want|i'll have|i'll take|i will have|(?:give|bring) me|(?:can|could|may) i (?:have|get|order)|a|an|one|two|some|cup of|glass of|bottle of|black|green|hot|cold|sparkling|orange|apple|iced|small|large) )*(?:juice|water|coffee|tea|cola|coke|milk|lemonade|smoothie|soda|latte|espresso|milkshake|cappuccino|chocolate)(?: with (?:milk|sugar|ice))?(?: please| thanks| thank you)?$|^no(?: thanks| thank you)?$",),
        (r"^here(?: please)?$|for here|to go|take ?away|eat (?:it )?(?:here|in)|stay here|with me",),
        (PRICE,),
        (r"(?:^|by |with |in |my |pay |use )(?:cash|card|credit card|debit card|visa|apple pay|kaspi)",r"thanks|thank you"),
    ],
    "school": [
        (r"sorry|apologize|apologies",r"bus|traffic|overslept|because|missed|woke|train|alarm|sick|rain"),
        (r"yes|no|did|didn't|forgot|done|finished|here it is",),
        (r"what|which|do we|is there|can you",r"homework|tomorrow|exercise|page|task|assignment"),
        (r"clear|understand|repeat|again|got it|yes|say that",),
    ],
    "shop": [
        (r"gift|present|for my friend|for a friend",),
        (r"size (?:\d{1,3}|xs|s|m|l|xl|xxl)|small|medium|large|xs|s|m|l|xl|xxl|^\d{1,3}(?: please)?$",),
        (r"like|love|nice|beautiful|great|cool|perfect|yes|no",PRICE),
        (r"yes|no|bag", r"card|cash|money|pay"),
    ],
    "directions": [
        (r"station",r"where|how|way|find|which|directions"),
        (r"left|right|turn|repeat|again|which way",),
        (r"how long|how far|how many minutes|is it far|how much time",),
        (r"thank you|thanks|thank you so much",),
    ],
    "airport": [
        (r"(?:flying|going|fly|headed|bound)? ?to \w+|london|istanbul|dubai|astana|almaty",),
        (r"here|passport|there you go",),
        (r"no|none|one|two|three|four|\d+|only hand|just hand|a bag|a suitcase",),
        (r"window|aisle",),
    ],
}



# «Быстрый ответ»: ученик слышит только реплику и не видит задачу шага, поэтому принимаем любой ответ,
# который подходит к самой реплике: на «Anything to drink?» можно сказать «Yes, please».
NATURAL = {
    ("cafe", 1): r"^(?:yes|yeah|sure|no)\b", ("cafe", 3): r"^(?:yes|no|that's all|nothing)\b", ("cafe", 4): r"cash|card",
    ("school", 0): r"sorry|bus|traffic|overslept|late|sick|alarm|because", ("school", 2): r"^(?:yes|no)\b",
    ("school", 3): r"^(?:yes|no|not)\b", ("shop", 0): r"^(?:yes|no|just)\b|looking for", ("shop", 2): r"^(?:yes|no)\b|like|love|nice|beautiful",
    ("shop", 3): r"^(?:yes|no|sure)\b|bag", ("directions", 0): r"^(?:yes|no)\b|station|where|lost", ("directions", 1): r"^(?:yes|ok|okay|no|thanks?|sure)\b",
    ("directions", 2): r"^(?:ok|okay|thanks?|thank you|great|got it)\b", ("directions", 3): r"^(?:no|yes)\b", ("airport", 1): r"^(?:yes|sure|of course|ok|okay)\b",
    ("airport", 2): r"^(?:yes|no)\b", ("intro", 3): r"^(?:yes|no|not)\b",
}

FILLERS = r"(?:yes|yeah|no|sure|ok|okay|of course|hi|hello|hey|sorry|excuse me|please|and|so|well|great|cool|nice|good|thanks|thank you|oh|wow|let's go|i'd love to)"
WH = r"(?:what|where|when|why|how|who|which|whose)"
AUX = r"(?:do|does|did|is|are|am|was|were|can|could|will|would|have|has|may|should|don't|doesn't|isn't|aren't|can't)"
SUBJECT = r"(?:you|your|he|she|it|its|his|her|we|they|there|this|that|the|a|an|i|my|kate|emma|max|lily|dog|training|ticket|cinema|chess)"


def clean(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9'а-яёәғқңөұүһі]+", " ", text.lower().replace("’", "'")).split())


def question(text: str) -> str | None:
    """Вопрос внутри ответа («Yes! When is the training?» → «when is the training») или None."""
    for clause in re.split(r"(?<=[.!?;,])\s*", text.replace("’", "'")):
        value = clean(clause)
        while (cut := re.sub(rf"^{FILLERS}\b\s*", "", value)) != value:
            value = cut
        if re.match(rf"{WH} (?!i\b)\S+", value) or re.match(rf"{AUX} {SUBJECT}\b", value):
            return value
        if clause.rstrip().endswith("?") and re.search(r"\b(?:you|your|it|he|she|dog)\b", value):
            return value
    return None


# С этих слов название или имя не начинается: «because it is fun», «it is fun», «I play every day».
NOT_A_NAME = (r"(?:i|i'm|you|he|she|it|it's|we|they|yes|no|not|because|so|but|very|really|every|on|at|in|to|from|when|what|where|why|how|who|"
              r"is|are|am|do|does|did|can|my|your|this|that|good|bad|fun|cool|interesting|nice|sometimes|usually|always|never|maybe|thanks?|please|hello|hi|bye|ok|okay)")
_SO = r"^(?:(?:oh|well|yes|hmm|so|ok) )*(?:(?:i think|maybe) )?"
FAVOURITE = (r"(?:(?:my|the) (?:\w+ )?(?:favou?rite|best)(?: (?!is\b)\w+){0,2}(?: is|'s)?|favou?rite \w+(?: is)?|"
             r"(?:it|he|she|this) is(?! an?\b)|(?:it|he|she)'s(?! an?\b))\s+")
PET_NAME = (r"(?:(?:my|its|his|her|the) (?:\w+ |\w+'s )?name(?: is|'s)?|my \w+ is|(?:it|he|she) is(?: called)?(?! an?\b)|(?:it|he|she)'s(?: called)?(?! an?\b)|"
            r"(?:i|we) call (?:it|him|her))\s+")
# Какими глаголами называют любимое: на вопрос о еде «I play football» не ответ.
VERBS = [("game", "play|like|love"), ("sport", "play|do|like|love"), ("food", "eat|cook|like|love"), ("music", "listen to|like|love"),
         ("film", "watch|read|like|love"), ("", "like|love")]


def names_something(value: str, line: str = "") -> bool:
    """В ответе названо что-то конкретное: «My favourite player is Messi», «I love pizza», просто «Dimash»."""
    if re.search(r"\bi (?:don't|do not) (?:have|know|like)\b|\bnobody\b|\bno one\b|\bnothing\b", value):
        return True  # «I don't have a favourite player» — честный ответ на вопрос
    low = line.lower()
    if "its name" in low:
        start = PET_NAME
        if re.match(r"my name\b", value):
            return False
    else:
        verbs = next(v for word, v in VERBS if word in low)
        start = rf"(?:{FAVOURITE}|i(?:'d| would)? (?:really |also |very )?(?:{verbs}|prefer|enjoy)(?: (?:to )?(?:play|listen to|watch|read|eat|playing|listening to|watching|eating))?\s+)"
    rest = re.sub(_SO + start, "", value)
    if not rest or re.match(rf"{NOT_A_NAME}\b", rest):
        return False
    return rest != value or len(rest.split()) <= 4


def kind_of(line: str) -> str | None:
    """Чего ждёт реплика персонажа."""
    low = line.lower()
    if "ask me" in low:
        return "question"
    if "favourite" in low or re.search(r"what (?:sport|music|film|game|food)|what is its name", low):
        return "name"
    if low.startswith("why"):
        return "reason"
    if "do you want to join" in low or "do you want to go?" in low or "let's go on sunday" in low:
        return "agree_and_ask"
    if "for the first time" in low:
        return "past"
    return None


REASON = (r"\b(?:because|it|it's|its|they|fun|interesting|cool|exciting|easy|useful|beautiful|good|great|nice|friends|relax\w*|learn|help\w*)\b"
          r"|\bi (?:can|like|love|want|feel|enjoy)\b")
PAST = (r"\b(?:\d+|ago|last|yesterday|year|years|month|week|summer|winter|started|tried|was|were|first|when i|before|recently|today|never|"
        r"childhood|child|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b")


def right_kind(line: str, text: str) -> bool:
    kind, value = kind_of(line), clean(text)
    if kind == "question":
        return question(text) is not None
    if kind == "name":
        return names_something(value, line)
    if kind == "reason":
        return bool(re.search(REASON, value)) and question(text) is None and not re.search(r"\bmy name\b|\byears old\b", value)
    if kind == "agree_and_ask":
        return question(text) is not None or bool(re.search(r"\b(?:no|sorry|can't|cannot|busy|don't)\b", value))
    if kind == "past":
        return bool(re.search(PAST, value)) and question(text) is None
    return True


def fits(scenario, index, text, name, natural=False):
    """natural — достаточно ответа, который подходит к самой реплике (режим «Быстрый ответ»)."""
    value = clean(text)
    if not value:
        return False
    if (scenario, index) in {("intro", 2), ("airport", 3), ("shop", 1), ("cafe", 0), ("cafe", 2), ("cafe", 4)}:
        if re.search(r"\b(?:not|never|don't|dont|isn't|won't|can't|hate|dislike)\b", value):
            return False
    if natural and re.search(NATURAL.get((scenario, index), r"(?!)"), value):
        return True
    if scenario == "intro":
        if index == 0:
            # Имя можно назвать одним словом: «Aruzhan».
            if value == clean(name) or (len(value.split()) <= 2 and names_something(value) and not re.search(r"\d", value)):
                return True
            if re.search(r"\b(?:i am|i'm) (?:\d|from|fine|good|ok|not|a|ten|eleven|twelve|\w+teen)(?:\b|\d)", value):
                return False
        if index == 2 and len(value.split()) == 1 and names_something(value) and not re.search(r"\d", value):
            return True  # просто название города
        if index == 3:
            return question(text) is not None
    if scenario == "cafe" and index == 0 and re.search(r"\b(?:coffee|tea|water|juice|cola|drink|to go home)\b", value):
        return False
    return all(re.search(rf"(?<![\w'])(?:{pattern})(?![\w'])", value) for pattern in TASKS[scenario][index])


def fits_patterns(groups: list[str], text: str, line: str = "") -> bool:
    """Проверка шага своей темы: каждая группа должна найтись, а вид ответа — подойти к реплике line."""
    if not right_kind(line, text):
        return False
    if kind_of(line) in ("name", "question", "agree_and_ask"):
        return True
    value = " ".join(re.sub(r"[^a-z0-9'а-яёәғқңөұүһі]+", " ", text.lower().replace("’", "'").replace("?", " qmark ")).split())
    if re.search(r"\b(?:not|never|don't|dont|can't|hate)\b", value) and len(value.split()) < 3:
        return False
    return bool(value) and all(re.search(rf"(?<![\w'])(?:{pattern})(?![\w'])", value) for pattern in groups)


# Ответ персонажа на вопрос ученика: на «Where do you live?» нельзя сказать «Yes, I love it!».
REPLIES = [
    (r"(?:what|who).*\bname\b", {"dog": "His name is Rex!"}),
    (r"how old", {"dog": "He is two years old.", "": "I'm thirteen."}),
    (r"(?:what|how) .*\b(?:colou?r|look)", {"dog": "He is brown and white."}),
    (r"what .*\b(?:eat|like|do|play|food|favou?rite)", {"dog": "He likes meat and long walks!", "": "I like music and sport!"}),
    (r"where", {"dog": "He is at home now.", "": "I live near the school."}),
    (r"can (?:i|we)\b", {"": "Of course!"}),
    (r"can you", {"": "Sure, it's easy!"}),
    (r"how (?:often|long)", {"": "Every day after school."}),
    (r"what do you think", {"": "I think it's great!"}),
    (AUX, {"": "Yes, of course!"}),
]


def reply_to(line: str, text: str) -> str | None:
    if kind_of(line) != "question" or not (asked := question(text)):
        return None
    about = "dog" if "dog" in line.lower() else ""
    for pattern, answers in REPLIES:
        if re.match(rf"{pattern}\b", asked) and (answer := answers.get(about) or answers.get("")):
            return answer
    return "Good question! Let me think."
