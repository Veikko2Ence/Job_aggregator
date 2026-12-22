from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException, Query, Depends
from app.api.auth import optional_user
from sqlalchemy import select
from app.database.connection import engine
from app.repositories.vacancies import cards, fields, joined, list_active, skill_names, v, visible, saved_by
from app.schemas.vacancy import VacancyDetail, VacancyPage

router = APIRouter(tags=["Вакансии"])
Money = Annotated[int | None, Query(ge=0)]

@router.get("/vacancies")
def get_vacancies(page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=20)] = 20,
                  q: Annotated[str, Query(max_length=500)] = "", city: str = "", country: str = "", region: str = "", work_format: str = "",
                  employment_type: str = "", experience: str = "", salary_min: Money = None, salary_max: Money = None,
                  sort: Literal["date", "salary", "relevance", "experience"] = "date", user: dict | None = Depends(optional_user)) -> VacancyPage:
    if salary_min is not None and salary_max is not None and salary_min > salary_max:
        raise HTTPException(422, "Минимальная зарплата выше максимальной.")
    filters = dict(city=city, country=country, region=region, work_format=work_format,
                   employment_type=employment_type, experience=experience)
    with engine.connect() as conn:
        return list_active(conn, page, page_size, q.strip(), filters, salary_min, salary_max, sort, user["id"] if user else None)

@router.get("/vacancies/filters")
def options():
    with engine.connect() as conn:
        return {key: conn.scalars(select(col).distinct().select_from(joined).where(visible, col.is_not(None)).order_by(col)).all()
                for key, col in fields.items()}

@router.get("/vacancies/{vacancy_id}")
def detail(vacancy_id: int, user: dict | None = Depends(optional_user)) -> VacancyDetail:
    with engine.connect() as conn:
        row = conn.execute(cards.add_columns(saved_by(user["id"] if user else None).label("is_favorite")).where(v.id == vacancy_id)).mappings().first()
        if row is None:
            raise HTTPException(404, "Вакансия недоступна.")
        return dict(**row, skills=conn.scalars(skill_names.where(v.id == vacancy_id)).all())
