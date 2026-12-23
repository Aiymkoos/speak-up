"""Ролевые карточки для диалога в паре. Реплики идут по очереди: роль 0, роль 1, роль 0…

У каждой реплики: goal — задача по-русски, hints — фразы, которые модератор подскажет на паузе.
"""

PAIR_CARDS: list[dict] = [
    {
        "id": "cafe", "emoji": "🍔", "title": "В кафе",
        "text": "Один ученик официант, другой гость. Гость заказывает еду и напиток, узнаёт цену и платит.",
        "roles": ["Официант", "Гость"],
        "turns": [
            (0, "Поздоровайся и спроси, что гость будет есть", ["Hello! What would you like to eat?", "Good afternoon! Are you ready to order?"]),
            (1, "Закажи блюдо", ["I'd like a burger, please.", "Can I have a pizza, please?"]),
            (0, "Спроси про напиток", ["Anything to drink?", "Would you like a drink?"]),
            (1, "Закажи напиток", ["A cup of tea, please.", "Orange juice, please."]),
            (0, "Уточни: здесь или с собой", ["For here or to go?", "Will you eat here?"]),
            (1, "Ответь и спроси цену", ["For here, please. How much is it?", "To go, please. How much is it?"]),
            (0, "Назови цену", ["It's three thousand tenge.", "That's two thousand five hundred tenge."]),
            (1, "Скажи, как заплатишь, и поблагодари", ["By card, please. Thank you!", "Here you are. Thanks!"]),
        ],
    },
    {
        "id": "intro", "emoji": "👋", "title": "Новый одноклассник",
        "text": "Один ученик новенький в классе, другой знакомится с ним и задаёт вопросы.",
        "roles": ["Новенький", "Одноклассник"],
        "turns": [
            (1, "Поздоровайся и спроси имя", ["Hi! I'm Dana. What's your name?", "Hello! What's your name?"]),
            (0, "Назови имя и скажи, откуда ты", ["My name is Arman. I'm from Shymkent.", "I'm Aliya. I'm from Almaty."]),
            (1, "Спроси, что он любит делать", ["What do you like to do?", "What are your hobbies?"]),
            (0, "Расскажи о хобби и спроси в ответ", ["I like football. And you?", "I love drawing. What about you?"]),
            (1, "Расскажи о своём хобби", ["I like music and dancing.", "I play chess."]),
            (0, "Спроси про школу: какой любимый предмет", ["What is your favourite subject?", "Do you like maths?"]),
            (1, "Ответь и предложи дружить или показать школу", ["My favourite subject is English. Let's be friends!", "I like history. I can show you the school!"]),
            (0, "Поблагодари и согласись", ["Thank you! That's great!", "Thanks, see you tomorrow!"]),
        ],
    },
    {
        "id": "shop", "emoji": "👕", "title": "В магазине одежды",
        "text": "Покупатель ищет одежду, продавец помогает выбрать размер и называет цену.",
        "roles": ["Продавец", "Покупатель"],
        "turns": [
            (0, "Предложи помощь", ["Hello! Can I help you?", "Hi! What are you looking for?"]),
            (1, "Скажи, что ищешь", ["I'm looking for a T-shirt.", "I need a warm jacket."]),
            (0, "Спроси размер и цвет", ["What size are you?", "What colour do you like?"]),
            (1, "Назови размер или цвет", ["Medium, please. Blue, if you have it.", "Size M, please."]),
            (0, "Предложи примерить", ["Here you are. Do you want to try it on?", "This one is nice. Would you like to try it?"]),
            (1, "Скажи, нравится ли, и спроси цену", ["I like it. How much is it?", "It's perfect! How much does it cost?"]),
            (0, "Назови цену", ["It's eight thousand tenge.", "It's five thousand tenge."]),
            (1, "Купи и поблагодари", ["I'll take it. Thank you!", "Here is my card. Thanks!"]),
        ],
    },
    {
        "id": "directions", "emoji": "🗺️", "title": "Как пройти?",
        "text": "Турист ищет дорогу, местный житель объясняет, куда идти.",
        "roles": ["Турист", "Местный житель"],
        "turns": [
            (0, "Вежливо обратись и спроси дорогу", ["Excuse me, where is the museum?", "Sorry, how can I get to the park?"]),
            (1, "Объясни дорогу", ["Go straight and turn left.", "Turn right at the bank."]),
            (0, "Переспроси или уточни", ["Sorry, can you repeat, please?", "Is it near the bus stop?"]),
            (1, "Повтори или уточни", ["Go straight, then turn left. It's next to the bank.", "Yes, it's opposite the bus stop."]),
            (0, "Спроси, далеко ли это", ["Is it far?", "How long does it take?"]),
            (1, "Ответь, сколько идти", ["No, it's about five minutes.", "It's ten minutes on foot."]),
            (0, "Поблагодари", ["Thank you very much!", "Thanks a lot!"]),
            (1, "Ответь на благодарность", ["You're welcome! Have a nice day!", "No problem! Good luck!"]),
        ],
    },
    {
        "id": "weekend", "emoji": "🗓️", "title": "Планы на выходные",
        "text": "Два друга договариваются, что делать в выходные, когда и где встретиться.",
        "roles": ["Друг 1", "Друг 2"],
        "turns": [
            (0, "Спроси о планах на выходные", ["What are you doing on Saturday?", "Do you have plans for the weekend?"]),
            (1, "Ответь и предложи занятие", ["Nothing special. Let's go to the cinema!", "I'm free. Do you want to play football?"]),
            (0, "Согласись или предложи другое", ["Good idea! I love films.", "Sorry, I don't like football. Let's go to the park."]),
            (1, "Предложи время", ["Let's meet at three o'clock.", "Is two o'clock OK for you?"]),
            (0, "Согласись и предложи место", ["OK! Let's meet at the bus stop.", "Great! Where shall we meet?"]),
            (1, "Подтверди место", ["See you at the bus stop!", "Let's meet near the school."]),
            (0, "Спроси, позвать ли ещё друзей", ["Can I invite Dana too?", "Should we call Arman?"]),
            (1, "Ответь и попрощайся", ["Sure! See you on Saturday!", "Yes, of course. Bye!"]),
        ],
    },
]

