"""Вход, холодные старты, три режима демо, сбои Gemini и странный ввод. База — временный файл."""

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
# Тесты пересоздают таблицы, поэтому рабочую DATABASE_URL не берём никогда.
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or "sqlite:///" + (Path(_tmp.name) / "qa.db").as_posix()
os.environ["LLM_MOCK"] = "true"

import httpx
from fastapi.testclient import TestClient

from app import db as database
from app import llm
from app.config import settings
from app.content.scenarios import SCENARIOS
from app.main import app
from app.schemas import ERROR_CATEGORIES

CODE = "9A-2026"
WRONG_ORDER = ["I", "yesterday", "to the shop", "went"]
CAFE = ["I want cheeseburger", "Give me cola", "For here", "How much it costs?", "By card. Thank you!"]


def cold_start() -> None:
    """Запрос попал на новый экземпляр функции: там своя, только что созданная база."""
    database.Base.metadata.drop_all(database.engine)
    database._ready = False


class Case(unittest.TestCase):
    def setUp(self):
        cold_start()
        self.c = TestClient(app, raise_server_exceptions=False)
        llm._paused_until = 0.0

    def post(self, path, headers=None, status=200, **body):
        r = self.c.post("/api/" + path, json=body, headers=headers)
        self.assertEqual(r.status_code, status, f"{path}: {r.text}")
        return r.json()

    def student(self, name="Тест", code=CODE):
        user = self.post("auth/student", name=name, class_code=code)
        return {"X-Student-Token": user["token"]}, user["student_id"]

    def teacher(self):
        return {"X-Class-Code": CODE, "X-Teacher-Pin": self.post("auth/teacher", class_code=CODE, pin="1234")["token"]}

    def stats(self, headers):
        r = self.c.get(f"/api/teacher/class/{CODE}/stats", headers=headers)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()


class Auth(Case):
    def test_names_and_codes(self):
        for name in ["Тест", "Әлия Ғұмарқызы", "Ann", "О'Коннор-Ким", "  Тест  ", "😀", "я" * 40]:
            for code in [CODE, "9a-2026", " 9А-2026 ", "9а 2026"]:
                with self.subTest(name=name, code=code):
                    h, _ = self.student(name, code)
                    self.assertEqual(self.c.get("/api/progress/me", headers=h).status_code, 200)
        self.assertEqual(self.student("тест")[1], self.student(" ТЕСТ ")[1])
        self.post("auth/student", status=404, name="Тест", class_code="НЕТ-1")

    def test_pin(self):
        for pin in ["1234", 1234, " 1234 "]:
            self.post("auth/teacher", class_code="9a 2026", pin=pin)
        for pin in ["0000", "пинкод", "😀", 99]:
            self.post("auth/teacher", status=401, class_code=CODE, pin=pin)
        self.post("auth/teacher", status=401, class_code="9Z-0000", pin="1234")

    def test_access(self):
        h, _ = self.student()
        fake = {"X-Class-Code": CODE, "X-Teacher-Pin": h["X-Student-Token"]}
        for headers in [{}, h, fake]:
            for path in [f"class/{CODE}/stats", "student/1", f"class/{CODE}/report"]:
                self.assertIn(self.c.get("/api/teacher/" + path, headers=headers).status_code, (401, 422))
            r = self.c.post("/api/teacher/exercises", headers=headers, json=dict(category="missing_be", level="A2", count=5))
            self.assertIn(r.status_code, (401, 422), r.text)
        r = self.c.get(f"/api/teacher/class/{CODE}/stats", headers=fake)
        self.assertEqual(r.status_code, 401)
        for headers in [{}, {"X-Student-Token": "мусор".encode()}, {"X-Student-Token": "a.b"}]:
            self.assertEqual(self.c.get("/api/progress/me", headers=headers).status_code, 401)

    def test_restart_keeps_data(self):
        h, _ = self.student()
        t = self.teacher()
        before = self.stats(t)["totals"]
        database._ready = False  # новый процесс, та же база
        self.assertEqual(self.c.get("/api/progress/me", headers=h).status_code, 200)
        self.assertEqual(self.stats(t)["totals"], before)

    def test_env_values(self):
        from app.config import _database_url, _seconds
        from app.db import _normalize_url

        url = "postgresql://u:p@host/db?sslmode=require"
        for value in [url, f" '{url}' ", f"psql '{url}'", f"DATABASE_URL={url}"]:
            self.assertEqual(_database_url(value), url)
        self.assertEqual(_database_url("мусор"), "")
        self.assertEqual(_normalize_url("postgres://u:p@h/db?pgbouncer=true&sslmode=require"), "postgresql+psycopg://u:p@h/db?sslmode=require")
        self.assertEqual([_seconds(v, 6) for v in ("20s", "", None, "0", "9")], [6, 6, 6, 6, 9])

    def test_health(self):
        body = self.c.get("/api/health").json()
        self.assertTrue(body["ok"] and body["seeded"])
        self.assertEqual(body["db_dialect"], database.engine.dialect.name)


