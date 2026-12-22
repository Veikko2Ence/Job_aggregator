from datetime import date
from pydantic import BaseModel, computed_field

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

    @computed_field
    @property
    def salary(self) -> dict | None:
        if self.salary_min is None and self.salary_max is None:
            return None
        return dict(min=self.salary_min, max=self.salary_max, currency=self.salary_currency)

    @computed_field
    @property
    def brief_requirements(self) -> str | None:
        return self.requirements


class VacancyDetail(VacancyCard):
    description: str | None
    contacts: list | dict | None
    skills: list[str]

class VacancyPage(BaseModel):
    items: list[VacancyCard]
    page: int
    page_size: int
    total: int
