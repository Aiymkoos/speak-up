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

PATTERNS = FIXED + list(patterns())
