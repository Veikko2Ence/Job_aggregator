from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
from sqlalchemy import func, select

from app.api.auth import current_user
from app.database.connection import engine
from app.database.models import company, location, moderation_log, parsable_job, vacancies, vacancy_publications

router = APIRouter(prefix="/admin", tags=["Модерация"])
v = vacancies.c
p = vacancy_publications.c
cards = select(vacancies, company.c.name.label("company"), location.c.city,
               parsable_job.c.name.label("source_name")).select_from(
    vacancies.outerjoin(company).outerjoin(location).outerjoin(parsable_job)
)


def moderator(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Требуются права администратора.")
    return user["id"]


Title = Annotated[str, Field(min_length=1, max_length=255)]
Link = Annotated[HttpUrl, Field(max_length=1000)]


class Changes(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Title | None = None
    source_url: Link | None = None
    company: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=15000)
    requirements: str | None = Field(default=None, max_length=15000)
    status: Literal["active", "hidden"] | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set or any(
            getattr(self, k) is None for k in self.model_fields_set & {"title", "source_url", "status"}
        ):
            raise ValueError("Проверьте обязательные поля.")
        if self.source_url and self.source_url.username is not None:
            raise ValueError("Используйте публичную ссылку.")
        return self


class NewVacancy(Changes):
    title: Title
    source_url: Link


def lookup(conn, table, **values):
    return conn.scalar(select(table.c.id).filter_by(**values).limit(1)) or conn.execute(
        table.insert().values(**values)).lastrowid


def values(conn, data):
    changes = data.model_dump(mode="json", exclude_unset=True)
    if "company" in changes:
        employer = changes.pop("company")
        changes["company_id"] = lookup(conn, company, name=employer) if employer else None
    if "city" in changes:
        city = changes.pop("city")
        changes["location_id"] = lookup(conn, location, city=city, country="Россия", region=None) if city else None
    return changes


def log(conn, uid, vid, action):
    conn.execute(moderation_log.insert().values(
        user_id=uid, object_type="vacancy", object_id=vid, action=action))


def find(conn, vid):
    row = conn.execute(select(vacancies).where(v.id == vid).with_for_update()).first()
    if not row:
        raise HTTPException(404, "Вакансия не найдена.")
    return row


@router.get("/vacancies")
def list_admin(status: Literal["active", "hidden", "expired"] | None = None,
               page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
               q: str = "", uid=Depends(moderator)):
    stmt = cards
    if status:
        stmt = stmt.where(v.status == status)
    if q.strip():
        stmt = stmt.where(v.title.contains(q.strip(), autoescape=True))
    with engine.connect() as conn:
        total = conn.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = conn.execute(stmt.order_by(v.id.desc()).offset((page-1)*page_size).limit(page_size))
        return dict(total=total, page=page, page_size=page_size, items=rows.mappings().all())


@router.post("/vacancies", status_code=201)
def create(data: NewVacancy, uid=Depends(moderator)):
    with engine.begin() as conn:
        fields = values(conn, data)
        fields.setdefault("status", "active")
        vid = conn.execute(vacancies.insert().values(**fields, published_at=func.utc_date())).lastrowid
        conn.execute(vacancy_publications.insert().values(
            vacancy_id=vid, original_url=fields["source_url"], manual=True, active=True))
        log(conn, uid, vid, "create")
        row = dict(conn.execute(cards.where(v.id == vid)).mappings().one())
        return dict(row, origin="manual")


@router.patch("/vacancies/{vid}")
def edit(vid: int, data: Changes, uid=Depends(moderator)):
    with engine.begin() as conn:
        old = find(conn, vid)
        fields = values(conn, data)
        if "source_url" in fields and fields["source_url"] != old.source_url:
            conn.execute(vacancy_publications.update().where(
                p.vacancy_id == vid, p.original_url == old.source_url
            ).values(original_url=fields["source_url"]))
        conn.execute(vacancies.update().where(v.id == vid).values(**fields))
        action = {"hidden": "hide", "active": "show"}.get(fields.get("status"), "update")
        log(conn, uid, vid, action)
        return conn.execute(cards.where(v.id == vid)).mappings().one()


@router.delete("/vacancies/{vid}", status_code=204)
def remove(vid: int, uid=Depends(moderator)):
    with engine.begin() as conn:
        find(conn, vid)
        conn.execute(vacancies.delete().where(v.id == vid))
        log(conn, uid, vid, "delete")
    return Response(status_code=204)


@router.get("/moderation-log")
def actions(uid=Depends(moderator)):
    with engine.connect() as conn:
        return conn.execute(select(moderation_log).where(
            moderation_log.c.object_type == "vacancy"
        ).order_by(moderation_log.c.id.desc()).limit(100)).mappings().all()
