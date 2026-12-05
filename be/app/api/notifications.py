"""
Notification endpoints. Everyone sees only their own notifications.

The app's bell checks `GET /api/notifications/unread-count` now and then and
loads the list when it is opened. Marking as read sends a JSON body.
"""

import logging
from typing import Annotated, Any, cast

from fastapi import APIRouter, Query, status
from sqlalchemy import CursorResult, func, select, update
from sqlalchemy.orm import selectinload

import app.api.utils as utils
from app.api.deps import CurrentUser, DbSession
from app.models import Notification, User
from app.schemas import MarkReadRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _unread_count(db: DbSession, user: User) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == user.id, Notification.read_at.is_(None)
            )
        )
        or 0
    )


def notification_out(n: Notification) -> dict[str, Any]:
    return {
        "id": n.id,
        "type": n.type.value,
        "message": n.message,
        "ticket_id": n.ticket_id,
        "actor": (
            None
            if n.actor is None
            else {"id": n.actor.id, "name": n.actor.name}
        ),
        "created_at": n.created_at.isoformat(),
        "read": n.read_at is not None,
    }


@router.get("")
def list_notifications(
    user: CurrentUser,
    db: DbSession,
    unread: Annotated[bool, Query(description="Only unread ones")] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    """Newest first. `unread` in the result is the total unread count."""
    query = select(Notification).where(Notification.user_id == user.id)
    if unread:
        query = query.where(Notification.read_at.is_(None))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    page = (
        query.options(selectinload(Notification.actor))
        .order_by(Notification.id.desc())
        .limit(limit)
        .offset(offset)
    )
    items = [notification_out(n) for n in db.scalars(page)]
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "notifications",
        {
            "total": total,
            "unread": _unread_count(db, user),
            "limit": limit,
            "offset": offset,
            "notifications": items,
        },
    )


@router.get("/unread-count")
def unread_count(user: CurrentUser, db: DbSession) -> dict[str, Any]:
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "unread count",
        {"unread": _unread_count(db, user)},
    )


@router.post("/read")
def mark_read(
    body: MarkReadRequest, user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    """Mark your own notifications read.

    Body: `{"ids": [1, 2]}` or `{"all": true}`.
    """
    query = (
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=func.now())
    )
    if not body.all:
        query = query.where(Notification.id.in_(body.ids or []))
    result = cast("CursorResult[Any]", db.execute(query))
    marked = result.rowcount
    db.commit()
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "marked as read",
        {"marked": marked, "unread": _unread_count(db, user)},
    )
