"""Weekly cleanup of confirmed inactive, automatically collected publications."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, or_, select, update

from app.database.connection import engine
from app.database.models import cleanup_state, vacancies, vacancy_publications

WEEK = timedelta(days=7)


def remove_expired(conn, now):
    pub = vacancy_publications.c
    linked = select(pub.id).where(pub.vacancy_id == vacancies.c.id)
    keep = linked.where(or_(
        pub.manual.is_(True), pub.active.is_(True),
        pub.inactive_since.is_(None), pub.inactive_since >= now - WEEK,
    ))
    # A missing response or a legacy row without publications proves nothing.
    return conn.execute(delete(vacancies).where(linked.exists(), ~keep.exists())).rowcount


def tick(now=None):
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    with engine.begin() as conn:
        state = cleanup_state.c
        last = conn.execute(select(state.last_run).where(state.id == 1).with_for_update()).scalar_one()
        if last and now < last + WEEK:
            return None
        count = remove_expired(conn, now)
        conn.execute(update(cleanup_state).where(state.id == 1).values(last_run=now, removed=count))
        return count
