from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select

from app.api.profile import applicant
from app.database.connection import engine
from app.database.models import search_history as history

router = APIRouter(prefix="/search-history", tags=["История поиска"])
Filter = Annotated[str, Field(max_length=120)]
Money = Annotated[int, Field(ge=0)]


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    country: Filter | None = None
    city: Filter | None = None
    region: Filter | None = None
    employment_type: Filter | None = None
    work_format: Filter | None = None
    experience: Filter | None = None
    salary_min: Money | None = None
    salary_max: Money | None = None

    @model_validator(mode="after")
    def check_range(self):
        if self.salary_min is not None and self.salary_max is not None and self.salary_min > self.salary_max:
            raise ValueError("Неверный диапазон зарплаты")
        return self


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    q: str = Field(default="", max_length=500)
    filters: Filters = Field(default_factory=Filters)
    sort: Literal["date", "salary", "experience", "relevance"] = "date"


@router.post("", status_code=201)
def record(search: Search, user: dict = Depends(applicant)):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    filters = search.filters.model_dump(exclude_none=True)
    with engine.begin() as conn:
        result = conn.execute(history.insert().values(
            user_id=user["id"], query_text=search.q, filters=filters,
            sort_by=search.sort, created_at=now.replace(tzinfo=None),
        ))
        return dict(id=result.lastrowid, q=search.q, filters=filters, sort=search.sort, created_at=now)


@router.get("")
def searches(page: Annotated[int, Query(ge=1)] = 1,
             page_size: Annotated[int, Query(ge=1, le=20)] = 20,
             user: dict = Depends(applicant)):
    owned = history.c.user_id == user["id"]
    with engine.connect() as conn:
        total = conn.scalar(select(func.count()).select_from(history).where(owned))
        rows = conn.execute(select(history).where(owned).order_by(
            history.c.id.desc()).offset((page-1)*page_size).limit(page_size))
        items = [dict(id=row.id, q=row.query_text or "", filters=row.filters,
                      sort=row.sort_by, created_at=row.created_at.replace(tzinfo=timezone.utc)
                      if row.created_at else None) for row in rows]
    return dict(items=items, total=total, page=page, page_size=page_size)
