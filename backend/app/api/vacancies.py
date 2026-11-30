from typing import Annotated

from fastapi import APIRouter, Query

from app.database.connection import engine
from app.repositories.vacancies import list_active
from app.schemas.vacancy import VacancyPage

router = APIRouter(tags=["Вакансии"])


@router.get("/vacancies")
def get_vacancies(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=20)] = 20,
) -> VacancyPage:
    with engine.connect() as connection:
        return list_active(connection, page, page_size)