@unittest.skipIf(database.engine.dialect.name != "sqlite", "с Postgres этот режим не включается")
class ColdStart(Case):
    """Vercel без DATABASE_URL: у каждого экземпляра своя база."""

    def setUp(self):
        super().setUp()
        patch = mock.patch.object(settings, "ephemeral_db", True)
        patch.start()
        self.addCleanup(patch.stop)

    def test_sessions_survive(self):
        h, uid = self.student("Әлия")
        t = self.teacher()
        cold_start()
        me = self.c.get("/api/progress/me", headers=h)
        self.assertEqual(me.status_code, 200, me.text)
        self.stats(t)
        self.assertEqual(self.student("Әлия")[1], uid)

    def test_dialog_survives_every_turn(self):
        h, uid = self.student()
        did = self.post("dialog/start", h, student_id=uid, scenario_id="cafe")["dialog_id"]
        self.assertLess(did, 2 ** 53)  # номер без потерь проходит через JavaScript
        errors = []
        for i, line in enumerate(CAFE):
            cold_start()
            r = self.post("dialog/turn", h, dialog_id=did, step_index=i, student_text=line)
            self.assertTrue(r["fits"], line)
            errors += r["errors"]
        cold_start()
        review = self.post("dialog/review", h, dialog_id=did, errors=errors, turns=5, hints_used=2)
        self.assertEqual((len(review["top_errors"]), review["turns"], review["hints_used"]), (3, 5, 2))

    def test_forged_tokens(self):
        h, _ = self.student()
        payload, signature = h["X-Student-Token"].split(".")
        for token in [payload, payload + ".", payload + "." + "0" * 64, "x" + payload + "." + signature]:
            self.assertEqual(self.c.get("/api/progress/me", headers={"X-Student-Token": token}).status_code, 401)
        with mock.patch("app.ephemeral.time.time", return_value=time.time() + 15 * 86400):
            self.assertEqual(self.c.get("/api/progress/me", headers=h).status_code, 401)


