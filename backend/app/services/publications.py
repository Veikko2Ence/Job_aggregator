"""Transactional publication changes; rejected input stays available for diagnostics."""
from datetime import datetime, timezone, date

from sqlalchemy import select
from sqlalchemy.exc import DataError, IntegrityError

from app.collectors.trudvsem import sync_skills
from app.database.models import vacancies as v, vacancy_publications as pub, raw_vacancies as raw


def bind_publication(conn, row, values):
    if row:
        conn.execute(pub.update().where(pub.c.id == row.id).values(**values))
        return row.id
    return conn.execute(pub.insert().values(**values)).lastrowid


def process(conn, sid, item, convert, now):
    if not isinstance(item, dict):
        raise ValueError("Ожидается объект вакансии")
    item = {k: val.strip() if isinstance(val, str) else val for k, val in item.items()}
    for keys, label in [(('job-name','title'), 'название'), (('vac_url','url'), 'ссылка'), (('id',), 'ID')]:
        if not any(item.get(k) for k in keys):
            raise ValueError("Отсутствует поле: " + label)
    values = convert(conn, item)
    key = values['fingerprint']
    url = values['source_url']
    ref = str(item.get('employer_ref') or item.get('employer_job_id') or '').strip() or None
    existing = conn.execute(select(pub).where(pub.c.source_id == sid, pub.c.external_id == key)
                            .with_for_update()).first()
    vid = existing.vacancy_id if existing else None
    if not vid:
        match = pub.c.original_url.collate("utf8mb4_bin") == url
        if ref and values.get("company_id"):
            match |= ((pub.c.employer_ref == ref) & (v.c.company_id == values['company_id']))
        vid = conn.scalar(select(pub.c.vacancy_id).join(v).where(match, pub.c.manual.is_(False))
                          .order_by(pub.c.id).limit(1).with_for_update())
    new = not vid
    if new:
        vid = conn.execute(v.insert().values(**values, parsable_job_id=sid, status="active")).lastrowid
    else:
        conn.execute(v.update().where(v.c.id == vid).values(**{
            k: val for k, val in values.items() if val is not None and k != "fingerprint"
        }))
    closed = item.get("active") in (False, "false", "0") or item.get('status') in ('closed', 'expired')
    if item.get('valid_until'):
        closed |= date.fromisoformat(item['valid_until'][:10]) < now.date()
    since = (existing.inactive_since if existing else None) or now
    pid = bind_publication(conn, existing, dict(
        vacancy_id=vid, source_id=sid, external_id=key, original_url=url, employer_ref=ref,
        active=not closed, inactive_since=since if closed else None))
    first = conn.execute(select(pub).where(pub.c.vacancy_id == vid, pub.c.active)
                         .order_by(pub.c.id).limit(1)).first()
    canonical = dict(status='active' if first else 'expired')
    if first:
        canonical.update(source_url=first.original_url, parsable_job_id=first.source_id)
    conn.execute(v.update().where(v.c.id == vid, v.c.status != "hidden").values(**canonical))
    if "skills" in item:
        sync_skills(conn, vid, item['skills'] or [])
    return pid, new


def save(conn, run_id, sid, items, convert, now=None):
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    counts = dict(created=0, updated=0, skipped=0)
    errors = []
    for index, item in enumerate(items, 1):
        payload = item.get('_payload', item) if isinstance(item, dict) else item
        rid = conn.execute(raw.insert().values(run_id=run_id, payload=payload)).lastrowid
        try:
            with conn.begin_nested():
                pid, new = process(conn, sid, item, convert, now)
                conn.execute(raw.update().where(raw.c.id == rid).values(publication_id=pid))
            counts['created' if new else 'updated'] += 1
        except (ValueError, KeyError, TypeError, AttributeError, DataError, IntegrityError, RuntimeError) as exc:
            detail = str(exc) if str(exc).startswith("Отсутствует поле:") else "Ошибка обработки вакансии"
            errors.append(f"№{index}: {detail}")
            conn.execute(raw.update().where(raw.c.id == rid).values(error=detail))
            counts['skipped'] += 1
    return counts, "; ".join(errors)[:500]
