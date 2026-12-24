"""Seed C7 on the empty jobagg-browser test stack before running catalog.cjs."""
import os
import sys
from datetime import date, timedelta

from sqlalchemy import select
from app.collectors.trudvsem import sync_skills
from app.database.connection import engine
from app.database.models import vacancies, company, location

if os.getenv("JOBAGG_QA") != "1":
    raise RuntimeError("Requires disposable test database")

rows = [
    ("Python-разработчик", "Север", "Петрозаводск", "1_to_3_years", 110000, 160000, 2, ["Python", "SQL"]),
    ("Аналитик", "Озеро", "Москва", "no_experience", 180000, None, 1, ["Python"]),
    ("Инженер", "Python Lab", "Петрозаводск", "3_to_6_years", 90000, 120000, 2, ["SQL"]),
    ("Дизайнер", "Ладога", "Казань", None, None, None, None, []),
]
with engine.begin() as conn:
    current = conn.execute(select(vacancies.c.id, vacancies.c.title).order_by(vacancies.c.id)).all()
    if sys.argv[1:] == ["promote"]:
        if [r.title for r in current] != [r[0] for r in rows]:
            raise RuntimeError("Expected C7 data")
        conn.execute(vacancies.update().where(vacancies.c.id == current[2].id).values(published_at=date.today()))
    else:
        if current:
            raise RuntimeError("Expected empty catalog")
        for i, (title, employer, city, experience, low, high, age, names) in enumerate(rows, 1):
            place = conn.execute(location.insert().values(
                country="Россия", city=city, region="Республика Карелия" if i in (1, 3) else None,
            )).lastrowid
            org = conn.execute(company.insert().values(name=employer)).lastrowid
            vid = conn.execute(vacancies.insert().values(
                title=title, company_id=org, location_id=place, experience=experience,
                employment_type="Полная" if i <= 2 else "Частичная",
                work_format="Удалённо" if i in (1, 4) else "Офис",
                salary_min=low, salary_max=high, salary_currency="RUB" if low else None,
                published_at=date.today() - timedelta(days=age) if age else None,
                description={1: "Разработка сервисов на FastAPI", 4: "Макеты"}.get(i),
                contacts={"Почта": "hr@example.org"} if i == 1 else None,
                requirements=", ".join(names) or None, status="active",
                source_url=f"https://example.org/c7/{i}",
            )).lastrowid
            sync_skills(conn, vid, names)
