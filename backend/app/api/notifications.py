from datetime import UTC

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.dialects.mysql import insert

from app.api.profile import applicant
from app.database.connection import engine
from app.database.models import notifications, profiles, vacancies
from app.repositories.vacancies import visible

router = APIRouter(tags=["Уведомления"])
n = notifications.c


class Settings(BaseModel):
    enabled: bool


@router.put("/profile/notification-settings")
def settings(data: Settings, user=Depends(applicant)):
    with engine.begin() as conn:
        stmt = insert(profiles).values(user_id=user["id"], created_profile=func.utc_timestamp(),
                                       notification=data.enabled)
        conn.execute(stmt.on_duplicate_key_update(notification=data.enabled))
    return data


def published(uid):
    return (n.user_id == uid) & n.delivered_at.is_not(None)


def serialize(row):
    return dict(id=row.id, message=row.message, vacancy_id=row.vacancy_id if row.available else None,
                delivered_at=row.delivered_at.replace(tzinfo=UTC),
                read_at=row.read_at.replace(tzinfo=UTC) if row.read_at else None)


def entries(uid):
    return (select(notifications, visible.label("available"))
            .select_from(notifications.outerjoin(vacancies)).where(published(uid)))


@router.get("/notifications")
def inbox(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
          user=Depends(applicant)):
    uid = user["id"]
    with engine.connect() as conn:
        count = select(func.count()).select_from(notifications).where(published(uid))
        total = conn.scalar(count)
        unread = conn.scalar(count.where(n.read_at.is_(None)))
        rows = conn.execute(entries(uid).order_by(n.delivered_at.desc(), n.id.desc())
                            .offset((page-1)*page_size).limit(page_size))
        return dict(total=total, page=page, page_size=page_size, unread_count=unread,
                    items=[serialize(row) for row in rows])


@router.patch("/notifications/{nid}/read")
def mark_read(nid: int, user=Depends(applicant)):
    uid = user["id"]
    with engine.begin() as conn:
        conn.execute(notifications.update().where(
            published(uid), n.id == nid, n.read_at.is_(None)
        ).values(read_at=func.utc_timestamp()))
        item = conn.execute(entries(uid).where(n.id == nid)).first()
        if not item:
            raise HTTPException(404, "Уведомление не найдено.")
        return serialize(item)
