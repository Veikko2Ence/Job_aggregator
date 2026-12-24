"""C7 regression tests. Run in migrated QA MySQL with JOBAGG_TEST_DB=1."""
import asyncio
import json
import os
from contextlib import nullcontext
from datetime import date, datetime, timedelta
from unittest import TestCase, skipUnless
from unittest.mock import patch
from urllib.parse import urlencode
from uuid import uuid4

from fastapi import FastAPI
from sqlalchemy import select

from app.api import favorites, history, vacancies
from app.api.auth import current_user, optional_user
from app.database import models as db
from app.database.connection import engine
from app.repositories.vacancies import joined, relevance, terms, v


@skipUnless(os.getenv("JOBAGG_TEST_DB") == "1", "Requires migrated QA database")
class Catalog(TestCase):
    def insert(self, table, **values):
        return self.conn.execute(table.insert().values(**values)).lastrowid

    def setUp(self):
        self.conn = engine.connect()
        self.addCleanup(self.conn.close)
        self.addCleanup(self.conn.begin().rollback)
        self.app = FastAPI()
        for module in (history, vacancies, favorites):
            self.app.include_router(module.router, prefix="/api")
            proxy = self.enterContext(patch.object(module, "engine"))
            proxy.connect.return_value = proxy.begin.return_value = nullcontext(self.conn)
        self.country = uuid4().hex
        self.today = date.today()
        self.ids = []
        for title, employer, city, remote, exp, low, high, age, req in [
            ("Python-разработчик", "Север", "Петрозаводск", True, "1_to_3_years", 110000, 160000, 2, "Python, SQL"),
            ("Аналитик", "Озеро", "Москва", False, "no_experience", 180000, None, 1, "Python"),
            ("Инженер", "Python Lab", "Петрозаводск", False, "3_to_6_years", 90000, 120000, 2, "SQL"),
            ("Дизайнер", "Ладога", "Казань", True, None, None, None, None, "Макеты"),
        ]:
            place = self.insert(db.location, city=city, country=self.country,
                                region="Республика Карелия" if city == "Петрозаводск" else None)
            self.ids.append(self.insert(
                db.vacancies, title=title, company_id=self.insert(db.company, name=employer),
                location_id=place, work_format="Удалённо" if remote else "Офис", experience=exp,
                employment_type="Полная" if len(self.ids) < 2 else "Частичная",
                salary_min=low, salary_max=high, salary_currency="RUB" if low else None,
                published_at=self.today - timedelta(days=age) if age else None,
                requirements=req, status="active", source_url=f"https://example.org/{len(self.ids)}",
            ))
        self.a, self.b, self.c, self.d = self.ids

    def login(self):
        role = self.conn.scalar(select(db.roles.c.id).where(db.roles.c.name == "applicant"))
        uid = self.insert(db.users, email=f"{uuid4().hex}@example.com", roles_id=role, password_hash="fixture")
        for dep in (current_user, optional_user):
            self.app.dependency_overrides[dep] = lambda: {"id": uid, "role": "applicant"}

    def call(self, path, status=200, data=None, method="GET", **params):
        messages = []

        async def send(message):
            messages.append(message)

        async def receive():
            return {"type": "http.request", "body": json.dumps(data).encode() if data else b""}

        scope = {"type": "http", "method": "POST" if data else method, "path": "/api/" + path,
                 "query_string": urlencode(params).encode(), "headers": [(b"content-type", b"application/json")]}
        asyncio.run(self.app(scope, receive, send))
        body = b"".join(m.get("body", b"") for m in messages)
        self.assertEqual(messages[0]["status"], status, body)
        return json.loads(body) if body else None

    def find(self, **params):
        result = self.call("vacancies", country=self.country, **params)
        return [row["id"] for row in result["items"]]

    def test_A15_A16_M09(self):
        self.assertEqual(self.find(city="Петрозаводск", region="Республика Карелия", work_format="Удалённо",
                                   experience="1_to_3_years", employment_type="Полная",
                                   salary_min=130000, salary_max=150000), [self.a])
        self.assertCountEqual(self.find(salary_min=160000, salary_max=180000), [self.a, self.b])
        self.assertFalse(self.find(salary_min=170000, salary_max=175000))
        for point, expected in [(160000, [self.a]), (160001, []), (175000, [])]:
            self.assertEqual(self.find(salary_min=point, salary_max=point), expected)
        for currency in ("USD", None):
            self.conn.execute(db.vacancies.update().where(v.id == self.a).values(salary_currency=currency))
            self.assertFalse(self.find(salary_min=160000, salary_max=160000))

    def test_A21_A22_M14_M15(self):
        order = [self.b, self.a, self.c, self.d]
        for sort in ("date", "salary"):
            self.assertEqual(self.find(sort=sort), order)
            self.assertEqual(self.find(sort=sort, page_size=2) + self.find(sort=sort, page_size=2, page=2), order)
        self.conn.execute(db.vacancies.update().where(v.id == self.c).values(published_at=self.today))
        self.assertEqual(self.find(), [self.c, self.b, self.a, self.d])
        self.assertEqual(self.find(sort="salary"), order)
        self.assertEqual(self.find(sort="experience"), order)
        extra = self.insert(db.vacancies, title="Архитектор", status="active", experience="6_plus_years",
                            location_id=self.conn.scalar(select(v.location_id).where(v.id == self.a)))
        self.assertEqual(self.find(sort="experience"), [self.b, self.a, self.c, extra, self.d])
        self.assertEqual(self.find(q="Python", sort="relevance"), self.ids[:3])
        scores = select(relevance(terms("Python Python"))).select_from(joined).where(v.id.in_(self.ids)).order_by(v.id)
        self.assertEqual(self.conn.scalars(scores).all(), [3, 2, 1, 0])

    def test_M10_all_terms(self):
        # К3 has Python only in the employer name, and SQL only in requirements.
        self.assertEqual(self.find(q="PYTHON sql"), [self.a])
        self.assertEqual(self.find(q="LAB python"), [self.c])
        self.assertEqual(self.find(q="инженер SQL"), [self.c])
        self.assertCountEqual(self.find(q="Python"), [self.a, self.b, self.c])
        self.assertFalse(self.find(q="Python бухгалтер"))

    def test_I05_I06_I07(self):
        cities = self.call("vacancies/filters")["city"]
        self.assertTrue({"Петрозаводск", "Казань", "Москва"}.issubset(cities))
        result = self.call("vacancies", country=self.country, q="Python", sort="salary", page=2, page_size=2)
        self.assertEqual((result["page"], result["total"], result["items"][0]["id"]), (2, 3, self.c))
        for bad in [dict(page=0), dict(page_size=21), dict(salary_min=20, salary_max=10), dict(sort="bad")]:
            self.call("vacancies", 422, **bad)
        self.assertEqual(len(self.find(page_size=1)), 1)
        for card in self.call("vacancies", country=self.country, page_size=20)["items"]:
            detail = self.call(f"vacancies/{card['id']}")
            self.assertEqual(card, {key: detail[key] for key in card})
            if card["id"] == self.d:
                self.assertEqual((detail["salary"], detail["contacts"], detail["skills"]), (None, None, []))
        self.call("vacancies/0", 404)

    def test_I12(self):
        for name in ("first", "second"):
            url = f"https://example.org/{self.country}/{name}"
            source = self.insert(db.parsable_job, name=name, url=url, created=datetime.now())
            self.insert(db.vacancy_publications, source_id=source, vacancy_id=self.a, original_url=url)
        for name in ("first", "second"):
            row = self.call(f"vacancies/{self.a}")
            self.assertEqual(row["source_name"], name)
            self.assertTrue(row["source_url"].endswith("/" + name))
            pub = db.vacancy_publications
            self.conn.execute(pub.update().where(pub.c.vacancy_id == self.a, pub.c.original_url == row["source_url"]).values(active=False))
        self.call(f"vacancies/{self.a}", 404)

    def test_I13_I14(self):
        self.login()
        query = dict(q="Python", filters={"city": "Петрозаводск"}, sort="salary")
        saved = self.call("search-history", 201, query)
        self.assertTrue(saved["created_at"])
        self.assertEqual(self.find(q=saved["q"], sort=saved["sort"], **saved["filters"]), [self.a, self.c])
        self.find(page=2, page_size=2)
        self.assertEqual(self.call("search-history")["items"], [saved])
        for status in (201, 409):
            self.call("favorites", status, dict(vacancy_id=self.a))
        self.assertEqual([x["id"] for x in self.call("favorites")["items"]], [self.a])
        self.call(f"favorites/{self.a}", 204, method="DELETE")
        self.assertFalse(self.call("favorites")["items"])
        self.assertFalse(self.call(f"vacancies/{self.a}")["is_favorite"])
        self.login()
        self.assertFalse(self.call("search-history")["items"])
