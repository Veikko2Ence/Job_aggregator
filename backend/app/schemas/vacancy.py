from datetime import date
from pydantic import BaseModel

class VacancyCard(BaseModel):
    is_favorite: bool
    id: int
    title: str
    company: str | None
    city: str | None
    country: str | None
    region: str | None
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    work_format: str | None
    employment_type: str | None
    experience: str | None
    schedule: str | None
    source_name: str | None
    source_url: str | None
    published_at: date | None
    requirements: str | None

class VacancyDetail(VacancyCard):
    description: str | None
    contacts: list | dict | None
    skills: list[str]

class VacancyPage(BaseModel):
    items: list[VacancyCard]
    page: int
    page_size: int
    total: int
