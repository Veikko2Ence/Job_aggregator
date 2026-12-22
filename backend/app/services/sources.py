import hashlib
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field
from app.collectors import trudvsem
from app.collectors.html_jobs import postings
from app.collectors.public_json import fetch_json, parse_endpoint
from app.collectors.trudvsem import ImportFailure, lookup
from app.database.models import company, location


class Source(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=150)
    endpoint: str = Field(min_length=1, max_length=1000)
    template: Literal["trudvsem", "json", "html"]
    path: str = Field(default="", max_length=200)
    fields: dict[str, str] = Field(default_factory=dict, max_length=20)

    def validate_source(self):
        parts = parse_endpoint(self.endpoint)
        if self.template == "trudvsem":
            if parts.hostname != "opendata.trudvsem.ru" or not parts.path.startswith("/api/v1/vacancies"):
                raise ImportFailure("Нужен адрес https://opendata.trudvsem.ru/api/v1/vacancies")
        elif self.template == "json" and not all(self.fields.get(k) for k in ("id", "title", "url")):
            raise ImportFailure("Укажите пути к ID, названию и ссылке.")
        if any(len(v) > 200 for v in self.fields.values()):
            raise ImportFailure("Слишком длинный путь к полю.")

    def config(self):
        return self.model_dump(exclude={"name"})


def field(obj, path):
    if not path:
        return None
    for part in path.split("."):
        if isinstance(obj, dict):
            obj = obj.get(part)
        elif isinstance(obj, list) and part.isdecimal() and int(part) < len(obj):
            obj = obj[int(part)]
        else:
            return None
    return obj


def collect(source):
    source.validate_source()
    if source.template == "html":
        return postings(fetch_json(source.endpoint, html=True), source.endpoint), generic_values
    body = fetch_json(source.endpoint)
    if source.template == "trudvsem":
        if field(body, "status") not in (200, "200"):
            raise ImportFailure("«Работа России» вернула ошибку.")
        rows = field(body, "results.vacancies")
        if isinstance(rows, list):
            return [field(row, "vacancy") for row in rows[:100]], trudvsem.native_values
    else:
        rows = field(body, source.path) if source.path else body
        if isinstance(rows, list):
            return [dict({k: field(row, v) for k, v in source.fields.items()}, _payload=row) for row in rows[:100]], generic_values
    raise ImportFailure("Массив вакансий не найден. Проверьте путь к списку.")


def generic_values(conn, item):
    def text(key, limit):
        value = item.get(key)
        return (value.strip()[:limit] or None) if isinstance(value, str) else None

    identifier = item["id"]
    url = text("url", 1001)
    title = text("title", 255)
    if not isinstance(identifier, (int, str)) or not str(identifier).strip() or not title or not url or len(url)>1000:
        raise ValueError()
    link = urlsplit(url)
    if link.scheme not in ("http", "https") or not link.hostname or link.username is not None:
        raise ValueError()
    employer, country, city = text("company", 255), text("country", 120), text("city", 120)
    dt = text("date", 10)
    values = dict(
        fingerprint=hashlib.sha256(str(identifier).strip().encode()).hexdigest(),
        source_url=url, title=title, description=text("description", 15000),
        requirements=text("requirements", 15000), work_format=text("work_format", 32),
        salary_currency=text("currency", 3), published_at=date.fromisoformat(dt) if dt else None,
        company_id=lookup(conn, company, name=employer) if employer else None,
        location_id=lookup(conn, location, country=country or "", city=city) if country or city else None,
    )
    for k in ("salary_min", "salary_max"):
        try:
            amount = Decimal(str(item.get(k)))
            values[k] = amount if amount.is_finite() and 0 <= amount < 10**10 else None
        except InvalidOperation:
            values[k] = None
    return values
