"""Банк готовых фраз для режима «Мысль → фраза».

Каждая фраза:
  en     — блоки английской фразы в правильном порядке: (текст, роль).
           Текст в нижнем регистре, кроме I и имён собственных: заглавная буква не должна
           подсказывать, какой блок первый.
  traps  — блоки-ловушки по типичным ошибкам: (текст, категория, какой блок изображает, объяснение).
           None вместо блока — лишнее слово (например, am в «I am agree»).
  ru, kk — та же мысль на родном языке, разбитая на блоки с теми же ролями.

Роли: who — кто, action — действие, be — связка am/is/are, aux — помощник вопроса,
what — что, where — где/куда, when — когда, how — как/с кем/прочее.

Казахские и русские варианты стоит показать учителю-носителю перед демо.
"""

PHRASES: list[dict] = [
    {
        "id": "shop_yesterday", "level": "A1", "end": ".",
        "en": [("I", "who"), ("went", "action"), ("to the shop", "where"), ("yesterday", "when")],
        "traps": [
            ("go", "tense", "went", "Вчера — значит прошлое: go превращается в went."),
            ("to shop", "articles", "to the shop", "Конкретный магазин — the shop, с артиклем the."),
        ],
        "ru": [("Я", "who"), ("вчера", "when"), ("ходил", "action"), ("в магазин", "where")],
        "kk": [("Мен", "who"), ("кеше", "when"), ("дүкенге", "where"), ("бардым", "action")],
    },
    {
        "id": "shop_friend", "level": "A2", "end": ".",
        "en": [("I", "who"), ("went", "action"), ("to the shop", "where"), ("with my friend", "how"), ("yesterday", "when")],
        "traps": [
            ("go", "tense", "went", "Вчера — значит прошлое: go превращается в went."),
            ("with friend", "articles", "with my friend", "По-английски говорят, чей друг: with my friend."),
        ],
        "ru": [("Я", "who"), ("вчера", "when"), ("ходил", "action"), ("в магазин", "where"), ("с другом", "how")],
        "kk": [("Мен", "who"), ("кеше", "when"), ("досыммен", "how"), ("дүкенге", "where"), ("бардым", "action")],
    },
    {
        "id": "student", "level": "A1", "end": ".",
        "en": [("I", "who"), ("am", "be"), ("a student", "what")],
        "traps": [("student", "articles", "a student", "Говоря, кто ты, ставим a: a student.")],
        "ru": [("Я", "who"), ("ученик", "what")],
        "kk": [("Мен", "who"), ("оқушымын", "what")],
    },
    {
        "id": "happy_today", "level": "A1", "end": ".",
        "en": [("she", "who"), ("is", "be"), ("happy", "what"), ("today", "when")],
        "traps": [("are", "other", "is", "С she используем is. Are — для you, we, they.")],
        "ru": [("Она", "who"), ("сегодня", "when"), ("весёлая", "what")],
        "kk": [("Ол", "who"), ("бүгін", "when"), ("көңілді", "what")],
    },
    {
        "id": "from_almaty", "level": "A1", "end": ".",
        "en": [("I", "who"), ("am", "be"), ("from Almaty", "where")],
        "traps": [("is", "other", "am", "С I всегда am: I am.")],
        "ru": [("Я", "who"), ("из Алматы", "where")],
        "kk": [("Мен", "who"), ("Алматыданмын", "where")],
    },
    {
        "id": "age", "level": "A1", "end": ".",
        "en": [("I", "who"), ("am", "be"), ("fifteen years old", "what")],
        "traps": [
            ("have", "literal_translation", "am",
             "Возраст называем через am: I am fifteen. I have 15 years — дословный перевод, так не говорят."),
            ("fifteen years", "literal_translation", "fifteen years old",
             "В конце нужно old: fifteen years old. Или просто: I'm fifteen."),
        ],
        "ru": [("Мне", "who"), ("пятнадцать лет", "what")],
        "kk": [("Маған", "who"), ("он бес жас", "what")],
    },
    {
        "id": "agree", "level": "A2", "end": ".",
        "en": [("I", "who"), ("agree", "action"), ("with you", "how")],
        "traps": [("am", "literal_translation", None, "Agree — это уже глагол «соглашаться», am перед ним не нужен.")],
        "ru": [("Я", "who"), ("согласен", "action"), ("с тобой", "how")],
        "kk": [("Мен", "who"), ("сенімен", "how"), ("келісемін", "action")],
    },
    {
        "id": "dog", "level": "A1", "end": ".",
        "en": [("I", "who"), ("have", "action"), ("a dog", "what")],
        "traps": [("dog", "articles", "a dog", "Одна собака, о которой говоришь впервые, — a dog.")],
        "ru": [("У меня", "who"), ("есть", "action"), ("собака", "what")],
        "kk": [("Менің", "who"), ("итім", "what"), ("бар", "action")],
    },
    {
        "id": "football", "level": "A1", "end": ".",
        "en": [("I", "who"), ("play", "action"), ("football", "what"), ("every day", "when")],
        "traps": [("the football", "articles", "football", "Перед названиями игр артикль не нужен: play football.")],
        "ru": [("Я", "who"), ("каждый день", "when"), ("играю", "action"), ("в футбол", "what")],
        "kk": [("Мен", "who"), ("күнде", "when"), ("футбол", "what"), ("ойнаймын", "action")],
    },
    {
        "id": "mother_tea", "level": "A1", "end": ".",
        "en": [("my mother", "who"), ("likes", "action"), ("tea", "what")],
        "traps": [("like", "third_person_s", "likes", "Мама — это she, поэтому глагол с -s: likes.")],
        "ru": [("Моя мама", "who"), ("любит", "action"), ("чай", "what")],
        "kk": [("Анам", "who"), ("шайды", "what"), ("жақсы көреді", "action")],
    },
    {
        "id": "bus", "level": "A2", "end": ".",
        "en": [("he", "who"), ("goes", "action"), ("to school", "where"), ("by bus", "how")],
        "traps": [("go", "third_person_s", "goes", "После he глагол получает -s/-es: he goes.")],
        "ru": [("Он", "who"), ("ездит", "action"), ("в школу", "where"), ("на автобусе", "how")],
        "kk": [("Ол", "who"), ("мектепке", "where"), ("автобуспен", "how"), ("барады", "action")],
    },
    {
        "id": "pizza_q", "level": "A1", "end": "?",
        "en": [("do", "aux"), ("you", "who"), ("like", "action"), ("pizza", "what")],
        "traps": [("does", "question_form", "do", "С you используем do. Does — только с he, she, it.")],
        "ru": [("Ты", "who"), ("любишь", "action"), ("пиццу", "what")],
        "kk": [("Сен", "who"), ("пиццаны", "what"), ("жақсы көресің бе", "action")],
    },
    {
        "id": "where_live", "level": "A1", "end": "?",
        "en": [("where", "where"), ("do", "aux"), ("you", "who"), ("live", "action")],
        "traps": [("does", "question_form", "do", "С you используем do: Where do you live?")],
        "ru": [("Где", "where"), ("ты", "who"), ("живёшь", "action")],
        "kk": [("Сен", "who"), ("қайда", "where"), ("тұрасың", "action")],
    },
    {
        "id": "how_much", "level": "A2", "end": "?",
        "en": [("how much", "how"), ("does", "aux"), ("it", "who"), ("cost", "action")],
        "traps": [("costs", "question_form", "cost", "После does глагол без -s: does it cost.")],
        "ru": [("Сколько", "how"), ("это", "who"), ("стоит", "action")],
        "kk": [("Бұл", "who"), ("қанша", "how"), ("тұрады", "action")],
    },
    {
        "id": "name_q", "level": "A1", "end": "?",
        "en": [("what", "what"), ("is", "be"), ("your name", "who")],
        "traps": [("how", "literal_translation", "what", "По-английски спрашивают «что твоё имя»: What is your name?")],
        "ru": [("Как", "what"), ("тебя зовут", "who")],
        "kk": [("Сенің атың", "who"), ("кім", "what")],
    },
    {
        "id": "depends", "level": "A2", "end": ".",
        "en": [("it", "who"), ("depends", "action"), ("on the weather", "what")],
        "traps": [("from the weather", "prepositions", "on the weather", "Depend всегда с on: depends on.")],
        "ru": [("Это", "who"), ("зависит", "action"), ("от погоды", "what")],
        "kk": [("Бұл", "who"), ("ауа райына", "what"), ("байланысты", "action")],
    },
    {
        "id": "monday", "level": "A1", "end": ".",
        "en": [("see you", "action"), ("on Monday", "when")],
        "traps": [("in Monday", "prepositions", "on Monday", "С днями недели — on: on Monday. In — для месяцев и лет.")],
        "ru": [("Увидимся", "action"), ("в понедельник", "when")],
        "kk": [("Дүйсенбіде", "when"), ("кездескенше", "action")],
    },
    {
        "id": "at_home", "level": "A1", "end": ".",
        "en": [("I", "who"), ("was", "be"), ("at home", "where"), ("yesterday", "when")],
        "traps": [("in home", "prepositions", "at home", "«Дома» — at home, с предлогом at.")],
        "ru": [("Я", "who"), ("вчера", "when"), ("был", "be"), ("дома", "where")],
        "kk": [("Мен", "who"), ("кеше", "when"), ("үйде", "where"), ("болдым", "be")],
    },
    {
        "id": "waiting", "level": "A2", "end": ".",
        "en": [("I", "who"), ("am waiting", "action"), ("for you", "what")],
        "traps": [("you", "prepositions", "for you", "После wait нужен for: wait for you.")],
        "ru": [("Я", "who"), ("жду", "action"), ("тебя", "what")],
        "kk": [("Мен", "who"), ("сені", "what"), ("күтіп тұрмын", "action")],
    },
    {
        "id": "listen_music", "level": "A1", "end": ".",
        "en": [("I", "who"), ("listen to", "action"), ("music", "what"), ("every evening", "when")],
        "traps": [("listen", "prepositions", "listen to", "После listen нужен to: listen to music.")],
        "ru": [("Я", "who"), ("каждый вечер", "when"), ("слушаю", "action"), ("музыку", "what")],
        "kk": [("Мен", "who"), ("әр кеште", "when"), ("музыка", "what"), ("тыңдаймын", "action")],
    },
    {
        "id": "cinema", "level": "A2", "end": ".",
        "en": [("we", "who"), ("went", "action"), ("to the cinema", "where"), ("last Saturday", "when")],
        "traps": [("go", "tense", "went", "Last Saturday — прошлое: go превращается в went.")],
        "ru": [("Мы", "who"), ("в прошлую субботу", "when"), ("ходили", "action"), ("в кино", "where")],
        "kk": [("Біз", "who"), ("өткен сенбіде", "when"), ("киноға", "where"), ("бардық", "action")],
    },
    {
        "id": "reading_now", "level": "A2", "end": ".",
        "en": [("I", "who"), ("am reading", "action"), ("a book", "what"), ("now", "when")],
        "traps": [("read", "tense", "am reading", "Действие идёт прямо сейчас — нужно am reading.")],
        "ru": [("Сейчас", "when"), ("я", "who"), ("читаю", "action"), ("книгу", "what")],
        "kk": [("Мен", "who"), ("қазір", "when"), ("кітап", "what"), ("оқып отырмын", "action")],
    },
    {
        "id": "lived_since", "level": "B1", "end": ".",
        "en": [("I", "who"), ("have lived", "action"), ("in Almaty", "where"), ("since 2015", "when")],
        "traps": [("am living", "tense", "have lived", "Живёшь с 2015 года и до сих пор — нужно have lived.")],
        "ru": [("Я", "who"), ("живу", "action"), ("в Алматы", "where"), ("с 2015 года", "when")],
        "kk": [("Мен", "who"), ("2015 жылдан бері", "when"), ("Алматыда", "where"), ("тұрамын", "action")],
    },
    {
        "id": "saw_yesterday", "level": "A2", "end": ".",
        "en": [("I", "who"), ("saw", "action"), ("him", "what"), ("yesterday", "when")],
        "traps": [("have seen", "tense", "saw", "С yesterday — Past Simple: saw, а не have seen.")],
        "ru": [("Я", "who"), ("видел", "action"), ("его", "what"), ("вчера", "when")],
        "kk": [("Мен", "who"), ("оны", "what"), ("кеше", "when"), ("көрдім", "action")],
    },
    {
        "id": "coffee", "level": "A1", "end": ".",
        "en": [("I'd like", "action"), ("a coffee", "what"), ("please", "how")],
        "traps": [("coffee", "articles", "a coffee", "Одна чашка кофе — a coffee.")],
        "ru": [("Мне", "who"), ("кофе", "what"), ("пожалуйста", "how")],
    },
    {
        "id": "menu", "level": "A2", "end": "?",
        "en": [("can I have", "action"), ("the menu", "what"), ("please", "how")],
        "traps": [("give me", "literal_translation", "can I have",
                   "Give me звучит грубо. Вежливая просьба — Can I have…, please?")],
        "ru": [("Дайте", "action"), ("меню", "what"), ("пожалуйста", "how")],
    },
    {
        "id": "homework", "level": "A2", "end": ".",
        "en": [("I", "who"), ("do", "action"), ("my homework", "what"), ("after school", "when")],
        "traps": [("make", "literal_translation", "do", "С homework говорят do, а не make: do my homework.")],
        "ru": [("Я", "who"), ("делаю", "action"), ("домашку", "what"), ("после школы", "when")],
        "kk": [("Мен", "who"), ("сабақтан кейін", "when"), ("үй тапсырмасын", "what"), ("орындаймын", "action")],
    },
    {
        "id": "bored", "level": "A2", "end": ".",
        "en": [("I", "who"), ("am", "be"), ("bored", "what")],
        "traps": [("boring", "vocabulary", "bored", "Boring — «скучный» (про фильм). Про своё состояние говорим bored.")],
        "ru": [("Мне", "who"), ("скучно", "what")],
        "kk": [("Менің", "who"), ("ішім пысты", "what")],
    },
    {
        "id": "photo", "level": "A2", "end": "?",
        "en": [("can I take", "action"), ("a photo", "what"), ("here", "where")],
        "traps": [("can I make", "vocabulary", "can I take", "Фотографируют глаголом take: take a photo.")],
        "ru": [("Можно", "action"), ("здесь", "where"), ("сфотографировать", "what")],
    },
    {
        "id": "tell_way", "level": "A2", "end": "?",
        "en": [("can you tell me", "action"), ("the way", "what"), ("to the station", "where")],
        "traps": [("can you say me", "vocabulary", "can you tell me", "Say me не говорят. Правильно — tell me.")],
        "ru": [("Подскажите", "action"), ("дорогу", "what"), ("до вокзала", "where")],
    },
    {
        "id": "sister_meat", "level": "A2", "end": ".",
        "en": [("my sister", "who"), ("doesn't eat", "action"), ("meat", "what")],
        "traps": [("don't eat", "third_person_s", "doesn't eat", "С she отрицание — doesn't, а не don't.")],
        "ru": [("Моя сестра", "who"), ("не ест", "action"), ("мясо", "what")],
        "kk": [("Әпкем", "who"), ("ет", "what"), ("жемейді", "action")],
    },
    {
        "id": "father_bank", "level": "A1", "end": ".",
        "en": [("my father", "who"), ("works", "action"), ("in a bank", "where")],
        "traps": [
            ("work", "third_person_s", "works", "Папа — это he, глагол с -s: works."),
            ("in bank", "articles", "in a bank", "Один банк — a bank: in a bank."),
        ],
        "ru": [("Мой папа", "who"), ("работает", "action"), ("в банке", "where")],
        "kk": [("Әкем", "who"), ("банкте", "where"), ("жұмыс істейді", "action")],
    },
    {
        "id": "why_late", "level": "A2", "end": "?",
        "en": [("why", "how"), ("are", "be"), ("you", "who"), ("late", "what")],
        "traps": [("is", "other", "are", "С you используем are: Why are you late?")],
        "ru": [("Почему", "how"), ("ты", "who"), ("опоздал", "what")],
        "kk": [("Сен", "who"), ("неге", "how"), ("кешіктің", "what")],
    },
    {
        "id": "park_tomorrow", "level": "A2", "end": ".",
        "en": [("we", "who"), ("are going", "action"), ("to the park", "where"), ("tomorrow", "when")],
        "traps": [
            ("go", "tense", "are going", "О планах на завтра говорим are going."),
            ("to park", "articles", "to the park", "Конкретный парк — the park."),
        ],
        "ru": [("Завтра", "when"), ("мы", "who"), ("идём", "action"), ("в парк", "where")],
        "kk": [("Біз", "who"), ("ертең", "when"), ("паркке", "where"), ("барамыз", "action")],
    },
    {
        "id": "always_late", "level": "A2", "end": ".",
        "en": [("I", "who"), ("am", "be"), ("always", "how"), ("late", "what")],
        "traps": [("is", "other", "am", "С I всегда am: I am.")],
        "ru": [("Я", "who"), ("всегда", "how"), ("опаздываю", "what")],
        "kk": [("Мен", "who"), ("әрдайым", "how"), ("кешігемін", "what")],
    },
    {
        "id": "brother_tall", "level": "A2", "end": ".",
        "en": [("my brother", "who"), ("is", "be"), ("very tall", "what")],
        "traps": [("very high", "vocabulary", "very tall", "О росте человека — tall. High — о предметах: a high mountain.")],
        "ru": [("Мой брат", "who"), ("очень высокий", "what")],
        "kk": [("Ағам", "who"), ("өте ұзын бойлы", "what")],
    },
    {
        "id": "hungry_q", "level": "A1", "end": "?",
        "en": [("are", "be"), ("you", "who"), ("hungry", "what")],
        "traps": [("do", "question_form", "are", "С hungry нужен are: Are you hungry? Do — для обычных глаголов.")],
        "ru": [("Ты", "who"), ("голоден", "what")],
    },
    {
        "id": "like_film", "level": "A2", "end": ".",
        "en": [("I", "who"), ("really like", "action"), ("this film", "what")],
        "traps": [("very like", "literal_translation", "really like",
                   "«Очень нравится» дословно не переводится. Скажи I really like или I like it very much.")],
        "ru": [("Мне", "who"), ("очень нравится", "action"), ("этот фильм", "what")],
        "kk": [("Маған", "who"), ("бұл фильм", "what"), ("қатты ұнайды", "action")],
    },
    {
        "id": "arrived", "level": "B1", "end": ".",
        "en": [("we", "who"), ("arrived", "action"), ("in Almaty", "where"), ("in the morning", "when")],
        "traps": [("to Almaty", "prepositions", "in Almaty", "Приехать в город — arrive in, а не to.")],
        "ru": [("Мы", "who"), ("приехали", "action"), ("в Алматы", "where"), ("утром", "when")],
        "kk": [("Біз", "who"), ("Алматыға", "where"), ("таңертең", "when"), ("келдік", "action")],
    },
    {
        "id": "help_q", "level": "A1", "end": "?",
        "en": [("can", "aux"), ("you", "who"), ("help", "action"), ("me", "what")],
        "traps": [("to help", "other", "help", "После can глагол идёт без to: can you help.")],
        "ru": [("Ты", "who"), ("можешь", "aux"), ("мне", "what"), ("помочь", "action")],
        "kk": [("Маған", "what"), ("көмектесе аласың ба", "action")],
    },
]
