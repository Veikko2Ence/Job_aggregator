from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import current_user
from app.database.connection import engine
from app.repositories.profile import read_profile, save_profile
from app.schemas.profile import Profile

router = APIRouter(tags=["Профиль"])


def applicant(user: dict = Depends(current_user)):
    if user["role"] != "applicant":
        raise HTTPException(403, "Профиль соискателя доступен только соискателям.")
    return user


@router.get("/profile")
def get_profile(user: dict = Depends(applicant)) -> Profile:
    with engine.connect() as conn:
        return read_profile(conn, user["id"])


@router.put("/profile")
def update_profile(data: Profile, user: dict = Depends(applicant)) -> Profile:
    with engine.begin() as conn:
        return save_profile(conn, user["id"], data)
