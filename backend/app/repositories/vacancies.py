from sqlalchemy import func, or_, select, literal
from app.database.models import favorites, company, location, parsable_job, vacancies, skills, vacancy_skills

v = vacancies.c
joined = vacancies.outerjoin(company).outerjoin(location).outerjoin(parsable_job)
active_sources = select(parsable_job.c.id).where(parsable_job.c.active.is_(True)).correlate(None)
visible = (v.status == "active") & (v.parsable_job_id.is_(None) | v.parsable_job_id.in_(active_sources))
fields = dict(country=location.c.country, city=location.c.city, region=location.c.region,
              work_format=v.work_format, employment_type=v.employment_type, experience=v.experience)
cards = select(vacancies, company.c.name.label("company"), location.c.country, location.c.city,
               location.c.region, parsable_job.c.name.label("source_name")).select_from(joined).where(visible)
skill_names = select(skills.c.name).select_from(vacancy_skills.join(skills)).where(vacancy_skills.c.vacancy_id == v.id)

def saved_by(user_id):
    if user_id is None:
        return literal(False)
    return select(favorites.c.user_id).where(
        favorites.c.user_id == user_id, favorites.c.vacancy_id == v.id
    ).exists()


def list_active(conn, page, page_size, q, filters, salary_min, salary_max, sort, user_id=None):
    stmt = cards.add_columns(saved_by(user_id).label("is_favorite"))
    for name, value in filters.items():
        if value:
            stmt = stmt.where(fields[name] == value)
    if q:
        cols = (v.title, company.c.name, v.requirements, v.description)
        stmt = stmt.where(or_(*(c.contains(q, autoescape=True) for c in cols),
                              skill_names.where(skills.c.name.contains(q, autoescape=True)).exists()))
    if salary_min is not None or salary_max is not None:
        stmt = stmt.where(v.salary_currency.in_(["RUB", "RUR"]))
    if salary_min is not None:
        stmt = stmt.where(func.coalesce(v.salary_max, v.salary_min) >= salary_min)
    if salary_max is not None:
        stmt = stmt.where(func.coalesce(v.salary_min, v.salary_max) <= salary_max)
    total = conn.scalar(select(func.count()).select_from(stmt.subquery()))
    order = func.coalesce(v.salary_max, v.salary_min) if sort == "salary" else v.published_at
    items = conn.execute(stmt.order_by(order.desc(), v.id.desc()).offset((page-1)*page_size).limit(page_size)).mappings().all()
    return dict(items=items, page=page, page_size=page_size, total=total)
