"""Run only on the QA stack: docker compose -p jobagg-qa exec -T -e JOBAGG_QA=1 backend python - < backend/tests/test_personal.py"""
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPCookieProcessor, Request
from uuid import uuid4

from sqlalchemy import select

from app.collectors.trudvsem import BASE, native_values
from app.services.publications import process
from app.database.models import parsable_job
from app.database.connection import engine
from app.database.models import moderation_log, users, roles, vacancies, vacancy_publications
from app.schemas.profile import Profile
from app.services.notifications import day_start, matches, process_applicant


class PersonalRules(unittest.TestCase):
    def test_midnight_M18(self):
        self.assertNotEqual(day_start(datetime(2026, 12, 14, 20, 59)),
                            day_start(datetime(2026, 12, 14, 21, 0)))

    def test_match_M17(self):
        job = dict(country="Россия", city="Петрозаводск", region="Республика Карелия",
                   title="Python-разработчик", work_format="Удалённо",
                   description="FastAPI", requirements="SQL")
        profile = Profile(country="Россия", city=job["city"], region=job["region"],
                          desired_position=job["title"], skills=["Python", "SQL"],
                          keywords="Python, FastAPI", notification_enabled=True)
        self.assertTrue(matches(profile, job, []))
        self.assertFalse(matches(Profile(notification_enabled=True), job, []))
        self.assertFalse(matches(profile, dict(job, city="Москва"), []))
        profile.notification_enabled = False
        self.assertFalse(matches(profile, job, []))


