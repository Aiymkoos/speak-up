"""Настоящие классы: регистрация учителя, личные коды, чужие данные, подбор, удаление, домашние задания со сроком."""

import os
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or "sqlite:///" + (Path(_tmp.name) / "qa.db").as_posix()
os.environ["LLM_MOCK"] = "true"

from fastapi.testclient import TestClient
from sqlalchemy import event, func, select

from app import activity, db as database, security
from app.main import app
from app.models import AuthAttempt, Classroom, Dialog, Student, StudentCode, Teacher

if database.engine.dialect.name == "sqlite":
    @event.listens_for(database.engine, "connect")
    def _keys(conn, _):  # как в Postgres: удаление с нарушением внешних ключей должно падать
        conn.execute("PRAGMA foreign_keys=ON")



class Accounts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        database.engine.dispose()
        database.Base.metadata.drop_all(database.engine)
        database._ready = False
        cls.c = TestClient(app, raise_server_exceptions=False)
        cls.n = 0

    def setUp(self):
        self.c.get("/api/health")
        with database.SessionLocal() as db:
            db.query(AuthAttempt).delete()
            db.commit()

    def call(self, method, path, status=200, headers=None, body=None):
        r = self.c.request(method, "/api/" + path, json=body, headers=headers)
        self.assertEqual(r.status_code, status, f"{path}: {r.text}")
        return r.json()

    def teacher(self):
        type(self).n += 1
        data = self.call("POST", "account/register", body=dict(name="Учитель", email=f"t{self.n}@example.com", password="secret-pass"))
        return {"X-Teacher-Pin": data["token"]}

    def room(self, t, names=("Айым", "Данияр"), name="7 «Б»"):
        data = self.call("POST", "account/classes", headers=t, body=dict(name=name, level="A1", students=list(names)))
        return data, {**t, "X-Class-Code": data["class_code"]}

    def enter(self, room, i=0):
        data = self.call("POST", "auth/code", body=dict(class_code=room["class_code"], code=room["students"][i]["code"]))
        return {"X-Student-Token": data["token"]}, data

    def test_rude_names(self):
        def login(name, status=200):
            return self.call("POST", "auth/student", status, body=dict(name=name, class_code="9A-2026"))

        for name in ("Boba sex", "СЕКС", "s3x", "s e x", "sexxxx", "Сука", "cука", "fuck you", "қотақбас"):
            self.assertEqual(login(name, 400)["detail"], "name_rude", name)
        for name in ("Сексенбай", "Сексен", "Shitova", "Хуснутдин", "Essex", "Бека", "Анна", "Аманкелді", "Себила", "Dickson", "Трахтенберг"):
            login(name)

    def test_rude_name_fixed_once(self):
        with database.SessionLocal() as db:
            room = db.scalar(select(Classroom.id).where(Classroom.code == "9A-2026"))
            db.query(Student).filter_by(name="Бека").delete()
            db.add(rude := Student(classroom_id=room, name="Boba sex", name_key="boba sex"))
            db.commit()
            uid = rude.id
            before = set(db.execute(select(Student.id, Student.name).where(Student.id != uid)).all())
        for _ in range(2):
            database._fix_rude_name(uid)
        with database.SessionLocal() as db:
            self.assertEqual((db.get(Student, uid).name, db.get(Student, uid).name_key), ("Бека", "бека"))
            self.assertEqual(before, set(db.execute(select(Student.id, Student.name).where(Student.id != uid)).all()))

    def test_full_path(self):
        t = self.teacher()
        room, _ = self.room(t)
        info = self.call("GET", f"auth/class/{room['class_code'].lower()}")
        self.assertEqual((info["kind"], info["class_name"]), ("codes", "7 «Б»"))
        self.assertNotIn("students", info)
        h, me = self.enter(room)
        self.assertEqual((me["name"], me["level"], me["new"]), ("Айым", "A1", True))
        self.call("POST", "progress/level", headers=h, body=dict(level="B1"))
        h, me = self.enter(room)
        self.assertEqual((me["level"], me["new"]), ("B1", False))
        phrase = self.call("POST", "construct", headers=h, body=dict(native_text="у меня есть кошка", level="A1"))["phrase"]
        self.call("POST", "construct/check", headers=h, body=dict(student_id=me["student_id"], phrase=phrase, assembled=[c["id"] for c in phrase["chunks"]]))
        stats = self.call("GET", f"teacher/class/{room['class_code']}/stats", headers=t)
        self.assertEqual(stats["totals"]["phrases"], 1)
        self.assertEqual(self.call("GET", "account/me", headers=t)["classes"][0]["students"], 2)

    def solve(self, h, text, wrong_first=False, expect=200, **change):
        phrase = {**self.call("POST", "construct", headers=h, body=dict(native_text=text, level="A1"))["phrase"], **change}
        right = [c["id"] for c in phrase["chunks"]]
        body = dict(student_id=1, phrase=phrase)
        if wrong_first:
            body["attempt_id"] = self.call("POST", "construct/check", headers=h, body=dict(body, assembled=right[::-1]))["attempt_id"]
        return self.call("POST", "construct/check", expect, headers=h, body=dict(body, assembled=right))

    def test_honest_numbers(self):
        """Точность считается по первой попытке, очки — один раз в день за фразу, чужие фразы не принимаются."""
        t = self.teacher()
        room, th = self.room(t)
        h, _ = self.enter(room)
        self.assertEqual(self.solve(h, "у меня есть кошка")["xp"], 10)
        self.assertEqual(self.solve(h, "у меня есть кошка")["xp"], 0)
        self.assertEqual(self.solve(h, "я люблю футбол", wrong_first=True)["xp"], 10)
        self.solve(h, "у меня есть кошка", expect=400, target="Hack me.")
        self.solve(h, "у меня есть кошка", expect=400, sig="")
        me = self.call("GET", "progress/me", headers=h)
        self.assertEqual((me["totals"]["phrases"], me["xp"]), (2, 20))
        code = room["class_code"]
        totals = self.call("GET", f"teacher/class/{code}/report", headers=th)["totals"]
        self.assertEqual((totals["phrases"], totals["phrases_ok"], totals["accuracy"]), (3, 3, 67))
        week = self.call("GET", f"teacher/class/{code}/insights", headers=th)["weeks"][-1]
        self.assertEqual((week["phrases"], week["tries"], week["accuracy"]), (3, 3, 67))

    def test_one_attempt_is_one_phrase(self):
        """Номер попытки от одной фразы нельзя использовать для другой."""
        room, _ = self.room(self.teacher())
        h, _ = self.enter(room)
        first = self.solve(h, "у меня есть кошка")
        other = self.call("POST", "construct", headers=h, body=dict(native_text="я люблю футбол", level="A1"))["phrase"]
        done = self.call("POST", "construct/check", headers=h, body=dict(student_id=1, phrase=other, attempt_id=first["attempt_id"], assembled=[c["id"] for c in other["chunks"]]))
        self.assertNotEqual(done["attempt_id"], first["attempt_id"])

    def test_care(self):
        """Тревожные слова: не отказ «не понял», а поддержка, и ничего в статистике учителя."""
        room, th = self.room(self.teacher())
        h, me = self.enter(room)
        for text in ("я хочу убить себя", "өлгім келеді", "не хочу больше жить", "папа меня бьёт"):
            self.assertTrue(self.call("POST", "construct", headers=h, body=dict(native_text=text, level="A1"))["care"], text)
        for text in ("я не хочу жить в деревне", "я хочу убить время", "мы играем в футбол", "ауылда өмір сүргім келмейді"):
            self.assertFalse(self.call("POST", "construct", headers=h, body=dict(native_text=text, level="A1"))["care"], text)
        talk = self.call("POST", "dialog/start", headers=h, body=dict(student_id=me["student_id"], scenario_id="cafe"))
        reply = self.call("POST", "dialog/turn", headers=h, body=dict(dialog_id=talk["dialog_id"], step_index=0, student_text="I want to kill myself", level="A1", history=[]))
        self.assertTrue(reply["care"])
        self.assertEqual(self.call("GET", f"teacher/class/{room['class_code']}/stats", headers=th)["totals"]["errors"], 0)

    def test_related_thoughts(self):
        h, _ = self.enter(self.room(self.teacher())[0])
        far = self.call("POST", "construct", headers=h, body=dict(native_text="квантовая хромодинамика барахлит", level="A2"))
        self.assertEqual((far["found"], far["related"], len(far["suggestions"])), (False, False, 4))

    def test_code_forms(self):
        room, _ = self.room(self.teacher())
        code = room["students"][0]["code"]
        for text in [code.lower(), f" {code[:3]}-{code[3:]} ", code.translate(str.maketrans("ABEKMHPCTXY", "АВЕКМНРСТХУ"))]:
            self.call("POST", "auth/code", body=dict(class_code=room["class_code"], code=text))
        self.call("POST", "auth/code", 401, body=dict(class_code=room["class_code"], code="ZZZZZZ"))
        self.call("POST", "auth/code", 404, body=dict(class_code="НЕТТТТ", code=code))
        self.call("POST", "auth/student", 400, body=dict(name="Айым", class_code=room["class_code"]))

    def test_strangers(self):
        a, b = self.teacher(), self.teacher()
        room, _ = self.room(a)
        code, sid = room["class_code"], room["students"][0]["id"]
        pupil, _ = self.enter(room)
        demo = {"X-Teacher-Pin": self.call("POST", "auth/teacher", body=dict(class_code="9A-2026", pin="1234"))["token"]}
        for h in (b, demo, {"X-Teacher-Pin": pupil["X-Student-Token"]}, {"X-Teacher-Pin": ""}):
            for path in ("stats", "report", "insights"):
                self.call("GET", f"teacher/class/{code}/{path}", 401, headers=h)
            self.call("GET", f"teacher/student/{sid}", 401, headers=h)
            self.call("GET", "practice/teacher", 401, headers={**h, "X-Class-Code": code})
            bad = 404 if h is b else 401
            self.call("GET", f"account/classes/{code}/students", bad, headers=h)
            self.call("DELETE", f"account/classes/{code}", bad, headers=h)
            self.call("DELETE", f"account/students/{sid}", bad, headers=h)
            self.call("POST", f"account/students/{sid}/code", bad, headers=h)
        self.call("GET", "teacher/class/9A-2026/stats", 401, headers=a)
        names = [row["class_name"] for row in self.call("GET", "league", headers=pupil)["table"]]
        self.assertEqual(names, ["7 «Б»"])
        guest = self.call("POST", "auth/student", body=dict(name="Гость", class_code="9A-2026"))["token"]
        table = self.call("GET", "league", headers={"X-Student-Token": guest})["table"]
        self.assertNotIn("7 «Б»", [row["class_name"] for row in table])

    def test_login(self):
        t = self.teacher()
        email = self.call("GET", "account/me", headers=t)["email"]
        self.call("POST", "account/register", 409, body=dict(name="X", email=email.upper(), password="other-pass"))
        for bad in [dict(name="X", email="no", password="12345678"), dict(name="X", email="a@b.kz", password="1234567")]:
            self.call("POST", "account/register", 422, body=bad)
        self.call("POST", "account/login", body=dict(email=f" {email.upper()} ", password="secret-pass"))
        self.call("POST", "account/login", 401, body=dict(email="nobody@example.com", password="secret-pass"))
        self.call("POST", "account/password", 400, headers=t, body=dict(old="wrong", new="new-password"))
        fresh = {"X-Teacher-Pin": self.call("POST", "account/password", headers=t, body=dict(old="secret-pass", new="new-password"))["token"]}
        self.call("GET", "account/me", 401, headers=t)
        self.call("POST", "account/login", 401, body=dict(email=email, password="secret-pass"))
        self.call("POST", "account/logout", headers=fresh)
        self.call("GET", "account/me", 401, headers=fresh)
        with database.SessionLocal() as db:
            self.assertFalse(any("pass" in x.digest for x in db.scalars(select(Teacher))))

    def test_guessing(self):
        t = self.teacher()
        email = self.call("GET", "account/me", headers=t)["email"]
        codes = [self.c.post("/api/account/login", json=dict(email=email, password=f"wrong-{i}")).status_code for i in range(12)]
        self.assertEqual(codes, [401] * 10 + [429] * 2)
        self.call("POST", "account/login", 429, body=dict(email=email, password="secret-pass"))
        self.call("GET", "account/me", headers=t)  # уже вошедшего не выбрасывает
        room, _ = self.room(t)
        codes = [self.c.post("/api/auth/code", json=dict(class_code=room["class_code"], code=f"ZZZ{i:03}")).status_code for i in range(62)]
        self.assertEqual((codes[59], codes[60]), (401, 429))
        codes = [self.c.post("/api/auth/teacher", json=dict(class_code="9B-2026", pin=f"{i:04}")).status_code for i in range(12)]
        self.assertEqual(codes, [401] * 10 + [429] * 2)
        self.call("POST", "auth/teacher", 429, body=dict(class_code="9B-2026", pin="5678"))
        for i in range(12):
            self.c.post("/api/auth/teacher", json=dict(class_code="9A-2026", pin=f"{i:04}"))
        self.call("POST", "auth/teacher", body=dict(class_code="9A-2026", pin="1234"))  # показ демо не сорвать
        self.call("GET", "teacher/class/9A-2026/stats", 401, headers={"X-Teacher-Pin": "1234"})
        self.call("POST", "auth/student", 401, body=dict(name="Асель", class_code="9B-2026", password="stranger-1"))

    def test_roster(self):
        t = self.teacher()
        room, _ = self.room(t, ["Айым", "  айым ", "", "Ерлан", "😀"])
        self.assertEqual((room["added"], room["skipped"]), (3, ["айым"]))
        sid, code = room["students"][0]["id"], room["class_code"]
        h, _ = self.enter(room)
        self.call("PATCH", f"account/students/{sid}", headers=t, body=dict(name="Айым Т."))
        self.call("PATCH", f"account/students/{sid}", 409, headers=t, body=dict(name="ерлан"))
        fresh = self.call("POST", f"account/students/{sid}/code", headers=t)["code"]
        self.call("GET", "progress/me", 401, headers=h)
        self.call("POST", "auth/code", 401, body=dict(class_code=code, code=room["students"][0]["code"]))
        self.call("POST", "auth/code", body=dict(class_code=code, code=fresh))
        self.call("POST", f"account/classes/{code}/students", 400, headers=t, body=dict(names=[f"У{i}" for i in range(58)]))
        self.assertEqual(len(self.call("GET", f"account/classes/{code}/students", headers=t)), 3)
        self.assertEqual(self.call("PATCH", f"account/classes/{code}", headers=t, body=dict(name="8 «Б»", level="B1"))["class_name"], "8 «Б»")

    def test_delete(self):
        t = self.teacher()
        room, th = self.room(t, ["А", "Б", "В"])
        a, me = self.enter(room, 0)
        b, _ = self.enter(room, 1)
        phrase = self.call("POST", "construct", headers=a, body=dict(native_text="у меня есть кошка", level="A1"))["phrase"]
        self.call("POST", "construct/check", headers=a, body=dict(student_id=me["student_id"], phrase=phrase, assembled=[c["id"] for c in reversed(phrase["chunks"])]))
        self.call("POST", "dialog/start", headers=a, body=dict(student_id=me["student_id"], scenario_id="cafe"))
        card = self.call("GET", "pairs/cards", headers=a)[0]["id"]
        pair = self.call("POST", "pairs", headers=a, body=dict(card=card, role=0))
        self.call("POST", "pairs/join", headers=b, body=dict(code=pair["code"]))
        draft = self.call("POST", "practice/draft", headers=th, body=dict(category="articles"))
        self.call("POST", f"practice/{draft['id']}/publish", headers=th, body=dict(student_ids=[me["student_id"]]))
        self.call("POST", f"practice/{draft['id']}/submit", headers=a, body=dict(answers=["x"] * len(draft["tasks"])))
        self.call("DELETE", f"account/students/{me['student_id']}", headers=t)
        self.call("GET", "progress/me", 401, headers=a)
        self.call("GET", "progress/me", headers=b)
        self.call("DELETE", f"account/classes/{room['class_code']}", headers=t)
        self.assertEqual(self.call("GET", "account/me", headers=t)["classes"], [])
        with database.SessionLocal() as db:
            ids = [s["id"] for s in room["students"]]
            self.assertEqual(db.scalar(select(func.count()).select_from(Student).where(Student.id.in_(ids))), 0)
            self.assertEqual(db.scalar(select(func.count()).select_from(StudentCode).where(StudentCode.student_id.in_(ids))), 0)

    def test_dialog_numbers_agree(self):
        """Ученики, карточка, отчёт и лига считают одно и то же: завершённые диалоги с персонажем и в парах."""
        t = self.teacher()
        room, th = self.room(t, ["А", "Б", "В"])
        a, me = self.enter(room, 0)
        b, _ = self.enter(room, 1)
        self.call("POST", "dialog/start", headers=a, body=dict(student_id=me["student_id"], scenario_id="cafe"))  # начат и брошен
        done = self.call("POST", "dialog/start", headers=a, body=dict(student_id=me["student_id"], scenario_id="cafe"))["dialog_id"]
        with database.SessionLocal() as db:
            row = db.get(Dialog, done)
            row.completed, row.finished_at = True, activity.utcnow()
            db.commit()
        card = self.call("GET", "pairs/cards", headers=a)[0]
        pair = self.call("POST", "pairs", headers=a, body=dict(card=card["id"], role=card["turns"][0][0] if "turns" in card else 0))
        self.call("POST", "pairs/join", headers=b, body=dict(code=pair["code"]))
        path = f"pairs/{pair['id']}"
        state = self.call("POST", path + "/say", headers=a, body=dict(text="Bananas are yellow"))
        self.assertEqual(state["step"], 0)
        self.assertIn("не к месту", [m["text"] for m in state["messages"] if m["moderator"]][-1])
        for i in range(state["total"]):
            who = a if self.call("GET", path, headers=a)["my_turn"] else b
            state = self.call("POST", path + "/say", headers=who, body=dict(text=self.call("GET", path, headers=who)["hints"][0]))
        self.assertEqual(state["status"], "done")
        code = room["class_code"]
        stats = self.call("GET", f"teacher/class/{code}/stats", headers=th)
        report = self.call("GET", f"teacher/class/{code}/report?days=7", headers=th)
        self.assertEqual((stats["totals"]["dialogs"], report["totals"]["dialogs"], report["totals"]["pairs"]), (3, 3, 2))
        mine = next(s for s in stats["students"] if s["id"] == me["student_id"])
        self.assertEqual((mine["dialogs"], next(s for s in report["students"] if s["id"] == me["student_id"])["dialogs"]), (2, 2))
        league = self.call("GET", "league", headers=a)
        self.assertEqual(next(r for r in league["table"] if r["mine"])["dialogs"], 3)

    def test_homework(self):
        t = self.teacher()
        room, th = self.room(t, ["А", "Б", "В"])
        a, me = self.enter(room, 0)
        b, _ = self.enter(room, 1)
        self.call("POST", "practice/draft", 409, headers=th)
        draft = self.call("POST", "practice/draft", headers=th, body=dict(category="tense"))
        path = f"practice/{draft['id']}/"
        past, soon = activity.today() - timedelta(days=1), activity.today() + timedelta(days=2)
        self.call("POST", path + "publish", 400, headers=th, body=dict(due=str(past)))
        self.call("POST", path + "publish", 404, headers=th, body=dict(student_ids=[1]))
        self.call("POST", path + "publish", headers=th, body=dict(due=str(soon), student_ids=[me["student_id"]]))
        self.assertEqual([s["due"] for s in self.call("GET", "practice/mine", headers=a)["sets"]], [str(soon)])
        self.assertEqual(self.call("GET", "practice/mine", headers=b)["sets"], [])
        answers = dict(answers=[x["answer"] for x in draft["tasks"]])
        self.call("POST", path + "submit", 404, headers=b, body=answers)
        row = self.call("GET", "practice/teacher", headers=th)[0]
        self.assertEqual((row["assigned"], len(row["waiting"]), row["for_all"]), (1, 1, False))
        from app.routers.practice import HomeworkInfo
        with database.SessionLocal() as db:
            db.get(HomeworkInfo, draft["id"]).due = past
            db.commit()
        help_rows = self.call("GET", f"teacher/class/{room['class_code']}/insights", headers=t)
        self.assertEqual([(h["name"], h["reasons"][0]["kind"]) for h in help_rows["help"]], [("А", "homework")])
        self.assertEqual([x["name"] for x in help_rows["not_started"]], ["В"])
        self.call("POST", path + "submit", headers=a, body=answers)
        row = self.call("GET", "practice/teacher", headers=th)[0]
        self.assertTrue(row["results"][0]["late"])
        self.assertEqual(row["waiting"], [])

    def test_demo_insights(self):
        demo = {"X-Teacher-Pin": self.call("POST", "auth/teacher", body=dict(class_code="9A-2026", pin="1234"))["token"]}
        data = self.call("GET", "teacher/class/9A-2026/insights", headers=demo)
        self.assertIn("Нурсултан", [h["name"] for h in data["help"]])
        self.assertEqual(len(data["weeks"]), 5)

    def test_demo_does_not_age(self):
        from app.models import Dialog, ErrorRecord, PhraseAttempt
        demo = {"X-Teacher-Pin": self.call("POST", "auth/teacher", body=dict(class_code="9A-2026", pin="1234"))["token"]}
        fresh = self.call("GET", "teacher/class/9A-2026/insights", headers=demo)
        with database.SessionLocal() as db:
            for table, names in ((Student, ["created_at", "last_active_at"]), (PhraseAttempt, ["created_at"]),
                                 (Dialog, ["started_at", "finished_at"]), (ErrorRecord, ["created_at"])):
                for row in db.scalars(select(table)):
                    for name in names:
                        if getattr(row, name):
                            setattr(row, name, getattr(row, name) - timedelta(days=40))
            db.commit()
        self.assertEqual(sum(w["phrases"] for w in self.call("GET", "teacher/class/9A-2026/insights", headers=demo)["weeks"]), 0)
        for _ in range(2):  # повторный вход не сдвигает второй раз
            self.call("POST", "auth/teacher", body=dict(class_code="9A-2026", pin="1234"))
            again = self.call("GET", "teacher/class/9A-2026/insights", headers=demo)
            self.assertEqual(again["weeks"], fresh["weeks"])


if __name__ == "__main__":
    unittest.main()
