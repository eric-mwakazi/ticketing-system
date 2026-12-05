"""
Authentication endpoints: signup, login and logout.
"""

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

import app.api.utils as utils
from app.api.deps import Claims, CurrentUser, DbSession
from app.models import RevokedToken, User, UserRole
from app.schemas import LoginRequest, SignupRequest
from app.security import create_token, hash_password, verify_password

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(body: SignupRequest, db: DbSession) -> dict[str, Any]:
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already in use")

    user = User(
        name=body.name,
        email=email,
        password_hash=hash_password(body.password),
        role=UserRole.CUSTOMER.value,  # other roles are never self-assigned
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # concurrent signup with the same email
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Email already in use"
        ) from None
    logger.info("User signed up: id=%s", user.id)
    return utils.resp(
        status.HTTP_201_CREATED,
        "success",
        "user created",
        {"id": user.id, "name": user.name, "email": user.email},
    )


@router.post("/login")
def login(body: LoginRequest, db: DbSession) -> dict[str, Any]:
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not verify_password(body.password, user.password_hash if user else None):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid email or password"
        )
    assert user is not None  # noqa: S101  (verify_password is False if None)
    if not user.is_active:
        # Only said after the right password, so it reveals nothing new.
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "This account is disabled. Contact an admin.",
        )
    logger.info("User logged in: id=%s", user.id)
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "login successful",
        {"idToken": create_token(user.id, user.token_version)},
    )


@router.get("/me")
def me(user: CurrentUser) -> dict[str, Any]:
    """Who is logged in. The app uses this to decide what to show."""
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "current user",
        {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
        },
    )


@router.post("/logout")
def logout(claims: Claims, db: DbSession) -> dict[str, Any]:
    now = datetime.now(UTC)
    # Drop expired entries; they are invalid anyway.
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < now))
    db.merge(
        RevokedToken(
            jti=claims["jti"],
            expires_at=datetime.fromtimestamp(claims["exp"], UTC),
        )
    )
    db.commit()
    logger.info("User logged out: id=%s", claims["sub"])
    return utils.resp(status.HTTP_200_OK, "success", "logged out")
