"""One-time fixtures for frontend/tests/site.cjs on an empty browser stack."""
import os
from datetime import date
from sqlalchemy import select, text
from app.database.connection import engine
from app.collectors.trudvsem import sync_skills
from app.database.models import vacancies, company, location, roles, parsable_job

if os.getenv("JOBAGG_QA") != "1":
    raise RuntimeError("Only run on an isolated database")
with engine.begin() as conn:
    assert not conn.scalar(select(vacancies.c.id).limit(1))
    print(conn.execute(text("select version_num from alembic_version")).all(),
          conn.execute(select(roles.c.name)).all(), conn.execute(select(parsable_job.c.name)).all())
    for i in range(21):
        title, employer, city, low, high = [
            ("Python-разработчик", "Север", "Петрозаводск", 110000, 160000),
            ("Аналитик", "Озеро", "Москва", 180000, None),
            ("Инженер", "Python Lab", "Петрозаводск", 90000, 120000),
            ("Дизайнер", "Ладога", "Казань", None, None),
        ][min(i, 3)]
        inserted = conn.execute(vacancies.insert().values(
            title=f"Специалист {i} {title}",
            company_id=conn.execute(company.insert().values(name=employer)).lastrowid,
            location_id=conn.execute(location.insert().values(country="Россия", city=city)).lastrowid,
            work_format="Удалённо" if not i else "Офис", status="active",
            requirements=["Python SQL", "Python", "SQL"][i] if i<3 else "Макеты",
            contacts={"Почта":"hr@example.org"} if not i else None,
            salary_min=low, salary_max=high, salary_currency="RUB" if low else None,
            description="Разработка сервисов на FastAPI" if not i else "Работа",
            source_url=f"https://example.org/{i}", published_at=date.today() if i<3 else None))
        if i == 0:
            sync_skills(conn, inserted.lastrowid, ["Python", "SQL"])