PAIR_CARDS_BY_ID = {c["id"]: c for c in PAIR_CARDS}

_PRICE = r"how much|price|cost|bill|check"
_MONEY = r"tenge|dollars?|euros?|thousand|hundred|\d{2,}|free|(?:it's|that's|it is|that is) (?:\w+ )?(?:ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|expensive|cheap)"
_THANKS = r"thank|thanks|thx"
_PLACE = r"park|school|cinema|mall|museum|bus stop|station|house|home|cafe|café|centre|center|square|stadium|library|shop|gym|street|yard|there|here|in front of|near|at the|my place|zoo|circus|playground|theatre|beach|pool"
_CLOTHES = (r"t-?shirts?|shirts?|jackets?|jeans|trousers|pants|shorts|dress(?:es)?|skirts?|hoodies?|sweaters?|jumpers?|coats?|caps?|hats?|shoes|boots|trainers|sneakers|"
            r"socks|gloves|scarf|suit|uniform|clothes|tie|belt|bag|backpack|gift|present|something")
_COLOURS = r"black|white|blue|red|green|yellow|pink|grey|gray|brown|purple|orange|dark|light|beige"
_SUBJECTS = r"maths?|english|kazakh|russian|history|geography|biology|physics|chemistry|art|music|pe|sport|it|informatics|literature|science|computer science"
_WAY = r"straight|left|right|turn|next to|opposite|near|behind|between|in front of|cross|corner|over there|this way|that way|bus|street|bridge|traffic lights|follow|map|bank|end of|don't know|not from here|show you"
_YES_NO = r"^(?:yes|no|yeah|sure|ok|okay|of course|great|good idea|sounds)\b"