@unittest.skipUnless(os.getenv("JOBAGG_QA") == "1", "Requires disposable QA database")
class PersonalFlow(unittest.TestCase):
    def call(self, browser, method, path, status, data=None):
        req = Request("http://127.0.0.1:8000/api" + path, method=method,
                      headers={"Content-Type": "application/json"},
                      data=json.dumps(data).encode() if data is not None else None)
        try:
            response = browser.open(req, timeout=10)
        except HTTPError as exc:
            response = exc
        with response:
            value = response.read()
            self.assertEqual(response.status, status, value[:300])
            return json.loads(value) if value else None

    def account(self, role="applicant"):
        session = build_opener(HTTPCookieProcessor())
        user = self.call(session, "POST", "/auth/register", 201, dict(
            email=uuid4().hex+"@example.org", password=self.key,
            password_confirmation=self.key, accepted_terms=True))
        self.ids.append(user["id"])
        if role == "admin":
            with engine.begin() as conn:
                role_id = conn.scalar(select(roles.c.id).where(roles.c.name == role))
                conn.execute(users.update().where(users.c.id == user["id"]).values(roles_id=role_id))
        return session, user["id"]

    def setUp(self):
        self.ids = []
        self.vids = []
        self.key = uuid4().hex
        self.addCleanup(self.cleanup)
        self.admin, self.aid = self.account("admin")
        self.first, self.uid = self.account()

    def cleanup(self):
        with engine.begin() as conn:
            conn.execute(moderation_log.delete().where(moderation_log.c.user_id.in_(self.ids)))
            conn.execute(vacancies.delete().where(vacancies.c.id.in_(self.vids)))
            conn.execute(users.delete().where(users.c.id.in_(self.ids)))

    def vacancy(self, title):
        data = {"title":title, "source_url":"https://example.org/"+uuid4().hex}
        vid = self.call(self.admin, "POST", "/admin/vacancies", 201, data)["id"]
        self.vids.append(vid)
        return vid

    def test_moderation_A27_A28_A29_M19_I19(self):
        path = "/admin/vacancies"
        for key in ["title", "source_url"]:
            self.call(self.admin, "POST", path, 422, {key:"https://example.org"})
        data = {"title":"Инженер QA", "source_url":"https://example.org/a"}
        for client, code in [(build_opener(), 401), (self.first, 403)]:
            self.call(client, "POST", path, code, data)
        vid = self.vacancy(data["title"])
        detail = f"/vacancies/{vid}"
        guest = build_opener()
        self.assertEqual(self.call(guest, "GET", detail, 200)["title"], data["title"])
        self.assertTrue(self.call(self.admin, "GET", path, 200)["items"])
        self.call(self.admin, "PATCH", "/admin"+detail, 200, {"title":"Старший инженер QA"})
        self.assertEqual(self.call(guest,"GET",detail,200)["title"], "Старший инженер QA")
        def listed():
            items = self.call(guest, "GET", "/vacancies?q=QA", 200)["items"]
            return {item["id"]: item["title"] for item in items}

        self.assertEqual(listed()[vid], "Старший инженер QA")
        self.call(self.admin, "PATCH", "/admin"+detail, 200, {"status":"hidden"})
        self.assertNotIn(vid, listed())
        self.call(guest, "GET", detail, 404)
        base = self.vacancy("Аналитик")
        dup = self.vacancy("Аналитик")
        self.call(self.admin, "DELETE", f"{path}/{dup}", 204)
        self.call(guest, "GET", f"/vacancies/{dup}", 404)
        self.call(guest, "GET", f"/vacancies/{base}", 200)
        with engine.connect() as conn:
            self.assertEqual(conn.scalar(select(vacancies.c.status).where(vacancies.c.id==vid)), "hidden")
            log = conn.scalars(select(moderation_log.c.action).where(
                moderation_log.c.user_id == self.aid).order_by(moderation_log.c.id)).all()
            self.assertEqual(log, ["create", "update", "hide", "create", "create", "delete"])

    def import_vacancy(self, suffix, title="Python-разработчик", city="Петрозаводск"):
        ext_id = self.key + suffix
        record = {
            "id": ext_id, "job-name": title, "company": {"name": "Север"},
            "addresses": {"address": [{"location": "г. " + city}]},
            "region": {"name": "Республика Карелия"}, "schedule": "Удалённо",
            "employment": "Полная занятость", "requirement": {"experience": 2},
            "skills": ["Python", "SQL"], "salary_min": 110000, "salary_max": 160000,
            "vac_url": "https://trudvsem.ru/vacancy/card/test/" + ext_id,
            "duty": self.key,
        }
        with engine.begin() as conn:
            sid = conn.scalar(select(parsable_job.c.id).where(parsable_job.c.url == BASE))
            pid, _ = process(conn, sid, record, native_values, datetime(2035, 1, 1))
            vid = conn.scalar(select(vacancy_publications.c.vacancy_id).where(
                vacancy_publications.c.id == pid))
        self.vids.append(vid)
        return vid

    def test_notifications_A25_A26_I17_I18(self):
        other, oid = self.account()
        for client in (self.first, other):
            self.call(client, "PUT", "/profile", 200, {
                "desired_position": "Python-разработчик",
                "keywords": self.key,
                "city": "Петрозаводск", "region": "Республика Карелия", "country": "Россия",
                "preferred_work_format": "Удалённо",
                "skills": ["Python", "SQL"],
            })
        self.call(self.first,"PUT","/profile/notification-settings",200,{"enabled":True})
        vid = self.import_vacancy("101")
        closed = self.import_vacancy("102")
        self.import_vacancy("104", "Дизайнер", "Москва")
        with engine.begin() as conn:
            conn.execute(vacancy_publications.update().where(
                vacancy_publications.c.vacancy_id==closed).values(active=False))
        self.assertFalse(self.call(self.first,"GET","/notifications",200)["items"])
        now = datetime(2035, 1, 1, 20, 50)
        self.assertEqual(process_applicant(oid, now), 0)
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(lambda _: process_applicant(self.uid, now), range(2)))
        self.assertEqual(sorted(result), [0,1])
        row, = self.call(self.first,"GET","/notifications",200)["items"]
        self.assertTrue(row["delivered_at"])
        self.assertEqual(row["vacancy_id"], vid)
        self.call(self.first, "GET", f"/vacancies/{vid}", 200)
        self.assertFalse(self.call(other,"GET","/notifications",200)["items"])
        read = f"/notifications/{row['id']}/read"
        self.call(other, "PATCH", read, 404)
        self.assertTrue(self.call(self.first, "PATCH", read, 200)["read_at"])
        self.assertEqual(self.import_vacancy("101"), vid)
        newer = self.import_vacancy("103")
        self.assertEqual(process_applicant(self.uid, now.replace(minute=55)), 0)
        self.assertEqual(self.call(self.first,"GET","/notifications",200)["total"], 1)
        self.assertEqual(process_applicant(self.uid, now.replace(hour=21,minute=0)), 1)
        rows = self.call(self.first,"GET","/notifications",200)["items"]
        self.assertEqual([x["vacancy_id"] for x in rows],[newer,vid])


if __name__ == "__main__":
    unittest.main()
