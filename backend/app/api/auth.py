from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import (
    SESSION_MAX_AGE_SECONDS,
    hash_password,
    require_admin_origin,
    session_cookie_secure,
    session_cookie_name,
    sessions,
    verify_password,
)
from app.database import get_db
from app.models import User

router = APIRouter(
    prefix="/auth",
    tags=["authentication"],
    dependencies=[Depends(require_admin_origin)],
)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: SecretStr = Field(max_length=1024)


DUMMY_PASSWORD_HASH = hash_password("dummy-not-a-real-admin-password")


@router.get("/session")
def get_session(request: Request):
    token = request.cookies.get(session_cookie_name())
    email = sessions.get_email(token) if token else None
    if email is None:
        return {"authenticated": False}

    return {"authenticated": True, "email": email}


@router.post("/login")
def login(
    credentials: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    email = credentials.email.strip().lower()
    user = db.scalar(
        select(User)
        .where(func.lower(User.email) == email)
        .order_by(User.id)
        .limit(1)
    )
    is_admin = user is not None and user.role == "admin" and user.is_active
    stored_hash = (
        user.password_hash
        if is_admin and user.password_hash
        else DUMMY_PASSWORD_HASH
    )
    password_matches = verify_password(
        credentials.password.get_secret_value(),
        stored_hash,
    )
    if not is_admin or not password_matches:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = sessions.create(user.email)
    response.set_cookie(
        key=session_cookie_name(),
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=session_cookie_secure(),
        samesite="lax",
        path="/",
    )
    return {"authenticated": True, "email": user.email}


@router.post("/logout", status_code=204)
def logout(request: Request):
    token = request.cookies.get(session_cookie_name())
    if token:
        sessions.delete(token)

    response = Response(status_code=204)
    response.delete_cookie(
        key=session_cookie_name(),
        httponly=True,
        secure=session_cookie_secure(),
        samesite="lax",
        path="/",
    )
    if session_cookie_secure():
        response.headers["Clear-Site-Data"] = '"cookies"'
    return response
