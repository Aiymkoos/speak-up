import os
import tempfile
import unittest
from pathlib import Path

tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(DATABASE_URL="sqlite:///"+(Path(tmp.name)/"qa.db").as_posix(), LLM_MOCK="true", SEED_DEMO="true")

from fastapi.testclient import TestClient
from app.main import app
from app.content.scenarios import SCENARIOS
from app.intent import fits
from app.exercises import from_bank
from app.schemas import ERROR_CATEGORIES
from app.db import engine


class Studio(unittest.TestCase):
    def test_hints(self):
        for scenario in SCENARIOS:
            for i, step in enumerate(scenario["steps"]):
                for line in step["samples"] + [step["full"]]:
                    with self.subTest(line=line):
                        self.assertTrue(fits(scenario["id"],i,line.replace("{name}","Ana"),"Ana"))

    def test_variants(self):
        from app.routers.practice import accepts
        for key,answer in [("Medium, please.","Large, please!"),("Water, please.","Could I have a glass of water?")]:
            self.assertTrue(accepts(dict(category="context",answer=key),answer))

    def test_context(self):
        self.assertFalse(fits("shop",1,"I have 3 cats",""))
        self.assertFalse(fits("intro",2,"I am not from Kazakhstan",""))
        self.assertFalse(fits("airport",3,"I do not want the window seat",""))
        self.assertTrue(fits("cafe",1,"Can I order water?",""))

    def test_sheets(self):
        for topic in ERROR_CATEGORIES:
            rows = from_bank(topic, "A2", 10).exercises
            self.assertGreaterEqual(len(rows), 3)
            self.assertEqual(len(rows), len(set(row.answer for row in rows)))
            if topic == 'question_form':
                self.assertTrue(all(set(r.answer.lower().split()) & {'do','does'} for r in rows))

    def test_flow(self):
        with TestClient(app) as c:
            def post(path,**kw):
                response=c.post("/api/"+path,json=kw)
                self.assertEqual(response.status_code,200,response.text)
                return response.json()
            def login():
                user=post("auth/student",name="Test learner",class_code="9A-2026")
                c.headers["X-Student-Token"]=user["token"]
                return user["student_id"]
            uid=login()
            for text in ["Я люблю кошек","Я хочу купить билет на поезд в Астану"]:
                phrase=post("construct",native_text=text,level="A2")["phrase"]
                self.assertTrue(post("construct/check",phrase=phrase,student_id=uid,
                                     assembled=[x["id"] for x in phrase["chunks"]])["ok"])
            did=post("dialog/start",student_id=uid,scenario_id="cafe")["dialog_id"]
            def turn(i,line):
                return post("dialog/turn",dialog_id=did,step_index=i,student_text=line,misses=2)
            for i,(bad,good) in enumerate([
                ("My cat sleeps.","Could I have a bowl of soup, please?"),
                ("I hate coffee. My dog drinks water.","Tea, please."),
                ("I live here.","For here, please."),
                ("Nice weather.","How much is it?"),
                ("Thank you!","By card, thank you!")]):
                self.assertEqual(turn(i,bad)["step_index"],i)
                self.assertEqual(turn(i,good)["step_index"],i+1)
            self.assertGreaterEqual(post("dialog/review",dialog_id=did)["total_errors"],5)
            c.headers.update({"X-Class-Code":"9A-2026","X-Teacher-Pin":post("auth/teacher",class_code="9A-2026",pin="1234")["token"]})
            draft=post("practice/draft")
            sid=draft["id"]
            post(f"practice/{sid}/publish")
            login()
            data=c.get("/api/practice/mine").json()
            self.assertTrue(any(s["personal"] for s in data["sets"]))
            self.assertEqual(len(data["phrases"]),2)
            self.assertEqual(data["dialogs"],[did])
            self.assertNotIn("answer", data["sets"][0]["tasks"][0])
            result=post(f"practice/{sid}/submit",answers=[t["answer"] for t in draft["tasks"]])
            self.assertEqual(result["correct"],len(draft["tasks"]))
            self.assertEqual(c.get("/api/practice/teacher").json()[0]["results"][0]["correct"],result["correct"])
            self.assertEqual(c.post("/api/sounds?target=hello", content=bytes(16000)).status_code,422)
        engine.dispose()


