"""Подходит ли ответ ученика к шагу диалога — без ИИ, по правилам.

TASKS: у шага несколько групп, нужна каждая; варианты внутри группы через |.
Поверх ключевых слов проверяется вид ответа: на «Кто твой любимый игрок?» нужно имя, а не причина,
на «Спроси меня» нужен вопрос, а не рассказ о себе.
"""
import re

CITIES = (r"kazakhstan|almaty|astana|shymkent|karaganda|aktobe|aktau|atyrau|taraz|pavlodar|semey|oral|uralsk|kostanay|"
          r"kyzylorda|turkistan|taldykorgan|kokshetau|petropavl\w*|oskemen|zhezkazgan|ekibastuz")
PRICE = r"how much|how many (?:is )?it|what.+(?:price|cost|total)|how expensive|(?:bill|check|price) please|(?:have|get|see) the (?:bill|check)|what's the (?:price|total|bill)|(?:do i|i) (?:need to |have to |must )?pay"
# Заказ в кафе: «Two hot dogs and some fries, please». Каждое слово либо из просьбы, либо еда или напиток.
FOOD = (r"pizzas?|sandwich(?:es)?|burgers?|cheeseburgers?|hamburgers?|soups?|fries|chips|salads?|pasta|cakes?|rice|fish|steaks?|sushi|hot ?dogs?|hotdogs?|"
        r"chicken|meat|beef|cheese|eggs?|omelettes?|pancakes?|noodles|spaghetti|bread|toast|cookies?|croissants?|donuts?|doughnuts?|ice cream|nuggets|"
        r"kebabs?|doner|shawarma|plov|pilaf|beshbarmak|manty|lagman|samsa|baursaks?|potato(?:es)?|vegetables|fruits?|apples?|bananas?|pie|dessert|lunch|"
        r"breakfast|dinner|something to eat|food|sausages?|tacos?|wraps?|muffins?|chocolate|porridge")
DRINK = (r"juices?|waters?|coffees?|teas?|colas?|coke|pepsi|fanta|sprite|milk|lemonade|smoothies?|soda|lattes?|espresso|milkshakes?|cappuccino|cocoa|chocolate|kompot|ayran|kumis|"
         r"something to drink|a drink")
ORDER_WORDS = (r"i|i'd|i'll|we|we'd|we'll|me|can|could|may|would|will|want|wants|like|love|have|has|get|take|order|eat|drink|buy|try|give|bring|need|to|"
               r"a|an|the|one|two|three|four|five|some|any|with|without|and|or|of|for|please|yes|yeah|no|sure|ok|okay|just|only|also|maybe|think|hi|hello|"
               r"good|morning|afternoon|thanks|thank|you|it|my|us|cup|cups|glass|glasses|bottle|bottles|can|slice|slices|piece|pieces|portion|bowl|plate|"
               r"big|small|large|medium|little|hot|cold|iced|black|green|white|fresh|sparkling|still|orange|apple|cherry|lemon|tomato|vegetable|"
               r"sugar|ice|sauce|ketchup|friend|today|now|so|very|hungry|thirsty|am|i'm|well|then|\d")
# «I want to sleep», «I want a bike» — это не заказ, хотя начинается так же.
NOT_FOOD = (r"to (?!eat|have|order|try|get|buy|take|drink)\w+|(?:\w+ ){0,2}(?:bike|car|dog|cat|book|pen|pencil|phone|table|map|gift|present|"
            r"t[- ]?shirt|shirt|hoodie|cap|jacket|dress|ticket|seat|bag|friend|brother|sister|teacher|doctor|computer|game|ball|school|home|house|bus|taxi|help|sleep|money)\b")
WANT = (r"(?:(?:can|could|may) (?:i|we) (?:please )?(?:have|get|order|take|try)|(?:give|bring) (?:me|us)|(?:i|we)(?:'d like| would like| wants?| will have|'ll have|'ll take|"
        r" will take|'ll get|'ll try| need))(?: to (?:eat|have|order|try|get|buy|take|drink)| eat| drink)?")
