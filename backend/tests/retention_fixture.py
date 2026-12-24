"""Clock and database checks for frontend/tests/retention.cjs on a disposable DB."""
import json
import os
import sys
from datetime import datetime, timedelta
from unittest.mock import patch

from sqlalchemy import select

from app.collectors.trudvsem import BASE, ImportFailure, native_values
from app.database.connection import engine
from app.database.models import (
    cleanup_state, notifications, parsable_job, vacancies, vacancy_publications as pub,
)
from app.services import cleanup, collection
from app.services.notifications import process_applicant
from app.services.publications import process


def seed(source, prefix, now):
    ids = {}
    with engine.begin() as conn:
        conn.execute(cleanup_state.update().values(last_run=now - cleanup.WEEK))
        for name in ("В5", "В6", "mixed", "manual", "outage"):
            link = f"https://example.org/{prefix}/{name}"
            ids[name] = conn.execute(vacancies.insert().values(
                title=f"{prefix} {name}", status="expired" if name in ("В5", "В6") else "active",
                source_url=link, parsable_job_id=source,
            )).lastrowid
            active = name == "outage"
            age = cleanup.WEEK if name == "В6" else cleanup.WEEK + timedelta(seconds=1)
            conn.execute(pub.insert().values(
                vacancy_id=ids[name], original_url=link, source_id=source, active=active,
                inactive_since=None if active else now - age,
            ))
            if name in ("mixed", "manual"):
                manual = name == "manual"
                conn.execute(pub.insert().values(
                    vacancy_id=ids[name], original_url=link + "/2",
                    source_id=None if manual else source, active=True, manual=manual,
                ))
    with patch("app.services.sources.fetch_json", side_effect=ImportFailure("Таймаут")):
        try:
            collection.import_source(source, now=now)
        except ImportFailure as error:
            assert str(error) == "Таймаут"
        else:
            raise AssertionError("Expected failure of the fixture source")
    return ids


def publish(source, prefix, uid, stage, now):
    # 23:50, 23:55, 23:59 and 00:00 in Europe/Moscow.
    when = now.replace(hour=20, minute=50) + timedelta(minutes=[0, 5, 9, 10][stage])
    if stage in (0, 1):
        with engine.begin() as conn:
            for label in ["В1", "В2"][:stage + 1]:
                external = prefix + label
                item = {"id": external, "job-name": f"Python {external}",
                        "vac_url": f"https://trudvsem.ru/vacancy/card/test/{external}"}
                _, created = process(conn, source, item, native_values, when)
                assert created == (stage == 0 or label == "В2")
    assert process_applicant(uid, when) == (1, 0, 0, 1)[stage]
    with engine.connect() as conn:
        rows = conn.execute(select(notifications.c.delivered_at).where(
            notifications.c.user_id == uid).order_by(notifications.c.id)).scalars().all()
        assert len(rows) == (1 if stage == 0 else 2)
        assert rows[0] == now.replace(hour=20, minute=50)
        if stage:
            assert rows[1] == (when if stage == 3 else None)


if __name__ == "__main__":
    if os.getenv("JOBAGG_QA") != "1":
        raise RuntimeError("Run only in the isolated retention test stack")
    action, prefix, arg = sys.argv[1:]
    now = datetime(2035, 1, 1)
    with engine.connect() as conn:
        sid = conn.execute(select(parsable_job.c.id).where(parsable_job.c.url == BASE)).scalar_one()
    if action == "seed":
        print(json.dumps(seed(sid, prefix, now)))
    elif action == "weekly":
        assert cleanup.tick(now + int(arg) * cleanup.WEEK) == 1
        with engine.connect() as conn:
            print(json.dumps(conn.scalars(select(vacancies.c.id).where(
                vacancies.c.title.startswith(prefix + " "))).all()))
    else:
        publish(sid, prefix, int(arg), int(action), now)
