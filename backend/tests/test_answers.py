"""Проверка ответов в диалогах: по теме проходит, не по теме — нет, хорошие ответы не бракуются."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LLM_MOCK"] = "true"
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app import dialog, intent
from app.content.scenarios import SCENARIOS, SCENARIOS_BY_ID
from app.content.topic_packs import GENERIC, PACKS
from app.grammar import analyze
from app.topics import from_pack

OFF_TOPIC = "I like it because it is fun"


def pack_step(pack, index):
    data = from_pack("тема", pack)
    return data["steps"][index]


def ok(pack, index, text):
    step = pack_step(pack, index)
    return intent.fits_patterns(step["check"], text, step["ai"])


class Answers(unittest.TestCase):
    def test_every_sample_fits(self):
        for key in [*PACKS, "generic"]:
            for step in from_pack("тема", key)["steps"]:
                for line in step["samples"] + [step["full"]]:
                    with self.subTest(pack=key, line=line):
                        self.assertTrue(intent.fits_patterns(step["check"], line, step["ai"]))
        for scenario in SCENARIOS:
            for i, step in enumerate(scenario["steps"]):
                for line in step["samples"] + [step["full"]]:
                    for natural in (False, True):
                        with self.subTest(scene=scenario["id"], line=line, natural=natural):
                            self.assertTrue(intent.fits(scenario["id"], i, line.replace("{name}", "Ana"), "Ana", natural))

    def test_off_topic_in_topics(self):
        for pack, index, text in [
            ("sport", 2, OFF_TOPIC), ("music", 1, OFF_TOPIC), ("movies", 0, OFF_TOPIC), ("food", 0, "I live in Almaty"),
            ("games", 0, "It is fun"), ("games", 3, "I live in Shymkent, it is big city"), ("pets", 3, "I like dogs"),
            ("sport", 3, "I like football"), ("games", 1, "My name is Ali"), ("generic", 3, "I am from Astana"),
        ]:
            with self.subTest(pack=pack, step=index, text=text):
                self.assertFalse(ok(pack, index, text))

    def test_good_in_topics(self):
        for pack, index, text in [
            ("sport", 2, "Messi"), ("sport", 2, "I like Ronaldo because he is fast"), ("sport", 2, "I don't have a favourite player"),
            ("sport", 3, "No, sorry, I am busy"), ("sport", 3, "Yes! When is training?"), ("games", 0, "I love playing Brawl Stars"),
            ("music", 1, "Dimash Kudaibergen"), ("pets", 3, "What does your dog eat?"), ("games", 3, "Who taught you?"),
            ("games", 0, "It's Minecraft"), ("movies", 2, "Harry"), ("food", 0, "I like to eat plov"),
        ]:
            with self.subTest(pack=pack, step=index, text=text):
                self.assertTrue(ok(pack, index, text))

    def test_scenes(self):
        for scene, index, text, expected in [
            ("intro", 3, "I live in Shymkent, it is big city", False), ("intro", 3, "Do you like football?", True),
            ("intro", 3, "What is your favourite colour", True), ("intro", 0, "Aruzhan", True), ("intro", 0, "I name is Aruzhan", True),
            ("intro", 0, "I am fifteen", False), ("intro", 1, "I am 12", True), ("intro", 1, "I have 12 years", True),
            ("intro", 1, "I have 3 cats", False), ("intro", 2, "Shymkent", True), ("intro", 4, "I like pizza", False),
            ("school", 3, "No, I don't understand", True),
        ]:
            with self.subTest(scene=scene, step=index, text=text):
                self.assertIs(intent.fits(scene, index, text, "Ana"), expected)

    def test_rapid_accepts_natural_answers(self):
        for scene, index, text, expected in [
            ("intro", 0, "Aruzhan", True), ("school", 3, "No", True), ("cafe", 1, "Yes, please.", True), ("school", 2, "No, thank you", True),
            ("cafe", 1, "I live in Astana", False), ("directions", 3, "I am twelve", False), ("cafe", 0, "yes", False),
        ]:
            with self.subTest(scene=scene, step=index, text=text):
                self.assertIs(intent.fits(scene, index, text, "Ana", natural=True), expected)

    def test_one_answer_does_not_fit_everywhere(self):
        """Один и тот же ответ не должен подходить ко многим шагам."""
        steps = [(s, i, None) for s in SCENARIOS for i in range(len(s["steps"]))]
        for text, limit in [(OFF_TOPIC, 1), ("My name is Ali", 1), ("I play football every day", 7), ("It is a big city", 1)]:
            hits = [(s["id"], i) for s, i, _ in steps if intent.fits(s["id"], i, text, "Ana")]
            for key in PACKS:
                for i, step in enumerate(from_pack("тема", key)["steps"]):
                    if intent.fits_patterns(step["check"], text, step["ai"]):
                        hits.append((key, i))
            with self.subTest(text=text):
                self.assertLessEqual(len(hits), limit, hits)

    def test_grammar(self):
        for text, fixed in [
            ("I playing football every day", "I play football every day"), ("I playing football now", "I am playing football now"),
            ("she swimming every day", "She swims every day"), ("it is big city", "It is a big city"), ("Yes! When is training?", "Yes! When is the training?"),
            ("Sorry, I am late because bus", "Sorry, I am late because of the bus"), ("on monday", "On Monday"), ("I name is Aruzhan", "My name is Aruzhan"),
            ("He is very good boy", "He is a very good boy"),
        ]:
            with self.subTest(text=text):
                self.assertEqual(analyze(text)[0], fixed)
        for text in ["Do you like football?", "I like swimming.", "It is a big city.", "She is a good friend.", "Sorry, I am late because the bus was late.",
                     "I sing every day.", "It is very interesting.", "My favourite game is Minecraft.", "Because it is fun.", "When is lunch?",
                     "I have two big dogs.", "Good morning, I am playing football now.", "He is my best friend.", "They are good friends."]:
            with self.subTest(text=text):
                self.assertEqual(analyze(text)[1], [])

    def test_other_good_answers_fit(self):
        for scene, index, text in [
            ("cafe", 0, "Two hot dogs and some fries, please"), ("cafe", 0, "I want eat burger"), ("cafe", 1, "No, I'm fine"), ("cafe", 4, "I'll pay in cash"),
            ("intro", 0, "Hello Emma! Timur"), ("intro", 3, "Is London big?"), ("school", 0, "My little brother was sick"), ("school", 1, "Not yet"),
            ("school", 2, "What's the homework?"), ("shop", 0, "My friend has a birthday tomorrow"), ("shop", 1, "I don't know, he is tall"),
            ("directions", 2, "Can I walk there?"), ("airport", 0, "Paris"), ("airport", 3, "I don't mind"),
        ]:
            with self.subTest(text=text):
                self.assertTrue(intent.fits(scene, index, text, "Timur"))
        for scene, index, text in [("cafe", 0, "I want to sleep"), ("cafe", 0, "I want a new phone"), ("cafe", 0, "I like pizza"), ("cafe", 1, "pizza please"),
                                   ("intro", 2, "Seven"), ("airport", 0, "Good morning"), ("shop", 1, "My dog is big")]:
            with self.subTest(text=text):
                self.assertFalse(intent.fits(scene, index, text, "Timur"))

    def test_unrelated_words_do_not_pass(self):
        for pack, index in [("music", 0), ("music", 1), ("sport", 0), ("sport", 2), ("movies", 0), ("movies", 2), ("games", 0)]:
            for text in ["banana", "I don't know", "asdf qwer", "Привет"]:
                with self.subTest(pack=pack, step=index, text=text):
                    self.assertFalse(ok(pack, index, text))
        for pack, index, text in [
            ("food", 0, "I like football"), ("music", 0, "I like football"), ("ticket", 0, "I want to buy a ticket"), ("ticket", 0, "I went to school yesterday"),
            ("ticket", 0, "banana"), ("food", 1, "My father is a doctor"), ("pets", 1, "My father is a doctor"), ("food", 3, "I want to buy a ticket"),
            ("sport", 3, "I don't know"), ("music", 3, "What is your name?"), ("weekend", 3, "I went to school yesterday"),
        ]:
            with self.subTest(pack=pack, step=index, text=text):
                self.assertFalse(ok(pack, index, text))
        for scene, index, text in [("intro", 0, "banana"), ("intro", 0, "I am hungry"), ("intro", 0, "Привет"), ("intro", 2, "banana"), ("airport", 0, "banana"),
                                   ("airport", 0, "I went to school yesterday"), ("school", 0, "My father is a doctor")]:
            with self.subTest(scene=scene, step=index, text=text):
                self.assertFalse(intent.fits(scene, index, text, "Ana"))

    def test_real_names_and_places_still_pass(self):
        for pack, index, text in [
            ("music", 1, "Blackpink"), ("music", 1, "I like Imagine Dragons"), ("music", 0, "I like rock"), ("music", 0, "I don't like music"), ("movies", 0, "Cars"),
            ("movies", 0, "Frozen"), ("games", 0, "Football"), ("games", 0, "Fruit Ninja"), ("sport", 0, "Swimming"), ("food", 0, "Pizza"), ("food", 1, "My dad"),
            ("food", 3, "Soup, please"), ("food", 3, "I'd like pizza"), ("pets", 1, "Snowball"), ("pets", 1, "Its name is Banana"), ("pets", 1, "My cat is Barsik"),
            ("ticket", 0, "Almaty"), ("ticket", 0, "I want to go to London"), ("ticket", 0, "I want to visit Turkistan"), ("ticket", 0, "Two tickets to Taraz, please"),
            ("ticket", 0, "I want go Shymkent"), ("ticket", 0, "New York, please"), ("weekend", 0, "I don't know"),
        ]:
            with self.subTest(pack=pack, step=index, text=text):
                self.assertTrue(ok(pack, index, text))
        for scene, index, text in [("intro", 0, "Аружан"), ("intro", 0, "I am Madina"), ("airport", 0, "I'm going to New York"), ("airport", 0, "To Istanbul"),
                                   ("intro", 2, "Paris"), ("school", 0, "Sorry, I was at the doctor"), ("school", 0, "I went to a doctor")]:
            with self.subTest(scene=scene, step=index, text=text):
                self.assertTrue(intent.fits(scene, index, text, "Ana"))

    def test_clerk_does_not_invent_the_city(self):
        for step in from_pack("билет на поезд в Астану", "ticket")["steps"]:
            for line in step["reactions"]:
                self.assertNotIn("Astana", line)

    def test_side_question_is_not_an_error(self):
        step = SCENARIOS_BY_ID["cafe"]["steps"][0]
        turn = dialog._by_rules(step, "What do you recommend?", "Ana", "cafe", 0)
        self.assertEqual((turn.fits, turn.aside, turn.errors), (False, True, []))
        self.assertFalse(dialog._by_rules(step, "My dog is big", "Ana", "cafe", 0).aside)

    def test_corrections_are_right_english(self):
        for text, fixed in [
            ("I like it. How much it cost?", "I like it. How much does it cost?"), ("Give me a one soup", "Can I have one soup, please?"),
            ("How I can go to station?", "How can I go to the station?"), ("I am forget it in home", "I forgot it at home"),
            ("I looking a present for friend", "I am looking for a present for my friend"), ("How many time it take?", "How much time does it take?"),
            ("What homework on tomorrow?", "What is the homework for tomorrow?"), ("I want eat burger", "I want to eat a burger"),
            ("I don't did my homework", "I didn't do my homework"), ("What we must to do?", "What must we do?"), ("Are you like pizza?", "Do you like pizza?"),
            ("I have two bag", "I have two bags"), ("I no have bags", "I don't have bags"), ("She has 13 years old", "She is 13 years old"),
            ("He not go to school", "He doesn't go to school"), ("Do you can help me?", "Can you help me?"),
        ]:
            with self.subTest(text=text):
                self.assertEqual(analyze(text)[0], fixed)
        for text in ["I want orange juice, please.", "I lost my keys.", "We lost at football yesterday.", "What I like is music.", "When I play football, I am happy.", "I need help.",
                     "Can I have salad, please?", "What size does your friend wear?", "My friend and I are students.", "Would you like a drink?",
                     "He works in a bank.", "I have lived here for 12 years.", "I saw him play football."]:
            with self.subTest(text=text):
                self.assertEqual(analyze(text)[1], [])

    def test_pair_turns(self):
        from app.content.pair_cards import PAIR_CARDS
        from app.routers.pairs import fits_turn
        for card in PAIR_CARDS:
            for i, (_, _, hints) in enumerate(card["turns"]):
                for line in hints:
                    with self.subTest(card=card["id"], line=line):
                        self.assertTrue(fits_turn(card["id"], i, line))
                for line in ["qwe asd", "My dog can fly", "hello hello", "yes yes", "I has two cat", "blah blah blah"]:
                    with self.subTest(card=card["id"], turn=i, line=line):
                        self.assertFalse(fits_turn(card["id"], i, line))

    def test_samples_use_pupils_own_data(self):
        intro = SCENARIOS_BY_ID["intro"]
        turn = dialog._by_rules(intro["steps"][1], "I have 12 years", "Аружан Т.", "intro", 1)
        self.assertTrue(turn.fits)
        self.assertNotIn("fifteen", turn.errors[0].natural)
        turn = dialog._by_rules(intro["steps"][0], "I name is Aruzhan", "Аружан Т.", "intro", 0)
        self.assertTrue(turn.fits)
        self.assertEqual(turn.errors[0].corrected, "My name is Aruzhan")
        self.assertEqual(dialog.english_name("Аружан Т."), "Aruzhan")
        self.assertEqual(dialog.english_name("Ali"), "Ali")


if __name__ == "__main__":
    unittest.main()
