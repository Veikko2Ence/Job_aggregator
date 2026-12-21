import re
from datetime import date
import hashlib
from urllib.parse import urlsplit

from sqlalchemy import delete, select
from sqlalchemy.exc import DataError
from sqlalchemy.dialects.mysql import insert

from app.database.models import company, location, skills, vacancies, vacancy_skills

BASE = "https://opendata.trudvsem.ru"


class ImportFailure(Exception):
    pass


def lookup(conn, table, **values):
    row_id = conn.scalar(select(table.c.id).filter_by(**values).limit(1))
    return row_id or conn.execute(table.insert().values(**values)).lastrowid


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


def native_values(conn, item):
    url = item.get("vac_url", "")
    if not item.get("id") or not item.get("job-name") or urlsplit(url).hostname != "trudvsem.ru" or urlsplit(url).scheme not in {"http", "https"} or len(url)>1000:
        raise ValueError()
    employer = item.get("company") or {}
    key = hashlib.sha256(f"{employer.get('companycode', '')}/{item['id']}".encode()).hexdigest()
    return dict(**details(conn, item), title=item["job-name"][:255], source_url=url,
                fingerprint=key, salary_min=item.get("salary_min"), salary_max=item.get("salary_max"),
                salary_currency="RUB", description=item.get("duty"), requirements=item.get("requirements"),
                company_id=lookup(conn, company, name=employer["name"][:255]) if employer.get("name") else None)


def save(conn, source_id, items, convert):
    counts = dict(created=0, updated=0, skipped=0)
    for item in items:
        try:
            with conn.begin_nested():
                values = convert(conn, item)
                old = conn.scalar(select(vacancies.c.id).where(
                    vacancies.c.parsable_job_id == source_id,
                    vacancies.c.fingerprint == values["fingerprint"]))
                if old:
                    conn.execute(vacancies.update().where(vacancies.c.id == old).values(**values))
                    vid = old
                else:
                    vid = conn.execute(vacancies.insert().values(
                        **values, parsable_job_id=source_id, status="active")).lastrowid
                if "skills" in item:
                    sync_skills(conn, vid, item["skills"] or [])
            counts["updated" if old else "created"] += 1
        except (ValueError, KeyError, TypeError, AttributeError, DataError):
            counts["skipped"] += 1
    return counts
