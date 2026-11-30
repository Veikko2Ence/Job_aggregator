from sqlalchemy import func, select
from sqlalchemy.engine import Connection

from app.database.models import company, location, vacancies
from app.schemas.vacancy import VacancyCard, VacancyPage


def list_active(connection: Connection, page: int, page_size: int) -> VacancyPage:
    active = vacancies.c.status == "active"
    total = connection.scalar(select(func.count()).select_from(vacancies).where(active))

    statement = (
        select(
            vacancies.c.id,
            vacancies.c.title,
            company.c.name.label("company"),
            location.c.city,
        )
        .select_from(vacancies.outerjoin(company).outerjoin(location))
        .where(active)
        .order_by(vacancies.c.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    items = [
        VacancyCard.model_validate(row)
        for row in connection.execute(statement).mappings()
    ]
    return VacancyPage(items=items, page=page, page_size=page_size, total=total or 0)