TASKS = {
    "intro": [
        (r"(?:(?:my|i|me) name(?:'s| is)?|call me|i am|i'm) \S+",),
        (r"(?:\d{1,2}|ten|eleven|twelve|\w+teen|twenty)(?: (?:years?|old|and|but|now|from|i|i'm|soon)\b.*)?$",),
        (rf"from \w+|live in \w+|{CITIES}",),
        (r"(?:do|are|have|can|would|is|does|what|where|how|why|when|who) .+",),
        (r"bye|goodbye|see you|see ya|tomorrow|later|yes|sure|ok|okay|of course|friends?",),
    ],
    "cafe": [
        None,  # заказ проверяет ordered()
        None,
        (r"^here(?: please)?$|for here|to go|take ?away|eat (?:it )?(?:here|in)|stay here|with me",),
        (PRICE,),
        (r"cash|card|visa|apple pay|kaspi|qr|by phone|with my phone",),
    ],
    "school": [
        # «What happened?» — причина уже ответ, даже если ученик забыл извиниться.
        (r"bus|traffic|overslept|because (?!it is|it's)|missed|woke|train(?! station)|alarm|sick|ill|rain|snow|weather|taxi|car|accident|(?<!is a )(?:doctor|dentist)|hospital|lost my|forgot my|"
         r"(?:slept|sleeped|got up|get up|wake up) (?:too |very )?(?:long|late)|didn't ring|had to help|headache|stomach ?ache|elevator|lift",),
        (r"yes|yeah|no|not|did|didn't|forgot|forget|done|finished|here it is|here you are",),
        (r"what|what's|which|do we|is there|can you|could you|tell",r"homework|tomorrow|exercise|page|task|assignment|at home|next (?:lesson|time|class)|we (?:\w+ ){0,3}do"),
        (r"clear|understand|understood|repeat|again|got it|yes|yeah|no|ok|okay|say that|(?:which|what) (?:page|exercise)|sure",),
    ],
    "shop": [
        (r"gift|gifts|present|presents|for (?:my|a) (?:\w+ )?(?:friend|mum|mom|mother|dad|father|brother|sister)|birthday",),
        (r"(?:(?:he|she)(?:'s| is)|he|she) (?:\w+ )?(?:tall|big|short|small|thin|slim)|like me|same size|not sure|size (?:\d{1,3}|xs|s|m|l|xl|xxl)|small|medium|large|xs|s|m|l|xl|xxl|^\d{1,3}(?: please)?$",),
        (r"like|likes|love|loves|nice|beautiful|great|cool|perfect|good|pretty|yes|no",PRICE),
        (r"card|cash|money|pay|kaspi|here you are",),
    ],
    "directions": [
        (r"station",r"where|where's|how|way|find|which|directions|looking for|need|show"),
        (r"left|right|turn|repeat|again|which way|where|(?:didn't|don't|can't|did not|do not) (?:hear|understand|catch)|pardon|slowly|got it",),
        (r"how long|how far|how (?:many|much) (?:minutes|time)|far|on foot|walk|near|close|minutes|what time",),
        (r"thank you|thanks|thank you so much",),
    ],
    "airport": [
        None,  # куда летит, проверяет names_place()
        (r"here|passport|there you go",),
        (r"no|none|one|two|three|four|\d+|hand luggage|a (?:big |small )?(?:bag|suitcase|backpack)|only|just",),
        (r"window|aisle|don't mind|do not mind|doesn't matter|any(?: seat)?|either|middle",),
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


def ordered(value: str, goods: str) -> bool:
    """Похоже на заказ: просьба с едой или перечисление блюд, а не «I like pizza» и не «I want a bike»."""
    has = re.search(rf"\b(?:{goods})\b", value)
    if has and re.fullmatch(rf"(?:(?:{goods}|{FOOD}|{DRINK}|{ORDER_WORDS})(?: |$))+", value):
        return not re.match(r"(?:i|we) (?:really )?(?:like|love|have|eat|drink|am)\b", value)
    asked = re.search(rf"\b{WANT}\s+(.+)", value)
    if not asked:
        return False
    # Незнакомое блюдо принимаем: названий еды больше, чем слов в списке.
    return bool(has) or goods == FOOD and not re.match(NOT_FOOD, asked[1]) and not re.search(rf"\b(?:{DRINK})\b", value)


def clean(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9'а-яёәғқңөұүһі]+", " ", text.lower().replace("’", "'")).split())


def question(text: str) -> str | None:
    """Вопрос внутри ответа («Yes! When is the training?» → «when is the training») или None."""
    for clause in re.split(r"(?<=[.!?;,])\s*", text.replace("’", "'")):
        value = clean(clause)
        while (cut := re.sub(rf"^{FILLERS}\b\s*", "", value)) != value:
            value = cut
        if re.match(rf"{WH} (?!i\b)\S+", value) or re.match(rf"{AUX} {SUBJECT}\b", value) or re.match(r"(?:is|are|was|were|does) (?!not\b)\w+ \w+", value):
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
PET_NAME = (r"(?:(?:my|its|his|her|the) (?:\w+ |\w+'s )?name(?: is|'s)?|my \w+ is(?! an?\b)|(?:it|he|she) is(?: called)?(?! an?\b)|(?:it|he|she)'s(?: called)?(?! an?\b)|"
            r"(?:i|we) call (?:it|him|her))\s+")
# Какими глаголами называют любимое: на вопрос о еде «I play football» не ответ.
VERBS = [("game", "play|like|love"), ("sport", "play|do|like|love"), ("food", "eat|cook|like|love"), ("music", "listen to|like|love"),
         ("film", "watch|read|like|love"), ("", "like|love")]


NUMBERS = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\\w+teen|twenty"


# Слова из чужой темы: на вопрос о музыке «banana» или «football» — не ответ. Сверяем ответ целиком: Fruit Ninja — игра.
SPORTS = (r"football|soccer|basketball|volleyball|tennis|swimming|boxing|running|hockey|wrestling|karate|judo|chess|gymnastics|badminton|skating|skiing")
THINGS = (r"cats?|dogs?|tables?|chairs?|books?|pens?|pencils?|phones?|cars?|bags?|school|house|home|bus|teacher|student|doctor|mother|father|mom|mum|dad|"
          r"hello|hi|hungry|thirsty|tired|happy|sad|busy|ready|bored|angry|sick|ill|sorry|late|cold|hot")
MASHED = r"\b(?:(?:asdf|qwer|zxcv|fghj)\w*|bla+h?)\b"
NO_ANSWER = r"(?:(?:sorry|well|hmm|oh) )*(?:i (?:really )?(?:don't|dont|do not) know|i'm not sure|i am not sure|not sure|don't know|no idea|i have no idea)(?: sorry| yet)?"


def off_theme(rest: str, line: str) -> bool:
    """Названо явно не то, о чём спросили: еда вместо музыки, спорт вместо блюда, набор букв."""
    low = line.lower()
    if re.search(MASHED, rest) or not re.search(r"[a-z0-9]", rest):
        return True
    wrong = [] if re.search(r"its name|film|character", low) else [THINGS]  # «Cars» — фильм
    if "food" not in low and "its name" not in low:
        wrong += [FOOD, DRINK]
    if not re.search(r"sport|game", low):
        wrong.append(SPORTS)
    return bool(wrong) and bool(re.fullmatch(rf"(?:an? |the |my )?(?:{'|'.join(wrong)})(?: please)?", rest))


# После to/for чаще стоит не место, а действие или время: «to buy a ticket», «for Monday».
NOT_PLACE = (r"(?:the |a |my )?(?:buy|go|get|have|see|visit|travel|fly|take|do|be|eat|drink|sleep|play|know|ask|make|pay|say|watch|help|speak|talk|come|leave|"
             r"me|you|him|her|it|us|them|one|two|three|\d+|today|tomorrow|morning|evening|afternoon|night|weekend|\w+day|"
             r"school|work|home|bed|shop|class|lesson|ticket|train|bus|plane|airport|station)\b")


def names_place(value: str) -> bool:
    """Названо, куда ехать: «One ticket to Astana», «I want to visit London», просто «Paris, please»."""
    if re.search(r"\b(?:went|yesterday|was|were)\b", value):
        return False
    if re.search(rf"\b(?:{CITIES})\b", value):
        return True
    if any(not re.match(NOT_PLACE, value[m.end():]) for m in re.finditer(r"\b(?:to|for|in|visit) (?=\w)", value)):
        return True
    rest = re.sub(r"^(?:(?:hi|hello|good morning|good afternoon|maybe) )+| please$", "", value)
    return (len(rest.split()) <= 2 and bool(re.search(r"[a-z]", rest)) and not re.search(r"\d", rest)
            and not re.match(rf"(?:{NOT_A_NAME}|{NOT_PLACE}|{NUMBERS}|good|one way|return|sure|tickets?)\b", rest) and not off_theme(rest, ""))


def names_something(value: str, line: str = "") -> bool:
    """В ответе названо что-то конкретное: «My favourite player is Messi», «I love pizza», просто «Dimash»."""
    if re.search(r"\bi (?:don't|do not) (?:have|like)\b|\bnobody\b|\bno one\b|\bnothing\b", value):
        return not re.fullmatch(NO_ANSWER, value)  # «I don't have a favourite player» — честный ответ, «I don't know» — нет
    low = line.lower()
    if "its name" in low:
        start = PET_NAME
        if re.match(r"my name\b", value):
            return False
    else:
        verbs = next(v for word, v in VERBS if word in low)
        start = rf"(?:{FAVOURITE}|i(?:'d| would)? (?:really |also |very )?(?:{verbs}|prefer|enjoy)(?: (?:to )?(?:play|listen to|watch|read|eat|playing|listening to|watching|eating))?\s+)"
    rest = re.sub(_SO + start, "", value)
    if not rest or re.match(rf"{NOT_A_NAME}\b", rest) or off_theme(rest, line):
        return False
    return rest != value or len(rest.split()) <= 4


def kind_of(line: str) -> str | None:
    """Чего ждёт реплика персонажа."""
    low = line.lower()
    if "ask me" in low:
        return "question"
    if "favourite" in low or re.search(r"what (?:sport|music|film|game|food)|what is its name", low):
        return "name"
    if "where would you like to go" in low:
        return "place"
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
    if kind == "place":
        return names_place(value)
    if kind == "name":
        return names_something(value, line)
    if kind == "reason":
        return bool(re.search(REASON, value)) and question(text) is None and not re.search(r"\bmy name\b|\byears old\b", value)
    if kind == "agree_and_ask":
        return question(text) is not None or bool(re.search(r"\b(?:no|sorry|can't|cannot|busy|don't)\b", value)) and not re.fullmatch(NO_ANSWER, value)
    if kind == "past":
        return bool(re.search(PAST, value)) and question(text) is None
    return True


def fits(scenario, index, text, name, natural=False):
    """natural — достаточно ответа, который подходит к самой реплике (режим «Быстрый ответ»)."""
    value = clean(text)
    if not value:
        return False
    # Русское или казахское слово вместо английского ответа. Своё имя кириллицей ученик написать может.
    if not re.search(r"[a-z0-9]", value) and not (scenario == "intro" and index == 0 and not re.match(r"(?:привет|здравствуй|сәлем|салем|не |да\b|нет\b|иә\b|жоқ\b|білмеймін)", value)):
        return False
    if re.search(MASHED, value):
        return False
    if (scenario, index) in {("intro", 2), ("airport", 3), ("shop", 1), ("cafe", 0), ("cafe", 2), ("cafe", 4)} and not re.search(
            r"\b(?:don't|do not) (?:mind|know)\b|\bnot sure\b", value):
        if re.search(r"\b(?:not|never|don't|dont|isn't|won't|can't|hate|dislike)\b", value):
            return False
    if natural and re.search(NATURAL.get((scenario, index), r"(?!)"), value):
        return True
    if scenario == "intro":
        if index == 0:
            value = re.sub(r"^(?:(?:hi|hello|hey|emma|there|good morning|good afternoon|nice to meet you|too) )+", "", value)
            # Имя можно назвать одним словом: «Aruzhan».
            if value == clean(name) or (len(value.split()) <= 2 and (names_something(value) or not re.search(r"[a-z]", value)) and not re.search(r"\d", value)):
                return True
            if re.search(r"\b(?:i am|i'm) (?:\d|hungry|thirsty|tired|happy|sad|busy|ready|bored|angry|sick|ill|sorry|late|from|fine|good|ok|not|a|ten|eleven|twelve|\w+teen)(?:\b|\d)", value):
                return False
        if index == 2 and len(value.split()) == 1 and names_something(value) and not re.search(rf"\d|^(?:{NUMBERS})$", value):
            return True  # просто название города
        if index == 3:
            return question(text) is not None
    if scenario == "airport" and index == 0:
        return names_place(value)
    if scenario == "cafe" and index < 2:
        if index == 1 and re.match(r"no\b(?! (?:it|this|that)\b)", value) and not question(text):
            return True  # «No, I'm fine»
        return ordered(value, (FOOD, DRINK)[index])
    return all(re.search(rf"(?<![\w'])(?:{pattern})(?![\w'])", value) for pattern in TASKS[scenario][index])


# Ученик не выполнил задачу, но ответил к месту: спросил про меню или попросил другой цвет.
# Персонаж отвечает и ждёт дальше. Ошибкой такой ответ не считается.
SIDE = {
    ("cafe", 0): [(r"recommend|suggest|the best|menu|what (?:do|can|have) (?:you|i)|what's (?:good|tasty|new)", "The burgers and the soup are very good today. What would you like?"),
                  (r"(?:do you have|have you got|is there|are there)", "Yes, we do! What would you like to order?"),
                  (r"not (?:very |really )?hungry|nothing", "No problem! Maybe a small cake? What would you like?")],
    ("cafe", 1): [(r"what (?:do|drinks|can|have)|recommend|do you have|menu", "We have tea, juice and lemonade. What would you like to drink?")],
    ("cafe", 3): [(r"(?:can|could) i have|i(?:'d| would) like|please", "Sure, I'll bring it. Do you want to ask about the price?")],
    ("school", 2): [(r"^(?:no|not)\b", "OK! Do you know the homework for tomorrow? You can ask me.")],
    ("shop", 0): [(r"how much|do you have|looking for|i need|want to buy|i want", "Sure! Is it for you or is it a gift for a friend?")],
    ("shop", 1): [(r"do you have|how much|another|colou?r|(?:don't|do not) (?:know|like)", "We have many T-shirts here. What size do you need?")],
    ("shop", 2): [(r"\b(?:in|have) .*(?:black|white|blue|red|green|yellow|pink|grey|gray|another|other)|another|(?:don't|do not) like", "Yes, of course, here is another colour. Do you like it?"),
                  (r"^(?:yes|no)\b|\b(?:like|love|nice|beautiful|great|cool)\b", "I see! Would you like to know the price?")],
    ("shop", 3): [(r"^(?:yes|no)\b|\bbag\b", "OK! How would you like to pay: cash or card?")],
    ("directions", 0): [(r"\b(?:lost|help|yes|where|how)\b", "Don't worry! Where do you want to go?")],
    ("directions", 1): [(r"^(?:yes|ok|okay|thanks?|sure)\b", "Good! Can you repeat the way, please?")],
    ("directions", 2): [(r"^(?:ok|okay|thanks?|thank you|great|good)\b", "You're welcome! Do you want to know how long it takes?")],
}


def side_reply(scenario: str, index: int, text: str) -> str | None:
    """Ответ персонажа на реплику к месту, которая ещё не выполняет задачу шага."""
    value = clean(text)
    return next((answer for pattern, answer in SIDE.get((scenario, index), []) if re.search(rf"(?<![\w'])(?:{pattern})(?![\w'])", value)), None)


def fits_patterns(groups: list[str], text: str, line: str = "") -> bool:
    """Проверка шага своей темы: каждая группа должна найтись, а вид ответа — подойти к реплике line."""
    if not right_kind(line, text):
        return False
    low = clean(text)
    # Прошедшее «I went to school» подходит, только если о прошлом и спросили. Своё имя персонаж уже назвал.
    if re.match(r"(?:i|we) went\b", low) and kind_of(line) != "past" and not re.search(r"\b(?:did|last|yesterday|was|were)\b", line.lower()):
        return False
    if re.match(r"what(?: is|'s) your name$", low) or re.search(MASHED, low):
        return False
    if re.fullmatch(NO_ANSWER, low) and not any("don't know" in group for group in groups):
        return False
    if kind_of(line) in ("name", "question", "agree_and_ask", "place"):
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
