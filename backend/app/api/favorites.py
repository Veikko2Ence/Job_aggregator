from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.api.auth import current_user
from app.database.connection import engine
from app.database.models import favorites
from app.repositories.vacancies import cards, saved_by, v, visible

router = APIRouter(prefix="/favorites", tags=["Избранное"])


class Favorite(BaseModel):
    vacancy_id: int = Field(gt=0)


class Salary(BaseModel):
    min: float | None
    max: float | None
    currency: str | None


class SavedCard(BaseModel):
    id: int
    title: str
    company: str | None
    city: str | None
    salary: Salary | None
    brief_requirements: str | None
    source_name: str | None
    source_url: str | None
    published_at: date | None
    is_favorite: bool = True


class SavedList(BaseModel):
    items: list[SavedCard]


def applicant(user: dict = Depends(current_user)):
    if user["role"] != "applicant":
        raise HTTPException(403, "Избранное доступно соискателям.")
    return user["id"]


@router.get("")
def get_saved(uid: int = Depends(applicant)) -> SavedList:
    with engine.connect() as conn:
        rows = conn.execute(cards.where(saved_by(uid)).order_by(v.published_at.desc(), v.id.desc())).mappings()
        items = []
        for row in rows:
            salary = None
            if row.salary_min is not None or row.salary_max is not None:
                salary = Salary(min=row.salary_min, max=row.salary_max, currency=row.salary_currency)
            items.append(SavedCard(**row, salary=salary, brief_requirements=row.requirements))
        return SavedList(items=items)


@router.post("", status_code=201)
def add_saved(body: Favorite, uid: int = Depends(applicant)) -> Favorite:
    try:
        with engine.begin() as conn:
            active_id = conn.scalar(select(v.id).where(v.id == body.vacancy_id, visible).with_for_update())
            if active_id is None:
                raise HTTPException(404, "Вакансия недоступна.")
            conn.execute(favorites.insert().values(user_id=uid, vacancy_id=active_id))
    except IntegrityError as exc:
        if exc.orig.args[0] == 1062:
            raise HTTPException(409, "Вакансия уже в избранном.") from exc
        raise
    return body


@router.delete("/{vacancy_id}", status_code=204)
def remove_saved(vacancy_id: int, uid: int = Depends(applicant)):
    with engine.begin() as conn:
        removed = conn.execute(delete(favorites).where(favorites.c.user_id == uid, favorites.c.vacancy_id == vacancy_id))
        if not removed.rowcount:
            raise HTTPException(404, "Запись не найдена в избранном.")
    return Response(status_code=204)
