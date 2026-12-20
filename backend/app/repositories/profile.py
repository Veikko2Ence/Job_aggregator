import hashlib

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.mysql import insert

from app.database.models import location, profile_skills, profiles, skills
from app.schemas.profile import Profile


def read_profile(conn, uid):
    row = conn.execute(
        select(profiles, location.c.country, location.c.region, location.c.city)
        .select_from(profiles.outerjoin(location))
        .where(profiles.c.user_id == uid)
    ).mappings().first()
    if not row:
        return Profile()
    names = conn.scalars(
        select(skills.c.name).select_from(profile_skills.join(skills))
        .where(profile_skills.c.profile_id == uid).order_by(skills.c.name)
    ).all()
    return Profile(
        display_name=row["name"] or "", desired_position=row["desired_position"] or "",
        country=row["country"] or "", region=row["region"] or "", city=row["city"] or "",
        preferred_work_format=row["format_work"] or "", keywords=row["keywords"] or "",
        skills=names, description=row["description"] or "", notification_enabled=row["notification"],
    )


def save_profile(conn, uid, data):
    location_id = None
    if data.country:
        # Locations are shared with vacancies. Never update one in place.
        place = dict(country=data.country, region=data.region or None, city=data.city or None)
        location_id = conn.scalar(select(location.c.id).filter_by(**place).limit(1))
        if location_id is None:
            location_id = conn.execute(location.insert().values(**place)).lastrowid

    values = dict(
        name=data.display_name or None, desired_position=data.desired_position or None,
        keywords=data.keywords or None, location_id=location_id,
        format_work=data.preferred_work_format or None, notification=data.notification_enabled,
        description=data.description or None,
    )
    stmt = insert(profiles).values(user_id=uid, created_profile=func.utc_timestamp(), **values)
    conn.execute(stmt.on_duplicate_key_update(**values))
    conn.execute(delete(profile_skills).where(profile_skills.c.profile_id == uid))
    skill_ids = set()
    for name in sorted(data.skills, key=str.casefold):
        slug = hashlib.sha256(name.casefold().encode()).hexdigest()
        stmt = insert(skills).values(name=name, slug=slug)
        result = conn.execute(stmt.on_duplicate_key_update(id=func.last_insert_id(skills.c.id)))
        skill_ids.add(result.lastrowid)
    if skill_ids:
        conn.execute(profile_skills.insert(), [
            dict(profile_id=uid, skills_id=sid) for sid in skill_ids
        ])
    return read_profile(conn, uid)
