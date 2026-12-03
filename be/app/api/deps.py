from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RevokedToken, User
from app.security import decode_token

bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def _unauthorized(detail: str = "Invalid or expired token") -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_token_claims(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: DbSession,
) -> dict[str, Any]:
    if creds is None:
        raise _unauthorized("Not authenticated")
    try:
        claims = decode_token(creds.credentials)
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
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
