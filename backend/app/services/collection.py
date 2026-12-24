"""One persistent queue shared by scheduled and administrator-triggered imports."""
from datetime import datetime, timedelta, timezone
import hashlib
from urllib.parse import urlencode

from sqlalchemy import select, func
from sqlalchemy.dialects.mysql import insert

from app.collectors import trudvsem
from app.collectors.trudvsem import ImportFailure
from app.database.connection import engine
from app.database.models import collection_runs as runs, collection_jobs as jobs, parsable_job as sources
from app.services.sources import Source, collect
from app.services.publications import save


# Allow one poll and one second of jitter before the 24-hour upper bound.
# This applies to an available worker; outages are caught up on the next tick.
POLL_SECONDS = 5
SCHEDULE_INTERVAL = timedelta(days=1) - timedelta(seconds=POLL_SECONDS + 1)


def utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def enqueue(conn, ids=None, scheduled=False, now=None):
    enabled = select(sources.c.id).where(sources.c.active, sources.c.config.is_not(None))
    if ids is not None:
        enabled = enabled.where(sources.c.id.in_(ids))
    selected = sorted(conn.scalars(enabled.with_for_update()))
    if not selected or (ids is not None and set(ids) != set(selected)):
        raise ImportFailure("Нет доступных источников или один из них отключён.")
    key = hashlib.sha256(str(selected).encode()).hexdigest()
    stmt = insert(jobs).values(source_ids=selected, pending_key=key, queued_at=now or utc(),
                               status="queued", scheduled=scheduled)
    updates = dict(id=func.last_insert_id(jobs.c.id))
    if scheduled:
        updates['scheduled'] = True
        updates['queued_at'] = now or utc()
    return conn.execute(stmt.on_duplicate_key_update(**updates)).lastrowid


def import_source(sid, job_id=None, query=None, now=None):
    started = now or utc()
    with engine.connect() as conn:
        row = conn.execute(select(sources).where(sources.c.id == sid)).first()
    if not row:
        raise ImportFailure("Источник не найден.")
    counts = dict(created=0, updated=0, skipped=0)
    meta = dict(job_id=job_id, started_at=started, source_id=sid)
    try:
        if not row.active:
            raise ImportFailure("Источник отключён.")
        source = Source(name=row.name, **row.config)
        if query is not None:
            source.endpoint = trudvsem.BASE + "/api/v1/vacancies?" + urlencode(
                dict(offset=0, limit=20, text=query.strip()))
        items, convert = collect(source)
        with engine.begin() as conn:
            current = conn.execute(select(sources).where(sources.c.id == sid).with_for_update()).first()
            if not current.active or current.config != row.config:
                raise ImportFailure("Настройки источника изменились.")
            rid = conn.execute(runs.insert().values(**meta, **counts, status='running', message='')).lastrowid
            counts, reason = save(conn, rid, sid, items, convert, started)
            status = "success" if not reason else ("error" if counts["skipped"] == len(items) else "partial")
            conn.execute(runs.update().where(runs.c.id == rid).values(**counts, status=status, message=reason))
            conn.execute(sources.update().where(sources.c.id == sid).values(status=status, last_parsed=started))
    except Exception as exc:
        # Keep each source independent; never leak database or network internals to the UI.
        reason = str(exc) if isinstance(exc, ImportFailure) else "Сбой получения или обработки данных."
        with engine.begin() as conn:
            conn.execute(runs.insert().values(**meta, created=0, updated=0, skipped=0, status="error", message=reason))
            conn.execute(sources.update().where(sources.c.id == sid).values(status="error", last_parsed=started))
        raise ImportFailure(reason) from exc
    if status == 'error':
        raise ImportFailure(reason)
    return counts


def tick(now=None, schedule=True):
    now = now or utc()
    # Session-scoped lock serializes workers; after a crash the next worker resumes missing runs.
    with engine.connect() as lock:
        if not lock.scalar(select(func.get_lock("jobagg_collection", 0))):
            return
        try:
            with engine.begin() as conn:
                last = conn.scalar(select(func.max(jobs.c.queued_at)).where(jobs.c.scheduled))
                if schedule and (not last or now >= last + SCHEDULE_INTERVAL):
                    try:
                        enqueue(conn, scheduled=True, now=now)
                    except ImportFailure:
                        pass
                job = conn.execute(select(jobs).where(jobs.c.pending_key.is_not(None)).order_by(
                    (jobs.c.status == "running").desc(), jobs.c.scheduled.desc(), jobs.c.id
                ).limit(1).with_for_update()).first()
                if not job:
                    return
                conn.execute(jobs.update().where(jobs.c.id == job.id).values(status="running"))
                done = set(conn.scalars(select(runs.c.source_id).where(runs.c.job_id == job.id)))
            for sid in job.source_ids:
                if sid not in done:
                    try:
                        import_source(sid, job.id, now=now)
                    except ImportFailure:
                        continue
            with engine.begin() as conn:
                statuses = set(conn.scalars(select(runs.c.status).where(runs.c.job_id == job.id)))
                state = "success" if statuses == {"success"} else "error" if statuses == {"error"} else "partial"
                conn.execute(jobs.update().where(jobs.c.id == job.id).values(
                    status=state, pending_key=None, finished_at=utc()))
            return job.id
        finally:
            lock.scalar(select(func.release_lock("jobagg_collection")))