class Demo(Case):
    def build(self, phrase, texts):
        ids = {x["text"]: x["id"] for x in phrase["chunks"] + phrase["distractors"]}
        return [ids[t] for t in texts]

    def test_construct(self):
        h, uid = self.student()
        for text in ["Мен кеше дүкенге бардым", "  мен КЕШЕ дүкенге бардым!! ", "Мен кеше дукенге бардым",
                     "Мен кеше дүкенге бардм", "Я вчера ходил в магазин"]:
            phrase = self.post("construct", native_text=text)["phrase"]
            self.assertIsNotNone(phrase, text)
            self.assertEqual(phrase["target"], "I went to the shop yesterday.", text)
        phrase = self.post("construct", native_text="Мен кеше дүкенге бардым")["phrase"]
        total = self.stats(self.teacher())["totals"]["errors"]
        bad = self.post("construct/check", h, student_id=uid, phrase=phrase, assembled=self.build(phrase, WRONG_ORDER))
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["hint"]["category"], "word_order")
        self.assertEqual(self.stats(self.teacher())["totals"]["errors"], total + 1)
        good = self.post("construct/check", h, student_id=uid, phrase=phrase, attempt_id=bad["attempt_id"],
                         assembled=[x["id"] for x in phrase["chunks"]])
        self.assertTrue(good["ok"])
        speech = dict(target=phrase["target"], attempt_id=good["attempt_id"])
        self.assertTrue(self.post("check-sentence", h, spoken="i went to the shop yesterday", **speech)["ok"])
        self.assertFalse(self.post("check-sentence", h, spoken="", **speech)["ok"])

    def test_similar_words_are_not_typos(self):
        for text in ["Мен кеше дүкенге бардың", "Мен ертең дүкенге бардым", "квантовая запутанность", "😀", "???"]:
            body = self.post("construct", native_text=text)
            self.assertFalse(body["found"], text)
            self.assertTrue(body["suggestions"])

    def test_cafe(self):
        h, uid = self.student()
        t = self.teacher()
        total = self.stats(t)["totals"]["errors"]
        did = self.post("dialog/start", h, student_id=uid, scenario_id="cafe")["dialog_id"]
        hints = [self.post("dialog/hint", h, dialog_id=did, step_index=0, hint_level=n) for n in (1, 2, 3, 4)]
        self.assertEqual(len({str(x) for x in hints}), 4)
        for i, line in enumerate(CAFE):
            r = self.post("dialog/turn", h, dialog_id=did, step_index=i, student_text=line)
            self.assertTrue(r["fits"], line)
        self.assertTrue(r["done"])
        top = [e["category"] for e in self.post("dialog/review", h, dialog_id=did)["top_errors"]]
        self.assertEqual(len(top), 3)
        self.assertEqual(len(set(top)), 3)
        self.assertGreaterEqual(self.stats(t)["totals"]["errors"], total + 3)

    def test_all_scenarios(self):
        h, uid = self.student("Ana")
        for s in SCENARIOS:
            did = self.post("dialog/start", h, student_id=uid, scenario_id=s["id"])["dialog_id"]
            for i, step in enumerate(s["steps"]):
                for n in (1, 2, 3, 4):
                    self.post("dialog/hint", h, dialog_id=did, step_index=i, hint_level=n)
                r = self.post("dialog/turn", h, dialog_id=did, step_index=i, student_text=step["full"].replace("{name}", "Ana"))
                self.assertTrue(r["fits"], (s["id"], i))
            self.assertTrue(r["done"], s["id"])
            self.post("dialog/review", h, dialog_id=did)

    def test_teacher_panel(self):
        t = self.teacher()
        stats = self.stats(t)
        aidar = next(s for s in stats["students"] if s["name"].startswith("Айдар"))
        card = self.c.get(f"/api/teacher/student/{aidar['id']}", headers=t)
        self.assertEqual(card.status_code, 200, card.text)
        self.assertEqual(card.json()["categories"][0]["category"], "word_order")
        for category in ERROR_CATEGORIES:
            self.assertGreaterEqual(len(self.post("teacher/exercises", t, category=category, level="A2", count=5)["exercises"]), 3)

    def test_empty_class(self):
        from sqlalchemy import delete, select
        from app.models import Classroom

        self.teacher()
        with database.SessionLocal() as db:
            db.add(Classroom(code="0X-0001", name="Пустой", level="A2", teacher_pin="5555"))
            db.commit()
            self.assertIsNotNone(db.scalar(select(Classroom).where(Classroom.code == "0X-0001")))
        # PIN подходит только к форме входа, панель открывается по токену.
        self.assertEqual(self.c.get("/api/teacher/class/0X-0001/stats", headers={"X-Teacher-Pin": "5555"}).status_code, 401)
        h = {"X-Class-Code": "0X-0001", "X-Teacher-Pin": self.post("auth/teacher", class_code="0X-0001", pin="5555")["token"]}
        for path in ["class/0X-0001/stats", "class/0X-0001/report", "class/0X-0001/report.xlsx", "class/0X-0001/insights", "league"]:
            self.assertEqual(self.c.get("/api/teacher/" + path, headers=h).status_code, 200, path)
        with database.SessionLocal() as db:
            from app.routers.auth import TeacherLogin
            db.execute(delete(TeacherLogin).where(TeacherLogin.classroom_id == select(Classroom.id).where(Classroom.code == "0X-0001").scalar_subquery()))
            db.execute(delete(Classroom).where(Classroom.code == "0X-0001"))
            db.commit()


