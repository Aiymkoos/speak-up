"""Offline slots for common statements. Preserve the object instead of fuzzy substitution."""
OBJECTS = [
    ("кошек", "мысықтарды", "cats"), ("собак", "иттерді", "dogs"),
    ("музыку", "музыканы", "music"), ("футбол", "футболды", "football"),
    ("пиццу", "пиццаны", "pizza"), ("чай", "шайды", "tea"),
    ("кофе", "кофені", "coffee"), ("книги", "кітаптарды", "books"),
    ("английский", "ағылшын тілін", "English"), ("школу", "мектепті", "school"),
    ("мороженое", "балмұздақты", "ice cream"), ("лето", "жазды", "summer"),
]


def patterns():
    for ru,kk,en in OBJECTS:
        for subject,verb,pronoun,action in [('я','люблю','I','love'),('мы','любим','we','love'),
                                            ('он','любит','he','loves'),('она','любит','she','loves')]:
            entry = dict(end='.', en=[(pronoun,'who'),(action,'action'),(en,'what')],
                         ru=[(subject,'who'),(verb,'action'),(ru,'what')], traps=[])
            if subject == 'я':
                entry['kk']=[('мен','who'),(kk,'what'),('жақсы көремін','action')]
            if action == 'loves':
                entry['traps']=[('love','third_person_s','loves','После he и she добавляем -s.')]
            yield entry
    for ru,kk,en in [('Астану','Астанаға','Astana'),('Алматы','Алматыға','Almaty'),
                     ('Караганду','Қарағандыға','Karaganda'),('Шымкент','Шымкентке','Shymkent')]:
        for transport,vehicle,kind in [('поезд','пойызға','train'),('самолет','ұшаққа','plane'),('автобус','автобусқа','bus')]:
            ticket = f'a {kind} ticket'
            yield dict(end='.', en=[('I','who'),('want to buy','action'),(ticket,'what'),('to '+en,'where')],
                       ru=[('я','who'),('хочу купить','action'),('билет на '+transport,'what'),('в '+ru,'where')],
                       kk=[('мен','who'),(kk,'where'),(vehicle+' билет','what'),('сатып алғым келеді','action')],
                       traps=[(ticket[2:],'articles',ticket,'Перед одним билетом нужен артикль a.')])


def _fixed(end, en, traps, ru='', kk=''):
    """Устойчивая фраза: блоки через «|», роль после двоеточия."""
    split = lambda text: [tuple(part.strip().rsplit(':', 1)) for part in text.split('|')] if text else None
    entry = dict(end=end, en=split(en), traps=traps)
    for lang, text in (('ru', ru), ('kk', kk)):
        if text:
            entry[lang] = split(text)
    return entry