class Features(unittest.TestCase):
    """Экспорт, быстрый ответ, серии, лиги, своя тема, ударение, программа, пары."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def login(self, name):
        r = self.client.post("/api/auth/student", json=dict(name=name, class_code="9A-2026"))
        self.assertEqual(r.status_code, 200, r.text)
        return {"X-Student-Token": r.json()["token"]}, r.json()["student_id"]

    @property
    def teacher(self):
        r = self.client.post("/api/auth/teacher", json=dict(class_code="9A-2026", pin="1234"))
        return {"X-Class-Code": "9A-2026", "X-Teacher-Pin": r.json()["token"]}

    def test_export(self):
        import io, zipfile
        c = self.client
        r = c.get("/api/teacher/class/9A-2026/report?days=70", headers=self.teacher)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["totals"]["students"], len(r.json()["students"]))
        x = c.get("/api/teacher/class/9A-2026/report.xlsx?days=0", headers=self.teacher)
        self.assertEqual(x.status_code, 200)
        names = zipfile.ZipFile(io.BytesIO(x.content)).namelist()
        self.assertIn("xl/worksheets/sheet4.xml", names)
        self.assertEqual(c.get("/api/teacher/class/9A-2026/report?days=3", headers=self.teacher).status_code, 422)
        self.assertEqual(c.get("/api/teacher/class/9A-2026/report", headers={"X-Teacher-Pin": "0"}).status_code, 401)

    def test_rapid(self):
        h, _ = self.login("Rapid learner")
        r = self.client.get("/api/rapid/round?level=B1", headers=h).json()
        self.assertEqual(r["seconds"], 5)
        self.assertEqual(len(r["items"]), 8)
        ok = self.client.post("/api/rapid/answer", headers=h, json=dict(
            scenario_id="intro", step_index=2, text="I from Kazakhstan", reaction_ms=1800, seconds=5)).json()
        self.assertTrue(ok["ok"] and ok["in_time"])
        self.assertEqual(ok["errors"][0]["category"], "missing_be")
        late = self.client.post("/api/rapid/answer", headers=h, json=dict(
            scenario_id="intro", step_index=2, text="I am from Almaty", reaction_ms=9000, seconds=5)).json()
        self.assertFalse(late["in_time"])
        self.assertEqual(late["xp"], 0)
        off = self.client.post("/api/rapid/answer", headers=h, json=dict(
            scenario_id="cafe", step_index=3, text="I like dogs", reaction_ms=900, seconds=5)).json()
        self.assertFalse(off["ok"])

    def test_progress_and_league(self):
        from datetime import date
        from app.routers.progress import level_for, streaks
        self.assertEqual(streaks({date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 5)}, date(2026, 1, 5)), (1, 2))
        self.assertEqual(streaks({date(2026, 1, 3), date(2026, 1, 4)}, date(2026, 1, 5)), (2, 2))
        self.assertEqual(streaks(set(), date(2026, 1, 5)), (0, 0))
        self.assertEqual(level_for(0)["n"], 1)
        self.assertEqual(level_for(260)["title"], "Болтун")
        h, _ = self.login("Айдар")
        p = self.client.get("/api/progress/me", headers=h).json()
        self.assertGreater(p["xp"], 0)
        self.assertEqual(len(p["week"]), 7)
        league = self.client.get("/api/league", headers=h).json()
        self.assertEqual(league["total_classes"], 2)
        self.assertTrue(any(row["mine"] for row in league["table"]))
        self.assertTrue(all(row["class_code"] is None for row in league["table"] if not row["mine"]))
        self.assertEqual(self.client.get("/api/teacher/league", headers=self.teacher).status_code, 200)

    def test_custom_topic(self):
        from app.content.topic_packs import PACKS
        from app.intent import fits_patterns
        from app.topics import from_pack, pick_pack
        self.assertEqual(pick_pack("покупаем билет на поезд в Астану"), "ticket")
        self.assertEqual(pick_pack("обсуждаем любимую игру"), "games")
        self.assertIsNone(pick_pack("который час"))
        for key in [*PACKS, "generic"]:
            for i, step in enumerate(from_pack("тема в Шымкент", key)["steps"]):
                for line in step["samples"] + [step["full"]]:
                    self.assertTrue(fits_patterns(step["check"], line.replace("{name}", "Ana")), (key, i, line))
                self.assertFalse(fits_patterns(step["check"], "Привет"), (key, i))
        h, uid = self.login("Topic learner")
        sc = self.client.post("/api/dialog/custom", headers=h, json=dict(topic="покупаем билет на поезд в Шымкент")).json()
        did = self.client.post("/api/dialog/start", headers=h, json=dict(student_id=uid, scenario_id=sc["id"])).json()["dialog_id"]
        r = self.client.post("/api/dialog/turn", headers=h, json=dict(dialog_id=did, step_index=0, student_text="One ticket to Shymkent, please.")).json()
        self.assertTrue(r["fits"])
        other, oid = self.login("Topic stranger")
        self.assertEqual(self.client.post("/api/dialog/start", headers=other, json=dict(student_id=oid, scenario_id=sc["id"])).status_code, 404)

    def test_stress(self):
        from app.routers.sounds import spell_syllables, stress_table
        self.assertEqual(stress_table()["computer"], 1)
        self.assertEqual(stress_table()["teacher"], 0)
        self.assertEqual(spell_syllables("computer", 3), ["com", "pu", "ter"])
        self.assertEqual(spell_syllables("table", 2), ["ta", "ble"])
        self.assertIsNone(spell_syllables("computer", 2))

    def test_curriculum(self):
        from app.content.curriculum import UNITS
        from app.content.scenarios import SCENARIOS_BY_ID
        from app.content.topic_packs import PACKS
        for unit in UNITS.values():
            self.assertTrue(all(s in SCENARIOS_BY_ID for s in unit["scenarios"]), unit["id"])
            self.assertTrue(unit["pack"] is None or unit["pack"] in PACKS, unit["id"])
        c = self.client
        self.assertEqual(c.post("/api/teacher/plan", headers=self.teacher, json=dict(grade=9, unit="5-food")).status_code, 422)
        self.assertEqual(c.post("/api/teacher/plan", headers=self.teacher, json=dict(grade=7, unit="7-restaurants")).status_code, 200)
        h, _ = self.login("Lesson learner")
        self.assertEqual(c.get("/api/curriculum/mine", headers=h).json()["id"], "7-restaurants")
        sc = c.post("/api/curriculum/dialog", headers=h, json={}).json()
        self.assertTrue(sc["title"].startswith("Урок:"))
        self.assertEqual(c.get("/api/rapid/round", headers=h).json()["items"][0]["scenario_id"], "cafe")

    def test_pairs(self):
        from datetime import timedelta
        from app.content.pair_cards import PAIR_CARDS_BY_ID
        from app.db import SessionLocal
        from app.models import PairMessage
        c = self.client
        a, _ = self.login("Pair A")
        b, _ = self.login("Pair B")
        room = c.post("/api/pairs", headers=a, json=dict(card="shop", role=1)).json()
        rid = room["id"]
        self.assertEqual(c.post("/api/pairs/join", headers=a, json=dict(code=room["code"])).status_code, 409)
        self.assertEqual(c.post("/api/pairs/join", headers=b, json=dict(code=room["code"])).json()["role_name"], "Продавец")
        self.assertEqual(c.post(f"/api/pairs/{rid}/say", headers=a, json=dict(text="Hello there")).status_code, 409)
        self.assertEqual(c.post(f"/api/pairs/{rid}/say", headers=b, json=dict(text="Привет")).json()["step"], 0)
        with SessionLocal() as db:
            for m in db.query(PairMessage).filter_by(room_id=rid):
                m.created_at -= timedelta(seconds=40)
            db.commit()
        self.assertIn("Можно сказать", c.get(f"/api/pairs/{rid}", headers=a).json()["messages"][-1]["text"])
        for i, (role, _, hints) in enumerate(PAIR_CARDS_BY_ID["shop"]["turns"]):
            who = b if role == 0 else a
            state = c.post(f"/api/pairs/{rid}/say", headers=who, json=dict(text="I need jacket" if i == 1 else hints[0])).json()
        self.assertEqual(state["status"], "done")
        review = c.get(f"/api/pairs/{rid}", headers=a).json()["review"]
        self.assertGreaterEqual(review["total_errors"], 1)
        stranger, _ = self.login("Pair stranger")
        self.assertEqual(c.get(f"/api/pairs/{rid}", headers=stranger).status_code, 404)
        self.assertEqual(c.get("/api/progress/me", headers=a).json()["totals"]["pairs"], 1)


    def test_login_and_teacher_token(self):
        c = self.client
        for code in ["9а 2026", "9A2026", "9a-2026", " 9А–2026 "]:
            r = c.post("/api/auth/student", json=dict(name="Код ученик", class_code=code))
            self.assertEqual(r.status_code, 200, code)
        session = c.post("/api/auth/teacher", json=dict(class_code="9а 2026", pin="1234")).json()
        self.assertNotIn("pin", session)
        token = {"X-Class-Code": "9A-2026", "X-Teacher-Pin": session["token"]}
        self.assertEqual(c.get("/api/teacher/league", headers=token).status_code, 200)
        other = {"X-Class-Code": "9B-2026", "X-Teacher-Pin": session["token"]}
        self.assertEqual(c.get("/api/teacher/league", headers=other).status_code, 401)
        self.assertEqual(c.get("/api/teacher/league", headers={"X-Class-Code": "9A-2026", "X-Teacher-Pin": "nope"}).status_code, 401)

    def test_topic_preview(self):
        h, uid = self.login("Preview learner")
        p = self.client.post("/api/dialog/custom/preview", headers=h, json=dict(topic="мой день рождения")).json()
        self.assertEqual((p["source"], p["pack"], p["title"]), ("pack", "weekend", "Планы на выходные"))
        g = self.client.post("/api/dialog/custom/preview", headers=h, json=dict(topic="космос и звёзды")).json()
        self.assertEqual(g["source"], "generic")
        sc = self.client.post("/api/dialog/custom", headers=h, json=dict(topic="мой день рождения", pack="generic")).json()
        self.assertEqual(sc["title"], "Своя тема")
        self.assertEqual(self.client.post("/api/dialog/custom", headers=h, json=dict(topic="тема", pack="bad")).status_code, 422)


    def test_all_traps_highlighted(self):
        from app.construct import diagnose
        from app.schemas import Phrase
        phrase = Phrase.model_validate(dict(
            source="bank", native_text="я ходил в магазин вчера", native_lang="ru", end=".", target="I went to the shop yesterday.",
            chunks=[dict(id="c1", text="I", role="who"), dict(id="c2", text="went", role="action"),
                    dict(id="c3", text="to the shop", role="where"), dict(id="c4", text="yesterday", role="when")],
            distractors=[dict(id="d1", text="go", category="tense", replaces="c2", explanation_native="Прошлое: went."),
                         dict(id="d2", text="to shop", category="articles", replaces="c3", explanation_native="Нужен артикль.")],
            native_chunks=[]))
        hint = diagnose(phrase, ["c1", "d1", "d2", "c4"]).hint
        self.assertEqual(hint.highlight, ["d1", "d2"])
        self.assertIn("ещё одна ловушка", hint.explanation_native)
        self.assertEqual(diagnose(phrase, ["c1", "d1", "c3", "c4"]).hint.highlight, ["d1"])

    def test_translate(self):
        from app.translate import by_dictionary
        self.assertEqual(by_dictionary("Nice to meet you, Ana! How old are you?", "Ana"),
                         ("Приятно познакомиться, Ana! Сколько тебе лет?", True))
        self.assertFalse(by_dictionary("Totally new sentence here.", "Ana")[1])
        h, uid = self.login("Translate learner")
        did = self.client.post("/api/dialog/start", headers=h, json=dict(student_id=uid, scenario_id="cafe")).json()["dialog_id"]
        r = self.client.post("/api/dialog/translate", headers=h, json=dict(dialog_id=did, text="Hi! Welcome to Sunny Cafe. What would you like to eat?")).json()
        self.assertEqual(r, {"text": "Здравствуйте! Добро пожаловать в «Солнечное кафе». Что будете есть?", "complete": True})
        r = self.client.post("/api/dialog/translate", headers=h, json=dict(dialog_id=did, text="Anything to drink?", lang="kk")).json()
        self.assertEqual(r, {"text": "Бірдеңе ішесіз бе?", "complete": True})
        other, _ = self.login("Translate stranger")
        self.assertEqual(self.client.post("/api/dialog/translate", headers=other, json=dict(dialog_id=did, text="Hi!")).status_code, 404)


if __name__ == "__main__":
    unittest.main()
