from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RevokedToken, User, UserRole
from app.security import decode_token

skey_header = APIKeyHeader(
    name="skey", auto_error=False, description="idToken from login"
)

DbSession = Annotated[Session, Depends(get_db)]


def _unauthorized(detail: str = "Invalid or expired token") -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail)


def get_token_claims(
    token: Annotated[str | None, Depends(skey_header)],
    db: DbSession,
) -> dict[str, Any]:
    if not token:
        raise _unauthorized("Not authenticated")
    try:
        claims = decode_token(token)
    except jwt.InvalidTokenError:
        raise _unauthorized() from None
    if db.get(RevokedToken, claims["jti"]) is not None:
        raise _unauthorized("Token has been revoked")
    return claims


Claims = Annotated[dict[str, Any], Depends(get_token_claims)]


def get_current_user(claims: Claims, db: DbSession) -> User:
    user = db.get(User, int(claims["sub"]))
    if user is None:
        raise _unauthorized()
    if not user.is_active:
        raise _unauthorized("This account is disabled")
    # Tokens from before an admin reset the password (or disabled the
    # account) carry an older version and stop working.
    if claims.get("ver", 0) != user.token_version:
        raise _unauthorized("Your session has ended. Please log in again")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
