from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.collectors import trudvsem
from app.api.auth import current_user


router = APIRouter(tags=["Импорт"])


class Search(BaseModel):
    query: str = Field(default="", max_length=200)


@router.post("/admin/imports/trudvsem")
def import_trudvsem(search: Search, user: dict = Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Импорт доступен администратору.")
    try:
        return trudvsem.save(trudvsem.fetch(search.query.strip()))
    except trudvsem.ImportFailure as exc:
        raise HTTPException(503, str(exc)) from exc
