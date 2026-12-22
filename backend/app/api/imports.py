from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from app.services.collection import enqueue, import_source
from app.database.models import collection_jobs as jobs

from app.api.auth import current_user
from app.collectors import trudvsem
from app.collectors.trudvsem import ImportFailure
from app.database.connection import engine
from app.database.models import collection_runs as runs, parsable_job as sources
from app.services.sources import Source, collect


def administrator(user: dict = Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Требуются права администратора.")


router = APIRouter(prefix="/admin", tags=["Источники"], dependencies=[Depends(administrator)])
available = select(sources).where(sources.c.config.is_not(None))


def source_row(conn, sid, lock=False):
    stmt = available.where(sources.c.id == sid)
    row = conn.execute(stmt.with_for_update() if lock else stmt).mappings().first()
    if not row:
        raise HTTPException(404, "Источник не найден.")
    return row


def settings(row):
    return Source(name=row["name"], **row["config"])


@router.get("/sources")
def list_sources():
    with engine.connect() as conn:
        return [dict(id=r.id, active=r.active, **settings(r).model_dump())
                for r in conn.execute(available.order_by(sources.c.id)).mappings()]


@router.post("/sources/check")
def check(source: Source):
    try:
        items, convert = collect(source)
        # Preview in an uncommitted transaction, including any dictionary lookups.
        with engine.connect() as conn:
            for item in items:
                try:
                    title = convert(conn, item)["title"]
                    return dict(received=len(items), title=title)
                except (KeyError, ValueError, TypeError, AttributeError):
                    continue
        if items:
            raise ImportFailure("Нет подходящих записей. Проверьте поля ID, названия и ссылки.")
        return dict(received=0, title=None)
    except ImportFailure as exc:
        raise HTTPException(422, str(exc)) from exc


def store(source, sid=None):
    try:
        source.validate_source()
    except ImportFailure as exc:
        raise HTTPException(422, str(exc)) from exc
    with engine.begin() as conn:
        rows = conn.execute(available.with_for_update()).mappings().all()
        current = next((r for r in rows if r.id == sid), None)
        if sid and current is None:
            raise HTTPException(404, "Источник не найден.")
        native = source.template == "trudvsem"
        if current and current.config["template"] != source.template:
            raise HTTPException(409, "Для смены типа создайте другой источник.")
        for row in rows:
            if row.id != sid and (row.config["endpoint"] == source.endpoint or
                                  (native and row.config["template"] == "trudvsem")):
                raise HTTPException(409, "Источник уже есть. Измените его адрес через «Настроить».")
        url = trudvsem.BASE if native else source.endpoint
        values = dict(name=source.name, url=url, config=source.config())
        if sid:
            conn.execute(sources.update().where(sources.c.id == sid).values(**values))
        else:
            sid = conn.execute(sources.insert().values(**values, active=True, created=func.utc_timestamp())).lastrowid
    return {"id": sid}


@router.post("/sources", status_code=201)
def create(source: Source):
    return store(source)


@router.put("/sources/{sid}")
def edit(sid: int, source: Source):
    return store(source, sid)


class State(BaseModel):
    active: bool | None = None
    name: str | None = Field(default=None, min_length=1, max_length=150)
    endpoint: str | None = Field(default=None, min_length=1, max_length=1000)


@router.patch("/sources/{sid}")
def toggle(sid: int, data: State):
    with engine.begin() as conn:
        row = source_row(conn, sid, True)
        values = data.model_dump(exclude_none=True)
        if data.endpoint is not None:
            source = settings(row)
            source.endpoint = values.pop("endpoint")
            try:
                source.validate_source()
            except ImportFailure as exc:
                raise HTTPException(422, str(exc)) from exc
            others = conn.execute(available.where(sources.c.id != sid)).mappings()
            if any(r.config['endpoint'] == source.endpoint for r in others):
                raise HTTPException(409, "Источник уже есть.")
            values.update(config=source.config(), url=trudvsem.BASE if source.template == 'trudvsem' else source.endpoint)
        if values:
            conn.execute(sources.update().where(sources.c.id == sid).values(**values))
    return data


@router.post("/sources/{sid}/check")
def check_registered(sid: int):
    with engine.connect() as conn:
        source = settings(source_row(conn, sid))
    return {"source_id":sid, "is_available":True, **check(source)}


@router.delete("/sources/{sid}", status_code=204)
def remove(sid: int):
    try:
        with engine.begin() as conn:
            source_row(conn, sid, True)
            if any(sid in ids for ids in conn.scalars(select(jobs.c.source_ids).where(jobs.c.pending_key.is_not(None)))):
                raise HTTPException(409, "Источник ожидает обработки.")
            conn.execute(sources.delete().where(sources.c.id == sid))
    except IntegrityError as exc:
        raise HTTPException(409, "У источника есть связанные данные. Его можно отключить.") from exc


@router.get("/collection-runs")
def history():
    with engine.connect() as conn:
        entries = conn.execute(select(jobs).order_by(jobs.c.id.desc()).limit(100)).all()
        names = dict(conn.execute(select(sources.c.id, sources.c.name)).all())
        details = conn.execute(select(runs).where(runs.c.job_id.in_([j.id for j in entries]))).mappings().all()
        result = []
        for j in entries:
            rows = [dict(r, name=names[r.source_id]) for r in details if r.job_id == j.id]
            result.append(dict(id=j.id, name=", ".join(names.get(s,"—") for s in j.source_ids),
                started_at=j.queued_at.replace(tzinfo=timezone.utc), status=j.status,
                message="; ".join(r["name"]+": "+r["message"] for r in rows if r["message"]),
                results=rows, **{k:sum(r[k] for r in rows) for k in ("created","updated","skipped")}))
        old = conn.execute(select(runs, sources.c.name).join(sources).where(runs.c.job_id.is_(None))
                           .order_by(runs.c.id.desc()).limit(100)).mappings()
        result.extend(dict(r, id="legacy-"+str(r.id), started_at=r.started_at.replace(tzinfo=timezone.utc)) for r in old)
        return sorted(result, key=lambda x:x["started_at"], reverse=True)[:100]


@router.get("/collection-runs/{job_id}/errors")
def errors(job_id: int):
    with engine.connect() as conn:
        if not conn.scalar(select(jobs.c.id).where(jobs.c.id == job_id)):
            raise HTTPException(404, "Запуск не найден.")
        rows = conn.execute(select(runs.c.source_id, runs.c.message, sources.c.name)
                            .join(sources).where(runs.c.job_id == job_id, runs.c.message != "")).mappings()
        return dict(items=[dict(r) for r in rows])


class Run(BaseModel):
    source_id: int | None = None
    source_ids: list[int] | None = None


@router.post("/collection-runs", status_code=202)
def run(data: Run):
    ids = [data.source_id] if data.source_id is not None else data.source_ids
    try:
        with engine.begin() as conn:
            job_id = enqueue(conn, ids)
            return {"status":"accepted","id":job_id}
    except ImportFailure as exc:
        raise HTTPException(409, str(exc)) from exc


class Search(BaseModel):
    query: str = Field(default="", max_length=200)


@router.post("/imports/trudvsem")
def import_trudvsem(search: Search):
    with engine.connect() as conn:
        sid = conn.scalar(select(sources.c.id).where(sources.c.url == trudvsem.BASE))
    try:
        return import_source(sid, query=search.query)
    except ImportFailure as exc:
        raise HTTPException(503, str(exc)) from exc
