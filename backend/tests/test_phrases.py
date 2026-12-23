"""Конструктор понимает обычные фразы детей, а проверка замечает артикли, to be и время."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LLM_MOCK"] = "true"
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.construct import find_phrase, similar
from app.schemas import ERROR_CATEGORIES
from app.speechcheck import grammar_slips

GOOD = {
    "мы вчера ходили в кино": "We went to the cinema yesterday.", "я люблю футбол": "I love football.",
    "я люблю пиццу": "I love pizza.", "у меня есть собака": "I have a dog.", "мне 13 лет": "I am 13 years old.",
    "моя мама врач": "My mother is a doctor.", "у моего друга есть собака": "My friend has a dog.",
    "я живу в Алматы": "I live in Almaty.", "сегодня холодно": "It is cold today.", "я дома": "I am at home.",
    "ты любишь музыку?": "Do you love music?", "где ты живёшь?": "Where do you live?", "как тебя зовут?": "What is your name?",
    "меня зовут Айым": "My name is Aiym.", "я хочу стать врачом": "I want to be a doctor.", "у меня нет брата": "I don't have a brother.",
    "я встаю в 7 часов": "I get up at 7 o'clock.", "он не пришёл в школу": "He didn't come to school.", "я люблю собак": "I love dogs.",
    "у меня есть брат и сестра": "I have a brother and a sister.", "у меня болит голова": "I have a headache.",
    "менің итім бар": "I have a dog.", "мен 13 жастамын": "I am 13 years old.", "мен кеше дүкенге бардым": "I went to the shop yesterday.",
    "мен Алматыда тұрамын": "I live in Almaty.", "менің анам дәрігер": "My mother is a doctor.", "маған музыка ұнайды": "I like music.",
    "сен қайда тұрасың?": "Where do you live?", "мен сүт ішпеймін": "I don't drink milk.", "менің атым Аружан": "My name is Aruzhan.",
    "мен қазір теледидар көріп отырмын": "I am watching TV now.", "жаңбыр жауып тұр": "It is raining.",
}
# Лучше честно сказать «не понял», чем научить неправильному английскому.
NONSENSE = ["фывап", "кошка", "я я люблю", "дом идет школа", "он люблю чай", "я вчера пойду в школу", "завтра я ходил в кино",
            "я пью пиццу", "я читаю футбол", "мен мен", "ит кітап", "мен кеше барамын", "", "!!!", "😀"]


class Phrases(unittest.TestCase):
    def test_children_phrases(self):
        for text, english in GOOD.items():
            with self.subTest(text=text):
                phrase, lang, unknown = find_phrase(text)
                self.assertIsNotNone(phrase, unknown)
                self.assertEqual(phrase.target, english)
                right = {c.text for c in phrase.chunks}
                for trap in phrase.distractors:
                    self.assertNotIn(trap.text, right)
                self.assertTrue(phrase.distractors, "нет ловушек")

    def test_who_did_it(self):
        for text, english in {
            "Мне подарили котёнка": "I got a kitten.", "Брату подарили велосипед": "My brother got a bike.", "Мама подарила мне книгу": "My mother gave me a book.",
            "Маған велосипед сыйлады": "I got a bike.", "Мы вчера проиграли в футбол": "We lost at football yesterday.", "Мы проиграли": "We lost.",
            "Мой брат играет в телефон весь день": "My brother plays games on his phone all day.", "Сен қайда барасың?": "Where are you going?",
        }.items():
            with self.subTest(text=text):
                self.assertEqual(find_phrase(text)[0].target, english)

    def test_nonsense(self):
        for text in NONSENSE:
            with self.subTest(text=text):
                self.assertIsNone(find_phrase(text)[0])

    def test_unknown_words_are_named(self):
        self.assertEqual(find_phrase("я люблю квантовую физику")[2], ["квантовую"])

    def test_similar_keep_language(self):
        kazakh = set("әғқңөұүһі")
        for _ in range(5):
            self.assertFalse(any(set(line.lower()) & kazakh for line in similar("я хочу дирижабль", "ru", "A2")[0]))
        self.assertEqual(len(similar("мен дирижабль", "kk", "A2")[0]), 4)

    def test_slips(self):
        for target, said, category in [
            ("I have a dog.", "I have dog", "articles"), ("I am from Kazakhstan.", "I from Kazakhstan", "missing_be"),
            ("I went to the shop yesterday.", "I go to the shop yesterday", "tense"), ("He plays football.", "he play football", "third_person_s"),
            ("I went to school.", "I went in school", "prepositions"), ("Do you like music?", "you like music", "question_form"),
        ]:
            with self.subTest(said=said):
                found = [e.category for e in grammar_slips(target, said)]
                self.assertEqual(found, [category])
                self.assertIn(category, ERROR_CATEGORIES)
        for target, said in [("I went to the shop yesterday.", "yesterday I went to the shop"), ("I'm tired.", "I am tired"),
                             ("I am 13 years old.", "i am thirteen years old"), ("I have a dog.", "I have a dog")]:
            self.assertEqual(grammar_slips(target, said), [])


if __name__ == "__main__":
    unittest.main()
