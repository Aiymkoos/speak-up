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