RAIN = 'О погоде говорим через it: it is raining. Дождь здесь не «идёт».'
ILL = 'По-английски боль — это предмет, который «имеют»: I have a …ache.'
FIXED = [
    _fixed('.', 'it:who | is raining:action', [('rain', 'missing_be', 'is raining', RAIN), ('goes', 'literal_translation', None, RAIN)],
           'идет:action | дождь:who', 'жаңбыр:who | жауып тұр:action'),
    _fixed('.', 'it:who | is snowing:action', [('snow', 'missing_be', 'is snowing', 'It is snowing: нужен to be и -ing.')],
           'идет:action | снег:who', 'қар:who | жауып тұр:action'),
    _fixed('.', 'it:who | rained:action | yesterday:when', [('rains', 'tense', 'rained', 'Вчера — прошлое: rained.')],
           'вчера:when | был:action | дождь:who', 'кеше:when | жаңбыр:who | жауды:action'),
    _fixed('.', 'I:who | have:action | a headache:what', [('hurt', 'literal_translation', 'have', ILL), ('headache', 'articles', 'a headache', ILL)],
           'у меня:who | болит:action | голова:what', 'менің:who | басым:what | ауырып тұр:action'),
    _fixed('.', 'I:who | have:action | a stomach ache:what', [('hurt', 'literal_translation', 'have', ILL)],
           'у меня:who | болит:action | живот:what', 'менің:who | ішім:what | ауырып тұр:action'),
    _fixed('.', 'I:who | have:action | a toothache:what', [('hurt', 'literal_translation', 'have', ILL)],
           'у меня:who | болит:action | зуб:what', 'менің:who | тісім:what | ауырып тұр:action'),
    _fixed('.', 'I:who | have:action | a sore throat:what', [('hurt', 'literal_translation', 'have', ILL)],
           'у меня:who | болит:action | горло:what', 'менің:who | тамағым:what | ауырып тұр:action'),
    _fixed('.', 'I:who | was:be | late:what | for school:where',
           [('am', 'tense', 'was', 'Опоздал — это уже случилось: was.'), ('to school', 'prepositions', 'for school', 'Опоздать куда — late for.')],
           'я:who | опоздал:action | в школу:where', 'мен:who | мектепке:where | кешігіп қалдым:action'),
    _fixed('.', 'I:who | was:be | late:what | for school:where',
           [('am', 'tense', 'was', 'Опоздала — это уже случилось: was.'), ('to school', 'prepositions', 'for school', 'Опоздать куда — late for.')],
           'я:who | опоздала:action | в школу:where'),
    _fixed('?', 'how old:how | are:be | you:who',
           [('have', 'literal_translation', 'are', 'Возраст спрашиваем через to be: How old are you?'),
            ('how many years', 'literal_translation', 'how old', '«Сколько лет» — How old, а не How many years.')],
           'сколько:how | тебе:who | лет:how', 'сен:who | неше жастасың:how'),
    _fixed('?', 'who:what | are:be | you:who', [('is', 'other', 'are', 'С you всегда are.')], 'кто:what | ты:who', 'сен:who | кімсің:what'),
    _fixed('?', 'how:how | are:be | you:who', [('is', 'other', 'are', 'С you всегда are.')], 'как:how | дела:who', 'қалың:who | қалай:how'),
    _fixed('?', 'where:where | are:be | you:who | from:where', [('do', 'question_form', 'are', 'Откуда ты? — через to be: Where are you from?')],
           'откуда:where | ты:who', 'сен:who | қайдансың:where'),
    _fixed('?', 'what grade:what | are:be | you:who | in:where', [('do', 'question_form', 'are', 'What grade are you in? — через to be.')],
           'в каком классе:what | ты:who | учишься:action', 'сен:who | қай сыныпта:what | оқисың:action'),
    _fixed('.', 'I:who | have:action | a test:what | tomorrow:when',
           [('test', 'articles', 'a test', 'Одна контрольная — a test.'), ('is', 'literal_translation', 'have', 'У нас контрольная — we have a test.')],
           'у меня:who | завтра:when | контрольная:what', 'менде:who | ертең:when | бақылау жұмысы:what'),
]
FIXED += [_fixed('.', f"I:who | am:be | in {n}th grade:where", [('is', 'other', 'am', 'С I всегда am.'), (f'on {n}th grade', 'prepositions', f'in {n}th grade', 'Учусь в классе — in.')],
                 f'я:who | учусь:action | в {n} классе:where', f'мен:who | {n} сыныпта:where | оқимын:action') for n in range(5, 10)]

