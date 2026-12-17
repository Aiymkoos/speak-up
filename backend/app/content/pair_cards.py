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
