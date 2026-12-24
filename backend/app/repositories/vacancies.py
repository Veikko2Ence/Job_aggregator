from sqlalchemy import Integer, and_, case, cast, func, or_, select, literal
from app.database.models import favorites, company, location, parsable_job, vacancies, skills, vacancy_skills, vacancy_publications

v = vacancies.c
active_sources = select(parsable_job.c.id).where(parsable_job.c.active.is_(True)).correlate(None)
pub = vacancy_publications.c
first_active = (
    select(func.min(pub.id))
    .where(pub.vacancy_id == v.id, pub.active.is_(True),
           pub.manual.is_(True) | pub.source_id.in_(active_sources))
    .correlate(vacancies).scalar_subquery()
)
has_publications = select(pub.id).where(pub.vacancy_id == v.id).correlate(vacancies).exists()
legacy_visible = v.parsable_job_id.is_(None) | v.parsable_job_id.in_(active_sources)
visible = (v.status == "active") & (first_active.is_not(None) | (~has_publications & legacy_visible))
joined = (
    vacancies.outerjoin(company).outerjoin(location)
    .outerjoin(vacancy_publications, pub.id == first_active)
    .outerjoin(parsable_job, parsable_job.c.id == case(
        (pub.id.is_not(None), pub.source_id), else_=v.parsable_job_id))
)
fields = dict(country=location.c.country, city=location.c.city, region=location.c.region,
              work_format=v.work_format, employment_type=v.employment_type, experience=v.experience)
cards = select(*(column for column in vacancies.c if column.name != "source_url"),
               func.coalesce(pub.original_url, v.source_url).label("source_url"),
               company.c.name.label("company"), location.c.country, location.c.city,
               location.c.region, parsable_job.c.name.label("source_name")).select_from(joined).where(visible)
skill_names = select(skills.c.name).select_from(vacancy_skills.join(skills)).where(vacancy_skills.c.vacancy_id == v.id)

def saved_by(user_id):
    if user_id is None:
        return literal(False)
    return select(favorites.c.user_id).where(
        favorites.c.user_id == user_id, favorites.c.vacancy_id == v.id
    ).exists()


def terms(value):
    return list(dict.fromkeys(value.lower().split()))


def relevance(words):
    # CASE selects only the highest weight for each distinct term.
    return sum(case(
        (v.title.contains(word, autoescape=True), 3),
        (v.requirements.contains(word, autoescape=True), 2),
        (company.c.name.contains(word, autoescape=True), 1),
        else_=0,
    ) for word in words)


def experience_level():
    years = cast(v.experience, Integer)
    return case(
        (v.experience.in_(["no_experience", "Без опыта", "0"]), 0),
        (v.experience.in_(["1_to_3_years", "1–3 года", "1-3 года"]), 1),
        (v.experience.in_(["3_to_6_years", "3–6 лет", "3-6 лет"]), 2),
        (v.experience.in_(["6_plus_years", "6+ лет"]), 3),
        (v.experience.regexp_match("^[0-9]+$"), case((years < 3, 1), (years < 6, 2), else_=3)),
        else_=4,
    )


def list_active(conn, page, page_size, q, filters, salary_min, salary_max, sort, user_id=None):
    stmt = cards.add_columns(saved_by(user_id).label("is_favorite"))
    for name, value in filters.items():
        if value:
            stmt = stmt.where(fields[name] == value)
    words = terms(q)
    if words:
        # All terms must describe the vacancy, or all must match its employer.
        content = (v.title, v.requirements, v.description)
        by_vacancy = and_(*(or_(
            *(col.contains(word, autoescape=True) for col in content),
            skill_names.where(skills.c.name.contains(word, autoescape=True)).exists(),
        ) for word in words))
        by_employer = and_(*(company.c.name.contains(word, autoescape=True) for word in words))
        stmt = stmt.where(or_(by_vacancy, by_employer))
    if salary_min is not None or salary_max is not None:
        stmt = stmt.where(v.salary_currency.in_(["RUB", "RUR"]))
    if salary_min is not None:
        stmt = stmt.where(func.coalesce(v.salary_max, v.salary_min) >= salary_min)
    if salary_max is not None:
        stmt = stmt.where(func.coalesce(v.salary_min, v.salary_max) <= salary_max)
    total = conn.scalar(select(func.count()).select_from(stmt.subquery()))
    order = v.published_at.desc()
    if sort == "salary":
        order = case((v.salary_currency.in_(["RUB", "RUR"]), func.coalesce(v.salary_max, v.salary_min))).desc()
    elif sort == "experience":
        order = experience_level().asc()
    elif sort == "relevance":
        if not words and user_id:
            from app.repositories.profile import read_profile
            profile = read_profile(conn, user_id)
            words = terms(" ".join([profile.desired_position, profile.keywords, *profile.skills]).replace(",", " "))
        if words:
            order = relevance(words).desc()
    items = conn.execute(stmt.order_by(order, v.id.asc()).offset((page-1)*page_size).limit(page_size)).mappings().all()
    return dict(items=items, page=page, page_size=page_size, total=total)
