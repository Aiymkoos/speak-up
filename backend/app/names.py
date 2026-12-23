"""Грубые имена в открытом демо-классе: их видят все, кто зашёл на сайт.

Сверяем целые слова, а не куски: Сексенбай, Хуснутдин и Essex — обычные имена и слова.
"""

import re

_RUDE = re.compile("|".join((
    # английский
    r"sex(?:y|i|o)?", r"seks", r"porn\w*", r"fuck\w*", r"fck", r"shit(?:ty|head)?", r"bitch\w*", r"dick(?:head)?", r"pussy", r"penis", r"vagina",
    r"asshole", r"cunt", r"whore", r"slut", r"nigg(?:a|er)s?", r"hitler", r"boobs?", r"tits",
    # русский
    r"секс[аиу]?", r"порн\w*", r"ху[йияею]\w{0,3}", r"хуев\w*", r"хуйн\w*", r"пизд\w*", r"бля(?:ть|дь|ди|ха)?", r"[её]б(?:ать|аный|анат|ан|лан|нутый)",
    r"ебал\w*", r"сука", r"суки", r"сучка", r"шлюх\w*", r"гандон\w*", r"гондон\w*", r"пидор\w*", r"пидар\w*", r"мудак\w*", r"мудил\w*",
    r"залуп\w*", r"жоп\w*", r"говно\w*", r"дерьмо", r"член", r"пенис", r"вагина", r"гитлер", r"дрочи\w*", r"сиськ\w*",
    r"huy", r"hui", r"xuy", r"pizd\w*", r"blya(?:t|d)?", r"suka", r"pidor\w*", r"gandon\w*", r"zhopa", r"jopa", r"ebat", r"eblan", r"mudak",
    # казахский
    r"қотақ\w*", r"котак\w*", r"kotak\w*", r"қотағ\w*", r"сігейін", r"сигейин", r"жәлеп", r"жалеп", r"jalep", r"амыңды", r"көтіңді",
)))
# Обход запрета: s3x, $ex, с латинскими буквами внутри русского слова.
_LEET = str.maketrans("013457@$", "oieastas")
_TO_CYRILLIC = str.maketrans("aceopxykmthb", "асеорхукмтнв")
_TO_LATIN = str.maketrans("асеорхукмтнв", "aceopxykmthb")


def is_rude(name: str) -> bool:
    low = name.casefold().replace("ё", "е")
    forms = {low, low.translate(_LEET)}
    forms |= {f.translate(table) for f in forms for table in (_TO_CYRILLIC, _TO_LATIN)}
    for form in forms:
        words = re.findall(r"[^\W\d_]+", form)
        if len(words) > 2 and all(len(w) == 1 for w in words):  # «s e x»
            words.append("".join(words))
        for word in words:
            squeezed = re.sub(r"(.)\1{2,}", r"\1", word)  # «sexxxx»
            if _RUDE.fullmatch(word) or _RUDE.fullmatch(squeezed):
                return True
    return False
