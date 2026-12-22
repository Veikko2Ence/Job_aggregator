"""Generate a single in-app digest per Moscow calendar day and applicant."""
import re
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, update

from app.database.connection import engine
from app.database.models import notifications, profiles, roles, skills, users, vacancy_skills, vacancies
from app.repositories.profile import read_profile
from app.repositories.vacancies import cards

MOSCOW = ZoneInfo("Europe/Moscow")


def day_start(now):
    local = now.replace(tzinfo=UTC).astimezone(MOSCOW)
    return local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC).replace(tzinfo=None)


def clean(text):
    return " ".join((text or "").casefold().replace("ё", "е").split())


def matches(profile, row, skill_names):
    if not profile.notification_enabled:
        return False
    location = [k for k in ("country", "region", "city") if getattr(profile, k)]
    if any(clean(getattr(profile, k)) != clean(row[k]) for k in location):
        return False
    if profile.preferred_work_format and clean(profile.preferred_work_format) != clean(row["work_format"]):
        return False
    position = clean(profile.desired_position)
    if position and position not in clean(row["title"]):
        return False
    words = [clean(w) for w in re.split("[,;]", profile.keywords) if w.strip()]
    text = " ".join(clean(x) for x in [
        row["title"], row["requirements"], row["description"], *skill_names
    ])
    if words and not any(w in text for w in words):
        return False
    if profile.skills and not any(clean(skill) in text for skill in profile.skills):
        return False
    return bool(location or position or words or profile.skills or profile.preferred_work_format)


def process_applicant(uid, now):
    # Serialise selection and delivery, even when multiple workers run concurrently.
    with engine.begin() as conn:
        profile_start = conn.scalar(select(profiles.c.created_profile).where(
            profiles.c.user_id == uid, profiles.c.notification.is_(True)
        ).with_for_update())
        if profile_start is None:
            return 0
        profile = read_profile(conn, uid)
        n = notifications.c
        owned = n.user_id == uid
        start = day_start(now)
        delivered = conn.scalar(select(n.id).where(
            owned, n.delivered_at >= start, n.delivered_at < start + timedelta(days=1)
        ).limit(1))
        previous = dict(conn.execute(select(n.vacancy_id, n.delivered_at).where(owned)).all())
        pending = []
        rows = conn.execute(cards.where(
            vacancies.c.created_at >= profile_start, vacancies.c.created_at <= now
        )).mappings().all()
        names = {}
        if rows and (profile.skills or profile.keywords):
            for vid, name in conn.execute(select(vacancy_skills.c.vacancy_id, skills.c.name)
                    .join_from(vacancy_skills, skills)
                    .where(vacancy_skills.c.vacancy_id.in_([r.id for r in rows]))):
                names.setdefault(vid, []).append(name)
        for row in rows:
            if previous.get(row.id) is not None or not matches(profile, row, names.get(row.id, [])):
                continue
            if row.id not in previous:
                conn.execute(notifications.insert().values(
                    user_id=uid, vacancy_id=row.id, created_at=now,
                    message=f"Новая вакансия: {row.title}"
                ))
            pending.append(row.id)
        if delivered or not pending:
            return 0
        return conn.execute(update(notifications).where(
            owned, n.vacancy_id.in_(pending), n.delivered_at.is_(None)
        ).values(delivered_at=now)).rowcount


def process_notifications(now=None):
    now = now or datetime.now(UTC).replace(tzinfo=None)
    with engine.connect() as conn:
        ids = conn.scalars(select(profiles.c.user_id).select_from(profiles.join(users).join(roles))
                           .where(profiles.c.notification.is_(True), roles.c.name == "applicant")).all()
    return sum(process_applicant(uid, now) for uid in ids)
