"""
API keys for the alert webhook. Admins make them; Alertmanager sends one as
`Authorization: Bearer <key>`.

- `POST /api/alerts/keys`: make a key. The key is in the answer once only.
- `GET /api/alerts/keys`: list keys (never the key itself).
- `DELETE /api/alerts/keys/{id}`: revoke a key.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

import app.api.utils as utils
from app.api.deps import AdminUser, DbSession
from app.models import ApiKey
from app.schemas import ApiKeyCreate

router = APIRouter(prefix="/alerts/keys", tags=["alerts"])

KEY_PREFIX = "tsk_"
LIFETIMES = {
    "day": timedelta(days=1),
    "week": timedelta(days=7),
    "month": timedelta(days=30),
}
MAX_CUSTOM = timedelta(days=365)


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _utc(value: datetime) -> datetime:
    """SQLite gives back times without a zone; they are UTC."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def key_out(k: ApiKey) -> dict[str, Any]:
    now = datetime.now(UTC)
    if k.revoked_at is not None:
        state = "revoked"
    elif _utc(k.expires_at) <= now:
        state = "expired"
    else:
        state = "active"
    return {
        "id": k.id,
        "name": k.name,
        "prefix": k.prefix,
        "state": state,
        "created_at": k.created_at.isoformat(),
        "expires_at": k.expires_at.isoformat(),
        "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
    }


def authenticate_key(db: DbSession, authorization: str | None) -> ApiKey:
    """The key from a Bearer header, or 401 if it is missing, wrong, revoked
    or expired."""
    scheme, _, supplied = (authorization or "").partition(" ")
    invalid = HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
    if scheme.lower() != "bearer" or not supplied:
        raise invalid
    key = db.scalar(select(ApiKey).where(ApiKey.key_hash == _hash(supplied)))
    if key is None or key.revoked_at is not None:
        raise invalid
    if _utc(key.expires_at) <= datetime.now(UTC):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "API key has expired")
    key.last_used_at = datetime.now(UTC)
    db.commit()
    return key


@router.post("", status_code=status.HTTP_201_CREATED)
def create_key(
    body: ApiKeyCreate, admin: AdminUser, db: DbSession
) -> dict[str, Any]:
    now = datetime.now(UTC)
    if body.expires_in == "custom" and body.expires_at is not None:
        expires_at = _utc(body.expires_at)
        if expires_at <= now:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "expires_at must be in the future",
            )
        if expires_at > now + MAX_CUSTOM:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "expires_at can be at most one year ahead",
            )
    else:
        expires_at = now + LIFETIMES[body.expires_in]

    key = KEY_PREFIX + secrets.token_urlsafe(32)
    row = ApiKey(
        name=body.name.strip(),
        prefix=key[:8],
        key_hash=_hash(key),
        created_by_id=admin.id,
        expires_at=expires_at,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return utils.resp(
        status.HTTP_201_CREATED,
        "success",
        "API key created. Copy it now, it is not shown again",
        {**key_out(row), "key": key},
    )


@router.get("")
def list_keys(_admin: AdminUser, db: DbSession) -> dict[str, Any]:
    rows = db.scalars(select(ApiKey).order_by(ApiKey.id.desc()))
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "API keys",
        {"keys": [key_out(k) for k in rows]},
    )


@router.delete("/{key_id}")
def revoke_key(key_id: int, _admin: AdminUser, db: DbSession) -> dict[str, Any]:
    row = db.get(ApiKey, key_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "API key not found")
    if row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)
        db.commit()
    return utils.resp(
        status.HTTP_200_OK, "success", "API key revoked", key_out(row)
    )
