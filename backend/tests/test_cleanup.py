"""Run only on a migrated, isolated MySQL instance. All writes are rolled back."""
from contextlib import nullcontext
from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import select
from fastapi import HTTPException
from app.api import vacancies as api

from app.database.connection import engine
from app.database.models import (
    cleanup_state, favorites, notifications, roles, users, vacancies, vacancy_publications,
)
from app.services import cleanup


class CleanupTest(TestCase):
    def test_weekly_retention_and_links(self):
        # А23, А24, М16, И16
        now = datetime(2031, 1, 1)
        with engine.connect() as c, patch.object(cleanup.engine, "begin", return_value=nullcontext(c)):
            def create():
                return c.execute(vacancies.insert().values(title="QA", status="expired")).lastrowid

            def publication(vid, age, manual=False, active=False):
                c.execute(vacancy_publications.insert().values(
                    vacancy_id=vid, original_url="https://example.org/job", manual=manual, active=active,
                    inactive_since=now - age if age else None))

            def exists(vid):
                return c.scalar(select(vacancies.c.id).where(vacancies.c.id == vid))

            old, edge, mixed, manual, unknown, second = [create() for _ in range(6)]
            for vid in (old, mixed, manual):
                publication(vid, timedelta(days=8))
            publication(manual, timedelta(days=10), manual=True)
            publication(mixed, None, active=True)
            publication(edge, timedelta(days=7))
            publication(second, timedelta(days=7, seconds=1))
            publication(unknown, None)
            uid = c.execute(users.insert().values(
                email=f"{uuid4()}@example.org", password_hash="disabled",
                roles_id=c.scalar(select(roles.c.id).where(roles.c.name == "applicant")))).lastrowid
            c.execute(favorites.insert().values(user_id=uid, vacancy_id=old))
            nid = c.execute(notifications.insert().values(
                user_id=uid, vacancy_id=old, message="QA")).lastrowid
            c.execute(cleanup_state.update().values(last_run=now-cleanup.WEEK))
            cleanup.tick(now)
            self.assertFalse(exists(old))
            with patch.object(api.engine, "connect", return_value=nullcontext(c)):
                with self.assertRaises(HTTPException) as missing:
                    api.detail(old, user=None)
                self.assertEqual(missing.exception.status_code, 404)
            self.assertFalse(exists(second))
            self.assertFalse(c.scalar(select(favorites.c.user_id).where(favorites.c.user_id == uid)))
            self.assertIsNone(c.execute(select(notifications.c.vacancy_id).where(
                notifications.c.id == nid)).scalar_one())
            self.assertIsNone(cleanup.tick(now + timedelta(days=6)))
            self.assertTrue(exists(edge))
            cleanup.tick(now + cleanup.WEEK)
            self.assertFalse(exists(edge))
            for vid in (mixed, manual, unknown):
                self.assertTrue(exists(vid))
