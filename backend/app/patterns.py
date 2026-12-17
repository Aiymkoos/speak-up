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


PATTERNS = list(patterns())
