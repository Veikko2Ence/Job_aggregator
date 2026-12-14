import re
from datetime import date
import hashlib
import json
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.mysql import insert

from app.database.connection import engine
from app.database.models import company, location, parsable_job, skills, vacancies, vacancy_skills

BASE = "https://opendata.trudvsem.ru"


class ImportFailure(Exception):
    pass


def lookup(conn, table, **values):
    row_id = conn.scalar(select(table.c.id).filter_by(**values).limit(1))
    return row_id or conn.execute(table.insert().values(**values)).lastrowid


def fetch(query):
    params = {"offset": 0, "limit": 20}
    if query:
        params["text"] = query
    try:
        with urlopen(f"{BASE}/api/v1/vacancies?{urlencode(params)}", timeout=45) as response:
            payload = json.load(response)
        if str(payload["status"]) != "200":
            raise ValueError()
        rows = payload["results"]["vacancies"]
        return [row["vacancy"] for row in rows]
    except (TimeoutError, URLError, ValueError, TypeError, KeyError) as exc:
        raise ImportFailure("Не удалось получить вакансии от «Работы России».") from exc


def details(conn, item):
    addresses = (item.get("addresses") or {}).get("address") or []
    address = addresses[0].get("location", "") if addresses else ""
    city = None
    for part in address.split(","):
        match = re.fullmatch(r"(?:г\.\s*|город\s+)(.+)|(.+?)\s+(?:город|село|деревня|пос[её]лок)", part.strip(), re.I)
        if match:
            city = (match[1] or match[2])[:120]
            break
    region = (item.get("region") or {}).get("name")
    years = (item.get("requirement") or {}).get("experience")
    schedule = item.get("schedule") or ""
    return dict(location_id=lookup(conn, location, country="Россия", region=region, city=city),
                employment_type=item.get("employment"), experience=str(years) if years is not None else None,
                work_format="Удалённо" if "удален" in schedule.lower().replace("ё", "е") else None,
                schedule=schedule or None, published_at=date.fromisoformat(item["creation-date"][:10]) if item.get("creation-date") else None,
                contacts=item.get("contact_list") or None)


def sync_skills(conn, vacancy_id, names):
    conn.execute(delete(vacancy_skills).where(vacancy_skills.c.vacancy_id == vacancy_id))
    skill_ids = set()
    for name in names:
        if not isinstance(name, str) or not name.strip():
            continue
        name = name.strip()[:120]
        slug = hashlib.sha256(name.casefold().encode()).hexdigest()
        stmt = insert(skills).values(name=name, slug=slug)
        conn.execute(stmt.on_duplicate_key_update(id=skills.c.id))
        skill_ids.add(conn.scalar(select(skills.c.id).where(skills.c.name == name)))
    if skill_ids:
        conn.execute(vacancy_skills.insert(), [{"vacancy_id": vacancy_id, "skills_id": sid} for sid in skill_ids])


def save(items):
    added = updated = 0
    with engine.begin() as conn:
        source = conn.execute(select(parsable_job).where(parsable_job.c.url == BASE)
                              .order_by(parsable_job.c.id).limit(1).with_for_update()).mappings().one()
        if not source["active"]:
            raise ImportFailure("Источник отключён.")
        for item in items:
            url = item.get("vac_url", "")
            if not item.get("id") or not item.get("job-name") or urlsplit(url).hostname != "trudvsem.ru" or urlsplit(url).scheme not in {"http", "https"}:
                raise ImportFailure("Некорректная карточка в ответе источника.")
            employer = item.get("company") or {}
            key = hashlib.sha256(f"{employer.get('companycode', '')}/{item['id']}".encode()).hexdigest()
            values = dict(**details(conn, item), title=item["job-name"][:255], source_url=url, parsable_job_id=source["id"],
                          fingerprint=key, salary_min=item.get("salary_min"), salary_max=item.get("salary_max"),
                          salary_currency="RUB", description=item.get("duty"), requirements=item.get("requirements"),
                          company_id=lookup(conn, company, name=employer["name"][:255]) if employer.get("name") else None)
            old = conn.scalar(select(vacancies.c.id).where(vacancies.c.parsable_job_id == source["id"], vacancies.c.fingerprint == key))
            if old:
                conn.execute(vacancies.update().where(vacancies.c.id == old).values(**values))
                updated += 1
            else:
                old = conn.execute(vacancies.insert().values(**values, status="active")).lastrowid
                added += 1
            if "skills" in item:
                sync_skills(conn, old, item["skills"] or [])
        conn.execute(parsable_job.update().where(parsable_job.c.id == source["id"]).values(last_parsed=func.utc_timestamp()))
    return {"created": added, "updated": updated}