class Gemini(Case):
    """Ключ есть, но Gemini не отвечает или отвечает ерундой: работаем по банку и правилам."""

    def setUp(self):
        super().setUp()
        for name, value in dict(llm_mock=False, gemini_api_key="test").items():
            patch = mock.patch.object(settings, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_failures(self):
        request = httpx.Request("POST", "https://example.com")
        reply = lambda code, body: httpx.Response(code, json=body, request=request)
        text = lambda value: reply(200, {"candidates": [{"content": {"parts": [{"text": value}]}}]})
        cases = dict(timeout=httpx.ReadTimeout("t"), network=httpx.ConnectError("n"), key=ValueError("k"),
                     limit=reply(429, {}), forbidden=reply(403, {}), broken=reply(500, {}), empty=reply(200, {}),
                     blocked=reply(200, {"candidates": None}), junk=text("не JSON"), wrong=text("{}"))
        h, uid = self.student()
        t = self.teacher()
        for name, result in cases.items():
            with self.subTest(name):
                llm._paused_until = 0.0
                effect = dict(side_effect=result) if isinstance(result, Exception) else dict(return_value=result)
                with mock.patch("app.llm.httpx.post", **effect):
                    self.assertFalse(self.post("construct", native_text="Моя сестра рисует драконов")["found"])
                    llm._paused_until = 0.0
                    did = self.post("dialog/start", h, student_id=uid, scenario_id="cafe")["dialog_id"]
                    self.assertTrue(self.post("dialog/turn", h, dialog_id=did, step_index=0, student_text=CAFE[0])["fits"])
                    llm._paused_until = 0.0
                    self.assertTrue(self.post("teacher/exercises", t, category="missing_be", level="A2", count=5)["exercises"])

    def test_pause_after_failure(self):
        with mock.patch("app.llm.httpx.post", side_effect=httpx.ReadTimeout("t")) as call:
            for _ in range(4):
                self.post("construct", native_text="Моя сестра рисует драконов")
        self.assertEqual(call.call_count, 1)


class Input(Case):
    def test_odd_text(self):
        h, uid = self.student()
        did = self.post("dialog/start", h, student_id=uid, scenario_id="cafe")["dialog_id"]
        odd = [" ", "😀🎉", "привет", "сәлем қалайсың", "\x00", "'; DROP TABLE students;--", "<script>alert(1)</script>",
               "a" * 300, "a " * 150, "i want " * 42, "how much " * 33, "yes " * 75, "!" * 300, "\u202e\ufeff", "x" * 5000]
        for text in odd:
            for path, body in [("dialog/turn", dict(dialog_id=did, step_index=0, student_text=text)),
                               ("construct", dict(native_text=text)),
                               ("auth/student", dict(name=text, class_code=CODE)),
                               ("auth/student", dict(name="Тест", class_code=text)),
                               ("auth/teacher", dict(class_code=CODE, pin=text)),
                               ("check-sentence", dict(target="I went home.", spoken=text))]:
                with self.subTest(path=path, text=text[:20]):
                    began = time.monotonic()
                    r = self.c.post("/api/" + path, json=body, headers=h)
                    self.assertLess(r.status_code, 500, r.text)
                    self.assertLess(time.monotonic() - began, 2)
        self.assertEqual(self.stats(self.teacher())["totals"]["students"] >= 12, True)

    def test_odd_numbers(self):
        h, _ = self.student()
        for value in [-1, 0, 2 ** 31, 2 ** 53, 2 ** 70]:
            for path, body in [("dialog/turn", dict(dialog_id=value, step_index=0, student_text="hi")),
                               ("dialog/turn", dict(dialog_id=1, step_index=value, student_text="hi")),
                               ("dialog/review", dict(dialog_id=value)),
                               ("check-sentence", dict(target="Hi.", spoken="hi", attempt_id=value))]:
                with self.subTest(path=path, value=value):
                    r = self.c.post("/api/" + path, json=body, headers=h)
                    self.assertLess(r.status_code, 500, r.text)
            self.assertLess(self.c.get(f"/api/teacher/student/{value}", headers=self.teacher()).status_code, 500)


if __name__ == "__main__":
    unittest.main()