FIXED += [
    _fixed('.', 'it:who | is snowing:action | outside:where', [('snow', 'missing_be', 'is snowing', 'It is snowing: нужен to be и -ing.')],
           'на улице:where | идет:action | снег:who', 'далада:where | қар:who | жауып тұр:action'),
    _fixed('.', 'it:who | is raining:action | outside:where', [('rain', 'missing_be', 'is raining', RAIN)],
           'на улице:where | идет:action | дождь:who', 'далада:where | жаңбыр:who | жауып тұр:action'),
    _fixed('.', 'I:who | fell off:action | my bike:what', [('fall off', 'tense', 'fell off', 'Это уже случилось: fall превращается в fell.')],
           'я:who | упал:action | с велосипеда:what', 'мен:who | велосипедтен:what | құлап қалдым:action'),
    _fixed('.', 'I:who | fell off:action | my bike:what', [('fall off', 'tense', 'fell off', 'Это уже случилось: fall превращается в fell.')],
           'я:who | упала:action | с велосипеда:what', ''),
    _fixed('.', 'we:who | moved:action | to a new house:where', [('move', 'tense', 'moved', 'Это уже случилось: moved.')],
           'мы:who | переехали:action | в новый дом:where', 'біз:who | жаңа үйге:where | көштік:action'),
    _fixed('.', 'I:who | don\'t understand:action | anything:what', [('nothing', 'literal_translation', 'anything', 'Отрицание в английском одно: don\'t understand anything.')],
           'я:who | ничего:what | не понимаю:action', 'мен:who | ештеңе:what | түсінбеймін:action'),
    _fixed('.', 'I:who | didn\'t sleep:action | well:how', [('didn\'t slept', 'tense', 'didn\'t sleep', 'Прошлое уже показал didn\'t, поэтому глагол простой: sleep.')],
           'я:who | не выспался:action', 'мен:who | ұйқым қанбады:action'),
    _fixed('.', 'I:who | didn\'t sleep:action | well:how', [('didn\'t slept', 'tense', 'didn\'t sleep', 'Прошлое уже показал didn\'t, поэтому глагол простой: sleep.')],
           'я:who | не выспалась:action', ''),
    _fixed('?', 'can:aux | I:who | sit:action | with you:how', [('to sit', 'other', 'sit', 'После can глагол идёт без to: can I sit.')],
           'можно:aux | я:who | сяду:action | с тобой:how', 'сенімен:how | отыра аламын ба:action'),
    _fixed('.', 'my teacher:who | gave:action | me:what | a five:what', [('to me', 'prepositions', 'me', 'Кому — сразу после глагола и без to: gave me.')],
           'учитель:who | поставил:action | мне:what | пять:what', ''),
    _fixed('.', 'I:who | watch:action | videos:what | on YouTube:where | every evening:when', [('in YouTube', 'prepositions', 'on YouTube', 'Про сайты говорим on: on YouTube.')],
           'я:who | смотрю:action | видео:what | на ютубе:where | каждый вечер:when', 'мен:who | күн сайын кешке:when | ютубтан:where | видео:what | көремін:action'),
    _fixed('.', 'I:who | watch:action | videos:what | on YouTube:where', [('in YouTube', 'prepositions', 'on YouTube', 'Про сайты говорим on: on YouTube.')],
           'я:who | смотрю:action | видео:what | на ютубе:where', 'мен:who | ютубтан:where | видео:what | көремін:action'),
    _fixed('.', 'it:who | was:be | noisy:what | in the lesson:where', [('is', 'tense', 'was', 'Это уже прошло: was.')],
           'на уроке:where | было:be | шумно:what', 'сабақта:where | шу:what | болды:be'),
    _fixed('.', 'we:who | lost:action | the game:what', [('lose', 'tense', 'lost', 'Это уже случилось: lose превращается в lost.')],
           'мы:who | проиграли:action | игру:what', 'біз:who | ойында:what | жеңілдік:action'),
    _fixed('.', 'I:who | like:action | swimming:what', [('swim', 'other', 'swimming', 'Нравится занятие — глагол с -ing: I like swimming.')],
           'мне:who | нравится:action | плавать:what', 'мен:who | суға шомылғанды:what | жақсы көремін:action'),
    _fixed('.', 'my grandmother:who | bakes:action | tasty pies:what', [('bake', 'third_person_s', 'bakes', 'Бабушка — это she, поэтому глагол с -s: bakes.')],
           'бабушка:who | печет:action | вкусные пирожки:what', 'әжем:who | дәмді бәліш:what | пісіреді:action'),
    _fixed('.', 'I:who | am:be | tired of:what | learning words:action', [('learn words', 'other', 'learning words', 'После of глагол идёт с -ing: tired of learning.')],
           'мне:who | надоело:what | учить слова:action', ''),
    _fixed('.', 'he:who | hurt:action | my feelings:what', [('hurted', 'tense', 'hurt', 'Hurt в прошедшем времени не меняется: hurt.')],
           'он:who | обидел:action | меня:what', 'ол:who | мені:what | ренжітті:action'),
    _fixed('.', 'if:how | it:who | rains:action | I:who | will stay:action | at home:where', [('will rain', 'tense', 'rains', 'После if о будущем говорим в настоящем времени: if it rains.')],
           'если:how | будет дождь:action | я:who | останусь:action | дома:where', 'жаңбыр жауса:action | мен:who | үйде:where | қаламын:action'),
]

PATTERNS = FIXED + list(patterns())