# Что по смыслу подходит к каждой реплике: достаточно любого совпадения. «food» и «drink» проверяет intent.ordered.
PAIR_CHECKS: dict[str, list[str]] = {
    "cafe": [
        r"(?:what|would|can|may|are you|do you|ready|how can).*(?:eat|order|like|help|have|want|get|menu)|welcome|menu",
        "food",
        r"drink|juice|tea|coffee|water|cola|lemonade|anything else|something else|thirsty",
        "drink",
        r"here|to go|take ?away|take it|with you|anything else|dessert",
        rf"{_PRICE}|\bhere\b|to go|take ?away|take it",
        _MONEY,
        rf"card|cash|kaspi|here you are|here is|pay|{_THANKS}|keep the change",
    ],
    "intro": [
        r"name|and you|who are you|are you new|nice to meet|welcome",
        r"name(?:'s| is)?|i'm (?!fine|good|ok)\w+|i am (?!fine|good|ok)\w+|from|call me",
        r"hobb|(?:what|do|which|how).*(?:like|love|do|play|enjoy|interest|free time|sport|music|read|watch)|favou?rite",
        r"\b(?:i|my)\b.*(?:like|love (?!you)|enjoy|play|hobb|favou?rite|draw|read|dance|sing|swim|watch|listen|cook|interested|do sport|run|ride)|what about you|and you",
        r"\b(?:i|my|me)\b.*(?:like|love (?!you)|enjoy|play|hobb|favou?rite|draw|read|dance|sing|swim|watch|listen|cook|interested|sport|run|ride)|me too|the same",
        rf"subject|lesson|teacher|class|(?:what|which|do|is|are|how).*(?:school|{_SUBJECTS})",
        rf"subject|friends?\b|show you|\b(?:like|love|is|it's|enjoy)\b.*\b(?:{_SUBJECTS})\b|^(?:{_SUBJECTS})\b|{_YES_NO}.*(?:like|love|do|friend|show|don't)|school",
        rf"{_THANKS}|great|cool|yes|ok|okay|of course|sure|with pleasure|see you|friend|nice|good idea|let's",
    ],
    "shop": [
        r"help|looking for|welcome|(?:what|do|would|can).*(?:like|want|need|buy|find)",
        rf"(?:look|need|want|would like|i'd like|buy|have|show|find|search).*(?:{_CLOTHES})|^(?:a |an |some )?(?:\w+ )?(?:{_CLOTHES})(?: please)?$",
        r"size|colou?r|small|medium|large",
        rf"size|small|medium|large|\b(?:xs|s|m|l|xl|xxl)\b|colou?r|(?!.*\b(?:is|are)\b).*(?:{_COLOURS})|\b[34]\d\b",
        r"try|here you are|here is|this one|how about|what about|look at|do you like|fitting room|we have",
        rf"{_PRICE}|\b(?:like|love|fits?)\b (?:it|this|them|the)|(?:it's|it is|they are|this is) (?:\w+ )?(?:perfect|nice|great|good|cool|beautiful|big|small|comfortable|ok)|too (?:big|small|long|short)|{_YES_NO}.*(?:it|like|love|try|thank)",
        _MONEY,
        rf"take it|take them|buy|card|cash|kaspi|pay|here you are|{_THANKS}|too expensive",
    ],
    "directions": [
        rf"(?:where|how|find|looking for|way|lost|know|show|help).*(?:is|are|get|go|to|the|me|{_PLACE})",
        rf"{_WAY}|\bgo\b.*(?:to|along|down|up)",
        rf"repeat|again|sorry|pardon|understand|slowly|(?:is|are|so|then|do|where|which|what|should|can).*(?:{_WAY}|{_PLACE}|far|go)|left\??$|right\??$",
        rf"{_WAY}|\bgo\b|{_PLACE}",
        r"far|how long|how many|how much time|minutes|close|walk|on foot|by bus|distance|take a (?:bus|taxi)",
        r"minutes?|hours?|metres?|meters?|kilomet|\bkm\b|far|close|near|on foot|walk|by bus|quick",
        rf"{_THANKS}|very kind|helpful",
        r"welcome|no problem|not at all|good luck|nice day|good day|my pleasure|any ?time|bye|see you|don't mention|have a (?:nice|good|great)",
    ],
    "weekend": [
        r"plans?\b|(?:what|are|do|is|will|how|where).*(?:weekend|saturday|sunday|tomorrow|friday|free|doing|busy)|let's",
        r"let's|do you want|would you like|we (?:can|could)|how about|what about|shall we|come (?:to|with)|\bi'm (?:free|busy|going)|\bi am (?:free|busy|going)|nothing|no plans|i (?:want|plan|will|would like|have) (?:to|a plan|plans|no)|i'll",
        rf"{_YES_NO}|good idea|great|cool|love (?!you)|let's|sorry|can't|cannot|don't|sounds|would like|i'd like|agree|why not|what about|how about",
        r"o'clock|\bat (?:\d|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|half|noon)|\d|morning|afternoon|evening|after (?:school|lunch|lessons)|saturday|sunday|tomorrow|what time|when|half past|tonight",
        rf"{_YES_NO}.*(?:where|meet|{_PLACE})|where|meet|{_PLACE}",
        rf"see you|meet|{_YES_NO}|{_PLACE}|wait for",
        r"(?:can|should|shall|could|may|do|let's|want|will|maybe|what about|how about|who).*(?:invite|call|come|bring|friends?|join|ask|with us|too|\b[A-Z]?[a-z]+\b too)|invite|friends?\b",
        rf"{_YES_NO}|bye|see you|sorry|not (?:this|today)|just (?:us|you and me|two)|idea",
    ],
}
