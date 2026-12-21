from datetime import datetime, timezone
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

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
    active: bool


@router.patch("/sources/{sid}")
def toggle(sid: int, data: State):
    with engine.begin() as conn:
        source_row(conn, sid, True)
        conn.execute(sources.update().where(sources.c.id == sid).values(active=data.active))
    return data


@router.get("/collection-runs")
def history():
    with engine.connect() as conn:
        stmt = select(runs, sources.c.name).join(sources).order_by(runs.c.id.desc()).limit(100)
        return [dict(r, started_at=r.started_at.replace(tzinfo=timezone.utc))
                for r in conn.execute(stmt).mappings()]


def execute_import(sid, query=None):
    with engine.connect() as conn:
        row = source_row(conn, sid)
        if not row.active:
            raise HTTPException(409, "Источник отключён.")
        source = settings(row)
    if query is not None:
        source.endpoint = trudvsem.BASE + "/api/v1/vacancies?" + urlencode(
            dict(offset=0, limit=20, text=query.strip()))
    skipped = 0
    started = datetime.now(timezone.utc).replace(tzinfo=None)
    try:
        items, convert = collect(source)
        with engine.begin() as conn:
            fresh = source_row(conn, sid, True)
            if not fresh.active or fresh.config != row.config:
                raise ImportFailure("Настройки изменились. Запустите импорт повторно.")
            counts = trudvsem.save(conn, sid, items, convert)
            if items and counts["skipped"] == len(items):
                skipped = counts["skipped"]
                raise ImportFailure("Все записи отклонены. Проверьте сопоставление полей.")
            status = "partial" if counts["skipped"] else "success"
            conn.execute(runs.insert().values(source_id=sid, started_at=started, status=status,
                message="Некорректные записи пропущены" if counts["skipped"] else "", **counts))
            conn.execute(sources.update().where(sources.c.id == sid).values(
                last_parsed=func.utc_timestamp(), status=status))
            return counts
    except (ImportFailure, SQLAlchemyError) as exc:
        message = str(exc) if isinstance(exc, ImportFailure) else "Не удалось записать вакансии."
        with engine.begin() as conn:
            conn.execute(runs.insert().values(source_id=sid, started_at=started, status="error",
                created=0, updated=0, skipped=skipped, message=message))
            conn.execute(sources.update().where(sources.c.id == sid).values(
                last_parsed=func.utc_timestamp(), status="error"))
        raise HTTPException(503, message) from exc


class Run(BaseModel):
    source_id: int


@router.post("/collection-runs")
def run(data: Run):
    return execute_import(data.source_id)


class Search(BaseModel):
    query: str = Field(default="", max_length=200)


@router.post("/imports/trudvsem")
def import_trudvsem(search: Search):
    with engine.connect() as conn:
        sid = conn.scalar(select(sources.c.id).where(sources.c.url == trudvsem.BASE))
    return execute_import(sid, search.query)
