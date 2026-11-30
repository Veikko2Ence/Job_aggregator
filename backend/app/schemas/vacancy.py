from pydantic import BaseModel


class VacancyCard(BaseModel):
    id: int
    title: str
    company: str | None
    city: str | None


class VacancyPage(BaseModel):
    items: list[VacancyCard]
    page: int
    page_size: int
    total: int
