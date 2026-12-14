import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import delete, select, func
from sqlalchemy.dialects.mysql import insert
from fastapi import Depends
from sqlalchemy.exc import IntegrityError

from app.database.connection import engine
from app.database.models import roles, sessions, users, profiles

router = APIRouter(tags=["Авторизация"])
COOKIE = "jobagg_session"
TTL = timedelta(days=7)
ROUNDS = 600_000
account = select(users.c.id, users.c.email, roles.c.name.label("role"), profiles.c.name.label("display_name")).select_from(users.join(roles).outerjoin(profiles))


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: SecretStr = Field(min_length=1, max_length=256)


class Registration(Credentials):
    password_confirmation: SecretStr = Field(max_length=256)
    accepted_terms: bool


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def derive(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ROUNDS).hex()


def issue(conn, uid, request, response):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    token = secrets.token_urlsafe(32)
    previous = request.cookies.get(COOKIE, "")
    conn.execute(delete(sessions).where((sessions.c.expires_at <= now) | (sessions.c.digest == digest(previous))))
    conn.execute(sessions.insert().values(digest=digest(token), user_id=uid, expires_at=now + TTL))
    response.set_cookie(COOKIE, token, max_age=int(TTL.total_seconds()), httponly=True,
                        secure=os.getenv("COOKIE_SECURE") == "true", samesite="strict")
    return dict(conn.execute(account.where(users.c.id == uid)).mappings().one())


@router.post("/auth/register", status_code=201)
def register(data: Registration, request: Request, response: Response):
    email = data.email.strip().lower()
    password = data.password.get_secret_value()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(422, "Проверьте адрес электронной почты.")
    if not data.accepted_terms or len(password) < 8 or password != data.password_confirmation.get_secret_value():
        raise HTTPException(422, "Примите условия и дважды введите одинаковый пароль от 8 символов.")
    salt = secrets.token_hex(16)
    encoded = f"pbkdf2-sha256${salt}${derive(password, salt)}"
    try:
        with engine.begin() as conn:
            role = conn.scalar(select(roles.c.id).where(roles.c.name == "applicant"))
            uid = conn.execute(users.insert().values(email=email, roles_id=role, password_hash=encoded)).lastrowid
            return issue(conn, uid, request, response)
    except IntegrityError as exc:
        if exc.orig.args[0] == 1062:
            raise HTTPException(409, "Эта почта уже зарегистрирована.") from exc
        raise


@router.post("/auth/login")
def login(data: Credentials, request: Request, response: Response):
    with engine.begin() as conn:
        row = conn.execute(select(users.c.id, users.c.password_hash).where(users.c.email == data.email.strip().lower())).first()
        encoded = row.password_hash if row else ""
        algorithm, _, rest = encoded.partition("$")
        salt, _, expected = rest.partition("$")
        computed = derive(data.password.get_secret_value(), salt)
        if not hmac.compare_digest(computed, expected) or algorithm != "pbkdf2-sha256" or not row:
            raise HTTPException(401, "Неверная почта или пароль.")
        return issue(conn, row.id, request, response)


def optional_user(request: Request):
    token = request.cookies.get(COOKIE, "")
    if not token:
        return None
    with engine.connect() as conn:
        result = conn.execute(account.join(sessions, sessions.c.user_id == users.c.id).where(
            sessions.c.digest == digest(token), sessions.c.expires_at > datetime.now(timezone.utc).replace(tzinfo=None)
        )).mappings().first()
    return dict(result) if result else None


@router.get("/users/me")
def current_user(user: dict | None = Depends(optional_user)):
    if user is None:
        raise HTTPException(401, "Требуется вход.")
    return user


@router.post("/auth/logout", status_code=204)
def logout(request: Request):
    with engine.begin() as conn:
        conn.execute(delete(sessions).where(sessions.c.digest == digest(request.cookies.get(COOKIE, ""))))
    response = Response(status_code=204)
    response.delete_cookie(COOKIE)
    return response


class Nickname(BaseModel):
    display_name: str = Field(max_length=120)


@router.patch("/profile")
def set_nickname(data: Nickname, user: dict = Depends(current_user)):
    name = data.display_name.strip() or None
    with engine.begin() as conn:
        stmt = insert(profiles).values(user_id=user["id"], name=name, created_profile=func.utc_timestamp())
        conn.execute(stmt.on_duplicate_key_update(name=name))
    return {**user, "display_name": name}
